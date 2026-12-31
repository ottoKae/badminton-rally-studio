"""Render a full-width court with the match panel, using one 60 Hz clock for both streams."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from pathlib import Path
import subprocess as sp
import wave

import numpy as np
from PIL import Image

from . import graphics
from .plan import FPS

FF = ["ffmpeg", "-v", "error", "-xerror", "-y", "-nostdin"]
COLOR = "format=yuv420p10le,zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,"
SAMPLES = 48000 // FPS


def clip(plan, row, folder, software):
    game = plan["games"][row["no"]-1]
    stem = folder / f'{row["ix"]:06d}'
    graphics.panel(plan, row).save(stem.with_suffix(".png"), compress_level=2)
    seek = max(0, row["a"]//FPS - 1)
    first = row["a"] - seek*FPS
    count = row["end"] - row["begin"]
    source = ["-ss", str(seek), "-t", str(count/FPS+3), "-i", game["source"]]
    # Keep automatic rotation enabled, including upside-down phone recordings.
    resize = "scale=1080:608:flags=lanczos,"
    decoder = []
    if not software and game["codec"] in ("hevc", "h264"):
        decoder = ["-hwaccel", "cuda", "-c:v", game["codec"]+"_cuvid", "-resize", "1080x608"]
        resize = ""
    color = COLOR if game["hlg"] else ""
    chain = (
        f"[0:v:0]fps={game['fps']}:start_time=0,fps=60:start_time=0,"
        f"trim=start_frame={first}:end_frame={first+count},setpts=N/(60*TB),"
        f"{color}{resize}format=yuv420p,setsar=1[play];"
        "[1:v]scale=out_color_matrix=bt709,format=yuv420p,loop=loop=-1:size=1:start=0,"
        "setpts=N/(60*TB),split=2[t][b];"
        "[t]crop=1080:248:0:0[top];[b]crop=1080:1056:0:864[bottom];"
        "color=c=0x335a52:s=1080x8:r=60[track];color=c=0xd9fa64:s=1080x8:r=60[lime];"
        f"[track][lime]overlay=x='-1080+1080*n/{count}':y=0[timer];"
        "[top][play][timer][bottom]vstack=inputs=4:shortest=1,setsar=1[out]")
    codec = (["libx264", "-preset", "veryfast", "-crf", "19", "-threads", "4"] if software else
             ["h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "22", "-b:v", "0",
              "-spatial-aq", "1", "-aq-strength", "6"])
    sp.run(FF + decoder + source + ["-framerate", "60", "-i", stem.with_suffix(".png"),
           "-filter_complex_threads", "3", "-filter_complex", chain, "-map", "[out]",
           "-an", "-map_metadata", "-1", "-frames:v", str(count), "-r", "60", "-c:v", *codec,
           "-maxrate", "5200k", "-bufsize", "6500k", "-bf", "2", "-g", "120", "-profile:v", "high",
           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries",
           "bt709", "-video_track_timescale", "60000", stem.with_suffix(".mp4")], check=True)
    # Fade only the edges. Joining PCM before a single AAC encode avoids gaps at cuts.
    raw = sp.check_output(FF + source + ["-map", "0:a:0", "-vn", "-ac", "2",
                          "-af", "aresample=48000:async=1:first_pts=0", "-f", "s16le", "-"])
    part = np.frombuffer(raw, "<i2").reshape(-1, 2)[first*SAMPLES:(first+count)*SAMPLES].copy()
    if len(part) != count*SAMPLES:
        raise ValueError(f"Short audio in segment {row['ix']}. Check the cut and the recording.")
    fade_in = 2400 if row["lead"] or row["begin"] == game["offset"] else 960
    fade_out = 4320 if row["lead"] or row["end"] == game["limit"] else 960
    if row["end"] == plan["total"]:
        fade_out = 12000
    for samples, size in ((part, fade_in), (part[::-1], fade_out)):
        n = min(len(part)//2, size)
        samples[:n] = np.rint(samples[:n] * np.linspace(0, 1, n)[:, None])
    return part.tobytes()


def chapters(plan):
    for r in plan["rows"][:plan["picks"]]:
        yield r["begin"], r["end"], f"精选 {r['ix']} · 第 {r['no']} 场 · 第 {r['rally']} 回合"
    for g in plan["games"]:
        title = f"第 {g['no']} 场 · {g['mode']}"
        if g["score"] is not None:
            title += f" · 终场 {g['score'][0]}∶{g['score'][1]}"
        yield g["offset"], g["limit"], title


def assemble(plan, folder, video):
    listing = ["ffconcat version 1.0"]
    for r in plan["rows"]:
        # Round absolute boundaries once, never add rounded per-clip durations.
        us = round(r["end"]*1_000_000/FPS) - round(r["begin"]*1_000_000/FPS)
        listing.extend([f"file {r['ix']:06d}.mp4", f"duration {us/1_000_000:.6f}"])
    (folder/"join.txt").write_text("\n".join(listing)+"\n", encoding="ascii")
    marks = [";FFMETADATA1"]
    for a, b, label in chapters(plan):
        title = "".join("\\"+c if c in "\\;#=" else c for c in " ".join(label.split()))
        marks.extend(["[CHAPTER]", "TIMEBASE=1/60000", f"START={a*1000}", f"END={b*1000}", "title="+title])
    (folder/"marks.txt").write_text("\n".join(marks)+"\n", encoding="utf8")
    sp.run(FF + ["-f", "concat", "-safe", "1", "-i", "join.txt", "-i", "sound.wav",
                 "-f", "ffmetadata", "-i", "marks.txt", "-map", "0:v:0", "-map", "1:a:0",
                 "-map_metadata", "2", "-map_chapters", "2", "-c:v", "copy",
                 "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                 "-c:a", "aac", "-b:a", "176k", "-video_track_timescale", "60000",
                 "-movflags", "+faststart", video], cwd=folder, check=True)


def render(plan, folder, out, software):
    workers = 1 if software else 2
    with wave.open(str(folder/"sound.wav"), "wb") as wav, ThreadPoolExecutor(workers) as pool:
        wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        rows = plan["rows"]
        for pos in range(0, len(rows), 12):
            batch = rows[pos:pos+12]
            for sound in pool.map(lambda r: clip(plan, r, folder, software), batch):
                wav.writeframes(sound)
            print(f"Rendered {pos + len(batch)}/{len(rows)} clips", flush=True)
    assemble(plan, folder, out/"matches.mp4")
    r = plan["rows"][0]
    g = plan["games"][r["no"]-1]
    video_filter = (COLOR if g["hlg"] else "") + "format=rgb24"
    data = sp.check_output(FF + ["-ss", str((r["a"]+r["b"])/(2*FPS)), "-i", g["source"],
                           "-vf", video_filter, "-frames:v", "1", "-c:v", "png", "-f", "image2pipe", "-"])
    with Image.open(BytesIO(data)) as frame:
        graphics.cover(plan, frame).save(out/"cover.jpg", quality=94, subsampling=0)
    # Only display fields go into the local player. Do not embed source paths or raw manifests.
    public = dict(plan, games=[{k:v for k,v in g.items() if k not in ("source","codec","hlg","fps")}
                                for g in plan["games"]],
                  rows=[{k:r[k] for k in ("begin","rally","no","lead","side","note","star")} for r in rows])
    data = json.dumps(public, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("player.html").read_text(encoding="utf8")
    (out/"review.html").write_text(template.replace("__PLAN__", data), encoding="utf8")

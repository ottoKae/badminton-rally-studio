"""Encode the diary cover and each rally on the same 60 Hz picture and audio clock."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
import wave

import numpy as np

from . import graphics, poster
from .plan import FPS

FF = ["ffmpeg", "-v", "error", "-xerror", "-y", "-nostdin"]
COLOR = "format=yuv420p10le,zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,"
SAMPLES = 48000 // FPS


def encode(inputs, filters, frames, software, path):
    codec = (["libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4"] if software else
             ["h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "17", "-b:v", "0"])
    sp.run(FF + inputs + ["-filter_complex_threads", "3", "-filter_complex", filters, "-map", "[out]",
           "-an", "-map_metadata", "-1", "-map_chapters", "-1", "-frames:v", str(frames),
           "-r", "60", "-fps_mode", "cfr", "-c:v", *codec, "-maxrate", "10M", "-bufsize", "16M",
           "-bf", "2", "-g", "120", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_trc", "bt709", "-color_primaries", "bt709",
           "-video_track_timescale", "60000", "-movie_timescale", "240000", path], check=True)


def plates(plan, row, temp):
    """Only rasterize the changing frames. Hold the last image through its end timestamp."""
    lines = ["ffconcat version 1.0"]
    count = row["end"] - row["begin"]
    total = 0
    for i, (im, duration) in enumerate(graphics.transitions(plan, row)):
        name = f"f{i}.png"
        im.save(temp/name, compress_level=1)
        lines.extend(["file "+name, "option framerate 60", f"duration {duration/FPS:.12f}"])
        total += duration
    if total != count:
        raise ValueError("Graphics do not span the rally")
    lines.extend(["file "+name, "option framerate 60"])
    (temp/"plates.txt").write_text("\n".join(lines)+"\n", encoding="ascii")
    on, off = bytes.fromhex(graphics.GREEN[1:]), bytes.fromhex("ced5cf")
    with (temp/"progress.rgb").open("wb") as f:
        for n in range(1, count+1):
            x = round(1080*n/count)
            f.write(on*x + off*(1080-x))


def clip(plan, row, folder, software):
    game = plan["games"][row["no"]-1]
    seek = max(0, row["a"]//FPS - 1)
    first = row["a"] - seek*FPS
    count = row["end"] - row["begin"]
    source = ["-ss", str(seek), "-t", str(count/FPS+3), "-i", game["source"]]
    # Wide games keep the sidelines. Both framings share the same score and grid coordinates.
    wide = game["wide"]
    size = "1080x608" if wide else "1216x684"
    resize = "scale="+size+":flags=lanczos,"
    decoder = []
    if not software and game["codec"] in ("hevc", "h264"):
        decoder = ["-hwaccel", "cuda", "-c:v", game["codec"]+"_cuvid", "-resize", size]
        resize = ""
    color = COLOR if game["hlg"] else ""
    crop = "" if wide else "crop=1080:684:68:0,"
    pad = "pad=1080:1052:0:38:color=0xf4f5f2," if wide else ""
    top = "pad=1080:254:0:0:color=0xf4f5f2," if wide else ""
    clock = "setsar=1,settb=1/60,setpts=N"
    rgb = "scale=out_color_matrix=bt709,format=yuv420p,"
    chain = (
        f"[0:v:0]fps={game['fps']}:start_time=0,fps=60:start_time=0,"
        f"trim=start_frame={first}:end_frame={first+count},"
        f"{color}{resize}{crop}format=yuv420p,{clock}[play];"
        f"[1:v]format=rgb24,{pad}{rgb}fps=60:start_time=0,trim=end_frame={count},{clock}[bt];"
        f"[2:v]scale=1080:6:flags=neighbor:out_color_matrix=bt709,format=yuv420p,{clock}[bar];"
        f"[3:v]format=rgb24,{top}{rgb}loop=loop={count-1}:size=1:start=0,{clock}[hd];"
        "[hd][play][bar][bt]vstack=inputs=4:shortest=1,setsar=1[out]")
    with TemporaryDirectory(dir=folder) as temp:
        temp = Path(temp)
        plates(plan, row, temp)
        inputs = decoder + source + [
            "-threads", "2", "-f", "concat", "-safe", "0", "-i", temp/"plates.txt",
            "-f", "rawvideo", "-s", "1080x1", "-pixel_format", "rgb24", "-framerate", "60",
            "-i", temp/"progress.rgb", "-framerate", "60", "-i", folder/"header.png"]
        encode(inputs, chain, count, software, folder/f"{row['ix']:06d}.mp4")

    # Joining PCM before one AAC encode avoids priming gaps between clips.
    raw = sp.check_output(FF + source + ["-map", "0:a:0", "-vn", "-ac", "2",
                          "-af", "aresample=48000:async=1:first_pts=0", "-f", "s16le", "-"])
    part = np.frombuffer(raw, "<i2").reshape(-1, 2)[first*SAMPLES:(first+count)*SAMPLES].copy()
    if len(part) != count*SAMPLES:
        raise ValueError(f"Short audio in segment {row['ix']}. Check the cut and the recording.")
    for samples, size in ((part, 576), (part[::-1], 2400 if row["end"] == plan["total"] else 960)):
        n = min(len(part)//2, size)
        samples[:n] = np.rint(samples[:n] * np.linspace(0, 1, n)[:, None])
    return part.tobytes()


def chapters(plan):
    label = f"封面 · {plan['player']}羽球日记 · {plan['issue']}"
    yield 0, plan["cover_frames"], " ".join(label.split())
    for r in plan["rows"][:plan["picks"]]:
        yield r["begin"], r["end"], f"多拍精选 {r['ix']:02d} · 第 {r['no']:02d} 场 · 第 {r['rally']:02d} 回合"
    for g in plan["games"]:
        title = f"第 {g['no']:02d} 场 · {g['mode']}"
        ours = " / ".join(filter(None, [plan["player"], g["partner"]]))
        theirs = " / ".join(g["opponents"])
        score = "∶".join(map(str, g["score"])) if g["score"] else "VS"
        if theirs:
            title += f" · {ours} {score} {theirs}"
        elif g["score"]:
            title += " · 终场 " + score
        yield g["offset"], g["limit"], " ".join(title.split())


def assemble(plan, folder, video):
    listing = ["ffconcat version 1.0", "file 000000.mp4", f"duration {plan['cover_frames']/FPS:.6f}"]
    for r in plan["rows"]:
        # Round absolute boundaries once, never add rounded per-clip durations.
        us = round(r["end"]*1_000_000/FPS) - round(r["begin"]*1_000_000/FPS)
        listing.extend([f"file {r['ix']:06d}.mp4", f"duration {us/1_000_000:.6f}"])
    (folder/"join.txt").write_text("\n".join(listing)+"\n", encoding="ascii")
    marks = [";FFMETADATA1"]
    for a, b, label in chapters(plan):
        title = "".join("\\"+c if c in "\\;#=" else c for c in label)
        marks.extend(["[CHAPTER]", "TIMEBASE=1/60000", f"START={a*1000}", f"END={b*1000}", "title="+title])
    (folder/"marks.txt").write_text("\n".join(marks)+"\n", encoding="utf8")
    audio = ("volume=4.5dB,aresample=192000,alimiter=limit=0.64:attack=5:release=90:level=0:latency=1,"
             f"aresample=48000,atrim=end_sample={plan['total']*SAMPLES},asetpts=PTS-STARTPTS")
    sp.run(FF + ["-f", "concat", "-safe", "1", "-i", "join.txt", "-i", "sound.wav",
                 "-f", "ffmetadata", "-i", "marks.txt", "-map", "0:v:0", "-map", "1:a:0",
                 "-map_metadata", "2", "-map_chapters", "2", "-c:v", "copy",
                 "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                 "-af", audio, "-c:a", "aac", "-b:a", "224k", "-video_track_timescale", "60000",
                 "-movie_timescale", "240000", "-use_editlist", "1", "-movflags", "+faststart", video],
           cwd=folder, check=True)


def render(plan, folder, out, software):
    count = plan["cover_frames"]
    slide = poster.cover(plan, height=1920)
    slide.save(folder/"title.png")
    slide.crop((0, 240, 1080, 1680)).save(out/"cover.jpg", quality=94, subsampling=0)
    encode(["-framerate", "60", "-i", folder/"title.png"],
           f"[0:v]scale=out_color_matrix=bt709,format=yuv420p,setsar=1,loop=loop={count-1}:size=1:start=0,"
           "settb=1/60,setpts=N[out]", count, software, folder/"000000.mp4")
    graphics.header(plan).save(folder/"header.png")
    workers = 1 if software else 2
    with wave.open(str(folder/"sound.wav"), "wb") as wav, ThreadPoolExecutor(workers) as pool:
        wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(count*SAMPLES*4))
        rows = plan["rows"]
        for pos in range(0, len(rows), 12):
            batch = rows[pos:pos+12]
            for sound in pool.map(lambda r: clip(plan, r, folder, software), batch):
                wav.writeframes(sound)
            print(f"Rendered {pos + len(batch)}/{len(rows)} clips", flush=True)
    assemble(plan, folder, out/"matches.mp4")
    # Only presentation fields go into the offline player.
    public = {k:plan[k] for k in ("title", "issue", "player", "picks", "cover_frames", "header", "total")}
    public["games"] = [{k:g[k] for k in ("no", "mode", "round", "partner", "opponents", "score",
                                          "count", "offset", "limit", "recap")} for g in plan["games"]]
    public["rows"] = [{k:r[k] for k in ("begin", "rally", "no", "lead", "note", "star")} for r in rows]
    data = json.dumps(public, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("player.html").read_text(encoding="utf8")
    (out/"review.html").write_text(template.replace("__PLAN__", data), encoding="utf8")

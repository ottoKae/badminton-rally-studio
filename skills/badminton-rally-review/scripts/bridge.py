"""Use verified cut-badminton plans and Court Notes frame sheets on one timeline.
Python 3.9+, Pillow, ffprobe, ffmpeg. Source times are unpadded decimal seconds.
python bridge.py INPUT.MP4 rallies.csv NEW_FOLDER [--fetch] [--plan-only]
python bridge.py INPUT.MP4 - NEW_FOLDER --scan [--crop 1696:864:144:0]
CSV: id,start,end,server,winner. A/B = fixed teams. ? prevents inference.
An EMPTY winner uses the next confirmed server, except across a declared break.
Optional: gap_before,new_game,boundary_uncertain,server_uncertain,note,status.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import urllib.request

BASE = Path(__file__).resolve().parent
CUT = "alejandrapeteksano-ctrl/badminton-ai"
NOTES = "chinmay-dhok/court-notes-ai-coach"
PINS = {CUT: "c6f635ac4454c241f117d71b38ae092417795ee9",
        NOTES: "64216c28bda4300d08a92c2372d2197f59489b11"}
FILES = {
    (CUT, "scripts/cut.py"): "9738acb1e962c82a4e9a61ab38041223451ef17c31acb34a64aee5461fb4c029",
    (CUT, "config.json"): "b2f62ee2ca57512502f9483605e2ff55c1bf241b05f13b50fe94cfca24af9989",
    (NOTES, "scripts/03_dense_frames.py"): "14e71b88e4c87bc1a8eb5269463aa44f30fc529efbb546bf12c1db0b4d31c2c3",
    (NOTES, "scripts/10_rally_sheets.py"): "7a368bc2d92c7ebbc712e6f3ff337f00ecb2be610d12690cb588113d0da1bd55",
    (NOTES, "LICENSE"): "6a857ee7b778bc0be28e6dc1fb0b22342ea3ef774e29bdf0b08e515544545a71",
}


def sources(fetch):
    for (repo, name), expected in FILES.items():
        dst = BASE / repo.split("/")[1] / name
        if dst.exists():
            data = dst.read_bytes()
        elif fetch:
            url = f"https://raw.githubusercontent.com/{repo}/{PINS[repo]}/{name}"
            with urllib.request.urlopen(url, timeout=30) as response:
                data = response.read()
        else:
            raise FileNotFoundError(f"{dst} missing. Add --fetch to retrieve pinned sources.")
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Source integrity check failed: {dst}")
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)


def call(repo, script, *args):
    path = BASE / repo.split("/")[1] / "scripts" / script
    subprocess.run([sys.executable, "-B", str(path), *map(str, args)], check=True)


def import_rows(table):
    summary = table.parent/'summary.json'
    no_score = summary.exists() and json.loads(summary.read_text(encoding='utf-8-sig')).get('score_mode') == 'off'
    records = []
    with table.open(encoding="utf-8-sig", newline="") as stream:
        for i, r in enumerate(csv.DictReader(stream), 1):
            if int(r["id"].strip().upper().removeprefix("R")) != i:
                raise ValueError(f"Expected chronological id {i}")
            s, w = r["server"].strip().upper(), r["winner"].strip().upper()
            if no_score:
                w = '?'
            data = dict(start_sec=float(r["start"]), end_sec=float(r["end"]),
                        server=None if s in ("", "?") else s,
                        winner=None if w in ("", "?", "LET") else w,
                        note=r.get("note", ""))
            status = r.get("status", "").lower().strip()
            if no_score:
                status = 'unclear'
            data["status"] = status or {"?": "unclear", "LET": "let"}.get(w, "point")
            for col in ["gap_before", "new_game", "boundary_uncertain", "server_uncertain"]:
                data[col] = r.get(col, "").lower().strip() in ("1", "true", "yes", "y")
            records.append(data)
    return {"square": False, "rallies": records}


def strip(frames, dest, fps, start):
    # Court Notes builds 432x328 tiles for all inputs. Re-tile its source frames
    # without changing aspect ratio. The labels are sample bins, not native PTS.
    from PIL import Image, ImageDraw, ImageFont
    if not frames:
        raise RuntimeError(f"No frames for {dest.name}")
    with Image.open(frames[0]) as sample:
        width = 396
        height = round(sample.height * width / sample.width)
    cols = 4 if fps == 6 else 5
    board = Image.new("RGB", ((width+2)*cols, (height+2)*math.ceil(len(frames)/cols)), "#112130")
    draw = ImageDraw.Draw(board)
    try:
        font = ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    for i, f in enumerate(frames):
        x, y = (i % cols)*(width+2), (i//cols)*(height+2)
        with Image.open(f) as im:
            board.paste(im.resize((width, height), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle((x, y, x+126, y+20), fill="#12263c")
        draw.text((x+5, y+1), f"{dest.stem}   {start+i/fps:06.2f}s", font=font, fill="#acffea")
    board.save(dest, quality=90)
    with Image.open(dest) as check:
        check.verify()


def dense(args, rows):
    evidence = args.out / "evidence"
    evidence.mkdir()
    audit = []
    for row in rows:
        label = f"R{row['number']:03d}"
        if args.ids and row["number"] not in args.ids:
            continue
        stop = row["clip_out"]
        begin = max(row["clip_in"], stop - args.window)
        interval = f"{label}:{begin:.6f}:{stop-begin:.6f}"
        with tempfile.TemporaryDirectory(dir=args.out) as tmp:
            call(NOTES, "03_dense_frames.py", args.video, tmp, "src", "--windows", interval,
                 "--fps", args.fps, *(["--crop", args.crop] if args.crop else []))
            frames = sorted(Path(tmp).glob(f"src_*_{label}.jpg"))
            if abs(len(frames) - (stop-begin)*args.fps) > 1.01:
                raise RuntimeError(f"Unexpected sample count for {label}")
            strip(frames, evidence / (label + ".jpg"), args.fps, begin)
            audit.append(dict(rally=label, start=begin, stop=stop, frames=len(frames)))
    if not audit:
        raise ValueError("No selected rally")
    return audit


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument("table", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--fetch", action="store_true", help="download missing pinned project files")
    ap.add_argument("--scan", action="store_true", help="only make full-video 2 fps sheets")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--crop", help="W:H:X:Y, e.g. 1696:864:144:0")
    ap.add_argument("--ids", type=int, nargs="+", help="make dense sheets only for these IDs")
    ap.add_argument("--fps", type=int, choices=(6, 15), default=6)
    ap.add_argument("--window", type=float, default=4.0, help="seconds ending 0.5 s after play")
    a = ap.parse_args()
    if a.crop and not re.fullmatch(r"\d+:\d+:\d+:\d+", a.crop):
        ap.error("Expected W:H:X:Y")
    if not 0 < a.window <= 10:
        ap.error("Expected window in (0,10]")
    sources(a.fetch)
    args = subprocess.list2cmdline(["python", *sys.argv])
    meta = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                      "-show_entries", "stream=width,height:format=duration", "-of", "json", a.video]))
    log = dict(command=args, input=a.video.name, bytes=a.video.stat().st_size, probe=meta,
               python=platform.python_version(), upstream=PINS, random_seed=None,
               ffmpeg=subprocess.check_output(["ffmpeg", "-version"]).decode().splitlines()[0])
    if not a.plan_only or a.scan:
        import PIL
        log["pillow"] = PIL.__version__
    a.out.mkdir(parents=True, exist_ok=True)
    if any(a.out.iterdir()):
        ap.error("Choose an empty output directory")
    if a.scan:
        stream = meta["streams"][0]
        crop = a.crop or f"{stream['width']}:{stream['height']}:0:0"
        call(NOTES, "10_rally_sheets.py", a.video, a.out, "--crop", crop, "--fps", "2",
             "--width", "324", "--cols", "5", "--rows", "10")
        count = len(list((a.out / "frames").glob("c*.jpg")))
        sheets = len(list(a.out.glob("s*.jpg")))
        if abs(count - float(meta["format"]["duration"])*2) > 1 or sheets != math.ceil(count/50):
            raise RuntimeError("Scan frame count mismatch")
        log.update(criteria="2 fps, +/- 1 sample, 50 tiles per sheet", frames=count, sheets=sheets)
    else:
        payload = import_rows(a.table)
        events = a.out / "events.json"
        events.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        call(CUT, "cut.py", a.video, "--rallies", events, "--plan-only", "--out", a.out)
        rows = json.loads((a.out / "match.json").read_text(encoding="utf-8"))["rallies"]
        with (a.out / "gaps.csv").open(encoding="utf-8-sig", newline="") as file:
            gaps = list(csv.DictReader(file))
        with (a.out / "score.csv").open(encoding="utf-8-sig", newline="") as file:
            if len(list(csv.DictReader(file))) != len(payload["rallies"]):
                raise RuntimeError("Score count mismatch")
        total = sum(x["landing"]-x["serve"] for x in rows)
        total += sum(float(x["to_sec"])-float(x["from_sec"]) for x in gaps)
        if abs(total-float(meta["format"]["duration"])) > .002:
            raise RuntimeError("Intervals and gaps do not cover source")
        log.update(criteria="Row count, intervals + gaps within 2 ms, any requested JPEGs readable and within 1 frame",
                   csv_sha256=hashlib.sha256(a.table.read_bytes()).hexdigest(), rallies=len(rows),
                   gaps=len(gaps), total_seconds=total, review=[x["number"] for x in rows if x["review"]])
        if not a.plan_only:
            log.update(fps=a.fps, sheets=dense(a, rows), labels="source seconds, start of sampling interval")
    log["status"] = "pass"
    (a.out / "stage-run.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

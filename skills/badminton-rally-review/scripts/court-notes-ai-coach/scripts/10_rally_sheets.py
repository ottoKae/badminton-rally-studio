#!/usr/bin/env python3
"""Rally sheets: every frame of a game at a fixed rate on timestamped sheets, for logging rallies in order.

usage:
  10_rally_sheets.py VIDEO OUT_DIR --crop W:H:X:Y [--fps 2] [--width 384] [--cols 5] [--rows 14] [--budget 0]

Extracts in 60 s chunks and is resumable: re-run the same command to continue after a timeout
(--budget N stops cleanly after about N seconds; 0 = no limit). Sheets are written once all chunks exist.
4K HEVC decodes slowly: allow 40 to 75 s of work per minute of video on a small machine (a 12 minute game took six resumed runs).
Pick the crop so both pairs and the floor in front of the near pair are in view (landscape 4K example: 2600:1150:800:1000).
Read every sheet in order and log rallies per references/rally_log_method.md. OUT_DIR/frames is intermediate and can be deleted once the sheets exist.
"""
import argparse, glob, os, subprocess, time
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('video'); ap.add_argument('out')
ap.add_argument('--crop', required=True); ap.add_argument('--fps', type=float, default=2)
ap.add_argument('--width', type=int, default=384); ap.add_argument('--cols', type=int, default=5); ap.add_argument('--rows', type=int, default=14)
ap.add_argument('--budget', type=float, default=0)
a = ap.parse_args()
fr = os.path.join(a.out, 'frames'); os.makedirs(fr, exist_ok=True)
dur = float(subprocess.run(['ffprobe', '-v', 'error', '-analyzeduration', '0', '-probesize', '5000000', '-show_entries', 'format=duration',
                            '-of', 'csv=p=0', a.video], capture_output=True, text=True).stdout.strip())
t0 = time.time(); complete = True
for s in range(0, int(dur) + 1, 60):
    mark = os.path.join(fr, f'done_{s}')
    if os.path.exists(mark): continue
    if a.budget and time.time() - t0 > a.budget: complete = False; print('budget reached at', s, '- run again to continue'); break
    subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(s), '-t', '60', '-i', a.video, '-vf', f'crop={a.crop},fps={a.fps},scale={a.width}:-2',
                    '-q:v', '5', '-start_number', '0', '-y', os.path.join(fr, f'c{s}_%03d.jpg')], check=True)
    open(mark, 'w').close(); print('chunk', s, 'done', round(time.time() - t0), 's')
if complete:
    frames = []
    for m in sorted(glob.glob(os.path.join(fr, 'done_*')), key=lambda p: int(p.rsplit('_', 1)[1])):
        s = int(m.rsplit('_', 1)[1])
        for f in sorted(glob.glob(os.path.join(fr, f'c{s}_*.jpg'))): frames.append((s + int(f[-7:-4]) / a.fps, f))
    W, H = Image.open(frames[0][1]).size; per = a.cols * a.rows
    for k in range(0, len(frames), per):
        im = Image.new('RGB', (W * a.cols, H * a.rows)); d = ImageDraw.Draw(im)
        for i, (t, f) in enumerate(frames[k:k + per]):
            x, y = (i % a.cols) * W, (i // a.cols) * H; im.paste(Image.open(f), (x, y))
            d.rectangle([x, y, x + 52, y + 13], fill=0); d.text((x + 3, y + 1), f'{int(t // 60)}:{t % 60:04.1f}', fill=(255, 255, 0))
        im.save(os.path.join(a.out, f's{k // per:02d}.jpg'), quality=78)
    print(len(frames), 'frames on', -(-len(frames) // per), 'sheets in', a.out)

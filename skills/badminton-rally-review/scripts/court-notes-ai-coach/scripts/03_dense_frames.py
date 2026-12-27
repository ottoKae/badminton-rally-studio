#!/usr/bin/env python3
"""Pass 2: dense frames (4-10 fps) around the moments that matter, named by video + timestamp,
plus a labelled strip per window so you can read a whole moment in one image.

usage:
  03_dense_frames.py VIDEO OUT_DIR TAG --windows "label:start:dur[,label:start:dur...]" [--fps 5] [--crop W:H:X:Y]

example:
  03_dense_frames.py doubles.mp4 analysis/frames doubles \
     --windows "d_smash_140:99:3,d_receive_255:174.5:4" --fps 5 --crop 1080:820:0:880

Output: OUT_DIR/<TAG>_MMmSS.SSs_<label>.jpg per frame and OUT_DIR/_strips/<label>.jpg.
Pick windows at: the opponent's hit (split-step timing), the player's preparation and contact, the recovery.
"""
import argparse, os, subprocess, re, glob
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('video'); ap.add_argument('out'); ap.add_argument('tag')
ap.add_argument('--windows', required=True)
ap.add_argument('--fps', type=float, default=5)
ap.add_argument('--crop', default=None)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True); sd = os.path.join(a.out, '_strips'); os.makedirs(sd, exist_ok=True)

for win in a.windows.split(','):
    label, start, dur = win.split(':'); start = float(start); dur = float(dur)
    tmp = os.path.join(a.out, f'.tmp_{label}'); os.makedirs(tmp, exist_ok=True)
    for f in glob.glob(tmp + '/*'): os.remove(f)
    vf = (f'crop={a.crop},' if a.crop else '') + f'fps={a.fps}'
    subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', a.video, '-t', str(dur), '-vf', vf,
                    '-q:v', '3', '-y', os.path.join(tmp, 'x_%03d.jpg')], check=True)
    files = []
    for i, f in enumerate(sorted(glob.glob(tmp + '/x_*.jpg'))):
        t = start + i / a.fps; m = int(t // 60)
        name = f'{a.tag}_{m:02d}m{t - m * 60:05.2f}s_{label}.jpg'
        os.replace(f, os.path.join(a.out, name)); files.append(os.path.join(a.out, name))
    os.rmdir(tmp)
    # strip
    w, h = 432, 328; cols = 5; rows = -(-len(files) // cols)
    im = Image.new('RGB', (w * cols, h * rows)); d = ImageDraw.Draw(im)
    for i, f in enumerate(files):
        x, y = (i % cols) * w, (i // cols) * h
        im.paste(Image.open(f).resize((w, h)), (x, y))
        ts = re.search(r'_(\d\dm[\d.]+s)_', f).group(1)
        d.rectangle([x, y, x + 110, y + 18], fill=0); d.text((x + 3, y + 3), ts, fill=(255, 255, 0))
    im.save(os.path.join(sd, f'{label}.jpg'), quality=82)
    print(label, len(files), 'frames')

"""Local phone motion edit. Call render(video, data, dest, ambience=room_time_s)."""
from bisect import bisect_left
from contextlib import ExitStack
from functools import lru_cache
import json
import math
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


W, H, FPS, HOLD = 1080, 1920, 30, 24
BG, WHITE, MINT = (12, 41, 38), (245, 250, 248), (164, 196, 188)
LIME, TEAL, GOLD = (220, 250, 117), (92, 235, 221), (255, 206, 104)
LINE = (52, 83, 77)
FF = ['ffmpeg', '-nostdin', '-v', 'error']


@lru_cache(maxsize=36)
def _font(size, bold):
    try:
        f = ImageFont.truetype('C:/Windows/Fonts/NotoSansSC-VF.ttf', size)
        f.set_variation_by_axes([800 if bold else 520])
        return f
    except (OSError, AttributeError):
        return ImageFont.truetype('msyhbd.ttc' if bold else 'msyh.ttc', size)


def _label(draw, x, y, text, size=36, color=WHITE, bold=False, width=792, align='l'):
    for n in range(size, 27, -1):
        f = _font(n, bold)
        if f.getlength(text) <= width:
            break
    else:
        raise ValueError(f'Shorten this motion label: {text}')
    _, top, _, bottom = f.getbbox(text, anchor='ls')
    draw.text((x, round(y-(top+bottom)/2)), text, color, f, anchor=align+'s')


def _cue(draw, text):
    text = ' '.join(text.split())
    # Prefer a sentence break between two lines, with no orphan punctuation.
    for size in range(44, 31, -1):
        f = _font(size, False)
        if f.getlength(text) <= 792:
            _label(draw, 144, 1365, text, size)
            return
        possible = [i for i in range(1, len(text)) if text[i] not in '。！？，、）'
                    and max(f.getlength(text[:i]), f.getlength(text[i:])) <= 792]
        if possible:
            k = min(possible, key=lambda i: (text[i-1] not in '。，！？', abs(i-len(text)/2)))
            _label(draw, 144, 1332, text[:k], size)
            _label(draw, 144, 1398, text[k:], size)
            return
    raise ValueError(f'Shorten this motion cue: {text}')


def _clock(seconds):
    n = round(seconds*100)
    return f'{n//6000:02d}:{n//100%60:02d}.{n%100:02d}'


def _panel(data, plan, index):
    part = plan[index]
    clips = [data['clips'][i] for i in part['indices']]
    pair = len(clips) == 2
    base = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(base)
    # All text stays in the portrait centre crop, including the comparison strip.
    d.line((149, 139, 168, 106, 191, 127), LIME, 5)
    for x, y in [(149, 139), (168, 106), (191, 127)]:
        d.ellipse((x-7, y-7, x+7, y+7), LIME)
    _label(d, 217, 124, '同步对照' if pair else '个人动作复盘', 40, LIME, True)
    _label(d, 936, 124, f'0.5× 慢放     {index+1:02d} / {len(plan):02d}', 35, MINT, True, 376, 'r')
    if pair:
        for y, c, ink in zip([224, 868], clips, [LIME, TEAL]):
            _label(d, 144, y, f"第 {c['id']:02d} 回合", 44, ink, True, 206)
            _label(d, 382, y, c['title'], 41, WHITE, True, 554)
        panels = [(280, 532), (924, 532)]
    else:
        c = clips[0]
        _label(d, 144, 232, f"第 {c['id']:02d} 回合", 56, WHITE, True, 272)
        _label(d, 452, 235, c['kind'], 40, LIME, True, 206)
        _label(d, 936, 235, '原片 '+_clock(c['t']), 33, MINT, False, 258, 'r')
        _label(d, 144, 1224, c['title'], 58, LIME, True)
        _cue(d, c['cue'])
        d.line((144, 1469, 936, 1469), LINE, 2)
        _label(d, 144, 1534, data['player'], 36, MINT)
        panels = [(302, 738)]
    for x, color, title in [(144, LIME, '肩臂'), (337, TEAL, '髋腿')]:
        d.line((x, 1636, x+45, 1636), color, 6)
        for cx in (x+5, x+40):
            d.ellipse((cx-8, 1628, cx+8, 1644), fill=color)
        _label(d, x+63, 1636, title, 33, WHITE, True)
    _label(d, 936, 1636, '仅标出可辨关节', 32, MINT, False, 374, 'r')
    d.line((144, 1708, 936, 1708), LINE, 2)
    for x, compare, title, color in [(144, False, '逐拍慢放', LIME), (573, True, '同步对照', TEAL)]:
        first = next((p for p in plan if (len(p['indices']) == 2) == compare), None)
        if first:
            sec = first['start']//FPS
            _label(d, x, 1798, f'{title}   {sec//60:02d}:{sec%60:02d}', 36,
                   color if compare == pair else MINT, compare == pair, 360)
    return base, panels


def _crop(clip, meta, height):
    sw, sh = meta['width'], meta['height']
    boxes = np.asarray([f['box'] for f in clip['frames']], float)
    x0, y0 = boxes[:, :2].min(axis=0)
    x1, y1 = boxes[:, 2:].max(axis=0)
    margin = np.median(boxes[:, 3]-boxes[:, 1])
    ratio = W/height
    h = min(max(y1-y0+.66*margin, (x1-x0+margin)/ratio), sh, sw/ratio)
    w, h = int(h*ratio/2)*2, int(h/2)*2
    if w <= 0 or h <= 0 or x1-x0 > w or y1-y0 > h:
        raise ValueError('Review motion boxes or shorten the selection')
    x = int(np.clip((x0+x1-w)/2, 0, sw-w)/2)*2
    y = int(np.clip((y0+y1-h)/2, 0, sh-h)/2)*2
    return x, y, w, h


def _reader(stack, video, meta, crop, start, count):
    x, y, w, h = crop
    # Seek before the first sample and align by presentation time, not frame number.
    # This also handles variable-rate phone recordings.
    seek = max(0, start-.2)
    vf = [f'setpts=PTS-{start-seek:.9f}/TB', 'fps=60:start_time=0:round=near',
          f'crop={w}:{h}:{x}:{y}']
    if meta.get('color_transfer') == 'arib-std-b67':
        vf += ['zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720', 'format=yuv420p']
    vf += ['scale=in_color_matrix=bt709:out_range=pc', 'format=rgb24']
    args = FF+['-ss', f'{seek:.9f}', '-threads', '3', '-i', str(video), '-map', '0:v:0',
               '-filter_threads', '2', '-vf', ','.join(vf), '-frames:v', str(count),
               '-f', 'rawvideo', 'pipe:1']
    return stack.enter_context(sp.Popen(args, stdout=sp.PIPE))


def _landmarks(frames, times, t):
    i = bisect_left(times, t)
    nearest = min((j for j in (i-1, i) if 0 <= j < len(times)), key=lambda j: abs(times[j]-t))
    if abs(times[nearest]-t) < .001:
        return frames[nearest]['pose']
    if i == 0 or i == len(times) or times[i]-times[i-1] > .05:
        return {}
    # Only bridge adjacent accepted samples, never bridge an occlusion.
    a, b = frames[i-1]['pose'], frames[i]['pose']
    mix = (t-times[i-1])/(times[i]-times[i-1])
    return {k: (1-mix)*np.asarray(a[k][:2])+mix*np.asarray(b[k][:2]) for k in a.keys() & b.keys()}


def _view(reader, crop, height, pose):
    x, y, w, h = crop
    buf = reader.stdout.read(w*h*3)
    if len(buf) != w*h*3:
        raise RuntimeError('Source ended during a motion clip')
    view = cv2.resize(np.frombuffer(buf, np.uint8).reshape(h, w, 3),
                      (W, height), interpolation=cv2.INTER_CUBIC)
    xy = {int(k): (round((v[0]-x)*W/w), round((v[1]-y)*height/h)) for k, v in pose.items()}
    limbs = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
             (11, 23), (12, 24), (23, 24), (23, 25), (25, 27), (24, 26), (26, 28)]
    visible = [(a, b) for a, b in limbs if a in xy and b in xy]
    for thick, outline in [(9, True), (5, False)]:
        for a, b in visible:
            color = LIME if b < 23 else TEAL
            cv2.line(view, xy[a], xy[b], BG if outline else color, thick, cv2.LINE_AA)
    for j in sorted({v for edge in visible for v in edge}):
        cv2.circle(view, xy[j], 9, BG, -1, cv2.LINE_AA)
        cv2.circle(view, xy[j], 6, LIME if j < 23 else TEAL, -1, cv2.LINE_AA)
    return view


def _sequence(data):
    plan, cursor = [], 0
    for indices in [[i] for i in range(len(data['clips']))]+data.get('pairs', []):
        clips = [data['clips'][i] for i in indices]
        before = min(c['t']-c['frames'][0]['t'] for c in clips)
        after = min(c['frames'][-1]['t']-c['t'] for c in clips)
        if min(before, after) <= 0:
            raise ValueError('Each clip must span both sides of the shot marker')
        pre, post = (math.floor(s*60+.001) for s in (before, after))
        end = cursor+pre+1+post+HOLD
        plan.append(dict(start=cursor, freeze=cursor+pre, end=end, indices=indices))
        cursor = end
    return plan


def _chapter(video, data, meta, plan, index, output):
    part = plan[index]
    clips = [data['clips'][i] for i in part['indices']]
    base, panels = _panel(data, plan, index)
    pre = part['freeze']-part['start']
    count = part['end']-part['start']-HOLD
    total = plan[-1]['end']
    y = sum(panels[-1])
    with ExitStack() as stack:
        sources = []
        for c, (top, height) in zip(clips, panels):
            crop = _crop(c, meta, height)
            reader = _reader(stack, video, meta, crop, c['t']-pre/60, count)
            sources.append((reader, crop, c, [f['t'] for f in c['frames']], top, height))
        current = part['start']
        for n in range(count):
            delta = (n-pre)/60
            frame = base.copy()
            for reader, crop, c, times, top, height in sources:
                pose = _landmarks(c['frames'], times, c['t']+delta)
                frame.paste(Image.fromarray(_view(reader, crop, height, pose)), (0, top))
            d = ImageDraw.Draw(frame)
            phase, ink = (('击球前', LIME) if n < pre else
                          ('击球后', TEAL) if n > pre else ('触拍附近定格', GOLD))
            d.rectangle((0, y, W, y+9), LINE)
            d.rectangle((0, y, round(W*n/(count-1)), y+9), ink)
            k = round(W*pre/(count-1))
            d.rectangle((k-4, y-4, k+4, y+13), GOLD)
            d.ellipse((144, y+69, 164, y+89), ink)
            _label(d, 187, y+79, phase, 40, ink, True)
            _label(d, 936, y+79, f'{delta:+.2f} 秒' if n != pre else '0.00 秒',
                   39, WHITE, True, 280, 'r')
            pixels = np.array(frame)
            for _ in range(1+HOLD if n == pre else 1):
                for p in plan:
                    a, b = [round(W*p[key]/total) for key in ('start', 'end')]
                    color = LIME if len(p['indices']) == 1 else TEAL
                    pixels[-20:-4, a+2:b-2] = LINE
                    pixels[-20:-4, a+2:max(a+2, min(b-2, round(W*(current+1)/total)))] = color
                output.write(pixels)
                current += 1
        for reader, *_ in sources:
            if reader.wait():
                raise RuntimeError('Motion source decode failed')


def _ambience(video, start, path, frames):
    # Match the approved portrait replay sound. Never loop words or shoe squeaks.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from portrait.sound import _room, RATE
    rate = RATE
    length = frames*rate//FPS
    raw = sp.check_output(FF+['-ss', str(start), '-i', str(video), '-t', str(length/(2*rate)+.1),
                              '-map', '0:a:0', '-ar', str(rate), '-ac', '2', '-f', 'f32le', 'pipe:1'])
    samples = np.frombuffer(raw, '<f4').reshape(-1, 2)
    if len(samples)*2 < length:
        raise ValueError('Choose an earlier start for room tone')
    signal = _room(samples)[:length]
    signal *= min(.3, .004/(np.sqrt(np.mean(signal**2))+1e-12))
    fade = np.linspace(0, 1, min(length//2, rate//2))[:, None]
    signal[:len(fade)] *= fade
    signal[-len(fade):] *= fade[::-1]
    with wave.open(str(path), 'wb') as dst:
        dst.setparams((2, 2, rate, 0, 'NONE', 'not compressed'))
        dst.writeframes((np.clip(signal, -1, 1)*32767).astype('<i2').tobytes())


def render(video, data, dest, ambience=None):
    """Render accepted clips, then aligned comparisons. Times in returned chapters are frames."""
    video, dest = Path(video), Path(dest)
    if video.resolve() == dest.resolve() or not data['clips']:
        raise ValueError('Supply reviewed actions and a separate destination')
    meta = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                                      '-show_entries', 'stream=width,height,color_transfer',
                                      '-of', 'json', str(video)]))['streams'][0]
    plan = _sequence(data)
    total = plan[-1]['end']
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        candidate, room = Path(tmp)/'motion.mp4', Path(tmp)/'room.wav'
        args = FF+['-f', 'rawvideo', '-s', f'{W}x{H}', '-pix_fmt', 'rgb24',
                   '-framerate', str(FPS), '-i', 'pipe:0']
        if ambience is not None:
            _ambience(video, ambience, room, total)
            args += ['-i', str(room), '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'aac', '-b:a', '160k']
        args += ['-vf', 'scale=out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264',
                 '-preset', 'veryfast', '-crf', '17', '-colorspace', 'bt709', '-color_trc', 'bt709',
                 '-color_primaries', 'bt709', '-movflags', '+faststart', str(candidate)]
        with sp.Popen(args, stdin=sp.PIPE) as encoder:
            for index in range(len(plan)):
                _chapter(video, data, meta, plan, index, encoder.stdin)
        if encoder.returncode:
            raise sp.CalledProcessError(encoder.returncode, args)
        candidate.replace(dest)
    return dict(fps=FPS, frames=total, chapters=plan)

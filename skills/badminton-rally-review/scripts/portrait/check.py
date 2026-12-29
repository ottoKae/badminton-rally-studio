"""Decode the mobile export once and compare its court and commentary to the edit."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
import subprocess as sp
import sys

import numpy as np
from PIL import Image
from . import layout
from .plan import closing_frames


def _samples(path, indices, mobile):
    # Downscale the composition by exactly 4 so that neither the 608px game
    # nor the commentary panel includes pixels from the progress strip.
    height = 480 if mobile else 152
    order = sorted(set(indices))
    terms = [f'eq(n,{i})' for i in order]
    select = '+'.join('(' + '+'.join(terms[i:i+12]) + ')' for i in range(0, len(terms), 12))
    graph = (f"[0:v:0]split[all][sel];[sel]select='{select}',"
             f"scale=270:{height}:flags=area,format=gray[gray]")
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-xerror', '-progress', 'pipe:2',
           '-threads', '6', '-i', path, '-filter_complex_threads', '2', '-filter_complex',
           graph, '-map', '[all]']
    if mobile:
        cmd += ['-map', '0:a:0']
    cmd += ['-fps_mode', 'passthrough', '-f', 'null', '-',
            '-map', '[gray]', '-fps_mode', 'passthrough', '-threads', '1',
            '-f', 'rawvideo', 'pipe:1']
    p = sp.run(cmd, capture_output=True)
    log = p.stderr.decode(errors='replace').splitlines()
    frames = [int(s[6:]) for s in log if s.startswith('frame=')]
    if p.returncode or 'progress=end' not in log or not frames:
        raise RuntimeError(f'{path}: decode failed\n' + '\n'.join(log[-24:]))
    images = np.frombuffer(p.stdout, np.uint8).reshape(len(order), height, 270)
    return frames[-1], dict(zip(order, images))


def _rho(a, b):
    if a.std() == 0 or b.std() == 0:
        return float(np.array_equal(a, b))
    return round(float(np.corrcoef(a.ravel(), b.ravel())[0, 1]), 6)


def _check(source, movie, plan, directory, report):
    main, total = plan['main'], plan['total']
    entries = ('stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt,'
               'channels,sample_rate,start_time,duration,nb_frames:stream_side_data=rotation:'
               'format=duration,size:chapter=start_time,end_time:chapter_tags=title')
    meta = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-show_entries',
                                       entries, '-of', 'json', movie]))
    report['media'] = meta
    v, a = [next(s for s in meta['streams'] if s['codec_type'] == typ)
            for typ in ('video', 'audio')]
    if (v['codec_name'] != 'h264' or (v['width'], v['height']) != (1080, 1920)
            or v['pix_fmt'] != 'yuv420p' or v['avg_frame_rate'] != '60/1'
            or any(s.get('rotation') for s in v.get('side_data_list', []))
            or (a['codec_name'], a['channels'], a['sample_rate']) != ('aac', 2, '48000')):
        raise ValueError('Unexpected video or audio format')
    if (int(v['nb_frames']) != total or abs(float(v['duration']) - total/60) >= 1/60
            or any(abs(float(s['start_time'])) > .001 for s in (v, a))
            or any(abs(float(s['duration']) - total/60) > .023 for s in (a, meta['format']))):
        raise ValueError('Incorrect stream duration, start or frame count')
    pairs = []
    edge = 0
    for c, got in zip(plan['chapters'], meta['chapters'], strict=True):
        lo, hi = c['frame'], c['end']
        if (not edge == lo < hi or got['tags']['title'] != c['title']
                or abs(float(got['start_time']) - lo/60) > .002
                or abs(float(got['end_time']) - hi/60) > .002):
            raise ValueError(f"Chapter mismatch at {c['title']}")
        if lo < main:
            mid = (lo + hi - 1)//2
            pairs.append((mid, mid))
        edge = hi
    report.update(main=main, total=total, rallies=len(pairs), chapters=len(plan['chapters']))
    if edge != total or not pairs:
        raise ValueError('Chapters do not cover the timeline')
    for c in plan['clips'][1:]:
        k = c['length']//2
        pairs.append((c['first'] + k, c['output'] + k*c['speed']))
    panels = plan['panels']
    edge = 0
    for p in panels:
        if not edge == p['start'] < p['end']:
            raise ValueError(f"Noncontiguous panel {p['pic']}")
        edge = p['end']
    if edge != total:
        raise ValueError('Panels do not cover the timeline')
    sections = plan['sections']
    freeze,begin,finish = closing_frames(plan)
    animation = [begin+(finish-begin)*k//4 for k in range(5)] + [total-1]
    probes = sorted({0, *animation, *(s['frame'] for s in sections),
                     *((s['frame']+s['end'])//2 for s in sections),*(m['frame'] for m in plan['stars'])})
    if (len(plan['stars'])!=min(4,plan['count'])
            or [s['frame'] for s in plan['stars']] !=
               [c['frame'] for c in plan['chapters'] if c['title'].startswith('★')]):
        raise ValueError('Shortcut marks disagree with chapter titles')
    # The start itself tests the switch to a new caption, including short rallies.
    with ThreadPoolExecutor(2) as pool:
        ref = pool.submit(_samples, source, [i for i, _ in pairs], False)
        count, frames = _samples(movie, [j for _, j in pairs] + [p['start'] for p in panels]+probes+[freeze], True)
        n, originals = ref.result()
    report.update(decoded_frames=count, source_frames=n)
    if count != total or n != main:
        raise ValueError('Incorrect decoded frame count')
    start = layout.panel_top(plan)//4
    field = slice(start-154,start-2)
    # Skip the ceiling transition and the removed scoreboard in the phone artwork.
    skip = 16 if layout.is_phone(plan) else 0
    court = report['court'] = [[i,j,_rho(originals[i][skip:],frames[j][field][skip:])] for i,j in pairs]
    graphics = report['graphics'] = []
    y = layout.track_y(plan)//4
    h = layout.TRACK_H//4
    static = np.ones(480-start,dtype=bool)
    static[y-start:y-start+h] = False
    for p in panels:
        with Image.open(directory / p['pic']) as image:
            ref = np.asarray(image.convert('L').resize((270, 480-start), Image.Resampling.BOX))
        graphics.append([p['start'], p['pic'], _rho(ref[static], frames[p['start']][start:][static])])
    # Locate the moving white playhead on the rendered full-width ruler.
    report['navigation'] = []
    margin = layout.H - layout.track_y(plan) - layout.TRACK_H
    report.update(track_y=y*4, bottom_margin=margin)
    if layout.is_phone(plan) and margin != 0:
        raise ValueError('The phone timeline must end at the bottom edge')
    if plan.get('layout') == 'channels':
        if margin != 280:
            raise ValueError('Unexpected bottom margin for Channels')
        # Ignore two rows adjacent to the encoded ruler (chroma/codec bleed).
        for image in frames.values():
            if np.ptp(image[y+h+2:]) > 12:
                raise ValueError('Unexpected content in the bottom margin')
    for frame in probes:
        strip = frames[frame][y:y+h]
        loc = np.flatnonzero(strip.mean(axis=0)>228)
        x = (float(loc.mean())+.5)*4 if len(loc) else -100
        target = frame*1080/total
        report['navigation'].append(dict(frame=frame,x=x,target=round(target,2)))
        if abs(x-target)>5:
            raise ValueError(f'Incorrect playhead position at {frame}: {x} vs {target}')
    with Image.open(directory/'closing.png') as image:
        sheet = np.asarray(image.convert('L').resize((270,layout.footer_top(plan)//4),Image.Resampling.BOX))
    transitions = report['closing'] = []
    for frame in animation:
        phase = min(1,(frame-begin)/(finish-begin))
        row = int(round(layout.panel_top(plan)/8*(1+np.cos(np.pi*phase))))
        actual = frames[frame][:len(sheet)]
        # Search +/- 1 downsampled row for the 4:2:0 overlay rounding.
        match = max(_rho(actual[z:],sheet[:len(sheet)-z]) for z in range(max(0,row-1),row+2))
        transitions.append(dict(frame=frame,y=row*4,match=match))
        if match<.93:
            raise ValueError(f'Incorrect closing transition at frame {frame}: {match}')
    report['freeze'] = _rho(frames[begin][field],frames[freeze][field])
    if report['freeze']<.99 or transitions[-1]['match']<.985:
        raise ValueError('The court must freeze and the closing panel must hold')
    report['minimum_court'] = min(x[-1] for x in court)
    report['minimum_panel'] = min(x[-1] for x in graphics)
    if report['minimum_court'] < .97 or report['minimum_panel'] < .985:
        raise ValueError('Court or caption mismatch. See verification.json for frame positions.')


def verify(source: Path, movie: Path, plan: dict, directory: Path):
    directory = Path(directory)
    report = dict(status='FAIL', source=str(source), movie=str(movie), seed=None,
                  command=sp.list2cmdline([sys.executable, '-B', *sys.argv]),
                  cwd=str(Path.cwd()), python=platform.python_version(), numpy=np.__version__,
                  criteria=['Full decode, 1080x1920 H.264 60 fps, stereo AAC 48 kHz.',
                            'Expected frame counts, stream durations within 23 ms, chapter titles and times within 2 ms.',
                            'Midpoint gray correlation >=0.97 for each rally and replay. Each static panel start >=0.985.',
                            'Starred chapters match shortcuts. Playhead error <=5 px. Freeze >=0.99. Lift >=0.93, closing hold >=0.985.'])
    try:
        report['ffmpeg'] = sp.check_output(['ffmpeg', '-version']).decode().splitlines()[0]
        _check(source, movie, plan, directory, report)
        from hashlib import file_digest
        with Path(movie).open('rb') as stream:
            report['sha256'] = file_digest(stream, 'sha256').hexdigest()
        report['status'] = 'PASS'
    except Exception as exc:
        report['error'] = repr(exc)
        raise
    finally:
        (directory / 'verification.json').write_text(
            json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding='utf8')
    return report

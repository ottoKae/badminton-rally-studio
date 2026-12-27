"""Render a phone edit from the verified 60 fps horizontal trail, in the job folder."""
import json
import re
import subprocess as sp
from pathlib import Path

import numpy as np
from . import layout
from .sound import make_replay_audio
from .plan import closing_frames


FF = ['ffmpeg', '-nostdin', '-hide_banner', '-y']


def _gain(source, directory):
    # Measure the match once, not every point. Keep natural differences between shots.
    probe = sp.run(FF + ['-nostats', '-i', str(source), '-map', '0:a:0', '-af',
                         'ebur128=peak=true:framelog=verbose', '-f', 'null', '-'],
                   cwd=directory, check=True, stderr=sp.PIPE)
    log = probe.stderr.decode('utf8', 'replace')
    (directory / 'levels.log').write_text(log, encoding='utf8')
    values = re.findall(r'\bI:\s*([-\d.]+)\s*LUFS', log)
    if not values or float(values[-1]) <= -60:
        return 0
    return round(min(10, -15.5 - float(values[-1])), 2)


def _bars(directory, plan):
    # Send only the local rally bar and the four section strips at full rate.
    h = 8 + layout.TRACK_H
    args = FF + ['-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'1080x{h}',
                 '-framerate', '60', '-i', '-', '-filter_threads', '1', '-vf',
                 'scale=out_color_matrix=bt709,format=yuv420p', '-threads', '2',
                 '-c:v', 'ffv1', '-g', '60', 'bar.nut']
    stripe = np.empty((h, 1080, 3), dtype=np.uint8)
    track = stripe[8:]
    sections = plan['sections']
    total = plan['total']
    def x(frame):
        return round(1080*frame/total)
    # The labels form a legend. The continuous ruler itself has no margins or gaps.
    base = np.full_like(track,(16,44,42))
    played = base.copy()
    for s in sections:
        a,b = x(s['frame']),x(s['end'])
        color = np.array(list(bytes.fromhex(layout.COLORS[s['title']][1:])))
        played[4:-4,a:b] = color
        base[4:-4,a:b] = color*.48 + np.array((16,44,42))*.52
    for s in sections[1:]:
        pos = x(s['frame'])
        played[:,max(0,pos-2):pos+2] = base[:,max(0,pos-2):pos+2] = (16,44,42)
    for m in plan['stars']:
        pos=x(m['frame'])
        for line in (base,played):
            line[:,max(0,pos-6):pos+6]=(43,57,39)
            line[:,max(0,pos-4):pos+4]=(255,202,83)
    cursor = 0
    with sp.Popen(args, cwd=directory, stdin=sp.PIPE) as proc:
        for start, length in plan['bars']:
            if start != cursor or length <= 0:
                raise ValueError('Invalid progress interval')
            light = start >= plan['chapters'][-1]['frame']
            stripe[:8] = (182, 207, 192) if light else (51, 87, 82)
            ink = (21, 92, 72) if light else (219, 248, 113)
            section = next(s for s in sections if s['frame']<=start<s['end'])
            if start+length>section['end']:
                raise ValueError('A local progress interval crosses a section boundary')
            left = 0
            for frame in range(1, length + 1):
                right = round(1080 * frame / length)
                stripe[:8, left:right] = ink
                left = right
                k = x(start+frame-1)
                track[:,:k] = played[:,:k]
                track[:,k:] = base[:,k:]
                track[:,max(0,k-8):k+8] = (16,44,42)
                track[:,max(0,k-5):k+5] = (255,255,255)
                proc.stdin.write(stripe)
            cursor += length
    if proc.returncode:
        raise sp.CalledProcessError(proc.returncode, args)
    if cursor != plan['total']:
        raise ValueError('Progress intervals do not cover the movie')


def _chapters(directory, plan):
    count = sum(c['frame'] < plan['main'] for c in plan['chapters'])
    with (directory / 'chapters.ffmeta').open('w', encoding='utf8', newline='\n') as f:
        f.write(f';FFMETADATA1\ntitle=羽毛球复盘 · {count} 回合球路版\n')
        for c in plan['chapters']:
            name = re.sub(r'([\\=;#])', r'\\\1', ' '.join(c['title'].splitlines()))
            f.write(f"[CHAPTER]\nTIMEBASE=1/60\nSTART={c['frame']}\nEND={c['end']}\ntitle={name}\n")


def _phone_view(source, clips, args, graph, index):
    # Match the unlabelled corner to every original frame, including half-speed replays.
    clean = source.with_name('clean.mp4')
    if not clean.is_file():
        raise FileNotFoundError('The phone edit needs clean.mp4 beside the horizontal trail')
    for i,c in enumerate(clips):
        start, n, ratio = c['first'], c['length'], c['speed']
        if start:
            args += ['-ss', f'{(800*start-16)/48000:.8f}']
        if i:
            args += ['-t', f'{(n+3)/60:.8f}']
        args += ['-threads', '2', '-i', str(clean)]
        graph.append(f'[{index+i}:v]trim=end_frame={n},crop=224:108:0:0,scale=126:60:flags=lanczos,'
                     f'setsar=1,format=yuv420p,settb=1/60,setpts=N*{ratio},tpad=stop=4:stop_mode=clone,'
                     f'fps=60,trim=end_frame={n*ratio},settb=1/60,setpts=N[corner{i}]')
    index += len(clips)
    args += ['-framerate','60','-i','shade.png','-framerate','60','-i','feather.png']
    graph += [
        ''.join(f'[corner{i}]' for i in range(len(clips))) + f'concat=n={len(clips)}:v=1:a=0,settb=1/60,setpts=N[patch]',
        '[game][patch]overlay=0:0:shortest=1,split=3[edge][seam][court]',
        '[edge]pad=1080:768:0:160,fillborders=top=160:mode=smear,crop=1080:216:0:0,gblur=sigma=18[sky]',
        f'[seam]crop=1080:56:0:0[strip];[strip][{index+1}:v]alphamerge[fade]',
        f'[sky][fade]overlay=0:160[ceiling];[court]crop=1080:552:0:56[field]',
        f'[ceiling][field]vstack=shortest=1[view];[view][{index}:v]overlay=0:0[hero]']


def encode(source: Path, movie: Path, plan: dict, directory: Path, software: bool = False):
    source, movie, directory = source.resolve(), movie.resolve(), directory.resolve()
    if movie.parent != directory or movie == source:
        raise ValueError('Encode to a temporary file inside the portrait job')
    clips, total = plan['clips'], plan['total']
    if sum(c['length'] * c['speed'] for c in clips) != total:
        raise ValueError('Clip lengths do not match the planned duration')
    gain = _gain(source, directory)
    replay = make_replay_audio(source,plan,directory)
    sound_input = {key:len(clips)+3+offset for offset,key in enumerate(replay)}
    _bars(directory, plan)
    _chapters(directory, plan)
    args = FF + ['-loglevel', 'warning', '-stats_period', '4', '-progress', 'progress.log']
    graph = []
    for i, c in enumerate(clips):
        start, n, ratio = c['first'], c['length'], c['speed']
        if ratio not in (1, 2) or n <= 0 or start < 0 or start+n > plan['main']:
            raise ValueError(f'Invalid clip {i}')
        # Seek 16 audio samples early, so rounding cannot drop the first video frame.
        skip = 16 if start else 0
        if start:
            args += ['-ss', f'{(800*start-skip)/48000:.8f}']
        if i:
            args += ['-t', f'{(n+3)/60:.8f}']
        args += ['-threads', '3', '-i', str(source)]
        graph.append(f'[{i}:v:0]trim=end_frame={n},settb=1/60,setpts=N*{ratio},'
                     'scale=1080:608:flags=lanczos,setsar=1,format=yuv420p,'
                     f'tpad=stop=4:stop_mode=clone,fps=60,trim=end_frame={n*ratio},'
                     f'settb=1/60,setpts=N[v{i}]')
        # Process audio as a stream. Each output frame must have exactly 800 samples.
        samples = n * ratio * 800
        if i in replay:
            af = [f'[{sound_input[i]}:a:0]asetpts=N/SR/TB']
        else:
            af = [f'[{i}:a:0]aresample=48000', f'atrim=start_sample={skip}:end_sample={skip+n*800}',
                  'asetpts=N/SR/TB']
        af += ['apad', f'atrim=end_sample={samples}']
        if i:
            entry = 10800 if clips[i-1]['speed']!=ratio and ratio==1 else 720
            tail = 57600 if i == len(clips)-1 else 8400 if ratio==1 and clips[i+1]['speed']==2 else 1080
            tail = min(samples // 2, tail)
            af += [f'afade=t=in:ns={min(entry,samples//2)}',
                   f'afade=t=out:ss={samples-tail}:ns={tail}']
        graph.append(','.join(af) + f',asetpts=N/SR/TB[a{i}]')

    idx = len(clips)
    args += ['-i', 'bar.nut', '-f', 'concat', '-safe', '0', '-i', 'slides.ffconcat',
             '-f', 'ffmetadata', '-i', 'chapters.ffmeta']
    for path in replay.values():
        args += ['-i', str(path)]
    closing_index = idx+3+len(replay)
    args += ['-framerate','60','-i','closing.png']
    inset = layout.panel_top(plan)
    bottom = layout.footer_top(plan)
    top = bottom-inset
    height = layout.H-inset
    tail = height-layout.TRACK_H-(layout.track_y(plan)-inset)
    footer = layout.track_y(plan) - bottom
    h = layout.TRACK_H
    freeze,begin,finish = closing_frames(plan)
    u = f'clip((t*60-{begin})/{finish-begin},0,1)'
    # Half a cosine gives zero velocity at both ends. Move only the summary,
    # keeping the chapter ruler and its time cursor locked to the frame.
    y = f'{inset}/2*(1+cos(PI*{u}))'
    graph += [
        ''.join(f'[v{i}][a{i}]' for i in range(idx)) + f'concat=n={idx}:v=1:a=1[raw][pcm]',
        f'[raw]settb=1/60,setpts=N,trim=end_frame={freeze+1},tpad=stop={total-freeze-1}:stop_mode=clone[game]',
        f'[pcm]asetpts=N/SR/TB,volume={gain}dB,alimiter=limit=0.667:level=0:attack=4:release=70:latency=1[audio]',
        f'[{idx}:v]settb=1/60,setpts=N,setsar=1,split[local][nav]',
        '[local]crop=1080:8:0:0[bar]',
        f'[nav]crop=1080:{h}:0:8[progress]',
    ]
    hero = 'game'
    if layout.is_phone(plan):
        _phone_view(source, clips, args, graph, closing_index+1)
        hero = 'hero'
    split = 'split=3[above][labels][below]' if tail else 'split[above][labels]'
    stack = '[scene][legend][progress][bottom]vstack=inputs=4' if tail else '[scene][legend][progress]vstack=inputs=3'
    graph += [
        f'[{idx+1}:v]scale=1080:{height}:out_color_matrix=bt709:flags=lanczos,format=yuv420p,'
        f'setsar=1,fps=60:round=near,trim=end_frame={total},settb=1/60,setpts=N,{split}',
        f'[above]crop=1080:{top}:0:0[page]',
        f'[labels]crop=1080:{footer}:0:{top}[legend]',
    ]
    if tail:
        graph.append(f'[below]crop=1080:{tail}:0:{top+footer+h}[bottom]')
    graph += [
        f'[{hero}][bar][page]vstack=inputs=3:shortest=1,settb=1/60,setpts=N[body]',
        f'[{closing_index}:v]scale=1080:{bottom}:out_color_matrix=bt709,setsar=1,format=yuva420p[closing]',
        f"[body][closing]overlay=x=0:y='{y}':eval=frame:enable='gte(t*60,{begin})':repeatlast=1[scene]",
        f'{stack}:shortest=1,settb=1/60,setpts=N,setsar=1[out]']
    (directory / 'graph.txt').write_text(';\n'.join(graph), encoding='utf8')
    args += ['-filter_complex_threads', '5', '-/filter_complex', 'graph.txt', '-map', '[out]',
             '-map', '[audio]', '-map_metadata', str(idx+2), '-map_chapters', str(idx+2)]
    if software:
        args += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18']
    else:
        args += ['-c:v', 'h264_nvenc', '-preset', 'p5', '-tune', 'hq', '-rc', 'vbr', '-cq', '18',
                 '-b:v', '0', '-spatial-aq', '1', '-aq-strength', '6', '-forced-idr', '1']
    args += ['-profile:v', 'high', '-level:v', '4.2', '-maxrate', '18M', '-bufsize', '32M',
             '-pix_fmt', 'yuv420p', '-r', '60', '-fps_mode', 'cfr', '-g', '120',
             '-force_key_frames', ','.join(f"{c['frame']/60:.6f}" for c in plan['chapters']),
             '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
             '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '192k', '-movflags', '+faststart', str(movie)]
    (directory / 'render.json').write_text(json.dumps(args, ensure_ascii=False, indent=2), encoding='utf8')
    log = directory / 'ffmpeg.log'
    with log.open('wb') as f:
        proc = sp.run(args, cwd=directory, stderr=f)
    if proc.returncode:
        raise RuntimeError(log.read_text(encoding='utf8', errors='replace')[-2500:])

"""Render reviewed cuts and unscored replays locally. Keep faces clear."""
import base64
import io
import itertools
import json
from pathlib import Path
import subprocess as sp
import wave

import numpy as np
from PIL import Image

from portrait.sound import _room
from . import layout

FF = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror']
W, H, FIELD = 1080, 1920, 608


def _audio(plan, records, stage):
    # Decode one source at a time. Audio and picture use the same exclusive end frame.
    room = None
    with wave.open(str(stage/'court.wav'), 'wb') as audio:
        audio.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
        for part, rallies in itertools.groupby(plan['rows'], key=lambda r: r['source']):
            pcm = stage/'source.pcm'
            sp.run(FF + ['-i', records[part-1]['path'], '-vn', '-map', '0:a:0',
                         '-ar', '48000', '-ac', '2', '-f', 's16le', pcm], check=True)
            with pcm.open('rb') as src:
                for r in rallies:
                    src.seek(r['st'] * 800 * 4)
                    count = (r['en'] - r['st']) * 800
                    raw = src.read(count * 4)
                    if len(raw) < (count - 2400) * 4:
                        raise ValueError('Incomplete audio for rally ' + str(r['id']))
                    x = np.frombuffer(raw.ljust(count*4, b'\0'), '<i2').reshape(-1, 2).copy()
                    if room is None or (len(room) < 48000 and len(x) > len(room)):
                        room = x[:48000*8].copy()
                    n = min(240, len(x)//2)
                    tail = min(7200, len(x)//2) if r is plan['rows'][-1] else n
                    x[:n] = np.rint(x[:n]*np.linspace(0, 1, n)[:, None])
                    x[-tail:] = np.rint(x[-tail:]*np.linspace(1, 0, tail)[:, None])
                    audio.writeframes(x.tobytes())
            pcm.unlink()
        if audio.tell() != plan['main']*800:
            raise ValueError('Cut audio is out of sync')
        # Only the quiet spectrum survives, never the original hits or words.
        bed = _room(room.astype(float)/32768)
        bed *= min(.30, .004/(np.mean(bed**2)**.5 + 1e-12))
        overlap = min(12000, len(bed)//4)
        alpha = np.linspace(0, 1, overlap)[:, None]
        bed[:overlap] = bed[:overlap]*alpha + bed[-overlap:]*(1-alpha)
        remaining = (plan['total']-plan['main'])*800
        first = True
        while remaining:
            x = bed[:min(remaining, len(bed)-overlap)].copy()
            if first:
                n = min(len(x), 4800)
                x[:n] *= np.linspace(0, 1, n)[:, None]
                first = False
            x *= np.minimum(1, np.arange(remaining, remaining-len(x), -1)/96000)[:, None]
            audio.writeframes(np.clip(np.rint(x*32768), -32768, 32767).astype('<i2').tobytes())
            remaining -= len(x)


def _frames(rec, rows, folder):
    # Apply tracks on the same source-local cut clock as render.trails, before crop.
    first = rows[0]
    start = max(0, first['st']//60-1)
    stop = rows[-1]['en'] - start*60
    shift = first['offset'] - rec['base']
    gates = '+'.join(f"between(n,{r['st']-start*60},{r['en']-start*60-1})" for r in rows)
    x, y, w, h = first['crop']
    color = 'zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,' if rec['hlg'] else ''
    vf = (f"fps=60:start_time=0,tpad=stop=1:stop_mode=clone,trim=end_frame={stop},"
          f"select='{gates}',settb=1/60,setpts=N+{shift},{color}format=yuv420p,"
          f"ass=trail.ass,crop={w}:{h}:{x}:{y},scale=1080:608:in_color_matrix=bt709,format=rgb24")
    args = FF + ['-ss', str(start), '-i', rec['path'], '-map', '0:v:0', '-an', '-filter_threads',
                 '3', '-vf', vf, '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1']
    with sp.Popen(args, cwd=folder, stdout=sp.PIPE, bufsize=2**22) as proc:
        for row in rows:
            for frame in range(row['st'], row['en']):
                data = proc.stdout.read(W*FIELD*3)
                if len(data) != W*FIELD*3:
                    raise ValueError(f"Missing picture at rally {row['id']}, frame {frame}")
                yield row, frame, np.frombuffer(data, np.uint8).reshape(FIELD, W, 3)
        if proc.stdout.read(1) or proc.wait():
            raise ValueError('Unexpected decoded frame count')


def _chapters(stage, plan, pages):
    entries = plan['chapters']
    for i in range(len(pages)):
        entries.append((plan['end'] + 540*i, f'本场小结 {i+1}'))
    plan['total'] = plan['end'] + len(pages)*540
    with (stage/'chapters.ffmeta').open('w', encoding='utf8', newline='\n') as f:
        f.write(';FFMETADATA1\n')
        for (start, title), (end, _) in zip(entries, entries[1:]+[(plan['total'], '')]):
            f.write(f'[CHAPTER]\nTIMEBASE=1/60\nSTART={start}\nEND={end}\ntitle={title}\n')


def _movie(plan, records, job, stage, pages, software):
    codec = (['libx264', '-preset', 'veryfast', '-crf', '18'] if software else
             ['h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '20', '-b:v', '0'])
    cmd = FF + ['-f', 'rawvideo', '-pixel_format', 'rgb24', '-video_size', '1080x1920',
                '-framerate', '60', '-i', 'pipe:0', '-i', 'court.wav', '-f', 'ffmetadata',
                '-i', 'chapters.ffmeta', '-map', '0:v:0', '-map', '1:a:0', '-map_metadata', '2',
                '-map_chapters', '2', '-vf', 'scale=out_color_matrix=bt709,format=yuv420p',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                '-c:v', *codec, '-g', '120', '-c:a', 'aac', '-b:a', '192k', '-movflags',
                '+faststart', 'trail-channels.mp4']
    tick = 0
    def at(frame):
        return round(W*frame/plan['total'])
    strip = np.empty((24, W, 3), np.uint8)
    strip[:] = (58, 100, 83)
    strip[:, at(plan['main']):at(plan['end'])] = (179, 127, 55)
    strip[:, at(plan['end']):] = (101, 91, 145)
    for g in plan['groups']:
        start = at(g['offset'])
        strip[:, start:start+3] = (11, 38, 32)
    stars = [at(r['offset']) for r in plan['rows'] if r['star']]

    def emit(canvas):
        nonlocal tick
        px = at(tick)
        canvas[-24:] = strip
        canvas[-24:, :px] = (186, 219, 128)
        for pos in stars:
            canvas[-24:, max(0, pos-3):pos+4] = (255, 193, 88)
        canvas[-24:, max(0, px-4):px+5] = (255, 255, 255)
        proc.stdin.write(canvas)
        tick += 1

    with sp.Popen(cmd, cwd=stage, stdin=sp.PIPE) as proc:
        rows = plan['rows']
        cover = next((r for r in rows if r['star']), max(rows, key=lambda r: r['en']-r['st']))
        batches = [(0, list(group)) for _, group in itertools.groupby(
            rows, lambda r: (r['source'], r['crop']))]
        batches.extend((i, [rows[r['id']-1]]) for i, r in enumerate(plan['replays'], 1))
        gallery = []
        for replay, batch in batches:
            part = batch[0]['source']
            for row, f, field in _frames(records[part-1], batch, job/f'part-{part}'):
                if f == row['st']:
                    if tick != (plan['replays'][replay-1]['offset'] if replay else row['offset']):
                        raise ValueError('Incorrect picture offset')
                    canvas = np.array(layout.panel(plan, row, False, replay))
                    when = min(row['en']-1, round(row['end']*60))
                if not replay and f == when:
                    canvas = np.array(layout.panel(plan, row, True))
                canvas[160:768] = field
                if not replay and f == (row['st']+row['en'])//2:
                    old = rows[row['id']-2]
                    if (row['idx'] == 1 or row['gap_before'] or any(
                            row[k] != old[k] for k in ('near','source','crop','lineup_a','lineup_b'))):
                        buf = io.BytesIO()
                        Image.fromarray(field).resize((700, 394), Image.Resampling.LANCZOS).save(buf, 'JPEG', quality=88)
                        gallery.append(dict(id=row['id'], image='data:image/jpeg;base64,' +
                                            base64.b64encode(buf.getvalue()).decode('ascii')))
                    if row is cover:
                        layout.cover(plan, Image.fromarray(field)).save(stage/'cover.jpg', quality=94)
                width = round(W*(f-row['st']+1)/(row['en']-row['st']))
                canvas[768:776, :width] = (255, 205, 118) if replay else (222, 249, 119)
                canvas[768:776, width:] = (46, 85, 69)
                emit(canvas)
                if replay:
                    emit(canvas)
        for page in pages:
            last = canvas.copy()
            canvas = np.array(page)
            for i in range(540):
                if i < 60:
                    height = round(H*(1-(1-i/60)**3))
                    if height:
                        last[H-height:] = canvas[:height]
                    emit(last)
                else:
                    emit(canvas)
    if proc.returncode or tick != plan['total']:
        raise RuntimeError('Rotation encode failed')
    return gallery


def publish(plan, records, job, stage, software):
    pages = layout.summaries(plan)
    _chapters(stage, plan, pages)
    _audio(plan, records, stage)
    gallery = _movie(plan, records, job, stage, pages, software)
    text = Path(__file__).with_name('player.html').read_text(encoding='utf8')
    payload = json.dumps(dict(plan, gallery=gallery), ensure_ascii=False, separators=(',', ':'))
    (stage/'channels-review.html').write_text(text.replace('__DATA__', payload.replace('<', '\\u003c')), encoding='utf8')

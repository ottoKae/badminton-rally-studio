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

from . import layout

FF = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror']
W, H, FIELD = 1080, 1920, 608
SUMMARY_FRAMES = 10 * 60
LIFT_FRAMES = 66

RATE = 48000
SAMPLES = RATE // 60


def _filter(x, cutoff):
    # Squared Butterworth response for a zero-phase low cut. Reflect the edges
    # and discard the overlap so even a long rally only needs short FFTs.
    size, pad = 65536, 2048
    freq = np.tan(np.pi * np.fft.rfftfreq(size)) ** 4

    def highpass(hz):
        return freq / (freq + np.tan(np.pi * hz / RATE) ** 4)

    gain = highpass(cutoff)
    x = np.pad(x, ((pad, pad), (0, 0)), mode='reflect')
    result = np.empty_like(x[pad:-pad])
    step = size - 2*pad
    for i in range(0, len(result), step):
        block = np.fft.rfft(x[i:i+size], n=size, axis=0)
        filtered = np.fft.irfft(block * gain[:, None], axis=0)
        result[i:i+step] = filtered[pad:pad+min(step, len(result)-i)]
    return result


def _rally(x, last, quiet):
    # A single gain per stereo cut keeps speech, footwork and the room intact.
    x = _filter(x, 59)
    block = min(RATE // 10, len(x))
    powers = np.mean(x[:len(x)//block*block].reshape(-1, 2*block)**2, axis=1)
    db = 10 * np.log10(np.percentile(powers, 62) + 1e-12)
    cut = np.clip(3.15 + .49*(db + 28), 3.1, 6.75)
    if quiet:
        cut = max(5.45, cut)
    x += .27 * _filter(x, 3250)
    gain = min(10**(-cut/20), .98 / (np.max(np.abs(x)) + 1e-12))
    x *= gain
    head = min(240, len(x)//2)
    tail = min(7200, len(x)//2) if last else head
    x[:head] *= np.linspace(0, 1, head)[:, None]
    x[-tail:] *= np.linspace(1, 0, tail)[:, None]
    return x, round(float(-20*np.log10(gain)), 2)


def _collect_room(src, quiet):
    # Search the complete recording, including pauses cut from normal play.
    # Keep a small pool across files, deprioritizing sudden hits and shouts.
    while raw := src.read(4 * RATE * 3 // 2):
        x = np.frombuffer(raw, '<i2').reshape(-1, 2).astype('f') / 32768
        peak = np.max(np.abs(x))
        if peak == 0 or (len(x) < RATE // 2 and quiet):
            continue
        level = float(np.sqrt(np.mean(x*x)) + .1*peak)
        quiet.append((level, x))
        quiet.sort(key=lambda item: item[0])
        del quiet[8:]


def _ambience(quiet, plan):
    length = (plan['total'] - plan['main']) * SAMPLES
    bed = np.zeros((length, 2), dtype='f')
    pieces = []
    for level, x in quiet:
        # If there is no lull, use just a short low-energy stretch so a
        # whole phrase or a sequence of hits cannot loop over the replay.
        if level > .04:
            n = min(len(x), RATE // 4)
            windows = x[:len(x)//n*n].reshape(-1, n, 2)
            x = windows[np.argmin(np.mean(windows**2, axis=(1, 2)))]
        x = _filter(x, 80)
        x *= min(1, .0025 / (np.sqrt(np.mean(x*x)) + 1e-12),
                 .016 / (np.max(np.abs(x)) + 1e-12))
        pieces.append(x)
    if not pieces:
        return bed
    overlap = min(16800, min(map(len, pieces))//3)
    ramp = np.linspace(0, np.pi/2, overlap)[:, None]
    end = 0
    for x in itertools.cycle(pieces):
        start = end - overlap if end else 0
        if end:
            bed[start:end] *= np.cos(ramp)
            bed[start:end] += x[:overlap] * np.sin(ramp)
        stop = min(length, start+len(x))
        bed[end:stop] = x[end-start:stop-start]
        end = stop
        if end == length:
            break
    recap = (plan['end'] - plan['main']) * SAMPLES
    bed[recap:] *= np.linspace(1, .42, length-recap)[:, None]
    n = min(length, RATE // 5)
    bed[:n] *= np.linspace(0, 1, n)[:, None]
    n = min(length, 3*RATE)
    bed[-n:] *= np.linspace(1, 0, n)[:, None]
    return bed


def _audio(plan, records, stage):
    # Decode one source at a time. Audio and picture use the same exclusive end frame.
    quiet, cuts = [], []
    with wave.open(str(stage/'court.wav'), 'wb') as audio:
        audio.setparams((2, 2, RATE, 0, 'NONE', 'not compressed'))
        for part, rallies in itertools.groupby(plan['rows'], key=lambda r: r['source']):
            pcm = stage/'source.pcm'
            sp.run(FF + ['-i', records[part-1]['path'], '-vn', '-map', '0:a:0',
                         '-ar', str(RATE), '-ac', '2', '-f', 's16le', pcm], check=True)
            with pcm.open('rb') as src:
                _collect_room(src, quiet)
                for r in rallies:
                    src.seek(r['st'] * SAMPLES * 4)
                    count = (r['en'] - r['st']) * SAMPLES
                    raw = src.read(count * 4)
                    if len(raw) < (count - 2400) * 4:
                        raise ValueError('Incomplete audio for rally ' + str(r['id']))
                    x = np.frombuffer(raw.ljust(count*4, b'\0'), '<i2').reshape(-1, 2)
                    y, cut = _rally(x.astype('f') / 32768, r is plan['rows'][-1],
                                    r['id'] in plan['quiet_rallies'])
                    cuts.append(cut)
                    audio.writeframes(np.rint(y*32768).astype('<i2').tobytes())
            pcm.unlink()
        if audio.tell() != plan['main']*SAMPLES:
            raise ValueError('Cut audio is out of sync')
        bed = _ambience(quiet, plan)
        audio.writeframes(np.rint(bed*32768).astype('<i2').tobytes())
        plan['audio'] = dict(attenuation_db=cuts, room_clips=len(quiet))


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
        title = '本场小结' if len(pages) == 1 else f'本场小结 {i+1}'
        entries.append((plan['end'] + SUMMARY_FRAMES*i, title))
    plan['total'] = plan['end'] + len(pages)*SUMMARY_FRAMES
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
                '-c:v', *codec, '-g', '120', '-c:a', 'aac', '-b:a', '256k', '-movflags',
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
        # Bound the depth of FFmpeg's select expression on full rotation matches.
        # _frames uses the original source clock and offsets across batch boundaries.
        batches = []
        batch_size = 60
        for _, group in itertools.groupby(rows, lambda r: (r['source'], r['crop'])):
            items = list(group)
            batches.extend((0, items[i:i+batch_size]) for i in range(0, len(items), batch_size))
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
            for i in range(SUMMARY_FRAMES):
                if i < LIFT_FRAMES:
                    height = round(H*(1-(1-i/LIFT_FRAMES)**3))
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

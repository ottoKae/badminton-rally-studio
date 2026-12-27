"""Half-speed replays: a quiet court bed plus natural-speed, time-aligned attacks."""
import subprocess
import wave
from pathlib import Path

import numpy as np
from .plan import closing_frames


RATE = 48000


def _room(x):
    # Use the quiet spectrum of this very clip. Preserve the relative phase of
    # left and right. Changing the common phase avoids repeating words or squeaks.
    hop = 2048
    window = np.hanning(2*hop)[:, None]
    frames = np.pad(x, ((hop, hop), (0, 0)))
    spectra = np.fft.rfft(np.stack([frames[i:i+2*hop] for i in range(0, len(x)+1, hop)])
                         * window, axis=1)
    quiet = np.percentile(abs(spectra), 30, axis=0)
    f = np.fft.rfftfreq(2*hop, 1/RATE)
    quiet *= np.interp(f, [0, 110, 260, 1700, 4000, 8500], [0, .4, 1, .76, .3, 0])[:, None]
    rng = np.random.default_rng(0)
    bed = np.zeros((2*len(x)+2*hop, 2))
    for i in range(0, 2*len(x)+1, hop):
        phase = np.angle(spectra[i//(2*hop)]) + rng.uniform(-np.pi, np.pi, (len(f), 1))
        bed[i:i+2*hop] += np.fft.irfft(quiet * np.exp(1j*phase), axis=0) * np.sqrt(window)
    return bed[hop:hop+2*len(x)] * 2.0


def _attacks(x, known):
    # A hit is a sudden rise across several bands. Reject narrow shoe whistles
    # and require stronger evidence when there is no nearby visual annotation.
    w, step = 768, 192
    frames = np.lib.stride_tricks.sliding_window_view(x, w, axis=0)[::step]
    power = (abs(np.fft.rfft(frames*np.hanning(w), axis=-1))**2).mean(axis=1)
    bands = [(9, 20), (20, 50), (50, 105), (105, 220)]
    db = np.stack([10*np.log10(power[:, a:b].mean(axis=1)+1e-10) for a,b in bands], axis=1)
    last = np.pad(db, ((40,0),(0,0)), mode='edge')[:-1]
    floor = np.median(np.lib.stride_tricks.sliding_window_view(last, 40, axis=0), axis=-1)
    gain = np.maximum(db-floor, 0)
    high = power[:, 16:230]
    tonal = 10*np.log10((high.max(axis=1)+1e-10)/(high.mean(axis=1)+1e-10))
    strength = gain.mean(axis=1) - .9*np.maximum(tonal-12, 0)
    peaks = np.lib.stride_tricks.sliding_window_view(np.pad(strength, (52,52)), 105)
    for j in np.flatnonzero((strength==peaks.max(axis=1)) & (strength>=5)):
        center = j*step+w//2
        delta = min((abs(center/RATE-t) for t in known), default=10)
        if delta < .125 or (delta > .32 and strength[j] >= 13 and gain[j,0] >= 7):
            # Rubber-shoe squeals can overlap an impact. Duck the entire event
            # if the 1.9–5.2 kHz band dominates for the next 80 ms.
            tail = power[j:j+20]
            narrow = tail[:,30:84].sum()/(tail[:,9:220].sum()+1e-12)
            yield center, np.interp(narrow, [.37, .6, .8, 1], [1, .53, .16, .065])


def make_replay_audio(source: Path, plan: dict, directory: Path) -> dict[int,Path]:
    wavs = {}
    for i, c in enumerate(plan['clips']):
        ending = i==len(plan['clips'])-1
        slow = c['speed']==2
        if not (slow or ending):
            continue
        start, samples = c['first']/60, c['length']*800
        filters = 'aresample=48000,'
        if slow: filters += 'highpass=f=135,lowpass=f=6200,'
        raw = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{start:.9f}', '-i', str(source),
            '-map', '0:a:0', '-vn', '-af', filters+f'apad,atrim=end_sample={samples}',
            '-ac', '2', '-f', 'f32le', '-'])
        x = np.frombuffer(raw, dtype='<f4').reshape(samples,2)
        room = _room(x)[:samples*c['speed']]
        y = room.copy() if slow else x.copy()
        known = [t-start for t in plan.get('contacts',{}).get(str(c['number']), [])]
        for center, weight in (_attacks(x, known) if slow else ()):
            # A copy of each actual attack at its doubled timestamp, with a
            # short fade in, a natural decay and a cap on unusually loud hits.
            a, b = max(0, center-1200), min(samples, center+15840)
            t = (np.arange(a,b)-center)/RATE
            fade = np.interp(t, [-.025,-.006,.026,.09,.18,.33], [0,1,1,.68,.25,0])
            event = x[a:b]*fade[:, None]
            gain = min(.9, .042/(np.sqrt(np.mean(event**2))+1e-9))
            y[center+a:center+b] += event * gain * weight
        if ending:
            # As the court freezes, let the last shot decay into its own room tone.
            freeze = (closing_frames(plan)[0]-c['output'])*800
            t = (np.arange(len(y))-freeze)/RATE
            mix = np.clip((t+.55)/.65,0,1)[:,None]
            mix = mix*mix*(3-2*mix)
            y = y*(1-mix) + room*mix*.80
        path = directory / f'replay-{i:03d}.wav'
        with wave.open(str(path), 'wb') as f:
            f.setparams((2,2,RATE,0,'NONE','not compressed'))
            f.writeframes(np.clip(np.rint(y*32768),-32768,32767).astype('<i2').tobytes())
        wavs[i] = path
    return wavs

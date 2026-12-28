"""Keep original match sound and use quiet room tone alone for half-speed replays."""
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


def make_replay_audio(source: Path, plan: dict, directory: Path) -> dict[int,Path]:
    wavs = {}
    for i, c in enumerate(plan['clips']):
        ending = i==len(plan['clips'])-1
        slow = c['speed']==2
        if not (slow or ending):
            continue
        start, samples = c['first']/60, c['length']*800
        raw = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{start:.9f}', '-i', str(source),
            '-map', '0:a:0', '-vn', '-af', f'aresample=48000,apad,atrim=end_sample={samples}',
            '-ac', '2', '-f', 'f32le', '-'])
        x = np.frombuffer(raw, dtype='<f4').reshape(samples,2)
        room = _room(x)[:samples*c['speed']]
        # Keep the bed well below play. Never amplify a quiet or silent source.
        room *= min(.3, .004 / (np.sqrt(np.mean(room**2)) + 1e-12))
        y = room if slow else x.copy()
        if ending and not slow:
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

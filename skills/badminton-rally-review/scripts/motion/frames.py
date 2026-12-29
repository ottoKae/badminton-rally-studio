"""Time-based sampling. All records and landmarks use the original video clock and pixels."""
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return Path(path).read_text(encoding='utf-8-sig')


def save(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def sources(video, session):
    meta = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=width,height,start_time,color_transfer,duration', '-of', 'json', video]))['streams'][0]
    if abs(float(meta['start_time'])) > .01 or meta.get('color_transfer') not in ('bt709','arib-std-b67'):
        raise ValueError('Use an upright SDR or HLG source starting at zero.')
    if json.loads(load(session/'summary.json')).get('neutral'):
        raise ValueError('Confirm the player and provide individual shots before motion analysis.')
    games = {int(row['id']):row for row in csv.DictReader(load(session/'rallies.csv').splitlines())}
    shots = []
    for idx, row in enumerate(csv.DictReader(load(session/'shots.csv').splitlines()), 1):
        rid, t = int(row['id']), float(row['t'])
        game = games[rid]
        if not (float(game['start'])-.1 <= t <= float(game['end'])+.1 and 0 < t < float(meta['duration'])):
            raise ValueError(f'Check shot {idx} against the original clock.')
        shots.append(dict(n=idx, id=rid, t=t, kind=row['kind'], zone=row['zone'],
                          receiver_t=float(row['receiver_t']) if row['receiver_t'] else None))
    if not shots:
        raise ValueError('No individual shots')
    return meta, shots


def sample(video, meta, t, rect, fps=30, half=1.):
    x,y,w,h = rect
    vf = f'fps={fps}:start_time=0,crop={w}:{h}:{x}:{y},'
    if meta['color_transfer'] == 'arib-std-b67':
        vf += 'zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,'
    # Centre each output interval on its requested timestamp, including on VFR input.
    start = max(0., t-half-.5/fps)
    size = int(round(2*half*fps))+1
    cmd = ['ffmpeg','-nostdin','-v','error','-ss',str(start),'-threads','4','-i',video,
           '-an','-filter_threads','2','-vf',vf+'format=bgr24','-frames:v',str(size),
           '-pix_fmt','bgr24','-f','rawvideo','-']
    data = subprocess.check_output(cmd)
    return [(round(start+(i+.5)/fps,5), f) for i,f in enumerate(
            np.frombuffer(data, np.uint8).reshape(-1,h,w,3))]


def label(im, text, xy, color=(240,255,240), size=.42):
    for thickness,c in [(3,(12,25,14)),(1,color)]:
        cv2.putText(im,text,xy,cv2.FONT_HERSHEY_SIMPLEX,size,c,thickness,cv2.LINE_AA)


def write(path, im):
    path.write_bytes(cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,93])[1].tobytes())


def index(video, session, work, region, model=None):
    if not model:
        return make_index(video, session, work, region)
    from candidates import model_context
    with model_context(model) as detector:
        make_index(video, session, work, region, detector)


def make_index(video, session, work, region, detector=None):
    meta, shots = sources(video, session)
    work.mkdir(exist_ok=True, parents=True)
    x,y,w,h = region or [0,0,meta['width'],meta['height']]
    scale = min(1.,450/w)
    tiles = []
    candidates = {}
    for shot in shots:
        frames = sample(video,meta,shot['t'],[x,y,w,h],fps=5,half=.8)
        row = []
        if detector:
            from candidates import suggest
            candidates[shot['n']] = suggest(detector,frames[::2],(x,y),shot['t'])
        for j,(tm,frame) in enumerate(frames[::2]):
            tile = cv2.resize(frame,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
            label(tile, f"#{shot['n']:02}  R{shot['id']:02}   {tm:.2f}s",(5,16))
            for xx in range(x,x+w):
                if not xx%100:
                    coord = round((xx-x)*scale)
                    cv2.line(tile,(coord,19),(coord,tile.shape[0]-14),(75,118,115),1)
                    label(tile,str(xx),(coord-9,tile.shape[0]-3),size=.34)
            for yy in range(y,y+h):
                if not yy%100:
                    label(tile,str(yy),(1,round((yy-y)*scale)),size=.34)
            if detector:
                for candidate in candidates[shot['n']][j]['positions']:
                    xx,yy=candidate['center']
                    px,py=round((xx-x)*scale),round((yy-y)*scale)
                    color=(73,241,214) if candidate['continued'] else (96,200,255)
                    cv2.drawMarker(tile,(px,py),color,cv2.MARKER_CROSS,8)
                    label(tile,'P'+str(candidate['id']),(px+3,py-4),color)
            row.append(tile)
        while len(row)<5:
            row.append(np.zeros_like(row[0]))
        tiles.append(np.hstack(row))
        if len(tiles)==6 or shot == shots[-1]:
            write(work/f"index-{(shot['n']-1)//6+1:02}.jpg", np.vstack(tiles))
            tiles.clear()
    video_hash = sha(video)
    save(work/'index.json',dict(source=video_hash,shots=shots,meta=meta))
    if detector:
        save(work/'candidates.json',dict(source=video_hash,index=sha(work/'index.json'),
                                        shot_candidates=candidates))
    print(len(shots),'contacts',video_hash)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('video','session','work'):
        p.add_argument(name,type=Path)
    p.add_argument('--region',type=int,nargs=4,metavar=('X','Y','W','H'))
    p.add_argument('--model', type=Path, help='Suggest player centres with the local pose model')
    index(**vars(p.parse_args()))

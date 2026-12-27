"""Independent media checks. Requires Python 3.10+, numpy, FFmpeg and ffprobe."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, json, platform, shutil, subprocess as sp, sys, time
import numpy as np

FF = ['ffmpeg','-hide_banner','-nostdin','-xerror','-v','error']
W,H = 384,216


def probe(path):
    data=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,color_transfer,width,height,sample_rate,channels,nb_frames,duration,start_time,avg_frame_rate:format=duration',
        '-of','json',path]))
    return data['streams'],float(data['format']['duration'])


def frame_pairs(rows):
    pairs=[]
    for r in rows:
        a=r['begin']; b=r['end']; k=r['offset']
        for pos,ix in [('first',a),('middle',(a+b-1)//2),('last',b-1)]:
            pairs.append((r['number'],pos,ix,k+ix-a))
    return pairs


def images(video, indices, source=False):
    terms=[f'eq(n,{x})' for x in indices]
    select='+'.join('('+'+'.join(terms[j:j+15])+')' for j in range(0,len(terms),15))
    vf=('fps=60,' if source else '') + f"select='{select}',"
    if source and probe(video)[0][0].get('color_transfer')=='arib-std-b67':
        vf+='zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,format=yuv420p,'
    vf+=f'scale={W}:{H}:flags=area,format=gray'
    cuda=source and shutil.which('nvidia-smi')
    for accel in ([['-hwaccel','cuda'],[]] if cuda else [[]]):
        proc=sp.run(FF+accel+['-threads','6','-i',video,'-map','0:v:0','-filter_threads','3',
              '-vf',vf,'-fps_mode','passthrough','-f','rawvideo','-'],capture_output=True)
        if not proc.returncode and not proc.stderr:
            return np.frombuffer(proc.stdout,np.uint8).reshape(len(indices),H,W)
    raise RuntimeError(proc.stderr.decode(errors='replace')[-2000:])


def read_source(src,vdir):
    rows=json.loads((vdir/'timeline.json').read_text(encoding='utf8'))
    return images(src,[p[2] for p in frame_pairs(rows)],True)


def audio(path):
    proc=sp.run(FF+['-i',path,'-map','0:a:0','-ac','2','-ar','48000','-f','s16le','-'],capture_output=True)
    if proc.returncode or proc.stderr:
        raise RuntimeError(proc.stderr.decode(errors='replace')[-2000:])
    return np.frombuffer(proc.stdout,'<i2').reshape(-1,2)


def checksum(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def rho(x,y):
    x=x.astype(np.float64);y=y.astype(np.float64)
    x-=x.mean(); y-=y.mean()
    return round(float((x*y).sum()/max(1e-7,np.sqrt((x*x).sum()*(y*y).sum()))),6)


def decode(full,indices):
    # Decode every frame exactly once. Split into a full frame count and sample stream.
    streams,dur=probe(full)
    sel=[f'eq(n,{n})' for n in indices]
    select='+'.join('('+'+'.join(sel[j:j+15])+')' for j in range(0,len(sel),15))
    vf=f"[0:v:0]split=2[all][in];[in]select='{select}',scale={W}:{H}:flags=area,format=gray[shots]"
    p=sp.run(FF+['-progress','pipe:2','-threads','7','-i',full,'-filter_complex_threads','3',
                 '-filter_complex',vf,'-map','[all]','-fps_mode','passthrough','-f','null','-',
                 '-map','[shots]','-fps_mode','passthrough','-c:v','rawvideo','-threads','1','-f','rawvideo','pipe:1'],
                 capture_output=True)
    lines=p.stderr.decode(errors='replace').splitlines()
    counts=[int(line.split('=')[-1]) for line in lines if line.startswith('frame=')]
    if p.returncode or 'progress=end' not in lines or any(l and '=' not in l for l in lines):
        raise RuntimeError('\n'.join(lines[-24:]))
    return dict(streams=streams, duration=dur, decoded=counts[-1],sha256=checksum(full)), np.frombuffer(p.stdout,np.uint8).reshape(len(indices),H,W)


def main(src,vdir,outputs,result,ref=None):
    result.mkdir(parents=True, exist_ok=True)
    rows=json.loads((vdir/'timeline.json').read_text(encoding='utf8'))
    pairs=frame_pairs(rows)
    targets=['clean.mp4','trail.mp4']
    indices=[p[3] for p in pairs]
    # Each first, middle and last frame, plus a visible ring near a real track sample.
    tracks={r['number']:[] for r in rows}
    errors=[]
    with (vdir/'positions.csv').open(encoding='utf-8-sig',newline='') as f:
        for p in csv.DictReader(f):
            q=int(p['rally']); ridx=int(p['output_frame_60']); r=rows[q-1]
            x,y=int(p['x_px']),int(p['y_px'])
            if not (r['offset']<=ridx<r['offset']+r['end']-r['begin'] and
                    0<=x<1920 and 0<=y<1080 and abs(60*float(p['source_seconds'])-r['begin']-ridx+r['offset'])<0.001):
                errors.append(f'Bad track sample {q}/{ridx}')
            tracks[q].append((ridx,x,y))
    extra={q:v[len(v)//2] for q,v in tracks.items() if v}
    indices=sorted(set(indices+[c[0] for c in extra.values()]))
    with ThreadPoolExecutor(4) as ex:
        jobs={k:ex.submit(decode,outputs/k,indices) for k in targets}
        sounds={k:ex.submit(audio,outputs/k) for k in targets}
        original=audio(src)
        if ref is None:
            ref=read_source(src,vdir)
        sounds={k:v.result() for k,v in sounds.items()}
        jobs={k:v.result() for k,v in jobs.items()}
    source_seconds=probe(src)[1]
    frames=sum(r['end']-r['begin'] for r in rows)
    report=dict(command=sp.list2cmdline([sys.executable,'-B',str(Path(__file__).resolve()),*map(str,(src,vdir,outputs,result))]),
        python=platform.python_version(),system=platform.platform(),numpy=np.__version__,random_seed=None,
        ffmpeg=sp.check_output(['ffmpeg','-version']).decode().splitlines()[0],source=src.name,
        bytes=src.stat().st_size,source_seconds=source_seconds,expected_frames=frames,seconds=round(frames/60,6),
        inputs={name:checksum(vdir/name) for name in ('timeline.json','positions.csv')},
        criteria=['Timeline continuous and includes every annotated serve and finish. No overlapping source intervals.',
            'Both H.264 1080p60 files decode without errors, metadata and decoded count match edit, duration within one frame.',
            'Decoded 48 kHz stereo duration within AAC padding. Pearson correlation >=0.90 per rally vs original stereo after dropping 10ms at both ends. Same PCM across both edits.',
            'Compare native first/middle/last of each clip to source resampled at 60 fps and transformed to BT.709 at 384x216. Luma correlation >=0.97 outside corner label.',
            'For each annotated rally one sampled marker must alter the 11x11 region about its center at 384x216 by >=30 gray levels at one pixel.'],
        scope='Verifies timeline preservation, not whether an unannotated rally exists or whether every track follows the shuttle.',
        files={},observations=[],errors=errors)
    clips=[]; offset=0; prev=0
    for q,r in enumerate(rows,1):
        a,b,k=r['begin'],r['end'],r['offset']
        if (q!=r['number'] or offset!=k or a<prev or not a/60<=r['serve']<r['landing']<=b/60 or
            a!=round(60*r['clip_in']) or b!=round(60*r['clip_out']) or b>round(60*source_seconds) or
            len(tracks[q])!=r['tracked_frames']): errors.append(f'R{q} timing/track count')
        offset+=b-a; prev=b
        stats={'rally':q,'serve':r['serve'],'finish':r['landing'],'source_first':a,'source_last':b-1,
               'edit_first':k,'edit_last':k+b-a-1,'tracked':len(tracks[q]),'marker_change':None}
        if q in extra:
            n,x,y=extra[q]; j=indices.index(n); x//=5; y//=5
            patch=np.s_[max(0,y-5):y+6,max(0,x-5):x+6]
            stats['marker_change']=int(np.abs(jobs[targets[0]][1][j][patch].astype(int)-jobs[targets[1]][1][j][patch]).max())
            if stats['marker_change']<30: errors.append(f'R{q} weak marker')
        else: errors.append(f'R{q} no track')
        for file in targets:
            code=file.split('.')[0]
            ac=rho(original[a*800+480:b*800-480],sounds[file][k*800+480:(k+b-a)*800-480])
            stats[code+'_audio']=ac
            if ac<.90: errors.append(f'{code} R{q} audio {ac}')
            for j in range(3*(q-1),3*q):
                _,pos,_,out=pairs[j]
                vc=rho(ref[j][20:,:],jobs[file][1][indices.index(out)][20:,:])
                stats[code+'_'+pos]=vc
                if vc<.97: errors.append(f'{code} R{q} {pos} {vc}')
        clips.append(stats)
    for file in targets:
        data=jobs[file][0]; report['files'][file]=data
        v,a=data['streams']; sample_count=len(sounds[file])
        data.update(audio_samples=sample_count,audio_sha256=hashlib.sha256(sounds[file]).hexdigest())
        if not (v['codec_name']=='h264' and v['width']==1920 and v['height']==1080 and v['avg_frame_rate']=='60/1'
                and frames==int(v['nb_frames'])==data['decoded'] and a['codec_name']=='aac' and a['channels']==2
                and a['sample_rate']=='48000' and abs(sample_count-frames*800)<=1024 and
                max(abs(float(t)-frames/60) for t in [v['duration'],a['duration'],data['duration']])<1/60):
            errors.append(file+' media properties')
    if not np.array_equal(*sounds.values()): errors.append('soundtracks differ')
    report.update(rallies=len(rows),checked_frames_per_edit=len(pairs),positions=sum(map(len,tracks.values())),
        minimum_video_rho=min(c[f+'_'+s] for c in clips for f in ('clean','trail') for s in ('first','middle','last')),
        minimum_audio_rho=min(c[f+'_audio'] for c in clips for f in ('clean','trail')),status='FAIL' if errors else 'PASS')
    with (result/'rallies.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=clips[0].keys())
        writer.writeheader();writer.writerows(clips)
    (result/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors: raise SystemExit(1)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))

"""Make frame-matched clean / trail versions, plus a source-to-edit manifest."""
from pathlib import Path
import argparse,json,subprocess,csv,math,sys,wave
from collections import Counter
import numpy as np
from flights import data,resolve,chunks

def timeline(plan):
    rr=json.loads((plan/'match.json').read_text(encoding='utf8'))['rallies']
    n=0; prev=-1
    for r in rr:
        a,b=round(r['clip_in']*60),round(r['clip_out']*60)
        if b<=a:raise ValueError('empty clip')
        if a<prev:raise ValueError('padded clips overlap; review boundary')
        r.update(begin=a,end=b,offset=n)
        n+=b-a;prev=b
    return rr,n

def framesets(paths,pts,rows,court=None):
    d=data(paths)
    times=np.loadtxt(pts,skiprows=1,delimiter=',')[:,1]
    freq=Counter((round(x/5),round(y/5)) for p in d.values() for x,y,v in p)
    size=max(38,len(d)//105)
    for t,vals in d.items():
        d[t]=[(x,y,v) for x,y,v in vals if freq[round(x/5),round(y/5)]<size]
    if court:
        from court import filter_candidates
        src,override,folder=court
        bounds=filter_candidates(src,rows,d,override,folder,times)
    blocks=resolve(d)
    pieces=[]
    for ar in blocks:
        # A peak on a white shoe or line can fit between two real observations.
        for _ in range(2):
            if len(ar)<4:break
            xy=ar[:,1:3];s=np.linalg.norm(np.diff(xy,axis=0),axis=1)
            rm=1+np.where((np.minimum(s[1:],s[:-1])>30)&
                (np.linalg.norm(xy[2:]-xy[:-2],axis=1)<.42*(s[1:]+s[:-1])))[0]
            if not len(rm):break
            ar=np.delete(ar,rm,axis=0)
        if len(ar)<3:continue
        dv=np.diff(ar[:,1:3],axis=0); dt=np.diff(ar[:,0])
        v=np.linalg.norm(dv,axis=1)/dt
        split=np.where((dt>3)|(v>157)|((v>39)&(v>np.r_[v[1:],0]*3.1)&(v>np.r_[0,v[:-1]]*3.1)))[0]+1
        for z in np.split(ar,split):
            if len(z)<3:continue
            # Trim jumps that are inconsistent with adjacent displacements.
            for _ in range(2):
                for _ in range(2):
                    if len(z)>3:
                        u=np.diff(z[:3,1:3],axis=0)
                        if (np.linalg.norm(u[0])>34 and (np.linalg.norm(u[0])>3*np.linalg.norm(u[1]) or u[0]@u[1]<0)):z=z[1:]
                    z=z[::-1]
            if len(z)<3:continue
            v=np.diff(z[:,1:3],axis=0)/np.diff(z[:,0,None],axis=0)
            cs=(v[1:]*v[:-1]).sum(axis=1)/(np.linalg.norm(v[1:],axis=1)*np.linalg.norm(v[:-1],axis=1)+.01)
            for a in np.split(z,np.nonzero(cs<-.3)[0]+2):
                if len(a)<3:continue
                span=np.linalg.norm(np.ptp(a[:,1:3],axis=0))
                if span<38 or (len(a)<5 and span<72) or np.median(a[:,3])<.292:continue
                ix=a[:,0].astype(int); p=a.copy(); p[:,0]=times[ix]; pieces.append(p)
    if court:
        left,right=bounds['core_left'],bounds['core_right']
        edge_times=[]
        for p in pieces:
            mask=((left>0)&(p[:,1]<left+15))|((right<1919)&(p[:,1]>right-15))
            if mask.any():
                edge_times.append(float(p[mask,0][0]))
        for r in rows:
            r['edge_times']=[round(t,3) for t in edge_times if r['serve']<=t<r['landing']]
        from quality import gaps
        gaps(rows,pieces,folder)
    return pieces

def stamp(t):
    v=math.floor(t*100+.00001);return f'{v//360000}:{v//6000%60:02d}:{v//100%60:02d}.{v%100:02d}'

def trails(folder,rr,paths,ptspath,accept=None,court=None,*,legacy_overlay=False):
    pieces=framesets(paths,ptspath,rr,court)
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Track,Arial,32,&H00FFFFFF,&H00FFFFFF,&H00221C0A,&H00000000,0,0,0,0,100,100,0,0,1,1,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    f=(folder/'trail.ass').open('w',encoding='utf8');f.write(header)
    loc=(folder/'positions.csv').open('w',newline='',encoding='utf8')
    wr=csv.writer(loc);wr.writerow(['rally','source_seconds','output_frame_60','group','x_px','y_px','type'])
    def draw(l,s,e,cmd):f.write(f'Dialogue: {l},{stamp(s/60)},{stamp(e/60)},Track,,0,0,0,,{cmd}\n')
    for r in rr:
        q=r['number'];i=r['begin'];j=r['end'];k=r['offset'];L=j-i
        # Keep a small counter clear of the playing area.
        draw(0,k,k+L,r'{\an7\pos(0,0)\p1\bord0\1c&H25180A&\alpha&H31&}m 40 36 l 194 36 194 88 40 88')
        draw(0,k,k+L,r'{\an7\pos(0,0)\p1\bord0\1c&H46E9FF&}m 40 36 l 46 36 46 88 40 88')
        draw(1,k,k+L,r'{\an4\pos(60,63)\bord0\b1\fs24\fsp1}RALLY  '+r'{\fs34\1c&H46E9FF&}'+f'{q:02d}')
        # Old archives included padded observations and drew tails to clip end.
        # New edits use one half-open interval for both coverage counts.
        first,stop=i,j
        if not legacy_overlay:
            first=max(i,math.ceil(r['serve']*60-1e-7))
            stop=min(j,math.ceil(r['landing']*60-1e-7))
        if stop<=first:raise ValueError(f'No active frames in rally {q}')
        valid={};groups=0
        for p in pieces:
            if p[0,0]>r['landing']+.055 or p[-1,0]<r['serve']-.035:continue
            z=p[(p[:,0]>=r['serve']-.06)&(p[:,0]<=r['landing']+.06)]
            if len(z)<3:continue
            if accept is not None and not accept(r,z):continue
            a,b=round(z[0,0]*60),round(z[-1,0]*60)
            if not legacy_overlay:
                a,b=max(first,a),min(stop-1,b)
                if b<a:continue
            groups+=1
            real=set(np.rint(z[:,0]*60).astype(int))
            for t in range(a,b+1):
                x,y=[round(np.interp(t/60,z[:,0],z[:,col])) for col in (1,2)]
                if legacy_overlay or t in real or t not in valid:
                    valid[t]=(x,y,groups,int(t in real))
        r['tracked_frames']=len(valid)
        r['samples']=sum(p[-1] for p in valid.values())
        if legacy_overlay:
            r['active_frames']=round(60*(r['landing']-r['serve']))
        else:
            r['interpolated_frames']=len(valid)-r['samples']
            r['active_frames']=stop-first
        r['segments']=groups
        if not valid:continue
        for t,(x,y,g,obs) in sorted(valid.items()):
            wr.writerow([q,round(t/60,5),t-i+k,g,x,y,'peak' if obs else 'between'])
        # A short fading tail, with a hollow ring leaving the actual shuttle visible.
        hist=[]
        for t in range(first,stop):
            now=t-i+k
            if t in valid:
                x,y,g,_=valid[t]
                if hist and (t-hist[-1][0]>6 or math.hypot(hist[-1][1]-x,hist[-1][2]-y)>95):hist=[]
                hist.append((t,x,y,g))
            hist=[pt for pt in hist if pt[0]>=t-24]
            if not hist:continue
            if t-hist[-1][0]>6:hist=[];continue
            for age,tail,head,col,alpha in [(18,24,17,'1276FF','90'),(12,17,11,'0C9BFF','60'),(6,11,5,'16C8FF','28'),(0,5,0,'44F0FF','05')]:
                seg=[v for v in hist if t-tail<=v[0]<=t-head]
                if len(seg)<2:continue
                paths2=[]
                for jx,(T,X,Y,G) in enumerate(seg):
                    if jx==0 or (G!=seg[jx-1][3] and (T>seg[jx-1][0]+1 or math.hypot(X-seg[jx-1][1],Y-seg[jx-1][2])>36)):continue
                    _,A,B,_=seg[jx-1];dx=X-A;dy=Y-B;l=math.hypot(dx,dy)
                    if l<.1:continue
                    w=3.15-(t-T)*.091;u=dx/l;v=dy/l
                    pts=[(A-v*w-u,B+u*w-v),(X-v*w+u,Y+u*w+v),(X+v*w+u,Y-u*w+v),(A+v*w-u,B-u*w-v)]
                    paths2.append('m '+' l '.join(f'{round(a)} {round(b)}' for a,b in pts))
                if paths2:
                    draw(2,now,now+1,r'{\an7\pos(0,0)\p1\bord1.35\1c&H'+col+r'&\3c&H2A1C09&\alpha&H'+alpha+r'&}'+ ' '.join(paths2))
            if t in valid:
                circle=[]
                for radius,sg in [(15,1),(11,-1)]:
                    circle.append('m '+' l '.join(f'{round(x+radius*math.cos(j*math.pi/14))} {round(y+sg*radius*math.sin(j*math.pi/14))}' for j in range(28)))
                draw(3,now,now+1,r'{\an7\pos(0,0)\p1\bord1.45\1c&H4BF6FF&\3c&H301B08&}'+' '.join(circle))
    f.close();loc.close()

def overlay(src,plan,track,folder,rows,*,legacy_overlay=False):
    paths=[track/'candidates.csv']
    if (track/'secondary.csv').exists():paths.append(track/'secondary.csv')
    court=None if legacy_overlay else (src,plan.parent/'session'/'court.json',folder)
    trails(folder,rows,paths,track/'pts_map.csv',court=court,legacy_overlay=legacy_overlay)
    (folder/'timeline.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')

def render(src,plan,track,folder,out,software=False,*,legacy_overlay=False):
    src=src.resolve();out=out.resolve();folder=folder.resolve();out.mkdir(parents=True,exist_ok=True);folder.mkdir(parents=True,exist_ok=True)
    rows,n=timeline(plan)
    overlay(src,plan,track,folder,rows,legacy_overlay=legacy_overlay)
    print('total frames',n, 'coverage per rally', [round(100*r['tracked_frames']/r['active_frames']) for r in rows],flush=True)
    pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(src),'-map','0:a:0','-ac','2','-ar','48000','-f','s16le','-'])
    pcm=np.frombuffer(pcm,dtype='<i2').reshape(-1,2)
    fade=np.linspace(0,1,240)[:,None]
    with wave.open(str(folder/'edit.wav'),'wb') as wav:
        wav.setparams((2,2,48000,n*800,'NONE','not compressed'))
        for r in rows:
            part=pcm[r['begin']*800:r['end']*800].copy()
            part[:240]=(part[:240]*fade).astype('int16');part[-240:]=(part[-240:]*fade[::-1]).astype('int16')
            wav.writeframes(part.tobytes())
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,color_transfer','-of','json',str(src)]))['streams'][0]
    if (probe['width'],probe['height'])!=(1920,1080):raise ValueError('Expected 1920x1080')
    expr='+'.join("between(n,%s,%s)"%(r['begin'],r['end']-1) for r in rows)
    color='zscale=transfer=bt709:primaries=bt709:matrix=bt709:npl=720,' if probe.get('color_transfer')=='arib-std-b67' else ''
    filt=f"[0:v:0]fps=60,select='{expr}',setpts=N/(60*TB),{color}format=yuv420p,setsar=1,split=2[clean][tmp];[tmp]ass=trail.ass[trail]"
    cmd=['ffmpeg','-nostdin','-loglevel','error','-stats_period','10','-progress','progress.log','-n']
    if not software:cmd+=['-hwaccel','cuda']
    cmd+=['-i',str(src),'-i','edit.wav','-filter_complex_threads','6','-filter_complex',filt]
    for label in ['clean','trail']:
        cmd+=['-map',f'[{label}]','-map','1:a:0','-map_metadata','-1','-map_chapters','-1']
        cmd+=(['-c:v','libx264','-crf','17','-preset','veryfast'] if software else ['-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq','17','-b:v','0','-spatial-aq','1','-aq-strength','6'])
        cmd+=['-g','120','-pix_fmt','yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out/f'{label}.mp4')]
    (folder/'command.json').write_text(json.dumps(cmd,ensure_ascii=False),encoding='utf8')
    subprocess.run(cmd,cwd=folder,check=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('source','plan','track','tmp','output'):ap.add_argument(name,type=Path)
    ap.add_argument('--software',action='store_true')
    a=ap.parse_args();render(a.source,a.plan,a.track,a.tmp,a.output,a.software)

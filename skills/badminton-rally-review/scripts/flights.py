"""Combine RallyLens heatmap peaks in source coordinates. No interpolation over lost flights."""
import csv,math,sys,itertools
from pathlib import Path
import numpy as np
from collections import defaultdict

def data(paths):
    d=defaultdict(list)
    for i,p in enumerate(paths):
        with open(p) as f:
            for r in csv.DictReader(f):
                a,b,v,k=map(float,(r['x'],r['y'],r['conf'],r['n']))
                if v<.115:continue
                t=round(float(r['t'])*30)
                row=d[t]
                for j,(x,y,c) in enumerate(row):
                    if (x-a)**2+(y-b)**2<11**2:
                        if v>c:x,y=a,b
                        row[j]=x,y,max(c,v)+.025
                        break
                else:row.append((a,b,v))
    return d

def resolve(d):
    # Score two consecutive displacement vectors. Permit one or two missed frames.
    pts={}; keys=sorted(d)
    for t in keys:
        for x,y,c in d[t]:
            if c<.135:continue
            best=0; hyp=None
            for before in (1,2,3):
                for X,Y,C in d.get(t-before,()):
                    dx=(x-X)/before;dy=(y-Y)/before
                    sp=math.hypot(dx,dy)
                    if sp<2.2 or sp>216:continue
                    for after in (1,2,3):
                        for z,w,e in d.get(t+after,()):
                            vx=(z-x)/after;vy=(w-y)/after
                            s=math.hypot(vx,vy)
                            if s<2.2 or s>216 or sp*s==0:continue
                            dev=math.hypot(vx-dx,vy-dy)
                            if dev>5+(sp+s)*(.16+.028*(before+after)) or dx*vx+dy*vy < -.1*s*sp:continue
                            score=(c*.5+C*.25+e*.25)-.036*(before+after-2)-.09*dev/(4+.3*sp)+min(.12,(s+sp)*.0035)
                            if score>best:
                                hyp=[(t-before,X,Y,C),(t,x,y,c),(t+after,z,w,e)]
                                best=score
            if best<.29:continue
            for tt,xx,yy,cc in hyp:
                qual=best+cc*.2+(.04 if tt==t else 0)
                if tt not in pts or pts[tt][3]<qual:pts[tt]=[xx,yy,cc,qual]
    blocks=[];b=[]
    for t,(x,y,c,q) in sorted(pts.items()):
        if b:
            a,X,Y,C=b[-1]
            g=t-a;dx=x-X;dy=y-Y;sp=math.hypot(dx,dy)/g
            if g>4 or sp>190 or (g>1 and sp>110):blocks.append(b);b=[]
        b.append((t,x,y,c))
    if b:blocks.append(b)
    valid=[]
    for b in blocks:
        if len(b)<3:continue
        x=np.array(b)
        # Break at isolated large jumps before scoring each segment
        v=np.linalg.norm(np.diff(x[:,1:3],axis=0),axis=1)/np.diff(x[:,0])
        cut=[i+1 for i,s in enumerate(v) if s>48 and s>2.7*max(v[i-1] if i else s,v[i+1] if i+1<len(v) else s)]
        for a in np.split(x,cut):
            if len(a)<3:continue
            span=np.linalg.norm(np.ptp(a[:,1:3],axis=0))
            if (span<40 or np.median(a[:,3])<.25 or (span<72 and np.mean(a[:,3])<.42)
                or (len(a)<5 and (np.mean(a[:,3])<.44 or span<88))):continue
            valid.append(a)
    return valid

def chunks(blocks):
    for ar in blocks:
        d=np.diff(ar[:,1:3],axis=0)/np.diff(ar[:,0,None],axis=0)
        dots=(d[1:]*d[:-1]).sum(axis=1)/(np.linalg.norm(d[1:],axis=1)*np.linalg.norm(d[:-1],axis=1)+.001)
        for b in np.split(ar,np.nonzero(dots<.19)[0]+2):
            if len(b)>=2:yield b
def overview(blocks,lo=0,hi=600):
    for b in chunks(blocks):
        t,x,y,c=b[0];u,v,w,j=b[-1]
        if t/30>=lo and t/30<=hi:print(f'{t/30:6.2f}-{u/30:6.2f} {x:4.0f},{y:3.0f}>{v:4.0f},{w:3.0f} minY{b[:,2].min():3.0f}  {len(b):2d} {np.mean(b[:,3]):.2f}')
if __name__=='__main__':
    overview(resolve(data(sys.argv[3:] or ['work/track/candidates.csv'])),float(sys.argv[1]),float(sys.argv[2]))

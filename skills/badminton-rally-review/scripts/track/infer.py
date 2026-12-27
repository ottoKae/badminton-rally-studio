"""RallyLens TrackNetV3 runner. See LICENSE and THIRD_PARTY_NOTICES.md.

Run next to the unmodified RallyLens tracknet.py and shuttle_tracknet.pth.
Uses a background image followed by eight RGB images, as in TrackNetV3.
Each output record is a candidate, not a confirmed shuttle measurement.
"""
import argparse, csv, json, hashlib, subprocess, time, sys
from pathlib import Path
import numpy as np
import torch
from tracknet import TrackNet, Conv2DBlock

DIR=Path(__file__).resolve().parent
SRC='https://github.com/indraseptianto/badminton-rallylens/tree/cd32b981f39e562a45d2195d20ed228e5133b9d7'
MODEL_SHA='08b7e904dae4fd5250d51cd82c4d58d1663351f32037df6aed77547065f026a5'
def frames(p,crop,fps,start,length):
    x,y,w,h=crop
    args=['ffmpeg','-nostdin','-hide_banner','-v','error']
    if not p.software: args+=['-hwaccel','cuda']
    args+=['-ss',str(start),'-i',p.video]
    if length: args+=['-t',str(length)]
    args+=['-map','0:v:0','-vf',f'fps={fps}:round=near,crop={w}:{h}:{x}:{y},scale=512:288:flags=bilinear,format=rgb24',
           '-an','-f','rawvideo','pipe:1']
    with subprocess.Popen(args,stdout=subprocess.PIPE,bufsize=2**20) as proc:
        while True:
            data=proc.stdout.read(288*512*3)
            if not data: break
            yield np.frombuffer(data,dtype=np.uint8).reshape(288,512,3)
        if proc.wait(): raise RuntimeError('ffmpeg decode failed')

def getmodel(p):
    torch.set_num_threads(2)
    torch.manual_seed(0)
    model=TrackNet(27,8).eval()
    f=DIR/'shuttle_tracknet.pth'
    if hashlib.sha256(f.read_bytes()).hexdigest()!=MODEL_SHA: raise ValueError('unexpected weights')
    model.load_state_dict(torch.load(f,map_location='cpu',weights_only=True))
    for block in model.modules():
        if isinstance(block, Conv2DBlock):
            block.conv=torch.nn.utils.fuse_conv_bn_eval(block.conv,block.bn)
            block.bn=torch.nn.Identity()
    if p.nearest: model._up=torch.nn.Upsample(scale_factor=2,mode='nearest')
    model.to(p.device, memory_format=torch.channels_last)
    if p.device=='cuda': model.half()
    return model

def candidates(heatmaps):
    b,t,h,w=heatmaps.shape
    # Small nonoverlapping cells are cheaper than copying full heatmaps to the host.
    peaks,inds=torch.nn.functional.max_pool2d(heatmaps,8,8,return_indices=True)
    values,order=peaks.flatten(-2).topk(10,dim=-1)
    indices=inds.flatten(-2).gather(-1,order)
    # Subpixel refinement using the centroid of the local peak.
    offsets=torch.arange(-4,5,device=indices.device)
    xx=(indices.remainder(w)[...,None,None]+offsets).clamp_(0,w-1)
    yy=(indices.div(w,rounding_mode='floor')[...,None,None]+offsets[:,None]).clamp_(0,h-1)
    weights=heatmaps.flatten(-2).gather(-1,(yy*w+xx).flatten(-3)).view(b,t,10,9,9).float()
    sums=weights.sum((-1,-2)).clamp_min_(1e-6)
    return torch.stack([(weights*xx).sum((-1,-2))/sums,(weights*yy).sum((-1,-2))/sums,values],-1).cpu().numpy()

def reduce_votes(votes):
    choices=[]
    for box in votes:
        keep=[]
        for x,y,v in box:
            if v<.008: break
            if any((x-a)**2+(y-b)**2<9**2 for a,b in keep): continue
            keep.append((x,y))
            for i,(a,b,c,n,s) in enumerate(choices):
                if (x-a)**2+(y-b)**2<6**2:
                    choices[i]=((a*s+x*v)/(s+v),(b*s+y*v)/(s+v),max(c,v),n+1,s+v)
                    break
            else: choices.append((x,y,v,1,v))
    return sorted(choices,key=lambda r:-r[2])[:4]

@torch.inference_mode()
def run(p):
    start=time.monotonic()
    x,y,w,h=p.crop
    rows=hits=nhigh=0
    model=getmodel(p)
    bg=np.median(np.stack(list(frames(p,p.crop,2,p.start,min(25,p.duration or 25)))),axis=0).astype('uint8')
    print('Ready',p.crop,p.device,round(time.monotonic()-start,1),flush=True)
    it=iter(frames(p,p.crop,p.fps,p.start,p.duration))
    buf=[]; first=0; votes={}; count=0
    out=Path(p.out)
    with out.open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(('t','x','y','conf','n'))
        while True:
            target=p.step*(p.batch-1)+8
            while len(buf)<target:
                frame=next(it,None)
                if frame is None: break
                buf.append(frame); count+=1
            if not buf: break
            end=len(buf)<target
            if end: buf.extend([buf[-1]]*(target-len(buf)))
            batch=np.stack([np.concatenate([bg]+buf[k:k+8],axis=-1) for k in range(0,target-7,p.step)])
            data=torch.from_numpy(batch).permute(0,3,1,2).to(device=p.device,dtype=next(model.parameters()).dtype).div_(255)
            preds=candidates(model(data))
            for j,window in enumerate(preds):
                for i,box in enumerate(window):
                    votes.setdefault(first+j*p.step+i,[]).append(box)
            stop=count if end else first+p.step*p.batch
            for idx in range(first,stop):
                resolved=reduce_votes(votes.pop(idx))
                if resolved:
                    hits+=resolved[0][2]>.1
                    nhigh+=resolved[0][2]>.5
                    for a,b,v,n,s in resolved:
                        writer.writerow((f'{p.start+idx/p.fps:.6f}',f'{x+(a+.5)*w/512-.5:.2f}',
                                         f'{y+(b+.5)*h/288-.5:.2f}',f'{v:.5f}',n))
                        rows+=1
            if first//300!=stop//300 or end:
                f.flush()
                print(f'{p.start+stop/p.fps:.2f}s {nhigh}/{hits}/{stop} high/medium/all, {stop/(time.monotonic()-start):.1f} fps',flush=True)
            first=stop
            if end: break
            buf=buf[p.step*p.batch:]
    meta={'source':SRC,'model_sha256':MODEL_SHA,'python':sys.version,'torch':torch.__version__,'numpy':np.__version__,
          'ffmpeg':subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
          'seed':0,'frames':count,'high_0.5':int(nhigh),'medium_0.1':int(hits),'rows':rows,'seconds':time.monotonic()-start,
          'parameters':vars(p),'cmd':subprocess.list2cmdline([sys.executable,*sys.argv]),
          'criteria':'ffmpeg success and candidates above 0.5 present. Not a measured accuracy.',
          'success':bool(count and nhigh)}
    if p.device=='cuda':meta.update(gpu=torch.cuda.get_device_name(),peak_mb=torch.cuda.max_memory_reserved()/1048576)
    out.with_suffix('.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
    print(meta,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--start',type=float,default=0)
    ap.add_argument('--duration',type=float,default=0)
    ap.add_argument('--fps',type=int,default=30)
    ap.add_argument('--crop',type=int,nargs=4,default=[352,0,1344,756])
    ap.add_argument('--step',type=int,default=4,choices=[1,2,4,8])
    ap.add_argument('--batch',type=int,default=3)
    ap.add_argument('--out',default='candidates.csv')
    ap.add_argument('--device',choices=['cuda','cpu'],default='cuda')
    ap.add_argument('--software',action='store_true')
    ap.add_argument('--nearest',action='store_true')
    run(ap.parse_args())

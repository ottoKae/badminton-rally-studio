"""Track inside reviewed player windows. Raw landmarks and audit sheets are private."""
import argparse
import json
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import vision
from frames import label, load, sample, save, sha, write

from candidates import MODEL_SHA, shirt
BONES=[(11,12),(11,13),(13,15),(12,14),(14,16),(11,23),(12,24),(23,24),
       (23,25),(25,27),(24,26),(26,28),(27,29),(28,30),(29,31),(30,32)]
CORE={11,12,23,24}


def window(track, dt):
    a=np.asarray(track['anchors'],dtype=float)
    if a.ndim!=2 or a.shape[1]!=3 or not np.all(np.diff(a[:,0])>0):
        raise ValueError('Use ascending [offset, centre x, centre y] anchors')
    return np.array([np.interp(dt,a[:,0],a[:,i]) for i in [1,2]])


def infer(detector, im, center, h, origin):
    # A single, independently detected player per crop. Never reassign a missing track.
    xy = center-origin
    x,y=np.maximum(0,np.rint(xy-[.55*h,.72*h]).astype(int))
    crop=im[y:round(xy[1]+.72*h),x:round(xy[0]+.55*h)]
    ch,cw=crop.shape[:2]
    if min(ch,cw)<.75*h:
        return {}
    big=cv2.resize(crop,(round(384*cw/ch),384),interpolation=cv2.INTER_CUBIC)
    result=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                   data=cv2.cvtColor(big,cv2.COLOR_BGR2RGB)))
    candidates=[]
    for person in result.pose_landmarks:
        raw={i:np.array([x+origin[0]+lm.x*cw,y+origin[1]+lm.y*ch,min(lm.presence,lm.visibility)])
             for i,lm in enumerate(person) if 11<=i<=32 and i not in range(17,23)
             and lm.visibility>=.65 and lm.presence>=.65 and 0<=lm.x<=1 and 0<=lm.y<=1}
        if not CORE.issubset(raw):
            continue
        mid=np.mean([raw[i][:2] for i in CORE],axis=0)
        dist=np.linalg.norm(mid-center)/h
        torso=np.linalg.norm((raw[11]+raw[12]-raw[23]-raw[24])[:2])/(2*h)
        if dist>.19 or not .115<=torso<=.39:
            continue
        # Unstable endpoints must not create long artificial bone segments.
        for a,b in BONES:
            if b not in CORE and (a not in raw or b not in raw or
                                  np.linalg.norm((raw[a]-raw[b])[:2])>h*(.19 if b>=29 else .34)):
                raw.pop(b,None)
        candidates.append((dist,raw))
    candidates.sort(key=lambda a:a[0])
    if not candidates or (len(candidates)>1 and candidates[1][0]-candidates[0][0]<.09):
        return {}
    return candidates[0][1]


def stable(raw, k, height):
    # Require temporal support. Smooth a point only across immediate visible neighbours.
    result={}
    for i,val in raw[k].items():
        near=[raw[j][i] for j in (k-1,k+1) if 0<=j<len(raw) and i in raw[j]
              and np.linalg.norm((val-raw[j][i])[:2])<height*(.105 if i in CORE else .20)]
        if not near:
            continue
        x,y=((val*2+sum(near))/(2+len(near)))[:2]
        result[str(i)]=[round(float(x),1),round(float(y),1),round(float(val[2]),3)]
    if not all(str(i) in result for i in CORE):
        return {}
    for a,b in BONES:
        if str(a) not in result:
            result.pop(str(b),None)
    return result


def track_one(video, meta, detector, shot, track):
    height=int(track['height'])
    t=float(track.get('contact',shot['t']))
    if not np.isfinite(t) or abs(t-shot['t'])>.25:
        raise ValueError('Check contact time against shots.csv')
    centres=np.asarray([a[1:] for a in track['anchors']])
    origin=np.maximum(0,(centres.min(axis=0)-height).astype(int)//2*2)
    stop=np.minimum([meta['width'],meta['height']],(centres.max(axis=0)+height).astype(int)//2*2)
    frames=sample(video,meta,t,[*origin,*(stop-origin)])
    raw=[]
    for tm,im in frames:
        visible=not any(a<=tm-t<=b for a,b in track.get('hide',[]))
        raw.append(infer(detector,im,window(track,tm-t),height,origin) if visible else {})
    samples=[]
    tiles=[]
    jumps=[]
    previous=None
    for k,(tm,im) in enumerate(frames):
        pose=stable(raw,k,height)
        cx,cy=window(track,tm-t)
        box=[round(cx-height*.45),round(cy-height*.55),round(cx+height*.45),round(cy+height*.60)]
        if pose:
            mid=np.mean([pose[str(j)][:2] for j in CORE],axis=0)-origin
            colour=shirt(im,mid,.27*height)
            if previous is not None:
                then,xy,bgr=previous
                if tm-then > .17 or np.linalg.norm(xy-mid) > .16*height or np.linalg.norm(colour-bgr) > 145:
                    jumps.append(tm)
            previous=tm,mid,colour
        samples.append(dict(t=tm,box=box,pose=pose))
        if k%5==0:
            crop=cv2.getRectSubPix(im,(height,round(height*1.4)),tuple((np.array([cx,cy])-origin).tolist()))
            tile=cv2.resize(crop,(150,210))
            def loc(i):
                pt=np.array(pose[str(i)][:2])-[cx,cy]
                return tuple(np.rint(pt*150/height+[75,105]).astype(int))
            for a,b in BONES:
                if str(a) in pose and str(b) in pose:
                    cv2.line(tile,loc(a),loc(b),(30,255,239),2,cv2.LINE_AA)
            label(tile,f"#{shot['n']} {tm:.2f}",(3,15))
            if jumps and tm-jumps[-1] < .17:
                label(tile,'CHECK',(6,185),(90,160,255))
            if not pose:
                label(tile,'--',(6,200))
            tiles.append(tile)
    if len(tiles)<13:
        tiles.extend([np.zeros_like(tiles[0])]*(13-len(tiles)))
    return {**shot, 't':t, 'identity_checks':jumps, 'frames':samples, 'detected':sum(bool(x['pose']) for x in samples)},np.hstack(tiles)


def run(video,work,plan,model):
    idx=json.loads(load(work/'index.json'))
    controls=json.loads(load(plan))
    if sha(model)!=MODEL_SHA:
        raise ValueError('Expected the pinned pose_landmarker_full/float16/1 model')
    if not controls.get('player') or controls.get('source')!=idx['source'] or sha(video)!=idx['source']:
        raise ValueError('Confirm this player for this source')
    opts=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model.read_bytes()),
        num_poses=2, min_pose_detection_confidence=.4, min_pose_presence_confidence=.45)
    clips=[]
    rows=[]
    with vision.PoseLandmarker.create_from_options(opts) as detector:
        for shot in idx['shots']:
            track=controls['tracks'][str(shot['n'])]
            if 'skip' in track:
                clips.append({**shot,'skip':track['skip']})
                continue
            rec,row=track_one(video,idx['meta'],detector,shot,track)
            clips.append(rec)
            rows.append(row)
            print(shot['n'],rec['detected'], 'check' if rec['identity_checks'] else '', end=' | ',flush=True)
    for i in range(0,len(rows),5):
        write(work/f'audit-{i//5+1:02}.jpg',np.vstack(rows[i:i+5]))
    save(work/'tracks.json',dict(source=idx['source'],index=sha(work/'index.json'),plan=sha(plan),
                                  model=sha(model),player=controls['player'],clips=clips))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('video','work','plan','model'):
        p.add_argument(name,type=Path)
    run(**vars(p.parse_args()))

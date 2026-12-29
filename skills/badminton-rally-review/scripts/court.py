"""Estimate a conservative horizontal play area for fixed 1080p courts."""
import json
import subprocess
import numpy as np
from PIL import Image, ImageDraw
from flights import resolve


def _sample(src, rows):
    # Different rallies reduce interference from players standing on the paint.
    if not rows:
        raise ValueError('At least one rally is required for court detection')
    frames = []
    for index in np.unique(np.linspace(0, len(rows)-1, 5, dtype=int)):
        row = rows[index]
        t = (row['serve']+row['landing'])/2
        probe = subprocess.run(['ffmpeg','-nostdin','-v','error','-ss',str(t),'-i',str(src),
            '-frames:v','1','-vf','scale=960:540','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
        if probe.returncode == 0 and len(probe.stdout) == 540*960*3:
            frames.append(np.frombuffer(probe.stdout, np.uint8).reshape(540,960,3))
    return np.median(frames,axis=0).astype(np.uint8) if len(frames)>=min(3,len(rows)) else None


def _lines(rgb):
    # Locate neutral, high-contrast strips with court-coloured pixels on both sides.
    red, green, blue = rgb.astype(np.int16).transpose(2,0,1)
    floor = (green > red+14) & (green >= blue-16)
    support = np.flatnonzero(floor.mean(axis=1) > .46)
    if len(support) < 112:
        return None, []
    top = int(support[5])
    white = (red > 133) & (green-red < 23) & (abs(blue-red) < 38)
    mask = np.zeros_like(white)
    for d in (5,10,16):
        flank = floor[:,2*d:] & floor[:,:-2*d]
        contrast = red[:,d:-d] - np.maximum(red[:,2*d:],red[:,:-2*d]) > 24
        mask[:,d:-d] |= white[:,d:-d] & flank & contrast
    mask[:top+12] = False
    mask[:,[0,-1]] = False
    y, x = np.nonzero(mask[:,1:] & ~mask[:,:-1])
    _, end = np.nonzero(mask[:,:-1] & ~mask[:,1:])
    x = (x+end+1)/2
    if len(x)<80:
        return top, []
    # Vote for x(y) = intercept + slope * (y - top); paint extends toward the camera.
    votes = []
    for k in np.arange(-1.6,1.61,.01):
        hits = np.rint(x-k*(y-top)).astype(int)
        total = np.bincount(hits[(hits>=0)&(hits<960)],minlength=960)
        v = np.convolve(total,np.ones(5),'same')
        for a in np.flatnonzero((v > .55*(540-top)) & (v>=np.roll(v,-1)) & (v>np.roll(v,1))):
            votes.append((int(v[a]),int(a),round(float(k),3)))
    lines = []
    for n,a,k in sorted(votes,reverse=True):
        if any(abs(a-b)<11 and abs(k-m)<.12 for _,b,m in lines):
            continue
        lines.append((n,a,k))
    return top, lines


def _sideline(lines, top, mirror=False):
    # A pair of lengthwise white singles/doubles lines diverges toward the camera.
    # Constrain the search to the outer third. Do not treat the floor polygon
    # itself as the in-flight boundary — shuttles can be above the horizon.
    side = sorted((959-x,-s) if mirror else (x,s) for n,x,s in lines)
    pairs = [(x,s) for (x,s),(u,v) in zip(side,side[1:]) if
             0 < x < 320 and 8 <= u-x <= 64 and .08 < v-s < .95]
    if not pairs:
        return 0
    x, slope = max(pairs)
    # Keep a margin outside the narrower of the two ends.
    return max(0, round(2*(x+min(0,slope*(540-top))-6)))


def _connected_edge(candidates, limit, reverse):
    # Resolve only the sideline strip. Rescue edge shots when a continuous
    # trajectory extends back into the main play area.
    def depth(x):
        return limit-x if reverse else x-limit
    strip = {}
    for t,vals in candidates.items():
        points = [p for p in vals if -80<=depth(p[0])<=260]
        if points:
            strip[t] = points
    keep = set()
    for block in resolve(strip):
        if max(depth(x) for x in block[:,1]) >= 56:
            keep.update((int(t),x,y) for t,x,y,_ in block)
    return keep


def filter_candidates(src, rows, candidates, override, folder, times=None):
    """Filter in memory. Keep raw detector output for local review or a re-render."""
    rgb = _sample(src, rows)
    top, lines = _lines(rgb) if rgb is not None else (None,[])
    left = _sideline(lines, top)
    right = 1919-_sideline(lines, top, True)
    mode, reason = 'auto', 'Paint pairs found. Unresolved edges kept open.'
    # A court elsewhere in frame can have clearer lines. Check against play
    # near the serve, where the shuttle is usually inside the two sidelines.
    starts = []
    for r in rows:
        first = round(r['serve']*30)
        xs = [x for i in range(first,min(first+24,round(r['landing']*30)))
              for x,y,v in candidates.get(i,()) if v>=.30]
        if xs:
            starts.append(float(np.median(xs)))
    bounds = {}
    if override.is_file():
        bounds = json.loads(override.read_text(encoding='utf-8-sig'))
        if (not isinstance(bounds,dict) or not bounds or set(bounds)-{'left','right','exclude'}
                or ('left' in bounds)!=('right' in bounds)):
            raise ValueError('Provide both left and right or a list of exclude windows in session/court.json')
    masked = 0
    windows = bounds.get('exclude',[])
    if not isinstance(windows,list):
        raise ValueError('Expected a list of reviewed windows')
    for box in windows:
        if (not isinstance(box,list) or len(box)!=6 or times is None or
                not all(type(v) in (int,float) and np.isfinite(v) for v in box)):
            raise ValueError('Expected [start, end, x0, y0, x1, y1] in source seconds and pixels')
        a,b,x0,y0,x1,y1 = box
        if not (0<=a<b and 0<=x0<x1<=1920 and 0<=y0<y1<=1080):
            raise ValueError('Invalid court exclusion')
        for t in np.flatnonzero((times>=a)&(times<b)):
            if t in candidates:
                values = candidates[t]
                candidates[t] = [p for p in values if not (x0<=p[0]<x1 and y0<=p[1]<y1)]
                masked += len(values)-len(candidates[t])
    if 'left' in bounds:
        left,right = bounds['left'],bounds['right']
        if not (type(left) is int and type(right) is int and 0<=left<right<=1919):
            raise ValueError('Court limits must be integer source pixels, 0 <= left < right <= 1919')
        mode,reason = 'manual','Reviewed pixel limits from session/court.json'
    elif rgb is None or (left==0 and right==1919) or len(starts)<3 or sum(left+36<x<right-36 for x in starts)<.85*len(starts):
        mode,reason = 'fallback','Uncertain paint or conflicting serve locations. Inspect the full width.'
        left,right = 0,1919
    kept = set()
    core_left,core_right = left,right
    if mode == 'auto':
        if left:
            kept |= _connected_edge(candidates,left,False)
            core_left = left+56
        if right<1919:
            kept |= _connected_edge(candidates,right,True)
            core_right = right-56
    excluded = rescued = 0
    if (left,right)!=(0,1919):
        for t,vals in candidates.items():
            keep = []
            for x,y,c in vals:
                if core_left<=x<=core_right:
                    keep.append((x,y,c))
                elif (t,x,y) in kept:
                    keep.append((x,y,c))
                    rescued += 1
            excluded += len(vals)-len(keep)
            candidates[t] = keep
    doc = dict(preview_available=rgb is not None,mode=mode,left=left,right=right,reason=reason,excluded=excluded+masked,
               reviewed_windows=len(windows),masked=masked,
               core_left=core_left,core_right=core_right,rescued=rescued,
               outside_margin=80 if mode=='auto' else 0,
               serve_samples=len(starts),size=[1920,1080],floor_y=None if top is None else top*2,
               paint=[dict(support=n,x_at_floor=2*x,dx_dy=s) for n,x,s in lines])
    (folder/'court.json').write_text(json.dumps(doc,indent=2),encoding='utf8')
    print('Court',mode,left,right,reason,flush=True)
    preview = folder/'court.jpg'
    image = Image.fromarray(rgb) if rgb is not None else Image.new('RGB',(960,540))
    draw = ImageDraw.Draw(image)
    if rgb is None:
        draw.text((370,258),'No reliable video preview',fill='white')
    for n,x,s in lines:
        draw.line((x,top,x+s*(540-top),539),fill='#43ffff',width=2)
    for x in (core_left,core_right):
        draw.line((x//2,0,x//2,539),fill='#ff9772')
    for x in (left,right):
        draw.line((x//2,0,x//2,539),fill='#ffcf36',width=2)
    draw.rectangle((0,0,360,26),fill='#102d29')
    draw.text((8,6),f'Court {mode}   x = {left} .. {right} px   |   filtered {excluded+masked}',fill='white')
    image.save(preview,quality=88)
    return doc

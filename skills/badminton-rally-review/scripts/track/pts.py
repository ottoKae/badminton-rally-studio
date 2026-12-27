"""Map FFmpeg fps=30:round=near samples to source presentation timestamps.

Assumes a zero-origin, nonnegative video timeline and one decoded frame per
packet. Source PTS are in presentation order after sorting. FFmpeg uses the
last source frame that rounds down to the output index, or an earlier one.
"""
from pathlib import Path
import argparse, json, subprocess, csv
from fractions import Fraction
import numpy as np

def pts_map(video,count,fps,out):
    details=json.loads(subprocess.check_output([
        'ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=time_base,start_time:packet=pts','-of','json',str(video)]))
    tb=Fraction(details['streams'][0]['time_base'])
    pts=np.sort(np.array([int(i['pts']) for i in details['packets']],dtype=np.int64))
    if pts[0]!=0 or not np.all(np.diff(pts)>0):
        raise ValueError('Requires distinct presentation timestamps beginning at zero')
    slots=(2*pts*fps*tb.numerator+tb.denominator)//(2*tb.denominator)
    ix=np.searchsorted(slots,np.arange(count),side='right')-1
    known=pts[ix]*float(tb)
    expected=np.arange(count)/fps
    np.savetxt(out,np.stack([expected,known],axis=1),delimiter=',',header='t,pts',comments='',fmt='%.6f')
    print('t versus pts seconds, min / mean / max',*(float(op(known-expected)) for op in [np.min,np.mean,np.max]))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--meta',default='candidates.json')
    ap.add_argument('--out',default='pts_map.csv')
    a=ap.parse_args()
    meta=json.loads(Path(a.meta).read_text(encoding='utf8'))
    if meta['parameters']['start']!=0:raise ValueError('Only full-video inference is supported.')
    pts_map(a.video,meta['frames'],meta['parameters']['fps'],a.out)

"""Local pipeline for stationary, horizontal 1080p badminton videos."""
import sys,subprocess as sp,argparse,os,json,shutil,csv
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def call(name,*args):
    sp.run([sys.executable,'-B',str(ROOT/name),*map(str,args)],check=True)
def profile(src):
    v=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',src]))['streams']
    st=next(s for s in v if s['codec_type']=='video')
    if (st['width'],st['height'])!=(1920,1080) or float(st.get('start_time',0))!=0 or any(int(s.get('rotation',0))%360 for s in st.get('side_data_list',[])):
        raise ValueError('Expected upright 1920x1080 video beginning at zero')
    if not any(s['codec_type']=='audio' for s in v):raise ValueError('Audio track required')
    if st.get('color_transfer','unknown') not in ('arib-std-b67','bt709','unknown'):raise ValueError('Use an SDR BT.709 or HLG source')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['scan','build','publish','verify'])
    ap.add_argument('source',type=Path)
    ap.add_argument('session',type=Path,help='Editable annotations folder')
    ap.add_argument('job',type=Path,help='Job folder for temporary assets')
    ap.add_argument('out',type=Path)
    ap.add_argument('--software',action='store_true',help='CPU decoding, tracking and encoding')
    ap.add_argument('--no-mobile',action='store_true',help='Skip the portrait export')
    ap.add_argument('--wide',action='store_true',help='Use full-frame and a centered crop for another camera angle')
    ap.add_argument('--rotation',action='store_true')
    ap.add_argument('--part',type=Path,action='append',default=[])
    a=ap.parse_args()
    src,job,session,out=(p.resolve() for p in (a.source,a.job,a.session,a.out))
    if a.rotation or a.part or (job/'recordings.json').exists():
        if a.no_mobile:
            ap.error('Rotation matches use the Channels scoreboard. Remove --no-mobile.')
        from rotation.pipeline import run
        return run(a,src,session,job,out,profile,call)
    profile(src)
    session.mkdir(exist_ok=True,parents=True);job.mkdir(parents=True,exist_ok=True)
    if a.action=='scan':
        call('bridge.py',src,'-',job/'scan','--scan')
        if not (session/'rallies.csv').exists():
            (session/'rallies.csv').write_text('id,start,end,server,winner,boundary_uncertain\n',encoding='utf8')
        return
    if a.action=='build':
        table=session/'rallies.csv'
        if not table.is_file() or not list(csv.DictReader(table.open(encoding='utf-8-sig'))):
            ap.error('Review the scan sheets first. Supply one row per rally.')
        if any((out/f).exists() for f in ('clean.mp4','trail.mp4')):ap.error('Use an empty media location.')
        call('bridge.py',src,table,job/'plan','--crop','1920:1080:0:0' if a.wide else '1696:864:144:0')
        tr=job/'track';tr.mkdir()
        for name,crop in zip(('candidates','secondary'),([(288,0,1536,864),(0,0,1920,1080)] if a.wide else [(352,0,1344,756),(192,0,1664,936)])):
            call('track/infer.py',src,'--crop',*crop,'--out',tr/(name+'.csv'),*(['--device','cpu','--software'] if a.software else []))
        call('track/pts.py',src,'--meta',tr/'candidates.json','--out',tr/'pts_map.csv')
        call('render.py',src,job/'plan',tr,job/'video',out,*(['--software'] if a.software else []))
    if a.action in ('build','verify'):
        call('verify.py',src,job/'video',out,job/'checks')
    if a.action=='verify' and not a.no_mobile and ((job/'mobile/plan.json').exists() or (out/'trail-mobile.mp4').exists() or (out/'trail-channels.mp4').exists()):
        from portrait import recheck
        recheck(job/'mobile',out)
    if a.action in ('publish','build'):
        from report import make
        data = make(src,session,job/'video',out)
        if not a.no_mobile and (a.action=='publish' or (session/'review.csv').is_file()):
            from portrait import publish
            publish(data,job/'mobile',out,a.software)
            page=out/'review.html'
            html=page.read_text(encoding='utf8')
            links='<a href="channels-review.html">视频号复盘 ↗</a>　<a href="trail-channels.mp4">视频号视频 ↗</a>'
            page.write_text(html.replace('<!--MOBILE-->',links),encoding='utf8')
if __name__=='__main__':main()

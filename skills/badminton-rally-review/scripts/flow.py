"""Local pipeline for stationary, horizontal 1080p badminton videos."""
import sys,subprocess as sp,argparse,os,json,shutil,csv
from pathlib import Path
import delivery
from contextlib import contextmanager
from tempfile import TemporaryDirectory

def track(src, tr, wide, software):
    # Resume either completed crop for this exact recording. A missing metadata
    # file indicates an interrupted pass, which must never be trusted.
    tr.mkdir(exist_ok=True)
    crops = [(288,0,1536,864),(0,0,1920,1080)] if wide else [(352,0,1344,756),(192,0,1664,936)]
    for name,crop in zip(('candidates','secondary'),crops):
        dst=tr/(name+'.csv')
        meta=dst.with_suffix('.json')
        if meta.exists() and dst.exists():
            record=delivery.read(meta)
            opts=record['parameters']
            if (not record['success'] or Path(opts['video']).resolve()!=src or opts['crop']!=list(crop)
                or opts['start'] or opts['duration'] or opts['fps']!=30 or dst.stat().st_mtime_ns<src.stat().st_mtime_ns):
                raise ValueError('Tracking options or recording changed. Start a new run.')
            with dst.open('rb') as f:
                if sum(1 for _ in f)!=record['rows']+1:
                    raise ValueError('Incomplete tracking cache. Start a new run.')
            print('Using completed tracking pass', name, flush=True)
        else:
            call('track/infer.py',src,'--crop',*crop,'--out',dst,*(['--device','cpu','--software'] if software else []))
    call('track/pts.py',src,'--meta',tr/'candidates.json','--out',tr/'pts_map.csv')


def restore(src,job,out,software):
    # Rebuild pruned masters on demand without repeating network inference.
    with TemporaryDirectory(dir=job) as folder:
        tmp = Path(folder)
        call('render.py',src,job/'plan',job/'track',tmp,tmp,*(['--software'] if software else []))
        for item in ['timeline.json','positions.csv']:
            if delivery.digest(tmp/item)!=delivery.digest(job/'video'/item):
                raise ValueError('Different track or timing. Review in a new run.')
        for name in ['clean.mp4','trail.mp4']:
            if not (out/name).exists():
                (tmp/name).replace(out/name)
    call('verify.py',src,job/'video',out,job/'checks')


@contextmanager
def revision(out, previous):
    """Publish edits away from the last delivery. Commit only verified files."""
    if not previous:
        yield out
        return
    with TemporaryDirectory(dir=out.parent, prefix='revision-') as temp:
        stage = Path(temp)
        # Landscape masters and the motion package are read-only inputs.
        for name in previous['files']:
            if name in ('trail.mp4','clean.mp4') or name.startswith('个人动作复盘/'):
                file = stage/name
                file.parent.mkdir(exist_ok=True)
                try:
                    os.link(out/name,file)
                except OSError:
                    shutil.copy2(out/name,file)
        yield stage
        new = delivery.verify(stage)
        backup = stage/'previous'
        backup.mkdir()
        installed = []
        try:
            for name in [*previous['files'],'delivery.json']:
                if '/' not in name:
                    (out/name).replace(backup/name)
            for name in [*new['files'],'delivery.json']:
                if '/' not in name:
                    if (out/name).exists():
                        raise FileExistsError(out/name)
                    (stage/name).replace(out/name)
                    installed.append(name)
        except BaseException:
            for name in reversed(installed):
                (out/name).replace(stage/name)
            for path in backup.iterdir():
                path.replace(out/path.name)
            raise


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
    ap.add_argument('action',choices=['scan','build','publish','verify','compile'])
    ap.add_argument('source',type=Path)
    ap.add_argument('session',type=Path,help='Editable annotations folder')
    ap.add_argument('job',type=Path,help='Job folder for temporary assets')
    ap.add_argument('out',type=Path)
    ap.add_argument('--software',action='store_true',help='CPU decoding, tracking and encoding')
    ap.add_argument('--no-mobile',action='store_true',help='Skip the portrait export')
    ap.add_argument('--wide',action='store_true',help='Use full-frame and a centered crop for another camera angle')
    ap.add_argument('--rotation',action='store_true')
    ap.add_argument('--part',type=Path,action='append',default=[])
    ap.add_argument('--storage',choices=('standard','compact','full'))
    ap.add_argument('--plan-only',action='store_true')
    a=ap.parse_args()
    src,job,session,out=(p.resolve() for p in (a.source,a.job,a.session,a.out))
    # Only jobs created by match.py may have their own verified caches pruned.
    managed=(job/'source.txt').is_file() and session==job/'session' and job.name==out.name and job.parent.name=='badminton' and out.parent.name=='outputs' and job.parent.parent.parent==out.parent.parent
    if a.action == 'compile':
        from compilation.pipeline import run
        return run(src,job,out,a.software,a.plan_only)
    if (job/'compilation.json').is_file():
        if a.action!='verify' or not (out/'delivery.json').is_file():
            ap.error('Run compile again to create a new compilation')
        delivery.verify(out)
        return
    rotation = a.rotation or a.part or (job/'recordings.json').exists()
    if (out/'delivery.json').exists() and a.action=='verify':
        spec=delivery.verify(out)
        if not rotation:
            delivery.require(spec['annotations']==delivery.annotations(job), 'Annotations changed. Review before republishing.')
            if src.exists():
                delivery.require((job/'source.sha256').read_text().strip()==delivery.digest(src), 'Recording changed')
            return
    config=job/'storage.json'
    mode=a.storage or (delivery.read(config)['mode'] if config.exists() else 'standard')
    if managed and (a.storage or not config.exists()):
        delivery.write(config,dict(mode=mode))
    if rotation:
        if a.no_mobile:
            ap.error('Rotation matches use the Channels scoreboard. Remove --no-mobile.')
        from rotation.pipeline import run
        run(a,src,session,job,out,profile,call)
        if managed and a.action in ('build','publish'):
            delivery.seal(job,out,mode,rotation=True)
        return
    profile(src)
    session.mkdir(exist_ok=True,parents=True);job.mkdir(parents=True,exist_ok=True)
    identity=job/'source.sha256'
    if a.action!='verify':
        checksum=delivery.digest(src)
        if identity.exists() and identity.read_text(encoding='ascii').strip()!=checksum:
            raise ValueError('The recording was replaced after scanning. Start a new run.')
        if not identity.exists():
            identity.write_text(checksum,encoding='ascii')
    if a.action=='scan':
        call('bridge.py',src,'-',job/'scan','--scan')
        if not (session/'rallies.csv').exists():
            (session/'rallies.csv').write_text('id,start,end,server,winner,boundary_uncertain\n',encoding='utf8')
        return
    if a.action=='build':
        table=session/'rallies.csv'
        if not table.is_file() or not list(csv.DictReader(table.open(encoding='utf-8-sig'))):
            ap.error('Review the scan sheets first. Supply one row per rally.')
        if any((out/f).exists() for f in ('clean.mp4','trail.mp4','delivery.json')):ap.error('Use an empty media location.')
        crop='1920:1080:0:0' if a.wide else '1696:864:144:0'
        stage=job/'plan/stage-run.json'
        if stage.exists():
            proof=delivery.read(stage)
            from bridge import import_rows
            if (proof['status']!='pass' or proof['csv_sha256']!=delivery.digest(table)
                or not proof['command'].endswith('--crop '+crop)
                or delivery.read(job/'plan/events.json')!=import_rows(table)):
                raise ValueError('Reviewed plan changed. Start a new run.')
        else:
            call('bridge.py',src,table,job/'plan','--crop',crop)
        tr=job/'track'
        track(src,tr,a.wide,a.software)
        call('render.py',src,job/'plan',tr,job/'video',out,*(['--software'] if a.software else []))
        from quality import audit
        audit(job/'video',session)
    if a.action in ('build','verify'):
        call('verify.py',src,job/'video',out,job/'checks')
    if a.action=='verify' and not a.no_mobile and ((job/'mobile/plan.json').exists() or (out/'trail-mobile.mp4').exists() or (out/'trail-channels.mp4').exists()):
        from portrait import recheck
        recheck(job/'mobile',out)
    if a.action=='build':
        from report import make
        make(src,session,job/'video',out)
    if a.action=='publish':
        from quality import audit
        from report import make
        from bridge import import_rows
        proof=delivery.read(job/'plan/stage-run.json')
        table=session/'rallies.csv'
        if (proof['status']!='pass' or proof['csv_sha256']!=delivery.digest(table)
            or delivery.read(job/'plan/events.json')!=import_rows(table)):
            raise ValueError('Rally table or scoring changed. Rebuild before publishing.')
        audit(job/'video',session)
        previous=delivery.verify(out) if (out/'delivery.json').is_file() else None
        if previous and (previous['mobile']==a.no_mobile or not managed):
            raise ValueError('Use a new match run to change the export type.')
        with revision(out,previous) as target:
            if not (target/'trail.mp4').exists() or not (target/'clean.mp4').exists():
                restore(src,job,target,a.software)
            h=delivery.read(job/'checks/verification.json')
            delivery.require(h['status']=='PASS' and all(delivery.digest(target/f)==v['sha256']
                             for f,v in h['files'].items()), 'Check both horizontal videos first')
            data=make(src,session,job/'video',target)
            if not a.no_mobile:
                from portrait import publish
                publish(data,job/'mobile',target,a.software)
                page=target/'review.html'
                html=page.read_text(encoding='utf8')
                links='<a href="channels-review.html">视频号复盘 ↗</a>　<a href="trail-channels.mp4">视频号视频 ↗</a>'
                page.write_text(html.replace('<!--MOBILE-->',links),encoding='utf8')
            if managed:
                delivery.seal(job,target,mode,mobile=not a.no_mobile,previous=previous)

if __name__=='__main__':main()

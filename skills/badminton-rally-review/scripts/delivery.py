"""Seal verified local outputs and check them independently of the recording."""
import argparse
import hashlib
import json
from pathlib import Path
import platform


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write(path, data):
    staged = path.with_suffix('.new')
    with staged.open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
    staged.replace(path)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def inside(folder, path):
    # Reject symlinks, junctions and traversal before touching generated files.
    folder = folder.resolve(strict=True)
    return path.is_absolute() and path.is_relative_to(folder) and path.resolve() == path and '..' not in path.parts


def verify(folder):
    folder = folder.resolve(strict=True)
    spec = read(folder/'delivery.json')
    require(spec['version']=='2.0' and spec['files'], 'No completed 2.0 delivery')
    if spec['storage']=='compilation':
        required = {'matches.mp4', 'review.html', 'cover.jpg'}
        if spec.get('score_ledger'):
            required.add('scores.csv')
        require(set(spec['files']) == required, 'Incomplete compilation')
    else:
        required_media(spec)
    for rel, expected in spec['files'].items():
        path = folder/rel
        require(inside(folder,path) and path.is_file() and digest(path)==expected, f'Missing or changed: {rel}')
    print(f"Checked {len(spec['files'])} retained files ({spec['storage']}). No raw video required.")
    return spec


def required_media(spec):
    movies = {'clean.mp4','trail.mp4'} if not spec['rotation'] else set()
    if spec.get('mobile',True):
        movies.update(['cover.jpg','trail-channels.mp4','channels-review.html'])
        if spec['storage']!='full':
            movies.discard('trail.mp4')
        if spec['storage']=='compact':
            movies.discard('clean.mp4')
    require(movies.union({'scorecard.csv' if spec['rotation'] else 'review.html'}) <= spec['files'].keys(),
            'Incomplete media manifest')


def clean_cache(job):
    # Remove only reproducible artifacts of this job. Never walk the source tree.
    patterns = ['scan/frames/c*.jpg','scan/s*.jpg','plan/evidence/R*.jpg',
                'video/edit.wav','video/trail.ass','mobile/assets/[0-9]*.png',
                'mobile/bar.nut','mobile/replay-*.wav','mobile/shade.png','mobile/feather.png',
                'mobile/cover-card.png','mobile/closing.png','mobile/slides.ffconcat',
                'motion/index-*.jpg','motion/audit-*.jpg']
    if (job/'recordings.json').is_file():
        patterns += ['scan/[0-9]*/frames/c*.jpg','scan/[0-9]*/s*.jpg','part-[0-9]*/trail.ass']
    source = Path((job/'source.txt').read_text(encoding='utf8').strip()).resolve()
    files = [p for pattern in patterns for p in job.glob(pattern) if p.is_file()]
    require(all(inside(job,p) and p.resolve()!=source for p in files), 'Unexpected cache path')
    size = 0
    for p in files:
        size += p.stat().st_size
        p.unlink()
    return size


def annotations(job):
    return {name:digest(job/'session'/name) for name in
            ('rallies.csv','review.csv','shots.csv','summary.json','court.json')
            if (job/'session'/name).is_file()}


def identity(job):
    summary = read(job/'session/summary.json')
    return {k:summary.get(k) for k in ('player','neutral','player_side','side_changes')}


def seal(job, out, mode, *, rotation=False, mobile=True, previous=None):
    """Only drop generated intermediates with matching verification records."""
    from report import set_media
    h = read(job/'checks/verification.json')
    omit = set()
    required = {'cover.jpg','trail-channels.mp4','channels-review.html'} if mobile else set()
    if rotation:
        require(h['ok'], 'Check the rotation report')
        required.add('scorecard.csv')
        hashes = h['sha256']
    else:
        require(h['status']=='PASS', 'Horizontal verification failed')
        hashes = {name: item['sha256'] for name,item in h['files'].items()}
        required.update(['clean.mp4','trail.mp4','review.html'])
        if mobile:
            phone = job/'mobile'
            p = read(phone/'verification.json')
            require(p['status']=='PASS' and p['main']==h['expected_frames'] and not read(phone/'shortened.json'),
                    'Review the phone verification or shortened captions before finalizing')
            hashes['trail-channels.mp4'] = p['sha256']
            if mode!='full':
                omit.add('trail.mp4')
            if mode=='compact':
                omit.add('clean.mp4')
        else:
            mode = 'full'
        if (out/'shots.csv').is_file():
            required.add('shots.csv')
        motion = job/'motion/verification.json'
        if (out/'个人动作复盘').exists() or motion.exists():
            review = read(motion)
            require(review['passed'], 'Check the motion report')
            for name,value in review['outputs'].items():
                rel = '个人动作复盘/'+name
                hashes[rel] = value
                required.add(rel)
            require(review['source_sha256']==(job/'source.sha256').read_text().strip(), 'Motion source changed')
            for name,value in review['inputs'].items():
                if name=='summary.json' and previous and previous.get('player_context')==identity(job):
                    continue  # Caption-only edits do not change the player or court end.
                folder = 'session' if name in ('shots.csv','rallies.csv','summary.json') else 'motion'
                require(digest(job/folder/name)==value, 'Motion input changed. Recheck '+name)
    for name in required:
        file = out/name
        require(inside(out,file) and file.is_file() and file.stat().st_size, f'Missing or redirected output {name}')
    actual = {f:digest(out/f) for f in required}
    for name,expected in hashes.items():
        require(actual.get(name)==expected, 'Unverified output '+name)
    if not rotation:
        set_media(out,mode)
        actual['review.html']=digest(out/'review.html')
    files = {f:actual[f] for f in sorted(required-omit)}
    spec = dict(version='2.0',storage=mode,rotation=rotation,mobile=mobile,files=files,
                rallies=h['rallies'],python=platform.python_version(),
                verify='python -B scripts/delivery.py DELIVERY_DIRECTORY',
                criteria='Retained files must match the local manifest after media verification.')
    if not rotation:
        spec['annotations']=annotations(job)
        if (out/'个人动作复盘').exists():
            spec['player_context']=identity(job)
    write(out/'delivery.json',spec)
    verify(out)
    source = Path((job/'source.txt').read_text(encoding='utf8').strip()).resolve()
    released = 0
    for name in omit:
        file = out/name
        require(inside(out,file) and file.resolve()!=source, 'Refusing to remove source or link')
        released += file.stat().st_size
        file.unlink()
    released += clean_cache(job)
    print(f'Final: {out} | {mode} | cleared {released/2**20:.1f} MiB of generated files')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    verify(parser.parse_args().output)

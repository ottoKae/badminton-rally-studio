"""Scan ordered recordings, score reviewed rallies, and publish a local team recap."""
import numpy as np
import hashlib
import json
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory

from . import score


def _probe(src, profile):
    profile(src)
    stream = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=duration,color_transfer:format_tags=creation_time', '-of', 'json', src]))
    video = stream['streams'][0]
    return dict(path=str(src), size=src.stat().st_size, mtime=src.stat().st_mtime_ns,
                duration=float(video['duration']), hlg=video.get('color_transfer') == 'arib-std-b67',
                recorded=stream['format'].get('tags', {}).get('creation_time', ''))


def _track(call, src, folder, software):
    folder.mkdir(exist_ok=True)
    call('track/infer.py', src, '--crop', 0, 0, 1920, 1080, '--step', 8,
         '--out', folder/'candidates.csv', *(['--device', 'cpu', '--software'] if software else []))
    call('track/pts.py', src, '--meta', folder/'candidates.json', '--out', folder/'pts_map.csv')


def _on_court(cut, points):
    # Reject weak flashes, floor markings and tracks from outside this crop.
    x, y, w, h = cut['crop']
    xy = (points[:, 1:3] - [x, y]) / [w, h]
    return (len(points) >= 6 and points[:, 3].mean() >= .57 and
            xy.min() >= 0 and xy[:, 0].max() < 1 and xy[:, 1].max() < .72 and
            np.ptp(xy[:, 0]) > .08 and np.diff(points[:, 0]).max() < .11)


def _schedule(plan):
    rows, pos = plan['rows'], plan['main']
    chapters = [(g['offset'], f"第 {g['k']} 轮") for g in plan['groups']]
    plan['replays'] = []
    for r in rows:
        if r['replay']:
            plan['replays'].append(dict(id=r['id'], offset=pos))
            chapters.append((pos, f"精彩慢放 · 第 {r['id']} 回合"))
            pos += 2 * (r['en'] - r['st'])
    plan.update(end=pos, chapters=chapters)


def _crop(plan, config):
    # Explicit cuts let one camera move to another court during a rotation.
    crops = config.get('crops', {})
    if not isinstance(crops, dict) or set(crops) - {str(r['id']) for r in plan['rows']}:
        raise ValueError('crops must map first rally numbers to [x,y,width,height]')
    current = [0, 0, 1920, 1080]
    for r in plan['rows']:
        current = crops.get(str(r['id']), current)
        if not isinstance(current, list) or len(current) != 4 or any(type(c) is not int or c % 2 for c in current):
            raise ValueError('Crop values must be four even integers')
        x, y, w, h = current
        if min(x, y) < 0 or min(w, h) <= 0 or x+w > 1920 or y+h > 1080 or 9*w != 16*h:
            raise ValueError('Use a 16:9 crop inside the recording')
        r['crop'] = current


def run(a, src, session, job, out, profile, call):
    manifest = job/'recordings.json'
    if a.action == 'scan':
        paths = [src] + [p.resolve(strict=True) for p in a.part]
        if len(set(paths)) != len(paths):
            raise ValueError('Duplicate recording')
        records = [_probe(p, profile) for p in paths]
        times = [r['recorded'] for r in records if r['recorded']]
        if times != sorted(times):
            print('Check recorded dates and lineup continuity before scoring. Keeping supplied order.')
        manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf8')
        score.init(session)
        for i, rec in enumerate(records, 1):
            print(i, rec['path'], rec['recorded'], flush=True)
            call('bridge.py', rec['path'], '-', job/'scan'/str(i), '--scan')
        return
    if not manifest.is_file():
        raise ValueError('Start with scan --rotation for this match')
    records = json.loads(manifest.read_text(encoding='utf8'))
    if src != Path(records[0]['path']) or any(_probe(Path(r['path']), profile) != r for r in records):
        raise ValueError('Source changed since scan. Review the recording order in a new run.')
    plan = score.build(session, [r['duration'] for r in records])
    config = json.loads((session/'rotation.json').read_text(encoding='utf-8-sig'))
    _crop(plan, config)
    _schedule(plan)
    for warning in plan['warnings']:
        print('Review:', warning, flush=True)
    # Existing archives may predate finish records. Rechecking them never publishes.
    if a.action != 'verify' or 'finish' in config:
        score.review_finish(plan, config.get('finish'))
    key = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    a_score, b_score = plan['rows'][-1]['after']
    print(f"Rotation: {len(plan['rows'])} rallies, {len(plan['groups'])} lineups, "
          f"reviewed score B:A {b_score}:{a_score}", flush=True)
    if a.action == 'verify':
        from .check import verify
        saved = json.loads((job/'rotation-plan.json').read_text(encoding='utf8'))
        if saved['key'] != key:
            raise ValueError('Annotations changed. Publish again before verifying.')
        return verify(saved, out, job)
    if a.action == 'build' and out.exists() and any(out.iterdir()):
        raise ValueError('Output exists. Use publish to revise this run.')
    import render
    for i, rec in enumerate(records, 1):
        folder = job/f'part-{i}'
        rows = [r for r in plan['rows'] if r['source'] == i]
        if not rows:
            continue
        if not (folder/'pts_map.csv').is_file():
            if a.action != 'build':
                raise ValueError('Run build to track the recordings first')
            _track(call, rec['path'], folder, a.software)
        cuts = [dict(number=r['id'], begin=r['st'], end=r['en'], crop=r['crop'], serve=r['start'],
                     landing=r['end'], offset=r['offset']-rows[0]['offset']) for r in rows]
        render.trails(folder, cuts, [folder/'candidates.csv'], folder/'pts_map.csv', accept=_on_court)
        rec['base'] = rows[0]['offset']
        for r, cut in zip(rows, cuts):
            r['tracked'] = cut['tracked_frames']
    from .movie import publish
    from .check import verify
    plan['key'] = key
    with TemporaryDirectory(dir=job, prefix='publish-') as tmp:
        stage = Path(tmp)
        publish(plan, records, job, stage, a.software)
        score.write_csv(plan, stage/'scorecard.csv')
        verify(plan, stage, job)
        out.mkdir(exist_ok=True, parents=True)
        for name in ('trail-channels.mp4', 'cover.jpg', 'scorecard.csv', 'channels-review.html'):
            (stage/name).replace(out/name)
    (job/'rotation-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding='utf8')

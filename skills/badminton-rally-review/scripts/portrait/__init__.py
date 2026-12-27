"""Publish a verified phone edit using only the current match's evidence."""
import json
from pathlib import Path
from . import check, cover, encode, layout
from .plan import make_plan

def publish(data, directory, out, software=False):
    render_channels(make_plan(data), directory, out, software)


def render_channels(plan, directory, out, software=False, *, source=None):
    """Use the Channels cut for both new matches and re-edits of archived plans."""
    render_edit(dict(plan, layout='phone-channels'), directory, out, software,
                filename='trail-channels.mp4', source=source, page='channels-review.html')


def player(plan, target, page):
    data = dict(video=target.name,trackY=layout.track_y(plan),sections=plan['sections'],stars=plan['stars'],total=plan['total'])
    if layout.is_phone(plan):
        from .phone import grid
        data.update(grid=grid(plan),rallies=[c['frame'] for c in plan['chapters'] if c['frame']<plan['main']])
    template=Path(__file__).with_name('player.html').read_text(encoding='utf8')
    page.write_text(template.replace('DATA_JSON',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),encoding='utf8')

def render_edit(plan, directory, out, software=False, filename='trail-mobile.mp4', *, source=None, page='mobile-review.html'):
    directory.mkdir(exist_ok=True, parents=True)
    source = source or out/'trail.mp4'
    target = out/filename
    candidate = directory/'candidate.mp4'
    print(f"Portrait: {plan['count']} rallies, slow motion {plan['highlights']}, {plan['total']/60:.2f}s", flush=True)
    (directory/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    poster = None
    if plan.get('layout') in ('channels','phone','phone-channels'):
        poster = cover.render(source, plan, directory)
    layout.render(plan,directory)
    encode.encode(source,candidate,plan,directory,software)
    record=check.verify(source,candidate,plan,directory)
    # Replace only after full decode and comparison against this run's timeline.
    player(plan,target,directory/'player.html')
    if poster:
        poster.replace(out/'cover.jpg')
        record['cover_frame'] = cover.pick_frame(plan)
    candidate.replace(target)
    (directory/'player.html').replace(out/page)
    record['movie']=str(target)
    (directory/'verification.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
    print('Verified',target,flush=True)

def recheck(directory, out):
    plan = json.loads((directory/'plan.json').read_text(encoding='utf8'))
    mode = plan.get('layout')
    if mode in ('channels', 'phone', 'phone-channels'):
        cover.validate(out/'cover.jpg')
    if mode == 'phone-channels':
        movie = out/'trail-channels.mp4'
        if movie.name not in (out/'channels-review.html').read_text(encoding='utf8'):
            raise ValueError('The Channels player does not refer to its movie')
    else:
        # Historical jobs named their first portrait export trail-mobile.mp4.
        movie = out/'trail-mobile.mp4'
    check.verify(out/'trail.mp4', movie, plan, directory)
    print('Verified', movie)
    if mode == 'phone':
        sub = directory/'channels'
        other = json.loads((sub/'plan.json').read_text(encoding='utf8'))
        if other != dict(plan,layout='phone-channels'):
            raise ValueError('The two archived mobile versions must use the same edit')
        check.verify(out/'trail.mp4',out/'trail-channels.mp4',other,sub)
        print('Verified',out/'trail-channels.mp4')

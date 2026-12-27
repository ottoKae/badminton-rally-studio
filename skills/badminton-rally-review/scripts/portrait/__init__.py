"""Publish a verified phone edit using only the current match's evidence."""
import json
from pathlib import Path
from . import check, cover, encode, layout
from .plan import make_plan

def publish(data, directory, out, software=False):
    render_edit(make_plan(data),directory,out,software)

def player(plan, target, page):
    data = dict(video=target.name,trackY=layout.track_y(plan),sections=plan['sections'],stars=plan['stars'],total=plan['total'])
    template=Path(__file__).with_name('player.html').read_text(encoding='utf8')
    page.write_text(template.replace('DATA_JSON',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),encoding='utf8')

def render_edit(plan, directory, out, software=False, filename='trail-mobile.mp4', *, source=None):
    directory.mkdir(exist_ok=True, parents=True)
    source = source or out/'trail.mp4'
    target = out/filename
    candidate = directory/'candidate.mp4'
    print(f"Portrait: {plan['count']} rallies, slow motion {plan['highlights']}, {plan['total']/60:.2f}s", flush=True)
    (directory/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    poster = None
    if plan.get('layout') == 'channels':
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
    (directory/'player.html').replace(out/'mobile-review.html')
    record['movie']=str(target)
    (directory/'verification.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
    print('Verified',target,flush=True)

def recheck(directory,out):
    plan=json.loads((directory/'plan.json').read_text(encoding='utf8'))
    if plan.get('layout') == 'channels':
        cover.validate(out/'cover.jpg')
    check.verify(out/'trail.mp4',out/'trail-mobile.mp4',plan,directory)
    print('Verified',out/'trail-mobile.mp4')

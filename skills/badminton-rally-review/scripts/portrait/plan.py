"""Plan the portrait cut in integer 60 Hz frames. Annotation times are source seconds."""
from collections import Counter, defaultdict
import re


def short(text):
    # Raw source time references are confusing after the waits have been removed.
    return re.sub(r'约?\s*\d+(?:\.\d+)?(?:、\d+(?:\.\d+)?)*\s*秒[，, ]?', '', text or '').strip()


def length(r):
    return r['end'] - r['begin']


def relative(r, seconds):
    if not r['clip_in'] - .01 <= float(seconds) <= r['clip_out'] + .01:
        raise ValueError(f"Time {seconds} is outside rally {r['number']} (use source seconds)")
    return min(length(r), max(0, round(60*float(seconds)) - r['begin']))


def sections(panels):
    labels = dict(main='球路', priority='分析', focus='分析', study='慢放', summary='总结')
    spans = []
    for p in panels:
        title = labels[p['typ']]
        if not spans or spans[-1]['title'] != title:
            spans.append(dict(title=title, frame=p['start']))
        spans[-1]['end'] = p['end']
    return spans


def closing_frames(plan):
    # Derive the freeze, lift and hold from the actual final chapter length.
    length = plan['total'] - plan['sections'][-1]['frame']
    freeze = plan['total'] - min(300,length//2-1)
    start = freeze + min(9,length//30)
    end = start + min(54,max(1,length//7))
    return freeze,start,end


def make_plan(data):
    rows, info = data['rows'], data['info']
    n = len(rows)
    edit = info.get('mobile', {})
    label = info.get('player', '').strip()
    neutral = info.get('neutral', not label) or not label
    if not neutral and not label.startswith('本人视角'):
        label = '本人视角：' + label
    if neutral:
        label = label or '按队伍复盘 · A 队开局近场，B 队开局远场'
    by_id = {r['number']: r for r in rows}
    if list(by_id) != list(range(1,n+1)) or not n:
        raise ValueError('Rallies must be numbered from 1')
    def row(i):
        if int(i) not in by_id:
            raise ValueError(f'Unknown rally {i}')
        return by_id[int(i)]

    zones = Counter()
    for r in rows:
        for s in r['shots']:
            z = s['zone'].strip()
            if z.startswith(('左','右','中')):
                zones['中' if z.startswith('中场') and '路' in z else z[0]] += 1
    off = info.get('score_mode')=='off'
    score = Counter() if off else Counter(r['winner'] for r in rows)
    target = data.get('tactics',{}).get('target')
    if target:
        zones = {name:sum(target[k::3]) for k,name in enumerate('左中右')}
    panels, chapters, clips, bars = [], [], [], []
    cursor = 0

    def chapter(title):
        chapters.append(dict(frame=cursor,title=title))

    def panel(f, kind, i, **content):
        panels.append(dict(start=f,typ=kind,number=i,pic=f'assets/{len(panels):05d}.png',**content))

    def append(r, start, end, slow=False):
        nonlocal cursor
        if not 0 <= start < end <= length(r):
            raise ValueError(f"Invalid replay range for rally {r['number']}")
        rate = 2 if slow else 1
        frames = (end-start)*rate
        clips.append(dict(number=r['number'],first=r['offset']+start,length=end-start,
                          speed=rate,output=cursor))
        bars.append([cursor,frames])
        cursor += frames

    for key in edit.get('cues', {}):
        row(key)
    for r in rows:
        i = r['number']
        if cursor != r['offset'] or length(r) <= 0:
            raise ValueError(f'Noncontiguous timeline at rally {i}')
        chapter(f'第 {i:02d} 回合')
        cues = edit.get('cues', {}).get(str(i), [])
        def caption(offset, text):
            panel(cursor+offset, 'main', i, sentence=text, server=r['server'], seconds=length(r)/60)
        if cues:
            for k,(t,text) in enumerate(cues):
                offset = relative(r,t)
                caption(offset if k else 0, text)
        else:
            sentence = short(r['summary']) or short(r.get('note'))
            hits = r['shots']
            if not sentence and hits:
                sentence = '。'.join(h['kind']+'，对手在'+h['zone']+'接球' for h in hits[:2])+'。'
            if not sentence:
                sentence = '本分末拍落区' + ('未定。' if r['ground']=='未定' else '在'+r['ground']+'。')
            caption(0,sentence)
            if length(r) >= 420:
                prev = 0
                for shot in hits:
                    at = relative(r,shot['t'])
                    if at-prev >= 180 and length(r)-at >= 120:
                        caption(at, shot['kind']+' · 对手在'+shot['zone']+'接球。\n'+short(shot['note']))
                        prev = at
        bars.append([cursor,length(r)])
        cursor += length(r)
    main = cursor
    clips.append(dict(number=0,first=0,length=main,speed=1,output=0))
    groups = defaultdict(list)
    for r in rows:
        issue = r['loss'].strip()
        if r['winner']=='A' and issue and not re.search('未定|不明|遮挡|待核|不清|无法|不确定',issue):
            groups[issue].append(r['number'])
    issues = [] if off else edit.get('priorities')
    if issues is None:
        ranked = sorted(groups, key=lambda text:-len(groups[text]))
        issues = [dict(level='高' if len(groups[t])>1 else '中', title=t, ids=groups[t]) for t in ranked[:4]]
    if issues:
        if len(issues)>4:
            raise ValueError('Pick up to four evidence-backed priorities')
        chapter('分析 · 失分复盘')
        for k,issue in enumerate(issues):
            ids = issue['ids']
            if not ids or any(row(i)['winner']!='A' for i in ids):
                raise ValueError(f'Priority requires a confirmed or inferred loss: {ids}')
            r = row(ids[0])
            panel(cursor,'priority',r['number'],active=k)
            # Show the decisive play. A serve issue needs the start of the rally.
            size = min(270,length(r))
            start = 0 if '发球' in issue['title'] or '发高' in issue['title'] or '接发' in issue['title'] else length(r)-size
            append(r,start,start+size)

    focus = edit.get('focus')
    cards = [c for c in info.get('cards',[]) if c.get('ids') and c.get('text')]
    if focus is None and cards and (n>=3 or not issues):
        c = cards[0]
        focus = dict(title=c['title'],text=c['text'],ids=c['ids'][:3],tip=info.get('lead',''))
    if focus and focus.get('ids'):
        ids = list(dict.fromkeys(int(i) for i in focus['ids']))[:3]
        chapter('分析 · 改进建议')
        for i in ids:
            r = row(i)
            panel(cursor,'focus',i,ids=ids)
            size = min(length(r), max(180,540//len(ids)))
            start = max(0,length(r)-size) if focus.get('tail') else 0
            append(r,start,start+size)

    # Greedily diversify the first four suggestions. Explicit editorial choices win.
    def themes(r):
        tags = {s.get('family',s['kind']) for s in r['shots']}
        if r.get('formation'):
            tags.add(r['formation'])
        if len(r['shots'])>=3 or length(r)>=720:
            tags.add('多拍')
        return tags

    def merit(r):
        hits = r['shots']
        coverage = min(1,r.get('tracked_frames',0)/max(1,r.get('active_frames',0)))
        quality = min(4,len(hits)) + len({s['kind'] for s in hits}) + min(length(r)/240,3)
        return quality + coverage*2 + (1 if r.get('formation') else 0)

    remaining = sorted(rows,key=merit,reverse=True)
    ranked, seen = [], set()
    while remaining and len(ranked)<4:
        def priority(r):
            novelty = len(themes(r)-seen)
            distance = min((abs(x['number']-r['number']) for x in ranked),default=0)
            return merit(r) + 2*min(2,novelty) + min(1,4*distance/n)
        best = max(remaining,key=priority)
        ranked.append(best)
        seen.update(themes(best))
        remaining.remove(best)
    ranked.extend(remaining)
    picks = edit.get('highlights') or [dict(id=r['number']) for r in ranked[:2 if n>4 else 1]]
    if len(picks)>2 or len({int(v['id']) for v in picks})!=len(picks):
        raise ValueError('Select one or two distinct highlights')
    chosen = {}
    for mark in edit.get('stars', []):
        i = row(mark['id'])['number']
        if i in chosen or len(chosen) == 4:
            raise ValueError('Select up to four distinct rally shortcuts')
        chosen[i] = mark.get('title','').strip()
    for i in [int(p['id']) for p in picks] + [r['number'] for r in ranked]:
        if len(chosen) >= min(n,4):
            break
        chosen.setdefault(i,'')
    stars = []
    for i in sorted(chosen):
        hits = row(i)['shots']
        title = chosen[i] or row(i).get('formation','')[:6] or (hits[0]['kind'][:6] if hits else '精彩回合')
        c = chapters[i-1]
        c['title'] = f'★ 第 {i:02d} 回合 · {title}'
        stars.append(dict(number=i,title=title,frame=c['frame'],end=c['frame']+length(row(i))))
    for pick in picks:
        i = int(pick['id'])
        r = row(i)
        stop = relative(r,pick['end']) if 'end' in pick else length(r)
        start = relative(r,pick['start']) if 'start' in pick else max(0,stop-720)
        chapter(f'慢放 · 第 {i} 回合')
        content = dict(title=pick.get('title') or '精彩回合慢放',
                       body=pick.get('text') or short(r['summary']),
                       note=pick.get('note') or short(r['reason']))
        steps = pick.get('steps') or [[s['t'],s['kind'],short(s['note']) or '对手接球区为'+s['zone']]
                                      for s in r['shots'] if start<=relative(r,s['t'])<stop]
        if not pick.get('steps') and len(steps)>4:
            steps = [steps[round(j*(len(steps)-1)/3)] for j in range(4)]
        if len(steps)>4:
            raise ValueError('Up to four beats per slow-motion replay')
        offsets = [relative(r,x[0])-start for x in steps]
        if any(t<0 or t>=stop-start for t in offsets) or offsets!=sorted(set(offsets)):
            raise ValueError(f'Check the order and times of highlight {i} steps')
        content['steps'] = [s[1:] for s in steps]
        if not steps:
            content['steps'] = [['回合时长',f'{length(r)/60:.1f} 秒（原速）'],['末拍落区',r['ground']]]
        for j,t in enumerate(offsets or [0]):
            panel(cursor+(2*t if j else 0),'study',i,active=j,**content)
        append(r,start,stop,True)
    chapter('总结 · 动作与接球区' if off else '总结 · 得失分与接球区')
    # Keep the summary legible using actual match footage, even on short recordings.
    r = min(rows,key=lambda x:abs(length(x)-600))
    panel(cursor,'summary',r['number'])
    append(r,0,min(length(r),610),length(r)<270)
    for seq,key in ((panels,'start'),(chapters,'frame')):
        for a,b in zip(seq,seq[1:]+[{key:cursor}]):
            a['end'] = b[key]
            if a['end']<=a[key]:
                raise ValueError(f'Overlapping or unordered {key} at {a[key]}')
    contacts = {str(r['number']): sorted({round(float(s[k])+(r['offset']-r['begin'])/60,5)
                for s in r['shots'] for k in ('t','receiver_t')}) for r in rows}
    return dict(layout='phone-channels', singles='单打' in info.get('title',''), cover_frame=edit.get('cover_frame'),
                main=main,total=cursor,count=n,neutral=neutral,identity=label,
                stars=stars,sections=sections(panels),contacts=contacts,
                score=dict(score),zones=dict(zones),uncertain=[] if off else [r['number'] for r in rows if r['winner']=='?'],
                score_off=off,observations=[len(data.get('counts',{})),sum(len(r['shots']) for r in rows),len(picks)],
                study_notes=info.get('study_notes') or ['只统计已核实的击球样本。','回看星标回合，关注击球后的第一步。'],
                receiver_map=target,origin_map=data.get('tactics',{}).get('origin'),
                inferred=not off and any(r['basis']=='next_serve' for r in rows),
                issues=issues,focus=focus,highlights=[int(v['id']) for v in picks],
                panels=panels,chapters=chapters,clips=clips,bars=bars)

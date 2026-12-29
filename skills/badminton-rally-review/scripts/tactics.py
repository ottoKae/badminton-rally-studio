"""Tactical observations from reviewed contacts, in the camera's coordinate system."""
import re
from collections import Counter, defaultdict


def cell(zone):
    """Index on a 3 x 3 half court, front row first. Unknown never means centre."""
    z = (zone or '').strip()
    if not z or z[0] not in '左中右':
        return None
    if '前' in z:
        row = 0
    elif '后' in z:
        row = 2
    elif '中场' in z or z in ('左中', '中中', '右中'):
        row = 1
    else:
        return None
    side = z[0]
    if z.startswith('中场') and len(z)>2 and z[2] in '左右':
        side = z[2]
    return 3*row + '左中右'.index(side)


def family(kind):
    kind = kind.strip()
    if kind.startswith('接发'):
        return '接发'
    if kind.startswith(('发','短发','高发','偷后场')):
        return '发球'
    # In 接杀挡网 and 接对手下压 the attack belongs to the opponent.
    if re.search(r'(?:接|防|挡|救)(?:对方|对手)?(?:跳|扣|劈|突|正手|反手|点|重)?(?:杀|下压|劈吊)', kind):
        return '挡网与防守'
    if any(x in kind for x in ('上手','杀','下压','劈吊','进攻')):
        return '上手与下压'
    if any(x in kind for x in ('救','挡','挑','防守')):
        return '挡网与防守'
    return '其他击球'


def describe(shots):
    kinds = Counter(s['kind'] for s in shots)
    body = ['、'.join(f'{k} {n} 拍' for k,n in kinds.most_common())]
    known = [s['target_cell'] for s in shots if s['target_cell'] is not None]
    if known:
        depth = Counter(i//3 for i in known)
        body.append(f'对手接球区可辨 {len(known)} 拍，其中前场 {depth[0]}、中场 {depth[1]}、后场 {depth[2]}')
    reply = Counter(s['reply'] for s in shots if s['reply'] in ('上手','低手'))
    if reply:
        body.append(f'核实 {sum(reply.values())} 次回击，对手上手 {reply["上手"]} 次，低手 {reply["低手"]} 次')
    return '。'.join(body)+'。'


QUESTIONS = {
    '发球':'对手接发时，你和搭档都准备好接下一拍了吗？',
    '接发':'看接发后的第三拍。对手能否在高点回击？',
    '上手与下压':'对手挡回时，你的拍头是否已回到身前？',
    '挡网与防守':'回看球离拍后，你何时能重新向两侧启动？',
    '其他击球':'观察下一拍前的站位和球拍高度。',
}


def analyze(rows, info):
    groups, formations = defaultdict(list), defaultdict(list)
    target, origin = [0]*9, [0]*9
    side = info.get('player_side')
    switches = set(map(int,info.get('side_changes') or []))
    samples = {}
    if side in ('near','far') and not info.get('neutral') and info.get('player'):
        if not switches.issubset(range(2,len(rows)+1)):
            raise ValueError('Check the first rally after each change of ends')
        samples = {'near':0, 'far':0}
    for r in rows:
        if samples:
            if r['number'] in switches:
                side = 'near' if side=='far' else 'far'
            samples[side] += len(r['shots'])
            r['side'] = side
        for s in r['shots']:
            s['family'] = family(s['kind'])
            groups[s['family']].append(s)
            for column,field,total in [('zone','target_cell',target),('origin','origin_cell',origin)]:
                i = cell(s.get(column))
                s[field] = i
                if i is not None:
                    total[i] += 1
        if r.get('formation'):
            formations[r['formation']].append(r['number'])
    cards = []
    for name,shots in groups.items():
        first = {}
        for s in shots:
            first.setdefault(int(s['id']),s['edit'])
        cards.append(dict(title=name,unit='拍',count=len(shots),text=describe(shots),
                          tip=QUESTIONS[name],ids=list(first),starts=first))
    for label,ids in formations.items():
        example = next((rows[i-1]['summary'] for i in ids if rows[i-1].get('summary')), '')
        cards.append(dict(title=label,unit='回合',count=len(ids),ids=ids,
                          text=example,tip='回看轮转时两人如何分守中路和边线。'))
    return dict(cards=cards,origin=origin,target=target,side_samples=samples,
                selected_rallies=sum(bool(r['shots']) for r in rows))

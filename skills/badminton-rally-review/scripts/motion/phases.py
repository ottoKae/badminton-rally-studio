"""Camera-plane landmarks at five observation times. Never infer joint rotations."""
import math
from collections import Counter
from statistics import median


SIDES = {'near': '近场', 'far': '远场', None: '未标注'}
PHASES = ('准备', '架拍', '触拍', '收拍', '回位')
# Lengths are in source pixels. Only the compact phase table is public to the local viewer.
FIELDS = ('肩线°', '髋线°', '左肘°', '右肘°', '左腕高度px', '右腕高度px',
          '左膝°', '右膝°', '双踝距离px', '左鞋朝向°', '右鞋朝向°')


def assign_sides(matches, summary, rally_count):
    opening = summary.get('player_side')
    turns = summary.get('side_changes', [])
    if (opening not in SIDES or not isinstance(turns, list) or
            any(type(i) is not int or not 2 <= i <= rally_count for i in turns)
            or turns != sorted(set(turns)) or (turns and not opening)):
        raise ValueError('Check player_side and the first rally after each side change')
    for c in matches.values():
        side = opening
        if sum(i <= c['id'] for i in turns) % 2:
            side = 'near' if opening == 'far' else 'far'
        c['side'] = SIDES[side]


def counts(clips, key):
    groups = {}
    for c in clips:
        row = groups.setdefault(c[key], dict(selected=0, accepted=0, excluded=0, reasons=Counter()))
        row['selected'] += 1
        if c['status'] == '已复核':
            row['accepted'] += 1
        else:
            row['excluded'] += 1
            row['reasons'][c['status']] += 1
    return groups


def metrics(pose):
    p = {int(i): (x, y) for i, (x, y, confidence) in pose.items() if confidence >= .75}

    def line(i, j, shoe=False):
        if i not in p or j not in p or math.dist(p[i], p[j]) < (24 if shoe else 15):
            return None
        x, y = p[i]
        a, b = p[j]
        if not shoe and abs(a-x) < 10:
            return None
        angle = math.degrees(math.atan2(b-y, a-x))
        return angle if shoe else (angle + 90) % 180 - 90

    def joint(a, b, c):
        if {a, b, c} <= p.keys():
            u, v = math.dist(p[a], p[b]), math.dist(p[b], p[c])
            if min(u, v) >= 12:
                z = (u*u + v*v - math.dist(p[a], p[c])**2) / (2*u*v)
                return math.degrees(math.acos(max(-1, min(1, z))))

    def wrist(i):
        if i in p and i+4 in p:
            return p[i][1] - p[i+4][1]

    return (line(11,12), line(23,24), joint(11,13,15), joint(12,14,16),
            wrist(11), wrist(12), joint(23,25,27), joint(24,26,28),
            math.dist(p[27],p[28]) if 27 in p and 28 in p else None,
            line(29,31,True), line(30,32,True))


def phases(c):
    """Use the five instants from the video strip. Blank unreliable components independently."""
    frames = c['frames']
    pre = min(1., c['t'] - frames[0]['t'])
    post = min(1., frames[-1]['t'] - c['t'])
    result = []
    for name, dt in zip(PHASES, (-.8*pre, -.35*pre, 0., .35*post, .8*post)):
        target = c['t'] + dt
        near = sorted(frames, key=lambda x: abs(x['t']-target))
        values = [metrics(f['pose']) for f in near[:5] if abs(f['t']-target) <= .068]
        stable = {}
        for label, column in zip(FIELDS, zip(*values)):
            points = [x for x in column if x is not None]
            # Reject near-profile foreshortening and large inter-frame excursions.
            spread = max(10., (near[0]['box'][2]-near[0]['box'][0])*.14) if label.endswith('px') else 22.
            if column[0] is not None and len(points) >= 3 and max(points)-min(points) <= spread:
                stable[label] = round(median(points))
        result.append(dict(name=name, dt=round(dt,3), values=stable))
    return result


def summary(matches):
    clips = list(matches.values())
    return dict(by_side=counts(clips, 'side'), by_kind=counts(clips, 'kind'),
                continuity_flags={str(c['n']):c['identity_checks'] for c in clips if c.get('identity_checks')},
                phases={str(c['n']):c['phases'] for c in clips if c['status']=='已复核'})

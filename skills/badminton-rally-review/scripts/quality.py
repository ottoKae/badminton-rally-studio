"""Review cues on the source clock. Never add a rally or decide a point here."""
import csv
import json
import numpy as np


def gaps(rows, pieces, folder):
    """Flag sustained flight, not static high confidence peaks, between cuts."""
    windows = []
    for p in pieces:
        t, end = p[0, 0], p[-1, 0]
        if end-t < .1 or np.linalg.norm(np.ptp(p[:, 1:3], axis=0)) < 75:
            continue
        if any(t < r['end']/60 and end > r['begin']/60 for r in rows):
            continue
        if not windows or t-windows[-1][1] > .65 or any(
                windows[-1][1] <= r['serve'] <= t for r in rows):
            windows.append([t, end, 1, end-t])
        else:
            w = windows[-1]
            w[1] = max(w[1], end)
            w[2] += 1
            w[3] += end-t
    found = [{'start': round(float(t), 3), 'end': round(float(e), 3),
              'segments': n, 'flight_seconds': round(float(seconds), 3)}
             for t,e,n,seconds in windows if seconds >= .85 or (n >= 2 and seconds >= .44)]
    (folder/'gap-candidates.json').write_text(json.dumps(found,indent=2),encoding='utf8')


def audit(video, session):
    """Verify consistent shot assignment, coverage and manually reviewed edits."""
    def read(path):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    def table(name):
        path = session/name
        if not path.exists():
            return []
        with path.open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    timeline = read(video/'timeline.json')
    rr = table('rallies.csv')
    if not rr or len(rr) != len(timeline):
        raise ValueError('Rally table and rendered cuts differ')
    notes = table('review.csv')
    if notes and [int(r['id']) for r in notes] != list(range(1,len(rr)+1)):
        raise ValueError('One chronological review row per rally required')
    # A fast change of direction can be a real smash. Flag it for review only.
    jumps = {}
    prior = None
    with (video/'positions.csv').open(encoding='utf-8-sig',newline='') as f:
        for pos in csv.DictReader(f):
            i,t,x,y = int(pos['rally']),float(pos['source_seconds']),int(pos['x_px']),int(pos['y_px'])
            if prior and prior[0]==i:
                _,last,px,py = prior
                if 0<t-last<=.14 and abs(x-px)>260:
                    jumps.setdefault(i,[]).append([last,t,px,py,x,y])
            prior = i,t,x,y
    total = observed = between = 0
    alerts = []
    for i,(entry,r) in enumerate(zip(rr,timeline),1):
        expected_server = (entry['server'] or '').upper().strip()
        if expected_server=='?' or str(entry.get('server_uncertain','')).strip().lower() in ('true','yes','1','y'):
            expected_server = ''
        if (int(entry['id'].strip().upper().removeprefix('R')) != r['number'] or abs(float(entry['start'])-r['serve']) > .001
                or abs(float(entry['end'])-r['landing']) > .001
                or expected_server != (r.get('server') or '').replace('?', '')):
            raise ValueError(f'Cut or serving side changed in rally {i}. Rebuild from the reviewed table.')
        frames, peaks, marked = r['active_frames'],r['samples'],r['tracked_frames']
        if not 0 <= peaks <= marked <= frames or not frames:
            raise ValueError(f'Inconsistent active coverage R{i}')
        total += frames
        observed += peaks
        between += marked-peaks
        reasons = []
        if marked/frames < .45:
            reasons.append('球位覆盖低于 45%')
        if r['landing']-r['serve'] < 1.0:
            reasons.append('短回合，核对发球和死球')
        if any(str(entry.get(k,'')).lower() in ('true','yes','1','y') for k in
               ('gap_before','boundary_uncertain','server_uncertain')):
            reasons.append('人工标记，复查断档或切点')
        if i in jumps:
            reasons.append('球位横向跳变，复核原片 '+', '.join(f'{t[0]:.2f}' for t in jumps[i])+' 秒附近')
        if r.get('edge_times'):
            reasons.append('球路接近边界，复核原片 '+', '.join(str(t) for t in r['edge_times'])+' 秒附近')
        if reasons:
            alerts.append(dict(id=i, start=r['serve'], end=r['landing'],
                               coverage=round(marked/frames,4), reasons=reasons, jumps=jumps.get(i,[])))
    shots = table('shots.csv')
    last = -1
    for n,shot in enumerate(shots,1):
        i = int(shot['id'])
        t = float(shot['t'])
        if not 1<=i<=len(rr) or not t>last:
            raise ValueError(f'Check duplicate, unsorted or unassigned shot {n}')
        cut = timeline[i-1]
        if not cut['serve']-.1 <= t <= cut['landing']+.1:
            raise ValueError(f'Check source time of shot {n}')
        if shot.get('receiver_t') and not t < float(shot['receiver_t']) <= cut['clip_out']:
            raise ValueError(f'Check opposing response for shot {n}')
        last = t
    gaps_file = video/'gap-candidates.json'
    info = dict(rallies=len(rr), selected=len(shots), alerts=alerts,
                possible_gaps=read(gaps_file) if gaps_file.is_file() else [],
                denominator='60 Hz [serve, landing), no pre/post roll',
                active=total, peaks=observed, interpolated=between,
                coverage=round((observed+between)/total,5),
                scope='Review prompts only. Coverage includes short interpolations and is not detection accuracy.')
    (video/'quality.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    print('Review:',len(alerts),'flagged rallies,',len(info['possible_gaps']),'candidate gaps. See video/quality.json')
    return info

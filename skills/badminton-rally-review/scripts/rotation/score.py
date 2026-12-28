"""Turn reviewed source-local rally times and fixed team IDs into a 60 Hz rotation cut."""
import csv
import json
import math
from pathlib import Path

FIELDS = ('id,source,start,end,round,near,server,winner,gap_before,score_a,score_b,'
          'lineup_a,lineup_b,note,star,replay').split(',')
DEFAULTS = dict(target=100, step=10, opening=[0, 0])


def init(session: Path):
    session.mkdir(parents=True, exist_ok=True)
    table, config = session / 'rallies.csv', session / 'rotation.json'
    if not table.exists():
        with table.open('x', newline='', encoding='utf-8-sig') as f:
            csv.writer(f).writerow(FIELDS)
    if not config.exists():
        config.write_text(json.dumps(DEFAULTS, indent=2) + '\n', encoding='utf8')


def _row(raw, i, prev, durations):
    if None in raw or None in raw.values():
        raise ValueError('列数不符')
    r = {k: v.strip() for k, v in raw.items()}
    for k in ('id', 'source', 'round'):
        r[k] = int(r[k])
    if r['id'] != i or r['round'] not in ((prev['round'], prev['round'] + 1) if prev else (1,)):
        raise ValueError('回合和轮次必须从 1 连续递增，同轮使用同一轮次')
    src = r['source']
    if not 1 <= src <= len(durations) or (prev and src < prev['source']):
        raise ValueError('片号从 1 开始，必须按已核对的顺序排列')
    start, end = float(r['start']), float(r['end'])
    duration = durations[src - 1]
    if not 0 <= start < end <= duration:
        raise ValueError(f'请检查本段发球和死球时间，片长 {duration} 秒')
    # Share short pauses without duplicating frames or trimming the action.
    st = max(0, math.floor(start * 60) - 30)
    en = min(round(duration * 60), math.ceil(end * 60) + 30)
    if prev and src == prev['source']:
        if prev['end'] > start:
            raise ValueError('与上一回合重叠或倒序')
        if prev['en'] > st:
            prev['en'] = st = round((prev['end'] + start) * 30)
    r.update(start=start, end=end, st=st, en=en)
    r['near'] = r['near'].upper() or (prev['near'] if prev else 'A')
    r['server'] = r['server'].upper() or '?'
    r['winner'] = r['winner'].upper()
    if (r['near'] not in ('A', 'B') or r['server'] not in ('A', 'B', '?')
            or r['winner'] not in ('A', 'B', '?', 'LET', '')):
        raise ValueError('检查 near、server 和 winner 的队伍标记')
    for k in ('lineup_a', 'lineup_b'):
        r[k] = r[k] or (prev[k] if prev else '未标注')
    for k in ('gap_before', 'star', 'replay'):
        if r[k].lower() not in ('', '0', '1', 'true', 'false'):
            raise ValueError(f'{k} 只接受 0、1、true、false 或留空')
        r[k] = r[k].lower() in ('1', 'true')
    a, b = r.pop('score_a'), r.pop('score_b')
    if (a or b) and not (a.isdecimal() and b.isdecimal()):
        raise ValueError('现场报分必须同时填写双方非负整数')
    r['adjust'] = bool(a)
    if a:
        r['before'] = [int(a), int(b)]
    return r


def _award(r, following):
    if not r['winner']:
        if (following and not following['gap_before'] and not following['adjust']
                and all(r[k] == following[k] for k in ('source', 'round', 'near', 'lineup_a', 'lineup_b'))
                and following['server'] in ('A', 'B')):
            return following['server'], '下一发球方推断'
        return '?', '证据不足，未计分'
    return r['winner'], {'?': '待核，未计分', 'LET': '重发，未计分'}.get(r['winner'], '逐球标注')


def _review_rotations(groups, rows, step, target, warnings):
    # A verified call at a continuous handover also closes the outgoing round.
    # Keep the counted end and the rally awards intact for the local audit.
    previous_goal = 0
    for g in groups:
        g['counted'] = g['close']
        following = rows[g['last']] if g['last'] < len(rows) else None
        if following and following['adjust'] and not following['gap_before']:
            g['close'] = following['before']
        if step is None:
            continue
        # The leading cumulative score sets one shared milestone for both teams.
        # A short count at a filmed substitution must not repeat the same stage.
        next_score = (max(g['open']) // step + 1) * step
        goal = min(target, max(next_score, previous_goal + step))
        g['goal'] = previous_goal = goal
        for i in range(g['first'], g['last']):
            if max(rows[i-1]['after']) >= goal and not rows[i]['adjust']:
                if goal < target:
                    warnings.append(f"第 {g['k']} 轮第 {i} 回合后已到 {goal} 分，仍有同轮录像，请核对阵容和报分")
                break
        if following and max(g['close']) != goal:
            warnings.append(f"第 {g['k']} 轮换人时最高累计 {max(g['close'])} 分，预期 {goal} 分，请核对报分和缺录")


def build(session: Path, durations: list[float]) -> dict:
    config = json.loads((session / 'rotation.json').read_text(encoding='utf-8-sig'))
    if not isinstance(config, dict):
        raise ValueError('rotation.json 应为对象')
    plan = {k: config.get(k, v) for k, v in DEFAULTS.items()}
    for k in ('target', 'step'):
        if k == 'step' and plan[k] is None:
            continue
        if type(plan[k]) is not int or plan[k] <= 0:
            raise ValueError(f'{k} 应为正整数')
    score = plan['opening']
    if not isinstance(score, list) or len(score) != 2 or any(type(x) is not int or x < 0 for x in score):
        raise ValueError('opening 应为两队的非负整数分数')
    if not durations or any(not math.isfinite(d) or d <= 0 for d in durations):
        raise ValueError('原片时长无效')
    rows, groups = [], []
    with (session / 'rallies.csv').open(encoding='utf-8-sig', newline='') as f:
        table = csv.DictReader(f, strict=True)
        if table.fieldnames != FIELDS:
            raise ValueError('轮转赛表头应为 ' + ','.join(FIELDS))
        for i, raw in enumerate(table, 1):
            try:
                rows.append(_row(raw, i, rows[-1] if rows else None, durations))
            except ValueError as error:
                raise ValueError(f'rallies.csv 第 {table.line_num} 行：{error}') from error
    if not rows:
        raise ValueError('请先核对录像并填写 rallies.csv')
    quiet = config.get('quiet_rallies', [])
    if not isinstance(quiet, list) or any(type(i) is not int or not 1 <= i <= len(rows) for i in quiet):
        raise ValueError('quiet_rallies 应为需要进一步降低音量的回合编号列表')
    plan['quiet_rallies'] = sorted(set(quiet))
    offset = 0
    for i, r in enumerate(rows):
        if r['st'] >= r['en']:
            raise ValueError(f"第 {r['id']} 回合无可用画面，请复核切点")
        before = r.get('before', score)
        delta = [x - y for x, y in zip(before, score)]
        if r['round'] > len(groups):
            groups.append(dict(k=r['round'], first=r['id'], open=before, offset=offset, add=[0, 0]))
        g = groups[-1]
        winner, method = _award(r, rows[i+1] if i+1 < len(rows) else None)
        inc = [int(winner == side) for side in ('A', 'B')]
        score = [x + y for x, y in zip(before, inc)]
        partial = [x + y for x, y in zip(g['add'], inc)]
        r.update(idx=r['id'] - g['first'] + 1, offset=offset, winner=winner, method=method,
                 before=before, after=score, partial0=g['add'], partial1=partial, delta=delta)
        g.update(last=r['id'], close=score, add=partial)
        offset += r['en'] - r['st']
    # Flag inconsistencies for review. A score call cannot establish a substitution.
    warnings = []
    if '未标注' in (rows[0]['lineup_a'], rows[0]['lineup_b']):
        warnings.append('开场阵容未标全')
    target_warned = False
    for prev, r in zip(rows, rows[1:]):
        changed = any(prev[k] != r[k] for k in ('lineup_a', 'lineup_b'))
        if changed != (r['round'] != prev['round']):
            warnings.append(f"第 {r['id']} 回合的阵容变化与分轮记录不一致，请看换人画面")
        if not target_warned and max(prev['after']) >= plan['target'] and not r['adjust']:
            warnings.append(f"第 {r['id']} 回合前已达到目标分，请复核终场位置")
            target_warned = True
    _review_rotations(groups, rows, plan['step'], plan['target'], warnings)
    pending = (bool(warnings) or max(score) != plan['target'] or score[0] == score[1]
               or any(r['gap_before'] or r['winner'] == '?' for r in rows))
    return dict(plan, rows=rows, groups=groups, main=offset, warnings=warnings, pending=pending)


def review_finish(plan, finish):
    """Cross-check an independently reviewed ending before publishing any files."""
    last = plan['rows'][-1]
    a, b = last['before']
    first_near = plan['rows'][0]['near']
    left = '近场' if first_near == 'B' else '远场'
    right = '远场' if first_near == 'B' else '近场'

    def stop(reason):
        raise SystemExit(
            f"暂停出片。{reason}\n"
            f"第 {last['id']} 回合，原片 {last['source']}，{last['start']:.2f}–{last['end']:.2f} 秒。"
            f"球前左 B {b} ∶ 右 A {a}，逐球表末球为 {last['winner']}。\n"
            f"请先核对末拍和终场报分。证据不足或互相矛盾时，先问用户："
            f"末球归左 B 队（开场{left}）还是右 A 队（开场{right}）？"
            "终场 B 队、A 队各多少分？请分别标明队名。"
        )

    if not isinstance(finish, dict):
        stop('缺少独立的末球和终场核对记录。请核对 rotation.json 的 finish。')
    if type(finish.get('rally')) is not int or finish['rally'] != last['id']:
        stop('核对记录与当前最后一个回合不符。')
    source = finish.get('source')
    if source == 'unresolved':
        # Only on an explicit request for a pending version. Never claim a winner.
        if set(finish) != {'source', 'rally'}:
            stop('待核版不可同时声明终场比分或胜方。')
        plan['pending'] = True
        plan['finish'] = finish
        return
    if source not in ('user', 'recording'):
        stop('未注明末球与终场比分的核对依据。')
    winner = finish.get('winner')
    if winner not in ('A', 'B') or winner != last['winner']:
        stop('末球归属未定，或与逐球表不一致。请先复核原片和用户答复。')
    final = [finish.get('score_a'), finish.get('score_b')]
    if any(type(x) is not int or x < 0 for x in final):
        stop('终场分数必须分别注明 A 队与 B 队的非负整数分数。')
    expected = [a + int(winner == 'A'), b + int(winner == 'B')]
    if final != expected or last['after'] != final or plan['groups'][-1]['close'] != final:
        stop(f'末球归 {winner} 队时应为左 B {expected[1]} ∶ 右 A {expected[0]}，'
             f'与核对值左 B {final[1]} ∶ 右 A {final[0]} 不符。请勿倒推补分。')
    target = plan['target']
    if max(a, b) >= target or max(final) != target or any(
            max(r['after']) >= target for r in plan['rows'][:-1]):
        stop(f'末球未使胜方首次达到目标 {target} 分。请核对赛制、缺录和结束位置。')
    if source == 'recording' and plan['pending']:
        stop('仍有待核回合、缺录或分轮疑点。请先向用户确认末球与终场比分。')

    # An explicit result does not assign earlier disputed rallies or change their scores.
    plan['finish'] = dict(source=source, rally=last['id'], winner=winner,
                          score_a=final[0], score_b=final[1])
    plan['pending'] = False
    last['method'] = '用户确认末球及终场比分' if source == 'user' else '末球及终场报分已核对'


def _safe(text):
    # Preserve free text but prevent formulas when opened in a spreadsheet.
    return "'" + text if text.lstrip(' \t\r\n\ufeff').startswith(('=', '+', '-', '@', '＝', '＋', '－', '＠')) else text


def write_csv(plan, path: Path):
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow('回合,轮次,轮内编号,原片序号,原片发球秒,原片结束秒,成片秒,近场,发球方,本球得分,判分依据,'
                   '断档,球前报分校准,校准偏差A,校准偏差B,球前A,球前B,A累计,B累计,本轮A,本轮B,'
                   'A队阵容,B队阵容,精彩,慢放,画面'.split(','))
        for r in plan['rows']:
            result = {'?': '待核', 'LET': '重发'}.get(r['winner'], r['winner'])
            w.writerow([r['id'], r['round'], r['idx'], r['source'], r['start'], r['end'],
                        round(r['offset'] / 60, 3), r['near'], r['server'], result, r['method'],
                        int(r['gap_before']), int(r['adjust']), *r['delta'], *r['before'],
                        *r['after'], *r['partial1'], _safe(r['lineup_a']), _safe(r['lineup_b']),
                        '★' if r['star'] else '', int(r['replay']), _safe(r['note'])])

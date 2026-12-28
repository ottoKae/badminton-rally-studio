"""Phone scoreboards, unscored replay cards, rotation tables and local cover."""
from math import ceil

from PIL import Image, ImageDraw, ImageOps

from portrait.layout import H, S, W, clock, face, wrap

BG, CARD, EDGE = '#092925', '#103632', '#27524c'
INK, WHITE, MINT, GOLD = '#07251f', '#f4f9f5', '#a2c9bd', '#ffcd76'
A, B = '#def977', '#7ee7dd'
TEAM = {'A': A, 'B': B}


def _text(d, x, y, value, size, color=WHITE, align='l', width=950, bold=True):
    text = ' '.join(str(value).split())
    # The portrait font cache works at S times the requested size.
    font = face(round(size / S), bold)
    while size > 28 and font.getlength(text) > width:
        size -= 2
        font = face(round(size / S), bold)
    if font.getlength(text) > width:
        while text and font.getlength(text + '…') > width:
            text = text[:-1]
        text += '…'
    _, top, _, bottom = font.getbbox(text, anchor='ls')
    d.text((x, round(y - (top + bottom) / 2)), text, font=font, fill=color, anchor=align + 's')


def _tag(d, x, y, width, label, color, solid=True):
    d.rounded_rectangle((x, y - 30, x + width, y + 30), 14,
                        color if solid else BG, color, width=2)
    _text(d, x + width // 2, y, label, 32, INK if solid else color, 'm', width - 16)


def _wing(d, color):
    d.ellipse((63, 101, 78, 116), fill=color)
    d.line([(75, 105), (79, 70), (94, 77), (109, 84), (75, 105)], color, 4)
    d.line((75, 105, 94, 77), color, 4)
    d.line((72, 93, 88, 101), color, 4)


def _title(plan):
    return '百分轮转赛' if plan['target'] == 100 else f"{plan['target']} 分轮转赛"


def _score(pair):
    return f'{pair[1]} ∶ {pair[0]}'


def _tallies(d, left, value, target, color):
    # One page holds twenty 正 characters. Finish the fifth stroke before paging.
    base = max(0, value - 1) // 100 * 100
    if base:
        _text(d, left + 237, 1244, f'已满 {base} 分  ·  以下续记', 26, MINT, 'm', 392)
    else:
        d.line((left + 34, 1242, left + 439, 1242), EDGE, 2)
    strokes = [(5, 5, 51, 5), (29, 5, 29, 52), (29, 27, 49, 27),
               (11, 23, 11, 52), (2, 52, 55, 52)]
    for j in range(min(20, ceil((max(target, value) - base) / 5))):
        x = left + 45 + (j % 5) * 84
        y = 1266 + (j // 5) * 67
        n = value - base - j * 5
        if n > 0:
            for x1, y1, x2, y2 in strokes[:n]:
                d.line((x + x1, y + y1, x + x2, y + y2), color, 6)
        else:
            d.rounded_rectangle((x + 6, y + 4, x + 51, y + 49), 9, outline=EDGE, width=2)
            d.ellipse((x + 25, y + 23, x + 32, y + 30), fill='#41625c')


def _scorebox(d, row, done, side, target):
    team = 'AB'[side]
    color = TEAM[team]
    left = 53 + 500 * (1 - side)
    value = row['after' if done else 'before'][side]
    plus = done and row['winner'] == team
    d.rounded_rectangle((left, 981, left + 474, 1543), 30, CARD,
                        color if plus else EDGE, width=4 if plus else 2)
    _text(d, left + 35, 1038, team + ' 队', 46, color)
    _text(d, left + 167, 1038, '近场' if row['near'] == team else '远场', 32, MINT, bold=False)
    if plus:
        _tag(d, left + 328, 1038, 114, '＋1', color)
    elif not done and row['server'] == team:
        _tag(d, left + 328, 1038, 114, '发球', color, False)
    _text(d, left + 237, 1150, value, 158, color, 'm', 400)
    _tallies(d, left, value, target, color)


def _status(plan, row, done):
    if done and row['id'] == len(plan['rows']) and plan.get('finish'):
        if plan['pending']:
            return '录像累计  ·  终场待核'
        a, b = row['after']
        return f"{row['winner']} 队获胜  ·  B {b}∶{a} A"
    labels = []
    if row['gap_before']:
        labels.append('缺录')
    if row['id'] > 1:
        last = plan['rows'][row['id'] - 2]
        if not row['gap_before'] and last['source'] != row['source']:
            labels.append('续拍')
        if last['near'] != row['near']:
            labels.append('换边')
        if not row['adjust'] and last['crop'] != row['crop'] and last['source'] == row['source']:
            labels.append('取景变化')
    if row['adjust'] or (row['id'] == 1 and any(row['before'])):
        a, b = row['before']
        label = '校准' if row['adjust'] else '起分'
        labels.insert(0, f'{label} B {b}∶{a} A')
    elif row['idx'] == 1 and row['id'] > 1:
        labels.append('换人后继续计分')
    return '  ·  '.join(labels) or (row['method'] if done else '录像复盘')


def _replay(d, plan, row, index):
    d.rounded_rectangle((53, 993, 1027, 1538), 30, CARD, EDGE, width=2)
    _text(d, 103, 1070, f"第 {row['round']:02} 轮    /    原回合 {clock(row['offset'])}", 38, GOLD)
    note = row['note'] or '观察双方的站位与移动'
    for size in (54, 46, 38, 32):
        lines = wrap(note, size // S, True, 865 // S)
        if len(lines) <= 2:
            break
    if len(lines) > 2:
        lines = [lines[0], ''.join(lines[1:])]
    for i, line in enumerate(lines):
        _text(d, 101, 1190 + (i - (len(lines) - 1) / 2) * 76, line, size, width=865)
    d.line((103, 1293, 974, 1293), EDGE, 2)
    for side, team in enumerate('BA'):
        y = 1369 + side * 78
        position = '近场' if row['near'] == team else '远场'
        _text(d, 103, y, team + ' 队  ' + position, 36, TEAM[team])
        _text(d, 330, y, row['lineup_' + team.lower()] or '阵容待核', 36, MINT, width=640, bold=False)
    _text(d, 62, 1612, '正片已结束    ·    原回合慢放', 34, GOLD)
    d.line((55, 1670, 1024, 1670), EDGE, 2)
    first = (index - 1) // 2 * 2
    items = [f"第 {clip['id']} 回合" for clip in plan['replays'][first:first + 2]]
    items.append('本场小结')
    step = 986 // len(items)
    for j, label in enumerate(items):
        x = 56 + j * step
        on = index == first + j + 1
        d.rounded_rectangle((x, 1739, x + step - 20, 1847), 20, GOLD if on else CARD)
        _text(d, x + step // 2 - 10, 1793, label, 38, INK if on else MINT, 'm', step - 36)


def panel(plan, row, done: bool, replay_index=0):
    image = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(image)
    now = row['round']
    _wing(d, GOLD if replay_index else A)
    _text(d, 133, 94, _title(plan), 44, width=348)
    _text(d, 59, 843, f"第 {row['id']:03} 回合", 54, width=320)
    if row['star']:
        _text(d, 398, 844, '★', 46, GOLD)
    if replay_index:
        _tag(d, 498, 92, 178, '0.5× 慢放', GOLD)
        _text(d, 1014, 94, f"精彩回放  {replay_index} / {len(plan['replays'])}", 40, GOLD, 'r', 316)
        _tag(d, 762, 843, 257, '回放不计分', GOLD)
        _text(d, 61, 926, '精彩回合  /  慢动作复盘', 38, MINT, bold=False)
        _replay(d, plan, row, replay_index)
        return image

    _text(d, 513, 92, '双打  /  累计计分', 32, MINT, width=265, bold=False)
    _text(d, 1014, 94, f'第 {now:02} 轮', 46, A, 'r', 218)
    winner = row['winner']
    result = {'A': 'A 队得分', 'B': 'B 队得分', '?': '胜方待核', 'LET': '重发不计分'}
    label = result[winner] if done else f"本轮第 {row['idx']:02} 球"
    _tag(d, 762, 843, 257, label, TEAM.get(winner, GOLD) if done else MINT, done)
    _text(d, 61, 926, row['note'] or f"第 {row['source']} 段录像", 40, MINT, bold=False)
    for side in (0, 1):
        _scorebox(d, row, done, side, plan['target'])
    _text(d, 62, 1612, '每笔 1 分  ·  每个正字 5 分', 30, MINT, width=370, bold=False)
    _text(d, 1017, 1612, _status(plan, row, done), 32, GOLD, 'r', 558, False)
    d.line((55, 1670, 1024, 1670), EDGE, 2)
    count = len(plan['groups'])
    _text(d, 62, 1724, f'轮转进度    {now} / {count}', 36, width=430)
    partial = row['partial1' if done else 'partial0']
    _text(d, 1016, 1724, '本轮可判   B ' + _score(partial) + ' A', 34, MINT, 'r', 486)
    first = (now - 1) // 10 * 10 + 1
    step = 980 // min(10, count - first + 1)
    for j, k in enumerate(range(first, min(first + 10, count + 1))):
        x = 56 + j * step
        fill = A if now == k else '#1c4841' if k < now else BG
        d.rounded_rectangle((x, 1776, x + step - 13, 1848), 15, fill, EDGE if k > now else None)
        _text(d, x + (step - 13) // 2, 1812, f'{k:02}', 36, INK if now == k else WHITE, 'm', step - 20)
    return image


def _highlight(batch, rows):
    # Describe a comeback only when every point in the run is accounted for.
    def swing(g):
        a, b = g['open']
        x, y = g['close']
        entries = rows[g['first'] - 1:g['last']]
        if ((a-b)*(x-y) < 0 and g['close'] == g['counted']
                and not any(r['winner'] == '?' or r['gap_before'] or
                            (r['idx'] > 1 and any(r['delta'])) for r in entries)):
            return abs(a-b)
        return 0

    g = max(batch, key=lambda item: (swing(item), sum(item['add'])))
    title = f"第 {g['k']} 轮  ·  "
    if swing(g):
        side = int(g['close'][1] > g['close'][0])
        team = 'AB'[side]
        title += f"{team} 队从 {g['open'][side]} 分追到 {g['close'][side]} 分"
        detail = f"{team} 队本轮拿下 {g['add'][side]} 分，"
        detail += f"从落后 {swing(g)} 分到领先 {abs(g['close'][0] - g['close'][1])} 分。"
    else:
        title += f"共 {g['last'] - g['first'] + 1} 个回合"
        detail = f"本轮可判得分  B {_score(g['add'])} A"
        if g['close'] != g['counted'] or any(any(r['delta']) for r in rows[g['first'] - 1:g['last']]):
            detail += '，校准差额只计入累计分。'
    return title, detail


def summaries(plan):
    rows, groups = plan['rows'], plan['groups']
    pages = ceil(len(groups) / 10)
    parts = len({r['source'] for r in rows})
    headline = '换人后，比分继续累计'
    if plan['step'] == 10:
        headline = '比分累计，逢整十换人'
    elif plan['step']:
        headline = f"比分累计，每 {plan['step']} 分换人"
    footer = '按录像与报分累计，终场比分待核。' if plan['pending'] else '按录像累计，终场比分以现场记录为准。'
    if plan.get('finish') and not plan['pending']:
        last = rows[-1]
        a, b = last['after']
        footer = f"第 {last['id']} 回合，{last['winner']} 队拿下最后一分。终场 B {b} ∶ {a} A。"
    results = []
    for page in range(pages):
        batch = groups[page * len(groups) // pages:(page + 1) * len(groups) // pages]
        image = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(image)
        _wing(d, A)
        _text(d, 142, 94, _title(plan) + '   /   本场小结', 40, A, width=740)
        if pages > 1:
            _text(d, 1010, 94, f'{page + 1} / {pages}', 34, MINT, 'r', 125)
        _text(d, 70, 248, headline, 76, width=940)
        _text(d, 74, 363, f"{parts} 段录像  ·  {len(rows)} 个回合  ·  得分跨轮累计",
              40, MINT, bold=False)
        step = min(182, 890 // len(batch))
        bottom = 591 + step * len(batch)
        d.rounded_rectangle((54, 448, 1026, bottom), 32, CARD)
        _text(d, 272, 514, '轮次', 37, MINT, 'm')
        _text(d, 722, 514, '累计 B ∶ A', 37, MINT, 'm')
        for j, group in enumerate(batch):
            top = 562 + step * j
            y = top + step // 2
            d.line((88, top, 992, top), EDGE, 2)
            _text(d, 272, y, f"{group['k']:02}", 45, MINT, 'm', 180)
            a, b = group['close']
            _text(d, 676, y, b, 52, A, 'r', 180)
            _text(d, 722, y, '∶', 46, A, 'm')
            _text(d, 768, y, a, 52, A, 'l', 180)
        title, detail = _highlight(batch, rows)
        start = bottom + (1837 - bottom) // 4
        _text(d, 65, start, title, 48, A)
        _text(d, 66, (start + 1760) // 2, detail, 38, WHITE, bold=False)
        _text(d, 66, 1764, footer, 33, MINT, bold=False)
        results.append(image)
    return results


def cover(plan, court):
    image = Image.new('RGB', (W, 1440), BG)
    image.paste(ImageOps.fit(court, (W, 625), method=Image.Resampling.LANCZOS), (0, 466))
    d = ImageDraw.Draw(image)
    _wing(d, A)
    _text(d, 138, 94, f"双打复盘   /   {len(plan['groups'])} 轮", 40, MINT, width=570)
    _tag(d, 763, 95, 246, '逐分复盘', A, False)
    _text(d, 62, 248, _title(plan), 140, A)
    _text(d, 70, 387, '换人继续计分，一分一笔', 60)
    for y in (465, 1090):
        d.line((0, y, W, y), A, 6)
    _text(d, 68, 1190, f"{len(plan['rows'])} 个回合", 56)
    result = '录像累计'
    if plan.get('finish'):
        result = '终场待核' if plan['pending'] else f"终场  ·  {plan['finish']['winner']} 队获胜"
    _text(d, 1004, 1190, result, 40, MINT, 'r')
    for i, team in enumerate('BA'):
        x = 68 + i * 500
        _text(d, x, 1320, team + ' 队', 50, TEAM[team])
        _text(d, x + 428, 1320, plan['rows'][-1]['after'][1 - i], 102, TEAM[team], 'r', 274)
    return image

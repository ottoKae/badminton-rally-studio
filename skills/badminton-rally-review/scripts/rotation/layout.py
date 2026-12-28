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


def _score(pair):
    return f'{pair[0]} ∶ {pair[1]}'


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
    left = 53 + 500 * side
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
    labels = []
    if row['gap_before']:
        labels.append('缺录后续拍')
    if row['id'] > 1:
        last = plan['rows'][row['id'] - 2]
        if not row['gap_before'] and last['source'] != row['source']:
            labels.append('接续录像')
        if last['near'] != row['near']:
            labels.append('双方换边')
        if last['crop'] != row['crop'] and last['source'] == row['source']:
            labels.append('取景变化')
    if row['adjust']:
        labels.append('报分校准至 ' + _score(row['before']))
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
    for side, team in enumerate('AB'):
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
    _text(d, 133, 94, f"{plan['target']} 分轮转赛", 44, width=348)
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
    _text(d, 1016, 1724, '本轮得分   ' + _score(partial), 34, MINT, 'r', 486)
    first = (now - 1) // 10 * 10 + 1
    step = 980 // min(10, count - first + 1)
    for j, k in enumerate(range(first, min(first + 10, count + 1))):
        x = 56 + j * step
        fill = A if now == k else '#1c4841' if k < now else BG
        d.rounded_rectangle((x, 1776, x + step - 13, 1848), 15, fill, EDGE if k > now else None)
        _text(d, x + (step - 13) // 2, 1812, f'{k:02}', 36, INK if now == k else WHITE, 'm', step - 20)
    return image

def summaries(plan):
    rows, groups = plan['rows'], plan['groups']
    pages = ceil(len(groups) / 10)
    per_page = ceil(len(groups) / pages)
    total = _score(rows[-1]['after'])
    inferred = sum(r['method'] == '下一发球方推断' for r in rows)
    pending = sum(r['winner'] == '?' for r in rows)
    lets = sum(r['winner'] == 'LET' for r in rows)
    gaps = sum(r['gap_before'] for r in rows)
    anchors = sum(r['adjust'] for r in rows)
    results = []
    for page in range(pages):
        batch = groups[page * per_page:(page + 1) * per_page]
        image = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(image)
        _wing(d, A)
        _text(d, 142, 94, '多人轮转赛   /   本场小结', 40, A)
        _text(d, 1010, 94, f'{page + 1} / {pages}', 34, MINT, 'r', 248)
        _text(d, 65, 250, '录像累计   ' + total, 84, width=948)
        _text(d, 70, 368, f"{len(groups)} 轮   ·   {len(rows)} 个回合   ·   按发球方推断 {inferred} 分",
              40, MINT, bold=False)
        # Spread short matches vertically. Balance longer tables across pages.
        step = min(182, 890 // len(batch))
        bottom = 588 + step * len(batch)
        d.rounded_rectangle((51, 457, 1029, bottom), 34, CARD)
        cols = [128, 351, 590, 853]
        for x, name in zip(cols, ['轮次', '本轮 A∶B', '累计 A∶B', '记录']):
            _text(d, x, 526, name, 34, MINT, 'm')
        for j, group in enumerate(batch):
            top = 583 + step * j
            d.line((80, top, 998, top), EDGE, 2)
            entries = rows[group['first'] - 1:group['last']]
            flags = [s for s, key in [('校准', 'adjust'), ('缺录', 'gap_before')] if any(r[key] for r in entries)]
            if any(r['winner'] == '?' for r in entries):
                flags.append('待核')
            values = [f"{group['k']:02}", _score(group['add']), _score(group['close']),
                      ' · '.join(flags) or f'{len(entries)} 回合']
            for i, text in enumerate(values):
                color = [MINT, WHITE, A, GOLD if flags else MINT][i]
                _text(d, cols[i], top + step // 2, text, 40 if i < 3 else 32, color, 'm',
                      [128, 220, 220, 270][i])
        start = bottom + (1880 - bottom) // 4
        _text(d, 65, start, f'待核 {pending} 球    ·    重发 {lets} 球', 52, GOLD)
        _text(d, 66, (start + 1776) // 2, f'缺录 {gaps} 处  ·  报分校准 {anchors} 次  ·  校准差额计入累计分',
              38, WHITE, bold=False)
        _text(d, 66, 1776, '待核与重发球不加分。终场比分以现场记录为准。', 36, MINT, bold=False)
        results.append(image)
    return results


def cover(plan, court):
    image = Image.new('RGB', (W, 1440), BG)
    image.paste(ImageOps.fit(court, (W, 625), method=Image.Resampling.LANCZOS), (0, 466))
    d = ImageDraw.Draw(image)
    _wing(d, A)
    _text(d, 138, 94, f"双打复盘   /   {len(plan['groups'])} 轮", 40, MINT, width=570)
    _tag(d, 763, 95, 246, '全场 · 逐分', A, False)
    _text(d, 62, 248, f"{plan['target']} 分轮转赛", 140, A)
    _text(d, 70, 387, '换人继续计分，一分一笔', 60)
    for y in (465, 1090):
        d.line((0, y, W, y), A, 6)
    _text(d, 68, 1190, f"{len(plan['rows'])} 个回合", 56)
    _text(d, 1004, 1190, '录像累计', 40, MINT, 'r')
    for i, team in enumerate('AB'):
        x = 68 + i * 500
        _text(d, x, 1320, team + ' 队', 50, TEAM[team])
        _text(d, x + 428, 1320, plan['rows'][-1]['after'][i], 102, TEAM[team], 'r', 274)
    return image

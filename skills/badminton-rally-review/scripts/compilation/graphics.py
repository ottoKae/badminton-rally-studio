"""Phone match cards and a 3:4 poster for a multi-match cut."""
from functools import lru_cache
from math import ceil, cos, pi, sin

from PIL import Image, ImageDraw, ImageFont, ImageOps

from portrait.layout import H, W, clock
from rotation.layout import _text, _wing

LIME, INK, WHITE, MINT, GOLD = '#dbfa69', '#072b25', '#f4fbf6', '#a2c9bd', '#ffd078'


def _count(plan):
    n = len(plan['games'])
    return ('零一二三四五六七八九十'[n] if n <= 10 else str(n)) + '场'


def _star(d, x, y, size, color):
    points = []
    for k in range(10):
        r = size * (.47 if k % 2 else 1)
        points.append((x + r*sin(k*pi/5), y - r*cos(k*pi/5)))
    d.polygon(points, color)


@lru_cache(maxsize=16)
def _digits(size):
    try:
        return ImageFont.truetype('impact.ttf', size)
    except OSError:
        return None


def _number(d, x, y, value, size, color, width):
    font = _digits(size)
    if font and font.getlength(value) <= width:
        d.text((x, y), value, font=font, fill=color, anchor='mm')
    else:
        _text(d, x, y, value, size, color, 'm', width)


@lru_cache(maxsize=1)
def _background():
    im = ImageOps.colorize(Image.linear_gradient('L'), '#0a302b', '#051b1a').resize((W, H))
    d = ImageDraw.Draw(im)
    d.polygon([(610, 0), (W, 0), (W, 248), (445, 248)], '#0c3830')
    for x in (813, 843, 908, 1134, 1176):
        d.line((x, 0, x-165, 248), '#18453c', 2)
    for a, b in ((-160, 340), (-40, 360), (566, 468), (1120, 580), (1230, 598), (1780, 711)):
        d.line((a, H+14, b, H-260), '#113531', 2)
    for y in (H-217, H-195, H-104, H-65, H+11):
        d.line((0, y+50, W, y-62), '#113531', 2)
    d.arc((18, 1596, 908, 1831), 28, 158, '#1a493e', 3)
    _wing(d, LIME)
    d.rounded_rectangle((53, 1010, 1027, 1269), 31, '#103b33', '#2a5549', 2)
    for x in (363, 716):
        d.line((x, 1050, x, 1229), '#2f564d', 2)
    return im


def _score(d, player, game):
    for x, label, names in (
        (209, '本方', [player, game.get('partner')]),
        (865, '对手', game.get('opponents') or []),
    ):
        _text(d, x, 1063, label, 34, MINT, 'm', bold=False)
        names = [n for n in names if n] or ['—']
        for i, name in enumerate(names):
            color = LIME if x == 209 and name == player else WHITE
            _text(d, x, 1170 if len(names) == 1 else 1136 + i*75, name, 52, color, 'm', 258)
    _text(d, 540, 1063, '终场比分', 34, MINT, 'm', bold=False)
    score = game.get('score')
    if score is None:
        _text(d, 540, 1170, '—', 76, MINT, 'm')
        return
    for x, value in zip((454, 625), score):
        _number(d, x, 1170, str(value), 124, LIME if value > min(score) else WHITE, 124)
    for y in (1150, 1191):
        d.ellipse((532, y-8, 548, y+8), '#88afa1')


def _grid(d, game, current):
    # Keep all numbers legible by scrolling complete rows in longer matches.
    n = game['count']
    cols = min(13, max(10, ceil(n/4))) if n < 100 else 10
    rows = ceil(n/cols)
    first = max(0, min(rows-4, (current-1)//cols-1)) * cols
    dx, dy = 940/cols, 208/min(4, max(3, rows))
    for i in range(first, min(n, first + 4*cols)):
        x, y = 70 + i%cols*dx, 1358 + (i-first)//cols*dy
        here, star = current == i+1, i+1 in game['recap']
        bg = LIME if here else '#284538' if star else '#16423b' if i < current else '#0c302b'
        fg = INK if here else GOLD if star else MINT if i < current else WHITE
        d.rounded_rectangle((x+4, y+3, x+dx-4, y+dy-3), 9, bg, GOLD if star and not here else None, 2)
        _text(d, x+dx/2-(4 if star else 0), y+dy/2, f'{i+1:02d}', 34, fg, 'm', dx-20)
        if star:
            _star(d, x+dx-14, y+13, 8, INK if here else GOLD)


def _timeline(d, plan, active):
    # Keep exact chapter widths even if adjacent match numbers cannot all fit.
    total = plan['total']
    spans = [(0, plan['header'])] + [(g['offset'], g['limit']) for g in plan['games']]
    centres = [min(1008, max(77, (a+b)*540/total)) for a, b in spans]
    last = 26
    for i, (a, b) in enumerate(spans):
        if a == b:
            continue
        x, y = W*a/total, W*b/total
        gap = min(2, (y-x)/5)
        col = GOLD if not i else LIME if i == active else '#83b8a8' if i < active else '#315b55'
        d.rectangle((x+gap, 1587, y-gap, 1599), col)
        if i == 0:
            _star(d, 30, 1630, 14, GOLD)
        elif i == active or (centres[i]-last >= 50 and (not active or abs(centres[i]-centres[active]) >= 50)):
            _text(d, centres[i], 1630, f'{i:02d}', 32, LIME if i == active else MINT, 'm', 49)
            last = centres[i]


def panel(plan, r):
    """The encoder inserts the uncut court at y=248..855 and the timer at 856..863."""
    im = _background().copy()
    d = ImageDraw.Draw(im)
    game = plan['games'][r['no']-1]
    lead = r['lead']
    player = plan['player'] if plan['player'] != '比赛' else ''
    accent = GOLD if lead else LIME
    _text(d, 124, 91, plan['title'], 35, MINT, width=830, bold=False)
    _text(d, 82, 180, player or '羽毛球', 78, WHITE, width=250)
    d.line((350, 213, 372, 149), '#719683', 5)
    _text(d, 402, 180, '多拍精选' if lead else _count(plan)+'快剪', 66, accent, width=283)
    current, count = (r['ix'], plan['picks']) if lead else (r['rally'], game['count'])
    _number(d, 781, 170, f'{current:02d}', 108, accent, 145)
    _text(d, 868, 188, f'/ {count:02d}', 44, MINT, width=125)
    d.rounded_rectangle((82, 907, 286, 975), 13, LIME)
    _text(d, 184, 941, f"第 {r['no']:02d} 场", 43, INK, 'm', 192)
    _text(d, 316, 941, game['mode'], 42, WHITE, width=110)
    if game.get('round') is not None:
        _text(d, 454, 941, f"赛程第 {game['round']} 轮", 38, MINT, width=256, bold=False)
    _text(d, 967, 941, f"第 {r['rally']:02d} 回合", 40, WHITE, 'r', 236)
    _score(d, player, game)
    side = (player+'在' if player else '')+r['side'] if r.get('side') else ''
    elapsed = f"用时 {r['seconds']:.1f} 秒"
    if lead:
        _star(d, 104, 1339, 22, GOLD)
        _text(d, 146, 1339, '回合看点', 37, GOLD)
        _text(d, 340, 1339, side, 37, MINT, width=640)
        _text(d, 82, 1420, r.get('note') or elapsed, 55, WHITE, width=901)
        d.line((54, 1487, 1026, 1487), '#265047', 2)
        _text(d, 82, 1537, '片头精选', 37, GOLD)
        step = min(55, 275/count)
        for i in range(count):
            x = 270+i*step
            d.rounded_rectangle((x, 1530, x+.75*step, 1545), 6, GOLD if i < current else '#3f675c')
        _text(d, 990, 1537, f"正片  {clock(plan['header'])}", 37, MINT, 'r', 394)
    else:
        _text(d, 79, 1319, side or '回合进度', 36, MINT, width=415)
        if game['recap']:
            _star(d, 535, 1319, 17, GOLD)
            _text(d, 567, 1319, '精彩回合', 32, GOLD)
        _text(d, 990, 1319, elapsed, 32, WHITE, 'r', 257)
        _grid(d, game, current)
    _timeline(d, plan, 0 if lead else r['no'])
    return im


def cover(plan, frame):
    """Centre the selected rally frame, reserving the lower third for the title."""
    im = Image.new('RGB', (W, 1440), '#071f1d')
    mask = Image.new('L', (1, W))
    mask.putdata([int(255*min(1, .17+y/215, (W-y)/230)) for y in range(W)])
    im.paste(ImageOps.fit(frame.convert('RGB'), (W, W), Image.Resampling.LANCZOS), (0, 0), mask.resize((W, W)))
    d = ImageDraw.Draw(im)
    _wing(d, LIME)
    _text(d, 126, 82, plan['title'], 41, WHITE, width=873)
    _text(d, 62, 1050, plan['player'], 124, WHITE, width=445)
    if plan['picks']:
        d.rounded_rectangle((537, 1010, 907, 1097), 16, LIME)
        _text(d, 722, 1053, f"{plan['picks']} 个多拍高光", 44, INK, 'm', 345)
    _text(d, 61, 1235, _count(plan), 210, LIME, width=440)
    _text(d, 522, 1235, '快剪', 210, WHITE, width=475)
    step = 950 / len(plan['games'])
    for i in range(len(plan['games'])):
        x = 65+i*step
        d.polygon([(x, 1375), (x+.86*step, 1375), (x+.86*step+5, 1363), (x+5, 1363)], LIME)
    return im

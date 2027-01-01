"""The Diary layout. Draw at 2x and animate only the lower panel, never the court."""
from functools import lru_cache
from math import ceil, cos, pi, sin

from PIL import Image, ImageColor, ImageDraw, ImageFont

from .plan import FPS

W, H = 1080, 2340
HEADER_H, COURT_H, BAR_H = 336, 608, 6
TOP = HEADER_H + COURT_H + BAR_H
CAPTION_H = 420
RAIL_END = H - CAPTION_H
GRID_TOP, GRID_BOTTOM = 1480, 1784
PAPER, WHITE, INK, MUTED = '#F4F5F2', '#FFFFFF', '#202824', '#626D67'
GREEN, RED = '#086646', '#A13F31'
_WEIGHTS = {'book': 450, 'medium': 540, 'bold': 650, 'serif': 760}
_FACES = {
    'serif': ('NotoSerifSC-VF.ttf', 'simsun.ttc', 'msyhbd.ttc'),
    'word': ('timesbi.ttf', 'georgiaz.ttf', 'arialbi.ttf', 'LiberationSerif-BoldItalic.ttf'),
    'number': ('arialbd.ttf', 'LiberationSans-Bold.ttf', 'DejaVuSans-Bold.ttf'),
    'slash': ('arial.ttf', 'LiberationSans-Regular.ttf', 'DejaVuSans.ttf'),
    'mono': ('consolab.ttf', 'DejaVuSansMono-Bold.ttf'),
    'regular': ('consola.ttf', 'DejaVuSansMono.ttf'),
}


@lru_cache(maxsize=96)
def font(role, size):
    """Return a face at the requested pixel size, using installed fonts only."""
    names = _FACES.get(role, ('NotoSansSC-VF.ttf', 'msyhbd.ttc' if role == 'bold' else 'msyh.ttc'))
    for name in (*names, 'NotoSansCJK-Regular.ttc', 'msyh.ttc'):
        try:
            face = ImageFont.truetype(name, size)
            if name.endswith('-VF.ttf'):
                face.set_variation_by_axes([_WEIGHTS[role]])
            return face
        except (OSError, AttributeError):
            continue
    raise OSError("Install Noto Sans SC or Microsoft YaHei to draw Chinese match cards")


def _fit(text, role, size, width):
    if not text.isascii() and role in ('word', 'number'):
        role = 'serif' if role == 'word' else 'bold'
    face = font(role, size * 2)
    while width and face.getlength(text) > width*2 and size > 28:
        size -= 1
        face = font(role, size * 2)
    if width and face.getlength(text) > width*2:
        while text and face.getlength(text + '…') > width*2:
            text = text[:-1]
        text = text.rstrip('，。、 ') + '…'
    return text, face


class _Canvas:
    """Keep all positions in the final 1080×2340 frame, even for cropped layers."""
    def __init__(self, top, height):
        self.top = top
        self.image = Image.new('RGB', (W*2, height*2), PAPER)
        self.draw = ImageDraw.Draw(self.image)

    def finish(self):
        return self.image.resize((W, self.image.height//2), Image.Resampling.LANCZOS)

    def xy(self, x, y):
        return round(x*2), round((y-self.top)*2)

    def box(self, x, y, u, v, radius, fill, stroke=None):
        self.draw.rounded_rectangle([self.xy(x, y), self.xy(u, v)], radius*2, fill, stroke, 4)

    def star(self, x, y, size, color):
        points = []
        for j in range(10):
            r = size*(.46 if j % 2 else 1)
            points.append(self.xy(x+r*sin(j*pi/5), y-r*cos(j*pi/5)))
        self.draw.polygon(points, color)

    def text(self, x, y, value, size, color, role, anchor='l', width=None):
        text, face = _fit(' '.join(str(value).split()), role, size, width)
        left, top, right, bottom = face.getbbox(text)
        a = x*2 - left - {'l': 0, 'c': .5, 'r': 1}[anchor]*(right-left)
        b = (y-self.top)*2 - (top+bottom)/2
        self.draw.text((round(a), round(b)), text, font=face, fill=color)
        return (right-left)/2


def header(plan):
    c = _Canvas(0, HEADER_H)
    brand = c.text(72, 180, plan['player'], 96, GREEN, 'word', width=620)
    c.text(82+brand, 183, '羽球日记', 62, INK, 'serif')
    issue = c.text(1008, 260, plan['issue'], 36, MUTED, 'medium', 'r', 236)
    c.text(72, 260, plan['title'], 36, MUTED, 'book', width=900-issue)
    return c.finish()


def _team(c, center, names, brand=False):
    names = [name for name in names if name] or ['—']
    role, size, color = ('word', 54, GREEN) if brand else ('number', 40, INK)
    if len(names) == 1:
        c.text(center, 1194, names[0], size, color, role, 'c', 246)
        return
    # Fit the pair as a unit so that neither half can reach the score.
    a, b = names
    first = _fit(a, role, size, 210)[1].getlength(a)/2
    second = _fit(b, 'number', 40, 210)[1].getlength(b)/2
    scale = min(1, 210 / max(1, first + second))
    if scale*40 < 28:
        # Keep long initials readable without shrinking them into the score.
        c.text(center, 1163, a, size, color, role, 'c', 240)
        c.text(center, 1224, b, 40, INK, 'number', 'c', 240)
        return
    u, v = first*scale, second*scale
    x = center - (u+v+36)/2
    c.text(x, 1193, a, size, color, role, width=u)
    c.text(x+u+18, 1194, '/', 38, '#849089', 'slash', 'c')
    c.text(x+u+36, 1194, b, 40, INK, 'number', width=v)


def _digits(c, x, value, ink):
    digits = str(value)
    step = min(64, 144 / len(digits))
    for j, digit in enumerate(digits):
        c.text(x+(j-(len(digits)-1)/2)*step, 1195, digit, round(114*step/64), ink, 'number', 'c')


def _score(c, plan, game, r, after=False):
    c.box(72, 1038, 1008, 1282, 24, WHITE)
    c.text(108, 1082, f"第 {r['no']:02d} 场", 40, INK, 'medium', width=276)
    c.text(972, 1082, game['mode'], 38, MUTED, 'medium', 'r', 278)
    _team(c, 210, [plan['player'], game['partner']], True)
    _team(c, 870, game['opponents'])
    if r.get('decision', 'off') == 'off':
        c.text(540, 1082, '对阵', 36, MUTED, 'medium', 'c')
        c.text(540, 1194, 'VS', 76, MUTED, 'number', 'c')
        return
    score = r['score_after' if after else 'score_before']
    title = '当前比分'
    if score is None:
        title = '比分待核'
    elif after and r['rally'] == game['count']:
        title = '比赛结束'
    elif r['resumed'] and not after:
        title = '现场报分'
    c.text(540, 1082, title, 36, MUTED, 'medium', 'c')
    for side, x in enumerate((432, 648)):
        ahead = score is not None and score[side] > score[1-side]
        c.box(x-84, 1128, x+84, 1260, 14, '#D5E9DE' if ahead else '#EEF1EE')
        if score is None:
            c.box(x-30, 1190, x+30, 1199, 4, '#87978E')
        else:
            _digits(c, x, score[side], GREEN if ahead else INK)
    for y in (1178, 1210):
        c.draw.ellipse([c.xy(534, y-6), c.xy(546, y+6)], '#6E7E75')


def _rally_title(c, plan, game, r):
    c.text(72, 1378, f"第 {r['rally']:02d} 回合", 54, GREEN, 'bold', width=270)
    if game['score'] is not None:
        ours, theirs = game['score']
        c.box(359, 1357, 361, 1400, 1, '#C4D1CA')
        c.text(393, 1379, '终场', 37, MUTED, 'book')
        c.text(534, 1380, ours, 42, '#4F5E55', 'number', 'r', 64)
        c.text(550, 1379, ':', 37, MUTED, 'number', 'c')
        c.text(568, 1380, theirs, 42, '#4F5E55', 'number', width=64)
    label = {'let': '重发', 'trial': '开场试发', 'interrupted': '发球中断'}.get(r.get('decision'))
    if r['lead']:
        c.star(695, 1379, 19, RED)
        c.text(728, 1378, '多拍精选', 38, RED, 'bold')
        c.text(1008, 1379, f"{r['ix']:02d}/{plan['picks']:02d}", 37, MUTED, 'regular', 'r')
    elif label:
        c.text(1008, 1379, label+' · 不计分', 36, MUTED, 'medium', 'r')
    elif r['star']:
        note = r['note'] or '精彩回合'
        width = 338 if game['score'] is not None else 506
        lines = note.split('，', 1) if font('medium', 64).getlength(note)/2 > width else [note]
        for k, line in enumerate(lines):
            y = 1379 if len(lines) == 1 else 1356+43*k
            w = c.text(1008, y, line, 37 if len(lines) == 1 else 34, RED, 'medium', 'r', width)
            if not k:
                c.star(981-w, y, 16, RED)
    else:
        c.text(1008, 1379, f"共 {game['count']} 回合", 37, MUTED, 'book', 'r')


def _lead(c, plan, r):
    count = plan['picks']
    note = r['note'].strip()
    if not note:
        note = f"双方共 {r['hits']} 拍" if r.get('hits') else f"相持 {r['seconds']:.1f} 秒"
    c.text(72, 1500, note, 66, INK, 'serif', width=936)
    for j, clip in enumerate(plan['rows'][:count]):
        x = 72 + 192*(j % 5)
        y = 1604 + 100*(j // 5) if count > 5 else 1634
        height = 80 if count > 5 else 120
        active = j+1 == r['ix']
        c.box(x, y, x+168, y+height, 14, '#FBF0EB' if active else '#FCFDFB',
              '#D9AA9F' if active else '#D6DED8')
        minutes, seconds = divmod(clip['begin']//FPS, 60)
        c.text(x+84, y+height/2, f'{minutes:02d}:{seconds:02d}', 42, RED if active else MUTED,
               'mono' if active else 'regular', 'c', 150)


def _board(c, game, r, longest):
    count, current = game['count'], r['rally']
    # Fix the cell geometry for this film. Scroll only within the current match.
    cols = min(13, ceil(longest/4)) if longest < 100 else 10
    rows, visible = ceil(count/cols), min(4, ceil(longest/cols))
    start = max(0, min(rows-4, (current-1)//cols-1)) * cols
    height = GRID_BOTTOM - GRID_TOP
    dx, dy = 936/cols, height/visible
    c.box(72, GRID_TOP, 1008, GRID_BOTTOM, 18, WHITE)
    if current > start+1:
        # Draw the completed prefix through a rounded mask to preserve the outer corners.
        mask = Image.new('L', (1873, 2*height+1), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1872, 2*height), 36, fill=255)
        done, partial = divmod(current-1-start, cols)
        d = ImageDraw.Draw(mask)
        d.rectangle((round(partial*dx*2)+1, round(done*dy*2)+1, 1872, 2*height), fill=0)
        if done+1 < visible:
            d.rectangle((0, round((done+1)*dy*2)+1, 1872, 2*height), fill=0)
        c.image.paste('#E5EEE9', c.xy(72, GRID_TOP), mask)
    c.box(72, GRID_TOP, 1008, GRID_BOTTOM, 18, None, '#CFD9D2')
    for j in range(1, cols):
        x = 72 + j*dx
        c.draw.line([c.xy(x, GRID_TOP+1), c.xy(x, GRID_BOTTOM-1)], '#D2DED7', 4)
    for j in range(1, visible):
        y = GRID_TOP + j*dy
        c.draw.line([c.xy(73, y), c.xy(1007, y)], '#D2DED7', 4)
    for i in range(start, min(count, start+4*cols)):
        x, y = 72+(i%cols+.5)*dx, GRID_TOP+((i-start)//cols+.5)*dy
        active, mark = current == i+1, i+1 in game['recap']
        rx, ry = dx/2-6, dy/2-6
        if active:
            c.box(x-rx, y-ry, x+rx, y+ry, 10, GREEN)
        ink = WHITE if active else '#66786E' if i+1 < current else '#35433C'
        c.text(x-(3 if mark else 0), y+(4 if mark else .5), f'{i+1:02d}',
               41 if cols <= 10 else 38, ink, 'mono' if active or mark else 'regular', 'c', dx-20)
        if mark:
            c.star(x+rx-10, y-ry+11, 9, WHITE if active else RED)


def _timeline(c, plan, active):
    stops = [0] + [g['offset'] for g in plan['games']] + [plan['total']]
    cuts = [round(t*W/plan['total']) for t in stops]
    centers = [max(32, min(W-32, (x+u)/2)) for x, u in zip(cuts, cuts[1:])]
    previous = -100
    for j, (x, u) in enumerate(zip(cuts, cuts[1:])):
        hot = j == active
        ink = GREEN if j else RED
        gap = min(2, (u-x)/5)
        c.draw.rectangle([c.xy(x+gap, RAIL_END-12), c.xy(u-gap, RAIL_END-.5)],
                         ink if hot else '#9BC2B0' if j < active else '#D1D8D2')
        # Label narrow chapters only when the current label is safe.
        center = centers[j]
        if not hot and (center - previous < 56 or abs(center-centers[active]) < 56):
            continue
        previous = center
        if j == 0:
            c.star(center, RAIL_END-54, 17, ink if hot else '#719986')
        else:
            c.text(center, RAIL_END-54, f'{j:02d}', 40, GREEN if hot else '#5A7769' if j < active else '#717C75',
                   'mono' if hot else 'regular', 'c', 52)


@lru_cache(maxsize=1)
def _caption_area():
    """A quiet court motif under the timeline, free of text and controls."""
    image = Image.new('RGB', (W*2, CAPTION_H*2))
    draw = ImageDraw.Draw(image)
    paper, mint, green = map(ImageColor.getrgb, (PAPER, '#E5EEE8', '#ADC8BC'))
    for y in range(image.height):
        fade = min(1, y/120)
        level = _ease((y-120)/(image.height-121))
        rgb = tuple(round((1-fade)*p + fade*((1-level)*m + level*g))
                    for p, m, g in zip(paper, mint, green))
        draw.line((0, y, image.width, y), rgb)
    draw = ImageDraw.Draw(image, 'RGBA')
    for y, slope, width in ((392, -.31, 7), (450, -.31, 5), (-200, .59, 9)):
        draw.line((-4, y*2, W*2+4, round((y+W*slope)*2)), (244, 248, 243, 140), width*2)
    return image.resize((W, CAPTION_H), Image.Resampling.LANCZOS)


def _lower(plan, row, after=False):
    c = _Canvas(TOP, H-TOP)
    game = plan['games'][row['no']-1] if row else None
    if row:
        _score(c, plan, game, row, after)
        _rally_title(c, plan, game, row)
        if row['lead']:
            _lead(c, plan, row)
        else:
            _board(c, game, row, max(g['count'] for g in plan['games']))
        _timeline(c, plan, 0 if row['lead'] else row['no'])
    image = c.finish()
    image.paste(_caption_area(), (0, RAIL_END-TOP))
    return image


def panel(plan, row, after=False):
    """Settled graphic, with room for the moving court and its progress bar."""
    im = Image.new('RGB', (W, H), PAPER)
    im.paste(header(plan))
    im.paste(_lower(plan, row, after), (0, TOP))
    return im


# Only the grid, commentary and chapter rail may fade across a cut. The score
# and rally number always belong to the court on the current frame.
_REGIONS = {
    'grid': (0, 1458, W, 1798), 'rail': (0, 1822, W, RAIL_END),
    'caption': (0, 1446, W, 1556), 'times': (0, 1578, W, 1798),
}


def _ease(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def _mix(row, before, after, n, tail):
    def same_game(other):
        return other and not row['lead'] and not other['lead'] and row['no'] == other['no']

    same = same_game(before)
    change, leaving = before and not same, after and not same_game(after)
    layers = {}
    if row['lead']:
        layers['caption'] = False, min(_ease((n+1)/15), _ease((tail+1)/6))
        if before and n < 9:
            layers['times'] = True, _ease((n+1)/9)
        elif after and not after['lead']:
            layers['times'] = False, _ease((tail+1)/6)
    else:
        gate = min(_ease((n+1)/7) if change else 1, _ease((tail+1)/6) if leaving else 1)
        layers['grid'] = (True, _ease((n+1)/9)) if same and n < 9 else (False, gate)
        if change:
            layers['rail'] = True, _ease((n+1)/9)
    return tuple((k, prior, round(alpha, 5)) for k, (prior, alpha) in layers.items() if alpha < 1)


@lru_cache(maxsize=64)
def _digit_mask(value):
    c = _Canvas(1129, 126)
    c.draw.rectangle((0, 0, W*2, 252), fill='black')
    _digits(c, 432, value, WHITE)
    return c.finish().crop((358, 0, 506, 126)).convert('L')


def _roll(before, after, row):
    """Roll the changed digits only, then ease the mint highlight away."""
    side = 0 if row['decision'] == 'for' else 1
    x = (432, 648)[side]
    old, new = row['score_before'][side], row['score_after'][side]
    left = 75 if 10 <= old < 100 and old//10 == new//10 else 0
    box = (x-74+left, 129, x+74, 255)
    mask = Image.new('L', (148-left, 252))
    for j, value in enumerate((old, new)):
        mask.paste(_digit_mask(value).crop((left, 0, 148, 126)), (0, 126*j))
    inks = [ImageColor.getrgb(GREEN if s[side] > s[1-side] else INK)
            for s in (row['score_before'], row['score_after'])]
    flash = Image.new('L', (168, 132))
    ImageDraw.Draw(flash).rounded_rectangle((0, 0, 167, 131), 14, fill=255)
    for q in (1, 3, 5, 7, 9, 11, 12, 15, 18, 21, 24, 27, 29):
        a = _ease(q/12)
        frame = Image.blend(before, after, a) if q < 12 else after.copy()
        if q < 12:
            dy = round(126*a)
            frame.paste(frame.getpixel((x-79, 195)), box)
            ink = tuple(round(p*(1-a)+v*a) for p, v in zip(*inks))
            frame.paste(ink, box, mask.crop((0, dy, 148-left, 126+dy)))
        level = _ease(q/9) if q < 9 else 1-_ease((q-9)/20)
        frame.paste('#95CDAE', (x-84, 128, x+84, 260), flash.point(lambda p: round(.18*p*level)))
        yield q, frame


def _score_steps(plan, row, settled, count):
    at = row.get('score_at')
    if at is None:
        return {}
    game = plan['games'][row['no']-1]
    before = settled.crop((0, 1000-TOP, W, 1288-TOP))
    c = _Canvas(1000, 288)
    _score(c, plan, game, row, after=True)
    after = c.finish()
    if row['score_after'] is None or row['score_before'] is None:
        duration = 10
        changes = ((q, Image.blend(before, after, _ease(q/duration))) for q in range(1, duration+1))
    else:
        duration = 29
        changes = _roll(before, after, row)
    # A short post-roll must settle before the cut, never before the point ends.
    available = min(duration, count-1-at)
    return {at+max(1, round(q*available/duration)): image for q, image in changes}


def transitions(plan, row):
    """Yield (lower panel image, held frames) for a single rally."""
    rows, j = plan['rows'], row['ix'] - 1
    before = rows[j-1] if j else None
    after = rows[j+1] if j+1 < len(rows) else None
    count = row['end'] - row['begin']
    settled = _lower(plan, row)
    steps = _score_steps(plan, row, settled, count)
    # Merge independent score events with the entrance and exit transitions.
    events = {0, count, *steps}
    if count >= 30:
        events.update(range(20))
        events.update(range(count-10, count))
    events = sorted(events)
    holds = []
    card = None
    for n, stop in zip(events, events[1:]):
        mix = _mix(row, before, after, n, count-1-n) if count >= 30 else ()
        if n in steps:
            card = steps[n]
        if holds and holds[-1][0] == mix and n not in steps:
            holds[-1][2] += stop-n
        else:
            holds.append([mix, card, stop-n])
    sources = {}
    for mix, card, duration in holds:
        frame = settled.copy()
        if card is not None:
            frame.paste(card, (0, 1000-TOP))
        for region, prior, alpha in mix:
            if prior not in sources:
                sources[prior] = _lower(plan, before if prior else None)
            x, y, u, v = _REGIONS[region]
            box = x, y-TOP, u, v-TOP
            frame.paste(Image.blend(sources[prior].crop(box), settled.crop(box), alpha), box)
        yield frame, duration

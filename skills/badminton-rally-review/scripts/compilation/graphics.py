"""The Diary layout. Draw at 2x and animate only the lower panel, never the court."""
from functools import lru_cache
from math import ceil, cos, pi, sin

from PIL import Image, ImageDraw, ImageFont

from .plan import FPS

W, H = 1080, 1920
HEADER_H, COURT_H, BAR_H = 254, 608, 6
TOP = HEADER_H + COURT_H + BAR_H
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
    """Keep all positions in the final 1080×1920 frame, even for cropped layers."""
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
    brand = c.text(72, 82, plan['player'], 96, GREEN, 'word', width=620)
    c.text(82+brand, 85, '羽球日记', 62, INK, 'serif')
    issue = c.text(1008, 160, plan['issue'], 36, MUTED, 'medium', 'r', 236)
    c.text(72, 160, plan['title'], 36, MUTED, 'book', width=900-issue)
    return c.finish()


def _team(c, center, names, brand=False):
    names = [name for name in names if name] or ['—']
    role, size, color = ('word', 54, GREEN) if brand else ('number', 40, INK)
    if len(names) == 1:
        c.text(center, 1122, names[0], size, color, role, 'c', 246)
        return
    # Fit the pair as a unit so that neither half can reach the score.
    a, b = names
    first = _fit(a, role, size, 210)[1].getlength(a)/2
    second = _fit(b, 'number', 40, 210)[1].getlength(b)/2
    scale = min(1, 210 / max(1, first + second))
    if scale*40 < 28:
        # Keep long initials readable without shrinking them into the score.
        c.text(center, 1091, a, size, color, role, 'c', 240)
        c.text(center, 1152, b, 40, INK, 'number', 'c', 240)
        return
    u, v = first*scale, second*scale
    x = center - (u+v+36)/2
    c.text(x, 1121, a, size, color, role, width=u)
    c.text(x+u+18, 1122, '/', 38, '#849089', 'slash', 'c')
    c.text(x+u+36, 1122, b, 40, INK, 'number', width=v)


def _score(c, plan, game, r):
    c.box(72, 948, 1008, 1224, 24, WHITE)
    if not r:
        return
    detail = f"第 {r['rally']:02d} 回合" if r['lead'] else game['mode']
    c.text(108, 1002, f"第 {r['no']:02d} 场", 40, INK, 'medium', width=276)
    c.text(972, 1002, detail, 38, MUTED, 'medium', 'r', 278)
    _team(c, 210, [plan['player'], game['partner']], True)
    _team(c, 870, game['opponents'])
    score = game['score']
    if score is None:
        c.text(540, 1002, '对阵', 36, MUTED, 'medium', 'c')
        c.text(540, 1122, 'VS', 76, MUTED, 'number', 'c')
        return
    c.text(540, 1002, '终场比分', 36, MUTED, 'medium', 'c')
    for x, value in zip((432, 648), score):
        won = value > min(score)
        c.box(x-84, 1056, x+84, 1188, 14, '#D5E9DE' if won else '#EEF1EE')
        digits = str(value)
        step = min(64, 144 / len(digits))
        for j, digit in enumerate(digits):
            c.text(x+(j-(len(digits)-1)/2)*step, 1123, digit, round(114*step/64),
                   GREEN if won else INK, 'number', 'c')
    for y in (1106, 1138):
        c.draw.ellipse([c.xy(534, y-6), c.xy(546, y+6)], '#6E7E75')


def _lead(c, plan, r):
    count = plan['picks']
    c.star(95, 1297, 23, RED)
    c.text(137, 1296, '多拍精选', 46, RED, 'bold')
    c.text(1008, 1297, f"{r['ix']:02d} / {count:02d}", 42, MUTED, 'regular', 'r')
    note = r['note'].strip()
    first, sep, last = note.partition('，')
    if not last:
        first = note or (f"双方共 {r['hits']} 拍" if r.get('hits') else '多拍相持')
        last = f"相持 {r['seconds']:.1f} 秒"
        sep = ''
    c.text(72, 1398, first+sep, 64, INK, 'serif', width=936)
    c.text(72, 1482, last, 64, INK, 'serif', width=936)
    for j, clip in enumerate(plan['rows'][:count]):
        x = 72 + 192*(j % 5)
        y = 1554 + 94*(j // 5) if count > 5 else 1608
        height = 80 if count > 5 else 120
        active = j+1 == r['ix']
        c.box(x, y, x+168, y+height, 14, '#FBF0EB' if active else '#FCFDFB',
              '#D9AA9F' if active else '#D6DED8')
        minutes, seconds = divmod(clip['begin']//FPS, 60)
        c.text(x+84, y+height/2, f'{minutes:02d}:{seconds:02d}', 42, RED if active else MUTED,
               'mono' if active else 'regular', 'c', 150)


def _board(c, game, r, longest):
    count, current = game['count'], r['rally']
    c.text(72, 1296, f'第 {current:02d} 回合', 54, GREEN, 'bold', width=354)
    if r['star']:
        w = c.text(1008, 1297, r['note'] or '精彩回合', 39, RED, 'medium', 'r', 558)
        c.star(974-w, 1298, 18, RED)
    else:
        c.text(1008, 1297, f'共 {count} 回合', 37, MUTED, 'book', 'r')

    # Fix the cell geometry for this film. Scroll only within the current match.
    cols = min(13, ceil(longest/4)) if longest < 100 else 10
    rows, visible = ceil(count/cols), min(4, ceil(longest/cols))
    start = max(0, min(rows-4, (current-1)//cols-1)) * cols
    dx, dy = 936/cols, 360/visible
    c.box(72, 1368, 1008, 1728, 18, WHITE)
    if current > start+1:
        # Draw the completed prefix through a rounded mask to preserve the outer corners.
        mask = Image.new('L', (1873, 721), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1872, 720), 36, fill=255)
        done, partial = divmod(current-1-start, cols)
        d = ImageDraw.Draw(mask)
        d.rectangle((round(partial*dx*2)+1, round(done*dy*2)+1, 1872, 720), fill=0)
        if done+1 < visible:
            d.rectangle((0, round((done+1)*dy*2)+1, 1872, 720), fill=0)
        c.image.paste('#E5EEE9', c.xy(72, 1368), mask)
    c.box(72, 1368, 1008, 1728, 18, None, '#CFD9D2')
    for j in range(1, cols):
        x = 72 + j*dx
        c.draw.line([c.xy(x, 1369), c.xy(x, 1727)], '#D2DED7', 4)
    for j in range(1, visible):
        y = 1368 + j*dy
        c.draw.line([c.xy(73, y), c.xy(1007, y)], '#D2DED7', 4)
    for i in range(start, min(count, start+4*cols)):
        x, y = 72+(i%cols+.5)*dx, 1368+((i-start)//cols+.5)*dy
        active, mark = current == i+1, i+1 in game['recap']
        rx, ry = dx/2-6, dy/2-6
        if active:
            c.box(x-rx, y-ry, x+rx, y+ry, 10, GREEN)
        ink = WHITE if active else '#66786E' if i+1 < current else '#35433C'
        c.text(x-(3 if mark else 0), y+(4 if mark else .5), f'{i+1:02d}',
               41 if cols <= 10 else 38, ink, 'mono' if active or mark else 'regular', 'c', dx-20)
        if mark:
            c.star(x+rx-11, y-ry+12, 9.5, WHITE if active else RED)


def _timeline(c, plan, active):
    stops = [0] + [g['offset'] for g in plan['games']] + [plan['total']]
    cuts = [round(t*W/plan['total']) for t in stops]
    centers = [max(32, min(W-32, (x+u)/2)) for x, u in zip(cuts, cuts[1:])]
    previous = -100
    for j, (x, u) in enumerate(zip(cuts, cuts[1:])):
        hot = j == active
        ink = GREEN if j else RED
        gap = min(2, (u-x)/5)
        c.draw.rectangle([c.xy(x+gap, 1836), c.xy(u-gap, 1847.5)],
                         ink if hot else '#9BC2B0' if j < active else '#D1D8D2')
        # Label narrow chapters only when the current label is safe.
        center = centers[j]
        if not hot and (center - previous < 56 or abs(center-centers[active]) < 56):
            continue
        previous = center
        if j == 0:
            c.star(center, 1794, 17, ink if hot else '#719986')
        else:
            c.text(center, 1794, f'{j:02d}', 40, GREEN if hot else '#5A7769' if j < active else '#717C75',
                   'mono' if hot else 'regular', 'c', 52)


def _lower(plan, row):
    c = _Canvas(TOP, H-TOP)
    game = plan['games'][row['no']-1] if row else None
    _score(c, plan, game, row)
    if row:
        if row['lead']:
            _lead(c, plan, row)
        else:
            _board(c, game, row, max(g['count'] for g in plan['games']))
        _timeline(c, plan, 0 if row['lead'] else row['no'])
    return c.finish()


def panel(plan, row):
    """Settled graphic, with room for the moving court and its progress bar."""
    im = Image.new('RGB', (W, H), PAPER)
    im.paste(header(plan))
    im.paste(_lower(plan, row), (0, TOP))
    return im


# Transition windows in the composited 60 fps frame. Fade each score to a blank
# card so that a score from the previous game never appears over the next court.
_REGIONS = {
    'card': (0, 936, W, 1236), 'grid': (0, 1360, W, 1740),
    'title': (0, 1248, W, 1356), 'rail': (0, 1760, W, 1854),
    'line1': (0, 1358, W, 1440), 'line2': (0, 1440, W, 1542),
    'times': (0, 1542, W, 1740), 'number': (0, 1248, 436, 1356),
    'note': (436, 1248, W, 1356),
}


def _ease(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def _mix(row, before, after, n, tail):
    def same_game(other):
        return other and not row['lead'] and not other['lead'] and row['no'] == other['no']

    same, continuing = same_game(before), same_game(after)
    change, leaving = before and not same, after and not continuing

    def gate(start, end):
        return min(_ease((n+1)/start) if change else 1, _ease((tail+1)/end) if leaving else 1)

    layers = {'card': (False, gate(9, 8))}
    if row['lead']:
        layers['line1'] = False, min(_ease((n+1)/15), _ease((tail+1)/6))
        layers['line2'] = False, min(_ease((n-4)/15), _ease((tail+1)/6))
        layers['title'] = False, gate(6, 6)
        if before and n < 9:
            layers['times'] = True, _ease((n+1)/9)
        elif after and not after['lead']:
            layers['times'] = False, _ease((tail+1)/6)
    else:
        layers['grid'] = (True, _ease((n+1)/9)) if same and n < 9 else (False, gate(7, 6))
        layers['number'] = False, min(_ease((n+1)/(5 if same else 7)), _ease((tail+1)/5) if after else 1)
        if row['star']:
            layers['note'] = False, min(_ease((n-1)/16), _ease((tail+1)/7) if after else 1)
        else:
            fade_in = _ease((n+1)/7) if not same or before['star'] else 1
            fade_out = _ease((tail+1)/5) if after and (not continuing or after['star']) else 1
            layers['note'] = False, min(fade_in, fade_out)
        if change:
            layers['rail'] = True, _ease((n+1)/9)
    return tuple((k, prior, round(alpha, 5)) for k, (prior, alpha) in layers.items() if alpha < 1)


def transitions(plan, row):
    """Yield (lower panel image, held frames) for a single rally."""
    rows, j = plan['rows'], row['ix'] - 1
    before = rows[j-1] if j else None
    after = rows[j+1] if j+1 < len(rows) else None
    count = row['end'] - row['begin']
    settled = _lower(plan, row)
    if count < 30:
        # Keep very short points readable instead of cutting during an entrance.
        yield settled, count
        return
    # The middle is stationary. Evaluate only the first 20 and last 10 frames.
    holds = []
    for n in [*range(20), *range(count-10, count)]:
        mix = _mix(row, before, after, n, count-1-n)
        duration = count-29 if n == 19 else 1
        if holds and holds[-1][0] == mix:
            holds[-1][1] += duration
        else:
            holds.append([mix, duration])
    sources = {}
    for mix, duration in holds:
        frame = settled.copy()
        for region, prior, alpha in mix:
            if prior not in sources:
                sources[prior] = _lower(plan, before if prior else None)
            x, y, u, v = _REGIONS[region]
            box = x, y-TOP, u, v-TOP
            frame.paste(Image.blend(sources[prior].crop(box), settled.crop(box), alpha), box)
        yield frame, duration

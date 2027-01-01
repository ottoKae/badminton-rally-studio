"""One text-free, two-ink illustration for the film opening and the share cover."""
from pathlib import Path

from PIL import Image, ImageDraw

from .graphics import font

GREEN, VERMILION = '#026139', '#AD2B18'


def _label(page, text, size, color, box, *, wordmark=False, right=False):
    """Fit the visible ink, including italic overhangs, inside the paper margin."""
    text = ' '.join(str(text).split())
    if not text:
        return
    x, y, w, h = box
    role = 'word' if wordmark and text.isascii() else 'serif'
    face = font(role, size*2)
    # Add weight and tighten the italic signature, keeping CJK spacing intact.
    signature = role == 'word'
    stroke = size//48 if signature else 0
    left, top, edge, bottom = face.getbbox(text, stroke_width=stroke)
    mask = Image.new('L', (edge-left, bottom-top))
    draw = ImageDraw.Draw(mask)
    pos = -left
    for run in (text if signature else (text,)):
        draw.text((round(pos), -top), run, 255, font=face, stroke_width=stroke)
        pos += face.getlength(run) - size*.105
    mask = mask.crop(mask.getbbox())
    width = mask.width * (1.025 if signature else 1)
    scale = min(.5, w/width, h/mask.height)
    mask = mask.resize((max(1, round(width*scale)), max(1, round(mask.height*scale))),
                       Image.Resampling.LANCZOS)
    if right:
        x += w - mask.width
    y += (h - mask.height)//2
    page.paste(color, (x, y, x+mask.width, y+mask.height), mask)


def cover(plan, height=1440):
    """The 3:4 poster is an exact centre crop of the 9:16 opening frame."""
    if height not in (1440, 1920):
        raise ValueError('Choose a 1440 px share cover or a 1920 px title frame')
    with Image.open(Path(__file__).with_name('shuttle.webp')) as art:
        page = art.convert('RGB').resize((1080, 1920), Image.Resampling.LANCZOS)
    _label(page, plan['player'], 414, GREEN, (49, 347, 658, 288), wordmark=True)
    _label(page, plan['issue'], 87, VERMILION, (738, 337, 294, 80), right=True)
    _label(page, '羽球日记', 130, VERMILION, (48, 666, 516, 124))
    _label(page, plan['title'], 40, GREEN, (49, 811, 583, 42))
    top = (1920 - height)//2
    return page.crop((0, top, 1080, top + height))

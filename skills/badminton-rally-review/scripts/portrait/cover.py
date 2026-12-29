"""Render the 3:4 poster as a single frame from the landscape edit and a title card."""
import subprocess as sp

from PIL import Image, ImageDraw

from .layout import S, bg, fg, lime, dim, face, clock


def pick_frame(plan):
    """Use a reviewed frame on the 60 fps clean-cut timeline, or the longest star."""
    frame = plan.get('cover_frame')
    if frame is None:
        mark = max(plan['stars'], key=lambda r: r['end'] - r['frame'])
        frame = (mark['frame'] + mark['end'] - 1) // 2
    if type(frame) is not int or not 0 <= frame < plan['main']:
        raise ValueError('cover_frame must be an integer frame inside the landscape edit')
    return frame


def _card(plan, path):
    canvas = Image.new('RGB', (1080*S, 1440*S), bg)
    d = ImageDraw.Draw(canvas)

    def line(points, color, width):
        d.line([(x*S, y*S) for x, y in points], fill=color, width=width*S, joint='curve')

    def text(x, y, value, size, color, anchor='l', width=950):
        while size > 32 and face(size).getlength(value) > width*S:
            size -= 2
        f = face(size)
        _, top, _, bottom = f.getbbox(value, anchor='ls')
        d.text((x*S, round(y*S-(top+bottom)/2)), value, font=f, fill=color, anchor=anchor+'s')
        return round(f.getlength(value)/S)

    # Perspective court lines behind the title. The actual shuttle comes from the video.
    for a, b in ((956,680),(994,722),(1230,1000),(1466,1278)):
        line([(a,0),(b,520)], '#254640', 4)
    for y in (102,144,326):
        line([(956-round(276*y/520),y),(1080,y)], '#254640', 4)
    line([(64,54),(64,96)], lime, 10)
    text(90,75,'羽毛球单打复盘' if plan.get('singles') else '羽毛球双打复盘',42,fg)
    text(1018,75,clock(plan['total']),42,dim,'r')
    n = text(54,226,str(plan['count']),178,lime,width=415)
    text(78+n,249,'个回合',91,lime)
    headline = '输在哪一拍？' if plan.get('issues') else '关键在哪一拍？'
    text(52,405,headline,138,fg)
    d.rectangle((0,1320*S,1080*S,1440*S),fill=lime)
    for x, label in zip((187,529,879), ('球路追踪','逐分解说','0.5× 慢放')):
        text(x,1378,label,48,bg,'m',325)
    for x in (357,700):
        line([(x+8,1358),(x-8,1398)],bg,4)
    canvas.resize((1080,1440),Image.Resampling.LANCZOS).save(path)


def render(source, plan, directory):
    frame = pick_frame(plan)
    card = directory/'cover-card.png'
    result = directory/'cover.jpg'
    _card(plan, card)
    # Center-crop only the poster window. Do not clip the upper trajectory.
    sp.run(['ffmpeg','-nostdin','-v','error','-y','-ss',f'{frame/60:.8f}',
            '-i',str(source),'-i',str(card),'-filter_complex',
            '[0:v]crop=1296:960:312:0,scale=1080:800:flags=lanczos,setsar=1[game];'
            '[1:v][game]overlay=0:520:format=yuv444,format=yuvj444p',
            '-frames:v','1','-q:v','2','-map_metadata','-1','-map_chapters','-1',str(result)],
           check=True)
    validate(result)
    return result


def validate(path):
    with Image.open(path) as image:
        if image.size != (1080,1440) or image.format != 'JPEG':
            raise ValueError('Expected a 1080 × 1440 JPEG cover')
        image.load()

"""Full-bleed phone composition. Keep text inside the centre crop of a 20:9 display."""
import json
import math
from PIL import Image, ImageDraw
from .layout import S, W, H, COLORS, TRACK_H, face, coords, wrap, clock

TOP = 776
TRACK = H - TRACK_H
GREEN, PAPER, MINT = '#0c2926', '#f5faf8', '#a4c4bc'
LIME, GOLD, LINE = '#dcfa75', '#ffce68', '#34534d'
LIGHT, INK, PALE = '#eff5e9', '#155c48', '#bfd4c8'
LEFT, RIGHT = 144, 936
WIDTH = RIGHT - LEFT


def footer(plan):
    return 1708 if plan['layout'] == 'phone-channels' else 1792


def grid(plan):
    channels = plan['layout'] == 'phone-channels'
    return dict(x=LEFT,y=1253 if channels else 1298,dx=80,dy=72 if channels else 80,
                gap=10,columns=10,page=40)


def centres(count):
    return [540 + (k - (count-1)/2) * 202 for k in range(count)]


class Artwork:
    def __init__(self, plan):
        self.plan = plan
        self.channels = plan['layout'] == 'phone-channels'
        self.bottom = footer(plan)
        self.log = []
        self.shortened = []

    def line(self, y, color=LINE, left=LEFT, right=RIGHT):
        self.draw.line(coords(left, y, right, y), color, width=2*S)

    def text(self, x, y, value, size, color=PAPER, bold=False, align='l', width=WIDTH):
        value = ' '.join(str(value).split())
        if not value:
            return
        font = face(size, bold)
        while font.getlength(value) > width*S and size > 30:
            size -= 1
            font = face(size, bold)
        if font.getlength(value) > width*S:
            original = value
            while value and font.getlength(value+'…') > width*S:
                value = value[:-1]
            value = value.rstrip('，。、；： ')+'…'
            self.shortened.append([self.name, original, value])
        _, u, _, v = font.getbbox(value, anchor='ls')
        pt = (round(x*S), round(y*S-(u+v)/2))
        box = self.draw.textbbox(pt, value, font=font, anchor=align+'s')
        a, b, c, d = [round(t/S, 2) for t in box]
        if a < LEFT-2 or c > RIGHT+2 or b <= self.start_y or d >= self.end_y:
            raise ValueError(f'Text out of bounds: {self.name} {value} {box}')
        self.log.append([self.name, value, size, color, [a,b,c,d]])
        self.draw.text(pt, value, font=font, anchor=align+'s', fill=color)

    def block(self, y, content, size, step, lines=2, color=PAPER, bold=False,
              x=LEFT, width=WIDTH, center=False):
        for z in range(size, 29, -1):
            parts = wrap(content, z, bold, width)
            # Prefer a slightly smaller font to breaking off a one-character last line.
            orphan = any(len(s.strip('。，！？、；： ')) < 3 for s in parts[1:])
            if len(parts) <= lines and (not orphan or z == 30):
                break
        if len(parts) > lines:
            parts = parts[:lines-1]+[''.join(parts[lines-1:])]
        if center:
            y -= step*(len(parts)-1)/2
        for j, value in enumerate(parts):
            self.text(x, y+j*step, value, z, color, bold, width=width)

    def star(self, x, y, r, color):
        points = []
        for j in range(10):
            angle = math.pi*j/5
            radius = r*(.46 if j%2 else 1)
            points.append(coords(x+math.sin(angle)*radius, y-math.cos(angle)*radius))
        self.draw.polygon(points, color)

    def legend(self, p):
        y = self.bottom
        self.start_y, self.end_y = y, TRACK
        self.draw.rectangle(coords(0,y,W,H), GREEN)
        self.line(y)
        sections = self.plan['sections']
        for x, seg in zip(centres(len(sections)), sections):
            name = seg['title']
            active = seg['frame'] <= p['start'] < seg['end']
            ink = COLORS[name]
            label = ink if active else MINT
            if self.channels:
                self.draw.ellipse(coords(x-56,y+46,x-40,y+62), ink)
                self.text(x+12,y+54,name,38,label,True,'m',126)
                self.text(x,y+122,clock(seg['frame']),38,ink if active else PAPER,active,'m',176)
            else:
                self.draw.ellipse(coords(x-87,y+45,x-73,y+59), ink)
                self.text(x+11,y+52,name+' '+clock(seg['frame']),33,label,True,'m',163)

    def main(self, p):
        t, data, up = self.text, self.plan, self.channels
        i, count = p['number'], data['count']
        marks = {s['number']:s for s in data['stars']}
        teams = {'A':'A 队发球','B':'B 队发球'} if data['neutral'] else {'A':'对方发球','B':'我方发球'}
        serv = teams.get(p['server'], '发球未定')
        y = 856 if up else 868
        t(LEFT,y,f'第 {i:02d} 回合',72,LIME,True,width=420)
        t(RIGHT,y+5,f"{serv}  ·  {p['seconds']:.1f} 秒",38,PAPER,True,'r',360)
        t(LEFT,y+87,data['identity'],36,MINT)
        self.block(1030 if up else 1052,p['sentence'],49,66 if up else 72)
        self.line(1158 if up else 1194)
        y = 1208 if up else 1248
        cells = grid(data)
        page = cells['page']
        first = (i-1)//page*page+1
        stop = min(count,first+page-1)
        t(LEFT,y,'回合进度',37,MINT,True)
        self.star(336,y,17,GOLD)
        t(366,y,'精彩回合',33,GOLD,True)
        if count>page:
            t(627,y,f'{first:02d}–{stop:02d}',30,MINT,True,'m',176)
        t(RIGHT,y,f'{i:02d} / {count}',36,MINT,True,'r',210)
        # Leave the last row incomplete when there are fewer than forty rallies.
        h = cells['dy']-cells['gap']
        for n in range(first,stop+1):
            row,col = divmod(n-first,cells['columns'])
            x = cells['x']+col*cells['dx']
            y = cells['y']+row*cells['dy']
            selected, marked = n==i, n in marks
            fill = LIME if selected else '#303d30' if marked else None
            edge = LIME if selected else GOLD if marked else '#4b6c67'
            ink = GREEN if selected else GOLD if marked else PAPER
            self.draw.rounded_rectangle(coords(x,y,x+72,y+h),10*S,fill,edge,(3 if marked else 2)*S)
            t(x+36,y+h/2+(5 if marked else 0),f'{n:02d}',35,ink,True,'m',65)
            if marked:
                self.star(x+60,y+11,8,ink)
        y = 1583 if up else 1664
        for k,(x,s) in enumerate(zip(centres(len(marks)),data['stars'])):
            if k:
                self.draw.line(coords(x-101,y-18,x-101,y+79),LINE,width=2*S)
            selected = s['number']==i
            color = LIME if selected else GOLD
            self.star(x-33,y,17,color)
            t(x-4,y,f"{s['number']:02d}",39,color,True,width=110)
            t(x,y+60,clock(s['frame']),39,LIME if selected else PAPER,selected,'m',178)

    def overview(self, p):
        data, t = self.plan, self.text
        y = 852
        t(LEFT,y,'0.5 倍慢放' if p['typ']=='study' else '实战回放',38,MINT,True)
        t(RIGHT,y,f"第 {p['number']:02d} 回合",38,PAPER,True,'r',370)
        t(LEFT,927,data['identity'],36,MINT)
        if p['typ']=='priority':
            title = 'B 队失分复盘' if data['neutral'] else '失分问题与优先级'
            t(LEFT,1030,title,60,LIME,True)
            for x,s in [(LEFT,'优先级'),(274,'问题'),(740,'典型回合')]:
                t(x,1138,s,32,MINT,True)
            self.line(1180)
            for j,item in enumerate(data['issues']):
                y = 1234 + (104 if self.channels else 118)*j
                active = j==p['active']
                c = LIME if active else PAPER
                t(192,y,item['level'],39,c,True,'m',100)
                t(274,y,item['title'],37,c,active,width=406)
                t(818,y,'第 '+'、'.join(map(str,sorted(item['ids'][:3])))+' 分',33,c,active,'m',232)
                self.line(y+(50 if self.channels else 58))
            t(LEFT,self.bottom-52,'高亮行对应上方回放。',34,MINT)
        elif p['typ']=='focus':
            f = data['focus']
            t(LEFT,1030,f['title'],58,LIME,True)
            self.block(1134,f['text'],44,58,lines=3)
            y = 1310 if self.channels else 1330
            self.line(y)
            w = WIDTH/len(p['ids'])
            for j,n in enumerate(p['ids']):
                x = LEFT+w*(j+.5)
                active = n==p['number']
                t(x,y+58,f'第 {n} 分',44,LIME if active else PAPER,True,'m',w-18)
                t(x,y+119,f.get('label') or ('正在回放' if active else '实战对照'),
                  34,LIME if active else MINT,False,'m',w-18)
            self.line(y+174)
            self.block((self.bottom+y+174)/2,f.get('tip',''),45,60,3,LIME,True,center=True)
        else:
            t(LEFT,1024,p['title'],60,LIME,True)
            self.block(1123,p['body'],44,62)
            self.line(1240)
            steps = p['steps']
            delta = (self.bottom-1355)/len(steps)
            for j,(name,detail) in enumerate(steps):
                y = 1245+delta*(j+.5)
                active = j==p['active']
                c = LIME if active else MINT
                self.draw.ellipse(coords(LEFT,y-9,LEFT+18,y+9),c if active else GREEN,c,width=3*S)
                t(183,y,name,38,c,True,width=176)
                self.block(y,detail,36,40,2,PAPER if active else MINT,active,382,554,True)
            self.block(self.bottom-57,p['note'],33,41,2,MINT,center=True)

    def summary(self):
        data, t = self.plan, self.text
        score = data['score']
        t(LEFT,955,'本场小结',72,INK,True)
        t(RIGHT,959,f"{data['count']} 个回合",40,INK,True,'r',330)
        t(LEFT,1044,data['identity'],36,GREEN)
        self.line(1100,PALE)
        if data.get('score_off'):
            for j,(num,name) in enumerate(zip(data['observations'],['球种','选拍','慢放'])):
                x = LEFT+264*j
                t(x+74,1180,num,86,INK if j==0 else GREEN,True,'m',141)
                t(x+158,1193,name,37,GREEN,True,width=105)
            note,detail = data['study_notes']
        else:
            names = ('B 队','A 队','未判') if data['neutral'] else ('得分','失分','未判')
            for j,(key,name) in enumerate(zip(('B','A','?'),names)):
                x = LEFT+264*j
                t(x+74,1180,score.get(key,0),86,INK if j==0 else GREEN,True,'m',141)
                t(x+158,1193,name,37,GREEN,True,width=105)
            note = '部分回合根据下一分发球方推定胜负。' if data['inferred'] else '只统计有依据的胜负，存疑回合单列。'
            if score.get('LET'):
                note = f"重发 {score['LET']} 次，未计入得失分。"
            doubt = data['uncertain']
            detail = '按开局位置区分两队，换边后沿用原代号。' if data['neutral'] else '得失分按队伍统计，不能直接归因于个人。'
            if 0 < len(doubt) <= 4:
                detail = '第 '+'、'.join(map(str,doubt))+' 分未判。'
        t(LEFT,1274,note,36,GREEN)
        t(LEFT,1330,detail,36,GREEN)
        self.line(1380,PALE)
        zones = data['zones']
        total = sum(zones.values())
        if total and data.get('receiver_map'):
            maps = [('A 队接球区' if data['neutral'] else '对手接球区',data['receiver_map'])]
            if sum(data.get('origin_map') or []):
                maps.insert(0,('B 队击球区' if data['neutral'] else '本人击球区',data['origin_map']))
            for j,(title,values) in enumerate(maps):
                x = LEFT+j*408
                t(x,1430,title,35,INK,True,width=226)
                t(x+381,1430,f'{sum(values)} 拍',32,GREEN,True,'r',137)
                for k,num in enumerate(values):
                    row,col = divmod(k,3)
                    xx,yy=x+128*col,1468+57*row
                    bg = INK if num==max(values) else '#89bea5' if num else '#d9e8da'
                    self.draw.rectangle(coords(xx,yy,xx+123,yy+52),bg)
                    t(xx+62,yy+26,num,35,PAPER if bg==INK else GREEN,True,'m',113)
            if len(maps)==1:
                for k,label in enumerate(('左侧','中路','右侧')):
                    y = 1494+57*k
                    t(LEFT+454,y,label,36,GREEN,True)
                    t(RIGHT-15,y,f'{zones[label[0]]} 拍',36,INK,True,'r',179)
            t(LEFT,self.bottom-40,'上排为网前，下排为后场。左右按画面方向。',32,'#325d51')
            return
        t(LEFT,1433,'B 队击球后，A 队在哪里接球？' if data['neutral'] else '你击球后，对手在哪里接球？',42,INK,True,width=630)
        if not total:
            self.block(1548,'没有足够的击球与接球画面可供核对。\n本场不推断接球区分布。',38,61,color=GREEN)
            return
        t(RIGHT,1433,f'{total} 拍',37,INK,True,'r',148)
        for j,label in enumerate(('左侧','中路','右侧')):
            num = zones.get(label[0],0)
            y = 1497+j*(57 if self.channels else 72)
            t(LEFT,y,label,35,GREEN,True)
            self.draw.rectangle(coords(261,y-11,772,y+11),'#d1e1d5')
            color = INK if num==max(zones.values()) else '#668b7e'
            if num:
                self.draw.rectangle(coords(261,y-11,261+511*num/max(zones.values()),y+11),color)
            t(RIGHT,y,f'{num} 拍',36,GREEN,True,'r',148)
        t(LEFT,self.bottom-40,'方向按视频画面划分。统计接球区，不推算落地点。',32,'#325d51')

    def closing(self, image, folder):
        self.name = 'closing.png'
        self.start_y = self.bottom-TOP
        sheet = Image.new('RGB',coords(W,self.bottom),LIGHT)
        sheet.paste(image.crop(coords(0,TOP,W,self.bottom)),(0,0))
        self.draw = ImageDraw.Draw(sheet)
        y = self.start_y+32
        self.draw.rounded_rectangle(coords(106,y,974,y+554),30*S,GREEN)
        f = self.plan['focus'] or {}
        t = self.text
        if f.get('tip') and f.get('ids'):
            t(LEFT,y+80,'下场练习',42,LIME,True)
            ids = '、'.join(str(i) for i in f['ids'][:3])
            t(RIGHT,y+80,f'回看第 {ids} 分',35,MINT,True,'r',450)
            self.line(y+148)
            t(LEFT,y+237,f['title'].rstrip('。'),58,PAPER,True)
            self.block(y+338,f['tip'],44,67,3,MINT)
        else:
            t(LEFT,y+80,'精彩回合',42,LIME,True)
            self.line(y+148)
            for j,m in enumerate(self.plan['stars']):
                x = LEFT+j%2*408
                row = y+233+j//2*165
                self.star(x+16,row,16,GOLD)
                t(x+45,row,f"第 {m['number']} 分   {clock(m['frame'])}",36,PAPER,True,width=330)
                t(x+45,row+59,m['title'],34,MINT,width=330)
        sheet.resize((W,self.bottom),Image.Resampling.LANCZOS).save(folder/self.name,compress_level=1)

    def panel(self, p, folder):
        self.name = p['pic']
        self.start_y, self.end_y = TOP, self.bottom
        image = Image.new('RGB',coords(W,H),LIGHT if p['typ']=='summary' else GREEN)
        self.draw = ImageDraw.Draw(image)
        if p['typ']=='main':
            self.main(p)
        elif p['typ']=='summary':
            self.summary()
            self.closing(image,folder)
            self.name = p['pic']
            self.draw = ImageDraw.Draw(image)
        else:
            self.overview(p)
        self.legend(p)
        image.crop(coords(0,TOP,W,H)).resize((W,H-TOP),Image.Resampling.LANCZOS).save(folder/self.name,compress_level=1)


def render(plan, directory):
    art = Artwork(plan)
    (directory/'assets').mkdir(exist_ok=True)
    with (directory/'slides.ffconcat').open('w',encoding='utf8') as f:
        f.write('ffconcat version 1.0\n')
        for panel in plan['panels']:
            art.panel(panel,directory)
            f.write("file "+panel['pic']+"\noption framerate 60\nduration %.8f\n"%((panel['end']-panel['start'])/60))
        f.write('file '+plan['panels'][-1]['pic']+'\noption framerate 60\n')
    for name,value in [('layout.json',art.log),('shortened.json',art.shortened)]:
        (directory/name).write_text(json.dumps(value,ensure_ascii=False),encoding='utf8')
    if art.shortened:
        raise ValueError('Shortened phone captions. See shortened.json')
    shade = Image.new('RGBA',(W,260))
    draw = ImageDraw.Draw(shade)
    for y in range(260):
        alpha = round(220*max(0,1-(y/260)**1.3)**1.4)
        draw.line((0,y,W-1,y),fill=(6,26,25,alpha))
    shade.save(directory/'shade.png')
    feather = Image.new('L',(W,56))
    draw = ImageDraw.Draw(feather)
    for y in range(56):
        draw.line((0,y,W-1,y),fill=round(y*255/55))
    feather.save(directory/'feather.png')

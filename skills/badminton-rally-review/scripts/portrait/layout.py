"""Draw the phone scoreboard, replay annotations and recap as timed PNG panels."""
from functools import lru_cache
import json
import math
from PIL import Image, ImageDraw, ImageFont

S=2; W=1080;H=1920;TOP=616
bg='#102c2a';fg='#f5fbf8';lime='#dbf871';dim='#add1c9';edge='#4b6c67';line='#375954'
alt='#eff5e9';act='#155c48'
gold='#ffcf68'
FOOTER=1752
TRACK_Y=1836
TRACK_H=24
COLORS={'球路':lime,'分析':'#56dacc','慢放':'#c0acff','总结':'#ffad85'}
records=[]

def lift(plan):
    # No layout key means an older archive. Its original artwork must still verify.
    return {'classic': 0, 'channels': 220}[plan.get('layout', 'classic')]

def is_phone(plan):
    return plan.get('layout') in ('phone', 'phone-channels')

def panel_top(plan):
    if is_phone(plan):
        from . import phone
        return phone.TOP
    return TOP

def footer_top(plan):
    if is_phone(plan):
        from . import phone
        return phone.footer(plan)
    return FOOTER - lift(plan)

def track_y(plan):
    if is_phone(plan):
        return H - TRACK_H
    return TRACK_Y - lift(plan)

def _y(y):
    # Compress the spaces between rows, keeping type and strokes at native size.
    # The recap card and chapter legend move as two rigid groups.
    if pic == 'closing.png' or y >= FOOTER:
        return y - shift
    return y - shift * (y - TOP) / (FOOTER - TOP)


@lru_cache(maxsize=20)
def face(size,b=True):
    try:
        f=ImageFont.truetype('C:/Windows/Fonts/NotoSansSC-VF.ttf',size*S)
        f.set_variation_by_axes([810 if b else 520])
    except (OSError,AttributeError):
        f=ImageFont.truetype('msyhbd.ttc' if b else 'msyh.ttc',size*S)
    return f
def coords(*v):return tuple(round(e*S) for e in v)
def box(a,b,c,e,fill=None,outline=None,w=2,r=0):
    g.rounded_rectangle(coords(a,_y(b),c,_y(e)),r*S,fill,outline,width=w*S)
def rect(a,b,c,e,fill):
    g.rectangle(coords(a,_y(b),c,_y(e)),fill)
def rule(y,color=line,a=54,b=1026,w=2):rect(a,y,b,y+w-.5,color)
def ln(points,col,w=3):g.line([coords(x,_y(y)) for x,y in points],fill=col,width=round(w*S),joint='curve')
def circle(x,y,r,col,stroke=0):
    y = _y(y)
    g.ellipse(coords(x-r,y-r,x+r,y+r),fill=None if stroke else col,outline=col,width=round(stroke*S))

def fit(s,size,b,width):
    s=' '.join(str(s).split())
    f=face(size,b)
    while size>30 and f.getlength(s)>width*S:
        size=max(30,size-4)
        f=face(size,b)
    if f.getlength(s)>width*S:
        original=s
        while s and f.getlength(s+'…')>width*S:
            s=s[:-1]
        s=s.rstrip('，。、；： ' )+'…'
        overflow.append([pic,original,s])
    return s,size

def t(x,y,s,size=40,col=fg,b=False,anchor='l',limit=972):
    if not s:return
    s,size=fit(s,size,b,limit)
    if not s:return
    f=face(size,b)
    xx=round(x*S)
    _,upper,_,lower=f.getbbox(s,anchor='ls')
    yy=round(_y(y)*S-(upper+lower)/2)
    aa=anchor+'s'
    l,u,r,v=g.textbbox((xx,yy),s,font=f,anchor=aa)
    if l<24*S or r>(W-24)*S or u<=TOP*S or v>=(TRACK_Y-shift)*S:
        raise ValueError(f'Outside phone safe area: {pic} {s}')
    records.append((pic,s,size,col,[round(k/S,2) for k in (l,u,r,v)]))
    g.text((xx,yy),s,fill=col,font=f,anchor=aa)

def wrap(text,size,b,width=969):
    f=face(size,b)
    result=[]
    for para in str(text).splitlines():
        line=''
        for char in para.strip():
            if f.getlength(line+char)>width*S:
                best=max((j+1 for j,c in enumerate(line) if c in '，。！？、；：' and j>=len(line)*.53), default=len(line))
                if char in '，。！？、；：）' and best==len(line): best-=1
                if line[:best].rstrip().endswith(('A','B')): best=len(line[:best].rstrip())-1
                result.append(line[:best].strip())
                line=line[best:].lstrip()
            line+=char
        if line.strip():result.append(line.strip())
    return result

def block(y,text,size=48,col=fg,b=False,lines=2,step=72,center=False):
    if not text:return
    for font in dict.fromkeys([size,min(44,size),min(40,size),min(36,size),32]):
        parts=wrap(text,font,b)
        # A short final word reads better on the preceding line. Preserve authored breaks.
        orphan=(len(parts)>1 and '\n' not in text and len(parts[-1].strip('。！？，、 '))<4)
        if len(parts)<=lines and (not orphan or font<=36):break
    if len(parts)>lines:
        parts=parts[:lines-1]+[''.join(parts[lines-1:])]
    if center:y-=step*(len(parts)-1)/2
    for k,s in enumerate(parts): t(54,y+k*step,s,font,col,b)
def shuttle(x,y,col):
    def p(a,b):return (x+.82*a+.57*b,y+.57*a-.82*b)
    # cork and flared feathers
    circle(*p(0,-13),7.9,col)
    ln([p(-8,-6),p(8,-6)],col,3.2)
    ln([p(-7,-3),p(-16,20),p(-6,18),p(0,22),p(6,18),p(16,20),p(7,-3),p(-7,-3)],col,2.8)
    for a in [-6,6]:ln([p(a,18),p(a*.42,-2)],col,2.4)
def watch(x,y):
    circle(x,y+2,15,dim,3)
    ln([(x-6,y-19),(x+6,y-19)],dim,3)
    ln([(x,y-17),(x,y-13)],dim,3)
    ln([(x+11,y-10),(x+14,y-14)],dim,3)
    ln([(x,y-7),(x,y+2),(x+7,y+5)],dim,2.8)
def tag(left,w,title,sel=False,ico=None):
    box(left,657,left+w,737,lime if sel else None,None if sel else edge,2,16)
    if ico=='shuttle': shuttle(left+43,697,bg)
    if ico=='watch':watch(left+38,697)
    t(left+w/2+(26 if ico else 0),697,title,34,bg if sel else fg,True,'m',w-23)

def common(p):
    tag(54,216,'球路版',True,'shuttle')
    if p['typ']=='main':
        teams={'A':'A 队发球','B':'B 队发球'} if data['neutral'] else {'A':'对方发球','B':'我方发球'}
        tag(288,195,teams.get(p['server'],'发球未定'))
        tag(501,220,f"{p['seconds']:.1f} 秒",False,'watch')
        t(1026,697,'双打复盘',34,dim,True,'r',250)
    else:
        tag(288,202,'0.5 倍慢放' if p['typ']=='study' else '实战回放')
        t(1026,697,f"第 {p['number']:02d} 回合",40,dim,True,'r',475)
    block(812,data['identity'],40,dim,step=49,center=True)

def star(x,y,r,col):
    y = _y(y)
    points=[]
    for i in range(10):
        a=math.pi*i/5
        d=r if i%2==0 else r*.46
        points.append(coords(x+d*math.sin(a),y-d*math.cos(a)))
    g.polygon(points,fill=col)

def clock(frame):
    # Round down to leave the service motion intact when scrubbing by hand.
    m,s=divmod(frame//60,60)
    return f'{m:02d}:{s:02d}'

def slots(n):
    return [(round(54+990*k/n),round(36+990*(k+1)/n)) for k in range(n)]

def footer(p):
    rect(0,FOOTER,W,H+shift,bg)
    rule(FOOTER)
    for seg,(a,b) in zip(data['sections'],slots(len(data['sections']))):
        active=seg['frame']<=p['start']<seg['end']
        color=COLORS[seg['title']]
        x=(a+b)/2
        circle(x-96,1794,9,color)
        t(x-10,1794,seg['title'],35,color if active else fg,True,'r',88)
        t(x+4,1795,clock(seg['frame']),32,color if active else dim,active,'l',106)

def main(p):
    i,n=p['number'],data['count']
    marks={m['number']:m for m in data['stars']}
    t(54,930,f'第 {i:02d} 回合',78,lime,True)
    if i in marks:
        s=marks[i]['title']
        t(1026,935,s,42,gold,True,'r',410)
    block(1050,p['sentence'],step=73)
    rule(1191)
    start=(i-1)//40*40+1
    end=min(start+39,n)
    title='回合进度' if n<=40 else f'回合进度  ·  {start:02d}–{end:02d}'
    t(54,1246,title,40,dim,True,limit=500)
    star(274 if n<=40 else 581,1246,19,gold)
    t(305 if n<=40 else 612,1246,'精彩回合',32,gold,True)
    t(1026,1246,f'{i:02d}  /  {n}',40,dim,True,'r',244)
    for number in range(start,end+1):
        r,j=divmod(number-start,10)
        x=54+j*98.4;y=1300+r*90
        active=number==i
        marked=number in marks
        box(x,y,x+86.4,y+78,lime if active else '#303d30' if marked else None,
            None if active else gold if marked else edge,3 if marked else 2,12)
        t(x+43.2,y+(43 if marked else 39),f'{number:02d}',39,bg if active else gold if marked else fg,True,'m',80)
        if marked:star(x+71,y+(17 if shift else 14),9 if shift else 10,bg if active else gold)
    for m,(a,b) in zip(data['stars'],slots(len(marks))):
        x=(a+b)/2
        sel=m['number']==i
        star(x-86,1709,17,gold)
        t(x-56,1708,f"{m['number']:02d}",36,gold,True,limit=75)
        t(x+99,1708,clock(m['frame']),34,lime if sel else fg,sel,'r',112)
    rule(1752)

def priority(p):
    issues=data['issues']
    title='B 队失分复盘' if data['neutral'] else '失分问题与优先级'
    t(54,947,title,78,lime,True)
    for x,cap,align in [(130,'优先级','m'),(248,'问题','l'),(902,'典型回合','m')]:
        t(x,1082,cap,34,dim,True,align)
    rule(1140)
    for k,issue in enumerate(issues):
        ids=issue['ids']
        examples='第 '+'、'.join(map(str,ids[:3]))+' 分'
        y=1200+k*126; chosen=p['active']==k; cc=lime if chosen else fg
        if chosen:rect(54,y-32,60,y+32,lime)
        t(130,y,issue['level'],48,cc,True,'m',130)
        t(248,y,issue['title'],40,cc,chosen,'l',482)
        t(902,y,examples,34,cc,chosen,'m',270)
        rule(y+61)
    t(54,1702,'高亮行对应上方回放。',34,dim)

def focus(p):
    f=data['focus']
    t(54,946,f['title'],78,lime,True)
    block(1056,f['text'],48,lines=3,step=62)
    rule(1240)
    width=972/len(p['ids'])
    for k,n in enumerate(p['ids']):
        x=54+(k+.5)*width
        active=n==p['number']
        t(x,1340,f'第 {n} 分',48,lime if active else fg,True,'m',width-24)
        t(x,1422,f.get('label') or ('正在回放' if active else '实战对照'),40,
          lime if active else dim,False,'m',width-24)
        if k:tline=x-width/2;rect(tline-1,1305,tline+1,1451,line)
    rule(1517)
    block(1572,f.get('tip',''),48,lime,True,lines=3,step=61)

def study(p):
    t(54,947,p['title'],78,lime,True)
    block(1083,p['body'],step=75)
    rule(1240)
    step=132 if len(p['steps'])<=3 else 92
    for j,(key,txt) in enumerate(p['steps']):
        y=1317+step*j
        chosen=j==p['active'];cc=lime if chosen else dim
        if j<len(p['steps'])-1:rect(72,y+20,74,y+step-20,edge)
        circle(73,y,12,cc,0 if chosen else 3)
        t(119,y,key,40,cc,True,limit=195)
        details=wrap(txt,36,chosen,690)
        if len(details)>1:
            t(334,y-22,details[0],36,fg if chosen else dim,chosen,limit=692)
            t(334,y+22,''.join(details[1:]),36,fg if chosen else dim,chosen,limit=692)
        else:
            t(334,y,txt,40,fg if chosen else dim,chosen,limit=692)
    block(1701,p['note'],34,dim,step=43,center=True)

def summary(p):
    t(54,725,'本场小结',78,act,True)
    t(1026,725,f"{data['count']} 个回合",40,act,True,'r',455)
    block(833,data['identity'],40,bg,step=49,center=True)
    rule(904,'#c1d7c9')
    score=data['score'];neutral=data['neutral']
    names=('B 队','A 队','未判') if neutral else ('得分','失分','未判')
    for k,(key,title) in enumerate(zip(('B','A','?'),names)):
        x=54+k*346
        t(x+65,1020,str(score.get(key,0)),106,act if k==0 else bg,True,'m',146)
        t(x+160,1040,title,48,bg,True,limit=124)
        if k!=2:rect(x+302,965,x+304,1076,'#bed4c7')
    note='部分回合根据下一分发球方推定胜负。' if data['inferred'] else '只统计有依据的胜负，存疑回合单列。'
    if score.get('LET'): note=f"重发 {score['LET']} 次，未计入得失分。"
    doubt=data['uncertain']
    if 0<len(doubt)<=4:
        detail='第 '+'、'.join(map(str,doubt))+' 分未判。'
    else:
        detail='按开局位置区分两队，换边后沿用原代号。' if neutral else '得失分按队伍统计，不能直接归因于个人。'
    t(54,1150,note,40,bg)
    t(54,1220,detail,40,bg)
    rule(1288,'#c1d7c9')
    zones=data['zones'];total=sum(zones.values())
    t(54,1366,'B 队击球后，A 队在哪里接球？' if neutral else '你击球后，对手在哪里接球？',48,act,True,limit=820)
    if total:
        t(1026,1366,f'{total} 拍',40,act,True,'r',140)
        for k,s in enumerate(('左侧','中路','右侧')):
            num=zones.get(s[0],0)
            y=1458+k*81
            t(54,y,s,40,bg,True)
            rect(198,y-13,839,y+13,'#d1e1d5')
            if num:rect(198,y-13,198+641*num/max(zones.values()),y+13,act if num==max(zones.values()) else '#668b7e')
            t(1026,y,str(num)+' 拍',40,act if num==max(zones.values()) else bg,True,'r',160)
        t(54,1704,'方向按视频画面划分。统计接球区，不推算落地点。',34,'#325d51')
    else:
        block(1500,'没有足够的击球与接球画面可供核对。\n本场不推断接球区分布。',40,bg)

def closing(im,directory):
    # Reuse the exact summary pixels. Only the lower, newly revealed area changes.
    global g,pic
    pic='closing.png'
    bottom=FOOTER-shift
    sheet=Image.new('RGB',(W*S,bottom*S),alt)
    sheet.paste(im.crop(coords(0,TOP,W,bottom)),(0,0))
    g=ImageDraw.Draw(sheet)
    box(54,1160,1026,1698,bg,r=32)
    shuttle(114,1237,lime)
    f=data['focus'] or {}
    if f.get('tip') and f.get('ids'):
        t(162,1236,'下场练习',40,lime,True,limit=300)
        ids='、'.join(str(i) for i in f['ids'][:3])
        t(972,1236,f'回看第 {ids} 分',34,dim,True,'r',490)
        rule(1306,line,108,972)
        t(108,1392,f['title'].rstrip('。'),58,fg,True,limit=864)
        for size in (44,40,36,32):
            parts=wrap(f['tip'],size,False,864)
            if len(parts)<=3:break
        if len(parts)>3:parts=parts[:2]+[''.join(parts[2:])]
        for j,s in enumerate(parts):
            t(108,1500+j*65,s,size,dim,limit=864)
    else:
        t(162,1236,'精彩回合',40,lime,True)
        rule(1306,line,108,972)
        for i,m in enumerate(data['stars']):
            x=108+i%2*447
            y=1396+i//2*155
            star(x+17,y,17,gold)
            t(x+49,y,f"第 {m['number']} 分   {clock(m['frame'])}",38,fg,True,limit=360)
            t(x+49,y+60,m['title'],36,dim,limit=360)
    sheet.resize((W,bottom),Image.Resampling.LANCZOS).save(directory/pic,compress_level=1)

def render(plan,directory):
    global g,pic,data,overflow,shift
    if is_phone(plan):
        from . import phone
        return phone.render(plan, directory)
    shift = lift(plan)
    overflow=[];records.clear();data=plan
    (directory/'assets').mkdir(exist_ok=True)
    panels=plan['panels']
    with (directory/'slides.ffconcat').open('w',encoding='utf8') as f:
        f.write('ffconcat version 1.0\n')
        for p in panels:
            pic=p['pic']
            im=Image.new('RGB',(W*S,H*S),alt if p['typ']=='summary' else bg)
            g=ImageDraw.Draw(im)
            if p['typ']!='summary':common(p)
            {'main':main,'priority':priority,'study':study,'focus':focus,'summary':summary}[p['typ']](p)
            footer(p)
            if p['typ']=='summary':
                closing(im,directory)
                pic=p['pic']
            im=im.crop((0,TOP*S,W*S,H*S)).resize((W,H-TOP),Image.Resampling.LANCZOS)
            im.save(directory/pic,compress_level=1)
            f.write("file "+pic+"\noption framerate 60\nduration %.8f\n"%((p['end']-p['start'])/60))
        f.write('file '+panels[-1]['pic']+'\noption framerate 60\n')
    for file,obj in [('layout.json',records),('shortened.json',overflow)]:
        (directory/file).write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')
    if overflow:print('Check shortened captions in',directory/'shortened.json',flush=True)

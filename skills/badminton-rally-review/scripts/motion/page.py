"""Standalone local review. Only the adjacent MP4 and two tables are linked."""
from base64 import b64encode
from html import escape as e
import subprocess
import numpy as np
from PIL import Image
from io import BytesIO
from movie import _clock, HOLD
from frames import sample

STYLE="""
*{box-sizing:border-box}body{margin:0;background:#071f1c;color:#f3fbf5;font:16px/1.72 'Microsoft Yahei',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1040px;margin:auto;padding:34px clamp(16px,4vw,50px) 90px}small,.dim{color:#a7c9c2}small{letter-spacing:.04em}
h1{font-size:clamp(34px,6vw,58px);line-height:1.16;margin:.4em 0}h2{font-size:26px;line-height:1.4;margin:44px 0 15px}h3{line-height:1.5;margin:5px 0;font-size:19px}
b,.lime,h2,a{color:#ddfa7b}a{text-decoration:none}p{margin:8px 0}strong{color:#7ce3d8}
nav{display:flex;gap:18px;flex-wrap:wrap;margin-top:24px;padding:18px 0;border-block:1px solid #356059}
.grid,.stats,.watch{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.stats{grid-template-columns:repeat(3,1fr);margin-top:22px;gap:8px}.stats b{display:block;font-size:clamp(24px,4.5vw,40px);line-height:1.3}
article,.stats div,section{background:#0e312d;border-radius:15px;padding:20px}
.stats div{padding:16px}.stats span{font-size:14px;color:#b4d1ca}.watch{grid-template-columns: minmax(260px,36%) 1fr;align-items:start}
video{width:100%;display:block;border-radius:12px;background:#041815;aspect-ratio:9/16}
button{cursor:pointer;display:block;font:inherit;color:inherit;padding:10px 14px;text-align:left;border:0;background:#123a35;border-radius:8px;width:100%;margin-bottom:6px}
button.active,button:hover{background:#dafa73;color:#09261e}button span{opacity:.81;float:right}
.scroll{overflow-x:auto}table{width:100%;white-space:nowrap;border-collapse:collapse;text-align:left;font-size:15px}
th,td{padding:10px;border-bottom:1px solid #31544d}th{color:#9dbeb7}i{display:inline-block;height:8px;border-radius:4px;background:#73dccd;margin:0 8px;width:var(--w)}
.strip{width:100%;border-radius:10px;display:block;margin:15px 0 6px}.line{display:flex;justify-content:space-between;gap:6px;align-items:center;flex-wrap:wrap}
section{margin-top:12px}.step{color:#dafa73;font-size:23px;font-weight:bold;margin-right:12px}.mini{font-size:14px;color:#a7c9c2}
@media(max-width:700px){.grid,.watch{grid-template-columns:1fr}.stats div{padding:10px}.stats span{font-size:12px}video{max-height:66vh;object-fit:contain}article,section{padding:16px}button{font-size:14px}}
@media print{body{color:#111;background:white}*{color:#111!important;background:white!important}nav,.watch,button{display:none}article,section{break-inside:avoid}}
"""


def strips(path,chapters):
    # Read the exact final encoded frames. Avoid player-specific file URL permissions.
    picks=[]
    for ch in chapters:
        m=ch['freeze']
        before=m-ch['start']
        after=ch['end']-m-HOLD-1
        picks.extend([m-round(.8*before),m-round(.35*before),m,m+HOLD+round(.35*after),m+HOLD+round(.8*after)])
    vf="select='"+"+".join(f"eq(n,{k})" for k in picks)+"',crop=1080:738:0:302,scale=342:234"
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',path,'-vf',vf,
                '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    frames=np.frombuffer(raw,dtype='uint8').reshape(len(chapters),5,234,342,3)
    for group in frames:
        img=Image.new('RGB',(342*5+16,234),(10,35,30))
        for k,fr in enumerate(group):
            img.paste(Image.fromarray(fr),(k*346,0))
        stream=BytesIO()
        img.save(stream,'JPEG',quality=91)
        yield b64encode(stream.getvalue()).decode('ascii')


def report(out,data,edit,r,matches,history,video,meta):
    accepted=[c for c in matches.values() if c['status']=='已复核']
    excluded=[c for c in matches.values() if c['status']!='已复核']
    clips=data['clips']
    chapters=edit['chapters']
    parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>个人动作复盘 · '+e(r['label'])+'</title><style>'+STYLE+'</style><main>',
           f'<small>BADMINTON RALLY STUDIO　 /　 {e(r["label"])}</small>',
           '<h1>个人动作复盘</h1><div class="dim">'+e(data['player'])+'　·　单机位分析</div>',
           '<h3>'+e(r['lead'])+'</h3><div class="stats">']
    for n,label in [(len(matches),'标注击球'),(len(accepted),'可看躯干'),(len(data['pairs']),'同步对照')]:
        parts.append(f'<div><b>{n}</b><span>{label}</span></div>')
    parts.append('</div><nav><a href="#play">动作慢放</a><a href="#study">逐拍拆解</a><a href="#drill">训练计划</a><a href="#log">成长记录</a></nav>')
    parts.append('<h2 id="play">看动作，先看时机</h2><div class="watch"><video controls playsinline preload="metadata" src="motion.mp4"></video><div>')
    for k,ch in enumerate(chapters):
        selected=[clips[i] for i in ch['indices']]
        mark=ch['start']/edit['fps']
        title=('对照　'+' / '.join(c['title'] for c in selected)) if len(selected)>1 else f"{selected[0]['id']:02d}　{selected[0]['title']}"
        parts.append(f'<button data-t="{mark+.5/edit["fps"]:.6f}"><span>{_clock(mark)[:5]}</span>{e(title)}</button>')
    parts.append('</div></div><p class="mini">视频以半速播放，在触拍标记处停留 0.8 秒。选择章节可直接跳转。原片时码以未剪辑录像为准。</p>')
    replies=[c for c in matches.values() if 'reply' in c]
    if replies:
        parts.append(f'<h2>{e(r["focus"])} · 对手如何回击</h2><div class="scroll"><table><tr><th>回合</th><th>本人触拍</th><th>对手触拍</th><th>间隔</th><th>回击</th><th>接球区域</th></tr>')
        for c in replies:
            dt=c['next_time']-c['t']
            parts.append(f'<tr><td>{c["id"]:02d}</td><td>{_clock(c["t"])}</td><td>{_clock(c["next_time"])}</td><td>{dt:.2f} 秒<i style="--w:{min(100,dt*59):.1f}px"></i></td><td><b>{e(c["reply"])}</b></td><td>{e(c["zone"])}</td></tr>')
        parts.append('</table></div><p class="mini">时码为逐帧估计，间隔指两次触拍之间的时间，不能当作回位用时。接球区域以原画面为准。</p><p>'+e(r['result_note'])+'</p>')
        compared={clips[i]['n'] for pair in data['pairs'] for i in pair}
        parts.append('<div class="grid">')
        for c in replies:
            if c['n'] not in compared:
                continue
            _,frame=sample(video,meta,c['next_time'],[0,0,meta['width'],meta['height']],60,0)[0]
            img=Image.fromarray(frame[:,:,::-1])
            img.thumbnail((1280,720))
            stream=BytesIO()
            img.save(stream,'JPEG',quality=90)
            encoded=b64encode(stream.getvalue()).decode('ascii')
            parts.append(f'<section><b>第 {c["id"]} 分 · 对手{e(c["reply"])}回击</b><img class="strip reply" src="data:image/jpeg;base64,{encoded}" alt="对手回击时的全场画面"><small>原片 {_clock(c["next_time"])}　·　间隔 {c["next_time"]-c["t"]:.2f} 秒</small></section>')
        parts.append('</div>')
    parts.append('<h2 id="study">逐拍拆解</h2><p class="dim">从左到右看准备、接近、触拍标记、随挥与恢复。绿线标肩臂，青线标髋腿。看不清的点留空。</p>')
    for ch,c,strip in zip(chapters,clips,strips(out/'motion.mp4',chapters[:len(clips)])):
        parts.append(f'<section><div class="line"><b>第 {c["id"]} 分　{e(c["title"])}</b><small>{_clock(c["t"])} · {e(c["kind"])}</small></div><a href="motion.mp4#t={(ch["start"]+.5)/edit["fps"]:.5f}"><img class="strip" alt="同一次动作的五个时刻" src="data:image/jpeg;base64,{strip}"></a><p>{e(c["cue"])}</p></section>')
    parts.append('<h2>能看清什么</h2><div class="grid">')
    for title,body in r['evidence']:
        parts.append(f'<article><h3>{e(title)}</h3>{e(body)}</article>')
    parts.append('</div><h2 id="drill">下次上场怎么练</h2>')
    for i,(title,why,drill,test) in enumerate(r['practice'],1):
        parts.append(f'<section><h3><span class="step">0{i}</span>{e(title)}</h3><p class="dim">{e(why)}</p><p>{e(drill)}</p><p><strong>复测　</strong>{e(test)}</p></section>')
    parts.append('<h2 id="log">成长记录</h2>')
    if history:
        parts.append('<div class="scroll"><table><tr><th>场次</th><th>动作</th><th>对手低手 / 已核对</th><th>两拍间隔中位数</th></tr>')
        for _,name,_,kind,n,low,med in history:
            parts.append(f'<tr><td>{e(name)}</td><td>{e(kind)}</td><td>{low} / {n}</td><td>{float(med):.2f} 秒</td></tr>')
        parts.append('</table></div>')
    parts.append('<p class="dim">仅比较同一人的同类动作。对手、来球和机位会影响结果。单场只作基线。</p><h2>本次复核范围</h2>')
    parts.append(f'<p>{len(accepted)} / {len(matches)} 次击球可观察躯干。可见帧占比只表示覆盖范围。每次按每秒 30 帧取触拍前后各约 1 秒。先核对衣着与人物位置，再检查逐帧关节。只保留触拍附近有连续证据、且躯干覆盖至少 60% 的片段。这是本工具的筛选条件。</p>')
    for c in excluded:
        parts.append(f'<div class="mini">第 {c["id"]} 分　{_clock(c["t"])}　{e(c["status"])}</div>')
    parts.append('<p class="mini">逐拍表的侧倾值取双肩中点与双髋中点连线相对画面竖直方向的夹角。向画面右侧为正。取标记前后约 0.07 秒中位数，点不足或变化过快时留空。这个数受透视影响，不能用来判断真实转髋角度、力量或受伤风险。</p>')
    parts.append("""<nav><a href="motion.mp4">打开视频</a><a href="shots-motion.csv">逐拍表</a><a href="训练计划.md">训练计划</a><a href="history.csv">成长档案</a></nav>
    <p class="mini">私人复盘 · 仅限本地使用</p></main><script>
    const v=document.querySelector('video'), buttons=[...document.querySelectorAll('button')];
    for(const b of buttons)b.onclick=()=>{v.currentTime=Number(b.dataset.t);v.play().catch(()=>{});v.scrollIntoView({block:'center'});};
    function highlight(){buttons.forEach((b,i)=>b.classList.toggle('active',v.currentTime+1/60+.00001>=Number(b.dataset.t)&&(!buttons[i+1]||v.currentTime+1/60+.00001<Number(buttons[i+1].dataset.t))))}
    v.ontimeupdate=highlight;highlight();</script></html>""")
    (out/'index.html').write_text(''.join(parts),encoding='utf-8')

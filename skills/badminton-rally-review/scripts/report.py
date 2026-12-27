"""Build an offline report. The two MP4 files stay beside the report."""
from pathlib import Path
import csv,json,sys,subprocess,base64
from collections import Counter

def table(p):
    if not p.exists():return []
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def make(src,session,job,out):
    rows=json.loads((job/'timeline.json').read_text(encoding='utf8'))
    shots=table(session/'shots.csv')
    notes=table(session/'review.csv')
    summary=session/'summary.json'
    doc=json.loads(summary.read_text(encoding='utf8')) if summary.exists() else {}
    for r in rows:
        r['shots']=[];r['summary']='';r['ground']='未定';r['loss']='';r['reason']=''
    for z in notes:
        r=rows[int(z['id'])-1]
        r.update(summary=z['note'],ground=z['ground'],loss=z['loss'],reason=z['reason'])
    if shots:
      with (out/'shots.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['回合','原片击球秒','成片击球秒','击球类型','原片对手接球秒','对手接球区（画面方向）','观察依据'])
        for z in shots:
            r=rows[int(z['id'])-1]
            t=float(z['t']);u=float(z['receiver_t'])
            if not r['clip_in']<=t<u<=r['clip_out']:raise ValueError(z)
            sec=round(t+(r['offset']-r['begin'])/60,3)
            z.update(edit=sec);r['shots'].append(z)
            w.writerow([z['id'],t,sec,z['kind'],u,z['zone'],z['note']])
    dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
    pic=subprocess.check_output(['ffmpeg','-v','error','-ss',str(min(1.18,(rows[0]['end']-rows[0]['begin'])/120)),'-i',str(out/'trail.mp4'),'-frames:v','1','-vf','scale=1040:-2','-q:v','3','-c:v','mjpeg','-f','image2pipe','-'])
    data=dict(info=doc,rows=rows,name=src.name,duration=dur,
              length=sum(r['end']-r['begin'] for r in rows)/60,
              counts=Counter(z['kind'] for z in shots))
    html=Path(__file__).with_name('review.html').read_text(encoding='utf8')
    html=html.replace('POSTER_BASE64',base64.b64encode(pic).decode()).replace('DATA_JSON',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    (out/'review.html').write_text(html,encoding='utf8')
    print('Report:',len(rows),'rallies,',len(shots),'paired contacts')
    return data
if __name__=='__main__':make(*map(Path,sys.argv[1:]))

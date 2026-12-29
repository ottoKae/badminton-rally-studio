"""Build a local review. Pick the retained video only after rendering succeeds."""
from pathlib import Path
import csv,json,sys,subprocess,base64,re
from collections import Counter
from tactics import analyze


def set_media(out, mode):
    """Update a generated report to use the available movie after export."""
    out = Path(out)
    page = out/'review.html'
    movie = {'full':'trail','standard':'clean','compact':'trail-channels'}[mode]
    if not (out/(movie+'.mp4')).is_file():
        raise FileNotFoundError(out/(movie+'.mp4'))
    raw = page.read_text(encoding='utf8')
    raw, n = re.subn(r'(<video id="v" src=")(?:trail|clean|trail-channels)(\.mp4")',
                     r'\g<1>'+movie+r'\g<2>',raw,count=1)
    if not n:
        raise ValueError('Expected a 2.0 review page')
    if (out/'个人动作复盘/index.html').is_file() and 'href="个人动作复盘/index.html"' not in raw:
        raw = raw.replace('<!--MOTION-->','<a href="个人动作复盘/index.html">个人动作 ↗</a>')
    page.write_text(raw,encoding='utf8')


def table(p):
    if not p.exists():return []
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def make(src,session,job,out):
    rows=json.loads((job/'timeline.json').read_text(encoding='utf8'))
    shots=table(session/'shots.csv')
    notes=table(session/'review.csv')
    summary=session/'summary.json'
    doc=json.loads(summary.read_text(encoding='utf-8-sig')) if summary.exists() else {}
    no_score = doc.get('score_mode') == 'off'
    for r in rows:
        r.update(shots=[],summary='',ground='未定',loss='',reason='',formation='')
        if no_score:
            r.update(winner='?',basis='off',before='',after='')
    for z in notes:
        rid=int(z['id'])
        if not 1<=rid<=len(rows): raise ValueError(f'Unknown review rally {rid}')
        r=rows[rid-1]
        r.update(summary=z['note'],ground=z['ground'],formation=(z.get('formation') or '').strip())
        if not no_score:
            r.update(loss=z['loss'],reason=z['reason'])
    if shots:
      with (out/'shots.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['回合','原片击球秒','成片击球秒','击球类型','原片对手接球秒','对手接球区（画面方向）','观察依据','击球区（画面方向）','对手回击'])
        seen=set()
        for z in shots:
            rid=int(z['id'])
            if not 1<=rid<=len(rows): raise ValueError(f'Unknown shot rally {rid}')
            r=rows[rid-1]
            t=float(z['t']);u=float(z['receiver_t'])
            if not r['clip_in']<=t<u<=r['clip_out'] or (rid,t) in seen:raise ValueError(z)
            seen.add((rid,t))
            sec=round(t+(r['offset']-r['begin'])/60,3)
            z.update(edit=sec,origin=(z.get('origin') or '').strip(),reply=(z.get('reply') or '').strip())
            r['shots'].append(z)
            w.writerow([z['id'],t,sec,z['kind'],u,z['zone'],z['note'],z['origin'],z['reply']])
    dur=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',src]))
    pic=subprocess.check_output(['ffmpeg','-v','error','-ss',str(min(1.18,(rows[0]['end']-rows[0]['begin'])/120)),'-i',str(out/'trail.mp4'),'-frames:v','1','-vf','scale=1040:-2','-q:v','3','-c:v','mjpeg','-f','image2pipe','-'])
    data=dict(info=doc,rows=rows,name=src.name,duration=dur,
              length=sum(r['end']-r['begin'] for r in rows)/60,
              counts=Counter(z['kind'] for z in shots),tactics=analyze(rows,doc))
    html=Path(__file__).with_name('review.html').read_text(encoding='utf8')
    html=html.replace('POSTER_BASE64',base64.b64encode(pic).decode()).replace('DATA_JSON',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    (out/'review.html').write_text(html,encoding='utf8')
    print('Report:',len(rows),'rallies,',len(shots),'paired contacts')
    return data
if __name__=='__main__':make(*map(Path,sys.argv[1:]))

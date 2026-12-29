"""Publish reviewed movements only. The normal match exports are read-only inputs."""
import argparse
import csv
from html import escape as esc
import json
import math
import platform
from pathlib import Path
from statistics import median
import subprocess
import sys
from importlib.metadata import version
import numpy as np
from frames import load, save, sha, sources
from movie import render
from page import report
from phases import PHASES, FIELDS, phases, summary, assign_sides


def measure(clip):
    """Median projected inclination over at least three reliable samples near contact."""
    stats=[]
    for f in clip.get('frames',[]):
        p=f['pose']
        if not p or abs(f['t']-clip['t'])>.068:
            continue
        if min(p[i][2] for i in ('11','12','23','24'))<.75:
            continue
        dx,dy=(np.array(p['11'])[:2]+p['12'][:2]-p['23'][:2]-p['24'][:2])/2
        if dy < -12:
            stats.append(math.degrees(math.atan2(dx,-dy)))
    if len(stats)>=3 and max(stats)-min(stats)<=22:
        return round(median(stats))
    return None


def prepare(video, session, work, player, review):
    track=json.loads(load(work/'tracks.json'))
    meta,shots=sources(video,session)
    idx=json.loads(load(work/'index.json'))
    if not (review['source']==track['source']==idx['source']==sha(video)
            and sha(player)==track['plan'] and sha(work/'index.json')==track['index']
            and shots==idx['shots'] and meta==idx['meta'] and review['audit']==sha(work/'tracks.json')):
        raise ValueError('Inputs changed. Review identity and contact sheets for this run.')
    if review.get('confirmed_player')!=track['player'] or not review.get('profile'):
        raise ValueError('Confirm the participant before publishing.')
    matches={c['n']:c for c in track['clips']}
    rallies=list(csv.DictReader(load(session/'rallies.csv').splitlines()))
    assign_sides(matches,json.loads(load(session/'summary.json')),len(rallies))
    screened=set(review['checked'])
    confirmed=set(review.get('identity_checked',[]))
    if confirmed-set(matches):
        raise ValueError('Check identity_checked shot numbers')
    if len(matches)!=len(shots) or screened-set(matches):
        raise ValueError('Match the review to the current shot list')
    for n,c in matches.items():
        if n not in screened or 'skip' in c:
            c['status']=c.get('skip',review.get('omit',{}).get(str(n),'未通过身份或画面复核'))
            continue
        if c.get('identity_checks') and n not in confirmed:
            c['status']='人物连续性待复核'
            continue
        frames=c['frames']
        contact=sorted(frames,key=lambda f:abs(f['t']-c['t']))[:5]
        if (len(frames)<20 or c['detected']<len(frames)*.60 or
            not contact[0]['pose'] or sum(bool(f['pose']) for f in contact)<3):
            c['status']='触拍附近不连贯或覆盖不足'
            continue
        c['status']='已复核'
        c['tilt']=measure(c)
        c['phases']=phases(c)
    for n,seconds in review.get('ready_at',[]):
        c=matches[n]
        end=float(rallies[c['id']-1]['end'])
        stop=min([end]+[x['t'] for x in matches.values() if x['id']==c['id'] and x['t']>c['t']])
        if c['status']!='已复核' or 'ready' in c or not c['t']<seconds<stop:
            raise ValueError(f'Check the reviewed recovery after shot {n}')
        c['ready']=seconds
    sequence=[]
    for n,title,cue in review['edit']:
        c=matches[n]
        if c['status']!='已复核' or not title or not cue:
            raise ValueError(f'Replace or recheck shot {n}')
        sequence.append(dict(c,title=title,cue=cue))
    if not sequence or len({c['n'] for c in sequence})!=len(sequence):
        raise ValueError('Choose distinct reviewed clips')
    for pair in review['pairs']:
        if len(set(pair))!=2 or len(pair)!=2 or not all(0<=k<len(sequence) for k in pair):
            raise ValueError('Check pair indices')
        if sequence[pair[0]]['kind']!=sequence[pair[1]]['kind']:
            raise ValueError('Choose comparable actions of one kind')
    data=dict(player=track['player'],clips=sequence,pairs=review['pairs'])
    for n,tm,reply in review['responses']:
        c=matches[n]
        if c['status']!='已复核' or not c['t']<tm<=c['t']+5 or reply not in ['上手','低手']:
            raise ValueError(f'Review the opposing contact after shot {n}')
        c.update(next_time=tm,reply=reply)
    if len({x[0] for x in review['responses']})!=len(review['responses']):
        raise ValueError('Duplicate contact')
    data['analysis']=summary(matches)
    return matches,data,meta


def table(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows(rows)


def records(out, review, matches, prior):
    extra = [name+field for name in PHASES for field in FIELDS]
    rows=[['序号','回合','原片击球秒','种类','接球区域','骨架复核','有躯干点帧','采样帧','投影侧倾度_右正',
           '复核对手击球秒','回击方式','本人场区','确认恢复准备秒','连续性复核时码',*extra]]
    for n,c in matches.items():
        values = [point['values'].get(field,'') for point in c.get('phases',[]) for field in FIELDS]
        rows.append([n,c['id'],c['t'],c['kind'],c['zone'],c['status'],c.get('detected',''),
                     len(c.get('frames',[])),c.get('tilt',''),c.get('next_time',''),c.get('reply',''),
                     c['side'],c.get('ready',''),' '.join(map(str,c.get('identity_checks',[]))),
                     *(values or ['']*len(extra))])
    table(out/'shots-motion.csv',rows)
    old=['档案编号','场次','原片摘要','动作','已复核对手接球数','对手低手次数','两拍间隔中位秒']
    header=old+['本人场区','选拍数','骨架复核数','复核回位数','恢复准备间隔中位秒']
    history=[header]
    if prior:
        with prior.open(encoding='utf-8-sig',newline='') as f:
            previous=list(csv.reader(f))
        if (not previous or previous[0] not in (old,header) or
                any(len(r)!=len(previous[0]) or r[0]!=review['profile'] for r in previous[1:])):
            raise ValueError('Confirm the same athlete and metric definitions before merging history')
        for row in previous[1:]:
            if row[2]!=review['source']:
                history.append(row if previous[0]==header else row+['未标注','','','',''])
    for kind, side in sorted({(c['kind'],c['side']) for c in matches.values()}):
        group=[c for c in matches.values() if c['kind']==kind and c['side']==side]
        replies=[c for c in group if 'reply' in c]
        recovered=[c['ready']-c['t'] for c in group if 'ready' in c]
        history.append([review['profile'],review['label'],review['source'],kind,len(replies),
                        sum(c['reply']=='低手' for c in replies),
                        round(median(c['next_time']-c['t'] for c in replies),2) if replies else '',
                        side,len(group),sum(c['status']=='已复核' for c in group),len(recovered),
                        round(median(recovered),2) if recovered else ''])
    table(out/'history.csv',history)
    plan=['# '+review['label']+' · 个人训练计划','',review['lead'],'']
    for i,(title,why,drill,test) in enumerate(review['practice'],1):
        plan.extend([f'## {i}　{title}','',why,'',drill,'','**下次复测**　'+test,''])
    (out/'训练计划.md').write_text('\n'.join(plan),encoding='utf8')
    return history[1:]


def verify(out,data,edit,audio):
    movie=out/'motion.mp4'
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames',
                '-show_entries','stream=codec_type,width,height,nb_read_frames,duration,r_frame_rate',
                '-of','json',movie]))['streams']
    v=probe[0]
    audible=[s for s in probe if s['codec_type']=='audio']
    if not ((v['width'],v['height'],v['r_frame_rate'])==(1080,1920,'30/1')
            and int(v['nb_read_frames'])==edit['frames'] and bool(audible)==audio
            and (not audio or abs(float(audible[0]['duration'])-float(v['duration']))<.05)):
        raise ValueError('Stream or frame count mismatch')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',movie,'-f','null','-'],check=True)
    for section in edit['chapters']:
        if not section['start']<section['freeze']<section['end']<=edit['frames']:
            raise ValueError('Wrong chapter order')
    page=load(out/'index.html')
    for c in data['clips']:
        if esc(c['title']) not in page:
            raise ValueError('Report is missing a clip')
    with (out/'shots-motion.csv').open(encoding='utf-8-sig',newline='') as f:
        records=list(csv.reader(f))
    if not records or any(len(r)!=len(records[0]) for r in records):
        raise ValueError('Inconsistent motion table')
    for section in ['by_side','by_kind']:
        groups=data['analysis'][section].values()
        if (sum(g['selected'] for g in groups)!=len(records)-1 or
            sum(g['accepted'] for g in groups)!=len(data['analysis']['phases']) or
            any(g['selected']!=g['accepted']+g['excluded'] for g in groups)):
            raise ValueError('Motion cohort mismatch')
    if '本次复核范围' not in page or '双踝距离' not in page:
        raise ValueError('Missing motion evidence')
    return probe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('video','session','work','player','review','out'):
        p.add_argument(name,type=Path)
    p.add_argument('--prior',type=Path,help='Same person, explicitly confirmed history.csv')
    a=p.parse_args()
    review=json.loads(load(a.review))
    matches,data,meta=prepare(a.video,a.session,a.work,a.player,review)
    if a.prior and review.get('same_player_history')!=sha(a.prior):
        p.error('Reconfirm the earlier identity and bind the previous table before merging.')
    if a.out.exists() and any(a.out.iterdir()):
        p.error('Choose a new output folder. Previous work is preserved.')
    a.out.mkdir(exist_ok=True,parents=True)
    edit=render(a.video,data,a.out/'motion.mp4',review.get('ambience'))
    history=records(a.out,review,matches,a.prior)
    report(a.out,data,edit,review,matches,history,a.video,meta)
    streams=verify(a.out,data,edit,review.get('ambience') is not None)
    count=sum(c['status']=='已复核' for c in matches.values())
    results=dict(command=subprocess.list2cmdline([sys.executable,'-B',*sys.argv]),room_seed=0,
                 platform=platform.platform(),python=platform.python_version(),
                 packages={k:version(k) for k in ('mediapipe','opencv-contrib-python','numpy','Pillow')},
                 ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],
                 source_sha256=review['source'], inputs={f.name:sha(f) for f in
                 [a.player,a.review,a.work/'index.json',a.work/'tracks.json',a.session/'shots.csv',
                  a.session/'rallies.csv',a.session/'summary.json']},
                 criteria=['same source, shots, player and reviewed pose run',
                 'each selected shot has >=60% torso coverage, marked frame and >=3/5 central frames',
                 'complete 1080x1920 30fps decode, expected frames, A/V difference <50ms when present',
                 'ordered chapters and report titles'],streams=streams,edit=edit,
                 analysis=data['analysis'],selected=[c['n'] for c in data['clips']], reviewed=count, total=len(matches),
                 outputs={f.name:sha(f) for f in a.out.iterdir()},passed=True)
    save(a.work/'verification.json',results)
    print(f"PASS {count}/{len(matches)} reviewed. {edit['frames']/30:.2f}s, {len(edit['chapters'])} chapters.")


if __name__=='__main__':
    main()

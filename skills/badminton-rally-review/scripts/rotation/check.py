"""Recheck actual encoded media and all local rotation deliverables."""
import csv
import hashlib
import json
import platform
import subprocess as sp
import sys

import numpy as np
from PIL import Image, __version__ as pillow_version


def _final_panel(video, plan):
    """Read the two tally grids and point badges from the last normal-speed frame."""
    frame = plan['main'] - 1
    pixels = sp.check_output([
        'ffmpeg', '-v', 'error', '-nostdin', '-ss', f'{frame / 60:.8f}', '-i', video,
        '-frames:v', '1', '-vf', 'crop=1080:560:0:980', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    image = np.frombuffer(pixels, dtype='u1').reshape(560, 1080)
    result = {}
    for team, left in [('B', 53), ('A', 553)]:
        strokes = 0
        for cell in range(20):
            x = left + 45 + cell % 5 * 84
            y = 286 + cell // 5 * 67
            for u, v in [(16, 5), (29, 16), (43, 27), (11, 38), (40, 52)]:
                patch = image[y+v-1:y+v+2, x+u-1:x+u+2]
                strokes += int(patch.mean() > 145)
        result[team] = dict(strokes=strokes, plus=bool(image[53:63, left+341:left+353].mean() > 145))
    return result


def verify(plan, out, job):
    video = out/'trail-channels.mp4'
    info = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_chapters',
                                      '-of', 'json', video]))
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    a = next(s for s in info['streams'] if s['codec_type'] == 'audio')
    chapters = info['chapters']
    with (out/'scorecard.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    page = (out/'channels-review.html').read_text(encoding='utf8')
    data = json.JSONDecoder().raw_decode(page.split('const data=', 1)[1])[0]
    with Image.open(out/'cover.jpg') as im:
        cover_size = im.size
        im.verify()
    decode = sp.run(['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-i', video,
                     '-map', '0:v:0', '-map', '0:a:0', '-f', 'null', '-'], capture_output=True)
    checks = {
        '1080x1920 60 fps H.264': (v['width'], v['height'], v['r_frame_rate'], v['codec_name']) ==
                                  (1080, 1920, '60/1', 'h264'),
        'Frames and duration': int(v['nb_frames']) == plan['total'] and
                               abs(float(v['duration']) - plan['total']/60) < .02,
        'Stereo AAC 48 kHz within 24 ms': a['codec_name']=='aac' and a['channels']==2 and
                                         a['sample_rate']=='48000' and
                                         abs(float(a['duration']) - plan['total']/60) < .024,
        'All chapter starts within 2 ms': len(chapters)==len(plan['chapters']) and all(
            abs(float(c['start_time']) - pos/60)<.002 and c['tags']['title']==title
            for c, (pos, title) in zip(chapters, plan['chapters'])),
        'Ten seconds per summary page': plan['total'] - plan['end'] == 600*((len(plan['groups'])+9)//10),
        'Per-rally audio': len(plan['audio']['attenuation_db']) == len(rows) and
                           all(db >= (5.45 if i in plan['quiet_rallies'] else 3.1)
                               for i, db in enumerate(plan['audio']['attenuation_db'], 1)),
        'Cover': cover_size == (1080, 1440),
        'All scores and cuts match CSV': len(rows)==len(plan['rows']) and all(
            [int(c['A累计']), int(c['B累计'])]==r['after'] and int(c['回合'])==r['id'] and
            int(c['轮次'])==r['round'] and abs(float(c['成片秒'])-r['offset']/60)<.001
            for c,r in zip(rows, plan['rows'])),
        'Player timeline and gallery': data['rows']==plan['rows'] and data['total']==plan['total']
            and data['groups']==plan['groups'] and data['pending']==plan['pending']
            and data['replays']==plan['replays'] and 'trail-channels.mp4' in page and
            all(g['first'] in {k['id'] for k in data['gallery']} for g in plan['groups']),
        'Full decode': decode.returncode==0,
    }
    panel = None
    if 'finish' in plan:
        last = plan['rows'][-1]
        finish = plan['finish']
        panel = _final_panel(video, plan)
        a_score, b_score = last['after']
        checks['Final point, totals and source agree across the player and scorecard'] = (
            data['finish'] == finish and data['rows'][-1] == last and
            rows[-1]['判分依据'] == last['method'] and
            rows[-1]['本球得分'] == {'?': '待核', 'LET': '重发'}.get(last['winner'], last['winner']) and
            [int(rows[-1]['球前A']), int(rows[-1]['球前B'])] == last['before'] and
            last['after'] == plan['groups'][-1]['close'] and
            (plan['pending'] if finish['source'] == 'unresolved' else
             (not plan['pending'] and finish['winner'] == last['winner'] and
              [finish['score_a'], finish['score_b']] == last['after'])))
        checks['Encoded final tally and +1 on the correct side'] = all(
            panel[team]['strokes'] == ((value - 1) % 100 + 1 if value else 0) and
            panel[team]['plus'] == (last['winner'] == team)
            for team, value in [('B', b_score), ('A', a_score)])
    hashes = {}
    for name in ('trail-channels.mp4','channels-review.html','cover.jpg','scorecard.csv'):
        with (out/name).open('rb') as f:
            hashes[name] = hashlib.file_digest(f, 'sha256').hexdigest()
    if 'hashes' in plan:
        checks['Published files unchanged'] = hashes == plan['hashes']
    plan['hashes'] = hashes
    report = dict(command=sys.argv, python=sys.version, platform=platform.platform(),
                  ffmpeg=sp.check_output(['ffmpeg','-version'], encoding='utf8').splitlines()[0],
                  pillow=pillow_version, numpy=np.__version__, seed=0, inputs='recordings.json and session/',
                  checks=checks, ok=all(checks.values()), sha256=hashes,
                  finish=plan.get('finish'), final_panel=panel,
                  rallies=len(rows), rounds=len(plan['groups']), score=plan['rows'][-1]['after'], warnings=plan['warnings'],
                  tracked_rallies=sum(r['tracked']>0 for r in plan['rows']),
                  pending=[r['id'] for r in plan['rows'] if r['winner']=='?'],
                  scope='Checks file consistency. Winners and clothing still require video review.')
    checks_dir = job/'checks'
    checks_dir.mkdir(exist_ok=True)
    (checks_dir/'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    if not report['ok']:
        raise ValueError([name for name, passed in checks.items() if not passed])
    print(f"Verified {len(rows)} rallies, {report['tracked_rallies']} with partial trails")

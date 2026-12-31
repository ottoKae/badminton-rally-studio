"""Launch the global skill from the current Codex project. Start with a video path."""
from pathlib import Path
import argparse, os, subprocess, datetime, re, sys

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video', type=Path, help='Video file, or local match-list JSON for compile')
    ap.add_argument('action', choices=('scan','build','publish','verify','compile'), nargs='?', default='scan')
    ap.add_argument('--run', help='Run ID printed by scan')
    ap.add_argument('--wide', action='store_true')
    ap.add_argument('--software', action='store_true')
    ap.add_argument('--no-mobile', action='store_true', help='Skip the mobile export when only horizontal media is requested')
    ap.add_argument('--rotation', action='store_true', help='Cumulative team rotation match')
    ap.add_argument('--part', type=Path, action='append', default=[],
                    help='Additional recording in reviewed order, repeat during rotation scan')
    ap.add_argument('--storage', choices=('standard','compact','full'), help='Default: standard. Retain the original in every mode.')
    ap.add_argument('--plan-only', action='store_true', help='Preview the ordered compilation and top five without rendering')
    a = ap.parse_args()
    if a.plan_only and a.action != 'compile':
        ap.error('--plan-only is for compile')
    if a.action == 'compile' and (a.rotation or a.part or a.storage or a.wide or a.no_mobile):
        ap.error('compile takes a match list, --plan-only and/or --software')
    if a.part and a.action != 'scan':
        ap.error('Supply --part only at scan. Later steps use the saved source order.')
    video = a.video.resolve(strict=a.action!='verify')
    if a.action!='verify' and not video.is_file():
        ap.error('Expected a local video file')
    if a.action in ('scan', 'compile'):
        if a.run: ap.error('This action creates a new run')
        a.run = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    elif not re.fullmatch(r'\d{8}-\d{6}-\d{6}', a.run or ''):
        ap.error('Supply --run with the identifier from scan')
    name = f'{video.stem[:48]}-{a.run}'
    job = Path.cwd()/'work'/'badminton'/name
    session = job/'session'
    out = Path.cwd()/'outputs'/name
    source = job/'source.txt'
    if a.action in ('scan', 'compile'):
        job.mkdir(parents=True,exist_ok=False)
        source.write_text(str(video), encoding='utf8')
    elif not source.is_file() or Path(source.read_text(encoding='utf8')) != video:
        ap.error('Use the same workspace and video as scan')
    print(f'Run: {a.run}\nJob: {job}\nSession: {session}\nOutput: {out}', flush=True)
    default = Path(r'C:\ProgramData\anaconda3\envs\distmetrics_gpu\python.exe')
    python = Path(os.environ.get('RALLY_PYTHON', default if default.is_file() else sys.executable))
    base = python.parent
    links = Path(os.environ.get('LOCALAPPDATA', Path.home()))/'Microsoft'/'WinGet'/'Links'
    env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    env['PATH'] = os.pathsep.join([str(base/'Library'/'bin'),str(base),str(links),env.get('PATH','')])
    temp = job/'tmp'
    temp.mkdir(exist_ok=True)
    env.update(TMP=str(temp),TEMP=str(temp),TMPDIR=str(temp),MPLCONFIGDIR=str(temp/'mpl'))
    args = [python,'-B',Path(__file__).with_name('flow.py'),a.action,video,session,job,out]
    if a.plan_only: args.append('--plan-only')
    if a.storage:
        args.extend(['--storage', a.storage])
    if a.rotation or a.part:
        args.append('--rotation')
        for part in a.part:
            args.extend(['--part',part.resolve(strict=True)])
    if a.wide: args.append('--wide')
    if a.software: args.append('--software')
    if a.no_mobile: args.append('--no-mobile')
    raise SystemExit(subprocess.call(args,env=env))

if __name__ == '__main__':
    main()

"""Records one milestone (a short summary of a big event) in Research_Log/milestones.jsonl.

    python Research_Log/tools/milestone.py --title "Clustering finished" --summary "k=6, silhouette 0.41 -> 6 groups" ^
        --kind result --files outputs/umap.png outputs/clusters.csv --next "review cluster 3 in QuPath"

The agent calls this whenever something worth remembering happened; the flow diagram and the daily review are
built from these records. Result files are versioned, open app windows (config: capture_apps) are captured and the
pages are rebuilt in the background. Analysis scripts can call it through rlog.step(...)."""
import argparse, datetime, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from redact import redact
from store import append, load_cfg

TOOLS = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.dirname(TOOLS)
PROJ = os.path.dirname(LOG)
KINDS = ('step', 'result', 'decision', 'problem', 'question')
STATUS = ('done', 'doing', 'blocked')


def spawn(args):
    flags = 0x08000000 | 0x00000200 if os.name == 'nt' else 0
    subprocess.Popen(args, creationflags=flags, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)


def rel(path):
    """Path as the rest of the kit writes it: relative to the project, forward slashes."""
    full = path if os.path.isabs(path) else os.path.join(os.getcwd(), path)
    if not os.path.exists(full):
        full = os.path.join(PROJ, path)
    try:
        r = os.path.relpath(full, PROJ)
    except ValueError:                                      # another drive
        return path.replace('\\', '/')
    return path.replace('\\', '/') if r.startswith('..') else r.replace('\\', '/')


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding='utf-8')
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--title', required=True, help='one line: what happened')
    ap.add_argument('--summary', default='', help='2-4 sentences: what was done, key numbers, what it means')
    ap.add_argument('--kind', choices=KINDS, default='step')
    ap.add_argument('--status', choices=STATUS, default='done')
    ap.add_argument('--files', nargs='*', default=[], help='result files this milestone is about')
    ap.add_argument('--next', default='', help='what comes next')
    ap.add_argument('--session', default=os.environ.get('CLAUDE_CODE_SESSION_ID', ''))
    ap.add_argument('--no-refresh', action='store_true', help='only write the record')
    a = ap.parse_args()
    now = datetime.datetime.now().astimezone()
    files = [rel(f) for f in a.files]
    rec = {'id': f"m{now:%Y%m%d%H%M%S%f}"[:-3], 'ts': now.isoformat(timespec='seconds'), 'session_id': a.session,
           'kind': a.kind, 'status': a.status, 'title': redact(a.title.strip()), 'summary': redact(a.summary.strip()),
           'files': files, 'next': redact(a.next.strip())}
    append(os.path.join(LOG, 'milestones.jsonl'), rec)
    missing = [f for f in files if not os.path.exists(os.path.join(PROJ, f))]
    print(f"milestone {rec['id']} recorded" + (f" (files not found: {', '.join(missing)})" if missing else ''))
    if not a.no_refresh:
        try:
            cfg = load_cfg()
            if cfg.get('capture_enabled', True) and cfg.get('capture_apps') and os.path.exists(os.path.join(TOOLS, 'rlog.py')):
                spawn([sys.executable, os.path.join(TOOLS, 'rlog.py'), 'apps', '--trigger', 'milestone', '--session', a.session])
            spawn([sys.executable, os.path.join(TOOLS, 'build_index.py'), '--refresh'])
        except Exception as exc:
            print('pages were not refreshed:', exc)
    return 0


if __name__ == '__main__':
    sys.exit(main())

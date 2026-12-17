"""Agent-independent recorder: run this in a spare terminal when the agent has no hook support
(for example OpenAI Codex), or alongside hooks as a safety net.

    python Research_Log/tools/watch.py              # check every 60 seconds
    python Research_Log/tools/watch.py --interval 30 --no-capture

Each cycle it versions changed result files; when something changed it also captures the terminal
window and the configured app windows (capture_apps) and rebuilds the pages. Stop with Ctrl+C."""
import argparse, os, subprocess, sys, time

TOOLS = os.path.dirname(os.path.abspath(__file__))


def run(args):
    return subprocess.run(args, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--interval', type=int, default=60, help='seconds between checks (default 60)')
    ap.add_argument('--no-capture', action='store_true', help='do not capture the terminal window')
    ap.add_argument('--once', action='store_true', help='run one cycle and exit')
    a = ap.parse_args()
    print(f'watching every {a.interval}s. Ctrl+C to stop.')
    try:
        while True:
            out = run([sys.executable, os.path.join(TOOLS, 'snapshot_artifacts.py')]).stdout.strip()
            changed = out and not out.startswith('0 ')
            if changed:
                if not a.no_capture and os.name == 'nt':
                    run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                         os.path.join(TOOLS, 'capture_screen.ps1'), '-Tag', 'watch'])
                    run([sys.executable, os.path.join(TOOLS, 'rlog.py'), 'apps', '--trigger', 'watch', '--session', ''])
                run([sys.executable, os.path.join(TOOLS, 'build_index.py')])
                print(time.strftime('%H:%M:%S'), out)
            if a.once:
                return 0
            time.sleep(a.interval)
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    sys.exit(main())

"""Claude Code hook collector: appends one JSON line per event to Research_Log/events.
Never blocks or fails the session: every error is swallowed and exit code is 0."""
import sys, os, json, time, datetime, subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from redact import redact
except Exception:
    redact = lambda t: t

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # Research_Log


def last_assistant_text(path, cap=6000):
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            f.seek(max(0, size - 400_000))
            lines = f.read().decode('utf-8', 'replace').splitlines()
        for line in reversed(lines):
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get('type') != 'assistant':
                continue
            parts = [b.get('text', '') for b in (o.get('message', {}).get('content') or [])
                     if isinstance(b, dict) and b.get('type') == 'text']
            text = '\n'.join(p for p in parts if p).strip()
            if text:
                return text[:cap]
    except Exception:
        pass
    return None


def report_reminder(now):
    """If the most recent earlier working day has prompts but no daily report, say so (once per session start)."""
    try:
        cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
        if not cfg.get('remind_daily_report', True):
            return None
        today = now.strftime('%Y-%m-%d')
        days = sorted(d for d in os.listdir(os.path.join(ROOT, 'events')) if d < today and len(d) == 10)
        if not days:
            return None
        day = days[-1]
        if os.path.exists(os.path.join(ROOT, 'daily_reports', day + '.md')):
            return None
        has_prompt = any('"UserPromptSubmit"' in open(os.path.join(ROOT, 'events', day, f), encoding='utf-8').read()
                         for f in os.listdir(os.path.join(ROOT, 'events', day)) if f.endswith('.jsonl'))
        if not has_prompt:
            return None
        return (f'Research log: there is no daily report for {day} (the last working day with recorded prompts). '
                f'Before starting new work, offer to run the research-log skill for {day} so that the summary, '
                'decisions, unfinished work and next steps are written to Research_Log/daily_reports/.')
    except Exception:
        return None


def spawn(args):
    flags = 0x08000000 | 0x00000200 if os.name == 'nt' else 0  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, creationflags=flags, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def main():
    raw = sys.stdin.buffer.read().decode('utf-8', 'replace')
    d = json.loads(raw) if raw.strip() else {}
    now = datetime.datetime.now().astimezone()
    ev = d.get('hook_event_name', 'Unknown')
    sid = str(d.get('session_id', 'unknown'))
    rec = {'ts': now.isoformat(timespec='seconds'), 'event': ev, 'session_id': sid,
           'cwd': d.get('cwd'), 'transcript_path': d.get('transcript_path')}
    if d.get('agent_type'):
        rec['agent_type'] = d.get('agent_type')
    if ev == 'UserPromptSubmit':
        rec['prompt'] = redact(d.get('prompt'))
    elif ev in ('PostToolUse', 'PreToolUse'):
        ti = d.get('tool_input') or {}
        rec['tool_name'] = d.get('tool_name')
        rec['file_path'] = ti.get('file_path')
        if ti.get('command'):
            rec['command'] = redact(str(ti.get('command'))[:2000])
    elif ev in ('Stop', 'SubagentStop'):
        rec['response'] = redact(d.get('last_assistant_message') or last_assistant_text(d.get('transcript_path') or ''))
    elif ev == 'SessionStart':
        rec['source'] = d.get('source')
        rec['model'] = d.get('model')
        remind = report_reminder(now)
        if remind:                                         # shown to the agent as context at session start
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': remind}},
                             ensure_ascii=True))
    day = os.path.join(ROOT, 'events', now.strftime('%Y-%m-%d'))
    os.makedirs(day, exist_ok=True)
    with open(os.path.join(day, sid + '.jsonl'), 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')

    if ev in ('Stop', 'UserPromptSubmit'):
        try:
            cfg = json.load(open(os.path.join(ROOT, 'config.json'), encoding='utf-8'))
        except Exception:
            cfg = {}
        tools = os.path.join(ROOT, 'tools')
        if ev == 'Stop':
            spawn([sys.executable, os.path.join(tools, 'snapshot_artifacts.py')])
        # keep index.html current: rebuild on every prompt and answer
        spawn([sys.executable, os.path.join(tools, 'build_index.py')])
        # one capture per prompt and per answer; a short debounce avoids duplicates
        stamp = os.path.join(tools, '.last_capture')
        last = os.path.getmtime(stamp) if os.path.exists(stamp) else 0
        if cfg.get('capture_enabled', True) and time.time() - last >= cfg.get('capture_min_interval_sec', 3):
            open(stamp, 'w').close()
            who = (cfg.get('session_labels', {}).get(sid) or sid[:8])
            tag = ('prompt' if ev == 'UserPromptSubmit' else 'answer') + '_' + who
            spawn(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                   os.path.join(tools, 'capture_screen.ps1'), '-Tag', tag,
                   '-ProcessName', cfg.get('capture_window_process', 'WindowsTerminal')])

if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

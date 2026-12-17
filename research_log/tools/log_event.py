"""Claude Code hook collector: appends one JSON line per event to Research_Log/events.
Never blocks or fails the session: every error is swallowed and exit code is 0."""
import sys, os, re, json, time, datetime, subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from redact import redact
except Exception:
    redact = lambda t: '[not recorded: redact.py is missing]' if t else t
from store import append, load_cfg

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
        cfg = load_cfg()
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


# Commands that only look at things are not worth a line in the log.
LOOK_ONLY = set('''ls dir cat head tail less more grep rg find echo printf pwd cd wc type where which stat file sort uniq cut tr
true sleep date whoami tree du df get-childitem get-content select-string select-object where-object sort-object format-table
test-path get-location set-location get-process get-date get-command write-output measure-object start-sleep'''.split())
GIT_LOOK = {'status', 'log', 'diff', 'show', 'branch', 'remote', 'ls-files', 'rev-parse', 'blame'}


KIT = re.compile(r'Research_Log[\\/]+tools[\\/]', re.I)


def worth_logging(command):
    """False for pure look-around commands (ls, grep, git status, ...) and for the kit's own scripts.
    Every part of a chain is judged by itself: `python analysis.py && python .../milestone.py ...` is worth logging."""
    def quoted(m):                                         # ; && > inside quotes mean nothing; keep only what the text names
        inner = m.group()[1:-1]
        return 'Research_Log/tools/x.py' if KIT.search(inner) and not re.search(r'\s-', inner) else 'Q.py' if inner.lower().endswith(('.py', '.ps1')) else 'Q'
    text = re.sub(r'"[^"]*"|(?<![A-Za-z0-9])\'[^\']*\'', quoted, command)
    text = re.sub(r'\d?>{1,2}\s*(?:&\d|/dev/null|\$null|nul\b)|&>\s*/dev/null', ' ', text, flags=re.I)                  # output thrown away
    for part in re.split(r'[;|&\n]+', text):
        words = part.split()
        if not words:
            continue
        script = words[0]
        if re.match(r'(?:.*[\\/])?(?:python[\d.]*|py|pwsh|powershell)(?:\.exe)?$', script, re.I):
            script = next((w for w in words[1:] if KIT.search(w) or w.lower().endswith(('.py', '.ps1'))), '')
        if KIT.search(script):                             # the kit's own script is what runs here, not just mentioned
            continue
        if '>' in part and not re.search(r'[-=]>', part):
            return True                                    # writes a file
        first, rest = words[0].strip('("\'').lower(), [w.lower() for w in words[1:]]
        if first == 'git' and rest and rest[0] in GIT_LOOK and not (rest[0] in ('branch', 'remote') and len(rest) > 1 and rest[1] not in ('-a', '-r', '-v', '-vv', '--list')):
            continue
        if first in LOOK_ONLY and not (first == 'find' and {'-delete', '-exec', '-execdir', '-ok'} & set(rest)) and not (
                first == 'sort' and any(w.startswith(('-o', '--output')) for w in rest)):
            continue
        return True
    return False


HOWTO = ('python Research_Log/tools/milestone.py --title "<what happened, one line>" --summary "<2-4 sentences: what was done, '
         'key numbers, what it means>" --kind result|decision|problem|question|step --files <result files> --next "<next step>"')


def milestone_nudge(cfg, sid, day, now):
    """Enough happened in this session since its last milestone? Then return a reminder for the agent, else None.
    Everything is read back from the log itself, so there is no extra state to get out of step."""
    m = cfg.get('milestones', {})
    if not m.get('remind', True):
        return None
    since = ''
    try:
        for line in open(os.path.join(ROOT, 'milestones.jsonl'), encoding='utf-8'):
            r = json.loads(line)
            if r.get('session_id') == sid:
                since = max(since, r.get('ts', ''))
    except (OSError, ValueError):
        pass
    files, commands, first, nudged = set(), 0, None, ''
    for line in open(os.path.join(day, sid + '.jsonl'), encoding='utf-8'):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get('event') == 'MilestoneReminder':
            nudged = e['ts']
        if e.get('ts', '') <= since or e.get('event') != 'PostToolUse':
            continue
        first = first or e['ts']
        if e.get('file_path'):
            files.add(e['file_path'])
        elif e.get('command'):
            commands += 1
    if not first:
        return None
    age = lambda ts: (now - datetime.datetime.fromisoformat(ts)).total_seconds() / 60
    if nudged and age(nudged) < m.get('remind_gap_min', 15):
        return None
    if not (len(files) >= m.get('after_files', 4) or commands >= m.get('after_commands', 8) or age(first) >= m.get('after_minutes', 40)):
        return None
    append(os.path.join(day, sid + '.jsonl'), {'ts': now.isoformat(timespec='seconds'), 'event': 'MilestoneReminder', 'session_id': sid})
    return (f'Research log: since the last milestone of this session, {len(files)} files were written and {commands} commands were run. '
            f'If a meaningful step is finished (result, decision, problem found or solved), record it now, then carry on: {HOWTO}')


def context(ev, text):
    print(json.dumps({'hookSpecificOutput': {'hookEventName': ev, 'additionalContext': text}}, ensure_ascii=True))


def due(name, seconds):
    """Debounce: True when the stamp file is older than `seconds` (and renews it)."""
    stamp = os.path.join(ROOT, 'tools', name)
    if os.path.exists(stamp) and 0 <= time.time() - os.path.getmtime(stamp) < seconds:
        return False
    open(stamp, 'w').close()
    return True


def spawn(args):
    flags = 0x08000000 | 0x00000200 if os.name == 'nt' else 0  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, creationflags=flags, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def main():
    raw = sys.stdin.buffer.read().decode('utf-8', 'replace')
    d = json.loads(raw) if raw.strip() else {}
    now = datetime.datetime.now().astimezone()
    ev = d.get('hook_event_name', 'Unknown')
    failed = ev == 'PostToolUseFailure'                     # a failed command is part of the story too
    if failed:
        ev = 'PostToolUse'
    sid = str(d.get('session_id', 'unknown'))
    rec = {'ts': now.isoformat(timespec='seconds'), 'event': ev, 'session_id': sid,
           'cwd': d.get('cwd'), 'transcript_path': d.get('transcript_path')}
    if d.get('agent_type'):
        rec['agent_type'] = d.get('agent_type')
    if ev == 'UserPromptSubmit':
        rec['prompt'] = redact(d.get('prompt'))
        rec['prompt_id'] = d.get('prompt_id')              # a notification that arrives in mid-turn has the id of that turn
    elif ev in ('PostToolUse', 'PreToolUse'):
        ti = d.get('tool_input') or {}
        rec['tool_name'] = d.get('tool_name')
        if failed:
            rec['failed'] = True
            err = redact(str(d.get('error') or ''))         # the last lines of a traceback say what went wrong
            rec['error'] = err if len(err) <= 800 else err[:250] + '\n…\n' + err[-550:]
        rec['file_path'] = ti.get('file_path') or ti.get('notebook_path')
        if d.get('tool_name') == 'SendMessage':            # lets the flow diagram draw who handed work to whom
            rec['to'] = str(ti.get('to') or '')[:120]
            rec['message'] = redact(str(ti.get('message') or ''))[:400]
            if not rec['message']:
                return
        elif ti.get('command'):
            if not worth_logging(str(ti['command'])):
                return
            rec['command'] = redact(str(ti['command']))[:2000]
            rec['description'] = redact(str(ti.get('description') or ''))[:300]
            res = d.get('tool_response')
            job = res.get('backgroundTaskId') if isinstance(res, dict) else None
            if job:                                        # goes on in the background; its end is reported under the same id
                rec['job'] = str(job)
    elif ev in ('Stop', 'SubagentStop'):
        rec['response'] = redact(d.get('last_assistant_message') or last_assistant_text(d.get('transcript_path') or ''))
        if ev == 'Stop' and isinstance(d.get('background_tasks'), list):
            rec['running'] = [str(b.get('id')) for b in d['background_tasks'] if isinstance(b, dict)]
    elif ev == 'SessionStart':
        rec['source'] = d.get('source')
        rec['model'] = d.get('model')
    day = os.path.join(ROOT, 'events', now.strftime('%Y-%m-%d'))
    os.makedirs(day, exist_ok=True)
    append(os.path.join(day, sid + '.jsonl'), rec)         # first of all the record; everything after this is extra

    cfg = load_cfg()
    tools = os.path.join(ROOT, 'tools')
    captures = cfg.get('capture_enabled', True)
    if ev == 'SessionStart':
        notes = [report_reminder(now)]
        if cfg.get('milestones', {}).get('remind', True):
            notes.append('Research log: this project keeps a visual work flow. After every big event (a result or figure produced, a '
                         'decision, a problem found or solved, a long run finished) record a milestone in the language the user writes in: '
                         + HOWTO + (' The conversation was just compacted: if earlier work has no milestone yet, record it first.'
                                    if d.get('source') == 'compact' else ''))
        notes = [n for n in notes if n]
        if notes:                                          # shown to the agent as context at session start
            context('SessionStart', '\n'.join(notes))
    has_apps = captures and cfg.get('capture_apps') and os.path.exists(os.path.join(tools, 'rlog.py'))
    apps = lambda trigger: spawn([sys.executable, os.path.join(tools, 'rlog.py'), 'apps', '--trigger', trigger, '--session', sid])
    if ev in ('PostToolUse', 'UserPromptSubmit'):
        try:
            text = milestone_nudge(cfg, sid, day, now)
            if text:
                context(d['hook_event_name'], text)
        except Exception:                                  # a reminder must never cost us the recording below
            pass
    if ev == 'PostToolUse':
        if rec.get('command') and has_apps and due('.last_app_capture', cfg.get('app_capture_min_interval_sec', 20)):
            apps('command')                                # QuPath, browser tools: what did the command do on screen?
        if due('.last_live', cfg.get('live_refresh_sec', 20)):
            spawn([sys.executable, os.path.join(tools, 'build_flow.py'), '--today'])   # keeps the live view moving mid-turn
    if ev in ('Stop', 'UserPromptSubmit'):
        # one capture per prompt and per answer; a short debounce avoids duplicates
        if captures and due('.last_capture', cfg.get('capture_min_interval_sec', 3)):
            who = (cfg.get('session_labels', {}).get(sid) or sid[:8])
            tag = ('prompt' if ev == 'UserPromptSubmit' else 'answer') + '_' + who
            spawn(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                   os.path.join(tools, 'capture_screen.ps1'), '-Tag', tag,
                   '-ProcessName', cfg.get('capture_window_process', 'WindowsTerminal')])
        if ev == 'Stop' and has_apps:
            apps('answer')
        # keep the pages current; after an answer, version the result files first and give the captures time to land
        spawn([sys.executable, os.path.join(tools, 'build_index.py')] + (['--refresh'] if ev == 'Stop' else []))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass
    sys.exit(0)

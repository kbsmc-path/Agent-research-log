"""Imports OpenAI Codex CLI sessions of THIS project into the log (prompts, final answers, token totals).
Codex is not covered by the Claude Code hooks, so run this when you want its history in the timeline:

    python Research_Log/tools/import_codex.py            # sessions from today
    python Research_Log/tools/import_codex.py 2026-12-01 # sessions on or after a date

Reads ~/.codex/sessions/**/rollout-*.jsonl (local files only) and keeps sessions whose working
directory is this project. Re-running rewrites the same files, so nothing is duplicated."""
import os, sys, json, glob, datetime
from redact import redact

LOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(LOG)
since = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
norm = lambda p: os.path.normcase(os.path.normpath(p or ''))


def local(ts):
    return datetime.datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone().isoformat(timespec='seconds')


def main():
    root = os.path.expanduser('~/.codex/sessions')
    files = [p for p in glob.glob(os.path.join(root, '**', 'rollout-*.jsonl'), recursive=True)
             if os.path.basename(p)[8:18] >= since]
    done = 0
    for path in sorted(files):
        sid, cwd, rows, usage, model = None, None, [], None, None
        for line in open(path, encoding='utf-8', errors='replace'):
            try:
                o = json.loads(line)
            except Exception:
                continue
            t, p = o.get('type'), o.get('payload') if isinstance(o.get('payload'), dict) else {}
            if t == 'session_meta':
                sid, cwd = p.get('session_id') or p.get('id'), p.get('cwd')
                if norm(cwd) != norm(PROJ):
                    break
            elif t == 'response_item' and p.get('type') == 'message' and p.get('role') == 'user':
                text = '\n'.join(c.get('text', '') for c in (p.get('content') or []) if isinstance(c, dict)).strip()
                if text and not text.startswith('<'):          # skip injected context blocks
                    rows.append({'ts': local(o['timestamp']), 'event': 'UserPromptSubmit', 'prompt': redact(text)})
            elif t == 'event_msg' and p.get('type') == 'task_complete' and p.get('last_agent_message'):
                rows.append({'ts': local(o['timestamp']), 'event': 'Stop',
                             'response': redact(str(p['last_agent_message'])[:6000])})
            elif t == 'token_usage_record':
                usage, model = p.get('thread_token_usage') or usage, p.get('model') or model
        if not sid or norm(cwd) != norm(PROJ) or not rows:
            continue
        name = 'codex-' + sid
        by_day = {}
        for r in rows:
            by_day.setdefault(r['ts'][:10], []).append({**r, 'session_id': name, 'agent': 'codex', 'imported': True})
        for day, rs in by_day.items():
            d = os.path.join(LOG, 'events', day)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name + '.import.jsonl'), 'w', encoding='utf-8') as f:
                for r in rs:
                    f.write(json.dumps(r, ensure_ascii=False) + '\n')
        if usage:
            u = os.path.join(LOG, 'usage_codex.json')
            allu = json.load(open(u, encoding='utf-8')) if os.path.exists(u) else {}
            allu[name] = {'model': model, 'last': rows[-1]['ts'], **usage}
            json.dump(allu, open(u, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        done += 1
        print(name, len(rows), 'events', f"{rows[0]['ts'][:16]} ~ {rows[-1]['ts'][11:16]}")
    print(done, 'Codex session(s) imported for', PROJ)


if __name__ == '__main__':
    main()

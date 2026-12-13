"""Usage: python backfill_transcripts.py [YYYY-MM-DD]
One-off: rebuild prompt/response events from Claude Code transcripts for turns that
happened before the hooks were installed. Writes events/<date>/<session>.backfill.jsonl.
Skips any timestamp at or after the first hook-recorded event of the same session."""
import os, sys, json, glob, datetime

LOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import re
PROJ = os.path.dirname(LOG)
# Claude Code stores transcripts under ~/.claude/projects/<project path with every non-alphanumeric char as '-'>
TDIR = os.path.join(os.path.expanduser('~/.claude/projects'), re.sub(r'[^A-Za-z0-9]', '-', PROJ))
since = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in content):
            return None
        return '\n'.join(b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text')
    return None


for p in glob.glob(os.path.join(TDIR, '*.jsonl')):
    sid = os.path.basename(p)[:-6]
    hooked = []
    for hp in glob.glob(os.path.join(LOG, 'events', '*', sid + '.jsonl')):
        hooked += [json.loads(l)['ts'] for l in open(hp, encoding='utf-8') if l.strip()]
    cutoff = min(hooked) if hooked else '9999'
    out, pending = {}, None

    def emit(ts, rec):
        local = datetime.datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone()
        iso = local.isoformat(timespec='seconds')
        if iso[:10] < since or iso >= cutoff:
            return
        rec = {'ts': iso, 'session_id': sid, 'backfilled': True, **rec}
        out.setdefault(iso[:10], []).append(rec)

    for line in open(p, encoding='utf-8', errors='replace'):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get('isSidechain') or not o.get('timestamp'):
            continue
        if o.get('type') == 'user' and not o.get('isMeta'):
            t = text_of(o.get('message', {}).get('content'))
            if t and t.strip():
                if pending:
                    emit(*pending); pending = None
                emit(o['timestamp'], {'event': 'UserPromptSubmit', 'prompt': t.strip()})
        elif o.get('type') == 'assistant':
            t = text_of(o.get('message', {}).get('content'))
            if t and t.strip():
                pending = (o['timestamp'], {'event': 'Stop', 'response': t.strip()[:6000]})
    if pending:
        emit(*pending)
    for day, rows in out.items():
        d = os.path.join(LOG, 'events', day)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, sid + '.backfill.jsonl'), 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        first = next((r['prompt'] for r in rows if r['event'] == 'UserPromptSubmit'), '')
        print(sid, day, len(rows), 'events | first prompt:', first[:60].replace('\n', ' '))

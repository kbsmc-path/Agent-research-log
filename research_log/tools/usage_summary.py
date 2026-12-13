"""Token usage per session from local transcripts (Claude Code) and imported Codex totals -> Research_Log/usage.json.
Counts tokens only; it does not estimate cost."""
import os, re, sys, json, glob, datetime

LOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(LOG)
TDIR = os.path.join(os.path.expanduser('~/.claude/projects'), re.sub(r'[^A-Za-z0-9]', '-', PROJ))


def main():
    out = {}
    for p in glob.glob(os.path.join(TDIR, '*.jsonl')):
        sid, seen, tot, models, first, last, turns = os.path.basename(p)[:-6], set(), {}, set(), None, None, 0
        for line in open(p, encoding='utf-8', errors='replace'):
            try:
                o = json.loads(line)
            except Exception:
                continue
            ts = o.get('timestamp')
            if ts:
                first, last = first or ts, ts
            if o.get('type') == 'user' and not o.get('isMeta') and isinstance((o.get('message') or {}).get('content'), str):
                turns += 1
            m = o.get('message') or {}
            u = m.get('usage')
            if o.get('type') != 'assistant' or not u or m.get('id') in seen:
                continue                               # one API response is stored once per content block
            seen.add(m.get('id'))
            models.add(m.get('model'))
            for k in ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'):
                tot[k] = tot.get(k, 0) + int(u.get(k) or 0)
        if tot:
            out[sid] = {'agent': 'claude', 'models': sorted(x for x in models if x), 'api_responses': len(seen),
                        'first': first, 'last': last, **tot}
    cu = os.path.join(LOG, 'usage_codex.json')
    if os.path.exists(cu):
        for sid, u in json.load(open(cu, encoding='utf-8')).items():
            out[sid] = {'agent': 'codex', 'models': [u.get('model')], 'last': u.get('last'),
                        'input_tokens': u.get('input_tokens', 0), 'output_tokens': u.get('output_tokens', 0),
                        'cache_read_input_tokens': u.get('cached_input_tokens', 0),
                        'cache_creation_input_tokens': u.get('cache_write_input_tokens', 0)}
    json.dump({'generated': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'sessions': out},
              open(os.path.join(LOG, 'usage.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(out), 'sessions ->', os.path.join(LOG, 'usage.json'))


if __name__ == '__main__':
    main()

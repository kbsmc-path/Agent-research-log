"""End-to-end check in a throwaway folder: python tests/smoke_test.py  (no network, nothing outside the temp dir)."""
import json, os, subprocess, sys, tempfile, time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = []


def check(name, cond):
    ok.append(bool(cond))
    print(('PASS' if cond else 'FAIL'), name)


def run(args, stdin=None):
    return subprocess.run([sys.executable] + args, input=stdin, capture_output=True, text=True, encoding='utf-8')


with tempfile.TemporaryDirectory(prefix='rlk test ') as proj:           # path with a space on purpose
    os.makedirs(os.path.join(proj, 'outputs'))
    os.makedirs(os.path.join(proj, '.claude'))
    json.dump({'permissions': {'allow': ['Read']}}, open(os.path.join(proj, '.claude', 'settings.json'), 'w'))
    open(os.path.join(proj, 'outputs', 'fig.csv'), 'w').write('a')
    run([os.path.join(KIT, 'install.py'), proj])
    run([os.path.join(KIT, 'install.py'), proj])                         # second run must not duplicate hooks
    s = json.load(open(os.path.join(proj, '.claude', 'settings.json'), encoding='utf-8'))
    check('existing settings kept', s.get('permissions') == {'allow': ['Read']})
    check('5 hooks, no duplicates', sorted(len(v) for v in s['hooks'].values()) == [1] * 5)
    tools = os.path.join(proj, 'Research_Log', 'tools')
    cfg_path = os.path.join(proj, 'Research_Log', 'config.json')
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    cfg['capture_enabled'] = False                                       # keep the test off the screen
    json.dump(cfg, open(cfg_path, 'w', encoding='utf-8'))
    ev = {'hook_event_name': 'UserPromptSubmit', 'session_id': 's1', 'prompt': 'hello token=ghp_' + 'a' * 36}
    r = run([os.path.join(tools, 'log_event.py')], json.dumps(ev))
    check('hook exits 0 and prints nothing', r.returncode == 0 and not r.stdout)
    check('hook survives garbage input', run([os.path.join(tools, 'log_event.py')], 'not json').returncode == 0)
    day = os.listdir(os.path.join(proj, 'Research_Log', 'events'))[0]
    rec = json.loads(open(os.path.join(proj, 'Research_Log', 'events', day, 's1.jsonl'), encoding='utf-8').readline())
    check('prompt recorded', rec['prompt'].startswith('hello'))
    check('secret masked', '[REDACTED]' in rec['prompt'] and 'ghp_' not in rec['prompt'])
    check('first snapshot records the file', run([os.path.join(tools, 'snapshot_artifacts.py')]).stdout.startswith('1 '))
    check('unchanged file is not re-recorded', run([os.path.join(tools, 'snapshot_artifacts.py')]).stdout.startswith('0 '))
    time.sleep(1.1)
    open(os.path.join(proj, 'outputs', 'fig.csv'), 'w').write('b')
    run([os.path.join(tools, 'snapshot_artifacts.py')])
    copies = os.listdir(os.path.join(proj, 'Research_Log', 'artifacts', 'outputs', 'fig.csv'))
    check('overwritten file keeps both versions', len(copies) == 2)
    run([os.path.join(tools, 'build_index.py')])
    html = open(os.path.join(proj, 'Research_Log', 'index.html'), encoding='utf-8').read()
    check('index.html built with the prompt and the viewer', 'hello' in html and 'id="lb"' in html)
    jp = os.path.join(proj, 'Research_Log', 'days', day + '.html')
    check('daily journal page built', os.path.exists(jp))
    jh = open(jp, encoding='utf-8').read() if os.path.exists(jp) else ''
    check('journal shows the prompt as a turn', "class='turn" in jh and 'hello' in jh)
    check('main page links each prompt to its journal turn', f"days/{day}.html#t0" in html)
    # a previous working day without a report -> reminder at session start; with a report -> silent
    import datetime as _dt
    yday = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
    os.makedirs(os.path.join(proj, 'Research_Log', 'events', yday))
    open(os.path.join(proj, 'Research_Log', 'events', yday, 's0.jsonl'), 'w').write(json.dumps({'ts': yday + 'T10:00:00+00:00', 'event': 'UserPromptSubmit', 'session_id': 's0', 'prompt': 'old'}) + '\n')
    start = json.dumps({'hook_event_name': 'SessionStart', 'session_id': 's2', 'source': 'startup'})
    r1 = run([os.path.join(tools, 'log_event.py')], start)
    check('session start reminds about a missing daily report', 'additionalContext' in r1.stdout and yday in r1.stdout)
    os.makedirs(os.path.join(proj, 'Research_Log', 'daily_reports'), exist_ok=True)
    open(os.path.join(proj, 'Research_Log', 'daily_reports', yday + '.md'), 'w', encoding='utf-8').write('# r\n## 미완성 작업\n- [ ] one\n- [x] two\n')
    r2 = run([os.path.join(tools, 'log_event.py')], start)
    check('no reminder once the report exists', not r2.stdout.strip())
    run([os.path.join(tools, 'build_index.py')])
    rh = os.path.join(proj, 'Research_Log', 'daily_reports', yday + '.html')
    rtxt = open(rh, encoding='utf-8').read() if os.path.exists(rh) else ''
    check('daily report rendered as HTML with task boxes', 'sec-open' in rtxt and 'box todo' in rtxt and 'box done' in rtxt)
    check('usage summary runs', run([os.path.join(tools, 'usage_summary.py')]).returncode == 0)
    check('codex import runs (no sessions for this folder)', run([os.path.join(tools, 'import_codex.py')]).returncode == 0)
    check('watch --once runs', run([os.path.join(tools, 'watch.py'), '--once', '--no-capture']).returncode == 0)
    check('raw logs are git-ignored', 'events/' in open(os.path.join(proj, 'Research_Log', '.gitignore')).read())

print(f'{sum(ok)}/{len(ok)} passed')
sys.exit(0 if all(ok) else 1)

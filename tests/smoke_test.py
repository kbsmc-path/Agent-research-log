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
    check('6 hooks, no duplicates', sorted(len(v) for v in s['hooks'].values()) == [1] * 6)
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
    check('no report reminder once the report exists', 'daily report' not in r2.stdout)
    run([os.path.join(tools, 'build_index.py')])
    rh = os.path.join(proj, 'Research_Log', 'daily_reports', yday + '.html')
    rtxt = open(rh, encoding='utf-8').read() if os.path.exists(rh) else ''
    check('daily report rendered as HTML with task boxes', 'sec-open' in rtxt and 'box todo' in rtxt and 'box done' in rtxt)
    check('usage summary runs', run([os.path.join(tools, 'usage_summary.py')]).returncode == 0)
    check('codex import runs (no sessions for this folder)', run([os.path.join(tools, 'import_codex.py')]).returncode == 0)
    check('watch --once runs', run([os.path.join(tools, 'watch.py'), '--once', '--no-capture']).returncode == 0)

    # ---- commands, milestones, flow pages
    ld = os.path.join(proj, 'Research_Log')
    hook = lambda **k: run([os.path.join(tools, 'log_event.py')], json.dumps(k))
    tool = lambda name, sid='s1', **ti: hook(hook_event_name='PostToolUse', session_id=sid, tool_name=name, tool_input=ti)
    today = _dt.date.today().isoformat()
    tool('Bash', command='ls -la && git status')
    tool('Bash', command='python Research_Log/tools/milestone.py --title x')
    tool('Bash', command='python cluster.py outputs/fig.csv', description='run clustering')
    rows = [json.loads(x) for x in open(os.path.join(ld, 'events', today, 's1.jsonl'), encoding='utf-8')]
    cmds = [r['command'] for r in rows if r.get('command')]
    check('analysis command recorded, look-around commands are not', cmds == ['python cluster.py outputs/fig.csv'])
    outs = [tool('Write', file_path=os.path.join(proj, 'outputs', f'n{i}.csv')).stdout for i in range(6)]
    check('agent is reminded once to record a milestone', sum('milestone.py' in o for o in outs) == 1)
    ms = run([os.path.join(tools, 'milestone.py'), '--title', '군집 <b>완료</b>', '--summary', 'k=6 </script>', '--kind', 'result', '--files',
              os.path.join(proj, 'outputs', 'fig.csv'), '--session', 's1', '--no-refresh'])
    rec = json.loads(open(os.path.join(ld, 'milestones.jsonl'), encoding='utf-8').readlines()[-1])
    check('milestone recorded with a project-relative path', ms.returncode == 0 and rec['files'] == ['outputs/fig.csv'] and rec['kind'] == 'result')
    time.sleep(1.1)
    check('no reminder right after a milestone', 'milestone.py' not in tool('Write', file_path=os.path.join(proj, 'outputs', 'z.csv')).stdout)
    msg = 'please check cluster 3 in outputs/fig.csv and report back'
    tool('SendMessage', to='opus1', message=msg)
    hook(hook_event_name='UserPromptSubmit', session_id='s9', prompt=f'<cross-session-message from="lead">{msg}</cross-session-message>')
    run([os.path.join(tools, 'build_index.py')])
    raw = open(os.path.join(ld, 'data', today + '.js'), encoding='utf-8').read()
    day_js = json.loads(raw[len('RL_DAY('):raw.rindex(')')])
    check('flow data has the milestone attached to its turn', [(s['title'], s['turn'], s['auto']) for s in day_js['steps'] if not s['auto']] == [('군집 <b>완료</b>', 0, False)])
    check('flow links the message between sessions', any(e['kind'] == 'msg' for e in day_js['edges']))
    check('flow page and day index exist', all(os.path.exists(os.path.join(ld, p)) for p in ('flow.html', 'data/days.js')))
    check('--today refresh runs', run([os.path.join(tools, 'build_flow.py'), '--today']).returncode == 0)
    check('no temporary files left behind', not [f for _, _, fs in os.walk(ld) for f in fs if f.endswith('.tmp')])
    # ---- secrets in commands
    sys.path.insert(0, tools)
    from redact import redact
    X = 'Zq7kLm92xPw4'
    forms = [f'OPENAI_API_KEY={X} python a.py', f'export HF_TOKEN={X}', f'PGPASSWORD={X} psql', f'$env:DB_PASSWORD = "{X}"', f'tool --password {X}', f'curl -u me:{X} https://h',
             f'git clone https://me:{X}@host/r', '{"password": "%s"}' % X, f'curl -H "Authorization: Bearer {X}"', f'tool --token={X}', f"--client-secret '{X}'", f'Authorization: Basic {X}', f'DB_PASS={X}', f'mysql -u me -p{X} db', f'sshpass -p {X} ssh h',
             f'the password is {X}', f'set PASSWORD {X}', f'비밀번호: {X}', f'비번은 {X}입니다', f'암호={X}', f"PASSWORD='${X}'", f'https://{X}@host/r', f'https://h/a?key={X}', f'https://me:a@{X}@host',
             f'Cookie: session={X}', f'ConvertTo-SecureString "{X}" -AsPlainText', f'clientSecret: "{X}"', f'{{\\"password\\": \\"{X}\\"}}', f'내password={X}', f'--env=HF_TOKEN={X}', f'env: DB_PASSWORD={X}', f'os.environ["HF_TOKEN"] = "{X}"', f"os.environ['OPENAI_API_KEY']='{X}'", f'os.environ.setdefault("API_KEY", "{X}")', f'os.getenv("HF_TOKEN", "{X}")',
             f'pw: {X}', f'PW={X}', f'비번 {X}', f'비밀번호 {X} 입니다', f'비밀번호는{X}', f'my password is: {X}', f'ssh_pass={X}', 'AWS_SESSION_TOKEN=' + X * 90, f'run: "export API_KEY={X}"']
    check('short password masked', 'ab12' not in redact('password: ab12'))
    check('secrets are masked in the usual command forms', not [f for f in forms if X in redact(f)])
    plain = ['python train.py --max-tokens 4096000', 'the token is stored elsewhere', 'key = os.environ["API_KEY"]', 'python a.py --in outputs/patches.csv', 'basic understanding of cells',
             'token_count = 123456', '--token-limit 200000', 'cls_token=embedding[:,0]', 'pad_token_id=50256', 'token = get_token()', 'password = getpass.getpass()', 'f(api_key=args.api_key, x=1)',
             'pwd=/c/Users/x', 'OLDPWD=/home/x', '--pwd /home/x', 'secretary: Johnson', 'secretion=measured', 'secretory_score = 0.82', '--secretome-file a.csv', 'The secret: always save', 'password: required',
             'PASSWORD=$PASSWORD', '토큰: 4096', '암호: 없음', 'the token is stored elsewhere', 'http://127.0.0.1:5000/a@b', 'TOKEN_FILE=secrets/token.txt', 'pass_rate = 0.95', 'pass_threshold: 0.5', 'low_pass_filter = butterworth', 'first_pass: complete', 'pw = 0.8', 'token: cls', '토큰은 [CLS] 로 시작', 'api_key_env: OPENAI', '비밀번호 확인 화면', '["password", "username"]']
    check('ordinary text stays readable', [redact(p) for p in plain] == plain)
    slow = []
    for text in ('_' * 200000, 'a' * 200000, 'http x ' * 28000, 'aB3-_' * 40000, '-----BEGIN PRIVATE KEY-----' * 7000, '://' * 60000, 'password' * 25000, '"' * 200000, 'token is ' * 22000, 'curl -' * 30000, 'a=' * 100000, 'token=' * 33000):
        t = time.time(); redact(text); slow.append(time.time() - t)
    check(f'masking stays fast on 200 KB of anything (slowest {max(slow):.1f} s)', max(slow) < 4)
    # ---- which commands are logged
    sys.path.insert(0, tools)
    from log_event import worth_logging as wl
    yes = ['python a.py && python Research_Log/tools/milestone.py --title x', 'find . -name "*.tmp" -delete', 'git branch -D old', 'sort -o a.csv a.csv', 'echo 1 > a.txt', '"C:/py/python.exe" a.py', 'git commit -m "fix Research_Log/tools/log_event.py"', 'python a.py --note "see Research_Log/tools/x"', "echo don't && python a.py && echo it's done"]
    no = ['ls 2>&1 | head', 'grep -n "a > b; c" x.py', 'cd p && git status', 'python "C:/p q/Research_Log/tools/milestone.py" --title "a; b && c"', 'cat a 2>/dev/null', 'git branch -a', 'powershell -NoProfile -ExecutionPolicy Bypass -File Research_Log/tools/capture_screen.ps1']
    check('chains and writing commands are logged', [c for c in yes if not wl(c)] == [])
    check('looking around is not logged', [c for c in no if wl(c)] == [])
    # ---- robustness of the hook
    tool('Bash', sid='p', command='python z.py', description='half an emoji \ud83d')
    hook(hook_event_name='PostToolUseFailure', session_id='p', tool_name='Bash', tool_input={'command': 'python broken.py'}, error='Traceback' + ' line' * 400 + ' ValueError: boom')
    rows = [json.loads(x) for x in open(os.path.join(ld, 'events', today, 'p.jsonl'), encoding='utf-8')]
    check('broken characters do not lose the event', len(rows) == 2)
    check('failed command recorded with its error', rows[1].get('failed') is True and 'boom' in rows[1]['error'])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(lambda i: tool('Bash', sid='many', command=f'python j{i}.py'), range(96)))
    many = [json.loads(x) for x in open(os.path.join(ld, 'events', today, 'many.jsonl'), encoding='utf-8')]
    check('96 hooks, 12 at a time: none lost', len({r['command'] for r in many if r.get('command')}) == 96)
    raw_cfg = open(cfg_path, encoding='utf-8').read()
    from store import load_cfg
    open(cfg_path, 'w', encoding='utf-8-sig').write(raw_cfg)
    check('config with BOM is read', load_cfg().get('capture_enabled') is False and load_cfg().get('title'))
    open(cfg_path, 'w', encoding='utf-8').write('{broken')
    check('unreadable config means no captures', load_cfg()['capture_enabled'] is False)
    open(cfg_path, 'w', encoding='utf-8').write(raw_cfg[:-1].rstrip().rstrip('}') + ', "milestones": false}')
    hook(hook_event_name='SessionStart', session_id='ms', source='startup')
    check('"milestones": false keeps the session start event', os.path.exists(os.path.join(ld, 'events', today, 'ms.jsonl')))
    open(cfg_path, 'w', encoding='utf-8').write(raw_cfg)
    # ---- the diagram must not claim things that are not so
    def scene(day, events=(), arts=(), marks=(), caps=()):
        # One made-up day. events: (time, session, event, fields); arts: (time, path, text)
        import shutil
        for d in ('events', 'screens', 'artifacts', 'data', 'days'):
            shutil.rmtree(os.path.join(ld, d), ignore_errors=True)
        for f in ('artifacts.jsonl', 'milestones.jsonl', 'captures.jsonl'):
            open(os.path.join(ld, f), 'w').close()
        def at(t):
            d, _, t = t.rpartition(' ')
            return _dt.datetime.fromisoformat(f'{d or day}T{t}:00').astimezone().isoformat(timespec='seconds')
        def add(p, r):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'a', encoding='utf-8').write(json.dumps(r) + '\n')
        for t, sid, ev, k in events:
            add(os.path.join(ld, 'events', at(t)[:10], sid + '.jsonl'), {'ts': at(t), 'event': ev, 'session_id': sid, **k})
        for n, (t, path) in enumerate(arts):
            copy = f'artifacts/{path}/{n}{os.path.splitext(path)[1]}'
            os.makedirs(os.path.dirname(os.path.join(ld, copy)), exist_ok=True); open(os.path.join(ld, copy), 'w').close()
            add(os.path.join(ld, 'artifacts.jsonl'), {'ts': at(t), 'modified': at(t), 'path': path, 'size': 1, 'copy': copy})
        for m in marks:
            add(os.path.join(ld, 'milestones.jsonl'), {**m, 'ts': at(m['ts'])})
        for t, sid in caps:
            rel = f"screens/{at(t)[:10]}/{at(t)[11:19].replace(':', '')}_app_QuPath.png"
            os.makedirs(os.path.dirname(os.path.join(ld, rel)), exist_ok=True); open(os.path.join(ld, rel), 'w').close()
            add(os.path.join(ld, 'captures.jsonl'), {'ts': at(t), 'path': rel, 'app': 'QuPath', 'session_id': sid})
        r = run([os.path.join(tools, 'build_flow.py')])
        raw = open(os.path.join(ld, 'data', day + '.js'), encoding='utf-8').read() if r.returncode == 0 else 'RL_DAY({})'
        return json.loads(raw[7:raw.rindex(')')])
    P, S, U = 'UserPromptSubmit', 'Stop', 'PostToolUse'
    ask, bash = (lambda t, s, p: (t, s, P, {'prompt': p})), (lambda t, s, c: (t, s, U, {'tool_name': 'Bash', 'command': c}))
    files_of = lambda d: [(e['a'], e['b']) for e in d['edges'] if e['kind'] == 'file']
    D1, D2 = '2026-01-10', '2026-01-11'
    d = scene(D1, [ask('09:00', 'a', 'make it'), ask('10:00', 'b', 'look at cells.csv'), ('10:05', 'b', S, {'response': 'ok'}), ('12:00', 'a', S, {'response': 'done'})], [('11:50', 'outputs/cells.csv')])
    check('no link to a file that did not exist yet', files_of(d) == [])
    d = scene(D1, [ask('09:00', 'a', 'slide A'), ('09:10', 'a', S, {}), ask('10:00', 'a', 'slide B'), bash('10:05', 'a', 'python x.py outputs/slideB/result.csv'), ('10:06', 'a', S, {})], [('09:05', 'outputs/slideA/result.csv')])
    check('no link between files that only share a base name', files_of(d) == [])
    d = scene(D1, [ask('09:00', 'a', 'extract'), ('09:10', 'a', S, {}), ask('10:00', 'b', './outputs/clusters.csv를 확인해줘'), ('10:06', 'b', S, {})], [('09:05', 'outputs/clusters.csv')])
    check('real use of an earlier file is linked', files_of(d) == [(0, 1)])
    d = scene(D1, [ask('09:00', 'a', 'x'), ask('09:01', 'b', 'y'), ('09:30', 'a', S, {}), ('09:31', 'b', S, {})], [('09:10', 'outputs/plot.png')])
    check('file that could belong to two turns is marked and not linked', files_of(d) == [] and all(f['shared'] for t in d['turns'] for f in t['files']))
    d = scene(D1, [ask('09:00', 'a', 'x'), ('14:30', 'a', S, {})], [('11:00', 'outputs/plot.png')], [{'id': 'm1', 'ts': '10:00', 'session_id': 'a', 'title': 'before', 'files': ['outputs/plot.png']}, {'ts': '10:10', 'session_id': 'a', 'title': 'no id'}], [('14:00', 'a')])
    check('later capture stays with the turn, not with an old milestone', d['steps'][0]['caps'] == [] and len(d['turns'][0]['caps']) == 1)
    check('a newer picture on a milestone says so', bool(d['steps'][0]['figs'][0]['late']))
    check('milestone line without id does not stop the build', len(d['steps']) == 2)
    d = scene(D1, [('09:00', 'a', P, {'prompt': 'x'}), ('09:01', 'a', U, {'tool_name': 'SendMessage', 'to': 'z', 'message': 'look'}), ask('09:02', 'b', '<cross-session-message from="c">please look again</cross-session-message>')])
    check('short messages are not matched by accident', d['edges'] == [])
    d = scene(D1, [ask('22:00', 'a', 'night run'), bash(D2 + ' 01:00', 'a', 'python n.py'), (D2 + ' 02:00', 'a', S, {'response': 'done'})], [(D2 + ' 01:10', 'outputs/night.png')], [{'id': 'n', 'ts': D2 + ' 01:30', 'session_id': 'a', 'title': 'night'}], [(D2 + ' 01:05', 'a')])
    t0 = d['turns'][0]
    check('work after midnight stays with its turn', len(t0['files']) == 1 and len(t0['caps']) == 1 and [s['turn'] for s in d['steps']] == [0] and len(d['steps'][0]['caps']) == 1)
    wr = lambda t, s, p: (t, s, U, {'tool_name': 'Write', 'file_path': os.path.join(proj, *p.split('/'))})
    has = lambda t: [(f['path'], f['direct']) for f in t['files'] if f['copy']]
    D3 = '2026-01-12'
    d = scene(D1, [ask('09:00', 'a', 'x'), wr('09:01', 'a', 't.csv'), ('09:02', 'a', S, {}), ask(D3 + ' 09:00', 'a', 'again'), (D3 + ' 09:01', 'a', S, {})], [('09:01', 't.csv'), (D2 + ' 12:00', 't.csv')])
    check('a change days later is not claimed by an old turn', has(d['turns'][0]) == [('t.csv', True)])
    d = scene(D1, [ask('09:00', 'a', 'x'), wr('09:01', 'a', 't.csv'), ('09:02', 'a', S, {}), ask('09:58', 'b', 'run'), bash('10:01', 'b', 'python r.py'), ('10:02', 'b', S, {}), ask('11:00', 'a', 'y')], [('09:01', 't.csv'), ('10:00', 't.csv')])
    check('"written directly" needs a write at that time', [has(t) for t in d['turns']] == [[('t.csv', True)], [('t.csv', False)], []])
    d = scene(D1, [ask('09:00', 'a', 'x'), wr('09:01', 'a', 'src/cluster.py'), ('09:02', 'a', S, {}), ask('09:05', 'b', 'run'), bash('09:06', 'b', 'python src/cluster.py'), ('09:07', 'b', S, {})])
    check('a script that is not versioned still links to the turn that runs it', files_of(d) == [(0, 1)])
    d = scene(D1, [ask('09:00', 'a', 'x'), ('09:10', 'a', S, {}), ask('10:00', 'b', 'write'), bash('10:01', 'b', 'python b.py --out outputs/cells.csv'), ('10:02', 'b', S, {})], [('09:05', 'outputs/cells.csv')])
    check('an output name is not a use', files_of(d) == [])
    d = scene(D1, [ask('09:00', 'a', 'x'), ('09:10', 'a', S, {}), ask('10:00', 'b', 'y'), bash('10:01', 'b', 'cd outputs/slideB && python p.py result.csv'), ('10:02', 'b', S, {})], [('09:05', 'outputs/slideA/result.csv')])
    check('cd is taken into account', files_of(d) == [])
    d = scene(D1, [ask('10:00', 'b', 'write the text'), ('10:05', 'b', S, {}), ask('11:00', 'b', 'use outputs/figure.png'), ('11:01', 'b', S, {})], [('10:02', 'outputs/figure.png')])
    check('who made it known by time only: the link is marked as a guess', [(e['sure']) for e in d['edges']] == [False] and d['turns'][0]['files'][0]['sure'] is False)
    d = scene(D2, [ask(D1 + ' 23:00', 'a', 'night'), ('02:00', 'a', S, {}), ask('00:30', 'b', 'early'), ('01:30', 'b', S, {})], [('01:00', 'outputs/figure.png')])
    check('shared is seen across midnight', [f['shared'] for t in d['turns'] for f in t['files']] == [True])
    d = scene(D1, [ask('22:00', 'a', 'night'), bash('23:00', 'a', 'python long.py')], marks=[{'id': 'm', 'ts': D2 + ' 01:30', 'session_id': 'a', 'title': 'still running'}])
    check('milestone long after the last event stays with its turn', [s['turn'] for s in d['steps'] if not s['auto']] == [0])
    d = scene(D1, [ask('09:00', 'a', 'x'), ask('09:10', 'a', 'y'), ('09:20', 'a', S, {})], caps=[('09:10', 'a')])
    check('a capture belongs to one turn only', [len(t['caps']) for t in d['turns']] == [0, 1])
    d = scene(D1, [ask('09:00', 'a', 'x'), ('09:10', 'a', S, {'response': 'started'}), bash('09:20', 'a', 'python more.py')])
    check('work after an answer counts as busy', d['turns'][0]['stopped'] is False)
    # ---- background jobs: figures that appear after the answer
    note = lambda t, s, job, st='completed', **k: (t, s, P, {'prompt': f'<task-notification>\n<task-id>{job}</task-id>\n<status>{st}</status>\n<summary>Background command "x" {st}</summary>\n</task-notification>', **k})
    bgjob = lambda t, s, c, job: (t, s, U, {'tool_name': 'Bash', 'command': c, 'description': 'long run', 'job': job})
    owners = lambda d: [(t['kind'], [(f['path'], f['shared'], f['bg']) for f in t['files']]) for t in d['turns']]
    png, run_it = 'outputs/umap.png', [ask('09:00', 'a', 'run it'), bgjob('09:01', 'a', 'python long.py', 'j1'), ('09:02', 'a', S, {'response': 'started', 'running': ['j1']})]
    d = scene(D1, run_it + [note('11:00', 'a', 'j1'), ('11:02', 'a', S, {'response': 'six clusters', 'running': []})], [('10:30', png)])
    check('figure of a background job is on the card of its end', owners(d) == [('prompt', []), ('job', [(png, False, True)])])
    check('... which is linked to the turn that started it', [(e['a'], e['b'], e['names']) for e in d['edges'] if e['kind'] == 'job'] == [(0, 1, ['long run'])])
    check('... and is in the big picture as well', [(s['turn'], len(s['figs'])) for s in d['steps']] == [(1, 1)])
    jh = open(os.path.join(ld, 'days', D1 + '.html'), encoding='utf-8').read() if not run([os.path.join(tools, 'build_index.py')]).returncode else ''
    check('journal shows it too, and the timeline leads there', "k-job' id='t1'" in jh and f"days/{D1}.html#t1" in open(os.path.join(ld, 'index.html'), encoding='utf-8').read())
    d = scene(D1, run_it, [('10:30', png)])
    check('end never reported: the figure stays with the turn that started the job', owners(d) == [('prompt', [(png, False, True)])] and d['steps'][0]['ts'][11:16] == '10:30')
    d = scene(D1, run_it + [ask('10:00', 'a', 'other work'), bash('10:29', 'a', 'python other.py'), ('10:40', 'a', S, {'running': ['j1']}), note('11:00', 'a', 'j1'), ('11:02', 'a', S, {})], [('10:30', png)])
    check('another turn was working as well: marked, not claimed', owners(d) == [('prompt', []), ('prompt', [(png, True, False)]), ('job', [(png, True, True)])])
    d = scene(D1, run_it + [ask('10:00', 'a', 'a question'), ('10:40', 'a', S, {'response': 'an answer', 'running': ['j1']}), note('11:00', 'a', 'j1'), ('11:02', 'a', S, {})], [('10:30', png)])
    check('a turn that only talked did not make the figure', owners(d) == [('prompt', []), ('prompt', []), ('job', [(png, False, True)])])
    d = scene(D1, [ask('09:00', 'a', 'run'), bgjob('09:01', 'a', 'python long.py --out outputs/umap.png', 'j1'), ('09:02', 'a', S, {}), ask('10:00', 'b', 'other'), bash('10:29', 'b', 'python other.py'), ('10:40', 'b', S, {}), note('11:00', 'a', 'j1'), ('11:02', 'a', S, {})], [('10:30', png)])
    check('the command names the figure: certain', owners(d) == [('prompt', []), ('prompt', []), ('job', [(png, False, True)])] and d['turns'][2]['files'][0]['sure'])
    d = scene(D1, [('09:00', 'a', P, {'prompt': 'run both', 'prompt_id': 'p'}), bgjob('09:01', 'a', 'python long.py', 'j1'), note('09:20', 'a', 'j1', prompt_id='p'), bash('09:30', 'a', 'python next.py'), ('09:40', 'a', S, {'response': 'done'})], [('09:10', png), ('09:35', 'outputs/b.png')])
    check('a notification in mid-turn does not split the turn', [(t['kind'], len(t['files']), len(t['cmds']), len(t['answers'])) for t in d['turns']] == [('prompt', 2, 2, 1)])
    d = scene(D1, run_it + [ask('10:00', 'a', 'stop it'), ('10:05', 'a', S, {'running': []})], [('10:30', png)])
    check('nothing is claimed for a job that was stopped', owners(d) == [('prompt', []), ('prompt', [])])
    d = scene(D1, [ask('22:00', 'a', 'night'), bgjob('22:01', 'a', 'python n.py', 'j1'), ('22:02', 'a', S, {'running': ['j1']}), note(D2 + ' 03:00', 'a', 'j1', 'failed'), (D2 + ' 03:01', 'a', S, {})], [(D2 + ' 02:00', png)])
    d2 = json.loads(open(os.path.join(ld, 'data', D2 + '.js'), encoding='utf-8').read()[7:].rsplit(')', 1)[0])
    check('job over midnight: card on the day it ended', owners(d2) == [('job', [(png, False, True)])] and d2['turns'][0]['status'] == 'failed' and d['turns'][0]['jobs'][0]['end'][:10] == D2)
    d = scene(D1, [ask('09:00', 'a', 'run'), bash('09:01', 'a', 'nohup python long.py > log.txt 2>&1 &'), ('09:02', 'a', S, {})], [('10:30', png), (D2 + ' 12:00', 'outputs/c.png')])
    check('job detached by the shell: kept for a day, as a guess', owners(d) == [('prompt', [(png, False, True)])] and not d['turns'][0]['files'][0]['sure'])
    d = scene(D1, [ask('09:00', 'a', 'x'), ('09:00', 'a', S, {}), ask('09:00', 'a', 'y'), ('09:05', 'a', S, {})], [('09:01', png)])
    check('the next prompt ends the turn before it', owners(d) == [('prompt', []), ('prompt', [(png, False, False)])])
    hook(hook_event_name='PostToolUse', session_id='bg', tool_name='Bash', tool_input={'command': 'python l.py', 'run_in_background': True}, tool_response={'stdout': '', 'backgroundTaskId': 'b0e2opwfv'})
    hook(hook_event_name='Stop', session_id='bg', last_assistant_message='ok', background_tasks=[{'id': 'b0e2opwfv', 'type': 'shell', 'command': 'python l.py'}])
    rows = [json.loads(x) for x in open(os.path.join(ld, 'events', today, 'bg.jsonl'), encoding='utf-8')]
    check('hook records the job and what is still running', rows[0].get('job') == 'b0e2opwfv' and rows[1].get('running') == ['b0e2opwfv'])
    # ---- upgrade of an older install
    old = json.load(open(os.path.join(proj, '.claude', 'settings.json'), encoding='utf-8'))
    old['hooks']['PostToolUse'][0]['matcher'] = 'Write|Edit'
    json.dump(old, open(os.path.join(proj, '.claude', 'settings.json'), 'w', encoding='utf-8'))
    c = json.load(open(cfg_path, encoding='utf-8')); c.pop('milestones'); c['title'] = 'Mine'
    json.dump(c, open(cfg_path, 'w', encoding='utf-8'))
    open(os.path.join(ld, '.gitignore'), 'w').write('events/\nmy-own-line')
    gi_path = os.path.join(ld, '.gitignore')
    open(gi_path, 'ab').write('\n# 메모'.encode('cp949'))
    st = json.load(open(os.path.join(proj, '.claude', 'settings.json'), encoding='utf-8'))
    st['hooks']['PostToolUse'][0]['hooks'].append({'type': 'command', 'command': 'my-formatter'})
    open(os.path.join(proj, '.claude', 'settings.json'), 'w', encoding='utf-8-sig').write(json.dumps(st))
    out = run([os.path.join(KIT, 'install.py'), proj])
    s = json.load(open(os.path.join(proj, '.claude', 'settings.json'), encoding='utf-8'))
    c = json.load(open(cfg_path, encoding='utf-8'))
    gi = open(gi_path, encoding='cp949').read().splitlines()
    groups = [(g['matcher'], [h['command'].split('/')[-1].strip('"') for h in g['hooks']]) for g in s['hooks']['PostToolUse']]
    check('upgrade widens only our own hook', groups[0] == ('Write|Edit', ['my-formatter']) and 'Bash' in groups[1][0] and groups[1][1] == ['log_event.py'])
    open(os.path.join(proj, '.claude', 'settings.json'), 'w').write('{oops')
    bad = run([os.path.join(KIT, 'install.py'), proj])
    check('broken settings.json: clear message, nothing changed', bad.returncode == 1 and 'Nothing was installed' in bad.stdout and not bad.stderr)
    check('upgrade adds new settings and keeps own ones', 'milestones' in c and c['title'] == 'Mine' and c['capture_enabled'] is False)
    check('upgrade extends .gitignore', 'my-own-line' in gi and 'captures.jsonl' in gi and gi.count('events/') == 1)
    check('raw logs are git-ignored', 'events/' in open(os.path.join(proj, 'Research_Log', '.gitignore')).read())

print(f'{sum(ok)}/{len(ok)} passed')
sys.exit(0 if all(ok) else 1)

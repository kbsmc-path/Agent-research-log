"""App capture against real windows: python tests/test_capture.py   (Windows, needs tkinter; no network)
Add --browser to also test Chrome and Edge, started with a throwaway profile and dummy pages.

Opens small windows of its own for about 30 seconds, with a random title. Only these can match, so nothing else on
the screen is ever captured. Everything is written to a temp folder."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, time, uuid

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = []

WINDOW = r'''
import ctypes, sys, threading, time, tkinter as tk
ctypes.windll.user32.SetProcessDPIAware()
root = tk.Tk(); root.title(sys.argv[1]); root.geometry('480x320+60+60')
c = tk.Canvas(root, bg='#c81e1e', highlightthickness=0); c.pack(fill='both', expand=True)
def do(line):
    word, _, arg = line.strip().partition(' ')
    if word == 'color': c.configure(bg=arg)
    elif word == 'dot': c.create_rectangle(10, 10, 14, 24, fill='white', outline='')
    elif word == 'box': c.create_rectangle(100, 100, 220, 220, fill='white', outline='')
    elif word == 'title': root.title(arg)
    elif word == 'iconify': root.iconify()
    elif word == 'show': root.deiconify()
    elif word == 'second':
        t = tk.Toplevel(root); t.title(arg); t.geometry('400x300+600+60'); t.configure(bg='#1e1ec8')
        tk.Label(t, text='second').pack()
    elif word == 'cover':
        t = tk.Toplevel(root); t.title(arg); t.geometry('700x500+20+20'); t.configure(bg='#00ff00')
        t.attributes('-topmost', True); tk.Label(t, text='private chat').pack(); root.cover = t
    elif word == 'uncover': root.cover.destroy()
    elif word == 'hang': root.after(10, lambda: time.sleep(float(arg)))
    root.update(); print('done', flush=True)
def read():
    for line in sys.stdin: root.after(0, do, line)
    root.after(0, root.destroy)
threading.Thread(target=read, daemon=True).start()
root.after(300, lambda: print('done', flush=True))
root.mainloop()
'''


def check(name, cond, detail=''):
    ok.append(bool(cond))
    print('PASS' if cond else 'FAIL', name, '' if cond else detail)


def main():
    import tkinter
    tag = 'RLK' + uuid.uuid4().hex[:10]
    tmp = tempfile.mkdtemp(prefix='rlk 캡처 ')                           # space and Korean in the path on purpose
    log = os.path.join(tmp, 'Research_Log')
    shutil.copytree(os.path.join(KIT, 'research_log', 'tools'), os.path.join(log, 'tools'), ignore=shutil.ignore_patterns('__pycache__'))
    tool = os.path.join(log, 'tools', 'rlog.py')
    caps = os.path.join(log, 'captures.jsonl')

    def config(apps, **more):
        with open(os.path.join(log, 'config.json'), 'w', encoding='utf-8') as f:
            json.dump(dict({'capture_enabled': True, 'capture_apps': apps}, **more), f)

    def cli(*args):
        r = subprocess.run([sys.executable, tool] + list(args), capture_output=True, text=True, encoding='utf-8')
        cli.codes.append(r.returncode)
        return r.stdout.splitlines()
    cli.codes = []

    def records():
        return [json.loads(x) for x in open(caps, encoding='utf-8')] if os.path.exists(caps) else []

    def settle():
        time.sleep(0.5)

    win = subprocess.Popen([sys.executable, '-c', WINDOW, tag + ' 한글 main'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))

    def tell(line):
        win.stdin.write(line + '\n')
        win.stdin.flush()
        win.stdout.readline()
        settle()

    try:
        win.stdout.readline()
        settle()
        app = {'name': 'Test App!', 'process': 'python*', 'title': tag + '*main'}
        config([app])

        # ---- a picture and its record
        out = cli('shot', 'test app!', '--note', 'after 검출 token=abcdef123456', '--session', 'S1')
        rec = (records() or [{}])[0]
        path = os.path.join(log, *rec.get('path', 'none').split('/'))
        check('shot saves a picture', len(out) == 1 and out[0].startswith('saved: ') and os.path.exists(path), out)
        check('record has the agreed fields', set(rec) == {'ts', 'path', 'app', 'title', 'trigger', 'note', 'session_id', 'sha256'}, rec)
        check('path and app name follow the contract', re.fullmatch(r'screens/\d{4}-\d\d-\d\d/\d{6}_app_TestApp\.png', rec.get('path', '')), rec)
        check('session, title and time recorded', rec.get('session_id') == 'S1' and '한글' in rec.get('title', '')
              and datetime.datetime.fromisoformat(rec['ts']).tzinfo is not None, rec)
        check('secret in the note is masked', 'abcdef123456' not in rec.get('note', '') and '검출' in rec.get('note', ''), rec)
        check('sha256 matches the file', hashlib.sha256(open(path, 'rb').read()).hexdigest() == rec.get('sha256'))
        tk = tkinter.Tk()
        tk.withdraw()

        def colours(p):
            img = tkinter.PhotoImage(master=tk, file=p)
            w, h = img.width(), img.height()
            return (w, h), [img.get(x, y) for x, y in ((w // 2, h // 2), (w // 4, h * 3 // 4), (w * 3 // 4, h * 3 // 4))]
        size, px = colours(path)
        check('picture shows the window content', size[0] >= 480 and all(p == (200, 30, 30) for p in px), (size, px))

        # ---- unchanged pictures are skipped
        check('unchanged window is skipped', cli('apps', '--trigger', 'answer')[0].startswith('unchanged') and len(records()) == 1)
        tell('dot')
        check('a cursor-sized change is skipped', cli('apps', '--trigger', 'answer')[0].startswith('unchanged'))
        tell('box')
        check('a real change is saved', cli('apps', '--trigger', 'answer')[0].startswith('saved') and records()[-1]['trigger'] == 'answer')
        n = len(records())
        check('unchanged: skipped without a note, kept with one', cli('shot', 'Test App!')[0].startswith('unchanged')
              and cli('shot', 'Test App!', '--note', 'keep this')[0].startswith('saved') and records()[-1]['note'] == 'keep this')
        n = len(records())
        a, b = cli('shot', 'Test App!', '--force'), cli('shot', 'Test App!', '--force')
        check('--force saves, files are never overwritten', len(records()) == n + 2 and a != b and len({r['path'] for r in records()}) == n + 2)

        # ---- what must not be captured
        tell('cover ' + tag + ' other')
        tell('color #1e7896')
        out = cli('apps', '--trigger', 'command')
        px = colours(out[0][len('saved: '):])[1] if out and out[0].startswith('saved') else out
        check('a window on top is not in the picture', px and all(p != (0, 255, 0) for p in px) and px[1] == (30, 120, 150), px)
        tell('uncover')
        n = len(records())
        config([dict(app, title=tag + ' nothing like this')])
        check('no match: nothing saved, no full-screen fallback', cli('apps', '--trigger', 'answer') == [] and len(records()) == n)
        tell('color #444444')
        config([{'name': 'Any', 'process': '*', 'title': ''}, {'name': 'Any2', 'process': '*', 'title': '*'}, {'name': 'Any3', 'process': '', 'title': ''}, {'name': 'x'}, 'junk'])
        check('settings that match everything are refused', cli('apps', '--trigger', 'answer') == [] and len(records()) == n)
        config([app], capture_enabled=False)
        check('capture_enabled: false stops it', cli('shot', 'Test App!')[0].startswith('skipped') and len(records()) == n)
        config([app])
        tell('iconify')
        check('minimized window is skipped', 'minimized' in cli('shot', 'Test App!')[0] and len(records()) == n)
        tell('show')

        # ---- several windows
        tell('second ' + tag + ' second main')
        tell('color #643c14')
        out = cli('apps', '--trigger', 'answer')
        check('all windows of an app are captured', [x[:5] for x in out] == ['saved'] * 2 and len({r['title'] for r in records()[-2:]}) == 2, out)
        out = cli('apps', '--trigger', 'answer')
        check('and compared one by one', [x[:9] for x in out] == ['unchanged'] * 2, out)
        tell('color #508c32')
        runs = [subprocess.Popen([sys.executable, tool, 'apps', '--trigger', 'answer'], stdout=subprocess.PIPE, text=True, encoding='utf-8') for _ in range(4)]
        outs = [r.communicate()[0] for r in runs]
        check('four runs at once save one picture', sum(o.count('saved:') for o in outs) == 1, outs)

        # ---- never a failure for the caller
        with open(os.path.join(log, 'config.json'), 'w') as f:
            f.write('{broken')
        cli('apps', '--trigger', 'answer')
        os.remove(os.path.join(log, 'config.json'))
        cli('apps')
        cli('shot')
        cli('nonsense')
        check('exit code is always 0', set(cli.codes) == {0}, cli.codes)

        # ---- from a script
        config([app])
        os.environ['CLAUDE_CODE_SESSION_ID'] = 'S-env'
        sys.path.insert(0, os.path.join(log, 'tools'))
        import rlog
        tell('color #963296')
        got = rlog.shot('Test App!', note='from a script')
        check('rlog.shot returns the new pictures (both windows)', len(got) == 2 and all(os.path.exists(g) for g in got) and records()[-1]['session_id'] == 'S-env', got)
        check('rlog.shot with an unknown app returns []', rlog.shot('Nope') == [])
        n = len(records())
        try:
            with rlog.autoshot('Test App!', every=2, note='long run'):
                tell('color #0a0a96')
                time.sleep(4)
                tell('color #96960a')
                time.sleep(4)
                tell('color #0a9696')
                raise ValueError('analysis failed')
        except ValueError as exc:
            mine = str(exc) == 'analysis failed'
        new = records()[n:]
        check('autoshot follows the run and lets the error through', mine and len(new) >= 3 and {r['trigger'] for r in new} == {'autoshot'}, new)
        check('autoshot leaves no thread behind', not any(t.name == 'rlog-autoshot' for t in threading.enumerate()))
        with open(os.path.join(tmp, 'cells.csv'), 'w') as f:
            f.write('a')
        done = rlog.step('-5% cells, "검출" done', 'two lines\nhere', kind='result', files=os.path.join(tmp, 'cells.csv'))
        mp = os.path.join(log, 'milestones.jsonl')
        m = json.loads(open(mp, encoding='utf-8').readlines()[-1]) if os.path.exists(mp) else {}
        check('rlog.step records a milestone', done and m.get('title') == '-5% cells, "검출" done' and m.get('files') == ['cells.csv'] and m.get('session_id') == 'S-env', m)
        check('rlog.step with a bad kind returns False', rlog.step('x', kind='nonsense') is False)

        # ---- a hung window must not hang us
        win.stdin.write('hang 12\n')
        win.stdin.flush()
        time.sleep(0.5)
        t0 = time.time()
        out = cli('shot', 'Test App!', '--force')
        check('a hung window is skipped quickly', time.time() - t0 < 10 and out and all('not responding' in x for x in out), (time.time() - t0, out))

        # ---- capture_screen.ps1 (terminal window)
        ps = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(log, 'tools', 'capture_screen.ps1'),
                             '-Tag', 'psnone', '-ProcessName', tag], capture_output=True, text=True)
        check('capture_screen.ps1 without a window: nothing saved, exit 0', ps.returncode == 0 and ps.stdout.startswith('SKIPPED')
              and not [f for _, _, fs in os.walk(log) for f in fs if 'psnone' in f], (ps.returncode, ps.stdout, ps.stderr))

        # ---- rules that need no window
        A = rlog.allowed
        check('browser without a title pattern is refused', not A({'process': 'chrome,msedge', 'title': ''}, 'chrome', 'Mail')
              and not A({'process': '*', 'title': '*'}, 'msedge', 'Mail') and not A({'process': 'chrome.exe'}, 'chrome.exe', 'Mail'))
        flask = {'process': 'chrome,msedge', 'title': 'Mitosis3 Subgroup Review*'}
        check('the Flask page matches, other tabs do not', A(flask, 'chrome', 'Mitosis3 Subgroup Review - Chrome')
              and A(flask, 'msedge', 'Mitosis3 Subgroup Review and 3 more pages - Personal - Microsoft Edge')
              and not A(flask, 'chrome', 'KakaoTalk - Chrome') and not A(flask, 'whale', 'Mitosis3 Subgroup Review'))
        check('QuPath matches with version and console names', all(A({'process': 'QuPath*', 'title': ''}, p, 'x') for p in
              ('QuPath', 'QuPath-0.7.0', 'QuPath-0.7.0 (console).exe')) and not A({'process': 'QuPath*', 'title': ''}, 'KakaoTalk', 'QuPath'))
        check('no temporary files left', not [f for _, _, fs in os.walk(log) for f in fs if f.endswith('.part')])
    finally:
        win.kill()
        win.wait()
        time.sleep(2)                                                   # background page builds started by step()
        shutil.rmtree(tmp, ignore_errors=True)



def browser(name, exe):
    """Only the page is saved, also when another window covers the browser; another tab is never saved."""
    import tkinter
    tag = 'RLK' + uuid.uuid4().hex[:10]
    tmp = tempfile.mkdtemp(prefix='rlk browser ')
    log = os.path.join(tmp, 'Research_Log')
    shutil.copytree(os.path.join(KIT, 'research_log', 'tools'), os.path.join(log, 'tools'), ignore=shutil.ignore_patterns('__pycache__'))
    with open(os.path.join(log, 'config.json'), 'w') as f:
        json.dump({'capture_apps': [{'name': 'Page', 'process': name, 'title': tag + '*'}]}, f)
    for page, title, colour in (('a', tag, '#1e7896'), ('b', 'other tab', '#00ff00')):
        with open(os.path.join(tmp, page + '.html'), 'w') as f:
            f.write(f'<title>{title}</title><body style="background:{colour}"><br><br><h1>dummy')
    cmd = [exe, '--user-data-dir=' + os.path.join(tmp, 'profile'), '--no-first-run', '--no-default-browser-check', '--disable-sync',
           '--window-size=1000,700', '--window-position=80,80']
    url = lambda page: 'file:///' + os.path.join(tmp, page + '.html').replace('\\', '/').replace(' ', '%20')
    tk = tkinter.Tk()
    tk.withdraw()

    def shot():
        out = subprocess.run([sys.executable, os.path.join(log, 'tools', 'rlog.py'), 'shot', 'Page', '--force'],
                             capture_output=True, text=True, encoding='utf-8').stdout.strip()
        if not out.startswith('saved: '):
            return out
        img = tkinter.PhotoImage(master=tk, file=out[len('saved: '):])
        w, h = img.width(), img.height()                                # page colour along the top and bottom edge?
        near = lambda c: all(abs(p - q) < 20 for p, q in zip(c, (30, 120, 150)))
        return 'page only' if all(near(img.get(x, y)) for x in range(20, w - 20, 9) for y in (6, h - 12)) else 'more than the page: ' + out
    run = subprocess.Popen(cmd + [url('b'), url('a')])
    cover = None
    try:
        time.sleep(6)
        check(name + ': another tab in front is not saved', shot().startswith('skipped: no open window'))
        subprocess.run(cmd + [url('a')], timeout=20)
        time.sleep(3)
        got = shot()
        check(name + ': only the page is saved', got == 'page only', got)
        cover = subprocess.Popen([sys.executable, '-c', "import tkinter as t;r=t.Tk();r.geometry('1500x1100+20+20');"
                                  "r.attributes('-topmost',True);r.mainloop()"])
        time.sleep(4)
        got = shot()
        check(name + ': covered browser, still only the page', got == 'page only', got)
        for f in os.listdir(os.path.join(log, 'screens', '.state')):
            if f.startswith('page_'):
                os.remove(os.path.join(log, 'screens', '.state', f))
        got = shot()
        check(name + ': covered and never seen before: skipped, or only the page', 'covered' in got or got == 'page only', got)   # it does not always notice that it is covered
    finally:
        if cover:
            cover.kill()
        subprocess.run(['taskkill', '/PID', str(run.pid), '/T', '/F'], capture_output=True)   # only the one started here
        time.sleep(2)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    if os.name != 'nt':
        print('skipped: Windows only')
        sys.exit(0)
    main()
    if '--browser' in sys.argv:
        for name, exe in (('chrome', r'C:\Program Files\Google\Chrome\Application\chrome.exe'),
                          ('msedge', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')):
            if os.path.exists(exe):
                browser(name, exe)
    print(f'{sum(ok)}/{len(ok)} passed')
    sys.exit(0 if all(ok) else 1)

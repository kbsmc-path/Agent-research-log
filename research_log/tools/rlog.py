"""Pictures of the analysis apps (QuPath, browser tools) and milestones, from the command line or from a script.

    python Research_Log/tools/rlog.py apps --trigger answer --session SID     # every configured app that is open
    python Research_Log/tools/rlog.py shot QuPath --note "after detection"    # one app, now

    import sys; sys.path.insert(0, r"<project>/Research_Log/tools")
    import rlog
    rlog.shot("QuPath", note="after detection")
    with rlog.autoshot("QuPath", every=30, note="cell detection"):            # a picture every 30 s while this runs
        run_detection()
    rlog.step("Detection finished", "12,431 cells in 8 slides", kind="result", files=["results/cells.csv"])

Which windows may be captured is set in config.json, `capture_apps`:
    [{"name": "QuPath", "process": "QuPath*", "title": ""},
     {"name": "MitosisTool", "process": "chrome,msedge", "title": "Mitosis3 Subgroup Review*"}]

Privacy rules: only matching windows are captured, never the screen, so a window lying on top is not in the picture.
A browser window needs a title pattern, and only the page is saved (no tab strip or address bar). When in doubt
nothing is saved. A picture is skipped when it is practically the same as the previous one of that window
(except for `shot` with a note: the note marks a moment worth keeping).

Limits: minimized windows are skipped. A browser that is completely covered stops drawing, so its picture is the last
state it showed before it was covered; it must have been seen uncovered once, otherwise it is skipped.

Windows only (does nothing elsewhere). No function here raises into the calling script."""
import argparse, contextlib, datetime, fnmatch, hashlib, json, os, re, subprocess, sys, threading, time, zlib

TOOLS = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.dirname(TOOLS)                                # Research_Log
BROWSERS = {'chrome', 'msedge', 'firefox', 'brave', 'opera', 'vivaldi', 'whale', 'iexplore', 'chromium', 'arc'}
MIN_W, MIN_H = 200, 150                                     # smaller windows are tooltips and the like
SAMPLE = 4                                                  # compare every 4th pixel in both directions
CHANGED = 0.001                                             # share of samples that must differ (about 45x45 px in full HD)
TIME_LIMIT = 40                                             # seconds; one run never lives longer than this
NO_WINDOW = 0x08000000


# ---------------------------------------------------------------- what may be captured

def literal(pattern):
    """The part of a wildcard pattern that really restricts something."""
    return re.sub(r'\[[^\]]*\]|[\s*?]', '', pattern or '')


def allowed(app, process, title):
    """Does this window belong to the configured app? Unclear or too broad settings mean no."""
    process = re.sub(r'\.exe$', '', process.lower())
    want_title = str(app.get('title') or '').strip().lower()
    patterns = [re.sub(r'\.exe$', '', p.strip().lower()) for p in str(app.get('process') or '').split(',')]
    patterns = [p for p in patterns if p]
    if not any(fnmatch.fnmatchcase(process, p) for p in patterns):
        return False
    if len(literal(want_title)) < 3 and (process in BROWSERS or not any(literal(p) for p in patterns)):
        return False                                        # a browser, or "any process", needs a real title
    return not want_title or fnmatch.fnmatchcase(title.lower(), want_title)


def load_config():
    with open(os.path.join(LOG, 'config.json'), encoding='utf-8-sig') as f:
        return json.load(f)


def safe_name(name):
    return re.sub(r'[^A-Za-z0-9-]', '', str(name)) or 'App'


# ---------------------------------------------------------------- Windows API (ctypes)

class Api:
    """The few Win32 calls needed. Created only when a capture is made, so importing this file stays harmless."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes as w
        self.c, self.w = ctypes, w
        self.user, self.gdi = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32')
        self.kernel, self.dwm, self.plus = ctypes.WinDLL('kernel32'), ctypes.WinDLL('dwmapi'), ctypes.WinDLL('gdiplus')
        P, I, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        self.ENUM = ctypes.WINFUNCTYPE(w.BOOL, P, P)
        rect = ctypes.POINTER(w.RECT)
        for lib, name, res, args in (
                (self.user, 'SetProcessDpiAwarenessContext', w.BOOL, [P]),
                (self.user, 'EnumWindows', w.BOOL, [self.ENUM, P]),
                (self.user, 'EnumChildWindows', w.BOOL, [P, self.ENUM, P]),
                (self.user, 'IsWindowVisible', w.BOOL, [P]),
                (self.user, 'IsIconic', w.BOOL, [P]),
                (self.user, 'GetWindowTextW', I, [P, w.LPWSTR, I]),
                (self.user, 'GetClassNameW', I, [P, w.LPWSTR, I]),
                (self.user, 'GetWindowThreadProcessId', w.DWORD, [P, ctypes.POINTER(w.DWORD)]),
                (self.user, 'GetWindowRect', w.BOOL, [P, rect]),
                (self.user, 'SendMessageTimeoutW', P, [P, U, P, P, U, U, P]),
                (self.user, 'PrintWindow', w.BOOL, [P, P, U]),
                (self.user, 'GetDC', P, [P]),
                (self.user, 'ReleaseDC', I, [P, P]),
                (self.gdi, 'CreateCompatibleDC', P, [P]),
                (self.gdi, 'CreateCompatibleBitmap', P, [P, I, I]),
                (self.gdi, 'SelectObject', P, [P, P]),
                (self.gdi, 'DeleteObject', w.BOOL, [P]),
                (self.gdi, 'DeleteDC', w.BOOL, [P]),
                (self.gdi, 'BitBlt', w.BOOL, [P, I, I, I, I, P, I, I, w.DWORD]),
                (self.gdi, 'SetStretchBltMode', I, [P, I]),
                (self.gdi, 'StretchBlt', w.BOOL, [P, I, I, I, I, P, I, I, I, I, w.DWORD]),
                (self.gdi, 'GetDIBits', I, [P, P, U, U, P, P, U]),
                (self.kernel, 'OpenProcess', P, [w.DWORD, w.BOOL, w.DWORD]),
                (self.kernel, 'CloseHandle', w.BOOL, [P]),
                (self.kernel, 'QueryFullProcessImageNameW', w.BOOL, [P, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]),
                (self.dwm, 'DwmGetWindowAttribute', ctypes.c_long, [P, w.DWORD, P, w.DWORD]),
                (self.plus, 'GdiplusStartup', I, [P, P, P]),
                (self.plus, 'GdipCreateBitmapFromHBITMAP', I, [P, P, P]),
                (self.plus, 'GdipSaveImageToFile', I, [P, w.LPCWSTR, P, P]),
                (self.plus, 'GdipDisposeImage', I, [P])):
            try:
                f = getattr(lib, name)
                f.restype, f.argtypes = res, args
            except AttributeError:                          # SetProcessDpiAwarenessContext before Windows 10 1703
                pass
        try:
            self.user.SetProcessDpiAwarenessContext(P(-4))  # real pixels on scaled and mixed monitors
        except Exception:
            self.user.SetProcessDPIAware()

    def text(self, h, call='GetWindowTextW'):
        buf = self.c.create_unicode_buffer(1024)
        getattr(self.user, call)(h, buf, 1024)
        return buf.value

    def process(self, h):
        pid = self.w.DWORD()
        self.user.GetWindowThreadProcessId(h, self.c.byref(pid))
        ph = self.kernel.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not ph:
            return ''
        try:
            buf, n = self.c.create_unicode_buffer(1024), self.w.DWORD(1024)
            ok = self.kernel.QueryFullProcessImageNameW(ph, 0, buf, self.c.byref(n))
            return os.path.splitext(os.path.basename(buf.value))[0] if ok else ''
        finally:
            self.kernel.CloseHandle(ph)

    def rect(self, h):
        r = self.w.RECT()
        self.user.GetWindowRect(h, self.c.byref(r))
        return r.left, r.top, r.right, r.bottom

    def frame(self, h):
        """Visible window border, without the invisible resize margin."""
        r = self.w.RECT()
        if self.dwm.DwmGetWindowAttribute(h, 9, self.c.byref(r), self.c.sizeof(r)) != 0:
            return self.rect(h)
        return r.left, r.top, r.right, r.bottom

    def page(self, h):
        """Area of the web page inside a Chromium window, or None when it cannot be told for sure."""
        size = lambda r: [r[2] - r[0], r[3] - r[1]]
        shown, window, memory = [], self.rect(h), os.path.join(LOG, 'screens', '.state', f'page_{h}.json')
        is_page = lambda child: self.text(child, 'GetClassNameW') == 'Chrome_RenderWidgetHostHWND'

        def visit(child, _):
            if self.user.IsWindowVisible(child) and is_page(child):
                shown.append((size(self.rect(child)), child))
            return True
        self.user.EnumChildWindows(h, self.ENUM(visit), None)
        if shown:
            child = max(shown, key=lambda x: x[0][0] * x[0][1])[1]
            area = self.rect(child)
            with open(memory, 'w') as f:
                json.dump({'window': size(window), 'child': child, 'page': size(area),
                           'at': [area[0] - window[0], area[1] - window[1]]}, f)
            return area
        # A fully covered browser takes the page window away. Use the place seen earlier, but only while the window and
        # that very page window still have the same size; otherwise the tab strip could get into the picture.
        try:
            with open(memory) as f:
                m = json.load(f)
        except (OSError, ValueError):
            return None
        if m['window'] != size(window) or not is_page(m['child']) or m['page'] != size(self.rect(m['child'])):
            return None
        l, t = window[0] + m['at'][0], window[1] + m['at'][1]
        return l, t, l + m['page'][0], t + m['page'][1]

    def windows(self):
        """Visible top-level windows as (handle, process name, title)."""
        handles = []

        def visit(h, _):
            if self.user.IsWindowVisible(h):
                handles.append(h)
            return True
        self.user.EnumWindows(self.ENUM(visit), None)
        out = []
        for h in handles:
            title = self.text(h)
            if title:
                out.append((h, self.process(h), title))
        return out

    def why_not(self, h):
        """Reason why this window cannot be captured now, or ''."""
        if self.user.IsIconic(h):
            return 'window is minimized'
        cloaked = self.w.DWORD()
        self.dwm.DwmGetWindowAttribute(h, 14, self.c.byref(cloaked), 4)
        if cloaked.value:
            return 'window is hidden or on another virtual desktop'
        answer = self.c.c_size_t()                          # PrintWindow would wait for ever on a hung window
        if not self.user.SendMessageTimeoutW(h, 0, None, None, 2, 2000, self.c.byref(answer)):
            return 'window is not responding'
        return ''

    @contextlib.contextmanager
    def bitmap(self, like, width, height):
        dc = self.gdi.CreateCompatibleDC(like)
        bmp = self.gdi.CreateCompatibleBitmap(like, width, height)
        old = self.gdi.SelectObject(dc, bmp) if dc and bmp else None
        try:
            if not old:
                raise OSError('no memory for the picture')
            yield dc, bmp, old                              # select `old` back before reading the bitmap
        finally:
            if old:
                self.gdi.SelectObject(dc, old)
            if bmp:
                self.gdi.DeleteObject(bmp)
            if dc:
                self.gdi.DeleteDC(dc)

    def grab(self, h, area, use):
        """Draws the window into memory and calls use(sample, save) with the `area` part (screen coordinates)."""
        l, t, r, b = self.rect(h)
        al, at, ar, ab = max(area[0], l), max(area[1], t), min(area[2], r), min(area[3], b)
        w, ht = ar - al, ab - at
        if w < MIN_W or ht < MIN_H:
            raise OSError('window is too small')
        screen = self.user.GetDC(None)
        try:
            with self.bitmap(screen, r - l, b - t) as (full, _, _), self.bitmap(screen, w, ht) as (cut, bmp, old):
                if not self.user.PrintWindow(h, full, 2):   # PW_RENDERFULLCONTENT: works when covered
                    raise OSError('the window did not draw itself')
                self.gdi.BitBlt(cut, 0, 0, w, ht, full, al - l, at - t, 0x00CC0020)
                sample = self.sample(screen, cut, w, ht)
                self.gdi.SelectObject(cut, old)
                use(w, ht, sample, lambda path: self.save_png(bmp, path))
        finally:
            self.user.ReleaseDC(None, screen)

    def sample(self, screen, src, w, h):
        """Every SAMPLE-th pixel as bytes (blue, green, red, 0)."""
        sw, sh = w // SAMPLE, h // SAMPLE
        with self.bitmap(screen, sw, sh) as (dc, bmp, old):
            self.gdi.SetStretchBltMode(dc, 3)               # COLORONCOLOR: drop pixels, do not blend
            self.gdi.StretchBlt(dc, 0, 0, sw, sh, src, 0, 0, w, h, 0x00CC0020)
            self.gdi.SelectObject(dc, old)
            head = (self.c.c_uint32 * 10)(40, sw, (-sh) & 0xFFFFFFFF, 1 | 32 << 16)   # BITMAPINFOHEADER, top-down, 32 bit
            buf = self.c.create_string_buffer(sw * sh * 4)
            self.gdi.GetDIBits(dc, bmp, 0, sh, buf, head, 0)
            return buf.raw

    def save_png(self, bmp, path):
        c = self.c
        token, start = c.c_size_t(), (c.c_size_t * 3)(1)    # GdiplusStartupInput, version 1
        if self.plus.GdiplusStartup(c.byref(token), start, None):
            raise OSError('GDI+ did not start')
        img = c.c_void_p()
        png = bytes.fromhex('06f47c55041ad3119a730000f81ef32e')   # encoder {557CF406-1A04-11D3-9A73-0000F81EF32E}
        if self.plus.GdipCreateBitmapFromHBITMAP(bmp, None, c.byref(img)):
            raise OSError('GDI+ could not read the picture')
        try:
            if self.plus.GdipSaveImageToFile(img, path, png, None):
                raise OSError('could not write ' + path)
        finally:
            self.plus.GdipDisposeImage(img)


# ---------------------------------------------------------------- saving

@contextlib.contextmanager
def lock():
    """One capture run at a time (several hooks can fire together). Released by Windows even after a crash."""
    import msvcrt
    os.makedirs(os.path.join(LOG, 'screens', '.state'), exist_ok=True)
    with open(os.path.join(LOG, 'screens', '.state', 'lock'), 'a+b') as f:
        end = time.time() + 15
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.time() > end:
                    raise
                time.sleep(0.1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def same(a, b):
    """Are two samples practically the same picture?"""
    if len(a) != len(b):
        return False
    if a == b:
        return True
    limit, n, row = len(a) // 4 * CHANGED, 0, 4096
    for i in range(0, len(a), row):
        x, y = a[i:i + row], b[i:i + row]
        if x != y:
            n += sum(1 for b1, b2, g1, g2, r1, r2 in zip(x[0::4], y[0::4], x[1::4], y[1::4], x[2::4], y[2::4])
                     if abs(g1 - g2) > 16 or abs(r1 - r2) > 16 or abs(b1 - b2) > 16)
            if n > limit:
                return False
    return True


def state_path(name, h):
    return os.path.join(LOG, 'screens', '.state', f'{name}_{h}.bin')


def previous(name, h):
    """(relative path, size, sample) of the last picture of this window, if it still exists."""
    try:
        with open(state_path(name, h), 'rb') as f:
            info = json.loads(f.readline())
            if os.path.exists(os.path.join(LOG, info['path'])):
                return info['path'], info['size'], zlib.decompress(f.read())
    except Exception:
        pass
    return None, None, b''


def clean_state(days=2):
    """Window handles do not come back: forget windows not seen for a while."""
    folder = os.path.join(LOG, 'screens', '.state')
    for n in os.listdir(folder):
        p = os.path.join(folder, n)
        if n != 'lock' and time.time() - os.path.getmtime(p) > days * 86400:
            os.remove(p)


def capture(api, app, h, title, meta, force):
    """Captures one window. Returns ('saved' | 'unchanged' | 'skipped', path or reason)."""
    name = safe_name(app.get('name'))
    reason = api.why_not(h)
    if reason:
        return 'skipped', reason
    browser = api.process(h).lower() in BROWSERS
    area = api.page(h) if browser else api.frame(h)
    if not area:
        return 'skipped', 'browser is covered or its page area is unknown (it must be seen uncovered once)'
    result = []

    def use(w, ht, sample, save):
        # the tab may have changed while the picture was taken: look again before anything is kept
        if not allowed(app, api.process(h), api.text(h)):
            result[:] = 'skipped', 'the window shows something else now'
            return
        if all(len(set(sample[i::4])) == 1 for i in range(3)):
            result[:] = 'skipped', 'the window gave an empty picture'
            return
        now = datetime.datetime.now().astimezone()
        day, size = now.strftime('%Y-%m-%d'), [w, ht]
        old, old_size, old_sample = previous(name, h)
        if not force and old and old.split('/')[1] == day and old_size == size and same(old_sample, sample):
            result[:] = 'unchanged', os.path.join(LOG, *old.split('/'))
            return
        folder = os.path.join(LOG, 'screens', day)
        os.makedirs(folder, exist_ok=True)
        base, n = f'{now:%H%M%S}_app_{name}', 1
        part = os.path.join(folder, f'{base}.{os.getpid()}.part')
        try:
            save(part)
            while True:
                path = os.path.join(folder, base + (f'-{n}' if n > 1 else '') + '.png')
                try:
                    os.rename(part, path)                   # fails when the name is taken: never overwrite
                    break
                except FileExistsError:
                    n += 1
        finally:
            if os.path.exists(part):
                os.remove(part)
        rel = f'screens/{day}/{os.path.basename(path)}'
        with open(path, 'rb') as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        rec = {'ts': now.isoformat(timespec='seconds'), 'path': rel, 'app': name, 'title': clean(title),
               'trigger': meta['trigger'], 'note': clean(meta['note']), 'session_id': meta['session'], 'sha256': digest}
        with open(os.path.join(LOG, 'captures.jsonl'), 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        with open(state_path(name, h), 'wb') as f:
            f.write(json.dumps({'path': rel, 'size': size}).encode() + b'\n' + zlib.compress(sample, 1))
        result[:] = 'saved', path

    api.grab(h, area, use)
    return tuple(result)


def clean(text):
    try:
        if TOOLS not in sys.path:
            sys.path.append(TOOLS)
        from redact import redact
        return redact(text)
    except Exception:
        return text


def run(only, trigger, note, session, force=False):
    """Captures all windows of the configured apps (or of the one called `only`). Returns result lines."""
    if os.name != 'nt':
        return ['skipped: app capture works on Windows only']
    cfg = load_config()
    if not cfg.get('capture_enabled', True):
        return ['skipped: capture_enabled is off in config.json']
    apps = [a for a in cfg.get('capture_apps') or [] if isinstance(a, dict)]
    if only is not None:
        apps = [a for a in apps if str(a.get('name', '')).lower() == only.lower()]
        if not apps:
            return [f'skipped: no app called "{only}" in capture_apps (config.json)']
    force = force or (trigger == 'shot' and bool(note))     # a note marks a moment worth keeping
    api, lines = Api(), []
    meta = {'trigger': trigger, 'note': note, 'session': session}
    with lock():
        clean_state()
        windows = api.windows()
        for app in apps:
            mine = [(h, title) for h, process, title in windows if allowed(app, process, title)]
            if only is not None and not mine:
                lines.append(f'skipped: no open window matches {app.get("name")}')
            for h, title in mine:
                try:
                    state, info = capture(api, app, h, title, meta, force)
                except Exception as exc:                    # one bad window must not cost the others
                    state, info = 'skipped', str(exc)
                lines.append(f'{state}: {info}' if state != 'skipped' else f'skipped: {app.get("name")}: {info}')
    return lines


# ---------------------------------------------------------------- for analysis scripts

def _session(value):
    return os.environ.get('CLAUDE_CODE_SESSION_ID', '') if value is None else str(value)


_told = set()


def _tell(message):
    """Problems go to stderr, each one once."""
    try:
        if message not in _told:
            _told.add(message)
            print('rlog:', message, file=sys.stderr)
    except Exception:
        pass


def _call(args, limit):
    """Runs a tool in its own process: a stuck window or a crash there cannot hurt the analysis."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    return subprocess.run([sys.executable] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=limit, env=env, encoding='utf-8', errors='replace',
                          creationflags=NO_WINDOW if os.name == 'nt' else 0)


def shot(app, note='', force=False, session=None, trigger='shot'):
    """Saves a picture of the app's windows. Returns the paths of new pictures ([] when nothing changed or is open)."""
    try:
        args = [os.path.join(TOOLS, 'rlog.py'), 'shot', f'--note={note}', f'--trigger={trigger}', f'--session={_session(session)}']
        r = _call(args + (['--force'] if force else []) + [str(app)], TIME_LIMIT + 10)
        for line in r.stdout.splitlines():
            if line.startswith('skipped: '):
                _tell(line)
        if r.returncode:
            _tell(r.stderr.strip()[-300:])
        return [line[len('saved: '):] for line in r.stdout.splitlines() if line.startswith('saved: ')]
    except Exception as exc:
        _tell(f'no picture: {exc}')
        return []


@contextlib.contextmanager
def autoshot(app, every=30, note='', session=None):
    """Takes a picture at the start, every `every` seconds and at the end of the with-block, in the background."""
    stop, thread = threading.Event(), None
    take = lambda: shot(app, note=note, session=session, trigger='autoshot')

    def loop():
        take()
        while not stop.wait(gap):
            take()
    try:
        gap = max(2.0, float(every))
        thread = threading.Thread(target=loop, name='rlog-autoshot', daemon=True)
        thread.start()
    except Exception as exc:
        _tell(f'autoshot did not start: {exc}')
    try:
        yield
    finally:
        stop.set()
        if thread and thread.ident:
            thread.join(TIME_LIMIT + 10)
            take()


def step(title, summary='', kind='result', files=(), session=None):
    """Records a milestone (milestone.py). Returns True when it was recorded."""
    try:
        files = [files] if isinstance(files, (str, os.PathLike)) else list(files or [])
        args = [os.path.join(TOOLS, 'milestone.py'), f'--title={title}', f'--summary={summary}', f'--kind={kind}',
                f'--session={_session(session)}']
        r = _call(args + (['--files'] + [os.fspath(f) for f in files] if files else []), 30)
        if r.returncode:
            _tell('milestone not recorded: ' + r.stderr.strip()[-300:])
        return r.returncode == 0
    except Exception as exc:
        _tell(f'milestone not recorded: {exc}')
        return False


# ---------------------------------------------------------------- command line

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('apps', help='capture every configured app that is open')
    p.add_argument('--trigger', default='manual', help='why: answer, command, milestone, watch, ...')
    q = sub.add_parser('shot', help='capture one app')
    q.add_argument('app', help='name in capture_apps, for example QuPath')
    q.add_argument('--trigger', default='shot', help=argparse.SUPPRESS)
    q.add_argument('--force', action='store_true', help='save it even when nothing changed')
    for x in (p, q):
        x.add_argument('--note', default='', help='what the picture shows')
        x.add_argument('--session', default=None, help='session id (default: CLAUDE_CODE_SESSION_ID)')
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    watchdog = threading.Timer(TIME_LIMIT, os._exit, [0])   # a hook must never leave a stuck process behind
    watchdog.daemon = True
    watchdog.start()
    for line in run(getattr(a, 'app', None), a.trigger, a.note, _session(a.session), getattr(a, 'force', False)):
        print(line)


if __name__ == '__main__':
    try:
        main()
    except SystemExit as exc:                               # wrong arguments: say so, but never fail the caller
        if exc.code:
            print('skipped: wrong arguments')
    except Exception as exc:
        print('skipped:', exc)
    try:
        sys.stdout.flush()
    except Exception:
        pass
    os._exit(0)

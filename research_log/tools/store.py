"""Reading the settings and appending records: shared by the hook, the milestone tool and the page builders."""
import json, os, time

TOOLS = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.dirname(TOOLS)                                # Research_Log


def load_cfg(strict=False):
    """config.json as a dict. If it cannot be read, screen captures are OFF: a typo in the file must never switch on
    something the user had switched off. strict=True (page builders) reports the problem instead."""
    try:
        with open(os.path.join(LOG, 'config.json'), encoding='utf-8-sig') as f:      # PowerShell writes a BOM
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            raise ValueError('config.json must be one {...} object')
    except (OSError, ValueError):
        if strict:
            raise
        return {'capture_enabled': False, 'milestones': {}}
    m = cfg.get('milestones', {})
    cfg['milestones'] = m if isinstance(m, dict) else {'remind': bool(m)}            # "milestones": false = no reminders
    return cfg


def append(path, record):
    """Adds one JSON line. Appending is not atomic on Windows and several hooks run at once, so writers take turns."""
    line = json.dumps(record, ensure_ascii=False) + '\n'
    with open(os.path.join(TOOLS, '.last_lock'), 'a+b') as lock:
        held = False
        end = time.time() + 5
        while not held:
            try:
                lock.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held = True
            except OSError:
                if time.time() > end:                       # better a small risk than a lost record
                    break
                time.sleep(0.01)
        try:
            with open(path, 'a', encoding='utf-8', errors='replace') as f:          # half a emoji must not cost the record
                f.write(line)
        finally:
            if held and os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

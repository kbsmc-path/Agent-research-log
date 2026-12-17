"""Versioned snapshot of result files. A file whose content changed is copied to
Research_Log/artifacts/<relpath>/<timestamp>_<sha8><ext> and logged in artifacts.jsonl,
so an overwritten figure/table/report can still be opened later."""
import os, sys, json, glob, hashlib, shutil, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import load_cfg

LOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(LOG)
STATE = os.path.join(LOG, 'artifacts', '_state.json')
LOCK = os.path.join(LOG, 'artifacts', '_lock')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    cfg = load_cfg(strict=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except FileExistsError:
        if datetime.datetime.now().timestamp() - os.path.getmtime(LOCK) < 600:
            return 0
    n = 0
    try:
        state = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
        files = set()
        for pat in cfg['watch']:
            files.update(glob.glob(os.path.join(PROJ, pat), recursive=True))
        now = datetime.datetime.now().astimezone()
        out = open(os.path.join(LOG, 'artifacts.jsonl'), 'a', encoding='utf-8')
        for p in sorted(files):
            if not os.path.isfile(p):
                continue
            rel = os.path.relpath(p, PROJ).replace('\\', '/')
            if any(part in cfg['exclude_parts'] for part in rel.split('/')) or rel.endswith(('-wal', '-shm')):
                continue
            st = os.stat(p)
            old = state.get(rel)
            if old and old['mtime'] == st.st_mtime and old['size'] == st.st_size:
                continue
            mb = st.st_size / 1e6
            try:
                digest = sha(p) if mb <= cfg['hash_max_mb'] else None
            except OSError:
                continue  # file is being written; pick it up next time
            if old and digest and old.get('sha256') == digest:
                state[rel] = {'mtime': st.st_mtime, 'size': st.st_size, 'sha256': digest}
                continue
            copy = None
            if digest and mb <= cfg['copy_max_mb']:
                ext = os.path.splitext(p)[1]
                dst = os.path.join(LOG, 'artifacts', rel, f"{now:%Y%m%d_%H%M%S}_{digest[:8]}{ext}")
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(p, dst)
                copy = os.path.relpath(dst, LOG).replace('\\', '/')
            rec = {'ts': now.isoformat(timespec='seconds'), 'path': rel, 'size': st.st_size,
                   'modified': datetime.datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec='seconds'),
                   'sha256': digest, 'copy': copy, 'kind': 'new' if not old else 'changed'}
            out.write(json.dumps(rec, ensure_ascii=False) + '\n')
            state[rel] = {'mtime': st.st_mtime, 'size': st.st_size, 'sha256': digest}
            n += 1
        out.close()
        json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False)
    finally:
        try:
            os.remove(LOCK)
        except OSError:
            pass
    print(f'{n} new/changed files recorded')
    return 0


if __name__ == '__main__':
    sys.exit(main())

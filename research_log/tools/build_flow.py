"""Builds the interactive flow page: Research_Log/flow.html plus one data file per day in Research_Log/data/.

flow.html (copied from flow_page.html next to this script) has three views: the flow diagram of a day, the daily
review, and all days at a glance. It also has a live mode: the page re-reads data/<today>.js every few seconds, which
works from a plain file:// page, so no server and no open port are needed.

    python Research_Log/tools/build_flow.py            # every day
    python Research_Log/tools/build_flow.py --today    # only yesterday's and today's data (fast; used while an agent is working)

What is recorded and what is worked out here:
- milestones written by the agent (milestones.jsonl) are shown as they are;
- a turn that produced a lot but has no milestone gets an automatic one ("auto": true), made of the prompt and the
  beginning of the answer, so a big event is never missing from the diagram;
- file links between turns are inferred: a later turn changed the same file, or its command/prompt names a file that had
  been written by then. If it is not certain which turn made the file (no file-tool record and no command naming it), the
  link is marked as a guess; files that changed while several turns were working ("shared") never make a link."""
import datetime, hashlib, json, os, re, sys

import build_index as bi
import build_journal as bj

LOG = bi.LOG
DATA = os.path.join(LOG, 'data')


def cut(text, n):
    text = str(text or '')
    return text if len(text) <= n else text[:n].rstrip() + '…'


def headline(text, n=90):
    """First line that says something, without Markdown decoration."""
    for line in str(text or '').splitlines():
        line = re.sub(r'^[\s#>*\-|]+|[*`]+', '', line).strip()
        if len(line) >= 2 and not re.fullmatch(r'[\W_]+', line):
            return cut(line, n)
    return ''


def gist(answer, n=260):
    """Beginning of an answer as plain sentences (headings, tables and code left out)."""
    out, code = [], False
    for line in str(answer or '').splitlines():
        s = line.strip()
        if s.startswith('```'):
            code = not code
            continue
        if code or not s or s.startswith(('#', '|', '---')):
            continue
        out.append(re.sub(r'^[\-*>]\s+|[*`]+', '', s))
        if sum(map(len, out)) > n:
            break
    return cut(' '.join(out), n)


def flat(text):
    return re.sub(r'\s+', ' ', str(text or '')).strip()


def same_message(sent, got):
    """Is the received prompt the text that was sent? (The record of a sent message holds its first 400 characters.)"""
    sent, got = flat(sent), re.sub(r'^\[[^\]]*\] ', '', flat(got))
    return bool(sent) and (got == sent or (len(sent) >= 20 and got.startswith(sent[:300])))


def is_img(path):
    return path.lower().endswith(bj.IMG_EXT)


def report_of(day):
    """The daily report as HTML, its one-line summary and its unfinished items."""
    p = os.path.join(LOG, 'daily_reports', day + '.md')
    if not os.path.exists(p):
        return None
    text = open(p, encoding='utf-8').read()
    summary, inside = [], False
    for line in text.splitlines():
        if line.startswith('#'):
            inside = line.startswith('##') and any(k in line.lower() for k in ('한 줄 요약', 'summary'))
        elif inside and line.strip():
            summary.append(line.strip())
    todo = [re.sub(r'[*`]+', '', m) for m in re.findall(r'^\s*[-*] \[ \]\s+(.+)$', text, re.M)]
    return {'summary': cut(re.sub(r'[*`]+', '', ' '.join(summary)), 400), 'todo': [cut(t, 240) for t in todo],
            'html': bj.md_to_html(text).replace('href="../', 'href="')}       # the report sits one folder deeper than flow.html


OUTPUT = re.compile(r'(?:(?:^|\s)--?(?:o|out|output|outfile|out[_-]\w+|output[_-]\w+|save|save[_-]\w+|dest|to)(?:\s+|=)|>\s*)["\']?$', re.I)


def producer(text, when, made):
    """Earlier turns that made a file this text uses, as [(turn, file name, certain)]. `made` is
    {base name: [(written at, turn, path, certain)]}. Only versions written before `when` count. A bare name links only if one
    path has it; a name with folders (or after `cd folder`) must fit the path; the target of --out or > is not a use."""
    out = []
    for name, rows in made.items():
        for folder, pos in bj.named_in(name, text):
            if OUTPUT.search(text[max(0, pos - 60):pos]):
                continue
            folder = folder.replace('\\', '/')
            cd = re.findall(r'(?:^|[;&\n]\s*)(?:cd|pushd|set-location)\s+["\']?([^\s"\';&]+)', text[:pos], re.I)
            if cd and not re.match(r'/|[A-Za-z]:', folder):
                folder = cd[-1].replace('\\', '/').rstrip('/') + '/' + folder
            while re.match(r'\.{1,2}/', folder) or '/./' in folder or re.search(r'[^/]+/\.\./', folder):
                folder = re.sub(r'^\.{1,2}/|(?<=/)\./|[^/]+/\.\./', '', folder, count=1)
            fit = [r for r in rows if r[0] <= when]
            if folder:
                full = (folder + name).lower()
                fit = [r for r in fit if ('/' + full).endswith('/' + r[2].lower()) or r[2].lower().endswith('/' + full)]
            if len({r[2] for r in fit}) == 1:
                last = max(fit)
                out.append((last[1], name, last[3]))
    return out


def day_data(day, cfg, turns, by, screens, who, marks):
    dturns, dscreens, _ = bj.day_turns(day, turns, by, screens)
    auto = cfg.get('milestones', {})
    out, steps = [], []
    for i, t in enumerate(dturns):
        shared = lambda p, v: (p, v.get('modified') or v.get('ts')) in t['shared']
        bg = lambda p, v: (p, v.get('modified') or v.get('ts')) in t['bg']
        said = '\n'.join([c['cmd'] for c in t['cmds']] + ([t['job']['cmd']] if t['kind'] == 'job' else []))       # 'sure': written by a file tool, or named in one of the turn's own commands
        sure = lambda p, v, direct: direct or (not shared(p, v) and bool(bj.named_in(os.path.basename(p), said)))
        files = [{'path': p, 'shared': shared(p, v), 'at': (v.get('modified') or v.get('ts', ''))[:19], 'ts': (v.get('modified') or v.get('ts', ''))[11:19], 'size': v.get('size', 0), 'copy': v.get('copy'),
                  'n': len(by.get(p, [])), 'direct': direct, 'img': bool(is_img(p) and v.get('copy')), 'sure': sure(p, v, direct), 'bg': bg(p, v)} for p, v, direct in t['changed']]
        known = {f['path'].lower() for f in files}
        wrote = {w: ts[:19] for ts, w in t['writes']}
        files += [{'path': w, 'shared': False, 'at': wrote.get(w, ''), 'ts': '', 'size': None, 'copy': None, 'n': 0, 'direct': True, 'img': False, 'sure': True, 'bg': False}
                  for w in dict.fromkeys(t['written']) if w.lower() not in known]
        end = max(t['last'], t['stopped'] or '')
        out.append({'i': i, 'sid': t['sid'], 'who': t['who'], 'kind': t['kind'], 'start': t['start'][:19], 'last': end[:19],
                    'stopped': bool(t['stopped']), 'title': headline(t['prompt']), 'prompt': cut(t['prompt'], 6000),
                    'answers': [{'ts': ts[11:19], 'text': cut(a, 8000)} for ts, a in t['answers']],
                    'subs': [{'ts': ts[11:19], 'text': cut(a, 3000)} for ts, a in t['subs']],
                    'cmds': [{'ts': c['ts'][11:19], 'desc': c['desc'], 'cmd': cut(c['cmd'], 1200), 'failed': c['failed'], 'error': c['error']} for c in t['cmds']],
                    'jobs': [{'start': j['start'][:19], 'end': (j['end'] or '')[:19], 'status': j['status'], 'desc': j['desc'] or headline(j['cmd']), 'tracked': j['tracked']} for j in t['jobs']],
                    'status': t['job']['status'] if t['kind'] == 'job' else '',
                    'sent': [{'ts': s['ts'][11:19], 'to': s['to'], 'text': s['text']} for s in t['sent']],
                    'files': files[:200], 'nfiles': len({f['path'] for f in files}),
                    'caps': [{'src': s['rel'], 'at': s['day'] + 'T' + s['time'], 'ts': s['time'], 'tag': s['app'] or s['tag'], 'app': bool(s['app']), 'note': s['note']} for s in t['caps']]})
    # ---- milestones: recorded ones, attached to the turn they were written in
    for m in marks:
        if m['home'] != day:
            continue
        at = m['ts'][:19]
        own = [t for t in out if t['sid'] == m.get('session_id') and t['start'] <= at]
        if not own and not m.get('session_id'):             # written without a session id: the turn working at that time
            own = [t for t in out if t['start'] <= at <= t['last']]
        turn = own[-1]['i'] if own else None
        paths = {p.lower(): p for p in by}
        figs = []
        for f in m.get('files') or []:                      # the saved version that was current at the milestone
            p = paths.get(f.lower())
            vs = [v for v in by.get(p, []) if v.get('copy')] if p and is_img(p) else []
            if vs:
                near = [v for v in vs if (v.get('modified') or v['ts'])[:19] <= at]
                v = near[-1] if near else vs[0]            # 'late': no version from that time was kept, this one is newer
                figs.append({'src': v['copy'], 'cap': p, 'late': '' if near else (v.get('modified') or v['ts'])[5:16].replace('T', ' ')})
        steps.append({'id': m['id'], 'ts': at, 'turn': turn, 'sid': m.get('session_id') or '', 'who': who(m.get('session_id')) if m.get('session_id') else
                      (out[turn]['who'] if turn is not None else '?'), 'kind': m.get('kind', 'step'), 'status': m.get('status', 'done'), 'title': m.get('title', ''),
                      'summary': m.get('summary', ''), 'next': m.get('next', ''), 'files': m.get('files') or [], 'figs': figs, 'auto': False})
    have = {s['turn'] for s in steps}
    for t in out:                                           # big turns nobody summarised
        mins = bj.minutes(t['start'], t['last'])
        pics = {f['path']: f for f in t['files'] if f['img']}
        fig = lambda f: {'src': f['copy'], 'cap': f['path'], 'shared': f['shared'], 'sure': f['sure'], 'bg': f['bg']}
        imgs = [fig(f) for f in pics.values()]
        if t['i'] in have:                                  # summarised, but figures of a background job are missing from it
            mine = sorted((s for s in steps if s['turn'] == t['i']), key=lambda s: s['ts'])
            shown = {g['src'] for s in mine for g in s['figs']}
            left = [f for f in pics.values() if f['bg'] and f['copy'] not in shown]
            for f in (f for f in left if f['at'] <= mine[-1]['ts']):
                next(s for s in mine if s['ts'] >= f['at'])['figs'].append(fig(f))
            imgs = [fig(f) for f in left if f['at'] > mine[-1]['ts']]
            if not imgs:
                continue
        elif t['kind'] == 'sys' or not (imgs or t['nfiles'] >= auto.get('auto_files', 3) or mins >= auto.get('auto_minutes', 15)):
            continue
        steps.append({'id': f"a{t['sid'][:8]}{t['start'][11:].replace(':', '')}", 'ts': max([t['last']] + [f['at'] for f in t['files'] if f['bg']]), 'turn': t['i'], 'sid': t['sid'], 'who': t['who'],
                      'kind': 'step', 'status': 'done' if t['stopped'] else 'doing', 'title': t['title'], 'next': '', 'auto': True,
                      'summary': gist(t['answers'][-1]['text']) if t['answers'] else '', 'files': list(dict.fromkeys(f['path'] for f in t['files']))[:12], 'figs': imgs[:6]})
    for s in steps:                                         # app captures taken during the step's turn, up to the step
        s['caps'] = []
    for t in out:
        mine = sorted((s for s in steps if s['turn'] == t['i']), key=lambda s: s['ts'])
        for c in (c for c in t['caps'] if c['app'] or c['tag'] == 'manual'):
            at = c['at']
            slack = lambda s: (datetime.datetime.fromisoformat(s['ts']) + datetime.timedelta(seconds=15)).isoformat()
            target = next((s for s in mine if at <= slack(s)), None)          # taken after the last milestone: stays with the turn only
            if target:
                target['caps'].append({'src': c['src'], 'cap': f"{c['ts'][:5]} {c['tag']}" + (f" · {c['note']}" if c['note'] else '')})
    steps.sort(key=lambda s: s['ts'])
    # ---- links between turns
    edges, made = {}, {}
    for t in out:                                           # who made which version, leaving out files that could be anyone's
        for f in t['files']:
            if f['at'] and not f['shared']:
                made.setdefault(os.path.basename(f['path']), []).append((f['at'], t['i'], f['path'], f['sure']))
    def link(a, b, kind, label, sure=True):
        if a != b:
            e = edges.setdefault((a, b, kind), {'names': [], 'sure': False})
            e['sure'] = e['sure'] or sure                  # one certain file is enough to make the link certain
            if label not in e['names']:
                e['names'].append(label)
    named = {n: r for n, r in made.items() if len(n) >= 6}
    for t in out:
        texts = [(t['start'], t['prompt'])] * (t['kind'] != 'job') + [(c['ts'][:19], c['cmd']) for c in dturns[t['i']]['cmds']]
        for when, text in texts:
            for a, name, sure in producer(text, when, named):
                link(a, t['i'], 'file', name, sure)
        for f in t['files']:                                # the same file was changed before by another turn
            if f['at'] and not f['shared']:
                before = [m for m in made[os.path.basename(f['path'])] if m[2] == f['path'] and m[0] < f['at'] and m[1] != t['i']]
                if before:
                    link(max(before)[1], t['i'], 'file', os.path.basename(f['path']), max(before)[3] and f['sure'])
        if t['kind'] == 'msg':                              # message from another agent: find the turn that sent this text
            src = [x for x, d in zip(out, dturns) if x['sid'] != t['sid'] and
                   any(s['ts'][:19] <= t['start'] and same_message(s['text'], t['prompt']) for s in d['sent'])]
            if src:
                link(src[-1]['i'], t['i'], 'msg', src[-1]['who'])
    place = {d['n']: i for i, d in enumerate(dturns)}
    for d in dturns:                                        # from the turn that started a background job to the card of its end
        for j in d['jobs']:
            if j['card'] in place:
                link(place[d['n']], place[j['card']], 'job', j['desc'] or headline(j['cmd']))
    sessions = []
    for t in out:
        if t['sid'] not in [s['sid'] for s in sessions]:
            sessions.append({'sid': t['sid'], 'who': t['who']})
    for s in steps:                                         # milestone from a session without a recorded prompt
        if s['turn'] is None and s['sid'] not in [x['sid'] for x in sessions]:
            sessions.append({'sid': s['sid'], 'who': s['who']})
    rep = report_of(day)
    stats = {'prompts': sum(t['kind'] == 'prompt' for t in out), 'turns': len(out), 'files': len({f['path'] for t in out for f in t['files']}),
             'figs': len({f['path'] for t in out for f in t['files'] if f['img']}), 'caps': len({s['rel'] for s in dscreens} | {c['src'] for t in out for c in t['caps']}), 'cmds': sum(len(t['cmds']) for t in out)}
    return {'day': day, 'built': datetime.datetime.now().isoformat(timespec='seconds'), 'sessions': sessions, 'turns': out, 'steps': steps,
            'edges': [{'a': a, 'b': b, 'kind': k, 'names': v['names'][:8], 'n': len(v['names']), 'sure': v['sure']} for (a, b, k), v in edges.items()], 'stats': stats, 'report': rep}


def js(call, obj):
    return f'{call}({json.dumps(obj, ensure_ascii=False)});\n'.replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def brief(d):
    return {'day': d['day'], 'stats': d['stats'], 'who': [s['who'] for s in d['sessions']], 'report': bool(d['report']),
            'summary': d['report']['summary'] if d['report'] else '', 'todo': d['report']['todo'] if d['report'] else [],
            'steps': [{k: s[k] for k in ('id', 'ts', 'kind', 'status', 'title', 'who', 'auto')} for s in d['steps']]}


def build(only_today=False):
    cfg, turns, by, screens, who = bj.collect()
    marks = [m for m in bi.load('milestones.jsonl') if isinstance(m, dict) and len(str(m.get('ts') or '')) >= 19]
    for n, m in enumerate(marks):                           # a milestone belongs to the day its turn started on, also after midnight
        m.setdefault('id', f'm-line{n}')
        own = [t for t in turns if m.get('session_id') and t['sid'] == m['session_id'] and t['start'][:19] <= m['ts'][:19]]
        m['home'] = own[-1]['start'][:10] if own and bj.minutes(own[-1]['last'], m['ts']) <= 720 else m['ts'][:10]
    os.makedirs(DATA, exist_ok=True)
    days = sorted({t['start'][:10] for t in turns if t['start']} | {s['day'] for s in screens} | {m['home'] for m in marks})
    index_path = os.path.join(DATA, 'days.json')
    index = {}
    if only_today:
        try:
            index = {b['day']: b for b in json.load(open(index_path, encoding='utf-8'))}
            recent = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()      # work may run past midnight
            days = [d for d in days if d >= recent or d not in index]
        except (OSError, ValueError):
            pass
    for day in days:
        d = day_data(day, cfg, turns, by, screens, who, marks)
        bi.write(os.path.join(DATA, day + '.js'), js('RL_DAY', d))
        index[day] = brief(d)
    order = [index[k] for k in sorted(index)]
    bi.write(index_path, json.dumps(order, ensure_ascii=False))
    lang = cfg.get('language') if cfg.get('language') in ('ko', 'en') else 'ko'
    key = hashlib.sha256(LOG.lower().encode('utf-8')).hexdigest()[:10]        # keeps review notes of different projects apart
    bi.write(os.path.join(DATA, 'days.js'), js('RL_INDEX', {'title': cfg.get('title') or 'Agent Research Log', 'lang': lang, 'key': key, 'days': order}))
    page = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flow_page.html')
    bi.write(os.path.join(LOG, 'flow.html'), open(page, encoding='utf-8').read())
    return order


if __name__ == '__main__':
    print(len(build('--today' in sys.argv)), 'day(s) ->', os.path.join(LOG, 'flow.html'))

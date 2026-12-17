"""Builds one HTML journal page per day: Research_Log/days/<date>.html (and days/index.html).

A day is shown as a list of TURNS. A turn is one prompt plus everything that followed in the same
session until its next prompt: the answer, subagent results, files written, result files that changed
during the turn (with links to the saved versions), figures, and the terminal captures taken at the
prompt and at the answer. Click any picture to open the viewer and step through with the arrow keys.

Run directly, or let build_index.py call it (it does so at the end of every rebuild)."""
import os, re, json, glob, html, bisect, datetime
import build_index as bi

LOG, PROJ, esc = bi.LOG, bi.PROJ, bi.esc
IMG_EXT = ('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp')

I18N = {
    'ko': {'j_title': '작업 일지', 'j_all': '전체 일지', 'j_back': '← 전체 기록(타임라인)', 'j_prev': '← 이전 날', 'j_next': '다음 날 →',
           'j_summary': '하루 요약', 'j_turns': '차례', 'j_prompts': '지시', 'j_files': '바뀐 결과 파일', 'j_figs': '그림', 'j_caps': '화면 캡처',
           'j_sessions': '세션', 'j_report': '일일 보고서', 'j_report_page': '보고서만 따로 보기', 'j_noreport': '이 날의 일일 보고서가 아직 없습니다. Claude에게 /research-log 라고 입력하면 요약, 결정, 미완성 작업, 다음 할 일을 정리해 줍니다.', 'j_unanswered': '답변 기록 없이 끝난 지시', 'j_search': '검색어 (지시, 답변, 파일 이름)', 'j_allwho': '작성자 전체',
           'j_only': '결과가 있는 차례만', 'j_userprompts': '내가 입력한 지시만', 'j_shown': '표시',
           'j_answer': '답변', 'j_sub': '하위 에이전트 결과', 'j_results': '이 차례의 결과', 'j_written': '직접 쓴 파일',
           'j_changed': '이 시간에 바뀐 결과 파일', 'j_bytime': '시각 기준', 'j_recorded': '기록', 'j_versions': '버전',
           'j_cmds': '실행한 명령', 'j_flow': '흐름도와 리뷰', 'j_noresult': '기록된 결과 없음', 'j_more': '전체 보기', 'j_dur': '분', 'j_gallery': '이 날의 그림과 화면 캡처',
           'j_noanswer': '(답변 기록 없음)', 'prompt': '지시', 'msg': '에이전트 메시지', 'sys': '자동 알림', 'job': '백그라운드 작업 끝남', 'j_bybg': '백그라운드 작업 중에 생김',
           'j_days': '날짜별 일지', 'j_open': '일지 열기', 'j_day': '날짜', 'j_note': '내부 열람용입니다. 민감한 정보가 있을 수 있으므로 외부로 공유하지 않습니다.',
           'lb_help': '← → 이동, Home/End 처음·끝, Esc 닫기, 그림 클릭 = 원래 크기', 'j_to_turn': '이 차례로 이동', 'j_time_note': '여러 세션이 동시에 일하면 다른 세션의 결과가 섞일 수 있습니다'},
    'en': {'j_title': 'Work journal', 'j_all': 'All journals', 'j_back': '← Full log (timeline)', 'j_prev': '← Previous day', 'j_next': 'Next day →',
           'j_summary': 'Day summary', 'j_turns': 'turns', 'j_prompts': 'prompts', 'j_files': 'result files changed', 'j_figs': 'figures', 'j_caps': 'screen captures',
           'j_sessions': 'sessions', 'j_report': 'Daily report', 'j_report_page': 'report only', 'j_noreport': 'No daily report for this day yet. Type /research-log in Claude Code to have the summary, decisions, unfinished work and next steps written.', 'j_unanswered': 'Prompts that ended without a recorded answer', 'j_search': 'Search (prompts, answers, file names)', 'j_allwho': 'All authors',
           'j_only': 'Only turns with results', 'j_userprompts': 'Only prompts I typed', 'j_shown': 'shown',
           'j_answer': 'Answer', 'j_sub': 'Subagent result', 'j_results': 'Results of this turn', 'j_written': 'Files written directly',
           'j_changed': 'Result files changed during this turn', 'j_bytime': 'by time', 'j_recorded': 'recorded', 'j_versions': 'versions',
           'j_cmds': 'Commands run', 'j_flow': 'Flow and review', 'j_noresult': 'No recorded results', 'j_more': 'show all', 'j_dur': 'min', 'j_gallery': 'Figures and screen captures of the day',
           'j_noanswer': '(no answer recorded)', 'prompt': 'Prompt', 'msg': 'Agent message', 'sys': 'Notification', 'job': 'Background job ended', 'j_bybg': 'appeared while a background job was running',
           'j_days': 'Journal by day', 'j_open': 'Open journal', 'j_day': 'Date', 'j_note': 'Internal use only. It may hold sensitive data; do not share.',
           'lb_help': '← → move, Home/End first/last, Esc close, click image = full size', 'j_to_turn': 'Go to this turn', 'j_time_note': 'With several sessions working at once, results of another session can be mixed in'},
}
T = lambda k: f"<span data-k='{k}'>{esc(I18N['ko'][k])}</span>"


SECTION_STYLE = [  # heading keyword -> css class (first match wins)
    (('미완성', '미완료', '진행 중', '대기', '막힌', 'unfinished', 'open', 'in progress', 'pending', 'blocked'), 'sec-open'),
    (('질문', '정해', '기다리', '확인이 필요', 'question', 'waiting', 'needs decision'), 'sec-ask'),
    (('결정', 'decision'), 'sec-done'),
    (('다음', 'next', 'todo', '할 일'), 'sec-next'),
    (('검증', '한계', '주의', '위험', 'verif', 'risk', 'caveat', 'limit'), 'sec-warn'),
]


def md_to_html(text):
    """Markdown subset for daily reports: headings, nested bullets, numbered lists, task boxes (- [ ] / - [x]),
    tables, bold, code, links. Everything is escaped first. Each '## ' section becomes a card; sections whose
    heading mentions unfinished work, questions, decisions or next steps get their own colour."""
    def inline(s):
        s = esc(s)
        s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
        s = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', s)
        return re.sub(r'\[([^\]]+)\]\(((?:https?://|\.\.?/|[\w./\-]+\.(?:md|html|csv|xlsx|png))[^)\s]*)\)', r'<a href="\2">\1</a>', s)
    out, stack, table, open_sec = [], [], False, False

    def close_lists(depth=0):
        while len(stack) > depth:
            out.append('</li></%s>' % stack.pop())

    def close_table():
        nonlocal table
        if table:
            out.append('</table>'); table = False
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r'^(\s*)([-*]|\d+[.)])\s+(.*)$', line)
        if not s:
            close_table()
            continue
        if s.startswith('#'):
            close_lists(); close_table()
            n = len(s) - len(s.lstrip('#'))
            title = s.lstrip('#').strip()
            if n <= 2:
                if open_sec:
                    out.append('</section>')
                cls = next((c for keys, c in SECTION_STYLE if any(k in title.lower() for k in keys)), '') if n == 2 else 'sec-title'
                out.append(f'<section class="rsec {cls}"><h{n + 2}>{inline(title)}</h{n + 2}>')
                open_sec = True
            else:
                out.append(f'<h5>{inline(title)}</h5>')
        elif m:
            close_table()
            depth = len(m.group(1).replace('\t', '  ')) // 2 + 1
            kind = 'ol' if m.group(2)[0].isdigit() else 'ul'
            if depth > len(stack):
                while depth > len(stack):
                    out.append(f'<{kind}><li>'); stack.append(kind)
            else:
                close_lists(depth)
                out.append('</li><li>')
            item = m.group(3)
            box = re.match(r'^\[( |x|X)\]\s+(.*)$', item)
            if box:
                done = box.group(1) != ' '
                out.append(f'<span class="box {"done" if done else "todo"}">{"✔" if done else "☐"}</span> ' + inline(box.group(2)))
            else:
                out.append(inline(item))
        elif s.startswith('|') and s.endswith('|'):
            close_lists()
            cells = [c.strip() for c in s[1:-1].split('|')]
            if all(re.fullmatch(r':?-{2,}:?', c) for c in cells):
                continue
            if not table:
                out.append('<table class="md"><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells) + '</tr>'); table = True
            else:
                out.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in cells) + '</tr>')
        else:
            close_lists(); close_table()
            out.append(f'<p>{inline(s)}</p>')
    close_lists(); close_table()
    if open_sec:
        out.append('</section>')
    return '\n'.join(out)


REPORT_CSS = """.rsec{background:#fff;border:1px solid #dde3ea;border-left:5px solid #9fb0c6;border-radius:6px;padding:8px 16px 10px;margin:10px 0}
.rsec h3,.rsec h4{margin:4px 0 6px}.rsec.sec-title{border-left-color:#1f2a3a;background:#f4f6f9}.rsec.sec-open{border-left-color:#e08a00;background:#fff8ec}
.rsec.sec-ask{border-left-color:#c0392b;background:#fff3f1}.rsec.sec-done{border-left-color:#1e9e63;background:#f1fbf5}
.rsec.sec-next{border-left-color:#2a78d6;background:#f1f6fe}.rsec.sec-warn{border-left-color:#8a78d6;background:#f6f4fd}
.rsec ul,.rsec ol{margin:4px 0;padding-left:22px}.rsec li{margin:2px 0}.box{font-weight:bold}.box.todo{color:#c26a00}.box.done{color:#1e9e63}
table.md{border-collapse:collapse;margin:8px 0;background:#fff}table.md td,table.md th{border:1px solid #dde3ea;padding:4px 8px;text-align:left;vertical-align:top}
table.md th{background:#eef2f7}code{background:#eef2f7;padding:0 3px;border-radius:3px}"""

REPORT_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>__DAY__ · daily report</title>
<style>body{font:15px/1.6 'Malgun Gothic','Segoe UI',sans-serif;max-width:980px;margin:24px auto;padding:0 20px;color:#1c2430;background:#f3f5f8}
a{color:#1f4f8f}.nav{margin-bottom:10px}@media print{body{background:#fff}.nav{display:none}}__CSS__</style></head>
<body><div class="nav"><a href="../days/__DAY__.html">← __DAY__ journal</a> · <a href="../index.html">index</a></div>__BODY__</body></html>"""


def named_in(name, text):
    """Places where this file name occurs in the text as a whole name: [(folder part, position)]."""
    if name not in text:
        return []
    return [(m.group(1), m.start()) for m in re.finditer(r'([^\s"\'`=,;()<>|]{0,300})(?<![A-Za-z0-9_\-.])' + re.escape(name) + r'(?![A-Za-z0-9_\-]|\.[A-Za-z0-9])', text)]


# A script sent to the background by the shell itself: nobody reports its end.
DETACHED = re.compile(r'(?=.*(?:python|rscript|\.(?:py|r|sh|ps1|bat|groovy)\b))(?:.*\b(?:nohup|setsid|start-process)\b|.*\bstart\s+/b\b|.*[^&>]&\s*$)', re.I | re.S)


def note_of(text):
    """Task id, status and summary of a <task-notification>."""
    get = lambda tag: (re.search(f'<{tag}>(.*?)</{tag}>', text, re.S) or [None, ''])[1].strip()
    return get('task-id'), get('status'), get('summary')


def collect():
    cfg = bi.load_cfg(strict=True)
    labels = cfg.get('session_labels', {})
    who = lambda sid: labels.get(sid) or ('codex' if str(sid).startswith('codex-') else (sid or '?')[:8])
    events = sorted(bi.load('events/**/*.jsonl'), key=lambda r: r.get('ts', ''))
    arts = bi.load('artifacts.jsonl')
    # ---- turns per session
    turns, open_turn, jobs = [], {}, {}                     # jobs: (session, task id) -> background job
    for e in events:
        sid, ev = e.get('session_id'), e.get('event')
        if ev == 'UserPromptSubmit':
            head = str(e.get('prompt') or '').lstrip()[:200]
            kind = 'msg' if any(m in head for m in bi.AGENT_MSG) else 'sys' if head.startswith(bi.SYSTEM_MSG) else 'prompt'
            if sid in open_turn:
                open_turn[sid]['end'] = e.get('ts', '')
            text = str(e.get('prompt') or '')
            if kind == 'msg':
                text = bi.clean_message(text)
            job = None
            if head.startswith('<task-notification'):
                task, status, summary = note_of(text)
                job = jobs.get((sid, task))
                if job:
                    job.update(end=e.get('ts', ''), status=status or 'completed')
                if sid in open_turn and e.get('prompt_id') and e['prompt_id'] == open_turn[sid]['pid']:
                    open_turn[sid]['last'] = e.get('ts', '')   # arrived while the agent was working: not a turn of its own
                    open_turn[sid]['end'] = None
                    open_turn[sid]['notes'].append(e.get('ts', ''))
                    continue
                if job:                                    # the agent takes up the finished job: a card of its own
                    kind, job['card'] = 'job', len(turns)
                    text = f"{job['desc'] or job['cmd'].splitlines()[0]}\n\n{job['start'][:16].replace('T', ' ')} → {job['end'][:16].replace('T', ' ')} · {summary}\n\n{job['cmd']}"
            t = {'sid': sid, 'who': who(sid), 'kind': kind, 'start': e.get('ts', ''), 'end': None, 'prompt': text,
                 'answers': [], 'subs': [], 'written': [], 'writes': [], 'cmds': [], 'sent': [], 'n': len(turns), 'pid': e.get('prompt_id'), 'notes': [], 'jobs': [], 'job': job, 'stopped': None, 'last': e.get('ts', '')}
            turns.append(t)
            open_turn[sid] = t
        elif sid in open_turn:
            if ev == 'MilestoneReminder':                  # the kit's own note, not work
                continue
            t = open_turn[sid]
            t['last'] = e.get('ts', '') or t['last']
            if ev in ('Stop', 'PostToolUse'):               # work after an answer (background tasks) means: busy again
                t['stopped'] = e.get('ts', '') if ev == 'Stop' else None
            if ev == 'Stop' and isinstance(e.get('running'), list):
                for (s, task), j in jobs.items():          # stopped without a notification: gone from the list of running tasks
                    if s == sid and task in e['running']:
                        j['seen'] = True
                    elif s == sid and not j['end'] and j['seen']:
                        j['end'] = e.get('ts', '')
            if ev == 'Stop' and e.get('response'):
                t['answers'].append((e.get('ts', ''), str(e['response'])))
            elif ev == 'SubagentStop' and e.get('response'):
                t['subs'].append((e.get('ts', ''), str(e['response'])))
            elif ev == 'PostToolUse' and e.get('file_path') and not e.get('failed'):
                try:
                    rel = os.path.relpath(e['file_path'], PROJ).replace(os.sep, '/')
                except ValueError:
                    rel = e['file_path']
                t['written'].append(rel)
                t['writes'].append((e.get('ts', ''), rel))
            elif ev == 'PostToolUse' and e.get('message'):
                t['sent'].append({'ts': e.get('ts', ''), 'to': e.get('to') or '', 'text': e['message']})
            elif ev == 'PostToolUse' and e.get('command'):
                t['cmds'].append({'ts': e.get('ts', ''), 'cmd': e['command'], 'desc': e.get('description') or '',
                                  'failed': bool(e.get('failed')), 'error': e.get('error') or ''})
                if not e.get('failed') and (e.get('job') or DETACHED.match(e['command'])):
                    j = {'turn': t['n'], 'card': None, 'start': e.get('ts', ''), 'end': None, 'status': '', 'cmd': e['command'], 'desc': e.get('description') or '',
                         'tracked': bool(e.get('job')), 'seen': bool(e.get('job')) and not e.get('agent_type')}       # a subagent's job may be missing from the main list
                    jobs[(sid, e.get('job') or f"detached {e.get('ts')} {len(jobs)}")] = j
                    t['jobs'].append(j)
    for t in turns:
        t['work_end'] = (datetime.datetime.fromisoformat(t['last']) + datetime.timedelta(seconds=30)).isoformat(timespec='seconds')
        if not t['end']:                                   # last turn of a session: allow a little time after the last event
            end = datetime.datetime.fromisoformat(t['last']) + datetime.timedelta(seconds=90)
            t['end'] = end.isoformat(timespec='seconds')
    # ---- artifacts: versions by path
    by = {}
    for a in arts:
        by.setdefault(a['path'], []).append(a)
    # ---- screens
    meta = {c.get('path'): c for c in bi.load('captures.jsonl')}      # written by rlog.py for app windows
    screens = []
    for p in glob.glob(os.path.join(LOG, 'screens', '*', '*.png')):
        day, base = os.path.basename(os.path.dirname(p)), os.path.basename(p)[:-4]
        m = re.match(r'(\d{2})(\d{2})(\d{2})(?:_([a-z]+))?(?:_(.+))?$', base)
        if not m or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
            continue
        rel = os.path.relpath(p, LOG).replace(os.sep, '/')
        c = meta.get(rel, {})
        screens.append({'day': day, 'time': f'{m.group(1)}:{m.group(2)}:{m.group(3)}', 'tag': m.group(4) or '', 'who': m.group(5) or '',
                        'rel': rel, 'sid': c.get('session_id') or '', 'app': c.get('app') or (m.group(5) if m.group(4) == 'app' else ''),
                        'note': c.get('note') or ''})
    screens.sort(key=lambda s: (s['day'], s['time']))
    alive = {}
    for t in turns:
        alive[t['sid']] = max(alive.get(t['sid'], ''), t['last'])
    for (sid, _), j in jobs.items():                        # until when the job was certainly running (None: not known)
        j['until'] = j['end'] or (alive[sid] if j['tracked'] else None)
    allocate(turns, by, screens, list(jobs.values()))
    return cfg, turns, by, screens, who


def allocate(turns, by, screens, jobs=()):
    """Fills in for every turn: 'changed' [(path, version, written by a file tool)], 'shared' {(path, time)}, 'bg' {(path, time)} and 'caps'.

    Written directly = this turn has a file-tool record within seconds of the version's time. Everything else goes by time:
    the file changed while the turn was working (prompt .. last event + 30 s). If several turns were working then, of any
    session and also across midnight, nobody can say whose it is: the version is 'shared'.

    Background jobs go on after the answer. What appears while one is running ('bg') belongs to the card of its end, or to
    the turn that started it if its end was never reported; see job_claims."""
    stamp = lambda v: v.get('modified') or v.get('ts', '')
    num = lambda ts: datetime.datetime.fromisoformat(ts).timestamp()
    versions = sorted(((stamp(v), path, v) for path, vs in by.items() for v in vs if stamp(v)), key=lambda x: x[:2])
    times = [v[0] for v in versions]
    near = {}                                               # path -> [(time, turn)]
    for n, t in enumerate(turns):
        for ts, path in t['writes']:
            near.setdefault(path.lower(), []).append((num(ts), n))
    claims = [set() for _ in versions]
    direct = {}
    for k, (m, path, v) in enumerate(versions):
        hits = [(abs(w - num(m)), n) for w, n in near.get(path.lower(), []) if abs(w - num(m)) <= 10]
        if hits:
            direct[k] = min(hits)[1]
    for n, t in enumerate(turns):
        for k in range(bisect.bisect_left(times, t['start']), bisect.bisect_right(times, min(t['work_end'], t['end']))):      # a session's next prompt ends the turn
            if k not in direct:
                claims[k].add(n)
    bg = {}
    for k, (m, path, v) in enumerate(versions) if jobs else ():
        if k not in direct:
            claims[k], bg[k] = job_claims(turns, jobs, m, os.path.basename(path), claims[k])
    for t in turns:
        t['changed'], t['shared'], t['bg'] = [], set(), set()
    for k, (m, path, v) in enumerate(versions):
        for n in ([direct[k]] if k in direct else sorted(claims[k])):
            turns[n]['changed'].append((path, v, k in direct))
            if len(claims[k]) > 1:
                turns[n]['shared'].add((path, v.get('modified') or v.get('ts')))
            if n in bg.get(k, ()):
                turns[n]['bg'].add((path, v.get('modified') or v.get('ts')))
    for t in turns:
        t['changed'].sort(key=lambda x: (not x[2], x[1].get('modified', '')))
        t['caps'] = [s for s in screens if t['start'][:10] <= s['day'] <= t['end'][:10] and owns(t, s)]


def job_claims(turns, jobs, when, name, working):
    """Who may have made a file that changed at `when`: (turns, those of them that come from a background job).
    `working` are the turns that were working then."""
    owner = lambda j: j['turn'] if j['card'] is None else j['card']
    ts = lambda s, add=0: (datetime.datetime.fromisoformat(s) + datetime.timedelta(seconds=add)).isoformat(timespec='seconds')
    begun = [j for j in jobs if j['start'] <= when <= ts(j['start'], 86400 * 7)]
    sure = [j for j in begun if j['until'] and when <= j['until']]
    maybe = [j for j in begun if not j['end'] and j not in sure and when <= ts(j['start'], 86400)]        # end not known: at most a day
    names = lambda n: any(named_in(name, c['cmd']) for c in turns[n]['cmds'])
    said = [j for j in sure + maybe if named_in(name, j['cmd'])]
    if said:                                                # the job's command names the file
        mine = {owner(j) for j in said}
        rest = {n for n in working if n not in mine and n not in {j['turn'] for j in said} and names(n)}
        return mine | rest, mine
    if not sure:
        if working or not maybe:
            return working, set()
        last = owner(max(maybe, key=lambda j: j['start']))
        return {last}, {last}
    busy = {n for n in working if not turns[n]['stopped'] or when <= turns[n]['stopped']}
    starters = {j['turn'] for j in sure}
    sure = [j for j in sure if j['turn'] not in busy]       # the turn that started it is still at work: its own either way
    working = working - (starters - busy)
    mine = {owner(j) for j in sure}
    # a turn that only talked while the job was running did not make the file
    rest = {n for n in working if n in mine or not mine or turns[n]['cmds'] or turns[n]['writes'] or turns[n]['subs']}
    return mine | rest, mine


def day_turns(day, turns, by, screens):
    """The turns that started on this day (see allocate), and the day's own captures and result-file versions."""
    dturns = [t for t in turns if t['start'][:10] == day]
    dscreens = [s for s in screens if s['day'] == day]
    versions = [(path, v) for path, vs in by.items() for v in vs if (v.get('modified') or v.get('ts', ''))[:10] == day]
    return dturns, dscreens, versions


def owns(t, s):
    """Does this capture belong to this turn?"""
    at = s['day'] + 'T' + s['time']
    if s['app'] or not s['who']:                            # app window or manual capture: by session when known, otherwise by working time
        if s['sid'] and s['sid'] != t['sid']:
            return False
        return t['start'][:19] <= at < (t['end'] if s['sid'] else t['work_end'])[:19]
    return s['who'] == t['who'] and (t['start'][:19] <= at < t['end'][:19] or
                                     (s['day'] == t['start'][:10] and abs(_sec(s['time']) - _sec(t['start'][11:19])) <= 4))


TURN_INFO = {}   # (session, time of a prompt event) -> {'day', 'i': its turn, 'files': n, 'figs': n, 'caps': n}; filled by build(), read by build_index


def build():
    TURN_INFO.clear()
    cfg, turns, by, screens, who = collect()
    lang = cfg.get('language', 'ko') if cfg.get('language') in I18N else 'ko'
    title = cfg.get('title') or bi.I18N['ko']['title']
    days = sorted({t['start'][:10] for t in turns if t['start']} | {s['day'] for s in screens})
    outdir = os.path.join(LOG, 'days')
    os.makedirs(outdir, exist_ok=True)
    tz = lambda ts: ts[11:19]
    summary = []
    for di, day in enumerate(days):
        dturns, dscreens, versions = day_turns(day, turns, by, screens)
        cards, fig_n, used_files = [], 0, set()
        for i, t in enumerate(dturns):
            written, changed, caps = list(dict.fromkeys(t['written'])), t['changed'], t['caps']
            figs = [(p, v) for p, v, _ in changed if p.lower().endswith(IMG_EXT) and v.get('copy')]
            fig_n += len(figs)
            used_files.update(p for p, _, _ in changed)
            # result block
            res = []
            if changed or written:
                rows = []
                seen = set()
                for p, v, direct in changed:
                    key = (p, v.get('ts'))
                    if key in seen:
                        continue
                    seen.add(key)
                    link = f"<a href='../{esc(v['copy'])}'>{esc(p)}</a>" if v.get('copy') else esc(p)
                    n = len(by.get(p, []))
                    rows.append(f"<li>{link} <span class='meta'>{esc((v.get('modified') or '')[11:16])} · {v.get('size', 0):,} B"
                                f"{' · ' + str(n) + ' ' + T('j_versions') if n > 1 else ''} · {T('j_recorded') if direct else T('j_bybg') if (p, v.get('modified') or v.get('ts')) in t['bg'] else T('j_bytime')}</span></li>")
                extra = [w for w in written if w.lower() not in {p.lower() for p, _, _ in changed}]
                rows += [f"<li>{esc(w)} <span class='meta'>{T('j_recorded')}</span></li>" for w in extra]
                more = f"<details><summary>{T('j_more')} ({len(rows)})</summary><ul class='files'>{''.join(rows[8:])}</ul></details>" if len(rows) > 8 else ''
                res.append(f"<div class='rh'>{T('j_changed')} ({len(rows)})</div><ul class='files'>{''.join(rows[:8])}</ul>{more}")
            if figs:
                res.append("<div class='gal'>" + ''.join(
                    f"<figure><a class='lb' data-g='day' data-cap='{esc(p)}' data-turn='t{i}' href='../{esc(v['copy'])}'><img loading='lazy' src='../{esc(v['copy'])}'></a>"
                    f"<figcaption>{esc(os.path.basename(p))}</figcaption></figure>" for p, v in figs) + "</div>")
            if caps:
                res.append("<div class='gal caps'>" + ''.join(
                    f"<figure><a class='lb' data-g='day' data-cap='{esc(s['time'])} {esc(s['tag'])} {esc(s['who'])}' data-turn='t{i}' href='../{esc(s['rel'])}'>"
                    f"<img loading='lazy' src='../{esc(s['rel'])}'></a><figcaption>{esc(s['time'])} {esc(s['app'] or s['tag'])}{' · ' + esc(s['note']) if s['note'] else ''}</figcaption></figure>" for s in caps) + "</div>")
            if t['cmds']:
                res.append(f"<details class='cmds'><summary>{T('j_cmds')} ({len(t['cmds'])})</summary><ul class='files'>" + ''.join(
                    f"<li><span class='meta'>{esc(tz(c['ts']))}</span> {'<b>✗</b> ' if c['failed'] else ''}{esc(c['desc'])}<pre>{esc(c['cmd'])}{esc(chr(10) + c['error']) if c['error'] else ''}</pre></li>" for c in t['cmds']) + "</ul></details>")
            has = bool(changed or written or figs or caps)
            for ts in t['notes']:
                TURN_INFO[(t['sid'], ts)] = {'day': day, 'i': i, 'files': 0, 'figs': 0, 'caps': 0}
            TURN_INFO[(t['sid'], t['start'])] = {'day': day, 'i': i, 'files': len({p for p, _, _ in changed} | set(written)), 'figs': len(figs), 'caps': len(caps)}
            prompt = t['prompt']
            pshort = esc(prompt[:600]) + ('…' if len(prompt) > 600 else '')
            pfull = f"<details><summary>{pshort}</summary><pre>{esc(prompt)}</pre></details>" if len(prompt) > 600 else f"<div class='ptext'>{pshort}</div>"
            ans = ''
            for ts, a in t['answers']:
                ashort = esc(a[:900]) + ('…' if len(a) > 900 else '')
                body = f"<details><summary>{ashort}</summary><pre>{esc(a)}</pre></details>" if len(a) > 900 else f"<div class='atext'>{ashort}</div>"
                ans += f"<div class='ans'><div class='rh'>{T('j_answer')} <span class='meta'>{esc(tz(ts))}</span></div>{body}</div>"
            for ts, a in t['subs']:
                ans += (f"<details class='sub'><summary>{T('j_sub')} <span class='meta'>{esc(tz(ts))}</span> {esc(a[:140])}…</summary><pre>{esc(a)}</pre></details>")
            if not t['answers'] and not t['subs']:
                ans = f"<div class='ans none'>{T('j_noanswer')}</div>"
            mins = minutes(t['start'], t['last'])
            cards.append(
                f"<section class='turn k-{t['kind']}' id='t{i}' data-w='{esc(t['who'])}' data-k2='{t['kind']}' data-has='{int(has)}'>"
                f"<header><span class='time'>{esc(tz(t['start']))}</span><span class='who'>{esc(t['who'])}</span>"
                f"<span class='badge'>{T(t['kind'])}</span><span class='meta'>{mins} {T('j_dur')}</span></header>"
                f"<div class='prompt'>{pfull}</div>{ans}"
                f"<div class='res'><div class='rt'>{T('j_results')}</div>{''.join(res) or '<div class=none>' + T('j_noresult') + '</div>'}</div></section>")
        # day gallery (everything of the day, in time order)
        gal = []
        for path, v in sorted(versions, key=lambda x: x[1].get('modified', '')):
            if path.lower().endswith(IMG_EXT) and v.get('copy'):
                gal.append(((v.get('modified') or '')[11:19], f"<figure><a class='lb' data-g='gal' data-cap='{esc(path)}' href='../{esc(v['copy'])}'>"
                            f"<img loading='lazy' src='../{esc(v['copy'])}'></a><figcaption>{esc((v.get('modified') or '')[11:16])} {esc(os.path.basename(path))}</figcaption></figure>"))
        for s in dscreens:
            gal.append((s['time'], f"<figure><a class='lb' data-g='gal' data-cap='{esc(s['time'])} {esc(s['tag'])} {esc(s['who'])}' href='../{esc(s['rel'])}'>"
                        f"<img loading='lazy' src='../{esc(s['rel'])}'></a><figcaption>{esc(s['time'][:5])} {esc(s['tag'])} {esc(s['who'])}</figcaption></figure>"))
        gal.sort(key=lambda x: x[0])
        rpt = os.path.join(LOG, 'daily_reports', day + '.md')
        report = ''
        if os.path.exists(rpt):
            body = md_to_html(open(rpt, encoding='utf-8').read())
            report = (f"<details class='report' open><summary>{T('j_report')} <a class='meta' href='../daily_reports/{esc(day)}.html'>[{T('j_report_page')}]</a></summary>{body}</details>")
            bi.write(os.path.join(LOG, 'daily_reports', day + '.html'), 
                REPORT_PAGE.replace('__CSS__', REPORT_CSS).replace('__DAY__', esc(day)).replace('__BODY__', body))
        else:
            report = f"<div class='noreport'>{T('j_noreport')}</div>"
        unanswered = [(i, t) for i, t in enumerate(dturns) if t['kind'] == 'prompt' and not t['answers']]
        if unanswered:
            report += (f"<div class='auto'><b>{T('j_unanswered')}</b> ({len(unanswered)}): " + ' · '.join(
                f"<a href='#t{i}' class='tj'>{esc(t['start'][11:16])} {esc(t['who'])}</a>" for i, t in unanswered[:30]) + '</div>')
        whos = sorted({t['who'] for t in dturns})
        nprompt = sum(t['kind'] == 'prompt' for t in dturns)
        stats = (f"{T('j_turns')} {len(dturns)} · {T('j_prompts')} {nprompt} · {T('j_files')} {len({p for p, _ in versions})} · "
                 f"{T('j_figs')} {sum(1 for p, v in versions if p.lower().endswith(IMG_EXT))} · {T('j_caps')} {len(dscreens)} · {T('j_sessions')} {esc(', '.join(whos))}")
        prev_l = f"<a href='{days[di - 1]}.html'>{T('j_prev')}</a>" if di else ''
        next_l = f"<a href='{days[di + 1]}.html'>{T('j_next')}</a>" if di + 1 < len(days) else ''
        page = (PAGE.replace('__RCSS__', REPORT_CSS).replace('__TITLE__', esc(title)).replace('__DAY__', esc(day)).replace('__LANG__', lang)
                .replace('__I18N__', json.dumps(I18N, ensure_ascii=False)).replace('__STATS__', stats).replace('__PREV__', prev_l).replace('__NEXT__', next_l)
                .replace('__WHO__', ''.join(f"<option value='{esc(w)}'>{esc(w)}</option>" for w in whos)).replace('__REPORT__', report)
                .replace('__CARDS__', ''.join(cards)).replace('__GAL__', ''.join(g for _, g in gal) or T('j_noresult')))
        for k in I18N['ko']:
            page = page.replace('{{' + k + '}}', T(k))
        bi.write(os.path.join(outdir, day + '.html'), page)
        summary.append({'day': day, 'turns': len(dturns), 'prompts': nprompt, 'files': len({p for p, _ in versions}),
                        'captures': len(dscreens), 'who': ', '.join(whos)})
    json.dump(summary, open(os.path.join(outdir, 'days.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return summary


def minutes(a, b):
    return max(0, round((datetime.datetime.fromisoformat(b) - datetime.datetime.fromisoformat(a)).total_seconds() / 60))


def _sec(hms):
    h, m, s = (int(x) for x in hms.split(':'))
    return h * 3600 + m * 60 + s


PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>__DAY__ · __TITLE__</title>
<style>body{font:14px/1.55 'Malgun Gothic','Segoe UI',sans-serif;margin:0;color:#1c2430;background:#f3f5f8}
.top{background:#1f2a3a;color:#fff;padding:12px 24px;display:flex;gap:16px;align-items:center;flex-wrap:wrap;position:sticky;top:0;z-index:3}
.top h1{font-size:17px;margin:0}.top a{color:#b9cbe3;text-decoration:none}.top select{padding:3px}.top .sp{flex:1}
main{max-width:1180px;margin:0 auto;padding:16px 24px 60px}.note{color:#8a4b00;background:#fff3e0;padding:8px 12px;margin:0 0 12px}
.stats{color:#445;margin:6px 0 14px}.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:10px 0 16px}
.bar input[type=search]{padding:6px 10px;width:300px}.bar select{padding:6px}.cnt{color:#667;font-size:12px}
details.report{background:transparent;margin-bottom:16px}.noreport,.auto{background:#fff;border:1px dashed #c7cfda;border-radius:6px;padding:8px 14px;margin:0 0 12px;color:#556}.auto a{white-space:nowrap}__RCSS__
details.report>summary{font-weight:bold;cursor:pointer;font-size:16px}
.turn{background:#fff;border:1px solid #dde3ea;border-left:5px solid #e0a100;border-radius:6px;margin:0 0 14px;padding:10px 16px}
.turn.k-msg{border-left-color:#8a78d6}.turn.k-sys{border-left-color:#aab3bf}.turn.k-job{border-left-color:#00896c}.turn.hit{outline:3px solid #e08a00}
.turn header{display:flex;gap:10px;align-items:baseline;margin-bottom:6px}.time{font-weight:bold;font-size:15px}.who{font-weight:bold;color:#1f4f8f}
.badge{background:#eef2f7;border-radius:10px;padding:0 8px;font-size:12px}.meta{color:#778;font-size:12px}
.prompt{background:#fff8e3;border-radius:4px;padding:8px 10px;white-space:pre-wrap;word-break:break-word}.k-msg .prompt{background:#f3f0fc}.k-sys .prompt{background:#f1f3f6;color:#556}.k-job .prompt{background:#ecf8f4}
.ans{margin-top:8px;padding:8px 10px;background:#eef6ff;border-radius:4px;white-space:pre-wrap;word-break:break-word}.ans.none,.none{color:#889;background:none;padding:2px 0}
.rh{font-weight:bold;font-size:12px;color:#445;margin-bottom:2px}pre{white-space:pre-wrap;word-break:break-word;background:#f6f8fa;padding:8px;margin:6px 0 0}
details.sub{margin-top:6px;color:#445;font-size:13px}.res{margin-top:10px;border-top:1px dashed #cfd6df;padding-top:8px}
.rt{font-weight:bold;margin-bottom:4px}ul.files{margin:2px 0 6px;padding-left:18px}ul.files li{word-break:break-all}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;margin-top:8px}.gal.caps{grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
#all .gal{grid-template-columns:repeat(auto-fill,minmax(210px,1fr))}figure{margin:0}.gal img{width:100%;border:1px solid #ccd;background:#fff}
figcaption{font-size:11px;color:#556;word-break:break-all}h2{margin:28px 0 8px;border-bottom:2px solid #1f2a3a;padding-bottom:4px}
#lb{position:fixed;inset:0;background:rgba(10,14,20,.94);display:none;z-index:9;flex-direction:column;align-items:center;justify-content:center}
#lb.on{display:flex}#lb img{max-width:94vw;max-height:82vh;border:0;cursor:zoom-in}#lb.zoom{overflow:auto;justify-content:flex-start}
#lb.zoom img{max-width:none;max-height:none;cursor:zoom-out}#lbcap{color:#e6edf5;padding:8px 14px;font-size:13px;text-align:center;word-break:break-all}
#lbcap a{color:#ffd27a}#lb button{position:fixed;top:50%;transform:translateY(-50%);background:rgba(255,255,255,.14);color:#fff;border:0;font-size:34px;width:54px;height:84px;cursor:pointer;border-radius:6px}
#lbp{left:10px}#lbn{right:10px}#lb #lbx{top:34px;right:10px;left:auto;height:44px;width:44px;font-size:24px}</style></head>
<body><div class="top"><h1>__DAY__ · {{j_title}}</h1><a href="../index.html">{{j_back}}</a><a href="index.html">{{j_all}}</a><a href="../flow.html#day=__DAY__">{{j_flow}}</a>
<span class="sp"></span>__PREV__ __NEXT__<select id="lang"><option value="ko">한국어</option><option value="en">English</option></select></div>
<main><p class="note">{{j_note}}</p><div class="stats">__STATS__</div>__REPORT__
<div class="bar"><input type="search" id="q" data-ph="j_search"><select id="fw"><option value="" data-k="j_allwho"></option>__WHO__</select>
<label><input type="checkbox" id="up"> {{j_userprompts}}</label><label><input type="checkbox" id="hr"> {{j_only}}</label><span id="cnt" class="cnt"></span></div>
__CARDS__
<h2 id="all">{{j_gallery}}</h2><div class="gal">__GAL__</div></main>
<div id="lb"><button id="lbp">&#8249;</button><img id="lbi" alt=""><div id="lbcap"></div><button id="lbn">&#8250;</button><button id="lbx">&times;</button></div>
<script>(function(){var I=__I18N__,D=document,$=function(i){return D.getElementById(i)},lang;
function setLang(l){lang=I[l]?l:'ko';D.documentElement.lang=lang;var M=I[lang];
D.querySelectorAll('[data-k]').forEach(function(e){if(M[e.dataset.k]!=null)e.textContent=M[e.dataset.k]});
D.querySelectorAll('[data-ph]').forEach(function(e){e.placeholder=M[e.dataset.ph]});$('lang').value=lang;try{localStorage.setItem('rl_lang',lang)}catch(e){}flt()}
var cards=[].slice.call(D.querySelectorAll('.turn')),txt=cards.map(function(c){return c.textContent.toLowerCase()});
function flt(){var q=$('q').value.toLowerCase().trim().split(/\s+/).filter(Boolean),w=$('fw').value,up=$('up').checked,hr=$('hr').checked,n=0;
cards.forEach(function(c,i){var ok=(!w||c.dataset.w===w)&&(!up||c.dataset.k2==='prompt')&&(!hr||c.dataset.has==='1')&&q.every(function(x){return txt[i].indexOf(x)>=0});
c.style.display=ok?'':'none';if(ok)n++});$('cnt').textContent=n+' / '+cards.length+' '+(I[lang]||I.ko).j_shown}
['q','fw','up','hr'].forEach(function(i){$(i).addEventListener('input',flt)});
var L=$('lb'),Im=$('lbi'),C=$('lbcap'),set=[],k=0;
function show(i){k=(i+set.length)%set.length;var a=set[k],M=I[lang]||I.ko;Im.src=a.href;L.classList.remove('zoom');
C.textContent=(k+1)+' / '+set.length+'  ·  '+a.dataset.cap+'   ('+M.lb_help+')  ';
if(a.dataset.turn){var j=D.createElement('a');j.href='#'+a.dataset.turn;j.textContent=M.j_to_turn;j.onclick=function(){L.classList.remove('on');hit(a.dataset.turn)};C.appendChild(j)}
var n=set[(k+1)%set.length];if(n){new Image().src=n.href}}
function hit(id){var c=$(id);if(!c)return;D.querySelectorAll('.turn.hit').forEach(function(x){x.classList.remove('hit')});c.style.display='';c.classList.add('hit');c.scrollIntoView({block:'start'})}
D.querySelectorAll('a.lb').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();
set=[].slice.call(D.querySelectorAll('a.lb[data-g="'+a.dataset.g+'"]')).filter(function(x){return x.offsetParent!==null});if(set.indexOf(a)<0)set=[a];L.classList.add('on');show(set.indexOf(a))})});
$('lbp').onclick=function(e){e.stopPropagation();show(k-1)};$('lbn').onclick=function(e){e.stopPropagation();show(k+1)};
$('lbx').onclick=function(){L.classList.remove('on')};Im.onclick=function(e){e.stopPropagation();L.classList.toggle('zoom')};
L.onclick=function(e){if(e.target===L)L.classList.remove('on')};
D.addEventListener('keydown',function(e){if(!L.classList.contains('on'))return;
if(e.key==='ArrowRight'||e.key===' '){e.preventDefault();show(k+1)}else if(e.key==='ArrowLeft'){e.preventDefault();show(k-1)}
else if(e.key==='Home'){show(0)}else if(e.key==='End'){show(set.length-1)}else if(e.key==='Escape'){L.classList.remove('on')}});
$('lang').addEventListener('change',function(){setLang(this.value)});
var saved=null;try{saved=localStorage.getItem('rl_lang')}catch(e){}setLang(saved||'__LANG__');
D.querySelectorAll('a.tj').forEach(function(a){a.addEventListener('click',function(){hit(a.getAttribute('href').slice(1))})});
if(location.hash&&location.hash.indexOf('#t')===0)hit(location.hash.slice(1));})();</script></body></html>"""

INDEX = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>__TITLE__</title>
<style>body{font:14px/1.6 'Malgun Gothic','Segoe UI',sans-serif;max-width:900px;margin:30px auto;color:#1c2430;padding:0 20px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #dde3ea;padding:6px 8px;text-align:left}a{color:#1f4f8f}</style></head>
<body><h1>__TITLE__</h1><p><a href="../index.html">← index.html</a></p><table><tr><th>Date</th><th>Turns</th><th>Prompts</th><th>Files</th><th>Captures</th><th>Sessions</th></tr>__ROWS__</table></body></html>"""


def main():
    summary = build()
    cfg = bi.load_cfg(strict=True)
    rows = ''.join(f"<tr><td><a href='{esc(s['day'])}.html'>{esc(s['day'])}</a></td><td>{s['turns']}</td><td>{s['prompts']}</td><td>{s['files']}</td>"
                   f"<td>{s['captures']}</td><td>{esc(s['who'])}</td></tr>" for s in reversed(summary))
    bi.write(os.path.join(LOG, 'days', 'index.html'), 
        INDEX.replace('__TITLE__', esc(cfg.get('title') or bi.I18N['ko']['title'])).replace('__ROWS__', rows))
    print(len(summary), 'journal page(s) ->', os.path.join(LOG, 'days'))


if __name__ == '__main__':
    main()

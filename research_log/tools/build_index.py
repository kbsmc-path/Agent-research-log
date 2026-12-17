"""Builds Research_Log/index.html (self-contained, local only) from events, artifacts and screens.

Layout: timeline (free-text search + drop-down filters + frequent keywords) -> figures -> screen captures
-> daily reports -> token usage -> result files (longest list, kept last, grouped by folder, each file
linked to the prompt it first came from). The page has a Korean/English switch."""
import os, re, sys, json, glob, html, time, datetime
from collections import Counter
from store import load_cfg

LOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.dirname(LOG)
esc = lambda s: html.escape(str(s if s is not None else ''))

# event -> (i18n key, css class)
KIND = {'UserPromptSubmit': ('prompt', 'p'), 'Stop': ('answer', 'r'), 'SubagentStop': ('subagent', 's'),
        'PostToolUse': ('file', 'f'), 'SessionStart': ('start', 'x')}
AGENT_MSG = ('Another Claude session sent a message', '<cross-session-message', '<agent-message')
SYSTEM_MSG = ('[SYSTEM NOTIFICATION', '<task-notification', '<system-reminder', '[Cross-session', '<local-command', '<command-name')
STOP = set('''the and for with from this that are was not you your have has but all can will one out use using into over
of to it in is on at as an or be by if do so we me my no up a i its it's than then them they there here what when which who how why
please make show check add get set run file files
그리고 그런데 하지만 이것 저것 그것 있는 없는 하는 되는 에서 으로 에게 까지 부터 이다 한다 해줘 하자 좋겠다 같다 대한 위해 경우 정도
확인 진행 추가 내용 관련 작업 지금 우선 다음 이전 현재 모두 각각 필요 가능 어떤 어떻게 무엇 그냥 다시 여기 거기 이런 저런 그런 때문 통해 대해'''.split())

I18N = {
    'ko': {'title': 'Agent Research Log', 'subtitle': 'Claude Code · Codex 등 LLM 에이전트와 한 작업의 기록', 'nav_flow': '흐름도·리뷰', 'nav_live': '실시간 보기', 'nav_tl': '타임라인', 'nav_img': '그림', 'nav_scr': '화면 캡처', 'nav_rep': '일일 보고서',
           'nav_use': '토큰 사용량', 'nav_art': '결과 파일', 'nav_day': '날짜별 일지', 'h_day': '날짜별 일지', 'd_open': '일지 열기', 'd_day': '날짜', 'd_turns': '차례', 'd_prompts': '지시', 'd_files': '결과 파일', 'd_caps': '화면 캡처', 'd_who': '세션', 'd_link': '결과 보기', 'r_files': '파일', 'r_figs': '그림', 'r_caps': '캡처', 'r_none': '결과 없음', 'only_res': '결과가 있는 지시만', 'd_help': '지시마다 답변, 바뀐 결과 파일, 그림, 화면 캡처를 묶어 보여 줍니다.',
           'note': '내부 열람용입니다. 지시 원문, 화면 캡처, 결과 파일에 민감한 정보가 있을 수 있으므로 이 폴더는 외부로 공유하지 않습니다.',
           'built': '생성', 'n_events': '이벤트', 'n_files': '결과 파일', 'n_versions': '버전', 'n_screens': '화면 캡처',
           'search': '검색어 (지시, 답변, 파일 이름)', 'all_who': '작성자 전체', 'all_type': '종류 전체', 'all_day': '날짜 전체',
           'kw': '자주 나온 단어', 'reset': '초기화', 'hide_files': '파일·명령 숨기기', 'shown': '표시',
           'c_time': '시각', 'c_who': '작성자', 'c_type': '종류', 'c_body': '내용',
           'prompt': '지시', 'answer': '답변', 'subagent': '하위 에이전트', 'file': '파일·명령', 'start': '세션 시작', 'msg': '에이전트 메시지', 'sys': '자동 알림',
           'h_img': '그림', 'h_scr': '화면 캡처', 'h_rep': '일일 보고서', 'h_use': '토큰 사용량', 'h_art': '결과 파일과 버전',
           'none': '아직 없음', 'art_search': '파일 이름 또는 지시 내용으로 찾기', 'art_open': '모두 펼치기', 'art_close': '모두 접기',
           'a_path': '파일', 'a_ver': '버전', 'a_size': '크기', 'a_mod': '마지막 수정', 'a_writer': '직접 쓴 세션',
           'a_origin': '처음 만들어진 때의 지시', 'a_copies': '보관 사본', 'nocopy': '사본 없음',
           'origin_direct': '기록', 'origin_time': '시각 추정', 'files_n': '개',
           'use_note': '토큰 수만 셉니다(비용 추정 아님). 갱신: python Research_Log/tools/usage_summary.py',
           'u_sess': '세션', 'u_agent': '에이전트', 'u_model': '모델', 'u_in': '입력', 'u_out': '출력', 'u_cr': '캐시 읽기',
           'u_cw': '캐시 쓰기', 'u_last': '마지막 기록',
           'lb_help': '← → 이동, Home/End 처음·끝, Esc 닫기, 그림 클릭 = 원래 크기', 'lb_prev': '이전 (←)', 'lb_next': '다음 (→)',
           'lb_close': '닫기 (Esc)', 'to_timeline': '타임라인에서 보기'},
    'en': {'title': 'Agent Research Log', 'subtitle': 'A record of work done with LLM agents (Claude Code, Codex, ...)', 'nav_flow': 'Flow & review', 'nav_live': 'Live view', 'nav_tl': 'Timeline', 'nav_img': 'Figures', 'nav_scr': 'Screen captures', 'nav_rep': 'Daily reports',
           'nav_use': 'Token usage', 'nav_art': 'Result files', 'nav_day': 'Journal by day', 'h_day': 'Journal by day', 'd_open': 'Open journal', 'd_day': 'Date', 'd_turns': 'Turns', 'd_prompts': 'Prompts', 'd_files': 'Result files', 'd_caps': 'Screen captures', 'd_who': 'Sessions', 'd_link': 'results', 'r_files': 'files', 'r_figs': 'figures', 'r_caps': 'captures', 'r_none': 'no results', 'only_res': 'Only prompts with results', 'd_help': 'Each prompt is shown with its answer, the result files that changed, figures and screen captures.',
           'note': 'Internal use only. Prompts, screen captures and result files may hold sensitive data; do not share this folder.',
           'built': 'Built', 'n_events': 'events', 'n_files': 'result files', 'n_versions': 'versions', 'n_screens': 'screen captures',
           'search': 'Search (prompts, answers, file names)', 'all_who': 'All authors', 'all_type': 'All types', 'all_day': 'All dates',
           'kw': 'Frequent words', 'reset': 'Reset', 'hide_files': 'Hide files and commands', 'shown': 'shown',
           'c_time': 'Time', 'c_who': 'Author', 'c_type': 'Type', 'c_body': 'Content',
           'prompt': 'Prompt', 'answer': 'Answer', 'subagent': 'Subagent', 'file': 'File / command', 'start': 'Session start', 'msg': 'Agent message', 'sys': 'Notification',
           'h_img': 'Figures', 'h_scr': 'Screen captures', 'h_rep': 'Daily reports', 'h_use': 'Token usage', 'h_art': 'Result files and versions',
           'none': 'Nothing yet', 'art_search': 'Find by file name or prompt text', 'art_open': 'Expand all', 'art_close': 'Collapse all',
           'a_path': 'File', 'a_ver': 'Versions', 'a_size': 'Size', 'a_mod': 'Last modified', 'a_writer': 'Written by',
           'a_origin': 'Prompt it first came from', 'a_copies': 'Saved copies', 'nocopy': 'no copy',
           'origin_direct': 'recorded', 'origin_time': 'by time', 'files_n': 'files',
           'use_note': 'Token counts only (no cost estimate). Refresh: python Research_Log/tools/usage_summary.py',
           'u_sess': 'Session', 'u_agent': 'Agent', 'u_model': 'Model', 'u_in': 'Input', 'u_out': 'Output', 'u_cr': 'Cache read',
           'u_cw': 'Cache write', 'u_last': 'Last record',
           'lb_help': '← → move, Home/End first/last, Esc close, click image = full size', 'lb_prev': 'Previous (←)', 'lb_next': 'Next (→)',
           'lb_close': 'Close (Esc)', 'to_timeline': 'Show in timeline'},
}
T = lambda k: f"<span data-k='{k}'>{esc(I18N['ko'][k])}</span>"


def clean_message(text):
    """Agent-to-agent messages arrive wrapped in tags; show the sender and the message only."""
    m = re.search(r'<(?:cross-session-message|agent-message)[^>]*?(?:from-name="([^"]*)")?[^>]*>(.*?)</(?:cross-session-message|agent-message)>', text, re.S)
    if not m:
        return text
    sender = m.group(1) or (re.search(r'from="([^"]*)"', text) or [None, ''])[1]
    return (f'[{sender}] ' if sender else '') + m.group(2).strip()


def load(pattern):
    rows = []
    for p in sorted(glob.glob(os.path.join(LOG, pattern), recursive=True)):
        for line in open(p, encoding='utf-8'):
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def write(path, text):
    """Several hooks may rebuild at once and a browser may be reading: write aside, then swap in one move."""
    tmp = f'{path}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    for wait in (0.05, 0.2, 0.5, None):
        try:
            return os.replace(tmp, path)
        except PermissionError:                             # Windows: the target is open in another program
            if wait is None:
                os.remove(tmp)
                print('not updated (file in use):', path)
            else:
                time.sleep(wait)


def keywords(prompts, top=24):
    c = Counter()
    for text in prompts:
        text = re.sub(r'<[^>]{0,400}>|[A-Za-z]:[\\/]\S+|\S+[\\/]\S+', ' ', text or '')   # drop tags and paths
        for w in set(re.findall(r'[A-Za-z가-힣_][\w가-힣.\-]{1,}', text)):
            w = w.lower().strip('.-_')
            if re.search(r'[가-힣]', w):                    # Korean: cut a trailing particle, skip verb-like endings
                w = re.sub(r'(에서|으로|에게|까지|부터|이나|이라|이다|입니다|들을|들이|들|를|을|은|는|이|가|에|의|도|로|와|과|만)$', '', w)
                if re.search(r'(다|줘|자|면|고|요|게|지|서|며|니|야|것|해|한|할|된|될|하는|되는|있는|없는)$', w):
                    continue
            if len(w) >= 2 and w not in STOP and not w.isdigit():
                c[w] += 1
    return [w for w, n in c.most_common(80) if n >= 3][:top]


def main():
    if '--refresh' in sys.argv:                             # called after an answer: version the result files first
        import snapshot_artifacts
        snapshot_artifacts.main()
        time.sleep(3)                                       # window captures started at the same moment land meanwhile
    cfg = load_cfg(strict=True)
    labels = cfg.get('session_labels', {})
    lang = cfg.get('language', 'ko') if cfg.get('language') in I18N else 'ko'
    who = lambda sid: labels.get(sid) or ('codex' if str(sid).startswith('codex-') else (sid or '?')[:8])
    events = sorted((e for e in load('events/**/*.jsonl') if e.get('event') != 'MilestoneReminder'), key=lambda r: r.get('ts', ''))
    arts = load('artifacts.jsonl')

    turn_info = {}
    # ---- journal pages (one per day) and their summary table
    days_table = none_txt = T('none')
    try:
        import build_journal
        summ = build_journal.build()
        turn_info = dict(build_journal.TURN_INFO)
        build_journal_index = getattr(build_journal, 'main', None)
        rows = ''.join(f"<tr><td><a href='days/{esc(x['day'])}.html'><b>{esc(x['day'])}</b> · {T('d_open')}</a> · <a href='flow.html#day={esc(x['day'])}'>{T('nav_flow')}</a></td><td>{x['turns']}</td><td>{x['prompts']}</td>"
                       f"<td>{x['files']}</td><td>{x['captures']}</td><td>{esc(x['who'])}</td></tr>" for x in reversed(summ))
        if rows:
            days_table = (f"<table><tr><th>{T('d_day')}</th><th>{T('d_turns')}</th><th>{T('d_prompts')}</th><th>{T('d_files')}</th>"
                          f"<th>{T('d_caps')}</th><th>{T('d_who')}</th></tr>{rows}</table>")
    except Exception as exc:                                # the journal must never break the main page
        days_table = f"<p class='nocopy'>journal: {esc(exc)}</p>"
        print('journal pages were NOT rebuilt:', repr(exc))
    try:                                                    # flow diagram, review and live view
        import build_flow
        build_flow.build()
    except Exception as exc:
        print('flow pages were NOT rebuilt:', repr(exc))
    # ---- timeline
    tl, prompts, file_writes, turn_no = [], [], {}, {}
    for i, e in enumerate(events):
        key, cls = KIND.get(e.get('event'), (None, 'x'))
        body = e.get('prompt') or e.get('response') or e.get('file_path') or e.get('source') or ''
        if e.get('event') == 'PostToolUse':
            shown = e.get('file_path') or e.get('command') or ''
            if e.get('file_path'):
                try:
                    rel = os.path.relpath(e['file_path'], PROJ).replace(os.sep, '/')
                    if not rel.startswith('..'):
                        shown = rel                        # inside the project: show the short path
                    file_writes.setdefault(rel.lower(), []).append((e.get('ts', ''), e.get('session_id')))
                except ValueError:
                    pass
            if e.get('message'):
                shown = f"→ {e.get('to')}\n{e['message']}"
            if e.get('description') and not e.get('file_path'):
                shown = e['description'] + '\n' + shown
            body = f"{'✗ ' if e.get('failed') else ''}{e.get('tool_name')}: {shown}" + (f"\n{e['error']}" if e.get('error') else '')
        if e.get('event') == 'UserPromptSubmit':
            head = str(body).lstrip()[:200]
            if any(m in head for m in AGENT_MSG):
                key, cls = 'msg', 's'                      # sent by another agent, not typed by the user
                body = clean_message(str(body))
            elif head.startswith(SYSTEM_MSG):
                key, cls = 'sys', 'x'
            else:
                prompts.append((e.get('ts', ''), e.get('session_id'), str(body), i))
        body = str(body)
        short = esc(body[:300]) + ('…' if len(body) > 300 else '')
        full = f"<details><summary>{short}</summary><pre>{esc(body)}</pre></details>" if len(body) > 300 else short
        name = T(key) if key else esc(e.get('event'))
        if e.get('event') == 'UserPromptSubmit':           # same numbering as build_journal: every prompt event of the day, in time order
            d0 = e.get('ts', '')[:10]
            n0 = turn_no.get(d0, 0)
            turn_no[d0] = n0 + 1
            info = turn_info.get((d0, n0))
            if info and (info['files'] or info['figs'] or info['caps']):
                parts = [f"{T('r_files')} {info['files']}"] if info['files'] else []
                parts += [f"{T('r_figs')} {info['figs']}"] if info['figs'] else []
                parts += [f"{T('r_caps')} {info['caps']}"] if info['caps'] else []
                full += f" <a class='tolink has' href='days/{esc(d0)}.html#t{n0}'>▶ {' · '.join(parts)}</a>"
            else:                                          # nothing was produced: dim, but still leads to the turn
                full += f" <a class='tolink none' href='days/{esc(d0)}.html#t{n0}'>{T('r_none')}</a>"
        w = who(e.get('session_id'))
        tl.append(f"<tr id='e{i}' class='{cls}' data-w='{esc(w)}' data-t='{key or 'x'}' data-d='{esc(e.get('ts', '')[:10])}'>"
                  f"<td>{esc(e.get('ts', '')[:19].replace('T', ' '))}</td><td>{esc(w)}</td><td>{name}</td><td>{full}</td></tr>")
    whos = sorted({who(e.get('session_id')) for e in events})
    days = sorted({e.get('ts', '')[:10] for e in events if e.get('ts')}, reverse=True)
    kws = keywords([p[2] for p in prompts])

    def origin(path, modified):
        """Prompt a file first came from: the writing session's last prompt before the write if a file tool
        wrote it, otherwise the latest prompt of any session before the file's first recorded modification."""
        writes = [w for w in file_writes.get(path.lower(), []) if w[0] <= (modified or '') or True]
        if writes:
            ts, sid = min(writes)
            cands = [p for p in prompts if p[1] == sid and p[0] <= ts]
            if cands:
                return cands[-1], 'origin_direct'
        cands = [p for p in prompts if p[0] <= (modified or '')]
        return (cands[-1], 'origin_time') if cands else (None, None)

    # ---- result files, grouped by top folder
    by = {}
    for a in arts:
        by.setdefault(a['path'], []).append(a)
    groups, imgs = {}, []
    for path, vs in sorted(by.items(), key=lambda kv: kv[1][-1]['ts'], reverse=True):
        links = ' '.join(f"<a href='{esc(v['copy'])}'>{esc(v['ts'][5:16].replace('T', ' '))}</a>" if v.get('copy')
                         else f"<span class='nocopy'>{esc(v['ts'][5:16].replace('T', ' '))} ({T('nocopy')})</span>" for v in vs)
        wr = file_writes.get(path.lower())
        wtxt = f"{who(max(wr)[1])} {max(wr)[0][11:16]}" if wr else ''
        p, how = origin(path, vs[0].get('modified'))
        otxt = ''
        if p:
            otxt = (f"<a class='jump' href='#e{p[3]}' title='{esc(I18N['ko']['to_timeline'])}'>{esc(p[0][5:16].replace('T', ' '))} "
                    f"{esc(who(p[1]))}</a> <span class='how'>({T(how)})</span><br><span class='otx'>{esc(p[2][:110])}{'…' if len(p[2]) > 110 else ''}</span>")
        top = path.split('/')[0] if '/' in path else '.'
        if top == 'outputs' and path.count('/') >= 2:
            top = '/'.join(path.split('/')[:2])
        groups.setdefault(top, []).append(
            f"<tr><td>{esc(path)}</td><td>{len(vs)}</td><td>{vs[-1]['size']:,}</td>"
            f"<td>{esc(vs[-1]['modified'][:16].replace('T', ' '))}</td><td>{esc(wtxt)}</td><td>{otxt}</td><td>{links}</td></tr>")
        if path.lower().endswith(('.png', '.jpg', '.jpeg', '.svg')) and vs[-1].get('copy'):
            imgs.append(f"<figure><a class='lb' data-g='img' data-cap='{esc(path)}' href='{esc(vs[-1]['copy'])}'>"
                        f"<img loading='lazy' src='{esc(vs[-1]['copy'])}'></a><figcaption>{esc(path)}</figcaption></figure>")
    head = (f"<tr><th>{T('a_path')}</th><th>{T('a_ver')}</th><th>{T('a_size')}</th><th>{T('a_mod')}</th>"
            f"<th>{T('a_writer')}</th><th>{T('a_origin')}</th><th>{T('a_copies')}</th></tr>")
    art_html = ''.join(f"<details class='grp'><summary>{esc(g)} <span class='cnt'>{len(rows)} {T('files_n')}</span></summary>"
                       f"<table class='art'>{head}{''.join(rows)}</table></details>" for g, rows in groups.items())

    # ---- screens, reports, usage
    screens = sorted(glob.glob(os.path.join(LOG, 'screens', '*', '*.png')), reverse=True)
    rel = lambda p: esc(os.path.relpath(p, LOG).replace(os.sep, '/'))
    sc = [f"<figure><a class='lb' data-g='scr' data-cap='{esc(os.path.basename(os.path.dirname(p)))} {esc(os.path.basename(p)[:-4])}' href='{rel(p)}'>"
          f"<img loading='lazy' src='{rel(p)}'></a><figcaption>{esc(os.path.basename(os.path.dirname(p)))} {esc(os.path.basename(p)[:-4])}</figcaption></figure>"
          for p in screens[:300]]
    reports = sorted(glob.glob(os.path.join(LOG, 'daily_reports', '*.md')), reverse=True)
    rp = ''.join(f"<li><a href='daily_reports/{esc(os.path.basename(p))}'>{esc(os.path.basename(p))}</a></li>" for p in reports)
    usage = ''
    up = os.path.join(LOG, 'usage.json')
    if os.path.exists(up):
        u = json.load(open(up, encoding='utf-8'))
        rows = ''.join(
            f"<tr><td>{esc(who(sid))}</td><td>{esc(x.get('agent'))}</td><td>{esc(', '.join(m for m in x.get('models', []) if m))}</td>"
            f"<td>{x.get('input_tokens', 0):,}</td><td>{x.get('output_tokens', 0):,}</td><td>{x.get('cache_read_input_tokens', 0):,}</td>"
            f"<td>{x.get('cache_creation_input_tokens', 0):,}</td><td>{esc(str(x.get('last', ''))[:16].replace('T', ' '))}</td></tr>"
            for sid, x in sorted(u.get('sessions', {}).items(), key=lambda kv: str(kv[1].get('last')), reverse=True))
        usage = (f"<p>{esc(u.get('generated', '')[:16].replace('T', ' '))} · {T('use_note')}</p><table><tr><th>{T('u_sess')}</th><th>{T('u_agent')}</th>"
                 f"<th>{T('u_model')}</th><th>{T('u_in')}</th><th>{T('u_out')}</th><th>{T('u_cr')}</th><th>{T('u_cw')}</th><th>{T('u_last')}</th></tr>{rows}</table>")

    opt = lambda vals: ''.join(f"<option value='{esc(v)}'>{esc(v)}</option>" for v in vals)
    types = ''.join(f"<option value='{k}' data-k='{k}'>{esc(I18N['ko'][k])}</option>" for k in ('prompt', 'answer', 'msg', 'subagent', 'file', 'sys', 'start'))
    kwopt = ''.join(f"<option value='{esc(w)}'>{esc(w)}</option>" for w in kws)
    none = T('none')
    page = (PAGE.replace('__TITLE__', esc(cfg.get('title') or I18N['ko']['title'])).replace('__I18N__', json.dumps(I18N, ensure_ascii=False)).replace('__LANG__', lang)
            .replace('__STAMP__', f"{T('built')}: {datetime.datetime.now():%Y-%m-%d %H:%M} · {T('n_events')} {len(events):,} · {T('n_files')} {len(by):,} "
                                  f"({T('n_versions')} {len(arts):,}) · {T('n_screens')} {len(screens):,}")
            .replace('__WHO__', opt(whos)).replace('__TYPES__', types).replace('__DAYS__', opt(days)).replace('__KW__', kwopt)
            .replace('__DAYS_TABLE__', days_table).replace('__TL__', ''.join(tl)).replace('__IMGS__', ''.join(imgs) or none).replace('__SCR__', ''.join(sc) or none)
            .replace('__REP__', rp or f'<li>{none}</li>').replace('__USE__', usage or none).replace('__ART__', art_html or none))
    for k in I18N['ko']:
        page = page.replace('{{' + k + '}}', T(k))
    write(os.path.join(LOG, 'index.html'), page)
    print(os.path.join(LOG, 'index.html'), len(events), 'events', len(by), 'files', len(screens), 'screens')


PAGE = r"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>__TITLE__</title>
<style>body{font:14px/1.5 'Malgun Gothic','Segoe UI',sans-serif;margin:0;display:flex;color:#1c2430}
nav{width:170px;background:#1f2a3a;min-height:100vh;padding:16px;position:sticky;top:0;height:100vh;box-sizing:border-box}
nav a.big{font-weight:bold;color:#ffd27a}nav a{display:block;color:#dfe7f2;text-decoration:none;padding:6px 0}nav h1{color:#fff;font-size:16px;margin:0 0 12px}
nav select{margin-top:14px;width:100%;padding:4px}nav .sub{color:#9fb0c6;font-size:11px;line-height:1.4;margin:-6px 0 12px}
main{flex:1;padding:20px 28px;max-width:1600px;min-width:0}h2{border-bottom:2px solid #1f2a3a;padding-bottom:4px;margin-top:36px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #dde3ea;padding:5px 8px;text-align:left;vertical-align:top}
tr.p td{background:#fff6dc}tr.r td{background:#eef6ff}tr.s td{background:#f1eefc}tr.f td{color:#555}tr.hit td{outline:2px solid #e08a00}
pre{white-space:pre-wrap;word-break:break-word;background:#f6f8fa;padding:8px}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}figure{margin:0}
.gal img{width:100%;border:1px solid #ccd}figcaption{font-size:12px;color:#555;word-break:break-all}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0;position:sticky;top:0;background:#fff;padding:8px 0;z-index:2;border-bottom:1px solid #dde3ea}
.bar input[type=search]{padding:6px 10px;width:300px}.bar select,.bar button{padding:6px 8px}.bar label{white-space:nowrap}
.nocopy{color:#a55}.note{color:#8a4b00;background:#fff3e0;padding:8px 12px}.cnt{color:#667;font-weight:normal;font-size:12px;margin-left:6px}
details.grp{margin:6px 0;border:1px solid #dde3ea;border-radius:4px}details.grp>summary{padding:7px 10px;cursor:pointer;font-weight:bold;background:#f4f6f9}
#t td:nth-child(-n+3){white-space:nowrap}table.art td{font-size:13px}table.art td:first-child{word-break:break-all;min-width:200px}table.art td:nth-child(n+2):nth-child(-n+5){white-space:nowrap}table.art td:nth-child(6){min-width:260px}.otx{color:#445;font-size:12px}a.tolink{font-size:12px;white-space:nowrap;text-decoration:none;border-radius:10px;padding:0 8px;margin-left:4px}a.tolink.has{background:#1f6fd0;color:#fff;font-weight:bold}a.tolink.none{color:#9aa3ad;border:1px dashed #c7cfda}.how{color:#889;font-size:11px}
#lb{position:fixed;inset:0;background:rgba(10,14,20,.94);display:none;z-index:9;flex-direction:column;align-items:center;justify-content:center}
#lb.on{display:flex}#lb img{max-width:94vw;max-height:84vh;width:auto;border:0;cursor:zoom-in}#lb.zoom{overflow:auto;justify-content:flex-start}
#lb.zoom img{max-width:none;max-height:none;cursor:zoom-out}#lbcap{color:#e6edf5;padding:8px 14px;font-size:13px;text-align:center;word-break:break-all}
#lb button{position:fixed;top:50%;transform:translateY(-50%);background:rgba(255,255,255,.14);color:#fff;border:0;font-size:34px;width:54px;height:84px;cursor:pointer;border-radius:6px}
#lb button:hover{background:rgba(255,255,255,.3)}#lbp{left:10px}#lbn{right:10px}#lb #lbx{top:34px;right:10px;left:auto;height:44px;width:44px;font-size:24px}</style></head>
<body><nav><h1>__TITLE__</h1><div class="sub">{{subtitle}}</div><a class="big" href="flow.html">{{nav_flow}}</a><a class="big" href="flow.html#live=1">{{nav_live}}</a><a href="#day">{{nav_day}}</a><a href="#tl">{{nav_tl}}</a><a href="#img">{{nav_img}}</a><a href="#scr">{{nav_scr}}</a>
<a href="#rep">{{nav_rep}}</a><a href="#use">{{nav_use}}</a><a href="#art">{{nav_art}}</a>
<select id="lang" title="Language"><option value="ko">한국어</option><option value="en">English</option></select></nav>
<main><p class="note">{{note}}</p><p>__STAMP__</p>
<h2 id="day">{{h_day}}</h2><p>{{d_help}} <a href="flow.html"><b>{{nav_flow}} →</b></a></p>__DAYS_TABLE__
<h2 id="tl">{{nav_tl}}</h2>
<div class="bar"><input type="search" id="q" data-ph="search" list="kwl"><datalist id="kwl">__KW__</datalist>
<select id="fk"><option value="" data-k="kw"></option>__KW__</select>
<select id="fw"><option value="" data-k="all_who"></option>__WHO__</select>
<select id="ft"><option value="" data-k="all_type"></option>__TYPES__</select>
<select id="fd"><option value="" data-k="all_day"></option>__DAYS__</select>
<label><input type="checkbox" id="nf"> {{hide_files}}</label><label><input type="checkbox" id="orr"> {{only_res}}</label><button id="rs" data-k="reset"></button><span id="cnt" class="cnt"></span></div>
<table id="t"><thead><tr><th style="width:140px">{{c_time}}</th><th style="width:90px">{{c_who}}</th><th style="width:100px">{{c_type}}</th><th>{{c_body}}</th></tr></thead><tbody>__TL__</tbody></table>
<h2 id="img">{{h_img}}</h2><div class="gal">__IMGS__</div>
<h2 id="scr">{{h_scr}}</h2><div class="gal">__SCR__</div>
<h2 id="rep">{{h_rep}}</h2><ul>__REP__</ul>
<h2 id="use">{{h_use}}</h2>__USE__
<h2 id="art">{{h_art}}</h2>
<div class="bar" style="position:static"><input type="search" id="aq" data-ph="art_search"><button id="ao" data-k="art_open"></button><button id="ac" data-k="art_close"></button></div>
__ART__</main>
<div id="lb"><button id="lbp">&#8249;</button><img id="lbi" alt=""><div id="lbcap"></div><button id="lbn">&#8250;</button><button id="lbx">&times;</button></div>
<script>(function(){var I=__I18N__,D=document,$=function(i){return D.getElementById(i)},lang;
function setLang(l){lang=I[l]?l:'ko';D.documentElement.lang=lang;var M=I[lang];
D.querySelectorAll('[data-k]').forEach(function(e){if(M[e.dataset.k]!=null)e.textContent=M[e.dataset.k]});
D.querySelectorAll('[data-ph]').forEach(function(e){e.placeholder=M[e.dataset.ph]});
$('lbp').title=M.lb_prev;$('lbn').title=M.lb_next;$('lbx').title=M.lb_close;$('lang').value=lang;
try{localStorage.setItem('rl_lang',lang)}catch(e){}flt()}
// timeline filters
var rows=[].slice.call(D.querySelectorAll('#t tbody tr')),txt=rows.map(function(r){return r.textContent.toLowerCase()});
function flt(){var q=$('q').value.toLowerCase().trim().split(/\s+/).filter(Boolean),w=$('fw').value,t=$('ft').value,d=$('fd').value,nf=$('nf').checked,orr=$('orr').checked,n=0;
rows.forEach(function(r,i){var ok=(!w||r.dataset.w===w)&&(!t||r.dataset.t===t)&&(!d||r.dataset.d===d)&&!(nf&&r.dataset.t==='file')&&!(orr&&!r.querySelector('a.tolink.has'))&&q.every(function(x){return txt[i].indexOf(x)>=0});
r.style.display=ok?'':'none';if(ok)n++});$('cnt').textContent=n+' / '+rows.length+' '+(I[lang]||I.ko).shown}
['q','fw','ft','fd','nf','orr'].forEach(function(i){$(i).addEventListener('input',flt)});
$('fk').addEventListener('change',function(){if(this.value){$('q').value=this.value;this.value='';flt()}});
$('rs').onclick=function(){$('q').value='';$('fw').value=$('ft').value=$('fd').value='';$('nf').checked=false;$('orr').checked=false;flt()};
// result files: search + expand/collapse; jump to the originating prompt
var groups=[].slice.call(D.querySelectorAll('details.grp'));
$('aq').addEventListener('input',function(){var q=this.value.toLowerCase().trim();groups.forEach(function(g){var any=false;
g.querySelectorAll('tr').forEach(function(r,i){if(!i)return;var ok=!q||r.textContent.toLowerCase().indexOf(q)>=0;r.style.display=ok?'':'none';any=any||ok});
g.style.display=any?'':'none';if(q)g.open=any})});
$('ao').onclick=function(){groups.forEach(function(g){g.open=true})};$('ac').onclick=function(){groups.forEach(function(g){g.open=false})};
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.jump');if(!a)return;e.preventDefault();$('rs').onclick();
var r=$(a.getAttribute('href').slice(1));if(!r)return;D.querySelectorAll('tr.hit').forEach(function(x){x.classList.remove('hit')});
r.classList.add('hit');r.scrollIntoView({block:'center'})});
// image viewer
var L=$('lb'),Im=$('lbi'),C=$('lbcap'),set=[],k=0;
function show(i){k=(i+set.length)%set.length;var a=set[k];Im.src=a.href;L.classList.remove('zoom');
C.textContent=(k+1)+' / '+set.length+'  ·  '+a.dataset.cap+'   ('+(I[lang]||I.ko).lb_help+')';var n=set[(k+1)%set.length];if(n){new Image().src=n.href}}
D.querySelectorAll('a.lb').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();
set=[].slice.call(D.querySelectorAll('a.lb[data-g="'+a.dataset.g+'"]'));L.classList.add('on');show(set.indexOf(a))})});
$('lbp').onclick=function(e){e.stopPropagation();show(k-1)};$('lbn').onclick=function(e){e.stopPropagation();show(k+1)};
$('lbx').onclick=function(){L.classList.remove('on')};Im.onclick=function(e){e.stopPropagation();L.classList.toggle('zoom')};
L.onclick=function(e){if(e.target===L)L.classList.remove('on')};
D.addEventListener('keydown',function(e){if(!L.classList.contains('on'))return;
if(e.key==='ArrowRight'||e.key===' '){e.preventDefault();show(k+1)}else if(e.key==='ArrowLeft'){e.preventDefault();show(k-1)}
else if(e.key==='Home'){show(0)}else if(e.key==='End'){show(set.length-1)}else if(e.key==='Escape'){L.classList.remove('on')}});
$('lang').addEventListener('change',function(){setLang(this.value)});
var saved=null;try{saved=localStorage.getItem('rl_lang')}catch(e){}setLang(saved||'__LANG__');})();</script></body></html>"""


if __name__ == '__main__':
    main()

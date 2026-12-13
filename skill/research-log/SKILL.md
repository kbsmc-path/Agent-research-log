---
name: research-log
description: 이 프로젝트의 작업 기록(Research_Log)을 갱신한다. 결과 파일 버전 보존, 화면 캡처, 타임라인 HTML 재생성, 일일 보고서 작성. 사용자가 "기록 정리", "연구노트", "오늘 작업 정리", "research log", "화면 캡처해"라고 하거나 큰 작업 단계가 끝났을 때 사용한다.
---

# Research Log 갱신

프로젝트 루트의 `Research_Log/`는 hook이 자동으로 쌓는 원본 기록이다. 이 skill은 그것을 정리해 보여 준다.

## 순서
1. 결과 파일 버전 보존: `python Research_Log/tools/snapshot_artifacts.py`
   이어서 Codex를 함께 쓴 프로젝트면 `python Research_Log/tools/import_codex.py`(Codex 대화 가져오기),
   그리고 `python Research_Log/tools/usage_summary.py`(세션별 토큰 사용량)를 실행한다.
2. 인자에 `capture`가 있거나 사용자가 화면 캡처를 원하면:
   `powershell -NoProfile -ExecutionPolicy Bypass -File Research_Log/tools/capture_screen.ps1`
3. 오늘 날짜의 `Research_Log/events/<YYYY-MM-DD>/*.jsonl`과 `Research_Log/artifacts.jsonl`의 오늘 항목을 읽는다.
   다른 에이전트와 파일로 주고받는 폴더(예: `team_comms/`)가 있으면 그 보고 파일도 읽는다.
4. `Research_Log/daily_reports/<YYYY-MM-DD>.md`를 쓴다(이미 있으면 갱신). 구성:
   - 오늘의 지시 (사용자 지시를 시각 순으로, 원문 요지)
   - 누가 무엇을 했나 (세션·에이전트별)
   - 만든·바뀐 결과 파일 (경로, 버전 수)
   - 결정된 것과 그 근거, 누가 결정했나. 승인 근거가 없으면 "미결"로 둔다
   - 검증한 것 / 검증하지 못한 것
   - 다음 할 일
5. 타임라인 HTML 재생성: `python Research_Log/tools/build_index.py`
6. 사용자에게 `Research_Log/index.html`과 그날의 일지 `Research_Log/days/<YYYY-MM-DD>.html`의 전체 경로, 보고서 경로를 알려 준다.
   일일 보고서는 일지 페이지 맨 위에 함께 표시된다.

## 규칙
- 일일 보고서에는 개인 식별 정보(환자 번호, 검사 번호, 원문 기록 등)를 쓰지 않는다. 집계 수치만 쓴다.
- `events/`, `artifacts/`, `screens/`의 원본은 수정·삭제하지 않는다.
- 세션 ID가 누구인지 알게 되면 `Research_Log/config.json`의 `session_labels`에 `"<session_id>": "이름"`으로 적는다.
- Research_Log 폴더는 외부로 보내지 않는다. 화면 캡처와 지시 원문에 민감한 정보가 있을 수 있다.
- Claude Code가 아닌 에이전트(예: Codex)는 이 hook에 잡히지 않는다. 그 작업은 보고 파일과 결과 파일 버전으로 추적한다.

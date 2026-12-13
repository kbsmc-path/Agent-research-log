# Agent Research Log

*LLM 에이전트 작업을 자동으로 기록하는 연구 로그 (Auto Research Log for LLMs)*

[English](README.md) · 한국어

AI 에이전트(Claude Code, OpenAI Codex 등)와 함께 일할 때, **내가 내린 지시, 에이전트의 답변, 만들어진 결과 파일, 작업 화면**을
프로젝트 폴더 안에 자동으로 남기는 작은 도구 모음입니다. Herdr처럼 여러 에이전트를 한 터미널 창에 띄워 쓰는 환경을 기준으로 만들었습니다.

- 외부 서비스로 아무것도 보내지 않습니다. 모든 기록은 프로젝트의 `Research_Log/` 폴더에만 저장됩니다.
- 추가로 설치할 패키지가 없습니다. Python 표준 라이브러리와 Windows PowerShell만 씁니다.
- 나중에 결과 그림 하나를 열었을 때 "어떤 지시에서 나왔고, 그때 화면이 어땠고, 이전 버전은 무엇이었는지"를 되짚을 수 있게 하는 것이 목적입니다.

## 화면

아래 그림은 가짜 예제 프로젝트(꽃 측정 자료 연습)로 만든 것이고, 실제 작업 내용이 아닙니다.

**날짜별 일지** – 하루가 한 페이지입니다. 지시마다 답변, 그 차례에 바뀐 결과 파일, 그림, 지시·답변 때의 터미널 캡처를 묶어 보여 줍니다. 일일 보고서(Markdown)가 있으면 맨 위에 함께 나옵니다.

![날짜별 일지](docs/journal_ko.png)

**타임라인** – 여러 세션의 지시, 답변, 에이전트 메시지, 파일 쓰기를 한 화면에서 보고, 자유 검색과 목록 필터로 찾습니다. 왼쪽에서 한국어/English를 고릅니다.

![타임라인 (한국어)](docs/ko.png)

**걸러 보기** – 종류를 "지시"로, 검색어를 "scatter"로 둔 예입니다.

![걸러 본 타임라인](docs/filter.png)

**결과 파일** – 모든 버전이 남고, 파일마다 처음 만들어진 때의 지시로 이동하는 링크가 있습니다.

![결과 파일](docs/files.png)

**이미지 넘겨 보기** – 그림이나 화면 캡처를 누른 뒤 화살표 키로 넘깁니다.

![이미지 넘겨 보기](docs/viewer.png)

## 무엇을 남기나

| 시점 | 남는 것 | 위치 |
|---|---|---|
| 지시를 입력할 때 | 지시 원문, 터미널 창 캡처 | `events/`, `screens/` |
| 에이전트가 파일을 쓰거나 고칠 때 | 파일 경로 | `events/` |
| 답변이 끝날 때 | 답변 내용, 터미널 창 캡처, 바뀐 결과 파일의 버전 사본 | `events/`, `screens/`, `artifacts/` |
| 하위 에이전트가 끝날 때 | 그 결과 | `events/` |
| 지시·답변 때마다 | 열람 화면과 날짜별 일지 갱신 | `index.html`, `days/<날짜>.html` |
| `/research-log` 실행 | 일일 보고서 | `daily_reports/` |

결과 파일은 내용이 바뀔 때마다 `<시각>_<해시>` 이름의 사본으로 보존됩니다. 같은 이름으로 덮어쓴 그림이나 표의 이전 버전을 다시 열 수 있습니다.

## 환경별로 되는 것

| 기능 | Claude Code | OpenAI Codex 등 hook을 걸지 않은 에이전트 |
|---|---|---|
| 지시·답변 기록 | 자동 (hook) | `import_codex.py`를 실행하면 Codex 세션 기록에서 가져옴 |
| 파일 쓰기 기록 | 됨 (hook) | 안 됨. 대신 결과 파일 버전으로 추적 |
| 결과 파일 버전 보존 | 됨 (답변이 끝날 때) | 됨 (`watch.py`를 띄워 두면 주기적으로) |
| 터미널 창 캡처 | 됨 (지시·답변 때) | 됨 (`watch.py`가 파일 변화를 감지할 때) |
| 열람 화면 `index.html` | 됨 | 됨 |
| 토큰 사용량 | 됨 (`usage_summary.py`) | 됨 (가져온 세션의 누계) |
| `/research-log` skill | 됨 | 안 됨. 스크립트를 직접 실행 |

Claude Code와 Codex를 Herdr의 한 창에 함께 띄워 쓰면, Claude 쪽 지시·답변 때 찍히는 창 캡처에 Codex 칸도 같이 담깁니다.

## 필요한 것

- Windows 10/11
- Python 3.9 이상 (`python` 명령으로 실행돼야 함)
- 화면 캡처 대상은 기본이 Windows Terminal 창입니다(Herdr를 띄운 창). 다른 터미널이면 `config.json`의 `capture_window_process`를 그 프로세스 이름으로 바꿉니다.

## 설치

```powershell
git clone https://github.com/kbsmc-path/Agent-research-log.git
python Agent-research-log\install.py "C:\path\to\project"
```

설치 스크립트가 하는 일:

- `Research_Log/tools/`에 스크립트를 복사하고 `Research_Log/config.json`을 만듭니다(이미 있으면 그대로 둠).
- `.claude/skills/research-log/SKILL.md`를 복사합니다.
- `.claude/settings.json`에 hook 5개를 추가합니다. 기존 설정은 유지하고 `settings.json.bak` 백업을 남깁니다. 다시 실행해도 hook이 중복되지 않습니다.
- `Research_Log/.gitignore`를 만들어 원본 기록이 git에 올라가지 않게 합니다.

도구를 새 버전으로 바꿀 때도 같은 명령을 다시 실행하면 됩니다. 기록과 설정은 지워지지 않습니다.

## 사용법: Claude Code

1. 설치한 프로젝트 폴더에서 Claude Code를 엽니다.
2. **처음 한 번만** `/hooks`를 입력해 화면을 열었다가 Esc로 닫습니다(또는 Claude Code를 다시 시작). 목록에
   `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `SubagentStop`, `Stop` 다섯 개가 보이면 켜진 것입니다. 아무것도 고를 필요가 없습니다.
3. 평소처럼 일합니다. 기록은 자동으로 쌓입니다.
4. 기록을 보려면 `Research_Log\index.html`을 브라우저로 엽니다. 지시와 답변 때마다 다시 만들어지므로 새로 고침(F5)하면 최신 내용이 보입니다.
5. 하루 작업을 정리하려면 Claude에게 `/research-log`라고 입력합니다(화면 캡처도 함께: `/research-log capture`).
   "오늘 작업 정리해 줘"라고 말해도 됩니다. 일일 보고서가 `Research_Log\daily_reports\<날짜>.md`에 생깁니다.

여러 Claude 세션(예: 팀장, 연구원 1, 연구원 2)을 같은 프로젝트에서 쓰면 세션마다 따로 기록되고 열람 화면에서 한 타임라인으로 합쳐집니다.
같은 프로젝트의 다른 세션 창에서도 `/hooks`를 한 번씩 열어야 그 세션이 기록됩니다.
세션 ID 대신 이름으로 보이게 하려면 `config.json`의 `session_labels`에 적습니다. 세션 ID는 `events/<날짜>/` 안의 파일 이름입니다.

## 사용법: Codex 등 hook을 걸지 않은 에이전트

지시와 답변은 실시간으로 잡히지 않습니다. **결과 파일과 화면**은 감시 스크립트로 남기고, **대화는 나중에 Codex의 세션 기록에서 가져옵니다.**

1. 빈 터미널 탭 하나에서 감시 스크립트를 띄워 둡니다.

   ```powershell
   cd C:\path\to\project
   python Research_Log\tools\watch.py
   ```

   60초마다 결과 파일을 확인합니다. 바뀐 파일이 있으면 버전 사본을 남기고, 터미널 창을 캡처하고, 열람 화면을 갱신합니다. `Ctrl+C`로 멈춥니다.
   간격을 바꾸려면 `--interval 30`, 캡처를 끄려면 `--no-capture`를 붙입니다.
2. 에이전트와 주고받은 내용을 남기고 싶으면, 에이전트에게 보고를 파일로 쓰게 합니다(예: `team_comms/from_codex.md`).
   그 폴더를 `config.json`의 `watch`에 넣어 두면 보고 파일도 버전별로 보존됩니다.
3. Codex와 주고받은 지시·답변을 타임라인에 넣으려면 가져오기를 실행합니다.

   ```powershell
   python Research_Log\tools\import_codex.py              # 오늘 세션
   python Research_Log\tools\import_codex.py 2026-12-01   # 그 날짜 이후 세션
   ```

   이 PC의 `~/.codex/sessions/` 기록 중 **이 프로젝트 폴더에서 실행한 세션만** 읽어, 사용자 지시와 각 차례의 최종 답변, 토큰 누계를 가져옵니다.
   다시 실행해도 중복되지 않습니다. 도구 호출과 중간 출력은 가져오지 않습니다.
4. 기록 보기와 수동 실행은 아래 표와 같습니다.

## 직접 실행하는 명령

프로젝트 폴더에서 실행합니다.

| 하고 싶은 것 | 명령 |
|---|---|
| 기록 보기 | `Research_Log\index.html`을 브라우저로 열기 |
| 지금 화면 캡처 | `powershell -ExecutionPolicy Bypass -File Research_Log\tools\capture_screen.ps1` |
| 전체 화면 캡처 | 위 명령 끝에 `-FullScreen` |
| 결과 파일 버전 보존 | `python Research_Log\tools\snapshot_artifacts.py` |
| 열람 화면 갱신 | `python Research_Log\tools\build_index.py` |
| 파일 변화 감시 | `python Research_Log\tools\watch.py` |
| Codex 대화 가져오기 | `python Research_Log\tools\import_codex.py` |
| 세션별 토큰 사용량 집계 | `python Research_Log\tools\usage_summary.py` |
| hook을 켜기 전의 Claude 대화 복원 | `python Research_Log\tools\backfill_transcripts.py 2026-12-13` |

## 날짜별 일지 (`days/<날짜>.html`)

"무엇을 지시했고, 무슨 답이 왔고, 무엇이 만들어졌는가"를 하루 단위로 보여 줍니다. 열람 화면 맨 위의 "날짜별 일지"에서 날짜를 누르면 열립니다.

- **차례**는 지시 하나와, 같은 세션에서 다음 지시가 나오기 전까지 이어진 모든 것입니다.
- 차례마다 지시, 답변, 하위 에이전트 결과, **그 차례에 바뀐 결과 파일**(그 버전의 보관 사본으로 연결), 그중 **그림**, 지시·답변 때 찍힌 **터미널 캡처**가 나옵니다.
- "기록"은 에이전트가 그 차례에 파일 도구로 직접 쓴 파일입니다. "시각 기준"은 그 차례가 일하는 동안(지시부터 마지막 이벤트 30초 뒤까지) 바뀐 파일입니다. 다른 세션이 파일 도구로 쓴 파일은 섞지 않습니다.
- 걸러 보기: 자유 검색, 작성자, "내가 입력한 지시만"(에이전트 메시지와 자동 알림 숨김), "결과가 있는 차례만".
- 그림이나 캡처를 누르면 크게 열리고 화살표 키로 그날의 그림을 차례로 넘깁니다. "이 차례로 이동"을 누르면 그 그림이 나온 차례로 돌아갑니다.
- 페이지 맨 아래에 그날의 모든 그림과 캡처가 시간 순으로 모여 있습니다.
- `daily_reports/<날짜>.md`(`/research-log`가 작성)가 있으면 맨 위에 함께 보여 줍니다.
- 열람 화면의 타임라인에서 각 지시 옆의 `[결과 보기]`를 누르면 일지의 그 차례로 이동합니다.
- 직접 다시 만들기: `python Research_Log\tools\build_journal.py` (`build_index.py`가 실행될 때마다 함께 실행됩니다).

## 일일 보고서

지시, 답변, 파일, 화면은 자동으로 기록됩니다. 그러나 **무엇이 결정됐고 무엇이 아직 안 끝났는지는 자동으로 남지 않습니다.** 하루의 기록을 읽고 정리해야 하는 내용이고, 그것이 일일 보고서입니다.

- **누가 쓰는가:** Claude Code에서 `/research-log`라고 입력하면 에이전트가 씁니다(다른 날은 `/research-log 2026-01-15`). 그날의 기록을 읽고 `Research_Log/daily_reports/<날짜>.md`를 정해진 제목으로 씁니다: 한 줄 요약, 오늘의 지시, 누가 무엇을 했나, 주요 결과, 결정된 것(`- [x]`), **미완성 작업**(`- [ ]`, 담당과 무엇을 기다리는지), 사용자 답을 기다리는 것, 검증한 것과 못 한 것, 다음 할 일. 전날 보고서의 미완성 항목은 끝날 때까지 다음 날로 넘어갑니다.
- **어떻게 보이는가:** 그날 일지 맨 위에 HTML로 나오고, `daily_reports/<날짜>.html`로도 따로 만들어집니다(인쇄 가능). 제목마다 카드로 나뉘고, 미완성 작업·답을 기다리는 것·결정·다음 할 일은 색이 다릅니다. 할 일 표시는 ☐ / ✔로 보입니다.
- **hook으로 만드는가:** 아닙니다. hook은 정해진 명령을 실행할 뿐이라 무엇이 끝났는지 판단하지 못합니다. hook은 재료를 기록하고, 보고서는 요청할 때 씁니다.
- **언제 만드는 것이 좋은가:** 하루 작업을 마칠 때가 가장 좋습니다. 큰 단계가 끝났을 때, 세션을 닫기 전, 대화가 길어져 압축되기 전에도 좋습니다.
- **알림:** 세션을 시작할 때 지난 작업일에 지시 기록은 있는데 보고서가 없으면, SessionStart hook이 에이전트에게 알려 주고 에이전트가 작성을 제안합니다. `config.json`에서 `"remind_daily_report": false`로 끌 수 있습니다.
- 보고서가 없어도 일지는 동작합니다. 보고서가 없다는 안내와, 답변 기록 없이 끝난 지시 목록이 나옵니다.

## 열람 화면 (`index.html`)

위에서부터 날짜별 일지(일지 페이지로 가는 표) → 타임라인 → 그림 → 화면 캡처 → 일일 보고서 → 토큰 사용량 → 결과 파일 순입니다. 목록이 가장 긴 결과 파일을 맨 아래에 두었고, 왼쪽 메뉴로 바로 이동합니다.

- **언어**: 왼쪽 메뉴 아래에서 한국어 / English를 고릅니다. 선택은 브라우저에 기억됩니다. 기본 언어는 `config.json`의 `language`(`ko` 또는 `en`)입니다.
- **타임라인 찾기**
  - 검색 칸에 자유롭게 입력합니다. 띄어 쓴 단어는 모두 들어 있는 행만 남습니다.
  - **자주 나온 단어** 목록에서 고르면 검색 칸에 들어갑니다(지시에 3번 이상 나온 단어 상위 24개). 검색 칸을 누르면 같은 목록이 자동 완성으로도 뜹니다.
  - **작성자 / 종류 / 날짜** 목록으로 걸러 냅니다. 종류는 지시, 답변, 에이전트 메시지(다른 에이전트가 보낸 것), 하위 에이전트, 파일, 자동 알림입니다.
  - "파일 이벤트 숨기기"와 "초기화" 단추가 있고, 오른쪽에 "표시된 수 / 전체"가 나옵니다.
- **결과 파일과 버전**: 폴더별로 접혀 있습니다. 파일마다 버전 수, 각 버전 사본의 링크, 파일 도구로 직접 쓴 세션이 나옵니다.
  - **처음 만들어진 때의 지시**: 그 파일이 처음 기록된 시점의 사용자 지시를 보여 줍니다. 누르면 타임라인의 그 지시로 이동해 강조 표시됩니다.
    파일 도구로 쓴 기록이 있으면 그 세션의 직전 지시("기록"), 스크립트가 만든 파일이면 그 시각 직전의 지시("시각 추정")입니다.
  - 찾기 칸에 파일 이름이나 지시 내용을 넣으면 해당 폴더만 펼쳐집니다.
- **그림**, **화면 캡처**(최근 300장), **일일 보고서**, **토큰 사용량**(세션별 입력·출력·캐시 토큰 수. 비용 추정은 하지 않음).

### 이미지 넘겨 보기

그림이나 화면 캡처를 누르면 크게 열립니다. 열린 상태에서 다음 이미지로 바로 넘어갈 수 있습니다.

| 조작 | 동작 |
|---|---|
| `→` 또는 스페이스, 오른쪽 `›` 단추 | 다음 이미지 |
| `←`, 왼쪽 `‹` 단추 | 이전 이미지 |
| `Home` / `End` | 처음 / 마지막 이미지 |
| 이미지 클릭 | 원래 크기로 보기 ↔ 화면에 맞추기 |
| `Esc`, `×` 단추, 바깥 클릭 | 닫기 |

아래쪽에 "몇 번째 / 전체"와 파일 이름이 표시됩니다. 결과 그림과 화면 캡처는 서로 다른 묶음으로 넘어갑니다.

## 설정 (`Research_Log/config.json`)

| 키 | 뜻 | 기본값 |
|---|---|---|
| `watch` | 버전 보존할 파일 패턴(프로젝트 폴더 기준 glob) | `outputs/**/*`, `results/**/*`, `figures/**/*`, `*.py`, `*.R`, `*.md` |
| `exclude_parts` | 경로에 이 이름이 있으면 제외 | `Research_Log`, `__pycache__`, `node_modules`, `.claude`, `.git` |
| `copy_max_mb` | 이 크기를 넘는 파일은 사본을 만들지 않고 기록만 남김 | 25 |
| `hash_max_mb` | 이 크기를 넘는 파일은 해시도 계산하지 않음 | 50 |
| `capture_enabled` | `false`면 화면 캡처를 끔 | `true` |
| `capture_min_interval_sec` | 캡처 사이의 최소 간격(초) | 3 |
| `capture_window_process` | 캡처할 창의 프로세스 이름 | `WindowsTerminal` |
| `language` | 열람 화면의 기본 언어 (`ko` / `en`) | `ko` |
| `title` | 열람 화면 제목 | `Agent Research Log` |
| `session_labels` | 세션 ID에 붙일 이름. 예: `{"3130480a-...": "팀장"}` | 비어 있음 |

프로젝트의 결과 폴더 이름이 다르면 `watch`부터 고치세요. 큰 데이터 파일(DB, 대용량 Excel)은 크기 한도 때문에 사본 없이 이름·크기·수정 시각만 기록됩니다.

## 폴더 구성

```text
project/
├── .claude/
│   ├── settings.json                  hook 5개
│   └── skills/research-log/SKILL.md
└── Research_Log/
    ├── config.json
    ├── index.html                     열람 화면
    ├── events/<날짜>/<세션ID>.jsonl    지시, 답변, 파일 쓰기
    ├── screens/<날짜>/*.png            창 캡처
    ├── artifacts/<경로>/<시각>_<해시>   결과 파일 버전 사본
    ├── artifacts.jsonl                 결과 파일 변경 이력
    ├── daily_reports/<날짜>.md
    └── tools/                          스크립트
```

## 주의

- **`Research_Log/`는 내부용입니다.** 지시 원문, 화면 캡처, 결과 파일 사본에 환자 정보 같은 민감한 내용이 들어갈 수 있습니다.
  외부로 공유하거나 git에 올리지 마세요. 설치 스크립트가 만드는 `.gitignore`가 원본 기록을 제외합니다.
- 화면 캡처는 창이 다른 창에 가려져 있어도 찍히지만, **최소화되어 있으면 건너뜁니다.**
- hook 명령에는 설치한 프로젝트의 절대 경로가 들어갑니다. 프로젝트 폴더를 옮겼으면 `install.py`를 다시 실행하세요.
- hook은 어떤 경우에도 에이전트의 작업을 막지 않습니다. 기록에 실패하면 조용히 넘어갑니다.
- **비밀값 가림**: 기록하기 전에 API 키, GitHub·Slack 토큰, AWS 키, JWT, 개인 키, `password=...` 형태의 값을 `[REDACTED]`로 바꿉니다.
  흔한 형식만 잡으며, **환자 정보 같은 개인정보는 가리지 않습니다.**

## 보안

- 이 도구는 네트워크를 쓰지 않습니다. 외부로 보내는 코드가 없고, 외부 패키지도 설치하지 않습니다(Python 표준 라이브러리와 PowerShell 기본 기능만 사용).
- hook은 에이전트가 일할 때마다 자동으로 실행되는 명령입니다. 그래서 **출처를 모르는 hook·skill·plugin은 설치 전에 코드를 읽어야 합니다.**
  이 저장소의 hook이 실행하는 것은 `Research_Log/tools/log_event.py` 하나이고, 그 파일이 부르는 것은 같은 폴더의 스크립트뿐입니다. 전부 합쳐 수백 줄이라 직접 읽어 볼 수 있습니다.
- 설치 스크립트는 프로젝트의 `.claude/settings.json`에 hook만 추가하고, 권한 설정(`permissions`)은 건드리지 않습니다.
- 다른 사람이 만든 비슷한 도구의 기능이 필요하면, 그 도구를 설치하기보다 필요한 기능만 이 스크립트에 직접 구현하는 쪽을 권합니다.

## 문제 해결

| 증상 | 확인할 것 |
|---|---|
| 기록이 전혀 쌓이지 않음 | Claude Code에서 `/hooks`를 한 번 열었는지. `python --version`이 되는지 |
| `index.html`이 옛 내용 | 브라우저에서 새로 고침. 그래도 같으면 `python Research_Log\tools\build_index.py` |
| 캡처가 없음 | 터미널 창이 최소화돼 있지 않은지. `capture_window_process`가 맞는지 |
| 타임라인에 세션이 번호로 보임 | `config.json`의 `session_labels`에 이름 추가 |
| 결과 파일이 목록에 없음 | `config.json`의 `watch` 패턴에 그 폴더가 들어 있는지, 크기 한도를 넘지 않는지 |

## 덤: 상태줄 사용량 막대

`extras/statusline-bars.ps1`은 Claude Code 하단 상태줄에 대화창 사용률과 5시간·7일 사용 한도를 한 줄 막대로 보여 줍니다(초기화 시각이 막대 안에 표시됨).
파일을 `~/.claude/`에 복사하고 `~/.claude/settings.json`에 아래를 넣습니다.

```json
{ "statusLine": { "type": "command", "command": "powershell -NoProfile -ExecutionPolicy Bypass -File \"C:/Users/<사용자>/.claude/statusline-bars.ps1\"" } }
```

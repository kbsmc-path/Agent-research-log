---
name: research-log
description: 이 프로젝트의 작업 기록(Research_Log)을 갱신한다. 큰 사건마다 이정표(짧은 요약) 기록, 결과 파일 버전 보존, 앱 화면 캡처(QuPath 등), 일일 보고서(요약·결정·미완성 작업·다음 할 일) 작성, 흐름도와 일지 HTML 재생성. 사용자가 "기록 정리", "이정표 남겨", "흐름도 보여줘", "일일 보고서", "오늘 작업 정리", "research log", "화면 캡처해"라고 하거나, 하루 작업을 마칠 때, 큰 작업 단계가 끝났을 때, 세션을 닫거나 대화가 압축되기 전에 사용한다. 세션 시작 때 "지난 작업일의 일일 보고서가 없다"는 알림이 오면 사용자에게 작성을 제안한다.
---

# Research Log 갱신과 일일 보고서

## 일하는 동안: 이정표를 자주 남긴다

하루에 한 번 몰아서 쓰지 않는다. **큰 사건이 있을 때마다 그 자리에서** 한 건씩 남긴다. 흐름도(`Research_Log/flow.html`)와 하루 리뷰가 이것으로 만들어진다.

```
python Research_Log/tools/milestone.py --title "군집화 완료: 6개 군집" --summary "패치 1,240개를 HDBSCAN으로 묶음. silhouette 0.41. 군집 3은 핵분열상이 아닌 것이 섞여 있어 확인 필요." --kind result --files outputs/umap.png outputs/clusters.csv --next "군집 3을 QuPath에서 확인"
```

- **남길 때**: 결과나 그림이 나왔을 때(`result`), 방법·기준을 정했을 때(`decision`), 오류나 이상을 찾았거나 해결했을 때(`problem`), 사용자에게 물어야 할 것이 생겼을 때(`question`), 긴 실행이나 한 단계가 끝났을 때(`step`)
- **남기지 않을 때**: 파일 하나 읽기, 오타 수정 같은 작은 일
- 제목은 무슨 일이 일어났는지 한 줄로, 요약은 **나중에 처음 보는 사람이 이해할 수 있게** 무엇을 왜 했고 핵심 수치가 무엇이며 무슨 뜻인지 2~4문장으로 쓴다. 사용자가 쓰는 언어로 쓴다.
- 결과 파일이 있으면 `--files`에 꼭 넣는다. 그림은 흐름도 카드에 그대로 보인다. 끝나지 않았으면 `--status doing` 또는 `blocked`.
- 개인 식별 정보(환자 번호, 검사 번호, 슬라이드 이름)를 제목과 요약에 쓰지 않는다.
- 요약되지 않은 작업이 쌓이면 hook이 알려 준다. 알림을 받으면 정말 남길 것이 있는지 판단해서 남기고 하던 일을 계속한다.

## 앱 화면(QuPath, mitosis clustering tool 등)을 다룰 때

- 설정(`config.json`의 `capture_apps`)에 있는 창은 명령 실행 뒤, 답변 뒤, 이정표를 남길 때 자동으로 찍힌다(직전과 같은 화면은 건너뛴다).
- **화면이 바뀐 중요한 순간에는 직접 찍는다**: 검출 결과가 표시됐을 때, 분류·군집 색을 입혔을 때, 주석을 가져온 뒤, 수정 전과 후.
  `python Research_Log/tools/rlog.py shot QuPath --note "검출 후, 임계값 0.5"`
- Python 분석 스크립트를 새로 쓸 때는 안에 넣는다. `rlog`는 설치된 패키지가 아니므로 경로를 먼저 더한다:

  ```python
  import sys; sys.path.insert(0, r"<프로젝트 전체 경로>/Research_Log/tools")
  import rlog
  rlog.shot("QuPath", note="군집 색 입힘")
  with rlog.autoshot("QuPath", every=30):   # 오래 도는 작업
      run_detection()
  ```

# 일일 보고서

프로젝트 루트의 `Research_Log/`는 hook이 자동으로 쌓는 원본 기록이다. 지시·답변·파일·화면은 자동으로 남지만,
**"무엇이 결정됐고 무엇이 아직 안 끝났는가"는 자동으로 남지 않는다.** 그것을 쓰는 것이 이 skill의 일이다.

## 순서
1. 결과 파일 버전 보존: `python Research_Log/tools/snapshot_artifacts.py`
   Codex를 함께 쓴 프로젝트면 `python Research_Log/tools/import_codex.py`, 그리고 `python Research_Log/tools/usage_summary.py`.
2. 인자에 `capture`가 있거나 사용자가 화면 캡처를 원하면:
   `powershell -NoProfile -ExecutionPolicy Bypass -File Research_Log/tools/capture_screen.ps1`
3. 대상 날짜(기본은 오늘, 인자로 `YYYY-MM-DD`를 주면 그 날)의 자료를 읽는다:
   `Research_Log/events/<날짜>/*.jsonl`(지시와 답변), `Research_Log/artifacts.jsonl`의 그날 항목,
   `Research_Log/milestones.jsonl`의 그날 이정표,
   있으면 결정 기록 파일(`DECISIONS.md` 등)과 에이전트 보고 파일(`team_comms/from_*.md` 등), 전날 보고서의 "미완성 작업".
4. `Research_Log/daily_reports/<날짜>.md`를 아래 **고정 제목**으로 쓴다(이미 있으면 내용을 합쳐 갱신한다. 지우고 새로 쓰지 않는다).
   그날 큰 사건인데 이정표가 없는 것이 있으면 지금 남긴다(흐름도에는 남긴 시각으로 표시된다).
5. `python Research_Log/tools/build_index.py`를 실행한다. 일지(`Research_Log/days/<날짜>.html`) 맨 위와
   `Research_Log/daily_reports/<날짜>.html`에 보고서가 HTML로 나온다.
6. 사용자에게 흐름도(`Research_Log/flow.html`), 일지, 보고서 HTML의 전체 경로를 알려 주고, 미완성 작업과 사용자 답을 기다리는 것을 짧게 다시 말한다.

## 보고서 형식 (제목을 바꾸지 않는다. HTML에서 제목별로 색이 달라진다)

```markdown
# <날짜> 일일 보고서

작성: <누가> · 마지막 갱신 <시각>

## 한 줄 요약
(오늘 무엇이 달라졌는지 한두 문장)

## 오늘의 지시 (요지)
1. ...

## 누가 무엇을 했나
| 담당 | 한 일 | 상태 |

## 주요 결과
- **결과 이름**: 핵심 수치와 파일 경로

## 결정된 것
- [x] 결정 내용 (누가 정했는지. 사용자가 정한 것과 에이전트가 정한 것을 구분)

## 미완성 작업
- [ ] **작업 이름** (담당, 상태: 진행 중 / 사용자 대기 / 막힘): 무엇이 남았고 무엇을 기다리는지
  - 세부 사항

## 사용자 답을 기다리는 것
- 질문 (답이 오면 무엇을 할 수 있는지)

## 검증한 것과 못 한 것
- 검증: ...
- 못 한 것: ...
- 오늘 바로잡은 오류: ...

## 다음 할 일
1. ...
```

## 규칙
- **미완성 작업을 빠뜨리지 않는다.** 진행 중인 작업, 사용자의 답을 기다리는 작업, 막힌 작업, 하기로 하고 미룬 작업을 모두 적는다.
  전날 보고서의 미완성 항목이 끝났으면 "결정된 것"이나 "주요 결과"로 옮기고, 안 끝났으면 그대로 가져온다.
- 끝난 것은 `- [x]`, 안 끝난 것은 `- [ ]`로 쓴다.
- 확인하지 않은 것을 확인했다고 쓰지 않는다. 틀렸던 보고와 바로잡은 내용도 적는다.
- 개인 식별 정보(환자 번호, 검사 번호, 원문 기록 등)를 쓰지 않는다. 집계 수치만 쓴다.
- `events/`, `artifacts/`, `screens/`의 원본은 수정·삭제하지 않는다.
- 세션 ID가 누구인지 알게 되면 `Research_Log/config.json`의 `session_labels`에 적는다.
- Research_Log 폴더는 외부로 보내지 않는다.
- Claude Code가 아닌 에이전트(예: Codex)는 hook에 잡히지 않는다. 그 작업은 가져온 세션 기록, 보고 파일, 결과 파일 버전으로 추적한다.

## 언제 쓰는가
- 하루 작업을 마칠 때 (가장 좋다)
- 큰 작업 단계가 끝났을 때, 세션을 닫기 전, 대화가 길어져 압축되기 전
- 다음 날 세션을 시작했는데 전날 보고서가 없다는 알림이 왔을 때

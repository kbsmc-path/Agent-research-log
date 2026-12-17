# Agent Research Log

*Auto Research Log for LLMs*

English · [한국어](README.ko.md)

A small, dependency-free kit that keeps a **local record of work done with LLM coding agents** (Claude Code, OpenAI Codex, …):
the prompts you gave, the agents' answers, every version of the result files, and screenshots of the terminal.
It was built for setups where several agents run side by side in one terminal window (for example with Herdr).

- Nothing is sent anywhere. Everything stays in the project's `Research_Log/` folder.
- No packages to install: Python standard library and Windows PowerShell only.
- Goal: open a result figure months later and still see which prompt produced it, what the screen looked like, and what the earlier versions were.

## Screenshots

The pictures below use a small made-up project (a flower-measurement demo), not real work.

**Flow diagram** – the big events (milestones) of a day in time order, one lane per session. Lines mean "next work", "uses a file made earlier" and "message between agents". Select a card to see its prompt, answer, commands, files and screens. (The demo content is Korean; the page itself switches to English. The app screens in it are drawn, not real.)

![Flow diagram](docs/flow.png)

**Daily review** – go through the milestones one by one, mark them "checked" or "look again", and leave notes.

![Daily review](docs/review.png)

**Daily journal** – one page per day. Every prompt is shown with its answer, the result files that changed during that turn, the figures, and the terminal captures taken at the prompt and at the answer. A daily report (Markdown) is rendered at the top when one exists.

![Daily journal](docs/journal.png)

**Timeline** – prompts, answers, agent messages and file writes from several sessions on one page, with free-text search and drop-down filters.

![Timeline](docs/timeline.png)

**Filtering** – here: type = Prompt, search = "scatter".

![Filtered timeline](docs/filter.png)

**Result files** – every version is kept, and each file links back to the prompt it first came from.

![Result files](docs/files.png)

**Image viewer** – click a figure or screen capture, then use the arrow keys to step through them.

![Image viewer](docs/viewer.png)

## What gets recorded

| When | What | Where |
|---|---|---|
| You submit a prompt | prompt text, terminal screenshot | `events/`, `screens/` |
| The agent writes or edits a file | file path | `events/` |
| The agent runs a command | command and description, credentials masked, and the beginning of the error if it failed; pure look-around commands (`ls`, `grep`, ...) are left out | `events/` |
| The agent messages another agent | recipient and the beginning of the message | `events/` |
| **Something big happens** | a **milestone**: title, 2-4 sentence summary, kind, files, next step | `milestones.jsonl` |
| After commands, answers and milestones | pictures of the configured app windows (QuPath, ...) | `screens/`, `captures.jsonl` |
| An answer finishes | answer text, screenshot, versioned copies of changed result files | `events/`, `screens/`, `artifacts/` |
| A subagent finishes | its result | `events/` |
| Every prompt and answer | all pages are rebuilt (while the agent works, the flow data is refreshed about every 20 s) | `index.html`, `flow.html`, `days/<date>.html` |
| `/research-log` | a daily report | `daily_reports/` |

Result files are copied as `<time>_<hash>` each time their content changes, so an overwritten figure or table can still be opened.

## Support by agent

| Feature | Claude Code | Codex and other agents without these hooks |
|---|---|---|
| Prompts and answers | automatic (hooks) | imported afterwards from Codex session files (`import_codex.py`) |
| File-write events | yes (hooks) | no; tracked through result-file versions |
| Result-file versions | yes (when an answer ends) | yes (`watch.py`, periodically) |
| Terminal screenshots | yes (on prompt and answer) | yes (`watch.py`, when files change) |
| Viewer `index.html` | yes | yes |
| Token usage | yes (`usage_summary.py`) | yes (totals of imported sessions) |
| `/research-log` skill | yes | no; run the scripts directly |

## Requirements

- Windows 10/11, Python 3.9+ available as `python`
- Screenshots target the Windows Terminal window by default. For another terminal, set `capture_window_process` in `config.json`.

## Install

```powershell
git clone https://github.com/kbsmc-path/Agent-research-log.git
python Agent-research-log\install.py "C:\path\to\project"
```

The installer copies the scripts to `Research_Log/tools/`, creates `Research_Log/config.json` (kept if it exists), copies the skill to
`.claude/skills/research-log/`, and **adds** six hooks to `.claude/settings.json` (existing settings are kept, a `.bak` is written, re-running does not duplicate hooks).
It also writes `Research_Log/.gitignore` so raw logs are never committed. Run the same command again to update the tools: your records and settings are kept, and settings that are new in this version are added to `config.json` (with a `.bak`). Then open `/hooks` once in running Claude Code windows, or restart them.

## Use with Claude Code

1. Open Claude Code in the project.
2. **Once**, type `/hooks`, check that `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `PostToolUseFailure`, `SubagentStop` and `Stop` are listed, and press Esc (or restart Claude Code). Do this in every session window of the project.
3. Work as usual.
4. Open `Research_Log\index.html` in a browser; press F5 to refresh. The top of the page lists the **journal by day**; open a day to read it turn by turn.
5. For a daily summary, type `/research-log` (add `capture` for a screenshot). The skill text is in Korean; edit `SKILL.md` if you prefer another language.

## Use with Codex (or any agent without these hooks)

1. In a spare terminal tab, keep the watcher running:

   ```powershell
   python Research_Log\tools\watch.py          # --interval 30, --no-capture
   ```

   Every 60 seconds it versions changed result files; when something changed it also takes a screenshot and rebuilds the viewer.
2. To bring the Codex conversation into the timeline:

   ```powershell
   python Research_Log\tools\import_codex.py              # today's sessions
   python Research_Log\tools\import_codex.py 2026-12-01   # sessions on or after a date
   ```

   It reads `~/.codex/sessions/` on this machine, keeps **only sessions started in this project folder**, and imports user prompts, each turn's final answer and token totals. Re-running does not duplicate. Tool calls are not imported.

## Commands

| Task | Command (run in the project folder) |
|---|---|
| Flow, daily review, live view | open `Research_Log\flow.html` in a browser |
| Record a milestone | `python Research_Log\tools\milestone.py --title "..." --summary "..."` |
| Picture of an app window | `python Research_Log\tools\rlog.py shot QuPath --note "..."` |
| Screenshot of the terminal now | `powershell -ExecutionPolicy Bypass -File Research_Log\tools\capture_screen.ps1` (`-FullScreen` for the whole screen) |
| Version result files | `python Research_Log\tools\snapshot_artifacts.py` |
| Rebuild the viewer | `python Research_Log\tools\build_index.py` |
| Watch for file changes | `python Research_Log\tools\watch.py` |
| Import Codex sessions | `python Research_Log\tools\import_codex.py` |
| Token usage per session | `python Research_Log\tools\usage_summary.py` |
| Recover Claude prompts from before the hooks were on | `python Research_Log\tools\backfill_transcripts.py 2026-12-13` |
| Self-test | `python tests\smoke_test.py` (in this repository) |

## Flow, daily review and live view (`flow.html`)

This page is for picturing how the work went. Open `Research_Log\flow.html`, or "Flow & review" in the viewer's menu. It works as a plain file, without a server.

- **Flow.** "Milestones" shows the big events only, "Every prompt" shows one card per prompt. Time runs downwards, one lane per session. The strip on top is the whole day (bar = prompt to answer, ◆ = milestone). A card opens the prompt, answer, commands, files, pictures and what it builds on or leads to; `↑` `↓` move in time order and "▶ Step through" plays the day card by card. Blue dashed file links are **inferred from file names**: a later turn changed the same file, or its command or prompt names it. When only the time tells who made the file, the line is faint and the card says "linked by time only". A file that changed while several turns were working is marked "may belong to another turn" and never linked.
- **Daily review.** The daily report and each milestone with large pictures, "checked / look again" marks and notes. Marks and notes stay in that browser; "Copy review" gives text to paste into the chat.
- **All days.** One chain of milestones per day, plus the unfinished items of the daily reports.
- **● Live.** Reads new records every 5 seconds and shows what each session is doing, its last command and latest pictures. Commands are recorded when they finish, so nothing moves during one long command.

## Milestones: a short summary at every big event

In addition to the daily report, the agent records a milestone when a result is there, something was decided, or a problem was found or solved.

```powershell
python Research_Log\tools\milestone.py --title "Clustering finished: 6 groups" --summary "1,240 patches, silhouette 0.41." --kind result --files outputs/umap.png --next "check group 3"
```

- Kinds: `step`, `result`, `decision`, `problem`, `question`. Status: `done`, `doing`, `blocked`.
- **How it happens often enough:** at session start a hook tells the agent how to do it, and reminds it when 4 files, 8 commands or 40 minutes have passed since the last milestone (at most every 15 minutes). The agent decides whether there is something to record; nothing is blocked. Change the limits under `milestones` in `config.json`.
- **If it was forgotten:** a prompt that produced a figure, changed 3 or more files or took 15 minutes or more gets an "automatic" card made of the prompt and the beginning of the answer (dashed border).

## Pictures of analysis apps (QuPath, browser tools)

When QuPath or a browser-based tool is open, its window is saved after commands, answers and milestones. Set the windows in `config.json`:

```json
"capture_apps": [
  {"name": "QuPath", "process": "QuPath*", "title": ""},
  {"name": "MitosisTool", "process": "chrome,msedge", "title": "Mitosis3 Subgroup Review*"}
]
```

- Only matching windows are captured, never the whole screen, and a window lying on top is not in the picture. A browser needs a title pattern, and only the page is saved, without tabs or address bar. Practically unchanged pictures are skipped.
- From a script:

  ```python
  import sys; sys.path.insert(0, r"C:\path\to\project\Research_Log\tools")
  import rlog
  rlog.shot("QuPath", note="after detection")   # with a note it is always saved
  with rlog.autoshot("QuPath", every=30):       # long runs: every 30 s
      run_detection()
  rlog.step("Detection finished", "12,431 cells in 8 slides", files=["results/cells.csv"])   # a milestone
  ```

- `extras/qupath_snapshot.groovy` takes the picture from inside QuPath (**not yet tried in a real QuPath**).
- Limits: minimized windows are skipped; a fully covered browser shows its last visible state; Firefox is not supported; with several sessions at work, a picture belongs to the session whose command triggered it.
- **QuPath screens and window titles contain slide names**, which can identify patients. Keep `Research_Log/` private.

## The daily journal (`days/<date>.html`)

The journal answers "what did I ask, what came back, and what did it produce?" for one day.

- A **turn** is one prompt plus everything that followed in the same session until its next prompt.
- Each turn card shows: the prompt, the answer(s), subagent results, **the result files that changed during the turn** (each linked to the saved copy of that version), the **figures** among them, and the **terminal captures** taken at the prompt and at the answer.
- "recorded" = the agent wrote the file with a file tool in that turn. "by time" = the file changed while that turn was working (from the prompt until 30 seconds after its last event); files that another session wrote with a file tool are not mixed in.
- Filters: free-text search, author, "only prompts I typed" (hides agent-to-agent messages and notifications), "only turns with results".
- Click any figure or capture to open the viewer; the arrow keys step through the pictures of the day, and "Go to this turn" jumps back to the turn a picture belongs to.
- The bottom of the page has every figure and capture of the day in time order.
- If `daily_reports/<date>.md` exists (written by `/research-log`), it is rendered at the top.
- From the main page, each prompt in the timeline shows what its turn produced: a blue badge such as `▶ files 3 · figures 1 · captures 2` when there are results (click to open that turn in the journal), or a dim `no results` mark when there are none. "Only prompts with results" filters the timeline.
- Rebuild by hand: `python Research_Log\tools\build_journal.py` (it also runs whenever `build_index.py` runs).

## The daily report

Prompts, answers, files and screenshots are recorded automatically. **What was decided and what is still unfinished is not** – that needs someone to read the day and write it down. That is the daily report.

- **Who writes it:** the agent, when you type `/research-log` in Claude Code (or `/research-log 2026-01-15` for another day). It reads the day's log and writes `Research_Log/daily_reports/<date>.md` with fixed sections: one-line summary, what was asked, who did what, main results, decisions (`- [x]`), **unfinished work** (`- [ ]`, with owner and what it is waiting for), questions waiting for you, what was and was not verified, next steps. Unfinished items of the previous report are carried over until they are done.
- **How it is shown:** as HTML at the top of that day's journal page and as a standalone page `daily_reports/<date>.html` (printable). Each section is a card; unfinished work, open questions, decisions and next steps have their own colours, and task boxes are shown as ☐ / ✔.
- **Is it made by a hook?** No. A hook can only run a command, it cannot judge what is finished. The hooks record the raw material; the report is written on request.
- **When to make it:** at the end of the working day is best; also after a large step, before closing a session, or before a long conversation is compacted.
- **Reminder:** when a session starts and the last working day has prompts but no report, the SessionStart hook tells the agent so, and the agent offers to write it. Turn this off with `"remind_daily_report": false` in `config.json`.
- Without a report the journal still works: it shows a note that the report is missing and lists the prompts that ended without a recorded answer.

## The viewer (`index.html`)

Sections, top to bottom: journal by day (links to the daily pages), timeline, figures, screen captures, daily reports, token usage, result files (the longest list, kept last).

- **Language**: switch between Korean and English in the left menu; the choice is remembered. Default comes from `language` in `config.json`.
- **Timeline search**: free text (all words must match), a **frequent words** drop-down (also offered as autocomplete), and drop-downs for **author**, **type** (prompt, answer, agent message, subagent, file, notification) and **date**. A counter shows "shown / total".
- **Result files**: grouped by folder, collapsed. Each file shows its versions with links to the saved copies, the session that wrote it with a file tool, and **the prompt it first came from**. Click that prompt to jump to it in the timeline. "recorded" means a file-tool write was logged for it; "by time" means the latest user prompt before the file first appeared (used for files produced by scripts).
- **Image viewer**: click any figure or screenshot; `←` `→` or space move to the previous/next image, `Home`/`End` jump to the first/last, click the image for full size, `Esc` closes.

## Settings (`Research_Log/config.json`)

| Key | Meaning | Default |
|---|---|---|
| `title`, `language` | viewer title and default language (`en` / `ko`) | `Agent Research Log`, `en` |
| `watch` | glob patterns of files to version | `outputs/**/*`, `results/**/*`, `figures/**/*`, `*.py`, `*.R`, `*.md` |
| `exclude_parts` | path parts to skip | `Research_Log`, `__pycache__`, `node_modules`, `.claude`, `.git` |
| `copy_max_mb` / `hash_max_mb` | above this size: no copy / no hash | 25 / 50 |
| `capture_enabled`, `capture_min_interval_sec`, `capture_window_process` | screenshot switch, minimum gap, window process | `true`, 3, `WindowsTerminal` |
| `capture_apps` | app windows to capture (name, process, title pattern); `[]` turns it off | QuPath, MitosisTool |
| `app_capture_min_interval_sec`, `live_refresh_sec` | minimum seconds between app captures after commands / between flow refreshes while working | 20, 20 |
| `milestones` | reminder limits (`remind`, `after_files`, `after_commands`, `after_minutes`, `remind_gap_min`) and limits for automatic cards (`auto_files`, `auto_minutes`) | see above |
| `session_labels` | names for session ids, e.g. `{"3130480a-...": "lead"}` | empty |

## Privacy and security

- **`Research_Log/` is for internal use.** Prompts, screenshots and file copies can contain sensitive data (for example patient information). Do not share it or commit it.
- Before writing, the logger masks common credential shapes (API keys, GitHub/Slack tokens, AWS keys, JWTs, private keys, `password=...`, `--password ...`, `Authorization: ...`, passwords in URLs). It does **not** remove personal data.
- The kit makes no network calls and installs no third-party packages. Hooks run automatically with your user rights, so read any hook, skill or plugin before installing it; here the hook runs `Research_Log/tools/log_event.py`, which only calls scripts in the same folder.
- The installer adds hooks only; it does not change `permissions`.
- Hooks never block the agent: on any error they exit quietly.
- Screenshots work when the window is covered but are skipped when it is minimized. If the window is not found, nothing is captured; only `-FullScreen` takes the whole screen. Hook commands contain the project's absolute path; re-run the installer after moving the folder.

## Not yet tested (version of 2026-12-17)

- Capturing a real QuPath window, and `extras/qupath_snapshot.groovy` (checked with test windows, Chrome and Edge only).
- The running mitosis clustering tool (its title pattern was taken from the tool's code).
- How faithfully the agent records milestones during long real work (in a short real Claude Code session, command records, failed commands and the milestone reminder did work).
- After installing, first check that one command and one QuPath picture show up in the flow.
- Background jobs: when one ends, the flow gets a "Background job ended" card with its figures, linked to the prompt that started it. Limits: figures are saved only after the job has ended (or at the next answer), not while it runs; unless the command names the file, the figure is linked by time; if another turn was working as well, it is marked as possibly belonging to that one; a job detached by the shell (`nohup`, `&`, `Start-Process`) has no recorded end, so its figures stay with the prompt that started it for up to a day. Jobs recorded before this version are not linked.

## Troubleshooting

| Symptom | Check |
|---|---|
| Nothing is recorded | Did you open `/hooks` once? Does `python --version` work? |
| Viewer looks old | Refresh the browser, or run `build_index.py` |
| No screenshots | Is the terminal minimized? Is `capture_window_process` right? |
| Sessions shown as ids | Add names to `session_labels` |
| A result file is missing | Is its folder in `watch`? Is it over the size limit? |

## Extra

`extras/statusline-bars.ps1` shows context use and the 5-hour / 7-day limits as one-line bars in the Claude Code status line (reset time inside the bar). See the Korean README for the settings snippet.

Self-assessment and roadmap: [SCORECARD.md](SCORECARD.md).

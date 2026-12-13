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
| An answer finishes | answer text, screenshot, versioned copies of changed result files | `events/`, `screens/`, `artifacts/` |
| A subagent finishes | its result | `events/` |
| Every prompt and answer | the viewer and the daily journal pages are rebuilt | `index.html`, `days/<date>.html` |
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
`.claude/skills/research-log/`, and **adds** five hooks to `.claude/settings.json` (existing settings are kept, a `.bak` is written, re-running does not duplicate hooks).
It also writes `Research_Log/.gitignore` so raw logs are never committed. Run the same command again to update the tools.

## Use with Claude Code

1. Open Claude Code in the project.
2. **Once**, type `/hooks`, check that `SessionStart`, `UserPromptSubmit`, `PostToolUse`, `SubagentStop` and `Stop` are listed, and press Esc (or restart Claude Code). Do this in every session window of the project.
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
| Screenshot now | `powershell -ExecutionPolicy Bypass -File Research_Log\tools\capture_screen.ps1` (`-FullScreen` for the whole screen) |
| Version result files | `python Research_Log\tools\snapshot_artifacts.py` |
| Rebuild the viewer | `python Research_Log\tools\build_index.py` |
| Watch for file changes | `python Research_Log\tools\watch.py` |
| Import Codex sessions | `python Research_Log\tools\import_codex.py` |
| Token usage per session | `python Research_Log\tools\usage_summary.py` |
| Recover Claude prompts from before the hooks were on | `python Research_Log\tools\backfill_transcripts.py 2026-12-13` |
| Self-test | `python tests\smoke_test.py` (in this repository) |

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
| `session_labels` | names for session ids, e.g. `{"3130480a-...": "lead"}` | empty |

## Privacy and security

- **`Research_Log/` is for internal use.** Prompts, screenshots and file copies can contain sensitive data (for example patient information). Do not share it or commit it.
- Before writing, the logger masks common credential shapes (API keys, GitHub/Slack tokens, AWS keys, JWTs, private keys, `password=...`). It does **not** remove personal data.
- The kit makes no network calls and installs no third-party packages. Hooks run automatically with your user rights, so read any hook, skill or plugin before installing it; here the hook runs `Research_Log/tools/log_event.py`, which only calls scripts in the same folder (a few hundred lines in total).
- The installer adds hooks only; it does not change `permissions`.
- Hooks never block the agent: on any error they exit quietly.
- Screenshots work when the window is covered but are skipped when it is minimized. Hook commands contain the project's absolute path; re-run the installer after moving the folder.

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

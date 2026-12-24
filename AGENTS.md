# AGENTS.md — claude-usage-monitor

> Parent: [`../../AGENTS.md`](../../AGENTS.md) — universal Golden Rules.

## What this is

Claude Usage Monitor v2: a Windows 11 tray utility (Python) that shows Claude Code plan usage. A
floating widget, a taskbar strip, a tray icon and a dashboard window, fed by the usage API
(`/api/oauth/usage`) and Claude Code's local transcripts. Standalone repo under Chris's personal
projects. **Chris uses it constantly** — do not break the installed copy, and test a change in the
real app before calling it done.

Privacy, everywhere: never print, store or log message text, prompts, file contents or OAuth tokens.

## Layout

| Path | What |
|---|---|
| `main.py` | Entry point: the monitor, `--dashboard`, `--print-version`, `--remove-setup`, `--dump-frames`, `--smoke-test`, and the agent modes `--status`, `--hook`, `--gate`, `--mcp`, `--wait`, `--watch` |
| `usage_monitor/app.py` | `MonitorApp`: wires settings, data service, UI host, widgets, tray, local API |
| `usage_monitor/data/` | Data layer, no UI imports: transcripts, SQLite store, usage API, windows, `DataService` |
| `usage_monitor/ui/` | Win32 layer (ctypes, no Tk): host, layered windows, widgets, tray, menu, server, dashboard |
| `usage_monitor/render/` | Pillow renderers: view model, drawing engine, one skin per theme |
| `usage_monitor/themes/` | Theme tokens (`<id>.json`) and their loader |
| `usage_monitor/agent/` | Plan-usage awareness for Claude sessions (#24): `state.json`, `--status`, `--hook`, `--gate`, the MCP server, and the usage guard (#27): `guard.py`, `sessions.py`, `--wait`, `--watch`, and `setup.py` (its one-click setup). Setup: [`docs/AGENT_HOOK.md`](docs/AGENT_HOOK.md) |
| `usage_monitor/i18n.py` | The app's language (#87): Windows' display language when offered, else English; the locale (language, format tag, clock), the catalogs (`webui/i18n/<lang>.json`, each draft's glossary and reviewer questions in `docs/l10n/<lang>.md`) and plural forms; `language_trial.py` (#115: the keep-or-revert trial of a language change). No UI imports. See `docs/UI_ARCHITECTURE.md`, "Languages" |
| `usage_monitor/formats.py`, `casing.py`, `cldr.py` | The locale's numbers, percents, money, clocks, weekdays and durations, and letter case by the language's rules (#91). English keeps today's US formats byte for byte; French, Spanish and Turkish read `cldr.py`, CLDR 47 data that `tests/cldr_gen.py` generates. Standard library only |
| `usage_monitor/webui/` | Dashboard HTML/CSS/JS, its formats and letter case in the locale (`formats.js`, #91), the motion layer (`motion.js`, `motion.css`, `themes/<id>.motion.css`) and the bundled OFL fonts (the Pillow skins read them too) |
| `update_check.py`, `version.py` | GitHub release check and self-update; version read from `VERSION` |
| `installer.iss`, `installer-messages/` | The installer and uninstaller (Inno Setup 6.7.1 exactly). Their own texts are in `installer-messages/<lang>.isl`, one file per language, `en.isl` the English (#103); the release build has the languages the app offers (all four), `ISCC /DAllLanguages` also any not offered yet (a review build, never published). See `docs/UI_ARCHITECTURE.md`, "Languages" |
| `tests/` | pytest, offline (`tests/net_guard.py`, #121: a test that left 127.0.0.1 fails, even if the code swallowed it, and so does the run for a step outside any test), synthetic fixtures only |

Read before changing anything: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (data layer rules and
contracts) and [`docs/UI_ARCHITECTURE.md`](docs/UI_ARCHITECTURE.md) (threads, windows, interfaces,
local API). Update them in the same change when behaviour moves.

## Stack decision (#15)

Hybrid, no Tk: **Pillow-drawn widgets on per-pixel-alpha layered windows** (floating widget, taskbar
strip, tooltip, tray icon) plus a **pywebview dashboard** (WebView2) served by a local API. Python
3.10+, standard library + Pillow + pywebview only.

- The UI thread (main) owns every window. Other threads call `UIHost.post()`; the data service
  publishes `MonitorState` on its own thread; the dashboard is a separate `--dashboard` process.
- All Win32 goes through ctypes with explicit `argtypes`/`restype` on every function (use
  `usage_monitor/ui/win32.py`). Keep callbacks referenced and catch every exception inside one.
- Log with `usage_monitor.log.get_logger(__name__)`. No hidden globals: paths, clock and HTTP are
  injectable. The monitor never sends a model request and never runs `claude -p`. The only `claude` it runs is in
  `agent/setup.py`, the usage guard's one-click setup: `--version` and `mcp get` for the Settings card, and
  `mcp add` / `mcp remove` when the user clicks Install or Remove. The uninstaller runs that Remove too.

## Themes

Tokens live in `usage_monitor/themes/<id>.json` and feed both the Pillow skins and the dashboard CSS.
Settings: `theme_id`, `theme_variant`, `theme_mode`, `reduce_motion`. Theme changes apply live.

**Motion** is part of each theme: the dashboard's page entrances, placeholders and boots (`webui/motion.js` plus the
theme's `.motion.css` and script, see `docs/UI_ARCHITECTURE.md` "Motion"), Overseer's header needles (#127: they turn to a new
reading and rise with the entrance that opens the dashboard) and the desktop widgets' hover response (`hover_frames` in the
skins). Everything that moves obeys `reduce_motion`, `prefers-reduced-motion` and, for the widgets,
Windows' own animation switch. A new effect that does not is a bug.

- **Nostromo** (default): amber phosphor on CRT black, the shipped identity — *preserve it*. Variants
  amber (default), green, white, red, blue, purple, shown as RAY TUBE, TERMINAL, STATIC, ALERT, CRYO
  and PLASMA. Cyan and orange were retired in 2.2 and read as blue and amber (`extras.retired_variants`).
  The only theme whose widgets blink (the alive mark). Every theme has a skin of its own in
  `usage_monitor/render/skins/`.
- **Night City**: Blackwall (default), Relic, Edgerun, Mox; chamfered frames, RAM-meter tray icon.
- **Gates**: Fluent surfaces; accents (system by default) in light, dark or system mode; Windows
  fonts, never bundled.
- **Starbase**: four variants, each a look of its own: Federation (default), Empire, Republic and
  Dominion. Dark only, a typeface per variant. Its skin is a package (`render/skins/starbase/`: one
  module per look, `common.py` what they share), drawn by `design/mockups/starbase/DESIGN_NOTES.md`;
  its dashboard sheet is still to come (#66), so the page shows Nostromo's sheet in its colours.
- **Overseer**: one look in five colours, Boy (default), Pip, Rocket, Hot Rod and Tesla: a weathered grey case with screens set
  into it, dark only. Its skin is a package (`render/skins/overseer/`: `case.py` the approved case from its `parts/`, `screen.py`
  the seeded screen texture, `look.py` the widget and the hover card, `strip.py` the taskbar strip, `tray.py` the tray's bolt),
  drawn by `design/mockups/overseer/DESIGN_NOTES.md`. Its dashboard sheet is #80.

## Branches and releases

- `main` is what ships. Work happens on a branch off `main` and reaches it by pull request. Never
  push to `main` without Chris's say-so.
- **Releases are Chris's call.** `release.yml` runs on every push to `main`. When `VERSION` names a
  tag that does not exist yet, it builds, tests and leaves a **draft** release; Chris publishes it
  (`gh release edit vX --draft=false`, after the checks in `docs/RELEASING.md`), and publishing is
  what fires the public Discord post.
- Add the change to `CHANGELOG.md` under `[Unreleased]`. When Chris releases, that section becomes
  `## [VERSION]`, and `release.yml` publishes it as the release notes.
- Never bump `VERSION` yourself, and never run `gh release create`. Ask first (see Publishing below).

## Running a dev instance

A test build must run beside the installed copy without touching it:

```
set USAGE_MONITOR_DEV_INSTANCE=1
set USAGE_MONITOR_APPDATA_DIR=C:\some\scratch\folder
python main.py            (console: Ctrl+C quits, errors print)     or    launch.bat   (pythonw)
```

- `USAGE_MONITOR_DEV_INSTANCE=1`: mutex `Global\ClaudeUsageMonitor-dev`, its own controller window class, tray
  tooltip ends "(dev)". A dev instance never reads, writes or repairs the HKCU Run entry; its *Start
  with Windows* switch lives in memory. Only the frozen installed build repairs the entry at launch.
  `--smoke-test` always runs as a dev instance.
- `USAGE_MONITOR_APPDATA_DIR`: settings, `usage.db` and logs go there instead of `%APPDATA%\ClaudeUsageMonitor`.
- Logs: `monitor.log` (dashboard child: `dashboard.log`, hard crashes: `faults.log`).
- `python main.py --smoke-test 45 report.json` runs the real app for 45 s (real server, dashboard,
  widgets; the data service never pauses) and exits 0 when clean. The first run backfills your
  transcripts into the dev database.
- `python main.py --dump-frames <dir> [--lang en|fr|es|tr|pseudo]` renders every theme, variant, state and scale to
  PNGs plus a contact sheet per theme. Screen capture can be blocked, so check visuals through these.

## Tests

- `python -m pytest` — offline (`tests/net_guard.py`, #121) and fast; what CI (`tests.yml`, Windows, Python 3.14) runs.
- `USAGE_MONITOR_UI_TESTS=1 python -m pytest` — adds the tests that create real windows, tray icons or
  processes. They need an interactive desktop, park widgets off-screen and use a fake data service.
  A new test that opens a window, a tray icon or a process must be gated the same way.
- The dashboard scripts (`app.js`, `charts.js`, `formats.js`, `motion.js`) are tested by running them under node:
  `tests/webui_checks.js` loads all but `motion.js` with a fake DOM and the test hook at the end of `app.js`
  (`tests/test_webui.py` asserts on it); `tests/test_motion.py` runs `motion.js`, the motion stylesheets and each theme
  script. They start node, so they are gated with `USAGE_MONITOR_UI_TESTS=1` and the plain run refuses node
  (`tests/node_guard.py`, #135); `tests.yml` runs them once more with it set (`tests/test_webui.py`, `tests/test_motion.py`,
  `tests/test_english_left.py`), so CI covers them. A test that only runs the frame dump in a fresh Python (the golden
  frames, the widgets' English scan, the width budgets' measures) opens no window and is not gated.
  A check that reads a script's source for a phrase proves the phrase is there, not that the script works: where the claim
  is behaviour, run the script.
- **No display text outside the catalogs**, and every offered language has every key (`CONTRIBUTING.md`, "Text and
  languages"). An element that shows a name carries its own `lang`. What stays English: the agent modes, the logs, names,
  the window title "Claude Usage Monitor" (Setup finds the window by it) and the Start-menu names. `tests/test_english_left.py`
  holds what is left under the pseudo-locale to `tests/fixtures/english_left.json` (`python tests/english_left.py --record`).
- **Widget rooms are pinned.** A skin change that moves a room fails `tests/test_budgets.py` until the table that
  `python tests/budgets.py --limits` prints replaces its `LIMITS`; English that runs past a room it fit fails it too.
- **Formats and case (#91).** `usage_monitor/cldr.py` is generated, never edited by hand: run `python tests/cldr_gen.py`
  (Babel 2.18.0, a dev PC only; `--check` exits 1 when the file differs). Text people read is cased with
  `usage_monitor/casing.py`, not a bare `upper()`/`lower()`, and nothing reads the process locale. The details and the
  tests that hold them: `docs/UI_ARCHITECTURE.md`, "Languages".
- **Hover effects play once per entry of the pointer.** A hover rule that animates, moves or clips its own target must not
  hang on `:hover` alone (it restarts itself under a pointer resting at the target's edge); it hangs on `[data-fx-play]`
  (a one-shot) or `[data-fx-hot]` (a state), which `motion.js` sets from `pointerenter`. A hover or press rule that moves or
  resizes anything (or sets a variable a move reads) sits behind both reduced-motion guards. After touching one or that code,
  run `tests/browser/hover_probe.js` and `still_probe.js` (Playwright, not in pytest; `docs/UI_ARCHITECTURE.md`, "Motion").
- **No test opens a console window.** A console program started by a process that has no console (pytest run from an
  editor, a task runner or an agent) gets a visible terminal window of its own. A test that starts `git`, `node`,
  `python`, `cmd` or anything else passes `creationflags=subprocess.CREATE_NO_WINDOW`; `os.system` and `os.popen` are
  never used. Two layers keep it so. At run time, `tests/conftest.py` installs `tests/console_guard.py` for the whole
  session: every `subprocess.Popen` that is started without the flag is refused, and the test that was running fails even if
  the code under test swallowed the error (this covers the code a test calls, not only the test's own lines). In the source,
  `test_no_test_starts_a_console_program_without_the_flag` parses every `tests/*.py` and resolves aliases
  (`import subprocess as sp`, `from subprocess import run as go`, `asyncio.create_subprocess_exec`) to find a start that
  forgets it. To check a run by eye, sample the top-level windows during it: on Windows Terminal the class to count is
  `CASCADIA_HOSTING_WINDOW_CLASS` as well as `ConsoleWindowClass`.

## DELETE ME/ convention

Files that the rewrite replaces (the v1 Tk modules `widget.py`, `options.py`, `theme.py`, `tray.py`,
`usage_reader.py`, `win_utils.py`) are moved into `DELETE ME/` for Chris to review and delete. The
folder is gitignored and never committed. Do not delete anything yourself: list it, move it there.

## README + UI style

- **General README style:** [`../../personal-docs/style-guides/README_STYLE_GUIDE.md`](../../personal-docs/style-guides/README_STYLE_GUIDE.md)
- **App-specific style:** [`../../personal-docs/style-guides/CLAUDE_USAGE_STYLE_GUIDE.md`](../../personal-docs/style-guides/CLAUDE_USAGE_STYLE_GUIDE.md)

## Local-only docs

Keep these local (not committed):
- `CLAUDE.md` (delegating stub) + `AGENTS.md` (this file, if the parent
  gitignore hasn't caught it — check)
- `NOTES.md` / `*NOTES*.md`

## Plan usage for Claude sessions (#24)

A session that runs long or parallel work should check the plan before each phase: call the
`get_plan_usage` MCP tool, or run `ClaudeUsageMonitor.exe --status` (`--json` for the full
reading). Both read `%APPDATA%\ClaudeUsageMonitor\state.json`, which the running app refreshes when
the reading changes. Wiring, the hook recipe and the JSON fields: [`docs/AGENT_HOOK.md`](docs/AGENT_HOOK.md).
The modes are read-only and must stay that way: never put the token or any other secret from the
credentials file (the plan name and tier are fine), or transcript text, in `state.json`, a summary or
a log. They are English in every app language and load no catalog (#90; `tests/test_agent_language.py`).
`--hook` and `--gate` must exit 0 on every path: Claude Code blocks the prompt or the tool on
exit code 2. `--watch` is the one exception: Claude Code runs it in the background (`asyncRewake`),
and its exit code 2 wakes an idle conversation with the notice, after the turn has ended. It exits 0
on every other path.

The usage guard (#27) only informs: it tells a working session that a cap was reached and when work
can resume, `--watch` wakes a conversation that waits for its background work to tell it, and `--wait`
wakes a session that waited. Never make it block a tool, stop a session or
script how Claude winds down. That was Chris's call: a hard cut can lose work, and a plain "wrap up,
usage is low" is enough. Resuming needs every watched limit under its cap.

## Release policy

Compiled binaries and installers ship through **GitHub Releases**, not tracked
in the repo root.

## Publishing + feedback flow

Wired into the [TCS Discord bot](https://github.com/The-Canadian-Space/tcs-forum-watcher) with tag `Claude Monitor` under the `tools` category. Full flow: [`discord/release-and-feedback-flow`](https://docs.thecanadian.space/discord/release-and-feedback-flow/) (wiki, Cloudflare-Access-gated).

- Issues labelled `bug` or `suggestion` → `🐛-tool-feedback` thread (auto). Other labels don't mirror.
- GitHub releases → persistent thread in `📦-tool-updates`. **Public — users watch this thread for new versions.**
- **Releases are user-driven.** Every release fires a public Discord post. Do NOT run `gh release create` autonomously. If the work looks releasable (new feature, notable fix, packaged binary re-cut), **ask** first with proposed release notes.

## Related

- Parent: [`../../AGENTS.md`](../../AGENTS.md)
- Style guides: [`../../personal-docs/style-guides/`](../../personal-docs/style-guides/)

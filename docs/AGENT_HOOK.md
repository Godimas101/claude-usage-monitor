# Plan usage for Claude sessions

Claude Usage Monitor already knows how much of your plan is left. From v2.1 it can tell Claude
Code, so a long or parallel run (a multi-agent workflow, a big fan-out) can pace itself instead of
burning through the 5-hour session or the week before the reset.

Every way in reads the same thing: `%APPDATA%\ClaudeUsageMonitor\state.json`, which the running app
rewrites whenever the reading changes (a new fetch, or a change of status or of burn velocity), and at
least every 15 minutes. None of them makes a model request of its own, and they only read, apart from
the small files under [Privacy](#privacy) and the usage guard's **Install** and **Remove**, which change
Claude Code's settings file and its MCP tool list. What they
return joins the conversation (about 100 tokens for the hook line, a few hundred for a tool call),
and none of them shows the sign-in token. They speak English, whatever language the app is set to.

| Way in | What it does | Set up with |
|---|---|---|
| MCP tool `get_plan_usage` | Claude calls it when it wants the numbers, for example between workflow phases | `claude mcp add` (below) |
| `--hook` | Adds a one-line summary to Claude's context at session start, and when a limit passes a threshold | `hooks` in `settings.json` |
| `--gate` | Refuses new agents and workflows once the session or weekly limit reaches a cap you set | `hooks` in `settings.json` |
| The usage guard (v2.2) | Tells working sessions to wrap up when usage reaches a cap you set, wakes a conversation that waits for its workflow to tell it too (v2.3), and wakes the ones that wait when the limits allow work again | Settings → Usage guard: switch on **Arm the guard**, then press **Install** |
| `--status [--json]` | Prints the summary line, or the full reading as JSON, for scripts | a terminal or a script |

By default the app installs to `%LOCALAPPDATA%\ClaudeUsageMonitor\ClaudeUsageMonitor.exe`, and the commands
below use that folder. They are for PowerShell, the default Windows terminal. If you chose another
folder in Setup, put your own path in place of `$env:LOCALAPPDATA\ClaudeUsageMonitor`.

## The MCP tool

Run this once in PowerShell. `--scope user` makes the tool available in every project:

```
claude mcp add --transport stdio --scope user claude-usage '--' "$env:LOCALAPPDATA\ClaudeUsageMonitor\ClaudeUsageMonitor.exe" --mcp
```

Keep the quotes around `'--'`. When Claude Code was installed with npm, PowerShell runs `claude` as a
script and swallows a bare `--`, and `claude mcp add` then rejects `--mcp`. In cmd.exe or Git Bash a
bare `--` works.

Check it:

```
claude mcp get claude-usage
```

It should say `Status: ✓ Connected` and `Args: --mcp`. *Failed to connect* with empty `Args`, or a
path that does not exist, means it was added wrongly: remove it with
`claude mcp remove claude-usage -s user` and run the add command again. In a Claude Code window that
was already open, `/mcp` reconnects it.

The tool, `get_plan_usage`, takes no arguments and returns a summary line and the reading as JSON. While the
usage guard holds, the summary line ends with what it holds at and when work can resume, such as
`| usage guard holding: weekly 96% (cap 95%). Wrap up at a safe point; work can resume in 1d 2h (Wed 16:00).`:

```
Claude plan usage (Max 5x, reading from 2m ago): session 30%, resets in 1h 50m (14:30), safe at this rate | weekly 80%, resets in 4d 3h (Wed 16:00), 39 pts ahead of an even pace, at its average pace so far 100% is reached in 17h 10m (Sun 05:49) | Fable weekly 0%, resets in 4d 3h (Wed 16:00), 41 pts under an even pace | burn 1.2k output tokens/min (fast).
```

Times are local. "An even pace" is the share of the window that has passed: 80% used when 41% of
the week has gone is 39 points ahead of it.

For unattended runs, allow the tool so that it never stops at a permission prompt: add
`"mcp__claude-usage__get_plan_usage"` to `permissions.allow` in your settings. Installing a monitor
update ends the server. A session starts it again the next time it uses the tool; if one does not,
reconnect it with `/mcp`, or start a new session. Setup says when it ended one: on its last page, or,
after an update from the app, in a notification from the monitor once it is back. For the moments Setup is swapping the files there is
no exe to start, so a hook or a tool call fails at once. Claude Code carries on, and the next one works.

## Hooks

Hooks go in your user settings file, `%USERPROFILE%\.claude\settings.json` (or `settings.json` in the
folder that `CLAUDE_CONFIG_DIR` names, if you set it), under `"hooks"`. To open
it from PowerShell, run `notepad "$env:USERPROFILE\.claude\settings.json"`. Each entry below starts
the exe directly with its arguments (the `args` form), so no shell is involved and the spaces in the
path need no quoting.

These entries need **Claude Code 2.1.287 or newer** (check with `claude --version`, update with
`claude update`). A build older than 2.1.139 ignores `args` and starts the bare exe, which opens the
dashboard on every hook call. One older than 2.1.287 wakes Claude over and over when the Stop entry's
program is missing, as after the app is deleted by hand. The VS Code extension and the `claude` in your
terminal can be different versions, and both read this file, so check both.

JSON can't look up your folder, so each `command` needs the exe's full path. This PowerShell line
prints it, with the forward slashes JSON wants:

```
"$env:LOCALAPPDATA\ClaudeUsageMonitor\ClaudeUsageMonitor.exe".Replace('\','/')
```

Paste what it prints over `PASTE-THE-PATH-HERE` in each entry (six places). A placeholder left in
place makes the hook fail with an error you can see, rather than run the wrong thing.

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--hook", "--always"],
            "timeout": 30
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--hook"],
            "timeout": 10
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "*",
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--hook"],
            "timeout": 10
          }
        ]
      }
    ],
    "SubagentStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--hook"],
            "timeout": 10
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--watch"],
            "timeout": 86400,
            "async": true,
            "asyncRewake": true
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Agent|Workflow",
        "hooks": [
          {
            "type": "command",
            "command": "PASTE-THE-PATH-HERE",
            "args": ["--gate", "--session", "95", "--weekly", "85"],
            "timeout": 45
          }
        ]
      }
    ]
  }
}
```

Use any of them on its own. If you already have a `"hooks"` block, add these events to it. The usage
guard's **Install** button adds the first five for you (below), exactly as shown.

**`--hook`** adds the summary line to Claude's context.
- With `--always` (the SessionStart entry), it does so every time. SessionStart also runs after
  `/compact` and on resume, so the numbers come back after a compaction.
- Without `--always`, it stays silent until a limit reaches `--threshold` (default 80; add
  `"--threshold", "90"` to `args` for another level). It then speaks once, and again each time a
  limit climbs another 5 points. That is counted per session, and a new window starts from nothing.
- On PostToolUse (after every tool call) it adds nothing unless the usage guard holds or a limit
  passes the threshold. It starts the exe each time, which adds about a quarter of a second per tool
  call.
- On SubagentStart (when an agent starts) it adds nothing unless the usage guard holds. Then it tells
  the agent before its first prompt.
- It always exits 0, so it can never block a prompt or a tool.
- On UserPromptSubmit, PostToolUse and SubagentStart it only reads the file and never calls the network.

**`--watch`** is the Stop entry, for the usage guard. Claude Code runs it in the background each time
a conversation finishes its turn.
- It ends at once unless work that spends the plan runs in the background: a workflow, agents,
  teammates or a cloud session. A shell or a monitor does not count.
- Otherwise it looks at the reading every 30 seconds while the conversation waits. When the guard
  starts holding, it wakes the conversation with the notice.
- It ends when the conversation's next turn ends (the next Stop takes over), when the guard is off,
  when Claude Code closes, or after 24 hours.
- The usage guard card lists the conversations it watches, under WATCHING, with the work each waits for.
- It exits with code 2 only to wake the conversation: that is how a Claude Code `asyncRewake` hook
  wakes Claude. It blocks nothing, as the turn has already ended.
- Keep `async` and `asyncRewake` in the entry. Without them, Claude Code waits for it at the end of
  every turn.

**`--gate`** runs before every `Agent` or `Workflow` call.
- When the session or weekly limit is at or past its cap (defaults 95 and 90), the call is denied,
  and Claude is told which limit is over and when it resets.
- Calls that are already running are left alone.
- A limit whose window has reset no longer counts.
- If anything goes wrong (no reading, a damaged file), the gate lets the call run.

## The usage guard

The guard tells working Claude Code sessions when usage reaches a cap you set, so a long run can wind down
before it uses up the plan, and it wakes the sessions that wait when the limits allow work again. It
only informs: it never pauses or stops anything, never blocks a tool and does not decide how Claude
wraps up. Claude Code's own handling of a limit that is actually reached is unchanged.

**Turning it on.** Open Settings → Usage guard and switch on **Arm the guard**, or tick **Usage guard**
in the tray menu. The guard stays off until you do: opening the card or setting its caps does not arm
it. Set a cap for each limit you want watched: the 5-hour session (95% by default), the week (90%) and the
model-limited week such as Fable (off by default). Then press **Install** on the same card, once.

**When usage reaches a cap:**
- Each Claude session that is working hears it at its next prompt or tool call, once the app's
  reading shows the cap reached. The app fetches every 15 minutes by default (Settings → Data &
  plan), so the notice can come that much later. It is told which limits are over their caps, that
  nothing is blocked, to wrap up at a safe point, and when work can resume. Idle sessions are not
  disturbed, unless they wait for background work (below).
- Each agent hears it once too: before its first prompt if it starts during the hold, or else at its
  own next tool call. That includes the agents of a workflow.
  Only the main conversation is offered the wait command, and agents are told so: they finish the
  step they are on and hand back what they have.
- The guard's hooks run when a session starts, gets a prompt, makes a tool call, starts an agent or
  finishes its turn. In between:
  - A conversation that waits for a workflow or a background agent is idle, so its own hooks don't
    run. The Stop entry (`--watch`) watches for it, and wakes it with the notice when the guard
    starts holding. An idle conversation with nothing running in the background is not woken.
  - An agent in the middle of a long model call is not reached until that call ends. It hears the
    notice after its next tool call. If its last step is its answer, it never does.
  - "Told" means the notice was handed over, not that it was read. The call that returns an agent's
    result (`StructuredOutput`) gets no notice, as nothing reads what follows it, and does not count
    the agent as told. The card lists each session told with who heard it: its main conversation,
    its agents, or both. It counts conversations and agents apart. A conversation whose agents
    heard it, while it has not, shows under NOT TOLD. It hears at its own next prompt or tool call.
- The notice goes into Claude's context. Claude Code does not show it in the chat.
- The guard pauses nothing. A workflow or a background agent carries on until it wraps up, or until
  you stop it.
- Each session hears it once per holding episode. A new window over a cap is a new episode, and so
  is a changed cap, and so is switching the guard off and on again: every session hears it again. A
  session that starts, resumes or is compacted while the guard holds hears it again too.
- The floating widget shows the guard holding, with the time left until work can resume (in Gates,
  while the numbers are live). The taskbar strip shows only a hold mark; the hover card and the tray
  icon's tooltip give the time.

**When work can resume:** when every watched limit is under its cap again. **Resume now** lets the
waits go sooner without ending the hold, and turning the guard off ends the hold and lets them go
(below). The guard holds
until the latest reset among the limits that are over their caps, so a fresh 5-hour window while
the week is still over its cap wakes nobody. After a window resets, the app fetches the new numbers
at its first check from 30 seconds on, about a minute after the reset.

**Waking up.** The notice offers the session a command to run as a background command, with this
app's path and the session's id filled in, in two forms. In Git Bash, which Claude Code's Bash tool
uses:

```
"C:/Users/you/AppData/Local/ClaudeUsageMonitor/ClaudeUsageMonitor.exe" --wait --session <id>
```

In PowerShell:

```
& "C:/Users/you/AppData/Local/ClaudeUsageMonitor/ClaudeUsageMonitor.exe" --wait --session <id> | Out-String
```

PowerShell does not wait for a windowed program unless its output goes through a pipe, so without
`| Out-String` the command would end at once and wake the session while the guard still holds.

- `--wait` ends when work can resume, and Claude Code wakes a session when one of its background
  commands ends. That works in the terminal and in VS Code.
- When several sessions wait, they are woken one after another, two minutes apart by default
  (**Stagger** on the card), oldest first, so they don't all start at once.
- **Resume now** on the card, or **Resume waiting sessions** in the tray menu, wakes them all at once,
  whatever the limits say. The guard itself keeps holding: the widget still shows it, and a session
  that has not heard the notice yet still hears it. Turning the guard off wakes them too, one at a
  time at the stagger.
- `--wait` reads `state.json` every 30 seconds. With the app closed, it asks the usage API itself
  once its reading is stale (about 30 minutes old by default), and then at most every 15 minutes.
  With no reading at all, it keeps waiting.
- Updating the app ends the waits that are running, since they are the app's own
  program. Their sessions wake without the "the wait is over" line, so Claude should check the plan
  usage, and run `--wait` again if the guard still holds. It ends the Stop entry's watches too: they
  wake nobody, and a conversation is watched again from the end of its next turn.

**What Install does:**
- It checks Claude Code first: it needs a `claude` command at 2.1.287 or newer. It looks on the
  PATH, then on the PATH as Windows holds it now, so a folder added to the PATH while the monitor
  runs is found. Last it looks in `%USERPROFILE%\.local\bin`, where Anthropic's Windows installer
  puts it without adding that folder to the PATH: see
  [Verify your PATH](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path). Any
  command the card shows you then starts that copy by its full path. With
  an older one it changes nothing, names the `claude` it found, and tells you to run
  `claude update`.
- It backs up your Claude Code user settings (`%USERPROFILE%\.claude\settings.json`, or the folder in
  `CLAUDE_CONFIG_DIR`) to `settings.json.usage-monitor-backup-<date>-<time>` beside the file, and keeps the five
  newest of those backups. Copies from before v2.3 have a shorter name and count toward the five too. The file is saved again in a standard layout (a two-space indent); every
  value in it stays as it was.
- It adds the SessionStart, UserPromptSubmit, PostToolUse, SubagentStart and Stop entries shown under
  [Hooks](#hooks). An entry of this app's already in one of those events, such as a `--hook` you added
  by hand for v2.1 or one that still points at an older install folder, is replaced, and the backup
  keeps it. Your other hooks stay as they are, including a `--gate` you added yourself. A setup from
  before v2.3 has three of the five: the card says partly installed until you press Install again.
- It registers the `get_plan_usage` MCP tool with `claude mcp add`. A `claude-usage` tool that starts
  another program is replaced, and the card says what it started. When `claude` is an npm install and
  the app's path has a character that cmd.exe would misread, the card gives you the command to run
  yourself instead.
- Running it again changes nothing. A settings file that is not valid JSON, that holds a value it
  cannot write back as it is, or that Claude Code saves while setup works, is left alone, and the card
  says why. An empty file counts as no settings, as Claude Code reads it.
- Sessions that are already open pick up the hooks by themselves: Claude Code watches its settings
  file. The `get_plan_usage` tool is there in the sessions that start after Install.

**Remove** takes out this app's entries in those five events, including ones you added by hand or
that point at an older install folder (a `--gate` stays), and the MCP tool when it starts this app.
When it removes a hook, it backs up the file first too. It needs no
Claude Code; with no `claude` found, the card gives the command that removes the tool.

**Uninstalling takes them out too.** The uninstaller does what Remove does, before the files go, and says
what it could not take out. That is the uninstaller of 2.3 or newer: left in, the hooks and the MCP tool
would go on starting a program that is no longer there. It leaves a `--gate` hook, and says so, and it
leaves hooks that start another copy of the monitor still on this PC.

The VS Code extension has its own Claude Code version, and needs 2.1.287 or newer too. The card checks
only the `claude` command, so check the extension yourself: in VS Code, under Extensions. Setup works only
in the installed app: a copy run from source, or a dev instance, never edits your Claude Code settings,
so set those up by hand from this page.

To show where setup stands, the card runs `claude --version` and `claude mcp get claude-usage` (which
starts the tool for a moment to check that it connects). It does that when the card first opens in a
dashboard window, then at most every 10 minutes, and again after each Install or Remove. Neither
command sends a model request.

The guard and `--gate` are separate. The gate refuses new agents and workflows past the caps in its
own arguments. The guard refuses nothing.

## From a script or a terminal

In PowerShell:

```
& "$env:LOCALAPPDATA\ClaudeUsageMonitor\ClaudeUsageMonitor.exe" --status | Out-String
& "$env:LOCALAPPDATA\ClaudeUsageMonitor\ClaudeUsageMonitor.exe" --status --json | Out-String
```

The first prints one line. The second prints the whole reading, plus `monitor_running`,
`usage_age_s`, `stale` and `summary`. The app is a windowed program, so it only answers into a pipe:
that is what `| Out-String` is for (in Git Bash, use `| cat`). Claude Code always uses a pipe. The
exit code is 1 when there is no reading at all.

## How fresh the numbers are

- **While the app runs**, it is the only thing that asks Anthropic for the numbers. It polls every
  15 minutes by default (Settings → Data & plan → Fetch usage every). For long unattended runs, a shorter interval gives
  fresher numbers. `usage_fetched_at` in the reading says when it was taken.
- **While the screen is locked**, the app normally pauses. When a Claude session has asked for the
  usage in the last hour, it keeps polling instead, because a locked screen is when unattended runs
  happen. A reader that finds a paused reading older than a poll interval waits up to 15 seconds
  (the gate, 5) for the app to wake up and fetch.
- **When there is no current reading** (the app is closed, or an older version is running),
  `--status`, the MCP tool, the gate, the SessionStart hook and a `--wait` whose reading is stale ask
  the usage API themselves, one at a
  time: the others wait for that answer, and it is kept in `state.json` for two minutes so that the
  callers in that time share it. The burn rate is then left out (it comes from the transcripts the
  running app reads). The pace still uses the history the app stored while it ran.
- A reading is marked **stale** when it is older than 30 minutes, or than two poll intervals plus a
  minute when that is longer.

## state.json

Schema 1. Times are UTC, in ISO 8601. Percentages run from 0 to 100, and a limit that is reached
can read over 100.

| Field | Meaning |
|---|---|
| `source` | `monitor` (the running app wrote it) or `cli` (a reader fetched it while the app was closed) |
| `written_at`, `usage_fetched_at` | When the file was written; when the numbers were taken |
| `status`, `status_detail` | `live`, `paused`, `stale` (the sign-in has expired), `offline`, `rate_limited` or `no_credentials`, with the app's own words, always in English, whatever language the app is set to |
| `poll_interval_s` | The app's poll interval |
| `plan` | `name` (such as `Max 5x`) and `tier` |
| `session` | `percent`, `resets_at`, `window_start`, `slope_pct_per_hour` (the climb over the last 90 minutes), `projected_limit_at` and `verdict`: `SAFE`, `AT_RISK` (the limit falls before the reset at this rate), `IDLE`, `LIMITED` or `UNKNOWN` |
| `weekly` | `percent`, `resets_at`, `window_start`, `elapsed_pct`, `pace_delta_pp` (percent minus elapsed), `verdict` (`AHEAD`, `ON_PACE`, `BEHIND`, `UNKNOWN`), `daily_budget_pct`, `projected_end_pct` and `projected_limit_at` (when 100% falls at the week's average pace so far, or null if not before the reset) |
| `scoped` | The model-scoped weekly limits, such as Fable: the `weekly` fields plus `label`, `model`, `allowance_pct` and `used_pct_of_weekly` |
| `burn` | `output_tokens_per_min`, `usd_per_hour` (API-equivalent), `velocity` and `window_minutes`; null when a reader fetched the numbers itself |
| `extra_usage` | Usage credits: `enabled`, `used`, `limit`, `percent` and `currency`, or null |
| `guard` | The usage guard: `state` (`off`, `armed` or `holding`), `over` (each watched limit at or past its cap: `name`, `label`, `percent`, `cap`, `resets_at`, and a model-scoped limit's `model`), `resume_at` (the latest of their resets) and `policy` (the caps and the stagger set in Settings). Null when a reader wrote the file; readers then take the caps from the monitor's own `settings.json` in the app data folder |

`--status --json` and the MCP tool add `monitor_running`, `usage_age_s`, `stale` and `summary`.

## Privacy

These modes only read the reading. They keep these small files in the app data folder:
- `state.json`, the reading above, which a reader writes only when it fetches the numbers itself.
- `agent-demand`, an empty file whose date says when a session last asked.
- `hook-seen.json`, which records which steps the hook has already reported, and which usage-guard
  episode each session and subagent was told of, per session ID, for seven days.
- `hook-seen.lock`, an empty file that lets one hook at a time update `hook-seen.json`.
- `waiting\<process ID>.json`, one per running `--wait`: its session ID, when it started and its
  folder. It is removed when the wait ends.
- `watching\<session ID>.json`, one per conversation the Stop entry (`--watch`) watches: when it
  started, and how many workflows, agents and the like ran in the background. It is removed when the
  watch ends.
- `wait-released`, the time the last `--wait` was let go, so the next one keeps the stagger.
- `resume-now`, an empty file the app writes when Resume now is pressed; its date tells the running
  waits to end.
- `state.lock`, an empty file that lets one reader at a time ask the usage API.
- `agent.log`, warnings only.

No prompt, transcript text, file content or token goes into any of them. On a quiet machine they
add a few small writes an hour: `state.json` only changes with the reading, and the demand file
is renewed at most every 5 minutes. When there is no current
reading, the request a reader makes is the same usage request the app makes, with the same sign-in,
to `api.anthropic.com`. With the app closed, a reader also opens `usage.db` to work out the pace,
and creates it if it is missing.

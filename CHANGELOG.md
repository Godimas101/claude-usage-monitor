# Changelog

All notable changes to Claude Usage Monitor. Format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [2.4.0] — 2026-12-30

Claude Usage Monitor 2.4 brings two new themes, speaks French, Spanish and Turkish, and shows each limit's own cost on the Overview.

### Highlights
- **Two new themes:** **Starbase**, four starship consoles in one theme, and **Overseer**, a weathered metal case with screens in five colours. Pick them in **Settings → Theme**.
- **Four languages:** the app, Setup and the uninstaller now speak French, Spanish and Turkish as well as English. **If your Windows is in one of these languages, the app will be too after this update.** Settings → Widgets & display → Language changes it. The new texts are first drafts, so please report anything that reads wrong.
- **The Overview, one limit at a time:** new tabs beside the title (**All**, **5H**, **7D** and **Fable**) show the cost, the cache and the model mix of just that window.
- **Updates you can watch:** the download, the check and the restart show as they happen, in your theme's own style.
- **Costs for the newest models:** Fable 5.2, Mythos 5.2, Opus 5.6 and Sonnet 5.6 now count.

### Added
- **A fourth theme, Starbase**: an original design inspired by the control panels of science-fiction starships. It comes in four variants, each a console of its own: **Federation** (the default, rounded colour blocks), **Empire** (red angled frames), **Republic** (cyan keystone frames) and **Dominion** (notched black screens). Each has its own typeface, widgets, tray icon and dashboard, and brings its pages in its own way, and the dashboard opens with a short flight over a starfield (a click skips it). Dark only. Pick it in **Settings → Theme** ([#110](https://github.com/Godimas101/claude-usage-monitor/issues/110)).
- **A fifth theme, Overseer**: an original design inspired by retro computers worn on the wrist. The widget, the strip, the hover tooltip and the dashboard share one weathered grey metal case, with textured screens set into it, needle gauges and a lamp for the link. The screens come in five colours: **Boy** (amber, the default), **Pip** (green), **Rocket** (red), **Hot Rod** (pink) and **Tesla** (blue). The tray icon is a lightning bolt that fills with your session usage, and the dashboard opens with a short hacking puzzle that solves itself (a click skips it). Dark only. Pick it in **Settings → Theme** ([#110](https://github.com/Godimas101/claude-usage-monitor/issues/110)).
- **The app speaks French, Spanish and Turkish**: the widgets, the tray, the notifications, the dashboard, Setup and the uninstaller. It follows the Windows display language, so **if your Windows is in one of these languages, the app will be too after this update**. Settings → Widgets & display → Language picks another, English included. The texts are first drafts: if something reads wrong, please report it ([#107](https://github.com/Godimas101/claude-usage-monitor/issues/107)).
- In those languages, numbers, dates and money follow the Windows regional format when it is of the same language, and times follow Windows' 12- or 24-hour clock. English keeps its US formats ([#91](https://github.com/Godimas101/claude-usage-monitor/issues/91)).
- Changing the language opens the dashboard again in the new one and asks whether to keep it. Without an answer within 15 seconds it goes back ([#115](https://github.com/Godimas101/claude-usage-monitor/issues/115)).
- The update banner shows a running update on every page the way Settings does, whoever started it ([#114](https://github.com/Godimas101/claude-usage-monitor/issues/114)).
- The Overview has sub-tabs beside its title: **All**, **5H**, **7D** and one for a model's own weekly limit (**Fable** today). All is the page as before; the others show the cost, the cache and the model mix of that limit's window, and that window's share of your billing cycle. Every limit card stays on the page, and the dashboard remembers your choice ([#126](https://github.com/Godimas101/claude-usage-monitor/issues/126)).
- Settings → System shows an update as it goes, in your theme's own style: the download, the check and the restart as three steps, a bar that fills with how much has arrived ("4.2 of 21.0 MB") and a line that says what is happening. If the download stalls or stops, it says so, and why ([#58](https://github.com/Godimas101/claude-usage-monitor/issues/58)).

### Changed
- On Settings, the line that says a change was saved stays in view at the bottom of the window, and clears itself after a few seconds. It used to sit at the foot of the page, usually out of sight ([#123](https://github.com/Godimas101/claude-usage-monitor/issues/123)).
- While the usage guard holds, the dashboard's limit card names the cap it reached, as the widget does, and shows the card as critical ([#128](https://github.com/Godimas101/claude-usage-monitor/issues/128)).

### Fixed
- Requests to Claude Fable 5.2, Mythos 5.2, Opus 5.6 and Sonnet 5.6 now count in your costs. The bundled price table did not know these models, so their requests added nothing to the cost figures. The table is checked against Anthropic's pricing page of December 30, 2026 ([#142](https://github.com/Godimas101/claude-usage-monitor/issues/142)). [@al-global-tech](https://github.com/al-global-tech) sent the price of Fable 5.2 ([#149](https://github.com/Godimas101/claude-usage-monitor/pull/149)). Thank you!
- A narrow dashboard window always shows how old the data is, in every theme and language. Some hid it in the header and hid the side panel that also shows it, so the age could be read nowhere; now it stays in the header, or stands at the end of the row of tabs ([#158](https://github.com/Godimas101/claude-usage-monitor/issues/158)).
- While the usage guard holds, the Gates theme's widget no longer cuts when work resumes at the end of its footer. Where the line is full, the time left steps aside (the hover card still shows it), and the resume time is shown whole ([#157](https://github.com/Godimas101/claude-usage-monitor/issues/157)).
- When the dashboard's link to the monitor comes back after a break, the header says so at once. It used to go on saying the link was lost until your usage next changed ([#134](https://github.com/Godimas101/claude-usage-monitor/issues/134)).
- **Reduce motion** now also stops what still moved under the pointer: cards, tiles, sidebar links and buttons on Gates, and the sidebar links on Nostromo ([#120](https://github.com/Godimas101/claude-usage-monitor/issues/120)).
- The dashboard no longer loses a font as its window opens. Now and then one got lost on the way, and Night City's labels showed in another font ([#125](https://github.com/Godimas101/claude-usage-monitor/issues/125)).
- After **Refresh**, figures that could not be fetched again say how old they are. They said they were from 1970 ([#116](https://github.com/Godimas101/claude-usage-monitor/issues/116)).
- On Overview, the line beside a card's title moves under it when there is no room, in place of being cut to a few letters ([#118](https://github.com/Godimas101/claude-usage-monitor/issues/118)).
- On the Nostromo theme, the weekly limit cards no longer cut their reset time and countdown in a narrow window ([#117](https://github.com/Godimas101/claude-usage-monitor/issues/117)).
- On History, the big token counter no longer runs over the comparison beside it in a narrow window ([#122](https://github.com/Godimas101/claude-usage-monitor/issues/122)).
- On the Night City theme, the sidebar no longer shows a sideways scrollbar in a short window ([#124](https://github.com/Godimas101/claude-usage-monitor/issues/124)).
- **Resume now** also releases a Claude session that started waiting just before you pressed it ([#113](https://github.com/Godimas101/claude-usage-monitor/issues/113)).
- On the Gates theme, the Settings card Data and plan now has its icon, as the theme always meant it to. The icons follow the cards, not their titles ([#90](https://github.com/Godimas101/claude-usage-monitor/issues/90)).
- The dashboard keeps its choices (the Cost and Efficiency windows, the folder grouping and the chart metrics) after its window closes and when the monitor restarts or updates. Before, they were lost each time: the dashboard window keeps nothing once it closes, and in the browser the storage was tied to a port that changes each run ([#54](https://github.com/Godimas101/claude-usage-monitor/issues/54)).
- After Claude turns a sign-in down with HTTP 403, the dashboard's help and the widgets on every theme now say to run `/login` in Claude Code, not to send it a message, and the README's troubleshooting table has a row for it ([#55](https://github.com/Godimas101/claude-usage-monitor/issues/55)).

## [2.3.0] — 2026-11-12

Claude Usage Monitor 2.3 makes updates safer, lets the usage guard reach every Claude Code conversation, and cleans up after an uninstall.

### Highlights
- **Safer updates:** Setup closes a running monitor itself, and starts it again when it's done. If Setup stops half way, it puts the old version back, so the app still starts. Claude Code starting the monitor in the middle of an update no longer breaks it.
- **The usage guard reaches further:** a conversation that waits for its background work, such as a workflow, now hears the guard, and is woken when there is room again. An agent that starts while the guard holds hears it before its first prompt. The guard card lists the conversations it watches. This needs Claude Code 2.1.287 or newer: press **Install** on the card again.
- **Uninstalling cleans up:** it takes the guard's hooks and the MCP tool out of Claude Code, and says what it could not remove.
- **Clearer sign-in advice:** an expired sign-in now says to use Claude Code, not just open it. An open but idle Claude Code doesn't renew the sign-in.

### Added
- The usage guard reaches a conversation that waits for its background work, such as the one that started a workflow. A new Stop hook watches while that work runs, and wakes the conversation with the notice when the guard starts holding. Before, nothing told it until its next prompt or tool call ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- The usage guard card lists the conversations the Stop hook watches, with since when and the background work each waits for ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- An agent that starts while the usage guard holds hears the notice before its first prompt, through a new SubagentStart hook ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).

### Changed
- The usage guard's setup needs Claude Code 2.1.287 or newer (it was 2.1.139), and adds five hooks. A setup from before shows "partly installed" until you press **Install** again ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- The usage guard no longer hands its notice to an agent's last call, the one that returns its answer, where nothing read it, and that agent no longer counts as told ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- Agents that hear the usage guard's notice are told that only the main conversation can wait, so they finish the step they are on and hand back what they have ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- `get_plan_usage`'s summary line says when the usage guard holds, and when work can resume ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- The usage guard card counts the conversations and the agents told apart, says who of each session heard, and names a conversation that only its agents heard. It used to count a session as told when only a workflow's agents had heard ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- Switching the usage guard off and on again starts a new hold, so every session hears the notice again. The same caps in the same window used to count as the hold they had already heard of ([#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- Setup and the uninstaller close a running monitor themselves, and Setup starts it again when it's done. They used to stop and ask you to close it. If the monitor doesn't close, they say how to close it by hand ([#53](https://github.com/Godimas101/claude-usage-monitor/issues/53)).
- The Usage guard's backups of Claude Code's settings file are now named `settings.json.usage-monitor-backup-<date>-<time>`. Copies with the old name keep counting toward the five it keeps.

### Fixed
- The hint beside **Plan price override** follows your plan. It kept its old text if you signed in or changed plan while Settings was open, and read "no price known" if you reloaded Settings in a browser ([#46](https://github.com/Godimas101/claude-usage-monitor/issues/46)).
- The Usage guard card finds Claude Code from Anthropic's Windows installer, whose folder isn't on the PATH. It read NOT FOUND, and told you to install what you had just installed ([#43](https://github.com/Godimas101/claude-usage-monitor/issues/43)).
- The line under the update buttons in Settings no longer contradicts them. It kept the last click's answer, such as "YOU ARE UP TO DATE.", after a newer release was found ([#47](https://github.com/Godimas101/claude-usage-monitor/issues/47)).
- Claude Code starting the monitor in the middle of an update no longer breaks the update. It does that for each hook and MCP call, and a start at the wrong moment could stop the update with the program half gone ([#37](https://github.com/Godimas101/claude-usage-monitor/issues/37)).
- If Setup stops half way through an update (Cancel, a full disk, a file it can't write), it puts the old version back, so the app still starts. Before, nothing was left to start until Setup ran again ([#37](https://github.com/Godimas101/claude-usage-monitor/issues/37)).
- An update no longer stops with "in use" when Claude Code starts the monitor just as Setup moves its files. Setup ends that call too, and says what it closed: on its last page, or in a notification from the monitor after an update from the app ([#37](https://github.com/Godimas101/claude-usage-monitor/issues/37)).
- Uninstalling takes the usage guard's hooks and the MCP tool out of Claude Code, and says what it could not remove. They stayed behind, starting a program that was gone ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- The uninstaller takes the MCP tool out even when Claude Code's settings file can't be read or written, and says to finish by hand instead of to try again ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- Uninstalling also removes Windows' own startup record for the app. One left set to off would have kept a later install from starting with Windows ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- Setup's and the uninstaller's windows keep answering while they wait, and the uninstall window says what it is waiting for. It could show "Not Responding" while Claude Code was slow ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- A sign-in whose expiry Claude Code wrote as 0 no longer reads as expired. Some Claude Code builds wrote it that way, and the monitor showed STALE although the sign-in worked ([#51](https://github.com/Godimas101/claude-usage-monitor/issues/51)).
- The advice for an expired sign-in says to use Claude Code, not just open it. An open but idle Claude Code doesn't renew the sign-in, so the widget stayed STALE with Claude Code open. The widgets, the dashboard's help and the README now say to send Claude Code a message. After an HTTP 403, the dashboard's help also says to sign in again with /login ([#52](https://github.com/Godimas101/claude-usage-monitor/issues/52)).
- The usage guard card shows its live part as soon as the dashboard opens. It used to wait until Claude Code had been started twice to check the setup, which can take several seconds. The setup part now fills in when that check is done ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- When Windows refuses to put the taskbar strip in the taskbar, the strip floats over it and tries again a minute later. It used to float until the app restarted. Only a taskbar that is gone, as when Explorer restarts, waits for a new one ([#32](https://github.com/Godimas101/claude-usage-monitor/issues/32)).
- About asks for the supporters list again at your next visit if it failed to load. It stayed "unavailable" until the window was closed ([#47](https://github.com/Godimas101/claude-usage-monitor/issues/47)).

## [2.2.0] — 2026-11-03

Claude Usage Monitor 2.2 adds a usage guard: when your plan reaches a cap you set, the Claude Code sessions that are working are told to wind down, and sessions that wait wake up again once there is room. It also helps people who use Claude only on the web or in the app, keeps the taskbar strip in sight and gives Nostromo's colours new names.

### Highlights
- **Usage guard:** switch it on in Settings → Usage guard and set a cap for the session, the week or a model's own weekly limit, such as Fable's. When usage reaches a cap, each working Claude Code session is told to wrap up at a safe point, and nothing is blocked. Sessions that wait wake up when every watched limit is under its cap again. **Install** on the same card sets up Claude Code's side in one click.
- **For people who use Claude on the web or in the app:** with no Claude sign-in on the PC, the dashboard explains why the monitor needs one and how to sign in to Claude Code, with a **Check again** button. Pages that need Claude Code's activity say why they are empty instead of showing zeros.
- **The taskbar strip stays put:** it is now part of the taskbar, so Start, Search, tray flyouts and taskbar previews no longer hide it.
- **Nostromo's colours have new names:** Ray Tube (amber), Terminal (green), Static (white), Alert (red), Cryo (blue) and Plasma (purple). Cyan and Orange were too close to Blue and Amber, so they are gone: if you used one, you now have Cryo or Ray Tube.

### Added
- **The usage guard.** It starts off: switch it on with **Arm the guard** in Settings → Usage guard, or with **Usage guard** in the tray menu. It watches a cap for the session limit (95% at first), the weekly limit (90%) and a model's own weekly limit such as Fable's (off until you set one). When usage reaches a cap, each Claude Code session that is working is told at its next prompt or tool call: which limit is over, that nothing is blocked, to wrap up at a safe point, and when work can resume. The guard goes by the monitor's latest reading, fetched every 15 minutes by default. Idle sessions are left alone, and so is a conversation that waits for a workflow or a background agent: its agents are told at their own next tool call. The guard never stops anything ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27), [#41](https://github.com/Godimas101/claude-usage-monitor/issues/41)).
- **Waking up again.** A session that was told is given the app's `--wait` command, with the app's path and the session's id, to run as a background command. The wait ends when every watched limit is under its cap again, which wakes the session. Waiting sessions are woken one at a time, oldest first, two minutes apart by default. **Resume now** on the card, or **Resume waiting sessions** in the tray menu, wakes them all at once. Updating the app ends the waits that are running ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- **One-click setup.** **Install** on the Usage guard card backs up your Claude Code settings, adds the monitor's three hooks and registers the `get_plan_usage` MCP tool. It needs Claude Code 2.1.139 or newer, with the `claude` command on the PATH. **Remove** takes out the monitor's hooks, including ones you added by hand (a `--gate` stays), and its MCP tool. It works without Claude Code too, and then gives you the command that removes the tool. Press **Remove** before you uninstall the app: the uninstaller leaves Claude Code's settings alone ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- The floating widget shows the guard in every theme: a quiet mark while it is armed, and while it holds, the time left (**HOLD 2H 14M** in Nostromo and Night City, a **Guard holding** footer in Gates) and a cap tag on each limit over its cap. The taskbar strip shows a small mark while the guard holds, and the hover card and the tray tooltip say it too ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- The Usage guard card on the Settings page shows the caps, the stagger, which sessions were told, which ones wait, and where the setup stands ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- `state.json` carries a `guard` block: the guard's state, the limits over their caps, when work can resume and the caps in use ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- **Sign-in help.** With no Claude sign-in on the PC, the dashboard explains why the monitor needs one and gives the steps to sign in to Claude Code, even if you use Claude only on the web or in the app. It has the install command, the command that starts Claude Code, a **Copy** button for each and a **Check again** button. The start command runs Claude Code from the folder Anthropic's installer puts it in, because the installer doesn't add that folder to the PATH, so `claude` on its own isn't recognized yet. An expired sign-in gets **Check again** too, and the start command for when `claude` isn't recognized or opens an older Claude app instead ([#28](https://github.com/Godimas101/claude-usage-monitor/issues/28), [#42](https://github.com/Godimas101/claude-usage-monitor/issues/42)).
- On a PC with no Claude Code activity, Cost & value, Efficiency and History say why they are empty instead of showing zeros, and so do the Overview's cost, cache and model cards. The limits, their pace and the alerts work as usual ([#28](https://github.com/Godimas101/claude-usage-monitor/issues/28)).
- The README has a section for people who use Claude on the web or in the app: how to sign in, what works, what stays empty and how long a sign-in lasts ([#28](https://github.com/Godimas101/claude-usage-monitor/issues/28)).

### Changed
- `--hook` can also run after each tool call (PostToolUse). There it adds nothing to Claude's context unless the usage guard holds or a limit passes the threshold, but each tool call starts the app's exe, which takes about a quarter of a second ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- When a limit's window resets, the monitor fetches the new numbers about a minute later, instead of at its next poll ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- The monitor now runs `claude` for the usage guard's setup: `claude --version` and `claude mcp get` to show where setup stands, and `claude mcp add` or `remove` when you click Install or Remove. It still never sends a model request ([#27](https://github.com/Godimas101/claude-usage-monitor/issues/27)).
- With no sign-in, the widgets send you to the dashboard, which has the steps, instead of to Claude Code, which you may not have. The dashboard says **NO LOGIN** instead of **NO CREDENTIALS** (Gates still says "Not signed in") ([#28](https://github.com/Godimas101/claude-usage-monitor/issues/28)).
- **Nostromo has six colours instead of eight, with new names:** **Ray Tube** (amber, the default), **Terminal** (green), **Static** (white), **Alert** (red), **Cryo** (blue) and **Plasma** (purple). Cyan and Orange were too close to Blue and Amber, so they are gone. A saved Cyan opens as Cryo and a saved Orange as Ray Tube, and v1's Cyan and Orange themes move the same way. The colour buttons in Settings and in the sidebar show the new names ([#34](https://github.com/Godimas101/claude-usage-monitor/issues/34)).

### Fixed
- The taskbar strip stays in sight while Start, Search or a tray flyout is open, and while you peek at a window from its taskbar preview. It is now part of the taskbar itself, not a window floating over it; if the taskbar refuses it, it floats over the taskbar as before ([#29](https://github.com/Godimas101/claude-usage-monitor/issues/29)).
- The floating widget also stays in sight while you peek at a window from its taskbar preview ([#29](https://github.com/Godimas101/claude-usage-monitor/issues/29)).
- **Updates go through while Claude Code is open.** Claude Code runs the monitor's MCP tool from the monitor's folder for as long as a session is open. Before Setup changes anything, it checks that the folder can be replaced. 2.1 was meant to close the tool first (see 2.1.0 below), but the close came after that check. So with the tool running, Setup stopped with "a file … is in use", and **Install update** quietly left the old version in place. Setup now ends what Claude Code started from the folder before the check: the MCP tool, the hooks and any usage-guard `--wait`. A session starts the tool again the next time it uses it; if one does not, reconnect it with `/mcp`. The monitor itself is never ended: if it is running, Setup still asks you to close it. Uninstall ends the same processes, so it no longer leaves the program's files behind ([#36](https://github.com/Godimas101/claude-usage-monitor/issues/36)).
- **Opening the dashboard while it is minimized shows the page.** From the tray, the floating widget or the taskbar strip, a minimized dashboard could come back as a black window, and only minimizing it and restoring it again from its own taskbar button brought the page back. The monitor now restores it the way the window's own Restore does ([#39](https://github.com/Godimas101/claude-usage-monitor/issues/39)).
- The MCP setup command in [docs/AGENT_HOOK.md](https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md) works in PowerShell. The `--` is quoted, because PowerShell drops a bare `--` when Claude Code was installed with npm, and the command uses the app's default folder, with no `<you>` placeholder to fill in ([#30](https://github.com/Godimas101/claude-usage-monitor/issues/30)).


## [2.1.0] — 2026-10-24

Claude Usage Monitor 2.1 lets your Claude Code sessions see how much of your plan is left, so long runs can pace themselves. It is also the first update that v2 installs on its own.

### Highlights
- **Claude can see your plan:** a new MCP tool, `get_plan_usage`, gives Claude Code the session, weekly and Fable limits with their reset times, pace and projected time to the limit, so long runs can pace themselves.
- **Hooks for Claude Code:** `--hook` adds a one-line usage summary to Claude's context at session start and when a limit passes a threshold. `--gate` refuses new agents and workflows once a limit reaches a cap you set.
- **Awake when it matters:** while a Claude session keeps asking, the monitor keeps polling on a locked screen, which is when unattended runs happen.

### Added
- `state.json` in the app data folder holds the latest reading: limits, pace, burn rate and plan, never the token. The app rewrites it only when the reading changes ([#24](https://github.com/Godimas101/claude-usage-monitor/issues/24)).
- `ClaudeUsageMonitor.exe --status [--json]`, `--hook`, `--gate` and `--mcp` run beside the app. With the app closed, `--status`, the MCP tool and the gate ask for the usage once and share the answer for two minutes. Setup and fields: [docs/AGENT_HOOK.md](https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md) ([#24](https://github.com/Godimas101/claude-usage-monitor/issues/24)).

### Changed
- The installer now also closes the monitor's windowless helpers, such as the MCP server a Claude session keeps open, before it replaces the files. A silent update no longer stops while one runs ([#24](https://github.com/Godimas101/claude-usage-monitor/issues/24)).
- While a Claude session has asked for the usage in the last hour, the monitor keeps polling on a locked screen ([#24](https://github.com/Godimas101/claude-usage-monitor/issues/24)).

## [2.0.0] — 2026-10-24

Claude Usage Monitor 2 is a rewrite: new widgets, a real dashboard, three themes and a data layer that counts honestly. Install it over v1 and your settings carry over. There was no separate v1.2 release, so the fixes planned for it (correct counting, current prices, local-time windows, a sturdier data layer) ship here, under **Fixed**.

### Highlights
- **Three themes:** Nostromo (the amber look you know), Night City and Gates, each with colour variants and motion of its own.
- **A real dashboard:** Overview, Limits, Cost & value, Efficiency, History, Settings and About.
- **Honest numbers:** each request counted once, current prices for every Claude model back to Claude 3, and days and months on your local clock.
- **What your plan is worth:** API-equivalent cost by model, folder and session, and how many times over your plan has paid for itself.
- **Efficiency and history:** cache savings, thinking share and tool use, a year of use as a calendar, streaks, and CSV or JSON export.
- **Alerts** at 80, 90 and 100% (or your own levels), when a limit resets, and quiet hours.
- **No hidden prompts:** the monitor never runs `claude` and never sends a model request.
- **Update notices,** and updates that are checked against GitHub's SHA-256 checksum before they install.

### Added
- **Three themes**, switched live in Settings. **Nostromo** is the amber phosphor look you know, and your v1 colours live on as its eight phosphors. **Night City** has Blackwall, Relic, Edgerun and Mox. **Gates** is a Windows 11 Fluent look that follows your Windows accent colour (or Blue, Teal, Purple, Rose, Orange or Green) in light, dark or system mode; an accent too close to a status colour (red, yellow, green or grey) is kept for the window chrome, and normal usage is drawn in Windows' default blue instead. **Reduce motion** stops all of it: the blinking, the flicker, the boot screens, the page and hover animations, the RGB glitch and the rotating comparison. The dashboard also follows Windows' own animation setting.
- **New widgets**, drawn natively with no Tk: the floating widget, the taskbar strip beside the notification area, a hover tooltip with exact percentages, reset times and pace, and a tray icon that shows your session usage. They are drawn at your display scale, so they stay sharp at 100, 125, 150 and 200%.
- **A dashboard window** (Edge WebView2) with seven pages: Overview, Limits, Cost & value, Efficiency, History, Settings and About. Open it from the tray icon, a widget click, or by launching the app again; a click straight after you closed the window opens it again at once.
- **Pace and forecasts.** Every limit shows usage against the share of its window that has passed. The session forecasts when you would hit the limit, and the week shows where it is heading and what a day's budget is.
- **Scoped weekly limits**, such as the Fable weekly limit with its share of your weekly allowance, next to the session and weekly limits. **Usage credits** appear as the one figure of real money, in the currency your account is billed in.
- **Cost and value.** API-equivalent cost at list prices for the session, today, 7 days, the month, your billing cycle and all time. How many times over your plan has paid for itself (set your billing day or plan price in Settings). Breakdowns by model, by folder, main thread against subagents, Haiku share, fast mode, and your most expensive sessions.
- **Efficiency.** Cache hit rate and what caching saved, thinking share, context size, compactions, tool use (built-in tools and MCP servers), tool error rate, lines changed, commits, pushes, pull requests and effort mix.
- **History.** A year of use as a calendar and an hour-by-weekday heatmap, streaks, the all-time token odometer, and CSV or JSON export of your daily totals.
- **A local history database** (`usage.db` in `%APPDATA%\ClaudeUsageMonitor`), filled from your transcripts, so your history outlasts Claude Code's own transcript cleanup.
- **Alerts.** Windows notifications when a limit reaches 80, 90 and 100% (your own levels, up to five), when a limit resets (you hear it when the window ends by the clock, not hours later when your next message starts a new one), and when usage credits start being used. Quiet hours, and nothing while a fullscreen app is in front.
- **Hide in fullscreen** for the floating widget, and **scoped rows** (auto, always or never) for the limits that only apply to one model.
- **Update notices.** When a newer release is out you hear about it. The monitor looks for one when it starts and again every six hours while it runs, quietly: a check that fails is simply tried again later. A new version is announced three ways: a Windows notification the first time it is found (click it to open the dashboard), **Update to vX** in the tray menu, and a banner at the top of every dashboard page but Settings (which has the same buttons in its System card) with **Update now**, **Release notes** and **Skip this version**. A version you skipped is never announced, nothing is announced while the update check is off (Settings → System), and the notification waits for a moment you can see it: not while the PC is locked, a fullscreen app is in front, or your quiet hours are on. A notification that Windows drops is tried again, and **Check for updates now** says so when it could not reach GitHub (offline, rate limited or too slow) instead of telling you that you are up to date.
- **Motion that fits each theme.** Pages, numbers and bars animate in when you open a tab, and the cards and desktop widgets answer the pointer with a short response of their own. Nostromo types its numbers out behind a block cursor and fills its pips cell by cell. Night City decodes its numbers and locks them, flashes a colour split along its bars, and has a new jack-in boot sequence. Gates fades and rises, rolls its numbers up and fills its bars on Fluent's easing curve. Hovering brightens a Nostromo widget, glitches a Night City one once and lifts a Gates one. On the dashboard, a hover effect plays once each time the pointer enters a card, tile, button or menu link, and again only after the pointer has left and come back; it never restarts itself while the pointer rests, not even at the edge of a card or on a fill bar. With Reduce motion on, every value simply appears.
- **A Windows 11 loading screen for Gates.** The Gates dashboard opens on a Windows 11-style loading screen, the app glyph and the spinning dots with "Getting your usage ready" on a soft Fluent surface, that fades into the page in under two seconds. Click or press Esc to skip it. It does not play with Reduce motion on. The window itself opens in the theme's own page colour, so a light Gates window never flashes black first.
- **No empty pages.** Every page draws all its cards at once, with placeholders in the theme's own style (Nostromo's dim cursors, Night City's scrambling glyphs, Gates' shimmering skeletons), and the numbers and charts animate in as the data arrives. A page you have already seen shows its last numbers straight away while it refreshes.

### Changed
- Every cost figure is labelled **API-equivalent at list prices**. It is what the same tokens would cost at API prices, never a bill. Only usage credits are real money.
- Days, months and billing cycles follow your **local time**. The session and the week are the real windows the usage API reports (5 hours and 7 days).
- Your v1 settings file loads as it is. The colour you picked in v1 becomes the matching Nostromo phosphor (Default becomes Amber).
- The Tk options panel is replaced by the dashboard. The old stats tab (Nerds Only) lives on as the **Efficiency** page, and an old `#nerds` link or bookmark still opens it.
- The app needs Pillow and pywebview only. The dashboard window uses the Edge WebView2 runtime that ships with Windows 11; without it (or with a runtime that is too old to start), the dashboard opens in your default browser instead of an empty window.
- **A new installer.** Still per-user, with no admin prompt, and it installs over v1 and keeps your settings. It has a **Start with Windows** box (ticked on a first install; an update keeps your choice; the switch in Settings follows Windows' own Startup apps list, so an app turned off there shows as off, and turning it on here turns it on there), offers to download the WebView2 runtime when it is missing, closes a running dashboard, starts the program folder clean so nothing of v1's Tk build is left behind (and stops, leaving your install as it was, when a file in that folder is in use), and asks on uninstall whether to delete your settings, usage history and logs. Version 2 is built and tested on 64-bit Windows 11; Windows 10 has not been tested.
- **Night City's Relic and Mox have new colours.** Relic is cool cyan on near-black with a blue accent, Mox hot pink with cyan accents on deep indigo. Both were re-checked for legibility: body text at least 4.5:1 against its panel, the status colours clearly apart from each other, and the colour for a lost sign-in clearly apart from the text, accent and status colours.
- **Every state looks like itself.** Sign-in lost, offline, rate limited and paused each get their own mark on the taskbar strip and the tray icon in every theme, so a glance tells them apart. The Nostromo tray ring now sits on a dark plate, so it stays readable on a light taskbar.
- **Gates widgets follow the other themes.** The floating widget carries a row for each scoped limit (the Fable row) in every state, so its card grows by a row instead of swapping that row for a one-line summary. The tooltip sits as far above the strip as in the other themes, and the widget's default corner and its screen-edge limit follow the visible card instead of its soft shadow.
- **Gates follows your accent properly.** The glow behind the page uses your accent, and a fixed accent (Teal, Rose and the rest) now colours the usage bars, chart marks, chips and dots, not only the Windows accent. The theme picker shows exactly the seven accents, the plan line reads "Plan: Max 5x", and Top sessions gives folder names the width they need.
- **The Limits forecast uses your real rate.** For the week and for each scoped limit, the forecast line runs on your average rate so far, marks the time it crosses 100% (or runs to the reset if it stays below), and agrees with "Projected end" on the card.
- **Smaller dashboard fixes.** The two context figures on Efficiency say which counter each comes from, so an average size before compacting no longer looks larger than the largest context without explanation. The supporters on About are headed "Thank You" in every theme. Quiet hours show the whole time, AM or PM included, in 12-hour locales. A settings card that is switched off (Alerts, for example) keeps its descriptions readable; only its controls look disabled.

### Fixed
- **Totals were several times too high.** Claude Code repeats a response's usage on every content-block line of a transcript, and v1 added every line up. Each request is now counted once. How far off v1 was depends on how much your sessions use tools: on a tool-heavy history, v1's request and token totals came out about 5 times too high.
- **Prices were out of date.** v1 priced from a short table of old models and used Sonnet rates for any model it did not know. The bundled table now covers the Fable, Mythos, Opus, Sonnet and Haiku generations back to Claude 3, with 5-minute and 1-hour cache writes, per-model cache reads (Fable 5.1 and Mythos 5.1 at 0.025 times the input price, Opus 5.5 and Sonnet 5.5 at 0.05), long-context rates and fast mode. A model with no price is listed as unpriced instead of being guessed.
- **No more `claude -p .`.** v1 ran that command to refresh an expired sign-in, which is a real prompt sent to Claude. The monitor now never runs `claude` and never sends a model request. When the sign-in has expired it says so ("login expired, open Claude Code") and picks up the new one as soon as Claude Code writes it.
- **Windows follow your clock.** v1 cut "today" and its 5-hour "session" on the UTC clock, so numbers rolled over at odd hours. Days and months now start at local midnight, a billing cycle starts on your billing day, and the session and the week are the usage API's own windows.
- **A sturdier data layer.** A damaged `settings.json` is set aside as `settings.json.bad` instead of resetting the app, settings are saved atomically, and a settings file that is merely locked is never overwritten. Transcript lines the parser cannot read are skipped, transcripts under very long folder paths (260 characters and more, such as subagent files in deep project folders) are read like any other, a file that is listed but cannot be opened is reported in the log instead of being skipped without a word, and a sign-in file that is half written is ignored until it settles. The usage API is retried with a growing delay when it is busy or unreachable, and a rate limit's Retry-After is honoured.
- **Windows details.** The screensaver check no longer writes past its buffer. A locked screen is detected on newer Windows 11 builds, where the old check missed it. The tray, the widgets and the dashboard each run on the one thread that owns them, instead of v1's Tk calls from the tray and worker threads.

### Removed
- The Tk widgets and options panel, and the `pystray` tray icon, replaced by the native widgets, the native tray icon and the dashboard.
- The call to the `claude` command (see Fixed).

### Security
- The sign-in token is read from Claude Code's own file and sent only to the usage API. It is never logged, stored or written anywhere, and a redirect never gets to carry it.
- The installer's one optional download, Microsoft's WebView2 runtime installer, is run only after Windows confirms that Microsoft Corporation signed it.
- The dashboard talks to the monitor over a local-only server (127.0.0.1, a random port and a per-run token), so nothing is exposed to your network. The page itself is served only to the window that was opened with that run's key (a bare request to the server's address gets a 401), and the window's script bridge offers the dashboard's named functions and nothing else, not the window's own internals.
- **Checked updates.** The silent update only downloads an installer from this project's own GitHub release, over https, and checks it against the SHA-256 checksum GitHub lists for that file before running it. That shows the file is the one GitHub lists for the release, not who published it (the installer is not code-signed). If the link or the checksum is not right, or the release lists none, nothing is run and the release page opens in your browser instead. What the update check reports is shown (in the notification, the menu and the banner) only when the version is a plain version number and the release page a github.com link.

## [1.1.5] — 2026-07-26

### Fixed
- **"Failed to load Python DLL" on launch:** the app is now built as a onedir bundle instead of onefile. Onefile unpacked its bundled DLLs to a temp folder on every launch — a step that raced Windows Defender and intermittently failed right after an install. Onedir installs the files once (no per-launch extraction), which removes the race and starts a little faster. This is the real fix for the launch error that v1.1.3–1.1.4 were chasing.

## [1.1.4] — 2026-07-26

### Fixed
- **"Failed to load Python DLL" on launch:** disabled UPX compression in the build. The release runner was UPX-packing the executable, which tripped Windows Defender into intermittently blocking the packed Python DLL from loading right after install. The download is a few MB larger now, but the app launches reliably.

## [1.1.3] — 2026-07-26

### Fixed
- **Self-update relaunch:** after a silent update the app now waits for the new install to fully settle before relaunching, fixing an intermittent *"Failed to load Python DLL"* error when it restarted itself too quickly. The update itself always applied correctly — only the automatic restart was affected.

## [1.1.2] — 2026-07-26

### Added
- **Bug-report template:** the issue tracker now has a pre-filled **bug** form (and a feature-request form), and the in-app **Report a Bug** links open it directly with the `bug` label already applied — no more blank issue.

## [1.1.1] — 2026-07-26

### Added
- **Update on startup:** the monitor checks GitHub for a newer release when it launches and, when one exists, shows a subtle **⬆ Update** item in the tray menu and an **Update & restart** button in **Settings → Updates**. One click downloads the new installer, applies it silently (no UAC — it's a per-user install), and relaunches. The check runs on a background thread, fails silent when offline, honours a per-version **skip**, and can be turned off (**Settings → Updates → Auto-check**).

### Changed
- The in-app version now reads from the bundled `VERSION` file, so it can't drift from the release that CI ships.

## [1.1.0] — 2026-07-26

### Added
- A **"Report a bug"** link — in the tray right-click menu and in **Settings → About** — that opens the GitHub issue tracker.
- **Automated releases:** bumping `VERSION` now builds the installer and publishes it here automatically.

## [1.0.0] — 2026-04-03

- Initial release: system-tray usage monitor with SESSION / WEEKLY bars, floating + taskbar widgets, colour themes, and a stats ("Nerds Only") panel.

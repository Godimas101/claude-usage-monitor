<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=slice&height=180&color=0:140B03,45:F59E0B,100:F97316&text=Claude%20Usage%20Monitor&fontColor=ffffff&fontSize=34&fontAlign=69&fontAlignY=26&rotate=11&desc=Your%20Claude%20Code%20limits%2C%20always%20in%20view&descAlign=60&descAlignY=45&descSize=18" alt="Claude Usage Monitor" />
</p>

<p align="center">
  <a href="https://github.com/Godimas101/claude-usage-monitor/releases/latest"><img src="https://img.shields.io/github/v/release/Godimas101/claude-usage-monitor?style=flat-square&color=F59E0B&label=release" alt="Latest release" /></a>
  <img src="https://img.shields.io/badge/platform-Windows%2011-8b949e?style=flat-square" alt="Windows 11" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F97316?style=flat-square" alt="MIT license" /></a>
  <a href="https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug"><img src="https://img.shields.io/badge/report-a%20bug-b96f22?style=flat-square&logo=github&logoColor=white" alt="Report a bug" /></a>
</p>

> **"Never be surprised by a rate limit again — unless you deserve it."**

A free Windows tray utility that keeps your **Claude Code plan usage** where you can see it: a floating widget, a strip beside the clock, a tray icon and a full dashboard. It asks Anthropic's usage API for your limits (with the sign-in Claude Code already has), reads Claude Code's own transcripts to show what your work would cost at API list prices, and never sends a single prompt to Claude.

<p align="center">
  <img src="docs/images/hero.png" width="880" alt="A mock-up Windows desktop: the Nostromo dashboard, the floating widget in Night City, Gates, Starbase and Overseer, and the taskbar strip next to the tray icon" />
</p>

## 🚀 Quick Start

1. **Download** the latest installer from the [**Releases page**](https://github.com/Godimas101/claude-usage-monitor/releases/latest) (`ClaudeUsageMonitorSetup-v….exe`). No Python needed.
2. **Run it.** It installs for your user only, so there is no admin prompt, and it has a **Start with Windows** box if you want the monitor at every sign-in.
3. **Have Claude Code installed and signed in.** That sign-in is where your limits come from. The widgets appear next to the tray as soon as the app starts. Only use Claude on the web or in the app? [Sign in to Claude Code](#-using-claude-on-the-web-or-in-the-app).
4. **Click the tray icon** (or double-click the floating widget) to open the dashboard.

## ✨ Features

| | What you get |
|---|---|
| 🪟 | **Three ways to glance:** a floating widget you can drag anywhere, a strip that sits beside the clock, and a tray icon that shows your session usage. Hover for the exact numbers. |
| 📈 | **Every limit that applies to you:** the 5-hour session, the 7-day week, and per-model weekly limits such as Fable, each with its reset time and a pace line (usage against time). |
| 🔮 | **Forecasts:** when you would hit the session limit at this rate, where the week is heading, and what a day's budget is. |
| 💸 | **API-equivalent cost at list prices**, and how many times over your plan has paid for itself. Never confused with a bill. |
| 🧠 | **Efficiency:** cache hit rate, thinking share, context size, tool use, commits, pushes and pull requests, straight from your own transcripts. |
| 🗓️ | **History that lasts:** a year of use as a heatmap, streaks, an all-time token odometer and CSV or JSON export. It outlives Claude Code's transcript cleanup. |
| 🔔 | **Alerts** as Windows notifications at the levels you choose (80, 90 and 100% by default), when a limit resets, and when usage credits start being used. Quiet hours included. |
| 🎨 | **Five themes**, switched live: Nostromo, Night City, Gates, Starbase and Overseer, each with motion of its own. |
| 🌍 | **Four languages:** English, French, Spanish and Turkish, following Windows or [your own choice](#-languages). |
| 🤖 | **Claude can check it too:** an MCP tool, `get_plan_usage`, and optional Claude Code hooks let a long run see how much of the plan is left. The usage guard tells working sessions when usage reaches a cap you set, so they can wrap up, and wakes the ones that wait when the limits allow work again. It pauses nothing. [Set it up](docs/AGENT_HOOK.md). |
| 🔒 | **All local.** No account, no telemetry, no server of ours. The only network calls are listed [below](#-privacy). |
| 😴 | **Polite:** it pauses while your screen is locked (unless a Claude session asked for the usage in the last hour), hides the strip while a fullscreen app runs, and only redraws when something changes. **Reduce motion** stops every animation, and the dashboard and the widgets' pointer response also follow Windows' own animation setting. |

## 🎨 Themes

Pick one in **Settings → Theme**. It changes everywhere at once (widgets, tooltip, tray icon and dashboard), with no restart. Each theme has its own look and its own voice; the numbers are the same.

Several themes pay homage to games, films, TV shows and other software. This project is not affiliated with, endorsed by or sponsored by the owners of any of the brands or works they draw on.

### Nostromo (the default)

Amber P3 phosphor on CRT black: segmented pip bars, chamfered panels, scanlines and glow, and a short typed boot log when the dashboard opens (a click skips it). Pages print themselves in: the numbers are typed out behind a block cursor and the pips light cell by cell. It is the only theme whose widgets blink (the little "alive" mark). Six phosphors: **Ray Tube** (amber, the default), **Terminal** (green), **Static** (white), **Alert** (red), **Cryo** (blue) and **Plasma** (purple).

<p align="center">
  <img src="docs/images/theme-nostromo.png" width="880" alt="Nostromo: the floating widget, its hover tooltip, the tray icon in four states and the taskbar strip" />
</p>
<p align="center">
  <img src="docs/images/dashboard-nostromo-overview.png" width="880" alt="The Nostromo dashboard overview page" />
</p>

<details>
<summary>More Nostromo: widget states, all six phosphors and every dashboard page</summary>

<p align="center"><img src="docs/images/states-nostromo.png" width="640" alt="Nostromo floating widget when normal, in warning, critical and signed out" /></p>
<p align="center"><img src="docs/images/variants-nostromo.png" width="880" alt="The six Nostromo phosphors: Ray Tube (amber, the default), Terminal (green), Static (white), Alert (red), Cryo (blue) and Plasma (purple)" /></p>
<p align="center"><img src="docs/images/dashboard-nostromo-limits.png" width="880" alt="Nostromo, Limits page" /></p>
<p align="center"><img src="docs/images/dashboard-nostromo-cost.png" width="880" alt="Nostromo, Cost and value page" /></p>
<p align="center"><img src="docs/images/dashboard-nostromo-efficiency.png" width="880" alt="Nostromo, Efficiency page" /></p>
<p align="center"><img src="docs/images/dashboard-nostromo-history.png" width="880" alt="Nostromo, History page" /></p>
<p align="center"><img src="docs/images/dashboard-nostromo-settings.png" width="880" alt="Nostromo, Settings page: the Usage guard card" /></p>

</details>

### Night City

Chamfered frames, red line art and cyan RAM cells, numbers that decode and lock in as a page opens, a jack-in boot sequence (once per session, a click skips it) and a one-shot RGB glitch on the dashboard's numbers when fresh data changes them. The tray icon is a RAM meter. Dark only. Four colourways: **Blackwall** (default), **Relic**, **Edgerun** (yellow plates) and **Mox** (pink).

<p align="center">
  <img src="docs/images/theme-night-city.png" width="880" alt="Night City: the floating widget, its hover tooltip, the RAM-meter tray icon in four states and the taskbar strip" />
</p>
<p align="center">
  <img src="docs/images/dashboard-night-city-overview.png" width="880" alt="The Night City dashboard overview page" />
</p>

<details>
<summary>More Night City: widget states, all four colourways and every dashboard page</summary>

<p align="center"><img src="docs/images/states-night-city.png" width="640" alt="Night City floating widget when normal, in warning, critical and signed out" /></p>
<p align="center"><img src="docs/images/variants-night-city.png" width="640" alt="The four Night City colourways" /></p>
<p align="center"><img src="docs/images/dashboard-night-city-limits.png" width="880" alt="Night City, Limits page" /></p>
<p align="center"><img src="docs/images/dashboard-night-city-cost.png" width="880" alt="Night City, Cost and value page" /></p>
<p align="center"><img src="docs/images/dashboard-night-city-efficiency.png" width="880" alt="Night City, Efficiency page" /></p>
<p align="center"><img src="docs/images/dashboard-night-city-history.png" width="880" alt="Night City, History page" /></p>
<p align="center"><img src="docs/images/dashboard-night-city-settings.png" width="880" alt="Night City, Settings page: the Usage guard card" /></p>

</details>

### Gates

Native Windows 11 Fluent surfaces: rounded cards, a thin time rail above every usage bar and one lamp for the link. It follows your **Windows accent colour** by default (or pick Blue, Teal, Purple, Rose, Orange or Green) and your **light or dark** mode, or you can fix either in Settings. It uses the fonts Windows already has. Its widgets never blink or glow. The dashboard opens on a Windows 11-style loading screen (a click skips it), and its pages fade and rise, its numbers roll up and its bars fill on Fluent's easing curve. A Windows accent too close to a status colour (red, yellow, green or grey) is kept for the window's chrome, and normal usage is drawn in Windows' default blue instead.

<p align="center">
  <img src="docs/images/theme-gates.png" width="880" alt="Gates in dark mode: the floating widget, its hover tooltip, the ring tray icon in four states and the taskbar strip" />
</p>
<p align="center">
  <img src="docs/images/dashboard-gates-overview.png" width="880" alt="The Gates dashboard overview page in dark mode" />
</p>

<details>
<summary>More Gates: light mode, accents, widget states and every dashboard page</summary>

<p align="center"><img src="docs/images/theme-gates-light.png" width="880" alt="Gates in light mode: the floating widget, its hover tooltip, the tray icon and the taskbar strip on a light taskbar" /></p>
<p align="center"><img src="docs/images/dashboard-gates-light-overview.png" width="880" alt="The Gates dashboard overview page in light mode" /></p>
<p align="center"><img src="docs/images/states-gates.png" width="640" alt="Gates floating widget when normal, in warning, critical and signed out" /></p>
<p align="center"><img src="docs/images/variants-gates.png" width="880" alt="Four of the seven Gates accents (system, teal, rose and green) in dark and light mode" /></p>
<p align="center"><img src="docs/images/dashboard-gates-limits.png" width="880" alt="Gates, Limits page" /></p>
<p align="center"><img src="docs/images/dashboard-gates-cost.png" width="880" alt="Gates, Cost and value page" /></p>
<p align="center"><img src="docs/images/dashboard-gates-efficiency.png" width="880" alt="Gates, Efficiency page" /></p>
<p align="center"><img src="docs/images/dashboard-gates-history.png" width="880" alt="Gates, History page" /></p>
<p align="center"><img src="docs/images/dashboard-gates-settings.png" width="880" alt="Gates, Settings page: the Usage guard card" /></p>

</details>

### Starbase

An original design inspired by the control panels of science-fiction starships. Each of its four variants is a console of its own, with its own shapes, typeface and words: **Federation** (the default) is rounded colour blocks with black lettering, **Empire** red angled frames over a copper lattice with gauges made of triangles, **Republic** cyan keystone frames and slanted keys with pink for what is live, and **Dominion** notched black screens on a violet wall with gauges that grow out of a mint spine. The numbers are the same in all four. A state is always a word and a shape as well as a colour, and nothing blinks. The dashboard opens with a short flight over a starfield (a click skips it), and each variant brings its pages in its own way: Federation's panels light up, Empire's switch on in hard steps, Republic's are drawn in along their slant and Dominion's open out from the spine. Dark only.

<p align="center">
  <img src="docs/images/theme-starbase.png" width="880" alt="Starbase in Federation, the default: the floating widget, its hover tooltip, the tray icon in four states and the taskbar strip" />
</p>
<p align="center">
  <img src="docs/images/dashboard-starbase-overview.png" width="880" alt="The Starbase dashboard overview page in Federation" />
</p>

<details>
<summary>More Starbase: widget states, all four variants and every dashboard page</summary>

<p align="center"><img src="docs/images/states-starbase.png" width="640" alt="Starbase floating widget in Federation when normal, in warning, critical and signed out" /></p>
<p align="center"><img src="docs/images/variants-starbase.png" width="640" alt="The four Starbase variants: Federation (the default), Empire, Republic and Dominion" /></p>
<p align="center"><img src="docs/images/theme-starbase-empire.png" width="880" alt="Starbase in Empire: the floating widget, its hover tooltip, the tray icon in four states and the taskbar strip" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-empire-overview.png" width="880" alt="The Starbase dashboard overview page in Empire" /></p>
<p align="center"><img src="docs/images/theme-starbase-republic.png" width="880" alt="Starbase in Republic: the floating widget, its hover tooltip, the tray icon in four states and the taskbar strip" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-republic-overview.png" width="880" alt="The Starbase dashboard overview page in Republic" /></p>
<p align="center"><img src="docs/images/theme-starbase-dominion.png" width="880" alt="Starbase in Dominion: the floating widget, its hover tooltip, the tray icon in four states and the taskbar strip" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-dominion-overview.png" width="880" alt="The Starbase dashboard overview page in Dominion" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-limits.png" width="880" alt="Starbase, Limits page" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-cost.png" width="880" alt="Starbase, Cost and value page" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-efficiency.png" width="880" alt="Starbase, Efficiency page" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-history.png" width="880" alt="Starbase, History page" /></p>
<p align="center"><img src="docs/images/dashboard-starbase-settings.png" width="880" alt="Starbase, Settings page: the Usage guard card" /></p>

</details>

### Overseer

An original design inspired by retro computers worn on the wrist. The widget, the strip, the hover tooltip and the dashboard share one weathered grey metal case, with labels printed on the metal and the readings on textured screens set into it. The screens come in five colours, and the metal stays grey: **Boy** (amber, the default), **Pip** (green), **Rocket** (red), **Hot Rod** (pink) and **Tesla** (blue). On the widget, a needle gauge shows your highest limit and a small lamp shows the link. A thumbs-up says every limit is normal, an orange plate with a triangle is a warning, and a yellow plate with a radiation symbol means critical in all five colours. The tray icon is a lightning bolt that fills with your session usage. Nothing blinks. The dashboard opens with a short hacking puzzle that solves itself: three guesses at an access code hidden in a screen of symbols (a click skips it). Then its pages fade in, their bars fill, and the needles in the header rise to your readings. Dark only.

<p align="center">
  <img src="docs/images/theme-overseer.webp" width="880" alt="Overseer in amber, the default: the floating widget, its hover tooltip, the lightning-bolt tray icon in four states and the taskbar strip" />
</p>
<p align="center">
  <img src="docs/images/dashboard-overseer-overview.webp" width="880" alt="The Overseer dashboard overview page in amber" />
</p>

<details>
<summary>More Overseer: widget states, all five colours and every dashboard page</summary>

<p align="center"><img src="docs/images/states-overseer.webp" width="640" alt="Overseer floating widget in amber when normal, in warning, critical and signed out" /></p>
<p align="center"><img src="docs/images/variants-overseer.webp" width="880" alt="Overseer in its five colours: amber (the default), green, red, pink and blue" /></p>
<p align="center"><img src="docs/images/dashboard-overseer-limits.webp" width="880" alt="Overseer, Limits page" /></p>
<p align="center"><img src="docs/images/dashboard-overseer-cost.webp" width="880" alt="Overseer, Cost and value page" /></p>
<p align="center"><img src="docs/images/dashboard-overseer-efficiency.webp" width="880" alt="Overseer, Efficiency page" /></p>
<p align="center"><img src="docs/images/dashboard-overseer-history.webp" width="880" alt="Overseer, History page" /></p>
<p align="center"><img src="docs/images/dashboard-overseer-settings.webp" width="880" alt="Overseer, Settings page: the Usage guard card" /></p>

</details>

> The images are composites: invented demo data, with the widgets and dashboard rendered by the real app, placed on a mock-up desktop. The pictures of single dashboard pages are plain captures of the dashboard.

## 🪟 Widgets

| Widget | What it does |
|---|---|
| **Floating widget** | Always on top, never steals focus and has no taskbar button. Drag it anywhere; it remembers its spot (the first time, it sits in the bottom-right corner above the tray). **Double-click** opens the dashboard, **right-click** opens the menu. Optional: transparent background, text effects, and **hide in fullscreen**. |
| **Taskbar strip** | A compact `5H` and `7D` readout as tall as your taskbar, just left of the notification area. Click opens the dashboard, right-click opens the menu. Windows 11's taskbar cannot host real deskbands without extra tools, so the strip is a small window inside the taskbar itself (a child window of it), kept in place every 3 seconds and raised among the taskbar's own parts every half second. That way Start, Search and the tray flyouts no longer cover it, it stays in sight while you peek at a window from its taskbar preview, and nothing else needs installing. If Windows refuses that, the strip floats over the taskbar instead. It needs a horizontal taskbar that does not auto-hide, and it steps aside while a fullscreen app is in front. |
| **Tray icon** | Draws your session usage. **Click** opens the dashboard; **right-click** gives the menu: open the dashboard, show or hide each widget, switch the usage guard on or off (and **Resume waiting sessions** while Claude sessions wait on it), refresh now, report a bug, update, exit. Launching the app a second time just opens the dashboard too. |
| **Hover tooltip** | Rest the pointer on a widget for about 0.4 seconds to see the exact percentages, reset times and pace for every limit. The widget answers the pointer too, in its theme's own way: Nostromo and Starbase brighten, as do Overseer's screens, Night City glitches once, Gates lifts a little. **Reduce motion** and Windows' animation setting turn that off. |

Each usage bar comes with a thin **time line**: how much of that window has already passed. A bar ahead of its line means you are using the window faster than an even pace. The pace verdict is **on pace** while usage is within 10 points of the clock, **ahead** when it leads by more than that, and **behind** (some themes say *under pace*) when it trails by more. Bars turn to *warning* at 75% and *critical* at 90%, unless the usage API reports its own severity. A scoped limit (such as Fable) gets its own row once it is in use, and **Scoped rows** in Settings can force it on or off. (The floating widget grows by a row for each scoped limit it shows.) The strip and the tray icon mark every state apart: sign-in lost, offline, rate limited and paused each get a mark of their own in every theme.

With the usage guard on, the floating widget shows a quiet mark while it is armed. While it holds, the floating widget shows the time left and the strip a small mark, the hover card and the tray tooltip say when work can resume, and on the dashboard the card of each limit it holds on names the cap it reached.

**Screen lock.** While your workstation is locked or a screensaver runs, the monitor stops asking the API (the status reads **PAUSED**), and a locked screen stops the animations too. When you come back it refreshes at once. The exception: if a Claude session asked for the usage in the last hour, the monitor keeps asking, so unattended runs see fresh numbers.

## 🖥️ Dashboard

Open it from the tray icon, a widget click, or by starting the app again. It is a separate window that only runs while it is open. Every setting applies the moment you change it.

| Page | What you will find |
|---|---|
| **Overview** | The session, weekly and first scoped limit with reset times, pace and forecast; this cycle's API-equivalent cost and the plan multiple with a 30-day chart; cache and thinking; model mix; where the week went; burn rate in tokens per minute. |
| **Limits** | Every limit window on its own card: where it is, a chart of the readings with the even-pace line and a forecast, time left, budget per day and the projected end. Also your usage credits (real money) and the weekly split by surface. |
| **Cost & value** | How many times over your plan has paid for itself, month by month; cost for the session, today, 7 days, the month, your billing cycle and all time; breakdowns by model, by folder (the repository the work happened in) and by launch folder; main threads against subagents; Haiku share; fast mode; your priciest sessions this week. |
| **Efficiency** | Cache hit rate and what caching saved, thinking share, context size (average, median, p95), compactions, built-in and MCP tool use and error rate, lines changed, files created, commits, pushes, pull requests, cost per PR, effort mix, exact token counts and data health. Hover a figure to see what it means. |
| **History** | The all-time token odometer with some fun comparisons, a calendar of every day for a year, an hour-by-weekday heatmap, streaks and records, and **Export** of your daily totals as CSV or JSON. |
| **Settings** | Theme, accent and mode; widgets and display; the language; how often to fetch (1 to 60 minutes); billing day; plan price override; alerts; the usage guard and its one-click setup; start with Windows; updates. |

There is also an **About** page with the version, credits and links. An older `#nerds` link or bookmark (the page's old name) still opens Efficiency. Every page draws all its cards at once, with placeholders in the theme's own style, and the numbers arrive into them; a page you have already seen shows its last numbers straight away while it refreshes.

## 🌍 Languages

The app speaks **English, French, Spanish and Turkish**: the widgets, the tray, the notifications, the dashboard, and Setup and the uninstaller. It follows your Windows display language when that is one of the four, and speaks English otherwise.

To pick another, go to **Settings → Widgets & display → Language** and press **Apply**. The dashboard opens again in that language and asks whether to keep it. Without an answer within 15 seconds it goes back, so a language you can't read never locks you in.

In French, Spanish and Turkish, numbers, dates and money follow your Windows regional format when it is of the same language, and times follow Windows' 12- or 24-hour clock. English keeps US formats.

The French, Spanish and Turkish texts are first drafts, and they get better from what people tell us. If something reads wrong, [tell us](https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug): say which language, what it says and what it should say. The README, the logs and what the app tells Claude Code stay in English.

## 🤖 For Claude sessions

Long runs, such as multi-agent workflows, can burn through a session or a week before anyone
notices. The monitor shares what it knows with Claude Code, read-only and with no model request of
its own (a hook line adds about 100 tokens to the conversation, a tool call a few hundred):

- **`get_plan_usage`**, an MCP tool Claude can call between steps. It returns each limit's
  percent, reset time and pace, the projected time to the limit and the burn rate.
- **`--hook`** adds a one-line summary to Claude's context at session start, and when a limit
  passes a threshold.
- **The usage guard** tells working sessions to wrap up when usage reaches a cap you set, wakes a
  conversation that waits for its workflow to tell it too, and wakes any session that waits (with
  `--wait`, a background command the notice offers) once every watched limit is under its cap again. Nothing is blocked. Switch it on in Settings → Usage guard or from the
  tray menu, then press **Install** on the same card once: it adds the hooks and the MCP tool to
  Claude Code.
- **`--gate`** refuses new agents and workflows once a limit reaches a cap you choose.
- **`--status --json`** prints the same reading for your own scripts.

The setup, the settings snippet and the fields are in [docs/AGENT_HOOK.md](docs/AGENT_HOOK.md). The
hooks need Claude Code 2.1.287 or newer. Only the usage guard's **Install** and **Remove**, and the uninstaller, change
anything of Claude Code's: its settings file (after a backup beside it) and its MCP tool list.

## 📡 Data Sources

| Data | Where it comes from |
|---|---|
| **Limits and usage credits** | Anthropic's usage API, `https://api.anthropic.com/api/oauth/usage`: the session (5 h) and weekly (7 d) limits, scoped weekly limits such as **Fable** (with their share of the weekly allowance), the weekly split by surface and your usage credits. It is called with the sign-in Claude Code already saved in `~/.claude/.credentials.json`. The monitor only reads that file and never writes it. |
| **Plan name and price** | The same sign-in file. Pro is $20, Max 5x is $100 and Max 20x is $200 a month. Another plan? Type its price in Settings. |
| **Requests, tokens, tools and sessions** | Claude Code's local transcripts, `~/.claude/projects/**/*.jsonl` (and `~/.config/claude/projects`, or wherever `CLAUDE_CONFIG_DIR` points). **Each request is counted once** (per message ID and request ID), because Claude Code repeats a response's usage on every content-block line. Code changes and git activity come from the same files. |
| **History** | A local SQLite database, `usage.db`, that remembers every request the transcripts showed, so it survives Claude Code cleaning up old transcripts. |
| **Prices** | A price table bundled with the app (`pricing.json`, list prices in US dollars per million tokens). |

The monitor never signs in for you and never sends a model request. The only times it runs `claude` are the usage
guard's one-click setup in Settings and the uninstaller, which does what **Remove** does: while the card is open it checks Claude Code's version and MCP entry
(`claude --version`, `claude mcp get`) at most every 10 minutes, and it adds or removes the entry when you click
**Install** or **Remove**. Those two buttons also edit Claude Code's settings file (`%USERPROFILE%\.claude\settings.json`,
or the one in `CLAUDE_CONFIG_DIR`): Install adds the monitor's three hooks and Remove takes them out, after a backup
beside it.

## 💵 What "API-equivalent at list prices" means

On a Pro or Max plan you pay a flat monthly price, and what you run out of is *limits*. The cost figures in the dashboard are something else: for every request in your transcripts, the monitor multiplies the tokens (fresh input, output, cache reads, and 5-minute and 1-hour cache writes) by that model's **list price per million tokens**. That is what the same work would have cost on the pay-as-you-go API.

It is a yardstick, good for "how many times over has my plan paid for itself?" and for comparing models, folders and days. It is **not a bill**, not what you owe Anthropic, and it can be many times your plan price.

Real money is only two things: your plan's monthly price, and **usage credits** if you have switched them on. The usage API reports the credits, and the dashboard shows them on their own "real money" card, never added to the API-equivalent figures. A model that is missing from the price table is listed as *not priced* and left out of the cost, instead of being priced as something else.

## 🔒 Privacy

Everything stays on your PC. There is no account, no telemetry and no server of ours.

- **What it reads:** your Claude Code transcripts and sign-in file, and Claude Code's settings file while the usage guard's card is open (only its **Install** and **Remove** buttons and the uninstaller change it). To group the Cost page by repository, it also looks for a `.git` entry in each session's working folder and the folders above it (when that entry is a file, as in a linked worktree or a submodule, it reads only its first line, the `gitdir:` pointer). It never prints, logs or stores message text, prompts, tool inputs or outputs, or file contents, and never stores your token.
- **What it keeps** in `usage.db`, on your PC only: IDs, model names, token counts, timestamps, each session's folder and git branch, the session titles Claude Code gives them, tool names, lines added and removed, pull-request links, and whether a shell command ran `git commit`, `git push` or `gh pr create` (never the command itself). It also keeps the full path of each transcript file it has read (your Windows user name is in those paths), 180 days of your limit readings, and the newest usage-API response, including your credit balance when usage credits are on. **Do not attach `usage.db` to a bug report:** it holds your folder names, session titles and those paths. If you need to share numbers, use **Export** on the History page (CSV or JSON, daily totals only). Beside it, `state.json` holds the latest limits, pace and burn rate for Claude sessions (never the token), and `agent-demand`, `hook-seen.json`, `waiting\` (a session ID and folder for each running wait), `resume-now`, `wait-released` and `agent.log` support the [Claude session tools](docs/AGENT_HOOK.md#privacy).
- **What leaves your PC:** only these requests, and they carry no prompts, no code and no usage numbers.

| When | To | What |
|---|---|---|
| Every fetch (15 minutes by default, about a minute after a limit's window resets, when the sign-in file changes, or when you press Refresh) | `api.anthropic.com` | The usage request, with your Claude Code sign-in token. The token goes nowhere else, and a redirect never gets to carry it. |
| At start-up, every six hours after that, and on **Check for updates now** (switch it off in Settings → System) | `api.github.com` | An anonymous request for this repository's latest release. |
| Only when you click **Install update** | `github.com` and GitHub's download servers | The download of the installer. |
| Only when you open the **About** page | `raw.githubusercontent.com` | An anonymous request for the supporters list, cached for an hour. |
| Only when a Claude session asks (the MCP tool, `--status`, the gate, the hook at session start, or a session waiting on the usage guard) and the monitor has no current reading (it is closed, or an older version runs) | `api.anthropic.com` | The same usage request, one reader at a time, and shared for two minutes. A waiting session asks at most every 15 minutes. While the app runs, sessions read its last reading instead. |

The **installer** (not the app) has one more optional download: Microsoft's small WebView2 runtime installer, from `go.microsoft.com`, and only if you accept its offer. It is run only after Windows confirms that Microsoft Corporation signed it. Prices ship inside the app, so there is no price download. The dashboard is served by a tiny local web server on `127.0.0.1` (a random port and a per-run token), so nothing listens on your network, and the page loads no outside fonts or scripts.

## 📦 Installation

**Install:** download the installer from the [latest release](https://github.com/Godimas101/claude-usage-monitor/releases/latest) and run it. The app goes to `%LOCALAPPDATA%\ClaudeUsageMonitor` and a Start menu entry is added. The **Start with Windows** box is ticked on a first install, and you can change it any time in Settings → System. If the monitor is running, the installer closes it for you and starts it again when it's done. Claude Code can stay open. The installer, run by hand or as an update, ends what Claude Code started from the monitor's folder: the MCP tool, the hooks and any usage-guard wait. A session starts the tool again the next time it uses it; if one does not, type `/mcp` there. If the WebView2 runtime is missing, it offers to download Microsoft's small installer for it; say no and the dashboard opens in your browser instead.

**Update:** the monitor looks for a newer release when it starts and again every six hours while it runs (switch that off in Settings → System). A release it finds is announced once with a Windows notification (click it to open the dashboard) and then stays on offer in three places: **Update to vX** in the tray menu, a banner at the top of every dashboard page but Settings with **Update now**, **Release notes** and **Skip this version**, and **Install update** in Settings → System. A version you skip is never announced, nothing is announced while the check is off, and the notification waits for a moment you can see it: not while the PC is locked, a fullscreen app is in front or your quiet hours are on. Installing downloads the installer from this project's GitHub release, checks it against the SHA-256 checksum GitHub lists for that file, runs it silently and relaunches the app. Settings → System and the banner show the download, the check and the restart as they go, and say so if the download stalls or fails. If the link or the checksum is not right, or the release has none, nothing is run and the release page opens in your browser instead. The check shows that the file is the one GitHub lists for the release; it does not prove who published it, and the installer is not code-signed. You can also just run the newer installer over the old one. Your settings, history and Start with Windows choice are kept, and v1 users keep their settings too (the colour you picked in v1 becomes the matching Nostromo phosphor; Cyan becomes Cryo and Orange becomes Ray Tube).

**Uninstall:** Settings → Apps → Installed apps → Claude Usage Monitor → Uninstall. It takes the usage guard's hooks and the MCP tool out of Claude Code, and says if it could not. It asks whether to delete your settings, usage history and logs in `%APPDATA%\ClaudeUsageMonitor`. They stay unless you say yes (a silent uninstall never deletes them). It leaves a `--gate` hook alone, and tells you, so delete that one by hand. Hooks that start another copy of the monitor on this PC stay.

**From source:**

```
pip install -r requirements.txt
pythonw main.py
```

Use `python main.py` instead if you want a console that shows errors (Ctrl+C quits). To try a build next to your installed copy without touching it, set `USAGE_MONITOR_DEV_INSTANCE=1` and `USAGE_MONITOR_APPDATA_DIR` to a scratch folder first. Contributors: see [`CONTRIBUTING.md`](CONTRIBUTING.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/UI_ARCHITECTURE.md`](docs/UI_ARCHITECTURE.md); `pip install -r requirements-dev.txt` then `python -m pytest` runs the tests.

## 🔩 Requirements

- Windows 11, 64-bit. Version 2 is built and tested there; Windows 10 has not been tested.
- **Claude Code**, signed in with your Claude account at least once. That is where your limits come from; the Cost, Efficiency and History pages also need you to use it. Only use Claude on the web or in the app? See [below](#-using-claude-on-the-web-or-in-the-app).
- The **Microsoft Edge WebView2 runtime** for the dashboard window. It comes with Windows 11, and the installer offers to download it when it is missing. Without it the dashboard opens in your default browser instead.
- Python 3.10 or newer, only if you run from source

## 🌐 Using Claude on the web or in the app

The 5-hour and weekly limits are shared by claude.ai, the Claude apps and Claude Code, so the monitor is still useful if you never write code. It does need Claude Code's sign-in, though: the monitor gets your limits from Anthropic's usage API with the sign-in that Claude Code saves on your PC, and it reads no other sign-in. Sign in to Claude Code:

1. Open PowerShell: press Start and type **PowerShell**.
2. Install Claude Code with Anthropic's installer: `irm https://claude.ai/install.ps1 | iex`. [Anthropic's setup page](https://code.claude.com/docs/en/setup) has the other ways. If the installer warns that a folder is not in your PATH, carry on: the next step doesn't need it.
3. Start Claude Code with `& "$env:USERPROFILE\.local\bin\claude.exe"`, then sign in with your Claude account in the browser that opens. If you installed it another way, such as WinGet or npm, run `claude` instead. Claude Code needs a paid plan such as Pro or Max; the free plan doesn't include it.
4. In the monitor's dashboard, press **Check again**, or wait for the next fetch.

Why not just `claude`? Anthropic's installer puts Claude Code in that folder but doesn't add the folder to your PATH, the list of folders Windows looks in for programs. So PowerShell says `claude` "is not recognized" until you add it: see [Verify your PATH](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path) on Anthropic's troubleshooting page. An older Claude app can also take over `claude` and open itself instead; updating the app fixes that. The command in step 3 runs Claude Code straight from its folder, so neither gets in the way.

- **What works:** the limits, their pace and forecasts, the alerts and the widgets. The usage guard only reaches Claude Code sessions, so it does nothing for chats on the web or in the app.
- **What stays empty:** Cost & value, Efficiency and History, and on Overview the cost, cache and model cards. They count the work Claude Code records on your PC, and Claude on the web or in an app leaves no records here. The pages say so instead of showing zeros.
- **How long a sign-in lasts:** about 8 hours at a time. Claude Code renews it when you use it, but the monitor never renews it itself. If you don't use Claude Code for that long, the sign-in runs out and the widgets show **STALE** until you start Claude Code again with the command in step 3 (or `claude`, if that starts Claude Code). The monitor then picks up the renewed sign-in by itself.
- **What the monitor won't do:** read the Claude desktop app's sign-in or your browser's claude.ai cookies (a claude.ai session key is a full key to your account), or sign you in itself. Only Claude Code does that: the monitor just reads the sign-in file Claude Code saves, and never writes it.

## 🩺 Troubleshooting

| You see | What is going on | What to do |
|---|---|---|
| **STALE**, with a message to use Claude Code | The sign-in Claude Code saved has expired, or Claude turned it down (HTTP 401). Claude Code renews it only when you use it, so one that is open but idle lets it run out. The monitor never signs in for you. | Send Claude Code a message. It renews the sign-in file, and the monitor picks the change up by itself within a minute. If Claude Code asks you to sign in again, do that. |
| **STALE**, with a message to run `/login` | Claude turned the sign-in down (HTTP 403), so it can't read your plan's usage. Only a new sign-in fixes it. | In Claude Code, run `/login` and sign in again. The monitor picks the new sign-in up by itself within a minute. |
| **NO LOGIN** | There is no Claude sign-in on this PC. | Sign in to Claude Code with your Claude account, even if you use Claude on the web or in the app: [the steps](#-using-claude-on-the-web-or-in-the-app). An API-key-only setup has no plan limits to show. |
| Cost & value, Efficiency and History are empty | There are no Claude Code records on this PC, so there is nothing to count. That is normal if you use Claude on the web or in an app. | Nothing: the limits, pace and alerts work as usual. |
| **OFFLINE** | The usage API could not be reached. Your last numbers stay on screen. | Check your network. It retries after 30 seconds, then waits longer each time, up to 15 minutes. |
| **RATE LIMITED** | The usage API asked for a pause. | It waits as long as the API says (or 1 minute, growing to 15). A longer fetch interval in Settings helps. |
| **PAUSED** | Your screen is locked or a screensaver is running, and no Claude session asked for the usage in the last hour. | Nothing: it refreshes the moment you are back. |
| No taskbar strip | The strip needs a horizontal taskbar that does not auto-hide, and it hides while a fullscreen app is in front. | Use the floating widget, or change the taskbar setting. |
| The floating widget is gone | It was switched off, or hidden by **Hide in fullscreen**. | Tray menu → **Floating widget**. |
| The dashboard opens in my browser | The WebView2 runtime is missing. | Install Microsoft's Evergreen WebView2 runtime, or run the installer again and accept its offer. The dashboard works in your browser meanwhile. |
| "Reading your usage history…" for a while | The first launch reads all your existing transcripts into the database. | Wait. The Data health box in the sidebar shows the progress. A big history takes a minute or so. |
| A model is listed as **not priced** | It is not in the bundled price table yet, so its requests are left out of the cost. | [Report it](https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug) so it can be added. |
| The plan multiple is missing | Your plan is not Pro, Max 5x or Max 20x, so its price is unknown. | Settings → Data & plan → **Plan price override**. |
| Cost looks huge next to my plan | It is API-equivalent, not a bill. | See [above](#-what-api-equivalent-at-list-prices-means). |
| The app is in the wrong language | It follows the first language in Windows' list when it offers it. | **Settings → Widgets & display → Language**, then **Apply**. [More](#-languages). |
| Windows SmartScreen warns about the installer | The installer is not code-signed, so Windows may show a SmartScreen warning. | **More info → Run anyway**, if you downloaded it from the Releases page. |

Logs are in `%APPDATA%\ClaudeUsageMonitor` (`monitor.log`, plus `dashboard.log`, `faults.log` and, for the Claude session tools, `agent.log`). They never contain prompts or tokens. They can contain file paths, so give them a glance before you share them.

<details>
<summary>Where everything lives</summary>

| Path | What |
|---|---|
| `%LOCALAPPDATA%\ClaudeUsageMonitor` | The installed app |
| `%APPDATA%\ClaudeUsageMonitor\settings.json` | Your settings. A damaged file is set aside as `settings.json.bad` and the app starts from defaults. |
| `%APPDATA%\ClaudeUsageMonitor\usage.db` | Your history (SQLite). Close the app and delete it to rebuild it from the transcripts Claude Code still has. It holds folder names, session titles and file paths, so keep it out of bug reports (see [Privacy](#-privacy)). |
| `%APPDATA%\ClaudeUsageMonitor\monitor.log` | The log (it rotates), plus `dashboard.log` and `faults.log` |
| `~\.claude\projects` and `~\.claude\.credentials.json` | Claude Code's transcripts and sign-in. Read only. |
| `~\.claude\settings.json` | Claude Code's settings. Read while the usage guard's card is open, and changed only by its **Install** and **Remove** buttons and the uninstaller, after a backup beside it. |

</details>

## 🐛 Found a bug?

> Found a bug? [File a report on GitHub →](https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug) You can also use **Report a bug** in the tray menu, or the **Issues** link on the About page.

Have an idea? [Request a feature →](https://github.com/Godimas101/claude-usage-monitor/issues/new?template=feature_request.md&labels=enhancement)

## 🙏 Credits

Built by **Chris Carpenter** with **Claude Code**: Claude Opus 5.5, with Sonnet 5.5 and Haiku 5.5 subagents. (Version 1 was built with Claude Sonnet 4.6.)

Fonts, all under the SIL Open Font License 1.1: Michroma, IBM Plex Mono and VT323 (Nostromo); Chakra Petch, Rajdhani and Share Tech Mono (Night City); Antonio, Kufam, Oxanium, Titillium Web, Martian Mono and IBM Plex Mono (Starbase; its Antonio Digits is Antonio's own digits, each set in the width of the widest, so numbers do not shift as they change); Azeret Mono and IBM Plex Sans Condensed (Overseer). Gates uses fonts from your own Windows install (Segoe UI Variable, Segoe Fluent Icons and Cascadia Mono, with Segoe UI and Consolas as fallbacks) and bundles none. Night City draws the Turkish letters Share Tech Mono lacks (ğ, Ğ, ş, Ş and İ) from Consolas in your Windows install; where Consolas is missing, its widgets take them from the bundled IBM Plex Mono. Each licence text sits beside its font in `usage_monitor/webui/fonts`.

The wear on Overseer's metal case is cut from photo sets by ambientCG and Poly Haven, all CC0 (public domain).

Claude and Claude Code belong to Anthropic. This is an independent, unofficial tool.

Standing on the shoulders of these projects:

| Repo | Notes |
|------|-------|
| [CodeZeno/Claude-Code-Usage-Monitor](https://github.com/CodeZeno/Claude-Code-Usage-Monitor) | Rust, Win32 native, true taskbar embedding |
| [Bortlesboat/claude-usage-monitor](https://github.com/Bortlesboat/claude-usage-monitor) | Python, OAuth API + JSONL, advanced stats |
| [Maciek-roboblog/Claude-Code-Usage-Monitor](https://github.com/Maciek-roboblog/Claude-Code-Usage-Monitor) | Python, Rich terminal UI, JSONL only |
| [amnweb/yasb](https://github.com/amnweb/yasb) | Python status bar for Win11; this project's strip started from yasb's topmost-window approach |

## 🧡 Support

This tool is free and always will be. If it saves you from a surprise rate limit, consider supporting on Patreon — it helps keep the mods and tools coming.

[![Support on Patreon](https://raw.githubusercontent.com/Godimas101/personal-projects/main/patreon/images/buttons/patreon-medium.png)](https://patreon.com/Godimas101)

---

*Please poll responsibly.*

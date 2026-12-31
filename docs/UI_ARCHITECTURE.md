# UI Architecture — Claude Usage Monitor v2 (Phase 3)

Companion to [`ARCHITECTURE.md`](ARCHITECTURE.md) (data layer). Stack decision: #15 —
Pillow-drawn widgets on per-pixel-alpha layered windows + a pywebview dashboard.
Spike results: #15 comments.

## Processes and threads

```
ClaudeUsageMonitor (main process)
├─ UI thread (main thread)  Win32 message loop: layered widgets, tray icon, controller window,
│                           menus, timers, session-lock + settings-change notifications
├─ data thread              DataService (Phase 1) → MonitorState
├─ API threads              ThreadingHTTPServer on 127.0.0.1:<random>: webui + JSON API
├─ self-update thread       only while an update runs (update_check.apply_update): download, check,
│                           helper, then the exit; writes update_check.PROGRESS (see "Updates")
└─ dashboard child process  "--dashboard": pywebview (WebView2) window on the local API URL
```

- **No Tk in v2.** The UI thread owns every window. Other threads never touch a window; they
  `PostMessageW(controller_hwnd, WM_APP_*)` and the UI thread pulls the latest value from a
  lock-protected slot. (v1 called Tk from worker and tray threads.)
- The dashboard is a separate process because pywebview must own its process's main thread.
  It costs nothing while closed and a normal browser can load the same URL (Playwright tests).
- Single instance: named mutex `Global\ClaudeUsageMonitor` (unchanged from v1) for the main
  process only. A second launch asks the running instance to open the dashboard
  (`WM_APP_OPEN_DASHBOARD` posted to the controller window found by class name).

## Modules

```
usage_monitor/
  app.py                  MonitorApp: wires settings, DataService, UI host, server; run()/quit()
  i18n.py                 the app's language (#87): detection, the locale, catalogs, plural forms
  formats.py              numbers, percents, money, clocks, weekdays and durations in the locale (#91)
  casing.py               letter case by the language's rules: Turkish's dotted and dotless i (#91)
  cldr.py                 CLDR 47 data for French, Spanish and Turkish, written by tests/cldr_gen.py (#91)
  ui/
    win32.py              typed ctypes bindings (every function has argtypes/restype) + constants
    host.py               UIHost: window classes, controller window, message loop, timers,
                          cross-thread posting, WTS session notifications, TaskbarCreated
    layered.py            LayeredWindow: show(image, x, y), move, hide, destroy, hit-testing,
                          native drag (WM_NCHITTEST → HTCAPTION), click/double-click/right-click,
                          hover (TrackMouseEvent), click-through toggle
    widgets.py            FloatingWidget, TaskbarWidget, Tooltip: layout/position, renderer calls and the
                          pointer response (see "Pointer response")
    tray.py               TrayIcon via Shell_NotifyIconW: icon from renderer, tooltip, left click →
                          dashboard, right click → menu, balloon/toast notifications
    menu.py               native popup menu (TrackPopupMenuEx), shared by tray + widgets
    platform.py           taskbar geometry (primary + secondary), monitors, DPI, fullscreen
                          detection, lock/screensaver, Windows accent colour + light/dark mode
    server.py             local API server (see "Local API")
    dashboard.py          DashboardLauncher (spawn/focus the child) + dashboard_main() (child side)
  render/
    model.py              WidgetModel: view model built from MonitorState + settings + now
    engine.py             Pillow toolkit: supersampled canvas, font cache, glow, bars, shapes,
                          scanlines, vignette, premultiplied BGRA conversion, HICON conversion
    skins/<theme>.py      render_floating / render_taskbar / render_tooltip / render_tray_icon, and the optional
                          content_insets / hover_frames
    skins/starbase/       a skin as a package: common.py (what its four looks share) and one module per look
    skins/overseer/       a skin as a package, one look in five colours: case.py (the metal, from parts/), screen.py,
                          words.py, look.py (the widget and the hover card), strip.py and tray.py
  themes/
    __init__.py           load + validate theme JSON, variants, v1 migration, system accent
    colour.py             OKLCH, WCAG contrast and CIE76 distance in pure Python (the accent's lift)
    nostromo.json  night_city.json  gates.json  starbase.json  overseer.json
  webui/                  index.html, app.js, charts.js, formats.js (numbers and money in the locale, #91),
                          motion.js + motion.css (the shared half of the motion layer),
                          themes/<theme>.css, <theme>.motion.css and <theme>.js (the theme's look,
                          its motion and its scripted flavour),
                          fonts/<family>/*.ttf + OFL.txt — bundled fonts, used by BOTH the
                          dashboard (@font-face via /static/fonts) and the Pillow skins,
                          i18n/<lang>.json — the catalogs of text (#87), read by the page and by
                          Python (the server, and since #93 the view model, the tray tooltip and the tray menu)
```

## UI thread behaviour

- **DPI:** `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` before any window. Widgets
  render at the DPI of their monitor (`scale = dpi / 96`) and re-render on `WM_DPICHANGED`.
- **Floating widget:** `WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE`.
  `WM_NCHITTEST` → `HTCAPTION` for native drag; `WM_EXITSIZEMOVE` saves `position` (clamped to a
  visible monitor work area); `WM_NCLBUTTONDBLCLK` → dashboard; `WM_NCRBUTTONUP` → menu.
  Hidden while a fullscreen app runs, when `hide_floating_in_fullscreen` is on (default off).
  Excluded from Aero Peek (`DWMWA_EXCLUDED_FROM_PEEK`), like every top-level layered window, so
  peeking at a window from its taskbar preview leaves it shown.
- **Taskbar strip:** sized to the taskbar height, placed left of `TrayNotifyWnd` (bottom
  taskbar), re-placed on `WM_DISPLAYCHANGE`, `WM_SETTINGCHANGE` (work area), `TaskbarCreated`
  and a 3 s fallback timer. A layered **child** of `Shell_TrayWnd` (#29): while Start, Search or a
  tray flyout is open, Windows 11 lifts the taskbar above every always-on-top window until the
  shell lets it down, and only the taskbar's own children go with it. Layered, because the
  taskbar's XAML content covers a plain GDI child. Raised over its siblings every 500 ms. A new
  taskbar (Explorer restarted), or a strip window that died with the old one, gets a new window at
  the next re-place. A taskbar that refuses the child (`CreateWindowExW` fails) leaves the strip a
  top-level window, floating over it. When the taskbar is gone (`ERROR_INVALID_WINDOW_HANDLE`, Explorer
  restarting) it floats until a re-place finds another taskbar; any other refusal (`ERROR_ACCESS_DENIED`,
  say) is asked again at a re-place `REFUSED_RETRY_S` (1 minute) later, and a refusal again keeps the
  floating window as it is (#32). `create_window`'s `OSError` carries the code as `winerror`. A child gets
  `WM_DPICHANGED_AFTERPARENT`, never `WM_DPICHANGED`, when the taskbar moves to a monitor of
  another DPI; `LayeredWindow` turns both into `on_dpi_changed`. Windows ties the taskbar's input to
  the thread of its child windows, so the strip is the first thing shutdown destroys: the steps
  after it wait seconds for the dashboard and the data service. Hidden while a fullscreen app runs.
  Click → dashboard; right click → menu.
- **Tooltip:** hover over either widget for ~400 ms shows a themed layered tooltip with exact
  percentages, reset times and pace; hides on `WM_MOUSELEAVE`.
- **Content insets.** A frame may carry a transparent margin round the card the user sees (Gates draws its soft
  shadow there). A skin reports it through the optional `content_insets(surface, theme, model, scale)`, and the
  placement arithmetic (`floating_origin`, `strip_origin`, `tooltip_origin`, each with an optional `insets`) measures
  from the visible card: the floating widget's default corner (`FLOAT_MARGIN`, 12 px at 100 %) and its clamp to a
  work area on drop and on a DPI change, the strip's centring and gap to the notification area, and the tooltip's gap
  (`TOOLTIP_GAP`, 8 px at 100 %) to the widget and to the screen edge. The visible gap is then the same in every theme
  (at 144 DPI the tooltip card sits exactly 12 px above the strip window and the floating card, and the floating card
  18 px from the work-area edges). `skin_insets()` throws away an answer that is unusable (negative, not numbers, as
  large as the frame), so a widget can always be placed. The saved `position` is still the window's.
- **Pointer response.** When the pointer enters the floating widget or the strip, a skin that offers
  `hover_frames(frame, surface, scale, opts)` answers with a `model.HoverPlay`: Nostromo one brightened frame (gain
  1.22 and 30 % bloom), held while the pointer stays; Night City three 60 ms RGB-split glitch frames, once; Gates a
  four-step spring (1, 3, 2, 2 logical px, 40 ms apart) that lifts the card, held, with a 1 px settle frame on the
  way out (the lift stays inside the frame's top margin). The tooltip has no response. Each widget runs a small state
  machine (idle, play, hold, leave) off the layered window's `on_hover`:
  - The skin is asked once per normal frame. Plans are cached, two per surface (one per blink phase), and cleared when
    the frame's cache key changes. Frames are converted to the premultiplied format once, and each also covers at
    least 1/255 wherever the normal frame was covered: Windows lets the pointer through pixels with no coverage, so a
    card that lifts away from under a resting pointer would otherwise end the hover it is answering.
  - Playing uses one-shot host timers. At idle there is no timer, no redraw and no derive, so the idle cost is what it
    was. A response frame is a lookup and one window update (measured on a real layered window: median 0.07 to
    0.57 ms, worst 1.9 ms at 200 %); the first hover per frame content also derives it (Nostromo 1.4/3.0/4.7 ms,
    Night City 0.9/1.6/3.8 ms, Gates 4.6/9.7/19.9 ms at 100/150/200 %).
  - It does not start under `reduce_motion`, with Windows' "Show animations in Windows" switch off
    (`SPI_GETCLIENTAREAANIMATION`, read through `os_animations_enabled()`, or the platform's `animations_enabled`),
    or while the widget is hidden or being dragged. It ends on `reduce_motion`, a hide, a fullscreen app, destroy, a
    theme change to a skin that cannot hold, or a failing swap. The blink keeps running under a held Nostromo frame.
    Hover frames do not count in `stats.rendered`.
  - Starbase's four looks answer alike: the part of the frame that is lit (Federation's title block, Empire's red frame,
    Republic's outline, Dominion's wall) brightens in two steps 60 ms apart (`common.HOVER_LIFTS`), held, and leaves by the
    first step. Nothing moves. The steps are the same drawing asked again with a brighter frame (`Ask.lit`), so they cover
    what the frame covers, letter for letter.
  - Overseer's screens brighten and its metal, its lamp and its printed label do not (`look.HOVER_RISE`): each screen 10 % up
    and its words one step, in two steps 60 ms apart, held, and it leaves by the first step, as Starbase does. Nothing moves.
  - `FloatingWidget` and `TaskbarWidget` take an optional `animations_enabled` callable (tests and the smoke run).
- **Lock / screensaver:** `WTSRegisterSessionNotification` (lock/unlock events) plus the v1
  `should_pause()` check; while locked the data service is paused and animations stop.
- **Animation:** one timer, only while something animates (blink, flicker, glitch, a pointer response). Idle
  redraws happen only on new state, settings change, DPI change or hover. Target: ~0% CPU idle.
  `reduce_motion` stops the blink and the pointer response; Windows' own animation switch stops the pointer response.
- **Settings changes** (from any thread) post `WM_APP_SETTINGS`; the UI thread re-reads
  settings and re-renders. Theme changes apply live.

## Interfaces (binding for builders)

### `themes/__init__.py`
```python
@dataclass(frozen=True) class Variant: id, name, default: bool, mode: str | None, colors: dict[str, str], extras: dict
@dataclass(frozen=True) class Theme:   id, name, tagline, fonts, shape, effects, bar, widget, variants: tuple[Variant, ...], extras
    def variant(self, variant_id: str | None) -> Variant          # a retired id -> its replacement; unknown/None -> the default variant
load_themes(directory: Path | None = None) -> dict[str, Theme]     # validates; shipped files must pass
get_theme(theme_id: str | None) -> Theme                          # cached; unknown -> nostromo
resolve(settings) -> tuple[Theme, Variant]                        # theme_id / theme_variant / theme_mode (+ v1 "theme")
migrate_v1(settings) -> bool                                       # v1 "theme" name -> theme_id + theme_variant, once
css_variables(theme, variant) -> dict[str, str]                    # {"--bg": "#090909", ...} for the webui
font_path(theme, role: "display" | "body" | "mono", weight: str = "regular") -> Path | None   # bundled or system TTF
fallback_paths(theme, role, weight: str = "regular") -> tuple[Path, ...]   # fonts.<role>.fallback in order; a missing one left out
variant_face(theme, variant, role, weight = "regular") -> Face | None      # the variant's own family, set as extras.faces says (#61)
@dataclass(frozen=True) class Face: path, axes: tuple[(tag, value), ...], lenders: tuple[(letters, Face), ...], digit_cells: bool
```
Gates "system" variants take the live Windows accent and light/dark mode through injected
callables (defaults read the registry via `ui/platform.py`). v1 map: Default→amber, Red, Blue,
Green, Purple, White → the Nostromo variants of the same colour, and Cyan→blue, Orange→amber (both
retired in 2.2). A stored `cyan` or `orange` reads as `blue` or `amber` the same way, through the
theme's `extras.retired_variants`; `Theme.variant()` applies it, and the loader checks that every
retired id is gone and points to a variant that exists.

The system accent is made usable once, in `themes/colour.py` (`lift_accent`), and every surface reads the
result: Pillow, `/api/state`, `/api/themes` and the CSS variables, so the dashboard and the widgets show the
same colour. In OKLCH its lightness is raised to at least 0.69 in dark mode (lowered to at most 0.60 in light),
hue and chroma kept, gamut-mapped by chroma reduction as CSS Color 4 does, then stepped further until it has 3:1
against the card and widget surfaces. An accent already inside the bound is left alone. `extras.accent_fill`
(`--accent-fill`, `Palette.fill` in the Gates skin) is the colour normal usage is drawn in: the lifted accent,
unless that is within CIE76 ΔE 25 of one of the mode's severity colours (`ok`, `warn`, `alert`, `stale`,
`usage_warn`, `usage_alert`), in which case the variant's own JSON accent. A red Windows accent keeps its
icons, links and selection and never draws "normal" bars in the critical red.

### `render/`
```python
# model.py — plain data, no Win32
@dataclass class Row: key ("session" | "weekly" | "scoped:<name>"), label, percent (0..100+),
                      time_fraction (0..1 | None), severity ("normal" | "warning" | "critical"),
                      resets_at, resets_text, pace ("ahead" | "on_pace" | "behind" | None), share_text,
                      kind ("session" | "weekly_all" | "weekly_scoped" | another kind; None on a row built by hand),
                      scope_model, scope_name (the model, else the surface), share_pct,
                      resets_same_day, resets_weekday (0 is Monday)
@dataclass class WidgetModel: status: ApiStatus, status_text (i18n.Text), age_text, rows: list[Row],
                              stale: bool, stale_message: str | None, blink_on: bool, updated_at,
                              guard: GuardMark | None,     # the usage guard (#27); None while it is off
                              age_seconds (None exactly when age_text is),
                              stale_reason ("expired" | "refused" | "no_login"; None exactly when stale_message is),
                              locale: Locale     # i18n.ENGLISH unless build_model is given one (#91)
                              plan: str | None   # the plan's name the sign-in gives ("Max 5x"); None when it names none (#77)
                              .lamp -> "live" | "paused" | "stale" | "offline" | "limited" | "loading"   # LAMP_KINDS
@dataclass class GuardMark: state ("armed" | "holding"), over_keys (Row keys at or past their caps),
                            caps {key: %}, labels {key: "Fable weekly"}, readings {key: %}, resume_at,
                            resume_text ("2H 14M" under a day, else "Wed 4:00 PM"), resume_in (always the
                            countdown), resume_clock (always the time), resume_seconds, resume_same_day,
                            resume_weekday, kinds {key: kind}, models {key: scoped model}, scope_names {key: model,
                            else surface}; .holding, .over_limits(), .watched()
build_model(state: MonitorState | None, now, *, show_scoped="auto", blink_on=True, locale=ENGLISH) -> WidgetModel
age_unit(seconds) -> (12, "s") | (41, "m") | (3, "h") | (2, "d")   # the unit an age is told in: UNIT_* codes
countdown_units(seconds) -> ((2, "d"), (3, "h")) | ((2, "h"), (14, "m")) | ((9, "m"),) | ()   # () under a minute
# the texts below are in the locale given (English by default): other languages' times from formats, their ages and
# countdowns from CLDR's units in capitals (the examples' spaces may be CLDR's no-break ones)
format_countdown(seconds, locale=ENGLISH) -> "2D 3H" | "2H 14M" | "9M" | "<1M"     # whole minutes, rounded down
format_age_short(seconds, locale=ENGLISH) -> "12 S" | "41 M" | "3 H" | "2 D"      # one unit, no AGO: fr "41MIN"
format_resets(resets_at, now, locale=ENGLISH) -> "7:39 PM" | "Sat 4:00 PM"        # fr-CA: "16 h 12" | "sam. 16 h 12"
format_age(fetched_at, now, locale=ENGLISH) -> "12 S AGO"                         # fr: "IL Y A 12 S"
share_text(allowance_pct, locale=ENGLISH) -> "50% SHARE" | None                   # fr: "50 % SHARE"
reset_day(moment, now) -> (on now's local day, local weekday)
english_stale_message(reason) -> STALE_MESSAGE_EXPIRED | STALE_MESSAGE_REFUSED | STALE_MESSAGE_NO_LOGIN | None
stale_message(reason, locale=ENGLISH) -> i18n.Text | None     # widget.stale.* in the locale's language (#93)
STATUS_KEYS {ApiStatus: "widget.status.<code>"}               # the status word's key (#93)
SURFACE_FLOATING | SURFACE_TASKBAR | SURFACE_TOOLTIP          # the surfaces the optional skin methods name
Insets = (left, top, right, bottom); NO_INSETS = (0, 0, 0, 0)  # transparent margin of a frame, in its own pixels
@dataclass(frozen) class HoverPlay: frames, delays_ms, hold=False, leave=(), leave_ms=40   # plain data, see below
# skins/__init__.py
get_skin(theme_id) -> Skin       # Skin has the five functions below
face_donors(theme, face_roles, faces) -> {file: (engine.Donor, ...)}          # for Canvas.donors (#92)
variant_faces(theme, variant, face_roles) -> {font key: engine.Face}           # for Canvas.faces, a face per variant (#61)
skin.floating_size(theme, model, scale, variant=None) -> tuple[int, int]   # Starbase's four variants differ in size; without the variant, the default one's
skin.render_floating(model, theme, variant, scale, opts) -> PIL.Image (RGBA)   # opts: transparent_bg, text_fx, reduce_motion, phase
skin.render_taskbar(model, theme, variant, height_px, scale, opts) -> PIL.Image
skin.render_tooltip(model, theme, variant, scale) -> PIL.Image
skin.render_tray_icon(model, theme, variant, size_px) -> PIL.Image          # 16 / 20 / 24 / 32
# optional: the widgets look these up with getattr, so a skin (or a test double) without them answers "nothing"
skin.content_insets(surface, theme, model, scale) -> Insets                 # NO_INSETS when absent
skin.hover_frames(frame, surface, scale, opts) -> HoverPlay | None          # the pointer response, derived from `frame`
```
Skins draw at 2× and downsample (LANCZOS); colours come only from variant tokens; fonts from
`usage_monitor/webui/fonts/` (bundled OFL) or Windows system fonts. Severity: the API's
`severity` when present, else 75 % warning / 90 % critical (approved 2026-10-21, #16). Pace:
ahead when usage − time > 10 points, behind when < −10, else on pace. The 10 is one number,
`windows.PACE_BAND_POINTS`: the pacing report, every widget and the dashboard (`PACE_BAND` in `app.js`,
which a test keeps equal) read it.

**Values, not English (#90).** The model keeps its texts (`label`, `age_text`, `stale_message`, `share_text`,
`resets_text`, and the guard's `labels`, `resume_text`, `resume_in` and `resume_clock`), and the dump and the tests read
them. Their words come from the catalog in the model's language (#93, see "Widget and tray words" under "Languages");
their times, ages, countdowns and percents are in the model's locale (#91). The skins and the tray tooltip word their
own text from the values beside them, and never cut, split or match those texts to find a value:
- A row is named from its `kind`: session and weekly by the skin's own words, a scoped limit for its `scope_name`
  ("FABLE WEEKLY", Night City's "FABLE", Gates' "Fable weekly"), or "WEEKLY SCOPED" when it has neither. A kind a skin
  has no words for, and a row built without a kind, keep their label whole. Where the template is English's (English,
  or a language without the key), Gates puts the name in capitals before `capitalize()`, as it did the label, so a
  model name reads "Claude design weekly" (a label with a letter that has no capital stays in capitals, "ĸRA WEEKLY",
  as before); in another language's words the name goes in as written, its first letter in capitals by the language's
  rule where it starts the row's name (`casing.cased`, #96, Q4).
- The share is `share_pct`, rounded with `round()` as `share_text` is ("50% SHARE", Gates' "50% share").
- The age is `age_seconds` told in its unit by `age_unit`; each skin has its own words for the unit codes
  ("12 S", Night City's "12 S OLD", Gates' "12 s" and "41 min" in English and the pseudo-locale, CLDR's narrow units
  elsewhere, #96).
- The sign-in copy is picked by `stale_reason` (see "Sign-in copy" below).
- The guard's limits are worded from `GuardMark.kinds`, `models` and `scope_names` as the rows are. A limit the
  reading no longer carries, and a kind the skin has no words for, keep the guard's own label. Gates keeps a model's own
  case there ("Fable weekly"); where the template is English's (English, or a language without the key), a limit named
  for its surface goes in lower case ("claude_code weekly", as the guard does), and in another language's words as
  written (mid-sentence, no capitals, #96); one named for nothing is worded by its key ("weekly scoped").
- Every countdown (the HOLD chips, the hover card, Gates' footer, the tray) is `resume_seconds` through
  `countdown_units`, in the skin's units ("2H 14M", Gates' and the tray's "2h 14m"; Gates' in English and the
  pseudo-locale, CLDR's narrow units elsewhere, as the tray's, #96).
- The tray tooltip names the session and weekly rows by kind (`app.TRAY_LIMITS`) and words its status from the status
  itself (`app.TRAY_STATUS`), each a catalog key (#93).

`age_seconds` and `resume_seconds` are whole seconds, never negative. The reset and resume times are still drawn from
`resets_text` and `resume_clock`; `resets_same_day`, `resets_weekday`, `resume_same_day` and `resume_weekday` carry
their day as values, and no skin reads them yet.

**Numbers in the locale (#91).** Each skin rounds a value as it always has (half up, `round()` for a share, one decimal
for an exact value) and writes the digits with `formats.number` and `formats.percent` in `model.locale`; Night City
draws its small percent sign on the side `formats.percent_parts` gives (before the numerals in Turkish). The boxes
sized for English's figures (Nostromo's strip values, Night City's strip percent, the cap badge on Gates' hover card)
take the percent without its space ("100%"; Turkish "%100", Chris's decision on #91); Gates' floating badge keeps the
language's space (beside a row's own spaced share and value it is then left out where it does not fit, #96). The tray
icons' numbers stay digits. Nostromo's own words, units and case calls come from the catalog and `casing` since #94,
Night City's since #95 and Gates' since #96 (see "Languages", "Skin words").

**Lamp kinds.** A status with no room for words (the strip, the tray icon) is drawn by `WidgetModel.lamp`
(`model.LAMP_KINDS`): `live`, `paused`, `stale` (sign-in lost or missing: the user acts), `offline` (no connection),
`limited` (the usage API is throttling the monitor; both of those retry by themselves) and `loading`. Each skin has its
own mark for a kind, and a test (`tests/test_skin_states.py`, every theme and variant) holds the four that matter apart:
tray icons differ by at least max(8, size² / 32) pixels and strips by at least 16 × scale² pixels (for Nostromo only
inside the mark's box, at most 10 × scale px).

| | stale | offline | limited | paused |
|---|---|---|---|---|
| Nostromo strip mark | ring | X | three dots | two bars |
| Nostromo tray centre | empty dashed ring | X | three dots | two bars (the ring dashes drop to the track colour behind a glyph) |
| Night City tray | dim meter | X, in the stale colour | hourglass, in the stale colour | two columns of cells, level kept |
| Gates strip lamp | filled disc | hollow ring | half disc | accent ring |
| Gates tray | dashed ring | dashed ring with an X | dashed ring with three dots | ring at its level, dimmed |
| Overseer strip | STALE in an outline, the lamp a ring | NO LINK in an outline, the lamp a ring with a bar | WAIT in an outline, the lamp a ring with its lower half lit | no word (a WARN or CRIT plate stays), the lamp a disc with a 2 px gap |
| Overseer tray | the bolt in grey | the bolt in grey, struck through | the bolt in grey, an hourglass in its corner | a pause icon in the reading's colour |

Night City's strip names the state in text on its plate, so it is unchanged. Gates draws `loading` like `offline` (a hollow
ring) and `no_credentials` like `stale`, which is what the lamp kinds say. Starbase's four looks each have a lamp of their own
(the drawing recipe's section 2.7: Federation's end cap whole, barred, cut, hollow or bitten; Empire's six triangles; Republic's
key; Dominion's spine on the strip and the tray). Overseer's widget and hover card light a lamp in the case's 8 px hole
(DESIGN_NOTES.md 3.7): live a disc, paused the disc with a 2 px gap, stale and loading a ring, offline the ring with a bar,
limited the ring with its lower half lit (the ring as the approved figures draw the recipe's 1.5 px: 1 px, on whole device px). Its
strip lights the same lamp in its right cap and says stale, no link and rate limited in its slot as well, since the 8 px lamp
alone tells them apart by 4 to 10 px (#78). Over a critical reading Dominion's paused icon differs from its live one in
the gap in its slot alone, 8 to 24 px, as approved; `tests/test_skin_starbase.py` holds every other pair to the margin above
at any reading, 100 % too.

**Nostromo tray icon.** The icon is one opaque plate (the variant's `crt` token) with an opaque track, so it reads the same on a
dark and a light taskbar: the track is the translucent token laid over the plate, then dimmed until it sits at least 3.2 : 1
under the weakest lit colour (measured 3.21 to 8.74 over 6 variants, 3 severities and 4 sizes; plate against `#f3f3f3` at
least 17.9 : 1).

**Gates floating card.** It shows the session and weekly rows, then a row for every scoped limit the model carries, in
every state, and the footer last: 128 logical px tall with two rows, 27 px more for each further row (at 150 % the
frame, shadow margin included, is 264 px tall with two rows and 304 px with three). `content_insets` is `round(24 × scale)` on every side for the floating widget and
the tooltip and zero for the strip; the other themes have none.

**Night City Relic and Mox** use the `relic_a` and `mox_a` palettes (ids, names and keys as before): the Relic signal is
`#0b8eb9` (ink on it 5.16 : 1), the LIVE cyan `#7ddee7`, plates `#0b8eb9` and body text `#d7d4d0`; the stale colours are
`#a1866f` (Relic) and `#989898` (Mox), at least CIE76 ΔE 28 from the text, accent and status colours and at least 4.69 : 1
on every surface. Body text is at least 6.16 : 1 (Relic) and 5.36 : 1 (Mox) on any surface.

**Frame dump.** `render/dump.py` renders `DUMP_STATE_NAMES`: the ten `STATE_NAMES` (`normal3`, `normal2`, `warning`,
`critical`, `stale`, `offline`, `paused`, `rate_limited`, `no_credentials`, `loading`) plus `SCOPED_STATE_NAMES`
(`stale3`, `offline3`, `paused3`, `rate_limited3`: the not-live states with the scoped row the live data would still
carry, which is what a widget shows on an account that has the row) and `GUARD_STATE_NAMES` (`guard_armed`,
`guard_hold_session`, `guard_hold_weekly`: a live account with the Fable row, judged by the real `agent/guard.py` at the
default caps; the session hold resumes within hours, the weekly one days away). The contact sheet leaves the scoped
ones out.

**The usage guard on the widgets (#27).** `WidgetModel.guard` is None while the guard is off, and every skin then draws
exactly what it drew before the guard existed. Armed is quiet by design, and never changes a strip
(`tests/test_skin_guard.py` compares the bytes); holding names the hold and the time left. A row the guard holds on is
drawn critical whatever its severity (on a live card): a cap set at 60 % is as final to the user as the API's critical.
The strips have no room for the countdown, so the hover card says it. The tray icon does not change; the tray tooltip
adds "guard armed" or "guard holding, resumes 6:26 PM (in 2h 14m)". While the guard holds, the app's clock tick also
lands just past each whole minute of the countdown (`tick_delay_ms`).

| | Armed | Holding |
|---|---|---|
| Nostromo floating | "[GUARD]" (or "[G]") after the age, when the header has room | the header's right-hand word becomes the chip "HOLD 2H 14M"; a "CAP 95%" pill after each held row's name, where it fits |
| Nostromo strip | nothing | a chip with an hourglass in the divider's place |
| Night City floating | a quiet GUARD chip before the status word in the header, when the brand leaves room (the stale, offline and rate-limited bands draw no armed mark) | the HOLD chip, with a standing glitch, in the status word's place; a held row's critical chip reads "CAP 95" |
| Night City strip | nothing | the HOLD chip in the status tag |
| Gates floating | a bare shield in the dim tone, left of the status pill | the shield in a capsule tinted with the alert colour; while the status is LIVE the footer reads "Guard holding · Resumes 6:26 PM (in 2h 14m)" (another status keeps its own footer); a "Cap 95%" badge after each held row's name |
| Gates strip | nothing | a small filled shield in the alert colour above the lamp |
| Overseer floating | GUARD over ARMED in the band's third cell, in PLAN's place | the cell says HOLD and the time left on an alert plate (HOLD alone where the countdown has no room); a held row is critical, with a "CAP 95%" plate and a cap tick across its bar; the lamp lights alert at half its opacity |
| Overseer strip | nothing | the CRIT plate in the slot, and the lamp in alert at half its opacity |
| Hover card | "Guard armed: session 95%, weekly 90%" | "Guard holding: weekly 91% (cap 90%). Resumes Fri 7:12 PM (in 2d 3h)." |

Each skin words the hover card in its own voice: Nostromo in capitals, Night City as "GUARD // HOLDING:", Gates as an
InfoBar under the rows.

While the guard holds, its HOLD chip takes the place of the status word in Nostromo's and Night City's headers and in
Night City's strip tag, whatever the link status is: a paused or loading widget then says HOLD. Gates keeps its status
pill beside the shield. Starbase says the hold in the title's place (Federation, Dominion) or in the place of the link's
word while the link is live (Empire, Republic); with the link down those two show HOLD beside the word, since a hold and a
lost link are two facts. Its strip marks a hold where its lamp is, in the alert colour. Without a reading (no sign-in,
still loading) no surface shows the guard: it cannot act on nothing.

**On the dashboard (#128).** While the guard holds, a limit card it holds on is drawn as that limit's row on the widget:
critical whatever its severity, and named by the cap it reached. The page gets the guard's block with the state
(`/api/state`'s `state.guard`, as Starbase's header mark does), not the widgets' view model, so `app.js`'s `heldOf` copies
the widgets' rule: the guard holds; its over list names the limit (`session` and `weekly` by name, a scoped limit by the pair
`agent/guard.py` names it with, never its name alone: `_over_key`'s last step, for a reading that is gone, cannot happen on
the reading the state carries); the limit has a reading; and the readings are live or paused (old numbers raise no card, the
page's own lost link included; paused ones do). A failed poll redraws the header alone, so a card held before the link went
keeps its word until the page draws again, within the minute: in grey where the look greys an old card (Nostromo, Starbase,
Overseer), and in its own colours where the look keeps a critical card's colours on an old page (Night City, Gates). The cap
is the over entry's, else the policy's for the limit's kind, else none, each a number above 0 as `_cap` takes it. A held card
is `.is-crit` and carries `data-held`.
In Starbase and Overseer its plate (`span.nm-sev`) says the widget's row word, `widget.<theme>.cap.tag` with the percent
written with no space (CAP 95%), or the theme's HOLD where the guard names no cap, and Overseer's header counts a held limit
as critical: its plate (the LINK lamp's colour, the thumb), while the readings are live or paused (its gauge marks no
severity, #131). In Nostromo, Night City and Gates the card says it in `span.nm-cap` after its title, the word its widget
draws after the held row's name:
Nostromo's outlined CAP 95% and Gates' alert Cap 95% badge with the language's own percent (nothing where the guard names
no cap, as on their widgets), Night City's chip CAP 95, a bare number, or HOLD, in its critical chip's place (the chip's CSS
word gives way, and the screen-reader word `sevWord` writes for it is left out: the cap says it); Starbase's and Overseer's
sheets hide `.nm-cap`. Gates' widget raises no row while paused (its `_dim`); the page keeps the one rule. Overseer's LINK
lamp on the page reads the hold the same way (#130): while `heldOf` finds a limit of the reading the guard holds on,
`#uplink` carries `data-held`, and the sheet lays a live or paused lamp at half its opacity, as the widgets' lamps are on a
hold; old readings hold no card, so a lamp that is not live keeps its stale look. Nothing else of the card changes: its
figure, chips and facts (the API's severity among them), the Overview's hazard band, Starbase's header mark, and no cap
mark on its bars (the widgets' and hover cards' alone). `tests/test_webui.py` holds the page to the skins on every state a
widget can be asked about (`tests/held_cards.py`, drawn by `tests/held_cards_checks.js`), and the two that only the page is
told (its own lost link, a status the monitor never sends) to the card drawn with no guard block.

Sign-in copy. `WidgetModel.stale_reason` says why the user must act (`expired`, `refused`, `no_login`), and
`stale_message` is its neutral wording ("LOGIN EXPIRED - USE CLAUDE CODE", `widget.stale.*` in the model's language
since #93). Each skin picks its copy by the reason,
as its approved mockup words it, and never reads the neutral text. Nostromo: the dashed auth box reads
"AUTH LINK LOST." / "USE CLAUDE CODE TO RESTORE." (`AUTH_KEYS`, by reason: `widget.nostromo.auth.*`). Night City: the hazard band reads "RELINK // USE CLAUDE CODE"
(`widget.night_city.band.expired`; the theme file's `extras.copy` keeps the mockup's English and is no longer read, #95).
Gates: the footer reads "Hmm, we lost touch. Send Claude Code a message." (`widget.gates.footer.stale` and
`.stale_step`, #96).
Overseer: "SIGN-IN EXPIRED · USE CLAUDE CODE" between two brackets above the rows (`widget.overseer.message.*`), broken after
its dot onto two lines where one does not hold it.
Starbase: each variant words its own (`widget.starbase.<variant>.message.*`, else the shared `widget.starbase.message.*`),
"SIGN-IN EXPIRED · USE CLAUDE CODE" in Federation, a look breaking a long one at its dot or its first full stop.
Each says to use Claude Code, not to open it: Claude Code renews the sign-in only when it sends a request, so
an open but idle Claude Code lets it run out (#52).

A sign-in Claude turned down with HTTP 403 (`MonitorState.signin_refused`, #55) is not renewed by a message: only a
new sign-in fixes it. Its reason is `refused`, and its neutral wording `STALE_MESSAGE_REFUSED` ("LOGIN REFUSED - RUN /login IN CLAUDE CODE").
Nostromo: "AUTH REFUSED." / "RUN /login IN CLAUDE CODE." Night City: "RELINK // RUN /login"
(`widget.night_city.band.refused`). Gates: "Sign-in refused. Run /login in Claude Code." (`widget.gates.footer.refused`
and `.refused_step`). The dashboard's sign-in
help asks for `/login` too. A 401 keeps the expired wording: Claude Code's next request renews the sign-in, or asks
for a new one.

No sign-in at all is a different case (#28): the person may never have used Claude Code (claude.ai and the
Claude apps share its limits), so the widgets send them to the dashboard, which has the steps, rather than to
Claude Code. The neutral text is "NO LOGIN FOUND - OPEN THE DASHBOARD" (Nostromo's auth box has the same words, as
its two lines), Night City's band "NO LOGIN // OPEN DASHBOARD" (`widget.night_city.band.no_login`), and Gates' footer
"No sign-in found. Open the dashboard for help." (`widget.gates.footer.no_login` and `.no_login_step`). The
dashboard's link status reads "NO LOGIN" too (Gates: "Not signed in"),
and its status banner becomes the sign-in help (see "webui").

### `ui/`
```python
class UIHost:                                   # host.py
    def run(self) -> int; def quit(self)
    def post(self, fn) -> None                   # thread-safe: run fn on the UI thread
    def set_timer(self, ms: int, fn, *, repeat=True) -> int; def kill_timer(self, timer_id)
    def on_session_change(self, cb) / on_settings_change(cb) / on_display_change(cb) / on_taskbar_created(cb)
class LayeredWindow:                            # layered.py
    def __init__(self, host, *, draggable: bool, topmost=True, parent=None): ...   # parent: a layered child
    def update(self, image, x: int, y: int) -> None    # premultiplied BGRA via UpdateLayeredWindow
    def move(self, x, y); show(); hide(); destroy(); bring_to_top(); set_click_through(on)
    on_click / on_double_click / on_right_click(x, y) / on_drag_end(x, y) / on_hover(bool): callbacks
    hwnd; dpi; rect; visible; parent; alive        # x, y are always screen coordinates
platform.py: taskbar_info(), work_areas(), dpi_for_point(x, y), is_fullscreen_foreground(),
             is_locked(), screensaver_running(), windows_accent_hex(), apps_use_light_theme(),
             clamp_to_work_area(x, y, w, h)
menu.py:     show_menu(host, items: list[MenuItem], x, y)        # MenuItem(label, action, checked, enabled, separator,
                                                                 #   id): id names the row in every language (#93)
             run_chosen(item)        # runs the chosen row; a failure is logged by its id, never its label
tray.py:     TrayIcon(host, tooltip, on_left_click, on_menu): set_images({16: img, 24: img, 32: img}),
             set_tooltip(text), notify(title, body) -> bool, remove()    # re-adds itself on TaskbarCreated
```

`TrayIcon.notify` answers True only when the shell took the balloon. A shell that refuses the modify (the icon is gone, as after an
Explorer restart) gets the icon added again and the same balloon sent once more, and the answer is that second call's, so a toast
that was lost is never counted as shown (the update announcement is then offered again, not marked as told).

### Dev isolation
`USAGE_MONITOR_APPDATA_DIR=<dir>` puts settings, DB and log in `<dir>`. `USAGE_MONITOR_DEV_INSTANCE=1` uses the
mutex `Global\ClaudeUsageMonitor-dev`, its own controller window class, and tags the tray
tooltip "(dev)", so a test build runs alongside an installed copy. `main.py --dump-frames <dir> [--lang <id>]`
renders every theme × variant × state × scale to PNGs without opening windows, in English, or with `--lang` (en, fr, es,
tr or pseudo) in `i18n.dev_locale`: the language with its base format tag (en-US, fr-FR, es-ES, tr-TR; en-US for the
pseudo-locale) and its own clock, 24-hour for fr, es and tr. That is what the dev server's `--lang` shows, and what a
dev instance shows for `USAGE_MONITOR_LANG=<id>` on a Windows that reports nothing. On a real Windows a dev instance in
fr, es or tr takes its clock from the short-time pattern and its format tag from the regional format when that is of
the same language (fr-CA), so its frames can differ. The locale is built in `main.py`, which imports `i18n` only for
that flag, since every hook call parses the command line;
`--smoke-test <seconds> <report.json>` runs the real app, exercises the API server (state with its
`update` block, themes, live settings, the dashboard child, every statistics route and both exports), then exits
with a report. The report holds statuses, sizes and timings, never usage content; it also says whether the
six-hourly update re-check timer is armed (`update_recheck`). It names the tray tooltip and the menu's labels in the
app's language (`tray_tooltip`, `menu_labels`, #93), and the run fails when a tooltip phrase or a label is a whole
catalog key (`i18n._KEY`), which is what a build without its catalog files would show.

- **The sign-in entry belongs to the installed copy.** A dev instance never reads, writes or
  repairs the HKCU Run entry (`ClaudeUsageMonitor`): its *Start with Windows* switch lives in
  memory (shown in `/api/state`, gone when the process ends, logged as skipped). Only the frozen
  installed build repairs the entry at launch, so a source checkout cannot repoint it.
  `--smoke-test` always runs as a dev instance, whatever the environment says. The API server is
  a dev server when its `dev` flag is set **or** `USAGE_MONITOR_DEV_INSTANCE=1` is in the environment.
- **Dev server.** `python -m usage_monitor.ui.devserver [--port N] [--scenario
  normal|warning|critical|stale|refused|guard|fable|no_login|limits_only] [--db PATH] [--theme ID[/VARIANT]] [--lang ID]
  [--update-demo [MODE]] [--offline]` serves the real webui
  and API from a fake `MonitorState`, with settings in `USAGE_MONITOR_APPDATA_DIR` (or a temporary folder). `stale` and `no_login`
  carry the data layer's own sign-in texts (`usage_api.EXPIRED_DETAIL`, `usage_api.NO_SIGN_IN_DETAIL`). `refused` is a sign-in
  the usage API turned down with HTTP 403 (`signin_refused` 403, #55): its help asks for `/login`, not for a message.
  The two scenarios of someone who uses Claude on the web or in the app (#28) have no Claude Code on the PC:
  `no_login` has no sign-in (no limits, no plan), and `limits_only` is signed in with the limits of `normal` and a week
  spent in chats. In both every window is empty and the ingest has finished with no file to read, and the synthetic
  history holds no transcript (`limits_only` keeps the usage readings a poll stores, so its pace works), so the dashboard
  shows its pages for a PC with no Claude Code activity. `fable` (#126) is `normal`'s page with a few Fable requests in the
  synthetic history's last week (Fable 5.1 and Fable 5, added after the year the others have, so every other scenario's history
  and the records made from it stay as they were) and the scoped limit at 4 %, so the Overview's FABLE sub-tab has numbers to
  count. In `fable`, without `--db`, the fake state's session, week and today windows are what the synthetic history counts
  (`SyntheticHistory.counted`: the data service's own `_window` over its session bounds, `windows.week` and `windows.today`), so
  a sub-tab reads the same figures as the cost report (the plan's critic, M8). The other scenarios keep their made-up windows,
  as the page's records read them (the English layout record's views whose reports failed show the made-up week in the cost
  card's 7 DAYS tile), so there 5H and 7D show made-up figures beside ALL's counted ones; their session and week end at the
  limits' resets, as a live reading's do, so 5H and 7D name the limit's window there (#126's review). A refresh (the Refresh button, *Check again*) moves the fake
  state's `updated_at` by a millisecond, as a real cycle publishes a new one, so the page sees the cycle it asked for.
  The usage guard works in every scenario: its verdict is the real `agent/guard.py` on the fake
  limits and the dev settings, so arming it or changing a cap shows at once. The `guard` scenario
  arms it at the default caps with the session past its cap, and fills a folder of its own with
  sessions that were told and one that waits, so the Settings card has everything to show. Its
  one-click setup works on a sandbox (`dev_setup`): the real `agent/setup.py` with a fake exe, a
  settings file in the dev folder and a `claude` kept in memory, so Install and Remove can be
  clicked through and nothing under `~/.claude` is read or written.
  `--db PATH` serves `/api/analytics/*` and `/api/export` from that usage database through the same
  read-only opener the app uses (`server.open_statistics_store`: the file is never created and never
  upgraded, so a copy from an older schema answers `503` until the current app has opened it once);
  **pass a copy** anyway, since opening a WAL database leaves `-wal` and `-shm` files beside it.
  Its stored usage readings are old, so the pacing page shows only the fake state's current
  readings. Without `--db` a synthetic history
  (about 40 000 requests over a year, with sessions, tools, errors, pull requests and usage
  readings that lead up to the fake limits) is built in memory, so every page has data.
  `--theme nostromo`, `night_city/edgerun` or `gates/blue-light` sets the theme the page starts
  in (a theme without a variant gets its default one). `make_server(..., clock=None)` takes a callable
  that returns the current time; the synthetic history, the fake state and the API's report clock all read
  it, so a test pins the date (the command line uses the time quantised to the minute).
  About's supporters list (#121): `make_server` serves `DEV_SUPPORTERS`, a made-up list, unless `live_supporters=True`;
  the command line fetches the live list, as the app does, unless `--offline`. Every test and probe gets the made-up
  list (the dev servers they start on the command line pass `--offline`), so nothing they start leaves 127.0.0.1. The
  two a test starts also run under `tests/net_guard.py` (`python tests/net_guard.py -m usage_monitor.ui.devserver`),
  which names each step off loopback it refuses on their stderr, and the test fails on any.
  `--update-demo [ok|stall|fail|unknown]` (#58; `ok` when no mode is named) offers a made-up release, 9.9.9, that
  installs in place (the banner and Settings → System offer it). *Install update* runs a made-up update
  (`devserver.UpdateDemo`): a timer fills a real `update_check.UpdateProgress` (21 MB in 64 KB blocks over about 12 s) and
  `/api/update/status` answers it, so the route and the page read what they read in the app. It never calls
  `apply_update`, opens no network connection, writes no file, starts no helper and never exits. `ok` ends in
  `restarting` and stays there (a real monitor closes then: stop the dev server to see the page lose it); `stall` stops at
  37 % and fails with `timeout` after 60 s, the real socket timeout; `fail` fails the SHA-256 check; `unknown` sends no
  size. A failed run can be started again. Its clock, sleep and thread are injectable (`UpdateDemo(mode, clock=,
  sleep=, spawn=)`), so a test runs it at once.

## Languages (#87)

Chris's rule (2026-11-21, epic #49): English by default, plus French, Spanish and Turkish. The app follows the Windows
display language when it is one the app offers, and falls back to English. `usage_monitor/i18n.py` (no UI imports)
holds the rule; the localization tickets (#86 to #109) filled the catalogs and moved each surface's text into them.
How to add a string or a language, step by step: `CONTRIBUTING.md`, "Text and languages".

- **Offered.** `i18n.OFFERED` is the list Windows' language or the setting may pick: all four languages since #107. A new
  language joins it in one change with its `[Languages]` entry in `installer.iss`, which moves into the release build
  ("Installer and uninstaller", below; a test holds the two lists equal), once its catalog is whole and its checks pass in
  every theme (#108). It ships as a draft and is fixed from feedback (Chris, 2026-11-21; a native read is welcome, not a
  gate). Until then it is not in the list, so a half-done catalog is never shown. A dev instance can show any catalog language with `USAGE_MONITOR_LANG=<id>`
  (honoured only with `USAGE_MONITOR_DEV_INSTANCE=1`). `USAGE_MONITOR_OFFER=fr,es,tr`, on the same condition and never in
  the installed build (the dev server takes it too), offers English and those catalog languages in that process, so a
  language not offered yet can be tried with its keep-or-revert trial (#115); `en` alone offers English only, as the records
  of English Settings were made (no Language row); it shows nothing by itself, and
  `USAGE_MONITOR_LANG` still wins over the setting. The resolver, the locale source and the server read `OFFERED`
  and `WALK_DISPLAY_LANGUAGES` when they use them, so the change (or a test) that sets them reaches all three; only the
  `i18n.ENGLISH` constant takes the list at import.
- **Detection.** Only the first entry of `GetUserPreferredUILanguages(MUI_LANGUAGE_NAME)` counts (fallback
  `GetUserDefaultUILanguage`, named by `LCIDToLocaleName`). Setup reads `GetUserDefaultUILanguage`, Windows' display
  language (#103). The two are the same language, so the app and Setup agree, except when the first preferred language
  is not the display language: one moved to the top without its display pack, or a change not applied until the user
  signs out. Then the app follows the list and a first install by hand follows the display language (#108 checks it on
  a real profile). `WALK_DISPLAY_LANGUAGES = True` would take
  the first offered language anywhere in the list instead (#86's other choice). Never `locale.getlocale()` or
  `getdefaultlocale()`, which report the regional format, not a language. The app makes its reader
  (`i18n.LazyWindows`) and reads Windows on first use, when the log is set up, and reads the display languages only
  once: a change signs the user out. A call that fails (an error code or an exception), or a reader that raises, reads
  as nothing, so the app runs in English. `Win32Language` logs the first failure of each call as a warning;
  `LocaleSource` logs a reader that raises each time.
- **The setting.** `language` is `system` (the default), `en`, `fr`, `es` or `tr`, checked by both `settings.py` and the
  server's `SETTING_SPECS`. A language that is not offered yet is stored, so the release that offers it picks the
  choice up. Until then it reads as `system`, and the locale reports it as `system`; the `settings` block of
  `/api/state` still shows the stored value. While a language trial is open (#115, below) every locale source (the
  app's, the server's own and the dev server's) reads the trial's choice first (`language_trial.choice`), and
  `language` keeps the kept choice until Keep.
- **The locale.** `i18n.Locale`: the setting as read, the language in use, the language `system` resolves to, the
  format tag, the clock and the offered list. English keeps today's en-US formats and 12-hour clock. French, Spanish
  and Turkish take Windows' regional format when it is of the same language (fr-CA, es-MX), else fr-FR, es-ES, tr-TR,
  and Windows' own 12/24-hour clock (`LOCALE_SSHORTTIME`). `MonitorApp.locale` (an `i18n.LocaleSource`) reads Windows;
  WM_SETTINGCHANGE "intl" makes it read the regional format and the clock again. The server takes it as
  `locale_provider`; without one (tests) and in the dev server the setting and `USAGE_MONITOR_LANG` decide, with no Windows.
  No test depends on this PC's language: an autouse fixture in `tests/conftest.py` gives every test a reader that
  knows nothing and drops `USAGE_MONITOR_LANG` and `USAGE_MONITOR_OFFER`. One smoke test reads the real Windows calls
  and checks only their shape.
- **Formats (#91).** `usage_monitor/formats.py`, standard library only. English keeps today's US formats byte for byte:
  each English branch is the code its callers had (`tests/fixtures/formats_english.json` holds both), and English never
  reads the CLDR data. French, Spanish and Turkish follow `Locale.format` through `usage_monitor/cldr.py`: CLDR 47 from
  Babel 2.18.0 for every CLDR region of the three languages, each region kept as its differences from the language's
  base, and a tag with no region of its own takes the base. `Locale.clock` picks CLDR's 24-hour or 12-hour pattern.
  `cldr.py` is generated, never edited by hand: `python tests/cldr_gen.py` writes it on a dev PC with Babel 2.18.0
  (CLDR 47), and `--check` exits 1 when the committed file differs. Babel is a dev tool only: the app never imports
  it, and the generator's tests in `tests/test_cldr.py` skip where Babel 2.18.0 is missing (CI). A number symbol the
  generator does not know stops it. Three fields Babel does not keep are rules in the generator, each with its source:
  minimum grouping digits (es-ES `1234` but `12.345`), the plain `$` for US dollars (Chris), and a U+00A0 between a
  currency code and a digit. Where the page's data differs from Babel's, the widgets follow the page (#111): five more
  rules (`PAGE_RULES`), each with Babel's value and ICU's, as node's `Intl` writes it on ICU 77.1 and 78.2 (a Babel
  that gives anything else for one stops the run): es-AR's and es-CO's `$ 5,96` (a U+00A0 after the `$`), es-GQ's sign
  first (`$5,96`), fr-MA's `.` group and its `a.m.` and `p.m.`, and tr-CY's day period after the time on the 12-hour
  clock (`4:12 ÖS`). An amount with a currency takes the tag's currency decimal and group, which CLDR sets
  apart for fr-CH (`5.96 $` but `1 234,5`, as Windows' ICU writes them). The pseudo-locale takes English's shapes with
  two changes: numbers grouped with U+202F and a U+00A0 before `%`; it keeps English's 12-hour clock. Rounding stays
  with the caller: `number` and `percent` take the digits the caller rounded to. `tight=True` drops the space beside
  the sign for the boxes sized for English's figures, and the one between a `$` and a minus too (es-PY's `$-5,96`, as
  the page's tight writes it, #111); a currency code keeps its U+00A0. Nothing reads the process
  locale: `tests/test_formats.py` parses the package, `main.py`, `update_check.py` and `version.py` and fails an
  import of `locale`, a `setlocale`, `getlocale` or `localeconv` call, or a `strftime` format that names a weekday, a
  month, a day period or the zone (the agent modes' English `Mon 09:00` in `agent/status.py` is the one listed
  exception). The widgets, the tray tooltip and the alerts write their numbers, percents, clocks and weekdays this
  way. The view model's, the tray tooltip's and the tray menu's words come from the catalog since #93, Nostromo's own
  words since #94, Night City's since #95, Gates' since #96, the toasts' and the alerts' since #97 ("Toast and alert
  words", below). The alerts read the app's locale on each evaluation
  (`AlertEngine(settings, locale_provider=)`, English without one or when it fails); English alerts keep their trailing
  `USD`, other languages write each amount with the plain `$` (US dollars) or the currency's code. The dashboard has its
  own: `webui/formats.js` (`window.MonitorFormats`: `make(locale)`, and `active()` from the `monitor-locale` meta),
  loaded before every other page script. English keeps the page's own shapes (`tests/fixtures/webui_formats_english.json`
  holds them), the pseudo-locale takes them with the same two changes, and French, Spanish and Turkish go through `Intl`
  with the format tag, so the WebView's own CLDR data; US dollars are the plain `$` (`narrowSymbol`), and any other
  currency is written with its code, as `formats.py` writes it (`5,96 CAD` in fr-CA, where the local symbol would be the
  same `$`; English keeps Intl's `CA$5.96`). Its `number`, `percent`, `usd` and `compact` take the caller's digits too,
  and `tight` drops the space beside `%` and `$`; where Spanish has no compact unit for a count (10^9 to 10^10, written
  in millions) `compact` writes the unrounded count (`2254 M`, never `2250,00 M`). `app.js` writes every number, percent
  and dollar through it (`FMT`), the figures in its sentences, charts, alert levels and pending notes too (`TOP 00,00 $`
  until the daily chart's figure comes); English keeps its own text where it was odd (a tile's `$-123`, `$1000.00` for
  cents that round up to a thousand), and the odometer's separators are the locale's group sign. The month-by-month
  chart's label column grows to its widest label (fr-CA `JUILL. 26`), never under English's 64 px. The cost
  tiles and the big cost figure are the page's boxes sized for English's figures: their dollar is tight. A compact
  figure keeps CLDR's space before its unit, so French's `99,9 k$` has seven characters where English's `$99.9K` has six
  (`tests/budgets.py` measures them with `PAGE_MONEY`, which `test_webui.py` holds to the page in every format tag,
  with the `$` on either side, since the boxes count characters). Spain's format writes `99,9 mil$`, nine. Outside
  English the page makes the room such a figure needs (#112, the owner's Q1 (a), 2026-12-10: "Longer words" below), so
  the money boxes' budget there is `MONEY_ROOM` (9), and English keeps six. Dates and times are the page's local time: English
  writes them as it always did, in capitals and on the 12-hour clock (`WED 7:39 PM`, `OCT 21`); French, Spanish and
  Turkish take `Intl.DateTimeFormat` for the tag on the monitor's clock (`hourCycle` from `Locale.clock`), the hour as
  wide as the tag's own short time writes it (`09:05` in fr-FR, `9:05` in es-ES, as CLDR's `Hm`), and `app.js` sets
  them in its capitals with `FMT.upper` (`SAM. 16:12`, Turkish `NİS`); a month alone takes the form a date writes, as
  `formats.month` does (`ene`, not es-CL's stand-alone `ene.`). `charts.js` takes the calendar's month and weekday names
  from `MonitorFormats.active()`, English's on a page without the layer. Durations (`fmtRemain` and the ages) are CLDR's
  narrow units in French and Spanish (`2J 3H`); Turkish's are its reader's units (`3SA 27DK` for 3 hours 27 minutes,
  where CLDR writes `3S 27D`; #106, `READER_UNITS` in `formats.py` and `formats.js`, written without Intl), with the widgets'
  parts, so the page's countdown is `render.model.format_countdown`'s (under a minute the page still says `NOW`); they
  come from `Intl.DurationFormat` where the WebView has it, else from each unit through `NumberFormat`, joined as a unit
  list (D14 of #91's plan: the two must write the same text, and `DURATION_FORMAT = false` in `formats.js` would write
  them all the second way). English keeps `2 D 3 H`. Lists are English's `X, Y and Z` (no Oxford comma), else
  `Intl.ListFormat`'s; `plural()` keeps English's `s` rule for its English words, with the locale's number. `motion.js`
  reads and writes a rolling figure in the page's group and decimal signs, a sign-first percent too (`34,5 %` rolls as
  34.5; outside English a group sign counts only between digits), and an amount in the currency's own decimal sign
  where CLDR sets it apart (fr-CH's `1 107.50 $` rolls and ends on its point); Gates sets the small percent sign on the
  side the language writes it (`%34`). V2:
  `tests/webui_cldr.js` writes the page's formats in every format tag over a grid (real codes, EUR and CAD, as well as
  one Intl refuses), and `test_webui.py` holds them to
  `formats.py`'s and `casing.py`'s, except a list of known differences, each with its tag, field, both values and both
  versions. Since #111 the rows #91 found (es-AR's and es-CO's space after `$`, es-GQ's sign or code first, fr-MA's
  `.` group and `a.m.`, tr-CY's day period after the time, and es-PY's tight `$-5,96`) follow the page, the same on
  ICU 77.1 and on Chromium's ICU 78.2 data (VS Code's Electron). One row is left, and it is a node build's, not the
  page's: CI's node 20 (ICU 78.2, full data) writes fr-MA's day periods as `AM`/`PM`; it is listed for that node
  only, and a listed row is checked as still different only on the versions it was seen on. Seen on node 24.13 (ICU 77.1, CLDR 47.0): in every 12-hour clock `Intl` writes
  U+0020 where CLDR's patterns put U+202F, and ICU's Spanish day periods hold U+00A0 where Babel's hold U+202F. On
  ICU 78.2 (CLDR 48.0, CI's node 20.20) `Intl` writes U+0020 inside Spanish's day period too (`p. m.`):
  V2 lets U+0020, U+00A0 and U+202F differ inside or beside a day period, and nowhere else (the widgets draw U+202F as
  U+00A0, so the clock reads the same). CLDR 48 also writes the page's compact dollars otherwise: Turkish's and es-MX's
  `$` first (`$1,2 B`, CLDR 47 `1,2 B $`), Latin American Spanish's thousand as `k` (CLDR 47 `K`) and fr-CA's with a
  space before the `$` (`1,2 k $`); the tests take the money boxes' sign on either side, and list by CLDR version the
  forms they pin.
- **Letter case (#91).** `usage_monitor/casing.py`: `upper`, `lower`, `capitalize` and `cased` by the language's rules,
  so Turkish (and Azerbaijani) give `İ` and `ı` and never a combining dot (U+0307); every other language gets Python's
  own. A name in capitals is cased with the words by the language's rule (`HAİKU` in Turkish, Chris's decision); in
  lower or sentence case it keeps its own letters (`Claude Instant`, never `ınstant`). English keeps its old quirks byte
  for byte. Ids (limit kinds, keys, the guard's identity strings, tags, currency codes) keep the plain calls:
  `tests/test_casing_sites.py` lists every bare call allowed in the files the widgets', the tray's and the alerts' words
  come from (render/model.py, app.py, data/alerts.py, data/identity.py, data/usage_api.py, formats.py) and Nostromo's
  and Night City's skins, whose own calls moved to `casing` in #94 and #95 with no bare call left, and Gates' (#96),
  whose two English name quirks (`gates._english_name`, Q4) are its listed calls. `tests/test_locale_surfaces.py` draws
  every
  theme, state and surface in Turkish and finds no U+0307. On the page, `formats.js`'s `upper` and `lower` follow the
  same rule (for a language or a tag; the page's language when none is given): `app.js` cases a name in capitals by the
  page's language (`FMT.upper(name)`: a model, a plan, a surface), English words by English's (`FMT.upper(text, "en")`,
  until the text tickets #98 to #101 give each its catalog's language), and theme and accent names English's (they
  stay names, #102). `test_webui.py` lists each bare case call `app.js` may make. Each one cases an id, never words, by the plain
  mapping on purpose: a currency code, a severity, a colour's name against its id, an export format, an accent id. Three
  of them reach the page as text made from an id: `PREPARING CSV…`, an accent button's three letters, and a currency
  code Intl does not know.
- **Catalogs.** `webui/i18n/<lang>.json`, shared by Python and the page. `en.json` is the source of truth: a key missing
  from another catalog shows its English text, and the lookup says it came from English (`Catalog.text()` and
  `plural()` return an `i18n.Text`, a `str` that knows its `.language`), so the caller marks it `lang="en"` and cases it
  by English rules. Keys are stable dotted names; placeholders are `{named}`; plural entries are objects keyed by the
  language's CLDR categories (en and tr: one, other; fr and es: one, many, other), and an English entry behind another
  language follows English rules. On the page a value that ends in a full stop, filled where the string puts its own full
  stop right after the placeholder, loses its own (`oneStop` in every catalog fill, #126's recheck: French's short months
  end in one, `1 déc.`), so no sentence ends in two. Strings are plain text: no tags, no entities. Commands and paths are placeholders,
  inserted after any case change, with `tCode()` (a block) or `tPath()` (in a sentence): `lang="en"`, `translate="no"`
  and `.nm-path`'s `text-transform: none`. Names (models, plans, folders, sessions, tools, Claude Code) go in `tName()`:
  `translate="no"` only, with no `lang` of its own, so the theme's capitals reach them by the page's language (Chris's
  decision on #91: Turkish `HAİKU`). A running update (#58 on Settings, #114 in the update banner) takes its words from
  `settings.update.progress.*` (natural case: Nostromo and Night City set the chips and the status line in capitals in CSS, the sizes line as written);
  its sizes are the language's numbers inside the catalog's words, and "MB" is a word of the string, for a translator to
  abbreviate as the language does (French `Mo`). The rest of the update flow is #97's: `settings.update.*` (the System
  card's "Check for updates" row, its three buttons and the line under them: `row`, `button`, `offered`, `status`,
  `failed.<check|install|skip>.<reason>`) and `banner.update.*` (the update banner), in natural case like #58's:
  Nostromo and Night City set the buttons, the row's title, the banner's heading and the lines in capitals in CSS
  (Nostromo the banner's sentence too; the row's help stays as written), and Gates shows them as stored. What a click
  said is a line,
  `tLine(key, values)`: its text and the language it came from, so the element showing it (`#set-update-status`,
  `syncUpdate`; the banner's `.nm-status`, in its markup) carries `lang="en"` when it is English on another language's
  page. The banner's `aria-label` (`banner.update.label`), like #58's progress bar's, is an attribute and stays unmarked
  (as below), until the language's catalog has the key. Since #100 the status line names a setting by the catalog's
  `settings.setting.*` (`SETTING_WORDS`) and the card's title and meta are `settings.*` ("The form pages' words (#100)").
- **The page.** `_send_index` writes `<html lang>`, the `monitor-locale` meta (the locale as JSON) and the catalog's
  `<script src="/static/i18n/<lang>.js">` before `charts.js`, and fills the shell's own words, all before the theme,
  which can give up on a page it cannot resolve. A marked element holds text only: `data-i18n="<key>"` replaces its
  text, and `data-i18n-title`, `-aria-label`, `-placeholder` and `-alt` set that attribute; marks are written with
  double quotes. English text filled into an element on another language's page gets `lang="en"`, unless the element
  names a language already; an attribute filled with English is not marked. A key no catalog has, a mark the server
  cannot read, and a marked element that holds markup stay as written and are logged. In English the page is
  `index.html` with its metas filled (and the theme's attributes on `<html>`). Since #98 the shell's own words are marks
  (the Refresh button and its title, the link word and the data age it shows before the first state, the nav's label,
  kicker and page names, each name in a `<span>` beside its number, and the colour heading); the product name `CLAUDE USAGE
  MONITOR` stays as written and unmarked, and #86's brand mark `// ONBOARD COMPUTER` is `shell.brand.mark`, kept as
  written in every language. The server builds the catalog script
  from the JSON (`window.MonitorI18n = {language, strings, fallback}`), so each catalog exists once and
  `script-src 'self'` still holds. `app.js` reads the locale from the meta (`LOCALE`) and the catalog (`I18N`), never
  `navigator.language`, and words text with `t()`, `tHtml()` and `tPlural()`. `tHtml()` escapes everything except a
  value made with `markup()`, which only `app.js` can make (it is known by a prototype nothing from outside has).
  `tPlural()` uses the page's own copy of the CLDR rules (`pluralCategory()`), so a WebView with other ICU data cannot
  disagree with the app. A key is a literal string in its call and the values are an object literal written there, so
  `test_webui.py` checks each call against `en.json`. No page script (`app.js`, `charts.js`, `formats.js`, `motion.js`, the themes')
  may format in the browser's own locale (`toLocale*()` or `Intl.*()` without a locale) or read `navigator.language`;
  `test_webui.py` checks them all.
- **A new locale.** When `/api/state`'s `locale` has another language, format or clock than the page, the page
  reloads. It never does when it could not read its own locale. Before reloading it leaves a mark in `window.name`,
  which belongs to the window and ends with it (`app.js` keeps nothing in browser storage, #54), and a page that
  arrives in the marked locale clears it. So only a reload that failed to bring the page into its locale holds back
  the next one for that locale, and a server that kept serving another locale cannot loop the page. The Language
  setting shows once a second language is offered, or when a dev instance shows one that is not: "System default (…)"
  naming what it resolves to, then each language named in itself. Its Apply button saves the choice, and the state
  that follows brings the reload; until then the list keeps the pick. The list and the button sit under the row's words. During a language trial (#115) a page whose
  window the monitor is closing (phase `reopening` or `reverting`) does not reload; with no window to reopen (a
  browser, the dev server: phase `showing`) it calls `FX.boot.forget()` first, so the opening plays again.
- **The language trial (#115).** A change that shows another language, format or clock (`language_trial.same_display`)
  is tried before it is kept; one that shows nothing new (System resolving to the language already shown) is saved
  quietly, as before. The choice goes into the runtime key `_language_trial` (never saved, so a restart, a crash or an
  End task goes back), the whole app follows it at once, and the monitor reopens the dashboard on Settings ("Dashboard
  process"). Once no opening is up and its overlay has left the screen (`mon:boot-done`, then the overlay hidden or taken
  out, `TRIAL_OVERLAY_MS` at most; a task later), the page shows a modal prompt in `#screen` (`#language-trial`,
  `role="alertdialog"`, the page behind `inert`, focus on Keep, no live region): `language.trial.title` and the ticking
  `language.trial.body` in the new language and, when they read otherwise, in the previous one (its words come in the
  trial's view, marked with its `lang`; the language's name in itself, `translate="no"`); Keep and Revert each carry the
  previous language's word on a second, smaller line. Tab cycles the two buttons, Enter on the dialog keeps, Esc
  reverts, a held key's repeat is ignored. Until the prompt opens, Enter, Space and Esc are cancelled as they go down:
  they end the opening only, and Chromium makes no keypress of them, which could reach the page after the prompt opened
  and click Keep. The page posts `shown` once the prompt is on screen and the page visible (after `allow_focus`
  answered, or `FOCUS_WAIT_MS`), and `hidden` when it is hidden; the countdown (`COUNTDOWN_S`, 15 s) runs in the monitor only
  while the prompt is seen, and the page never reverts by itself (at 0 it shows 0). Keep saves `language`. Revert, Esc,
  the countdown, a prompt not seen within `SHOW_LIMIT_S` (45 s), or a reopened window that fails go back and reopen
  the window (a failed one opens the dashboard again the usual way); closing the window goes back with no reopen.
  The prompt's sheets: a block after each look's `.nm-update` rules (scrim z 65; its buttons grow, no hover or press
  rule, no animation). Route and view: "Local API", "The language trial".
- **Case** (the rule the dashboard tickets, #98 to #101, carry out). Dashboard strings are stored in natural case:
  Nostromo's and Night City's capitals come from CSS `text-transform`, and an SVG label's from `tUpper` (the text in its
  language's capitals, `FMT.upper`, its values filled in after, so a figure keeps its own case); Gates shows strings as
  stored. #98 did this for the shell, the header, the sidebar, every page's heading and banners, Overview, Limits and the
  cards elsewhere that share their code (Cost's value and credits cards). Nostromo gained `text-transform: uppercase` on
  `.nm-uplink`, `#data-age`, `.nm-refresh` (a button takes the browser's own `none`, not its parent's case), `.nm-kick`,
  `.nm-menu a`, `.nm-health .nm-kv` and `.nm-h1`, and Nostromo and Night City on `.nm-remain .l`; Night City set the
  others already. Gates' own wordings are `page.gates.*` keys (its link words, `Updated {age} ago`, `Updated --`,
  `Tokens / min`, `-- / Hour`) that `app.js` writes when the look is Gates (`gatesLook()`: `data-theme` on `<html>`,
  which the server writes into the first paint), so Gates shows its own words from `app.js`'s first render (`init`'s
  `renderFirstChrome`, before any state), and every look its own word over the colour switch (#82: `COLOUR_SWITCHES`,
  ACCENT where the shell says PHOSPHOR, Nostromo's word). Until then the served shell shows the shell's own words in every
  look (the server fills them from `header.link.loading`, `header.age_none` and `nav.colour.label.phosphor`): with motion
  on and a Gates boot due, the boot curtain (`html[data-fx-boot]`) hides them; with reduced motion, or once the boot has
  played, they show for a moment. #99 did the same for Cost & value, Efficiency, History and the charts' own words:
  Nostromo and Night City gained `text-transform: uppercase` on the windows table's row labels and its "Not open" cell
  (`.nm-card[data-card="windows"] .nm-table td.lead`, `td.nm-closed`) and on the not-priced list's "None" (`.nm-supp li.nm-none`), Nostromo on
  the pipeline's rows (`.nm-card[data-card="pipeline"] .nm-kv span` and `.nm-kv b:not(.nm-data)`: LAST ERROR's text, marked
  `nm-data` only while an error is shown, stays as it came, as before). Two more change nothing today and are there on
  purpose: Night City's `.nm-kv b.nm-data { text-transform: uppercase }` repeats its `.nm-kv b`'s own capitals, and Gates'
  `text-transform: none` on the three markers restates what Gates gives (it sets nothing in capitals); each is where its
  theme styles the markers (every class the markup uses is styled by every theme) and keeps their case should the rule
  they sit under change. These rules use classes, attributes and `:not()` only, the selectors `tests/css_case.js` reads.
  The pipeline's link row is `linkLine`'s (Gates' words in Gates). Of the
  charts' words, only the calendar legend's were in capitals in the code: `charts.js` writes them in their language's
  capitals (`tUpper`'s rule), and since #101 Gates shows the catalog's words as written (below); the tool mix's "N other
  built-in tools" row is natural case, its capitals from CSS. #100 did the same for Settings (the guard card and the
  theme picker among it), the sign-in help and About, with four rules: Nostromo and Night City on the switches' words
  (`.nm-toggle .lbl`), Nostromo on the guard card's rows (`.nm-card[data-card="guard"] .nm-kv span:not(.nm-data)` and
  `.nm-kv b:not(.nm-data)`: a session id, a folder and a bare version are `nm-data`, as written in Nostromo and Gates, in
  capitals in Night City as before) and on About's authors line (`.nm-authors span`, `.nm-authors b`). What CSS cannot
  case is written in the look's case by the page (`lookCase`): a list's choices (a `<select>`'s popup is the browser's own
  and may not take `text-transform`) and a box's placeholder (an attribute), in their language's capitals outside Gates and
  as stored in Gates (`Auto`, `Off`, what Gates showed), and again when the look changes (`syncOptions`, which reads only
  `select[data-key]`: #87's Language list names each language in itself and is left alone); an English choice on another
  language's page carries `lang="en"`.
  #101 took `gates.js`' re-casing out (its word lists and every case call but a swatch's hex): Gates shows what the page
  stores, in every language, and where the page wrote capitals in code it writes Gates' own case, never by a word list.
  `lookFmt()` gives the dates (`FMT_N` in Gates: `MonitorFormats.make(LOCALE, {names: "natural"})`, English's weekday and
  month names in natural case, `Wed`, `Oct`; other languages' `Intl` names are natural already; `make(locale)` is byte for
  byte as before), `lookUpper(text, lang)` a word it sets in capitals (as written in Gates, `FMT.upper` elsewhere), and
  `labelCase(text, name)` English's identity text from the data layer (a limit's label, a kind's words, a plan, the
  pipeline's plan, a velocity code, an unknown window's id or accent's letters): its first letter up and the rest down by
  English's rule through the formats, a word of the limit's scope name with a capital after its first letter kept as given
  (`API weekly`, `GitHub weekly`; the name as the data gives it, so a legacy codename's scope, which the data layer
  title-cases, keeps none: `seven_day_api` reads `Api weekly`), a K, M, B or T straight after digits kept (`Sonnet 1M`).
  Model, surface and tool rows show their names as given (`WebFetch`). Attributes keep today's capitals (the owner,
  2026-12-04): the date helpers and `fmtRemain` take `attr`, and a dated chart tip is built twice in Gates, its
  `aria-label` in today's capitals and `data-tip-look` in Gates' case, which the tooltip shows (`bind`'s `textOf`:
  `data-tip`, then `data-tip-look`, then `aria-label`). `charts.js` reads the look at each draw (`MonitorCharts.setLook`:
  its months, weekdays, January and the calendar legend). The status line is written once, as stored, in every look
  (`S.status` is `{html, lang, error}`; no `syncStatus`), so Gates' English shows names and Python's text with their own
  capitals (`Saved Night City`, `NoneType None`: the owner's change, 2026-12-04,
  `tests/fixtures/gates_status_approved.json`). The brand is stored `Claude Usage Monitor` and `// Onboard Computer`
  (`shell.brand.mark`; `nostromo`'s `.nm-brand` sets capitals, as `night_city`'s did), and the server marks it `lang="en"
  translate="no"` on another language's page, so a Turkish page draws no dotted İ in it. The sidebar's three letters
  (`nav.colour.short.*`) are stored as Gates shows them (`Sys`). Gates before its first state now shows at once what it
  shows once its state is in.
- **The page's words (#98).** The shell, the header, the sidebar, every page's heading and banners, Overview and Limits
  take their words from the catalog: `shell.*` (the shell's marks), `header.*` (the link word by status code, `lost` when
  the monitor does not answer, and the data age), `nav.*` (the health box, the colour heading, and the sidebar's colour
  buttons: `nav.colour.title.<id>` words an accent or a phosphor from its id, `nav.colour.short.<id>` Gates' three
  letters, each button marked `lang="en"` while its tooltip or Gates' letters on it are English on another language's
  page; `night_city`'s cuts of its variant names stay its own, names marked `translate="no"` off English since #102),
  `heading.<page>.title` and `.sub`,
  `banner.stats.*` (the problem and stale banners), `stats.*` (the problem lines, the cards' short lines, the reasons),
  `limit.*` (shared by Overview's limit cards and Limits' pacing cards), `overview.*`, `limits.*`, `plan.unknown`,
  `ratio.*`, `format.now` and `page.gates.*`. No key is also the start of another (`a.b` and `a.b.c` never both:
  `test_i18n.py`). Text set with `textContent` is a line (`tLine`: its text and the language it came from), and its
  element carries `lang="en"` when English stands on another language's page (`markLineLang`, `lineLangAttr`). An
  element a theme's entrance animates (the directors' selectors: `.nm-h1`, `.nm-sub`, `.nm-tag`, `.nm-ttl`,
  `.nm-meta-t`, `.nm-mrow .k`, `.nm-kv-grid .nm-kv b`) holds its words as its own text, never in an inner span, since
  Nostromo's typer and Night City's decoder read only the element's own text: `tHtmlLine` gives such an element its
  markup and language, and `lineAttrs` puts `lang="en"` and, for a name (`nameLine`), `translate="no"` on the element
  itself, off English only, so English's markup is as it was. A name inside one of these sentences (the cost card's plan,
  Claude Code in the no-activity line: `nameInLine`) is plain text in English, as English drew it (a span of its own splits
  the text run and moves its glyphs a sub-pixel), and `tName`'s span (`translate="no"`) elsewhere. Gates' English writes
  the plan's name as the other looks do since #101 (the bare span `gates.js` re-cased is gone; nothing styles it); the
  update banner keeps `tName`'s span in English, as #97 wrote it. A
  report's failure is worded by the page where the page knows it
  (`statReason`): no answer is `lost`; each of the five reasons the statistics routes answer with (501, the two 503s, 500
  and 401) is known by the answer's `code` (#102, `STAT_CODES`, in every language) or, from an answer without one, by its
  text (`STAT_ERRORS`, which a test holds to `server.py`), each only with its own status; any other text the monitor sends
  (a query it refused, a report it does not know: `e.sent`) is shown as it came, Python's English, marked `lang="en"` on
  another language's page; `HTTP {status}` names only an answer with no text. So English reads as before for every answer
  (`page_words_english_more.json` holds the 400 and 404 texts). A reason is one placeholder in a whole sentence. `fmtRemain(ms,
  inSentence, attr)` keeps the badge form (`3 H 27 M`, `NOW`; in Gates the sentence form's units, `3 h 27 m`, and an
  attribute's in today's capitals, #101) and has a sentence form, its units in lower case (`In 3 h 27 m`, `format.now`). In English a limit's tag is its own label (the
  identity string); another language names it from its kind and scope (`limit.name.*`). A plan whose sign-in names no
  subscription shows `plan.unknown` (`planWords`, #90's hand-off): a catalog word, not a name, so the cost card never marks
  it `translate="no"` and marks it with its language where that is not the plan line's. `ratioNote` stays plain text,
  since Cost escapes it. The forecast's end label on a limit's chart (`limits.chart.end_label`) and the surface bar's tips
  (`limits.surfaces.tip`) are keys too, so the label takes the language's percent as its tooltip does.
  The pacing card's hidden sizing texts come from the story keys, with the language's clock of noon and its `00.0`.
  English is unchanged on screen, byte for byte in every look, as `tests/fixtures/page_words_english.json` holds it
  ("Test tools"); the one difference is Gates before its first state, which shows its own words from `app.js`'s first render
  instead of the shell's capitals until `gates.js` arrived. One deliberate change, attributes only (Chris on #98,
  2026-11-27): every Overview card subtitle (`.nm-meta-t` on the Overview's cards, the cost card's daily chart's too) carries
  its full text in a `title` in every language (`metaAttrs`), so a subtitle English's own rule cut with "…" could be read;
  nothing on screen moved (#118 since moves a subtitle that does not fit under its title). The title is the subtitle's own words
  in every look, Gates' case in Gates (the cost card's `Oct 1 - Nov 1 · at list prices`: `app.js` writes it so since #101),
  so the tooltip says what the card shows.
  Both records gained those titles, derived from the records, not re-recorded. Three English forms changed that cannot
  show: the one forms of `limits.fact.value.days` and `.hours` (`1 day`, `1 hour`; the windows are 5 hours and 7 days)
  and of `ratio.scaled` (a cell of one month is never scaled).
- **The statistics pages' words (#99).** Cost & value, Efficiency, History (with its export card) and `charts.js`'s own
  words take theirs from the catalog: 327 keys, 32 of them plural, in `window.*` (the six report windows' row label,
  segment word and phrase, and `window.not_loaded`), `cost.*`, `efficiency.*`, `history.*` (each page's cards, toolbars and
  the 44 one-line explanations, `*.why.*`), `chart.*` (a chart's fallback name, a ring's `{percent} percent`, a bare row's
  `{label}: {value}`, the calendar legend's `Less` and `More`), `stats.no_activity.*`, `format.range` (`{start} to {end}`)
  and `format.span` (`{start} - {end}`, which a language may write with an en dash). Six of #98's keys are reused where the
  words are the same (`overview.cost.price_unknown`, `.your_plan`, `.ratio_label`, `.basis`, `limits.credits.title`,
  `.meta`), their notes widened. The code's tables over ids (`WINDOW_LABEL`, `WINDOW_SEG`, `WINDOW_PHRASE`, `WHY`, the
  comparisons, the metrics, the folder modes) are one literal key a line; `statTile`, `statBlock` and `seg` take lines;
  a plural sentence with markup is `tHtmlPlural`. Plurals follow the page's CLDR rules, the form chosen by the number shown;
  where English wrote no singular (`1 requests measured`, `1 other built-in tools`, `Daily cost heatmap, 1 days`, `over the
  last 1 days.`, `1 requests`, `1 output tokens`, `1 active days`, `1 tokens, all time`, `IDLE, 1 FILES`, `and 1 more,
  smaller`) English's one form is its other form, as today, and the note says so. A comparison's unit is a plural key chosen
  by its figure as shown (rounded: 1.96 shows as 2.0 and takes 2's form; `compareFigure`), which is an element of its own.
  Names stay as written: Claude Code is `{product}`, Haiku `{model}`, `/compact` `{command}` (in `i18n.COMMANDS`, so the
  catalog check refuses it written inside a string); a session's title, a folder, a model, a tool, an MCP server and an
  effort level (Claude Code's own setting values, owner question 1) are marked `translate="no"` off English (an element's
  own mark; a bar chart's row label through its `name`, which `charts.js` writes on the `<text>`), and English's markup is
  as it was. Since #102 the reports send ids with no English name (effort's
  `default`, a folded `other` row, the folders `(unknown)` and `(temp)`) and no comparison label: the page words them
  (`ROW_WORDS`, `efficiency.effort.default`, a word and never a name, marked `lang="en"` where the catalog lacks it; outside
  English an id row's tooltip leaves the id out; a comparison by its key, an unknown key as it came).
  LAST ERROR (marked `nm-data` while an error is shown, and `lang="en"`) stays the monitor's English; the save dialog's
  error is worded by its code outside English (#102). The export line is one catalog sentence each time:
  `S.exportStatus` keeps `{html, lang, error}`, and `setExportStatus` marks the line's language (`markLineLang`); a path,
  a file name and Python's error are `tPath` (`lang="en" translate="no"`), and a phrase of the page's own in the line (the
  file you chose, a reason) is `exportPhrase`, the same span with its language and no `translate`. A download the browser
  could not make shows the browser's own words (`Failed to fetch` in Chromium and WebView2), as data in that span
  (decision 6). The hidden sizing texts are the catalog's words: Efficiency's toolbar placeholder is the plural form a
  count of 10 reads, its range's and count's digits zeroed. Three markers keep a theme's case rules off data: `td.nm-closed`,
  `b.nm-data`, `li.nm-none` (the markup contract in `app.js`). Outside English the tool mix's "N other built-in tools"
  row is `whole` and carries its language (`lang="en"` where English stands in); in English it is neither, so it is cut
  in its middle where its column is too narrow, as it always was. English is unchanged on screen in every look, as
  `tests/fixtures/page_words_english_stats.json` and `tests/fixtures/charts_english.json` hold it ("Test tools"), but for
  #98's one recorded difference: Gates before its first state shows the catalog's natural case at once on these pages too
  (36 regions, letter case only; 40 since #101, the streaks card's dates), where the old capitals showed until `gates.js`
  arrived.
- **The form pages' words (#100).** Settings (its cards, the theme picker, the guard card, the status line and the lines
  under a field), the sign-in help and About take theirs from the catalog: 278 keys, 11 of them plural, in `settings.*`
  (132: the cards, `settings.row.<setting id>.*` for each row, the switches' `On`/`Off`, the field lines, the status line's
  sentences and the words it names each setting by), `settings.guard.*` (92), `signin.*` (26) and `about.*` (28). Twelve
  reused keys' notes were widened (`nav.colour.title.*` names a colour on the status line, `limit.name.session`/`.weekly`
  label the guard's rows); no English changed. The code's tables over ids are one literal key a line (`SETTING_WORDS`,
  the Scoped rows choices, the placeholders, the colour and mode words, the setup states). The status line is one
  sentence each time (`settings.status.*`: `Saved {setting}`, `Refresh failed: {reason}` ...): `setStatus` keeps
  `{html, lang, error}` (written once, as stored, in every look since #101), and `{setting}` is the setting's words as before (`SETTING_WORDS`: `show floating`, `poll
  interval ms`, which the start comment kept), a theme's or a colour's name, or Gates' colour word. The monitor's reason
  in a failure line is `failReason`: its own text as it came (Python's English, in a span marked `lang="en"` off English;
  since #102 a code the page knows is worded first off English, `serverReason`), or `HTTP {status}` when it sent
  none; a lost link has a sentence of its own. Numbers that are
  the checks' own limits are placeholders filled from the same constants (`PRICE_MAX`, `PERCENT_MIN`, `PERCENT_MAX`,
  `LEVELS_MAX`, `STAGGER_MAX`). The guard's counts and work words are plural keys, and a list of amounts joins as the
  language joins units (`FMT.list(items, "unit")`: English's `1 workflow, 2 agents` as before, other languages
  `Intl.ListFormat`'s unit list); `plural()` stays defined, but no page code calls it. Names stay names, marked
  `translate="no"` off English: theme, variant, font, supporter and tier names, a session id, a folder and Claude Code's
  version (`nameLine`; the Theme card's meta is marked as a whole element, as the typed metas on other pages are: nothing
  types on Settings or About), and Claude Code is
  `{product}` (`nameInLine`, plain text in English). The sign-in help's commands are `{command}` and `{login}`
  (`i18n.COMMANDS`, `tCode`), and the button a sentence names is `{check}`, filled with the button's own words. Python's
  texts were data here, marked `lang="en"` off English: the setup's results and reasons, the status detail, the
  supporters list's error, a scoped over label, the theme taglines; #102 words them (below). A row's label that is
  data carries `nm-data`
  (`kvGrid`'s sixth item, the markup contract in `app.js`). English is unchanged on screen in every look, as
  `tests/fixtures/page_words_english_forms.json` holds it ("Test tools"), but for #98's one recorded difference: Gates
  before its first state shows the catalog's natural case at once (28 regions of Settings and About, letter case only; 8
  of them in a placeholder's letter case too, `Auto` and `Off`, what Gates showed).
- **Python's words (#102).** What the monitor's Python says to a person, on the dashboard or in the uninstaller, goes out
  with a code and its values, and the catalog words it: 98 keys with notes, `setup.*` 49, `server.*` 13,
  `status.detail.*` 15, `history.export.*` 9 (six reasons, three `.filter` labels), `about.supporters.failure.*` 6,
  `settings.theme.tagline.<theme id>` 3, `cost.breakdown.other` and `.temp`, `efficiency.effort.default`. Who words what:
  - The page, by code, outside English: the guard card's setup lines (each line of `agent/setup.py` a `Note` with its
    `code` and `values`, sent as `{text, code, values}`: `noteLine`, `SETUP_WORDS`), the status line's reasons
    (`failReason`, through `serverReason`), the status detail in the banner and the sign-in help (`detailHtml`, only for the
    detail of the state's status, #90's pairs), the export line's reason (`exportReason`) and a scoped over label
    (`overLine`: as its limit card is named, else `limit.name.scoped` with the `model` the guard sends, else as the
    monitor said it). On an English page each of them takes the path it had, so English's text and markup are as before.
    `statReason` and `updateRefusal` read the code in every language (their English was the catalog's already). A body
    without a code, a line that came as a string, or a detail of another status takes the old rule in every language, so
    every older record and world passes unedited.
  - The page, in every language: the supporters list's failure (`supportersReason`, by `code`: `timed_out`,
    `unreachable`, `http` with `{status}`, `too_large`, `not_understood`, `failed`; the 5-minute failure cache keeps the
    code). It is #102's one English change, the owner's (2026-12-03): `Reason: the list did not answer in time` where
    Python's exception text stood. `error` still carries that text, for the log and curl.
  - Python, in a language it is given: the uninstaller's report (`--remove-setup <report> --lang <id>`: each line by
    `setup.worded` in that language when `i18n.OFFERED` has it, else English, never an error), the save dialog's labels
    (`save_export(fmt, lang)` with the page's language: `export_filters` reads the `.filter` keys, each held to
    pywebview's rule, `i18n.FILE_FILTER`, else English's; the pseudo-locale's keep the rule, `pseudo_filter`), and the
    page for an address without its key (`server.key_page` in the monitor's language, `KEY_PAGE` where a catalog lacks
    it).
  - A line Python cannot word whole stays English: a `Note` goes out with its code only when en.json's key, filled with
    its values, is its text (`setup.note_json`), and the uninstaller words it by the same check (`setup.worded`).
  A value is marked by its placeholder (`PY_MARKS`): commands, programs, paths, the tool and addresses by `tPath`; the
  editor's name by `tName`; a name from Claude Code (`{product}`, `{event}`) by `claudeName`, `translate="no"` with no
  language of its own, so a Turkish page's CSS capitals follow Turkish's rules (the owner, 2026-11-21 and 2026-12-03);
  Claude Code's and the operating system's own words as data (`translate="no"`); codes, versions and statuses as written
  (`String()`, never `FMT`). Theme and variant names stay names in the theme files (the owner, 2026-11-21 and 2026-11-27):
  `nostromo`'s sidebar names and `night_city`'s cuts are marked `translate="no"` off English. A tagline comes from the
  catalog (`TAGLINES`, with `night_city`'s two and `starbase`'s four variant names in it as placeholders) only when the
  catalog's English, filled with the theme's variants' names, is the tagline the monitor sent; else it shows as it came.
  Python's English stays in
  `status_detail` (for `state.json` and the agent modes), in `error`, in the logs, in LAST ERROR and in Claude Code's own
  output inside a setup line. `tests/fixtures/python_words_english.json` and `tests/fixtures/page_words_english_python.json`
  hold the English from before the change ("Test tools").
- **The looks' own words (#101).** The boots, `gates`' loading line, `night_city`'s sidebar decoration and the ten words the
  stylesheets draw with CSS `content` are catalog keys, `page.<theme id>.*` (42: `nostromo` 9, `night_city` 22, `gates` 1,
  and the 10 `page.overseer.boot.*` keys of #81's boot, their notes giving the word list's rules; tests hold every
  language's list to them). Stored in natural case: the boots take their capitals from CSS (`#boot-text`
  in `nostromo.css`; `.nc-b-log`, `.nc-b-rev`, `.nc-b-lab` and the granted plate and tag in `night_city.motion.css`).
  `app.js` publishes the words before it loads a theme script, `window.USAGE_MONITOR_WORDS` (`line(key)` gives `{text,
  lang}` as `tLine` does, `product`, `page`; since #81 also `english(key)`, the key's English as a line, and `version()`, the
  monitor's version as the state gives it, `""` before the first state); a theme script reads it as it reads `FX` and writes
  each word as text (`textContent`), and without it a boot shows no words and still ends. A log line is label, leader and
  status: the page adds dots to English's column (a label and its dots make 33 characters in `nostromo`, 32 in `night_city`),
  three at least, and outside
  English `nostromo` types its log in English's time at most (135 steps: `max(2, ceil(length / 135))` characters a step). Off
  English each word element carries `lang="en"` while English stands in (`nostromo`'s log is then one element a word, so its
  typer never types a span inside a word), the brand marks `lang="en" translate="no"` (#86: kept as written), `gates`' title
  `translate="no"`. The CSS words are `content: var(--nm-word-<key after "page.", dots as "-">)` (`i18n.css_word_name`; since
  #66 also Starbase's short title, the widget's own `widget.starbase.title.short`, as `--nm-word-widget-starbase-title-short`), set
  by a stylesheet per language that the server builds from the catalog as it builds the catalog's script (`i18n.page_css`,
  `/static/i18n/<lang>.css`, the head's `#words-css` link swapped by `_localized_shell`; the pseudo-locale for a dev
  instance only): each word in the capitals of the language it comes from, the marks (`NC//USAGE`, `Usage`, `// Monitor`)
  in English's. These are the page's one set of capitals made in code: a pseudo-element takes its host's language, so
  `text-transform` would case English standing in by the page's rules (`ACTİVE` on a Turkish page). A word that is English
  standing in on another language's page is drawn and silent (its alt text is empty, `"WARN" / ""`); each says its state
  another way (a field's `aria-invalid` and its line, the theme button's pressed state, the banner's name, a held chart is
  `aria-hidden`), and `night_city`'s severity chip, which nothing else words, gets `sevWord` from `app.js`: off English, while
  its word is English, an element of its own after the card's title, `<span class="nm-sr nm-sev" lang="en">Warn</span>`
  (`nostromo` and `gates` hide `.nm-sev`; they draw no chip). English's boots and CSS words are as before, held by records
  made from the untouched code ("Test tools").
- **Longer words (#98, owner question 1).** As the owner decided on #98, after a look at what other apps do: outside
  English a line longer than its room wraps and its box grows first; the translator writes a short form to the room its
  key's note gives (below); an ellipsis comes last, only where a row's height is fixed and the whole text can still be
  read. Nothing shrinks, and no code cuts or abbreviates a translation (numbers and units take their short forms from
  `Intl` alone). The rules sit at the end of each theme sheet under `:root:not(:lang(en))`, so English keeps its
  one-line layout, its own ellipses included. By element:
  - A nav tab wraps to a second line and grows (Night City's past 34 px, Gates' past 36 px; Nostromo's two lines fit its
    34 px); it is never cut, and a third line is a fault for the translator. While the sidebar scrolls (a short window)
    a tab has less room than the notes' default window gives: about 117 px in `night_city` (its tab 177 px, #124) and
    112 px in `nostromo`.
  - The header's link words: the data age gives way first (Nostromo's below 1101 px and then its brand mark below 901 px,
    Night City's below 801 px; a pseudo-locale bar with its longest link word needs 1048 px, and 860 px without the data
    age; under 801 px every language hides Nostromo's brand mark, and under 704 px its data age: #158, below), then the
    words wrap to a second line
    (`.nm-uplink`; two lines fit each bar, Gates' pill grows). They are never cut. Starbase's bars give way in #152's order
    while the guard holds too (#159), when a link that is not live and the hold stand side by side. Federation's peach and
    rose blocks shrink first. Republic's space before the keys narrows to 8 px, the product's name goes to two lines and
    keeps them (a grid track as wide as CLAUDE USAGE is its floor), and only then does the link's key grow for a second line,
    from 20 to 28 px. Empire's name has the same floor; up to 743 px its tab's and its link's letters close up and its gaps
    narrow to 8 px. The floors hold from 704 px: in a smaller page (below) Refresh needs that room. English has one of these
    steps: up to 747 px, holding beside a link that is neither live nor STALE, Republic's keys, short title and name draw
    their letters closer, since the name took a third line there, across the keystone's inner lines.
    Overseer's header does it in the same order at every width (#160): the bare metal round the gauges goes first, then the
    12 px between them, then the LINK screen narrows and its words take a second line on it; the printed labels, DATA AGE and
    REFRESH keep their width.
  - Chips: a card's title row wraps, so a chip moves below its title; a chip's own word never wraps. Night City's chips and
    its framed pace verdict grow past their 14 px line, so an accented capital or a cedilla clears the 1 px frame.
  - An Overview card's meta that does not fit beside its title moves under it, right-aligned, and wraps there if it is
    longer than the card, in every look and language but English's Nostromo, which keeps a meta on one line (`nowrap`; #118; Gates always did, and so did the other pages). The card and its
    row grow. Outside English Nostromo and Night City give the cost card's meta that line of its own at every width (and
    Nostromo in English from 1001 to 1100 px), so it does not move when the report's billing-cycle dates land (#117's
    critic, finding 3). No look cuts a limit card's pace chip (#117, below): no designed cut of words is left.
  - The pace line, its verdict and the forecast are sentences: they wrap, a word longer than its line breaks (no hyphen),
    never an ellipsis: `overflow-wrap: break-word` in Nostromo's pace column, `anywhere` in Night City's and Gates' pace
    rows, whose items wrap as flex items and narrow below their longest word only with `anywhere` (#98's second review).
  - A limit card's facts wrap within at most 60 % of the row; their figure (`b`) stays on one line. On the Overview, in every
    language (#117), the facts column fills what the figure leaves but never narrows below its widest piece (the reset
    time, the chip's word, each on one line); Nostromo's labels wrap over their time, and where even that does not fit
    beside the figure (100 % in a narrow window, a longer language's chip) the facts move under it, right-aligned, and the
    card grows (Nostromo and Gates; Night City lays its facts out as a row of their own and hides the chip there).
  - The meter's two rows share one first column (a grid with the rows as subgrids, `fit-content(50%)`, never under
    English's 112 px), so their bars start at the same x, and the bar keeps at least 96 px (`minmax(96px, 1fr)`); a longer
    label wraps (Gates' English ellipsis on the label stays English's).
  - Nostromo's Overview grid rows grow with their cards (`minmax(auto, ...)`, from 1001 px; since #118 in every language,
    the burn card outside English only), and Night City's slanted cursor after the page heading gets 4 px of room. Without
    that growth the pseudo-locale's limit cards draw their meta over their facts and run their facts off the card (default
    window and 1060 x 640), and French does too at 1060 x 640 (the stand-in, #98's second review).
  - The Overview's cost card (#112, the owner's Q1 (a)): a cost figure wider than English's six characters (Spain's
    `99,9 mil$`) gets the room it needs. The two tiles stay side by side while their figures and their labels' words fit
    (a wider one takes more than half), else the second moves under the first; Nostromo's plan block stays beside the big
    figure while its multiple or longest word fits there, else it moves under it. The card grows; nothing shrinks or is
    cut, and no figure changes. In Gates, which holds its Overview to 690 px from 1100 px wide (`.nm-grid`'s
    `max-height`) and lets a card be shorter than its content, the cost card keeps its content's height. While the cost
    report is on its way with a billing day set, outside English's formats the card holds the monitor's own today, week
    and cycle (hidden until they land), so it has its final shape before its figures show; English and the
    pseudo-locale keep their zeros. With figures under $1,000 nothing moves anywhere. Spain's format stacks Nostromo's
    tiles in the default window from about $1,000 a day; below about 1150 px heavier days and weeks stack them in the
    other looks and languages too; Gates' never stack for a real figure.

  A designed cut keeps its whole text in the element (the CSS cuts only what is drawn), in its `title` and in an ancestor's
  `aria-label`, outside English only. Since #117 no designed cut of words is left (the data cell is #99's, by its own rule), but the
  markup #98 gave them stays: the pace chip's word in its `title` (`cutAttrs`, outside English only), every Overview meta's
  whole text in a `title` (`metaAttrs`, every language), and both in the card's name (`cardName`: `overview.card.name`, and
  `overview.card.name_chip` for a limit card), outside English only. `DESIGNED_CUTS` in
  `tests/browser/page_checks.js` (the same list in `tests/test_server.py`) names them, `NEVER_CUT` the elements never cut
  (a nav tab, the link's words, a sentence line, a figure) and `BAR_FLOOR` the meter's 96 px ("Test tools"). The designed
  cuts are the one exception to #98's acceptance "nothing cut in the pseudo-locale"; in a real language the target is
  none in the default window (#108).
  Rooms: each constrained key's note in `en.json` says "room about N px, about C capitals", the narrowest look's room in
  the default window as the stand-in's rooms step measures it (and holds the note to, within 1 px and 1 capital): a nav
  tab 120 px (Night City), an Overview card's meta from 76 px (the surfaces card) to 311 px (the cost card), a limit
  card's facts 120 px and its pace chip's words 106 px (Nostromo, beside the figure at its widest, 100 % as French writes
  it, and the chip's words without its frame and padding: #98's second review; beyond them the facts move under the
  figure, #117), the burn card's chip 147 px, a meter's
  label 112 px. A string over its room goes back
  to its translator; the CSS is not changed to fit it. The header's link words have no px room (they share the row with
  the data age and Refresh), and a sentence line's note asks for no shorthand.
  The data age can be read in every look, language and window (#158). Every look hides the sidebar's health box under
  1001 px, where the nav is a row; there Nostromo keeps the age in the bar in English, Starbase's Federation in every
  language and Republic in English, and Empire keeps it beside its guard's plate from 801 px (#154). Where the bar has no
  room for it (Nostromo under 1001 px outside English, Night City and Edgerun under 801 px outside English, Empire and
  Dominion under 801 px, and Republic, Empire and Dominion under 1001 px outside English), the bar stays as it is and the
  health box's UPDATED row stands at the right end of the tabs' last row, drawn in the look's own style, or on a row of its
  own where the tabs fill that one (Chris's option 2, 2026-12-26). There `.nm-menu` is `display: contents`, so the tabs and
  the box share the nav's own flex row, and the box is as wide as the widest age in the app's four languages, so an age that
  grows never moves the page (`navAge()` and `judgeNavAge` in the header step; es-AR's and es-CO's longest ages widen the box
  by up to 14 px). A page narrower than 704 px, the 720 px window's own, comes with Windows' larger text size, which the web
  view adds to the display's scale (the window's smallest size follows the display's scale alone), or in a browser: there no
  bar of Nostromo or Starbase's looks has room for the age in any language, nor Gates' from 640 px down, and the row stands
  at the tabs in all of them (the header step's `NARROW_WIDTHS`). English keeps its own overflows, which
  `tests/fixtures/page_overflow_english.json` names element by element, each with the owner's decision that keeps it
  (`owner`), as Chris made them on #98 (owner question 3 on 2026-11-26, then all of them looked at one by one on
  2026-11-27): Night City's page heading (its slanted cursor runs 3 px past the box; nothing is cut), "decided, kept (Chris
  2026-11-26)"; and six entries of one find, not a design (at 1060 x 640 Nostromo's weekly and scoped Overview cards
  cut their reset lines and their chip off when the figure has two digits, in the warning and critical scenarios), "kept
  until #117". It also named the Overview card subtitles cut with English's own ellipsis (Edgerun's surfaces meta in the
  default window, the others at 1060 x 640, which #98's critic 22 measured first, two of them by less than a px), "kept
  until #118 (approved 2026-11-27) moves the subtitle under the title": #118 did, and took those 13 entries out. With them
  went the real web view's allowance for them (`english_subtitle_cut` in `tests/test_server.py`, which let an English
  subtitle cut pass at any width, as WebView2 cut Night City's wider than the headless stand-in measured them): English cuts
  no subtitle now, so one fails there as anything else the record does not name; every English overflow it names stays
  pinned to its width.
  #99, the statistics pages: Cost's two tables' headers and the windows table's row labels wrap in their columns (Nostromo
  and Night City: `.nm-table thead th`, `.nm-card[data-card="windows"] .nm-table td.lead`), and the comparison under the
  odometer breaks a word longer than its line, in its sentence and its unit (`.nm-cmp-t`, `.nm-cmp-u`; `nostromo`'s
  sentence since #99, every look's since #122, whose odometer can take room from the comparison). With those the windows
  table fits its card at 720 x 480 in every look (the pseudo-locale's longer headers had run it 146 px out), so its scroll
  box is never the room (decision 7). A Cost card is as tall before its report lands as after in a longer language too:
  outside English the line under a stat beside another in the Main and subagents and Haiku cards holds two lines
  (Nostromo and Night City, `min-height: 2lh`; the placeholder's "88,888 requests" wrapped where the real "720 requests"
  did not), and Night City's Fast mode card puts its note on a line of its own (the WARN chip it takes once the report has
  fast-mode requests had moved the note to a second line): the pseudo-locale's cards had moved 14 to 16 px. The charts
  take the room their labels need (webui, "Text is measured"): the
  calendar's weekday column, the matrix's row labels, the line chart's y labels and the calendar legend's "more" word, each
  at least what English always had, so English draws as before; outside English a line chart leaves out an x label that
  would overlap another (the first and the last are kept); and the tool mix's whole row (outside English) widens its label
  column. A table
  cell that holds a name the report gave (a session's title, a folder: `.nm-trunc`) is the one data cut (`DESIGNED_CUTS`'
  `data-cell`, #99's critic 17): English cuts it where its table has no room, its whole text in the cell's title. Its rule
  is the data's own, a stated exception to #98's: it passes in any look, size and language when its text is no catalog
  string and the cell's title holds it whole; no ancestor's `aria-label` is asked for (English never gave one), and it is
  no translator's to shorten. Rooms in the notes (the stand-in's rooms step): the windows table's at the narrowest window,
  720 x 480 (its first column 138 px, 18 capitals for its header and 16 for a row label; Requests 79, Tokens 59, Cache hit
  83, Saved by cache 138 and API-equiv. 90 px; the "Not open" cell 465 px), the top sessions table's number columns 104 px,
  the tool mix's label column at the narrowest window, 720 x 480, 206 px (228 px from 1060 x 640 up, where the column
  reaches its 230 px most), and the calendar legend's "more" 70 px at every width (the chart's own px). The segment buttons'
  words have no px room: a word or two, the control wraps under its card's title. English's record names the statistics pages'
  own overflows too: Night City's heading on each (3 or 4 px, the same decision) and Nostromo's top sessions title at
  720 x 480 (why `data`, by 54 px).
  #100, Settings, About and the sign-in help: a row's help, About's ledes and its notes break a word longer than their line
  (`overflow-wrap: break-word`; the pseudo-locale's pad is one long word: Nostromo and Gates `.nm-row-set .d`, `.nm-lede`,
  `.nm-disc`; Night City `.nm-row-set .d`, `.nm-disc`, where the stand-in found them leaving their card or, since #108, their
  column at 1200 x 780 or 1060 x 640). Nostromo's sign-in help (`.nm-help p`, `ol`: a column that sized them to their longest word) keeps English's
  90ch at most and never wider than its box, `max-width: min(90ch, 100%)`, and breaks the word too (#100's review: at
  720 x 480 the paragraph ran 2 px past the box's border). Two rules hold where the pseudo-locale's words fit, since a real word can be
  longer: Gates' colour buttons (86 px each, one line in English) let a longer word wrap to a second line inside the button,
  centred, a word wider than the button breaking anywhere; and Night City's sign-in help heading, a banner heading on one
  line in English, wraps. A switch's word grows (no rule). Rooms in the notes: Gates' colour buttons 86 px, 11 capitals; a
  switch's word 26 px, 3 capitals (Nostromo, its least width). The guard card's row labels have no room to give: each row
  spans the card, 373 px or more beside its value at 720 x 480, and a longer label wraps there. Each list on Settings stays
  inside its card at every size in every language (a `<select>` is as wide as its widest choice; the pseudo-locale's at
  720 x 480 too). The Language row is a stack (`.nm-row-set.is-stack`, its list and Apply under its words, at the left): beside
  them, in two columns, they left the sentence 64 px in English and 11 px in French at 1060 x 640 (#108). Every other row
  leaves its words 96 px or more (`ROW_WORDS_MIN`). English's record names the form pages' own overflow: Night City's heading on Settings and About (3 px, the
  same decision); nothing else on them, nor on Limits with the sign-in help.
  #102, Settings: a theme's tagline, now in the page's language, wraps inside its theme card (`.nm-theme small`), and the
  guard card's boxes, where Python's setup lines show, break a word longer than their line (`:is(.nm-callout, .nm-error)`),
  each with `overflow-wrap: break-word` in all three sheets. `measure()` holds a theme card's words to that card, and
  `guardStress` writes each box as one word of 160 letters, more than any box holds at any window (headless Chromium:
  `night_city`'s 150 letters at 1200 x 780, `gates`' 92 at 720 x 480). Python's longest real lines fit in every look.
  #101, the looks' own words: the boots' lines wrap and their words break (`nostromo`'s `.nm-boot` and `night_city`'s log
  `pre-wrap`, the log's lines growing; `night_city`'s heading and link name wrap), and the leaders shrink to three dots
  first. A held chart's word wraps in its place. `night_city`'s severity chip keeps one line (`white-space: nowrap`), and
  its card's note takes a line of its own, as the Fast mode card's does (on the Overview too since #118, whose meta was
  #98's cut until then);
  the chosen theme's chip and the update banner's plate move under the name or the banner's words. Rooms in the notes,
  the stand-in's rooms step at the default window: the warning chip 127 px, 18 capitals, the critical one 121 px, 17
  (`edgerun`'s scoped Overview card, after the card's name), the theme's chip 148 px, 21, the banner's plate 886 px, 108.
- **Rendering never reads Windows.** The locale rides on the view model (#91, not #93: it is the first ticket in which
  the widgets draw something that depends on the language): `build_model(..., locale=)` fills `WidgetModel.locale`,
  English by default, and the app passes `MonitorApp.locale()`. A locale change redraws, since the frame caches key on
  the model. `dump.sample_model`, `dump.dump_frames` and `tests/frame_digests.digests` take the locale as an argument;
  the golden frames are drawn in English, and in a record of their own (#108) each theme's first variant in French, Spanish
  and Turkish. Nothing under `render/` (or `tests/frame_digests.py`) may reach
  `LocaleSource` or the Windows calls, and one eighth of the golden frames, drawn on a French Windows (fr-CA format,
  24-hour clock) with French offered and a dev instance asking for French, give the same digests as drawn plain
  (`tests/test_i18n.py` checks both). `main.py --dump-frames <dir> --lang <id>` builds its locale in `main.py`
  (`i18n.dev_locale`) and passes it in (#93).
- **Widget and tray words (#93).** The view model, the tray tooltip and the tray menu read the shared catalogs through
  `i18n.app_catalog(language)`, which reads each language once per process (the tooltip is worded on every blink); a
  `Catalog` logs a missing key once, not on every call. The agent modes read no catalog (#90; the test refuses
  `app_catalog` too). The keys: `widget.status.*`, `widget.stale.*`, `widget.limit.*`, `widget.share` and
  `widget.guard.*` (the model's words; only the status word is drawn today, by every skin; the rest are fallbacks for a
  skin with no words of its own, and their notes say so), `tray.tip.*` and `tray.menu.*`. The case is the surface's
  (`LIVE` on a widget, `live` in the tooltip), never made by re-casing; names, commands, numbers and times are
  placeholders. English keeps its text where it is data: a scoped row's label is the limit's own (the identity string),
  a guard label with no model is the limit's label in lower case, and a limit gone from the reading keeps the guard's
  English label in every language (identity text: `test_english_keeps_the_labels_that_are_data`). Outside English a
  scoped row's label holds its scope's name in the language's capitals (Turkish's `HAİKU`) inside the template, and
  its `Text.language` is the template's, English's until the language has the key: that label is final and nothing
  cases it again (English's rule would give the İ a U+0307). The skins word scoped rows from `scope_name`, and
  `test_no_model_text_cased_again_writes_a_combining_dot` holds every other text of the model. The tooltip's lead
  "Claude usage" is `tray.tip.lead`, kept as written in every language as #86's brand mark (Chris may override it);
  its " - " joins and its " (dev)" mark stay code. Its drop rule (`app.tray_tooltip(model, dev=, limit=TIP_LIMIT)`):
  past 127 UTF-16 units the guard's countdown goes, then its resume time, each form a whole phrase
  (`tray.tip.guard_until_in`, `.guard_until`, `.guard_holding`); the percents, the status word and the dev mark stay,
  and only a tooltip still too long is cut (`tray.clip`). English never comes near (113 units at worst); the countdown
  is English's letters in English and the pseudo-locale and CLDR's narrow units in their own case elsewhere. Each menu
  row has an id (`MenuItem.id`: `open_dashboard`, `floating`, `taskbar`, `guard`, `resume_waiting`, `refresh`,
  `report_bug`, `update`, `exit`), and the menu's count has no group sign. The tray icon stays digits only. In
  `en.json` a translator's note `_note.<key>` sits just before its key and the budget note `_budget.<key>` just after
  it. `tests/fixtures/widget_words_english.json`, recorded before #93 moved a word, holds the English of all three
  byte for byte (`tests/test_widget_words.py`, worked out in a fresh Python with the time zone pinned).
- **Skin words (#94).** A skin's own words are catalog keys named surface first, as the other keys are:
  `widget.<theme id>.<group>.<name>`. Nostromo's are `widget.nostromo.state.*` (the header's word), `.guard.*` (the
  hold chip, the armed mark, the hover card's guard line), `.auth.*.line1`/`.line2` (the sign-in box), `.limit.*`,
  `.window.*`, `.share.of`, `.cap.tag`, `.resets.at`/`.unknown` and `.pace.*`; Night City's (#95) take
  `widget.night_city.*` with these groups but `.auth` and `.resets.unknown`, and two of their own, `.band` and `.age`
  (below); Gates' (#96) `widget.gates.*`; `tests/test_widget_words.py`'s key set leaves `widget.<theme id>.*` out. A
  value is in the theme's case (Nostromo's capitals) and nothing cases it again. A name goes
  in in the theme's case (`casing.upper(name, language)` for Nostromo: `HAİKU WEEKLY` in Turkish), the sign-in command
  as typed, and Claude Code's name, a percent, a clock, a countdown and the pace's signed points as placeholders; ages
  and countdowns are formats (`format_age_short`, `format_countdown`). The code keeps the `, ` between the guard line's
  limits, the space before a cap, its closing periods and the ellipsis, which the four languages write alike; it keeps
  the guard line's lead on one line, so a French ` :` never starts the second. `tests/fixtures/skin_words_english.json`
  holds each skin's English as it drew it before its words moved (every helper's text and every drawn run, worked out
  by `tests/skin_words.py` in a fresh Python with the time zone pinned), and `tests/test_skin_words.py` draws every
  recorded state with each key marked, to show every word comes from its key as written. Where a language's words are
  longer than English's, Nostromo's frames give way by pure helpers the tests read; English never meets any of them, so
  its frames are as before:
  - The header (`_header_plan`) gives way in `HEADER_GIVE_WAY`'s order, an owner default (Q2) Chris may overturn. The
    armed mark goes first, as before #94: it is drawn only in the room the rest leaves. Then the state word or the
    `CRITICAL` chip is cut with an ellipsis, since it mostly repeats the pill and in LIVE the colours and the hazard band
    carry the severity; then the age goes; then the pill's word is cut, to one letter at least; last the hold chip drops
    its countdown and reads `HOLD` alone. The age and the countdown are facts the floating widget shows nowhere else.
    The two sides keep `QUALIFIER_GAP` (6 px) apart, and a word cut at one step takes back the room a later step frees.
    `_header_plan` takes the steps in the tuple's order, whatever it is (a text a later step cuts keeps the most room;
    one an earlier step cut is at its floor first), and `tests/budgets.py` derives the header line's give-way and its
    boxes' rooms from the tuple, so an answer changes `HEADER_GIVE_WAY` alone (then `LIMITS` and the `_budget` notes
    are printed again).
  - The hover card's reset line (`_info_plan`): the pace takes its short form, the signed points alone
    (`widget.nostromo.pace.points`, `+21 PTS`), then is left out; the reset never gives way.
  - The sign-in box (`_message_fit`): both lines take one step of `MESSAGE_STEPS`, the tracking to 0 and then 9 px; only
    a line too long at 9 px is cut. The strip's window tags (`_strip_tag`) shrink from 11 px to 9 px (`STRIP_TAG_SIZES`,
    the tracking 0.1 em), keeping `STRIP_TAG_AIR` (2 px) off the bar, then are left out.
  - Marks (Q1, an owner default Chris may overturn): the status pill, the header's chip and a cap tag grow round a word
    whose marks would touch their edge, decided by its characters (`_mark_growth`), so a box is the same at every scale.
    A capital with a mark above grows an outlined box (the pill, a cap tag) 2 px up and the filled chip 1 px; a mark
    below, or a glyph that drops below the line (`DESCENDERS`), grows any of them 2 px down: the header's pill and chip
    then end 1 px over the rule, and a cap tag 1 px over its row's tick (top + 15). English never moves. The conflicts
    with the default, recorded in `MARK_GROWTH_UP`'s comment: a word with no mark but a `DESCENDERS` glyph (Q, a comma,
    a bracket) grows down too (`CRITIQUE`, `CAP 95,5 %`), since its ink reaches the edge; the grown pill's top is y = 4,
    the hazard band's bottom edge, so in a LIVE frame with a critical limit the two meet with no air between (they never
    overlap), where 1 px up would keep the air but leaves the stroke on the mark in the hover card at 1.25x; and the
    deepest glyphs (`¡ Ș ș Ț ț`: `DEEP_DESCENDERS`, `DEEP_MARKS`) grow an outlined box 3 px down (`MARK_GROWTH_DEEP`),
    the least that keeps their ink off it, so the pill then meets the rule and a cap tag its tick.
  - `tests/test_skin_nostromo_fit.py` reads each decision; `tests/test_budgets.py` holds the budgets' give-way to the
    skin's; the frame check (`tests/frame_layout.py`, below) holds every frame clear.
- **Skin words (#95).** Night City's words are `widget.night_city.<group>.<name>`, 38 keys: `.state.*` (the strip's
  status tag, the header's LIVE, the rows' WARN and CRIT chips), `.band.*` (the stale band's four causes together, for a
  translator), `.guard.*`, `.limit.*`, `.window.*` (the strip's 5H and 7D), `.share.of`, `.cap.tag` (`CAP {number}`, a
  number without its sign), `.resets.at`, `.pace.*` and `.age.old` (`{age} OLD`). The brand mark `CLAUDE//USAGE` is
  drawn as written (#86). The rules are Nostromo's: values in capitals, a name in the language's capitals (`HAİKU` in
  Turkish), the command as typed, ages and countdowns as formats; the code keeps the guard line's
  `, `, the space before a cap, its closing periods, a scoped row's name alone, the pace's short form (its signed
  points, a figure) and the cut mark: Night City cuts with its three dots `...`, not `…` (Q3, an owner default: an
  English cut never changes). The guard line's lead is a run of its own, never wrapped, so it keeps its colon whatever
  space a language puts before it. The theme file's `extras.copy` is the mockup's record and is no longer read.
  `STRIP_WORDS` and the `DEFAULT_*` causes stay as English records for the older tests, held to `en.json`. Where a
  language's words are longer than English's, Night City's frames give way by pure helpers the tests read
  (`tests/test_skin_night_city_fit.py`); English never meets any of them:
  - The header (`_header_plan`): the right-hand side keeps `GUARD_GAP` (8 px) off the brand, which never gives way. In
    `HEADER_GIVE_WAY`'s order, an owner default (Q2) Chris may overturn: the hold chip drops its countdown (`HOLD`
    alone), the order Night City's band already took; then the right-hand word (the LIVE tag's, the status chip's or
    the hold chip's) is cut with the dots, one letter at least. Nostromo's default on #94 drops the countdown last. The
    armed guard's GUARD chip is drawn only in the room left, as before.
  - The stale band (`_band_plan`, `BAND_GIVE_WAY`, one tuple for both paths): the hold chip drops its countdown, the age
    is left out, and last the cause is cut. Before #95 the band without the guard cut its cause beside an age that did
    not fit and then dropped the age too; now that Night City writes its age with `format_age_short`, es-CO's
    `100 DÍAS OLD` would have met that. A missing sign-in has no age but keeps the last reading, so the guard can hold
    and its cause sit beside the hold chip.
  - The hover card's line (`_info_plan`, `INFO_GIVE_WAY`): the reset never gives way; the pace keeps `VALUE_GAP` off
    it, takes its signed points (`-18`, in its chip and colour, or plain on a stale card), then is left out; a pace with
    no points (ON PACE, PACE --) is left out at once.
  - The strip: its window labels (`_strip_label`) shrink from 11 px to 9 px (`STRIP_LABEL_SIZES`, the tracking 0.12 em),
    keeping `STRIP_LABEL_AIR` (2 px) off the bar, then are left out (two characters fit); its LIVE, status words and
    HOLD shrink to `STRIP_FLOOR` (9 px, `_fit_type`) and only then are cut.
  - Marks (Q1, an owner default Chris may overturn, as Nostromo's): a box Night City outlines round a word grows round
    marks whose ink would touch its stroke, decided by the word's characters per face (`_mark_growth`), the least growth
    that keeps the ink off at every scale and card height. A capital with a mark above (and in Share Tech Mono one of
    `$()/[\]^{|}`) grows the outlined chip (the header's status and GUARD chips, a row's WARN, the pace chip) and
    Blackwall's LIVE and strip tags 1 px up, Blackwall's reset box 2 px up (`MARK_GROWTH_UP`), and the stale band as
    far as its words ask, its top hazard strip, outline and hold chip with it, the chip's word on the band's baseline.
    A mark below (combining class 202 or 220, as Nostromo's rule: a cedilla, an ogonek, a comma or a dot below, Ç Ş Ș
    Ą Ạ), or a Rajdhani glyph that drops below the line (`DESCENDERS`: `();Q[]gjpqy{}`), grows Blackwall's LIVE and
    strip tags 2 px down; the outlined chip grows 1 px down round a comma below alone. The filled chips and the Edgerun
    plate's tags never grow. English never moves. Two conflicts, recorded in `GROWN_MEETS`: a row's WARN chip grown
    round a comma below meets its row's rail with no air (never overlapping); and the row's pace tick (top + 13 to
    top + 19) crosses the bottom stroke of its WARN chip and of Blackwall's reset box by design, in English too, and
    round a comma below the grown chip's stroke and its last row inside. Every other grown box keeps air round its
    neighbours.
- **Skin words (#96).** Gates' words are `widget.gates.<group>.<name>`, 41 keys, in sentence case (the 5H and 7D tags
  in capitals): `.state.critical` (the footer's lead for a critical limit), `.guard.*`, `.limit.*`, `.window.*`,
  `.share.of`, `.cap.tag`, `.resets.at`, `.pace.*` (the footer's leads, the hover card's pace and its short form
  `.pace.points`, `+21 pts`) and `.footer.*` (each footer's sentences together, a lead and the step the user needs
  side by side, for a translator). The status word is the view model's; the title `Claude usage` is the brand mark,
  drawn as written (#86). Values are drawn as written and nothing cases them again. Ages and countdowns are formats:
  Gates' own English shapes (`12 s`, `41 min`, `2h 14m`) in English and the pseudo-locale, CLDR's narrow units in their
  own case elsewhere; the countdown is the tray's. English's two name quirks stay byte for byte where the template is
  English's (`_english_name`, Q4, an owner default: "Claude design weekly" on a row, "claude_code weekly" in the guard
  bar); in another language a name goes in as written, its first letter in capitals by the language's rule where it
  starts the row's name (`casing.cased`). Where a language's words are longer than English's, Gates' frames give way
  by pure helpers the tests read (`tests/test_skin_gates_fit.py`); English never meets a step it did not take before:
  - The header (`_header_plan`) in `HEADER_GIVE_WAY`'s order, an owner default (Q2) Chris may overturn: the pill's age
    is left out (as before #96), then the word shrinks from 10 px to 9.5 and 9 (`PILL_SIZES`), then it is cut with `…`,
    one letter at least. The title and the guard's shield or capsule never give way; the lamp still tells the status.
  - The hover card's line (`_info_plan`, `INFO_GIVE_WAY`): the reset never gives way; the pace keeps `INFO_GAP` (8 px)
    off it, takes its short form (its signed points, in its colour), then is left out; On pace has no short form.
  - The sign-in footers (`_footer_plan`, `FOOTER_GIVE_WAY`, Q3, an owner default; `STEP_FOOTERS`: a stale reading's
    and a missing sign-in's): when the lead and the step do not fit together the lead is left out and the step drawn
    whole from LEFT, without the space that followed the lead; only a step too long for the line is cut. The guard
    footer (`_hold_plan`, `HOLD_GIVE_WAY`, #157) never cuts its resume: while it does not fit beside its lead the spaces
    round the dot narrow to thin spaces, then the time left steps aside (the hover card's guard bar shows it whole) and
    the dot has its usual spaces again; English's widest lines take these steps too. The other footers keep their cut:
    the lead is the news, the rest is cut to the room it leaves.
  - The strip's window tags (`_strip_tag`) shrink from 11 px to 9 px in half pixels (`STRIP_TAG_SIZES`), keeping
    `STRIP_TAG_AIR` (2 px) off the rail, then are left out; any two capitals or figures fit at 11 px.
  - Marks (Q1, an owner default Chris may overturn): the filled pill and cap badge hold every mark, so no box grows. On
    a plate too short for the second row's 14 px line (under 32 px: the 30 px plate of a short taskbar, and the 30.8
    to 31.6 px plates some taskbars give) the second tag rises `STRIP_TAG_RAISE` (2 px, the least that keeps every mark
    on the plate; 1 px does not) where it holds a mark below (combining class 202 or 220, as Nostromo's and Night
    City's rule) or a glyph of its face that drops below the line (`DESCENDERS`: `()[]_gjpqy{|}¡¿`, `µ þ ŋ ǥ ȷ` and
    the face's other Latin letters that do, measured over the Latin blocks it maps; a language in another script adds
    its letters to that test), decided by its letters (`_strip_tag_raise`). English's tags never rise. Three of the
    face's letters no language writes (`ȴ`, `Ḁ`, `ḁ`) still leave a 32 or 33 px plate by 1 px unraised: the raise is
    held to plates whose line runs past them. The conflicts, recorded in `STRIP_TAG_MEETS` for tags of capitals or
    figures (the strip tags' rule): raised, a second tag's capital with a mark above can meet the first tag's ink where
    that one reaches the foot of its line (Q, a capital with a mark below) by up to 3 px; and unraised by up to 1 px,
    as before #96, on any plate whose rows are 14 px apart (under 36 px, the 34 px plate too).
  - `tests/test_budgets.py` holds the budgets' give-way to the skin's; the frame check (`tests/frame_layout.py`,
    below) holds every frame clear.
- **Skin words (#62).** Starbase's words are `widget.starbase.<group>.<name>`, 72 keys, in capitals in every language: the
  link's word (`.status.*`), the title, the messages, the limits' names and their short forms, the severities, the guard's
  words, the windows, the share, the reset, the cap and the pace. A variant that says one in its own way has a key with its
  id in it, `widget.starbase.<variant>.<group>.<name>`, and that key wins (`common.Words`): Empire's TRACKING, Republic's
  HOLD · 2H 14M. The four looks never read the model, the catalog or a clock: `common.read` makes a `View` of the model in
  the variant's words, with each text's shorter forms beside it, and a look picks what fits. The rules are Nostromo's: a
  name in the language's capitals, the command as typed, ages and countdowns as formats, a percent tight on a reading and a
  cap tag and as the language writes it in a share and the guard's lines; the pace's points carry a true minus. Where a
  language's words are longer than English's each look gives way by pure helpers (`fit_head`, `fit_line`, the message's and
  the guard's lines) in the order its part of the drawing recipe gives (`design/mockups/starbase/DESIGN_NOTES.md`): a
  shorter form, then tighter, then smaller (`Board.fit`), down to 9 px (`common.SMALLEST`); a word is cut only when no form
  of it fits, and the link's word and a hold are never left out. A word with a mark over a capital or under its line (É,
  Ş) moves the least it must to stay in its block (`Board.seat`), and is set a px smaller only where it has marks on both
  sides and no room; a reading's parts keep one baseline (`Board.seat_line`), so a decimal comma stays on its block too.
  `tests/test_skin_starbase_fit.py` reads each look's order step by step, and holds every look's frames in the four
  languages and the pseudo-locale, two states at once too. Each look's width budgets are in `tests/starbase_<variant>.py`
  (`tests/starbase_looks.py` says what a look's module answers), and `budgets.notes()` gives the `_budget.<key>` notes.
- **Toast and alert words (#97).** The tray's toasts read `toast.*` (18 keys, a top-level group: `tray.*` holds the
  tooltip's and the menu's words), worded in the app's language when each is shown, so a language change reaches the
  next one. `app.py` words the release toast (`update_toast_title`, `update_toast_body`: `{app}` is `app.APP_NAME`, the
  monitor's name as written, `{version}` a plain version) and the note after a silent update (`update_note_title`,
  `update_note_words`, `update_note_text`; see "Updates"), reading the locale through `toast_locale(self.locale)`
  (English when it cannot be read). `data/alerts.py` words the alerts from `toast.alert.*` (`_title`, `_name`,
  `_reset_text`, `_credits_text`). English keeps its own case of a limit's name byte for byte: `_name`'s
  `text[:1].upper() + text[1:].lower()` over the catalog's English, the scope in capitals first ("Claude opus 5
  weekly"; `tests/test_casing_sites.py` lists the four calls). Every other language, the pseudo-locale too, takes the
  catalog's words as written and puts a name in as written, its first letter in capitals by the locale's rule only
  where it starts the title (`_starts`); the template's words are never cased. The `gates` skin's row differs: it keeps
  English's case wherever its own template is English's (#96 Q4), so until a language has both keys a row and an
  alert can name one limit differently ("Claude design weekly", "Claude Design weekly"), as the name keys' notes say. A
  kind no catalog has words for is named from its code (identity text), a limit with no label by its kind, else by its
  model.
  A reset announced as its window ends is named then, in that moment's locale, from the kind, label, model and surface
  kept from the limit's last reading. English's credits keep the code after the last amount (`{limit}` is
  `10,000.00 USD`). `app.UPDATE_TOAST_BODY` and `UPDATE_NOTE_TITLE` stay as English's records, held to `en.json`; no
  `MonitorApp` method names them. Each toast's budget box composes every toast the code words in the language
  (`tests/toast_words.toast_sweep`: every format tag and clock, three release versions, every count pair of the note,
  the alerts of every name shape, a week of reset times, credits with and without a limit and a currency) and carries
  its keys: English keeps within Windows' 48 characters of title and 200 of text (47 and 180 at worst), and no
  language passes the tray's 63 and 255 or the note's 250; the pseudo-locale's longest note (one session and 9999
  waits) sits exactly at 250 (`test_budgets.LONGEST_NOTES`). `tests/fixtures/toast_words_english.json`, recorded before
  #97 moved a word, holds every English toast and alert byte for byte (`tests/test_toast_words.py`, worked out in a
  fresh Python with the time zone pinned).
- **Installer and uninstaller (#103).** Setup's and the uninstaller's own texts (24 messages: the boxes, the status
  lines, the download page, the Finish page's sentences, the task and run boxes) are `[CustomMessages]` in
  `installer-messages/<lang>.isl`, one file per language, each the second `MessagesFile` of its `[Languages]` entry after
  Inno Setup's own file (`compiler:Default.isl`, `compiler:Languages\French.isl`, ...), which words Inno's pages and
  buttons. `installer.iss` stays ASCII and names each text by `{cm:Name}` or `CustomMessage('Name')`; `en.isl` holds
  the English with a note above each message (where it shows, its arguments, its line breaks), `fr.isl`, `es.isl` and
  `tr.isl` the French, Spanish and Turkish drafts (#104 to #106). The entries' names are the app's ids (`en`, `fr`, `es`,
  `tr`). English is the first entry, so it is Setup's language for a Windows language it does not offer, and ISCC fills
  a message a language's file lacks from the first language that defines it: English, one warning per missing message
  and language. The release build declares the languages the app offers (`i18n.OFFERED`, all four since
  #107); one not offered yet sits behind `#ifdef AllLanguages`, the review build (`ISCC /DAllLanguages`), never published,
  and moves above it in the change that offers it.
  Setup's language: `LanguageDetectionMethod=uilanguage` (Windows' display language, `GetUserDefaultUILanguage`: the
  entry with its LANGID, else one with its primary language, else English), `ShowLanguageDialog=no`,
  `UsePreviousLanguage=no` (Inno Setup would otherwise take the last install's language, in a silent run too); a
  `/LANG=<name>` naming an entry comes first, and one naming none is ignored. The in-app update passes the app's own
  language, `/LANG=<id>` (`MonitorApp._apply_update`, `app.setup_language`; `update_check` passes only an id of
  `SETUP_LANGUAGES`, the entries' names, so never the pseudo-locale, and nothing for anything else), so Setup and the
  uninstaller it leaves speak the language chosen in the app; a build that lacks it passes over it. An updater from
  before this change (v1.1.5's, 2.3.0's and older) passes none: that update, like a first install by hand, follows
  Windows' display language, the app's pick for the same display language; the inputs can differ, as "Detection"
  says. The uninstaller speaks the language of the last Setup run (Setup records it and hands it
  that language's messages) and passes it to the exe as `--remove-setup <report> --lang <name>`, after the report's
  path, and `main.py` words the report in it when the app offers it, else in English (#102). Inno Setup has no plural
  forms: each count has
  two messages, `...One` for 1 and `...Other` (the count as `%1`) for more, chosen in `EndedNote`: CLDR's choice for
  every count from 1 to 999,999 in all four languages. Setup's boxes are all `SuppressibleMsgBox`: in a silent run with
  `/SUPPRESSMSGBOXES` (every update passes it) a box is not shown but logged with its text
  (`Defaulting to <answer> for suppressed message box (<buttons>):` and the text on the next line); a silent run without
  that switch shows it (logged as `Message box (<buttons>):` and the text). The uninstaller's three boxes (a monitor
  that stays, deleting the settings and usage history, what is left in Claude Code) are plain `MsgBox`es behind
  `UninstallSilent`, never shown or logged in a silent uninstall. Names stay as written in every language (#86): the
  product, the publisher, the Start-menu folder and its two shortcuts, and the name in Apps
  (`UninstallDisplayName=Claude Usage Monitor version {#AppVer}`, which Setup would otherwise build from the language's
  `NameAndVersion`). `tests/fixtures/installer_words_english.json`, recorded from the script before #103 moved a word,
  holds every English text and name byte for byte; `tests/test_installer_words.py` renders each site of today's script
  with `en.isl` against it (`tests/installer_words.py`), and holds each language's file to English's shape (arguments,
  line breaks, the access key, no literal `%`, the names that stay, UTF-8 without a BOM, NFC). A language the release
  build declares must have every message; the others' gaps are listed (`python tests/installer_words.py --todo`). Inno
  Setup is 6.7.1, exactly: the script's guard refuses any other version.
- **Test tools (#89).** The pseudo-locale (`i18n.PSEUDO`, `pseudo`) is `en.json` made longer (about 40%), accented
  (`İ ı ğ ş é ñ` among the look-alikes) and bracketed (`i18n.pseudo_text`), so English left over, a missing glyph
  and a cut end all show. A dev instance shows it with `USAGE_MONITOR_LANG=pseudo`, and the dev server with
  `--lang pseudo` (or any catalog language, offered or not); it is never offered and never a setting, and its formats
  are English's with #91's two changes (see "Formats"). `python -m usage_monitor.i18n` runs the catalog check
  (`i18n.check_catalog`) on every catalog language. It fails on a key `en.json` lacks, a key that is not a dotted name,
  text that is not plain NFC, a placeholder that is not a plain `{name}` or differs from English's, a command
  (`i18n.COMMANDS`) inside a string, plural forms other than the language's CLDR categories, and a Save-dialog filter
  label (a key ending in `.filter`) that pywebview's rule (`i18n.FILE_FILTER`) refuses. The keys a language lacks fail
  it only once it is offered; until then they are its to-do list. Width budgets (`tests/budgets.py`) list the widgets'
  fixed boxes with their room, and the lines that hold several side by side. Each box is measured as its skin draws
  it: Nostromo on its own canvas at every display scale and at the smaller scales a short taskbar draws its strip at,
  Night City through its ink and its fit function (a box that shrinks its text is measured at the size it shrinks to),
  Gates in its own faces (its pill word and strip tags at the size they shrink to, `gates_fit`, `gates_tag`), the
  tray numbers in device px, and the money figures, the tray tooltip and the toasts in
  UTF-16 units. A pixel box's budget is its room, or what English already takes where it runs past by design; a
  character box's budget is its limit. Each language's longest figures go in too, as `formats` writes them for every
  format tag (`100 %`, `%100`, `5,96 $`, each tag's times and day clocks on either clock, the widest countdowns and
  ages), in capitals in Nostromo and Night City and glued in the guard's statement, as the skins draw them; the
  dashboard's money boxes take the page's own widest figures (`PAGE_MONEY`), tight as the page draws them. A box's
  catalog keys (`Box.keys`) are measured in each language too; since #93 the boxes that draw the view model's status
  word carry its key, and each key's `_budget.<key>` note in `en.json` names every box it sits in. The tray tooltip is
  a composing box (so is each toast's since #97, "Toast and alert words"): it measures the worst-case tooltips
  `app.tray_tooltip` words in the language, after the drop rule
  (`tests/widget_words.tooltip_sweep`). Those are two limits at 100 % in each status, in every format tag and clock,
  as a dev instance, with the guard holding at a resume clock and a countdown of every length they take: the clock
  alone (a resume the same day) and with its weekday (another day), on every weekday at hours of one and two digits
  before and after noon; the countdown at every minute under a day, every hour from a day to a week, and under a
  minute. Clock and countdown are paired freely, so a figure can come out longer than the longest real tooltip, never
  shorter. Since #104's a0 the sweep also tries the guard holding with no resume time and the guard armed, in each
  status and tag, so a translation of either that runs past the limit is cut in the sweep, which
  `test_every_language_fits_the_tooltip_in_every_tag` refuses (the box measures the tooltips after the drop rule and the
  cut, so `budgets.over` cannot see one). That test holds every real language's tooltips to the ones worded with no limit
  (the whole guard phrase kept), whatever words the catalogs hold.
  Since #94 a key with a placeholder is filled as the skin fills it (`Box.fills`: each placeholder takes the language's
  longest figures, the signed points, an age, a cap's number, a name, Claude Code's name or the command), or its box
  composes its whole texts (each skin's guard line composes through the skin's own `_guard_statement`). A box of a skin
  whose own words are keys (`budgets.WORDED`: Nostromo, Night City, Gates and Starbase) is measured in the pseudo-locale by
  those keys made pseudo and filled, not by its English made pseudo, and a box of figures alone, or Night City's and
  Gates' brand marks (`Box.words=False`), by the text as the pseudo-locale draws it. A line
  gives way as its skin does (`Line.gives_way`: a box cut to its first letter and the ellipsis, left out, or replaced by
  another box) and is reported only if it is still over after its last step; Nostromo's sign-in lines and strip tags
  are measured at the step they shrink to (`nostromo_fit`). Nostromo's header boxes take their rooms from Q2's order
  (`_header_room`), and in a language its own rooms (`header_room`): beside its own widest texts and each format tag's
  own age and hold chip, so a text past them is reported as the cut the header makes. Night City's header, band and
  hover line take their give-way and their boxes' rooms from the skin's tuples the same way (`NC_PLANS`, `_nc_room`; a
  box that gives way by becoming another, the hold chip HOLD alone and the pace its points, has that box's room), and
  in a language its own (`nc_room`, beside each format tag's own ages, hold chips and resets, `nc_tags`). Its GUARD
  chip, chosen last in the room the header's word leaves, is held to the least of the headers English draws it in
  (LIVE's and PAUSED's: the stale band takes the header's place in the other statuses), beside the language's own
  LIVE tag and paused word (`nc_guard_room`). Its strip
  labels are measured at the size they shrink to (`night_city_label`), and the pace's points, which have no key, as
  English writes them in every language. Gates' header, hover line and footers (#96) take their give-way and rooms from
  its tuples the same way (`G_PLANS`, one plan per footer kind, so no lead is budgeted beside another kind's rest; the
  header's word carries the pill's age beside it where Q2's order keeps it there, `GHeaderPlan`, so any order of
  `HEADER_GIVE_WAY` is followed; a sign-in step past its room beside its lead is reported as the lead left out,
  `Box.gives`, since the step is drawn whole), and in a language its own (`g_room`, beside each format tag's resets,
  ages and the widest guard rest its clocks and countdowns make, `g_tags`); its rows' rooms are beside the language's
  own widest label, tag and value. The pill's text, its
  word and age, is held per status to the least of the headers English shows that status's widest age in, beside the
  language's own word, at the size Q2's order draws it whole at (`g_pill_room`: RATE LIMITED's without the holding
  capsule only; each status word's note gives its own), and the cap badge to the least
  its rows leave it where English shows its widest badge (`g_badge_room`), and outside English the dashboard's money
  boxes `MONEY_ROOM` characters, the room the page makes since #112 (proven in px by the stand-in's cost step and its
  window test with `page_checks.js`'s `COST_WIDEST`, which `test_budgets.py` ties to `PAGE_MONEY`, so a new CLDR
  figure fails until the three are made again together). `ACCEPTED_CUTS` in `test_budgets.py` holds the cuts a CLDR
  format causes and, since the owner's Q3 (a) on #104 (2026-12-10), a designed
  give-way kept beside a draft's natural word, its reason naming the word kept and the shorter one not taken (a cut the
  word alone causes says so and is among the draft's reviewer questions, `docs/l10n/<lang>.md`). Before French's draft
  the CLDR rows were measured with English's words standing in: the ages Nostromo's header leaves out beside a tag's own hold chip
  (every French tag's but fr-CA's, every Spanish tag's, and in es-CO every age) and the state word Spanish's widest ages
  leave less room; and Night City's (#95), each with its tags and whether a draft's word could settle it: fr-CA's
  12-hour day clock, which the floating row leaves out and beside which the hover line's pace takes its short form;
  the 12-hour day clock of es-ES and most Latin American tags, beside which the pace takes it too; and es-CO's spaced
  day, which the band leaves out beside its widest cause; and Gates' (#96): es-CO's spaced day, beside which the pill
  leaves its age out; French's and Spanish's spaced percent (every French tag but fr-CH; es-ES, es-EA, es-GQ, es-IC
  and es-PH), beside which a full share's row leaves its cap badge out; and most French and Spanish tags' 12-hour day
  clocks (fr-CA's and es-CO's the widest), beside which the guard footer's rest takes its steps (#157). French's
  rows (#104) are measured with French's own words: the guard footer's rest, a full share's badge, tag and name, the
  hold chip's narrow minute, and two the words alone cause (Nostromo's header age beside the 13-letter state words, and
  Gates' status pill, which keeps its word and leaves its age out beside a narrow minute); each row's reason names the
  word kept. Two left with #152's rule (Chris's answers 7 and 9, 2026-12-26: a time and an instruction are never cut):
  Gates' footer reset says RAZ, French's own short form, and Night City's no-sign-in band says SANS ID // VOIR LE
  TABLEAU beside the hold chip. Spanish's rows (#105)
  are measured with Spanish's own words: its 12-hour clocks after HASTA (the floating row's reset) and Hasta (the guard
  footer's rest), the CLDR ages the status pill and the headers leave out, Night City's hold chip after ESPERA, a
  full share's badge beside Tope, and Nostromo's row with English's share words standing in; and one the word alone
  causes (Gates' status pill, which keeps Obsoleto and leaves its age out beside English's 59m too). Turkish's one
  row (#106) is Gates' guard footer's rest after Devam beside a 12-hour clock, which takes its steps (#157);
  Night City's row reset is BİTİŞ, since SIFIRLAMA runs past the row even beside English's own clock.
  `python tests/budgets.py --tooltips` prints each language's
  longest tooltip, which `test_budgets.py` pins as `TOOLTIPS` (en 113, fr 126, es 120, tr 117, pseudo 127 units today;
  the pseudo-locale's is a same-day resume that keeps its countdown at the shell's limit).
  `tests/test_budgets.py` holds each box's measure to the widths the skins work out as the frame dump draws, and every
  drawn run to a box. It pins every room (`python tests/budgets.py --limits` prints them after a skin
  change), fails English that runs past a room it did not run past before, and fails an offered language past a box
  that has no fallback or only shrinks; `python tests/budgets.py --lang <id>` reports any language. The "no English
  left" scan (`tests/english_left.py`) lists the English the frame dump, the tray tooltip, the tray menu and the
  dashboard show under the pseudo-locale. Since #93 the widget half draws in the pseudo-locale a dev instance shows,
  reads each sample state's tooltip plain and with the dev mark, and the menu with every row; since #97 it also reads
  every toast and alert of the toast sweep, with the data a toast holds taken out (`toast_names`,
  `toast_format_words`: the limits' names it words, and as whole words the commands, the currency codes and the
  release versions). The dashboard runs on a
  small DOM (`tests/mini_dom.js`, `tests/english_scan.js`) through every
  dev-server scenario, as an installed monitor and as a dev instance, and in some scenarios with its actions, its
  update banner, Settings, Overview and About during an update in each state of its run (the `update-run:*` passes, #58,
  and the banner's run since #114; a lost link and the monitor closing need timed asks the scan does not make, and the page
  tests hold them), what each update button says
  for every answer the monitor gives (the `update-said:*` passes, #97: Settings' three buttons and the banner's Update
  now and Skip this version, each answered with a result, a refusal by status, no answer or a wait) and its loading and
  failed states. The scan leaves out numbers (the pseudo-locale's U+202F groups and
  U+00A0 before `%` read as English's, and a digit, a plain space and `%` as a digit and `%`, since a widget's wrap
  gives the glued U+00A0 back as a space), what the page marks as data (`translate="no"`, or a `lang` other than the
  page's), the names the skins draw, the product name and #86's brand marks. On the widgets it also leaves out the dev
  instance's "(dev)" mark and, as whole words, the pseudo-locale's weekday names and AM/PM, which are English's formats
  (#91).
  `tests/test_english_left.py` holds the result to `tests/fixtures/english_left.json`, which each extraction ticket
  (#93 to #101) shrinks by recording again (`python tests/english_left.py --record`, which adds new English only with
  `--allow-new`). #98's passes open Overview and Limits: `status:offline`, `status:rate_limited`, `status:paused` and
  `status:loading` (each with the detail the data layer words for it, `english_left.STATUS_DETAILS`), `link-lost` (the
  monitor never answers the state), `reports-stale` (Refresh pressed while every report fails) and `gates` (the state's
  theme and the shell's). Since #102 each status pass also sends the detail's code and values
  (`english_left.STATUS_DETAIL_CODES`), which the page words, so they add no English. The dashboard half also takes
  out, as whole words, the page's weekday and month names and
  AM/PM, and the dev server's plan, scope and surface names (`dashboard_format_words`, `dashboard_names`), which the
  catalog's sentences hold as plain text. About shows the dev server's made-up supporters list, whose tiers and names are
  data, taken out as names too (`dashboard_supporter_names`, #121). The scan never leaves 127.0.0.1: `scan_dashboard` runs
  under `tests/net_guard.py` (installing it in the scan's own Python) and fails on any step off loopback, and
  `english_scan.js` refuses a request or a script off its dev server's origin.
  #98's English guard: `tests/page_words.js` runs the real page (init, the poll loop, the router and the theme scripts it
  loads) on the small DOM against a server of its own that answers from `tests/fixtures/page_words_inputs.json` (the dev
  server's answers at 2026-10-21 16:12 UTC, frozen), with a still clock and a timer queue (TZ=UTC). It reads each region
  (the header's parts, the sidebar, every top part of every page, every card of Overview and Limits, Cost's value and
  credits cards, Efficiency's pipeline card) as drawn in each of the five looks: each text node in the case its element
  takes from the look's sheets (`tests/css_case.js`: the cascade, with the browser's own `text-transform: none` on
  `button`, `input`, `select` and `textarea`), in Gates after `gates.js`, with the attributes people read. `--record`
  wrote `tests/fixtures/page_words_english.json` from the code before #98 moved a word, and refuses to write it again;
  `--record-more` wrote `tests/fixtures/page_words_english_more.json` the same way, from a copy of that code (`git archive
  c05f45d`), for answers the first record lacked (`MORE_CASES`: a 400 and a 404 that carry the monitor's own text, and the
  stale banner after a 400). `test_webui.py` holds the page to both, and holds English's cards to no `translate` mark (as
  before #98). Its other outputs feed the gated tests: the first chrome (before the first
  state, after the 1 s tick and after a failed first poll), the entrances (`motion.js` and every theme script under
  reduced motion, each director's settings kept: every element a director animates holds its words as its own text, in
  English and on a French page) and the French page's unmarked English. `--refresh` (#116) is no record: it presses the
  header's Refresh through its own listener while every report fails, on the five pages with statistics in each look, and
  gives each page's top parts and every request it made; `test_webui.py` holds the stale banner there to the record's, its
  age apart. The small DOM has a `MutationObserver` (its
  records delivered level by level, where a browser delivers them per task) and a tree walker, for `gates.js`.
  In a real browser, `tests/browser/page_probe.js` (Playwright for node with an installed Chromium, not part of pytest)
  is the headless stand-in for the real-web-view tests below. It runs dev servers of its own on 127.0.0.1 with throwaway
  settings and `make_server`'s made-up supporters list, their clock and the page's held at the record's moment, the page
  in UTC. Its steps run in English, the pseudo-locale and each language the app has (`--langs`; the window tests'
  `PAGE_LANGS` are the same, #108), but the ones that hold a record of English: widths (Overview and
  Limits, every look, the normal, warning, critical and stale scenarios and four
  states it answers itself, in 1200 x 780, 1060 x 640 and 720 x 480 windows), clip (the clip test's measure at its four
  sizes, in every language the run is given since #104's a0, the plan's price as the page's formats write it), header (every language and look, each link word, the lost link too, at page
  widths from 704 to 1184 px: the bar's one row never runs past the window, Refresh stays inside it, nothing in the bar is
  cut, `header()`), caps (the CSS capitals, in the normal scenario and then in the states it does not draw, each answered
  as `page_words.js --worlds` answers its case: the status, stale and problem banners' headings, every pace verdict and
  chip and every burn velocity, each view's regions equal to the record's view of that case), record (the page answered
  from the page-words inputs: every region equals the record's live view in every look and page), update (#97's lines)
  and motion (without reduced motion, in English and French: every element a theme's entrance animates is animated, and
  on a French page an English fallback carries `lang="en"` on its own element; since #104's a0 the step answers the page's
  `fr.js` without a card title of each view, `MOTION_FALLBACKS`, so every French view keeps one to check whatever
  `fr.json` holds). The
  widths step also judges each chip (`chips()`): its words' ink, from the font's metrics, clear of a 1 px frame, and the
  chip inside its card. Overseer (#145, in Boy, `overseer-pip` its Pip) draws its screens' collars and its keys' rings past
  their boxes, which the scroll width counts: such an element passes when it runs past by no more than its metal reaches
  (`OVERSEER_DRAWN`) and its words stay inside it, and its English is held to the designed cuts' rules, as Starbase's.
  Outside English, in every look alike, an accent or a cedilla that touches the frame of a chip, plate or key, no more than
  1 px past its box, is counted and printed by look, not failed, until #136 gives the marks room (`marksLater`; Chris's
  choice on #145, 2026-12-26: Republic's plate and Turkish EŞİK's cedilla as Overseer's chips). Outside English (owner question 1) it passes a cut with an ellipsis only as a designed cut
  (`DESIGNED_CUTS`): in one of its looks, its text a whole catalog string, its `title` that text and an ancestor's
  `aria-label` holding it, and in a real language never in the default window (English's words standing in included:
  since #118 English's record names no cut there). It fails any other ellipsis, an ellipsis set on a `NEVER_CUT` element, a nav
  tab over two lines, a chip whose word wraps and a meter bar under `BAR_FLOOR`, and on Limits it reads the first meter
  again with each label far longer than a translation should be (`meterStress()`). On the Overview, outside English, it
  writes what the real words never reach (#98's second review): the burn card's chip longer than its room beside the title
  (`burnStress()`: it moves below the title, leaves the title's lines as they were and stays in the card), a nav tab's
  label long enough for two lines (`navStress()`: its words stay in the tab), one word far longer than a line in the
  first limit card's pace line, verdict and forecast (`sentenceStress()`: each breaks inside the card), and since #118 each
  card's note written wider than its card (`metaStress()`: it moves under its title, wraps inside the card, is never cut and
  leaves the title's lines as they were). On the Overview, in every language, look, state and size, and in the normal
  scenario at every window width from 1000 to 1200 px 10 apart (`FACTS_WIDTHS`, 640 px tall: #117's critic, finding 1), it
  reads each limit card at its widest (`factsStress()`: critical, 100 %, the week's widest reset time at 22:59, a chip
  with the widest of the language's six pace words, since #108; `judgeFacts`): its facts and chip inside the card, at least 2 px off the figure's box (its critical
  highlight), the chip's word on one line in its frame, the card not cutting its content. In every view each figure reads as
  one (`figureFaults()`, #167; the subtabs step reads the same on each tab): a number tile's figure on one line (a look's
  `--n` rule must count on its own face's width a character: Dominion's is .6 em), and a percent's sign no further from its
  figure than .3 of the figure's size, the locale's own space included. An element cut with
  an ellipsis counts as cut once its words run past its content box by more than Chromium's 1/64 px layout unit, which
  whole-px scroll widths do not show under about 1 px (`measure()` gives such a cut's `by` to 0.1 px). In English every
  overflow the record names for a view must be measured there (#98's third review: a record entry the page, or the
  measure, no longer shows fails), and before the step `measure()` is checked on a page of its own (`measureSelfCheck`:
  an ellipsis cut by a third of a px is one item, its `by` under 1 px). The header step also fails where the
  data age is in neither the header nor the health box's UPDATED row (in Starbase's looks also with the guard armed, #140,
  and holding, #154 in Empire and #159 in all four), and where that row beside the tabs (#158) runs past its box, covers a
  tab, or moves the page as the age grows. Beside its guard's plate Empire's age must stand before Refresh (#154). Outside
  English it writes the link's words twice as long: they wrap to at most two lines inside the bar. It does so for the
  no-link word in every look, and for every link word in Starbase's looks while the guard holds and in Overseer
  (`doubledWord`, #159, #160). In every look the product's name takes at most two lines, and the link's lines stand inside
  the link's own box, a key or a screen (`header()`'s `nameLines` and `linkTall`, #159). In Overseer (#150) the header
  step reads the look's drawn metal as the widths step does
  (`OVERSEER_DRAWN`, with the header's own: the mud on the bar's ledge drawn out to the window's edges, 19 px past the
  bar, the bare header's marks, the gauges' collars): the bar passes running past its box when all its parts and words
  stay inside it and it runs no further than that metal (`header()`'s `parts` and `metal`), and a part wider than its box
  by its metal passes with its words and its parts in its flow inside it. The clip step reads Overseer's cards against the
  frame they draw (`CLIP_FRAMED`): the inner box clips nothing, so a card cuts its content off past the frame, or past its
  inner box by more than the glyph boxes of the figures inside it, and the cost card's figures keep 4 px from the frame
  (measured: the figures' glyph boxes run 2 px past the inner box, their ink stays inside it, and the frame is 9 px
  below). The tabs step (#155) opens each page of the sidebar in turn, in every language, look and size, and fails a tab's
  words, or what its look draws beside them (Dominion's open tab's wings), past the tab's content box (`navTabs()`). The
  rooms step (English, the default window;
  Cost's windows table and the tool mix's label column at the narrowest, #99) measures each constrained text's room
  (`rooms()`; the nav tabs as a page in another language lays them out, where Dominion's open tab's wings give way, #155)
  and holds each key `ROOM_KEYS` names to its note, the narrowest of every look's: it reads them all when `--looks` is left
  out, and with only some of them prints their rooms and judges nothing. What it reads from the page is
  `tests/browser/page_checks.js`, which the real-web-view tests evaluate in WebView2 too. The capitals of the elements only those states draw (the banners' headings, the verdicts
  and velocities the normal scenario does not show) are read in a browser by the stand-in alone; the real-web-view
  capitals test reads the normal scenario, and the static cascade (`tests/css_case.js`) covers the rest. Its limits: headless
  Chromium at a device pixel ratio of 1 (WebView2 at 125 or 150 % display scaling rounds text widths otherwise), and the
  daily chart's axis may draw a date fewer than the small DOM's (a note, not a failure).
  #122's odometer step (`--steps odometer`, not a default step) reads History's odometer row (`odometer()`) in every
  look and language, every 10 px from 720 to 1200 px wide (640 px tall) and in the default
  and narrow windows once the report has landed, and from 1000 px up and in those two windows before it lands too, and
  fails: the comparison beside the odometer in a narrow window, or below it in a wider one but with a long total
  (`ODO_LONG`); the digits past their box or over the comparison's words, or the odometer's box into the comparison's,
  with `ODO_STRESS` more digits too (a reading with another count fails); a group sign less than half a pixel from the
  digit beside it (`signs`, #164); an item of `measure()` on the odometer card
  (`measure()` reads `.nm-odo` as a box since #122); anything that moves at landing, the facts under the odometer
  included (`odometerLanding`), or a 12-digit total that would move the columns; a comparison's word past its column or
  its figure on two lines (each comparison at 720, 1017 and 1060 px, and with 12 and 13 digits at 1017); with the
  longest figure a total of 11, 12 and 13 digits gives (`odometer([extra, true])`, every window), a word past the
  column, the figure on three lines, or on two outside `ODO_FIGURE_EDGE`; the same once with motion; and, where today's
  row was right and its column held 12 digits, a reading other than `tests/fixtures/odometer_layout.json`'s (the code at
  c07f51d, made with `--record-odometer`, held by its sha256 in `test_webui.py`; before the report only where today's
  row did not move when it landed), in English and the pseudo-locale only (`RECORD_HOLDS`: the record's French was read
  with English's words standing in, so since #104's a0 French is judged by the rules alone, as any other language). A look
  made after the record (Starbase's four, Overseer) is judged by the rules alone (`recorded`, #164), and in the
  pseudo-locale's windows up to 750 px in `night_city` and `edgerun` the whole card stands 29.19 px lower than the record
  says, by exactly the line #158 gave the data's age (`ODO_CARD_LOWER`). It
  prints the windows where the 12-digit room changed a row that fitted and where
  the longest figure takes two lines, and first checks `odometer()` on made-up rows (`odometerSelfCheck`). The History
  overflow test in the real web view judges `odometer(ODO_STRESS)` and the longest figures the same way
  (`odometer_problems`) and skips, saying so, where 1060 x 640 is the narrow layout at the display's scaling; it reads
  the page after the report only (landing is the stand-in's). `test_webui.py` holds the rules
  (`test_the_odometer_row_rules_hold_in_every_sheet`) and that no `@media` declaration of a look's sheet or motion
  sheet is undone by a later plain rule of the same selector (`media_rules_undone`).
  #112's cost step (`--steps cost`, not a default step) reads the Overview's cost card (`costCard()`, `costStress()`)
  in every look in English, the pseudo-locale, French, Spanish and Turkish, at every 10 px from 1010 to 1200 px wide
  640 px tall and 1017 x 640, the default window, the narrow one and 1400 x 900: as shown, with the widest figure
  (`COST_WIDEST` outside English), with it beside a small one, and outside English with a made-up word in a tile's label
  (and Nostromo's plan line) and with `COST_EXTRA` more digits, which must stack at 1017 x 640 in every look. English,
  and the pseudo-locale where the base fit, are held to `tests/fixtures/cost_card_layout.json` (the code at 7b9aab7,
  made with `--record-cost`, within 0.15 px); every reading outside English is judged by seven rules (`judgeCost`, the
  same as `test_server.py`'s `cost_problems`, both checked on `tests/fixtures/cost_judge_cases.json`): a figure or a
  label past its tile, anything past the cost column, the tiles' figures closer than their gap, stacked though they
  fit, Nostromo's plan block under though it fits beside, the plan block within 2 px of the big figure (beside it their
  texts, under it their boxes), and a cut card. The looks made after the record are judged by the same rules, in English too
  (as shown and with the widest figure; its known `$1000.0K` runs past its tile there as in the record's looks), once a
  reading is taken as its look draws the card (`costAsDrawn`): Overseer's against the frame it draws (`CLIP_FRAMED`, as the
  clip step's), Republic's big figure 2 px left of its column, which its sheet sets. `COST_KNOWN` names what is left to #168
  (Republic, outside English, 1017 to 1030 px wide: the widest figure or the plan's lines up to 7.7 px past the column, over
  nothing), `COST_MOVES_KNOWN` the jump of Empire's ratio row Chris kept (#139) and `COST_CARD_SHORTER` the one view where
  the pseudo-locale's taller heading (#126) makes the card shorter than the record's; each passes only where it is named,
  and one that is gone fails until it is taken off. Two routed states: `cost-widest` (the state and the report agree on a
  $200 plan, a $19,980 cycle and today and the week at $99,949) must show the texts that land from its first frame, and
  in Spanish, French and Turkish `cost-billing` (a billing day, the report held) and the entrance with motion must not
  move the card's tiles, plan block or height once the page has its state. Named edges: a request counted between the
  monitor's read and the report's can change a figure's last digit and move the card once; Nostromo's typing cursor
  (.04 em) and Night City's decode can sit a figure the other way for the moment they draw, within about 2 px of a
  width where the tiles or the plan change place; English's own rare amounts (`$99,950` to `$999,949`) are wider in
  every language and stack too. `test_the_cost_figures_have_room_at_every_width_in_the_real_web_view` judges the same
  readings in WebView2 in the pseudo-locale, French, Spanish and Turkish (the stand-in's `COST_LANGS` adds English), and
  the rest of the Overview by the overflow rules, less the one overflow it found that #112 did not make
  (`COST_OVERVIEW_KNOWN`: in Gates the pseudo-locale's "Where the week went" title, up to 5.7 px past its card at 1017
  to 1030 x 640, the same with a0's theme sheets; no language the app has reaches it, so it stays as it is, #108).
  #124's sidebar step (`--steps sidebar`, not a default step) reads every look's sidebar on the Overview (`sidebar()`) in
  every language, in the narrow window and in 1017, 1060 and 1200 px wide windows 480 to 780 px
  tall, in this browser and in one launched without `--hide-scrollbars`, whose scrollbars take room as WebView2's do
  (checked first to draw them). It fails: the sidebar wider inside than its inner width or a sideways scrollbar; a column
  sidebar taller than its box with no scrollbar; its end out of reach; a tab's words on two lines in English, three
  elsewhere, or into its padding; its tabs read as other than seven; an item of `measure()` in it (`measure()` reads
  the sidebar's own `scroll-x` since #124, so every overflow test sees it); and where the record's view shows no
  scrollbar, a reading other than `tests/fixtures/sidebar_layout.json`'s (the code at c07f51d, made with
  `--record-sidebar`), in English and the pseudo-locale only (`RECORD_HOLDS`, as the odometer's), with the data age's row
  at the end of the tabs where #158 put it in that record's narrow window (`SIDEBAR_AGE`: the pseudo-locale in Nostromo,
  Night City and Edgerun, where it must be). With motion, at 1060 x 640 and 1200 x 560, the pointer enters each tab and the sidebar is read
  for 300 ms (`navJitter()`): in 5 reads or more, the tab moved, the inner height never dropping, never wider inside,
  the tab never past the inner edge. Of the looks made after the record (#164) Overseer has no sidebar and is left out,
  Starbase's four are judged by the rules alone and their hover, which only changes a tab's colour, need not move it. Two
  faults the step found in them are named in `SIDEBAR_KNOWN` with #166, which is to mend them: they pass only where it names them,
  and a named one that is gone fails until it is taken off the list.
  `test_the_sidebar_scrolls_without_a_sideways_scrollbar_in_the_real_web_view` judges the same in WebView2
  (`sidebar_problems`; each tab's hover set as `motion.js` sets it), each look's sidebar scrolling in one window at
  least, and skips, saying so, where Windows reduces motion or every window is the narrow layout. `test_webui.py` holds
  `night_city`'s rules (`test_the_sidebar_rules_keep_night_citys_tabs_inside_it`).
  #126's subtabs step (`--steps subtabs`, not a default step) opens the Overview in the dev server's `fable` scenario in
  every language the app has and the pseudo-locale, in every look (Overseer and Starbase's four with the others: `SUBTAB_LOOKS`), at
  the three sizes, and chooses each sub-tab in turn (`subTabsRead()`). It fails: on ALL, the head taller than with the row
  taken out, or a card's box other than then; on any tab, a tab's word cut, the row over the title or the sentence, the head
  wider than its box or another height than on ALL; at 1200 x 780 and 1060 x 640, a card's box other than on ALL (B's
  promise; at 720 x 480 Chris accepted moves, 2026-12-23); at every size, anything in the Overview's cards that runs past its
  room (`measure()`) on a tab and not on ALL, as shown and with the widest figures written into the cost card
  (`subTabsStress()`: costStress's widest money figure in the hero and the money tiles, a share of 9.9 % or 100 %, 99,999
  requests; ALL read with the same figures), the cost card's fit checks for each tab (the plan's critic, M8); and in English
  once a look, Right from ALL not choosing 5H with
  the focus kept on it through the repaint, a focused tab drawn as an unfocused one, under forced colours the chosen
  tab's ground an unchosen one's or the chosen limit card edged as an unchosen one, or, with the focus on FABLE, a reading
  without its limit leaving the focus anywhere but on the chosen tab, ALL, or, once the limit is back, the focus not
  following the choice kept for it to FABLE (#126's recheck). #126's review added, in every language and look:
  the first paint (5H saved, the first state held back: the head's or a card's move when it lands; at every size since
  #126's recheck), and the
  states the `fable` scenario at the records' moment never draws (`SUBTAB_STATES`: `normal`, whose week has no Fable request;
  `stale`, whose 5H pace line must be drawn otherwise than the live one's in English; and `fable` early in a cycle, at
  2026-12-03, where the week began before the cycle), at 1200 x 780 and 1060 x 640, each card's box on their tabs as on ALL and
  nothing new past its room. #126's recheck added the `held` state (ALL with one model row, the cost report's models cut to
  one, at every size: each tab's line across that row's room, nothing past its card), on every tab the tabs on one line and
  the row's foot on the title's (`SUBTAB_FOOT`: 1 px above it in Gates and Empire, which centre a shorter row in the title's
  line, 2 px in Federation, by their baselines, and in Empire at 720 x 480 the title's top), or whole under the title where
  a `SUBTAB_KNOWN` head entry says so (`under`), and on 5H, 7D and the scoped tab the cost card's own chart's text
  (`chartText()`). Chris's answer 3 (2026-12-24) added, outside English, the heading's contents centred as it grows
  (`subtabCentred`): beside a sentence that takes more room than the title, the title at the middle of the head's content
  box, and where the sentence or the row has a line of its own, the three together there. On ALL a head that keeps its
  height with the row keeps its title where it stood before #126, unless a `SUBTAB_KNOWN` `title` entry names the view: the
  centring cannot tell whether a head grew, and outside English it also stands the title at the middle of Nostromo's 36 px
  heads (French at 1200 x 780, Spanish and Turkish at 1060 x 640), 5 px above the sentence's foot, where English's same head
  keeps it. Chris kept them (his answer 7, 2026-12-24). What moves all the same is named in
  `SUBTAB_KNOWN`, and each entry fails the step where it names a view it did not move in. Chris's answer 6 (2026-12-24,
  "fix them") added, at 1200 x 780 and 1060 x 640 in English, French, Spanish and Turkish, each re-counted card's title and
  note held to the line ALL's take on every tab (`subtabLines`, `subTabsRead()`'s `titles`: each one's top in its card's
  title row and its height, within 1 px), so a note that goes under its title or takes another line fails even where the card
  keeps its box; no such entry is named. It also added the `own` state, in French, Spanish and Turkish: the page's state
  answered with the session's and the week's resets a day earlier, as an expired sign-in's last reading outlives its
  windows, so the cost card's note names this PC's own block or 7 days (`subtabOwnWords` fails a note that does not).
  English's own-window note ("this PC's own block", "this PC's last 7 days") went under its title at 1060 x 640 in Night
  City, Edgerun and Republic (the cards under it moved) and took two lines in Dominion; Chris's answer 8a (2026-12-24) gave
  it shorter words, "block, this PC" and "7 days, this PC", and the `own` state runs in English too.
  The review of answer 6 added: in every language, look, size and state, where on ALL and on a tab the cost card's share
  stands beside its figure, as tall, and the figure's words are as large, the figure where ALL's stands (`subtabFigure`,
  `subTabsRead()`'s `hero`: its words' middle in the card, within 1 px), which Gates' first sub-tab rule failed by 2 px at
  720 x 480 outside English; `stale` and `early` on every tab; and the `sonnet` and `sonnet-early` states in French, Spanish
  and Turkish, the page's scoped limit named Sonnet (a six-letter model, as the usage API's `seven_day_<model>` windows
  name one), whose cache card's note must name it (`subtabNameWords`). English's "{name} only" went under its title in
  Republic at 1060 x 640 with that name; Chris's answer 8c (2026-12-24) made it the name alone, "{name}", and the `sonnet`
  states run in English too.
  Chris's answer 8b (2026-12-24) added the `failed` state in every language: the cost report answered 500 with a billing
  day set, where on ALL and on every tab the cost, cache and model mix cards must be failed (`subtabFailedCards`) and no
  card may move.
  Overseer runs in Pip alone: its colours change colours only (`test_overseers_colours_change_colours_only`).
  Since #125 every test run through `run_page_probe` fails, naming the face, where a font did not load in its window
  (`_PAGE_PROBE` reads `document.fonts` at its end): its words would have been measured in a fallback face. The cause
  #125 found was the server's: a fresh server's listen backlog of 5 lost a page's first burst of font requests in about
  half of the first windows; `_Httpd.request_queue_size` is 64.
  The real-web-view tests in `tests/test_server.py` (gated; they open WebView2 windows parked off screen): the clip test
  in English and the pseudo-locale; `test_overview_and_limits_overflow_nothing_in_the_real_web_view` (every look,
  English and the pseudo-locale, `measure()` at the three sizes, English allowed only the record's known overflows, each
  measured in every view it names (since #98's third review; a cut under a px at a device pixel ratio of 1 alone), and the
  pseudo-locale only the designed cuts, judged by `overflow_problems` as the stand-in judges them, and since #98's second
  review `chips()` there too, each chip held by `chip_problems` to the stand-in's rules: its ink clear of a 1 px frame,
  its frame inside its card, and outside English its word on one line; since #117 on the Overview `factsStress()` too,
  held by `facts_problems` as the stand-in's `judgeFacts` holds it, in every language);
  `test_the_overview_limit_facts_make_room_at_every_width_in_the_real_web_view` (#117: every look and
  language, `factsStress()` at `FACTS_SIZES`, 1000 to 1200 px 10 apart, 640 px tall: the critic's finding 1 in the
  user's display scaling and scrollbar gutter);
  `test_css_capitals_read_as_todays_english_in_the_real_web_view` (the header, the sidebar and the headings against the
  page-words record, the CSS capitals, and #97's update texts, which #97 left to #98); and
  `test_webview2_follows_the_language_the_dashboard_passes_in_the_real_web_view` (`navigator.language` follows
  `--lang`). The page they measure is a copy of `webui/` whose `index.html` loads a script that holds `Date` at the dev
  server's moment (`held_webui`), so the page draws what its stand-in draws. They read a page once `settled()` says no
  boot and no entrance is playing: WebView2 plays both unless Windows reduces motion.
  #99's English guards were made from the code at 12245c9 (a `git archive` copy) before any other change, and are never
  made again: `tests/page_words.js --record-stats` wrote `tests/fixtures/page_words_english_stats.json` (`--stats`: every
  card of Cost & value, Efficiency and History, and the parts above them, in 85 cases and five looks: the live page, every
  window and metric, every answer and failure of the reports, the states the dev data never reaches, the counts of one,
  every export outcome), and `tests/webui_charts.js --record` wrote `tests/fixtures/charts_english.json` (every builder's
  SVG over 208 cases in four settings: `charts.js` alone, with English's formats, with English's formats and catalog, and on
  a page that measures text). `test_webui.py` holds both files by their sha256, the page to the first (Gates' first frame
  by #98's rule) and every chart to the second. In a browser, `tests/fixtures/chart_labels_english.json` holds English's
  charts as 12245c9 drew them (the stand-in's charts step with `--record-charts` on that copy: every look, page with a chart
  and size; each chart's texts with their x, y and class): the measured gutters and the x-label drop change nothing in
  English, and a line chart draws the same x labels (decision 2). `chartText()` judges each chart text across by its
  advance box (its x, its anchor and `getComputedTextLength()`, through the svg's scale) against its svg and its card's
  content box, up and down by its ink (a canvas's `measureText()` at the text's font, from its baseline) against its card's
  content box, and the texts of a chart against each other (advance boxes across, glyph cells up and down), at
  `CHART_TOLERANCE` (0.5 px): the code at 12245c9 drew no English text past that in any look, page, size or scenario (its
  farthest ends at its svg's edge, 0 to 0.02 px; its ink at least 2 px inside its card), where the client rect, which
  Chromium rounds out to whole px, reads 1 px past, and a line chart's forecast label, which sits on the chart's top edge,
  has its glyph cells 1 px above the svg (decision 1). The stand-in's steps open the statistics pages
  too (widths in the normal and stale scenarios and every routed state; caps with the export lines and six of the record's
  states; record; rooms, the windows table and the tool mix's label column at the narrowest window; motion, the stat values
  with it) and add two: charts (above; since #99's review also the language of `charts.js`'s own words and of the tool
  mix's other row, Efficiency drawn again with more tools than it names: `lang="en"` where English stands in, none in
  English, and Gates' legend `Less`/`More` in English's words, in capitals in a translation) and shift (the cost-card height
  test, in every language the run is given since #104's a0; the window test runs English and the pseudo-locale). The caps
  step fails a page with no element of a `CSS_CAPS` selector but those a page
  draws only in some states (`CAPS_STATE_BOUND`, and on the statistics pages `CAPS_STATE_BOUND_STATS`), and so does
  `stats_caps_problems` (and when the capitals of fewer selectors than it asked come back). `--zone` shows which regions
  hang on the time zone: in America/Toronto and Asia/Tokyo the value card, the windows table's titles, Efficiency's toolbar
  and its pipeline read otherwise (`STATS_ZONE_BOUND`), every other region as in UTC. The English scan's #98 passes open the
  three pages too, and its `export:*` passes (`EXPORT_ANSWERS`) press History's two buttons for every outcome, with the
  app's save dialog or the export route; the
  browser's `Failed to fetch` and the dialog's Python error show as data (`DATA_ENGLISH`), which the scan skips, and the
  passes add no English to the record (`test_the_statistics_passes_show_only_pseudo_and_102s`). The real-web-view tests gain
  `test_cost_efficiency_and_history_overflow_nothing_in_the_real_web_view` (every look in English, the pseudo-locale and
  French: `measure()`, `chips()` and `chartText()` at the three sizes, on Limits' and Overview's charts too, which are
  #99's code), `test_the_statistics_pages_read_as_todays_english_in_the_real_web_view` (every look: each region but the
  zone-bound ones against the statistics record, the CSS capitals, the export lines written into their line) and the cost
  cards' height test in the pseudo-locale.
  #100's English guard was made from the code at 70a1783 (a `git archive` copy) before any other change, and is never made
  again: `tests/page_words.js --record-forms` wrote `tests/fixtures/page_words_english_forms.json` (`--forms`: every card
  of Settings and About, the status line, and the sign-in help's parts above Overview's cards, in 154 cases and five looks:
  every guard state, every setup answer, each setting saved, each theme card and colour, every status line and field
  line, About's supporters list in each answer, the help's buttons pressed). Its small server answers the form pages'
  routes (`/api/guard`, its resume and setup, `/api/supporters`, a change saved) in a forms world only, and its cases take
  steps (`fill`, `change`, `click` with `nth` and `optional`) and a clipboard that takes the text, refuses it, throws or is
  missing. `test_webui.py` holds it by its sha256, and the page to it (Gates' first frame by #98's rule). `--gates-held`
  reads Gates once the state is in with `gates.js` held back, in every record `run()` reads (#101; #100's critic 4 for
  the forms): the page stores what Gates shows. `--worlds forms:<name>` prints a forms case's world for the stand-in.
  The stand-in's steps open Settings, About and the help too (`--pages ...,settings,about,help`; the help on Limits, where
  Overview's own English entries, #117's and #118's, stay out): widths in the normal scenario (Settings, About), the guard
  scenario (Settings) and no_login and refused (the help; stale is the step's own scenario), and in each of
  `FORM_WIDTH_CASES`, the forms record's cases answered in the browser as `page_words.js` answers them (`formsRoutes`,
  `formsSteps`), each also judged by `formChecks()` (each list inside its card; each of Gates' colour buttons 86 px wide,
  `ACCENT_WIDTH`, its words inside it, on two lines at most outside English; each row of settings leaves its words
  `ROW_WORDS_MIN` beside its control, and they stay in their own column, #108: `measure()` reads words against words, not
  against a list or a button); caps (Settings' and About's `CSS_CAPS`, the
  status lines `STATUS_LINES` written into Settings' line, and every region of `FORM_CAPS_CASES` against the forms
  record's view of the case); record (Settings and About against the record's live view); rooms (Gates' colour buttons
  and the switches' words); motion (Settings with the guard holding, About, the help: Settings and About take the card
  entrance only, `motion.js` types nothing on a form page, so there the step holds that none of their words is typed or
  decoded; the help is typed as Limits is). `--forms` picks some of the cases;
  `--port` gives the dev servers a port of their own. `measure()` compares words with other words line by line (#100: a
  name or a path in a sentence that wraps across two lines read as one box over both lines before), and holds the words of
  a banner (`.nm-msg`, the sign-in help among them) inside it as it holds a card's (#100's review: the help's paragraph ran
  past Nostromo's box in the pseudo-locale, unmeasured). A reading of Settings that judged nothing fails: no list, no row, or in
  Gates not its 7 colour buttons (`GATES_ACCENTS`; `formChecks()`'s `swatches` says whether `gates.js` had drawn them, and
  the step and the real-web-view probe wait for them, but where a case holds `/api/themes` back). The caps step also
  lets Settings and About show no tag (`CAPS_STATE_BOUND_FORMS`). The English scan's actions pass presses the theme
  picker's buttons too, each on a page opened afresh (a theme card, a colour: they have no `data-action`), and its Gates
  pass opens Settings and About and presses Gates' own colours and modes; the scan answers what the picker saves itself,
  so the dev server keeps the scenario's theme for the passes after it
  (`test_the_theme_picker_and_gates_settings_are_scanned`). The real-web-view tests gain
  `test_settings_about_and_the_help_overflow_nothing_in_the_real_web_view` (every look in English, the pseudo-locale and
  French: `measure()`, `chips()` and `formChecks()` at the three sizes, on Settings and About in the normal scenario,
  Settings in the guard scenario and the help on Limits in no_login, stale and refused) and
  `test_settings_and_about_read_as_todays_english_in_the_real_web_view` (every look, the dev server's guard armed as the
  record's world arms it: each region against the record's dev-instance view, the dev server's claude path read as the
  record's and its version held at the record's, `pin_record_version`, so a release's VERSION bump changes no English
  there; the CSS capitals with no form word stored in capitals, the status lines written into their line).
  #102 recorded Python's English before it gave a line a code, from the code at ff2fa46 (a copy of it: `git archive`),
  never to be recorded again. `tests/python_words.py` (`python tests/net_guard.py -m tests.python_words`) drives every
  branch that words a line, in-process on fakes (setup's status, install and remove; each refusal of the local API; the
  export's results; each status detail; the supporters list's failures; the report ids; a scoped over item), and wrote
  `tests/fixtures/python_words_english.json` (`--record`; `--answers` prints each answer as its route gives it).
  `tests/test_python_words.py` holds the record's bytes, that Python says what it holds, and that each site of
  `setup.py`, `server.py` and `dashboard.py` that words a line is said by a case (a scan of the source).
  `tests/page_words.js --record-python <answers>` wrote `tests/fixtures/page_words_english_python.json`, the page's views
  of those answers in the five looks: each region's text, attributes and markup. The gated
  `test_the_page_shows_pythons_words_as_recorded` and `test_pythons_words_keep_todays_english_markup` hold the page to it,
  with the owner's one change applied to the record's three supporters failures and any other difference failing (the six
  codes' words are held by `APPROVED_SUPPORTERS_CODES`, and the page's reading of each by `tests/python_words_checks.js`,
  which also reads the guard card, `exportData` and `syncThemePicker` outside English);
  `tests/test_python_codes.py` holds Python's side (every line has a code, and its key filled with its values is its text).
  The stand-in reads the record's cases in a browser (`--worlds python:<name> --python <answers>`: `PYTHON_RECORD_CASES`
  in the record step, `PYTHON_WIDTH_CASES`, the guard card with Python's longest lines, in the widths step) and writes
  each guard box as one long word (`guardStress`); its status-offline state sends the detail's code beside its English.
  `test_the_guard_boxes_break_a_long_word_in_the_real_web_view` does the last in WebView2 (the pseudo-locale, every look,
  the three windows).
  #101 recorded what its change touches from the code at 923f04d (a `git archive` copy) before any other change, never to
  be recorded again: `tests/page_words.js --record-boots` (`page_words_english_boots.json`: each look's boot as drawn on
  the small DOM with `motion.js` and its theme script, motion on, a frame at a time, at the frame it keeps, with `nostromo`'s
  typed frames and step count and `night_city`'s decoration), `tests/css_case.js --record-words` (`css_words_english.json`:
  each word a stylesheet draws with `content`, on its host, with the text-transform it takes and the words as drawn) and
  `tests/page_words.js --record-gates-tips` (`gates_tips_english.json`: every chart item's and tile's aria-label, data-tip
  and tooltip in Gates' views of the main, more and statistics records). `--boots --catalog <page.json>` draws the boots on
  a page in another language, `css_case.js --vars <sheet>` reads the words through a words sheet, and `--gates-tips`
  also counts the targets that carry `data-tip-look` (`tipLooks`: in Gates' views, and none in the other looks). The
  owner's change to Gates' status line (M1-M3) is
  `tests/fixtures/gates_status_approved.json`, which the record tests, the forms capitals judge and the stand-in read. The
  English scan's dashboard half also judges the words sheet and the boots in the pseudo-locale (`theme_words_english`).
  The stand-in's `words` step (`page_checks.js`: `catchBoot()` before the page's scripts keeps the boot at its record's
  frame, `bootCaught()`; `wordHosts()` measures each CSS word drawn; `readWords()` reads a record's words on their hosts,
  or ones made for the reading) plays each look's boot at the three windows in every language
  (every word element inside its room; in English the record's words), and shows the CSS words in the warning and
  critical scenarios (Overview and Limits), on Settings, a field's error (`forms:field-cap-high`), the charts held before
  their reports and the update banner (each word inside its room and box, a chip or a plate on one line, in English the
  record's words); its rooms step measures the four new rooms (`chip`, `chipCrit`, `active`, `update`), its caps step
  writes the three themes' saved lines too (`STATUS_LINES`), and Gates' calendar legend is held to its catalog's words.
  The real-web-view tests gain `test_the_boots_and_css_words_read_as_todays_english_in_the_real_web_view` (every look: the
  boot against its record, caught by a script of the served copy, `held_webui(catch_boot=True)`; each CSS word as drawn),
  `test_the_boots_and_css_words_overflow_nothing_in_the_real_web_view` (every look in every language,
  French's chips two made-up words each: the boot and the CSS words at the three windows, `words_problems`),
  `test_gates_chart_tooltips_read_as_today_in_the_real_web_view` (every chart item hovered: the tooltip shows the item's
  tip, a dated one its label in Gates' case) and `test_a_french_gates_page_reads_in_one_case_in_the_real_web_view` (no
  month or weekday name in capitals; `oneCase()`). Where Windows asks for reduced motion no boot plays: the two words
  tests judge the CSS words, then skip (`boots_played`). Outside English the words step and the overflow test also write
  `night_city`'s boot heading and link name far longer than their room (`catchBoot()`'s `stress`: they must wrap inside
  it) and read where a warning or critical Limits card's note sits (`metaRows()`: on a line of its own; the Overview's too
  since #118, and the stand-in asks a look that draws the chip for one on each page).
  #123 (Settings' status line pinned, and cleared after 6 s): `tests/fixtures/status_line_english.json` is English's line
  as the code at c07f51d drew it, made first by the stand-in's `pin` step with `--record-pin` on a `git archive` copy and
  never made again (`test_webui.py` holds it by its sha256 and its shape): the empty line's computed style, attributes,
  height and slot, and the saved line's words and where they sit, in every look at the three windows at 100, 125 and
  150 % display scaling. The `pin` step (not among the default steps: `--steps pin`, about 13 minutes) opens Settings in
  every look and language at each window and scaling (the page at the window's size less its frame, over the scaling, at
  that device pixel ratio) with reduced motion, and at 100 % with motion, and makes a real save: the line in view at the
  page's top and middle, its bar on `#main`'s bottom edge with as much room under its words as `#main`'s bottom padding,
  nothing of `#main` drawn over it or raised into its layer (`statusPinOver()`: `elementsFromPoint` along the bar with
  every part of `#main` hit-testable, and each positive z-index outside a stacking context), at the end nothing covered,
  the cards and the page's height as without a line (either way), English's empty line and saved words the record's, no
  motion as it is written, and a control scrolled under the bar and reached with Tab clear of it, with a one-line and a
  4-line line. It prints the bar's share of the page in each view. #144 (Chris's choice, 2026-12-26) holds one named
  difference from the record (`PIN_END_ROUNDING`): the empty line's distance to the page's end is read to the page's exact
  end (`statusPin()`'s `exactEnd`, the scroll height before it is rounded to a whole px), because Overseer's and Starbase's
  theme cards, added since the record, made the page taller by a fraction of a px and the whole-px end rounded the other
  way in 8 readings with nothing moved; the line's height and its gap below the lowest card are held as before, Settings'
  theme cards must be the record's three and those two, and the exact end must be what the scroll height rounds. The
  record is not made again. The line's count runs on the page's clock, which the
  step holds, so the line stays while it is read; then in each look the clock is moved on a second at a time
  (`statusPinClock()`): still there after 5 s, gone after 6 to 10, the empty page again and nothing moving, and once a
  language the pointer resting on the bar holds it. `test_webui.py` holds the sheets' rules
  (`test_the_status_line_is_pinned_while_it_shows_in_every_theme`, `test_the_pin_reaches_mains_bottom_edge_in_every_window`,
  `test_no_pointer_state_raises_anything_over_the_status_line`) and, under node with a made-up clock (`webui_checks.js`'s
  `statusClear`), the clear, its restart, its waits, its silence for a screen reader, the end on leaving Settings and
  `--pin-h`. The real-web-view tests gain `test_settings_status_line_stays_in_view_in_the_real_web_view` (every look in
  every language, at the machine's display scaling: the same readings, Tab done by `focus()`, which
  scrolls as Tab does, then the held clock moved on until the line clears; `status_pin_problems`, which
  `test_the_status_pin_judge_finds_a_line_out_of_view` holds without a window). #123's review adds the stand-in's `pin-foot`
  step (run by `--steps pin`, or alone): in every look and language at 1200 x 780 and 720 x 480, a switch at `#main`'s
  visible foot changed with Tab then Space and with a click is clear of the bar its line raises and drawn at its box's
  centre, and the line clears 6 s on though the pointer rests on the bar; the node tests of a resting pointer, a late look
  (a hidden or sleeping window) and the control kept clear (`statusClear`); and the real-web-view test's switch changed
  at the foot (`statusPinFoot()`).
  #117 and #118 made a record of the Overview as English laid it out before either changed a line (the code at c07f51d, a
  `git archive` copy): the stand-in's layout step with `--record-layout` wrote `tests/fixtures/overview_layout_english.json`
  (every look, the widths step's eight states, 1200 x 780 and 720 x 480; `layout()`: #main's heights, the grid's box and
  rows, each card's box and the words of each element in it, keyed by its path in the card with its place among its
  siblings), held to its sha256 and never made again. The layout step holds the Overview to it within 1 px but what
  `LAYOUT_CHANGED` names, each of which must move in every view it names: #118's, Edgerun's surfaces note under its title in
  the default window, and Night City's rows (#117's critic, finding 2: a taller card grows its own row, not every row). Night
  City's rows share the grid's height in their proportions, each its share less the gaps, never less than its cards'
  content (`minmax(min-content, calc(...))`, where fr rows grew every row by the row that needed most): where the window is
  too short for the grid (the banner states and Edgerun's critical heading at 1200 x 780; in the normal state too at
  1060 x 640, 1200 x 700 or 1017 x 700) each row takes what its cards need and no row stretches the others, so the cost row
  and the last row (at 1100 x 640 the limit row too) are shorter than before #117: in English at 1060 x 640 the cost row by
  16 to 17 px and the last row by 3 to 4 px, and the page scrolls 13 to 66 px less in such windows. The widths step also shows Night City's Overview (and since #117 Nostromo's, whose facts may move
  under the figure) with its scoped limit card warned and critical (`SCOPED_STATES`, answered by the probe; no dev scenario
  warns it): judged as every view, and no card outside the scoped card's row grows. The shift step reads the Overview too, its reports held 5 s, in every language the run is given (#104's a0): at its sizes (1200 x 780, 1060 x 640, 720 x 480) in Nostromo, Night City and Edgerun no
  card's note moves to or from a line of its own when its report lands, and no card's height or top moves by more than
  1 px but as `OVERVIEW_SHIFT_KNOWN` names it, by look, language and size (finding 3 and #117's review; Nostromo's narrow band and every look outside
  English give the cost card's note its own line). Left, in English between those sizes: the efficiency or model mix note
  ("this month", "share of cost, month") takes its own line and moves back up when "this cycle" lands, in Night City at
  1019-1025 px (efficiency) and 1064-1073 px (models), in Edgerun at 1061-1073 and 1112-1121 px; only the last row's height
  changes, by up to 16 px, and nothing below it moves. The motion step reads each Overview card's height on every frame
  of the entrance with its reports in, English and French, each size: within 0.5 px of where it settles (finding 9).
  #115's language prompt: `tests/page_words.js --language-trial` runs the real page with each look's opening on the small
  DOM against a trial it answers as `language_trial.py` does (the keys that end the opening, the countdown, the keyboard,
  the reload rule; `test_webui.py`). The English scan's `language-trial` pass shows a trial from English on the Overview
  and Settings and reads the prompt apart; `english_left.trial_previous_problems` holds its previous half and each
  button's second line to en.json's words, which the scan skips (`lang="en"`). The stand-in's `trial` step (dev servers
  with `make_server(language_trial=...)`) measures the prompt in every look, in every language, each with another behind
  it (`TRIAL_CASES`, the window tests' `TRIAL_PREVIOUS`: every language is asked in and gone back to, in its catalog's
  words, #108), with motion and without, at the three windows (`trialChecks()`, and
  `trialChecks(TRIAL_STRESS)` with each button's first line written long), presses Enter during the opening (nothing is
  sent) and Esc or Enter after. In WebView2 (`_TRIAL_PROBE`): `test_the_language_prompt_overflows_nothing_in_the_real_web_view`
  (the same measures), `test_the_language_prompt_waits_for_the_opening_in_the_real_web_view` (no read finds the prompt
  while an opening is up), `test_a_language_change_reopens_the_dashboard_in_the_real_web_view` (real dashboard processes
  and the app's glue: the reopen on Settings in the new language, then Keep, the countdown's end, or the window closed)
  and `test_a_reopened_window_whose_page_never_loads_opens_the_dashboard_again_in_the_real_web_view` (the guard's browser
  fallback goes back and opens the dashboard again).
  The frame check (`tests/frame_layout.py`, held by `tests/test_frame_layout.py`; no window, so not gated, #94) draws
  every state `tests/skin_words.py` records for the skins in `frame_layout.THEMES` (Nostromo, Night City since #95
  Gates since #96 and Starbase since #62) in English, the pseudo-locale and the French, Spanish and Turkish dev locales: the floating
  widget and the hover card at every display scale up to 200 % (1.75 too) and the strip at every scale a taskbar draws
  it at. Nostromo draws its first variant (every variant's runs are the first's, checked at 1.0 in the pseudo-locale).
  Night City's looks place their runs differently, so its jobs are per look (`NIGHT_CITY_JOBS`): each layout that
  draws its runs apart (Blackwall, Relic, Edgerun, and Edgerun with `transparent_bg`, which drops its plate there) in
  the pseudo-locale, English, French, Spanish and Turkish, and fr-CA's and es-CO's formats on a 12-hour clock
  (`TAGS`). The variant check, in the pseudo-locale alone, holds every variant to the first of its layout
  (`layout_of`), with and without `transparent_bg`: Mox to Relic, and Blackwall and Relic drawn with `transparent_bg`
  to their own runs, which covers those three in the other languages. Beside the recorded states it draws a missing
  sign-in that keeps its reading while the guard holds (`night_city_states`). Gates (#96) draws its first variant in
  the pseudo-locale, English, French, Spanish, Turkish and the two tags (`GATES_JOBS`): its text is recorded with the
  most ink any of its colours gets (`GAMMA_LIGHT_MIN`, white text), which holds every variant's, and the variant check
  holds every variant, with and without `transparent_bg`, to the first's runs. Beside the recorded states it draws two
  strip tags from a test catalog at every strip layout (`GATES_WORDED`: `WWI`, shrunk, and `7Ç`, raised), since the
  pseudo-locale's are left out. Its shapes are recorded, not painted, and its text is drawn at output size, where its
  ink lands; its frames also fail a run that touches a bar (`Frame.bar_touch`, 1 px of air), but for `KNOWN_TOUCHES`
  (the pseudo-locale's share tag, whose `İ` meets the bar of the row above). The check hooks Night City's own drawing:
  its ink queue's text layers, a value's numerals and sign as one run, its chips' polygon outlines and fills, its
  hazard tiles, bars, pip and body. Each job is a process of its own, all side by side. It fails a run whose ink
  (coverage 64 of 255 and up) shares a pixel with another run or comes within 2 px of one on its line, meets an
  outline (or touches its stroke with no buffer px of air), a rule, a bar or the hazard band, crosses a fill's edge,
  or leaves the frame's body, its chamfered corners included. `KNOWN` lists what English draws so by design (the
  strip's 5H value at 100 % on its own bar's cells, on the budgets' record too). A cut a fit makes in the
  pseudo-locale (`[THR…`) is the pseudo-locale's to the English scan: a
  bracketed string a run ends inside with the ellipsis was cut. Starbase's four looks draw on one board
  (`common.Board`) in flat colour, so one rule stands for its outlines, rules, bars, fills and body: a run's ink lies on one
  colour of the finished picture without its words (`Frame.backing`), else "run on two colours"; Empire's lattice is part of
  that ground and left out of it (`tests/test_skin_starbase.py` holds the words to its colour). The digits, the tenth and the
  sign of one reading are drawn one after the other, 1 px apart as approved, and are not two runs too close. Each look has a
  job in every language and tag and one without its plate in the pseudo-locale, and the jobs run as many side by side as the
  machine has cores to spare.
- **Fonts (#92).** The widgets draw U+202F, the narrow no-break space of French grouping and of some 12-hour clocks, as
  U+00A0 (`engine.drawn`), in all of the run builders. No bundled face has U+202F, and U+00A0 is as wide as a space in
  every face the widgets use, so a figure measures the same on every machine. A theme role may list fallback families,
  `fonts.<role>.fallback`, found as `family_font_path` finds any family (bundled first, then Windows); the page never
  sees the list. A character the run's face lacks comes from the first fallback face whose character map has it
  (`engine.face_index`). `render/glyphs.py` reads the maps, each read held to the cmap table and each map to its
  format's order (segments and groups ascending, none overlapping), as FreeType's validator holds them; a map it cannot
  read gives `None` and one warning, and the run is drawn in its own face. A donor glyph is drawn at the run's size
  with its own advance, and the run keeps its own face's metrics. The engine, Night City's `_advance_gap` and Gates'
  `_text_px` and `_run` pick the face alike, so a run measures what it draws. Night City's mono lists Consolas, then
  the bundled IBM Plex Mono, for the ğ Ğ ş Ş İ that Share Tech Mono lacks; Nostromo and Gates list none. An
  `engine.Donor` with `chars` (a CSS `unicode-range`) is tried before the run's own face, for S3 (#61). The dashboard
  falls to Consolas through its own stacks (`--font-mono`, `--f-data`), so with Consolas both draw the same letters.
  Without it the page takes them from the browser's `monospace` and the widgets from Plex: accepted.
- **A face per variant (#61).** A theme's `fonts` block gives it one family a role. A variant whose tokens
  (`extras.variant_tokens`) hold `face_display` or `face_body` is set in that family instead: `css_variables` writes it
  into `--font-display` and `--font-body`, and `themes.variant_face` finds its file for the skins. `extras.faces`, by
  family, holds what the file alone does not say, and the loader checks it: `width` (a variable file's width axis),
  `letters_from` (another family and the letters it lends) and `digit_cells`. `skins.variant_faces` turns a skin's
  `_FACE_ROLES` into an `engine.Face` a font key, and `Canvas.faces` takes those beside plain files: `Canvas.font` then
  gives a font that carries its axes, its donors (the lent letters, then the role's fallbacks) and its digit cells, so
  every `advance` and `text` call is as before. In digit cells a digit advances by the face's widest digit and is drawn
  in the middle, so a number does not move as it changes. Starbase's file uses all of it: Federation is Antonio, whose digits
  change width from weight 500 up; Empire is Kufam with V and v from Oxanium, since Kufam's V reads as U at text sizes;
  Republic is Titillium Web, its italic files only (the loader reads `SemiBoldItalic` as 600, and an upright file in
  the folder would win); Dominion is Martian Mono at width 75. A family or a lender found nowhere is logged once.
  The widgets use it since Starbase's own skin (#62), at the weights its looks set text in (`common.WEIGHTS`), and the
  page since its sheet (#66), whose `@font-face` rules load each variant's files, Oxanium for `U+56, U+76` (as
  "Kufam V"), and "Antonio Digits" for `U+30-39` in Federation (`webui/fonts/antoniodigits`: Antonio's ten digits at 600 and 700, each centred in the width of
  the widest, cut by `tests/antonio_digits.py` on a dev PC with fontTools; its `--check` needs Pillow alone).
- **The coverage gate.** `tests/test_font_coverage.py` is the gate for every face: each character of the catalogs, the
  pseudo-locale, the CLDR formats and a floor of French, Spanish and Turkish letters must be mapped, with an outline, in
  the face that draws it. It reads every shipped theme through the skin `get_skin` gives it, and every variant's own
  face (#61), so a new theme, skin or face joins through its theme JSON and its skin's `_FACE_ROLES` with no edit to the
  test.
  Every bundled file is also held to each offered language's letters, a letter it lacks to a bundled fallback a theme
  declares (Share Tech Mono's five Turkish letters, in IBM Plex Mono); and a face a sheet loads for a `unicode-range` to
  the characters of that range.
  Every bundled file that holds text (the digit cuts hold digits alone) is held to every character the app prints as
  well, with the same fallbacks, so a file no skin draws with yet is checked too (Overseer's Plex Bold, #76). A theme
  may name the weights it sets a role in (`fonts.<role>.weights`, Overseer's): at each of them the role's digits are
  one width. A variable file is set on its weight axis with `engine.load_font(path, size, (("wght", weight),))`, which
  draws what Gates' own `_font` draws at that weight. The font keeps those axes, so the engine's runs (`Canvas.text`
  and the widths it measures) draw it at that weight too.
- **Stays English:** the agent modes and `state.json`, the logs (Setup's and the uninstaller's `Log` lines too), the
  export's columns, and the dashboard window title "Claude Usage Monitor" (the installer and the app find the window
  by it).

## Themes

`themes/<id>.json` follows the token schema in `design/mockups/` (id, name, tagline, fonts,
shape, effects, bar, widget sizes, variants[].colors with roles bg, surface, surface_alt,
border, border_dim, text, text_bright, text_dim, accent, accent_alt, ok, warn, alert, track,
glow, stale; plus extras). The same tokens feed the Pillow skins and the dashboard (CSS custom
properties `--bg`, `--text`, …). v1 theme names migrate to Nostromo variants.
Settings: `theme_id`, `theme_variant`, `theme_mode` (Gates: light / dark / system),
`reduce_motion`.

**Starbase (#60)** has four variants, each a look of its own: `federation` (the default), `empire`, `republic` and
`dominion`, all dark. Its `shape` and `bar` are empty, because a size there would reach all four; what a variant has of
its own is in `extras.variant_tokens` (its faces, its ink, the plates of its chips and buttons, and its own structure
colours), explained in the file's `extras.token_meaning`. `tests/test_themes.py` holds every
variant of the themes in `RULED_THEMES` to the colour rules, measured with `themes/colour.py`: text and stale 4.5:1 on
the three surfaces, ok, warn and alert 25 ΔE apart, stale 25 from every live colour, the second accent 20 from warn and
alert, and the text on each plate 4.5:1. `APPROVED_STARBASE` there holds every colour to the value the owner approved.

**Starbase's skin (#62 to #65)** is a package, `render/skins/starbase/`: `__init__.py` has `StarbaseSkin`, which asks the
variant's look and does what is the same for all (the ask, the strip in the middle of the taskbar, the pointer response);
`common.py` has what the four looks share (the `View` of the model in the variant's words, the `Palette` of its tokens by
name, the `Board` they draw on, which puts every level and upright edge on whole device px, and the `Look` protocol); and
`federation.py`, `empire.py`, `republic.py` and `dominion.py` are one look each, drawn by the recipe in
`design/mockups/starbase/DESIGN_NOTES.md`. A look draws the widget, the hover card, the strip and the tray icon, and says
how large the widget and the card are, by variant (`floating_size` takes the variant). The frames fill their box
(`content_insets` is none); `transparent_bg` leaves out the plate and keeps black behind every word, and `text_fx` and
`reduce_motion` change no frame: nothing blinks. `tests/test_skin_starbase.py` and `tests/test_skin_starbase_fit.py` hold
it; the shared suites ask each of the four looks by name.

**Starbase's dashboard hooks (#66).** The approved Overviews show words and marks the shared markup did not carry, so
`app.js` writes them while the look is Starbase (`starbaseLook()`, like `gatesLook()`: `data-theme`, and the variant from
`data-variant`), in the widget's words (`STARBASE_WORDS`: `widget.starbase.<variant>.*` where the variant has its own, else
`widget.starbase.*`, as the skin's `Words` picks them): the header's link word in `#uplink-text` (the page's lost link says
the offline word; the health box and the status line keep their own words); a warned or critical limit card's severity
word, `span.nm-sev` right after its title (Night City's screen-reader `.nm-sr.nm-sev` is not written there; the word is the
card's own text, so the card's name does not repeat it), which on a card the usage guard holds on is the cap it reached, CAP
95%, or HOLD, the card then critical whatever its severity (#128, "On the dashboard" above); the percent sign of a limit
card's figure and of the cache card's two as `.nm-big > small`, in the locale's order and spacing; and the usage guard from
the state's guard block (no request of its own), `#screen[data-guard="armed|holding"]` and `span#guard-mark` after the data
age, GUARD or HOLD and the time left
(`countdownWords`, the widgets' `format_countdown`), there only while the guard is on and there is a reading. In every look
`#uplink` carries `data-status` (the seven states; lost is offline), which no shipped sheet reads. The daily chart takes its
height and right gutter from `--chart-daily-h` and `--chart-daily-gutter` on `.nm-daily` (`chartSizes`, px; 132 and 68
otherwise; a gutter of 0 leaves the average's label out). The words sheet carries `widget.starbase.title.short`
(`--nm-word-widget-starbase-title-short`). The stale rule reaches every limit card by its card key, `[data-card^="limit-"]`,
the waiting ones with no sign-in too. `tests/test_webui.py` ("Starbase's hooks") holds them, and the shipped looks' output
without them.

**Overseer (#75)** has five variants, one grey instrument case with screens in five colours: `boy` (the default), `pip`,
`rocket`, `hotrod` and `tesla`, all dark. Boy leads (#132): wherever the two names stand together, Boy comes first (side by
side the other way they read as another product's registered name, #84). `tests/test_themes.py` reads every text file git
tracks (on an export with no `.git`, every file the `.gitignore` keeps), as written and as a page shows it (each HTML tag a
space, each character reference its character), and fails on the two the other way round in a list, of the names or of ids
such as a figure's, or joined by a short word. The case's greys are one set for all five (`extras.chrome`); each variant adds the
ink on a lit plate and its screen's three tones (`extras.variant_tokens`: `plate_ink`, `screen_plateau`, `screen_edge`,
`screen_hi`, explained in `extras.token_meaning`). Its faces are Azeret Mono for numbers and IBM Plex Sans Condensed for
words (#76), both bundled; Plex's files ship as they came (Reserved Font Name "Plex"), and Azeret Mono is one variable file
whose default weight is 100, so a skin sets its weight axis (`fonts.<role>.weights`: 500 and 600). `tests/test_themes.py`
holds every variant to the rules the mockups were checked with (`design/mockups/overseer/check_palette.py`, 239 in all):
words 4.5:1 on the screen's brightest point and on every surface, graphics 3:1 (on the screen, the card, the track, the
lamp's hole and the metal), ok, warn and alert 25 ΔE apart with one critical yellow in every variant, stale 25 ΔE from
every live colour, the second accent 20 ΔE from warn and alert, the ink 4.5:1 on every plate, and the case's printing 4.5:1
and its edge 3:1 on both taskbars. One rule is accepted, not held: Boy's text is 8.7 ΔE from Nostromo's amber
(`extras.accepted`). `APPROVED_OVERSEER` there holds every colour to the value Chris approved.

**Overseer's skin (#77)** is a package, `render/skins/overseer/`, drawn by `design/mockups/overseer/DESIGN_NOTES.md` (Chris
approved it on 2026-12-18): one look in five colours. `case.py` is the approved weathered case, ported from
`design/mockups/overseer/frame/desktop/frame.py` as it is and put together from the frame's own parts, which ship in `parts/`
beside it with their licence and sources (`ClaudeUsageMonitor.spec` bundles the folder); a case is cached by size and scale alone,
the same in every variant. `screen.py` is the screens' seeded texture (recipe T3; text_fx off leaves the fade alone), drawn once per
size, scale and colour. `words.py` words a frame from its own catalog keys (`widget.overseer.*`, through Starbase's `common.read`
with `skin="overseer"`), and `look.py` draws the widget (300 x 126 + 45 per row, a message 20 more) and the hover card
(300 x 100 + 59 per row, the guard's lines 4 + 14 each) in the recipe's order: the screens, the metal, the lamp, what each screen
shows on a board of its own (laid at 0.75 over a grey screen while the link is not live), and the printed label with the frame's
wear. Every lamp lights in its reading's plate colour and dims to half while the guard holds. The case has no clear margin
(`content_insets` is none). transparent_bg leaves the metal out and keeps each screen in a 3 px bezel lip, the lamp in a dark
housing and the label on a dark backing; reduce_motion changes no frame: nothing moves. The pointer brightens the screens, not the
metal (`look.HOVER_RISE`): each plateau rises 10 % and its words one step, in two frames 60 ms apart, held; never under reduce_motion.
`strip.py` draws the strip (#78) in the case's strip plate, one width per taskbar height and language whatever it shows (308 px at
48, 40 and 36, 268 at 32 and 30 in English; a language whose widest slot word does not fit the 48 px slot widens it once, by an even
number of px, so the thumb stays in the slot's middle), and the pointer brightens its screen as the widget's. `tray.py` draws the
tray's bolt by hand at 16, 20, 24 and 32 px. The lamp is steady: nothing reads `blink_on`. `tests/test_skin_overseer.py` and
`tests/test_skin_overseer_strip.py` hold it, and the shared suites ask it as they find it in `SKIN_CLASSES` (its boxes are in
`tests/overseer_boxes.py`).

**Overseer's dashboard hooks (#80).** Overseer prints its header on the metal of its case
(`design/mockups/overseer/frame/dashboard/frame.css`, "Markup the header needs"), so `app.js` writes, while the look is
Overseer (`overseerLook()`):
the brand's big word `b.nm-brand-k` (`page.overseer.brand`, USAGE) first in `.nm-brand`; `div.nm-gap[aria-hidden]` after
the brand, three needle gauges for the session, the week and the first scoped limit (`b.nm-gauge` over its caption `i`, the
widget's window words), three empty ones before the first reading so the row does not move. A gauge marks no severity (#131:
its `data-sev` went with the faint trefoil the sheet drew by it); the plates and the lamp say it. A gauge's
needle (`line.ov-g-needle`) is drawn upright, and the sheet turns it about the hub by the gauge's `--ov-a`, the reading's
angle to a tenth of a degree (#127). The row is written again only when its shape changes (its markup less `--ov-a` and the
rise's mark: a needle that comes or goes, a caption, its fainter letter, a gauge more or less), which stands
every needle at its reading; a new reading is written in place on the same gauges, so the needle turns from where
it stood (`overseer.motion.css`, 240 ms). `.fx-rise` marks each gauge with a needle for 440 ms when the entrance that opens
the dashboard starts (see "Motion", Overseer); and the
printed `span.nm-lbl[data-lbl=link|age]` before `#uplink` and `#data-age` (LINK, and DATA AGE, `page.overseer.age`), the
age's screen then holding the age alone (`ageLine`). The LINK screen and the health box's LINK cell say the widget's
status word (`OVERSEER_WORDS`, `widget.overseer.*`; the page's lost link is the offline word in both). `#screen` carries
`data-plate` (none, warning, critical), the worst severity of every limit while the readings are live or paused (a limit
the usage guard holds on is critical there, #128), which
lights the lamp in that plate's colour and lets the thumb stand beside LIVE only when every limit is normal; the lamp's
shape follows `#uplink[data-status]` alone (a paused link is `is-down` too). `#uplink` carries `data-held` while the usage
guard holds on a limit as the limit cards read it (`heldOf`, #128: never on old readings), and the sheet lays a live or
paused lamp at half its opacity then, as every lamp is on a hold (#130; DESIGN_NOTES 3.8). A printed word that is one of
the five `frame/dashboard/demo.css` measured (USAGE, FABLE 7D, DATA AGE, DATA HEALTH, SOURCES) carries `data-ov-fade`, its one
fainter letter, whatever the page's language, and no other word does: the sheet may hold no `:lang()` rule before its
Outside English block. Limit cards take Starbase's severity plate (`span.nm-sev`, the widget's word; on a card the usage
guard holds on, the cap it reached, `widget.overseer.cap.tag`, or HOLD: #128) and the percent sign
as `.nm-big > small`; the colour keys carry the colours' names in full, as Nostromo's do. The look's leaving takes the
header's parts, the plate and `data-held` away; the other sheets hide the classes. `tests/test_webui.py` holds the hooks by
driving `renderChrome` (`webui_checks.js`, `overseerHooks`: its gauges' row makes its gauges from the markup it is given and
counts its writes, so the turns in place and the rewrites are held, #127, and `playEnterIfDue` for the rise) and what the
sheet draws in each state through a small cascade (`tests/css_cascade.py`): the lamp in every link state and at half on a
hold (#130), the stale cards' chart colours, the health screens, the error line's contrast, Limits' capitals, the
tall-window cap and each screen's texture (#133); `tests/test_motion.py` asks the same cascade for the needle's turn and rise.

**Overseer's screens (#133).** Every screen wears `overseer.css`'s seeded texture (DESIGN_NOTES 6: recipe T3, a fade to
black over 0.11 of the screen's height). The small screens (the gauges, LINK, DATA AGE, the DATA HEALTH cells) and the
opening's small screen share one rule, whose `:is()` list weighs as much as the id in it (`#data-age`), so it beats any rule with no id,
wherever that rule stands. The big screen (`.nm-app`) is kept out of that list and drawn by its own rule: its fade follows the window
(`clamp(40px, (100vh - 170px) * .11, 96px)`) and it has 14 px corners. Until #133 it was in the list, and drew a small
screen's 2.9 px fade, nearly all of it under its collar's metal. The opening's big screen, which stands on the main screen's
box, is drawn by that same rule (#81, option B), so its glass is the dashboard's and none of it changes at the hand-over. The list keeps its weight so that a pending health cell keeps
its texture (the placeholders' rule outweighs a lighter list), and the health cells set their own 2 px scan pitch, since they
sit in the big screen and would take its 8. `tests/test_webui.py` holds what the cascade gives each screen;
`tests/test_skin_overseer.py` what the widget, the hover card and the strip show of theirs, against the design's `texture.py`;
and `tests/browser/screen_fade_probe.js` (Playwright for node, `NODE_PATH` as for the other probes, not part of pytest:
`--variants`, `--sizes`, `--shots`, `--out`, `CHROMIUM_PATH`) what Chromium draws. It starts the dev server on a throwaway
settings folder, reads the opening's big screen 0.7 s in and then the dashboard's, with what they show hidden, in Boy and Pip at
1184 x 741 and 1440 x 900, and exits 1 with `VERDICT: FAIL` unless each screen's outer 10 % ring is between 0.38 and 0.47 of
its centre and 12 px in from its edge is under 0.25 of it. Run it after touching a screen's texture.

**The colour switch's words (#82).** Each theme's switch is one entry of `COLOUR_SWITCHES` in `app.js`, which the
sidebar's switch (`renderVariants`) and Settings' colour buttons (`syncThemePicker`) both read: the switch's word
(PHOSPHOR for Nostromo, ACCENT for the rest), whether its buttons say the colours' names in full or a short code, and
whether a button carries its colour's words as a tooltip. A new theme's word, and whether its buttons say names or codes,
is then one line, not another branch on a theme's id, and a test fails until a new theme has its line; the codes
themselves stay derived (Gates' letters from its catalog, every other theme's the first three of each colour's id), so a
theme that wanted codes of its own would need a field and code that read it. A theme the table does not know says ACCENT
with codes and tooltips, as Night City, Gates and Starbase do (before #82 every theme did but Nostromo, and Overseer, whose
keys said the names in full since #80). Overseer's keys say the full names, which fit at every
width and in every language (measured in the page, in its footer and in Nostromo's sheet when its own cannot load), so
Overseer needs no short codes (the style guide's Appendix B, item 39); its buttons carry no tooltip, which would only
repeat the colour's id (`hotrod` on HOT ROD). The chosen key is `.on` and `aria-pressed="true"`, the rest `"false"`:
Overseer's sheet keeps that key pushed in with no colour of its own and turns the knob to it (`:has()` on `.nm-phos`),
its tick in `ok`, which the cascade tests hold in all five colours, each on its own page (`data-variant`), live and stale,
with the masks that draw the ticks, and the keys' size, face and tracking at every breakpoint against the names' widths.
A choice draws its buttons again (the switch, and Settings' colours, theme cards and modes), and `replaceHtml` keys them
by what they choose (`data-accent`, `data-theme-id`, `data-mode`), so the button pressed from the keyboard keeps the focus
and is heard as pressed, and the next Tab goes on from it; before, the focus fell to the page. Before any state,
`renderFirstChrome` writes the look's word too (by `<html>`'s `data-theme`), not the shell's PHOSPHOR. The sidebar's
buttons stand in a group that word names (`#variants`: `role="group"`, `aria-labelledby="phos-label"`), so a screen reader
says which switch the keys are; Settings' colours already stand in its Theme section, which is named.

**A theme may land before its skin and its sheet.** Without a skin of its own its widgets are drawn by Nostromo's, in its
colours (`skins.get_skin`) and in the faces of its `fonts` block, which that skin reads at each file's default weight. A
skin whose variants are looks of their own may land a look at a time: until a variant's module is there, Starbase's skin
hands that variant to Nostromo's in the variant's colours (`starbase.look_of`), and `tests/starbase_looks.py` leaves it out
of the lists the shared tests take. Without a stylesheet
the state and the picker say so (`assets.css` false), the served shell keeps Nostromo's link, and the page shows Nostromo's
sheet, in that sheet's own faces and the theme's colours, and asks for no missing file (`loadThemeCss` in `app.js`); no
entrance plays. The same sheet stands in when a theme's own fails to load, chosen while the page is open (`loadThemeCss`'s
`onerror`) or as the page opens (the server's link carries no `onerror`, as the page allows no inline script, so `init`
first gives a sheet whose load failed its place, `rescueThemeCss`, #82: in Chromium a failed load leaves a sheet with no
rules or with rules that cannot be read, not always none), so a theme's
tokens must not take the names of that sheet's aliases (`--plate`, `--main`, `--ink`; a test holds Starbase's and
Overseer's). The records of the
last release's frames and of the pages' English do not know the new theme: its frames are named in `CHANGED`
(`tests/test_frame_golden.py`) until they are recorded, and `tests/added_themes.py` takes its card in the picker and its
fonts in About out of a view before the view is held to its record, for pytest and for `tests/browser/page_probe.js` alike.
The tests take their themes from the skins registered (`SKIN_CLASSES`) and from the files there are
(`added_themes.with_file`), so a skin, a sheet or a script is held from the day it lands; the lists that stay by hand
(`frame_layout.THEMES`, `skin_words.SKINS`, `budgets.WORDED`) fail a test until the new skin is on them. The browser probes'
`--looks` and `--themes` name their looks by hand.

## Local API

`ThreadingHTTPServer` on `127.0.0.1:0`, started at app start (idle cost is negligible).

- Every request: `Host` must be `127.0.0.1:<port>` or `localhost:<port>` (DNS-rebinding guard),
  else `403`.
- `/api/*` requires header `X-Monitor-Token` (random per run, embedded in `index.html` as
  `<meta name="monitor-token">`), else `401`. The guards run first, so a refused request never
  reaches the database. No CORS headers are ever sent.
- **The page needs the key.** `GET /` writes the token into the page, so serving it to anyone who can reach the port
  would hand the token to every other account or session on the PC (fast user switching, terminal servers, a shared
  family PC): they find the port with `netstat`, read the token and have the whole API. The Host and header checks only
  stop web pages. So `GET /` answers `401` (plain text) unless the query holds exactly one `k` equal to the token,
  compared in constant time, and `ApiServer.url` is `http://127.0.0.1:<port>/?k=<token>`. The dashboard process
  opens that address (it has the token in `USAGE_MONITOR_DASHBOARD_TOKEN`, which only the same user can read), and so does the
  browser fallback; the dev server prints it. The key stays in the address, so a reload works; `Referrer-Policy:
  no-referrer` keeps it from leaving, and the request log drops the query. The `401` page is in the monitor's language
  (`server.key_page`, #102). `/static/` holds only the app's own files
  and needs no key.
- **The shell.** `GET /` serves `index.html` with the per-run token and the active theme already in
  it: `data-theme` and `data-variant` on `<html>`, the colour tokens as inline custom properties
  (the `css_vars` of `/api/state`) with `color-scheme`, the `color-scheme` meta and the theme's own
  stylesheet link. The page sets the same values when its first state arrives, so the first frame is
  never another theme's. A theme that cannot be resolved, or a shell without the markers, is served
  as it is. The dashboard's saved choices (`dashboard_prefs`, below) go in the same way, as JSON in
  `<meta name="monitor-prefs">`, with only the names and values the page knows. The page reads them before it
  first renders and saves a change with `POST /api/settings`: its own storage does not last, since pywebview's
  private mode (its default) keeps nothing once the window closes and the browser fallback's port is new on every
  run (#54).
- Errors are JSON, `{"error": "<reason>"}`: `400` a bad query or body, `404` an unknown route or
  report, `405` the wrong method (with `Allow`), `413` a body over 64 KB, `501` a route that is not
  configured, `503` the statistics database cannot be used right now (the next request tries
  again), `500` a bug (logged, no details sent). Since #102 the body also carries `code`, and `values` for a formatted
  one: `ERROR_CODES` names each fixed text by its status and text, and a formatted raise passes its own (`unknown_setting`
  `{key}`, `invalid_setting` `{key}`, `setting_refused` `{key, value}`, the query's, `setup_failed` and
  `setup_unavailable` `{action}`, `update_failed` and `update_unavailable` `{operation}`; `unknown_theme` and
  `variant_not_theirs` carry `{setting}`,
  `ERROR_VALUES`). The page words the codes it
  knows; `error` stays English for the log, curl and a page without them.
- **A hang-up is not an error.** A client that closes the connection mid-request or mid-reply (a closed
  dashboard window, an aborted fetch: `ConnectionError`, `TimeoutError`) is logged at debug and nothing more
  is sent. A bug still answers `500` and is logged with its traceback. The server's `handle_error` treats a
  failure outside a request the same way, so the console never prints a traceback for a closed tab.
- Statistics use a `Store` of their own (WAL), never the data service's, so they cannot block
  ingest. The server opens it on the first statistics request through its `analytics_store`
  callable, runs one report at a time, closes it and reopens it once when SQLite errors, and closes
  it when the server stops. The app's callable (`app.analytics_store`) opens `paths.db_path()` but
  never creates or upgrades it: a file that is not there yet, or not at this build's schema yet, is
  the data service's to make in its first cycle, and until then the routes answer `503`. The schema
  check opens the file read-only through a SQLite URI (`server._read_only_uri`): a drive path is
  `file:///C:/...?mode=ro` and a UNC path, for an app data folder redirected to a share, is
  `file:////server/share/...?mode=ro` (SQLite refuses a `file://server/` authority).

| Method | Path | Purpose |
|---|---|---|
| GET | `/?k=<token>` | `index.html` with the token, the active theme and the saved dashboard choices injected (below); `401` without the key |
| GET | `/static/<path>` | webui assets (fonts cached; HTML/JS/CSS `no-store` in dev) |
| GET | `/static/i18n/<lang>.js` | a catalog as the page loads it, built from `i18n/<lang>.json` (#87; "Languages") |
| GET | `/api/state` | MonitorState + settings subset + theme + `update` block + version + `locale` + `language_trial` (ETag) |
| GET | `/api/themes` | themes with variants and tokens; the Gates `system-*` variants show the live Windows accent, as applied |
| GET | `/api/analytics/<name>` | statistics report: `cost`, `efficiency`, `pacing`, `history`, `sessions` (below) |
| GET | `/api/export?format=csv\|json` | daily rollups download (below) |
| GET | `/api/supporters` | supporters list (cached for an hour; failures come back as an empty list plus the reason, `error`, and since #102 its `code` and `values`, which About words; the failure is kept 5 minutes, as its code, and the About page asks again at its next visit) |
| POST | `/api/settings` | validated partial settings update (below) |
| POST | `/api/refresh` | `DataService.refresh_now()` |
| POST | `/api/language/trial` | `{"id": n, "action": "shown" \| "hidden" \| "keep" \| "revert"}`: the page's answer to a language trial (#115, below); always `200` `{ok, trial}` for JSON |
| POST | `/api/dashboard/closed` | `{"pid": n}`: the dashboard process says its window is gone (`dashboard_closed_cb`, wired to `DashboardLauncher.window_closed` through the app's `dashboard_closed`, which also tells a reopen's own close and a language trial, #115); `"fallback": true` when the guard sent the page to the browser; `400` without a pid, `501` where nothing manages the dashboard |
| POST | `/api/update/check` · `/api/update/apply` · `/api/update/skip` | updater (see "Updates") |
| GET | `/api/update/status` | the record of a running update: phase, bytes, failure code (#58; see "Updates"); `501` without a source |
| GET | `/api/guard` | the usage guard for the Settings card: `{guard, told, waiting, watching, setup}` (below) |
| POST | `/api/guard/resume` | "Resume now": every running `--wait` ends at once, whatever the limits say |
| POST | `/api/guard/setup` | `{"action": "install" \| "remove"}`: the one-click setup (below) |

The MonitorState's `detail` (#90) is the status as a code and its values (`{"code": "offline", "values": {...}}`, or null);
`status_detail` is its English text. The page shows `status_detail` on an English page and words `detail` elsewhere
(#102: the banner and the sign-in help, only when it is the detail of the state's status).

### The usage guard: `/api/guard` (#27)

`ApiServer(..., guard_dir=None, setup_cb=None)`. `guard_dir` is the folder of the guard's session files
(`agent/sessions.py`: `hook-seen.json`, `waiting/`, `resume-now`), the app data folder by default.
`setup_cb` maps `status`, `install` and `remove` to callables, by default `agent/setup.py`'s.

- **`GET /api/guard`** answers `guard` (the state's guard block, `{}` before the first cycle), `told` (the
  sessions told of the current holding episode, with when and who: `main`, whether its main conversation heard it,
  and `agents`, how many of its agents did; #41), `waiting` (the live `--wait` processes, oldest
  first), `watching` (the live `--watch` processes, oldest first: the conversations that wait for their background
  work, and that work; #41) and `setup` (`setup.status()`). The status runs `claude --version` and `claude mcp get`, so it is kept
  for `SETUP_STATUS_TTL_S` (10 minutes) and computed by one look at a time (`_TimedValue`). A setup click
  and `POST /api/dashboard/closed` clear it, so each dashboard window and each click look afresh. The answer
  waits for a look at most `SETUP_STATUS_WAIT_S` (0.5 s): past that the look goes on in the background, and
  `setup` is the last status, or `null` until the first is in, which the card shows as pending (#32). The card
  asks every `GUARD_POLL_MS` (3 s) while it is on screen, so the setup part fills in at a later ask.
- **`POST /api/guard/setup`** answers `setup.install()` or `setup.remove()` as it is: `ok: false` with
  `errors` is a refusal in plain words (Claude Code too old, a settings file that is not JSON), shown beside
  the buttons, not an HTTP error. An unknown action is `400`. Each line of the status and of a result (`reason`,
  `errors`, `warnings`, `changed`, `unchanged`) is `{text, code, values}` when en.json's `setup.<code>` filled with the
  values is its text, else its English as a string (#102, `setup.note_json`); the page words the code off English.
- **A dev instance never edits Claude Code's settings.** Unless it is handed a `setup_cb` (the dev server
  hands it its sandbox), it answers that setup is off and refuses both clicks, as it never touches the Run
  entry either. `setup.py` itself also refuses outside the frozen build: from source there is no exe to point
  the hooks at.

### Statistics: `GET /api/analytics/<name>`

The body is the report exactly as ARCHITECTURE.md "Phase 2 — stats" defines it. Query parameters
(a parameter that is not listed, a repeated one and a bad value are each a `400` naming the
parameter; numbers are plain ASCII digits):

| `<name>` | Parameters | Default | Report |
|---|---|---|---|
| `cost` | `window` | `cycle` | `cost_report`; `window` picks the breakdown window; `week_days` (#126) is the weekly window's local days up to today, each `{date, start, requests, cost_usd}`, the first counted from the window's start (`start` its time, null on the others), for the Overview's 7D chart |
| `efficiency` | `window` | `month` | `efficiency_report` over that window (`resolve_window`) |
| `pacing` | none | | `pacing_report` |
| `history` | `days` 7..800 | `371` | `history_report` |
| `sessions` | `window`, `limit` 1..200 | `week`, `25` | `sessions_report` over that window |

`window` is `session`, `today`, `week`, `month`, `cycle` or `all`. An unknown `<name>` is a `404`.

- **Inputs.** The report's clock, the latest `MonitorState` (`usage`, `plan`; before the first
  state: no usage and "Unknown plan") and two settings, `plan_price_override` and `billing_day`.
  Limits whose window is over (`resets_at` not in the future) are dropped from `usage` first, the
  rule the data service applies to its own windows, so a reading from before an outage cannot pin
  the session or week to a period that has ended. Display names come from the data service's
  pricing table (the bundled one, loaded once, until the service has its own).
- **Caching.** A result is kept for 20 s, keyed by name, parameters, `billing_day` and
  `plan_price_override` (so changing either shows at once), at most 64 entries. The answer carries
  `X-Cache: HIT|MISS`. Reports are computed one at a time; a request for a cached report, and every
  other route, answers while another report is being computed.
- **Cost.** Measured on a database of 68 000 requests and 87 000 tool calls: a report that is not
  cached takes 1 to about 400 ms (the slowest are `efficiency?window=all` at 340 to 400 ms, by machine load, and
  `cost?window=all` at 310 to 330 ms; the usual ones 150 to 250 ms), a cached one 1 to 25 ms. The time is
  SQLite scanning the `requests` table (about 220 ms of the 340 in `efficiency?window=all` is `execute`,
  80 ms `fetchall`), not Python or this module; a cache or memory-map setting on the connection gains
  only 10 to 15 %, so the lever is in the analytics queries.

### Export: `GET /api/export?format=csv|json`

`format` is required; any other value is a `400`. The body is the daily rollups
(`analytics.daily_rollups`, one row per local day with requests, oldest first) as `text/csv;
charset=utf-8` (header row, CRLF line ends; an empty body when there are no rows) or
`application/json; charset=utf-8` (`{"basis", "rows"}`). Both carry `Content-Disposition:
attachment; filename="claude-usage-daily-YYYY-MM-DD.<ext>"`, the date being today's local date. The
rows are cached like a report (`X-Cache`); the file name is not.

### Settings: `POST /api/settings`

A JSON object of keys. An unknown key, a value that breaks its rule or a body that is not an
object is a `400` and nothing in the request is applied. The answer is `{"ok": true, "applied":
{…}, "settings": {…}}`; `/api/state` carries the same `settings` view.

| Keys | Rule |
|---|---|
| `theme_id`, `theme_variant`, `theme_mode` | `theme_id` and `theme_variant` are slugs of a shipped theme and its variants; `theme_mode` is `dark`, `light` or `system` |
| `show_floating`, `show_taskbar`, `float_transparent_bg`, `float_text_fx`, `taskbar_transparent_bg`, `taskbar_text_fx`, `hide_floating_in_fullscreen`, `reduce_motion`, `check_updates`, `launch_on_startup` | booleans |
| `show_scoped_rows` | `auto`, `always` or `never` |
| `poll_interval_ms` | whole number, 60 000 to 3 600 000 |
| `billing_day` | `null` (the calendar month), or a whole number 1 to 31 |
| `plan_price_override` | `null` (the detected price), or a number above 0 and at most 10 000 |
| `alerts_enabled`, `alert_on_threshold`, `alert_on_reset`, `alert_on_credits` | booleans |
| `alert_thresholds` | 1 to 5 different whole numbers from 1 to 100 |
| `alert_quiet_hours` | `null`, or `{"start": "HH:MM", "end": "HH:MM"}` in local 24-hour time (may wrap midnight) |
| `dashboard_bounds` | `null`, or `{"x", "y", "w", "h"}` whole numbers (width 320 to 8000, height 240 to 8000) |
| `language` | `system` (default), `en`, `fr`, `es` or `tr`. A language that is not offered yet is stored but reads as `system` (#87). One that shows another language starts a language trial instead of being saved (below); it is offered after the rest of the body is saved and is still in `applied` |
| `dashboard_prefs` | `null`, or an object with any of the dashboard's choices: `costWindow` and `efficiencyWindow` (`session`, `today`, `week`, `month`, `cycle` or `all`), `folderMode` (`folder` or `launch`), `calMetric` (`cost` or `tokens`), `matrixMetric` (`cost` or `requests`), `overviewScope` (`all`, `session`, `weekly` or `scoped`: the Overview's sub-tab, #126). The page sends only the choice that changed: an object is merged into the held choices (a stored entry the page does not know is dropped), so two windows never undo each other's; `null` clears them all |
| `guard_enabled` | boolean (default off) |
| `guard_session_cap`, `guard_weekly_cap`, `guard_scoped_cap` | `null` (that limit is not watched), or a whole number 1 to 100 (defaults 95, 90 and `null`) |
| `guard_resume_stagger_s` | whole number of seconds, 0 to 600 (default 120): the gap between waking one waiting session and the next |

The alert rules repeat `Settings`' own (a test keeps the two identical), so a bad value is refused
before anything is applied; a value `Settings` still refuses is a `400` too. There is no
`notifications_enabled` key: `alerts_enabled` and the three `alert_on_*` kinds replace it.

- **Theme completion.** `theme_id` alone stores the new theme's default variant with it (the stored
  variant belonged to the old theme); posting the current theme again keeps its variant. A whole
  Gates id such as `blue-light` is split into the accent (`blue`) and the mode (`light`) that
  `themes.resolve` reads; a `theme_mode` in the same request wins over the one in the id.
- **`launch_on_startup`** writes the HKCU Run entry. It reads as on only while Windows has not
  turned the entry off: Settings > Apps > Startup and Task Manager leave the Run value in place and
  record the choice under `Explorer\StartupApproved\Run` (an odd first byte means off), and
  `startup.is_enabled()` honours that. Switching it on removes such a record, so the switch can
  re-enable what was turned off in Windows; switching it off, and the launch-time repair, leave
  the record alone. A dev server (see Dev isolation) keeps the choice in memory instead and logs
  that the entry was left alone.
- `ApiServer.apply_settings(body)` does the same in-process (the dev server's `--theme`); it
  raises `ValueError` where the endpoint would answer `400`.

### The language trial: `POST /api/language/trial` (#115)

`usage_monitor/language_trial.py` (`LanguageTrial`, no UI imports; "Languages" has the behaviour). The server builds it
with its locale source's `for_setting` (none: no trial, so a fixed test locale behaves as before) and `reopen_cb`, and
`stop()` closes its timers first, even on a server that never started.

- **`/api/state`'s `language_trial`:** `null`, or `{id, phase, countdown_s, remaining_ms (counting only), chosen:
  {setting, locale}, previous: {setting, language, locale, words}}`. `phase` is `reopening` (the old window is closing),
  `showing` (waiting for `shown`, or `shown` again after `hidden`), `counting`, or `reverting` (gone back; the window
  that showed the trial is closing). `words` maps `language.trial.title`, `.body` (its plural forms whole), `.keep`,
  `.revert` and `settings.language.system` to `{text, lang}` from the previous language's catalog (`lang` `en` where it
  fell back).
- **The route** takes exactly `{"id": <int, not a bool>, "action": ...}` and always answers `200` `{ok, trial}` for a
  JSON body (a body that is not JSON is `_json_body`'s own `400`): a stale id, an unknown action or another shape is
  `ok: false` and changes nothing. No new error text or code (the Python words record and the 40 codes hold).
- **Ends:** `keep` (in `showing` or `counting`: one settings update writes `language` and clears the key; nothing
  reopens), `revert`, the countdown's end and the show limit (back, and the window reopens), `window_failed` (back; the
  app opens the dashboard again the usual way), `window_closed` (back, no reopen). A second change during a trial keeps the first `previous`;
  choosing what `previous` showed ends it. Every reopen callback carries the trial's id; a stale one changes nothing.
- **Dev:** `devserver --language-trial PREVIOUS [--trial-countdown S]` (`make_server(..., language_trial=,
  trial_countdown_s=)`): a demo trial from PREVIOUS to the page's language, `showing` at once, no show
  limit, nothing reopened; S stretches the trial's own timer (the page counts real seconds between states and each
  state sets its number again, so a paced demo's number keeps falling back toward 15). `USAGE_MONITOR_OFFER` ("Languages").

### Updates

`GET /api/state` carries `update: {available, version, url, can_self_update, skipped, info, skip_version}`
(`ApiServer._update_view`, built from the app's `info` callback and the `skip_version` setting):

| Key | Meaning |
|---|---|
| `available` | a newer release was found (also when the user skipped it) |
| `version` | its version, only when it is plain (`[0-9A-Za-z][0-9A-Za-z._+-]{0,39}`, `server.plain_version`), else `null` |
| `url` | its release page, only a `https://github.com/...` address, else `null` |
| `can_self_update` | true only for a literal `true`: *Update now* installs it in place (the installed build, this project's own installer URL, a SHA-256 to check); false means it opens the release page |
| `skipped` | `skip_version == version` |
| `info` | what the check returned, plus `url` and `can_self_update` (`UpdateTracker.api_info`) |
| `skip_version` | the skipped version, `""` for none |

The page shows its banner when `available and not skipped`. `version` and `url` come off the network, so only a plain version and
a github.com page reach the page, a menu or a toast. The three routes answer `{"ok": true, "result": ...}`: `check` runs a check
and waits for it (up to 8 s; `result` is `{"available", "version", "checked"}`, and a release it finds is counted as told about,
since the user is looking at the page, so no toast follows), `apply` installs (`{"started": true, "mode": "installer"}`) or opens
the release page (`"mode": "browser"`), and `skip` sets `skip_version` (`{"skipped": <version>}`). The page re-reads `/api/state`
after `check` and `skip`. `checked` is false when the monitor could not look: the lookup raised (offline, GitHub's rate limit, a
bad answer: `update_check.check_async` hands the error to its `on_error`, which `UpdateTracker.check_now` collects) or did not
answer in time. The page then says "Could not reach GitHub; try again later." and never "You are up to date", which only a
lookup that ran and found nothing may say; a monitor that sends no `checked` is taken to have looked.

**The update's record (#58).** One update runs per process (`update_check._update_lock`), so one record,
`update_check.PROGRESS` (an `UpdateProgress`, thread-safe, on an injectable monotonic clock), says how it goes.
`apply_update`'s worker starts it (`begin`) only once it holds the lock, so a second request, which the lock ignores,
never resets the running one; its version is the asset's tag without the `v`, as the check reports it. `_download` reports
the bytes after the headers and after every block it writes (`on_progress(done, announced)`, a callback that raises is
logged and the download goes on); blocks are read with `read1`, so a slow line reports what has arrived, not only every
64 KB. `_stage_update` moves it to `checking` when the file is in (the SHA-256 was worked out as it arrived, so this is
one comparison) and to `starting` once it checked out, and `_apply` to `restarting` before the app's teardown. The record
only watches: the size cap, the Content-Length test, the SHA-256 compare before the helper starts and the HTTPS-only
redirects are `update_check.py`'s (its header). Calling `_download` or `_stage_update` directly writes nothing to it.
`update_check.status()` returns `PROGRESS.snapshot()`, and `GET /api/update/status`
(`ApiServer(update_status=update_check.status)`; `501` without one, `500` with no details when it raises) answers it,
rebuilt by `server.update_status_view` from the known fields only:

| Key | Meaning |
|---|---|
| `phase` | `idle` (no run since the monitor started), `downloading`, `checking`, `starting`, `restarting` or `failed` (`update_check.PHASES`); anything else answers the idle record |
| `version` | the release being installed, a plain version or `null` |
| `done`, `total` | bytes written so far, and the Content-Length (`null` when the server did not send one) |
| `age_s`, `idle_s` | seconds since the run began and since its last change, new bytes or a new phase (0 with no run), to a tenth |
| `stalled` | downloading, bytes still missing, and no new bytes for `update_check.STALL_S` (15) seconds (from the start of the run until the first arrive; the headers alone do not count); the socket timeout (`DOWNLOAD_TIMEOUT_S`, 60) then fails it |
| `reason` | a failure's code (`update_check.REASONS`, from `failure_code`): `timeout`, `network` (the connection: a URLError that is no HTTP answer or timeout, a ConnectionError, TLS, a name lookup, a socket error naming the network), `http` (with `http_status`), `redirect` (a refused redirect to any address that is not https: plain http, file:, data: and the rest), `too_large`, `cut_short`, `digest` (the file did not match), `rejected` (not this project's link), `helper`, `local` (any other OSError: a full disk, a file held by a scanner, the temp folder, the helper file) or `error` |
| `failed_in` | the phase it failed in, so the page marks that step |
| `http_status` | the HTTP status of an `http` or `redirect` failure, else `null` |
| `limit_mb`, `timeout_s` | the size cap and the socket timeout, for the page's words |

The record holds codes, never words: the page words them. A failed run stays recorded until the next run starts (or the
monitor restarts). The record is this copy of `update_check.py`'s own; the other tools' copies do not have it.

The monitor looks for a release at start and every six hours (`app.UPDATE_RECHECK_S`, one UI-host timer that is always armed
and gated on `check_updates` when it fires; a check that fails is a debug line, nothing more, and the next one tries again). A
release that was found, is not skipped, is newer than the setting `notified_version` and arrives while `check_updates` is on is
announced once with a tray toast, "Claude Usage Monitor vX.Y is available" (`toast.update.*`, in the app's language; a
click opens the dashboard), by
`MonitorApp._announce_update` on the UI thread. The toast is held back while nobody would see it (session locked, a screensaver, a
fullscreen app in front, the user's quiet hours, `app.in_quiet_hours`), and the release stays untold, so the next state, an
unlock or the next check tries again. A shell that refuses the toast is retried too; a bug showing it is logged once and counts
as told. The usage-alert switches (`alerts_enabled`, `alert_on_*`) do not apply to this toast; `check_updates` and the quiet hours
do. `notified_version` is only ever raised (under a lock) and is an unknown key to the settings API, so the page can neither read
nor write it. The same release is offered in the tray menu (*Update to vX*, unless skipped) for as long as it is on offer.

To replace the files, Setup ends the monitor's MCP tool in open Claude Code sessions and their waits on the usage guard
(installer.iss counts them: `EndedTools`, `EndedWaits`). Run by hand, it says so on its last page (`EndedNote`). After a
silent update, which is how the app updates itself, nobody saw Setup, so it leaves the counts in `update-note.txt` in the
app data folder (`app.UPDATE_NOTE_FILE`, `WriteUpdateNote`): `{"tools": 1, "waits": 0}`, one ASCII line, written only
when a count is above 0. Counts, not sentences, since #97: `SaveStringToFile` writes the system's ANSI code page, which
would garble a translated sentence, and the monitor words them in its own language (`app.update_note_text`:
`toast.updated.tools`, then `toast.updated.waits`, a space between, as `EndedNote` joins them; cut at
`app.UPDATE_NOTE_MAX`, 250). A note that does not start with `{` is an older Setup's English sentences, said as they
are on one line; one that starts with `{` and is not the counts (whole numbers from 0 to 9999) says nothing and goes,
logged without its text. `MonitorApp._announce_update_note` shows it once as a toast, "Claude Usage Monitor updated",
at the first state or unlock, held back like the update toast and kept when the shell refuses it, and then deletes the
file. `EndedNote`'s four forms are `installer-messages/en.isl`'s `EndedToolsOne`, `EndedToolsOther`, `EndedWaitsOne`
and `EndedWaitsOther` since #103 (the count as `%1`), the same English as `en.json`'s `toast.updated.*`
(`test_update_check.py::test_the_finish_page_and_the_toast_say_the_same_english`) and the same words in each language
that has both (`test_installer_words.py`); the counts line stays ASCII.

## Dashboard process

`ClaudeUsageMonitor.exe --dashboard --port <n>` (source: `pythonw main.py --dashboard …`).
pywebview window titled "Claude Usage Monitor", native frame. After it's shown, the caption,
caption text and border colours are set from the theme via `DwmSetWindowAttribute`
(attributes 35/36/34, dark mode 20) on `window.native.Handle`, and again whenever the page
calls `pywebview.api.set_chrome(...)` after a theme change. Bounds persist in settings
(`dashboard_bounds`). The window opens `ApiServer.url`, `http://127.0.0.1:<port>/?k=<token>`: see
"Local API" for why the page needs the key. When the page cannot be shown the same address opens in the
default browser instead, and the exit code says so (below).

- **Job object.** The launcher puts the child in a kill-on-close job object that only the monitor
  holds, so the dashboard ends with the monitor however the monitor ends (End task, `taskkill /F`,
  a crash) instead of leaving a window that polls a dead API. `DashboardLauncher.close()` closes
  the job too, which also ends WebView2 helpers the child left behind.
- **Exit codes** of `dashboard_main`: `0` a window that was shown and closed, `1` our own window call
  failed (a bug; the page is opened in the browser), `2` no token or port, `3` pywebview or WebView2
  is missing or would not start (the page is opened in the browser).
- **No usable WebView2.** pywebview raises nothing for either failure, so `dashboard_main` does not wait for an
  exception. Before it makes a window it asks `webview2_runtime_available()`: the runtime must be registered under
  `Software\Microsoft\EdgeUpdate\Clients\{...}` (`pv` of 86.0.622.0 or later, per user or per PC, Evergreen or a
  preview channel; the installer's `WebView2Installed` and pywebview's own check use the same keys) or named in
  pywebview's `WEBVIEW2_RUNTIME_PATH`. Without it pywebview would quietly pick its IE11 engine, which has no
  `fetch()` and no CSS variables, and the window would stay blank; instead the browser opens and the exit code is `3`.
  A registry that cannot be read leaves the decision to pywebview. Then `webview.start(guard)` runs `_window_guard`
  beside the GUI loop: it falls back the same way (log line, browser, `window.destroy()`, exit code `3`) when
  `webview.renderer` is not `edgechromium`, or when the window's `loaded` event has not fired `LOAD_TIMEOUT_S` (20 s,
  against 2 to 3 s when healthy) after the loop started, which is what a runtime that is installed but cannot start
  looks like. A window the user closes first, or a loop that has ended, ends the guard without a fallback. The child's
  log (`dashboard.log`) also carries pywebview's own logger (`log.mirror_logger("pywebview")` in `main.py`), so the
  reason is on record. The release smoke test requires the page to have asked for `/api/themes`, which only a page whose
  script ran does, so a build whose dashboard does not start fails it.
- **The launcher and a window that is closing.** After the user closes the window the process lingers for several
  seconds while WebView2 shuts down. The child's `closed` handler therefore posts `POST /api/dashboard/closed
  {"pid": <its pid>}` after saving its bounds (with or without bounds), `DashboardLauncher.window_closed(pid)` marks
  that child as closing, and the next `open()` starts a new child at once instead of answering for the old one, which is
  left to finish and is still ended by `close()` and by the job object. A notice from a child that was replaced already,
  or from a stranger, changes nothing. As a safety net a child that is alive, has shown no window and is older than
  `START_GRACE_S` (30 s, longer than the guard's wait so a child about to fall back by itself is left alone) is
  terminated and replaced; younger than that, "the window is not visible yet" still means the child is starting.
  A window the guard closed because its page never loaded says so: `{"pid", "fallback": true}`.
- **The reopen after a language change (#115).** `DashboardLauncher.reopen(page, on_started)` posts `WM_CLOSE` to the
  current child's window (`close_window(pid)`, by owner), so it saves its bounds, and remembers its pid; False when
  there is no window to close (none, or closing already). That window's closed notice (`reopen_closed(pid)`) starts the
  new child at once with `--page settings`; so does `REOPEN_WAIT_S` (3 s) without one, which first ends an old window
  still up (its bounds are lost). Whichever comes first clears the reopen under the launcher's lock, the old child is
  retired (left to finish, still ended by `close()`), and `on_started(started)` is called outside the lock. A click
  meanwhile starts nothing. The app's glue (`app.reopen_dashboard`, `app.dashboard_closed`) tells the language trial,
  with its id: the new process up, or one that could not start (the trial goes back and the dashboard opens again the
  usual way); the current window's close goes back with no reopen; one with `fallback` goes back and opens the
  dashboard again the usual way. The child adds `#settings` to the page's address for `--page settings`
  (`START_PAGES`), so the browser fallback lands there too.
- **Window placement.** `keep_on_screen` runs on the `before_show` event: a saved position whose
  title bar is off every screen (an unplugged monitor) is moved fully onto the work area it overlaps
  most, or the nearest one, before the window appears. The child measures in its own coordinates, so `platform.monitors()` and
  `platform.work_areas()` are called with `set_awareness=False` there (pywebview sets the process's
  DPI awareness itself).
- **Window background.** `dashboard_main` reads `/api/state` once before it makes the window (`_read_state`: the saved bounds and
  the theme come from that one call) and passes pywebview's `background_color`, the colour the native window shows until the page
  has painted, as the active theme's page background (`theme.css_vars["--bg"]`, `_window_background`; the server bakes the same
  colour into the first paint). A light Gates window opens light, not as a black rectangle that jumps to light. `#090909` is
  the fallback when the state cannot be read or holds no `#rrggbb` (pywebview takes nothing else).
- **`DashboardApi` (the page's `pywebview.api`).** `get_token()`, `set_chrome(caption, text,
  border, dark)`, `open_external(url)` (https links to an allow-list of hosts),
  `save_export(fmt, lang)` and `allow_focus()` (`AllowSetForegroundWindow(ASFW_ANY)`: this process has the user's last
  input, so the window a language change reopens may take the front, #115) (`dashboard.BRIDGE_FUNCTIONS`). They are
  registered one by one with `window.expose()`
  (`expose_api`); the object is **not** passed as `js_api`. pywebview resolves a `js_api` call with plain `getattr`
  over a dotted name and checks no leading underscore (only the list it advertises to the page leaves those out), and
  the api object holds the window, whose `gui` is a module that imports `os`: a script in the page could call
  `_window.gui.os.system`. With `expose()` only the five names resolve. A test sends that name through pywebview's own
  `js_bridge_call` and asserts that nothing runs.
  - `save_export("csv" | "json", lang)` fetches `/api/export?format=<fmt>` from the monitor (127.0.0.1
    only, `X-Monitor-Token` header, redirects refused, 16 MB cap), then shows the native save
    dialog (`FileDialog.SAVE`, or the older `SAVE_DIALOG` where pywebview has no `FileDialog`)
    suggesting the name the monitor sent in `Content-Disposition`, and writes the chosen file
    through a temporary file, so a file
    that is overwritten survives a failed write. A name without an extension gets the format's. It
    returns `{"ok": bool, "path": str | null, "error": str | null}`; a cancelled dialog is `ok` false
    with `error` null, and a failure is `ok` false with a short reason (never a stack trace), and since #102 its `code`
    and `values` (`http` `{status}`, `write_failed` `{name, reason}`), which the page words outside English. The
    dialog's labels are in `lang`, the page's language (`export_filters`, "Python's words (#102)"). The
    page names only the format: the path written to is the user's choice in the dialog. One dialog is
    open at a time. Fetching comes first, so a failed fetch never asks where to save nothing.
- **The window's language (#88, #98).** `dashboard_main` sets `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` before pywebview
  starts, from the `/api/state` it reads first: `--lang=<locale.format>` (English `en-US`) beside pywebview's own
  `--disable-features=ElasticOverscroll` (`webview2_arguments`). pywebview's other default switch,
  `--allow-file-access-from-files` (its `ALLOW_FILE_URLS` is True by default), is not repeated, on purpose: the page is
  `http://127.0.0.1`, never a `file://` page, so it would only loosen `file://` isolation the window does not need (a test
  holds both defaults). A developer's own value is kept: its `--lang` wins, and
  its `--disable-features` lists become one switch with ElasticOverscroll in it (two such switches do not add up). A
  format that is not a language tag leaves the variable as it is, with a warning. Only the child's environment changes.
  WebView2 takes its language when it starts, so a language change that changes what is shown reopens the window
  (#115, above): the new process reads the new locale and WebView2 starts with its `--lang`.
- **`find_window_of(pid)`** (formerly the private `_find_window_of`, kept as an alias) finds the
  visible dashboard window a process owns; the monitor closes the dashboard through it, by owner and
  not by title, because an installed copy beside a dev build can have a window of the same title.

## webui

- `index.html` shell + `app.js` (API client with token, polling `/api/state` every 2 s while
  visible with ETag, hash router: `#overview #limits #cost #efficiency #history #settings #about`) +
  `charts.js` (dependency-free SVG: sparkline, bars, stacked bar, ring, heatmap). The shell loads, in this order and all
  from `/static/`: `motion.css`, the four `themes/<id>.motion.css` sheets (each scoped by `html[data-theme]`, so all four can
  load whatever the theme), `formats.js` and `motion.js` in the `<head>` (the formats first, so every script after them
  can use them; a boot curtain can start before the body is parsed), then the catalog, `charts.js` and `app.js` last:
  `app.js` starts the page. A test pins the order.
- **The link.** An unchanged state is answered 304, which draws nothing. A failed poll draws the header alone, as the lost
  link (`#uplink[data-status=offline]`, `#screen.is-stale`, no Overseer plate, Refresh disabled), and while it lasts the
  minute's redraw raises no held card (`heldOf`). The first answer after it draws the header and the page again: a 200
  through `onState`, and a 304 in `poll` (#134). A 304 that drew nothing left the header saying the link was lost until the
  state next changed, and the next minute's redraw raised the held cards again under it. `tests/webui_checks.js`'s `linkBack`
  polls the real page through both, in every look.
- **Efficiency.** The page that was called *Nerds only* is `#efficiency`. `PAGE_ALIASES = { nerds: "efficiency" }` opens an old
  link or bookmark and rewrites the address with `history.replaceState`. Its saved window choice is `efficiencyWindow`.
  The old `nerdsWindow` lived in the page's own storage, which never outlived the window (#54), so nothing carries it
  over. Its Context card says "prompt tokens per request, API count" and
  its compaction figure "Size at compaction ... Claude Code's own count": the two come from different counters and can differ.
- Markup is shared; each theme's CSS (`themes/<id>.css`) owns layout, shapes and effects and
  reads colours from CSS variables set from the theme tokens. Optional `themes/<id>.js` adds
  theme flavour (the boot, the refresh glitch, the loading screen) and registers the theme's motion hooks; everything that
  moves honours `reduce_motion` / `prefers-reduced-motion` (see "Motion"). The header comment of `app.js` is the markup
  contract for theme authors: shell, page, card, figure, control and data-hook classes, the pending marks and the hooks.
- **A page is never empty (pending).** A page opens as its whole card layout in the first frame: every card, title, label,
  chart frame and bar track, built from placeholder data of the right shape (`skelUsage`, `skelCost`, `skelEfficiency`,
  `skelHistory`, `skelPacingBlock`, `skelWindow`) for whatever has not arrived (a report, or the first `/api/state`). Cards
  are laid over what is on screen part by part (`paint` / `reconcile`): a card is filled in place (its element and frame stay,
  its contents are replaced) and a card whose markup is unchanged is not touched. A card says how it is doing in
  `data-state="pending | ready | error"` and which reports it draws from in `data-needs`; a figure (`.nm-big`, `.nm-stat-v`, a
  table cell, `.nm-toolbar-n` ...), a bar (`.nm-cells`, `.nm-ratio`) or a chart whose value is not in carries `data-pending`
  and `aria-hidden`, and the structural stylesheet makes its text transparent (the text only sizes the slot) while the theme
  draws what stands in its place. Once in: `data-final` (a figure's final text), `data-fill` (a bar's 0 to 100) and, for what is
  new or changed in the last paint, `data-fresh`. A failed report replaces only its own cards' contents with one `.nm-error`
  line (and settles the toolbar note beside the window buttons, which is outside any card); `data-updating` marks a card whose
  numbers are on screen and are being fetched again, only after 600 ms, and `data-ingesting` Efficiency's pipeline card while
  the monitor reads its transcripts (#129: Overseer fades none of its numbers then). The last good report of each page and
  window is kept in memory (never persisted), so a revisit shows the old numbers at once and refreshes behind them. Refresh,
  and a saved billing day or plan price, mark every report due (`invalidateStats`): each is fetched again at its next look
  whatever its TTL or retry wait, unless a request for it is already on its way, whose answer then counts as the new fetch
  and clears the mark (seen in #116, not built), and keeps the time its figures were fetched (`at`), which the stale banner
  counts their age from (#116).
  At 1280 px the card boxes
  are identical before and after the data lands in all three themes; a user with more or fewer rows than the placeholder shape
  (13 months, 9 built-in tools, 2 MCP servers, one scoped limit) sees a card resize when the data arrives. The Cost page is held
  to the same standard at 1200x780 and 1000x700, where no row of a taller card hides a jump: its Fast mode card says the same
  explainer sentence in every state (the placeholder, the report with no fast-mode use and the report with some, as a full-width
  tile so its sub-lines do not wrap differently) and its thread tiles are sized for a real figure, and a test in a real web view
  holds the reports back, lets them land and fails if any card changed height (`test_server.py`, `USAGE_MONITOR_UI_TESTS=1`).
  History's odometer (#122) keeps room for twelve digits and their three group signs (a `min-width` in each look's
  sheet), and its column is never narrower than its digits (`minmax(min-content, 1.7fr)`), so the ten-digit placeholder
  and a total of up to twelve digits take the same column. A placeholder's figure in the facts under the odometer is
  as wide as a real one of about six characters (`.nm-odo-facts b[data-pending]`: 6ch in `nostromo` and `gates`, whose
  figures are monospaced, 5ch in `night_city`; the active days' 3ch; two more for Turkish's output tokens, `216,2 Mn`,
  #108; in `starbase` 6ch too, in Federation, whose figures are narrower than its 0, what each one measures, and in
  `overseer` 6ch and its letter spacing, each by language where its figures are longer, #164), so with the dev server's figures ("41,911",
  "216.2M", "$8,842", "233") the facts take as many lines before the report lands as after, and nothing moves at landing
  in any look, language or window the odometer step reads (before #122, in English, the facts moved the odometer half a
  line, or grew a one-column card, from 1130 px and at 720 x 480 in `night_city` and `edgerun`, from 1080 px in `gates`,
  and at 1000 to 1016 px and 1200 px in `nostromo`). Figures much shorter or longer than those can still take another
  line when they land, where the facts reach the end of their line: measured in English and French, "1,234", "12.3M",
  "$123", "30" lose a line at 720 x 480 (at 1200 px in `gates`), and "12", "3.4K", "$0.12", "1" also at every
  two-column width in `night_city` and `edgerun` and from 1150 px in `gates`; "123,456", "1.2B", "$12,345", "365" move
  nothing. Where 1.7 : 1 leaves the
  digits too little room (windows of about 1017 px up to 1170 px in `nostromo`, 1190 px in `night_city` and `edgerun`,
  1130 px in `gates`) the comparison's column gives it up and its words wrap; a total of 13 digits or more sits above
  the comparison in a page up to 1100 px wide (`:has(.nm-od-d:nth-child(13 of .nm-od-d))`), as in a narrow window.
  A known edge (`ODO_FIGURE_EDGE`): the room for twelve digits leaves the comparison less than a long figure needs, and
  its figure (`overflow-wrap: anywhere`) takes two lines, in windows up to 1023 px (`nostromo`) and 1029 px (`night_city`,
  `edgerun`) once the britannica comparison reaches 1,000 (a total of 58.7 billion tokens), up to 1049 and 1062 px
  (1060 x 640 among them) from 10,000 (587 billion), and with a total of 13 digits beside the comparison (a page wider
  than 1100 px) from 1117 px up to 1138 and 1164 px; `gates`' figure always fits. In Starbase's Republic it takes two
  from 10,000 in the narrowest two-column window (1017 px); in its other three and in Overseer it always fits.
  A group sign (`.nm-od-sep`) is narrower than the room its face gives the character, and centred text wider than its line
  starts at the line's left edge, so in `starbase` and `overseer` the sign is centred as a flex item (#164): before, Dominion's
  and Overseer's lay over the next digit's cell.
  `nostromo`'s narrow rules for the row now come after its plain ones, which undid them before. The Overview's
  cost, efficiency and model cards draw from the cost report like the Cost page does: while it is on its way they are pending,
  and when it fails they say so (`data-state="error"` and the page's `problem` banner) instead of staying pending for good.
  A PC with no Claude Code activity is the exception: nothing is asked for there (below).
- **Update banner.** `.nm-update[role=status]` is the first banner of every page but Settings, whose System card has the same
  buttons (the toast says "Open the tray menu or the dashboard to update", and the dashboard may be on any page: `pageModel`
  adds the banner to every page's top parts; the About page, which is built once and not as parts, keeps it in a
  `#about-update` slot that `syncAboutBanner` fills only when the markup changed, so a poll never drops the focus of someone
  tabbing through its buttons). It is present while `/api/state`'s `update` block says `available and not skipped` and carries
  a version: "Claude Usage Monitor vX.Y is available", the sentence "Update now installs it and restarts the monitor."
  (`can_self_update`) or "Update now opens the release page.", and three buttons.
  *Update now* posts `/api/update/apply` and the status line says the mode (`installer` or `browser`) or the error; *Release
  notes* opens the github.com page through `open_external` (shown only when there is one); *Skip this version* posts
  `/api/update/skip` and hides the banner at once, rolling back on failure. The status text is tied to the release it was
  about, so it never shows against a newer one. The line under the Settings buttons follows the same rule (`updateLine`), and a
  check's words are tied there through `S.update.offered`, which keeps them out of the banner. Without `--update-demo` the dev
  server fakes no update (its `info` callback returns nothing): to see the banner, answer `/api/state` with an `update` block
  (a Playwright route does it), or start it with `--update-demo` (Dev isolation), which offers a made-up release. After
  *Update now* the banner shows the run as Settings does (below: "A running update in the update banner").
  Its words, the System card's update row, buttons and line, and what each click says are the catalog's since #97
  (`banner.update.*`, `settings.update.*`; "Languages"), stored in natural case: Nostromo sets the banner's heading,
  sentence, buttons and line, Settings' buttons, the row's title and the line under them in capitals, Night City all of
  those but the banner's sentence, and Gates shows them as stored (since #101 with no `gates.js` between; before, it made
  the same of the capitals the page wrote). A refusal is worded by the HTTP status of the monitor's
  answer, never by the English `error` it carries (`updateRefusal`): on these routes 501 is a step this monitor does not
  have, 500 a step that failed (`error`) or, when the error is exactly "internal error", a handler that raised
  (`internal`), 401 the dashboard's token (`token`), any other status `http` with its number, and no answer `lost`. The
  English reads as before (`tests/fixtures/update_lines_english.json`, recorded from the code before the move). Since
  #102 `updateRefusal` reads the answer's `code` first (`UPDATE_CODES`), in every language; an answer without one is
  worded as above. Since #100 a failed refresh, resume or
  save is one `settings.status.*` sentence (a lost link one of its own), and the guard's setup and About's supporters list
  say theirs in their own keys; the monitor's reason in each is `failReason`'s ("The form pages' words (#100)").
- **A running update on Settings (#58).** The System card has `#set-update-progress` (`.nm-uprog`) between its buttons and
  its line, filled from `GET /api/update/status` (the record, "Updates"): three step chips (Download, Check, Restart: done,
  under way, still to come, stalled or failed, with the guard card's tones; a step still to come is dimmed as the theme dims
  a disabled control), the limit cards' 32-cell bar, the sizes ("4.2 of 21.0 MB": 1 MB is 1,048,576 bytes, the total rounded
  and the done floored to a tenth, and written a tenth lower where it would read the total's figure before the last byte; a
  line high when there is nothing to say, so a failure before the first byte does not shrink the block) and a status line.
  An unknown size is a pending bar (`data-pending`, so each theme draws its placeholder bar, which holds still while the
  download stalls), "4.2 MB so far" under it, and before the first byte "Connecting to GitHub…". The page asks every `UPDATE_POLL_MS` (500 ms) while a run shows, every `UPDATE_IDLE_POLL_MS`
  (3 s, from `tick()`) while Settings is open, or the update banner shows (#114), with a release on offer (the tray can start
  a run), never while the window is hidden, the page shows neither or nothing is on offer, and not again after a 404 or a 501
  (an older monitor, the dev server without `--update-demo`). A run shows only for the release on offer (a failure whose link named no version too). For
  `UPDATE_CLICK_GRACE_MS` (3 s) after *Install update* answered `installer`, a record with no run yet (none, idle, or a
  failure older than the click) shows the run's start; a running record shows as it is. Three asks in a row with no answer
  (`UPDATE_LOST_AFTER`) read as a lost link while the update downloads or is checked, and as the monitor closing once it
  had begun to (`starting`, `restarting`; no version is named, since a helper that dies brings the old one back), after
  which nothing more is asked; with no run, nothing changes (the header already says the link is lost); the first answer
  after shows the run again. A failure shows until the next click on an update button (owner question 4:
  `updateFailureLasts`; each click gives `S.update` a new answer, which then shows) or a new run, and only while its release
  is on offer (one that names no version is the release's that was on offer when it showed). Which failures show at all is
  `updateFailureNew`: the first one since a run was seen or started here, and one whose run began more than
  `UPDATE_RUN_APART_MS` (1 s) after the shown one's (each record's start is the answer's time less its `age_s`), so a click
  that ended a failure is not undone by the next answer of the same run, while a later run's failure (the tray started it)
  shows. While the block shows, the line under the buttons is hidden when it is the run's own (an answer given after the run
  began shows under the block), and *Install update* is `aria-disabled` while a run goes: `settingsClick` sends nothing for
  it. Clicked over a failure that shows, *Install update* (`installUpdateFromSettings`) keeps the block, as the new run's
  start, while the monitor answers (at most `UPDATE_CLICK_GRACE_MS`): the card does not drop to the one line and grow again;
  any answer but `installer` shows in its place. The Check step is shown done as soon as the record has passed it
  (owner question 1: `UPDATE_CHECK_HOLD_MS` is 0). The block is drawn once and patched part by part (`data-sig` on the
  chips, the cells, with the part of the next cell, the sizes and the line), so an answer every half second rebuilds only
  what moved. It holds no `.nm-big`, `.nm-stat-v` or `.nm-cmp-n`, which Night City glitches on every change. Each failure
  code has its own words (`UPDATE_FAILED`, a table of functions, so a text is the catalog's when it is drawn).
  `installUpdate` has one line for it (`watchUpdateRun()`, after the installer's line): #97, which moved the update rows'
  English to the catalog after this, kept it, the hooks in `syncUpdate` and `settingsClick` (its `install-update` branch
  calls `installUpdateFromSettings`, which calls `installUpdate`), #58's functions byte for byte and
  `settings.update.progress.*`.
  The Starbase (#66, #67) and Overseer (#80) sheets have `.nm-uprog` rules of their own, as every later sheet needs: the
  column and its wrapping chips, the steps told apart by `[data-step]` with next at the theme's disabled opacity,
  `.nm-uprog .nm-story:empty { min-height: 1lh; }`, a stalled and a failed bar, a failed step that differs from a stalled
  one by more than its fill where the warn and alert tones are close, and, if their placeholder bar moves, a rule in their
  motion sheet that holds it still under `.nm-uprog.is-warn` (Overseer's motion sheet is #81's). `tests/browser/update_probe.js` (Playwright,
  not part of pytest) checks it in a real browser in every look (Overseer in Boy, `overseer-pip` its Pip; an unknown look
  name is refused before any page opens, #151), with and without reduced motion, and shoots every state,
  each read once the block shows the state's own record (#146: its bar's pending mark and value, and a drawing other than the
  last state's, so stalled-unknown is never read while the page still shows stalled; `--hold <ms>` gives each answer that
  late, as a busy machine does, so the race shows on demand: a probe that waits for the steps and tone alone fails with it);
  its step 5 (#97, `--said-only` runs it alone) clicks each update button with every answer and reads the line, the six
  buttons, the row and the banner's heading as shown (English's capitals in Nostromo, Night City and Edgerun, as stored
  in Gates), and at the narrow width in French and the pseudo-locale finds nothing wider than its card.
- **A running update in the update banner (#114).** The banner draws the same block as Settings, with the same code and
  words: its markup (`updateBanner`) ends with an empty, hidden slot after its line, `.nm-uprog#update-banner-progress`
  with `aria-live="off"`, and `syncUpdateProgress` draws the run into it, so the banner's markup never changes with the run
  and its part is rebuilt only when its words change. `updateRunHost` finds the page's place for the run: Settings' block,
  line and *Install update*, or the banner's slot, its own line (`.nm-update > .nm-status`) and *Update now*; the line is
  hidden while it is the run's own and the button is `aria-disabled` while a run goes, on both. Settings writes its line's
  words; the banner's are its markup's. The slot comes after the line, so every reader of the banner's line finds it first;
  an answer given after the run began (a Skip the monitor refused) shows above the block in the banner, under it on
  Settings. `syncBannerRun` runs after each paint of a page with the banner (`renderPage`, and `aboutPage` after
  `syncAboutBanner`): a banner rebuilt by its part, or About's slot replaced, has an empty slot, which it fills in the same
  task, and it makes the page's first ask at once (`askedAt` is 0 until the page has asked; `stopUpdateAsks` sets it back on
  a page change), since the first state, which brings the offer, comes after the page's first paint. Owner question 1 on
  #114: every page asks as Settings does while its banner shows (`updateHostOpen`: a release on offer that was not skipped),
  so the banner also shows a run it did not start, from the tray menu or a failure on record, and never offers *Update now*
  during one. *Update now* is *Install update*'s twin: `updateAction` sends nothing while `updateRunBusy()`, and calls
  `installUpdateFromSettings`, so over a shown failure the block stays as the new run's start while the click is answered.
  *Skip this version* hides the banner at once, run or not; Settings keeps showing the run. Each sheet places the block on a
  row of its own (`.nm-update > .nm-uprog`: the whole width of the flex row; in gates the grid's full row) and
  reaches the banner's line as its child, so the block's own `.nm-status` is drawn as on Settings; until a run shows, the
  banner's box is unchanged, and while one shows it grows by about 86 to 110 px. Only the block's status line is meant to
  speak (`role=status`): the slot's `aria-live="off"` is there so the banner's own `role=status` does not read the sizes
  every half second. Chromium's accessibility tree marks only live roots: it has the block's line as a polite one and the
  slot and the sizes as none of their own (update_probe.js step 6), the same with or without the slot's `aria-live="off"`,
  which `test_the_banner_holds_an_empty_hidden_slot_after_its_line` holds; whether a screen reader keeps the sizes quiet is
  Narrator's to show (#114's QA: if it reads the whole banner at each answer, drop the banner's `role=status` while a run
  shows). Tested on the small DOM (`tests/page_words.js --update` against `tests/fixtures/page_words_english_update.json`,
  recorded from the code before the change: each page's English, the banner's being its own followed by Settings' block;
  the clicks, asks, lost link and gone on About's real path in `tests/webui_checks.js`), in a real browser
  (`tests/browser/update_probe.js` step 6; `--banner-only` runs it alone, with step 4 unless `--skip-variants`) and in
  WebView2 (`test_a_running_update_reads_as_settings_in_the_banner_in_the_real_web_view`). The two planned themes' sheets
  (#66, #67, #80) will need the two child selectors too.
- **Usage guard card (#27).** The Settings card's two blocks, the live status (`#guard-live`) and the one-click setup
  (`#guard-setup`), are filled by `syncGuard` from `/api/guard`, asked once at a time every `GUARD_POLL_MS` while Settings is
  on screen; a block is rewritten only when its markup changed (`data-sig`), so a poll never drops the focus. The status is
  an OFF, ARMED or HOLDING chip with one line of story, which adds that sessions may not be told while setup reports the
  hooks missing or partly installed. While holding, the told rows count conversations and agents apart, each session's
  row says who of it heard, and a NOT TOLD row counts the conversations only their agents heard (#41; an entry without
  `main` counts as its conversation). Armed or holding, a WATCHING block lists the conversations the Stop hook watches,
  with since when and their background work (#41). Install, Remove and Resume now are `disabled` only where they cannot work (no setup
  here, nothing waiting; Remove needs `can_remove`, not Claude Code) and only `aria-disabled` while a click is on its way,
  so the focus stays. A blank cap is "not watched"; text a number box cannot hold (`validity.badInput`) is refused under the
  field instead of read as blank.
- **Settings' status line (#123).** `#set-status`, `#main`'s last part, is a bar pinned to the foot of the page while it has
  words, so the line that answers a change is in view wherever Settings is scrolled. Each look's sheet makes
  `#set-status:not(:empty)` sticky at `#main`'s bottom edge; until a line shows, Settings is the page it was (the empty line
  is untouched). The bar is an opaque band in the look's base colour (`--crt`, `--nc-bg-0`, `--g-layer`) with a 1 px hairline
  above it: it hides what scrolls under it, `nostromo`'s grid and `night_city`'s glow included, and at the end of the page the
  hairline now shows above the line too. Its words, case and place at the end are as before: its margins take back its
  padding, `flex: none` keeps it from shrinking under its words, and its bottom padding is `#main`'s (`--pin-b`, set beside
  each of `#main`'s bottom paddings, held equal by a test), so the bar reaches the edge. It has no z-index: it is `#main`'s
  last part, and nothing in a card sets a z-index outside the card's own stacking context (`night_city`'s corner marks sit
  in the card's, which its `clip-path` makes), measured in every look; no pointer state raises anything. While it shows,
  `app.js` keeps the bar's height on `#main` (`--pin-h`, from a ResizeObserver on the line's border box), which each look's
  `scroll-padding-bottom` reads with 8 px more (in Starbase's looks with none in a page under 704 px, #161: there the 8 px
  pushed a control that just fits out at the top), so a control Tab or `focus()` reaches stays above the bar however many lines
  the line takes; PageDown and Space page by that much less. Each time a line is written, `app.js` also sets `--pin-h` at
  once and, if the bar covers the control in use (the focused one in `#main`, else the one the change or press came from; a
  switch by its whole switch), scrolls it just above the bar (`keepStatusOffControl`: `scrollIntoView`, nearest, instant):
  a change made at the window's foot leaves its control in view, not under the bar, for the keys and the pointer (it moves
  up by about the bar's height). Once a write: a later resize or wrap scrolls nothing. A fixed scroll padding in place of
  `--pin-h` fails: one tall enough for a
  4-line line leaves too little page at 720 x 480 at 125 and 150 % (measured). Where every control is taller than the room
  left above the bar (a long line in the smallest window at 150 %), none can be kept clear. Nothing slides in, with or
  without reduced motion. The line clears itself (the owner's answer): `STATUS_CLEAR_MS` (6 s) after its last change it
  is taken away at once and the slot is the empty line again (`S.status` with it); a new line starts the count again,
  every line alike, a refusal too; the count runs on the page's clock (`Date.now`, looked at every `STATUS_STEP_MS`, a
  slow look counting one second at most) and waits while the window is hidden or the pointer, once it has moved onto the
  line, rests there (a bar laid out under a resting pointer matches `:hover` with no move and does not hold the line; a
  new line starts unheld); leaving Settings ends it. A screen reader hears each line once, as it is written
  (`role="status"`, `aria-live="polite"`), and
  nothing as it clears: its words are only removed. The bar's share of `#main`'s visible part, one line (the stand-in's
  long refusal, 4 lines, 5 in some looks at 720 x 480 at 125 and 150 %): at the default window about 5 % (11-12 %) at 100 %
  display scaling, 7-8 % (16-18 %) at 125 % and 9-10 % (21-22 %) at 150 %; at 720 x 480, 11-12 % (25-27 %), 15-19 %
  (35-51 %) and 22-38 % (51-89 %).
- **Sign-in help (#28).** For the two statuses only the user can fix, `no_credentials` and `stale`, the status banner grows into
  a help panel (`.nm-msg.nm-help[role=region]`, built by `signInHelp`). With no sign-in it says why the monitor needs the
  sign-in Claude Code saves (even for someone who uses Claude on the web or in the app), gives four steps and links the
  README section on using Claude on the web or in the app. The second step shows the install command
  (`irm https://claude.ai/install.ps1 | iex`) and the third the command that starts Claude Code from the installer's folder
  (`& "$env:USERPROFILE\.local\bin\claude.exe"`; the installer leaves the PATH alone, so `claude` is not found after it, #42),
  each in `.nm-cmd[data-command]` with its own *Copy* button; the commands are text (`COMMANDS`), never linked or fetched.
  The second step also says to carry on past the installer's note about the PATH.
  An expired or rejected sign-in keeps the heading and the monitor's reason and adds what to do, with the start command for a
  PC where `claude` is not recognized or opens an older Claude app that took the name. *Check again* posts
  `/api/refresh`, one at a time, and keeps "Checking…" on the button (`aria-disabled`, so the focus stays) until the state's
  `updated_at` moves (the cycle it asked for is published) or 15 s pass; a state that still needs a sign-in then says so in
  the panel's `.nm-status`. *Copy* writes its own command with `navigator.clipboard`, or selects it and says "Press Ctrl+C"
  where the page cannot; only that button answers. The check's state is `S.check`, the button's answer `S.copy` and which
  button gives it `S.copyOf`.
- **No Claude Code activity (#28).** Someone who uses Claude on the web or in the app has limits but no transcripts. Once an
  ingest has finished (`ingest.running` false, `ingest.last_duration_s` set, no `last_error`) with no request in the all-time window
  (`windows.all.totals.requests` is 0), `limitsOnly()` decides that this PC has none. It is never decided before a state
  arrives or while the first ingest runs (the windows read zero then), it holds through the ingests that follow (`S.noActivity`)
  and it ends when a request is counted. Cost & value, Efficiency and History are then one wide card that explains it, and
  the Overview's cost, efficiency and model cards keep their frame and title with one `.nm-empty` line (`data-state="ready"`,
  no `data-needs`). No cost, efficiency or history report is asked for; the limits, the pace and the alerts are as before.
- **The Overview's sub-tabs (#126).** Beside the Overview's title, `ALL`, `5H`, `7D` and one tab for the first scoped limit,
  named by its model as the usage API names it (`Fable`): option B of the plan, a re-scope, as Chris chose it (2026-12-22 and
  2026-12-23). `overviewTabs()` decides the row: none before the first state, without a usage reply, with no limit, or while
  this PC has no Claude Code activity (`limitsOnly()`: every tab's cards would say so; the plan's critic, M1); 5H while the
  session limit is reported, 7D while the weekly one is, and the scoped tab only for a `weekly_scoped` limit with a
  `scope_model`, no `scope_surface`, that is not the placeholder (`scopedTabLimit()`: a surface's scope or an unnamed one has no
  model whose requests the page could count; M2). A reply without `limits[]` names its `seven_day_<x>` windows by their key:
  the parser takes `oauth_apps` and `cowork` for surfaces (`usage_api._legacy_window`, #126's review), so they have no tab, and
  any other `x` (`opus`) for a model. The row is `div.nm-subtabs.nm-seg[role=tablist]` of `button[role=tab]`s
  with a roving `tabindex`, each `aria-controls` the grid, which is then `#ov-panel[role=tabpanel]`, labelled by the chosen
  tab (`reconcile` sets the grid's attributes, `gridAttrs`). Left and Right choose the tab before or after (round the ends),
  Home and End the first and last; Up and Down stay the page's (M6). The tab takes the focus before the page is drawn again,
  so `replaceHtml` keeps it there (`data-fid`); a tab that goes while it has the focus hands it to the row's chosen tab
  (`replaceHtml`, #126's review), never to the page's body, and a repaint that chooses another tab while the row has the focus
  (the scoped tab's limit back, the choice kept for it) takes the focus to the chosen tab, so the focus and the choice agree
  (#126's recheck). The choice is `overviewScope` in `dashboard_prefs`; a tab that
  goes (its limit no longer reported) shows ALL and keeps the choice. ALL draws the page as it always was. On 5H, 7D and the scoped tab the
  limit card of that window carries `data-chosen`, and the cost, cache and model mix cards count the window from the state
  (`windows.session` and `windows.week`, with `by_model`; `scopeNumbers`): the scoped tab counts the week's rows whose name or
  id has the scope's name in it, whatever the case and the separators (`scopeMatch`, Chris's answer of 2026-12-24: both
  lower-cased, every run of spaces, `-`, `_` and `.` one space, then the row's text holds the scope's; the app counts Claude's
  models only, so `Fable 5.1`, `claude-fable-5-2`, `us.anthropic.claude-fable-5-2-v1:0` and `Fable5` are all
  Fable), and its model mix is those rows and the other models together, the largest first, at
  most four rows as every model mix (`MIX_ROWS`). The
  cost card shows the window's share of the billing cycle so far in place of the plan's multiple (`scopeShare`: a window that
  began before the cycle counts from the cycle's start: H2), and when it did, a note under the share says so, "Counted from
  {date}." (`overview.cost.counted_from`, one line, the date kept whole), where ALL's scale and its note stand, so the words
  beside the share keep their two lines (#126's review); while the cycle's cost is on its way the share holds
  its slot. When its report failed with no month of the monitor's to stand in (a billing day is set), ALL's cost, cache and
  model mix cards are their short failed cards, and every tab draws ALL's three until the report answers (Chris's answer 8b,
  2026-12-24: a tab's whole cards were taller, and the cards moved between tabs); the card's own words for it, the share
  "--" beside the short failed line, are not drawn then. The tiles are REQUESTS and AVG PER HOUR (5H), TODAY
  and AVG PER DAY (7D: TODAY is today's part of the window, its own cost on the week's first day, whose reset came after local
  midnight), or REQUESTS and OF WEEK'S COST (the scoped tab); its chart half is the limit's pace line on 5H and the
  scoped tab (the usage service's readings: `.nm-cost-r.is-usage`, which every look greys with the limits when the reading
  is old; M4), drawn at the daily chart's height (`.nm-daily.is-pace`), and the weekly window's days on 7D (the cost
  report's `week_days`; M3; the first column's tip says from what time of its day it counts). A window that has ended with
  its old reading counts this PC's own 5-hour block or last 7 days, and the cost card's note says so (7D's and the scoped
  tab's judged by the weekly limit, whose window the week is). The cards keep their boxes when the choice moves: the cost card
  keeps ALL's left column, hidden, in the cell its own column takes (`.nm-cost-room`), the model mix keeps ALL's number of rows
  (`.nm-mrow.nm-room`), also when the window has nothing to show (its line stands across ALL's rows in one grid,
  `.nm-mix.is-held`: the mix is ALL's height while the line fits and grows only when it must, so a line longer than ALL's
  one row grows its card and never runs out of it, #126's recheck),
  the pace line is drawn at the daily chart's height, each card's note says the window in about the words ALL's says the
  cycle, and the sentence beside the heading is the page's own on every tab (a sentence of each tab's own moved every card in
  a language where it took another line). Each look draws the row as its own segments, on the title's line (Gates beside its
  title in a grid; Dominion in its crown, where a row that cannot stand beside the title goes whole onto a line of its own
  under it; Republic's on the title's foot and Federation's on its line whatever the sentence takes beside them), so in
  English the head is no taller with it at any size. Under forced colours the chosen tab is a Highlight plate and the chosen
  limit card is edged in Highlight (`BASE_CSS`). What still moves is named
  in the subtabs step of `tests/browser/page_probe.js` (`SUBTAB_KNOWN`, each one checked to happen where it is named): outside
  English, a sentence that needs another line beside the row makes the head taller on ALL (in Nostromo, Spanish's and Turkish's
  two lines at 12 px make it shorter), and the head's contents stay centred as it grows (Chris's answer 3, 2026-12-24): in
  Nostromo, Night City and Republic the title stands at the middle of a taller sentence outside English, the row on its
  foot, where those looks set them on the sentence's foot or its first line (Republic's sentence then stands on the head's
  foot, so French's two lines at 1200 x 780 no longer hang 13 px below the title, and that head is shorter). A sheet cannot
  tell whether the head grew, so the title also stands at the middle of Nostromo's heads that the row leaves at 36 px
  (French at 1200 x 780, Spanish and Turkish at 1060 x 640), 5 px above where English's same head at 1060 x 640 keeps it, on
  the sentence's foot (`SUBTAB_KNOWN`'s `title` entries; Chris kept them, his answer 7 of 2026-12-24).
  English's head never grows and keeps each look's own alignment. A title or note whose words on a tab are longer than ALL's
  could go under its title (or take another line) on one tab and not on the other in a narrow card, which moved the cards
  under it or, in a card that keeps its box, what stood under it in the card: since Chris's answer 6 (2026-12-24, "fix
  them") the French, Spanish and Turkish drafts there are shorter (`docs/l10n`, for the native check: French 7D's cost title,
  the cache card's notes on FABLE and Spanish's on 5H and 7D, the model mix's 7D note in French and Spanish, and the cost
  card's note once an old reading's window has ended), so each note keeps its line on every tab at 1200 x 780 and 1060 x 640,
  and the subtabs step fails one that does not. Early in a cycle, when
  7D's share is the whole cycle, French, Spanish and Turkish use shorter words beside the share and in the tiles (Chris's
  answer 5, 2026-12-24; `docs/l10n`, for the native check), each on one line at 1060 x 640, so the cost card keeps ALL's
  height there; where a scoped model's cost leaves its share no room beside it (Turkish Fable's $41,02 in Gates at 1060 x
  640, which no word holds), Gates' sheet stands the share under the figure with no gap, on a line box of the figure's own
  size, outside English (Chris's answer 6), so that card keeps ALL's height too (and wherever a tab's share stands under its
  figure: in French, Spanish and Turkish at 1060 x 640 on 5H and FABLE it stands 8 px higher than before; no card moves).
  Where the share stands beside the figure, the tab's row keeps the figure's own line box (48 px, 44 in a short or narrow
  window), so the figure stands where ALL's does (the review of answer 6: it stood 2 px higher on every tab at 720 x 480
  and from about 1280 px wide, where the share and its words sit side by side). In English no card moves
  between tabs at 1200 x 780 or 1060 x 640 (Chris's answer 4, 2026-12-24: each card's note keeps the same line on every
  tab): the cost card's title and note and the cache and model mix cards' notes carry ALL's words for the same element
  (`data-room`, `allHeads`), which the structural sheet stands as a hidden line of no height under a note's own words (the
  note at least as wide as ALL's, its words at its end) and Dominion's sheet behind its wrapping cost title and note (a
  float whose own width counts for nothing, so they take ALL's lines; a little room shows under Fable's shorter title), and
  5H's English words are no longer than ALL's: "this block" (the app's word for this PC's 5-hour window) for "this cycle",
  and the cost card's note "5-hour block" (`overview.window.session`) where the session card says "5-hour window". Before,
  five looks moved at 1060 x 640 (5H's "this session" was longer than "this cycle", and 7D's and Fable's shorter words
  stood beside their titles where ALL's went under). A head that is taller with the row is as much
  taller when the first reading lands, before which the head has no row. At 720 x 480, one column, the cards may move
  between tabs (Chris, 2026-12-23).
- **Ids, not words (#90, part 3).** `app.js` decides nothing from English text on the page, and since #101 neither does
  `gates.js`, which re-cases nothing. Every card carries `data-card="<key>"`: `card({key, ...})` writes it, every card
  written out by hand (the Overview's, the Settings sections, Supporters) sets it itself, and a page part's `tagCard` sets
  its part key on the card it builds (`cost`, `value`, `by-model` ...). `gates.css` picks each card's icon by
  `[data-card="..."]`, never by `aria-label` (which keeps the title), and `tests/test_webui.py` pins every key's icon.
  A chip carries `data-tone` (`ok`, `warn`, `alert`, `acc` or `neutral`) from the status code it shows: the pace chip, the
  session and weekly verdicts (`SESSION_TONE`, `WEEKLY_TONE`), the burn velocity (`VELOCITY_TONE`) and the guard's OFF, ARMED and
  HOLDING. `gates.js` copies it to `data-g-tone`, and a value it does not know is `neutral`. `matchScoped` finds a scoped limit's
  pacing row by `kind`, `scope_model` and `scope_surface` (the dashboard's entries carry them, `state.json` does not), so two
  limits that share a label, or have no model, keep their own rows. The link's words are tables of catalog keys by status
  code (`LINK_WORDS`, and Gates' `GATES_LINK_WORDS`, #98; `STATUS` keeps only whether the link is up) and the age is built
  from `fmtAge` (`{n, unit}` for `ageWords`, with `AGE_UNIT` and `AGE_UNIT_IN_SENTENCE`), so no word is cut or
  lower-cased; the pipeline's LINK row takes the header's word through `linkLine` too (#99). Night City
  pairs a card across two renders by its `data-card`. The English on the page is unchanged; the one visible change is that the
  Settings "Data and plan" card now has its Gates icon.
- **Forecast.** A limit's forecast runs from now at the average rate so far (used / elapsed, `averageRateForecast`) to where
  it crosses 100 % (the end is marked "100% ~ <time>", the same moment as the card's "Limit reached") or to the reset when it
  stays below; the end label and the "Projected end" fact read the same value, so they cannot disagree. Scoped limits use the
  same function.
- Fonts are bundled under `webui/fonts/` (OFL) — no network requests at runtime.
- **Text is measured, not guessed.** Once a web font of the look has loaded, every chart is built again and one that comes
  out otherwise is replaced (`hydrateCharts(main, true)`, #108): one drawn before its font came had the stand-in font's
  widths. `charts.js` asks the page how wide a run of text is (a probe `<text>`
  element; answers are cached and `MonitorCharts.refresh()` clears them when the font or size changes), so a bar
  chart's label column and the value text beside its bar fit the real font of any theme. A label that does not
  fit is cut in the middle with an ellipsis (`fitLabel`), so folders that differ at the end still differ. Since #99 the
  calendar's weekday column (34 px), the matrix's row labels (40 px) and the line chart's y labels (44 px) take the width
  their widest label needs and 8 px, at least those fixed widths, which English's labels were all under (so English draws
  as before); the calendar legend's "more" word keeps its 70 px and 4 px to the edge, or moves the shades left for a
  longer one; and outside English (`FORMATS.english` false) a line chart draws its first and last x labels and leaves out
  any between that would overlap one drawn (its grid line stays), where English draws every one, as it always has. A bar
  chart's `whole` row (the page's own words: the tool mix's "N other built-in tools", which `app.js` marks whole outside
  English only, so English's is cut as it always was) widens the label column to fit it, so it is never cut, and a row's
  `name` (a model, a tool, an effort level) marks its label `translate="no"`. `charts.js`'s own words come from the catalog
  (`chart.*`, English's where the page's language has none, the literal on a page with none). Where such a word, or a
  row's label the page gives a `lang`, is not in the page's language, its `<text>` (the ring: its `<svg>`, whose only words
  are its name) carries `lang="<its language>"`, and `textWidth` measures it so marked, so a look's CSS capitals take its
  own language's rules (English's I, not Turkish's İ); English's page writes none. A builder's name (`chart.label.*`) and
  a row's `{label}: {value}` (`chart.row`) are fallbacks the pages never reach (every chart they draw passes its `label`,
  every row its `tip`), so they carry no mark: on the `<svg>` or the row's `<g>` it would cover the data inside.
- **Test hook.** With `window.__USAGE_MONITOR_TEST__` set before the script runs, `app.js` hands its helpers back
  (`__USAGE_MONITOR_TEST__.api`: `esc`, `fmtPct`, `paceOf`, `ratioCells`, `remainHTML`, `sessionsTable`, ...) and returns
  without starting the page. Nothing else sets it. `tests/webui_checks.js` loads `formats.js`, `charts.js` and `app.js`
  in a node `vm` context with a fake DOM and prints what they do as JSON; `tests/test_webui.py` asserts on it. Those
  tests start node, so they need `USAGE_MONITOR_UI_TESTS=1`, and `tests.yml` runs them (and `tests/test_motion.py` and
  `tests/test_english_left.py`) once more with it set. `tests/webui_formats.js` runs every formatter of the page
  (numbers, money, durations, clocks, dates, lists, the odometer, the rolling figures and the sentences and charts that
  hold a number) on a fixed grid with TZ=UTC and the page's clock still, `motion.js` behind `formats.js` with English's
  locale as on the page, and `test_webui.py` holds it to `tests/fixtures/webui_formats_english.json`, recorded from the
  page before #91 changed it (three amounts that round up to $1000.00 were added in #91's review, recorded from the
  same page): English never changes by a byte.
  `tests/webui_cldr.js` runs `formats.js` alone in every format tag of French, Spanish and Turkish over the grid
  `test_webui.py` gives it, with TZ=UTC, and prints node's ICU and CLDR versions with the result (V2, in Formats above).
- **Money.** Real money (the extra-usage Spend card) is shown in the account's own currency (`fmtMoney`, an
  `Intl.NumberFormat` with the ISO code the usage API reports; USD where it reports none), through `formats.js`: US
  dollars are the plain `$` in French, Spanish and Turkish, and another currency is written with its code there
  (`5,96 CAD`), as the alerts write it. API-equivalent cost stays dollars. `/api/state.plan` carries the detected plan and price only: `plan_price_override` is a setting,
  applied where a price is used (the reports, and `effectivePlanPrice()` in the page), so setting or clearing it
  never rewrites state. The hint beside the override names the detected plan and price, and `syncHints` keeps it
  to the latest state: loaded on `#settings` the page is drawn before the first state, and a first sign-in or a new
  plan changes the plan under a page that is open. It writes only when the words change.
- **The plan multiple** is a row of cells of one plan-month each. Past 24 months a cell stands for N months
  (`ratioScale`) and its caption and aria-label say so ("1 cell = 5 months of Pro plan").
- **Time remaining.** Every limit card carries `.nm-remain` (`--r` the share of the window left, `.l` the label,
  `.v` the time), hidden by the page's own stylesheet. Night City's Edgerun draws it in place of the two reset
  facts, its two texts painted from one hard-stop gradient so they read over the fill and the track alike.
- **Window sizes.** From 1100 px wide each theme caps the overview grid (`.nm-grid { max-height }`, about a
  sixth more than the default window gives it), so a maximised window's extra height stays page and the cards
  keep their height. Night City shows its navigation decoration only where it fits the column (the reticle from
  720 px of window height; the code matrix from 735 px with two rows, in full from 786 px). Nostromo drops the
  caption after the title at 800 px and below and the data age below 704 px (it then stands at the end of the tabs, #158),
  so REFRESH stays on screen. A sidebar taller than the
  window scrolls up and down, never sideways: `night_city`'s tabs (186 px) narrow to 177 px while its 10 px scrollbar
  shows, so the hover jitter's 3 px step stays inside, their right padding then 10 px rather than 16 so English's
  longest words keep about 6 px, and its sidebar clips sideways (`overflow: hidden auto`, #124).

## Motion

The dashboard's motion layer is one shared engine and a look per theme (Starbase has one per variant). It is optional: without `motion.js` and the
theme's script the page is complete and still, and every piece of it can be absent. What moves is CSS (transform, opacity,
clip-path and a registered custom property, `@property --t`; filter, shadow and colour only on small things); the scripts decide
when, and draw the characters of a figure that types, decodes or rolls in.

| File | What it is |
|---|---|
| `webui/motion.js` | The engine, `window.USAGE_MONITOR_FX`: one `requestAnimationFrame` loop for every character-level job (`typer`, `decoder`, `roller`), ghost text, the pending and arrival watcher, `FX.director(cfg)`, the boot curtain (and the window's own drawing it holds for a look in `PLATED`) and the reduced-motion listener |
| `webui/motion.css` | What every theme shares: the ghost text, the typing cursor, `@property --t`, `.fx-land`, the boot curtain and the reduced-motion guard. It holds no colour and no timing |
| `webui/themes/<id>.motion.css` | The theme's look: entrance, hover, placeholders, arrival and boot. Every rule is scoped by `html[data-theme="<id>"]`, colours come only from the theme's tokens |
| `webui/themes/<id>.js` | The theme's director: registers `window.USAGE_MONITOR_THEME_FX[id] = { start, enter, cancel, arrive }` and plays the boot (Overseer's also `pending`, which `motion.js` asks on a switch to it: is its opening still to come) |

**Hooks (`app.js` calls them; the header comment of `app.js` is the contract).** `start()` runs once the theme's script has
loaded and again whenever the theme is applied. `enter(main, page)`: the page just drawn into `#main` is due its entrance (a
tab, a link, back or forward, the dashboard starting, a theme change; not a refresh, a variant change or a card filled in
place). It is called once the theme's stylesheet and script are in and the window is shown, and never waits for a report.
`cancel(main)`: finish what plays, at the final state, before another page or theme replaces the page and when `reduce_motion`
turns on (not when a card is filled in place). `arrive(card, info)`: a card's numbers arrived or changed in place; `info` is
`{ page, card, first, from, to, fresh, entering, reduced }` (`from` and `to` are the card's `data-state` before and after).
For code that is not a theme script, `mon:card-data` bubbles from the card with the same `info` and `mon:page-rendered` fires
on `#main` with `{ page, opened, reduced, updated, added }` (the card keys). With `reduce_motion` or `prefers-reduced-motion`
`enter` and `arrive` are never called (`cancel` still is, since it only finishes what was playing), and the files add no
animation of their own. `playEnterIfDue` also knows which entrance opens the dashboard: the first it decides (counted even
when reduced motion plays none, so a later page switch never is), or one it hands `enter` while an opening is up
(`FX.boot.active`), which the engine parks until the hand-over. With that entrance Overseer's header needles rise (#127): at
once, or at `mon:boot-done` for a parked one, which the engine dispatches in the task that releases it (`watchOverseerRise`,
which `init` adds; reduced motion and the look are asked again there).

**Classes and marks.** On `#main`: `fx-run` (the theme's entrance is playing; the theme sets and clears it, and every entrance
rule in `#main` hangs on it and fills `backwards`, so removing it leaves exactly the markup `app.js` wrote) and `fx-quiet` (the
page was just redrawn and the pointer has not moved since: one-shot hover animations wait, and a hover transition is taken
away, never the hover look itself; `app.js` and the engine both set it and both clear it on the first pointer or wheel
movement). On each of Overseer's header gauges that has a needle, outside `#main`: `fx-rise` (#127, the needle's rise with the
entrance that opens the dashboard; `app.js` sets it as that entrance starts and a 440 ms timer takes it off, never
`animationend`; the rise fills `backwards` and names no end, so removing the mark leaves the needle at its reading) and
`fx-redraw` (#148: `app.js` toggles it each time the gauge's needle ends a move or has it cancelled, and `overseer.css` gives it a
shadow of no size and no colour, so the gauge's whole box is drawn again; its presence means nothing, only its change). On
`#screen` while Overseer's opening plays: `ov-wait` (#81: DATA HEALTH, and the knob group where the access panel reaches it,
wait undrawn under the panel, and the page on the main screen, the menu and `#main`, under the big screen; `overseer.js` takes
it off in the frame that adds the overlay's `is-leave`, or with the overlay); and before it, while the curtain is up, `ov-case-in` (#81's review: the case is in, its colour keys drawn,
every picture of the case but the access screen's collar decoded and no font loading, so the curtain may show it; `overseer.js` takes it off as the overlay takes the curtain away), and before that `fx-plate-in` (#81's second recheck: under the curtain of a look in `motion.js`'s `PLATED`, every picture of the window's own drawing, Overseer's bare plate, has come, so its motion sheet may draw it, whole; `motion.js` sets it, and takes it off when a curtain goes up). On a slot: `data-pending` (read by the engine, written by `app.js`; a running update whose size is not known yet is a pending bar
too, #58, so each theme draws its placeholder bar there and its arrival when the size comes, and nothing else of the update's
block moves; in the update banner too, #114, where the bar belongs to no card and the engine names its owner `page`; Gates'
and Night City's motion sheets hold that placeholder still under `.nm-uprog.is-warn`, while the download stalls), `data-fx-pend="num | text | bar | rail | chart"` (written by the engine for the themes' CSS), `.fx-land` (a bar, rail or chart whose data just arrived plays its fill from its own start, with
no page stagger; in Starbase and Overseer an arriving figure wears it too, and in Overseer a card's number that changed in
place, #129), and `data-fx` / `data-fx-d` (a figure whose characters the script draws: the ghost text). The orders the CSS
reads are custom properties the engine writes (`--fx-i` a card's order, clamped to 8 so a long page ends inside its budget,
`--fx-k` a cell's order in its bar, `--fx-c`, `--fx-p`, `--fx-d`, `--fx-r` for chart columns, pips, dots and rows, `--fx-cn` a
heat map's column count (one write on the map's svg, from the `data-cols` attribute `charts.js` puts there; no write on its cells),
`--gk-d` and `--gk-l` Gates' bar timing).

**Hover, once per entry.** A hover effect moves what the pointer is on (Night City's glitch jitters the card 2 px and its tear
clips slits out of it, Nostromo's settle moves it 1 px, Gates lifts a card 2 px and nudges a menu link), so one bound to `:hover`
alone cuts its own ground away: a pointer resting at the edge of a card, or on a slit, is off the card as soon as it moves,
`:hover` goes, the card comes back, `:hover` returns and the effect starts again, for as long as the pointer rests there (Night
City's glitch played about 30 times a second on a fill bar by the edge of the "Cache and thinking" card). So the effects hang on
two attributes that `motion.js` sets from the pointer's entries, and the animated ones never on `:hover`:

- `data-fx-play` (the one-shots: Night City's jitter, tear, fringe and nav, Nostromo's settle) is set on a target's `pointerenter`
  and taken off 320 ms later (`PLAY_MS`; the longest one-shot is 200 ms). The target is armed again 400 ms after the pointer
  really left it (`REARM_MS`), so one entry plays once, whatever the effect does to the target's own hit area while it plays.
  It is not set while the page is entering (`fx-run`) or was redrawn under a resting pointer (`fx-quiet`), under reduced motion,
  in a hidden page, or for a touch.
- `data-fx-hot` (the persistent looks: Gates' lift, Nostromo's brightness, glow and menu nudge) is set on `pointerenter` and kept
  while the target moves under a pointer that has not: a `pointerleave` within 4 px of where the target is now (`HOLD_SLOP`) is
  the target moving, not the pointer leaving. It is cleared when the pointer is really away (a later `pointermove` finds it more
  than 4 px off, or the leave itself was far), when the pointer leaves the window, when the window loses focus and when the page
  is hidden. The rules read it besides `:hover`, which still answers at once and puts the look back on a card a refresh redrew.

The targets are `.nm-card`, `.nm-stat`, `.nm-menu a`, `.nm-refresh`, `.nm-sw button` and `.nm-btn` (`HOVER_TARGETS`). The
listeners are capturing ones on the `document`, because `pointerenter` does not bubble, which is the point: a bar coming under the
pointer inside a card is not a new entry of the card (a `mouseover` would be). A theme that adds a hover effect hangs it on one
of the two attributes and adds any new kind of target to `HOVER_TARGETS`; `tests/test_motion.py` fails a `:hover` rule that
animates, moves or clips its target on its own, and a rule that names a target `HOVER_TARGETS` lacks. `app.js` keeps both
attributes (`patchShell` leaves every `data-fx*` attribute alone) when it patches a card in place. The hover marks do not change
what the native widgets do: their pointer response is a handful of prepared frames played on a timer, and every frame covers (by
one 255th, invisibly) whatever the normal frame covered, so a frame never lets the pointer through and cannot end its own hover
(see `ui/widgets.py`).

**Engine rules.** The real text of a figure is never changed while it is drawn: a decoded or rolling figure is drawn by its
`::after` from `data-fx` while the real text sits transparent, so the theme scripts that watch the page for text see nothing
happen and a screen reader reads the final figure. A frame only writes (a text node, an attribute, a class) and every read is
batched before the writes; layouts run about one per frame. The state of a ghost figure is an attribute, never a class (Night
City keys its figures by `className`). Arrival is detected by a microtask observer, before the browser paints the markup that
was just written, with `app.js`'s `arrive` as a second trigger; an arrival plays once (600 ms dedupe). Loops run only while a
slot is pending: after the data lands there are no DOM writes and no layer loops, and none while the window is hidden. A figure
that changes value without having been pending first is not animated by the engine (it just changes); where a look moves one
anyway, the look does it on its own, as Overseer's header needles turn to a new reading (#127: `app.js` changes the gauge's
turn in place and the look's sheet moves it) and its cards' numbers fade in (#129: `app.js` marks a changed figure
`data-fresh` and calls the look's `arrive`, and `overseer.js` marks the numbers among them `.fx-land`).

**Boots.** Each theme has a boot, played once per browser session (`sessionStorage` flags `nm-boot-session`, `nc-boot-session`,
`g-boot-session`, `sb-boot-session`, `ov-boot-session`, always inside `try`) and never under reduced motion; a click, Esc, Enter
or Space skips it. While a boot is due and the theme's script has not taken over, `html[data-fx-boot]` hides the dashboard
(`.nm-content`) so it never flashes before the overlay (the curtain also lifts after 3.5 s whatever happens), and the entrance
parks until the overlay starts to leave (`FX.boot.begin()`, `end()`), so it plays at the hand-over, as the overlay leaves.
A script that holds its overlay back a moment, `ms` at most, parks it the same way with `FX.boot.hold(ms)`, which leaves a
curtain that is up where it is (#81's review: Overseer waits for its case) and moves its failsafe to `ms` and a second
(`HOLD_SLACK`) from then if that is later, never sooner (#81's recheck: a wait that began late, the first state about 3 s slow,
lost its curtain to the 3.5 s failsafe, and the dashboard showed for a moment before the opening covered it). Overseer's
curtain is its own (#81): its opening plays on the dashboard's case, so with `overseer.css` in (its `--ov-curtain`) and the
case in (`#screen.ov-case-in`: until then the shared curtain holds, so the case is never shown while the page is still filling
it in) the curtain shows that case dark, every
screen covered and the LINK lamp out, the page and the readings undrawn and DATA HEALTH (and the knob group where the panel
will reach it) waiting, nothing under the pointer, and the opening's first frame adds only its panel; a page whose sheet
failed (#82's rescue puts Nostromo's in its place) keeps the shared curtain, which hides the whole page. Before the console
the window holds its own drawing too (#81's second recheck: the shared curtain hides only `.nm-content`, and with slow files
the bare plate, `#screen`'s own `::before` and `::after`, filled in under it over 7 to 12 frames): for a look in `PLATED`
(Overseer) `motion.js` asks, at the curtain's first frame with the look's own sheet in, for every picture those two draw (45),
once each, and marks `#screen` `fx-plate-in` once all have come (loaded, or failed, which holds nothing; or decoded); the
look's motion sheet keeps the window dark (the case's hollow; the variant's background with another sheet in its place) and
everything in it undrawn until then, or until `ov-case-in`. So the plate comes in whole: the window stays dark until the
plate's last picture is in, a frame or two (about 0.03 s) longer than when the plate filled in as its pictures came, then
shows the whole plate. Not decode() alone: it settles only after the compositor's next frames, which held a plate that had
come for two frames more. Other looks' curtains hold nothing of the kind. A switch to a look in `PLATED` whose opening is due
raises its curtain too (#81, Chris's answer 3 of 2026-12-24: a switch into Overseer showed the look's sheet with no case,
then the page in its case, until the opening covered it): `motion.js` watches `data-theme` and, in the microtask of the
switch, before any frame draws the look, puts the curtain up with its 3.5 s failsafe and holds the plate, but only while the
look's opening is still to come: its script is not loaded yet (`app.js` adds it with the switch, and it takes the curtain
over as on a first open), or the script says so (Overseer's `pending()`: its one check of the page load not made, or its wait
for the case on). That the script is loaded does not say it has decided (#81's review of answer 3): one that came while
another look was shown was never started, and on the switch back `app.js` starts it in the switch's own task, before
`motion.js` hears of the switch, so its wait was on with nothing over the page. Until the look's own sheet is in, the window
is the variant's background; then it holds as on a first open. A theme change, reduce motion or the sheet failing ends that
curtain at once if the look's script has come (it ends its wait); before that, as on a first open, the curtain stays until
the script comes and makes its first check, which sets the flag (reduced motion, a failed sheet) and takes the curtain away,
or until its failsafe if it never comes. A switch away while that curtain is up takes it away at once; the same look written
again is no switch, and no other look's curtain is raised or taken down there.
Their words are the catalog's since #101 ("Languages", the looks' own words), with the same timings in every language:
`nostromo` types its log in 135 steps at most, `night_city` decodes by share, not length. Once no opening is up, motion.js
dispatches `mon:boot-done` on the document: in `end()`, right after it releases the parked entrance, and in `release()` when
no overlay is active, never in `begin()` (#115: the language prompt waits for it and for the overlay to go; #127: Overseer's
needles rise at it when their entrance was parked). `FX.boot.forget()` removes every flag (each inside `try`), so a reload in
place plays the opening again. A new look's opening must use `FX.boot` so the event fires.

| | Nostromo: a CRT terminal that prints the page | Night City: a HUD that jacks in | Gates: Windows 11 Fluent | Starbase: a starship's consoles, one per variant (more below) | Overseer: a calm instrument case, alike in all five colours (more below) |
|---|---|---|---|---|---|
| Entrance | cards flicker on under a phosphor line (about 1.1 s, card *i* at 40 + 55 *i* ms), figures typed behind a block cursor, pips light cell by cell | cards tear on under a cyan scan line (about 0.9 s, 40 + 45 *i* ms), figures decode and lock left to right, RAM cells fill with a colour split that snaps clean | cards fade and rise 8 px (about 0.8 s, 30 + 30 *i* ms), figures roll up, bars fill on the decelerate curve, rails grow | each variant its own, card *i* at 30 + 30 *i* ms and all done by 1 s: Federation's cards fade in and light their segments, Empire's switch on in hard steps, Republic's are drawn on along their slant, Dominion's open from the spine; no figure types or rolls | the page head and every card fade in together (300 ms), bars fill once from the left (300 ms), and with the entrance that opens the dashboard the header's needles rise from 0; no figure types or rolls |
| Placeholder | scanline block and blinking block cursor, unlit pips, "AWAITING DATA" on a chart | glyph noise at about 12 frames a second (only while shown), a scanning track on a bar, "SYNCING" on a chart | Fluent shimmer skeleton | held still, in the variant's `track` | held still, in the variant's `track` |
| Arrival | typing and pips as in the entrance | decode and fill as in the entrance | roll and fill as in the entrance | bars, rails and charts fill as in the entrance; a figure wears `.fx-land` for 190 ms, which Federation and Republic fade in | bars and heat maps fill as in the entrance; a figure wears `.fx-land` for 190 ms and fades in over 150, and so does a card's number that changes in place |
| Hover (only where a pointer can hover) | the card brightens (a persistent look) and settles once (200 ms) | the card jitters and tears once (190 ms), figures and titles get a colour fringe | the card lifts 2 px on a spring (a persistent look) | the part each variant lights brightens (a persistent look that moves nothing) | a screen's lines and a tab's word brighten one step (a persistent look that moves nothing); the metal stays as it is |
| Boot | the typed boot log, then the tube collapses (3.65 s with its 700 ms collapse) | jack-in: a breach-protocol panel, a log that resolves, the RAM filling, one RGB split, "access granted" (2.04 s and a 240 ms collapse) | a Windows 11 loading screen: a Mica-like surface from the theme tokens (dark and light), the app glyph, the name, five orbiting dots and "Getting your usage ready" (1.35 s and a 333 ms leave), crossfading into the page | the header's gauge glyph flies in over a starfield and snaps away in one flash (gone at 1.9 s), one opening for all four in the variant's colours | the terminal hack, on the dashboard's own dark case: a memory dump on the main screen, three guesses at an access code on a small one and four lamps that count the tries (hand-over at 2.15 s, gone at 2.49 s) |

**Starbase (#68)** (`starbase.js`, `starbase.motion.css`) moves each variant its own way (the style guide's 7.2), card *i*
at 30 + 30 *i* ms: Federation's cards fade in and a bar's segments light 24 ms apart; Empire's cards and cells switch on in
hard steps; Republic draws each card on from its left edge along its slant (its keystone `clip-path`, 600 ms) and lights its
keys left to right; Dominion shows each screen in two hard steps with its spine, then opens it from the axis (240 ms), and a
gauge grows out of the spine both ways. Republic ends by 1000 ms and the others by 940, so `total` is 1000 (measured on every
page: 870 ms at most). No figure types or rolls: an arriving figure wears `.fx-land` for 190 ms, which Federation and
Republic fade in over 150 ms. Placeholders hold still, in the variant's `track`. The hover is a held look that moves nothing:
the part each variant lights brightens (Federation's header bar, Empire's red band, Republic's outer outline, Dominion's
spine and inner rail).

Its opening (`ST` in `starbase.js`; `.sb-boot`, `.sb-b-*` and `sbx-*` in the sheet): the app's gauge glyph flies in over
a starfield, glows, stretches into a streak and snaps away in one flash (1240 to 1400 ms); the hand-over at 1560 ms, a 300 ms
fade, gone at 1900. What flies is the page's own glyph (`.nm-brand svg`, cloned as Gates clones it, so it never drifts from the
markup; Starbase's header hides it in every variant, so the opening is the only place it shows): one copy in `accent` and a lit copy in `text_bright` that fades in as it glows. A variant changes only
its colours.
A skip takes the streak and the flash away first, so it never sets off a flash, and each part's own style is where its
animation ends, so reduced motion cutting the animations leaves only still stars. The curtain is painted in `surface`, so
Dominion's wall never shows first.

**Overseer (#81)** (`overseer.js`, `overseer.motion.css`) is calm, the same in all five colours (the style guide's 7): the
page head and the cards fade in together over 300 ms (`c0` and `step` 0), each bar fills once from the left over 300 ms (the
engine's `barMs` timing, the cells wiped as the decelerate curve passes them), a stacked bar grows from the left, and nothing
moves after that but a header needle on a new reading, a number that changes in place and History's comparison when it
turns; `total` is 400 for the heat maps' wipe. An arriving figure fades in over 150 ms. The hover is a held look on the
screens only: a card's outline and its head's rule and tick step from `border_dim` to `border`, a tab's word to `text_bright`
and its number one step up (to `text`, or to `text_bright` in the four colours where the two are one), in two steps over
120 ms; a page redrawn under a resting pointer (`fx-quiet`) shows the look with no transition; the grey metal (the case, the
keys, the knob) has no motion rule (a key's face keeps frame.css's own `brightness(1.12)`).

A number that changes in place (#129; the guide's 7: "a change in value fades the number over 150 ms") fades in as an arriving
figure does: the new number comes up from nothing over 150 ms, ease-out, with no fade-out of the old one first, which would
hold a number the data no longer says. When `app.js` fills a card in place it marks each figure whose text changed
`data-fresh` and calls the look's `arrive(card, info)`; Overseer's hook (`arrived` in `overseer.js`) hands the card to the
engine first (`FX.noticeCard`, so a placeholder that got its figure still lands as above) and then puts `.fx-land` on each
fresh number of its list, `NUMBERS`, for `LAND_MS` (190 ms), owned by `#main`, so the entrance's `cancel(main)` (a page switch,
a theme change) ends it at once. `NUMBERS` is the figures an arrival fades, the engine's number slots, but History's
comparison: a card's big figure (`.nm-big`), a stat tile's (`.nm-stat-v`), a mix row's value (`.nm-mrow .v`) and a key-value
grid's value (`.nm-kv-grid .nm-kv b`), on the pages `app.js` fills as cards (Overview, Limits, Cost & value, Efficiency,
History). Efficiency's pipeline card fades none of them while the monitor reads its transcripts (Chris, 2026-12-24): a
backfill changes its counts at every 2 s poll, so `app.js` marks the card `data-ingesting` while `state.ingest.running`, and
the hook leaves a card with that mark alone (an arrival in it still lands); once the reading is done its changed numbers fade
as the others do. History's comparison is not filled in place: it turns to the next one every 8 s on a timer
(`updateCompare`, outside the cards' fill), drawn anew as `.nm-cmp-body.is-in` (no `is-in` under reduced motion), and
`overseer.motion.css` fades it in over the same 150 ms from nothing when it does (Chris, 2026-12-24), as the shipped looks'
sheets fade theirs in (over 550 ms in Nostromo and Night City, 350 in Gates). What an arrival lets just appear (a line
of words, a table cell) changes at once, and so do the header (its age ticks every second; its needles turn, below), the
sidebar, Settings and About (forms the page keeps in step by hand), the odometer's digits (they roll in every look) and the
bars. A number that shows what it showed is not marked `data-fresh` and does not fade; nor does anything under reduced
motion (`app.js` calls no `arrive` then), in a hidden page or once another look has the page. The widget's figures change at
once, as every widget reading does.

The header's three needles (#127) move twice, and only on the dashboard (the widget's PEAK needle jumps, as every widget
reading does: Chris, 2026-12-22). A new reading turns a needle there over 240 ms, ease-out, whatever the distance: `app.js`
changes its gauge's `--ov-a` in place and `overseer.motion.css` gives the turn a transition (`overseer.css` holds the turn
itself, about the hub at 32, 28). The needle takes the reading as `--ov-n`, its own angle, which `overseer.css` registers as an
`<angle>` (`@property`), and the transition and the rise move that angle, never the transform (#148): a transform that moves
is the compositor's, and while one ran the page drew everything painted after the needle (the next gauges' collars, LINK's
and DATA AGE's words) on a layer of its own, otherwise rounded, then put it back (at 125 % display scaling 1,867 px of the case
round the gauges changed, by up to 61 levels; at every scale the words lost their subpixel edges). An angle that moves is the
page's own and draws only the needle again. But it draws again only the part of the screen the needle passes, and at 100 %
what it drew while the needle moved kept a faint seam and brighter tick edges once the needle stopped (after the rise 30 px of
two screens, after a turn 107 px of three, by up to 36 levels), until something else drew the gauge. So the end of each move,
or its cancel, toggles `fx-redraw` on the needle's gauge (`app.js`'s `watchOverseerNeedles`, one document listener each for
`transitionend`, `transitioncancel`, `animationend` and `animationcancel`), whose shadow of no size and no colour has the whole
box drawn again, as it is at rest. `tests/browser/needle_probe.js` (Playwright for node, `NODE_PATH` as for the other
probes, not part of pytest) holds it at 100, 125, 150 and 175 % in Boy and Pip: frames of the rise and of a turn, each held in
flight, against the frame at rest, nothing outside the gauges' screens more than 8 levels apart; each frame at rest against the
same page once its gauges are drawn afresh, nothing anywhere more than 3 levels apart; the timing; and under reduced
motion no move. An angle interpolates along the dial, so a needle travels along it and never across the gap at its foot. A rewritten row (every needle in it, even one whose reading changed in the same poll), a
first reading that comes after the entrance and a theme switch into the look whose opening was seen stand each needle at its
reading; a window shown again sweeps from the reading it last showed, as polling stops while the window is hidden. And the
entrance that opens the dashboard (the first the page plays, or the one an opening hands over to; see "Hooks") raises each
needle that has a reading from 0 over the entrance's 300 ms, ease-out, so the needles, the bars and the cards land together:
`app.js` marks the gauge `.fx-rise` for 440 ms (a timer, never `animationend`) and `ovx-rise` names only its start,
`--ov-n: -135deg`, so it ends on the needle's own turn and nothing ever holds a needle at 0. When the opening plays, the
needles rise at its hand-over, under the fading overlay. A reading that changes while its needle rises turns it when the mark
goes. A page switch, a later redraw and reduced motion raise nothing; under reduced motion the guards take both moves away and
the needle jumps to its reading.

Its opening is the terminal hack (`OH`, `HACK` and `LOG` in `overseer.js`; `.ov-boot`, `.ov-b-*`, `.ov-h*`, `.ov-r*`, `.ov-c*`
and `ovx-on`/`ovx-out` in the sheet), option B of #84 as Chris approved it on 2026-12-23. It plays on the dashboard's own case,
measured on the page laid out under the curtain (the mockup grid when there is no layout), and draws no metal of its own. It
goes up only once that case is in (#81's review: in the app the colour keys come with the themes list after the first state,
the look's fonts with its sheet, and the access screen's collar was asked for only once the overlay was built, so each came
in under a playing opening): `overseer.js` looks every 50 ms, 600 ms at most, until its sheet is in, the colour keys are
drawn and no font is loading (`caseIn()`), every key's pictures the sheet names on `:root` are decoded (`keysIn()`: each
key's ring, face and pressed face, REFRESH's and the five colours', asked for at the first look with the sheet in; #81's
recheck: asked for only once the themes list drew the buttons, they came a frame or more after them, so the curtain showed
the keys as bare words for a frame), every other picture of the case named there is too (`partsIn()`: the plate, its edges
and screws, the screens' collars, the knob, the lamp and the wear, asked for at the same look; #81's second recheck: they
were trusted to come first, as the sheet asks for them as soon as it applies, and with them slow the opening went up over a
bare window and the whole case filled in under it; the curtain then shows the case, `ov-case-in`), and the collar's picture
and the screens' grain (`--ov-grain`, which the sheet names on `:root` as it names the case's pictures; the curtain keeps every
screen dark, so only the overlay waits for it) are decoded (`collarIn()`, `grainIn()`), the entrance parked meanwhile and the
curtain kept up past the 600 ms (`FX.boot.hold(600)`); a
page with no layout waits for none of it. The
dashboard's small screens are covered dark (`.ov-c-scr`, 4 px inside each element's box, inside the 1 px each collar's
picture laps onto its glass, which stays the collar's: the header's gauges, LINK, DATA AGE and, from the hand-over, the DATA
HEALTH cells) and the LINK lamp's lens is out (`.ov-c-lens`); the covers are the overlay's, so they go with its fade and the
instruments come on as the page enters, and a font that comes in while they are up places them again from the page as it is
then (`document.fonts`' `loadingdone`). The big screen stands on the main screen's box (`.ov-b-big`, drawn from 1 px inside
its padding box, `clip-path`, so the main collar's lap stays the dashboard's own), its glass drawn by the main screen's own
rule in `overseer.css`, and powers on to a one-line head and a seeded
dump: three columns from `C1A0`, `7E40` and `3B10` (+0x10 a row), 16 characters of junk a row from 30 symbols (no letter, no
digit, no `|`), 20 rows where the big screen is 550 px tall or more and 12 below, and eleven words in their slots, each with a
space either side. The access panel (`.ov-b-band`) stands in DATA HEALTH's box (`#health`; in a window with no DATA HEALTH,
1000 px wide or less, the same place under the big screen): the prompt printed on the metal as the small screen's label
(`.nm-lbl.ov-b-ask`), a 360 x 58 small screen in a collar of the case's (the frame's `access` part, `--os-access`) and TRIES
printed above four of the case's lamps (`.os-lamp`), whose lenses light in `ok` whatever the link says (the one exception to
the lamp-colour rule: they count tries). While it plays `#screen` carries `ov-wait`, under which the sheet keeps DATA HEALTH
undrawn, and the knob group (`.nm-phos`) too in a page narrower than 1183 px: the fourth lamp's ring meets the knob's at
1175 px, and Chris chose (2026-12-24) to let the knob group wait 8 px further, the lamps' own ring spacing, so the knob's ring
never stands nearer the fourth lamp's than the lamps' rings stand to each other; the curtain hides it by the same query. The
page on the main screen (the menu and `#main`) waits undrawn too, as under the curtain: where the screen cuts it at its edge it
lies on the 1 px the collar laps onto the glass, which the big screen leaves to the case, and it changed there as the readings
came in (#81's review). The head types from 200 ms at 3.5 ms a step (faster when a language's head would not end by 900 ms);
guesses at 900, 1200 and 1500 ms, each picked with a thin box in `text`; a miss logs one line (`page.overseer.boot.miss`: the
word, DENIED and its letters in place, worked out by `inPlace()`) and puts out the rightmost lit lamp; the code's line (`hit`,
CODE ACCEPTED) takes the input line's place. At 2150 ms the hand-over, in one frame: the flag set, `ov-wait` off (DATA HEALTH
and the knob group back), the panel and the big screen's dark hidden, and the overlay fades over 300 ms with the page's entrance
under it; it is gone at 2490 (and at 2990 whatever happens). Its keyframes animate opacity only, no rule of the opening moves,
filters or shades the metal, and its one cursor never blinks. The words are the nine `page.overseer.boot.*` keys, stored in
capitals and never cased; a list that breaks the puzzle's rules (`listFits`) gives way to English's, read through
`USAGE_MONITOR_WORDS.english` and marked `lang="en"`. Where the app's window makes the big screen shorter than the guide's
smallest, its lines close up once, before anything shows, until every row fits, but never past the type's own block (the pick's
box): a screen too short for the 16 px type's lines takes the 12 px type first (`.is-small`), as a window 900 px wide or less
does. On a switch to Overseer the same wait holds the hack for `overseer.css` (the screens measured where Overseer puts them)
and the look's fonts, and the entrance waits with it, so it plays under the hand-over; it waits under the curtain `motion.js`
raised with the switch, so the window holds as on a first open (dark, the bare plate, the dark console) and never shows the
page in the look before its opening. A resize during the wait does not end it, on a switch as on a first open: nothing is
measured until the overlay is built, and the console is the sheets' alone. A click, Esc, Enter or Space skips to the
hand-over; a resize, a theme change, reduce motion or the failsafe takes it all away at once (the covers and the panel were
measured in the old layout). It never plays once #82's rescue has put Nostromo's sheet in `overseer.css`'s place (`sheetLost()`:
the theme's link names another sheet): the flag is set and the page shows, as under reduced motion.
`tests/fixtures/page_words_english_boots_b.json` holds its English (its words are new, so the boots record of #101 cannot), made
once by `tests/page_words.js --record-boots-b` from the code that built option B; it took the place of the first build's record,
which retired with that build's words. `tests/browser/opening_probe.js` (Playwright for node, `NODE_PATH` as for the other
probes, not part of pytest; `--port`, `--variants`, `--sizes`, `--cases`, `--runs`, `--away-after`, `--shots`, `--out`,
`CHROMIUM_PATH`) plays it on the page's own clock, which the tests and the frame captures do not: a first open with the themes
list, every font and the collar each answered 250 ms late, one with the keys' pictures answered 450 ms late, one with the rest of
the case's pictures answered 450 ms late (past half the wait), one with nothing held back, a switch from Nostromo on Settings, and
that switch with `overseer.js` held back until the probe has seen Nostromo chosen again, and Overseer chosen once more after it
has come (#81's review of Chris's answer 3: the way back raised no curtain). That script waits for the probe, not for a time: held
a fixed 400 ms, it came while Overseer was still shown when a loaded machine took longer over the steps before the switch away,
and its opening played on the first visit; the page records the look on `<html>` as the script comes (its load event), and the
case fails at once, naming its premise, when that is not Nostromo or an opening went up before the way back. It fails a frame with
the look on `<html>` and no curtain before the
opening (on a switch, from the switch on), an overlay that goes in before the keys are drawn, while a font loads or before the
collar has come, or with the page in another colour than the run's (`data-variant` and the key pressed: on a switch, the one the
theme file marks the default, #132); a picture of the case, the screens' grain or a font asked for before the overlay that comes
after it (their resource timing), so whatever the opening's first painted frame shows of them is all there; a curtain that shows
the case before it is in (its keys, its fonts, its gauges, and in each frame every picture of the case but the collar, by their
resource timing: #81's second recheck found the probe blind to keys shown bare under the curtain), or that draws the bare plate
(`#screen`'s own `::before` or `::after`) before every picture of it has come, or one of the two without the other (it read only
`::before`, so a hold that left `::after` drawn passed); a pixel of the
case that changes while it plays; and a cover, the big screen or the panel more than 0.5 px off its place at 2.10 s. It films
the opening twice, as no one film has every frame at full size: a CDP screencast at full size, which skips frames while the last
one is unacknowledged, so its first frame of the opening comes 25 to 150 ms in (there a pixel outside the screens' glass, the
lamps' lenses and the anti-aliased rim of the case's rounded corners may not change from that frame to 2.10 s; Chromium draws
that rim a few levels apart from one raster of the case's layer to the next, and one px of it at the window's top failed nearly
half the switches), and Chromium's trace screenshots, one for every frame the compositor draws from the opening's first, at
about 0.42 of the size in JPEG (there the case less the boxes that change while it plays, each grown 16 px for JPEG's blocks,
may not change). #81's recheck found the first 25 to 150 ms unseen: the keys' faces came in there.

In every theme a heat map comes in as one unit, wiped on from the left a column at a time (4 ms a column, at most 400 ms, from
`--fx-cn`): one `clip-path` animation on the map's svg, in steps in Nostromo, Night City, Starbase and Overseer and on the decelerate curve with a
fade in Gates. It used to be one animation a cell (about 540 for a year of days, each with its own timeline and style write),
which left History at 46 to 59 of 90 frames in its first 1.5 s at a 4x CPU slowdown, and gave Gates two 50 ms long tasks at full
speed; one wipe keeps 77 to 83 frames and starts no long task at full speed. Gates uses Fluent's durations (167, 250 and 333 ms) with its decelerate curve `cubic-bezier(0.1, 0.9, 0.2, 1)`, its accelerate
curve `cubic-bezier(0.7, 0, 1, 0.5)` and a damped spring written as a CSS `linear()` easing (browsers without `linear()` get a
bezier). Nostromo and Night City move in steps, never in curves. A persistent hover look keeps its look through a data refresh
(`fx-quiet` only removes its transition); a one-shot hover animation never replays because of a refresh: the card that an update
redrew under a resting pointer is not entered again (the pointer is already on it), and the pointer moving afterwards is not an
entry either.

**Reduced motion.** Everything checks `data-reduce-motion="1"` on `<html>` (the `reduce_motion` setting) and
`prefers-reduced-motion` (which WebView2 takes from Windows' animation setting). `app.js` announces only the setting, so
`motion.js` also listens to the OS preference (`FX.onReduced`): when either turns on in the middle of an entrance or a boot, the
entrance, the boot overlay and the noise end within 0.5 s at their final state. Placeholders are static ones, no hover
animation starts, and `html[data-reduce-motion="1"]` and `@media (prefers-reduced-motion: reduce)` switch off any animation and
transition in `motion.css` (each theme's base sheet repeats the two rules). That leaves a plain move jumping instead of easing,
so a rule on a pointer state (`:hover`, `:active`, `:focus`, `:focus-visible`, `:focus-within`, `[data-fx-hot]`, `[data-fx-play]`)
that moves or resizes anything (a transform, translate, scale or rotate, a zoom, a position or inset, a size (physical or logical,
an aspect ratio, an SVG shape's geometry), a margin or padding, a gap, a flex or grid size, a font or its size or weight, letter
or word spacing, a text indent, line height, a border's width or its removal, or a custom property that one of those reads) sits
behind both guards (#120): `:not([data-reduce-motion="1"])` on its root compound, as the setting reaches CSS only as that
attribute, and an `@media` that holds only with `(prefers-reduced-motion: no-preference)`, as the system's preference reaches it
only as the media query. Only the moving declarations wait: the rule's look (colour, border, shadow, filter) and its transitions
stay where they were, so under reduced motion the look still follows the pointer, at once, and `motion.js` still sets
`data-fx-hot`. With motion the moves are what they were: in `gates` the card and stat tile lifts, the menu nudge, the swatch
growth and the presses, and the switch's knob growing from 12 to 14 px; in `nostromo` the 1 px menu nudge. The hover and press
blocks keep the same specificity and order, so a press still wins over a lift. The `gates` accent swatches (sidebar) answer the
pointer only by growing and shrinking, and the accent tiles (Settings) only by shrinking on a press, so under reduced motion they
take the buttons' hover and press colours instead, mixed into their own. The desktop widgets drop their whole hover response under
reduced motion (`ui/widgets.py`, `_motion_ok`).

**Tests.** `tests/test_motion.py` has static checks of the scripts and sheets (the budgets, the properties animated, the
hygiene `tests/test_webui.py` keeps for the other scripts) and node checks that run `motion.js` on a minimal fake DOM and each
theme script (`themes/<id>.js`) with no `motion.js` at all (`tests/theme_scripts_checks.js`: the script has to load, start twice,
survive its timers, a theme switch and reduced motion without throwing, because the page is complete without the engine); the node
ones need `USAGE_MONITOR_UI_TESTS=1`, start node with `CREATE_NO_WINDOW`, and `tests.yml` runs them with `tests/test_webui.py`. The
hover rule above is pinned from both sides: the static checks fail a `:hover` rule that animates, moves or clips its target
without `[data-fx-hot]` or `[data-fx-play]`, and the node scenarios drive the hover marks through a fake pointer (one entry, a
card that moves off a resting pointer and back thirty times, the cool-down, the 4 px hold, the entrance, a quiet page, reduced
motion, a touch, the window, a blur and a hidden page). What a real browser does (entrances, boots, reduced motion,
placeholders, a failed report) is checked with Playwright against the dev server (`python -m usage_monitor.ui.devserver
--theme <id>[/<variant>]`), which the tests do not cover. The hover rule is the exception: `tests/browser/hover_probe.js`
(`NODE_PATH=<folder with node_modules/playwright> node tests/browser/hover_probe.js`, not part of pytest) starts the dev server
(`--offline`) on a throwaway settings folder, enters the "Cache and thinking" card from every side and 1 px inside every edge
in three fast
steps, holds 2 s, and then enters every kind of target on every page, checks replays (a sweep inside the card, a quick return,
a return after the cool-down) and a rest across a data refresh; every hover effect must start exactly once per entry, in all
looks, Starbase's four variants and Overseer in Boy among them (`overseer-pip` its Pip; an unknown look name is refused before
any page opens, #151; it exits 1 and prints `VERDICT: FAIL` otherwise; `--reduced` runs the reduced-motion check the other way round:
nothing may play, and the card must still be marked hot). Run it after any change to a hover rule or to the hover code in
`motion.js`.

Reduced motion under the pointer is held the same two ways. The static checks (`test_motion.py`, "Reduced motion under the
pointer") read every sheet and the CSS the scripts inject (`charts.js`'s style, `app.js`'s `BASE_CSS`, `gates.js`'s accent rule)
and fail a pointer move without both guards, a look behind a guard, a move with motion that is not what it was, a change to the
`gates` hover and press timings (the springs, the 90 ms presses), and the `gates` swatches and accent tiles without their still
colours; they also fail on CSS they cannot read (an at-rule they do not enter, a nested rule, a script that injects CSS another
way). Checks on copies of the sheets in memory prove they find each unguarded case (no setting guard, no media query, a guard not
on the root, a media query that holds without the preference) for the moves they list, and a look behind a guard.
`tests/browser/still_probe.js` (the same `NODE_PATH`; `--port`, `--looks`, `--modes`, `--shots`, `--out`, `CHROMIUM_PATH`) starts
the dev server on a throwaway settings folder and, in nine looks (Starbase's four among them), with motion, with the setting and
with the system's preference, hovers and presses a card, a menu link, Refresh, an accent swatch, a stat tile, a button, a switch
and an accent tile (a press is released on the brand, so nothing is clicked). It exits 1 and prints `VERDICT: FAIL` when, under
the setting or the system's preference, a target moves or resizes on hover or press (its transform, translate, scale, rotate or box; the switch's knob), a
transition is not 0s, the `gates` card's shadow or the `nostromo` card's brightness does not follow the pointer, or a `gates`
accent swatch or accent tile lacks a colour of its own on hover and another on press; when, with motion, a move is not what it was
or a `gates` swatch or tile changes colour; when a hover target of `motion.js` has no `data-fx-hot`; or when a press changed the
page, the look or a setting. It records the other looks but does not judge them; the static checks keep every look out of the
guards. Run it after touching a pointer rule that moves anything.

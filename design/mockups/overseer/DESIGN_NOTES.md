# Overseer: design notes and the drawing recipe

The numbers behind every figure of [`final.html`](final.html), for the Pillow skin (#77, #78) and the dashboard's stylesheet (#80).
Overseer is one look in five colours: Boy (the default), Pip, Rocket, Hot Rod and Tesla. One weathered grey case holds every
surface; only the screens change colour. Chris approved the case on 2026-12-17, in parts ([`frame/`](frame/README.md)). Everything
on the screens was drawn after that, from the style guide's round 3 and the decisions in the ticket (#74). Chris reviewed it on
2026-12-18 and answered its seven questions (14.1), then the eight of round 2 the same day (14.2); these figures carry his answers.
[`README.md`](README.md) says how to build, look at and check the figures.

| Section | What |
|---|---|
| [1](#1-how-to-read-the-numbers) | How to read the numbers |
| [2](#2-the-settled-sizes) | The widget's height and the strip's width, settled, with the reasons |
| [3](#3-what-every-surface-shares) | Scale, drawing order, type, colours, readings, severity, the link, the guard, words, options, rooms in other languages |
| [4](#4-the-weathered-case) | The weathered case: how its parts go together on each surface |
| [5](#5-screens-and-their-collars) | Each screen and its collar |
| [6](#6-the-screen-texture) | The screen texture: the seeded recipe and how it scales |
| [7](#7-the-marks) | The needle gauge, the bracketed tab, rules with gaps, the inverted top row, the boxed band, the link lamp, the trefoil and the thumb |
| [8](#8-floating-widget) · [9](#9-hover-card) · [10](#10-taskbar-strip) · [11](#11-tray-icon) · [12](#12-dashboard) | One recipe per surface |
| [13](#13-the-palette) | The draft palette and its check |
| [14](#14-decided-here) | What these mockups decided that the guide did not, and Chris's answers, from 2026-12-18 to 2026-12-24 |
| [15](#15-left-open) | What is still open |

## 1. How to read the numbers

- **Units** are logical px at 100 %, from the surface's top left corner, y down. A range names its two edges: `18..35` is 17 px tall.
  `n` is the number of rows, `H` a surface's height, `k` the scale.
- **Colours** are role names from [`overseer.json`](overseer.json), the one record of them: the sixteen roles, each variant's own tokens
  (`plate_ink`, `screen_plateau`, `screen_edge`, `screen_hi`) and the case's greys (`extras.chrome`: `frame`, `print` ...).
- **Type** is weight, size in px and tracking in em: `600 11 .08`. Tracking follows every letter, the last one too. Baselines are for
  Pillow's `ls` anchor.
- **Faces:** "Plex" is IBM Plex Sans Condensed (500, 600, 700 files). "Azeret" is Azeret Mono, one variable file; the skin sets its
  weight axis (600 for numbers, 500 for the nav's numbers).
- **How they were checked.** Every box here was read from the figures with `measure.js`, and `check.py` holds the figures to them: the
  widget's and the hover card's height, the strip's width, the slot's box, every word against the model.

## 2. The settled sizes

| Surface | Overseer | The other themes (at 1x) |
|---|---|---|
| **Widget**, 300 wide: height | **126 + 45n**: 216, 261, 306 for 2, 3, 4 rows | Nostromo 126 (3 rows); Federation 142, Empire 188, Republic 200, Dominion 215 |
| a message adds | 20, or 36 on two lines | Starbase 22 to 39 |
| a severity, the link or the guard | nothing | the same rule in Starbase |
| **Hover card**, 300 wide | **100 + 59n**; message as the widget; the guard's block 4 + 14 a line | Starbase 192 to 281 for 3 rows |
| **Strip** plate at 48, 40, 36 px | **308** wide in English (32, 32 and 30 tall) | Nostromo 264; Federation 180, Empire 168, Republic 237, Dominion 184 |
| at 32 and 30 px | **268** wide in English (27 and 25 tall) | Republic 185 to 199, Dominion 144 to 156 |
| its width by state | **fixed**: the same in every state | the guide's round 2: 224 normal to 284 warning |
| its width by language | grows by what the language's widest slot word lacks, rounded up to an even number of px (3.11): with the drafts, 326 / 286 French, 318 / 278 Spanish and Turkish | Starbase: 8 px at most |

**The widget is 126 + 45n, and only a message changes it.**

- The case decides most of it. The frame puts 55 px of metal above the main screen (the printed label and the PEAK screen), 27 px below
  it (the lamp and two screws), and 10 px at each side. That is 82 px that hold no reading.
- The approved picture has rows of 45 px (90 at 200 %), and the band takes 40.
- So three rows are 261, the guide's round-2 figure. It is the tallest widget of the five themes. The weight of the case is the look Chris
  approved, so the height stays.
- The guide had the critical widget 2 px taller: its double-bordered bar is 12 px, against 10. Here the bar takes those 2 px from the space
  under it, inside the same 45 px row. A window that grows when a limit turns critical would jump on the desktop, so no severity changes
  a size. The guard does not either (it writes in the band). `check.py` holds normal, warning, critical and the three guard states to one size.
- The frame's own floor is 188 px, so even two rows (216) fit its parts.

**The strip is one width per height and language, whatever it shows.**

- It must hold both readings at 100 % and the slot's box, 48 x 16 (10.2), which holds the widest English mark at full size, the
  warning plate with its triangle. Measured in the figures at 48 px: 6 + 99.4 + 8 + 99.0 + 9.6 + 48 + 6 = 276, a 276 px screen (x 9..285);
  the gap before the box is 9.6 px, at least the 8 between the readings. The case adds 9 px at the left and 23 at the right, for the
  lamp: 9 + 276 + 23 = 308.
- At 32 and 30 px the type is smaller (12 and 13 px): a 241 px screen (x 7..248), 5 + 85.1 + 6 + 84.8 + 7.2 + 48 + 5 = 241, and
  7 + 241 + 20 = 268.
- NO LINK is wider than WARN; it gives way to 10 px in the box (3.11) rather than widen every strip by 4 px (8 to keep its tracking).
- The guide let the width follow the state: 224 px when normal, up to 284 with a word. But the app has to keep room on the taskbar for the
  widest state anyway, and a strip that changes width moves the clock beside it. A fixed box, as Republic and Dominion have, shows
  the same place for each reading in every state.
- It is the widest strip of the five themes, by 44 px over Nostromo's. Each reading's number has a fixed cell four digits wide, so no
  bar moves when a number grows.
- In another language the slot's word gives way first, then the plate grows for that language, by an even number of px so the slot's
  box stays even (10.2), and stays that wide in every state, so the clock beside it still never moves (3.11). The skin measures the
  language's slot words once, when it loads them.

## 3. What every surface shares

### 3.1 Scale and whole pixels

- The case is the frame's picture, drawn by `frame/desktop/frame.py` at the device size (`widget_frame(300, H, k)`,
  `hover_frame(300, H, k)`, `strip_frame(width, bar, k)`). It is cut in whole device px; never draw on `Frame.image`.
- Multiply every other number by `k`, then put each level or upright edge on a whole device pixel: `floor(v * k + 0.5)`. A line or an
  outline is never under 1 px. Only curves and discs are smoothed, by drawing them larger.
- Type is set at size x `k`, its baseline on a whole pixel.
- The strip takes the taskbar's logical height; its plate stands in the middle (`frame.py` puts any odd pixel below it).
- The tray icon is drawn per size on whole pixels and never scaled.

### 3.2 Drawing order

The frame's README gives the order, and every surface keeps it:

1. Each screen: a plain rectangle in its plateau, with the texture (section 6). It may run 1 px under the metal on every side.
2. The metal: `Frame.image`, laid over with alpha. Its holes give the screens their round corners.
3. The lamp in its hole (`Frame.lamp`).
4. What each screen shows, clipped to its hole.
5. The printed label (`frame.print_label`), last.

### 3.3 Type

| Use | Face, weight, size, tracking | Colour |
|---|---|---|
| Printed label `[PLAN USAGE]`, widget | Plex 500 at 100 %, 600 from 125 %; 13 px, .12; 97 px wide | `print`, with the frame's wear |
| The same on the hover card's rail | the same at 10 px; 74 px wide | `print` |
| Row label | Plex 600 11, .08; 13 px line | `text`; on its plate `plate_ink` |
| Percent, widget and hover | Azeret 600 20; the % at 12 | `text` |
| Reset, share, pace line, axis | Plex 500 11 | `text_dim` |
| Severity plate, cap plate | Plex 700 11, .06 | `plate_ink` on `warn` or `alert` |
| PEAK | Plex 600 11, .06 | `text_bright` |
| Band key; band value | Plex 600 11, .06; Plex 600 11, .04 | `text_dim`; `text` |
| Message | Plex 600 11, .05; 16 px line | `text_bright`, between two 2 px brackets |
| Strip key `5H`, `7D` | Plex 600 14, .04 (12 at 32 and 30 px) | `text_dim`, between two 2 px brackets |
| Strip value | Azeret 600 16 (13 at 32 and 30 px), in a cell four digits wide, set right | `text` |
| Dashboard | as `frame/dashboard/demo.css` and the guide's 3.2 | |

Words are upper case where the guide says so; the sentences of the dashboard are not. Numbers are Azeret: its digits are one width.

### 3.4 Colours

- **The metal is one grey for all five.** Its greys are 25 % darker than the guide's round 3 (Chris, 2026-12-17): `frame` #3a3a3a,
  `key` #454545, `frame_hi` #9f9f9f, `frame_lo` #1c1c1c, `seam` #222222, `bezel` #090909, `led_off` #2c2c2c. The pictures carry the real
  metal; these greys are for what is drawn (the strip below 150 %, the knob's ticks) and for the check.
- **Printed words** are `print` #efefeb, the app's name `print_dim` #cacac6. At 100 % the dashboard prints them at weight 500 (frame.css).
- **A lit plate carries `plate_ink`** (the variant's `bg`): the inverted row label, the warning and critical plates, the cap plate, the
  guard's HOLD plate, the chosen Model Mix row and the table's today row. Light words stand on a screen, never on a lit plate.
- **One critical yellow**, `alert` #ffe600, in all five. `warn` is #ffa41c in four and #ff7b40 in Boy.
- **Stale** is #cfd1d3 in all five. A screen that is not live turns grey: its plateau is the stale grey 18 % into black (#252626), and
  every role on it takes the stale grey, its track the grey 12 % into black. Its contents then fade to 0.75 (3.7).

### 3.5 Readings and gauges

- The widget and the strip show a whole percent, half up. The hover card shows a tenth, `.0` dropped. No space before the %.
- A bar is one solid fill, from the left, as long as the percent (no cells). 100 % on the number fills it whole.
- **The pace tick** stands at the elapsed share of the window: 2 px wide, `text_bright`, 3 px over and under the bar. On a critical bar of
  the widget and the hover card it is 3 px over and 2 under: the row has no more room. The cap tick does the same.
- **No reading yet:** `--` without a %, an empty bar, no pace tick, `RST --`, `PEAK --` with no needle, no inverted label.
- A scoped limit's row shows its share (50% SHARE) where the others show their reset. The hover card shows every reset, and the share on
  the pace line, at the right.

### 3.6 Severity

Always a word and a shape besides the colour.

| | Warning | Critical |
|---|---|---|
| Row label (when it is the highest row) | plate in `warn` | plate in `alert` |
| Word on the row | `▲ WARNING`: a plate in `warn`, an ink triangle 6 x 5 | `☢ CRITICAL`: a plate in `alert`, an ink trefoil 10 px |
| Bar | fill in `warn`, 10 px, 1 px `border` | fill in `alert`, 12 px, a 3 px double border in `alert` |
| PEAK gauge, dashboard gauges | nothing: the arc's zone and the needle | nothing either: the needle in the critical arc (7; 14.8) |
| Strip | fill in `warn`; the `▲ WARN` plate filling the slot's box; the lamp lit in `warn` (10.2) | fill in `alert` in a 3 px double border (1 px line, 1 px gap, 1 px line); the `☢ CRIT` plate filling the box; the lamp lit in `alert` |
| Tray | the bolt in `warn` (paused: the pause icon) | the bolt (paused: the pause icon) in `alert`, and the plate's rim in `alert` instead of steel (11) |
| Dashboard card | the 40 px number in `warn`, `▲ WARNING` plate | the number in `alert`, `☢ CRITICAL` plate, the double-bordered bar |
| Lamp, live or paused: the widget's, the hover card's, the strip's, the dashboard's | lit in `warn` (3.7) | lit in `alert` |

The numbers of the widget, the hover card and the strip stay in `text`: small words in `warn` fall under 4.5:1 on two screens.

**The trefoil means critical and nothing else, on every screen** (Chris, 2026-12-18). It stands on a critical or a cap plate and
nowhere else: never in warning, never on a gauge's face (the faint one there came off on 2026-12-23, 14.8), never on the tray.
`check.py` holds every widget, hover card, strip and Overview to it. The trefoil's one other use carries no reading: a small one
at each end of the dashboard's tab row, in the row's `border`, where a square stood (Chris, 2026-12-23, #138; 12, 14.9).

### 3.7 The link

| Status | Word (band, LINK) | Message | Lamp (in the 8 px hole) | Readings |
|---|---|---|---|---|
| Live | LIVE, and the thumb when every limit is normal | none | a 6 px disc in `ok`; in `warn` or `alert` while the reading shows a warning or a critical plate (below) | their colours |
| Paused | PAUSED | none | the disc with a 2 px gap down its middle, in the colour live would have | their colours |
| Stale | STALE | SIGN-IN EXPIRED · USE CLAUDE CODE | a hollow ring, `stale`: 1 device px at 1x, 2 at 2x (the CSS's 1.5 px border as Chromium draws it; the skin uses the hairline rule) | grey |
| Sign-in refused | STALE | SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | the ring | grey |
| No link | NO LINK | NO LINK · RETRYING | the ring with a bar across its lower half, x 2 to 7 and y 4 to 6 of the 8 px hole (2 rows at 1x) | grey |
| Rate limited | WAIT | none | a 1 px ring, its lower half lit | grey |
| No sign-in | NO SIGN-IN | NO SIGN-IN · OPEN THE DASHBOARD | the ring | none |
| Loading | READING | none | the ring | none |

- **Not live** is every status but live and paused. Then every screen of the surface is grey (3.4), and the last reading stays, in grey. A
  row that was warning or critical keeps its word and its shape, in grey.
- **And its contents fade** (Chris, 2026-12-18): every word, number, bar, outline, plate and mark on a grey screen is drawn, then laid
  over the screen at an opacity of **0.75**, so the screen is less bright and its texture shows through. On the widget (the main screen
  and PEAK), the hover card and the strip; on the dashboard, the contents of the grey screens (the three gauges, LINK, DATA AGE, the
  health cells LINK and UPDATED). The lamp and the printed words are on the metal and do not fade; paused keeps its colours and does
  not fade.
  - 0.75 is the lowest that holds: the stale grey laid at 0.75 over the grey screen's brightest pixel (#404141, the same in all five;
    `check.py` finds it) is #abadae, 4.545:1; at 0.74 it is 4.493:1, under the floor. A lit plate (the inverted label, the grey
    severity plates) keeps 7.76:1 or more at 0.75. The widget's message fades with the rest.
  - The dashboard's old cards stay on the live main screen. They fade to 0.75 where that holds 4.5:1 (Boy 5.05, Rocket 5.14,
    Tesla 4.98). The stale grey stands out only 4.935:1 on Pip's `screen_hi` and 5.592:1 on Hot Rod's before any fade (at 0.75:
    3.50 and 3.91), so there they fade to the lowest that holds: **0.93 on Pip, 0.85 on Hot Rod** (4.508:1 and 4.510:1, the card
    titles). `palette.py` works these out (`FADE`, `fade_card`) and gives them as `--fade-old` and `--fade-card`.
  - `check.py` measures the ink as the browser composites it: drawn on its plate, if it has one, then laid at the fade over each pixel
    behind it, over the screen's plateau and over its brightest point, with no slack under the floor.
- The lamp's shape shows the link. Its colour is `ok`, but a live or paused lamp lights in the colour of the worst severity plate its
  reading shows: `warn` with WARNING (WARN on the strip), `alert` with CRITICAL or a cap (CRIT) (Chris, 2026-12-18, 14.3). Every lamp,
  the widget's, the hover card's, the strip's and the dashboard's LINK lamp, takes that from one rule, [`kit.py`](kit.py) `plate_of`,
  the same that picks the strip's slot plate (10.2): the worst severity's plate, none when every limit is normal or the readings are
  old. `lamp_tone` turns it into the lamp's class (`overseer.css` `.lamp.is-warn`, `.is-alert`; `.dash .os-lamp.is-warn`,
  `.is-alert`), so no lamp can disagree with another lamp or with the plates. A paused lamp keeps its shape, coloured the same way.
  A lamp that is not live (stale, no link, rate limited, no sign-in, loading) keeps its `stale` shape and colour everywhere. On the
  bezel the lit lamp stands out 7.74:1 (Boy) to 10.03:1 in `warn` and 15.71:1 in `alert` (`check_palette.py`, 13); on the hole's own
  dark inside, #12100e, 7.38 to 9.56:1 and 14.98:1.
- `check.py` reads every lamp of the page from the browser, in the innermost figure that holds it: what lights its disc (the fill and
  a gradient's colours, else its ring) and the severity plates its own surface shows (the strip's slot, the rows' words, the limit
  cards' words). A live or paused lamp must be the colour of the worst of them, or `ok` with none, and each plate its palette colour;
  a lamp that is not live, `stale`; and the lamps of one sample reading must light alike on the widget, the hover card and every
  strip. Per colour it holds 184 lamps: 140 strips (24 lit `ok`, 16 `warn`, 40 `alert`, 60 `stale`), 33 widgets (9 `ok`, 1 `warn`,
  9 `alert`, 14 `stale`), 7 hover cards (2 `ok`, 3 `alert`, 2 `stale`) and 4 dashboards (2 `ok`, 1 `alert`, 1 `stale`). Tried in
  memory on Pip: the floating widget's lamp not told the plate fails 13 (its 10 widgets with a plate, and the warning, critical and
  session hold readings, whose strips and hover cards no longer agree with it); the dashboard's with `warn` and `alert` swapped, or
  not told the plate, fails 1 each (the severity Overview).
- The tray has no word for the link: the bolt's colour, the pause icon in its place, the hourglass in its corner or a strike says
  it (11).
- The strip's lamp is too small to tell stale, no link and rate limited apart: in its 8 px hole the three differ by 4 to 10 pixels. So
  the slot says it, with the band's word in the outline of the slot's box: STALE, NO LINK or WAIT (10.2). `check.py` holds the app's rule
  (`docs/UI_ARCHITECTURE.md`, Lamp kinds) on every strip, at 1x and 2x: any two of those three, and paused against live and against
  each of them, differ by at least 16 x scale² pixels.
- **The opening's try lamps are the one exception** (#81, option B; Chris, 2026-12-23). The four lamps under TRIES in the dashboard's
  opening (12) count tries, not the link: each lights its lens in `ok` for a try left, whatever the reading, and a spent one shows
  its out lens (`led_off`, a `bezel` edge). Only the lens changes; the ring and the metal never do. They stand only while the
  opening plays, when every reading is covered, so no lamp of theirs stands beside a plate it could disagree with.

### 3.8 The usage guard

- It changes no size.
- **Armed:** the band's third cell is GUARD, its value ARMED in `text`. The hover card adds a line: GUARD ARMED SESSION 95% · WEEKLY 90%.
- **Holding:** the cell's value is HOLD and the time left (HOLD 2H 14M) on an `alert` plate in `plate_ink`. A row over its cap is drawn
  critical whatever its severity; its word is the cap, `☢ CAP 95%`, on the `alert` plate, and a 2 px `alert` tick with a 1 px `plate_ink`
  edge stands across its bar at the cap. The hover card says which limits and when it resumes, in two lines; GUARD HOLDING in `alert`.
- **The hover card** marks every watched bar at its cap while the link is up.
- **Every lamp** (the strip's, the widget's, the hover card's and the dashboard's LINK lamp) marks a hold by keeping its colour at half
  its opacity: a held row is critical, so the lamp lights in `alert` (3.7), dimmed to 0.5. No bar and no word on the strip: a bar across
  the lamp made no sense on the metal, and a word would make the strip wider (Chris, 2026-12-18, 14.3). Only a live or paused lamp dims
  (the gate that lights it in its plate's colour, `lamp_tone`): with the link down the band still says HOLD, but the lamp keeps its
  stale look (3.7). The held yellow paints `#887b07` over the lamp's dark hole, 4.41:1, over the 3:1 floor for graphics. `check.py`
  holds every lamp's opacity: half for a live or paused lamp whose reading's guard holds, full for every other.
- **The dashboard's LINK lamp** reads the hold as the dashboard's limit cards do (#128, `app.js` `heldOf`): the page has the guard's
  block, not the widgets' model, so the lamp dims while the guard holds on a limit of the reading that is live or paused, and never
  on old numbers. It stayed at full from #80 until #130: Chris asked for every lamp to match (14.3), and on 2026-12-22 for this one
  in v2.4. No figure draws the dashboard in a hold, so `tests/test_webui.py` holds this lamp, the sheet's half and the page's mark.
- **While the link is down** no row is raised: its numbers are old. The band still says HOLD.

### 3.9 Words

The words are the design's. The app's catalogs carry the shipped ones, so CSS never draws a word.

PLAN USAGE, PEAK, LINK, UPDATED, PLAN, GUARD, ARMED, HOLD {countdown}, RST {clock}, CAP {percent}, WARNING / WARN, CRITICAL / CRIT,
STALE, `{points} PTS, AHEAD OF PACE` / `ON PACE` / `UNDER PACE`, `PACE --`, PACE TICK: TIME ELAPSED, GUARD ARMED, GUARD HOLDING,
`RESUMES {clock} (IN {countdown}).`, and the link's words and messages in 3.7. The rooms, and what gives way in another language: 3.11.

### 3.10 Options

- **`text_fx` off:** the screens lose their grain and their scan lines; the fade at the edges stays (recipe T1). Overseer has no glow and no
  flicker, so this is all the option does, as Nostromo's option takes its scan lines away. Nothing else changes, not even a pixel of the metal.
- **`transparent_bg` on:** the metal goes. Each screen keeps a 3 px `bezel` lip round it; the lamp keeps a dark `bezel` housing, 2 px round
  its hole; the printed label gets a `bezel` backing, 4 px each side, radius 4. The colours, the bars and the plates stay. The hover card and
  the tray icon ignore it.
- **`reduce_motion`:** nothing moves in these figures. The guide's motion is the dashboard's: the boot is ticket #81's, and the
  needle's 240 ms turn to a new reading and its rise with the entrance that opens the dashboard are #127's, on the header's three
  gauges (7). The widget's PEAK needle jumps to a new reading, as every widget reading does (Chris, 2026-12-22). A number that
  changes in place fades in over 150 ms on the dashboard's cards (#129; not on Efficiency's pipeline card while the monitor
  reads its transcripts), and so does History's comparison when it turns (Chris, 2026-12-24); the widget's figures change at
  once.

### 3.11 Rooms, and what gives way

The skin measures each word in its own face before it draws it, and a word too long for its room gives way in the order below.
Overseer's words are not in the app's catalogs yet (#76), so the other languages were sized with drafts: for each word, the shipped
French, Spanish or Turkish word of the nearest key (`kit.DRAFTS` names the keys). The languages board (`<id>-lang-<fr|es|tr>`) draws the
strip's words, its keys and the longest message with them; the rest of that widget is English. Px at 1x, measured with Pillow at 20
times the size (within 0.75 px of what Chromium draws).

| Room | Size | English, widest | Drafts, widest | What gives way, in order |
|---|---|---|---|---|
| Strip slot (10.2) | the box, 48 at every height, less 0.5 for the measure: a plate's mark, 2 px and word with 3 px at each side; a word in the outline with 5 (the 1 px line and 4) | NO LINK 54.5, then WARN 47.0 | ATTENTION 76.0 (fr), HIZ SINIRI 68.8 (tr), OBSOLETO 66.0 (es) | 1. tracking .06 to 0; 2. 10 px; 3. the plate grows for that language by what its widest word still lacks, rounded up to an even number of px so the box stays even (10.2), and the box with it: 18, 10 and 10 px (fr, es, tr) at every height, a box of 66, 58 and 58 (Spanish lacks 8.6: 10, not 9; 14.5). A word that fits keeps its size. In English, NO LINK takes step 2 |
| Message (8) | 252 a line | 250.8, SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | 360.4 (tr), 328.0 (fr), 291.7 (es) | 1. two lines, broken after the dot (the widget grows 36, not 20); the widest half is 251.2 (tr); 2. tracking .05 to 0; 3. cut with `…`. No draft needs 2 or 3 |
| Band, the LINK value (7) | 75.7; the thumb beside it needs 26 px from the wider of LINK and its word to the divider (14 of ink and 6 each side), so that word may be 56 | NO SIGN-IN 60.8; with the thumb, LINK 26.0 | with the thumb, BAĞLANTI 54.7 (tr), LIAISON 45.2 (fr), EN VIVO 42.7 (es), the catalogs' words | the thumb goes, then tracking .04 to 0. No language needs either: Turkish leaves the thumb 6.67 px each side |
| Band, the guard's hold | the plate 80, its words 72: the plate takes 4 px of the cell's padding and pads its words 4 px each side (unlike the other rows, the widths here are the whole plate's) | HOLD 2H 14M, plate 77.2 | ATTENTE 2H 14M plate 95.5 (fr), ESPERA 2H 14M plate 89.8 (es), MOLA 2SA 14DK plate 84.5 at tracking 0 (tr) | 1. tracking .04 to 0; 2. the countdown goes: HOLD alone, as the hover card says when it resumes |
| A row's plate and reset (8) | 212.2: the row less `100%` (47.8) and 8 px | CAP 100% and RST WED 11:59 PM, 173.4 | AVERTISSEMENT and RAZ WED 11:59 PM, 205.4 (fr; the clock in English) | 1. the reset goes, as the hover card always has it; 2. the plate's tracking .06 to 0. The plate never goes |
| A row's label | 212.2 | FABLE WEEKLY 88.8 | FABLE HEBDOMADAIRE 133.2 (fr) | 1. the label's shorter forms at full tracking (FABLE 7D, then FABLE; as built in the skin, which tries every form before it tightens); 2. tracking .08 to 0; 3. cut with `…`. No language reaches step 1 |
| Hover card, pace line (9) | 268, 10 between pace and share | 184.3 | 143.8 (es) | the share goes: the widget shows it |
| Hover card, the guard's lines (9) | 268 a line | 2 lines | 2 lines (424.1 px in French) | wrap between facts; each line more adds 14 px |
| Strip keys | the word, in its brackets | 5H 17.8, 7D 17.4 | 7J 15.6, 5S 16.3, 7G 17.6 | nothing: no draft is wider than 5H |
| The printed `[PLAN USAGE]` (4) | 103 of label room, up to 148 on bare metal | 97 | no draft | the frame's `label_width` |

PEAK, LINK, UPDATED and PLAN have no shipped word near enough to draft. The dashboard's rooms are the app's pages' (#80).

## 4. The weathered case

The case is `frame/`: 135 parts drawn at 200 % from ten CC0 photo sets, the rules for laying them, and two builders. Its
[README](frame/README.md) has the rules; this is what each surface takes from it. None of it changes with the colour.

| Surface | Builder | What the case holds | Size |
|---|---|---|---|
| Widget | `widget_frame(300, H, k)` | head (label room, PEAK collar, gouge, hairline), the sides that repeat, the side losses in a chain, the foot (two screws, lamp ring) | 300 x H, H >= 188 |
| Hover card | `hover_frame(300, H, k)` | the rail on top (label room, two screws, lamp ring), the sides, the foot | 300 x H, H >= 112 |
| Strip | `strip_frame(w, bar, k)` | one collar, the lamp's ring in the right cap; photographs from 150 %, drawn lines at 100 and 125 % | w x bar |
| Dashboard | `frame/dashboard/frame.css` | plate, edges, corners, losses, screws, the main screen's collar, the small screens' collars, keys, knob | 700 x 440 and up |

- **The widget's places** (from frame.py, at 1x): label room `9..112, 18..35`; PEAK screen `172..288, 10..40`; main screen `10..290, 55..H-27`;
  lamp hole `146..154, H-17..H-9`; screws `11..16` and `284..289`, `H-16..H-11`. A label longer than 103 px gets bare metal behind it
  (`label_width`), up to 148.
- **The hover card's places:** label room `24..186, 7..20`; main screen `10..290, 29..H-11`; lamp hole `264..272, 9..17`; screws at
  `11..16` and `284..289`, `11..16`.
- **The strip's places:** see 10.1.
- **The dashboard** keeps the frame's sizes: header 78 px, the main screen 19 px from the sides, 85 from the top and 79 from the bottom; a
  gauge collar 66 x 54; LINK and DATA AGE collars 32 high; REFRESH and the five keys 92 x 30; a health collar 28 high. The case does not grow
  with the window: only the main screen does, and the wear is laid again on the wider metal.
- **The keys:** the chosen key stays pushed in (the frame's pressed face, `filter: brightness(.86)`, a black gap above it) and does not light.
  The knob turns to it: its pointer is rotated by 60° per key from −120°, and the tick it points at takes the variant's `ok`, its lit
  tone; the other four ticks are `frame_hi`. Not `accent`: Rocket's is 2.88:1 on the frame grey, under the 3:1 of a graphic, and `ok` is
  4.31:1 or more in all five (`check_palette.py`). The app's markup needs those five ticks (frame README).
- **Printed words** carry the frame's wear (`print-wear.webp`, 512 x 64, as a mask: 89 to 98.5 % of the ink left). The dashboard's words
  keep the places of the wear and the one fainter letter that `frame/dashboard/demo.css` measured for the English words.

## 5. Screens and their collars

Every screen is a hole in the case with a rounded collar of the frame's own (the picture's rim). The screen itself is a plain box in
its plateau with the texture (section 6). Fill the hollow behind a screen with `inside` #0a0908.

| Screen | Box | Radius | Its collar | Scan pitch |
|---|---|---|---|---|
| Widget, PEAK | `172..288, 10..40` (116 x 30) | 6 | the head part's collar | 2 |
| Widget, main | `10..290, 55..H-27` (280 x H-82) | 6 | the head, sides and foot parts | 3 |
| Hover card, main | `10..290, 29..H-11` | 6 | the rail, sides and foot | 3 |
| Strip, 48 / 40 px | 276 x 26 (10.1) | 6 | the strip plate's collar | 2 |
| Strip, 36 px | 276 x 24 | 6 | | 2 |
| Strip, 32 / 30 px | 241 x 21 / 241 x 19 | 5 / 4 | drawn in lines at 100 and 125 % | 2 |
| Dashboard gauge | 60 x 48, in a 66 x 54 collar | 6 | `gauge-a`, `-b`, `-c` in turn | 2 |
| Dashboard LINK | 128 x 26, collar 134 x 32 | 6 | `link-left`, `link-right`, `readout-mid` | 2 |
| Dashboard DATA AGE | 60 x 26, collar 66 x 32 | 6 | `age-left`, `age-right` | 2 |
| Dashboard health cell | flex, up to 260, x 22; collar + 6 | 6 | `cell-a/b/c`, ends that differ from their neighbours | 2 |
| Dashboard main | `19..W-19, 85..H-79`, with a 3 px rim | 14 | `main-*` edges, corners and bites | 8 |
| The opening's access screen (#81) | 354 x 52, collar 360 x 58, in the footer's row where DATA HEALTH stands | 6 | `access`, one part, drawn whole as a gauge's (`build_parts.py`, the health cells' light and dirt) | 2 |

## 6. The screen texture

Recipe **T3 at the 75 % level** (Chris kept it, 2026-11-21): a vignette to near black at the edges, grain and mottle, and horizontal scan
lines. The CSS is `.scr` in [`overseer.css`](overseer.css); its Pillow twin is [`texture.py`](texture.py), the guide's, with the same
numbers. Every value comes from an integer hash of (x, y, seed): no random module, no clock. Seed 20261120.

| Part | Value | How it scales (H = the screen's height in device px) |
|---|---|---|
| Plateau | `screen_plateau` (already at 75 %); a stale screen #252626 | const |
| Fade at the edges | smoothstep over 0.11 H, to 0.05 of the plateau (CSS: black at .95 alpha, five stops) | with H |
| Bright spot | at (0.56, 0.36) of the screen, +6 % | const |
| Mottle | sd 0.04 of the plateau; a cell of 16 px at H = 1040, at least 3 device px (CSS: 8 px cells in the 256 px tile) | Pillow with H; CSS fixed |
| Grain | sd 0.05; 1 device px, blurred 0.5 px | const, in device px |
| Scan lines | a dark band of 35 % of the pitch, 18 % darker | pitch in logical px x `k`: 3 on the widget and the hover card, 2 on PEAK, the strip and the dashboard's small screens, 8 on the dashboard's main screen |

- The CSS takes its grain and mottle from `frame/dashboard/noise-grain.png`, 256 px. `texture.py <folder>` writes the same tile, byte for byte,
  and the other two (streak, scratch) that T4 would use. The app's dashboard sheet names the tile on `:root` (`--ov-grain`), as it
  names the case's pictures, so the opening waits for it too (#81).
- **Legibility** is measured against each screen's brightest point, `screen_hi`, not its average (13). `check.py` measures it again on the
  figures: every word against what lies behind its own ink.
- **Cache** a screen's texture once per variant, size, scale and state (live or stale), as the guide's 9.2 says.
- **Measured** (#79, 2026-12-22, the target machine): the grain's tile is hashed once per process (about 70 ms); a new screen then
  takes 1 to 9 ms at 100 % (up to 21 at 200 %), a cached one under a microsecond. Warm frames at 100 / 200 %: the widget 3.3 / 6.7
  ms, the hover card 3.1 / 6.2, the strip 0.8 / 1.4, the tray 0.5 / 1.8.

## 7. The marks

**The needle gauge.** A 270° scale, from the lower left (0) to the lower right (100), in a 64 x 50 box: centre (32, 28), radius 23.
The track arc in `border_dim`, the warning arc from 70 to 90 in `warn`, the critical arc from 90 to 100 in `alert`, all stroke 3. Ticks
at 0, 25, 50, 75 and 100 from r−7 to r−4, stroke 1.5, `text_dim`; longer zone ticks at 70 and 90 from r−9 to r−2, stroke 1.5, `text_bright`.
The needle from the centre to r−4, stroke 2, `text_bright`; the hub a 3 px radius disc. The angle of p is −135° + 270° x p / 100, 0° straight up,
clockwise. Nothing on the face marks the reading: the guide's 4.6 laid a faint trefoil there in warning and critical, Chris kept it
for critical alone (2026-12-18) and then took it off (2026-12-23, 14.8), so the needle in the critical arc, the plates and the lamp
say critical. On the widget the box is drawn 34 x 24 at `178, 13` (scale 0.48, centred); on the dashboard 52 x 40 in its 60 x 48
screen (scale 0.8125). No reading: no needle.

**The needle's motion (#127),** on the dashboard only. Its needle is drawn upright and turned about the centre to its angle (the gauge's
`--ov-a`). A new reading turns it there over 240 ms, ease-out, along the dial. The entrance that opens the dashboard (an open, a reload,
or the hand-over of the opening) raises it from 0 to its reading over the entrance's 300 ms, ease-out, so the needles, the bars and the
cards land together; nothing moves after that but a needle on a new reading. With reduced motion there is no rise, and a new reading
jumps. The widget's PEAK needle is drawn at its angle and jumps (Chris, 2026-12-22). While a needle moves nothing else on the case
changes, at any display scaling: the needle's own angle moves, not its picture's transform (#148; at 125 % the collars round the
gauges and LINK's and DATA AGE's words were drawn otherwise while it moved). When it stops, its gauge is drawn again whole, so the
screen is exactly as it is at rest (at 100 % the parts the needle passed kept a faint seam and brighter tick edges).

**The bracketed tab.** An open bracket is two side strokes with no top or bottom:

- The dashboard's open page: a 1 px `text_bright` stroke at each side of the nav item, from 6 px below the nav's top to its rule; the word in `text_bright`.
- The chosen sub-tab (ALL): 2 px strokes in `text`, 3 px padding; its word in `text`, as every sub-tab's is (Chris, 2026-12-23, on #126:
  the strokes alone mark it). Every tab keeps the strokes' room, an unchosen one as 5 px of padding a side, so no word moves when the
  choice does.
- The widget's message, the strip's `5H` and `7D`, the plan's 5.3×: 2 px strokes in `text_bright`, 6, 3 and 6 px padding.
- The printed title keeps its brackets as letters: `[PLAN USAGE]`.

**Rules with gaps.** A card head is: a 9 x 9 square outlined in `text_dim`, 8 px, the title, 8 px, a 1 px rule in `border_dim` that takes the
rest, 8 px, the meta or the control, 8 px, an end tick 3 x 7 in `border_dim`. The page head is the same without the square: H1, the
sub-tabs, a rule 4 px above the baseline, the sub-line. Rows of the widget are parted by a 1 px `border_dim` rule at the top of each row but the first.

**The inverted top row.** The row with the highest reading has its label on a solid plate: `accent`, or `warn` or `alert` by its severity,
`stale` when not live; 3 px past the word each side, 13 px tall, `plate_ink`. A tie goes to the first row; no reading, no plate. On the
dashboard the top Model Mix row is inverted whole (its bar in `plate_ink`), and so is today's row of the History table.

**The boxed band.** The widget's and the hover card's last block: 31 px tall, 6 px in from the screen's sides, 5 px above its bottom, a 1 px
`border` outline, radius 5. Three equal cells parted by 1 px `border_dim`; in each, 6 px in, the key on top and the value under it, 3 px
apart (baselines at band top + 12 and + 26). The dashboard's footer has the same cells, each a small screen with its label printed above it.

**The link lamp.** In the frame's hole of 8 px, the lamp is a 6 px disc 1 px inside it (3.7). On the dashboard it is the frame's
`.os-lamp`: a 9 px disc in a 24 px ring part; stale makes it a 2 px `stale` ring. Lit, both are `ok`, or `warn` or `alert` with the
reading's plate (3.7).

**The trefoil and the thumb.** Both are polygons in a 24-unit box ([`marks.py`](marks.py)), drawn once on the page as SVG symbols.

- **The trefoil** is the guide's: a disc of 0.2 R and three 60° blades from 0.5 R to R, centred at 180°, 60° and −60° (one blade points
  down). It marks critical and nothing else: 10 px on a critical or a cap plate, in `plate_ink`, and nowhere else (no faint one on a
  gauge's face since 2026-12-23, 14.8). It is not on the tray. The same drawing, 14 px in `border`, ends the dashboard's tab row at
  each end, a mark of the row and not of a reading (#138, 12).
- **The thumb** was redrawn after the review (Chris, 2026-12-18: the first one was not clear). Two straight-edged parts: a cuff 4.5 x 10.5
  units, a gap of 1.5, and a fist 15 x 12 whose thumb rises 9 units above the knuckles, 7.5 units wide at its root and 5.25 at its top,
  leaning 3 units to the right. Corners are cut by 1.5 units; there are no finger lines (filled pixel by pixel at 16 px, the first
  thumb's three notches vanished and its outline read as a letter L or b). Every level and upright edge lies on a multiple of 1.5 units, a whole pixel at 16 px
  at 1x and 2x, so only the thumb's slant and the cut corners are smoothed. Its ink spans 1.5..22.5 on both axes: 14 x 14 px at 16 px,
  centred in its box (the first one's spanned 6..20 across, 0.5 px right of the middle).
- The thumb is 16 px, in `ok`. It marks "every limit normal" and stands only beside LIVE and in the strip's slot. It is never drawn
  under 16 px, and never on the tray. In the strip's slot it is centred in the slot's box (10.2).
- **Beside LIVE it is centred in the empty room of its cell** (Chris, 2026-12-21: it stood along the bottom of the cell, 9 px after
  LIVE, too close to the words). Across: in the room from the end of the cell's words to the cell's right edge. The words' end is
  where the wider of them ends, its letter-spacing after the last letter included, as the browser lays it out. Down: in the middle
  of the cell's height. Its 16 px box (its ink 14 x 14, 1 px in from each side) is centred there, then put on whole logical px, half
  up. That is where Chromium paints the approved figures, at 1x and at 2x, so it is at most 0.5 px from the middle, and the skin
  puts it in the same place at every scale (`look.thumb_at`). Where it stands:
  - **The band's LINK cell** (the widget and the hover card). Across, from the end of LINK (in English the wider word: 23 + 26.02 =
    49.02 from the widget's left) to the divider at 105. Down, in the band's 31 px box. The middle is 77.01 across and 15.5 under the
    band's top. So the box is `69..85` and 8 px under the band's top, and its ink `70..84` and 9..23 under it. The ink is 20.98 px
    from the word and 21 from the divider, with 8 px of screen above it under the band's top line and 7 below it. At 2x it is the
    same place in device px (ink 140..168), not half a logical px higher: Chromium puts it on a whole CSS px there too. Its markup
    is a third child of the cell, after the key and the word: the cell is a grid of two columns, the words' and the thumb's. The
    thumb's column reaches over the cell's right padding (`margin-right: -6px`).
  - **The dashboard's LINK health cell** (`.fcell`'s screen, 22 px tall), from LIVE's end to the screen's right edge. In the
    1200 px figures the screen is `142..253.5`, LIVE ends at 180, and the box is at 208.75, painted at 209 (ink 210..224; it was
    189..203, 9 px after the word). Down it is 3 px into the screen, exactly in the middle.
  - **The dashboard header's LINK screen** (128 x 26), from LIVE's end to its edge. The screen is `799.8..927.8`, LIVE ends at
    838.8, and the box is at 875.3, painted at 875 (ink 876..890; it was 849..863), 5 px down. This screen holds one line, so the
    thumb was already centred down. But its ink stood 10 px after LIVE with 64 px of the screen empty after it, the same thing Chris
    pointed at, so it moved too. The two dashboard screens are grids as the band's cell is. The thumb's column reaches over their
    8 px right padding.
- **It needs its ink and 6 px at each side**, the cell's own padding: no word comes nearer a divider than that. In the band's cell
  that room is 26 px, so the thumb stands while the wider of LINK and LIVE is at most 56 px (the cell's 76, the 6 px of padding
  after it, less 26). With less room it goes (3.11). The gap is measured before the box is put on whole px, so it can be 0.5 px less
  on one side. Every language's catalog words leave it room. The narrowest is Turkish: BAĞLANTI 54.65 leaves 27.35, 6.67 each
  side, and the ink is drawn at 84..98, 6.35 and 7 px from the word and the divider. `check.py` holds every thumb of the figures
  to the middle of its room and its gap, and `tests/test_skin_overseer.py` holds the skin's.

## 8. Floating widget

300 x (126 + 45n), plus 20 for a one-line message (36 for two). From the top of the main screen (`y = 55`), inside its 6 px side padding
(text from x 16 to 284):

| Part | Box (from the main screen's top, `m`) | Notes |
|---|---|---|
| Message | `m+4..m+20` (two lines: `m+36`), then 4 px | 2 px brackets, 6 px padding; 252 px of room per line |
| Row k (from 0) | top `t = m + 4 + msg + 45k`, 45 tall | a 1 px `border_dim` rule at `t` for k > 0 |
| Label | x 13..(word + 3), `t+2..t+15`; baseline `t+12` | the plate is 3 px past the word |
| Percent | right edge 284; the number's box `t+4..t+28`, baseline `t+23` | the % at 12 px on the same baseline, 1 px after the digits |
| Word plate | x 16, `t+16..t+30`; 4 px in (5 for warning), the mark, 4 px, the word, 6 px | then 6 px, the reset |
| Reset or share | after the plate, baseline `t+27` | at x 16 when there is no plate |
| Bar | x 16..284, `t+31..t+41` (critical `t+31..t+43`) | pace tick 2 px, `t+28..t+44` (critical `t+28..t+45`: 3 over, 2 under) |
| Band | `H-27-5-31 .. H-27-5` | 3.7, 7 |

PEAK: the gauge at `178..212, 13..37`; `PEAK 93%` from x 216, centred in the screen (baseline 28.5: 28 or 29 by scale). The lamp: 3.7.
The label: `[PLAN USAGE]` from x 9, centred in `18..35`, 97 px.

The pace legend (PACE TICK: TIME ELAPSED) is the widget's tooltip, as the guide says; the hover card shows it too.

## 9. Hover card

300 x (100 + 59n), plus the message (as the widget) and the guard's block (4 + 14 per line). The case is the hover part: no PEAK screen,
the label printed on the rail at 10 px, the lamp at the top right. From the main screen's top (`m = 29`), 6 px side padding:

| Part | Box | Notes |
|---|---|---|
| Message | as the widget | |
| Row k | top `t = m + 4 + msg + 59k`, 59 tall | label, percent (to a tenth), plate and reset as the widget's row |
| Pace line | `t+31..t+44`, baseline `t+41` | the pace in points at the left, a scoped limit's share at the right; `text_dim` |
| Bar | `t+45..t+55` (critical `t+57`) | every watched bar carries its cap tick while the link is up; the ticks as the widget's (critical `t+42..t+59`) |
| Guard | 4 px, then 14 px a line, baselines + 11 | GUARD ARMED and the caps (one line), or GUARD HOLDING, the limits over them and the resume time (two) |
| Legend | 4 px, then 12 px | a 2 x 12 tick in `text_bright`, 6 px, PACE TICK: TIME ELAPSED in `text_dim` |
| Band | the widget's, `H-11-5-31 .. H-11-5` | |

The hover card has no PEAK: its rows say more. It keeps the reset on every row, the scoped one too, because it has room for the share on the pace line.

## 10. Taskbar strip

### 10.1 The plate

| Taskbar | Plate (w x h, top) | Radius | Screen | Lamp hole | Type: key / value / bar |
|---|---|---|---|---|---|
| 48 | 308 x 32, at 8 | 8 | `9..285, 11..37` | `294..302, 20..28` | 14 / 16 / 24 x 8 |
| 40 | 308 x 32, at 4 | 8 | `9..285, 7..33` | `294..302, 16..24` | the same |
| 36 | 308 x 30, at 3 | 8 | `9..285, 6..30` | `294..302, 14..22` | the same |
| 32 | 268 x 27, at 2 | 7 | `7..248, 5..26` | `255..263, 12..20` | 12 / 13 / 20 x 7 |
| 30 | 268 x 25, at 2 | 6 | `7..248, 5..24` | `255..263, 11..19` | the same |

The widths are English. Another language's widest slot word can widen the plate, by an even number of px, and the screen with it
(3.11, 10.2); the case at each side stays as it is. From 150 % the plate is photographs; at 100 and 125 % `frame.py` draws it in
whole-pixel lines (its rubbed steel edge holds 3:1 on both taskbars).

### 10.2 The screen

One row, centred: 6 px padding (5 at 32 and 30 px), then `[5H]` 3 px, the value in a cell four digits wide set right, 3 px, the bar;
8 px (6); the same for `7D`; at least 8 px (6); the slot's box, at the right edge.

**The slot is one box** (Chris, 2026-12-18): the same size and in the same place in every state, and what it holds centred in it.

- **48 x 16 px in English, at every height**: x 231..279 of the strip at 48, 40 and 36 px (9.6 px after the 7D bar), x 195..243 at 32
  and 30 (7.2 px after it). Its top is the screen's top + 5 at 48 and 40 px, + 4 at 36; the 21 and 19 px screens of 32 and 30 px
  cannot centre it on whole pixels, so it stands 2 px (32) or 1 px (30) from the top and the odd pixel goes below, as `frame.py`
  stands the plate.
- Why 48: the room the readings leave is 49.6 px (49.2 at 32 and 30). An even box puts the 16 px thumb's middle on the box's middle on
  whole pixels; in a 49 px box it would be 0.5 px off.
- In another language the box widens by what the plate grew (3.11), and every word of that language has that one box: 66 px French,
  58 Spanish, 58 Turkish with the drafts. The plate grows by an even number of px, so the box stays even and the thumb keeps its
  middle on whole pixels in every language, as in English (Chris, 2026-12-22; 14.5): Spanish's widest word, OBSOLETO at 10 px, lacks
  8.6 px; grown by 9, its 57 px box put the thumb 0.5 px right of the middle.

| | Normal (live) | Warning | Critical | Old readings (stale, no link, rate limited) | No reading (no sign-in, loading) | Paused |
|---|---|---|---|---|---|---|
| Fill | `accent` | `warn` | `alert`, the bar 12 px (11) in a 3 px double border: 1 px line, 1 px gap, 1 px line, so the fill keeps the normal bar's 6 px (5) | `stale` | none, `--` | `accent` |
| Slot | the thumb, 16 px, centred, no outline | the `▲ WARN` plate fills the box | the `☢ CRIT` plate fills the box | the box's 1 px `stale` outline, the link's word centred in it: `STALE`, `NO LINK` or `WAIT` | the box, empty and unseen | the severity's plate, or empty |
| Lamp | the disc in `ok` | the disc in `warn` | the disc in `alert` | the link's `stale` shape (3.7) | the `stale` ring | the paused disc in the plate's colour, or `ok` with no plate |

- **The plates** fill the box, 48 x 16, in `warn` or `alert`: the mark (triangle 6 x 5 or trefoil 10), 2 px and the word in Plex 700
  11 .06, `plate_ink`, centred together, at least 3 px from each side. WARN, the widest, leaves 3.8 px at each side. Answer 2
  named STALE, NO LINK and WAIT; the plates follow the same rule so that nothing in the slot moves or changes size between states.
- **The outline of old readings** is the box's own 1 px edge in `stale`, 16 px tall (at 14 the mark of a capital, È or É, touches its
  top line); the word in Plex 600 11 .06, `stale`, centred, at least 4 px inside the line.
- **Centred:** a word's tracking follows its last letter too, so the box starts .06 em in (none once the tracking is 0, nor for the
  thumb), and the letters themselves stand in the middle. Measured in the figures: an outlined word's ink lies within 0.31 px of the
  box's middle; on a plate the word lies 3.78 px (WARN) and 6.09 px (CRIT) right of it, half of the mark and its 2 px gap (4 and 6), so
  mark and word are centred together within 0.22 px; the thumb's ink, 14 x 14 device px at 1x and 28 x 28 at 2x, has its middle on
  the box's at all five heights. `check.py` holds every strip to one box per height and language, an even number of px wide, on whole
  pixels, with the thumb in its middle, and the word, or a plate's mark and word, within 0.5 px of it across: the ink of the word (as
  the audit measures it in the browser) and the mark's box. By that measure the farthest is 0.35 px (WARN, its triangle and word, in
  English).
- A word too long for the box gives way (3.11): in English, NO LINK is set at 10 px with no tracking (at 11 px with none it needs 49.9,
  the box 48). The guard's hold dims the lamp to half its opacity (3.8).
- **The lamp matches the plate** (Chris, 2026-12-18, 14.3: the green light turns orange with WARN and yellow with CRIT, to match the
  plates; then every lamp, 3.7). [`kit.py`](kit.py) `reading_plate` asks the one rule, `plate_of`, which plate the reading shows; the
  slot draws it and the strip hands the same answer to its lamp (`LAMP_TONE`: `warn` with WARN, `alert` with CRIT), so the two cannot
  disagree, and the widget's and the hover card's lamps ask the same. Live with no plate stays `ok`. A paused lamp keeps its shape,
  the disc with a gap, coloured the same way. A lamp that is not live (stale, no link, rate limited, no sign-in, loading) is as it
  was.
- `check.py` holds every strip's lamp to its slot's plate, with every other lamp (3.7). Tried in memory on Pip, before the other
  lamps followed: the strip's lamp not told the plate, or `warn` and `alert` swapped, fail 56 strips each, every one with a plate.
- Not live, the screen's contents fade to 0.75, the box and its word with them (3.7).

A 2 px double border cannot be drawn on whole pixels: Chromium drew it as a solid 2 px frame, and a Pillow skin could not follow it either.

**Built in the skin (#78).** `usage_monitor/render/skins/overseer/strip.py` draws the strip from these numbers, laid out as the
browser lays the figures out (a key's and a value's width in fractions of a px).

- **Whole px.** Chromium paints each box of the figures (the brackets, the bars and their fills, the slot, the triangle and the
  trefoil) from whole CSS px, half up, at 2x as at 1x, and the words keep their fractions; their baselines are on whole CSS px
  too (the small key's 12 px line box stands at 9.5 and is set from 10). The skin does the same, as it puts the thumb beside LIVE
  (7). Measured against the figures, every state at all five heights on both taskbars in Boy and Pip: the brackets, the bars'
  outlines and the WARN plates are the figures' to the pixel at 1x and 2x; the fills and the thumb 98.8 %, the CRIT plates and
  the critical borders 99.7 %; every run's ink within half a px of the figures' in Pip.
- **The small plates at 200 %.** `frame.py` stands the 27 and 25 px plates (the 32 and 30 px taskbars) half a px lower at 200 %
  than at 100 % (5 device px over them, not 4), and the figures lay the screen's row out from 100 %'s places, so at 2x the row
  stands half a px over the middle of the hole there. The skin keeps the figures' row.
- **Under 30 px** a taskbar draws the 30 px strip at a smaller scale, so nothing is cut off.
- **A key** has the room the row leaves it with the slot's least gap: 18.41 px at 48, 40 and 36 px, 15.71 at 32 and 30 (5H takes
  17.8). A longer one closes its letters, then is cut; only the pseudo-locale needs either.
- **Another language** grows the plate by the same rule, from the catalogs' words (`strip.growth`): 18, 10 and 10 px in French,
  Spanish and Turkish, as the drafts here; 20 in the pseudo-locale, whose widest slot word (NO LINK's, at 10 px) lacks 18.3 px, so
  its box is 68 px (19 and 67 before the growth was even). `tests/test_skin_overseer_strip.py` holds the box even and the thumb's
  middle on the box's, where the skin places it and in its ink at 1x and 2x, at all five heights, in every language and the
  pseudo-locale. It holds the kit's copy of the rule to the skin's too (`check.py` holds the figures to the kit alone): the plate,
  the box and each slot word's step in English and the three drafts at all five heights; the rule at its edges, where in both a
  word or a lack at most 1e-6 px past an edge counts as within it, so float noise decides nothing; and what section 2 says NO LINK
  would cost at 11 px.
- **The pointer** brightens the screen as on the widget (look.HOVER_STEPS); the metal and the lamp stay. **The lamp is steady**:
  nothing reads the model's blink (the guide's 7).

## 11. Tray icon

A lightning bolt that fills with the session percent (Chris, 2026-12-18: the disc of candidate A was too plain, the thumb of
candidate B too detailed at this size; a bolt, squished, that fills in colour as usage rises). It is our own generic bolt. Three shapes
were then drawn side by side, and Chris chose the narrower, taller one, C3 (14.2, answer 6). Drawn pixel by pixel, alpha 0 or 255, at
16, 20, 24 and 32 px, per size and never scaled ([`kit.py`](kit.py) `TRAY_CUT`, `BOLT`, `PAUSE`, `TRAY_SIGN`, `TRAY_GLYPHS`,
`TRAY_STRIKE`, `tray_icon`; the shapes in [`tray.py`](tray.py)). It carries its own plate, so it reads on either taskbar. While
paused, a pause icon stands on the plate instead of the bolt (14.3).

- **The plate:** the whole square, its corners cut by whole pixels (16 and 20: 2, 1; 24: 3, 1; 32: 4, 2, 1), in `bg`, with a 1 px rim of
  the strip's rubbed steel, `frame.py` STEEL_LIT #8b8983: 4.66:1 on a dark taskbar, 3.15:1 on a light one.
- **The bolt** is drawn by hand for each size, row by row (`BOLT`, "#" for each pixel): two steps, tapering limbs with 1 px points, and
  a step in the middle that slants with them. Each limb has a long straight outer edge from its point to the far end of the step, about
  one pixel across for each row down, and a steeper inner edge, so it widens toward the step. The step is a band of whole rows, its two
  ends 1 px points. The lower limb is the upper one turned half round, pixel for pixel; no pixel meets the rest only at a corner. About
  0.7 to 0.8 as wide as it is tall (the first bolt was about 0.85), and centred on the plate.
  - Each size starts from C3's own rasterisation, the one Chris compared, and is only cleaned up. At 16 and 32 px it is that
    rasterisation as it is. At 20 one pixel is added, at (7, 14): the lower limb met the rest only at a corner there, and now it is the
    upper one turned round. At 24 each point gets back the row the rasterisation lost (the middle of that pixel fell 0.03 px outside
    the shape): 16 x 20, where the rasterisation was 16 x 18, 0.89, wider for its height than any other size.

  | Size | Bolt | Pixels | Width / height | Box (first..last pixel) | The step |
  |---|---|---|---|---|---|
  | 16 | 8 x 12 | 34 | 0.67 | x 4..11, y 2..13 | 2 rows (7, 8) |
  | 20 | 10 x 14 | 50 | 0.71 | x 5..14, y 3..16 | 2 rows (9, 10) |
  | 24 | 16 x 20 | 94 | 0.80 | x 4..19, y 2..21 | 4 rows (10..13) |
  | 32 | 18 x 24 | 132 | 0.75 | x 7..24, y 4..27 | 4 rows (14..17) |

- **It is the gauge.** It fills from the bottom in whole rows with the session percent, at least one row for any usage, every row at
  100 %: 13 %, 78 % and 93 % light 2, 9 and 11 rows of 12 at 16 px; 2, 11 and 13 of 14 at 20; 3, 16 and 19 of 20 at 24; 3, 19 and 22 of
  24 at 32. The lit part is the state's colour; the unlit part is that colour 40 % over `bg` (`TRAY_UNLIT`), so an empty bolt still
  shows: 2.08:1 to 3.21:1 on the plate, and the lit part 3.67:1 to 5.15:1 against the unlit one, over the five colours and `ok`, `warn`,
  `alert` and `stale`. The side bar of the first draft is gone: the bolt is the gauge.
- **The pause icon** (paused; Chris, 2026-12-18, 14.3: the bolt with a pause sign in its corner was too hard to read). No bolt and no
  corner sign: two upright bars alone on the plate, drawn by hand per size (`PAUSE`), wholly lit in the reading's colour, with no fill
  for the percent. Each is a row shorter than the bolt at each end, and the pair is centred on the plate on whole pixels. On `bg` the
  bars stand out 7.62:1 to 16.09:1 over the five colours and `ok`, `warn` and `alert`.

  | Size | Bars (each) | Gap | Pause (first..last pixel) | Pixels | The bolt's box |
  |---|---|---|---|---|---|
  | 16 | 3 x 10 | 2 | x 4..11, y 3..12 | 60 | x 4..11, y 2..13 |
  | 20 | 4 x 12 | 2 | x 5..14, y 4..15 | 96 | x 5..14, y 3..16 |
  | 24 | 5 x 18 | 4 | x 5..18, y 3..20 | 180 | x 4..19, y 2..21 |
  | 32 | 7 x 22 | 4 | x 7..24, y 5..26 | 308 | x 7..24, y 4..27 |

  A bar is about a fifth of the icon wide at every size (3 of 16, 4 of 20, 5 of 24, 7 of 32), so the icon has one weight at 100, 125,
  150 and 200 %; at 24 px, 6 px bars across the bolt's whole box were heavier than the rest.
- **The corner sign** (rate limited): an hourglass in the upper left corner on its own square of `bg`, 1 px wider all round. The
  glyph is 5 x 5 at (2, 2) at 16 px, 5 x 5 at (3, 3) at 20, 7 x 7 at (3, 3) at 24 and 9 x 9 at (3, 3) at 32. Its square covers 6 of the
  bolt's 34 pixels at 16 px, 3 of 50 at 20, 6 of 94 at 24 and 1 of 132 at 32 (Chris left this as it is, 14.2). The glyph is the
  bolt's lit colour, `stale`, on `bg`: 13.01:1 to 13.32:1 over the five colours.
- **The strike** (no link): a line from the plate's upper left corner to its lower right, 1 px at 16 and 20, 2 px at 24 and 32, with a
  1 px gap of `bg` along its upper right side where it crosses the bolt.

| State | The bolt | Besides |
|---|---|---|
| Live | `ok` | |
| Paused | none: the pause icon in its place, in the reading's colour, as live: `ok`, `warn` or `alert` (Chris, 2026-12-18, 14.2 and 14.3) | a critical reading turns the plate's rim `alert` too, as live |
| Stale | `stale`, the old reading kept | |
| No link | `stale`, the old reading kept | the strike, in `stale` |
| Rate limited | `stale`, the old reading kept | an hourglass, in `stale` |
| No reading (no sign-in, loading) | `stale`, unlit | |
| Warning | `warn` | |
| Critical | `alert` | the plate's rim in `alert` instead of steel: 12.86:1 on a dark taskbar; on a light one (1.14:1) the dark plate inside it outlines the icon, 17.95:1 or more |

Two states at once: not live wins (an old 93 % is a grey bolt, in a steel rim). Paused is not "not live" here: a paused reading keeps
its colour, and a paused critical one the yellow rim, so pausing still shows how near the limit is (Chris, 2026-12-18, 14.2, answer 5;
the colours as drawn agreed in 14.3); the percent itself is not drawn, as the pause icon has no fill. The severity is
the model's (`render/model.py` `severity_for`: the usage API's word, else 75 % warning and 90 % critical), as on the widget and the
strip. No trefoil on the tray: the rim carries critical, so the trefoil still means critical and nothing else (3.6).

**The states differ.** `check.py` holds every row of the figure, drawn as the figure draws it, to the pixel to the icon of its sample's
link at its sample's reading; it reads the link from the sample's status, not from the kit's own table, so a slip in either shows (tried
in memory on Pip: the paused warning and critical rows drawn as live, or the warning row at 13 %, fail at every size). It draws the five
link states (live, paused, stale, no link, rate limited) at 0, 1, 13, 50, 78, 93 and 100 %, and at each row's reading (paused draws
the same pause icon at every percent). Live and paused keep the reading's colour, so they are drawn at each of those
percents in each severity a reading can have there: the rule gives warning from 75 % and critical from 90 %, and the API's own word
wins over the rule. It holds any two link states, at any two of those readings, to `max(8, size² / 32)` pixels, as
`tests/test_skin_states.py` counts them; so paused against live at the same reading too, in each of the three colours. The closest,
the same in all five colours: 11, 17, 34 and 45 pixels at 16, 20, 24 and 32 px (floors 8, 12, 18, 32): stale and no link at 78 %, at
every size. Paused against live at the same reading differs by at least 58, 86, 174 and 280 pixels, in any colour and severity, and
against stale, no link and rate limited by at least 76, 116, 224 and 360. Tried in memory on Pip: paused drawn as the bolt again (the
live icon), 228 pairs fail, at every size.

**The figure** (`<id>-tray`) shows every state at its sample's percent (13 %; warning 78, critical 93, no reading none), and paused with
the warning and the critical reading (78 and 93 %, in their colours: the pause icon shows no percent), each under the live one, at 16,
20, 24 and 32 px, on a dark and a light taskbar, at 1x and at 8x.

**Built in the skin (#78).** `usage_monitor/render/skins/overseer/tray.py` holds the kit's tables, and
`tests/test_skin_overseer_strip.py` holds every icon of `check.py`'s sweep, and every row of the figure drawn from the app's own
sample model, to `kit.tray_icon`, pixel for pixel, in all five colours. The link is the model's status (no sign-in and loading are
no reading); the severity is the session row's own, so the tray marks no hold. A size the app does not ask for keeps the next
smaller drawing in the middle of a plate of its own size; past 32 px each px of the 32 px drawing, the strike's included, is a
square of whole px (64 px is the 32 px icon laid twice as large, to the pixel).

## 12. Dashboard

- The window is the frame's CSS case (`frame/dashboard/frame.css`, linked as it is) round the mock-up's layout of `frame/dashboard/demo.css`:
  a grid of 64 px, the rest, and 58 px rows, 8 px apart, 13 px from the top and bottom and 19 from the sides. The figures are 1200 x 760;
  the History page is drawn whole at 1200 x 990.
- **The header:** USAGE (Azeret 24, .14) over CLAUDE USAGE MONITOR (Plex 11, .14, `print_dim`); three gauge screens with 5H, 7D, FABLE 7D
  printed under them; LINK, the lamp and the LINK screen (the word and the thumb); DATA AGE and its screen; REFRESH, a key.
- **The main screen** holds the nav (seven pages, numbered, the open one bracketed, 36 px items over a 1 px `border` rule) and the page.
  The row ends in a small trefoil at each end, the plate's drawing (7) 14 x 14 in `border`, centred on the row 16 px in from its sides
  (Chris, 2026-12-23, #138: they took the place of 14 px squares outlined in `border`, at the same size and place, so nothing else in
  the row moved; the sub-tabs, #126, draw none). Under Windows' contrast themes they are drawn in the system's text colour, as the
  squares' outline was; in a window 800 px wide or less neither shows, as before.
- **The footer:** DATA HEALTH printed, four cells (LINK, UPDATED, SOURCES, UNPRICED), then the knob, ACCENT and the five keys.
- **Overview:** the guide's eight cards, 10 px apart, in three columns. The limit card's severity word is a plate at the top of its chips (it
  needs a place in the app's markup).
- **The Overview's sub-tabs, as built (#126):** ALL, 5H, 7D and FABLE after the title, on its line, before the head's rule: Plex 600 at
  11 px, .10em, 12 px apart, their foot 2 px above the title's, every word in `text`; the chosen one between two 2 px strokes in `text`
  with 3 px of padding, an unchosen one with 5 px of padding a side (7); the pointer on an unchosen tab only brightens its word
  to `text_bright`, as it does a nav item's, and nothing moves (Chris, 2026-12-24: the strokes mark the chosen tab alone). The
  focus ring is the page's (2 px `accent`, 2 px out). The head stays 24 px tall: outside English a
  sentence that needs two lines beside the row takes lines of 12 px, and in a window narrower than 1000 px English's stays beside the row
  in two such lines, where another language's goes under the title as it did. On 5H, 7D or FABLE the limit card of that window is
  bracketed: 2 px strokes in `text` at its two sides in place of its 1 px edge there, its padding 1 px less, so nothing in it moves;
  on 7D the weekly card alone.
  On 5H and FABLE the cost card's chart half is the limit's pace line (the usage service's readings), which goes grey with the limit
  cards when the sign-in has expired; the cost, cache and model mix the PC counted keep their colours. Under Windows' contrast themes
  the chosen tab is a plate in the system's Highlight and the chosen limit card has a 2 px Highlight edge inside its strokes (every
  look's).
- **Severity:** a warning and a critical card (3.6). The header gauges show 78 and 93 %, with nothing on their faces (14.8): the
  critical card's plate carries the trefoil, and the LINK lamp lights in `alert`, the worst plate's colour, as every lamp does (3.7).
- **The sign-in expired:** only what the usage service said goes grey, and there all of it does: the three limit cards, WHERE THE WEEK WENT,
  the header's gauge screens, the LINK screen, the DATA AGE screen and the health cells LINK and UPDATED, with a hollow lamp: the age
  is the age of the service's reading. What the PC counted keeps its colours: cost, cache, model mix, burn rate. The message, in `stale`
  between brackets, takes the sub-line's place, and does not fade. This is Starbase's rule of 2026-12-17, applied here.
- **The old readings fade** as the desktop's do (3.7): the grey screens' contents to 0.75; the old cards, which stay on the live main
  screen, to 0.75 in Boy, Rocket and Tesla, 0.85 in Hot Rod and 0.93 in Pip, the lowest at which their words keep 4.5:1.
- **History**, the dense page (Chris, 2026-12-18: fine, it is a dense page in every skin): EVERY DAY (the year in cells of 16 px, five levels: `track`, then `accent` at 30, 55 and 78 % over `track`,
  and `accent`; today outlined 1.5 px in `text_bright`), DAILY · LAST 30 DAYS (outlined columns as on the Overview, today filled, the
  average as a dashed `text_bright` line), LAST 7 DAYS (a table, today's row inverted), WHEN YOU WORK (weekday by hour, the same five
  levels), STREAKS AND RECORDS. The numbers are the app's dev data (`history.json`).
- **The two pages' numbers do not agree.** The Overview's are Starbase's invented sample (`samples.py`), so the themes compare side by
  side; History's are the app's dev data. Both happen to say TODAY $32.01 and TOP $61.62, but the Overview's seven days are $226 and
  History's $280.28, and the 30-day columns differ.
- **The opening plays on this case** (#81, option B as Chris approved it on 2026-12-23; the app's, not drawn in a figure here). Before
  it, once the case is in (its keys drawn, every picture of it in and its print's fonts loaded: until then the window is dark, then
  shows the bare plate in one step once the plate's own pictures are in, so nothing of the case fills in piece by piece, 14.7), the
  curtain is the same case, dark: every screen's face in `bezel`, the LINK lamp's lens out (`led_off`), the page and the readings
  undrawn. A switch into the look from another holds the same way from the switch on (14.7). The opening goes up once the access
  screen's collar and the screens' grain are in too. Then the main screen powers on to the hack's dump on its own glass (its own fade
  and corners, #133, so nothing of it changes at the hand-over; the 1 px its collar laps onto the glass stays the collar's, and so
  does each covered small screen's; the page waits undrawn under it until the hand-over, since where the screen cuts the page at its
  edge the page lies on that px), and an access panel stands in DATA HEALTH's box: ACCESS CODE REQUIRED printed on the metal as its
  small screen's label, the small screen (354 x 52 in its own collar, the `access` part, 5) and TRIES printed above four of the case's
  lamps (3.7: the one exception to the lamp's colour). Where the panel would stand too near the knob group (a window narrower than
  1183 px: the fourth lamp's ring meets the knob's at 1175 px, and Chris chose 8 px more, the lamps' own ring spacing, 14.7; and
  always at 1000 px or less, where DATA HEALTH is not shown) the knob, ACCENT and the keys wait under it. At 2.15 s the panel gives
  DATA HEALTH (and the knob group) back in one step, and the instruments come on as the overlay fades. Nothing on the metal moves,
  lights or changes while it plays: between the opening's last frame and the dashboard at rest only the panel's box changes (4.8 % of
  the case's pixels at the default window).

## 13. The palette

[`overseer.json`](overseer.json) is a draft of the app's theme file, read by the app's own loader (`themes._read_theme`), so a figure is
never drawn from a file the app would refuse. Its colours are the guide's round 3, but for Rocket's two tones and two `screen_hi`
(below); the case's greys are the darker set. Ticket #75 moves it
to `usage_monitor/themes/` with its tests.

[`check_palette.py`](check_palette.py) runs the guide's palette rules with `usage_monitor/themes/colour.py`: 14 for the case and 43 for each
colour, and two the mockups added for each colour (`alert` as words, for the hover card's GUARD HOLDING; `ok` on the frame, for the
knob's lit tick), **239 rules: 238 hold, 1 accepted, 0 fail.** The accepted one is the guide's: Boy's text is 8.68 dE from Nostromo's
amber text (floor 12), Chris's choice.

**`screen_hi` is the brightest pixel the screens draw.** `check.py` draws every kind of screen bare (widget, hover card, strip, PEAK,
gauge, health cell, the dashboard's main screen) and holds `screen_hi` to the brightest pixel it finds. Boy's and Rocket's had been read
from a probe page that had lost the grain (#31270f and #4d1815; the guide's `screen_hi_source` says so); drawn with it they reach
#413722 and #542a29, and those are recorded now. Boy passes every rule on its new point. Rocket did not: its words fell to 4.23:1 and its
fills to 2.78:1, and one word on the figures (`RST SAT 4:12 PM` on the hover card) measured 4.497:1, which the check's old 0.005 of
slack let through. So Rocket's two tones were lifted in lightness alone, by the guide's own recipe (words to 4.55, fills to 3.05 on
`screen_hi`): `text`, `text_dim` and `ok` #f2716c to #f97872 (2.5 dE), `accent` #d9414c to #e24953 (2.8 dE). Chris kept these lighter
tones (2026-12-18). The guide still has the old values. Pip, Hot Rod and Tesla already held their brightest pixel.

**A grey screen's brightest pixel** is #404141 in all five (the grey screen is the same in each). `check.py` draws every kind of screen
grey as well and finds it; the fade of what is not live (3.7) is measured against it.

| Rule (floor) | Boy | Pip | Rocket | Hot Rod | Tesla |
|---|---|---|---|---|---|
| `text_dim` on `screen_hi`, words (4.5) | 6.70 | 4.55 | 4.57 | 4.62 | 4.64 |
| `stale` on `screen_hi`, words (4.5) | 7.64 | 4.94 | 7.88 | 5.59 | 7.55 |
| `text` on its worst surface (4.5) | 5.07 | 6.04 | 5.52 | 4.98 | 5.61 |
| `accent` on `screen_hi`, a fill (3) | 6.70 | 5.52 | 3.05 | 4.62 | 3.93 |
| `warn` on `screen_hi`, a plate or a large number (3) | 4.55 | 3.81 | 6.08 | 4.31 | 5.82 |
| `alert` on `screen_hi`, words (4.5; as a graphic, 3) | 9.24 | 5.96 | 9.52 | 6.76 | 9.12 |
| dE `ok` / `warn` (25) | 34.80 | 110.86 | 54.25 | 92.66 | 117.11 |
| dE `ok` / `alert` (25) | 36.87 | 76.25 | 89.35 | 119.20 | 134.16 |
| dE `warn` / `alert` (25) | 70.62 | 40.67 | 40.67 | 40.67 | 40.67 |
| dE `stale` / `text_bright`, the nearest live role (25) | 28.36 | 34.29 | 32.15 | 28.36 | 27.62 |
| `plate_ink` on the `accent` plate (4.5) | 11.43 | 14.56 | 5.09 | 10.83 | 6.93 |
| `plate_ink` on the `warn` plate (4.5) | 7.76 | 10.03 | 10.14 | 10.12 | 10.27 |
| `plate_ink` on the `alert` plate (4.5) | 15.75 | 15.72 | 15.88 | 15.85 | 16.09 |
| `ok` lamp on the bezel (3) | 11.40 | 14.55 | 7.55 | 10.74 | 8.00 |
| `warn` and `alert` lamp on the bezel, a reading with a plate (3) | 7.74, 15.71 | 10.03, 15.71 | 10.03, 15.71 | 10.03, 15.71 | 10.03, 15.71 |
| `ok` on `frame`, the knob's lit tick (3) | 6.51 | 8.31 | 4.31 | 6.13 | 4.57 |
| dE to the nearest Nostromo text (12) | 8.68, accepted | 48.74 | 37.17 | 44.22 | 23.78 |

The case: `print` on `frame` 9.87; `print_dim` on `frame` 6.92; `frame_hi` on a dark taskbar 6.16; `frame` and `frame_lo` on a light one
10.25 and 15.36; the seven greys neutral, the two inks within 4 of neutral.

On the figures themselves (`check.py`, against what lies behind each word's ink, with no slack under the floor), the lowest are: on a
screen, Rocket's `RST SAT 4:12 PM` on the hover card at 4.866:1; printed on the metal, CLAUDE USAGE MONITOR at 5.813:1; faded on a
grey screen, `PEAK 13%` at 4.545:1 (#abadae on #404141, all five); on the old cards, SESSION at 4.508:1 (Pip, 0.93) and 4.510:1 (Hot Rod, 0.85).

## 14. Decided here

What the guide left open or did not cover, and what these mockups chose. Chris reviewed them on 2026-12-18 (14.1), and the second
round the same day (14.2), and followed it up the same day (14.3). On 2026-12-21 he answered the skin's QA (14.4), on 2026-12-22
the strip's (14.5), on 2026-12-23 he chose how the dashboard's opening looks (14.6), on 2026-12-24 he answered three
questions on the opening as built (14.7), and he took the faint trefoil off the gauges on 2026-12-23, which these figures
follow since 2026-12-24 (14.8). What his answers did not settle is still his to keep or change.

1. **The widget does not grow when critical** (2). The guide's 263 px critical widget is 261.
2. **The strip keeps one width per height and language** (2, 3.11, 10), with one slot for one mark: the thumb, WARN, CRIT, or the link's
   word while the readings are old (STALE, NO LINK, WAIT). The guide's strip had no mark when normal; the slot would be empty in the
   commonest state, so the thumb stands there. The link's word is there because the 8 px lamp alone cannot tell the three apart (3.7).
   After the review the slot is one box, 48 x 16 in English, the same in every state (10.2).
3. **The hover card** (9): the guide only proposed it. Rows with the exact percent and a pace line, the guard's lines, the pace legend and the band.
4. **Where the guard shows** (3.8): the band's third cell on the widget, a plate in the hold; the CAP plate and the cap tick on a held row; every
   live lamp (strip, widget, hover card, and the dashboard's LINK lamp since #130) dimmed to half its opacity (14.3; at first a bar across the strip's lamp). The guide put GUARD in the hover card's title; the title is printed metal here, so the word went onto the screen.
5. **Words** for sign-in refused and no link, which the guide did not have (3.7). The rest are the guide's 6.2.
6. **Not live turns every screen grey** (3.4, 3.7): the guide drew only stale; offline, rate limited, no sign-in and loading follow it. Paused keeps its colours.
   After the review the grey screen's contents also fade, to 0.75.
7. **The lamp's shapes at 1x** (3.7): the guide's marks, fitted to a 6 px disc. On the strip the slot's word carries the difference.
8. **The tray** (11): first the guide's disc with a bar for the percent (candidate A) and the thumb in the live state (candidate B). After
   the review: a bolt that is the gauge, on a plate rimmed in the strip's steel; colour, a corner sign or a strike for the state; the
   rim in `alert` for critical. Digits at 24 px lost in Starbase, so there are none. After round 2 (14.2): the narrower, taller bolt
   (C3), and a paused reading in its own colour, the rim yellow when it is critical. After the follow-up (14.3): paused shows a pause
   icon instead of the bolt, in those colours; the corner sign is rate limited's hourglass alone.
9. **The stale dashboard** greys only the old readings and their age (12), Starbase's rule, where the guide greyed the whole page.
10. **The dense page** is History (12), drawn in Overseer's card grammar.
11. **`text_fx` and `transparent_bg`** (3.10): the guide proposed the lips and backings; `text_fx` off taking the texture away is new.
12. **Names in the theme file** (13): the case's `ink` and `ink_dim` are `print` and `print_dim`, and the plate's ink is `plate_ink`. The frame's
    CSS reads `--ink` as the colour of its print, so a theme token called `ink` would print the labels dark. The case gains `inside`
    #0a0908, the frame's hollow. The guide's codes (BOY, PIP, RKT, ROD, TSL) are left out: the app's sidebar takes the first three letters of each id.
13. **The fonts** are in `fonts/` until ticket #76 brings them to the app.
14. **The knob's lit tick is `ok`**, not `accent` (4): Rocket's accent is under 3:1 on the frame grey. The tick still takes the chosen key's colour.
15. **Rocket's tones and two `screen_hi`** (13): Boy's and Rocket's brightest points measured again with the grain; Rocket's words and fills
    lifted 2.5 and 2.8 dE to hold on it. The guide has the old values. Chris kept the lighter tones (14.1, answer 1).
16. **A message that does not fit breaks after its dot** (3.11), onto two lines, and the outline of old readings on the strip is 16 px tall (10.2).
17. **The severity plates fill the slot's box too** (10.2). Chris's answer 2 named the outline of STALE, NO LINK and WAIT; the WARN and
    CRIT plates take the same 48 x 16 box, their mark and word centred together, so nothing in the slot moves or changes size between
    states. Before, they were 14 px tall and as wide as their word. Chris: it looks awesome (14.2, answer 1).
18. **The box is 48 px, not the 49.6 px room** (10.2), so the thumb's middle is the box's on whole pixels. Its padding (3 px on a plate, 5 in
    the outline) is what a word needs; the plate grows for a language by what its widest word still lacks against the box. With the
    drafts that moves the other languages by 1 px: French 326 at 48 px (was 325), Spanish 317 / 277 (was 318 / 278), Turkish 318 / 278
    (was 319 / 279). English keeps 308 and 268. Since the growth is even (item 22), Spanish is 318 / 278 again.
19. **The fade of what is not live** (3.7): 0.75 on every grey screen, the lowest that keeps 4.5:1; the dashboard's old cards, which are
    on the live main screen, fade less in Pip (0.93) and Hot Rod (0.85), where 0.75 would put their words at 3.50 and 3.91:1. Chris
    kept them as drawn (14.2, answer 8).
20. **Every lamp lights in its reading's plate colour** (3.7, 10.2; 14.3): `warn` with a warning plate, `alert` with a critical one,
    the widget's, the hover card's, the strip's and the dashboard's, from the one rule that picks the strip's plate (`plate_of`).
    Before, a live lamp was `ok` whatever the reading.
21. **The thumb beside LIVE is centred in its cell's empty room** (7; 14.4). Chris named the widget's band; the same rule moves it in
    the hover card's band, the dashboard's LINK health cell and the header's LINK screen. The header was one line already, but its
    thumb stood just after LIVE with most of the screen empty. The least room beside it is the cell's padding, 6 px each side (3.11).
    Before, its ink stood 9 or 10 px after the word.
22. **The plate grows by an even number of px** (3.11, 10.2; 14.5): what a language's widest slot word still lacks, rounded up, so the
    slot's box stays even and the 16 px thumb's middle is the box's on whole pixels in every language, as the 48 px box keeps it in
    English. A rule, not a case for one language: with the drafts only Spanish moves, as it lacks 8.6 px and grows 10, not 9
    (318 / 278, a 58 px box, not 57); French's 18 and Turkish's 10 were even already. In the app the pseudo-locale moves too, from 19
    to 20 (10.2).
23. **The dashboard's opening plays on the case** (12; #81, option B, 14.6): no metal of its own, the case's instruments dark, the
    access panel in DATA HEALTH's box and the knob group waiting under it where the panel would stand too near it (14.7), the
    curtain the same dark case. The guide's 7.1 drew the opening on a plain grey plate of its own; on the case, the hand-over
    changes only the panel's box.
24. **The opening's small screen has a collar of its own** (5; 14.6): the `access` part, drawn with `frame/build_parts.py` from the
    same photographs as a gauge's collar, whole (360 x 58), with the health cells' light and dirt.
25. **The try lamps count tries** (3.7; 14.6): lit in `ok` whatever the reading, the one exception to every lamp lighting in its
    reading's plate colour (item 20).
26. **Boy leads the five colours and is the default** (#132; Chris, 2026-12-23): Boy, Pip, Rocket, Hot Rod and Tesla, and wherever
    the two names stand together, Boy comes first. The name check (#84) found that side by side in the old order they read as
    another product's registered name; Boy's amber is the colour Chris likes best. Each key keeps its own pictures, cut where it
    stood in the approved picture (`frame/build_parts.py`, `KEYS`): no part is cut again.
27. **The chosen sub-tab is marked by its strokes alone** (7, 12; #126): Chris, 2026-12-23, on #126: the two
    2 px side strokes and the word both in `text`, never `text_bright`, and every tab keeps the strokes' room so no word moves. The
    approved figure drew the chosen tab and its strokes in `text_bright` and the unchosen tabs 4 px narrower.
28. **The pointer only brightens an unchosen sub-tab's word** (12; #126): Chris, 2026-12-24, on #126: to `text_bright`, as the
    pointer brightens a nav item's word, so the side strokes mark the chosen tab alone. Before, the pointer drew the unchosen
    tab's strokes in `border_dim`, and for a moment two tabs looked bracketed.

### 14.1 Chris's answers, 2026-12-18

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | Rocket's words: the lighter tones (#f97872, #e24953) or the guide's | A: the lighter ones | settled; nothing to change (13) |
| 2 | The strip's slot for old readings | the frame round STALE, WAIT and NO LINK the same size and place for every word, the word centred; the thumb clearer, centred where the frame is | one box, 48 x 16 (10.2); a new thumb (7); the plates fill the box too (14, item 17) |
| 3 | Other languages: a wider strip where words do not fit; French and Spanish drop the hold's countdown | yes | settled as drawn (3.11) |
| 4 | The faint trefoil on the gauges in warning | B: critical only; the trefoil means critical and nothing else, on every screen | gone in warning, on the widget and the dashboard (3.6, 7) |
| 5 | The tray: candidate A (disc and bar) or B (the thumb when live) | neither: A too plain, B too detailed; a bolt, squished, that fills in colour as usage rises | the bolt (11) |
| 6 | The knob's lit tick in each colour's `ok` | yes | settled (4) |
| 7a | The guard in the widget's band: ARMED, or HOLD and the time left on a yellow plate | yes | settled (3.8) |
| 7b | A row over its cap gets the CAP plate | yes | settled (3.8) |
| 7c | Not live: every desktop screen grey, its reading kept | yes, and fade the screen's contents so it is less bright and the texture shows | the fade, 0.75 (3.7) |
| 7d | History as the dense page | fine: a dense page in every skin | settled (12) |

### 14.2 Chris's answers to round 2, 2026-12-18

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | The strip's slot: one box, 48 x 16 in English, the same in every state, with the WARN and CRIT plates filling it too | it looks awesome | settled (10.2; 14, items 17 and 18) |
| 2 | The new thumb: A as drawn, or B or C | A | settled (7) |
| 3 | The bolt at low usage, mostly dark: the unlit part at 40 % over `bg`, or brighter | A: keep 40 % | settled (11) |
| 4 | Warning on the tray by colour alone (Boy's `ok` and `warn` the nearest pair, 34.80 dE) | yes | settled (11) |
| 5 | Paused on the tray: in `ok` whatever the reading, as drawn, or in the reading's colour with the pause sign | B: the reading's colour | a paused warning in `warn` and a paused critical in `alert`, with the sign, the critical one in the yellow rim; two new rows in the tray figure; `check.py` holds paused against live at the same reading in every colour (11) |
| 6 | Three small tray things: the corner sign covering part of the bolt at 16 px, an old 0 % looking like no reading, critical's yellow rim on a light taskbar; and the bolt's shape, C1 as drawn or C2 or C3 | leave the three as they are; the bolt: C3, now that he saw them side by side | the bolt redrawn by hand per size as C3, narrower and taller (11); the three as drawn |
| 7 | The trefoil on critical alone, on every screen | looks good | settled (3.6) |
| 8 | The dashboard's old cards fading less in Pip (0.93) and Hot Rod (0.85) | A: as drawn | settled (3.7; 14, item 19) |

### 14.3 Chris's follow-up, 2026-12-18

| # | What he looked at | What he said | What changed |
|---|---|---|---|
| 1 | Paused on the tray: the bolt in the reading's colour with a pause sign in its corner | replace the bolt with a pause icon, it is too hard to read as it is; the colours agreed | a pause icon alone on the plate, drawn by hand per size, no fill for the percent, in the reading's colour (`ok`, `warn`, `alert`); the corner sign is the hourglass alone (11) |
| 2 | The colours as drawn | agreed | a paused critical reading keeps critical's yellow rim, as live (11): settled |
| 3 | The strip's lamp, the light at its right end | question 1 looks real good, with one small change: the green light should turn orange in WARN and yellow in CRIT, to match the plates | the lamp lights in `warn` with the WARN plate and `alert` with the CRIT plate, from the same decision as the plate; live and normal stays `ok`; the lamps that are not live are as they were; `check.py` holds it (10.2; 14, item 20) |
| 4 | Every other lamp: the widget's, the hover card's, the dashboard's | let's make sure all the lamps match up | every lamp lights as the strip's, from the one rule that picks the strip's plate (`plate_of`): `warn` with a warning plate, `alert` with a critical one, `ok` with none; paused keeps its shape; not live is as it was; `check.py` holds every lamp to its own surface's plates and the lamps of one reading to one another (3.7; 14, item 20) |
| 5 | The guard's hold on the strip: an `alert` bar across the lamp, which now merged with the yellow lamp | the bar makes no sense on the metal frame; keep the lamp matching the CRIT plate, and drop its opacity by 50 % on a hold instead | no bar; on a hold every lamp (strip, widget, hover card) keeps its colour at half its opacity (3.8) |

### 14.4 Chris's answers to the skin's QA, 2026-12-21

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | The pointer response: the widget's screens brighten in two steps while the pointer is on it | OK. And the thumb: it should be centred in the empty space in its frame; it stood along the bottom of the cell, too close to LINK and LIVE | the thumb is centred in the room the words leave in their cell, across and down (7); in the widget's and the hover card's band, the dashboard's LINK health cell and its header's LINK screen (14, item 21); `check.py` holds the figures to it, `tests/test_skin_overseer.py` the skin |
| 2 | The hover card covering the widget at high scaling on a 1080p screen (their two heights together are more than the work area) | fine as it is | settled; nothing to change |
| 3 | Every printed word translated, the title included | yes | settled; nothing to change: the skin prints the catalog's words, `[PLAN USAGE]` with them (3.9) |

### 14.5 Chris's answers to the strip's QA, 2026-12-22

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | Keep the full translated WARN and CRIT words (ATTENTION and CRITIQUE, AVISO and CRÍTICO, DİKKAT and KRİTİK), which widen the strip by 9 to 18 px | keep them for now; the translators can still shorten them | settled; nothing to change (3.11; 15, other languages) |
| 2 | Round Spanish's 57 px slot box up to an even 58 px, so the thumb sits exactly in the middle | yes: 58 px, the thumb exactly in the middle as in English; the strip grows 10 px in Spanish instead of 9 | made a rule: the plate grows by what the widest slot word lacks, rounded up to an even number of px (3.11, 10.2; 14, item 22). Spanish 318 / 278, a 58 px box; French and Turkish as they were; the app's pseudo-locale 20 px, not 19. `check.py` holds the box even in every language, `tests/test_skin_overseer_strip.py` the skin's box and the thumb's middle |

### 14.6 Chris's choices for the dashboard's opening, 2026-12-23

The opening's three rounds of frames (#81, #84), as built:

| Round | What he chose | Where |
|---|---|---|
| 2 | The picked word marked with a thin box in `text`, not the accent, the word in `text`; ACCESS CODE REQUIRED printed on the metal as the small screen's label; the small screen's three lines, a miss's line with the word and its letters in place, the last CODE ACCEPTED; four lamps with TRIES printed above them, only their lenses lighting, in `ok`; the dump's three columns each in an address range of its own (C1A0, 7E40, 3B10), `~` in the junk in place of `\|`; the guide's timings | 3.7; 14, item 25; the app's 7.1 |
| 3 | A: the opening on the dashboard's own case, its small screens dark and its lamp out, the big screen on the main screen's glass, the access panel in DATA HEALTH's box giving it back in one step at 2.15 s, the knob group waiting under it where it reaches it; the curtain the same dark case; a collar of the case's for the small screen | 5; 12; 14, items 23 and 24 |

### 14.7 Chris's answers on the opening as built, 2026-12-24

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | The knob group's reach while the opening plays: keep 1175 px, just above which the fourth try lamp's ring and the knob's all but touch, or let it wait below 1183 px | below 1183 px: then the knob's ring never stands nearer the fourth lamp's than the lamps' rings stand to each other (8 px); the default window (1184) does not change | the knob group waits in a window narrower than 1183 px, under the curtain too (12) |
| 2 | The curtain on a first open: the bare plate until the case is complete, then the dark console, or the console from the start | the bare plate, then the console, as built | settled; the bare plate itself filled in piece by piece when its pictures were slow, so the window now stays dark until they are in and the plate comes in one step (12) |
| 3 | A switch into Overseer from another look while the opening waits for the case (its fonts and pictures): the page in the look's case, as built, or the dark console | the dark console, as a first open shows it | a switch to the look raises the curtain with the switch, so the window is dark, then the bare plate, then the console, until the opening goes up; the frame with the look's sheet in and no case yet, which came first, is covered too, and so is a switch back to the look after leaving it before its script had come (#81's review); any other way out takes the curtain away as on a first open: at once if the look's script has come, else as soon as it comes (12) |

### 14.8 Chris's answers on the gauges' trefoil, 2026-12-23 and 2026-12-24

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | The faint trefoil on the face of a critical gauge, which the name and IP check (#84) singled out | take it off (2026-12-23): the needle stands in the critical arc, the plates carry the trefoil and the lamp lights in `alert` | gone from the widget's PEAK gauge and the dashboard's three gauges in the app (#131); the CRITICAL and CAP plates keep theirs (3.6, 7) |
| 2 | These figures, which still drew it | the kit follows the app (2026-12-24) | `kit.py`'s gauge lays no trefoil and `overseer.css` has no rule for one; `check.py` finds every trefoil on a plate, one per critical card on the Overview; the figures built again (3.6, 7, 12) |

### 14.9 Chris's answer on the tab row's ends, 2026-12-23

| # | The question | Answer | What changed |
|---|---|---|---|
| 1 | The small square at each end of the dashboard's tab row, which the name and IP check (#84) asked about with a picture of both: keep or drop | swap them for small radiation symbols | each end is the plate's trefoil, 14 px in `border`, where the square stood (#138; 3.6, 7, 12); `tests/test_webui.py` holds the two in every colour and under a contrast theme |

## 15. Left open

- **The kit's figures** (`frame/dashboard/demo.css`, `.d-nav .ico`) still end the tab row in squares; the app draws the trefoils (#138,
  14.9). `check.py` reads the figures, so it still finds the trefoil on the plates alone.
- **For Chris to look at:** the thumb in the middle of its cell's empty room (7; 14.4, answer 1), and the header's LINK screen, which
  moved by the same rule though he named only the widget (14, item 21).
- **Approved by Chris on 2026-12-18:** the pause icon that replaces the bolt while paused (11), every lamp in its reading's plate
  colour (3.7) and the hold dimming the lamp (3.8), all from his follow-up (14.3); and C3 as drawn by hand at each size (11: at 16 and
  32 px the rasterisation he compared, at 20 one pixel more, at 24 a row more at each point).
- **No figure draws a paused dashboard.** Its paused lamp splits evenly at 2x (5, 4, 5 px) but not at 1x (2, 2, 3: a 7 px fill cannot
  split evenly round a 2 px gap); a 1 px gap at 1x, or a paused Overview figure, would settle it.
- **No figure draws a paused lamp with a plate:** the paused samples of the widget, the hover card and the strip read normal, so their
  lamp is `ok` with its gap; only the tray figure has a paused warning and a paused critical reading. The rule lights them as live
  (`warn`, `alert`); a paused warning and critical figure would let `check.py` hold them too.
- **Settled by the follow-up** (14.3): paused in its reading's colour, and a paused critical reading in critical's yellow rim, as live
  (the colours as drawn are agreed; the other way, a steel rim, is gone).
- **Settled in round 2** (14.2), what the first round left for Chris to look at: the slot's one box (10.2) and the severity plates in it
  (14, item 17); the new thumb (7); the fade (3.7), and the dashboard's cards fading less in Pip and Hot Rod (14, item 19). And the
  bolt's own questions (11): its shape (the first was squished to about 0.85; a chunkier and a narrower one were drawn beside it, and
  Chris chose the narrower one, C3); at low usage it is mostly dark (13 % lights 2 of 12 rows at 16 px), with the unlit part kept at
  40 % over `bg` (brighter shows the empty bolt better but weakens the edge of the reading); critical's yellow rim on a light taskbar
  (1.14:1; the dark plate gives the outline), left as it is; warning by colour alone (Boy's `ok` and `warn` are the nearest pair,
  34.80 dE), kept; paused, now in its reading's colour; the corner sign covering part of the bolt at 16 px (6 of C3's 34 pixels; 9 of
  the first bolt's 42) and an old reading of 0 % looking like no reading, both left as they are.
- **No approved picture** of the case yet for the hover card, the strip's thin steel edge and the pressed keys (frame README).
- **Other languages.** Chris accepted the way they give way (14.1, answer 3). The rooms (3.11) were sized with draft words borrowed from
  the shipped catalogs; the real ones come with #76. With the drafts, French widens the strip by 18 px, and the hold's countdown would go
  in French and Spanish, and in Turkish too (MOLA 2SA 14DK needs an 84.5 px plate of the 80; found when the skin was built, #77).
  Chris kept the full translated WARN and CRIT words for now (14.5, answer 1): shorter words for the slot are the other way, for the
  translators to weigh against a wider strip.
- **The guide's open items** that these figures do not settle: the trefoil's proportions against ISO 361 (item 31), the stale grey
  (34), the switch's word and place (8), and the stale plateau as a checked colour (24: it is in `extras.screen_texture`, unchecked;
  the figures' check reads it on the page, and finds the grey screen's brightest pixel). The thumb on the tray (32) is settled: no
  thumb on the tray, the bolt. So is the 16 px thumb (23): redrawn in round 1, and Chris kept it in round 2 (14.2, answer 2).
- **The Pillow and CSS textures** still differ as the guide's 4.7 says (item 28). The pictures here are CSS.
- **Not drawn:** the Limits page, the other four pages, the controls, focus and hover states and the motion. The dashboard's opening
  (#81) is built in the app on this case (12; 14.6), with no figure here.
- **Seen in headless Chromium only**, at 1x and 2x pictures of the metal. Not on a real taskbar or in the app's window.

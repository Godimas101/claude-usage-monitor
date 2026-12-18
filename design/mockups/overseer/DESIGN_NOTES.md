# Overseer: design notes and the drawing recipe

The numbers behind every figure of [`final.html`](final.html), for the Pillow skin (#77, #78) and the dashboard's stylesheet (#80).
Overseer is one look in five colours: Pip (the default), Boy, Rocket, Hot Rod and Tesla. One weathered grey case holds every
surface; only the screens change colour. Chris approved the case on 2026-12-17, in parts ([`frame/`](frame/README.md)). Everything
on the screens was drawn after that, from the style guide's round 3 and the decisions in the ticket (#74). Chris has not reviewed it
yet. [`README.md`](README.md) says how to build, look at and check the figures.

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
| [14](#14-decided-here) | What these mockups decided that the guide did not |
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
  widget's and the hover card's height, the strip's width, every word against the model.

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
| its width by language | grows by what the language's widest slot word lacks (3.11): with the drafts, 325 / 286 French, 318 / 278 Spanish, 319 / 279 Turkish | Starbase: 8 px at most |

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

- It must hold both readings at 100 % and the widest English mark at full size, the warning plate with its triangle. Measured in the
  figures, that is 274 px of content at 48 px (6 + 99.4 + 8 + 99.0 + 8 + 47.8 + 6), so a 276 px screen (x 9..285). The case adds 9 px
  at the left and 23 at the right, for the lamp: 9 + 276 + 23 = 308.
- At 32 and 30 px the type is smaller (12 and 13 px): a 241 px screen (x 7..248), and 7 + 241 + 20 = 268.
- NO LINK is wider than WARN; it gives way to 10 px in the slot (3.11) rather than widen every strip by 7 px.
- The guide let the width follow the state: 224 px when normal, up to 284 with a word. But the app has to keep room on the taskbar for the
  widest state anyway, and a strip that changes width moves the clock beside it. A fixed box, as Republic and Dominion have, shows
  the same place for each reading in every state.
- It is the widest strip of the five themes, by 44 px over Nostromo's. Each reading's number has a fixed cell four digits wide, so no
  bar moves when a number grows.
- In another language the slot's word gives way first, then the plate grows for that language and stays that wide in every state, so
  the clock beside it still never moves (3.11). The skin measures the language's slot words once, when it loads them.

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
  every role on it takes the stale grey, its track the grey 12 % into black.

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
| PEAK gauge | a faint trefoil on its face, in `warn` (the guide's 4.6, **proposed**: open, 15) | the same, in `alert` |
| Strip | fill in `warn`; the `▲ WARN` plate in the slot | fill in `alert` in a 3 px double border (1 px line, 1 px gap, 1 px line); the `☢ CRIT` plate |
| Tray | the disc in `warn` with an ink triangle | the disc in `alert`, an ink trefoil from 24 px (drawn for that size: 11), the bar outlined in `alert` |
| Dashboard card | the 40 px number in `warn`, `▲ WARNING` plate | the number in `alert`, `☢ CRITICAL` plate, the double-bordered bar |

The numbers of the widget, the hover card and the strip stay in `text`: small words in `warn` fall under 4.5:1 on two screens.

### 3.7 The link

| Status | Word (band, LINK) | Message | Lamp (in the 8 px hole) | Readings |
|---|---|---|---|---|
| Live | LIVE, and the thumb when every limit is normal | none | a 6 px disc in `ok` | their colours |
| Paused | PAUSED | none | the disc with a 2 px gap down its middle | their colours |
| Stale | STALE | SIGN-IN EXPIRED · USE CLAUDE CODE | a hollow ring, 1.5 px, `stale` | grey |
| Sign-in refused | STALE | SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | the ring | grey |
| No link | NO LINK | NO LINK · RETRYING | the ring with a 1.5 px bar across its lower half | grey |
| Rate limited | WAIT | none | a 1 px ring, its lower half lit | grey |
| No sign-in | NO SIGN-IN | NO SIGN-IN · OPEN THE DASHBOARD | the ring | none |
| Loading | READING | none | the ring | none |

- **Not live** is every status but live and paused. Then every screen of the surface is grey (3.4), and the last reading stays, in grey. A
  row that was warning or critical keeps its word and its shape, in grey.
- The lamp shows the link, never a severity.
- The tray has no word for the link: the disc's shape says it (11).
- The strip's lamp is too small to tell stale, no link and rate limited apart: in its 8 px hole the three differ by 4 to 10 pixels. So
  the slot says it, with the band's word in the outline of old readings: STALE, NO LINK or WAIT (10.2). `check.py` holds the app's rule
  (`docs/UI_ARCHITECTURE.md`, Lamp kinds) on every strip, at 1x and 2x: any two of those three, and paused against live and against
  each of them, differ by at least 16 x scale² pixels.

### 3.8 The usage guard

- It changes no size.
- **Armed:** the band's third cell is GUARD, its value ARMED in `text`. The hover card adds a line: GUARD ARMED SESSION 95% · WEEKLY 90%.
- **Holding:** the cell's value is HOLD and the time left (HOLD 2H 14M) on an `alert` plate in `plate_ink`. A row over its cap is drawn
  critical whatever its severity; its word is the cap, `☢ CAP 95%`, on the `alert` plate, and a 2 px `alert` tick with a 1 px `plate_ink`
  edge stands across its bar at the cap. The hover card says which limits and when it resumes, in two lines; GUARD HOLDING in `alert`.
- **The hover card** marks every watched bar at its cap while the link is up.
- **The strip** marks a hold with a 2 px `alert` bar across the lamp's ring, 14 px long. No word: it would make the strip wider.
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
- **`reduce_motion`:** nothing moves in these figures. The guide's motion (the needle's 240 ms, the boot) is ticket #81's.

### 3.11 Rooms, and what gives way

The skin measures each word in its own face before it draws it, and a word too long for its room gives way in the order below.
Overseer's words are not in the app's catalogs yet (#76), so the other languages were sized with drafts: for each word, the shipped
French, Spanish or Turkish word of the nearest key (`kit.DRAFTS` names the keys). The languages board (`<id>-lang-<fr|es|tr>`) draws the
strip's words, its keys and the longest message with them; the rest of that widget is English. Px at 1x, measured with Pillow at 20
times the size (within 0.75 px of what Chromium draws).

| Room | Size | English, widest | Drafts, widest | What gives way, in order |
|---|---|---|---|---|
| Strip slot (10.2) | 49.5 (49.0 at 32 and 30 px) | NO LINK 56.5, then WARN 48.0 | ATTENTION 77.0 (fr), HIZ SINIRI 70.8 (tr), OBSOLETO 68.0 (es) | 1. tracking .06 to 0; 2. 10 px; 3. the plate grows for that language by what its widest word still lacks: 17, 10 and 11 px at 48 to 36 px (fr, es, tr), 18, 10 and 11 at 32 and 30. A word that fits keeps its size. In English, NO LINK takes step 2 |
| Message (8) | 252 a line | 250.8, SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | 360.4 (tr), 328.0 (fr), 291.7 (es) | 1. two lines, broken after the dot (the widget grows 36, not 20); the widest half is 251.2 (tr); 2. tracking .05 to 0; 3. cut with `…`. No draft needs 2 or 3 |
| Band, the LINK value (7) | 75.7 | NO SIGN-IN 60.8 | EN VIVO and the thumb 63.7 (es) | the thumb goes, then tracking .04 to 0. No draft needs either |
| Band, the guard's hold | 79.7: the plate takes 4 px of the cell's padding | HOLD 2H 14M 77.2 | ATTENTE 2H 14M 95.5 (fr), ESPERA 2H 14M 89.8 (es) | 1. tracking .04 to 0; 2. the countdown goes: HOLD alone, as the hover card says when it resumes |
| A row's plate and reset (8) | 212.2: the row less `100%` (47.8) and 8 px | CAP 100% and RST WED 11:59 PM, 173.4 | AVERTISSEMENT and RAZ WED 11:59 PM, 205.4 (fr; the clock in English) | 1. the reset goes, as the hover card always has it; 2. the plate's tracking .06 to 0. The plate never goes |
| A row's label | 212.2 | FABLE WEEKLY 88.8 | FABLE HEBDOMADAIRE 133.2 (fr) | tracking .08 to 0, then cut with `…` |
| Hover card, pace line (9) | 268, 10 between pace and share | 184.3 | 143.8 (es) | the share goes: the widget shows it |
| Hover card, the guard's lines (9) | 268 a line | 2 lines | 2 lines (424.1 px in French) | wrap between facts; each line more adds 14 px |
| Strip keys | the word, in its brackets | 5H 17.8, 7D 17.4 | 7J 15.6, 5S 16.3, 7G 17.6 | nothing: no draft is wider than 5H |
| The printed `[PLAN USAGE]` (4) | 103 of label room, up to 148 on bare metal | 97 | no draft | the frame's `label_width` |

PEAK, LINK, UPDATED and PLAN have no shipped word near enough to draft. The dashboard's rooms are the app's pages' (#80).

## 4. The weathered case

The case is `frame/`: 134 parts drawn at 200 % from ten CC0 photo sets, the rules for laying them, and two builders. Its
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
  and the other two (streak, scratch) that T4 would use.
- **Legibility** is measured against each screen's brightest point, `screen_hi`, not its average (13). `check.py` measures it again on the
  figures: every word against what lies behind its own ink.
- **Cache** a screen's texture once per variant, size, scale and state (live or stale), as the guide's 9.2 says.

## 7. The marks

**The needle gauge.** A 270° scale, from the lower left (0) to the lower right (100), in a 64 x 50 box: centre (32, 28), radius 23.
The track arc in `border_dim`, the warning arc from 70 to 90 in `warn`, the critical arc from 90 to 100 in `alert`, all stroke 3. Ticks
at 0, 25, 50, 75 and 100 from r−7 to r−4, stroke 1.5, `text_dim`; longer zone ticks at 70 and 90 from r−9 to r−2, stroke 1.5, `text_bright`.
The needle from the centre to r−4, stroke 2, `text_bright`; the hub a 3 px radius disc. The angle of p is −135° + 270° x p / 100, 0° straight up,
clockwise. In warning and critical a trefoil of radius 9 lies on the face at 16 % opacity, in `warn` or `alert`: the guide's 4.6
(**proposed**), and open for Chris, since the trefoil otherwise means critical (15). On the widget the box is
drawn 34 x 24 at `178, 13` (scale 0.48, centred); on the dashboard 52 x 40 in its 60 x 48 screen (scale 0.8125). No reading: no needle.

**The bracketed tab.** An open bracket is two side strokes with no top or bottom:

- The dashboard's open page: a 1 px `text_bright` stroke at each side of the nav item, from 6 px below the nav's top to its rule; the word in `text_bright`.
- The chosen sub-tab (ALL): 2 px `text_bright` strokes, 3 px padding.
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
`.os-lamp`: a 9 px disc in a 24 px ring part; stale makes it a 2 px `stale` ring.

**The trefoil and the thumb.** Both are the guide's polygons ([`marks.py`](marks.py)), in a 24-unit box, drawn once on the page as
SVG symbols. The trefoil: a disc of 0.2 R and three 60° blades from 0.5 R to R, centred at 180°, 60° and −60° (one blade points down). It
marks critical: 10 px on a plate, in `plate_ink`; a faint 18.8 px one on the gauge's face; from 24 px on the tray, drawn for that size (11). The thumb: a straight-edged
silhouette, 16 px, in `ok`. It marks "every limit normal" and stands only beside LIVE (the band's LINK cell, the dashboard's LINK screen
and health cell) and in the strip's slot. It is never drawn under 16 px, and never on the tray.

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

The widths are English. Another language's widest slot word can widen the plate, and the screen with it (3.11); the case at each side
stays as it is. From 150 % the plate is photographs; at 100 and 125 % `frame.py` draws it in whole-pixel lines (its rubbed steel edge
holds 3:1 on both taskbars).

### 10.2 The screen

One row, centred: 6 px padding (5 at 32 and 30 px), then `[5H]` 3 px, the value in a cell four digits wide set right, 3 px, the bar;
8 px (6); the same for `7D`; at least 8 px (6); the slot, at the right edge.

| | Normal (live) | Warning | Critical | Old readings (stale, no link, rate limited) | No reading (no sign-in, loading) | Paused |
|---|---|---|---|---|---|---|
| Fill | `accent` | `warn` | `alert`, the bar 12 px (11) in a 3 px double border: 1 px line, 1 px gap, 1 px line, so the fill keeps the normal bar's 6 px (5) | `stale` | none, `--` | `accent` |
| Slot | the thumb, 16 px | `▲ WARN` plate | `☢ CRIT` plate | the link's word in a 1 px outline: `STALE`, `NO LINK` or `WAIT` | empty | the severity's, or empty |

The plates: 14 px tall, 3 px in, the mark (triangle 6 x 5 or trefoil 10), 2 px, the word in Plex 700 11 .06, 4 px. The outline of old
readings: 16 px tall (at 14 the mark of a capital, È or É, touches its top line), 5 px in, Plex 600 11 .06, `stale` outline and word. A
word too long for the slot gives way (3.11): in English, NO LINK is set at 10 px with no tracking. The guard's hold is the `alert` bar
across the lamp (3.8).

A 2 px double border cannot be drawn on whole pixels: Chromium drew it as a solid 2 px frame, and a Pillow skin could not follow it either.

## 11. Tray icon

Drawn pixel by pixel, alpha 0 or 255, at 16, 20, 24 and 32 px ([`kit.py`](kit.py) `TRAY`, `tray_icon`). It carries its own plate, so it
reads on either taskbar.

- **The plate:** the whole square, its corners cut by whole pixels (16 and 20: 2, 1; 24: 3, 1; 32: 4, 2, 1), in `bg`, with a 1 px rim of the
  strip's rubbed steel, `frame.py` STEEL_LIT #8b8983: 4.7:1 on a dark taskbar, 3.1:1 on a light one.
- **The disc** (the session's state): at 16, x 1..11, y 3..13; at 20, 1..13, 4..16; at 24, 2..17, 4..19; at 32, 2..22, 6..26.
- **The bar** (the session percent, filling from the bottom in whole rows, at least one for any usage), on a `track` column: 16, `12..15, 2..14`;
  20, `15..19, 2..18`; 24, `18..22, 2..22`; 32, `24..30, 3..29`. Critical outlines it 1 px in `alert`, and the fill steps 1 px in.

| State | Disc | Bar |
|---|---|---|
| Live | full, `ok` | `ok` |
| Paused | full, `ok`, with a gap down its middle (2, 2, 3, 4 px) | `ok` |
| Stale | a ring (1, 1, 2, 2 px), `stale` | `stale` |
| No link | the ring and a bar across its lower half (2, 2, 2, 3 px, 1 px below the middle) | `stale` |
| Rate limited | the ring and its lower half lit | `stale` |
| Warning | full, `warn`, an ink triangle 0.55 of the disc | `warn` |
| Critical | full, `alert`; from 24 px an ink trefoil: three blades from 0.35 to 1 of 0.9 of the disc's radius, and a solid square centre of whole pixels (3 at 24, 4 at 32) | `alert`, outlined |

Two states at once: not live wins (an old 93 % is a grey ring). Any two of live, paused, stale, no link and rate limited differ by at least
`max(8, size² / 32)` pixels, as `tests/test_skin_states.py` will count them. The closest pairs: no link and rate limited, 10, 18, 30 and 50
pixels (floors 8, 12, 18, 32); stale and no link, 12, 16, 20 and 44.

The trefoil is drawn for the tray's sizes: with the kit's blades (0.5 to 1) and a round centre, at 24 and 32 px it read as a face, two
blades as eyes, the centre as a nose and the lower blade as a mouth. The longer blades and the square centre read as the sign. Its
proportions are still the guide's open item 31.

**Candidate B** (the guide's open item 32: the thumb on the tray or not). The same icon in every state but one: live with every limit
normal shows the thumb in `ok`, as tall as the plate allows beside the bar (12, 16, 20 and 28 px), in place of the disc. It is the
second pair of rows on the sheet. Its live state differs from paused, stale, no link and rate limited by at least 49, 78, 137 and 234
pixels (floors 8, 12, 18, 32). At 16 and 20 px it is under the thumb's own 16 px floor (item 23), which is what the review should look at.

## 12. Dashboard

- The window is the frame's CSS case (`frame/dashboard/frame.css`, linked as it is) round the mock-up's layout of `frame/dashboard/demo.css`:
  a grid of 64 px, the rest, and 58 px rows, 8 px apart, 13 px from the top and bottom and 19 from the sides. The figures are 1200 x 760;
  the History page is drawn whole at 1200 x 990.
- **The header:** USAGE (Azeret 24, .14) over CLAUDE USAGE MONITOR (Plex 11, .14, `print_dim`); three gauge screens with 5H, 7D, FABLE 7D
  printed under them; LINK, the lamp and the LINK screen (the word and the thumb); DATA AGE and its screen; REFRESH, a key.
- **The main screen** holds the nav (seven pages, numbered, the open one bracketed, 36 px items over a 1 px `border` rule) and the page.
- **The footer:** DATA HEALTH printed, four cells (LINK, UPDATED, SOURCES, UNPRICED), then the knob, ACCENT and the five keys.
- **Overview:** the guide's eight cards, 10 px apart, in three columns. The limit card's severity word is a plate at the top of its chips (it
  needs a place in the app's markup).
- **Severity:** a warning and a critical card (3.6). The header gauges show 78 and 93 % with their faint trefoils.
- **The sign-in expired:** only what the usage service said goes grey, and there all of it does: the three limit cards, WHERE THE WEEK WENT,
  the header's gauge screens, the LINK screen, the DATA AGE screen and the health cells LINK and UPDATED, with a hollow lamp: the age
  is the age of the service's reading. What the PC counted keeps its colours: cost, cache, model mix, burn rate. The message, in `stale`
  between brackets, takes the sub-line's place. This is Starbase's rule of 2026-12-17, applied here.
- **History**, the dense page: EVERY DAY (the year in cells of 16 px, five levels: `track`, then `accent` at 30, 55 and 78 % over `track`,
  and `accent`; today outlined 1.5 px in `text_bright`), DAILY · LAST 30 DAYS (outlined columns as on the Overview, today filled, the
  average as a dashed `text_bright` line), LAST 7 DAYS (a table, today's row inverted), WHEN YOU WORK (weekday by hour, the same five
  levels), STREAKS AND RECORDS. The numbers are the app's dev data (`history.json`).
- **The two pages' numbers do not agree.** The Overview's are Starbase's invented sample (`samples.py`), so the themes compare side by
  side; History's are the app's dev data. Both happen to say TODAY $32.01 and TOP $61.62, but the Overview's seven days are $226 and
  History's $280.28, and the 30-day columns differ.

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
`screen_hi`): `text`, `text_dim` and `ok` #f2716c to #f97872 (2.5 dE), `accent` #d9414c to #e24953 (2.8 dE). The guide still has the old
values. Pip, Hot Rod and Tesla already held their brightest pixel.

| Rule (floor) | Pip | Boy | Rocket | Hot Rod | Tesla |
|---|---|---|---|---|---|
| `text_dim` on `screen_hi`, words (4.5) | 4.55 | 6.70 | 4.57 | 4.62 | 4.64 |
| `stale` on `screen_hi`, words (4.5) | 4.94 | 7.64 | 7.88 | 5.59 | 7.55 |
| `text` on its worst surface (4.5) | 6.04 | 5.07 | 5.52 | 4.98 | 5.61 |
| `accent` on `screen_hi`, a fill (3) | 5.52 | 6.70 | 3.05 | 4.62 | 3.93 |
| `warn` on `screen_hi`, a plate or a large number (3) | 3.81 | 4.55 | 6.08 | 4.31 | 5.82 |
| `alert` on `screen_hi`, words (4.5; as a graphic, 3) | 5.96 | 9.24 | 9.52 | 6.76 | 9.12 |
| dE `ok` / `warn` (25) | 110.86 | 34.80 | 54.25 | 92.66 | 117.11 |
| dE `ok` / `alert` (25) | 76.25 | 36.87 | 89.35 | 119.20 | 134.16 |
| dE `warn` / `alert` (25) | 40.67 | 70.62 | 40.67 | 40.67 | 40.67 |
| dE `stale` / `text_bright`, the nearest live role (25) | 34.29 | 28.36 | 32.15 | 28.36 | 27.62 |
| `plate_ink` on the `accent` plate (4.5) | 14.56 | 11.43 | 5.09 | 10.83 | 6.93 |
| `plate_ink` on the `warn` plate (4.5) | 10.03 | 7.76 | 10.14 | 10.12 | 10.27 |
| `plate_ink` on the `alert` plate (4.5) | 15.72 | 15.75 | 15.88 | 15.85 | 16.09 |
| `ok` lamp on the bezel (3) | 14.55 | 11.40 | 7.55 | 10.74 | 8.00 |
| `ok` on `frame`, the knob's lit tick (3) | 8.31 | 6.51 | 4.31 | 6.13 | 4.57 |
| dE to the nearest Nostromo text (12) | 48.74 | 8.68, accepted | 37.17 | 44.22 | 23.78 |

The case: `print` on `frame` 9.87; `print_dim` on `frame` 6.92; `frame_hi` on a dark taskbar 6.16; `frame` and `frame_lo` on a light one
10.25 and 15.36; the seven greys neutral, the two inks within 4 of neutral.

On the figures themselves (`check.py`, against what lies behind each word's ink, with no slack under the floor), the lowest are: on a
screen, Rocket's `RST SAT 4:12 PM` on the hover card at 4.866:1; printed on the metal, CLAUDE USAGE MONITOR at 5.813:1.

## 14. Decided here

What the guide left open or did not cover, and what these mockups chose. Each is Chris's to keep or change in the review.

1. **The widget does not grow when critical** (2). The guide's 263 px critical widget is 261.
2. **The strip keeps one width per height and language** (2, 3.11, 10), with one slot for one mark: the thumb, WARN, CRIT, or the link's
   word while the readings are old (STALE, NO LINK, WAIT). The guide's strip had no mark when normal; the slot would be empty in the
   commonest state, so the thumb stands there. The link's word is there because the 8 px lamp alone cannot tell the three apart (3.7).
3. **The hover card** (9): the guide only proposed it. Rows with the exact percent and a pace line, the guard's lines, the pace legend and the band.
4. **Where the guard shows** (3.8): the band's third cell on the widget, a plate in the hold; the CAP plate and the cap tick on a held row; a bar
   across the strip's lamp. The guide put GUARD in the hover card's title; the title is printed metal here, so the word went onto the screen.
5. **Words** for sign-in refused and no link, which the guide did not have (3.7). The rest are the guide's 6.2.
6. **Not live turns every screen grey** (3.4, 3.7): the guide drew only stale; offline, rate limited, no sign-in and loading follow it. Paused keeps its colours.
7. **The lamp's shapes at 1x** (3.7): the guide's marks, fitted to a 6 px disc. On the strip the slot's word carries the difference.
8. **The tray** (11): the guide's disc, with a bar for the percent in place of digits beside it (digits at 24 px lost in Starbase), and a rim of
   the strip's steel. The critical outline goes round the bar, because the guide's double ring would not fit at 16 px. The trefoil is
   drawn for the tray's sizes. Candidate B puts the thumb on the tray in the live state, so item 32 can be settled by looking.
9. **The stale dashboard** greys only the old readings and their age (12), Starbase's rule, where the guide greyed the whole page.
10. **The dense page** is History (12), drawn in Overseer's card grammar.
11. **`text_fx` and `transparent_bg`** (3.10): the guide proposed the lips and backings; `text_fx` off taking the texture away is new.
12. **Names in the theme file** (13): the case's `ink` and `ink_dim` are `print` and `print_dim`, and the plate's ink is `plate_ink`. The frame's
    CSS reads `--ink` as the colour of its print, so a theme token called `ink` would print the labels dark. The case gains `inside`
    #0a0908, the frame's hollow. The guide's codes (PIP, BOY, RKT, ROD, TSL) are left out: the app's sidebar takes the first three letters of each id.
13. **The fonts** are in `fonts/` until ticket #76 brings them to the app.
14. **The knob's lit tick is `ok`**, not `accent` (4): Rocket's accent is under 3:1 on the frame grey. The tick still takes the chosen key's colour.
15. **Rocket's tones and two `screen_hi`** (13): Boy's and Rocket's brightest points measured again with the grain; Rocket's words and fills
    lifted 2.5 and 2.8 dE to hold on it. The guide has the old values.
16. **A message that does not fit breaks after its dot** (3.11), onto two lines, and the outline of old readings on the strip is 16 px tall (10.2).

## 15. Left open

- **Chris's review** of everything on the screens, and of the hover card, the strip's thin steel edge and the pressed keys, which have no approved
  picture (frame README).
- **Other languages.** The rooms (3.11) were sized with draft words borrowed from the shipped catalogs; the real ones come with #76. With
  the drafts, French widens the strip by 17 px, and the hold's countdown would go in French and Spanish. Shorter words for the slot are
  the other way, for the translators to weigh against a wider strip.
- **The faint trefoil on the gauge in warning** (3.6, 7) is the guide's 4.6, marked **proposed**. Everywhere else the trefoil means
  critical. Keep it in warning, or draw it in critical only?
- **The guide's open items** that these figures do not settle: the trefoil's proportions against ISO 361 (item 31; the tray draws its own,
  11), the thumb on the tray (32: candidates A and B), the 16 px thumb (23), the
  stale grey (34), the switch's word and place (8), and the stale plateau as a checked colour (24: it is in `extras.screen_texture`, unchecked;
  the figures' check reads it on the page).
- **The Pillow and CSS textures** still differ as the guide's 4.7 says (item 28). The pictures here are CSS.
- **Not drawn:** the Limits page, the other four pages, the controls, focus and hover states, the boot and the motion (#81).
- **Seen in headless Chromium only**, at 1x and 2x pictures of the metal. Not on a real taskbar or in the app's window.

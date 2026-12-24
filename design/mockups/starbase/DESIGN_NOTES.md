# Starbase: design notes and the drawing recipe

The numbers behind every figure of [`final.html`](final.html), for the Pillow skin and for the dashboard's stylesheet.
Chris approved the look of the widget, the strip and the Overview of all four variants on 2026-11-19. The other states and surfaces
were designed afterwards from the same parts. On 2026-12-17 he reviewed them all and made the last choices; they are in the
sections they belong to. `check.py --approved` holds the approved figures, with those choices in them, to the pixel.
[`README.md`](README.md) says how to build, look at and check the figures.

| Section | What |
|---|---|
| [1](#1-how-to-read-the-numbers) | How to read the numbers |
| [2](#2-what-the-four-share) | What the four share: sizes, scale, order, type, gauges, severity, the link, the guard, words, plates and ink, options |
| [3](#3-federation) · [4](#4-empire) · [5](#5-republic) · [6](#6-dominion) | One recipe per variant: shapes, widget, hover card, strip, tray, transparent, dashboard, rooms for longer words |
| [7](#7-left-open) | What is still open |

## 1. How to read the numbers

- **Units** are logical px at 100 %, from the surface's top left corner, y down. A range names its two edges: y 18 to 26, or
  `18..26`, is 8 px tall. `n` is the number of rows, `k` the scale, unless a recipe says otherwise.
- **Colours** are names from [`starbase.json`](../../../usage_monitor/themes/starbase.json), the one record of them: the sixteen
  roles, and each variant's own in `extras.variant_tokens` (`ink`, `chrome_4`, `key_deep`, `spine_mid` ...).
- **Type** is weight, size in px and tracking: `700 12 .06` is tracked .06 em. Sections 4 and 5 give the tracking in px, and section 6
  writes size/weight. Tracking follows every letter, the last one too, so a right edge includes it. Baselines are for Pillow's `ls` anchor.
- **How they were checked.** Every box was read from the figures with `measure.js`. Then the numbers alone were drawn with Pillow
  and laid beside the figures: the widget, the hover card and the strip of each variant. Not drawn that way yet: Empire's guard foot,
  two-line message, transparent forms and strip marks, and Republic's transparent plates.

## 2. What the four share

### 2.1 Sizes

| Surface | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| **Widget**, 300 wide: height | 46 + 32n | 54 + 44.66n | 53 + 49n | 32 + 61n |
| 2, 3, 4 rows | 110, 142, 174 | 143.3, 188, 232.6 | 151, 200, 249 | 154, 215, 276 |
| More with a message; with one of two lines | 22 | 25; 39 | 25; 39 | 23; 36 |
| **Hover card**, 300 wide: height | 39 + 51n | 55 + 62n | 50 + 66n | 32 + 83n |
| 3 rows; with the guard armed, holding | 192; 221, 237 | 241; 276, 295 | 248; 302, 317 | 281; 335, 349 |
| **Strip** plate at 48, 40 and 36 px | 180 x 32 | 168.4 x 32 | 237 x 32 | 184 x 32 |
| at 32 px | 155 x 27 | 141.5 x 26.9 | 199.1 x 26.9 | 156 x 27 |
| at 30 px | 140 x 25 | 131.4 x 25 | 184.9 x 25 | 144 x 25 |
| Its width | follows the digits: 198 at 100% twice | follows the digits: 198 at 100% twice | fixed | fixed |
| **Tray** | 16, 20, 24, 32 | the same | the same | the same |

The dashboard's figures are 1200 px wide. The Overview is 760 px tall, as approved, and its message adds 30, 30, 32 and 24 px
(Federation, Empire, Republic, Dominion). The History page is drawn whole: 836, 852, 894 and 880 px.

On the desktop only three things change a size: a message makes the widget and the hover card taller, the guard's
lines make the hover card taller, and the digits make two of the strips wider. A severity and the link change nothing.

### 2.2 Scale and whole pixels

- Multiply every number by `k`, then put each level or upright edge on a whole device pixel: `floor(v * k + 0.5)`. Round both edges
  of a cell, not its width. A gap, a line or an outline is never under 1 px.
- Round a row's top once and draw the row from it, so every row looks the same.
- Only slants, curves and discs are smoothed, by drawing them larger (the engine's supersampling).
- Type is set at size x `k`, its baseline on a whole pixel.
- The strip takes its size from the taskbar's logical height, `height / k`, and stands in the middle of the bar. A pixel left over goes
  below it. Federation and Dominion have numbers of their own for 32 and 30 px; Empire and Republic draw the large strip at .84 and .78,
  as approved, so 5H and 7D are about 9 px there.
- The tray icon is drawn per size on whole pixels and never scaled.

### 2.3 Drawing order

1. The plate (what `transparent_bg` leaves out).
2. The structure: frame, outlines, rails; then the pattern on the field, if there is one.
3. The head: title, status, the guard's mark, the age. Then the message.
4. The rows from the top. In a row: label, word, reset; the black under the gauge; the cells; the pace mark over them; the
   reading last, with its outline or plate under it.
5. The foot.

A recipe that needs another order says so.

### 2.4 Type

| Variant | Face | What Pillow has to do |
|---|---|---|
| Federation | Antonio, one variable file (weight) | Each digit in a cell as wide as the widest: the digits change width from weight 500 up |
| Empire | Kufam, one variable file (weight) | V and v from Oxanium, at the same size, weight and baseline: Kufam's read as U and u |
| Republic | Titillium Web, SemiBold Italic and Bold Italic | Nothing. Never the upright files |
| Dominion | Martian Mono, one variable file (weight, width) | Width 75: the axes are `[weight, 75]` |

`engine.Face` does all three; the theme file's `extras.faces` says which. IBM Plex Mono is for code on the dashboard only. Pillow has
no other font to fall back on: a letter a face lacks must come from a named lender.

### 2.5 Readings and gauges

- The widget and the strip show a whole percent, rounded half up. The hover card shows a tenth, with `.0` dropped. No space before the %.
- **A gauge lights whole cells**, as the approved pictures do: none at 0, all of them when the number beside it reads 100%, else
  `round(percent x cells / 100)`, held between 1 and one less than all. So any usage shows, and a gauge never looks full beside 98%.
  (The app's `split_segments` lights the next cell in part; Starbase does not use it.) Dominion's gauges are one solid fill, at least 2 px
  long for any usage.
- **The pace mark** stands at the elapsed share of the limit's window. Without a reading there is none.
- **No reading yet:** `--` without a %, a dark gauge, no pace mark. Republic and Dominion write RST -- too.
- A scoped limit's row shows its share (50% SHARE) where the others show their reset. The hover card shows every reset; Federation's and
  Dominion's show the share as well.

| Cells | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Widget, hover card | 20 blocks | 40 triangles | 12 slanted keys | two mirrored halves |
| Strip | none: the number's block is the gauge | 8 triangles | 8 blocks | two halves |
| Limit card | 32 | 32 | 32, in 16 keys | two halves |
| Meter; months of the plan | 20; 6 | 20; 6 | one band; 6 | two halves; 6 |

### 2.6 Severity

Always a word and a shape besides the colour. `ok`, `warn` and `alert` are the colours.

| | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Warning word | CAUTION | RISING | ELEVATED | WARNING |
| Critical word | ALERT | DANGER | CRITICAL | CRITICAL |
| Warning, widget | the number's block | a rising triangle | a slanted rule under the number | an outline round the number |
| Critical, widget | a closed outline round the block | a forward triangle; the number on a plate | a keystone round the number | the number on a plate |
| Warning, strip | a rail over and under the block | a rising triangle beside the gauge | a slanted rule | an outline |
| Critical, strip | the closed outline | a forward triangle, the plate | a keystone | the plate |
| Warning, tray | a rail over and under the gauge | a rising triangle | the plate's foot lit | the wall lit |
| Critical, tray | the outline | a forward triangle | the plate's whole outline | a red plate |

### 2.7 The link

| Status | Readings | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|---|
| Live | their colours | ONLINE, a whole end cap | TRACKING, six lit triangles | LINKED, a black lamp in a pink key | ACTIVE, a disc with a wedge cut out |
| Paused | their colours | PAUSED, two bars in the cap | PAUSED, the left and right pairs lit | SUSPENDED, two bars in a pale key | PAUSED, the disc split in two |
| Stale | `stale` | STALE, a grey cap | STALE, a hollow hexagon | STALE, a hollow key | STALE, an empty ring |
| No link | `stale` | OFFLINE, a hollow cap | NO LINK, the hexagon open at one side | NO LINK, the lamp broken in two | NO LINK, the ring open at the top |
| Rate limited | `stale` | RETRYING, a bitten cap | WAIT, the lower three lit | RATE LIMIT, the lamp half filled | WAIT, the ring half filled |
| No sign-in | none | NO SIGN-IN, as stale | NO ACCESS, as stale | NO IDENTITY, as stale | NO LOGIN, as stale |
| Loading | none | READING, as stale | READING, the top one lit | AWAITING, as stale | LOADING, as stale |

- **Not live** means every status but live and paused. All that was read turns `stale`: labels, resets, numbers, cells, word
  plates. Republic sets its labels and resets in `text_dim` instead; Dominion's title stays `text_bright`. **Loading** is the same with
  `text_dim` in the place of `stale`.
- The last reading stays. A row that was warning or critical when the link went down keeps its word and its shape, in `stale`.
- What the frame does: Federation's and Republic's keep their colours, Empire's drops to `border_dim`, Dominion's spine, wings and
  rails power down to its greys. This is the widget, the hover card and the strip. The dashboard's window stays lit: there only the
  limit cards go grey (2.13).
- The strip and the tray have no word, so there the mark alone tells the states apart. Federation's stale cap is cut across
  there; on Dominion's strip and tray the spine is the lamp.

### 2.8 The usage guard

- It changes no size. It marks the head, and the rows it holds on: nothing else (`tests/test_skin_guard.py` asks this of every skin).
- **Armed** is a quiet mark in the head. The strip and the tray icon show nothing.
- **Holding** is `alert`, with the time left. A row over its cap is drawn as critical whatever its severity, and its word is the cap: CAP 95%.
- **While the link is down** no row is raised, because its numbers are old. The head's mark stays `alert`: the hold itself is not old.
  Paused is not down: its rows are raised.
- The strip marks a hold where its lamp is, without a word, since a word would make it wider. So a strip that is paused as well does
  not say so; the widget and the hover card do. No tray icon marks a hold.
- **The hover card** has a block of its own: the caps while armed; the limits over them and the resume time while holding.
  Empire and Dominion also mark each watched gauge at its cap there, while the link is up. The widget never does.

| | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Armed, head | GUARD, a tan half-pill at the left | GUARD, a deep-red plate in the age's place | GUARD, a hollow key beside the status | GUARD, an unlit plate in the title's place |
| Holding, head | the title's block, red: HOLD 2H 14M | a red plate in the place of the word and the age | a red key in the place of LINKED: HOLD · 2H 14M | a red plate in the title's place |
| Strip | the cap turns red, with a stop mark | a red hexagon with a bar | a red key with a bar | a red plate with a bar, on the spine |

### 2.9 Words

The words here are the design's. The shipped ones live in the app's catalogs, so a word is never drawn in CSS.

| | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Expired | SIGN-IN EXPIRED · USE CLAUDE CODE | SIGN-IN LAPSED · USE CLAUDE CODE | CREDENTIALS LAPSED · USE CLAUDE CODE | SIGN-IN EXPIRED. USE CLAUDE CODE. |
| Refused | SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | SIGN-IN REFUSED · RUN /login IN CLAUDE CODE | REFUSED · RUN /login IN CLAUDE CODE | REFUSED. RUN /login IN CLAUDE CODE. |
| No sign-in | SIGN-IN REQUIRED · OPEN THE DASHBOARD | NO ACCESS GRANTED · OPEN THE DASHBOARD | IDENTITY NOT SET · OPEN THE DASHBOARD | NO SIGN-IN FOUND. OPEN THE DASHBOARD. |
| No link | NO CONNECTION · RETRYING | NO LINK. LAST READING SHOWN. | NO LINK TO SERVICE | NO LINK. RETRYING. |

Rate limited and loading have no message: the status word says it, and the rows stay where they are. In all four: PLAN USAGE, RST 7:39 PM,
CAP 95%, `+47 PTS, AHEAD OF PACE`, `ON PACE`, `UNDER PACE`, `PACE --`. Rooms were tried with draft French, Spanish and Turkish words.

### 2.10 Plates and ink

One rule: **a lit plate carries `ink` (black), and light words stand on black or on an unlit plate.** No light word ever stands on a lit
colour, and no word on the desktop.

| | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Lit plates, words in `ink` | all of the frame, the number blocks, every word's pill | the name tab, a state's plate, the critical number's plate | keys: the status, the severity words, the strip's 5H and 7D | a state's plate, the critical number's plate, the message |
| Unlit plates, light words | `track` blocks with no reading | `track` with `text`: GUARD, buttons, info chips | `key_deep` with `text`: buttons | `surface_alt` with `text`: GUARD, the pace, buttons, info chips |
| Words on black | labels, resets, shares | all the rest | all the rest | all the rest |
| `ink` on `ok`, `warn`, `alert`, `stale` | 12.44, 15.64, 5.73, 8.06 | 9.02, 15.61, 6.06, 9.03 | 10.23, 11.17, 6.81, 8.32 | 16.98, 13.94, 6.38, 8.25 |
| `text` on its unlit plate | 10.13 | 4.77 | 5.61 | 14.45 |
| `text`, `text_dim`, `stale`, worst surface | 12.71, 7.72, 7.14 | 6.76, 5.15, 8.58 | 12.48, 6.90, 7.11 | 12.56, 7.90, 5.81 |

**Words in the middle of their plate.** A word or a number on a plate, in a band or in a ring drawn round it stands in its middle:
its plain capitals and figures (marks, signs and tails aside) as far from the top as from the foot, on whole device px, so within half
a device px at every scale. The Pillow skin works the baseline out (`common.Board.centred`); where a recipe below gives one, it is the
one at 100 %. Across, a word on Republic's slanted keys stands by its own ink (`common.Board.across`, row by row, as the key and the
italic letters lean), so it holds in every language: a place set by the word's advance holds for the words it was measured on. Chris's QA of #73 (2026-12-23) found the approved figures' plates set some words 1 to 3 px off, by their faces' line
boxes, and moved them. Two keep what was approved: Empire's name, whose tab is one red shape with the top band (4.2), and Dominion's
head, plates and pace, which keep their 100 % figures and move at the larger scales alone (6.2, 6.3).

`themes/colour.py` measured them; `check.py` holds every word of every figure to 4.5:1 on what lies behind it, and large numbers to 3:1. The tightest pairs:
Empire's name on its red tab 4.58, and the same name in `stale` on the dark tab 4.74. `ink` on Republic's pink key is 6.58. On the grey
plate of an old limit card (2.13), `stale` is 5.95 in Empire and 5.40 in Republic.

### 2.11 Options

- **`text_fx`:** no variant has a glow, a shadow or scanlines. On and off are the same frame, byte for byte.
- **`reduce_motion`:** nothing blinks and nothing moves. The only change in time is the pointer response (3.8), which this option turns off.
- **`transparent_bg`** drops the plate and keeps the structure, the lit plates, the cells and the colours. What a free word or an unlit part needs behind it
  stays black. The hover card and the tray icon ignore it.

| `transparent_bg` | Federation | Empire | Republic | Dominion |
|---|---|---|---|---|
| Goes | the black plate | the field and its lattice | the plate and the hairlines | the wall and its rim |
| Stays behind the words | a black block per row | a black screen per row, and the head's field | a black plate behind each word and reading | the black screens, as they are |

### 2.12 Tray icon

- One drawing per variant, chosen by Chris on 2026-12-17. A second one was tried for three of them: the widget's elbow as the lamp
  (Federation), the percent as a number (Empire), the percent growing out of the spine (Dominion). The ones kept won because they read at 16 px: the
  second ones had a gauge of 10 steps in place of 14, digits with 1 px stems, and 4 steps in place of 12.
- Alpha is 0 or 255. The icon carries a dark plate of its own, so it reads on a light taskbar.
- It shows the session percent, filling from the bottom in whole rows, at least one for any usage.
- **Two states at once:** not live wins, so an old 93 % is a grey icon with that state's mark. Paused keeps the colour of the reading.
- Any two of live, paused, stale, offline and rate limited differ by at least `max(8, size * size // 32)` pixels: 8, 12, 18 and 32. `check.py` counts them as
  `tests/test_skin_states.py` will.

### 2.13 Dashboard

- The variant's sheet is the recipe: `federation.css`, `empire.css`, `republic.css`, `dominion.css`. The rules above "Not in the approved figures" draw the
  approved Overview. The rest is written on the app's own `nm-*` and `mon-*` classes, so it can move to `webui/themes/starbase.css` as it is.
- **An expired sign-in: only what is old goes grey, and there the whole card does.** Old is what the usage service said: the limits,
  the week's split and the credits. What is counted on the PC keeps its colours. Border, header, title, label, percent,
  cells, pace mark, chips and reset words are the variant's `stale`, and no live colour is left in the card. In Empire and Republic its field also turns
  to a dull grey plate, `stale` at 25 % over `surface` (#2f2c2d, #292f2e): no role is that grey, and grey lines alone were easy to
  miss with the page at half size. A warning or critical card keeps its word and its shape, in grey. The window, the nav and the other cards keep
  their colours. The link's status, the data age and the message say the rest.
- The hooks for this in the app are `.nm-screen.is-stale [data-limit]` (every limit's card, on the Overview and on the Limits page, with its
  pacing chart there), `[data-card="surfaces"]` (the week's split, on both pages) and `[data-card="credits"]` (Limits and Cost). The same rule
  holds for a limit's percent in the usage guard's status in Settings, while it holds ("96% of a 95% cap"). History shows none of them. The
  Limits and Cost pages are not drawn here.
- Every sheet takes its colours from the CSS variables the app will hand it, by the names in the theme file.
- A limit card's severity word (`.c-sev`) needs a place in the app's markup.
- Seen in headless Chromium only: clipped SVG rects (Empire's heat maps), 1.5 px borders at a high scale, and the browser's own clock mark in a time field.

## 3. Federation

Chrome 1 is `accent`, chrome 2 `accent_alt`, chrome 3 `border`, chrome 6 `text`; only `chrome_4` (peach) and `chrome_5` (rose) have no role.

### 3.1 Shapes

Flat blocks with black gaps. A block is square where it meets another block and round where a bar ends (a half-pill: the
radius is half its height). One thick corner, the elbow, joins a bar to a column. No shadows, gradients or bevels, and an outline
only where a state needs one.

**One idea carries every state: a block is lit, unlit, hollow or cut.** Unlit is a number block with no reading: `track`, with `--` in the row's
tone. On the widget the cap is never cut through: STALE, NO SIGN-IN and READING stand on a whole one, because the word says it.

### 3.2 Type

Antonio throughout.

- **Digits** of the 700 numbers sit centred in cells of .493 em (10.35 px at 21, 7.9 at 16, 6.9 at 14, 6.4 at 13). `%`, `.` and
  `--` keep their own width. Resets, ages, countdowns and caps use the plain digits.
- **Heights, in em:** capitals .86; `İ` 1.04; `Ğ` 1.06; `É` 1.12 to 1.13; `Ç` and `Ş` go .31 below the line; `Q` .14.
- **Marks.** The baselines below are for plain capitals. For a word with marks, move the baseline the least that keeps its ink
  inside its block. When the ink is taller than the block, set the word at 10 px (`ÇEVRİMİÇİ` in the 14 px header); a 13 px
  chip grows 1 px upwards instead (`EŞİK`). English never moves.

### 3.3 Floating widget

`H = 46 + 32n + 22m`; `m` is 1 with a message, else 0.

Draw in this order:

1. **Plate:** 0,0 to 300,H, `bg`, its corners cut to the frame: radius 24 at the left, 7 at the top right, 6 at the bottom right, so
   no black shows outside the frame on a light desktop. Cut it in the same enlarged picture as the frame, or its smoothed edge leaves a dark line;
   the sheet gives it 26, 8 and 7 for that reason. Rate limited: the top right corner stays square, as its cap is.
2. **Top elbow:** 0,0 to 92,40, `accent_alt`, top left corner radius 24 (centre 24,24). Cut out 26,14 to 92,40 with a top left
   radius of 11 (centre 37,25).
3. **Side block:** 0,43 to 26,H−37, `chrome_4`.
4. **Bottom elbow:** 0,H−34 to 92,H, `border`, bottom left radius 24 (centre 24,H−24). Cut out 26,H−34 to 92,H−12 with a bottom
   left radius of 11 (centre 37,H−23).
5. **Bottom bar:** 95,H−12 to 300,H, `border`, right end radius 6. The age in `ink`, 600 10 .06, right edge 290, in the bar's
   middle (baseline H−2 at 100 %). No age, no text.
6. **Header**, y 0 to 14, right to left with 3 px gaps. All words 600 11 in `ink`, baseline 12.
   - *End cap:* right edge 300, right corners radius 7, width = word + 16, word 7 from the left, tracking .06.
   - *Title block:* from 95 to the cap, `accent`, square. Title tracking .08, right edge 6 px inside the block.
7. **Message**, when there is one: 40,24 to 290,40, `stale`, radius 8. 600 11 .05 in `ink`, x 50, baseline 37.
8. **Rows,** from y = 24 + 22m, every 32 px (below).

Pillow's `rounded_rectangle` cannot draw the elbows: it raises an error, or shrinks the radius, when the radius is more than
half the box's height. Draw a disc and two boxes. The same holds for a half-pill with only some corners round.

#### The header by state

| State | End cap |
|---|---|
| Live | `accent_alt` |
| Paused | `accent_alt`, width = word + 25; two `ink` bars, 287 to 289 and 291 to 293, y 3 to 11 |
| Stale, no sign-in | `stale` |
| No link | `bg` with an outline in `stale`, inside the cap's box, max(1, floor(1.5 k)) device px; the word in `stale` |
| Rate limited | `stale`, square corners, width = word + 19, and a disc of radius 6 at 300,7 cut out (`bg`) |
| Loading | `text_dim` |

**Guard armed:** GUARD stands at the left of the header: from 95, width = word + 15, `text` (tan), left corners radius 7, 600 11 .06
in `ink`, 9 px in. The title block starts 3 px after it. **Guard holding:** the title block is `alert` and reads HOLD 2H 14M. The end
cap still shows the link.

#### A row, from its top y

1. **Label:** 600 12 .07, `text`, x 40, baseline y+13.
2. **Chip** (CAUTION, ALERT, or CAP 95% on a row the guard holds on): 6 px after the label, y+1 to y+14, fully round, width = word +
   14. Filled with the severity; 700 10 .06 in `ink`, 7 px in, in the chip's middle (baseline y+12 at 100 %).
3. **Reset or share:** 500 10 .06, `text_dim`, baseline y+13. 6 px after the label; with a chip, right edge 222.
4. **Cells:** 20 from x 40 to 222, y+18 to y+26: pitch 9.2, width 7.2, gap 2, with both edges of each rounded to whole px. Lit
   cells in the severity, the rest `track`.
5. **Pace mark:** 2 wide (max(1, round(2 k)) device px), left edge 40 + 182 × elapsed (220 at most), y+15 to y+29, `text_bright`, over the cells. It is faint on
   yellow and blue cells, so its 3 px ends on black must stay.
6. **Critical:** outline first: 224,y−4 to 294,y+30 in `alert`, then 226,y−2 to 292,y+28 in `bg`. Two critical rows in a run share the
   line between them: both land on the same 2 px.
7. **Number block:** 228,y to 290,y+26 in the severity. 700 21 in `ink`, right edge 286, in the block's middle (baseline y+22 at
   100 %). `100%` is 53.7 px wide and the room is 54.

#### Where each label's room ends, and what gives way

| Label | Room | What gives way, in order |
|---|---|---|
| A row's label, chip and reset | 182 px, gaps of 6 (the last may shrink to 4) | 1. The reset or share goes: the hover card always has it. 2. The chip's tracking goes to 0 and its side pads to 5. 3. The label is cut with `…`. The chip and the number never go |
| Header | 205 px with 3 px gaps | 1. The title is cut with `…`, down to 40 px. 2. The armed GUARD goes. 3. The hold loses its countdown (HOLD). The link's word is never cut, and is at most 110 px |
| Message | 230 px | Tracking to 0, then 10 px, then `…`. Every draft fits at tracking 0 |
| Age | 190 px | Never short of room |

In English FABLE WEEKLY with CAP 95% and 50% SHARE just fits: 4.9 px is left before the share. With CAP 100%, or a longer name
(SONNET WEEKLY with CAUTION or a cap), the share goes. WEEKLY, ALERT and RST WED 11:59 PM leave 29 px. In French, HEBDOMADAIRE with
any chip drops its reset, and FABLE HEBDOMADAIRE with ATTENTION then leaves 13 px.

### 3.4 Hover card

The widget with taller rows and the same frame, header and message. It has no pointer response.

- `H = 39 + 51n + 22m`, plus the guard. Rows every 51 px.
- **The number block is 8 px wider**, 220 to 290 (outline from 216), so `99.4%` fits (59.2 px in 62). The cells run from 40 to 214: pitch
  8.8, width 6.8. The pace mark is at 40 + 174 × elapsed.
- **The reset leaves the first line** and stands under the cells with the pace: 500 11 .05, baseline y+42. Reset from x 40; pace
  with its right edge at 290. Both `text_dim`; AHEAD OF PACE in `text`.
- **A scoped limit's share keeps the first line,** as on the widget: 500 10 .06, `text_dim`, baseline y+13, 6 px after the label, or
  with its right edge at 214 beside a chip. The line has 174 px, and the share is never left out, because the widget may have
  dropped it. When label, chip and share do not fit (gaps of 6, the last at least 4):
  1. The chip's tracking goes to 0 and its side pads to 5. This is how FABLE WEEKLY holds CAUTION (11 px left before the share)
     and CAP 95% (5.7 px). ALERT fits as it is.
  2. If that is not enough, the chip keeps its full size and the share follows the reset on the line below, in that line's type:
     RST SAT 4:12 PM · 50% SHARE. FABLE WEEKLY with CAP 100%, SONNET WEEKLY with CAUTION or a cap, every French draft with a
     chip and most Spanish ones need it.

  `fed-hover-tenths` shows the first step; the second was drawn and checked apart from the set.
- **Guard:** top at g = 27 + 22m + 51n. A half-pill, 40,g to g+16, width = words + 16, 600 11 .06 in `ink`, 8 px in, baseline g+13:
  GUARD ARMED on `text`, GUARD HOLDING on `alert`. The limits follow 7 px after it, 500 11 .05 in `text`, same baseline, and wrap at
  290 to lines that start at x 40, every 16 px. The card grows by 13 + 16 × lines.
- **Room:** the info line is 250 px and its two texts keep 10 px apart; a long pace drops to its signed points (in English only a
  share after a reset such as WED 11:59 PM asks for it). The guard's pill is never wrapped.

### 3.5 Taskbar strip

Plate, left to right: key, 2 px, block, gap, key, 2 px, block, gap, end cap. The left is the session, the right the week.

| Taskbar | 48, 40, 36 | 32 | 30 |
|---|---|---|---|
| Plate top / height (fully round, `bg`) | 8, 4, 2 / 32 | 2 / 27 | 2 / 25 |
| Inset of the content, on every side | 4 | 3 | 3 |
| Height of the blocks | 24 | 21 | 19 |
| Key (`accent_alt`, left end radius half its height): pads, type | 10 and 6, 600 12 .05 | 8 and 5, 600 11 .05 | 7 and 4, 600 11 .05 |
| Key's baseline, from the plate's top: in the block's middle, so at 100 % | 21 | 18 | 17 |
| Block: least width, side pads | 40, 5 | 35, 4 | 32, 3 |
| Number, in digit cells, right-aligned in the pads | 700 16 | 700 14 | 700 13 |
| Number's baseline, from the plate's top: in the block's middle, so at 100 % | 23 | 20 | 18 |
| Gap after a block | 3 | 3 | 2 |
| End cap: width (right end radius half its height) | 22 | 19 | 17 |
| Rails and outline: line, 1 px of `bg` inside it | 2 | 1 | 1 |
| Critical: the fill gives up, left and right | 2, 1 | 1, 0 | 1, 1 |
| Whole strip with 13% and 2%, then 100% twice | 180, 198 | 155, 171 | 140, 154 |

A block's width is max(least, number + both pads), rounded to whole px. So the width follows the digits and nothing else: no
severity, link state or guard state changes it. At 30 px the words are 11 px (the floor for the strip), where the approved figure
scales the whole strip by .78 and lands on 9.4. The digits are 13 px in place of 12.5, and the numbers stand 1 to 2 px further right.
The plate and the blocks are the same size.

**States**

- *Warning:* the block in `warn`, and rails of its width over and under it, 1 px away.
- *Critical, or over the cap:* the fill in `alert`, narrowed by the table; 1 px of `bg` round it; then the outline. The number does not
  move. The outline stops 1 px short of both neighbours.
- *Not live:* blocks, rails, outlines and cap in `stale` (loading: `text_dim`, the blocks unlit with `--`). Keys keep `accent_alt`.

**The end cap's marks,** at 48 to 36 / 32 / 30 px:

| State | Colour | Mark |
|---|---|---|
| Live | `accent` | None |
| Paused | `accent_alt` | A cut 3 px wide from x 7 / 6 / 5: two bars |
| Stale, loading | `stale`, `text_dim` | A cut across the middle, 2 / 3 / 3 px tall: y 11 to 13 / 9 to 12 / 8 to 11 |
| Offline | `bg` | An outline 2 px wide in `stale`, the same shape |
| Rate limited | `stale` | Corners radius 8, and a disc of radius 8 / 7 / 7 cut out at the middle of the right edge |
| Guard holding, whatever the link | `alert` | A square stop mark in `ink`, 8 / 7 / 7 px, at x 6 / 5 / 4 and y 8 / 7 / 6 |

The strip has no words but 5H and 7D, so nothing grows with the language: `5S`, `7J` and `7G` are narrower. Armed draws nothing.

### 3.6 Tray icon

Drawn from `GRID` in [`variants/federation.py`](variants/federation.py). Rows and columns are counted from 0. The strip's half-pill is the
lamp, with the same five marks, so one language serves both. The block beside it is the gauge: 14 steps at 16 px.

| | 16 | 20 | 24 | 32 |
|---|---|---|---|---|
| Rim of the plate (`bg`) and gap between the parts | 1, 1 | 1, 1 | 2, 2 | 2, 2 |
| Cap width, art height | 5, 14 | 7, 18 | 7, 20 | 10, 28 |
| Px each row gives up at the cap's corners | 4 2 1 1 | 5 3 2 1 1 | 5 3 2 1 1 | 7 5 4 3 2 1 1 |
| Block, x and width | 7, 8 | 9, 10 | 11, 11 | 14, 16 |
| Outline and rail, then the `bg` inside it | 1, 1 | 1, 1 | 2, 1 | 2, 2 |
| Stale, the rows cut | 7–8 | 9–10 | 11–12 | 14–17 |
| Paused, the columns cut | 3 | 4 | 4–5 | 6–7 |

- **Plate:** the whole icon, its left side following the lamp's corner rows, the other corners broken by 1 px (2 and 1 from 24 px).
- **Lamp:** live `accent`; paused `accent_alt`, cut into two bars; stale `stale`, cut across; offline `stale`, hollow; rate limited
  `stale`, square corners and a round bite 3 / 4 / 4 / 6 deep from the left.
- **Block:** `track`, filled from the bottom in whole rows with the session percent: round(height × percent), at least one row above 0.
  `ok`, `warn` or `alert`; `stale` when not live; paused keeps its colour. Loading: the stale lamp in `text_dim`, no fill.
- **Warning:** a rail along the top and the foot of the block, then `bg`, and the gauge fills what is left. **Critical:** the same on all
  four sides.
- The closest two of the five states differ by 20, 50, 30 and 92 pixels at 16, 20, 24 and 32 px.

### 3.7 Transparent

- *Widget.* Leave out the plate and cut the elbows' insides out for real. Give each row a black block of its own before drawing it:
  29,y−1 to 292,y+28, `bg`. It stands 3 px from the column and 3 px from the next row, the frame's own gap, so the desktop shows
  between blocks as black did. The pace mark ends at y+28. The message pill needs no backing.
- What stays `bg`: the inside of the offline cap, and the 2 px between a critical block and its outline.
- *Strip.* Leave out the plate. Keep `bg` inside the critical outline (1 px), inside the hollow cap, and round the warning's rails: 1 px
  between rail and block and 1 px outside the rail, because yellow on a light taskbar is 1.2:1. Cuts and bites show the taskbar.

### 3.8 Pointer response (a proposal)

The frame brightens and holds while the pointer stays: two frames, 60 ms each. The title block (the strip: the end cap) mixes
18 % then 35 % `text_bright` into its fill. While the guard holds, the red block does the same. Nothing moves, and with
`reduce_motion` on nothing brightens. The other variants brighten their own frame the same way: the red frame, the outer outline, the wall.

### 3.9 Dashboard

- **Limit card.** Its word stands after the title in the card's header: 700 11 .06 in `ink`, 8 px pads, square, 18 px tall; the dim
  filler gives way to it. A warning puts the 46 px number and its `%` on a block in `warn` (pads 7 and 9, the text 3 px higher): 46 px tall,
  6 px from the header and from the chips. Critical: the same in `alert`, plus a 2 px outline 2 px away. The fill gives up 1 px at its
  top and its foot (44 px tall, the digits stay), so the outline ends 3 px from both, the frame's own gap; and the block moves 4 px
  right, so the outline lines up with the card's edge. The card's height does not change.
- **Stale.** The message is a 20 px `stale` pill over the cards. Each limit card is wholly in `stale`, with `ink` on its blocks: title,
  meta, word, number, chips, lit cells, pace mark, lines, pace tag. Unlit cells are `stale` mixed 24 % into `bg` (#262627), because `track` is
  blue. Words and border are 8.06:1 on black, lit cells 5.8:1 on unlit ones. Two shapes say it as well:
  - A closed border, which no other card has: 2 px `stale`, as wide as the card (324.7 px), from the header's foot (y 18) to 4 px under
    the card (y 156), bottom radius 9. The title and the meta keep only their top corners round, so the header is the border's top. What
    is under the header moves in 10 px on each side.
  - The header's filler is `stale` cut through: 8 px, a 2 px gap, 8 px, as the strip's stale cap is.

  The pace mark has 2 px of `bg` round it, so it shows on lit cells of its own grey. A warning or critical card keeps its word, its block
  and its outline.
- **Keys** are filled, never outlined: `border` with `ink`, the main action `accent`. Hover mixes in 30 % `text_bright`, pressed 18 % `bg`.
  Disabled: `track` with `text_dim`. Focus: a 2 px `text` outline, 2 px away, 1 px in a set of keys.
- **A set of keys** (the segmented control) is one pill cut by 3 px gaps: unlit `border_dim` with `text`, the choice `accent` with `ink`. In a
  card's header it takes the meta's place, 18 px tall, so only its right end is round. The accent switch keeps its approved pills.
- **Fields:** a `track` block with a 6 px edge at the left: `border`, `accent` in focus, `alert` on a bad value with a 2 px outline 2 px away,
  `border_dim` when disabled. A select ends in a half-pill cap in the edge's colour, with a small `ink` arrow.
- **Toggles:** a 41 × 18 pill in two halves with a 3 px gap. On: the right half `accent`. Off: the left half `border`. The other half is `track`.
  The word beside it says it again.
- **Chips:** filled pills, 16 px, `ink` on `border`, `ok`, `accent`, `warn` or `alert`. A step still to come: `track` with `text_dim`.
  A level's remove button is a 24 px cap, 3 px after it, with a cross of two 10 × 2 px `ink` bars at its centre: Antonio's × is small
  and sits low.
- **Messages:** `surface_alt` with a half-pill edge, 10 px and a 3 px gap: `border` (note), `warn`, `accent` (the update banner, 16 px), `stale` (sign-in
  help). Errors have a wider `alert` edge with a `!` in it, so they differ by shape too; a refused field's has no plate.
- **Tables:** a 2 px `border_dim` rule under the heads, 1 px `track` between rows. Today: a `track` plate, `text_bright`, with an `accent` edge.
- **Charts:** the year and the week in `accent_alt` at 34, 55, 78 and 100 %, on `track`; today outlined in `accent`. The daily bars in `border`, today's in
  `accent`, the average line in `text_bright`.
- **Longer words.** Card headers: the filler goes first, then the meta is cut. A pace tag that does not fit its line goes to the next
  one. The nav's names have 112 px and shrink from 15 to 12 px before they are cut. Keys grow, and their row wraps.

## 4. Empire

In this section `s` is the scale, and `i`, `j` and `k` count rows, lines and cells. Tracking is in px.

### 4.1 Shapes and plates

- **Every slant is 60 degrees.** A plate of height h is a flat-top hexagon stretched sideways: its corner is `c = .2887 h`
  in from each end, its points at half height: `(c,0) (w-c,0) (w,h/2) (w-c,h) (c,h) (0,h/2)`.
- **Filled plate, black words: a state.** Yellow rising, hot red danger or hold, silver not live, orange chosen or normal.
- **Deep red plate (`track`), copper words (`text`): a button or an info chip.** GUARD is one: armed is not an alarm.
- **Hollow (a thin line): not lit.** A field to fill in, a disabled button, a step to come, a cell past the guard's cap.
- **Triangles:** pointing down, calm. Rising, warning. Forward, critical (hot red) or go (orange).
- **Red is structure, never a reading.** `border` when live, `border_dim` when the link is down.
- Kufam's capitals are .72 em tall; some digits (0, 2, 6, 8, 9) reach .732 em.
- Every word and number on a plate stands in its middle (2.10), and so does the head's line in its black band. The approved
  figures set them 1 to 3 px above it, by Kufam's line box; the baselines below are the centred ones at 100 %. The name in its
  tab keeps the approved baseline: the tab and the top band are one red shape, and the name sits between their two middles.

### 4.2 Floating widget

`H = 39 + 35.66 n + 9 (n - 1) + 24`, plus 25 with a message plate. Rows start at `r = 39 + 44.66 i` (64 with a message).

Draw in this order.

1. **Frame**, `border`: `(9,0) (291,0) (300,15.6) (300,H-15.6) (291,H) (9,H) (0,H-15.6) (0,15.6)`. Outside it is clear.
2. **Field**, `bg`: `(7.3,7) (292.7,7) (298,16.1) (298,H-18.1) (292.7,H-9) (7.3,H-9) (2,H-18.1) (2,16.1)`. What is left of the
   red is a 7 px top band, a 9 px base band and a 2 px outline.
3. **Lattice**, `accent_alt`, 1 px lines, inside the field from y 31 to H - 13. Level lines (their middles) at
   `36.47 + 22.33 k`. Diagonals at +60 and -60 degrees through the points `(150 + 25.79 j, 36.47)`. So a level line falls
   under each label and between two rows. With a message plate every y moves by +2.67 (39.14), which puts them back.
4. **Rails**, `border`: x 2 to 298, y 29 to 31 and y H-13 to H-11.
5. **Name tab**, `border`: `(0,0) (126.3,0) (110.7,27) (0,27)`. Its width is 12 + the name + 22. PLAN USAGE, `ink`, 800
   12 px, tracking 1.44, x 12, baseline 20.
6. **Age**, `text_dim`, 600 10 px, tracking .6, right edge 288, in the middle of the black band between the top band and the
   rail, y 7 to 29 (baseline 22 at 100 %).
7. **Status**: the lamp (14 x 12.12, top at 11.94), 6 px, the word (`accent`, 800 11 px, tracking 1.32, in the band's middle:
   baseline 22 at 100 %). Its right edge is 8 px left of the age, or 288 when there is no age. The lamp's middle, the word's and the
   age's are the band's, 18. In English, live: lamp x 141, word x 161.
8. Each **row**, from its `r`.

| Part of a row | Where | How |
|---|---|---|
| Lamp, calm | x 12 to 22, y r+4.5 to r+13.5 | Points down, `track` |
| Lamp, warning | x 12 to 23, y r+4 to r+14 | Points up, `warn` |
| Lamp, critical | x 12 to 22, y r+3 to r+15 | Points right, `alert` |
| Label | x 28 (29 for warning), baseline r+12 | `text`, 700 12 px, tracking .72 |
| Word | 6 after the label; y r+2 to r+16, corner 4 | A `warn` or `alert` plate, 9 px each side; `ink`, 800 10 px, tracking .8, in the plate's middle (baseline r+13 at 100 %) |
| Reset | Right edge 6 left of the percent's box, baseline r+11 | `text_dim`, 600 10 px, tracking .4 |
| Percent | Right edge 288, baseline r+13; box at least 48 wide | The number 800 21 px, the % 800 14 px straight after it; `ok` or `warn` |
| Percent, critical | Plate y r-3 to r+21, corner 5, right edge 288; the number starts 9 in | `alert` plate, `ink` number, 8 px after the % (down to 5 when the row is full). The number and its % on one baseline, the figures in the plate's middle (r+17 at 100 %) |
| Percent, critical, not live | The same | `stale` plate, `ink` number |
| Pace mark | 7 x 6, points down, its middle at 12 + 2.76 x the elapsed percent, y r+18 to r+24 | `text` |
| Gauge | x 12 to 288, y r+24 to r+35.66 | A `bg` box first, so no lattice shows between the cells |

**Gauge cells.** 40 triangles, `g = 1.6` px of black between neighbours. Cell k (from 0) starts at `x = 12 + 6.732 k` and is
13.46 wide, t is the gauge's top:
even k points up, `(x+6.73, t+1.6) (x+12.56, t+11.66) (x+.9, t+11.66)`; odd k points down, `(x+.9, t) (x+12.56, t) (x+6.73, t+10.06)`.
Lit cells in the row's colour; the rest `track`.

#### Status lamps

The six triangles of a hexagon, in a 14 x 12.12 box:
top `(7,5.01) (4.41,.53) (9.59,.53)`, upper right `(7.91,5.54) (10.5,1.05) (13.09,5.54)`, lower right `(7.91,6.59) (13.09,6.59) (10.5,11.08)`,
bottom `(7,7.11) (9.59,11.6) (4.41,11.6)`, lower left `(6.09,6.59) (3.5,11.08) (.91,6.59)`, upper left `(6.09,5.54) (.91,5.54) (3.5,1.05)`.

| Status | Lamp | Frame |
|---|---|---|
| Live | All six, `accent` | `border` |
| Paused | The left and right pairs `accent`; top and bottom `track` | `border` |
| Stale, no sign-in | Hollow, `stale` | `border_dim` |
| No link | Hollow, its upper right side gone | `border_dim` |
| Rate limited | The lower three `stale`, the upper three `track` | `border_dim` |
| Loading | The top one `text_dim`, the others `track` | `border_dim`; the name in `text_bright` |

Hollow: the hexagon `(3.5,0) (10.5,0) (14,6.06) (10.5,12.12) (3.5,12.12) (0,6.06)` less `(4.37,1.5) (9.63,1.5) (12.27,6.06) (9.63,10.62)
(4.37,10.62) (1.73,6.06)`. No link leaves out the part between `(10.5,0) (14,6.06)` and `(9.63,1.5) (12.27,6.06)`.

**Not live:** frame, rails and tab `border_dim`; the lattice at 55%; name, status, age, labels, resets,
percents, lit cells and pace marks `stale`. Calm row lamps stay `track`. A warning or critical row keeps its word, its lamp's shape and its plate, all
in `stale`, the words and the number on a plate in `ink`: nothing but a hold stays red or yellow.

**Message plate:** y 38 to 54, x 12 to 288, `stale`, corner 4.6. `ink`, 800 10 px, centred, in the plate's middle (baseline 50 at
100 %); tracking .8, or .2 when the text is longer than 35 characters. A text wider than 260 at tracking 0 breaks at its dot into two lines: the plate is 30 tall (its ends go straight between 8 px from the top and from the
bottom), tracking 0, the two lines 12 apart and in its middle as one block (baselines 51 and 63 at 100 %); rows, lattice and height move 14 px.

#### What gives way in a row

The row has 276 px. `fit()` in `variants/empire.py` tries these in order and takes the first that fits:

1. Everything as above (the normal set).
2. The tight set: 4 px gaps; the word's plate 6 px each side, tracking .4; the reset with no tracking; the percent's box as
   wide as its digits, or a critical plate 6 before and 5 after.
3. The reset without its clock, RST SAT: normal set, then tight. Word the day from `resets_weekday`, never by cutting the text.
4. No reset. The hover card has it.
5. The label with no tracking, then at 11 px, then at 10 px. Then it is cut with an ellipsis.

A scoped row's share (50% SHARE) has no short form: after step 2 it goes. When one row of a widget is set tight, every row with a
word is, so the plates match. Results in English:

| Row | 78% RISING | 93% DANGER or CAP 90% | 100% DANGER |
|---|---|---|---|
| SESSION | RST 7:39 PM | RST 7:39 PM (tight with CAP) | RST 11:59 PM, tight |
| WEEKLY | RST SAT 4:12 PM, tight | RST SAT 4:12 PM, tight | RST WED |
| FABLE WEEKLY | 50% SHARE, tight | Nothing | Nothing |

Rooms for other languages (px at the size given; measured on draft words):

| Text | Room | What gives way |
|---|---|---|
| Widget name, 800 12 px | 92, up to 110 while the status is short | Nothing: choose a short word |
| Status word and age together | 134 (142 with no age) | Word's tracking .04 em and the age's 0; then the age without its "ago"; then no age |
| GUARD, with its plate | 134 less the status word | The plate is left out |
| HOLD and its time, with their plate | 140 on a live link, where the lamp stands alone | HOLD alone |
| Status word beside HOLD, not live | 86 (NO LINK is 56) | Its tracking .04 em; then the lamp without its word |
| Message, 800 10 px | 260 a line at tracking 0, about 40 capitals | It breaks at its dot (above). The app's French, Spanish and Turkish "refused" texts need it, and French "no login" |
| Label with no word beside it | 112 beside RST SAT 4:12 PM | The steps above |
| Hover card: reset and pace on one line | 270 | Pace's "of pace", then its words: the points stay |
| Strip: window tag, 700 11 px | 17 (5H, 7J and 7G all fit) | 10 px, then 9 px |

FABLE HEBDOMADAIRE, the longest label, stays whole: 12 px beside a share, 11 px beside DANGER at 100%, 10 px beside SEUIL 90% at 100%. The last lines of the
controls board (`emp-controls`) draw old limit cards, these cases, a hold and a critical row on a dead link, and three strips.

#### The usage guard

- **Armed**: the head alone. A plate in the age's place: y 10.5 to 25.5, its middle on the band's, right edge 288, corner 4.33, 8 px
  each side, `track`; GUARD, `text`, 800 10 px, tracking .6, in its middle (baseline 22 at 100 %). The status keeps its lamp and word, 8 px left of it. Paused has it too. When the link is down (stale, offline,
  rate limited) the age matters more: it stays, the plate is left out, and the hover card's foot says the guard is armed.
- **Holding, live**: the same plate in `alert` with HOLD 2H 14M in `ink`. The lamp stands alone, 8 px left of it, without its word.
- **Holding, any other status** (paused, stale, offline, rate limited): the lamp and its word stay and the plate says HOLD alone, without its time:
  x 240.2 to 288 in English, the word's right edge at 232.2. The age is left out. The widest, NO LINK, starts at x 156.4: 30 px clear of the tab.
  The plate stays `alert` when the link is down.

### 4.3 Hover card

The widget's frame, head and rows, with these changes. `H = 39 + 62 n - 8 + 24`, plus 25 with a message.

- Rows every **62 px**: `r = 39 + 62 i` (64 with a message). The reset leaves the first line, so a word always
  has room, in the normal set.
- The lattice is pitched to the rows: level lines at `36.5 + 20.67 k`, diagonals through `(150 + 23.87 j, 36.5)`. Add 25 with a message.
- **Info line**, baseline r+49.66: the reset from x 12, the pace with its right edge at 288. 600 10 px, tracking .4, `text_dim`; a pace ahead is `text`. Each on
  a `bg` box, r+40.66 to r+53.66, 3 px wider on each side.
- **The guard's caps**, on a link that is not down: in each watched gauge the cells from the cap on are hollow: `k / 40 x 100 >= cap`, so 2 cells
  at 95% and 4 at 90%. `border`, the cell's triangle less one 1.2 px inside it: up `(x+6.73, t+4) (x+10.48, t+10.46) (x+2.98, t+10.46)`,
  down `(x+2.98, t+1.2) (x+10.48, t+1.2) (x+6.73, t+7.66)`. A lit cell covers a hollow one.
- **Guard foot**, only with the guard on: a 2 px rail and a black bar under it, as the head has. The rail starts 13 px under the last
  row's 54 px (y 230 with 3 rows), x 2 to 298. The bar reaches the foot rail. Height added: 35 armed, 54 holding.
  - Plate: x 12, 15 tall, corner 4.33, 9 px each side, 800 10 px, tracking .8, round its words: their capitals in its middle. Armed: GUARD
    ARMED, `text` on `track`. Holding: HOLD 2H 14M, `ink` on `alert`.
  - Facts: 600 10 px, tracking .4, `text`, 14 px apart, the last one's right edge at 288, on the plate's baseline (they stood a px under it
    before #73); what does not fit starts a new line at x 12, 19 px lower (a whole number of device px: 19 at 100 and 200 %, 19.2 at 125 %).
    Armed: each watched cap. Holding: RESUMES 6:26 PM, then each limit over its cap.
  - The plate's line and the facts' further lines stand in the middle of the black under the rail as one block: at 100 % the plate's top is
    10 under the rail's top and the baseline 11 under it, as approved.
  - Link down: the rail is `border_dim` and the facts and GUARD ARMED are `stale`. HOLD stays `ink` on `alert`.
  - The head then keeps its status and age, and draws no guard plate.

### 4.4 Taskbar strip

A plate 32 tall, centred on the taskbar. `k` is how much it shrinks: 1 at 48, 40 and 36 px; .84 at 32 px (26.9 tall); .78 at 30 px (25 tall). Everything is
drawn at `k`, text too. Numbers below are from the plate's top left corner at k = 1.

1. **Blade**, `border`: `(9.2,0) (w-9.2,0) (w,16) (w-9.2,32) (9.2,32) (0,16)`.
2. **Field**, `bg`: x 10 to w-10, y 1.5 to 30.5. The ends stay solid red.
3. Two items from x 17, 11 px apart, then 11 px and the lamp, then 15 px to the end.
4. An **item**: the tag (5H, 7D), `text`, 700 11 px, tracking .66, baseline 14.5; 4 px; the value with its %, `ok`, 800 16 px, baseline 14.5.
   Its gauge: 42 x 8 from y 20.5, 8 cells 9.33 wide and 4.667 apart, drawn and lit as the widget's. The item is at least 42 wide.
5. **Lamp**: 14 x 12.12, top at 9.94, as the widget's, with one change: paused, its top and bottom triangles are not drawn (`bg`, not `track`).
   No word stands beside it here, so the lamp itself must read as two pairs.

Every part keeps its place in every state, and the marks take free room. `x` is the item's left edge, `v` and `w` the value's left edge and width.

| State | Change |
|---|---|
| Warning | Value and lit cells `warn`. A rising triangle in `warn` right of the gauge: 9 x 8, x+45 to x+54, y 20.5 to 28.5 |
| Critical | Lit cells `alert`. A forward triangle in `alert`: 7 x 8, x+46 to x+53, the same y. The value in `ink`, 1 px lower (baseline 15.5), on an `alert` plate from v-3.5 to v+w+4, y 2.5 to 17, corner 4.2: it fills the gaps beside the value and moves nothing |
| Not live | Blade `border_dim`; tags, values, lit cells, triangles and the critical plate `stale`; the lamp of the status |
| Loading | As not live, in `text_dim`; `--` for a value |
| Guard holding | In the lamp's own box, instead of the lamp: a solid `alert` hexagon `(3.5,0) (10.5,0) (14,6.06) (10.5,12.12) (3.5,12.12) (0,6.06)` with an `ink` bar, 8 x 2, across its middle (x 3 to 11, y 5.06 to 7.06). `alert` also when the link is down |

An item with one digit is 45.3 wide. Its triangle then stands in the gap before the next part, 2 px clear of it at the least.

**Width.** It follows the digits and nothing else. 168.4 as approved (13% and 2%), 158.5 with one digit in
each, 178.2 with two in each, 197.9 at 100% and 100%, 152 loading. A strip that must not move as a value changes reserves 100% in both items: 198.

**Low taskbars.** At 32 and 30 px nothing but the scale changes, so the tags are 9.2 and 8.6 px there. Put the blade's top, height (27 and 25 at 1x), rails (at least one device pixel), the
gauge's top and the lamp's box on whole device pixels, or they blur.

### 4.5 Tray icon

A pixel belongs to a shape when its middle is inside. `m = size / 2`. A hexagon inset by i has half width
`a = m - i` and half height `.866 a`: `(m-a,m) (m-a/2,m-.866a) (m+a/2,m-.866a) (m+a,m) (m+a/2,m+.866a) (m-a/2,m+.866a)`.
`wall` is 1 at 16 and 20 px, 2 at 24 and 32 px.

The hexagon inset 0 in `border` (`border_dim` for stale, offline, limited and loading), then inset `wall` in `bg`. The **inside** is inset `2 wall`.

- **A tank.** The inside in `track`, its lower rows in the severity colour: `round(rows x percent / 100)` rows, at least 1 above zero.
  Warning: a rising triangle knocked out in `bg`; critical: a forward one. Their sizes (long side x depth): 8 x 7 at 16 px, 10 x 9 at 20 and 24, 14 x 12 at 32.
  Row k of the depth, from the point, is `2 max(1, round((k+1) long / 2 / depth))` wide.
- **Not live:** the status lamp. Stale: a ring in `stale`, 2 px thick (3 at 32 px). Offline: the ring less every pixel right of the middle, above `m + 1`
  and under the line of slope 2.9 from the centre. Paused: the left and right pairs of the six triangles in `ok`, top and bottom in `track`. Limited: the lower three in `stale`, the rest
  in `track`. Loading: the top one in `text_dim`. Their seams: 1 px diagonals (2 at 32 px) and a 2 px level one, `bg`.

The closest pair of the five states is stale and offline: 15, 20, 20 and 41 px apart.

The icon at 16 px (R frame, # black, t track, O lit, Y warning, S silver):

```
live                warning             paused              offline
................    ................    ................    ................
....RRRRRRRR....    ....RRRRRRRR....    ....RRRRRRRR....    ....rrrrrrrr....
...R########R...    ...R########R...    ...R########R...    ...r########r...
...R#tttttt#R...    ...R#tttttt#R...    ...R##tttt##R...    ...r#SSSSS##r...
..R#tttttttt#R..    ..R#ttt##ttt#R..    ..R#O##tt##O#R..    ..r#SSSSS####r..
.R#tttttttttt#R.    .R#YYYY##YYYY#R.    .R#OOO#tt#OOO#R.    .r#SSS########r.
.R#tttttttttt#R.    .R#YYY####YYY#R.    .R#OOOO##OOOO#R.    .r#SS#########r.
R#tttttttttttt#R    R#YYYY####YYYY#R    R##############R    r#SSS##########r
R#tttttttttttt#R    R#YYY######YYY#R    R##############R    r#SSS##########r
.R#tttttttttt#R.    .R#YY######YY#R.    .R#OOOO##OOOO#R.    .r#SS######SS#r.
.R#tttttttttt#R.    .R#Y########Y#R.    .R#OOO#tt#OOO#R.    .r#SSS####SSS#r.
..R#tttttttt#R..    ..R#YYYYYYYY#R..    ..R#O##tt##O#R..    ..r#SSSSSSSS#r..
...R#OOOOOO#R...    ...R#YYYYYY#R...    ...R##tttt##R...    ...r#SSSSSS#r...
...R########R...    ...R########R...    ...R########R...    ...r########r...
....RRRRRRRR....    ....RRRRRRRR....    ....RRRRRRRR....    ....rrrrrrrr....
................    ................    ................    ................
```

### 4.6 Transparent

- **Widget.** The field and the lattice go; the desktop shows. Left: the frame as a ring (frame less field), both rails, the tab, and the head's field
  (y 7 to 29, black as before). Each row gets a `bg` screen of its own: x 6 to 294, y r-4.5 to r+37.66, corners cut 4 px across and 6.93 down. A
  message plate needs none. All words stay on black or on a plate, so no colour changes.
- **Strip.** Left: the blade as a ring, its ends solid. Each item on a `bg` screen 4 px wider and 2 px taller on each side, corners cut 3
  and 5.2, and at least 60 wide when the item is a warning or critical, so it reaches past the triangle. The lamp, or the hold, on a `bg` hexagon
  round its middle, 22 x 19.

### 4.7 Dashboard

| Part | Rule |
|---|---|
| Plate (button, chip) | 26, 18 or 15 px tall, corner .2887 of it; a button's words 800 11 px, tracking .12 em, 17 px from each end |
| Button | Rest `track` and `text`; hover `border_dim` and `text_bright`; pressed `text_dim` and `ink`; disabled a 1.2 px hollow plate in `border_dim`, words `text_dim` |
| Main button, the chosen one | `accent` and `ink`; hover `accent` mixed with 32% white; pressed as above |
| Focus | A 2 px `accent` hexagon, 2 px clear of the plate. On the accent triangles, which tile, it runs inside their sides (`ink` on the lit one) |
| Field | A hollow 28 px plate: line 1.2 px `border`; focus 2.4 px `accent`; invalid 2.4 px `alert`, with the reason under it behind a forward triangle |
| Select, time | The same, with a 9 x 8 triangle pointing down, 13 px from the end |
| Toggle | A 42 x 18 plate, corner 5.2, a 9 x 10 triangle, and the word. On: the plate filled with `accent`, the triangle `ink`, forward, at x 25. Off: a hollow plate, 1.4 px `border_dim`, the triangle `text_dim`, backward, at x 8. Disabled: hollow both ways, line and triangle `border_dim`. Focus: the ring alone is added, 2 px wide, 2 px clear |
| Table | Today is the nav's selected plate across the row: `track`, pointed ends, its day and cost in `accent` |
| Heat maps | Hexagon cells. Level 0 is `track` at 45% over `bg`; 1 to 4 are `accent` at 36, 56, 78 and 100%. Today is a square with a 1.5 px outline |
| Daily chart | Copper bars (`text_dim`) on the lattice, today `accent`; the average a dashed 1.5 px `text_bright` line with black edges |
| Banner | The strip's blade in `accent` |
| Callout, error | A 3 px bar at the left: `border`, `warn` with a rising triangle, `alert` with a forward one |
| Download | The limit card's 32 cells, at most 430 px wide |
| Sign-in help | A `stale` bar and a `stale` plate for its title |
| Limit card, warning | Lamp, title, the word on a 15 px plate; number and cells `warn`; the forecast in `text` |
| Limit card, critical | The same in `alert`, and the number in `ink` on a plate 38 px tall, corner 11, 15 px each side |
| Not live | Only the limit cards and the week's split. The field becomes a grey plate, `stale` at 25% over `surface` (#2f2c2d). The 5 px top bar, the 1.5 px rule, the 1 px outline, every word, the number, the lit cells and the pace mark are `stale`; unlit cells are the plate's grey on the gauge's black; info plates are `bg` with `stale` words. A card that was RISING or DANGER keeps its lamp, its word and its plate: `stale`, with `ink` on them. The window's frame, the brand, the nav and the other cards stay lit. In the header and in data health STALE, the data age and UPDATED are `stale`, and the lamp is hollow. A message plate, 20 px tall, sits over the cards. `stale` is 5.95:1 on the plate, 9.03:1 on black |

Words 40% longer: a button, a chip and a plate grow with their word, and a row of them wraps. A card's head has one line: its meta gives way first (ellipsis), never the
title or the severity word. The accent triangles hold three letters. The nav has 116 px for a name: 13 px, then 12 and 11 px.

## 5. Republic

Its own two colours beside the roles are the greens `key_mid` and `key_deep`. Below, "pale" is `accent_alt` and "pink" is `accent`.

### 5.1 Shapes

One rule: **what can be pressed or tells a state is a slanted key; what only holds a value is an upright box or a keystone
outline.** No curves, no triangles, no blur. Everything is a filled polygon or a ring (one polygon minus another).

| Name | Points, in order |
|---|---|
| `key(x, y, w, h)` | `(x+.35h, y) (x+w+.35h, y) (x+w−.35h, y+h) (x−.35h, y+h)`. It leans 35° right and turns about its middle, so `x` and `w` are its edges at half height |
| `key_ring(x, y, w, h, t)` | `key(x, y, w, h)` minus `key(x+t, y+t, w−2t, h−2t)`. `t` is 1 px on the widget and the hover card. (The approved sheet asks for 1.5 px there; the browser draws 1, and that is the approved look) |
| `wide_top(x0, y0, x1, y1, d)` | `(x0, y0) (x1, y0) (x1−d, y1) (x0+d, y1)` |
| `wide_foot(x0, y0, x1, y1, d)` | `(x0+d, y0) (x1−d, y0) (x1, y1) (x0, y1)` |

**Keystones alternate.** A frame is wide at the top. Keystones stacked inside it go wide top, wide foot, wide top: the
hover card's reading cells, the critical outlines down the widget's rows, the dashboard's cards. On the strip the critical
keystone is wide at the foot, so its left side runs beside the slanted key.

### 5.2 Type

**B** is `TitilliumWeb-BoldItalic`, **S** is `TitilliumWeb-SemiBoldItalic`. Written as face, size, tracking in px.
Digits are equal width; nothing is drawn under 10 px in the widget.

### 5.3 Colours by state

| What | Live, suspended | Stale, no link, rate limit, no identity | Awaiting |
|---|---|---|---|
| Frame: outer outline, display outline, title | `border` | the same | the same |
| Row label | `text` | `text_dim` | `text_dim` |
| Reading, lit keys, severity chip, critical outline, warning rule | `ok` / `warn` / `alert` | `stale` | `text_dim` |
| Unlit keys, hairlines between rows | `track` | the same | the same |
| Pace sliver | `text_bright` | `stale` | not drawn |
| Reset line | `text_dim` | `text_dim` | `text_dim`, "RST --" |
| Age | `text_dim` | `stale` | none |
| Cluster boxes 2 and 3, the four foot keys | pink, pale / pale, deep, pink, mid | `stale` | `text_dim` |

### 5.4 Floating widget

`H = 53 + 49n`, plus 25 with a message, 39 with one of two lines. Draw in this order.

1. **Plate:** `wide_top(0, 0, 300, H, 18)` in `surface`.
2. **Outer outline, 2 px, `border`:** the plate minus `(2, 2) (298, 2) (280, H−2) (20, H−2)`.
3. **Display outline, 1 px, `border`:** `(9, 31) (291, 31) (279, H−15) (21, H−15)` minus `(10, 32) (290, 32) (278, H−16) (22, H−16)`.
   The 18 px foot inset is the same for every row count, so the sides stand steeper on a taller widget.
4. **Title:** "PLAN USAGE", B 11, 1.54, `border`, x 14, baseline 19. It ends at 85.3.
5. **Box cluster,** 10.7 after the title's end (`c` = 96 in English): a 9 × 6 outline at `(c, 10)`, 1 px `border_dim`;
   9 × 6 pink at `(c+7, 14)`; 9 × 6 pale at `(c+14, 18)`. It is left out when its end (`c+23`) would come within 10 px of the
   foot of the first key to its right (that key's left edge less 4.9), as beside SUSPENDED and RATE LIMIT with a guard key.
6. **Status key,** right edge at 282, y 8 to 22. Width = word + 34 with a lamp, word + 19 without. The word: B 11, 1.32, its
   right edge at 272.5, baseline 19: a fixed place from the key's right end, as the lamp before it differs by state (the approved
   figures had 273). The words of the guard key (7), a row's key and the strip's keys stand by their italic ink in the middle of the
   slanted key, row by row (`common.Board.across`), in every language (#73).

   | Status | Plate | Lamp, at key left + 10 |
   |---|---|---|
   | LINKED | `key`, pink | `key(·, 11.5, 7, 7)`, ink |
   | SUSPENDED | `key`, pale | the same key cut into two bars in ink: its first 2.5 and last 2.5 px |
   | STALE, NO IDENTITY, AWAITING | `key_ring`, 1 px, state tone | none |
   | NO LINK | the same ring | `key(·, 11, 8, 8)` without its middle 2 px (y 14 to 16): a lamp broken in two |
   | RATE LIMIT | the same ring | `key_ring(·, 11, 10, 10, 1)` with its lower half (y 16 to 21) filled; the fill runs on into the key's foot line. The approved figure draws it 10 px: its 1 px border is outside the 8 px box |

   On a hollow key the word is in the state tone. Pink says linked and nothing else in this place: a key that is lit but not linked is pale.
   In English the LINKED key is x 207.3 to 282, and its word starts at 231.8.
7. **Guard key:** B 11, 1.1, baseline 19; width = word + 18, the word's ink in the key's middle (in English GUARD starts 8.5 in from
   the left); y 8 to 22.
   Armed: a `key_ring` 1 px in `border`, GUARD in `border`, its right edge 10 px left of the status key's left edge.
   Holding: a filled key in `alert`, HOLD · 2H 14M in ink, in the place of LINKED (right edge 282).
   Holding while the status is not live: HOLD alone, beside the status key, as GUARD stands. The countdown is on the hover card.
8. **Foot band:** four small keys `(x+4.2, H−11) (x+11, H−11) (x+6.8, H−5) (x, H−5)` at x 30, 39, 48, 57: pale, `key_deep`,
   pink, `key_mid`. The age: S 11, 1.1, right edge 266, baseline `H−4`.
9. **Message** (stale, no link, no identity): a 1 px box in the stale tone, x 28 to 270, y 35 to 53; B 11, .55, x 37,
   baseline 48. Two lines: y 35 to 67, baselines 48 and 62.
10. **Rows.** The first row's top `y` is 37 (62 under a one-line message, 76 under two), then every 49.

   | Part | Geometry |
   |---|---|
   | Hairline, from row 2 | x 28 to 196, `y−4` to `y−3`, `track` |
   | Label | B 12, 1.2, x 28, baseline `y+12` |
   | Severity key (or CAP 95%) | left `L` = label end + 12; `key(L, y+1, word + 17, 13)`; the word B 11, 1.1, ink, baseline `y+11`, its ink in the key's middle (CRITICAL starts at about `L+8.5`) |
   | Gauge, 12 keys | `key(32 + 13.25k, y+17.5, 10.25, 11)`, k 0 to 11 |
   | Pace, t = elapsed 0 to 1 | `key(30 + 156t, y+15.5, 4, 15)` in `surface`, then `key(31 + 156t, y+16.5, 2, 13)` |
   | Reset, or the share | S 11, .88, x 28, baseline `y+41` |
   | Percent sign | B 16, right edge 266, baseline `y+27.5` |
   | Number | B 29, right edge 1 px left of the sign's left edge, baseline `y+32`. No reading: "--" at the same place. In a critical row the number and its sign move together, the figures to the keystone's middle (baselines `y+31` and `y+26.5` at 100 %) |
   | Warning | `key(221, y+36, 46, 3)` in `warn` |
   | Critical, rows 1 and 3 | `wide_top(204, y+3, 274, y+40, 5)` minus `wide_top(206, y+5, 272, y+38, 5)`, `alert` |
   | Critical, rows 2 and 4 | `wide_foot(202, y+3, 275, y+40, 5)` minus `wide_foot(204, y+5, 273, y+38, 5)` |

### 5.5 Hover card

The widget's frame, head, foot band and message, taller. `H = 50 + 66n`, plus 25 with a message, plus
`39 + 15 × lines` with a guard. It has no transparent margin.

- **Rows** every 66 from 37 (62 under a message). Label, key, gauge and pace as in the widget; the hairline is at `y−5`.
- **Reset:** always the time, never the share: S 11, .88, `text_dim`, baseline `y+41`.
- **Pace:** S 11, .55, baseline `y+54`; `text` when ahead of pace, else `text_dim`.
- **Reading cell,** x 201 to 273, y to `y+57`, d 6: `wide_top` in rows 1 and 3, `wide_foot` in 2 and 4. Normal and warning:
  1 px `border_dim`. Critical: 2 px in the severity colour. Each ring is the outer shape minus itself inset by its stroke on all four sides, with the same d.
- **Number:** B 27, baseline `y+37.5`; the sign B 16, right edge 264, baseline `y+33`. With tenths: B 22, baseline `y+35`,
  and the sign B 13, baseline `y+31.5`. The warning rule is `key(218, y+43, 46, 3)`: further left than the widget's, clear of the cell's side.
- **Guard panel:** top `g = 37 + 66n` (+25 under a message), height `27 + 15 × lines`: `wide_top(24, g, 274, g+h, 5)`, 1 px,
  `border_dim` armed, `alert` holding. The lead: B 11, 1.54, x 39, `border` or `alert`. The lines: S 11, .55, `text`, every 15 under
  it. The lead and its lines stand in the panel's middle as one block: baselines `g+17` and `g+32` at 100 %. Armed: the caps. Holding:
  the limits over their caps, then the resume time on its own line.

### 5.6 Taskbar strip

Drawn at 32 px high and centred in the bar. With `h = round(bar height / scale)`, the bar in logical px: `fit` is 1 when `h` is 36
or more, else `(h − 5) / 32`, which is .84 at 32 and .78 at 30. Draw everything at `scale × fit`. Width `W = 176 + k1 + k2`, where a
key's `k` is its word + 15: 237 in English.

1. `wide_top(0, 0, W, 32, 7)` in `surface`; its outline 1.5 px `border`: minus `(1.5, 1.5) (W−1.5, 1.5) (W−8.5, 30.5) (8.5, 30.5)`.
2. Inner outline 1 px `border_dim`: `(4, 4) (W−4, 4) (W−10, 28) (10, 28)` minus `(5, 5) (W−5, 5) (W−11, 27) (11, 27)`.
3. **An item** whose key starts at `x`: 17 for 5H, then value + 58 for 7D. `key(x, 8, k, 16)` in pale, the word B 12, .72, ink,
   baseline 20, its leaning ink in the middle of the key (#73; 5H starts at about `x+6.25`). The value starts at `v = x + k + 8`: B 17, baseline 19, left-aligned, the sign in the same size.
   Eight cells `4.125 × 3` at `v + 5.125i`, y 24 to 27.
4. **Lamp** at `l` = the last value + 57, `key(l, 10, 9, 12)`.

| State | What changes |
|---|---|
| Warning | Value and cells in `warn`. Clear the inner outline under them with `key(v−2, 27, 45, 1)` in `surface`, then a rule `key(v−2, 28, 45, 1.5)` |
| Critical | Value and cells in `alert`. Before them, a keystone over the inner outline: `wide_foot(v−3.5, 3.5, v+46, 29.5, 3.5)` in `alert`, then `(v+1.5, 5) (v+41, 5) (v+44.5, 28) (v−2, 28)` in `surface`. The value moves to `v+1.5`, so its first digit clears the line; 100% stays at `v`, and so do the cells |
| Guard holding | The item over its cap is critical. The lamp gives its place to `key(W−30.5, 8, 17, 16)` in `alert`, barred by `key(W−26, 14.5, 8, 3)` in ink: 2 px or more clear of 7D's keystone when the week holds, at every scale and bar |
| Stale | Keys, values and cells in `stale`, the warning rule and the critical keystone too: they keep their shape, not their colour. The lamp is a `key_ring`, 2 px |
| No link | The same greys; the lamp without its middle 4 px (y 14 to 18), broken in two |
| Rate limit | The same greys; the 2 px ring with its lower half filled |
| Suspended | Live colours; the pink lamp cut into two bars, its first 3 and last 3 px |
| Awaiting | `text_dim` for keys, values ("--") and the lamp's ring |

### 5.7 Tray icon

**One leaning key on a keystone plate, filling from its foot
with the session percent, under a pink lamp.** Other sizes scale the nearest column. Coordinates are pixel edges.

| Size | 16 | 20 | 24 | 32 |
|---|---|---|---|---|
| Plate rows; narrows per side | 1 to 15; 1 | 1 to 19; 1 | 2 to 22; 2 | 2 to 30; 2 |
| Outline | 1 | 1 | 1 | 2, then a gap of 1 and an inner line of 1 in `border_dim` |
| Key rows; left at the foot; width; head's shift | 3 to 13; 4; 5; 4 | 4 to 16; 5; 6; 5 | 5 to 19; 6; 7; 6 | 7 to 25; 8; 9; 8 |
| Lamp: left, top, width × height, shift | 2, 3, 3 × 3, 1 | 3, 4, 3 × 4, 2 | 3, 5, 4 × 4, 2 | 6, 7, 5 × 5, 2 |
| Rim of a hollow key | 1 | 1 | 1 | 2 |
| End pieces of a broken key, rows | 3 | 4 | 4 | 6 |
| Gap between the paused bars | 1 | 2 | 3 | 3 |
| Warning base, rows | 1 | 2 | 2 | 3 |

The plate is the full width at its top row. In row `r` from the plate's top it has stepped in by `floor(r × (narrows + 1) / rows)`
on each side. In row `r` from a key's foot, the key has moved right by `floor(r × (shift + 1) / rows)`.

| State | Outline | Key |
|---|---|---|
| Live | `border` | unlit `key_deep`, lit `ok`, the lamp in `accent` |
| Warning | `border`, the base rows in `warn` | lit `warn`, the lamp |
| Critical | `alert` all round | lit `alert`, the lamp |
| Suspended | `border` | two bars, unlit `key_mid`, lit in the severity colour; no lamp |
| Stale, no identity, awaiting | `stale`, no inner line | unlit `key_grey`, lit `stale`; no lamp |
| No link | `stale` | only its two ends, in `stale` |
| Rate limit | `stale` | a hollow key, its lower half filled, in `stale` |

`key_grey` is `#383f3d`, `stale` at 35% over `surface`: `track` is too dark to see here (1.35:1 on the plate, against 1.87:1).

The whole plate filling from the bottom was tried first: it reads as a bucket, not as a panel. So did
this plate when it narrowed by 2, 3, 3 and 4 px a side: keep the sides this steep.

### 5.8 Transparent

**Widget.** Skip step 1 (and the hairlines). Both outlines, every lit key and the cluster stay. Free words and readings
get a black plate (`surface`) of their own, drawn before them, so the desktop shows between:

| Behind | Plate |
|---|---|
| Title | `(10, 8) (E, 8) (E−9.8, 22) (10, 22)`, E = the word's end + 9 |
| Label | `(24, y) (E, y) (E−9.8, y+15) (24, y+15)` |
| Reset | `(24, y+31) (E, y+31) (E−9.8, y+43) (24, y+43)` |
| Gauge | `key(29, y+15.5, 161, 15)` |
| Reading | the outer shape of the row's critical outline (wide top, wide foot, in turn) |
| Age, starting at `A` | `(A−3.6, H−14) (270, H−14) (270, H−2) (A−12, H−2)` |
| Message box, hollow status and guard keys | their own shape, filled |

**Strip.** The plate goes; outlines, keys and the lamp stay. Each value and its cells stand on
`wide_foot(v−3.5, 3.5, v+46, 29.5, 3.5)`: draw this plate first, then the warning rule (without the cut under it) or the critical
keystone. The lamp stands on the same key 2 px larger all round, `key(l−2, 8, 13, 16)`, in every state: the gap of a broken, half
filled or barred lamp is black, never the taskbar. The hold key is solid and needs none.

### 5.9 Long words: where each room ends

The skin measures; the controls board (`rep-controls`) shows the steps in French, Spanish and Turkish.

| Room | Ends at | What gives way, in order |
|---|---|---|
| Head | from x 14 to 282; 10 between keys, 8 after the title | the cluster (step 5 of the widget says when); HOLD's countdown; the title's tracking, then its size to 10. The status word stays whole: about 150 px of word fit beside a 71 px title |
| Label and its key | the key's tip (its right edge + 4.6) at x 196 | once the tip passes 188, the gauge's end, the label's tracking 1.2 → .12; if it still passes 196, the label at 10 px with no tracking, 9 before the key, the key's word at .22 in a key 13 wider than it; then the label is cut with "…" |
| Reset, pace | x 28 to 196 | tracking to .22, then 10 px. The weekday stays |
| Message | x 37 to 261: 224 | tracking to 0; then two lines, cut at the dot (39 px in place of 25) |
| Reading | 66 px: "100%" is 58 | nothing: the sign has no space before it in any language |
| Guard panel's lines | x 39 to 259: 220 | wrap between facts, a line more each time |
| Strip key | the word's own width + 15; the strip grows with the two words, 8 px at most | tracking to 0, then 10 px |
| Dashboard card title and meta | the card less 36 | the meta tag's tracking, then the meta is cut. The severity key stays whole |

Examples: FABLE WEEKLY with CRITICAL takes the first step (its tip goes from 195 to 182), HEBDOMADAIRE with CRITIQUE too (194).
FABLE HEBDOMADAIRE with CRITIQUE takes the second (192).
Capitals with marks (É, İ, Ş) keep clear of the plates: the line boxes above already hold them.

### 5.10 Dashboard

- **Cards** are `wide_top` or `wide_foot` with d 13: outline 1.5 px `border`; inner outline 1 px `border_dim`, 5 px in, from y 30.
  Side by side and one above the other they alternate, so neighbours meet along parallel slanted gaps. A full-width card is wide at the top.
  The sheet names the wide-foot cards of each page by their `data-card`; a page that moves its cards moves those names.
- **Status key in the header:** `key(851.6, 18, 86.9, 20)` in pink, the word B 12, 1.68, ink, baseline 32; its lamp `key(·, 23.5, 8, 9)` in ink, 13 from
  the key's left. Suspended: pale, the lamp cut into two bars of 3 px.
- **Limit card, warning and critical:** the word on a 16 px key, 16 after the title. The number takes the colour. Warning: a 3 px
  slanted rule under it. Critical: a 2 px keystone round it that leans as its card does (d 6, x −11 to +13 on a wide-top card, −7 to +14 on a wide-foot one).
- **Stale:** only the limit cards and the week's split go grey, and they go wholly. The field becomes a grey plate, `stale` at 25% over `surface` (#292f2e).
  Both outlines, the title, the meta's box, every word, the first chip (ink on it), the lit keys, the verdict's box and the pace sliver are
  `stale`; the second chip is a hollow key; unlit keys are `bg`, and the sliver has black edges. A card that was elevated or critical keeps its
  key, rule or keystone, in `stale`. The header, its box cluster, the nav and the other cards keep their colours. The status key is hollow with no lamp,
  the data age and UPDATED are `stale`, and the message stands in a 22 px `wide_foot` (d 8, 1.5 px) over the cards. `stale` is 5.40:1 on the
  plate, `ink` on `stale` 8.32:1.
- **Keys** (buttons 22 px high, Refresh 20, switch 21, segments 22 or 16 in a card's head): the plate is a `::before` skewed −35°, the words stay upright.

  | | Default | Main action, chosen |
  |---|---|---|
  | Rest | `key_deep`, `text` | pink, ink |
  | Hover | a 1.5 px pale line inside, `text_bright` | a 2 px `text_bright` line inside |
  | Focus | a 2 px `border` ring, 2 px out, on the slant | the same |
  | Pressed | pale, ink | `text_bright`, ink |
  | Disabled | a dashed `border_dim` outline, `text_dim` | the same |

- **Toggle:** a 42 × 16 slanted slot, 1 px. Off: `key_mid`, a hollow 16 × 10 key at the left. On: `border`, a pink key at the right.
- **Fields** are upright boxes, 26 px, 1 px `border_dim`: they hold a value. Focus: the 2 px ring. Invalid: the line in `alert` and a
  second one 2 px out, and the reason below beside a "!" on an `alert` key. A select's mark is the nav's two bars, small.
- **Chips:** a plain one is an upright tag, 1 px `key_mid` (`ok` when on pace). Severity, main and step chips are keys: done pale, now pink,
  next hollow, failed `alert`. The guard's chips are the widget's keys: armed hollow, line and word in `border`; holding filled in `alert`.
  The board's armed chip is `.nm-chip.is-armed`; the app's is `.nm-chip.is-ok` inside `#guard-live`.
- **Callout:** a 2 px rule at the left and the first word on a key, pale or `warn`. **Error:** a 2 px `alert` keystone.
  **Banner:** a `wide_foot` in pink, d 16, on `surface_alt`. **Sign-in help:** a `wide_top` in `stale`, d 12, its title on a hollow key.
- **Update progress:** the limit card's gauge, 32 cells in 16 keys, the last one cut on its slant.
- **Table:** today on `surface_alt` behind a 6 × 11 pink key.
- **Charts:** daily bars in `key_mid` with a 3 px slanted top, today in pink; the average a dashed `text` line. Heat maps climb
  `track`, `key_deep`, `key_mid`, pale, `text`, on cells skewed −20°; today has a 2 px pink outline.

## 6. Dominion

Its own colours beside the roles: `bevel`, `spine_mid`, `spine_low`, `spine_base`, `off_mid`, `off_low`, `off_base` (and `wall_tint`, `rib`, `flange`,
`recess` on the dashboard). Martian Mono at width 75: a character is 0.6 em wide plus its tracking, a capital is 0.8 em tall, a digit 0.82 em.
Type is written size/weight, then the tracking in em.
No blur, shadow, gradient or half clear colour anywhere but the dashboard's one tint.

### 6.1 The parts

Every surface is a wall with separate black screens in it. Nothing else is needed than these parts.

| Part | Drawing |
|---|---|
| **Mirror** | The axis is x = 150 (widget), x = 92 (strip). Draw the left shape, then the same one at `2 * axis - x`. |
| **Notched plate** | A rectangle with 45 degree corners of `c`: `(x0+c,y0) (x1-c,y0) (x1,y0+c) (x1,y1-c) (x1-c,y1) (x0+c,y1) (x0,y1-c) (x0,y0+c)`. c = 4 unless said. Words on a lit plate are in `ink`. |
| **Screen** | `surface`. Top corners cut at 45 degrees, bottom corners bitten by a quarter circle centred on the corner (the wall shows through). Widget: cut 5, bite 9. Strip: cut 3, bite 3. |
| **Rails** | Down both sides of a screen, clipped to it: `accent_alt`, 2 px wide, 3 px in; `accent`, 1 px wide, 8 px in. |
| **Spine** | Flat upright bars, mirrored about the axis, clipped to the screen. From the outside in, as width and colour: widget 3 `spine_low`, 2 `spine_base`, 4 `spine_mid`, 2 `spine_base`, 4 `accent` (the core, once), then back out: 26 px. |
| **Wing** | One glyph, 70 x 21, in the wing colour: root `(0,0)-(5,5)`; spar `(7,0)-(44,5)`; long blade `(31,0) (44,0) (63,19) (50,19)`; short blade `(21,5) (29,5) (38,14) (30,14)`. Then in `text`: `(10,2)-(40,3)` and `(39,5) (42,5) (54,17) (51,17)`. |
| **Small wing** | 22 x 6: `(0,0) (16,0) (22,6) (17,6) (13,2) (0,2)`. |
| **Lamp** | A disc. Live: solid, less a wedge of 40 degrees that points down and left (205 to 245 degrees clockwise from the top). The wedge is never wider and never turned. |

**Never:** wings in a column of their own, a notch in a wing, a tail fin, a lamp that opens to the right, a glyph or an
emblem.

**Not live** swaps these colours everywhere: the rails and the spine's core
to `off_mid` and the 1 px rail and `spine_mid` to `off_low`; `spine_low` to `bg`; `spine_base` to `off_base`; the wings
to `off_low` with their inner line in `off_mid`; every word, reading and fill to `stale`; the pace line to `border_dim`. One
exception: on the strip the spine's core is `stale`, not `off_mid` (6.4). The dashboard's limit cards have a rule of their own (6.7).

### 6.2 Floating widget

`H = 32 + 61 n`, plus 23 with a message.

Every row is the same 56 px screen, 5 px apart, whatever the count. A shorter row has no place to go: the word, the
reading and the gauge share one axis and need 14 + 25 + 13 px, and a row that grew when its word came would move the rows
under it. The price is a tall widget: 276 px with four limits.

#### The wall

1. Wall: plate 0..300, 0..H, cut 7, `bg`. Rim: a 1 px outline just inside, plate 2..298, 2..H-2, cut 6, `bevel`, with
   the plate 3..297, 3..H-3, cut 5.4, back in `bg`.
2. The head, then the message if there is one, then the rows.

#### The head: 6..294, 6..26

- Screen `(6,6) (294,6) (294,20) (288,26) (12,26) (6,20)`. Its rails stop at y = 18, above the cuts.
- Lamp: centre (21.5, 16.5), radius 4.5, in `ok`.
- Status word: x = 30, baseline 20.5, 11/600, `ok`: 21 at 100 %, as approved, and a device px higher than the approved figures at
  150 and 200 %, where 21 set it low in the screen (#73).
- Title: centred on 150, baseline 20.5, as the status word, 11/700, .08, `text_bright`. It keeps `text_bright` in every state.
- Small wings: 87..109, 12..18, and the mirror, `accent_alt`.
- Age: right edge x = 283, baseline 20, 10/500, `text_dim`. No age when there has never been a reading.

#### The message

Plate 6..294, 31..49, cut 5, `stale`. Text centred on 150, baseline 44, 10/700, .03, `ink`. The rows start at y = 54
instead of 31.

#### A row

y is from the row's own top: row r starts at `31 + 61 r` (54 with a message). In this order:

1. Screen 6..294, 0..56, with its rails at 9..11 and 14..15 and their mirror.
2. Spine 137..163, 0..56.
3. Label: x = 20, baseline 15, 11/600, .04, `text`. Reset, or a scoped limit's share: right edge x = 280, baseline 14,
   10/500, `text_dim`.
4. Wings: the glyph's corner at (17, 17), and the mirror. `accent_alt`.
5. Gauge, right half (then mirror it): track 166..281, 44..50, `track`. Fill 166 to 166 + 115 p, in the severity colour,
   at least 2 px for any usage above zero. p is the share used, t the elapsed share of the window, x = 166 + 115 t.
6. Pace line, 2 px, `border`: low, 166..x, 51..53. High, x..285, 40..42. The step that joins them: `(x-3,53) (x-1,53)
   (x+3,42) (x+3,40) (x+1,40) (x-3,51)`. It crosses the fill.
7. The window: 114..186, 16..41, `surface`. It cuts the spine, and the line when little time has gone.
8. Reading: digits 27/800 and, 1 px after them, % 14/700, centred together on 150, baseline 39. Digits in the severity
   colour, % in `text_bright`. In a warning's outline the digits are 24/800 and both stand on 38.
9. The word, when there is one (below).

#### Severity

The wings and the fill take the severity's colour too.

- **Outline:** plate 114..186, 15..42, cut 6, `warn`, with the plate 116..184, 17..40, cut 4.8, back in `surface`; the %
  is `warn` too. The inside is 23 px tall. The 24 px digits fill 21 of them with their rounding, and are the largest that leave a clear px over
  and under them at 100 % (26 px digits fill all 23).
- **Plate:** 114..186, 15..42, cut 6, `alert`; the % is `ink` too. Its digits stay 27/800.
- Both stand 1 px under the word's plate and 2 px over the gauge. The window under them stays 16..41. At least one whole row of
  px is clear over and under the digits at 100, 125, 150, 175 and 200 %.
- **Word:** plate y 1..14, centred on 150, as wide as the text plus 10, cut 4, in the severity colour. Text baseline 11.4,
  10/700, .03, `ink`: 11 at 100 %, as approved, and a device px lower than 11 put it at 200 %, in the plate's middle (#73). It covers
  the spine. CRITICAL is 120..180, WARNING 123..177. When a capital has a mark above it (CRÍTICO, KRİTİK), baseline 12.
- The rails, the spine and the head stay as they are: only the row speaks.

#### The link

| State | Lamp (radius 4.5) |
|---|---|
| Live | Disc with its wedge |
| Paused | Disc split: no x 20.5..22.5 |
| Stale, no sign-in, loading | Ring: inner radius 3 |
| No link | Ring broken open at the top: 38 degrees to each side |
| Rate limited | Ring, its lower half filled |

When not live the track breaks into dashes too: 3 on, 3 off, from 166 outward, y 46..48, `stale`. The fill keeps its 6 px.

**No reading:** two dashes `--` in the window, 22/800, tracking 5 px, centred, baseline 37. No % sign, no fill, no pace
line. The right ledge says RST -- so it is never bare.

**The guard** stands on a plate in the title's place: y 9.5..22.5 (10..23 at 1x), centred on 150, as wide as the text plus 12, cut 4. Text baseline
20, 10/700, .04. The small wings move out to 25 px from the plate's edges, y 12..18: 22 px of wing and 3 px of air.

- **Armed:** GUARD, `text_bright` on `surface_alt`, between the pink wings.
- **Holding:** HOLD 2H 14M, `ink` on `alert`, between wings in `alert`.
- **Not live:** GUARD in `stale`; HOLD stays as it is. The small wings go.

### 6.3 Hover card

The widget, with rows of 78 px in place of 56. `H = 32 + 83 n`, plus 23 with a message, plus 5 and the guard's screen.

- The spine ends at y = 50, level with the gauge. The rest of the row's first 56 px is the same.
- **Pace** on a plate: y 57..72, centred on 150, text plus 16 wide, cut 4, `surface_alt`. Text baseline 68.4 (68 at 100 %, as
  approved, and a device px lower than 68 put it from 125 % on, in the plate's middle), 10/600, `text`; `text_bright` when ahead of pace.
- **Every reset** stands at the top right. So a scoped limit's share moves down: x = 20, baseline 68, 10/500,
  `text_dim`. It keeps 4 px clear of the pace plate. When it does not, as beside +19 PTS, AHEAD OF PACE, the plate is
  text plus 12 wide; when that is not enough, the share goes.
- **Exact percent:** the tenth is set in the unit's size, so the window holds 99.9 %: digits 27/800 (24/800 in a warning's outline), then `.9` 14/700 in
  the digits' colour, then %. Nothing is drawn for a tenth of zero.
- **The guard's caps**, while the link is up: on each watched gauge a pair of posts, x = 166 + 115 cap: `surface` x-2.5..x+2.5, 44..50, then `text`
  x-1.5..x+1.5, 42..51. They hang from the high pace line and are lighter than it, so they are not taken for a tick of the line.
- **The guard's screen**, 5 px under the last row: 288 wide, 49 tall armed, 63 holding; a screen with rails and no
  spine. A plate y 7..22, text plus 16 wide: GUARD ARMED (`surface_alt`, `text_bright`) or GUARD HOLDING (`alert`,
  `ink`), baseline 18.4 (18 at 100 %, and a device px lower than 18 put it at 150 and 200 %, in the plate's middle), 10/700, .04. Then one centred line each, 10/500, `text`, baselines 38 and 52: the caps (SESSION
  95%, WEEKLY 90%), or the limits over them and the time (RESUMES 6:26 PM (IN 2H 14M).). A line over 260 px breaks after
  a comma, nowhere else, and adds 14 px: with two limits over their caps there are three lines.
- It has no pointer response.

### 6.4 Taskbar strip

#### The plate: 184 x 32

The figure is 183.2 wide at 48, 40 and 36 px. 184 puts the axis on a whole pixel, x = 92.

1. Wall: plate 0..184, 0..32, cut 4, `bg`. Rim: plate 1..183, 1..31, cut 3.4, `bevel`; inside it 2..182, 2..30, cut 2.8,
   `bg`.
2. Screen 3..181, 3..29, cut 3, bite 3. Rails at 6..8 and 11..12, y 3..29, and the mirror.
3. Spine 83..101, over the full height 0..32. From the outside in: 2 `spine_low`, 2 `spine_base`, 3 `spine_mid`, 1
   `spine_base`, 1 + 1 `accent`.
4. Gauge, left: track 18..80, y 24..28, `track`; the fill runs from 80 outward, 62 p, at least 2 px. The right one is
   the mirror.
5. Key: 5H at x = 18, 7D with its right edge at 166; baseline 19, 11/600, `text_dim`.
6. Value: 16/800, baseline 19. Left: right edge x = 76. Right: left edge x = 108. The % is in the digits' size and
   colour. Each side has room for four characters, so the digits stay against the spine and nothing moves.

#### The strip's states

| State | Drawing |
|---|---|
| Warning | Plate behind the value, y 3..22, from 80 outward 37 px (45 px for 100 %), cut 3, `warn`, with the same plate 1.5 px in, cut 2.1, in `surface`. Below 125 % the outline is 1 px, its inside cut 2.4. Value and fill `warn`. The digits stand clear of it, with 1.4 px over them and 1.5 px under. The two smaller sizes have 1 px under them, and the feet of round digits show faintly in it (section 7) |
| Critical | The same plate, solid `alert`. Value `ink`, fill `alert`. At 100 % it keeps 3 px from the key |
| Stale | Not live. The track: dashes 2 on, 2 off from the spine outward, 1 px thick, y 25.5 (25 at 1x), `stale`. The spine powers down but stays whole, and its 2 px core is `stale`: the other greys are too dark (1.9:1 and 2.9:1 on black) to show at this size whether the spine is whole |
| No link | As stale, and the spine's top 12 px are gone (the screen shows): broken open |
| Wait | As stale, and 4 px in from each side of the spine, y 16..32, is solid `stale`: half filled |
| Paused | All colours stay; the spine has a gap at y 12..20: split |
| Loading, no sign-in | As stale; `--` for the value, tracking 3 px, left one 3 px nearer the spine. Loading is in `text_dim`, its core too |
| Guard holding | The spine is black at y 5..27. On it a plate 84..100, 7..25, cut 4, `alert`, with a bar 87..97, 14..18 in `ink` |

#### Its three sizes

The strip has three sizes, each with numbers of its own, so that at 100 % every edge is on a whole pixel and both halves are
alike. The first column is the plate and the states above again. x is for the left half; mirror it.

| Taskbar, logical px | 36 and more | 32 to 35 | under 32 |
|---|---|---|---|
| Plate; axis | 184 x 32; 92 | 156 x 27; 78 | 144 x 25; 72 |
| Cuts: wall, rim, inside it | 4, 3.4, 2.8 | 3, 2.4, 1.8 | 3, 2.4, 1.8 |
| Screen; cut and bite | 3..181, 3..29; 3 | 3..153, 3..24; 2 | 2..142, 2..23; 2 |
| Rails | 6..8 and 11..12 | 5..7 and 9..10 | 4..6 and 8..9 |
| Spine, outside in | 83..101: 2 2 3 1 1 | 70..86: 2 1 3 1 1 | 65..79: 1 1 3 1 1 |
| Gauge | 18..80, 24..28 | 16..68, 20..23 | 14..63, 19..22 |
| Key: size, x, baseline | 11, 18, 19 | 9.3, 16, 16 | 9, 14, 15 |
| Value: size, right edge, baseline | 16, 76, 19 | 13.5, 65, 16 | 12.5, 60, 15 |
| Value's plate: y, width (100 %) | 3..22, 37 (45) | 3..18, 31 (38) | 2..17, 29 (35) |
| Its outline, and the cut inside it | 1.5, 2.1 (1, 2.4 below 125 %) | 1, 2.4 | 1, 2.4 |
| Dashes, 1 px thick, y | 25.5 (25 at 1x) | 21 | 20 |
| No link: the spine is gone above | 12 | 10 | 9 |
| Wait: the filled half | 87..97, from 16 down | 73..83, from 14 down | 67..77, from 13 down |
| Paused: the gap | 12..20 | 10..17 | 9..16 |
| Holding: the black | 5..27 | 4..23 | 4..21 |
| Holding: the plate and its cut | 84..100, 7..25; 4 | 71..85, 6..21; 3 | 66..78, 5..20; 3 |
| Holding: the bar | 87..97, 14..18 | 74..82, 12..15 | 68..76, 11..14 |

- At another Windows scale multiply the column by `k`, then snap. Never shrink one column into another's place. Under 30 px
  take the last column times `(height - 5) / 25`.
- The plate is centred in the bar. When a pixel is left over, it goes below: at 32 and 30 px there are 2 px over the plate
  and 3 px under it.
- The approved picture shows the 30 px strip as the large one scaled to .78, with soft edges and a key of 8.6 px. These
  figures show it as it will be built: the same strip, on whole pixels, with a 9 px key.

### 6.5 Tray icon

Everything is for the left half and is mirrored. S is the icon's size; divisions round down.

| | Formula | 16 | 20 | 24 | 32 |
|---|---|---|---|---|---|
| Wall, `w` | S // 12 | 1 | 1 | 2 | 2 |
| Corner | a pixel (i, j) from the corner is cut when i + j + 1 <= round(S / 11) | 1 px | 3 px | 3 px | 6 px |
| Spine, half its width, `n` | S // 8 | 2 | 2 | 3 | 4 |
| Spine's bars, outside in | | mid, core | mid, core | low, mid, core | low, base, mid, core |
| Column, x | S // 6 up to S/2 - n - max(1, S // 16) | 2..5 | 3..7 | 4..8 | 5..10 |
| Column, y | S // 6 up to S - S // 6 | 2..14 | 3..17 | 4..20 | 5..27 |

1. Wall: the whole square less its corners, `bg`; `warn` for a warning. Screen: the same shape `w` in, `surface`.
2. From 32 px: a 1 px rail in `accent_alt` at x = 3, y w+1..S-w-1 (not live: `off_mid`; critical: none).
3. Column in `track`, filled from the bottom with the session percent: `round(rows * p)`, at least 1 for any usage.
   `ok`, or `warn`.
4. Spine, from the screen's top to its bottom. **It is the lamp:**

| State | Spine | The rest |
|---|---|---|
| Live | Solid | |
| Paused | Split: no rows S/2 - g .. S/2 + g, g = 2 (3 from 24 px) | As live |
| Stale, no sign-in, loading | A hollow outline in `stale`, 1 px (2 at 32) | Track `off_low`, fill `stale` |
| No link | The outline without its top 40 %, open at the top | As stale |
| Limited | The outline, its lower half filled | As stale |
| Warning | Solid | Wall `warn`, fill `warn` |
| Critical | A black slot, `ink`: S // 16 to each side of the axis (2 px in all; 4 at 32), from 3 px under the screen's top to 3 px above its foot | No column: the screen itself is one red plate, `alert`, that rises with the percent, `round((S - 2w) * p)` rows, and closes round the slot |

**Two states at once.** A limit can be high while the icon is paused or not live.

- **Not live:** the state's own spine, the column's fill in `stale`, the wall `bg`: no amber, no red plate.
- **Paused** over a warning is the paused icon with the amber wall and fill. Over a critical the
  red plate stays, and rows S/2 - g .. S/2 + g of the slot are `alert`: two black marks, one over the other. It differs
  from the live critical icon by 8, 8, 12 and 24 px, less than the test asks of two states from 20 px up; the test
  compares them at a low reading.

At 16 px, with the sample percents (93 % and 78 %): `w` wall, `-` black, `A` alert, `W` warn, `M` accent, `m` spine_mid,
`t` track, `s` stale, `o` off_low, `.` clear.

```
critical           paused, critical   paused, warning    stale, critical
.wwwwwwwwwwwwww.   .wwwwwwwwwwwwww.   .WWWWWWWWWWWWWW.   .wwwwwwwwwwwwww.
ww------------ww   ww------------ww   WW----mMMm----WW   ww----ssss----ww
wAAAAAAAAAAAAAAw   wAAAAAAAAAAAAAAw   W-ttt-mMMm-ttt-W   w-ooo-s--s-ooo-w
wAAAAAAAAAAAAAAw   wAAAAAAAAAAAAAAw   W-ttt-mMMm-ttt-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAA--AAAAAAw   W-ttt-mMMm-ttt-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAA--AAAAAAw   W-WWW-mMMm-WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAAAAAAAAAAw   W-WWW------WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAAAAAAAAAAw   W-WWW------WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAAAAAAAAAAw   W-WWW------WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAAAAAAAAAAw   W-WWW------WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAA--AAAAAAw   W-WWW-mMMm-WWW-W   w-sss-s--s-sss-w
wAAAAAA--AAAAAAw   wAAAAAA--AAAAAAw   W-WWW-mMMm-WWW-W   w-sss-s--s-sss-w
wAAAAAAAAAAAAAAw   wAAAAAAAAAAAAAAw   W-WWW-mMMm-WWW-W   w-sss-s--s-sss-w
wAAAAAAAAAAAAAAw   wAAAAAAAAAAAAAAw   W-WWW-mMMm-WWW-W   w-sss-s--s-sss-w
wwAAAAAAAAAAAAww   wwAAAAAAAAAAAAww   WW----mMMm----WW   ww----ssss----ww
.wwwwwwwwwwwwww.   .wwwwwwwwwwwwww.   .WWWWWWWWWWWWWW.   .wwwwwwwwwwwwww.
```

`tray("paused", 16, over="critical")` in [`variants/dominion.py`](variants/dominion.py) draws the second; any size,
state and severity works.

Any two of the five link states differ by at least 12, 16, 20 and 48 px at 16, 20, 24 and 32 px.

- **Other sizes:** 28 px works with the formulas. From 40 px up, draw S / 2 and double it.
- **Why the critical plate closes round its slot.** With the spine black from top to bottom the icon was two red bars with a
  dark bar between them: a pause sign, on the one icon that must not look at rest.
- **Why no round lamp.** A disc with a wedge on top of a spine reads as a question mark, and a plain disc there as a
  person. The hollow, split and half filled spine says the same as the ring, the split disc and the half filled ring do
  on the widget.

### 6.6 Transparent

- **Widget:** the wall and its rim are not drawn, and the screens' cuts and bites are
  clear. The head, the message plate, the rows and the guard's screen stay opaque, so no word ever sits on the desktop.
  It shows in the 5 px between them.
- **Strip:** the wall and its rim go. The screen stays, 3..181, 3..29, and the spine is cut to it: y
  3..29. At 32 and 30 px, to the screens of the two smaller sizes.

### 6.7 Dashboard

**Severity.** `.c-sev` is the limit card's word: a plate on the spine, y 6..22 from the card's top, text plus 16 wide,
11/700, .04. The ledges, blades, gauge and reading take the colour as on the widget. The reading of a warning or critical card stands 3 px lower than at rest, so that it is in the middle of its
outline or plate: 3 px of air above the digits and 3 px below.

**Stale.** Only the limit cards and the week's split power down, and the whole of each does:

- `stale`: both rails, the ledges and blades (their inner line `off_low`), every word, the number, the fill, the pace line, and the word's plate.
- The spine as on the widget: core `off_mid`, then `off_low`, with `bg` outside and `off_base` under it.
- The chips and the pace plate are hollow: `surface` with a 1 px `stale` edge. The track is dashes, 3 on and 3 off, 2 px thick.
- The pace line's step stands in a gap of its own, 2 px of `surface` to each side, because it has the fill's grey.
- A warning keeps its outline and a critical card its plate, in `stale`.
- In the header the lamp is an empty ring, and STALE and the data age are `stale`. In data health the LINK and UPDATED rows are `stale` with empty squares. The
  rest of the page keeps its light.

**One shape for every control.** `--notch` draws a plate from three variables: `--fill`, `--edge` and `--e`, the edge's
thickness. A state changes only those, and never a size.

| State | Fill | Edge | Words |
|---|---|---|---|
| Rest | `surface_alt` | none | `text` |
| Hover | `surface_alt` | 1 px `border` | `text_bright` |
| Focus | the same | 2 px `accent` | the same |
| Pressed | `border_dim` | none | `text_bright` |
| Disabled | `surface` | 1 px `border_dim` | `text_dim`; its triangle `bevel` |

- The focus ring is the plate's own edge. A CSS outline would be cut off, since every plate is clipped.
- **Main action** (`.solid`): `accent` with `ink` words and an `ink` triangle. Hover `text_bright`, pressed `spine_mid`,
  focus the same 2 px edge with a 1 px `ink` line inside it.
- **Segments and the accent switch:** a triangle, lit in `accent` on the chosen one, `bevel` on the others.
- **Fields:** `surface`, edge 1 px `border` (3:1 and more on black, which `border_dim` is not). Invalid: 2 px `alert`,
  and a red plate with ! before the message. A list (`.nm-select`) drops the browser's arrow (`appearance: none`) for the
  act triangle turned over: 8 x 7 px, 10 px from the right edge, in `accent`; `alert` when invalid, `bevel` when disabled.
  Its words stop 26 px from that edge.
- **Toggle:** a small lamp on a track. Off: an empty ring at the left. On: a lit disc at the right, a `spine_mid` line
  behind it.
- **Chips:** `surface_alt`. Money is `accent_alt` with `ink`, as the plan's multiplier. Update steps carry a mark: a
  triangle (now), a lit square (done), an empty square (next), a bar on red (failed).
- **Progress:** the app's 32 cells with no gaps make one solid bar. It is mirrored about a short spine, as a meter is.
- **Tables and rows:** ruled with violet lines. Today is an indigo row with a lit square before its name.
- **Messages:** a note has a 3 px violet rail, a warning an amber one. A failure has a red edge and the barred ! plate.
- **Wide cards** (6, 8 and 12 columns): a stub of the 20 px spine, 38 px long, hangs between the two blades, so the
  ledges have an axis. The head's words cut their own window in it. The content starts 4 px or more under the blades.
- **Charts:** the days are `accent_alt` and today is `ok`, as on the Overview. The average is a solid `border` line.
  Heat maps are `accent` in four strengths on `track` at 60 %, so a day with a little use stands off one with none.
- **The guard** (not drawn): GUARD on a `surface_alt` plate after the data age; while it holds, HOLD 2H 14M on an
  `alert` plate in place of the app name, with the name's wings in `alert`.

### 6.8 Rooms, and what gives way

A character of 11 px text is 6.6 px wide plus tracking, of 10 px text 6 px. Each step is taken only while the text still
does not fit. English needs the first step of three rows: the pace plate beside a share, when a scoped limit is more than 10
points ahead of pace; the guard's second line, when two limits are over their caps; and the limit card's chip, when a
weekday stands before a time of four digits (RESETS SAT 10:12 PM).

| Text | Room | Characters | What gives way, in order |
|---|---|---|---|
| Status word | 30..83 | 8 | Both small wings go: room to 4 px before the title, 11 characters. Then 10 px: 13. Then cut |
| Age | 217..283 | 11 | Both small wings go. Then cut |
| Title | centred, its wings 4 px clear of the status and the age | 13 beside ACTIVE, 10 beside NO LOGIN | The wings go: 20 and 16. Then cut |
| The guard's plate | as the title | 14 beside ACTIVE | The wings go: 21. Then the time keeps its first unit: HOLD 23H |
| Message | 20..280 | 41 | Tracking 0: 43. Then a second line: baseline 57, and the plate and the widget grow 13 px |
| Label | 20..133 | 16 | Tracking 0: 17. Then 10 px: 18. Then cut |
| Label beside a word | 20 to 4 px before the plate; CRITICAL: 115 | 13 | The same steps: 14, 15, cut |
| Word | at most the window, 72 | 9 | Tracking 0: 10. Then cut. Ask the translator for 8 |
| Reset | 167..280 | 18 | RST goes. Then cut |
| Reset beside a word | from 2 px after the plate; CRITICAL: 182 | 16 | RST goes: the time alone needs 12 |
| Pace plate | 260 | 40 | |
| Pace plate beside 50% SHARE | 4 px after the share, mirrored: 78..222 | 21 | Its side pads go from 8 to 6 px: 22. Then the share goes: the widget has it. For a share of m characters the two rooms are 39 - 2m and one more |
| Guard's line | 260 | 43 | A second line, broken after a comma. Two limits over their caps are 44 |
| Strip key | 18..34 | 2 | 9 px: three letters. Then two letters |
| `.c-sev` beside FABLE WEEKLY | 92 | 10 | Tracking 0. Then cut |
| Limit card, two chips | 124 each, 110 for words | 18 | The air at its ends goes from 7 to 5 px: 19, the widest in English. The catalog needs a form that fits in that |
| Limit card, a line | 284 | 43 | Cut. The card has no room for a second line |

- **The widest English row** is RST WED 11:59 PM beside CRITICAL: 96 px of text, and 3.6 px of air to the plate. The
  frame check asks for at least 2 px, so it stays whole. One character more and RST goes.
- Capitals with a mark above reach 0.28 em over the others (É, İ, Ğ), and Ş and Ç 0.22 em under the line. Labels, the
  message and the plates of 15 px and more have the room. The 13 px plates do not: see the word's baseline under Severity (6.2), and
  draw HOLD's a pixel lower too.

## 7. Left open

Chris made his choices on 2026-12-17: RISING, the pink LINKED key, one tray drawing per variant, Federation's cut corners, Dominion's
taller outline, the grey cards of what is old (the limits, the week's split and the credits), and Kufam with Oxanium's V. The smaller points he left as they are drawn.

**For the skin** (#62 to #65)

- Empire's critical plate on the strip ends about 1 px from the 5H tag at 1x. It reads, but it is tight.
- Dominion's warning on 32 and 30 px taskbars, at 100 % and 125 %: between the digits and the outline at the foot there is about 1 px, and round digits (8, 3)
  put a faint row in it, about a third of full brightness at 100 %. Drawn with Pillow, the digits need one clear row there. The large strip has it at 100 %.
- A paused icon over a critical reading differs from the live critical one by 8, 8, 12 and 24 px in Dominion. The test compares states at a low
  reading, so it does not look at this.
- The icons were judged on drawn taskbars, not in a real notification area.

**For the dashboard** (#66 to #68)

- A limit card needs a place for its severity word, and the header one for the guard's mark.
- The app also sets `is-stale` when the dashboard loses the monitor itself. Then every number on the page is old, not only the limits. No
  figure draws that.
- Dominion's two chips on a limit card hold 18 characters each, and the longest English one has 18: the catalog needs a short form.
- Republic names its wide-foot cards in its sheet, by `data-card`: a page that moves its cards moves those names.

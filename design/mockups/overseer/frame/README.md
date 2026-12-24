# Overseer: the weathered frame

The frame of the Overseer theme: a weathered instrument case of grey metal with screens set into it. Chris approved it as one
painted picture. Here it is cut into parts, so the app can draw it at any size. There are five colours (Boy, Pip, Rocket, Hot Rod,
Tesla) and **one grey for all five**: only the screens, the lamps and the knob's tick change. The full wear
and the visible screws are part of the approved look.

This is a mock-up. Nothing in the app uses it yet.

## What is here

| Path | What it is |
|---|---|
| `parts/` | 135 pictures (lossless WebP with alpha, drawn at 200%), used by every surface; `access` only by the dashboard's opening |
| `parts.json` | size and kind of each part, the rules, and where each part goes |
| `build_parts.py` | draws the parts from ten free photo sets (a design tool: the app never runs it) |
| `SOURCES.json`, `LICENSE-TEXTURES.md` | the photo sets, all CC0, with the sha256 of every file used |
| `dashboard/frame.css` | the dashboard's frame: CSS only, no script, no filter on the metal, no animation |
| `dashboard/build_css.py` | writes the long lists in `frame.css` from `parts.json` |
| `dashboard/demo.html`, `demo.css` | the mock-up's dashboard in the frame |
| `dashboard/shell.html`, `shell.css` | the app's own markup in the frame |
| `desktop/frame.py` | widget, hover card and taskbar strip, with Pillow only |
| `desktop/demo.py` | shows those frames with screens in them, and measures the draw times |
| `desktop/build_desktop_parts.py`, `desktop/parts/` | six more parts that only the desktop surfaces need |

## How each surface is put together

Bottom to top, each layer laid over the one before with plain alpha. The light is baked in from the top left: never mirror or turn
a part.

**Dashboard** (from 700 x 440; the lists reach to 5120 x 2160, looked at up to 3440 x 1440). Header 78 px, footer 79 px and sides 19 px keep their size; only the main screen grows.
1. The plate (repeats every 1024 x 256), the light on the header, the case's edges (they repeat) and its four corners.
2. Two beds of mud beside the lower corners, then the big losses of paint along the edges, the header's seam with its mud, the screws.
3. The main screen's collar: edges, corners, bites. Then the small screens, the keys, the knob, the lamp's ring.
4. Printed words, with a wear mask. The screens are the app's own.

**The dashboard's opening** (#81) plays on this case: the dashboard's screens are dark under it, and its access screen, 360 x 58
with its rim, stands in the footer's row where DATA HEALTH is. Its collar is one part of its own, `access` (380 x 82, the box 10 px in
from the left and 12 from the top), drawn whole as a gauge's is, in the health cells' light and dirt; the opening's sheet lays it
(`--os-access`). It is not a part of the case at rest: the demo page does not load it.

A key is a ring (the same in every state) and a face (normal, pressed). The chosen colour key **stays pushed in**: the pressed face,
a little smaller and darker, with a black gap above it. It takes no colour, because painted metal does not glow (Chris, 2026-12-17).
The knob turns to the chosen key, and the tick it points at takes that key's colour: Chris asked to keep that, so the app needs the
five ticks (`demo.html` has them, `shell.html` does not yet). The table at the top of `frame.css` says which element of the app carries which part,
and which markup the header still needs.

**Widget** (300 px wide, 188 px high or more): head, sides that repeat, foot, side losses. It is put together at 200% and scaled once.
**Hover card** (300 px wide, 112 px high or more): the same metal with the label on a rail. It has no approved picture.
**Strip**: the image is as tall as the taskbar, the plate stands in its middle. From 150% it is made of photo parts. At 100 and 125%
the metal is 3 or 4 px thick, so it is drawn in whole-pixel lines.

How a skin draws a desktop surface: paint plain rectangles in the screen boxes, lay `Frame.image` over them, then the lamp, the words
and the label (`print_label`). `Frame.image` is shared: never draw on it.

## Rules for marks

- **A big loss is a piece of its own** in a chain with uneven gaps. The edge that repeats holds only small nicks and dirt.
- **Nothing is cut.** A piece that has no room is left out as a whole. Nothing else moves while a window is resized.
- **What the eye finds again is laid once:** the gouge, the scuff, and the chips `rub-a`, `rub-b`, `flake-d`, `twin` on the side edges.
- **A wide window gets more wear, not stretched wear:** mud on the seams, flakes and hairlines in the header and in the bare footer. The
  DATA HEALTH screens stop at 260 px each.
- **A ledge of mud lies on a seam.** Put its own seam on the seam it covers: 17.9 px from the top of `ledge-a`, 15.9 px in `ledge-b`
  and `ledge-c`.
- **A part ends at nothing.** Its dirt fades out before the picture's edge, or a ruled line shows.
- **A thing that sits in wear is drawn in that wear.** The screws are drawn in their corner and cut against the same corner without
  them, so steel, rust and mud run up to the hole.
- Fill the hollow behind a screen with `#0a0908`, or the plate shows at rounder screen corners.

## Rules for labels

- Labels are printed on the metal in `#efefeb` (the line CLAUDE USAGE MONITOR in `#cacac6`). Values light up on the screens.
- The wear mask leaves 89% to 98.5% of the ink. One letter in a group is fainter (80 to 88%). Never put the mask on screen text.
- No bright metal under a word: the parts keep clear of the approved words, and a longer widget label gets bare plate behind it
  (`label_width`).
- At 100% the dashboard's print is weight 500 in brighter ink; from 125% it is weight 600.
- Every label has at least 4.5:1 against the metal under it, in the worst 5% of its pixels.
- Words come from the string catalog. The fainter letters are measured for the English words: another word gets its own, or none.

## Numbers

| | |
|---|---|
| `parts/` | 135 files, 1,254,280 bytes |
| `desktop/parts/` + `dashboard/noise-grain.png` | 123,402 + 77,050 bytes |
| Together | 1.45 MB (budget 1.5 MB) |
| `frame.css` | 50 KB; the demo page loads 115 pictures |
| First draw in a new process | widget 45 to 56 ms, hover card 36 to 39 ms, strip 23 to 36 ms |
| Cached draw, with a copy | 0.4 ms or less |
| Scrolling the dashboard's page | the metal is not drawn again |
| Resizing at 3440 x 1440 | about 210 ms of drawing per step over several threads, without a graphics card |
| Label contrast, lowest worst 5% | dashboard 5.2 (12 window widths; 100, 125, 200%), desktop surfaces 7.5 |
| Difference from the approved picture, on the metal | 9.5 of 255 at 100%, 9.6 at 200%; widget 2.8 |
| Strip against a dark taskbar `#202020` | 81 to 87% of the edge has 3:1 or more; on a light one 99% or more |

Measured on one PC, the dashboard in headless Chromium. Not tested yet: the real app window and a packaged build.

## When the skin is built

- `usage_monitor/ui/server.py` has no `.webp` in `_CONTENT_TYPES`. Add `"image/webp"`, with a test.
- Load the plate, the corners and the edges before the page is shown, or the metal may appear piece by piece.
- The hover card, the strip's thin steel edge and the pressed keys are not in the approved pictures: Chris has to look at them.

## How to rebuild

Needs Python with numpy and Pillow (made with Python 3.14, numpy 2.4.3, Pillow 11.3.0). Put the photo sets in one folder, as `SOURCES.json` says.

    python build_parts.py <photo folder>                        # about 4 minutes; --only screw,ledge for a few
    python desktop/build_desktop_parts.py <photo folder>        # after build_parts.py: it cuts the plate; under a minute
    python dashboard/build_css.py                               # after a change in parts.json or in its own lists
    python desktop/demo.py <output folder>                      # pictures of the desktop surfaces, and the draw times

The same photos and the same versions give the same bytes. A new part needs an entry in `parts.json` by hand: `build_parts.py` only warns when a size differs.
Serve this folder over http to see `dashboard/demo.html`: opened as a file, the words show no wear. Add `#boy`, `#pip`, `#rocket`,
`#hotrod` or `#tesla` to the address for a colour.

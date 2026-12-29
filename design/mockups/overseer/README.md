# Overseer: the design mockups

Every surface of the Overseer theme in its five colours, as one page: [`final.html`](final.html). The widget, the hover card and the
strip are drawn from the app's own sample states (`render/dump.py`), so their percents, times and ages are the ones the skin gets. The
dashboard's numbers are invented, as Starbase's are. [`DESIGN_NOTES.md`](DESIGN_NOTES.md) is the recipe: every size, colour and state, in
numbers. A design aid, not app code.

The case is the approved weathered frame in [`frame/`](frame/README.md), used as it is: the desktop surfaces lay `frame/desktop/frame.py`'s
pictures over their screens, and the dashboard links `frame/dashboard/frame.css`. The colours come from the draft theme file
[`overseer.json`](overseer.json). Change them there, then run `build.py`.

## Build, look, check

```
python design/mockups/overseer/build.py                 writes final.html, and the pictures of the metal in figures/
python design/mockups/overseer/build.py --only boy      writes build/boy.html and nothing else
python design/mockups/overseer/check_palette.py --all   the palette's 239 rules, with themes/colour.py
python design/mockups/overseer/check.py [--only boy] [--all]
node design/mockups/overseer/shoot.js <page.html> <folder outside the repository> [--scale 1.5] [id or "pip-widget-*" ...]
node design/mockups/overseer/measure.js <page.html> pip-widget-critical     every part's box, fill and text, as JSON
python design/mockups/overseer/texture.py <folder>      the screen texture's noise tiles and its four recipes, in Pillow
```

`NODE_PATH` says where the `playwright` package is, and `CHROMIUM_PATH` names a headless Chromium. Python needs Pillow, and numpy for
`frame/` alone.

`check.py` builds each colour's page and checks it in headless Chromium: every figure is there; no text is cut, wraps or lies on other
text; every word, number and size is the model's, and the strip's slot is one box in every state, an even number of px wide in every
language, on whole pixels, the thumb in its middle, and the word, or a plate's mark and word, within half a pixel of its middle
across; the thumb beside LIVE (the band's LINK cell, the dashboard's LINK screens) within half a pixel of the middle of the room its
words leave, with 6 px at each side; every
text stands out 4.5:1 from what is
behind its ink (3:1 from 24 px), with no slack under the floor, a faded one (not live) composited as the browser draws it, over the
brightest pixel of its screen too; the palette's rules hold, and its `screen_hi` is the brightest pixel the screens draw; the trefoil
marks critical alone, but for the one at each end of the dashboard's tab row; each row of the tray figure is, to the pixel, its sample's link at its sample's reading, and the tray's states
differ at any reading (paused against live too, in each severity's colour), and so do the
strip's stale, no link, rate limited and paused (the app's rule, at 1x and 2x); every lamp (the widget's, the hover card's, the
strip's and the dashboard's) is lit in the colour of its reading's plate, or `ok` with no plate, as the browser paints them, and the
lamps of one reading alike; and the frame is unchanged: `frame/` is as git has
it, and every picture of the metal in `figures/` is `frame.py`'s own drawing, pixel for pixel.

`final.html?fig=boy-widget-critical,pip-widget-critical` shows those figures alone; the [theme board](../index.html) frames them so.

## Files

| File | What |
|---|---|
| `DESIGN_NOTES.md` | The drawing recipe, the settled sizes, what was decided here and what is open |
| `overseer.json`, `palette.py`, `check_palette.py` | The draft palette (the app's theme format), how the pages read it (with the fades of what is not live), and its 239 rules |
| `kit.py` | The markup of every figure, the words (and the draft words of other languages), the sizes and their rooms, the strip's slot box, the one rule for the plate and every lamp's colour, and the tray's bolt and pause icon |
| `overseer.css`, `base.css` | The look on the screens and how the desktop surfaces stand in the case; the page round the figures |
| `build.py`, `figures/` | Writes `final.html`; the pictures of the metal at 1x and 2x (lossless WebP, drawn by `frame.py`) |
| `samples.py`, `history.json`, `charts.py`, `tray.py`, `marks.py` | The states and numbers, the History charts, pixel drawing for the tray, the trefoil and the thumb |
| `texture.py` | The screen texture in Pillow (the style guide's, reading `overseer.json`) |
| `fonts/` | Azeret Mono and IBM Plex Sans Condensed, unmodified, with their OFL.txt, until ticket #76 brings them to the app |
| `check.py`, `page.js`, `audit.js`, `measure.js`, `shoot.js` | The checks, and opening a page headless (Starbase's tools, with Overseer's parts) |
| `frame/` | The approved case, in parts (its own README) |

## Ids

`boy`, `pip`, `rocket`, `hotrod` or `tesla`, then: `-widget-<state>`; `-strip-<state>` and `-strip-<state>-<height>-<dark|light>`;
`-hover-<state>`; `-tray` (the bolt, or paused's pause icon, in every state and size, on both taskbars); `-overview`, `-overview-severity`, `-overview-stale`, `-history`;
`-clear-<widget|strip>-<dark|light>` (no metal) and `-nofx-…` (no screen texture); `-lang-<fr|es|tr>`, with
`-lang-<fr|es|tr>-<state>-<48|30>` (a strip in draft words) and `-lang-<fr|es|tr>-widget` (the longest message).

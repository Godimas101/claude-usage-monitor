# Starbase: the design mockups

Every surface of the Starbase theme in its four variants, as one page: [`final.html`](final.html). The widget, strip and
hover card are drawn from the app's own sample states (`render/dump.py`), so their numbers and times are the ones the skin
gets. The dashboard's numbers are invented. [`DESIGN_NOTES.md`](DESIGN_NOTES.md) is the recipe: every size, colour and state,
in numbers. A design aid, not app code.

The colours are the app's ([`starbase.json`](../../../usage_monitor/themes/starbase.json)) and so are the fonts (`webui/fonts`):
change them there, then run `build.py`.

## Build, look, check

```
python design/mockups/starbase/build.py                 writes final.html
python design/mockups/starbase/build.py --only empire   writes build/empire.html and nothing else
node design/mockups/starbase/shoot.js <page.html> <folder outside the repository> [--scale 1.5] [id or "emp-widget-*" ...]
node design/mockups/starbase/measure.js <page.html> emp-widget-critical      every part's box, fill and text, as JSON
python design/mockups/starbase/check.py [--only empire] [--approved <folder>] [--all]
```

`NODE_PATH` says where the `playwright` package is, and `CHROMIUM_PATH` names a headless Chromium.

**The approved look** is twelve pictures: `widget-`, `strip-` and `dashboard-`, then `<variant>.webp`, lossless. They are not in the
repository. Name their folder with `--approved <folder>` or in the environment variable `STARBASE_APPROVED`, and `check.py` compares today's
figures with them, to the pixel; without it, that one check is left out. The set is the one of 2026-12-17: the pictures Chris approved
on 2026-11-19, with the choices he made since. Those changed four of the twelve, and only there: the corners of Federation's widget, the LINKED
key on Republic's widget and dashboard, and the warning and critical reading on Dominion's widget. When a later choice changes the look, make
the set again from `build/approved-<variant>.html`, which `check.py` writes: `shoot.js` with `--scale 1.5 widgets strips`, and `dash` at 1.

`final.html?fig=fed-widget-critical,emp-widget-critical` shows those figures alone; the [theme board](../index.html) frames them so.

## Files

| File | What |
|---|---|
| `DESIGN_NOTES.md` | The drawing recipe: what the four share, then each variant, then what is still open |
| `<variant>.css`, `variants/<variant>.py` | **One variant's design**: its look; its words, cells, markup where it differs, and tray icon |
| `palette.py`, `fonts.py` | The app's colours and fonts, as the pages take them |
| `kit.py`, `base.css`, `app.css`, `controls.html` | Shared: the markup, its layout, the plain style of the app's `nm-*` classes, the controls board |
| `samples.py`, `history.json`, `charts.py`, `tray.py` | Shared: the states and numbers, the charts, pixel drawing |
| `page.js`, `audit.js` | Opening a page, and what `check.py` measures in it |

A variant changes only its own two files. `kit.py` lists the classes; to change markup, override the method in the variant.
The rules above "Not in the approved figures" in a sheet draw the approved figures: leave them.

## Ids

`fed`, `emp`, `rep` or `dom`, then: `-widget-<state>`; `-strip-<state>` and `-strip-<state>-<height>-<dark|light>`;
`-hover-<state>`; `-tray`; `-overview`, `-overview-severity`, `-overview-stale`, `-history`, `-controls`;
`-clear-<widget|strip>-<dark|light>` (no plate) and `-nofx-…` (no text effects).

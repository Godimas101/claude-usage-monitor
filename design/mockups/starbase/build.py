"""Build the Starbase mockups: every surface of the theme, in every variant, as one page.

    python design/mockups/starbase/build.py                  writes final.html, all variants
    python design/mockups/starbase/build.py --only empire    writes build/empire.html (not tracked by git), and nothing else
    python design/mockups/starbase/build.py --refresh-history   makes history.json again from the app's dev data, then builds

Only the asked variants' files are read, so one that is being edited never breaks another's build.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import fonts  # noqa: E402
import palette  # noqa: E402
import samples  # noqa: E402
import tray  # noqa: E402
from kit import Variant  # noqa: E402

VARIANTS = tuple(v.id for v in palette.THEME.variants)
STRIP_TITLES = {"normal": "NORMAL", "warning": "WARNING", "critical": "CRITICAL", "stale": "STALE", "offline": "OFFLINE",
                "paused": "PAUSED", "rate_limited": "RATE LIMITED",
                "loading": "LOADING", "guard_hold": "THE GUARD HOLDS", "full": "100%"}
OPTIONS = {"clear": ("the plate is off (Transparent widget, Transparent strip)", "normal3", "critical", "stale3"),
           "nofx": ("text effects are off", "normal3", "critical")}


def load(variant_id: str) -> Variant:
    return importlib.import_module(f"variants.{variant_id}").Variant()


def slug(name: str) -> str:
    return name.replace("_", "-")


def sheet(variant_ids: tuple[str, ...], out_dir: Path) -> str:
    names = ["base.css", "app.css", *(f"{vid}.css" for vid in variant_ids)]
    return (fonts.css(out_dir) + "".join(map(palette.css, variant_ids))
            + "".join((HERE / name).read_text(encoding="utf-8") for name in names))


# ── The figures. Their ids are a contract: shoot.js, measure.js and check.py name a figure by its id ─────────────

def figure(fig: str, caption: str, art: str) -> str:
    return f'<div class="pg-fig"><p class="pg-cap">{escape(caption)} · #{fig}</p><div class="pg-shot" id="{fig}" data-fig>{art}</div></div>'


def widget_figures(v: Variant) -> str:
    return "".join(figure(f"{v.short}-widget-{slug(name)}", name, v.widget(samples.model(name))) for name in samples.WIDGET_STATES)


def strip_figures(v: Variant) -> str:
    out = []
    for name, state in samples.STRIP_STATES.items():
        model, fig = samples.model(state), f"{v.short}-strip-{slug(name)}"
        bars = "".join(v.taskbar(model, tone, height, fig=f"{fig}-{height}-{tone}") for height in samples.STRIP_HEIGHTS for tone in samples.TASKBARS)
        out.append(figure(fig, f"{STRIP_TITLES[name]}: {', '.join(map(str, samples.STRIP_HEIGHTS))} px", f'<div class="pg-strips">{bars}</div>'))
    return "".join(out)


def hover_figures(v: Variant) -> str:
    return "".join(figure(f"{v.short}-hover-{slug(name)}", name, v.widget(samples.model(name), hover=True)) for name in samples.HOVER_STATES)


def tray_figures(v: Variant) -> str:
    rows = ["<b>STATE</b><b>1X: " + ", ".join(map(str, samples.TRAY_SIZES)) + "</b><b>8X</b>"]
    for state in samples.TRAY_STATES:
        icons = [(size, tray.png(v.tray(state, size))) for size in samples.TRAY_SIZES]
        for tone in samples.TASKBARS:
            real = "".join(f'<img src="{src}" width="{size}" height="{size}">' for size, src in icons)
            large = "".join(f'<img src="{src}" width="{size * 8}" height="{size * 8}">' for size, src in icons)
            rows.append(f'<span>{state}</span><div class="{tone}">{real}</div><div class="{tone}">{large}</div>')
    return figure(f"{v.short}-tray", "every state and size", f'<div class="pg-tray">{"".join(rows)}</div>')


def dashboard_figures(v: Variant) -> str:
    board = (HERE / "controls.html").read_text(encoding="utf-8").split("-->", 1)[1]
    return "".join(figure(f"{v.short}-{name}", caption, art) for name, caption, art in (
        ("overview", "Overview, as approved", v.overview()),
        ("overview-severity", "Overview, a warning and a critical limit", v.overview("severity")),
        ("overview-stale", "Overview, the sign-in expired", v.overview("stale")),
        ("history", "History, a dense page drawn whole", v.history()),
        ("controls", "Controls", v.controls(board))))


def option_figures(v: Variant) -> str:
    out = []
    for option, (words, *states) in OPTIONS.items():
        for tone in samples.TASKBARS:
            widgets = "".join(v.widget(samples.model(state), options=(option,)) for state in states)
            strips = "".join(v.taskbar(samples.model(state), tone, 48, options=(option,)) for state in states)
            out.append(figure(f"{v.short}-{option}-widget-{tone}", f"widget, {words}, {tone} desktop", f'<div class="desk {tone}">{widgets}</div>'))
            out.append(figure(f"{v.short}-{option}-strip-{tone}", f"strip, {words}, {tone} taskbar", strips))
    return "".join(out)


SECTIONS = (("widget", "Floating widget", "300 px wide, at 1x, in the app's 17 sample states, then four rows, the widest words and numbers, and the longest message.", widget_figures),
            ("strip", "Taskbar strip", "On a dark and a light taskbar.", strip_figures),
            ("hover", "Hover card", "The widget's frame, taller: exact percent, reset time and pace per row, and the guard's line.", hover_figures),
            ("tray", "Tray icon", "Drawn pixel by pixel. The session percent, and a mark for each state.", tray_figures),
            ("dashboard", "Dashboard", "1200 px wide.", dashboard_figures),
            ("options", "Options", "Without the plate, and without text effects.", option_figures))


def required(v: Variant) -> list[str]:
    """Every figure a variant must have, by id."""
    p = v.short
    return ([f"{p}-widget-{slug(name)}" for name in samples.WIDGET_STATES]
            + [f"{p}-strip-{slug(name)}" for name in samples.STRIP_STATES]
            + [f"{p}-strip-{slug(name)}-{height}-{tone}" for name in samples.STRIP_STATES for height in samples.STRIP_HEIGHTS for tone in samples.TASKBARS]
            + [f"{p}-hover-{slug(name)}" for name in samples.HOVER_STATES]
            + [f"{p}-{name}" for name in ("tray", "overview", "overview-severity", "overview-stale", "history", "controls")]
            + [f"{p}-{option}-{surface}-{tone}" for option in OPTIONS for surface in ("widget", "strip") for tone in samples.TASKBARS])


# final.html?fig=fed-widget-critical,emp-widget-critical shows those figures alone: the theme board (../index.html) frames them
PART = """<script>
const asked = new URLSearchParams(location.search).get('fig')?.split(',') ?? [];
document.documentElement.classList.toggle('is-part', asked.length > 0);
for (const id of asked) document.getElementById(id)?.closest('.pg-fig')?.classList.add('is-asked');
</script>"""


def page(variants: list[Variant], out_dir: Path) -> str:
    menu, body = [], []
    for v in variants:
        links = "".join(f'<a href="#{v.short}-s-{key}">{key}</a>' for key, *_rest in SECTIONS)
        menu.append(f'<span><b>{v.name}</b>{links}</span>')
        body.append(f'<div class="pg-var v-{v.id}" id="{v.short}"><h1 class="pg-h1">{v.name}</h1>'
                    + "".join(f'<h2 class="pg-h2" id="{v.short}-s-{key}">{title}</h2><p class="pg-p">{words}</p><div class="pg-row">{make(v)}</div>'
                              for key, title, words, make in SECTIONS) + "</div>")
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>Starbase mockups</title>\n<!-- Written by build.py. Do not edit. -->\n'
            f'<style>{sheet(tuple(v.id for v in variants), out_dir)}</style></head><body>\n<nav class="pg-menu">{"".join(menu)}</nav>\n{chr(10).join(body)}\n{PART}\n</body></html>\n')


# ── The approved sheets: the ones of 2026-11-19, with the choices of 2026-12-17 ──

def approved(v: Variant, out_dir: Path) -> str:
    """The three approved pictures of a variant, from today's markup and sheets (README.md says which set).
    Their weekly pace sits at 58%, as it was drawn; everywhere else it is the model's 57.14%."""
    def one(state: str, caption: str) -> str:
        return f'<div><p class="lbl">{caption}</p>{v.widget(samples.model(state), pace_at=(31, 58, 58))}</div>'
    widgets = "".join(one(*pair) for pair in (("normal3", "NORMAL 13 %"), ("warning", "WARNING 78 %"), ("critical", "CRITICAL 93 %"), ("stale3", "STALE  SIGN-IN EXPIRED")))
    strips = "".join(f'<p class="lbl">{tone.upper()} TASKBAR, {height} PX</p>{v.taskbar(samples.model("normal3"), tone, height, wide=True)}' for height in (48, 30) for tone in samples.TASKBARS)
    name = v.id.upper()
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{v.name}: approved</title><style>{sheet((v.id,), out_dir)}</style></head><body><div class="approved v-{v.id}">'
            f'<section id="widgets"><p class="cap">{name}  FLOATING WIDGET</p><p class="sub">Design mockup at 1.5x, with the Fable row. Sample states from the app on the pinned clock.</p><div class="wgrid">{widgets}</div></section><br>'
            f'<section id="strips"><p class="cap">{name}  TASKBAR STRIP</p><p class="sub">Design mockup on a dark and a light taskbar, at 48 and 30 px.</p><div class="strips">{strips}</div></section><br>'
            f'<section id="dash">{v.overview()}</section></div></body></html>\n')


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\r\n")


def build(only: str | None, out: Path | None = None) -> Path:
    """Write the page of one variant, or of all of them, and return its path."""
    target = out or (HERE / "build" / f"{only}.html" if only else HERE / "final.html")
    write(target, page([load(vid) for vid in ([only] if only else VARIANTS)], target.parent))
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=VARIANTS, help="build one variant, to build/<variant>.html")
    parser.add_argument("--out", type=Path, help="write the page here instead")
    parser.add_argument("--refresh-history", action="store_true", help="make history.json again first")
    args = parser.parse_args()
    if args.refresh_history:
        samples.refresh_history()
    path = build(args.only, args.out and args.out.resolve())
    print(f"wrote {path} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

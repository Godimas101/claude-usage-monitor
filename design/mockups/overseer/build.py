"""Build the Overseer mockups: every surface of the theme, in every colour, as one page.

    python design/mockups/overseer/build.py                  writes final.html and the pictures of the metal it needs (figures/)
    python design/mockups/overseer/build.py --only boy       writes build/boy.html (not tracked by git), and nothing else in the repo
    python design/mockups/overseer/build.py --out <file>     writes the page there instead

The metal of the widget, the hover card and the strip is the approved frame's, drawn by frame/desktop/frame.py at 1x and 2x and kept
as lossless WebP in figures/ (one per size the page uses; one that no figure uses any more is removed). The dashboard links the frame's
own sheet, frame/dashboard/frame.css. Nothing of the frame is copied or changed.
"""
from __future__ import annotations

import argparse
import base64
import os
import re
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import fonts  # noqa: E402
import kit  # noqa: E402
import palette  # noqa: E402
import samples  # noqa: E402
import tray  # noqa: E402

FIGURES = HERE / "figures"
SCALES = (1, 2)
TITLES = {"normal": "NORMAL", "warning": "WARNING", "critical": "CRITICAL", "stale": "STALE", "offline": "NO LINK", "paused": "PAUSED",
          "rate_limited": "RATE LIMITED", "loading": "LOADING", "guard_hold": "THE GUARD HOLDS", "full": "100% TWICE"}
# the languages board: every word the strip's slot holds, at the widest plate (48 px) and the narrowest (30 px), and the longest message
LANG_STATES, LANG_BARS = ("warning", "critical", "stale", "offline", "rate_limited"), (48, 30)
LANG_NAMES = {"fr": "French", "es": "Spanish", "tr": "Turkish"}
TRAY_NAMES = {"offline": "no link", "limited": "rate limited", "no_reading": "no reading", "paused_warning": "paused, warning",
              "paused_critical": "paused, critical"}
OPTIONS = {"clear": ("transparent_bg: the metal is off", "normal3", "critical", "stale3"),
           "nofx": ("text_fx off: the screens lose their grain and scan lines", "normal3", "critical")}


def slug(name: str) -> str:
    return name.replace("_", "-")


def figure(fig: str, caption: str, art: str) -> str:
    return f'<div class="pg-fig"><p class="pg-cap">{escape(caption)} · #{fig}</p><div class="pg-shot" id="{fig}" data-fig>{art}</div></div>'


# ── The figures. Their ids are a contract: shoot.js, measure.js and check.py name a figure by its id ─────────────

def widget_figures(vid: str) -> str:
    return "".join(figure(f"{vid}-widget-{slug(name)}", name, kit.widget(samples.model(name))) for name in samples.WIDGET_STATES)


def strip_figures(vid: str) -> str:
    out = []
    for name, state in samples.STRIP_STATES.items():
        model, fig = samples.model(state), f"{vid}-strip-{slug(name)}"
        bars = "".join(kit.taskbar(model, tone, bar, fig=f"{fig}-{bar}-{tone}") for bar in samples.STRIP_HEIGHTS for tone in samples.TASKBARS)
        out.append(figure(fig, f"{TITLES[name]}: {', '.join(map(str, samples.STRIP_HEIGHTS))} px", f'<div class="pg-strips">{bars}</div>'))
    return "".join(out)


def hover_figures(vid: str) -> str:
    return "".join(figure(f"{vid}-hover-{slug(name)}", name, kit.widget(samples.model(name), hover=True)) for name in samples.HOVER_STATES)


def tray_figures(vid: str) -> str:
    rows = ["<b>STATE</b><b>1X: " + ", ".join(map(str, samples.TRAY_SIZES)) + "</b><b>8X</b>"]
    icons = {}                                        # each icon once, as a CSS variable, shown at 1x and at 8x
    for state in samples.TRAY_STATES:
        for size in samples.TRAY_SIZES:
            icons[f"--t-{state}-{size}"] = f"url({tray.png(kit.tray_icon(vid, state, size))})"
        for tone in samples.TASKBARS:
            real = "".join(f'<i style="--t:var(--t-{state}-{size});width:{size}px;height:{size}px"></i>' for size in samples.TRAY_SIZES)
            large = "".join(f'<i style="--t:var(--t-{state}-{size});width:{size * 8}px;height:{size * 8}px"></i>' for size in samples.TRAY_SIZES)
            rows.append(f'<span>{TRAY_NAMES.get(state, state)}</span><div class="{tone}">{real}</div><div class="{tone}">{large}</div>')
    style = "".join(f"{name}:{value};" for name, value in icons.items())
    return figure(f"{vid}-tray", "every state at 16, 20, 24 and 32 px, each at its sample's session percent: at 1x, and at 8x",
                  f'<div class="pg-tray" style="{style}">{"".join(rows)}</div>')


def dashboard_figures(vid: str) -> str:
    return "".join(figure(f"{vid}-{name}", caption, art) for name, caption, art in (
        ("overview", "Overview", kit.overview(vid)),
        ("overview-severity", "Overview, a warning and a critical limit", kit.overview(vid, "severity")),
        ("overview-stale", "Overview, the sign-in expired", kit.overview(vid, "stale")),
        ("history", "History, a dense page drawn whole", kit.history(vid))))


def language_figures(vid: str) -> str:
    out = []
    for lang in kit.LANGS:
        fig = f"{vid}-lang-{lang}"
        bars = "".join(kit.taskbar(samples.model(state), "dark", bar, fig=f"{fig}-{slug(state)}-{bar}", lang=lang)
                       for state in LANG_STATES for bar in LANG_BARS)
        widget = f'<div id="{fig}-widget" data-fig>{kit.widget(samples.model("refused3"), lang=lang)}</div>'
        widths = " and ".join(f"{kit.strip_width(bar, lang)} px at {bar}" for bar in LANG_BARS)
        out.append(figure(fig, f"{LANG_NAMES[lang]}: the strip {widths}; the longest message, on two lines",
                          f'<div class="pg-pair"><div class="pg-strips">{bars}</div>{widget}</div>'))
    return "".join(out)


def option_figures(vid: str) -> str:
    out = []
    for option, (words, *states) in OPTIONS.items():
        for tone in samples.TASKBARS:
            widgets = "".join(kit.widget(samples.model(state), options=(option,)) for state in states)
            strips = "".join(kit.taskbar(samples.model(state), tone, 48, options=(option,)) for state in states)
            out.append(figure(f"{vid}-{option}-widget-{tone}", f"widget, {words}, {tone} desktop", f'<div class="desk {tone}">{widgets}</div>'))
            out.append(figure(f"{vid}-{option}-strip-{tone}", f"strip, {words}, {tone} taskbar", f'<div class="pg-strips">{strips}</div>'))
    return "".join(out)


SECTIONS = (("widget", "Floating widget", "300 px wide, at 1x, in the app's 17 sample states; then four rows, the widest numbers and times, and the longest message.", widget_figures),
            ("strip", "Taskbar strip", "On a dark and a light taskbar of 48, 40, 36, 32 and 30 px. One width per height (and language), whatever the state.", strip_figures),
            ("hover", "Hover card", "The widget's case with one screen: exact percent, reset time and pace per row, the guard's lines and the pace legend.", hover_figures),
            ("tray", "Tray icon", "Drawn pixel by pixel on a dark plate: a lightning bolt that fills from the bottom with the session percent. "
             "Its colour, a corner sign and a strike carry the state; paused shows a pause icon in its place; critical turns the rim yellow.",
             tray_figures),
            ("dashboard", "Dashboard", "1200 px wide, in the frame's CSS case.", dashboard_figures),
            ("options", "Options", "Without the metal, and without the screens' texture.", option_figures),
            ("languages", "Other languages", "Draft French, Spanish and Turkish words (the shipped words of the nearest keys) in the strip's slot, "
             "its keys and the widget's message; the rest of the widget stays English. Each room gives way as DESIGN_NOTES.md 3.11 says.",
             language_figures))


def required(vid: str) -> list[str]:
    """Every figure a variant must have, by id."""
    return ([f"{vid}-widget-{slug(name)}" for name in samples.WIDGET_STATES]
            + [f"{vid}-strip-{slug(name)}" for name in samples.STRIP_STATES]
            + [f"{vid}-strip-{slug(name)}-{bar}-{tone}" for name in samples.STRIP_STATES for bar in samples.STRIP_HEIGHTS for tone in samples.TASKBARS]
            + [f"{vid}-hover-{slug(name)}" for name in samples.HOVER_STATES]
            + [f"{vid}-{name}" for name in ("tray", "overview", "overview-severity", "overview-stale", "history")]
            + [f"{vid}-{option}-{surface}-{tone}" for option in OPTIONS for surface in ("widget", "strip") for tone in samples.TASKBARS]
            + [f"{vid}-lang-{lang}{part}" for lang in kit.LANGS
               for part in ("", "-widget", *(f"-{slug(state)}-{bar}" for state in LANG_STATES for bar in LANG_BARS))])


# final.html?fig=boy-widget-critical,pip-widget-critical shows those figures alone: the theme board (../index.html) frames them
PART = """<script>
const asked = new URLSearchParams(location.search).get('fig')?.split(',') ?? [];
document.documentElement.classList.toggle('is-part', asked.length > 0);
for (const id of asked) document.getElementById(id)?.closest('.pg-fig')?.classList.add('is-asked');
</script>"""


def sheet(variant_ids: tuple[str, ...], out_dir: Path) -> str:
    root = Path(os.path.relpath(HERE, out_dir)).as_posix()
    wear = base64.b64encode((HERE / "frame" / "parts" / "print-wear.webp").read_bytes()).decode("ascii")
    # the frame's print wear is a mask: a page opened as a file may not load a mask from a file, so it comes inline
    return (fonts.css(out_dir) + "".join(map(palette.css, variant_ids)) + f":root{{--os-print-wear:url(data:image/webp;base64,{wear});}}\n"
            + (HERE / "base.css").read_text(encoding="utf-8") + (HERE / "overseer.css").read_text(encoding="utf-8").replace("__ROOT__", root))


def page(variant_ids: list[str], out_dir: Path) -> str:
    root = Path(os.path.relpath(HERE, out_dir)).as_posix()
    menu, body = [], []
    for vid in variant_ids:
        name = palette.variant(vid).name
        links = "".join(f'<a href="#{vid}-s-{key}">{key}</a>' for key, *_rest in SECTIONS)
        menu.append(f'<span><b>{name.upper()}</b>{links}</span>')
        body.append(f'<div class="pg-var v-{vid}" id="{vid}"><h1 class="pg-h1">{name.upper()}</h1>'
                    + "".join(f'<h2 class="pg-h2" id="{vid}-s-{key}">{title}</h2><p class="pg-p">{words}</p><div class="pg-row">{make(vid)}</div>'
                              for key, title, words, make in SECTIONS) + "</div>")
    html = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>Overseer mockups</title>\n<!-- Written by build.py. Do not edit. -->\n'
            f'<link rel="stylesheet" href="{root}/frame/dashboard/frame.css">\n<style>{sheet(tuple(variant_ids), out_dir)}</style></head><body>\n'
            f'{kit.SYMBOLS}\n<nav class="pg-menu">{"".join(menu)}</nav>\n{chr(10).join(body)}\n{PART}\n</body></html>\n')
    return re.sub(r'(src="|srcset="|, )figures/', lambda m: f"{m.group(1)}{root}/figures/", html) if root != "." else html


# ── The metal ────────────────────────────────────────────────────────────────

def metal_sizes(html: str) -> set[tuple[str, int, int]]:
    return {(kind, int(w), int(h)) for kind, w, h in re.findall(r'data-metal="(widget|hover|strip)-(\d+)x(\d+)"', html)}


def draw_metal(kind: str, w: int, h: int, scale: float):
    """The frame's picture of one surface, as frame.py draws it."""
    if kind == "widget":
        return kit.fr.widget_frame(w, h, scale).image
    if kind == "hover":
        return kit.fr.hover_frame(w, h, scale).image
    return kit.fr.strip_frame(w, h, scale).image


def write_metal(sizes: set[tuple[str, int, int]], prune: bool) -> list[Path]:
    """The pictures the page needs, at 1x and 2x, lossless; the same bytes are not written again."""
    import io
    FIGURES.mkdir(exist_ok=True)
    wanted = []
    for kind, w, h in sorted(sizes):
        for scale in SCALES:
            path = FIGURES / f"{kind}-{w}x{h}@{scale}x.webp"
            data = io.BytesIO()
            draw_metal(kind, w, h, float(scale)).save(data, "WEBP", lossless=True, method=6, exact=True)
            if not path.is_file() or path.read_bytes() != data.getvalue():
                path.write_bytes(data.getvalue())
            wanted.append(path)
    if prune:
        for path in FIGURES.glob("*.webp"):
            if path not in wanted:
                path.unlink()
    return wanted


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build(only: str | None, out: Path | None = None) -> Path:
    """Write the page of one variant, or of all of them, with the metal it needs, and return its path."""
    target = out or (HERE / "build" / f"{only}.html" if only else HERE / "final.html")
    html = page([only] if only else list(palette.VARIANTS), target.parent)
    write_metal(metal_sizes(html), prune=only is None and out is None)
    write(target, html)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=palette.VARIANTS, help="build one variant, to build/<variant>.html")
    parser.add_argument("--out", type=Path, help="write the page here instead")
    args = parser.parse_args()
    path = build(args.only, args.out and args.out.resolve())
    size = sum(p.stat().st_size for p in FIGURES.glob("*.webp"))
    print(f"wrote {path} ({path.stat().st_size // 1024} KB); figures/ {len(list(FIGURES.glob('*.webp')))} pictures, {size // 1024} KB")


if __name__ == "__main__":
    main()

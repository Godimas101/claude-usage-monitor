"""The colours of the five variants, from the draft theme file beside this one (overseer.json), the one record of them.

The file is read by the app's own loader, so a figure is never drawn from a file the app would refuse. The pages get the colours
as the app's dashboard will: every role and token of a variant as a CSS variable of its name (surface_alt is --surface-alt),
and the shared grey of the case as --c-<name>. Nothing in this folder holds a theme colour of its own.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))

from usage_monitor.themes import Theme, Variant, _read_theme, css_variables  # noqa: E402
from usage_monitor.themes.colour import contrast_ratio  # noqa: E402

FILE = HERE / "overseer.json"
THEME: Theme = _read_theme(FILE)          # the app's own validation: a broken file stops the build here
CHROME: dict[str, str] = {k: v for k, v in THEME.extras["chrome"].items() if k != "note"}
VARIANTS = tuple(v.id for v in THEME.variants)
TASKBARS = {"dark": "#202020", "light": "#f3f3f3"}
# Not live, a screen's contents fade (DESIGN_NOTES.md 3.7): on a grey screen, to the lowest opacity at which the stale grey still
# stands out 4.5:1 from the grey screen's brightest pixel (#404141 in all five, check.py measures it): 0.75 gives 4.545:1, 0.74
# 4.493:1. The same in every colour, since the grey screen is.
FADE = 0.75
WORDS = 4.5


def variant(variant_id: str) -> Variant:
    return next(v for v in THEME.variants if v.id == variant_id)


def colours(variant_id: str) -> dict[str, str]:
    """The sixteen roles of a variant and its own tokens (plate_ink, screen_plateau, screen_edge, screen_hi), by their names."""
    found = variant(variant_id)
    return {**found.extras, **found.colors}


def mix(top: str, under: str, part: float) -> str:
    """``part`` of one #rrggbb over another, as CSS color-mix in srgb."""
    return "#" + "".join(f"{round(a * part + b * (1 - part)):02x}" for a, b in zip(bytes.fromhex(top[1:7]), bytes.fromhex(under[1:7])))


def stale_plateau(variant_id: str) -> str:
    """A stale screen's plateau: the stale grey mixed 18% into black (the guide's 4.7)."""
    return mix(colours(variant_id)["stale"], "#000000", 0.18)


def fade_card(variant_id: str) -> float:
    """The fade of the dashboard's old cards, which stay on the live main screen: FADE, raised to the hundredth where the stale
    grey would fall under 4.5:1 on that screen's plateau or its brightest point (screen_hi), composited as the browser does."""
    c = colours(variant_id)
    for hundredths in range(round(FADE * 100), 101):
        fade = hundredths / 100
        if all(contrast_ratio(mix(c["stale"], under, fade), under) >= WORDS for under in (c["screen_plateau"], c["screen_hi"])):
            return fade
    return 1.0


def css(variant_id: str) -> str:
    """A variant's CSS variables, on .v-<id>: its roles and tokens, the case's greys, the screen's two plateaus, and the fades of
    what is not live."""
    found = variant(variant_id)
    values = dict(css_variables(THEME, found))
    values.update({f"--c-{name.replace('_', '-')}": value for name, value in CHROME.items()})
    values["--scr-plateau"] = found.extras["screen_plateau"]
    values["--scr-stale"] = stale_plateau(variant_id)
    values["--screen-hue"] = found.colors["text"]
    values["--fade-old"], values["--fade-card"] = f"{FADE:g}", f"{fade_card(variant_id):g}"
    return f".v-{variant_id}{{{''.join(f'{name}:{value};' for name, value in values.items())}}}"

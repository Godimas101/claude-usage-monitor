"""A variant's colours, from the app's theme file (usage_monitor/themes/starbase.json), the one record of them.

The sheets get them as the app's dashboard will: every role and every token of the variant as a CSS variable of its name
(surface_alt is --surface-alt, spine_mid is --spine-mid). Nothing in this folder holds a theme colour of its own.
"""
from __future__ import annotations

import samples  # noqa: F401  (puts the repository on the path)
from usage_monitor.themes import Variant, css_variables, get_theme

THEME = get_theme("starbase")


def variant(variant_id: str) -> Variant:
    return next(v for v in THEME.variants if v.id == variant_id)


def colours(variant_id: str) -> dict[str, str]:
    """The sixteen roles of a variant and the tokens of its own, by the names the theme file gives them."""
    found = variant(variant_id)
    return {**found.extras, **found.colors}


def css(variant_id: str) -> str:
    """The same as a CSS rule."""
    return f".v-{variant_id}{{{''.join(f'{name}:{value};' for name, value in css_variables(THEME, variant(variant_id)).items())}}}"

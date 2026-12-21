"""The themes added since the English page records were made, and what each puts on a page the records hold.

The records (tests/fixtures/page_words_english*.json) are never made again, and they know three themes. A theme added later
has a card in Settings' theme picker and its fonts in About, and nothing else of a view may differ: so a view is held to its
record with those two taken out of it. Everything here is read from the theme files, so the next theme needs no edit.

Run as a module it prints those words as JSON (report), for tests/browser/page_probe.js, which holds the same two regions to
the same records in a browser. with_file names the themes the page's tests read.
"""
from __future__ import annotations

import json
from typing import Any

from usage_monitor import paths, themes

WEBUI = paths.resource_dir() / "usage_monitor" / "webui"
FONTS_DIR = WEBUI / "fonts"
RECORDED = ("nostromo", "night_city", "gates")                 # the themes the records know
SHIPPED = themes.all_themes()
ADDED = [theme for theme_id, theme in SHIPPED.items() if theme_id not in RECORDED]
PICKER, FONTS = "card:theme", "card:about-fonts"               # the records' names of the two regions


def with_file(suffix: str) -> tuple[str, ...]:
    """The shipped themes that have webui/themes/<id><suffix>, in design order: ".css" the stylesheet, ".js" the script,
    ".motion.css" the motion sheet. A theme's file may land before these (#60 before #66), so a page test takes its themes
    from here and holds a new one from the day its file lands."""
    return tuple(theme_id for theme_id in SHIPPED if (WEBUI / "themes" / f"{theme_id}{suffix}").is_file())


def bundled_families(theme: themes.Theme) -> list[str]:
    """The bundled families a theme is set in, as About lists them: for each role every variant's, with the one that lends
    it letters. None for a theme set in Windows' own fonts."""
    found: list[str] = []
    for role in themes.FONT_ROLES:
        for variant in theme.variants:
            family = themes._role_family(theme, variant, role)
            found += [family, *theme.extras.get("faces", {}).get(family, {}).get("letters_from", {})]
    return [family for family in dict.fromkeys(found) if (FONTS_DIR / themes._family_key(family)).is_dir()]


def words(theme: themes.Theme, region: str) -> str:
    """What the region shows of a theme, as one text: its name, then its tagline (the picker) or its fonts (About)."""
    return theme.name + (theme.tagline if region == PICKER else "".join(bundled_families(theme)))


def pieces(theme: themes.Theme, region: str) -> list[str]:
    """``words`` as a look may show them: as written, or with the name in capitals."""
    said = words(theme, region)
    return list(dict.fromkeys((said, theme.name.upper() + said[len(theme.name):])))


def cut_once(text: str, pieces: list[str]) -> str:
    """``text`` without the one of ``pieces`` it holds, which it holds once."""
    held = [piece for piece in pieces if piece in text]
    assert len(held) == 1 and text.count(held[0]) == 1, (pieces, text[:400])
    return text.replace(held[0], "")


def without(region: str, text: str, *, all_shown: bool = True) -> str:
    """A region's text without the added themes' words; any other region's as it is. With ``all_shown`` each added theme
    must be there, once."""
    for theme in ADDED if region in (PICKER, FONTS) else ():
        if all_shown or any(piece in text for piece in pieces(theme, region)):
            text = cut_once(text, pieces(theme, region))
    return text


def report() -> dict[str, dict[str, Any]]:
    """For the browser probe, by region: the pieces of the themes the records know (a region that shows one lists the themes)
    and those of each added theme."""
    return {region: {"recorded": [piece for theme_id in RECORDED for piece in pieces(SHIPPED[theme_id], region)],
                     "added": [pieces(theme, region) for theme in ADDED]} for region in (PICKER, FONTS)}


if __name__ == "__main__":
    print(json.dumps(report()))

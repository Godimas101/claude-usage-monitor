"""One place that maps a face of the mockups to a font file.

Overseer's two faces are not in the app yet (ticket #76 brings them to usage_monitor/webui/fonts). Until then the mockups carry
an unmodified copy in fonts/, each face with its OFL.txt. When #76 lands, point APP_FACES there and delete fonts/.
IBM Plex Mono, for the page round the figures, is the app's own.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
OWN = HERE / "fonts"
APP = HERE.parents[2] / "usage_monitor" / "webui" / "fonts"

# (CSS family, file, weight range)
FACES: tuple[tuple[str, Path, str], ...] = (
    ("Azeret Mono", OWN / "azeretmono" / "AzeretMono-wght.ttf", "100 900"),
    ("Plex Condensed", OWN / "ibmplexsanscondensed" / "IBMPlexSansCondensed-Medium.ttf", "500"),
    ("Plex Condensed", OWN / "ibmplexsanscondensed" / "IBMPlexSansCondensed-SemiBold.ttf", "600"),
    ("Plex Condensed", OWN / "ibmplexsanscondensed" / "IBMPlexSansCondensed-Bold.ttf", "700"),
    ("IBM Plex Mono", APP / "ibmplexmono" / "IBMPlexMono-Regular.ttf", "400"),
    ("IBM Plex Mono", APP / "ibmplexmono" / "IBMPlexMono-SemiBold.ttf", "600"),
)


def css(out_dir: Path) -> str:
    """The @font-face rules of a page written in ``out_dir``, with relative links."""
    rules = []
    for family, path, weight in FACES:
        link = Path(os.path.relpath(path, out_dir)).as_posix()
        rules.append(f'@font-face{{font-family:"{family}";src:url("{quote(link)}");font-weight:{weight};}}\n')
    return "".join(rules)


def path(family: str, weight: int = 600) -> Path:
    """The file of a face, for Pillow (the tray's sheet of numbers uses none; DESIGN_NOTES measures with these)."""
    for name, file, weights in FACES:
        low, _, high = weights.partition(" ")
        if name == family and int(low) <= weight <= int(high or low):
            return file
    raise KeyError(f"{family} {weight}")

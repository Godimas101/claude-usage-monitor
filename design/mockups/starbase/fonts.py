"""One place that maps a face of the mockups to a font file.

The files are the app's own (usage_monitor/webui/fonts), and every page links them with a relative path.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

REPO = Path(__file__).resolve().parents[3]
APP_FONTS = REPO / "usage_monitor" / "webui" / "fonts"


@dataclass(frozen=True)
class Face:
    family: str             # the CSS family
    file: str               # under webui/fonts
    weight: str
    extra: str = ""


FACES: tuple[Face, ...] = (
    Face("Antonio", "antonio/Antonio-Variable.ttf", "100 700"),
    Face("Kufam", "kufam/Kufam-Variable.ttf", "400 900"),
    # Empire: Kufam's capital V reads as U at text sizes, so Oxanium lends V and v, and nothing else
    Face("Kufam V", "oxanium/Oxanium-Variable.ttf", "200 800", "unicode-range:U+56,U+76;"),
    # Republic sets no upright text
    Face("Titillium Web", "titilliumweb/TitilliumWeb-SemiBoldItalic.ttf", "600", "font-style:italic;"),
    Face("Titillium Web", "titilliumweb/TitilliumWeb-BoldItalic.ttf", "700", "font-style:italic;"),
    Face("Martian Mono", "martianmono/MartianMono-Variable.ttf", "100 800", "font-stretch:75% 112.5%;"),
    Face("IBM Plex Mono", "ibmplexmono/IBMPlexMono-Regular.ttf", "400"),
    Face("IBM Plex Mono", "ibmplexmono/IBMPlexMono-SemiBold.ttf", "600"),
)


def css(out_dir: Path) -> str:
    """The @font-face rules of a page written in ``out_dir``."""
    rules = []
    for face in FACES:
        link = Path(os.path.relpath(APP_FONTS / face.file, out_dir)).as_posix()
        rules.append(f'@font-face{{font-family:"{face.family}";src:url("{quote(link)}");font-weight:{face.weight};{face.extra}}}\n')
    return "".join(rules)

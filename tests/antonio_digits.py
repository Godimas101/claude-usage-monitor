"""Cuts Antonio's ten digits with equal advances, for Starbase's dashboard sheet (#61, #66).

    python tests/antonio_digits.py            write webui/fonts/antoniodigits/ (two faces and the licence)
    python tests/antonio_digits.py --check    exit 1 when a file there is missing or is not what its weight needs

From weight 500 up Antonio's digits change width (at 700 the 0 is 0.493 em wide and the 1 is 0.330), and the face has no
feature that makes them equal, so a number moves as it changes. The widgets draw each digit in a cell (engine.Face's
digit_cells). The page has no markup round a digit, so its sheet loads these static faces for U+30-39, before Antonio:
the same outlines at 600 and 700, each centred in an advance as wide as the widest digit at that weight.

A dev tool, as tests/cldr_gen.py is: writing needs fontTools (pip install fonttools, on a dev PC; 4.40 or newer), which
neither the app nor its tests import. --check and problems() need Pillow only, so tests/test_font_coverage.py holds the
files on every PC. Antonio has no Reserved Font Name, so a cut may keep the name; it takes one of its own, "Antonio
Digits", so it is never taken for the whole face. Its folder is its own too: beside Antonio, the loader would pick a
digits-only file for every word at 600 and 700 (themes.family_font_path).
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from usage_monitor.render import glyphs  # noqa: E402

FONTS = REPO / "usage_monitor" / "webui" / "fonts"
SOURCE = FONTS / "antonio" / "Antonio-Variable.ttf"
TARGET = FONTS / "antoniodigits"
FAMILY = "Antonio Digits"
WEIGHTS = {"AntonioDigits-SemiBold.ttf": 600, "AntonioDigits-Bold.ttf": 700}
DIGITS = "0123456789"
SIZE = 1000                         # px the check measures at: 1 px is 1/1000 em


# ── The check (Pillow only) ───────────────────────────────────────────────────

def _font(path: Path, weight: int | None = None) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(path), SIZE)
    if weight is not None:
        font.set_variation_by_axes([weight])
    return font


def _ink(font: ImageFont.FreeTypeFont, digit: str) -> tuple[int, int, int, int]:
    """The box of a digit's ink: left of it the pen's start, its foot on the baseline's row."""
    image = Image.new("L", (2 * SIZE, 2 * SIZE), 0)
    ImageDraw.Draw(image).text((SIZE // 2, 3 * SIZE // 2), digit, font=font, fill=255, anchor="ls")
    left, top, right, bottom = image.getbbox()
    return left - SIZE // 2, top - 3 * SIZE // 2, right - SIZE // 2, bottom - 3 * SIZE // 2


def problems(path: Path, weight: int) -> list[str]:
    """What is wrong with one cut: it maps the ten digits and nothing else, each as wide as Antonio's widest digit at the
    weight, with Antonio's own ink in the middle of that cell (2/1000 em for rounding)."""
    if not path.is_file():
        return [f"{path.name} is missing"]
    found: list[str] = []
    mapped = glyphs.codepoints(str(path)) or frozenset()
    if mapped != {ord(digit) for digit in DIGITS}:
        found.append(f"{path.name} maps {len(mapped)} characters, not the ten digits alone")
    cut, own = _font(path), _font(SOURCE, weight)
    cell = max(own.getlength(digit) for digit in DIGITS)
    for digit in DIGITS:
        if abs(cut.getlength(digit) - cell) > 2:
            found.append(f"{path.name}: {digit} is {cut.getlength(digit):g}/1000 em wide, not {cell:g}")
        shift = (cell - own.getlength(digit)) / 2
        left, top, right, bottom = _ink(own, digit)
        wanted = (left + shift, top, right + shift, bottom)
        if any(abs(a - b) > 2 for a, b in zip(_ink(cut, digit), wanted)):
            found.append(f"{path.name}: {digit}'s ink is at {_ink(cut, digit)}, not {wanted}")
    return found


# ── The cut (fontTools) ───────────────────────────────────────────────────────

def _cut(target: Path, weight: int) -> None:
    """One weight's ten digits, written to ``target``."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    font = instancer.instantiateVariableFont(TTFont(str(SOURCE), recalcTimestamp=False), {"wght": weight})
    options = subset.Options(layout_features=[], notdef_outline=True, name_IDs=["*"])
    options.drop_tables += ["STAT", "GDEF", "GPOS", "GSUB"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=[ord(digit) for digit in DIGITS])
    subsetter.subset(font)

    cmap, glyf, hmtx = font.getBestCmap(), font["glyf"], font["hmtx"]
    names = [cmap[ord(digit)] for digit in DIGITS]
    cell = max(hmtx[name][0] for name in names)
    for name in names:
        glyph = glyf[name]
        if glyph.isComposite():
            raise SystemExit(f"{name} is built from parts: this script moves plain outlines only")
        glyph.coordinates.translate((round((cell - hmtx[name][0]) / 2), 0))
        glyph.recalcBounds(glyf)
        hmtx[name] = (cell, glyph.xMin)

    style = "Bold" if weight == 700 else "SemiBold"
    table = font["name"]
    table.names = [record for record in table.names if record.nameID in (0, 5, 8, 9, 11, 13, 14)]     # who made it, the licence
    plain = {1: FAMILY if style == "Bold" else f"{FAMILY} {style}", 2: "Bold" if style == "Bold" else "Regular",
             3: f"{FAMILY} {style}, cut by tests/antonio_digits.py", 4: f"{FAMILY} {style}", 6: target.stem,
             16: FAMILY, 17: style}
    for name_id, text in plain.items():
        table.setName(text, name_id, 3, 1, 0x409)
    target.parent.mkdir(exist_ok=True)
    font.save(str(target))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when a file is missing or wrong; needs no fontTools")
    args = parser.parse_args(argv)
    if not args.check:
        for file_name, weight in WEIGHTS.items():
            _cut(TARGET / file_name, weight)
        shutil.copyfile(SOURCE.parent / "OFL.txt", TARGET / "OFL.txt")
    wrong = [problem for file_name, weight in WEIGHTS.items() for problem in problems(TARGET / file_name, weight)]
    print("\n".join(wrong) if wrong else f"{TARGET.name}: {len(WEIGHTS)} faces, ten equal digits each")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

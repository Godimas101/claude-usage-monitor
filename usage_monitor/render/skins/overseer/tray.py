"""Overseer's tray icon, drawn by design/mockups/overseer/DESIGN_NOTES.md section 11 (#78).

A lightning bolt (C3, the one Chris chose on 2026-12-18) that is the session's gauge, on a dark plate in a rim of the strip's
rubbed steel, so it reads on either taskbar. Drawn pixel by pixel, alpha 0 or 255, by hand at 16, 20, 24 and 32 px and never
scaled: the tables here are design/mockups/overseer/kit.py's (TRAY_CUT, BOLT, PAUSE, TRAY_SIGN, TRAY_GLYPHS, TRAY_STRIKE), and a
pixel is painted when its middle is in a shape, as design/mockups/overseer/tray.py paints it.

    the plate      the whole square, its corners cut by whole px, in bg, in a 1 px rim of case.STEEL_LIT; alert when critical
    the bolt       fills from the foot in whole rows with the session percent, at least one row for any usage, every row at 100 %;
                   the lit part in the state's colour, the rest that colour 40 % over bg
    paused         no bolt: the pause icon, two bars wholly lit in the reading's colour
    rate limited   the hourglass in the upper left corner, on its own square of bg
    no link        a strike from the plate's upper left corner to its lower right, a 1 px gap of bg beside it on the bolt

Live and paused keep the reading's colour (ok, warn or alert, by the model's severity of the session); a critical reading turns
the rim alert. Every other link is grey (stale), the old reading kept; no sign-in and loading are grey and unlit. A size between
two drawn ones keeps the smaller one's drawing in the middle of a plate of its own size; past 32 px each px of the 32 px drawing
is laid as a square of whole px (64 px is the 32 px icon laid twice as large, the strike too, which is worked out in the drawing's
px); under 16 px (no taskbar asks for one) the 16 px icon is taken whole pixels at a time.
"""
from __future__ import annotations

from collections.abc import Callable

from PIL import Image

from usage_monitor.render.engine import TRANSPARENT, Color
from usage_monitor.render.model import SEVERITY_CRITICAL
from usage_monitor.render.skins.overseer import case
from usage_monitor.render.skins.starbase.common import Palette

TRAY_MIN = 8                            # px: a smaller icon is refused, as by the other skins
DRAWN = (16, 20, 24, 32)
READING_LINKS = ("live", "paused")      # the links whose reading keeps its colour; the rest are grey
UNLIT = 0.40                            # the unlit part of the bolt: its colour this much over bg, so an empty bolt still shows

CUT = {16: (2, 1), 20: (2, 1), 24: (3, 1), 32: (4, 2, 1)}       # px each row from the top (and the bottom) loses at each end


def _rows(*rows: str) -> tuple[str, ...]:
    return rows


# "#" is a pixel: the upper limb and the step row by row, the lower limb the upper one turned half round (DESIGN_NOTES.md 11).
BOLT = {
    16: _rows("................", "................", "..........#.....", ".........##.....", "........##......",
              ".......##.......", "......###.......", ".....#######....", "....#######.....", ".......###......",
              ".......##.......", "......##........", ".....##.........", ".....#..........", "................",
              "................"),
    20: _rows("....................", "....................", "....................", ".............#......",
              "............##......", "..........###.......", ".........###........", "........###.........",
              ".......####.........", "......#########.....", ".....#########......", ".........####.......",
              ".........###........", "........###.........", ".......###..........", "......##............",
              "......#.............", "....................", "....................", "...................."),
    24: _rows("........................", "........................", ".................#......", "................##......",
              "...............##.......", "..............##........", "............###.........", "...........####.........",
              "..........####..........", ".........####...........", "........############....", "......#############.....",
              ".....#############......", "....############........", "...........####.........", "..........####..........",
              ".........####...........", ".........###............", "........##..............", ".......##...............",
              "......##................", "......#.................", "........................", "........................"),
    32: _rows("................................", "................................", "................................",
              "................................", ".....................#..........", "....................##..........",
              "...................##...........", "..................###...........", ".................###............",
              "................####............", "...............####.............", "..............#####.............",
              "............######..............", "...........######...............", "..........###############.......",
              ".........###############........", "........###############.........", ".......###############..........",
              "...............######...........", "..............######............", ".............#####..............",
              ".............####...............", "............####................", "............###.................",
              "...........###..................", "...........##...................", "..........##....................",
              "..........#.....................", "................................", "................................",
              "................................", "................................"),
}
# Paused: two upright bars, a row shorter than the bolt at each end, about a fifth of the icon wide each, centred on whole px:
# (left of the first bar, its width, the gap, the top row, the rows) at each size.
PAUSE = {16: (4, 3, 2, 3, 10), 20: (5, 4, 2, 4, 12), 24: (5, 5, 4, 3, 18), 32: (7, 7, 4, 5, 22)}
SIGN = {16: (2, 2, 5), 20: (3, 3, 5), 24: (3, 3, 7), 32: (3, 3, 9)}    # the hourglass's upper left px and side; its square of
HOURGLASS = {                                                           # bg reaches 1 px further all round
    5: _rows("#####", ".###.", "..#..", ".###.", "#####"),
    7: _rows("#######", ".#####.", "..###..", "...#...", "..###..", ".#####.", "#######"),
    9: _rows("#########", ".#######.", "..#####..", "...###...", "....#....", "...###...", "..#####..", ".#######.", "#########"),
}
STRIKE = {16: 1, 20: 1, 24: 2, 32: 2}

Shape = Callable[[int, int], bool]      # a test of one pixel, by its column and row


def link_of(status: str) -> str:
    """The link a tray icon shows for a model's status: live, paused, stale, offline, limited, or no_reading (no sign-in and
    loading)."""
    return {"rate_limited": "limited", "loading": "no_reading", "no_credentials": "no_reading"}.get(status, status)


def rising(top: int, bottom: int, percent: float) -> int:
    """The first lit row of a gauge that fills from the foot in whole rows: at least one row for any usage (tray.rising)."""
    rows = 0 if percent <= 0 else max(1, round((bottom - top) * min(percent, 100) / 100))
    return bottom - rows


def mix(top: Color, under: Color, part: float) -> Color:
    """``part`` of one colour over another, as CSS color-mix in srgb (tray.mix)."""
    return tuple(round(a * part + b * (1 - part)) for a, b in zip(top[:3], under[:3])) + (255,)  # type: ignore[return-value]


def icon(pal: Palette, link: str, size: int, percent: float, severity: str) -> Image.Image:
    """The icon ``size`` px square for ``link`` at the session's ``percent`` and ``severity`` (render/model.py severity_for)."""
    size = int(size)
    if size < TRAY_MIN:
        raise ValueError(f"tray icon size must be at least {TRAY_MIN} px, not {size}")
    if size < DRAWN[0]:
        return _drawn(pal, link, DRAWN[0], DRAWN[0], 1, percent, severity).resize((size, size), Image.Resampling.NEAREST)
    base = max(each for each in DRAWN if each <= size)
    times = size // base if base == DRAWN[-1] else 1
    return _drawn(pal, link, size, base, times, percent, severity)


def _drawn(pal: Palette, link: str, size: int, base: int, times: int, percent: float, severity: str) -> Image.Image:
    """The ``base`` px drawing, each of its px ``times`` px square, in the middle of a plate ``size`` px square."""
    reading = link in READING_LINKS
    tone = (pal.level(severity) if reading else pal.stale)
    bg = pal.bg
    critical = reading and severity == SEVERITY_CRITICAL
    rim = pal.alert if critical else case.STEEL_LIT + (255,)
    cut = CUT[base]
    at = (size - base * times) // 2                 # where the drawing's first px lies on the plate

    def art(rows: tuple[str, ...]) -> Shape:
        def inside(x: int, y: int) -> bool:
            i, j = (x - at) // times, (y - at) // times
            return 0 <= j < len(rows) and 0 <= i < len(rows[j]) and rows[j][i] == "#" and x >= at and y >= at
        return inside

    def square(inset: int) -> Shape:
        def inside(x: int, y: int) -> bool:
            if not (inset <= x < size - inset and inset <= y < size - inset):
                return False
            row = (min(y, size - 1 - y) - inset) // times
            lost = cut[row] * times if row < len(cut) else 0
            return lost <= x - inset < size - 2 * inset - lost
        return inside

    plate, inner = square(0), square(times)
    paint: list[tuple[Shape, Color | None]] = [(plate, rim), (inner, bg)]
    if link == "paused":
        left, wide, gap, top, rows = PAUSE[base]

        def bars(x: int, y: int) -> bool:
            i, j = (x - at) // times, (y - at) // times
            return x >= at and y >= at and top <= j < top + rows and (left <= i < left + wide or left + wide + gap <= i < left + 2 * wide + gap)
        paint.append((bars, tone))
    else:
        bolt = art(BOLT[base])
        lit_rows = [y for y, row in enumerate(BOLT[base]) if "#" in row]
        first = rising(lit_rows[0], lit_rows[-1] + 1, percent) * times + at
        paint.append((bolt, mix(tone, bg, UNLIT)))
        if link != "no_reading":
            paint.append((lambda x, y: bolt(x, y) and y >= first, tone))
        if link == "limited":
            sx, sy, side = (value * times for value in SIGN[base])
            glyph = HOURGLASS[SIGN[base][2]]
            paint.append((lambda x, y: inner(x, y) and sx - times <= x < sx + side + times and sy - times <= y < sy + side + times, bg))

            def sign(x: int, y: int) -> bool:
                i, j = (x - sx) // times, (y - sy) // times
                return x >= sx and y >= sy and 0 <= j < len(glyph) and 0 <= i < len(glyph[j]) and glyph[j][i] == "#"
            paint.append((sign, tone))
        if link == "offline":                       # in the drawing's px, from the plate's corner: laid larger as the rest is
            wide = STRIKE[base]
            paint.append((lambda x, y: bolt(x, y) and x // times - y // times == wide, bg))      # a gap of bg beside the line
            paint.append((lambda x, y: inner(x, y) and 0 <= x // times - y // times < wide, tone))
    pixels = []
    for y in range(size):
        for x in range(size):
            color: Color | None = None
            for shape, paint_color in paint:
                if shape(x, y):
                    color = paint_color
            pixels.append(color[:3] + (255,) if color is not None else TRANSPARENT)
    image = Image.new("RGBA", (size, size))
    image.putdata(pixels)
    return image


__all__ = ["BOLT", "CUT", "DRAWN", "HOURGLASS", "PAUSE", "SIGN", "STRIKE", "TRAY_MIN", "UNLIT", "icon", "link_of", "mix", "rising"]

"""Drawing a tray icon pixel by pixel: no anti-aliasing, alpha 0 or 255, as a 16 px icon needs.

An icon is a set of shapes, each a test of one pixel's middle. A variant's tray() paints them in order.
"""
from __future__ import annotations

import base64
import io
import math
from typing import Callable

from PIL import Image

import palette

Shape = Callable[[float, float], bool]


READING_LINKS = ("live", "paused")     # the links whose reading keeps its colour; the rest are grey


def colours(variant: str, link: str, severity: str = "normal") -> dict[str, str]:
    """A variant's colours, plus "sev": what the bolt, or paused's pause icon, is drawn in. Live and paused draw in the reading's colour
    (ok, warn or alert: a paused warning stays warn, Chris, 2026-12-18); the links that are not live are grey (stale, offline,
    limited, no_reading), whatever the reading."""
    roles = palette.colours(variant)
    roles["sev"] = roles[{"normal": "ok", "warning": "warn", "critical": "alert"}[severity] if link in READING_LINKS else "stale"]
    return roles


def mix(top: str, under: str, part: float) -> str:
    """``part`` of one #rrggbb over another, as CSS color-mix in srgb."""
    return "#" + "".join(f"{round(a * part + b * (1 - part)):02x}" for a, b in zip(bytes.fromhex(top[1:7]), bytes.fromhex(under[1:7])))


def blank(size: int) -> Image.Image:
    return Image.new("RGBA", (size, size), (0, 0, 0, 0))


def paint(image: Image.Image, shape: Shape, colour: str | None) -> None:
    """Every pixel whose middle is in ``shape``, in ``colour`` (#rrggbb); None clears it."""
    value = (0, 0, 0, 0) if colour is None else (*bytes.fromhex(colour[1:7]), 255)
    for y in range(image.height):
        for x in range(image.width):
            if shape(x + 0.5, y + 0.5):
                image.putpixel((x, y), value)


def rect(x0: float, y0: float, x1: float, y1: float) -> Shape:
    return lambda x, y: x0 <= x < x1 and y0 <= y < y1


def cut_square(size: int, inset: int, cut: tuple[int, ...]) -> Shape:
    """The icon's square less ``inset`` px each side, its corners cut by whole pixels: ``cut`` is how many pixels each row from
    the top (and from the bottom) loses at each end."""
    def inside(x: float, y: float) -> bool:
        if not (inset <= x < size - inset and inset <= y < size - inset):
            return False
        row = int(min(y, size - y)) - inset          # y is a pixel's middle
        lost = cut[row] if row < len(cut) else 0
        return lost <= x - inset < size - 2 * inset - lost
    return inside


def drawn(rows: tuple[str, ...], x0: int = 0, y0: int = 0) -> Shape:
    """A shape drawn as text, one string a row and "#" for each pixel of it, its upper left pixel at (x0, y0)."""
    def inside(x: float, y: float) -> bool:
        i, j = int(x) - x0, int(y) - y0
        return 0 <= j < len(rows) and 0 <= i < len(rows[j]) and rows[j][i] == "#"
    return inside


def polygon(*points: tuple[float, float]) -> Shape:
    def inside(x: float, y: float) -> bool:
        hit = False
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
                hit = not hit
        return hit
    return inside


def both(*shapes: Shape) -> Shape:
    return lambda x, y: all(shape(x, y) for shape in shapes)


def without(shape: Shape, *cuts: Shape) -> Shape:
    return lambda x, y: shape(x, y) and not any(cut(x, y) for cut in cuts)


def rising(top: float, bottom: float, percent: float) -> Shape:
    """The lower part of a gauge that fills from the bottom, on whole rows, at least one row for any usage."""
    rows = 0 if percent <= 0 else max(1, round((bottom - top) * min(percent, 100) / 100))
    return lambda x, y: y >= bottom - rows


def sector(cx: float, cy: float, *which: int) -> Shape:
    """Sixths of a hexagon with flat top and bottom, counted from the upper right against the clock: 0 upper right, 1 top,
    2 upper left, 3 lower left, 4 bottom, 5 lower right."""
    return lambda x, y: int((math.degrees(math.atan2(cy - y, x - cx)) % 360) // 60) in which


def png(image: Image.Image) -> str:
    """The image as a data URI."""
    data = io.BytesIO()
    image.save(data, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(data.getvalue()).decode("ascii")


def pixels(image: Image.Image) -> list[tuple[int, ...]]:
    """The image's pixels in reading order."""
    data = iter(image.tobytes())
    return list(zip(*[data] * len(image.getbands())))


def differing(a: Image.Image, b: Image.Image) -> int:
    """How many pixels differ in colour or coverage, as tests/test_skin_states.py counts them."""
    return sum(p != q for p, q in zip(pixels(a.convert("RGBA")), pixels(b.convert("RGBA"))))


def least_difference(size: int) -> int:
    return max(8, size * size // 32)

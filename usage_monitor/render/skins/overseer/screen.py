"""Overseer's screen texture: recipe T3 at the 75 % level (DESIGN_NOTES.md section 6), with Pillow only.

The design's Pillow twin of the screens is design/mockups/overseer/texture.py. This draws the same recipe with the same numbers,
as whole images instead of pixel by pixel, so a screen takes milliseconds:

    plateau x edge fade (x and y) x scan lines x bright spot x (1 + mottle + grain)

- The plateau is the variant's screen_plateau; a screen that is not live is the stale grey 18 % into black.
- The fade runs over 0.11 of the screen's height (in device px) to 0.05 of the plateau at the very edge (smoothstep).
- The bright spot lifts 6 % at (0.56, 0.36) of the screen, falling to nothing half a screen away. It is worked out on a grid of
  4 device px and smoothed between: it differs from the reference by under 0.1 of a level.
- The mottle is a grid of hashed values, a cell of 16 px at a screen 1040 px tall and at least 3 device px, smoothed (bicubic),
  sd 0.04 of the plateau.
- The grain is one device px of hashed noise, blurred 0.5 px, sd 0.05. The reference hashes every px of the screen; here a tile
  of 256 px is hashed once and laid over the screen, as the dashboard's stylesheet lays its 256 px tile.
- The scan lines: a dark band of 0.35 of the pitch, 18 % darker, every ``pitch`` device px (a fraction drawn as coverage).

Every value comes from an integer hash of (x, y, seed): no random module, no clock, the same picture on every run. ``fx`` off
(text_fx) leaves out the grain, the mottle and the scan lines; the fade and the bright spot stay (recipe T1). A screen is drawn
once per size, pitch, colour and option, then cached.
"""
from __future__ import annotations

import functools
import math

from PIL import Image, ImageFilter, ImageMath

from usage_monitor.render.engine import Color

SEED = 20261120
REF_H = 1040                    # the reference screen's height, for the mottle's cell
FADE = 0.11                     # the fade at the edges, a share of the screen's height
FLOOR = 0.05                    # the brightness at the very edge, a share of the plateau
LIGHT = (0.56, 0.36)            # the bright spot, as shares of the screen's width and height
LIFT = 0.06                     # how much brighter it is there
MOTTLE_SD, MOTTLE_CELL = 0.04, 16
GRAIN_SD, GRAIN_BLUR = 0.05, 0.5
SCAN_DARK, SCAN_DEPTH = 0.35, 0.18
STALE_DEPTH = 0.18              # a grey screen's plateau: the stale grey this much into black
TILE = 256
_SPOT_STEP = 4                  # device px between the points the bright spot is worked out at


def hash_u(x: int, y: int, seed: int) -> float:
    """An integer hash of (x, y, seed) to [0, 1): the same on every platform (texture.py's)."""
    h = ((x * 0x27D4EB2D) ^ (y * 0x165667B1) ^ (seed * 0x9E3779B9)) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x2C1B3C6D) & 0xFFFFFFFF
    h ^= h >> 12
    h = (h * 0x297A2D39) & 0xFFFFFFFF
    h ^= h >> 15
    return h / 4294967296.0


def stale_plateau(stale: Color) -> Color:
    """The plateau of a screen that is not live: the stale grey 18 % into black (37, 38, 38 for the five's grey)."""
    return (round(stale[0] * STALE_DEPTH), round(stale[1] * STALE_DEPTH), round(stale[2] * STALE_DEPTH), 255)


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def _edge(n: int, fade: float) -> list[float]:
    out = []
    for i in range(n):
        d = min(i + 0.5, n - i - 0.5)
        out.append(FLOOR + (1.0 - FLOOR) * _smooth(min(1.0, d / fade)))
    return out


def _scan(n: int, pitch: float) -> list[float]:
    """Each row's share of light under the scan lines: a row's darkness is the share of it a dark band covers."""
    out = []
    for y in range(n):
        a, b = float(y), y + 1.0
        first = int(a // pitch)
        covered = 0.0
        for k in (first, first + 1):
            s0 = k * pitch
            covered += max(0.0, min(b, s0 + SCAN_DARK * pitch) - max(a, s0))
        out.append(1.0 - SCAN_DEPTH * min(1.0, covered))
    return out


def _line(values: list[float], horizontal: bool) -> Image.Image:
    image = Image.new("F", (len(values), 1) if horizontal else (1, len(values)))
    image.putdata(values)
    return image


@functools.lru_cache(maxsize=4)
def _grain_tile() -> tuple[Image.Image, float]:
    """The grain's 256 px tile (hashed once), and what scales its blurred values to an sd of GRAIN_SD."""
    tile = Image.new("L", (TILE, TILE))
    tile.putdata([int(128 + (hash_u(x, y, SEED + 7) - 0.5) * math.sqrt(12) * 127.0) for y in range(TILE) for x in range(TILE)])
    blurred = tile.filter(ImageFilter.GaussianBlur(GRAIN_BLUR))
    values = [(v - 128.0) / 127.0 for v in blurred.getdata()]
    sd = math.sqrt(sum(v * v for v in values) / len(values)) or 1.0
    return tile, GRAIN_SD / sd


def _grain(width: int, height: int) -> Image.Image:
    tile, gain = _grain_tile()
    laid = Image.new("L", (width, height))
    for y in range(0, height, TILE):
        for x in range(0, width, TILE):
            laid.paste(tile, (x, y))
    laid = laid.filter(ImageFilter.GaussianBlur(GRAIN_BLUR))
    return laid.convert("F").point(lambda v: (v - 128.0) / 127.0 * gain)


def _mottle(width: int, height: int) -> Image.Image:
    """Hashed values on a grid, smoothed (bicubic): texture.py's coarse_field."""
    cell = max(3, int(round(MOTTLE_CELL * height / REF_H)))
    columns, rows = int(math.ceil(width / cell)) + 2, int(math.ceil(height / cell)) + 2
    small = Image.new("L", (columns, rows))
    small.putdata([int(hash_u(i, j, SEED + 11) * 255.99) for j in range(rows) for i in range(columns)])
    big = small.resize((columns * cell, rows * cell), Image.Resampling.BICUBIC)
    field = big.crop((cell, cell, cell + width, cell + height))   # the grid starts one cell in
    return field.convert("F").point(lambda v: (v - 127.5) / 73.6 * MOTTLE_SD)


def _spot(width: int, height: int) -> Image.Image:
    """The bright spot's lift, as a factor: worked out every few px and smoothed between (it is a gentle cone)."""
    step = _SPOT_STEP
    columns, rows = width // step + 2, height // step + 2
    grid = Image.new("F", (columns, rows))
    lx, ly = LIGHT
    grid.putdata([1.0 + LIFT * max(0.0, 1.0 - 2.0 * math.hypot((min(i * step, width - 1) + 0.5) / width - lx,
                                                                  (min(j * step, height - 1) + 0.5) / height - ly))
                  for j in range(rows) for i in range(columns)])
    lead = 0.5 - 0.5 / step                                     # so px i * step lands on the centre of grid point i
    return grid.resize((width, height), Image.Resampling.BILINEAR, box=(lead, lead, lead + width / step, lead + height / step))


@functools.lru_cache(maxsize=48)
def _light(width: int, height: int, fade: float, pitch: float, fx: bool) -> Image.Image:
    """The share of the plateau each px shows: everything but the colour. The same for every variant."""
    across = _line(_edge(width, fade), True).resize((width, height), Image.Resampling.NEAREST)
    down_values = _edge(height, fade)
    if fx:
        down_values = [a * b for a, b in zip(down_values, _scan(height, pitch))]
    down = _line(down_values, False).resize((width, height), Image.Resampling.NEAREST)
    spot = _spot(width, height)
    if not fx:
        return ImageMath.lambda_eval(lambda a: a["x"] * a["y"] * a["s"], x=across, y=down, s=spot)
    return ImageMath.lambda_eval(lambda a: a["x"] * a["y"] * a["s"] * (a["m"] + a["g"] + 1.0), x=across, y=down, s=spot,
                                 m=_mottle(width, height), g=_grain(width, height))


@functools.lru_cache(maxsize=48)
def screen(width: int, height: int, fade: float, pitch: float, plateau: Color, fx: bool = True) -> Image.Image:
    """A screen of ``width`` x ``height`` device px (RGBA, opaque), its fade ``fade`` device px wide (0.11 of the screen's own
    height), its scan lines every ``pitch`` device px, in ``plateau``. Shared and cached: never draw on it."""
    light = _light(int(width), int(height), max(2.0, float(fade)), float(pitch), bool(fx))
    channels = [ImageMath.lambda_eval(lambda a, c=c: a["f"] * c + 0.5, f=light).convert("L") for c in plateau[:3]]
    return Image.merge("RGB", channels).convert("RGBA")


__all__ = ["SEED", "hash_u", "screen", "stale_plateau"]

"""Overseer's weathered instrument case: the metal of the desktop surfaces, with Pillow only.

    widget_frame(300, height, scale)          the floating widget: two screens, a printed label, two screws, a lamp
    hover_frame(300, height, scale)           the hover card: one screen, a printed label, two screws, a lamp
    strip_frame(width, bar_height, scale)     the taskbar strip: one screen and a lamp, in an image as tall as the taskbar

The approved frame (design/mockups/overseer/frame/desktop/frame.py), ported as it is: the same parts, laid the same way, so the
skin draws the case Chris approved on 2026-12-17. What changed in the port: the parts are read from parts/ beside this file (the
app's resource folder when frozen), the two lists of parts.json the desktop needs are here (WIDGET, STRIP_PLATES), and
print_label takes where its wear starts.

Sizes are logical px; scale is 1.0, 1.25, 1.5, 2.0 and so on. Each call returns a Frame: the metal as one RGBA image with its
screens cut out, and the places of everything that belongs on it, in device px. The metal is one grey for all five colours, so no
call takes a colour, and a Frame is cached by size and scale alone and shared: never draw on Frame.image.

How the skin uses it (DESIGN_NOTES.md 3.2):
    1. a new RGBA image of frame.size
    2. each screen: a plain textured rectangle over frame.screens[name], 1 px bigger on every side (the round corners are the
       metal's, not the screen's)
    3. alpha_composite(frame.image)
    4. the lamp in frame.lamp, what each screen shows, and the label with print_label()

The parts are drawn at 200 %. A frame is put together at 200 % and scaled once, so there are no joins to go wrong at 125 or
150 %. The screens and the outline are cut afterwards in whole device px. The greys here are the metal's own, measured on the
photographs; the theme's chrome tokens name the same ones (INSIDE is chrome.inside, INK chrome.print).

Below 150 % the strip's metal is 3 or 4 device px, too thin for photographs, so it is drawn here (see _drawn_strip).
"""
from __future__ import annotations

import functools
import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter
from PIL import WebPImagePlugin  # noqa: F401  (registered here, or the first Image.open() loads every plugin: about 90 ms)

from usage_monitor.paths import resource_dir

BASE = 2                                    # device px per logical px in the parts
LANCZOS = Image.Resampling.LANCZOS
CLEAR = (0, 0, 0, 0)

Color = tuple[int, int, int]

INSIDE: Color = (10, 9, 8)                  # the dark inside of a screen's rim (chrome.inside)
INK: Color = (239, 239, 235)                # the printed label (chrome.print)
WIDGET_W = HOVER_W = 300
WIDGET_MIN_H, HOVER_MIN_H = 188, 112
CASE_RADIUS = 14.0
SCREEN_RADIUS = 6.0

# From design/mockups/overseer/frame/parts.json: how the widget's parts go together, and the strip's plates by height.
WIDGET: Mapping[str, Any] = MappingProxyType({
    "head": "widget-head", "foot": "widget-foot", "left": "widget-left", "right": "widget-right",
    "chains": {
        "left": {"from": 58, "until": 73, "pieces": ["widget-loss-left-a", "widget-loss-left-b"], "gaps": [0, 26, 60]},
        "right": {"from": 64, "until": 73, "pieces": ["widget-loss-right-a"], "gaps": [0, 90]},
    },
})
STRIP_PLATES: Mapping[str, Mapping[str, str]] = MappingProxyType({
    str(height): {"left": f"strip-{height}-left", "mid": f"strip-{height}-mid", "right": f"strip-{height}-right"}
    for height in (32, 30, 27, 25)
})


def parts_dir() -> Path:
    """The folder of the case's parts: beside this module in the repository, and at the same place in the bundle."""
    return resource_dir() / "usage_monitor" / "render" / "skins" / "overseer" / "parts"


# ---- what a call returns ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Box:
    """A place in device px: left and top inside, right and bottom outside, like Image.crop()."""
    x0: int
    y0: int
    x1: int
    y1: int
    radius: float = 0.0

    @property
    def xy(self) -> tuple[int, int, int, int]:
        return self.x0, self.y0, self.x1, self.y1

    @property
    def size(self) -> tuple[int, int]:
        return self.x1 - self.x0, self.y1 - self.y0


@dataclass(frozen=True, slots=True, eq=False)
class Frame:
    """The metal of one surface. ``image`` is shared by every caller: lay it over the screens, never draw on it."""
    image: Image.Image
    scale: float
    screens: Mapping[str, Box]
    lamp: Box                               # the dark hole for the lamp; the lit disc is 1 logical px smaller on every side
    screws: tuple[Box, ...] = ()
    label: Box | None = None                # the room for the printed label, from its first letter; centre it in the height

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size


# ---- the three surfaces ------------------------------------------------------------------------------------------------------
def widget_frame(width: int, height: int, scale: float = 1.0, *, label_width: float = 98.0) -> Frame:
    """The floating widget. ``label_width`` is the printed label's own width in logical px: a label longer than the approved one
    (another language) gets bare metal behind it, the gouge and the rust run there are left out."""
    _check("the widget", width, WIDGET_W, height, WIDGET_MIN_H)
    return _widget(int(height), float(scale), min(148, int(label_width + .999)) if label_width > 103 else 0)


def hover_frame(width: int, height: int, scale: float = 1.0) -> Frame:
    """The hover card: the widget's smaller brother, with the rail on top."""
    _check("the hover card", width, HOVER_W, height, HOVER_MIN_H)
    return _hover(int(height), float(scale))


def strip_frame(width: float, height: int, scale: float = 1.0) -> Frame:
    """The taskbar strip. ``width`` is the plate's width, ``height`` the taskbar's: the plate stands in the middle of it."""
    if width < 60:
        raise ValueError(f"the strip is at least 60 px wide, not {width}")
    return _strip(float(width), int(height), float(scale))


def _check(what: str, width: int, fixed: int, height: int, least: int) -> None:
    if width != fixed:
        raise ValueError(f"{what} is {fixed} px wide, not {width}")
    if height < least:
        raise ValueError(f"{what} is at least {least} px high, not {height}")


def print_label(image: Image.Image, frame: Frame, mask: Image.Image, at: tuple[int, int], ink: Color = INK,
                faded: tuple[int, int] | None = None, wear_at: tuple[int, int] = (0, 0)) -> None:
    """Prints a label on the metal. ``mask`` (L) is the drawn text, ``at`` its top left corner in ``image``. The ink is a little
    worn, always 0.89 or more. ``faded`` = the left and right end of one letter in the mask that has lost more of it. ``wear_at``:
    where in the wear the label's corner lies, in device px (the hover card's label takes another part of it)."""
    wear = _print_wear(frame.scale)
    x, y = wear_at
    worn = ImageChops.multiply(mask, wear.crop((x, y, x + mask.width, y + mask.height)))
    if faded is not None:
        left, right = faded
        worn.paste(worn.crop((left, 0, right, worn.height)).point([v * 84 // 100 for v in range(256)]), (left, 0))
    layer = Image.new("RGBA", mask.size, (*ink, 0))
    layer.putalpha(worn)
    image.alpha_composite(layer, at)


# ---- laying parts ----------------------------------------------------------------------------------------------------------
def _px(value: float, scale: float) -> int:
    return int(value * scale + .5)


@functools.lru_cache(maxsize=48)
def _part(name: str) -> Image.Image:
    path = parts_dir() / f"{name}.webp"
    if not path.is_file():
        raise FileNotFoundError(f"no part {name}.webp")
    with Image.open(path) as image:
        return image.convert("RGBA")


def _lay(image: Image.Image, part: Image.Image, x: int, y: int) -> None:
    """A part on the sheet, cut at the sheet's edges. Places here are px at 200%."""
    left, top = max(0, -x), max(0, -y)
    right, bottom = min(part.width, image.width - x), min(part.height, image.height - y)
    if right > left and bottom > top:
        whole = (left, top, right, bottom) == (0, 0, *part.size)
        image.alpha_composite(part if whole else part.crop((left, top, right, bottom)), (x + left, y + top))


def _run(image: Image.Image, part: Image.Image, x0: int, y0: int, x1: int, y1: int) -> None:
    """A repeating part over a box, its first tile at the box's top left corner."""
    for y in range(y0, y1, part.height):
        for x in range(x0, x1, part.width):
            size = min(part.width, x1 - x), min(part.height, y1 - y)
            _lay(image, part if size == part.size else part.crop((0, 0, *size)), x, y)


def _chain(image: Image.Image, chain: Mapping[str, Any], x: int, height: int) -> None:
    """The big losses along a side: gap, piece, gap, piece ... from a fixed start, until one does not fit (parts.json, rules)."""
    at, index, gaps, pieces = chain["from"], 0, chain["gaps"], chain["pieces"]
    while True:
        at += gaps[index % len(gaps)]
        part = _part(pieces[index % len(pieces)])
        if at + part.height / BASE > height - chain["until"]:
            return
        _lay(image, part, x, int(at * BASE))
        at += part.height / BASE
        index += 1


def _sheet(width: int, height: int) -> Image.Image:
    image = Image.new("RGBA", (width * BASE, height * BASE), (*INSIDE, 255))
    _run(image, _part("plate-desk"), 0, 0, *image.size)
    return image


# ---- cutting ----------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=64)
def _rounded(width: int, height: int, radius: float) -> Image.Image:
    """Coverage of a rounded box. Only the corner is drawn large: the sides are whole px."""
    mask = Image.new("L", (max(1, width), max(1, height)), 255)
    radius = min(radius, width / 2, height / 2)
    side = int(radius + .999)
    if side < 1:
        return mask
    corner = Image.new("L", (side * 8, side * 8), 0)
    ImageDraw.Draw(corner).ellipse((0, 0, radius * 16 - 1, radius * 16 - 1), fill=255)
    if side * 8 > radius * 8:                                         # beyond the curve the box is full
        ImageDraw.Draw(corner).rectangle((int(radius * 8), 0, side * 8, side * 8), fill=255)
        ImageDraw.Draw(corner).rectangle((0, int(radius * 8), side * 8, side * 8), fill=255)
    corner = corner.reduce(8)
    flip, turn = Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.FLIP_TOP_BOTTOM
    for tile, x, y in ((corner, 0, 0), (corner.transpose(flip), width - side, 0), (corner.transpose(turn), 0, height - side),
                       (corner.transpose(flip).transpose(turn), width - side, height - side)):
        mask.paste(tile, (x, y))
    return mask


def rounded(width: int, height: int, radius: float) -> Image.Image:
    """The coverage of a rounded box in whole device px, as the case cuts its holes: what a screen's contents are clipped to.
    Shared: never draw on it."""
    return _rounded(int(width), int(height), float(radius))


def _soft(size: tuple[int, int], draw: Callable[[ImageDraw.ImageDraw], None]) -> Image.Image:
    """A small shape with soft edges: drawn 8 times as large."""
    mask = Image.new("L", (size[0] * 8, size[1] * 8), 0)
    draw(ImageDraw.Draw(mask))
    return mask.reduce(8)


def _cut(image: Image.Image, radius: float, screens: Mapping[str, Box]) -> None:
    """The outline and the screens, in whole device px with soft corners. The colour goes on under the cut, so a corner has no
    dark or light fringe on any background."""
    alpha = _rounded(*image.size, radius).copy()
    for box in screens.values():
        hole = _rounded(*box.size, box.radius)
        image.paste((*INSIDE, 255), box.xy, hole)
        alpha.paste(0, box.xy, hole)
    image.putalpha(alpha)


def _scaled(sheet: Image.Image, width: int, height: int, scale: float) -> Image.Image:
    """The sheet at its device size. Small sizes are sharpened a little, as a careful export does."""
    if sheet.size != (width, height):
        sheet = sheet.convert("RGB").resize((width, height), LANCZOS)
        if scale <= 1.25:
            sheet = sheet.filter(ImageFilter.UnsharpMask(.7, 35, 0))
    return sheet.convert("RGBA")


SCREW_LEAN = {"\\": (.76, .64), "/": (-.59, .81)}                      # which way a slot runs; no two screws alike
SCREW_DRAWN = 1.5                                                     # up to this scale the screws are drawn again


def _small_screw(image: Image.Image, box: Box, lean: str, scale: float) -> None:
    """At 100, 125 and 150% a screw is 5 to 8 px: scaled down, its slot is a smudge or takes half the head. So it is drawn again,
    over the same spot: a dark seat, a bright head lit from the top left, a slot of one px or a little more."""
    side = box.size[0] + 4
    at, mid, r = (box.x0 - 2, box.y0 - 2), side / 2, box.size[0] / 2
    size, (dx, dy) = (side, side), SCREW_LEAN[lean]

    def disc(radius: float, off: float = 0.0) -> Callable[[ImageDraw.ImageDraw], None]:
        return lambda d: d.ellipse([(mid + off + v * radius) * 8 for v in (-1, -1, 1, 1)], fill=255)

    def slot(d: ImageDraw.ImageDraw) -> None:
        d.line([((mid + dx * k * r) * 8, (mid + dy * k * r) * 8) for k in (-1.1, 1.1)], fill=255, width=max(9, int(8 * scale)))
    image.paste(SEAT, at, _soft(size, disc(r + .9)))
    image.paste(STEEL_DIM, at, _soft(size, disc(r)))
    image.paste(BARE, at, ImageChops.darker(_soft(size, disc(r * .8, -.45)), _soft(size, disc(r))))
    image.paste(SEAT, at, _soft(size, slot))


# ---- the widget ----------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=8)
def _widget(height: int, scale: float, long_label: int) -> Frame:
    spec = WIDGET
    sheet, b = _sheet(WIDGET_W, height), BASE
    _run(sheet, _part(spec["left"]), 0, 68 * b, 12 * b, (height - 112) * b)
    _run(sheet, _part(spec["right"]), 288 * b, 68 * b, 300 * b, (height - 112) * b)
    for name, x in (("side-left", 0), ("side-right", 288 * b)):       # the upper part of the sides, as on the approved picture
        part = _part(name)
        _run(sheet, part, x, 64 * b, x + part.width, min(64 * b + part.height, (height - 112) * b))
    head = _part(spec["head"])
    _lay(sheet, _without_marks(head, long_label) if long_label else head, 0, 0)
    if not long_label:
        _lay(sheet, _part("widget-hair"), 80 * b, 30 * b)
    _lay(sheet, _part(spec["foot"]), 0, (height - 120) * b)
    for side, x in (("left", 0), ("right", 288 * b)):
        _chain(sheet, spec["chains"][side], x, height)
    w, h = _px(WIDGET_W, scale), _px(height, scale)

    def up(value: float) -> int:                                      # a place measured from the bottom
        return h - _px(value, scale)

    r = SCREEN_RADIUS * scale
    screens = {"peak": Box(_px(172, scale), _px(9.5, scale), _px(288, scale), _px(39.5, scale), r),
               "main": Box(_px(10, scale), _px(55, scale), _px(290, scale), up(27), r)}
    image = _scaled(sheet, w, h, scale)
    side = _px(5, scale)
    screws = tuple(Box(_px(x, scale), up(15.5), _px(x, scale) + side, up(15.5) + side, side / 2) for x in (11, 284))
    if scale <= SCREW_DRAWN:
        for box, lean in zip(screws, "\\/"):
            _small_screw(image, box, lean, scale)
    _cut(image, CASE_RADIUS * scale, screens)
    lamp = Box(_px(146, scale), up(17), _px(154, scale), up(9), 4 * scale)
    label = Box(_px(9, scale), _px(17.5, scale), _px(9 + (long_label or 103), scale), _px(34.5, scale))
    return Frame(image, scale, MappingProxyType(screens), lamp, screws, label)


def _without_marks(head: Image.Image, label: int) -> Image.Image:
    """The head with a clean place behind a longer label: the part is faded away there, down to the bare plate."""
    b = BASE
    keep = Image.new("L", head.size, 255)
    ImageDraw.Draw(keep).rectangle((104 * b, 14 * b, min(161, 9 + label + 8) * b, 36 * b), fill=0)
    keep = keep.filter(ImageFilter.GaussianBlur(1.5 * b))
    out = head.copy()
    out.putalpha(ImageChops.multiply(head.getchannel("A"), keep))
    return out


# ---- the hover card ------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=6)
def _hover(height: int, scale: float) -> Frame:
    sheet, b = _sheet(HOVER_W, height), BASE
    _run(sheet, _part("widget-left"), 0, 52 * b, 12 * b, (height - 52) * b)
    _run(sheet, _part("widget-right"), 288 * b, 52 * b, 300 * b, (height - 52) * b)
    _lay(sheet, _part("hover-head"), 0, 0)
    _lay(sheet, _part("hover-foot"), 0, (height - 60) * b)
    w, h = _px(HOVER_W, scale), _px(height, scale)
    screens = {"main": Box(_px(10, scale), _px(29, scale), _px(290, scale), h - _px(11, scale), SCREEN_RADIUS * scale)}
    image = _scaled(sheet, w, h, scale)
    side, top = _px(5, scale), _px(10.5, scale)
    screws = tuple(Box(_px(x, scale), top, _px(x, scale) + side, top + side, side / 2) for x in (11, 284))
    if scale <= SCREW_DRAWN:
        for box, lean in zip(screws, "/\\"):
            _small_screw(image, box, lean, scale)
    _cut(image, CASE_RADIUS * scale, screens)
    lamp = Box(_px(264, scale), _px(9, scale), _px(272, scale), _px(17, scale), 4 * scale)
    label = Box(_px(24, scale), _px(6.5, scale), _px(186, scale), _px(19.5, scale))
    return Frame(image, scale, MappingProxyType(screens), lamp, screws, label)


# ---- the taskbar strip ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class _Plate:
    """One plate height: corner radius, the screen's insets (left, right, top and bottom) and radius, the lamp from the right."""
    height: int
    radius: float
    left: float
    right: float
    edge: float
    screen_radius: float
    lamp: float


def _plate_for(bar: int) -> _Plate:
    """The plate for a taskbar height. Below 30 px the plate only gets lower: a skin had better draw at a smaller scale there."""
    if bar >= 36:
        return _Plate(32 if bar >= 40 else 30, 8, 9, 23, 3, 6, 10)
    if bar >= 32:
        return _Plate(27, 7, 7, 20, 3, 5, 9)
    return _Plate(max(18, min(25, bar - 5)), 6, 7, 20, 3, 4, 9)


SEAT: Color = (16, 14, 12)
STEEL_LIT: Color = (139, 137, 131)          # the rubbed edge where the light falls: 3.1 on a light taskbar, 4.7 on a dark one
STEEL_MID: Color = (124, 122, 117)
STEEL_DIM: Color = (110, 108, 104)          # and on the far sides: 4.7 and 3.1

GROOVE: Color = (27, 25, 23)
FACE: Color = (52, 51, 49)
MUD: Color = (84, 72, 54)
STAIN: Color = (36, 31, 27)
BARE: Color = (144, 142, 136)
CREST: Color = (160, 158, 150)
CORNER = ((14.5, -1), (14, 0), (10, 4), (8, 2.6), (3.6, 6.2), (3.6, 8), (0, 11))              # from the right, from the top


@functools.lru_cache(maxsize=24)
def _strip(width: float, bar: int, scale: float) -> Frame:
    plate = _plate_for(bar)
    w, h, full = _px(width, scale), _px(plate.height, scale), _px(bar, scale)
    edge = _px(plate.edge, scale)
    screen = Box(_px(plate.left, scale), edge, w - _px(plate.right, scale), h - edge, plate.screen_radius * scale)
    d = _px(8, scale)
    x, y = w - _px(plate.lamp, scale) - d // 2, (h - d + 1) // 2
    lamp = Box(x, y, x + d, y + d, d / 2)
    if scale >= 1.5 and str(plate.height) in STRIP_PLATES:              # 5 device px of metal or more: photographs
        image = _photo_strip(width, plate, w, h, scale)
    else:
        image = _drawn_strip(plate, w, h, scale, screen, lamp)
    _edge_line(image, plate.radius * scale, max(1, int(scale / 2)), scale)
    _cut(image, plate.radius * scale, {"main": screen})
    out, top = Image.new("RGBA", (w, max(full, h)), CLEAR), max(0, full - h) // 2
    out.paste(image, (0, top))
    down = functools.partial(_down, top)
    return Frame(out, scale, MappingProxyType({"main": down(screen)}), down(lamp))


def _down(dy: int, box: Box) -> Box:
    return Box(box.x0, box.y0 + dy, box.x1, box.y1 + dy, box.radius)


def _photo_strip(width: float, plate: _Plate, w: int, h: int, scale: float) -> Image.Image:
    names = STRIP_PLATES[str(plate.height)]
    left, mid, right = (_part(names[k]) for k in ("left", "mid", "right"))
    sheet = Image.new("RGBA", (int(width * BASE + .5), plate.height * BASE), (*INSIDE, 255))
    end = sheet.width - right.width
    _run(sheet, mid, left.width, 0, end, sheet.height)
    _lay(sheet, left, 0, 0)
    _lay(sheet, right, end, 0)
    return _scaled(sheet, w, h, scale)


def _rim(width: int, height: int, radius: float, thick: int, cut: bool = True) -> tuple[Image.Image, Image.Image]:
    """The outer ``thick`` px of a rounded box as two masks: the sides that face the light (top and left) and the far sides. The
    corners are half a px thicker, so that the line does not fade on a curve. ``cut`` = not beyond the outline."""
    ring = _rounded(width, height, radius).copy() if cut else Image.new("L", (width, height), 255)
    inner = _rounded(width - 2 * thick, height - 2 * thick, max(0.0, radius - thick) + 1.2)
    ring.paste(0, (thick, thick), inner)
    near, half = Image.new("L", ring.size, 0), min(width, height) / 2
    ImageDraw.Draw(near).polygon([(0, 0), (width, 0), (width - half, half), (half, height - half), (0, height)], fill=255)
    return ImageChops.darker(ring, near), ImageChops.darker(ring, ImageChops.invert(near))


@functools.lru_cache(maxsize=1)
def _grains() -> Image.Image:
    """Random greys, the same on every run: the seed of every uneven line on the strip."""
    g = random.Random(4127)
    return Image.frombytes("L", (256, 16), bytes(int(g.random() * 256) for _ in range(256 * 16)))


def _uneven(w: int, h: int, scale: float, cell: float, row: int, low: int, high: int) -> Image.Image:
    """Soft noise as a mask: black under ``low``, white over ``high``. It is fixed to the left end, and from the right cap on to
    the right end, so nothing moves when the words of the strip change its width."""
    unit, cap = cell * scale, min(w, _px(30, scale))
    grains = _grains().transform((256, 9), Image.Transform.AFFINE, (1, 0, 0, 0, 1, row))
    reach = min(250.0, w / unit)
    out = grains.resize((w, h), Image.Resampling.BICUBIC, box=(0, 0, reach, min(8.0, h / unit)))
    right = grains.resize((cap, h), Image.Resampling.BICUBIC, box=(0, 0, cap / unit, min(8.0, h / unit)))
    out.paste(right, (w - cap, 0))
    return out.point([max(0, min(255, (v - low) * 255 // (high - low))) for v in range(256)])


def _edge_line(image: Image.Image, radius: float, thick: int, scale: float) -> None:
    """The plate's own edge, rubbed to the steel. Both greys stand out 3:1 from a dark and from a light taskbar. The line is worn,
    not drawn: brighter here and duller there, in places it runs a little way into the paint. On the far sides, away from the
    light, about a quarter of it is still painted, in stretches of uneven length."""
    w, h = image.size
    lit, dim = _rim(w, h, radius, thick, cut=False)                   # the outline is cut later, through pure steel: no fringe
    spread = thick + max(1, _px(.5, scale))
    for wide, low in zip(_rim(w, h, radius, spread, cut=False), (138, 166)):    # uneven in width too: the paint is worn back
        image.paste(STEEL_MID, (0, 0), ImageChops.multiply(wide, _uneven(w, h, scale, 5, 0, low, low + 14)))
    dim = ImageChops.multiply(dim, _uneven(w, h, scale, 13, 2, 84, 122))
    image.paste(STEEL_DIM, (0, 0), dim)
    image.paste(STEEL_MID, (0, 0), ImageChops.multiply(dim, _uneven(w, h, scale, 9, 3, 130, 200)))
    image.paste(STEEL_MID, (0, 0), lit)
    image.paste(STEEL_LIT, (0, 0), ImageChops.multiply(lit, _uneven(w, h, scale, 7, 6, 80, 150)))


def _drawn_strip(plate: _Plate, w: int, h: int, scale: float, screen: Box, lamp: Box) -> Image.Image:
    """The strip where the metal is 3 or 4 device px. Every line is a whole number of device px. From the outside in: the rubbed
    edge (see _edge_line), the face of the collar, the dark rim, the screen. The caps show the real plate."""
    line = rim = max(1, _px(.75, scale))
    image = Image.new("RGB", (w, h), FACE)
    tile = _part("plate-desk").convert("RGB").resize((_px(300, scale), _px(256, scale)), LANCZOS)
    for x in range(0, w, tile.width):
        image.paste(tile, (x, 0))
    # the left cap is rubbed bright at the top and carries old mud in its lower corner
    cap = screen.x0 + _px(4, scale), h
    fall = Image.linear_gradient("L")                                 # black at the top, white at the bottom
    from_left = fall.transpose(Image.Transpose.ROTATE_90).transpose(Image.Transpose.FLIP_LEFT_RIGHT).resize(cap)
    top, bottom = ImageChops.invert(fall).resize(cap), fall.resize(cap)
    image.paste(BARE, (0, 0), ImageChops.multiply(ImageChops.multiply(from_left, top), _uneven(*cap, scale, 4, 1, 30, 170)))
    image.paste(MUD, (0, 0), ImageChops.multiply(from_left, bottom).point([min(235, max(0, v - 70) * 4) for v in range(256)]))
    # the right cap is stained darker towards the bottom, so the bare corner above stands out
    cap = w - screen.x1 - rim, h
    image.paste(STAIN, (w - cap[0], 0), fall.resize(cap).point([60 + v * 110 // 255 for v in range(256)]))
    box = [screen.x0, screen.y0, screen.x1, screen.y1]
    broken = _uneven(w, h, scale, 6, 5, 60, 175)

    def ring(grow: int, color: Color, side: str = "all", strength: float = 1.0) -> None:
        """A rounded box ``grow`` px bigger than the screen, filled; or only the px of its rim that face the light, or the others."""
        x0, y0, x1, y1 = box[0] - grow, box[1] - grow, box[2] + grow, box[3] + grow
        if side == "all":
            mask = _rounded(x1 - x0, y1 - y0, screen.radius + grow)
        else:                                                         # a rubbed line: knocked down in places
            mask = _rim(x1 - x0, y1 - y0, screen.radius + grow, line)[side == "dim"]
            mask = ImageChops.multiply(mask, broken.crop((x0, y0, x1, y1)))
        if strength < 1:
            mask = mask.point([int(v * strength) for v in range(256)])
        image.paste(color, (x0, y0), mask)

    metal = screen.y0 - line                                          # between the edge line and the screen
    ring(metal + 2 * line, GROOVE, strength=.5)                       # dirt in the corner between the collar and the plate
    ring(metal + line, GROOVE)
    ring(metal, FACE)
    ring(metal, STEEL_LIT, "lit", .5)
    ring(rim + line, STEEL_LIT, "dim", .8)                            # the inner bevel: its far sides face the light
    ring(rim, INSIDE)
    _bare_corner(image, scale)
    _lamp_ring(image, lamp, scale)
    return image.convert("RGBA")


def _bare_corner(image: Image.Image, scale: float) -> None:
    """The approved strip's one big loss: the paint is gone from the top right corner, along a broken line."""
    k, size = scale * 8, (_px(16, scale), _px(12, scale))
    x, y = image.width - size[0], 0

    def wedge(dx: float, dy: float) -> Callable[[ImageDraw.ImageDraw], None]:
        points = [(16 - a + dx, b + dy) for a, b in CORNER]
        return lambda d: d.polygon([(px * k, py * k) for px, py in (*points, (17, 12), (17, -1))], fill=255)
    image.paste(GROOVE, (x, y), _soft(size, wedge(-.5, .6)))
    image.paste(BARE, (x, y), _soft(size, wedge(0, 0)))
    image.paste(CREST, (x, y), _soft(size, wedge(2.2, -2.0)))


def _lamp_ring(image: Image.Image, lamp: Box, scale: float) -> None:
    """The ring round the lamp and its dark hole. The lamp itself is the skin's."""
    out, hole = _px(2.5, scale), max(1, _px(1, scale))
    side = lamp.size[0] + 2 * out
    x, y = lamp.x0 - out, lamp.y0 - out

    def disc(inset: float, dx: float = 0.0) -> Callable[[ImageDraw.ImageDraw], None]:
        return lambda d: d.ellipse((inset * 8 + dx, inset * 8 + dx, (side - inset) * 8 - 1 + dx, (side - inset) * 8 - 1 + dx), fill=255)
    size = (side, side)
    image.paste(GROOVE, (x, y), _soft(size, disc(0)))
    image.paste(STEEL_DIM, (x, y), _soft(size, disc(out - hole - max(1, _px(1, scale)))))
    image.paste((18, 16, 14), (x, y), _soft(size, disc(out - hole)))


@functools.lru_cache(maxsize=8)
def _print_wear(scale: float) -> Image.Image:
    mask = _part("print-wear").getchannel("A")
    return mask if scale == BASE else mask.resize((_px(512, scale), _px(64, scale)), LANCZOS)


__all__ = ["Box", "Frame", "HOVER_MIN_H", "INK", "INSIDE", "WIDGET_MIN_H", "hover_frame", "parts_dir", "print_label", "rounded",
           "strip_frame", "widget_frame"]

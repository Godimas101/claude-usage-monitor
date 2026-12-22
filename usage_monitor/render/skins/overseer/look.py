"""Overseer's look: the floating widget and the hover card, drawn by design/mockups/overseer/DESIGN_NOTES.md.

One look in five colours. Every surface is the same grey case (case.py) with screens set into it; only the screens change colour.
A surface is drawn in the recipe's order (3.2):

    1. each screen, a plain rectangle in its plateau with the texture (screen.py), 1 px under the metal on every side
    2. the metal (case.Frame.image)
    3. the lamp in its hole
    4. what each screen shows, clipped to its hole: drawn on a board of its own, then laid over the screens, at 0.75 while the
       link is not live (3.7) so the texture shows through
    5. the printed label, with the frame's wear

While the pointer is on the widget it is drawn again with its screens brighter (HOVER_RISE): the metal, the lamp and the label stay.

Numbers are logical px from the surface's top left corner, as the recipe gives them; a row's ``top`` is its own top. Every level
and upright edge lands on whole device px (common.Board); the words sit on the baselines Chromium gives the approved figures'
CSS line boxes (_baseline). Colours come from the variant's tokens alone (Palette, Tones).
"""
from __future__ import annotations

import functools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from PIL import Image, ImageChops, ImageDraw

from usage_monitor.render import engine
from usage_monitor.render.engine import Color, Point, parse_color
from usage_monitor.render.model import (
    LAMP_LIMITED,
    LAMP_LIVE,
    LAMP_OFFLINE,
    LAMP_PAUSED,
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
)
from usage_monitor.render.skins import RenderOptions, variant_faces
from usage_monitor.render.skins.overseer import case, screen
from usage_monitor.render.skins.overseer.words import Says
from usage_monitor.render.skins.starbase.common import DOT, NO_READING, Board, Figure, Palette, Reading, Type, halves

# ── Faces and type ────────────────────────────────────────────────────────────

# A Type's weight names the face too: IBM Plex Sans Condensed at its own weights, Azeret Mono (one variable file) at AZERET + its
# weight, so a board's faces are found by Type.weight as Starbase's are.
AZERET = 1000
P500, P600, P700 = 500, 600, 700
A500, A600 = AZERET + 500, AZERET + 600
FACE_ROLES: dict[int, tuple[str, int]] = {P500: ("body", 500), P600: ("body", 600), P700: ("body", 700),
                                          A500: ("mono", 500), A600: ("mono", 600)}

LABEL = Type(P600, 11, 0.08)            # a row's name
NUMBER = Type(A600, 20)                 # a row's percent; the sign at 12
SIGN = Type(A600, 12)
SECOND = Type(P500, 11)                 # the reset, the share and the hover card's pace line
PLATE = Type(P700, 11, 0.06)            # a severity's or a cap's word on its plate
PEAK = Type(P600, 11, 0.06)
KEY = Type(P600, 11, 0.06)              # the band's keys
VALUE = Type(P600, 11, 0.04)            # and their values
HOLD = Type(P700, 11, 0.04)             # the guard's hold on its plate
MESSAGE = Type(P600, 11, 0.05)
GUARD = Type(P600, 11, 0.04)            # the hover card's lines about the guard
GUARD_LEAD = Type(P700, 11, 0.04)
LEGEND = Type(P500, 11, 0.04)
PRINT_SIZE, PRINT_TRACKING = 13, 0.12   # the printed label: Plex 500 at 100 %, 600 from 125 %; 10 px on the hover card's rail
CARD_PRINT_SIZE = 10

_FACES: dict[tuple[str, str], dict[int, engine.Face]] = {}


def faces_of(theme: Any, variant: Any) -> dict[int, engine.Face]:
    """The two families at every weight the look sets, found once per variant."""
    key = (theme.id, variant.id)
    if key not in _FACES:
        _FACES[key] = variant_faces(theme, variant, FACE_ROLES)
    return _FACES[key]


@functools.lru_cache(maxsize=16)
def _metrics(face: engine.Face) -> tuple[float, float]:
    """(ascent, descent) of a face, in em, as its line box takes them."""
    font = engine.load_font(face.path, 1000, face.axes)
    ascent, descent = font.getmetrics()
    return ascent / 1000, descent / 1000


def _baseline(board: Board, top: float, line: float, type_: Type) -> float:
    """The baseline of a run set in a CSS line box ``line`` px tall from ``top``, as Chromium places it in the approved figures:
    the ascent and descent rounded to whole logical px, the half-leading split with the odd px below, the same at every scale."""
    ascent, descent = _metrics(board.faces[type_.weight])
    up, down = math.floor(ascent * type_.size + 0.5), math.floor(descent * type_.size + 0.5)
    return top + math.floor((line - up - down) / 2) + up


# ── Colours ───────────────────────────────────────────────────────────────────

def palette_of(theme: Any, variant: Any) -> Palette:
    """The variant's colours by name: its sixteen roles, its own tokens (plate_ink, screen_plateau ...) and the case's greys
    (chrome: print, bezel, frame_hi ...), the same in every variant."""
    extras = getattr(theme, "extras", None) or {}
    tokens = {**(extras.get("chrome") or {}), **(extras.get("variant_tokens") or {}).get(variant.id, {}),
              **(getattr(variant, "extras", None) or {}), **variant.colors}
    return Palette({name: parse_color(value) for name, value in tokens.items() if isinstance(value, str) and value.startswith("#")},
                   variant.id)


@dataclass(frozen=True, slots=True)
class Tones:
    """The colours on a screen. While the link is not live every role takes the stale grey (3.4): its border_dim the grey 55 %
    into black, its track 12 %; the ink on a lit plate stays the variant's."""
    text: Color
    text_bright: Color
    text_dim: Color
    accent: Color
    ok: Color
    warn: Color
    alert: Color
    border: Color
    border_dim: Color
    track: Color
    plate_ink: Color

    @classmethod
    def of(cls, pal: Palette, old: bool, hover: float = 0.0) -> Tones:
        """``hover``: how far the pointer's response has gone (HOVER_STEPS); a live screen's text is that far up its step."""
        if not old:
            text_dim, text, text_bright = _text_step(pal, hover)
            return cls(text, text_bright, text_dim, pal.accent, pal.ok, pal.warn, pal.alert, pal.border, pal.border_dim, pal.track,
                       pal.plate_ink)
        grey = pal.stale
        return cls(grey, grey, grey, grey, grey, grey, grey, grey, _into_black(grey, 0.55), _into_black(grey, 0.12), pal.plate_ink)

    def level(self, level: str) -> Color:
        """A severity's colour on a bar or a plate: accent, warn or alert."""
        return {SEVERITY_WARNING: self.warn, SEVERITY_CRITICAL: self.alert}.get(level, self.accent)


def _into_black(color: Color, part: float) -> Color:
    return (math.floor(color[0] * part + 0.5), math.floor(color[1] * part + 0.5), math.floor(color[2] * part + 0.5), 255)


def _toward(color: Color, other: Color, part: float) -> Color:
    """``color`` moved ``part`` of the way to ``other``, channel by channel."""
    return tuple(math.floor(a + (b - a) * part + 0.5) for a, b in zip(color[:3], other[:3])) + (255,)  # type: ignore[return-value]


FADE = 0.75                     # what is on a screen that is not live is laid over it at this opacity (3.7)
HELD = 0.5                      # a live or paused lamp while the guard holds (3.8)
LAMP_TONE = {SEVERITY_WARNING: "warn", SEVERITY_CRITICAL: "alert"}

# The pointer on the widget (the style guide, 7): the screens brighten, the metal does not. Each screen's plateau rises 10 %
# (its colour times 1.1, the texture with it), and its words one step: a live screen's text_dim, text and text_bright each move
# to the next brighter colour of that ladder (text_dim to text, or to text_bright where the two are one colour; text to
# text_bright; text_bright stays), and the words of a screen that is not live, laid at FADE, are laid whole. HOVER_STEPS are how
# far each frame has gone, HOVER_STEP_MS apart: two frames over 120 ms, the last held while the pointer stays. Every word keeps
# 4.5:1 on its screen's risen brightest point (test_skin_overseer.py).
HOVER_RISE = 0.10
HOVER_STEPS = (0.5, 1.0)
HOVER_STEP_MS = 60


def _text_step(pal: Palette, hover: float) -> tuple[Color, Color, Color]:
    """text_dim, text and text_bright, each ``hover`` of the way to the next brighter colour of that ladder (HOVER_RISE's note)."""
    ladder = (pal.text_dim, pal.text, pal.text_bright)
    if not hover:
        return ladder
    up = [next((higher for higher in ladder[index + 1:] if higher[:3] != tone[:3]), tone) for index, tone in enumerate(ladder)]
    return _toward(ladder[0], up[0], hover), _toward(ladder[1], up[1], hover), _toward(ladder[2], up[2], hover)


def risen(plateau: Color, hover: float) -> Color:
    """A screen's plateau ``hover`` of the way up its rise (HOVER_RISE)."""
    lift = 1 + HOVER_RISE * hover
    return tuple(min(255, math.floor(v * lift + 0.5)) for v in plateau[:3]) + (255,)  # type: ignore[return-value]


def fade_of(old: bool, hover: float) -> float:
    """The opacity a screen's contents are laid at: FADE while the link is not live, rising to whole with the pointer's
    response; whole while it is."""
    return FADE + (1 - FADE) * hover if old else 1.0


# ── The Ask ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Ask:
    """One picture to draw: what it says, in which colours and letters, at which scale, with which options."""
    says: Says
    pal: Palette
    faces: Mapping[int, engine.Face]
    scale: float
    opts: RenderOptions = RenderOptions()
    hover: float = 0.0                  # how far the pointer's response has gone: 0 none, 1 all of it (HOVER_STEPS)

    def board(self, width: float, height: float) -> Board:
        return Board(width, height, self.scale, self.faces)


# ── Sizes (DESIGN_NOTES.md 2, 8, 9) ───────────────────────────────────────────

WIDTH = 300
WIDGET_BASE, WIDGET_ROW = 126, 45
CARD_BASE, CARD_ROW = 100, 59
MAIN_TOP, CARD_TOP = 55, 29             # the main screen's top
MAIN_FOOT, CARD_FOOT = 27, 11           # metal under it
LEFT, RIGHT = 16, 284                   # the main screen's text, inside its 6 px padding
TEXT_W = RIGHT - LEFT                   # 268
PAD_TOP = 4
MSG_LINE, MSG_GAP, MSG_PAD, BRACKET = 16, 4, 6, 2
GUARD_LINE, GUARD_GAP = 14, 4
LEGEND_H, LEGEND_GAP = 12, 4
BAND_H, BAND_IN, BAND_LIFT, BAND_RADIUS = 31, 6, 5, 5
GAP = 8                                 # between a row's label or plate line and its percent
MESSAGE_ROOM = TEXT_W - 2 * (BRACKET + MSG_PAD)     # 252
# The guard's HOLD plate in the band's GUARD cell (overseer.css .w-guard.is-holding: margin-left -4px, padding 0 4px): it takes
# HOLD_PAD of the cell's left padding and ends at the cell's content edge, so the plate has the cell's 76 and 4, HOLD_ROOM (3.11's
# 79.7, which is Pillow's 75.7 and 4; the approved figures lay the cell out at 76), and its words that less its own padding, 72.
HOLD_PAD = 4
HOLD_ROOM = (TEXT_W - 2 - 38) / 3 + HOLD_PAD       # 80


def message_lines(says: Says, ruler: Board) -> tuple[str, ...]:
    """The bracketed message as it is set: one line, or two broken after its dot when one does not hold it (3.11). Empty for
    none."""
    message = says.view.message
    if not message:
        return ()
    if ruler.fits(message, MESSAGE, MESSAGE_ROOM):
        return (message,)
    parts = halves(message)
    if parts is None:
        return (message,)
    first, second = parts
    if message.partition(DOT)[1]:
        first += DOT.rstrip()           # the dot ends the first line, as the approved figures break it
    return first, second


def _message_height(lines: Sequence[str]) -> int:
    return MSG_LINE * len(lines) + MSG_GAP if lines else 0


def guard_lines(says: Says, ruler: Board) -> list[tuple[str, str]]:
    """The hover card's lines about the guard, as (the lead, the rest) each: the caps while armed, on one line if it holds them;
    the limits over their caps and the resume time while holding. Lines break between facts, the lead on the first."""
    view = says.view
    if not view.guard_lead:
        return []
    if view.holding:
        facts = [engine.glue(text) + ("," if index < len(view.guard_over) - 1 else ".") for index, text in enumerate(view.guard_over)]
        if view.guard_resumes:
            facts.append(engine.glue(view.guard_resumes[0]) + ".")
    else:
        caps = view.guard_caps
        facts = [engine.glue(text) + (engine.glue(DOT.rstrip()) if index < len(caps) - 1 else "") for index, text in enumerate(caps)]
    lead = view.guard_lead
    first = TEXT_W - ruler.width_of(lead, GUARD_LEAD) - ruler.width_of(" ", GUARD)
    lines = engine.wrap_words(" ".join(facts), lambda text: ruler.width_of(text, GUARD), TEXT_W, first)
    out = [(lead, lines[0] if lines else "")] + [("", line) for line in lines[1:]]
    return out


def widget_size(says: Says) -> tuple[float, float]:
    ruler = says.ruler
    assert ruler is not None
    return WIDTH, WIDGET_BASE + WIDGET_ROW * len(says.view.rows) + _message_height(message_lines(says, ruler))


def card_size(says: Says) -> tuple[float, float]:
    ruler = says.ruler
    assert ruler is not None
    guard = guard_lines(says, ruler)
    return WIDTH, (CARD_BASE + CARD_ROW * len(says.view.rows) + _message_height(message_lines(says, ruler))
                   + (GUARD_GAP + GUARD_LINE * len(guard) if guard else 0))


# ── The marks (design/mockups/overseer/marks.py) ──────────────────────────────

# The thumb: our own, in a 24-unit box: a cuff, and 1.5 units from it a fist whose thumb rises above the knuckles (7).
THUMB = (
    ((1.5, 12), (6, 12), (6, 22.5), (1.5, 22.5)),
    ((7.5, 12), (10.5, 3), (12, 1.5), (14.25, 1.5), (15.75, 3), (15, 10.5), (21, 10.5), (22.5, 12), (22.5, 21), (21, 22.5),
     (9, 22.5), (7.5, 21)),
)


def _at(cx: float, cy: float, r: float, deg: float) -> Point:
    """A point ``r`` from the centre at ``deg``: 0 straight up, clockwise, y down."""
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


@functools.lru_cache(maxsize=4)
def trefoil(cx: float = 12, cy: float = 12, r: float = 11.5) -> tuple[tuple[Point, ...], ...]:
    """The radiation trefoil: a disc of 0.2 R and three 60° blades from 0.5 R to R, one pointing down (7)."""
    shapes = [tuple(_at(cx, cy, 0.2 * r, 360 * k / 48) for k in range(48))]
    for centre in (180, 60, -60):
        outer = [_at(cx, cy, r, centre - 30 + 60 * k / 24) for k in range(25)]
        inner = [_at(cx, cy, 0.5 * r, centre + 30 - 60 * k / 24) for k in range(25)]
        shapes.append(tuple(outer + inner))
    return tuple(shapes)


def _placed(shapes: Sequence[Sequence[Point]], x: float, y: float, size: float, unit: float = 24) -> list[list[Point]]:
    s = size / unit
    return [[(x + px * s, y + py * s) for px, py in shape] for shape in shapes]


# The thumb beside LIVE (7; Chris, 2026-12-21): its 16 px box (14 px of ink, 1 px in from each side) centred in the room the words
# leave in their cell, from the wider word's end to the cell's right edge, and in the band's height. It needs its ink and
# THUMB_GAP at each side, the cell's own padding; with less room it goes (3.11).
THUMB_SIZE, THUMB_INK, THUMB_GAP = 16, 14, 6


def thumb_at(end: float, edge: float, top: float, foot: float) -> Point | None:
    """The thumb's box (left, top) in logical px: its middle on the middle of the room from the words' ``end`` to the cell's right
    ``edge``, and of ``top`` to ``foot``, then on whole logical px, half up, as Chromium paints the approved figures (so at most
    0.5 px from the middle, and in the same place at every scale). None when the room is under its ink and THUMB_GAP at each
    side: the thumb goes."""
    if edge - end < THUMB_INK + 2 * THUMB_GAP - 1e-6:
        return None
    return (math.floor((end + edge - THUMB_SIZE) / 2 + 0.5 + 1e-6), math.floor((top + foot - THUMB_SIZE) / 2 + 0.5 + 1e-6))


# ── The needle gauge (7) ──────────────────────────────────────────────────────

GAUGE_BOX = (64, 50)                    # its drawing's units; the widget draws it 34 x 24 at (178, 13)
GAUGE_CENTRE, GAUGE_R = (32, 28), 23


def _angle(percent: float) -> float:
    return -135 + 270 * max(0.0, min(100.0, percent)) / 100


def _arc(a0: float, a1: float, r: float, width: float, steps: int = 48) -> list[Point]:
    cx, cy = GAUGE_CENTRE
    n = max(2, math.ceil(steps * (a1 - a0) / 270))
    outer = [_at(cx, cy, r + width / 2, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    inner = [_at(cx, cy, r - width / 2, a1 - (a1 - a0) * i / n) for i in range(n + 1)]
    return outer + inner


def _stroke(p0: Point, p1: Point, width: float) -> list[Point]:
    """A straight line with butt ends, as a shape."""
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0) or 1.0
    nx, ny = -(y1 - y0) / length * width / 2, (x1 - x0) / length * width / 2
    return [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]


def gauge(board: Board, x: float, y: float, width: float, height: float, tones: Tones, value: float | None, ghost: bool,
          pal: Palette) -> None:
    """The needle gauge in a box (scaled to fit and centred, as an SVG's viewBox is): the track arc, the warning and critical
    arcs, the faint trefoil when critical, the ticks, the needle and its hub. No reading, no needle."""
    s = min(width / GAUGE_BOX[0], height / GAUGE_BOX[1])
    ox, oy = x + (width - GAUGE_BOX[0] * s) / 2, y + (height - GAUGE_BOX[1] * s) / 2

    def put(shape: Sequence[Point]) -> list[Point]:
        return [(ox + px * s, oy + py * s) for px, py in shape]
    cx, cy = GAUGE_CENTRE
    board.polygon(put(_arc(-135, 135, GAUGE_R, 3)), tones.border_dim)
    board.polygon(put(_arc(_angle(70), _angle(90), GAUGE_R, 3)), tones.warn)
    board.polygon(put(_arc(_angle(90), _angle(100), GAUGE_R, 3)), tones.alert)
    if ghost:
        faint = (*pal.alert[:3], math.floor(255 * 0.16 + 0.5))
        board.polygons([put(shape) for shape in _placed(trefoil(), 22.6, 18.6, 18.8)], faint)
    for percent in (0, 25, 50, 75, 100):
        board.polygon(put(_stroke(_at(cx, cy, GAUGE_R - 7, _angle(percent)), _at(cx, cy, GAUGE_R - 4, _angle(percent)), 1.5)),
                      tones.text_dim)
    for percent in (70, 90):
        board.polygon(put(_stroke(_at(cx, cy, GAUGE_R - 9, _angle(percent)), _at(cx, cy, GAUGE_R - 2, _angle(percent)), 1.5)),
                      tones.text_bright)
    if value is not None:
        board.polygon(put(_stroke((cx, cy), _at(cx, cy, GAUGE_R - 4, _angle(value)), 2)), tones.text_bright)
    board.disc(ox + cx * s, oy + cy * s, 3 * s, tones.text_bright)


# ── A screen's contents ──────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class _Form:
    """What differs between the widget's main screen and the hover card's."""
    card: bool
    row: int                    # a row's height
    bar: int                    # the bar's top in its row
    screen_top: int             # the main screen's top
    foot: int                   # metal under the main screen


WIDGET = _Form(False, WIDGET_ROW, 31, MAIN_TOP, MAIN_FOOT)
CARD = _Form(True, CARD_ROW, 45, CARD_TOP, CARD_FOOT)


def _fit_label(board: Board, reading: Reading, room: float) -> tuple[str, Type]:
    """A row's name: its longest form that fits, the letter-spacing to 0, then cut (3.11)."""
    return board.fit(room, reading.labels, (LABEL, LABEL.at(tracking=0.0)))


def _percent(board: Board, figure: Figure | None, top: float, tones: Tones) -> float:
    """A row's percent, set right at RIGHT: the digits at 20 px, the sign at 12 on the same baseline, 1 px apart. Its width."""
    baseline = _baseline(board, top + 6, 20, NUMBER)
    if figure is None:
        return board.text(NO_READING, RIGHT, baseline, NUMBER, tones.text, "right")
    digits = figure.number + figure.tenth
    if figure.after:
        sign = board.text(figure.after, RIGHT, baseline, SIGN, tones.text, "right")
        board.text(digits, RIGHT - sign - 1, baseline, NUMBER, tones.text, "right")
        return sign + 1 + board.width_of(digits, NUMBER)
    width = board.text(digits, RIGHT, baseline, NUMBER, tones.text, "right")
    if figure.before:
        board.text(figure.before, RIGHT - width - 1, baseline, SIGN, tones.text, "right")
        width += 1 + board.width_of(figure.before, SIGN)
    return width


def _plate_parts(level: str) -> tuple[float, float]:
    """(the room before the mark, the mark's width) of a severity's plate: a triangle for warning, the trefoil for critical."""
    return (5.0, 6.0) if level == SEVERITY_WARNING else (4.0, 10.0)


def _plate_width(board: Board, word: str, level: str, type_: Type) -> float:
    lead, mark = _plate_parts(level)
    return lead + mark + 4 + board.width_of(word, type_) + 6


def _meta(board: Board, reading: Reading, room: float, card: bool) -> tuple[Type | None, str | None]:
    """What of a row's plate and reset fits ``room`` (3.11): the plate's type, and the reset or share beside it, None when it
    gave way. On the widget the reset goes first (the hover card always has it); then the plate's letter-spacing. The plate never
    goes."""
    second = (reading.reset or reading.reset_none) if card else (reading.second or reading.reset_none)
    if not reading.word:
        return None, second
    tight = PLATE.at(tracking=0.0)
    order = ((PLATE, second), (tight, second), (PLATE, None), (tight, None)) if card else \
        ((PLATE, second), (PLATE, None), (tight, None))
    for type_, beside in order:
        used = _plate_width(board, reading.word, reading.level, type_)
        if beside:
            used += 6 + board.width_of(beside, SECOND)
        if used <= room + 1e-6:
            return type_, beside
    return order[-1]


def _row(board: Board, says: Says, tones: Tones, reading: Reading, top: float, form: _Form, selected: bool, first: bool) -> None:
    if not first:
        board.rule(LEFT, top, RIGHT, top + board.hair(), tones.border_dim)
    figure = reading.figure(form.card)
    used = _percent(board, figure, top, tones)
    room = TEXT_W - used - GAP
    label, label_type = _fit_label(board, reading, room)
    baseline = _baseline(board, top + 2, 13, label_type)
    if selected:                        # on its plate: a capital's mark, or a letter under the line, moves it the least it must
        label_type, baseline = board.seat(label, label_type, baseline, top + 2, top + 15)
        width = board.width_of(label, label_type)
        board.block(LEFT - 3, top + 2, LEFT + width + 3, top + 15, tones.level(reading.level))
    board.text(label, LEFT, baseline, label_type, tones.plate_ink if selected else tones.text)
    ticks = _ticks(reading, top + form.bar, form.card)
    _meta_line(board, tones, reading, top, room, form.card, ticks)
    if form.card:
        _pace_line(board, tones, reading, top, ticks)
    _bar(board, tones, reading, top + form.bar, ticks)


class _Tick(NamedTuple):
    """A tick across a bar: its left edge, its top and foot, and whether it is the guard's cap (alert, edged in plate_ink)."""
    x: float
    top: float
    foot: float
    cap: bool


def _bar_box(reading: Reading, y: float) -> tuple[float, float, float, float, int]:
    """(left, right, top, foot) of the bar's inside, and its border: 1 px, or a critical bar's 3 px double border."""
    critical = reading.level == SEVERITY_CRITICAL
    height, border = (12, 3) if critical else (10, 1)
    return LEFT + border, RIGHT - border, y + border, y + height - border, border


def _ticks(reading: Reading, y: float, card: bool) -> list[_Tick]:
    """The pace tick at the time gone, and the cap tick at the guard's cap on a held row (on every watched row of the hover card):
    2 px wide, 3 px over and under the bar's inside (4 and 4 of a normal one's box; a critical one's 3 over, 2 under) (3.5)."""
    px0, px1, py0, py1, border = _bar_box(reading, y)
    over, under = (6, 5) if border == 3 else (4, 4)
    found = []
    if reading.elapsed is not None and reading.percent is not None:
        found.append(_Tick(px0 + (px1 - px0) * reading.elapsed - 1, py0 - over, py1 + under, False))
    if reading.cap is not None and reading.percent is not None and (reading.over or card):
        found.append(_Tick(px0 + (px1 - px0) * min(1.0, max(0.0, reading.cap / 100)) - 1, py0 - over, py1 + under, True))
    return found


def _clear_of(board: Board, text: str, type_: Type, x: float, baseline: float, top: float, foot: float,
              ticks: Sequence[_Tick]) -> tuple[Type, float]:
    """A run in the room from ``top`` to ``foot``, kept off a tick that rises under it: where the letters over a tick reach down
    to it (Ş, Ç, a comma), the run moves up the least it must (Board.seat). The approved figures' words never meet one."""
    for tick in ticks:
        left, right = tick.x - 1, tick.x + 3            # the tick and its edge
        over, at = [], x
        for ch in text:
            width = board.width_of(ch, type_)
            if at < right and at + width > left:
                over.append(ch)
            at += width
        letters = "".join(over)
        if letters.strip() and board.seat(letters, type_, baseline, top, min(foot, tick.top)) != (type_, baseline):
            type_, baseline = board.seat(text, type_, baseline, top, min(foot, tick.top))     # the whole run, in what room is left
    return type_, baseline


def _meta_line(board: Board, tones: Tones, reading: Reading, top: float, room: float, card: bool, ticks: Sequence[_Tick]) -> None:
    plate, second = _meta(board, reading, room, card)
    x = float(LEFT)
    if plate is not None and reading.word:
        lead, mark = _plate_parts(reading.level)
        width = _plate_width(board, reading.word, reading.level, plate)
        board.block(x, top + 16, x + width, top + 30, tones.level(reading.level))
        if reading.level == SEVERITY_WARNING:
            mx, my = x + lead, top + 16 + (14 - 5) / 2
            board.polygon([(mx, my + 5), (mx + 3, my), (mx + 6, my + 5)], tones.plate_ink)
        else:
            board.polygons(_placed(trefoil(), x + lead, top + 18, 10), tones.plate_ink)
        at = x + lead + mark + 4
        word_type, word_base = board.seat(reading.word, plate, _baseline(board, top + 16, 14, plate), top + 16, top + 30)
        word_type, word_base = _clear_of(board, reading.word, word_type, at, word_base, top + 16, top + 30, ticks)
        board.text(reading.word, at, word_base, word_type, tones.plate_ink)
        x += width + 6
    if second:
        type_, baseline = _clear_of(board, second, SECOND, x, _baseline(board, top + 16, 14, SECOND), top + 16, top + 30, ticks)
        board.text(second, x, baseline, type_, tones.text_dim)


def _pace_line(board: Board, tones: Tones, reading: Reading, top: float, ticks: Sequence[_Tick]) -> None:
    """The hover card's line under a row: the pace in points at the left, a scoped limit's share at the right (9). The share goes
    first, then the pace takes its shorter forms."""
    baseline = _baseline(board, top + 31, 13, SECOND)
    share = reading.share if reading.scoped else None
    pace = reading.paces[0]
    if share and board.width_of(pace, SECOND) + 10 + board.width_of(share, SECOND) <= TEXT_W + 1e-6:
        at = RIGHT - board.width_of(share, SECOND)
        type_, base = _clear_of(board, share, SECOND, at, baseline, top + 31, top + 44, ticks)
        board.text(share, RIGHT, base, type_, tones.text_dim, "right")
    else:
        pace, _type = board.fit(TEXT_W, reading.paces, (SECOND,))
    type_, base = _clear_of(board, pace, SECOND, LEFT, baseline, top + 31, top + 44, ticks)
    board.text(pace, LEFT, base, type_, tones.text_dim)


def _bar(board: Board, tones: Tones, reading: Reading, y: float, ticks: Sequence[_Tick]) -> None:
    """The bar: one solid fill from the left in an outlined track; a critical one 12 px in a 3 px double border; then its
    ticks (_ticks)."""
    px0, px1, py0, py1, border = _bar_box(reading, y)
    x0, x1, y1 = float(LEFT), float(RIGHT), py1 + border
    if border == 3:
        board.block(x0, y, x1, y1, tones.alert)
        board.block(x0 + 1, y + 1, x1 - 1, y1 - 1, tones.track)
        board.block(x0 + 2, y + 2, x1 - 2, y1 - 2, tones.alert)
    else:
        board.block(x0, y, x1, y1, tones.border)
    board.block(px0, py0, px1, py1, tones.track)
    if reading.percent is not None:
        share = 1.0 if reading.full() else min(1.0, max(0.0, reading.percent / 100))
        if share > 0:
            board.block(px0, py0, px0 + (px1 - px0) * share, py1, tones.level(reading.level))
    for tick in ticks:
        if tick.cap:                    # its 1 px plate_ink edge, but over the words above it
            board.block(tick.x - 1, tick.top, tick.x + 3, tick.foot + 1, tones.plate_ink)
            board.block(tick.x, tick.top, tick.x + 2, tick.foot, tones.alert)
        else:
            board.block(tick.x, tick.top, tick.x + 2, tick.foot, tones.text_bright)


def _message(board: Board, tones: Tones, lines: Sequence[str], top: float) -> None:
    """The message between two 2 px brackets, a 16 px line each (8)."""
    bottom = top + MSG_LINE * len(lines)
    board.block(LEFT, top, LEFT + BRACKET, bottom, tones.text_bright)
    board.block(RIGHT - BRACKET, top, RIGHT, bottom, tones.text_bright)
    room = MESSAGE_ROOM
    for index, line in enumerate(lines):
        text, type_ = board.fit(room, (line,), (MESSAGE, MESSAGE.at(tracking=0.0)))
        board.text(text, LEFT + BRACKET + MSG_PAD, _baseline(board, top + MSG_LINE * index, MSG_LINE, type_), type_, tones.text_bright)


def _band(board: Board, ask: Ask, tones: Tones, bottom: float) -> None:
    """The boxed band (7): LINK, UPDATED and PLAN, or GUARD while the guard is on, in three equal cells."""
    says, view = ask.says, ask.says.view
    top = bottom - BAND_H
    x0, x1 = float(LEFT), float(RIGHT)
    line = board.hair()
    board.block(x0, top, x1, bottom, tones.border, BAND_RADIUS)
    board.block(x0 + line, top + line, x1 - line, bottom - line, None, BAND_RADIUS - 1)
    inner = x1 - x0 - 2
    grow = (inner - (12 + 13 + 13)) / 3        # flex: 1 over cells of 12, 13 and 13 px of padding and divider
    edges = [x0 + 1, x0 + 1 + 12 + grow, x0 + 1 + 12 + grow + 13 + grow, x1 - 1]
    key_base, value_base = _baseline(board, top + 3, 11, KEY), _baseline(board, top + 17, 11, VALUE)
    cells = []
    for index in range(3):
        left = edges[index] + (1 if index else 0)
        if index:
            board.rule(edges[index], top + line, edges[index] + line, bottom - line, tones.border_dim)
        cells.append((left + 6, edges[index + 1] - 6))
    keys = (says.keys[0], says.keys[1], view.guard if view.armed or view.holding else says.keys[2])
    ends = []
    for (left, right), key in zip(cells, keys):
        text, type_ = board.fit(right - left, (key,), (KEY, KEY.at(tracking=0.0)))
        ends.append(left + board.text(text, left, key_base, type_, tones.text_dim))
    # LINK: the link's word; and the thumb when every limit is normal, in the middle of the room LINK and the word leave, from
    # the wider one's end to the divider, and of the band (thumb_at)
    left, right = cells[0]
    word, type_ = board.fit(right - left, (view.word,), (VALUE, VALUE.at(tracking=0.0)))
    end = max(ends[0], left + board.text(word, left, value_base, type_, tones.text))
    place = thumb_at(end, edges[1], top, bottom) if says.thumb else None
    if place is not None:
        board.polygons(_placed(THUMB, *place, THUMB_SIZE), tones.ok)
    # UPDATED: the age
    left, right = cells[1]
    age, type_ = board.fit(right - left, (view.age or NO_READING,), (VALUE, VALUE.at(tracking=0.0)))
    board.text(age, left, value_base, type_, tones.text)
    # PLAN, or the guard
    left, right = cells[2]
    if view.holding:
        options = [(view.holds[0], HOLD), (view.holds[0], HOLD.at(tracking=0.0)), (view.holds[-1], HOLD),
                   (view.holds[-1], HOLD.at(tracking=0.0))]
        room = right - left - HOLD_PAD          # HOLD_ROOM less the plate's padding at each side: 72 for its words
        text, type_ = next(((text, type_) for text, type_ in options if board.fits(text, type_, room)), options[-1])
        text = board.cut(text, type_, room)
        type_, base = board.seat(text, type_, value_base, top + 16, top + 29)
        width = board.width_of(text, type_)
        board.block(left - HOLD_PAD, top + 16, left + width + HOLD_PAD, top + 29, tones.alert)
        board.text(text, left, base, type_, tones.plate_ink)
    else:
        value = ask.says.armed if view.armed else ask.says.plan
        text, type_ = board.fit(right - left, (value,), (VALUE, VALUE.at(tracking=0.0)))
        board.text(text, left, value_base, type_, tones.text)


def _main(board: Board, ask: Ask, form: _Form, height: float) -> None:
    """What the main screen shows: the message, the rows, the hover card's guard lines and legend, the band."""
    says, view = ask.says, ask.says.view
    tones = Tones.of(ask.pal, view.old, ask.hover)
    lines = message_lines(says, board)
    top = form.screen_top + PAD_TOP
    if lines:
        _message(board, tones, lines, top)
        top += _message_height(lines)
    chosen = says.selected
    for index, reading in enumerate(view.rows):
        _row(board, says, tones, reading, top, form, index == chosen, index == 0)
        top += form.row
    if form.card:
        guard = guard_lines(says, board)
        if guard:
            top += GUARD_GAP
            for lead, rest in guard:
                baseline = _baseline(board, top, GUARD_LINE, GUARD)
                x = float(LEFT)
                if lead:
                    x += board.text(lead, x, baseline, GUARD_LEAD, tones.alert if view.holding else tones.text_bright)
                    x += board.width_of(" ", GUARD)
                if rest:
                    board.text(board.cut(rest, GUARD, RIGHT - x), x, baseline, GUARD, tones.text)
                top += GUARD_LINE
        top += LEGEND_GAP
        board.block(LEFT, top, LEFT + 2, top + LEGEND_H, tones.text_bright)
        legend = board.cut(says.legend, LEGEND, RIGHT - (LEFT + 8))
        board.text(legend, LEFT + 8, _baseline(board, top, LEGEND_H, LEGEND), LEGEND, tones.text_dim)
    _band(board, ask, tones, height - form.foot - BAND_LIFT)


def _peak(board: Board, ask: Ask) -> None:
    """The small screen: the needle gauge and the highest reading (8)."""
    says = ask.says
    tones = Tones.of(ask.pal, says.view.old, ask.hover)
    ghost = says.worst == SEVERITY_CRITICAL and not says.view.old       # the trefoil means critical and nothing else
    gauge(board, 178, 13, 34, 24, tones, says.peak_percent, ghost, ask.pal)
    text, type_ = board.fit(288 - 6 - 216, (says.peak,), (PEAK, PEAK.at(tracking=0.0)))
    board.text(text, 216, _baseline(board, 10 + (30 - 11) / 2, 11, type_), type_, tones.text_bright)


# ── The lamp (3.7, 3.8) ───────────────────────────────────────────────────────

def lamp_tone(says: Says) -> str | None:
    """The colour a live or paused lamp lights in: the reading's plate's, warn or alert; None for ok, and for a lamp that is
    not live (it keeps its stale look)."""
    plate = says.plate
    return LAMP_TONE[plate] if plate and says.view.lamp in (LAMP_LIVE, LAMP_PAUSED) else None


LAMP_BAR = (2, 4, 7, 6)                 # the offline bar in the 8 px hole, as Chromium sets the recipe's (1.5, 4.25)..(6.5, 5.75)


def _lamp_mask(kind: str, side: int, k: float) -> Image.Image:
    """The lamp's shape in its hole of ``side`` device px: lit 1 px inside it (7). live a disc; paused the disc with a 2 px gap
    down its middle; limited a ring, its lower half lit; stale, no sign-in and loading the ring; offline the ring with a bar across
    its lower half. As the approved figures draw them: Chromium sets the recipe's 1.5 px ring at 1 px (it floors a border to
    whole px) and snaps the bar to whole px, LAMP_BAR. Here the ring is that px on the device's grid, as every hairline
    (Board.hair: 1, 1, 2 and 2 device px at 100, 125, 150 and 200 %), and the bar's edges land on whole device px (2 rows at
    100 %, 4 at 200 %)."""
    big = 8
    n = side * big
    mask = Image.new("L", (n, n), 0)
    draw = ImageDraw.Draw(mask)
    inset = 1 * k * big
    box = (inset, inset, n - inset - 1, n - inset - 1)
    if kind in (LAMP_LIVE, LAMP_PAUSED):
        draw.ellipse(box, fill=255)
        if kind == LAMP_PAUSED:
            mid = n / 2
            draw.rectangle((mid - 1 * k * big, 0, mid + 1 * k * big - 1, n), fill=0)
    else:
        ring = max(1, math.floor(k + 0.5)) * big
        draw.ellipse(box, fill=255)
        draw.ellipse((box[0] + ring, box[1] + ring, box[2] - ring, box[3] - ring), fill=0)
        if kind == LAMP_LIMITED:
            half = Image.new("L", (n, n), 0)
            ImageDraw.Draw(half).ellipse(box, fill=255)
            ImageDraw.Draw(half).rectangle((0, 0, n, n / 2 - 1), fill=0)
            mask = ImageChops.lighter(mask, half)
        elif kind == LAMP_OFFLINE:
            x0, y0, x1, y1 = (math.floor(v * k + 0.5) * big for v in LAMP_BAR)
            draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=255)
    return mask.reduce(big)


def _lamp(image: Image.Image, frame: case.Frame, ask: Ask) -> None:
    says, pal = ask.says, ask.pal
    kind = says.view.lamp
    hole = frame.lamp
    k = ask.scale
    if ask.opts.transparent_bg:                 # a dark housing, 2 px round the hole
        ring = math.floor(2 * k + 0.5)
        side = hole.size[0] + 2 * ring
        housing = Image.new("L", (side * 8, side * 8), 0)
        ImageDraw.Draw(housing).ellipse((0, 0, side * 8 - 1, side * 8 - 1), fill=255)
        image.paste(pal.bezel[:3], (hole.x0 - ring, hole.y0 - ring), housing.reduce(8))
    live = kind in (LAMP_LIVE, LAMP_PAUSED)
    tone = lamp_tone(says)
    color = (getattr(pal, tone) if tone else pal.ok) if live else pal.stale
    mask = _lamp_mask(kind, hole.size[0], k)
    if live and says.view.holding:
        mask = mask.point([math.floor(v * HELD + 0.5) for v in range(256)])
    layer = Image.new("RGBA", mask.size, (*color[:3], 0))
    layer.putalpha(mask)
    image.alpha_composite(layer, (hole.x0, hole.y0))


# ── The printed label (4) ─────────────────────────────────────────────────────

def _print_type(size: float, scale: float) -> Type:
    return Type(P500 if scale < 1.25 - 1e-6 else P600, size, PRINT_TRACKING)


def print_fit(ruler: Board, texts: Sequence[str], size: float, room: float) -> tuple[str, Type]:
    """The first of ``texts`` that fits ``room`` printed at ``size``, then tighter, then cut: measured at 100 % (Plex 500). The
    type it is set in at a scale is _print_type's, with that tracking."""
    type_ = Type(P500, size, PRINT_TRACKING)
    return ruler.fit(room, texts, (type_, type_.at(tracking=0.0)))


def label_text(says: Says, ruler: Board, size: float, room: float, most: float | None = None) -> tuple[str, Type]:
    """The printed label and its type: the full title, on bare metal up to ``most`` px; then tighter, then the short one, then
    cut (print_fit)."""
    return print_fit(ruler, says.view.title, size, room if most is None else most)


# The printed label's room in logical px (left, top, bottom), as the frame gives it at 100 % (4): the widget's from x 9 in 18..35,
# the hover card's rail from x 24 in 7..20. Its words are centred in that height.
WIDGET_LABEL = (9, 18, 35)
CARD_LABEL = (24, 7, 20)


def _print(image: Image.Image, frame: case.Frame, ask: Ask, size: float, room: float, place: tuple[int, int, int],
           wear: tuple[float, float], clear: bool) -> None:
    """The label printed on the metal with the frame's wear; on its dark backing, unworn, when the metal is gone."""
    says, pal, k = ask.says, ask.pal, ask.scale
    assert frame.label is not None and says.ruler is not None
    text, measured = label_text(says, says.ruler, size, room)
    type_ = _print_type(size, k)._replace(tracking=measured.tracking)
    box = frame.label
    x0, y0, y1 = place
    height = y1 - y0
    board = ask.board(image.width / k, image.height / k)
    width = board.width_of(text, type_)
    if clear:
        backing = Board(image.width / k, image.height / k, k, ask.faces)
        backing.block(x0 - 4, y0, x0 + width + 4, y0 + height, pal.bezel, 4)
        image.alpha_composite(backing.image)
    baseline = _baseline(board, y0 + (height - size) / 2, size, type_)
    board.text(text, x0, baseline, type_, pal.print)
    if clear:
        image.alpha_composite(board.image)
        return
    alpha = board.image.getchannel("A")
    right = max(box.x1, math.ceil((x0 + width) * k) + 2)
    mask = alpha.crop((box.x0, box.y0, right, max(box.y1, board.edge(y1))))
    at = (math.floor(wear[0] * k + 0.5), math.floor(wear[1] * k + 0.5))
    case.print_label(image, frame, mask, (box.x0, box.y0), pal.print[:3], wear_at=at)


# ── Putting a surface together ───────────────────────────────────────────────

def _texture(image: Image.Image, box: case.Box, ask: Ask, pitch: float, clear: bool) -> None:
    """A screen's plain textured rectangle, 1 px under the metal on every side (3.2), its plateau risen as far as the pointer's
    response has gone. With the metal gone, rounded and in a 3 px lip of the bezel (3.10)."""
    k = ask.scale
    bleed = max(1, math.floor(k + 0.5))
    x0, y0, x1, y1 = box.x0 - bleed, box.y0 - bleed, box.x1 + bleed, box.y1 + bleed
    plateau = risen(screen.stale_plateau(ask.pal.stale) if ask.says.view.old else ask.pal.screen_plateau, ask.hover)
    tile = screen.screen(x1 - x0, y1 - y0, screen.FADE * (box.y1 - box.y0), pitch * k, plateau, ask.opts.text_fx)
    if not clear:
        image.paste(tile, (x0, y0))
        return
    image.paste(tile, (x0, y0), case.rounded(x1 - x0, y1 - y0, 6 * k))
    lip = math.floor(3 * k + 0.5)
    outer = case.rounded(box.size[0] + 2 * lip, box.size[1] + 2 * lip, 8 * k).copy()
    outer.paste(0, (lip, lip), case.rounded(box.size[0], box.size[1], 5 * k))
    image.paste(ask.pal.bezel[:3], (box.x0 - lip, box.y0 - lip), outer)


def _lay_contents(image: Image.Image, contents: Image.Image, frame: case.Frame, names: Sequence[str], fade: float) -> None:
    """What the screens show, clipped to their holes, at ``fade`` (fade_of: FADE while the link is not live)."""
    for name in names:
        box = frame.screens[name]
        part = contents.crop(box.xy)
        alpha = ImageChops.multiply(part.getchannel("A"), case.rounded(*box.size, box.radius))
        if fade < 1:
            alpha = alpha.point([math.floor(v * fade + 0.5) for v in range(256)])
        part.putalpha(alpha)
        image.alpha_composite(part, (box.x0, box.y0))


def floating(ask: Ask) -> Image.Image:
    """The floating widget: 300 x (126 + 45 per row), plus a message (8)."""
    says = ask.says
    width, height = widget_size(says)
    clear = ask.opts.transparent_bg
    ruler = says.ruler
    assert ruler is not None
    title, title_type = label_text(says, ruler, PRINT_SIZE, 103, 148)
    title_w = ruler.width_of(title, title_type)
    frame = case.widget_frame(WIDTH, int(height), ask.scale, label_width=title_w)
    image = Image.new("RGBA", frame.size, engine.TRANSPARENT)
    for name, pitch in (("peak", 2), ("main", 3)):
        _texture(image, frame.screens[name], ask, pitch, clear)
    if not clear:
        image.alpha_composite(frame.image)
    _lamp(image, frame, ask)
    board = ask.board(width, height)
    _peak(board, ask)
    _main(board, ask, WIDGET, height)
    _lay_contents(image, board.image, frame, ("peak", "main"), fade_of(says.view.old, ask.hover))
    room = (frame.label.x1 - frame.label.x0) / ask.scale if frame.label else 103
    _print(image, frame, ask, PRINT_SIZE, room, WIDGET_LABEL, (0, 0), clear)
    return image


def card(ask: Ask) -> Image.Image:
    """The hover card: 300 x (100 + 59 per row), plus a message and the guard's lines (9). It ignores the options."""
    ask = replace(ask, opts=RenderOptions(), hover=0.0)
    width, height = card_size(ask.says)
    frame = case.hover_frame(WIDTH, int(height), ask.scale)
    image = Image.new("RGBA", frame.size, engine.TRANSPARENT)
    _texture(image, frame.screens["main"], ask, 3, False)
    image.alpha_composite(frame.image)
    _lamp(image, frame, ask)
    board = ask.board(width, height)
    _main(board, ask, CARD, height)
    _lay_contents(image, board.image, frame, ("main",), fade_of(ask.says.view.old, 0.0))
    _print(image, frame, ask, CARD_PRINT_SIZE, 162, CARD_LABEL, (80, 12), False)
    return image


__all__ = ["Ask", "CARD", "FACE_ROLES", "HOLD_PAD", "HOLD_ROOM", "HOVER_RISE", "HOVER_STEPS", "HOVER_STEP_MS", "LAMP_BAR",
           "THUMB_GAP", "THUMB_INK", "THUMB_SIZE", "Tones", "WIDGET", "card", "card_size", "fade_of", "faces_of", "floating", "gauge",
           "guard_lines", "lamp_tone", "label_text", "message_lines", "palette_of", "print_fit", "risen", "thumb_at", "trefoil",
           "widget_size"]

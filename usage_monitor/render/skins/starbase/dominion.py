"""Dominion: black screens in a violet wall, a spine down the middle, and wings and gauges that mirror each other about it.

The recipe is section 6 of design/mockups/starbase/DESIGN_NOTES.md. Everything with two halves is drawn as its left half and the
mirror image of it (_Mirror), taken on device px, so both sides are alike at every scale. Numbers are logical px from a surface's
top left corner, as the recipe gives them; ``y`` is a row's own top.
"""
from __future__ import annotations

from collections.abc import Sequence
from math import cos, pi, radians, sin, sqrt
from typing import NamedTuple

from PIL import Image

from usage_monitor.render import engine
from usage_monitor.render.engine import Color, Point
from usage_monitor.render.model import (
    LAMP_LIMITED,
    LAMP_LIVE,
    LAMP_OFFLINE,
    LAMP_PAUSED,
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
)
from usage_monitor.render.skins.starbase.common import (
    NO_READING,
    SMALLEST,
    Ask,
    Board,
    Figure,
    Palette,
    Reading,
    Type,
    View,
    halves,
    rising,
    strip_size,
)

# ── The widget and the hover card ─────────────────────────────────────────────

WIDTH = 300
AXIS = 150
EDGE = 6                        # the wall's width round the screens
HEAD_FOOT = 26
TOP = 31                        # the first row, or the message
GAP = 5                         # of wall between two screens
LEFT = 20                       # where labels and lines start; they end at WIDTH - LEFT
STATUS_LEFT = 30
AGE_RIGHT = 283
AIR = 4                         # least air between two runs of the head, a label and its word, a share and its pace

STATUS = Type(600, 11)
TITLE = Type(700, 11, 0.08)
MARK = Type(700, 10, 0.04)      # the guard's plates
AGE = Type(500, 10)
MESSAGE = Type(700, 10, 0.03)
LABEL = Type(600, 11, 0.04)
LEDGE = Type(500, 10)           # the reset or the share on the right ledge, and the guard's lines
WORD = Type(700, 10, 0.03)
PACE = Type(600, 10)
DIGITS = Type(800, 27)
OUTLINED = Type(800, 24)        # in a warning's outline
UNIT = Type(700, 14)            # the %, and the hover card's tenth
DASHES = Type(800, 22, 5 / 22)

HEAD_BASE = 20.5               # the status word and the title in the middle of the head screen; 21 at 100 %, as approved
MIDDLE_MOST = 118               # the widest a title or the guard's plate gets
WING_W = 22                     # a small wing
WING_AIR = 4                    # between a small wing and the title
MARK_PAD = 6                    # a guard plate's side pads
MARK_AIR = 3                    # between the plate and its wings
MESSAGE_H = 23                  # what a message adds
LINE_H = 13                     # and its second line
WINDOW = (114, 16, 186, 41)     # the black window the reading stands in
WORD_PAD = 5
WORD_AIR = 2                    # between a word's plate and the reset beside it
LABEL_END = 133.5               # a label with no word beside it ends clear of the spine: 21 letters of 9 px
GAUGE = 166                     # where the right half's gauge starts, and its length
GAUGE_L = 115
PACE_PADS = (8, 6)              # a pace plate's side pads, and beside a long share
GUARD_PAD = 8
GUARD_LINE = 14
FIGURE_AIR = 1                  # between a reading's digits and its %


class _Form(NamedTuple):
    """What differs between the widget's rows and the hover card's."""
    screen: int                 # a row's height
    spine: int                  # where its spine ends


WIDGET = _Form(screen=56, spine=56)
CARD = _Form(screen=78, spine=50)


# ── What fits ─────────────────────────────────────────────────────────────────

class Head(NamedTuple):
    """The head as it fits (fit_head): the status word, the title or the guard's word, whether the small wings have room, and the
    age, None before the first reading."""
    status: str
    status_type: Type
    middle: str
    middle_type: Type
    wings: bool
    age: str | None
    age_type: Type


def _letters(board: Board, text: str, type_: Type) -> float:
    """A run's width without the spacing after its last letter, for what is centred or set on a plate."""
    return max(0.0, board.width_of(text, type_) - type_.tracking * type_.size)


def fit_head(board: Board, view: View) -> Head:
    """The head. The small wings go first, then the hold gives up its smaller unit or the title takes its shorter form; then the
    status word and the age draw in, and last they are cut."""
    marked = view.armed or view.holding
    texts = view.holds if view.holding else (view.guard,) if view.armed else view.title
    type_, pad, air = (MARK, MARK_PAD, MARK_AIR) if marked else (TITLE, 0, WING_AIR)
    status, age = board.width_of(view.word, STATUS), board.width_of(view.age or "", AGE)

    def side(text: str, beside: float) -> float:
        """What is left of the axis's one side for the status word or the age."""
        return AXIS - _letters(board, text, type_) / 2 - pad - beside - AIR

    for text in texts:
        for wings in ((False,) if marked and view.old else (True, False)):      # old, the guard's plate stands alone
            room = side(text, WING_W + air if wings else 0.0)
            if status <= room - STATUS_LEFT and age <= room - (WIDTH - AGE_RIGHT):
                return Head(view.word, STATUS, text, type_, wings, view.age, AGE)
    text, type_ = board.fit(MIDDLE_MOST - 2 * pad, texts[-1:], (type_, type_.at(tracking=0.0)))
    room = side(text, 0.0)
    word, word_type = board.fit(room - STATUS_LEFT, (view.word,), (STATUS, STATUS.at(10), STATUS.at(SMALLEST)))
    old, old_type = (board.fit(room - (WIDTH - AGE_RIGHT), (view.age, view.age_short or view.age), (AGE, AGE.at(SMALLEST)))
                     if view.age else (None, AGE))
    return Head(word, word_type, text, type_, False, old, old_type)


def fit_message(board: Board, message: str | None) -> tuple[tuple[str, ...], Type]:
    """The message's lines and their type: one line, then one set tighter, then two, then two set smaller."""
    if not message:
        return (), MESSAGE
    room, tight = WIDTH - 2 * LEFT, MESSAGE.at(tracking=0.0)
    for type_ in (MESSAGE, tight):
        if board.fits(message, type_, room):
            return (message,), type_
    lines = halves(message) or (message,)
    for type_ in (MESSAGE, tight, tight.at(SMALLEST)):
        if all(board.fits(line, type_, room) for line in lines):
            return lines, type_
    type_ = tight.at(SMALLEST)
    return tuple(board.cut(line, type_, room) for line in lines), type_


class Line(NamedTuple):
    """A row's first line as it fits (fit_line): the label, the word with half its plate's width (0 for no word), and the reset
    or the share on the right ledge."""
    label: str
    label_type: Type
    word: str
    word_type: Type
    half: float
    second: str
    second_type: Type


def fit_line(board: Board, reading: Reading, always: bool = False) -> Line:
    """A row's first line. ``always``: the hover card's, whose right ledge has every reset. The word is never wider than the
    window under it. The label draws in, then takes its shorter forms, then is set smaller; the reset gives up its RST."""
    tight = LABEL.at(tracking=0.0)
    word, word_type, half = "", WORD, 0.0
    if reading.word:
        word, word_type = board.fit(WINDOW[2] - WINDOW[0] - 2 * WORD_PAD, (reading.word,),
                                    WORD.steps(size=SMALLEST))
        word_type, _base = board.seat(word, word_type, 11, 1, 14)
        half = _letters(board, word, word_type) / 2 + WORD_PAD
    room = (AXIS - half - AIR if word else LABEL_END) - LEFT
    texts = reading.labels
    if len(texts) > 1 and not board.fits(texts[0], tight, room):
        texts = texts[1:]
    label, label_type = board.fit(room, texts, (LABEL, tight, tight.at(10), tight.at(SMALLEST)))
    room = WIDTH - LEFT - (AXIS + half + WORD_AIR if word else WIDTH - LABEL_END)
    share = None if always else reading.share if reading.scoped else None
    forms = (share,) if share else (reading.reset, reading.clock) if reading.reset and reading.clock else (reading.reset_none,)
    second, second_type = board.fit(room, forms, (LEDGE, LEDGE.at(SMALLEST)))
    return Line(label, label_type, word, word_type, half, second, second_type)


def fit_pace(board: Board, reading: Reading) -> tuple[str, Type, int, str | None]:
    """(the pace, its type, its plate's side pads, the share beside it). The plate stands on the axis; a long one draws in its
    pads, and when the share still has no room it goes: the widget has it."""
    pace, type_ = board.fit(WIDTH - 2 * LEFT - 2 * PACE_PADS[0], reading.paces, (PACE, PACE.at(SMALLEST)))
    if reading.scoped and reading.share:
        end = LEFT + board.width_of(reading.share, LEDGE) + AIR
        for pad in PACE_PADS:
            if AXIS - board.width_of(pace, type_) / 2 - pad >= end - 0.1:           # a letter is 0.6 em and a hair wide
                return pace, type_, pad, reading.share
    return pace, type_, PACE_PADS[0], None


def guard_lines(board: Board, view: View) -> list[tuple[str, Type]]:
    """The lines on the hover card's guard screen: the caps while armed; the limits over them, then the time, while holding. A
    line breaks after a comma and nowhere else."""
    room, types = WIDTH - 2 * LEFT, (LEDGE, LEDGE.at(SMALLEST))
    facts = ", ".join(map(engine.glue, view.guard_over or view.guard_caps))
    if not facts:
        return []
    lines = engine.wrap_words(facts + ("." if view.holding else ""), lambda line: board.width_of(line, LEDGE), room)
    found = [board.fit(room, (line,), types) for line in lines]
    if view.holding and view.guard_resumes:
        found.append(board.fit(room, [f"{text}." for text in view.guard_resumes], types))
    return found


# ── The parts ─────────────────────────────────────────────────────────────────

_CORNER = 2 - sqrt(2)           # what an outline's inner cut is less than its outer one, for each px of its width


class _Mirror:
    """Draws a left half and its mirror image. The mirror is taken in device px: a right half rounded on its own would be a px
    wider or narrower than the left one at 125, 150 and 175 %."""

    def __init__(self, board: Board) -> None:
        self.board = board
        self.wide = board.snap(board.width)

    def block(self, x0: float, y0: float, x1: float, y1: float, color: Color | None) -> None:
        left, right = self.board.snap(x0), self.board.snap(x1)
        self.board.block(left, y0, right, y1, color)
        self.board.block(self.wide - right, y0, self.wide - left, y1, color)

    def across(self, x0: float, y0: float, y1: float, color: Color | None) -> None:
        """One block over the axis, from ``x0`` to its mirror image."""
        left = self.board.snap(x0)
        self.board.block(left, y0, self.wide - left, y1, color)

    def polygons(self, shapes: Sequence[Sequence[Point]], color: Color | None) -> None:
        self.board.mirrored(shapes, color, 0, self.board.width)

    def plate(self, x0: float, y0: float, y1: float, cut: float, color: Color | None) -> None:
        """A notched plate on the axis."""
        left = self.board.snap(x0)
        _plate(self.board, left, y0, self.wide - left, y1, cut, color)

    def outline(self, x0: float, y0: float, y1: float, cut: float, line: float, color: Color, inside: Color) -> None:
        """A notched plate's edge on the axis."""
        left = self.board.snap(x0)
        _outline(self.board, left, y0, self.wide - left, y1, cut, line, color, inside)


def _plate(board: Board, x0: float, y0: float, x1: float, y1: float, cut: float, color: Color | None) -> None:
    """A box with 45 degree corners. Its corners alone are smoothed, each in a cell of whole px, so a large one costs no more
    than a small one."""
    x0, y0, x1, y1 = board.snap(x0), board.snap(y0), board.snap(x1), board.snap(y1)
    cell = board.snap(cut) + 1 / board.k
    board.block(x0 + cell, y0, x1 - cell, y1, color)
    board.block(x0, y0 + cell, x0 + cell, y1 - cell, color)
    board.block(x1 - cell, y0 + cell, x1, y1 - cell, color)
    for y, down in ((y0, 1), (y1, -1)):
        far, deep = x0 + cell, y + down * cell
        board.mirrored([[(x0 + cut, y), (far, y), (far, deep), (x0, deep), (x0, y + down * cut)]], color, x0, x1)


def _outline(board: Board, x0: float, y0: float, x1: float, y1: float, cut: float, line: float, color: Color,
             inside: Color) -> None:
    """A notched plate's edge, ``line`` logical px wide and as wide on every side."""
    x0, y0, x1, y1, line = board.snap(x0), board.snap(y0), board.snap(x1), board.snap(y1), board.hair(line)
    _plate(board, x0, y0, x1, y1, cut, color)
    _plate(board, x0 + line, y0 + line, x1 - line, y1 - line, cut - _CORNER * line, inside)


def _bite(x: float, y: float, radius: float) -> list[Point]:
    """The quarter of a disc on a screen's lower left corner, (x, y), where the wall shows."""
    steps = 12
    turns = [pi / 2 * step / steps for step in range(steps + 1)]
    return [(x, y), *((x + radius * sin(turn), y - radius * cos(turn)) for turn in turns)]


def _swept(board: Board, points: Sequence[Point], x: float, y: float) -> list[Point]:
    """A part with 45 degree sides, its corner at (x, y). Its level edges go to whole px, and each point moves along its slant as
    far as its edge did, so the slants stay true and as far apart as they were."""
    found = []
    for dx, dy in points:
        level = board.snap(y + dy)
        found.append((x + dx + (level - y - dy), level))
    return found


class _Tones(NamedTuple):
    """The frame's colours, lit or powered down. ``low`` to ``core`` are the spine's bars from the outside in."""
    wall: Color | None          # None: the desktop shows (transparent_bg)
    rail: Color
    inner: Color                # the 1 px rail
    low: Color
    base: Color
    mid: Color
    core: Color
    wing: Color                 # the small wings beside the title
    glyph: Color                # the wings of a row with no severity, and the line in every wing
    detail: Color
    pace: Color


def _tones(ask: Ask) -> _Tones:
    view, pal = ask.view, ask.pal
    # The wall answers the pointer; with no wall, the pink rails of each screen do
    wall = None if ask.clear else ask.lit(pal.bg)
    rail = pal.off_mid if view.old else pal.accent_alt
    if ask.clear:
        rail = ask.lit(rail)
    if view.old:
        return _Tones(wall, rail, inner=pal.off_low, low=pal.bg, base=pal.off_base, mid=pal.off_low, core=pal.off_mid,
                      wing=pal.off_mid, glyph=pal.off_low, detail=pal.off_mid, pace=pal.border_dim)
    return _Tones(wall, rail, inner=pal.accent, low=pal.spine_low, base=pal.spine_base, mid=pal.spine_mid, core=pal.accent,
                  wing=pal.accent_alt, glyph=pal.accent_alt, detail=pal.text, pace=pal.border)


def _wall(board: Board, ask: Ask, width: float, height: float, cuts: tuple[float, float], rim: float) -> None:
    """The wall with its rim, ``rim`` px in from the edge."""
    if ask.clear:
        return
    wall = ask.lit(ask.pal.bg)
    _plate(board, 0, 0, width, height, cuts[0], wall)
    # Its right side is the left one's mirror image: rounded on its own, a rim at 2.5 px would be 3 px in on one side and 2 on the other
    right = board.snap(width) - board.snap(rim)
    _outline(board, rim, rim, right, height - rim, cuts[1], 1, ask.lit(ask.pal.bevel), wall)


class _Screen(NamedTuple):
    """A screen's corners and rails. The rails' places are from the screen's edge."""
    cut: float                  # its upper corners
    bite: float                 # its lower corners
    rail: tuple[float, float]
    inner: tuple[float, float]


ROW_SCREEN = _Screen(5, 9, (3, 5), (8, 9))


def _screen(mirror: _Mirror, tones: _Tones, black: Color, x: float, y0: float, y1: float, form: _Screen) -> None:
    """A black screen with its rails, its corners given back to the wall. Draw what it holds afterwards, clear of the corners."""
    board = mirror.board
    x, y0, y1 = board.snap(x), board.snap(y0), board.snap(y1)
    mirror.across(x, y0, y1, black)
    mirror.block(x + form.rail[0], y0, x + form.rail[1], y1, tones.rail)
    mirror.block(x + form.inner[0], y0, x + form.inner[1], y1, tones.inner)
    mirror.polygons([[(x, y0), (x + form.cut, y0), (x, y0 + form.cut)]], tones.wall)
    mirror.polygons([_bite(x, y1, form.bite)], tones.wall)


# The large wing on its own 70 x 21 grid, its corner at (17, y + 17), and the small one on 22 x 6
WING_AT = (17, 17)
WING_BLOCKS = ((0, 0, 5, 5), (7, 0, 37, 5))
WING_BLADES = (((31, 0), (44, 0), (63, 19), (50, 19)), ((21, 5), (29, 5), (38, 14), (30, 14)))
WING_LINE = (10, 2, 40, 3)
WING_SLASH = ((39, 5), (42, 5), (54, 17), (51, 17))
SMALL_SPAR = (0, 0, 12, 2)
SMALL_BLADE = ((11, 0), (16, 0), (22, 6), (17, 6), (13, 2), (11, 2))


def _wings(mirror: _Mirror, y: float, color: Color, detail: Color) -> None:
    left, top = WING_AT[0], y + WING_AT[1]
    for x0, y0, x1, y1 in WING_BLOCKS:
        mirror.block(left + x0, top + y0, left + x1, top + y1, color)
    mirror.polygons([_swept(mirror.board, blade, left, top) for blade in WING_BLADES], color)
    x0, y0, x1, y1 = WING_LINE
    mirror.block(left + x0, top + y0, left + x1, top + y1, detail)
    mirror.polygons([_swept(mirror.board, WING_SLASH, left, top)], detail)


def _small_wings(mirror: _Mirror, x: float, color: Color) -> None:
    """The two wings beside the title, the left one's corner at ``x``."""
    x = mirror.board.snap(x)
    x0, y0, x1, y1 = SMALL_SPAR
    mirror.block(x + x0, 12 + y0, x + x1, 12 + y1, color)
    mirror.polygons([_swept(mirror.board, SMALL_BLADE, x, 12)], color)


def _centred(board: Board, text: str, baseline: float, type_: Type, color: Color) -> None:
    """A run with its letters in the middle of the surface: the spacing after the last one does not count."""
    board.text(text, board.width / 2 + type_.tracking * type_.size / 2, baseline, type_, color, "centre")


class DominionLook:
    """The look of the dominion variant."""

    def size(self, view: View, card: bool = False) -> tuple[float, float]:
        assert view.ruler is not None
        form = CARD if card else WIDGET
        height = TOP + 1 + (form.screen + GAP) * len(view.rows) + _message_height(view.ruler, view)
        if card and view.guard_lead:
            height += GAP + _guard_height(view.ruler, view)
        return WIDTH, height

    def floating(self, ask: Ask) -> Image.Image:
        return self._panel(ask, WIDGET)

    def card(self, ask: Ask) -> Image.Image:
        return self._panel(ask, CARD)

    # ── The panel ──

    def _panel(self, ask: Ask, form: _Form) -> Image.Image:
        view, card = ask.view, form is CARD
        width, height = self.size(view, card)
        board, tones = ask.board(width, height), _tones(ask)
        mirror = _Mirror(board)
        _wall(board, ask, width, height, (7, 6), 2)
        _head(mirror, ask, tones)
        _say(board, ask)
        top = TOP + _message_height(board, view)
        for index, reading in enumerate(view.rows):
            _row(mirror, ask, tones, reading, board.snap(top + (form.screen + GAP) * index), form)
        if card and view.guard_lead:
            _guard(mirror, ask, tones, board.snap(top + (form.screen + GAP) * len(view.rows)))
        return board.image

    # ── The strip ──

    def strip(self, ask: Ask, height: float) -> Image.Image:
        view, pal, size = ask.view, ask.pal, STRIP[strip_size(height)]
        board, tones = ask.board(size.width, size.height), _tones(ask)
        mirror = _Mirror(board)
        _wall(board, ask, size.width, size.height, (size.cut, size.cut - _CORNER), 1)
        _screen(mirror, tones, pal.surface, size.inset, size.inset, size.height - size.inset, size.screen)
        _strip_spine(mirror, ask, tones, size)
        for side, reading, key in zip((False, True), view.rows, view.windows):
            _strip_half(mirror, ask, size, reading, key, side)
        return board.image

    # ── The tray icon ──

    def tray(self, ask: Ask, size: int) -> Image.Image:
        view = ask.view
        return _icon(size, view.lamp, ask.pal, view.off(ask.pal) if view.old else None, view.tray_level, view.rows[0].percent)


# ── The panel's parts ─────────────────────────────────────────────────────────

def _message_height(board: Board, view: View) -> int:
    lines = len(fit_message(board, view.message)[0])
    return MESSAGE_H + LINE_H * (lines - 1) if lines else 0


def _guard_height(board: Board, view: View) -> int:
    return 35 + GUARD_LINE * max(1, len(guard_lines(board, view)))


def _head(mirror: _Mirror, ask: Ask, tones: _Tones) -> None:
    board, view, pal = mirror.board, ask.view, ask.pal
    mirror.across(EDGE, EDGE, HEAD_FOOT, pal.surface)
    mirror.block(9, EDGE, 11, 18, tones.rail)
    mirror.block(14, EDGE, 15, 18, tones.inner)
    foot = board.snap(HEAD_FOOT)
    mirror.polygons([[(EDGE, foot), (EDGE, foot - 6), (EDGE + 6, foot)]], tones.wall)

    head, middle = fit_head(board, view), board.width / 2
    tone = ask.now(pal.ok)
    _lamp(board, view.lamp, tone, pal.surface)
    board.text(head.status, STATUS_LEFT, HEAD_BASE, head.status_type, tone)
    if head.age:
        board.text(head.age, AGE_RIGHT, 20, head.age_type, ask.now(pal.text_dim), "right")
    type_, baseline, air, ink, wing = head.middle_type, HEAD_BASE, WING_AIR, pal.text_bright, tones.wing
    if view.holding or view.armed:                              # the guard's word, on a plate in the title's place
        top, foot, air = 9.5, 22.5, MARK_PAD + MARK_AIR
        type_, baseline = board.seat(head.middle, type_, 20, top, foot)
        plate = pal.surface_alt
        if view.holding:
            plate, ink, wing = pal.alert, pal.ink, pal.alert
        elif view.old:
            ink = view.off(pal)
        mirror.plate(middle - _letters(board, head.middle, type_) / 2 - MARK_PAD, top, foot, 4, plate)
    if head.wings:
        _small_wings(mirror, middle - _letters(board, head.middle, type_) / 2 - air - WING_W, wing)
    _centred(board, head.middle, baseline, type_, ink)


def _lamp(board: Board, lamp: str, tone: Color, black: Color) -> None:
    """A disc that shows the link: less a wedge (live), split (paused), a ring (stale and the like), a ring broken open at the top
    (no link) or one with its lower half filled (asked to wait)."""
    x, y, radius, hole = 21.5, 16.5, 4.5, 3.0

    def sector(start: int, end: int, reach: float) -> list[Point]:
        """A part of a disc's surroundings, in degrees clockwise from the top."""
        return [(x + reach * sin(radians(at)), y - reach * cos(radians(at))) for at in range(start, end + 1, 4)]

    board.disc(x, y, radius, tone)
    if lamp == LAMP_LIVE:
        board.polygon([(x, y), *sector(205, 245, radius + 2)], black)
    elif lamp == LAMP_PAUSED:
        board.block(x - 1, y - radius - 1, x + 1, y + radius + 1, black)
    else:
        board.disc(x, y, hole, black)
        if lamp == LAMP_OFFLINE:
            board.polygon([(x, y), *sector(-38, 38, radius + 2)], black)
        elif lamp == LAMP_LIMITED:
            reach, level = hole + 0.5, board.snap(y - 0.1)      # the middle row of px is lit at 100 %
            board.polygon([(x + reach, level), *sector(90, 270, reach), (x - reach, level)], tone)


def _say(board: Board, ask: Ask) -> None:
    lines, type_ = fit_message(board, ask.view.message)
    if not lines:
        return
    foot = TOP + MESSAGE_H - GAP + LINE_H * (len(lines) - 1)
    _Mirror(board).plate(EDGE, TOP, foot, 5, ask.view.off(ask.pal))
    for index, line in enumerate(lines):
        _centred(board, line, 44 + LINE_H * index, type_, ask.pal.ink)


def _row(mirror: _Mirror, ask: Ask, tones: _Tones, reading: Reading, y: float, form: _Form) -> None:
    board, view, pal, card = mirror.board, ask.view, ask.pal, form is CARD
    tone, raised = view.tone(pal, reading), reading.level in (SEVERITY_WARNING, SEVERITY_CRITICAL)
    _screen(mirror, tones, pal.surface, EDGE, y, y + form.screen, ROW_SCREEN)
    for x, width, color in ((137, 3, tones.low), (140, 2, tones.base), (142, 4, tones.mid), (146, 2, tones.base)):
        mirror.block(x, y, x + width, y + form.spine, color)
    mirror.across(148, y, y + form.spine, tones.core)

    line = fit_line(board, reading, always=card)
    words, dim = ask.now(pal.text), ask.now(pal.text_dim)
    for text, type_, x, base, color, align in ((line.label, line.label_type, LEFT, 15, words, "left"),
                                               (line.second, line.second_type, WIDTH - LEFT, 14, dim, "right")):
        board.seated(text, x, y + base, type_, color, y, y + WING_AT[1], align)
    _wings(mirror, y, tone if raised and not view.old else tones.glyph, tones.detail)
    _gauge(mirror, ask, tones, reading, y, card)

    left, top, _right, foot = WINDOW
    mirror.across(left, y + top, y + foot, pal.surface)
    if reading.level == SEVERITY_CRITICAL:
        mirror.plate(left, y + 15, y + 42, 6, tone)
    elif raised:
        mirror.outline(left, y + 15, y + 42, 6, 2, tone, pal.surface)
    _reading(board, ask, reading, y, tone, card)
    if line.word:
        mirror.plate(AXIS - line.half, y + 1, y + 14, 4, tone)
        _type, baseline = board.seat(line.word, line.word_type, y + 11.4, y + 1, y + 14)
        _centred(board, line.word, baseline, line.word_type, pal.ink)
    if card:
        _pace(mirror, ask, reading, y)


def _gauge(mirror: _Mirror, ask: Ask, tones: _Tones, reading: Reading, y: float, card: bool) -> None:
    """The gauge's two halves, growing out of the spine, and the pace line: low under the time that has gone, high over the rest,
    with a step between them that is the pace mark."""
    board, view, pal = mirror.board, ask.view, ask.pal
    end = GAUGE + GAUGE_L

    def half(x0: float, y0: float, x1: float, y1: float, color: Color) -> None:
        """A block of the right half, and its mirror image."""
        mirror.block(mirror.wide - board.snap(x1), y + y0, mirror.wide - board.snap(x0), y + y1, color)

    if view.old:
        for x in range(GAUGE, end, 6):
            half(x, 46, min(x + 3, end), 48, view.off(pal))
    else:
        half(GAUGE, 44, end, 50, pal.track)
    if reading.percent and reading.percent > 0:
        half(GAUGE, 44, _reach(board, reading, GAUGE, GAUGE_L, card), 50, view.tone(pal, reading))
    if reading.elapsed is not None:
        x = board.snap(GAUGE + GAUGE_L * reading.elapsed)
        low, floor, high, roof = (board.snap(y + at) for at in (51, 53, 40, 42))
        half(GAUGE, 51, x, 53, tones.pace)
        half(x, 40, end + 4, 42, tones.pace)
        mirror.polygons([[(mirror.wide - at, level) for at, level in (
            (x - 3, floor), (x - 1, floor), (x + 3, roof), (x + 3, high), (x + 1, high), (x - 3, low))]], tones.pace)
    if card and reading.cap is not None:
        x = GAUGE + GAUGE_L * min(100.0, max(0.0, reading.cap)) / 100
        half(x - 2.5, 44, x + 2.5, 50, pal.surface)
        half(x - 1.5, 42, x + 1.5, 51, pal.text)


def _reach(board: Board, reading: Reading, start: float, length: float, exact: bool = False) -> float:
    """Where a gauge's fill ends: 2 px from its start at least, and a px short of its end unless the number beside it reads 100."""
    if reading.full(exact):
        return start + length
    return max(start + 2, min(start + length * (reading.percent or 0) / 100, board.snap(start + length) - board.hair(1)))


def _reading(board: Board, ask: Ask, reading: Reading, y: float, tone: Color, card: bool) -> None:
    """The percent in its window: large digits, then a tenth and the sign at the unit's size, centred together on the axis. The
    sign stands first in Turkish."""
    pal, old = ask.pal, ask.view.old
    figure = reading.figure(card)
    if figure is None:
        _centred(board, NO_READING, y + 37, DASHES, ask.view.off(pal))
        return
    outlined, solid = reading.level == SEVERITY_WARNING, reading.level == SEVERITY_CRITICAL
    digits = pal.ink if solid else tone
    sign = digits if outlined or solid or old else pal.text_bright
    type_ = _digits(board, figure, OUTLINED if outlined else DIGITS)
    base, top, foot = y + (38 if outlined else 39), y + WINDOW[1], y + WINDOW[3]
    while True:
        parts = [(figure.before, UNIT, sign, FIGURE_AIR), (figure.number, type_, digits, 0.0 if figure.tenth else FIGURE_AIR),
                 (figure.tenth, UNIT, digits, FIGURE_AIR), (figure.after, UNIT, sign, 0.0)]
        parts = [part for part in parts if part[0]]
        # One baseline for all of it in the window: a decimal comma reaches under the line, so the figure rises, and its digits
        # get smaller, the little they must
        baseline = board.seat_line([(text, kind) for text, kind, _color, _air in parts], base, top, foot)
        if baseline is not None or type_.size <= SMALLEST:
            break
        type_ = type_.at(type_.size - 1)
    widths = [board.width_of(text, kind) + (air if index < len(parts) - 1 else 0.0)
              for index, (text, kind, _color, air) in enumerate(parts)]
    x, baseline = AXIS - sum(widths) / 2, base if baseline is None else baseline
    for (text, kind, color, _air), width in zip(parts, widths):
        board.text(text, x, baseline, kind, color)
        x += width


def _digits(board: Board, figure: Figure, type_: Type) -> Type:
    """The digits' type, smaller for a number over 999 % or one over 100 % with a tenth, so that it stays in its window."""
    room = WINDOW[2] - WINDOW[0] - 8 - FIGURE_AIR - board.width_of(figure.before + figure.tenth + figure.after, UNIT)
    while not board.fits(figure.number, type_, room) and type_.size > SMALLEST:
        type_ = type_.at(type_.size - 1)
    return type_


def _pace(mirror: _Mirror, ask: Ask, reading: Reading, y: float) -> None:
    """The hover card's line under a gauge: the pace on a plate on the axis, and a scoped limit's share at its left."""
    board, pal = mirror.board, ask.pal
    pace, type_, pad, share = fit_pace(board, reading)
    type_, baseline = board.seat(pace, type_, y + 68.4, y + 57, y + 72)
    if share:
        board.text(share, LEFT, y + 68, LEDGE, ask.now(pal.text_dim))
    mirror.plate(AXIS - board.width_of(pace, type_) / 2 - pad, y + 57, y + 72, 4, pal.surface_alt)
    _centred(board, pace, baseline, type_, ask.now(pal.text_bright if reading.pace == "ahead" else pal.text))


def _guard(mirror: _Mirror, ask: Ask, tones: _Tones, y: float) -> None:
    """The hover card's guard screen: its word on a plate, then its lines."""
    board, view, pal = mirror.board, ask.view, ask.pal
    _screen(mirror, tones, pal.surface, EDGE, y, y + _guard_height(board, view), ROW_SCREEN)
    lead, type_ = board.fit(WIDTH - 2 * LEFT - 2 * GUARD_PAD, (view.guard_lead or "",), (MARK, MARK.at(tracking=0.0)))
    type_, baseline = board.seat(lead, type_, y + 18.4, y + 7, y + 22)
    mirror.plate(AXIS - _letters(board, lead, type_) / 2 - GUARD_PAD, y + 7, y + 22, 4,
                 pal.alert if view.holding else pal.surface_alt)
    _centred(board, lead, baseline, type_, pal.ink if view.holding else pal.text_bright)
    for index, (text, kind) in enumerate(guard_lines(board, view)):
        _centred(board, text, y + 38 + GUARD_LINE * index, kind, pal.text)


# ── The strip's parts ─────────────────────────────────────────────────────────

class _Strip(NamedTuple):
    """The strip's numbers for one of common.STRIP_SIZES, for the left half. Each size has numbers of its own, so that at 100 %
    every edge is on a whole px and both halves are alike."""
    width: int
    height: int
    cut: int                            # the wall's
    inset: int                          # the screen's edge, on all four sides
    screen: _Screen
    spine: int                          # its left edge
    bars: tuple[int, int, int, int]     # its bars from the outside in, up to the core
    gauge: tuple[int, int, int, int]    # far end, near end, top, foot. A value's plate starts at the near end too
    key: Type
    key_at: tuple[int, int]             # left edge, baseline
    value: Type
    value_at: tuple[int, int]           # the edge at the spine, baseline
    plate: tuple[int, int, int, int]    # top, foot, width, and the width for four characters
    line: float                         # a warning's outline
    dashes: float                       # the top of the track's dashes
    broken: int                         # no link: the spine is gone above this
    waits: tuple[int, int]              # asked to wait: the filled half's left edge and top
    split: tuple[int, int]              # paused: the gap
    black: tuple[int, int]              # the guard holds: the gap in the spine, the plate in it and the bar on that
    hold: tuple[int, int, int, int]     # left, top, foot, cut
    bar: tuple[int, int, int]           # left, top, foot


STRIP: dict[int, _Strip] = {
    36: _Strip(184, 32, 4, 3, _Screen(3, 3, (3, 5), (8, 9)), 83, (2, 2, 3, 1), (18, 80, 24, 28), Type(600, 11), (18, 19),
               Type(800, 16), (76, 19), (3, 22, 37, 45), 1.45, 25.4, 12, (87, 16), (12, 20), (5, 27), (84, 7, 25, 4), (87, 14, 18)),
    32: _Strip(156, 27, 3, 3, _Screen(2, 2, (2, 4), (6, 7)), 70, (2, 1, 3, 1), (16, 68, 20, 23), Type(600, 9.3), (16, 16),
               Type(800, 13.5), (65, 16), (3, 18, 31, 38), 1.0, 21, 10, (73, 14), (10, 17), (4, 23), (71, 6, 21, 3), (74, 12, 15)),
    30: _Strip(144, 25, 3, 2, _Screen(2, 2, (2, 4), (6, 7)), 65, (1, 1, 3, 1), (14, 63, 19, 22), Type(600, 9), (14, 15),
               Type(800, 12.5), (60, 15), (2, 17, 29, 35), 1.0, 20, 9, (67, 13), (9, 16), (4, 21), (66, 5, 20, 3), (68, 11, 14)),
}                                       # an outline of 1.45 is the recipe's 1.5, and its 1 at 100 %; dashes at 25.4 the same
KEY_ROOM = 16                           # two letters of a key, three at 9 px
DASH_GAP = 3                            # between the two dashes of a missing reading


def _strip_spine(mirror: _Mirror, ask: Ask, tones: _Tones, size: _Strip) -> None:
    """The spine, which is the strip's lamp: whole, split (paused), gone at the top (no link), half filled (asked to wait), or
    cut for the guard's plate while it holds."""
    view, pal = ask.view, ask.pal
    top, foot = (size.inset, size.height - size.inset) if ask.clear else (0, size.height)
    if view.lamp == LAMP_OFFLINE and not view.holding:          # nothing was there: the wall and the screen show
        top = size.broken
    x = size.spine
    for width, color in zip(size.bars, (tones.low, tones.base, tones.mid, tones.base)):
        mirror.block(x, top, x + width, foot, color)
        x += width
    # Powered down, the core keeps the readings' grey: no darker one shows at this size whether the spine is whole
    mirror.across(x, top, foot, ask.now(tones.core))
    if view.holding:
        mirror.across(size.spine, size.black[0], size.black[1], pal.surface)
        left, plate_top, plate_foot, cut = size.hold
        mirror.plate(left, plate_top, plate_foot, cut, pal.alert)
        mirror.across(*size.bar, pal.ink)
    elif view.lamp == LAMP_PAUSED:
        mirror.across(size.spine, *size.split, pal.surface)
    elif view.lamp == LAMP_LIMITED:
        mirror.across(size.waits[0], size.waits[1], foot, view.off(pal))


def _strip_half(mirror: _Mirror, ask: Ask, size: _Strip, reading: Reading, key: str, right: bool) -> None:
    """One window: its key, its percent against the spine, and its gauge. Numbers are the left half's; ``right`` mirrors them."""
    board, view, pal = mirror.board, ask.view, ask.pal
    tone = view.tone(pal, reading)
    far, near, top, foot = size.gauge

    def ends(x0: float, x1: float) -> tuple[float, float]:
        x0, x1 = board.snap(x0), board.snap(x1)
        return (mirror.wide - x1, mirror.wide - x0) if right else (x0, x1)

    def block(x0: float, y0: float, x1: float, y1: float, color: Color) -> None:
        left, end = ends(x0, x1)
        board.block(left, y0, end, y1, color)

    def words(text: str, x: float, baseline: float, type_: Type, color: Color, outer: bool) -> None:
        """A run from its outer edge at ``x``, or up to ``x``."""
        board.text(text, mirror.wide - x if right else x, baseline, type_, color, "left" if outer != right else "right")

    if view.old:
        line = board.snap(size.dashes)
        for x in range(near, far, -4):
            block(max(far, x - 2), line, x, line + board.hair(1), view.off(pal))
    else:
        block(far, top, near, foot, pal.track)
    if reading.percent and reading.percent > 0:
        block(near - _reach(board, reading, 0, near - far), top, near, foot, tone)

    text, type_ = board.fit(KEY_ROOM, (key, key[:2]), (size.key, size.key.at(SMALLEST)))
    words(text, size.key_at[0], size.key_at[1], type_, ask.now(pal.text_dim), outer=True)

    end, baseline = size.value_at
    if reading.whole is None:
        type_ = size.value.at(tracking=DASH_GAP / size.value.size)
        words(NO_READING, end if right else end + DASH_GAP, baseline, type_, view.off(pal), outer=False)
        return
    top, foot, narrow, wide = size.plate
    text, air = reading.whole.text, near - end
    types = [size.value, *(size.value.at(each) for each in range(int(size.value.size) - 1, SMALLEST - 1, -1))]
    text, type_ = board.fit(wide - air, (text,), types)
    left, stop = ends(near - (narrow if board.fits(text, type_, narrow - air) else wide), near)
    if reading.level == SEVERITY_CRITICAL:
        _plate(board, left, top, stop, foot, 3, tone)
        tone = pal.ink
    elif reading.level == SEVERITY_WARNING:
        _outline(board, left, top, stop, foot, 3, size.line, tone, pal.surface)
        # One clear row of px over and under the digits. On the two small sizes at 100 % they are set smaller for it, and stay in
        # the middle of their outline
        clear, wide = board.hair(size.line) + 1 / board.k, board.width_of(text, type_)
        while board.tall(text, type_, top + clear, foot - clear) and type_.size > SMALLEST:
            type_ = type_.at(type_.size - 0.5)
        type_, baseline = board.seat(text, type_, baseline, top + clear, foot - clear)
        end -= (wide - board.width_of(text, type_)) / 2
    words(text, end, baseline, type_, tone, outer=False)


# ── The tray icon's whole pixels ──────────────────────────────────────────────

DOUBLED = 40                    # from this size an icon is the one half as large, each px twice as wide


def _chamfered(size: int, inset: int, cut: int) -> Image.Image:
    """A square less its corners, ``inset`` px in, as a mask: the pixel (i, j) from a corner goes when i + j < ``cut``."""
    mask = Image.new("L", (size, size), 0)
    for row in range(size - 2 * inset):
        give = inset + max(0, cut - min(row, size - 2 * inset - 1 - row))
        mask.paste(255, (give, inset + row, size - give, inset + row + 1))
    return mask


def _icon(size: int, lamp: str, pal: Palette, off: Color | None, level: str, percent: float | None) -> Image.Image:
    """A black screen in a wall plate, the percent rising in a column on each side of a spine, and the spine is the lamp. ``off``
    is the grey of a link that is down, whose icon has no severity. A warning lights the wall. A critical reading fills the
    screen with a red plate round a black slot."""
    if size >= DOUBLED:
        return _icon(size // 2, lamp, pal, off, level, percent).resize((size, size), Image.Resampling.NEAREST)
    wall, cut, half, reach = max(1, size // 12), round(size / 11), (size + 1) // 2, size // 8
    foot, spine, split = size - wall, half - reach, 2 if size < 24 else 3
    tone = off or pal.level(level)
    screen = Image.new("RGBA", (size, size), pal.surface)

    def both(x0: int, y0: int, x1: int, y1: int, color: Color) -> None:
        for left, right in ((x0, x1), (size - x1, size - x0)):
            if right > left and y1 > y0:
                screen.paste(color, (left, y0, right, y1))

    if level == SEVERITY_CRITICAL:
        both(wall, foot - rising(foot - wall, percent), half, foot, tone)
        slot = half - max(1, size // 16)
        both(slot, wall + 3, half, foot - 3, pal.ink)
        if lamp == LAMP_PAUSED:
            both(slot, half - split, half, half + split, tone)
    else:
        if size >= 32:                                          # the rails
            both(3, wall + 1, 4, foot - 1, pal.off_mid if off else pal.accent_alt)
        edge, near = size // 6, spine - max(1, size // 16)
        both(edge, edge, near, size - edge, pal.off_low if off else pal.track)
        both(edge, size - edge - rising(size - 2 * edge, percent), near, size - edge, tone)
        if off:                                                 # a hollow spine, open at the top or half filled
            top, line = wall, 1 if size < 32 else 2
            if lamp == LAMP_OFFLINE:
                top += round((foot - wall) * 0.4)
            both(spine, top, half, foot, off)
            both(spine + line, top + (0 if lamp == LAMP_OFFLINE else line), half, half if lamp == LAMP_LIMITED else foot - line,
                 pal.surface)
        else:
            bars = (pal.spine_low, pal.spine_base, pal.spine_mid, pal.accent)
            for index, color in enumerate((bars[0], *bars[2:]) if reach == 3 else bars[4 - reach:]):
                both(spine + index, wall, spine + index + 1, foot, color)
            if lamp == LAMP_PAUSED:
                both(spine, half - split, half, half + split, pal.surface)

    image = Image.new("RGBA", (size, size), engine.TRANSPARENT)
    image.paste(pal.warn if level == SEVERITY_WARNING else pal.bg, (0, 0), _chamfered(size, 0, cut))
    image.paste(screen, (0, 0), _chamfered(size, wall, cut))
    return image


__all__ = ["DominionLook", "Head", "Line", "fit_head", "fit_line", "fit_message", "fit_pace", "guard_lines"]

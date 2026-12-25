"""Empire: a black field inside a red frame, a quiet copper lattice on it, gauges of triangles, and every slant at 60 degrees.

The recipe is section 4 of design/mockups/starbase/DESIGN_NOTES.md. A filled plate with black words is a state, a deep red one
with copper words is not an alarm, and red is structure, never a reading. Numbers are logical px from a surface's top left
corner, as the recipe gives them; ``y`` is a row's own top.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from functools import lru_cache
from math import ceil, floor, sqrt
from typing import NamedTuple

from PIL import Image, ImageDraw

from usage_monitor.render import engine
from usage_monitor.render.engine import Color, Point, mix
from usage_monitor.render.model import (
    LAMP_LIMITED,
    LAMP_LIVE,
    LAMP_LOADING,
    LAMP_OFFLINE,
    LAMP_PAUSED,
    LAMP_STALE,
    SEVERITY_CRITICAL,
    SEVERITY_WARNING,
)
from usage_monitor.render.skins.starbase.common import (
    NO_READING,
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
    tray_art,
)

# ── The widget and the hover card ─────────────────────────────────────────────

WIDTH = 300
LEFT = 12                       # where the row lamps, the gauges and the hover card's lines start
RIGHT = 288                     # where the percents, the age and the gauges end
LINE = RIGHT - LEFT             # the line that holds a row's lamp, label, word, reset and percent
HEAD_H = 31                     # the head, its rail with it
ROW_TOP = 39
TAB_H = 27
TAB_SLANT = 15.6                # what the name tab loses at its foot
TAB_PADS = (12, 22)
CELLS = 40
GAUGE_H = 11.66
PLATE_H = 15                    # the guard's plates
MESSAGE_H = 25                  # what a message adds
SECOND_LINE = 14                # and its second line
MESSAGE_STEP = 12               # from one of its lines' baseline to the next
MESSAGE_PADS = (12, 8)          # a message's least air on each side, and when it is tight
GUARD_TOP = 13                  # from the last row of the hover card to the rail over the guard's foot
GUARD_H = 35                    # what the guard's foot adds, with its first line
GUARD_LINE = 19                 # and each further line
GUARD_GAP = 14                  # between two of its facts

TITLE = Type(800, 12, 0.12)
STATUS = Type(800, 11, 0.12)
AGE = Type(600, 10, 0.06)
MARK = Type(800, 10, 0.06)      # GUARD and HOLD in the head
LEAD = Type(800, 10, 0.08)      # GUARD ARMED and HOLD in the hover card's foot
MESSAGE = Type(800, 10, 0.08)
LABEL = Type(700, 12, 0.06)
WORD = Type(800, 10, 0.08)      # a severity's word
SECOND = Type(600, 10, 0.04)    # the reset or the share beside a label, and the hover card's lines
NUMBER = Type(800, 21)
SIGN = Type(800, 14)


class _Form(NamedTuple):
    """What differs between the widget's rows and the hover card's. The lattice is pitched to the rows, so a level line falls
    under each label and between two rows; ``lift`` is how far it moves with a message plate, which keeps it there."""
    pitch: float
    last: float                 # the last row's height
    level: float                # the first level line's middle
    tall: float                 # from one level line to the next
    wide: float                 # from one diagonal to the next of its kind
    lift: float


WIDGET = _Form(44.66, 35.66, 36.47, 22.33, 25.79, 2.67)
CARD = _Form(62, 54, 36.5, 20.67, 23.87, 25)
DIMMED = 0.55                   # how much of the lattice is left while the link is down


class Set(NamedTuple):
    """How a row's line is set: its gaps, the pads of its word's plate and of a critical percent's, and the tracking."""
    gap: int
    pad: int
    word: Type
    second: Type
    before: int                 # a critical percent's plate, at the left
    after: int                  # at the right
    least: int                  # a percent's least room


NORMAL = Set(6, 9, WORD, SECOND, 9, 8, 48)
TIGHT = Set(4, 6, WORD.at(tracking=0.04), SECOND.at(tracking=0.0), 6, 5, 0)
FULL_AFTER = 5                  # what a critical percent keeps after it when its row is full
LAMPS = {SEVERITY_WARNING: 11, SEVERITY_CRITICAL: 10}       # a row lamp's width; 10 for a calm one
LAMP_GAP = 6
SMALL_LABELS = (LABEL.at(tracking=0.0), LABEL.at(11, 0.0), LABEL.at(10, 0.0))
SMALL_SECONDS = (SECOND, SECOND.at(tracking=0.0), SECOND.at(9, 0.0))


class Line(NamedTuple):
    """A row's first line as it fits (fit_line): the label and its type, the reset or the share, None when it gave way, and
    whether the row is set tight."""
    label: str
    label_type: Type
    second: str | None
    tight: bool


def number_width(board: Board, figure: Figure | None) -> float:
    """A percent as a row sets it: its number large, its sign small straight beside it."""
    if figure is None:
        return board.width_of(NO_READING, NUMBER)
    return board.width_of(figure.number + figure.tenth, NUMBER) + board.width_of(figure.before + figure.after, SIGN)


def _used(board: Board, reading: Reading, line: Set, label: str, type_: Type, figure: Figure | None) -> float:
    """What a row's line takes with no reset: lamp, label, word and percent, with the gaps between them."""
    width = LAMPS.get(reading.level, 10) + LAMP_GAP + board.width_of(label, type_) + line.gap
    if reading.word:
        width += board.width_of(reading.word, line.word) + 2 * line.pad + line.gap
    number = number_width(board, figure)
    return width + (number + line.before + FULL_AFTER if reading.level == SEVERITY_CRITICAL else max(line.least, number))


def fit_line(board: Board, reading: Reading, card: bool = False) -> Line:
    """What of a row's line fits, in the recipe's order: all of it, tight, the reset's day without its clock, no reset (the
    hover card has it, under the gauge), the label smaller, and only then its shorter names. The word never goes."""
    figure = reading.figure(card)
    label = reading.labels[0]
    share = reading.scoped and reading.share
    for second in () if card else (reading.second, None if share else reading.reset_day):
        for line in (NORMAL, TIGHT):
            if second and (_used(board, reading, line, label, LABEL, figure) + line.gap
                           + board.width_of(second, line.second) <= LINE + 1e-6):
                return Line(label, LABEL, second, line is TIGHT)

    def fits(line: Set, name: str, type_: Type) -> bool:
        return _used(board, reading, line, name, type_, figure) <= LINE + 1e-6

    if fits(NORMAL, label, LABEL):
        return Line(label, LABEL, None, False)
    for name in reading.labels:
        for type_ in (LABEL, *SMALL_LABELS):
            if fits(TIGHT, name, type_):
                return Line(name, type_, None, True)
    room = LINE - _used(board, reading, TIGHT, "", SMALL_LABELS[-1], figure)
    return Line(board.cut(reading.labels[-1], SMALL_LABELS[-1], room), SMALL_LABELS[-1], None, True)


class Side(NamedTuple):
    """What stands right of the status lamp in the head: the link's word, the age and the guard's plate, each None when it has
    no place."""
    word: str | None
    word_type: Type
    age: str | None = None
    age_type: Type = AGE
    mark: str | None = None


class Head(NamedTuple):
    """The head as it fits (fit_head): the name with its type, how wide its tab is at the top, and the rest."""
    title: str
    title_type: Type
    tab: float
    side: Side


LAMP_W = 14                     # the status lamp
HEAD_GAP = 8                    # between the link's word and what stands right of it
MARK_PAD = 8
HEAD_BAND = (7, 29)             # the black band the head's line stands in, under the frame's top band and over the rail
LAMP_TOP = 11.94                # the status lamp's top: its middle on the band's, 18
PLATE_TOP = 10.5                # the guard's plate's top, the same way


def _sides(view: View, card: bool) -> list[list[Side]]:
    """What the head may say beside the name, in groups, the best first: a group is tried beside every form of the name before
    the next one. The hover card says the guard at its foot, so its head keeps the age. A hold never goes: on a live link it
    needs no word beside it and gives up its time, else it is the bare word. While the link is down the age matters more than
    GUARD."""
    close, plain, word = STATUS.at(tracking=0.04), AGE.at(tracking=0.0), view.word
    mark = None if card else view.holds[-1] if view.holding else view.guard if view.armed and not view.old else None
    if mark and view.holding and view.lamp == LAMP_LIVE:
        return [[Side(None, STATUS, mark=hold) for hold in view.holds]]
    small = [Side(word, STATUS.at(size, 0.0), mark=mark) for size in (11, 10, 9)]
    if mark:
        return [[Side(word, STATUS, mark=mark), Side(word, close, mark=mark)], small, [Side(None, STATUS, mark=mark)]]
    ages = [Side(word, STATUS, view.age, AGE), Side(word, close, view.age, plain), Side(word, close, view.age_short, plain)]
    return [[*(ages if view.age else [Side(word, STATUS)]), Side(word, close)], small]


def fit_head(board: Board, view: View, card: bool = False) -> Head:
    """The head, right to left: the guard's plate or the age, the link's word, its lamp, and the name's tab. The age gives way
    first, then the name takes its shorter form, then the link's word shrinks, then it goes beside a plate. The name is cut
    last."""
    def head(title: str, type_: Type, side: Side) -> tuple[Head, float]:
        tab = sum(TAB_PADS) + board.width_of(title, type_)
        right = LAMP_W + (LAMP_GAP + board.width_of(side.word, side.word_type) if side.word else 0.0)
        right += HEAD_GAP + board.width_of(side.mark, MARK) + 2 * MARK_PAD if side.mark else 0.0
        right += HEAD_GAP + board.width_of(side.age, side.age_type) if side.age else 0.0
        return Head(title, type_, tab, side), RIGHT - tab - right

    sides = _sides(view, card)
    for tries in sides:
        for title, type_ in ((view.title[0], TITLE), (view.title[-1], TITLE), (view.title[-1], TITLE.at(tracking=0.04))):
            for side in tries:
                found, room = head(title, type_, side)
                if room >= -1e-6:
                    return found
    type_ = TITLE.at(tracking=0.0)
    _found, room = head("", type_, sides[-1][-1])
    return head(board.cut(view.title[-1], type_, room), type_, sides[-1][-1])[0]


def message_lines(board: Board, message: str) -> tuple[tuple[str, ...], Type]:
    """(the message's lines on its plate, their type): wide, then closer, then in two lines broken at its dot, then smaller."""
    for type_, pad in ((MESSAGE, MESSAGE_PADS[0]), (MESSAGE.at(tracking=0.02), MESSAGE_PADS[1]),
                       (MESSAGE.at(tracking=0.0), MESSAGE_PADS[1])):
        if board.fits(message, type_, LINE - 2 * pad):
            return (message,), type_
    lines = halves(message) or (message,)
    room = LINE - 2 * MESSAGE_PADS[1]
    type_ = next((type_ for type_ in (MESSAGE.at(tracking=0.0), MESSAGE.at(9, 0.0))
                  if all(board.fits(line, type_, room) for line in lines)), MESSAGE.at(9, 0.0))
    return tuple(board.cut(line, type_, room) for line in lines), type_


def _message_height(view: View) -> int:
    if not view.message:
        return 0
    assert view.ruler is not None
    return MESSAGE_H + SECOND_LINE * (len(message_lines(view.ruler, view.message)[0]) - 1)


def guard_facts(board: Board, view: View) -> tuple[str, list[list[tuple[str, Type]]]]:
    """(the words on the guard's plate, what stands after it, broken into lines): the caps while armed; while holding the
    resume time, then each limit over its cap. A fact stays whole."""
    lead = view.holds[0] if view.holding else view.guard_lead or ""
    facts = [*view.guard_resumes[1:], *view.guard_over] if view.holding else list(view.guard_caps)
    lines: list[list[tuple[str, Type]]] = [[]]
    free = LINE - board.width_of(lead, LEAD) - 2 * NORMAL.pad
    for fact in facts:
        text, type_ = board.fit(LINE, (fact,), SMALL_SECONDS)
        width = GUARD_GAP + board.width_of(text, type_)
        if width > free + 1e-6:
            lines.append([])
            free = float(LINE + GUARD_GAP)
        lines[-1].append((text, type_))
        free -= width
    return lead, lines


class EmpireLook:
    """The look of the empire variant."""

    def size(self, view: View, card: bool = False) -> tuple[float, float]:
        form = CARD if card else WIDGET
        height = ROW_TOP + form.pitch * (len(view.rows) - 1) + form.last + 24 + _message_height(view)
        if card and view.guard_lead:
            assert view.ruler is not None
            height += GUARD_H + GUARD_LINE * (len(guard_facts(view.ruler, view)[1]) - 1)
        return WIDTH, height

    def floating(self, ask: Ask) -> Image.Image:
        return self._panel(ask, WIDGET)

    def card(self, ask: Ask) -> Image.Image:
        return self._panel(ask, CARD)

    # ── The panel ──

    def _panel(self, ask: Ask, form: _Form) -> Image.Image:
        view, pal, card = ask.view, ask.pal, form is CARD
        board = ask.board(*self.size(view, card))
        height = board.snap(board.height)
        message = _message_height(view)
        top = ROW_TOP + message
        if not ask.clear:
            board.block(0, 0, WIDTH, height, pal.bg)
            copper = mix(pal.bg, pal.accent_alt, DIMMED) if view.old else pal.accent_alt
            _lattice(board, copper, form, form.level + (form.lift + message - MESSAGE_H if message else 0), height - 13)
        _frame(board, ask, height)
        _head(board, ask, fit_head(board, view, card))
        if message:
            _say(board, ask, message_lines(board, view.message or ""))
        lines = [fit_line(board, reading, card) for reading in view.rows]
        tight = any(line.tight for line in lines)       # one tight row sets every row with a word tight, so the plates match
        for index, (reading, line) in enumerate(zip(view.rows, lines)):
            y = board.snap(top + form.pitch * index)
            if ask.clear:
                board.polygon(_cut_box(board, 6, y - 4.5, WIDTH - 6, y + 37.66, 4, 6.93), pal.bg)
            _row(board, ask, reading, line._replace(tight=line.tight or tight and bool(reading.word)), y, card)
        if card and view.guard_lead:
            _guard(board, ask, board.snap(top + form.pitch * (len(view.rows) - 1) + form.last + GUARD_TOP), height)
        _trim(board, WIDTH, height, 9, 15.6)
        return board.image

    # ── The strip ──

    def strip(self, ask: Ask, height: float) -> Image.Image:
        ask = replace(ask, scale=ask.scale * SHRINK[strip_size(height)])        # drawn at its size, words too
        view, pal, ruler = ask.view, ask.pal, ask.board(1, 1)
        items = [_item(ruler, tag, reading) for tag, reading in zip(view.windows, view.rows)]
        width = ruler.snap(STRIP_LEFT + sum(item.width + STRIP_GAP for item in items) + LAMP_W + STRIP_RIGHT)
        board = ask.board(width, STRIP_H)
        rail, foot = board.hair(1.5), board.snap(STRIP_H)
        board.block(0, 0, width, foot, ask.lit(pal.border_dim if view.old else pal.border))
        board.block(10, rail, width - 10, foot - rail, None if ask.clear else pal.bg)
        x = float(STRIP_LEFT)
        for item, reading in zip(items, view.rows):
            if ask.clear:                               # the words, the gauge and the triangle need black behind them
                wide = max(item.width + 8, 60 if reading.word else 0)
                board.polygon(_cut_box(board, x - 4, 1.5, x - 4 + wide, 30.5, 3, 5.2), pal.bg)
            _strip_item(board, ask, item, reading, x)
            x += item.width + STRIP_GAP
        x = width - STRIP_RIGHT - LAMP_W
        if ask.clear:
            _plate(board, x - 4, 6.5, x + 18, 25.5, pal.bg)
        if view.holding:
            _stop(board, pal, x, 9.94)
        else:
            _lamp(board, ask, x, 9.94, alone=True)
        _trim(board, width, foot, 9.2, foot / 2)
        return board.image

    # ── The tray icon ──

    def tray(self, ask: Ask, size: int) -> Image.Image:
        view, level = ask.view, ask.view.tray_level
        return _icon(size, view.lamp, ask.pal, ask.now(ask.pal.level(level)), level, view.rows[0].percent)


# ── Shapes ────────────────────────────────────────────────────────────────────

SLANT = 0.2887                          # a plate's corner, of its height: 60 degrees


def _hexagon(x0: float, y0: float, x1: float, y1: float, corner: float) -> list[Point]:
    middle = (y0 + y1) / 2
    return [(x0 + corner, y0), (x1 - corner, y0), (x1, middle), (x1 - corner, y1), (x0 + corner, y1), (x0, middle)]


def _plate(board: Board, x0: float, y0: float, x1: float, y1: float, color: Color, corner: float | None = None) -> None:
    """A flat plate with pointed ends, its level edges on whole px."""
    corner = SLANT * (y1 - y0) if corner is None else corner
    board.polygon(_hexagon(x0, board.snap(y0), x1, board.snap(y1), corner), color)


def _cut_box(board: Board, x0: float, y0: float, x1: float, y1: float, across: float, down: float) -> list[Point]:
    """A box with its four corners cut, its sides on whole px."""
    x0, y0, x1, y1 = (board.snap(value) for value in (x0, y0, x1, y1))
    return [(x0 + across, y0), (x1 - across, y0), (x1, y0 + down), (x1, y1 - down), (x1 - across, y1), (x0 + across, y1),
            (x0, y1 - down), (x0, y0 + down)]


def _trim(board: Board, width: float, height: float, across: float, down: float) -> None:
    """The finished picture's outline: its four corners are cleared, once and last, so no dark line shows round it on a light
    desktop. Board.trim_shape gives the same picture, but works on all of it to change these."""
    for x, side in ((0.0, 1), (width, -1)):
        for y, way in ((0.0, 1), (height, -1)):
            board.polygon([(x, y), (x + across * side, y), (x, y + down * way)], None)


# ── The panel's parts ─────────────────────────────────────────────────────────

@lru_cache(maxsize=32)
def _diagonals(width: int, height: int, level: float, wide: float, slope: float, line: float) -> Image.Image:
    """The lattice's two slanted families as coverage, in device px: lines ``line`` thick that cross each other on ``level``,
    one of the crossings in the middle. Drawn 4 times larger: the board's 8 took most of a first draw's time for lines this
    quiet."""
    times = 4
    mask = Image.new("L", (width * times, height * times), 0)
    draw = ImageDraw.Draw(mask)
    half = line * sqrt(1 + slope * slope) / slope / 2           # half of what a line takes of a level one
    reach = ceil((width / 2 + height / slope) / wide)
    for index in range(-reach, reach + 1):
        for lean in (slope, -slope):
            top = width / 2 + wide * index - level / lean       # where it crosses the mask's top edge, and its foot
            foot = top + height / lean
            draw.polygon([(x * times - 0.5, y * times - 0.5) for x, y in (
                (top - half, 0), (top + half, 0), (foot + half, height), (foot - half, height))], fill=255)
    return mask.reduce(times)


def _lattice(board: Board, color: Color, form: _Form, level: float, foot: float) -> None:
    """The copper lines on the field, from the head's rail to the foot's: one family level, two at 60 degrees. They are the
    ground words stand on, as quiet as it, so the frame check leaves them out (tests/frame_layout.py calls this by name)."""
    top, foot = board.edge(HEAD_H), board.edge(foot)
    line = board.edge(board.hair(1))
    for index in range(-1, ceil((foot / board.k - level) / form.tall)):
        y = board.edge(level + form.tall * index - 0.5)
        if top <= y < foot:
            board.image.paste(color, (0, y, board.image.width, min(y + line, foot)))
    mask = _diagonals(board.image.width, foot - top, round(level * board.k - top, 3), round(form.wide * board.k, 3),
                      2 * form.tall / form.wide, round(board.k, 3))
    board.image.paste(color, (0, top), mask)


def _red(ask: Ask) -> Color:
    """The frame's colour: deep red while the link is down."""
    return ask.lit(ask.pal.border_dim if ask.view.old else ask.pal.border)


def _frame(board: Board, ask: Ask, height: float) -> None:
    """The bands, the thin sides and the two rails. The panel's outline is cut last (_trim), so the parts are square here."""
    red, side = _red(ask), board.hair(2)
    top, foot, right = board.snap(7), height - board.snap(9), WIDTH - side
    if ask.clear:                                       # the head keeps its black: its words stand on it
        board.block(side, top, right, 29, ask.pal.bg)
    board.block(0, 0, WIDTH, top, red)
    board.block(0, foot, WIDTH, height, red)
    board.rule(0, top, side, foot, red)
    board.rule(right, top, WIDTH, foot, red)
    board.polygons([[(x, y), (x + 5.3 * across, y), (x, y + 9.1 * down)] for x, across in ((side, 1), (right, -1))
                    for y, down in ((top, 1), (foot, -1))], red)
    board.rule(side, 29, right, 31, red)
    low = height - board.snap(11)
    board.rule(side, low - side, right, low, red)


def _head(board: Board, ask: Ask, head: Head) -> None:
    view, pal = ask.view, ask.pal
    # While the link is down the name is a light word on deep red, so its tab does not answer the pointer, or it would fade: the
    # band over it does
    board.polygon([(0, 0), (head.tab, 0), (head.tab - TAB_SLANT, board.snap(TAB_H)), (0, board.snap(TAB_H))],
                  pal.border_dim if view.old else _red(ask))
    if view.old:
        board.block(0, 0, head.tab, 7, _red(ask))
    name = pal.text_bright if view.loading else ask.now(pal.ink)
    board.seated(head.title, TAB_PADS[0], 20, head.title_type, name, 0, TAB_H)

    # The line right of the name stands in the middle of the black band: the plate, the age and the link's word, and the lamp
    x, side = float(RIGHT), head.side
    if side.mark:
        hold, top, foot = view.holding, PLATE_TOP, PLATE_TOP + PLATE_H
        wide = board.width_of(side.mark, MARK) + 2 * MARK_PAD
        _plate(board, x - wide, top, x, foot, pal.alert if hold else pal.track)
        board.seated(side.mark, x - wide + MARK_PAD, board.centred(top, foot, (side.mark, MARK)), MARK,
                     pal.ink if hold else pal.text, top, foot)
        x -= wide + HEAD_GAP
    if side.age:
        board.seated(side.age, x, board.centred(*HEAD_BAND, (side.age, side.age_type)), side.age_type, ask.now(pal.text_dim),
                     *HEAD_BAND, "right")
        x -= board.width_of(side.age, side.age_type) + HEAD_GAP
    if side.word:
        board.seated(side.word, x, board.centred(*HEAD_BAND, (side.word, side.word_type)), side.word_type, ask.now(pal.accent),
                     *HEAD_BAND, "right")
        x -= board.width_of(side.word, side.word_type) + LAMP_GAP
    _lamp(board, ask, x - LAMP_W, LAMP_TOP)


def _say(board: Board, ask: Ask, said: tuple[tuple[str, ...], Type]) -> None:
    """The message on its plate: a state, so it is lit in the tone of what is old."""
    (lines, type_), tone = said, ask.view.off(ask.pal)
    top, foot = 38.0, 54.0 + SECOND_LINE * (len(lines) - 1)
    if len(lines) == 1:
        _plate(board, LEFT, top, RIGHT, foot, tone, 4.6)
    else:
        board.polygon(_cut_box(board, LEFT, top, RIGHT, foot, 4.6, 8), tone)
    first = board.centred(top, foot, *((line, type_) for line in lines), step=MESSAGE_STEP)     # the lines in its middle
    for index, line in enumerate(lines):
        baseline = first + MESSAGE_STEP * index
        board.seated(line, (LEFT + RIGHT) / 2, baseline, type_, ask.pal.ink, top if not index else baseline - 10,
                foot if line is lines[-1] else baseline + 2, "centre")


def _row(board: Board, ask: Ask, reading: Reading, line: Line, y: float, card: bool) -> None:
    view, pal = ask.view, ask.pal
    tone = view.tone(pal, reading)
    figure, set_ = reading.figure(card), TIGHT if line.tight else NORMAL
    _first_line(board, ask, reading, line, set_, figure, y)

    top, foot = y + 24, board.snap(y + 24 + GAUGE_H)
    board.block(LEFT, top, RIGHT, foot, pal.bg)         # no lattice between the cells
    lit = reading.lit(CELLS, exact=card)
    _gauge(board, LEFT, top, foot, LINE, CELLS, lit, tone, pal.track)
    if card and reading.cap is not None:
        _past_cap(board, pal, top, foot, next((k for k in range(lit, CELLS) if k / CELLS * 100 >= reading.cap), CELLS))
    if reading.elapsed is not None:
        x = LEFT + LINE * reading.elapsed
        board.polygon([(x - 3.5, board.snap(y + 18)), (x + 3.5, board.snap(y + 18)), (x, board.snap(y + 24))],
                      ask.now(pal.text))
    if card:
        _info(board, ask, reading, y)


def _first_line(board: Board, ask: Ask, reading: Reading, line: Line, set_: Set, figure: Figure | None, y: float) -> None:
    """Lamp, label, word, reset and percent: the label, the reset and a calm percent on the approved figures' baselines, the
    word and a critical percent in the middle of their plates."""
    pal, level, tone = ask.pal, reading.level, ask.view.tone(ask.pal, reading)
    x = LEFT + LAMPS.get(level, 10)
    if level == SEVERITY_CRITICAL:
        board.polygon([(LEFT, board.snap(y + 3)), (x, y + 9), (LEFT, board.snap(y + 15))], tone)
    elif level == SEVERITY_WARNING:
        board.polygon([(LEFT + 5.5, board.snap(y + 4)), (x, board.snap(y + 14)), (LEFT, board.snap(y + 14))], tone)
    else:
        board.polygon([(LEFT, board.snap(y + 4.5)), (x, board.snap(y + 4.5)), (LEFT + 5, board.snap(y + 13.5))], pal.track)
    x += LAMP_GAP
    x += board.text(line.label, x, y + 12, line.label_type, ask.now(pal.text)) + set_.gap
    if reading.word:
        wide = board.width_of(reading.word, set_.word) + 2 * set_.pad
        _plate(board, x, y + 2, x + wide, y + 16, tone, 4)
        board.seated(reading.word, x + set_.pad, board.centred(y + 2, y + 16, (reading.word, set_.word)), set_.word, pal.ink,
                     y + 2, y + 16)
        x += wide + set_.gap

    number = number_width(board, figure)
    spare = RIGHT - x - number - (board.width_of(line.second, set_.second) + set_.gap if line.second else 0.0)
    start = RIGHT - number
    # A tight row keeps of the percent's box what it can, with as much air on the other side of the reset
    left = start - max(0.0, NORMAL.least - number if set_ is NORMAL else min(NORMAL.least - number, spare / 2))
    baseline = y + 13
    if level == SEVERITY_CRITICAL:                  # the number knocked out of a plate, which draws in when its row is full
        after = min(float(set_.after), max(float(FULL_AFTER), spare - set_.before))
        start = RIGHT - after - number
        left = start - set_.before
        _plate(board, left, y - 3, RIGHT, y + 21, tone, 5)
        # Its figures in the middle of the plate, and the sign on their baseline
        baseline = board.centred(y - 3, y + 21, (figure.number + figure.tenth if figure else NO_READING, NUMBER))
    ink = pal.ink if level == SEVERITY_CRITICAL else tone
    if figure is None:
        board.text(NO_READING, start, baseline, NUMBER, ask.now(pal.text_dim))
    else:
        for text, type_ in ((figure.before, SIGN), (figure.number + figure.tenth, NUMBER), (figure.after, SIGN)):
            if text:
                start += board.text(text, start, baseline, type_, ink)
    if line.second:
        board.text(line.second, left - set_.gap, y + 11, set_.second, ask.now(pal.text_dim), "right")


def _cells(x: float, top: float, foot: float, width: float, count: int) -> list[list[Point]]:
    """A gauge's triangles, up and down by turns, each half a cell after the last, 1.6 px of black between two."""
    cell = 2 * width / (count + 1)
    found: list[list[Point]] = []
    for index in range(count):
        a, b = x + cell / 2 * index + 0.9, x + cell / 2 * (index + 2) - 0.9
        found.append([((a + b) / 2, foot - 1.6), (a, top), (b, top)] if index % 2 else
                     [((a + b) / 2, top + 1.6), (b, foot), (a, foot)])
    return found


def _gauge(board: Board, x: float, top: float, foot: float, width: float, count: int, lit: int, on: Color, rest: Color
           ) -> None:
    cells = _cells(x, top, foot, width, count)
    board.polygons(cells[lit:], rest)
    board.polygons(cells[:lit], on)


def _past_cap(board: Board, pal: Palette, top: float, foot: float, first: int) -> None:
    """The cells from the guard's cap on are hollow: the same triangles with a thin wall, on the hover card alone."""
    cells = _cells(LEFT, top, foot, LINE, CELLS)[first:]
    board.polygons(cells, pal.border)
    holes = []
    for shape in cells:
        (x, tip), (_b, base), _a = shape
        down = 1 if base > tip else -1
        holes.append([(x, tip + 2.4 * down), (x + 3.75, base - 1.2 * down), (x - 3.75, base - 1.2 * down)])
    board.polygons(holes, pal.bg)


def _info(board: Board, ask: Ask, reading: Reading, y: float) -> None:
    """The hover card's line under a gauge: the reset and the pace, each on black of its own."""
    pal = ask.pal
    reset, type_ = board.fit(LINE, (reading.reset or reading.reset_none,), SMALL_SECONDS)
    wide = board.width_of(reset, type_)
    pace = next((text for text in reading.paces if board.fits(text, SECOND, LINE - wide - NORMAL.gap)), None)
    top, foot = y + 40.66, y + 53.66
    board.block(LEFT - 3, top, LEFT + wide + 3, foot, pal.bg)
    board.seated(reset, LEFT, y + 50, type_, ask.now(pal.text_dim), top, foot)
    if pace:
        board.block(RIGHT - board.width_of(pace, SECOND) - 3, top, RIGHT + 3, foot, pal.bg)
        board.seated(pace, RIGHT, y + 50, SECOND, ask.now(pal.text if reading.pace == "ahead" else pal.text_dim), top, foot, "right")


def _guard(board: Board, ask: Ask, y: float, height: float) -> None:
    """The hover card's foot: a rail and a black bar, as the head has, with the guard's plate and its facts."""
    view, pal = ask.view, ask.pal
    lead, lines = guard_facts(board, view)
    side, hold = board.hair(2), view.holding
    tone = ask.now(pal.text)
    bar = height - board.snap(11) - side
    board.block(side, y, WIDTH - side, bar, pal.bg)
    board.rule(side, y, WIDTH - side, y + side, _red(ask))
    # The plate's words and the facts beside it share a baseline, and with the facts' further lines (a whole number of device px
    # apart, so none rounds away from the others) they stand in the middle of the black under the rail. The plate stands round
    # its words.
    step = board.snap(GUARD_LINE)
    last = " ".join(text for text, _type in lines[-1]) if len(lines) > 1 else ""
    baseline = board.centred(y + side, bar, (lead, LEAD), *([(last, SECOND)] if last else []), step=step * (len(lines) - 1))
    up, down = board.capitals(lead, LEAD)
    middle = baseline - (up - down) / 2
    top, foot = board.snap(middle - PLATE_H / 2), board.snap(middle + PLATE_H / 2)
    _plate(board, LEFT, top, LEFT + board.width_of(lead, LEAD) + 2 * NORMAL.pad, foot, pal.alert if hold else pal.track)
    lead_type, seat = board.seat(lead, LEAD, baseline, top, foot)
    board.text(lead, LEFT + NORMAL.pad, seat, lead_type, pal.ink if hold else tone)
    for index, facts in enumerate(lines):               # on the plate's baseline, then a line lower each
        x = float(LEFT)
        if not index:                                   # beside the plate the facts end at the right edge
            x = RIGHT - sum(board.width_of(*fact) for fact in facts) - GUARD_GAP * (len(facts) - 1)
        for text, type_ in facts:
            x += board.text(text, x, baseline + step * index, type_, tone) + GUARD_GAP


# ── The status lamp ───────────────────────────────────────────────────────────

# The six triangles of a hexagon, in a box of 14 x 12.12, from the top one clockwise
SIXTHS: tuple[tuple[Point, ...], ...] = (
    ((7, 5.01), (4.41, 0.53), (9.59, 0.53)), ((7.91, 5.54), (10.5, 1.05), (13.09, 5.54)),
    ((7.91, 6.59), (13.09, 6.59), (10.5, 11.08)), ((7, 7.11), (9.59, 11.6), (4.41, 11.6)),
    ((6.09, 6.59), (3.5, 11.08), (0.91, 6.59)), ((6.09, 5.54), (0.91, 5.54), (3.5, 1.05)))
# The hollow lamp's wall: the outer and the inner corner at each point, from the top left one clockwise
WALL: tuple[tuple[Point, Point], ...] = (
    ((3.5, 0), (4.37, 1.5)), ((10.5, 0), (9.63, 1.5)), ((14, 6.06), (12.27, 6.06)), ((10.5, 12.12), (9.63, 10.62)),
    ((3.5, 12.12), (4.37, 10.62)), ((0, 6.06), (1.73, 6.06)))
# The same wall with no link, on the strip: open from past the corner at the top to past the one at the right, as the tray's
OPEN: tuple[Point, ...] = ((9.1, 0), (3.5, 0), (0, 6.06), (3.5, 12.12), (10.5, 12.12), (13.5, 6.93), (11.77, 6.93),
                           (9.63, 10.62), (4.37, 10.62), (1.73, 6.06), (4.37, 1.5), (8.57, 1.5))
LIT = {LAMP_LIVE: (0, 1, 2, 3, 4, 5), LAMP_PAUSED: (1, 2, 4, 5), LAMP_LIMITED: (2, 3, 4), LAMP_LOADING: (0,)}


def _lamp(board: Board, ask: Ask, x: float, y: float, alone: bool = False) -> None:
    """The link as a lamp: which of its six triangles are lit, or a hollow hexagon, open at one side when there is no link.
    ``alone``: on the strip no word stands beside it, so it says more by itself. Paused, its dark pair is left out, and two
    pairs stand apart; with no link it opens wider."""
    view, pal = ask.view, ask.pal
    y = board.snap(y)

    def at(points: Sequence[Point]) -> list[Point]:
        return [(x + dx, y + dy) for dx, dy in points]

    tone = ask.now(pal.accent)
    if view.lamp == LAMP_OFFLINE and alone:
        board.polygon(at(OPEN), tone)
        return
    if view.lamp in (LAMP_STALE, LAMP_OFFLINE):
        sides = [at((a[0], b[0], b[1], a[1])) for a, b in zip(WALL, WALL[1:] + WALL[:1])]
        board.polygons([side for index, side in enumerate(sides) if view.lamp == LAMP_STALE or index != 1], tone)
        return
    lit = LIT[view.lamp]
    if not (alone and view.lamp == LAMP_PAUSED):
        board.polygons([at(shape) for index, shape in enumerate(SIXTHS) if index not in lit], pal.track)
    board.polygons([at(SIXTHS[index]) for index in lit], tone)


def _stop(board: Board, pal: Palette, x: float, y: float) -> None:
    """The guard holds, in the lamp's place and size: a solid hexagon with a bar across it."""
    y = board.snap(y)
    board.polygon([(x + dx, y + dy) for (dx, dy), _inner in WALL], pal.alert)
    bar = board.snap(y + 5.06)
    board.block(x + 3, bar, x + 11, bar + board.hair(2), pal.ink)


# ── The strip's parts ─────────────────────────────────────────────────────────

SHRINK = {36: 1.0, 32: 0.84, 30: 0.78}  # how much smaller the one drawing is, by the size the taskbar takes
STRIP_H = 32
STRIP_LEFT, STRIP_RIGHT = 17, 15        # to the first item, and after the lamp
STRIP_GAP = 11
STRIP_CELLS = 8
STRIP_GAUGE = 42
STRIP_BASE = 14.9               # 15, and rounded up at 150 %, as the figures have it; a critical percent stands 1 px lower
TAG = Type(700, 11, 0.06)
TAG_ROOM = 17
VALUE = Type(800, 16)


class Item(NamedTuple):
    """One window on the strip: its tag and its percent, with where the percent starts and how wide it all is."""
    tag: str
    tag_type: Type
    value: str
    at: float
    number: float
    width: float


def _item(board: Board, tag: str, reading: Reading) -> Item:
    type_ = next((type_ for type_ in (TAG, TAG.at(10)) if board.fits(tag, type_, TAG_ROOM)), TAG.at(9))
    value = reading.whole.text if reading.whole else NO_READING
    at, number = board.width_of(tag, type_) + 4, board.width_of(value, VALUE)
    at += max(0.0, STRIP_GAUGE - at - number) / 2               # a short value stands in the middle of what is left over it
    return Item(tag, type_, value, at, number, max(STRIP_GAUGE, at + number))


def _strip_item(board: Board, ask: Ask, item: Item, reading: Reading, x: float) -> None:
    """The marks take free room: the triangle stands right of the gauge and the critical plate fills the gaps round its number,
    so no state moves a part."""
    pal, tone = ask.pal, ask.view.tone(ask.pal, reading)
    board.text(item.tag, x, STRIP_BASE, item.tag_type, ask.now(pal.text))
    start, critical = x + item.at, reading.level == SEVERITY_CRITICAL
    if critical:
        _plate(board, start - 3.5, 2.5, start + item.number + 4, 17, tone, 4.2)
    color = pal.ink if critical else tone if reading.whole else ask.now(pal.text_dim)
    board.text(item.value, start, STRIP_BASE + critical, VALUE, color)
    top, foot = board.snap(20.5), board.snap(28.5)
    _gauge(board, x, top, foot, STRIP_GAUGE, STRIP_CELLS, reading.lit(STRIP_CELLS), tone, pal.track)
    if critical:
        board.polygon([(x + 46, top), (x + 53, (top + foot) / 2), (x + 46, foot)], tone)
    elif reading.level == SEVERITY_WARNING:
        board.polygon([(x + 49.5, top), (x + 54, foot), (x + 45, foot)], tone)


# ── The tray icon's whole pixels ──────────────────────────────────────────────

MARKS = {16: (8, 7), 20: (10, 9), 24: (10, 9), 32: (14, 12)}        # a severity's triangle: its long side and its depth
RISE = 0.866                            # a flat hexagon's half height, of its half width
# The sixths of the icon's lamp, from the right one at the top against the clock: what each lamp lights
ICON_LIT = {LAMP_PAUSED: (0, 2, 3, 5), LAMP_LIMITED: (3, 4, 5), LAMP_LOADING: (1,)}


def _sixth(dx: float, dy: float) -> int:
    """Which sixth of a hexagon a point off its middle is in: 0 at the upper right, then against the clock."""
    if abs(dy) > abs(dx) * 2 * RISE:
        return 1 if dy < 0 else 4
    return (0 if dx > 0 else 2) if dy < 0 else 5 if dx > 0 else 3


def _icon(size: int, lamp: str, pal: Palette, tone: Color, level: str, percent: float | None) -> Image.Image:
    """A red hexagon that is a tank: it fills from the foot with the session percent, and a severity's triangle is knocked out
    of it. While the link is not live it is the status lamp instead."""
    base, times = tray_art(size, tuple(MARKS))

    def to(value: int) -> int:
        return max(1, round(value * times)) if times > 1 else value

    middle, wall = size / 2, to(1 if base < 24 else 2)
    long, deep = (max(1, round(value * times)) for value in MARKS[base])
    ring, seam, level_seam = to(2 if base < 32 else 3) * 1.155, to(1 if base < 32 else 2), to(1)
    live = lamp == LAMP_LIVE
    frame = pal.border if lamp in (LAMP_LIVE, LAMP_PAUSED) else pal.border_dim

    def inside(dx: float, dy: float, inset: float) -> bool:
        half = middle - inset
        return abs(dy) < half * RISE and abs(dx) < half - abs(dy) / (2 * RISE)

    low = round(middle + (middle - 2 * wall) * RISE)
    full = low - rising(low - round(middle - (middle - 2 * wall) * RISE), percent)

    def marked(dx: float, dy: float) -> bool:
        if level == SEVERITY_WARNING:
            row, side = floor(dy + deep // 2 + 1), abs(dx)
        elif level == SEVERITY_CRITICAL:
            row, side = floor(deep - deep * 2 // 5 - dx), abs(dy)
        else:
            return False
        return 0 <= row < deep and side < max(1, round((row + 1) * long / 2 / deep))

    def inner(dx: float, dy: float, y: int) -> Color:
        """The colour of a pixel of the inside."""
        if live:
            return pal.bg if marked(dx, dy) else tone if y >= full else pal.track
        if lamp in (LAMP_STALE, LAMP_OFFLINE):
            gone = lamp == LAMP_OFFLINE and dy < 1 and dx > 0 and -dy < 2.9 * dx       # open from the right corner on
            return pal.bg if gone or inside(dx, dy, 2 * wall + ring) else tone
        if abs(dy) < level_seam or abs(abs(dy) - 2 * RISE * abs(dx)) < seam:
            return pal.bg
        return tone if _sixth(dx, dy) in ICON_LIT[lamp] else pal.track

    image = Image.new("RGBA", (size, size), engine.TRANSPARENT)
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            dx, dy = x + 0.5 - middle, y + 0.5 - middle
            if inside(dx, dy, 0):
                pixels[x, y] = (inner(dx, dy, y) if inside(dx, dy, 2 * wall) else pal.bg if inside(dx, dy, wall) else frame)
    return image


__all__ = ["EmpireLook", "Head", "Line", "Side", "fit_head", "fit_line", "guard_facts", "message_lines", "number_width"]

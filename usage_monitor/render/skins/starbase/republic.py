"""Republic: keystone outlines, slanted keys and widely spaced words.

The recipe is section 5 of design/mockups/starbase/DESIGN_NOTES.md. One rule carries every state: what tells a state is a slanted
key (lit, hollow, broken or barred), and what only holds a value is a keystone outline. Keystones alternate: wide at the top, then
wide at the foot. Numbers are logical px from a surface's top left corner, as the recipe gives them; ``y`` is a row's own top.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from math import ceil, floor
from typing import NamedTuple

from PIL import Image

from usage_monitor.render import engine
from usage_monitor.render.engine import Color, Point, mix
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
    STRIP_SIZES,
    Ask,
    Board,
    Figure,
    Palette,
    Reading,
    Type,
    View,
    halves,
    rising,
)

# ── The widget and the hover card ─────────────────────────────────────────────

WIDTH = 300
SLOPE = 18                      # how far each side of the plate comes in from its head to its foot
LEFT = 28                       # where labels, resets and the message box start
END = 196                       # where a row's words end
HEAD_LEFT = 14                  # the title
HEAD_RIGHT = 282                # the right edge of the last key
KEY_TOP, KEY_FOOT = 8, 22       # the keys in the head
HEAD_BASE = 19
KEY_GAP = 10                    # between two keys
TITLE_GAP = 8                   # between the title and the foot of the first key
ROW_TOP = 37
CELLS = 12
CHIP_H = 13
MESSAGE_ROOM = 224
MESSAGE_LINE = 14
GUARD_LEFT, GUARD_END = 39, 259     # the guard panel's words
GUARD_LINE = 15

TITLE = Type(700, 11, 0.14)         # the title, and the lead of the guard panel
STATUS = Type(700, 11, 0.12)
GUARD = Type(700, 11, 0.1)
MESSAGE = Type(700, 11, 0.05)
AGE = Type(600, 11, 0.1)
LABEL = Type(700, 12, 0.1)
CHIP = Type(700, 11, 0.1)
RESET = Type(600, 11, 0.08)
INFO = Type(600, 11, 0.05)          # the hover card's pace and the guard panel's lines

LEAN = 0.7                          # a key's sides go this far right for each px up: 35 degrees
TIP = LEAN / 2                      # of a key's height: how far its tips stand out from its middle
LAMP_PADS = 34                      # a status key less its word, with a lamp and without one
PLAIN_PADS = 19
GUARD_PADS = 18
CLUSTER = (10.7, 23)                # the three boxes after the title: how far after it, and how wide


class _Form(NamedTuple):
    """What differs between the widget's rows and the hover card's."""
    pitch: int
    height: int                     # of the panel with no row
    hairline: int                   # over a row's top
    warning: tuple[int, int]        # the warning's rule


WIDGET = _Form(pitch=49, height=53, hairline=4, warning=(221, 36))
CARD = _Form(pitch=66, height=50, hairline=5, warning=(218, 43))


class _Digits(NamedTuple):
    """How a reading is set: the number and its sign, each with its baseline, and the sign's right edge."""
    number: Type
    base: float
    sign: Type
    sign_base: float
    right: int


ON_WIDGET = _Digits(Type(700, 29), 32, Type(700, 16), 27.5, 266)
ON_CARD = _Digits(Type(700, 27), 37.5, Type(700, 16), 33, 264)
TENTHS = _Digits(Type(700, 22), 35, Type(700, 13), 31.5, 264)
SIGN_FIRST = 54                     # the widest "%100": its raised sign stands where the keystone's side comes in


# ── What fits ─────────────────────────────────────────────────────────────────

class Line(NamedTuple):
    """A row's first line as it fits (fit_line): the label, its type and the gap to its key; the key's word type, and the room
    before the word and after it, by its advance: the key is as wide as the word and both. The word itself stands by its ink in
    the key's middle (_key_word)."""
    label: str
    type: Type
    gap: int
    chip: Type
    pads: tuple[int, int]


LINES = (Line("", LABEL, 12, CHIP, (8, 9)),
         Line("", LABEL.at(tracking=0.01), 12, CHIP, (8, 9)),
         Line("", LABEL.at(tracking=0.01), 9, CHIP.at(tracking=0.02), (6, 7)),     # the key draws in before the label gets small
         Line("", LABEL.at(10, 0.0), 9, CHIP.at(tracking=0.02), (6, 7)))
LOOSE_END = 188                     # the gauge's end: a key whose tip passes it draws the label closer


def fit_line(board: Board, reading: Reading) -> Line:
    """What of a row's label and key fits: each of LINES in turn, then the label's shorter forms in the same way, and last the
    label is cut. The key and its word stay whole."""
    def room(line: Line, end: int) -> float:
        if not reading.word:
            return END - LEFT
        chip = chip_type(board, reading.word, line.chip)
        return end - LEFT - line.gap - board.width_of(reading.word, chip) - sum(line.pads) - TIP * CHIP_H

    for label in reading.labels:
        for index, line in enumerate(LINES):
            if board.fits(label, line.type, room(line, END if index else LOOSE_END)):
                return line._replace(label=label)
    last = LINES[-1]
    return last._replace(label=board.cut(reading.labels[-1], last.type, room(last, END)))


def chip_type(board: Board, word: str, type_: Type) -> Type:
    return board.seat(word, type_, 11, 1, 1 + CHIP_H)[0]


class Head(NamedTuple):
    """The head as it fits (fit_head): the title, its type and where its boxes start, None when they gave way; the guard's word
    with its type and width, "" for none; the status word the same way, "" when the hold has its place."""
    title: str
    title_type: Type
    cluster: float | None
    guard: str
    guard_type: Type
    guard_width: float
    word: str
    word_type: Type
    word_width: float


def fit_head(board: Board, view: View) -> Head:
    """The head, right to left: the status key, the guard's key beside it or in the place of LINKED while the guard holds, and
    the title. The boxes after the title go first, then the hold's time, then the title's spacing and size. Where that is not
    enough the armed GUARD goes, then the status word draws in; a word is cut last."""
    instead = view.holding and view.lamp == LAMP_LIVE       # any other state keeps its key: a hold and a lost link are two facts
    lamp = view.lamp in (LAMP_LIVE, LAMP_PAUSED, LAMP_OFFLINE, LAMP_LIMITED)
    guards = view.holds if instead else view.holds[-1:] if view.holding else (view.guard, "") if view.armed else ("",)
    titles = [(text, type_) for text in view.title for type_ in TITLE.steps()]
    if instead:
        tries = [(guard, *titles[0]) for guard in guards] + [(guards[-1], *title) for title in titles[1:]]
    else:
        tries = [(guard, *title) for guard in guards for title in titles]

    def laid(guard: str, word: str, status: Type) -> tuple[Head, float]:
        """The two keys, and the room they leave the title."""
        line = 0 if view.holding else board.hair(1)
        guard_type = board.seat(guard, GUARD, HEAD_BASE, KEY_TOP + line, KEY_FOOT - line)[0]
        guard_width = board.width_of(guard, guard_type) + GUARD_PADS if guard else 0.0
        line = board.hair(1) if view.old else 0
        status = board.seat(word, status, HEAD_BASE, KEY_TOP + line, KEY_FOOT - line)[0]
        word_width = board.width_of(word, status) + (LAMP_PADS if lamp else PLAIN_PADS) if word else 0.0
        first = HEAD_RIGHT - guard_width - word_width - (KEY_GAP if guard and word else 0)
        return (Head("", TITLE, None, guard, guard_type, guard_width, word, status, word_width),
                first - TIP * (KEY_FOOT - KEY_TOP) - HEAD_LEFT)

    for status in STATUS.steps():
        for guard, title, type_ in tries:
            head, room = laid(guard, "" if instead else view.word, status)
            if board.fits(title, type_, room - TITLE_GAP):
                after = HEAD_LEFT + board.width_of(title, type_) + CLUSTER[0]
                boxes = after + CLUSTER[1] + KEY_GAP <= HEAD_LEFT + room
                return head._replace(title=title, title_type=type_, cluster=after if boxes else None)
    guard, title, type_ = tries[-1]
    least = board.width_of(board.cut(title, type_, 0), type_)
    word = "" if instead else view.word
    while True:                                             # no word of the catalogs is this long
        head, room = laid(guard, word, STATUS.steps()[-1])
        if room - TITLE_GAP >= least or len(word) < 3:
            return head._replace(title=board.cut(title, type_, room - TITLE_GAP), title_type=type_)
        word = board.cut(word, head.word_type, board.width_of(word, head.word_type) - 1)


def message_lines(board: Board, view: View) -> tuple[Type, tuple[str, ...]]:
    """The message's type and its lines: one, drawn closer before it breaks; else two, broken at its dot."""
    if not view.message:
        return MESSAGE, ()
    full, close, small = MESSAGE.steps()
    two = halves(view.message)
    for lines, types in (((view.message,), (full, close)), (two, (full, close, small)), ((view.message,), (small,))):
        for type_ in types:
            if lines and all(board.fits(line, type_, MESSAGE_ROOM) for line in lines):
                return type_, lines
    return small, tuple(board.cut(line, small, MESSAGE_ROOM) for line in two or (view.message,))


def guard_lines(board: Board, view: View) -> list[str]:
    """The guard panel's words under its lead: the caps while armed; the limits over them, then the resume time on a line of its
    own, while holding. A limit stays with its cap, and a time with what is left of it, where a line can hold both; else each
    breaks before its brackets."""
    room = GUARD_END - GUARD_LEFT

    def kept(fact: str) -> str:
        """A fact glued whole where a line can hold it, else in two: what comes before its brackets, and what is in them."""
        if board.fits(fact + ",", INFO, room):
            return engine.glue(fact)
        before, bracket, rest = fact.partition(" (")
        return f"{engine.glue(before)} {engine.glue('(' + rest)}" if bracket else fact

    stop = "." if view.holding else ""
    lines: list[str] = []
    for said in (", ".join(map(kept, view.guard_over or view.guard_caps)), *map(kept, view.guard_resumes[:1])):
        if said:
            lines += engine.wrap_words(said + stop, lambda line: board.width_of(line, INFO), room)
    return lines


# ── The look ──────────────────────────────────────────────────────────────────

class RepublicLook:
    """The look of the republic variant."""

    def size(self, view: View, card: bool = False) -> tuple[float, float]:
        assert view.ruler is not None
        form = CARD if card else WIDGET
        height = form.height + form.pitch * len(view.rows) + _message_height(view.ruler, view)
        if card and view.guard_lead:
            height += 39 + GUARD_LINE * len(guard_lines(view.ruler, view))
        return WIDTH, height

    def floating(self, ask: Ask) -> Image.Image:
        return self._panel(ask, WIDGET)

    def card(self, ask: Ask) -> Image.Image:
        return self._panel(ask, CARD)

    def _panel(self, ask: Ask, form: _Form) -> Image.Image:
        view, pal, card = ask.view, ask.pal, form is CARD
        width, height = self.size(view, card)
        board = ask.board(width, height)
        if not ask.clear:
            board.block(0, 0, width, height, pal.surface)
        plate = _Stone(0, 0, width, height, SLOPE)
        _ring(board, plate, 2, ask.lit(pal.border), over=2)
        _ring(board, _Stone(9, 31, 291, height - 15, 12), 1, pal.border)
        _head(board, ask)
        _foot(board, ask, height)
        _say(board, ask)
        top = ROW_TOP + _message_height(board, view)
        for index, reading in enumerate(view.rows):
            _row(board, ask, reading, board.snap(top + form.pitch * index), index, form)
        if card and view.guard_lead:
            _guard(board, ask, top + form.pitch * len(view.rows))
        _cut(board, plate)
        return board.image

    # ── The strip ──

    def strip(self, ask: Ask, height: float) -> Image.Image:
        """One drawing, 32 px high, made smaller for a taskbar under 36 px."""
        view, pal, fit = ask.view, ask.pal, strip_fit(height)
        ask = replace(ask, scale=ask.scale * fit)
        ruler = ask.board(1, 1)
        tags = [ruler.fit(TAG_ROOM, (word,), TAG.steps()) for word in view.windows]
        wide = [ruler.width_of(*tag) + TAG_PADS for tag in tags]
        board = ask.board(STRIP_REST + sum(wide), STRIP_H)
        if not ask.clear:
            board.block(0, 0, board.width, STRIP_H, pal.surface)
        plate = _Stone(0, 0, board.width, STRIP_H, 7)
        # Its level lines round down, so a px of black stays between them and a warning's rule or a critical keystone
        _ring(board, plate, 1.5, ask.lit(pal.border), over=2, level=max(1, int(1.5 * board.k + 1e-6)) / board.k)
        _ring(board, _Stone(4, 4, board.width - 4, 28, 6), 1, pal.border_dim)
        x = 17.0
        for reading, (word, type_), key in zip(view.rows, tags, wide):
            shape = _Key(x, 8, key, 16)
            _fill(board, shape, ask.now(pal.accent_alt))
            type_, baseline = board.seat(word, type_, 20, 8, 24)
            _key_word(board, shape, word, type_, baseline, pal.ink)
            _value(board, ask, reading, x + key + 8)
            x += key + 66
        _lamp(board, ask, x - 1)
        _cut(board, plate)
        return board.image

    # ── The tray icon ──

    def tray(self, ask: Ask, size: int) -> Image.Image:
        return _icon(size, ask.view, ask.pal, ask.view.tray_level, ask.view.rows[0].percent)


# ── Keys and keystones ────────────────────────────────────────────────────────

class _Key(NamedTuple):
    """A slanted key. It turns about its middle, so ``x`` and ``w`` are its edges at half height."""
    x: float
    y: float
    w: float
    h: float


def _part(board: Board, key: _Key, top: float | None = None, foot: float | None = None, inset: float = 0.0) -> list[Point]:
    """A key's corners, or those of its part between two heights. The level edges stand on whole px; the slanted ones stay on the
    key's own lines, moved in by ``inset``."""
    y0, y1 = board.snap(key.y if top is None else top), board.snap(key.y + key.h if foot is None else foot)
    left, right, middle = key.x + inset, key.x + key.w - inset, key.y + key.h / 2
    a, b = (middle - y0) * LEAN, (middle - y1) * LEAN
    return [(left + a, y0), (right + a, y0), (right + b, y1), (left + b, y1)]


def _fill(board: Board, key: _Key, color: Color | None) -> None:
    board.polygon(_part(board, key), color)


def _key_word(board: Board, key: _Key, word: str, type_: Type, baseline: float, color: Color) -> None:
    """A key's word on ``baseline``, its italic ink in the middle of the slanted key, row by row (Board.across): an advance puts
    each word where its own letters leave it, and that differs from word to word and from language to language."""
    start = board.across(word, type_, baseline, key.x, key.x + key.w, key.y + key.h / 2, LEAN)
    board.text(word, start, baseline, type_, color)


def _hollow(board: Board, key: _Key, line: float, color: Color, inside: Color) -> None:
    """A key's outline over ``inside``."""
    _fill(board, key, color)
    edge = board.hair(line)
    board.polygon(_part(board, key, board.snap(key.y) + edge, board.snap(key.y + key.h) - edge, line), inside)


def _broken(board: Board, key: _Key, foot: float, top: float, color: Color) -> None:
    """A key in two: what is over ``foot`` and what is under ``top``."""
    board.polygons([_part(board, key, foot=foot), _part(board, key, top=top)], color)


class _Stone(NamedTuple):
    """A keystone in its box. ``d`` is how far its sides come in: at the foot, or at the head when it is under 0."""
    x0: float
    y0: float
    x1: float
    y1: float
    d: float

    def sides(self, board: Board, inset: float = 0.0, line: float = 0.0) -> tuple[Point, Point, Point, Point]:
        """Its corners (top left, top right, bottom right, bottom left), the sides moved in by ``inset`` and the level edges, on
        whole px, by ``line``."""
        head, foot = max(0.0, -self.d), max(0.0, self.d)
        y0, y1 = board.snap(self.y0) + line, board.snap(self.y1) - line
        return ((self.x0 + head + inset, y0), (self.x1 - head - inset, y0), (self.x1 - foot - inset, y1),
                (self.x0 + foot + inset, y1))


def _stone(index: int, wide: tuple[float, float], foot: tuple[float, float], top: float, low: float, d: float) -> _Stone:
    """The keystone of a row: wide at the top, or on every second row at the foot."""
    (x0, x1), slope = (foot, -d) if index % 2 else (wide, d)
    return _Stone(x0, top, x1, low, slope)


def _ring(board: Board, stone: _Stone, line: float, color: Color, over: float = 0.0, level: float | None = None) -> None:
    """A keystone's outline, drawn as its four sides: one shape with a hole would be smoothed over the whole picture. ``over``
    draws the sides that much past the outside, for an outline that is cut there afterwards (_cut). ``level``: how thick its
    level edges are, when that is not ``line`` on whole px."""
    out, within = stone.sides(board), stone.sides(board, line, board.hair(line) if level is None else level)
    (tl, tr, br, bl), (itl, itr, ibr, ibl) = out, within

    def at(a: Point, b: Point, y: float) -> float:
        return a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])

    top, low = itl[1], ibl[1]
    left, right = [(at(tl, bl, y) - over, y) for y in (top, low)], [(at(tr, br, y) + over, y) for y in (top, low)]
    for shape in (((tl[0] - over, tl[1]), (tr[0] + over, tr[1]), right[0], left[0]),
                  (left[1], right[1], (br[0] + over, br[1]), (bl[0] - over, bl[1])),
                  (left[0], itl, ibl, left[1]), (itr, right[0], right[1], ibr)):
        board.polygon(shape, color)


def _cut(board: Board, stone: _Stone) -> None:
    """Takes away all beside the plate's slanted sides, once and last, so no dark line shows along them on a light desktop."""
    tl, tr, br, bl = stone.sides(board)
    board.polygon([(-1, tl[1]), tl, bl, (-1, bl[1])], None)
    board.polygon([tr, (board.width + 1, tr[1]), (board.width + 1, br[1]), br], None)


# ── The panel's parts ─────────────────────────────────────────────────────────

def _message_height(board: Board, view: View) -> int:
    lines = len(message_lines(board, view)[1])
    return 11 + MESSAGE_LINE * lines if lines else 0


def _rows(board: Board, text: str, type_: Type, baseline: float, top: float, foot: float) -> tuple[float, float]:
    """From ``top`` to ``foot`` on whole px, and further where a word's marks do (İ, Ş), so none stands on the desktop."""
    up, down = board.ink(text, type_)
    base = board.snap(baseline)
    return min(board.snap(top), base - ceil(up * board.k) / board.k), max(board.snap(foot), base + ceil(down * board.k) / board.k)


def _free(board: Board, ask: Ask, text: str, x: float, baseline: float, type_: Type, color: Color, top: float, foot: float
          ) -> float:
    """A word on the plate, and where the plate is left out on black of its own from ``top`` to ``foot``. The black reaches as far
    past a word drawn close as past a spaced one."""
    end = x + board.width_of(text, type_)
    if ask.clear:
        tip, (y0, y1) = end + max(9, 10.2 - type_.tracking * type_.size), _rows(board, text, type_, baseline, top, foot)
        board.polygon([(x - 4, y0), (tip, y0), (tip - 9.8, y1), (x - 4, y1)], ask.pal.surface)
    board.text(text, x, baseline, type_, color)
    return end


def _head(board: Board, ask: Ask) -> None:
    view, pal, head = ask.view, ask.pal, fit_head(board, ask.view)
    _free(board, ask, head.title, HEAD_LEFT, HEAD_BASE, head.title_type, pal.border, KEY_TOP, KEY_FOOT)
    _boxes(board, ask, head.cluster)

    def key(left: float, width: float, color: Color, hollow: bool) -> _Key:
        shape = _Key(left, KEY_TOP, width, KEY_FOOT - KEY_TOP)
        _hollow(board, shape, 1, color, pal.surface) if hollow else _fill(board, shape, color)
        return shape

    def seat(text: str, type_: Type, hollow: bool) -> tuple[Type, float]:
        line = board.hair(1) if hollow else 0
        return board.seat(text, type_, HEAD_BASE, KEY_TOP + line, KEY_FOOT - line)

    # The status word keeps its place from the key's right end, whatever lamp stands before it; the guard's word stands by its ink
    # in the middle of its key
    right = HEAD_RIGHT
    if head.word:
        left, tone = HEAD_RIGHT - head.word_width, ask.now(pal.accent)
        key(left, head.word_width, pal.accent_alt if view.lamp == LAMP_PAUSED else tone, view.old)
        _head_lamp(board, view, pal, left + 10)
        type_, baseline = seat(head.word, head.word_type, view.old)
        board.text(head.word, HEAD_RIGHT - 9.5, baseline, type_, tone if view.old else pal.ink, "right")
        right = left - KEY_GAP
    if head.guard:
        left, hollow = right - head.guard_width, not view.holding
        shape = key(left, head.guard_width, pal.alert if view.holding else pal.border, hollow)
        _key_word(board, shape, head.guard, *seat(head.guard, head.guard_type, hollow), pal.ink if view.holding else pal.border)


def _head_lamp(board: Board, view: View, pal: Palette, x: float) -> None:
    """The link's mark in the status key: whole, barred, broken in two or half filled. The other states have none."""
    small, large = _Key(x, 11.5, 7, 7), _Key(x, 11, 8, 8)
    if view.lamp == LAMP_LIVE:
        _fill(board, small, pal.ink)
    elif view.lamp == LAMP_PAUSED:
        for left in (x, x + 4.5):
            _fill(board, small._replace(x=left, w=2.5), pal.ink)
    elif view.lamp == LAMP_OFFLINE:
        _broken(board, large, 14, 16, pal.stale)
    elif view.lamp == LAMP_LIMITED:
        # 10 px with its ring, as on the approved figure. The fill runs on into the key's foot line, so no row of black
        # opens between them where the scale rounds the two feet apart (125%)
        ring = _Key(x, 11, 10, 10)
        _hollow(board, ring, 1, pal.stale, pal.surface)
        board.polygon(_part(board, ring, top=16, foot=KEY_FOOT), pal.stale)


def _boxes(board: Board, ask: Ask, x: float | None) -> None:
    """The stepped cluster after the title: an outline, then two small blocks in the link's colours."""
    if x is None:
        return
    pal, line = ask.pal, board.hair(1)
    x0, y0, x1, y1 = board.snap(x), 10, board.snap(x + 9), 16
    board.block(x0, y0, x1, y1, pal.border_dim)
    board.block(x0 + line, y0 + line, x1 - line, board.snap(y1) - line, None if ask.clear else pal.surface)
    board.block(x + 7, 14, x + 16, 20, ask.now(pal.accent))
    board.block(x + 14, 18, x + 23, 24, ask.now(pal.accent_alt))


def _foot(board: Board, ask: Ask, height: float) -> None:
    """Four small keys, and the age."""
    view, pal = ask.view, ask.pal
    for index, color in enumerate((pal.accent_alt, pal.key_deep, pal.accent, pal.key_mid)):
        _fill(board, _Key(32.1 + 9 * index, height - 11, 6.8, 6), ask.now(color))
    if view.age:
        type_, baseline = board.seat(view.age, AGE, height - 4, height - 14, height - 2)
        start = 266 - board.width_of(view.age, type_)
        if ask.clear:
            y0, y1 = _rows(board, view.age, type_, baseline, height - 14, height - 2)
            board.polygon([(start - 3.6, y0), (270, y0), (270, y1), (start - 12, y1)], pal.surface)
        board.text(view.age, start, baseline, type_, ask.now(pal.text_dim))


def _say(board: Board, ask: Ask) -> None:
    type_, lines = message_lines(board, ask.view)
    if not lines:
        return
    tone, line, foot = ask.view.off(ask.pal), board.hair(1), 39 + MESSAGE_LINE * len(lines)
    board.block(LEFT, 35, 270, foot, tone)
    board.block(board.snap(LEFT) + line, 35 + line, 270 - line, board.snap(foot) - line, ask.pal.surface)
    for index, words in enumerate(lines):
        board.text(words, LEFT + 9, 48 + MESSAGE_LINE * index, type_, tone)


def _row(board: Board, ask: Ask, reading: Reading, y: float, index: int, form: _Form) -> None:
    view, pal, card = ask.view, ask.pal, form is CARD
    tone = view.tone(pal, reading)
    if index and not ask.clear:
        board.rule(LEFT, y - form.hairline, END, y - form.hairline + board.hair(1), pal.track)
    _first_line(board, ask, reading, y, tone)
    _gauge(board, ask, reading, y, tone, card)

    reset = reading.reset or reading.reset_none if card else reading.second or reading.reset_none
    reset, type_ = board.fit(END - LEFT, (reset,), RESET.steps(0.02))
    _free(board, ask, reset, LEFT, y + 41, type_, pal.text_dim, y + 31, y + 43)
    if card:
        pace, type_ = next(((text, type_) for text in reading.paces for type_ in INFO.steps(0.02)
                            if board.fits(text, type_, END - LEFT)), (reading.paces[-1], INFO.at(10, 0.0)))
        ahead = reading.pace == "ahead" and not view.old
        board.text(pace, LEFT, y + 54, type_, pal.text if ahead else pal.text_dim)
    _reading(board, ask, reading, y, index, tone, form)


def _first_line(board: Board, ask: Ask, reading: Reading, y: float, tone: Color) -> None:
    pal, line = ask.pal, fit_line(board, reading)
    end = _free(board, ask, line.label, LEFT, y + 12, line.type, pal.text_dim if ask.view.old else pal.text, y, y + 15)
    if not reading.word:
        return
    type_, baseline = board.seat(reading.word, line.chip, y + 11, y + 1, y + 1 + CHIP_H)
    key = _Key(end + line.gap, y + 1, board.width_of(reading.word, type_) + sum(line.pads), CHIP_H)
    _fill(board, key, tone)
    _key_word(board, key, reading.word, type_, baseline, pal.ink)


def _gauge(board: Board, ask: Ask, reading: Reading, y: float, tone: Color, card: bool) -> None:
    """Twelve keys, and the pace sliver over them in a black edge."""
    pal = ask.pal
    if ask.clear:
        _fill(board, _Key(29, y + 15.5, 161, 15), pal.surface)
    keys = [_part(board, _Key(32 + 13.25 * i, y + 17.5, 10.25, 11)) for i in range(CELLS)]
    lit = reading.lit(CELLS, exact=card)
    board.polygons(keys[:lit], tone)
    board.polygons(keys[lit:], pal.track)
    if reading.elapsed is not None:
        x = 30 + 156 * reading.elapsed
        _hollow(board, _Key(x, y + 15.5, 4, 15), 1, pal.surface, ask.now(pal.text_bright))


def _reading(board: Board, ask: Ask, reading: Reading, y: float, index: int, tone: Color, form: _Form) -> None:
    """The percent: free on the widget, in a keystone of its own on the hover card. A warning puts a slanted rule under it, a
    critical reading a heavy keystone round it."""
    view, pal, card = ask.view, ask.pal, form is CARD
    critical, box = reading.level == SEVERITY_CRITICAL, None
    if card:
        stone = _stone(index, (201, 273), (201, 273), y, y + 57, 6)
        _ring(board, stone, 2 if critical else 1, tone if critical else pal.border_dim)
    else:
        stone = _stone(index, (204, 274), (202, 275), y + 3, y + 40, 5)
        if ask.clear:
            board.polygon(stone.sides(board), pal.surface)
        if critical:
            _ring(board, stone, 2, tone)
            box = (stone.y0, stone.y1)
    if reading.level == SEVERITY_WARNING:
        x, low = form.warning
        _fill(board, _Key(x, y + low, 46, 3), tone)
    figure = reading.figure(card)
    _number(board, figure, y, ON_WIDGET if not card else TENTHS if figure and figure.tenth else ON_CARD,
            tone if figure or view.old else pal.text_dim, box)


def _number(board: Board, figure: Figure | None, y: float, digits: _Digits, color: Color,
            box: tuple[float, float] | None = None) -> None:
    """A percent from its right edge. A sign that comes first (Turkish) stands before the number in the same way, and then 100
    is set a little smaller, so the sign keeps off a critical reading's keystone. In a ``box`` (the widget's critical keystone,
    from its top to its foot) the number's figures stand in its middle, and the sign moves with them."""
    before, number, after = (figure.before, figure.number + figure.tenth, figure.after) if figure else ("", NO_READING, "")
    while before and board.width_of(before, digits.sign) + board.width_of(number, digits.number) > SIGN_FIRST:
        digits = digits._replace(number=digits.number.at(digits.number.size - 1), sign=digits.sign.at(digits.sign.size - 0.5))
    shift = board.centred(*box, (number, digits.number)) - (y + digits.base) if box else 0.0
    x = digits.right - board.text(after, digits.right, y + digits.sign_base + shift, digits.sign, color, "right") - 1
    x -= board.text(number, x, y + digits.base + shift, digits.number, color, "right") + 1
    board.text(before, x, y + digits.sign_base + shift, digits.sign, color, "right")


def _guard(board: Board, ask: Ask, y: float) -> None:
    """The guard's panel, the last keystone inside the display."""
    view, pal, lines = ask.view, ask.pal, guard_lines(board, ask.view)
    panel = _Stone(24, y, 274, y + 27 + GUARD_LINE * len(lines), 5)
    _ring(board, panel, 1, pal.alert if view.holding else pal.border_dim)
    lead, type_ = board.fit(GUARD_END - GUARD_LEFT, (view.guard_lead or "",), TITLE.steps())
    # The lead and its lines, as one block, in the middle of the panel
    first = board.centred(panel.y0, panel.y1, (lead, type_), *((words, INFO) for words in lines), step=GUARD_LINE)
    board.text(lead, GUARD_LEFT, first, type_, pal.alert if view.holding else pal.border)
    for index, words in enumerate(lines, 1):
        board.text(words, GUARD_LEFT, first + GUARD_LINE * index, INFO, pal.text)


# ── The strip's parts ─────────────────────────────────────────────────────────

STRIP_H = 32                        # its one drawing, for a taskbar of 36 px and up
STRIP_REST = 176                    # its width less the two keys
STRIP_CELLS = 8
TAG = Type(700, 12, 0.06)
TAG_PADS = 15                       # a key less its word
TAG_ROOM = 19.5                     # the widest a key's word may be
VALUE = Type(700, 17)


def strip_fit(height: float) -> float:
    """How large the strip is drawn for a taskbar of ``height`` logical px: .84 at 32 and .78 at 30, as approved."""
    whole = floor(height + 0.5)
    return 1.0 if whole >= STRIP_SIZES[0] else round((whole - 5) / STRIP_H, 2)


def _value(board: Board, ask: Ask, reading: Reading, x: float) -> None:
    """A percent over its eight cells. A warning's rule takes the place of the inner outline under them; a critical reading's
    keystone stands over that outline."""
    view, pal, tone = ask.view, ask.pal, ask.view.tone(ask.pal, reading)
    text = reading.whole.text if reading.whole else NO_READING
    stone, start = _Stone(x - 3.5, 3.5, x + 46, 29.5, -3.5), x
    if ask.clear or reading.level == SEVERITY_CRITICAL:
        board.polygon(stone.sides(board), pal.surface)
    if reading.level == SEVERITY_CRITICAL:
        _ring(board, stone, 1.5, tone)
        # The first digit keeps off the keystone's line. 100% fills its room, and its slim 1 is clear as it is
        start += 1.5 if reading.whole and len(reading.whole.number) < 3 else 0
    elif reading.level == SEVERITY_WARNING:
        if not ask.clear:
            _fill(board, _Key(x - 2, 27, 45, 1), pal.surface)
        _fill(board, _Key(x - 2, 28, 45, 1.5), tone)
    board.text(text, start, 19, VALUE, tone if reading.whole or view.old else pal.text_dim)
    # A cell ends a whole px before the next one starts: on a low taskbar its own width would close the gap
    starts = [board.snap(x + 5.125 * i) for i in range(STRIP_CELLS + 1)]
    cells = [(left, 24, following - board.hair(1), 27) for left, following in zip(starts, starts[1:])]
    board.cells(cells, reading.lit(STRIP_CELLS), tone, pal.track)


def _lamp(board: Board, ask: Ask, x: float) -> None:
    """The link as a key: pink, barred, hollow, broken or half filled. While the guard holds, a barred red key has its place."""
    view, pal, key = ask.view, ask.pal, _Key(x, 10, 9, 12)
    if view.holding:                        # 17 px wide: 2 px or more clear of a red keystone beside it (5.6)
        x = board.width - 30.5
        _fill(board, _Key(x, 8, 17, 16), pal.alert)
        _fill(board, _Key(x + 4.5, 14.5, 8, 3), pal.ink)
        return
    if ask.clear:                           # its gaps are black, never the taskbar
        _fill(board, _Key(x - 2, 8, 13, 16), pal.surface)
    off = view.off(pal)
    if view.lamp == LAMP_LIVE:
        _fill(board, key, pal.accent)
    elif view.lamp == LAMP_PAUSED:
        for left in (x, x + 6):
            _fill(board, key._replace(x=left, w=3), pal.accent)
    elif view.lamp == LAMP_OFFLINE:
        _broken(board, key, 14, 18, off)
    else:
        _hollow(board, key, 2, off, pal.surface)
        if view.lamp == LAMP_LIMITED:
            board.polygon(_part(board, key, top=16), off)


# ── The tray icon's whole pixels ──────────────────────────────────────────────

class _Icon(NamedTuple):
    """An icon's numbers, rows and columns as pixel edges."""
    top: int                        # the plate's first row; as many are left free under it
    narrow: int                     # how far the plate comes in on each side, and the key's head goes right
    wall: int                       # the outline
    head: int                       # the key: its rows, its left edge at the foot, its width, and how far its head goes right
    foot: int
    left: int
    width: int
    shift: int
    rim: int                        # of a hollow key
    base: int                       # the rows a warning lights
    stub: int                       # the rows of each end of a broken key
    bar: int                        # the width of each of a paused key's two bars
    lamp: tuple[int, int, int, int, int]    # its left edge at the foot, top, width, height, and its head's shift


ICONS: dict[int, _Icon] = {
    16: _Icon(1, 1, 1, 3, 13, 4, 5, 4, 1, 1, 3, 2, (2, 3, 3, 3, 1)),
    20: _Icon(1, 1, 1, 4, 16, 5, 6, 5, 1, 2, 4, 2, (3, 4, 3, 4, 2)),
    24: _Icon(2, 2, 1, 5, 19, 6, 7, 6, 1, 2, 4, 2, (3, 5, 4, 4, 2)),
    32: _Icon(2, 2, 2, 7, 25, 8, 9, 8, 2, 3, 6, 3, (6, 7, 5, 5, 2)),
}


def _grid(size: int) -> _Icon:
    """An icon's numbers: the nearest drawn size's, scaled to whole px, for a size between or past them."""
    base = min(ICONS, key=lambda each: abs(each - size))
    if size == base:
        return ICONS[base]

    def to(value: int) -> int:
        return max(1, round(value * size / base))

    *rest, lamp = ICONS[base]
    grid = _Icon(*map(to, rest), tuple(map(to, lamp)))      # type: ignore[arg-type, call-arg]
    return grid._replace(bar=min(grid.bar, max(1, (grid.width - 1) // 2)))      # a paused key keeps its gap


def _icon(size: int, view: View, pal: Palette, level: str, percent: float | None) -> Image.Image:
    """One leaning key on a keystone plate, filling from its foot with the session percent, under a pink lamp while the link is
    live. Paused cuts the key into two bars, a lost link breaks it, a rate limit leaves it hollow and half full, and any other
    state turns it grey. A warning lights the plate's base and a critical reading its whole outline, paused or not."""
    grid, lamp = _grid(size), view.lamp
    image = Image.new("RGBA", (size, size), engine.TRANSPARENT)
    pixels = image.load()

    def row(y: int, x0: int, x1: int, color: Color) -> None:
        for x in range(max(0, x0), min(size, x1)):
            pixels[x, y] = color

    top, bottom = grid.top, size - grid.top
    off = view.off(pal) if view.old else None
    outline = off or (pal.alert if level == SEVERITY_CRITICAL else pal.border)
    layers: Sequence[tuple[int, Color]] = ((0, outline), (grid.wall, pal.surface))
    if size >= 32 and not off:                              # room for the widget's second outline
        layers = (*layers, (grid.wall + 1, pal.border_dim), (grid.wall + 2, pal.surface))
    for y in range(top, bottom):
        step = (y - top) * (grid.narrow + 1) // (bottom - top)
        for inset, color in layers:
            if top + inset <= y < bottom - inset:
                row(y, step + inset, size - step - inset, color)
        if level == SEVERITY_WARNING and y >= bottom - grid.base:
            row(y, step, size - step, pal.warn)

    tone = off or pal.level(level)
    # The gauges' unlit tone is too dark to see at this size
    unlit = mix(pal.surface, off, 0.35) if off else pal.key_mid if lamp == LAMP_PAUSED else pal.key_deep
    high = grid.foot - grid.head
    full, middle = grid.foot - rising(high, percent), (grid.head + grid.foot) // 2
    for y in range(grid.head, grid.foot):
        left = grid.left + (grid.foot - 1 - y) * (grid.shift + 1) // high
        right = left + grid.width
        if lamp == LAMP_OFFLINE:
            if y < grid.head + grid.stub or y >= grid.foot - grid.stub:
                row(y, left, right, tone)
        elif lamp == LAMP_LIMITED:
            row(y, left, right, tone)
            if grid.head + grid.rim <= y < middle:
                row(y, left + grid.rim, right - grid.rim, pal.surface)
        else:
            row(y, left, right, tone if y >= full else unlit)
            if lamp == LAMP_PAUSED:
                row(y, left + grid.bar, right - grid.bar, pal.surface)
    if lamp == LAMP_LIVE:
        x, y0, wide, tall, over = grid.lamp
        for y in range(y0, y0 + tall):
            left = x + (y0 + tall - 1 - y) * (over + 1) // tall
            row(y, left, left + wide, pal.accent)
    return image


__all__ = ["Head", "Line", "RepublicLook", "fit_head", "fit_line", "guard_lines", "message_lines", "strip_fit"]

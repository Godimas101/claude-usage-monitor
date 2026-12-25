"""Federation: flat blocks of colour with black gaps, one thick corner at the left, and numbers on blocks.

The recipe is section 3 of design/mockups/starbase/DESIGN_NOTES.md. One idea carries every state: a block is lit, unlit, hollow
or cut. Numbers are logical px from a surface's top left corner, as the recipe gives them; ``y`` is a row's own top.
"""
from __future__ import annotations

from math import sqrt
from typing import NamedTuple

from PIL import Image

from usage_monitor.render import engine
from usage_monitor.render.engine import Color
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
    DOT,
    NO_READING,
    Ask,
    Board,
    Palette,
    Reading,
    Type,
    View,
    rising,
    strip_size,
    tray_art,
)

# ── The widget and the hover card ─────────────────────────────────────────────

WIDTH = 300
LEFT = 40                       # where words and gauges start
RIGHT = 290                     # where the number blocks, the message and the hover card's lines end
HEAD_LEFT = 95                  # the header and the bottom bar start here, 3 px after the elbows
HEAD_H = 14
BAR_H = 12                      # the bottom bar
GAP = 3                         # between two blocks of the frame
ROW_TOP = 24
MESSAGE_H = 22                  # what a message adds
CELLS = 20
CHIP_H = 13

CAP = Type(600, 11, 0.06)       # the end cap's word, GUARD, and the hover card's guard pill
TITLE = Type(600, 11, 0.08)
MESSAGE = Type(600, 11, 0.05)
AGE = Type(600, 10, 0.06)
LABEL = Type(600, 12, 0.07)
CHIP = Type(700, 10, 0.06)
SECOND = Type(500, 10, 0.06)    # the reset or the share beside a label
INFO = Type(500, 11, 0.05)      # the hover card's lines
NUMBER = Type(700, 21, cells=True)

CAP_MOST = 110                  # the widest an end cap gets: its word shrinks to fit and is never cut
TITLE_LEAST = 40                # a title is cut down to this, then the armed GUARD goes
TITLE_PAD = 6
TITLE_AIR = 4                   # least air at the title's left
CHIP_PADS = (7, 5)              # a chip's side pads, and tight
LINE_GAP = 6                    # between a label, its chip and what follows
LAST_GAP = 4                    # the last of them may shrink to this
INFO_GAP = 10                   # between the hover card's reset and its pace
GUARD_AIR = 7                   # between the guard's pill and its words
GUARD_LINE = 16


class _Form(NamedTuple):
    """What differs between the widget's rows and the hover card's."""
    pitch: int
    block: int                  # the number block's left edge
    gauge_end: int


WIDGET = _Form(pitch=32, block=228, gauge_end=222)
CARD = _Form(pitch=51, block=220, gauge_end=214)


class Line(NamedTuple):
    """A row's first line as it fits (fit_line): the label, its chip's type and side pads, and what follows it, None when it
    gave way. ``moved``: the hover card's share has no room here and follows the reset under the gauge."""
    label: str
    chip: Type
    pad: int
    second: str | None
    moved: bool = False


def fit_line(board: Board, reading: Reading, room: float, second: str | None, keep: bool = False) -> Line:
    """What of a row's label, chip and reset (or share) fits ``room``. On the widget the reset goes first: the hover card
    always has it. The hover card keeps its share (``keep``): the chip draws in first, and when that is not enough the chip
    stays as it is and the share moves. Then the label takes its shorter forms, and last it is cut. The chip never goes."""
    tight = CHIP.at(tracking=0.0)

    def used(label: str, chip: Type, pad: int) -> float:
        width = board.width_of(label, LABEL)
        return width + LINE_GAP + board.width_of(reading.word, chip) + 2 * pad if reading.word else width

    def fits(label: str, chip: Type, pad: int, beside: str | None) -> bool:
        gap = LAST_GAP if reading.word else LINE_GAP
        more = gap + board.width_of(beside, SECOND) if beside else 0.0
        return used(label, chip, pad) + more <= room + 1e-6

    label = reading.labels[0]
    if second:
        if fits(label, CHIP, CHIP_PADS[0], second):
            return Line(label, CHIP, CHIP_PADS[0], second)
        if keep and reading.word and fits(label, tight, CHIP_PADS[1], second):
            return Line(label, tight, CHIP_PADS[1], second)
    moved = bool(second and keep)
    for label in reading.labels:
        for chip, pad in ((CHIP, CHIP_PADS[0]), (tight, CHIP_PADS[1])):
            if fits(label, chip, pad, None):
                return Line(label, chip, pad, None, moved)
    beside = used("", tight, CHIP_PADS[1])
    return Line(board.cut(reading.labels[-1], LABEL, room - beside), tight, CHIP_PADS[1], None, moved)


class Head(NamedTuple):
    """The header as it fits (fit_head): the end cap's word, type and width, the title block's words, type and left edge,
    and the armed GUARD, None when it gave way."""
    word: str
    word_type: Type
    cap: float
    title: str
    title_type: Type
    left: float
    guard: str | None


def _hollow(board: Board, view: View) -> float:
    """The line round the offline end cap, which has nothing in it: its word keeps off the line."""
    return max(1, int(1.5 * board.k + 1e-6)) / board.k if view.lamp == LAMP_OFFLINE else 0.0


def fit_head(board: Board, view: View) -> Head:
    """The header, right to left: the end cap, the title block beside it, and the armed GUARD at the far left. The title
    takes its shorter form, then is cut; then GUARD goes. The hold gives up its time, never its word."""
    pad = {LAMP_PAUSED: 25, LAMP_LIMITED: 19}.get(view.lamp, 16)
    word, word_type = board.fit(CAP_MOST - pad, (view.word,), CAP.steps())
    line = _hollow(board, view)
    word_type, _base = board.seat(word, word_type, 12, line, HEAD_H - line)
    cap = board.width_of(word, word_type) + pad
    for guard in (view.guard, None) if view.armed else (None,):
        left = HEAD_LEFT + (board.width_of(guard, CAP) + 15 + GAP if guard else 0.0)
        room = WIDTH - cap - GAP - left - TITLE_PAD - TITLE_AIR
        texts = view.holds or view.title
        text = next((text for text in texts if board.fits(text, TITLE, room)), None)
        if text is None and guard and room < TITLE_LEAST:
            continue
        title = TITLE if text else TITLE.at(tracking=0.0)
        text = text or board.cut(texts[-1], title, room)
        return Head(word, word_type, cap, text, title, left, guard)
    raise AssertionError("the last try has no guard, so it answers")


def guard_lines(board: Board, view: View) -> tuple[float, list[str]]:
    """(the guard pill's width, the words after it broken into lines): the caps while armed; the limits over them and the
    resume time while holding. The first line starts after the pill. A limit, its cap and the resume time stay whole."""
    pill = board.width_of(view.guard_lead or "", CAP) + 16
    facts = ", ".join(map(engine.glue, view.guard_over or view.guard_caps))
    if view.holding:
        resumes = engine.glue(view.guard_resumes[0]) if view.guard_resumes else ""
        facts = " ".join(f"{part}." for part in (facts, resumes) if part)
    room = RIGHT - LEFT
    return pill, engine.wrap_words(facts, lambda line: board.width_of(line, INFO), room, room - pill - GUARD_AIR)


class FederationLook:
    """The look of the federation variant."""

    def size(self, view: View, card: bool = False) -> tuple[float, float]:
        height = (39 if card else 46) + (CARD if card else WIDGET).pitch * len(view.rows) + _message_height(view)
        if card and view.guard_lead:
            assert view.ruler is not None
            height += 13 + GUARD_LINE * max(1, len(guard_lines(view.ruler, view)[1]))
        return WIDTH, height

    def floating(self, ask: Ask) -> Image.Image:
        return self._panel(ask, WIDGET)

    def card(self, ask: Ask) -> Image.Image:
        return self._panel(ask, CARD)

    # ── The panel ──

    def _panel(self, ask: Ask, form: _Form) -> Image.Image:
        view, pal, card = ask.view, ask.pal, form is CARD
        width, height = self.size(view, card)
        board = ask.board(width, height)
        if not ask.clear:
            board.block(0, 0, width, height, pal.bg)
        _frame(board, ask, height)
        _head(board, ask)
        if view.message:
            _say(board, ask, view.message)
        top = ROW_TOP + _message_height(view)
        for index, reading in enumerate(view.rows):
            _row(board, ask, reading, board.snap(top + form.pitch * index), form)
        if card and view.guard_lead:
            _guard(board, ask, top + 3 + form.pitch * len(view.rows))
        # The outline is cut last and once, so no dark line shows round it on a light desktop
        board.trim(0, 0, width, height, (24, 0 if view.lamp == LAMP_LIMITED else 7, 6, 24))
        return board.image

    # ── The strip ──

    def strip(self, ask: Ask, height: float) -> Image.Image:
        view, pal, size = ask.view, ask.pal, STRIP[strip_size(height)]
        ruler = ask.board(1, 1)
        number, tag = Type(700, size.number, cells=True), Type(600, size.tag, 0.05)
        numbers = [reading.whole.text if reading.whole else NO_READING for reading in view.rows[:2]]
        tags = [ruler.width_of(text, tag) + sum(size.tag_pads) for text in view.windows]
        blocks = [max(size.least, int(ruler.width_of(text, number) + 2 * size.pad + 0.5)) for text in numbers]
        board = ask.board(2 * size.inset + sum(tags) + sum(blocks) + 2 * (SEAM + size.gap) + size.cap, size.plate)
        if not ask.clear:
            board.block(0, 0, board.width, size.plate, pal.bg)
        # The parts add up in logical px and each edge is rounded where it falls, so no rounding adds up along the strip
        top, foot, x = size.inset, size.inset + size.block, float(size.inset)
        for reading, text, words, wide, block in zip(view.rows, numbers, view.windows, tags, blocks):     # each in its block's middle
            board.block(x, top, x + wide, foot, pal.accent_alt, (size.block / 2, 0, 0, size.block / 2))
            board.text(words, x + size.tag_pads[0], board.centred(top, foot, (words, tag)), tag, pal.ink)
            x += wide + SEAM
            _strip_block(board, ask, reading, size, (x, top, x + block, foot))
            board.text(text, x + block - size.pad, board.centred(top, foot, (text, number)), number, _number_tone(ask, reading),
                       "right")
            x += block + size.gap
        _strip_cap(board, ask, size, (x, top, x + size.cap, foot))
        if not ask.clear:
            board.trim(0, 0, board.width, size.plate, size.plate / 2)
        return board.image

    # ── The tray icon ──

    def tray(self, ask: Ask, size: int) -> Image.Image:
        view, level = ask.view, ask.view.tray_level
        return _icon(size, view.lamp, ask.pal, ask.now(ask.pal.level(level)), level, view.rows[0].percent)


# ── The panel's parts ─────────────────────────────────────────────────────────

def _message_height(view: View) -> int:
    return MESSAGE_H if view.message else 0


def _number_tone(ask: Ask, reading: Reading) -> Color:
    """Black on a lit block; the row's tone on an unlit one, which holds "--"."""
    return ask.pal.ink if reading.whole else ask.now(ask.pal.text_dim)


def _frame(board: Board, ask: Ask, height: float) -> None:
    """The two elbows with the block between them, and the bottom bar with the age."""
    pal, inside = ask.pal, None if ask.clear else ask.pal.bg
    board.block(0, 0, 92, 40, pal.accent_alt)
    board.block(26, HEAD_H, 92, 40, inside, (11, 0, 0, 0))
    board.block(0, 43, 26, height - 37, pal.chrome_4)
    board.block(0, height - 34, 92, height, pal.border)
    board.block(26, height - 34, 92, height - BAR_H, inside, (0, 0, 0, 11))
    board.block(HEAD_LEFT, height - BAR_H, WIDTH, height, pal.border, (0, 6, 0, 0))
    if ask.view.age:                            # in the middle of the bar
        age, top = ask.view.age, height - BAR_H
        board.seated(age, RIGHT, board.centred(top, height, (age, AGE)), AGE, pal.ink, top, height, "right")


def _head(board: Board, ask: Ask) -> None:
    view, pal = ask.view, ask.pal
    head, line = fit_head(board, view), _hollow(board, view)

    def word(text: str, x: float, type_: Type, color: Color, align: str = "left", line: float = 0.0) -> None:
        board.seated(text, x, 12, type_, color, line, HEAD_H - line, align)

    if head.guard:
        board.block(HEAD_LEFT, 0, head.left - GAP, HEAD_H, pal.text, (7, 0, 0, 7))
        word(head.guard, HEAD_LEFT + 9, CAP, pal.ink)
    left = WIDTH - head.cap
    board.block(head.left, 0, left - GAP, HEAD_H, ask.lit(pal.alert if view.holding else pal.accent))
    word(head.title, left - GAP - TITLE_PAD, head.title_type, pal.ink, "right")
    tone, ink = ask.now(pal.accent_alt), pal.ink
    board.block(left, 0, WIDTH, HEAD_H, tone, (0, 0, 0 if view.lamp == LAMP_LIMITED else 7, 0))
    if view.lamp == LAMP_OFFLINE:               # hollow
        board.block(left + line, line, WIDTH - line, HEAD_H - line, pal.bg, (0, 7 - line, 7 - line, 0))
        ink = tone
    elif view.lamp == LAMP_PAUSED:              # two bars
        for x in (287, 291):
            board.rule(x, 3, x + 2, 11, pal.ink)
    elif view.lamp == LAMP_LIMITED:             # bitten
        board.disc(WIDTH, HEAD_H / 2, 6, None if ask.clear else pal.bg)
    word(head.word, left + 7, head.word_type, ink, line=line)


def _say(board: Board, ask: Ask, message: str) -> None:
    board.block(LEFT, 24, RIGHT, 40, ask.view.off(ask.pal), 8)
    text, type_ = board.fit(RIGHT - LEFT - 20, (message,), MESSAGE.steps())
    board.seated(text, LEFT + 10, 37, type_, ask.pal.ink, 24, 40)


def _row(board: Board, ask: Ask, reading: Reading, y: float, form: _Form) -> None:
    view, pal, card = ask.view, ask.pal, form is CARD
    tone = view.tone(pal, reading)
    if ask.clear:                               # the row's words and gauge need black behind them
        board.block(29, y - 1, 292, y + 28, pal.bg)
    line = fit_line(board, reading, form.gauge_end - LEFT, reading.share if card else reading.second, keep=card)
    _first_line(board, ask, reading, line, y, form)

    pitch = (form.gauge_end - LEFT + 2) / CELLS
    boxes = [(LEFT + pitch * i, y + 18, LEFT + pitch * i + pitch - 2, y + 26) for i in range(CELLS)]
    board.cells(boxes, reading.lit(CELLS, exact=card), tone, pal.track)
    if reading.elapsed is not None:
        x = board.snap(min(LEFT + (form.gauge_end - LEFT) * reading.elapsed, form.gauge_end - 2))
        board.rule(x, y + 15, x + board.hair(2), y + (28 if ask.clear else 29), pal.text_bright)

    if reading.level == SEVERITY_CRITICAL:      # two in a run share the line between them
        board.block(form.block - 4, y - 4, RIGHT + 4, y + 30, tone)
        board.block(form.block - 2, y - 2, RIGHT + 2, y + 28, pal.bg)
    figure = reading.figure(card)
    board.block(form.block, y, RIGHT, y + 26, tone if figure else pal.track)
    # In the middle of its block. A decimal comma reaches under the line: the number rises the little it must to stay on it
    text = figure.text if figure else NO_READING
    board.seated(text, RIGHT - 4, board.centred(y, y + 26, (text, NUMBER)), NUMBER, _number_tone(ask, reading), y, y + 26, "right")
    if card:
        _info(board, ask, reading, y, line.moved)


def _first_line(board: Board, ask: Ask, reading: Reading, line: Line, y: float, form: _Form) -> None:
    view, pal = ask.view, ask.pal
    words, dim = ask.now(pal.text), ask.now(pal.text_dim)
    # One baseline for the label and what follows it: a Ş in either lifts both clear of the pace mark
    over = y - (1 if ask.clear else 2)          # the black behind a row with no plate starts at y - 1
    second, lifted = board.seat(line.second or "", SECOND, y + 13, over, y + 15)
    label, baseline = board.seat(line.label, LABEL, lifted, over, y + 15)
    lifted = min(lifted, baseline)
    x = LEFT + board.text(line.label, LEFT, baseline, label, words) + LINE_GAP
    if reading.word:
        top, foot = y + 1, y + 1 + CHIP_H
        if board.tall(reading.word, line.chip, top, foot):      # marks on both sides: the chip grows by a px over its word
            top -= 1
        chip, seat = board.seat(reading.word, line.chip, board.centred(top, foot, (reading.word, line.chip)), top, foot)
        width = board.width_of(reading.word, chip) + 2 * line.pad
        board.block(x, top, x + width, foot, view.tone(pal, reading), (foot - top) / 2)
        board.text(reading.word, x + line.pad, seat, chip, pal.ink)
        if line.second:
            board.text(line.second, form.gauge_end, lifted, second, dim, "right")
    elif line.second:
        board.text(line.second, x, lifted, second, dim)


def _info(board: Board, ask: Ask, reading: Reading, y: float, moved: bool) -> None:
    """The hover card's line under a gauge: the reset, the share when the first line had no room for it, and the pace."""
    pal = ask.pal
    reset = (reading.reset or reading.reset_none) + (f"{DOT}{reading.share}" if moved and reading.share else "")
    reset, type_ = board.fit(RIGHT - LEFT, (reset,), INFO.steps())
    room = RIGHT - LEFT - board.width_of(reset, type_) - INFO_GAP
    pace = next((text for text in reading.paces if board.fits(text, INFO, room)), None)
    # An É in either keeps off the outline over them, and takes the whole line with it
    baseline = max(board.seat(text, INFO, y + 42, y + 30, y + 47)[1] for text in (reset, pace or ""))
    board.text(reset, LEFT, baseline, type_, ask.now(pal.text_dim))
    if pace:
        board.text(pace, RIGHT, baseline, INFO, ask.now(pal.text if reading.pace == "ahead" else pal.text_dim), "right")


def _guard(board: Board, ask: Ask, y: float) -> None:
    view, pal = ask.view, ask.pal
    pill, lines = guard_lines(board, view)
    lead = view.guard_lead or ""
    board.block(LEFT, y, LEFT + pill, y + 16, pal.alert if view.holding else pal.text, 8)
    board.seated(lead, LEFT + 8, y + 13, CAP, pal.ink, y, y + 16)
    for index, words in enumerate(lines):
        board.text(words, LEFT + (0 if index else pill + GUARD_AIR), y + 13 + GUARD_LINE * index, INFO, pal.text)


# ── The strip's parts ─────────────────────────────────────────────────────────

class _Strip(NamedTuple):
    """The strip's numbers for one of common.STRIP_SIZES, marks from the cap's corner. Its words stand in the middle of their
    blocks."""
    plate: int
    inset: int
    block: int                          # the blocks' height
    tag: int
    tag_pads: tuple[int, int]
    least: int                          # a number block's least width
    pad: int
    number: int
    gap: int
    cap: int
    line: int                           # the rails and the outline
    gives: tuple[int, int]              # what a critical fill gives up, left and right
    bar: int                            # paused: the first bar's width
    cut: tuple[int, int]                # stale: the cut across, from and to
    bite: int                           # rate limited: the bite's radius
    stop: int                           # the guard holds: the stop mark's side, and where it stands
    stop_at: tuple[int, int]


STRIP: dict[int, _Strip] = {
    36: _Strip(32, 4, 24, 12, (10, 6), 40, 5, 16, 3, 22, 2, (2, 1), 7, (11, 13), 8, 8, (6, 8)),
    32: _Strip(27, 3, 21, 11, (8, 5), 35, 4, 14, 3, 19, 1, (1, 0), 6, (9, 12), 7, 7, (5, 7)),
    30: _Strip(25, 3, 19, 11, (7, 4), 32, 3, 13, 2, 17, 1, (1, 1), 5, (8, 11), 7, 7, (4, 6)),
}

SEAM = 2                                # between a tag and its number's block

Box = tuple[float, float, float, float]


def _strip_block(board: Board, ask: Ask, reading: Reading, size: _Strip, box: Box) -> None:
    """A number's block: rails over and under it for a warning, a closed outline for a critical reading, which the fill
    makes room for. Nothing beside it moves."""
    pal, tone, (x0, y0, x1, y1) = ask.pal, ask.view.tone(ask.pal, reading), box
    line, air = board.hair(size.line), board.hair(1)
    if reading.level == SEVERITY_CRITICAL:
        x0, x1 = x0 + board.snap(size.gives[0]), x1 - board.snap(size.gives[1])
        out = air + line
        board.block(x0 - out, y0 - out, x1 + out, y1 + out, tone)
        board.block(x0 - air, y0 - air, x1 + air, y1 + air, pal.bg)
    elif reading.level == SEVERITY_WARNING:
        if ask.clear:                           # yellow on a light taskbar needs black round it
            board.block(x0, y0 - line - 2 * air, x1, y1 + line + 2 * air, pal.bg)
        board.rule(x0, y0 - air - line, x1, y0 - air, tone)
        board.rule(x0, y1 + air, x1, y1 + air + line, tone)
    board.block(x0, y0, x1, y1, tone if reading.whole else pal.track)


def _strip_cap(board: Board, ask: Ask, size: _Strip, box: Box) -> None:
    """The end cap says the link, or that the guard holds."""
    view, pal, (x0, y0, x1, y1) = ask.view, ask.pal, box
    hole = None if ask.clear else pal.bg
    tone = ask.now(pal.accent_alt if view.lamp == LAMP_PAUSED else pal.accent)
    lamp = "hold" if view.holding else view.lamp
    radius = 8 if lamp == LAMP_LIMITED else size.block / 2
    board.block(x0, y0, x1, y1, ask.lit(pal.alert if view.holding else tone), (0, radius, radius, 0))
    if lamp == "hold":                          # a square stop mark
        x, y = x0 + size.stop_at[0], y0 + size.stop_at[1]
        board.block(x, y, x + size.stop, y + size.stop, pal.ink)
    elif lamp in (LAMP_STALE, LAMP_LOADING):
        board.block(x0, y0 + size.cut[0], x1, y0 + size.cut[1], hole)
    elif lamp == LAMP_OFFLINE:
        board.block(x0 + 2, y0 + 2, x1 - 2, y1 - 2, pal.bg, (0, radius - 2, radius - 2, 0))
    elif lamp == LAMP_PAUSED:
        board.block(x0 + size.bar, y0, x0 + size.bar + 3, y1, hole)
    elif lamp == LAMP_LIMITED:
        board.disc(x1, (y0 + y1) / 2, size.bite, hole)


# ── The tray icon's whole pixels ──────────────────────────────────────────────

class _Icon(NamedTuple):
    edge: int                           # the plate's rim
    gap: int                            # between the cap and the block
    line: int                           # an outline's width
    split: int                          # the cut through a stale cap
    cap: int
    round: tuple[int, ...]              # what each row gives up at the cap's corners, from the top
    bars: tuple[int, int]               # paused: the first bar, the cut
    bite: int                           # how deep a rate-limited cap is bitten


ICONS: dict[int, _Icon] = {
    16: _Icon(1, 1, 1, 2, 5, (4, 2, 1, 1), (2, 1), 3),
    20: _Icon(1, 1, 1, 2, 7, (5, 3, 2, 1, 1), (3, 1), 4),
    24: _Icon(2, 2, 2, 2, 7, (5, 3, 2, 1, 1), (2, 2), 4),
    32: _Icon(2, 2, 2, 4, 10, (7, 5, 4, 3, 2, 1, 1), (4, 2), 6),
}


def _grid(size: int) -> _Icon:
    """An icon's numbers. A size between two drawn ones keeps the smaller one's cap and gives the rest to the gauge."""
    base, times = tray_art(size, tuple(ICONS))
    art = ICONS[base]
    if times == 1.0:
        return art

    def to(value: int) -> int:
        return max(1, round(value * times))

    rows = to(len(art.round))
    corner = tuple(to(art.round[min(len(art.round) - 1, int(row / times))]) for row in range(rows))
    return _Icon(to(art.edge), to(art.gap), to(art.line), max(2, to(art.split)), to(art.cap), corner,
                 (to(art.bars[0]), to(art.bars[1])), to(art.bite))


def _given(table: tuple[int, ...], row: int) -> int:
    return table[row] if 0 <= row < len(table) else 0


def _icon(size: int, lamp: str, pal: Palette, tone: Color, level: str, percent: float | None) -> Image.Image:
    """The strip's half-pill as the lamp, and beside it a block that fills from the foot with the session percent, on a black
    plate. A warning puts a rail over and under the gauge, a critical reading an outline round it."""
    grid = _grid(size)
    edge, line, cap = grid.edge, grid.line, grid.cap
    high = size - 2 * edge                                      # the art inside the plate's rim
    bitten = lamp == LAMP_LIMITED
    corner = () if bitten else grid.round

    def in_lamp(x: int, y: int) -> bool:
        if not (0 <= x < cap and 0 <= y < high):
            return False
        if bitten:                                              # square where it was round, and a round bite out of it
            off = abs(y + 0.5 - high / 2) / (high / 2 - 1)
            return not (off < 1 and x < round(grid.bite * sqrt(1 - off * off)))
        return x >= _given(corner, min(y, high - 1 - y))

    def is_cut(x: int, y: int) -> bool:
        if lamp in (LAMP_STALE, LAMP_LOADING):
            return high // 2 - grid.split // 2 <= y < high // 2 + grid.split // 2
        if lamp == LAMP_PAUSED:
            return grid.bars[0] <= x < sum(grid.bars)
        if lamp == LAMP_OFFLINE:
            return all(in_lamp(x + i, y + j) for i in range(-line, line + 1) for j in range(-line, line + 1))
        return False

    image = Image.new("RGBA", (size, size), engine.TRANSPARENT)
    pixels = image.load()
    plain = (1,) if edge == 1 else (2, 1)                       # the plate's other corners are just broken
    lit = pal.accent if lamp == LAMP_LIVE else pal.accent_alt if lamp == LAMP_PAUSED else tone
    for y in range(size):
        row = min(y, size - 1 - y)
        for x in range(_given(corner or plain, row), size - _given(plain, row)):
            inside = in_lamp(x - edge, y - edge) and not is_cut(x - edge, y - edge)
            pixels[x, y] = lit if inside else pal.bg

    left, top, right, low = edge + cap + grid.gap, edge, size - edge, size - edge
    if level in (SEVERITY_WARNING, SEVERITY_CRITICAL):
        closed = level == SEVERITY_CRITICAL
        side = line if closed else 0
        image.paste(tone, (left, top, right, low))
        image.paste(pal.bg, (left + side, top + line, right - side, low - line))
        inset = line + (1 if size < 32 else 2)
        left, right = left + (inset if closed else 0), right - (inset if closed else 0)
        top, low = top + inset, low - inset
    image.paste(pal.track, (left, top, right, low))
    image.paste(tone, (left, low - rising(low - top, percent), right, low))
    return image


__all__ = ["FederationLook", "Head", "Line", "fit_head", "fit_line", "guard_lines"]

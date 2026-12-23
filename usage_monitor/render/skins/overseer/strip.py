"""Overseer's taskbar strip, drawn by design/mockups/overseer/DESIGN_NOTES.md section 10 (#78).

The case's strip plate (case.strip_frame: photographs from 150 %, whole-pixel lines below) holds one readout screen and the lamp
on the metal. On the screen, in one row: [5H], the session's value in a cell four digits wide and its bar; [7D], the week's;
then the slot, one box at the right end, the same size and in the same place in every state, and what it holds centred in it
(10.2): the thumb while every limit is normal, the WARN or CRIT plate, or the link's word in the box's outline while the
readings are old. It is drawn in the recipe's order (3.2), as the widget is (look.py), and every number is the approved
figures' CSS (design/mockups/overseer/overseer.css, .s-*), laid out as the browser lays it out:

    48, 40, 36 px   the plate 308 wide; 6 px padding, 8 between the readouts; keys 14 px, values 16, bars 24 x 8 (critical 12)
    32, 30 px       the plate 268 wide; 5 px padding, 6 between; keys 12 px, values 13, bars 20 x 7 (critical 11)

The plate is one width per taskbar height and language, whatever it shows, so the clock beside it never moves (2): the English
width, grown by what the language's widest slot word still lacks after it gave way, rounded up to an even number of px so the
slot's box stays even and the thumb stands in its middle (3.11, 10.2), measured once per language. A taskbar lower than 30
logical px draws the 30 px strip smaller, so nothing is ever cut off; the plate stands in the middle of the taskbar, any odd px
under it.
"""
from __future__ import annotations

import functools
import math
from dataclasses import dataclass, replace

from PIL import Image

from usage_monitor.render import engine
from usage_monitor.render.model import SEVERITY_CRITICAL, SEVERITY_WARNING
from usage_monitor.render.skins.overseer import case, look
from usage_monitor.render.skins.overseer.look import A600, P600, P700, Ask, Tones
from usage_monitor.render.skins.overseer.words import Says
from usage_monitor.render.skins.starbase.common import NO_READING, Board, Reading, Type

LOWEST_BAR = 30                         # logical px: a lower taskbar draws this strip smaller (render)
SCAN_PITCH = 2                          # the strip's screen texture (6)


@dataclass(frozen=True, slots=True)
class Size:
    """One of the strip's two sizes (10.1, 10.2): the English plate's width and what its screen holds."""
    width: int                          # the plate in English
    pad: float                          # the screen's padding at each side
    gap: float                          # between the two readouts, and the least before the slot
    key: Type                           # 5H, 7D between their brackets
    key_h: int                          # the brackets' height
    value: Type                         # a reading, set right in a cell four digits wide
    line: int                           # the value's line: the row's height, centred in the screen
    bar: tuple[int, int, int]           # a bar's width, height, and height when critical (a 3 px double border)
    lift: int                           # the slot's box stands this far over the screen's middle (32 and 30 px: the odd px below)


LARGE = Size(308, 6, 8, Type(P600, 14, 0.04), 14, Type(A600, 16), 16, (24, 8, 12), 0)
SMALL = Size(268, 5, 6, Type(P600, 12, 0.04), 12, Type(A600, 13), 13, (20, 7, 11), 1)
BRACKET, KEY_PAD, ITEM_GAP = 2, 3, 3    # a key's 2 px brackets and its 3 px padding; 3 px between a readout's parts


def whole(value: float) -> float:
    """A box's edge on a whole logical px, half up. The approved figures lay the row out in fractions of a px (the keys' and
    the values' widths) and Chromium paints each box from whole CSS px, at 2x as at 1x (as the thumb beside LIVE, look.thumb_at);
    the words keep their fractions."""
    return math.floor(value + 0.5 + 1e-6)


def size_of(bar: float) -> Size:
    """The size a taskbar ``bar`` logical px tall takes: 48, 40 and 36 px (and all between) the large one, 32 and 30 the small."""
    return LARGE if bar >= 36 - 1e-6 else SMALL


# ── The slot (10.2, 3.11) ─────────────────────────────────────────────────────

SLOT_BOX, SLOT_H = 48, 16               # the box in English, at every height; even in every language (growth)
SLOT_LINE = 14                          # the line its words are set in, centred in the box
SLOT_PAD = {"plate": 3, "outline": 5}   # the least room from the box's edge: to a plate's mark and word; to a word in the outline
SLOT_MARGIN = 0.5                       # Pillow measures these words up to 0.15 px narrower than Chromium draws them (kit.py)
MARK_GAP = 2                            # between a plate's mark and its word
MARKS = {SEVERITY_WARNING: 6, SEVERITY_CRITICAL: 10}    # the triangle's width and the trefoil's
PLATE_WORD = Type(P700, 11, 0.06)
LINK_WORD = Type(P600, 11, 0.06)
THUMB = look.THUMB_SIZE


def steps(kind: str) -> tuple[Type, ...]:
    """What a slot word gives way in, in turn: its letter-spacing to 0, then 10 px (3.11)."""
    first = PLATE_WORD if kind in MARKS else LINK_WORD
    return first, first.at(tracking=0.0), first.at(10, 0.0)


def need(ruler: Board, word: str, kind: str, type_: Type) -> float:
    """The width ``word`` needs in the box: on a severity's plate, the mark, 2 px and the word, 3 px at each side; in the
    outline of old readings, the word with 5 px at each side (the 1 px line and 4)."""
    if kind in MARKS:
        return 2 * SLOT_PAD["plate"] + MARKS[kind] + MARK_GAP + ruler.width_of(word, type_)
    return 2 * SLOT_PAD["outline"] + ruler.width_of(word, type_)


def fit(ruler: Board, word: str, kind: str, box: float) -> tuple[Type, float]:
    """(the first step at which ``word`` fits a box ``box`` px wide, what it needs then); the last step when none does."""
    for type_ in steps(kind):
        needs = need(ruler, word, kind, type_)
        if needs + SLOT_MARGIN <= box + 1e-6:
            return type_, needs
    return type_, needs


def growth(says: Says) -> int:
    """How much wider the plate, and the slot's box with it, are in the language of ``says``: what its widest slot word still
    lacks after its steps, rounded up to an even number of px, so the box stays even and the 16 px thumb's middle is the box's on
    whole pixels (3.11, 10.2; Chris, 2026-12-22). 0 in English; 18, 10 and 10 px with the French, Spanish and Turkish drafts
    (Spanish lacks 8.63, so 10 and not 9), 20 in the pseudo-locale (it lacks 18.31). Measured once per language and set of faces."""
    assert says.ruler is not None
    return _growth(says.slot, _faces(says.ruler))


def _faces(board: Board) -> tuple[tuple[int, engine.Face], ...]:
    return tuple(sorted(board.faces.items()))


@functools.lru_cache(maxsize=32)
def _growth(slot: tuple[tuple[str, str], ...], faces: tuple[tuple[int, engine.Face], ...]) -> int:
    ruler = Board(1, 1, 1.0, dict(faces))
    widest = max(fit(ruler, word, kind, SLOT_BOX)[1] for kind, word in slot)
    lacks = max(0, math.ceil(widest + SLOT_MARGIN - SLOT_BOX - 1e-6))
    return lacks + lacks % 2


def width(says: Says, bar: float) -> int:
    """The plate's width on a taskbar ``bar`` logical px tall, in the language of ``says``: the same in every state."""
    return size_of(bar).width + growth(says)


def kind_of(says: Says) -> str | None:
    """What the slot holds (kit.strip_mark): while the readings are old, the link's word (stale, offline, rate_limited; a
    reading kept by any other status that is not live says stale), and nothing when there is no reading at all (the lamp says
    it); else the worst severity's plate (Says.plate, the one rule every lamp lights by); else the thumb when live; else
    nothing (paused and normal)."""
    view = says.view
    if view.old:
        if not any(row.percent is not None for row in view.rows):
            return None
        return view.status if view.status in ("stale", "offline", "rate_limited") else "stale"
    if says.plate:
        return says.plate
    return "thumb" if view.status == "live" else None


def key_room(size: Size, ruler: Board) -> float:
    """The room a key's word has: what the row leaves each of the two once the slot keeps its least gap (5H's 17.8 px and
    7D's 17.44 leave 18.41 each at the large size, 15.71 at the small). A longer word sets its letters closer, then is cut."""
    screen = size.width - (9 + 23 if size is LARGE else 7 + 20)        # the case's sides (10.1)
    row = screen - 2 * size.pad - 2 * size.gap - SLOT_BOX
    readout = 2 * (BRACKET + KEY_PAD) + ITEM_GAP + cell(size, ruler) + ITEM_GAP + size.bar[0]
    return (row - 2 * readout) / 2


def cell(size: Size, ruler: Board) -> float:
    """A value's cell: four digits wide (CSS 4ch), so no bar moves when a number grows. Azeret's digits are one width."""
    return ruler.width_of("0000", size.value)


# ── Drawing ───────────────────────────────────────────────────────────────────

def render(ask: Ask, height_px: int) -> Image.Image:
    """The strip as tall as the taskbar, ``height_px`` device px, its plate in the middle (case.strip_frame)."""
    height_px = max(1, int(height_px))
    if height_px / ask.scale < LOWEST_BAR - 1e-6:
        ask = replace(ask, scale=height_px / LOWEST_BAR)
    k = ask.scale
    bar = int(height_px / k + 1e-6)
    size = size_of(bar)
    plate_w = size.width + growth(ask.says)
    frame = _in_bar(case.strip_frame(plate_w, bar, k), height_px)
    clear = ask.opts.transparent_bg
    image = Image.new("RGBA", frame.size, engine.TRANSPARENT)
    look._texture(image, frame.screens["main"], ask, SCAN_PITCH, clear)
    if not clear:
        image.alpha_composite(frame.image)
    look._lamp(image, frame, ask)
    board = ask.board(frame.size[0] / k, height_px / k)
    _screen(board, ask, bar, plate_w, size, SLOT_BOX + growth(ask.says))
    look._lay_contents(image, board.image, frame, ("main",), look.fade_of(ask.says.view.old, ask.hover))
    return image


def _in_bar(frame: case.Frame, height_px: int) -> case.Frame:
    """The frame in a picture exactly ``height_px`` tall: case.strip_frame makes it as tall as the logical bar at the scale, which
    a taskbar of a fractional logical height is not."""
    if frame.size[1] == height_px:
        return frame
    dy = (height_px - frame.size[1]) // 2
    image = Image.new("RGBA", (frame.size[0], height_px), engine.TRANSPARENT)
    image.paste(frame.image, (0, dy))

    def down(box: case.Box) -> case.Box:
        return case.Box(box.x0, box.y0 + dy, box.x1, box.y1 + dy, box.radius)
    return case.Frame(image, frame.scale, {name: down(box) for name, box in frame.screens.items()}, down(frame.lamp))


def screen_box(bar: int, width: float) -> tuple[float, float, float, float]:
    """The screen's box in logical px on a taskbar ``bar`` px tall, as the approved figures lay the row out (10.1): the plate in
    the middle of the bar on whole px, the odd px under it, as frame.py stands it at 100 %; the screen 3 px inside its edge, 9
    and 23 px (7 and 20) inside its ends. At 200 % frame.py stands the 27 and 25 px plates half a px lower (5 device px over
    them, not 4): the figures keep the row where 100 % has it, and so does the skin, so the row stands half a px over the
    middle of the hole there."""
    plate = case._plate_for(bar)
    top = (bar - plate.height) // 2
    return plate.left, top + plate.edge, width - plate.right, top + plate.height - plate.edge


def _screen(board: Board, ask: Ask, bar: int, width: float, size: Size, box: float) -> None:
    """What the screen shows, in one row centred down it (10.2): two readouts from its left, the slot at its right."""
    says = ask.says
    left, top, right, foot = screen_box(bar, width)
    tones = Tones.of(ask.pal, says.view.old, ask.hover)
    row = top + (foot - top - size.line) / 2
    x = left + size.pad
    for reading, key in zip(says.view.rows[:2], says.view.windows):
        x = _readout(board, tones, reading, key, x, row, size) + size.gap
    slot_right = right - size.pad
    _slot(board, ask, tones, slot_right - box, top + (foot - top - SLOT_H - size.lift) / 2, box)


def _readout(board: Board, tones: Tones, reading: Reading, key: str, x: float, row: float, size: Size) -> float:
    """[key] value bar, from ``x``; where it ends."""
    text, type_ = board.fit(key_room(size, board), (key,), (size.key, size.key.at(tracking=0.0)))
    top = row + (size.line - size.key_h) / 2           # 9.5 at the small size: Chromium sets it from 10, its words too
    y0, y1 = whole(top), whole(top + size.key_h)
    board.block(whole(x), y0, whole(x + BRACKET), y1, tones.text_bright)
    board.text(text, x + BRACKET + KEY_PAD, whole(look._baseline(board, top, size.key_h, type_)), type_, tones.text_dim)
    x += BRACKET + KEY_PAD + board.width_of(text, type_) + KEY_PAD
    board.block(whole(x), y0, whole(x + BRACKET), y1, tones.text_bright)
    x += BRACKET + ITEM_GAP
    four = cell(size, board)
    figure = reading.whole
    board.text(figure.text if figure else NO_READING, x + four, whole(look._baseline(board, row, size.line, size.value)),
               size.value, tones.text, "right")
    x += four + ITEM_GAP
    _bar(board, tones, reading, x, row, size)
    return x + size.bar[0]


def _bar(board: Board, tones: Tones, reading: Reading, x: float, row: float, size: Size) -> None:
    """One solid fill from the left in an outlined track; critical, 12 px (11) in a 3 px double border, the fill keeping the
    normal bar's height (10.2)."""
    wide, normal, tall = size.bar
    critical = reading.level == SEVERITY_CRITICAL
    high, border = (tall, 3) if critical else (normal, 1)
    y = row + (size.line - high) / 2
    inside = wide - 2 * border
    share = 0.0 if reading.percent is None else 1.0 if reading.full() else min(1.0, max(0.0, reading.percent / 100))
    fill = whole(x + border + inside * share)
    x, x1, y, y1 = whole(x), whole(x + wide), whole(y), whole(y + high)
    if critical:
        board.block(x, y, x1, y1, tones.alert)
        board.block(x + 1, y + 1, x1 - 1, y1 - 1, tones.track)
        board.block(x + 2, y + 2, x1 - 2, y1 - 2, tones.alert)
    else:
        board.block(x, y, x1, y1, tones.border)
    board.block(x + border, y + border, x1 - border, y1 - border, tones.track)
    if share > 0:
        board.block(x + border, y + border, fill, y1 - border, tones.level(reading.level))


def _slot(board: Board, ask: Ask, tones: Tones, left: float, top: float, box: float) -> None:
    """The slot's one box and what it holds, centred in it (10.2). A word's letter-spacing follows its last letter too, so the
    room starts as far in, and the letters themselves stand in the middle."""
    says = ask.says
    kind = kind_of(says)
    if kind is None:
        return
    right, foot = left + box, top + SLOT_H
    if kind == "thumb":
        x = math.floor(left + (box - THUMB) / 2 + 0.5 + 1e-6)
        board.polygons(look._placed(look.THUMB, x, top, THUMB), tones.ok)
        return
    word = dict(says.slot)[kind]
    assert says.ruler is not None
    type_, _need = fit(says.ruler, word, kind, box)
    lead = type_.tracking * type_.size
    baseline = whole(look._baseline(board, top + (SLOT_H - SLOT_LINE) / 2, SLOT_LINE, type_))
    if kind in MARKS:
        board.block(left, top, right, foot, tones.level(kind))
        mark = MARKS[kind]
        span = mark + MARK_GAP + board.width_of(word, type_)
        x = left + lead + (box - lead - span) / 2
        at = whole(x)                   # the mark's own box, on whole px as Chromium paints it; the word keeps its fraction
        if kind == SEVERITY_WARNING:
            y = whole(top + (SLOT_H - 5) / 2)
            board.polygon([(at, y + 5), (at + 3, y), (at + 6, y + 5)], tones.plate_ink)
        else:
            board.polygons(look._placed(look.trefoil(), at, top + (SLOT_H - mark) / 2, mark), tones.plate_ink)
        board.text(word, x + mark + MARK_GAP, baseline, type_, tones.plate_ink)
        return
    line, grey = board.hair(), ask.pal.stale
    board.rule(left, top, right, top + line, grey)
    board.rule(left, foot - line, right, foot, grey)
    board.rule(left, top + line, left + line, foot - line, grey)
    board.rule(right - line, top + line, right, foot - line, grey)
    inner = box - 2
    x = left + 1 + lead + (inner - lead - board.width_of(word, type_)) / 2
    board.text(word, x, baseline, type_, grey)


__all__ = ["LARGE", "LOWEST_BAR", "SLOT_BOX", "SLOT_H", "SMALL", "Size", "cell", "fit", "growth", "key_room", "kind_of", "need",
           "render", "screen_box", "size_of", "steps", "whole", "width"]

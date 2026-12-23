"""Overseer's taskbar strip, its tray icon, the strip's pointer response and the alive mark (#78), by
design/mockups/overseer/DESIGN_NOTES.md sections 10 and 11. The places are the approved figures' (final.html, as the browser lays
them out and paints them, at 1x and 2x), and the strip is held to what design/mockups/overseer/check.py holds the mockups to: one
slot box per height and language in every state, an even number of px wide in every language, what it holds in its middle, the
lamp from the one plate rule, the states apart. The mockup kit's copy of the plate's rule (kit.strip_width, slot_box, slot_fit),
which the figures are built from and check.py holds them to, is held to the skin's, and section 2's price of NO LINK at 11 px to
the rule.
The tray icon is held to the mockup kit's own drawing (kit.tray_icon), pixel for pixel, and to the figures section 11 gives for it
on a dark and a light taskbar. The options on the strip (3.10) and the strip's and the tray's draw times are held here too (#79).
The shared suites (test_skin_states.py, test_skin_hover.py, test_skin_guard.py, the budgets and the frame check) draw the strip
and the tray too, and tests/test_skin_overseer.py holds what every surface shares."""
from __future__ import annotations

import importlib
import itertools
import math
import re
import statistics
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from usage_monitor import i18n
from usage_monitor.render import dump
from usage_monitor.render.model import SURFACE_TASKBAR, HoverPlay, severity_for
from usage_monitor.render.skins import RenderOptions, get_skin
from usage_monitor.render.skins.overseer import ASKED, Asked, case, look, strip, tray
from usage_monitor.render.skins.overseer.words import read
from usage_monitor.render.skins.starbase.common import Board
from usage_monitor.themes import colour

REPO = Path(__file__).resolve().parent.parent
DESIGN = REPO / "design" / "mockups" / "overseer"
THEME = dump.load_theme_objects()["overseer"]
SKIN = get_skin("overseer")
VARIANTS = tuple(variant.id for variant in THEME.variants)
BARS = (48, 40, 36, 32, 30)
SCALES = (1.0, 1.25, 1.5, 1.75, 2.0)
TRAY_SIZES = (16, 20, 24, 32)
# The approved figures' places at 100 %, from the strip's top left corner (DESIGN_NOTES.md 10.1, 10.2): the plate's top, the
# slot's top, and the lamp's hole.
PLATE_TOP = {48: 8, 40: 4, 36: 3, 32: 2, 30: 2}
SLOT_TOP = {48: 16, 40: 12, 36: 10, 32: 7, 30: 6}
LAMP_HOLE = {48: (294, 20), 40: (294, 16), 36: (294, 14), 32: (255, 12), 30: (255, 11)}
WIDTHS = {"en": (308, 268), "fr": (326, 286), "es": (318, 278), "tr": (318, 278)}     # at 48, 40, 36 px; at 32, 30 px


def model(state: str, language: str = "en") -> Any:
    if language == "en":
        return dump.sample_model(state)
    return dump.sample_model(state, locale=i18n.dev_locale(language))


def bar_of(shown: Any, bar: int = 48, scale: float = 1.0, variant: str = "pip", **options: Any) -> Image.Image:
    shown = model(shown) if isinstance(shown, str) else shown
    return SKIN.render_taskbar(shown, THEME, THEME.variant(variant), round(bar * scale), scale, RenderOptions(**options))


def icon(shown: Any, size: int, variant: str = "pip") -> Image.Image:
    shown = model(shown) if isinstance(shown, str) else shown
    return SKIN.render_tray_icon(shown, THEME, THEME.variant(variant), size)


def rgb(name: str, variant: str = "pip") -> tuple[int, int, int]:
    return getattr(look.palette_of(THEME, THEME.variant(variant)), name)[:3]


@contextmanager
def spied() -> Iterator[dict[str, list[Any]]]:
    """Every run of words, block, rule and set of shapes a frame draws on its boards, in logical px."""
    seen: dict[str, list[Any]] = {"text": [], "block": [], "rule": [], "polygons": []}
    real = {name: getattr(Board, name) for name in seen}

    def text(self: Any, words: str, x: float, baseline: float, type_: Any, color: Any, align: str = "left") -> float:
        width = real["text"](self, words, x, baseline, type_, color, align)
        seen["text"].append({"text": words, "x": x - (width if align == "right" else 0), "width": width, "baseline": baseline,
                             "type": type_, "color": color[:3]})
        return width

    def block(self: Any, x0: float, y0: float, x1: float, y1: float, color: Any, radii: Any = 0.0) -> None:
        seen["block"].append(((x0, y0, x1, y1), None if color is None else color[:3]))
        return real["block"](self, x0, y0, x1, y1, color, radii)

    def rule(self: Any, x0: float, y0: float, x1: float, y1: float, color: Any) -> None:
        seen["rule"].append(((x0, y0, x1, y1), color[:3]))
        return real["rule"](self, x0, y0, x1, y1, color)

    def polygons(self: Any, shapes: Any, color: Any) -> None:
        seen["polygons"].append(([list(shape) for shape in shapes], color[:3]))
        return real["polygons"](self, shapes, color)

    for name, spy in (("text", text), ("block", block), ("rule", rule), ("polygons", polygons)):
        setattr(Board, name, spy)
    try:
        yield seen
    finally:
        for name, method in real.items():
            setattr(Board, name, method)


def differing(a: Image.Image, b: Image.Image) -> int:
    """Pixels that differ in colour or coverage, as tests/test_skin_states.py counts them."""
    assert a.size == b.size
    mask = None
    for band in ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).split():
        changed = band.point(lambda v: 255 if v else 0)
        mask = changed if mask is None else ImageChops.lighter(mask, changed)
    return sum(1 for v in mask.getdata() if v)


def runs_of(image: Image.Image, y: int, colour: tuple[int, int, int], x0: int = 0) -> list[tuple[int, int]]:
    """The runs of ``colour`` along row ``y``, as (first, past the last) px."""
    found, start = [], None
    for x in range(x0, image.width + 1):
        hit = x < image.width and image.getpixel((x, y))[:3] == colour
        if hit and start is None:
            start = x
        elif not hit and start is not None:
            found.append((start, x))
            start = None
    return found


# ── The plate: as tall as the taskbar, one width per height and language ─────

@pytest.mark.parametrize("scale", SCALES)
def test_the_strip_is_the_taskbar_band_one_width_per_height_whatever_it_shows(scale: float) -> None:
    """The picture is as tall as the taskbar, the plate never taller; 308 px wide at 48, 40 and 36 px and 268 at 32 and 30, in
    every state (DESIGN_NOTES.md 2): the clock beside it never moves."""
    for bar in BARS:
        height = round(bar * scale)
        widths = set()
        for state in dump.DUMP_STATE_NAMES:
            image = bar_of(state, bar, scale)
            box = image.getchannel("A").getbbox()
            assert image.height == height and box is not None and box[3] - box[1] < height, (state, bar)
            widths.add(image.width)
        drawn_at = min(scale, height / strip.LOWEST_BAR)          # 30 px at 175 % is a 52 px taskbar: the strip a little smaller
        assert widths == {case._px(308 if bar >= 36 else 268, drawn_at)}, (bar, scale, widths)


def test_a_lower_taskbar_draws_the_30_px_strip_smaller_and_cuts_nothing() -> None:
    """Under 30 logical px the strip is drawn at a smaller scale, as Starbase's is: as tall as the taskbar, the plate whole."""
    for height in (20, 24, 28, 29):
        image = bar_of("critical", 30, height / 30)
        alpha = image.getchannel("A")
        assert image.height == height and alpha.getbbox()[1] > 0 and alpha.getbbox()[3] < height, height


@pytest.mark.parametrize("language", sorted(WIDTHS))
def test_a_language_widens_the_plate_once_by_what_its_widest_slot_word_lacks(language: str) -> None:
    """3.11: the slot word gives way (its letter-spacing, then 10 px), then the plate grows for the language by what its widest
    word still lacks, rounded up to an even number of px, and the box with it, in every state: 326 / 286 px in French, 318 / 278
    Spanish (its words lack 8.63 px: 10, not 9), 318 / 278 Turkish."""
    for bar, width in zip((48, 30), WIDTHS[language]):
        sizes = {bar_of(model(state, language), bar).width for state in ("normal3", "warning", "critical", "stale", "offline",
                                                                          "rate_limited", "paused", "loading")}
        assert sizes == {width}, (language, bar, sizes)
    assert strip.growth(says_of(model("normal3", language))) == WIDTHS[language][0] - 308


def says_of(shown: Any) -> Any:
    """What a frame says, as the skin reads it."""
    return read(shown, "pip", Board(1, 1, 1.0, look.faces_of(THEME, THEME.variant("pip"))))


# ── The screen's row (10.2) ───────────────────────────────────────────────────

# The approved figure normal3 at 36 px, as the browser paints it: the brackets (text_bright), the bars' outline (border) on the
# bar's top row and the session's fill (accent), from the strip's left, at 1x; at 2x the same from whole CSS px, doubled.
ROW_36 = {"brackets": [(15, 17), (41, 43), (122, 124), (148, 150)], "bars": [(90, 114), (197, 221)], "fill": [(91, 94)]}


@pytest.mark.parametrize("scale", (1.0, 2.0))
def test_the_row_stands_where_the_approved_figure_paints_it(scale: float) -> None:
    """Every box from whole CSS px, the words keeping their fractions: Chromium paints the figures so at 1x and at 2x."""
    k = int(scale)
    image = bar_of("normal3", 36, scale)
    bracket_row, bar_row, fill_row = (15 * k, 14 * k, 18 * k)
    assert runs_of(image, bracket_row, rgb("text_bright")) == [(a * k, b * k) for a, b in ROW_36["brackets"]]
    assert runs_of(image, bar_row, rgb("border")) == [(a * k, b * k) for a, b in ROW_36["bars"]]
    assert runs_of(image, fill_row, rgb("accent"), 90 * k)[0] == tuple(v * k for v in ROW_36["fill"][0])


# The approved figure critical at 36 and 30 px at 1x, as the browser paints it (the session's bar, 93 %): the alert and track runs
# down a column through its empty end and along a row through its middle, from the strip's top left corner. DESIGN_NOTES.md 10.2:
# 12 px (11 at 32 and 30 px) in a 3 px double border, 1 px line, 1 px gap, 1 px line, so the fill keeps 6 px (5); at 2x the same
# from whole CSS px, doubled.
CRITICAL_BAR = {
    36: {"column": (110, [("alert", 12, 13), ("track", 13, 14), ("alert", 14, 15), ("track", 15, 21), ("alert", 21, 22),
                          ("track", 22, 23), ("alert", 23, 24)]),
         "row": (18, [("alert", 90, 91), ("track", 91, 92), ("alert", 92, 110), ("track", 110, 111), ("alert", 111, 112),
                      ("track", 112, 113), ("alert", 113, 114)])},
    30: {"column": (93, [("alert", 9, 10), ("track", 10, 11), ("alert", 11, 12), ("track", 12, 17), ("alert", 17, 18),
                         ("track", 18, 19), ("alert", 19, 20)]),
         "row": (14, [("alert", 77, 78), ("track", 78, 79), ("alert", 79, 93), ("track", 93, 94), ("alert", 94, 95),
                      ("track", 95, 96), ("alert", 96, 97)])},
}


def _roles(pixels: list[tuple[int, ...]], start: int) -> list[tuple[str, int, int]]:
    """The runs of alert and of track along a line of pixels, from ``start``."""
    names = {rgb("alert"): "alert", rgb("track"): "track"}
    found: list[tuple[str, int, int]] = []
    for at, pixel in enumerate(pixels, start):
        name = names.get(pixel[:3])
        if name and found and found[-1][0] == name and found[-1][2] == at:
            found[-1] = (name, found[-1][1], at + 1)
        elif name:
            found.append((name, at, at + 1))
    return found


@pytest.mark.parametrize("scale", (1.0, 2.0))
@pytest.mark.parametrize("bar", sorted(CRITICAL_BAR))
def test_the_critical_bar_is_the_approved_double_border_round_a_fill_that_keeps_its_height(bar: int, scale: float) -> None:
    """The critical bar as the approved figure paints it: 12 px (11) tall, its border 1 px line, 1 px gap, 1 px line, the fill
    6 px (5) as the normal bar's, at 1x and 2x."""
    k = int(scale)
    image = bar_of("critical", bar, scale)
    x, down = CRITICAL_BAR[bar]["column"]
    y, across = CRITICAL_BAR[bar]["row"]
    column = [image.getpixel((x * k, row)) for row in range(image.height)]
    line = [image.getpixel((col, y * k)) for col in range(60 * k, 120 * k)]
    assert _roles(column, 0) == [(name, a * k, b * k) for name, a, b in down]
    assert _roles(line, 60 * k) == [(name, a * k, b * k) for name, a, b in across]


def _slot_boxes(shown: Any, bar: int, scale: float = 1.0) -> list[tuple[float, float, float, float]]:
    """The slot's box as the frame draws it: a plate's block, the outline's four rules, or the thumb's 16 px box."""
    with spied() as seen:
        bar_of(shown, bar, scale)
    plates = [xy for xy, colour in seen["block"] if colour in (rgb("warn"), rgb("alert")) and xy[3] - xy[1] == 16]
    lines = [xy for xy, colour in seen["rule"] if colour == rgb("stale")]
    thumbs = [shape for shapes, colour in seen["polygons"] if len(shapes) == 2 for shape in shapes]
    found = plates
    if lines:
        found.append((min(x for x, *_ in lines), min(y for _x, y, *_ in lines), max(x for *_x, x, _y in lines),
                      max(y for *_r, y in lines)))
    if thumbs:
        xs, ys = [x for shape in thumbs for x, _y in shape], [y for shape in thumbs for _x, y in shape]
        middle = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        found.append((middle[0] - 24, middle[1] - 8, middle[0] + 24, middle[1] + 8))
    return found


@pytest.mark.parametrize("bar", BARS)
def test_the_slot_is_one_box_in_every_state_and_the_thumb_stands_in_its_middle(bar: int) -> None:
    """48 x 16 px at x 231..279 (195..243 at 32 and 30 px), its top the screen's + 5 (48, 40), + 4 (36), 2 (32) and 1 (30) px,
    the same box for the thumb, WARN, CRIT and the link's word in its outline; the thumb's middle the box's (10.2)."""
    left = 231 if bar >= 36 else 195
    want = (left, SLOT_TOP[bar], left + 48, SLOT_TOP[bar] + 16)
    for state in ("normal3", "warning", "critical", "guard_hold_session", "stale", "offline", "rate_limited", "stale3"):
        assert _slot_boxes(state, bar) == [want], (state, bar)
    for state in ("paused3", "loading", "no_credentials"):                  # paused and normal, and no reading: the box is empty
        assert _slot_boxes(state, bar) == [], state


@pytest.mark.parametrize("language", ("fr", "es", "tr"))
def test_in_another_language_the_box_widens_by_what_the_plate_grew_and_keeps_its_right_edge(language: str) -> None:
    """66, 58 and 58 px with the drafts, its right edge where English's is, in every state of the language."""
    grow = WIDTHS[language][0] - 308
    for bar in (48, 30):
        right = (279 if bar == 48 else 243) + grow
        for state in ("warning", "critical", "stale", "offline", "rate_limited"):
            boxes = _slot_boxes(model(state, language), bar)
            assert boxes == [(right - 48 - grow, SLOT_TOP[bar], right, SLOT_TOP[bar] + 16)], (language, state, bar, boxes)


def _thumb_middle(shown: Any, bar: int) -> float | None:
    """The middle across of the thumb's two shapes, the cuff and the fist, where the frame places them, in logical px."""
    with spied() as seen:
        bar_of(shown, bar)
    xs = [x for shapes, _colour in seen["polygons"] if len(shapes) == 2 for shape in shapes for x, _y in shape]
    return (min(xs) + max(xs)) / 2 if xs else None


def _ink_across(image: Image.Image, x0: int, x1: int, colour: tuple[int, int, int]) -> tuple[int, int] | None:
    """The columns from ``x0`` to ``x1`` that hold a px of ``colour`` in any row: (the first, past the last)."""
    crop = image.crop((x0, 0, x1, image.height)).convert("RGB")
    xs = {index % crop.width for index, pixel in enumerate(crop.getdata()) if pixel == colour}
    return (x0 + min(xs), x0 + max(xs) + 1) if xs else None


@pytest.mark.parametrize("language", ("en", "fr", "es", "tr", i18n.PSEUDO))
def test_the_box_is_even_in_every_language_and_the_thumb_stands_in_its_middle_on_whole_px(language: str) -> None:
    """Chris, 2026-12-22 (#78; DESIGN_NOTES.md 3.11, 10.2, 14.5): the plate grows for a language by what its widest slot word
    still lacks, rounded up to an even number of px, so the box is even in every language: 48 px in English, 66 French, 58 Spanish
    and Turkish, 68 in the pseudo-locale. Then the 16 px thumb's middle is the box's on whole pixels, where the frame places it and
    in its ink as the picture shows it (14 device px at 1x, 28 at 2x), at all five heights. Spanish's words lack 8.63 px and the
    pseudo-locale's 18.31: grown by 9 and 19 px, boxes of 57 and 67 put the thumb 0.5 px right of their middle."""
    grow = strip.growth(says_of(model("normal3", language)))
    wrong = [] if grow % 2 == 0 else [f"the plate grows {grow} px, an odd number"]
    for bar in BARS:
        (x0, _top, x1, _foot), = _slot_boxes(model("warning", language), bar)     # the box, as the warning plate fills it
        middle = (x0 + x1) / 2
        if x1 - x0 != strip.SLOT_BOX + grow:
            wrong.append(f"{bar} px: the box is {x1 - x0:g} px wide, not the {strip.SLOT_BOX} px and the plate's {grow}")
        if (x1 - x0) % 2:
            wrong.append(f"{bar} px: the box is {x1 - x0:g} px wide ({x0:g}..{x1:g}), an odd number")
        placed = _thumb_middle(model("normal3", language), bar)
        if placed != middle:
            wrong.append(f"{bar} px: the thumb's middle is {placed:g}, the box's {middle:g}")
        for k in (1, 2):
            ink = _ink_across(bar_of(model("normal3", language), bar, float(k)), round(x0 * k), round(x1 * k), rgb("ok"))
            if ink is None or ink[1] - ink[0] != look.THUMB_INK * k or (ink[0] + ink[1]) / 2 != middle * k:
                wrong.append(f"{bar} px at {k}x: the thumb's ink is {ink}, its middle "
                             f"{'none' if ink is None else f'{(ink[0] + ink[1]) / 2:g}'}, the box's {middle * k:g}")
    assert not wrong, (language, wrong)


# ── The kit's copy of the plate's rule (3.11, 10.2, 14.5) ─────────────────────
# The approved figures are built from the mockups' kit (kit.strip_width, slot_box, slot_fit), and check.py holds them to that same
# kit, while the skin is held to WIDTHS: these hold the two copies of the rule to each other. The kit fixture is the tray's, below.

@pytest.mark.parametrize("language", ("en", "fr", "es", "tr"))
def test_the_kit_grows_the_plate_and_its_box_and_sets_each_slot_word_as_the_skin_does(language: str, kit: Any) -> None:
    """With the kit's draft words, which are the catalogs', the kit's plate is the skin's at all five heights, its box the skin's,
    and every slot word takes the same step in its box. A kit that stayed even but grew 2 px more than the skin in every language
    that grows (328 / 288 French, 320 / 280 Spanish and Turkish) passed check.py and every other test."""
    kit_module, _samples = kit
    says = says_of(model("normal3", language))
    short = kit_module.words(language)["short"]
    assert [(kind, short[kind]) for kind in kit_module.SLOT_KINDS] == list(says.slot), "the figures size other words than the app"
    grow = strip.growth(says)
    wrong = []
    for bar in BARS:
        drawn, drawn_box = kit_module.strip_width(bar, language), kit_module.slot_box(bar, language)
        if (drawn, drawn_box) != (strip.width(says, bar), strip.SLOT_BOX + grow):
            wrong.append(f"{bar} px: the kit's plate and box are {drawn} and {drawn_box} px, the skin's {strip.width(says, bar)} "
                         f"and {strip.SLOT_BOX + grow}")
    named = {name: (size, tracking) for size, tracking, name in kit_module.SLOT_STEPS}
    for kind, word in says.slot:
        type_, _need = strip.fit(says.ruler, word, kind, strip.SLOT_BOX + grow)
        step = named[kit_module.slot_fit(word, kind, kit_module.slot_box(48, language))[0]]
        if step != (type_.size, type_.tracking):
            wrong.append(f"{word}: the kit sets it at {step} in its box, the skin at {(type_.size, type_.tracking)}")
    assert not wrong, (language, wrong)


# A slot word's made-up need, given as what it lacks past the box (its half px of margin with it) at every step: whether it fits at
# its first step, and the px the plate grows. A word or a lack at most 1e-6 px past an edge counts as within it, so float noise in a
# sum of widths decides nothing; then the lack is rounded up to an even number of px.
SLOT_EDGES = {-0.5: (True, 0), 0.0: (True, 0), 1e-9: (True, 0), 0.43: (False, 2), 1.0: (False, 2), 1 + 1e-9: (False, 2),
              2 + 1e-9: (False, 2), 8.63: (False, 10), 9.9951: (False, 10), 10 + 1e-9: (False, 10), 17.44: (False, 18),
              18.31: (False, 20)}


def test_the_kit_and_the_skin_keep_one_rule_to_its_edges(kit: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rule itself, whatever the words measure: the same English plates, box, margin, padding and steps in both copies, and a
    word of a made-up need fits its box, or grows the plate, the same in both, as SLOT_EDGES has it. The kit had no 1e-6 where the
    skin has it (strip.fit, strip._growth): a word 1e-9 px over the box did not fit, and a lack 1e-9 px over 2 or 10 px grew the
    kit's plate by 4 or 12, the skin's by 2 or 10."""
    kit_module, _samples = kit
    assert ((kit_module.SLOT_BOX, kit_module.SLOT_HEIGHT, kit_module.SLOT_MARGIN, kit_module.SLOT_PAD)
            == (strip.SLOT_BOX, strip.SLOT_H, strip.SLOT_MARGIN, strip.SLOT_PAD))
    assert {bar: kit_module.STRIP_WIDTH[bar] for bar in BARS} == {bar: strip.size_of(bar).width for bar in BARS}
    for kind in kit_module.SLOT_KINDS:
        assert ([(size, tracking) for size, tracking, _name in kit_module.SLOT_STEPS]
                == [(type_.size, type_.tracking) for type_ in strip.steps(kind)]), kind
    english = says_of(model("normal3"))
    wrong = {}
    for lacks, want in SLOT_EDGES.items():
        made_up = strip.SLOT_BOX - strip.SLOT_MARGIN + lacks
        monkeypatch.setattr(kit_module, "slot_need", lambda *_args, made_up=made_up: made_up)
        monkeypatch.setattr(strip, "need", lambda *_args, made_up=made_up: made_up)
        in_kit = (kit_module.slot_fit("WORD", "stale", kit_module.SLOT_BOX)[0] == kit_module.SLOT_STEPS[0][2],
                  kit_module.strip_width(48) - kit_module.STRIP_WIDTH[48])
        in_skin = (strip.fit(english.ruler, "WORD", "stale", strip.SLOT_BOX)[0] == strip.steps("stale")[0],
                   strip._growth.__wrapped__(english.slot, strip._faces(english.ruler)))    # past its cache: the needs are made up
        if (in_kit, in_skin) != (want, want):
            wrong[lacks] = {"kit": in_kit, "skin": in_skin, "want": want}
    assert not wrong, wrong


def test_the_notes_price_no_link_at_11_px_by_the_rule(kit: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """DESIGN_NOTES.md section 2: NO LINK gives way to 10 px "rather than widen every strip by 4 px (8 to keep its tracking)", what
    the plate would grow by under the rule if the word stopped at 11 px with no letter-spacing (it lacks 2.4 px), or kept its .06
    (7.0): worked out by the kit and by the skin, each with its later steps taken away. Rounded up to any whole px, it was 3."""
    kit_module, _samples = kit
    notes = (DESIGN / "DESIGN_NOTES.md").read_text(encoding="utf-8")
    said = re.search(r"NO LINK is wider than WARN;[^\n]*? widen every strip by (\d+) px \((\d+) to keep its tracking\)", notes)
    assert said, "DESIGN_NOTES.md section 2 no longer says what NO LINK would cost at 11 px"
    english = says_of(model("normal3"))
    link = tuple((kind, word) for kind, word in english.slot if kind == "offline")
    assert link == (("offline", "NO LINK"),), link
    steps, every = strip.steps, kit_module.SLOT_STEPS
    monkeypatch.setattr(kit_module, "SLOT_KINDS", ("offline",))
    worked = []
    for kept in (2, 1):                 # 11 px with no letter-spacing; 11 px .06
        monkeypatch.setattr(strip, "steps", lambda kind, kept=kept: steps(kind)[:kept])
        monkeypatch.setattr(kit_module, "SLOT_STEPS", every[:kept])
        worked.append((kit_module.strip_width(48) - kit_module.STRIP_WIDTH[48],
                       strip._growth.__wrapped__(link, strip._faces(english.ruler))))       # past its cache: its steps are cut
    assert worked == [(int(said[1]),) * 2, (int(said[2]),) * 2], (worked, said[0])


def _slot_word(seen: dict[str, list[Any]]) -> dict[str, Any]:
    return next(run for run in seen["text"] if run["x"] > 190)


@pytest.mark.parametrize("bar", (48, 30))
def test_a_word_or_a_plates_mark_and_word_stand_in_the_middle_of_the_box(bar: int) -> None:
    """Their ink, the letter-spacing after the last letter left out, within 0.5 px of the box's middle across (check.py's
    measure; the figures' farthest is 0.35 px, WARN), and WARN, CRIT, STALE and WAIT set at 11 px, .06; NO LINK gives way to 10 px
    with no letter-spacing (3.11)."""
    middle = (231 if bar >= 36 else 195) + 24
    expected = {"warning": ("WARN", 11, 0.06), "critical": ("CRIT", 11, 0.06), "stale": ("STALE", 11, 0.06),
                "offline": ("NO LINK", 10, 0.0), "rate_limited": ("WAIT", 11, 0.06)}
    for state, (word, size, tracking) in expected.items():
        with spied() as seen:
            bar_of(state, bar)
        run = _slot_word(seen)
        assert (run["text"], run["type"].size, run["type"].tracking) == (word, size, tracking), state
        end = run["x"] + run["width"] - tracking * size
        start = run["x"]
        if state in strip.MARKS:
            marks = [shape for shapes, colour in seen["polygons"] if colour == rgb("plate_ink") for shape in shapes]
            start = min(x for shape in marks for x, _y in shape)
        assert abs((start + end) / 2 - middle) <= 0.5, (state, start, end)


def test_the_plates_are_ink_on_warn_and_alert_and_the_trefoil_means_critical_alone() -> None:
    """WARN after a triangle on a warn plate, CRIT after the trefoil on an alert plate, in plate_ink; no plate when every limit is
    normal; the guard's hold raises its row to critical, so CRIT (3.6, 3.8)."""
    for state, plate, word, shapes in (("warning", "warn", "WARN", 1), ("critical", "alert", "CRIT", 4),
                                       ("guard_hold_session", "alert", "CRIT", 4)):
        with spied() as seen:
            image = bar_of(state)
        run = _slot_word(seen)
        assert run["text"] == word and run["color"] == rgb("plate_ink"), state
        assert image.getpixel((233, 17))[:3] == rgb(plate), state
        inked = [len(found) for found, colour in seen["polygons"] if colour == rgb("plate_ink")]
        assert inked == [shapes], (state, inked)
    for state in ("normal3", "paused3", "stale3", "offline3", "rate_limited3"):
        with spied() as seen:
            bar_of(state)
        assert not [found for found, colour in seen["polygons"] if len(found) == 4], state


@pytest.mark.parametrize("state", ("stale", "offline", "rate_limited", "stale3", "offline3", "rate_limited3"))
def test_old_readings_say_the_links_word_in_the_outline_and_fade(state: str) -> None:
    """The box's 1 px outline in stale, the band's word centred in it (STALE, NO LINK, WAIT), the last reading kept in grey,
    and the screen's contents laid at 0.75 (3.7): a bracket is no longer the stale grey itself."""
    with spied() as seen:
        image = bar_of(state)
    word = {"stale": "STALE", "offline": "NO LINK", "rate_limited": "WAIT"}[state.rstrip("3")]
    assert _slot_word(seen)["text"] == word and _slot_word(seen)["color"] == rgb("stale")
    assert {run["color"] for run in seen["text"]} == {rgb("stale")}
    bracket = image.getpixel((16, 20))[:3]
    assert bracket != rgb("stale") and all(0.7 * s <= b <= s for s, b in zip(rgb("stale"), bracket)), bracket


def test_paused_keeps_its_colours_and_does_not_fade_and_no_reading_shows_dashes() -> None:
    """Paused keeps every colour whole (3.7); with no reading at all the values say -- and the bars are empty."""
    assert bar_of("paused3").getpixel((16, 20))[:3] == rgb("text_bright")
    with spied() as seen:
        bar_of("loading")
    assert [run["text"] for run in seen["text"]] == ["5H", "--", "7D", "--"]


@pytest.mark.parametrize("language", ("en", "fr", "es", "tr", i18n.PSEUDO))
def test_every_status_word_and_a_three_digit_percent_fit(language: str) -> None:
    """100% fills its cell four digits wide and no more; the slot keeps its least gap after the week's bar (8 px, 6 at 32 and
    30); no slot word is cut in any language, the pseudo-locale too: the plate grows instead (3.11)."""
    full = replace(model("critical", language), rows=[replace(row, percent=100.0) for row in model("critical", language).rows])
    for bar in BARS:
        size = strip.size_of(bar)
        with spied() as seen:
            bar_of(full, bar)
        ruler = Board(1, 1, 1.0, look.faces_of(THEME, THEME.variant("pip")))
        values = [run for run in seen["text"] if run["type"] == size.value]
        assert len(values) == 2 and all(run["width"] <= strip.cell(size, ruler) + 1e-6 for run in values), (bar, values)
        bars = sorted(xy for xy, colour in seen["block"] if colour == rgb("alert") and xy[3] - xy[1] == size.bar[2])
        slot = [xy for xy, colour in seen["block"] if colour == rgb("alert") and xy[3] - xy[1] == 16]
        assert slot and slot[0][0] - bars[-1][2] >= size.gap - 0.5, (bar, bars, slot)
        for state in ("warning", "critical", "stale", "offline", "rate_limited"):
            with spied() as seen:
                bar_of(model(state, language), bar)
            said = dict(says_of(model(state, language)).slot)
            assert _slot_word(seen)["text"] == said[state], (language, state, bar)


# ── The lamp (3.7, 3.8, 10.2) ─────────────────────────────────────────────────

def _lamp(image: Image.Image, bar: int, x: int = 2) -> tuple[int, int, int]:
    hole_x, hole_y = LAMP_HOLE[bar]
    return image.getpixel((hole_x + x, hole_y + 4))[:3]


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("bar", (48, 32))
def test_the_lamp_lights_from_the_one_plate_rule(variant: str, bar: int) -> None:
    """ok with no plate, warn with WARN, alert with CRIT (Says.plate, the rule the slot's plate follows); paused keeps its
    shape in the same colours; the guard's hold leaves a live lamp's colour at half its opacity; a lamp that is not live keeps
    its stale look, hold or not."""
    paused_warning = replace(model("paused3"), rows=[replace(model("paused3").rows[0], percent=80.0, severity="warning"),
                                                     *model("paused3").rows[1:]])
    for shown, tone in (("normal3", "ok"), ("warning", "warn"), ("critical", "alert"), ("paused3", "ok"),
                        (paused_warning, "warn"), ("guard_armed", "ok")):
        assert _lamp(bar_of(shown, bar, variant=variant), bar) == rgb(tone, variant), shown
    held = _lamp(bar_of("guard_hold_session", bar, variant=variant), bar)
    assert held != rgb("alert", variant) and all(abs(h - a / 2) <= 14 for h, a in zip(held, rgb("alert", variant))), held
    old = replace(model("stale3"), guard=model("guard_hold_session").guard)
    assert bar_of(old, bar, variant=variant).tobytes() == bar_of("stale3", bar, variant=variant).tobytes()


@pytest.mark.parametrize("variant", ("pip", "rocket"))
def test_a_hold_dims_a_paused_lamp_too(variant: str) -> None:
    """3.8: "Only a live or paused lamp dims". Paused with the guard holding on the session: the held row is critical, so the
    lamp lights alert (paused's disc with its gap) at half its opacity, on the strip and the widget; the slot shows CRIT."""
    held = replace(model("paused3"), guard=model("guard_hold_session").guard)
    alert = rgb("alert", variant)
    for bar in (48, 32):
        with spied() as seen:
            image = bar_of(held, bar, variant=variant)
        lit = _lamp(image, bar)
        assert lit != alert and all(abs(h - a / 2) <= 14 for h, a in zip(lit, alert)), (bar, lit)
        assert _lamp(image, bar, 4) != lit                                         # the gap down the middle: paused's shape
        assert _slot_word(seen)["text"] == "CRIT"
    widget = SKIN.render_floating(held, THEME, THEME.variant(variant), 1.0, None)
    middle = widget.getpixel((148, widget.height - 14))[:3]
    assert middle != alert and all(abs(h - a / 2) <= 14 for h, a in zip(middle, alert)), middle


@pytest.mark.parametrize("scale", (1.0, 2.0))
def test_the_strips_link_states_differ_at_every_height(scale: float) -> None:
    """check.py's rule on the figures, the app's (docs/UI_ARCHITECTURE.md, Lamp kinds): stale, no link and rate limited apart,
    and paused apart from live and from each of them, by 16 x scale² pixels at least, at all five heights, in every colour."""
    states = ("normal3", "paused", "stale", "offline", "rate_limited")
    pairs = [*itertools.combinations(states[2:], 2), *(("paused", other) for other in ("normal3", *states[2:]))]
    for variant in VARIANTS:
        for bar in BARS:
            drawn = {state: bar_of(state, bar, scale, variant) for state in states}
            for a, b in pairs:
                assert differing(drawn[a], drawn[b]) >= 16 * scale * scale, (variant, bar, a, b)


# ── Odd numbers ───────────────────────────────────────────────────────────────

def _with_percent(percent: float | None) -> Any:
    base = model("normal3")
    return replace(base, rows=[replace(row, percent=percent) for row in base.rows])


def test_odd_numbers_are_drawn_too() -> None:
    """No rows, one row, no reading, not a number, over 100 and under 0, as Starbase's and Night City's tests have them: drawn
    on the strip and the tray, and a number that is not finite is no reading, "--" and an empty bar on the strip and an unlit
    bolt on the tray, as on the widget (common.read)."""
    base = model("normal3")
    for rows in ([], list(base.rows[:1])):
        shown = replace(base, rows=rows)
        assert bar_of(shown).size == bar_of("normal3").size
        assert icon(shown, 16).size == (16, 16)
    missing = {size: icon(_with_percent(None), size).tobytes() for size in TRAY_SIZES}
    full = {size: icon(_with_percent(100.0), size).tobytes() for size in TRAY_SIZES}
    for percent, text in ((None, "--"), (math.nan, "--"), (math.inf, "--"), (-3.0, "0%"), (412.0, "412%"), (99.6, "100%")):
        shown = _with_percent(percent)
        for bar in (48, 30):
            with spied() as seen:
                image = bar_of(shown, bar)
            assert image.size == bar_of("normal3", bar).size
            values = [run["text"] for run in seen["text"] if run["type"] == strip.size_of(bar).value]
            assert values == [text, text], (percent, bar, values)
        for size in TRAY_SIZES:
            drawn = icon(shown, size).tobytes()
            if percent is None or not math.isfinite(percent) or percent < 0:
                assert drawn == missing[size], (percent, size)
            elif percent > 100:
                assert drawn == full[size], (percent, size)


# ── The pointer (7) ───────────────────────────────────────────────────────────

def _mean(image: Image.Image, box: case.Box) -> float:
    return sum(sum(pixel[:3]) for pixel in image.crop(box.xy).getdata()) / (box.size[0] * box.size[1])


@pytest.mark.parametrize("clear", (False, True))
@pytest.mark.parametrize(("bar", "scale"), ((48, 1.0), (32, 1.5), (40, 2.0)))
@pytest.mark.parametrize("state", ("normal3", "critical", "stale3"))
def test_the_strips_screen_brightens_in_two_steps_and_the_metal_does_not(state: str, bar: int, scale: float, clear: bool) -> None:
    """The widget's rule (look.HOVER_STEPS): two frames 60 ms apart, the last held while the pointer stays, the first played on
    the way out; the screen's plateau rises 10 % and its words one step; not a px outside the screen changes (the metal, the
    lamp). Each frame carries what it was drawn from, so it is drawn again from the same ask."""
    base = bar_of(state, bar, scale, transparent_bg=clear)
    asked = base.info[ASKED]
    assert isinstance(asked, Asked) and asked.height_px == round(bar * scale)
    play = SKIN.hover_frames(base, SURFACE_TASKBAR, scale, RenderOptions(transparent_bg=clear))
    assert isinstance(play, HoverPlay) and play.hold and play.delays_ms == (60, 0) and play.leave == play.frames[:1]
    width = strip.width(asked.ask.says, round(bar * scale) / scale)
    hole = case.strip_frame(width, int(round(bar * scale) / scale + 1e-6), scale).screens["main"]
    outside = Image.new("L", base.size, 255)
    outside.paste(0, hole.xy)
    before = _mean(base, hole)
    for frame in play.frames:
        assert frame.size == base.size and isinstance(frame.info[ASKED], Asked)
        assert ImageChops.multiply(ImageChops.difference(frame, base).convert("L"), outside).getbbox() is None
        assert _mean(frame, hole) > before
        before = _mean(frame, hole)
        covered = base.getchannel("A").point(lambda v: 255 if v else 0)
        assert ImageChops.subtract(covered, frame.getchannel("A").point(lambda v: 255 if v else 0)).getbbox() is None


def test_the_strip_never_answers_under_reduce_motion() -> None:
    base = bar_of("normal3")
    assert SKIN.hover_frames(base, SURFACE_TASKBAR, 1.0, RenderOptions(reduce_motion=True)) is None
    assert SKIN.hover_frames(bar_of("normal3", reduce_motion=True), SURFACE_TASKBAR, 1.0, None) is None
    assert SKIN.hover_frames(Image.new("RGBA", base.size), SURFACE_TASKBAR, 1.0, None) is None     # not Overseer's frame


# ── The alive mark: steady ───────────────────────────────────────────────────

@pytest.mark.parametrize("state", ("normal3", "critical", "paused3", "stale3", "offline3", "guard_hold_session"))
def test_the_alive_mark_is_steady(state: str) -> None:
    """The style guide: "The alive LED is steady", "No blink or pulse anywhere, including critical". The model's blink_on, the
    animation phase and reduce_motion change no Overseer frame (the widget, the hover card, the strip, the tray), and the theme
    names no blink, so the app never runs the blinker for it."""
    from usage_monitor.app import blink_cycle

    lit, dark = replace(model(state), blink_on=True), replace(model(state), blink_on=False)
    variant = THEME.variant("pip")
    for draw in (lambda shown, **o: SKIN.render_floating(shown, THEME, variant, 1.0, RenderOptions(**o)),
                 lambda shown, **o: bar_of(shown, 48, 1.0, **o)):
        base = draw(lit).tobytes()
        assert draw(dark).tobytes() == base and draw(lit, phase=0.5).tobytes() == base
        assert draw(lit, reduce_motion=True).tobytes() == base
    assert SKIN.render_tooltip(dark, THEME, variant, 1.0).tobytes() == SKIN.render_tooltip(lit, THEME, variant, 1.0).tobytes()
    assert icon(dark, 24).tobytes() == icon(lit, 24).tobytes()
    assert blink_cycle(THEME) is None


# ── The tray icon (11) ────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def kit() -> Any:
    """The approved mockups' kit (design/mockups/overseer/kit.py), imported as check.py imports it, leaving no bytecode there
    and none of the design folder's modules behind (the standard library's it loaded stay)."""
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(DESIGN))
    try:
        found = importlib.import_module("kit")
        samples = importlib.import_module("samples")
    finally:
        sys.path.remove(str(DESIGN))
        sys.dont_write_bytecode = before
        for name, module in list(sys.modules.items()):
            where = getattr(module, "__file__", None)
            if where and Path(where).resolve().is_relative_to(DESIGN):
                del sys.modules[name]
    return found, samples


@pytest.mark.parametrize("variant", VARIANTS)
def test_the_tray_is_the_approved_bolt_pixel_for_pixel(variant: str, kit: Any) -> None:
    """Every link at 0, 1, 13, 50, 78, 93 and 100 %, live and paused in each severity a reading can have, at 16, 20, 24 and 32 px:
    the kit's icon to the pixel (check.py's sweep). And every row of the approved tray figure, drawn from the app's own sample
    model through the skin."""
    kit_module, samples = kit
    pal = look.palette_of(THEME, THEME.variant(variant))
    for size in TRAY_SIZES:
        for link in ("live", "paused", "stale", "offline", "limited", "no_reading"):
            for percent in (0, 1, 13, 50, 78, 93, 100):
                for severity in (("normal", "warning", "critical") if link in tray.READING_LINKS else (severity_for(None, percent),)):
                    want = kit_module.tray_icon(variant, link, size, percent, severity).convert("RGBA").tobytes()
                    assert tray.icon(pal, link, size, percent, severity).tobytes() == want, (link, size, percent, severity)
        for state, name in samples.TRAY_STATES.items():
            want = kit_module.tray_icon(variant, state, size).convert("RGBA").tobytes()
            assert icon(samples.model(name), size, variant).tobytes() == want, (state, size)


def _lit_rows(image: Image.Image, colour: tuple[int, int, int]) -> int:
    return sum(1 for y in range(image.height) if any(image.getpixel((x, y))[:3] == colour for x in range(image.width)))


def test_the_bolt_fills_in_whole_rows_and_paused_is_the_pause_icon() -> None:
    """13, 78 and 93 % light 2, 9 and 11 rows of 12 at 16 px; 2, 11, 13 of 14 at 20; 3, 16, 19 of 20 at 24; 3, 19, 22 of 24 at 32;
    the bolt is 34, 50, 94 and 132 px; the pause icon 60, 96, 180 and 308, wholly lit, the same at any percent (11)."""
    pal = look.palette_of(THEME, THEME.variant("pip"))
    rows = {16: (2, 9, 11, 12), 20: (2, 11, 13, 14), 24: (3, 16, 19, 20), 32: (3, 19, 22, 24)}
    pixels = {16: (34, 60), 20: (50, 96), 24: (94, 180), 32: (132, 308)}
    for size in TRAY_SIZES:
        lit = [_lit_rows(tray.icon(pal, "live", size, percent, "normal"), rgb("ok")) for percent in (13, 78, 93, 100)]
        assert lit == list(rows[size]), (size, lit)
        assert sum(row.count("#") for row in tray.BOLT[size]) == pixels[size][0]
        paused = [tray.icon(pal, "paused", size, percent, "warning") for percent in (0, 50, 100)]
        assert paused[0].tobytes() == paused[1].tobytes() == paused[2].tobytes()
        assert sum(1 for pixel in paused[0].getdata() if pixel[:3] == rgb("warn")) == pixels[size][1]


def test_critical_turns_the_rim_alert_live_or_paused_and_not_live_wins() -> None:
    """The plate's 1 px rim is the strip's steel (case.STEEL_LIT), alert for a critical reading, live or paused; an old 93 % is
    a grey bolt in a steel rim (11)."""
    for shown, rim in (("normal3", case.STEEL_LIT), ("critical", rgb("alert")), ("stale3", case.STEEL_LIT)):
        assert icon(shown, 16).getpixel((0, 8))[:3] == rim, shown
    paused = replace(model("paused3"), rows=[replace(model("paused3").rows[0], percent=93.0, severity="critical"),
                                             *model("paused3").rows[1:]])
    assert icon(paused, 16).getpixel((0, 8))[:3] == rgb("alert")
    old = replace(model("stale3"), rows=[replace(model("stale3").rows[0], percent=93.0, severity="critical"),
                                         *model("stale3").rows[1:]])
    image = icon(old, 32)
    assert image.getpixel((0, 16))[:3] == case.STEEL_LIT and rgb("alert") not in {pixel[:3] for pixel in image.getdata()}


@pytest.mark.parametrize("variant", VARIANTS)
def test_the_trays_link_states_differ_at_any_reading(variant: str) -> None:
    """Any two of the five link states at any two of check.py's readings differ by max(8, size² / 32) pixels; the closest pair,
    stale and no link at 78 %, by 11, 17, 34 and 45 at 16, 20, 24 and 32 px (11)."""
    pal = look.palette_of(THEME, THEME.variant(variant))
    for size, closest in zip(TRAY_SIZES, (11, 17, 34, 45)):
        drawn = {}
        for link in ("live", "paused", "stale", "offline", "limited"):
            for percent in (0, 1, 13, 50, 78, 93, 100):
                for severity in (("normal", "warning", "critical") if link in tray.READING_LINKS else (severity_for(None, percent),)):
                    drawn[link, percent, severity] = tray.icon(pal, link, size, percent, severity).tobytes()
        least = min(sum(p != q for p, q in zip(itertools.batched(drawn[a], 4), itertools.batched(drawn[b], 4)))
                    for a, b in itertools.combinations(drawn, 2) if a[0] != b[0])
        assert least == closest and least >= max(8, size * size // 32), (size, least)


def test_every_tray_size_is_a_square_of_whole_pixels_and_small_ones_are_refused() -> None:
    """The app asks for 16, 20, 24 and 32 px; any size from 8 px is a square, alpha 0 or 255. Under 8 it is refused, as by the
    other skins."""
    for size in (8, 12, 15, 16, 18, 20, 22, 24, 28, 32, 40, 48, 64):
        image = icon("rate_limited", size)
        assert image.size == (size, size) and image.mode == "RGBA" and set(image.getchannel("A").getdata()) <= {0, 255}, size
    for state in ("normal3", "critical", "paused", "stale", "offline", "rate_limited", "loading"):     # the strike too
        assert icon(state, 64).tobytes() == icon(state, 32).resize((64, 64), Image.Resampling.NEAREST).tobytes(), state
    with pytest.raises(ValueError):
        icon("normal3", 7)


@pytest.mark.parametrize("variant", VARIANTS)
def test_the_tray_draws_in_its_rim_its_plate_its_tone_and_the_tones_unlit_mix_alone(variant: str) -> None:
    """No word, no trefoil, no other colour (3.6, 11): every opaque px of an icon is the rim (the strip's steel, or alert when the
    reading is critical, live or paused), bg, the state's tone (ok, warn, alert for live and paused; stale for the rest) or that
    tone 40 % over bg (CSS color-mix, rounded half to even as kit.py's tray.mix does). The colours come from the palette here,
    not from tray.py."""
    pal = {name: rgb(name, variant) for name in ("bg", "ok", "warn", "alert", "stale")}

    def unlit(tone: tuple[int, int, int]) -> tuple[int, ...]:
        return tuple(round(a * 0.4 + b * 0.6) for a, b in zip(tone, pal["bg"]))
    cases = {"normal3": "ok", "warning": "warn", "critical": "alert", "paused3": "ok", "stale3": "stale", "offline3": "stale",
             "rate_limited3": "stale", "loading": "stale"}
    for state, tone in cases.items():
        critical = state == "critical"
        allowed = {pal["bg"], pal[tone], unlit(pal[tone]), pal["alert"] if critical else case.STEEL_LIT}
        for size in TRAY_SIZES:
            seen = {pixel[:3] for pixel in icon(state, size, variant).getdata() if pixel[3]}
            assert seen <= allowed, (state, size, seen - allowed)
            assert pal["bg"] in seen and (pal["alert"] if critical else case.STEEL_LIT) in seen, (state, size)


# ── The options on the strip (3.10) ──────────────────────────────────────────

# The approved places at 100 % (DESIGN_NOTES.md 10.1): the screen's box at each height, from the strip's top left corner.
SCREEN = {48: (9, 11, 285, 37), 40: (9, 7, 285, 33), 36: (9, 6, 285, 30), 32: (7, 5, 248, 26), 30: (7, 5, 248, 24)}
OPTION_STATES = ("normal3", "critical", "stale3", "offline", "guard_hold_session", "paused3", "loading")


@contextmanager
def contents() -> Iterator[list[tuple[bytes, float]]]:
    """What the strip lays over its screen (look._lay_contents), as it was drawn on its board, and the opacity it is laid at."""
    seen: list[tuple[bytes, float]] = []
    real = look._lay_contents

    def spy(image: Image.Image, drawn: Image.Image, frame: Any, names: Any, fade: float) -> None:
        seen.append((drawn.tobytes(), fade))
        real(image, drawn, frame, names, fade)

    look._lay_contents = spy  # type: ignore[assignment]
    try:
        yield seen
    finally:
        look._lay_contents = real  # type: ignore[assignment]


def _scan_rows(image: Image.Image, x: int, y0: int, y1: int) -> float:
    """How much the screen's brightness jumps from row to row down a column: the scan lines (6)."""
    column = [sum(image.getpixel((x, y))[:3]) for y in range(y0, y1)]
    return sum(abs(a - 2 * b + c) for a, b, c in zip(column, column[1:], column[2:])) / len(column)


@pytest.mark.parametrize("scale", (1.0, 2.0))
@pytest.mark.parametrize("bar", (48, 30))
def test_text_fx_off_takes_the_strips_grain_and_scan_lines_and_nothing_else(bar: int, scale: float) -> None:
    """3.10, as on the widget: off, the screen loses its grain and scan lines (recipe T1: the fade at its edges stays), and not a
    px outside the screen changes (the metal, the lamp); what the screen shows is the same board laid at the same fade. In
    every state, on both sizes of the strip."""
    k = int(scale)
    x0, y0, x1, y1 = (value * k for value in SCREEN[bar])
    for state in OPTION_STATES:
        with contents() as on_board:
            on = bar_of(state, bar, scale)
        with contents() as off_board:
            off = bar_of(state, bar, scale, text_fx=False)
        assert on_board == off_board, state
        moved = ImageChops.difference(on, off).convert("RGB").getbbox()
        assert moved is not None and moved[0] >= x0 and moved[2] <= x1, (state, moved)
        lower = 1 if bar < 36 and k == 2 else 0          # 10.2: at 200 % the 27 and 25 px plates stand half a px lower
        assert moved[1] >= y0 and moved[3] <= y1 + lower, (state, moved)
    paused = bar_of("paused3", bar, scale), bar_of("paused3", bar, scale, text_fx=False)       # the slot is empty: bare screen
    middle = (231 + 24 if bar >= 36 else 195 + 24) * k
    rows = (SCREEN[bar][1] + 2) * k, (SCREEN[bar][3] - 2) * k
    assert _scan_rows(paused[0], middle, *rows) > 10 * _scan_rows(paused[1], middle, *rows)


@pytest.mark.parametrize("scale", (1.0, 2.0))
@pytest.mark.parametrize("bar", (48, 30))
def test_transparent_bg_takes_the_strips_metal_and_leaves_a_lip_a_housing_and_the_screen(bar: int, scale: float) -> None:
    """3.10 on the strip: the metal goes; the screen keeps a 3 px bezel lip round it, the lamp a bezel housing 2 px round its hole
    (10.1's places); the screen itself, what it shows, every word and the size stay. reduce_motion changes nothing at all."""
    k = int(scale)
    x0, y0, x1, y1 = SCREEN[bar]
    hole_x = LAMP_HOLE[bar][0]
    middle = (y0 + y1) // 2 * k
    for state in OPTION_STATES:
        solid = bar_of(state, bar, scale)
        with spied() as seen_solid, contents() as board_solid:
            bar_of(state, bar, scale)
        with spied() as seen_clear, contents() as board_clear:
            clear = bar_of(state, bar, scale, transparent_bg=True)
        assert clear.size == solid.size and seen_clear["text"] == seen_solid["text"] and board_clear == board_solid, state
        bezel = rgb("bezel")
        assert solid.getpixel((2 * k, middle))[3] == 255 and clear.getpixel((2 * k, middle))[3] == 0, state      # the metal
        for x in (x0 - 1, x0 - 3, x1, x1 + 2, hole_x - 1):                         # the lip at each end; the housing
            assert clear.getpixel((x * k, middle)) == (*bezel, 255), (state, x)
        for x in (x0 - 4, x1 + 3, hole_x - 3):                                     # past them, the desktop
            assert clear.getpixel((x * k, middle))[3] == 0, (state, x)
        inside = ((x0 + 6) * k, (y0 + 1) * k, (x1 - 6) * k, (y1 - 1) * k)          # the screen, its rounded corners aside
        assert clear.crop(inside).tobytes() == solid.crop(inside).tobytes(), state
        assert bar_of(state, bar, scale, reduce_motion=True).tobytes() == solid.tobytes(), state


# ── The tray on a dark and a light taskbar (11) ───────────────────────────────

DARK_BAR, LIGHT_BAR = "#202020", "#f3f3f3"


def _hexed(rgb_: tuple[int, ...]) -> str:
    return "#%02x%02x%02x" % tuple(rgb_[:3])


def _ratio(a: tuple[int, ...], b: tuple[int, ...] | str) -> float:
    return colour.contrast_ratio(_hexed(a), b if isinstance(b, str) else _hexed(b))


def test_the_tray_reads_on_both_taskbars() -> None:
    """11: the icon carries its own plate. Its 1 px rim is the strip's steel, 4.66:1 on a dark taskbar and 3.15:1 on a light one,
    or alert for a critical reading, 12.86:1 on a dark one; on a light one (1.14:1) the dark plate inside it outlines the icon,
    17.95:1 or more. So every icon, in every colour, state and size, has its rim and that plate px just inside it on each side.
    Over the five colours and ok, warn, alert and stale the lit bolt stands 3.67 to 5.15:1 off its unlit part, the unlit part
    2.08 to 3.21:1 off the plate (an empty bolt still shows), the pause bars 7.62 to 16.09:1 on the plate and the hourglass 13.01
    to 13.32:1: the section's own figures, to the hundredth."""
    steel = case.STEEL_LIT
    assert (round(_ratio(steel, DARK_BAR), 2), round(_ratio(steel, LIGHT_BAR), 2)) == (4.66, 3.15)
    lit, unlit, bars, glass, alert, plate = [], [], [], [], [], []
    held = replace(model("paused3"), rows=[replace(model("paused3").rows[0], percent=93.0, severity="critical"),
                                            *model("paused3").rows[1:]])
    for variant in VARIANTS:
        pal = {name: rgb(name, variant) for name in ("bg", "ok", "warn", "alert", "stale")}
        alert.append(_ratio(pal["alert"], DARK_BAR))
        plate.append(_ratio(pal["bg"], LIGHT_BAR))
        for tone in ("ok", "warn", "alert", "stale"):
            mixed = tuple(round(a * 0.4 + b * 0.6) for a, b in zip(pal[tone], pal["bg"]))      # 40 % over bg, as CSS color-mix
            lit.append(_ratio(pal[tone], mixed))
            unlit.append(_ratio(mixed, pal["bg"]))
        bars += [_ratio(pal[tone], pal["bg"]) for tone in ("ok", "warn", "alert")]
        glass.append(_ratio(pal["stale"], pal["bg"]))
        for shown in ("normal3", "warning", "critical", "paused3", held, "stale3", "offline3", "rate_limited3", "loading"):
            critical = shown in ("critical", held)
            rim = pal["alert"] if critical else steel
            for size in TRAY_SIZES:
                image = icon(shown, size, variant)
                half = size // 2
                for line in ([image.getpixel((x, half)) for x in range(size)], [image.getpixel((half, y)) for y in range(size)]):
                    for side in (line, line[::-1]):
                        first = next(index for index, pixel in enumerate(side) if pixel[3])
                        assert side[first][:3] == rim and side[first + 1][:3] == pal["bg"], (variant, shown, size)
    assert round(min(alert), 2) == 12.86 and round(min(plate), 2) == 17.95
    assert (round(min(lit), 2), round(max(lit), 2), round(min(unlit), 2), round(max(unlit), 2)) == (3.67, 5.15, 2.08, 3.21)
    assert (round(min(bars), 2), round(max(bars), 2), round(min(glass), 2), round(max(glass), 2)) == (7.62, 16.09, 13.01, 13.32)


# ── Speed ─────────────────────────────────────────────────────────────────────

def _readings() -> list[Any]:
    """normal3 with five session readings: a strip and an icon whose numbers changed."""
    base = model("normal3")
    return [replace(base, rows=[replace(base.rows[0], percent=float(p)), *base.rows[1:]]) for p in (38, 41, 47, 52, 58)]


def test_a_strip_and_a_tray_icon_are_drawn_fast_enough() -> None:
    """Loose. On the target machine (2026-12-22, the median of warm draws) the strip takes 0.8 ms at 100 % and 1.4 at 200 %, its
    first draw at a scale (its own plate and the screen's texture) under 0.09 s; the tray icon 0.5 ms at 16 px, 1.8 at 32 px (the
    tray at 200 %) and about 7 at 64 px, the largest the tests ask for."""
    shown = _readings()
    start = time.perf_counter()
    bar_of(shown[0], 52, 1.75)
    assert time.perf_counter() - start < 0.2
    for draw, bound in ((lambda each: bar_of(each, 48, 1.5), 0.02), (lambda each: icon(each, 32), 0.015),
                        (lambda each: icon(each, 64), 0.05)):
        took = []
        for each in (*shown, *shown):
            start = time.perf_counter()
            draw(each)
            took.append(time.perf_counter() - start)
        assert statistics.median(took) < bound, (bound, took)

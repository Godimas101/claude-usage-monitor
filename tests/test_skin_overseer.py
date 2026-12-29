"""Overseer's own skin (#77): the floating widget and the hover card in the weathered case, by
design/mockups/overseer/DESIGN_NOTES.md. The shared suites draw it too, as they find it in SKIN_CLASSES; here is what only
Overseer has: its sizes, the case and its parts, the screens' texture, the lamp, the trefoil, the fade of what is not live, the
options, its words and its draw time. Its strip, tray icon, the strip's pointer response and the alive mark (#78) are held in
tests/test_skin_overseer_strip.py, and what gives way in a long language in tests/test_skin_overseer_fit.py.

What every surface shares (#79) is held here, as Starbase's suite holds it for its looks: real alpha in every state at every
scale, the same picture for the same ask (in this process and in a fresh one), every flat colour the variant's own, every word
4.5:1 on what it is drawn on, a severity told by its shape when the three colours are one, and the screen texture as the design's
seeded recipe."""
from __future__ import annotations

import ast
import functools
import hashlib
import importlib
import importlib.util
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageFilter, ImageMath

from usage_monitor import i18n
from usage_monitor.render import dump
from usage_monitor.render.model import (
    LAMP_LOADING,
    LAMP_OFFLINE,
    LAMP_STALE,
    NO_INSETS,
    SURFACE_FLOATING,
    SURFACE_TOOLTIP,
    HoverPlay,
    format_resets,
)
from usage_monitor.render.skins import RenderOptions, get_skin
from usage_monitor.render.skins import overseer as overseer_skin
from usage_monitor.render.skins.overseer import OverseerSkin, case, look, screen
from usage_monitor.render.skins.starbase.common import Board
from usage_monitor.themes import colour

REPO = Path(__file__).resolve().parent.parent
DESIGN = REPO / "design" / "mockups" / "overseer"
THEME = dump.load_theme_objects()["overseer"]
SKIN = get_skin("overseer")
VARIANTS = tuple(variant.id for variant in THEME.variants)
SCALES = (1.0, 2.0)
STATES = dump.DUMP_STATE_NAMES
SIZED = ("normal3", "warning", "critical", "guard_armed", "guard_hold_session", "guard_hold_weekly")   # three rows, no message
MESSAGES = {"stale": "SIGN-IN EXPIRED · USE CLAUDE CODE", "stale3": "SIGN-IN EXPIRED · USE CLAUDE CODE",
            "offline": "NO LINK · RETRYING", "offline3": "NO LINK · RETRYING",
            "no_credentials": "NO SIGN-IN · OPEN THE DASHBOARD"}
LINK = {"normal3": "LIVE", "stale3": "STALE", "offline3": "NO LINK", "paused3": "PAUSED", "rate_limited3": "WAIT",
        "no_credentials": "NO SIGN-IN", "loading": "READING"}


def model(state: str) -> Any:
    return dump.sample_model(state)


def widget(state: Any, variant: str = "pip", scale: float = 1.0, **options: Any) -> Image.Image:
    shown = model(state) if isinstance(state, str) else state
    return SKIN.render_floating(shown, THEME, THEME.variant(variant), scale, RenderOptions(**options))


def card(state: Any, variant: str = "pip", scale: float = 1.0) -> Image.Image:
    shown = model(state) if isinstance(state, str) else state
    return SKIN.render_tooltip(shown, THEME, THEME.variant(variant), scale)


def rgb(name: str, variant: str = "pip") -> tuple[int, int, int]:
    return look.palette_of(THEME, THEME.variant(variant)).__getattr__(name)[:3]


@contextmanager
def runs() -> Iterator[list[dict[str, Any]]]:
    """Every run of words a frame draws: its text, where, its type and colour."""
    seen: list[dict[str, Any]] = []
    real = Board.text

    def spy(self: Any, text: str, x: float, baseline: float, type_: Any, color: Any, align: str = "left") -> float:
        seen.append({"text": text, "x": x, "baseline": baseline, "type": type_, "color": color[:3], "align": align})
        return real(self, text, x, baseline, type_, color, align)

    Board.text = spy  # type: ignore[method-assign]
    try:
        yield seen
    finally:
        Board.text = real  # type: ignore[method-assign]


def words(draw: Any) -> list[str]:
    with runs() as seen:
        draw()
    return [run["text"] for run in seen]


def clock_after(later: timedelta) -> str:
    """The sample's moment ``later`` worded by the app's own formatter, as a row's reset and the guard's resume word it, in the
    widget's capitals: in this machine's time zone, as the skin draws it ("6:26 PM" at UTC-4, "10:26 PM" in UTC, a weekday too
    if the zone puts it on another day). A test that wrote the clock out would pass only in the zone it was written in (#156)."""
    return format_resets(dump.SAMPLE_NOW + later, dump.SAMPLE_NOW).upper()


def widget_height(rows: int, message: bool) -> int:
    return 126 + 45 * rows + (20 if message else 0)


ALL_SCALES = (1.0, 1.25, 1.5, 1.75, 2.0)        # every display scale Windows offers up to 200 %


def strip_of(state: Any, variant: str = "pip", bar: int = 48, scale: float = 1.0, **options: Any) -> Image.Image:
    shown = model(state) if isinstance(state, str) else state
    return SKIN.render_taskbar(shown, THEME, THEME.variant(variant), round(bar * scale), scale, RenderOptions(**options))


def surfaces(shown: Any, variant: str = "pip", scale: float = 1.0, **options: Any) -> dict[str, Callable[[], Image.Image]]:
    """Each desktop surface's draw, by name: the widget, the hover card (it takes no options) and the strip on a taskbar 48, 32
    and 30 px tall."""
    found: dict[str, Callable[[], Image.Image]] = {"widget": lambda: widget(shown, variant, scale, **options)}
    if not options:
        found["card"] = lambda: card(shown, variant, scale)
    return found | {f"strip{bar}": functools.partial(strip_of, shown, variant, bar, scale, **options) for bar in (48, 32, 30)}


# ── Sizes ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("variant", VARIANTS)
def test_every_state_is_the_widget_and_the_card_of_the_recipe(variant: str, scale: float) -> None:
    """300 x (126 + 45 per row) and a message 20 more (2, 8); the card 100 + 59 per row, the message as the widget, the guard's
    block 4 + 14 a line (9). floating_size says the same, in every variant."""
    for state in STATES:
        shown = model(state)
        rows, message = len(shown.rows), state in MESSAGES
        height = widget_height(rows, message)
        image = widget(shown, variant, scale)
        assert image.size == (round(300 * scale), round(height * scale)), state
        assert SKIN.floating_size(THEME, shown, scale, THEME.variant(variant)) == image.size, state
        guard = {"guard_armed": 18, "guard_hold_session": 32, "guard_hold_weekly": 32}.get(state, 0)
        expected = 100 + 59 * rows + (20 if message else 0) + guard
        assert card(shown, variant, scale).size == (round(300 * scale), round(expected * scale)), state


def test_two_three_and_four_rows() -> None:
    """216, 261 and 306 px: the frame's floor (188) holds even two rows."""
    four = replace(model("critical"), rows=[*model("critical").rows, replace(model("critical").rows[1], key="scoped:x")])
    assert widget("normal2").height == 216 and widget("normal3").height == 261 and widget(four).height == 306


def test_no_severity_and_no_guard_changes_a_size() -> None:
    """A window that grew when a limit turned critical, or the guard held, would jump on the desktop (2)."""
    for scale in (1.0, 1.25, 1.5, 2.0):
        assert len({widget(state, scale=scale).size for state in SIZED}) == 1, scale


@pytest.mark.parametrize("scale", (1.0, 1.25, 1.5, 2.0))
def test_the_insets_are_the_drawn_margin(scale: float) -> None:
    """No clear margin: the case is the frame's outline, edge to edge, on the widget and the card alike."""
    for surface, image in ((SURFACE_FLOATING, widget("normal3", scale=scale)), (SURFACE_TOOLTIP, card("normal3", scale=scale))):
        box = image.getchannel("A").getbbox()
        margin = (box[0], box[1], image.width - box[2], image.height - box[3])
        said = SKIN.content_insets(surface, THEME, model("normal3"), scale)
        assert said == NO_INSETS and all(abs(a - b) <= 1 for a, b in zip(said, margin)), (surface, margin)


# ── The case ──────────────────────────────────────────────────────────────────

def _design_frame() -> Any:
    """The approved frame.py, imported from the design folder without leaving bytecode there."""
    path = DESIGN / "frame" / "desktop" / "frame.py"
    spec = importlib.util.spec_from_file_location("overseer_design_frame", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.modules[spec.name] = module             # its dataclasses look their module up there
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def test_the_parts_are_the_approved_frames_byte_for_byte() -> None:
    """Every part the skin ships is the design's own file, with its licence and sources beside them."""
    shipped = case.parts_dir()
    pictures = sorted(shipped.glob("*.webp"))
    assert len(pictures) == 26
    for path in pictures:
        source = next(folder / path.name for folder in (DESIGN / "frame" / "parts", DESIGN / "frame" / "desktop" / "parts")
                      if (folder / path.name).is_file())
        assert path.read_bytes() == source.read_bytes(), path.name
    assert (shipped / "SOURCES.json").read_bytes() == (DESIGN / "frame" / "SOURCES.json").read_bytes()
    assert "CC0" in (shipped / "LICENSE-TEXTURES.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("scale", (1.0, 1.25, 1.5, 2.0))
def test_the_case_is_the_approved_frame_pixel_for_pixel(scale: float) -> None:
    """case.py is frame.py ported: the same metal, the same holes, at every scale."""
    frame = _design_frame()
    for height in (216, 261, 281):
        mine, theirs = case.widget_frame(300, height, scale), frame.widget_frame(300, height, scale)
        assert mine.image.tobytes() == theirs.image.tobytes(), height
        assert {name: box.xy for name, box in mine.screens.items()} == {name: box.xy for name, box in theirs.screens.items()}
        assert (mine.lamp.xy, mine.label.xy) == (theirs.lamp.xy, theirs.label.xy)
    for height in (238, 277, 309):
        mine, theirs = case.hover_frame(300, height, scale), frame.hover_frame(300, height, scale)
        assert mine.image.tobytes() == theirs.image.tobytes() and mine.lamp.xy == theirs.lamp.xy, height
    assert case.strip_frame(308, 48, scale).image.tobytes() == frame.strip_frame(308, 48, scale).image.tobytes()


def test_the_metal_is_the_same_in_every_variant() -> None:
    """Only the screens change colour: where the metal is whole, the five are alike to the pixel (the label and the lamp aside)."""
    images = [widget("normal3", variant) for variant in VARIANTS]
    frame = case.widget_frame(300, 261, 1.0)
    metal = frame.image.getchannel("A").point(lambda v: 255 if v == 255 else 0)
    hole = frame.lamp
    metal.paste(0, (hole.x0 - 2, hole.y0 - 2, hole.x1 + 2, hole.y1 + 2))
    metal.paste(0, (0, 0, 120, 45))                 # the printed label
    for image in images[1:]:
        assert ImageChops.multiply(ImageChops.difference(images[0], image).convert("L"), metal).getbbox() is None


def test_the_cases_two_shared_greys_are_the_chrome_tokens() -> None:
    """The case keeps the approved builder's own greys (frame.py, line for line); the two the skin also draws with, a rim's dark
    inside and the printed ink, are the theme's chrome tokens, so they cannot drift apart."""
    for variant in VARIANTS:
        pal = look.palette_of(THEME, THEME.variant(variant))
        assert (case.INSIDE, case.INK) == (pal.inside[:3], pal.print[:3]), variant


# ── The screens ───────────────────────────────────────────────────────────────

def test_the_texture_is_seeded_and_cached() -> None:
    """The same screen on every run, drawn once per size, pitch and colour."""
    plateau = (24, 68, 22, 255)
    one = screen.screen(282, 181, 19.9, 3.0, plateau)
    assert screen.screen(282, 181, 19.9, 3.0, plateau) is one
    screen.screen.cache_clear()
    again = screen.screen(282, 181, 19.9, 3.0, plateau)
    assert again is not one and again.tobytes() == one.tobytes()


def _scan_rows(image: Image.Image, x: int, y0: int, y1: int) -> float:
    """How much the screen's brightness jumps from row to row down an empty column: the scan lines."""
    column = [sum(image.getpixel((x, y))[:3]) for y in range(y0, y1)]
    return sum(abs(a - 2 * b + c) for a, b, c in zip(column, column[1:], column[2:])) / len(column)


def test_text_fx_takes_the_grain_and_the_scan_lines_away_and_nothing_else() -> None:
    """Off, the screens lose their grain and scan lines; the fade stays, and not a pixel of the metal changes (3.10)."""
    on, off = widget("normal3"), widget("normal3", text_fx=False)
    assert _scan_rows(on, 150, 60, 88) > 4 * _scan_rows(off, 150, 60, 88)
    frame = case.widget_frame(300, 261, 1.0)
    metal = frame.image.getchannel("A").point(lambda v: 255 if v == 255 else 0)
    assert ImageChops.multiply(ImageChops.difference(on, off).convert("L"), metal).getbbox() is None
    assert on.getpixel((150, 57))[1] < on.getpixel((150, 120))[1] and off.getpixel((150, 57))[1] < off.getpixel((150, 120))[1]


def test_transparent_bg_keeps_the_screens_in_a_lip_the_lamp_in_a_housing_and_the_label_on_a_backing() -> None:
    """The metal goes; each screen keeps a 3 px bezel lip, the lamp a dark housing 2 px round its hole, the label a bezel backing
    (3.10). The colours, bars and plates stay. The hover card ignores the option."""
    clear, solid = widget("normal3", transparent_bg=True), widget("normal3")
    bezel = rgb("bezel")
    assert solid.getpixel((3, 130))[3] == 255 and clear.getpixel((3, 130))[3] == 0          # the metal
    assert clear.getpixel((8, 130))[:3] == bezel and clear.getpixel((8, 130))[3] == 255      # the main screen's lip
    assert clear.getpixel((174, 8))[:3] == bezel                                             # the PEAK screen's lip
    assert clear.getpixel((150, 261 - 13 - 5))[:3] == bezel                                  # the lamp's housing
    assert clear.getpixel((6, 26))[:3] == bezel and clear.getpixel((150, 26))[3] == 0        # the label's backing
    assert clear.getpixel((100, 150)) == solid.getpixel((100, 150))                          # the screen itself
    assert card("normal3").tobytes() == SKIN.render_tooltip(model("normal3"), THEME, THEME.variant("pip"), 1.0).tobytes()


def test_reduce_motion_changes_no_frame() -> None:
    """Nothing in these figures moves: the widget's PEAK needle jumps to a new reading (Chris, #127); the needle's 240 ms turn
    and its rise are the dashboard's (#127)."""
    for state in ("normal3", "critical", "paused3"):
        assert widget(state).tobytes() == widget(state, reduce_motion=True).tobytes()


# ── Severity and the trefoil (3.6) ────────────────────────────────────────────

def _polygons(draw: Any) -> list[tuple[int, tuple[int, ...]]]:
    """(how many shapes, the colour) of every Board.polygons call a frame makes."""
    seen: list[tuple[int, tuple[int, ...]]] = []
    real = Board.polygons

    def spy(self: Any, shapes: Any, color: Any) -> None:
        seen.append((len(shapes), tuple(color)))
        return real(self, shapes, color)

    Board.polygons = spy  # type: ignore[method-assign]
    try:
        draw()
    finally:
        Board.polygons = real  # type: ignore[method-assign]
    return seen


def _trefoils(state: Any, variant: str = "pip", surface: str = "widget") -> tuple[int, int]:
    """(the trefoils on plates, in the plates' ink; every other trefoil, in any colour) a widget or a hover card draws. The
    trefoil is the one shape a surface draws as four (its disc and its three blades)."""
    ink = tuple(look.palette_of(THEME, THEME.variant(variant)).plate_ink)
    drawn = _polygons(lambda: widget(state, variant) if surface == "widget" else card(state, variant))
    trefoils = [color for count, color in drawn if count == 4]
    on_plates = sum(1 for color in trefoils if color == ink)
    return on_plates, len(trefoils) - on_plates


@pytest.mark.parametrize("variant", VARIANTS)
def test_the_trefoil_means_critical_and_nothing_else(variant: str) -> None:
    """It stands on a critical or a cap plate and nowhere else: never in warning, and never on the PEAK gauge's face, in any
    state or model the kit's rules are asked on (Chris, 2026-12-23, #131: the gauge's faint one came off; the plates and the
    lamp say critical). The widget's plate and the hover card's keep theirs, paused too."""
    assert _trefoils("critical", variant) == (1, 0)
    assert _trefoils("guard_hold_session", variant) == (1, 0)
    assert _trefoils("warning", variant) == (0, 0)
    assert _trefoils("critical", variant, "card") == _trefoils("guard_hold_session", variant, "card") == (1, 0)
    swept = _swept(_kit())
    assert _trefoils(swept["paused_critical"], variant) == _trefoils(swept["paused_critical"], variant, "card") == (1, 0)
    for name, shown in swept.items():
        for surface in ("widget", "card"):
            assert _trefoils(shown, variant, surface)[1] == 0, (name, surface)


def test_the_kits_figures_lay_no_trefoil_on_a_gauge_either() -> None:
    """#131 (Chris, 2026-12-24: the kit follows the app): the approved figures (design/mockups/overseer/kit.py) draw the trefoil
    on plates alone, as the skin does. The widget's PEAK gauge and the dashboard's three gauges carry none in any state or model
    the kit's rules are asked on, and a critical plate keeps its own (a plate's mark is kit.trefoil(10, "tref")). The two at the
    ends of the dashboard's tab row are the row's, not a reading's (#138): the first and the last thing in it, in every state."""
    kit = _kit()
    uses = lambda html: html.count('href="#ov-trefoil"')          # noqa: E731
    for name, shown in _swept(kit).items():
        for hover in (False, True):
            html = kit.widget(shown, hover=hover)
            assert uses(html) == html.count('<svg class="tref"'), (name, hover)
    assert uses(kit.widget(model("critical"))) == 1
    for kind in ("normal", "severity", "stale"):
        html = kit.overview("pip", kind)
        gauges = re.findall(r'<svg class="gauge".*?</svg>', html)
        assert len(gauges) == 3 and not [gauge for gauge in gauges if "ov-trefoil" in gauge], kind
        critical = sum(card[-1] == "critical" for card in kit.samples.LIMIT_CARDS[kind])
        nav = re.search(r'<nav class="d-nav">(.*?)</nav>', html)
        assert nav and nav[1].startswith(kit.trefoil(14, "ico") + "<a ") and nav[1].endswith("</a>" + kit.trefoil(14, "ico")), kind
        assert html.count('<svg class="tref"') == critical and uses(html) == critical + 2, kind
    assert sum(card[-1] == "critical" for card in kit.samples.LIMIT_CARDS["severity"]) == 1


def test_a_severity_is_a_colour_a_word_and_a_shape() -> None:
    """WARNING on a warn plate with a triangle, CRITICAL on an alert plate with the trefoil; the bar's fill in the same colour,
    the critical one 12 px in a double border; the label's plate in it on the highest row."""
    warn, alert, ink = rgb("warn"), rgb("alert"), rgb("plate_ink")
    with runs() as seen:
        image = widget("warning")
    word = next(run for run in seen if run["text"] == "WARNING")
    assert word["color"] == ink and image.getpixel((19, 59 + 17))[:3] == warn
    assert any(count == 1 for count, color in _polygons(lambda: widget("warning")) if color[:3] == ink)      # the triangle
    image = widget("critical")
    assert image.getpixel((18, 59 + 31))[:3] == alert and image.getpixel((17, 59 + 32))[:3] == rgb("track")    # the double border
    assert image.getpixel((14, 59 + 8))[:3] == alert                                                          # the label's plate
    assert image.getpixel((60, 59 + 37))[:3] == alert                                                         # the fill


def _roles(pixels: list[tuple[int, ...]], start: int, names: dict[tuple[int, int, int], str]) -> list[tuple[str, int, int]]:
    """The runs of the named colours along a line of pixels, from ``start``: (name, first, past the last)."""
    found: list[tuple[str, int, int]] = []
    for at, pixel in enumerate(pixels, start):
        name = names.get(pixel[:3])
        if name and found and found[-1][0] == name and found[-1][2] == at:
            found[-1] = (name, found[-1][1], at + 1)
        elif name:
            found.append((name, at, at + 1))
    return found


# A critical bar of the widget and the hover card (3.6, 8, 9): 12 px from the row's top + 31 (the card's + 45), in a 3 px double
# border, 1 px line, 1 px gap, 1 px line; so 6 px inside it. Down a column through its empty end and through its fill, from the
# row's top: alert and track as the recipe stacks them.
CRITICAL_EMPTY = [("alert", 0, 1), ("track", 1, 2), ("alert", 2, 3), ("track", 3, 9), ("alert", 9, 10), ("track", 10, 11),
                  ("alert", 11, 12)]
CRITICAL_FILLED = [("alert", 0, 1), ("track", 1, 2), ("alert", 2, 10), ("track", 10, 11), ("alert", 11, 12)]


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("surface", ("widget", "card"))
def test_a_critical_bar_is_twelve_px_in_a_double_border_on_the_widget_and_the_card(surface: str, scale: float) -> None:
    """3.6: the critical bar is 12 px, a 3 px double border in alert, where a normal one is 10 px in a 1 px border; its row keeps
    its 45 px (59 on the card), the bar taking the 2 px from the room under it (2). 8 and 9: from the row's top + 31 on the widget,
    + 45 on the hover card, 59 and 33 px down: the session's row of the critical sample (93 %), at 1x and 2x on whole px."""
    k = int(scale)
    image = widget("critical", scale=scale) if surface == "widget" else card("critical", scale=scale)
    top = (59 + 31 if surface == "widget" else 33 + 45) * k
    names = {rgb("alert"): "alert", rgb("track"): "track"}
    window = range(top - k, top + 14 * k)                    # from the row under the plate to the room under the bar

    def clear_of_ticks(xs: range) -> int:
        """The first column of ``xs`` that no pace or cap tick crosses."""
        return next(x for x in xs if all(image.getpixel((x, y))[:3] not in (rgb("text_bright"), rgb("plate_ink")) for y in window))
    empty, filled = clear_of_ticks(range(270 * k, 283 * k)), clear_of_ticks(range(40 * k, 200 * k))
    for x, want in ((empty, CRITICAL_EMPTY), (filled, CRITICAL_FILLED)):
        column = [image.getpixel((x, y)) for y in window]
        assert _roles(column, window.start, names) == [(name, top + a * k, top + b * k) for name, a, b in want], (x, column)
    normal = widget("normal3", scale=scale) if surface == "widget" else card("normal3", scale=scale)
    column = [normal.getpixel((30 * k, y)) for y in window]                      # 13 %: filled to x 51
    assert _roles(column, window.start, {rgb("border"): "border", rgb("accent"): "fill"}) == [
        ("border", top, top + k), ("fill", top + k, top + 9 * k), ("border", top + 9 * k, top + 10 * k)]


# ── The lamp (3.7, 3.8) ───────────────────────────────────────────────────────

def _lamp(image: Image.Image, top: bool = False) -> tuple[int, int, int]:
    """The lamp's middle: in the widget's foot, or on the hover card's rail."""
    x, y = (266, 13) if top else (148, image.height - 14)
    return image.getpixel((x, y))[:3]


@pytest.mark.parametrize("variant", VARIANTS)
def test_every_lamp_lights_in_its_readings_plate_colour(variant: str) -> None:
    """ok with no plate, warn with WARNING, alert with CRITICAL or a cap: the widget's and the hover card's alike (kit.plate_of,
    lamp_tone). Paused keeps its colours; a lamp that is not live keeps its stale look."""
    for state, tone in (("normal3", "ok"), ("warning", "warn"), ("critical", "alert"), ("paused3", "ok"), ("guard_armed", "ok")):
        assert _lamp(widget(state, variant)) == rgb(tone, variant), state
        assert _lamp(card(state, variant), top=True) == rgb(tone, variant), state
    grey = rgb("stale", variant)
    for state in ("stale3", "offline3", "no_credentials", "loading"):
        lit = widget(state, variant)
        middle, ring = lit.getpixel((149, lit.height - 14))[:3], lit.getpixel((147, lit.height - 14))[:3]
        assert max(middle) < 60 and all(abs(a - b) <= 16 for a, b in zip(ring, grey)), (state, middle, ring)


@pytest.mark.parametrize("variant", VARIANTS)
def test_a_hold_dims_a_live_lamp_to_half_and_leaves_an_old_one_as_it_is(variant: str) -> None:
    """The guard's hold keeps the lamp's colour (alert: a held row is critical) at half its opacity; no bar on the metal. With
    the link down the band still says HOLD and the lamp keeps its stale look."""
    held = widget("guard_hold_session", variant)
    full = rgb("alert", variant)
    middle = _lamp(held)
    assert middle != full and all(abs(a - (b + c) / 2) <= 12 for a, b, c in zip(middle, full, (18, 16, 14))), middle
    old = replace(model("stale3"), guard=model("guard_hold_session").guard)
    assert _lamp(widget(old, variant)) == _lamp(widget("stale3", variant))
    assert "HOLD 2H 14M" in words(lambda: widget(old, variant))


def _lamp_light(image: Image.Image, frame: case.Frame, grey: tuple[int, int, int]) -> list[list[float]]:
    """How much of each px of the lamp's hole the lamp lights: 0 the bare hole, 1 the stale grey (the green channel)."""
    black = Image.new("RGBA", image.size, (0, 0, 0, 255))
    drawn, bare = Image.alpha_composite(black, image), Image.alpha_composite(black, frame.image)
    hole = frame.lamp
    return [[(drawn.getpixel((x, y))[1] - bare.getpixel((x, y))[1]) / (grey[1] - bare.getpixel((x, y))[1])
             for x in range(hole.x0, hole.x1)] for y in range(hole.y0, hole.y1)]


@pytest.mark.parametrize("scale", (1.0, 1.25, 1.5, 2.0))
def test_a_lamp_that_is_not_live_is_the_approved_ring_and_bar_on_whole_device_px(scale: float) -> None:
    """The approved figures (Chromium) draw the recipe's 1.5 px ring at 1 px, a border's width floored: 1 device px at 100 %, 2 at
    200 %; and the offline bar snapped to (2, 4)..(7, 6) of the 8 px hole: 2 solid rows at 100 %, 4 at 200 %. The skin sets the
    ring on the device's grid as every hairline (1, 1, 2 and 2 device px at 100, 125, 150 and 200 %) and the bar's edges on whole
    device px: stale, no sign-in, loading and offline alike, on the widget and the hover card."""
    grey = rgb("stale")
    k, ring = scale, max(1, math.floor(scale + 0.5))
    edge = lambda value: math.floor(value * k + 0.5)                                    # noqa: E731
    for state in ("stale3", "no_credentials", "loading", "offline3"):
        shown = model(state)
        for image, frame in ((widget(shown, scale=scale), case.widget_frame(300, round(widget(shown).height), scale)),
                             (card(shown, scale=scale), case.hover_frame(300, round(card(shown).height), scale))):
            light = _lamp_light(image, frame, grey)
            side = len(light)
            outer = side / 2 - k                                        # lit 1 px inside the hole
            if shown.lamp != LAMP_OFFLINE:
                assert shown.lamp in (LAMP_STALE, LAMP_LOADING)
                ink = sum(map(sum, light))
                assert abs(ink - math.pi * (outer ** 2 - (outer - ring) ** 2)) <= 1.5, (state, scale, ink)
                if scale in (1.0, 2.0):                                 # the hole's middle row crosses the ring once each side
                    middle = light[side // 2]
                    assert sum(value >= 0.5 for value in middle[:side // 2]) == ring, (state, scale, middle)
            else:
                x0, y0, x1, y1 = (edge(value) for value in look.LAMP_BAR)
                assert all(light[y][x] >= 0.97 for y in range(y0, y1) for x in range(x0, x1)), (scale, light)
                for y in (y0 - 1, y1):                                  # the rows just over and under it are the ring's alone
                    assert not all(light[y][x] >= 0.97 for x in range(x0 + 1, x1 - 1)), (scale, y)
    assert (edge(look.LAMP_BAR[3]) - edge(look.LAMP_BAR[1])) == (2 if scale == 1.0 else 4 if scale == 2.0 else 3)


def test_the_lamps_shapes_tell_the_links_apart() -> None:
    """live a disc, paused a disc with a gap, stale a ring, offline a ring with a bar, limited half lit."""
    shapes = {state: widget(state).crop((146, 261 - 17, 154, 261 - 9)).tobytes() for state in
              ("normal3", "paused3", "stale3", "offline3", "rate_limited3")}
    assert len(set(shapes.values())) == 5


# ── Not live (3.4, 3.7) ───────────────────────────────────────────────────────

def test_not_live_turns_every_screen_grey_keeps_the_reading_and_fades_it() -> None:
    """The last reading stays, in the stale grey, laid at 0.75 over the grey screen; paused keeps its colours and does not fade."""
    stale, accent = rgb("stale"), rgb("accent")
    with runs() as seen:
        old = widget("stale3")
    assert {"13", "2", "4"} <= {run["text"] for run in seen}
    plate = old.getpixel((14, 59 + 20 + 8))[:3]                         # the highest row's label plate, under the message
    assert plate != stale and all(0.7 * a <= b <= a for a, b in zip(stale, plate)), plate
    paused = widget("paused3")
    assert paused.getpixel((14, 59 + 8))[:3] == accent
    assert {run["color"] for run in seen if run["text"] in ("13", "STALE", "PEAK 13%")} == {stale}


@pytest.mark.parametrize(("state", "link"), sorted(LINK.items()))
def test_the_links_words_and_messages(state: str, link: str) -> None:
    """The theme's own words: STALE says to use Claude Code, the refused sign-in to run /login, no sign-in to open the dashboard."""
    drawn = words(lambda: widget(state))
    assert link in drawn
    message = MESSAGES.get(state)
    assert (message in drawn) if message else not any("·" in text for text in drawn)
    refused = replace(dump.sample_state("stale3"), signin_refused=403)
    from usage_monitor.render.model import build_model
    assert "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE" in words(lambda: widget(build_model(refused, dump.SAMPLE_NOW)))


# ── The thumb (7) ─────────────────────────────────────────────────────────────

def _thumb_and_words(draw: Any) -> tuple[tuple[float, float, float, float], list[dict[str, Any]]]:
    """The thumb's ink box a frame draws, in logical px (its two shapes, the cuff and the fist: no other mark has two), and every
    run of words."""
    shapes: list[Any] = []
    real = Board.polygons

    def spy(self: Any, found: Any, color: Any) -> None:
        if len(found) == 2:
            shapes.extend(found)
        return real(self, found, color)

    Board.polygons = spy  # type: ignore[method-assign]
    try:
        with runs() as seen:
            draw()
    finally:
        Board.polygons = real  # type: ignore[method-assign]
    assert shapes, "no thumb"
    xs, ys = [x for shape in shapes for x, _y in shape], [y for shape in shapes for _x, y in shape]
    return (min(xs), min(ys), max(xs), max(ys)), seen


def _words_end(seen: list[dict[str, Any]], key: str, word: str) -> float:
    """Where the wider of the LINK cell's key and word ends, the spacing after its last letter with it (as the browser lays it)."""
    ruler = Board(1, 1, 1.0, look.faces_of(THEME, THEME.variant("pip")))
    return max(run["x"] + ruler.width_of(run["text"], run["type"]) for run in seen if run["text"] in (key, word) and run["x"] == 23)


DIVIDER = 105            # the LINK cell's right edge: the band from 16, its 1 px line, the cell's 6 + 76 + 6 px


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("surface", ("widget", "card"))
def test_the_thumb_stands_in_the_middle_of_the_link_cells_empty_room(surface: str, scale: float) -> None:
    """Chris, 2026-12-21: the thumb stood on LIVE's line, along the bottom of the cell and 9 px from the word; it is centred in the
    room the words leave. Across, from the end of LINK (the wider word, 23 + 26.02 = 49.02) to the divider (105): middle 77.01,
    its box 69..85, its ink 70..84, 20.98 px from the word and 21 from the divider. Down, in the band's 31 px box: middle 15.5
    under its top, its box 8 under it on whole logical px, half up, as Chromium paints the approved figure at 1x and at 2x: its
    ink 9..23 under the band's top, 8 px under the band's inner line and 7 over the lower one. The same place in the widget and
    the hover card, at 1x and 2x, with edges on whole device px."""
    draw, foot, height = (widget, 27, 261) if surface == "widget" else (card, 11, 277)
    ok = rgb("ok")
    box, seen = _thumb_and_words(lambda: draw("normal3", scale=scale))
    image = draw("normal3", scale=scale)
    assert image.height == height * scale
    top = height - foot - 5 - 31                                                        # the band's box: top .. top + 31
    assert box == (70, top + 9, 84, top + 23)
    end = _words_end(seen, "LINK", "LIVE")
    assert end == pytest.approx(49.02, abs=0.01)
    middle, down = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    assert abs(middle - (end + DIVIDER) / 2) <= 0.5 and abs(down - (top + top + 31) / 2) <= 0.5
    assert box[0] - end >= look.THUMB_GAP and DIVIDER - box[2] >= look.THUMB_GAP
    assert abs((box[0] - end) - (DIVIDER - box[2])) < 0.5
    # its edges on whole device px: the cuff's left column and the fist's right one lit whole, the next columns not; the thumb's
    # tip in the first lit row, the cuff and the fist down to the last
    k = int(scale)
    lit = lambda x, y: image.getpixel((x, y))[:3] == ok                               # noqa: E731
    row = (top + 18) * k
    assert lit(70 * k, row) and not lit(70 * k - 1, row)
    assert lit(84 * k - 1, row) and not lit(84 * k, row)
    assert lit(77 * k, (top + 9) * k) and not lit(77 * k, (top + 9) * k - 1)
    assert lit(75 * k, (top + 23) * k - 1) and not lit(75 * k, (top + 23) * k)


# The thumb's ink across in each language's LINK cell: LIAISON (45.24), EN VIVO (42.70) and BAĞLANTI (54.65), the widest, which
# leaves 27.35 px to the divider, 6.67 px each side of the ink.
THUMB_INK_LEFT = {"en": 70, "fr": 80, "es": 78, "tr": 84}


@pytest.mark.parametrize("language", sorted(THUMB_INK_LEFT))
def test_every_language_keeps_the_thumb_in_the_middle_of_its_room(language: str) -> None:
    """The catalogs' words for LINK and LIVE all leave the thumb room with its 6 px each side (3.11), so it stands in every
    language, in the middle of the room the wider word leaves (within the half px of putting it on whole px)."""
    locale = i18n.Locale(setting="system", language=language, system="en", format=language, clock=24, offered=("en",))
    shown = model("normal3") if language == "en" else dump.sample_model("normal3", locale=locale)
    catalog = json.loads((REPO / "usage_monitor" / "webui" / "i18n" / f"{language}.json").read_text(encoding="utf-8"))
    box, seen = _thumb_and_words(lambda: widget(shown))
    end = _words_end(seen, catalog["widget.overseer.band.link"], catalog["widget.overseer.status.live"])
    assert box[0] == THUMB_INK_LEFT[language] and box[2] - box[0] == look.THUMB_INK
    assert abs((box[0] + box[2]) / 2 - (end + DIVIDER) / 2) <= 0.5
    assert min(box[0] - end, DIVIDER - box[2]) >= look.THUMB_GAP - 0.5


def test_the_thumb_goes_when_its_room_cannot_hold_it_with_its_gap() -> None:
    """3.11: the thumb needs its 14 px of ink and 6 px at each side, 26 px from the words' end to the divider, so the wider of
    LINK and LIVE may be 56 px in the band's cell (its room starts 6 px in, 82 px from the divider). Under that it goes; at it,
    it stands in the middle (the band from 198 to 229: its box 7.5 under the top, put on 8)."""
    assert look.thumb_at(DIVIDER - 26, DIVIDER, 198, 229) == (84, 206)
    assert look.thumb_at(DIVIDER - 25.99, DIVIDER, 198, 229) is None
    assert (look.THUMB_SIZE, look.THUMB_INK, look.THUMB_GAP) == (16, 14, 6)


# ── The guard (3.8) ───────────────────────────────────────────────────────────

def test_the_guard_in_the_band_and_on_the_rows() -> None:
    """Armed: GUARD and ARMED in PLAN's place. Holding: HOLD and the time left on an alert plate, the held row critical with
    its CAP plate and a cap tick; the hover card says which limit and when it resumes, GUARD HOLDING in alert."""
    armed = words(lambda: widget("guard_armed"))
    assert {"GUARD", "ARMED"} <= set(armed) and "PLAN" not in armed
    with runs() as seen:
        image = widget("guard_hold_session")
    texts = {run["text"]: run for run in seen}
    assert texts["HOLD 2H 14M"]["color"] == rgb("plate_ink") and texts["CAP 95%"]["color"] == rgb("plate_ink")
    assert image.getpixel((200, 261 - 63 + 20))[:3] == rgb("alert")                  # the HOLD plate
    with runs() as seen:
        card("guard_hold_session")
    lead = next(run for run in seen if run["text"] == "GUARD HOLDING")
    assert lead["color"] == rgb("alert")
    assert any(run["text"].startswith("SESSION 96% (CAP 95%).") for run in seen)
    resumes = f"RESUMES {clock_after(timedelta(hours=2, minutes=14))} (IN 2H 14M)."          # dump's guard_hold_session
    assert any(run["text"].startswith(resumes) for run in seen), (resumes, [run["text"] for run in seen])
    with runs() as seen:
        card("guard_armed")
    assert any(run["text"] == "SESSION 95% · WEEKLY 90%" for run in seen)


# What the hold's plate says in each language: the session's hold and the weekly one.
HOLDS = {"en": ("HOLD 2H 14M", "HOLD 2D 3H"), "fr": ("ATTENTE", "ATTENTE"), "es": ("ESPERA", "ESPERA 2D 3H"),
         "tr": ("MOLA", "MOLA 2G 3SA")}


@pytest.mark.parametrize("language", sorted(HOLDS))
def test_the_hold_plate_keeps_to_the_guard_cell_as_the_approved_band_lays_it_out(language: str) -> None:
    """overseer.css sets the plate 4 px into the GUARD cell's left padding (margin -4px, padding 0 4px) and the cell's content
    is 76 px (201 to 277): the approved figure lays HOLD 2H 14M out from x 197 to 274.1. So the plate holds 80 px, its words 72
    (DESIGN_NOTES.md 3.11's 79.7 is the same room, measured by Pillow; its 77.2, 95.5 and 89.8 are plates, padding and all). The
    letter-spacing goes, then the countdown, as the design drops it for French and Spanish; a countdown that fits stays."""
    locale = i18n.Locale(setting="system", language=language, system="en", format=language, clock=24, offered=("en",))
    alert, ink = rgb("alert"), rgb("plate_ink")
    for state, said in zip(("guard_hold_session", "guard_hold_weekly"), HOLDS[language]):
        shown = model(state) if language == "en" else dump.sample_model(state, locale=locale)
        with runs() as seen:
            image = widget(shown)
        held = [run for run in seen if run["color"] == ink and run["x"] == 201]
        assert [run["text"] for run in held] == [said], (state, held)
        width = Board(1, 1, 1.0, look.faces_of(THEME, THEME.variant("pip"))).width_of(said, held[0]["type"])
        assert width + 2 * look.HOLD_PAD <= look.HOLD_ROOM + 1e-6
        row = image.height - 27 - 5 - 31 + 16                                           # the plate's top row
        plate = [x for x in range(180, 300) if image.getpixel((x, row))[:3] == alert]
        assert plate[0] == 197 and plate[-1] < 277 and len(plate) == plate[-1] - 196, (state, plate[0], plate[-1])
    assert look.HOLD_ROOM == 80 and look.HOLD_PAD == 4


# ── The hover card (9) ────────────────────────────────────────────────────────

def test_the_card_has_the_exact_percent_the_reset_and_the_pace_on_every_row() -> None:
    drawn = words(lambda: card("normal3"))
    shown = model("normal3")
    for row in shown.rows:
        exact = f"{row.percent:.1f}".removesuffix(".0")
        assert exact in drawn
    assert sum(text.startswith("RST ") for text in drawn) == len(shown.rows)
    assert sum(" PTS, " in text for text in drawn) == len(shown.rows)
    assert "50% SHARE" in drawn and "PACE TICK: TIME ELAPSED" in drawn
    tenths = words(lambda: card(replace(shown, rows=[replace(shown.rows[0], percent=99.4), *shown.rows[1:]])))
    assert "99.4" in tenths


def test_the_card_ignores_the_options_and_has_no_pointer_response() -> None:
    image = card("normal3")
    assert SKIN.hover_frames(image, SURFACE_TOOLTIP, 1.0, RenderOptions()) is None


# ── The pointer, the strip and the tray ───────────────────────────────────────

def _mean(image: Image.Image, box: case.Box) -> float:
    return sum(sum(pixel[:3]) for pixel in image.crop(box.xy).getdata()) / (box.size[0] * box.size[1])


@pytest.mark.parametrize("clear", (False, True))
@pytest.mark.parametrize(("variant", "state"), (("boy", "normal3"), ("boy", "stale3"), ("pip", "normal3"), ("pip", "stale3")))
def test_the_screens_brighten_in_two_steps_and_the_metal_does_not(variant: str, state: str, clear: bool) -> None:
    """The style guide (7): while the pointer is on the widget its screens brighten, the main screen and PEAK, in two frames 60 ms
    apart (over 120 ms), the last held while the pointer stays and the first played on the way out; each plateau rises 10 % and
    its words one step. Not a px outside the screens changes: the metal, the lamp and the label stay. With the metal gone
    (transparent_bg) the screens still brighten, so the play is never a still frame."""
    opts = RenderOptions(transparent_bg=clear)
    base = widget(state, variant, 1.5, transparent_bg=clear)
    play = SKIN.hover_frames(base, SURFACE_FLOATING, 1.5, opts)
    assert isinstance(play, HoverPlay) and play.hold and play.delays_ms == (60, 0)
    assert play.leave == play.frames[:1] and play.leave_ms == 60
    frame = case.widget_frame(300, round(base.height / 1.5), 1.5)
    screens = Image.new("L", base.size, 255)
    for box in frame.screens.values():
        screens.paste(0, box.xy)
    before = {name: _mean(base, box) for name, box in frame.screens.items()}
    for step in play.frames:
        assert step.size == base.size
        assert ImageChops.multiply(ImageChops.difference(step, base).convert("L"), screens).getbbox() is None
        now = {name: _mean(step, box) for name, box in frame.screens.items()}
        assert all(now[name] > before[name] for name in before), (now, before)
        before = now


def test_at_the_full_step_the_words_are_one_step_up_and_the_plateau_ten_percent() -> None:
    """Boy's text_dim (the reset) and text (the percent) are one colour, so both take text_bright; Pip's text_dim takes text's
    colour and its text text_bright's; text_bright (PEAK) stays. The old words of a screen that is not live are laid whole. The
    plateau's colour is 1.1 times its own."""
    reset = f"RST {clock_after(timedelta(hours=3, minutes=27))}"                       # normal3's session row
    for variant in ("boy", "pip"):
        base = widget("normal3", variant)
        with runs() as seen:
            SKIN.hover_frames(base, SURFACE_FLOATING, 1.0, RenderOptions())
        colours = {run["text"]: run["color"] for run in seen[len(seen) // 2:]}          # the second frame's words
        assert colours["13"] == rgb("text_bright", variant) and colours["PEAK 13%"] == rgb("text_bright", variant)
        assert colours[reset] == (rgb("text", variant) if variant == "pip" else rgb("text_bright", variant)), (reset, colours)
    pal = look.palette_of(THEME, THEME.variant("pip"))
    assert look.risen(pal.screen_plateau, 1.0)[:3] == tuple(min(255, math.floor(v * 1.1 + 0.5)) for v in pal.screen_plateau[:3])
    assert look.fade_of(True, 0.0) == look.FADE and look.fade_of(True, 1.0) == 1.0 and look.fade_of(False, 0.5) == 1.0


@pytest.mark.parametrize("variant", VARIANTS)
def test_every_word_keeps_its_floor_while_the_screens_brighten(variant: str) -> None:
    """At each step of the response every word role, moved up its step, keeps 4.5:1 on its screen's brightest point risen with
    the plateau (screen_hi, which bounds the drawn texture's); and the old words, laid at the step's fade over the grey screen's
    brightest point risen too (#404141, DESIGN_NOTES.md 3.7), keep it as well."""
    pal = look.palette_of(THEME, THEME.variant(variant))

    def hexed(color: Any) -> str:
        return "#%02x%02x%02x" % tuple(color[:3])
    for hover in (0.0, *look.HOVER_STEPS):
        tones = look.Tones.of(pal, False, hover)
        high = hexed(look.risen(pal.screen_hi, hover))
        for role in ("text", "text_bright", "text_dim"):
            assert colour.contrast_ratio(hexed(getattr(tones, role)), high) >= 4.5, (hover, role)
        grey = look.risen((0x40, 0x41, 0x41, 255), hover)
        fade = look.fade_of(True, hover)
        laid = tuple(math.floor(g + (s - g) * fade + 0.5) for g, s in zip(grey[:3], pal.stale[:3]))
        assert colour.contrast_ratio(hexed(laid), hexed(grey)) >= 4.5, (hover, laid)


def test_reduce_motion_never_plays() -> None:
    """The widgets never start a response under reduce_motion; the skin answers none either."""
    base = widget("normal3")
    assert SKIN.hover_frames(base, SURFACE_FLOATING, 1.0, RenderOptions(reduce_motion=True)) is None
    assert SKIN.hover_frames(widget("normal3", reduce_motion=True), SURFACE_FLOATING, 1.0, None) is None


# ── Words ─────────────────────────────────────────────────────────────────────

def test_every_word_is_a_catalog_key_with_a_note_in_every_language() -> None:
    catalogs = {language: json.loads((i18n.CATALOG_DIR / f"{language}.json").read_text(encoding="utf-8"))
                for language in ("en", "fr", "es", "tr")}
    keys = [key for key in catalogs["en"] if key.startswith("widget.overseer.")]
    assert len(keys) == 52                      # #77's 50, and the strip's short severities (#78)
    for key in keys:
        assert catalogs["en"].get(f"_note.{key}"), key
        for language in ("fr", "es", "tr"):
            assert catalogs[language].get(key), (language, key)


@pytest.mark.parametrize(("language", "stale"), (("fr", "OBSOLÈTE"), ("es", "OBSOLETO"), ("tr", "ESKİ")))
def test_a_draft_language_draws_its_own_words(language: str, stale: str) -> None:
    locale = i18n.Locale(setting="system", language=language, system="en", format=language, clock=24, offered=("en",))
    drawn = words(lambda: widget(dump.sample_model("stale3", locale=locale)))
    assert stale in drawn and "STALE" not in drawn


# ── Colours ───────────────────────────────────────────────────────────────────

# case.py's greys: the approved frame builder's own, line for line (test_the_case_is_the_approved_frame_pixel_for_pixel), two of
# them the chrome tokens (test_the_cases_two_shared_greys_are_the_chrome_tokens). Nothing else in the skin writes a colour.
CASE_GREYS = {(10, 9, 8), (239, 239, 235), (16, 14, 12), (139, 137, 131), (124, 122, 117), (110, 108, 104), (27, 25, 23),
              (52, 51, 49), (84, 72, 54), (36, 31, 27), (144, 142, 136), (160, 158, 150), (18, 16, 14)}
_DRAWS = {"paste", "new", "block", "rule", "polygon", "polygons", "disc", "text", "ellipse", "rectangle", "line", "point"}


def _colour_literals(path: Path) -> list[Any]:
    """The colours a module writes out: a hex colour anywhere in it, and a tuple of three or four ints (0 to 255) given a Color
    annotation or handed to a drawing call (Pillow's, or the Board's)."""
    source = path.read_text(encoding="utf-8")
    found: list[Any] = re.findall(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\b|#[0-9a-fA-F]{3}\b", source)

    def colour_of(node: Any) -> tuple[int, ...] | None:
        if isinstance(node, ast.Tuple) and len(node.elts) in (3, 4) and all(
                isinstance(e, ast.Constant) and type(e.value) is int and 0 <= e.value <= 255 for e in node.elts):
            return tuple(e.value for e in node.elts)
        return None
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.AnnAssign) and node.value is not None and "Color" in ast.unparse(node.annotation):
            found += [value for value in (colour_of(node.value),) if value]
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) in _DRAWS:
            found += [value for value in map(colour_of, [*node.args, *(k.value for k in node.keywords)]) if value]
    return found


def test_the_skin_writes_no_colour_but_the_cases_greys() -> None:
    """Every colour comes from the variant's tokens (palette_of): look.py, screen.py, words.py, strip.py, tray.py and the package
    write none. case.py keeps the approved frame's greys, and only those (the tray's rim is its STEEL_LIT, by name)."""
    folder = Path(look.__file__).parent
    for name in ("look.py", "screen.py", "words.py", "strip.py", "tray.py", "__init__.py"):
        assert _colour_literals(folder / name) == [], name
    assert set(_colour_literals(folder / "case.py")) == CASE_GREYS


# ── Speed ─────────────────────────────────────────────────────────────────────

def test_a_frame_is_drawn_fast_enough() -> None:
    """Loose, about five times what it takes: a widget drawn again and one whose numbers changed, at 150 %. The first draw of a
    size (the case and the screens' texture) is under a fifth of a second."""
    shown = [replace(model("normal3"), rows=[replace(model("normal3").rows[0], percent=float(p)), *model("normal3").rows[1:]])
             for p in (38, 41, 47, 52, 58)]
    start = time.perf_counter()
    widget(shown[0], scale=1.75)
    assert time.perf_counter() - start < 0.2
    took = []
    for each in (*shown, *shown):
        start = time.perf_counter()
        widget(each, scale=1.5)
        took.append(time.perf_counter() - start)
    assert statistics.median(took) < 0.06


def test_a_hover_card_is_drawn_fast_enough() -> None:
    """The card is drawn when the pointer rests on a widget, once per visit. Loose: on the target machine (2026-12-22) a warm card
    takes about 3 ms at 100 % and 6 at 200 %, and its first draw at a scale (its own case and a taller screen's texture) about
    0.11 s, with the grain's tile hashed in that process for the first time."""
    shown = [replace(model("normal3"), rows=[replace(model("normal3").rows[0], percent=float(p)), *model("normal3").rows[1:]])
             for p in (38, 41, 47, 52, 58)]
    start = time.perf_counter()
    card(shown[0], scale=1.75)
    assert time.perf_counter() - start < 0.2
    took = []
    for each in (*shown, *shown):
        start = time.perf_counter()
        card(each, scale=1.5)
        took.append(time.perf_counter() - start)
    assert statistics.median(took) < 0.06


# ── Every surface, every state, every scale (#79) ─────────────────────────────

def _stray(image: Image.Image, floor: int = 255, reach: int = 2) -> tuple[int, int, int, int] | None:
    """The box of the px under ``floor`` opacity (but not clear) that stand further than ``reach`` px from the desktop: from a
    clear px or the picture's edge. A hole in the case, or a colour that was not laid down whole. None when there is none."""
    alpha = image.getchannel("A")
    clear = Image.new("L", (image.width + 2, image.height + 2), 255)
    clear.paste(alpha.point(lambda value: 255 if value == 0 else 0), (1, 1))
    for _step in range(reach):
        clear = clear.filter(ImageFilter.MaxFilter(3))
    near = clear.crop((1, 1, image.width + 1, image.height + 1))
    thin = alpha.point(lambda value: 255 if 0 < value < floor else 0)
    return ImageChops.subtract(thin, near).getbbox()


@pytest.mark.parametrize("scale", ALL_SCALES)
def test_every_state_is_drawn_with_real_alpha_and_the_same_ask_draws_the_same_picture(scale: float) -> None:
    """Every state, on the widget, the hover card and the strip at 48, 32 and 30 px: RGBA, clear and opaque px both, and a
    half-clear px only on the outline, within 2 px of the desktop (the case's rounded corners), never a hole. With the metal
    gone (transparent_bg, 3.10) the screens stand in their lips and the lamp in its housing, and what is left round them is
    clear: nothing under 250 of 255 stands away from it (at 125 % each screen's corner px inside its lip is 254). The widget and
    the strip drawn again from the same model are the same bytes: the texture is seeded (6), and nothing reads a clock."""
    for state in STATES:
        shown = model(state)
        drawn = {name: (draw, 255) for name, draw in surfaces(shown, scale=scale).items()}
        drawn |= {f"clear {name}": (draw, 250) for name, draw in surfaces(shown, scale=scale, transparent_bg=True).items()
                  if name in ("widget", "strip48")}
        for name, (draw, floor) in drawn.items():
            image = draw()
            assert image.mode == "RGBA" and image.getchannel("A").getextrema() == (0, 255), (state, name)
            assert _stray(image, floor) is None, (state, name, _stray(image, floor))
            if name in ("widget", "strip48"):
                assert draw().tobytes() == image.tobytes(), (state, name)


@contextmanager
def _contents() -> Iterator[list[Image.Image]]:
    """What each surface lays over its screens (look._lay_contents: the widget's, the hover card's and the strip's), as it was
    drawn on its board: before it is clipped to the holes and faded."""
    seen: list[Image.Image] = []
    real = look._lay_contents

    def spy(image: Image.Image, contents: Image.Image, frame: Any, names: Any, fade: float) -> None:
        seen.append(contents.copy())
        real(image, contents, frame, names, fade)

    look._lay_contents = spy  # type: ignore[assignment]
    try:
        yield seen
    finally:
        look._lay_contents = real  # type: ignore[assignment]


def _flat_colours(image: Image.Image) -> set[tuple[int, ...]]:
    """The opaque colours of every px that is as all eight round it: what smoothing mixes at an edge is no flat colour."""
    spread = None
    for band in image.split():
        step = ImageChops.difference(band.filter(ImageFilter.MaxFilter(3)), band.filter(ImageFilter.MinFilter(3)))
        spread = step if spread is None else ImageChops.lighter(spread, step)
    assert spread is not None
    keep = ImageChops.multiply(spread.point(lambda value: 255 if value == 0 else 0),
                               image.getchannel("A").point(lambda value: 255 if value == 255 else 0))
    flat = Image.new("RGBA", image.size, (0, 0, 0, 0))
    flat.paste(image, (0, 0), keep)
    return {color[:3] for _count, color in flat.getcolors(image.width * image.height) or () if color[3] == 255}


def _hex(text: str) -> tuple[int, int, int]:
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def _own_colours(variant: str) -> set[tuple[int, ...]]:
    """What may be drawn flat on a screen (DESIGN_NOTES.md 1, 3.4): the variant's sixteen roles and its plate_ink, from the theme
    file, and what a grey screen's border_dim and track are, the stale grey 55 % and 12 % into black (overseer.css: color-mix
    in srgb, rounded as palette.mix rounds it)."""
    found = THEME.variant(variant)
    roles = {_hex(value) for value in found.colors.values() if len(value) == 7}
    stale = _hex(found.colors["stale"])
    return roles | {_hex(found.extras["plate_ink"])} | {tuple(round(value * part) for value in stale) for part in (0.55, 0.12)}


@pytest.mark.parametrize("variant", VARIANTS)
def test_every_flat_colour_on_a_screen_is_the_variants_own(variant: str) -> None:
    """In every state, on the widget, the hover card and the strip at 48 and 30 px: what the screens show (the rows, plates, bars,
    marks, band and words, before the fade) is drawn in the variant's own colours alone. The case's greys, the texture and the
    fade are pictures, held by the tests of the case and the texture."""
    own = _own_colours(variant)
    for state in STATES:
        for name, draw in surfaces(model(state), variant).items():
            if name == "strip32":
                continue                                            # the small strip's size, as at 30 px
            with _contents() as boards:
                draw()
            assert boards, (state, name)
            for board in boards:
                assert _flat_colours(board) <= own, (state, name, sorted(_flat_colours(board) - own))


@contextmanager
def _inked(laid: bool) -> Iterator[list[tuple[str, tuple[int, ...], Image.Image, int, int]]]:
    """Every run a frame puts on a board, as (its text, its colour, its ink's coverage, and where that lies in device px), laid as
    the skin lays it, or not laid at all (``laid`` False: the frame without its words, what they are drawn on)."""
    seen: list[tuple[str, tuple[int, ...], Image.Image, int, int]] = []
    real_text, real_lay = Board.text, Board._lay

    def text(self: Any, words: str, *args: Any, **kwargs: Any) -> float:
        made: list[tuple[Image.Image, int, int]] = []

        def lay(board: Any, mask: Image.Image, x: int, y: int, color: Any) -> None:
            made.append((mask, x, y))
            if laid:
                real_lay(board, mask, x, y, color)

        Board._lay = lay  # type: ignore[method-assign]
        try:
            width = real_text(self, words, *args, **kwargs)
        finally:
            Board._lay = real_lay  # type: ignore[method-assign]
        color = args[3] if len(args) > 3 else kwargs["color"]
        seen.extend((words, tuple(color[:3]), mask, x, y) for mask, x, y in made)
        return width

    Board.text = text  # type: ignore[method-assign]
    try:
        yield seen
    finally:
        Board.text = real_text  # type: ignore[method-assign]


@functools.lru_cache(maxsize=1 << 16)
def _luminance(rgb: tuple[int, ...]) -> float:
    return colour.relative_luminance("#%02x%02x%02x" % rgb[:3])


def _ratio(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    one, two = _luminance(a[:3]), _luminance(b[:3])
    return (max(one, two) + 0.05) / (min(one, two) + 0.05)


def _weakest(draw: Callable[[], Image.Image]) -> list[tuple[str, float]]:
    """Each run of a frame, with the least contrast its ink has with what lies behind it (check.py's measure, DESIGN_NOTES.md 3.7
    and 13): the frame drawn with its words and without them, compared where each run's ink is whole (or, in a run with no px
    whole, its most inked px, the colour worked back to whole coverage). So a word on a plate is measured against the plate, on a
    bare screen against the texture under it, a faded one as it is laid over the grey screen, and the printed label against the
    metal."""
    with _inked(True) as runs_:
        full = draw()
    with _inked(False) as again:
        bare = draw()
    assert [run[0] for run in runs_] == [run[0] for run in again]
    lit, under = full.load(), bare.load()
    found = []
    for text, _color, mask, x, y in runs_:
        cover = mask.load()
        most = min(250, max(mask.getdata()))
        least = math.inf
        for j in range(mask.height):
            for i in range(mask.width):
                m = cover[i, j]
                px, py = x + i, y + j
                if m < most or not (0 <= px < full.width and 0 <= py < full.height):
                    continue
                behind = under[px, py]
                word = tuple(min(255, max(0, round(b + (f - b) * 255 / m))) for f, b in zip(lit[px, py][:3], behind[:3]))
                least = min(least, _ratio(word, behind))
        found.append((text, least))
    return found


@pytest.mark.parametrize("hover", (0.0, 1.0))
@pytest.mark.parametrize("variant", VARIANTS)
def test_every_word_reads_on_what_it_is_drawn_on(variant: str, hover: float, monkeypatch: pytest.MonkeyPatch) -> None:
    """WCAG AA for every run in every state, the large digits too (DESIGN_NOTES.md 3.6, 3.7, 13): 4.5 to 1 against the px under
    its own ink, on the widget, the hover card and the strip at 48 and 30 px, with the metal and without it (transparent_bg), and
    at the pointer's full step (look.HOVER_STEPS: the screens 10 % brighter, the words a step up, the old words laid whole). The
    hover card has no pointer response: it is drawn as it is."""
    real = overseer_skin._ask
    monkeypatch.setattr(overseer_skin, "_ask", lambda *args: replace(real(*args), hover=hover))
    weak = []
    for state in STATES:
        shown = model(state)
        bare = surfaces(shown, variant, transparent_bg=True)
        drawn = surfaces(shown, variant) | {f"clear {name}": bare[name] for name in ("widget", "strip48")}
        for name, draw in drawn.items():
            if name == "strip32" or hover and name == "card":
                continue                    # the small strip's size is drawn at 30 px; the card has no response
            weak += [(state, name, text, round(ratio, 3)) for text, ratio in _weakest(draw) if not ratio >= 4.5]
    assert weak == []


def _one_colour(variant: str) -> Any:
    """The variant with ok, warn and alert all its accent: what is left to tell a severity by is its shape."""
    found = THEME.variant(variant)
    plain = found.colors["accent"]
    return replace(found, colors={**found.colors, "ok": plain, "warn": plain, "alert": plain})


def _levels(level: str) -> Any:
    """normal3 with its two first rows at 60 % in ``level``: the same numbers, another severity."""
    base = model("normal3")
    return replace(base, rows=[*(replace(row, percent=60.0, severity=level) for row in base.rows[:2]), *base.rows[2:]])


def _changed(a: Image.Image, b: Image.Image) -> int:
    assert a.size == b.size
    mask = None
    for band in ImageChops.difference(a, b).split():
        moved = band.point(lambda value: 255 if value else 0)
        mask = moved if mask is None else ImageChops.lighter(mask, moved)
    assert mask is not None
    return mask.histogram()[255]


@pytest.mark.parametrize("variant", VARIANTS)
def test_a_severity_is_a_shape_as_well_as_a_colour(variant: str) -> None:
    """3.6: always a word and a shape besides the colour. With one colour for ok, warn and alert and no words at all, normal,
    warning and critical still differ by 50 px or more on the widget, the hover card and the strip at 48 and 30 px (the plates
    and their marks, the slot's thumb or plate, the critical bar's double border; the PEAK gauge marks none, #131). The tray
    has no word and no mark for warning: Chris kept warning on the tray by colour alone (14.2, answer 4), so there the two are
    one picture, and only critical's rim (11) tells it, by max(8, size² / 32) px at least, as tests/test_skin_states.py counts
    them."""
    one = _one_colour(variant)
    shown = [_levels(level) for level in ("normal", "warning", "critical")]
    draws = {"widget": lambda each: SKIN.render_floating(each, THEME, one, 1.0),
             "card": lambda each: SKIN.render_tooltip(each, THEME, one, 1.0),
             "strip48": lambda each: SKIN.render_taskbar(each, THEME, one, 48, 1.0),
             "strip30": lambda each: SKIN.render_taskbar(each, THEME, one, 30, 1.0)}
    for name, draw in draws.items():
        with _inked(False):
            normal, warning, critical = (draw(each) for each in shown)
        for a, b, pair in ((normal, warning, "normal/warning"), (normal, critical, "normal/critical"),
                           (warning, critical, "warning/critical")):
            assert _changed(a, b) >= 50, (name, pair, _changed(a, b))
    for size in (16, 20, 24, 32):
        normal, warning, critical = (SKIN.render_tray_icon(each, THEME, one, size) for each in shown)
        assert normal.tobytes() == warning.tobytes(), size
        assert min(_changed(normal, critical), _changed(warning, critical)) >= max(8, size * size // 32), size


# ── The kit's rules, on every model (#79) ─────────────────────────────────────

@functools.lru_cache(maxsize=1)
def _kit() -> Any:
    """The approved mockups' kit (design/mockups/overseer/kit.py), with its samples (kit.samples)."""
    return _design_module("kit")


def _swept(kit: Any) -> dict[str, Any]:
    """Every sample state, and what the samples draw one at a time: ties for the highest reading, paused readings in warning
    and critical, the guard holding while paused and while the link is down, four rows, tenths, every limit at 100 %."""
    found = {state: model(state) for state in STATES}
    found |= {name: kit.samples.model(name) for name in ("paused_warning", "paused_critical", "four_rows", "tenths", "worst")}
    base, held = model("normal3"), model("guard_hold_session").guard
    found["tie_first"] = replace(base, rows=[replace(base.rows[0], percent=52.0), *base.rows[1:]])
    found["tie_later"] = replace(base, rows=[base.rows[0], replace(base.rows[1], percent=60.0), replace(base.rows[2], percent=60.0)])
    found["paused_held"] = replace(model("paused3"), guard=held)
    found["stale_held"] = replace(model("stale3"), guard=held)
    return found


@contextmanager
def _marks() -> Iterator[dict[str, list[Any]]]:
    """Every shape and box a frame puts on its boards: (points or box, colour)."""
    seen: dict[str, list[Any]] = {"polygons": [], "block": []}
    real_polygons, real_block = Board.polygons, Board.block

    def polygons(self: Any, shapes: Any, color: Any) -> None:
        seen["polygons"].append(([list(shape) for shape in shapes], tuple(color[:3]) if color else None))
        real_polygons(self, shapes, color)

    def block(self: Any, x0: float, y0: float, x1: float, y1: float, color: Any, radii: Any = 0.0) -> None:
        seen["block"].append(((x0, y0, x1, y1), tuple(color[:3]) if color else None))
        real_block(self, x0, y0, x1, y1, color, radii)

    Board.polygons, Board.block = polygons, block  # type: ignore[method-assign]
    try:
        yield seen
    finally:
        Board.polygons, Board.block = real_polygons, real_block  # type: ignore[method-assign]


def test_the_widget_and_the_card_follow_the_kits_rules_on_every_model() -> None:
    """The rules the approved figures are drawn by (design/mockups/overseer/kit.py), asked of the skin on models the samples do
    not draw one by one: the thumb stands beside LIVE only when every limit is normal on a live link (kit.band); the inverted
    label is the highest reading's, a tie going to the first row (kit.selected, 7); the widget marks a cap on a held row and the
    hover card on every watched row while the link is up (kit.widget_row); a live or paused lamp lights in its reading's plate
    colour (kit.reading_plate, lamp_tone, 3.7); and the PEAK needle points at the highest reading, from the gauge's centre to
    r - 4 at -135° + 270° x p / 100, drawn 0.48 of its size at 178, 13 (7, 8)."""
    kit = _kit()
    k = 0.48                                                                # the gauge's 64 x 50 box drawn 34 x 24
    ox, oy = 178 + (34 - 64 * k) / 2, 13 + (24 - 50 * k) / 2
    hub = (ox + 32 * k, oy + 28 * k)
    tones = {None: "ok", "is-warn": "warn", "is-alert": "alert"}
    for name, shown in _swept(kit).items():
        live = not shown.stale and kit.samples.status_key(shown) == "live"
        thumb = live and kit.worst(shown) == "normal"
        watched = [row for row in shown.rows if shown.guard and not shown.stale and row.percent is not None
                   and shown.guard.caps.get(row.key)]
        for surface in ("widget", "card"):
            with _marks() as seen, runs() as found:
                image = widget(shown) if surface == "widget" else card(shown)
            thumbs = [shapes for shapes, color in seen["polygons"] if len(shapes) == 2 and color == rgb("ok")]
            assert len(thumbs) == (1 if thumb else 0), (name, surface)
            labels = [run for run in found if run["x"] == look.LEFT and run["type"].weight == look.P600
                      and run["type"].tracking in (look.LABEL.tracking, 0.0)]          # a row's name, not a guard line
            assert len(labels) == len(shown.rows), (name, surface)
            inverted = [index for index, run in enumerate(labels) if run["color"] == rgb("plate_ink")]
            assert inverted == ([] if kit.selected(shown) is None else [kit.selected(shown)]), (name, surface)
            caps = [box for box, color in seen["block"] if color == rgb("plate_ink") and box[2] - box[0] == 4]
            marked = watched if surface == "card" else [row for row in watched if kit.over_cap(shown, row)]
            assert len(caps) == len(marked), (name, surface, len(caps))
            if shown.lamp in ("live", "paused") and not (shown.guard and shown.guard.holding):
                tone = tones[kit.lamp_tone(shown.lamp, kit.reading_plate(shown))]
                assert _lamp(image, top=surface == "card") == rgb(tone), (name, surface)
            if surface == "widget":
                peak = max((row.percent for row in shown.rows if row.percent is not None), default=None)
                ink = rgb("stale") if shown.stale else rgb("text_bright")              # 3.4: a grey screen's every role
                needles = [shape for shapes, color in seen["polygons"] if color == ink and len(shapes) == 1
                           for shape in shapes if len(shape) == 4 and min(math.dist(point, hub) for point in shape) < 0.6]
                if peak is None:
                    assert needles == [], name
                    continue
                [needle] = needles
                tip = ((needle[1][0] + needle[2][0]) / 2, (needle[1][1] + needle[2][1]) / 2)
                angle = math.radians(-135 + 270 * max(0.0, min(100.0, peak)) / 100)
                want = (hub[0] + 19 * k * math.sin(angle), hub[1] - 19 * k * math.cos(angle))
                assert math.dist(tip, want) < 0.01, (name, tip, want)


# ── What the source holds ─────────────────────────────────────────────────────

def _quoted(node: ast.AST) -> bool:
    """A string written in the source, alone or in a tuple or list of them."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return any(_quoted(item) for item in node.elts)
    return isinstance(node, (ast.Constant, ast.JoinedStr)) and isinstance(getattr(node, "value", ""), str)


def test_the_skin_hands_no_quoted_word_to_what_draws_or_measures_a_run() -> None:
    """Every word comes from the catalog (words.py reads it): no string written in look.py, strip.py or the package is handed to
    what draws or fits a run (text, seated, seat, fit, fits, cut). A space or a ruler's "0000" measured by width_of is not a
    run."""
    measured = {"text": 0, "seated": 0, "seat": 0, "fits": 0, "cut": 0, "fit": 1}       # the method, and where its run is
    folder = Path(look.__file__).parent
    for path in sorted(folder.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in measured:
                at = measured[node.func.attr]
                assert not (len(node.args) > at and _quoted(node.args[at])), (path.name, node.lineno)
    sample, plain = (ast.parse(text, mode="eval").body for text in ("('LIVE', x)", "(x, y)"))
    assert _quoted(sample) and not _quoted(plain)


def test_every_word_of_the_theme_stands_in_a_box() -> None:
    """Every widget.overseer key is a key of one of the width budgets (tests/overseer_boxes.py), so its translators are told its
    room, but guard.resumes: the shared view (starbase.common.read) makes it beside guard.resumes_in, and the hover card draws
    the first, with its countdown (look.guard_lines); with no countdown there is no resume line at all."""
    import budgets

    boxed = {key for box in budgets.BOXES if box.id.startswith("overseer.") for key in box.keys}
    own = {key for key in i18n.load_catalog("en").own() if key.startswith("widget.overseer.")}
    assert own - boxed == {"widget.overseer.guard.resumes"} and boxed <= own


# ── The texture is the design's, and the same bytes in any process (6) ───────

def _design_module(name: str) -> Any:
    """A module of design/mockups/overseer (texture.py), imported as check.py imports it, leaving no bytecode there and none of
    the design folder's modules behind."""
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(DESIGN))
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(str(DESIGN))
        sys.dont_write_bytecode = before
        for loaded, module in list(sys.modules.items()):
            where = getattr(module, "__file__", None)
            if where and Path(where).resolve().is_relative_to(DESIGN):
                del sys.modules[loaded]


def _deviation(a: Image.Image, b: Image.Image) -> int:
    """The largest difference of one channel between two pictures of one size."""
    return max(high for _low, high in ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getextrema())


def test_the_screen_is_the_designs_seeded_recipe_to_a_level() -> None:
    """Section 6: recipe T3 at the 75 % level (T1, the fade and the light alone, with text_fx off), seed 20261120, from an integer
    hash of (x, y, seed). The skin draws it from whole images rather than pixel by pixel, and every channel of every px is
    the design's own texture.py's to one level of 255, in two colours and on a grey screen (#252626, 3.4), at the PEAK screen's
    size and pitch and at a main screen's. The bound is sharp: the design's texture drawn from the next seed is several levels
    off. (Wider than the grain's 256 px tile, the skin lays its tile again, as the dashboard's stylesheet does.)"""
    texture = _design_module("texture")
    assert screen.SEED == texture.SEED == 20261120
    grey = screen.stale_plateau(look.palette_of(THEME, THEME.variant("pip")).stale)
    assert grey[:3] == (0x25, 0x26, 0x26)
    plateaus = [look.palette_of(THEME, THEME.variant(variant)).screen_plateau for variant in ("pip", "hotrod")] + [grey]
    for width, height, pitch in ((116, 30, 2), (200, 120, 3)):
        for plateau in plateaus:
            for fx, recipe in ((True, "T3"), (False, "T1")):
                theirs = texture.render(recipe, 1.0, "#000000", width, height, dpr=1.0, pitch_css=pitch, base=plateau[:3])
                mine = screen.screen(width, height, screen.FADE * height, pitch, plateau, fx)
                assert _deviation(mine, theirs) <= 1, (width, height, plateau, recipe, _deviation(mine, theirs))
    other = texture.render("T3", 1.0, "#000000", 116, 30, dpr=1.0, pitch_css=2, base=plateaus[1][:3], seed=texture.SEED + 1)
    assert _deviation(screen.screen(116, 30, screen.FADE * 30, 2, plateaus[1], True), other) >= 4


FADE_GAP = 0.03                 # how far a screen's edge or outer ring may stray from the design's, as a share of its centre


@functools.lru_cache(maxsize=None)
def _fade_bands(width: int, height: int, radius: float) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """The px of a screen's hole (case.rounded's whole px) a reading takes, by index in the box: those under 1 px from the box's
    nearest side (the visible edge), under a tenth of its height (the outer 10 % ring) and at least a quarter of it in (the
    centre)."""
    edge: list[int] = []
    ring: list[int] = []
    centre: list[int] = []
    for i, inside in enumerate(case.rounded(width, height, radius).getdata()):
        if inside == 255:
            x, y = i % width, i // width
            d = min(x + 0.5, width - x - 0.5, y + 0.5, height - y - 0.5)
            if d < 1:
                edge.append(i)
            if d < 0.1 * height:
                ring.append(i)
            if d >= 0.25 * height:
                centre.append(i)
    return tuple(edge), tuple(ring), tuple(centre)


def _fade_reading(image: Image.Image, box: case.Box) -> tuple[float, float]:
    """A screen's visible edge and its outer 10 % ring, each a share of its centre (the guide's measure): the medians of the
    luminance (Rec. 709) over _fade_bands' px."""
    edge, ring, centre = _fade_bands(*box.size, box.radius)
    red, green, blue = (band.convert("F") for band in image.convert("RGB").crop(box.xy).split())
    lit = ImageMath.lambda_eval(lambda a: a["r"] * 0.2126 + a["g"] * 0.7152 + a["b"] * 0.0722, r=red, g=green, b=blue)
    lum = list(lit.getdata())
    middle = statistics.median(lum[i] for i in centre)
    return statistics.median(lum[i] for i in edge) / middle, statistics.median(lum[i] for i in ring) / middle


@functools.lru_cache(maxsize=1)
def _design_texture() -> Any:
    return _design_module("texture")


@functools.lru_cache(maxsize=None)
def _designs_screen(width: int, height: int, hole: int, pitch: float, plateau: tuple[int, ...], fx: bool) -> Image.Image:
    """The design's texture.py at a tile's size (a screen's hole and its bleed under the metal) with the design's fade over the
    hole's height: texture.py sets its fade as a share of the height it draws, so the share is scaled to the hole's."""
    texture = _design_texture()
    share = texture.P["vig_fade"]
    texture.P["vig_fade"] = share * hole / height
    try:
        return texture.render("T3" if fx else "T1", 1.0, "#000000", width, height, dpr=1.0, pitch_css=pitch, base=plateau[:3])
    finally:
        texture.P["vig_fade"] = share


@pytest.mark.parametrize("variant", ("boy", "pip"))
def test_every_screen_shows_the_designs_fade_at_its_edges(variant: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """#133 (section 6: a screen fades to black over 0.11 of its height): each desktop surface drawn with what its screens show
    left off (look._lay_contents): the widget's PEAK and main screens, the hover card's and the strip's on a taskbar 48, 40,
    36, 32 and 30 px tall, live and not live, at 100 and 200 %. Inside each screen's hole there is no metal: every whole px is
    the texture laid under it. Its visible edge and its outer 10 % ring, each a share of its centre, are within 0.03 of the
    design's texture.py drawn at the same size with the design's fade over the hole's height: every screen at 100 % (the
    widest gaps are 0.024, the strip's ring in Boy at 48 and 40 px, and 0.021, the grey widget's), and at 200 % PEAK and the
    strip, whose texture takes the main screens' path. The test above holds the tile alone; this holds what a surface shows of
    it, so a layer laid over the screens later cannot hide the fade, as a rule that outweighed its own hid the dashboard's big
    screen's (tests/test_webui.py and tests/browser/screen_fade_probe.js hold that one)."""
    boxes: list[case.Box] = []
    tiles: list[tuple[Image.Image, tuple[Any, ...]]] = []
    real_texture, real_screen = look._texture, screen.screen

    def lay(image: Image.Image, box: case.Box, *rest: Any) -> None:
        boxes.append(box)
        real_texture(image, box, *rest)

    def tile(*args: Any) -> Image.Image:
        made = real_screen(*args)
        tiles.append((made, args))
        return made

    monkeypatch.setattr(look, "_texture", lay)
    monkeypatch.setattr(screen, "screen", tile)
    monkeypatch.setattr(look, "_lay_contents", lambda *args: None)
    for state in ("normal3", "stale"):
        shown = model(state)
        for scale in SCALES:
            draws = {"widget": functools.partial(widget, shown, variant, scale),
                     "card": functools.partial(card, shown, variant, scale)}
            draws |= {f"strip{bar}": functools.partial(strip_of, shown, variant, bar, scale) for bar in (48, 40, 36, 32, 30)}
            for name, draw in draws.items():
                boxes.clear()
                tiles.clear()
                image = draw().convert("RGB")
                assert boxes and len(boxes) == len(tiles), name
                for box, (laid, args) in zip(boxes, tiles):
                    where = (state, scale, name, box.size)
                    width, height = box.size
                    bleed = (laid.width - width) // 2
                    assert laid.size == (width + 2 * bleed, height + 2 * bleed), where
                    hole = case.rounded(width, height, box.radius).point(lambda v: 255 if v == 255 else 0)
                    under = laid.convert("RGB").crop((bleed, bleed, bleed + width, bleed + height))
                    covered = Image.composite(ImageChops.difference(image.crop(box.xy), under), Image.new("RGB", box.size), hole)
                    assert covered.getbbox() is None, (where, covered.getbbox())
                    if scale > 1 and height > 100:
                        continue    # texture.py takes half a second for a main screen at 200 %; PEAK and the strip are read there
                    theirs = _designs_screen(laid.width, laid.height, height, args[3], tuple(args[4]), bool(args[5]))
                    mine = _fade_reading(image, box)
                    kit = _fade_reading(theirs, case.Box(bleed, bleed, bleed + width, bleed + height, box.radius))
                    assert max(abs(a - b) for a, b in zip(mine, kit)) <= FADE_GAP, (where, mine, kit)


def _digest(image: Image.Image) -> str:
    return hashlib.sha256(f"{image.mode} {image.size};".encode("ascii") + image.tobytes()).hexdigest()[:24]


def digests() -> dict[str, str]:
    """The digests of what a fresh process draws (run_digests), as the golden record's are worked out (tests/frame_digests.py):
    every surface in a few states in the default colour (Boy, #132) at 100 and 200 %, with each option; the widget and the
    strip in the other four colours, the ones that are not the default; and the bare textures. "free/" ones hold no clock, so
    they are the same whatever the time zone is."""
    found: dict[str, str] = {}
    full = THEME.default_variant.id
    for width, height, pitch, fx in ((282, 181, 3, True), (118, 32, 2, True), (278, 28, 2, False)):
        for name in ("boy", "pip"):
            plateau = look.palette_of(THEME, THEME.variant(name)).screen_plateau
            texture = screen.screen(width, height, 0.11 * height, pitch, plateau, fx)
            found[f"free/texture/{name}/{width}x{height}/{fx}"] = _digest(texture)
    for state in ("normal3", "critical", "stale3", "guard_hold_session", "paused3", "loading"):
        shown = model(state)
        for scale in (1.0, 2.0):
            for name, draw in surfaces(shown, full, scale).items():
                found[f"{'free/' if name.startswith('strip') else ''}{state}/{full}/{scale}/{name}"] = _digest(draw())
            for option in ("transparent_bg", "text_fx"):
                drawn = widget(shown, full, scale, **{option: option != "text_fx"})       # the metal gone; the texture off
                found[f"{state}/{full}/{scale}/widget/{option}"] = _digest(drawn)
            found[f"free/{state}/{full}/{scale}/strip48/clear"] = _digest(strip_of(shown, full, 48, scale, transparent_bg=True))
        for size in (16, 32):
            found[f"free/{state}/{full}/tray{size}"] = _digest(SKIN.render_tray_icon(shown, THEME, THEME.variant(full), size))
        for variant in (variant for variant in VARIANTS if variant != full):
            found[f"{state}/{variant}/1.0/widget"] = _digest(widget(shown, variant))
            found[f"free/{state}/{variant}/1.0/strip30"] = _digest(strip_of(shown, variant, 30))
    return found


def test_the_digests_draw_the_default_in_full_and_each_other_colour_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """#132: Boy leads the five colours and is the default. digests() draws the default in full (every surface at 100 and
    200 %, each option, the tray) and the widget and the strip of each of the other four once. Taken as the colours after the
    first, the other four would leave Boy's widget and strip out of the fresh-process check and hold Pip again, drawn twice.
    The draws are counted here, not made."""
    drawn: list[tuple[str, str, float, tuple[tuple[str, Any], ...]]] = []

    def note(surface: str, variant: str, scale: float, options: dict[str, Any]) -> Image.Image:
        drawn.append((surface, variant, scale, tuple(sorted(options.items()))))
        return Image.new("L", (1, 1), len(drawn) % 256)

    monkeypatch.setitem(globals(), "widget", lambda shown, variant, scale=1.0, **options: note("widget", variant, scale, options))
    monkeypatch.setitem(globals(), "card", lambda shown, variant, scale=1.0: note("card", variant, scale, {}))
    monkeypatch.setitem(globals(), "strip_of", lambda shown, variant, bar=48, scale=1.0, **options:
                        note(f"strip{bar}", variant, scale, options))
    monkeypatch.setattr(type(SKIN), "render_tray_icon", lambda self, shown, theme, variant, size:
                        note(f"tray{size}", variant.id, 1.0, {}))
    monkeypatch.setattr(screen, "screen", lambda *args: Image.new("L", (1, 1)))
    found = digests()
    full = THEME.default_variant.id
    assert full == VARIANTS[0] == "boy"
    states = [variant for kind, variant, scale, options in drawn if (kind, scale, options) == ("widget", 2.0, ())]
    assert states and set(states) == {full}                                          # the default in full, once a state
    for surface in ("widget", "strip30"):
        plain = [variant for kind, variant, scale, options in drawn if (kind, scale, options) == (surface, 1.0, ())]
        assert sorted(plain) == sorted(VARIANTS * len(states)), surface          # each colour once a state, Boy among them
    assert {variant for kind, variant, scale, _options in drawn if scale != 1.0 or kind in ("card", "tray16", "tray32")} == {full}
    assert {key.split("/")[1] for key in found if key.endswith("/1.0/widget") and not key.startswith("free/")} == set(VARIANTS)
    assert len(found) == len(drawn) + 6                                              # no draw overwrites another; 6 textures


def run_digests(seed: str) -> dict[str, str]:
    """digests() worked out in a fresh Python, its hash seed ``seed`` and its time zone pinned, as the golden record's are."""
    env = {**os.environ, "TZ": "UTC0", "PYTHONHASHSEED": seed,
           "PYTHONPATH": os.pathsep.join((str(REPO), str(REPO / "tests")))}
    done = subprocess.run([sys.executable, "-c", "import json, test_skin_overseer as t; print(json.dumps(t.digests()))"],
                          cwd=REPO, env=env, capture_output=True, encoding="utf-8", timeout=600, check=False,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)


def test_every_surface_draws_the_same_bytes_in_a_fresh_process() -> None:
    """#79: the golden digests are worked out in a fresh Python (tests/frame_digests.py), so what the skin draws must not hang on
    the process: two fresh ones with different hash seeds draw every surface, option and colour asked of them to the same bytes,
    and the frames that hold no clock (the textures, the strip, the tray) are the bytes this process draws too, after every
    other test has warmed its caches."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        one, two = pool.map(run_digests, ("1", "2"))
    assert one == two
    here = digests()
    assert {key: value for key, value in here.items() if key.startswith("free/")} == \
        {key: value for key, value in one.items() if key.startswith("free/")}
    assert len(one) == len(here) > 150

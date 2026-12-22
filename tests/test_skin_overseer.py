"""Overseer's own skin (#77): the floating widget and the hover card in the weathered case, by
design/mockups/overseer/DESIGN_NOTES.md. The shared suites draw it too, as they find it in SKIN_CLASSES; here is what only
Overseer has: its sizes, the case and its parts, the screens' texture, the lamp, the trefoil, the fade of what is not live, the
options, its words and its draw time. Its strip and tray icon are Nostromo's until #78."""
from __future__ import annotations

import ast
import importlib.util
import json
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
from usage_monitor.render.model import (
    LAMP_LOADING,
    LAMP_OFFLINE,
    LAMP_STALE,
    NO_INSETS,
    SURFACE_FLOATING,
    SURFACE_TASKBAR,
    SURFACE_TOOLTIP,
    HoverPlay,
)
from usage_monitor.render.skins import RenderOptions, get_skin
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


def widget_height(rows: int, message: bool) -> int:
    return 126 + 45 * rows + (20 if message else 0)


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
    """Nothing in these figures moves; the needle's motion is #81's."""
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


def _trefoils(state: str, variant: str = "pip") -> tuple[int, int]:
    """(the trefoils on plates, the faint ones on the gauge) a widget draws."""
    ink, alert = look.palette_of(THEME, THEME.variant(variant)).plate_ink, rgb("alert", variant)
    drawn = _polygons(lambda: widget(state, variant))
    return (sum(1 for count, color in drawn if count == 4 and color == tuple(ink)),
            sum(1 for count, color in drawn if count == 4 and color[:3] == alert and color[3] == 41))


@pytest.mark.parametrize("variant", VARIANTS)
def test_the_trefoil_means_critical_and_nothing_else(variant: str) -> None:
    """It stands on a critical or a cap plate, and faint on the PEAK gauge only while a reading is critical and live (Chris,
    2026-12-18). Never in warning, never on an old reading."""
    assert _trefoils("critical", variant) == (1, 1)
    assert _trefoils("guard_hold_session", variant) == (1, 1)
    assert _trefoils("warning", variant) == (0, 0)
    for state in ("normal3", "paused3", "stale3", "offline3", "rate_limited3", "guard_armed", "no_credentials", "loading"):
        assert _trefoils(state, variant)[1] == 0, state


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
    assert any(run["text"].startswith("RESUMES 6:26 PM (IN 2H 14M).") for run in seen)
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
@pytest.mark.parametrize(("variant", "state"), (("pip", "normal3"), ("pip", "stale3"), ("boy", "normal3"), ("boy", "stale3")))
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
    """Pip's text_dim (the reset) takes text's colour and text (the percent) text_bright's; Boy's text_dim and text are one
    colour, so both take text_bright; text_bright (PEAK) stays. The old words of a screen that is not live are laid whole. The
    plateau's colour is 1.1 times its own."""
    for variant in ("pip", "boy"):
        base = widget("normal3", variant)
        with runs() as seen:
            SKIN.hover_frames(base, SURFACE_FLOATING, 1.0, RenderOptions())
        colours = {run["text"]: run["color"] for run in seen[len(seen) // 2:]}          # the second frame's words
        assert colours["13"] == rgb("text_bright", variant) and colours["PEAK 13%"] == rgb("text_bright", variant)
        assert colours["RST 7:39 PM"] == (rgb("text", variant) if variant == "pip" else rgb("text_bright", variant))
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


def test_the_strip_and_the_tray_are_nostromos_until_78() -> None:
    """In Overseer's colours, as a theme without a skin of its own is drawn."""
    nostromo = get_skin("nostromo")
    shown, variant = model("warning"), THEME.variant("boy")
    assert SKIN.render_taskbar(shown, THEME, variant, 48, 1.0).tobytes() == \
        nostromo.render_taskbar(shown, THEME, variant, 48, 1.0).tobytes()
    assert SKIN.render_tray_icon(shown, THEME, variant, 24).tobytes() == nostromo.render_tray_icon(shown, THEME, variant, 24).tobytes()
    assert SKIN.content_insets(SURFACE_TASKBAR, THEME, shown, 1.0) == NO_INSETS


# ── Words ─────────────────────────────────────────────────────────────────────

def test_every_word_is_a_catalog_key_with_a_note_in_every_language() -> None:
    catalogs = {language: json.loads((i18n.CATALOG_DIR / f"{language}.json").read_text(encoding="utf-8"))
                for language in ("en", "fr", "es", "tr")}
    keys = [key for key in catalogs["en"] if key.startswith("widget.overseer.")]
    assert len(keys) == 50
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
    """Every colour comes from the variant's tokens (palette_of): look.py, screen.py, words.py and the package write none. case.py
    keeps the approved frame's greys, and only those."""
    folder = Path(look.__file__).parent
    for name in ("look.py", "screen.py", "words.py", "__init__.py"):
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

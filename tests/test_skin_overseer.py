"""Overseer's own skin (#77): the floating widget and the hover card in the weathered case, by
design/mockups/overseer/DESIGN_NOTES.md. The shared suites draw it too, as they find it in SKIN_CLASSES; here is what only
Overseer has: its sizes, the case and its parts, the screens' texture, the lamp, the trefoil, the fade of what is not live, the
options, its words and its draw time. Its strip and tray icon are Nostromo's until #78."""
from __future__ import annotations

import importlib.util
import json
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
from usage_monitor.render.model import NO_INSETS, SURFACE_FLOATING, SURFACE_TASKBAR, SURFACE_TOOLTIP, HoverPlay
from usage_monitor.render.skins import RenderOptions, get_skin
from usage_monitor.render.skins.overseer import OverseerSkin, case, look, screen
from usage_monitor.render.skins.starbase.common import Board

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

def test_the_metal_brightens_in_two_steps_and_the_screens_do_not_change() -> None:
    base = widget("normal3", scale=1.5)
    play = SKIN.hover_frames(base, SURFACE_FLOATING, 1.5, RenderOptions())
    assert isinstance(play, HoverPlay) and play.hold and len(play.frames) == 2 and play.leave == play.frames[:1]
    frame = case.widget_frame(300, 261, 1.5)
    box = frame.screens["main"]
    inner = (box.x0 + 12, box.y0 + 12, box.x1 - 12, box.y1 - 12)
    for step in play.frames:
        assert step.size == base.size and step.crop(inner).tobytes() == base.crop(inner).tobytes()
        assert step.getpixel((3, 200))[:3] != base.getpixel((3, 200))[:3]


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

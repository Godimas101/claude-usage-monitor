"""Tests for the Starbase skin (usage_monitor/render/skins/starbase/, #62 to #65): four looks, one a variant. The shared suites
draw it too, as they find it in SKIN_CLASSES; here is what only Starbase has:

* every look, on every surface, in every state, at every scale: sizes, alpha, whole px, the variant's own colours, severities told by
  shape, contrast, strips, tray icons, options and the pointer;
* what each look alone is made of: Federation's outlined block, Empire's lattice, Republic's keystones, Dominion's mirror;
* what the four stand on (common.py): the words and readings a frame is made of, the board's edges, letters and fitting.

What gives way where words are long is in test_skin_starbase_fit.py. Text is read through the runs a look puts on its board
(starbase_looks.runs) and the picture under them (frame_layout), so the checks hold with whatever the words are. A look joins by
being there: the lists come from the looks whose module is found.
"""
from __future__ import annotations

import ast
import collections
import contextlib
import dataclasses
import importlib
import itertools
import json
import math
import re
import statistics
import time
import unicodedata
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageFilter

import budgets
import frame_layout
import starbase_looks
from starbase_looks import CLEAR, SCALES, SKIN, board_of, card, model, palette, strip, theme, tray, variant_of, view, widget, with_rows
from usage_monitor import i18n
from usage_monitor.data.models import ApiStatus
from usage_monitor.render import dump, engine
from usage_monitor.render.engine import mix
from usage_monitor.render.model import LAMP_KINDS, NO_INSETS, STALE_REFUSED, HoverPlay
from usage_monitor.render.skins import get_skin, starbase
from usage_monitor.render.skins.starbase import common, dominion, empire, republic
from usage_monitor.render.skins.starbase import federation as fed
from usage_monitor.render.skins.starbase.common import Palette, Type
from usage_monitor.themes import colour

LOOKS = starbase_looks.LANDED
HEIGHTS = (48, 40, 36, 32, 30)
STATES = dump.DUMP_STATE_NAMES
LANGUAGES = ("en", "fr", "es", "tr", i18n.PSEUDO)
SOURCES = tuple(sorted(Path(starbase.__file__).parent.glob("*.py")))
LEVELS = ("normal", "warning", "critical")
TRAY_SIZES = (16, 20, 24, 32)
DARK_BAR, LIGHT_BAR = "#202020", "#f3f3f3"

# The sizes at 100 %, as section 2.1 of the drawing recipe has them: the widget with 2, 3 and 4 rows, what a message adds, the hover
# card with 3 rows, then with the guard armed and holding, and the strip's plate by the taskbar's height.
WIDGETS = {"federation": (110, 142, 174), "empire": (143, 188, 233), "republic": (151, 200, 249), "dominion": (154, 215, 276)}
MESSAGES = {"federation": 22, "empire": 25, "republic": 25, "dominion": 23}
CARDS = {"federation": (192, 221, 237), "empire": (241, 276, 295), "republic": (248, 302, 317), "dominion": (281, 335, 349)}
STRIPS = {"federation": {48: (180, 32), 40: (180, 32), 36: (180, 32), 32: (155, 27), 30: (140, 25)},
          "empire": {48: (168, 32), 40: (168, 32), 36: (168, 32), 32: (141, 27), 30: (131, 25)},
          "republic": {48: (237, 32), 40: (237, 32), 36: (237, 32), 32: (199, 27), 30: (185, 25)},
          "dominion": {48: (184, 32), 40: (184, 32), 36: (184, 32), 32: (156, 27), 30: (144, 25)}}


def drawn_words(draw: Any) -> list[str]:
    return starbase_looks.words(draw)


def backing(draw: Any) -> Image.Image:
    """A frame without its words (and Empire's lattice): its shapes alone."""
    return frame_layout.drawn(draw).backing


def rgb(color: tuple[int, ...]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color[:3])


def count_changed(a: Image.Image, b: Image.Image) -> int:
    assert a.size == b.size
    return sum(1 for was, now in zip(a.getdata(), b.getdata()) if was != now)


def surfaces(look: str, shown: Any, scale: float = 1.0, opts: Any = None) -> dict[str, Any]:
    """Each surface's draw, by name: the widget, the hover card, and the strip on a taskbar of each of its three sizes."""
    found = {"widget": lambda: widget(look, shown, scale, opts)}
    if opts is None:
        found["card"] = lambda: card(look, shown, scale)
    return found | {f"strip{height}": lambda h=height: strip(look, shown, h, scale, opts) for height in (48, 32, 30)}


# ── The variants and their looks ──────────────────────────────────────────────

def test_each_variant_of_the_theme_has_its_look() -> None:
    assert isinstance(SKIN, starbase.StarbaseSkin) and SKIN.theme_id == theme().id == "starbase"
    assert tuple(starbase.LOOKS) == tuple(variant.id for variant in theme().variants) == tuple(WIDGETS)
    looks = [starbase.look_of(variant.id) for variant in theme().variants]
    assert None not in looks and len({type(look) for look in looks}) == 4


@pytest.mark.parametrize("look", LOOKS)
def test_each_look_tells_the_shared_tests_what_they_ask(look: str) -> None:
    facts = starbase_looks.facts(look)
    assert facts.LIMITS and len(facts.guard_boxes((0, 1))) == 3 and facts.boxes(budgets)
    assert facts.NOT_DRAWN | facts.TIGHT <= set(facts.LIMITS) and facts.tray_ground(palette(look)) is not None


def test_a_variant_without_a_look_is_drawn_plainly_and_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    """A variant whose module is not there is drawn by Nostromo's skin in the variant's colours: every surface works."""
    monkeypatch.setitem(starbase.LOOKS, "dominion", ("not_there_yet", "NotThereYet"))
    monkeypatch.setattr(starbase, "_looks", {})
    plain, variant = get_skin(None), variant_of("dominion")
    assert starbase.look_of("dominion") is None and starbase.look_of("no such variant") is None
    for state in ("normal3", "offline", "guard_hold_session"):
        shown = model(state)
        frame = SKIN.render_floating(shown, theme(), variant, 1.5)
        assert frame.tobytes() == plain.render_floating(shown, theme(), variant, 1.5).tobytes()
        assert frame.size == SKIN.floating_size(theme(), shown, 1.5, variant)
        assert SKIN.render_taskbar(shown, theme(), variant, 48, 1.0).height == 48
        assert SKIN.render_tooltip(shown, theme(), variant, 1.0).width > 0
        assert SKIN.render_tray_icon(shown, theme(), variant, 16).size == (16, 16)
        assert isinstance(SKIN.hover_frames(frame, "floating", 1.5), HoverPlay)


def test_a_look_that_fails_to_import_is_not_taken_for_a_missing_one(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(name: str) -> Any:
        raise ModuleNotFoundError("no module", name="something_else")

    monkeypatch.setattr(starbase, "_looks", {})
    monkeypatch.setattr(starbase.importlib, "import_module", broken)
    with pytest.raises(ModuleNotFoundError):
        starbase.look_of("federation")


# ── Colours ───────────────────────────────────────────────────────────────────

def quoted(node: ast.AST) -> bool:
    """A string written in the source, alone or in a tuple or list of them."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return any(quoted(item) for item in node.elts)
    return isinstance(node, (ast.Constant, ast.JoinedStr)) and isinstance(getattr(node, "value", ""), str)


def test_the_source_writes_no_hex_colour_no_opaque_colour_tuple_and_no_quoted_run() -> None:
    """What a reading of the source can catch: no "#rrggbb", no 4-tuple with an alpha of 255, and no quoted string handed to
    what measures or draws a run (text, seated, fit, fits, cut). A word that comes by a variable, or a colour with a lower
    alpha, gets past it: the flat-colour test and the catalog test hold those (a look's boxes are 4-tuples of numbers too)."""
    measured = {"text": 0, "seated": 0, "fits": 0, "cut": 0, "fit": 1}   # the method, and where its run is
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"""["']#[0-9a-fA-F]{3,8}["']""", source), path.name
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Tuple) and len(node.elts) == 4 and isinstance(node.elts[3], ast.Constant):
                assert node.elts[3].value != 255, (path.name, node.lineno)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in measured:
                at = measured[node.func.attr]
                assert not (len(node.args) > at and quoted(node.args[at])), (path.name, node.lineno)
    assert quoted(ast.parse("('PACE', x)").body[0].value) and not quoted(ast.parse("(x, y)").body[0].value)


def test_a_palette_has_the_variants_colours_and_no_other() -> None:
    pal = palette()
    assert rgb(pal.accent) == variant_of("federation").colors["accent"].lower() and pal.accent[3] == 255
    assert rgb(pal.ink) == theme().extras["variant_tokens"]["federation"]["ink"].lower()
    assert (pal.level("warning"), pal.level("critical"), pal.level("normal")) == (pal.warn, pal.alert, pal.ok)
    with pytest.raises(AttributeError, match="federation.*no colour 'hot_pink'"):
        pal.hot_pink  # noqa: B018


def own_colours(look: str, pal: Palette) -> set[tuple[int, ...]]:
    """The variant's tokens, and the two a look mixes of them: Empire's lattice on a dead link, and Republic's unlit tray key."""
    mixed = {"empire": [mix(pal.bg, pal.accent_alt, empire.DIMMED)],
             "republic": [mix(pal.surface, off, 0.35) for off in (pal.stale, pal.text_dim)]}.get(look, [])
    return {color[:3] for color in (*pal._colors.values(), *mixed)}


def flat_colours(image: Image.Image) -> set[tuple[int, ...]]:
    """The opaque colours of every px that is as all eight round it: what smoothing mixes at an edge is no flat colour."""
    same = None
    for band in image.split():
        even = ImageChops.difference(band.filter(ImageFilter.MaxFilter(3)), band.filter(ImageFilter.MinFilter(3)))
        same = even if same is None else ImageChops.lighter(same, even)
    return {pixel[:3] for pixel, uneven in zip(image.getdata(), same.getdata()) if not uneven and pixel[3] == 255}


@pytest.mark.parametrize("look", LOOKS)
def test_every_flat_colour_of_a_frame_is_the_variants_own(look: str) -> None:
    own = own_colours(look, palette(look))
    for state in STATES:
        for name, draw in surfaces(look, model(state)).items():
            assert flat_colours(backing(draw)) <= own, (state, name)
        assert flat_colours(tray(look, model(state), 32)) <= own, state


@pytest.mark.parametrize("lift", (0.0, common.HOVER_LIFTS[-1]))
@pytest.mark.parametrize("look", LOOKS)
def test_every_word_reads_on_what_it_is_drawn_on(look: str, lift: float, monkeypatch: pytest.MonkeyPatch) -> None:
    """WCAG AA for every run in every state, the large digits too: 4.5 to 1 on the one colour under it, with the plate, without
    it, where no word may stand on the desktop, and while the pointer has the frame lit."""
    real = starbase._ask
    monkeypatch.setattr(starbase, "_ask", lambda *args: dataclasses.replace(real(*args), lift=lift))
    weak = []
    for state in STATES:
        shown = model(state)
        bare = {f"bare {name}": draw for name, draw in surfaces(look, shown, opts=CLEAR).items()}
        for name, draw in (surfaces(look, shown) | bare).items():
            with starbase_looks.runs() as runs:
                draw()
            frame = frame_layout.drawn(draw)
            for run, placed in zip(runs, frame.runs, strict=True):
                [under] = frame_layout._under(placed, frame.backing)
                ratio = colour.contrast_ratio(rgb(run["color"]), under[:7]) if under != "clear" else 0.0
                if ratio < 4.5:
                    weak.append((state, name, run["text"], rgb(run["color"]), under, round(ratio, 2)))
    assert weak == []


# ── Every look, on every surface ──────────────────────────────────────────────

def off_the_outline(frame: Image.Image, reach: int) -> int:
    """How many half-clear px stand further than ``reach`` px from the desktop: a hole, or a colour that is not laid down."""
    alpha = frame.getchannel("A")
    clear = Image.new("L", (frame.width + 2, frame.height + 2), 255)                # the desktop goes on round the picture
    clear.paste(alpha.point(lambda value: 0 if value else 255), (1, 1))
    for _step in range(reach):
        clear = clear.filter(ImageFilter.MaxFilter(3))
    near = clear.crop((1, 1, frame.width + 1, frame.height + 1))
    return sum(1 for value, outside in zip(alpha.getdata(), near.getdata()) if 0 < value < 255 and not outside)


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_every_state_is_drawn_at_every_scale_at_the_size_the_look_says(look: str, scale: float) -> None:
    """Real alpha: cut corners that are clear, a body that is opaque, and half-clear px on the outline alone."""
    for state in STATES:
        shown = model(state)
        frame = widget(look, shown, scale)
        assert frame.size == SKIN.floating_size(theme(), shown, scale, variant_of(look)), state
        for name, draw in surfaces(look, shown, scale).items():
            image = draw()
            assert image.mode == "RGBA" and image.getchannel("A").getextrema() == (0, 255), (state, name)
            assert off_the_outline(image, 2) == 0, (state, name)
            assert draw().tobytes() == image.tobytes(), (state, name)                # the same ask, the same picture


@pytest.mark.parametrize("look", LOOKS)
def test_the_sizes_are_the_recipes(look: str) -> None:
    base = model("normal3")
    more = dataclasses.replace(base, rows=[*base.rows, dataclasses.replace(base.rows[2], key="scoped:other")])
    heights = tuple(widget(look, shown).height for shown in (model("normal2"), base, more))
    assert heights == WIDGETS[look] and {widget(look, shown).width for shown in (base, more)} == {300}
    for state in ("stale3", "offline3"):
        assert widget(look, model(state)).height == heights[1] + MESSAGES[look], state
    for state in ("paused3", "rate_limited3", "warning", "critical", "guard_armed", "guard_hold_session", "guard_hold_weekly"):
        assert widget(look, model(state)).height == heights[1], state
    assert tuple(card(look, model(state)).height for state in ("normal3", "guard_armed", "guard_hold_session")) == CARDS[look]
    assert card(look, base).width == 300


def test_the_widgets_size_without_the_variant_is_the_default_variants() -> None:
    """The four differ in size, and floating_size's variant may be left out: a caller that leaves it out gets the default
    variant's, as docs/UI_ARCHITECTURE.md says."""
    shown = model("normal3")
    assert theme().default_variant.id == "federation"
    assert SKIN.floating_size(theme(), shown, 1.0) == widget("federation", shown).size == (300, WIDGETS["federation"][1])
    assert {SKIN.floating_size(theme(), shown, 1.0, variant_of(look))[1] for look in LOOKS} == {WIDGETS[look][1] for look in LOOKS}


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_neither_a_severity_nor_the_guard_changes_a_size(look: str, scale: float) -> None:
    """Whatever the link is: armed, holding on one row, and holding on all of them with the longest time left."""
    held = model("guard_hold_session").guard
    marks = (model("guard_armed").guard, held, dataclasses.replace(held, over_keys=("session", "weekly", "scoped:fable"),
                                                                  resume_seconds=6 * 86400 + 23 * 3600))
    for state in ("normal3", "stale3", "offline3", "paused3", "rate_limited3"):
        size = widget(look, model(state), scale).size
        for mark in marks:
            assert widget(look, dataclasses.replace(model(state), guard=mark), scale).size == size, (state, mark.state)
        assert widget(look, with_rows(state, 100.0, 85.0, levels=("critical", "warning")), scale).size == size, state


@pytest.mark.parametrize("look", LOOKS)
def test_old_numbers_stay_and_lose_their_colour(look: str) -> None:
    """Stale is dimmed and never blanked: the percents are drawn, and no severity's colour is left in a row."""
    pal = palette(look)
    for state in ("stale3", "offline3", "rate_limited3"):
        shown = with_rows(state, 93.0, 80.0, levels=("critical", "warning"))
        said = view(shown, look=look)
        assert said.old and said.off(pal) == pal.stale
        for draw in (widget, card, strip):
            words = drawn_words(lambda: draw(look, shown))
            assert all(any(reading.whole.number in word for word in words) for reading in said.rows[:2]), (state, draw.__name__)
            frame = draw(look, shown)
            seen = {color[:3] for _count, color in frame.getcolors(1 << 20) if color[3] == 255}
            assert not seen & {pal.warn[:3], pal.alert[:3]} and pal.stale[:3] in seen, (state, draw.__name__)


@pytest.mark.parametrize("look", LOOKS)
def test_a_severity_is_a_shape_as_well_as_a_colour(look: str) -> None:
    """With one colour for ok, warn and alert, and no words, the three still differ: on the widget and the hover card by their
    plates, outlines and lamps, and on the strip and the tray icon, where no word helps, by a mark of their own."""
    plain = variant_of(look).colors["accent"]
    one = dataclasses.replace(variant_of(look), colors={**variant_of(look).colors, "ok": plain, "warn": plain, "alert": plain})
    shown = [with_rows("normal3", 60.0, 60.0, levels=(level, level)) for level in LEVELS]
    draws = {"widget": lambda each: backing(lambda: SKIN.render_floating(each, theme(), one, 1.0)),
             "card": lambda each: backing(lambda: SKIN.render_tooltip(each, theme(), one, 1.0)),
             "strip": lambda each: backing(lambda: SKIN.render_taskbar(each, theme(), one, 48, 1.0)),
             "low strip": lambda each: backing(lambda: SKIN.render_taskbar(each, theme(), one, 30, 1.0))}
    for name, draw in draws.items():
        normal, warning, critical = (draw(each) for each in shown)
        for a, b in ((normal, warning), (normal, critical), (warning, critical)):
            assert count_changed(a, b) >= 50, name
    for size in TRAY_SIZES:
        normal, warning, critical = (SKIN.render_tray_icon(each, theme(), one, size) for each in shown)
        for a, b in ((normal, warning), (normal, critical), (warning, critical)):
            assert count_changed(a, b) >= max(8, size * size // 32), size


# Words a view is made with that a look need not draw: a look takes those its recipe has a place for.
UNDRAWN = frozenset(f"widget.starbase.{name}" for name in ("guard.resumes", "guard.resumes_in", "guard.holding"))
# What stands in a frame and is no word of the skin's: numbers, the age whole or short, and a time.
FIGURES = re.compile(r"[\d.,%+−\u00a0 -]*|.* AGO|\d+ [SMHD]|(?:[A-Z]{3} )?[\d:]+ [AP]M")


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("look", LOOKS)
def test_every_word_comes_from_the_catalog_and_stands_in_a_box(look: str, language: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """In the pseudo-locale a word that is no key's shows: it has no brackets round it. Every key a look draws with is a key of one
    of its width budgets (tests/starbase_<variant>.py), so its translators are told the room. And no sample's word is cut."""
    read: set[str] = set()
    real = i18n.Catalog.text

    def text(self: Any, key: str, *args: Any, **kwargs: Any) -> Any:
        read.add(key)
        return real(self, key, *args, **kwargs)

    monkeypatch.setattr(i18n.Catalog, "text", text)
    for state in STATES:
        for draw in (widget, card, strip):
            words = drawn_words(lambda: draw(look, model(state, language)))
            assert language == i18n.PSEUDO or not any(common.ELLIPSIS in word for word in words), (state, words)
            for index, word in enumerate(words if language == i18n.PSEUDO else ()):
                before = "".join(words[:index])                                     # a wrapped text's bracket is a line before
                assert word[0] == "[" or FIGURES.fullmatch(word) or before.count("[") > before.count("]"), (state, word)
    boxed = {key for box in budgets.BOXES if f".{look}_" in box.id for key in box.keys}
    assert {key for key in read if key.startswith("widget.starbase.")} - boxed <= UNDRAWN


def test_every_word_of_the_theme_is_drawn_by_a_look() -> None:
    """No key is left over: each stands in a box of a look that draws it."""
    boxed = {key for box in budgets.BOXES if box.id.startswith("starbase.") for key in box.keys}
    assert {key for key in i18n.load_catalog("en").own() if key.startswith("widget.starbase.")} == boxed


@pytest.mark.parametrize("look", LOOKS)
def test_the_hover_card_says_each_row_to_a_tenth_with_its_reset_and_pace(look: str) -> None:
    shown = with_rows("normal3", 38.44, 52.0, 4.5)
    said, runs = view(shown, look=look), drawn_words(lambda: card(look, shown))
    together, drawn = "".join(runs), " ".join(runs)
    assert [reading.exact.number + reading.exact.tenth for reading in said.rows] == ["38.4", "52", "4.5"]
    assert all(figure in together for figure in ("38.4", "4.5")) and "52" in together and "52.0" not in together
    for reading in said.rows:
        assert reading.clock in drawn and any(pace in drawn for pace in reading.paces), reading.key


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_frames_fill_their_box_so_there_is_no_margin(look: str, scale: float) -> None:
    """content_insets is none for all four, and that is the truth: the visible card reaches every side of the picture."""
    for draw, surface in ((widget, "floating"), (card, "tooltip")):
        frame = draw(look, model("normal3"), scale)
        solid = frame.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
        assert solid.getbbox() == (0, 0, *frame.size), surface
        assert SKIN.content_insets(surface, theme(), model("normal3"), scale) == NO_INSETS


@pytest.mark.parametrize("look", LOOKS)
def test_odd_numbers_are_drawn_too(look: str) -> None:
    """No rows, one row, no reading, not a number, over 100 and under 0: drawn, and a missing number is "--"."""
    base = model("normal3")
    for rows in ([], list(base.rows[:1])):
        assert widget(look, dataclasses.replace(base, rows=rows)).size == widget(look, model("normal2")).size
    for percent, text in ((None, "--"), (math.nan, "--"), (math.inf, "--"), (-3.0, "0%"), (412.0, "412%"), (99.6, "100%")):
        shown = with_rows("normal3", percent)
        words = drawn_words(lambda: (widget(look, shown), strip(look, shown)))
        assert text in words or text[:-1] in words, percent                         # a look may set the sign on its own
        card(look, shown), tray(look, shown, 16)


@pytest.mark.parametrize("look", LOOKS)
def test_a_frame_is_drawn_fast_enough(look: str) -> None:
    """Loose, about five times what it takes: a widget that is drawn again, and one whose numbers changed, at 150 %."""
    shown = [with_rows("normal3", float(percent)) for percent in (38, 41, 47, 52, 58)]
    widget(look, shown[0], 1.5)
    took = []
    for each in (*shown, *shown):
        start = time.perf_counter()
        widget(look, each, 1.5)
        took.append(time.perf_counter() - start)
    assert sorted(took)[len(took) // 2] < 0.06


# ── What one look alone is made of ────────────────────────────────────────────

@pytest.mark.parametrize("scale", SCALES)
def test_federations_critical_row_has_an_outline_and_its_numbers_stand_on_blocks(scale: float) -> None:
    pal, frame = palette(), backing(lambda: widget("federation", with_rows("critical", 96.0, 52.0), scale))
    board = board_of(scale=scale)

    def at(x: float, y: float) -> tuple[int, ...]:
        return frame.getpixel((board.edge(x), board.edge(y)))

    block, top, pitch = fed.WIDGET.block, fed.ROW_TOP, fed.WIDGET.pitch
    assert at(block + 20, top + 13) == pal.alert and at(block + 20, top + pitch + 13) == pal.ok
    assert at(block - 3, top + 13) == pal.alert and at(block - 3, top + pitch + 13) == pal.bg     # the outline round the first alone
    assert at(13, 60) == pal.chrome_4 and at(60, 4) == pal.accent_alt and at(60, 30) == pal.bg    # the two arms of the elbow


@pytest.mark.parametrize("scale", SCALES)
def test_empires_field_has_a_quiet_lattice_in_a_red_frame(scale: float) -> None:
    """The lattice is the field's, not the words': at most 2 to 1 on it, and no word's colour under 3 to 1 on a line of it. It goes
    with the plate, and dims with the link, as the red frame does."""
    pal = palette("empire")

    def lines(shown: Any, opts: Any = None) -> set[tuple[int, ...]]:
        frame = widget("empire", shown, scale, opts)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(empire, "_lattice", lambda *_args: None)
            plain = widget("empire", shown, scale, opts)
        return {now for was, now in zip(plain.getdata(), frame.getdata()) if was == pal.bg and now != was}

    live, down = lines(model("normal3")), lines(model("stale3"))
    assert pal.accent_alt in live and mix(pal.bg, pal.accent_alt, empire.DIMMED) in down and pal.accent_alt not in down
    assert lines(model("normal3"), CLEAR) == set()
    assert colour.contrast_ratio(rgb(pal.accent_alt), rgb(pal.bg)) <= 2.0
    for state in STATES:
        with starbase_looks.runs() as runs:
            frame = frame_layout.drawn(lambda: widget("empire", model(state)))
        line = pal.accent_alt if not model(state).stale else mix(pal.bg, pal.accent_alt, empire.DIMMED)
        for run, placed in zip(runs, frame.runs, strict=True):
            if frame_layout._under(placed, frame.backing) == {rgb(pal.bg) + "ff"}:
                assert colour.contrast_ratio(rgb(run["color"]), rgb(line)) >= 3.0, (state, run["text"])
    for state, red in (("normal3", pal.border), ("stale3", pal.border_dim)):
        frame = widget("empire", model(state), scale)
        assert frame.getpixel((0, frame.height // 2)) == frame.getpixel((frame.width // 2, 1)) == red, state


@pytest.mark.parametrize("scale", SCALES)
def test_republics_keystones_are_wide_at_the_head_then_at_the_foot(scale: float) -> None:
    """On the hover card each percent stands in a keystone, and every second one is the other way up. The plate is wide at its
    head, and nothing is left beside its slanted sides."""
    pal, board = palette("republic"), board_of("republic", scale)
    frame = backing(lambda: card("republic", with_rows("normal3", 93.0, 93.0, levels=("critical", "critical"))))
    assert scale != 1.0 or frame.width == 300
    frame = backing(lambda: card("republic", with_rows("normal3", 93.0, 93.0, levels=("critical", "critical")), scale))

    def left_edge(y: float) -> int:
        """The first px of the keystone's outline on a level line, from the gauge on."""
        row = board.edge(y)
        return next(x for x in range(board.edge(198), frame.width) if frame.getpixel((x, row)) == pal.alert)

    top, pitch = republic.ROW_TOP, republic.CARD.pitch
    for index, way in ((0, 1), (1, -1)):
        head, foot = (left_edge(top + pitch * index + y) for y in (6, 51))
        assert (foot - head) * way >= 2 * scale, index
    alpha = frame.getchannel("A")
    assert alpha.getpixel((board.edge(republic.SLOPE / 4), frame.height - 2)) == 0 and alpha.getpixel((board.edge(3), 1)) == 255


@pytest.mark.parametrize("scale", SCALES)
def test_republics_rate_limit_lamp_is_ten_px_and_meets_the_keys_foot(scale: float) -> None:
    """Down the lamp's middle: the key's top line, black, the lamp's top line at 11, black to 16, then stale without a break
    to the key's foot. The 8 px lamp the recipe once gave stopped at 19 and left black under it."""
    pal, shown = palette("republic"), model("rate_limited3")
    head = republic.fit_head(board_of("republic"), view(shown, look="republic"))
    image = widget("republic", shown, scale).convert("RGB")
    x = int((republic.HEAD_RIGHT - head.word_width + 15) * scale)        # the lamp's middle; its slant keeps this column inside
    rows = range(round(9 * scale), round(22 * scale))
    stale = [y for y in rows if image.getpixel((x, y)) == pal.stale[:3]]
    assert stale, "no lamp"
    top, fill = stale[0], [y for y in stale if y >= round(13 * scale)]
    assert abs(top - 11 * scale) <= 1, (scale, stale)
    assert abs(fill[0] - 16 * scale) <= 1, (scale, stale)
    assert fill == list(range(fill[0], round(22 * scale))), (scale, stale)     # whole down to the key's foot line


def _red_shapes(image: Image.Image) -> list[list[tuple[int, int]]]:
    """The red shapes of a picture, 8-connected, of 15 device px or more: a px is red where, over black, its red is over 70 and
    half as much again as its green and its blue."""
    pixels, (width, height) = image.convert("RGBA").load(), image.size
    todo = set()
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if r * a > 70 * 255 and r > 1.5 * g and r > 1.5 * b:
                todo.add((x, y))
    shapes = []
    while todo:
        queue = [todo.pop()]
        shape = list(queue)
        while queue:
            x, y = queue.pop()
            for near in ((x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                if near in todo:
                    todo.discard(near)
                    shape.append(near)
                    queue.append(near)
        if len(shape) >= 15:
            shapes.append(shape)
    return shapes


@pytest.mark.parametrize("scale", SCALES)
def test_republics_hold_key_stands_clear_of_the_keystone_beside_it(scale: float) -> None:
    """While the guard holds, the strip's red hold key (5.6: key(W−30.5, 8, 17, 16), barred by key(W−26, 14.5, 8, 3)) stands
    2 device px or more clear of every other red shape, at every taskbar height: with the week held that is 7D's keystone,
    beside it. The recipe's first key, 3 px wider to the left, came within 1 px of it and read as one shape with it (#73)."""
    for state in ("guard_hold_weekly", "guard_hold_session"):
        for height in dump.TASKBAR_HEIGHTS_AT_1X:
            shapes = _red_shapes(strip("republic", model(state), height, scale))
            hold = max(shapes, key=lambda shape: max(x for x, _ in shape))
            left: dict[int, int] = {}
            for x, y in hold:
                left[y] = min(x, left.get(y, x))
            assert max(x for x, _ in hold) - min(left.values()) <= (17 + 16 * republic.LEAN + 2) * scale, (state, height)
            rest = [point for shape in shapes if shape is not hold for point in shape]
            if state == "guard_hold_weekly":
                assert rest, height             # 7D's keystone
            gaps = [max(abs(x - u), abs(y - v)) - 1 for u, v in rest for y, x in left.items()]
            assert min(gaps, default=99) >= 2, (state, height, min(gaps))


@pytest.mark.parametrize("scale", SCALES)
def test_dominions_two_halves_mirror_each_other(scale: float) -> None:
    """Below the head all but the words is one half and its mirror image, to the px, at every scale; on the strip too, where the
    two windows read the same."""
    board = board_of("dominion", scale)
    even = [with_rows(state, 60.0, 60.0, 60.0) for state in ("normal3", "warning", "critical", "stale3", "paused3", "guard_hold_session")]
    even += [with_rows("normal3", 60.0, 60.0, levels=(level, level)) for level in LEVELS]
    for shown in even:
        for draw in (widget, card):
            frame = backing(lambda: draw("dominion", shown, scale))
            body = frame.crop((0, board.edge(dominion.HEAD_FOOT), *frame.size))
            assert body.tobytes() == body.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes(), draw.__name__
        if shown.rows[0].severity == shown.rows[1].severity and shown.guard is None:
            for height in (48, 32, 30):
                frame = backing(lambda: strip("dominion", shown, height, scale))
                assert frame.tobytes() == frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes(), height


# ── Words in their plates ─────────────────────────────────────────────────────

PLATE_SCALES = (1.0, 1.25, 1.5, 2.0)
PLATE_LANGUAGES = ("en", "fr", "es", "tr")
GROUNDS = {"federation": "bg", "empire": "bg", "republic": "surface", "dominion": "surface"}    # what the words stand on, unboxed
# The look functions a run is told it was drawn in (the innermost); one that draws none of them, a strip's key or number, is "strip"
DRAWN_IN = {"federation": ("_head", "_say", "_first_line", "_row", "_frame", "_guard"),
            "empire": ("_head", "_say", "_first_line", "_guard", "_strip_item"),
            "republic": ("_head", "_say", "_first_line", "_guard", "_reading"),
            "dominion": ("_head", "_say", "_row", "_reading", "_pace", "_guard", "_strip_half")}
# Words on the ground that stand in a box drawn round them, by the look function that draws them: Empire's head line in its black
# band and its guard foot in the bar under the hover card's rail, Dominion's head line in its screen, Republic's guard panel, and a
# critical reading in Republic's keystone (its runs are in the alert colour; a calm reading stands free)
FRAMED = {("empire", "_head"), ("empire", "_guard"), ("dominion", "_head"), ("republic", "_guard"), ("republic", "_reading")}
# The boxes whose words the skin works out (common.Board.centred, and Board.across for Republic's keys): within half a device px of
# the middle, and a tenth for the measure's own rounding. Every other box keeps a recipe's baseline (Dominion's every one, as
# approved at 100 %, Federation's head, message and guard pills, Empire's strip plate, Republic's keys up and down): the board
# rounds its two edges and the baseline to whole device px, so such a word may land a device px off the middle, and a tenth of a
# logical px more is the recipe's own rounding
CENTRED = {"federation": {"_first_line", "_row", "_frame", "strip"}, "empire": {"_head", "_say", "_first_line", "_guard"},
           "republic": {"_guard", "_reading"}, "dominion": set()}
ACROSS = {"strip", "_first_line", "_head"}      # Republic's keys whose word stands by its ink in the key's middle
CLOSE = 0.6
# The letters a run is centred by: plain capitals and figures, a capital with a mark as the capital (common.Board.centred)
CENTRED_BY = frozenset("ABCDEFGHIKLMNOPRSTUVWXYZ0123456789")


def plate_samples(language: str) -> Iterator[tuple[str, Any]]:
    """The samples that have plates, in a language: critical, the guard armed and holding, and a message on one line (stale) and on
    two where the language breaks it (a refused sign-in, French)."""
    for state in ("critical", "guard_armed", "guard_hold_session", "guard_hold_weekly", "stale"):
        yield state, model(state, language)
    yield "refused", dataclasses.replace(model("stale", language), stale_reason=STALE_REFUSED)


@dataclasses.dataclass
class Laid:
    """A run as a board lays it: its words, type, colour and alignment, its baseline's device row, its ink (coverage at device px x,
    y), and the look function it was drawn in, with which call of it."""
    board: common.Board
    text: str
    type: Type
    color: tuple[int, ...]
    align: str
    base: int
    ink: Image.Image
    x: int
    y: int
    inside: tuple[str, int]

    @property
    def marked(self) -> bool:
        """Whether a letter of it has a mark (É, Ş, İ): seat then keeps the mark in the room, which may move the run off the middle."""
        return any(len(unicodedata.normalize("NFD", ch)) > 1 for ch in self.text)


@contextlib.contextmanager
def laying(look: str) -> Iterator[list[Laid]]:
    """While open, every run a board is given, its ink kept off the picture (frame_layout's backing), so a finished picture is what
    the words stand on; Empire's lattice is left out of it, as quiet as the field."""
    module = importlib.import_module(f"usage_monitor.render.skins.starbase.{look}")
    real_text, real_lay, lattice = common.Board.text, common.Board._lay, empire._lattice
    found: list[Laid] = []
    inside: list[tuple[str, int]] = []
    calls = itertools.count()

    def text(self: Any, words: str, x: float, baseline: float, type_: Any, color: Any, align: str = "left") -> float:
        made: list[tuple[Image.Image, int, int]] = []
        common.Board._lay = lambda _board, mask, at_x, at_y, _color: made.append((mask, at_x, at_y))  # type: ignore[method-assign]
        try:
            width = real_text(self, words, x, baseline, type_, color, align)
        finally:
            common.Board._lay = real_lay  # type: ignore[method-assign]
        for mask, at_x, at_y in made:
            found.append(Laid(self, engine.drawn(words), type_, color, align, self.edge(baseline), mask, at_x, at_y,
                              inside[-1] if inside else ("strip", -1)))
        return width

    def traced(name: str, real: Callable[..., Any]) -> Callable[..., Any]:
        def call(*args: Any, **kwargs: Any) -> Any:
            inside.append((name, next(calls)))
            try:
                return real(*args, **kwargs)
            finally:
                inside.pop()
        return call

    saved = {name: getattr(module, name) for name in DRAWN_IN[look]}
    common.Board.text, empire._lattice = text, lambda *_args: None  # type: ignore[method-assign]
    for name in saved:
        setattr(module, name, traced(name, saved[name]))
    try:
        yield found
    finally:
        common.Board.text, empire._lattice = real_text, lattice  # type: ignore[method-assign]
        for name, real in saved.items():
            setattr(module, name, real)


def capitals(board: common.Board, text: str, type_: Type) -> tuple[float, float] | None:
    """How far a run's plain capitals and figures (CENTRED_BY) reach over its baseline and under it, in device px: a mark, a sign
    or a tail does not count. None for a run that has none, as a reading's % drawn on its own."""
    face, size = board.faces[type_.weight], type_.size * board.k
    plain = [unicodedata.normalize("NFD", ch)[:1] for ch in engine.drawn(text)]
    letters = [common._letter(face, ch) for ch in plain if ch in CENTRED_BY]
    if not letters:
        return None
    return max(top for *_rest, top, _foot in letters) * size, max(foot for *_rest, foot in letters) * size


def capitals_band(run: Laid) -> tuple[float, float] | None:
    """The device rows a laid run's plain capitals and figures reach from and to."""
    reach = capitals(run.board, run.text, run.type)
    return None if reach is None else (run.base - reach[0], run.base + reach[1])


def ink_columns(run: Laid) -> list[int]:
    solid = run.ink.point(lambda value: 255 if value >= 128 else 0)
    return [run.x + i for i in range(solid.width) if solid.crop((i, 0, i + 1, solid.height)).getbbox()]


def colour_under(run: Laid, row: int) -> tuple[int, ...] | None:
    """The colour of the picture under the run's ink on ``row``."""
    image, solid = run.board.image, run.ink.point(lambda value: 255 if value >= 128 else 0)
    found = collections.Counter(image.getpixel((run.x + i, row)) for i in range(solid.width)
                                if 0 <= row - run.y < solid.height and solid.getpixel((i, row - run.y))
                                and 0 <= run.x + i < image.width and 0 <= row < image.height)
    return found.most_common(1)[0][0] if found else None


def box_of(image: Image.Image, columns: list[int], row: int, colour: tuple[int, ...]) -> tuple[float, float] | None:
    """The top and foot of ``colour`` up and down from ``row`` under ``columns``: the median of the columns, so the slanted end of a
    plate, or a mark drawn on it (Empire's pace), does not count."""
    px, tops, foots = image.load(), [], []
    for x in columns:
        if not (0 <= x < image.width) or px[x, row] != colour:
            continue
        top = foot = row
        while top > 0 and px[x, top - 1] == colour:
            top -= 1
        while foot + 1 < image.height and px[x, foot + 1] == colour:
            foot += 1
        tops.append(top)
        foots.append(foot + 1)
    return (statistics.median(tops), statistics.median(foots)) if tops else None


def share(pixel: tuple[int, ...], colour: tuple[int, ...], beyond: tuple[int, ...]) -> float:
    """How much of a smoothed edge's px ``colour`` covers, between it and what lies ``beyond`` the edge."""
    reach = [a - b for a, b in zip(colour[:3], beyond[:3])]
    whole = sum(value * value for value in reach)
    if whole < 300:                                     # too alike to tell
        return 0.0
    return max(0.0, min(1.0, sum((p - b) * r for p, b, r in zip(pixel[:3], beyond[:3], reach)) / whole))


def across(run: Laid, colour: tuple[int, ...], rows: range) -> float | None:
    """How far a run on a slanted key stands left of the key's middle, in device px (right is under 0): row by row, as both the
    key and its italic letters lean, from the ink's ends to the key's edges in the same row, each to the share of a px it covers.
    The picture holds no words (laying), so the key's colour runs on under them."""
    image, found = run.board.image, []
    px = image.load()
    for row in rows:
        if not 0 <= row - run.y < run.ink.height:
            continue
        line = [run.ink.getpixel((i, row - run.y)) for i in range(run.ink.width)]
        lit = [i for i, value in enumerate(line) if value]
        if not lit:
            continue
        left, right = run.x + lit[0] + 1 - line[lit[0]] / 255, run.x + lit[-1] + line[lit[-1]] / 255
        edge_left = edge_right = run.x + (lit[0] + lit[-1]) // 2
        if not 0 <= edge_left < image.width or px[edge_left, row] != colour:
            continue
        while edge_left > 0 and px[edge_left - 1, row] == colour:
            edge_left -= 1
        while edge_right + 1 < image.width and px[edge_right + 1, row] == colour:
            edge_right += 1
        if edge_left < 2 or edge_right + 2 >= image.width:
            continue
        key_left = edge_left - share(px[edge_left - 1, row], colour, px[edge_left - 2, row])
        key_right = edge_right + 1 + share(px[edge_right + 1, row], colour, px[edge_right + 2, row])
        found.append(((key_right - right) - (left - key_left)) / 2)
    return statistics.fmean(found) if found else None


def placed_words(look: str, draw: Callable[[], Any], scale: float) -> list[tuple[str, str, float, float]]:
    """(where, the words, how far they stand off their box's middle in device px, how far they may): up and down for the words on a
    plate (a fill of a colour that is not the look's ground) and for the FRAMED ones, the lines of one call in one box as one
    block; across too for Republic's keys. Positive is high, or left. A word with a mark is held across alone: up and down, seat
    keeps its mark in the room (test_a_mark_over_or_under_a_letter_stays_in_its_block)."""
    pal = palette(look)
    ground = getattr(pal, GROUNDS[look])
    loose = 1 + 0.1 * scale

    def bound(name: str) -> float:
        return CLOSE if name in CENTRED[look] else loose

    with laying(look) as runs:
        draw()
    found: list[tuple[str, str, float, float]] = []
    blocks: dict[tuple[tuple[str, int], tuple[int, ...]], list[Laid]] = {}       # by call and by what they stand on
    guard: dict[tuple[str, int], list[Laid]] = {}
    for run in runs:
        band = capitals_band(run)
        if band is None:
            continue
        top, foot = band
        middle = int((top + foot) / 2)
        colour = colour_under(run, middle)
        if colour is None:
            continue
        name = run.inside[0]
        if (look, name) == ("empire", "_guard"):
            guard.setdefault(run.inside, []).append(run)        # the plate's words and the facts beside and under it: one block
        if colour == ground:
            if (look, name) in FRAMED and (name != "_reading" or run.color == pal.alert) and (look, name) != ("empire", "_guard"):
                blocks.setdefault((run.inside, colour), []).append(run)
            continue                    # else free words
        if look == "empire" and colour in (pal.border, pal.border_dim):
            continue                    # Empire's name: its tab's red is the frame's top band too (#73 kept it)
        blocks.setdefault((run.inside, colour), []).append(run)
        if look == "republic" and name in ACROSS and run.align != "right":        # the status word keeps its place (5.4, item 6)
            offset = across(run, colour, range(math.ceil(top), math.floor(foot)))
            if offset is not None:
                found.append(("across its key", run.text, offset, CLOSE))
    for ((name, _call), colour), block in blocks.items():
        where = "on a plate" if colour != ground else f"in its box ({name})"
        bands = [capitals_band(run) for run in block]
        one_line = all(a[0] < b[1] and b[0] < a[1] for a in bands for b in bands)       # type: ignore[index]
        # The runs of a line each in its box; lines under each other as one block
        for runs_, (top, foot) in (zip(([run] for run in block), bands) if one_line else         # type: ignore[arg-type]
                                   [(block, (min(band[0] for band in bands), max(band[1] for band in bands)))]):   # type: ignore[index]
            if any(run.marked for run in runs_):
                continue
            box = box_of(block[0].board.image, [x for run in runs_ for x in ink_columns(run)], int((top + foot) / 2), colour)
            if box is not None:
                found.append((where, " / ".join(run.text for run in runs_), (box[0] + box[1] - top - foot) / 2, bound(name)))
    for block in guard.values():
        if any(run.marked for run in block):
            continue
        # The bar under the rail, read right of every word (they end at 288)
        bands = [capitals_band(run) for run in block]
        top, foot = min(band[0] for band in bands), max(band[1] for band in bands)       # type: ignore[index]
        box = box_of(block[0].board.image, [block[0].board.edge(291)], int((top + foot) / 2), ground)
        if box is not None:
            found.append(("in the guard's bar", " / ".join(run.text for run in block), (box[0] + box[1] - top - foot) / 2, CLOSE))
    return found


@pytest.mark.parametrize("scale", PLATE_SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_words_stand_in_the_middle_of_their_plate(look: str, scale: float) -> None:
    """Every word on a plate has as much plate over its capitals as under them, and so has a line in a band, a ring or a screen
    drawn round it: Chris's 91% in Empire's held weekly row stood 3 px high in its plate (#73). Where the skin works the baseline
    out (CENTRED) that holds to half a device px; a box set by a recipe's numbers may land a device px off. Republic's italic words
    stand in the middle of their slanted keys across as well, by their ink, in every language. In the samples that have plates
    (plate_samples), in English, French, Spanish and Turkish."""
    found = []
    for language in PLATE_LANGUAGES:
        for state, shown in plate_samples(language):
            for surface, draw in surfaces(look, shown, scale).items():
                for where, words, offset, most in placed_words(look, draw, scale):
                    if abs(offset) > most + 1e-6:
                        found.append(f"{language} {state} {surface}: {words} {where} {offset:+.2f} px (at most {most:.2f})")
    assert found == []


@pytest.mark.parametrize("scale", PLATE_SCALES)
def test_empires_head_plate_stands_in_the_middle_of_its_band(scale: float) -> None:
    """Empire's GUARD and HOLD plate in the head stands in the middle of the black band between the frame's top band and the rail
    (4.2, the usage guard: y 10.5 to 25.5 in the band's 7 to 29), as the head's age, word and lamp do: half a device px at most,
    whatever the two round to. Read in the column a device px into the plate's straight top, before its words."""
    pal = palette("empire")
    for state, fill in (("guard_armed", pal.track), ("guard_hold_session", pal.alert)):
        image = widget("empire", model(state), scale)
        px, head = image.load(), math.floor(29 * scale)
        spots = [(x, y) for y in range(head) for x in range(image.width // 2, image.width) if px[x, y][:3] == fill[:3]]
        assert spots, state
        left, top = min(x for x, _y in spots), min(y for _x, y in spots)
        column = next(x for x in range(left, image.width) if px[x, top][:3] == fill[:3]) + 1
        plate = [y for y in range(head) if px[column, y][:3] == fill[:3]]
        above = [y for y in range(plate[0]) if px[column, y][:3] != pal.bg[:3]]
        below = [y for y in range(plate[-1] + 1, image.height) if px[column, y][:3] != pal.bg[:3]]
        band = (max(above) + 1, min(below))
        assert plate == list(range(plate[0], plate[-1] + 1)), state             # one plate, whole in this column
        assert abs((plate[0] + plate[-1] + 1) / 2 - sum(band) / 2) <= 0.5 + 1e-6, (state, plate[0], plate[-1] + 1, band)


# ── The strip ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_strip_fits_every_taskbar_and_keeps_its_width(look: str, scale: float) -> None:
    """As tall as the taskbar, the plate inside it and whole, at every height and scale; and neither a severity, nor the link, nor
    the guard makes it wider or narrower."""
    for height in (*HEIGHTS, 28, 24, 20):
        widths = {}
        for state in STATES:
            frame = strip(look, with_rows(state, 91.0, 88.0), height, scale)
            assert frame.height == round(height * scale), (state, height)
            left, top, right, bottom = frame.getchannel("A").getbbox()
            assert (left, right) == (0, frame.width), (state, height)
            assert abs(top - (frame.height - bottom)) <= 1, (state, height)          # in the middle, a px left over under it
            widths[state] = frame.width
        assert len(set(widths.values())) == 1, (height, widths)
        full = strip(look, with_rows("normal3", 100.0, 100.0), height, scale)
        assert full.height == round(height * scale) and full.width >= frame.width, height


@pytest.mark.parametrize("look", LOOKS)
def test_the_strips_plate_is_the_recipes_and_its_own(look: str) -> None:
    """Its size at every taskbar's height, and dark enough to read on either taskbar: what is lit reads on it, so nothing has to
    read on the taskbar. Without the plate it keeps its size."""
    for height in HEIGHTS:
        plate = strip(look, model("normal3"), height)
        _left, top, _right, bottom = plate.getchannel("A").getbbox()
        assert (plate.width, bottom - top) == STRIPS[look][height], height
        assert sum(1 for value in plate.getchannel("A").getdata() if value == 255) > 0.8 * plate.width * (bottom - top), height
        assert strip(look, model("normal3"), height, opts=CLEAR).size == plate.size, height
    assert colour.contrast_ratio(rgb(palette(look).surface), LIGHT_BAR) >= 8.0


# ── The tray icon ─────────────────────────────────────────────────────────────

# Paused over a critical reading, Dominion's icon differs from the live one in the gap in its slot alone, as it was approved
# (section 7 of the drawing recipe); every other pair clears the margin tests/test_skin_states.py asks at a low reading.
PAUSED_OVER_CRITICAL = {16: 8, 20: 8, 24: 12, 32: 24}


@pytest.mark.parametrize("look", LOOKS)
def test_the_tray_icon_is_whole_pixels_at_every_size(look: str) -> None:
    for size in (8, 12, 16, 18, 20, 24, 28, 32, 40, 48, 64):
        for state in STATES:
            icon = tray(look, model(state), size)
            assert icon.size == (size, size) and set(icon.getchannel("A").getdata()) == {0, 255}, (size, state)
            assert tray(look, model(state), size).tobytes() == icon.tobytes(), (size, state)


@pytest.mark.parametrize("size", TRAY_SIZES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_tray_icon_tells_the_links_states_apart_over_any_reading(look: str, size: int) -> None:
    """The shared suite compares them at a low reading; here also over a warning, over a critical one and at 100 %."""
    least = max(8, size * size // 32)
    for percent, level in ((20.0, "normal"), (60.0, "normal"), (80.0, "warning"), (93.0, "critical"), (100.0, "critical")):
        icons = {lamp: tray(look, with_rows("normal3", percent, levels=(level,), status=status, stale=lamp not in ("live", "paused")),
                            size) for status, lamp in LAMP_KINDS.items()}
        lamps = list(icons)
        assert set(lamps) == {"live", "paused", "stale", "offline", "limited", "loading"}
        for index, a in enumerate(lamps):
            for b in lamps[index + 1:]:
                few = look == "dominion" and level == "critical" and {a, b} == {"live", "paused"}
                assert count_changed(icons[a], icons[b]) >= (PAUSED_OVER_CRITICAL[size] if few else least), (percent, a, b)


@pytest.mark.parametrize("look", LOOKS)
def test_a_dead_link_takes_the_severity_out_of_the_tray_icon(look: str) -> None:
    """Not live wins: an old 93 % is a grey icon with the link's mark, neither the colour nor the shape of its severity; and no
    icon marks a hold."""
    pal = palette(look)
    for size in TRAY_SIZES:
        for state in ("stale3", "offline3", "rate_limited3"):
            icon = tray(look, with_rows(state, 93.0, levels=("critical",)), size)
            seen = {pixel[:3] for pixel in icon.getdata()}
            assert not seen & {pal.alert[:3], pal.warn[:3], pal.ok[:3]} and pal.stale[:3] in seen, (size, state)
            for level in ("warning", "normal"):
                assert icon.tobytes() == tray(look, with_rows(state, 93.0, levels=(level,)), size).tobytes(), (size, state, level)
        held = model("guard_hold_session")
        assert tray(look, held, size).tobytes() == tray(look, dataclasses.replace(held, guard=None), size).tobytes(), size


@pytest.mark.parametrize("look", LOOKS)
def test_the_tray_icon_is_a_gauge(look: str) -> None:
    """More usage, more lit: none at 0, some at 1 %, and more for a higher percent."""
    ok = palette(look).ok[:3]
    for size in (16, 32):
        lit = [sum(1 for pixel in tray(look, with_rows("normal3", percent), size).getdata() if pixel[:3] == ok)
               for percent in (0.0, 1.0, 25.0, 50.0, 75.0, 100.0)]
        assert lit == sorted(lit) and len(set(lit)) == len(lit), (size, lit)


@pytest.mark.parametrize("size", TRAY_SIZES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_tray_icon_reads_on_both_taskbars(look: str, size: int) -> None:
    """It stands on an opaque dark plate of its own, which a light taskbar sets off and a dark one leaves as dark as it is: what is
    lit stands 3 to 1 off the plate, and off a dark taskbar. What is dark on purpose (the empty gauge, a structure's dim parts) is
    named by the look (tray_ground)."""
    pal = palette(look)
    ground = {color[:3] for color in (pal.bg, pal.track, *starbase_looks.facts(look).tray_ground(pal))}
    plates = [pal.surface if look in ("republic", "dominion") else pal.bg]
    assert all(colour.contrast_ratio(rgb(plate), LIGHT_BAR) >= 8.0 for plate in plates)
    for state in STATES:
        for shown in (model(state), with_rows(state, 60.0) if model(state).rows[0].percent is not None else model(state)):
            lit = {pixel[:3] for pixel in tray(look, shown, size).getdata() if pixel[3]} - ground
            for under in (*map(rgb, plates), DARK_BAR):
                assert lit and min(colour.contrast_ratio(rgb(each), under) for each in lit) >= 3.0, (state, under)


@pytest.mark.parametrize("look", tuple(starbase.LOOKS))
def test_a_tray_icon_too_small_to_read_is_refused(look: str) -> None:
    for size in (0, 1, common.TRAY_MIN - 1):
        with pytest.raises(ValueError, match="at least 8 px"):
            tray(look, model("normal3"), size)


# ── The options and the pointer ───────────────────────────────────────────────

@pytest.mark.parametrize("look", LOOKS)
def test_the_options_take_the_plate_and_nothing_else(look: str) -> None:
    """Flat colour and no animation: text_fx, reduce_motion and the blink phase change no frame. transparent_bg takes the plate
    away, keeps the size and keeps every word. The hover card has no options."""
    for state in ("normal3", "critical", "offline", "guard_hold_session"):
        shown = model(state)
        for draw in (widget, strip):
            base = draw(look, shown)
            for name in ("text_fx", "reduce_motion"):
                for value in (True, False):
                    assert draw(look, shown, opts={name: value}).tobytes() == base.tobytes(), (state, name)
            dark = dataclasses.replace(shown, blink_on=not shown.blink_on)
            assert draw(look, dark).tobytes() == draw(look, shown, opts={"phase": 0.5}).tobytes() == base.tobytes(), state
            bare = draw(look, shown, opts=CLEAR)
            assert bare.size == base.size, state
            assert drawn_words(lambda: draw(look, shown, opts=CLEAR)) == drawn_words(lambda: draw(look, shown)), state
            holes = sum(1 for was, now in zip(base.getchannel("A").getdata(), bare.getchannel("A").getdata()) if was == 255 and now == 0)
            assert holes > 0.02 * base.width * base.height, (state, draw.__name__)
    with pytest.raises((TypeError, ValueError, KeyError)):
        widget(look, model("normal3"), opts={"no_such_option": True})


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_frame_brightens_under_the_pointer_and_covers_what_it_covered(look: str, scale: float) -> None:
    """Two steps to a brighter frame, held while the pointer stays and left by the first step. Nothing moves and nothing gets
    darker, and each frame covers exactly what the base covers, with the plate and without it."""
    for state in ("normal3", "critical", "offline", "guard_hold_session"):
        for opts in (None, CLEAR):
            for surface, frame in (("floating", widget(look, model(state), scale, opts)),
                                   ("taskbar", strip(look, model(state), 48, scale, opts))):
                play = SKIN.hover_frames(frame, surface, scale, opts)
                assert isinstance(play, HoverPlay) and play.hold and len(play.frames) == len(play.delays_ms) == 2, state
                assert play.leave == play.frames[:1] and sum(play.delays_ms) <= 200, state
                was = frame.convert("L")
                for step in play.frames:
                    assert step.size == frame.size and step.getchannel("A").tobytes() == frame.getchannel("A").tobytes(), state
                    now = step.convert("L")
                    assert ImageChops.subtract(was, now).getbbox() is None and ImageChops.subtract(now, was).getbbox(), (state, surface)
                    was = now
                again = SKIN.hover_frames(frame, surface, scale, opts)
                assert [step.tobytes() for step in again.frames] == [step.tobytes() for step in play.frames], state
    assert SKIN.hover_frames(card(look, model("normal3")), "tooltip", 1.0) is None


# ── The words of a frame (common.read) ────────────────────────────────────────

def test_a_gauge_never_looks_full_beside_less_than_a_hundred() -> None:
    """lit(): none at 0, at least one for any usage, all of them only when the number beside the gauge reads 100."""
    def lit(percent: float | None, exact: bool = False) -> int:
        return common.read(with_rows("normal3", percent), "federation").rows[0].lit(20, exact)

    assert [lit(percent) for percent in (None, 0.0, 0.2, 1.0, 50.0, 98.0, 99.4)] == [0, 0, 1, 1, 10, 19, 19]
    assert (lit(99.6), lit(99.6, exact=True)) == (20, 19)                           # "100%" on the widget, "99.6%" on the card
    assert (lit(100.0, exact=True), lit(130.0, exact=True), lit(130.0)) == (20, 20, 20)


def test_a_percent_comes_in_its_parts_with_the_sign_on_its_side() -> None:
    def figure(language: str, percent: float, exact: bool) -> common.Figure:
        base = model("normal3", language)
        shown = dataclasses.replace(base, rows=[dataclasses.replace(base.rows[0], percent=percent), *base.rows[1:]])
        reading = common.read(shown, "empire").rows[0]
        return reading.exact if exact else reading.whole

    assert figure("en", 38.44, True) == ("", "38", ".4", "%") and figure("en", 38.0, True).text == "38%"
    assert figure("fr", 38.44, True) == ("", "38", ",4", "%") and figure("tr", 38.44, True) == ("%", "38", ",4", "")
    assert figure("en", 38.5, False).text == "39%" and figure("tr", 100.0, False).text == "%100"


def test_a_row_has_shorter_and_shorter_names() -> None:
    rows = view("normal3").rows
    assert [row.labels for row in rows] == [("SESSION",), ("WEEKLY",), ("FABLE WEEKLY", "FABLE 7D", "FABLE")]
    assert [row.scoped for row in rows] == [False, False, True]
    assert rows[2].second == rows[2].share == "50% SHARE" and rows[0].second == rows[0].reset
    assert view("normal3", "tr").rows[2].labels[1] == "FABLE 7G"
    base = model("normal3")
    unnamed = dataclasses.replace(base, rows=[*base.rows[:2], dataclasses.replace(base.rows[2], scope_name=None)])
    assert common.read(unnamed, "empire").rows[2].labels == ("WEEKLY SCOPED", "SCOPED")


def test_a_pace_is_signed_with_a_real_minus_as_wide_as_the_plus() -> None:
    """A hyphen is narrower than the plus, so the points would not line up from row to row."""
    assert view("normal3").rows[0].paces == ("−18 PTS, UNDER PACE", "−18 PTS, UNDER", "−18 PTS")
    assert view("guard_armed").rows[1].paces == ("−5 PTS, ON PACE", "−5 PTS")
    assert view("warning").rows[0].paces[-1] == "+47 PTS"
    for state in STATES:
        assert not any("-" in pace.split(" ")[0] for row in view(state).rows for pace in row.paces), state


def test_the_hold_gives_up_its_smaller_unit_then_its_time() -> None:
    assert view("guard_hold_session").holds == ("HOLD 2H 14M", "HOLD 2H", "HOLD")
    assert view("guard_hold_session", look="republic").holds[0] == "HOLD · 2H 14M"
    held = model("guard_hold_session")
    timeless = common.read(dataclasses.replace(held, guard=dataclasses.replace(held.guard, resume_seconds=None)), "federation")
    assert timeless.holds == ("HOLD",) and timeless.guard_resumes == ()
    assert view("normal3").holds == () and not view("normal3").holding


def test_a_row_over_its_cap_is_critical_and_says_the_cap_while_the_link_is_up() -> None:
    row = view("guard_hold_session").rows[0]
    assert (row.over, row.level, row.word, row.cap) == (True, "critical", "CAP 95%", 95.0)
    held = model("guard_hold_session")
    down = common.read(dataclasses.replace(held, status=ApiStatus.OFFLINE, stale=True), "federation")
    assert down.holding and not any(reading.over or reading.word == "CAP 95%" or reading.cap for reading in down.rows)


def test_each_variant_says_the_link_in_its_own_words() -> None:
    """The recipe's words for the link, in the order live, stale, offline, paused, rate limited, no sign-in, loading."""
    states = ("normal3", "stale", "offline", "paused", "rate_limited", "no_credentials", "loading")
    assert {look: [view(state, look=look).word for state in states] for look in starbase.LOOKS} == {
        "federation": ["ONLINE", "STALE", "OFFLINE", "PAUSED", "RETRYING", "NO SIGN-IN", "READING"],
        "empire": ["TRACKING", "STALE", "NO LINK", "PAUSED", "WAIT", "NO ACCESS", "READING"],
        "republic": ["LINKED", "STALE", "NO LINK", "SUSPENDED", "RATE LIMIT", "NO IDENTITY", "AWAITING"],
        "dominion": ["ACTIVE", "STALE", "NO LINK", "PAUSED", "WAIT", "NO LOGIN", "LOADING"],
    }


def test_a_message_tells_what_to_do_and_breaks_in_two() -> None:
    assert view("stale").message == "SIGN-IN EXPIRED · USE CLAUDE CODE"
    assert [view(state).message for state in ("normal3", "paused", "rate_limited", "loading")] == [None] * 4
    refused = common.read(dataclasses.replace(model("stale"), stale_reason="refused"), "federation")
    assert refused.message == "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE"         # a command is typed as it is written
    assert common.halves("SIGN-IN EXPIRED · USE CLAUDE CODE") == ("SIGN-IN EXPIRED", "USE CLAUDE CODE")
    assert common.halves("NO LINK. RETRYING.") == ("NO LINK.", "RETRYING.") and common.halves("NO LINK") is None


def test_every_variants_words_are_there_in_every_language() -> None:
    """Every key of the theme has a note for its translators and a draft in each language, and a variant's own key wins over the
    shared one."""
    raw = json.loads((i18n.CATALOG_DIR / "en.json").read_text(encoding="utf-8"))
    names = [key for key in raw if key.startswith("widget.starbase.")]
    assert len(names) > 60 and [key for key in names if f"_note.{key}" not in raw] == []
    for language in ("fr", "es", "tr"):
        assert [key for key in names if key not in i18n.app_catalog(language).own()] == [], language
    for key in names:
        _widget, _starbase, look, rest = key.split(".", 3)
        if look in starbase.LOOKS:
            assert common.Words(i18n.ENGLISH, look)(rest) == i18n.app_catalog("en").lookup(key).value, key


# ── The board ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scale", SCALES)
def test_a_parts_edges_land_on_whole_pixels(scale: float) -> None:
    """Both edges are rounded, half up, so two parts that share an edge never show a seam, and a hairline is never lost."""
    pal, board = palette(), board_of(scale=scale, size=(60, 20))
    for index in range(8):
        board.block(index * 7.3, 0, (index + 1) * 7.3, 20, pal.accent if index % 2 else pal.alert)
    colors = {color for _count, color in board.image.crop((0, 0, board.edge(58.4), board.image.height)).getcolors()}
    assert colors == {pal.accent, pal.alert}
    assert board.hair(0.1) * scale == 1 and board.edge(board.snap(3.37)) == board.edge(3.37)


def test_each_corner_is_round_on_its_own_and_no_colour_clears() -> None:
    pal, board = palette(), board_of(scale=2.0, size=(40, 20))
    board.block(0, 0, 40, 20, pal.accent, (10, 0, 0, 10))
    alpha = board.image.getchannel("A")
    assert [alpha.getpixel(at) for at in ((0, 0), (0, 39), (79, 0), (79, 39))] == [0, 0, 255, 255]
    board.disc(20, 10, 4, None)
    assert board.image.getpixel((40, 20))[3] == 0 and board.image.getpixel((40, 2))[3] == 255
    board.trim(0, 0, 40, 20, 10)
    assert board.image.getpixel((79, 0))[3] == 0 and board.image.getpixel((60, 20))[3] == 255


def test_a_run_is_as_wide_at_every_scale_and_digits_have_one_width() -> None:
    boards = [board_of(scale=scale) for scale in SCALES]
    for type_ in (Type(600, 11, 0.06), Type(700, 21, cells=True)):
        widths = {board.text("WEEKLY 38%", 0, 20, type_, palette().text) for board in boards}
        assert widths == {boards[0].width_of("WEEKLY 38%", type_)}
    cells = Type(700, 21, cells=True)
    assert len({round(boards[0].width_of(digit * 2, cells), 6) for digit in "0123456789"}) == 1


def test_what_does_not_fit_takes_a_shorter_form_then_a_smaller_type_then_is_cut() -> None:
    board, big, small = board_of(), Type(600, 12), Type(600, 10)
    room = board.width_of("WEEKLY", big) + 1
    names = ("FABLE WEEKLY", "WEEKLY")
    assert board.fit(200, names, (big, small)) == ("FABLE WEEKLY", big)
    assert board.fit(room, names, (big, small)) == ("WEEKLY", big)
    assert board.fit(room - 2, names, (big, small)) == ("WEEKLY", small)
    text, type_ = board.fit(20, names, (big, small))
    assert text.endswith(common.ELLIPSIS) and type_ == small and board.width_of(text, small) <= 20
    assert board.cut("WEEKLY", big, 0) == "W" + common.ELLIPSIS


@pytest.mark.parametrize("scale", SCALES)
def test_words_are_centred_in_their_room_by_their_capitals(scale: float) -> None:
    """centred(): a run's plain capitals and figures, or a block of lines, stand within half a device px of the middle of their
    room as the board draws it, at every scale. A mark or a sign does not move them (seat keeps a mark in the room), and a run
    with neither stands where an H would."""
    board, word, number = board_of("empire", scale), Type(800, 10, 0.08), Type(800, 21)
    for top, foot in ((2, 16), (-3, 21), (10.5, 25.5), (7, 29), (38, 54)):
        middle = (board.edge(top) + board.edge(foot)) / 2
        for text, type_ in (("CAP 90%", word), ("DANGER", word), ("91", number), ("38.4", number)):
            base = board.edge(board.centred(top, foot, (text, type_)))
            up, down = capitals(board, text, type_)
            assert abs(base + (down - up) / 2 - middle) <= 0.5 + 1e-6, (top, foot, text)
        assert board.centred(top, foot, ("DÉCLENCHÉE %", word)) == board.centred(top, foot, ("DECLENCHEE", word))
        assert board.centred(top, foot, ("--", number)) == board.centred(top, foot, ("H", number))
    lines = (("NO LINK.", word), ("RETRYING IN 30 S.", word))
    first = board.edge(board.centred(38, 68, *lines, step=12))
    (up, _down), (_up, down) = (capitals(board, *line) for line in lines)
    assert abs(first + (12 * scale + down - up) / 2 - (board.edge(38) + board.edge(68)) / 2) <= 0.5 + 1e-6


@pytest.mark.parametrize("scale", SCALES)
def test_a_mark_over_or_under_a_letter_stays_in_its_block(scale: float) -> None:
    """seat(): É and İ move a run down, Ş and Ç up, as little as they must; with both and no room the type goes down. Plain
    capitals stay where the recipe puts them."""
    board, type_ = board_of(scale=scale), Type(600, 11)
    assert board.seat("ONLINE", type_, 12, 0, 14) == (type_, board.snap(12))
    for word in ("DÉCONNECTÉ", "ASKIDA", "ÇÉ", "EN LÍNEA", "BAĞLANTI YOK", "ŞİŞ"):
        seated, baseline = board.seat(word, type_, 12, 0, 14)
        up, down = (reach * scale for reach in board.ink(word, seated))
        base, foot = board.edge(baseline), board.edge(14)
        assert up <= base + common.SOFT + 1e-6 and base + down <= foot + common.SOFT + 1e-6, word
        assert common.SMALLEST <= seated.size <= 11 and (seated.size < 11) == board.tall(word, type_, 0, 14), word

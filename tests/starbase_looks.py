"""What the shared tests ask of each Starbase look, so a look joins them without an edit to a shared file (#65).

The four variants are four looks, each a module of its own (usage_monitor/render/skins/starbase/<variant>.py), and Nostromo's skin
draws a variant whose module is not there yet. What the shared tests must know of a look stands in tests/starbase_<variant>.py,
found here by name. Copy starbase_federation.py: it answers

    guard_boxes(rows)   the parts of the floating widget the guard may change, in logical px: the header, then each of those rows
    boxes(budgets)      a width budget (budgets.Box, #89) for every run of words the look draws, named starbase.<surface>.<variant>_<part>
    LIMITS              each box's room, as ``python tests/budgets.py --limits`` prints it
    TIGHT               the boxes whose percent has no space beside its sign
    NOT_DRAWN           the boxes whose English the frame dump never draws
    CUTS                {language: {(box, text): why}}: what gives way in that language by design
    tray_ground(pal)    the dark colours of the tray icon's structure, besides its plate and its empty gauge

and takes from here what is the same for all: the keys, the figures in English, box_maker and message_parts. The frame check, the
state, guard and hover tests, the words and the golden frames take a look from the day its module is there. The Starbase suites
draw through the helpers at the end of this file (widget, card, strip, tray, runs). While several looks are being written side by
side, STARBASE_LOOKS=empire in the environment keeps the lists here to that one.
"""
from __future__ import annotations

import importlib
import os
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
from types import ModuleType
from typing import Any

from PIL import Image

import widget_words
from usage_monitor import casing, i18n
from usage_monitor.render import dump
from usage_monitor.render.model import STALE_REFUSED, GuardMark, format_age
from usage_monitor.render.skins import RenderOptions, get_skin, starbase
from usage_monitor.render.skins.starbase import common

AGES = (59, 59 * 60, 47 * 3600, 100 * 86400)                        # the widest of each unit, as budgets.FIGURES has them
COUNTDOWNS = (30, 23 * 3600 + 59 * 60, 6 * 86400 + 23 * 3600)       # under a minute, and FIGURES' widest two
ONLY = os.environ.get("STARBASE_LOOKS", "").replace(",", " ").split()
LANDED: tuple[str, ...] = tuple(variant for variant in starbase.LOOKS if (not ONLY or variant in ONLY)
                                and starbase.look_of(variant) is not None)


def drawn_by(theme_id: str, variant_id: str) -> str:
    """The skin that draws a theme's variant: "nostromo" for a Starbase variant that has no look yet."""
    return "nostromo" if theme_id == "starbase" and variant_id not in LANDED else theme_id


def facts(variant_id: str) -> ModuleType:
    """A look's module here. A look without one fails with what to add."""
    try:
        return importlib.import_module(f"starbase_{variant_id}")
    except ModuleNotFoundError as exc:
        if exc.name != f"starbase_{variant_id}":
            raise
        raise AssertionError(f"the look {variant_id!r} has no tests/starbase_{variant_id}.py (see tests/starbase_looks.py)") from None


def known() -> dict[str, ModuleType]:
    """The looks that have both modules, by variant: for the lists made while a test module is imported."""
    found = {}
    for variant in LANDED:
        try:
            found[variant] = facts(variant)
        except AssertionError:
            pass                                            # test_skin_starbase.py says so
    return found


def limits() -> dict[str, float]:
    return {box: room for look in known().values() for box, room in look.LIMITS.items()}


def named(what: str) -> frozenset[str]:
    """TIGHT or NOT_DRAWN of every look."""
    return frozenset(box for look in known().values() for box in getattr(look, what))


def cuts(language: str) -> dict[tuple[str, str], str]:
    return {cut: why for look in known().values() for cut, why in look.CUTS.get(language, {}).items()}


# ── For a look's boxes ────────────────────────────────────────────────────────

def keys(*names: str) -> tuple[str, ...]:
    return tuple(f"widget.starbase.{name}" for name in names)


# What the four looks draw alike, as the frame dump draws it in English, and the keys those words come from. Two widths of an hour.
RESETS = ("RST 7:39 PM", "RST 12:59 PM", "RST SAT 4:12 PM", "RST WED 12:59 PM", "RST FRI 11:12 PM")
NAMES = ("SESSION", "WEEKLY", "FABLE WEEKLY", "FABLE 7D", "WEEKLY SCOPED", "SCOPED", "FABLE")
NAME_KEYS = keys("limit.session", "limit.weekly", "limit.scoped", "limit.scoped_unnamed")
SHORT_NAME_KEYS = keys("limit.scoped_short", "limit.scoped_unnamed_short")
AGED = ("12 S AGO", "2 M AGO", "41 M AGO", "47 H AGO", "100 D AGO")
HELD = ("HOLD 2H 14M", "HOLD 2D 3H", "HOLD 23H 59M", "HOLD 6D 23H")
PACES = ("+21 PTS, AHEAD OF PACE", "+100 PTS, AHEAD OF PACE", "+1 PTS, ON PACE", "+10 PTS, ON PACE", "−5 PTS, ON PACE",
         "−18 PTS, UNDER PACE", "−100 PTS, UNDER PACE")
PACE_KEYS = keys("pace.ahead", "pace.on", "pace.behind")
SHORT_PACES = ("+100 PTS, AHEAD", "−100 PTS, UNDER", "+100 PTS", "PACE --")
SHORT_PACE_KEYS = keys("pace.ahead_short", "pace.behind_short", "pace.points", "pace.none")
GUARD_LINES = ("SESSION 95%, WEEKLY 90%", "SESSION 96% (CAP 95%).", "WEEKLY 91% (CAP 90%).", "RESUMES 6:26 PM (IN 2H 14M).",
               "RESUMES 10:26 PM (IN 2H 14M).", "RESUMES FRI 7:12 PM (IN 2D 3H).", "RESUMES FRI 11:12 PM (IN 2D 3H).")
GUARD_LINE_KEYS = NAME_KEYS + keys("guard.limit", "guard.cap", "guard.resumes_in")
# What a placeholder of such a key is filled with (budgets.Box.fills)
PERCENT, NAME, CLOCK = (("percent", "percent"),), (("name", "name"),), (("clock", "clock"),)
COUNTDOWN, POINTS = (("countdown", "duration"),), (("points", "count"),)


def box_maker(b: Any, variant: str) -> tuple[Callable[..., float], Callable[..., Any]]:
    """(``wide(text, type)``, a run's width in one of the variant's types; ``box(surface, part, types, room, why, fit, ...)``, the
    run's budget). ``b`` is budgets.py, which asks for the boxes while it is being made."""
    def wide(text: str, type_: common.Type) -> float:
        return b.Measure("starbase", (variant, (type_,), 0.0)).width(text)

    def box(surface: str, part: str, types: Sequence[common.Type], room: float, why: str, fit: str, **more: Any) -> Any:
        room = round(room, 3)
        return b.Box(f"starbase.{surface}.{variant}_{part}", b.Measure("starbase", (variant, tuple(types), room)), room, why, fit,
                     **more)

    return wide, box


def message_parts(language: str, variant: str, lines: Callable[[common.View], Sequence[str]]) -> list[str]:
    """Every message a widget that is not live tells in a language, in the variant's words, as the look breaks it (``lines``)."""
    found: list[str] = []
    for locale in widget_words.sweep_locales(language):
        stale = dump.sample_model("stale", locale=locale)
        for model in (stale, replace(stale, stale_reason=STALE_REFUSED), dump.sample_model("no_credentials", locale=locale),
                      dump.sample_model("offline", locale=locale)):
            found += lines(common.read(model, variant))
    return list(dict.fromkeys(found))


def ages(language: str) -> list[str]:
    """A reading's age in each unit at its widest, as every format tag of the language writes it."""
    now = dump.SAMPLE_NOW
    return list(dict.fromkeys(casing.upper(format_age(now - timedelta(seconds=seconds), now, locale), language)
                              for locale in widget_words.sweep_locales(language) for seconds in AGES))


def guard_views(language: str, variant: str) -> Iterator[common.View]:
    """What the hover card's guard lines can say in a language, in the variant's words: armed over four caps, and holding over the
    four with every length of resume clock and the widest countdowns, in every format tag."""
    limits = ("session", "weekly", "scoped:fable", "scoped:other")
    caps: dict[str, int | float] = dict.fromkeys(limits, 100)
    kinds = dict(zip(limits, ("session", "weekly_all", "weekly_scoped", "weekly_scoped")))
    names: dict[str, str | None] = {"scoped:fable": "Fable", "scoped:other": None}
    for locale in widget_words.sweep_locales(language):
        model = dump.sample_model("guard_hold_session", locale=locale)
        marks = [GuardMark(state="armed", caps=caps, kinds=kinds, scope_names=names)]
        marks += [GuardMark(state="holding", over_keys=limits, caps=caps, readings=dict.fromkeys(limits, 100.0), kinds=kinds,
                            scope_names=names, resume_clock=clock, resume_seconds=seconds)
                  for clock in widget_words.sweep_clocks(locale) for seconds in COUNTDOWNS]
        for mark in marks:
            yield common.read(replace(model, guard=mark), variant)


# ── What a look draws ─────────────────────────────────────────────────────────

SCALES = (1.0, 1.25, 1.5, 1.75, 2.0)
SKIN = get_skin("starbase")
CLEAR = RenderOptions(transparent_bg=True)


@lru_cache(maxsize=1)
def theme() -> Any:
    return dump.load_theme_objects()["starbase"]


def variant_of(look: str) -> Any:
    return theme().variant(look)


def palette(look: str = "federation") -> common.Palette:
    return common.Palette.of(theme(), variant_of(look))


def board_of(look: str = "federation", scale: float = 1.0, size: tuple[float, float] = (300, 100)) -> common.Board:
    return common.Board(*size, scale, common.faces_of(theme(), variant_of(look)))


@lru_cache(maxsize=None)
def model(state: str, language: str = "en") -> Any:
    return dump.sample_model(state, locale=i18n.dev_locale(language))


def view(state: str | Any = "normal3", language: str = "en", look: str = "federation") -> common.View:
    """What a look is told to say for a sample state, or for a model."""
    return common.read(model(state, language) if isinstance(state, str) else state, look, board_of(look))


def with_rows(state: str, *percents: float | None, language: str = "en", levels: Sequence[str] = (), **changes: Any) -> Any:
    """A sample model with other percents, and other severities, in its rows, from the first."""
    base = model(state, language)
    rows = [replace(row, percent=percent) for row, percent in zip(base.rows, percents)] + list(base.rows[len(percents):])
    rows = [replace(row, severity=level) for row, level in zip(rows, levels)] + rows[len(levels):]
    return replace(base, rows=rows, **changes)


def widget(look: str, shown: Any, scale: float = 1.0, opts: Any = None) -> Image.Image:
    return SKIN.render_floating(shown, theme(), variant_of(look), scale, opts)


def card(look: str, shown: Any, scale: float = 1.0) -> Image.Image:
    return SKIN.render_tooltip(shown, theme(), variant_of(look), scale)


def strip(look: str, shown: Any, height: int = 48, scale: float = 1.0, opts: Any = None) -> Image.Image:
    return SKIN.render_taskbar(shown, theme(), variant_of(look), round(height * scale), scale, opts)


def tray(look: str, shown: Any, size: int) -> Image.Image:
    return SKIN.render_tray_icon(shown, theme(), variant_of(look), size)


def words(draw: Callable[[], Any]) -> list[str]:
    """Every run ``draw`` puts on a board, in the order it does."""
    with runs() as found:
        draw()
    return [run["text"] for run in found]


@contextmanager
def runs() -> Iterator[list[dict[str, Any]]]:
    """While open, every run a look puts on a board: its text, x, baseline, type, colour, align and width, in logical px, and the
    scale it is drawn at."""
    real = common.Board.text
    found: list[dict[str, Any]] = []

    def text(self: Any, words: str, x: float, baseline: float, type_: Any, color: Any, align: str = "left") -> float:
        width = real(self, words, x, baseline, type_, color, align)
        if words:
            found.append({"text": words, "x": x, "baseline": baseline, "type": type_, "color": color, "align": align,
                          "width": width, "scale": self.k})
        return width

    common.Board.text = text  # type: ignore[method-assign]
    try:
        yield found
    finally:
        common.Board.text = real  # type: ignore[method-assign]

"""What the shared tests ask of Overseer's skin (#77), as tests/starbase_<variant>.py answer for a Starbase look: where its guard
marks stand, and the width budget of every run it draws on the floating widget and the hover card. A room is worked out from the
look's constants (usage_monitor/render/skins/overseer/look.py, by design/mockups/overseer/DESIGN_NOTES.md 3.11) and, where a wider
neighbour takes from it, from the English beside it. Each gives way as the look says: the widths here are the types' own, through
common.Board. The strip (#78) has its keys, its values and its slot's words (usage_monitor/render/skins/overseer/strip.py, by
DESIGN_NOTES.md 10 and 3.11): a slot word past its room closes its letters, then is set at 10 px, then widens the strip for its
language, so it is never cut ("grow"). The tray icon draws no words.
"""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from functools import lru_cache
from typing import Any

import starbase_looks as kit
import widget_words
from starbase_looks import COUNTDOWNS, ages
from usage_monitor.render import dump
from usage_monitor.render.model import STALE_REFUSED, GuardMark
from usage_monitor.render.skins.overseer import look, strip
from usage_monitor.render.skins.overseer.words import Says, read
from usage_monitor.render.skins.starbase.common import Board

VARIANT = "pip"                         # the five draw alike: one look


def keys(*names: str) -> tuple[str, ...]:
    return tuple(f"widget.overseer.{name}" for name in names)


@lru_cache(maxsize=1)
def board() -> Board:
    theme = dump.load_theme_objects()["overseer"]
    return Board(1, 1, 1.0, look.faces_of(theme, theme.variant(VARIANT)))


def says(model: Any) -> Says:
    return read(model, VARIANT, board())


def message_parts(language: str) -> list[str]:
    """Every message a widget that is not live tells in a language, as the look sets it (one line, or two after its dot)."""
    found: list[str] = []
    for locale in widget_words.sweep_locales(language):
        stale = dump.sample_model("stale", locale=locale)
        for model in (stale, replace(stale, stale_reason=STALE_REFUSED), dump.sample_model("no_credentials", locale=locale),
                      dump.sample_model("offline", locale=locale)):
            found += look.message_lines(says(model), board())
    return list(dict.fromkeys(found))


def guard_says(language: str) -> Iterator[Says]:
    """What the hover card's guard lines can say in a language: armed over four caps, and holding over the four with every length
    of resume clock and the widest countdowns, in every format tag."""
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
            yield says(replace(model, guard=mark))


def guard_rests(language: str) -> list[str]:
    return list(dict.fromkeys(rest for each in guard_says(language) for _lead, rest in look.guard_lines(each, board()) if rest))


# ── The width budgets ─────────────────────────────────────────────────────────

STATUS = ("LIVE", "PAUSED", "STALE", "NO LINK", "WAIT", "NO SIGN-IN", "READING")
STATUS_KEYS = keys("status.live", "status.paused", "status.stale", "status.offline", "status.rate_limited", "status.no_credentials",
                   "status.loading")
MESSAGES = ("SIGN-IN EXPIRED · USE CLAUDE CODE", "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE", "NO SIGN-IN · OPEN THE DASHBOARD",
            "NO LINK · RETRYING")
NAME_KEYS = keys("limit.session", "limit.weekly", "limit.scoped", "limit.scoped_unnamed")
SHORT_NAME_KEYS = keys("limit.scoped_short", "limit.scoped_unnamed_short")
PACE_KEYS = keys("pace.ahead", "pace.on", "pace.behind")
SHORT_PACE_KEYS = keys("pace.ahead_short", "pace.behind_short", "pace.points", "pace.none")
GUARD_LINES = ("SESSION 95% · WEEKLY 90%", "SESSION 96% (CAP 95%).", "WEEKLY 91% (CAP 90%).", "RESUMES 6:26 PM (IN 2H 14M).",
               "RESUMES 10:26 PM (IN 2H 14M).", "RESUMES FRI 7:12 PM (IN 2D 3H).", "RESUMES FRI 11:12 PM (IN 2D 3H).")
GUARD_LINE_KEYS = NAME_KEYS + keys("guard.limit", "guard.cap", "guard.resumes_in")


def box_maker(b: Any) -> tuple[Any, Any]:
    """(``wide(text, type)``, a run's width in one of the look's types; ``box(surface, part, types, room, why, fit, ...)``, the
    run's budget). ``b`` is budgets.py, which asks for the boxes while it is being made."""
    def wide(text: str, type_: Any) -> float:
        return b.Measure("overseer", ((type_,), 0.0)).width(text)

    def box(surface: str, part: str, types: Any, room: float, why: str, fit: str, **more: Any) -> Any:
        room = round(room, 3)
        return b.Box(f"overseer.{surface}.{part}", b.Measure("overseer", (tuple(types), room)), room, why, fit, **more)

    return wide, box


def boxes(b: Any) -> tuple[Any, ...]:
    """Every run's box. ``b`` is budgets.py, which asks while it is being made."""
    wide, box = box_maker(b)
    figure = wide("100", look.NUMBER) + 1 + wide("%", look.SIGN)
    exact = wide("99.4", look.NUMBER) + 1 + wide("%", look.SIGN)
    row = look.TEXT_W - figure - look.GAP                       # 212.2: the row less 100% and 8 px (3.11)
    card_row = look.TEXT_W - exact - look.GAP
    cell = (look.TEXT_W - 2 - 38) / 3                            # a band cell's content: 76
    chip = (look.PLATE, look.PLATE.at(tracking=0.0))
    plate = 4 + 10 + 4 + 6                                       # a critical plate's pads and mark, the widest
    widest_chip = wide("CRITICAL", look.PLATE) + plate
    return (
        b.Box("overseer.floating.title", b.Measure("overseer_print", (look.PRINT_SIZE, 148)), 148,
              "the printed label: 103 px of label room, up to 148 on bare metal (frame.label_width)", "ellipsis",
              english=("[PLAN USAGE]", "[USAGE]"), keys=keys("title.full", "title.short")),
        b.Box("overseer.tooltip.title", b.Measure("overseer_print", (look.CARD_PRINT_SIZE, 162)), 162,
              "the hover card's rail, x 24 to 186", "ellipsis", english=("[PLAN USAGE]", "[USAGE]"),
              keys=keys("title.full", "title.short")),
        box("floating", "peak", (look.PEAK, look.PEAK.at(tracking=0.0)), 288 - 6 - 216, "the PEAK screen after the gauge, to its "
            "6 px padding", "ellipsis", kinds=("percent",), templates=("PEAK {}",), english=("PEAK --", "PEAK 13%", "PEAK 100%"),
            keys=keys("peak.reading", "peak.none"), fills=kit.PERCENT),
        box("floating", "message", (look.MESSAGE, look.MESSAGE.at(tracking=0.0)), look.MESSAGE_ROOM,
            "the main screen's text less the brackets and their padding; a line each half when one does not hold it", "ellipsis",
            english=MESSAGES, keys=keys("message.expired", "message.refused", "message.no_login", "message.offline"),
            fills=(("product", "product"), ("command", "command")), compose=message_parts),
        box("floating", "row_name", (look.LABEL, look.LABEL.at(tracking=0.0)), row, "the row less 100% and 8 px; past it the "
            "shorter forms", "ellipsis", english=kit.NAMES, keys=NAME_KEYS + SHORT_NAME_KEYS, fills=kit.NAME),
        box("tooltip", "row_name", (look.LABEL, look.LABEL.at(tracking=0.0)), card_row, "the card's row less 99.4% and 8 px",
            "ellipsis", english=kit.NAMES, keys=NAME_KEYS + SHORT_NAME_KEYS, fills=kit.NAME),
        box("floating", "row_chip", chip, row - plate, "the row's line less the plate's mark and pads", "shrink",
            kinds=("percent",), templates=("CAP {}",), english=("WARNING", "CRITICAL", "CAP 95%", "CAP 100%"), tight=True,
            fills=kit.PERCENT, keys=keys("severity.warning", "severity.critical", "cap.tag")),
        box("floating", "row_reset", (look.SECOND,), row - widest_chip - 6, "beside the widest English plate (CRITICAL)", "drop",
            kinds=("clock",), templates=("RST {}", "RST WED {}"), english=("RST --", *kit.RESETS),
            keys=keys("resets.at", "resets.none"), fills=kit.CLOCK),
        box("floating", "row_share", (look.SECOND,), row, "the row's line; a scoped row has no plate while normal", "drop",
            kinds=("percent",), templates=("{} SHARE",), english=("50% SHARE", "100% SHARE"), keys=keys("share.of"),
            fills=kit.PERCENT),
        box("floating", "row_value", (look.NUMBER,), figure - 1 - wide("%", look.SIGN), "the figure, set right: 100 is the "
            "widest", "none", english=("--", "0", "13", "100"), words=False),
        box("floating", "row_sign", (look.SIGN,), wide("%", look.SIGN), "the sign at 12 px beside the figure", "none",
            english=("%",), words=False),
        box("tooltip", "row_value", (look.NUMBER,), exact - 1 - wide("%", look.SIGN), "the exact figure, set right", "none",
            english=("--", "0", "13", "38.4", "99.4", "100"), words=False),
        box("floating", "band_key", (look.KEY, look.KEY.at(tracking=0.0)), cell, "a band cell, 6 px in from each side",
            "ellipsis", english=("LINK", "UPDATED", "PLAN", "GUARD"),
            keys=keys("band.link", "band.updated", "band.plan", "guard.mark")),
        box("floating", "band_link", (look.VALUE, look.VALUE.at(tracking=0.0)), cell, "the LINK cell; the thumb in the room "
            "beside it goes first", "ellipsis", english=STATUS, keys=STATUS_KEYS),
        box("floating", "band_age", (look.VALUE, look.VALUE.at(tracking=0.0)), cell, "the UPDATED cell", "ellipsis",
            kinds=("age",), templates=("{} AGO",), english=("--", *kit.AGED), words=False, compose=lambda language: ["--", *ages(language)]),
        box("floating", "band_plan", (look.VALUE, look.VALUE.at(tracking=0.0)), cell, "the PLAN cell: the plan's name, a name in "
            "every language", "ellipsis", english=("MAX 5X", "MAX 20X", "PRO", "--"), words=False),
        box("floating", "band_armed", (look.VALUE, look.VALUE.at(tracking=0.0)), cell, "the GUARD cell", "ellipsis",
            english=("ARMED",), keys=keys("band.armed")),
        box("floating", "band_hold", (look.HOLD, look.HOLD.at(tracking=0.0)), look.HOLD_ROOM - 2 * look.HOLD_PAD, "the GUARD "
            "cell's plate: the cell's 76 and the 4 px of its padding the plate takes (80, DESIGN_NOTES.md 3.11), less the plate's "
            "4 px at each side; the letter-spacing, then the countdown goes", "drop", english=kit.HELD + ("HOLD",),
            keys=keys("guard.hold_for", "guard.hold"), fills=kit.COUNTDOWN),
        box("tooltip", "pace", (look.SECOND,), look.TEXT_W, "the line under a row, LEFT to RIGHT; a scoped limit's share goes "
            "first", "drop", kinds=("count",), templates=("{} PTS, AHEAD OF PACE",), keys=PACE_KEYS, fills=kit.POINTS,
            english=kit.PACES),
        box("tooltip", "pace_short", (look.SECOND,), look.TEXT_W, "the pace line's shorter forms", "ellipsis", kinds=("count",),
            templates=("{} PTS",), keys=SHORT_PACE_KEYS, fills=kit.POINTS, english=kit.SHORT_PACES),
        box("tooltip", "guard_lead", (look.GUARD_LEAD,), look.TEXT_W, "the first line's lead", "none",
            english=("GUARD ARMED", "GUARD HOLDING"), keys=keys("guard.armed", "guard.holding")),
        box("tooltip", "guard_lines", (look.GUARD,), look.TEXT_W, "the lines after the lead, broken between facts", "wrap",
            kinds=("percent", "clock", "duration"), templates=("SESSION {} · WEEKLY 90%",), english=GUARD_LINES,
            keys=GUARD_LINE_KEYS, compose=guard_rests),
        box("tooltip", "legend", (look.LEGEND,), look.TEXT_W - 8, "beside the 2 px tick and 6 px", "ellipsis",
            english=("PACE TICK: TIME ELAPSED",), keys=keys("legend")),
        *strip_boxes(b),
    )


# The slot's rooms (DESIGN_NOTES.md 10.2, 3.11): the 48 px box less the measure's half px, less a plate's 3 px at each side, its
# mark and 2 px, or the outline's 5 px at each side. Past it the word closes its letters, then is set at 10 px, then the plate
# widens for the language by what it still lacks, rounded up to an even number of px (strip.growth): never cut.
_SLOT = strip.SLOT_BOX - strip.SLOT_MARGIN
_GROWS = ("{room:g} px ({box}, grow): past it the letters close up, then the word is set at 10 px, then the taskbar strip widens "
          "for the language by what it still lacks, rounded up to an even number of px; never cut")


def strip_boxes(b: Any) -> tuple[Any, ...]:
    """The strip's runs: each key in its brackets and each value in its cell, at the large size (48, 40, 36 px) and the small
    (32, 30), and the slot's words."""
    _wide, box = box_maker(b)
    found = []
    for size, tail, heights in ((strip.LARGE, "", "48, 40 and 36"), (strip.SMALL, "_small", "32 and 30")):
        found += [
            box("strip", f"window_key{tail}", (size.key, size.key.at(tracking=0.0)), strip.key_room(size, board()),
                f"at {heights} px: what the row leaves each key once the slot keeps its least gap", "ellipsis",
                english=("5H", "7D"), keys=keys("window.session", "window.weekly")),
            box("strip", f"value{tail}", (size.value,), strip.cell(size, board()), f"at {heights} px: a cell four digits wide; "
                "100% fills it", "none", kinds=("percent",), english=("--", "2%", "13%", "100%"), tight=True, words=False),
        ]
    rooms = {"warning": _SLOT - 2 * strip.SLOT_PAD["plate"] - strip.MARKS["warning"] - strip.MARK_GAP,
             "critical": _SLOT - 2 * strip.SLOT_PAD["plate"] - strip.MARKS["critical"] - strip.MARK_GAP,
             "link": _SLOT - 2 * strip.SLOT_PAD["outline"]}
    for part, kind, english, names in (("slot_warning", "warning", ("WARN",), ("severity.warning_short",)),
                                       ("slot_critical", "critical", ("CRIT",), ("severity.critical_short",)),
                                       ("slot_link", "link", ("STALE", "NO LINK", "WAIT"),
                                        ("status.stale", "status.offline", "status.rate_limited"))):
        room = round(rooms[kind], 3)
        found.append(box("strip", part, strip.steps(kind if kind != "link" else "stale"), room,
                         "the slot's 48 px box less the half px of the measure and the pads: "
                         + ("a plate's 3 px at each side, its mark and 2 px" if kind != "link" else "the outline's 5 px at each side"),
                         "grow", english=english, keys=keys(*names), note=_GROWS.format(room=room, box=f"overseer.strip.{part}")))
    return tuple(found)


# As ``python tests/budgets.py --limits`` prints them: a room that moves shows here.
LIMITS: dict[str, float] = {
    "overseer.floating.title": 148, "overseer.tooltip.title": 162, "overseer.floating.peak": 66, "overseer.floating.message": 252,
    "overseer.floating.row_name": 212.207, "overseer.tooltip.row_name": 199.209, "overseer.floating.row_chip": 188.207,
    "overseer.floating.row_reset": 130.655, "overseer.floating.row_share": 212.207, "overseer.floating.row_value": 38.994,
    "overseer.floating.row_sign": 7.799, "overseer.tooltip.row_value": 51.992, "overseer.floating.band_key": 76.0,
    "overseer.floating.band_link": 76.0, "overseer.floating.band_age": 76.0, "overseer.floating.band_plan": 76.0,
    "overseer.floating.band_armed": 76.0, "overseer.floating.band_hold": 72.0, "overseer.tooltip.pace": 268,
    "overseer.tooltip.pace_short": 268, "overseer.tooltip.guard_lead": 268, "overseer.tooltip.guard_lines": 268,
    "overseer.tooltip.legend": 260, "overseer.strip.window_key": 18.406, "overseer.strip.value": 41.594,
    "overseer.strip.window_key_small": 15.705, "overseer.strip.value_small": 33.795, "overseer.strip.slot_warning": 33.5,
    "overseer.strip.slot_critical": 29.5, "overseer.strip.slot_link": 37.5,
}
TIGHT = frozenset({"overseer.floating.row_chip", "overseer.strip.value", "overseer.strip.value_small"})
NOT_DRAWN: frozenset[str] = frozenset()
_HOLD = ("the GUARD cell's plate holds 80 px, its words 72: the hold's longest countdowns (CLDR's units) leave the letter-spacing, "
         "then the time, and the plate says {word} alone, as DESIGN_NOTES.md 3.11 has it and Chris accepted (14.1, answer 3); the "
         "hover card says when work resumes")
_WIDER = ("a slot word wider than the English box at 10 px: the strip widens for the language by what its widest slot word lacks, "
          "rounded up to an even number of px ({plates}), in every state, as DESIGN_NOTES.md 3.11 has it and Chris accepted (14.1, "
          "answer 3; the even number, 14.5); the word is never cut")
CUTS: dict[str, dict[tuple[str, str], str]] = {
    "fr": {**{("overseer.floating.band_hold", text): _HOLD.format(word="ATTENTE")
              for text in ("ATTENTE 23H 59MIN", "ATTENTE 23H 59M", "ATTENTE 6J 23H")},
           **{(f"overseer.strip.{part}", word): _WIDER.format(plates="326 and 286 px in French")
              for part, word in (("slot_warning", "ATTENTION"), ("slot_critical", "CRITIQUE"), ("slot_link", "OBSOLÈTE"))}},
    "es": {**{("overseer.floating.band_hold", text): _HOLD.format(word="ESPERA")
              for text in ("ESPERA 23H 59MIN", "ESPERA 23 H 59 MIN", "ESPERA 6DD. 23H", "ESPERA 6 DÍAS 23 H", "ESPERA 6D. 23H",
                           "ESPERA 6D 23H")},
           **{(f"overseer.strip.{part}", word): _WIDER.format(plates="318 and 278 px in Spanish")
              for part, word in (("slot_critical", "CRÍTICO"), ("slot_link", "OBSOLETO"), ("slot_link", "LIMITADA"))}},
    "tr": {("overseer.floating.band_hold", "MOLA 23SA 59DK"): _HOLD.format(word="MOLA"),
           **{(f"overseer.strip.{part}", word): _WIDER.format(plates="318 and 278 px in Turkish")
              for part, word in (("slot_warning", "DİKKAT"), ("slot_critical", "KRİTİK"), ("slot_link", "HIZ SINIRI"))}},
}


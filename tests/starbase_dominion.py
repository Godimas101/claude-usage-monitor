"""What the shared tests ask of Dominion's look (tests/starbase_looks.py): where its guard marks stand, and the width budget of
every run it draws. A room is worked out from the look's constants and, where a wider neighbour takes from it, from the English
beside it. Each gives way as dominion.fit_head, fit_message, fit_line and fit_pace say: the widths here are the types' own."""
from __future__ import annotations

from typing import Any

import starbase_looks as kit
from starbase_looks import ages, guard_views, keys
from usage_monitor.render.skins.starbase import common
from usage_monitor.render.skins.starbase import dominion as look
from usage_monitor.render.skins.starbase.common import SMALLEST, Type

VARIANT = "dominion"
Box = tuple[float, float, float, float]


def guard_boxes(rows: tuple[int, ...] = ()) -> list[Box]:
    """The head, then the screen of each row the guard holds on."""
    pitch = look.WIDGET.screen + look.GAP
    return [(0, 0, look.WIDTH, look.HEAD_FOOT)] + [
        (0, look.TOP + pitch * row, look.WIDTH, look.TOP + pitch * row + look.WIDGET.screen) for row in rows]


# ── The width budgets ─────────────────────────────────────────────────────────

def boxes(b: Any) -> tuple[Any, ...]:
    """Every run's box. ``b`` is budgets.py, which asks while it is being made."""
    wide, box = kit.box_maker(b, VARIANT)

    def letters(text: str, type_: Type) -> float:
        """A centred run's width: without the spacing after its last letter."""
        return wide(text, type_) - type_.tracking * type_.size

    def steps(type_: Type, *sizes: float) -> tuple[Type, ...]:
        """The type, set tight, then smaller."""
        tight = type_.at(tracking=0.0)
        return tuple(dict.fromkeys((type_, tight, *(tight.at(size) for size in sizes))))

    mark = look.MIDDLE_MOST - 2 * look.MARK_PAD
    title = letters("PLAN USAGE", look.TITLE) / 2 + look.AIR
    critical = letters("CRITICAL", look.WORD) / 2 + look.WORD_PAD
    window = look.WINDOW[2] - look.WINDOW[0]
    found = [
        box("floating", "status", steps(look.STATUS, 10, SMALLEST), look.AXIS - look.MIDDLE_MOST / 2 - look.AIR - look.STATUS_LEFT,
            "from the lamp to 4 px before the widest title", "ellipsis",
            english=("ACTIVE", "STALE", "NO LINK", "PAUSED", "WAIT", "NO LOGIN", "LOADING"),
            keys=keys("dominion.status.live", "status.stale", "status.offline", "status.paused", "status.rate_limited",
                      "dominion.status.no_credentials", "dominion.status.loading")),
        box("floating", "title", steps(look.TITLE), look.MIDDLE_MOST, "the middle of the head at its widest", "ellipsis",
            english=("PLAN USAGE", "USAGE"), keys=keys("title.full", "title.short")),
        box("floating", "hold", (look.MARK,), mark, "the guard's plate at its widest, less its pads", "drop", keys=keys("guard.hold_for"),
            english=kit.HELD, fills=kit.COUNTDOWN),
        box("floating", "hold_word", steps(look.MARK), mark, "the guard's plate at its widest, less its pads", "ellipsis",
            english=("HOLD",), keys=keys("guard.hold")),
        box("floating", "guard", steps(look.MARK), mark, "the guard's plate at its widest, less its pads", "ellipsis",
            english=("GUARD",), keys=keys("guard.mark")),
        box("floating", "age", steps(look.AGE, SMALLEST), look.AGE_RIGHT - look.AXIS - title, "from 4 px after the English title to the "
            "rail", "drop", kinds=("age",), templates=("{} AGO",), english=kit.AGED,
            words=False, compose=ages),
        box("floating", "message", steps(look.MESSAGE, SMALLEST), look.WIDTH - 2 * look.LEFT, "the plate's line; a longer message takes "
            "two, broken after its first full stop", "ellipsis",
            compose=lambda language: kit.message_parts(
                language, VARIANT, lambda view: look.fit_message(b._starbase_board(VARIANT), view.message)[0]),
            english=("SIGN-IN EXPIRED. USE CLAUDE CODE.", "REFUSED. RUN /login IN CLAUDE CODE.",
                     "NO SIGN-IN FOUND. OPEN THE DASHBOARD.", "NO LINK. RETRYING."),
            note="a line holds 43 characters; a longer message takes two, broken after its first full stop",
            keys=keys("dominion.message.expired", "dominion.message.refused", "dominion.message.no_login", "dominion.message.offline")),
    ]
    for surface in ("floating", "tooltip"):
        found += [
            box(surface, "row_name", steps(look.LABEL, 10, SMALLEST), look.AXIS - critical - look.AIR - look.LEFT,
                "4 px before CRITICAL's plate; past it the shorter forms", "ellipsis", fills=kit.NAME,
                english=kit.NAMES, keys=kit.NAME_KEYS + kit.SHORT_NAME_KEYS),
            box(surface, "row_word", steps(look.WORD, SMALLEST), window - 2 * look.WORD_PAD, "the window under it, less the plate's pads",
                "shrink", kinds=("percent",), templates=("CAP {}",), english=("WARNING", "CRITICAL", "CAP 95%", "CAP 100%", "HOLD"),
                tight=True, fills=kit.PERCENT, keys=keys("dominion.severity.warning", "severity.critical", "cap.tag", "guard.hold")),
            box(surface, "row_reset", steps(look.LEDGE, SMALLEST), look.LABEL_END - look.LEFT, "clear of the spine; past it, or past "
                "2 px after a word's plate, the time alone", "drop", kinds=("clock",), templates=("RST {}", "RST WED {}"),
                english=("RST --", *kit.RESETS), keys=keys("resets.at", "resets.none"), fills=kit.CLOCK),
            box(surface, "row_clock", steps(look.LEDGE, SMALLEST), look.AXIS - look.LEFT - critical - look.WORD_AIR,
                "2 px after CRITICAL's plate", "ellipsis", kinds=("clock",), templates=("{}", "WED {}"), words=False,
                english=("7:39 PM", "12:59 PM", "SAT 4:12 PM", "WED 12:59 PM")),
            box(surface, "row_digits", (look.DIGITS,), window - 8 - look.FIGURE_AIR - wide("%", look.UNIT), "the window less 8 px and the %",
                "none", english=("0", "13", "100"), words=False),
            box(surface, "row_digits_outlined", (look.OUTLINED,), window - 8 - look.FIGURE_AIR - wide("%", look.UNIT),
                "the window less 8 px and the %", "none", english=("78",), words=False),
            box(surface, "row_dashes", (look.DASHES,), window, "the window", "none", english=("--",), words=False),
            box(surface, "row_unit", (look.UNIT,), window - 8, "the window less 8 px: the sign stands alone, beside the digits", "none",
                english=("%",), words=False),
        ]
    room = look.WIDTH - 2 * look.LEFT
    paces = (look.PACE, look.PACE.at(SMALLEST))
    plate = room - 2 * look.PACE_PADS[0]
    return (
        *found,
        box("floating", "row_share", steps(look.LEDGE, SMALLEST), look.AXIS - look.LEFT - critical - look.WORD_AIR,
            "2 px after CRITICAL's plate", "ellipsis", kinds=("percent",), templates=("{} SHARE",), english=("50% SHARE", "100% SHARE"),
            keys=keys("share.of"), fills=kit.PERCENT),
        box("tooltip", "row_share", (look.LEDGE,), look.AXIS - wide("−53 PTS, UNDER PACE", look.PACE) / 2 - look.PACE_PADS[0] - look.AIR
            - look.LEFT, "4 px before the plate of −53 PTS, UNDER PACE", "drop", kinds=("percent",), templates=("{} SHARE",),
            english=("50% SHARE", "100% SHARE"), keys=keys("share.of"), fills=kit.PERCENT),
        box("tooltip", "row_tenth", (look.UNIT,), window - 8 - look.FIGURE_AIR - wide("99", look.DIGITS) - wide("%", look.UNIT),
            "the window less 8 px, 99 and the %", "none", english=(".4",), words=False),
        box("tooltip", "pace", paces, plate, "the line under a gauge, less the plate's pads", "ellipsis", kinds=("count",),
            templates=("{} PTS, AHEAD OF PACE",), keys=kit.PACE_KEYS, fills=kit.POINTS,
            english=kit.PACES),
        box("tooltip", "pace_short", paces, plate, "the line under a gauge, less the plate's pads", "ellipsis", kinds=("count",),
            templates=("{} PTS",), keys=kit.SHORT_PACE_KEYS, fills=kit.POINTS,
            english=kit.SHORT_PACES),
        box("tooltip", "guard_lead", steps(look.MARK), room - 2 * look.GUARD_PAD, "a line of the guard's screen, less the plate's pads",
            "ellipsis", english=("GUARD ARMED", "GUARD HOLDING"), keys=keys("guard.armed", "guard.holding")),
        box("tooltip", "guard_lines", steps(look.LEDGE, SMALLEST), room, "a line of the guard's screen; a longer one breaks after a comma",
            "wrap", kinds=("percent", "clock", "duration"), templates=("SESSION {}, WEEKLY 90%",),
            english=kit.GUARD_LINES, keys=kit.GUARD_LINE_KEYS,
            compose=lambda language: [line for view in guard_views(language, VARIANT)
                                      for line, _type in look.guard_lines(b._starbase_board(VARIANT), view)]),
        *(box("strip", f"window_tag{part}", tuple(dict.fromkeys((size.key, size.key.at(SMALLEST)))), look.KEY_ROOM, "two letters, or "
              "three at 9 px; past it the first two", "ellipsis", english=("5H", "7D"), keys=keys("window.session", "window.weekly"))
          for part, size in _STRIPS.items()),
        *(box("strip", f"value{part}", (size.value,), size.plate[3] - (size.gauge[1] - size.value_at[0]), "the wide plate less its pad",
              "none", kinds=("percent",), english=("2%", "13%", "100%"), tight=True, words=False) for part, size in _STRIPS.items()),
        box("strip", "value_outlined", (Type(800, 12),), 38 - 3, "the wide plate less its pad; on the two small sizes at 100 % the digits "
            "in an outline are this size", "none", kinds=("percent",), english=("78%",), tight=True, words=False),
        *(box("strip", f"dashes{part}", (size.value.at(tracking=look.DASH_GAP / size.value.size),), size.plate[2], "the narrow plate",
              "none", english=("--",), words=False) for part, size in _STRIPS.items()),
    )


_STRIPS = {"": look.STRIP[36], "_low": look.STRIP[32], "_lowest": look.STRIP[30]}

# As ``python tests/budgets.py --limits`` prints them: a room that moves shows here.
LIMITS: dict[str, float] = {
    "starbase.floating.dominion_status": 57.0, "starbase.floating.dominion_title": 118,
    "starbase.floating.dominion_hold": 106, "starbase.floating.dominion_hold_word": 106,
    "starbase.floating.dominion_guard": 106, "starbase.floating.dominion_age": 92.035,
    "starbase.floating.dominion_message": 260, "starbase.floating.dominion_row_name": 95.946,
    "starbase.floating.dominion_row_word": 62, "starbase.floating.dominion_row_reset": 113.5,
    "starbase.floating.dominion_row_clock": 97.946, "starbase.floating.dominion_row_digits": 54.599,
    "starbase.floating.dominion_row_digits_outlined": 54.599, "starbase.floating.dominion_row_dashes": 72,
    "starbase.floating.dominion_row_unit": 64, "starbase.tooltip.dominion_row_name": 95.946,
    "starbase.tooltip.dominion_row_word": 62, "starbase.tooltip.dominion_row_reset": 113.5,
    "starbase.tooltip.dominion_row_clock": 97.946, "starbase.tooltip.dominion_row_digits": 54.599,
    "starbase.tooltip.dominion_row_digits_outlined": 54.599, "starbase.tooltip.dominion_row_dashes": 72,
    "starbase.tooltip.dominion_row_unit": 64, "starbase.floating.dominion_row_share": 97.946,
    "starbase.tooltip.dominion_row_share": 60.991, "starbase.tooltip.dominion_row_tenth": 22.193,
    "starbase.tooltip.dominion_pace": 244, "starbase.tooltip.dominion_pace_short": 244,
    "starbase.tooltip.dominion_guard_lead": 244, "starbase.tooltip.dominion_guard_lines": 260,
    "starbase.strip.dominion_window_tag": 16, "starbase.strip.dominion_window_tag_low": 16,
    "starbase.strip.dominion_window_tag_lowest": 16, "starbase.strip.dominion_value": 41,
    "starbase.strip.dominion_value_low": 35, "starbase.strip.dominion_value_lowest": 32,
    "starbase.strip.dominion_value_outlined": 35, "starbase.strip.dominion_dashes": 37,
    "starbase.strip.dominion_dashes_low": 31, "starbase.strip.dominion_dashes_lowest": 29,
}
TIGHT = frozenset(f"starbase.{part}" for part in (
    "floating.dominion_row_word", "tooltip.dominion_row_word", "strip.dominion_value", "strip.dominion_value_low",
    "strip.dominion_value_lowest", "strip.dominion_value_outlined"))
NOT_DRAWN = frozenset({"starbase.floating.dominion_hold_word", "starbase.floating.dominion_row_clock",
                       "starbase.tooltip.dominion_row_clock", "starbase.tooltip.dominion_row_tenth"})
_HOLD = ("the hold's longest countdown (CLDR's units) gives up its smaller unit, then its time (common.View.holds); the hover card "
         "shows it whole; no shorter usual word than {word}")
_NAME = "the one word for a weekly limit is long: the row takes the shorter form, FABLE 7J"
_SHARE = "beside a long pace the share goes: the widget has it (the recipe's order)"
_RESET = "a 12-hour clock with its day, as some format tags write it: the word before it goes, and the time stays"


CUTS: dict[str, dict[tuple[str, str], str]] = {
    "fr": {("starbase.floating.dominion_hold", "ATTENTE 23H 59MIN"): _HOLD.format(word="ATTENTE"),
           ("starbase.floating.dominion_row_name", "FABLE HEBDOMADAIRE"): _NAME,
           ("starbase.tooltip.dominion_row_name", "FABLE HEBDOMADAIRE"): _NAME,
           ("starbase.tooltip.dominion_row_share", "100\u00a0% SHARE"): _SHARE},
    "es": {("starbase.floating.dominion_hold", "ESPERA 23 H 59 MIN"): _HOLD.format(word="ESPERA"),
           ("starbase.floating.dominion_hold", "ESPERA 6 DÍAS 23 H"): _HOLD.format(word="ESPERA"),
           ("starbase.tooltip.dominion_row_share", "100\u00a0% SHARE"): _SHARE,
           ("starbase.tooltip.dominion_row_share", "PARTE 100\u00a0%"): _SHARE,
           **{(f"starbase.{surface}.dominion_row_reset", f"HASTA {day}, 12:59\u202fP.\u202fM."): _RESET
              for surface in ("floating", "tooltip") for day in ("LUN", "MAR", "MIÉ", "JUE", "VIE", "SÁB", "DOM")}},
}


def tray_ground(pal: common.Palette) -> tuple[Any, ...]:
    """The screen, and the dark bars of a lit or powered-down spine."""
    return pal.surface, pal.spine_low, pal.spine_base, pal.off_mid, pal.off_low

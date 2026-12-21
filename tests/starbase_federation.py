"""What the shared tests ask of Federation's look (tests/starbase_looks.py): where its guard marks stand, and the width budget of
every run it draws. A room is worked out from the look's constants and, where a wider neighbour takes from it, from the English
beside it. Each gives way as federation.fit_head and fit_line say: the widths here are the types' own, through common.Board."""
from __future__ import annotations

from typing import Any

import starbase_looks as kit
from starbase_looks import ages, guard_views, keys
from usage_monitor.render.skins.starbase import federation as look
from usage_monitor.render.skins.starbase.common import Type

VARIANT = "federation"
Box = tuple[float, float, float, float]


def guard_boxes(rows: tuple[int, ...] = ()) -> list[Box]:
    """The header, then each row the guard holds on, its outline with it."""
    return [(0, 0, look.WIDTH, look.HEAD_H)] + [
        (0, look.ROW_TOP + look.WIDGET.pitch * row - 4, look.WIDTH, look.ROW_TOP + look.WIDGET.pitch * row + 30) for row in rows]


# ── The width budgets ─────────────────────────────────────────────────────────

_STATUS = {"status_word": ("ONLINE", "STALE", "OFFLINE", "NO SIGN-IN", "READING"), "status_word_paused": ("PAUSED",),
           "status_word_retrying": ("RETRYING",)}
_STATUS_KEYS = {
    "status_word": keys("federation.status.live", "status.stale", "federation.status.offline", "federation.status.no_credentials",
                        "status.loading"),
    "status_word_paused": keys("status.paused"), "status_word_retrying": keys("federation.status.rate_limited")}


def boxes(b: Any) -> tuple[Any, ...]:
    """Every run's box. ``b`` is budgets.py, which asks while it is being made."""
    wide, box = kit.box_maker(b, VARIANT)

    chip = (look.CHIP, look.CHIP.at(tracking=0.0))
    ends = look.WIDTH - look.GAP - look.HEAD_LEFT - look.TITLE_PAD - look.TITLE_AIR       # the header's room less the end cap
    title = ends - look.CAP_MOST
    widest_cap = max(wide(word, look.CAP) for words in _STATUS.values() for word in words) + 16
    widest_chip = wide("CAP 99.5%", chip[1]) + 2 * look.CHIP_PADS[1]
    found = [
        box("floating", "title", (look.TITLE, look.TITLE.at(tracking=0.0)), title, "the title block at its least: beside the widest "
            "end cap", "ellipsis", english=("PLAN USAGE", "USAGE"), keys=keys("title.full", "title.short")),
        box("floating", "hold", (look.TITLE,), title, "the title block at its least", "drop", keys=keys("guard.hold_for"),
            english=kit.HELD, fills=kit.COUNTDOWN),
        box("floating", "hold_word", (look.TITLE, look.TITLE.at(tracking=0.0)), title, "the title block at its least", "ellipsis",
            english=("HOLD",), keys=keys("guard.hold")),
        box("floating", "guard", (look.CAP,), ends - widest_cap - look.TITLE_LEAST - 15 - look.GAP,
            "beside the widest English end cap and TITLE_LEAST for the title", "drop", english=("GUARD",), keys=keys("guard.mark")),
        box("floating", "age", (look.AGE,), look.RIGHT - look.HEAD_LEFT, "the bottom bar, from its left end to RIGHT", "none",
            kinds=("age",), templates=("{} AGO",), english=kit.AGED, words=False,
            compose=ages),
        box("floating", "message", look.MESSAGE.steps(), look.RIGHT - look.LEFT - 20, "the pill less 10 px a side", "ellipsis",
            english=("SIGN-IN EXPIRED · USE CLAUDE CODE", "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE",
                     "SIGN-IN REQUIRED · OPEN THE DASHBOARD", "NO CONNECTION · RETRYING"),
            keys=keys("federation.message.expired", "message.refused", "federation.message.no_login", "federation.message.offline"),
            fills=(("product", "product"), ("command", "command"))),
    ]
    for part, words in _STATUS.items():
        pad = {"status_word_paused": 25, "status_word_retrying": 19}.get(part, 16)
        found.append(box("floating", part, look.CAP.steps(), look.CAP_MOST - pad, "the widest end cap (CAP_MOST) less its pads and mark",
                         "ellipsis", english=words, keys=_STATUS_KEYS[part]))
    for surface, form in (("floating", look.WIDGET), ("tooltip", look.CARD)):
        room, gap = form.gauge_end - look.LEFT, look.LINE_GAP
        found += [
            box(surface, "row_name", (look.LABEL,), room - gap - widest_chip, "the first line beside the widest chip; past it the "
                "shorter forms", "ellipsis", english=kit.NAMES, keys=kit.NAME_KEYS + kit.SHORT_NAME_KEYS, fills=kit.NAME),
            box(surface, "row_chip", chip, room - gap - 2 * look.CHIP_PADS[1] - wide("W…", look.LABEL),
                "the first line beside a name cut to one letter", "shrink", kinds=("percent",), templates=("CAP {}",),
                english=("CAUTION", "ALERT", "CAP 95%", "CAP 100%", "HOLD"), tight=True, fills=kit.PERCENT,
                keys=keys("federation.severity.warning", "federation.severity.critical", "cap.tag", "guard.hold")),
            box(surface, "row_share", (look.SECOND,), room - gap - wide("FABLE WEEKLY", look.LABEL), "the first line beside FABLE WEEKLY",
                "drop", kinds=("percent",), templates=("{} SHARE",), english=("50% SHARE", "100% SHARE"), keys=keys("share.of"),
                fills=kit.PERCENT),
            box(surface, "row_value", (look.NUMBER,), look.RIGHT - form.block - 6, "the number's block less 4 px and 2", "none",
                kinds=("percent",), english=("--", "0%", "13%", "100%") + (("38.4%", "99.5%") if form is look.CARD else ()), tight=True,
                words=False),
        ]
    room = look.WIDGET.gauge_end - look.LEFT - look.LINE_GAP - wide("SESSION", look.LABEL)
    found.append(box("floating", "row_reset", (look.SECOND,), room, "the first line beside SESSION", "drop", kinds=("clock",),
                     templates=("RST {}", "RST WED {}"), english=kit.RESETS,
                     keys=keys("resets.at"), fills=kit.CLOCK))
    room = look.RIGHT - look.LEFT
    beside = room - look.INFO_GAP - wide("RST WED 12:59 PM", look.INFO)
    return (
        *found,
        box("tooltip", "resets", look.INFO.steps(), room, "the line under a gauge, LEFT to RIGHT", "ellipsis", kinds=("clock",),
            templates=("RST {}", "RST WED {}"), english=("RST --", *kit.RESETS),
            keys=keys("resets.at", "resets.none"), fills=kit.CLOCK),
        box("tooltip", "pace", (look.INFO,), beside, "beside the widest English reset", "drop", kinds=("count",),
            templates=("{} PTS, AHEAD OF PACE",), keys=kit.PACE_KEYS, fills=kit.POINTS,
            english=kit.PACES),
        box("tooltip", "pace_short", (look.INFO,), beside, "beside the widest English reset", "drop", kinds=("count",),
            templates=("{} PTS",), keys=kit.SHORT_PACE_KEYS, fills=kit.POINTS,
            english=kit.SHORT_PACES),
        box("tooltip", "guard_lead", (look.CAP,), room - 16, "the pill, as wide as the lines at most", "none",
            english=("GUARD ARMED", "GUARD HOLDING"), keys=keys("guard.armed", "guard.holding")),
        box("tooltip", "guard_lines", (look.INFO,), room, "the lines after the pill, broken at spaces", "wrap",
            kinds=("percent", "clock", "duration"), templates=("SESSION {}, WEEKLY 90%",),
            english=kit.GUARD_LINES, keys=kit.GUARD_LINE_KEYS,
            compose=lambda language: [line for view in guard_views(language, VARIANT)
                                      for line in look.guard_lines(b._starbase_board(VARIANT), view)[1]]),
        *(box("strip", f"window_tag{name}", (Type(600, size, 0.05),), 1.7 * size, "the strip grows with its tags; this keeps it under "
              "200 px", "none", english=("5H", "7D"), keys=keys("window.session", "window.weekly"))
          for size, name in ((12, ""), (11, "_low"))),
        *(box("strip", f"value{name}", (Type(700, size, cells=True),), wide("100%", Type(700, size, cells=True)),
              "the block grows with its number; 100% is the widest", "none", kinds=("percent",), english=("--", "2%", "13%", "100%"),
              tight=True, words=False)
          for size, name in ((16, ""), (14, "_low"), (13, "_lowest"))),
    )


# As ``python tests/budgets.py --limits`` prints them: a room that moves shows here.
LIMITS: dict[str, float] = {
    "starbase.floating.federation_title": 82, "starbase.floating.federation_hold": 82, "starbase.floating.federation_hold_word": 82,
    "starbase.floating.federation_guard": 68.125, "starbase.floating.federation_age": 195,
    "starbase.floating.federation_message": 230, "starbase.floating.federation_status_word": 94,
    "starbase.floating.federation_status_word_paused": 85, "starbase.floating.federation_status_word_retrying": 91,
    "starbase.floating.federation_row_name": 123.031, "starbase.floating.federation_row_chip": 149.636,
    "starbase.floating.federation_row_share": 107.555, "starbase.floating.federation_row_value": 56,
    "starbase.floating.federation_row_reset": 135.919, "starbase.tooltip.federation_row_name": 115.031,
    "starbase.tooltip.federation_row_chip": 141.636, "starbase.tooltip.federation_row_share": 99.555,
    "starbase.tooltip.federation_row_value": 64, "starbase.tooltip.federation_resets": 250,
    "starbase.tooltip.federation_pace": 160.962, "starbase.tooltip.federation_pace_short": 160.962,
    "starbase.tooltip.federation_guard_lead": 234, "starbase.tooltip.federation_guard_lines": 250,
    "starbase.strip.federation_window_tag": 20.4, "starbase.strip.federation_window_tag_low": 18.7,
    "starbase.strip.federation_value": 40.93, "starbase.strip.federation_value_low": 35.813,
    "starbase.strip.federation_value_lowest": 33.255,
}
TIGHT = frozenset(f"starbase.{part}" for part in (
    "floating.federation_row_chip", "floating.federation_row_value", "tooltip.federation_row_chip", "tooltip.federation_row_value",
    "strip.federation_value", "strip.federation_value_low", "strip.federation_value_lowest"))
NOT_DRAWN = frozenset({"starbase.floating.federation_hold_word"})
_HOLD = ("beside the widest end cap the hold's longest countdown (CLDR's units) gives up its smaller unit, then its time "
         "(common.View.holds); the hover card shows it whole; no shorter usual word than {word}")
CUTS: dict[str, dict[tuple[str, str], str]] = {
    "fr": {("starbase.floating.federation_hold", "ATTENTE 23H 59MIN"): _HOLD.format(word="ATTENTE")},
    "es": {("starbase.floating.federation_hold", f"ESPERA {time}"): _HOLD.format(word="ESPERA")
           for time in ("23H 59MIN", "23 H 59 MIN", "6 DÍAS 23 H")},
}


def tray_ground(pal: Any) -> tuple[Any, ...]:
    """None: the icon is its plate, its gauge and what is lit."""
    return ()

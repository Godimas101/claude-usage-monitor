"""What the shared tests ask of Empire's look (tests/starbase_looks.py): where its guard marks stand, and the width budget of every
run it draws. A room is worked out from the look's constants and, where a wider neighbour takes from it, from the English beside it.
Each gives way as empire.fit_head and fit_line say: the widths here are the types' own, through common.Board."""
from __future__ import annotations

from typing import Any

import starbase_looks as kit
from starbase_looks import ages, guard_views, keys
from usage_monitor.render.skins.starbase import empire as look

VARIANT = "empire"
Box = tuple[float, float, float, float]


def guard_boxes(rows: tuple[int, ...] = ()) -> list[Box]:
    """The head, then each row the guard holds on, its critical plate with it."""
    return [(0, 0, look.WIDTH, look.HEAD_H)] + [
        (0, look.ROW_TOP + look.WIDGET.pitch * row - 5, look.WIDTH, look.ROW_TOP + look.WIDGET.pitch * row + 38) for row in rows]


# ── The width budgets ─────────────────────────────────────────────────────────

_LIVE, _DOWN = ("TRACKING", "PAUSED"), ("STALE", "NO LINK", "WAIT", "NO ACCESS", "READING")
_DAYS = ("RST SAT", "RST WED", "RST FRI")
_MESSAGES = ("SIGN-IN LAPSED · USE CLAUDE CODE", "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE",
             "NO ACCESS GRANTED · OPEN THE DASHBOARD", "NO LINK. LAST READING SHOWN.")


def boxes(b: Any) -> tuple[Any, ...]:
    """Every run's box. ``b`` is budgets.py, which asks while it is being made."""
    wide, box = kit.box_maker(b, VARIANT)

    title, status = (look.TITLE, look.TITLE.at(tracking=0.04), look.TITLE.at(tracking=0.0)), (look.STATUS, look.STATUS.at(tracking=0.04))
    age, word = (look.AGE, look.AGE.at(tracking=0.0)), (look.WORD, look.TIGHT.word)
    label, second = (look.LABEL, *look.SMALL_LABELS), (look.SECOND, look.TIGHT.second)
    line = (*second, look.SECOND.at(9, 0.0))
    tab = look.RIGHT - sum(look.TAB_PADS) - look.LAMP_W                                    # the head less the name's pads and the lamp
    head = tab - wide("PLAN USAGE", look.TITLE)
    plate = 2 * look.MARK_PAD + look.HEAD_GAP
    live, down = (max(wide(text, status[1]) for text in words) for words in (_LIVE, _DOWN))
    tight = look.LINE - look.LAMPS["critical"] - look.LAMP_GAP - look.TIGHT.gap             # a tight critical row after its lamp
    chip = max(wide(text, word[1]) for text in ("DANGER", "CAP 99.5%")) + 2 * look.TIGHT.pad + look.TIGHT.gap
    calm = look.LINE - 10 - look.LAMP_GAP
    found = [
        box("floating", "title", title, tab - look.LAMP_GAP - live - plate - wide("GUARD", look.MARK),
            "the tab beside the widest English link word and GUARD", "ellipsis", english=("PLAN USAGE", "USAGE"),
            keys=keys("title.full", "title.short")),
        box("floating", "link_word", status, head - look.LAMP_GAP - plate - wide("GUARD", look.MARK), "beside PLAN USAGE and GUARD",
            "ellipsis", english=_LIVE + _DOWN, keys=keys("empire.status.live", "status.paused", "status.stale", "status.offline",
                                                        "status.rate_limited", "empire.status.no_credentials", "status.loading")),
        box("floating", "age", age, head - look.LAMP_GAP - look.HEAD_GAP - live, "beside PLAN USAGE and the widest link word that has "
            "an age", "drop", kinds=("age",), templates=("{} AGO",), words=False, compose=ages,
            english=("12 S AGO", "2 M AGO", "6 M AGO", "41 M AGO", "47 H AGO", "100 D AGO")),
        box("floating", "age_short", age, head - look.LAMP_GAP - look.HEAD_GAP - down, "beside PLAN USAGE and the widest link word",
            "drop", kinds=("age",), words=False, english=("12 S", "41 M", "47 H", "100 D")),
        box("floating", "guard", (look.MARK,), head - look.LAMP_GAP - plate - live, "beside PLAN USAGE and the widest link word",
            "drop", english=("GUARD",), keys=keys("guard.mark")),
        box("floating", "hold", (look.MARK,), head - plate, "beside PLAN USAGE and the lamp alone", "drop",
            english=kit.HELD, keys=keys("guard.hold_for"), fills=kit.COUNTDOWN),
        box("floating", "hold_word", (look.MARK,), head - plate, "beside PLAN USAGE and the lamp alone: the link's word gives way to it",
            "none", english=("HOLD",), keys=keys("guard.hold")),
        box("floating", "message", (look.MESSAGE, look.MESSAGE.at(tracking=0.02), look.MESSAGE.at(tracking=0.0),
                                    look.MESSAGE.at(9, 0.0)), look.LINE - 2 * look.MESSAGE_PADS[1],
            "one line of the plate less 8 px a side; a longer message breaks at its dot", "ellipsis", english=_MESSAGES,
            keys=keys("empire.message.expired", "message.refused", "empire.message.no_login", "empire.message.offline"),
            compose=lambda language: kit.message_parts(
                language, VARIANT, lambda view: look.message_lines(b._starbase_board(VARIANT), view.message or "")[0]),
            note="Two lines of about 40 capitals, broken at the dot (or after the first full stop)."),
    ]
    for surface, value in (("floating", "100"), ("tooltip", "99.9")):
        number = wide(value, look.NUMBER) + wide("%", look.SIGN) + look.TIGHT.before + look.FULL_AFTER
        found += [
            box(surface, "row_name", label, tight - chip - number, "a critical row, tight, beside the widest English word; past it the "
                "shorter names", "ellipsis", english=kit.NAMES, keys=kit.NAME_KEYS + kit.SHORT_NAME_KEYS, fills=kit.NAME),
            box(surface, "row_word", word, tight - number - 2 * look.TIGHT.pad - look.TIGHT.gap - wide("W…", label[-1]),
                "a critical row beside a name cut to one letter", "shrink", kinds=("percent",), templates=("CAP {}",), tight=True,
                english=("RISING", "DANGER", "CAP 95%", "CAP 90%", "CAP 100%", "HOLD"), fills=kit.PERCENT,
                keys=keys("empire.severity.warning", "empire.severity.critical", "cap.tag", "guard.hold")),
            box(surface, "row_value", (look.NUMBER,), wide(value, look.NUMBER), "the row gives way round it", "none", words=False,
                english=("--", "0", "13", "100") + (("38.4", "99.5") if surface == "tooltip" else ())),
            box(surface, "row_sign", (look.SIGN,), wide("%", look.SIGN), "the sign beside the number", "none", words=False, english=("%",)),
        ]
    beside = look.LINE - look.NORMAL.gap - wide("RST WED 12:59 PM", look.SECOND)
    return (
        *found,
        box("floating", "row_share", second, calm - wide("FABLE WEEKLY", look.LABEL) - 2 * look.TIGHT.gap - wide("100", look.NUMBER)
            - wide("%", look.SIGN), "a calm row, tight, beside FABLE WEEKLY and 100%", "drop", kinds=("percent",), templates=("{} SHARE",),
            english=("50% SHARE", "100% SHARE"), keys=keys("share.of"), fills=kit.PERCENT),
        box("floating", "row_reset", second, calm - wide("SESSION", look.LABEL) - 2 * look.NORMAL.gap - look.NORMAL.least,
            "a calm row beside SESSION", "drop", kinds=("clock",), templates=("RST {}", "RST WED {}"), english=(*kit.RESETS, *_DAYS),
            keys=keys("resets.at"), fills=kit.CLOCK),
        # The same two as a tight row sets them: the samples' rows over a cap are tight
        box("floating", "row_word_tight", word[1:], tight - wide("SESSION", look.LABEL) - wide("100%", look.NUMBER) - look.TIGHT.before
            - look.TIGHT.after - 2 * look.TIGHT.pad - look.TIGHT.gap, "a critical row beside SESSION", "shrink", kinds=("percent",),
            templates=("CAP {}",), tight=True, english=("DANGER", "CAP 95%", "CAP 100%"), fills=kit.PERCENT,
            keys=keys("empire.severity.critical", "cap.tag")),
        box("floating", "row_reset_tight", second[1:], calm - wide("SESSION", look.LABEL) - 2 * look.TIGHT.gap - wide("100", look.NUMBER)
            - wide("%", look.SIGN), "a calm row, tight, beside SESSION and 100%", "drop", kinds=("clock",),
            templates=("RST {}", "RST WED {}"), english=("RST 11:39 PM", "RST 10:26 PM", "RST 12:59 PM", "RST WED 12:59 PM"),
            keys=keys("resets.at"), fills=kit.CLOCK),
        box("tooltip", "resets", line, look.LINE, "the line under a gauge, LEFT to RIGHT", "ellipsis", kinds=("clock",),
            templates=("RST {}", "RST WED {}"), english=("RST --", *kit.RESETS), keys=keys("resets.at", "resets.none"), fills=kit.CLOCK),
        box("tooltip", "pace", (look.SECOND,), beside, "beside the widest English reset", "drop", kinds=("count",),
            templates=("{} PTS, AHEAD OF PACE",), keys=kit.PACE_KEYS, fills=kit.POINTS,
            english=kit.PACES),
        box("tooltip", "pace_short", (look.SECOND,), beside, "beside the widest English reset", "drop", kinds=("count",),
            templates=("{} PTS",), keys=kit.SHORT_PACE_KEYS, fills=kit.POINTS,
            english=kit.SHORT_PACES),
        box("tooltip", "guard_lead", (look.LEAD,), look.LINE - 2 * look.NORMAL.pad, "the plate, as wide as the lines at most", "none",
            kinds=("duration",), templates=("HOLD {}",), english=("GUARD ARMED", "HOLD", *kit.HELD),
            keys=keys("guard.armed", "guard.hold", "guard.hold_for"), fills=kit.COUNTDOWN),
        box("tooltip", "guard_facts", line, look.LINE, "a line under the plate: a fact is never broken", "ellipsis",
            kinds=("percent", "clock"), templates=("SESSION {}", "RESUMES FRI {}"),
            english=("SESSION 95%", "WEEKLY 90%", "SESSION 96% (CAP 95%)", "WEEKLY 91% (CAP 90%)", "RESUMES 6:26 PM",
                     "RESUMES 10:26 PM", "RESUMES FRI 7:12 PM", "RESUMES FRI 11:12 PM"),
            keys=kit.NAME_KEYS + keys("guard.limit", "guard.cap", "guard.resumes"),
            compose=lambda language: [fact for view in guard_views(language, VARIANT)
                                      for facts in look.guard_facts(b._starbase_board(VARIANT), view)[1] for fact, _type in facts]),
        box("strip", "window_tag", (look.TAG, look.TAG.at(10), look.TAG.at(9)), look.TAG_ROOM, "the strip grows with its tags; this "
            "keeps it under 200 px", "none", english=("5H", "7D"), keys=keys("window.session", "window.weekly")),
        box("strip", "value", (look.VALUE,), wide("100%", look.VALUE), "the strip grows with its numbers; 100% is the widest", "none",
            kinds=("percent",), english=("--", "2%", "13%", "100%"), tight=True, words=False),
    )


# As ``python tests/budgets.py --limits`` prints them: a room that moves shows here.
LIMITS: dict[str, float] = {
    "starbase.floating.empire_title": 108.121, "starbase.floating.empire_link_word": 78.005,
    "starbase.floating.empire_age": 72.335, "starbase.floating.empire_age_short": 66.964,
    "starbase.floating.empire_guard": 56.335, "starbase.floating.empire_hold": 124.11,
    "starbase.floating.empire_hold_word": 124.11, "starbase.floating.empire_message": 260,
    "starbase.floating.empire_row_name": 119.927, "starbase.floating.empire_row_word": 157.688,
    "starbase.floating.empire_row_value": 38.821, "starbase.floating.empire_row_sign": 13.009,
    "starbase.tooltip.empire_row_name": 113.98, "starbase.tooltip.empire_row_word": 151.74,
    "starbase.tooltip.empire_row_value": 44.769, "starbase.tooltip.empire_row_sign": 13.009,
    "starbase.floating.empire_row_share": 99.901, "starbase.floating.empire_row_reset": 141.95,
    "starbase.floating.empire_row_word_tight": 112.616, "starbase.floating.empire_row_reset_tight": 142.12,
    "starbase.tooltip.empire_resets": 276, "starbase.tooltip.empire_pace": 170.216,
    "starbase.tooltip.empire_pace_short": 170.216, "starbase.tooltip.empire_guard_lead": 258,
    "starbase.tooltip.empire_guard_facts": 276, "starbase.strip.empire_window_tag": 17, "starbase.strip.empire_value": 44.445,
}
TIGHT = frozenset(f"starbase.{part}" for part in (
    "floating.empire_row_word", "floating.empire_row_word_tight", "tooltip.empire_row_word", "strip.empire_value"))
NOT_DRAWN = frozenset({"starbase.floating.empire_hold_word", "starbase.floating.empire_age_short"})
_AGE = "in days the age gives up its words, and the number and its unit stay (common.View.age_short)"
CUTS: dict[str, dict[tuple[str, str], str]] = {
    "fr": {("starbase.tooltip.empire_row_name", "FABLE HEBDOMADAIRE"): "beside a cap's plate and 99.9% the card says FABLE 7J; the "
           "widget has the whole name"},
    "es": {("starbase.floating.empire_age", "HACE 100 DÍAS"): _AGE},
    "tr": {("starbase.floating.empire_age", "100 GÜN ÖNCE"): _AGE},
}


def tray_ground(pal: Any) -> tuple[Any, ...]:
    """The hexagon's frame while the link is down."""
    return (pal.border_dim,)

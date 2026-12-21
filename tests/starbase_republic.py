"""What the shared tests ask of Republic's look (tests/starbase_looks.py): where its guard marks stand, and the width budget of every
run it draws. A room is worked out from the look's constants and, where a wider neighbour takes from it, from the English beside it.
Each gives way as republic.fit_head, fit_line and message_lines say: the widths here are the types' own, through common.Board."""
from __future__ import annotations

from typing import Any

import starbase_looks as kit
from starbase_looks import ages, guard_views, keys
from usage_monitor.render.engine import mix
from usage_monitor.render.skins.starbase import common
from usage_monitor.render.skins.starbase import republic as look

VARIANT = "republic"
Box = tuple[float, float, float, float]


def guard_boxes(rows: tuple[int, ...] = ()) -> list[Box]:
    """The head, then each row the guard holds on."""
    return [(0, 0, look.WIDTH, 31)] + [
        (0, look.ROW_TOP + look.WIDGET.pitch * row, look.WIDTH, look.ROW_TOP + look.WIDGET.pitch * row + 44) for row in rows]


# ── The width budgets ─────────────────────────────────────────────────────────

STATUS_MOST = 149               # the recipe's "about 150 px": the widest status word beside the whole English title


def boxes(b: Any) -> tuple[Any, ...]:
    """Every run's box. ``b`` is budgets.py, which asks while it is being made."""
    wide, box = kit.box_maker(b, VARIANT)

    head = look.HEAD_RIGHT - look.HEAD_LEFT - look.TITLE_GAP - look.TIP * (look.KEY_FOOT - look.KEY_TOP)     # the title and the keys
    title = head - look.LAMP_PADS - STATUS_MOST
    beside = (head - look.KEY_GAP - look.GUARD_PADS - look.LAMP_PADS - wide("RATE LIMIT", look.STATUS)
              - wide("PLAN USAGE", look.TITLE.steps()[-1]))
    room = look.END - look.LEFT
    small = look.LINES[-1]
    keyed = room - small.gap - sum(small.pads) - look.TIP * look.CHIP_H
    reading = 66                        # the recipe's room of a reading, its sign and the px between them with it
    digits = (("floating", "row_number", look.ON_WIDGET), ("tooltip", "row_number", look.ON_CARD), ("tooltip", "row_tenth", look.TENTHS))
    found = [
        box("floating", "title", look.TITLE.steps(), title, "the head beside the widest status word (STATUS_MOST)", "ellipsis",
            english=("PLAN USAGE", "USAGE"), keys=keys("title.full", "title.short")),
        box("floating", "status_word", look.STATUS.steps(), STATUS_MOST, "beside the whole English title", "ellipsis",
            english=("LINKED", "STALE", "NO LINK", "SUSPENDED", "RATE LIMIT", "NO IDENTITY", "AWAITING"),
            keys=keys("republic.status.live", "status.stale", "status.offline", "republic.status.paused",
                      "republic.status.rate_limited", "republic.status.no_credentials", "republic.status.loading")),
        box("floating", "hold", (look.GUARD,), head - look.GUARD_PADS - title, "the head beside the title's room, in the place of "
            "the status", "drop", keys=keys("republic.guard.hold_for"), fills=kit.COUNTDOWN,
            english=("HOLD · 2H 14M", "HOLD · 2D 3H", "HOLD · 23H 59M", "HOLD · 6D 23H")),
        box("floating", "hold_word", (look.GUARD,), beside, "beside RATE LIMIT and the title at its smallest", "none",
            english=("HOLD",), keys=keys("guard.hold")),
        box("floating", "guard", (look.GUARD,), beside, "beside RATE LIMIT and the title at its smallest", "drop", english=("GUARD",),
            keys=keys("guard.mark")),
        box("floating", "age", (look.AGE,), 266 - 75, "the foot band, from the four keys to 266", "none", kinds=("age",),
            templates=("{} AGO",), english=kit.AGED, words=False, compose=ages),
        box("floating", "message", look.MESSAGE.steps(), look.MESSAGE_ROOM, "the message box, one line of its two", "ellipsis",
            english=("CREDENTIALS LAPSED · USE CLAUDE CODE", "REFUSED · RUN /login IN CLAUDE CODE",
                     "IDENTITY NOT SET · OPEN THE DASHBOARD", "NO LINK TO SERVICE"),
            keys=keys("republic.message.expired", "republic.message.refused", "republic.message.no_login",
                      "republic.message.offline"),
            compose=lambda language: kit.message_parts(language, VARIANT, lambda view: look.message_lines(b._starbase_board(VARIANT), view)[1])),
        box("floating", "row_name", tuple(line.type for line in look.LINES), room, "a row's words, LEFT to END", "ellipsis",
            english=kit.NAMES, keys=kit.NAME_KEYS + kit.SHORT_NAME_KEYS, fills=kit.NAME),
        # The frame dump has no FABLE WEEKLY beside a key, only alone and wider: a name it does not draw stands here for one
        box("floating", "row_name_keyed", tuple(line.type for line in look.LINES), keyed - wide("CAP 99.5%", small.chip),
            "beside the widest key; past it the shorter forms", "ellipsis", keys=kit.NAME_KEYS + kit.SHORT_NAME_KEYS, fills=kit.NAME,
            english=("SESSION", "WEEKLY", "OPUS WEEKLY", "OPUS 7D", "WEEKLY SCOPED", "SCOPED", "FABLE")),
        box("floating", "row_key", (look.CHIP, small.chip), keyed - wide("W…", small.type), "beside a name cut to one letter", "shrink",
            kinds=("percent",), templates=("CAP {}",), english=("ELEVATED", "CRITICAL", "CAP 95%", "CAP 100%", "HOLD"), tight=True,
            fills=kit.PERCENT, keys=keys("republic.severity.warning", "severity.critical", "cap.tag", "guard.hold")),
        box("floating", "row_share", look.RESET.steps(0.02), room, "a row's words, LEFT to END", "ellipsis", kinds=("percent",),
            templates=("{} SHARE",), english=("50% SHARE", "100% SHARE"), keys=keys("share.of"), fills=kit.PERCENT),
        box("floating", "row_reset", look.RESET.steps(0.02), room, "a row's words, LEFT to END", "ellipsis", kinds=("clock",),
            templates=("RST {}", "RST WED {}"), english=("RST --", *kit.RESETS), keys=keys("resets.at", "resets.none"),
            fills=kit.CLOCK),
    ]
    found += [box(surface, part, (types.number,), reading - 1 - wide("%", types.sign), "the reading less its sign", "none", words=False,
                  english=("38.4", "99.5") if part == "row_tenth" else ("--", "0", "13", "100")) for surface, part, types in digits]
    found.append(box("floating", "row_sign", (look.ON_WIDGET.sign,), wide("%", look.ON_WIDGET.sign), "its own width", "none",
                     english=("%",), words=False))
    return (
        *found,
        box("tooltip", "pace", look.INFO.steps(0.02), room, "a row's words, LEFT to END", "ellipsis", kinds=("count",),
            templates=("{} PTS, AHEAD OF PACE",), keys=kit.PACE_KEYS, fills=kit.POINTS,
            english=kit.PACES),
        box("tooltip", "pace_short", look.INFO.steps(0.02), room, "a row's words, LEFT to END", "ellipsis", kinds=("count",),
            templates=("{} PTS",), keys=kit.SHORT_PACE_KEYS, fills=kit.POINTS,
            english=kit.SHORT_PACES),
        box("tooltip", "guard_lead", look.TITLE.steps(), look.GUARD_END - look.GUARD_LEFT, "the guard panel", "shrink",
            english=("GUARD ARMED", "GUARD HOLDING"), keys=keys("guard.armed", "guard.holding")),
        box("tooltip", "guard_lines", (look.INFO,), look.GUARD_END - look.GUARD_LEFT, "the guard panel, broken at spaces", "wrap",
            kinds=("percent", "clock", "duration"), templates=("SESSION {}, WEEKLY 90%",),
            english=kit.GUARD_LINES, keys=kit.GUARD_LINE_KEYS,
            compose=lambda language: [line for view in guard_views(language, VARIANT)
                                      for line in look.guard_lines(b._starbase_board(VARIANT), view)]),
        box("strip", "window_tag", look.TAG.steps(), look.TAG_ROOM, "a key's word: the strip grows by 8 px at most", "ellipsis",
            english=("5H", "7D"), keys=keys("window.session", "window.weekly")),
        box("strip", "value", (look.VALUE,), wide("100%", look.VALUE), "100% is the widest a value's column takes", "none",
            kinds=("percent",), english=("--", "2%", "13%", "100%"), tight=True, words=False),
    )


# As ``python tests/budgets.py --limits`` prints them: a room that moves shows here.
LIMITS: dict[str, float] = {
    "starbase.floating.republic_title": 72.1, "starbase.floating.republic_status_word": 149,
    "starbase.floating.republic_hold": 165, "starbase.floating.republic_hold_word": 79.584,
    "starbase.floating.republic_guard": 79.584, "starbase.floating.republic_age": 191, "starbase.floating.republic_message": 224,
    "starbase.floating.republic_row_name": 168, "starbase.floating.republic_row_name_keyed": 93.225,
    "starbase.floating.republic_row_key": 126.66, "starbase.floating.republic_row_share": 168,
    "starbase.floating.republic_row_reset": 168, "starbase.floating.republic_row_number": 56.039,
    "starbase.tooltip.republic_row_number": 56.039, "starbase.tooltip.republic_row_tenth": 57.719,
    "starbase.floating.republic_row_sign": 8.961, "starbase.tooltip.republic_pace": 168,
    "starbase.tooltip.republic_pace_short": 168, "starbase.tooltip.republic_guard_lead": 220,
    "starbase.tooltip.republic_guard_lines": 220, "starbase.strip.republic_window_tag": 19.5,
    "starbase.strip.republic_value": 38.084,
}
TIGHT = frozenset(f"starbase.{part}" for part in ("floating.republic_row_key", "strip.republic_value"))
NOT_DRAWN = frozenset(f"starbase.{part}" for part in ("floating.republic_hold_word", "tooltip.republic_row_tenth"))
CUTS: dict[str, dict[tuple[str, str], str]] = {
    "fr": {("starbase.floating.republic_row_name_keyed", "FABLE HEBDOMADAIRE"):
           "beside the key of a cap with a tenth (SEUIL 99,5%) the row takes its shorter form, FABLE 7J (republic.fit_line); beside "
           "CRITIQUE and a whole cap it stands whole"},
}


def tray_ground(pal: common.Palette) -> tuple[Any, ...]:
    """The plate and its second outline, and the unlit key: live, paused and grey, quiet on purpose as ``track`` is elsewhere."""
    return pal.surface, pal.border_dim, pal.key_deep, pal.key_mid, *(mix(pal.surface, off, 0.35) for off in (pal.stale, pal.text_dim))

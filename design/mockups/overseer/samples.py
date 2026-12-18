"""What the mockups show: the app's own sample states, and the invented numbers of the dashboard figures.

The widget, the strip and the hover card are drawn from WidgetModels that render/dump.py builds, so their percents, times,
ages and guard are the ones the skin will be given. Nothing here words anything: the words are in kit.py (WORDS). The states and the dashboard's
numbers are Starbase's (design/mockups/starbase on its branch), so the themes can be laid side by side.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.dont_write_bytecode = True

from usage_monitor.data.models import ApiStatus, Limit  # noqa: E402
from usage_monitor.render import dump  # noqa: E402
from usage_monitor.render.model import WidgetModel, build_model  # noqa: E402

NOW = dump.SAMPLE_NOW
HISTORY = HERE / "history.json"

# Besides the app's 17 states: a fourth limit, the widest words and numbers a row can hold, and the sign-in the usage API
# turned down (its message is the longest). "tenths" is for the hover card: readings to a tenth, with a word on every row,
# the scoped one too. "full" is for the strip: both values at 100%.
EXTRA_STATES = ("four_rows", "worst", "refused3")
WIDGET_STATES: tuple[str, ...] = dump.DUMP_STATE_NAMES + EXTRA_STATES
HOVER_STATES = ("normal3", "critical", "stale3", "no_credentials", "guard_armed", "guard_hold_session", "tenths")
STRIP_STATES = {"normal": "normal3", "warning": "warning", "critical": "critical", "stale": "stale", "offline": "offline",
                "paused": "paused", "rate_limited": "rate_limited", "loading": "loading", "guard_hold": "guard_hold_session", "full": "full"}
STRIP_HEIGHTS = dump.TASKBAR_HEIGHTS_AT_1X
TASKBARS = {"dark": "#202020", "light": "#f3f3f3"}
TRAY_SIZES = dump.TRAY_SIZES
# tray state -> the sample state whose session row the icon shows, its percent and its severity ("no_reading": no sign-in or
# loading, no percent at all). Paused keeps its reading's colour (Chris, 2026-12-18): paused_warning and paused_critical are the
# paused sample with the warning and the critical sample's session percent.
TRAY_STATES = {"live": "normal3", "paused": "paused", "stale": "stale", "offline": "offline", "limited": "rate_limited",
               "no_reading": "loading", "warning": "warning", "paused_warning": "paused_warning", "critical": "critical",
               "paused_critical": "paused_critical"}
# the link a tray state shows, where its name is not one: a warning or a critical reading is live, or paused
TRAY_LINK = {"warning": "live", "critical": "live", "paused_warning": "paused", "paused_critical": "paused"}
# the percents the tray's check sweeps, for every state: the bolt's fill must never make two link states alike
TRAY_PERCENTS = (0, 1, 13, 50, 78, 93, 100)


def model(name: str) -> WidgetModel:
    """The view model of a sample state, by the name the app gives it, or one of EXTRA_STATES and "full"."""
    if name in dump.DUMP_STATE_NAMES:
        return dump.sample_model(name)
    if name == "refused3":
        return build_model(replace(dump.sample_state("stale3"), signin_refused=403), NOW)
    if name == "four_rows":
        state = dump.sample_state("critical")
        extra = Limit(kind="weekly_scoped", group="weekly", percent=31.0, severity=None, resets_at=NOW + timedelta(days=3),
                      is_active=True, label="OPUS WEEKLY", scope_model="Opus", window_seconds=604800)
        return build_model(replace(state, usage=replace(state.usage, limits=[*state.usage.limits, extra])), NOW)
    if name == "tenths":
        state = dump.sample_state("critical")
        limits = [replace(limit, percent=percent) for limit, percent in zip(state.usage.limits, (99.4, 78.6, 83.2))]
        return build_model(replace(state, usage=replace(state.usage, limits=limits)), NOW)
    if name in ("paused_warning", "paused_critical"):
        state, source = dump.sample_state("paused"), dump.sample_state(name.removeprefix("paused_"))
        session = next(limit.percent for limit in source.usage.limits if limit.kind == "session")
        limits = [replace(limit, percent=session) if limit.kind == "session" else limit for limit in state.usage.limits]
        return build_model(replace(state, usage=replace(state.usage, limits=limits)), NOW)
    if name in ("worst", "full"):
        # a Monday evening, two days before a Wednesday reset at 11:59 PM: the widest reset text English has
        at = datetime(2026, 10, 27, 1, 0, tzinfo=timezone.utc)
        resets = {"session": datetime(2026, 10, 27, 3, 59, tzinfo=timezone.utc)}
        state = dump.sample_state("critical", at)
        limits = [replace(limit, percent=100.0, resets_at=resets.get(limit.kind, datetime(2026, 10, 29, 3, 59, tzinfo=timezone.utc)))
                  for limit in state.usage.limits]
        return build_model(replace(state, usage=replace(state.usage, limits=limits)), at)
    raise KeyError(name)


def tray_reading(state: str) -> tuple[float, str]:
    """The session percent a tray icon shows in ``state``, and its severity as the model gives it (render/model.py
    severity_for: the usage API's word, else 75 % warning and 90 % critical)."""
    row = model(TRAY_STATES[state]).rows[0]
    return row.percent or 0.0, row.severity


def status_key(value: WidgetModel) -> str:
    """The name of a model's status, as the word tables use it: live, stale, offline, paused, rate_limited,
    no_credentials, loading."""
    return ApiStatus(value.status).name.lower()


# ── The dashboard's numbers: invented, the same in every variant ─────────────

DAILY = [18, 26, 9, 31, 12, 44, 15, 22, 8, 38, 27, 14, 52, 19, 33, 11, 24, 48, 17, 29, 61.62, 21, 35, 13, 27, 41, 16, 30, 23, 32.01]
SPARK = [1180, 1196, 1210, 1188, 1224, 1241, 1215, 1199, 1230, 1252, 1236, 1212]

# (title, meta, percent, beside the percent, info chips, elapsed percent, pace verdict, forecast, severity)
_FABLE = ("FABLE WEEKLY", "7-DAY WINDOW", 4, "OF 50% SHARE", ["RESETS SAT 3:12 PM"], 58,
          "−54 PTS, UNDER PACE", "ENDS ~7% · BUDGET 32%/DAY", "normal")
LIMIT_CARDS = {
    "normal": [
        ("SESSION", "5-HOUR WINDOW", 27, "", ["RESETS 7:39 PM", "IN 3 H 27 M"], 31, "−4 PTS, ON PACE", "SAFE UNTIL RESET", "normal"),
        ("WEEKLY", "7-DAY WINDOW", 21, "", ["RESETS SAT 3:12 PM", "IN 2 D 23 H"], 58, "−37 PTS, UNDER PACE",
         "ENDS ~36% · BUDGET 27%/DAY", "normal"),
        _FABLE,
    ],
    "severity": [
        ("SESSION", "5-HOUR WINDOW", 78, "", ["RESETS 7:39 PM", "IN 3 H 27 M"], 31, "+47 PTS, AHEAD OF PACE",
         "LIMIT ~4:38 PM BEFORE RESET", "warning"),
        ("WEEKLY", "7-DAY WINDOW", 93, "", ["RESETS SAT 3:12 PM", "IN 2 D 23 H"], 58, "+35 PTS, AHEAD OF PACE",
         "LIMIT ~11:32 PM BEFORE RESET", "critical"),
        _FABLE,
    ],
}
LIMIT_CARDS["stale"] = LIMIT_CARDS["normal"]


def history() -> dict:
    """The statistics behind the History figure: the dev server's synthetic year on the pinned clock, kept in
    history.json so a build does not have to make it again (refresh_history)."""
    return json.loads(HISTORY.read_text(encoding="utf-8"))


def refresh_history() -> None:
    """Write history.json again from the app's dev data (about two seconds)."""
    from usage_monitor.data.analytics import history_report
    from usage_monitor.ui.devserver import SyntheticHistory
    store = SyntheticHistory("normal", now=lambda: NOW).open()
    try:
        doc = history_report(store, now=NOW)
    finally:
        store.close()
    days = [[d["date"], d["requests"], d["tokens"], round(d["cost_usd"], 2)] for d in doc["days"]]
    grid = [[round(v, 2) for v in row] for row in doc["hour_weekday"]["cost_usd"]]
    slim = {"days": days, "hour_weekday_cost": grid, "streaks": doc["streaks"], "active_days": doc["active_days"],
            "busiest_day": {**doc["busiest_day"], "cost_usd": round(doc["busiest_day"]["cost_usd"], 2)}, "first_use": doc["first_use"]}
    HISTORY.write_text(json.dumps(slim, separators=(",", ":")) + "\n", encoding="utf-8", newline="\r\n")

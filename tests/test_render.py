"""Tests for usage_monitor.render: the view model, the Pillow toolkit, the Nostromo skin and the dump.

Everything renders to memory or to pytest's tmp_path. No window, tray icon or process is created,
so none of these tests needs USAGE_MONITOR_UI_TESTS=1 and all of them run in CI.
"""
from __future__ import annotations

import dataclasses
import logging
import struct
import time
from dataclasses import replace
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from usage_monitor import themes as theme_registry
from usage_monitor.agent import guard as guard_mod
from usage_monitor.data import usage_api
from usage_monitor.i18n import ENGLISH
from usage_monitor.data.models import (
    ApiStatus,
    BurnRate,
    IngestProgress,
    Limit,
    MonitorState,
    PlanInfo,
    UsageSnapshot,
)
from usage_monitor.render import dump, engine, glyphs
from usage_monitor.render.model import (
    SEVERITY_CRITICAL,
    SEVERITY_NORMAL,
    SEVERITY_WARNING,
    STALE_EXPIRED,
    STALE_MESSAGE_EXPIRED,
    STALE_MESSAGE_NO_LOGIN,
    STALE_MESSAGE_REFUSED,
    STALE_NO_LOGIN,
    STALE_REASONS,
    STALE_REFUSED,
    GuardMark,
    WidgetModel,
    age_unit,
    build_model,
    countdown_units,
    elapsed_fraction,
    english_stale_message,
    format_age,
    format_countdown,
    format_resets,
    pace_for,
    reset_day,
    severity_for,
    share_text,
    unknown_kind_names,
    worst_severity,
)
from usage_monitor.render.skins import RenderOptions, coerce_options, get_skin, variant_faces
from usage_monitor.render.skins import gates as gates_skin
from usage_monitor.render.skins import night_city as night_city_skin
from usage_monitor.render.skins import nostromo as nostromo_skin
from usage_monitor.render.skins.nostromo import NostromoSkin, Palette

MOCKUPS = Path(__file__).resolve().parents[1] / "design" / "mockups"

# A fixed local clock: Wednesday 2026-10-21 16:12, the sample clock used across the mockups.
NOW = datetime(2026, 10, 21, 16, 12).astimezone()
PLAN = PlanInfo(subscription_type="max", rate_limit_tier="default_claude_max_5x", name="Max 5x",
                monthly_price_usd=100.0)
ALL_STATES = dump.STATE_NAMES
SCALES = (1.0, 1.25, 1.5, 2.0)
FLOAT_HEIGHTS = {
    "normal3": 126, "normal2": 94, "warning": 126, "critical": 126, "stale": 126,
    "offline": 94, "paused": 94, "rate_limited": 94, "no_credentials": 126, "loading": 94,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def limit(kind: str, percent: float, *, resets_in: timedelta | None = timedelta(hours=2), label: str | None = None,
          severity: str | None = None, active: bool = True, window: int | None = None,
          scope: str | None = None, allowance: float | None = None) -> Limit:
    resets_at = None if resets_in is None else NOW + resets_in
    default_label = {"session": "SESSION", "weekly_all": "WEEKLY"}.get(kind, "FABLE WEEKLY")
    return Limit(
        kind=kind,
        group="session" if kind == "session" else "weekly",
        percent=percent,
        severity=severity,
        resets_at=resets_at,
        is_active=active,
        label=label or default_label,
        scope_model=scope,
        window_seconds=window,
        allowance_pct=allowance,
    )


def state(*limits: Limit, status: ApiStatus = ApiStatus.LIVE, age: timedelta = timedelta(seconds=12),
          with_usage: bool = True) -> MonitorState:
    fetched = NOW - age
    usage = UsageSnapshot(fetched_at=fetched, limits=list(limits)) if with_usage else None
    return MonitorState(
        status=status,
        status_detail="",
        usage=usage,
        usage_fetched_at=fetched if usage is not None else None,
        plan=PLAN,
        windows={},
        burn=BurnRate(),
        unpriced_models=[],
        ingest=IngestProgress(),
        updated_at=NOW,
    )


@lru_cache(maxsize=1)
def themes() -> dict[str, Any]:
    return dump.load_theme_objects()


def nostromo():
    return themes()["nostromo"]


def alpha_extrema(image: Image.Image) -> tuple[int, int]:
    return image.getchannel("A").getextrema()


# ── View model: status, staleness and messages ───────────────────────────────

def test_missing_state_renders_as_loading_with_dashes():
    model = build_model(None, NOW)
    assert model.status is ApiStatus.LOADING
    assert model.status_text == "LOADING"
    assert model.stale is True
    assert model.stale_message is None
    assert model.age_text is None
    assert model.updated_at == NOW
    assert [row.key for row in model.rows] == ["session", "weekly"]
    assert all(row.percent is None and row.time_fraction is None for row in model.rows)


@pytest.mark.parametrize(("status", "text"), [
    (ApiStatus.LOADING, "LOADING"),
    (ApiStatus.LIVE, "LIVE"),
    (ApiStatus.STALE, "STALE"),
    (ApiStatus.OFFLINE, "OFFLINE"),
    (ApiStatus.RATE_LIMITED, "RATE LIMITED"),
    (ApiStatus.NO_CREDENTIALS, "NO LOGIN"),
    (ApiStatus.PAUSED, "PAUSED"),
])
def test_status_text_for_every_status(status, text):
    model = build_model(state(limit("session", 10), limit("weekly_all", 5), status=status), NOW)
    assert model.status_text == text


@pytest.mark.parametrize(("status", "stale", "message"), [
    (ApiStatus.LIVE, False, None),
    (ApiStatus.PAUSED, False, None),
    (ApiStatus.STALE, True, STALE_MESSAGE_EXPIRED),
    (ApiStatus.NO_CREDENTIALS, True, STALE_MESSAGE_NO_LOGIN),
    (ApiStatus.OFFLINE, True, None),
    (ApiStatus.RATE_LIMITED, True, None),
])
def test_stale_flag_and_message_per_status(status, stale, message):
    model = build_model(state(limit("session", 10), limit("weekly_all", 5), status=status), NOW)
    assert model.stale is stale
    assert model.stale_message == message


def test_expired_login_message_text_is_the_agreed_wording():
    # "use", not "open": Claude Code renews the sign-in only when it sends a request, so an idle one lets it run out (#52)
    assert STALE_MESSAGE_EXPIRED == "LOGIN EXPIRED - USE CLAUDE CODE"


# ── Sign-in copy: the view model is neutral, each skin words it as its approved mockup ──────────

NOSTROMO_AUTH_LINES = ["AUTH LINK LOST.", "USE CLAUDE CODE TO RESTORE."]


def mockup_html(theme_id: str) -> str:
    path = MOCKUPS / theme_id / "final.html"
    if not path.is_file():
        pytest.skip(f"{path} is not part of this checkout")
    return path.read_text(encoding="utf-8")


def test_nostromo_words_the_expired_sign_in_as_its_approved_mockup():
    model = dump.sample_model("stale")
    assert model.stale_message == STALE_MESSAGE_EXPIRED          # the neutral default stays in the model
    assert nostromo_skin._message_lines(model) == tuple(NOSTROMO_AUTH_LINES)
    assert "<br>".join(NOSTROMO_AUTH_LINES) in mockup_html("nostromo")


def test_a_sign_in_turned_down_with_403_says_to_run_login_not_to_use_claude_code():
    """#55: using Claude Code does not fix a 403; only a new sign-in does. The command keeps its case."""
    refused = replace(state(limit("session", 10), limit("weekly_all", 5), status=ApiStatus.STALE), signin_refused=403)
    assert build_model(refused, NOW).stale_message == STALE_MESSAGE_REFUSED == "LOGIN REFUSED - RUN /login IN CLAUDE CODE"
    assert build_model(replace(refused, signin_refused=401), NOW).stale_message == STALE_MESSAGE_EXPIRED   # renewed by use
    assert build_model(replace(refused, status=ApiStatus.LIVE), NOW).stale_message is None
    assert nostromo_skin._message_lines(build_model(refused, NOW)) == ("AUTH REFUSED.", "RUN /login IN CLAUDE CODE.")


def test_nostromo_keeps_the_neutral_text_where_it_has_no_wording_of_its_own():
    no_login = dump.sample_model("no_credentials")
    assert no_login.stale_message == STALE_MESSAGE_NO_LOGIN
    assert nostromo_skin._message_lines(no_login) == ("NO LOGIN FOUND", "OPEN THE DASHBOARD")
    for name in ("normal3", "offline", "paused", "rate_limited", "loading"):
        assert nostromo_skin._message_lines(dump.sample_model(name)) is None, name


def test_a_skin_wording_never_leaks_into_the_view_model():
    for name in ("stale", "no_credentials"):
        assert "AUTH LINK" not in (dump.sample_model(name).stale_message or "")


def test_night_city_and_gates_word_the_expired_sign_in_as_their_approved_mockups():
    from usage_monitor.render.skins import gates, night_city

    stale = dump.sample_model("stale")
    band = night_city._band_text(themes()["night_city"], stale)
    assert band == "RELINK // USE CLAUDE CODE"
    assert band.lower() in mockup_html("night_city").lower()
    footer = "".join(run[0] for run in gates._footer_runs(stale))
    assert footer == "Hmm, we lost touch. Send Claude Code a message."
    assert "Hmm, we lost touch.</b> Send Claude Code a message." in mockup_html("gates")


def test_no_usage_keeps_status_but_dashes_the_rows():
    model = build_model(state(status=ApiStatus.OFFLINE, with_usage=False), NOW)
    assert model.status_text == "OFFLINE"
    assert model.age_text is None
    assert [row.percent for row in model.rows] == [None, None]


def test_blink_flag_passes_through():
    assert build_model(state(limit("session", 1)), NOW, blink_on=False).blink_on is False
    assert build_model(state(limit("session", 1)), NOW).blink_on is True


# ── View model: severity ──────────────────────────────────────────────────────

@pytest.mark.parametrize(("api", "percent", "expected"), [
    ("normal", 99.0, SEVERITY_NORMAL),
    ("NORMAL", 99.0, SEVERITY_NORMAL),
    ("warning", 3.0, SEVERITY_WARNING),
    ("critical", 3.0, SEVERITY_CRITICAL),
    ("exceeded", 3.0, SEVERITY_CRITICAL),       # anything worse than warning is critical
])
def test_api_severity_wins_over_percent(api, percent, expected):
    assert severity_for(api, percent) == expected


@pytest.mark.parametrize(("percent", "expected"), [
    (0.0, SEVERITY_NORMAL),
    (74.9, SEVERITY_NORMAL),
    (75.0, SEVERITY_WARNING),
    (89.9, SEVERITY_WARNING),
    (90.0, SEVERITY_CRITICAL),
    (112.0, SEVERITY_CRITICAL),
])
def test_threshold_severity_when_api_is_silent(percent, expected):
    assert severity_for(None, percent) == expected
    assert severity_for("  ", percent) == expected


def test_severity_of_missing_percent_is_normal():
    assert severity_for(None, None) == SEVERITY_NORMAL


def test_worst_severity_ignores_rows_without_data():
    model = build_model(state(limit("session", 95), limit("weekly_all", 10)), NOW)
    assert worst_severity(model.rows) == SEVERITY_CRITICAL
    empty = build_model(state(status=ApiStatus.OFFLINE, with_usage=False), NOW)
    assert worst_severity(empty.rows) == SEVERITY_NORMAL


# ── View model: time windows and pace ─────────────────────────────────────────

def test_time_fraction_uses_default_windows():
    session = limit("session", 10, resets_in=timedelta(hours=3, minutes=27))   # 31 % elapsed
    weekly = limit("weekly_all", 10, resets_in=timedelta(days=3))              # 4/7 elapsed
    model = build_model(state(session, weekly), NOW)
    assert model.rows[0].time_fraction == pytest.approx(0.31, abs=0.001)
    assert model.rows[1].time_fraction == pytest.approx(4 / 7, abs=0.001)


def test_time_fraction_prefers_the_window_seconds_the_api_gives():
    one_hour = limit("session", 10, resets_in=timedelta(minutes=45), window=3600)
    model = build_model(state(one_hour), NOW)
    assert model.rows[0].time_fraction == pytest.approx(0.25, abs=0.001)


def test_time_fraction_is_clamped_and_none_without_reset():
    overdue = limit("session", 10, resets_in=timedelta(hours=-1))
    far = limit("session", 10, resets_in=timedelta(days=30))
    unknown = limit("session", 10, resets_in=None)
    assert build_model(state(overdue), NOW).rows[0].time_fraction == 1.0
    assert build_model(state(far), NOW).rows[0].time_fraction == 0.0
    assert build_model(state(unknown), NOW).rows[0].time_fraction is None


def test_elapsed_fraction_rejects_non_positive_windows():
    assert elapsed_fraction(NOW, 0, NOW) is None
    assert elapsed_fraction(None, 18000, NOW) is None


@pytest.mark.parametrize(("percent", "fraction", "expected"), [
    (70.0, 0.5, "ahead"),        # +20 points
    (30.0, 0.5, "behind"),       # -20 points
    (50.0, 0.5, "on_pace"),
    (60.0, 0.5, "on_pace"),      # exactly +10 is still on pace
    (60.1, 0.5, "ahead"),
    (40.0, 0.5, "on_pace"),     # exactly -10 is still on pace
    (39.9, 0.5, "behind"),      # -10.1 points
    (50.0, None, None),
    (None, 0.5, None),
])
def test_pace_bands(percent, fraction, expected):
    assert pace_for(percent, fraction) == expected


def test_pace_in_the_built_rows():
    ahead = build_model(state(limit("session", 72, resets_in=timedelta(hours=3, minutes=27))), NOW)
    assert ahead.rows[0].pace == "ahead"
    behind = build_model(state(limit("session", 5, resets_in=timedelta(hours=3, minutes=27)),
                               limit("weekly_all", 5, resets_in=timedelta(days=3))), NOW)
    assert behind.rows[0].pace == "behind"
    assert behind.rows[1].pace == "behind"


# ── View model: local reset text ──────────────────────────────────────────────

def test_resets_text_same_local_day_is_clock_only():
    reset = datetime(2026, 10, 21, 19, 39).astimezone()
    assert format_resets(reset, NOW) == "7:39 PM"


def test_resets_text_other_day_adds_weekday():
    reset = datetime(2026, 10, 24, 16, 0).astimezone()
    assert format_resets(reset, NOW) == "Sat 4:00 PM"


def test_resets_text_midnight_and_noon_use_twelve_hour_clock():
    assert format_resets(datetime(2026, 10, 21, 0, 5).astimezone(), NOW) == "12:05 AM"
    assert format_resets(datetime(2026, 10, 21, 12, 30).astimezone(), NOW) == "12:30 PM"


def test_resets_text_in_the_built_row_is_local():
    reset = datetime(2026, 10, 21, 19, 39).astimezone()
    model = build_model(state(limit("session", 10, resets_in=reset - NOW)), NOW)
    assert model.rows[0].resets_text == "7:39 PM"
    assert model.rows[0].resets_at == reset


# ── View model: scoped rows ───────────────────────────────────────────────────

def scoped(percent: float, *, active: bool, allowance: float | None = 50.0) -> Limit:
    return limit("weekly_scoped", percent, label="FABLE WEEKLY", active=active, scope="Fable",
                 allowance=allowance, resets_in=timedelta(days=3))


@pytest.mark.parametrize(("percent", "active", "mode", "shown"), [
    (0.0, False, "auto", False),     # idle scoped row hidden in auto
    (0.5, False, "auto", False),     # below 1 % and not active
    (0.5, True, "auto", True),       # active shows in auto
    (1.0, False, "auto", True),      # 1 % shows in auto
    (0.0, False, "always", True),
    (50.0, True, "never", False),
])
def test_scoped_row_visibility(percent, active, mode, shown):
    model = build_model(state(limit("session", 10), limit("weekly_all", 10), scoped(percent, active=active)),
                        NOW, show_scoped=mode)
    keys = [row.key for row in model.rows]
    assert ("scoped:fable" in keys) is shown


def test_scoped_row_carries_share_text_and_label():
    model = build_model(state(limit("session", 10), limit("weekly_all", 10), scoped(4.0, active=True)), NOW)
    row = next(r for r in model.rows if r.key == "scoped:fable")
    assert row.label == "FABLE WEEKLY"
    assert row.share_text == "50% SHARE"
    assert share_text(None) is None
    assert share_text(33.4) == "33% SHARE"


def test_invalid_show_scoped_mode_is_rejected():
    with pytest.raises(ValueError):
        build_model(state(limit("session", 10)), NOW, show_scoped="sometimes")  # type: ignore[arg-type]


# ── View model: age text ──────────────────────────────────────────────────────

@pytest.mark.parametrize(("seconds", "text"), [
    (0, "0 S AGO"),
    (12, "12 S AGO"),
    (59, "59 S AGO"),
    (60, "1 M AGO"),
    (41 * 60, "41 M AGO"),
    (3 * 3600, "3 H AGO"),
    (47 * 3600, "47 H AGO"),
    (50 * 3600, "2 D AGO"),
    (-30, "0 S AGO"),
])
def test_age_text(seconds, text):
    assert format_age(NOW - timedelta(seconds=seconds), NOW) == text


def test_age_text_in_the_built_model():
    model = build_model(state(limit("session", 10), age=timedelta(seconds=12)), NOW)
    assert model.age_text == "12 S AGO"


def test_row_keys_and_labels_for_the_basic_pair():
    model = build_model(state(limit("session", 10), limit("weekly_all", 20)), NOW)
    assert [(r.key, r.label) for r in model.rows] == [("session", "SESSION"), ("weekly", "WEEKLY")]
    assert [r.percent for r in model.rows] == [10.0, 20.0]


def test_elapsed_time_is_never_negative_for_future_fetch():
    model = build_model(state(limit("session", 10), age=timedelta(seconds=-20)), NOW)
    assert model.age_text == "0 S AGO"


# ── View model: the usage guard (#27) ─────────────────────────────────────────

GUARD_POLICY = {"enabled": True, "session_cap": 95, "weekly_cap": 90, "scoped_cap": None, "stagger_s": 120}


def guarded(*limits: Limit, policy: dict[str, Any] | None = None, **kwargs: Any) -> MonitorState:
    """A state carrying the verdict the real guard (agent/guard.py) gives its limits, so the model is tested on the
    shape the app publishes."""
    plain = state(*limits, **kwargs)
    verdict = guard_mod.evaluate(guard_mod.limits_doc(plain.usage), {**GUARD_POLICY, **(policy or {})}, NOW)
    return replace(plain, guard=verdict)


FABLE = dict(label="FABLE WEEKLY", scope="Fable", allowance=50.0, resets_in=timedelta(days=3))


@pytest.mark.parametrize("block", [
    {},
    None,
    {"state": "off", "over": [], "resume_at": None, "policy": GUARD_POLICY},
    {"state": "sideways"},
    {"state": ""},
    "holding",
    ["armed"],
])
def test_a_guard_that_is_off_missing_or_empty_gives_no_mark(block):
    assert build_model(replace(state(limit("session", 99), limit("weekly_all", 99)), guard=block), NOW).guard is None


def test_no_state_a_state_without_the_field_and_a_directly_built_model_have_no_guard():
    assert build_model(None, NOW).guard is None
    plain = state(limit("session", 10))
    old = SimpleNamespace(status=plain.status, usage=plain.usage, usage_fetched_at=plain.usage_fetched_at,
                          updated_at=plain.updated_at)            # a state from before the guard: no such field
    assert build_model(old, NOW).guard is None                    # type: ignore[arg-type]
    by_hand = WidgetModel(status=ApiStatus.LIVE, status_text="LIVE", age_text=None, rows=[], stale=False,
                          stale_message=None, blink_on=True, updated_at=NOW)
    assert by_hand.guard is None                                  # callers and tests that predate it keep working


def test_a_guard_under_every_cap_is_armed_and_names_the_caps_it_watches():
    model = build_model(guarded(limit("session", 40), limit("weekly_all", 50)), NOW)
    mark = model.guard
    assert isinstance(mark, GuardMark) and mark.state == "armed" and not mark.holding
    assert mark.over_keys == () and mark.over_limits() == []
    assert mark.caps == {"session": 95, "weekly": 90}
    assert mark.watched() == [("session", 95), ("weekly", 90)]
    assert (mark.resume_at, mark.resume_text, mark.resume_in, mark.resume_clock) == (None, None, None, None)


def test_a_limit_without_a_cap_is_not_watched():
    model = build_model(guarded(limit("session", 40), limit("weekly_all", 50), policy={"session_cap": None}), NOW)
    assert model.guard.caps == {"weekly": 90}


def test_a_limit_at_its_cap_is_held_and_its_row_is_named_by_key():
    model = build_model(guarded(limit("session", 96, resets_in=timedelta(hours=2, minutes=14)),
                                limit("weekly_all", 50)), NOW)
    mark = model.guard
    assert mark.state == "holding" and mark.holding
    assert mark.over_keys == ("session",) == (model.rows[0].key,)
    assert mark.readings == {"session": 96.0} and mark.labels["session"] == "session"
    assert mark.over_limits() == [("session", 96.0, 95)]
    weekly = build_model(guarded(limit("session", 10), limit("weekly_all", 91)), NOW)
    assert weekly.guard.over_keys == ("weekly",) == (weekly.rows[1].key,)


def test_with_two_limits_over_their_caps_the_guard_resumes_when_the_last_of_them_resets():
    model = build_model(guarded(limit("session", 97, resets_in=timedelta(hours=1)),
                                limit("weekly_all", 92, resets_in=timedelta(days=1, hours=9))), NOW)
    mark = model.guard
    assert mark.over_keys == ("session", "weekly")
    assert mark.over_limits() == [("session", 97.0, 95), ("weekly", 92.0, 90)]
    assert mark.resume_at == NOW + timedelta(days=1, hours=9) and mark.resume_in == "1D 9H"


def test_a_scoped_limit_over_its_cap_is_keyed_as_its_row_is():
    model = build_model(guarded(limit("session", 10), limit("weekly_all", 10), limit("weekly_scoped", 92, **FABLE),
                                policy={"scoped_cap": 90}), NOW)
    mark = model.guard
    assert model.rows[2].key == "scoped:fable"
    assert mark.over_keys == ("scoped:fable",) == (model.rows[2].key,)
    assert mark.caps == {"session": 95, "weekly": 90, "scoped:fable": 90}
    assert mark.labels["scoped:fable"] == "Fable weekly" and mark.readings == {"scoped:fable": 92.0}


def test_a_scoped_limit_with_no_model_is_keyed_by_its_label_as_its_row_is():
    odd = limit("weekly_scoped", 95, label="OPUS WEEKLY", scope=None, allowance=50.0)
    model = build_model(guarded(limit("session", 10), limit("weekly_all", 10), odd, policy={"scoped_cap": 90}), NOW)
    assert model.rows[2].key == "scoped:opus weekly"
    assert model.guard.over_keys == (model.rows[2].key,)
    assert model.guard.labels[model.rows[2].key] == "opus weekly"


def test_a_scoped_limit_the_widget_hides_is_still_watched_and_named():
    held = guarded(limit("session", 10), limit("weekly_all", 10), limit("weekly_scoped", 92, **FABLE),
                   policy={"scoped_cap": 90})
    model = build_model(held, NOW, show_scoped="never")
    assert [row.key for row in model.rows] == ["session", "weekly"]
    assert model.guard.over_keys == ("scoped:fable",)
    assert model.guard.over_limits() == [("Fable weekly", 92.0, 90)]
    assert model.guard.watched()[-1] == ("Fable weekly", 90)


def test_the_guard_keys_line_up_with_the_row_keys_whatever_the_scoped_labels_are():
    """The guard names a scoped limit by its label and for people by "<model> weekly"; the widgets key a row by its
    model, else its label. Both ways of naming the same limit have to end on the same key."""
    for scope, label in (("Fable", "FABLE WEEKLY"), ("Sonnet 4.5", "CLAUDE SONNET 4.5 WEEKLY"), (None, "DESIGN WEEKLY")):
        scoped = limit("weekly_scoped", 99, label=label, scope=scope, allowance=25.0)
        model = build_model(guarded(limit("session", 1), limit("weekly_all", 1), scoped, policy={"scoped_cap": 90}), NOW)
        assert model.guard.over_keys == (model.rows[2].key,), (scope, label)


@pytest.mark.parametrize(("resets_in", "text"), [
    (timedelta(hours=23, minutes=59), "23H 59M"),
    (timedelta(hours=2, minutes=14), "2H 14M"),
    (timedelta(minutes=9), "9M"),
    (timedelta(seconds=30), "<1M"),
    (timedelta(days=1) - timedelta(seconds=1), "23H 59M"),
])
def test_the_resume_text_is_a_countdown_under_a_day(resets_in, text):
    mark = build_model(guarded(limit("session", 96, resets_in=resets_in), limit("weekly_all", 50)), NOW).guard
    assert mark.resume_text == text == mark.resume_in
    assert mark.resume_at == NOW + resets_in
    assert mark.resume_clock == format_resets(NOW + resets_in, NOW)


def test_the_resume_text_a_day_or_more_away_is_the_reset_time_the_rows_give():
    for resets_in, countdown in ((timedelta(days=2, hours=3), "2D 3H"), (timedelta(days=1), "1D")):
        mark = build_model(guarded(limit("session", 10), limit("weekly_all", 91, resets_in=resets_in)), NOW).guard
        assert mark.resume_text == format_resets(NOW + resets_in, NOW) == mark.resume_clock
        assert mark.resume_in == countdown


def test_a_limit_with_no_reset_time_holds_with_no_resume_time():
    mark = build_model(guarded(limit("session", 99, resets_in=None), limit("weekly_all", 10)), NOW).guard
    assert mark.holding and mark.over_keys == ("session",)
    assert (mark.resume_at, mark.resume_text, mark.resume_in, mark.resume_clock) == (None, None, None, None)


def test_a_resume_time_that_has_passed_since_the_reading_reads_as_under_a_minute():
    """The guard judges a reading once a cycle and the model is built every minute: in between, the countdown runs out."""
    held = guarded(limit("session", 96, resets_in=timedelta(minutes=5)), limit("weekly_all", 10))
    assert build_model(held, NOW + timedelta(minutes=5, seconds=40)).guard.resume_text == "<1M"
    assert build_model(held, NOW + timedelta(minutes=2)).guard.resume_text == "3M"


@pytest.mark.parametrize(("seconds", "text"), [
    (-5, "<1M"), (0, "<1M"), (30, "<1M"), (59, "<1M"), (60, "1M"), (540, "9M"), (3599, "59M"), (3600, "1H"),
    (3660, "1H 1M"), (8040, "2H 14M"), (86340, "23H 59M"), (86399, "23H 59M"), (86400, "1D"), (90000, "1D 1H"),
    (183600, "2D 3H"), (172800, "2D"),
])
def test_countdown_text(seconds, text):
    assert format_countdown(seconds) == text


def test_the_countdown_counts_down_and_the_frame_cache_sees_it():
    """The widgets keep a frame while the model is unchanged (ui/widgets.steady): a countdown that moved is a model that
    differs, so the frame is drawn again."""
    held = guarded(limit("session", 96, resets_in=timedelta(hours=2, minutes=14)), limit("weekly_all", 10))
    now = build_model(held, NOW)
    later = build_model(held, NOW + timedelta(minutes=1))
    assert (now.guard.resume_text, later.guard.resume_text) == ("2H 14M", "2H 13M")
    assert now != later and now == build_model(held, NOW)
    assert now != build_model(replace(held, guard={}), NOW)


def test_a_malformed_guard_block_is_read_as_far_as_it_makes_sense():
    block = {"state": "holding", "resume_at": "not a time", "policy": {"session_cap": "95", "weekly_cap": True},
             "over": [None, "session", 7, {"name": "session", "label": "session", "percent": "96", "cap": 95,
                                           "resets_at": "no"}, {"name": "session"}, {}]}
    mark = build_model(replace(state(limit("session", 96), limit("weekly_all", 10)), guard=block), NOW).guard
    assert mark.holding and mark.over_keys == ("session",)
    assert mark.caps == {"session": 95} and mark.readings == {}
    assert mark.resume_at is None and mark.resume_text is None


def test_a_guard_mark_is_plain_frozen_data():
    mark = build_model(guarded(limit("session", 96), limit("weekly_all", 10)), NOW).guard
    with pytest.raises(dataclasses.FrozenInstanceError):
        mark.state = "armed"                                      # type: ignore[misc]
    assert GuardMark("armed") == GuardMark("armed", (), {}, None, None)


# ── View model: the values the skins word their text from (#90) ──────────────

def test_the_rows_carry_their_kind_scope_share_and_reset_day():
    reset = datetime(2026, 10, 21, 19, 39).astimezone()
    model = build_model(state(limit("session", 10, resets_in=reset - NOW), limit("weekly_all", 20, resets_in=timedelta(days=3)),
                              limit("weekly_scoped", 4, label="FABLE WEEKLY", scope="Fable", allowance=49.5,
                                    resets_in=timedelta(days=3))), NOW)
    assert [row.kind for row in model.rows] == ["session", "weekly_all", "weekly_scoped"]
    assert [(row.scope_model, row.scope_name, row.share_pct) for row in model.rows] == [
        (None, None, None), (None, None, None), ("Fable", "Fable", 49.5)]
    assert model.rows[2].share_text == "50% SHARE"                       # the English text, rounded as before
    assert [(row.resets_same_day, row.resets_weekday) for row in model.rows] == [
        reset_day(row.resets_at, NOW) for row in model.rows]
    assert model.rows[0].resets_same_day is True and model.rows[1].resets_same_day is False
    assert model.rows[1].resets_weekday == (NOW + timedelta(days=3)).astimezone().weekday()
    empty = build_model(None, NOW).rows                                  # no reading: the two rows still have their kind
    assert [(row.kind, row.scope_name, row.share_pct, row.resets_same_day, row.resets_weekday) for row in empty] == [
        ("session", None, None, None, None), ("weekly_all", None, None, None, None)]


@pytest.mark.parametrize(("model_name", "surface", "name"), [
    ("Fable", None, "Fable"), (None, "claude_code", "claude_code"), (None, None, None), ("", "chat", "chat"),
    ("Fable", "chat", "Fable"),
])
def test_a_scoped_row_is_named_for_its_model_else_its_surface(model_name, surface, name):
    scoped = replace(limit("weekly_scoped", 4, label="ANOTHER WEEKLY", allowance=25.0), scope_model=model_name,
                     scope_surface=surface)
    row = build_model(state(limit("session", 10), limit("weekly_all", 10), scoped), NOW).rows[2]
    assert (row.kind, row.scope_model, row.scope_name, row.share_pct) == ("weekly_scoped", model_name, name, 25.0)
    assert row.label == "ANOTHER WEEKLY"                                 # the identity string is left as it is


@pytest.mark.parametrize(("status", "refused", "reason", "message"), [
    (ApiStatus.LIVE, None, None, None),
    (ApiStatus.LIVE, 403, None, None),
    (ApiStatus.PAUSED, None, None, None),
    (ApiStatus.STALE, None, STALE_EXPIRED, STALE_MESSAGE_EXPIRED),
    (ApiStatus.STALE, 401, STALE_EXPIRED, STALE_MESSAGE_EXPIRED),
    (ApiStatus.STALE, 403, STALE_REFUSED, STALE_MESSAGE_REFUSED),
    (ApiStatus.NO_CREDENTIALS, None, STALE_NO_LOGIN, STALE_MESSAGE_NO_LOGIN),
    (ApiStatus.OFFLINE, 403, None, None),
    (ApiStatus.RATE_LIMITED, None, None, None),
    (ApiStatus.LOADING, None, None, None),
])
def test_the_stale_reason_is_a_code_and_the_stale_message_its_english(status, refused, reason, message):
    model = build_model(replace(state(limit("session", 10), status=status), signin_refused=refused), NOW)
    assert (model.stale_reason, model.stale_message) == (reason, message)
    assert english_stale_message(reason) == message
    assert reason is None or reason in STALE_REASONS


GATES_AGE_UNITS = {"s": "s", "m": "min", "h": "h", "d": "d"}


@pytest.mark.parametrize(("seconds", "count", "unit"), [
    (0, 0, "s"), (1, 1, "s"), (59, 59, "s"), (60, 1, "m"), (61, 1, "m"), (3599, 59, "m"), (3600, 1, "h"),
    (3601, 1, "h"), (172799, 47, "h"), (172800, 2, "d"), (1_000_000, 11, "d"), (-30, 0, "s"),
])
def test_the_age_units_change_at_their_boundaries(seconds, count, unit):
    assert age_unit(seconds) == (count, unit)
    model = build_model(state(limit("session", 10), status=ApiStatus.STALE, age=timedelta(seconds=seconds)), NOW)
    assert model.age_text == f"{count} {unit.upper()} AGO"
    assert model.age_seconds == max(0, seconds)                         # whole seconds, never negative
    assert nostromo_skin._age_text(model) == f"{count} {unit.upper()}"
    assert night_city_skin._age_tag(model) == f"{count} {unit.upper()} OLD"
    assert gates_skin._age_label(model) == f"{count} {GATES_AGE_UNITS[unit]}"


@pytest.mark.parametrize(("seconds", "units"), [
    (-5, ()), (59, ()), (60, ((1, "m"),)), (3599, ((59, "m"),)), (3600, ((1, "h"),)), (3660, ((1, "h"), (1, "m"))),
    (86399, ((23, "h"), (59, "m"))), (86400, ((1, "d"),)), (90000, ((1, "d"), (1, "h"))), (183600, ((2, "d"), (3, "h"))),
])
def test_countdown_units(seconds, units):
    assert countdown_units(seconds) == units
    assert format_countdown(seconds) == (" ".join(f"{count}{unit.upper()}" for count, unit in units) or "<1M")


def test_the_guard_mark_carries_the_kinds_and_scopes_it_watches_and_its_resume_time():
    surface = replace(limit("weekly_scoped", 5, label="CHAT WEEKLY", allowance=25.0, resets_in=timedelta(days=3)),
                      scope_surface="chat")
    neither = limit("weekly_scoped", 5, label="WEEKLY SCOPED", allowance=25.0, resets_in=timedelta(days=3))
    held = guarded(limit("session", 10), limit("weekly_all", 91, resets_in=timedelta(days=2, hours=3, minutes=30)),
                   limit("weekly_scoped", 5, **FABLE), surface, neither, policy={"scoped_cap": 90})
    mark = build_model(held, NOW).guard
    keys = ("scoped:fable", "scoped:chat weekly", "scoped:weekly scoped")
    assert mark.kinds == {"session": "session", "weekly": "weekly_all", **dict.fromkeys(keys, "weekly_scoped")}
    assert mark.models == dict(zip(keys, ("Fable", None, None)))
    assert mark.scope_names == dict(zip(keys, ("Fable", "chat", None)))
    assert mark.over_keys == ("weekly",) and mark.resume_in == "2D 3H"
    assert mark.resume_seconds == (2 * 24 + 3) * 3600 + 30 * 60 and countdown_units(mark.resume_seconds) == ((2, "d"), (3, "h"))
    late = build_model(held, mark.resume_at + timedelta(minutes=1)).guard            # past its resume time: 0, not less
    assert late.resume_seconds == 0 and late.resume_in == "<1M"
    local = mark.resume_at.astimezone()
    assert (mark.resume_same_day, mark.resume_weekday) == reset_day(mark.resume_at, NOW) == (False, local.weekday())
    armed = build_model(guarded(limit("session", 10), limit("weekly_all", 10)), NOW).guard
    assert (armed.resume_seconds, armed.resume_same_day, armed.resume_weekday) == (None, None, None)


# ── Engine ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("text", "rgba"), [
    ("#abc", (0xAA, 0xBB, 0xCC, 255)),
    ("#112233", (0x11, 0x22, 0x33, 255)),
    ("#11223344", (0x11, 0x22, 0x33, 0x44)),
    ("#e8a02040", (0xE8, 0xA0, 0x20, 0x40)),
])
def test_parse_color_forms(text, rgba):
    assert engine.parse_color(text) == rgba


@pytest.mark.parametrize("text", ["abc", "#12345", "#zzzzzz", "#1234567", ""])
def test_parse_color_rejects_bad_input(text):
    with pytest.raises(ValueError):
        engine.parse_color(text)


def test_canvas_output_size_follows_scale():
    assert engine.Canvas(280, 126, scale=1.0).finish().size == (280, 126)
    assert engine.Canvas(280, 126, scale=2.0).finish().size == (560, 252)
    assert engine.Canvas(10, 4, scale=1.25).finish().size == (12, 5)


def test_canvas_rectangles_are_exact_before_downsampling():
    # Checked on the 2x buffer: LANCZOS rings at edges, so the exact geometry is read before it.
    canvas = engine.Canvas(10, 4, scale=1.0)
    canvas.fill_rect(2, 1, 5, 3, (255, 0, 0, 255))
    buffer = canvas.image
    assert buffer.getpixel((4, 2)) == (255, 0, 0, 255)
    assert buffer.getpixel((9, 5)) == (255, 0, 0, 255)
    assert buffer.getpixel((10, 5)) == (0, 0, 0, 0)
    assert buffer.getpixel((3, 2)) == (0, 0, 0, 0)


def test_polygon_far_edges_are_exclusive():
    canvas = engine.Canvas(10, 10, scale=1.0)
    canvas.fill_polygon([(2, 2), (6, 2), (6, 6), (2, 6)], (0, 255, 0, 255))
    buffer = canvas.image
    assert buffer.getpixel((4, 4)) == (0, 255, 0, 255)
    assert buffer.getpixel((11, 11)) == (0, 255, 0, 255)
    assert buffer.getpixel((12, 11))[3] == 0
    assert buffer.getpixel((11, 12))[3] == 0


def test_translucent_fill_keeps_straight_alpha():
    canvas = engine.Canvas(4, 4, scale=1.0)
    canvas.fill_rect(0, 0, 4, 4, (255, 255, 255, 128))
    pixel = canvas.finish().getpixel((1, 1))
    assert pixel[:3] == (255, 255, 255)           # colour not darkened by the transparent surround
    assert pixel[3] == 128


def test_dotted_rail_pattern():
    canvas = engine.Canvas(16, 2, scale=1.0)
    canvas.dotted_hline(0, 16, 0, 2, 2, (255, 255, 255, 255))
    row = [canvas.image.getpixel((x, 0))[3] for x in range(32)]
    # 2 px on and 2 px off in logical pixels: 4 buffer px lit, 4 dark, repeating.
    assert row[0:4] == [255] * 4
    assert row[4:8] == [0] * 4
    assert row[8:12] == [255] * 4


def test_rounded_rect_zero_radius_is_plain_rectangle():
    canvas = engine.Canvas(8, 8, scale=1.0)
    layer = canvas.rounded_rect_layer(0, 0, 8, 8, 0)
    assert layer.mask.getextrema() == (255, 255)


def test_split_segments_fills_cells_from_the_left():
    assert engine.split_segments(None, 16) == (0, 0.0)
    assert engine.split_segments(0.0, 16) == (0, 0.0)
    assert engine.split_segments(100.0, 16) == (16, 0.0)
    full, fraction = engine.split_segments(13.0, 16)
    assert full == 2
    assert fraction == pytest.approx(0.08, abs=0.001)
    assert engine.split_segments(150.0, 16) == (16, 0.0)


def test_chamfer_inset_matches_the_css_value():
    body = engine.inset_chamfer(0, 0, 280, 126, 10, 10, 1)
    assert body[0][0] == pytest.approx(10.414, abs=0.01)
    assert body[5][1] == pytest.approx(10.414, abs=0.01)


def test_bgra_byte_helpers_order_and_premultiplication():
    pixel = Image.new("RGBA", (1, 1), (255, 0, 0, 128))
    assert engine.to_bgra_straight(pixel) == bytes((0, 0, 255, 128))
    assert engine.to_bgra_premultiplied(pixel) == bytes((0, 0, 128, 128))
    frame = Image.new("RGBA", (5, 3), (10, 20, 30, 40))
    assert len(engine.to_bgra_straight(frame)) == 5 * 3 * 4
    assert len(engine.to_bgra_premultiplied(frame)) == 5 * 3 * 4


def test_font_cache_returns_the_same_face_for_the_same_key():
    path = str(engine.font_file("vt323/VT323-Regular.ttf"))
    assert engine.load_font(path, 22.0) is engine.load_font(path, 22.0)


def test_bundled_fonts_are_present():
    for relative in ("vt323/VT323-Regular.ttf", "ibmplexmono/IBMPlexMono-SemiBold.ttf",
                     "ibmplexmono/IBMPlexMono-Regular.ttf"):
        assert engine.font_file(relative).is_file(), relative


def test_vignette_darkens_corners_not_centre():
    canvas = engine.Canvas(40, 40, scale=1.0)
    canvas.fill_rect(0, 0, 40, 40, (200, 200, 200, 255))
    canvas.vignette(1.0)
    image = canvas.finish()
    assert image.getpixel((20, 20))[0] > image.getpixel((1, 1))[0]


def test_hazard_stripes_stay_inside_the_polygon():
    canvas = engine.Canvas(40, 10, scale=1.0)
    outline = engine.chamfer_polygon(0, 0, 40, 10, 4, 4)
    canvas.hazard(outline, 0, 40, 0, 4, 4, (255, 179, 0, 255), (9, 9, 9, 255))
    buffer = canvas.image
    assert buffer.getpixel((0, 0))[3] == 0       # the chamfer corner stays clear
    assert buffer.getpixel((60, 2))[3] == 255    # the band is opaque inside the outline
    assert buffer.getpixel((60, 12))[3] == 0     # and stops at its 4 px height


def test_glue_makes_every_space_unbreakable():
    glued = engine.glue("FRI 1:12 AM")
    assert " " not in glued and glued.count(engine.NO_BREAK) == 2


def test_wrap_words_breaks_at_plain_spaces_up_to_the_limit():
    assert engine.wrap_words("aaa bbb ccc ddd", len, 7) == ["aaa bbb", "ccc ddd"]
    assert engine.wrap_words("aaa bbb", len, 99) == ["aaa bbb"]
    assert engine.wrap_words("", len, 7) == []
    assert engine.wrap_words("  aaa   bbb ", len, 7) == ["aaa bbb"]


def test_wrap_words_keeps_a_glued_group_together_and_gives_plain_spaces_back():
    text = f"aaa {engine.glue('bbb ccc')} ddd"
    assert engine.wrap_words(text, len, 8) == ["aaa", "bbb ccc", "ddd"]
    assert engine.wrap_words(text, len, 99) == ["aaa bbb ccc ddd"]


def test_wrap_words_gives_the_first_line_its_own_limit_and_never_splits_a_word():
    assert engine.wrap_words("aaa bbb ccc", len, 7, first_limit=3) == ["aaa", "bbb ccc"]
    assert engine.wrap_words("aaaaaaaaa bbb", len, 4) == ["aaaaaaaaa", "bbb"]


def test_wrap_words_starts_a_first_word_too_wide_for_the_room_beside_the_lead_on_the_next_line():
    assert engine.wrap_words("aaaaa bbb", len, 10, first_limit=3) == ["", "aaaaa bbb"]   # "FABLE WEEKLY" after a long lead
    assert engine.wrap_words("aaa bbb", len, 10, first_limit=3) == ["aaa", "bbb"]


# ── Fonts: the narrow no-break space and the fallback faces (#92) ─────────────

STM = engine.font_file("sharetechmono/ShareTechMono-Regular.ttf")
PLEX = engine.font_file("ibmplexmono/IBMPlexMono-Regular.ttf")


def _text_font_files() -> list[Path]:
    """Every bundled face, and the Windows faces the skins may draw text with that this machine has."""
    names = {name for table in theme_registry._SYSTEM_FACES.values() for _weight, name in table}
    names |= {name for _weight, name in (*gates_skin._STATIC_BODY, *gates_skin._STATIC_MONO)}
    windows = theme_registry._windows_fonts_dir()
    present = [path for name in sorted(names - {"SegoeIcons.ttf"}) if (path := windows / name).is_file()]
    return sorted(engine.bundled_font_root().glob("*/*.ttf")) + present


def _run_fields(run: tuple[Image.Image, int, int, float]) -> tuple[Any, ...]:
    mask, pad, ascent, width = run
    return mask.size, mask.tobytes(), pad, ascent, width


def _ink(mask: Image.Image, pad: int, ascent: int) -> tuple[int, int, bytes]:
    """A run's ink as (left of the pen start, top above the baseline, pixels): equal for the same glyph in any mask."""
    box = mask.getbbox()
    assert box is not None
    return box[0] - pad, box[1] - pad - ascent, mask.crop(box).tobytes()


@pytest.mark.parametrize("path", _text_font_files(), ids=lambda path: path.name)
def test_the_narrow_no_break_space_is_drawn_and_measured_as_a_no_break_space(path):
    """No bundled face has U+202F: Michroma would draw its .notdef box 0.875 em wide where U+00A0 is 0.284."""
    for size in (22.0, 30.0):
        font = engine.load_font(str(path), size)
        for tracking in (0.0, 1.5):
            assert _run_fields(engine._build_run(font, "1\u202f234,5", tracking)) == \
                _run_fields(engine._build_run(font, "1\u00a0234,5", tracking)), (size, tracking)
    assert engine.drawn("1\u202f234 p.\u202fm.") == "1\u00a0234 p.\u00a0m."


def test_a_letter_the_face_lacks_comes_from_its_donor_with_the_donors_own_advance():
    stm, plex = engine.load_font(str(STM), 30.0), engine.load_font(str(PLEX), 30.0)
    donors = (engine.Donor(str(PLEX)),)
    mask, pad, ascent, width = engine._build_run(stm, "ğ", 0.0, donors)
    assert width == plex.getlength("ğ") != stm.getlength("ğ")       # Plex's 0.600 em, not the 0.540 box
    assert _ink(mask, pad, ascent) == _ink(*engine._build_run(plex, "ğ", 0.0)[:3])
    tracking = 1.5
    _, _, _, mixed = engine._build_run(stm, "AğA", tracking, donors)
    assert mixed == pytest.approx(2 * stm.getlength("A") + plex.getlength("ğ") + 3 * tracking)


def test_a_run_that_needs_no_donor_is_the_run_without_donors():
    """Plex's metrics are 23/7 at 22 px against Share Tech Mono's 20/6 and its cell 0.600 em against 0.540: a donor
    that touched a run of characters the face has would move every one of them."""
    font = engine.load_font(str(STM), 22.0)
    for tracking in (0.0, 0.44):
        assert _run_fields(engine._build_run(font, "RST 11:39 PM", tracking, (engine.Donor(str(PLEX)),))) == \
            _run_fields(engine._build_run(font, "RST 11:39 PM", tracking))


def test_the_donors_are_part_of_the_run_cache_key():
    helped, plain = engine.Canvas(40, 20, 1.0), engine.Canvas(40, 20, 1.0)
    font = plain.font("sharetechmono/ShareTechMono-Regular.ttf", 22)
    helped.donors = {font.path: (engine.Donor(str(PLEX)),)}
    with_donor = helped.advance("ğğ", font)                         # cached first, with the donor
    without = plain.advance("ğğ", font)
    assert with_donor == pytest.approx(2 * engine.load_font(str(PLEX), font.size).getlength("ğ") / plain.k)
    assert without == pytest.approx(2 * font.getlength("ğ") / plain.k) and without != with_donor
    _layer, advance = helped.text_layer("ğğ", 0, 15, font)
    assert advance == with_donor


def test_a_donor_with_its_own_characters_draws_them_before_the_runs_face():
    """S3 (#61) takes two letters from another face although its own face has them (a CSS unicode-range)."""
    stm, plex = engine.load_font(str(STM), 30.0), engine.load_font(str(PLEX), 30.0)
    ranged = (engine.Donor(str(PLEX), chars=frozenset("V")),)
    _, _, _, width = engine._build_run(stm, "VAV", 0.0, ranged)
    assert width == pytest.approx(2 * plex.getlength("V") + stm.getlength("A"))
    assert engine.face_index(str(STM), ranged, "A") == 0 and engine.face_index(str(STM), ranged, "ğ") == 0


@pytest.mark.parametrize("size", [11.0, 30.0, 44.0])
@pytest.mark.parametrize("letter", ["İ", "ğ", "Ğ", "ş", "Ş"])
def test_a_donor_glyph_fits_the_runs_mask(letter, size):
    """The run keeps Share Tech Mono's metrics and pad; Plex's capitals with a dot and its descenders still fit."""
    stm, plex = engine.load_font(str(STM), size), engine.load_font(str(PLEX), size)
    mixed = engine._build_run(stm, letter, 0.0, (engine.Donor(str(PLEX)),))
    assert _ink(*mixed[:3]) == _ink(*engine._build_run(plex, letter, 0.0)[:3])


def test_a_font_whose_character_map_cannot_be_read_is_drawn_in_its_own_face(tmp_path, caplog):
    """A truncated donor counts as having nothing, and a face whose map points past its end as having everything:
    either way the run is the one drawn without donors, and the reader logs one warning per file."""
    data = STM.read_bytes()
    truncated = tmp_path / "ShareTechMono-Truncated.ttf"
    truncated.write_bytes(data[:len(data) // 30])
    cmap_at = glyphs._tables(data)[b"cmap"][0]
    broken = bytearray(data)
    for i in range(int.from_bytes(data[cmap_at + 2:cmap_at + 4], "big")):     # each subtable's offset past the end
        at = cmap_at + 4 + 8 * i + 4
        broken[at:at + 4] = (len(data) + 1).to_bytes(4, "big")
    lost = tmp_path / "ShareTechMono-LostMap.ttf"
    lost.write_bytes(bytes(broken))
    stm = engine.load_font(str(STM), 22.0)
    with caplog.at_level(logging.WARNING, logger="usage_monitor.render.glyphs"):
        for _ in range(2):
            assert glyphs.codepoints(str(truncated)) is None and glyphs.codepoints(str(lost)) is None
            assert _run_fields(engine._build_run(stm, "ğA", 0.0, (engine.Donor(str(truncated)),))) == \
                _run_fields(engine._build_run(stm, "ğA", 0.0))
            own = engine.load_font(str(lost), 22.0)
            assert _run_fields(engine._build_run(own, "ğA", 0.0, (engine.Donor(str(PLEX)),))) == \
                _run_fields(engine._build_run(own, "ğA", 0.0))
    warnings = [record.getMessage() for record in caplog.records if record.name == "usage_monitor.render.glyphs"]
    assert len(warnings) == 2 and all("cannot read the character map" in message for message in warnings)


# ── A variant's own face: axes, digit cells and lent letters (#61) ────────────

ANTONIO = str(engine.font_file("antonio/Antonio-Variable.ttf"))
KUFAM = str(engine.font_file("kufam/Kufam-Variable.ttf"))
OXANIUM = str(engine.font_file("oxanium/Oxanium-Variable.ttf"))
MARTIAN = str(engine.font_file("martianmono/MartianMono-Variable.ttf"))
TITILLIUM = str(engine.font_file("titilliumweb/TitilliumWeb-BoldItalic.ttf"))


def test_a_variable_font_is_set_on_the_axes_asked_for_and_a_static_one_stays_as_it_is():
    """Martian Mono is 0.600 em wide at width 75 and 0.750 at its default, 112.5. Pillow gives that default as 112, a whole
    number, so the face set on its weight alone is 0.002 em narrower than the face left as it is."""
    assert engine.load_font(MARTIAN, 1000.0, (("wght", 800.0), ("wdth", 75.0))).getlength("8") == 600.0
    assert engine.load_font(MARTIAN, 1000.0).getlength("8") == 750.0
    assert [axis["default"] for axis in engine.load_font(MARTIAN, 1000.0).get_variation_axes()] == [400, 112]
    assert engine.load_font(MARTIAN, 1000.0, (("wght", 800.0),)).getlength("8") == 748.0
    light, heavy = (engine._build_run(engine.load_font(KUFAM, 100.0, (("wght", weight),)), "I", 0.0) for weight in (400.0, 800.0))
    assert heavy[0].histogram()[255] > 1.5 * light[0].histogram()[255]
    below = engine._build_run(engine.load_font(KUFAM, 100.0, (("wght", 100.0),)), "I", 0.0)     # held to the axis's 400
    assert _run_fields(below) == _run_fields(light)
    for size in (22.0, 30.0):
        assert _run_fields(engine._build_run(engine.load_font(str(PLEX), size, (("wght", 700.0),)), "Ag8", 0.0)) == \
            _run_fields(engine._build_run(engine.load_font(str(PLEX), size), "Ag8", 0.0))


@pytest.mark.parametrize("weight", [500.0, 600.0, 700.0])
def test_digits_in_equal_cells_keep_a_numbers_width_and_stand_in_the_middle(weight):
    """Antonio's digits change width from 500 up (at 700 the 0 is 0.493 em and the 1 0.330), so a number moved as it
    changed. In cells, each is as wide as the widest at that weight, its glyph centred; nothing else moves."""
    face = engine.Face(ANTONIO, (("wght", weight),), digit_cells=True)
    font = engine.load_face(face, 120.0)
    widest = max(font.getlength(digit) for digit in "0123456789")
    assert font.getlength("1") < widest - 2
    for tracking in (0.0, 6.0):
        for digit in "0123456789":
            mask, pad, ascent, width = engine._run(font, digit, tracking)
            assert width == pytest.approx(widest + tracking), digit
            own = engine._build_run(font, digit, tracking)
            shift = _ink(mask, pad, ascent)[0] - _ink(*own[:3])[0]
            assert shift == pytest.approx((widest - font.getlength(digit)) / 2, abs=1.0), digit
        assert engine._run(font, "81%", tracking)[3] == engine._run(font, "11%", tracking)[3]
        assert _run_fields(engine._run(font, "RST PM", tracking)) == _run_fields(engine._build_run(font, "RST PM", tracking))


def test_a_lent_letter_is_drawn_in_the_lenders_face_at_the_runs_weight_and_on_its_baseline():
    """Empire: Kufam's V reads as U at text sizes, so Oxanium lends V and v (CSS unicode-range U+56, U+76)."""
    axes = (("wght", 800.0),)
    kufam, oxanium = engine.load_font(KUFAM, 60.0, axes), engine.load_font(OXANIUM, 60.0, axes)
    face = engine.Face(KUFAM, axes, (engine.Donor(OXANIUM, frozenset("Vv"), axes=axes),))
    font = engine.load_face(face, 60.0)
    for letter in "Vv":
        assert _ink(*engine._run(font, letter, 0.0)[:3]) == _ink(*engine._build_run(oxanium, letter, 0.0)[:3])
        assert _ink(*engine._run(font, letter, 0.0)[:3]) != _ink(*engine._build_run(kufam, letter, 0.0)[:3])
    _, _, _, width = engine._run(font, "LIVE", 0.0)
    assert width == pytest.approx(sum(kufam.getlength(ch) for ch in "LIE") + oxanium.getlength("V"))
    assert engine._build_run(engine.load_font(OXANIUM, 60.0), "V", 0.0)[3] != oxanium.getlength("V")    # 200, its default


# The face of each Starbase variant's figures at 800, and how wide it draws a glyph, in em: what makes the face its own.
VALUE_FACES = {
    "federation": (engine.Face(ANTONIO, (("wght", 800.0),), digit_cells=True), "1", 0.493),        # as wide as its 0
    "empire": (engine.Face(KUFAM, (("wght", 800.0),), (engine.Donor(OXANIUM, frozenset("Vv"), axes=(("wght", 800.0),)),)),
               "V", 0.674),                                                                            # Oxanium's V at 800
    "republic": (engine.Face(TITILLIUM, (("wght", 800.0),)), "8", 0.560),
    "dominion": (engine.Face(MARTIAN, (("wght", 800.0), ("wdth", 75.0))), "8", 0.600),
}


@pytest.mark.parametrize("variant_id", VALUE_FACES)
def test_a_canvas_draws_with_the_faces_of_a_variant(variant_id):
    """What a skin does: Canvas.faces from variant_faces, then font() and text as ever. Each variant's face comes through
    whole (its file, axes, lent letters and digit cells) and is drawn so. Two weights of one variable file are two runs, and
    a canvas without the variant's faces is not touched by them."""
    theme = theme_registry.get_theme("starbase")
    faces = variant_faces(theme, theme.variant(variant_id), {"value": ("display", "800"), "label": ("body", "semibold"),
                                                            "data": ("mono", "regular")})
    assert set(faces) == {"value", "label", "data"}
    whole, glyph, em = VALUE_FACES[variant_id]
    assert faces["value"] == whole
    canvas = engine.Canvas(200, 40, 1.0)
    canvas.faces = faces
    value, label = canvas.font("value", 21), canvas.font("label", 21)
    assert canvas.font_donors(value) == faces["value"].donors
    assert canvas.advance(glyph, canvas.font("value", 500)) == pytest.approx(em * 500, abs=1)      # large: no hinting to a pixel
    assert canvas.advance("13%", value) == canvas.advance("98%", value)      # no number moves as its digits change
    assert _run_fields(engine._run(value, "SESSION", 0.0)) != _run_fields(engine._run(label, "SESSION", 0.0))
    layer, advance = canvas.text_layer("OVERVIEW", 0, 25, value)
    assert layer.mask.getbbox() is not None and advance == canvas.advance("OVERVIEW", value)
    plain = engine.Canvas(200, 40, 1.0)
    assert plain.font("ibmplexmono/IBMPlexMono-Regular.ttf", 21) is engine.load_font(str(PLEX), 42.0)


def test_variant_faces_leaves_out_a_face_found_nowhere_and_adds_a_declared_fallback():
    night_city = theme_registry.get_theme("night_city")
    blackwall = night_city.default_variant
    faces = variant_faces(night_city, blackwall, {"value": ("mono", "regular")})
    assert [donor.path for donor in faces["value"].donors] == \
        [str(path) for path in theme_registry.fallback_paths(night_city, "mono")]
    lost = replace(night_city, fonts={**night_city.fonts, "mono": {"family": "No Such Typeface"}})
    assert variant_faces(lost, blackwall, {"value": ("mono", "regular")}) == {}


# ── The character-map reader refuses a damaged map (#92 review) ───────────────

RAJDHANI = engine.font_file("rajdhani/Rajdhani-Bold.ttf")


@dataclasses.dataclass(frozen=True)
class _Map4:
    """Where a bundled face keeps the (3, 1) format 4 subtable the reader picks, and the table directory's entries."""
    entries: dict[bytes, int]                       # tag -> its entry in the table directory
    base: int                                       # the cmap table
    at: int                                         # the subtable
    segments: int

    def array(self, n: int) -> int:
        """Where array ``n`` starts: 0 endCode, 1 startCode, 2 idDelta, 3 idRangeOffset, 4 the glyph id array."""
        return self.at + 14 + 2 * self.segments * n + (2 if n else 0)

    def word(self, data: bytes, n: int, k: int) -> int:
        return struct.unpack_from(">H", data, self.array(n) + 2 * k)[0]

    def put(self, data: bytearray, n: int, k: int, value: int) -> None:
        struct.pack_into(">H", data, self.array(n) + 2 * k, value)


def _map4(data: bytes) -> _Map4:
    count = struct.unpack_from(">H", data, 4)[0]
    entries = {bytes(data[12 + 16 * i:16 + 16 * i]): 12 + 16 * i for i in range(count)}
    base = struct.unpack_from(">I", data, entries[b"cmap"] + 8)[0]
    subtables: dict[tuple[int, int], int] = {}
    for i in range(struct.unpack_from(">H", data, base + 2)[0]):
        platform, encoding, offset = struct.unpack_from(">HHI", data, base + 4 + 8 * i)
        subtables.setdefault((platform, encoding), base + offset)
    assert next(key for key in glyphs.SUBTABLES if key in subtables) == (3, 1)
    at = subtables[(3, 1)]
    assert struct.unpack_from(">H", data, at)[0] == 4
    return _Map4(entries, base, at, struct.unpack_from(">H", data, at + 6)[0] // 2)


def _ranged_segment(data: bytes, m: _Map4) -> int:
    """A segment, not the last one, whose glyph ids are read through idRangeOffset."""
    return next(k for k in range(m.segments - 1) if m.word(data, 3, k))


def _segment_count_inflated(data: bytearray, m: _Map4) -> None:
    data[m.at + 6] = 0x7F                               # the review's one byte: segCountX2's high byte


def _segment_overlaps_the_one_before(data: bytearray, m: _Map4) -> None:
    k = m.segments // 2
    m.put(data, 1, k, m.word(data, 0, k - 1))           # it starts where the one before it ends


def _segment_starts_after_it_ends(data: bytearray, m: _Map4) -> None:
    k = m.segments // 2
    m.put(data, 1, k, m.word(data, 0, k) + 1)


def _subtable_runs_past_the_cmap(data: bytearray, m: _Map4) -> None:
    struct.pack_into(">I", data, m.entries[b"cmap"] + 12, m.at - m.base + 16)   # the cmap ends inside its header


def _glyph_read_past_the_cmap(data: bytearray, m: _Map4) -> None:
    k = _ranged_segment(data, m)
    end = m.base + struct.unpack_from(">I", data, m.entries[b"cmap"] + 12)[0]
    offset = end - (m.array(3) + 2 * k)                 # the segment's first glyph id sits right at the cmap's end
    assert 0 < offset < 0x10000 and end + 2 * (m.word(data, 0, k) - m.word(data, 1, k) + 1) <= len(data)
    m.put(data, 3, k, offset)


def _glyph_read_before_the_glyph_ids(data: bytearray, m: _Map4) -> None:
    m.put(data, 3, _ranged_segment(data, m), 2)         # it points at the next segment's idRangeOffset


def _assert_refused(path: Path, data: bytes, caplog: Any) -> None:
    """The reader gives None for ``data`` at once, and logs one warning across two calls."""
    path.write_bytes(data)
    with caplog.at_level(logging.WARNING, logger="usage_monitor.render.glyphs"):
        began = time.perf_counter()
        for _ in range(2):
            assert glyphs.cmap(str(path)) is None and glyphs.codepoints(str(path)) is None
        assert time.perf_counter() - began < 1.0
    warnings = [record.getMessage() for record in caplog.records if record.name == "usage_monitor.render.glyphs"]
    assert len(warnings) == 1 and "cannot read the character map" in warnings[0], warnings


FORMAT_4_DAMAGE = [
    (RAJDHANI, _segment_count_inflated),
    (RAJDHANI, _segment_overlaps_the_one_before),
    (RAJDHANI, _segment_starts_after_it_ends),
    (RAJDHANI, _subtable_runs_past_the_cmap),
    (STM, _glyph_read_past_the_cmap),
    (STM, _glyph_read_before_the_glyph_ids),
]


@pytest.mark.parametrize("face, damage", FORMAT_4_DAMAGE, ids=[damage.__name__[1:] for _, damage in FORMAT_4_DAMAGE])
def test_a_damaged_format_4_map_is_refused_at_once(face, damage, tmp_path, caplog):
    """One byte, segCountX2's high byte, made the reader walk 16,000 garbage segments for about a minute and claim
    nearly the whole BMP, where FreeType opens the copy at once (#92 review). A map that breaks its format's rules is
    now unreadable: None and one warning, so the face is drawn as before fallbacks existed."""
    data = bytearray(face.read_bytes())
    damage(data, _map4(data))
    _assert_refused(tmp_path / face.name, bytes(data), caplog)


def test_an_undamaged_copy_reads_as_the_face_itself(tmp_path):
    for face in (RAJDHANI, STM):
        _map4(face.read_bytes())
        copy = tmp_path / face.name
        copy.write_bytes(face.read_bytes())
        assert dict(glyphs.cmap(str(copy))) == dict(glyphs.cmap(str(face)))
        assert len(glyphs.cmap(str(face))) > 200


def test_a_glyph_id_past_the_glyph_count_is_dropped_and_a_font_without_maxp_keeps_every_id(tmp_path):
    """As FreeType drops it (FT_Get_Char_Index gives 0 for an id at or above maxp's numGlyphs)."""
    data = RAJDHANI.read_bytes()
    m = _map4(data)
    whole = dict(glyphs.cmap(str(RAJDHANI)))
    fewer = bytearray(data)
    struct.pack_into(">H", fewer, struct.unpack_from(">I", data, m.entries[b"maxp"] + 8)[0] + 4, 100)
    (tmp_path / "fewer.ttf").write_bytes(bytes(fewer))
    kept = {code: glyph for code, glyph in whole.items() if glyph < 100}
    assert 0 < len(kept) < len(whole)
    assert dict(glyphs.cmap(str(tmp_path / "fewer.ttf"))) == kept
    unnamed = bytearray(data)
    unnamed[m.entries[b"maxp"]:m.entries[b"maxp"] + 4] = b"maxq"
    (tmp_path / "no-maxp.ttf").write_bytes(bytes(unnamed))
    assert dict(glyphs.cmap(str(tmp_path / "no-maxp.ttf"))) == whole


def _format_12_font(groups: list[tuple[int, int, int]], *, length: int | None = None,
                    glyph_count: int = 0xFFFF) -> bytes:
    """A font file the reader can read (FreeType cannot: it has only a cmap and a maxp). Its cmap is one (3, 10)
    format 12 subtable of ``groups`` (first, last, first glyph id), whose length field can lie."""
    length = 16 + 12 * len(groups) if length is None else length
    subtable = struct.pack(">HHIII", 12, 0, length, 0, len(groups))
    subtable += b"".join(struct.pack(">III", *group) for group in groups)
    tables = ((b"cmap", struct.pack(">HHHHI", 0, 1, 3, 10, 12) + subtable),
              (b"maxp", struct.pack(">IH", 0x00005000, glyph_count)))
    offset, directory, body = 12 + 16 * len(tables), b"", b""
    for tag, table in tables:
        directory += struct.pack(">4sIII", tag, 0, offset + len(body), len(table))
        body += table
    return struct.pack(">IHHHH", 0x00010000, len(tables), 0, 0, 0) + directory + body


GROUPS = [(0x41, 0x43, 10), (0x1F600, 0x1F601, 20), (0x10FFF0, 0x10FFFF, 30)]


def test_a_format_12_map_is_read_up_to_the_glyph_count(tmp_path):
    (tmp_path / "groups.ttf").write_bytes(_format_12_font(GROUPS))
    assert dict(glyphs.cmap(str(tmp_path / "groups.ttf"))) == {
        0x41: 10, 0x42: 11, 0x43: 12, 0x1F600: 20, 0x1F601: 21, **{0x10FFF0 + i: 30 + i for i in range(16)}}
    (tmp_path / "few.ttf").write_bytes(_format_12_font(GROUPS, glyph_count=12))
    assert dict(glyphs.cmap(str(tmp_path / "few.ttf"))) == {0x41: 10, 0x42: 11}


FORMAT_12_DAMAGE = {
    "groups_past_its_length": _format_12_font(GROUPS, length=16 + 12 * 2),
    "length_past_the_cmap": _format_12_font(GROUPS, length=16 + 12 * 4),
    "groups_overlap": _format_12_font([(0x41, 0x50, 1), (0x50, 0x60, 20)]),
    "groups_out_of_order": _format_12_font([(0x100, 0x110, 1), (0x41, 0x50, 20)]),
    "group_starts_after_it_ends": _format_12_font([(0x41, 0x43, 1), (0x50, 0x48, 20)]),
    "group_passes_u_10ffff": _format_12_font([(0x41, 0x43, 1), (0x10FFF0, 0x110005, 20)]),
}


@pytest.mark.parametrize("name", list(FORMAT_12_DAMAGE))
def test_a_damaged_format_12_map_is_refused_at_once(name, tmp_path, caplog):
    """numGroups and each group's range came from the file unchecked: a large one hung the reader or ran it out of
    memory (#92 review). The groups must fit the subtable and the cmap, ascend without overlap and stop at U+10FFFF."""
    _assert_refused(tmp_path / f"{name}.ttf", FORMAT_12_DAMAGE[name], caplog)


# ── Options ───────────────────────────────────────────────────────────────────

def test_coerce_options_accepts_none_mapping_and_object():
    assert coerce_options(None) == RenderOptions()
    assert coerce_options({"text_fx": False}).text_fx is False
    custom = RenderOptions(transparent_bg=True)
    assert coerce_options(custom) is custom


def test_coerce_options_rejects_unknown_names():
    with pytest.raises(ValueError):
        coerce_options({"glow": True})
    with pytest.raises(TypeError):
        coerce_options(42)  # type: ignore[arg-type]


# ── Skin registry ─────────────────────────────────────────────────────────────

def test_get_skin_returns_each_theme_skin_and_falls_back_to_nostromo():
    import importlib.util

    from usage_monitor.render import skins

    assert isinstance(get_skin("nostromo"), NostromoSkin)
    for theme_id, (module_name, class_name) in skins.SKIN_CLASSES.items():
        skin = get_skin(theme_id)
        if importlib.util.find_spec(f"usage_monitor.render.skins.{module_name}") is None:
            assert isinstance(skin, NostromoSkin)   # not built yet: renders through Nostromo
        else:
            assert type(skin).__name__ == class_name
    assert isinstance(get_skin(None), NostromoSkin)
    assert isinstance(get_skin("no-such-theme"), NostromoSkin)


# ── Palette and tokens ────────────────────────────────────────────────────────

@pytest.mark.parametrize("variant_id", ["amber", "green", "white", "red", "blue", "purple"])
def test_palette_tokens_come_from_the_variant(variant_id):
    theme = nostromo()
    variant = theme.variant(variant_id)
    palette = Palette.for_variant(theme, variant)
    colors = variant.colors
    assert palette.crt == engine.parse_color(colors["bg"])
    assert palette.hot == engine.parse_color(colors["text_bright"])
    assert palette.main == engine.parse_color(colors["text"])
    assert palette.bright == engine.parse_color(colors["accent"])
    assert palette.label == engine.parse_color(colors["text_dim"])
    assert palette.ghost == engine.parse_color(colors["track"])
    assert palette.rule == engine.parse_color(colors["border_dim"])
    assert palette.glow == engine.parse_color(colors["glow"])
    assert palette.glow_soft == engine.parse_color(theme.extras["variant_tokens"][variant_id]["glow_soft"])


def test_stale_palette_drops_tones_and_halos():
    palette = Palette.for_variant(nostromo(), nostromo().variant("amber"))
    stale = palette.stale_tones()
    assert stale.main == stale.bright == stale.hot == palette.stale
    assert stale.glow[3] == 0 and stale.glow_soft[3] == 0
    assert stale.message == palette.message        # the auth box keeps its label tone


def test_variant_tokens_are_read_when_variant_has_no_extras():
    theme = nostromo()
    bare = replace(theme.variant("amber"), extras={})
    palette = Palette.for_variant(theme, bare)
    assert palette.ink == engine.parse_color(theme.extras["variant_tokens"]["amber"]["ink"])


# ── Floating widget: every variant x state x scale ───────────────────────────

@pytest.mark.parametrize("variant_id", ["amber", "green", "white", "red", "blue", "purple"])
def test_every_variant_renders_every_state_at_every_scale(variant_id):
    theme = nostromo()
    variant = theme.variant(variant_id)
    skin = get_skin("nostromo")
    for name in ALL_STATES:
        model = dump.sample_model(name)
        for scale in SCALES:
            image = skin.render_floating(model, theme, variant, scale, None)
            height = FLOAT_HEIGHTS[name]
            assert image.mode == "RGBA"
            assert image.size == (round(280 * scale), round(height * scale)), (name, scale)
            low, high = alpha_extrema(image)
            assert low == 0 and high == 255, (name, scale)     # real alpha: clear corners, solid body


def test_floating_size_matches_rendered_size():
    skin = get_skin("nostromo")
    for name in ALL_STATES:
        model = dump.sample_model(name)
        for scale in SCALES:
            image = skin.render_floating(model, nostromo(), nostromo().variant("amber"), scale, None)
            assert skin.floating_size(nostromo(), model, scale) == image.size


def test_frame_height_is_94_for_two_rows_and_126_for_three():
    model_two = build_model(state(limit("session", 10), limit("weekly_all", 5)), NOW)
    model_three = build_model(state(limit("session", 10), limit("weekly_all", 5), scoped(3.0, active=True)), NOW)
    skin = get_skin("nostromo")
    assert skin.floating_size(nostromo(), model_two, 1.0) == (280, 94)
    assert skin.floating_size(nostromo(), model_three, 1.0) == (280, 126)


def test_transparent_background_removes_the_plate():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    model = dump.sample_model("normal3")
    solid = skin.render_floating(model, theme, variant, 1.0, None)
    clear = skin.render_floating(model, theme, variant, 1.0, {"transparent_bg": True})
    solid_coverage = sum(1 for a in solid.getchannel("A").getdata() if a > 128)
    clear_coverage = sum(1 for a in clear.getchannel("A").getdata() if a > 128)
    assert clear_coverage < solid_coverage * 0.5
    assert clear.getpixel((0, 0))[3] == 0            # corners stay clear either way


def test_text_fx_off_removes_scanlines_from_the_plate():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    model = dump.sample_model("stale")      # stale has no halos, so only the scanlines differ
    on = skin.render_floating(model, theme, variant, 1.0, {"text_fx": True})
    off = skin.render_floating(model, theme, variant, 1.0, {"text_fx": False})
    # The box x 150..230, y 62..74 holds no content. One row in three is a scanline row, which
    # darkens to 70 %, so the box averages about 0.9 of its unscanned brightness.
    box = (150, 62, 230, 74)
    mean_on = sum(on.convert("L").crop(box).getdata()) / ((box[2] - box[0]) * (box[3] - box[1]))
    mean_off = sum(off.convert("L").crop(box).getdata()) / ((box[2] - box[0]) * (box[3] - box[1]))
    assert mean_on < mean_off
    assert 0.85 <= mean_on / mean_off <= 0.95


def test_critical_state_draws_the_hazard_band_and_others_do_not():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")

    def bright_in_band(image: Image.Image) -> int:
        count = 0
        for y in range(4):
            for x in range(image.width):
                r, g, b, a = image.getpixel((x, y))
                if a > 200 and r > 200 and g > 140 and b < 60:
                    count += 1
        return count

    assert bright_in_band(skin.render_floating(dump.sample_model("critical"), theme, variant, 1.0, None)) > 20
    assert bright_in_band(skin.render_floating(dump.sample_model("normal3"), theme, variant, 1.0, None)) == 0


def _rgb_at(image: Image.Image, x: float, y: float, scale: float) -> tuple[int, int, int]:
    """The colour at a logical coordinate of a frame rendered at ``scale`` (a cell interior is flat)."""
    return image.getpixel((round(x * scale), round(y * scale)))[:3]


def _near(actual: tuple[int, int, int], expected: tuple[int, ...]) -> bool:
    return all(abs(a - e) <= 2 for a, e in zip(actual, expected[:3]))


@pytest.mark.parametrize(("severity", "percent", "emphasis"), [
    (SEVERITY_NORMAL, 52.0, "main"),
    (SEVERITY_WARNING, 80.0, "bright"),
    (SEVERITY_CRITICAL, 90.0, "hot"),
])
def test_a_part_lit_pip_stays_main_while_the_full_pips_take_the_severity_colour(severity, percent, emphasis):
    """In the approved CSS only a full cell (.on) turns --bright for a warning and --hot for a critical
    limit; a part-lit cell (.part) is always --main. The skin used to light both in the severity colour,
    so the boundary cell looked one cell too bright."""
    theme = nostromo()
    palette = Palette.for_variant(theme, theme.variant("amber"))
    skin = get_skin("nostromo")
    model = build_model(state(limit("session", percent, severity=severity), limit("weekly_all", 10.0)), NOW)
    scale = 2.0
    image = skin.render_floating(model, theme, theme.variant("amber"), scale, {"text_fx": False})

    full, fraction = engine.split_segments(percent, 16)
    partial_w = round(fraction * 12)
    assert full < 16 and partial_w >= 4                      # the sample row really has a part-lit cell
    y = 28 + 21 + 4                                           # row 1, vertical middle of the 8 px pips
    full_cell = _rgb_at(image, 14 + 16 * (full - 1) + 6, y, scale)
    partial_cell = _rgb_at(image, 14 + 16 * full + partial_w / 2, y, scale)
    ghost_cell = _rgb_at(image, 14 + 16 * 15 + 6, y, scale)
    assert _near(full_cell, getattr(palette, emphasis)), (full_cell, getattr(palette, emphasis))
    assert _near(partial_cell, palette.main), (partial_cell, palette.main)
    assert _near(ghost_cell, palette.ghost)


@pytest.mark.parametrize(("severity", "emphasis"), [(SEVERITY_WARNING, "bright"), (SEVERITY_CRITICAL, "hot")])
def test_a_part_lit_strip_cell_stays_main_too(severity, emphasis):
    theme = nostromo()
    palette = Palette.for_variant(theme, theme.variant("amber"))
    model = build_model(state(limit("session", 95.0, severity=severity), limit("weekly_all", 10.0)), NOW)
    scale = 2.0
    image = get_skin("nostromo").render_taskbar(model, theme, theme.variant("amber"), round(34 * scale), scale,
                                                {"text_fx": False})
    full, fraction = engine.split_segments(95.0, 10)         # 9 full cells and half of the tenth
    partial_w = round(fraction * 4)
    assert (full, partial_w) == (9, 2)
    y = 13 + 4
    assert _near(_rgb_at(image, 44 + 6 * 8 + 2, y, scale), getattr(palette, emphasis))
    assert _near(_rgb_at(image, 44 + 6 * 9 + 1, y, scale), palette.main)


def test_stale_and_live_render_differently():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    live = skin.render_floating(dump.sample_model("normal2"), theme, variant, 1.0, None)
    stale = skin.render_floating(dump.sample_model("stale"), theme, variant, 1.0, None)
    assert live.tobytes() != stale.tobytes()


def _auth_box_variants() -> tuple[Any, Any, Any]:
    """The expired-sign-in model; that model with the English text of another reason (the skin words the box from
    the reason, never from the text, so its box is the same); and the reason Nostromo words with the neutral text (no
    sign-in at all) with the expired text left in (the box follows the reason, so it differs)."""
    stale = dump.sample_model("stale")
    spelled = replace(stale, stale_message=STALE_MESSAGE_NO_LOGIN)
    neutral = replace(stale, stale_reason=STALE_NO_LOGIN)
    return stale, spelled, neutral


def _box(image: Image.Image, top: float, scale: float) -> bytes:
    n = nostromo_skin
    return image.crop((round(n.LEFT * scale), round(top * scale), round(n.RIGHT * scale),
                       round((top + n.MESSAGE_H) * scale))).tobytes()


def test_the_floating_auth_box_draws_the_mockup_wording_not_the_neutral_one():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    stale, spelled, neutral = _auth_box_variants()
    box = {name: _box(skin.render_floating(m, theme, variant, 2.0, None), nostromo_skin.MESSAGE_TOP, 2.0)
           for name, m in (("stale", stale), ("spelled", spelled), ("neutral", neutral))}
    assert box["stale"] == box["spelled"]
    assert box["stale"] != box["neutral"]


def test_the_tooltip_auth_box_draws_the_mockup_wording_not_the_neutral_one():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    stale, spelled, neutral = _auth_box_variants()
    n = nostromo_skin
    top = n.ROW_TOP + n.TOOLTIP_ROW_PITCH * (len(stale.rows) - 1) + n.TOOLTIP_INFO_OFFSET + 20
    box = {name: _box(skin.render_tooltip(m, theme, variant, 2.0), top, 2.0)
           for name, m in (("stale", stale), ("spelled", spelled), ("neutral", neutral))}
    assert box["stale"] == box["spelled"]
    assert box["stale"] != box["neutral"]


def test_the_auth_box_fits_its_two_lines_at_every_scale():
    """The mockup's second line is the longer one; it has to stay inside the dashed box."""
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    n = nostromo_skin
    for scale in SCALES:
        image = skin.render_floating(dump.sample_model("stale"), theme, variant, scale, {"text_fx": False})
        pal = Palette.for_variant(theme, variant).stale_tones()
        right_inside = round((n.RIGHT - 3) * scale)
        for y in range(round((n.MESSAGE_TOP + 3) * scale), round((n.MESSAGE_TOP + n.MESSAGE_H - 3) * scale)):
            r, g, b, a = image.getpixel((right_inside, y))
            assert _near((r, g, b), pal.crt), (scale, y, (r, g, b))      # no text reaches the right edge


def test_reduce_motion_keeps_the_alive_mark_lit():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    dim = build_model(dump.sample_state("normal2"), NOW, blink_on=False)
    lit_still = skin.render_floating(dim, theme, variant, 1.0, {"reduce_motion": True})
    blink_off = skin.render_floating(dim, theme, variant, 1.0, {"reduce_motion": False})
    assert lit_still.tobytes() != blink_off.tobytes()


def test_rendering_is_deterministic():
    theme = nostromo()
    variant = theme.variant("red")
    model = dump.sample_model("warning")
    first = NostromoSkin().render_floating(model, theme, variant, 1.25, None)
    second = NostromoSkin().render_floating(model, theme, variant, 1.25, None)
    assert first.tobytes() == second.tobytes()


def test_floating_render_is_fast_enough():
    theme = nostromo()
    variant = theme.variant("amber")
    skin = get_skin("nostromo")
    model = dump.sample_model("normal3")
    skin.render_floating(model, theme, variant, 1.0, None)        # warm the font cache
    started = time.perf_counter()
    for _ in range(5):
        skin.render_floating(model, theme, variant, 1.0, None)
    per_frame_ms = (time.perf_counter() - started) / 5 * 1000
    assert per_frame_ms < 150, f"floating frame took {per_frame_ms:.1f} ms"


# ── Scoped row labels: the name line stays clear of the value ─────────────────

# A scoped limit is named for its model and WEEKLY, and qualified by its share. These realistic names used to run
# under the percentage ("CLAUDE DESIGN WEEKLY OF 25% SHARE" put SHARE under the 33 %).
STRESS_LABELS = [("CLAUDE DESIGN WEEKLY", 25.0), ("CLAUDE OPUS 4.8 WEEKLY", 100.0), ("CLAUDE SONNET 4.5 WEEKLY", 25.0)]


def scoped_model(label: str, allowance: float, percent: float = 33.0, session: float = 13.0):
    return build_model(state(
        limit("session", session), limit("weekly_all", 2.0),
        limit("weekly_scoped", percent, label=label, active=True, scope=label.removesuffix(" WEEKLY"),
              allowance=allowance, resets_in=timedelta(days=3)),
    ), NOW)


@pytest.fixture
def text_runs(monkeypatch):
    """Every text run the canvas is asked for, as dicts of text, x, baseline, advance and align (logical px)."""
    runs: list[dict[str, Any]] = []
    original = engine.Canvas.text_layer

    def spy(self, text, x, baseline, font, tracking=0.0, align="left"):
        layer, advance = original(self, text, x, baseline, font, tracking, align)
        runs.append({"text": text, "x": x, "baseline": baseline, "advance": advance, "align": align})
        return layer, advance

    monkeypatch.setattr(engine.Canvas, "text_layer", spy)
    return runs


def scoped_row_runs(runs: list[dict[str, Any]], pitch: float) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """(the name line's runs, the value run) of the third row."""
    top = nostromo_skin.ROW_TOP + pitch * 2
    line = [r for r in runs if r["align"] == "left" and top < r["baseline"] <= top + 12]
    values = [r for r in runs if r["align"] == "right" and top - 4 < r["baseline"] <= top + 18
              and r["text"].endswith("%") and r["text"][0].isdigit()]
    assert len(values) == 1, values
    return line, values[0]


@pytest.mark.parametrize(("label", "allowance"), STRESS_LABELS)
@pytest.mark.parametrize("surface", ["floating", "tooltip"])
def test_a_long_scoped_label_ends_before_its_value(label, allowance, surface, text_runs):
    theme, skin = nostromo(), get_skin("nostromo")
    model = scoped_model(label, allowance)
    if surface == "floating":
        skin.render_floating(model, theme, theme.variant("amber"), 1.0, None)
        pitch = nostromo_skin.ROW_PITCH
    else:
        skin.render_tooltip(model, theme, theme.variant("amber"), 1.0)
        pitch = nostromo_skin.TOOLTIP_ROW_PITCH
    line, value = scoped_row_runs(text_runs, pitch)
    assert line and line[0]["text"].startswith("CLAUDE"), line
    value_left = value["x"] - value["advance"]
    end = max(r["x"] + r["advance"] for r in line)
    assert end <= value_left - nostromo_skin.VALUE_CLEARANCE + 1e-6, (label, surface, end, value_left)
    assert line[0]["x"] == nostromo_skin.LEFT


@pytest.mark.parametrize(("label", "allowance"), STRESS_LABELS)
def test_a_critical_value_chip_keeps_the_name_line_clear_too(label, allowance, text_runs):
    theme = nostromo()
    get_skin("nostromo").render_floating(scoped_model(label, allowance, percent=96.0), theme,
                                         theme.variant("amber"), 1.0, None)
    line, value = scoped_row_runs(text_runs, nostromo_skin.ROW_PITCH)
    chip_left = value["x"] - value["advance"] - nostromo_skin.VALUE_CHIP_PAD / 2
    assert max(r["x"] + r["advance"] for r in line) <= chip_left - nostromo_skin.VALUE_CLEARANCE + 1e-6


def test_a_scoped_label_that_fits_is_drawn_whole(text_runs):
    theme = nostromo()
    get_skin("nostromo").render_floating(scoped_model("FABLE WEEKLY", 50.0, percent=4.0), theme,
                                         theme.variant("amber"), 1.0, None)
    line, _ = scoped_row_runs(text_runs, nostromo_skin.ROW_PITCH)
    assert [r["text"] for r in line] == ["FABLE WEEKLY", "OF 50% SHARE"]
    assert line[1]["x"] == pytest.approx(nostromo_skin.LEFT + line[0]["advance"] + nostromo_skin.QUALIFIER_GAP)


@pytest.mark.parametrize(("label", "allowance", "expected"), [
    ("FABLE WEEKLY", 50.0, ("FABLE WEEKLY", "OF 50% SHARE")),                         # whole
    ("CLAUDE DESIGN WEEKLY", 25.0, ("CLAUDE DESIGN WEEKLY", "25%")),                   # the qualifier shrinks to the share
    ("CLAUDE SONNET 4.5 HAIKU WEEKLY", 25.0, ("CLAUDE SONNET 4.5 HAIKU", "25%")),      # then the name drops WEEKLY
])
def test_the_name_line_gives_way_in_the_order_night_city_does(label, allowance, expected):
    theme = nostromo()
    cv = nostromo_skin._canvas(nostromo_skin.FLOAT_W, 126, 1.0, theme)
    fonts = (cv.font(nostromo_skin.FONT_SEMI, nostromo_skin.LABEL_SIZE), cv.font(nostromo_skin.FONT_REG, nostromo_skin.LABEL_SIZE),
             cv.font(nostromo_skin.FONT_VT, nostromo_skin.VALUE_SIZE))
    row = scoped_model(label, allowance).rows[2]
    assert nostromo_skin._name_line(cv, row, "33%", *fonts, locale=ENGLISH) == expected


def test_a_name_too_long_for_any_form_is_cut_with_an_ellipsis():
    theme = nostromo()
    cv = nostromo_skin._canvas(nostromo_skin.FLOAT_W, 126, 1.0, theme)
    semi, reg, vt = (cv.font(nostromo_skin.FONT_SEMI, nostromo_skin.LABEL_SIZE), cv.font(nostromo_skin.FONT_REG, nostromo_skin.LABEL_SIZE),
                     cv.font(nostromo_skin.FONT_VT, nostromo_skin.VALUE_SIZE))
    row = scoped_model("A VERY LONG MODEL NAME THAT KEEPS GOING FOR A WHILE WEEKLY", 25.0).rows[2]
    name, qualifier = nostromo_skin._name_line(cv, row, "33%", semi, reg, vt, locale=ENGLISH)
    assert name.endswith("\u2026") and name.startswith("A VERY LONG") and qualifier == "25%"
    room = nostromo_skin.RIGHT - cv.advance("33%", vt) - nostromo_skin.VALUE_CLEARANCE - nostromo_skin.LEFT
    used = cv.advance(name, semi, nostromo_skin.LABEL_TRACKING) + nostromo_skin.QUALIFIER_GAP + cv.advance(
        qualifier, reg, nostromo_skin.QUALIFIER_TRACKING)
    assert used <= room


def test_the_session_and_weekly_rows_keep_their_fixed_qualifiers():
    theme = nostromo()
    cv = nostromo_skin._canvas(nostromo_skin.FLOAT_W, 126, 1.0, theme)
    semi, reg, vt = (cv.font(nostromo_skin.FONT_SEMI, nostromo_skin.LABEL_SIZE), cv.font(nostromo_skin.FONT_REG, nostromo_skin.LABEL_SIZE),
                     cv.font(nostromo_skin.FONT_VT, nostromo_skin.VALUE_SIZE))
    rows = scoped_model("FABLE WEEKLY", 50.0).rows
    assert nostromo_skin._name_line(cv, rows[0], "13%", semi, reg, vt, locale=ENGLISH) == ("SESSION", "5H")
    assert nostromo_skin._name_line(cv, rows[1], "2%", semi, reg, vt, locale=ENGLISH) == ("WEEKLY", "7D")


@pytest.mark.parametrize(("model_name", "surface", "full", "short"), [
    ("Fable", None, "FABLE WEEKLY", "FABLE"),
    (None, "claude_code", "CLAUDE_CODE WEEKLY", "CLAUDE_CODE"),
    (None, None, "WEEKLY SCOPED", "WEEKLY SCOPED"),
])
def test_a_scoped_row_is_named_for_its_scope_not_its_label(model_name, surface, full, short, text_runs):
    """#90: the name is worded from the row's scope. The label (here one that names something else) is never cut."""
    scoped = replace(limit("weekly_scoped", 4, label="SOMETHING ELSE WEEKLY", active=True, allowance=50.0,
                           resets_in=timedelta(days=3)), scope_model=model_name, scope_surface=surface)
    model = build_model(state(limit("session", 13), limit("weekly_all", 2), scoped), NOW)
    assert model.rows[2].label == "SOMETHING ELSE WEEKLY"
    assert nostromo_skin._row_names(model.rows[2]) == (full, short)
    theme = nostromo()
    get_skin("nostromo").render_floating(model, theme, theme.variant("amber"), 1.0, None)
    line, _ = scoped_row_runs(text_runs, nostromo_skin.ROW_PITCH)
    assert [r["text"] for r in line] == [full, "OF 50% SHARE"]


def test_a_kind_nostromo_has_no_words_for_keeps_its_label_whole():
    other = limit("amber_gauge", 40, label="AMBER GAUGE", allowance=25.0)
    row = build_model(state(limit("session", 10), limit("weekly_all", 10), other), NOW).rows[2]
    assert row.kind == "amber_gauge" and nostromo_skin._row_names(row) == ("AMBER GAUGE", "AMBER GAUGE")


@pytest.mark.parametrize(("kind", "full", "short"), [
    ("design_weekly", "DESIGN WEEKLY", "DESIGN"),             # a kind the usage API may add
    ("fable_weekly", "FABLE WEEKLY", "FABLE"),                 # a codename window of the old payload
    ("claude_sonnet_4_5_weekly", "CLAUDE SONNET 4 5 WEEKLY", "CLAUDE SONNET 4 5"),
    ("amber_gauge", "AMBER GAUGE", "AMBER GAUGE"),
])
def test_a_kind_the_skins_have_no_words_for_is_named_from_its_code_as_its_label_was(kind, full, short):
    """The names the skins drew from such a row's label before #90: Nostromo the label and the label without WEEKLY,
    Night City the label without WEEKLY. The label is the one the usage API's parser gives the kind."""
    other = limit(kind, 40, label=usage_api._label(kind, None, None), allowance=25.0)
    row = build_model(state(limit("session", 10), limit("weekly_all", 10), other), NOW).rows[2]
    assert row.label == full and row.kind == kind
    assert unknown_kind_names(kind) == (full, short)
    assert nostromo_skin._row_names(row) == (full, short)
    assert night_city_skin._row_name(row) == short


# ── Taskbar strip ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("height", "scale", "size"), [
    (48, 1.0, (264, 48)),
    (40, 1.0, (264, 40)),
    (72, 1.5, (396, 72)),
    (96, 2.0, (528, 96)),
])
def test_taskbar_strip_size_and_placement(height, scale, size):
    theme = nostromo()
    image = get_skin("nostromo").render_taskbar(dump.sample_model("normal3"), theme, theme.variant("amber"),
                                                height, scale, None)
    assert image.size == size
    assert alpha_extrema(image) == (0, 255)
    assert image.getchannel("A").crop((0, 0, size[0], 1)).getextrema() == (0, 0)   # strip is centred


@pytest.mark.parametrize(("height", "scale"), [
    (28, 1.0), (30, 1.0), (32, 1.0), (33, 1.0), (30, 1.25), (34, 1.25), (38, 1.25), (50, 1.5), (60, 2.0), (20, 1.0),
])
def test_the_strip_is_drawn_smaller_for_a_taskbar_shorter_than_it(height, scale):
    """The 34 px strip (42 px at 125 %) used to be returned as it was, taller than the bar: the shell centres it,
    so it overhung the bar or was cut by the screen edge. The frame is now exactly as tall as the bar."""
    theme = nostromo()
    image = get_skin("nostromo").render_taskbar(dump.sample_model("normal3"), theme, theme.variant("amber"),
                                                height, scale, None)
    assert image.height == height
    assert image.width <= round(264 * scale)
    assert alpha_extrema(image)[1] == 255
    # the whole strip is there, not a crop of a bigger one: the top left and bottom right corners are chamfered
    # away and the other two are square and solid
    last_x, last_y = image.width - 1, height - 1
    assert [image.getpixel(p)[3] for p in ((0, 0), (last_x, last_y), (0, last_y), (last_x, 0))] == [0, 0, 255, 255]


@pytest.mark.parametrize(("height", "scale"), [(34, 1.0), (40, 1.0), (48, 1.0), (42, 1.25), (51, 1.5), (68, 2.0), (80, 2.0)])
def test_the_strip_keeps_its_size_on_a_taskbar_as_tall_as_it_or_taller(height, scale):
    theme = nostromo()
    image = get_skin("nostromo").render_taskbar(dump.sample_model("normal3"), theme, theme.variant("amber"),
                                                height, scale, None)
    assert image.size == (round(264 * scale), height)


@pytest.mark.parametrize("name", ALL_STATES)
def test_taskbar_strip_renders_every_state(name):
    theme = nostromo()
    image = get_skin("nostromo").render_taskbar(dump.sample_model(name), theme, theme.variant("blue"), 34, 1.0,
                                                None)
    assert image.size == (264, 34)
    assert alpha_extrema(image)[1] == 255


# ── Tooltip ───────────────────────────────────────────────────────────────────

def test_tooltip_sizes_follow_row_count_and_message():
    theme = nostromo()
    skin = get_skin("nostromo")
    variant = theme.variant("amber")
    assert skin.render_tooltip(dump.sample_model("normal3"), theme, variant, 1.0).size == (280, 184)
    assert skin.render_tooltip(dump.sample_model("normal2"), theme, variant, 1.0).size == (280, 134)
    assert skin.render_tooltip(dump.sample_model("stale"), theme, variant, 1.0).size == (280, 170)
    assert skin.render_tooltip(dump.sample_model("loading"), theme, variant, 2.0).size == (560, 268)


def test_tooltip_renders_every_state_and_variant():
    theme = nostromo()
    skin = get_skin("nostromo")
    for variant in theme.variants:
        for name in ALL_STATES:
            image = skin.render_tooltip(dump.sample_model(name), theme, variant, 1.0)
            assert image.mode == "RGBA" and alpha_extrema(image) == (0, 255)


# ── Tray icon ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("size", [16, 20, 24, 32])
def test_tray_icon_size_and_plate(size):
    theme = nostromo()
    image = get_skin("nostromo").render_tray_icon(dump.sample_model("normal3"), theme, theme.variant("amber"), size)
    assert image.size == (size, size)
    assert image.getpixel((0, 0))[3] == 0          # chamfered corner is clear
    assert image.getpixel((size // 2, 1))[3] == 255  # plate edge is opaque


@pytest.mark.parametrize("size", [16, 20, 24])
def test_small_tray_icons_have_no_anti_aliasing(size):
    theme = nostromo()
    for name in ("normal3", "warning", "critical", "stale"):
        image = get_skin("nostromo").render_tray_icon(dump.sample_model(name), theme, theme.variant("amber"), size)
        colours = {pixel for pixel in image.getdata()}
        assert len(colours) <= 6, (name, size, len(colours))


def test_tray_icon_centre_marks_match_the_approved_geometry():
    theme = nostromo()
    skin = get_skin("nostromo")
    palette = Palette.for_variant(theme, theme.variant("amber"))
    image = skin.render_tray_icon(dump.sample_model("normal3"), theme, theme.variant("amber"), 16)
    for x in (7, 8):
        for y in (7, 8):
            assert image.getpixel((x, y)) == palette.main
    assert image.getpixel((6, 6)) != palette.main or image.getpixel((9, 9)) != palette.main  # arc, not solid


def test_tray_stale_icon_has_no_centre_and_no_solid_arc():
    theme = nostromo()
    palette = Palette.for_variant(theme, theme.variant("amber"))
    image = get_skin("nostromo").render_tray_icon(dump.sample_model("stale"), theme, theme.variant("amber"), 24)
    assert palette.main not in set(image.getdata())
    assert palette.stale in set(image.getdata())


def test_tray_colour_follows_severity():
    theme = nostromo()
    palette = Palette.for_variant(theme, theme.variant("amber"))
    skin = get_skin("nostromo")
    warning = skin.render_tray_icon(dump.sample_model("warning"), theme, theme.variant("amber"), 24)
    critical = skin.render_tray_icon(dump.sample_model("critical"), theme, theme.variant("amber"), 24)
    assert palette.bright in set(warning.getdata())
    assert palette.hot in set(critical.getdata())


def test_tray_icon_rejects_tiny_sizes():
    theme = nostromo()
    with pytest.raises(ValueError):
        get_skin("nostromo").render_tray_icon(dump.sample_model("normal3"), theme, theme.variant("amber"), 4)


def test_tray_icon_is_deterministic():
    theme = nostromo()
    skin = NostromoSkin()
    first = skin.render_tray_icon(dump.sample_model("warning"), theme, theme.variant("amber"), 32)
    second = skin.render_tray_icon(dump.sample_model("warning"), theme, theme.variant("amber"), 32)
    assert first.tobytes() == second.tobytes()


# ── Dump helper ───────────────────────────────────────────────────────────────

def test_shipped_nostromo_theme_has_six_variants_and_the_expected_fonts():
    theme = nostromo()
    assert theme.name == "Nostromo"
    assert len(theme.variants) == 6
    assert theme.variant(None).id == "amber"
    assert theme.variant("amber").colors["bg"] == "#090909"
    assert theme.fonts["body"]["family"] == "IBM Plex Mono"
    assert theme.fonts["mono"]["family"] == "VT323"


def test_theme_objects_include_the_shipped_themes():
    assert {"nostromo", "night_city", "gates"} <= set(themes())


def test_dump_frames_writes_the_expected_files(tmp_path: Path):
    report = dump.dump_frames(tmp_path, themes=["nostromo"], variants=["amber"], states=["normal3", "critical"],
                              scales=[1.0, 2.0])
    variant_dir = tmp_path / "nostromo" / "amber"
    strips = len(dump.TASKBAR_HEIGHTS_AT_1X)
    assert report.files == 2 * 2 * (1 + strips + 1) + 2 * 4      # floating + the strips + tooltip per state/scale, tray x4
    assert (variant_dir / "floating_normal3_x1.png").is_file()
    assert (variant_dir / "floating_critical_x2.png").is_file()
    assert (variant_dir / "taskbar_normal3_h48_x1.png").is_file()
    assert (variant_dir / "taskbar_normal3_h96_x2.png").is_file()
    assert (variant_dir / "tooltip_critical_x1.png").is_file()
    assert (variant_dir / "tray_critical_32.png").is_file()
    sheet = report.sheets[0]
    assert sheet.is_file() and sheet.name == "contact_sheet.png"
    with Image.open(sheet) as opened:
        assert opened.format == "PNG" and opened.width > 300


def test_dump_frames_rejects_unknown_states(tmp_path: Path):
    with pytest.raises(KeyError):
        dump.dump_frames(tmp_path, themes=["nostromo"], states=["sideways"])


def test_the_scoped_sample_states_are_the_not_live_states_with_a_third_row():
    """What a widget shows on an account that has the Fable row while the sign-in is lost or the network is down."""
    assert dump.SCOPED_STATE_NAMES == ("stale3", "offline3", "paused3", "rate_limited3")
    assert dump.DUMP_STATE_NAMES == dump.STATE_NAMES + dump.SCOPED_STATE_NAMES + dump.GUARD_STATE_NAMES
    assert len(dump.STATE_NAMES) == 10, "the contact sheet and the existing sweeps keep their ten states"
    for name in dump.SCOPED_STATE_NAMES:
        plain, scoped = dump.sample_model(name[:-1]), dump.sample_model(name)
        assert scoped.status == plain.status and scoped.stale == plain.stale
        assert [row.key for row in scoped.rows[:2]] == [row.key for row in plain.rows] == ["session", "weekly"]
        assert len(scoped.rows) == 3 and scoped.rows[2].key.startswith("scoped:")
        assert scoped.rows[2].percent == 4.0


def test_dump_frames_renders_the_scoped_states_too(tmp_path: Path):
    report = dump.dump_frames(tmp_path, themes=["nostromo"], variants=["amber"], states=["offline3", "rate_limited3"],
                              scales=[1.0])
    variant_dir = tmp_path / "nostromo" / "amber"
    assert report.files == 2 * (1 + len(dump.TASKBAR_HEIGHTS_AT_1X) + 1) + 2 * 4
    assert (variant_dir / "floating_offline3_x1.png").is_file() and (variant_dir / "tray_rate_limited3_16.png").is_file()


def test_the_guard_sample_states_are_armed_and_held_by_each_window_in_turn():
    """The usage guard on a live account with the Fable row: armed with the default caps, held by the session with the
    reset hours away, held by the week with it days away. The verdict is the real guard's."""
    assert dump.GUARD_STATE_NAMES == ("guard_armed", "guard_hold_session", "guard_hold_weekly")
    armed, by_session, by_week = (dump.sample_model(name) for name in dump.GUARD_STATE_NAMES)
    for model in (armed, by_session, by_week):
        assert model.status is ApiStatus.LIVE and not model.stale and len(model.rows) == 3
    assert armed.guard.state == "armed" and armed.guard.caps == {"session": 95, "weekly": 90}
    assert by_session.guard.over_keys == ("session",) and by_session.rows[0].severity == SEVERITY_CRITICAL
    assert by_session.guard.resume_text == by_session.guard.resume_in == "2H 14M"
    assert by_week.guard.over_keys == ("weekly",) and by_week.guard.resume_in == "2D 3H"
    assert by_week.guard.resume_text == by_week.guard.resume_clock != by_week.guard.resume_in
    state_ = dump.sample_state("guard_hold_weekly")
    assert state_.guard == guard_mod.evaluate(guard_mod.limits_doc(state_.usage), dump.GUARD_SAMPLE_POLICY, dump.SAMPLE_NOW)


def test_the_other_sample_states_carry_no_guard():
    for name in dump.STATE_NAMES + dump.SCOPED_STATE_NAMES:
        state_ = dump.sample_state(name)
        assert state_ is None or state_.guard == {}, name
        assert dump.sample_model(name).guard is None, name


def test_dump_frames_renders_the_guard_states_too(tmp_path: Path):
    report = dump.dump_frames(tmp_path, themes=["nostromo"], variants=["amber"],
                              states=["guard_armed", "guard_hold_weekly"], scales=[1.0])
    variant_dir = tmp_path / "nostromo" / "amber"
    assert report.files == 2 * (1 + len(dump.TASKBAR_HEIGHTS_AT_1X) + 1) + 2 * 4
    for name in ("floating_guard_armed_x1.png", "taskbar_guard_hold_weekly_h48_x1.png",
                 "tooltip_guard_hold_weekly_x1.png", "tray_guard_armed_16.png"):
        assert (variant_dir / name).is_file(), name


def test_unknown_theme_is_reported(tmp_path: Path):
    with pytest.raises(KeyError):
        dump.dump_frames(tmp_path, themes=["no-such-theme"])

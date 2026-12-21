"""View model for the Pillow widgets: plain data built from MonitorState, settings and the clock.

No Win32 and no drawing code here. Skins draw a WidgetModel; the host builds one whenever the
state, the settings or the minute changes. Severity, pace, time windows, local reset times and
the status wording are decided once here, so every skin tells the same story.

The model carries values and codes beside its texts (#90): the age in seconds, why the
sign-in needs the user, each row's kind and scope, its share and its reset day, and the guard's
resume time and the kinds of the limits it watches. Each skin words its own text from those, and
never cuts or matches the texts to find a value in them. The texts' words come from the catalog in
the model's language (#93, i18n.app_catalog), as i18n.Text; their numbers, percents and times are in
its locale (#91). English by default.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

from usage_monitor.data.identity import legacy_label, scope_name
from usage_monitor.data.models import ApiStatus, Limit, MonitorState, UsageSnapshot
from usage_monitor.data.windows import PACE_BAND_POINTS
from usage_monitor import casing, formats, i18n
from usage_monitor.i18n import DEFAULT, ENGLISH, Locale

ShowScoped = Literal["auto", "always", "never"]
SHOW_SCOPED_MODES: tuple[str, ...] = ("auto", "always", "never")

SESSION_WINDOW_S = 5 * 60 * 60          # the session limit is a 5 h window
WEEKLY_WINDOW_S = 7 * 24 * 60 * 60      # weekly and scoped limits are 7 d windows
WARNING_PERCENT = 75.0                  # severity thresholds when the API gives none
CRITICAL_PERCENT = 90.0
AUTO_SCOPED_MIN_PERCENT = 1.0           # "auto" shows a scoped row at 1 % or more, or when active
DAY_S = 24 * 60 * 60                    # a guard resume under a day away reads as a countdown, past it as a reset time

GUARD_ARMED = "armed"                   # the usage guard (#27): watching its caps ...
GUARD_HOLDING = "holding"               # ... or a watched limit is at its cap and Claude sessions were told to wind down
GUARD_STATES: tuple[str, ...] = (GUARD_ARMED, GUARD_HOLDING)

# Why the user must act on the sign-in (WidgetModel.stale_reason). Each skin picks its own copy for a reason.
STALE_EXPIRED = "expired"               # the sign-in ran out: using Claude Code renews it
STALE_REFUSED = "refused"               # the usage API turned it down (HTTP 403): only a new sign-in fixes it (#55)
STALE_NO_LOGIN = "no_login"             # there is no sign-in at all (#28)
STALE_REASONS: tuple[str, ...] = (STALE_EXPIRED, STALE_REFUSED, STALE_NO_LOGIN)

# The English of each reason's message (en.json's widget.stale.* filled with English's values; tests/test_widget_words.py
# holds them together). The model words the message from the catalog in its language.
STALE_MESSAGE_EXPIRED = "LOGIN EXPIRED - USE CLAUDE CODE"   # used, not open: an idle Claude Code renews nothing (#52)
STALE_MESSAGE_NO_LOGIN = "NO LOGIN FOUND - OPEN THE DASHBOARD"   # it has the steps for a claude.ai or app user (#28)
# An HTTP 403: a sign-in that works for Claude Code but cannot read usage. Using Claude Code does not fix it; only a new sign-in
# does, so this one names /login, in its own case, as every command the user types is shown (#55).
STALE_MESSAGE_REFUSED = "LOGIN REFUSED - RUN /login IN CLAUDE CODE"
_STALE_MESSAGES = {STALE_EXPIRED: STALE_MESSAGE_EXPIRED, STALE_REFUSED: STALE_MESSAGE_REFUSED,
                   STALE_NO_LOGIN: STALE_MESSAGE_NO_LOGIN}
_STALE_KEYS = {STALE_EXPIRED: "widget.stale.expired", STALE_REFUSED: "widget.stale.refused",
               STALE_NO_LOGIN: "widget.stale.no_login"}
PRODUCT = "Claude Code"                 # the messages' {product}, in the language's capitals
LOGIN_COMMAND = "/login"                # the refused message's {command}, as the user types it

# The units of an age and of a countdown, as codes: each skin words them ("12 S", "41 min", "2h 14m").
UNIT_SECONDS = "s"
UNIT_MINUTES = "m"
UNIT_HOURS = "h"
UNIT_DAYS = "d"
_UNIT_S = {UNIT_SECONDS: 1, UNIT_MINUTES: 60, UNIT_HOURS: 60 * 60, UNIT_DAYS: 24 * 60 * 60}
AGE_HOURS_BEFORE_DAYS = 48              # an age is told in hours up to two days, then in days

# The status pill's words, by status: catalog keys (#93), in capitals ("LIVE", "RATE LIMITED" in English).
STATUS_KEYS: dict[ApiStatus, str] = {
    ApiStatus.LOADING: "widget.status.loading",
    ApiStatus.LIVE: "widget.status.live",
    ApiStatus.STALE: "widget.status.stale",
    ApiStatus.OFFLINE: "widget.status.offline",
    ApiStatus.RATE_LIMITED: "widget.status.rate_limited",
    ApiStatus.NO_CREDENTIALS: "widget.status.no_login",
    ApiStatus.PAUSED: "widget.status.paused",
}

SEVERITY_NORMAL = "normal"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"
_SEVERITY_RANK = {SEVERITY_NORMAL: 0, SEVERITY_WARNING: 1, SEVERITY_CRITICAL: 2}

# The lamp kinds: what a status looks like on a surface with no room for words (the taskbar strip, the tray icon).
# Each skin draws its own mark for a kind, but they all tell the same states apart: live, paused, last known
# (stale: the sign-in is lost or missing, so the user acts), offline (no connection) and limited (the usage API is
# throttling the monitor; both of those retry by themselves). A status still loading has a kind of its own, so a
# skin may draw it like "stale" (nothing to show yet) without the two sharing a name.
LAMP_LIVE = "live"
LAMP_PAUSED = "paused"
LAMP_STALE = "stale"
LAMP_OFFLINE = "offline"
LAMP_LIMITED = "limited"
LAMP_LOADING = "loading"
LAMP_KINDS: dict[ApiStatus, str] = {
    ApiStatus.LIVE: LAMP_LIVE,
    ApiStatus.PAUSED: LAMP_PAUSED,
    ApiStatus.STALE: LAMP_STALE,
    ApiStatus.NO_CREDENTIALS: LAMP_STALE,
    ApiStatus.OFFLINE: LAMP_OFFLINE,
    ApiStatus.RATE_LIMITED: LAMP_LIMITED,
    ApiStatus.LOADING: LAMP_LOADING,
}


def lamp_kind(status: ApiStatus) -> str:
    """The lamp kind of a status (see LAMP_KINDS). An unknown status reads as stale: nothing live to show."""
    return LAMP_KINDS.get(status, LAMP_STALE)

_NORMAL_NAMES = frozenset({"normal", "ok", "none"})
_WARNING_NAMES = frozenset({"warning", "warn"})


@dataclass(frozen=True, slots=True)
class Row:
    """One limit as the widget shows it.

    key is "session", "weekly" or "scoped:<name>". percent and time_fraction are None when there
    is no data yet. time_fraction is the elapsed share of the limit's window (0..1). pace is
    "ahead", "on_pace" or "behind" (usage against the clock, +/-10 points), or None.

    label and share_text's word come from the catalog in the model's language (i18n.Text); English keeps a
    scoped row's label as the limit's own, the identity string (#90). Outside English a scoped row's label holds
    its scope's name in the language's capitals ("HAİKU WEEKLY" in Turkish) while its Text.language is the
    template's, English's until the language has the key: that label is final, never cased again (English's rule
    would give the İ a U+0307). resets_text and share_text's percent
    are in the model's locale. The skins word a row from its values instead:
    kind is the limit's kind ("session", "weekly_all", "weekly_scoped", or another the usage API
    names), scope_model and scope_name what a scoped limit is named for (scope_name is the model,
    else the surface; None when it has neither), share_pct its share of the weekly limit, and
    resets_same_day and resets_weekday (0 is Monday) the local day of its reset. kind is None on a
    row built by hand; a skin names such a row, and a kind it has no words for, by its label.
    """
    key: str
    label: str
    percent: float | None
    time_fraction: float | None
    severity: str                       # "normal" | "warning" | "critical"
    resets_at: datetime | None
    resets_text: str | None             # local time: "7:39 PM" today, else "Sat 4:00 PM" (format_resets)
    pace: str | None
    share_text: str | None              # scoped limits only: "50% SHARE" ("50 % SHARE" in French)
    kind: str | None = None
    scope_model: str | None = None
    scope_name: str | None = None
    share_pct: float | None = None      # scoped limits only: 50.0; the skins round it with round(), as share_text does
    resets_same_day: bool | None = None # None while the reset time is unknown
    resets_weekday: int | None = None


@dataclass(frozen=True, slots=True)
class GuardMark:
    """The usage guard (#27) as the widgets show it: armed (watching its caps) or holding (a watched
    limit is at its cap, so Claude sessions were told to wind down and will be woken when every watched
    limit is under its cap again).

    WidgetModel.guard is None while the guard is off, and a skin that draws nothing for None draws exactly
    what it drew before the guard existed.

    over_keys are the Row keys of the limits at or past their caps, in the guard's order. caps are the
    caps being watched, in percent, by Row key (a limit without a cap is not in it). labels is the name
    people read for each key ("session", "weekly", "Fable weekly"), and readings the percent of each limit
    over its cap, so a hover card can say it even for a scoped row the widget does not show.

    resume_at is the latest reset among the limits over their caps (None when one has no reset time or the
    guard is only armed). resume_text is that moment in one word for a surface with room for one: a countdown
    ("2H 14M", "9M", "<1M") under a day, past a day a reset time as the rows give it ("Wed 4:00 PM"); no skin
    draws it today (each picks its countdown or resume_clock itself), the dump and the tests read it. resume_in is
    always the countdown ("2D 3H" past a day) and resume_clock always the reset time, for a surface with room for both.

    labels come from the catalog in the model's language; English keeps a scoped limit's label as the guard
    names it, and a limit the reading no longer carries keeps the guard's own label in every language.
    resume_text, resume_in and resume_clock are in the model's locale (format_countdown, format_resets). The
    values the skins word the guard from: kinds, models and
    scope_names give each watched limit's kind, scoped model and scope name (as Row has them) by Row key; a key
    they lack is a limit the reading no longer carries, which keeps the guard's own label. resume_seconds is the
    time left until resume_at in whole seconds (0 once it has passed), which countdown_units words; resume_same_day
    and resume_weekday (0 is Monday) are the local day of resume_at. All three are None when resume_at is.
    """
    state: str
    over_keys: tuple[str, ...] = ()
    caps: dict[str, int | float] = field(default_factory=dict)
    resume_at: datetime | None = None
    resume_text: str | None = None
    resume_in: str | None = None
    resume_clock: str | None = None
    labels: dict[str, str] = field(default_factory=dict)
    readings: dict[str, float] = field(default_factory=dict)
    resume_seconds: int | None = None
    resume_same_day: bool | None = None
    resume_weekday: int | None = None
    kinds: dict[str, str] = field(default_factory=dict)
    models: dict[str, str | None] = field(default_factory=dict)
    scope_names: dict[str, str | None] = field(default_factory=dict)

    @property
    def holding(self) -> bool:
        """True while a watched limit is at its cap."""
        return self.state == GUARD_HOLDING

    def over_limits(self) -> list[tuple[str, float | None, int | float | None]]:
        """(label, reading, cap) of each limit over its cap, in the guard's order. A reading or a cap the guard did
        not give is None."""
        return [(self.labels.get(key, key), self.readings.get(key), self.caps.get(key)) for key in self.over_keys]

    def watched(self) -> list[tuple[str, int | float]]:
        """(label, cap) of each limit the guard has a cap for, in the order of ``caps``: session, weekly, then the
        scoped limits."""
        return [(self.labels.get(key, key), cap) for key, cap in self.caps.items()]


@dataclass(frozen=True, slots=True)
class WidgetModel:
    """Everything a skin needs to draw the floating widget, the strip, the tray and the tooltip.

    status_text is the pill wording (LIVE, STALE, OFFLINE, RATE LIMITED, PAUSED, LOADING,
    NO LOGIN in English). age_text is "12 S AGO" style (format_age, in the model's locale), or None before
    the first fetch. stale is True when
    the values are not live (everything except LIVE and PAUSED). stale_message is set when the
    user must act (expired or missing login). status_text and stale_message come from the catalog in
    the model's language (i18n.Text). blink_on drives the alive mark (animation only).
    guard is the usage guard when it is armed or holding, None while it is off.

    The skins word the age and the sign-in from values, not from those texts. age_seconds
    is the age in whole seconds, never negative, which age_unit tells in its unit; None exactly when
    age_text is. stale_reason is why the user must act: "expired", "refused" (an HTTP 403) or
    "no_login" (STALE_REASONS), None exactly when stale_message is.

    plan is the plan's name as the sign-in gives it ("Max 5x"), a name in every language; None when the sign-in names no
    subscription or there is no state yet. Overseer's band shows it (#77).

    locale is the app's language, format tag and clock (#91; English unless the caller gives one): the
    skins write their numbers, percents and times in it. It is part of the model, so a frame cache keyed
    on the model draws again when it changes.
    """
    status: ApiStatus
    status_text: str
    age_text: str | None
    rows: list[Row]
    stale: bool
    stale_message: str | None
    blink_on: bool
    updated_at: datetime
    guard: GuardMark | None = None
    age_seconds: int | None = None
    stale_reason: str | None = None
    locale: Locale = ENGLISH
    plan: str | None = None

    @property
    def lamp(self) -> str:
        """The lamp kind of the status: live, paused, stale, offline, limited or loading (LAMP_KINDS)."""
        return lamp_kind(self.status)


# The surfaces a skin draws, as the optional skin methods content_insets() and hover_frames() name them.
SURFACE_FLOATING = "floating"
SURFACE_TASKBAR = "taskbar"
SURFACE_TOOLTIP = "tooltip"

# (left, top, right, bottom): the transparent pixels between the edge of a rendered frame and the visible surface in
# it, at the frame's own scale. A frame with a soft shadow around its card has them, and the widgets place the card,
# not the padded frame, so the tooltip, the screen edge and the default corner measure from what the user sees.
Insets = tuple[int, int, int, int]
NO_INSETS: Insets = (0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class HoverPlay:
    """A response to the pointer entering a widget, pre-rendered by a skin and played by ui/widgets.py.

    ``frames`` are PIL images of the size of the frame they were made from. frames[0] shows at once, and each
    frame stays up for the delay in ``delays_ms`` at its own index before the next one follows. After the last
    frame the surface returns to its normal frame once that frame's delay has passed, unless ``hold`` is set: the
    last frame then stays while the pointer is over the widget, and ``leave`` (each shown for ``leave_ms``) plays on
    the way out before the normal frame returns. Nothing here draws or touches a window: it is plain data.
    """
    frames: tuple[Any, ...]
    delays_ms: tuple[int, ...]
    hold: bool = False
    leave: tuple[Any, ...] = ()
    leave_ms: int = 40

    def __post_init__(self) -> None:
        if not self.frames or len(self.delays_ms) != len(self.frames):
            raise ValueError("a hover play needs at least one frame and one delay for each")


# ── Public entry point ────────────────────────────────────────────────────────

def build_model(
    state: MonitorState | None,
    now: datetime,
    *,
    show_scoped: ShowScoped = "auto",
    blink_on: bool = True,
    locale: Locale = ENGLISH,
) -> WidgetModel:
    """Build the view model in ``locale`` (English by default; the app passes its own, never read from Windows here).
    A None state (nothing published yet) renders as LOADING with dashes."""
    if show_scoped not in SHOW_SCOPED_MODES:
        raise ValueError(f"show_scoped must be one of {SHOW_SCOPED_MODES}, not {show_scoped!r}")
    now = _aware(now)
    usage = state.usage if state is not None else None
    status = state.status if state is not None else ApiStatus.LOADING
    fetched_at = _first_not_none(
        state.usage_fetched_at if state is not None else None,
        usage.fetched_at if usage is not None else None,
    )
    reason = _stale_reason(status, getattr(state, "signin_refused", None))
    return WidgetModel(
        status=status,
        status_text=_words(locale).text(STATUS_KEYS[status]),
        age_text=format_age(fetched_at, now, locale) if fetched_at is not None else None,
        rows=_rows(usage, now, show_scoped, locale),
        stale=status not in (ApiStatus.LIVE, ApiStatus.PAUSED),
        stale_message=stale_message(reason, locale),
        blink_on=bool(blink_on),
        updated_at=state.updated_at if state is not None else now,
        guard=_guard_mark(getattr(state, "guard", None), usage, now, locale),
        age_seconds=_age_seconds(fetched_at, now) if fetched_at is not None else None,
        stale_reason=reason,
        locale=locale,
        plan=_plan_name(state),
    )


def _plan_name(state: MonitorState | None) -> str | None:
    """The plan's name, or None when the sign-in names no subscription (its name is then English's "Unknown plan")."""
    plan = getattr(state, "plan", None)
    if plan is None or not getattr(plan, "subscription_type", None):
        return None
    name = str(getattr(plan, "name", "") or "").strip()
    return name or None


def worst_severity(rows: list[Row]) -> str:
    """The highest severity among rows that have a value; normal when none does."""
    worst = SEVERITY_NORMAL
    for row in rows:
        if row.percent is not None and _SEVERITY_RANK[row.severity] > _SEVERITY_RANK[worst]:
            worst = row.severity
    return worst


# ── Formatting helpers (public so the tooltip and tests share them) ──────────

def severity_for(api_severity: str | None, percent: float | None) -> str:
    """The API's severity when it gives one (anything but normal or warning is critical), else
    75 % warning and 90 % critical."""
    if api_severity is not None and str(api_severity).strip():
        name = str(api_severity).strip().lower()
        if name in _NORMAL_NAMES:
            return SEVERITY_NORMAL
        if name in _WARNING_NAMES:
            return SEVERITY_WARNING
        return SEVERITY_CRITICAL
    if percent is None:
        return SEVERITY_NORMAL
    if percent >= CRITICAL_PERCENT:
        return SEVERITY_CRITICAL
    if percent >= WARNING_PERCENT:
        return SEVERITY_WARNING
    return SEVERITY_NORMAL


def elapsed_fraction(resets_at: datetime | None, window_s: int, now: datetime) -> float | None:
    """Share of the window that has passed (0..1), or None when the reset time is unknown."""
    if resets_at is None or window_s <= 0:
        return None
    elapsed = window_s - (resets_at - _aware(now)).total_seconds()
    return min(1.0, max(0.0, elapsed / window_s))


def pace_for(percent: float | None, time_fraction: float | None) -> str | None:
    """ahead when usage leads the clock by more than 10 points, behind when it trails by more."""
    delta = pace_delta(percent, time_fraction)
    if delta is None:
        return None
    if delta > PACE_BAND_POINTS:
        return "ahead"
    if delta < -PACE_BAND_POINTS:
        return "behind"
    return "on_pace"


def pace_delta(percent: float | None, time_fraction: float | None) -> float | None:
    """Usage minus elapsed time, in percentage points."""
    if percent is None or time_fraction is None:
        return None
    return percent - time_fraction * 100.0


def format_resets(resets_at: datetime, now: datetime, locale: Locale = ENGLISH) -> str:
    """Local reset time in ``locale``: the clock on the same local day ("7:39 PM"; "16 h 12" in fr-CA), otherwise the
    weekday and the clock ("Sat 4:00 PM"; "sam. 16 h 12")."""
    local = resets_at.astimezone()
    same_day, _weekday = reset_day(resets_at, now)
    return formats.clock(local, locale) if same_day else formats.day_clock(local, locale)


def reset_day(moment: datetime, now: datetime) -> tuple[bool, int]:
    """(whether ``moment`` falls on the local day of ``now``, its local weekday with 0 for Monday)."""
    local = moment.astimezone()
    return local.date() == _aware(now).astimezone().date(), local.weekday()


def age_unit(seconds: int) -> tuple[int, str]:
    """An age in the unit its readout shows, as (count, unit code): (12, "s") under a minute, (41, "m") under an
    hour, (3, "h") under two days, else (2, "d"). Whole units, rounded down; a negative age is 0 seconds."""
    seconds = max(0, int(seconds))
    if seconds < _UNIT_S[UNIT_MINUTES]:
        return seconds, UNIT_SECONDS
    if seconds < _UNIT_S[UNIT_HOURS]:
        return seconds // _UNIT_S[UNIT_MINUTES], UNIT_MINUTES
    if seconds < AGE_HOURS_BEFORE_DAYS * _UNIT_S[UNIT_HOURS]:
        return seconds // _UNIT_S[UNIT_HOURS], UNIT_HOURS
    return seconds // _UNIT_S[UNIT_DAYS], UNIT_DAYS


def format_age(fetched_at: datetime, now: datetime, locale: Locale = ENGLISH) -> str:
    """"12 S AGO", "41 M AGO", "3 H AGO" or "2 D AGO". Never negative. Other languages give CLDR's relative time
    in capitals ("IL Y A 12 S" in French)."""
    count, unit = age_unit(int((_aware(now) - fetched_at).total_seconds()))
    if formats.english_shapes(locale):
        return f"{count} {unit.upper()} AGO"
    return casing.upper(formats.ago(count, unit, locale), locale.language)


def format_age_short(seconds: int, locale: Locale = ENGLISH) -> str:
    """An age in its one unit (age_unit), for a readout with no room for "AGO": "12 S", "41 M", "3 H" or "2 D". Other
    languages give CLDR's narrow unit in capitals ("41MIN" in French, "100 DÍAS" in es-CO)."""
    count, unit = age_unit(seconds)
    if formats.english_shapes(locale):
        return f"{count} {unit.upper()}"
    return casing.upper(formats.duration(((count, unit),), locale), locale.language)


def share_text(allowance_pct: float | None, locale: Locale = ENGLISH) -> str | None:
    """"50% SHARE", its percent rounded with round() and written in ``locale``, its word from the catalog in its
    language ("50 % SHARE" in French while its catalog has no word of its own)."""
    if allowance_pct is None:
        return None
    return _words(locale).text("widget.share", {"percent": formats.percent(str(round(allowance_pct)), locale)})


def countdown_units(seconds: float) -> tuple[tuple[int, str], ...]:
    """Time left as (count, unit code) pairs: ((2, "d"), (3, "h")) once a day or more is left (minutes are noise by
    then), ((2, "h"), (14, "m")), ((9, "m"),), and () under a minute. Whole minutes rounded down; a whole hour or day
    has no zero tail: ((2, "h"),), ((1, "d"),)."""
    minutes = max(0, int(seconds)) // 60
    if minutes < 1:
        return ()
    days, rest = divmod(minutes, 24 * 60)
    hours, minutes = divmod(rest, 60)
    if days:
        return ((days, UNIT_DAYS), (hours, UNIT_HOURS)) if hours else ((days, UNIT_DAYS),)
    if hours:
        return ((hours, UNIT_HOURS), (minutes, UNIT_MINUTES)) if minutes else ((hours, UNIT_HOURS),)
    return ((minutes, UNIT_MINUTES),)


def format_countdown(seconds: float, locale: Locale = ENGLISH) -> str:
    """Time left as "2D 3H", "2H 14M", "9M" or "<1M" (see countdown_units). Other languages give CLDR's narrow
    units in capitals ("2J 3H" in French; "<1MIN" in fr-FR under a minute)."""
    units = countdown_units(seconds)
    if formats.english_shapes(locale):
        return " ".join(f"{count}{unit.upper()}" for count, unit in units) or "<1M"
    text = formats.duration(units, locale) if units else "<" + formats.duration(((1, UNIT_MINUTES),), locale)
    return casing.upper(text, locale.language)


def unknown_kind_names(kind: str) -> tuple[str, str]:
    """(name, short name) of a limit kind no skin has words for, in capitals, from its code as Limit.label spells it:
    ("DESIGN WEEKLY", "DESIGN") for design_weekly, ("AMBER GAUGE", "AMBER GAUGE") for amber_gauge. The usage API names
    such kinds itself, so they have no words of their own to translate."""
    name = legacy_label(kind, None, None).strip()
    return name, name.removesuffix(" WEEKLY").strip() or name


def english_stale_message(reason: str | None) -> str | None:
    """The English text of a stale reason (STALE_MESSAGE_EXPIRED and the others), None for no reason."""
    return _STALE_MESSAGES.get(reason) if reason is not None else None


def stale_message(reason: str | None, locale: Locale = ENGLISH) -> str | None:
    """The message of a stale reason in ``locale``'s language, from the catalog, None for no reason. Claude Code's
    name is in the language's capitals; /login keeps its case. English gives english_stale_message's text."""
    key = _STALE_KEYS.get(reason) if reason is not None else None
    if key is None:
        return None
    return _words(locale).text(key, {"product": casing.upper(PRODUCT, locale.language), "command": LOGIN_COMMAND})


# ── Internals ─────────────────────────────────────────────────────────────────

def _words(locale: Locale) -> i18n.Catalog:
    """The catalog the model's words come from: its language's, English behind it (#93)."""
    return i18n.app_catalog(locale.language)


def _rows(usage: UsageSnapshot | None, now: datetime, show_scoped: str, locale: Locale) -> list[Row]:
    words = _words(locale)
    rows = [
        _limit_row("session", words.text("widget.limit.session"), "session", usage.session if usage else None, now,
                   SESSION_WINDOW_S, False, locale),
        _limit_row("weekly", words.text("widget.limit.weekly"), "weekly_all", usage.weekly if usage else None, now,
                   WEEKLY_WINDOW_S, False, locale),
    ]
    if usage is None or show_scoped == "never":
        return rows
    for index, limit in enumerate(usage.scoped):
        if show_scoped == "auto" and not _auto_shows(limit):
            continue
        name = _scoped_name(limit, index)
        rows.append(_limit_row(f"scoped:{name}", _scoped_label(limit, name, locale), limit.kind, limit, now,
                               WEEKLY_WINDOW_S, True, locale))
    return rows


def _scoped_label(limit: Limit, name: str, locale: Locale) -> str:
    """A scoped row's label. English keeps the limit's own label, the identity string the data layer gives (#90),
    and names an unlabelled one from its key; another language words a scoped limit from the catalog, its scope's
    name in the language's capitals. A kind no catalog has words for keeps the limit's label in every language."""
    if locale.language != DEFAULT and limit.kind == "weekly_scoped":
        scope = scope_name(limit.scope_model, limit.scope_surface)
        if scope:
            return _words(locale).text("widget.limit.scoped", {"name": casing.upper(scope, locale.language)})
        return _words(locale).text("widget.limit.scoped_unnamed")
    return limit.label or casing.upper(name, DEFAULT)      # the English label, cased by English rules


def _scoped_name(limit: Limit, index: int) -> str:
    """What a scoped row's key is made of: the limit's model, else its label, else its place in the list."""
    return (limit.scope_model or limit.label or "").strip().lower() or str(index)


# The usage guard. agent/guard.py judges a reading against the caps and says which limits are over, by name
# ("session", "weekly", or a scoped limit's own label) and by a label for people ("Fable weekly"). The widgets
# key a row by "session", "weekly" or "scoped:<model>", so the guard's answer is mapped onto the rows here, once,
# and every skin marks the rows it is told about. The mapping matches the guard's identity strings (its name and
# label never change with the language); the skins word each limit from the kind and scope the mark carries. The
# mark's labels are worded in the model's language; English keeps the guard's own label for a scoped limit.

def _guard_mark(block: Any, usage: UsageSnapshot | None, now: datetime, locale: Locale) -> GuardMark | None:
    """The guard block of the state as a mark, or None when it is off, missing or empty, and while there is
    no reading (no sign-in, still loading): the guard cannot act on nothing, so no surface says it is armed."""
    if not isinstance(block, Mapping) or block.get("state") not in GUARD_STATES or usage is None:
        return None
    holding = block["state"] == GUARD_HOLDING
    policy = block.get("policy") if isinstance(block.get("policy"), Mapping) else {}
    scoped = []                         # (key, name, label) of every scoped limit: the guard watches the hidden ones too
    kinds = {"session": "session", "weekly": "weekly_all"}
    models: dict[str, str | None] = {}
    scope_names: dict[str, str | None] = {}
    words = _words(locale)
    shown: dict[str, str] = {}          # the label people read for each scoped limit
    for index, limit in enumerate(usage.scoped if usage is not None else ()):
        model = limit.scope_model
        label = f"{model} weekly" if model else str(limit.label or "scoped").lower()   # as agent/guard.py names it
        key = f"scoped:{_scoped_name(limit, index)}"
        scoped.append((key, str(limit.label or label), label))
        kinds[key] = limit.kind
        models[key] = model
        scope_names[key] = scope = scope_name(model, limit.scope_surface)
        if locale.language == DEFAULT or limit.kind != "weekly_scoped":
            shown[key] = label          # English, and a kind no catalog has words for: the guard's own label
        elif scope:
            shown[key] = words.text("widget.guard.scoped", {"name": scope})       # the name as written
        else:
            shown[key] = words.text("widget.guard.scoped_unnamed")

    labels = {"session": words.text("widget.guard.session"), "weekly": words.text("widget.guard.weekly"), **shown}
    caps: dict[str, int | float] = {}
    for key, setting in (("session", "session_cap"), ("weekly", "weekly_cap")):
        cap = _cap(policy.get(setting))
        if cap is not None:
            caps[key] = cap
    scoped_cap = _cap(policy.get("scoped_cap"))
    if scoped_cap is not None:
        caps.update({key: scoped_cap for key, _name, _label in scoped})

    over_keys: list[str] = []
    readings: dict[str, float] = {}
    over = block.get("over") if holding else None
    for item in over or ():
        if not isinstance(item, Mapping):
            continue
        key = _over_key(item, scoped)
        if key is None or key in over_keys:
            continue
        over_keys.append(key)
        labels.setdefault(key, str(item.get("label") or key))
        if _is_number(item.get("percent")):
            readings[key] = float(item["percent"])
        cap = _cap(item.get("cap"))
        if cap is not None:
            caps[key] = cap             # the cap the guard applied is the one that counts

    resume_at = _moment(block.get("resume_at")) if holding else None
    resume_in = resume_clock = resume_text = resume_seconds = resume_same_day = resume_weekday = None
    if resume_at is not None:
        remaining = (resume_at - now).total_seconds()
        resume_in = format_countdown(remaining, locale)
        resume_clock = format_resets(resume_at, now, locale)
        resume_text = resume_in if remaining < DAY_S else resume_clock
        resume_seconds = max(0, int(remaining))
        resume_same_day, resume_weekday = reset_day(resume_at, now)
    return GuardMark(
        state=block["state"], over_keys=tuple(over_keys), caps=caps, resume_at=resume_at, resume_text=resume_text,
        resume_in=resume_in, resume_clock=resume_clock, labels=labels, readings=readings,
        resume_seconds=resume_seconds, resume_same_day=resume_same_day, resume_weekday=resume_weekday,
        kinds=kinds, models=models, scope_names=scope_names,
    )


def _over_key(item: Mapping[str, Any], scoped: list[tuple[str, str, str]]) -> str | None:
    """The Row key of a limit the guard says is over its cap."""
    name, label = item.get("name"), item.get("label")
    if name in ("session", "weekly"):
        return name
    for key, scoped_name, scoped_label in scoped:
        if (name, label) == (scoped_name, scoped_label):
            return key
    text = str(label or name or "").strip().lower()      # a reading that is gone: key it as a model's row would be
    text = text.removesuffix(" weekly").strip() or text
    return f"scoped:{text}" if text else None


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _cap(value: Any) -> int | float | None:
    """A cap as a number above zero (settings keep whole percentages from 1 to 100), else None."""
    return value if _is_number(value) and value > 0 else None


def _moment(value: Any) -> datetime | None:
    """An aware datetime from the guard's ISO text ("2026-10-29T02:00:00Z"), a datetime, or None."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _auto_shows(limit: Limit) -> bool:
    return limit.percent >= AUTO_SCOPED_MIN_PERCENT or limit.is_active


def _limit_row(
    key: str,
    label: str,
    kind: str,
    limit: Limit | None,
    now: datetime,
    default_window_s: int,
    scoped: bool,
    locale: Locale,
) -> Row:
    if limit is None:
        return Row(key, label, None, None, SEVERITY_NORMAL, None, None, None, None, kind=kind)
    percent = float(limit.percent)
    window = limit.window_seconds if limit.window_seconds and limit.window_seconds > 0 else default_window_s
    fraction = elapsed_fraction(limit.resets_at, window, now)
    same_day, weekday = reset_day(limit.resets_at, now) if limit.resets_at is not None else (None, None)
    return Row(
        key=key,
        label=label,
        percent=percent,
        time_fraction=fraction,
        severity=severity_for(limit.severity, percent),
        resets_at=limit.resets_at,
        resets_text=format_resets(limit.resets_at, now, locale) if limit.resets_at is not None else None,
        pace=pace_for(percent, fraction),
        share_text=share_text(limit.allowance_pct, locale) if scoped else None,
        kind=kind,
        scope_model=limit.scope_model if scoped else None,
        scope_name=scope_name(limit.scope_model, limit.scope_surface) if scoped else None,
        share_pct=limit.allowance_pct if scoped else None,
        resets_same_day=same_day,
        resets_weekday=weekday,
    )


def _stale_reason(status: ApiStatus, refused: int | None = None) -> str | None:
    if status is ApiStatus.STALE:
        return STALE_REFUSED if refused == 403 else STALE_EXPIRED
    if status is ApiStatus.NO_CREDENTIALS:
        return STALE_NO_LOGIN
    return None


def _age_seconds(fetched_at: datetime, now: datetime) -> int:
    """The age in whole seconds, as format_age counts it. Never negative."""
    return max(0, int((_aware(now) - fetched_at).total_seconds()))


def _aware(moment: datetime) -> datetime:
    """Naive datetimes are read as local time; the data layer always passes aware ones."""
    return moment if moment.tzinfo is not None else moment.astimezone()


def _first_not_none(*values: datetime | None) -> datetime | None:
    for value in values:
        if value is not None:
            return value
    return None

"""MonitorApp: wires settings, the data service, the UI host, the widgets, the tray and the local API.

    run()  logging, single-instance mutex, Settings (+ theme migration), UIHost, DataService, the
           API server, the widgets the settings ask for, the tray icon, then the message loop.

Threads (docs/UI_ARCHITECTURE.md): the UI thread (this one) owns every window. The data service
publishes MonitorState on its own thread, and the callback only parks the latest state and posts a
pull to the UI thread. Settings changes from the API threads do the same. The API server and the
dashboard child never touch a window.

The UI is redrawn when the state, the settings, the DPI or the display change, and by one adaptive
timer for the text that moves with the clock (the age readout, the time rails). The alive mark
blinks on a second timer, only while a widget is visible, only for a theme that blinks, and never
with reduce_motion or a locked session. Idle cost is a few wake-ups a second.

Usage alerts: every state the UI thread picks up goes through data.alerts.AlertEngine, and each
alert it returns is shown as a tray toast. The engine is told when a fullscreen app has the
foreground, and holds the toast back then.

Update notices: the release check runs at start and every UPDATE_RECHECK_S (six hours) after, on its
own worker thread, and fails silent. A release it finds is announced with one tray toast per version
(never one the user skipped, never with check_updates off, held back while nobody would see it), then
stays on offer in the tray menu and as /api/state's ``update`` block, which the dashboard shows as a
banner. See UpdateTracker and MonitorApp._announce_update.

Every toast is worded from the catalog in the app's language, read when the toast is worded (#97): the alerts by the
engine, the release toast and the note after a silent update here (update_toast_title, update_toast_body,
update_note_title, update_note_text).

Shutdown order: close the dashboard, stop the data service, stop the API server, remove the tray
icon, destroy the windows, flush settings.

Also here: SmokeTest, the --smoke-test run (see main.py), and the small pure helpers the tests cover
(mutex_name, tray_tooltip, menu_items, blink_cycle, tick_delay_ms, in_quiet_hours, UpdateTracker).
"""
from __future__ import annotations

import ctypes
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable, Mapping
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import update_check
import version
from usage_monitor import formats, i18n, language_trial, paths, themes
from usage_monitor.agent import sessions as agent_sessions
from usage_monitor.data.alerts import AlertEngine
from usage_monitor.data.models import ApiStatus, MonitorState
from usage_monitor.data.service import DataService
from usage_monitor.data.store import Store
from usage_monitor.log import get_logger, setup_logging
from usage_monitor.render.model import (
    PRODUCT,
    UNIT_DAYS,
    UNIT_HOURS,
    UNIT_MINUTES,
    GuardMark,
    WidgetModel,
    build_model,
    countdown_units,
)
from usage_monitor.render.skins import RenderOptions, get_skin
from usage_monitor.settings import DEFAULTS as SETTINGS_DEFAULTS
from usage_monitor.settings import Settings, parse_clock
from usage_monitor.ui import platform as plat
from usage_monitor.ui import startup, win32
from usage_monitor.ui.dashboard import DashboardLauncher
from usage_monitor.ui.dashboard import find_window_of as dashboard_window_of
from usage_monitor.ui.host import UIHost, signal_running_instance
from usage_monitor.ui.menu import SEPARATOR, MenuItem, show_menu
from usage_monitor.ui.server import DEV_ENV, SETTING_SPECS, ApiServer, open_statistics_store, plain_version
from usage_monitor.ui.tray import TIP_LIMIT, TrayIcon, clip
from usage_monitor.ui.widgets import (
    FloatingWidget,
    FrameStats,
    RenderContext,
    TaskbarWidget,
    Tooltip,
    strip_supported,
)

log = get_logger(__name__)

MUTEX_NAME = "Global\\ClaudeUsageMonitor"
ERROR_ALREADY_EXISTS = 183

TRAY_SIZES = (16, 20, 24, 32)       # 100 %, 125 %, 150 % and 200 % taskbars; others scale from these
TICK_CAP_S = 30.0                   # the clock-driven redraw never waits longer than this
SERVICE_STOP_S = 3.0                # how long shutdown waits for a data cycle that is running
DASHBOARD_CLOSE_S = 3.0             # how long shutdown waits for the dashboard to save its bounds
SECOND_INSTANCE_WAIT_S = 3.0        # a second launch waits this long for the first one's window
UI_CALL_TIMEOUT_S = 5.0
GITHUB_PREFIX = "https://github.com/"
UPDATE_RECHECK_S = 6 * 60 * 60      # the monitor looks for a newer release again this often while it runs
NOTIFIED_KEY = "notified_version"   # setting: the newest release the monitor has already put a toast up for
GUARD_ON_KEY = "guard_enabled_at"   # setting: when the usage guard was last switched on (agent/guard.ON_KEY)
# What the last update ended of Claude Code's calls to the monitor: the counts Setup writes after a silent update
# (installer.iss, WriteUpdateNote: {"tools": 1, "waits": 0}, ASCII), which the monitor words in its language and says
# once as a toast when it is back (MonitorApp._announce_update_note, update_note_text). A Setup before 2.4 wrote its
# English sentences instead, which are said as they are.
UPDATE_NOTE_FILE = "update-note.txt"
UPDATE_NOTE_MAX = 250                   # a balloon's text holds 255 characters; the worded note is cut here too
UPDATE_NOTE_COUNT_MAX = 9999            # the most of either count a note may hold; past it the note is not read
APP_NAME = "Claude Usage Monitor"       # the toasts' {app}: the monitor's name, as written in every language
MCP_COMMAND = "/mcp"                    # the note's {command}: what reconnects Claude Code's tool (i18n.COMMANDS)
# English's two fixed toast texts, as en.json words them (toast.updated.title, toast.update.body). The toasts read the
# catalog; these stay for the tests that name them.
UPDATE_NOTE_TITLE = "Claude Usage Monitor updated"
UPDATE_TOAST_BODY = "Open the tray menu or the dashboard to update"

# Settings that change what the UI shows. Anything else (poll interval, dashboard bounds) is ignored here.
THEME_KEYS = frozenset({"theme", "theme_id", "theme_variant", "theme_mode"})
WIDGET_KEYS = frozenset({"show_floating", "show_taskbar"})
# The app's language (#87): the widgets, strip and tooltip follow it at once, the menus at their next open.
LANGUAGE_KEYS = frozenset({"language"})
LOOK_KEYS = frozenset({
    "float_transparent_bg", "float_text_fx", "taskbar_transparent_bg", "taskbar_text_fx",
    "show_scoped_rows", "reduce_motion", "hide_floating_in_fullscreen", "position",
})
SCOPED_MODES = ("auto", "always", "never")


# ── Single instance ───────────────────────────────────────────────────────────

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_CreateMutexW = _kernel32.CreateMutexW
_CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
_CreateMutexW.restype = wintypes.HANDLE
_CloseHandle = _kernel32.CloseHandle
_CloseHandle.argtypes = [wintypes.HANDLE]
_CloseHandle.restype = wintypes.BOOL


def is_dev_instance(env: Mapping[str, str] | None = None) -> bool:
    """True when USAGE_MONITOR_DEV_INSTANCE=1: a test build that runs beside the installed copy."""
    return (os.environ if env is None else env).get(DEV_ENV) == "1"


def mutex_name(dev: bool) -> str:
    """The single-instance mutex: Global\\ClaudeUsageMonitor, or ...-dev for a dev instance."""
    return MUTEX_NAME + ("-dev" if dev else "")


class SingleInstance:
    """A named mutex that lets one monitor run per machine. Keep the object alive while running."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._handle: int | None = None

    def acquire(self) -> bool:
        """True when this process now owns the name; False when another instance holds it. A mutex
        that cannot be created at all (another user's session may hold the name) lets the app run."""
        ctypes.set_last_error(0)
        handle = _CreateMutexW(None, False, self.name)
        error = ctypes.get_last_error()
        if not handle:
            log.warning("single-instance mutex %s unavailable (error %d); starting anyway", self.name, error)
            return True
        if error == ERROR_ALREADY_EXISTS:
            _CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        handle, self._handle = self._handle, None
        if handle:
            _CloseHandle(handle)


def signal_first_instance(wait_s: float = SECOND_INSTANCE_WAIT_S, poll_s: float = 0.1) -> bool:
    """Ask the running instance to open its dashboard. The first instance may still be creating its
    controller window, so a missing one is retried for a few seconds."""
    deadline = time.monotonic() + wait_s
    while True:
        if signal_running_instance():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(poll_s)


# ── Settings ──────────────────────────────────────────────────────────────────

def setting(settings: Any, key: str) -> Any:
    """A setting with the default the dashboard shows for it (the stored file may lack the key)."""
    spec = SETTING_SPECS.get(key)
    return settings.get(key, SETTINGS_DEFAULTS.get(key, spec.default if spec is not None else None))


def show_scoped(settings: Any) -> str:
    """The show_scoped_rows setting, with anything unknown read as "auto"."""
    value = setting(settings, "show_scoped_rows")
    return value if value in SCOPED_MODES else "auto"


# ── Text and menu (pure) ──────────────────────────────────────────────────────

def _percent_text(percent: float, locale: i18n.Locale) -> str:
    """Whole percent, rounded the way the widgets round it, in ``locale``: "13%", "13 %" in French, "%13" in Turkish."""
    return formats.percent(str(int(percent + 0.5) if percent >= 0 else 0), locale)


# The tray tooltip's words for the view model's values (#90), as catalog keys (#93): the two limits it reads, by kind;
# the status after them when the numbers are not live. TRAY_UNITS are the guard's countdown letters in English and
# the pseudo-locale (#91's English shape, as format_countdown keeps "2D 3H"); other languages take CLDR's.
TRAY_LIMITS: tuple[tuple[str, str], ...] = (("session", "tray.tip.session"), ("weekly_all", "tray.tip.weekly"))
TRAY_STATUS: dict[ApiStatus, str] = {
    ApiStatus.LOADING: "tray.tip.status.loading",
    ApiStatus.LIVE: "tray.tip.status.live",
    ApiStatus.STALE: "tray.tip.status.stale",
    ApiStatus.OFFLINE: "tray.tip.status.offline",
    ApiStatus.RATE_LIMITED: "tray.tip.status.rate_limited",
    ApiStatus.NO_CREDENTIALS: "tray.tip.status.no_login",
    ApiStatus.PAUSED: "tray.tip.status.paused",
}
TRAY_UNITS: dict[str, str] = {UNIT_MINUTES: "m", UNIT_HOURS: "h", UNIT_DAYS: "d"}
TIP_JOIN = " - "                    # between the tooltip's phrases
DEV_MARK = " (dev)"                 # a dev instance's tooltip ends with it: a developer's mark, not a word


def _tip_units(text: str) -> int:
    """UTF-16 code units, as the shell counts the tooltip (ui/tray.clip)."""
    return len(text.encode("utf-16-le")) // 2


def tray_tooltip(model: WidgetModel, *, dev: bool = False, limit: int = TIP_LIMIT) -> str:
    """"Claude usage - session 13% - weekly 2%", with the status after it when the numbers are not
    live ("... - stale"), the usage guard while it is on ("... - guard armed") and " (dev)" for a dev
    instance. The words come from the catalog in the model's language (#93); the percents, the guard's
    resume time and its countdown are in the model's locale.

    Past ``limit`` UTF-16 units (the shell keeps 127), the guard's countdown goes, then its resume time, each form
    a whole phrase; the percents, the status and the dev mark stay. Only a tooltip still too long is cut
    (tray.clip). English never comes near: 113 units at worst."""
    words = i18n.app_catalog(model.locale.language)
    parts = [words.text("tray.tip.lead")]
    for kind, key in TRAY_LIMITS:
        row = next((row for row in model.rows if row.kind == kind), None)
        if row is not None and row.percent is not None:
            parts.append(words.text(key, {"percent": _percent_text(row.percent, model.locale)}))
    if len(parts) == 1 or model.status not in (ApiStatus.LIVE, ApiStatus.PAUSED):
        parts.append(words.text(TRAY_STATUS[model.status]))
    mark = DEV_MARK if dev else ""
    text = TIP_JOIN.join(parts) + mark
    for phrase in _guard_tip(model.guard, model.locale, words) if model.guard is not None else ():
        text = TIP_JOIN.join([*parts, phrase]) + mark
        if _tip_units(text) <= limit:
            return text
    return clip(text, limit)


def _guard_tip(guard: GuardMark, locale: i18n.Locale, words: i18n.Catalog) -> tuple[str, ...]:
    """The usage guard in the tooltip, each form shorter than the one before: "guard holding, resumes 6:26 PM
    (in 2h 14m)", "guard holding, resumes 6:26 PM", "guard holding"; or "guard armed". Which limits are over their
    caps is left to the hover card and the dashboard."""
    if not guard.holding:
        return (words.text("tray.tip.guard_armed"),)
    holding = words.text("tray.tip.guard_holding")
    if guard.resume_seconds is None or guard.resume_clock is None:
        return (holding,)
    clock = guard.resume_clock
    countdown = _tray_countdown(guard.resume_seconds, locale)
    return (words.text("tray.tip.guard_until_in", {"clock": clock, "countdown": countdown}),
            words.text("tray.tip.guard_until", {"clock": clock}), holding)


def _tray_countdown(seconds: int, locale: i18n.Locale) -> str:
    """The guard's countdown in the tooltip: "2h 14m", "9m" or "<1m" in English and the pseudo-locale; CLDR's narrow
    units in its own case otherwise ("2h 14min" in fr-FR, "2sa 14dk" in Turkish, "<1min" in fr-FR under a minute)."""
    units = countdown_units(seconds)
    if formats.english_shapes(locale):
        return " ".join(f"{count}{TRAY_UNITS[unit]}" for count, unit in units) or "<1m"
    return formats.duration(units, locale) if units else "<" + formats.duration(((1, UNIT_MINUTES),), locale)


def menu_items(
    *,
    floating_on: bool,
    taskbar_on: bool,
    guard_on: bool,
    waiting: int,
    update_version: str | None,
    open_dashboard: Callable[[], None],
    toggle_floating: Callable[[], None],
    toggle_taskbar: Callable[[], None],
    toggle_guard: Callable[[], None],
    resume_waiting: Callable[[], None],
    refresh: Callable[[], None],
    report_bug: Callable[[], None],
    update: Callable[[], None],
    quit_app: Callable[[], None],
    locale: i18n.Locale = i18n.ENGLISH,
) -> list[MenuItem]:
    """The tray and widget menu, worded from the catalog in ``locale``'s language (#93). "Resume waiting sessions"
    appears only while Claude sessions wait on the usage guard (#27), and "Update to vX" only while an update is on
    offer. Each row has an id (MenuItem.id), the same in every language."""
    words = i18n.app_catalog(locale.language)
    text = words.text
    items = [
        MenuItem(text("tray.menu.open_dashboard"), open_dashboard, id="open_dashboard"),
        SEPARATOR,
        MenuItem(text("tray.menu.floating"), toggle_floating, checked=floating_on, id="floating"),
        MenuItem(text("tray.menu.taskbar"), toggle_taskbar, checked=taskbar_on, id="taskbar"),
        SEPARATOR,
        MenuItem(text("tray.menu.guard"), toggle_guard, checked=guard_on, id="guard"),
    ]
    if waiting:
        count = formats.number(str(waiting), locale, group=False)      # no group sign, as the widgets' numbers
        items.append(MenuItem(words.plural("tray.menu.resume_waiting", waiting, {"count": count}), resume_waiting,
                              id="resume_waiting"))
    items += [
        SEPARATOR,
        MenuItem(text("tray.menu.refresh"), refresh, id="refresh"),
        MenuItem(text("tray.menu.report_bug"), report_bug, id="report_bug"),
    ]
    if update_version:
        items.append(MenuItem(text("tray.menu.update", {"version": update_version}), update, id="update"))
    items += [SEPARATOR, MenuItem(text("tray.menu.exit"), quit_app, id="exit")]
    return items


def bug_report_url() -> str:
    return f"{GITHUB_PREFIX}{version.REPO}/issues/new?template=bug_report.md&labels=bug"


def release_url(info: Mapping[str, Any] | None) -> str:
    """The release page for an update. Only a github.com link is trusted; anything else (the value
    came off the network) falls back to the repository's latest release."""
    url = info.get("url") if info else None
    if isinstance(url, str) and url.startswith(GITHUB_PREFIX):
        return url
    return f"{GITHUB_PREFIX}{version.REPO}/releases/latest"


def open_url(url: str) -> None:
    """Open a link in the default browser without blocking the UI thread."""
    def work() -> None:
        try:
            webbrowser.open(url)
        except Exception:  # best effort: no browser is not an error worth a dialog
            log.exception("could not open %s", url)

    threading.Thread(target=work, name="open-url", daemon=True).start()


def toast_locale(source: Callable[[], i18n.Locale]) -> i18n.Locale:
    """The app's locale for a toast, read when the toast is worded, so a language change reaches the next one. English
    when it cannot be read."""
    try:
        return source()
    except Exception:
        log.exception("the locale could not be read; the toast is English")
        return i18n.ENGLISH


def setup_language(source: Callable[[], i18n.Locale]) -> str | None:
    """The app's language for the update's Setup (#103), read when the update starts: update_check passes it as
    /LANG=<id> when it is one of the installer's languages (update_check.SETUP_LANGUAGES, the app's ids), so Setup and
    the uninstaller it leaves speak the language chosen in the app; the pseudo-locale passes nothing. None when the
    locale cannot be read: Setup then takes Windows' display language."""
    try:
        return source().language
    except Exception:
        log.exception("the locale could not be read; Setup picks its language itself")
        return None


def update_toast_title(version_text: str, locale: i18n.Locale = i18n.ENGLISH) -> str:
    """The toast for a newly found release: "Claude Usage Monitor v2.1.0 is available" (toast.update.title), the
    version as given (a plain one: UpdateTracker.announcement)."""
    words = i18n.app_catalog(locale.language)
    return str(words.text("toast.update.title", {"app": APP_NAME, "version": version_text}))


def update_toast_body(locale: i18n.Locale = i18n.ENGLISH) -> str:
    """The release toast's text: "Open the tray menu or the dashboard to update" (toast.update.body)."""
    return str(i18n.app_catalog(locale.language).text("toast.update.body"))


def update_note_title(locale: i18n.Locale = i18n.ENGLISH) -> str:
    """The note toast's title: "Claude Usage Monitor updated" (toast.updated.title)."""
    return str(i18n.app_catalog(locale.language).text("toast.updated.title", {"app": APP_NAME}))


def update_note_counts(raw: str) -> tuple[int, int] | None:
    """(tools, waits) of a note Setup wrote (installer.iss WriteUpdateNote: '{"tools": 1, "waits": 0}'), a count it
    leaves out read as 0. None for anything else: not a JSON object, or a count that is not a whole number from 0 to
    UPDATE_NOTE_COUNT_MAX (true and false are not counts)."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):  # nesting too deep to parse counts as a broken note
        return None
    if not isinstance(data, dict):
        return None
    counts = []
    for key in ("tools", "waits"):
        value = data.get(key, 0)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= UPDATE_NOTE_COUNT_MAX:
            return None
        counts.append(value)
    return counts[0], counts[1]


def is_counts_note(raw: str) -> bool:
    """Whether a note is Setup's counts (it starts with "{"), not an older Setup's sentences."""
    return raw.lstrip().startswith("{")


def update_note_words(tools: int, waits: int, locale: i18n.Locale = i18n.ENGLISH) -> str:
    """The counts of Setup's note worded in ``locale``'s language, whole: toast.updated.tools, then toast.updated.waits,
    a space between, as Setup's Finish page joins them (installer.iss EndedNote); "" for counts of 0. Claude Code and
    /mcp go in as written; a count in the language's digits, with no group sign."""
    words = i18n.app_catalog(locale.language)
    names = {"product": PRODUCT, "command": MCP_COMMAND}
    return " ".join(str(words.plural(f"toast.updated.{kind}", count,
                                     {"count": formats.number(str(count), locale, group=False), **names}))
                    for kind, count in (("tools", tools), ("waits", waits)) if count)


def update_note_text(raw: str, locale: i18n.Locale = i18n.ENGLISH) -> str:
    """What the note toast says for the text of Setup's note, on one line and cut at UPDATE_NOTE_MAX: the counts worded
    in ``locale``'s language (update_note_words), or an older Setup's sentences as they are. "" when there is nothing to
    say: an empty note, counts of 0, or a note that starts with "{" and is not one Setup writes (update_note_counts)."""
    if is_counts_note(raw):
        counts = update_note_counts(raw)
        raw = update_note_words(*counts, locale) if counts is not None else ""
    return " ".join(raw.split())[:UPDATE_NOTE_MAX]


def in_quiet_hours(quiet: Any, now: datetime) -> bool:
    """Whether local time at ``now`` is inside the user's quiet hours, {"start": "HH:MM", "end": "HH:MM"} (may wrap
    midnight). Anything else, or equal times, is no quiet hours. The alert engine reads the same setting the same way."""
    if not isinstance(quiet, Mapping):
        return False
    start, end = parse_clock(quiet.get("start")), parse_clock(quiet.get("end"))
    if start is None or end is None or start == end:
        return False
    local = now.astimezone()
    minute = local.hour * 60 + local.minute
    return start <= minute < end if start < end else (minute >= start or minute < end)


# ── Animation and clock (pure helpers and a timer-driven blinker) ─────────────

def blink_cycle(theme: Any) -> tuple[int, int] | None:
    """(lit ms, dark ms) of the theme's alive-mark blink, or None when the theme does not blink.

    A theme opts in with extras.motion.alive_blink, a sentence such as "2.4 s steps(1), on 85
    percent of the cycle". The period and the lit share are read from it, with those values as the
    defaults. Night City pulses smoothly and Gates has no animation, so neither blinks.
    """
    extras = getattr(theme, "extras", None)
    motion = extras.get("motion") if isinstance(extras, Mapping) else None
    spec = motion.get("alive_blink") if isinstance(motion, Mapping) else None
    if not isinstance(spec, str):
        return None
    seconds = re.search(r"(\d+(?:\.\d+)?)\s*s\b", spec)
    share = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", spec)
    period_ms = max(400.0, float(seconds.group(1)) * 1000) if seconds else 2400.0
    lit_share = min(0.95, max(0.05, float(share.group(1)) / 100)) if share else 0.85
    lit = round(period_ms * lit_share)
    return lit, round(period_ms) - lit


def tick_delay_ms(age_seconds: float | None, resume_in_s: float | None = None) -> int:
    """Milliseconds until the text on the widgets can next change.

    The age readout steps once a second for the first minute after a fetch and once a minute after
    that, so the wait ends just past the next step. The usage guard's countdown (resume_in_s, the
    seconds until a holding guard lets work resume) steps at each whole minute left, so the wait also
    ends just past its next step. The time rails and reset times need a redraw at least every
    TICK_CAP_S. With neither to show, only the cap applies.
    """
    cap = int(TICK_CAP_S * 1000)
    waits = []
    if age_seconds is not None and age_seconds >= 0:
        step = 1.0 if age_seconds < 60 else 60.0
        waits.append(step - (age_seconds % step))
    if resume_in_s is not None and resume_in_s > 0:
        waits.append(resume_in_s % 60.0)    # "2H 14M" turns "2H 13M" as soon as less than 134 minutes are left
    return min([cap] + [int(wait * 1000) + 25 for wait in waits])


class Blinker:
    """Alternates ``lit`` between True and False with one-shot timers (lit for lit_ms, dark for
    dark_ms), calling ``on_toggle(lit)`` at each change. It wakes only at the changes."""

    def __init__(self, host: Any, on_toggle: Callable[[bool], None]) -> None:
        self._host = host
        self._on_toggle = on_toggle
        self._cycle: tuple[int, int] = (2040, 360)
        self._timer: int | None = None
        self._running = False
        self.lit = True
        self.toggles = 0

    @property
    def running(self) -> bool:
        return self._running

    def start(self, cycle: tuple[int, int]) -> None:
        if self._running:
            self._cycle = cycle
            return
        self._cycle, self._running, self.lit = cycle, True, True
        self._arm()

    def stop(self) -> None:
        self._running = False
        self.lit = True
        if self._timer is not None:
            self._host.kill_timer(self._timer)
            self._timer = None

    def _arm(self) -> None:
        self._timer = self._host.set_timer(self._cycle[0] if self.lit else self._cycle[1], self._fire, repeat=False)

    def _fire(self) -> None:
        self._timer = None
        if not self._running:
            return
        self.lit = not self.lit
        self.toggles += 1
        try:
            self._on_toggle(self.lit)
        finally:
            if self._running and self._timer is None:
                self._arm()


# ── Statistics ────────────────────────────────────────────────────────────────

def analytics_store() -> Store:
    """A Store on the usage database for the API's statistics routes, separate from the data service's.
    It never creates or upgrades the file (see server.open_statistics_store): the data service does."""
    return open_statistics_store(paths.db_path())


def service_pricing(service: Any) -> Any:
    """The data service's pricing table, or None while it has none (the service loads it in its first
    cycle). DataService has no public accessor for it yet: a ``pricing`` attribute is preferred, else
    the ``_pricing`` it keeps."""
    for name in ("pricing", "_pricing"):
        found = getattr(service, name, None)
        if found is not None:
            return found
    return None


# ── Updates ───────────────────────────────────────────────────────────────────

class UpdateTracker:
    """The newest release the update check found, shared by the UI thread and the API threads.

    Besides what was found it keeps the two choices that decide whether anyone is told: ``skip_version`` (the user
    said no to that release) and ``notified_version`` (the newest release a toast was already put up for), so a
    release is announced once, never after a skip, and never while the update check is switched off."""

    def __init__(self, settings: Any, check: Callable[..., Any] | None = None) -> None:
        self._settings = settings
        self._check = check if check is not None else update_check.check_async
        self._lock = threading.Lock()
        self._mark_lock = threading.Lock()      # the UI thread (a toast) and an API thread (a check by hand) both mark
        self._info: dict[str, Any] | None = None
        self.checked = False

    @property
    def info(self) -> dict[str, Any] | None:
        """The update that was found, whether or not the user skipped it."""
        with self._lock:
            return dict(self._info) if self._info else None

    def offered(self) -> dict[str, Any] | None:
        """The update to offer in the tray menu: None when the user skipped that version."""
        info = self.info
        if info is None or info.get("version") == setting(self._settings, "skip_version"):
            return None
        return info

    def api_info(self) -> dict[str, Any] | None:
        """The found update as the dashboard gets it (``update.info`` of /api/state): what the check returned, plus
        ``url`` (its release page, always a github.com link) and ``can_self_update`` (whether Update now installs it
        in place or only opens that page)."""
        info = self.info
        if info is None:
            return None
        return dict(info, url=release_url(info), can_self_update=bool(update_check.can_self_update(info)))

    def announcement(self) -> dict[str, Any] | None:
        """The release to put a toast up for now, or None: one that was found, that the user did not skip, that is
        newer than the last one a toast was put up for, and only while the update check is on. Its version is a plain
        one (plain_version), so it can go into a toast as it is."""
        info = self.offered()
        version = plain_version(info.get("version")) if info else None
        if info is None or version is None or not setting(self._settings, "check_updates"):
            return None
        if not update_check.is_newer(version, self._settings.get(NOTIFIED_KEY, "")):
            return None
        return info

    def mark_announced(self, info: Mapping[str, Any] | None = None) -> None:
        """Remember that the user was told about ``info``'s release (the newest one found when omitted), for good: it
        is saved with the settings, so a restart does not announce it again."""
        info = info if info is not None else self.info
        version = plain_version(info.get("version")) if info else None
        if version is None:
            return
        with self._mark_lock:
            if update_check.is_newer(version, self._settings.get(NOTIFIED_KEY, "")):
                self._settings.set(NOTIFIED_KEY, version)   # only ever raised: the newest release told about

    def start_check(self, on_done: Callable[[dict[str, Any] | None], None] | None = None,
                    on_error: Callable[[BaseException], None] | None = None) -> None:
        """Look for a newer release on a worker thread. A check that finds nothing (or fails)
        keeps what an earlier check found.

        ``on_done(info)`` is called when the lookup is over: ``info`` is the release found, or None for "nothing newer"
        and for a lookup that failed alike. ``on_error(exc)``, when given, is called first for a lookup that failed
        (offline, rate limited, GitHub down), so a caller can tell the two Nones apart. The checker is called as
        ``check(repo, version, on_result, on_error=...)``, like ``update_check.check_async``."""
        self.checked = True

        def done(info: dict[str, Any] | None) -> None:
            if info:
                with self._lock:
                    self._info = dict(info)
            if on_done is not None:
                on_done(info)

        self._check(version.REPO, version.APP_VERSION, done, on_error=on_error)

    def check_now(self, timeout: float = 8.0) -> dict[str, Any]:
        """Run a check and wait for it (an API thread calls this). Returns {"available", "version", "checked"}.

        ``checked`` says whether the lookup got an answer: False when it failed (offline, rate limited, GitHub down) or
        was still running when the wait ended, so "nothing newer" is only claimed for a lookup that was made.
        ``available`` and ``version`` still describe a release an earlier check found."""
        finished = threading.Event()
        errors: list[BaseException] = []
        self.start_check(lambda _info: finished.set(), errors.append)
        answered = finished.wait(timeout)
        info = self.info
        return {"available": info is not None, "version": info.get("version") if info else None,
                "checked": answered and not errors}

    def skip(self) -> dict[str, Any]:
        """Stop offering the version that was found."""
        info = self.info
        if info is None:
            return {"skipped": None}
        self._settings.set("skip_version", str(info.get("version") or ""))
        return {"skipped": info.get("version")}


# ── Dashboard window ──────────────────────────────────────────────────────────

def post_close_to_dashboard(pid: int) -> bool:
    """Ask the dashboard window of process ``pid`` to close (WM_CLOSE), so it saves its bounds.

    The window is looked up by owner, not by title alone: a second monitor (an installed copy beside
    a dev build) can have a window with the same title, and FindWindowW names only one of them.
    """
    hwnd = dashboard_window_of(pid)
    return bool(hwnd) and bool(win32.PostMessageW(hwnd, win32.WM_CLOSE, 0, 0))


def reopen_dashboard(launcher: DashboardLauncher | None, trial: language_trial.LanguageTrial, trial_id: int,
                     open_dashboard: Callable[[], Any]) -> bool:
    """The language trial's reopen (#115): close the dashboard window and open a new one on Settings, which reads the
    locale of the moment. True when a window is being reopened. Its start is told to the trial with the trial's id: the
    window up, or a process that could not start, which goes back and opens the dashboard again the usual way."""
    if launcher is None:
        return False

    def started(ok: bool) -> None:
        if ok:
            trial.window_up(trial_id)
        elif trial.window_failed(trial_id):
            open_dashboard()

    return launcher.reopen("settings", started)


def dashboard_closed(launcher: DashboardLauncher | None, trial: language_trial.LanguageTrial, pid: int, *,
                     fallback: bool = False, open_dashboard: Callable[[], Any]) -> bool:
    """POST /api/dashboard/closed with the language trial (#115). The reopen's own close starts its new window. The
    current window's close goes back with no reopen; one whose page never loaded (``fallback``: the guard sent it to the
    browser) goes back and opens the dashboard again the usual way, with its own browser fallback. True when the notice
    is about the current window or the reopen's."""
    if launcher is None:
        return False
    if launcher.reopen_closed(pid):            # the reopen's own close: the new window starts now
        return True
    known = launcher.window_closed(pid)
    if known and fallback:
        if trial.window_failed():
            open_dashboard()
    elif known:
        trial.window_closed()
    return known


# ── The app ───────────────────────────────────────────────────────────────────

class MonitorApp:
    """The whole monitor. ``run()`` blocks until the user exits and returns the exit code.

    Every constructor argument is for tests and the smoke run: a fake data service or settings, a
    private mutex name, a fake platform, a clock, a pause check. The defaults are the real thing.
    """

    def __init__(
        self,
        *,
        dev: bool | None = None,
        settings: Settings | None = None,
        service_factory: Callable[[Settings], Any] | None = None,
        update_check_fn: Callable[..., Any] | None = None,
        open_url_fn: Callable[[str], None] | None = None,
        pause_check: Callable[[], bool] | None = None,
        platform_api: Any = plat,
        clock: Callable[[], datetime] | None = None,
        mutex: str | None = None,
        smoke: SmokeTest | None = None,
        animate_when_locked: bool = False,
        language_reader: i18n.WindowsLanguage | None = None,
    ) -> None:
        self.dev = is_dev_instance() if dev is None else dev
        # The app's language and formats (#87): the language setting (a language trial's choice first, #115), then Windows
        # (read through language_reader).
        self.locale = i18n.LocaleSource(
            lambda: language_trial.choice(self.settings) if self.settings is not None else "system",
            windows=language_reader if language_reader is not None else i18n.LazyWindows())
        self._settings_arg = settings
        pause = pause_check or platform_api.should_pause    # locked or screensaver: the data service waits
        # The data service also writes the status file Claude sessions read (#24).
        self._service_factory = service_factory or (
            lambda s: DataService(s, pause_check=pause, status_dir=paths.app_data_dir()))
        self._update_check_fn = update_check_fn
        self._open_url = open_url_fn or open_url
        self._plat = platform_api
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._mutex = mutex or mutex_name(self.dev)
        self._smoke = smoke
        self._animate_when_locked = animate_when_locked

        self.settings: Any = None
        self.host: UIHost | None = None
        self.service: Any = None
        self.server: ApiServer | None = None
        self.launcher: DashboardLauncher | None = None
        self.tray: TrayIcon | None = None
        self.tooltip: Tooltip | None = None
        self.floating: FloatingWidget | None = None
        self.taskbar: TaskbarWidget | None = None
        self.updates: UpdateTracker | None = None
        self.blinker: Blinker | None = None
        self.stats = FrameStats()
        self.started = threading.Event()        # set once the message loop is running
        self.exit_code: int | None = None       # a forced exit code (the smoke run sets it)

        self._lock = threading.Lock()           # guards the state hand-off from the data thread
        self._incoming: MonitorState | None = None
        self._pull_queued = False
        self._dirty: set[str] = set()
        self._apply_queued = False
        self._state: MonitorState | None = None
        self._ctx: RenderContext | None = None
        self._resolved: tuple[Any, Any] | None = None
        self._tray_key: Any = None
        self._tick_timer: int | None = None
        self._update_timer: int | None = None       # the six-hourly update re-check (UPDATE_RECHECK_S)
        self._alerts: AlertEngine | None = None     # built with the settings, in _build
        self._failures: dict[str, int] = {}
        self._torn_down = False
        self._update_note_done = False             # the note of a silent update was said, or there was none
        self._unsubscribers: list[Callable[[], None]] = []

    # ── Lifecycle ──

    def run(self) -> int:
        """Run until Exit. Returns 0 on a normal exit (also for a second launch, which hands over)."""
        guard = SingleInstance(self._mutex)
        if not guard.acquire():
            signal_first_instance()  # not logged: the first instance owns the log file and may be rotating it
            return 0
        setup_logging()
        log.info("Claude Usage Monitor %s starting%s", version.APP_VERSION, " (dev instance)" if self.dev else "")
        try:
            return self._run()
        finally:
            guard.release()

    def quit(self, exit_code: int = 0) -> None:
        """End run(). Safe from any thread."""
        if self.host is not None:
            self.host.quit(exit_code)

    def _run(self) -> int:
        self.settings = self._settings_arg if self._settings_arg is not None else Settings()
        themes.migrate_v1(self.settings)
        self._repair_startup()
        self.host = UIHost()
        try:
            self._build()
            code = self.host.run(handle_sigint=self.dev and _has_console())
        finally:
            self._finish()
        return self.exit_code if self.exit_code is not None else code

    def _repair_startup(self) -> None:
        """An installed copy that moved or updated rewrites its sign-in entry. A dev instance never
        touches the real one, and neither does a source checkout (startup.repair_if_enabled does
        nothing unless the build is frozen), so a test run cannot repoint an installed copy."""
        if self.dev:
            return
        try:
            startup.repair_if_enabled()
        except OSError as exc:
            log.warning("could not check the startup entry: %s", exc)

    def _build(self) -> None:
        settings, host = self.settings, self.host
        assert host is not None
        self.updates = UpdateTracker(settings, self._update_check_fn)
        self._alerts = AlertEngine(settings, locale_provider=self.locale)
        self.service = self._service_factory(settings)
        self._unsubscribers.append(self.service.subscribe(self._on_service_state))
        self.server = ApiServer(
            lambda: self.service.state,
            settings,
            refresh_cb=self.service.refresh_now,
            update_cb={
                "info": lambda: self.updates.api_info(),
                "check": self._check_updates_for_api,
                "apply": self._apply_update,
                "skip": lambda: self.updates.skip(),
            },
            update_status=update_check.status,
            dashboard_closed_cb=lambda pid, fallback=False: dashboard_closed(
                self.launcher, self.server.language_trial, pid, fallback=fallback, open_dashboard=self.open_dashboard),
            version=version.APP_VERSION,
            dev=self.dev,
            analytics_store=analytics_store,
            pricing_provider=lambda: service_pricing(self.service),
            locale_provider=self.locale,
            reopen_cb=lambda trial_id: reopen_dashboard(self.launcher, self.server.language_trial, trial_id,
                                                        self.open_dashboard),
        )
        self.server.start()
        self.launcher = DashboardLauncher(self.server, settings)
        self.tooltip = Tooltip(host, platform=self._plat, stats=self.stats)
        self.blinker = Blinker(host, self._on_blink)
        first = tray_tooltip(build_model(None, self._clock(), locale=self.locale()), dev=self.dev)
        self.tray = TrayIcon(host, first, self.open_dashboard, self._show_menu)
        self.tray.on_notify_click = self.open_dashboard
        self._sync_widgets()
        self._unsubscribers += [
            host.on_session_change(self._on_session),
            host.on_display_change(self._on_display),
            host.on_taskbar_created(self._on_display),
            host.on_settings_change(self._on_windows_setting),
            host.on_open_dashboard(self.open_dashboard),
            host.on_end_session(settings.save_now),
            settings.on_change(self._on_setting),
        ]
        # Registered last, so it runs first: before the windows and the tray remove themselves.
        host.add_cleanup(self._teardown)
        self._state = self.service.state
        self._refresh()
        if setting(settings, "check_updates"):
            self._start_update_check()
        self._arm_update_recheck()
        self.service.start()
        host.post(self.started.set)
        if self._smoke is not None:
            host.post(lambda: self._smoke.start(self))

    def _finish(self) -> None:
        """After the loop (or after a failed start): stop whatever is still running and flush."""
        self._teardown()
        if self.host is not None:
            self.host.close()
        if self.settings is not None:
            self.settings.close()

    def _teardown(self) -> None:
        """Shutdown order: the taskbar strip, dashboard, data service, API server, tray, the other windows,
        settings. Runs on the UI thread (a host cleanup); every step is guarded so one failure does not
        skip the rest. The strip goes first: it is a child of the taskbar, whose input Windows ties to this
        thread, so while the steps after it wait (the dashboard and the service, seconds each) the taskbar
        would wait with them."""
        if self._torn_down:
            return
        self._torn_down = True
        steps: list[tuple[str, Callable[[], None]]] = [
            ("animation", self._stop_timers),
            ("update re-check", self._stop_update_recheck),
            ("taskbar widget", self._destroy_taskbar),
            ("dashboard", self._close_dashboard),
            ("data service", self._stop_service),
            ("api server", lambda: self.server and self.server.stop()),
            ("tray icon", lambda: self.tray and self.tray.remove()),
            ("floating widget", lambda: self.floating and self.floating.destroy()),
            ("tooltip", lambda: self.tooltip and self.tooltip.destroy()),
            ("settings", lambda: self.settings and self.settings.close()),
        ]
        for name, step in steps:
            try:
                step()
            except Exception:
                log.exception("shutdown step %r failed", name)
        for unsubscribe in self._unsubscribers:
            try:
                unsubscribe()
            except Exception:
                log.exception("could not unsubscribe a listener")
        self._unsubscribers.clear()
        log.info("shut down")

    def _stop_timers(self) -> None:
        if self.blinker is not None:
            self.blinker.stop()
        self._cancel_tick()

    def _destroy_taskbar(self) -> None:
        taskbar, self.taskbar = self.taskbar, None   # a state that arrives later must not draw it again
        if taskbar is not None:
            taskbar.destroy()

    def _stop_update_recheck(self) -> None:
        if self._update_timer is not None and self.host is not None:
            self.host.kill_timer(self._update_timer)
        self._update_timer = None

    def _stop_service(self) -> None:
        if self.service is not None:
            self.service.stop(timeout=SERVICE_STOP_S)

    def _close_dashboard(self) -> None:
        """Close the dashboard window the polite way, so it saves its size through the API server,
        then make sure the child is gone."""
        launcher = self.launcher
        pid = launcher.pid if launcher is not None else None
        if launcher is None or pid is None:
            return
        post_close_to_dashboard(pid)
        deadline = time.monotonic() + DASHBOARD_CLOSE_S
        while launcher.running and time.monotonic() < deadline:
            time.sleep(0.05)
        launcher.close()

    # ── Public actions ──

    def open_dashboard(self) -> bool:
        """Show the dashboard: focus its window, or start it."""
        if self.launcher is None:
            return False
        opened = self.launcher.open()
        if not opened:
            log.warning("the dashboard could not be opened")
        return opened

    def menu_items(self) -> list[MenuItem]:
        offered = self.updates.offered() if self.updates is not None else None
        return menu_items(
            floating_on=bool(setting(self.settings, "show_floating")),
            taskbar_on=bool(setting(self.settings, "show_taskbar")),
            guard_on=bool(setting(self.settings, "guard_enabled")),
            waiting=len(self._waiting_sessions()),
            update_version=plain_version(offered.get("version")) if offered else None,
            open_dashboard=self.open_dashboard,
            toggle_floating=lambda: self._toggle("show_floating"),
            toggle_taskbar=lambda: self._toggle("show_taskbar"),
            toggle_guard=lambda: self._toggle("guard_enabled"),
            resume_waiting=self.resume_waiting,
            refresh=self.refresh_now,
            report_bug=lambda: self._open_url(bug_report_url()),
            update=self._apply_update,
            quit_app=self.quit,
            locale=self.locale(),
        )

    def refresh_now(self) -> None:
        if self.service is not None:
            self.service.refresh_now()

    def resume_waiting(self) -> None:
        """Release every Claude session waiting on the usage guard (#27), whatever the limits say."""
        try:
            agent_sessions.resume_now(paths.app_data_dir())
        except OSError:
            log.warning("could not release the waiting sessions", exc_info=True)

    def _waiting_sessions(self) -> list[dict]:
        try:
            return agent_sessions.waiting(paths.app_data_dir())
        except OSError:
            return []

    def call_on_ui(self, fn: Callable[[], Any], timeout: float = UI_CALL_TIMEOUT_S) -> Any:
        """Run ``fn`` on the UI thread and return its result (for other threads; never call it from
        the UI thread)."""
        assert self.host is not None
        outcome: dict[str, Any] = {}
        finished = threading.Event()

        def work() -> None:
            try:
                outcome["value"] = fn()
            except Exception as exc:
                outcome["error"] = exc
            finally:
                finished.set()

        self.host.post(work)
        if not finished.wait(timeout):
            raise TimeoutError("the UI thread did not answer")
        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("value")

    def _toggle(self, key: str) -> None:
        self.settings.set(key, not setting(self.settings, key))

    def _show_menu(self, x: int, y: int) -> None:
        if self.host is not None:
            show_menu(self.host, self.menu_items(), x, y)

    # ── Updates ──
    #
    # Everyone has to notice a new release, so three things tell the user, none of them a nag: a tray toast the
    # first time a release is found (UpdateTracker.announcement), the "Update to vX" menu item and the dashboard's
    # banner for as long as the release is on offer. The check runs at start and again every UPDATE_RECHECK_S while
    # the monitor runs; a check that fails is ignored and tried again at the next one.

    def _start_update_check(self) -> None:
        if self.updates is None:
            return
        try:
            self.updates.start_check(self._on_update_result)
        except Exception:  # not even a thread to run it on: the next check (or the next launch) tries again
            log.debug("could not start the update check", exc_info=True)

    def _on_update_result(self, info: dict[str, Any] | None) -> None:
        """The answer of a check, on its worker thread: a release that was found goes to the UI thread to be
        announced. Nothing found (or a failed check) is not worth a word."""
        host = self.host
        if info is not None and host is not None and not self._torn_down:
            host.post(self._announce_update)

    def _check_updates_for_api(self) -> dict[str, Any]:
        """The dashboard's "Check for updates now" (API thread): waits for the answer. A release it finds is on the
        user's screen already, so it is counted as told about and no toast follows later."""
        result = self.updates.check_now()
        if result.get("available"):
            self.updates.mark_announced()
        return result

    def _arm_update_recheck(self) -> None:
        if self.host is not None and self._update_timer is None:
            self._update_timer = self.host.set_timer(UPDATE_RECHECK_S * 1000, self._on_update_timer)

    def _on_update_timer(self) -> None:
        """Every UPDATE_RECHECK_S, on the UI thread: look again, unless the update check was switched off since."""
        if not self._torn_down and setting(self.settings, "check_updates"):
            self._start_update_check()

    def _announce_update(self) -> None:
        """Put a toast up for a newly found release, once per version. UI thread.

        Called whenever the answer could have changed: a check found a release, a state arrived, the session was
        unlocked. UpdateTracker.announcement() says whether there is a release the user has not been told about
        (found, not skipped, update check on, newer than the last toast). A toast that nobody would see is held
        back and the release stays untold, so the next call tries again: a locked session or screensaver, a
        fullscreen app in front, the user's quiet hours. Clicking the toast opens the dashboard (the same click
        handler as the alert toasts). The usage-alert switches (alerts_enabled and the alert_on_* kinds) are about
        limits and do not apply: only check_updates and the quiet hours do. Worded in the app's language of the
        moment (toast_locale)."""
        tracker, tray = self.updates, self.tray
        if tracker is None or tray is None or self._torn_down:
            return
        info = tracker.announcement()
        if info is None or self._toast_held_back():
            return
        try:
            locale = toast_locale(self.locale)
            shown = tray.notify(update_toast_title(info["version"], locale),   # a plain version: see announcement()
                                update_toast_body(locale))
        except Exception:  # a bug, not the shell's refusal: do not hit it again at every state
            log.exception("could not show the update notice")
            shown = True
        if shown is not False:      # False: the shell had no icon to attach it to (Explorer restarting); try again later
            tracker.mark_announced(info)

    def _announce_update_note(self) -> None:
        """Say once what the last update ended, then delete Setup's note. UI thread.

        To replace the files, Setup ends the monitor's MCP tool in open Claude Code sessions and their waits on the usage
        guard. Run by hand, it says so on its last page. Run by the app's update, nobody sees Setup, so it leaves the
        counts in UPDATE_NOTE_FILE for this, and the monitor words them in its language of the moment
        (update_note_text); an older Setup's sentences are said as they are. Held back like the update toast while
        nobody would see it, and kept when the shell has no icon to attach it to; only an update writes one, and an
        update starts the monitor again. A note that starts with "{" and is not Setup's counts says nothing and goes,
        logged without its text."""
        if self._update_note_done or self.tray is None or self._torn_down:
            return
        note = paths.app_data_dir() / UPDATE_NOTE_FILE
        try:
            raw = note.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:                 # none, which is the usual case, or one that cannot be read
            self._update_note_done = True
            return
        locale = toast_locale(self.locale)
        text = update_note_text(raw, locale)            # one line, as a balloon shows it
        if not text and is_counts_note(raw) and update_note_counts(raw) is None:
            log.warning("the update note is not one Setup writes (%d characters); it is deleted unsaid", len(raw))
        if text:
            if self._toast_held_back():
                return
            try:
                shown = self.tray.notify(update_note_title(locale), text)
            except Exception:  # a bug, not the shell's refusal: do not hit it again at every state
                log.exception("could not show the update note")
                shown = True
            if shown is False:
                return
        self._update_note_done = True
        try:
            note.unlink()
        except OSError:
            log.debug("could not delete the update note", exc_info=True)

    def _toast_held_back(self) -> bool:
        """Whether a toast would go unseen right now. UI thread."""
        if self.host is not None and self.host.locked:
            return True
        try:
            if self._plat.should_pause():       # a locked session or a running screensaver
                return True
        except Exception:
            log.debug("could not tell whether the session is locked", exc_info=True)
        return self._fullscreen() or in_quiet_hours(self.settings.get("alert_quiet_hours"), self._clock())

    def _apply_update(self) -> dict[str, Any]:
        """Install the update that was found: silently when this is the installed build, else open
        the release page. Returns how it went (for the API)."""
        info = self.updates.info if self.updates is not None else None
        if info is None:
            return {"started": False, "mode": "none"}
        # can_self_update is the one gate: a frozen build, this project's own release download and a SHA-256 to check
        # it against. What happens after that (the checks, the helper, whatever the temp folder is called) is
        # update_check's business, and it opens the release page itself when anything is not right.
        if update_check.can_self_update(info):
            update_check.apply_update(
                info["asset_url"], digest=info.get("asset_digest"),
                on_error=self._update_failed, on_before_exit=self._prepare_exit,
                language=setup_language(self.locale),
            )
            return {"started": True, "mode": "installer"}
        self._open_url(release_url(info))
        return {"started": True, "mode": "browser"}

    @staticmethod
    def _update_failed(exc: BaseException) -> None:
        log.warning("the update could not be installed: %s", type(exc).__name__)

    def _prepare_exit(self) -> None:
        """Runs on the updater's thread just before it hard-exits the process: tear everything down
        on the UI thread first, so the tray icon is removed and settings are written."""
        try:
            self.call_on_ui(self._teardown, timeout=SERVICE_STOP_S + DASHBOARD_CLOSE_S + 2)
        except Exception:
            log.exception("could not shut down before the update")
        if self.settings is not None:
            self.settings.save_now()

    # ── Data and settings arriving from other threads ──

    def _on_service_state(self, state: MonitorState) -> None:
        """Data thread: park the newest state and ask the UI thread to pick it up."""
        with self._lock:
            self._incoming = state
            if self._pull_queued:
                return
            self._pull_queued = True
        if self.host is not None:
            self.host.post(self._pull_state)

    def _pull_state(self) -> None:
        with self._lock:
            state, self._incoming = self._incoming, None
            self._pull_queued = False
        if state is None or self._torn_down:
            return
        self._state = state
        self._refresh()
        self._raise_alerts(state)
        self._announce_update()
        self._announce_update_note()

    def _on_setting(self, key: str, _value: Any) -> None:
        """Settings listener, on whichever thread changed the setting."""
        if key == "guard_enabled" and _value is True:     # a new holding episode starts from it (agent/guard.episode)
            self.settings.set(GUARD_ON_KEY, self._clock().astimezone(timezone.utc).isoformat(timespec="seconds"))
        listened = THEME_KEYS | WIDGET_KEYS | LOOK_KEYS | LANGUAGE_KEYS | {language_trial.TRIAL_KEY, "check_updates"}
        if (key.startswith("_") and key != language_trial.TRIAL_KEY) or key not in listened:   # a trial redraws (#115)
            return
        with self._lock:
            self._dirty.add(key)
            if self._apply_queued:
                return
            self._apply_queued = True
        if self.host is not None:
            self.host.post(self._apply_settings)

    def _apply_settings(self) -> None:
        with self._lock:
            keys, self._dirty = self._dirty, set()
            self._apply_queued = False
        if self._torn_down or not keys:
            return
        if keys & THEME_KEYS:
            self._resolved = None
        if keys & WIDGET_KEYS:
            self._sync_widgets()
        if "check_updates" in keys and setting(self.settings, "check_updates") and not self.updates.checked:
            self._start_update_check()
        self._refresh()

    # ── Windows' own notifications ──

    def _on_session(self, locked: bool) -> None:
        """Lock stops the animation and the clock; unlock redraws, re-places and asks for fresh data."""
        if locked:
            self._stop_timers()
            return
        self._resolved = None
        self.refresh_now()
        self._refresh()
        self._announce_update()     # a release found while the session was locked is announced to whoever is back
        self._announce_update_note()

    def _on_display(self) -> None:
        """The display layout or the taskbar changed: place the widgets again."""
        self._refresh()

    def _on_windows_setting(self, area: str) -> None:
        """WM_SETTINGCHANGE: a moved work area or taskbar re-places the widgets, and a colour change
        (ImmersiveColorSet) may change the Gates system accent."""
        if area == "app":
            return
        if area == "ImmersiveColorSet":
            self._resolved = None
        if area == "intl":                                  # the regional format or the clock changed (#87)
            self.locale.refresh()
        self._refresh()

    # ── Widgets ──

    def _sync_widgets(self) -> None:
        """Create or destroy the widgets to match show_floating and show_taskbar."""
        host = self.host
        assert host is not None
        want_floating = bool(setting(self.settings, "show_floating"))
        want_taskbar = bool(setting(self.settings, "show_taskbar"))
        if want_floating and self.floating is None:
            self.floating = FloatingWidget(
                host,
                get_position=lambda: self.settings.get("position"),
                set_position=lambda x, y: self.settings.set("position", {"x": x, "y": y}),
                on_open=self.open_dashboard,
                on_menu=self._show_menu,
                tooltip=self.tooltip,
                on_visibility=self._sync_animation,
                platform=self._plat,
                stats=self.stats,
            )
        elif not want_floating and self.floating is not None:
            self.floating.destroy()
            self.floating = None
        if want_taskbar and self.taskbar is None:
            self.taskbar = TaskbarWidget(
                host,
                on_open=self.open_dashboard,
                on_menu=self._show_menu,
                tooltip=self.tooltip,
                on_visibility=self._sync_animation,
                platform=self._plat,
                stats=self.stats,
            )
        elif not want_taskbar and self.taskbar is not None:
            self.taskbar.destroy()
            self.taskbar = None

    # ── Drawing ──

    def _theme(self) -> tuple[Any, Any]:
        if self._resolved is None:
            self._resolved = themes.resolve(self.settings)
        return self._resolved

    def _build_context(self) -> RenderContext:
        settings = self.settings
        theme, variant = self._theme()
        reduce_motion = bool(setting(settings, "reduce_motion"))
        lit = True if reduce_motion or self.blinker is None else self.blinker.lit
        model = build_model(self._state, self._clock(), show_scoped=show_scoped(settings), blink_on=lit,
                            locale=self.locale())
        return RenderContext(
            model=model,
            theme=theme,
            variant=variant,
            skin=get_skin(theme.id),
            floating=RenderOptions(
                transparent_bg=bool(setting(settings, "float_transparent_bg")),
                text_fx=bool(setting(settings, "float_text_fx")),
                reduce_motion=reduce_motion,
            ),
            taskbar=RenderOptions(
                transparent_bg=bool(setting(settings, "taskbar_transparent_bg")),
                text_fx=bool(setting(settings, "taskbar_text_fx")),
                reduce_motion=reduce_motion,
            ),
            hide_floating_in_fullscreen=bool(setting(settings, "hide_floating_in_fullscreen")),
        )

    def _refresh(self) -> None:
        """Rebuild the context from the latest state, settings and clock, and redraw every surface.
        Unchanged surfaces cost almost nothing, so this is safe to call often."""
        if self._torn_down or self.host is None:
            return
        try:
            ctx = self._build_context()
        except Exception:
            self._failed("context")
            return
        self._show(ctx)
        self._schedule_tick()

    def _show(self, ctx: RenderContext) -> None:
        """Draw ``ctx`` on every surface. A surface that fails to draw is logged and does not stop the
        rest. The blink redraws through here with the context it already has (only the mark's phase
        differs), which is why a toggle finds both frames in the surfaces' caches."""
        self._ctx = ctx
        draws: list[tuple[str, Callable[[], None]]] = [
            ("floating", lambda: self.floating and self.floating.render(ctx)),
            ("taskbar", lambda: self.taskbar and self.taskbar.render(ctx)),
            ("tooltip", lambda: self.tooltip and self.tooltip.update(ctx)),
            ("tray", lambda: self._update_tray(ctx)),
        ]
        for name, draw in draws:
            try:
                draw()
            except Exception:
                self._failed(name)
        self._sync_animation()

    def _failed(self, name: str) -> None:
        """Log a drawing failure: the first, then every hundredth, so a timer cannot flood the log."""
        count = self._failures[name] = self._failures.get(name, 0) + 1
        if count == 1 or count % 100 == 0:
            log.exception("drawing the %s failed (%d so far)", name, count)

    def _update_tray(self, ctx: RenderContext) -> None:
        tray = self.tray
        if tray is None:
            return
        first = ctx.model.rows[0] if ctx.model.rows else None
        key = (ctx.theme.id, ctx.variant, ctx.model.stale, first.percent if first else None,
               first.severity if first else None)
        if key != self._tray_key:
            images = {size: ctx.skin.render_tray_icon(ctx.model, ctx.theme, ctx.variant, size) for size in TRAY_SIZES}
            tray.set_images(images)
            self._tray_key = key
            self.stats.rendered["tray"] += 1
        tray.set_tooltip(tray_tooltip(ctx.model, dev=self.dev))

    def _raise_alerts(self, state: MonitorState) -> None:
        """Show a tray toast for each alert the engine finds in ``state``. UI thread. Nothing in here
        raises: a failing check or toast must not cost the redraw that has already happened."""
        engine, tray = self._alerts, self.tray
        if engine is None or tray is None:
            return
        try:
            alerts = engine.evaluate(state, suppressed=self._fullscreen())
        except Exception:  # the engine promises not to raise; this path does not depend on the promise
            log.exception("alert evaluation failed")
            return
        for alert in alerts:
            try:
                tray.notify(alert.title, alert.message)
            except Exception:
                log.exception("could not show a %s alert", alert.kind)

    def _fullscreen(self) -> bool:
        """Whether a fullscreen app has the foreground, when a toast would land on top of it."""
        try:
            return bool(self._plat.is_fullscreen_foreground())
        except Exception:  # an unreadable foreground is no reason to lose an alert
            log.debug("could not tell whether a fullscreen app is in front", exc_info=True)
            return False

    # ── Animation and the clock ──

    def _widgets_visible(self) -> bool:
        return any(w is not None and w.visible for w in (self.floating, self.taskbar))

    def _animation_allowed(self) -> bool:
        return self._animate_when_locked or not (self.host is not None and self.host.locked)

    def _wants_blink(self) -> bool:
        ctx = self._ctx
        if ctx is None or not self._animation_allowed() or ctx.model.status is not ApiStatus.LIVE:
            return False
        return (not ctx.floating.reduce_motion and blink_cycle(ctx.theme) is not None
                and self._widgets_visible())

    def _sync_animation(self) -> None:
        """Start the blinker when a visible widget has a blinking mark to show, stop it otherwise."""
        blinker, ctx = self.blinker, self._ctx
        if blinker is None or ctx is None:
            return
        cycle = blink_cycle(ctx.theme) if self._wants_blink() else None
        if cycle is not None:
            blinker.start(cycle)
        elif blinker.running:
            blinker.stop()
            self._show(ctx.with_blink(True))  # back to the steady, lit frame

    def _on_blink(self, lit: bool) -> None:
        if self._ctx is not None and not self._torn_down:
            self._show(self._ctx.with_blink(lit))

    def _schedule_tick(self) -> None:
        self._cancel_tick()
        if self._torn_down or self.host is None or not self._animation_allowed():
            return
        delay = tick_delay_ms(self._age_seconds(), self._resume_in_seconds())
        self._tick_timer = self.host.set_timer(delay, self._on_tick, repeat=False)

    def _cancel_tick(self) -> None:
        if self._tick_timer is not None and self.host is not None:
            self.host.kill_timer(self._tick_timer)
        self._tick_timer = None

    def _on_tick(self) -> None:
        self._tick_timer = None
        self._refresh()

    def _age_seconds(self) -> float | None:
        fetched = self._state.usage_fetched_at if self._state is not None else None
        if fetched is None or self._ctx is None or self._ctx.model.age_text is None:
            return None
        return (self._clock() - fetched).total_seconds()

    def _resume_in_seconds(self) -> float | None:
        """Seconds until the usage guard lets work resume, while it holds with a known resume time."""
        guard = self._ctx.model.guard if self._ctx is not None else None
        if guard is None or guard.resume_at is None:
            return None
        return (guard.resume_at - self._clock()).total_seconds()

    # ── Diagnostics ──

    def _tray_text(self) -> str:
        """The tray tooltip as the tray was last given it: the shown state's, or the first one before any state."""
        model = self._ctx.model if self._ctx is not None else build_model(None, self._clock(), locale=self.locale())
        return tray_tooltip(model, dev=self.dev)

    def describe(self) -> dict[str, Any]:
        """A snapshot of the live UI for the smoke report. UI thread only. ``tray_tooltip`` and ``menu_labels`` are
        the tray's words in the app's language (#93), so a run in a dev instance's language shows them."""
        def window_info(widget: Any) -> dict[str, Any] | None:
            if widget is None:
                return None
            window = widget.window
            return {"visible": bool(window.visible), "rect": list(window.rect), "dpi": window.dpi,
                    "parent": window.parent}

        theme = self._resolved
        taskbar = self._plat.taskbar_info()
        return {
            "locked": bool(self.host and self.host.locked),
            "theme": [theme[0].id, theme[1].id] if theme else None,
            "floating": window_info(self.floating),
            "taskbar": window_info(self.taskbar),
            "taskbar_hostable": bool(taskbar is not None and strip_supported(taskbar)),   # a taskbar the strip can sit in
            "tray": {"added": bool(self.tray and self.tray.added), "icon_px": self.tray.icon_size if self.tray else 0},
            "tray_tooltip": self._tray_text(),
            "menu_labels": [item.label for item in self.menu_items() if not item.separator],
            "tooltip_visible": bool(self.tooltip and self.tooltip.visible),
            "frames": self.stats.snapshot(),
            "blink": {"running": bool(self.blinker and self.blinker.running),
                      "toggles": self.blinker.toggles if self.blinker else 0},
            "update_recheck": self._update_timer is not None,
            "gdi_objects": win32.GetGuiResources(win32.GetCurrentProcess(), win32.GR_GDIOBJECTS),
            "user_objects": win32.GetGuiResources(win32.GetCurrentProcess(), win32.GR_USEROBJECTS),
            "ui_thread_cpu_s": round(time.thread_time(), 3),
        }


def _has_console() -> bool:
    stream = sys.stderr
    return bool(stream is not None and getattr(stream, "isatty", lambda: False)())


# ── The smoke run ─────────────────────────────────────────────────────────────

class _Collector(logging.Handler):
    """Keeps the warnings and errors the app logs, and counts the server's request lines."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.requests = 0
        self.seen: dict[str, int] = {}      # "GET /api/themes" -> how many times it was requested
        self._lock = threading.Lock()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = f"{record.name}: {record.getMessage()}"
            if record.exc_info and record.exc_info[0] is not None:
                text += f" [{record.exc_info[0].__name__}: {str(record.exc_info[1])[:200]}]"
            with self._lock:
                if record.levelno >= logging.ERROR:
                    self.errors.append(text[:600])
                elif record.levelno >= logging.WARNING:
                    self.warnings.append(text[:600])
                elif record.name.endswith("ui.server") and record.getMessage().startswith("api "):
                    self.requests += 1
                    line = record.getMessage()[len("api "):]
                    self.seen[line] = self.seen.get(line, 0) + 1
        except Exception:  # a logging handler must never raise into the code that logged
            self.handleError(record)

    def request_count(self) -> int:
        with self._lock:
            return self.requests

    def count_of(self, line: str) -> int:
        """How many times the server logged the request ``line`` ("GET /api/themes": method and path)."""
        with self._lock:
            return self.seen.get(line, 0)


class SmokeTest:
    """``main.py --smoke-test SECONDS REPORT.json``: run the real app, exercise it, write a report.

    A probe thread starts once the message loop runs. It reads the page and /api/state through the
    real server with the per-run token, changes settings the way the dashboard does (theme switches,
    widget toggles), opens the dashboard child for about five seconds and closes it, reads every
    statistics route and both exports, and takes snapshots of the live windows. The report holds
    counts, ports, statuses, sizes and error text, never usage content or tokens. The exit code is 0
    when no errors were recorded.
    """

    DASHBOARD_OPEN_S = 5.0
    DASHBOARD_CLOSE_WAIT_S = 6.0
    PAGE_BOOT_REQUEST = "GET /api/themes"      # what the page's script asks for first, once it runs
    PAGE_BOOT_WAIT_S = 10.0                    # how much longer than DASHBOARD_OPEN_S a slow start is given
    DATABASE_WAIT_S = 20.0
    # The keys of /api/state's ``update`` block that the dashboard's banner and Settings page read.
    UPDATE_KEYS = ("available", "version", "url", "can_self_update", "skipped", "info", "skip_version")
    # The routes the analytics step reads and the top-level keys each JSON answer must have.
    ANALYTICS_ROUTES: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("/api/analytics/cost", ("windows", "plan", "value", "monthly", "breakdowns")),
        ("/api/analytics/efficiency", ("cache", "thinking", "tools", "productivity")),
        ("/api/analytics/pacing", ("session", "weekly", "scoped")),
        ("/api/analytics/history", ("days", "hour_weekday", "streaks", "odometer")),
        ("/api/analytics/sessions", ("sessions",)),
        ("/api/export?format=json", ("rows",)),
        ("/api/export?format=csv", ()),             # a download, not JSON: only the status and size count
    )

    def __init__(self, seconds: float, report_path: str | Path) -> None:
        self.seconds = max(5.0, float(seconds))
        self.report_path = Path(report_path)
        self.collector = _Collector()
        self.report: dict[str, Any] = {"ok": False, "steps": {}, "errors": [], "warnings": []}
        self.began = False
        self._app: MonitorApp | None = None
        self._t0 = 0.0
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    # Wiring

    def install(self) -> None:
        """Start collecting log records. Called before the app starts."""
        root = logging.getLogger("usage_monitor")
        root.addHandler(self.collector)
        logging.getLogger("usage_monitor.ui.server").setLevel(logging.DEBUG)

    def start(self, app: MonitorApp) -> None:
        """Called on the UI thread when the loop is running: start the probe thread."""
        self._app = app
        self.began = True
        self._t0 = time.monotonic()
        threading.Thread(target=self._probe, name="smoke-probe", daemon=True).start()

    def exit_code(self, run_code: int) -> int:
        """The process exit code, after the report is written (see finish)."""
        return 1 if (self.report["errors"] or not self.report["ok"]) else run_code

    def finish(self, run_code: int) -> int:
        """Write the report for a run that ended (or never began) and return the exit code."""
        if not self.began:
            self.report["errors"].append("the app never started its loop (another dev instance running?)")
        self._merge_logs()
        self.report["ok"] = self.began and not self.report["errors"]
        self.report["run_exit_code"] = run_code
        self._write()
        return self.exit_code(run_code)

    # The probe

    def _probe(self) -> None:
        app = self._app
        assert app is not None
        schedule = [
            (1.5, "api", self._step_api),
            (3.0, "windows", self._step_windows),
            (5.0, "live_settings", self._step_live_settings),
            (13.0, "dashboard", self._step_dashboard),
            (26.0, "analytics", self._step_analytics),
        ]
        try:
            for offset, name, step in schedule:
                if offset + 2 > self.seconds:
                    self.report["steps"][name] = "skipped: the run is too short"
                    continue
                self._sleep_until(offset)
                self._step(name, step)
            self._poll_until(self.seconds - 1.5)
            self._step("final", self._step_final)
        except Exception as exc:  # the probe itself must still end the run
            self.report["errors"].append(f"probe crashed: {type(exc).__name__}: {exc}"[:300])
        finally:
            self._merge_logs()
            self.report["ok"] = not self.report["errors"]
            self.report["run_exit_code"] = 0
            self.report["seconds_run"] = round(time.monotonic() - self._t0, 1)
            self._write()
            app.quit(0 if self.report["ok"] else 1)

    def _sleep_until(self, offset: float) -> None:
        wait = self._t0 + offset - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def _poll_until(self, offset: float) -> None:
        """Read /api/state every five seconds until ``offset`` seconds into the run."""
        polls = self.report.setdefault("state_polls", [])
        while time.monotonic() - self._t0 < offset:
            self._sleep_until(min(offset, time.monotonic() - self._t0 + 5.0))
            try:
                polls.append(self._state_summary(self._get_json("/api/state")))
            except Exception as exc:
                self.report["errors"].append(f"state poll failed: {type(exc).__name__}: {exc}"[:300])
                return

    def _step(self, name: str, fn: Callable[[], dict[str, Any] | None]) -> None:
        began = time.monotonic()
        try:
            self.report["steps"][name] = {"result": fn() or {}, "seconds": round(time.monotonic() - began, 2)}
        except Exception as exc:
            message = f"step {name} failed: {type(exc).__name__}: {exc}"[:400]
            self.report["steps"][name] = {"error": message}
            self.report["errors"].append(message)

    # Talking to the real server

    def _call(self, method: str, path: str, *, body: Any = None, token: bool = True) -> tuple[int, bytes]:
        app = self._app
        assert app is not None and app.server is not None
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"X-Monitor-Token": app.server.token} if token else {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(f"http://127.0.0.1:{app.server.port}{path}", data=data,
                                         method=method, headers=headers)
        try:
            with self._opener.open(request, timeout=10) as response:
                return response.status, response.read(1024 * 1024)
        except urllib.error.HTTPError as err:
            return err.code, err.read(65536)

    def _get_json(self, path: str) -> dict[str, Any]:
        status, body = self._call("GET", path)
        if status != 200:
            raise RuntimeError(f"GET {path} answered {status}")
        return json.loads(body.decode("utf-8"))

    def _post(self, path: str, body: Any) -> dict[str, Any]:
        status, raw = self._call("POST", path, body=body)
        if status != 200:
            raise RuntimeError(f"POST {path} answered {status}")
        return json.loads(raw.decode("utf-8"))

    @staticmethod
    def _state_summary(payload: Mapping[str, Any]) -> dict[str, Any]:
        """Numbers and words only: the API status, the two limits, the theme and the ingest counts."""
        state = payload.get("state") or {}
        usage = state.get("usage") or {}
        limits = {item.get("kind"): item.get("percent") for item in usage.get("limits", []) if isinstance(item, dict)}
        ingest = state.get("ingest") or {}
        theme = payload.get("theme") or {}
        return {
            "status": state.get("status"),
            "session_pct": limits.get("session"),
            "weekly_pct": limits.get("weekly_all"),
            "theme": [theme.get("id"), theme.get("variant")],
            "ingest_files": [ingest.get("files_done"), ingest.get("files_total")],
            "ingest_running": ingest.get("running"),
            "ingest_error": ingest.get("last_error"),
            "update_available": (payload.get("update") or {}).get("available"),
        }

    def _ui(self) -> dict[str, Any]:
        app = self._app
        assert app is not None
        return app.call_on_ui(app.describe)

    # Steps

    def _step_api(self) -> dict[str, Any]:
        app = self._app
        assert app is not None and app.server is not None
        token = app.server.token.encode("ascii")
        status, page = self._call("GET", f"/?k={app.server.token}", token=False)     # the address the dashboard opens
        token_in_page = token in page
        bare_status, bare_page = self._call("GET", "/", token=False)                 # and the page without its key
        unauthorised, _ = self._call("GET", "/api/state", token=False)
        payload = self._get_json("/api/state")
        themes_payload = self._get_json("/api/themes")
        refreshed = self._post("/api/refresh", {})
        if status != 200 or not token_in_page:
            raise RuntimeError("the page did not load with the monitor token")
        if bare_status != 401 or token in bare_page:
            raise RuntimeError(f"the page without its key answered {bare_status}, not 401, or showed the token")
        if unauthorised != 401:
            raise RuntimeError(f"/api/state without the token answered {unauthorised}, not 401")
        for key in ("state", "settings", "theme", "version", "update", "dev"):
            if key not in payload:
                raise RuntimeError(f"/api/state has no {key!r}")
        missing = [key for key in self.UPDATE_KEYS if key not in (payload["update"] or {})]
        if missing:
            raise RuntimeError(f"/api/state update has no {', '.join(missing)}")
        self.report["server_port"] = app.server.port
        self.report["api_status"] = self._state_summary(payload)["status"]
        self.report["version"] = payload["version"]
        return {
            "index_status": status,
            "token_in_page": token_in_page,
            "keyless_page_status": bare_status,
            "unauthorised_status": unauthorised,
            "state": self._state_summary(payload),
            "themes": [item.get("id") for item in themes_payload.get("themes", [])],
            "refresh_ok": bool(refreshed.get("ok")),
        }

    def _step_windows(self) -> dict[str, Any]:
        app = self._app
        assert app is not None
        before = self._ui()
        shown = app.call_on_ui(self._show_tooltip)
        after = self._ui()
        if before["floating"] is not None and not before["floating"]["visible"]:
            raise RuntimeError("the floating widget is not visible")
        if before["tray"]["added"] is not True:
            raise RuntimeError("the tray icon was not added")
        if before["update_recheck"] is not True:
            raise RuntimeError("the six-hourly update check is not armed")
        problem = self._strip_problem(before)
        if problem:
            raise RuntimeError(problem)
        keys = self._keys_shown(before)
        if keys:
            raise RuntimeError(f"the tray shows catalog keys, not their words (are the catalog files there?): {keys}")
        self.report["windows"] = before
        self.report["tray_tooltip"], self.report["menu_labels"] = before.get("tray_tooltip"), before.get("menu_labels")
        strip = before.get("taskbar")
        return {"tooltip_shown": shown, "frames_before": before["frames"], "frames_after": after["frames"],
                "strip_in_taskbar": bool(strip is not None and strip.get("parent") is not None)}

    @staticmethod
    def _strip_problem(snap: Mapping[str, Any]) -> str | None:
        """Why the strip is not where it belongs, or None: a taskbar here can hold it (#29), and it floats instead.
        A refused taskbar floats it until it is asked again a minute later (#32), so a release run must not see that."""
        strip = snap.get("taskbar")
        if strip is not None and snap.get("taskbar_hostable") and strip.get("parent") is None:
            return "the taskbar strip floats over the taskbar instead of sitting in it"
        return None

    @staticmethod
    def _keys_shown(snap: Mapping[str, Any]) -> list[str]:
        """The tray tooltip's phrases and the menu's labels that are a whole catalog key: what a missing catalog shows,
        since Catalog.text gives the key for a key it lacks (#93: the installed copy's widgets read the catalog files).
        Only a whole phrase counts: "Update to v2.1.0" holds the key-shaped "v2.1.0" and is no key."""
        phrases = str(snap.get("tray_tooltip") or "").removesuffix(DEV_MARK).split(TIP_JOIN)
        return [text for text in (*phrases, *(snap.get("menu_labels") or ())) if i18n._KEY.fullmatch(text)]

    def _show_tooltip(self) -> bool:
        """Show the tooltip the way a hover dwell does, then hide it again."""
        app = self._app
        assert app is not None and app.tooltip is not None
        widget = app.floating or app.taskbar
        if widget is None:
            return False
        widget.show_tooltip()
        visible = app.tooltip.visible
        widget.hide_tooltip()
        return visible

    @staticmethod
    def _settings_to_restore(payload: Mapping[str, Any]) -> dict[str, Any]:
        """The settings _step_live_settings puts back, from a /api/state payload. The colour is the accent of the
        variant that applies, not the stored string: a stored colour retired in 2.2 (cyan) reads as the one that
        replaced it (blue), and /api/settings refuses the retired id. For every other choice the two are the same."""
        original = payload.get("settings") or {}
        wanted = {key: original[key] for key in ("theme_id", "theme_variant", "theme_mode", "show_taskbar",
                                                  "reduce_motion") if key in original}
        applied = (payload.get("theme") or {}).get("variant")
        if isinstance(applied, str) and "theme_variant" in wanted:
            wanted["theme_variant"] = applied.removesuffix("-dark").removesuffix("-light")   # a Gates id is accent-mode
        return wanted

    def _step_live_settings(self) -> dict[str, Any]:
        """Switch themes and toggle widgets through the API, and check that the UI follows live."""
        wanted = self._settings_to_restore(self._get_json("/api/state"))
        seen: dict[str, Any] = {}
        try:
            for label, change in (
                ("night_city", {"theme_id": "night_city", "theme_variant": "blackwall"}),
                ("gates", {"theme_id": "gates", "theme_variant": "blue", "theme_mode": "dark"}),
                ("starbase", {"theme_id": "starbase", "theme_variant": "federation"}),
                ("overseer", {"theme_id": "overseer", "theme_variant": "pip"}),
                ("nostromo", {"theme_id": "nostromo", "theme_variant": "amber"}),
                ("taskbar_off", {"show_taskbar": False}),
                ("taskbar_on", {"show_taskbar": True}),
                ("reduce_motion_on", {"reduce_motion": True}),
                ("reduce_motion_off", {"reduce_motion": False}),
            ):
                self._post("/api/settings", change)
                time.sleep(0.8)
                seen[label] = self._ui()
        finally:
            self._post("/api/settings", wanted)  # leave the dev settings as they were
        for theme_id in ("night_city", "gates", "starbase", "overseer", "nostromo"):
            if (seen[theme_id]["theme"] or [None])[0] != theme_id:
                raise RuntimeError(f"the UI did not switch to {theme_id}")
        if seen["taskbar_off"]["taskbar"] is not None or seen["taskbar_on"]["taskbar"] is None:
            raise RuntimeError("the taskbar widget did not follow show_taskbar")
        problem = self._strip_problem(seen["taskbar_on"])        # the strip it brings back must be in the taskbar too
        if problem:
            raise RuntimeError(problem)
        return {label: {"theme": snap["theme"], "taskbar": snap["taskbar"] is not None,
                        "frames": snap["frames"]["rendered"]} for label, snap in seen.items()}

    def _step_dashboard(self) -> dict[str, Any]:
        app = self._app
        assert app is not None and app.launcher is not None
        launcher = app.launcher
        before = self.collector.request_count()
        themes_before = self.collector.count_of(self.PAGE_BOOT_REQUEST)
        opened = launcher.open()
        began = time.monotonic()
        pid = launcher.pid
        time.sleep(self.DASHBOARD_OPEN_S)
        alive = launcher.running
        requests = self.collector.request_count() - before
        booted = self._wait_for(lambda: self.collector.count_of(self.PAGE_BOOT_REQUEST) > themes_before,
                                self.PAGE_BOOT_WAIT_S)       # a cold web view can need longer than the five seconds
        closed_politely = bool(pid and post_close_to_dashboard(pid))
        exited = self._wait_for(lambda: not launcher.running, self.DASHBOARD_CLOSE_WAIT_S)
        if not exited:
            launcher.close()
        bounds = self._get_json("/api/state")["settings"].get("dashboard_bounds")
        result = {
            "opened": opened, "alive_after_5s": alive, "requests_while_open": requests, "page_booted": booted,
            "close_posted": closed_politely, "exited_after_close": exited,
            "bounds_saved": bounds is not None, "open_seconds": round(time.monotonic() - began, 1),
        }
        if not (opened and alive):
            raise RuntimeError(f"the dashboard did not stay open: {result}")
        if requests < 1:
            raise RuntimeError(f"the dashboard window never loaded the page: {result}")
        if not booted:
            # The child reads /api/state itself before it opens a window, and a web view that cannot run the page
            # (the IE11 engine, a WebView2 that failed to start) still fetches index.html and its files. Only a page
            # whose script ran asks for the themes.
            raise RuntimeError(f"the dashboard page loaded but never started: {result}")
        if not exited:
            raise RuntimeError(f"the dashboard did not close when asked: {result}")
        return result

    def _step_analytics(self) -> dict[str, Any]:
        """Read every statistics route and both downloads as the dashboard does, and check their shape.

        Nothing but statuses, sizes and timings goes into the report.
        """
        self._wait_for(self._statistics_ready, self.DATABASE_WAIT_S)
        results: dict[str, Any] = {}
        problems: list[str] = []
        for route, keys in self.ANALYTICS_ROUTES:
            began = time.monotonic()
            status, body = self._call("GET", route)
            results[route] = {"status": status, "bytes": len(body),
                              "ms": round((time.monotonic() - began) * 1000)}
            if status != 200:
                problems.append(f"GET {route} answered {status}")
            elif keys:
                problem = self._shape_problem(route, body, keys)
                if problem:
                    problems.append(problem)
        if problems:
            raise RuntimeError("; ".join(problems))
        return results

    def _statistics_ready(self) -> bool:
        """Whether the statistics answer yet. The data service makes and upgrades the database in its first
        cycle, and until then the routes say 503 (they never create it themselves)."""
        try:
            return self._call("GET", "/api/analytics/pacing")[0] == 200
        except OSError:
            return False

    @staticmethod
    def _shape_problem(route: str, body: bytes, keys: tuple[str, ...]) -> str | None:
        try:
            payload = json.loads(body.decode("utf-8"))
        except ValueError:
            return f"GET {route} did not answer JSON"
        missing = [key for key in keys if not isinstance(payload, dict) or key not in payload]
        return f"GET {route} lacks {', '.join(missing)}" if missing else None

    @staticmethod
    def _wait_for(done: Callable[[], bool], timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if done():
                return True
            time.sleep(0.1)
        return bool(done())

    def _step_final(self) -> dict[str, Any]:
        app = self._app
        assert app is not None
        final = self._ui()
        first = self.report.get("windows", {})
        self.report["final_windows"] = final
        elapsed = time.monotonic() - self._t0
        self.report["ui_thread_cpu_percent"] = round(100 * final["ui_thread_cpu_s"] / max(elapsed, 1.0), 2)
        self.report["gdi_objects"] = [first.get("gdi_objects"), final["gdi_objects"]]
        self.report["user_objects"] = [first.get("user_objects"), final["user_objects"]]
        self.report["frames"] = final["frames"]
        self.report["blink_toggles"] = final["blink"]["toggles"]
        service_error = (app.service.state.ingest.last_error if app.service and app.service.state else None)
        if service_error:
            self.report["warnings"].append(f"data service: {service_error}"[:300])
        return {}

    # Report

    def _merge_logs(self) -> None:
        for text in self.collector.errors:
            if text not in self.report["errors"]:
                self.report["errors"].append(text)
        self.report["warnings"] = list(dict.fromkeys(self.report["warnings"] + self.collector.warnings))[:50]

    def _write(self) -> None:
        self.report.setdefault("python", sys.version.split()[0])
        self.report.setdefault("dev", True)
        self.report["seconds_requested"] = self.seconds
        try:
            self.report_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.report_path.with_name(self.report_path.name + ".tmp")
            tmp.write_text(json.dumps(self.report, indent=2, default=str), encoding="utf-8")
            os.replace(tmp, self.report_path)
        except OSError as exc:
            log.error("could not write the smoke report: %s", exc)


def run_smoke_test(seconds: float, report_path: str | Path) -> int:
    """Run the app for ``seconds`` under SmokeTest. Returns the exit code (0 = clean).

    The run is always a dev instance, whatever the environment says: it takes the dev mutex and
    controller window (an installed copy can run beside it) and never touches the sign-in entry.
    """
    smoke = SmokeTest(seconds, report_path)
    smoke.install()
    os.environ[DEV_ENV] = "1"   # the controller window class and the dashboard child read it too
    code = 1
    try:
        # An unattended run is often on a locked desktop, where the real pause check would keep the
        # data service idle all along. The run must exercise the data path, so it never pauses.
        code = MonitorApp(dev=True, smoke=smoke, animate_when_locked=True, pause_check=lambda: False).run()
    except Exception as exc:
        smoke.report["errors"].append(f"the app crashed: {type(exc).__name__}: {exc}"[:400])
        log.exception("smoke test: the app crashed")
    return smoke.finish(code)


__all__ = [
    "Blinker",
    "MonitorApp",
    "SingleInstance",
    "SmokeTest",
    "UpdateTracker",
    "analytics_store",
    "blink_cycle",
    "in_quiet_hours",
    "is_counts_note",
    "menu_items",
    "mutex_name",
    "run_smoke_test",
    "service_pricing",
    "tick_delay_ms",
    "toast_locale",
    "tray_tooltip",
    "update_note_counts",
    "update_note_text",
    "update_note_title",
    "update_note_words",
    "update_toast_body",
    "update_toast_title",
]

"""The language trial (#115): a language change that changes what the monitor shows is tried before it is kept.

The new choice lives in a runtime settings key (TRIAL_KEY), which the locale reads first (``choice``) and which is never
saved, so the whole app follows it at once and a restart, a crash or an End task goes back to the kept language. The
monitor reopens the dashboard in the new language; its page shows a keep-or-revert prompt once the theme's opening is
over and says when the prompt can be seen (``shown``). Only then does the countdown run, and it pauses while the page
is hidden (``hidden``). Keep saves the language. Revert, the countdown's end, a page that never shows the prompt within
SHOW_LIMIT_S, or a reopened window that fails go back to the kept language; closing the window does too, with no reopen.

A choice that changes nothing on screen (System resolving to the language already shown) is saved at once, as before:
there is nothing to keep or revert.

No UI imports. The owner hands in how to reopen the dashboard (``reopen(trial id) -> bool``), the locale a setting value
would give now (``locale_for``), the catalogs, a clock and a timer. Every call that comes back about a reopen carries the
trial's id; one about a trial that has ended, or been replaced, changes nothing.
"""
from __future__ import annotations

import itertools
import threading
import time
from collections.abc import Callable, Mapping
from typing import Any

from usage_monitor import i18n
from usage_monitor.log import get_logger

log = get_logger(__name__)

COUNTDOWN_S = 15        # the keep-or-revert countdown (#115: "15 second timer")
SHOW_LIMIT_S = 45.0     # how long a reopened page may take to show the prompt before the monitor reverts
TRIAL_KEY = "_language_trial"

# What SHOW_LIMIT_S must outlast, at worst, before the reopened page can say its prompt is seen: ui/dashboard.py's
# REOPEN_WAIT_S (3 s: the new process starts then, whether the old window's notice came or not), the new process's start,
# the guard's LOAD_TIMEOUT_S (20 s), then the longer of two ends: the theme's opening, for a page that loads just in time,
# or the fallback window's close, for one that never loads (it is sent to the browser; its bounds saved, then its notice,
# dashboard.py's 3 s and 2 s timeouts, before the trial goes back and the dashboard opens again). A page hidden all that
# time, or one that never answers, is reverted by the limit.

REOPENING = "reopening"     # the old window is closing; the new one starts at its notice
SHOWING = "showing"         # waiting for the page to say the prompt can be seen (again, after it was hidden)
COUNTING = "counting"       # the prompt is seen: the countdown runs
REVERTING = "reverting"     # gone back; the window that showed the trial is closing, and its page must not reload
OPEN = (REOPENING, SHOWING, COUNTING)
ACTIONS = ("shown", "hidden", "keep", "revert")
# The prompt's words in the previous language, which the page has no catalog for (it loads one catalog: its own).
WORDS = ("language.trial.title", "language.trial.body", "language.trial.keep", "language.trial.revert",
         "settings.language.system")


def choice(settings: Any) -> Any:
    """The language setting the app shows: the trial's choice while a trial is open, else the stored ``language``."""
    record = settings.get(TRIAL_KEY)
    if isinstance(record, Mapping) and "chosen" in record:
        return record["chosen"]
    return settings.get("language", "system")


def timer(delay: float, fn: Callable[[], Any]) -> Callable[[], Any]:
    """The trial's default timer: ``fn`` after ``delay`` seconds on a daemon thread. Returns its cancel."""
    thread = threading.Timer(delay, fn)
    thread.daemon = True
    thread.name = "language-trial"
    thread.start()
    return thread.cancel


def same_display(one: i18n.Locale | None, other: i18n.Locale | None) -> bool:
    """Whether two locales show the same: language, format and clock. Unknown (None) is never the same."""
    return (one is not None and other is not None
            and (one.language, one.format, one.clock) == (other.language, other.format, other.clock))


class LanguageTrial:
    """The trial of one language change at a time. Thread-safe: the server's threads, the app's and the timers call in.

    ``locale_for(value)`` is the locale a ``language`` value would give now (None when it cannot tell: then no trial
    starts). ``reopen(trial_id)`` asks the app to close the dashboard window and open it again in the locale of the
    moment; True when a window is being reopened, False when there is none (a page in a browser reloads in place).
    ``schedule(delay, fn)`` starts a timer and returns its cancel; it must return before it ever calls ``fn``.
    ``catalogs(language)`` gives the previous language's words (default: i18n.app_catalog, read at call time).

    Two locks: ``_serial`` makes each change of the trial whole (it may call out: the settings, ``reopen``); ``_lock``
    guards the fields that ``view`` reads, and is never held while anything outside is called, so a page's poll never
    waits for a reopen.
    """

    def __init__(self, settings: Any, *, locale_for: Callable[[Any], i18n.Locale | None],
                 reopen: Callable[[int], Any] | None = None, clock: Callable[[], float] = time.monotonic,
                 schedule: Callable[[float, Callable[[], Any]], Callable[[], Any]] | None = None,
                 catalogs: Callable[[str], i18n.Catalog] | None = None) -> None:
        self._settings = settings
        self._locale_for = locale_for
        self._reopen = reopen
        self._clock = clock
        self._schedule = schedule or timer
        self._catalogs = catalogs or (lambda language: i18n.app_catalog(language))
        self._serial = threading.RLock()
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self._trial: dict[str, Any] | None = None   # {"id", "previous", "chosen"}: the open trial, or the reverting one
        self._phase: str | None = None
        self._due: float | None = None              # clock() when what is armed fires
        self._left: float | None = None             # seconds of the countdown left when the page was hidden
        self._armed: object | None = None
        self._cancel: Callable[[], Any] | None = None
        self._closed = False

    # ── From the server ──

    def offer(self, value: Any) -> bool:
        """``language`` from Settings' Apply. True: the trial took it, and ``language`` is not written now (Keep writes
        it). False: no trial is open and nothing on screen changes, or the locale cannot tell: it is saved as before.

        With a trial open: the previous choice, or one that shows what it showed, goes back (one that is not the
        previous choice itself is saved as it goes); one that shows what the trial shows becomes the trial's choice and
        the countdown goes on; any other starts the trial again, from the same previous choice."""
        with self._serial:
            with self._lock:
                record = dict(self._trial) if self._trial is not None and self._phase in OPEN else None
            wanted = self._locale(value)
            if record is None:
                kept = self._settings.get("language", "system")
                before = self._locale(kept)
                if wanted is None or before is None or same_display(wanted, before):
                    return False
                self._begin(kept, value)
                return True
            if value == record["chosen"]:
                return True
            if value == record["previous"] or same_display(wanted, self._locale(record["previous"])):
                self._go_back(record["id"], OPEN, f"the language went back to {value!r}",
                              save=None if value == record["previous"] else value)
                return True
            if same_display(wanted, self._locale(record["chosen"])):
                with self._lock:
                    if self._trial is not None and self._trial["id"] == record["id"]:
                        self._trial = {**self._trial, "chosen": value}
                self._settings.set(TRIAL_KEY, {**record, "chosen": value})
                return True
            self._begin(record["previous"], value)
            return True

    def view(self) -> dict[str, Any] | None:
        """The trial as /api/state carries it (None with no trial): its id and phase, the countdown (``countdown_s``,
        and ``remaining_ms`` while counting), the choice with its locale, and the previous choice with its language,
        its locale and the prompt's words in it (each ``{text, lang}``; ``lang`` is "en" where the catalog fell back)."""
        with self._lock:
            if self._trial is None:
                return None
            record, phase = dict(self._trial), self._phase
            remaining = (max(0, round((self._due - self._clock()) * 1000))
                         if phase == COUNTING and self._due is not None else None)
        chosen, previous = self._locale(record["chosen"]), self._locale(record["previous"])
        language = previous.language if previous is not None else i18n.DEFAULT
        view: dict[str, Any] = {
            "id": record["id"],
            "phase": phase,
            "countdown_s": COUNTDOWN_S,
            "chosen": {"setting": record["chosen"], "locale": chosen.as_json() if chosen is not None else None},
            "previous": {"setting": record["previous"], "language": language,
                         "locale": previous.as_json() if previous is not None else None, "words": self._words(language)},
        }
        if remaining is not None:
            view["remaining_ms"] = remaining
        return view

    def answer(self, body: Any) -> dict[str, Any]:
        """The page's answer (POST /api/language/trial): ``{"id": <int>, "action": "shown"|"hidden"|"keep"|"revert"}``.
        ``{"ok": <whether it changed the trial>, "trial": <the view after it>}``; a stale id, an action the trial's
        phase does not take, or a body that is not that object changes nothing."""
        ok = False
        if (isinstance(body, dict) and set(body) == {"id", "action"} and isinstance(body["id"], int)
                and not isinstance(body["id"], bool) and body["action"] in ACTIONS):
            act = {"shown": self.shown, "hidden": self.hidden, "keep": self.keep, "revert": self.revert}[body["action"]]
            ok = act(body["id"])
        return {"ok": ok, "trial": self.view()}

    def close(self) -> None:
        """The server stops: the timers go. Nothing is reverted (the trial's choice goes with the process's memory)."""
        with self._lock:
            self._closed = True
            self._disarm()

    # ── From the page ──

    def shown(self, trial_id: int) -> bool:
        """The page's prompt can be seen: the countdown runs, from where it stopped if the page was hidden."""
        with self._lock:
            if not self._current(trial_id, SHOWING):
                return False
            self._phase = COUNTING
            if self._left is not None:      # the page was hidden while it counted: the count goes on from there
                self._arm(self._left, self._expired)
                self._left = None
                return True
            self._arm(COUNTDOWN_S, self._expired)
        log.info("language trial %d: the prompt is shown; %d s to keep it", trial_id, COUNTDOWN_S)
        return True

    def hidden(self, trial_id: int) -> bool:
        """The page went hidden (minimized, or covered where WebView2 says so): the countdown waits for it, and the show
        limit runs instead, so a prompt that is not seen again still goes back."""
        with self._lock:
            if not self._current(trial_id, COUNTING):
                return False
            self._left = max(0.0, (self._due if self._due is not None else self._clock()) - self._clock())
            self._phase = SHOWING
            self._arm(SHOW_LIMIT_S, self._unseen)
        return True

    def keep(self, trial_id: int) -> bool:
        """Keep: the choice is saved, ``language`` and the trial's end in one change. Nothing is reopened."""
        with self._serial:
            with self._lock:
                if not self._current(trial_id, SHOWING, COUNTING):
                    return False
                chosen = self._trial["chosen"]
                self._end()
            self._settings.update({"language": chosen, TRIAL_KEY: None})
        log.info("language trial %d: kept %r", trial_id, chosen)
        return True

    def revert(self, trial_id: int) -> bool:
        """Revert (the button, or Esc): back to the previous choice, and the window opens again in it."""
        return self._go_back(trial_id, (SHOWING, COUNTING), "reverted from the prompt")

    # ── From the app (the reopen's own calls carry the trial's id) ──

    def window_up(self, trial_id: int) -> bool:
        """The reopen's new dashboard process started (the old window, and its page, are gone): the trial waits for the
        prompt; after a revert, the reverting trial is over."""
        with self._lock:
            if self._current(trial_id, REOPENING):
                self._phase = SHOWING
                return True
            if self._current(trial_id, REVERTING):
                self._end()
                return True
        return False

    def window_failed(self, trial_id: int | None = None) -> bool:
        """A reopened window failed: with an id, the reopen's process could not start; without one, the current window's
        page never loaded (the guard sent it to the browser). The trial goes back, with no reopen of its own: True means
        the app opens the dashboard again, in the kept language, the usual way (which has its own browser fallback)."""
        with self._serial:
            with self._lock:
                if trial_id is None:
                    trial_id = self._trial["id"] if self._trial is not None and self._phase in (SHOWING, COUNTING) else None
                if trial_id is not None and self._current(trial_id, REVERTING):
                    self._end()
                    return True
            if trial_id is None:
                return False
            return self._go_back(trial_id, OPEN, "the reopened window failed", reopen=False)

    def window_closed(self) -> bool:
        """The current dashboard window was closed by its user while it showed the trial: back to the previous choice,
        with no reopen. (The reopen's own close never comes here: the launcher knows it.)"""
        with self._serial:
            with self._lock:
                trial_id = self._trial["id"] if self._trial is not None and self._phase in (SHOWING, COUNTING) else None
            if trial_id is None:
                return False
            return self._go_back(trial_id, (SHOWING, COUNTING), "the window was closed", reopen=False)

    # ── For the dev server ──

    def demo(self, previous: str) -> int:
        """A trial from ``previous`` to System default, the language the dev server shows, waiting for its prompt at once
        (the dev server's --language-trial): nothing is reopened and no show limit runs, so a page in a browser shows the
        prompt for as long as it is looked at. Keep saves System default; Revert ends it."""
        with self._serial:
            with self._lock:
                record = {"id": next(self._ids), "previous": previous, "chosen": "system"}
                self._trial, self._phase, self._left = record, SHOWING, None
                self._disarm()
            self._settings.set(TRIAL_KEY, dict(record))
        return record["id"]

    # ── Inside ──

    def _begin(self, previous: Any, chosen: Any) -> None:
        """A new trial (or a new start of one): its record and phase first, so a poll never sees its locale without a
        phase that holds the page; then the key, which the whole app follows; then the reopen. ``_serial`` is held."""
        with self._lock:
            record = {"id": next(self._ids), "previous": previous, "chosen": chosen}
            self._trial, self._phase, self._left = record, REOPENING, None
            self._arm(SHOW_LIMIT_S, self._unseen)
        self._settings.set(TRIAL_KEY, dict(record))
        log.info("language trial %d: trying %r (%r stays saved until Keep)", record["id"], chosen, previous)
        reopened = self._call_reopen(record["id"])
        with self._lock:
            if not reopened and self._current(record["id"], REOPENING):
                self._phase = SHOWING             # no window to reopen: a page in a browser reloads in place

    def _go_back(self, trial_id: int, phases: tuple[str, ...], reason: str, *, save: Any = None,
                 reopen: bool = True) -> bool:
        """Back to the previous choice (and ``save`` stored, when given): the phase first, then the key, then the reopen.
        A reverting trial stays in view until the reopen's window is up, so the closing window's page does not reload."""
        with self._serial:
            with self._lock:
                if not self._current(trial_id, *phases):
                    return False
                previous = self._trial["previous"]
                if reopen:
                    self._phase, self._left = REVERTING, None
                    self._disarm()
                else:
                    self._end()
            self._settings.update({TRIAL_KEY: None} if save is None else {"language": save, TRIAL_KEY: None})
            log.info("language trial %d: back to %r (%s)", trial_id, previous if save is None else save, reason)
            if not reopen:
                return True
            reopened = self._call_reopen(trial_id)
            with self._lock:
                if self._current(trial_id, REVERTING):
                    if reopened:
                        self._arm(SHOW_LIMIT_S, self._settled)
                    else:
                        self._end()           # no window to reopen: a page in a browser reloads in place
            return True

    def _expired(self, trial_id: int) -> None:
        self._go_back(trial_id, (COUNTING,), "the countdown ended")

    def _unseen(self, trial_id: int) -> None:
        self._go_back(trial_id, (REOPENING, SHOWING), f"the prompt was not seen within {SHOW_LIMIT_S:g} s")

    def _settled(self, trial_id: int) -> None:
        """The reverting trial's reopen never said its window is up: the view ends anyway."""
        with self._lock:
            if self._current(trial_id, REVERTING):
                self._end()

    def _call_reopen(self, trial_id: int) -> bool:
        if self._reopen is None:
            return False
        try:
            return bool(self._reopen(trial_id))
        except Exception:   # the app's code: a failure is a window not reopened, never a failed request
            log.exception("language trial %d: the dashboard could not be reopened", trial_id)
            return False

    def _locale(self, value: Any) -> i18n.Locale | None:
        try:
            return self._locale_for(value)
        except Exception:   # the locale source is outside code: not knowing means no trial
            log.exception("the locale of a language setting could not be read")
            return None

    def _words(self, language: str) -> dict[str, dict[str, Any]]:
        try:
            catalog = self._catalogs(language)
        except Exception:   # the prompt then shows its chosen half only
            log.exception("the %s catalog could not be read for the language prompt", language)
            return {}
        words = {}
        for key in WORDS:
            found = catalog.lookup(key)
            if found is not None:
                text = dict(found.value) if isinstance(found.value, dict) else found.value
                words[key] = {"text": text, "lang": found.language}
        return words

    def _current(self, trial_id: Any, *phases: str) -> bool:
        """Whether ``trial_id`` is the trial in view and in one of ``phases``. ``_lock`` is held."""
        return self._trial is not None and self._trial["id"] == trial_id and self._phase in phases

    def _end(self) -> None:
        """No trial in view. ``_lock`` is held."""
        self._trial = self._phase = self._left = None
        self._disarm()

    def _arm(self, delay: float, fn: Callable[[int], Any]) -> None:
        """``fn(trial id)`` after ``delay`` seconds, in place of whatever was armed. ``_lock`` is held."""
        self._disarm()
        if self._closed or self._trial is None:
            return
        token, trial_id = object(), self._trial["id"]
        self._armed, self._due = token, self._clock() + delay
        self._cancel = self._schedule(delay, lambda: self._fire(token, fn, trial_id))

    def _disarm(self) -> None:
        """``_lock`` is held."""
        cancel, self._cancel, self._armed, self._due = self._cancel, None, None, None
        if cancel is not None:
            cancel()

    def _fire(self, token: object, fn: Callable[[int], Any], trial_id: int) -> None:
        with self._lock:
            if token is not self._armed:      # cancelled, or something else armed since
                return
            self._armed = self._cancel = None
        try:
            fn(trial_id)
        except Exception:   # a timer's thread: nothing may escape into it
            log.exception("language trial %d: its timer failed", trial_id)

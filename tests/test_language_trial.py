"""The language trial (#115, usage_monitor/language_trial.py): a language change that changes what is shown is tried
before it is kept.

The trial runs here on real settings in a temporary folder, the locale source reading a made-up Windows, a clock the tests
move and timers they fire by hand (each as its thread would). The last test runs the real ApiServer on 127.0.0.1.
"""
from __future__ import annotations

import ast
import http.client
import json
import re
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from usage_monitor import i18n, language_trial
from usage_monitor.language_trial import COUNTDOWN_S, SHOW_LIMIT_S, TRIAL_KEY, LanguageTrial
from usage_monitor.settings import Settings
from usage_monitor.ui import dashboard
from usage_monitor.ui import server as server_mod

REPO = Path(__file__).resolve().parent.parent
OFFERED = ("en", "fr", "es")


class Windows:
    """What a made-up Windows says: one display language, its regional format and short time."""

    def __init__(self, tag: str, short_time: str) -> None:
        self.tag, self.time = tag, short_time

    def display_languages(self) -> list[str]:
        return [self.tag]

    def regional_format(self) -> str:
        return self.tag

    def short_time(self) -> str:
        return self.time


ENGLISH_WINDOWS = Windows("en-US", "h:mm tt")       # System shows English
FRENCH_WINDOWS = Windows("fr-FR", "HH:mm")          # System shows French


class Timers:
    """The trial's ``schedule``: each timer it arms is kept, and fired by hand."""

    def __init__(self) -> None:
        self.armed: list[dict[str, Any]] = []

    def __call__(self, delay: float, fn: Callable[[], Any]) -> Callable[[], None]:
        entry = {"delay": delay, "fn": fn, "live": True}
        self.armed.append(entry)
        return lambda: entry.update(live=False)

    def live(self) -> list[float]:
        return [entry["delay"] for entry in self.armed if entry["live"]]

    def fire(self) -> None:
        """The one live timer runs out."""
        (entry,) = [entry for entry in self.armed if entry["live"]]
        entry["live"] = False
        entry["fn"]()


class Recorded:
    """Settings, with each write the trial makes kept in ``writes`` (one entry a set or an update)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.writes: list[dict[str, Any]] = []

    def get(self, key: str, default: Any = None) -> Any:
        return self.settings.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.writes.append({key: value})
        self.settings.set(key, value)

    def update(self, values: dict[str, Any]) -> None:
        self.writes.append(dict(values))
        self.settings.update(values)


class Rig:
    """A trial on ``settings`` and a made-up Windows; ``reopens`` is what the app's reopen answers."""

    def __init__(self, settings: Any, windows: Windows, *, reopens: bool = True,
                 catalogs: Callable[[str], i18n.Catalog] | None = None) -> None:
        self.settings = settings
        self.now = [100.0]
        self.timers = Timers()
        self.reopens = reopens
        self.reopened: list[int] = []
        self.at_reopen: list[tuple[Any, str | None]] = []       # (the app's choice, the phase) when each reopen was asked
        self.source = i18n.LocaleSource(lambda: language_trial.choice(settings), windows=windows, env={}, offered=OFFERED)
        self.trial = LanguageTrial(settings, locale_for=self.source.for_setting, reopen=self.reopen,
                                   clock=lambda: self.now[0], schedule=self.timers, catalogs=catalogs)

    def reopen(self, trial_id: int) -> bool:
        self.reopened.append(trial_id)
        self.at_reopen.append((language_trial.choice(self.settings), self.phase()))
        return self.reopens

    def phase(self) -> str | None:
        view = self.trial.view()
        return None if view is None else view["phase"]

    def shows(self) -> str:
        """The language the app shows now."""
        return self.source().language

    def start(self, value: str) -> int:
        """Apply ``value``, which starts a trial; its id."""
        assert self.trial.offer(value) is True
        return self.trial.view()["id"]

    def seen(self, value: str) -> int:
        """Apply ``value``, the reopened window up and its prompt seen: the countdown runs. The trial's id."""
        trial_id = self.start(value)
        if self.phase() == "reopening":
            assert self.trial.window_up(trial_id)
        assert self.trial.shown(trial_id)
        return trial_id


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def settings(folder: Path) -> Iterator[Settings]:
    store = Settings(folder / "settings.json", save_delay_s=0.0)
    yield store
    store.close()


@pytest.fixture
def other_settings(folder: Path) -> Iterator[Settings]:
    store = Settings(folder / "other.json", save_delay_s=0.0)
    yield store
    store.close()


def test_a_trial_is_held_in_memory_and_never_saved(settings: Settings, folder: Path) -> None:
    """The choice under trial is a runtime key the locale reads first: the whole app follows it, the file never holds it,
    and a fresh start (a restart, a crash, an End task) reads the kept language."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    rig.start("fr")
    assert language_trial.choice(settings) == "fr" and rig.shows() == "fr" and settings.get("language") == "system"
    settings.save_now()
    stored = json.loads((folder / "settings.json").read_text(encoding="utf-8"))
    assert stored["language"] == "system" and not [key for key in stored if "trial" in key], stored
    fresh = Settings(folder / "settings.json", save_delay_s=0.0)
    try:
        assert fresh.get(TRIAL_KEY) is None and language_trial.choice(fresh) == "system"
    finally:
        fresh.close()


def test_a_choice_that_changes_nothing_shown_is_saved_quietly(settings: Settings) -> None:
    """#115's question 1, decided: System that resolves to the language already shown (or the language System already
    shows) changes nothing on screen, so it is saved at once as before: no trial, no reopen, no prompt. A source that
    cannot say what a value shows starts none either."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    for value in ("en", "system"):
        assert rig.trial.offer(value) is False, value
        settings.set("language", value)                         # what the server does then
    assert rig.reopened == [] and rig.trial.view() is None and rig.timers.armed == [] and settings.get(TRIAL_KEY) is None
    blind = LanguageTrial(settings, locale_for=lambda value: None, reopen=rig.reopen, schedule=rig.timers)
    assert blind.offer("fr") is False and blind.view() is None and rig.reopened == []


def test_system_is_a_change_like_any_other(settings: Settings, other_settings: Settings) -> None:
    """System default that changes the language shown is tried like any choice, on a French Windows from English and on
    an English one from French."""
    settings.set("language", "en")
    french = Rig(settings, FRENCH_WINDOWS)
    assert french.shows() == "en" and french.trial.offer("system") is True
    view = french.trial.view()
    assert view["chosen"]["setting"] == "system" and view["chosen"]["locale"]["language"] == "fr" and french.shows() == "fr"
    other_settings.set("language", "fr")
    english = Rig(other_settings, ENGLISH_WINDOWS)
    assert english.shows() == "fr" and english.trial.offer("system") is True and english.shows() == "en"


def test_the_countdown_starts_when_the_prompt_shows(settings: Settings) -> None:
    """Apply arms only the show limit; the 15 s start when the page says its prompt can be seen, not before (the reopen
    and the opening would eat them)."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.start("fr")
    assert rig.reopened == [trial_id] and rig.phase() == "reopening" and rig.timers.live() == [SHOW_LIMIT_S]
    assert rig.trial.shown(trial_id) is False                   # the old window is still closing
    assert rig.trial.window_up(trial_id) is True and rig.phase() == "showing"
    rig.now[0] += 30                                            # the new process, its page and the opening
    assert "remaining_ms" not in rig.trial.view() and rig.timers.live() == [SHOW_LIMIT_S]
    assert rig.trial.shown(trial_id) is True
    view = rig.trial.view()
    assert view["phase"] == "counting" and view["remaining_ms"] == COUNTDOWN_S * 1000 and rig.timers.live() == [COUNTDOWN_S]
    assert rig.trial.shown(trial_id) is False                   # once


def test_the_monitor_reverts_when_the_countdown_ends(settings: Settings) -> None:
    """The countdown runs in the monitor: at its end the previous choice is back and the window is reopened in it."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.seen("fr")
    assert rig.timers.live() == [COUNTDOWN_S]
    rig.now[0] += COUNTDOWN_S - 0.1
    assert rig.trial.view()["remaining_ms"] == 100 and rig.shows() == "fr"
    rig.timers.fire()
    assert language_trial.choice(settings) == "system" and settings.get("language") == "system" and rig.shows() == "en"
    assert rig.reopened == [trial_id, trial_id] and rig.phase() == "reverting"


def test_keep_saves_the_language_in_one_change_and_reopens_nothing(settings: Settings) -> None:
    """Keep writes ``language`` and ends the trial in one settings change, so nothing ever sees the language saved with the
    trial still open or the trial gone with the language not yet saved. Keep may come before the page said its prompt
    was seen (the page waits for the focus grant first)."""
    recorded = Recorded(settings)
    rig = Rig(recorded, ENGLISH_WINDOWS)
    trial_id = rig.seen("fr")
    del recorded.writes[:]
    assert rig.trial.keep(trial_id) is True
    assert recorded.writes == [{"language": "fr", TRIAL_KEY: None}]
    assert rig.reopened == [trial_id] and rig.trial.view() is None and rig.timers.live() == []
    assert settings.get("language") == "fr" and rig.shows() == "fr"
    assert rig.trial.keep(trial_id) is False and rig.trial.revert(trial_id) is False and len(recorded.writes) == 1
    early = rig.start("es")
    assert rig.trial.window_up(early) and rig.trial.keep(early) is True and settings.get("language") == "es"


def test_revert_restores_the_previous_choice_and_reopens_once(settings: Settings) -> None:
    """Revert (the button or Esc): the previous choice is back and the window is reopened in it, once. Until the reopen's
    window is up the trial stays in view as ``reverting``, so the closing window's page never reloads."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.seen("fr")
    assert rig.trial.revert(trial_id) is True
    assert rig.reopened == [trial_id, trial_id] and rig.at_reopen[-1] == ("system", "reverting")
    assert settings.get("language") == "system" and settings.get(TRIAL_KEY) is None and rig.shows() == "en"
    view = rig.trial.view()
    assert view["phase"] == "reverting" and view["id"] == trial_id and "remaining_ms" not in view
    assert rig.trial.revert(trial_id) is False and rig.trial.keep(trial_id) is False and len(rig.reopened) == 2
    assert rig.trial.window_up(trial_id) is True and rig.trial.view() is None and rig.timers.live() == []


def test_closing_the_window_reverts_without_reopening(settings: Settings) -> None:
    """The user closed the window that shows the trial (waiting for its prompt, or counting): back to the previous choice,
    no reopen. While the old window is closing for the reopen, a close is the reopen's own and changes nothing."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.start("fr")
    assert rig.trial.window_closed() is False and rig.phase() == "reopening"
    assert rig.trial.window_up(first) and rig.trial.window_closed() is True
    assert rig.trial.view() is None and rig.reopened == [first] and settings.get("language") == "system"
    assert rig.shows() == "en" and rig.timers.live() == []
    second = rig.seen("fr")
    assert rig.trial.window_closed() is True and rig.trial.view() is None and rig.reopened == [first, second]
    assert rig.shows() == "en" and rig.timers.live() == [] and rig.trial.window_closed() is False


def test_a_page_that_never_shows_the_prompt_reverts(settings: Settings) -> None:
    """A reopened page that never says its prompt is seen within SHOW_LIMIT_S is reverted (and the window reopened), as is
    a prompt hidden and never seen again."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.start("fr")
    rig.now[0] += SHOW_LIMIT_S
    rig.timers.fire()
    assert rig.phase() == "reverting" and rig.reopened == [first, first] and rig.shows() == "en"
    assert rig.trial.window_up(first) and rig.trial.view() is None
    second = rig.seen("fr")
    assert rig.trial.hidden(second) is True and rig.timers.live() == [SHOW_LIMIT_S]
    rig.timers.fire()
    assert rig.phase() == "reverting" and rig.reopened == [first, first, second, second] and rig.shows() == "en"


def test_a_stale_or_bad_answer_changes_nothing(settings: Settings) -> None:
    """The route's answers: an old id, an action the phase does not take, or a body that is not exactly {id, action}
    changes nothing and says so; a good one moves the trial."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.start("fr")
    assert rig.trial.window_up(trial_id)
    before = rig.trial.view()
    bad = [{"id": trial_id + 1, "action": "shown"}, {"id": trial_id, "action": "explode"}, {"id": trial_id, "action": "hidden"},
           {"id": str(trial_id), "action": "shown"}, {"id": True, "action": "shown"}, {"id": float(trial_id), "action": "shown"},
           {"id": trial_id, "action": "shown", "more": 1}, {"id": trial_id}, [trial_id, "shown"], None, "shown", trial_id]
    for body in bad:
        assert rig.trial.answer(body) == {"ok": False, "trial": before}, body
    counting = rig.trial.answer({"id": trial_id, "action": "shown"})
    assert counting["ok"] is True and counting["trial"]["phase"] == "counting" and counting["trial"]["id"] == trial_id
    newer = rig.start("es")
    assert rig.trial.answer({"id": trial_id, "action": "keep"}) == {"ok": False, "trial": rig.trial.view()}
    assert settings.get("language") == "system" and rig.trial.view()["id"] == newer


def test_a_second_change_keeps_the_first_previous(settings: Settings, other_settings: Settings) -> None:
    """Apply during a trial: another language starts it again from the same previous choice; the previous choice (or one
    that shows the same, then saved) ends it; one that shows what the trial shows becomes its choice and the countdown
    goes on."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.start("fr")
    assert rig.trial.offer("es") is True
    second = rig.trial.view()
    assert second["id"] != first and second["previous"]["setting"] == "system" and second["chosen"]["setting"] == "es"
    assert rig.reopened == [first, second["id"]] and rig.shows() == "es"
    assert rig.trial.offer("es") is True and len(rig.reopened) == 2                    # the same choice: nothing
    assert rig.trial.offer("system") is True and rig.phase() == "reverting" and rig.shows() == "en"
    assert settings.get("language") == "system" and rig.reopened[-1] == second["id"]
    assert rig.trial.window_up(second["id"])
    third = rig.start("fr")
    assert rig.trial.offer("en") is True and rig.phase() == "reverting"               # shows what System showed
    assert settings.get("language") == "en" and rig.shows() == "en" and rig.reopened[-1] == third
    other_settings.set("language", "en")
    french = Rig(other_settings, FRENCH_WINDOWS)
    trial_id = french.seen("fr")
    french.now[0] += 5
    assert french.trial.offer("system") is True                                        # System shows French here too
    view = french.trial.view()
    assert view["id"] == trial_id and view["chosen"]["setting"] == "system" and view["remaining_ms"] == 10000
    assert french.reopened == [trial_id] and french.timers.live() == [COUNTDOWN_S]
    assert french.trial.keep(trial_id) and other_settings.get("language") == "system" and french.shows() == "fr"


FRENCH_WORDS = {                                                 # test words, never fr.json's
    "language.trial.title": "Langue test : la garder ?",
    "language.trial.body": {"one": "Retour test à {language} dans {count} seconde.",
                            "other": "Retour test à {language} dans {count} secondes."},
    "language.trial.keep": "Garder test",
    "settings.language.system": "Système test ({language})",
}


def test_the_view_carries_the_previous_languages_words(settings: Settings, other_settings: Settings,
                                                        folder: Path) -> None:
    """The page has one catalog (its own), so the trial sends the prompt's words in the previous language, each with the
    language it is in ("en" where that catalog fell back), the plural forms whole; with the choice's and the previous
    choice's locales. The countdown's length comes with it, and the time left only while it runs. The shipped catalogs
    give fr.json's own words where it has them (#104's a0: whichever it has), and a catalog with none of them English's."""
    english = i18n.load_catalog("en")
    french = i18n.Catalog("fr", FRENCH_WORDS, english.english())
    settings.set("language", "fr")
    rig = Rig(settings, ENGLISH_WINDOWS, catalogs=lambda language: french if language == "fr" else i18n.load_catalog(language))
    rig.start("en")
    view = rig.trial.view()
    assert view["countdown_s"] == COUNTDOWN_S and "remaining_ms" not in view and json.loads(json.dumps(view)) == view
    assert view["chosen"] == {"setting": "en", "locale": rig.source.for_setting("en").as_json()}
    previous = view["previous"]
    assert previous["setting"] == "fr" and previous["language"] == "fr"
    assert previous["locale"] == rig.source.for_setting("fr").as_json() and previous["locale"]["format"] == "fr-FR"
    assert previous["words"] == {key: {"text": FRENCH_WORDS[key], "lang": "fr"} for key in FRENCH_WORDS} | {
        "language.trial.revert": {"text": english.lookup("language.trial.revert").value, "lang": "en"}}
    other_settings.set("language", "fr")
    shipped = Rig(other_settings, ENGLISH_WINDOWS)                # the shipped catalogs
    shipped.start("en")
    words = shipped.trial.view()["previous"]["words"]
    fr = i18n.load_catalog("fr")
    assert words == {key: {"text": fr.lookup(key).value, "lang": fr.lookup(key).language} for key in language_trial.WORDS}
    third = Settings(folder / "third.json", save_delay_s=0.0)
    try:
        third.set("language", "fr")
        empty = Rig(third, ENGLISH_WINDOWS, catalogs=lambda language: i18n.Catalog("fr", {}, english.english())
                    if language == "fr" else i18n.load_catalog(language))   # a catalog with none of them: English's
        empty.start("en")
        words = empty.trial.view()["previous"]["words"]
    finally:
        third.close()
    assert words == {key: {"text": english.lookup(key).value, "lang": "en"} for key in language_trial.WORDS}
    assert words["language.trial.body"]["text"] == {"one": "Going back to {language} in {count} second.",
                                                     "other": "Going back to {language} in {count} seconds."}


def test_one_countdown_constant() -> None:
    """The countdown is COUNTDOWN_S, 15 s (#115), written once. SHOW_LIMIT_S outlasts what a reopen may take before its
    page can say the prompt is seen: REOPEN_WAIT_S (the launcher starts the new process then, notice or not), the guard's
    LOAD_TIMEOUT_S, and the longer of the opening and the fallback window's close (a page that has not loaded by then goes
    to the browser: its bounds saved, then its notice, dashboard.py's two timeouts, before the trial goes back), with 10 s
    for the new process's start and the opening; and a page that never answers is reverted within a minute."""
    assert COUNTDOWN_S == 15 and type(COUNTDOWN_S) is int
    source = (REPO / "usage_monitor" / "ui" / "dashboard.py").read_text(encoding="utf-8")
    close = sum(float(re.search(r"def " + name + r"\(.*?timeout=([\d.]+)\)", source, re.S).group(1))
                for name in ("_save_bounds", "_notify_closed"))              # the fallback window's close
    assert close == 5.0
    assert dashboard.REOPEN_WAIT_S + dashboard.LOAD_TIMEOUT_S + close + 10 <= SHOW_LIMIT_S <= 60
    module = ast.parse((REPO / "usage_monitor" / "language_trial.py").read_text(encoding="utf-8"))
    fifteens = [node.lineno for node in ast.walk(module) if isinstance(node, ast.Constant) and node.value == 15]
    assert len(fifteens) == 1, fifteens


def test_a_hidden_prompt_stops_the_countdown_until_it_is_seen_again(settings: Settings) -> None:
    """A page that goes hidden (minimized, or covered where WebView2 says so) pauses the count: the show limit runs
    instead, and the next ``shown`` goes on from what was left."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.seen("fr")
    rig.now[0] += 5
    assert rig.trial.hidden(trial_id) is True
    view = rig.trial.view()
    assert view["phase"] == "showing" and "remaining_ms" not in view and rig.timers.live() == [SHOW_LIMIT_S]
    rig.now[0] += 40
    assert rig.trial.hidden(trial_id) is False and rig.shows() == "fr"                  # already waiting
    assert rig.trial.shown(trial_id) is True
    assert rig.trial.view()["remaining_ms"] == (COUNTDOWN_S - 5) * 1000 and rig.timers.live() == [COUNTDOWN_S - 5]
    rig.timers.fire()
    assert rig.phase() == "reverting" and rig.shows() == "en"


def test_a_reverted_trial_holds_its_window_until_the_reopen_is_up(settings: Settings, other_settings: Settings) -> None:
    """After a revert the trial stays in view, ``reverting``, so the page of the window being closed does not reload in the
    old language; the reopen's window up (or its failure, or the show limit) ends it. With no window to reopen (a page in
    a browser), it ends at once and that page reloads in place."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.seen("fr")
    assert rig.trial.revert(first)
    view = rig.trial.view()
    assert (view["id"], view["phase"], view["previous"]["setting"]) == (first, "reverting", "system")
    assert rig.trial.window_closed() is False and rig.trial.window_failed() is False and rig.phase() == "reverting"
    assert rig.timers.live() == [SHOW_LIMIT_S]
    rig.timers.fire()                                           # the reopen never said its window is up
    assert rig.trial.view() is None and rig.reopened == [first, first]
    second = rig.seen("fr")
    assert rig.trial.revert(second) and rig.trial.window_failed(second) is True and rig.trial.view() is None
    browser = Rig(other_settings, ENGLISH_WINDOWS, reopens=False)
    third = browser.seen("fr")
    assert browser.trial.revert(third) and browser.trial.view() is None and browser.reopened == [third, third]
    assert browser.timers.live() == [] and browser.shows() == "en"


def test_a_callback_about_another_trial_changes_nothing(settings: Settings) -> None:
    """Every reopen's callback names its trial: one about a trial that was replaced, or has ended, moves no other."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.start("fr")
    assert rig.trial.offer("es") is True
    second = rig.trial.view()["id"]
    assert second != first
    assert rig.trial.window_up(first) is False and rig.trial.window_failed(first) is False and rig.phase() == "reopening"
    assert rig.trial.window_up(second) is True and rig.trial.revert(second) and rig.phase() == "reverting"
    third = rig.start("fr")
    assert rig.trial.window_up(second) is False and rig.trial.window_failed(second) is False
    assert (rig.trial.view()["id"], rig.phase()) == (third, "reopening") and rig.shows() == "fr"


def test_a_reopened_window_that_fails_goes_back_and_asks_for_the_dashboard(settings: Settings) -> None:
    """A reopen whose process cannot start (its id), or whose page never loads (the guard's fallback close: no id), goes
    back with no reopen of its own and answers True: the app then opens the dashboard again the usual way, so there is
    always a dashboard. With nothing to fail it answers False."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    first = rig.start("fr")
    assert rig.trial.window_failed(first) is True
    assert rig.trial.view() is None and rig.reopened == [first] and rig.shows() == "en" and rig.timers.live() == []
    second = rig.start("fr")
    assert rig.trial.window_up(second) and rig.trial.window_failed() is True
    assert rig.trial.view() is None and rig.reopened == [first, second] and settings.get("language") == "system"
    third = rig.seen("fr")
    assert rig.trial.window_failed() is True and rig.trial.view() is None and rig.reopened == [first, second, third]
    assert rig.trial.window_failed() is False and rig.trial.window_failed(third) is False


def test_a_trial_is_in_view_before_its_choice_is(settings: Settings) -> None:
    """A page that polls between two steps never sees the new locale with no phase to hold it: the trial and its phase
    are in view before the key goes in, and ``reverting`` before it goes out; the reopen is asked last."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    heard: list[tuple[Any, str | None]] = []
    settings.on_change(lambda key, value: heard.append(
        (None if value is None else value["chosen"], rig.phase())) if key == TRIAL_KEY else None)
    trial_id = rig.start("fr")
    assert heard == [("fr", "reopening")] and rig.at_reopen == [("fr", "reopening")]
    assert rig.trial.window_up(trial_id) and rig.trial.revert(trial_id)
    assert heard == [("fr", "reopening"), (None, "reverting")] and rig.at_reopen[-1] == ("system", "reverting")


def test_a_closed_trial_arms_no_timer(settings: Settings) -> None:
    """``close()`` (the server stops) ends the timers and arms none after, whatever the page still says."""
    rig = Rig(settings, ENGLISH_WINDOWS)
    trial_id = rig.start("fr")
    assert rig.timers.live() == [SHOW_LIMIT_S]
    rig.trial.close()
    assert rig.timers.live() == [] and rig.shows() == "fr"                             # nothing is reverted
    assert rig.trial.window_up(trial_id) and rig.trial.shown(trial_id) and rig.timers.live() == []


def test_the_server_stops_the_trials_timers(settings: Settings, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real server, a language posted as Settings' Apply does: its trial's timer is a thread of its own, and stop()
    ends it. (A dev server: it reads no sign-in entry, and its app data is the test's.)"""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    monkeypatch.setenv("USAGE_MONITOR_APPDATA_DIR", str(folder / "app"))
    before = set(threading.enumerate())
    api = server_mod.ApiServer(lambda: None, settings, refresh_cb=None, update_cb={}, version="t", dev=True)
    api.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", api.port, timeout=10)
        try:
            connection.request("POST", "/api/settings", body=json.dumps({"language": "fr"}).encode("utf-8"),
                               headers={server_mod.TOKEN_HEADER: api.token, "Content-Type": "application/json"})
            assert connection.getresponse().status == 200
        finally:
            connection.close()
        assert api.language_trial.view()["phase"] == "showing"
        timers = [thread for thread in threading.enumerate() if thread.name == "language-trial" and thread not in before]
        assert len(timers) == 1 and timers[0].is_alive()
    finally:
        api.stop()
    timers[0].join(timeout=5)
    assert not timers[0].is_alive()

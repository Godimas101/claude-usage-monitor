"""Today's language round trip (#115): what the monitor shows after each change of the language setting, from the code before
the language trial gave a change a new road (a reopened window and a keep-or-revert prompt).

    python tests/net_guard.py -m tests.language_round_trip --steps    prints every run as the code gives it now (JSON)
    python tests/net_guard.py -m tests.language_round_trip --record   writes tests/fixtures/language_round_trip_english.json
                                                                      (refused once it exists): made once, from the code
                                                                      at c07f51d (a copy of it: git archive), never again

(From the repo folder: tests/net_guard.py keeps the run on 127.0.0.1 and puts the repo first on the path. The tests import it
as language_round_trip.)

The monitor is built as run() builds it (MonitorApp._build), in this process: real settings in a temporary folder, the app's
own locale source reading a made-up Windows, the real ApiServer on 127.0.0.1, and stand-ins for what would open a window or a
process (the UI host, the tray icon, the hover tooltip, the dashboard launcher, the menu's popup) and for the data service and
the update check. The floating widget and the strip are off: their frames are not held here. Every USAGE_MONITOR_ variable of
the shell is set aside for the run, so a dev shell's language or app data folder never reaches it.

OFFERED is ("en", "fr"), and French words come from a made-up catalog (FRENCH: test words, never fr.json's). With two offered
languages "System" resolves to one of them, so one explicit choice is always no change from it: each run names its Windows,
and the two runs between them make every change of the round trip a real one (an English Windows: System -> fr and back; a
French one: System -> en and back).

A run steps the ``language`` setting through STEPS (the stored default first, then each value as Settings' Apply sends it:
POST /api/settings with the token) and lets the UI thread run what the change posted. After each step it reads, in order:
the tray tooltip (at once, before anything else arrives), the release toast (the release made untold again, then a state
published: the app's own road to a toast), the tray menu's rows (its right-click), the locale of GET /api/state, and GET /'s
<html lang>, catalog script, words sheet, brand and monitor-locale meta.

A change that changes what is shown now starts the language trial (usage_monitor/language_trial.py), which leaves the
setting unsaved until the page's Keep. The rig answers it as the page does (Rig.finish_trial: the prompt shown, then Keep),
so each step still reads as the record, made before the trial, holds. Rig.try_language leaves the trial open, so a test can
read the app during it and answer it either way; the stand-in launcher starts each reopened window at once.
"""
from __future__ import annotations

import contextlib
import dataclasses
import html
import http.client
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import usage_monitor.app as app_mod
import version
from usage_monitor import i18n
from usage_monitor.data.models import ApiStatus, MonitorState
from usage_monitor.render.dump import sample_state
from usage_monitor.settings import Settings
from usage_monitor.ui import server

RECORD = Path(__file__).resolve().parent / "fixtures" / "language_round_trip_english.json"
NOW = datetime(2026, 10, 21, 20, 12, tzinfo=timezone.utc)      # the app's clock (tests/test_app.py's NOW)
OFFERED = ("en", "fr")
STEPS = ("system", "fr", "system", "en", "system")              # the first is the stored default: no request
ENV_PREFIX = "USAGE_MONITOR_"
# The release the update check finds (tests/test_app.py's INFO).
RELEASE = {"version": "2.1.0", "tag": "v2.1.0", "url": f"https://github.com/{version.REPO}/releases/tag/v2.1.0",
           "asset_url": f"https://github.com/{version.REPO}/releases/download/v2.1.0/Setup.exe", "notes": ""}
# Made-up French: the toasts' words of tests/test_app.py's test_the_toasts_read_the_apps_locale_each_time, and test words for
# the tooltip and the menu. The bug report's row is left out, so a French step still shows an English fallback.
FRENCH: dict[str, Any] = {
    "toast.update.title": "{app} v{version} est là", "toast.update.body": "Ouvrez le menu",
    "toast.updated.title": "{app} mis à jour",
    "toast.updated.tools": {"one": "Un outil ({product}, {command}).", "many": "{count} outils ({product}).",
                            "other": "{count} outils ({product}, {command})."},
    "toast.alert.threshold": "{name} : limite à {percent}", "toast.alert.resets": "Fin {time}",
    "tray.tip.session": "séance {percent}", "tray.tip.weekly": "semaine {percent}",
    "tray.menu.open_dashboard": "Ouvrir le tableau de bord", "tray.menu.floating": "Widget flottant",
    "tray.menu.taskbar": "Widget de la barre des tâches", "tray.menu.guard": "Garde d'usage",
    "tray.menu.refresh": "Actualiser", "tray.menu.update": "Mettre à jour vers v{version}", "tray.menu.exit": "Quitter",
}


@dataclasses.dataclass(frozen=True)
class MadeUpWindows:
    """What Windows says about languages in a run (i18n.WindowsLanguage)."""

    display: tuple[str, ...]
    regional: str
    short: str

    def display_languages(self) -> list[str]:
        return list(self.display)

    def regional_format(self) -> str | None:
        return self.regional

    def short_time(self) -> str | None:
        return self.short

    def as_json(self) -> dict[str, Any]:
        return {"display_languages": list(self.display), "regional_format": self.regional, "short_time": self.short}


WINDOWS = (MadeUpWindows(("en-US",), "en-US", "h:mm tt"), MadeUpWindows(("fr-FR",), "fr-FR", "HH:mm"))


def usage_state() -> MonitorState:
    """The state each reading publishes: tests/test_app.py's usage_state(13), SESSION 13 % and WEEKLY 2 %."""
    state = sample_state("normal3", NOW)
    state.usage.limits[0].percent = 13
    state.usage.limits[0].resets_at = NOW + timedelta(hours=3)
    state.usage.limits[1].percent = 2.0
    state.usage.spend = None
    state.status = ApiStatus.LIVE
    return state


def inputs() -> dict[str, Any]:
    """What a run starts from, as the record holds it (the Windows are each run's own)."""
    return {"offered": list(OFFERED), "steps": list(STEPS), "release": RELEASE["version"],
            "state": {"at": NOW.isoformat(), "session": 13, "weekly": 2}, "french": FRENCH}


# ── Stand-ins for what would open a window or a process ───────────────────────────────────────────────────────────

class Host:
    """The UI host: what another thread posts waits for run_posted(); timers are kept and never fire."""

    def __init__(self) -> None:
        self.locked = False
        self.posted: list[Callable[[], Any]] = []
        self.timers: dict[int, Any] = {}
        self.cleanups: list[Callable[[], Any]] = []
        self._ids = iter(range(1, 1_000_000))

    def on_ui_thread(self) -> bool:
        return True

    def post(self, fn: Callable[[], Any]) -> None:
        self.posted.append(fn)

    def run_posted(self) -> None:
        while self.posted:
            self.posted.pop(0)()

    def set_timer(self, ms: int, fn: Callable[[], Any], *, repeat: bool = True) -> int:
        timer = next(self._ids)
        self.timers[timer] = (ms, fn, repeat)
        return timer

    def kill_timer(self, timer: int) -> None:
        self.timers.pop(timer, None)

    def add_cleanup(self, fn: Callable[[], Any]) -> Callable[[], None]:
        self.cleanups.append(fn)
        return lambda: self.cleanups.remove(fn)

    def _listen(self, _cb: Callable[..., Any]) -> Callable[[], None]:
        return lambda: None

    on_session_change = on_display_change = on_taskbar_created = _listen
    on_settings_change = on_open_dashboard = on_end_session = _listen

    def quit(self, exit_code: int = 0) -> None:
        pass


class Platform:
    """Nothing fullscreen, the session unlocked."""

    def should_pause(self) -> bool:
        return False

    def is_fullscreen_foreground(self) -> bool:
        return False


class Tray:
    """The tray icon: keeps the tooltip it was given last and the toasts it put up."""

    made: list[Tray] = []

    def __init__(self, host: Any, tooltip: str, on_left_click: Any, on_menu: Any, **_kw: Any) -> None:
        self.tooltip, self.on_left_click, self.on_menu = tooltip, on_left_click, on_menu
        self.notices: list[tuple[str, str]] = []
        self.on_notify_click = None
        self.added, self.icon_size = True, 16
        Tray.made.append(self)

    def set_images(self, _images: Any) -> None:
        pass

    def set_tooltip(self, text: str) -> None:
        self.tooltip = text

    def notify(self, title: str, body: str) -> bool:
        self.notices.append((str(title), str(body)))
        return True

    def remove(self) -> None:
        pass


class HoverTooltip:
    """The widgets' hover tooltip: the widgets are off, so it never shows."""

    visible = False

    def __init__(self, *_args: Any, **_kw: Any) -> None:
        pass

    def update(self, _ctx: Any) -> None:
        pass

    def destroy(self) -> None:
        pass


class Launcher:
    """The dashboard launcher: no window, no process. A language trial's reopen (#115) starts its window at once."""

    pid = None
    running = False

    def __init__(self, *_args: Any, **_kw: Any) -> None:
        self.reopened: list[str] = []       # the page of each reopen, in order

    def open(self) -> bool:
        return True

    def window_closed(self, _pid: int) -> bool:
        return False

    def reopen(self, page: str, on_started: Callable[[bool], Any]) -> bool:
        self.reopened.append(page)
        on_started(True)
        return True

    def reopen_closed(self, _pid: int) -> bool:
        return False

    def close(self, timeout: float = 5.0) -> None:
        pass


class Service:
    """The data service: publishes what the rig gives it, on the caller's thread."""

    def __init__(self) -> None:
        self.state: MonitorState | None = None
        self.subscribers: list[Callable[[MonitorState], None]] = []

    def subscribe(self, cb: Callable[[MonitorState], None]) -> Callable[[], None]:
        self.subscribers.append(cb)
        return lambda: self.subscribers.remove(cb)

    def start(self) -> None:
        pass

    def stop(self, timeout: float = 5.0) -> None:
        pass

    def refresh_now(self) -> None:
        pass

    def publish(self, state: MonitorState) -> None:
        self.state = state
        for cb in list(self.subscribers):
            cb(state)


def find_release(_repo: str, _current: str, on_result: Callable[[Any], None], on_error: Any = None) -> None:
    """The update check: finds RELEASE at once."""
    on_result(dict(RELEASE))


# ── The rig ───────────────────────────────────────────────────────────────────────────────────────────────────────────

@contextlib.contextmanager
def patched(target: Any, name: str, value: Any) -> Iterator[None]:
    old = getattr(target, name)
    setattr(target, name, value)
    try:
        yield
    finally:
        setattr(target, name, old)


@contextlib.contextmanager
def own_environment(app_data: Path) -> Iterator[None]:
    """The shell's USAGE_MONITOR_ variables set aside for the run; the app data folder is the run's own."""
    kept = {key: value for key, value in os.environ.items() if key.startswith(ENV_PREFIX)}
    for key in kept:
        del os.environ[key]
    os.environ[ENV_PREFIX + "APPDATA_DIR"] = str(app_data)
    try:
        yield
    finally:
        for key in [key for key in os.environ if key.startswith(ENV_PREFIX)]:
            del os.environ[key]
        os.environ.update(kept)


def french_catalogs() -> Callable[[str], i18n.Catalog]:
    """i18n.app_catalog with FRENCH as French's own words (English behind it); every other language as shipped."""
    shipped = i18n.app_catalog
    french = i18n.Catalog("fr", FRENCH, i18n.load_catalog(i18n.DEFAULT).english())
    return lambda language: french if language == "fr" else shipped(language)


def ask(api: server.ApiServer, method: str, path: str, body: Any = None) -> tuple[int, str]:
    """(status, body text) of one request to the server, made as the page makes it: the token on /api/."""
    connection = http.client.HTTPConnection("127.0.0.1", api.port, timeout=10)
    try:
        headers = {server.TOKEN_HEADER: api.token} if path.startswith("/api/") else {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=data, headers=headers)
        response = connection.getresponse()
        return response.status, response.read().decode("utf-8")
    finally:
        connection.close()


def shell_part(pattern: str, text: str) -> str | None:
    found = re.search(pattern, text)
    return found.group(1) if found else None


def page_reading(text: str) -> dict[str, Any]:
    """GET /'s language marks: <html lang>, the catalog script, the words sheet, the brand's tag and the monitor-locale meta."""
    meta = shell_part(r'<meta name="monitor-locale" content="([^"]*)"', text)
    return {
        "lang": shell_part(r'<html\b[^>]*\blang="([^"]*)"', text),
        "catalog": shell_part(r'<script src="(/static/i18n/[^"]*)"></script>', text),
        "words": shell_part(r'<link id="words-css" rel="stylesheet" href="([^"]*)">', text),
        "brand": shell_part(r'(<div class="nm-brand"[^>]*>)', text),
        "locale": json.loads(html.unescape(meta)) if meta else None,
    }


class Rig:
    """The monitor built on the stand-ins, with its real ApiServer listening on 127.0.0.1."""

    def __init__(self, windows: MadeUpWindows, folder: Path) -> None:
        self.host = Host()
        self.service = Service()
        self.settings = Settings(folder / "settings.json", save_delay_s=0.0)
        self.settings.update({"show_floating": False, "show_taskbar": False})
        self.menus: list[list[Any]] = []
        self.app = app_mod.MonitorApp(
            dev=True, settings=self.settings, service_factory=lambda _settings: self.service, update_check_fn=find_release,
            platform_api=Platform(), clock=lambda: NOW, open_url_fn=lambda _url: None, language_reader=windows)
        self.app.host = self.host
        self.app.settings = self.settings
        self.app._build()
        self.host.run_posted()
        self.tray = Tray.made[-1]
        self.service.publish(usage_state())
        self.host.run_posted()

    @property
    def api(self) -> server.ApiServer:
        assert self.app.server is not None
        return self.app.server

    def apply(self, value: str) -> dict[str, Any]:
        """Settings' Apply: POST /api/settings {"language": value}; then the UI thread runs what the change posted."""
        answer = self.try_language(value)
        self.finish_trial()
        return answer

    def try_language(self, value: str) -> dict[str, Any]:
        """Settings' Apply with the language trial it starts (#115) left open: POST /api/settings {"language": value}, then
        the UI thread runs what the change posted. Apply's answer."""
        status, text = ask(self.api, "POST", "/api/settings", {"language": value})
        answer = json.loads(text)
        self.host.run_posted()
        return {"status": status, "ok": answer.get("ok"), "applied": answer.get("applied")}

    def finish_trial(self, action: str = "keep") -> dict[str, Any] | None:
        """The page's answer to a language trial that Apply started: the prompt shown, then ``action`` (keep or revert),
        as POST /api/language/trial; then the UI thread runs what that posted. The trial as /api/state carried it, or None
        when there was none (a choice that changes nothing shown is saved at once)."""
        status, text = ask(self.api, "GET", "/api/state")
        trial = json.loads(text).get("language_trial") if status == 200 else None
        if trial is None:
            return None
        for step in ("shown", action):
            status, text = ask(self.api, "POST", "/api/language/trial", {"id": trial["id"], "action": step})
            assert status == 200 and json.loads(text)["ok"] is True, (step, status, text)
        self.host.run_posted()
        return trial

    def show_menu(self, _host: Any, items: Any, _x: int, _y: int) -> None:
        self.menus.append([None if item.separator else [item.id, str(item.label)] for item in items])

    def read(self) -> dict[str, Any]:
        """What shows now: the tooltip, the release toast, the menu, the state's locale and the page's marks."""
        tooltip = self.tray.tooltip
        self.settings.set(app_mod.NOTIFIED_KEY, "")             # the release untold again
        before = len(self.tray.notices)
        self.service.publish(usage_state())
        self.host.run_posted()
        toasts = [list(notice) for notice in self.tray.notices[before:]]
        self.tray.on_menu(0, 0)
        status, text = ask(self.api, "GET", "/api/state")
        locale = json.loads(text)["locale"] if status == 200 else {"status": status}
        status, text = ask(self.api, "GET", f"/?{server.KEY_PARAM}={self.api.token}")
        page = page_reading(text) if status == 200 else {"status": status}
        return {"locale": locale, "tooltip": tooltip, "menu": self.menus[-1], "toasts": toasts, "page": page}

    def close(self) -> None:
        self.app._teardown()
        self.settings.close()


@contextlib.contextmanager
def open_rig(windows: MadeUpWindows) -> Iterator[Rig]:
    """The rig for one run, in an environment and a temporary folder of its own; everything put back after."""
    with tempfile.TemporaryDirectory(prefix="language-round-trip-") as temp, contextlib.ExitStack() as stack:
        folder = Path(temp)
        stack.enter_context(own_environment(folder / "app"))
        stack.enter_context(patched(i18n, "OFFERED", OFFERED))
        stack.enter_context(patched(i18n, "app_catalog", french_catalogs()))
        for name, stand_in in (("TrayIcon", Tray), ("Tooltip", HoverTooltip), ("DashboardLauncher", Launcher)):
            stack.enter_context(patched(app_mod, name, stand_in))
        rig = Rig(windows, folder)
        stack.enter_context(patched(app_mod, "show_menu", rig.show_menu))
        try:
            yield rig
        finally:
            rig.close()


def run(windows: MadeUpWindows) -> dict[str, Any]:
    """One run: its Windows and a step for each of STEPS (the setting, Apply's answer, then what shows)."""
    with open_rig(windows) as rig:
        steps = []
        for index, value in enumerate(STEPS):
            answer = rig.apply(value) if index else None
            steps.append({"setting": value, "answer": answer, **rig.read()})
    return {"windows": windows.as_json(), "steps": steps}


def round_trip() -> dict[str, Any]:
    """Every run, as the record holds them, with what they start from."""
    return {"inputs": inputs(), "runs": [run(windows) for windows in WINDOWS]}


ABOUT = ("What the monitor shows after each change of the language setting, before #115's language trial: tests/"
         "language_round_trip.py --record on the code at c07f51d (a copy of it), in-process, on stand-ins for the windows, "
         "the data service and the update check, with the real settings, locale source and ApiServer. OFFERED en and fr, "
         "made-up French words (inputs.french). Two runs, each naming what Windows says (one explicit choice is always no "
         "change from System, so each run makes a different pair of changes real). Each step: the language as Apply posts "
         "it and its answer, then the tray tooltip, the release toast, the tray menu (id and label; null a separator), the "
         "locale of /api/state and GET /'s marks. Never re-recorded.")


def format_record(trip: dict[str, Any]) -> str:
    """The record as JSON, a step a line, so a change reads as a diff of the lines it touches."""
    def line(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    runs = []
    for one in trip["runs"]:
        steps = ",\n    ".join(line(step) for step in one["steps"])
        runs.append('{"windows": ' + line(one["windows"]) + ', "steps": [\n    ' + steps + "\n  ]}")
    return ('{\n "_about": ' + line([ABOUT]) + ',\n "inputs": ' + line(trip["inputs"]) + ',\n "runs": [\n  '
            + ",\n  ".join(runs) + "\n ]\n}\n")


def main(argv: list[str]) -> int:
    if argv not in (["--steps"], ["--record"]):
        raise SystemExit("usage: python tests/net_guard.py -m tests.language_round_trip --steps | --record")
    if argv == ["--record"] and RECORD.exists():
        raise SystemExit(f"{RECORD} exists: the record is made once, from the code before the change")
    if argv == ["--steps"]:
        said = json.dumps(round_trip(), ensure_ascii=False, indent=1)
    else:
        RECORD.write_bytes(format_record(round_trip()).encode("utf-8"))
        said = f"recorded {RECORD}"
    sys.stdout.buffer.write((said + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

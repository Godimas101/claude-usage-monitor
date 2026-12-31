"""Tests for the local API server, startup entry, dashboard launcher and dev server.

Offline by design: the server listens on loopback only; the registry, the Win32 focus call, the
supporters fetch and the themes loader are replaced with fakes. Tests that create real windows,
tray icons or child processes are skipped unless USAGE_MONITOR_UI_TESTS=1.
"""
from __future__ import annotations

import collections
import contextlib
import csv
import dataclasses
import hashlib
import html
import http.client
import http.server
import importlib
import inspect
import io
import json
import logging
import math
import os
import queue
import re
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import types
import urllib.error
import urllib.parse
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

import added_themes
import net_guard
from usage_monitor import casing, i18n, themes
from usage_monitor.agent import guard as agent_guard
from usage_monitor.agent import sessions as agent_sessions
from usage_monitor.agent import setup as agent_setup
from usage_monitor.data import analytics
from usage_monitor.data import models as m
from usage_monitor.data.pricing import Pricing
from usage_monitor.data.store import Store
from usage_monitor.settings import DEFAULTS as SETTINGS_DEFAULTS, Settings
from usage_monitor.ui import dashboard, devserver, server as server_mod, startup
from usage_monitor.ui.server import ApiServer, to_jsonable

UI_TESTS = os.environ.get("USAGE_MONITOR_UI_TESTS") == "1"
# The autouse fixture points APPDATA and HOME at temp folders. Child processes started by the UI-gated
# tests need the real profile (pywebview lives in the user site-packages), so the values are kept here.
REAL_PROFILE_ENV = {k: os.environ[k] for k in ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "HOME", "PYTHONUSERBASE")
                    if k in os.environ}
ui_only = pytest.mark.skipif(not UI_TESTS, reason="needs USAGE_MONITOR_UI_TESTS=1 (real windows or processes)")
# Every console program a test starts (python, tasklist, taskkill) gets this flag: pytest may have no console of its own
# (an editor, a task runner, an agent), and then each such process would open a terminal window on the desktop.
# test_update_check.py has the test that keeps every test file honest about it.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
NOW = datetime(2026, 10, 21, 16, 12, tzinfo=timezone.utc)


# ── Fakes ──────────────────────────────────────────────────────────────────────────

@dataclasses.dataclass
class FakeTheme:
    id: str
    name: str
    tagline: str
    variants: tuple["FakeVariant", ...]
    extras: dict[str, Any] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class FakeVariant:
    id: str
    name: str
    default: bool
    mode: str | None
    colors: dict[str, str]
    extras: dict[str, Any] = dataclasses.field(default_factory=dict)


def _variant(vid: str, name: str, mode: str = "dark", default: bool = False) -> FakeVariant:
    return FakeVariant(vid, name, default, mode, {"bg": "#090909", "text": "#e8a020", "accent": "#ffb300"})


FAKE_THEMES = {
    "nostromo": FakeTheme("nostromo", "Nostromo", "Amber on CRT black", (
        _variant("amber", "RAY TUBE", default=True), _variant("green", "TERMINAL"))),
    "night_city": FakeTheme("night_city", "Night City", "Neon", (
        _variant("cyan", "CYAN", default=True),)),
    "gates": FakeTheme("gates", "Gates", "Fluent", (
        _variant("system-dark", "System accent - Dark", default=True),
        _variant("blue-dark", "Blue - Dark"),
        _variant("system-light", "System accent - Light", mode="light"),
        _variant("blue-light", "Blue - Light", mode="light"))),
}


LIVE_ACCENT = "#d0000c"


def _fake_themes_module() -> types.ModuleType:
    module = types.ModuleType("usage_monitor.themes")

    def load_themes(directory: Any = None) -> dict[str, FakeTheme]:
        return dict(FAKE_THEMES)

    def resolve(settings: Any) -> tuple[FakeTheme, FakeVariant]:
        theme = FAKE_THEMES.get(settings.get("theme_id", "nostromo"), FAKE_THEMES["nostromo"])
        wanted = settings.get("theme_variant", "amber")
        variant = next((v for v in theme.variants if v.id == wanted), None) or theme.variants[0]
        return theme, variant

    def css_variables(theme: FakeTheme, variant: FakeVariant) -> dict[str, str]:
        return {"--bg": variant.colors["bg"], "--text": variant.colors["text"], "--accent": variant.colors["accent"]}

    def live_variant(theme: FakeTheme, variant: FakeVariant, **_kw: Any) -> FakeVariant:
        """The Gates system variants take the Windows accent, as the real loader does."""
        if theme.id == "gates" and variant.id.startswith("system-"):
            return dataclasses.replace(variant, colors={**variant.colors, "accent": LIVE_ACCENT})
        return variant

    module.load_themes = load_themes  # type: ignore[attr-defined]
    module.resolve = resolve  # type: ignore[attr-defined]
    module.css_variables = css_variables  # type: ignore[attr-defined]
    module.live_variant = live_variant  # type: ignore[attr-defined]
    return module


def sample_state(*, status: m.ApiStatus = m.ApiStatus.LIVE, percent: float = 13.0) -> m.MonitorState:
    session = m.Limit(kind="session", group="session", percent=percent, severity="normal",
                      resets_at=NOW + timedelta(hours=3, minutes=27), is_active=True, label="SESSION",
                      window_seconds=18000)
    weekly = m.Limit(kind="weekly_all", group="weekly", percent=2.0, severity=None,
                     resets_at=NOW + timedelta(days=2, hours=23), is_active=True, label="WEEKLY",
                     window_seconds=604800)
    usage = m.UsageSnapshot(fetched_at=NOW - timedelta(seconds=12), limits=[session, weekly],
                            raw={"secret_looking_field": "keep me out of the JSON"})
    totals = m.TokenTotals(requests=10, input=2, output=8, cache_read=96, cache_write_5m=2,
                           cache_write_1h=0, thinking=3, cost_usd=84.2, nocache_cost_usd=100.0)
    month = m.WindowStats(name="month", start=NOW - timedelta(days=20), end=None, totals=totals,
                          by_model={"claude-opus-5-5": totals})
    return m.MonitorState(
        status=status, status_detail="Live usage from the Claude API.", usage=usage,
        usage_fetched_at=usage.fetched_at, plan=m.PlanInfo("max", "default_claude_max_5x", "Max 5x", 100.0),
        windows={"month": month}, burn=m.BurnRate(1240.0, 6.1, "NORMAL", 30),
        unpriced_models=["claude-opus-6-preview"],
        ingest=m.IngestProgress(running=False, files_done=3, files_total=3), updated_at=NOW)


@pytest.fixture(autouse=True)
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nothing in these tests may reach the real app data, registry or home folder."""
    monkeypatch.setenv("USAGE_MONITOR_APPDATA_DIR", str(tmp_path / "app"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.delenv(server_mod.DEV_ENV, raising=False)    # a dev shell must not turn "dev=False" tests into dev ones


@pytest.fixture
def themes_module(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    module = _fake_themes_module()
    monkeypatch.setitem(sys.modules, "usage_monitor.themes", module)
    return module


REAL_IS_ENABLED = startup.is_enabled
REAL_SET_ENABLED = startup.set_enabled
ORIGINAL_READ_APPROVAL = startup._read_approval
ORIGINAL_CLEAR_APPROVAL = startup._clear_approval
ORIGINAL_RUNTIME_VERSIONS = dashboard._registered_runtime_versions


@pytest.fixture(autouse=True)
def startup_fake(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """An in-memory stand-in for the HKCU Run entry. Every test gets it, so none touches the registry."""
    store: dict[str, Any] = {"on": False, "fail": False, "calls": []}

    def is_enabled() -> bool:
        return store["on"]

    def set_enabled(on: bool) -> None:
        store["calls"].append(on)
        if store["fail"]:
            raise OSError("registry refused")
        store["on"] = bool(on)

    monkeypatch.setattr(startup, "is_enabled", is_enabled)
    monkeypatch.setattr(startup, "set_enabled", set_enabled)
    # The Run value's companion record (StartupApproved) is Windows-owned: no test reads or clears the real one.
    monkeypatch.setattr(startup, "_read_approval", lambda: None)
    monkeypatch.setattr(startup, "_clear_approval", lambda: None)
    return store


class Recorder:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.applied: list[dict[str, Any]] = []
        self.state: m.MonitorState | None = sample_state()


@pytest.fixture
def settings(tmp_path: Path) -> Iterator[Settings]:
    store = Settings(tmp_path / "settings.json", save_delay_s=0.0)
    yield store
    store.close()


@pytest.fixture
def webui(tmp_path: Path) -> Path:
    root = tmp_path / "webui"
    (root / "themes").mkdir(parents=True)
    (root / "fonts").mkdir()
    (root / "index.html").write_text(
        '<!doctype html><html><head><meta name="monitor-token" content=""><meta name="monitor-prefs" content=""></head>'
        '<body>ok</body></html>',
        encoding="utf-8")
    (root / "app.js").write_text("console.log('app');", encoding="utf-8")
    (root / "themes" / "nostromo.css").write_text("body{}", encoding="utf-8")
    (root / "fonts" / "vt323.ttf").write_bytes(b"\x00\x01\x00\x00fake")
    (root / "fonts" / "OFL.txt").write_text("licence", encoding="utf-8")
    (root / "themes" / "overseer" / "parts").mkdir(parents=True)
    (root / "themes" / "overseer" / "parts" / "plate.webp").write_bytes(b"RIFF\x04\x00\x00\x00WEBPfake")
    (tmp_path / "secret.txt").write_text("outside the webui", encoding="utf-8")
    return root


@pytest.fixture
def make_server(webui: Path, settings: Settings) -> Iterator[Callable[..., tuple[ApiServer, Recorder]]]:
    started: list[ApiServer] = []

    def factory(**overrides: Any) -> tuple[ApiServer, Recorder]:
        rec = Recorder()

        def refresh() -> None:
            rec.calls.append("refresh")

        options: dict[str, Any] = dict(
            state_provider=lambda: rec.state,
            settings=settings,
            refresh_cb=refresh,
            update_cb={
                "check": lambda: (rec.calls.append("check"), {"available": False})[1],
                "apply": lambda: (rec.calls.append("apply"), {"applied": True})[1],
                "skip": lambda: (rec.calls.append("skip"), {"skipped": True})[1],
            },
            on_settings_applied=rec.applied.append,
            version="2.0.0-test",
            dev=False,
            webui_dir=webui,
            supporters_opener=lambda url, timeout: b'{"supporters": ["Ada", {"name": "Grace"}]}',
        )
        options.update(overrides)
        server = ApiServer(**options)
        server.start()
        started.append(server)
        return server, rec

    yield factory
    for server in started:
        server.stop()


def request(server: ApiServer, method: str, path: str, *, body: bytes | None = None,
            headers: dict[str, str] | None = None, token: bool = True,
            host: str | None = None) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    try:
        on_the_wire = f"/?k={server.token}" if token and path == "/" else path     # the page opens with the key
        conn.putrequest(method, on_the_wire, skip_host=host is not None, skip_accept_encoding=True)
        if host is not None:
            conn.putheader("Host", host)
        all_headers = dict(headers or {})
        if token and path.startswith("/api/") and TOKEN_HEADER not in all_headers:
            all_headers[TOKEN_HEADER] = server.token
        if body is not None:
            all_headers.setdefault("Content-Type", "application/json")
            all_headers["Content-Length"] = str(len(body))
        for name, value in all_headers.items():
            conn.putheader(name, value)
        conn.endheaders()
        if body is not None:
            conn.send(body)
        response = conn.getresponse()
        data = response.read()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, data
    finally:
        conn.close()


TOKEN_HEADER = "X-Monitor-Token"


def post_json(server: ApiServer, path: str, payload: Any) -> tuple[int, Any]:
    status, _h, data = request(server, "POST", path, body=json.dumps(payload).encode("utf-8"))
    return status, json.loads(data.decode("utf-8")) if data else None


# ── Lifecycle, host and token ─────────────────────────────────────────────────────

def test_start_binds_loopback_on_a_random_port(make_server: Any) -> None:
    server, _ = make_server()
    assert server.port > 0
    assert server.url == f"http://127.0.0.1:{server.port}/?k={server.token}"     # where to open the page
    assert len(server.token) >= 40
    assert server.start() == server.port  # idempotent


def test_stop_releases_the_port(webui: Path, settings: Settings) -> None:
    server = ApiServer(lambda: None, settings, refresh_cb=None, update_cb={}, version="t", dev=False,
                       webui_dir=webui)
    port = server.start()
    server.stop()
    with socket.socket() as probe:
        probe.settimeout(1)
        assert probe.connect_ex(("127.0.0.1", port)) != 0


@pytest.mark.parametrize("host", ["evil.example:PORT", "127.0.0.1", "127.0.0.1:1", "[::1]:PORT", "", "127.0.0.1.nip.io:PORT"])
def test_wrong_host_header_is_forbidden(make_server: Any, host: str) -> None:
    server, _ = make_server()
    value = host.replace("PORT", str(server.port))
    status, headers, _ = request(server, "GET", "/", host=value)
    assert status == 403
    assert "access-control-allow-origin" not in headers


@pytest.mark.parametrize("host", ["127.0.0.1:PORT", "localhost:PORT", "LOCALHOST:PORT"])
def test_loopback_hosts_with_the_right_port_are_allowed(make_server: Any, host: str) -> None:
    server, _ = make_server()
    status, _, _ = request(server, "GET", "/", host=host.replace("PORT", str(server.port)))
    assert status == 200


def test_api_requires_the_token(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "GET", "/api/state", token=False)[0] == 401
    assert request(server, "GET", "/api/state", token=False, headers={TOKEN_HEADER: "nope"})[0] == 401
    assert request(server, "GET", "/api/state", token=False, headers={TOKEN_HEADER: "é"})[0] == 401
    assert request(server, "GET", "/api/state")[0] == 200


def test_unknown_api_paths_need_the_token_before_they_404(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "GET", "/api/nope", token=False)[0] == 401
    assert request(server, "GET", "/api/nope")[0] == 404


def test_index_carries_the_token_in_the_meta_tag(make_server: Any) -> None:
    server, _ = make_server()
    status, headers, body = request(server, "GET", "/")
    assert status == 200
    assert headers["content-type"].startswith("text/html")
    assert f'<meta name="monitor-token" content="{server.token}">' in body.decode("utf-8")
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"


def test_the_url_the_server_hands_out_opens_the_page(make_server: Any) -> None:
    server, _ = make_server()
    target = server.url.split(f":{server.port}", 1)[1]                  # "/?k=<token>"
    assert target == f"/?k={server.token}"
    status, _headers, body = request(server, "GET", target)
    assert status == 200 and f'<meta name="monitor-token" content="{server.token}">' in body.decode("utf-8")
    quoted = urllib.parse.quote(server.token, safe="")
    assert request(server, "GET", f"/?k={quoted}")[0] == 200            # a percent-encoded key is the same key
    assert request(server, "GET", f"/?x=1&k={server.token}&y=2")[0] == 200


def test_the_page_carries_the_dashboards_saved_choices(make_server: Any) -> None:
    """#54: the choices go into the page as the token does, so its first paint already uses them."""
    server, _ = make_server()
    assert '<meta name="monitor-prefs" content="">' in request(server, "GET", "/")[2].decode("utf-8")      # none saved yet
    choices = {"costWindow": "week", "folderMode": "launch"}
    status, reply = post_json(server, "/api/settings", {"dashboard_prefs": choices})
    assert status == 200 and reply["settings"]["dashboard_prefs"] == choices
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<meta name="monitor-prefs" content="{&quot;costWindow&quot;:&quot;week&quot;,&quot;folderMode&quot;:&quot;launch&quot;}">' in page
    assert f'<meta name="monitor-token" content="{server.token}">' in page                            # the token is still in


def test_a_stored_set_of_choices_that_is_not_valid_is_left_out_of_the_page(make_server: Any, settings: Settings) -> None:
    settings.set("dashboard_prefs", {"costWindow": "<script>alert(1)</script>"})       # a hand edit of the settings file
    server, _ = make_server()
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<meta name="monitor-prefs" content="">' in page and "alert(1)" not in page


def test_only_the_stored_choices_the_page_knows_go_into_it(make_server: Any, settings: Settings) -> None:
    """A hand edit, or a file from another version, may hold names or values the page does not know: each is left out on
    its own, and the rest still reach the page."""
    settings.set("dashboard_prefs", {"costWindow": "week", "calMetric": "<script>", "nerdsWindow": "today"})
    server, _ = make_server()
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<meta name="monitor-prefs" content="{&quot;costWindow&quot;:&quot;week&quot;}">' in page
    assert "script" not in page.split('name="monitor-prefs"')[1].split(">")[0]


def test_a_saved_choice_is_merged_into_the_held_ones(make_server: Any, settings: Settings) -> None:
    """#54: a window sends only the choice that changed, so two windows never undo each other's. null clears them all."""
    settings.set("dashboard_prefs", {"costWindow": "week", "calMetric": "bogus"})      # a stray entry is dropped on the way
    server, _ = make_server()
    status, reply = post_json(server, "/api/settings", {"dashboard_prefs": {"folderMode": "launch"}})
    assert status == 200 and reply["settings"]["dashboard_prefs"] == {"costWindow": "week", "folderMode": "launch"}
    status, reply = post_json(server, "/api/settings", {"dashboard_prefs": {"costWindow": "month"}})
    assert reply["settings"]["dashboard_prefs"] == {"costWindow": "month", "folderMode": "launch"}
    assert post_json(server, "/api/settings", {"dashboard_prefs": {"costWindow": "year"}})[0] == 400   # nothing is applied
    assert settings.get("dashboard_prefs") == {"costWindow": "month", "folderMode": "launch"}
    status, reply = post_json(server, "/api/settings", {"dashboard_prefs": None})
    assert status == 200 and reply["settings"]["dashboard_prefs"] is None


def test_the_overviews_sub_tab_is_kept_with_the_other_choices(make_server: Any, settings: Settings) -> None:
    """#126: the Overview's sub-tab is a choice like Cost & value's window: all, or the session's, the week's or the scoped
    limit's window, by those four names (never the tab's word or the scoped model's name), merged into the held choices and
    put in the page."""
    settings.set("dashboard_prefs", {"costWindow": "week"})
    server, _ = make_server()
    assert server_mod.DASHBOARD_PREF_CHOICES["overviewScope"] == ("all", "session", "weekly", "scoped")
    for scope in ("session", "weekly", "scoped", "all"):
        status, reply = post_json(server, "/api/settings", {"dashboard_prefs": {"overviewScope": scope}})
        assert status == 200 and reply["settings"]["dashboard_prefs"] == {"costWindow": "week", "overviewScope": scope}
    for word in ("fable", "FABLE", "5H", "7D", "ALL", "", "week"):
        assert post_json(server, "/api/settings", {"dashboard_prefs": {"overviewScope": word}})[0] == 400, word
    assert settings.get("dashboard_prefs") == {"costWindow": "week", "overviewScope": "all"}
    post_json(server, "/api/settings", {"dashboard_prefs": {"overviewScope": "weekly"}})
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '{&quot;costWindow&quot;:&quot;week&quot;,&quot;overviewScope&quot;:&quot;weekly&quot;}' in page


def test_the_dashboards_choices_survive_a_restart_on_a_new_port(webui: Path, tmp_path: Path) -> None:
    """#54: the page's own storage does not last (pywebview's private mode; the browser fallback's port is new on every run),
    so the choices live in the settings file.
    The second run starts while the first still holds its port, so the two ports differ for certain."""
    path = tmp_path / "restart" / "settings.json"

    def run(store: Settings) -> ApiServer:
        server = ApiServer(state_provider=sample_state, settings=store, refresh_cb=None, update_cb={},
                           version="2.0.0-test", dev=False, webui_dir=webui)
        server.start()
        return server

    first_store = Settings(path, save_delay_s=0.0)
    first = run(first_store)
    second_store: Settings | None = None
    second: ApiServer | None = None
    try:
        assert post_json(first, "/api/settings", {"dashboard_prefs": {"efficiencyWindow": "month"}})[0] == 200
        first_store.close()                                                                # the first run ends: its file is written
        second_store = Settings(path, save_delay_s=0.0)                                    # the next run reads the file afresh
        second = run(second_store)
        assert second.port != first.port
        assert '{&quot;efficiencyWindow&quot;:&quot;month&quot;}' in request(second, "GET", "/")[2].decode("utf-8")
        assert json.loads(request(second, "GET", "/api/state")[2])["settings"]["dashboard_prefs"] == {"efficiencyWindow": "month"}
    finally:
        first.stop()
        if second is not None:
            second.stop()
        if second_store is not None:
            second_store.close()


# ── Languages (#87) ──────────────────────────────────────────────────────────────

LOCALIZED_SHELL = (
    '<!doctype html><html lang="en" data-theme="nostromo"><head><meta name="monitor-token" content="">'
    '<meta name="monitor-prefs" content=""><meta name="monitor-locale" content=""></head><body>'
    '<p data-i18n="shell.noscript" style="x">The dashboard needs JavaScript.</p><b data-i18n="shell.missing">Kept</b>'
    '<i title="a > b" data-i18n="k">Key</i><s lang="en" data-i18n="shell.noscript">x</s><u data-i18n="k"><em>m</em></u>'
    '<button data-i18n-title="k" title="Key" data-i18n-aria-label="k">B</button><img data-i18n-alt="k" src="x.png" />'
    '<dfn title=\'c > d\' data-i18n="k">Key</dfn><q data-i18n=\'k\'>single</q><em data-i18n="Shell.Bad">bad</em>'
    '<var data-i18n-label="k">v</var>'
    '<script src="/static/i18n/en.js"></script><script src="/static/charts.js"></script></body></html>')


@pytest.fixture
def localized(webui: Path) -> Path:
    (webui / "index.html").write_text(LOCALIZED_SHELL, encoding="utf-8")
    (webui / "i18n").mkdir()
    (webui / "i18n" / "en.json").write_text(json.dumps({"shell.noscript": "Needs <JavaScript> & more.", "k": "Key"}),
                                             encoding="utf-8")
    (webui / "i18n" / "fr.json").write_text(json.dumps({"k": "Clé"}, ensure_ascii=False), encoding="utf-8")
    return webui


def french() -> i18n.Locale:
    return i18n.Locale(setting="fr", language="fr", system="en", format="fr-CA", clock=24, offered=("en", "fr"))


def test_the_page_is_served_in_the_monitors_language(make_server: Any, localized: Path,
                                                     caplog: pytest.LogCaptureFixture) -> None:
    """<html lang>, the locale meta and the catalog script are written before the first paint, and the shell's own
    words come from the catalog. French lacks the key here, so the English text is marked lang="en"."""
    server, _ = make_server(locale_provider=french)
    with caplog.at_level(logging.WARNING):
        page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="fr" data-theme="nostromo"' in page              # the theme adds its own attributes after
    meta = re.search(r'<meta name="monitor-locale" content="([^"]*)">', page).group(1)
    assert json.loads(html.unescape(meta)) == french().as_json()
    assert '<script src="/static/i18n/fr.js"></script><script src="/static/charts.js"></script>' in page
    assert '<p data-i18n="shell.noscript" style="x" lang="en">Needs &lt;JavaScript&gt; &amp; more.</p>' in page
    assert '<b data-i18n="shell.missing">Kept</b>' in page             # a key no catalog has: left as written
    assert '<i title="a > b" data-i18n="k">Clé</i>' in page             # a ">" inside a quoted attribute
    assert '<s lang="en" data-i18n="shell.noscript">Needs' in page      # its own lang is kept, not doubled
    assert '<u data-i18n="k"><em>m</em></u>' in page                    # holds markup: as written, and logged
    assert '<button data-i18n-title="k" title="Clé" data-i18n-aria-label="k" aria-label="Clé">B</button>' in page
    assert '<img data-i18n-alt="k" src="x.png" alt="Clé" />' in page
    assert "<dfn title='c > d' data-i18n=\"k\">Clé</dfn>" in page          # a ">" inside single quotes too
    assert "<q data-i18n='k'>single</q>" in page and '<var data-i18n-label="k">v</var>' in page   # unread: as written
    assert '<em data-i18n="Shell.Bad">bad</em>' in page                 # a key that is no dotted name: in no catalog
    logged = [r.getMessage() for r in caplog.records]
    assert sum("holds markup" in m for m in logged) == 1 and any("'shell.missing' is in no catalog" in m for m in logged)
    assert any("'Shell.Bad' is in no catalog" in m for m in logged)
    assert any("has 2 data-i18n marks the server cannot read" in m for m in logged)


def test_the_page_is_in_english_by_default(make_server: Any, localized: Path) -> None:
    server, _ = make_server()
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="en"' in page and '<script src="/static/i18n/en.js"></script>' in page
    meta = re.search(r'<meta name="monitor-locale" content="([^"]*)">', page).group(1)
    assert json.loads(html.unescape(meta)) == i18n.ENGLISH.as_json()      # the fixture's meta is empty: this was written
    assert '<p data-i18n="shell.noscript" style="x">Needs &lt;JavaScript&gt; &amp; more.</p>' in page


def no_themes() -> Any:
    raise RuntimeError("the themes package is broken")


def test_the_page_is_localized_even_when_the_theme_cannot_be_resolved(make_server: Any, localized: Path,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """#87: all of it is written even when _themed_shell gives up, in any language."""
    monkeypatch.setattr(server_mod, "_themes", no_themes)
    server, _ = make_server(locale_provider=french)
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="fr" data-theme="nostromo">' in page               # localized, and not themed (no data-variant)
    meta = re.search(r'<meta name="monitor-locale" content="([^"]*)">', page).group(1)
    assert json.loads(html.unescape(meta)) == french().as_json()
    assert '<script src="/static/i18n/fr.js"></script>' in page
    assert '<p data-i18n="shell.noscript" style="x" lang="en">Needs &lt;JavaScript&gt; &amp; more.</p>' in page


def test_the_real_shell_is_served_in_french(make_server: Any, caplog: pytest.LogCaptureFixture) -> None:
    """The shipped index.html and catalogs, with French chosen: the page is French, every mark in the shell is filled
    with the shipped catalog's text, marked as English where French lacks the word and only there (#104's a0: whichever
    words fr.json has; the localized fixture's page holds the fallback whatever the shipped catalog holds), and the
    page's catalog script is fr.json's words over English's."""
    server, _ = make_server(webui_dir=i18n.CATALOG_DIR.parent, locale_provider=french)
    with caplog.at_level(logging.WARNING):
        page = request(server, "GET", "/")[2].decode("utf-8")
    assert [r.getMessage() for r in caplog.records if "index.html" in r.getMessage()] == []
    assert page.count('<html lang="fr"') == 1 and page.count('<script src="/static/i18n/fr.js"></script>') == 1
    catalog = i18n.load_catalog("fr")
    found = catalog.lookup("shell.noscript")
    shown = re.search(r'<p data-i18n="shell\.noscript"[^>]*>' + re.escape(html.escape(found.value, quote=False)) + "</p>", page)
    assert shown and (' lang="en"' in shown.group(0)) == (found.language != catalog.language), page[:600]
    script = request(server, "GET", "/static/i18n/fr.js")[2].decode("utf-8")
    payload = json.loads(script[len("window.MonitorI18n = "):-2].replace("<\\/", "</"))
    assert payload["language"] == "fr" and payload["fallback"] == i18n.load_catalog("en").english()
    assert payload["strings"] == catalog.own()


def test_in_english_the_shipped_shell_is_served_as_it_is(make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """English looks as it did before #87: with no theme to apply, the page is index.html with only its three metas
    filled."""
    monkeypatch.setattr(server_mod, "_themes", no_themes)
    server, _ = make_server(webui_dir=i18n.CATALOG_DIR.parent)
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert re.search(r'<meta name="monitor-locale" content="[^"]+">', page)
    shipped = (i18n.CATALOG_DIR.parent / "index.html").read_text(encoding="utf-8")
    assert re.sub(r'(<meta name="monitor-(?:token|prefs|locale)" content=")[^"]*(")', r"\1\2", page) == shipped


def _shell_marks() -> tuple[list[str], list[tuple[str, str]]]:
    """The keys of the shipped index.html's marks: its words, and the attributes it fills."""
    shipped = (i18n.CATALOG_DIR.parent / "index.html").read_text(encoding="utf-8")
    return re.findall(r'\sdata-i18n="([^"]+)"', shipped), re.findall(r'\sdata-i18n-(title|aria-label|placeholder|alt)="([^"]+)"', shipped)


@pytest.mark.parametrize("themed", [True, False], ids=["themed", "theme-unresolved"])
@pytest.mark.parametrize("lang", ["fr", "pseudo"])
def test_the_real_shell_fills_every_mark_in_another_language(make_server: Any, caplog: pytest.LogCaptureFixture,
                                                              monkeypatch: pytest.MonkeyPatch, lang: str, themed: bool) -> None:
    """#98: the shipped shell's words (the brand mark, the link line, the data age, Refresh and its tooltip, the sidebar's
    name and heading, its seven links and its colour heading) are all filled from the catalog, in French and in the
    pseudo-locale, with no log line, and also when the theme cannot be resolved. A word French lacks shows its English
    marked lang="en"; an attribute cannot be marked."""
    if lang == "pseudo":
        monkeypatch.setenv(i18n.DEV_INSTANCE_ENV, "1")
        monkeypatch.setenv(i18n.DEV_LANG_ENV, "pseudo")
    if not themed:
        monkeypatch.setattr(server_mod, "_themes", no_themes)
    server, _ = make_server(webui_dir=i18n.CATALOG_DIR.parent, locale_provider=french if lang == "fr" else None)
    with caplog.at_level(logging.WARNING):
        page = request(server, "GET", "/")[2].decode("utf-8")
    assert [r.getMessage() for r in caplog.records if "index.html" in r.getMessage()] == []
    assert page.count(f'<html lang="{lang}"') == 1
    words, attributes = _shell_marks()
    assert set(words) >= {"shell.noscript", "shell.brand.mark", "header.link.loading", "header.age_none", "shell.refresh.button",
                          "shell.nav.kicker", "nav.colour.label.phosphor"} | {f"shell.nav.{page}" for page in
                          ("overview", "limits", "cost", "efficiency", "history", "settings", "about")}
    assert sorted(attributes) == [("aria-label", "shell.nav.label"), ("title", "shell.refresh.title")]
    catalog = i18n.load_catalog(lang)
    for key in words:
        found = catalog.lookup(key)
        assert found is not None and isinstance(found.value, str), key
        shown = re.search(r'<(\w+)\b[^>]*\sdata-i18n="' + re.escape(key) + r'"[^>]*>' + re.escape(html.escape(found.value, quote=False))
                          + r"</\1>", page)
        assert shown, key
        assert (' lang="en"' in shown.group(0)) == (found.language != catalog.language), key
    for attribute, key in attributes:
        tag = next(t for t in re.findall(r"<\w+\b[^>]*>", page) if f'data-i18n-{attribute}="{key}"' in t)
        assert re.search(r"\s" + attribute + r'="([^"]*)"', tag).group(1) == html.escape(catalog.lookup(key).value, quote=True), key


def test_once_french_is_offered_the_setting_makes_the_page_french(make_server: Any, localized: Path,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """From the setting to the page, through the server's own source (#107)."""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    server, _ = make_server()
    assert '<html lang="en"' in request(server, "GET", "/")[2].decode("utf-8")
    assert post_json(server, "/api/settings", {"language": "fr"})[0] == 200
    locale = json.loads(request(server, "GET", "/api/state")[2])["locale"]
    assert (locale["setting"], locale["language"], locale["format"], locale["clock"], locale["offered"]) == (
        "fr", "fr", "fr-FR", 24, ["en", "fr"])
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="fr"' in page and '/static/i18n/fr.js' in page


def test_the_catalog_script_is_built_from_the_json(make_server: Any, localized: Path) -> None:
    server, _ = make_server()
    status, headers, body = request(server, "GET", "/static/i18n/fr.js")
    assert status == 200 and headers["content-type"].startswith("text/javascript")
    text = body.decode("utf-8")
    assert text.startswith("window.MonitorI18n = ")
    payload = json.loads(text[len("window.MonitorI18n = "):-2].replace("<\\/", "</"))
    assert payload["language"] == "fr" and payload["strings"] == {"k": "Clé"} and payload["fallback"]["k"] == "Key"
    assert request(server, "GET", "/static/i18n/de.js")[0] == 404        # not a catalog language
    assert request(server, "GET", "/static/i18n/en.json")[0] == 200      # the JSON itself is a plain static file


def test_a_dev_instance_can_show_the_pseudo_locale(make_server: Any, localized: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """#89: USAGE_MONITOR_LANG=pseudo in a dev instance; its catalog script is made from en.json."""
    monkeypatch.setenv(i18n.DEV_INSTANCE_ENV, "1")
    monkeypatch.setenv(i18n.DEV_LANG_ENV, "pseudo")
    server, _ = make_server()
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="pseudo"' in page and '<script src="/static/i18n/pseudo.js"></script>' in page
    assert '<p data-i18n="shell.noscript" style="x">[Ñéédş &lt;JáváŞçrıpt&gt; &amp; möré.' in page   # its own: no mark
    script = request(server, "GET", "/static/i18n/pseudo.js")
    assert script[0] == 200 and '"language":"pseudo"' in script[2].decode("utf-8")


def test_only_a_dev_instance_serves_the_pseudo_locale(make_server: Any, localized: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """The pseudo-locale is never offered, so an installed monitor has no catalog for it (#89)."""
    monkeypatch.delenv(i18n.DEV_INSTANCE_ENV, raising=False)
    server, _ = make_server()
    assert request(server, "GET", "/static/i18n/pseudo.js")[0] == 404
    assert request(server, "GET", "/static/i18n/en.js")[0] == 200


@pytest.mark.parametrize("lang", ["en", "fr", "pseudo"])
def test_the_server_serves_the_css_words_in_the_pages_language(make_server: Any, caplog: pytest.LogCaptureFixture,
                                                               monkeypatch: pytest.MonkeyPatch, lang: str) -> None:
    """#101: the words the looks' stylesheets draw come from a stylesheet of the page's language, built from its catalog
    (i18n.page_css), as the catalog script is: the shipped shell links /static/i18n/en.css, the server swaps it for the page's
    language before the first paint, with no log line, and serves it as CSS. A language that is no catalog's is not found,
    and the pseudo-locale is served to a dev instance only."""
    if lang == "pseudo":
        monkeypatch.setenv(i18n.DEV_INSTANCE_ENV, "1")
        monkeypatch.setenv(i18n.DEV_LANG_ENV, "pseudo")
    else:
        monkeypatch.delenv(i18n.DEV_INSTANCE_ENV, raising=False)
    shipped = (i18n.CATALOG_DIR.parent / "index.html").read_text(encoding="utf-8")
    assert shipped.count('<link id="words-css" rel="stylesheet" href="/static/i18n/en.css">') == 1
    server, _ = make_server(webui_dir=i18n.CATALOG_DIR.parent, locale_provider=french if lang == "fr" else None)
    with caplog.at_level(logging.WARNING):
        page = request(server, "GET", "/")[2].decode("utf-8")
    assert [r.getMessage() for r in caplog.records if "index.html" in r.getMessage()] == []
    assert page.count(f'<link id="words-css" rel="stylesheet" href="/static/i18n/{lang}.css">') == 1
    assert "/static/i18n/en.css" not in page or lang == "en"
    status, headers, body = request(server, "GET", f"/static/i18n/{lang}.css")
    assert status == 200 and headers["content-type"].startswith("text/css")
    assert body.decode("utf-8") == i18n.page_css(lang)
    assert request(server, "GET", "/static/i18n/de.css")[0] == 404                   # not a catalog language
    if lang != "pseudo":
        assert request(server, "GET", "/static/i18n/pseudo.css")[0] == 404           # never offered: a dev instance's only


def turkish() -> i18n.Locale:
    return i18n.Locale(setting="tr", language="tr", system="en", format="tr-TR", clock=24, offered=("en", "tr"))


@pytest.mark.parametrize("lang", ["en", "fr", "tr", "pseudo"])
def test_the_brand_is_kept_as_written_on_another_languages_page(make_server: Any, caplog: pytest.LogCaptureFixture,
                                                                monkeypatch: pytest.MonkeyPatch, lang: str) -> None:
    """#101: the header's brand (the product's name and #86's mark, stored in natural case, a look's capitals by CSS) is English
    as written in every language: on another language's page the server marks it lang="en" translate="no" before the first
    paint, so its capitals are English's (a Turkish page's would write MONİTOR) and a translator leaves it. An English page's
    brand carries neither, as before; nothing is logged."""
    if lang == "pseudo":
        monkeypatch.setenv(i18n.DEV_INSTANCE_ENV, "1")
        monkeypatch.setenv(i18n.DEV_LANG_ENV, "pseudo")
    else:
        monkeypatch.delenv(i18n.DEV_INSTANCE_ENV, raising=False)
    shipped = (i18n.CATALOG_DIR.parent / "index.html").read_text(encoding="utf-8")
    assert shipped.count('<div class="nm-brand">') == 1 and " Claude Usage Monitor<em" in shipped
    providers = {"fr": french, "tr": turkish}
    server, _ = make_server(webui_dir=i18n.CATALOG_DIR.parent, locale_provider=providers.get(lang))
    with caplog.at_level(logging.WARNING):
        page = request(server, "GET", "/")[2].decode("utf-8")
    assert [r.getMessage() for r in caplog.records if "index.html" in r.getMessage()] == []
    brand = re.search(r'<div class="nm-brand"[^>]*>', page).group(0)
    assert brand == ('<div class="nm-brand">' if lang == "en" else '<div class="nm-brand" lang="en" translate="no">'), lang
    assert page.count('class="nm-brand"') == 1 and " Claude Usage Monitor<em" in page


def test_the_state_carries_the_locale(make_server: Any, localized: Path) -> None:
    server, _ = make_server(locale_provider=french)
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["locale"] == french().as_json()


def test_the_language_setting_follows_through_to_the_page(make_server: Any, localized: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """With the default source, the setting and a dev instance's USAGE_MONITOR_LANG decide. A language that is not
    offered yet reads as system."""
    monkeypatch.setattr(i18n, "OFFERED", ("en",))
    server, _ = make_server()
    assert post_json(server, "/api/settings", {"language": "fr"})[0] == 200
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["settings"]["language"] == "fr"                                         # kept for the release that offers it
    assert state["locale"]["setting"] == "system" and state["locale"]["language"] == "en"   # French is not offered yet


def test_a_dev_instance_can_show_a_language_that_is_not_offered(make_server: Any, localized: Path,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("USAGE_MONITOR_DEV_INSTANCE", "1")
    monkeypatch.setenv("USAGE_MONITOR_LANG", "fr")
    server, _ = make_server()
    assert '<html lang="fr"' in request(server, "GET", "/")[2].decode("utf-8")
    assert json.loads(request(server, "GET", "/api/state")[2])["locale"]["language"] == "fr"


@pytest.mark.parametrize("value", ["system", "en", "fr", "es", "tr"])
def test_the_language_setting_takes_the_catalog_languages(make_server: Any, value: str) -> None:
    """Each language is taken. One that changes what is shown opens the keep-or-revert trial (#115), and the setting is kept
    once it is answered."""
    server, _ = make_server()
    status, reply = post_json(server, "/api/settings", {"language": value})
    assert status == 200 and reply["applied"] == {"language": value}
    trial = json.loads(request(server, "GET", "/api/state")[2])["language_trial"]
    if value in ("system", "en"):                                        # English either way: nothing to try
        assert trial is None and reply["settings"]["language"] == value
        return
    assert trial["phase"] == "showing" and reply["settings"]["language"] == "system"
    assert post_json(server, "/api/language/trial", {"id": trial["id"], "action": "keep"})[0] == 200
    assert json.loads(request(server, "GET", "/api/state")[2])["settings"]["language"] == value


@pytest.mark.parametrize("value", ["de", "FR", "", None, 1, ["fr"]])
def test_the_language_setting_refuses_anything_else(make_server: Any, value: Any) -> None:
    server, _ = make_server()
    assert post_json(server, "/api/settings", {"language": value})[0] == 400


def test_the_language_setting_defaults_to_system(make_server: Any) -> None:
    server, _ = make_server()
    assert json.loads(request(server, "GET", "/api/state")[2])["settings"]["language"] == "system"
    assert SETTINGS_DEFAULTS["language"] == server_mod.SETTING_SPECS["language"].default == "system"


@pytest.mark.parametrize("query", [
    "", "?", "?k=", "?k=wrong", "?key={token}", "?K={token}", "?k={token}x", "?k=x{token}", "?k={cut}",
    "?k={token}&k={token}", "?k=&k={token}", "?k={token}&k=wrong", "?k=%00", "?k={token}%00", "?{token}", "#k={token}",
])
def test_the_page_is_not_served_without_the_key(make_server: Any, query: str) -> None:
    """GET / writes the per-run token into the page. Anyone on the machine can reach the port, another account or a
    terminal-server session included, so the page opens only for a caller that already knows the token."""
    server, _ = make_server()
    path = "/" + query.format(token=server.token, cut=server.token[:-1])
    status, headers, body = request(server, "GET", path, token=False)
    assert status == 401
    assert headers["content-type"].startswith("text/plain")
    assert server.token.encode("ascii") not in body and server.token not in "".join(headers.values())


def test_nothing_a_caller_without_the_token_can_fetch_contains_it(make_server: Any) -> None:
    server, _ = make_server()
    for path in ("/", "/?k=nope", "/static/app.js", "/static/index.html", "/static/themes/nostromo.css",
                 "/nothing-here", "/api/state", "/api/themes", "/api/analytics/cost", "/api/export?format=csv",
                 "/static/../index.html"):
        status, headers, body = request(server, "GET", path, token=False)
        assert status in (200, 401, 404), path
        assert server.token.encode("ascii") not in body, path
        assert server.token not in "".join(headers.values()), path


KEY_PAGE_ENGLISH = (b"This address needs the key the Claude Usage Monitor adds to it. "
                    b"Open the dashboard from the monitor's tray icon.")


def test_the_key_page_is_in_the_apps_language(make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """#102: the plain page for an address without its key is in the monitor's language, from the catalog
    (server.key_page): English as it always was, byte for byte; the pseudo-locale's in a dev instance that shows it; and
    English's own words, never the key's name, when a catalog lacks the key."""
    english, _ = make_server()
    assert request(english, "GET", "/", token=False)[2] == KEY_PAGE_ENGLISH
    pseudo, _ = make_server(locale_provider=lambda: i18n.dev_locale(i18n.PSEUDO))
    body = request(pseudo, "GET", "/", token=False)[2].decode("utf-8")
    assert body == i18n.fill(i18n.pseudo_text(i18n.load_catalog("en").english()["server.key_page"]),
                             {"app": "Claude Usage Monitor"})
    assert body.startswith("[") and "Claude Usage Monitor" in body
    monkeypatch.setattr(i18n, "app_catalog", lambda language: i18n.Catalog(language, {}, {}))
    lacking, _ = make_server(locale_provider=lambda: i18n.dev_locale(i18n.PSEUDO))
    assert request(lacking, "GET", "/", token=False)[2] == KEY_PAGE_ENGLISH


def test_the_key_check_comes_after_the_host_and_method_checks(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "GET", "/", token=False, host="evil.example:80")[0] == 403
    assert request(server, "POST", "/", token=False, body=b"{}")[0] == 405
    assert request(server, "GET", f"/?k={server.token}", host="evil.example:80")[0] == 403


def test_the_dashboard_process_opens_the_page_with_the_key_from_its_environment(
        make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """End to end: the address dashboard_main hands the window is one the real server serves the page for."""
    server, _ = make_server()
    created = install_fake_webview(monkeypatch, FakeWindow())
    monkeypatch.setenv(dashboard.TOKEN_ENV, server.token)
    assert dashboard.dashboard_main(["--dashboard", "--port", str(server.port)]) == 0
    opened = created[0]["args"][1]
    assert opened == server.url
    status, _headers, body = request(server, "GET", opened.split(f":{server.port}", 1)[1])
    assert status == 200 and server.token in body.decode("utf-8")


# The shell the real index.html has the markers of: the html tag, the colour-scheme meta, the theme link.
SHELL = (
    '<!doctype html>\n<html lang="en" data-theme="nostromo">\n<head>\n'
    '<meta name="color-scheme" content="dark">\n<meta name="monitor-token" content="">\n'
    '<link id="theme-css" rel="stylesheet" href="/static/themes/nostromo.css">\n</head>\n<body>ok</body>\n</html>\n'
)


@pytest.fixture
def themed_webui(webui: Path) -> Path:
    (webui / "index.html").write_text(SHELL, encoding="utf-8")
    for name in ("gates", "night_city"):
        (webui / "themes" / f"{name}.css").write_text("body{}", encoding="utf-8")
    return webui


def shell_tokens(page: str) -> dict[str, str]:
    """The custom properties the shell's html tag carries, as the browser reads them."""
    style = html.unescape(re.search(r'<html[^>]* style="([^"]*)"', page).group(1))
    return dict(item.split(":", 1) for item in style.split(";") if item.startswith("--"))


def test_index_opens_in_the_active_theme_so_the_first_paint_is_not_the_nostromo_shell(
        themed_webui: Path, themes_module: Any, make_server: Any, settings: Settings) -> None:
    settings.update({"theme_id": "gates", "theme_variant": "blue-light"})
    server, _ = make_server(webui_dir=themed_webui)
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert '<html lang="en" data-theme="gates" data-variant="blue-light" style="color-scheme:light;' in page
    assert '<meta name="color-scheme" content="light">' in page
    assert '<link id="theme-css" rel="stylesheet" href="/static/themes/gates.css" data-theme="gates">' in page
    assert "nostromo.css" not in page and 'data-theme="nostromo"' not in page
    assert f'<meta name="monitor-token" content="{server.token}">' in page          # the token is still in
    assert shell_tokens(page) == {"--bg": "#090909", "--text": "#e8a020", "--accent": "#ffb300"}


def test_index_keeps_the_nostromo_shell_for_nostromo(
        themed_webui: Path, themes_module: Any, make_server: Any) -> None:
    server, _ = make_server(webui_dir=themed_webui)
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert 'data-theme="nostromo" data-variant="amber" style="color-scheme:dark;' in page
    assert '<meta name="color-scheme" content="dark">' in page
    assert 'href="/static/themes/nostromo.css" data-theme="nostromo"' in page


@pytest.mark.parametrize(("settings_change", "theme_id"), [
    ({"theme_id": "nostromo", "theme_variant": "green"}, "nostromo"),
    ({"theme_id": "night_city", "theme_variant": "edgerun"}, "night_city"),
    ({"theme_id": "gates", "theme_variant": "blue", "theme_mode": "light"}, "gates"),
    ({"theme_id": "starbase", "theme_variant": "republic"}, "starbase"),
    ({"theme_id": "overseer", "theme_variant": "tesla"}, "overseer"),
])
def test_the_shell_tokens_are_the_ones_the_page_applies_when_its_state_arrives(
        webui: Path, make_server: Any, settings: Settings, settings_change: dict[str, str], theme_id: str) -> None:
    """The shipped themes, not fakes: what the first paint has equals what applyTheme sets a moment later
    (so the swap changes nothing), and no shipped value is dropped by the shell's safety filter."""
    (webui / "themes" / f"{theme_id}.css").write_text("body{}", encoding="utf-8")
    (webui / "index.html").write_text(SHELL, encoding="utf-8")
    settings.update(settings_change)
    server, _ = make_server(webui_dir=webui)
    page = request(server, "GET", "/")[2].decode("utf-8")
    theme = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    assert theme["id"] == theme_id
    assert f'data-theme="{theme_id}" data-variant="{theme["variant"]}"' in page
    assert f'href="/static/themes/{theme_id}.css" data-theme="{theme_id}"' in page
    assert len(theme["css_vars"]) > 20
    assert shell_tokens(page) == theme["css_vars"]


def test_index_leaves_the_link_alone_when_the_theme_ships_no_stylesheet(
        webui: Path, themes_module: Any, make_server: Any, settings: Settings) -> None:
    (webui / "index.html").write_text(SHELL, encoding="utf-8")       # no night_city.css next to it
    settings.update({"theme_id": "night_city", "theme_variant": "cyan"})
    server, _ = make_server(webui_dir=webui)
    page = request(server, "GET", "/")[2].decode("utf-8")
    assert 'data-theme="night_city" data-variant="cyan"' in page
    assert 'href="/static/themes/nostromo.css">' in page             # the page swaps in its fallback itself


def test_a_shipped_theme_without_a_stylesheet_is_listed_shown_and_chosen_on_the_fallback(
        webui: Path, make_server: Any, settings: Settings) -> None:
    """Every shipped theme, with Nostromo's sheet alone in the folder: a theme's file may land before its sheet (Overseer's
    #75 before its own). The picker lists it and can choose it, the state says there is no sheet, and the page keeps the
    fallback's link under the theme's own id and colours (webui_checks.js: loadThemeCss never asks for the missing file)."""
    (webui / "index.html").write_text(SHELL, encoding="utf-8")
    server, _ = make_server(webui_dir=webui)
    listed = json.loads(request(server, "GET", "/api/themes")[2])["themes"]
    assert tuple(theme["id"] for theme in listed) == server_mod.THEME_ORDER == tuple(themes.all_themes())
    for theme in listed:
        if theme["id"] == "nostromo":
            continue
        assert theme["assets"] == {"css": False, "js": False}, theme["id"]
        accent = next(variant["accent"] for variant in theme["variants"] if variant["default"])
        assert post_json(server, "/api/settings", {"theme_id": theme["id"], "theme_variant": accent})[0] == 200, theme["id"]
        state = json.loads(request(server, "GET", "/api/state")[2])["theme"]
        assert (state["id"], state["assets"]["css"]) == (theme["id"], False)
        page = request(server, "GET", "/")[2].decode("utf-8")
        assert f'data-theme="{theme["id"]}"' in page and shell_tokens(page) == state["css_vars"], theme["id"]
        assert 'href="/static/themes/nostromo.css">' in page, theme["id"]


def test_index_is_served_as_it_is_when_the_theme_cannot_be_resolved(
        themed_webui: Path, make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server_mod, "_themes", lambda: (_ for _ in ()).throw(RuntimeError("no themes")))
    server, _ = make_server(webui_dir=themed_webui)
    status, _headers, body = request(server, "GET", "/")
    assert status == 200
    assert body.decode("utf-8") == SHELL.replace('content=""', f'content="{server.token}"')


def test_themed_shell_does_not_let_a_token_value_out_of_its_attribute() -> None:
    view = {"id": "gates", "variant": "blue-dark", "mode": "dark", "assets": {"css": True}, "css_vars": {
        "--ok": "#fff", "--quoted": '"Segoe UI", sans-serif', "--bad name": "1", "Bad": "1", "--semi": "red;background:url(x)",
        "--close": 'red"><script>alert(1)</script>', "--brace": "red}body{x:y", "--line": "red\nblue", "--slash": "a\\b"}}
    page = server_mod._themed_shell(SHELL, view)
    assert "<script>" not in page and "alert(1)" not in page
    style = re.search(r'<html[^>]* style="([^"]*)"', page).group(1)
    assert '"' not in style and "&quot;Segoe UI&quot;, sans-serif" in style
    assert shell_tokens(page) == {"--ok": "#fff", "--quoted": '"Segoe UI", sans-serif'}
    assert page.count("<html") == 1 and page.count("<link") == 1 and page.count("<meta") == 2


@pytest.mark.parametrize("view", [
    None, {}, {"id": "../etc", "variant": "blue-dark"}, {"id": "gates", "variant": "Blue Dark"}, {"id": "", "variant": ""},
])
def test_themed_shell_ignores_a_view_it_cannot_trust(view: Any) -> None:
    assert server_mod._themed_shell(SHELL, view) == SHELL


def test_themed_shell_replaces_the_attributes_it_sets_and_keeps_the_others() -> None:
    shell = '<html lang="en" class="x" data-theme="nostromo" data-variant="old" style="color:red"><head></head></html>'
    page = server_mod._themed_shell(shell, {"id": "gates", "variant": "teal-dark", "mode": "dark", "css_vars": {"--bg": "#000"}})
    assert page == ('<html lang="en" class="x" data-theme="gates" data-variant="teal-dark" '
                    'style="color-scheme:dark;--bg:#000"><head></head></html>')


def test_no_cors_headers_on_any_response(make_server: Any) -> None:
    server, _ = make_server()
    responses = [
        request(server, "GET", "/"),
        request(server, "GET", "/api/state"),
        request(server, "GET", "/api/state", token=False),
        request(server, "OPTIONS", "/api/state"),
        request(server, "GET", "/static/app.js"),
        request(server, "GET", "/nothing-here"),
    ]
    for _status, headers, _body in responses:
        assert not [h for h in headers if h.startswith("access-control-")]


def test_method_not_allowed_names_the_allowed_verb(make_server: Any) -> None:
    server, _ = make_server()
    status, headers, _ = request(server, "GET", "/api/settings")
    assert status == 405 and headers["allow"] == "POST"
    status, headers, _ = request(server, "POST", "/api/state", body=b"{}")
    assert status == 405 and headers["allow"] == "GET"
    status, headers, _ = request(server, "OPTIONS", "/")
    assert status == 405 and headers["allow"] == "GET"


# ── The language trial (#115): POST /api/settings' language, /api/state and POST /api/language/trial ──────────

def trial_answer(server: ApiServer, trial_id: Any, action: str) -> tuple[int, Any]:
    return post_json(server, "/api/language/trial", {"id": trial_id, "action": action})


def test_the_trial_route_and_state(make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """With two languages offered, a language change that changes what is shown is tried before it is kept: Apply answers
    as before, the stored language waits for Keep, /api/state carries the trial (null without one), and the page's answers
    land. With no window to reopen the trial waits for its prompt at once; with one, it waits for the window."""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    server, rec = make_server()
    assert json.loads(request(server, "GET", "/api/state")[2])["language_trial"] is None
    status, reply = post_json(server, "/api/settings", {"language": "fr"})
    assert status == 200 and reply["ok"] is True and reply["applied"] == {"language": "fr"} and rec.applied == [{"language": "fr"}]
    assert reply["settings"]["language"] == "system" and settings.get("language") == "system"       # not saved until Keep
    state = json.loads(request(server, "GET", "/api/state")[2])
    trial = state["language_trial"]
    assert trial["phase"] == "showing" and state["locale"]["language"] == "fr" and trial["chosen"]["locale"] == state["locale"]
    assert (trial["previous"]["setting"], trial["previous"]["language"]) == ("system", "en")
    status, reply = trial_answer(server, trial["id"], "shown")
    assert status == 200 and reply["ok"] is True and reply["trial"]["phase"] == "counting"
    assert trial_answer(server, trial["id"], "keep") == (200, {"ok": True, "trial": None})
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["language_trial"] is None and state["settings"]["language"] == "fr" and state["locale"]["language"] == "fr"
    assert post_json(server, "/api/settings", {"language": "system"})[0] == 200
    trial = json.loads(request(server, "GET", "/api/state")[2])["language_trial"]
    assert (trial["previous"]["setting"], trial["chosen"]["setting"]) == ("fr", "system")
    assert trial_answer(server, trial["id"], "revert") == (200, {"ok": True, "trial": None})    # nothing to reopen
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["settings"]["language"] == "fr" and state["locale"]["language"] == "fr" and state["language_trial"] is None
    asked: list[int] = []
    windowed, _ = make_server(reopen_cb=lambda trial_id: asked.append(trial_id) or True)
    assert post_json(windowed, "/api/settings", {"language": "en"})[0] == 200
    trial = json.loads(request(windowed, "GET", "/api/state")[2])["language_trial"]
    assert trial["phase"] == "reopening" and asked == [trial["id"]] and settings.get("language") == "fr"


def test_a_wrong_answer_to_the_trial_is_still_a_200(make_server: Any, settings: Settings,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """The route raises no error of its own (Python's error words are frozen): a stale id, an unknown action or a body
    that is not {id, action} answers 200 with ok false and changes nothing; only a body that is not JSON is refused, by
    the server's own JSON reader."""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    server, _ = make_server()
    assert trial_answer(server, 1, "keep") == (200, {"ok": False, "trial": None})
    assert post_json(server, "/api/settings", {"language": "fr"})[0] == 200
    trial = server.language_trial.view()
    for body in ({"id": trial["id"] + 1, "action": "keep"}, {"id": trial["id"], "action": "maybe"}, [trial["id"], "keep"], None):
        assert post_json(server, "/api/language/trial", body) == (200, {"ok": False, "trial": trial}), body
    assert request(server, "POST", "/api/language/trial", body=b"{not json")[0] == 400
    assert server.language_trial.view() == trial and settings.get("language") == "system"


def test_the_language_trial_route_needs_the_token_the_right_host_and_the_right_method(
        make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    server, _ = make_server()
    assert post_json(server, "/api/settings", {"language": "fr"})[0] == 200
    trial = server.language_trial.view()
    body = json.dumps({"id": trial["id"], "action": "keep"}).encode("utf-8")
    assert request(server, "POST", "/api/language/trial", body=body, token=False)[0] == 401
    assert request(server, "POST", "/api/language/trial", body=body, host="evil.example:80")[0] == 403
    status, headers, _ = request(server, "GET", "/api/language/trial")
    assert status == 405 and headers["allow"] == "POST"
    assert server.language_trial.view() == trial and settings.get("language") == "system"   # none of them reached the trial


def test_a_settings_body_refused_in_part_starts_no_trial(make_server: Any, settings: Settings,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """The language is offered to the trial after the rest of the body is saved: a body that Settings refuses in part is
    a 400 with no trial started and no window closing behind it."""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    monkeypatch.setitem(server_mod.SETTING_SPECS, "alert_thresholds", server_mod._Spec(lambda value: True, [80]))
    asked: list[int] = []
    server, rec = make_server(reopen_cb=lambda trial_id: asked.append(trial_id) or True)
    status, body = post_json(server, "/api/settings", {"language": "fr", "alert_thresholds": [0]})
    assert status == 400 and "alert_thresholds" in body["error"]
    assert server.language_trial.view() is None and asked == [] and rec.applied == []
    assert settings.get(server_mod.language_trial.TRIAL_KEY) is None and settings.get("language") == "system"


def test_a_server_that_never_started_still_stops_the_trials_timers(webui: Path, settings: Settings,
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """apply_settings runs on servers that are never started (the dev server's --theme, tests): stop() ends the language
    trial's timers before it looks for a listener to shut."""
    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    before = set(threading.enumerate())
    server = ApiServer(lambda: None, settings, refresh_cb=None, update_cb={}, version="t", dev=False, webui_dir=webui)
    assert server.apply_settings({"language": "fr"}) == {"language": "fr"}
    timers = [thread for thread in threading.enumerate() if thread.name == "language-trial" and thread not in before]
    assert server.language_trial.view()["phase"] == "showing" and len(timers) == 1 and timers[0].is_alive()
    server.stop()
    timers[0].join(timeout=5)
    assert not timers[0].is_alive()

# ── Static files ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path, ctype", [
    ("/static/app.js", "text/javascript"),
    ("/static/themes/nostromo.css", "text/css"),
    ("/static/fonts/vt323.ttf", "font/ttf"),
    ("/static/fonts/OFL.txt", "text/plain"),
    ("/static/themes/overseer/parts/plate.webp", "image/webp"),     # #80: Overseer's frame is WebP parts
])
def test_static_files_get_the_right_content_type(make_server: Any, path: str, ctype: str) -> None:
    server, _ = make_server()
    status, headers, body = request(server, "GET", path)
    assert status == 200
    assert headers["content-type"].startswith(ctype)
    assert body


def test_the_overseer_frames_parts_are_served_as_webp_from_the_webui() -> None:
    """#80: the dashboard's case is WebP parts under webui/themes/overseer/parts, which the sheet names by /static/ paths; the
    server sends them as image/webp (with nosniff, a part sent as anything else would not draw), as the real webui has them:
    the case's 115 and the opening's access screen's collar (#81)."""
    assert server_mod._CONTENT_TYPES[".webp"] == "image/webp"
    parts = sorted((server_mod.default_webui_dir() / "themes" / "overseer" / "parts").glob("*.webp"))
    assert len(parts) == 116 and all(part.read_bytes()[8:12] == b"WEBP" for part in parts)


def test_fonts_are_cached_but_webui_files_revalidate(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "GET", "/static/fonts/vt323.ttf")[1]["cache-control"].startswith("public")
    assert request(server, "GET", "/static/app.js")[1]["cache-control"] == "no-cache"


def test_dev_mode_disables_static_caching(make_server: Any) -> None:
    server, _ = make_server(dev=True)
    assert request(server, "GET", "/static/app.js")[1]["cache-control"] == "no-store"


@pytest.mark.parametrize("path", [
    "/static/../secret.txt",
    "/static/..%2fsecret.txt",
    "/static/%2e%2e/secret.txt",
    "/static/%2e%2e%2fsecret.txt",
    "/static/themes/../../secret.txt",
    "/static/./app.js",
    "/static//app.js",
    "/static/app.js/",
    "/static/%2fetc%2fpasswd",
    "/static//etc/passwd",
    "/static/C:/Windows/win.ini",
    "/static/app.js:hidden",
    "/static/themes\\..\\..\\secret.txt",
    "/static/app.js%00.txt",
    "/static/%252e%252e/secret.txt",
    "/static/",
    "/static/themes",
])
def test_static_path_traversal_is_blocked(make_server: Any, path: str) -> None:
    server, _ = make_server()
    status, _headers, body = request(server, "GET", path, token=False)
    assert status == 404
    assert b"outside the webui" not in body


def test_static_post_is_not_allowed(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "POST", "/static/app.js", body=b"{}")[0] == 405


# ── /api/state ─────────────────────────────────────────────────────────────────────

def test_state_payload_encodes_the_monitor_state(make_server: Any) -> None:
    server, _ = make_server()
    status, headers, body = request(server, "GET", "/api/state")
    assert status == 200
    payload = json.loads(body)
    state = payload["state"]
    assert state["status"] == "live"
    assert state["updated_at"] == "2026-10-21T16:12:00.000Z"
    assert state["usage"]["fetched_at"].endswith("Z")
    session = state["usage"]["limits"][0]
    assert session["kind"] == "session" and session["resets_at"].endswith("Z")
    assert session["fraction"] == pytest.approx(0.13)
    assert "raw" not in state["usage"]  # the raw API body never leaves the process
    month = state["windows"]["month"]
    assert month["totals"]["total_tokens"] == 2 + 8 + 96 + 2
    assert month["totals"]["cache_hit_rate"] == pytest.approx(0.96)
    assert payload["version"] == "2.0.0-test"
    assert payload["dev"] is False
    assert payload["model_names"]["claude-opus-5-5"] == "Opus 5.5"
    assert payload["settings"]["theme_id"] == "nostromo"
    assert headers["cache-control"] == "no-cache"


def test_state_etag_gives_304_until_the_state_changes(make_server: Any) -> None:
    server, rec = make_server()
    _, headers, _ = request(server, "GET", "/api/state")
    etag = headers["etag"]
    assert etag.startswith('"') and etag.endswith('"') and not etag.startswith('W/')
    status, headers304, body = request(server, "GET", "/api/state", headers={"If-None-Match": etag})
    assert status == 304 and body == b"" and headers304["etag"] == etag
    assert request(server, "GET", "/api/state", headers={"If-None-Match": '"other", ' + etag})[0] == 304
    assert request(server, "GET", "/api/state", headers={"If-None-Match": "*"})[0] == 304
    rec.state = sample_state(percent=40.0)
    status, headers_new, _ = request(server, "GET", "/api/state", headers={"If-None-Match": etag})
    assert status == 200 and headers_new["etag"] != etag


def test_state_is_null_before_the_first_fetch(make_server: Any) -> None:
    server, rec = make_server()
    rec.state = None
    payload = json.loads(request(server, "GET", "/api/state")[2])
    assert payload["state"] is None
    assert payload["model_names"] == {}


def test_state_reports_the_theme_and_update_info(make_server: Any, themes_module: types.ModuleType,
                                                 startup_fake: dict[str, Any]) -> None:
    server, _ = make_server(update_cb={"check": lambda: None, "info": lambda: {"version": "2.1.0"}})
    payload = json.loads(request(server, "GET", "/api/state")[2])
    assert payload["theme"]["id"] == "nostromo"
    assert payload["theme"]["variant"] == "amber"
    assert payload["theme"]["mode"] == "dark"
    assert payload["theme"]["css_vars"]["--bg"] == "#090909"
    assert payload["update"] == {"available": True, "version": "2.1.0", "url": None, "can_self_update": False,
                                 "skipped": False, "info": {"version": "2.1.0"}, "skip_version": ""}
    assert payload["settings"]["launch_on_startup"] is False


def test_state_survives_a_broken_update_info_getter(make_server: Any, themes_module: types.ModuleType) -> None:
    def broken() -> None:
        raise RuntimeError("network down")

    server, _ = make_server(update_cb={"info": broken})
    status, _, body = request(server, "GET", "/api/state")
    assert status == 200
    block = json.loads(body)["update"]
    assert block == NO_UPDATE                 # a complete block, not a half one: the page reads every key


# ── The update block of /api/state: what the dashboard's banner and Settings page read ───────────────────

UPDATE_KEYS = {"available", "version", "url", "can_self_update", "skipped", "info", "skip_version"}
RELEASE_PAGE = "https://github.com/Godimas101/claude-usage-monitor/releases/tag/v2.1.0"
NO_UPDATE = {"available": False, "version": None, "url": None, "can_self_update": False, "skipped": False,
             "info": None, "skip_version": ""}


def update_block(make_server: Any, info: Any) -> dict[str, Any]:
    """The ``update`` block of /api/state when the app's info callback answers ``info``."""
    server, _ = make_server(update_cb={"info": lambda: info})
    return json.loads(request(server, "GET", "/api/state")[2])["update"]


def test_the_update_block_carries_what_the_banner_needs(make_server: Any) -> None:
    info = {"version": "2.1.0", "tag": "v2.1.0", "url": RELEASE_PAGE, "can_self_update": True, "notes": "Faster.",
            "asset_url": "https://github.com/Godimas101/claude-usage-monitor/releases/download/v2.1.0/Setup.exe",
            "asset_digest": "sha256:" + "a" * 64}
    block = update_block(make_server, info)
    assert set(block) == UPDATE_KEYS
    assert block == {"available": True, "version": "2.1.0", "url": RELEASE_PAGE, "can_self_update": True,
                     "skipped": False, "info": info, "skip_version": ""}


def test_no_known_release_is_a_complete_block_of_nothing(make_server: Any) -> None:
    assert update_block(make_server, None) == NO_UPDATE
    server, _ = make_server(update_cb={})                    # the dev server and the tests that give no info callback
    assert json.loads(request(server, "GET", "/api/state")[2])["update"] == NO_UPDATE


def test_a_skipped_version_is_marked_skipped_and_a_newer_one_is_not(make_server: Any, settings: Settings) -> None:
    settings.set("skip_version", "2.1.0")
    skipped = update_block(make_server, {"version": "2.1.0", "url": RELEASE_PAGE})
    assert skipped["available"] is True and skipped["skipped"] is True and skipped["skip_version"] == "2.1.0"
    newer = update_block(make_server, {"version": "2.2.0", "url": RELEASE_PAGE})
    assert newer["available"] is True and newer["skipped"] is False and newer["skip_version"] == "2.1.0"
    # The banner shows when `available and not skipped`; Settings keeps its Install and Skip buttons while `available`.


@pytest.mark.parametrize("version", ["2.1.0<script>", "2.1.0 ", " 2.1.0", "x" * 41, "", ".1.0", "2.1.0\n", "2,1", 5, None, ["2.1.0"]])
def test_a_version_that_is_not_plain_is_not_passed_to_the_page(make_server: Any, settings: Settings, version: Any) -> None:
    if isinstance(version, str):
        settings.set("skip_version", version)                # even a skipped odd version is not "skipped": it is not a version
    block = update_block(make_server, {"version": version, "url": RELEASE_PAGE})
    assert block["version"] is None and block["skipped"] is False
    assert block["url"] == RELEASE_PAGE                      # the address is judged on its own


@pytest.mark.parametrize("version", ["2.1.0", "10.0.12", "3.0.0-rc.1", "2.1.0+build.5", "v2.1.0", "x" * 40])
def test_plain_versions_pass(version: str) -> None:
    assert server_mod.plain_version(version) == version


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "http://github.com/Godimas101/claude-usage-monitor/releases/tag/v2.1.0",
    "https://evil.example/Godimas101/claude-usage-monitor", "https://github.com.evil.example/x",
    "https://github.com@evil.example/x", "https://github.com/", "https://github.com/a b", "https://github.com/a\nb",
    "https://github.com/x?next=https://evil.example", "https://github.com/x#frag", "https://github.com/" + "a" * 301,
    "https://GITHUB.com/x", "//github.com/x", "", 5, None, ["https://github.com/x"],
])
def test_a_release_address_that_is_not_a_plain_github_page_is_not_passed_to_the_page(make_server: Any, url: Any) -> None:
    block = update_block(make_server, {"version": "2.1.0", "url": url})
    assert block["url"] is None and block["version"] == "2.1.0"


@pytest.mark.parametrize(("flag", "expected"), [(True, True), (False, False), ("yes", False), (1, False), (None, False)])
def test_only_a_real_true_means_the_update_installs_in_place(make_server: Any, flag: Any, expected: bool) -> None:
    assert update_block(make_server, {"version": "2.1.0", "can_self_update": flag})["can_self_update"] is expected


@pytest.mark.parametrize("info", [{}, "2.1.0", ["2.1.0"], 5, {"version": {"x": 1}}])
def test_an_info_that_is_not_a_release_still_gives_a_complete_block(make_server: Any, info: Any) -> None:
    block = update_block(make_server, info)
    assert set(block) == UPDATE_KEYS and block["version"] is None and block["url"] is None
    assert block["can_self_update"] is False and block["skipped"] is False


def test_the_update_block_changes_the_etag_when_a_release_is_found(make_server: Any) -> None:
    """The dashboard polls with If-None-Match: finding a release has to reach it as a new answer, not a 304."""
    found: list[Any] = [None]
    server, _ = make_server(update_cb={"info": lambda: found[0]})
    first = request(server, "GET", "/api/state")[1]["etag"]
    found[0] = {"version": "2.1.0", "url": RELEASE_PAGE}
    status, headers, _ = request(server, "GET", "/api/state", headers={"If-None-Match": first})
    assert status == 200 and headers["etag"] != first


def test_the_notified_version_is_the_apps_own_business(make_server: Any, settings: Settings) -> None:
    """The toast bookkeeping lives in the settings file, not in the API: the page can neither read nor write it."""
    server, _ = make_server()
    settings.set("notified_version", "2.1.0")
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert "notified_version" not in state["settings"] and "notified_version" not in server_mod.SETTING_SPECS
    status, body = post_json(server, "/api/settings", {"notified_version": "9.9.9"})
    assert status == 400 and "unknown setting" in body["error"]
    assert settings.get("notified_version") == "2.1.0"


def test_state_theme_is_null_when_the_loader_is_missing(make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "usage_monitor.themes", None)  # import raises ImportError
    server, _ = make_server()
    status, _, body = request(server, "GET", "/api/state")
    assert status == 200 and json.loads(body)["theme"] is None


def test_theme_view_reports_which_optional_assets_ship(make_server: Any, themes_module: types.ModuleType) -> None:
    server, _ = make_server()
    theme = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    assert theme["assets"] == {"css": True, "js": False}  # the fixture ships nostromo.css only
    themes = json.loads(request(server, "GET", "/api/themes")[2])["themes"]
    assert {t["id"]: t["assets"]["css"] for t in themes} == {"nostromo": True, "night_city": False, "gates": False}


def test_settings_view_has_defaults_for_unset_keys(make_server: Any, themes_module: types.ModuleType) -> None:
    server, _ = make_server()
    settings_view = json.loads(request(server, "GET", "/api/state")[2])["settings"]
    assert settings_view["poll_interval_ms"] == 900_000
    assert settings_view["show_scoped_rows"] == "auto"
    assert settings_view["billing_day"] is None
    assert settings_view["dashboard_bounds"] is None
    assert settings_view["dashboard_prefs"] is None
    assert set(settings_view) == set(server_mod.SETTING_SPECS)


# ── /api/themes ─────────────────────────────────────────────────────────────────────

def test_themes_endpoint_lists_every_theme_with_variants_and_tokens(make_server: Any,
                                                                   themes_module: types.ModuleType) -> None:
    server, _ = make_server()
    status, _, body = request(server, "GET", "/api/themes")
    assert status == 200
    themes = json.loads(body)["themes"]
    assert [t["id"] for t in themes] == ["nostromo", "night_city", "gates"]
    nostromo, gates = themes[0], themes[2]
    assert nostromo["name"] == "Nostromo"
    assert nostromo["default_variant"] == "amber"
    assert nostromo["modes"] == []
    assert nostromo["variants"][0]["css_vars"]["--accent"] == "#ffb300"
    assert gates["modes"] == ["dark", "light", "system"]
    assert {v["accent"] for v in gates["variants"]} == {"system", "blue"}


def test_the_picker_shows_the_live_accent_of_the_system_variants(make_server: Any,
                                                              themes_module: types.ModuleType) -> None:
    server, _ = make_server()
    gates = json.loads(request(server, "GET", "/api/themes")[2])["themes"][2]
    by_id = {v["id"]: v for v in gates["variants"]}
    for variant_id in ("system-dark", "system-light"):
        assert by_id[variant_id]["colors"]["accent"] == LIVE_ACCENT
        assert by_id[variant_id]["css_vars"]["--accent"] == LIVE_ACCENT
    assert by_id["blue-dark"]["colors"]["accent"] == "#ffb300"             # a fixed accent stays as shipped
    nostromo = json.loads(request(server, "GET", "/api/themes")[2])["themes"][0]
    assert nostromo["variants"][0]["colors"]["accent"] == "#ffb300"


def test_themes_endpoint_is_503_without_the_loader(make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "usage_monitor.themes", None)
    server, _ = make_server()
    assert request(server, "GET", "/api/themes")[0] == 503


# ── POST /api/settings: accepted and rejected values ───────────────────────────────

ACCEPTED: list[dict[str, Any]] = [
    {"show_floating": False},
    {"show_taskbar": True, "float_transparent_bg": True, "float_text_fx": False},
    {"taskbar_transparent_bg": True, "taskbar_text_fx": False},
    {"poll_interval_ms": 60_000},
    {"poll_interval_ms": 3_600_000},
    {"show_scoped_rows": "always"},
    {"show_scoped_rows": "never"},
    {"hide_floating_in_fullscreen": True},
    {"billing_day": 1},
    {"billing_day": 31},
    {"billing_day": None},
    {"plan_price_override": 0.01},
    {"plan_price_override": 10_000},
    {"plan_price_override": 99.5},
    {"plan_price_override": 100},
    {"plan_price_override": None},
    {"reduce_motion": True},
    {"check_updates": False},
    {"alerts_enabled": False},
    {"alert_thresholds": [50]},
    {"alert_thresholds": [80, 90, 100]},
    {"alert_thresholds": [1, 2, 3, 4, 5]},
    {"alert_thresholds": [100, 25]},
    {"alert_on_threshold": False, "alert_on_reset": False, "alert_on_credits": False},
    {"alert_quiet_hours": {"start": "22:00", "end": "07:00"}},
    {"alert_quiet_hours": {"start": "00:00", "end": "23:59"}},
    {"alert_quiet_hours": None},
    {"dashboard_bounds": {"x": -1200, "y": 40, "w": 1200, "h": 780}},
    {"dashboard_bounds": None},
    {"dashboard_prefs": {"costWindow": "week", "efficiencyWindow": "all", "folderMode": "launch", "calMetric": "tokens",
                         "matrixMetric": "requests"}},
    {"dashboard_prefs": {"costWindow": "session"}},
    {"dashboard_prefs": {"overviewScope": "session"}},
    {"dashboard_prefs": {"overviewScope": "scoped", "costWindow": "cycle"}},
    {"dashboard_prefs": {}},
    {"dashboard_prefs": None},
    {"theme_id": "gates", "theme_variant": "blue-light", "theme_mode": "light"},
    {"theme_id": "gates", "theme_variant": "blue", "theme_mode": "system"},
    {"theme_id": "night_city", "theme_variant": "cyan"},
    {"theme_variant": "green"},
    {"launch_on_startup": True},
]

REJECTED: list[tuple[str, bytes]] = [
    ("unknown key", b'{"no_such_setting": 1}'),
    ("unknown key from the file", b'{"settings_version": 9}'),
    ("poll below minimum", b'{"poll_interval_ms": 59999}'),
    ("poll above maximum", b'{"poll_interval_ms": 3600001}'),
    ("poll as string", b'{"poll_interval_ms": "900000"}'),
    ("poll as bool", b'{"poll_interval_ms": true}'),
    ("poll as float", b'{"poll_interval_ms": 900000.5}'),
    ("bool as int", b'{"show_floating": 1}'),
    ("bool as string", b'{"reduce_motion": "yes"}'),
    ("scoped rows choice", b'{"show_scoped_rows": "sometimes"}'),
    ("billing day zero", b'{"billing_day": 0}'),
    ("billing day 32", b'{"billing_day": 32}'),
    ("billing day float", b'{"billing_day": 1.5}'),
    ("billing day bool", b'{"billing_day": true}'),
    ("billing day string", b'{"billing_day": "15"}'),
    ("price zero", b'{"plan_price_override": 0}'),
    ("price negative", b'{"plan_price_override": -1}'),
    ("price too high", b'{"plan_price_override": 10001}'),
    ("price NaN", b'{"plan_price_override": NaN}'),
    ("price infinity", b'{"plan_price_override": Infinity}'),
    ("price as string", b'{"plan_price_override": "100"}'),
    ("price bool", b'{"plan_price_override": true}'),
    ("the old notifications key is gone", b'{"notifications_enabled": false}'),
    ("alerts switch as int", b'{"alerts_enabled": 1}'),
    ("alerts switch as string", b'{"alerts_enabled": "yes"}'),
    ("alert kind as null", b'{"alert_on_reset": null}'),
    ("thresholds empty", b'{"alert_thresholds": []}'),
    ("thresholds six", b'{"alert_thresholds": [10, 20, 30, 40, 50, 60]}'),
    ("threshold zero", b'{"alert_thresholds": [0, 50]}'),
    ("threshold 101", b'{"alert_thresholds": [101]}'),
    ("threshold repeated", b'{"alert_thresholds": [80, 80]}'),
    ("threshold fractional", b'{"alert_thresholds": [80.5]}'),
    ("threshold as string", b'{"alert_thresholds": ["80"]}'),
    ("threshold as bool", b'{"alert_thresholds": [true]}'),
    ("threshold nested", b'{"alert_thresholds": [[80]]}'),
    ("thresholds not a list", b'{"alert_thresholds": 80}'),
    ("thresholds as text", b'{"alert_thresholds": "80,90"}'),
    ("thresholds null", b'{"alert_thresholds": null}'),
    ("quiet hours missing end", b'{"alert_quiet_hours": {"start": "22:00"}}'),
    ("quiet hours hour 25", b'{"alert_quiet_hours": {"start": "25:00", "end": "07:00"}}'),
    ("quiet hours short hour", b'{"alert_quiet_hours": {"start": "22:00", "end": "7:00"}}'),
    ("quiet hours seconds", b'{"alert_quiet_hours": {"start": "22:00:00", "end": "07:00"}}'),
    ("quiet hours extra key", b'{"alert_quiet_hours": {"start": "22:00", "end": "07:00", "tz": "x"}}'),
    ("quiet hours as text", b'{"alert_quiet_hours": "22:00-07:00"}'),
    ("quiet hours as list", b'{"alert_quiet_hours": ["22:00", "07:00"]}'),
    ("unknown theme id", b'{"theme_id": "unknown"}'),
    ("theme id with path", b'{"theme_id": "../evil"}'),
    ("mode not allowed", b'{"theme_mode": "neon"}'),
    ("variant from another theme", b'{"theme_id": "gates", "theme_variant": "amber"}'),
    ("variant unknown for nostromo", b'{"theme_variant": "red"}'),
    ("bounds too small", b'{"dashboard_bounds": {"x": 0, "y": 0, "w": 100, "h": 100}}'),
    ("bounds missing a key", b'{"dashboard_bounds": {"x": 0, "y": 0, "w": 1200}}'),
    ("bounds extra key", b'{"dashboard_bounds": {"x": 0, "y": 0, "w": 1200, "h": 780, "z": 1}}'),
    ("bounds as float", b'{"dashboard_bounds": {"x": 0.5, "y": 0, "w": 1200, "h": 780}}'),
    ("bounds off screen", b'{"dashboard_bounds": {"x": 90000, "y": 0, "w": 1200, "h": 780}}'),
    ("choices with an unknown name", b'{"dashboard_prefs": {"nerdsWindow": "week"}}'),
    ("a choice with an unknown value", b'{"dashboard_prefs": {"costWindow": "year"}}'),
    ("a choice that is not text", b'{"dashboard_prefs": {"calMetric": 1}}'),
    ("an Overview sub-tab that is not one of its four", b'{"dashboard_prefs": {"overviewScope": "fable"}}'),
    ("an Overview sub-tab by its word", b'{"dashboard_prefs": {"overviewScope": "5H"}}'),
    ("choices as a list", b'{"dashboard_prefs": ["cost"]}'),
    ("choices as text", b'{"dashboard_prefs": "week"}'),
    ("not an object", b'[1, 2]'),
    ("bare string", b'"hello"'),
    ("invalid json", b'{"show_floating": '),
    ("not utf-8", b'{"show_floating": \xff}'),
    ("empty body is null", b''),
]


@pytest.mark.parametrize("payload", ACCEPTED, ids=lambda p: ",".join(sorted(p)))
def test_settings_accepts_valid_values(make_server: Any, themes_module: types.ModuleType,
                                       startup_fake: dict[str, Any], payload: dict[str, Any]) -> None:
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", payload)
    assert status == 200, body
    assert body["ok"] is True
    assert set(body["applied"]) == set(payload)
    assert rec.applied and set(rec.applied[-1]) == set(payload)


@pytest.mark.parametrize("label, raw", REJECTED, ids=[label for label, _ in REJECTED])
def test_settings_rejects_invalid_values_with_400(make_server: Any, themes_module: types.ModuleType,
                                                  startup_fake: dict[str, Any], label: str, raw: bytes) -> None:
    server, rec = make_server()
    status, _headers, body = request(server, "POST", "/api/settings", body=raw)
    assert status == 400, label
    assert "error" in json.loads(body)
    assert rec.applied == []


def test_a_bad_key_in_a_batch_applies_nothing(make_server: Any, settings: Settings,
                                              themes_module: types.ModuleType) -> None:
    server, rec = make_server()
    status, _ = post_json(server, "/api/settings", {"show_floating": False, "poll_interval_ms": 5})
    assert status == 400
    assert settings.get("show_floating") is True
    assert rec.applied == []


def test_settings_persist_to_the_settings_object(make_server: Any, settings: Settings,
                                                 themes_module: types.ModuleType) -> None:
    server, _ = make_server()
    post_json(server, "/api/settings", {"billing_day": 14, "dashboard_bounds": {"x": 5, "y": 6, "w": 1200, "h": 780}})
    assert settings.get("billing_day") == 14
    assert settings.get("dashboard_bounds") == {"x": 5, "y": 6, "w": 1200, "h": 780}


def test_empty_settings_object_is_a_no_op(make_server: Any) -> None:
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {})
    assert status == 200 and body["applied"] == {}
    assert rec.applied == []


def test_oversized_body_is_rejected_with_413(make_server: Any) -> None:
    server, _ = make_server()
    padding = "x" * (64 * 1024)
    status, headers, _ = request(server, "POST", "/api/settings",
                                 body=json.dumps({"skip_version": padding}).encode("utf-8"))
    assert status == 413
    assert headers.get("connection", "").lower() == "close"


def test_a_refused_request_with_a_body_still_reads_its_reply(make_server: Any) -> None:
    """A wrong host or token is refused before the body is read. Windows resets a connection that closes with unread
    bytes in it, and the reset could reach the client before the 403 did (the v2.2 release rehearsal saw it), so the
    server reads what is left of the body first."""
    server, _ = make_server()
    body = b'{"pad": "' + b"x" * 60_000 + b'"}'
    for _ in range(10):
        assert request(server, "POST", "/api/settings", body=body, host="evil.example:80")[0] == 403
        assert request(server, "POST", "/api/settings", body=body, token=False)[0] == 401


def test_a_refused_request_leaves_a_kept_alive_connection_clean(make_server: Any) -> None:
    server, _ = make_server()
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    try:
        conn.request("POST", "/api/refresh", body=b'{"pad": "' + b"z" * 1000 + b'"}',
                     headers={"Content-Type": "application/json"})    # no token: refused before the body is read
        first = conn.getresponse()
        first.read()
        assert first.status == 401 and (first.getheader("Connection") or "").lower() != "close"
        sock = conn.sock
        conn.request("GET", "/api/state", headers={TOKEN_HEADER: server.token})
        second = conn.getresponse()
        second.read()
        assert second.status == 200 and conn.sock is sock   # the same connection, not a body read as a request
    finally:
        conn.close()


def test_a_refused_request_whose_body_never_comes_is_answered_and_closed(make_server: Any,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server_mod, "DRAIN_TIMEOUT_S", 0.2)
    server, _ = make_server()
    with socket.create_connection(("127.0.0.1", server.port), timeout=5) as sock:
        sock.sendall(b"POST /api/refresh HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Length: 1000\r\n\r\n{}" % server.port)
        started = time.monotonic()
        reply = b""
        while b"\r\n\r\n" not in reply:
            chunk = sock.recv(4096)
            if not chunk:
                break
            reply += chunk
    assert reply.startswith(b"HTTP/1.1 401")
    assert b"connection: close" in reply.lower()   # the stream is in an unknown state, so it is not kept
    assert time.monotonic() - started < 3


def test_settings_listener_failure_does_not_fail_the_request(make_server: Any,
                                                             themes_module: types.ModuleType) -> None:
    def broken(applied: dict[str, Any]) -> None:
        raise RuntimeError("app hook broke")

    server, _ = make_server(on_settings_applied=broken)
    status, body = post_json(server, "/api/settings", {"reduce_motion": True})
    assert status == 200 and body["settings"]["reduce_motion"] is True


def test_launch_on_startup_delegates_to_the_run_entry(make_server: Any, startup_fake: dict[str, Any]) -> None:
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {"launch_on_startup": True})
    assert status == 200
    assert startup_fake["calls"] == [True]
    assert body["settings"]["launch_on_startup"] is True
    assert rec.applied[-1] == {"launch_on_startup": True}


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The real startup logic over a recording stand-in for the Run entry: any registry access shows up."""
    log: dict[str, Any] = {"value": '"C:/installed/ClaudeUsageMonitor.exe"', "reads": 0, "writes": [], "deletes": 0}

    def read() -> str | None:
        log["reads"] += 1
        return log["value"]

    def write(command: str) -> None:
        log["writes"].append(command)
        log["value"] = command

    def delete() -> None:
        log["deletes"] += 1
        log["value"] = None

    monkeypatch.setattr(startup, "is_enabled", REAL_IS_ENABLED)
    monkeypatch.setattr(startup, "set_enabled", REAL_SET_ENABLED)
    monkeypatch.setattr(startup, "_read_value", read)
    monkeypatch.setattr(startup, "_write_value", write)
    monkeypatch.setattr(startup, "_delete_value", delete)
    return log


def test_a_dev_server_never_touches_the_run_entry(make_server: Any, registry: dict[str, Any]) -> None:
    """A dev instance shares the entry's name with the installed copy: switching it off used to delete
    the installed copy's sign-in entry, and switching it on repointed the entry at the source tree."""
    server, rec = make_server(dev=True)
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["settings"]["launch_on_startup"] is False            # not the installed copy's entry

    status, body = post_json(server, "/api/settings", {"launch_on_startup": True})
    assert status == 200 and body["settings"]["launch_on_startup"] is True
    assert json.loads(request(server, "GET", "/api/state")[2])["settings"]["launch_on_startup"] is True
    status, body = post_json(server, "/api/settings", {"launch_on_startup": False})
    assert status == 200 and body["settings"]["launch_on_startup"] is False
    assert rec.applied == [{"launch_on_startup": True}, {"launch_on_startup": False}]

    assert registry["reads"] == 0 and registry["writes"] == [] and registry["deletes"] == 0
    assert registry["value"] == '"C:/installed/ClaudeUsageMonitor.exe"'


def test_a_dev_server_still_applies_the_other_settings_beside_the_switch(
    make_server: Any, settings: Settings, registry: dict[str, Any],
) -> None:
    server, _ = make_server(dev=True)
    status, body = post_json(server, "/api/settings", {"launch_on_startup": True, "reduce_motion": True})
    assert status == 200 and set(body["applied"]) == {"launch_on_startup", "reduce_motion"}
    assert settings.get("reduce_motion") is True
    assert settings.get("launch_on_startup", None) is None            # the switch is never written to the file
    assert registry["writes"] == [] and registry["reads"] == 0


def test_a_normal_server_does_write_the_run_entry(make_server: Any, registry: dict[str, Any]) -> None:
    """The control for the dev test above: the same requests do reach the entry when dev is off."""
    server, _ = make_server(dev=False)
    assert json.loads(request(server, "GET", "/api/state")[2])["settings"]["launch_on_startup"] is True
    assert post_json(server, "/api/settings", {"launch_on_startup": True})[0] == 200
    assert registry["writes"] == [startup.command_line()]
    assert post_json(server, "/api/settings", {"launch_on_startup": False})[0] == 200
    assert registry["deletes"] == 1 and registry["value"] is None


def test_a_theme_switch_without_a_variant_stores_the_new_themes_default(
    make_server: Any, settings: Settings, themes_module: types.ModuleType,
) -> None:
    """The stored variant belongs to the old theme, so the id alone used to be a 400. The dashboard sends the
    new theme's default with the id; an API caller that sends only the id gets the same."""
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {"theme_id": "night_city"})
    assert status == 200, body
    assert body["applied"] == {"theme_id": "night_city", "theme_variant": "cyan"}
    assert (settings.get("theme_id"), settings.get("theme_variant")) == ("night_city", "cyan")
    assert rec.applied[-1] == {"theme_id": "night_city", "theme_variant": "cyan"}

    status, body = post_json(server, "/api/settings", {"theme_id": "gates"})
    assert status == 200 and body["applied"] == {"theme_id": "gates", "theme_variant": "system"}   # the bare accent

    status, body = post_json(server, "/api/settings", {"theme_id": "nostromo"})
    assert status == 200 and body["applied"] == {"theme_id": "nostromo", "theme_variant": "amber"}


def test_posting_the_current_theme_again_keeps_its_variant(make_server: Any, settings: Settings,
                                                          themes_module: types.ModuleType) -> None:
    settings.update({"theme_id": "nostromo", "theme_variant": "green"})
    server, _ = make_server()
    status, body = post_json(server, "/api/settings", {"theme_id": "nostromo"})
    assert status == 200 and body["applied"] == {"theme_id": "nostromo"}
    assert settings.get("theme_variant") == "green"


@pytest.mark.parametrize("sent, stored", [
    ({"theme_id": "gates", "theme_variant": "blue-dark"}, {"theme_variant": "blue", "theme_mode": "dark"}),
    ({"theme_id": "gates", "theme_variant": "blue-light"}, {"theme_variant": "blue", "theme_mode": "light"}),
    ({"theme_id": "gates", "theme_variant": "system-light"}, {"theme_variant": "system", "theme_mode": "light"}),
    ({"theme_id": "gates", "theme_variant": "blue-dark", "theme_mode": "light"},
     {"theme_variant": "blue", "theme_mode": "light"}),                       # a mode sent with it wins over the id's
    ({"theme_id": "gates", "theme_variant": "blue"}, {"theme_variant": "blue"}),   # a bare accent invents no mode
    ({"theme_id": "gates", "theme_variant": "system"}, {"theme_variant": "system"}),
])
def test_a_whole_gates_variant_id_is_stored_as_accent_and_mode(
    make_server: Any, settings: Settings, themes_module: types.ModuleType,
    sent: dict[str, Any], stored: dict[str, Any],
) -> None:
    """resolve() reads only bare accents and takes the mode from theme_mode, so "blue-light" was accepted and
    then silently ignored (the theme fell back to the system accent)."""
    server, _ = make_server()
    status, body = post_json(server, "/api/settings", sent)
    assert status == 200, body
    for key, value in stored.items():
        assert settings.get(key) == value, key
    assert body["applied"]["theme_variant"] == stored["theme_variant"]
    assert ("theme_mode" in body["applied"]) == ("theme_mode" in stored)


def test_a_whole_variant_id_alone_is_checked_against_the_stored_theme(
    make_server: Any, settings: Settings, themes_module: types.ModuleType,
) -> None:
    settings.update({"theme_id": "gates", "theme_variant": "system"})
    server, _ = make_server()
    assert post_json(server, "/api/settings", {"theme_variant": "teal-dark"})[0] == 400        # not in the fake's Gates
    status, body = post_json(server, "/api/settings", {"theme_variant": "blue-light"})
    assert status == 200 and body["applied"] == {"theme_variant": "blue", "theme_mode": "light"}


def test_launch_on_startup_failure_is_a_500_and_changes_nothing(make_server: Any, settings: Settings,
                                                                startup_fake: dict[str, Any]) -> None:
    startup_fake["fail"] = True
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {"launch_on_startup": True, "reduce_motion": True})
    assert status == 500
    assert settings.get("reduce_motion", False) is False
    assert rec.applied == []


def test_theme_check_needs_the_loader(make_server: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "usage_monitor.themes", None)
    server, _ = make_server()
    status, body = post_json(server, "/api/settings", {"theme_id": "gates"})
    assert status == 503 and body["error"]


# ── Other POST endpoints ────────────────────────────────────────────────────────────

def test_refresh_calls_the_callback(make_server: Any) -> None:
    server, rec = make_server()
    assert request(server, "POST", "/api/refresh")[0] == 200
    assert rec.calls == ["refresh"]
    assert request(server, "POST", "/api/refresh", token=False)[0] == 401


def test_refresh_without_a_callback_is_501(make_server: Any) -> None:
    server, _ = make_server(refresh_cb=None)
    assert request(server, "POST", "/api/refresh")[0] == 501


@pytest.mark.parametrize("operation", ["check", "apply", "skip"])
def test_update_operations_call_their_callbacks(make_server: Any, operation: str) -> None:
    server, rec = make_server()
    status, _, body = request(server, "POST", f"/api/update/{operation}")
    assert status == 200 and json.loads(body)["ok"] is True
    assert rec.calls == [operation]


def test_update_unknown_operation_is_404_and_wrong_verb_is_405(make_server: Any) -> None:
    server, _ = make_server()
    assert request(server, "POST", "/api/update/install")[0] == 404
    status, headers, _ = request(server, "GET", "/api/update/check")
    assert status == 405 and headers["allow"] == "POST"


def test_update_callback_failure_is_a_500_without_details(make_server: Any) -> None:
    def boom() -> None:
        raise RuntimeError("secret path C:/private")

    server, _ = make_server(update_cb={"check": boom})
    status, _, body = request(server, "POST", "/api/update/check")
    assert status == 500
    assert b"private" not in body


# ── The update's status: GET /api/update/status (#58) ─────────────────────────────

def running_record(**changes: Any) -> dict[str, Any]:
    """update_check.UpdateProgress.snapshot() of a download at 20 %."""
    record: dict[str, Any] = {"phase": "downloading", "version": "2.4.0", "done": 4404020, "total": 22020096,
                              "age_s": 3.2, "idle_s": 0.1, "stalled": False, "reason": None, "failed_in": None,
                              "http_status": None, "limit_mb": 512, "timeout_s": 60}
    record.update(changes)
    return record


IDLE_STATUS = {"phase": "idle", "version": None, "done": 0, "total": None, "age_s": 0.0, "idle_s": 0.0,
               "stalled": False, "reason": None, "failed_in": None, "http_status": None, "limit_mb": None,
               "timeout_s": None}


def test_update_status_answers_the_record(make_server: Any) -> None:
    server, _ = make_server(update_status=lambda: running_record(token="secret C:/private"))
    status, headers, body = request(server, "GET", "/api/update/status")
    assert status == 200 and headers["content-type"].startswith("application/json")
    assert headers["cache-control"] == "no-store"
    assert json.loads(body) == running_record()                     # the known keys, nothing else
    assert b"private" not in body


def test_update_status_passes_the_updaters_own_record_as_it_is(make_server: Any) -> None:
    import update_check

    progress = update_check.UpdateProgress(clock=lambda: 50.0)
    progress.begin("2.4.0")
    progress.received(22020096, 22020096)
    progress.phase("checking")
    progress.fail(update_check.UpdateDigestMismatch("the downloaded installer does not match the release's SHA-256"))
    server, _ = make_server(update_status=progress.snapshot)
    answer = json.loads(request(server, "GET", "/api/update/status")[2])
    assert answer == progress.snapshot()
    assert (answer["phase"], answer["reason"], answer["failed_in"]) == ("failed", "digest", "checking")


def test_update_status_needs_the_token_and_the_host(make_server: Any) -> None:
    asked: list[int] = []
    server, _ = make_server(update_status=lambda: (asked.append(1), running_record())[1])
    assert request(server, "GET", "/api/update/status", token=False)[0] == 401
    assert request(server, "GET", "/api/update/status", headers={TOKEN_HEADER: "wrong"})[0] == 401
    assert request(server, "GET", "/api/update/status", host="evil.example:80")[0] == 403
    assert asked == []                                                # refused before the record is read
    assert request(server, "GET", "/api/update/status")[0] == 200 and asked == [1]


def test_update_status_is_get_only_and_501_without_a_source(make_server: Any) -> None:
    server, rec = make_server(update_status=running_record)
    status, headers, _ = request(server, "POST", "/api/update/status")
    assert status == 405 and headers["allow"] == "GET"
    assert request(server, "GET", "/api/update/status")[0] == 200
    status, headers, _ = request(server, "GET", "/api/update/check")  # the operations are still POST only
    assert status == 405 and headers["allow"] == "POST"
    assert rec.calls == []
    bare, _ = make_server()
    status, _, body = request(bare, "GET", "/api/update/status")
    assert status == 501 and json.loads(body) == {"error": "update status is not available", "code": "update_status_unavailable"}


def test_update_status_while_idle(make_server: Any) -> None:
    import update_check

    server, _ = make_server(update_status=update_check.UpdateProgress().snapshot)
    status, _, body = request(server, "GET", "/api/update/status")
    assert status == 200
    assert json.loads(body) == dict(IDLE_STATUS, limit_mb=512, timeout_s=60)


@pytest.mark.parametrize(("record", "expected"), [
    (running_record(version="<img src=x onerror=alert(1)>"), running_record(version=None)),
    (running_record(version="v 2"), running_record(version=None)),
    (running_record(phase="exploding"), IDLE_STATUS),
    (running_record(phase=["downloading"]), IDLE_STATUS),
    ("downloading", IDLE_STATUS),
    (None, IDLE_STATUS),
    (running_record(done=True, total=False, age_s=True, idle_s=float("nan")),
     running_record(done=0, total=None, age_s=0.0, idle_s=0.0)),
    (running_record(done=-1, total=2 ** 60, idle_s=-3, age_s=float("inf")),
     running_record(done=0, total=None, idle_s=0.0, age_s=0.0)),
    (running_record(done="4404020", total=22020096.0), running_record(done=0, total=None)),
    (running_record(age_s=3.24999, idle_s=7), running_record(age_s=3.2, idle_s=7.0)),
    (running_record(stalled="yes"), running_record(stalled=False)),
    (running_record(stalled=1), running_record(stalled=False)),
    (running_record(phase="failed", reason="rm -rf", failed_in="idle", http_status=999),
     running_record(phase="failed")),
    (running_record(phase="failed", reason="http", failed_in="downloading", http_status=True),
     running_record(phase="failed", reason="http", failed_in="downloading")),
    (running_record(phase="failed", reason="http", failed_in="downloading", http_status=404),
     running_record(phase="failed", reason="http", failed_in="downloading", http_status=404)),
    (running_record(limit_mb="512", timeout_s=-60), running_record(limit_mb=None, timeout_s=None)),
])
def test_update_status_lets_only_plain_versions_and_known_codes_out(make_server: Any, record: Any,
                                                                    expected: dict[str, Any]) -> None:
    server, _ = make_server(update_status=lambda: record)
    status, _, body = request(server, "GET", "/api/update/status")
    assert status == 200 and json.loads(body) == expected


def test_a_status_source_that_fails_is_a_500_without_details(make_server: Any,
                                                             caplog: pytest.LogCaptureFixture) -> None:
    def boom() -> dict[str, Any]:
        raise RuntimeError("secret path C:/private")

    server, _ = make_server(update_status=boom)
    with caplog.at_level(logging.ERROR):
        status, _, body = request(server, "GET", "/api/update/status")
    assert status == 500 and json.loads(body) == {"error": "update status failed", "code": "update_status_failed"}
    assert b"private" not in body
    assert "update status failed" in caplog.text                      # logged, with its traceback, for the owner


def test_bad_json_error_does_not_echo_the_body(make_server: Any) -> None:
    server, _ = make_server()
    status, _, body = request(server, "POST", "/api/settings", body=b'{"secret_token": "abc123"')
    assert status == 400
    assert b"abc123" not in body


def test_real_theme_loader_serves_the_shipped_themes(make_server: Any,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Runs against the shipped loader and JSON files, not the fake."""
    monkeypatch.delitem(sys.modules, "usage_monitor.themes", raising=False)
    importlib.import_module("usage_monitor.themes")      # a broken loader must fail here, not skip
    server, _ = make_server()
    themes = json.loads(request(server, "GET", "/api/themes")[2])["themes"]
    assert [t["id"] for t in themes] == ["nostromo", "night_city", "gates", "starbase", "overseer"]     # the picker's order, all of them
    nostromo, night_city, gates, starbase, overseer = themes
    assert nostromo["variants"][0]["css_vars"]["--bg"]
    assert gates["modes"] == ["dark", "light", "system"]
    # The colour buttons and the save status read these names, and name a colour by its variant only in a theme
    # without modes (accentLabel in app.js): Nostromo's six phosphors, and Night City and Starbase, whose names are their ids,
    # and Overseer's five keys (#82), Hot Rod's name not quite its id.
    assert [(v["accent"], v["name"]) for v in nostromo["variants"]] == [
        ("amber", "RAY TUBE"), ("green", "TERMINAL"), ("white", "STATIC"), ("red", "ALERT"), ("blue", "CRYO"),
        ("purple", "PLASMA")]
    assert nostromo["modes"] == [] == night_city["modes"] == starbase["modes"] == overseer["modes"]
    assert [(v["accent"], v["name"].upper()) for v in night_city["variants"]] == [
        (vid, vid.upper()) for vid in ("blackwall", "relic", "edgerun", "mox")]
    assert [(v["accent"], v["name"].upper()) for v in starbase["variants"]] == [
        (vid, vid.upper()) for vid in ("federation", "empire", "republic", "dominion")]
    assert starbase["default_variant"] == "federation" and all(v["css_vars"]["--bg"] for v in starbase["variants"])
    assert [(v["accent"], v["name"]) for v in overseer["variants"]] == [
        ("boy", "Boy"), ("pip", "Pip"), ("rocket", "Rocket"), ("hotrod", "Hot Rod"), ("tesla", "Tesla")]
    assert overseer["default_variant"] == "boy" and all(v["css_vars"]["--bg"] for v in overseer["variants"])     # #132
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["theme"]["id"] == "nostromo"
    assert state["theme"]["css_vars"]["--bg"] == "#090909"
    assert state["theme"]["variant_name"] == "RAY TUBE"
    status, _ = post_json(server, "/api/settings", {"theme_id": "gates", "theme_variant": "blue", "theme_mode": "light"})
    assert status == 200
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["theme"]["id"] == "gates"
    assert state["theme"]["variant"] == "blue-light"
    assert state["theme"]["mode"] == "light"
    status, _ = post_json(server, "/api/settings", {"theme_id": "starbase", "theme_variant": "dominion"})
    assert status == 200
    state = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    assert (state["id"], state["variant"], state["variant_name"], state["mode"]) == ("starbase", "dominion", "Dominion", "dark")
    status, _ = post_json(server, "/api/settings", {"theme_id": "overseer", "theme_variant": "hotrod"})
    assert status == 200
    state = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    assert (state["id"], state["variant"], state["variant_name"], state["mode"]) == ("overseer", "hotrod", "Hot Rod", "dark")


def _applied_theme(server: ApiServer) -> tuple[str, str]:
    theme = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    return theme["id"], theme["variant"]


def test_partial_and_whole_variant_posts_resolve_to_what_was_asked_for(make_server: Any) -> None:
    """The same requests against the shipped loader and files, not the fake."""
    importlib.import_module("usage_monitor.themes")
    server, _ = make_server()
    assert post_json(server, "/api/settings", {"theme_id": "night_city"})[0] == 200
    assert _applied_theme(server) == ("night_city", "blackwall")
    assert post_json(server, "/api/settings", {"theme_id": "nostromo"})[0] == 200
    assert _applied_theme(server) == ("nostromo", "amber")
    assert post_json(server, "/api/settings", {"theme_id": "gates", "theme_variant": "blue-dark"})[0] == 200
    assert _applied_theme(server) == ("gates", "blue-dark")
    assert post_json(server, "/api/settings", {"theme_variant": "blue-light"})[0] == 200
    assert _applied_theme(server) == ("gates", "blue-light")
    assert post_json(server, "/api/settings", {"theme_id": "gates", "theme_variant": "teal-dark",
                                              "theme_mode": "system"})[0] == 200
    assert _applied_theme(server)[1] in ("teal-dark", "teal-light")        # the mode follows the machine


@pytest.mark.parametrize(("saved", "shown", "name"), [("cyan", "blue", "CRYO"), ("orange", "amber", "RAY TUBE")])
def test_a_saved_retired_nostromo_colour_is_served_as_the_one_that_replaced_it(
    make_server: Any, settings: Settings, saved: str, shown: str, name: str
) -> None:
    """Against the shipped loader: a colour retired in 2.2 opens as its replacement, so the page presses that button.
    The stored id is read through the theme's map and never rewritten, and a POST of it is refused (the page never
    sends one)."""
    importlib.import_module("usage_monitor.themes")
    settings.update({"theme_id": "nostromo", "theme_variant": saved})
    server, _ = make_server()
    theme = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    assert (theme["id"], theme["variant"], theme["variant_name"]) == ("nostromo", shown, name)
    assert settings.get("theme_variant") == saved
    assert post_json(server, "/api/settings", {"theme_variant": saved})[0] == 400


def test_the_picker_and_the_applied_theme_agree_on_the_system_accent(make_server: Any,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """The Gates "system" swatch showed the JSON default (#60cdff) while choosing it applied the user's
    Windows accent."""
    real = importlib.import_module("usage_monitor.themes")
    monkeypatch.setattr(real, "_platform_accent", lambda: "#d0000c")
    monkeypatch.setattr(real, "_platform_light", lambda: False)
    server, _ = make_server()
    gates = [t for t in json.loads(request(server, "GET", "/api/themes")[2])["themes"] if t["id"] == "gates"][0]
    picker = {v["id"]: v for v in gates["variants"]}
    # #d0000c is lifted to read on a dark window (#ff5145); it is close to the critical red, so normal fills
    # keep the Gates default accent (--accent-fill) while the chrome keeps the system colour (--accent)
    assert picker["system-dark"]["colors"]["accent"] == "#ff5145"
    assert picker["system-light"]["css_vars"]["--accent"] == "#d0000c"
    assert picker["system-dark"]["css_vars"]["--accent-fill"] == "#60cdff"
    assert picker["system-light"]["css_vars"]["--accent-fill"] == "#0067c0"
    assert picker["blue-dark"]["colors"]["accent"] not in ("#d0000c", "#ff5145")
    assert post_json(server, "/api/settings", {"theme_id": "gates", "theme_variant": "system", "theme_mode": "dark"})[0] == 200
    applied = json.loads(request(server, "GET", "/api/state")[2])["theme"]
    for token in ("--accent", "--accent-fill", "--accent-alt", "--accent-soft", "--glow"):
        assert applied["css_vars"][token] == picker["system-dark"]["css_vars"][token], token
    assert applied["css_vars"]["--accent"] == "#ff5145"


# ── Clients that hang up ─────────────────────────────────────────────────────────────

class HangUpRequest:
    """A request whose client is gone: the headers read fine, and every write fails like a closed socket."""

    def __init__(self, error: BaseException, headers: dict[str, str], path: str = "/api/state") -> None:
        self.path = path
        self.headers = headers
        self.error = error
        self.close_connection = False
        self.wfile = self

    def send_response(self, *_args: Any) -> None:
        pass

    def send_header(self, *_args: Any) -> None:
        pass

    def end_headers(self) -> None:
        self.write(b"")

    def write(self, _data: bytes) -> None:
        raise self.error

    def flush(self) -> None:
        pass


def _hang_up_headers(server: ApiServer, *, host_ok: bool = True) -> dict[str, str]:
    return {"Host": f"127.0.0.1:{server.port}" if host_ok else "evil.example:1", server_mod.TOKEN_HEADER: server.token}


@pytest.mark.parametrize("host_ok", [True, False], ids=["answer", "error reply"])
@pytest.mark.parametrize("error", [BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError])
def test_a_client_that_hangs_up_is_a_debug_line_and_not_an_error(
        make_server: Any, caplog: pytest.LogCaptureFixture, error: type[OSError], host_ok: bool) -> None:
    """On Windows a cancelled fetch is a ConnectionAbortedError (WinError 10053), a sibling of the reset and
    broken pipe the handler already knew. It was logged as an ERROR traceback and its 500 reply, written to the
    dead socket, raised out of the handler. The same goes for a 4xx reply written to a client that has gone."""
    server, _ = make_server()
    req = HangUpRequest(error("WinError 10053"), _hang_up_headers(server, host_ok=host_ok))
    with caplog.at_level(logging.DEBUG, logger="usage_monitor.ui.server"):
        server._handle(req, "GET")                         # type: ignore[arg-type]  # must not raise
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert any("closed the connection" in r.getMessage() for r in caplog.records)


def test_a_failing_handler_whose_client_is_also_gone_is_still_one_logged_error(
        make_server: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch) -> None:
    server, _ = make_server()

    def boom(_req: Any) -> None:
        raise RuntimeError("a real bug")

    monkeypatch.setattr(server, "_get_state", boom)
    req = HangUpRequest(ConnectionAbortedError("gone"), _hang_up_headers(server))
    with caplog.at_level(logging.DEBUG, logger="usage_monitor.ui.server"):
        server._handle(req, "GET")                         # type: ignore[arg-type]  # the 500 cannot be sent: no raise
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1 and "API request failed" in errors[0].getMessage()


def test_socketserver_errors_from_a_hung_up_client_are_quiet_and_real_ones_are_logged(
        make_server: Any, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]) -> None:
    """The reset of a connection that is read before ApiServer._handle runs reaches the server's handle_error,
    whose default prints a traceback on stderr every time."""
    server, _ = make_server()
    httpd = server._httpd
    with caplog.at_level(logging.DEBUG, logger="usage_monitor.ui.server"):
        for error in (ConnectionResetError("reset"), ConnectionAbortedError("aborted"), TimeoutError("slow")):
            try:
                raise error
            except OSError:
                httpd.handle_error(None, ("127.0.0.1", 1))
        assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
        try:
            raise ValueError("a bug in a handler")
        except ValueError:
            httpd.handle_error(None, ("127.0.0.1", 1))
    assert [r.levelno for r in caplog.records if r.levelno >= logging.ERROR] == [logging.ERROR]
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""


def test_clients_that_reset_the_connection_do_not_fill_the_log_or_stderr(
        make_server: Any, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]) -> None:
    server, _ = make_server()
    linger = struct.pack("ii", 1, 0)                       # close sends a RST, not a FIN
    with caplog.at_level(logging.DEBUG, logger="usage_monitor.ui.server"):
        for _ in range(25):
            conn = socket.create_connection(("127.0.0.1", server.port), timeout=5)
            conn.sendall(f"GET /api/state HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
                         f"{server_mod.TOKEN_HEADER}: {server.token}\r\n\r\n".encode("ascii"))
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
            conn.close()
        assert request(server, "GET", "/api/state")[0] == 200          # the server is still serving
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert capsys.readouterr().err == ""


# ── The statistics database on a network share ───────────────────────────────────────

def test_the_read_only_uri_of_a_local_path_is_the_file_uri_with_mode_ro(tmp_path: Path) -> None:
    uri = server_mod._read_only_uri(tmp_path / "a b" / "usage.db")
    assert uri.startswith("file:///") and uri.endswith("/a%20b/usage.db?mode=ro")


@pytest.mark.skipif(sys.platform != "win32", reason="UNC paths are Windows paths")
def test_the_read_only_uri_of_a_unc_path_has_an_empty_authority_and_four_slashes() -> None:
    """SQLite refuses ``file://server/share/...`` ("invalid uri authority") and wants ``file:////server/...``."""
    uri = server_mod._read_only_uri(Path(r"\\fileserver\home\Ada Lovelace\ClaudeUsageMonitor\usage.db"))
    assert uri == "file:////fileserver/home/Ada%20Lovelace/ClaudeUsageMonitor/usage.db?mode=ro"


def _admin_share_path(path: Path) -> Path | None:
    """The administrative-share form of a file on a local drive (the localhost share named for the drive letter
    with a dollar sign), or None when this account cannot open it."""
    drive, rest = os.path.splitdrive(str(path))
    if sys.platform != "win32" or len(drive) != 2:
        return None
    unc = Path(rf"\\localhost\{drive[0]}${rest}")
    try:
        return unc if unc.is_file() else None
    except OSError:
        return None


def test_the_schema_of_a_database_on_a_unc_path_can_be_read(tmp_path: Path) -> None:
    """The statistics were unavailable for good when the app data folder was on a share: the route answered
    503 on every request while the data service, which opens the file by its plain path, worked."""
    db = tmp_path / "share" / "usage.db"
    seed_usage_db(db)
    unc = _admin_share_path(db)
    if unc is None:
        pytest.skip("the administrative share of this drive cannot be opened by this account")
    assert server_mod._schema_version(unc) == server_mod.SCHEMA_VERSION
    with server_mod.open_statistics_store(unc) as store:
        assert store.query("SELECT COUNT(*) FROM requests")[0][0] == 4


def test_the_probe_never_creates_a_missing_database(tmp_path: Path) -> None:
    missing = tmp_path / "gone" / "usage.db"
    with pytest.raises(sqlite3.OperationalError):
        server_mod.open_statistics_store(missing)
    assert not missing.exists() and not missing.parent.exists()
    (tmp_path / "gone").mkdir()
    with pytest.raises(sqlite3.OperationalError):
        server_mod._schema_version(missing)                 # even a racing probe must not leave a file behind
    assert not missing.exists()


# ── Supporters proxy ─────────────────────────────────────────────────────────────────

class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class CountingOpener:
    def __init__(self, result: bytes | Exception) -> None:
        self.result = result
        self.calls = 0

    def __call__(self, url: str, timeout: float) -> bytes:
        self.calls += 1
        assert timeout == server_mod.SUPPORTERS_TIMEOUT_S
        assert url == server_mod.SUPPORTERS_URL
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_supporters_are_fetched_once_for_an_hour(make_server: Any) -> None:
    clock = FakeClock()
    opener = CountingOpener(b'{"supporters": ["Ada", {"name": "Grace"}, {"display_name": "Linus"}, 7, ""]}')
    server, _ = make_server(supporters_opener=opener, clock=clock)
    first = json.loads(request(server, "GET", "/api/supporters")[2])
    assert first == {"supporters": ["Ada", "Grace", "Linus"], "tiers": [{"tier": "", "names": ["Ada", "Grace", "Linus"]}], "error": None, "cached": False}
    second = json.loads(request(server, "GET", "/api/supporters")[2])
    assert second["cached"] is True and opener.calls == 1
    clock.now += 3601
    json.loads(request(server, "GET", "/api/supporters")[2])
    assert opener.calls == 2


def test_supporters_top_level_list_is_accepted(make_server: Any) -> None:
    server, _ = make_server(supporters_opener=CountingOpener(b'["Ada"]'), clock=FakeClock())
    assert json.loads(request(server, "GET", "/api/supporters")[2])["supporters"] == ["Ada"]


def test_supporters_file_grouped_by_tier_keeps_its_tier_names(make_server: Any) -> None:
    body = json.dumps({"tiers": [{"tier": "Mission Control", "members": ["MrShotgun"]},
                                 {"tier": "Launch Crew", "members": ["Beersatron", {"name": "Kid"}]},
                                 {"tier": "Empty", "members": []}, "not a tier"]}).encode("utf-8")
    server, _ = make_server(supporters_opener=CountingOpener(body), clock=FakeClock())
    payload = json.loads(request(server, "GET", "/api/supporters")[2])
    assert payload["supporters"] == ["MrShotgun", "Beersatron", "Kid"]
    assert payload["tiers"] == [{"tier": "Mission Control", "names": ["MrShotgun"]},
                                {"tier": "Launch Crew", "names": ["Beersatron", "Kid"]}]
    assert payload["error"] is None


@pytest.mark.parametrize("failure, expect", [
    (TimeoutError("timed out"), "TimeoutError"),
    (OSError("no route to host"), "OSError"),
    (b"not json", "JSONDecodeError"),
    (b'{"unexpected": {"shape": true}}', "ValueError"),
])
def test_supporters_failure_returns_an_empty_list_and_the_reason(make_server: Any, failure: Any,
                                                                 expect: str) -> None:
    server, _ = make_server(supporters_opener=CountingOpener(failure), clock=FakeClock())
    status, _, body = request(server, "GET", "/api/supporters")
    assert status == 200
    payload = json.loads(body)
    assert payload["supporters"] == []
    assert payload["error"].startswith(expect)


def test_supporters_failure_is_retried_after_five_minutes(make_server: Any) -> None:
    clock = FakeClock()
    opener = CountingOpener(TimeoutError("slow"))
    server, _ = make_server(supporters_opener=opener, clock=clock)
    request(server, "GET", "/api/supporters")
    request(server, "GET", "/api/supporters")
    assert opener.calls == 1
    clock.now += 301
    request(server, "GET", "/api/supporters")
    assert opener.calls == 2


# ── Statistics routes: /api/analytics/<name> and /api/export ─────────────────────────

PRICING = Pricing.load()
MILLION = 1_000_000
REPORT_NAMES = ["cost", "efficiency", "pacing", "history", "sessions"]
REPORT_KEYS: dict[str, set[str]] = {
    "cost": {"basis", "windows", "plan", "value", "monthly", "breakdowns", "top_sessions_week", "spend",
             "week_days"},                                     # the weekly window's days, for the Overview's 7D tab (#126)
    "efficiency": {"start", "end", "basis", "cache", "thinking", "context", "compactions", "active_days", "tools",
                   "productivity", "effort", "api_errors", "web"},
    "pacing": {"now", "session", "weekly", "scoped"},
    "history": {"tz", "days", "hour_weekday", "streaks", "busiest_day", "first_use", "active_days", "odometer"},
    "sessions": {"start", "end", "basis", "sessions"},
}


def seed_usage_db(path: Path) -> None:
    """A small history around NOW: an hour ago, yesterday, twelve days ago and forty days ago."""
    def request_row(key: str, when: datetime, *, model: str = "claude-opus-5-5", inp: int = 0, out: int = 0,
                    session: str = "s1", project: str = "alpha", cwd: str = "C:/work/alpha") -> m.RequestRecord:
        return m.RequestRecord(
            key=key, message_id="msg_" + key, request_id="req_" + key, ts=when, session_id=session,
            project=project, cwd=cwd, git_branch="main", is_subagent=False, agent_id=None, model=model,
            input_tokens=inp, output_tokens=out)

    with Store(path) as store:
        store.add_items([
            request_row("a", NOW - timedelta(hours=1), inp=MILLION),
            request_row("b", NOW - timedelta(days=1, hours=2), out=MILLION, model="claude-sonnet-5-5",
                        session="s2", project="beta", cwd="D:/src/beta"),
            request_row("c", NOW - timedelta(days=12), inp=2 * MILLION, session="s3"),
            request_row("d", NOW - timedelta(days=40), inp=MILLION, session="s4"),
            m.ToolCall("t1", "Bash", None, "s1", NOW - timedelta(hours=1), False, "commit"),
            m.ToolCall("t2", "mcp__github__create_issue", None, "s2", NOW - timedelta(days=1), False),
            m.SessionMeta("s1", "alpha", ai_title="First session", custom_title=None),
        ], PRICING)


class StatsRig(types.SimpleNamespace):
    """A server on a seeded usage database. ``opened`` lists every Store the server asked for."""

    server: ApiServer
    rec: Recorder
    clock: "FakeClock"
    opened: list[Store]
    db: Path

    def get(self, path: str) -> tuple[int, dict[str, str], bytes]:
        return request(self.server, "GET", path)

    def json(self, path: str) -> Any:
        status, _headers, body = self.get(path)
        assert status == 200, body
        return json.loads(body)


@pytest.fixture
def stats(make_server: Any, tmp_path: Path) -> StatsRig:
    db = tmp_path / "stats" / "usage.db"
    seed_usage_db(db)
    clock = FakeClock()
    opened: list[Store] = []

    def open_store() -> Store:
        opened.append(Store(db))
        return opened[-1]

    server, rec = make_server(analytics_store=open_store, wall_clock=lambda: NOW, clock=clock)
    return StatsRig(server=server, rec=rec, clock=clock, opened=opened, db=db)


@pytest.fixture
def spy(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[dict[str, Any]]]:
    """Records the keyword arguments (and ``_args``) of every analytics call, then calls the real function."""
    calls: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for name in ("cost_report", "efficiency_report", "pacing_report", "history_report", "sessions_report",
                 "resolve_window", "daily_rollups"):
        real = getattr(analytics, name)

        def wrapper(*args: Any, _real: Any = real, _name: str = name, **kwargs: Any) -> Any:
            calls[_name].append(dict(kwargs, _args=args))
            return _real(*args, **kwargs)

        monkeypatch.setattr(analytics, name, wrapper)
    return calls


@pytest.mark.parametrize("name", REPORT_NAMES)
def test_each_report_is_served_as_json(stats: StatsRig, name: str) -> None:
    status, headers, body = stats.get(f"/api/analytics/{name}")
    assert status == 200
    assert headers["content-type"] == "application/json; charset=utf-8"
    assert headers["cache-control"] == "no-store"
    assert set(json.loads(body)) == REPORT_KEYS[name]


def test_the_reports_are_the_analytics_functions_run_on_the_state_and_the_settings(stats: StatsRig) -> None:
    state = stats.rec.state
    assert state is not None
    with Store(stats.db) as store:
        expected = {
            "cost": analytics.cost_report(store, PRICING, now=NOW, usage=state.usage, plan=state.plan,
                                          plan_price=None, billing_day=None, breakdown_window="cycle"),
            "pacing": analytics.pacing_report(store, now=NOW, usage=state.usage),
            "history": analytics.history_report(store, now=NOW, days=371),
        }
        start, end = analytics.resolve_window("month", store, now=NOW, usage=state.usage, billing_day=None)
        expected["efficiency"] = analytics.efficiency_report(store, start=start, end=end)
        start, end = analytics.resolve_window("week", store, now=NOW, usage=state.usage, billing_day=None)
        expected["sessions"] = analytics.sessions_report(store, PRICING, start=start, end=end, limit=25)
    for name, report in expected.items():
        assert stats.json(f"/api/analytics/{name}") == json.loads(json.dumps(report)), name


def test_the_seeded_history_shows_up_in_the_numbers(stats: StatsRig) -> None:
    cost = stats.json("/api/analytics/cost")
    assert cost["windows"]["all"]["requests"] == 4
    assert cost["windows"]["session"]["requests"] == 1                       # the API window ends 3 h 27 m from now
    assert cost["plan"] == {"name": "Max 5x", "subscription_type": "max", "rate_limit_tier": "default_claude_max_5x",
                            "price_usd": 100.0, "price_source": "detected"}
    assert {row["name"] for row in cost["breakdowns"]["by_model"]} == {"Opus 5.5", "Sonnet 5.5"}
    sessions = stats.json("/api/analytics/sessions?window=all")["sessions"]
    assert {s["session_id"]: s["title"] for s in sessions}["s1"] == "First session"
    assert stats.json("/api/analytics/efficiency?window=all")["tools"]["total"] == 2


def test_unknown_reports_are_404_and_only_get_is_allowed(stats: StatsRig) -> None:
    for path in ("/api/analytics/nope", "/api/analytics/", "/api/analytics/cost/", "/api/analytics/bad%20name",
                 "/api/analytics/Cost", "/api/analytics/cost%2f", "/api/analytics/../state"):
        status, _headers, body = stats.get(path)
        assert status == 404, path
        assert "error" in json.loads(body)
    for method in ("POST", "PUT", "DELETE", "PATCH"):
        status, headers, _ = request(stats.server, method, "/api/analytics/cost", body=b"{}")
        assert status == 405 and headers["allow"] == "GET", method
    status, headers, _ = request(stats.server, "POST", "/api/export?format=csv", body=b"{}")
    assert status == 405 and headers["allow"] == "GET"
    assert stats.opened == []                                                # none of that touched the database


@pytest.mark.parametrize("path", [
    "/api/analytics/cost", "/api/analytics/efficiency?window=all", "/api/analytics/pacing",
    "/api/analytics/history?days=7", "/api/analytics/sessions?limit=3", "/api/export?format=csv",
    "/api/export?format=json",
])
def test_the_statistics_routes_keep_the_host_and_token_guards(stats: StatsRig, path: str) -> None:
    server = stats.server
    assert request(server, "GET", path, token=False)[0] == 401
    assert request(server, "GET", path, token=False, headers={TOKEN_HEADER: "wrong"})[0] == 401
    assert request(server, "GET", path, host="evil.example")[0] == 403
    assert request(server, "GET", path, host=f"127.0.0.1:{server.port + 1}")[0] == 403
    assert request(server, "GET", path, host=f"127.0.0.1.nip.io:{server.port}")[0] == 403
    assert stats.opened == [], "a refused request must not reach the database"
    assert request(server, "GET", path, host=f"localhost:{server.port}")[0] == 200
    assert len(stats.opened) == 1


@pytest.mark.parametrize("path, function, expected", [
    ("/api/analytics/cost", "cost_report", {"breakdown_window": "cycle"}),
    ("/api/analytics/cost?window=all", "cost_report", {"breakdown_window": "all"}),
    ("/api/analytics/cost?window=session", "cost_report", {"breakdown_window": "session"}),
    ("/api/analytics/history", "history_report", {"days": 371}),
    ("/api/analytics/history?days=7", "history_report", {"days": 7}),
    ("/api/analytics/history?days=800", "history_report", {"days": 800}),
    ("/api/analytics/sessions", "sessions_report", {"limit": 25}),
    ("/api/analytics/sessions?limit=1", "sessions_report", {"limit": 1}),
    ("/api/analytics/sessions?window=all&limit=200", "sessions_report", {"limit": 200}),
])
def test_query_parameters_reach_the_report(stats: StatsRig, spy: dict[str, list[dict[str, Any]]], path: str,
                                           function: str, expected: dict[str, Any]) -> None:
    assert stats.get(path)[0] == 200
    assert {key: spy[function][-1][key] for key in expected} == expected


@pytest.mark.parametrize("path, window", [
    ("/api/analytics/efficiency", "month"),
    ("/api/analytics/efficiency?window=all", "all"),
    ("/api/analytics/efficiency?window=session", "session"),
    ("/api/analytics/efficiency?window=cycle", "cycle"),
    ("/api/analytics/sessions", "week"),
    ("/api/analytics/sessions?window=today", "today"),
    ("/api/analytics/sessions?window=month", "month"),
])
def test_the_window_parameter_picks_the_span(stats: StatsRig, spy: dict[str, list[dict[str, Any]]], path: str,
                                             window: str) -> None:
    assert stats.get(path)[0] == 200
    assert spy["resolve_window"][-1]["_args"][0] == window


@pytest.mark.parametrize("path", [
    "/api/analytics/cost?window=year",
    "/api/analytics/cost?window=",
    "/api/analytics/cost?window",
    "/api/analytics/cost?window=WEEK",
    "/api/analytics/cost?window=week&window=month",
    "/api/analytics/cost?windw=week",
    "/api/analytics/cost?days=7",
    "/api/analytics/cost?window=%FF",
    "/api/analytics/efficiency?window=weekly",
    "/api/analytics/pacing?window=week",
    "/api/analytics/pacing?x=1",
    "/api/analytics/history?days=6",
    "/api/analytics/history?days=801",
    "/api/analytics/history?days=abc",
    "/api/analytics/history?days=",
    "/api/analytics/history?days=-7",
    "/api/analytics/history?days=7.5",
    "/api/analytics/history?days=+7",
    "/api/analytics/history?days=1e3",
    "/api/analytics/history?days=1_0",
    "/api/analytics/history?days=%D9%A7%D9%A7",
    "/api/analytics/history?days=0000007",
    "/api/analytics/history?window=week",
    "/api/analytics/sessions?limit=0",
    "/api/analytics/sessions?limit=201",
    "/api/analytics/sessions?limit=ten",
    "/api/analytics/sessions?window=x",
    "/api/analytics/sessions?limit=5&limit=6",
    "/api/analytics/sessions?" + "&".join(f"p{n}=1" for n in range(12)),
    "/api/export?format=xml",
    "/api/export?format=CSV",
    "/api/export?format=",
    "/api/export",
    "/api/export?format=csv&format=json",
    "/api/export?format=csv&window=week",
    "/api/export?window=week",
])
def test_bad_query_values_are_400_with_a_reason_and_never_reach_the_report(
        stats: StatsRig, spy: dict[str, list[dict[str, Any]]], path: str) -> None:
    status, headers, body = stats.get(path)
    assert status == 400, path
    assert json.loads(body)["error"]
    assert "x-cache" not in headers
    assert stats.opened == [] and not any(spy.values())


def test_every_error_names_the_parameter_that_is_wrong(stats: StatsRig) -> None:
    assert "window" in json.loads(stats.get("/api/analytics/cost?window=year")[2])["error"]
    assert "days" in json.loads(stats.get("/api/analytics/history?days=3")[2])["error"]
    assert "limit" in json.loads(stats.get("/api/analytics/sessions?limit=0")[2])["error"]
    assert "format" in json.loads(stats.get("/api/export")[2])["error"]
    assert "colour" in json.loads(stats.get("/api/analytics/cost?colour=red")[2])["error"]


def test_a_report_is_computed_once_and_served_from_the_cache_for_twenty_seconds(
        stats: StatsRig, spy: dict[str, list[dict[str, Any]]]) -> None:
    first = stats.get("/api/analytics/cost")
    assert first[1]["x-cache"] == "MISS"
    stats.clock.now += 19
    second = stats.get("/api/analytics/cost")
    assert second[1]["x-cache"] == "HIT" and second[2] == first[2]
    assert len(spy["cost_report"]) == 1 and len(stats.opened) == 1
    stats.clock.now += 2                                                       # 21 s after it was computed
    third = stats.get("/api/analytics/cost")
    assert third[1]["x-cache"] == "MISS" and len(spy["cost_report"]) == 2
    assert len(stats.opened) == 1, "the Store is kept open between reports"


def test_each_set_of_parameters_has_its_own_cache_entry(stats: StatsRig,
                                                        spy: dict[str, list[dict[str, Any]]]) -> None:
    for path in ("/api/analytics/cost", "/api/analytics/cost?window=week", "/api/analytics/cost?window=week",
                 "/api/analytics/cost?window=cycle"):                          # cycle is the default: the 1st again
        stats.get(path)
    assert len(spy["cost_report"]) == 2
    for path in ("/api/analytics/sessions?limit=5&window=all", "/api/analytics/sessions?window=all&limit=5"):
        stats.get(path)                                                        # the order of the parameters is not
    assert len(spy["sessions_report"]) == 1
    assert stats.get("/api/analytics/sessions?window=all&limit=6")[1]["x-cache"] == "MISS"


def test_a_changed_setting_does_not_wait_out_the_cache(stats: StatsRig, settings: Settings,
                                                       spy: dict[str, list[dict[str, Any]]]) -> None:
    first = stats.json("/api/analytics/cost")
    assert first["plan"]["price_source"] == "detected"
    settings.set("plan_price_override", 250.0)
    assert stats.get("/api/analytics/cost")[1]["x-cache"] == "MISS"
    override = stats.json("/api/analytics/cost")
    assert override["plan"]["price_usd"] == 250.0 and override["plan"]["price_source"] == "override"
    assert spy["cost_report"][-1]["plan_price"] == 250.0
    settings.set("billing_day", 15)
    shifted = stats.json("/api/analytics/cost")
    assert spy["cost_report"][-1]["billing_day"] == 15
    assert shifted["value"]["cycle_start"] != first["value"]["cycle_start"]
    settings.set("plan_price_override", None)
    settings.set("billing_day", None)
    assert stats.json("/api/analytics/cost")["value"]["cycle_start"] == first["value"]["cycle_start"]


def test_the_cache_keeps_a_bounded_number_of_entries(stats: StatsRig) -> None:
    limit = server_mod.ANALYTICS_CACHE_MAX
    for days in range(7, 7 + limit + 10):
        stats.get(f"/api/analytics/history?days={days}")
    assert stats.get("/api/analytics/history?days=7")[1]["x-cache"] == "MISS"             # the oldest was dropped
    assert stats.get(f"/api/analytics/history?days={7 + limit + 9}")[1]["x-cache"] == "HIT"


def test_expired_entries_are_dropped_when_a_new_one_is_stored(stats: StatsRig) -> None:
    for days in (7, 8, 9):
        stats.get(f"/api/analytics/history?days={days}")
    stats.clock.now += 25
    stats.get("/api/analytics/pacing")
    assert len(stats.server._reader._cache) == 1


def test_a_reading_from_before_the_current_windows_does_not_pin_the_session_or_week(
        stats: StatsRig, spy: dict[str, list[dict[str, Any]]]) -> None:
    """The data service drops a limit whose window is over before it computes the windows; so does the API."""
    state = sample_state()
    assert state.usage is not None
    state.usage.limits[0].resets_at = NOW - timedelta(hours=1)               # the session window ended an hour ago
    stats.rec.state = state
    stats.get("/api/analytics/cost")
    assert [limit.kind for limit in spy["cost_report"][-1]["usage"].limits] == ["weekly_all"]
    state.usage.limits[1].resets_at = NOW - timedelta(minutes=1)
    stats.get("/api/analytics/pacing")
    assert spy["pacing_report"][-1]["usage"].limits == []
    assert stats.json("/api/analytics/pacing")["session"]["verdict"] == "UNKNOWN"


def test_reports_work_before_the_first_state_arrives(stats: StatsRig) -> None:
    stats.rec.state = None
    cost = stats.json("/api/analytics/cost")
    assert cost["plan"]["name"] == "Unknown plan" and cost["plan"]["price_usd"] is None
    assert cost["value"]["multiplier"] is None
    pacing = stats.json("/api/analytics/pacing")
    assert pacing["session"]["verdict"] == "UNKNOWN" and pacing["weekly"]["verdict"] == "UNKNOWN"
    # With no API window the session is the 5-hour block that holds now: the request an hour ago opened one.
    assert [s["session_id"] for s in stats.json("/api/analytics/sessions?window=session")["sessions"]] == ["s1"]


def test_the_cost_report_carries_real_spend_apart_from_the_api_equivalent_cost(stats: StatsRig) -> None:
    state = sample_state()
    assert state.usage is not None
    state.usage.spend = m.Spend(enabled=True, used=12.5, limit=50.0, currency="USD")
    stats.rec.state = state
    cost = stats.json("/api/analytics/cost")
    assert cost["spend"]["used"] == 12.5 and cost["basis"] == "API-equivalent at list prices"


def test_a_missing_database_layer_is_501_not_a_crash(make_server: Any) -> None:
    server, _ = make_server()                                                  # no analytics_store given
    for path in ("/api/analytics/cost", "/api/export?format=json"):
        status, _headers, body = request(server, "GET", path)
        assert status == 501 and json.loads(body) == {"error": "statistics are not available", "code": "statistics_unavailable"}
    assert request(server, "GET", "/api/analytics/cost?window=x")[0] == 400   # a bad request is still said to be bad


def test_a_database_that_cannot_be_opened_is_a_503_and_is_tried_again(make_server: Any, tmp_path: Path,
                                                                      caplog: pytest.LogCaptureFixture) -> None:
    db = tmp_path / "usage.db"
    seed_usage_db(db)
    attempts: list[int] = []

    def flaky() -> Store:
        attempts.append(1)
        if len(attempts) == 1:
            raise sqlite3.OperationalError("unable to open database file")
        return Store(db)

    server, _ = make_server(analytics_store=flaky, wall_clock=lambda: NOW)
    with caplog.at_level(logging.WARNING, logger="usage_monitor.ui.server"):
        status, _headers, body = request(server, "GET", "/api/analytics/pacing")
    assert status == 503 and "could not be opened" in json.loads(body)["error"]
    assert "unable to open" not in body.decode("utf-8")                       # no internals in the answer
    assert request(server, "GET", "/api/analytics/pacing")[0] == 200
    assert len(attempts) == 2


def test_a_store_that_fails_to_open_for_a_newer_schema_is_a_503(make_server: Any) -> None:
    from usage_monitor.data.store import StoreError

    def too_new() -> Store:
        raise StoreError("database schema 9 is newer than this build (3)")

    server, _ = make_server(analytics_store=too_new)
    assert request(server, "GET", "/api/analytics/cost")[0] == 503


def test_a_query_that_fails_reopens_the_store_and_runs_once_more(stats: StatsRig,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    real = analytics.history_report
    failures: list[int] = []

    def fail_once(store: Store, **kwargs: Any) -> Any:
        if not failures:
            failures.append(1)
            raise sqlite3.DatabaseError("database disk image is malformed")
        return real(store, **kwargs)

    monkeypatch.setattr(analytics, "history_report", fail_once)
    status, _headers, body = stats.get("/api/analytics/history")
    assert status == 200 and set(json.loads(body)) == REPORT_KEYS["history"]
    assert len(stats.opened) == 2
    with pytest.raises(sqlite3.ProgrammingError):                              # the first one was closed, not leaked
        stats.opened[0].query("SELECT 1")
    assert stats.opened[1].query("SELECT 1")[0][0] == 1


def test_a_query_that_keeps_failing_is_a_503_and_the_next_request_starts_clean(
        stats: StatsRig, monkeypatch: pytest.MonkeyPatch) -> None:
    real = analytics.pacing_report
    broken = [True]

    def maybe_fail(store: Store, **kwargs: Any) -> Any:
        if broken[0]:
            raise sqlite3.OperationalError("database is locked")
        return real(store, **kwargs)

    monkeypatch.setattr(analytics, "pacing_report", maybe_fail)
    status, _headers, body = stats.get("/api/analytics/pacing")
    assert status == 503 and json.loads(body) == {"error": "statistics are not available right now", "code": "statistics_busy"}
    assert len(stats.opened) == 2
    for store in stats.opened:
        with pytest.raises(sqlite3.ProgrammingError):
            store.query("SELECT 1")
    broken[0] = False
    assert stats.get("/api/analytics/pacing")[0] == 200
    assert len(stats.opened) == 3, "a failed report is not cached, and the Store is opened afresh"


def test_a_bug_in_a_report_is_a_500_without_details_and_keeps_the_store(
        stats: StatsRig, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(store: Store, **kwargs: Any) -> Any:
        raise KeyError("private detail")

    monkeypatch.setattr(analytics, "history_report", boom)
    status, _headers, body = stats.get("/api/analytics/history")
    assert status == 500 and b"private detail" not in body
    assert len(stats.opened) == 1 and stats.opened[0].query("SELECT 1")[0][0] == 1


def test_stop_closes_the_statistics_store(stats: StatsRig) -> None:
    stats.get("/api/analytics/pacing")
    store = stats.opened[0]
    stats.server.stop()
    with pytest.raises(sqlite3.ProgrammingError):
        store.query("SELECT 1")
    stats.server.stop()                                                        # stopping twice is harmless


def test_the_data_services_own_connection_is_never_used(stats: StatsRig) -> None:
    """The server asks its factory for a Store of its own and never reaches for another one."""
    with Store(stats.db) as service_store:
        stats.get("/api/analytics/cost")
        assert stats.opened and all(store is not service_store for store in stats.opened)
        service_store.add_items([m.ApiErrorEvent("e1", "s1", NOW)], PRICING)   # the writer is not blocked by a reader
        assert stats.json("/api/analytics/efficiency?window=all")["api_errors"] == 1


def test_a_cached_report_and_the_state_answer_while_another_report_is_being_computed(
        stats: StatsRig, monkeypatch: pytest.MonkeyPatch) -> None:
    stats.get("/api/analytics/history")                                        # now cached
    gate, entered = threading.Event(), threading.Event()
    real = analytics.cost_report

    def slow(*args: Any, **kwargs: Any) -> Any:
        entered.set()
        assert gate.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr(analytics, "cost_report", slow)
    outcome: list[tuple[int, dict[str, str], bytes]] = []
    worker = threading.Thread(target=lambda: outcome.append(stats.get("/api/analytics/cost")))
    worker.start()
    try:
        assert entered.wait(5)
        assert stats.get("/api/analytics/history")[1]["x-cache"] == "HIT"       # the cache is not behind the query
        assert request(stats.server, "GET", "/api/state")[0] == 200
    finally:
        gate.set()
        worker.join(10)
    assert outcome and outcome[0][0] == 200


def test_two_requests_for_the_same_report_compute_it_once(stats: StatsRig,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    gate, entered = threading.Event(), threading.Event()
    real = analytics.cost_report
    calls: list[int] = []

    def slow(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        entered.set()
        assert gate.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr(analytics, "cost_report", slow)
    outcome: list[tuple[int, dict[str, str], bytes]] = []
    workers = [threading.Thread(target=lambda: outcome.append(stats.get("/api/analytics/cost"))) for _ in range(3)]
    for worker in workers:
        worker.start()
    try:
        assert entered.wait(5)
        time.sleep(0.2)                                                       # the others are queued behind the first
    finally:
        gate.set()
        for worker in workers:
            worker.join(10)
    assert len(calls) == 1
    assert sorted(status for status, _h, _b in outcome) == [200, 200, 200]
    assert sorted(headers["x-cache"] for _s, headers, _b in outcome) == ["HIT", "HIT", "MISS"]


def test_a_result_is_cached_before_the_next_waiter_is_let_in(stats: StatsRig,
                                                            monkeypatch: pytest.MonkeyPatch) -> None:
    """A request queued behind the one that is computing must find the result when its turn comes, however
    long the first takes to store it (it used to be stored after the lock was let go)."""
    real_remember = server_mod._Reader._remember

    def slow_remember(self: Any, key: Any, body: bytes) -> None:
        time.sleep(0.3)                                                       # the window a waiter could slip through
        real_remember(self, key, body)

    gate, entered = threading.Event(), threading.Event()
    real = analytics.cost_report
    calls: list[int] = []

    def slow_report(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        entered.set()
        assert gate.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr(server_mod._Reader, "_remember", slow_remember)
    monkeypatch.setattr(analytics, "cost_report", slow_report)
    outcome: list[tuple[int, dict[str, str], bytes]] = []
    first = threading.Thread(target=lambda: outcome.append(stats.get("/api/analytics/cost")))
    second = threading.Thread(target=lambda: outcome.append(stats.get("/api/analytics/cost")))
    first.start()
    try:
        assert entered.wait(5)
        second.start()
        time.sleep(0.2)                                                       # the second request is queued now
    finally:
        gate.set()
        first.join(10)
        second.join(10)
    assert len(calls) == 1
    assert sorted(headers["x-cache"] for _status, headers, _body in outcome) == ["HIT", "MISS"]


def test_the_export_is_a_csv_download_of_the_daily_rollups(stats: StatsRig) -> None:
    status, headers, body = stats.get("/api/export?format=csv")
    assert status == 200
    assert headers["content-type"] == "text/csv; charset=utf-8"
    local_day = NOW.astimezone().date().isoformat()
    assert headers["content-disposition"] == f'attachment; filename="claude-usage-daily-{local_day}.csv"'
    assert headers["cache-control"] == "no-store" and headers["x-content-type-options"] == "nosniff"
    with Store(stats.db) as store:
        expected = analytics.daily_rollups(store)
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8"), newline="")))
    assert len(rows) == len(expected) >= 3
    assert [row["date"] for row in rows] == [row["date"] for row in expected]
    assert set(rows[0]) == set(expected[0]) and "cost_usd" in rows[0]
    assert float(rows[-1]["cost_usd"]) == pytest.approx(expected[-1]["cost_usd"])
    assert int(rows[0]["requests"]) == expected[0]["requests"]
    assert body.endswith(b"\r\n")


def test_the_export_is_a_json_download_of_the_same_rows(stats: StatsRig) -> None:
    status, headers, body = stats.get("/api/export?format=json")
    assert status == 200
    assert headers["content-type"] == "application/json; charset=utf-8"
    local_day = NOW.astimezone().date().isoformat()
    assert headers["content-disposition"] == f'attachment; filename="claude-usage-daily-{local_day}.json"'
    with Store(stats.db) as store:
        expected = analytics.daily_rollups(store)
    payload = json.loads(body)
    assert payload["basis"] == analytics.BASIS and payload["rows"] == json.loads(json.dumps(expected))


def test_the_export_is_cached_but_the_filename_follows_the_clock(make_server: Any, tmp_path: Path,
                                                                 spy: dict[str, list[dict[str, Any]]]) -> None:
    db = tmp_path / "usage.db"
    seed_usage_db(db)
    today = [datetime(2026, 1, 2, 3, 30, tzinfo=timezone.utc)]
    server, _ = make_server(analytics_store=lambda: Store(db), wall_clock=lambda: today[0], clock=FakeClock())
    first = request(server, "GET", "/api/export?format=csv")
    today[0] = datetime(2026, 7, 30, 23, 59, tzinfo=timezone.utc)             # later, but within the 20 s
    second = request(server, "GET", "/api/export?format=csv")
    assert (first[1]["x-cache"], second[1]["x-cache"]) == ("MISS", "HIT") and first[2] == second[2]
    assert len(spy["daily_rollups"]) == 1
    for answer, moment in ((first, datetime(2026, 1, 2, 3, 30, tzinfo=timezone.utc)), (second, today[0])):
        assert answer[1]["content-disposition"] == (
            f'attachment; filename="claude-usage-daily-{moment.astimezone().date().isoformat()}.csv"')
    assert request(server, "GET", "/api/export?format=json")[1]["x-cache"] == "MISS"     # its own entry


def test_an_empty_database_exports_an_empty_csv_and_an_empty_json_rows_list(make_server: Any, tmp_path: Path) -> None:
    db = tmp_path / "empty.db"
    Store(db).close()
    server, _ = make_server(analytics_store=lambda: Store(db), wall_clock=lambda: NOW)
    status, _headers, body = request(server, "GET", "/api/export?format=csv")
    assert status == 200 and body == b""                                      # no rows, so no columns to name
    assert json.loads(request(server, "GET", "/api/export?format=json")[2]) == {"basis": analytics.BASIS, "rows": []}
    for name in REPORT_NAMES:                                                  # and every report copes with it
        assert request(server, "GET", f"/api/analytics/{name}")[0] == 200


# ── POST /api/settings: the alert, price and billing keys ──────────────────────────

def test_the_alert_settings_are_stored_and_reported(make_server: Any, settings: Settings) -> None:
    server, rec = make_server()
    defaults = json.loads(request(server, "GET", "/api/state")[2])["settings"]
    assert defaults["alerts_enabled"] is True and defaults["alert_thresholds"] == [80, 90, 100]
    assert defaults["alert_on_threshold"] is defaults["alert_on_reset"] is defaults["alert_on_credits"] is True
    assert defaults["alert_quiet_hours"] is None and "notifications_enabled" not in defaults

    payload = {"alerts_enabled": False, "alert_thresholds": [60, 95], "alert_on_reset": False,
               "alert_on_credits": False, "alert_quiet_hours": {"start": "23:00", "end": "06:30"},
               "plan_price_override": 120.5, "billing_day": 7}
    status, body = post_json(server, "/api/settings", payload)
    assert status == 200 and body["applied"] == payload
    for key, value in payload.items():
        assert settings.get(key) == value, key
        assert body["settings"][key] == value, key
    assert rec.applied[-1] == payload


@pytest.mark.parametrize("key, values", [
    ("alerts_enabled", [True, False, 1, 0, "true", None]),
    ("alert_on_threshold", [True, False, 1, "x", None]),
    ("alert_thresholds", [[50], [80, 90, 100], [1, 2, 3, 4, 5], [], [1, 2, 3, 4, 5, 6], [0], [101], [80, 80], [80.5],
                          ["80"], [True], 80, None, "80", [[1]], [{"a": 1}], [-5]]),
    ("alert_quiet_hours", [None, {"start": "22:00", "end": "07:00"}, {"start": "00:00", "end": "23:59"},
                           {"start": "22:00", "end": "22:00"}, {"start": "22:00"}, {"start": "24:00", "end": "07:00"},
                           {"start": "22:00", "end": "7:00"}, {"start": "22:00", "end": "07:00", "x": 1},
                           {"start": 2200, "end": "07:00"}, "22:00", [], 5, {}]),
    ("billing_day", [None, 1, 31, 15, 0, 32, -1, 1.5, True, "15"]),
    ("guard_enabled", [True, False, 1, 0, "true", None, []]),
    *[(key, [None, 1, 50, 95, 100, 0, 101, -1, 1.5, 95.0, True, False, "95", [95], {}])
      for key in ("guard_session_cap", "guard_weekly_cap", "guard_scoped_cap")],
    ("guard_resume_stagger_s", [0, 1, 120, 600, 601, -1, 1.5, 120.0, True, False, "120", None, [120]]),
    ("language", ["system", "en", "fr", "es", "tr", "de", "FR", "", None, 1, ["fr"]]),
])
def test_the_server_and_settings_agree_on_what_these_keys_accept(tmp_path: Path, key: str,
                                                                 values: list[Any]) -> None:
    """The specs repeat Settings' rules so a bad value is refused before anything is applied. This keeps the
    two from drifting apart."""
    scratch = Settings(tmp_path / "scratch.json", save_delay_s=0.0)
    try:
        for value in values:
            try:
                scratch.set(key, value)
                settings_says = True
            except ValueError:
                settings_says = False
            assert server_mod.SETTING_SPECS[key].check(value) is settings_says, (key, value)
    finally:
        scratch.close()


def test_settings_own_refusal_is_still_a_400_that_applies_nothing(make_server: Any, settings: Settings,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(server_mod.SETTING_SPECS, "alert_thresholds", server_mod._Spec(lambda value: True, [80]))
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {"reduce_motion": True, "alert_thresholds": [0]})
    assert status == 400 and "alert_thresholds" in body["error"]
    assert settings.get("reduce_motion", False) is False and rec.applied == []


def test_a_bad_alert_value_in_a_batch_applies_nothing_and_leaves_the_run_entry_alone(
        make_server: Any, settings: Settings, startup_fake: dict[str, Any]) -> None:
    server, rec = make_server()
    status, _ = post_json(server, "/api/settings", {"launch_on_startup": True, "alert_thresholds": [5, 5]})
    assert status == 400
    assert startup_fake["calls"] == [] and rec.applied == []
    assert settings.get("alert_thresholds") == [80, 90, 100]


def test_the_alert_settings_reach_the_alert_engine_live(make_server: Any, settings: Settings) -> None:
    from usage_monitor.data.alerts import AlertEngine

    engine = AlertEngine(settings)
    server, _ = make_server()
    quiet = {"start": "00:00", "end": "23:59"}
    assert post_json(server, "/api/settings", {"alert_thresholds": [20, 50], "alert_quiet_hours": quiet})[0] == 200
    assert engine.evaluate(sample_state(percent=10.0)) == []                    # the baseline
    assert engine.evaluate(sample_state(percent=30.0)) == []                    # 20 % was crossed, in quiet hours
    assert post_json(server, "/api/settings", {"alert_quiet_hours": None})[0] == 200
    assert [alert.title for alert in engine.evaluate(sample_state(percent=55.0))] == ["Session limit at 50%"]


# ── The usage guard (#27): its settings, GET /api/guard and the two POSTs ────────────

HOLDING = {
    "state": "holding",
    "over": [{"name": "session", "label": "session", "percent": 96.0, "cap": 95, "resets_at": "2026-10-21T19:39:00Z"}],
    "resume_at": "2026-10-21T19:39:00Z",
    "policy": {"enabled": True, "session_cap": 95, "weekly_cap": 90, "scoped_cap": None, "stagger_s": 120},
}
DEAD_PID = 99_999_999                    # no process has this id, so agent/sessions.py treats a file of it as left over
SETUP_STATUS: dict[str, Any] = {
    "available": True, "reason": None, "manual": "docs/AGENT_HOOK.md", "exe": "C:/x/ClaudeUsageMonitor.exe",
    "settings_path": "C:/Users/t/.claude/settings.json", "errors": [],
    "hooks": {"state": "missing", "installed": 0, "total": 3, "events": {}}, "mcp": {"state": "missing"},
    "claude": {"found": True, "path": "C:/x/claude.exe", "version": "2.1.160", "min_version": "2.1.139", "supported": True},
}


class FakeSetup:
    """agent/setup.py's status, install and remove, recording their calls. Nothing here reads a real ~/.claude or runs claude."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.answers: dict[str, Any] = {
            "install": {"ok": True, "action": "install", "changed": ["Added the SessionStart hook."], "unchanged": [],
                        "backup": "C:/Users/t/.claude/settings.json.usage-monitor-backup-20261028-180509", "warnings": [],
                        "errors": [], "manual": None, "settings_path": SETUP_STATUS["settings_path"]},
            "remove": {"ok": False, "action": "remove", "changed": [], "unchanged": [], "backup": None, "warnings": [],
                       "errors": ["The Claude Code settings file is not valid JSON, so setup left it alone."],
                       "manual": None, "settings_path": SETUP_STATUS["settings_path"]},
        }

    def status(self) -> Any:
        self.calls.append("status")
        return SETUP_STATUS

    def act(self, action: str) -> Any:
        self.calls.append(action)
        return self.answers[action]

    def callbacks(self) -> dict[str, Callable[[], Any]]:
        return {"status": self.status, "install": lambda: self.act("install"), "remove": lambda: self.act("remove")}


def seed_sessions(folder: Path, guard: dict[str, Any], told: list[tuple[str, str]],
                  waiting: list[dict[str, Any]] | None = None, watching: list[dict[str, Any]] | None = None) -> None:
    """The files agent/sessions.py documents: hook-seen.json for the sessions told of this episode, waiting/<pid>.json,
    watching/<session>.json."""
    folder.mkdir(parents=True, exist_ok=True)
    seen = {sid: {"at": at, "steps": {}, "guard": {"episode": agent_guard.episode(guard), "told_at": at}}
            for sid, at in told}
    seen["session-of-an-older-episode"] = {"at": "2026-10-20T10:00:00Z", "steps": {},
                                          "guard": {"episode": "session@2026-10-20T14:00:00Z", "told_at": "2026-10-20T10:00:00Z"}}
    (folder / agent_sessions.SEEN_NAME).write_text(json.dumps(seen), encoding="utf-8")
    (folder / agent_sessions.WAITING_DIR).mkdir(exist_ok=True)
    for entry in waiting or []:
        (folder / agent_sessions.WAITING_DIR / f"{entry['pid']}.json").write_text(json.dumps(entry), encoding="utf-8")
    (folder / agent_sessions.WATCHING_DIR).mkdir(exist_ok=True)
    for entry in watching or []:
        (folder / agent_sessions.WATCHING_DIR / f"{entry['session_id']}.json").write_text(json.dumps(entry), encoding="utf-8")


@pytest.fixture
def guard_rig(make_server: Any, tmp_path: Path) -> types.SimpleNamespace:
    folder, fake, clock = tmp_path / "guard", FakeSetup(), FakeClock()
    server, rec = make_server(guard_dir=folder, setup_cb=fake.callbacks(), clock=clock)
    rec.state = dataclasses.replace(sample_state(), guard=HOLDING)
    return types.SimpleNamespace(server=server, rec=rec, folder=folder, setup=fake, clock=clock)


def get_guard(server: ApiServer) -> dict[str, Any]:
    status, _headers, body = request(server, "GET", "/api/guard")
    assert status == 200
    return json.loads(body)


def test_the_guard_settings_are_stored_and_reported(make_server: Any, settings: Settings) -> None:
    server, rec = make_server()
    defaults = json.loads(request(server, "GET", "/api/state")[2])["settings"]
    assert (defaults["guard_enabled"], defaults["guard_session_cap"], defaults["guard_weekly_cap"],
            defaults["guard_scoped_cap"], defaults["guard_resume_stagger_s"]) == (False, 95, 90, None, 120)
    payload = {"guard_enabled": True, "guard_session_cap": 80, "guard_weekly_cap": None, "guard_scoped_cap": 70,
               "guard_resume_stagger_s": 30}
    status, body = post_json(server, "/api/settings", payload)
    assert status == 200 and body["applied"] == payload and rec.applied[-1] == payload
    for key, value in payload.items():
        assert settings.get(key) == value and body["settings"][key] == value, key
    assert post_json(server, "/api/settings", {"guard_scoped_cap": 100, "guard_resume_stagger_s": 0})[0] == 200
    assert (settings.get("guard_scoped_cap"), settings.get("guard_resume_stagger_s")) == (100, 0)


@pytest.mark.parametrize("payload", [
    {"guard_enabled": "yes"}, {"guard_enabled": 1}, {"guard_enabled": None},
    {"guard_session_cap": 0}, {"guard_weekly_cap": 101}, {"guard_scoped_cap": -1}, {"guard_session_cap": 95.5},
    {"guard_weekly_cap": True}, {"guard_scoped_cap": "95"}, {"guard_session_cap": [95]},
    {"guard_resume_stagger_s": 601}, {"guard_resume_stagger_s": -1}, {"guard_resume_stagger_s": 1.5},
    {"guard_resume_stagger_s": True}, {"guard_resume_stagger_s": None}, {"guard_resume_stagger_s": "120"},
])
def test_a_bad_guard_value_is_a_400_and_applies_nothing(make_server: Any, settings: Settings, payload: dict[str, Any]) -> None:
    server, rec = make_server()
    status, body = post_json(server, "/api/settings", {"reduce_motion": True, **payload})
    assert status == 400 and next(iter(payload)) in body["error"]
    assert rec.applied == [] and settings.get("reduce_motion", False) is False and settings.get(next(iter(payload))) in (
        agent_guard.DEFAULTS.get(next(iter(payload))), None)


def test_the_guard_block_of_the_state_reaches_the_page(make_server: Any) -> None:
    server, rec = make_server()
    rec.state = dataclasses.replace(sample_state(), guard=HOLDING)
    assert json.loads(request(server, "GET", "/api/state")[2])["state"]["guard"] == HOLDING


def test_the_guard_endpoint_reports_the_state_the_sessions_told_and_waiting_and_the_setup(guard_rig: Any) -> None:
    told = [("11111111-aaaa", "2026-10-21T16:00:00Z"), ("22222222-bbbb", "2026-10-21T15:30:00Z")]
    here = {"pid": os.getpid(), "session_id": "33333333-cccc", "since": "2026-10-21T16:05:00Z", "cwd": "C:/Demo/atlas-web"}
    gone = {"pid": DEAD_PID, "session_id": "44444444-dddd", "since": "2026-10-21T15:00:00Z", "cwd": "C:/Demo/gone"}
    watched = {"pid": os.getpid(), "started": None, "session_id": "55555555-eeee", "since": "2026-10-21T15:55:00Z",
               "work": {"workflow": 1, "agent": 2}}
    seed_sessions(guard_rig.folder, HOLDING, told, [here, gone], [watched, {**watched, "pid": DEAD_PID, "session_id": "6666"}])
    answer = get_guard(guard_rig.server)
    assert set(answer) == {"guard", "told", "waiting", "watching", "setup"}
    assert answer["watching"] == [{key: value for key, value in watched.items() if key != "started"}]  # #41; a dead one: no
    assert answer["guard"] == HOLDING
    assert answer["told"] == [{"session_id": "22222222-bbbb", "told_at": "2026-10-21T15:30:00Z", "main": True, "agents": 0},
                              {"session_id": "11111111-aaaa", "told_at": "2026-10-21T16:00:00Z", "main": True, "agents": 0}]
    # this episode, oldest first; who heard it (#41): these records keep no agent list, so their conversations did
    assert answer["waiting"] == [here]                                                                 # a dead --wait counts for nothing
    assert answer["setup"] == SETUP_STATUS


def test_before_the_first_cycle_the_guard_is_empty_but_the_waiting_sessions_are_still_listed(guard_rig: Any) -> None:
    here = {"pid": os.getpid(), "session_id": None, "since": "2026-10-21T16:05:00Z", "cwd": None}
    seed_sessions(guard_rig.folder, HOLDING, [("11111111-aaaa", "2026-10-21T16:00:00Z")], [here])
    for state in (None, dataclasses.replace(sample_state(), guard={})):
        guard_rig.rec.state = state
        answer = get_guard(guard_rig.server)
        assert answer["guard"] == {} and answer["told"] == [] and answer["waiting"] == [here]


def test_with_no_session_files_the_lists_are_empty_and_nothing_is_created(guard_rig: Any) -> None:
    answer = get_guard(guard_rig.server)
    assert answer["told"] == [] and answer["waiting"] == [] and not guard_rig.folder.exists()


def test_the_guard_files_are_read_from_the_app_data_folder_unless_told_otherwise(make_server: Any, tmp_path: Path) -> None:
    server, rec = make_server(setup_cb=FakeSetup().callbacks())                   # no guard_dir: USAGE_MONITOR_APPDATA_DIR, as the app has it
    rec.state = dataclasses.replace(sample_state(), guard=HOLDING)
    here = {"pid": os.getpid(), "session_id": "s", "since": "2026-10-21T16:05:00Z", "cwd": "C:/Demo"}
    seed_sessions(tmp_path / "app", HOLDING, [("11111111-aaaa", "2026-10-21T16:00:00Z")], [here])
    answer = get_guard(server)
    assert [entry["session_id"] for entry in answer["told"]] == ["11111111-aaaa"] and answer["waiting"] == [here]
    assert request(server, "POST", "/api/guard/resume")[0] == 200
    assert (tmp_path / "app" / agent_sessions.RESUME_NAME).is_file()


# ── The setup status is slow to compute, so it is kept ────────────────────────────────

def test_the_setup_status_is_kept_for_a_while_and_looked_at_again_after(guard_rig: Any) -> None:
    get_guard(guard_rig.server)
    get_guard(guard_rig.server)
    assert guard_rig.setup.calls == ["status"]                                    # the second poll did not run claude again
    guard_rig.clock.now += server_mod.SETUP_STATUS_TTL_S - 1
    get_guard(guard_rig.server)
    assert guard_rig.setup.calls == ["status"]
    guard_rig.clock.now += 2
    get_guard(guard_rig.server)
    assert guard_rig.setup.calls == ["status", "status"]


def test_a_closed_dashboard_window_makes_the_next_look_a_fresh_one(make_server: Any, tmp_path: Path) -> None:
    fake = FakeSetup()
    server, _rec = make_server(guard_dir=tmp_path / "guard", setup_cb=fake.callbacks(), clock=FakeClock(),
                               dashboard_closed_cb=lambda pid: True)
    get_guard(server)
    assert post_json(server, "/api/dashboard/closed", {"pid": 4321})[0] == 200
    get_guard(server)
    assert fake.calls == ["status", "status"]


@pytest.mark.parametrize("action", ["install", "remove"])
def test_a_setup_click_makes_the_next_look_a_fresh_one(guard_rig: Any, action: str) -> None:
    get_guard(guard_rig.server)
    assert post_json(guard_rig.server, "/api/guard/setup", {"action": action})[0] == 200
    get_guard(guard_rig.server)
    assert guard_rig.setup.calls == ["status", action, "status"]


def setup_once_ready(server: ApiServer, ready: Callable[[Any], bool]) -> dict[str, Any]:
    """Poll /api/guard, as the card does, until its setup part passes ``ready`` (10 s at most); the last answer."""
    deadline = time.monotonic() + 10
    answer = get_guard(server)
    while not ready(answer["setup"]) and time.monotonic() < deadline:
        time.sleep(0.05)
        answer = get_guard(server)
    return answer


def test_polls_during_a_slow_look_at_the_setup_answer_at_once_and_share_that_look(make_server: Any, tmp_path: Path) -> None:
    """The first look starts claude twice, which takes seconds. Meanwhile /api/guard answers without the setup part
    (null), so the card shows its live part at once; one look serves every poll, and a later poll has its answer (#32)."""
    gate, entered, calls = threading.Event(), threading.Event(), []

    def slow() -> Any:
        calls.append("status")
        entered.set()
        gate.wait(10)
        return SETUP_STATUS

    server, rec = make_server(guard_dir=tmp_path / "guard", setup_cb={"status": slow})
    rec.state = dataclasses.replace(sample_state(), guard=HOLDING)
    answers: list[dict[str, Any]] = []
    threads = [threading.Thread(target=lambda: answers.append(get_guard(server))) for _ in range(3)]
    started = time.monotonic()
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert time.monotonic() - started < server_mod.SETUP_STATUS_WAIT_S + 3              # no poll waited for the look
    assert entered.is_set() and calls == ["status"]                                    # one look for all three
    assert len(answers) == 3 and all(a["setup"] is None and a["guard"] == HOLDING for a in answers)
    gate.set()
    assert setup_once_ready(server, lambda setup: setup is not None)["setup"] == SETUP_STATUS
    assert calls == ["status"]


def test_a_click_while_the_status_is_being_computed_is_not_undone_by_it(make_server: Any, tmp_path: Path) -> None:
    """A look that began before an install may end after it: it must not be kept as the answer for the next minute."""
    gate, entered, state = threading.Event(), threading.Event(), {"hooks": "missing"}

    def status() -> Any:
        seen = dict(state)
        entered.set()
        gate.wait(10)
        return {**SETUP_STATUS, "hooks": seen}

    def install() -> Any:
        state["hooks"] = "installed"
        return {"ok": True}

    server, _ = make_server(guard_dir=tmp_path / "guard", setup_cb={"status": status, "install": install})
    assert get_guard(server)["setup"] is None                                        # the look runs on without this poll
    assert entered.wait(10)
    assert post_json(server, "/api/guard/setup", {"action": "install"})[0] == 200
    gate.set()                                                                       # the old look ends after the click
    answer = setup_once_ready(server, lambda setup: setup is not None)
    assert answer["setup"]["hooks"] == {"hooks": "installed"}                        # the next look's answer, never the old one


def test_an_old_setup_status_is_shown_while_the_next_look_runs(make_server: Any, tmp_path: Path) -> None:
    """Past SETUP_STATUS_TTL_S the card keeps showing what it had, not a blank, until the new look is done."""
    gate, calls, clock = threading.Event(), [], FakeClock()
    gate.set()

    def status() -> Any:
        calls.append("status")
        gate.wait(10)
        return {**SETUP_STATUS, "look": len(calls)}

    server, _ = make_server(guard_dir=tmp_path / "guard", setup_cb={"status": status}, clock=clock)
    assert get_guard(server)["setup"]["look"] == 1
    gate.clear()                                                                     # the next look is slow
    clock.now += server_mod.SETUP_STATUS_TTL_S + 1
    assert get_guard(server)["setup"]["look"] == 1                                   # the old answer, without waiting
    assert calls == ["status", "status"]
    gate.set()
    assert setup_once_ready(server, lambda setup: setup["look"] == 2)["setup"]["look"] == 2


def test_a_setup_status_that_fails_is_an_unavailable_status_not_an_error(make_server: Any, tmp_path: Path) -> None:
    def broken() -> Any:
        raise RuntimeError("C:/private/place")

    server, _ = make_server(guard_dir=tmp_path / "guard", setup_cb={"status": broken})
    status, _headers, body = request(server, "GET", "/api/guard")
    answer = json.loads(body)
    assert status == 200 and answer["setup"]["available"] is False and b"private" not in body
    assert answer["setup"] == {**agent_setup.unavailable_status(""), "reason": {           # a Note, as the page gets it (#102)
        "text": "The setup status could not be read right now.", "code": "status_unreadable", "values": {}}}


def test_no_server_cache_holds_a_languages_words(make_server: Any, tmp_path: Path) -> None:
    """#102: what the server keeps for a while (the setup status for 10 minutes, the supporters list for an hour or a failure
    for 5 minutes, each report for 20 s, the themes) is the same bytes whatever the monitor's language: the page words it.
    Only the plain key page, which no script reads, is in the monitor's language."""
    db = tmp_path / "stats" / "usage.db"
    seed_usage_db(db)

    def asked(language: str) -> list[bytes]:
        def failing(url: str, timeout: float) -> bytes:
            raise urllib.error.URLError(TimeoutError("timed out"))

        server, _ = make_server(guard_dir=tmp_path / language, dev=True, supporters_opener=failing,
                                locale_provider=lambda: i18n.dev_locale(language), analytics_store=lambda: Store(db),
                                wall_clock=lambda: NOW, clock=FakeClock())
        answers = [request(server, "GET", path)[2] for path in ("/api/guard", "/api/supporters", "/api/themes")]
        reports = [request(server, "GET", "/api/analytics/" + name + ("?window=all" if name in ("cost", "efficiency", "sessions") else ""))
                   for name in REPORT_NAMES]
        assert all(status == 200 for status, _headers, _body in reports), language
        status, body = post_json(server, "/api/guard/setup", {"action": "install"})
        return answers + [body for _status, _headers, body in reports] + [json.dumps(body).encode()]

    english, french, pseudo = asked("en"), asked("fr"), asked(i18n.PSEUDO)
    assert english == french == pseudo
    assert b'"code":"dev_instance"' in english[0] and b'"code":"timed_out"' in english[1]
    assert b'"by_folder"' in english[3] and b'"alpha"' in english[3]                     # the cost report, with its rows


def test_without_a_status_callback_setup_is_unavailable(make_server: Any, tmp_path: Path) -> None:
    server, _ = make_server(guard_dir=tmp_path / "guard", setup_cb={})
    assert get_guard(server)["setup"]["available"] is False
    status, body = post_json(server, "/api/guard/setup", {"action": "install"})
    assert status == 501 and "not available" in body["error"]


# ── POST /api/guard/resume ────────────────────────────────────────────────────────────

def test_resume_now_writes_the_marker_the_waiting_sessions_look_for(guard_rig: Any) -> None:
    started = time.time() - 1
    assert not agent_sessions.resumed_since(guard_rig.folder, started)
    status, body = post_json(guard_rig.server, "/api/guard/resume", {})
    assert status == 200 and body == {"ok": True}
    assert (guard_rig.folder / agent_sessions.RESUME_NAME).is_file()
    assert agent_sessions.resumed_since(guard_rig.folder, started)
    assert request(guard_rig.server, "POST", "/api/guard/resume")[0] == 200       # no body at all is fine too, and so is again


def test_resume_now_drains_whatever_body_it_is_sent_and_refuses_an_oversized_one(guard_rig: Any) -> None:
    assert request(guard_rig.server, "POST", "/api/guard/resume", body=b'{"anything": [1, 2, 3]}')[0] == 200
    status, headers, _ = request(guard_rig.server, "POST", "/api/guard/resume", body=b"x" * (64 * 1024 + 1))
    assert status == 413 and headers.get("connection", "").lower() == "close"


def test_resume_now_failing_is_a_500_without_details(guard_rig: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(folder: Path) -> None:
        raise OSError(5, "C:/private/place is read-only")

    monkeypatch.setattr(agent_sessions, "resume_now", refuse)
    status, _headers, body = request(guard_rig.server, "POST", "/api/guard/resume")
    assert status == 500 and json.loads(body) == {"error": "could not record the resume request", "code": "resume_failed"}


# ── POST /api/guard/setup ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("action", ["install", "remove"])
def test_setup_returns_the_result_of_setup_as_it_is(guard_rig: Any, action: str) -> None:
    status, body = post_json(guard_rig.server, "/api/guard/setup", {"action": action})
    assert status == 200 and body == guard_rig.setup.answers[action]               # a refusal (ok false) is still a 200
    assert guard_rig.setup.calls == [action]


@pytest.mark.parametrize("payload", [{}, {"action": "gate"}, {"action": "Install"}, {"action": ["install"]}, {"action": None},
                                     {"action": 1}, {"act": "install"}, [], "install", None, 5])
def test_setup_takes_only_install_or_remove(guard_rig: Any, payload: Any) -> None:
    status, body = post_json(guard_rig.server, "/api/guard/setup", payload)
    assert status == 400 and body == {"error": 'action must be "install" or "remove"', "code": "setup_action"}
    assert guard_rig.setup.calls == []


def test_setup_with_a_body_that_is_not_json_is_a_400_that_does_not_echo_it(guard_rig: Any) -> None:
    status, _headers, body = request(guard_rig.server, "POST", "/api/guard/setup", body=b'{"action": "install", "x": abc123')
    assert status == 400 and b"abc123" not in body and guard_rig.setup.calls == []
    assert request(guard_rig.server, "POST", "/api/guard/setup")[0] == 400         # no body is not an action either


def test_setup_failing_is_a_500_without_details_and_the_status_is_looked_at_again(make_server: Any, tmp_path: Path) -> None:
    calls: list[str] = []

    def boom() -> Any:
        raise RuntimeError("C:/private/place")

    def status() -> Any:
        calls.append("status")
        return SETUP_STATUS

    server, _ = make_server(guard_dir=tmp_path / "guard", setup_cb={"status": status, "install": boom})
    get_guard(server)
    code, _headers, body = request(server, "POST", "/api/guard/setup", body=b'{"action": "install"}')
    assert code == 500 and b"private" not in body and json.loads(body) == {"error": "setup install failed", "code": "setup_failed",
                                                                            "values": {"action": "install"}}
    get_guard(server)
    assert calls == ["status", "status"]                                            # whatever it did half way, look again
    assert post_json(server, "/api/guard/setup", {"action": "remove"})[0] == 501    # no callback for that one


GUARD_ROUTES = [("GET", "/api/guard"), ("POST", "/api/guard/resume"), ("POST", "/api/guard/setup")]


@pytest.mark.parametrize(("method", "path"), GUARD_ROUTES)
def test_the_guard_routes_need_the_token_the_right_host_and_the_right_method(guard_rig: Any, method: str, path: str) -> None:
    body = b'{"action": "install"}' if method == "POST" else None
    assert request(guard_rig.server, method, path, body=body, token=False)[0] == 401
    assert request(guard_rig.server, method, path, body=body, host="evil.example:80")[0] == 403
    other = "GET" if method == "POST" else "POST"
    status, headers, _ = request(guard_rig.server, other, path, body=b"{}" if other == "POST" else None)
    assert status == 405 and headers["allow"] == method
    assert guard_rig.setup.calls == [] and not guard_rig.folder.exists()               # none of that reached the setup or the files


def test_the_guard_answers_carry_no_token_and_no_cors_header(guard_rig: Any) -> None:
    for status, headers, body in (request(guard_rig.server, "GET", "/api/guard"),
                                  request(guard_rig.server, "POST", "/api/guard/resume"),
                                  request(guard_rig.server, "POST", "/api/guard/setup", body=b'{"action": "install"}')):
        assert status == 200 and guard_rig.server.token.encode("ascii") not in body
        assert not [name for name in headers if name.startswith("access-control-")]


# ── Setup in a dev instance and from source ───────────────────────────────────────────

def test_a_dev_instance_never_sets_up_claude_code(make_server: Any, tmp_path: Path) -> None:
    """Like the Run entry, the user's Claude Code settings belong to the installed copy: a test build leaves them alone."""
    server, _ = make_server(dev=True, guard_dir=tmp_path / "guard")
    setup_status = get_guard(server)["setup"]
    assert setup_status["available"] is False and "dev instance" in setup_status["reason"]["text"]
    assert setup_status["reason"]["code"] == "dev_instance" and setup_status["reason"]["values"] == {"product": "Claude Code"}
    assert setup_status["manual"] == "docs/AGENT_HOOK.md"
    for action in ("install", "remove"):
        status, body = post_json(server, "/api/guard/setup", {"action": action})
        assert status == 200 and body["ok"] is False and body["action"] == action and "dev instance" in body["errors"][0]["text"]
        assert body["changed"] == [] and body["backup"] is None


def test_the_real_setup_is_the_default_and_from_source_it_says_so(make_server: Any, tmp_path: Path,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)                              # a source run: no exe to point hooks at
    server, _ = make_server(guard_dir=tmp_path / "guard")
    reason = {"text": agent_setup.NOT_INSTALLED_REASON, "code": "not_installed", "values": {}}    # as the page gets it (#102)
    assert get_guard(server)["setup"]["reason"] == reason
    status, body = post_json(server, "/api/guard/setup", {"action": "install"})
    assert status == 200 and body["ok"] is False and body["errors"] == [reason]
    assert not (tmp_path / "home" / ".claude").exists()                            # and nothing was written anywhere


# ── Dev isolation ──────────────────────────────────────────────────────────────────

def test_the_dev_environment_variable_makes_a_dev_server_whatever_the_flag_says(
        make_server: Any, registry: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture) -> None:
    """The flag comes from the caller; the variable comes from the shell that started the process. Either one
    keeps launch_on_startup away from the sign-in entry that the installed copy owns."""
    monkeypatch.setenv(server_mod.DEV_ENV, "1")
    server, rec = make_server(dev=False)
    assert server.dev is True
    assert json.loads(request(server, "GET", "/api/state")[2])["dev"] is True
    with caplog.at_level(logging.INFO, logger="usage_monitor.ui.server"):
        assert post_json(server, "/api/settings", {"launch_on_startup": True})[0] == 200
    assert registry["reads"] == 0 and registry["writes"] == [] and registry["deletes"] == 0
    assert any("not touched" in record.getMessage() and "dev instance" in record.getMessage()
               for record in caplog.records)
    state = json.loads(request(server, "GET", "/api/state")[2])
    assert state["settings"]["launch_on_startup"] is True and registry["reads"] == 0
    assert rec.applied[-1] == {"launch_on_startup": True}


@pytest.mark.parametrize("value", ["0", "", "true", "yes", "2"])
def test_only_usage_monitor_dev_instance_1_counts_for_the_server(make_server: Any, monkeypatch: pytest.MonkeyPatch,
                                                       value: str) -> None:
    monkeypatch.setenv(server_mod.DEV_ENV, value)
    server, _ = make_server(dev=False)
    assert server.dev is False


def test_a_dev_server_logs_that_the_run_entry_was_skipped(make_server: Any, registry: dict[str, Any],
                                                          caplog: pytest.LogCaptureFixture) -> None:
    server, _ = make_server(dev=True)
    with caplog.at_level(logging.INFO, logger="usage_monitor.ui.server"):
        post_json(server, "/api/settings", {"launch_on_startup": False})
    assert any("start with Windows is off in memory only" in record.getMessage() for record in caplog.records)
    assert registry["deletes"] == 0 and registry["value"] == '"C:/installed/ClaudeUsageMonitor.exe"'


def test_apply_settings_is_the_post_without_the_http(make_server: Any, settings: Settings,
                                                     themes_module: types.ModuleType) -> None:
    server, rec = make_server()
    assert server.apply_settings({"theme_id": "night_city"}) == {"theme_id": "night_city", "theme_variant": "cyan"}
    assert settings.get("theme_id") == "night_city" and rec.applied[-1]["theme_id"] == "night_city"
    for bad in ({"theme_id": "nope"}, [1], {"unknown": 1}, {"billing_day": 99}):
        with pytest.raises(ValueError):
            server.apply_settings(bad)


# ── JSON encoding ───────────────────────────────────────────────────────────────────

def test_to_jsonable_encodes_enums_datetimes_and_nan() -> None:
    assert to_jsonable(m.ApiStatus.RATE_LIMITED) == "rate_limited"
    assert to_jsonable(datetime(2026, 1, 2, 3, 4, 5, 678000, tzinfo=timezone.utc)) == "2026-01-02T03:04:05.678Z"
    assert to_jsonable(datetime(2026, 1, 2, 3, 4)) == "2026-01-02T03:04:00.000Z"  # naive is UTC
    local = datetime(2026, 1, 2, 12, 0, tzinfo=timezone(timedelta(hours=9)))
    assert to_jsonable(local) == "2026-01-02T03:00:00.000Z"
    assert to_jsonable(float("nan")) is None
    assert to_jsonable(float("inf")) is None
    assert to_jsonable((1, [2, 3])) == [1, [2, 3]]


def test_to_jsonable_drops_raw_and_keeps_derived_numbers() -> None:
    snapshot = m.UsageSnapshot(fetched_at=NOW, limits=[m.Limit(kind="session", group=None, percent=150.0,
                                                               severity=None, resets_at=None, is_active=True,
                                                               label="SESSION")], raw={"x": 1})
    encoded = to_jsonable(snapshot)
    assert "raw" not in encoded
    assert encoded["limits"][0]["fraction"] == pytest.approx(1.5)
    assert encoded["limits"][0]["resets_at"] is None
    totals = to_jsonable(m.TokenTotals(input=1, cache_read=3, cache_write_5m=1, cost_usd=2.0, nocache_cost_usd=3.0))
    assert totals["cache_hit_rate"] == pytest.approx(0.6)
    assert totals["caching_saved_usd"] == pytest.approx(1.0)


def test_to_jsonable_full_monitor_state_is_valid_json() -> None:
    state = sample_state(status=m.ApiStatus.PAUSED)
    text = json.dumps(to_jsonable(state), allow_nan=False)
    decoded = json.loads(text)
    assert decoded["status"] == "paused"
    assert decoded["plan"]["monthly_price_usd"] == 100.0
    assert decoded["burn"]["velocity"] == "NORMAL"
    assert decoded["ingest"]["files_total"] == 3


def test_iso_utc_helper_matches_the_encoder() -> None:
    assert server_mod.iso_utc(NOW) == "2026-10-21T16:12:00.000Z"


# ── Startup entry ───────────────────────────────────────────────────────────────────

def test_command_line_for_the_frozen_exe_is_the_quoted_exe_only(tmp_path: Path) -> None:
    exe = tmp_path / "Program Files" / "Claude Usage Monitor" / "ClaudeUsageMonitor.exe"
    assert startup.command_line(frozen=True, executable=str(exe)) == f'"{exe}"'


def test_command_line_from_source_uses_pythonw_and_main(tmp_path: Path) -> None:
    python = tmp_path / "venv with space" / "Scripts" / "python.exe"
    pythonw = python.with_name("pythonw.exe")
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    pythonw.write_bytes(b"")
    main = tmp_path / "repo" / "main.py"
    line = startup.command_line(frozen=False, executable=str(python), main_script=main)
    assert line == f'"{pythonw}" "{main}"'


def test_command_line_falls_back_to_python_when_pythonw_is_missing(tmp_path: Path) -> None:
    python = tmp_path / "python.exe"
    main = tmp_path / "main.py"
    assert startup.command_line(frozen=False, executable=str(python), main_script=main) == f'"{python}" "{main}"'


def test_pythonw_for_leaves_other_interpreters_alone(tmp_path: Path) -> None:
    other = tmp_path / "py3.exe"
    other.write_bytes(b"")
    (tmp_path / "pythonw.exe").write_bytes(b"")
    assert startup.pythonw_for(str(other)) == str(other)


def test_startup_enable_disable_and_repair(monkeypatch: pytest.MonkeyPatch) -> None:
    values: dict[str, str | None] = {"value": None}
    monkeypatch.setattr(startup, "_read_value", lambda: values["value"])
    monkeypatch.setattr(startup, "_write_value", lambda command: values.__setitem__("value", command))
    monkeypatch.setattr(startup, "_delete_value", lambda: values.__setitem__("value", None))
    monkeypatch.setattr(startup, "is_enabled", REAL_IS_ENABLED)  # real logic, fake storage
    monkeypatch.setattr(startup, "set_enabled", REAL_SET_ENABLED)
    installed = startup.command_line(frozen=True)

    assert startup.is_enabled() is False
    assert startup.repair_if_enabled(frozen=True) is False           # nothing to repair when absent
    startup.set_enabled(True)
    assert values["value"] == startup.command_line()
    assert startup.is_enabled() is True
    values["value"] = installed
    assert startup.repair_if_enabled(frozen=True) is False            # already correct
    values["value"] = '"C:/old place/ClaudeUsageMonitor.exe"'
    assert startup.repair_if_enabled(frozen=True) is True
    assert values["value"] == installed
    values["value"] = '"C:/old place/ClaudeUsageMonitor.exe"'
    startup.set_enabled(True)                               # overwrites an entry that points elsewhere, on request
    assert values["value"] == startup.command_line()
    startup.set_enabled(False)
    assert values["value"] is None
    startup.set_enabled(False)                              # removing twice is fine
    assert startup.is_enabled() is False


def test_only_the_frozen_build_repairs_the_startup_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    """From source, repair_if_enabled would point an installed copy's entry at the checkout."""
    operations: list[str] = []
    entry = '"C:/Users/me/AppData/Local/Programs/Claude Usage Monitor/ClaudeUsageMonitor.exe"'
    monkeypatch.setattr(startup, "_read_value", lambda: operations.append("read") or entry)
    monkeypatch.setattr(startup, "_write_value", lambda command: operations.append("write"))
    monkeypatch.setattr(startup, "_delete_value", lambda: operations.append("delete"))

    monkeypatch.delattr(sys, "frozen", raising=False)                  # running from source
    assert startup.repair_if_enabled() is False
    assert startup.repair_if_enabled(frozen=False) is False
    assert operations == []                                            # not even a read

    monkeypatch.setattr(sys, "frozen", True, raising=False)            # the installed build asks sys.frozen
    assert startup.repair_if_enabled() is True
    assert operations == ["read", "write"]


def test_is_enabled_never_raises_when_the_registry_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> str:
        raise PermissionError("denied")

    monkeypatch.setattr(startup, "_read_value", refuse)
    monkeypatch.setattr(startup, "is_enabled", REAL_IS_ENABLED)
    assert startup.is_enabled() is False


class _FakeStartupRegistry:
    """The Run value and its StartupApproved record in memory, under startup's registry primitives."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, run: str | None = None, approval: Any = None) -> None:
        self.run, self.approval, self.writes, self.deletes = run, approval, [], []
        monkeypatch.setattr(startup, "_read_value", lambda: self.run)
        monkeypatch.setattr(startup, "_write_value", self._write)
        monkeypatch.setattr(startup, "_delete_value", self._delete)
        monkeypatch.setattr(startup, "_read_approval", lambda: self.approval)
        monkeypatch.setattr(startup, "_clear_approval", self._clear)
        monkeypatch.setattr(startup, "is_enabled", REAL_IS_ENABLED)
        monkeypatch.setattr(startup, "set_enabled", REAL_SET_ENABLED)

    def _write(self, command: str) -> None:
        self.run = command
        self.writes.append(command)

    def _delete(self) -> None:
        self.run = None
        self.deletes.append("run")

    def _clear(self) -> None:
        self.approval = None
        self.deletes.append("approval")


def _record(first_byte: int) -> bytes:
    """What Windows stores under StartupApproved: a state DWORD, then a FILETIME (all zero when never turned off)."""
    return bytes([first_byte, 0, 0, 0]) + bytes(8)


ENTRY = '"C:/Users/me/AppData/Local/Programs/Claude Usage Monitor/ClaudeUsageMonitor.exe"'


@pytest.mark.parametrize("record", [None, _record(0x02), _record(0x06), _record(0x00), b"", 2, 6],
                         ids=["no record", "02 enabled", "06 enabled", "00", "empty", "dword 2", "dword 6"])
def test_the_entry_reads_as_on_unless_windows_turned_it_off(monkeypatch: pytest.MonkeyPatch, record: Any) -> None:
    _FakeStartupRegistry(monkeypatch, run=ENTRY, approval=record)
    assert startup.is_enabled() is True


@pytest.mark.parametrize("record", [_record(0x03), _record(0x07), _record(0x01), b"\x03", 3, 1],
                         ids=["03 (Task Manager)", "07", "01", "short 03", "dword 3", "dword 1"])
def test_an_entry_turned_off_in_task_manager_or_settings_reads_as_off(monkeypatch: pytest.MonkeyPatch,
                                                                       record: Any) -> None:
    """The Run value stays, the StartupApproved record says off, and Windows does not start the app at sign-in."""
    _FakeStartupRegistry(monkeypatch, run=ENTRY, approval=record)
    assert startup.is_enabled() is False


def test_no_run_entry_is_off_whatever_the_record_says(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeStartupRegistry(monkeypatch, run=None, approval=_record(0x02))
    assert startup.is_enabled() is False


def test_an_unreadable_record_does_not_switch_the_entry_off(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _FakeStartupRegistry(monkeypatch, run=ENTRY)

    def refuse() -> bytes:
        raise PermissionError("denied")

    monkeypatch.setattr(startup, "_read_approval", refuse)
    assert startup.is_enabled() is True
    startup.set_enabled(True)
    assert registry.run == startup.command_line()


def test_turning_the_switch_on_lifts_a_turned_off_record(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _FakeStartupRegistry(monkeypatch, run=ENTRY, approval=_record(0x03))
    assert startup.is_enabled() is False
    startup.set_enabled(True)
    assert registry.approval is None and registry.run == startup.command_line()
    assert startup.is_enabled() is True


def test_turning_the_switch_on_when_nothing_is_there_yet_clears_a_stale_off_record(
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Windows keeps the record after the Run value is gone, so off, then on again in the app must still start."""
    registry = _FakeStartupRegistry(monkeypatch, run=None, approval=_record(0x03))
    startup.set_enabled(True)
    assert startup.is_enabled() is True and registry.approval is None


def test_turning_the_switch_on_leaves_an_enabled_record_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _FakeStartupRegistry(monkeypatch, run=None, approval=_record(0x02))
    startup.set_enabled(True)
    assert registry.approval == _record(0x02) and "approval" not in registry.deletes


def test_turning_the_switch_off_and_the_launch_repair_leave_the_record_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _FakeStartupRegistry(monkeypatch, run='"C:/old place/ClaudeUsageMonitor.exe"', approval=_record(0x03))
    assert startup.repair_if_enabled(frozen=True) is True               # a moved install is repointed ...
    assert registry.run == startup.command_line(frozen=True)
    assert registry.approval == _record(0x03)                           # ... but Windows' record is not ours to change
    assert startup.is_enabled() is False
    startup.set_enabled(False)
    assert registry.run is None and registry.approval == _record(0x03)
    assert "approval" not in registry.deletes


def test_a_record_that_cannot_be_cleared_fails_the_switch_instead_of_pretending(monkeypatch: pytest.MonkeyPatch) -> None:
    registry = _FakeStartupRegistry(monkeypatch, run=ENTRY, approval=_record(0x03))

    def refuse() -> None:
        raise PermissionError("denied")

    monkeypatch.setattr(startup, "_clear_approval", refuse)
    with pytest.raises(OSError):
        startup.set_enabled(True)
    assert registry.writes == []                                        # nothing half done
    assert startup.is_enabled() is False


@ui_only
def test_registry_round_trip_under_a_throwaway_key(monkeypatch: pytest.MonkeyPatch) -> None:
    if sys.platform != "win32":
        pytest.skip("Windows only")
    import winreg
    key_path = rf"Software\ClaudeUsageMonitorTests-{os.getpid()}"
    approved_path = rf"Software\ClaudeUsageMonitorTests-{os.getpid()}-approved"    # never the real StartupApproved key
    monkeypatch.setattr(startup, "RUN_KEY", key_path)
    monkeypatch.setattr(startup, "APPROVED_KEY", approved_path)
    monkeypatch.setattr(startup, "is_enabled", REAL_IS_ENABLED)
    monkeypatch.setattr(startup, "set_enabled", REAL_SET_ENABLED)
    monkeypatch.setattr(startup, "_read_approval", ORIGINAL_READ_APPROVAL)
    monkeypatch.setattr(startup, "_clear_approval", ORIGINAL_CLEAR_APPROVAL)
    try:
        startup.set_enabled(True)
        assert startup.is_enabled() is True
        assert startup._read_value() == startup.command_line()
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, approved_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, startup.VALUE_NAME, 0, winreg.REG_BINARY, _record(0x03))   # as Task Manager does
        assert startup._read_approval() == _record(0x03)
        assert startup.is_enabled() is False                            # the Run value is still there
        startup.set_enabled(True)
        assert startup._read_approval() is None and startup.is_enabled() is True
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, approved_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, startup.VALUE_NAME, 0, winreg.REG_BINARY, _record(0x06))
        assert startup.is_enabled() is True
        startup.set_enabled(False)
        assert startup.is_enabled() is False
    finally:
        for path in (key_path, approved_path):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
            except FileNotFoundError:
                pass


# ── Dashboard launcher and child ───────────────────────────────────────────────────

def test_build_command_frozen_and_source(tmp_path: Path) -> None:
    exe = tmp_path / "ClaudeUsageMonitor.exe"
    assert dashboard.build_command(4321, frozen=True, executable=str(exe)) == [
        str(exe), "--dashboard", "--port", "4321"]
    python = tmp_path / "python.exe"
    main = tmp_path / "main.py"
    assert dashboard.build_command(9, frozen=False, executable=str(python), main_script=main) == [
        str(python), str(main), "--dashboard", "--port", "9"]


def test_colorref_is_bgr_order() -> None:
    assert dashboard.colorref("#090909") == 0x090909
    assert dashboard.colorref("#ff0000") == 0x0000FF
    assert dashboard.colorref("#00ff00") == 0x00FF00
    assert dashboard.colorref("#0000ff") == 0xFF0000
    for bad in ("090909", "#0909", "#zzzzzz", None, 123):
        with pytest.raises(ValueError):
            dashboard.colorref(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("url, allowed", [
    ("https://github.com/Godimas101/claude-usage-monitor", True),
    ("https://github.com/Godimas101/claude-usage-monitor/issues/new?template=bug_report.md&labels=bug", True),
    ("https://patreon.com/Godimas101", True),
    ("http://github.com/Godimas101", False),
    ("https://evil.example/github.com", False),
    ("https://github.com.evil.example/", False),
    ("javascript:alert(1)", False),
    ("file:///C:/Windows/win.ini", False),
    (None, False),
    ("https://github.com/" + "a" * 3000, False),
])
def test_open_external_allows_only_listed_https_hosts(url: Any, allowed: bool) -> None:
    assert dashboard._external_allowed(url) is allowed


def test_dashboard_api_rejects_bad_colours_without_touching_windows() -> None:
    api = dashboard.DashboardApi("tok")
    assert api.get_token() == "tok"
    assert api.set_chrome("not-a-colour", "#ffffff", "#000000", True) is False
    assert api.open_external("http://github.com/x") is False


def test_dashboard_api_does_not_expose_private_methods() -> None:
    exposed = {name for name in dir(dashboard.DashboardApi) if not name.startswith("_")}
    assert exposed == {"get_token", "set_chrome", "open_external", "save_export", "allow_focus"}


def test_the_window_finder_has_a_public_name_and_keeps_the_old_one() -> None:
    assert callable(dashboard.find_window_of) and dashboard._find_window_of is dashboard.find_window_of
    assert dashboard.find_window_of(2**31 - 5) is None                          # no such process, no window


# ── save_export: the export through the native save dialog ─────────────────────────

class SaveWindow:
    """A pywebview window double that answers the save dialog and remembers how it was asked."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.calls: list[dict[str, Any]] = []

    def create_file_dialog(self, dialog_type: Any = None, directory: str = "", allow_multiple: bool = False,
                           save_filename: str = "", file_types: Any = ()) -> Any:
        self.calls.append({"dialog_type": dialog_type, "save_filename": save_filename,
                           "file_types": tuple(file_types)})
        return self.answer() if callable(self.answer) else self.answer


@pytest.fixture
def fake_webview(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    module = types.ModuleType("webview")
    module.FileDialog = types.SimpleNamespace(OPEN=10, FOLDER=20, SAVE=30)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "webview", module)
    return module


def saving_api(stats: StatsRig, answer: Any, token: str | None = None) -> tuple[dashboard.DashboardApi, SaveWindow]:
    api = dashboard.DashboardApi(token or stats.server.token, f"http://127.0.0.1:{stats.server.port}")
    window = SaveWindow(answer)
    api._bind(window)
    return api, window


def test_save_export_writes_the_download_where_the_dialog_says(stats: StatsRig, tmp_path: Path,
                                                               fake_webview: types.ModuleType) -> None:
    target = tmp_path / "out" / "mine.csv"
    target.parent.mkdir()
    api, window = saving_api(stats, lambda: (str(target),))
    result = api.save_export("csv")
    assert result == {"ok": True, "path": str(target), "error": None}
    assert target.read_bytes() == stats.get("/api/export?format=csv")[2]
    call = window.calls[0]
    assert call["dialog_type"] == 30
    assert call["save_filename"] == f"claude-usage-daily-{NOW.astimezone().date().isoformat()}.csv"
    assert call["file_types"] == ("CSV file (*.csv)", "All files (*.*)")
    assert [entry.name for entry in target.parent.iterdir()] == ["mine.csv"], "no temporary file is left behind"


def test_the_save_dialog_labels_follow_the_pages_language(stats: StatsRig, tmp_path: Path, fake_webview: types.ModuleType,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """#102: the page passes its language, and the save dialog's two labels are that catalog's (history.export.<fmt>.filter
    and history.export.all.filter): English's as before; another language's when it has them; the pseudo-locale's, which
    pywebview still takes. No language, one the page cannot be in, or a label pywebview would refuse: English's."""
    target = tmp_path / "x.csv"

    def labels(fmt: str, *lang: Any) -> tuple[str, ...]:
        api, window = saving_api(stats, lambda: (str(target),))
        assert api.save_export(fmt, *lang)["ok"] is True
        return window.calls[0]["file_types"]

    assert labels("csv") == labels("csv", "en") == labels("csv", None) == ("CSV file (*.csv)", "All files (*.*)")
    assert labels("json", "en") == ("JSON file (*.json)", "All files (*.*)")
    pseudo = labels("json", "pseudo")
    assert pseudo == (i18n.pseudo_filter("JSON file (*.json)"), i18n.pseudo_filter("All files (*.*)"))
    assert all(i18n.FILE_FILTER.match(label) for label in pseudo) and pseudo[0] != "JSON file (*.json)"
    french = {"history.export.csv.filter": "Fichier CSV (*.csv)", "history.export.all.filter": "Tous les fichiers: (*.*)"}
    english = i18n.load_catalog("en").english()
    monkeypatch.setattr(i18n, "app_catalog", lambda language: i18n.Catalog("fr", french, english) if language == "fr"
                        else i18n.load_catalog(language))
    assert labels("csv", "fr") == ("Fichier CSV (*.csv)", "All files (*.*)")      # the second is off pywebview's rule
    assert labels("json", "fr") == ("JSON file (*.json)", "All files (*.*)")        # a key it lacks: English's
    assert labels("csv", "zz") == labels("csv", "<b>") == ("CSV file (*.csv)", "All files (*.*)")


def test_save_export_json_works_with_a_pywebview_that_only_has_the_old_constant(
        stats: StatsRig, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = types.ModuleType("webview")
    old.SAVE_DIALOG = 30  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "webview", old)
    target = tmp_path / "rollups.json"
    api, window = saving_api(stats, target)                                    # a bare path string is fine too
    assert api.save_export("json") == {"ok": True, "path": str(target), "error": None}
    assert json.loads(target.read_bytes())["basis"] == analytics.BASIS
    assert window.calls[0]["dialog_type"] == 30 and window.calls[0]["file_types"][0] == "JSON file (*.json)"
    assert window.calls[0]["save_filename"].endswith(".json")


@pytest.mark.parametrize("cancelled", [None, (), []])
def test_a_cancelled_dialog_is_not_an_error_and_writes_nothing(stats: StatsRig, tmp_path: Path,
                                                               fake_webview: types.ModuleType,
                                                               cancelled: Any) -> None:
    api, window = saving_api(stats, cancelled)
    assert api.save_export("csv") == {"ok": False, "path": None, "error": None}
    assert len(window.calls) == 1 and not list(tmp_path.glob("*.csv"))


def test_a_name_without_an_extension_gets_the_formats(stats: StatsRig, tmp_path: Path,
                                                      fake_webview: types.ModuleType) -> None:
    api, _ = saving_api(stats, (str(tmp_path / "report"),))
    result = api.save_export("json")
    assert result["ok"] is True and result["path"] == str(tmp_path / "report.json")
    assert (tmp_path / "report.json").is_file() and not (tmp_path / "report").exists()


@pytest.mark.parametrize("fmt", ["xml", "", "CSV", "csv ", None, 7, "../x"])
def test_save_export_only_knows_csv_and_json_and_does_not_ask_the_monitor_otherwise(
        stats: StatsRig, fake_webview: types.ModuleType, fmt: Any) -> None:
    api, window = saving_api(stats, lambda: pytest.fail("no dialog for a format that does not exist"))
    result = api.save_export(fmt)
    assert result == {"ok": False, "path": None, "error": "the format must be csv or json", "code": "format", "values": {}}
    assert window.calls == [] and stats.opened == []


def test_the_dialog_is_shown_only_after_the_monitor_has_produced_the_export(stats: StatsRig, tmp_path: Path,
                                                                            fake_webview: types.ModuleType) -> None:
    """A refused or failed fetch must not first make the user pick a place to save nothing."""
    api, window = saving_api(stats, lambda: (str(tmp_path / "x.csv"),), token="not the monitor's token")
    result = api.save_export("csv")
    assert result == {"ok": False, "path": None, "error": "the monitor answered 401", "code": "http", "values": {"status": 401}}
    assert window.calls == [] and not (tmp_path / "x.csv").exists()


def test_a_monitor_that_cannot_be_reached_is_an_error_not_an_exception(
        tmp_path: Path, fake_webview: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    class Unreachable:
        def open(self, request: Any, timeout: float = 0) -> Any:
            raise urllib.error.URLError(ConnectionRefusedError(10061, "nobody is listening"))

    monkeypatch.setattr(dashboard, "_local_opener", lambda: Unreachable())    # a refused connect takes 2 s on Windows
    api = dashboard.DashboardApi("tok", "http://127.0.0.1:9")
    window = SaveWindow(lambda: (str(tmp_path / "x.csv"),))
    api._bind(window)
    assert api.save_export("csv") == {"ok": False, "path": None, "error": "the monitor could not be reached",
                                      "code": "unreachable", "values": {}}
    assert window.calls == []


def test_a_file_that_cannot_be_written_is_reported_with_its_name(stats: StatsRig, tmp_path: Path,
                                                                 fake_webview: types.ModuleType) -> None:
    api, _ = saving_api(stats, (str(tmp_path / "no such folder" / "x.csv"),))
    result = api.save_export("csv")
    assert result["ok"] is False and result["path"] is None and result["error"].startswith("could not write x.csv")


def test_a_failed_write_leaves_the_file_the_user_chose_to_overwrite_as_it_was(
        stats: StatsRig, tmp_path: Path, fake_webview: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "keep.csv"
    target.write_bytes(b"precious")

    def refuse(src: str, dst: Any) -> None:
        raise PermissionError(13, "the file is open in another program")

    monkeypatch.setattr(dashboard.os, "replace", refuse)
    api, _ = saving_api(stats, (str(target),))
    result = api.save_export("csv")
    assert result["ok"] is False and "open in another program" in result["error"]
    assert target.read_bytes() == b"precious"
    assert [entry.name for entry in tmp_path.glob("keep*")] == ["keep.csv"], "the temporary file is removed"


def test_an_export_that_is_too_big_or_a_base_that_is_not_the_monitors_is_said_so(
        stats: StatsRig, tmp_path: Path, fake_webview: types.ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    api, window = saving_api(stats, lambda: (str(tmp_path / "x.csv"),))
    monkeypatch.setattr(dashboard, "MAX_EXPORT_BYTES", 5)
    assert api.save_export("csv") == {"ok": False, "path": None, "error": "the export is larger than 16 MB",
                                      "code": "too_large", "values": {}}
    elsewhere = dashboard.DashboardApi("tok", "http://example.com:80")
    elsewhere._bind(window)
    result = elsewhere.save_export("csv")
    assert result["ok"] is False and "only read from the monitor on this machine" in result["error"]
    assert window.calls == [] and not (tmp_path / "x.csv").exists()


def test_save_export_before_the_window_exists_is_an_error(stats: StatsRig) -> None:
    api = dashboard.DashboardApi(stats.server.token, f"http://127.0.0.1:{stats.server.port}")
    assert api.save_export("csv") == {"ok": False, "path": None, "error": "the dashboard window is not ready",
                                      "code": "not_ready", "values": {}}


def test_a_dialog_that_raises_becomes_an_error_for_the_page(stats: StatsRig, fake_webview: types.ModuleType,
                                                            caplog: pytest.LogCaptureFixture) -> None:
    def broken() -> Any:
        raise RuntimeError("the dialog blew up")

    api, _ = saving_api(stats, broken)
    with caplog.at_level(logging.ERROR, logger="usage_monitor.ui.dashboard"):
        assert api.save_export("csv") == {"ok": False, "path": None, "error": "could not save the export",
                                          "code": "save_failed", "values": {}}
    assert "save_export failed" in caplog.text
    assert api.save_export("xml")["error"] == "the format must be csv or json"   # and the next call still works


def test_only_one_save_dialog_is_open_at_a_time(stats: StatsRig, tmp_path: Path,
                                                fake_webview: types.ModuleType) -> None:
    release, shown = threading.Event(), threading.Event()

    def slow_dialog() -> Any:
        shown.set()
        assert release.wait(10)
        return (str(tmp_path / "late.csv"),)

    api, _ = saving_api(stats, slow_dialog)
    first: list[dict[str, Any]] = []
    worker = threading.Thread(target=lambda: first.append(api.save_export("csv")))
    worker.start()
    try:
        assert shown.wait(5)
        assert api.save_export("csv") == {"ok": False, "path": None, "error": "a save dialog is already open",
                                          "code": "dialog_open", "values": {}}
    finally:
        release.set()
        worker.join(10)
    assert first and first[0]["ok"] is True
    assert api.save_export("csv")["error"] != "a save dialog is already open"   # the lock was let go


@pytest.mark.parametrize("base", [
    "http://example.com:80", "http://localhost:5000", "http://127.0.0.1", "http://127.0.0.1:5000/",
    "https://127.0.0.1:5000", "http://127.0.0.1:5000/api", "http://127.0.0.1.evil.example:5000",
    "http://user@127.0.0.1:5000", "", "file:///C:/x",
])
def test_the_export_is_only_ever_requested_from_the_monitor_on_this_machine(base: str) -> None:
    with pytest.raises(ValueError):
        dashboard.fetch_export(base, "tok", "csv")
    with pytest.raises(ValueError):
        dashboard.fetch_export("http://127.0.0.1:5000", "tok", "xml")


@contextlib.contextmanager
def tiny_server(respond: Callable[[http.server.BaseHTTPRequestHandler], None]) -> Iterator[tuple[int, list[dict[str, str]]]]:
    """A one-route HTTP server on loopback that records what it was asked and answers through ``respond``."""
    seen: list[dict[str, str]] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen.append({"path": self.path, "token": self.headers.get("X-Monitor-Token", ""),
                         "host": self.headers.get("Host", "")})
            respond(self)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield httpd.server_address[1], seen
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(5)


def answer_with(body: bytes, disposition: str | None = None) -> Callable[[http.server.BaseHTTPRequestHandler], None]:
    def respond(handler: http.server.BaseHTTPRequestHandler) -> None:
        handler.send_response(200)
        handler.send_header("Content-Length", str(len(body)))
        if disposition is not None:
            handler.send_header("Content-Disposition", disposition)
        handler.end_headers()
        handler.wfile.write(body)

    return respond


def test_fetch_export_sends_the_token_and_takes_the_suggested_name() -> None:
    respond = answer_with(b"date,requests\r\n", 'attachment; filename="claude-usage-daily-2026-01-02.csv"')
    with tiny_server(respond) as (port, seen):
        body, name = dashboard.fetch_export(f"http://127.0.0.1:{port}", "tok-1", "csv")
    assert body == b"date,requests\r\n" and name == "claude-usage-daily-2026-01-02.csv"
    assert seen == [{"path": "/api/export?format=csv", "token": "tok-1", "host": f"127.0.0.1:{port}"}]


@pytest.mark.parametrize("header", [
    'attachment; filename="../../evil.csv"', 'attachment; filename="claude-usage-daily-2026-01-02.exe"',
    'attachment; filename="C:\\\\Windows\\\\x.csv"', 'attachment; filename="claude-usage-daily-2026-1-2.csv"',
    "attachment", None,
])
def test_a_suggested_name_that_is_not_ours_is_replaced_by_one_made_here(header: str | None) -> None:
    with tiny_server(answer_with(b"x", header)) as (port, _seen):
        _body, name = dashboard.fetch_export(f"http://127.0.0.1:{port}", "tok", "json")
    assert name == f"claude-usage-daily-{datetime.now().date().isoformat()}.json"


def test_an_export_over_the_size_limit_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dashboard, "MAX_EXPORT_BYTES", 10)
    with tiny_server(answer_with(b"x" * 11)) as (port, _seen):
        with pytest.raises(ValueError, match="larger than"):
            dashboard.fetch_export(f"http://127.0.0.1:{port}", "tok", "csv")
    with tiny_server(answer_with(b"x" * 10)) as (port, _seen):
        assert dashboard.fetch_export(f"http://127.0.0.1:{port}", "tok", "csv")[0] == b"x" * 10


def test_a_redirect_is_never_followed_so_the_token_stays_on_the_monitor() -> None:
    with tiny_server(answer_with(b"elsewhere")) as (other_port, other_seen):
        def redirect(handler: http.server.BaseHTTPRequestHandler) -> None:
            handler.send_response(302)
            handler.send_header("Location", f"http://127.0.0.1:{other_port}/steal")
            handler.send_header("Content-Length", "0")
            handler.end_headers()

        with tiny_server(redirect) as (port, seen):
            base = f"http://127.0.0.1:{port}"
            with pytest.raises(urllib.error.HTTPError) as caught:
                dashboard.fetch_export(base, "tok", "csv")
            assert caught.value.code == 302
            with pytest.raises(urllib.error.HTTPError):
                dashboard._api_call(base, "tok", "GET", "/api/state")           # the settings calls are no different
            assert len(seen) == 2
    assert other_seen == []


def _areas(*boxes: tuple[int, int, int, int]) -> list[Any]:
    from usage_monitor.ui.platform import Rect

    return [Rect(*box) for box in boxes]


ONE_SCREEN = (0, 0, 3440, 1392)
TWO_SCREENS = [(0, 0, 1920, 1032), (1920, 0, 3840, 1080)]


@pytest.mark.parametrize("left, top, expected", [
    (100, 100, None),                  # comfortably on the screen
    (2240, 612, None),                 # flush with the bottom right corner
    (-1000, 100, None),                # mostly off to the left, but 200 px of the title bar can be grabbed
    (-4, 100, None),
    (100, -4, None),                   # the top edge may hang over a little
    (9000, 100, (2240, 100)),          # the monitor it was on is gone: pulled back to the right edge
    (-5000, 100, (0, 100)),
    (100, 5000, (100, 612)),
    (100, -200, (100, 0)),
    (-1100, 100, (0, 100)),            # only 100 px of the title bar left on screen
    (3400, 100, (2240, 100)),
    (100, 1380, (100, 612)),           # the title bar is under the taskbar
])
def test_a_window_whose_title_bar_is_off_screen_is_moved_onto_one(left: int, top: int,
                                                                  expected: tuple[int, int] | None) -> None:
    assert dashboard.on_screen_position(left, top, 1200, 780, _areas(ONE_SCREEN)) == expected


def test_on_screen_placement_picks_the_screen_it_is_closest_to() -> None:
    areas = _areas(*TWO_SCREENS)
    assert dashboard.on_screen_position(2000, 100, 1200, 780, areas) is None           # on the second screen
    assert dashboard.on_screen_position(9000, 100, 1200, 780, areas) == (2640, 100)    # nearest is the second
    assert dashboard.on_screen_position(-9000, 100, 1200, 780, areas) == (0, 100)      # nearest is the first
    assert dashboard.on_screen_position(1900, 100, 1200, 780, areas) is None           # straddling both: reachable


def test_on_screen_placement_does_nothing_without_screen_information() -> None:
    assert dashboard.on_screen_position(9000, 100, 1200, 780, []) is None
    assert dashboard.reachable(9000, 100, 1200, 780, []) is False


@pytest.mark.parametrize("scale", [1.0, 1.25, 1.5, 2.0])
def test_on_screen_placement_is_the_same_at_every_display_scale(scale: float) -> None:
    """Window and screens are both physical pixels of the live process, so the display scale cancels."""
    width, height = round(1200 * scale), round(780 * scale)
    areas = _areas((0, 0, round(3440 * scale), round(1392 * scale)))
    assert dashboard.on_screen_position(round(100 * scale), round(100 * scale), width, height, areas) is None
    moved = dashboard.on_screen_position(round(9000 * scale), round(100 * scale), width, height, areas)
    assert moved == (round(3440 * scale) - width, round(100 * scale))


class _NativeWindow:
    """A pywebview window double: just enough for _native_handle."""

    def __init__(self, handle: int | None = 4242) -> None:
        handle_object = types.SimpleNamespace(ToInt64=lambda: handle) if handle is not None else None
        self.native = types.SimpleNamespace(Handle=handle_object) if handle is not None else None


def test_keep_on_screen_moves_an_unreachable_window_and_leaves_a_reachable_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    moves: list[tuple[int, int, int]] = []
    rect = {"value": (9000, 100, 10200, 880)}
    monkeypatch.setattr(dashboard, "_window_rect", lambda hwnd: rect["value"])
    monkeypatch.setattr(dashboard, "_screen_areas", lambda: _areas(ONE_SCREEN))
    monkeypatch.setattr(dashboard, "_move_window", lambda hwnd, x, y: moves.append((hwnd, x, y)) or True)

    assert dashboard.keep_on_screen(_NativeWindow()) is True
    assert moves == [(4242, 2240, 100)]
    rect["value"] = (100, 100, 1300, 880)
    assert dashboard.keep_on_screen(_NativeWindow()) is False
    assert len(moves) == 1


def test_keep_on_screen_never_raises_into_the_window_code(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(hwnd: int) -> None:
        raise OSError("no such window")

    monkeypatch.setattr(dashboard, "_window_rect", broken)
    assert dashboard.keep_on_screen(_NativeWindow()) is False
    assert dashboard.keep_on_screen(_NativeWindow(handle=None)) is False        # the window does not exist yet


class FakeEvent(list):
    """Stands in for pywebview's Event: += adds a handler and returns the same object; set / is_set / wait work as its own."""

    def __init__(self) -> None:
        super().__init__()
        self._flag = threading.Event()

    def __iadd__(self, handler: Any) -> "FakeEvent":
        self.append(handler)
        return self

    def set(self) -> None:
        self._flag.set()

    def is_set(self) -> bool:
        return self._flag.is_set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._flag.wait(timeout)


class FakeEvents:
    def __init__(self) -> None:
        self.moved = FakeEvent()
        self.resized = FakeEvent()
        self.closing = FakeEvent()
        self.closed = FakeEvent()
        self.before_show = FakeEvent()
        self.loaded = FakeEvent()


class FakeWindow:
    """A pywebview window as dashboard_main drives it."""

    def __init__(self, x: int = 1, y: int = 2, width: int = 1200, height: int = 780) -> None:
        self.events = FakeEvents()
        self.native = None
        self.x, self.y, self.width, self.height = x, y, width, height
        self.exposed: list[str] = []
        self.destroyed = False

    def expose(self, *functions: Any) -> None:
        self.exposed += [function.__name__ for function in functions]

    def destroy(self) -> None:
        self.destroyed = True
        self.events.closed.set()


def _no_loop(func: Any = None, *args: Any, **kwargs: Any) -> None:
    """A webview.start that returns at once, as if the user had closed the window."""


def install_fake_webview(monkeypatch: pytest.MonkeyPatch, window: Any, *, start: Any = _no_loop,
                         renderer: str | None = "edgechromium", state: Any = None) -> list[dict[str, Any]]:
    """Put a fake ``webview`` module in place and give the child a token. Returns the create_window keyword arguments."""
    created: list[dict[str, Any]] = []
    fake = types.ModuleType("webview")

    def create_window(*args: Any, **kwargs: Any) -> Any:
        created.append({"args": args, **kwargs})
        return window

    fake.create_window = create_window  # type: ignore[attr-defined]
    fake.start = start  # type: ignore[attr-defined]
    fake.settings = {}  # type: ignore[attr-defined]
    if renderer is not None:
        fake.renderer = renderer  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setenv(dashboard.TOKEN_ENV, "tok")
    # dashboard_main sets it in this process. A delenv of an unset name records nothing to undo, so it is set first: the
    # test then ends with the variable as it found it, whatever dashboard_main wrote.
    monkeypatch.setenv(dashboard.WEBVIEW2_ARGS_ENV, "")
    monkeypatch.delenv(dashboard.WEBVIEW2_ARGS_ENV)
    monkeypatch.setattr(dashboard, "_read_state", lambda base, token: state)
    monkeypatch.setattr(dashboard, "_notify_closed", lambda base, token: None)
    return created


@pytest.fixture(autouse=True)
def webview2_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whether the machine running the tests has the WebView2 runtime must not decide a test's outcome."""
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", lambda: ["141.0.3537.85"])


def test_dashboard_main_checks_the_position_before_the_window_is_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[Any] = []
    window = FakeWindow(x=9000, y=100)
    install_fake_webview(monkeypatch, window, state=_state_with_bounds({"x": 9000, "y": 100, "w": 1200, "h": 780}),
                         start=lambda *a, **k: [handler() for handler in window.events.before_show] and None)
    monkeypatch.setattr(dashboard, "_save_bounds", lambda *a: None)
    monkeypatch.setattr(dashboard, "keep_on_screen", lambda w: checked.append(w) or True)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5127"]) == 0
    assert checked == [window]


def test_dashboard_main_copes_with_a_pywebview_that_has_no_before_show(monkeypatch: pytest.MonkeyPatch) -> None:
    window = FakeWindow()
    del window.events.before_show                          # an older pywebview: the event does not exist
    install_fake_webview(monkeypatch, window)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5128"]) == 0


def test_geometry_uses_saved_bounds_or_the_default_size() -> None:
    assert dashboard._geometry(None) == {"x": None, "y": None, "width": 1200, "height": 780}
    saved = {"x": 10, "y": 20, "w": 1400, "h": 900}
    assert dashboard._geometry(saved) == {"x": 10, "y": 20, "width": 1400, "height": 900}
    assert dashboard._geometry({"x": 1}) == {"x": None, "y": None, "width": 1200, "height": 780}


def _state_with_bounds(bounds: Any, bg: Any = None) -> dict[str, Any]:
    """The part of /api/state the dashboard process reads before its window opens."""
    state: dict[str, Any] = {"settings": {"dashboard_bounds": bounds}}
    if bg is not None:
        state["theme"] = {"id": "gates", "css_vars": {"--bg": bg}}
    return state


def test_the_saved_bounds_are_read_from_the_state_when_there_are_some() -> None:
    bounds = {"x": 10, "y": 20, "w": 1400, "h": 900}
    assert dashboard._saved_bounds(_state_with_bounds(bounds)) == bounds
    for state in (None, {}, {"settings": None}, {"settings": {}}, {"settings": {"dashboard_bounds": None}},
                  {"settings": {"dashboard_bounds": [1, 2]}}, "not a state"):
        assert dashboard._saved_bounds(state) is None


@pytest.mark.parametrize(("bg", "expected"), [
    ("#f3f3f3", "#f3f3f3"),                 # Gates, light: the window must not open black and then jump to light
    ("#202020", "#202020"),                 # Gates, dark
    ("#0B0C22", "#0B0C22"),                 # Night City Mox
    ("#090909", "#090909"),
])
def test_the_window_opens_on_the_themes_own_page_colour(bg: str, expected: str) -> None:
    assert dashboard._window_background(_state_with_bounds(None, bg)) == expected


@pytest.mark.parametrize("state", [
    None, {}, "state", {"theme": None}, {"theme": {}}, {"theme": {"css_vars": None}}, {"theme": {"css_vars": {}}},
    {"theme": {"css_vars": {"--bg": None}}}, {"theme": {"css_vars": {"--bg": 0xf3f3f3}}},
    {"theme": {"css_vars": {"--bg": "#fff"}}},                        # pywebview's WebView2 path reads six digits
    {"theme": {"css_vars": {"--bg": "#f3f3f3ff"}}}, {"theme": {"css_vars": {"--bg": "f3f3f3"}}},
    {"theme": {"css_vars": {"--bg": "white"}}}, {"theme": {"css_vars": {"--bg": "rgb(1, 2, 3)"}}},
    {"theme": {"css_vars": {"--bg": "#f3f3f3; x"}}},
])
def test_without_a_usable_theme_colour_the_window_keeps_the_default_background(state: Any) -> None:
    assert dashboard._window_background(state) == dashboard.DEFAULT_BACKGROUND == "#090909"


def test_dashboard_main_gives_the_window_the_themes_page_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    created = install_fake_webview(monkeypatch, FakeWindow(),
                                   state=_state_with_bounds({"x": 1, "y": 2, "w": 1300, "h": 800}, "#f3f3f3"))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5129"]) == 0
    assert created[0]["background_color"] == "#f3f3f3"
    assert (created[0]["x"], created[0]["y"], created[0]["width"], created[0]["height"]) == (1, 2, 1300, 800)


def test_dashboard_main_keeps_the_default_colour_when_the_state_cannot_be_read(monkeypatch: pytest.MonkeyPatch) -> None:
    created = install_fake_webview(monkeypatch, FakeWindow(), state=None)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5130"]) == 0
    assert created[0]["background_color"] == "#090909"
    assert (created[0]["width"], created[0]["height"]) == dashboard.DEFAULT_SIZE


# ── WebView2's language (#88, #98) ─────────────────────────────────────────────────────

def _locale_state(tag: Any) -> dict[str, Any]:
    """The part of /api/state that names the monitor's locale."""
    return {"settings": {}, "locale": {"setting": "fr", "language": "fr", "format": tag, "clock": 24}}


def test_webview2_arguments_carry_pywebviews_own_and_the_language() -> None:
    """#88: the window's language is the monitor's format tag (English: en-US), passed with pywebview's own switch, since
    WebView2 may take the variable in place of pywebview's own options."""
    assert dashboard.webview2_arguments(_locale_state("fr-CA"), None) == "--disable-features=ElasticOverscroll --lang=fr-CA"
    assert dashboard.webview2_arguments({"locale": i18n.ENGLISH.as_json()}, "") == "--disable-features=ElasticOverscroll --lang=en-US"
    assert dashboard.webview2_arguments(_locale_state("zh-Hant-TW"), None) == "--disable-features=ElasticOverscroll --lang=zh-Hant-TW"


@pytest.mark.parametrize("state", [
    None, {}, "state", {"locale": None}, {"locale": {}}, {"locale": "fr-FR"}, _locale_state(None), _locale_state(""),
    _locale_state(12), _locale_state("fr-FR --remote-debugging-port=9222"), _locale_state("fr_FR"), _locale_state("--lang=fr"),
    _locale_state("f"), _locale_state("en-US-ab-cd-ef"), _locale_state("fr-FR\n"), _locale_state("fr-FR,de"),
])
def test_a_format_that_is_not_a_language_tag_is_not_passed_to_webview2(state: Any) -> None:
    """No state, no locale, or a format that does not read as a language tag: the variable is left as it is (WebView2's own
    language, as before #98), so nothing from the state can add a switch."""
    assert dashboard.webview2_arguments(state, None) is None
    assert dashboard.webview2_arguments(state, "--lang=de-DE") is None


def test_a_developers_own_webview2_arguments_are_kept() -> None:
    """#98's critic 18: a developer's own switches stay, their own --lang wins, and their --disable-features list becomes
    one switch with pywebview's (of two such switches the last one wins, so they are never two)."""
    french = _locale_state("fr-CA")
    assert dashboard.webview2_arguments(french, "--remote-debugging-port=9222") == (
        "--disable-features=ElasticOverscroll --remote-debugging-port=9222 --lang=fr-CA")
    assert dashboard.webview2_arguments(french, "--lang=de-DE") == "--disable-features=ElasticOverscroll --lang=de-DE"
    assert dashboard.webview2_arguments(french, "--disable-features=Foo,Bar  --lang=de") == (
        "--disable-features=Foo,Bar,ElasticOverscroll --lang=de")
    assert dashboard.webview2_arguments(french, "--disable-features=ElasticOverscroll,Foo --disable-features=Bar,Foo") == (
        "--disable-features=ElasticOverscroll,Foo,Bar --lang=fr-CA")
    assert dashboard.webview2_arguments(french, "   ") == "--disable-features=ElasticOverscroll --lang=fr-CA"


@pytest.mark.parametrize(("state", "seen"), [
    (_locale_state("fr-FR"), "--disable-features=ElasticOverscroll --lang=fr-FR"),
    ({"settings": {}, "locale": i18n.ENGLISH.as_json()}, "--disable-features=ElasticOverscroll --lang=en-US"),
    (None, None),                                         # the state could not be read: WebView2's own language, as before
])
def test_the_dashboard_sets_the_language_before_the_window_starts(monkeypatch: pytest.MonkeyPatch, state: Any, seen: Any) -> None:
    """The child's own environment holds the switches when webview.start makes the WebView2 environment, which is when
    WebView2 reads them; the window is made with them in place too. The variable is named as WebView2's loader names it,
    not through the dashboard's constant."""
    started: list[Any] = []
    created = install_fake_webview(monkeypatch, FakeWindow(), state=state,
                                   start=lambda *a, **k: started.append(os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS")))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5131"]) == 0
    assert started == [seen] and len(created) == 1


def test_pywebviews_own_browser_arguments_are_the_ones_the_dashboard_repeats() -> None:
    """pywebview 6.2.1 (constraints-build.txt) gives WebView2 its own switches: --disable-features=ElasticOverscroll, which
    the dashboard repeats when it sets the variable; --allow-file-access-from-files, by default (ALLOW_FILE_URLS defaults to
    True), which the dashboard leaves out on purpose (its page is http://127.0.0.1, never file://); and
    --remote-debugging-port only when REMOTE_DEBUGGING_PORT is set, which the dashboard never does. The defaults are held
    too, so a pywebview that changes either fails here. Read from the installed files, never imported."""
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.find_spec("webview")
    if spec is None or not spec.submodule_search_locations:
        pytest.skip("pywebview is not installed")
    package = Path(list(spec.submodule_search_locations)[0])
    defaults = (package / "__init__.py").read_text(encoding="utf-8")
    assert re.findall(r"^\s*'ALLOW_FILE_URLS': (\w+),$", defaults, re.M) == ["True"]
    assert re.findall(r"^\s*'REMOTE_DEBUGGING_PORT': (\w+),$", defaults, re.M) == ["None"]
    source = (package / "platforms" / "edgechromium.py").read_text(encoding="utf-8")
    assert re.findall(r"props\.AdditionalBrowserArguments = '([^']*)'", source) == [dashboard.PYWEBVIEW_BROWSER_ARGUMENTS]
    assert re.findall(r"props\.AdditionalBrowserArguments \+= \(?\s*f?'([^']*)'", source) == [
        " --allow-file-access-from-files", ' --remote-debugging-port={webview_settings["REMOTE_DEBUGGING_PORT"]}']
    assert not re.search(r"webview\.settings\[", Path(dashboard.__file__).read_text(encoding="utf-8"))


def test_the_dashboard_process_reads_the_light_gates_colour_from_the_real_server(
    make_server: Any, settings: Settings, themes_module: types.ModuleType, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End to end with the real ApiServer: the key the window reads is the one /api/state sends, for a light variant."""
    light = dataclasses.replace(FAKE_THEMES["gates"].variants[2], colors={"bg": "#f3f3f3", "text": "#1b1b1b", "accent": "#0067c0"})
    monkeypatch.setitem(FAKE_THEMES, "gates", dataclasses.replace(FAKE_THEMES["gates"], variants=(light,)))
    settings.update({"theme_id": "gates", "theme_variant": "system-light"})
    server, _ = make_server()
    state = dashboard._read_state(f"http://127.0.0.1:{server.port}", server.token)
    assert state is not None and dashboard._window_background(state) == "#f3f3f3"
    assert dashboard._read_state(f"http://127.0.0.1:{server.port}", "wrong token") is None      # a 401 is "cannot be read"


class FakePopen:
    instances: list[FakePopen] = []

    def __init__(self, command: list[str], **kwargs: Any) -> None:
        self.command = command
        self.kwargs = kwargs
        self.pid = 4000 + len(FakePopen.instances)
        self._returncode: int | None = None
        FakePopen.instances.append(self)

    def poll(self) -> int | None:
        return self._returncode

    def terminate(self) -> None:
        self._returncode = 1

    def kill(self) -> None:
        self._returncode = 1

    def wait(self, timeout: float | None = None) -> int | None:
        return self._returncode


class HandledPopen(FakePopen):
    """A FakePopen that has a process handle, like a real Popen on Windows."""

    instances: list[FakePopen] = []

    def __init__(self, command: list[str], **kwargs: Any) -> None:
        super().__init__(command, **kwargs)
        self._handle = 0x1000 + len(HandledPopen.instances)
        HandledPopen.instances.append(self)


@pytest.fixture
def job_calls(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Replace the job object calls with recorders, so no test assigns a real process to a real job."""
    from usage_monitor.ui import win32

    calls: list[Any] = []
    monkeypatch.setattr(win32, "create_kill_on_close_job", lambda: calls.append("create") or 777)
    monkeypatch.setattr(win32, "assign_to_job", lambda job, process: calls.append(("assign", job, process)))
    monkeypatch.setattr(win32, "CloseHandle", lambda handle: calls.append(("close", handle)) or True)
    return calls


def test_launcher_starts_one_child_and_focuses_it_while_alive(make_server: Any, settings: Settings,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    focused: list[int] = []
    monkeypatch.setattr(dashboard, "focus_window", lambda pid: focused.append(pid) or True)
    server, _ = make_server()
    launcher = dashboard.DashboardLauncher(server, settings)

    assert launcher.open() is True
    assert len(FakePopen.instances) == 1
    child = FakePopen.instances[0]
    assert child.kwargs["env"][dashboard.TOKEN_ENV] == server.token
    assert child.command[-2:] == ["--port", str(server.port)]
    assert "--dashboard" in child.command
    assert launcher.running is True

    assert launcher.open() is True
    assert len(FakePopen.instances) == 1
    assert focused == [child.pid]

    child._returncode = 0  # the window was closed
    assert launcher.running is False
    assert launcher.open() is True
    assert len(FakePopen.instances) == 2


class _RecordingUser32:
    """The user32 calls focus_window makes, in order."""

    def __init__(self, iconic: bool, *, enabled: bool = True, posts: bool = True) -> None:
        self.iconic, self.enabled, self.posts = iconic, enabled, posts
        self.calls: list[tuple[Any, ...]] = []

    def IsIconic(self, hwnd: int) -> bool:  # noqa: N802  (the Win32 name)
        self.calls.append(("IsIconic", hwnd))
        return self.iconic

    def IsWindowEnabled(self, hwnd: int) -> bool:  # noqa: N802
        self.calls.append(("IsWindowEnabled", hwnd))
        return self.enabled

    def PostMessageW(self, hwnd: int, msg: int, wparam: int, lparam: int) -> bool:  # noqa: N802
        self.calls.append(("PostMessageW", hwnd, msg, wparam, lparam))
        return self.posts

    def ShowWindow(self, hwnd: int, command: int) -> bool:  # noqa: N802
        self.calls.append(("ShowWindow", hwnd, command))
        return True

    def SetForegroundWindow(self, hwnd: int) -> bool:  # noqa: N802
        self.calls.append(("SetForegroundWindow", hwnd))
        return True


RESTORE_MESSAGE = ("PostMessageW", 4242, 0x0112, 0xF120, 0)     # WM_SYSCOMMAND, SC_RESTORE
SHOW_RESTORE = ("ShowWindow", 4242, 9)                           # SW_RESTORE


@pytest.mark.parametrize(("window", "between"), [
    # #39: ShowWindow(SW_RESTORE) from the monitor brought the window back with WebView2's page black. The window
    # menu's Restore, posted to the window, has the window's own thread restore it, and the page is drawn again.
    ({"iconic": True}, [("IsWindowEnabled", 4242), RESTORE_MESSAGE]),
    # A window that owns a modal dialog (Export's Save As) is disabled and ignores the posted Restore: ShowWindow
    # still brings it and its dialog back.
    ({"iconic": True, "enabled": False}, [("IsWindowEnabled", 4242), SHOW_RESTORE]),
    ({"iconic": True, "posts": False}, [("IsWindowEnabled", 4242), RESTORE_MESSAGE, SHOW_RESTORE]),
    # A window that is not minimized is only brought forward: a maximized one stays maximized.
    ({"iconic": False}, []),
], ids=["minimized", "minimized-with-a-dialog", "message-not-posted", "open"])
def test_focus_window_restores_a_minimized_dashboard_with_the_window_menus_restore(
    monkeypatch: pytest.MonkeyPatch, window: dict[str, bool], between: list[tuple[Any, ...]],
) -> None:
    user32 = _RecordingUser32(**window)
    monkeypatch.setattr(dashboard, "_user32", lambda: user32)
    monkeypatch.setattr(dashboard, "find_window_of", lambda pid: 4242 if pid == 7 else None)

    assert dashboard.focus_window(7) is True
    assert user32.calls == [("IsIconic", 4242), *between, ("SetForegroundWindow", 4242)]

    user32.calls.clear()
    assert dashboard.focus_window(8) is False      # no window of that process: nothing is touched
    assert user32.calls == []


def test_the_dashboard_child_goes_into_a_kill_on_close_job_owned_by_the_monitor(
    make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch, job_calls: list[Any],
) -> None:
    """End task, taskkill /F or a crash of the monitor used to leave the dashboard window open on a dead API."""
    HandledPopen.instances = []
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", HandledPopen)
    monkeypatch.setattr(dashboard, "focus_window", lambda pid: True)
    server, _ = make_server()
    launcher = dashboard.DashboardLauncher(server, settings)

    assert launcher.open() is True
    first = HandledPopen.instances[0]
    assert job_calls == ["create", ("assign", 777, first._handle)]

    first._returncode = 0                                  # the window was closed; a new one is started
    assert launcher.open() is True
    second = HandledPopen.instances[1]
    assert job_calls[2:] == [("assign", 777, second._handle)]   # the same job, no second job

    launcher.close()                                       # clean shutdown: the job goes too
    assert job_calls[-1] == ("close", 777)
    assert launcher.running is False
    launcher.close()                                       # closing twice is harmless
    assert job_calls.count(("close", 777)) == 1


def test_the_launcher_reports_the_childs_exit_code(make_server: Any, settings: Settings,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    server, _ = make_server()
    launcher = dashboard.DashboardLauncher(server, settings)
    assert launcher.exit_code is None                       # nothing was started
    assert launcher.open() is True
    assert launcher.exit_code is None                       # still running
    FakePopen.instances[0]._returncode = dashboard.EXIT_BROWSER_FALLBACK
    assert launcher.exit_code == dashboard.EXIT_BROWSER_FALLBACK and launcher.running is False


def test_a_dashboard_that_cannot_join_the_job_still_opens(
    make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch, job_calls: list[Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    from usage_monitor.ui import win32

    def refuse(job: int, process: int) -> None:
        raise OSError("access denied")

    HandledPopen.instances = []
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", HandledPopen)
    monkeypatch.setattr(win32, "assign_to_job", refuse)
    server, _ = make_server()
    launcher = dashboard.DashboardLauncher(server, settings)
    with caplog.at_level("WARNING", logger="usage_monitor.ui.dashboard"):
        assert launcher.open() is True
    assert launcher.running is True and "may outlive a crash" in caplog.text


def test_a_process_double_without_a_handle_is_never_put_in_a_job(
    make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch, job_calls: list[Any],
) -> None:
    """A made-up pid must never reach AssignProcessToJobObject: the job would kill a stranger on close."""
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    server, _ = make_server()
    assert dashboard.DashboardLauncher(server, settings).open() is True
    assert job_calls == []


def test_the_job_structures_match_the_windows_layout() -> None:
    import ctypes

    from usage_monitor.ui import win32

    pointer = ctypes.sizeof(ctypes.c_void_p)
    assert ctypes.sizeof(win32.IO_COUNTERS) == 48
    assert ctypes.sizeof(win32.JOBOBJECT_BASIC_LIMIT_INFORMATION) == (64 if pointer == 8 else 48)
    assert ctypes.sizeof(win32.JOBOBJECT_EXTENDED_LIMIT_INFORMATION) == (144 if pointer == 8 else 112)
    assert win32.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE == 0x2000 and win32.JobObjectExtendedLimitInformation == 9


@ui_only
def test_a_real_job_ends_its_process_when_the_last_handle_closes() -> None:
    from usage_monitor.ui import win32

    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], creationflags=NO_WINDOW)
    try:
        job = win32.create_kill_on_close_job()
        win32.assign_to_job(job, int(sleeper._handle))  # type: ignore[attr-defined]
        assert sleeper.poll() is None
        win32.CloseHandle(job)
        assert sleeper.wait(timeout=10) is not None
    finally:
        sleeper.kill()
        sleeper.wait(timeout=10)


_PARENT = """
import sys, time, types
sys.path.insert(0, {repo!r})
from usage_monitor.ui import dashboard
dashboard.build_command = lambda port, **_kw: [sys.executable, "-c", "import time; time.sleep(120)"]
launcher = dashboard.DashboardLauncher(types.SimpleNamespace(token="t", port=1), None)
assert launcher.open()
print(launcher.pid, flush=True)
time.sleep(120)
"""


def _pid_alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, check=False, creationflags=NO_WINDOW).stdout
    return f'"{pid}"' in out


@ui_only
def test_the_dashboard_child_dies_when_the_monitor_is_killed(tmp_path: Path) -> None:
    """The real launcher, a stand-in child, and a hard kill of the parent (TerminateProcess is what
    End task and taskkill /F do). Nothing gets to tear down, so only the job can end the child."""
    repo = str(Path(__file__).resolve().parents[1])
    parent = subprocess.Popen([sys.executable, "-c", _PARENT.format(repo=repo)], stdout=subprocess.PIPE,
                              env=dict(os.environ, **REAL_PROFILE_ENV), cwd=repo, creationflags=NO_WINDOW)
    child_pid = 0
    try:
        assert parent.stdout is not None
        child_pid = int(parent.stdout.readline().decode("ascii").strip())
        assert _pid_alive(child_pid)
        parent.kill()
        parent.wait(timeout=10)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and _pid_alive(child_pid):
            time.sleep(0.2)
        assert not _pid_alive(child_pid), "the dashboard child outlived a killed monitor"
    finally:
        parent.kill()
        if child_pid:
            subprocess.run(["taskkill", "/F", "/PID", str(child_pid)], capture_output=True, check=False,
                           creationflags=NO_WINDOW)


class _Clock:
    """A clock the launcher tests move by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def launcher_rig(make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch):
    """A launcher over fake child processes, a hand-moved clock and a recorded focus call. Nothing is a real window."""
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    focus = {"window": False, "calls": []}
    monkeypatch.setattr(dashboard, "focus_window", lambda pid: focus["calls"].append(pid) or focus["window"])
    server, _ = make_server()
    clock = _Clock()
    return types.SimpleNamespace(launcher=dashboard.DashboardLauncher(server, settings, clock=clock), clock=clock,
                                 focus=focus, children=FakePopen.instances, server=server)


def test_a_click_right_after_the_window_closed_opens_a_new_dashboard_while_the_old_process_exits(launcher_rig) -> None:
    """The process outlives its window by several seconds (WebView2 shuts down); the tray item must not go dead for them."""
    rig = launcher_rig
    assert rig.launcher.open() is True
    first = rig.children[0]
    rig.clock.now = 5.0                                             # the user had it open for a while ...
    assert rig.launcher.window_closed(first.pid) is True            # ... closed it: the child says so and lingers
    assert first.poll() is None
    rig.clock.now = 5.2                                             # a click 0.2 s later
    assert rig.launcher.open() is True
    assert len(rig.children) == 2 and rig.launcher.pid == rig.children[1].pid
    assert first.poll() is None                                     # the old one is left to finish by itself
    assert rig.focus["calls"] == []                                 # and a window that is closing is not focused


def test_a_notice_from_an_old_child_does_not_condemn_the_new_one(launcher_rig) -> None:
    rig = launcher_rig
    rig.launcher.open()
    first = rig.children[0]
    rig.launcher.window_closed(first.pid)
    rig.launcher.open()
    second = rig.children[1]
    assert rig.launcher.window_closed(first.pid) is False           # late, from the process that was replaced
    rig.clock.now = 2.0
    assert rig.launcher.open() is True and len(rig.children) == 2   # the new child is still starting: left alone
    assert rig.launcher.pid == second.pid


def test_a_notice_from_a_stranger_or_before_any_child_changes_nothing(launcher_rig) -> None:
    rig = launcher_rig
    assert rig.launcher.window_closed(1234) is False                # nothing started yet
    rig.launcher.open()
    assert rig.launcher.window_closed(rig.children[0].pid + 1) is False
    rig.children[0]._returncode = 0
    assert rig.launcher.window_closed(rig.children[0].pid) is False  # already gone
    rig.clock.now = 1.0
    assert rig.launcher.open() is True and len(rig.children) == 2   # an exited child is replaced as it always was


def test_a_process_that_is_still_starting_is_left_alone_within_the_grace(launcher_rig) -> None:
    rig = launcher_rig
    rig.launcher.open()
    for seconds in (0.5, 3.0, dashboard.START_GRACE_S):
        rig.clock.now = seconds
        assert rig.launcher.open() is True
    assert len(rig.children) == 1 and rig.children[0].poll() is None


def test_a_process_that_shows_no_window_past_the_grace_is_replaced(launcher_rig, caplog: pytest.LogCaptureFixture) -> None:
    """Without this a child that stays alive and windowless (a stuck web view) would leave the tray item dead for good."""
    rig = launcher_rig
    rig.launcher.open()
    first = rig.children[0]
    rig.clock.now = dashboard.START_GRACE_S + 0.5
    with caplog.at_level("WARNING", logger="usage_monitor.ui.dashboard"):
        assert rig.launcher.open() is True
    assert len(rig.children) == 2 and rig.launcher.pid == rig.children[1].pid
    assert first.poll() is not None                                 # the leftover was asked to end
    assert any("shown no window" in record.getMessage() for record in caplog.records)
    rig.clock.now += 1.0                                            # the new child gets its own grace period
    assert rig.launcher.open() is True and len(rig.children) == 2


def test_an_open_window_is_focused_at_any_age(launcher_rig) -> None:
    rig = launcher_rig
    rig.focus["window"] = True
    rig.launcher.open()
    rig.clock.now = 10_000.0                                        # hours later, with the window still on screen
    assert rig.launcher.open() is True
    assert len(rig.children) == 1 and rig.focus["calls"] == [rig.children[0].pid]


def test_closing_the_launcher_ends_the_process_that_was_still_exiting_too(launcher_rig) -> None:
    rig = launcher_rig
    rig.launcher.open()
    rig.launcher.window_closed(rig.children[0].pid)
    rig.launcher.open()
    assert [child.poll() for child in rig.children] == [None, None]
    rig.launcher.close()
    assert all(child.poll() is not None for child in rig.children)
    assert rig.launcher.running is False


def test_a_retired_process_that_has_exited_is_not_kept(launcher_rig) -> None:
    rig = launcher_rig
    rig.launcher.open()
    rig.launcher.window_closed(rig.children[0].pid)
    rig.launcher.open()
    rig.children[0]._returncode = 0                                 # it finished shutting down
    rig.launcher.window_closed(rig.children[1].pid)
    rig.launcher.open()                                             # the second is retired in its turn
    assert len(rig.children) == 3
    assert rig.launcher._retired == [rig.children[1]]


def test_the_childs_notice_travels_through_the_real_server_to_the_launcher(
        make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    monkeypatch.setattr(dashboard, "focus_window", lambda pid: False)
    holder: dict[str, Any] = {}
    server, _ = make_server(dashboard_closed_cb=lambda pid: holder["launcher"].window_closed(pid))
    launcher = holder["launcher"] = dashboard.DashboardLauncher(server, settings)
    launcher.open()
    FakePopen.instances[0].pid = os.getpid()                         # the notice carries the pid of the process that posts it
    dashboard._notify_closed(f"http://127.0.0.1:{server.port}", server.token)
    assert launcher.open() is True
    assert len(FakePopen.instances) == 2


# ── The reopen after a language change (#115): the launcher, the start page, the closed notice and allow_focus ──────

class ReopenTimers:
    """The launcher's ``schedule``: each wait it arms is kept, and run out by hand (as its thread would)."""

    def __init__(self) -> None:
        self.armed: list[dict[str, Any]] = []

    def __call__(self, delay: float, fn: Callable[[], Any]) -> Callable[[], None]:
        entry = {"delay": delay, "fn": fn, "live": True}
        self.armed.append(entry)
        return lambda: entry.update(live=False)

    def live(self) -> list[float]:
        return [entry["delay"] for entry in self.armed if entry["live"]]

    def run_out(self, index: int = -1) -> None:
        """The wait ``index`` runs out, even one that was cancelled (its thread lost the race)."""
        self.armed[index]["fn"]()


@pytest.fixture
def reopen_rig(launcher_rig: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Any:
    """launcher_rig's fake children and clock, with the reopen's wait kept by hand, every WM_CLOSE recorded (``closes``;
    ``closing`` says whether the window can be asked) and the old window's presence set by hand (``window_up``)."""
    rig = launcher_rig
    rig.timers = ReopenTimers()
    rig.closes, rig.closing, rig.window_up, rig.started = [], {"answer": True}, {"pid": None}, []
    monkeypatch.setattr(dashboard, "close_window", lambda pid: rig.closes.append(pid) or rig.closing["answer"])
    monkeypatch.setattr(dashboard, "find_window_of", lambda pid: 0x77 if pid == rig.window_up["pid"] else None)
    rig.launcher = dashboard.DashboardLauncher(rig.server, settings, clock=rig.clock, schedule=rig.timers)
    return rig


def test_a_reopen_closes_then_starts_on_settings(reopen_rig: Any) -> None:
    """reopen() asks the window to close and starts nothing yet; a click meanwhile starts nothing either; the old window's
    closed notice starts one new child, on Settings, and says so; the old process is left to finish; a late wait or a
    second notice starts nothing more (F11)."""
    rig = reopen_rig
    assert rig.launcher.open() is True
    first = rig.children[0]
    assert "--page" not in first.command                                         # a plain open: the Overview
    assert rig.launcher.reopen("settings", rig.started.append) is True
    assert rig.closes == [first.pid] and len(rig.children) == 1 and rig.timers.live() == [dashboard.REOPEN_WAIT_S]
    assert rig.launcher.open() is True and len(rig.children) == 1 and rig.focus["calls"] == []    # its window is coming
    assert rig.launcher.reopen_closed(first.pid + 1) is False and len(rig.children) == 1
    assert rig.launcher.reopen_closed(first.pid) is True
    assert len(rig.children) == 2 and rig.started == [True] and rig.timers.live() == []
    second = rig.children[1]
    assert second.command[-2:] == ["--page", "settings"] and rig.launcher.pid == second.pid
    assert first.poll() is None and rig.launcher._retired == [first]             # left to finish, still ended by close()
    rig.timers.run_out()                                                         # the wait's thread lost the race
    assert rig.launcher.reopen_closed(first.pid) is False and rig.launcher.window_closed(first.pid) is False
    assert len(rig.children) == 2 and rig.started == [True]
    rig.launcher.close()
    assert first.poll() is not None and second.poll() is not None


def test_a_reopen_whose_notice_never_comes_ends_the_old_window(reopen_rig: Any) -> None:
    """No closed notice within REOPEN_WAIT_S: an old window still up is ended (its bounds are lost) and one new child starts
    on Settings; one already gone is left to finish. A notice that comes after that starts nothing (F11)."""
    rig = reopen_rig
    rig.launcher.open()
    first = rig.children[0]
    rig.window_up["pid"] = first.pid
    assert rig.launcher.reopen("settings", rig.started.append) is True
    rig.timers.run_out()
    assert first.poll() is not None and len(rig.children) == 2 and rig.started == [True]
    assert rig.children[1].command[-2:] == ["--page", "settings"] and rig.timers.live() == []
    assert rig.launcher.reopen_closed(first.pid) is False and rig.launcher.window_closed(first.pid) is False
    assert len(rig.children) == 2
    second = rig.children[1]
    rig.window_up["pid"] = None                              # this time the window went and its notice did not come
    assert rig.launcher.reopen("settings", rig.started.append) is True
    rig.timers.run_out()
    assert second.poll() is None and rig.launcher._retired[-1] is second and len(rig.children) == 3
    assert rig.started == [True, True]


def test_a_reopen_needs_a_window_to_close(reopen_rig: Any) -> None:
    """Nothing to reopen: no child, one that exited, one whose window is closing already, or one whose window cannot be
    asked. Then reopen() is False, arms nothing and starts nothing: a page in a browser reloads in place instead."""
    rig = reopen_rig
    assert rig.launcher.reopen("settings", rig.started.append) is False and rig.closes == []
    rig.launcher.open()
    rig.closing["answer"] = False                                                # no window to post WM_CLOSE to
    assert rig.launcher.reopen("settings", rig.started.append) is False
    rig.closing["answer"] = True
    assert rig.launcher.window_closed(rig.children[0].pid) is True
    assert rig.launcher.reopen("settings", rig.started.append) is False          # the user closed it already
    rig.launcher.open()
    rig.children[1]._returncode = 0
    assert rig.launcher.reopen("settings", rig.started.append) is False
    assert rig.timers.armed == [] and rig.started == [] and rig.closes == [rig.children[0].pid]
    assert len(rig.children) == 2


def test_a_second_reopen_under_way_takes_its_place(reopen_rig: Any) -> None:
    """A reopen asked while one is under way (a new trial, or a revert, before the window went) is the one the new
    window answers: one WM_CLOSE, one new child, the newest ``on_started`` told."""
    rig = reopen_rig
    rig.launcher.open()
    older: list[bool] = []
    assert rig.launcher.reopen("settings", older.append) is True
    assert rig.launcher.reopen("settings", rig.started.append) is True
    assert rig.closes == [rig.children[0].pid] and rig.timers.live() == [dashboard.REOPEN_WAIT_S]
    assert rig.launcher.reopen_closed(rig.children[0].pid) is True
    assert older == [] and rig.started == [True] and len(rig.children) == 2


def test_a_reopen_that_cannot_start_its_process_says_so(reopen_rig: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """``on_started(False)``, called with the launcher's lock free: the app's glue opens the dashboard again from there."""
    rig = reopen_rig
    rig.launcher.open()

    def started(ok: bool) -> None:
        rig.started += [ok, rig.launcher.open()]

    assert rig.launcher.reopen("settings", started) is True

    def refuse(*args: Any, **kwargs: Any) -> None:
        raise OSError("no such file")

    monkeypatch.setattr(dashboard.subprocess, "Popen", refuse)
    answered: list[bool] = []
    notice = threading.Thread(target=lambda: answered.append(rig.launcher.reopen_closed(rig.children[0].pid)), daemon=True)
    notice.start()
    notice.join(5)
    assert not notice.is_alive(), "on_started was called with the launcher's lock held"
    assert answered == [True] and rig.started == [False, False] and rig.launcher.pid is None


def test_closing_the_launcher_ends_a_reopen_under_way(reopen_rig: Any) -> None:
    """At shutdown a reopen under way starts nothing: its wait is cancelled, and a notice or a wait that comes late is
    ignored."""
    rig = reopen_rig
    rig.launcher.open()
    assert rig.launcher.reopen("settings", rig.started.append) is True
    rig.launcher.close()
    assert rig.timers.live() == []
    rig.timers.run_out()
    assert rig.launcher.reopen_closed(rig.children[0].pid) is False
    assert len(rig.children) == 1 and rig.started == []


def test_the_reopens_wait_runs_on_a_daemon_thread_and_can_be_cancelled() -> None:
    ran = threading.Event()
    dashboard.reopen_timer(0.01, ran.set)
    assert ran.wait(5)
    held = threading.Event()
    cancel = dashboard.reopen_timer(0.2, held.set)
    threads = [thread for thread in threading.enumerate() if thread.name == "dashboard-reopen"]
    assert threads and all(thread.daemon for thread in threads)
    cancel()
    assert not held.wait(0.5)


def test_close_window_posts_wm_close_to_the_window_the_process_owns(monkeypatch: pytest.MonkeyPatch) -> None:
    posted: list[tuple[int, int]] = []
    user32 = types.SimpleNamespace(PostMessageW=lambda hwnd, message, wparam, lparam: posted.append((hwnd, message)) or 1)
    monkeypatch.setattr(dashboard, "_user32", lambda: user32)
    monkeypatch.setattr(dashboard, "find_window_of", lambda pid: 0x55 if pid == 42 else None)
    monkeypatch.setattr(sys, "platform", "win32")
    assert dashboard.close_window(42) is True and posted == [(0x55, 0x0010)] and dashboard.WM_CLOSE == 0x0010
    assert dashboard.close_window(43) is False and len(posted) == 1                  # no window: nothing posted
    monkeypatch.setattr(sys, "platform", "linux")
    assert dashboard.close_window(42) is False and len(posted) == 1


def test_the_dashboard_opens_the_page_it_was_given(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """--page settings opens the window on Settings (#settings, as the page routes), and the browser fallback lands there
    too; any other page, or none, opens the Overview. The launcher's command line carries it."""
    created = install_fake_webview(monkeypatch, FakeWindow())
    assert dashboard.dashboard_main(["--dashboard", "--port", "5150", "--page", "settings"]) == 0
    assert created[-1]["args"][1] == "http://127.0.0.1:5150/?k=tok#settings"
    for extra in (["--page", "about"], ["--page", "#settings"], []):
        assert dashboard.dashboard_main(["--dashboard", "--port", "5151", *extra]) == 0
        assert created[-1]["args"][1] == "http://127.0.0.1:5151/?k=tok", extra
    monkeypatch.setitem(sys.modules, "webview", None)                            # no pywebview: the browser, on Settings
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    code = dashboard.dashboard_main(["--dashboard", "--port", "5152", "--page", "settings"])
    assert code == dashboard.EXIT_BROWSER_FALLBACK
    assert opened == ["http://127.0.0.1:5152/?k=tok#settings"] and dashboard.START_PAGES == ("settings",)
    exe, python, main = tmp_path / "ClaudeUsageMonitor.exe", tmp_path / "python.exe", tmp_path / "main.py"
    assert dashboard.build_command(4321, frozen=True, executable=str(exe), page="settings") == [
        str(exe), "--dashboard", "--port", "4321", "--page", "settings"]
    assert dashboard.build_command(9, frozen=False, executable=str(python), main_script=main, page="settings")[-2:] == [
        "--page", "settings"]


class _ClosingWindow(FakeWindow):
    """A FakeWindow whose destroy() runs the closed handlers, as pywebview's does."""

    def destroy(self) -> None:
        super().destroy()
        for handler in self.events.closed:
            handler()


def test_a_window_sent_to_the_browser_says_so_in_its_closed_notice(monkeypatch: pytest.MonkeyPatch) -> None:
    """The guard closes a window whose page never loaded after opening the browser: its closed notice says ``fallback``,
    so a language trial goes back and the dashboard opens again (#115, F2). A window the user closes says nothing more."""
    monkeypatch.setattr(dashboard, "LOAD_TIMEOUT_S", 0.3)
    window = _ClosingWindow()
    install_fake_webview(monkeypatch, window, start=_guarded_start(window))
    notices: list[dict[str, Any]] = []
    monkeypatch.setattr(dashboard, "_notify_closed", lambda base, token, **kwargs: notices.append(kwargs))
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: True)
    code = dashboard.dashboard_main(["--dashboard", "--port", "5153", "--page", "settings"])
    assert code == dashboard.EXIT_BROWSER_FALLBACK
    assert notices == [{"fallback": True}]
    closed = FakeWindow()

    def run(*args: Any, **kwargs: Any) -> None:
        for handler in closed.events.closed:
            handler()

    install_fake_webview(monkeypatch, closed, start=run)
    monkeypatch.setattr(dashboard, "_notify_closed", lambda base, token, **kwargs: notices.append(kwargs))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5154"]) == 0
    assert notices == [{"fallback": True}, {}]


def test_the_closed_notice_says_when_its_page_never_loaded(make_server: Any) -> None:
    """``"fallback": true`` reaches the callback as ``fallback=True``; anything else is a plain notice, which a callback
    of the pid alone still takes. The child's notice carries it through the real server."""
    seen: list[tuple[int, dict[str, Any]]] = []
    server, _ = make_server(dashboard_closed_cb=lambda pid, **kwargs: seen.append((pid, kwargs)) or True)
    for body in ({"pid": 4321, "fallback": True}, {"pid": 4321}, {"pid": 4321, "fallback": "yes"},
                 {"pid": 4321, "fallback": 1}):
        assert post_json(server, "/api/dashboard/closed", body) == (200, {"ok": True, "known": True}), body
    assert seen == [(4321, {"fallback": True}), (4321, {}), (4321, {}), (4321, {})]
    dashboard._notify_closed(f"http://127.0.0.1:{server.port}", server.token, fallback=True)
    dashboard._notify_closed(f"http://127.0.0.1:{server.port}", server.token)
    assert seen[-2:] == [(os.getpid(), {"fallback": True}), (os.getpid(), {})]
    plain, _ = make_server(dashboard_closed_cb=lambda pid: pid == 4321)
    assert post_json(plain, "/api/dashboard/closed", {"pid": 4321}) == (200, {"ok": True, "known": True})


def test_allow_focus_grants_the_next_window(monkeypatch: pytest.MonkeyPatch) -> None:
    """allow_focus() passes the right to take the front to any process (AllowSetForegroundWindow(ASFW_ANY)), answers at
    once and never raises: without user32, or off Windows, it is False."""
    calls: list[int] = []
    user32 = types.SimpleNamespace(AllowSetForegroundWindow=lambda who: calls.append(who) or 1)
    monkeypatch.setattr(dashboard, "_user32", lambda: user32)
    monkeypatch.setattr(sys, "platform", "win32")
    api = dashboard.DashboardApi("tok")
    assert api.allow_focus() is True and calls == [0xFFFFFFFF] and dashboard.ASFW_ANY == 0xFFFFFFFF
    user32.AllowSetForegroundWindow = lambda who: 0                              # Windows refused
    assert api.allow_focus() is False

    def no_user32() -> None:
        raise OSError("user32 is not there")

    monkeypatch.setattr(dashboard, "_user32", no_user32)
    assert api.allow_focus() is False
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(dashboard, "_user32", lambda: pytest.fail("no user32 off Windows"))
    assert api.allow_focus() is False


@pytest.mark.skipif(sys.platform != "win32", reason="user32 is Windows only")
def test_allow_focus_is_bound_with_its_types() -> None:
    from ctypes import wintypes

    function = dashboard._user32().AllowSetForegroundWindow
    assert list(function.argtypes) == [wintypes.DWORD] and function.restype is wintypes.BOOL


@pytest.mark.skipif(sys.platform != "win32", reason="the monitor's app layer is Windows only")
def test_a_language_change_reopens_the_dashboard_through_the_apps_glue(
        make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """The whole road on fake processes (#115): the app's glue between the real server, its language trial and a real
    launcher. Apply closes the window and starts one on Settings at its notice, the trial waiting for its prompt; the new
    window's own close goes back with no reopen; one whose page never loaded goes back and the dashboard opens again the
    usual way; Revert reopens once more, and that window's notice ends the reverting trial; Keep reopens nothing."""
    from usage_monitor import app as app_mod

    monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
    FakePopen.instances = []
    monkeypatch.setattr(dashboard.subprocess, "Popen", FakePopen)
    monkeypatch.setattr(dashboard, "focus_window", lambda pid: False)
    closes: list[int] = []
    monkeypatch.setattr(dashboard, "close_window", lambda pid: closes.append(pid) or True)
    held: dict[str, Any] = {}

    def open_dashboard() -> bool:
        return held["launcher"].open()

    server, _ = make_server(
        reopen_cb=lambda trial_id: app_mod.reopen_dashboard(held["launcher"], held["trial"], trial_id, open_dashboard),
        dashboard_closed_cb=lambda pid, fallback=False: app_mod.dashboard_closed(
            held["launcher"], held["trial"], pid, fallback=fallback, open_dashboard=open_dashboard))
    timers = ReopenTimers()
    launcher = held["launcher"] = dashboard.DashboardLauncher(server, settings, schedule=timers)
    held["trial"] = server.language_trial
    children = FakePopen.instances

    def state() -> dict[str, Any]:
        return json.loads(request(server, "GET", "/api/state")[2])

    def apply_french() -> dict[str, Any]:
        """Apply French with a window open: it closes, and its notice starts the new one on Settings."""
        old = children[-1]
        assert post_json(server, "/api/settings", {"language": "fr"})[0] == 200
        assert closes[-1] == old.pid and state()["language_trial"]["phase"] == "reopening"
        assert post_json(server, "/api/dashboard/closed", {"pid": old.pid}) == (200, {"ok": True, "known": True})
        assert children[-1].command[-2:] == ["--page", "settings"] and launcher.pid == children[-1].pid
        now = state()
        assert now["language_trial"]["phase"] == "showing" and now["locale"]["language"] == "fr"
        return now["language_trial"]

    launcher.open()
    apply_french()
    assert len(children) == 2 and settings.get("language") == "system"
    # The user closes the new window during the trial: back to English, nothing reopened.
    assert post_json(server, "/api/dashboard/closed", {"pid": children[-1].pid}) == (200, {"ok": True, "known": True})
    assert state()["language_trial"] is None and state()["locale"]["language"] == "en" and len(children) == 2
    launcher.open()                                                              # the tray, later
    apply_french()
    # The new window's page never loads: the guard sends it to the browser and its notice says so.
    assert post_json(server, "/api/dashboard/closed", {"pid": children[-1].pid, "fallback": True})[0] == 200
    assert state()["language_trial"] is None and state()["locale"]["language"] == "en"
    assert len(children) == 5 and children[-1].command[-2:] != ["--page", "settings"]    # opened again, the usual way
    trial = apply_french()
    assert post_json(server, "/api/language/trial", {"id": trial["id"], "action": "shown"})[1]["ok"] is True
    assert post_json(server, "/api/language/trial", {"id": trial["id"], "action": "revert"})[1]["ok"] is True
    assert state()["language_trial"]["phase"] == "reverting" and state()["locale"]["language"] == "en"
    assert closes[-1] == children[-1].pid
    assert post_json(server, "/api/dashboard/closed", {"pid": children[-1].pid})[0] == 200
    assert state()["language_trial"] is None and children[-1].command[-2:] == ["--page", "settings"]
    trial = apply_french()
    count, asked = len(children), len(closes)
    assert post_json(server, "/api/language/trial", {"id": trial["id"], "action": "keep"})[1] == {"ok": True, "trial": None}
    assert len(children) == count and len(closes) == asked and settings.get("language") == "fr"


# ── POST /api/dashboard/closed ───────────────────────────────────────────────────────

def test_the_closed_notice_reaches_the_callback_with_the_process_id(make_server: Any) -> None:
    seen: list[int] = []
    server, _ = make_server(dashboard_closed_cb=lambda pid: seen.append(pid) or pid == 4321)
    assert post_json(server, "/api/dashboard/closed", {"pid": 4321}) == (200, {"ok": True, "known": True})
    assert post_json(server, "/api/dashboard/closed", {"pid": 99}) == (200, {"ok": True, "known": False})
    assert seen == [4321, 99]


@pytest.mark.parametrize("body", [{}, {"pid": "12"}, {"pid": True}, {"pid": 0}, {"pid": -5}, {"pid": 1.5}, [], None, "x"])
def test_the_closed_notice_needs_a_process_id(make_server: Any, body: Any) -> None:
    server, _ = make_server(dashboard_closed_cb=lambda pid: pytest.fail("a bad notice reached the launcher"))
    assert post_json(server, "/api/dashboard/closed", body)[0] == 400


def test_the_closed_notice_needs_the_token_and_the_right_verb(make_server: Any) -> None:
    server, _ = make_server(dashboard_closed_cb=lambda pid: pytest.fail("refused requests must not get through"))
    assert request(server, "POST", "/api/dashboard/closed", body=b'{"pid": 5}', token=False)[0] == 401
    status, headers, _ = request(server, "GET", "/api/dashboard/closed")
    assert status == 405 and headers["allow"] == "POST"


def test_the_closed_notice_says_so_when_nothing_manages_the_dashboard(make_server: Any) -> None:
    server, _ = make_server()
    assert post_json(server, "/api/dashboard/closed", {"pid": 5})[0] == 501


def test_a_failing_launcher_callback_is_a_500_not_a_dead_server(make_server: Any) -> None:
    def broken(pid: int) -> bool:
        raise RuntimeError("boom")

    server, _ = make_server(dashboard_closed_cb=broken)
    assert post_json(server, "/api/dashboard/closed", {"pid": 5})[0] == 500
    assert request(server, "GET", "/api/state")[0] == 200


def test_launcher_reports_failure_when_the_process_cannot_start(make_server: Any, settings: Settings,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise OSError("no such file")

    monkeypatch.setattr(dashboard.subprocess, "Popen", refuse)
    server, _ = make_server()
    assert dashboard.DashboardLauncher(server, settings).open() is False


def test_dashboard_main_without_token_or_port_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(dashboard.TOKEN_ENV, raising=False)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5000"]) == 2
    monkeypatch.setenv(dashboard.TOKEN_ENV, "t")
    assert dashboard.dashboard_main(["--dashboard"]) == 2


def test_dashboard_main_falls_back_to_the_browser_without_pywebview(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(dashboard.TOKEN_ENV, "tok")
    monkeypatch.setitem(sys.modules, "webview", None)  # importing it raises ImportError
    monkeypatch.setattr(dashboard, "_read_state", lambda base, token: None)
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5123"]) == dashboard.EXIT_BROWSER_FALLBACK
    assert opened == ["http://127.0.0.1:5123/?k=tok"]          # the page is served to a caller that has the key


def test_dashboard_main_falls_back_when_the_webview_will_not_start(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_webview2(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("WebView2 runtime missing")

    install_fake_webview(monkeypatch, FakeWindow(), start=no_webview2,
                         state=_state_with_bounds({"x": 1, "y": 2, "w": 1200, "h": 780}))
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5124"]) == dashboard.EXIT_BROWSER_FALLBACK
    assert opened == ["http://127.0.0.1:5124/?k=tok"]


def test_dashboard_main_reports_a_failing_window_call_as_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A TypeError from our own create_window call is a bug, not a missing WebView2: the page still
    opens in the browser, but the exit code must not look like the harmless fallback."""
    install_fake_webview(monkeypatch, FakeWindow(),
                         start=lambda *a, **k: pytest.fail("a window that was never created cannot be started"))

    def broken_call(*args: Any, **kwargs: Any) -> None:
        raise TypeError("create_window() got an unexpected keyword argument 'min_size'")

    sys.modules["webview"].create_window = broken_call  # type: ignore[attr-defined]
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    code = dashboard.dashboard_main(["--dashboard", "--port", "5126"])
    assert code == dashboard.EXIT_WINDOW_ERROR
    assert code not in (0, dashboard.EXIT_BROWSER_FALLBACK, dashboard.EXIT_NO_ARGS)
    assert opened == ["http://127.0.0.1:5126/?k=tok"]


def test_a_window_that_cannot_take_the_bridge_functions_is_an_error_too(monkeypatch: pytest.MonkeyPatch) -> None:
    window = FakeWindow()

    def refuse(*functions: Any) -> None:
        raise AttributeError("this pywebview has no expose()")

    window.expose = refuse  # type: ignore[method-assign]
    install_fake_webview(monkeypatch, window, start=lambda *a, **k: pytest.fail("no page without its bridge"))
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5133"]) == dashboard.EXIT_WINDOW_ERROR
    assert opened == ["http://127.0.0.1:5133/?k=tok"]


def test_the_exit_codes_tell_the_cases_apart(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(dashboard.TOKEN_ENV, raising=False)
    codes = {dashboard.EXIT_WINDOW_ERROR, dashboard.EXIT_NO_ARGS, dashboard.EXIT_BROWSER_FALLBACK, 0}
    assert len(codes) == 4
    assert dashboard.dashboard_main(["--dashboard", "--port", "5000"]) == dashboard.EXIT_NO_ARGS


def test_dashboard_saves_bounds_once_on_close(monkeypatch: pytest.MonkeyPatch) -> None:
    saved: list[tuple[str, Any]] = []
    window = FakeWindow(x=100, y=50, width=1300, height=800)

    def run(*args: Any, **kwargs: Any) -> None:
        # The user resizes, then closes: each event handler gets the window's current geometry.
        window.width, window.height = 1400, 900
        for handler in window.events.resized:
            handler()
        for handler in window.events.closing:
            handler()
        for handler in window.events.closed:
            handler()

    install_fake_webview(monkeypatch, window, start=run)
    monkeypatch.setattr(dashboard, "_save_bounds", lambda base, token, bounds: saved.append((token, bounds)))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5125"]) == 0
    assert saved == [("tok", {"x": 100, "y": 50, "w": 1400, "h": 900})]


def test_the_dashboard_tells_the_monitor_its_window_is_gone_after_saving_its_size(monkeypatch: pytest.MonkeyPatch) -> None:
    order: list[str] = []
    window = FakeWindow()

    def run(*args: Any, **kwargs: Any) -> None:
        for handler in window.events.resized:
            handler()
        for handler in window.events.closed:
            handler()

    install_fake_webview(monkeypatch, window, start=run)
    monkeypatch.setattr(dashboard, "_save_bounds", lambda base, token, bounds: order.append("bounds"))
    monkeypatch.setattr(dashboard, "_notify_closed", lambda base, token: order.append(f"closed {base} {token}"))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5134"]) == 0
    assert order == ["bounds", "closed http://127.0.0.1:5134 tok"]


def test_the_notice_goes_out_even_when_no_bounds_were_tracked(monkeypatch: pytest.MonkeyPatch) -> None:
    """A window closed before it was ever moved or resized has no size to save, and still is gone."""
    sent: list[str] = []
    window = FakeWindow()

    def run(*args: Any, **kwargs: Any) -> None:
        for handler in window.events.closed:
            handler()

    install_fake_webview(monkeypatch, window, start=run)
    monkeypatch.setattr(dashboard, "_save_bounds", lambda *a: pytest.fail("there was no size to save"))
    monkeypatch.setattr(dashboard, "_notify_closed", lambda base, token: sent.append(token))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5135"]) == 0
    assert sent == ["tok"]


def test_the_notice_posts_the_childs_process_id_and_never_raises(make_server: Any,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[int] = []
    server, _ = make_server(dashboard_closed_cb=lambda pid: received.append(pid) or True)
    dashboard._notify_closed(f"http://127.0.0.1:{server.port}", server.token)
    assert received == [os.getpid()]
    dashboard._notify_closed(f"http://127.0.0.1:{server.port}", "the wrong token")        # a refusal is not an error
    dashboard._notify_closed("http://127.0.0.1:1", server.token)                          # nobody listening: not either
    assert received == [os.getpid()]


# ── No usable WebView2: the browser, not a blank window (pywebview itself raises nothing) ──────────────────────

@pytest.mark.parametrize(("registered", "expected"), [
    ([], False),
    (["0.0.0.0"], False),                          # registered but not installed, Microsoft's own detection rule
    (["85.0.564.70"], False),                      # older than pywebview accepts
    (["86.0.622.0"], True),
    (["86.0.621.99"], False),
    (["141.0.3537.85"], True),
    (["0.0.0.0", "141.0.3537.85"], True),          # per-user and per-machine registrations are separate entries
    (["", "garbage", "x.y.z"], False),
    ([" 155.0.4283.62 "], True),
])
def test_the_runtime_check_follows_the_version_pywebview_requires(monkeypatch: pytest.MonkeyPatch,
                                                                  registered: list[str], expected: bool) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", lambda: registered)
    assert dashboard.webview2_runtime_available(types.SimpleNamespace(settings={})) is expected


def test_a_fixed_runtime_named_in_pywebviews_settings_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", lambda: [])
    fixed = types.SimpleNamespace(settings={"WEBVIEW2_RUNTIME_PATH": "C:/runtimes/fixed"})
    assert dashboard.webview2_runtime_available(fixed) is True
    assert dashboard.webview2_runtime_available(types.SimpleNamespace(settings={"WEBVIEW2_RUNTIME_PATH": None})) is False


def test_an_unreadable_registry_leaves_the_decision_to_pywebview_and_the_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> list[str]:
        raise PermissionError("denied")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", broken)
    assert dashboard.webview2_runtime_available(types.SimpleNamespace(settings={})) is True


def test_the_runtime_check_is_not_ours_to_make_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", lambda: pytest.fail("no registry off Windows"))
    assert dashboard.webview2_runtime_available(types.SimpleNamespace(settings={})) is True


class _FakeRegistryKey:
    def __init__(self, value: str) -> None:
        self.value = value

    def __enter__(self) -> "_FakeRegistryKey":
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


def test_the_registered_versions_are_read_where_edgeupdate_keeps_them(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime = dashboard.WEBVIEW2_CLIENTS[0]
    present = {
        ("HKCU", rf"Software\Microsoft\EdgeUpdate\Clients\{runtime}"): "141.0.1",
        ("HKLM", rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{runtime}"): "140.0.2",
        ("HKLM", rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{dashboard.WEBVIEW2_CLIENTS[3]}"): "145.0.3",
    }
    fake = types.ModuleType("winreg")
    fake.HKEY_CURRENT_USER, fake.HKEY_LOCAL_MACHINE = "HKCU", "HKLM"  # type: ignore[attr-defined]

    def open_key(hive: str, path: str) -> _FakeRegistryKey:
        if (hive, path) not in present:
            raise FileNotFoundError(path)
        return _FakeRegistryKey(present[(hive, path)])

    fake.OpenKey = open_key  # type: ignore[attr-defined]
    fake.QueryValueEx = lambda key, name: (key.value, 1) if name == "pv" else pytest.fail(name)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", ORIGINAL_RUNTIME_VERSIONS)
    assert sorted(dashboard._registered_runtime_versions()) == ["140.0.2", "141.0.1", "145.0.3"]


@pytest.mark.skipif(sys.platform != "win32", reason="the registry is Windows only")
def test_the_real_registry_answers_with_a_list_of_version_strings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", ORIGINAL_RUNTIME_VERSIONS)
    versions = dashboard._registered_runtime_versions()          # read only; what is there depends on the machine
    assert isinstance(versions, list) and all(isinstance(v, str) for v in versions)


def test_dashboard_main_opens_the_browser_at_once_without_a_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    created = install_fake_webview(monkeypatch, FakeWindow(),
                                   start=lambda *a, **k: pytest.fail("pywebview would open a blank IE11 window here"))
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(dashboard, "_registered_runtime_versions", lambda: [])
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5136"]) == dashboard.EXIT_BROWSER_FALLBACK
    assert opened == ["http://127.0.0.1:5136/?k=tok"] and created == []         # no window was ever made


def _guarded_start(window: FakeWindow, before: Any = None) -> Any:
    """A webview.start that runs the guard function as pywebview does, in a thread, and returns when it has finished."""
    def start(func: Any = None, *args: Any, **kwargs: Any) -> None:
        if before is not None:
            before(window)
        thread = threading.Thread(target=func)
        thread.start()
        thread.join(10)
        assert not thread.is_alive(), "the guard did not finish"
    return start


def test_a_renderer_that_is_not_webview2_sends_the_page_to_the_browser(monkeypatch: pytest.MonkeyPatch,
                                                                        caplog: pytest.LogCaptureFixture) -> None:
    """pywebview picks the IE11 engine without a word when it finds no runtime: the window would stay blank."""
    window = FakeWindow()
    install_fake_webview(monkeypatch, window, renderer="mshtml", start=_guarded_start(window))
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    with caplog.at_level("WARNING", logger="usage_monitor.ui.dashboard"):
        code = dashboard.dashboard_main(["--dashboard", "--port", "5137"])
    assert code == dashboard.EXIT_BROWSER_FALLBACK
    assert opened == ["http://127.0.0.1:5137/?k=tok"] and window.destroyed is True
    assert any("mshtml" in record.getMessage() for record in caplog.records)           # and the log says why


def test_a_page_that_never_loads_is_sent_to_the_browser_after_the_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """A WebView2 that fails to start leaves a window and no error: the load event never comes."""
    monkeypatch.setattr(dashboard, "LOAD_TIMEOUT_S", 0.4)
    window = FakeWindow()
    install_fake_webview(monkeypatch, window, start=_guarded_start(window))
    opened: list[str] = []
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: opened.append(url) or True)
    began = time.monotonic()
    assert dashboard.dashboard_main(["--dashboard", "--port", "5138"]) == dashboard.EXIT_BROWSER_FALLBACK
    assert 0.3 <= time.monotonic() - began < 5
    assert opened == ["http://127.0.0.1:5138/?k=tok"] and window.destroyed is True


def test_a_page_that_loads_leaves_the_window_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dashboard, "LOAD_TIMEOUT_S", 0.4)
    window = FakeWindow()
    install_fake_webview(monkeypatch, window, start=_guarded_start(window, before=lambda w: w.events.loaded.set()))
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: pytest.fail("the page loaded; no browser"))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5139"]) == 0
    assert window.destroyed is False


def test_a_window_the_user_closes_before_the_page_loads_does_not_open_the_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dashboard, "LOAD_TIMEOUT_S", 5.0)
    window = FakeWindow()
    install_fake_webview(monkeypatch, window, start=_guarded_start(window, before=lambda w: w.events.closed.set()))
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: pytest.fail("the user closed the window"))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5140"]) == 0


def test_the_guard_does_not_keep_the_process_alive_after_the_loop_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    """pywebview's start(func) runs the guard in a thread that is not a daemon; it must end with the GUI loop."""
    monkeypatch.setattr(dashboard, "LOAD_TIMEOUT_S", 30.0)
    window = FakeWindow()
    threads: list[threading.Thread] = []

    def start(func: Any = None, *args: Any, **kwargs: Any) -> None:
        thread = threading.Thread(target=func)
        thread.start()
        threads.append(thread)                 # and the loop ends at once, without the page ever loading

    install_fake_webview(monkeypatch, window, start=start)
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: pytest.fail("the loop had ended"))
    assert dashboard.dashboard_main(["--dashboard", "--port", "5141"]) == 0
    threads[0].join(5)
    assert not threads[0].is_alive()


def test_a_window_that_will_not_close_does_not_turn_the_fallback_into_a_crash(monkeypatch: pytest.MonkeyPatch,
                                                                              caplog: pytest.LogCaptureFixture) -> None:
    window = FakeWindow()

    def refuse() -> None:
        raise RuntimeError("Main window failed to start")

    window.destroy = refuse  # type: ignore[method-assign]
    install_fake_webview(monkeypatch, window, renderer="mshtml", start=_guarded_start(window))
    monkeypatch.setattr(dashboard.webbrowser, "open", lambda url: True)
    with caplog.at_level("ERROR", logger="usage_monitor.ui.dashboard"):
        assert dashboard.dashboard_main(["--dashboard", "--port", "5142"]) == dashboard.EXIT_BROWSER_FALLBACK
    assert any("window check failed" in record.getMessage() for record in caplog.records)


def test_the_guards_timeout_is_shorter_than_the_launchers_patience() -> None:
    assert dashboard.LOAD_TIMEOUT_S < dashboard.START_GRACE_S


# ── The bridge: the page may call five functions and nothing it can reach through them ──────────────────────

def test_the_page_gets_its_functions_one_by_one_and_no_js_api_object(monkeypatch: pytest.MonkeyPatch) -> None:
    window = FakeWindow()
    created = install_fake_webview(monkeypatch, window)
    assert dashboard.dashboard_main(["--dashboard", "--port", "5143"]) == 0
    assert "js_api" not in created[0]                      # pywebview resolves a js_api call by getattr, private names included
    assert window.exposed == list(dashboard.BRIDGE_FUNCTIONS) == [
        "allow_focus", "get_token", "open_external", "save_export", "set_chrome"]


class _BridgeOs:
    """What a page script would love to reach: the os module that pywebview's GUI module imports."""
    ran: list[str] = []

    @classmethod
    def system(cls, command: str) -> int:
        cls.ran.append(command)
        return 0


def _bridge_window(js_api: Any = None) -> Any:
    """The parts of a pywebview Window that expose() and js_bridge_call read, with pywebview's own expose()."""
    window_module = pytest.importorskip("webview.window")

    class Window:
        expose = window_module.Window.expose

        def __init__(self) -> None:
            self._expose_lock = threading.Lock()
            self._functions: dict[str, Any] = {}
            self._js_api = js_api
            self.events = types.SimpleNamespace(loaded=types.SimpleNamespace(is_set=lambda: False))
            self.gui = types.SimpleNamespace(os=_BridgeOs)           # the real window's gui is the winforms module
            self.answers: queue.Queue[str] = queue.Queue()

        def evaluate_js(self, script: str, *args: Any, **kwargs: Any) -> None:
            self.answers.put(script)

        def run_js(self, script: str) -> None:
            self.answers.put(script)

    return Window()


def test_a_page_script_cannot_walk_from_the_api_to_os_system_through_the_bridge() -> None:
    util = pytest.importorskip("webview.util")
    _BridgeOs.ran = []
    window = _bridge_window()
    api = dashboard.DashboardApi("tok")
    api._bind(window)
    dashboard.expose_api(window, api)

    for name in ("_window.gui.os.system", "_window.gui", "_bind", "_token", "_saving",
                 "get_token.__self__._window.gui.os.system", "no_such_call"):
        util.js_bridge_call(window, name, ["echo pwned"], "id-attack")
    time.sleep(0.3)                                         # js_bridge_call runs an allowed call in a thread
    assert _BridgeOs.ran == [] and window.answers.empty()

    util.js_bridge_call(window, "get_token", [], "id-control")                          # an exposed call still works
    assert "tok" in window.answers.get(timeout=5)
    util.js_bridge_call(window, "open_external", ["https://evil.example/"], "id-link")   # and still checks its own input
    assert "false" in window.answers.get(timeout=5)

    # The control: the same walk through a js_api object, which is how the window used to be wired.
    old = _bridge_window(js_api=api)
    util.js_bridge_call(old, "_window.gui.os.system", ["echo pwned"], "id-old")
    deadline = time.monotonic() + 5
    while not _BridgeOs.ran and time.monotonic() < deadline:
        time.sleep(0.05)
    if not _BridgeOs.ran:
        pytest.skip("this pywebview no longer resolves private names through js_api; the attack cannot be shown")
    assert _BridgeOs.ran == ["echo pwned"]


@ui_only
def test_dashboard_child_opens_a_window_and_stays_up(tmp_path: Path, make_server: Any) -> None:
    """Starts the real pywebview child against a live API and checks that its window stays open."""
    server, _ = make_server()
    env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_DASHBOARD_TOKEN=server.token, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
    repo = str(Path(__file__).resolve().parents[1])
    child = subprocess.Popen([sys.executable, "-m", "usage_monitor.ui.dashboard", "--port", str(server.port)],
                             env=env, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=NO_WINDOW)
    try:
        time.sleep(6)
        code = child.poll()
        if code == dashboard.EXIT_BROWSER_FALLBACK:
            detail = child.stderr.read()[-400:].decode("utf-8", "replace") if child.stderr else ""
            pytest.skip("the child fell back to the browser: pywebview or WebView2 is not available here " + detail)
        assert code is None, f"the dashboard exited with code {code}: " + (child.stderr.read()[-800:] if child.stderr else b"").decode("utf-8", "replace")
    finally:
        child.terminate()
        child.wait(timeout=10)


@ui_only
def test_a_dashboard_saved_off_screen_opens_on_a_screen(tmp_path: Path, make_server: Any, settings: Settings) -> None:
    """The real pywebview child with a saved position on a monitor that no longer exists (x = 9000)."""
    from usage_monitor.ui import win32

    settings.update({"dashboard_bounds": {"x": 9000, "y": 100, "w": 1200, "h": 780}})
    server, _ = make_server()
    env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_DASHBOARD_TOKEN=server.token, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
    repo = str(Path(__file__).resolve().parents[1])
    child = subprocess.Popen([sys.executable, "-m", "usage_monitor.ui.dashboard", "--port", str(server.port)],
                             env=env, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=NO_WINDOW)
    try:
        hwnd = None
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and hwnd is None and child.poll() is None:
            time.sleep(0.5)
            hwnd = dashboard._find_window_of(child.pid)
        if child.poll() == dashboard.EXIT_BROWSER_FALLBACK:
            pytest.skip("the dashboard fell back to the browser: pywebview or WebView2 is not available here")
        assert hwnd is not None, f"no dashboard window (exit code {child.poll()})"
        time.sleep(1.0)                                    # let the placement settle
        # Asks Windows itself, so the answer does not depend on how this process scales its coordinates.
        assert win32.MonitorFromWindow(hwnd, win32.MONITOR_DEFAULTTONULL), "the window opened off every screen"
    finally:
        child.terminate()
        child.wait(timeout=10)


@ui_only
def test_launcher_focuses_the_open_dashboard_instead_of_starting_another(make_server: Any, settings: Settings,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    server, _ = make_server()
    for key, value in REAL_PROFILE_ENV.items():  # the launcher's child inherits this environment
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(dashboard, "build_command", lambda port, **_kw: [
        sys.executable, "-m", "usage_monitor.ui.dashboard", "--port", str(port)])
    launcher = dashboard.DashboardLauncher(server, settings)
    try:
        assert launcher.open() is True
        first = launcher.pid
        assert first is not None
        deadline = time.monotonic() + 20
        focused = False
        while time.monotonic() < deadline and launcher.running and not focused:
            time.sleep(0.5)
            focused = dashboard.focus_window(first)
        if not launcher.running:
            if launcher.exit_code == dashboard.EXIT_BROWSER_FALLBACK:
                pytest.skip("the dashboard fell back to the browser: pywebview or WebView2 is not available here")
            pytest.fail(f"the dashboard process exited with code {launcher.exit_code}")
        assert focused, "the dashboard window was not found by its process id"
        assert launcher.open() is True
        assert launcher.pid == first  # the second open focused the window; it did not start a second one
    finally:
        launcher.close()
    assert launcher.running is False


# The page the restore test serves: its top half white, its bottom half black. Drawn, about half of the client area
# differs clearly from the most common colour. A window whose web view draws nothing shows its own flat background: 0.
LOUD_PAGE = ('<!doctype html><html><head><meta name="monitor-token" content=""></head><body style="margin:0">'
             '<div style="height:50vh;background:#fff"></div><div style="height:50vh;background:#000"></div>'
             '</body></html>')
DRAWN_SHARE = 0.25


def _client_pixels(hwnd: int) -> list[tuple[int, int, int]] | None:
    """The window's client area as Windows composes it, every 4th pixel each way, as (r, g, b). PrintWindow with
    PW_CLIENTONLY | PW_RENDERFULLCONTENT also captures WebView2's DirectComposition content, wherever the window
    is on screen. None while the window has no client area (minimized) or the capture fails."""
    import ctypes  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415

    from usage_monitor.ui import win32  # noqa: PLC0415
    rect = wintypes.RECT()
    if not win32.GetClientRect(hwnd, ctypes.byref(rect)) or rect.right < 50 or rect.bottom < 50:
        return None
    width, height = rect.right, rect.bottom
    user32 = ctypes.WinDLL("user32")
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    user32.PrintWindow.restype = wintypes.BOOL
    hbitmap, bits = win32.create_dib_section(width, height)
    dc = win32.CreateCompatibleDC(None)
    try:
        old = win32.SelectObject(dc, hbitmap)
        drew = user32.PrintWindow(hwnd, dc, 3)
        win32.SelectObject(dc, old)
        raw = ctypes.string_at(bits, width * height * 4) if drew else b""
    finally:
        win32.DeleteDC(dc)
        win32.DeleteObject(hbitmap)
    if not raw:
        return None
    stride = width * 4
    return [(raw[i + 2], raw[i + 1], raw[i])                 # BGRA
            for row in range(0, height, 4) for i in range(row * stride, row * stride + stride, 16)]


def _drawn_share(pixels: list[tuple[int, int, int]]) -> float:
    """The share of ``pixels`` that differ clearly from the most common colour, the page's background."""
    counts = collections.Counter(pixels)
    background = counts.most_common(1)[0][0]
    far = sum(n for colour, n in counts.items() if sum(abs(a - b) for a, b in zip(colour, background)) > 60)
    return far / len(pixels)


@ui_only
def test_a_minimized_dashboard_shows_its_page_again_when_it_is_opened(make_server: Any, settings: Settings, webui: Path,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """#39: opening the dashboard (tray, widget or strip) while it was minimized brought the window back black, and
    only a second minimize and restore from its own taskbar button showed the page. It must be drawn again."""
    from usage_monitor.ui import platform as ui_platform  # noqa: PLC0415
    from usage_monitor.ui import win32  # noqa: PLC0415
    if ui_platform.is_locked():
        pytest.skip("the screen is locked: WebView2 draws nothing then, so the page cannot be checked")
    (webui / "index.html").write_text(LOUD_PAGE, encoding="utf-8")
    server, _ = make_server()
    for key, value in REAL_PROFILE_ENV.items():  # the launcher's child inherits this environment
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(dashboard, "build_command", lambda port, **_kw: [
        sys.executable, "-m", "usage_monitor.ui.dashboard", "--port", str(port)])
    launcher = dashboard.DashboardLauncher(server, settings)

    def drawn(hwnd: int) -> float:
        pixels = None if win32.IsIconic(hwnd) else _client_pixels(hwnd)
        return _drawn_share(pixels) if pixels else 0.0

    def within(seconds: float, check: Callable[[], bool]) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if check():
                return True
            time.sleep(0.25)
        return check()

    def page_up(hwnd: int, seconds: float) -> bool:
        """The page is drawn within ``seconds``, and still drawn a second later. A lock skips the test: WebView2 draws
        nothing while the screen is locked."""
        up = within(seconds, lambda: drawn(hwnd) > DRAWN_SHARE)
        if up:
            time.sleep(1.0)
            up = drawn(hwnd) > DRAWN_SHARE
        if not up and ui_platform.is_locked():
            pytest.skip("the screen was locked during the test: WebView2 draws nothing then")
        return up

    try:
        assert launcher.open() is True
        pid = launcher.pid
        assert pid is not None
        hwnd = None
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and hwnd is None and launcher.running:
            time.sleep(0.5)
            hwnd = dashboard.find_window_of(pid)
        if not launcher.running and launcher.exit_code == dashboard.EXIT_BROWSER_FALLBACK:
            pytest.skip("the dashboard fell back to the browser: pywebview or WebView2 is not available here")
        assert hwnd is not None, f"no dashboard window (exit code {launcher.exit_code})"
        # Always on top, so no other window can cover it: WebView2 also stops drawing a window that is covered, and
        # a test process, unlike the monitor right after a click, may not bring a window to the front.
        win32.SetWindowPos(hwnd, win32.HWND_TOPMOST, 0, 0, 0, 0, win32.SWP_NOMOVE | win32.SWP_NOSIZE | win32.SWP_NOACTIVATE)
        assert page_up(hwnd, 30), f"the page never drew (share {drawn(hwnd):.4f})"

        win32.PostMessageW(hwnd, dashboard.WM_SYSCOMMAND, 0xF020, 0)   # SC_MINIMIZE: the minimize button
        assert within(5, lambda: bool(win32.IsIconic(hwnd))), "the window did not minimize"
        time.sleep(5.0)              # minimized as long as in the repro that showed the black window (#39)

        assert dashboard.focus_window(pid) is True                       # what every "open the dashboard" does
        assert within(5, lambda: not win32.IsIconic(hwnd)), "the window was not restored"
        time.sleep(1.0)              # a frame kept from before the minimize must not pass for a drawn page
        assert page_up(hwnd, 6), f"the window came back without its page (share {drawn(hwnd):.4f})"
        assert launcher.pid == pid
    finally:
        launcher.close()
    assert launcher.running is False


# ── Overview layout in the real web view ──────────────────────────────────────────

# Runs in a child process: pywebview must own its main thread. The window is parked far off screen, so
# nothing flashes up, and it is resized through the (outer) sizes in argv[2], like DEFAULT_SIZE.
_LAYOUT_PROBE = r"""
import json, sys, time
import webview

URL, SIZES = sys.argv[1], json.loads(sys.argv[2])
MEASURE = '''(() => {
  const cards = [...document.querySelectorAll('.nm-grid > .nm-card')].map(card => {
    const inner = card.querySelector('.nm-card-in');
    const tile = card.querySelector('.nm-tile .nm-big');
    return {name: card.id || card.getAttribute('data-limit') || card.getAttribute('data-card') || '?',
            over: inner.scrollHeight - inner.clientHeight,
            tiles: tile ? +(inner.getBoundingClientRect().bottom - tile.getBoundingClientRect().bottom).toFixed(2) : null};
  });
  // the plan block's lines: the facts' own spans (the plan's name sits in a span of its own inside one, #98)
  const plan = [...document.querySelectorAll('#cost .nm-plan .nm-facts > span')].map(span => span.textContent);
  const main = document.getElementById('main');
  // For the failure message only: what else could take the cards' height (a scrollbar, a banner, the scale, the fonts).
  const page = {main: main && [main.clientWidth, main.clientHeight, main.scrollWidth, main.scrollHeight],
                banners: [...document.querySelectorAll('.nm-msg, .nm-update')].map(el => el.className),
                dpr: devicePixelRatio, fonts: document.fonts.status, visible: document.visibilityState};
  return JSON.stringify({vw: innerWidth, vh: innerHeight, cards: cards, plan: plan, page: page});
})()'''
results = []

def probe(window):
    try:
        # The page draws every card at once, with placeholders (section.nm-card[data-state=pending], figures marked
        # data-pending). Measure once the cost card holds its numbers and its plan lines and nothing is pending.
        for _ in range(150):
            if window.evaluate_js("!!document.querySelector('#cost .nm-tile') && "
                                  "document.querySelectorAll('#cost .nm-plan .nm-facts > span').length >= 2 && "
                                  "!document.querySelector('.nm-grid [data-pending], .nm-grid .nm-card[data-state=pending]')"):
                break
            time.sleep(0.2)
        for width, height in SIZES:
            window.resize(width, height)
            time.sleep(1.0)
            # A full USAGE_MONITOR_UI_TESTS run on a busy machine once measured every Nostromo card 3 to 5 px over at 1200 x 700,
            # which never happened when the test ran alone: the page was still settling a second after the resize. Measure
            # until two reads agree, which still catches a card that stays clipped; a failure prints what else took room.
            measured = window.evaluate_js(MEASURE)
            for _ in range(20):
                time.sleep(0.3)
                again = window.evaluate_js(MEASURE)
                if again == measured:
                    break
                measured = again
            results.append(json.loads(measured))
    finally:
        print(json.dumps(results), flush=True)
        window.destroy()

window = webview.create_window("layout probe", URL, width=SIZES[0][0], height=SIZES[0][1], x=-30000, y=-30000)
try:
    webview.start(probe, window)
except Exception as exc:
    print("no web view here:", type(exc).__name__, file=sys.stderr)
    sys.exit(3)
"""


# The languages the page is drawn in by the real-web-view tests: English, the pseudo-locale and each language of the app's
# (#108; the headless stand-in's default --langs).
PAGE_LANGS = ["en", "pseudo", *(language for language in i18n.LANGUAGES if language != i18n.DEFAULT)]


def plan_lines(lang: str) -> list[str]:
    """The cost card's plan block in ``lang`` for the dev server's plan (Max 5x at $100 a month), as the clip test reads it
    (in the language's capitals): the catalog's overview.cost.your_plan and overview.cost.plan_price, the name in the page's
    capitals and the price as the language's own format writes it (fr-FR and es-ES: "100 $" with a no-break space; the
    pseudo-locale writes English's, #91)."""
    catalog = i18n.load_catalog(lang)
    price = {"fr": "100\u00a0$", "es": "100\u00a0$"}.get(lang, "$100")
    return [casing.upper(str(catalog.text("overview.cost.your_plan")), lang),
            casing.upper(i18n.fill(str(catalog.text("overview.cost.plan_price")), {"plan": "MAX 5X", "price": price}), lang)]


def test_the_clip_test_reads_the_plan_block_in_each_language() -> None:
    """English reads as it did before #98; the pseudo-locale reads its own words around the same name and price."""
    assert plan_lines("en") == ["YOUR PLAN", "MAX 5X · $100 / MONTH"]
    pseudo = plan_lines("pseudo")
    assert pseudo[0] == i18n.pseudo_text("Your plan").upper()
    assert "MAX 5X" in pseudo[1] and "$100" in pseudo[1] and pseudo[1].startswith("[")
    assert plan_lines("tr") == ["GEÇERLİ PLAN", "MAX 5X · $100 / AY"] and plan_lines("fr")[1] == "MAX 5X · 100\u00a0$ / MOIS"
    assert PAGE_LANGS == ["en", "pseudo", "fr", "es", "tr"]
    probe = (PAGE_CHECKS.parent / "page_probe.js").read_text(encoding="utf-8")
    assert f"const LANGS = list('langs', '{','.join(PAGE_LANGS)}');" in probe          # the stand-in's default


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("theme", ["nostromo/amber", "night_city/edgerun", "gates/blue-light"])
def test_overview_cards_never_clip_their_content_in_the_real_web_view(tmp_path: Path, theme: str, lang: str) -> None:
    """The cost card used to cut the numerals of its two tiles off in the default window (a 1200 x 780 outer
    size leaves a 1184 x 741 page): the plan block had a line more than the approved design, and the cost
    row had a fixed floor below its content. Measured in WebView2, the engine the dashboard really uses,
    for each theme (the page opens in the theme's own look, see _themed_shell). In English and in every other language (#98, #108):
    outside English a line longer than its room wraps, and the Overview grid's rows grow with it, so no card cuts it off."""
    server, settings = devserver.make_server("normal", 0, settings_dir=tmp_path / "dev", theme=theme, lang=lang,
                                             clock=lambda: NOW)
    server.start()
    try:
        env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
        sizes = [[1200, 780], [1200, 700], [1100, 780], [1060, 640]]
        run = subprocess.run([sys.executable, "-c", _LAYOUT_PROBE, server.url, json.dumps(sizes)], env=env,
                             cwd=str(Path(__file__).resolve().parents[1]), capture_output=True, text=True,
                             timeout=120, check=False, creationflags=NO_WINDOW)
    finally:
        server.stop()
        settings.close()
    if run.returncode == 3:
        pytest.skip("pywebview or WebView2 is not available here")
    assert run.returncode == 0, run.stderr[-800:]
    measured = json.loads(run.stdout.strip().splitlines()[-1])
    assert len(measured) == len(sizes)
    assert [casing.upper(line, lang) for line in measured[0]["plan"]] == plan_lines(lang)   # two lines
    for size, result in zip(sizes, measured):
        assert result["vw"] > 1000, f"{size}: the page is in the one column layout"
        clipped = {card["name"]: card["over"] for card in result["cards"] if card["over"] > 0}
        assert not clipped, (f"{size} (page {result['vw']} x {result['vh']}): cards cut their content off: {clipped}; "
                             f"page {result['page']}")
        cost = next(card for card in result["cards"] if card["name"] == "cost")
        assert cost["tiles"] is not None and cost["tiles"] >= 4, f"{size}: the tile numerals touch the card edge"


# ── #98: the page in each language it is built for, in the real web view ─────────────────────────────

# What the real-web-view tests read from the page: the same functions tests/browser/page_probe.js (their headless stand-in)
# uses. English's own overflows, made from an English run of the stand-in, each kept by the owner's decision it names (#98:
# Night City's heading decided, Nostromo's facts until #117; #118 moved the cut subtitles under their titles); the page-words record of
# today's English (#98); #97's update lines.
PAGE_CHECKS = Path(__file__).resolve().parent / "browser" / "page_checks.js"
OVERFLOW_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_overflow_english.json"
PAGE_WORDS_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_words_english.json"
UPDATE_LINES_RECORD = Path(__file__).resolve().parent / "fixtures" / "update_lines_english.json"
# The five looks the owner checks, by the names the records use.
LOOKS_98 = {"nostromo": "nostromo/amber", "night_city": "night_city/blackwall", "edgerun": "night_city/edgerun",
            "gates-dark": "gates/blue-dark", "gates-light": "gates/blue-light"}
CAPS_LOOKS = frozenset({"nostromo", "night_city", "edgerun"})       # the looks that set these words in capitals by CSS
# The looks the boots' words tests hold (#101), with the looks whose boots came after the records (#81: Overseer's hack, held to
# a record of its own); every other test keeps the records' five
WORDS_LOOKS = {**LOOKS_98, "overseer": "overseer/pip"}
OVERFLOW_SIZES = [[1200, 780], [1060, 640], [720, 480]]              # outer sizes; at 1060 Gates' nav column is 232 px
DEFAULT_SIZE = "1200x780"                                            # the default window
# Outside English, the designed cuts (#98's owner question 1, decided on #98): where a row keeps one line by design a look may
# cut a text with an ellipsis, its whole text kept in the element, in its title and in an ancestor's aria-label (#118 took the
# Overview's card metas out: they move under their titles, as the Overview's rows grow; #117 took Nostromo's pace chip out:
# the limit card's facts make room for its word). The same list as tests/browser/page_checks.js's DESIGNED_CUTS, which
# measure() reads in the page to mark each cut (test_the_designed_cuts_are_page_checks_own holds them equal);
# overflow_problems holds each cut to the rules.
DESIGNED_CUTS = [
    # #99's critic 17: data, not words. Its rule is the data's own (cut_problem): not a catalog string, whole in the cell's title
    {"id": "data-cell", "sel": "#main .nm-table td.nm-trunc", "looks": ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light"],
     "data": True,
     "why": "a table cell that holds a name the report gave (a session's title, a folder), cut as English cuts it when the table has no "
            "room: data, whole in the cell's title"},
]
BAR_FLOOR = 96                                                       # outside English a meter's bar keeps at least this many px
CHART_TOLERANCE = 0.5                                                # chart text past its chart or card, or over another (#99)
# The CSS_CAPS selectors a page may show none of (page_checks.js's CAPS_STATE_BOUND, and on the statistics pages
# CAPS_STATE_BOUND_STATS too: what they draw only in some states); a capitals judge fails a page with no element of any other.
CAPS_STATE_BOUND = r"nm-msg|nm-remain|nm-chip|nm-tile|\.fc|nm-pace"
CAPS_STATE_BOUND_STATS = r"nm-tag|nm-closed|nm-none"


def held_webui(folder: Path, moment: datetime = NOW, catch_boot: bool = False,
               words: dict[str, dict[str, str]] | None = None) -> Path:
    """A copy of the dashboard's files whose page keeps its clock at ``moment``, where its dev server's clock is held (the page
    would count down to resets from today's date otherwise, and draw other words than its stand-in, which holds both clocks
    the same way). Only the copy's index.html changes: a script file of its own (script-src is 'self') replaces Date before
    formats.js loads. #101: with ``catch_boot`` a second script before it runs page_checks.js' catchBoot() (the boot as its
    record keeps it, caught before the page's scripts run); ``words`` adds test words to a language's catalog in the copy
    ({language: {key: words}}, a translation the repo does not have yet)."""
    copy = folder / "webui"
    shutil.copytree(server_mod.default_webui_dir(), copy)
    (copy / "held-clock.js").write_text(
        "(function () { var now = %d; var Real = Date;\n"
        "  class Held extends Real { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } }\n"
        "  window.Date = Held; })();\n" % int(moment.timestamp() * 1000), encoding="utf-8", newline="\n")
    index = copy / "index.html"
    text = index.read_text(encoding="utf-8")
    first = '<script src="/static/formats.js"></script>'
    assert text.count(first) == 1
    scripts = '<script src="/static/held-clock.js"></script>\n'
    if catch_boot:
        (copy / "boot-catch.js").write_text(page_checks_function("catchBoot") + "catchBoot();\n", encoding="utf-8", newline="\n")
        scripts = '<script src="/static/boot-catch.js"></script>\n' + scripts
    index.write_text(text.replace(first, scripts + first), encoding="utf-8", newline="\n")
    for language, strings in (words or {}).items():
        catalog = copy / "i18n" / f"{language}.json"
        catalog.write_text(json.dumps({**json.loads(catalog.read_text(encoding="utf-8")), **strings}, ensure_ascii=False, indent=2),
                           encoding="utf-8", newline="\n")
    return copy


def page_checks_function(name: str) -> str:
    """A function of tests/browser/page_checks.js as written (each uses nothing outside itself)."""
    found = re.search(rf"^function {name}\(\) \{{\n.*?^\}}\n", PAGE_CHECKS.read_text(encoding="utf-8"), re.S | re.M)
    assert found, name
    return found.group(0)


def held_server(folder: Path, monkeypatch: pytest.MonkeyPatch, look: str, lang: str, scenario: str = "normal",
                catch_boot: bool = False, words: dict[str, dict[str, str]] | None = None,
                **options: Any) -> tuple[ApiServer, Settings]:
    """The dev server's ``scenario`` (normal by default) in ``look`` and ``lang`` at NOW, serving held_webui's copy."""
    webui_copy = held_webui(folder, catch_boot=catch_boot, words=words)
    monkeypatch.setattr(server_mod, "default_webui_dir", lambda: webui_copy)
    return devserver.make_server(scenario, 0, settings_dir=folder / "dev", theme=WORDS_LOOKS[look], lang=lang,
                                 clock=lambda: NOW, **options)


def test_the_held_page_is_the_page_with_its_clock_held(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real-web-view tests below measure the shipped page: the copy differs from it by the clock script alone, which the
    server serves and the page loads before its formats."""
    shipped = server_mod.default_webui_dir()
    server, settings = held_server(tmp_path, monkeypatch, "nostromo", "en")
    server.start()
    try:
        page = request(server, "GET", "/")[2].decode("utf-8")
        status, _, clock = request(server, "GET", "/static/held-clock.js")
    finally:
        server.stop()
        settings.close()
    assert status == 200 and str(int(NOW.timestamp() * 1000)) in clock.decode("utf-8")
    assert page.index('<script src="/static/held-clock.js"></script>') < page.index('<script src="/static/formats.js"></script>')
    copied = (tmp_path / "webui" / "index.html").read_text(encoding="utf-8")
    assert copied.replace('<script src="/static/held-clock.js"></script>\n', "") == (shipped / "index.html").read_text(encoding="utf-8")
    for path in shipped.rglob("*"):
        if path.is_file() and path.name != "index.html":
            assert (tmp_path / "webui" / path.relative_to(shipped)).read_bytes() == path.read_bytes(), path


# Runs in a child process like _LAYOUT_PROBE. argv: the page's URL, the outer sizes, the pages, tests/browser/page_checks.js,
# what to read and #97's lines. "overflow": measure(), chips(), chartText() (#99) and formChecks() (#100) of each page at
# each size. "caps": the regions and the CSS capitals of each page at the first size, then Settings' and the update banner's
# update texts, with each line written into their line elements. "stats" (#99): each statistics page's regions (every card,
# each chart's text a part of its own) and CSS capitals at the first size, and on History the export card's lines
# (exportLines()) written into its line. "forms" (#100): Settings' and About's regions (every card, by its data-card) and CSS
# capitals at the first size, and on Settings the status lines (exportLines(STATUS_LINES)) written into its line. "run"
# (#114): on each page, once the running update's block shows (Settings' or the banner's), the update texts with the run's
# chips, sizes and line (readUpdate()). "guard" (#102): on each page at each size, the page's language and the guard card's
# boxes each written as GUARD_WORD (guardStress()). #101: "words", the boot the page played as it loaded (bootCaught(): the
# served copy runs catchBoot() first), then on each page at the window's size the CSS words drawn now (wordHosts()) and where a
# warning or critical card's note sits (metaRows()), and with the CSS words record's [host, pseudo] pairs (the argument of the
# lines) each of them as drawn (readWords()); "tips", on each page every chart item hovered and what the tooltip shows
# (gatesTips()); "case", on each page the month and weekday names of #main as Intl writes them and in capitals (oneCase()).
# #123: "pin", Settings' status line at each size before and after a real save, then cleared by the page's clock (statusPin()
# and the readers after it; status_pin_problems judges them).
# #122: "overflow" reads History's odometer row at each size too, with ODO_STRESS more digits (odometer(ODO_STRESS)), and with
# the longest figure a total of its digits, one more and ODO_STRESS more gives (odometer([extra, true])).
# #124: "sidebar", on the first page at each size, sidebar(), measure() and each tab's hover read (navJitter, navJitterSeen).
# #112: "cost", on the first page at each size (the window resized again, up to three times, until its page is the size asked:
# the window less its 16 x 39 px frame), the cost card as shown and with the widest figure (costStress()), measure() and #main's
# scrollbar gutter.
_PAGE_PROBE = r"""
import json, sys, time
import webview

URL, SIZES, PAGES, CHECKS, MODE, LINES = (sys.argv[1], json.loads(sys.argv[2]), json.loads(sys.argv[3]),
                                          open(sys.argv[4], encoding="utf-8").read(), sys.argv[5], json.loads(sys.argv[6]))
CALL = "(function () {\n" + CHECKS + "\nreturn JSON.stringify(@EXPRESSION@);\n})()"     # the checks' text is never formatted
results = []


def ask(window, expression):
    try:
        return json.loads(window.evaluate_js(CALL.replace("@EXPRESSION@", expression)))
    except Exception:
        return None                              # the page is between two documents


def wait_for(window, expression, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if ask(window, expression):
            return True
        time.sleep(0.2)
    return False


def open_page(window, page):
    window.evaluate_js("location.hash = '#%s'" % page)
    settled = wait_for(window, "location.hash === '#%s' && settled()" % page, 40)
    if page == "settings":                       # Gates' colour buttons come with gates.js's own /api/themes (data-g-swatches)
        wait_for(window, "document.documentElement.getAttribute('data-theme') !== 'gates' || "
                         "document.documentElement.hasAttribute('data-g-swatches')", 15)
    time.sleep(1.0)                              # the entrance and the arrival effects are over
    return settled


# #125: the font faces that did not load (document.fonts' status "error"), each as its family and weight.
FAILED_FONTS = ("Array.from(document.fonts).filter(function (f) { return f.status === 'error'; })"
                ".map(function (f) { return f.family + ' ' + f.weight; })")


def steady(window, expression):
    # read until two reads agree: a page still settling after a resize is read again, one that stays wrong fails
    measured = ask(window, expression)
    for _ in range(20):
        time.sleep(0.3)
        again = ask(window, expression)
        if again == measured:
            break
        measured = again
    return measured


def probe(window):
    try:
        if MODE == "overflow":
            for page in PAGES:
                settled = open_page(window, page)
                for width, height in SIZES:
                    window.resize(width, height)
                    time.sleep(1.0)
                    results.append({"page": page, "size": [width, height], "settled": settled,
                                    "measured": steady(window, "measure()"), "chips": steady(window, "chips()"),
                                    "charts": steady(window, "chartText(CHART_TOLERANCE)"), "forms": steady(window, "formChecks()")})
                    if page == "history":
                        results[-1]["odometer"] = steady(window, "odometer(ODO_STRESS)")
                        results[-1]["figures"] = steady(window, "[odometer([1, true]), odometer([ODO_STRESS, true])]")
                    if page == "overview":                      # #117: the limit cards at their widest
                        results[-1]["facts"] = steady(window, "factsStress()")
        elif MODE == "facts":
            # #117 (its critic, finding 1): the Overview's limit cards at their widest at each size
            for page in PAGES:
                settled = open_page(window, page)
                for width, height in SIZES:
                    window.resize(width, height)
                    time.sleep(1.0)
                    results.append({"page": page, "size": [width, height], "settled": settled, "facts": steady(window, "factsStress()"),
                                    "gutter": ask(window, "document.getElementById('main').offsetWidth - document.getElementById('main').clientWidth")})
        elif MODE == "stats":
            for page in PAGES:
                settled = open_page(window, page)
                sels = json.dumps([sel for sel, where in ask(window, "CSS_CAPS") if where in ("*", page)])
                result = {"page": page, "settled": settled, "regions": ask(window, "regions(%s)" % json.dumps([page, False, "*", True])),
                          "sels": json.loads(sels), "caps": ask(window, "readCaps(%s)" % sels)}
                if page == "history":
                    lines = ask(window, "exportLines()") or []
                    result["export"] = {"lines": lines, "said": ask(window, "writeLines(%s)" % json.dumps(
                        ["#export-status", [line["text"] for line in lines]]))}
                results.append(result)
        elif MODE == "forms":
            for page in PAGES:
                settled = open_page(window, page)
                sels = json.dumps([sel for sel, where in ask(window, "CSS_CAPS") if where in ("*", page)])
                result = {"page": page, "settled": settled, "regions": ask(window, "regions(%s)" % json.dumps([page, False, "*"])),
                          "sels": json.loads(sels), "caps": ask(window, "readCaps(%s)" % sels)}
                if page == "settings":
                    lines = ask(window, "exportLines(STATUS_LINES)") or []
                    result["status"] = {"lines": lines, "said": ask(window, "writeLines(%s)" % json.dumps(
                        ["#set-status", [line["text"] for line in lines]]))}
                results.append(result)
        elif MODE == "guard":
            for page in PAGES:
                settled = open_page(window, page)
                for width, height in SIZES:
                    window.resize(width, height)
                    time.sleep(1.0)
                    results.append({"page": page, "size": [width, height], "settled": settled,
                                    "lang": ask(window, "document.documentElement.lang"),
                                    "stress": steady(window, "guardStress(GUARD_WORD)")})
        elif MODE == "words":
            # the boot the page played as it loaded (the served copy's catchBoot), then each page's CSS words at the window's
            # one size; with entries (the CSS words record's [host, pseudo]), each read as drawn on the first page
            wait_for(window, "!!(window.__bootCatch && window.__bootCatch.frame)", 15)
            results.append({"page": "boot", "size": SIZES[0], "caught": ask(window, "bootCaught()")})
            for page in PAGES:
                settled = open_page(window, page)
                result = {"page": page, "size": SIZES[0], "settled": settled, "hosts": steady(window, "wordHosts(WORD_HOSTS)"),
                          "rows": ask(window, "metaRows()")}
                if LINES and page == PAGES[0]:
                    result["drawn"] = ask(window, "readWords(%s)" % json.dumps(LINES))
                results.append(result)
        elif MODE == "tips":
            for page in PAGES:
                settled = open_page(window, page)
                results.append({"page": page, "settled": settled, "tips": ask(window, "gatesTips()")})
        elif MODE == "case":
            for page in PAGES:
                settled = open_page(window, page)
                results.append({"page": page, "settled": settled, "case": ask(window, "oneCase()")})
        elif MODE == "pin":
            # #123: Settings' status line at each size: the empty line, then (in the first size) a real save, then at each size
            # the line at the page's top, middle and end, a control scrolled under its bar and focused as Tab does, the same
            # with a 4-line line; then the page's held clock moved on a second at a time until the line clears
            settled = open_page(window, "settings")
            views = []
            for width, height in SIZES:
                window.resize(width, height)
                time.sleep(1.0)
                ask(window, "statusPinScroll('top')")
                views.append({"size": [width, height], "settled": settled, "empty": steady(window, "statusPin()")})
            window.resize(*SIZES[0])
            time.sleep(1.0)
            saved = []
            for _ in range(2):
                ask(window, "statusPinSaved(true)")
                window.evaluate_js("document.querySelector('#main input[data-key=\"float_text_fx\"]').click()")
                saved.append(wait_for(window, "statusPinSaved(false)", 15))
            time.sleep(0.4)

            def at(where):
                ask(window, "statusPinScroll('%s')" % where)
                time.sleep(0.2)
                return dict(steady(window, "statusPin()") or {}, over=ask(window, "statusPinOver()"))

            def tab():
                prepared = ask(window, "statusPinFocus('prepare')") or {"found": False}
                if prepared.get("found"):
                    ask(window, "statusPinFocus('focus')")
                    time.sleep(0.3)
                    prepared["after"] = ask(window, "statusPinFocus('read')")
                return prepared

            for view in views:
                window.resize(*view["size"])
                time.sleep(1.0)
                view.update(saved=saved, top=at("top"), middle=at("middle"), end=at("end"), tab=tab())
                view["long"] = ask(window, "statusPinLong(4)")
                view.update(longTop=at("top"), longTab=tab())
                ask(window, "statusPinLong(null)")
                results.append(view)
            clear = {"size": SIZES[0], "ticks": 0}
            window.resize(*SIZES[0])
            time.sleep(1.0)
            clear["shown"] = at("top")
            words = "document.getElementById('set-status').textContent"

            def tick():
                ask(window, "statusPinClock(1000)")
                time.sleep(0.9)
                clear["ticks"] += 1

            while clear["ticks"] < 5:
                tick()
            clear["at5"] = ask(window, words)
            while clear["ticks"] < 12 and ask(window, words):
                tick()
            time.sleep(0.4)
            clear["after"] = at("top")
            results.append({"clear": clear})
            # #123's review: the line cleared, a switch scrolled to #main's visible foot, focused and changed as Space does: its
            # line's bar must not cover it
            foot = ask(window, "statusPinFoot('focus')") or {"found": False}
            if foot.get("found"):
                ask(window, "statusPinSaved(true)")
                window.evaluate_js("window.__statusPinFoot.click()")
                foot["saved"] = wait_for(window, "statusPinSaved(false)", 15)
                time.sleep(0.3)
                foot["after"] = ask(window, "statusPinFoot('read')")
            results.append({"foot": foot})
        elif MODE == "run":
            for page in PAGES:
                settled = open_page(window, page)
                box = "#set-update-progress" if page == "settings" else "#update-banner-progress"
                shown = wait_for(window, "!!document.querySelector('%s:not([hidden])')" % box, 40)
                time.sleep(1.0)
                results.append({"page": page, "settled": settled, "shown": shown, "update": ask(window, "readUpdate()")})
        elif MODE == "sidebar":
            settled = open_page(window, PAGES[0])
            for width, height in SIZES:
                window.resize(width, height)
                time.sleep(1.0)
                result = {"page": PAGES[0], "size": [width, height], "settled": settled, "sidebar": steady(window, "sidebar()"),
                          "measured": steady(window, "measure()"), "jitter": []}
                for i in range(len((result["sidebar"] or {}).get("tabs") or [])):
                    ask(window, "navJitter([%d, false])" % i)
                    wait_for(window, "!!navJitterSeen()", 5)
                    result["jitter"].append(ask(window, "navJitterSeen()"))
                results.append(result)
        elif MODE == "cost":
            # #112: the Overview's cost card at each size, its page the size asked where the screen lets it
            settled = open_page(window, PAGES[0])
            for width, height in SIZES:
                asked, outer = [width - 16, height - 39], [width, height]
                window.resize(*outer)
                time.sleep(1.0)
                page = ask(window, "[innerWidth, innerHeight]") or [0, 0]
                for _ in range(3):
                    if page == asked or page[0] <= 0:
                        break
                    outer = [outer[0] + asked[0] - page[0], outer[1] + asked[1] - page[1]]
                    window.resize(*outer)
                    time.sleep(1.0)
                    page = ask(window, "[innerWidth, innerHeight]") or [0, 0]
                results.append({"page": PAGES[0], "size": [width, height], "window": outer, "vw": page[0], "vh": page[1],
                                "settled": settled, "shown": steady(window, "costStress(['shown', 0])"),
                                "widest": steady(window, "costStress(['widest', 0])"),
                                "beside": steady(window, "costStress(['beside', 0])"),
                                "extra": steady(window, "costStress(['widest', COST_EXTRA])"),
                                "word": steady(window, "costStress(['word', 0])"), "measured": steady(window, "measure()"),
                                "gutter": ask(window, "document.getElementById('main').offsetWidth - "
                                                      "document.getElementById('main').clientWidth")})
        else:
            for page in PAGES:
                settled = open_page(window, page)
                sels = json.dumps([sel for sel, where in ask(window, "CSS_CAPS") if where in ("*", page)])
                results.append({"page": page, "settled": settled,
                                "regions": ask(window, "regions(%s)" % json.dumps([page, page == PAGES[0], None])),
                                "caps": ask(window, "readCaps(%s)" % sels)})
            window.evaluate_js("location.hash = '#settings'")
            wait_for(window, "!!document.querySelector('[data-action=\"install-update\"]:not([hidden])')", 40)
            time.sleep(1.0)
            results.append({"page": "settings", "update": ask(window, "readUpdate()"),
                            "lines": ask(window, "writeLines(%s)" % json.dumps(["#set-update-status", LINES]))})
            window.evaluate_js("location.hash = '#overview'")
            wait_for(window, "!!document.querySelector('.nm-update .nm-status')", 40)
            time.sleep(1.0)
            results.append({"page": "banner", "update": ask(window, "readUpdate()"),
                            "lines": ask(window, "writeLines(%s)" % json.dumps([".nm-update .nm-status", LINES]))})
    finally:
        print("FAILED_FONTS " + json.dumps(ask(window, FAILED_FONTS)), flush=True)    # #125: run_page_probe fails on any
        print(json.dumps(results), flush=True)
        window.destroy()


window = webview.create_window("page probe", URL + "#" + PAGES[0], width=SIZES[0][0], height=SIZES[0][1], x=-30000, y=-30000)
try:
    webview.start(probe, window)
except Exception as exc:
    print("no web view here:", type(exc).__name__, file=sys.stderr)
    sys.exit(3)
"""


def run_page_probe(server: ApiServer, tmp_path: Path, mode: str, sizes: list[list[int]], pages: list[str],
                   lines: list[str] | None = None, timeout: float = 240) -> list[dict[str, Any]]:
    """_PAGE_PROBE in a child process against ``server``; skips where pywebview or WebView2 is missing."""
    env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
    run = subprocess.run([sys.executable, "-c", _PAGE_PROBE, server.url, json.dumps(sizes), json.dumps(pages), str(PAGE_CHECKS),
                          mode, json.dumps(lines or [])], env=env, cwd=str(Path(__file__).resolve().parents[1]),
                         capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=False, creationflags=NO_WINDOW)
    if run.returncode == 3:
        pytest.skip("pywebview or WebView2 is not available here")
    assert run.returncode == 0, run.stderr[-800:]
    lines = run.stdout.strip().splitlines()
    assert not failed_fonts(lines), (f"#125: {', '.join(failed_fonts(lines))} did not load in the probe window, so its "
                                     "words were measured in a fallback face")
    return json.loads(lines[-1])


def failed_fonts(lines: list[str]) -> list[str]:
    """#125: the font faces _PAGE_PROBE's window reports as not loaded (document.fonts' "error"), named without quotes; a
    probe that printed no such line (it stopped before its end) names none."""
    found = next((line for line in lines if line.startswith("FAILED_FONTS ")), None)
    faces = json.loads(found.split(" ", 1)[1]) if found else []
    return sorted({str(face).replace('"', "") for face in faces or []})


def overflow_known(look: str, lang: str) -> list[dict[str, Any]]:
    """English's own overflows in ``look`` in the normal scenario (OVERFLOW_RECORD); another language has none."""
    if lang != "en":
        return []
    known = json.loads(OVERFLOW_RECORD.read_text(encoding="utf-8"))["known"]
    return [k for k in known if look in k["looks"] and (k["states"] == "*" or "normal" in k["states"])]


def known_match(known: list[dict[str, Any]], item: dict[str, Any], page: str, size: str) -> dict[str, Any] | None:
    """The entry of ``known`` that names ``item`` on ``page`` at ``size``, if any."""
    return next((k for k in known if k["kind"] == item["kind"] and k["at"] == item["at"] and k["page"] == page and size in k["sizes"]),
                None)


def cut_problem(item: dict[str, Any], look: str, lang: str, page: str, size: str) -> str | None:
    """Why an element cut with a visible ellipsis outside English (measure()'s cut) is not a designed cut that passes, or None
    when it is one: in DESIGNED_CUTS and in one of its looks, its text a whole catalog string (no script cut it), its title
    that text, an ancestor's aria-label holding it, and in a real language never in the default window (#108), English's
    words standing in included (since #118 English's record names no cut there to stand in for). A data cut (#99: a name the
    report gave, in a table cell) passes at any size in any language when its text is no catalog string and its title holds
    that text whole."""
    cut = item["cut"]
    designed = next((d for d in DESIGNED_CUTS if d["id"] == cut["designed"]), None)
    if designed is None:
        return "an ellipsis not in DESIGNED_CUTS" + (f" (on a {cut['role']})" if cut.get("role") else "")
    if look not in designed["looks"]:
        return f"a designed cut ({designed['id']}) in a look that does not cut it"
    if designed.get("data"):
        # a name the report gave, cut as English cuts it (#99's critic 17): any size and language, never a catalog string,
        # whole in the cell's title (the row's tooltip, or the folder's path); no aria-label asked for, as English has none
        if cut["catalog"]:
            return f"a data cut ({designed['id']}) whose text is a catalog string"
        if cut["title"] is None or cut["full"] not in cut["title"]:
            return f"a data cut ({designed['id']}) whose title does not hold its whole text (title {cut['title']!r})"
        return None
    if not cut["catalog"]:
        return f"a designed cut ({designed['id']}) whose text is not a whole catalog string"
    if cut["title"] != cut["full"]:
        return f"a designed cut ({designed['id']}) without its whole text in its title (title {cut['title']!r})"
    if not cut["named"]:
        return f"a designed cut ({designed['id']}) whose whole text is in no ancestor's aria-label"
    if lang != "pseudo" and size == DEFAULT_SIZE:
        return f"a designed cut ({designed['id']}) in a real language in the default window"
    return None


def chip_problems(chip: dict[str, Any], lang: str) -> list[str]:
    """What is wrong with one chip as chips() reads it (#98's review, finding F2; the stand-in's widths step judges the same):
    its words' ink less than 1 px clear of a framed chip's top or bottom (inside an unframed one's box); its frame out of
    its card while its words stay in (words that leave are measure()'s); outside English a chip's own word on more than one
    line."""
    room = 1 if chip["framed"] else 0
    problems = []
    if chip["top"] < room or chip["bottom"] < room:
        problems.append(f"the ink of {chip['at']} {chip['text']!r} sits {chip['top']} / {chip['bottom']} px inside its box")
    if chip["out"] > 0.5 and chip["wordsOut"] <= 0.5:
        problems.append(f"the frame of {chip['at']} {chip['text']!r} runs {chip['out']} px out of its card")
    if lang != "en" and chip["chip"] and chip["lines"] > 1:
        problems.append(f"the word of {chip['at']} {chip['text']!r} takes {chip['lines']} lines")
    return problems


def overflow_problems(look: str, lang: str, results: list[dict[str, Any]]) -> list[str]:
    """What runs past its room in ``results`` (each page at each size, as measure() reads it) that English's record does not
    name, and a known one that runs more than 1 px further than in English; in English, a known one its view does not
    measure (#98's third review: the record and the page have parted ways, or the measure no longer sees a cut under a px;
    such a cut is asked for at the record's device pixel ratio of 1 alone, since at another display scaling it hangs on the
    glyph metrics); and each chip chips() reads that chip_problems fails, in every language. Outside English (#98's owner
    question 1, as decided): a cut with an ellipsis that is not a designed cut passing cut_problem's rules, an ellipsis set
    on a nav tab, the header's link words, a sentence line or a figure (measure()'s styled), and a meter's bar under
    BAR_FLOOR. Since #118 an English Overview subtitle cut is no exception: English cuts none (they move under their titles),
    so one fails as anything else the record does not name, at any width and in WebView2 too. And since #117, in every
    language, what facts_problems finds in the Overview's limit cards at their widest (a result's facts)."""
    known = overflow_known(look, lang)
    problems = []
    for result in results:
        size = "%dx%d" % tuple(result["size"])
        page = result["page"]
        measured = result["measured"]
        if not result.get("settled", True):
            problems.append(f"{page} {size}: the page did not settle")
        for item in measured["over"]:
            past = item["sw"] - item["cw"] if item["kind"] == "wide" and "by" not in item else item.get("by")   # a cut under a px: by
            match = known_match(known, item, page, size)
            if match is None and lang != "en" and item.get("cut"):
                why = cut_problem(item, look, lang, page, size)
                if why:
                    problems.append(f"{page} {size}: {why}: {item['at']} {item['cut']['full']!r}")
            elif match is None:
                problems.append(f"{page} {size}: {item}")
            elif past > match["by"] + 1:
                problems.append(f"{page} {size}: {item['at']} runs {past} px past its box, English's known {match['by']} px")
        for chip in result.get("chips") or []:
            problems.extend(f"{page} {size}: {why}" for why in chip_problems(chip, lang))
        problems.extend(f"{page} {size}: {why}" for why in facts_problems(result.get("facts")))      # #117
        if lang == "en":
            dpr = measured.get("dpr", 1)
            for k in known:
                if k["page"] == page and size in k["sizes"] and (k["by"] >= 1 or dpr == 1) and not any(
                        item["kind"] == k["kind"] and item["at"] == k["at"] for item in measured["over"]):
                    problems.append(f"{page} {size}: English's known {k['why']} {k['at']} ({k['kind']}, {k['by']} px) is not "
                                    f"measured here (device pixel ratio {dpr})")
            continue
        for styled in measured.get("styled", []):
            problems.append(f"{page} {size}: an ellipsis on a {styled['role']}: {styled['at']}")
        for bar in measured.get("bars", []):
            if any(width < BAR_FLOOR - 0.5 for width in bar["widths"]):
                problems.append(f"{page} {size}: a meter's bar narrower than {BAR_FLOOR} px: {bar['at']} {bar['widths']}")
    return problems


def test_the_designed_cuts_are_page_checks_own() -> None:
    """DESIGNED_CUTS, BAR_FLOOR and CHART_TOLERANCE here are tests/browser/page_checks.js's, which measure() and chartText()
    read in the page (the stand-in and the real web view), and so are CAPS_STATE_BOUND and CAPS_STATE_BOUND_STATS, the
    selectors the stand-in's caps step and stats_caps_problems let a page show none of: each cut names its elements, the
    looks that cut them (by the records' names) and why. #98's words cuts are gone (#118 moved the Overview's card metas under
    their titles, #117 gave Nostromo's pace chip its room); #99's data cut (critic 17) is a table's data cell, in every look,
    the one cut left."""
    source = PAGE_CHECKS.read_text(encoding="utf-8")
    listed = re.search(r"^var DESIGNED_CUTS = (\[.*?^\]);$", source, re.S | re.M)
    assert listed and json.loads(listed.group(1)) == DESIGNED_CUTS
    assert re.search(r"^var BAR_FLOOR = (\d+);$", source, re.M).group(1) == str(BAR_FLOOR)
    assert re.search(r"^var CHART_TOLERANCE = ([\d.]+);$", source, re.M).group(1) == str(CHART_TOLERANCE)
    assert json.loads(re.search(r'^var CAPS_STATE_BOUND = ("[^"]*");$', source, re.M).group(1)) == CAPS_STATE_BOUND
    assert json.loads(re.search(r'^var CAPS_STATE_BOUND_STATS = ("[^"]*");$', source, re.M).group(1)) == CAPS_STATE_BOUND_STATS
    for cut in DESIGNED_CUTS:
        if cut.get("data"):
            assert set(cut) == {"id", "sel", "looks", "why", "data"} and cut["looks"] == list(LOOKS_98), cut
            assert cut["id"] == "data-cell" and cut["sel"] == "#main .nm-table td.nm-trunc", cut
        else:
            assert set(cut) == {"id", "sel", "looks", "why"} and set(cut["looks"]) <= CAPS_LOOKS, cut
    assert [cut["id"] for cut in DESIGNED_CUTS if cut.get("data")] == ["data-cell"]
    assert [cut["id"] for cut in DESIGNED_CUTS] == ["data-cell"]          # #118: no Overview meta is cut; #117: nor the chip


def test_the_overflow_judge_holds_the_designed_cuts_to_their_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    """#98's owner question 1, as decided: outside English an element cut with an ellipsis passes only as a designed cut, in
    one of its looks, with its text a whole catalog string, its title that text and an ancestor's aria-label holding it; in
    a real language never in the default window, English's words standing in included (#118: English's record names no cut
    there to stand in for). Any other ellipsis fails (one on a nav tab says so, since #118 an Overview card's meta, which
    moves under its title, and since #117 Nostromo's pace chip, whose facts make room for it), an ellipsis set on a never-cut
    element fails, and so does a meter's bar under BAR_FLOOR. English is judged by its record alone: an English Overview
    subtitle cut fails at any width, its whole text in its title or not (#118 removed english_subtitle_cut, which passed one).
    No words cut is left in DESIGNED_CUTS, so the rules for one are held on a made-up cut of the chip, in Nostromo, as #98
    designed the chip's."""
    at = "section.nm-card[data-card=limit-weekly][data-limit=weekly_all]>div.nm-card-in>div.nm-row2>div.nm-facts>span.nm-chip"
    cut = {"designed": "made-up-chip", "role": None, "full": "[ÁHÉÁD ÖF PÁÇÉ ıİğ]", "title": "[ÁHÉÁD ÖF PÁÇÉ ıİğ]", "named": True,
           "catalog": True, "lang": None}
    item = {"kind": "wide", "at": at, "sw": 140, "cw": 90, "text": "[ÁHÉÁD ÖF", "cut": cut}
    # #117: the chip is no designed cut (measure() marks it none): one cut with an ellipsis fails in every look and language
    chip = {"page": "overview", "size": [1060, 640], "measured": {"over": [dict(item, cut=dict(cut, designed=None))], "styled": [], "bars": []}}
    for look, lang in (("nostromo", "pseudo"), ("nostromo", "fr"), ("gates-dark", "pseudo")):
        found = overflow_problems(look, lang, [chip])
        assert len(found) == 1 and "not in DESIGNED_CUTS" in found[0], (look, lang, found)
    monkeypatch.setitem(globals(), "DESIGNED_CUTS", DESIGNED_CUTS + [
        {"id": "made-up-chip", "sel": "#main .nm-grid .nm-row2 > .nm-facts > .nm-chip", "looks": ["nostromo"], "why": "made up"}])

    def judge(look: str = "nostromo", lang: str = "pseudo", size: list[int] | None = None, page: str = "overview",
              **changes: Any) -> list[str]:
        measured = {"over": [dict(item, cut=dict(cut, **changes))], "styled": [], "bars": []}
        return overflow_problems(look, lang, [{"page": page, "size": size or [1060, 640], "measured": measured}])

    assert judge() == [] and judge(size=[1200, 780]) == [] and judge(lang="fr") == []
    def one(problems: list[str], words: str) -> bool:
        return len(problems) == 1 and words in problems[0]

    assert one(judge(title=None), "in its title") and one(judge(title="[ÁHÉÁD ÖF"), "in its title")
    assert one(judge(named=False), "aria-label")
    assert one(judge(catalog=False), "catalog")
    assert one(judge(look="night_city"), "a look that does not cut it")
    assert one(judge(designed=None, role="nav tab"), "DESIGNED_CUTS (on a nav tab)")
    assert one(judge(lang="fr", size=[1200, 780]), "default window")
    # English's words standing in a real language pass no default-window cut: English's record names none to stand in for
    standing = {"over": [dict(item, cut=dict(cut, lang="en"))], "styled": [], "bars": []}
    assert one(overflow_problems("nostromo", "fr", [{"page": "overview", "size": [1200, 780], "measured": standing}]), "default window")
    # #118: an Overview card's meta is no designed cut (measure() marks it none): a pseudo-locale or French one fails
    meta_at = "section.nm-card[data-card=surfaces]>div.nm-card-in>div.nm-card-t>span.nm-meta-t"
    meta = {"kind": "wide", "at": meta_at, "sw": 100, "cw": 90,
            "cut": dict(cut, designed=None, full="share, 7 days", title="share, 7 days", lang="en")}
    shown = {"page": "overview", "size": [1200, 780], "measured": {"over": [meta], "styled": [], "bars": []}}
    for look in ("nostromo", "night_city", "edgerun"):
        assert one(overflow_problems(look, "fr", [shown]), "not in DESIGNED_CUTS"), look
        assert one(overflow_problems(look, "pseudo", [dict(shown, size=[1060, 640])]), "not in DESIGNED_CUTS"), look
    # English: an Overview subtitle cut fails at any width, whether its whole text is in its title or not (WebView2 once cut
    # Night City's wider than the stand-in measured, so english_subtitle_cut passed them all; #118 moves them instead)
    en_cut = dict(cut, designed=None, full="share of cost, cycle", title="share of cost, cycle", named=False, lang="en")
    heading = next(k for k in json.loads(OVERFLOW_RECORD.read_text(encoding="utf-8"))["known"] if k["why"] == "heading" and k["page"] == "overview")
    def english(look: str = "nostromo", size: list[int] | None = None, **changes: Any) -> list[str]:
        over = [dict(item, at=meta_at, sw=150, cw=90, text="SHARE OF CO", cut=dict(en_cut, **changes))]
        if look in heading["looks"]:                    # Night City's known heading, which every view of its must measure
            over.append({"kind": heading["kind"], "at": heading["at"], "sw": 100 + heading["by"], "cw": 100})
        return overflow_problems(look, "en", [{"page": "overview", "size": size or [1200, 780], "measured": {"over": over, "styled": [], "bars": []}}])
    for look in ("nostromo", "night_city", "edgerun"):
        assert one(english(look), "SHARE OF CO") and one(english(look, title=None), "SHARE OF CO"), look
        assert one(english(look, size=[1060, 640]), "SHARE OF CO"), look
    # never cut, and the meter's bar
    styled = {"over": [], "styled": [{"at": "li>a", "role": "nav tab"}], "bars": [{"at": "div.nm-meter", "widths": [90, 90]}]}
    found = overflow_problems("night_city", "pseudo", [{"page": "limits", "size": [720, 480], "measured": styled}])
    assert len(found) == 2 and "on a nav tab" in found[0] and "narrower than 96 px" in found[1]
    # (Gates: English's record names nothing of it, so the record asks for no overflow there)
    assert overflow_problems("gates-dark", "en", [{"page": "limits", "size": [720, 480], "measured": styled}]) == []
    assert overflow_problems("night_city", "pseudo", [{"page": "limits", "size": [720, 480], "measured": dict(
        styled, styled=[], bars=[{"at": "div.nm-meter", "widths": [96, 120]}])}]) == []
    # #99's data cut (critic 17): a session's title cut in its table's cell passes in any look, size and language while its
    # text is no catalog string and the cell's title (the row's tooltip) holds it whole; no aria-label is asked for
    data = {"designed": "data-cell", "role": None, "full": "Investigate the flaky integration tests",
            "title": "Investigate the flaky integration tests · Opus 5.5, Sonnet 5.5 · subagents $0.53", "named": False,
            "catalog": False, "lang": None}
    cell = {"kind": "wide", "at": "div.nm-card-in>div.nm-table-wrap>table.nm-table.nm-fixed>tbody>tr>td.nm-trunc", "sw": 315,
            "cw": 261, "text": "Investigate the flaky integration tests", "cut": data}

    def judge_data(look: str = "gates-dark", lang: str = "fr", size: list[int] | None = None, **changes: Any) -> list[str]:
        measured = {"over": [dict(cell, cut=dict(data, **changes))], "styled": [], "bars": []}
        return overflow_problems(look, lang, [{"page": "cost", "size": size or [1200, 780], "measured": measured}])

    assert judge_data() == [] and judge_data(lang="pseudo", size=[720, 480]) == [] and judge_data(look="nostromo") == []
    assert one(judge_data(catalog=True), "catalog string")
    assert one(judge_data(title="Investigate the flaky"), "title") and one(judge_data(title=None), "title")
    assert one(judge_data(designed=None), "not in DESIGNED_CUTS")
    # English has only its record: Nostromo's title at 720 x 480 (why data), nothing in Gates
    english_cell = [{"page": "cost", "size": [720, 480], "measured": {"over": [cell], "styled": [], "bars": []}}]
    assert overflow_problems("nostromo", "en", english_cell) == [] and overflow_problems("gates-dark", "en", english_cell)


def chart_problems(results: list[dict[str, Any]]) -> list[str]:
    """Each chart text chartText() found in ``results`` (each page at each size; #99's decision 1): past its chart or its
    card's content box, or over another text of its chart, by more than CHART_TOLERANCE (its advance box across, its ink up
    and down). A problem in every language, English's too: English at 12245c9 drew none in headless Chromium in any look,
    page, size and scenario.
    A result that did not read the charts is one too."""
    problems = []
    for result in results:
        where = f"{result['page']} {'%dx%d' % tuple(result['size'])}"
        if result.get("charts") is None:
            problems.append(f"{where}: the chart text was not read")
            continue
        for c in result["charts"]:
            what = "over chart text" if c["kind"] == "overlap" else f"past its {c['kind']}"
            problems.append(f"{where}: chart text {what} by {c['by']} px: {c['card']} {c['chart']} {c['text']!r}")
    return problems


def test_the_chart_text_judge_takes_every_text_chart_text_finds() -> None:
    """chart_problems, without a window (#99's decision 1): a page whose chartText() found nothing passes in any language;
    a text past its svg or its card, or two texts over each other, fail once each; a page that did not read its charts fails.
    chartText() itself is page_checks.js's (its tolerance CHART_TOLERANCE, test_the_designed_cuts_are_page_checks_own)."""
    clear = {"page": "history", "size": [720, 480], "charts": []}
    assert chart_problems([clear]) == []
    out = {"chart": "mon-calendar", "card": "calendar", "text": "LUN.", "kind": "svg", "by": 4.8}
    over = {"chart": "mon-linechart", "card": "limit-weekly", "text": "DIM. / LUN.", "kind": "overlap", "by": [3.6, 11]}
    found = chart_problems([dict(clear, charts=[out, dict(out, kind="card")]), dict(clear, page="limits", charts=[over])])
    assert len(found) == 3 and "past its svg by 4.8 px" in found[0] and "past its card" in found[1] and "over chart text" in found[2]
    assert chart_problems([{"page": "cost", "size": [1200, 780]}]) == ["cost 1200x780: the chart text was not read"]
    checks = PAGE_CHECKS.read_text(encoding="utf-8")
    assert "chartText(CHART_TOLERANCE)" in _PAGE_PROBE
    # its boxes, decision 1's: the advance box across, the ink up and down (Limits' forecast label has its glyph cells 1 px
    # above its svg in English, its ink 2 px inside its card)
    judge = checks[checks.index("function chartText("):checks.index("function chartLabels(")]
    assert "getComputedTextLength()" in judge
    assert "y - m.actualBoundingBoxAscent" in judge and "y + m.actualBoundingBoxDescent" in judge


def test_the_overflow_judge_holds_each_chip_to_its_frame_and_its_card() -> None:
    """#98's review (finding F2), in the real web view too since its second review: a chip's words' ink at least 1 px clear of
    a framed chip's top and bottom (an accented capital on Night City's 14 px chips), inside an unframed one's box; its frame
    inside its card while its words stay in; outside English a chip's own word on one line. English is judged the same way
    (its views pass the stand-in's chip check), but a chip's word may wrap there."""
    chip = {"at": "limit-session b", "text": "[ÜÑDÉR PÁÇÉ]", "top": 1.5, "bottom": 1.5, "h": 18, "framed": True, "chip": False,
            "lines": 1, "out": 0, "wordsOut": 0}

    def judge(lang: str = "pseudo", **changes: Any) -> list[str]:
        measured = {"over": [], "styled": [], "bars": []}
        # Nostromo frames its chips, and English's record names nothing of its Overview in the default window (in Night City
        # it names the heading, which an English view must then measure)
        return overflow_problems("nostromo", lang, [{"page": "overview", "size": [1200, 780], "measured": measured,
                                                     "chips": [dict(chip, **changes)]}])

    assert judge() == [] and judge(lang="en") == [] and judge(top=1, bottom=1) == []
    assert len(judge(top=-0.5)) == 1 and "ink" in judge(top=-0.5)[0] and len(judge(bottom=0.9)) == 1
    assert judge(framed=False, top=0, bottom=0) == [] and len(judge(framed=False, top=-0.5)) == 1
    assert len(judge(out=3, wordsOut=0)) == 1 and "out of its card" in judge(out=3, wordsOut=0)[0]
    assert judge(out=3, wordsOut=3) == []                              # words that leave are measure()'s, which the record judges
    assert len(judge(chip=True, lines=2)) == 1 and judge(chip=True, lines=2, lang="en") == [] and judge(lines=2) == []
    assert judge(lang="en", top=-0.5)                                   # English's chips too
    results = [{"page": "overview", "size": [1200, 780], "measured": {"over": [], "styled": [], "bars": []}}]
    assert overflow_problems("night_city", "pseudo", results) == []    # a result without chips (the stand-in's dry runs)


def test_the_overflow_record_names_englishs_own_and_no_other_language_has_any() -> None:
    """OVERFLOW_RECORD names each of English's overflows with its look, page, size, element and width, by what it is, and the
    owner's decision that keeps it (owner), as Chris made them on #98 (owner question 3 on 2026-11-26, then all of them looked
    at one by one on 2026-11-27): Night City's heading (its slanted cursor, 3 px past the heading's box, nothing cut; both
    pages, every size) "decided, kept (Chris 2026-11-26)". #118 (approved 2026-11-27) moved every Overview card subtitle
    English cut with the theme's ellipsis under its title and took their 13 entries out (Edgerun's surfaces meta in the
    default window, the others at 1060 x 640, two of them by less than a px), and #117 gave Nostromo's limit facts their room
    and took the six entries of their cut at 1060 x 640 out (its warning and critical scenarios): of the Overview, Night
    City's heading alone. Since #99 the statistics pages' (plan 99's section 5): Night City's heading on
    Cost & value (4 px), Efficiency and History (3 px), the same decision; and Nostromo's top sessions title cut at 720 x 480
    (why data: a name the report gave, owner the designed data-cell cut, whole in the cell's title). Since #100 Settings' and
    About's: Night City's heading on each (3 px), the same decision, and nothing else. The judge passes a known one in English, fails it 2 px further, fails
    it in another language, fails anything it does not name, and judges a cut under a px (measure()'s by) by how far it runs
    past."""
    record = json.loads(OVERFLOW_RECORD.read_text(encoding="utf-8"))
    owners = {"heading": "decided, kept (Chris 2026-11-26)",
              "data": "designed: a name the report gave, cut where its table has no room, whole in the cell's title (#99's data-cell)"}
    assert {k["why"] for k in record["known"]} == set(owners)
    assert [sum(k["why"] == why for k in record["known"]) for why in ("heading", "ellipsis", "find", "data")] == [7, 0, 0, 1]
    # #118 took out the two cuts under a px (both subtitles at 1060 x 640, 0.2 and 0.6 px) with the other eleven
    assert not any(k["by"] < 1 for k in record["known"])
    assert "#117" in record["_about"] and "#118" in record["_about"] and "awaiting" not in record["_about"]
    assert "#118 (2026-12) moved an Overview card subtitle that does not fit beside its title under it" in record["_about"]
    assert "#117 (2026-12) gave Nostromo's limit facts the room they need" in record["_about"]
    assert [(k["looks"], k["page"], k["sizes"], k["by"]) for k in record["known"] if k["why"] == "heading"] == [
        (["night_city", "edgerun"], page, ["1200x780", "1060x640", "720x480"], by)
        for page, by in (("limits", 3), ("overview", 3), ("cost", 4), ("efficiency", 3), ("history", 3), ("settings", 3), ("about", 3))]
    # nothing of the Overview but Night City's heading (#118: the subtitles moved; #117: the limit facts make room)
    assert [k for k in record["known"] if k["page"] == "overview" and k["why"] != "heading"] == []
    data = [k for k in record["known"] if k["why"] == "data"]
    assert [(k["looks"], k["page"], k["sizes"], k["by"]) for k in data] == [(["nostromo"], "cost", ["720x480"], 54)]
    assert data[0]["at"].endswith("td.nm-trunc") and "normal" in data[0]["states"] and "reports-failed" not in data[0]["states"]
    for k in record["known"]:
        assert set(k) == {"why", "owner", "looks", "states", "page", "sizes", "kind", "at", "by"}, k
        assert k["owner"] == owners[k["why"]], k
        assert set(k["looks"]) <= set(LOOKS_98) and k["page"] in ("overview", "limits", "cost", "efficiency", "history", "settings", "about") and k["by"] > 0, k
        assert k["why"] != "heading" or (k["at"].endswith("h1.nm-h1") and set(k["looks"]) <= {"night_city", "edgerun"}
                                         and k["by"] <= 4), k
        assert k["why"] != "data" or k["page"] == "cost", k
        assert not k["at"].endswith("span.nm-meta-t"), k                  # #118: no card subtitle is cut in English
        assert ">div.nm-facts>" not in k["at"], k                         # #117: nor a limit card's facts
    heading = next(k for k in record["known"] if k["why"] == "heading")
    item = {"kind": heading["kind"], "at": heading["at"], "sw": 100 + heading["by"], "cw": 100}
    result = {"page": heading["page"], "size": [int(x) for x in heading["sizes"][0].split("x")], "measured": {"over": [item]}}
    look = heading["looks"][0]
    assert overflow_problems(look, "en", [result]) == []
    assert overflow_problems(look, "pseudo", [result])
    assert overflow_problems(look, "en", [dict(result, measured={"over": [dict(item, sw=item["sw"] + 2)]})])
    assert overflow_problems(look, "en", [dict(result, measured={"over": [dict(item, at="span.nm-other")]})])
    # a cut under a px (#98's second review): its scroll widths equal, its by (to 0.1 px) says how far it runs past
    fine = dict(item, sw=100, cw=100, by=heading["by"] + 0.6)
    assert overflow_problems(look, "en", [dict(result, measured={"over": [fine]})]) == []
    assert overflow_problems(look, "en", [dict(result, measured={"over": [dict(fine, by=heading["by"] + 1.2)]})])


def test_the_overflow_judge_asks_for_each_known_overflow_in_every_view_it_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#98's third review: in English each overflow OVERFLOW_RECORD names for a view (its look, the normal scenario, its page
    and size) must be measured there, or the record and the page have parted ways: a measure that stopped seeing a cut under
    a px (Night City's model-mix subtitle by 0.6 px at 1060 x 640) once failed nothing. A cut under a px is asked for at the
    record's device pixel ratio of 1 alone (measure()'s dpr), since at another display scaling it hangs on the glyph
    metrics; a whole-px one at any. An entry of another view (a scenario the test does not draw, another page or size) is
    not asked for, and another language has no record to measure. Since #118 the record names no cut under a px (both were
    Overview subtitles, which now move under their titles), so the judge's branch for one is held on a made-up record that
    names the 0.6 px cut beside Night City's heading, as the record did before #118."""
    assert "dpr: devicePixelRatio," in PAGE_CHECKS.read_text(encoding="utf-8")       # measure() says the ratio it read at

    def as_recorded(look: str, page: str, size: str) -> list[dict[str, Any]]:
        items = []
        for k in json.loads(OVERFLOW_RECORD.read_text(encoding="utf-8"))["known"]:
            if look in k["looks"] and k["page"] == page and size in k["sizes"] and (k["states"] == "*" or "normal" in k["states"]):
                item: dict[str, Any] = {"kind": k["kind"], "at": k["at"], "text": k["why"]}
                if k["kind"] == "wide" and k["by"] >= 1:
                    item.update(sw=100 + k["by"], cw=100)
                elif k["kind"] == "wide":                       # a cut under a px: equal scroll widths, its by
                    item.update(sw=100, cw=100, by=k["by"])
                else:
                    item["by"] = k["by"]
                items.append(item)
        return items

    def judge(look: str, items: list[dict[str, Any]], page: str = "overview", size: tuple[int, int] = (1060, 640),
              dpr: float = 1, lang: str = "en") -> list[str]:
        return overflow_problems(look, lang, [{"page": page, "size": list(size), "measured": {"over": items, "dpr": dpr}}])

    # the record: Night City's Overview at 1060 x 640 asks for its heading alone (#118 took its two subtitle cuts out)
    night = as_recorded("night_city", "overview", "1060x640")
    assert [i["text"] for i in night] == ["heading"] and judge("night_city", night) == [] and judge("night_city", night, dpr=1.25) == []
    heading = night[0]
    for dpr in (1, 1.25, 1.5):
        found = judge("night_city", [], dpr=dpr)
        assert len(found) == 1 and "known heading" in found[0], (dpr, found)
    assert judge("night_city", [], lang="pseudo") == []
    # other views: Night City's Limits asks for its heading alone; Nostromo's Overview asks for nothing (#118 took its three
    # subtitles out, #117 its facts' cut in the warning and critical scenarios), in no window
    limits = as_recorded("night_city", "limits", "1060x640")
    assert [i["at"] for i in limits] == [heading["at"]] and judge("night_city", limits, page="limits") == []
    assert as_recorded("nostromo", "overview", "1060x640") == [] and judge("nostromo", []) == [] and judge("nostromo", [], size=(1200, 780)) == []
    # a cut under a px, on a made-up record that names one beside the heading (as the record did before #118)
    record = json.loads(OVERFLOW_RECORD.read_text(encoding="utf-8"))
    fine_at = "section#models.nm-card[data-card=models]>div.nm-card-in>div.nm-card-t>span.nm-meta-t"
    made_up = dict(record, known=record["known"] + [{"why": "ellipsis", "owner": "a made-up cut under a px", "looks": ["night_city"],
                                                    "states": ["normal"], "page": "overview", "sizes": ["1060x640"], "kind": "wide",
                                                    "at": fine_at, "by": 0.6}])
    (tmp_path / "page_overflow_english.json").write_text(json.dumps(made_up), encoding="utf-8")
    monkeypatch.setitem(globals(), "OVERFLOW_RECORD", tmp_path / "page_overflow_english.json")
    night = as_recorded("night_city", "overview", "1060x640")
    assert sorted((i["text"], i.get("by", 1) < 1) for i in night) == [("ellipsis", True), ("heading", False)]
    assert judge("night_city", night) == [] and judge("night_city", night, dpr=1.25) == []
    fine = next(i for i in night if i.get("by", 1) < 1)
    found = judge("night_city", [i for i in night if i is not fine])
    assert len(found) == 1 and "not measured" in found[0] and fine["at"] in found[0] and "0.6 px" in found[0], found
    assert judge("night_city", [i for i in night if i is not fine], dpr=1.25) == []    # another display scaling
    # the same element measured as another kind is not the record's overflow: it is one of its own, and the record's is missing
    found = judge("night_city", [dict(i, kind="tall") if i is fine else i for i in night])
    assert len(found) == 2 and sum("not measured" in p for p in found) == 1, found
    assert judge("night_city", [i for i in night if i["text"] == "ellipsis"], dpr=1.25) != []


# #117 and #118: English's Overview as the code at c07f51d laid it out, before either ticket changed its rows, in headless
# Chromium: tests/browser/page_probe.js's layout step with --record-layout, run with --repo on a copy of that code (git
# archive). The stand-in's layout step holds the Overview to it in the default window and at 720 x 480, but what its
# LAYOUT_CHANGED names. Never re-recorded: held to the sha256 it was made with (the recorder's LF form).
OVERVIEW_LAYOUT_RECORD = Path(__file__).resolve().parent / "fixtures" / "overview_layout_english.json"
OVERVIEW_LAYOUT_SHA = "014e69c3f6e6b5c6e72d0d2375cf37ed40fec100e2a1b8dc0eefa7ca949f36a9"
OVERVIEW_LAYOUT_STATES = ["normal", "warning", "critical", "stale",                     # the stand-in's scenarios, then the
                          "status-offline", "link-lost", "reports-failed", "reports-stale"]   # states it answers itself
OVERVIEW_LAYOUT_SIZES = ["1200x780", "720x480"]
OVERVIEW_LAYOUT_CARDS = ["limit-session", "limit-weekly", "limit-scoped", "cost", "efficiency", "models", "surfaces", "burn"]
OVERVIEW_LAYOUT_PROBE = Path(__file__).resolve().parent / "browser" / "page_probe.js"


def test_the_overview_layout_record_is_as_its_recorder_made_it() -> None:
    """The Overview's layout record is never re-recorded or edited: byte for byte what the stand-in's layout step wrote on the
    code at c07f51d (in the recorder's LF form, whatever line ends the checkout gave it)."""
    data = OVERVIEW_LAYOUT_RECORD.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == OVERVIEW_LAYOUT_SHA, "the layout record is not the file its recorder made"


def test_the_overview_layout_record_is_englishs_from_c07f51d() -> None:
    """#117 and #118's record, made before either changed a line: English's Overview as c07f51d laid it out in the five looks,
    the stand-in's eight states (its four scenarios and four routed states) and two windows (80 views), the clocks held at
    NOW, a device pixel ratio of 1. Each view: #main's client and scroll heights, the grid's box and rows, and the Overview's
    eight cards, each with its box and the words of each element in it with words of its own, keyed by the element's path in
    the card with its place among its siblings, so no key is read twice (#117's critic, finding 4: two siblings sharing a
    key would keep one reading). It shows today's English: Edgerun's surfaces subtitle on its title's line in the default
    window, where Edgerun cuts it (#118). The stand-in reads it from the repo's fixtures, at the record's two windows, and
    --record-layout refuses a file that exists, before the step and again before writing (read from its source: pytest has
    no Playwright)."""
    def once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        assert len(keys) == len(set(keys)), f"a key read twice: {sorted(k for k in keys if keys.count(k) > 1)[:3]}"
        return dict(pairs)

    record = json.loads(OVERVIEW_LAYOUT_RECORD.read_text(encoding="utf-8"), object_pairs_hook=once)
    about = record["_about"]
    for words in ("c07f51d", "git archive", "#117", "#118", NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "device pixel ratio of 1",
                  "reduced motion", "Never re-recorded"):
        assert words in about, words
    assert set(record) == {"_about", "views"}
    assert sorted(record["views"]) == sorted(f"{look}|{state}|{size}" for look in LOOKS_98 for state in OVERVIEW_LAYOUT_STATES
                                             for size in OVERVIEW_LAYOUT_SIZES)
    step = re.compile(r"[a-z][a-z0-9]*(\.[a-z][\w-]*){0,2}:[1-9][0-9]*")
    for key, view in record["views"].items():
        assert set(view) == {"main", "grid", "rows", "cards"}, key
        assert len(view["main"]) == 2 and view["main"][0] <= view["main"][1], key
        assert len(view["grid"]) == 4 and view["rows"], key
        assert all(isinstance(n, (int, float)) for n in view["main"] + view["grid"] + view["rows"]), key
        assert list(view["cards"]) == OVERVIEW_LAYOUT_CARDS, key
        for name, card in view["cards"].items():
            assert set(card) == {"box", "words"} and card["words"], (key, name)
            left, top, right, bottom = card["box"]
            assert left < right and top < bottom, (key, name)
            for path, words in card["words"].items():
                assert all(step.fullmatch(part) for part in path.split(">")), (key, name, path)
                assert len(words) == 5 and words[0] < words[2] and words[1] < words[3], (key, name, path)
                assert isinstance(words[4], int) and words[4] >= 1, (key, name, path)
    # today's English: Edgerun's surfaces subtitle on its title's line in the default window, in every state
    for state in OVERVIEW_LAYOUT_STATES:
        words = record["views"][f"edgerun|{state}|{DEFAULT_SIZE}"]["cards"]["surfaces"]["words"]
        title = words["div.nm-card-in:1>div.nm-card-t:1>h2.nm-ttl:1"]
        meta = words["div.nm-card-in:1>div.nm-card-t:1>span.nm-meta-t:2"]
        assert abs(meta[1] - title[1]) < 2 and meta[0] > title[2], (state, title, meta)
    probe = OVERVIEW_LAYOUT_PROBE.read_text(encoding="utf-8")
    assert "const LAYOUT_FILE = path.join(REPO, 'tests', 'fixtures', 'overview_layout_english.json');" in probe
    assert "const LAYOUT_SIZES = [[1200, 780], [720, 480]];" in probe
    steps = re.search(r"^const STEPS = list\('steps', '([a-z,]+)'\);$", probe, re.M)
    assert steps and "layout" in steps.group(1).split(","), "the layout step is not one of the stand-in's default steps"
    refusal = "fs.existsSync(file)) { fail(`--record-layout: ${file} exists; it is never made again`); return; }"
    assert probe.count("  if (file && " + refusal) == 1, "no refusal before the step"
    assert probe.count("  if (" + refusal) == 1, "no refusal before writing"


def facts_problems(facts: list[dict[str, Any]] | None) -> list[str]:
    """#117: what is wrong with the Overview's limit cards at their widest, as factsStress() (page_checks.js) reads them: a
    fact's words or the chip's frame past the card by more than 0.5 px, a fact beside the figure less than 2 px from the
    figure's box (its critical highlight included; crossing it is negative), the chip's words out of its frame by more than
    0.5 px or on more than one line (its word keeps one line in every language: the facts make room for it), a card
    that cuts more than 1 px of its content off at the bottom, and (#117's review) the reset time on more than one line and
    facts that sit under the figure less than 2 px below its box. One problem each; none for no reading."""
    problems = []
    for card in facts or []:
        name = f"{card['card']} at {card['figure']}, {card['time']!r}, {card['chip']!r}"
        if card["past"] > 0.5:
            problems.append(f"{name}: its facts run {card['past']} px past the card")
        if card["gap"] is not None and card["gap"] < 2:
            problems.append(f"{name}: its facts sit {card['gap']} px from the figure")
        if card["out"] > 0.5:
            problems.append(f"{name}: the chip's words run {card['out']} px out of its frame")
        if card["lines"] > 1:
            problems.append(f"{name}: the chip's word takes {card['lines']} lines")
        if card["clip"] > 1:
            problems.append(f"{name}: the card cuts {card['clip']} px of its content off")
        if card["timeLines"] > 1:
            problems.append(f"{name}: the reset time takes {card['timeLines']} lines")
        if card["drop"] is not None and card["drop"] < 2:
            problems.append(f"{name}: its facts sit {card['drop']} px under the figure")
    return problems


def test_the_facts_judge_finds_what_it_should() -> None:
    """#117: facts_problems passes a limit card whose facts sit 2 px or more beside the figure or under it, inside the card,
    with the chip's word on one line in its frame (a look that hides the chip, night_city, reads no lines), and finds one
    problem for each of: facts past the card, facts that touch or cross the figure's box, the chip's words out of its frame
    or on two lines, a card that cuts its content off, and (#117's review) the reset time on two lines and facts under the
    figure less than 2 px below it (a look that hides the time, edgerun, reads no lines). The window tests read it: the
    overflow test on the Overview (overflow_problems) and the sweep (FACTS_SIZES)."""
    clean = {"card": "limit-weekly", "figure": "100%", "time": "MON 10:59 PM", "chip": "Ahead of pace", "under": False,
             "past": 0, "gap": 12, "out": 0, "lines": 1, "clip": 0, "h": 202.1, "timeLines": 1, "drop": None}
    assert facts_problems([clean]) == [] and facts_problems([dict(clean, under=True, gap=None, drop=6)]) == [] and facts_problems(None) == []
    assert facts_problems([dict(clean, lines=0)]) == [] and facts_problems([dict(clean, timeLines=0)]) == []
    assert facts_problems([dict(clean, past=0.5, gap=2, out=0.5, clip=1)]) == []             # the tolerances
    assert facts_problems([dict(clean, under=True, gap=None, drop=2)]) == []
    for change, words in (({"past": 0.6}, "past the card"), ({"gap": 1.9}, "1.9 px from the figure"),
                          ({"gap": -3.8}, "-3.8 px from the figure"), ({"out": 0.6}, "out of its frame"),
                          ({"lines": 2}, "takes 2 lines"), ({"clip": 2}, "cuts 2 px"),
                          ({"timeLines": 2}, "the reset time takes 2 lines"),
                          ({"under": True, "gap": None, "drop": 1.9}, "1.9 px under the figure"),
                          ({"under": True, "gap": None, "drop": -4}, "-4 px under the figure")):
        found = facts_problems([dict(clean, **change)])
        assert len(found) == 1 and words in found[0] and "MON 10:59 PM" in found[0], (change, found)
    measured = {"over": [], "styled": [], "bars": []}
    found = overflow_problems("nostromo", "en", [{"page": "overview", "size": [1060, 640], "measured": measured,
                                                  "facts": [dict(clean, gap=-3.8)]}])
    assert len(found) == 1 and found[0].startswith("overview 1060x640: limit-weekly") and "from the figure" in found[0]
    assert '"facts": steady(window, "factsStress()")' in _PAGE_PROBE and 'results[-1]["facts"] = steady(window, "factsStress()")' in _PAGE_PROBE
    assert FACTS_SIZES[0] == [1000, 640] and FACTS_SIZES[-1] == [1200, 640] and [1020, 640] in FACTS_SIZES and [1040, 640] in FACTS_SIZES


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_overview_and_limits_overflow_nothing_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                     look: str, lang: str) -> None:
    """#98: in the header, the nav and the page, nothing runs past its room on Overview and Limits, in the default window, at
    1060 x 640 (Gates' 232 px nav column) and at 720 x 480 (one column): no nowrap element, nav item or row cell wider than its
    box; nothing taller than a box that cannot grow; no words that leave their card, the bar or the nav, or sit on other
    words; the nav's blocks and the header's parts apart; a meter's two bars starting at the same x; and in every language
    each chip's words' ink clear of its 1 px frame and its frame inside its card (chips(), chip_problems: #98's review, finding
    F2, an accented capital on Night City's chips; read here since its second review, as WebView2's display scaling may
    place the ink otherwise than the stand-in's). An element cut with an ellipsis is cut however little its words run past
    its box. English has exactly its own known overflows (OVERFLOW_RECORD: none more than 1 px further, and since #98's
    third review each measured in every view it names, a cut under a px at a device pixel ratio of 1 alone). The
    pseudo-locale has none but the designed cuts
    (#98's owner question 1, as decided: a longer line wraps; since #118 an Overview card's meta that does not fit moves under
    its title, in English too, and since #117 Nostromo's limit card chip is no longer cut: a cut one fails), no ellipsis on a
    nav tab, the link's words, a sentence line or a figure, no nav tab over two lines, and no meter bar under BAR_FLOOR
    (overflow_problems). On the Overview, in every language (#117), each limit card at its widest (factsStress()) keeps its
    facts in the card and off the figure, its chip's word on one line (facts_problems). Measured in WebView2 by tests/browser/page_checks.js, which the headless stand-in (tests/browser/page_probe.js) runs too,
    with the page's clock and the dev server's held at NOW."""
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "overflow", OVERFLOW_SIZES, ["overview", "limits"])
    finally:
        server.stop()
        settings.close()
    assert len(results) == 2 * len(OVERFLOW_SIZES)
    assert all(result["measured"]["lang"] == lang for result in results)
    assert any(result["measured"]["meters"] for result in results if result["page"] == "limits")
    problems = overflow_problems(look, lang, results)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])
    assert all(result.get("facts") for result in results if result["page"] == "overview"), "the limit facts were not read"


# #117 (its critic, finding 1): the window widths the three-column Overview's limit facts are swept at, 1000 to 1200 px every
# 10 (1020 and 1040 among them: there a plain shrinking column let the reset time run over the figure), 640 px tall.
FACTS_SIZES = [[width, 640] for width in range(1000, 1201, 10)]


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_overview_limit_facts_make_room_at_every_width_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                                 look: str, lang: str) -> None:
    """#117: at every width of FACTS_SIZES each Overview limit card at its widest (factsStress(): critical, 100 %, the
    week's widest reset time at 22:59, the "ahead of pace" chip) keeps its facts inside the card, off the figure's box and
    its chip's word on one line in its frame (facts_problems), in WebView2 at the user's display scaling, whose scrollbar
    gutter and text widths may differ from the headless stand-in's (which sweeps the same widths). It prints #main's
    scrollbar gutter as WebView2 draws it (offsetWidth - clientWidth; headless Chromium's is 10 px: the critic's finding 6),
    which pytest's -s shows."""
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "facts", FACTS_SIZES, ["overview"])
    finally:
        server.stop()
        settings.close()
    assert len(results) == len(FACTS_SIZES) and all(result["facts"] for result in results), "the limit facts were not read"
    print(f"{look} in {lang}: #main's scrollbar gutter {sorted({result['gutter'] for result in results}, key=str)} px (headless: 10)")
    problems = [f"{'%dx%d' % tuple(result['size'])}: {why}" for result in results for why in facts_problems(result["facts"])]
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])


# #112 (stage a0): the windows the Overview's cost card is read at, as the stand-in's cost step reads them (COST_SIZES in
# tests/browser/page_probe.js, the sizes of tests/fixtures/cost_card_layout.json): every 10 px from 1010 to 1200 px wide and
# 1017 (the first two-column page), 640 px tall; then the default window, the narrow one and 1400 x 900. 1017 x 640 and
# 1060 x 640 must be reached at every display scaling.
COST_SIZES = [[width, 640] for width in sorted({1017, *range(1010, 1201, 10)})] + [[1200, 780], [720, 480], [1400, 900]]
COST_MUST_REACH = ("1017x640", "1060x640")
COST_RECORD = Path(__file__).resolve().parent / "fixtures" / "cost_card_layout.json"


def cost_as_found(look: str, results: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """#112, a0: the cost card's window reading (_PAGE_PROBE's "cost" mode) in English, judged and said. A size is judged
    only where its page is the size asked (the window less its 16 x 39 px frame, 1 px either way); elsewhere it is said to be
    out of reach at this display scaling, with the page's size, and 1017 x 640 and 1060 x 640 must be reached. Where judged,
    the card must be read as shown and with the widest figure, and nothing may run past its room: at the sizes English's
    overflow record names (OVERFLOW_SIZES) whatever overflow_problems finds on the Overview, at the others an item of
    measure() in the cost card (the record names English's known overflows at those three sizes only: an item outside the
    card is said, not judged). Returns (problems, lines to print), a line a size: the page and the window, #main's scrollbar
    gutter, the cost column, the tiles, the widest figure's need and room, the big figure beside the plan block's least
    width, and COST_WIDEST's figures drawn in a tile."""
    problems: list[str] = []
    lines: list[str] = []
    record_sizes = {"%dx%d" % tuple(size) for size in OVERFLOW_SIZES}
    width = lambda pair: round(pair[1] - pair[0], 1)
    for result in results:
        size = "%dx%d" % tuple(result["size"])
        asked = [result["size"][0] - 16, result["size"][1] - 39]
        page = f"page {result['vw']}x{result['vh']}, window {'%dx%d' % tuple(result['window'])}"
        if abs(result["vw"] - asked[0]) > 1 or abs(result["vh"] - asked[1]) > 1:
            lines.append(f"{size}: not reachable at this scaling ({page})")
            if size in COST_MUST_REACH:
                problems.append(f"{size}: not reached ({page}); it must be")
            continue
        shown, widest = result["shown"], result["widest"]
        if not shown or not widest:
            problems.append(f"{size}: the cost card was not read")
            continue
        if size in record_sizes:
            problems.extend(overflow_problems(look, "en", [result]))
            outside = []
        else:
            items = result["measured"]["over"]
            problems.extend(f"{size}: in the cost card: {item}" for item in items if "nm-cost" in item["at"])
            outside = [item["at"] for item in items if "nm-cost" not in item["at"]]
        hero = widest["hero"][2] if widest["hero"] else None
        lines.append(f"{size}: {page}, gutter {result['gutter']}: cost column {width(shown['costL'])}, tiles "
                     f"{' + '.join(str(width(tile['inner'])) for tile in shown['tiles'])}, gap {shown['colGap']}; widest "
                     f"{widest['tiles'][0]['figure']['text']!r} need {widest['need']} of {widest['room']}; big figure {hero} + 20 + "
                     f"plan {widest['planMin']} in {width(widest['costL'])}; in a tile {widest.get('widths')}"
                     + (f"; outside #112, not judged: {outside}" if outside else ""))
    return problems, lines


COST_JUDGE_CASES = Path(__file__).resolve().parent / "fixtures" / "cost_judge_cases.json"
COST_CLEAR = 2          # px: the big figure and the plan block (beside it or under it) keep at least this apart


def cost_problems(reading: dict[str, Any] | None, look: str) -> list[str]:
    """#112, stage b: what is wrong with a cost card reading outside English (costCard(), tests/browser/page_checks.js), by
    the rules the stand-in's judgeCost (tests/browser/page_probe.js) holds too, on the same cases
    (tests/fixtures/cost_judge_cases.json). One problem each; none for no reading:
    1. a tile's figure or label runs more than 0.5 px past its tile's content box, or is wider than its box (sw > cw + 1);
    2. the big figure, the multiple, the plan's lines, a tile or a tile's figure runs more than 0.5 px past the cost column;
    3. side by side, the two tiles' figures sit closer than the column gap less 1 px;
    4. the tiles are stacked though they fit side by side (need <= room - 0.5): under only when needed;
    5. (Nostromo) the plan block is under the big figure though the figure, its 20 px gap and the plan's least width fit
       the cost column (0.5 px to spare);
    6. the big figure and the plan block sit closer than COST_CLEAR: beside it, their texts (the multiple's and the lines');
       under it, their own boxes (heroBox, planBox: a text's box reaches past its element's where the line is lower than
       the font's, as the big figure's is, so under the figure their texts' boxes may meet though the block sits a row
       gap below);
    7. the card cuts its content (clip > 0), or the lowest tile figure is less than 4 px from the card's inner edge."""
    if not reading:
        return []
    r1 = lambda value: round(value, 1)
    problems: list[str] = []
    left, right = reading["costL"]
    for i, tile in enumerate(reading["tiles"]):
        for part in ("figure", "label"):
            words = tile.get(part)
            if not words or not words.get("rect"):
                continue
            past = r1(words["rect"][0] + words["rect"][2] - tile["inner"][1])
            if past > 0.5:
                problems.append(f"tile {i + 1}'s {part} runs {past} px past its tile")
            if words["sw"] > words["cw"] + 1:
                problems.append(f"tile {i + 1}'s {part} is wider than its box ({words['sw']} > {words['cw']})")
    boxes = [("the big figure", reading.get("hero")), ("the multiple", reading.get("multiple")), ("the plan's lines", reading.get("plan"))]
    for i, tile in enumerate(reading["tiles"]):
        boxes += [(f"tile {i + 1}", tile.get("box")), (f"tile {i + 1}'s figure", (tile.get("figure") or {}).get("rect"))]
    for what, rect in boxes:
        if rect:
            past = r1(max(rect[0] + rect[2] - right, left - rect[0]))
            if past > 0.5:
                problems.append(f"{what} runs {past} px past the cost column")
    first, second = (tile["figure"]["rect"] for tile in reading["tiles"])
    if not reading["stacked"] and first and second:
        gap = r1(second[0] - (first[0] + first[2]))
        if gap < reading["colGap"] - 1:
            problems.append(f"the tiles' figures sit {gap} px apart (their gap is {reading['colGap']})")
    if reading["stacked"] and r1(reading["need"]) <= r1(reading["room"] - 0.5):
        problems.append(f"the tiles are stacked though they fit side by side (need {reading['need']} of {reading['room']})")
    hero = reading.get("hero")
    if look == "nostromo" and reading.get("planUnder") and hero and reading.get("planMin") is not None:
        need = r1(hero[2] + 20 + reading["planMin"])
        if need <= r1(right - left - 0.5):
            problems.append(f"the plan block is under the figure though it fits beside it (need {need} of {r1(right - left)})")
    rects = [rect for rect in (reading.get("multiple"), reading.get("plan")) if rect]
    if reading.get("planUnder") and reading.get("heroBox") and reading.get("planBox"):
        apart = r1(reading["planBox"][1] - (reading["heroBox"][1] + reading["heroBox"][3]))
        if apart < COST_CLEAR:
            problems.append(f"the plan block sits {apart} px from the big figure")
    elif hero and rects:
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        dx = max(x0 - (hero[0] + hero[2]), hero[0] - x1)
        dy = max(y0 - (hero[1] + hero[3]), hero[1] - y1)
        apart = r1(max(dx, dy))
        if apart < COST_CLEAR:
            problems.append(f"the plan block sits {apart} px from the big figure")
    if reading.get("clip") is not None and reading["clip"] > 0:
        problems.append(f"the card cuts {reading['clip']} px of its content")
    if reading.get("bottom") is not None and reading["bottom"] < 4:
        problems.append(f"the lowest tile figure is {reading['bottom']} px from the card's edge")
    return problems


def cost_case(base: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    """A copy of a judge case's base reading with its changes set (each a dotted path, a number an array's index)."""
    reading = json.loads(json.dumps(base))
    for where, value in changes.items():
        keys = where.split(".")
        node = reading
        for key in keys[:-1]:
            node = node[int(key)] if isinstance(node, list) else node[key]
        if isinstance(node, list):
            node[int(keys[-1])] = value
        else:
            node[keys[-1]] = value
    return reading


def test_the_cost_judge_finds_what_it_should() -> None:
    """#112, stage b: cost_problems on the shared cases (tests/fixtures/cost_judge_cases.json, which the stand-in's
    judgeCost reads too): a clean reading has no problem; each rule pushed just past its tolerance has exactly its one
    problem, with its words; each held at its tolerance has none; and the two word cases (tiles stacked for a label word
    wider than its half, the plan block under for a word wider than the room beside the figure) pass."""
    cases = json.loads(COST_JUDGE_CASES.read_text(encoding="utf-8"))
    assert len(cases["cases"]) >= 20
    assert cost_problems(None, "nostromo") == []
    for case in cases["cases"]:
        got = cost_problems(cost_case(cases["base"], case["set"]), case["look"])
        assert len(got) == len(case["want"]), (case["name"], got)
        for problem, words in zip(got, case["want"]):
            assert words in problem, (case["name"], got)
    for rule in range(1, 8):
        assert any(case["name"].startswith(f"rule {rule}:") and case["want"] for case in cases["cases"]), rule
        assert any(case["name"].startswith(f"rule {rule}:") and not case["want"] for case in cases["cases"]), rule


def test_the_cost_card_reading_is_judged_as_found() -> None:
    """#112, a0: cost_as_found judges a size only where its page is the size asked (1 px either way), says the rest is out of
    reach but fails 1017 x 640 or 1060 x 640 out of reach, fails a card not read, an item of measure() in the cost card at
    any size and what overflow_problems finds at the overflow record's sizes, and says (not judges) an item outside the card
    elsewhere. The window reading reads the card as shown and with the widest figure, at the stand-in's sizes."""
    card = {"costL": [17, 311.8], "hero": [17, 81.6, 166.4, 52], "planMin": 70.4, "colGap": 14, "need": 225.2, "room": 294.8,
            "tiles": [{"inner": [17, 157.4], "figure": {"text": "$99.9K"}}, {"inner": [171.4, 311.8], "figure": {"text": "$99.9K"}}]}
    widest = dict(card, widths={"$99.9K": 105.6, "99,9\u00a0mil$": 158.4})

    def at(size: list[int], vw: int | None = None, over: list[dict[str, Any]] | None = None, read: bool = True) -> dict[str, Any]:
        return {"page": "overview", "size": size, "window": size, "vw": size[0] - 16 if vw is None else vw, "vh": size[1] - 39,
                "settled": True, "shown": card if read else None, "widest": widest, "gutter": 10,
                "measured": {"over": over or [], "styled": [], "bars": [], "dpr": 1}}

    clean = [at(size) for size in COST_SIZES]
    problems, lines = cost_as_found("nostromo", clean)
    assert problems == [] and len(lines) == len(COST_SIZES)
    assert lines[COST_SIZES.index([1200, 780])].startswith("1200x780: page 1184x741, window 1200x780, gutter 10: cost column 294.8, "
                                                           "tiles 140.4 + 140.4, gap 14; widest '$99.9K' need 225.2 of 294.8")
    far = [at(size, vw=size[0] - 18 if size == [1400, 900] else None) for size in COST_SIZES]
    problems, lines = cost_as_found("nostromo", far)
    assert problems == [] and "1400x900: not reachable at this scaling (page 1382x861" in lines[-1]
    problems, lines = cost_as_found("nostromo", [at([1200, 780], vw=1185)])         # 1 px off: judged
    assert problems == [] and lines[0].startswith("1200x780: page 1185x741, window 1200x780, gutter 10: cost column")
    for size in ([1017, 640], [1060, 640]):
        problems, _ = cost_as_found("nostromo", [at(size, vw=size[0] - 18)])
        assert len(problems) == 1 and "not reached" in problems[0], (size, problems)
    assert cost_as_found("nostromo", [at([1100, 640], read=False)])[0] == ["1100x640: the cost card was not read"]
    tile = {"kind": "wide", "at": "div.nm-big.m>div.nm-tile>div.nm-tiles>div.nm-cost-l>div.nm-cost>div.nm-card-in", "sw": 141, "cw": 140}
    heading = {"kind": "wide", "at": "div#screen.nm-screen>div.nm-content>div.nm-app>main#main.nm-main>div.nm-head>h1.nm-h1",
               "sw": 120, "cw": 117}
    problems, lines = cost_as_found("night_city", [at([1100, 640], over=[tile, heading])])
    assert len(problems) == 1 and problems[0].startswith("1100x640: in the cost card:") and "outside #112, not judged" in lines[0]
    assert cost_as_found("night_city", [at([1200, 780], over=[heading])])[0] == []         # English's known heading there
    problems, _ = cost_as_found("nostromo", [at([1200, 780], over=[heading])])
    assert len(problems) == 1 and "h1.nm-h1" in problems[0]
    assert 'elif MODE == "cost":' in _PAGE_PROBE and "\"costStress(['shown', 0])\"" in _PAGE_PROBE
    assert "\"costStress(['widest', 0])\"" in _PAGE_PROBE and '"measured": steady(window, "measure()")' in _PAGE_PROBE
    assert json.loads(COST_RECORD.read_text(encoding="utf-8"))["sizes"] == ["%dx%d" % tuple(size) for size in COST_SIZES]


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_cost_card_as_found_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, look: str) -> None:
    """#112, stage a0 (read before the owner's question Q1 is put): the Overview's cost card in English as WebView2 draws it at
    this machine's display scaling, at each of COST_SIZES, as shown and with the widest figure (costStress(),
    tests/browser/page_checks.js): every size the screen lets the page reach is read, 1017 x 640 and 1060 x 640 among them,
    and nothing runs past its room (cost_as_found). It prints, for Q1, each size's cost column, tiles, the widest figure's need
    and room, the big figure beside the plan block's least width, COST_WIDEST's figures drawn in a tile and #main's scrollbar
    gutter (pytest's -s shows them). The orchestrator runs it at 100, 125 and 150 % display scaling."""
    server, settings = held_server(tmp_path, monkeypatch, look, "en")
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "cost", COST_SIZES, ["overview"], timeout=900)
    finally:
        server.stop()
        settings.close()
    assert len(results) == len(COST_SIZES), f"{look}: {len(results)} of {len(COST_SIZES)} sizes read"
    problems, lines = cost_as_found(look, results)
    print("\n".join([f"{look} (the cost card as found, #112):"] + lines))
    assert not problems, f"{look}: " + "; ".join(problems[:20])


COST_READINGS = ("shown", "widest", "beside", "extra", "word")      # _PAGE_PROBE's cost mode outside English (stage b)

# The one overflow outside the cost card that this test finds and #112 did not make: in Gates the pseudo-locale's "Where the
# week went" title runs up to 5.7 px past its card at 1017 to 1030 x 640 in WebView2. Gates' titles never wrap, its grid's
# columns are minmax(0, 1fr) and #main's scrollbar gutter is stable, so the cost card takes none of that card's width; with
# a0's theme sheets the title runs past by the same px. No other window test visits these sizes. Noted on #108; ``by`` is
# the most it may run past.
COST_OVERVIEW_KNOWN = [{"looks": ("gates-dark", "gates-light"), "lang": "pseudo", "kind": "leaves-side",
                        "at": "section.nm-card[data-card=surfaces]>div.nm-card-in>div.nm-card-t>h2.nm-ttl",
                        "sizes": ("1017x640", "1020x640", "1030x640"), "by": 6}]


def cost_overview_known(look: str, lang: str, size: str, item: dict[str, Any]) -> bool:
    """Whether COST_OVERVIEW_KNOWN names ``item`` (an Overview overflow, as measure() reads it) in ``look`` and ``lang`` at
    ``size``, no further past its box than the entry's ``by``."""
    return any(look in k["looks"] and lang == k["lang"] and size in k["sizes"] and item["kind"] == k["kind"]
               and item["at"] == k["at"] and (item.get("by") or 0) <= k["by"] for k in COST_OVERVIEW_KNOWN)


def cost_room_problems(look: str, lang: str, results: list[dict[str, Any]]) -> list[str]:
    """#112, stage b: the cost mode's readings outside English, judged. A size is judged only where its page is the size asked
    (1 px either way), and 1017 x 640 and 1060 x 640 must be reached (as cost_as_found); where judged, each of COST_READINGS
    by cost_problems, the Overview by overflow_problems (less what COST_OVERVIEW_KNOWN names), and at 1017 x 640 the extra
    reading (a figure longer than any real one) must stack."""
    problems: list[str] = []
    for result in results:
        size = "%dx%d" % tuple(result["size"])
        asked = [result["size"][0] - 16, result["size"][1] - 39]
        if abs(result["vw"] - asked[0]) > 1 or abs(result["vh"] - asked[1]) > 1:
            if size in COST_MUST_REACH:
                problems.append(f"{size}: not reached (page {result['vw']}x{result['vh']}); it must be")
            continue
        for name in COST_READINGS:
            if not result.get(name):
                problems.append(f"{size}: the {name} reading was not made")
                continue
            problems.extend(f"{size} {name}: {why}" for why in cost_problems(result[name], look))
        over = [item for item in result["measured"]["over"] if not cost_overview_known(look, lang, size, item)]
        problems.extend(overflow_problems(look, lang, [dict(result, measured=dict(result["measured"], over=over))]))
        if size == "1017x640" and result.get("extra") and not result["extra"]["stacked"]:
            problems.append(f"{size}: the extra reading does not stack")
    return problems


def test_the_cost_probe_reads_every_size() -> None:
    """#112, stage b: COST_SIZES holds the narrowest two-column window, 1060 x 640, the default window, the narrow one and
    1400 x 900; _PAGE_PROBE's cost mode makes every reading cost_room_problems judges (the extra one with page_checks.js's
    COST_EXTRA, which is 2); and cost_room_problems fails a reading not made, a problem cost_problems finds, and an extra
    reading at 1017 x 640 that does not stack; and COST_OVERVIEW_KNOWN lets its one overflow pass only in its looks, language
    and sizes, and no further than its ``by``."""
    for size in ([1017, 640], [1060, 640], [1200, 780], [720, 480], [1400, 900]):
        assert size in COST_SIZES, size
    for expression in ("costStress(['shown', 0])", "costStress(['widest', 0])", "costStress(['beside', 0])",
                       "costStress(['widest', COST_EXTRA])", "costStress(['word', 0])"):
        assert f'"{expression}"' in _PAGE_PROBE, expression
    checks = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    assert re.search(r"^var COST_EXTRA = 2;$", checks, re.M)
    base = json.loads(COST_JUDGE_CASES.read_text(encoding="utf-8"))["base"]

    def at(size: list[int], **readings: Any) -> dict[str, Any]:
        out = {"page": "overview", "size": size, "window": size, "vw": size[0] - 16, "vh": size[1] - 39, "settled": True,
               "gutter": 10, "measured": {"over": [], "styled": [], "bars": [], "dpr": 1}}
        out.update({name: readings.get(name, base) for name in COST_READINGS})
        return out

    stacked = dict(base, stacked=True, need=330)
    assert cost_room_problems("nostromo", "fr", [at([1017, 640], extra=stacked), at([1200, 780])]) == []
    assert cost_room_problems("nostromo", "fr", [at([1017, 640])]) == ["1017x640: the extra reading does not stack"]
    assert cost_room_problems("nostromo", "fr", [at([1200, 780], word=None)]) == ["1200x780: the word reading was not made"]
    problems = cost_room_problems("nostromo", "fr", [at([1200, 780], beside=dict(base, clip=2))])
    assert problems == ["1200x780 beside: the card cuts 2 px of its content"]
    known = COST_OVERVIEW_KNOWN[0]
    title = {"at": known["at"], "kind": known["kind"], "by": 5.7, "box": "card", "text": "[Whéré thé wéék wéñt]"}

    def over(size: list[int], item: dict[str, Any]) -> dict[str, Any]:
        out = at(size, extra=stacked)
        out["measured"] = dict(out["measured"], over=[item])
        return out

    assert cost_room_problems("gates-dark", "pseudo", [over([1017, 640], title), over([1030, 640], title)]) == []
    for look, lang, size, item in (("gates-dark", "fr", [1017, 640], title), ("nostromo", "pseudo", [1017, 640], title),
                                   ("gates-light", "pseudo", [1040, 640], title),
                                   ("gates-light", "pseudo", [1020, 640], dict(title, by=6.5))):
        assert len(cost_room_problems(look, lang, [over(size, item)])) == 1, (look, lang, size, item)


@ui_only
@pytest.mark.parametrize("lang", [lang for lang in PAGE_LANGS if lang != "en"])
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_cost_figures_have_room_at_every_width_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                        look: str, lang: str) -> None:
    """#112, stage b: outside English the Overview's cost card gives a cost figure the room it needs (the tiles stack where
    two do not fit side by side, Nostromo's plan block moves under the big figure where it does not fit beside it), in
    WebView2 at this machine's display scaling, at each of COST_SIZES the screen lets the page reach (1017 x 640 and
    1060 x 640 must be): as shown, with the widest figure, beside a small one, with COST_EXTRA more digits and with a
    made-up word, every reading by cost_problems' rules, the Overview by overflow_problems, and at 1017 x 640 the extra
    reading stacks (cost_room_problems). It prints #main's scrollbar gutter (pytest's -s shows it). English is not a case:
    its rules did not change (a0's reading and the English window tests hold it)."""
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "cost", COST_SIZES, ["overview"], timeout=1200)
    finally:
        server.stop()
        settings.close()
    assert len(results) == len(COST_SIZES), f"{look} in {lang}: {len(results)} of {len(COST_SIZES)} sizes read"
    assert all(result["measured"]["lang"] == lang for result in results if result.get("measured"))
    print(f"{look} in {lang}: #main's scrollbar gutter {sorted({result['gutter'] for result in results}, key=str)} px (headless: 10)")
    problems = cost_room_problems(look, lang, results)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])


def caps_problems(look: str, results: list[dict[str, Any]]) -> list[str]:
    """What the page shows in ``look`` (English) that is not today's English: the regions of Overview and Limits that do not
    hang on the clock's zone (the header, the sidebar, the page heading) against the page-words record's live view; each
    element that has its capitals from CSS since #98 shown in capitals over natural-case text in Nostromo, Night City and
    Edgerun, as stored in Gates; #97's update texts as update_lines_english.json says each look showed them."""
    record = json.loads(PAGE_WORDS_RECORD.read_text(encoding="utf-8"))
    strings = record["strings"]
    lines = json.loads(UPDATE_LINES_RECORD.read_text(encoding="utf-8"))["lines"]
    caps = look in CAPS_LOOKS
    problems: list[str] = []

    def flat(text: str) -> str:                 # innerText breaks lines between blocks, textContent does not
        return re.sub(r"\s+", "", text)

    for result in results:
        page = result["page"]
        if page in ("overview", "limits"):
            if not result["settled"]:
                problems.append(f"{page}: the page did not settle")
            want = record["views"][f"live|{look}|{page}"]
            for name, refs in want.items():
                if not name.startswith(("chrome:", "top:")):
                    continue
                got = (result["regions"] or {}).get(name)
                text, attrs = strings[refs[0]], strings[refs[1]]
                if got is None:
                    problems.append(f"{page}: no region {name}")
                elif got["text"] != text or json.dumps(got["attrs"], ensure_ascii=False, separators=(",", ":")) != attrs:
                    problems.append(f"{page}: {name} shows {got['text']!r} {got['attrs']}, the record {text!r} {attrs}")
            for item in (i for found in result["caps"] or [] for i in found if not i["hidden"]):
                shown, stored = flat(item["shown"]), flat(item["stored"])
                wrong = (item["tt"] != "uppercase" or shown != stored.upper()) if caps else (item["tt"] != "none" or shown != stored)
                if wrong:
                    problems.append(f"{page}: {item['sel']} shows {item['shown']!r} ({item['tt']}), stores {item['stored']!r}")
            continue
        update = (result["update"] or {}).get("banner" if page == "banner" else "settings") or {}
        said = [(f"button {i + 1}", button, None, caps) for i, button in enumerate(update.get("buttons", []))]
        if page == "settings":
            said += [("row title", update.get("title"), "Check for updates", caps),
                     ("row help", update.get("help"), "Look for a newer release once in a while.", False)]
        else:
            said += [("heading", update.get("title"), None, caps),
                     ("sentence", update.get("sentence"), "Update now installs it and restarts the monitor.", look == "nostromo")]
        if not update.get("buttons"):
            problems.append(f"{page}: no update buttons")
        for name, item, want, upper in said:
            if item is None:
                problems.append(f"{page}: no {name}")
                continue
            stored = item["stored"].strip()
            if want is not None and stored != want:
                problems.append(f"{page}: the {name} stores {stored!r} (want {want!r})")
            if caps and stored == stored.upper():
                problems.append(f"{page}: the {name} is stored in capitals ({stored!r})")
            shown = stored.upper() if upper else stored
            if item["shown"].strip() != shown:
                problems.append(f"{page}: the {name} shows {item['shown']!r} (want {shown!r})")
        got_lines = result["lines"] or []
        if len(got_lines) != len(lines):
            problems.append(f"{page}: {len(got_lines)} of {len(lines)} update lines read")
        for line, got in zip(lines, got_lines):
            want = line["today"].upper() if caps else line["gates"]
            if got["stored"] != line["gates"] or got["shown"].strip() != want:
                problems.append(f"{page}: {line['said']} shows {got['shown']!r}, stores {got['stored']!r} "
                                f"(want shown {want!r}, stored {line['gates']!r})")
    return problems


def test_the_capitals_judge_holds_the_record_the_css_and_97s_lines() -> None:
    """caps_problems, without a window: today's English passes in a look that sets capitals and in Gates; a region that is not
    the record's, an element without its capitals, an update line stored in capitals and a button shown in natural case
    fail, each once."""
    record = json.loads(PAGE_WORDS_RECORD.read_text(encoding="utf-8"))
    strings = record["strings"]
    lines = json.loads(UPDATE_LINES_RECORD.read_text(encoding="utf-8"))["lines"]

    def results(look: str) -> list[dict[str, Any]]:
        upper = look in CAPS_LOOKS
        out: list[dict[str, Any]] = []
        for page in ("overview", "limits"):
            regions = {name: {"text": strings[r[0]], "attrs": json.loads(strings[r[1]])}
                       for name, r in record["views"][f"live|{look}|{page}"].items() if name.startswith(("chrome:", "top:"))}
            caps = [[{"sel": ".nm-h1", "shown": "OVERVIEW" if upper else "Overview", "stored": "Overview",
                      "tt": "uppercase" if upper else "none", "hidden": False}]]
            out.append({"page": page, "settled": True, "regions": regions, "caps": caps})

        def shown(text: str, in_capitals: bool) -> dict[str, str]:
            return {"stored": text, "shown": text.upper() if in_capitals else text}

        out.append({"page": "settings", "update": {"settings": {
            "buttons": [shown("Install update", upper)], "title": shown("Check for updates", upper),
            "help": shown("Look for a newer release once in a while.", False)}},
            "lines": [{"stored": line["gates"], "shown": line["today"].upper() if upper else line["gates"]} for line in lines]})
        out.append({"page": "banner", "update": {"banner": {
            "buttons": [shown("Update now", upper)], "title": shown("Claude Usage Monitor v9.9.9 is available", upper),
            "sentence": shown("Update now installs it and restarts the monitor.", look == "nostromo")}},
            "lines": [{"stored": line["gates"], "shown": line["today"].upper() if upper else line["gates"]} for line in lines]})
        return out

    for look in LOOKS_98:
        assert caps_problems(look, results(look)) == [], look
    broken = results("nostromo")
    broken[0]["regions"]["chrome:refresh"]["text"] = "Refresh"
    broken[1]["caps"][0][0]["tt"] = "none"
    broken[2]["lines"][1]["stored"] = broken[2]["lines"][1]["stored"].upper()
    broken[3]["update"]["banner"]["buttons"][0]["shown"] = "Update now"
    found = caps_problems("nostromo", broken)
    assert len(found) == 4, found


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_css_capitals_read_as_todays_english_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    look: str) -> None:
    """#98 moved words the page stored in capitals into the catalog in natural case, the capitals now from each look's
    stylesheet; #97 did the same for the update texts and left this check to #98. In WebView2 (the static cascade check,
    tests/css_case.js, runs no browser), in English: the header, the sidebar and the
    page heading of Overview and Limits equal the page-words record's live view, region by region (text as drawn and the
    attributes people read; the clocks held at NOW, so the data age is the record's); every element of CSS_CAPS shows
    capitals over natural-case text in Nostromo, Night City and Edgerun, and what it stores in Gates; Settings' update row
    and buttons and the update banner show what they did before #97, and each of update_lines_english.json's 28 lines, as
    the catalog words it and written into Settings' line and the banner's, is stored as that record's natural English and
    shows its "today" (Nostromo, Night City, Edgerun) or that English (Gates). The normal scenario only: the elements other
    states alone draw (the banners' headings, the verdicts and velocities it does not show) are read in a browser by the
    headless stand-in's caps step (tests/browser/page_probe.js), and by the static cascade check."""
    server, settings = held_server(tmp_path, monkeypatch, look, "en", update_demo="ok")
    server.start()
    try:
        catalog = i18n.load_catalog("en")
        lines = [i18n.fill(str(catalog.text(line["key"])), line["values"])          # as the page words each one
                 for line in json.loads(UPDATE_LINES_RECORD.read_text(encoding="utf-8"))["lines"]]
        results = run_page_probe(server, tmp_path, "caps", [[1200, 780]], ["overview", "limits"], lines)
    finally:
        server.stop()
        settings.close()
    assert [result["page"] for result in results] == ["overview", "limits", "settings", "banner"]
    problems = caps_problems(look, results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


def run_caps_problems(look: str, results: list[dict[str, Any]]) -> list[str]:
    """What a running update shows in ``look`` (English) that is not Settings' own look of it (#114): on Settings and in the
    update banner on Overview, the block shows; its three chips and its status line are in capitals over natural-case text in
    nostromo, night_city and edgerun and as stored in gates, its sizes as stored everywhere (#58's owner question 3); and the
    banner's block reads as Settings' does, shown and stored."""
    caps = look in CAPS_LOOKS
    problems: list[str] = []
    runs: dict[str, Any] = {}
    for result in results:
        page = result["page"]
        run = ((result.get("update") or {}).get("settings" if page == "settings" else "banner") or {}).get("run")
        if not result.get("shown") or not run:
            problems.append(f"{page}: the run does not show")
            continue
        runs[page] = run
        if len(run["chips"]) != 3:
            problems.append(f"{page}: {len(run['chips'])} steps")
        parts = [(f"step {i + 1}", chip, caps) for i, chip in enumerate(run["chips"])] + [("line", run["line"], caps),
                                                                                          ("sizes", run["size"], False)]
        for name, item, upper in parts:
            if item is None:
                problems.append(f"{page}: no {name}")
                continue
            shown, stored = item["shown"].strip(), item["stored"].strip()
            if stored == stored.upper() or shown != (stored.upper() if upper else stored):
                problems.append(f"{page}: the run's {name} shows {shown!r}, stores {stored!r}")
    if set(runs) == {"settings", "overview"} and runs["settings"] != runs["overview"]:
        problems.append(f"the banner's run reads {runs['overview']}, Settings' {runs['settings']}")
    return problems


def test_the_run_caps_judge_finds_what_it_should() -> None:
    """run_caps_problems passes Settings' run and the banner's as each look shows them, and finds a step not in capitals, a
    line stored in capitals, sizes set in capitals, a banner whose run reads otherwise than Settings' and a run that does not
    show."""
    def results(look: str) -> list[dict[str, Any]]:
        upper = look in CAPS_LOOKS

        def shown(text: str, in_capitals: bool) -> dict[str, str]:
            return {"stored": text, "shown": text.upper() if in_capitals else text}

        run = {"chips": [shown(word, upper) for word in ("Download", "Check", "Restart")], "size": shown("4.2 of 21.0 MB", False),
               "line": shown("Downloading version 9.9.9.", upper)}
        return [{"page": "settings", "shown": True, "update": {"settings": {"run": json.loads(json.dumps(run))}}},
                {"page": "overview", "shown": True, "update": {"banner": {"run": json.loads(json.dumps(run))}}}]

    for look in LOOKS_98:
        assert run_caps_problems(look, results(look)) == [], look
    broken = results("nostromo")
    broken[0]["update"]["settings"]["run"]["chips"][0]["shown"] = "Download"
    broken[0]["update"]["settings"]["run"]["line"]["stored"] = "DOWNLOADING VERSION 9.9.9."
    broken[1]["update"]["banner"]["run"]["size"]["shown"] = "4.2 OF 21.0 MB"
    assert len(run_caps_problems("nostromo", broken)) == 4                  # three parts, and the two runs differ
    gone = results("gates-dark")
    gone[1]["shown"] = False
    assert run_caps_problems("gates-dark", gone) == ["overview: the run does not show"]


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_a_running_update_reads_as_settings_in_the_banner_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                               look: str) -> None:
    """#114, in WebView2 (the static cascade check runs no browser), in English: with
    a run going (the dev server's update demo, its record held at 4.2 of 21.0 MB of 9.9.9 on a clock that stands still, so it
    never stalls), Settings' block and the update banner's on Overview show the same steps, sizes and status line, each in
    the look's case (run_caps_problems). A view of its own: test_css_capitals_read_as_todays_english_in_the_real_web_view
    keeps its banner without a run, since with one the line it writes into hides under the block."""
    demo = devserver.UpdateDemo("ok", clock=lambda: 1000.0, spawn=lambda run: None)
    demo.progress.begin(devserver.DEMO_VERSION)
    demo.progress.received(4404020, devserver.DEMO_BYTES)
    server, settings = held_server(tmp_path, monkeypatch, look, "en", update_demo=demo)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "run", [[1200, 780]], ["settings", "overview"])
    finally:
        server.stop()
        settings.close()
    assert [result["page"] for result in results] == ["settings", "overview"]
    problems = run_caps_problems(look, results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


# ── #99: Cost & value, Efficiency and History in the real web view ──────────────────────────────

# The statistics pages' English as the code at 12245c9 drew it (made on the small DOM, every card, every look).
STATS_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_words_english_stats.json"
STATS_PAGES = ["cost", "efficiency", "history"]
# The regions of each statistics page's live view that hang on the time zone: WebView2 keeps the machine's zone, and the
# records were made in UTC. Measured by the stand-in (tests/browser/page_probe.js's record step, the page's clock held at
# NOW, in UTC every region equal to the record): with --zone America/Toronto these four read otherwise (the value card's
# cycle, the windows table's titles, Efficiency's range and its pipeline's times), with --zone Asia/Tokyo two of them; every
# other region read the same in both. The real-web-view test compares every region but these.
STATS_ZONE_BOUND = {"cost": ["card:value", "card:windows"], "efficiency": ["card:toolbar", "card:pipeline"], "history": []}


PAGE_WORDS_INPUTS = Path(__file__).resolve().parent / "fixtures" / "page_words_inputs.json"


def stats_server(folder: Path, monkeypatch: pytest.MonkeyPatch, look: str) -> tuple[ApiServer, Settings]:
    """held_server in English, its statistics reports answered from the records' inputs (tests/fixtures/
    page_words_inputs.json: the dev server's answers at NOW, frozen with #98's record, sixty days of history), as
    tests/page_words.js answered the page when it made the statistics record and as the stand-in's record step answers it:
    the dev server's own invented history goes on from it, so its figures are not the record's."""
    server, settings = held_server(folder, monkeypatch, look, "en")
    inputs = json.loads(PAGE_WORDS_INPUTS.read_text(encoding="utf-8"))
    real = server._reader.read

    def frozen(key: Any, compute: Any) -> Any:
        if isinstance(key, tuple) and key and key[0] in inputs and key[0] in server_mod.ANALYTICS_NAMES:
            return server_mod._encode(inputs[key[0]]), False
        return real(key, compute)

    server._reader.read = frozen                                  # type: ignore[method-assign]
    return server, settings


def stats_region_problem(name: str, got: dict[str, Any] | None, text: str, attrs: str) -> str | None:
    """Why a statistics page's region as drawn is not the record's (#99), or None: its attributes equal, and its text equal, or
    equal outside its charts (regions() gives each chart's text as a part of its own: a chart lays its words out by the
    page's measured widths, so the browser may draw a label the small DOM cut or left out; the stand-in holds English's
    charts in a browser to tests/fixtures/chart_labels_english.json)."""
    if got is None:
        return f"no region {name}"
    if json.dumps(got["attrs"], ensure_ascii=False, separators=(",", ":")) != attrs:
        return f"{name}'s attributes {got['attrs']}, the record {attrs}"
    if got["text"] == text:
        return None
    parts = got.get("parts") or []
    pattern = "".join(re.escape(part) if isinstance(part, str) else "(.*?)" for part in parts)
    if any(not isinstance(part, str) for part in parts) and re.fullmatch(pattern, text, re.S):
        return None
    return f"{name} shows {got['text'][:300]!r}, the record {text[:300]!r}"


def stats_caps_problems(look: str, results: list[dict[str, Any]]) -> list[str]:
    """What the statistics pages show in ``look`` (English) that is not today's English (#99): each page's regions that hang
    on no time zone (all but STATS_ZONE_BOUND's) against the statistics record's live view; each element that has its
    capitals from CSS (CSS_CAPS: the pages' own since #99, and every page's) shown in capitals over natural-case text in
    Nostromo, Night City and Edgerun, as stored in Gates, every selector asked for read and each found on its page but those
    a page draws only in some states (CAPS_STATE_BOUND, CAPS_STATE_BOUND_STATS: as the stand-in's caps step); and the export
    card's lines written into its line: each stored as the catalog words it, which must be the record's natural English
    (Gates' text of its case ends with it, critic 19: a line stored in capitals fails in every look), shown in capitals
    where the look sets them and as stored in Gates."""
    record = json.loads(STATS_RECORD.read_text(encoding="utf-8"))
    strings = record["strings"]
    caps = look in CAPS_LOOKS
    problems: list[str] = []

    def flat(text: str) -> str:                 # innerText breaks lines between blocks, textContent does not
        return re.sub(r"\s+", "", text)

    for result in results:
        page = result["page"]
        if not result["settled"]:
            problems.append(f"{page}: the page did not settle")
        want = record["views"][f"live|{look}|{page}"]
        for name in (n for n in want if n not in STATS_ZONE_BOUND[page]):
            why = stats_region_problem(name, (result["regions"] or {}).get(name), strings[want[name][0]], strings[want[name][1]])
            if why:
                problems.append(f"{page}: {why}")
        # every selector asked read, and each one a page always draws found (hidden or not, as the stand-in's capsLook counts)
        sels, found = result.get("sels") or [], result.get("caps")
        if not sels or found is None or len(found) != len(sels):
            problems.append(f"{page}: the capitals of {0 if found is None else len(found)} of {len(sels)} CSS_CAPS selectors read")
        else:
            problems += [f"{page}: no {sel} on the page" for sel, items in zip(sels, found)
                         if not items and not re.search(CAPS_STATE_BOUND, sel) and not re.search(CAPS_STATE_BOUND_STATS, sel)]
        for item in (i for found in result["caps"] or [] for i in found if not i["hidden"]):
            shown, stored = flat(item["shown"]), flat(item["stored"])
            wrong = (item["tt"] != "uppercase" or shown != stored.upper()) if caps else (item["tt"] != "none" or shown != stored)
            if wrong:
                problems.append(f"{page}: {item['sel']} shows {item['shown']!r} ({item['tt']}), stores {item['stored']!r}")
        if page != "history":
            continue
        export = result.get("export") or {}
        lines, said = export.get("lines") or [], export.get("said") or []
        if not lines or len(said) != len(lines):
            problems.append(f"history: {len(said)} of {len(lines)} export lines read")
        for line, got in zip(lines, said):
            gates = record["views"].get(f"{line['case']}|gates-dark|history", {}).get("card:export")
            natural = strings[gates[0]] if gates else ""
            if got["stored"] != line["text"] or not natural.endswith(line["text"]):
                problems.append(f"history: the export line of {line['case']} stores {got['stored']!r}, the catalog's "
                                f"{line['text']!r} (the record's natural English ends {natural[-60:]!r})")
            want_shown = line["text"].upper() if caps else line["text"]
            if flat(got["shown"]) != flat(want_shown):
                problems.append(f"history: the export line of {line['case']} shows {got['shown']!r} (want {want_shown!r})")
    return problems


def page_checks_css_caps() -> list[list[str]]:
    """tests/browser/page_checks.js's CSS_CAPS: [selector, its page ("*": every page)]."""
    source = PAGE_CHECKS.read_text(encoding="utf-8")
    return json.loads(re.search(r"^var CSS_CAPS = (\[.*?^\]);$", source, re.S | re.M).group(1))


def test_the_statistics_capitals_judge_holds_the_record_the_css_and_the_export_lines() -> None:
    """stats_caps_problems, without a window (#99): today's English passes in a look that sets capitals and in Gates (every
    CSS_CAPS selector of a page read, those a page draws only in some states found or not); a region that is not the
    record's, one that differs only in a chart's text (passes), an element without its capitals, an export line stored in
    capitals (in Nostromo too: critic 19) and one shown in natural case fail, each once. A selector a page always draws with
    no element on it fails by name (a hidden one counts as found, as in the stand-in's caps step), and so do capitals read
    for fewer selectors than asked, or not read at all."""
    record = json.loads(STATS_RECORD.read_text(encoding="utf-8"))
    strings = record["strings"]
    english = json.loads((Path(__file__).resolve().parents[1] / "usage_monitor" / "webui" / "i18n" / "en.json").read_text(encoding="utf-8"))
    lines = [{"case": "export-cancelled", "text": english["history.export.cancelled"]},
             {"case": "export-network-failure", "text": english["history.export.failed"].replace("{reason}", "Failed to fetch")}]

    css_caps = page_checks_css_caps()

    def state_bound(sel: str) -> bool:
        return bool(re.search(CAPS_STATE_BOUND, sel) or re.search(CAPS_STATE_BOUND_STATS, sel))

    def results(look: str) -> list[dict[str, Any]]:
        upper = look in CAPS_LOOKS
        out: list[dict[str, Any]] = []
        for page in STATS_PAGES:
            view = record["views"][f"live|{look}|{page}"]
            regions = {name: {"text": strings[view[name][0]], "attrs": json.loads(strings[view[name][1]]), "parts": [strings[view[name][0]]]}
                       for name in view if name not in STATS_ZONE_BOUND[page]}
            sels = [sel for sel, where in css_caps if where in ("*", page)]
            # one element for each selector a page always draws, none for those it draws only in some states
            caps = [[] if state_bound(sel) else [{"sel": sel, "shown": "COST" if upper else "Cost", "stored": "Cost",
                                                  "tt": "uppercase" if upper else "none", "hidden": False}] for sel in sels]
            out.append({"page": page, "settled": True, "regions": regions, "sels": sels, "caps": caps})
        out[-1]["export"] = {"lines": lines, "said": [{"stored": line["text"], "shown": line["text"].upper() if upper else line["text"]}
                                                      for line in lines]}
        return out

    for look in LOOKS_98:
        assert stats_caps_problems(look, results(look)) == [], look
    broken = results("nostromo")
    name = "card:monthly"
    broken[0]["regions"][name]["text"] += "!"
    broken[0]["regions"][name]["parts"] = [broken[0]["regions"][name]["text"]]
    broken[1]["caps"][0][0]["tt"] = "none"
    # the catalog storing a line in capitals (#99's W7): written and shown as the catalog words it, but not natural English
    capitals = [dict(lines[0], text="EXPORT CANCELLED"), lines[1]]
    broken[2]["export"] = {"lines": capitals, "said": [{"stored": "EXPORT CANCELLED", "shown": "EXPORT CANCELLED"},
                                                       {"stored": lines[1]["text"], "shown": lines[1]["text"]}]}
    found = stats_caps_problems("nostromo", broken)
    assert len(found) == 4 and "natural English" in found[2] and "shows" in found[3], found
    # in Gates too, where nothing sets capitals (critic 19: stored is held to natural case in every look)
    gates = results("gates-dark")
    gates[2]["export"] = {"lines": capitals, "said": [{"stored": line["text"], "shown": line["text"]} for line in capitals]}
    found = stats_caps_problems("gates-dark", gates)
    assert len(found) == 1 and "natural English" in found[0], found
    # a selector a page always draws with no element on it (a class renamed): named; hidden ones count as found
    required = {page: [sel for sel, where in css_caps if where in ("*", page) and not state_bound(sel)] for page in STATS_PAGES}
    assert all(len(sels) >= 10 for sels in required.values()) and any(state_bound(sel) for sel, _ in css_caps), required
    empty = results("nostromo")
    empty[0]["caps"] = [[] for _ in empty[0]["sels"]]
    empty[1]["caps"][0][0]["hidden"] = True
    assert stats_caps_problems("nostromo", empty) == [f"cost: no {sel} on the page" for sel in required["cost"]]
    gone = results("gates-light")
    gone[2]["caps"][gone[2]["sels"].index("#export-status")] = []
    assert stats_caps_problems("gates-light", gone) == ["history: no #export-status on the page"]
    # capitals not read, or read for fewer selectors than asked
    unread = results("gates-dark")
    unread[1]["caps"] = None
    unread[2]["caps"] = unread[2]["caps"][:-1]
    n1, n2 = len(unread[1]["sels"]), len(unread[2]["sels"])
    assert stats_caps_problems("gates-dark", unread) == [f"efficiency: the capitals of 0 of {n1} CSS_CAPS selectors read",
                                                         f"history: the capitals of {n2 - 1} of {n2} CSS_CAPS selectors read"]
    # a region that differs only in a chart's own text passes
    text = "Cost by window" + "APR 26" + "API-equivalent"
    got = {"text": "Cost by window" + "APR 2" + "API-equivalent", "attrs": [], "parts": ["Cost by window", {"chart": "APR 2"}, "API-equivalent"]}
    assert stats_region_problem("card:x", got, text, "[]") is None
    assert stats_region_problem("card:x", dict(got, parts=["Cost by windows", {"chart": "APR 2"}, "API-equivalent"]), text, "[]")
    assert stats_region_problem("card:x", got, text, '[["title","x"]]')


def test_the_statistics_zone_bound_regions_are_the_records_and_hold_a_time() -> None:
    """STATS_ZONE_BOUND names regions of the statistics record's live view of each page, in every look, and each holds a
    month's or a weekday's name or a clock's time in its text or its attributes, as a region that reads otherwise in another
    time zone must (the stand-in found these four; the real-web-view test compares every other region)."""
    record = json.loads(STATS_RECORD.read_text(encoding="utf-8"))
    strings = record["strings"]
    dated = re.compile(r"\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC|MON|TUE|WED|THU|FRI|SAT|SUN)\b|\b\d{1,2}:\d{2}\b|\b\d{1,2} ?[AP]M\b",
                       re.I)
    assert set(STATS_ZONE_BOUND) == set(STATS_PAGES) and sum(len(names) for names in STATS_ZONE_BOUND.values()) == 4
    for page in STATS_PAGES:
        for look in LOOKS_98:
            view = record["views"][f"live|{look}|{page}"]
            for name in STATS_ZONE_BOUND[page]:
                assert name in view, (page, look, name)
                assert dated.search(strings[view[name][0]] + strings[view[name][1]]), (page, look, name)
            assert len(view) - len(STATS_ZONE_BOUND[page]) >= 4, (page, look)


# ── #122: History's odometer row ──────────────────────────────────────────────────────────────────────────────────────

ODO_STRESS = 2                                                       # page_checks.js's: the odometer read with 2 more digits too
ODO_LONG = [13, 1100]               # page_checks.js's: a total of 13 digits or more sits above the comparison up to a 1100 px page
# page_probe.js's: where the longest figure a total of 11, 12 or 13 digits gives may take two lines beside the odometer (a
# window up to these widths, px, by look), the known edge #122's room for 12 digits leaves
ODO_FIGURE_EDGE = {"nostromo": {11: 1024, 12: 1050, 13: 1139}, "night_city": {11: 1030, 12: 1063, 13: 1165},
                   "starbase-republic": {12: 1017}}
ODO_FIGURE_EDGE["edgerun"] = ODO_FIGURE_EDGE["night_city"]


def odometer_problems(results: list[dict[str, Any]], look: str = "") -> list[str]:
    """What odometer() (tests/browser/page_checks.js, #122) read on History in ``results`` (each page at each size, the overflow
    mode's), as the stand-in's odometer step judges it: the comparison beside the odometer in a narrow window (up to 1000 px)
    or below it in a wider one (but with a total of ODO_LONG[0] digits or more, which sits above it in a page up to ODO_LONG[1]
    px wide, measure()'s vw); the odometer's digits past their box or across the comparison's words, a group sign
    less than half a pixel from the digit beside it (signs, #164; None: no sign), its box into the comparison's (beside it), a word of the
    comparison past its column, or its figure on more than one line (more than 0.5 px; with ODO_STRESS more digits too). A
    History result with no reading, or none with the longer total, is one too; the other pages are not read. Read with
    ODO_STRESS more digits, or with the longest figures (odometer([extra, true]): a total of the odometer's digits, one more
    and ODO_STRESS more), the odometer must have that many more; with the longest figures the comparison's words stay in its
    column and its figure on one line, or two beside the odometer in ``look``'s known edge (ODO_FIGURE_EDGE, by the window's
    width)."""
    problems = []
    for result in results:
        if result["page"] != "history":
            continue
        where = f"history {'%dx%d' % tuple(result['size'])}"
        reading = result.get("odometer")
        stress = (reading or {}).get("stress")
        if reading and stress and stress["n"] != reading["n"] + ODO_STRESS:
            problems.append(f"{where}: read with {ODO_STRESS} more digits, the odometer has {stress['n']}, not {reading['n'] + ODO_STRESS}")
        figures = result.get("figures") or [None, None]
        longest = [(0, figures[0]), (1, (figures[0] or {}).get("stress")), (ODO_STRESS, (figures[1] or {}).get("stress"))]
        for extra, read in longest if reading else []:
            what = f" with the longest figure of {reading['n'] + extra} digits"
            if read is None:
                problems.append(f"{where}: History's odometer was not read{what}")
                break
            edge = ODO_FIGURE_EDGE.get(look, {}).get(read["n"], 0)
            if read["n"] != reading["n"] + extra:
                problems.append(f"{where}{what}: the odometer has {read['n']} digits")
            if read["cmpPast"] is None or read["cmpPast"] > 0.5 or read["cmpLines"][0] > 2 or (
                    read["cmpLines"][0] == 2 and (read["stacked"] or result["size"][0] > edge)):
                problems.append(f"{where}{what} ({read.get('figure')!r}): the comparison's words run {read['cmpPast']} px past its "
                                f"column, its figure on {read['cmpLines'][0]} lines")
        for what, read in (("", reading), (f" with {ODO_STRESS} more digits", stress)):
            if read is None:
                problems.append(f"{where}: History's odometer was not read{what}")
                break
            if read["stacked"] != (read["narrow"] or (read["n"] >= ODO_LONG[0] and result["measured"]["vw"] <= ODO_LONG[1])):
                problems.append(f"{where}{what}: the comparison sits {'below' if read['stacked'] else 'beside'} the odometer "
                                f"({read['n']} digits, {'a narrow' if read['narrow'] else 'a two-column'} window)")
            if read["past"] > 0.5 or read["over"] > 0.5:
                problems.append(f"{where}{what}: the odometer's digits run {read['past']} px past their box and lie {read['over']} px "
                                f"across the comparison's words")
            if read.get("signs") is not None and read["signs"] < 0.5:
                problems.append(f"{where}{what}: a group sign stands {read['signs']} px from the digit beside it (under 0, over its box)")
            if not read["stacked"] and read["box"][0] + read["box"][2] > read["cmp"][0] + 0.5:
                problems.append(f"{where}{what}: the odometer's box runs {round(read['box'][0] + read['box'][2] - read['cmp'][0], 2)} px "
                                f"into the comparison's")
            if read["cmpPast"] is None or read["cmpPast"] > 0.5 or read["cmpLines"][0] != 1:
                problems.append(f"{where}{what}: the comparison's words run {read['cmpPast']} px past its column, its figure on "
                                f"{read['cmpLines'][0]} lines")
    return problems


def odometer_band_unjudged(results: list[dict[str, Any]]) -> str | None:
    """Why the History window test did not judge the odometer between 1017 and 1125 px (#122's critic 5): its 1060 x 640 window
    is the narrow layout at this display's scaling (the page's width said); None where it is two columns. A missing reading is
    odometer_problems' to fail."""
    at = next((result for result in results if result["page"] == "history" and result["size"] == [1060, 640]), None)
    if at is None or not at.get("odometer") or not at["odometer"]["narrow"]:
        return None
    return (f"1060 x 640 is the narrow layout at this display scaling (the page {at['measured']['vw']} px wide): the odometer "
            "between 1017 and 1125 px was not judged")


def test_the_odometer_judge_finds_what_it_should() -> None:
    """odometer_problems, without a window (#122): a reading whose digits fit beside the comparison in a wide window, or above
    it in a narrow one, passes; the comparison beside the odometer in a narrow window or below it in a wide one, digits past
    their box or across the comparison's words, a word of the comparison past its column or its figure broken, each with
    ODO_STRESS more digits too, and the odometer's box running into the comparison's beside it, fail once each; no reading on
    History fails, and the other pages are not judged. #122's review: a reading with ODO_STRESS more digits that has another
    count fails; the longest figures (odometer([extra, true])) not read, with the wrong count, past the column, on three
    lines, or on two stacked or outside the look's ODO_FIGURE_EDGE fail once each.
    ODO_STRESS is page_checks.js's, ODO_FIGURE_EDGE page_probe.js's, and the probe's overflow mode reads odometer(ODO_STRESS)
    and the longest figures on History."""
    fits = {"narrow": False, "stacked": False, "n": 11, "box": [262, 201, 528.31, 70.4], "past": -40.2, "over": 0, "signs": 2.1,
            "cmp": [818.31, 160, 197.69, 160], "cmpPast": -10.3, "cmpLines": [1, 2, 5]}

    figure = dict(fits, figure="1,704", stress=dict(fits, n=12, figure="17,036"))
    figures = [figure, dict(fits, stress=dict(fits, n=13, stacked=True, figure="170,358"))]

    def judge(reading: dict[str, Any] | None, page: str = "history", vw: int = 1044, longest: list[Any] | None = None,
              look: str = "nostromo", width: int = 1060) -> list[str]:
        return odometer_problems([{"page": page, "size": [width, 640], "odometer": reading, "measured": {"vw": vw},
                                   "figures": figures if longest is None else longest}], look)

    def one(problems: list[str], words: str) -> bool:
        return len(problems) == 1 and words in problems[0]

    reading = dict(fits, stress=dict(fits, n=13, stacked=True, past=-80, cmpPast=-149))
    assert judge(reading) == [] and judge(dict(reading, narrow=True, stacked=True, stress=dict(fits, n=13, narrow=True, stacked=True))) == []
    # a long total (ODO_LONG) sits above the comparison in a page up to 1100 px wide, beside it in a wider one
    assert judge(dict(reading, stress=dict(fits, n=13, cmpPast=-1.9)), vw=1101) == []
    assert one(judge(dict(reading, stress=dict(fits, n=13, cmpPast=-1.9))), f"with {ODO_STRESS} more digits: the comparison sits beside the odometer (13 digits")
    assert one(judge(dict(reading, stress=dict(fits, n=13, stacked=True)), vw=1101), "sits below the odometer (13 digits, a two-column window)")
    assert one(judge(dict(reading, narrow=True, stress=dict(fits, n=13, narrow=True, stacked=True))), "sits beside the odometer (11 digits, a narrow window)")
    assert one(judge(dict(reading, stacked=True)), "sits below the odometer (11 digits, a two-column window)")
    assert one(judge(dict(reading, past=0.6)), "run 0.6 px past their box") and one(judge(dict(reading, over=3.8)), "3.8 px across")
    # #164: a group sign over the next digit's box, or almost on it; a total with no sign has none to read
    assert one(judge(dict(reading, signs=-10)), "a group sign stands -10 px from the digit") and one(judge(dict(reading, signs=0.4)), "stands 0.4 px")
    assert judge(dict(reading, signs=None)) == [] and one(judge(dict(reading, stress=dict(reading["stress"], signs=-2))), f"with {ODO_STRESS} more digits: a group sign")
    # the odometer's box wider than its column (its room for 12 digits on a column that does not take it) runs into the comparison
    assert one(judge(dict(reading, cmp=[747.1, 160, 268.9, 160])), "box runs 43.21 px into the comparison's")
    assert judge(dict(reading, stacked=True, narrow=True, cmp=[262, 300, 616, 160], stress=dict(fits, n=13, narrow=True, stacked=True,
                                                                                             cmp=[262, 300, 616, 160]))) == []
    assert one(judge(dict(reading, cmpPast=7.6)), "run 7.6 px past its column") and one(judge(dict(reading, cmpLines=[2, 4, 13])), "on 2 lines")
    assert one(judge(dict(reading, stress=dict(fits, n=13, stacked=True, past=70.1))), f"with {ODO_STRESS} more digits: the odometer's digits run 70.1 px")
    assert one(judge(dict(reading, stress=dict(fits, n=13, stacked=True, cmpLines=[3, 4, 10]))), f"with {ODO_STRESS} more digits: the comparison's words")
    # read with ODO_STRESS more digits, the odometer must have them (#122's review: odometer(extra) that adds none judged nothing)
    for n in (11, 12):
        assert one(judge(dict(reading, stress=dict(fits, n=n, cmpPast=-1.9)), vw=1101), f"read with {ODO_STRESS} more digits, the odometer has {n}, not 13")
    assert judge(None) == ["history 1060x640: History's odometer was not read"]
    assert judge(dict(fits)) == [f"history 1060x640: History's odometer was not read with {ODO_STRESS} more digits"]
    # the longest figures (odometer([extra, true])): read, with their digits, the words in the column, the figure on one line or
    # two in the look's known edge (ODO_FIGURE_EDGE: nostromo's 12 digits up to 1050, night_city's up to 1063)
    assert one(judge(reading, longest=[]), "was not read with the longest figure of 11 digits")
    assert one(judge(reading, longest=[figure, None]), "was not read with the longest figure of 13 digits")
    assert one(judge(reading, longest=[dict(figure, stress=dict(figure["stress"], n=11)), figures[1]]), "of 12 digits: the odometer has 11 digits")
    assert one(judge(reading, longest=[dict(figure, cmpPast=2.2), figures[1]]), "of 11 digits ('1,704'): the comparison's words run 2.2 px past")
    broken = [dict(figure, stress=dict(figure["stress"], cmpLines=[2, 2, 5])), figures[1]]
    assert judge(reading, longest=broken, width=1050) == [] and judge(reading, longest=broken, width=1060, look="night_city") == []
    assert one(judge(reading, longest=broken), "of 12 digits ('17,036'): the comparison's words run -10.3 px past its column, its figure on 2 lines")
    assert one(judge(reading, longest=broken, width=1050, look="gates-dark"), "its figure on 2 lines")
    assert one(judge(reading, longest=[dict(figure, stress=dict(figure["stress"], cmpLines=[3, 2, 5])), figures[1]], width=1017), "on 3 lines")
    assert one(judge(reading, longest=[figure, dict(fits, stress=dict(fits, n=13, stacked=True, cmpLines=[2, 2, 5]))], width=1017), "on 2 lines")
    assert judge(None, page="cost") == []
    # the History window test judges the 1017-1125 px band only where 1060 x 640 is two columns, else it says why it skips
    at = {"page": "history", "size": [1060, 640], "odometer": reading, "measured": {"vw": 832}}
    assert odometer_band_unjudged([at]) is None and odometer_band_unjudged([dict(at, size=[720, 480], odometer=dict(fits, narrow=True))]) is None
    assert odometer_band_unjudged([dict(at, odometer=dict(fits, narrow=True))]) == (
        "1060 x 640 is the narrow layout at this display scaling (the page 832 px wide): the odometer between 1017 and 1125 px was not judged")
    checks = PAGE_CHECKS.read_text(encoding="utf-8")
    assert re.search(r"^var ODO_STRESS = (\d+);$", checks, re.M).group(1) == str(ODO_STRESS)
    assert json.loads(re.search(r"^var ODO_LONG = (\[\d+, \d+\]);$", checks, re.M).group(1)) == ODO_LONG
    assert 'results[-1]["odometer"] = steady(window, "odometer(ODO_STRESS)")' in _PAGE_PROBE
    assert 'results[-1]["figures"] = steady(window, "[odometer([1, true]), odometer([ODO_STRESS, true])]")' in _PAGE_PROBE
    probe = (PAGE_CHECKS.parent / "page_probe.js").read_text(encoding="utf-8")
    edge = re.search(r"^const ODO_FIGURE_EDGE = (\{.*?\});$", probe, re.M | re.S).group(1).replace("'", '"')
    assert json.loads(re.sub(r"(\w+):", r'"\1":', edge)) == {look: {str(n): w for n, w in v.items()} for look, v in ODO_FIGURE_EDGE.items() if look != "edgerun"}
    assert "ODO_FIGURE_EDGE.edgerun = ODO_FIGURE_EDGE.night_city;" in probe


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_cost_efficiency_and_history_overflow_nothing_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                           look: str, lang: str) -> None:
    """#99: on Cost & value, Efficiency and History, in the header, the nav and the page, nothing runs past its room at the
    three windows (as test_overview_and_limits_overflow_nothing_in_the_real_web_view judges Overview and Limits: measure(),
    chips(), overflow_problems), and no chart text runs past its chart or its card or over another text (chartText(), by its
    advance box and its ink, more than CHART_TOLERANCE: #99's decision 1; chart_problems), on those pages and on Limits'
    and Overview's charts, which are #99's code too (the line chart's measured y labels: French "100 %").
    English has exactly its own known overflows there (OVERFLOW_RECORD: Night City's heading on each page, Nostromo's top
    sessions title at 720 x 480); outside
    English a longer line wraps (the tables' headers and the windows table's row labels), and only the designed cuts pass,
    the data cut (#99's critic 17: a session's title or folder, whole in its cell's title) among them. A real language's
    pages show its catalog's words and its own formats (the calendar's weekdays, the line chart's percents).
    #122: on History the odometer row too (odometer_problems: the comparison below the odometer exactly in a narrow window,
    the digits inside their box and off the comparison's words, with ODO_STRESS more digits too, and the comparison's figure
    on one line with the longest figure a total of 11, 12 and 13 digits gives, or two in the look's known edge,
    ODO_FIGURE_EDGE); measure() reads the odometer's box (WIDE). It reads the page once the report has landed: what moves
    at landing is the stand-in's odometer step's to judge.
    1060 x 640 must be the two-column layout, where the digits ran past their box before #122; where
    the display's scaling makes it the narrow one, the rest is judged and the test then skips, saying so
    (odometer_band_unjudged)."""
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "overflow", OVERFLOW_SIZES, [*STATS_PAGES, "limits", "overview"], timeout=360)
    finally:
        server.stop()
        settings.close()
    assert len(results) == 5 * len(OVERFLOW_SIZES)
    assert all(result["measured"]["lang"] == lang for result in results)
    stats = [result for result in results if result["page"] in STATS_PAGES]
    problems = overflow_problems(look, lang, stats) + chart_problems(results) + odometer_problems(results, look)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])
    unjudged = odometer_band_unjudged(results)
    if unjudged:
        pytest.skip(unjudged)


# ── #124: the sidebar never scrolls sideways ────────────────────────────────────────────────────────────────────────

SIDEBAR_SIZES = [[1200, 780], [1060, 640], [1060, 560], [1200, 560]]   # outer sizes: each look's sidebar scrolls in one at least
SIDEBAR_TABS = 7                                                   # index.html's .nm-menu links: Overview to About


def jitter_problem(seen: dict[str, Any] | None, rest: dict[str, Any]) -> str | None:
    """What is wrong with one tab's hover as navJitterSeen() read it (tests/browser/page_checks.js, #124), against the sidebar
    at rest; None where it holds. Read in fewer than 5 frames, or the tab never moved where the page plays motion: the hover
    was not judged (#124's critic 3). The sidebar's inner height dropping below its height at rest (a sideways scrollbar for a
    moment), the sidebar wider inside than its inner width, the tab's right edge past its inner edge (cut): what the tab's
    hover must never do. The same rules as page_probe.js's jitterProblem."""
    if seen is None:
        return "its hover was not read"
    why = []
    if seen["frames"] < 5:
        why.append(f"read in {seen['frames']} frames")
    if not seen["moved"] and not seen["reduced"]:
        why.append("the tab did not move (its hover did not play)")
    if not seen["frames"]:
        return "; ".join(why)
    if seen["ch"][0] < rest["ch"]:
        why.append(f"the sidebar's inner height dropped from {rest['ch']} to {seen['ch'][0]} px (a sideways scrollbar showed)")
    if seen["sw"] > seen["cw"]:
        why.append(f"the sidebar ran {seen['sw'] - seen['cw']} px wider inside than its inner width ({seen['sw']} / {seen['cw']})")
    if seen["right"] > 0.5:
        why.append(f"the tab ran {seen['right']} px past the sidebar's inner edge")
    return "; ".join(why) or None


def sidebar_problems(lang: str, results: list[dict[str, Any]]) -> list[str]:
    """What sidebar(), measure() and navJitterSeen() (tests/browser/page_checks.js, #124) read in ``results`` (the "sidebar"
    mode's: a page at each size) that the sidebar must never do: run wider inside than its inner width (WebView2's 190 / 196
    px at 1060 x 640 in night_city, #124) or show a sideways scrollbar; be taller than its box (a column) with no scrollbar;
    keep its end out of reach; put a tab's words on more lines than one in English, two in another language, or into its
    padding (the stand-in's judgeSidebar's rule); anything measure() finds in it; and in a column, each tab's hover
    (jitter_problem; every tab read). A view not read, its tabs read as other than SIDEBAR_TABS, a page that did not settle,
    and a run where a column sidebar scrolled in no window (its scrollbar not judged) are problems too."""
    problems = []
    for result in results:
        where = f"{result['page']} {'%dx%d' % tuple(result['size'])}"
        side = result.get("sidebar")
        if not result.get("settled", True):
            problems.append(f"{where}: the page did not settle")
        if not side:
            problems.append(f"{where}: the sidebar was not read")
            continue
        if side["sw"] > side["cw"] or side["hbar"]:
            problems.append(f"{where}: the sidebar is {side['sw'] - side['cw']} px wider inside than its inner width ({side['sw']} / "
                            f"{side['cw']}, its scrollbar {side['bar']} px), a sideways scrollbar {side['hbar']} px")
        if side["dir"] == "column" and side["sh"] > side["ch"] + 1 and not side["bar"]:
            problems.append(f"{where}: the sidebar is taller than its box ({side['sh']} / {side['ch']}) and shows no scrollbar")
        if side["end"] is None or side["end"] > 0.5:
            problems.append(f"{where}: the sidebar's end cannot be scrolled to ({side['end']} px past)")
        if side["lines"] > (1 if lang == "en" else 2):
            problems.append(f"{where}: a tab's words take {side['lines']} lines")
        if len(side["tabs"]) != SIDEBAR_TABS:
            problems.append(f"{where}: the sidebar's tabs were read as {len(side['tabs'])} of {SIDEBAR_TABS}")
        for i, tab in enumerate(side["tabs"]):
            if tab["room"] < 0:
                problems.append(f"{where}: tab {i}'s words run {-tab['room']} px into its padding")
        for item in (result.get("measured") or {}).get("over", []):
            if "nm-nav" in item["at"]:
                problems.append(f"{where}: measure() finds {item['kind']} in the sidebar: {item}")
        if side["dir"] != "column":
            continue
        jitter = result.get("jitter") or []
        if len(jitter) != len(side["tabs"]):
            problems.append(f"{where}: the hover was read on {len(jitter)} of {len(side['tabs'])} tabs")
        for i, seen in enumerate(jitter):
            why = jitter_problem(seen, side)
            if why:
                problems.append(f"{where}: tab {i}: {why}")
    columns = [result["sidebar"] for result in results if result.get("sidebar") and result["sidebar"]["dir"] == "column"]
    if columns and not any(side["bar"] for side in columns):
        problems.append("the sidebar scrolled in no window: its scrollbar was not judged")
    return problems


def test_a_probe_window_names_the_fonts_that_did_not_load() -> None:
    """#125: failed_fonts names each face _PAGE_PROBE's window reports as not loaded, once and without quotes; a probe that
    printed no such line names none; _PAGE_PROBE prints the line before its results, and run_page_probe fails on it."""
    lines = ["FAILED_FONTS " + json.dumps(['"Rajdhani" 600', '"Rajdhani" 500', '"Rajdhani" 600']), "[]"]
    assert failed_fonts(lines) == ["Rajdhani 500", "Rajdhani 600"]
    assert failed_fonts(["FAILED_FONTS []", "[]"]) == failed_fonts(["FAILED_FONTS null", "[]"]) == failed_fonts(["[]"]) == []
    assert 'print("FAILED_FONTS " + json.dumps(ask(window, FAILED_FONTS))' in _PAGE_PROBE
    assert "assert not failed_fonts(lines)" in inspect.getsource(run_page_probe)


def test_the_server_keeps_a_pages_first_burst_of_connections() -> None:
    """#125: the listen backlog holds a page's first burst (about six connections at once). With socketserver's default of 5,
    WebView2 lost Night City's Rajdhani 500 and 600 requests in 8 of 16 first windows; with 64, in none of 12. A plain client
    does not see the loss, so the window tests are the check that the fonts load (run_page_probe); this holds the number."""
    assert server_mod._Httpd.request_queue_size == 64
    assert server_mod._Httpd.request_queue_size > http.server.ThreadingHTTPServer.request_queue_size


def sidebar_unjudged(results: list[dict[str, Any]]) -> str | None:
    """Why the sidebar window test judged less than it should, once sidebar_problems found nothing (#124): every window the
    narrow layout at this display's scaling (the sidebar a row above the page: the page's width said), or the page asking for
    reduced motion (Windows' animation effects off: no tab moved, the hover not judged); None where all was judged."""
    read = [result for result in results if result.get("sidebar")]
    if read and all(result["sidebar"]["dir"] != "column" for result in read):
        return (f"every window is the narrow layout at this display scaling (the page {read[0]['measured']['vw']} px wide): the "
                "sidebar was not judged as a column")
    if any(seen and seen["reduced"] for result in read for seen in result.get("jitter") or []):
        return "Windows asks for reduced motion here: no tab moved, so the tabs' hover was not judged"
    return None


def test_the_sidebar_judge_finds_what_it_should() -> None:
    """sidebar_problems and sidebar_unjudged, without a window (#124): a sidebar that scrolls with its tabs inside and each
    tab's hover read in its frames, moving and staying inside, passes; the sidebar wider inside than its inner width (#124's
    196 / 190), taller with no scrollbar, its end out of reach, a tab on too many lines or its words into its padding, the
    tabs read as other than SIDEBAR_TABS (index.html's), an item of measure() in it, and a
    hover read in no frames, not moving, dropping the inner height, running the sidebar wider or the tab past its edge, each
    fail once; a sidebar that scrolls in no window fails. A row (the narrow layout) has no hover read; a page that asks for
    reduced motion passes unmoved and says so. The window test's probe has the "sidebar" mode, which plays each tab's hover."""
    tab = {"a": [10, 90, 177, 34], "li": [10, 90, 180, 34], "lines": 1, "room": 0.17}
    side = {"dir": "column", "w": 200, "cw": 190, "sw": 190, "ch": 567, "sh": 780, "bar": 10, "hbar": 0, "end": -12, "lines": 1,
            "tabs": [tab] * 7, "blocks": []}
    seen = {"frames": 78, "painted": 19, "moved": True, "reduced": False, "ch": [567, 567], "sw": 190, "cw": 190, "right": 0}

    def view(sidebar: dict[str, Any] | None = None, jitter: list[Any] | None = None, over: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {"page": "overview", "size": [1060, 640], "settled": True, "sidebar": side if sidebar is None else sidebar,
                "measured": {"vw": 1044, "over": over or []}, "jitter": [seen] * 7 if jitter is None else jitter}

    def one(problems: list[str], words: str) -> bool:
        return len(problems) == 1 and words in problems[0]

    row = dict(side, dir="row", bar=0, sh=50, ch=50)
    assert sidebar_problems("en", [view()]) == [] and sidebar_problems("en", [view(), view(row, [])]) == []
    assert one(sidebar_problems("en", [view(dict(side, sw=196, hbar=10))]),
               "6 px wider inside than its inner width (196 / 190, its scrollbar 10 px), a sideways scrollbar 10 px")
    assert one(sidebar_problems("en", [view(dict(side, sw=193))]), "3 px wider inside")
    assert one(sidebar_problems("en", [view(dict(side, bar=0)), view()]), "taller than its box (780 / 567) and shows no scrollbar")
    assert one(sidebar_problems("en", [view(dict(side, end=3.5))]), "end cannot be scrolled to (3.5 px past)")
    assert one(sidebar_problems("en", [view(dict(side, lines=2))]), "take 2 lines")
    assert sidebar_problems("pseudo", [view(dict(side, lines=2))]) == [] and one(sidebar_problems("pseudo", [view(dict(side, lines=3))]), "3 lines")
    item = {"at": "nav.nm-nav", "kind": "scroll-x", "sw": 196, "cw": 190, "by": 6}
    assert one(sidebar_problems("en", [view(over=[item])]), "measure() finds scroll-x in the sidebar")
    assert sidebar_problems("en", [view(over=[dict(item, at="main#main>section.nm-card", kind="wide")])]) == []
    # a tab's words into its padding (room 0.17: English's tightest tab at 177 px in headless Chromium, passes), and the
    # tabs read as other than the page's seven (#124's review: a reader that found none judged no hover and no lines)
    assert one(sidebar_problems("en", [view(dict(side, tabs=[tab] * 3 + [dict(tab, room=-6.5)] + [tab] * 3))]),
               "tab 3's words run 6.5 px into its padding")
    assert one(sidebar_problems("en", [view(dict(side, tabs=[tab] * 6 + [dict(tab, room=-0.2)]))]), "tab 6's words run 0.2 px into its padding")
    assert one(sidebar_problems("en", [view(dict(row, tabs=[dict(tab, room=-1)] + [tab] * 6), [])]), "tab 0's words run 1 px into its padding")
    assert one(sidebar_problems("en", [view(dict(side, tabs=[]), [])]), "the sidebar's tabs were read as 0 of 7")
    assert one(sidebar_problems("en", [view(dict(side, tabs=[tab] * 6), [seen] * 6)]), "read as 6 of 7")
    assert one(sidebar_problems("en", [view(dict(row, tabs=[tab] * 6), [])]), "read as 6 of 7")
    index = (Path(__file__).resolve().parent.parent / "usage_monitor" / "webui" / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<ol class="nm-menu"[^>]*>(.*?)</ol>', index, re.S).group(1).count("<a ") == SIDEBAR_TABS
    # each tab's hover: read in its frames, moving, inside (#124's critic 3: a hover read in no frame, or one that never
    # played, judged nothing)
    for changed, words in (({"frames": 0}, "tab 3: read in 0 frames"), ({"frames": 4}, "read in 4 frames"),
                           ({"moved": False}, "the tab did not move"), ({"ch": [557, 567]}, "dropped from 567 to 557 px"),
                           ({"sw": 193}, "ran 3 px wider inside"), ({"right": 3}, "the tab ran 3 px past the sidebar's inner edge")):
        assert one(sidebar_problems("en", [view(jitter=[seen] * 3 + [dict(seen, **changed)] + [seen] * 3)]), words), changed
    assert one(sidebar_problems("en", [view(jitter=[seen] * 6 + [None])]), "tab 6: its hover was not read")
    nothing = {"frames": 0, "painted": 0, "moved": False, "reduced": False, "ch": None, "sw": 0, "cw": None, "right": None}
    assert one(sidebar_problems("en", [view(jitter=[nothing] + [seen] * 6)]), "tab 0: read in 0 frames; the tab did not move")
    assert one(sidebar_problems("en", [view(jitter=[seen] * 6)]), "the hover was read on 6 of 7 tabs")
    assert sidebar_problems("en", [view(jitter=[seen] * 6 + [dict(seen, right=0.4)])]) == []
    # where no column sidebar scrolls, its scrollbar was not judged
    assert sidebar_problems("en", [view(dict(side, bar=0, sh=500))]) == ["the sidebar scrolled in no window: its scrollbar was not judged"]
    assert sidebar_problems("en", [dict(view(), sidebar=None)]) == ["overview 1060x640: the sidebar was not read"]
    assert sidebar_problems("en", [dict(view(), settled=False)]) == ["overview 1060x640: the page did not settle"]
    # what was left unjudged: a page that asks for reduced motion (its tabs unmoved pass), every window narrow
    still = dict(seen, moved=False, reduced=True)
    assert sidebar_problems("en", [view(jitter=[still] * 7)]) == []
    assert sidebar_unjudged([view(jitter=[still] * 7)]) == "Windows asks for reduced motion here: no tab moved, so the tabs' hover was not judged"
    assert sidebar_unjudged([view()]) is None
    assert sidebar_unjudged([view(row, [])]) == ("every window is the narrow layout at this display scaling (the page 1044 px wide): "
                                                 "the sidebar was not judged as a column")
    assert 'elif MODE == "sidebar":' in _PAGE_PROBE and '"navJitter([%d, false])" % i' in _PAGE_PROBE and '"navJitterSeen()"' in _PAGE_PROBE


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_sidebar_scrolls_without_a_sideways_scrollbar_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                                 look: str, lang: str) -> None:
    """#124: in WebView2, whose scrollbars take room, the sidebar on the Overview at SIDEBAR_SIZES never runs wider inside
    than its inner width and shows no sideways scrollbar (night_city's was 196 px inside a 190 px inner width at 1060 x 640,
    its tabs 186 px in 180 px items once its 10 px scrollbar showed); it shows its scrollbar where it is taller than its box
    and its end can be scrolled to; its tabs' words keep to one line in English, two elsewhere; measure() finds
    nothing in it; its seven tabs are read and their words never run into their padding; and each tab's hover (night_city's
    jitter steps it 3 px right; nostromo's and gates' hover move it), played
    as a pointer's entry plays it and read on every frame for 300 ms, moves the tab without the sidebar running wider or its
    inner height dropping, and the tab stays inside (sidebar_problems). Each look's sidebar must scroll in one window at
    least. Where Windows asks for reduced motion (no tab moves) or every window is the narrow layout at the display's
    scaling, the rest is judged and the test then skips, saying so (sidebar_unjudged)."""
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "sidebar", SIDEBAR_SIZES, ["overview"], timeout=360)
    finally:
        server.stop()
        settings.close()
    assert len(results) == len(SIDEBAR_SIZES)
    problems = sidebar_problems(lang, results)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])
    unjudged = sidebar_unjudged(results)
    if unjudged:
        pytest.skip(unjudged)


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_statistics_pages_read_as_todays_english_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                          look: str) -> None:
    """#99 moved the statistics pages' words into the catalog in natural case, their capitals from each look's stylesheet. In
    WebView2, in English (the static cascade check, tests/css_case.js, runs no browser): each page's regions that hang on no
    time zone (all but STATS_ZONE_BOUND's: WebView2 keeps the machine's) equal the statistics record's live view (text as drawn, each chart's text apart, and the
    attributes people read); every element of CSS_CAPS shows capitals over natural-case text in Nostromo, Night City and
    Edgerun, and what it stores in Gates; and each of the export card's lines (exportLines(): one for each export case of the
    record, as the catalog words it), written into its line, is stored as the record's natural English and shown in capitals
    where the look sets them (stats_caps_problems). The live page only: the states it does not draw (a window not open,
    LAST ERROR, no activity) are read in a browser by the headless stand-in's caps step."""
    server, settings = stats_server(tmp_path, monkeypatch, look)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "stats", [[1200, 780]], STATS_PAGES)
    finally:
        server.stop()
        settings.close()
    assert [result["page"] for result in results] == STATS_PAGES
    problems = stats_caps_problems(look, results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


# ── #100: Settings, About and the sign-in help in the real web view ────────────────────────────

# The form pages' English as the code at 70a1783 drew it (made on the small DOM, every card of Settings and About, the status
# line and the sign-in help, every look).
FORMS_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_words_english_forms.json"
# #101, the owner's change (Q1): Gates shows Settings' status line as written; the forms record's Gates line of these cases, old
# for new (tests/fixtures/gates_status_approved.json, which test_webui.py's record tests and the stand-in read too)
GATES_STATUS_APPROVED = Path(__file__).resolve().parent / "fixtures" / "gates_status_approved.json"
# #104, the owner's change: Settings' language help, old sentence for new, in exactly the forms record's strings that hold it
# (tests/fixtures/english_approved_104.json, which test_webui.py's record tests and the stand-in read too)
ENGLISH_APPROVED_104 = Path(__file__).resolve().parent / "fixtures" / "english_approved_104.json"


def forms_record() -> dict[str, Any]:
    """#100's forms record as the page now draws its English: the record, with #104's approved sentence old for new."""
    record = json.loads(FORMS_RECORD.read_text(encoding="utf-8"))
    for was, now in json.loads(ENGLISH_APPROVED_104.read_text(encoding="utf-8"))["forms"]:
        assert sum(was in text for text in record["strings"]) == 3, was
        record["strings"] = [text.replace(was, now) for text in record["strings"]]
    return record
FORM_PAGES = ["settings", "about"]
# What the overflow test measures, by the dev server's scenario: Settings and About in the normal scenario, Settings with the
# guard holding, and the sign-in help on Limits with no sign-in, an expired one and a refused one (on Limits, not Overview:
# Overview's own English entries are #117's (and were #118's), and the help is one function on every page).
FORM_VIEWS = [("normal", ["settings", "about"]), ("guard", ["settings"]), ("no_login", ["limits"]), ("stale", ["limits"]),
              ("refused", ["limits"])]
ACCENT_WIDTH = 86                                                    # each of Gates' colour buttons, px (page_checks.js's)
GATES_ACCENTS = 7                                                    # how many Gates' Settings shows (page_checks.js's)
ROW_WORDS_MIN = 96                                                   # the room a Settings row leaves its words, px (page_checks.js's)
CAPS_STATE_BOUND_FORMS = r"nm-tag"                                   # the CSS_CAPS selectors Settings and About never draw
# The dev server's own data where the forms record holds the record's: its claude lives at another path (the title of the
# one-click setup's Claude Code row). The English test reads the dev server's page as the record's dev-instance case (the
# dev server is a dev instance: Start with Windows' help and About's version say so).
FORMS_DEV_DATA = {"C:\\Dev\\claude\\claude.exe": "C:\\Users\\demo\\.local\\bin\\claude.exe"}


def pin_record_version(monkeypatch: pytest.MonkeyPatch) -> str:
    """The dev server's version held at the forms record's (its frozen inputs' state, page_words_inputs.json): About shows the
    version, which the dev server reads from the repo's VERSION file, and the record holds the inputs' one (#100's review: a
    release's VERSION bump is no English change). Applied before make_server, which reads it once. Returns the version."""
    held = json.loads(PAGE_WORDS_INPUTS.read_text(encoding="utf-8"))["state"]["version"]
    monkeypatch.setattr(devserver, "_app_version", lambda: held)
    return held


def forms_problems(look: str, lang: str, results: list[dict[str, Any]]) -> list[str]:
    """What formChecks() (tests/browser/page_checks.js, #100) found in ``results`` that runs past its room: a list (a select,
    as wide as its widest choice) past its card's content box at either side; one of Gates' colour buttons other than
    ACCENT_WIDTH wide (#100's critic 2: a squeezed button fails whatever its words), its words past it, or on more than one
    line in English or two outside it (a longer word wraps inside its button, never cut). A result that did not read them is
    one too, and so is a reading of Settings that judged nothing (#100's review): no list, no row, or in ``look`` Gates not
    its GATES_ACCENTS colour buttons with gates.js's swatches drawn (the dev server always answers /api/themes). A row of
    settings (#108) leaves its words ROW_WORDS_MIN beside its control, and they keep to their own column."""
    problems = []
    for result in results:
        where = f"{result['page']} {'%dx%d' % tuple(result['size'])}"
        found = result.get("forms")
        if found is None:
            problems.append(f"{where}: the form controls were not read")
            continue
        if result["page"] == "settings":
            if not found["selects"]:
                problems.append(f"{where}: no list of Settings was read")
            if not found["rows"]:
                problems.append(f"{where}: no row of Settings was read")
            if look.startswith("gates") and (not found.get("swatches") or len(found["accents"]) != GATES_ACCENTS):
                problems.append(f"{where}: {len(found['accents'])} of Gates' {GATES_ACCENTS} colour buttons read "
                                f"(swatches {'drawn' if found.get('swatches') else 'not drawn'})")
        for s in found["selects"]:
            if s["left"] > 0.5 or s["right"] > 0.5:
                problems.append(f"{where}: the {s['key']} list runs {max(s['left'], s['right'])} px past its card ({s['w']} px wide)")
        for r in found["rows"]:
            if r["width"] < ROW_WORDS_MIN:
                problems.append(f"{where}: the {r['name']!r} row leaves its words {r['width']} px, under {ROW_WORDS_MIN}")
            if r["out"] > 0.5:
                problems.append(f"{where}: the words of the {r['name']!r} row run {r['out']} px past their column ({r['width']} px wide)")
        for a in found["accents"]:
            if abs(a["width"] - ACCENT_WIDTH) > 0.5:
                problems.append(f"{where}: Gates' {a['accent']} button is {a['width']} px wide, not {ACCENT_WIDTH}")
            if a["out"] > 0.5:
                problems.append(f"{where}: the words of Gates' {a['accent']} button ({a['text']!r}) run {a['out']} px past it")
            if a["lines"] > (1 if lang == "en" else 2):
                problems.append(f"{where}: the words of Gates' {a['accent']} button ({a['text']!r}) take {a['lines']} lines")
    return problems


def test_the_forms_judge_holds_each_list_and_each_of_gates_colour_buttons() -> None:
    """forms_problems, without a window (#100): lists inside their card and Gates' colour buttons ACCENT_WIDTH wide with their
    words inside, on one line in English and at most two outside it, pass; a list past its card, a squeezed button, words
    past their button and a third line each fail once; a result that did not read the controls fails, and so does a reading
    of Settings that judged nothing (#100's review): no list, no row, or in Gates not GATES_ACCENTS buttons or no swatches
    drawn. About reads no list and no row, and a look other than Gates no colour button. A row of settings that leaves its
    words under ROW_WORDS_MIN, or whose words leave their column, fails once each (#108: the Language row as it was)."""
    accent = {"accent": "teal", "text": "Teal", "width": 86.0, "out": 0, "lines": 1}
    select = {"key": "billing_day", "left": -10.0, "right": -4.5, "w": 150.0}
    row = {"name": "Language", "width": 340.0, "out": 0, "stack": True}

    def judge(lang: str = "pseudo", selects: list[dict[str, Any]] | None = None, accents: list[dict[str, Any]] | None = None,
              look: str = "gates-dark", swatches: bool = True, page: str = "settings", rows: list[dict[str, Any]] | None = None) -> list[str]:
        accents = [accent] + [dict(accent, accent=f"colour{i}") for i in range(GATES_ACCENTS - 1)] if accents is None else accents
        return forms_problems(look, lang, [{"page": page, "size": [720, 480], "forms": {
            "selects": [select] if selects is None else selects, "accents": accents, "swatches": swatches,
            "rows": [row] if rows is None else rows}}])

    assert judge() == [] and judge("en") == [] and judge(accents=[dict(accent, lines=2)] * GATES_ACCENTS) == []
    assert len(judge(selects=[dict(select, right=3.2)])) == 1 and "past its card" in judge(selects=[dict(select, left=1)])[0]
    squeezed = [dict(accent, width=50)] + [accent] * (GATES_ACCENTS - 1)
    assert len(judge(accents=squeezed)) == 1 and "50 px wide" in judge(accents=squeezed)[0]
    assert len(judge(accents=[dict(accent, out=2.5)] + [accent] * (GATES_ACCENTS - 1))) == 1
    assert len(judge(accents=[dict(accent, lines=3)] + [accent] * (GATES_ACCENTS - 1))) == 1
    assert len(judge("en", accents=[dict(accent, lines=2)] + [accent] * (GATES_ACCENTS - 1))) == 1
    assert forms_problems("en", "en", [{"page": "about", "size": [1200, 780]}]) == ["about 1200x780: the form controls were not read"]
    # a reading that judged nothing: Gates' Settings with no colour button (gates.js's swatches never came) or too few, no list
    assert judge(accents=[], swatches=False) == ["settings 720x480: 0 of Gates' 7 colour buttons read (swatches not drawn)"]
    assert len(judge("en", accents=[accent] * (GATES_ACCENTS - 1), look="gates-light")) == 1 and len(judge(swatches=False)) == 1
    assert judge(selects=[]) == ["settings 720x480: no list of Settings was read"]
    assert judge(accents=[], swatches=False, look="nostromo") == [] and judge(selects=[], accents=[], rows=[], page="about") == []
    assert judge(rows=[]) == ["settings 720x480: no row of Settings was read"]
    assert judge("en", rows=[dict(row, width=64.1, stack=False)]) == ["settings 720x480: the 'Language' row leaves its words 64.1 px, under 96"]
    assert judge("fr", rows=[row, dict(row, out=9.4)]) == ["settings 720x480: the words of the 'Language' row run 9.4 px past their column (340.0 px wide)"]
    assert judge(rows=[dict(row, width=96.0, out=0.5, stack=False)]) == []
    checks = PAGE_CHECKS.read_text(encoding="utf-8")
    assert re.search(r"^var ACCENT_WIDTH = (\d+);$", checks, re.M).group(1) == str(ACCENT_WIDTH)
    assert re.search(r"^var GATES_ACCENTS = (\d+);$", checks, re.M).group(1) == str(GATES_ACCENTS)
    assert re.search(r"^var ROW_WORDS_MIN = (\d+);$", checks, re.M).group(1) == str(ROW_WORDS_MIN)
    variants = json.loads((Path(__file__).resolve().parents[1] / "usage_monitor" / "themes" / "gates.json").read_text(encoding="utf-8"))["variants"]
    assert len({variant["id"].rsplit("-", 1)[0] for variant in variants}) == GATES_ACCENTS
    assert "document.documentElement.hasAttribute('data-g-swatches')" in _PAGE_PROBE
    assert '"forms": steady(window, "formChecks()")' in _PAGE_PROBE
    gates = (Path(__file__).resolve().parents[1] / "usage_monitor" / "webui" / "themes" / "gates.css").read_text(encoding="utf-8")
    assert re.search(r"html\[data-g-swatches\] \.nm-variants \.nm-btn \{[^}]*width: %dpx;" % ACCENT_WIDTH, gates)


def forms_caps_problems(look: str, results: list[dict[str, Any]]) -> list[str]:
    """What Settings and About show in ``look`` (English) that is not today's English (#100): each page's regions (every card
    by its data-card, the parts above them, the status line) against the forms record's dev-instance view (the dev server is a
    dev instance), the dev server's own data (FORMS_DEV_DATA) read as the record's; each CSS_CAPS element shown in capitals over
    natural-case text in Nostromo, Night City and Edgerun and as stored in Gates, every selector asked for read and each a page
    always draws found (but CAPS_STATE_BOUND's and CAPS_STATE_BOUND_FORMS'), and the form pages' own ones never stored in
    capitals (the catalog's words are natural case: a word stored in capitals reads the same in a look that sets capitals); and
    on Settings the status lines written into its line (STATUS_LINES, as the catalog words them): each stored as that, which
    is the record's natural English (Gates' status line of the case, as the owner's change of #101 has Gates show it:
    GATES_STATUS_APPROVED), shown in capitals where the look sets them."""
    record = forms_record()
    strings = record["strings"]
    approved = json.loads(GATES_STATUS_APPROVED.read_text(encoding="utf-8"))["forms"]
    caps = look in CAPS_LOOKS
    own = {sel for sel, where in page_checks_css_caps() if where in FORM_PAGES}
    problems: list[str] = []

    def flat(text: str) -> str:                 # innerText breaks lines between blocks, textContent does not
        return re.sub(r"\s+", "", text)

    for result in results:
        page = result["page"]
        if not result["settled"]:
            problems.append(f"{page}: the page did not settle")
        want = record["views"][f"dev-instance|{look}|{page}"]
        regions = result["regions"] or {}
        for name, refs in want.items():
            got = regions.get(name)
            if got is None:
                problems.append(f"{page}: no region {name}")
                continue
            attrs = json.dumps([[key, FORMS_DEV_DATA.get(value, value)] for key, value in got["attrs"]], ensure_ascii=False,
                               separators=(",", ":"))
            text = added_themes.without(name, got["text"], all_shown=False)      # the themes the record does not know
            if text != strings[refs[0]]:
                problems.append(f"{page}: {name} shows {text[:300]!r}, the record {strings[refs[0]][:300]!r}")
            if attrs != strings[refs[1]]:
                problems.append(f"{page}: {name}'s attributes {attrs[:300]}, the record {strings[refs[1]][:300]}")
        problems += [f"{page}: a region the record does not have: {name}" for name in sorted(set(regions) - set(want))]
        sels, found = result.get("sels") or [], result.get("caps")
        if not sels or found is None or len(found) != len(sels):
            problems.append(f"{page}: the capitals of {0 if found is None else len(found)} of {len(sels)} CSS_CAPS selectors read")
        else:
            problems += [f"{page}: no {sel} on the page" for sel, items in zip(sels, found)
                         if not items and not re.search(CAPS_STATE_BOUND, sel) and not re.search(CAPS_STATE_BOUND_FORMS, sel)]
        for item in (i for found in result["caps"] or [] for i in found if not i["hidden"]):
            shown, stored = flat(item["shown"]), flat(item["stored"])
            wrong = (item["tt"] != "uppercase" or shown != stored.upper()) if caps else (item["tt"] != "none" or shown != stored)
            if wrong:
                problems.append(f"{page}: {item['sel']} shows {item['shown']!r} ({item['tt']}), stores {item['stored']!r}")
            if item["sel"] in own and stored != stored.lower() and stored == stored.upper():
                problems.append(f"{page}: {item['sel']} is stored in capitals ({item['stored']!r})")
        if page != "settings":
            continue
        status = result.get("status") or {}
        lines, said = status.get("lines") or [], status.get("said") or []
        if not lines or len(said) != len(lines):
            problems.append(f"settings: {len(said)} of {len(lines)} status lines read")
        for line, got in zip(lines, said):
            gates = record["views"].get(f"{line['case']}|gates-dark|settings", {}).get("top:set-status")
            natural = strings[gates[0]] if gates else None
            if line["case"] in approved and natural == approved[line["case"]][0]:
                natural = approved[line["case"]][1]
            if got["stored"] != line["text"] or natural != line["text"]:
                problems.append(f"settings: the status line of {line['case']} stores {got['stored']!r}, the catalog's "
                                f"{line['text']!r} (the record's natural English {natural!r})")
            want_shown = line["text"].upper() if caps else line["text"]
            if flat(got["shown"]) != flat(want_shown):
                problems.append(f"settings: the status line of {line['case']} shows {got['shown']!r} (want {want_shown!r})")
    return problems


def test_the_forms_capitals_judge_holds_the_record_the_css_and_the_status_lines() -> None:
    """forms_caps_problems, without a window (#100): the record's dev-instance view of Settings and About, with every CSS_CAPS
    selector of the page read and the status lines written, passes in a look that sets capitals and in Gates, and so does the
    dev server's claude path where the record has its own (FORMS_DEV_DATA). A region that is not the record's, an element
    without its capitals, a form word stored in capitals, a status line stored in capitals, one shown in natural case in a
    look that sets capitals and one shown in capitals in Gates fail, each once; so does About with a version other than the
    record's (a VERSION bump the dev server would show unpinned: pin_record_version); a selector the page always draws with
    no element fails by name."""
    record = forms_record()
    strings = record["strings"]
    english = json.loads((Path(__file__).resolve().parents[1] / "usage_monitor" / "webui" / "i18n" / "en.json").read_text(encoding="utf-8"))
    lines = [{"case": "saved-show_floating", "text": english["settings.status.saved"].replace("{setting}", english["settings.setting.show_floating"])},
             {"case": "refresh-failed", "text": english["settings.status.refresh_failed"].replace("{reason}", "internal error")}]
    css_caps = page_checks_css_caps()

    def state_bound(sel: str) -> bool:
        return bool(re.search(CAPS_STATE_BOUND, sel) or re.search(CAPS_STATE_BOUND_FORMS, sel))

    def results(look: str) -> list[dict[str, Any]]:
        upper = look in CAPS_LOOKS
        out: list[dict[str, Any]] = []
        for page in FORM_PAGES:
            view = record["views"][f"dev-instance|{look}|{page}"]
            regions = {name: {"text": strings[refs[0]], "attrs": json.loads(strings[refs[1]])} for name, refs in view.items()}
            sels = [sel for sel, where in css_caps if where in ("*", page)]
            caps = [[] if state_bound(sel) else [{"sel": sel, "shown": "OFF" if upper else "Off", "stored": "Off",
                                                  "tt": "uppercase" if upper else "none", "hidden": False}] for sel in sels]
            out.append({"page": page, "settled": True, "regions": regions, "sels": sels, "caps": caps})
        out[0]["status"] = {"lines": lines, "said": [{"stored": line["text"], "shown": line["text"].upper() if upper else line["text"]}
                                                     for line in lines]}
        return out

    for look in LOOKS_98:
        assert forms_caps_problems(look, results(look)) == [], look
        # with the card and the fonts of each theme the record does not know, as the page shows them now
        later = results(look)
        for page, name, before in ((later[0], added_themes.PICKER, themes.get_theme("gates").tagline),
                                   (later[1], added_themes.FONTS, "Share Tech Mono")):
            region = page["regions"][name]
            assert region["text"].count(before) == 1, (look, name)
            region["text"] = region["text"].replace(before, before + "".join(added_themes.words(theme, name) for theme in added_themes.ADDED))
        assert forms_caps_problems(look, later) == [], look
    # the dev server's claude path, as the dev server shows it, is the record's
    guard = results("nostromo")
    attrs = guard[0]["regions"]["card:guard"]["attrs"]
    path = next(i for i, (key, value) in enumerate(attrs) if value == FORMS_DEV_DATA["C:\\Dev\\claude\\claude.exe"])
    attrs[path] = [attrs[path][0], "C:\\Dev\\claude\\claude.exe"]
    assert forms_caps_problems("nostromo", guard) == []
    broken = results("nostromo")
    broken[0]["regions"]["card:widgets"]["text"] += "!"
    broken[1]["caps"][[i for i, items in enumerate(broken[1]["caps"]) if items][0]][0]["tt"] = "none"
    own = next(i for i, sel in enumerate(broken[0]["sels"]) if sel == "#main .nm-toggle .lbl")
    broken[0]["caps"][own][0].update(stored="OFF")
    broken[0]["status"]["said"][1] = {"stored": lines[1]["text"].upper(), "shown": lines[1]["text"].upper()}
    found = forms_caps_problems("nostromo", broken)
    assert len(found) == 4, found
    assert "card:widgets" in found[0] and "stored in capitals" in found[1] and "refresh-failed" in found[2], found
    assert found[3].startswith("about: ") and "(none)" in found[3], found
    gates = results("gates-light")
    gates[0]["status"]["said"][0] = {"stored": lines[0]["text"], "shown": lines[0]["text"].upper()}
    found = forms_caps_problems("gates-light", gates)
    assert len(found) == 1 and "saved-show_floating" in found[0] and "shows" in found[0], found
    caps_look = results("nostromo")
    caps_look[0]["status"]["said"][0] = {"stored": lines[0]["text"], "shown": lines[0]["text"]}
    found = forms_caps_problems("nostromo", caps_look)
    assert len(found) == 1 and "saved-show_floating" in found[0] and "shows" in found[0], found
    # About's version is the record's: a bumped one is a difference
    version = json.loads(PAGE_WORDS_INPUTS.read_text(encoding="utf-8"))["state"]["version"]
    bumped = results("nostromo")
    about = bumped[1]["regions"]["card:about-app"]
    assert f"VERSION {version}" in about["text"]
    about["text"] = about["text"].replace(f"VERSION {version}", "VERSION 9.9.9")
    found = forms_caps_problems("nostromo", bumped)
    assert len(found) == 1 and found[0].startswith("about: card:about-app shows") and "9.9.9" in found[0], found
    # #101: Gates' night_city card reads "Saved Night City" now (the owner's change: the record's "Saved night city" was
    # gates.js' lowering), so its catalog line written in is the record's natural English as approved; the old line is not
    night = results("gates-dark")
    line = {"case": "saved-theme-night_city", "text": english["settings.status.saved"].replace("{setting}", "Night City")}
    night[0]["status"] = {"lines": [line], "said": [{"stored": line["text"], "shown": line["text"]}]}
    assert forms_caps_problems("gates-dark", night) == []
    old_line = dict(line, text="Saved night city")
    night[0]["status"] = {"lines": [old_line], "said": [{"stored": old_line["text"], "shown": old_line["text"]}]}
    found = forms_caps_problems("gates-dark", night)
    assert len(found) == 1 and "'Saved Night City'" in found[0], found
    gone = results("gates-dark")
    gone[1]["caps"] = [[] for _ in gone[1]["sels"]]
    required = [sel for sel, where in css_caps if where in ("*", "about") and not state_bound(sel)]
    assert forms_caps_problems("gates-dark", gone) == [f"about: no {sel} on the page" for sel in required]
    assert {"#main .nm-authors span", "#about-version"} <= set(required)
    checks = PAGE_CHECKS.read_text(encoding="utf-8")
    assert json.loads(re.search(r'^var CAPS_STATE_BOUND_FORMS = ("[^"]*");$', checks, re.M).group(1)) == CAPS_STATE_BOUND_FORMS


def test_the_english_forms_test_holds_the_dev_servers_version_at_the_records(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#100's review: About shows the dev server's version, read from the repo's VERSION file, and the forms record holds its
    frozen inputs' (page_words_inputs.json), so a release's VERSION bump would fail the English real-web-view test in every
    look with no English changed. pin_record_version holds a dev server made after it at the inputs' version whatever VERSION
    says, and that test pins it before it makes its dev server."""
    (tmp_path / "VERSION").write_text("9.9.9\n", encoding="utf-8")
    monkeypatch.setattr(devserver.paths, "resource_dir", lambda: tmp_path)
    assert devserver._app_version() == "9.9.9"                     # what the dev server would show unpinned
    record = forms_record()
    version = pin_record_version(monkeypatch)
    assert version != "9.9.9" and any(f"VERSION {version} · DEV" in text for text in record["strings"])
    server, settings = devserver.make_server("normal", 0, settings_dir=tmp_path / "dev", clock=lambda: NOW)
    try:
        assert server._version == version
    finally:
        settings.close()
    source = inspect.getsource(test_settings_and_about_read_as_todays_english_in_the_real_web_view)
    assert 0 <= source.index("pin_record_version(monkeypatch)") < source.index("held_server(")


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_settings_about_and_the_help_overflow_nothing_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                          look: str, lang: str) -> None:
    """#100: on Settings, About and the sign-in help (on Limits), in the header, the nav and the page, nothing runs past its room
    at the three windows (measure(), chips(), overflow_problems, as the other pages' overflow tests judge them), and no list or
    colour button of Settings either (formChecks(), forms_problems: each list inside its card; each of Gates' colour buttons
    ACCENT_WIDTH wide, its words inside it, on two lines at most outside English). The dev server's views of FORM_VIEWS: Settings
    and About in the normal scenario, Settings with the guard holding, and the help with no sign-in, an expired one and a
    refused one. English has exactly its own known overflows there (OVERFLOW_RECORD: Night City's and Edgerun's heading on each
    page); outside English a longer line wraps (#98's owner question 1, as decided), and nothing is cut."""
    results: list[dict[str, Any]] = []
    for scenario, pages in FORM_VIEWS:
        server, settings = held_server(tmp_path / scenario, monkeypatch, look, lang, scenario=scenario)
        server.start()
        try:
            results += run_page_probe(server, tmp_path / scenario, "overflow", OVERFLOW_SIZES, pages, timeout=300)
        finally:
            server.stop()
            settings.close()
    assert len(results) == sum(len(pages) for _, pages in FORM_VIEWS) * len(OVERFLOW_SIZES)
    assert all(result["measured"]["lang"] == lang for result in results)
    problems = overflow_problems(look, lang, results) + forms_problems(look, lang, results)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20])


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_settings_and_about_read_as_todays_english_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                         look: str) -> None:
    """#100 moved Settings', the guard card's, the theme picker's, the sign-in help's and About's words into the catalog in
    natural case, their capitals from each look's stylesheet (four new rules: the switches' words in Nostromo and Night City,
    the guard card's rows and About's authors line in Nostromo). In WebView2, in English (the static cascade check,
    tests/css_case.js, runs no browser): the dev server's Settings and About, the
    guard armed as the forms record's world arms it (devserver.GUARD_SETTINGS), equal the forms record's dev-instance view
    region by region, every card (no time in them, so in any time zone); every element of CSS_CAPS shows capitals over
    natural-case text in Nostromo, Night City and Edgerun, and what it stores in Gates, and no form word is stored in
    capitals; each of STATUS_LINES, written into Settings' line, is stored as the record's natural English and shown in
    capitals where the look sets them (forms_caps_problems). The live page only: the states it does not draw (the guard holding,
    each setup answer, every status line, About's supporters' answers, the help's buttons) are read in a browser by the
    headless stand-in's caps step (tests/browser/page_probe.js). The dev server's version is the record's (pin_record_version),
    and it offers English alone, as the app did when the record was made (no Language row, #107)."""
    pin_record_version(monkeypatch)
    monkeypatch.setenv(i18n.DEV_OFFER_ENV, "en")
    server, settings = held_server(tmp_path, monkeypatch, look, "en")
    server.apply_settings(devserver.GUARD_SETTINGS)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "forms", [[1200, 780]], FORM_PAGES)
    finally:
        server.stop()
        settings.close()
    assert [result["page"] for result in results] == FORM_PAGES
    problems = forms_caps_problems(look, results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


GUARD_WORD_LETTERS = 160                                             # page_checks.js's GUARD_WORD: longer than any box's line


def guard_stress_problems(results: list[dict[str, Any]]) -> list[str]:
    """What guardStress() (tests/browser/page_checks.js, #102) found in ``results`` (Settings at each size): a box of the guard
    card (a note, a refusal) whose one long word runs past the box or past the card at either side, or takes one line (the word,
    longer than any box's line, did not break: the box was not written, or it held the word whole, and judged nothing). A result
    that read no guard card is one too, and so is a reading with no note or no refusal in it (it judged nothing of that kind)."""
    problems = []
    for result in results:
        where = f"{result['page']} {'%dx%d' % tuple(result['size'])}"
        boxes = result.get("stress")
        if boxes is None:
            problems.append(f"{where}: no guard card was read")
            continue
        for kind in ("callout", "error"):
            if not any(box["box"] == kind for box in boxes):
                problems.append(f"{where}: no {kind} box was read")
        for box in boxes:
            if box["out"] > 0.5 or box["card"] > 0.5:
                problems.append(f"{where}: one long word in a guard {box['box']} box{' (made for the reading)' if box['made'] else ''} "
                                f"runs {box['out']} px past it and {box['card']} px past the card")
            elif box["lines"] < 2:
                problems.append(f"{where}: one long word in a guard {box['box']} box takes {box['lines']} line: it did not break")
    return problems


def test_the_guard_stress_judge_finds_a_word_past_its_box() -> None:
    """guard_stress_problems, without a window (#102): every box with its word inside, broken over lines, passes; a word past its
    box or past the card, or on one line, fails once per box; a reading of no card, or one without a note or a refusal, fails. The word is page_checks.js's
    GUARD_WORD (one word, GUARD_WORD_LETTERS letters), the probe reads it in its "guard" mode, and each look's sheet breaks a
    longer word in both kinds outside English."""
    fits = [{"box": "callout", "made": False, "out": 0, "card": 0, "lines": 3}, {"box": "error", "made": True, "out": 0.4, "card": 0, "lines": 2}]

    def judge(boxes: list[dict[str, Any]] | None) -> list[str]:
        return guard_stress_problems([{"page": "settings", "size": [720, 480], "stress": boxes}])

    assert judge(fits) == []
    assert len(judge([dict(fits[0], out=37.5, card=12.0), fits[1]])) == 1 and "37.5 px past it" in judge([dict(fits[0], out=37.5), fits[1]])[0]
    assert len(judge([fits[0], dict(fits[1], card=3)])) == 1 and "(made for the reading)" in judge([fits[0], dict(fits[1], card=3)])[0]
    assert judge([fits[0], dict(fits[1], lines=1)]) == ["settings 720x480: one long word in a guard error box takes 1 line: it did not break"]
    assert judge(None) == ["settings 720x480: no guard card was read"]
    assert judge(fits[:1]) == ["settings 720x480: no error box was read"] and judge([]) == [
        "settings 720x480: no callout box was read", "settings 720x480: no error box was read"]
    checks = PAGE_CHECKS.read_text(encoding="utf-8")
    word = json.loads(re.search(r'^var GUARD_WORD = ("[^"]*");$', checks, re.M).group(1))
    assert len(word) == GUARD_WORD_LETTERS and word.isalpha()
    assert '"stress": steady(window, "guardStress(GUARD_WORD)")' in _PAGE_PROBE
    for theme_id in added_themes.with_file(".css"):
        sheet = (Path(__file__).resolve().parents[1] / "usage_monitor" / "webui" / "themes" / f"{theme_id}.css").read_text(encoding="utf-8")
        assert re.search(r"^:root:not\(:lang\(en\)\) :is\(\.nm-callout, \.nm-error\) \{ overflow-wrap: break-word; \}", sheet, re.M), theme_id


@ui_only
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_guard_boxes_break_a_long_word_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, look: str) -> None:
    """#102: Python's setup lines are in the page's language in the guard card's boxes (its notes and its refusals), and a
    language may hold a word longer than a box's line. In WebView2, outside English (the pseudo-locale), the dev server's guard
    scenario, Settings at the three windows: each box written as one word of GUARD_WORD_LETTERS letters, longer than its line,
    keeps it inside the box and the card (guard_stress_problems: #98's rule, wrap first: the word breaks)."""
    server, settings = held_server(tmp_path, monkeypatch, look, "pseudo", scenario="guard")
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "guard", OVERFLOW_SIZES, ["settings"])
    finally:
        server.stop()
        settings.close()
    assert len(results) == len(OVERFLOW_SIZES) and all(result["lang"] == "pseudo" for result in results), results
    problems = guard_stress_problems(results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


# ── #123: Settings' status line stays in view (real web view) ─────────────────────

# English's status line as the code at c07f51d drew it (tests/browser/page_probe.js --steps pin --record-pin; test_webui.py
# holds the file to its sha256): the empty line's style and attributes, the saved line's words and where they sit in its slot.
STATUS_LINE_RECORD = Path(__file__).resolve().parent / "fixtures" / "status_line_english.json"
PIN_LONG_LINES = 4                                                   # the long line: the catalog's "Not saved: {reason}"


def status_pin_bar_problems(where: str, at: str, r: dict[str, Any]) -> list[str]:
    """The bar at one reading (page_probe.js's judgePinBar): on #main's bottom edge (1 px), as much room under its words as
    #main's bottom padding (1 px: critic 1, a bar that shrank under its words), its words inside it, the line drawn at three
    points of its box, and nothing of #main drawn over it or raised into its layer (critic 9)."""
    problems = []
    if abs(r["gap"]) > 1:
        problems.append(f"{where}: at the {at} the line's box ends {r['gap']} px above #main's bottom edge")
    if r["room"] is None or r["room"] < r["padBottom"] - 1:
        problems.append(f"{where}: at the {at} {r['room']} px under the line's words, #main's bottom padding {r['padBottom']} px")
    if r["words"] and r["words"]["top"] < r["box"]["top"] - 0.5:
        problems.append(f"{where}: at the {at} the line's words start above its box")
    over = [h["at"] for h in r.get("hits") or [] if not h["on"]]
    if over:
        problems.append(f"{where}: at the {at} {', '.join(over)} drawn over the line")
    seen = r.get("over")
    if not seen:
        problems.append(f"{where}: at the {at} nothing read of what is drawn over the line")
    elif seen["over"] or seen["raised"]:
        problems.append(f"{where}: at the {at} drawn over the line: {', '.join(seen['over'] + seen['raised'])}")
    return problems


def status_pin_tab_problems(where: str, what: str, t: dict[str, Any] | None) -> tuple[list[str], list[str]]:
    """A control scrolled under the bar, then focused as Tab does (page_probe.js's judgePinTab): it stays clear of the bar and
    in #main's visible part. Where every control is taller than the room between #main's top and the bar (a long line in a
    small window at a high scaling), nothing can be kept clear: a note, not a problem."""
    if not t or not t.get("found"):
        if t and t.get("tried") and t.get("skipped") == t["tried"]:
            return [], [f"{where}: Tab{what}: no control fits between #main's top and the line's box"]
        return [f"{where}: Tab{what}: no control could be scrolled under the line's box"], []
    a = t.get("after")
    if not a or not a["focused"]:
        return [f"{where}: Tab{what}: nothing in #main took the focus"], []
    if not a["clear"] or not a["inView"]:
        side = "above #main's visible part" if a["clear"] else "under the line"
        return [f"{where}: Tab{what}: {a['key']} focused {side} (its box {a['top']}-{a['bottom']} px, the line's top {a['barTop']} px)"], []
    return [], []


def status_pin_clear_problems(where: str, empty: dict[str, Any], c: dict[str, Any]) -> list[str]:
    """The owner's answer to Q1 (page_probe.js's judgePinClear): with the page's clock moved on a second at a time, the line
    still shows after 5 s and is gone after 6 to 10 s (its count looks every half second, a slow look counting a second at
    most), and the page is the empty page again (the line's words, style, class and
    lang, its height, the page's height, the cards, #main's scroll padding), with no animation or transition as it clears.
    While it showed, #main's scroll padding cleared the bar (critic 2)."""
    shown, after = c["shown"], c["after"]
    problems = []
    pad = re.fullmatch(r"([\d.]+)px", str(shown["scrollPadBottom"]))                    # auto: none
    if (float(pad.group(1)) if pad else 0) < shown["box"]["h"]:
        problems.append(f"{where}: #main's scroll padding {shown['scrollPadBottom']} with a {shown['box']['h']} px bar")
    if not c["at5"]:
        problems.append(f"{where}: the line cleared before 5 s")
    if after["stored"] != "":
        return problems + [f"{where}: the line still shows {after['stored']!r} after {c['ticks']} s"]
    if not 6 <= c["ticks"] <= 10:
        problems.append(f"{where}: the line cleared after {c['ticks']} s, not 6")
    for key in ("cls", "lang", "role", "live", "scrollHeight", "scrollPadBottom"):
        if after[key] != empty[key]:
            problems.append(f"{where}: after the clear the {key} is {after[key]!r}, the empty page's {empty[key]!r}")
    problems += [f"{where}: after the clear the line's {p} is {after['style'][p]}, the empty line's {v}"
                 for p, v in empty["style"].items() if after["style"][p] != v]
    if abs(after["box"]["h"] - empty["box"]["h"]) > 0.5 or abs(after["lastCard"] - empty["lastCard"]) > 0.5:
        problems.append(f"{where}: after the clear the line is {after['box']['h']} px and the lowest card ends at {after['lastCard']} px")
    if after["fx"][len(shown["fx"]):]:
        problems.append(f"{where}: the line moved as it cleared: {after['fx'][len(shown['fx']):]}")
    return problems


def status_pin_foot_problems(where: str, f: dict[str, Any]) -> list[str]:
    """#123's review (page_probe.js's judgePinFoot, as a real web view can do it): a switch scrolled to #main's visible foot
    with no line showing, focused and changed (click(), the focus kept): once its line is written, the switch is clear of the
    bar and in view, drawn at its box's centre, changed, and keeps the focus."""
    if not f.get("found"):
        return [f"{where}: no switch could be scrolled to #main's foot"]
    a = f.get("after") or {}
    if not f.get("saved") or not a.get("stored"):
        return [f"{where}: no line after {f['key']} was changed"]
    problems = []
    if not a["clear"] or not a["inView"]:
        problems.append(f"{where}: {f['key']} {'above the visible part' if a['clear'] else 'under the line'} after its change (its "
                        f"switch {a['top']}-{a['bottom']} px, the line's top {a['barTop']} px)")
    if not a["onBox"]:
        problems.append(f"{where}: {a['hit']} drawn at the centre of {f['key']}'s box after its change")
    if a["checked"] == f["checked"]:
        problems.append(f"{where}: {f['key']} not changed")
    if not a["focused"]:
        problems.append(f"{where}: {f['key']} lost the focus")
    return problems


def status_pin_problems(look: str, lang: str, results: list[dict[str, Any]], record: dict[str, Any],
                        notes: list[str] | None = None) -> list[str]:
    """What the "pin" probe read of Settings' status line (#123; page_probe.js's pin step judges the same readings): before a
    change the line is today's (English: its style, lang and attributes the record's view at this window and scaling, or at
    100 % where the record has none); at the page's top and middle a saved line's words are in #main's visible part and its bar
    sits on the bottom edge with its room; at the end nothing is covered, the cards and the page's height are the empty
    page's (1 px; 2 px either way, critic 1), the words start where today's sit in the slot (1 px, the record's view at this
    scaling); its words, case and attributes are today's; nothing moved as it was written; Tab keeps a control clear of the
    bar, with one line and with a 4-line line; then the line clears (status_pin_clear_problems). A probe that read nothing is a
    problem too."""
    problems: list[str] = []
    views = [r for r in results if "empty" in r]
    clears = [r["clear"] for r in results if "clear" in r]
    if len(views) != len(OVERFLOW_SIZES) or len(clears) != 1:
        return [f"{look} {lang}: the probe read {len(views)} sizes and {len(clears)} clears"]
    for v in views:
        e = v["empty"]
        scale = round(100 * (e or {}).get("dpr", 1))
        size = "%dx%d" % tuple(v["size"])
        where = f"{look} {lang} {size} at {scale} %"
        want = record["views"].get(f"{look}|{size}|{scale}")
        today = want or record["views"][f"{look}|{size}|100"]
        style_want = today["empty"]
        if not e or not all(v.get(k) for k in ("top", "middle", "end", "longTop")):
            problems.append(f"{where}: the probe read no line")
            continue
        if not all(v["saved"]):
            problems.append(f"{where}: a save did not end in its line")
        if e["stored"] != "":
            problems.append(f"{where}: the line shows {e['stored']!r} before any change")
        for key in ("role", "live", "cls"):
            if e[key] != style_want[key]:
                problems.append(f"{where}: the empty line's {key} is {e[key]}, today's {style_want[key]}")
        if lang == "en":
            problems += [f"{where}: the empty line's {p} is {e['style'][p]}, today's {value}"
                         for p, value in style_want["style"].items() if e["style"][p] != value]
            if e["lang"] != style_want["lang"]:
                problems.append(f"{where}: the empty line's lang is {e['lang']}, today's {style_want['lang']}")
        for at in ("top", "middle"):
            r = v[at]
            if not r["words"]:
                problems.append(f"{where}: no words in the line at the {at}")
                continue
            if not r["inView"]:
                problems.append(f"{where}: out of view at the {at} of the page (its words {r['words']['top']}-{r['words']['bottom']} px, "
                                f"#main shows {r['visTop']}-{r['visBottom']} px)")
            problems += status_pin_bar_problems(where, at, r)
        if v["top"]["alpha"] < 1:
            problems.append(f"{where}: the line's background is not opaque ({v['top']['style']['background-color']})")
        end = v["end"]
        if end["words"]:
            problems += status_pin_bar_problems(where, "end", end)
            if end["covered"]:
                problems.append(f"{where}: at the end the line covers {', '.join(end['covered'])}")
            if abs(end["lastCard"] - e["lastCard"]) > 1:
                problems.append(f"{where}: the cards moved: the lowest ends at {end['lastCard']} px with a line, {e['lastCard']} px without")
            taller = end["scrollHeight"] - e["scrollHeight"]
            if abs(taller) > 2:
                problems.append(f"{where}: the page is {abs(taller)} px {'taller' if taller > 0 else 'shorter'} with a line")
            in_slot = round(end["words"]["inTop"] - e["box"]["inTop"], 2)
            if want and abs(in_slot - want["shown"]["words"]["inSlot"]) > 1:
                problems.append(f"{where}: at the end the line's words start {in_slot} px into its empty slot, today's "
                                f"{want['shown']['words']['inSlot']} px")
        if lang == "en":
            problems += [f"{where}: the saved line's {k} is {v['top'][k]!r}, today's {today['shown'][k]!r}"
                         for k in ("stored", "shown", "cls", "lang", "lines") if v["top"][k] != today["shown"][k]]
        if v["top"]["role"] != "status" or v["top"]["live"] != "polite":
            problems.append(f"{where}: the saved line's role {v['top']['role']}, aria-live {v['top']['live']}")
        if v["top"]["fx"]:
            problems.append(f"{where}: the line moved when written: {', '.join(v['top']['fx'])}")
        found, noted = status_pin_tab_problems(where, "", v["tab"])
        problems += found
        long = v["longTop"]
        lines = (v.get("long") or {}).get("lines", 0)
        if lines < PIN_LONG_LINES:
            noted.append(f"{where}: the long line took {lines} lines")
        if not long["words"] or not long["inView"]:
            problems.append(f"{where}: a {lines}-line line runs out of view at the top")
        else:
            problems += status_pin_bar_problems(where, f"top with a {lines}-line line", long)
        found, more = status_pin_tab_problems(where, f" with a {lines}-line line", v["longTab"])
        problems += found
        if notes is not None:
            notes += noted + more
    first = views[0]["empty"]
    if first:
        problems += status_pin_clear_problems(f"{look} {lang} {'%dx%d' % tuple(clears[0]['size'])}: the clear", first, clears[0])
    foots = [r["foot"] for r in results if "foot" in r]
    if len(foots) != 1:
        return problems + [f"{look} {lang}: the probe read {len(foots)} changes at the foot"]
    return problems + status_pin_foot_problems(f"{look} {lang} {'%dx%d' % tuple(clears[0]['size'])}: the foot", foots[0])


def status_pin_reading(**changes: Any) -> dict[str, Any]:
    """A made-up statusPin() reading of a saved line that passes (nostromo, the default window at 100 %), with changes."""
    r: dict[str, Any] = {
        "vw": 1184, "vh": 741, "dpr": 1, "scrollTop": 0, "scrollHeight": 2998, "clientHeight": 620, "visTop": 104, "visBottom": 724,
        "padBottom": 12, "scrollPadBottom": "42px", "box": {"top": 690.61, "bottom": 724, "left": 222, "right": 1160, "h": 33.39,
                                                             "inTop": 586.61, "inBottom": 620},
        "words": {"top": 697, "bottom": 712, "h": 15, "inTop": 593, "inBottom": 608}, "lines": 1, "lastCard": 400,
        "inView": True, "gap": 0, "room": 12, "style": {}, "alpha": 1, "role": "status", "live": "polite", "cls": "nm-status",
        "lang": None, "stored": "Saved float text fx", "shown": "SAVED FLOAT TEXT FX",
        "hits": [{"on": True, "at": "#set-status"}] * 3, "covered": [], "fx": [], "over": {"over": [], "raised": []}}
    r.update(changes)
    return r


def test_the_status_pin_judge_finds_a_line_out_of_view() -> None:
    """status_pin_problems, without a window (#123): a good reading passes; each of the line out of view at the top or the
    middle, a gap under the bar over 1 px, no room under its words (critic 1), another element hit over the bar, a decoration
    drawn over it or raised into its layer (critic 9), its words moved at the end, the page taller or shorter by over 2 px
    (critic 1), the cards moved, the empty line's style not the record's (English), the bar not opaque, a long line past the
    bar, a Tab target under the bar or above the page or none found, an animation seen, its words or case or role changed,
    the clear late, early or leaving another page than the empty one, and a switch changed at #main's foot left under the bar,
    drawn over, unchanged or without the focus (#123's review): one problem each. A reading of no line fails, and a Tab with
    no control that fits above the bar is a note."""
    record = json.loads(STATUS_LINE_RECORD.read_text(encoding="utf-8"))
    view = record["views"]["nostromo|1200x780|100"]
    end_words = {"top": 697, "bottom": 712, "h": 15, "inTop": 2965 + view["shown"]["words"]["inSlot"], "inBottom": 2980}
    empty = status_pin_reading(stored="", shown="", words=None, lines=0, box={"top": 760, "bottom": 774, "left": 222, "right": 1160,
                               "h": 14, "inTop": 2965, "inBottom": 2979}, scrollHeight=2996, scrollPadBottom="auto",
                               style=dict(view["empty"]["style"]), gap=-50, room=None, alpha=0)
    tab = {"found": True, "key": "show_taskbar", "tried": 9, "skipped": 0,
           "after": {"focused": True, "same": True, "key": "show_taskbar", "top": 600, "bottom": 640, "barTop": 690.6, "visTop": 104,
                     "clear": True, "inView": True}}
    shown_style = dict(view["empty"]["style"], position="sticky")

    def good() -> list[dict[str, Any]]:
        views = [{"size": size, "settled": True, "saved": [True, True], "empty": dict(empty),
                  "top": status_pin_reading(style=shown_style), "middle": status_pin_reading(style=shown_style),
                  "end": status_pin_reading(style=shown_style, scrollHeight=2998, words=dict(end_words), lastCard=400),
                  "tab": dict(tab), "long": {"lines": 4, "repeats": 2, "text": "Not saved: …"},
                  "longTop": status_pin_reading(style=shown_style, lines=4), "longTab": dict(tab)} for size in OVERFLOW_SIZES]
        for v in views:
            v["empty"]["lastCard"] = 400
        clear = {"size": OVERFLOW_SIZES[0], "ticks": 7, "at5": "Saved float text fx", "shown": status_pin_reading(fx=[]),
                 "after": dict(empty, fx=[])}
        foot = {"found": True, "key": "taskbar_text_fx", "checked": True, "saved": True,
                "after": {"key": "taskbar_text_fx", "top": 670, "bottom": 690, "barTop": 698, "clear": True, "inView": True,
                          "onBox": True, "hit": "span.box", "focused": True, "checked": False, "stored": "Saved taskbar text fx"}}
        return json.loads(json.dumps([*views, {"clear": clear}, {"foot": foot}]))  # each reading its own

    def judge(results: list[dict[str, Any]], lang: str = "en") -> list[str]:
        sizes = {"1200x780", "1060x640", "720x480"}
        shown = {size: record["views"][f"nostromo|{size}|100"] for size in sizes}
        made = {"views": {**record["views"], **{f"nostromo|{s}|100": dict(shown[s], empty=dict(shown[s]["empty"], style=view["empty"]["style"]))
                                                 for s in sizes}}}
        return status_pin_problems("nostromo", lang, results, made)

    assert judge(good()) == []

    def bad(change: Any, lang: str = "en") -> list[str]:
        results = good()
        change(results)
        return judge(results, lang)

    one = [
        ("out of view at the top", lambda rs: rs[0]["top"].update(inView=False)),
        ("ends 3 px above", lambda rs: rs[0]["middle"].update(gap=3)),
        ("under the line's words", lambda rs: rs[0]["top"].update(room=0.6)),
        ("div.nm-card drawn over the line", lambda rs: rs[0]["top"].update(hits=[{"on": False, "at": "div.nm-card"}] * 3)),
        ("drawn over the line: section.nm-card::after z-index 3",
         lambda rs: rs[0]["middle"].update(over={"over": [], "raised": ["section.nm-card::after z-index 3"]})),
        ("into its empty slot", lambda rs: rs[0]["end"]["words"].update(inTop=2972)),
        ("16 px shorter with a line", lambda rs: rs[0]["end"].update(scrollHeight=2980)),
        ("4 px taller with a line", lambda rs: rs[0]["end"].update(scrollHeight=3000)),
        ("the cards moved", lambda rs: rs[0]["end"].update(lastCard=404)),
        ("the empty line's position is sticky", lambda rs: rs[1]["empty"]["style"].update(position="sticky")),
        ("not opaque", lambda rs: rs[0]["top"].update(alpha=0.5)),
        ("runs out of view at the top", lambda rs: rs[0]["longTop"].update(inView=False)),
        ("focused under the line", lambda rs: rs[0]["longTab"]["after"].update(clear=False)),
        ("focused above #main's visible part", lambda rs: rs[0]["tab"]["after"].update(inView=False)),
        ("no control could be scrolled under", lambda rs: rs[0].update(tab={"found": False, "tried": 9, "skipped": 2})),
        ("moved when written", lambda rs: rs[0]["top"].update(fx=["transitionrun:opacity@set-status"])),
        ("the saved line's shown is", lambda rs: rs[0]["top"].update(shown="Saved float text fx")),
        ("aria-live off", lambda rs: rs[0]["top"].update(live="off")),
        ("still shows 'Saved float text fx' after 12 s", lambda rs: rs[3]["clear"].update(ticks=12, after=status_pin_reading())),
        ("cleared before 5 s", lambda rs: rs[3]["clear"].update(at5="")),
        ("cleared after 3 s", lambda rs: rs[3]["clear"].update(ticks=3)),
        ("the scrollHeight is 3010", lambda rs: rs[3]["clear"]["after"].update(scrollHeight=3010)),
        ("moved as it cleared", lambda rs: rs[3]["clear"]["after"].update(fx=["animationstart:fade@set-status"])),
        ("scroll padding 12px with a 33.39 px bar", lambda rs: rs[3]["clear"]["shown"].update(scrollPadBottom="12px")),
        ("scroll padding auto with a 33.39 px bar", lambda rs: rs[3]["clear"]["shown"].update(scrollPadBottom="auto")),
        ("taskbar_text_fx under the line after its change", lambda rs: rs[4]["foot"]["after"].update(clear=False, top=710, bottom=730)),
        ("#set-status drawn at the centre of taskbar_text_fx's box", lambda rs: rs[4]["foot"]["after"].update(onBox=False, hit="#set-status")),
        ("taskbar_text_fx not changed", lambda rs: rs[4]["foot"]["after"].update(checked=True)),
        ("taskbar_text_fx lost the focus", lambda rs: rs[4]["foot"]["after"].update(focused=False)),
        ("no switch could be scrolled to #main's foot", lambda rs: rs[4].update(foot={"found": False})),
        ("the probe read 0 changes at the foot", lambda rs: rs.pop(4)),
    ]
    for words, change in one:
        found = bad(change)
        assert len(found) == 1 and words in found[0], (words, found)
    # English's own: another language's empty style and saved words are not held to English's record
    assert bad(lambda rs: rs[1]["empty"]["style"].update(position="sticky"), "fr") == []
    assert bad(lambda rs: rs[0]["top"].update(shown="Saved float text fx"), "fr") == []
    assert judge([*good()[:2], good()[3]]) == ["nostromo en: the probe read 2 sizes and 1 clears"]
    assert any("the probe read no line" in p for p in bad(lambda rs: rs[0].update(top=None)))
    notes: list[str] = []
    fits = good()
    fits[2]["longTab"] = {"found": False, "tried": 41, "skipped": 41}
    assert status_pin_problems("nostromo", "fr", fits, record, notes) == [] and any("no control fits" in n for n in notes)
    assert 'MODE == "pin"' in _PAGE_PROBE and "statusPinClock(1000)" in _PAGE_PROBE and "statusPinFocus('focus')" in _PAGE_PROBE
    assert "statusPinFoot('focus')" in _PAGE_PROBE and "statusPinFoot('read')" in _PAGE_PROBE


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_settings_status_line_stays_in_view_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                 look: str, lang: str) -> None:
    """#123: in WebView2, at the three windows at the machine's display scaling, Settings' status line (a real save: the
    floating widget's text effect switched twice) stays in view at the page's top and middle as a bar on #main's bottom edge,
    sits where today's sat at the end, covers nothing there, moves no card and keeps the page's height; a control scrolled
    under it and focused as Tab does stays clear of it, with one line and with a 4-line line; it clears once the page's held
    clock has moved on 6 s, leaving the empty page (status_pin_problems); then a switch at #main's visible foot, changed with
    the focus on it, stays clear of the bar its line raises (#123's review). English's empty line is the record's
    (status_line_english.json), made while English was the only language offered: no Language row there (#107). The page's
    clock is held (held_server), so the line stays while it is read."""
    if lang == "en":
        monkeypatch.setenv(i18n.DEV_OFFER_ENV, "en")
    server, settings = held_server(tmp_path, monkeypatch, look, lang)
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "pin", OVERFLOW_SIZES, ["settings"], timeout=360)
    finally:
        server.stop()
        settings.close()
    notes: list[str] = []
    problems = status_pin_problems(look, lang, results, json.loads(STATUS_LINE_RECORD.read_text(encoding="utf-8")), notes)
    assert not problems, f"{look} in {lang}: " + "; ".join(problems[:20]) + (" | notes: " + "; ".join(notes) if notes else "")


# ── #101: the boots, the CSS words and Gates' tooltips (real web view) ────────────

BOOTS_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_words_english_boots.json"
BOOTS_B_RECORD = Path(__file__).resolve().parent / "fixtures" / "page_words_english_boots_b.json"      # #81: Overseer's, option B
CSS_WORDS_RECORD = Path(__file__).resolve().parent / "fixtures" / "css_words_english.json"
WORD_TOLERANCE = 0.5                                                 # px a word may run past its room (page_probe.js's)
# The CSS words a look draws in the words tests' views (page_checks.js' WORD_HOSTS' names): the critical scenario's cards (a
# critical and a warning chip), Settings' chosen theme, the update banner, the header's plate and the nav's heading. A field's
# error and a held chart are the stand-in's (it answers the page itself: tests/browser/page_probe.js, the words step).
WORDS_SEEN = {"night_city": {"chip", "active", "update", "brand", "nav-top", "nav-bottom"},
              "edgerun": {"chip", "active", "update", "brand", "nav-top", "nav-bottom"}}
WORDS_PAGES = ["overview", "limits", "settings"]
# Made-up French for night_city's two chips, two words each (never fr.json's, whose are one word each since #104): the
# French page's chips then hold the page's own words, which must keep one line (W6).
FRENCH_TEST_WORDS = {"page.night_city.chip.warn": "Limite proche", "page.night_city.chip.crit": "Limite atteinte"}
# English's month and weekday names in capitals, which Gates never shows in a tooltip since #101 (its own case, Q1)
CAPS_DATE_WORD = re.compile(r"\b(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC|MON|TUE|WED|THU|FRI|SAT|SUN)\b")


# The boots whose words follow the window (#81, option B: Overseer's dump has 20 rows on a tall big screen, 12 on a short
# one): held to their record in the default window only, where it was made.
SIZED_BOOTS = frozenset({"overseer"})
# #81 (option B): Overseer's prompt (.ov-b-ask) wraps in its 112 px column; four of its lines fit the access panel's 58 px row
# (tests/browser/page_probe.js's PROMPT_LINES)
PROMPT_LINES = 4


def boot_problems(look: str, lang: str, caught: dict[str, Any] | None, size: list[int] | None = None) -> list[str]:
    """What bootCaught() found wrong with ``look``'s boot: none caught (a boot the page did not play under reduced motion is
    the caller's to leave out, boots_played), another theme's, a word element run past its room, Overseer's prompt on more
    lines than its row holds (PROMPT_LINES), outside English night_city's
    heading and link name written long (the frame's stress) on one line or past their room, or the heading not written long,
    and in English its words as drawn not the boots record's (a boot of SIZED_BOOTS only in the default window)."""
    if not caught or not caught.get("installed"):
        return ["the boot catcher did not run"]
    frame = caught.get("frame")
    if not frame:
        return [f"no boot was caught (one began: {caught.get('began')}, reduced motion: {caught.get('reduced')})"]
    problems = []
    if frame["theme"] != WORDS_LOOKS[look].split("/")[0]:
        problems.append(f"the boot caught is {frame['theme']}'s")
    if not frame["words"]:
        problems.append("no word element of the boot was measured")
    problems += [f"the boot's {w['sel']} {w['text'][:60]!r} runs {w['past']} px past its room" for w in frame["words"]
                 if w["past"] > WORD_TOLERANCE]
    problems += [f"the boot's prompt {w['text'][:60]!r} takes {w['lines']} lines; {PROMPT_LINES} fit its row" for w in frame["words"]
                 if w["sel"] == ".ov-b-ask" and w["lines"] > PROMPT_LINES]
    if lang != "en":
        stress = frame.get("stress") or []
        problems += [f"the boot's {w['sel']} written long takes {w['lines']} line(s) and runs {w['past']} px past its room (it wraps "
                     f"inside it)" for w in stress if w["lines"] < 2 or w["past"] > WORD_TOLERANCE]
        if frame["theme"] == "night_city" and not any(w["sel"] == ".nc-b-title" for w in stress):
            problems.append("the boot's heading was not written long")
    if lang == "en" and (look not in SIZED_BOOTS or size in (None, OVERFLOW_SIZES[0])):
        boots = {**json.loads(BOOTS_RECORD.read_text(encoding="utf-8"))["boots"], **json.loads(BOOTS_B_RECORD.read_text(encoding="utf-8"))["boots"]}
        want = boots[look]["text"]
        if frame["text"] != want:
            problems.append(f"the boot reads {frame['text'][:200]!r}, the record {want[:200]!r}")
    return problems


def words_problems(look: str, lang: str, results: list[dict[str, Any]]) -> list[str]:
    """What the "words" mode found wrong: each boot (boot_problems); each CSS word drawn now whose widest word is wider than its
    room, whose host or box runs past (more than 1 px), or that takes more than one line where it keeps one (a chip, a plate);
    a word ``look`` draws that no page showed (WORDS_SEEN); outside English a warning or critical card of a page grid (the
    Overview's too since #118: metaRows reads it) whose note sits beside its name and chip (it takes a line of its own), or,
    in a look of WORDS_SEEN, no such card read;
    and in English each word of the CSS words record read as drawn (readWords) not the record's, in its text or its
    text-transform."""
    problems: list[str] = []
    seen: set[str] = set()
    rows = 0
    record = [w for w in json.loads(CSS_WORDS_RECORD.read_text(encoding="utf-8"))["words"] if w["look"] == look]
    for result in results:
        where = f"{result['page']} {'%dx%d' % tuple(result['size'])}"
        if result["page"] == "boot":
            problems += [f"{where}: {p}" for p in boot_problems(look, lang, result["caught"], result["size"])]
            continue
        if not result["settled"]:
            problems.append(f"{where}: the page did not settle")
        for w in result["hosts"] or []:
            seen.add(w["word"])
            what = f"{where}: {w['word']} {w['text']!r} ({w['at']})"
            if w["widest"] > w["room"] + WORD_TOLERANCE:
                problems.append(f"{what}: a word {w['widest']} px wide in {w['room']} px")
            if w["out"] > 1 or w["past"] > 1:
                problems.append(f"{what}: runs {w['out']} px past its host, its host {w['past']} px past the box")
            if w["one"] and w["lines"] is not None and w["lines"] > 1:
                problems.append(f"{what}: takes {w['lines']} lines (it keeps one)")
        for row in result.get("rows") or []:
            rows += 1
            if lang != "en" and not row["own"]:
                problems.append(f"{where}: {row['at']}'s note sits beside its name ({row['by']} px from its foot; it takes a line of "
                                f"its own)")
        if "drawn" in result and lang == "en":
            drawn = result["drawn"] or []
            if len(drawn) != len(record):
                problems.append(f"{where}: {len(drawn)} of the record's {len(record)} CSS words read")
            for want, got in zip(record, drawn):
                if (got["drawn"], got["case"]) != (want["drawn"], want["case"]):
                    problems.append(f"{where}: {want['selector']} draws {got['drawn']!r} ({got['case']}), the record "
                                    f"{want['drawn']!r} ({want['case']})")
    missing = sorted(WORDS_SEEN.get(look, set()) - seen)
    if missing:
        problems.append(f"never drawn: {', '.join(missing)}")
    if lang != "en" and look in WORDS_SEEN and not rows:
        problems.append("no warning or critical card's note read on a page grid")
    return problems


def boots_played(results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """The "words" mode's results less each boot the page did not play because it asks for reduced motion (none caught, and
    reduced), and whether one was left out: the CSS words are still judged, the boot is not."""
    unplayed = [r for r in results if r["page"] == "boot" and not (r["caught"] or {}).get("frame") and (r["caught"] or {}).get("reduced")]
    return [r for r in results if all(r is not u for u in unplayed)], bool(unplayed)


def gates_tips_problems(results: list[dict[str, Any]]) -> list[str]:
    """What the "tips" mode found wrong in Gates (#101, B2-4's rule in the real web view): a tooltip that does not show the
    item's own tip (data-tip, else data-tip-look, else aria-label, as charts.js' bind reads them); a dated tip (data-tip-look)
    whose words are not its aria-label's but for letter case; a tooltip with a month or weekday in English's capitals; a page
    with no item, or with none dated."""
    problems = []
    for result in results:
        page, tips = result["page"], result["tips"]
        if not result["settled"]:
            problems.append(f"{page}: the page did not settle")
        if not tips:
            problems.append(f"{page}: no chart item or tile read")
            continue
        if not any(tip["look"] for tip in tips):
            problems.append(f"{page}: no dated tip (data-tip-look)")
        for tip in tips:
            want = tip["tip"] or tip["look"] or tip["aria"] or ""
            if tip["shown"] != want:
                problems.append(f"{page}: the tooltip shows {tip['shown'][:120]!r}, the item's tip is {want[:120]!r}")
            elif tip["look"] and (tip["look"].lower() != (tip["aria"] or "").lower() or CAPS_DATE_WORD.search(tip["shown"])):
                problems.append(f"{page}: the tooltip {tip['shown'][:120]!r} is not its label {tip['aria'][:120]!r} in Gates' case")
    return problems


def one_case_problems(lang: str, results: list[dict[str, Any]]) -> list[str]:
    """What the "case" mode found wrong on a Gates page in another language (#101): a month or weekday name in capitals in
    #main, a page in another language than ``lang``, and Cost or History with no such name as Intl writes it (nothing read)."""
    problems = []
    for result in results:
        page, found = result["page"], result["case"] or {}
        if not result["settled"]:
            problems.append(f"{page}: the page did not settle")
        if found.get("lang") != lang:
            problems.append(f"{page}: the page is in {found.get('lang')!r}")
        if found.get("upper"):
            problems.append(f"{page}: {', '.join(found['upper'])} in capitals (Intl writes {', '.join(found.get('natural', [])) or 'none'})")
        if page in ("cost", "history") and not found.get("natural"):
            problems.append(f"{page}: no month or weekday name read")
    return problems


def test_the_words_judges_find_what_they_should() -> None:
    """The judges of #101's real-web-view tests, without a window: a boot as the record has it, CSS words inside their rooms and
    the record's words as drawn pass; a boot not caught, another's, one run past or with other words, a word too wide, past its
    box or on two lines, a look's word never drawn and a word drawn in other capitals fail, each once, and so does Overseer's
    prompt on more lines than its row holds (#81, option B). Outside English
    night_city's heading written long on one line or past its room, or not written long, a card's note beside its name (an
    Overview limit card's, as metaRows reads the Overview since #118), and no such card read fail, each once. A boot the
    page did not play under reduced motion is left out and the words are still
    judged (boots_played). The tooltip judge passes a dated tip shown in Gates' case and fails one that shows its label's
    capitals or another date's words; the one-case judge fails a capital month."""
    boots = json.loads(BOOTS_RECORD.read_text(encoding="utf-8"))["boots"]
    record = [w for w in json.loads(CSS_WORDS_RECORD.read_text(encoding="utf-8"))["words"] if w["look"] == "night_city"]

    def boot(**change: Any) -> dict[str, Any]:
        frame = {"theme": "night_city", "text": boots["night_city"]["text"],
                 "words": [{"sel": ".nc-b-title", "text": "JACKING IN", "lang": None, "lines": 1, "past": 0}],
                 "stress": [{"sel": ".nc-b-title", "lines": 4, "past": 0}, {"sel": ".nc-b-rev", "lines": 9, "past": 0}]}
        return {"page": "boot", "size": [1200, 780], "caught": {"installed": True, "began": True, "reduced": False,
                                                                  "frame": dict(frame, **change)}}

    def host(word: str, **change: Any) -> dict[str, Any]:
        return dict({"word": word, "at": "limit-session", "text": "WARN", "lines": 1, "one": word != "nav-top", "widest": 31,
                     "room": 31, "out": 0, "past": 0}, **change)

    def page(hosts: list[dict[str, Any]], drawn: list[dict[str, Any]] | None = None,
             rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        out = {"page": "overview", "size": [1200, 780], "settled": True, "hosts": hosts,
               "rows": [{"at": "limit-session", "own": True, "by": 2}] if rows is None else rows}
        if drawn is not None:
            out["drawn"] = drawn
        return out

    every = [host(word) for word in sorted(WORDS_SEEN["night_city"])]
    drawn = [{"drawn": w["drawn"], "case": w["case"]} for w in record]
    assert words_problems("night_city", "en", [boot(), page(every, drawn)]) == []
    hack = json.loads(BOOTS_B_RECORD.read_text(encoding="utf-8"))["boots"]["overseer"]["text"]             # #81
    assert words_problems("overseer", "en", [boot(theme="overseer", text=hack, stress=[])]) == []
    assert len(words_problems("overseer", "en", [boot(theme="overseer", text=hack.replace("CODE ACCEPTED", "ACCESS GRANTED"), stress=[])])) == 1
    short = boot(theme="overseer", text=hack[:400], stress=[])                       # 12 rows in a short window: its own dump
    assert words_problems("overseer", "en", [dict(short, size=[720, 480])]) == [] and len(words_problems("overseer", "en", [short])) == 1
    prompt = {"sel": ".ov-b-ask", "text": "ACCESS CODE REQUIRED", "lang": None, "lines": PROMPT_LINES, "past": 0}
    assert words_problems("overseer", "fr", [boot(theme="overseer", text="other", stress=[], words=[prompt])]) == []
    found = words_problems("overseer", "fr", [boot(theme="overseer", text="other", stress=[], words=[dict(prompt, lines=PROMPT_LINES + 1)])])
    assert len(found) == 1 and "fit its row" in found[0], found                   # #81: the prompt's lines
    assert words_problems("night_city", "fr", [boot(text="other"), page(every)]) == []      # English's record is English's
    found = words_problems("night_city", "en", [boot(text="JACKING IN"), page(every, drawn)])
    assert len(found) == 1 and "the record" in found[0], found
    assert len(words_problems("night_city", "en", [boot(theme="gates"), page(every)])) == 1
    assert len(words_problems("night_city", "en", [boot(words=[{"sel": ".ln", "text": "X", "lang": None, "lines": 2, "past": 3.5}]),
                                                    page(every)])) == 1
    caught = boot()
    caught["caught"]["frame"] = None
    assert ["boot 1200x780: no boot was caught (one began: True, reduced motion: False)"] == words_problems("night_city", "pseudo", [caught, page(every)])
    for change in ({"widest": 40}, {"out": 3}, {"past": 2}, {"lines": 2}):
        found = words_problems("night_city", "fr", [boot(), page([host("chip", **change), *every])])
        assert len(found) == 1, (change, found)
    assert words_problems("night_city", "fr", [boot(), page([host("nav-top", lines=2), *every])]) == []   # a heading may wrap
    assert words_problems("night_city", "fr", [boot(), page(every[1:])]) == [f"never drawn: {sorted(WORDS_SEEN['night_city'])[0]}"]
    natural = [dict(d) for d in drawn]
    natural[3]["drawn"] = natural[3]["drawn"].title()
    found = words_problems("night_city", "en", [boot(), page(every, natural)])
    assert len(found) == 1 and record[3]["selector"] in found[0], found
    # outside English: the heading written long wraps inside its room, a card's note has a line of its own (English: neither)
    for stress in ([{"sel": ".nc-b-title", "lines": 1, "past": 0}], [{"sel": ".nc-b-title", "lines": 3, "past": 2}],
                   [{"sel": ".nc-b-rev", "lines": 1, "past": 0}, {"sel": ".nc-b-title", "lines": 4, "past": 0}], []):
        assert len(words_problems("night_city", "pseudo", [boot(stress=stress), page(every)])) == 1, stress
        assert words_problems("night_city", "en", [boot(stress=stress), page(every, drawn)]) == []
    beside = [{"at": "limit-weekly", "own": False, "by": -16}]
    found = words_problems("edgerun", "fr", [page(every, rows=beside)])
    assert len(found) == 1 and "limit-weekly's note" in found[0], found
    assert words_problems("edgerun", "en", [page(every, rows=beside)]) == []
    assert words_problems("edgerun", "fr", [page(every, rows=[])]) == ["no warning or critical card's note read on a page grid"]
    assert words_problems("nostromo", "fr", [page([], rows=[])]) == []
    # a boot the page did not play under reduced motion is left out; the words are judged all the same
    reduced = boot()
    reduced["caught"].update(frame=None, reduced=True)
    kept, unplayed = boots_played([reduced, page([host("chip", widest=40), *every])])
    assert unplayed and [r["page"] for r in kept] == ["overview"]
    assert len(words_problems("night_city", "fr", kept)) == 1
    assert boots_played([caught, page(every)]) == ([caught, page(every)], False)     # with motion on, no boot is the judge's
    tips = [{"aria": "FRI, OCT 2: $1.20", "tip": None, "look": "Fri, Oct 2: $1.20", "shown": "Fri, Oct 2: $1.20"},
            {"aria": "Sonnet 4.5: 12%", "tip": None, "look": None, "shown": "Sonnet 4.5: 12%"}]
    assert gates_tips_problems([{"page": "overview", "settled": True, "tips": tips}]) == []
    shown = [dict(tips[0], shown=tips[0]["aria"]), tips[1]]
    assert len(gates_tips_problems([{"page": "overview", "settled": True, "tips": shown}])) == 1
    capitals = [dict(tips[0], look="FRI, OCT 2: $1.20", shown="FRI, OCT 2: $1.20"), tips[1]]
    assert len(gates_tips_problems([{"page": "overview", "settled": True, "tips": capitals}])) == 1
    other = [dict(tips[0], look="Sat, Oct 3: $1.20", shown="Sat, Oct 3: $1.20"), tips[1]]
    assert len(gates_tips_problems([{"page": "overview", "settled": True, "tips": other}])) == 1
    assert gates_tips_problems([{"page": "overview", "settled": True, "tips": tips[1:]}]) == ["overview: no dated tip (data-tip-look)"]
    case = {"lang": "fr", "natural": ["oct.", "nov."], "upper": []}
    assert one_case_problems("fr", [{"page": "cost", "settled": True, "case": case}]) == []
    assert len(one_case_problems("fr", [{"page": "cost", "settled": True, "case": dict(case, upper=["OCT."])}])) == 1
    assert len(one_case_problems("fr", [{"page": "history", "settled": True, "case": dict(case, natural=[])}])) == 1


def test_the_boot_catcher_holds_overseers_prompt_and_tries_to_their_own_rooms() -> None:
    """#81's review: catchBoot() (page_checks.js) measures a boot's word against the box that cuts it, else the whole overlay,
    and nothing cuts Overseer's prompt or TRIES: the prompt is printed on the metal in a 112 px column, its words wrapping
    there, and TRIES above the four lamps' 102 px. So a word wider than its column, or a TRIES far wider than the lamps (one of
    239 px ran 128 px over the knob group), passed the real-web-view words tests and the headless stand-in alike. The look's
    entry names their rooms: the prompt its own box (":self"), TRIES the lamps' row beside it, and a word is measured against
    its room's content box; a room it names that is not beside it fails the word. A reading of the source: the judges
    (words_problems here, bootView in page_probe.js) fail a word past its room, as test_the_words_judges_find_what_they_should
    holds; tests/test_webui.py's test_overseers_prompt_and_tries_fit_their_rooms_in_every_language holds today's words."""
    source = page_checks_function("catchBoot")
    entry = re.search(r'\["overseer", "\.ov-boot",.*?\]\], \[\]\]', source, re.S)
    assert entry and '[".ov-b-ask", ":self"]' in entry.group(0) and '[".ov-b-lbl", ".ov-b-lamps"]' in entry.group(0)
    assert re.search(r'entry\[1\] === ":self" \? el : el\.parentElement\.querySelector\(entry\[1\]\)', source)
    assert "var clip = inner(room || clipOf(el, panel));" in source and "past: 1e6" in source


def test_the_english_boots_are_read_at_the_records_version(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """#81's review: Overseer's hack prints the dev server's version in its first line (its state's, read from the repo's
    VERSION file), and its record holds the version of page_words.js' frozen inputs (page_words_inputs.json), so a release's
    VERSION bump would fail its English in the real web view and in the headless stand-in with no English changed, as About
    once did (#100's review). Both words tests pin the dev server's version at the inputs' before they make it, and the
    stand-in's words step starts its dev servers at it (tests/browser/page_probe.js, whose server takes the version it is
    given, or the repo's)."""
    held = json.loads(PAGE_WORDS_INPUTS.read_text(encoding="utf-8"))["state"]["version"]
    hack = json.loads(BOOTS_B_RECORD.read_text(encoding="utf-8"))["boots"]["overseer"]["text"]
    assert f"CLAUDE USAGE MONITOR V{held} " in hack
    (tmp_path / "VERSION").write_text("9.9.9\n", encoding="utf-8")
    monkeypatch.setattr(devserver.paths, "resource_dir", lambda: tmp_path)
    assert devserver._app_version() == "9.9.9" and pin_record_version(monkeypatch) == held and devserver._app_version() == held
    for test in (test_the_boots_and_css_words_read_as_todays_english_in_the_real_web_view,
                 test_the_boots_and_css_words_overflow_nothing_in_the_real_web_view):
        source = inspect.getsource(test)
        assert 0 <= source.index("pin_record_version(monkeypatch)") < source.index("held_server("), test.__name__
    stand_in = (PAGE_CHECKS.parent / "page_probe.js").read_text(encoding="utf-8")
    serve = re.search(r"^const SERVE = \[(.*?)\]\.join", stand_in, re.S | re.M).group(1)
    assert "'version = sys.argv[6] if len(sys.argv) > 6 else \"\"'," in serve and "'    devserver._app_version = lambda: version'," in serve
    assert serve.index("devserver._app_version = lambda: version") < serve.index("devserver.make_server(")
    words = stand_in[stand_in.index("if (STEPS.includes('words')) {"):]
    assert "startServer(scenario === 'update' ? 'normal' : scenario, lang, demo, '', INPUTS.state.version)" in words[:600]


def test_the_words_tests_serve_the_catcher_and_the_test_words(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The copy the words tests serve runs catchBoot() (page_checks.js' own, as written) before the page's scripts, and a French
    page there has FRENCH_TEST_WORDS for night_city's chips, in French capitals in the words sheet (i18n.page_css)."""
    server, settings = held_server(tmp_path, monkeypatch, "night_city", "fr", catch_boot=True, words={"fr": FRENCH_TEST_WORDS})
    server.start()
    try:
        page = request(server, "GET", "/")[2].decode("utf-8")
        status, _, script = request(server, "GET", "/static/boot-catch.js")
        sheet = request(server, "GET", "/static/i18n/fr.css")[2].decode("utf-8")
    finally:
        server.stop()
        settings.close()
    assert status == 200 and script.decode("utf-8") == page_checks_function("catchBoot") + "catchBoot();\n"
    assert page.index('<script src="/static/boot-catch.js"></script>') < page.index('<script src="/static/held-clock.js"></script>') < \
        page.index('<script src="/static/formats.js"></script>')
    assert '--nm-word-night_city-chip-warn:"LIMITE PROCHE";' in sheet and '--nm-word-night_city-chip-crit:"LIMITE ATTEINTE";' in sheet
    assert all(f'MODE == "{mode}"' in _PAGE_PROBE for mode in ("words", "tips", "case")) and '"metaRows()"' in _PAGE_PROBE


@ui_only
@pytest.mark.parametrize("look", list(WORDS_LOOKS))
def test_the_boots_and_css_words_read_as_todays_english_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                              look: str) -> None:
    """#101 moved the boots' words and the ten CSS content words into the catalog (natural case, capitals from each look's
    stylesheet or, for the CSS words, written in the language's capitals by the words sheet). In WebView2, in English, with
    motion (a boot plays once a session: a fresh window is a new one): the look's boot, caught at the frame its record keeps
    (catchBoot, before the page's scripts), reads as tests/fixtures/page_words_english_boots.json's (Overseer's:
    page_words_english_boots_b.json, #81), each text node as drawn;
    each CSS word of tests/fixtures/css_words_english.json, read on its host (a warning card, a held chart: one made for the
    reading where the page has none) through its computed content and the pseudo-element's computed text-transform, draws the
    record's words; and nothing the words tests measure runs past its room (words_problems). Where Windows asks for reduced
    motion no boot plays: the CSS words are judged, then the test skips (the boot not judged, boots_played). The dev server's
    version is the records' (pin_record_version): Overseer's hack prints it."""
    pin_record_version(monkeypatch)
    server, settings = held_server(tmp_path, monkeypatch, look, "en", scenario="critical", catch_boot=True, update_demo="ok")
    server.start()
    try:
        entries = [[w["host"], w["pseudo"]] for w in json.loads(CSS_WORDS_RECORD.read_text(encoding="utf-8"))["words"] if w["look"] == look]
        results = run_page_probe(server, tmp_path, "words", [[1200, 780]], WORDS_PAGES, entries)
    finally:
        server.stop()
        settings.close()
    assert [result["page"] for result in results] == ["boot", *WORDS_PAGES]
    results, unplayed = boots_played(results)
    problems = words_problems(look, "en", results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])
    if unplayed:
        pytest.skip("Windows asks for reduced motion here: no boot played, so the CSS words alone were judged")


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(WORDS_LOOKS))
def test_the_boots_and_css_words_overflow_nothing_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                        look: str, lang: str) -> None:
    """#101: outside English the boots' lines wrap and their words may be longer, and the CSS words are the language's (or
    English's, silent, where the language has none: French's chips here are FRENCH_TEST_WORDS, two words each). In WebView2,
    at each of the three windows (a fresh window each, so each plays the boot): every word element of the look's boot inside
    its room, and on Overview, Limits and Settings in the critical scenario with a release on offer each CSS word drawn inside
    its room and its box, a chip and a plate on one line, outside English night_city's boot heading written long wrapping
    inside its room and a warning or critical Limits card's note on a line of its own (words_problems). Where Windows asks
    for reduced motion no boot plays: the CSS words are judged, then the test skips (the boots not judged, boots_played). The
    dev server's version is the records' (pin_record_version): in English the default window's boot is read as its record."""
    pin_record_version(monkeypatch)
    server, settings = held_server(tmp_path, monkeypatch, look, lang, scenario="critical", catch_boot=True, update_demo="ok",
                                   words={"fr": FRENCH_TEST_WORDS})
    server.start()
    try:
        results = [result for size in OVERFLOW_SIZES for result in run_page_probe(server, tmp_path, "words", [size], WORDS_PAGES)]
    finally:
        server.stop()
        settings.close()
    assert [r["page"] for r in results] == ["boot", *WORDS_PAGES] * len(OVERFLOW_SIZES)
    results, unplayed = boots_played(results)
    problems = words_problems(look, lang, results)
    assert not problems, f"{look}-{lang}: " + "; ".join(problems[:20])
    if unplayed:
        pytest.skip("Windows asks for reduced motion here: no boot played, so the CSS words alone were judged")


@ui_only
@pytest.mark.parametrize("look", ["gates-dark", "gates-light"])
def test_gates_chart_tooltips_read_as_today_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, look: str) -> None:
    """#101 took gates.js' re-casing out: Gates' dated chart tips (the daily columns, Limits' line points, the monthly bars, the
    calendar's days and the matrix's cells) carry Gates' own case beside their aria-label (data-tip-look), which keeps today's
    capitals (Q2). In WebView2, English, every chart item and stat tile of Overview, Limits, Cost & value and History hovered:
    the tooltip shows the item's own tip as charts.js' bind reads it, and a dated one is its label in natural case
    (gates_tips_problems). The machine's time zone moves the dates, so the words are held against the item's own label here
    and against tests/fixtures/gates_tips_english.json in UTC by test_webui.py's gated test."""
    server, settings = held_server(tmp_path, monkeypatch, look, "en")
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "tips", [[1200, 780]], ["overview", "limits", "cost", "history"])
    finally:
        server.stop()
        settings.close()
    problems = gates_tips_problems(results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


@ui_only
@pytest.mark.parametrize("look", ["gates-dark", "gates-light"])
def test_a_french_gates_page_reads_in_one_case_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, look: str) -> None:
    """#101: Gates writes what the page stores, and outside English the page writes dates as Intl does (#99's QA: "dÉc." and
    "MAR." came from gates.js re-casing French). In WebView2, French (fr.json has no words yet; the formats are French's): on
    Overview, Cost & value (its cycle, with the catalog's span, and the monthly bars) and History (the calendar's months, the
    matrix's weekdays), no month or weekday name in capitals, and Cost and History show some as Intl writes them
    (one_case_problems)."""
    server, settings = held_server(tmp_path, monkeypatch, look, "fr")
    server.start()
    try:
        results = run_page_probe(server, tmp_path, "case", [[1200, 780]], ["overview", "cost", "history"])
    finally:
        server.stop()
        settings.close()
    problems = one_case_problems("fr", results)
    assert not problems, f"{look}: " + "; ".join(problems[:20])


# Runs in a child process: WebView2's language as dashboard_main passes it (WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS, set before
# webview.start), read back as the page's navigator.language. argv: the format tag.
_LANGUAGE_PROBE = r"""
import json, os, sys, time
from usage_monitor.ui import dashboard

arguments = dashboard.webview2_arguments({"locale": {"format": sys.argv[1]}}, None)
os.environ[dashboard.WEBVIEW2_ARGS_ENV] = arguments
import webview

result = {"arguments": arguments}


def probe(window):
    try:
        for _ in range(50):
            language = window.evaluate_js("navigator.language")
            if language:
                result["language"] = language
                break
            time.sleep(0.2)
    finally:
        print(json.dumps(result), flush=True)
        window.destroy()


window = webview.create_window("language probe", html="<!doctype html><title>language probe</title>", width=400, height=300,
                               x=-30000, y=-30000)
try:
    webview.start(probe, window)
except Exception as exc:
    print("no web view here:", type(exc).__name__, file=sys.stderr)
    sys.exit(3)
"""


@ui_only
@pytest.mark.parametrize("tag, language", [("fr-FR", ("fr", "fr-FR")), ("de-DE", ("de", "de-DE")), ("en-US", ("en-US",))],
                         ids=["fr-FR", "de-DE", "en-US"])
def test_webview2_follows_the_language_the_dashboard_passes_in_the_real_web_view(tmp_path: Path, tag: str,
                                                                                  language: tuple[str, ...]) -> None:
    """#88 and #98: the dashboard passes WebView2 the monitor's format tag with --lang (webview2_arguments), and the page's
    navigator.language follows it (#88's spike saw "fr" for fr-FR), so the time and number fields take the monitor's
    language whatever language Windows shows. The variable is set in the child before pywebview starts, as dashboard_main
    sets it; a developer's own value is not inherited here. fr-FR and de-DE are the proof that WebView2 follows --lang: on an
    English Windows en-US matches the machine with or without the switch, and fr or de can come only from --lang."""
    env = {k: v for k, v in os.environ.items() if k != dashboard.WEBVIEW2_ARGS_ENV}
    env.update(REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
    run = subprocess.run([sys.executable, "-c", _LANGUAGE_PROBE, tag], env=env, cwd=str(Path(__file__).resolve().parents[1]),
                         capture_output=True, text=True, timeout=120, check=False, creationflags=NO_WINDOW)
    if run.returncode == 3:
        pytest.skip("pywebview or WebView2 is not available here")
    assert run.returncode == 0, run.stderr[-800:]
    result = json.loads(run.stdout.strip().splitlines()[-1])
    assert f"--lang={tag}" in result["arguments"].split()
    assert result.get("language") in language, result


# ── #115: the language trial in the real web view ──────────────────────────────────────────────────────────────────

# Each case's previous language; the page shows the case's. Each language the app has words for is asked in, and is the one
# to go back to (since #108 in its catalog's own words; the same cases as tests/browser/page_probe.js' TRIAL_CASES).
TRIAL_PREVIOUS = {"en": "fr", "pseudo": "en", "fr": "es", "es": "tr", "tr": "en"}
TRIAL_PROMPT_KEYS = ("language.trial.title", "language.trial.body", "language.trial.keep", "language.trial.revert",
                     "settings.language.system")
TRIAL_OPENINGS = {"nostromo": "nostromo", "night_city": "night_city", "gates": "gates-dark"}   # theme id: the look it opens
# The dashboard child as main.py --dashboard runs it from the source, its log the app data folder's dashboard.log (a child
# run with -m logs nowhere), so a test reads the language its WebView2 started in.
TRIAL_CHILD = ("import sys\n"
               "from usage_monitor import paths\n"
               "from usage_monitor.log import setup_logging\n"
               "from usage_monitor.ui.dashboard import dashboard_main\n"
               "setup_logging(path=paths.app_data_dir() / 'dashboard.log')\n"
               "sys.exit(dashboard_main(sys.argv[1:]))\n")

# Runs in a child process like _PAGE_PROBE. argv: the page's URL (opened on Settings), the outer sizes, tests/browser/
# page_checks.js. From its first read it reads trialChecks() until the prompt shows (at most 40 s), keeping whether it was
# shown, whether an opening was up and the page's visibility; then bootCaught() (the served copy's boot catcher, when it has
# one) and the prompt 0.6 s later; then at each size trialChecks() and trialChecks(TRIAL_STRESS), each button's first line
# written long.
_TRIAL_PROBE = r"""
import json, sys, time
import webview

URL, SIZES, CHECKS = sys.argv[1], json.loads(sys.argv[2]), open(sys.argv[3], encoding="utf-8").read()
CALL = "(function () {\n" + CHECKS + "\nreturn JSON.stringify(@EXPRESSION@);\n})()"     # the checks' text is never formatted
result = {"samples": [], "caught": None, "prompt": None, "sizes": []}


def ask(window, expression):
    try:
        return json.loads(window.evaluate_js(CALL.replace("@EXPRESSION@", expression)))
    except Exception:
        return None                              # the page is between two documents


def steady(window, expression):
    # read until two reads agree: a prompt still settling after a resize is read again
    measured = ask(window, expression)
    for _ in range(20):
        time.sleep(0.3)
        again = ask(window, expression)
        if again == measured:
            break
        measured = again
    return measured


def probe(window):
    try:
        end = time.time() + 40
        while time.time() < end:
            checks = ask(window, "trialChecks()")
            if checks is not None:
                result["samples"].append({"shown": checks["shown"], "bootUp": checks["bootUp"],
                                          "visibility": ask(window, "document.visibilityState")})
                if checks["shown"]:
                    break
            time.sleep(0.05)
        result["caught"] = ask(window, "bootCaught()")
        time.sleep(0.6)
        result["prompt"] = ask(window, "trialChecks()")
        for width, height in SIZES:
            window.resize(width, height)
            time.sleep(1.0)
            result["sizes"].append({"size": [width, height], "checks": steady(window, "trialChecks()"),
                                    "long": steady(window, "trialChecks(TRIAL_STRESS)")})
    finally:
        print(json.dumps(result), flush=True)
        window.destroy()


window = webview.create_window("trial probe", URL + "#settings", width=SIZES[0][0], height=SIZES[0][1], x=-30000, y=-30000)
try:
    webview.start(probe, window)
except Exception as exc:
    print("no web view here:", type(exc).__name__, file=sys.stderr)
    sys.exit(3)
"""


def trial_server(folder: Path, monkeypatch: pytest.MonkeyPatch, look: str, lang: str, **options: Any) -> tuple[ApiServer, Settings]:
    """held_server with the dev server's demo trial from the case's previous language (TRIAL_PREVIOUS) to the page's: its
    countdown paced to 600 s and no show limit (nothing ends it while a test reads it)."""
    return held_server(folder, monkeypatch, look, lang, language_trial=TRIAL_PREVIOUS[lang], trial_countdown_s=600, **options)


def trial_answers(server: ApiServer) -> list[tuple[Any, Any]]:
    """Each answer the page sends ``server``'s trial (POST /api/language/trial), in order: (its action, the phase the trial
    is in after it). The window tests read these, not the trial's phase once the window has closed: closing the window
    hides the page, so a counting trial's last answer is "hidden" (its count paused, as the prompt can no longer be seen)."""
    heard: list[tuple[Any, Any]] = []
    answer = server.language_trial.answer

    def told(body: Any) -> dict[str, Any]:
        out = answer(body)
        heard.append((body.get("action") if isinstance(body, dict) else None, (out.get("trial") or {}).get("phase")))
        return out

    server.language_trial.answer = told
    return heard


def trial_answer_problems(heard: list[tuple[Any, Any]]) -> list[str]:
    """What is wrong with the answers a window test's page sent (trial_answers): the first must be "shown", with the
    countdown then running; after it, only the "hidden" of the window's close (no Keep, no Revert)."""
    problems = []
    if not heard or heard[0] != ("shown", "counting"):
        problems.append(f"the page's first answer was {heard[:1]}, not shown with the countdown running")
    later = [action for action, _phase in heard[1:] if action != "hidden"]
    if later:
        problems.append(f"the page also answered {later}")
    return problems


@pytest.mark.parametrize("heard, fails", [
    ([("shown", "counting")], False),
    ([("shown", "counting"), ("hidden", "showing")], False),
    ([], True),
    ([("hidden", "showing")], True),
    ([("shown", "showing")], True),
    ([("shown", "counting"), ("keep", None)], True),
    ([("shown", "counting"), ("hidden", "showing"), ("revert", "reverting")], True),
])
def test_the_trial_answer_judge_finds_what_it_should(heard: list[tuple[Any, Any]], fails: bool) -> None:
    """trial_answer_problems, without a window: the first answer "shown" with the countdown running, then only the close's
    "hidden"."""
    assert bool(trial_answer_problems(heard)) is fails, trial_answer_problems(heard)


def run_trial_probe(server: ApiServer, tmp_path: Path, sizes: list[list[int]]) -> dict[str, Any]:
    """_TRIAL_PROBE in a child process against ``server``; skips where pywebview or WebView2 is missing."""
    env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
    run = subprocess.run([sys.executable, "-c", _TRIAL_PROBE, server.url, json.dumps(sizes), str(PAGE_CHECKS)], env=env,
                         cwd=str(Path(__file__).resolve().parents[1]), capture_output=True, text=True, encoding="utf-8",
                         timeout=240, check=False, creationflags=NO_WINDOW)
    if run.returncode == 3:
        pytest.skip("pywebview or WebView2 is not available here")
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout.strip().splitlines()[-1])


def trial_problems(look: str, lang: str, result: dict[str, Any]) -> list[str]:
    """What _TRIAL_PROBE found wrong with the prompt in ``look`` for the case ``lang`` (the page's language; the previous one
    TRIAL_PREVIOUS's): it never showed, or not with focus on Keep, modal and the page behind inert; at a size, its box out of
    the window, or trialChecks' problems (an element of it past its box, words over words, a button's line out of its
    button), so again with each button's first line written long; the halves not the page's language then the previous
    one; a title not in the look's case (capitals by CSS in CAPS_LOOKS, as stored in Gates); a button without its two
    languages on two lines."""
    prompt = result.get("prompt") or {}
    if not prompt.get("shown"):
        seen = sorted({str(sample.get("visibility")) for sample in result.get("samples") or []})
        return [f"the prompt never showed ({len(result.get('samples') or [])} reads, the page {', '.join(seen) or 'never read'})"]
    problems = []
    if prompt.get("focus") != "trial-keep":
        problems.append(f"focus is on {prompt.get('focus')}, not Keep")
    modal = prompt.get("modal") or {}
    if (modal.get("role"), modal.get("ariaModal"), modal.get("inert")) != ("alertdialog", "true", True):
        problems.append(f"the prompt is not modal: {modal}")
    langs = {"pseudo": {"pseudo", "en-XA"}}.get(lang, {lang})
    for at in result.get("sizes") or []:
        for kind, checks in (("", at.get("checks")), (" written long", at.get("long"))):
            where = "%dx%d" % tuple(at["size"]) + kind
            if not checks or not checks.get("shown"):
                problems.append(f"{where}: no prompt")
                continue
            if not checks["inside"]:
                problems.append(f"{where}: the prompt's box {checks['box']} leaves the window {checks['window']}")
            problems += [f"{where}: {problem}" for problem in checks["problems"]]
            halves = [(half["half"], half["lang"]) for half in checks["halves"]]
            if [half for half, _lang in halves] != ["chosen", "previous"] or halves[0][1] not in langs or \
                    halves[1][1] != TRIAL_PREVIOUS[lang]:
                problems.append(f"{where}: the halves are {halves}")
            for title in checks["titles"]:
                shown, stored = title["shown"].strip(), title["stored"].strip()
                if look in CAPS_LOOKS and (title["transform"] != "uppercase" or shown != shown.upper()):
                    problems.append(f"{where}: the title {shown!r} is not in capitals ({title['transform']})")
                if look not in CAPS_LOOKS and (title["transform"] != "none" or shown != stored):
                    problems.append(f"{where}: the title shows {shown!r} and stores {stored!r}")
            problems += [f"{where}: {button['action']} shows {button['spans']} language(s) on {button['lines']} line(s)"
                         for button in checks["buttons"] if (button["spans"], button["lines"]) != (2, 2)]
    return problems


def trial_opening_problems(result: dict[str, Any], motion: bool) -> tuple[list[str], bool]:
    """What _TRIAL_PROBE found wrong with the prompt and the opening (#115's F1), and whether the opening was left out: a read
    that found the prompt shown while an opening was up; no prompt after, or focus not on Keep. With motion an opening must
    begin (bootCaught) and be read up before the prompt; where Windows asks for reduced motion none begins, and the second
    answer is True (the caller skips). Without motion (Reduce motion on) no opening begins."""
    samples, caught = result.get("samples") or [], result.get("caught") or {}
    problems = []
    if any(sample["shown"] and sample["bootUp"] for sample in samples):
        problems.append("the prompt showed while the opening was up")
    prompt = result.get("prompt") or {}
    if not prompt.get("shown"):
        problems.append(f"the prompt never showed ({len(samples)} reads)")
    elif prompt.get("focus") != "trial-keep":
        problems.append(f"focus is on {prompt.get('focus')}, not Keep")
    if not caught.get("installed"):
        problems.append("the boot catcher did not run")
    unplayed = motion and not caught.get("began") and bool(caught.get("reduced"))
    if motion and not unplayed:
        if not caught.get("began"):
            problems.append("no opening began")
        elif not any(sample["bootUp"] for sample in samples):
            problems.append("the opening was over before its first read")
    if not motion and caught.get("began"):
        problems.append("an opening began under Reduce motion")
    return problems, unplayed


def test_the_language_prompt_judges_find_what_they_must() -> None:
    """The real-web-view tests' judges (#115), on made-up reads: a prompt that fits passes; each fault is found once."""
    def checks(**changes: Any) -> dict[str, Any]:
        base = {"shown": True, "inside": True, "box": {}, "window": [1184, 741], "problems": [], "focus": "trial-keep",
                "halves": [{"half": "chosen", "lang": "en"}, {"half": "previous", "lang": "fr"}],
                "titles": [{"stored": "Keep this language?", "shown": "KEEP THIS LANGUAGE?", "transform": "uppercase"}],
                "buttons": [{"action": "trial-keep", "spans": 2, "lines": 2}, {"action": "trial-revert", "spans": 2, "lines": 2}],
                "modal": {"role": "alertdialog", "ariaModal": "true", "inert": True}}
        return {**base, **changes}

    def result(prompt: dict[str, Any] | None = None, **at: Any) -> dict[str, Any]:
        return {"samples": [{"shown": True, "bootUp": False, "visibility": "visible"}], "prompt": prompt or checks(),
                "sizes": [{"size": [1200, 780], "checks": at.get("checks", checks()), "long": at.get("long", checks())}]}

    assert trial_problems("nostromo", "en", result()) == []
    gates = checks(titles=[{"stored": "Keep this language?", "shown": "Keep this language?", "transform": "none"}])
    assert trial_problems("gates-light", "en", result(checks=gates, long=gates)) == []
    pseudo = checks(halves=[{"half": "chosen", "lang": "pseudo"}, {"half": "previous", "lang": "en"}])
    assert trial_problems("edgerun", "pseudo", result(checks=pseudo, long=pseudo)) == []
    assert trial_problems("nostromo", "en", result(checks=gates))[0].startswith("1200x780: the title")
    for name, faulty in [("never", dict(prompt=checks(shown=False))), ("focus", dict(prompt=checks(focus="trial-revert"))),
                         ("modal", dict(prompt=checks(modal={"role": "dialog", "ariaModal": "true", "inert": True}))),
                         ("outside", dict(checks=checks(inside=False))), ("problem", dict(long=checks(problems=["x runs 3 px"]))),
                         ("gone", dict(long=checks(shown=False))),
                         ("halves", dict(checks=checks(halves=[{"half": "chosen", "lang": "en"}, {"half": "previous", "lang": "en"}]))),
                         ("one half", dict(checks=checks(halves=[{"half": "chosen", "lang": "en"}]))),
                         ("case", dict(checks=checks(titles=[{"stored": "Keep", "shown": "Keep", "transform": "none"}]))),
                         ("line", dict(long=checks(buttons=[{"action": "trial-keep", "spans": 2, "lines": 1}])))]:
        assert len(trial_problems("nostromo", "en", result(**faulty))) == 1, name
    caught = {"installed": True, "began": True, "reduced": False}
    seen = [{"shown": False, "bootUp": True}, {"shown": True, "bootUp": False}]
    assert trial_opening_problems({"samples": seen, "caught": caught, "prompt": checks()}, True) == ([], False)
    assert trial_opening_problems({"samples": seen[1:], "caught": dict(caught, began=False), "prompt": checks()}, False) == ([], False)
    assert trial_opening_problems({"samples": seen[1:], "caught": dict(caught, began=False, reduced=True), "prompt": checks()},
                                  True) == ([], True)
    for name, faulty, motion in [
            ("over", {"samples": [{"shown": True, "bootUp": True}], "caught": caught, "prompt": checks()}, True),
            ("never", {"samples": seen, "caught": caught, "prompt": checks(shown=False)}, True),
            ("focus", {"samples": seen, "caught": caught, "prompt": checks(focus="trial-revert")}, True),
            ("no opening", {"samples": seen[1:], "caught": dict(caught, began=False), "prompt": checks()}, True),
            ("unread", {"samples": seen[1:], "caught": caught, "prompt": checks()}, True),
            ("reduced", {"samples": seen[1:], "caught": caught, "prompt": checks()}, False),
            ("no catcher", {"samples": seen, "caught": dict(caught, installed=False), "prompt": checks()}, True)]:
        assert len(trial_opening_problems(faulty, motion)[0]) == 1, name


def test_the_language_prompt_tests_serve_a_demo_trial_in_each_language(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The prompt's real-web-view tests serve the shipped page with the dev server's demo trial (#115), waiting for the
    prompt: the page in the case's language, the previous half in the previous one, each in its catalog's own words (none
    English standing in). Every language of the app's is asked in and gone back to (#108), as the stand-in's cases are."""
    assert set(TRIAL_PREVIOUS) == set(PAGE_LANGS) and set(TRIAL_PREVIOUS.values()) == set(i18n.LANGUAGES)
    probe = (PAGE_CHECKS.parent / "page_probe.js").read_text(encoding="utf-8")
    cases = ", ".join(f"['{lang}', '{previous}']" for lang, previous in TRIAL_PREVIOUS.items())
    assert f"const TRIAL_CASES = [{cases}];" in probe
    for lang, previous in TRIAL_PREVIOUS.items():
        server, settings = trial_server(tmp_path / lang, monkeypatch, "nostromo", lang)
        server.start()
        try:
            state = json.loads(request(server, "GET", "/api/state")[2])
            script = request(server, "GET", f"/static/i18n/{lang}.js")[2].decode("utf-8")
        finally:
            server.stop()
            settings.close()
        trial = state["language_trial"]
        assert trial["phase"] == "showing" and trial["previous"]["setting"] == previous and state["locale"]["language"] == lang
        want = {key: i18n.load_catalog(previous).lookup(key).value for key in TRIAL_PROMPT_KEYS}
        assert {key: word["text"] for key, word in trial["previous"]["words"].items()} == want
        assert {word["lang"] for word in trial["previous"]["words"].values()} == {previous}
        assert json.dumps(i18n.load_catalog(lang).lookup("language.trial.keep").value, ensure_ascii=False) in script


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("look", list(LOOKS_98))
def test_the_language_prompt_overflows_nothing_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    look: str, lang: str) -> None:
    """#115: after a language change the reopened window asks to keep the new language, in it and in the previous one. In
    WebView2, Reduce motion on (no opening), on Settings with the dev server's demo trial (each page language with
    TRIAL_PREVIOUS's behind it), at the three windows: the prompt inside the window,
    nothing in it past its box, no words over words, each button's two languages on two lines inside it, and so with each
    button's first line written long (they wrap and grow); focus on Keep, the page behind inert, the halves in their
    languages, the titles in the look's case (trial_problems); and the page said it was shown, and nothing else."""
    server, settings = trial_server(tmp_path, monkeypatch, look, lang)
    settings.update({"reduce_motion": True})
    heard = trial_answers(server)
    server.start()
    try:
        result = run_trial_probe(server, tmp_path, OVERFLOW_SIZES)
    finally:
        server.stop()
        settings.close()
    problems = trial_problems(look, lang, result)
    assert len(result["sizes"]) == len(OVERFLOW_SIZES) and not problems, f"{look}-{lang}: " + "; ".join(problems[:20])
    assert not trial_answer_problems(heard), trial_answer_problems(heard)


@ui_only
@pytest.mark.parametrize("motion", [True, False], ids=["motion", "reduced"])
@pytest.mark.parametrize("theme", list(TRIAL_OPENINGS))
def test_the_language_prompt_waits_for_the_opening_in_the_real_web_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                        theme: str, motion: bool) -> None:
    """#115 (its critic's F1): the reopened window plays its theme's opening, and the prompt waits for its end. In WebView2,
    English with the demo trial from French, the boot caught by the served copy (held_webui(catch_boot=True)): with motion
    an opening begins, and no read finds the prompt shown while it is up; then the prompt shows with focus on Keep. With
    Reduce motion on, no opening begins and the prompt shows with the first state. Either way the page said it was shown
    and answered nothing. Where Windows asks for reduced motion no opening plays: the prompt is judged, then the motion half
    skips."""
    server, settings = trial_server(tmp_path, monkeypatch, TRIAL_OPENINGS[theme], "en", catch_boot=True)
    if not motion:
        settings.update({"reduce_motion": True})
    heard = trial_answers(server)
    server.start()
    try:
        result = run_trial_probe(server, tmp_path, [[1200, 780]])
    finally:
        server.stop()
        settings.close()
    problems, unplayed = trial_opening_problems(result, motion)
    assert not problems, f"{theme}: " + "; ".join(problems) + f" (reads: {result['samples'][:40]})"
    assert not trial_answer_problems(heard), trial_answer_problems(heard)
    if unplayed:
        pytest.skip("Windows asks for reduced motion here: no opening played, so the prompt alone was judged")


@pytest.fixture
def reopen_windows(tmp_path: Path, make_server: Any, settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Any]]:
    """The app's road for a language change with real dashboard processes and windows (#115): the real server and its trial,
    a real DashboardLauncher (its own wait), the app's glue (app.reopen_dashboard and app.dashboard_closed, with the launcher's
    open as the usual way), OFFERED English and French. Each child is TRIAL_CHILD on the dev server's normal state and the
    shipped page; its command is kept (``commands``), as are the page's asks of GET /api/guard (``guard_asks``: only
    Settings asks when it opens) and the closed notices (``notices``: pid, fallback). With ``hold_page``, GET / waits
    unanswered while a trial waits for its prompt (``held``): a reopened window whose page never loads. The guard's browser
    fallback runs BROWSER, a script that notes the address (``browser``), never a browser."""
    from usage_monitor import app as app_mod

    rigs: list[Any] = []

    def make(hold_page: bool = False) -> Any:
        rig = types.SimpleNamespace(commands=[], guard_asks=[], notices=[], held=[], release=threading.Event(),
                                    log=tmp_path / "app" / "dashboard.log", browser=tmp_path / "browser.txt")
        rigs.append(rig)
        monkeypatch.setattr(i18n, "OFFERED", ("en", "fr"))
        for key, value in {**REAL_PROFILE_ENV, "USAGE_MONITOR_APPDATA_DIR": str(tmp_path / "app")}.items():
            monkeypatch.setenv(key, value)                  # the launcher's children inherit this environment
        browser = tmp_path / "browser.cmd"
        browser.write_text(f'@echo %* >> "{rig.browser}"\r\n@exit /b 0\r\n', encoding="utf-8")
        monkeypatch.setenv("BROWSER", str(browser))

        def command(port: int, page: str | None = None, **_kw: Any) -> list[str]:
            rig.commands.append([sys.executable, "-c", TRIAL_CHILD, "--port", str(port), *(["--page", page] if page else [])])
            return rig.commands[-1]

        real_guard, real_index = server_mod.ApiServer._get_guard, server_mod.ApiServer._send_index

        def guard(server: ApiServer, req: Any) -> None:
            rig.guard_asks.append(time.monotonic())
            real_guard(server, req)

        def index(server: ApiServer, req: Any) -> None:
            view = server.language_trial.view()
            if hold_page and view is not None and view["phase"] in ("reopening", "showing"):
                rig.held.append(time.monotonic())
                rig.release.wait(120)                       # the page never loads while the test runs
            real_index(server, req)

        monkeypatch.setattr(dashboard, "build_command", command)
        monkeypatch.setattr(server_mod.ApiServer, "_get_guard", guard)
        monkeypatch.setattr(server_mod.ApiServer, "_send_index", index)
        held: dict[str, Any] = {}

        def open_dashboard() -> bool:
            return held["launcher"].open()

        def closed(pid: int, fallback: bool = False) -> bool:
            rig.notices.append((pid, fallback))
            return app_mod.dashboard_closed(held["launcher"], held["trial"], pid, fallback=fallback, open_dashboard=open_dashboard)

        rig.server, _ = make_server(
            webui_dir=server_mod.default_webui_dir(), state_provider=lambda: devserver.fake_state("normal", NOW),
            guard_dir=tmp_path / "guard", setup_cb=devserver.dev_setup(tmp_path / "setup"), dashboard_closed_cb=closed,
            reopen_cb=lambda trial_id: app_mod.reopen_dashboard(held["launcher"], held["trial"], trial_id, open_dashboard))
        rig.launcher = held["launcher"] = dashboard.DashboardLauncher(rig.server, settings)
        held["trial"] = rig.server.language_trial
        return rig

    yield make
    for rig in rigs:
        rig.release.set()
        rig.launcher.close()


def trial_wait(seconds: float, check: Callable[[], Any]) -> Any:
    """``check()`` every quarter second until it answers something true or ``seconds`` pass; its last answer."""
    deadline = time.monotonic() + seconds
    while True:
        got = check()
        if got or time.monotonic() >= deadline:
            return got
        time.sleep(0.25)


def trial_state(rig: Any) -> dict[str, Any]:
    return json.loads(request(rig.server, "GET", "/api/state")[2])


def trial_window(rig: Any, pid: int, first: bool = False) -> int:
    """The window of dashboard process ``pid`` once it shows, kept on top so no other window covers it (WebView2 calls a
    covered page hidden, and the prompt then waits to be seen). The first window that fell back to the browser skips."""
    from usage_monitor.ui import win32

    hwnd = trial_wait(30, lambda: dashboard.find_window_of(pid))
    if hwnd is None and first and rig.launcher.exit_code == dashboard.EXIT_BROWSER_FALLBACK:
        pytest.skip("the dashboard fell back to the browser: pywebview or WebView2 is not available here")
    assert hwnd is not None, f"no window for dashboard process {pid} (exit code {rig.launcher.exit_code})"
    win32.SetWindowPos(hwnd, win32.HWND_TOPMOST, 0, 0, 0, 0, win32.SWP_NOMOVE | win32.SWP_NOSIZE | win32.SWP_NOACTIVATE)
    return hwnd


def trial_started_in(rig: Any) -> str | None:
    """The language the last dashboard process started WebView2 in, as its log says."""
    text = rig.log.read_text(encoding="utf-8", errors="replace") if rig.log.exists() else ""
    found = re.findall(r"dashboard: WebView2 starts in (\S+)", text)
    return found[-1] if found else None


def trial_reopen(rig: Any) -> tuple[dict[str, Any], dict[str, Any], int]:
    """Opens the dashboard (on the Overview, which never asks GET /api/guard), then applies the language that shows another
    (French on an English Windows, else English): the old window goes, a new process starts on Settings (it asks GET
    /api/guard) in the trial's language (its log), and the trial counts once the page says its prompt is seen. The locale
    before, the trial's view, and the new process's pid."""
    from usage_monitor import language_trial

    assert rig.launcher.open() is True
    first = rig.launcher.pid
    trial_window(rig, first, first=True)
    before = trial_state(rig)["locale"]
    assert rig.guard_asks == [] and trial_wait(15, lambda: trial_started_in(rig) == before["format"]), trial_started_in(rig)
    status, answer = post_json(rig.server, "/api/settings", {"language": "fr" if before["language"] != "fr" else "en"})
    assert status == 200 and answer["ok"] is True, answer
    trial = trial_state(rig)["language_trial"]
    assert trial is not None and trial["phase"] in ("reopening", "showing"), trial
    new = trial_wait(15, lambda: rig.launcher.pid if rig.launcher.pid not in (None, first) else None)
    assert new, "no new dashboard process within 15 s"
    assert rig.commands[-1][-2:] == ["--page", "settings"] and len(rig.commands) == 2, rig.commands
    assert trial_wait(10, lambda: dashboard.find_window_of(first) is None), "the old window is still up"
    trial_window(rig, new)
    assert trial_wait(30, lambda: rig.guard_asks), "the reopened window did not open on Settings: no GET /api/guard"
    shown_in = trial_state(rig)["locale"]["format"]
    assert shown_in != before["format"] and trial_wait(10, lambda: trial_started_in(rig) == shown_in), trial_started_in(rig)
    counting = trial_wait(language_trial.SHOW_LIMIT_S,
                          lambda: (trial_state(rig)["language_trial"] or {}).get("phase") == "counting")
    assert counting, f"the trial did not count within {language_trial.SHOW_LIMIT_S:g} s: {trial_state(rig)['language_trial']}"
    return before, trial_state(rig)["language_trial"], new


@ui_only
@pytest.mark.skipif(sys.platform != "win32", reason="the dashboard window is Windows only")
@pytest.mark.parametrize("end", ["keep", "expiry", "closed"])
def test_a_language_change_reopens_the_dashboard_in_the_real_web_view(reopen_windows: Callable[..., Any], settings: Settings,
                                                                      monkeypatch: pytest.MonkeyPatch, end: str) -> None:
    """#115 with real dashboard processes and windows (reopen_windows): Apply a language that shows another; the window
    closes, a new process opens on Settings in the new language, and its page says the prompt is seen (trial_reopen). keep:
    Keep saves the language, and nothing reopens. expiry (COUNTDOWN_S 3): the countdown's end goes back, and a third
    process opens on Settings in the language before. closed: closing the new window during the countdown goes back, and
    nothing reopens."""
    from usage_monitor import language_trial

    if end == "expiry":
        monkeypatch.setattr(language_trial, "COUNTDOWN_S", 3)                # read when the prompt is shown
    rig = reopen_windows()
    before, trial, new = trial_reopen(rig)
    chosen = trial["chosen"]["setting"]
    if end == "keep":
        assert post_json(rig.server, "/api/language/trial", {"id": trial["id"], "action": "keep"}) == (200, {"ok": True, "trial": None})
        time.sleep(5)
        assert len(rig.commands) == 2 and rig.launcher.pid == new and dashboard.find_window_of(new) is not None, rig.commands
        assert settings.get("language") == chosen and trial_state(rig)["locale"]["format"] != before["format"]
    elif end == "expiry":
        assert trial_wait(20, lambda: len(rig.commands) == 3), f"the countdown's end reopened nothing: {trial_state(rig)['language_trial']}"
        assert rig.commands[-1][-2:] == ["--page", "settings"]
        trial_window(rig, rig.launcher.pid)
        assert trial_wait(30, lambda: trial_state(rig)["language_trial"] is None), trial_state(rig)["language_trial"]
        assert trial_state(rig)["locale"] == before and trial_wait(10, lambda: trial_started_in(rig) == before["format"])
        assert settings.get("language") == "system"
    else:
        assert dashboard.close_window(new) is True
        closed_at = time.monotonic()
        assert trial_wait(10, lambda: trial_state(rig)["language_trial"] is None), \
            f"closing the window did not go back: {trial_state(rig)['language_trial']}"
        assert (new, False) in rig.notices and trial_state(rig)["locale"] == before
        time.sleep(max(0.0, 10 - (time.monotonic() - closed_at)))
        assert len(rig.commands) == 2 and settings.get("language") == "system", rig.commands


@ui_only
@pytest.mark.skipif(sys.platform != "win32", reason="the dashboard window is Windows only")
def test_a_reopened_window_whose_page_never_loads_opens_the_dashboard_again_in_the_real_web_view(
        reopen_windows: Callable[..., Any], settings: Settings) -> None:
    """#115 (its critic's F2): a reopened window whose page never loads. The window guard gives up after LOAD_TIMEOUT_S,
    sends the address to the browser (here BROWSER, a script that notes it) and closes the window, whose notice says so;
    the trial goes back, and the dashboard opens again the usual way (no start page) in the language before: the person
    is never left with no dashboard."""
    rig = reopen_windows(hold_page=True)
    assert rig.launcher.open() is True
    first = rig.launcher.pid
    trial_window(rig, first, first=True)
    before = trial_state(rig)["locale"]
    assert post_json(rig.server, "/api/settings", {"language": "fr" if before["language"] != "fr" else "en"})[0] == 200
    new = trial_wait(15, lambda: rig.launcher.pid if rig.launcher.pid not in (None, first) else None)
    assert new and rig.commands[-1][-2:] == ["--page", "settings"], rig.commands
    assert trial_wait(30, lambda: rig.held), "the reopened window never asked for its page"
    assert trial_wait(dashboard.LOAD_TIMEOUT_S + 20, lambda: (new, True) in rig.notices), f"no fallback notice: {rig.notices}"
    assert trial_wait(10, lambda: trial_state(rig)["language_trial"] is None), trial_state(rig)["language_trial"]
    assert trial_state(rig)["locale"] == before and settings.get("language") == "system"
    assert trial_wait(15, lambda: len(rig.commands) == 3), f"the dashboard did not open again: {rig.commands}"
    assert "--page" not in rig.commands[-1]
    trial_window(rig, rig.launcher.pid)
    assert rig.browser.exists() and "#settings" in rig.browser.read_text(encoding="utf-8", errors="replace")


def test_the_language_trial_probe_and_child_compile() -> None:
    """The language trial's child scripts (#115) at least parse: they run only with USAGE_MONITOR_UI_TESTS=1."""
    for source in (_TRIAL_PROBE, TRIAL_CHILD):
        compile(source, "<probe>", "exec")


def test_the_real_web_view_probes_compile() -> None:
    """The child scripts of the real-web-view tests at least parse: they run only with USAGE_MONITOR_UI_TESTS=1."""
    for source in (_LAYOUT_PROBE, _PAGE_PROBE, _LANGUAGE_PROBE):
        compile(source, "<probe>", "exec")


# ── No card moves when its report lands (real web view) ───────────────────────────

# Runs in a child process like _LAYOUT_PROBE. For each size it loads the Cost page afresh, measures every card while the
# reports are still held back (each one a placeholder), waits until the numbers are in and nothing moves any more, and measures
# again. The reports are held by the test (see _hold_reports); the probe only checks that it did see placeholders.
_SHIFT_PROBE = r"""
import json, sys, time
import webview

URL, SIZES = sys.argv[1], json.loads(sys.argv[2])
CARDS = '''(() => {
  const cards = {};
  document.querySelectorAll('#main [data-card]').forEach(card => {
    cards[card.getAttribute('data-card')] = {state: card.getAttribute('data-state'), h: card.offsetHeight};
  });
  return JSON.stringify({vw: innerWidth, vh: innerHeight, cards: cards});
})()'''
FRESH = "!window.__shiftProbe && document.querySelectorAll('#main [data-card]').length > 0"
SETTLED = '''(() => {
  const cards = [...document.querySelectorAll('#main [data-card]')];
  return cards.length > 0 && cards.every(c => c.getAttribute('data-state') === 'ready') &&
    !document.querySelector('#main [data-pending]') && !document.getElementById('main').classList.contains('fx-run');
})()'''
results = []


def ask(window, script):
    try:
        return window.evaluate_js(script)
    except Exception:
        return None                              # the page is between two documents


def wait_for(window, script, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if ask(window, script):
            return True
        time.sleep(0.05)
    return False


def probe(window):
    try:
        for index, (width, height) in enumerate(SIZES):
            window.resize(width, height)
            if index:
                ask(window, "window.__shiftProbe = 1")           # a mark only the old document has: the new one is the page to measure
                window.load_url(URL + ("&" if "?" in URL else "?") + "size=%d#cost" % index)    # the URL carries the run's key
            if not wait_for(window, FRESH, 30):
                raise RuntimeError("the Cost page did not draw its cards")
            pending = json.loads(ask(window, CARDS))
            settled = wait_for(window, SETTLED, 60)
            time.sleep(1.5)                                      # the entrance and the arrival effects are over
            loaded = json.loads(ask(window, CARDS))
            results.append({"size": [width, height], "pending": pending, "loaded": loaded, "settled": settled})
    finally:
        print(json.dumps(results), flush=True)
        window.destroy()


window = webview.create_window("shift probe", URL + "#cost", width=SIZES[0][0], height=SIZES[0][1], x=-30000, y=-30000)
try:
    webview.start(probe, window)
except Exception as exc:
    print("no web view here:", type(exc).__name__, file=sys.stderr)
    sys.exit(3)
"""


def _hold_reports(server: ApiServer, seconds: float) -> None:
    """Every statistics answer waits ``seconds`` first, so a page has placeholders for that long (the real reports take 1 to
    400 ms; a slow disk or a busy machine takes longer, which is the case the layout has to survive)."""
    real = server._reader.read

    def held(key: Any, compute: Any) -> Any:
        time.sleep(seconds)
        return real(key, compute)

    server._reader.read = held                                   # type: ignore[method-assign]


@ui_only
@pytest.mark.parametrize("lang", PAGE_LANGS)
@pytest.mark.parametrize("theme", ["nostromo/amber", "night_city/edgerun", "gates/blue-light"])
def test_no_cost_card_changes_height_when_its_report_lands_in_the_real_web_view(tmp_path: Path, theme: str, lang: str) -> None:
    """The Fast mode card was a one line note while the report was on its way and a boxed note of three lines when it landed,
    so it grew by 21 to 59 px and the cards below it dropped, at every window narrower than about 1260 px (a wider window
    hides it: the row is held open by taller cards beside it, which is why a check at 1280 x 800 never saw it). The Main and
    subagents card grew a line in a narrow window the same way, because the placeholder "0% · 0 requests" is shorter than a
    real "97% · 2,670 requests". Measured in WebView2, the engine the dashboard really uses, in the default window and a
    narrower one, with the reports held back for 5 s so the placeholders are what is measured first. The clock is pinned to the
    middle of a month: the invented history and "this month" move with the date, and early in a month By model and By folder are
    shorter than their placeholders and Month by month has a row more, which says nothing about the page (#44). In English and
    every other language (#99, #108): a placeholder's hidden sizing text is the catalog's words in the page's language, so a longer
    language's card keeps its height too (the stand-in's shift step reads the same in headless Chromium)."""
    server, settings = devserver.make_server("normal", 0, settings_dir=tmp_path / "dev", theme=theme, warm=True, clock=lambda: NOW,
                                             lang=lang)
    _hold_reports(server, 5.0)
    server.start()
    try:
        env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "app"))
        sizes = [[1200, 780], [1000, 700]]
        run = subprocess.run([sys.executable, "-c", _SHIFT_PROBE, server.url, json.dumps(sizes)], env=env,
                             cwd=str(Path(__file__).resolve().parents[1]), capture_output=True, text=True,
                             timeout=240, check=False, creationflags=NO_WINDOW)
    finally:
        server.stop()
        settings.close()
    if run.returncode == 3:
        pytest.skip("pywebview or WebView2 is not available here")
    assert run.returncode == 0, run.stderr[-800:]
    measured = json.loads(run.stdout.strip().splitlines()[-1])
    assert [result["size"] for result in measured] == sizes
    for result in measured:
        before, after = result["pending"]["cards"], result["loaded"]["cards"]
        where = f"{result['size']} (page {result['pending']['vw']} x {result['pending']['vh']})"
        assert result["settled"], f"{where}: the page did not settle: {after}"
        assert set(before) == set(after), f"{where}: cards came or went: {sorted(set(before) ^ set(after))}"
        assert {"by-model", "threads", "fast"} <= set(before)
        assert all(before[key]["state"] == "pending" for key in ("by-model", "threads", "fast")), \
            f"{where}: the page was not measured while it waited for its reports: {before}"
        assert all(card["state"] == "ready" for card in after.values()), f"{where}: {after}"
        moved = {key: (before[key]["h"], after[key]["h"]) for key in before if abs(before[key]["h"] - after[key]["h"]) > 1}
        assert not moved, f"{where}: cards changed height when their report landed (placeholder, then real): {moved}"


# ── Dev server and the fake state ──────────────────────────────────────────────────

@pytest.mark.parametrize("scenario, status, session_pct, severity", [
    ("normal", m.ApiStatus.LIVE, 13.0, "normal"),
    ("warning", m.ApiStatus.LIVE, 72.0, "warning"),
    ("critical", m.ApiStatus.LIVE, 93.0, "critical"),
    ("stale", m.ApiStatus.STALE, 13.0, "normal"),
])
def test_fake_state_scenarios(scenario: str, status: m.ApiStatus, session_pct: float, severity: str) -> None:
    state = devserver.fake_state(scenario, NOW)
    assert state.status is status
    session = state.usage.session  # type: ignore[union-attr]
    assert session.percent == session_pct and session.severity == severity
    assert state.plan.name == "Max 5x" and state.plan.monthly_price_usd == 100.0
    month = state.windows["month"].totals
    assert month.cost_usd == pytest.approx(1659.14, abs=0.05)
    assert month.cache_hit_rate == pytest.approx(0.964, abs=0.001)
    assert month.thinking / month.output == pytest.approx(0.38, abs=0.001)
    assert sum(t.cost_usd for t in state.windows["month"].by_model.values()) == pytest.approx(month.cost_usd)
    assert state.windows["session"].totals.cost_usd == pytest.approx(31.07)


def test_fake_state_rejects_unknown_scenarios() -> None:
    with pytest.raises(ValueError):
        devserver.fake_state("sunny", NOW)


def test_devserver_serves_the_real_api_with_a_throwaway_settings_file(tmp_path: Path,
                                                                    themes_module: types.ModuleType) -> None:
    server, settings = devserver.make_server("critical", 0, settings_dir=tmp_path / "dev")
    server.start()
    try:
        payload = json.loads(request(server, "GET", "/api/state")[2])
        assert payload["state"]["usage"]["limits"][0]["percent"] == 93.0
        assert payload["dev"] is True
        assert payload["state"]["unpriced_models"] == ["claude-opus-6-preview"]
        assert request(server, "POST", "/api/settings", body=b'{"reduce_motion": true}')[0] == 200
        settings.close()  # flush the debounced save before checking the file
        assert (tmp_path / "dev" / "devserver-settings.json").exists()
    finally:
        server.stop()
        settings.close()


def test_the_devserver_never_touches_the_run_entry(tmp_path: Path, registry: dict[str, Any]) -> None:
    """The dev server is a dev ApiServer, so its "Start with Windows" switch needs no patching of the
    startup module (devserver used to replace startup.set_enabled in main() only)."""
    server, settings = devserver.make_server("normal", 0, settings_dir=tmp_path / "dev")
    server.start()
    try:
        assert post_json(server, "/api/settings", {"launch_on_startup": False})[0] == 200
        assert post_json(server, "/api/settings", {"launch_on_startup": True})[0] == 200
        state = json.loads(request(server, "GET", "/api/state")[2])
        assert state["dev"] is True and state["settings"]["launch_on_startup"] is True
    finally:
        server.stop()
        settings.close()
    assert registry["reads"] == 0 and registry["writes"] == [] and registry["deletes"] == 0


def read_devserver_page(child: subprocess.Popen, port: int, timeout: float = 30.0) -> bytes:
    """The page a dev server child serves at the address it prints (``devserver ... url=http://127.0.0.1:PORT/?k=KEY``).

    Also checks that the same page is refused to a caller without the key: the token is written into it.
    """
    box: queue.Queue[bytes] = queue.Queue()
    threading.Thread(target=lambda: box.put(child.stdout.readline()), daemon=True).start()
    line = box.get(timeout=timeout).decode("utf-8", "replace")
    found = re.search(r"\burl=(\S+)", line)
    assert found, f"the dev server printed no address: {line!r}"
    address = found.group(1)
    assert f"127.0.0.1:{port}/?k=" in address
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/")
        bare = conn.getresponse()
        bare.read()
        assert bare.status == 401
        conn.request("GET", address.split(f":{port}", 1)[1])
        response = conn.getresponse()
        assert response.status == 200
        return response.read()
    finally:
        conn.close()


@ui_only
def test_devserver_process_answers_on_loopback(tmp_path: Path) -> None:
    """Starts the real dev server as a child process, as a reviewer would, and calls it."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = dict(os.environ, **REAL_PROFILE_ENV, USAGE_MONITOR_APPDATA_DIR=str(tmp_path / "dev"))
    child = subprocess.Popen([sys.executable, net_guard.__file__, "-m", "usage_monitor.ui.devserver", "--port", str(port),
                              "--scenario", "warning", "--offline"], env=env, cwd=str(Path(__file__).resolve().parents[1]),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
    try:
        page = read_devserver_page(child, port, timeout=20.0)
        assert b'name="monitor-token" content="' in page
        token = page.decode("utf-8").split('name="monitor-token" content="', 1)[1].split('"', 1)[0]
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/api/state", headers={TOKEN_HEADER: token})
        response = conn.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["state"]["status"] == "live"
    finally:
        child.terminate()
        child.wait(timeout=10)
    assert net_guard.child_refusals(child.stderr.read().decode("utf-8", "replace")) == []    # the guard was on: no step off

"""The "no English left" scan (#89; tests/english_left.py): under the pseudo-locale, the widgets draw and the dashboard
shows the English tests/fixtures/english_left.json lists, no more and no less. More means English text that did not go
through the catalog. Less means an extraction ticket moved some into it, and strikes those lines with
``python tests/english_left.py --record``, which adds nothing unless told to, so the list only shrinks, to nothing
after L16 (#101).

The widgets' scan runs the frame dump in a fresh Python, as the golden frames do. The dashboard's runs node and the
dev server, so it needs USAGE_MONITOR_UI_TESTS=1, like every test that starts node."""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

import english_left
import net_guard
from conftest import OFF_LOOPBACK
from english_left import (DASHBOARD_MARKS, PRODUCT, WIDGET_MARKS, english, entry, html_blocks, html_english, html_texts,
                          scan_english)
from usage_monitor import casing, i18n, themes

UI_TESTS = os.environ.get("USAGE_MONITOR_UI_TESTS") == "1"
ui_only = pytest.mark.skipif(not UI_TESTS, reason="needs USAGE_MONITOR_UI_TESTS=1 (starts node and the dev server)")
STRIKE = "python tests/english_left.py --record"
P = i18n.pseudo_text


def node() -> str:
    """The node executable, which each dashboard scan's test asks for first. A machine without it skips; CI (CI=true) fails
    instead. The plain run never gets here, as in test_webui.py (#135): a test that starts node is ui_only, so one that
    reaches this without USAGE_MONITOR_UI_TESTS=1 lacks the mark, and fails before node starts."""
    if not UI_TESTS:
        pytest.fail("this test starts node, which the plain run never does: give it @ui_only (USAGE_MONITOR_UI_TESTS=1)")
    found = shutil.which("node")
    if found is None:
        if os.environ.get("CI"):
            pytest.fail("node is not installed on this CI runner, so the dashboard cannot be scanned")
        pytest.skip("node is not installed")
    return found


def same_as_record(half: str, now: dict[str, str]) -> None:
    was = english_left.recorded()[half]
    new = sorted(set(now) - set(was))
    assert not new, (f"{len(new)} English {half} texts the record does not have. Put new text through the catalog. If "
                     f"the English was only reworded, or the dev server's data changed, record with {STRIKE} {half} "
                     f"--allow-new. Each with where it was first seen: " + "; ".join(f"{t!r} at {now[t]}" for t in new[:30]))
    gone = sorted(set(was) - set(now))
    assert not gone, f"{len(gone)} recorded {half} texts are no longer English: strike them ({STRIKE} {half}): {gone[:40]}"


# ── The scans against the record ─────────────────────────────────────────────────────────────────────────────────

def test_the_widgets_draw_only_the_english_on_record() -> None:
    same_as_record("widgets", english_left.widgets())


@ui_only
def test_the_dashboard_shows_only_the_english_on_record() -> None:
    node()
    same_as_record("dashboard", english_left.dashboard())


@ui_only
def test_the_update_run_passes_reach_every_phase(tmp_path: Path) -> None:
    """#58: each update-run pass offers a release the monitor installs itself (with the check's info, so Settings has one on
    offer) and answers GET /api/update/status with one state of a run; Settings, opened, shows that state at its first ask,
    and so does the update banner on Overview and About (#114). So the scan above sees every text of the update's block, in
    the pseudo-locale, in both places. Lost and gone need three timed asks, and the scan's timers never fire: the page tests
    hold those."""
    node()
    import update_check

    runs = [name for name in english_left.PASSES["normal"] if name.startswith("update-run:")]
    assert runs == [f"update-run:{state}" for state in english_left.UPDATE_RUNS]
    assert {state[len("failed-"):] for state in english_left.UPDATE_RUNS if state.startswith("failed-")} == set(update_check.REASONS)
    snapshots = english_left.scan_dashboard("normal", runs, tmp_path)["snapshots"]
    shown = {s["pass"]: s["body"] for s in snapshots if s["step"] == "settings"}
    banners = {(s["pass"], s["step"]): s["body"] for s in snapshots if s["step"] in ("overview", "about")}
    steps = {"downloading": ["now", "next", "next"], "unknown": ["now", "next", "next"], "connecting": ["now", "next", "next"],
             "checking": ["done", "now", "next"], "starting": ["done", "done", "now"], "restarting": ["done", "done", "now"],
             "stalled": ["stalled", "next", "next"]}
    failed_in = {"digest": ["done", "failed", "next"], "helper": ["done", "done", "failed"]}
    for state in english_left.UPDATE_RUNS:
        body = shown[f"update-run:{state}"]
        block = re.search(r'<div class="(nm-uprog[^"]*)" id="set-update-progress"([^>]*)>', body)
        assert block and "hidden" not in block.group(2), state
        code = state[len("failed-"):] if state.startswith("failed-") else ""
        wanted = steps.get(state) or failed_in.get(code, ["failed", "next", "next"])
        assert re.findall(r'data-step="(\w+)"', body) == wanted, state
        assert block.group(1) == ("nm-uprog is-crit" if code else "nm-uprog is-warn" if state == "stalled" else "nm-uprog"), state
        line = re.search(r'data-part="line"[^>]*>(.*?)</p>', body).group(1)
        assert line.startswith("[") and line.endswith("]"), (state, line)              # the pseudo-locale's, not English
        for page in ("overview", "about"):                                              # the banner's run (#114)
            other = banners[(f"update-run:{state}", page)]
            run = re.search(r'<div class="(nm-uprog[^"]*)" id="update-banner-progress"([^>]*)>(.*?)</p></div>', other)
            assert run and "hidden" not in run.group(2) and 'aria-live="off"' in run.group(2), (state, page)
            assert run.group(1) == block.group(1), (state, page)
            assert re.findall(r'data-step="(\w+)"', run.group(3)) == wanted, (state, page)
            assert re.search(r'data-part="line"[^>]*>(.*?)$', run.group(3)).group(1) == line, (state, page)
    assert "data-pending" in shown["update-run:unknown"] and "data-pending" in shown["update-run:connecting"]
    assert 'class="nm-cells hot"' in shown["update-run:failed-network"]


@ui_only
def test_the_update_said_passes_reach_every_outcome(tmp_path: Path) -> None:
    """#97: each update-said pass offers a release the monitor installs itself and answers every update button's POST one
    way; Settings' three buttons and the banner's Update now and Skip this version are pressed. So the scan above sees every
    line an update button can say, in the pseudo-locale: each step shows its key's pseudo text, and every key is seen."""
    node()
    english = json.loads((english_left.WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    said = [name for name in english_left.PASSES["normal"] if name.startswith("update-said:")]
    assert said == [f"update-said:{answer}" for answer in english_left.UPDATE_SAID]

    def line(key: str, **values: str) -> str:
        text = P(english[key])
        for name, value in values.items():
            text = text.replace("{" + name + "}", value)
        return text

    def status(name: str) -> str:
        return f"settings.update.status.{name}"

    def failed(op: str, reason: str) -> str:
        return line(f"settings.update.failed.{op}.{reason}", status="502")

    refusals = ("error", "internal", "unavailable", "token", "http", "lost")
    wanted: dict[tuple[str, str], tuple[str | None, str | None]] = {}    # (pass, step): (Settings' line, the banner's line)
    results = {"found": ("found", "browser"), "none": ("up_to_date", "not_started"), "unchecked": ("unreached", "installer")}
    for answer, (check, apply) in results.items():
        name = f"update-said:{answer}"
        wanted[(name, "settings:check-update")] = (line(status(check)), None)
        if apply != "installer":                             # the installer's line hides under the run's block (#58)
            wanted[(name, "settings:install-update")] = (line(status(apply)), None)
        wanted[(name, "settings:skip-update")] = (line(status("skipping")), None)
        wanted[(name, "overview:update-now")] = (None, line(status(apply)))
    for reason in refusals:
        name = f"update-said:{reason}"
        wanted[(name, "settings:check-update")] = (failed("check", reason), None)
        wanted[(name, "settings:install-update")] = (failed("install", reason), None)
        wanted[(name, "settings:skip-update")] = (failed("skip", reason), None)
        wanted[(name, "overview:update-now")] = (None, failed("install", reason))
        wanted[(name, "overview:update-skip")] = (None, failed("skip", reason))
    wanted[("update-said:hang", "settings:check-update again")] = (line(status("checking")), None)   # at the next draw
    wanted[("update-said:hang", "settings:install-update")] = (line(status("installing")), None)
    wanted[("update-said:hang", "settings:skip-update")] = (line(status("skipping")), None)
    wanted[("update-said:hang", "overview:update-now")] = (None, line(status("installing")))

    def shown(body: str, pattern: str) -> str | None:
        found = re.search(pattern, body, re.S)
        return html.unescape(found.group(1)) if found else None

    seen: dict[tuple[str, str], tuple[str | None, str | None]] = {}
    for snap in english_left.scan_dashboard("normal", said, tmp_path)["snapshots"]:
        settings = shown(snap["body"], r'<p class="nm-status" id="set-update-status" role="status"[^>]*>(.*?)</p>')
        banner = shown(snap["body"], r'<div class="nm-update".*?<p class="nm-status" role="status"[^>]*>(.*?)</p>')
        seen[(snap["pass"], snap["step"])] = (settings, banner)
    for where, (settings, banner) in wanted.items():
        if where in seen:                                    # a step that showed what an earlier one did is not kept again
            got = seen[where]
            assert (settings is None or got[0] == settings) and (banner is None or got[1] == banner), (where, got)
    in_settings = {pair[0] for pair in seen.values() if pair[0]}
    in_banner = {pair[1] for pair in seen.values() if pair[1]}
    for settings, banner in wanted.values():
        assert settings is None or settings in in_settings, settings
        assert banner is None or banner in in_banner, banner
    assert all(text.startswith("[") and text.endswith("]") for text in in_settings | in_banner), sorted(in_settings | in_banner)


@ui_only
def test_the_status_passes_show_only_pseudo_and_102s_details(tmp_path: Path) -> None:
    """#98: the passes for the statuses no scenario shows, a link that is lost, figures gone old and the Gates theme. Each shows
    its own words in the pseudo-locale (the header's link word, the old figures' banner, Gates' own link word, in the Gates
    theme). Since #102 the status detail too: the page words the detail the data layer sends beside its English, so none of
    the four English details shows and the passes add no English to the record."""
    node()
    english = json.loads((english_left.WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    statuses = [f"status:{code}" for code in english_left.STATUS_DETAILS]
    passes = [*statuses, *english_left.LOOK_PASSES]
    assert set(passes) <= set(english_left.PASSES["normal"])
    result = english_left.scan_dashboard("normal", passes, tmp_path)
    by_pass: dict[str, list[dict[str, Any]]] = {}
    for snap in result["snapshots"]:
        by_pass.setdefault(snap["pass"], []).append(snap)

    def shows(name: str, text: str) -> bool:
        return any(html.escape(text, quote=False) in snap["body"] for snap in by_pass.get(name, []))

    for code, detail in english_left.STATUS_DETAILS.items():
        assert shows(f"status:{code}", P(english[f"header.link.{code}"])), code
        assert not shows(f"status:{code}", detail), code
        lead = {"offline": "status.detail.offline_next", "rate_limited": "status.detail.rate_limited_next"}.get(code, f"status.detail.{code}")
        assert shows(f"status:{code}", P(english[lead]).split("{")[0]), code
    assert shows("link-lost", P(english["header.link.lost"]))
    assert shows("reports-stale", P(english["banner.stats.old_title"]))
    gates = by_pass.get("gates", [])
    assert gates and all(snap["theme"] == "gates" for snap in gates)
    assert shows("gates", P(english["page.gates.link.live"])) and not shows("gates", P(english["header.link.live"]))
    found = set(scan_english(result))
    four = {entry(text) for text in english_left.STATUS_DETAILS.values()}
    recorded = set(english_left.recorded()["dashboard"])
    assert not four & found and not four & recorded, sorted(four & (found | recorded))
    assert found <= recorded, f"English these passes add: {sorted(found - recorded)}"


@ui_only
def test_the_statistics_passes_show_only_pseudo_and_102s(tmp_path: Path) -> None:
    """#99: #98's status, link-lost, stale and Gates passes open Cost & value, Efficiency and History too, and the export
    passes press History's two buttons for every outcome. In each of those passes each statistics page shows its heading in
    the pseudo-locale; in the stale pass, after Refresh, the old figures' banner; in Gates, the Gates theme. Each export pass
    shows its line's pseudo words, and the export line's data English (DATA_ENGLISH: the browser's "Failed to fetch", decision
    6, and the save dialog's Python error) shows as it came, marked as data (lang="en" translate="no", as a path), so the
    scan skips it. They add no English to the record: #102 words the four status details."""
    node()
    english = json.loads((english_left.WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    statuses = [f"status:{code}" for code in english_left.STATUS_DETAILS]
    exports = [f"export:{answer}" for answer in english_left.EXPORT_ANSWERS]
    passes = [*statuses, *english_left.LOOK_PASSES, *exports]
    assert set(passes) <= set(english_left.PASSES["normal"])
    result = english_left.scan_dashboard("normal", passes, tmp_path)
    snaps: dict[str, list[dict[str, Any]]] = {}
    for snap in result["snapshots"]:
        snaps.setdefault(snap["pass"], []).append(snap)

    def shows(name: str, text: str, step: str | None = None) -> bool:
        return any(html.escape(text, quote=False) in snap["body"] for snap in snaps.get(name, [])
                   if step is None or snap["step"] == step)

    def lead(key: str) -> str:                  # a sentence's pseudo words before its first placeholder
        return P(english[key]).split("{")[0]

    pages = ("cost", "efficiency", "history")
    for name in (*statuses, "link-lost", "gates"):
        for page in pages:
            assert shows(name, P(english[f"heading.{page}.title"]), page), (name, page)
    assert all(snap["theme"] == "gates" for snap in snaps["gates"])
    for page in pages:
        assert shows("reports-stale", P(english["banner.stats.old_title"]), page + ":refresh"), page
    lines = {"preparing": ["history.export.preparing"], "saved": ["history.export.saved"],
             "unnamed": ["history.export.saved", "history.export.chosen_file"], "cancelled": ["history.export.cancelled"],
             "error": ["history.export.failed"], "unknown": ["history.export.failed", "history.export.reason_unknown"],
             "throws": ["history.export.no_dialog"], "downloaded": ["history.export.downloaded"],
             "http": ["history.export.failed", "history.export.reason_http"], "failed": ["history.export.failed"],
             "unreadable": ["history.export.failed", "history.export.reason_download"]}
    assert set(lines) == set(english_left.EXPORT_ANSWERS)
    for answer, keys in lines.items():
        for key in keys:
            assert shows(f"export:{answer}", lead(key)), (answer, key)
    for name, text in english_left.DATA_ENGLISH.items():
        marked = '<span class="nm-path" lang="en" translate="no">' + html.escape(text, quote=False) + "</span>"
        assert shows(name, P(english["history.export.failed"]).split("{")[0]) and any(marked in snap["body"] for snap in snaps[name]), name
    found = set(scan_english(result))
    recorded = set(english_left.recorded()["dashboard"])
    assert not {entry(text) for text in english_left.DATA_ENGLISH.values()} & found
    assert found <= recorded, f"English these passes add: {sorted(found - recorded)}"     # #102 words the status details


@ui_only
def test_the_theme_picker_and_gates_settings_are_scanned(tmp_path: Path) -> None:
    """#100 (its critic 3): the theme picker's buttons have no data-action, so the actions pass presses each of them itself, a
    theme card and a colour each on a page opened afresh, and the Gates pass opens Settings and About and presses Gates' own
    colours and modes. Each line it saves is the status line's pseudo words around the name (a theme's or a colour's,
    translate="no") or Gates' own word for the colour or the mode, which the dev server never saw: the scan answers the change
    itself, so every pass keeps the scenario's theme. No English these passes show is off the record."""
    node()
    english = json.loads((english_left.WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    result = english_left.scan_dashboard("normal", ["actions", "gates"], tmp_path)
    steps = {(snap["pass"], snap["step"]): snap for snap in result["snapshots"]}
    saved = P(english["settings.status.saved"]).split("{")[0]

    def status(snap: dict[str, Any]) -> str:
        found = re.search(r'id="set-status"[^>]*>(.*?)</p>', snap["body"])
        return found.group(1) if found else ""

    actions = {step for (name, step) in steps if name == "actions" and step.startswith("settings:data-")}
    assert {f"settings:data-theme-id={theme}" for theme in themes.all_themes()} <= actions, sorted(actions)
    assert len([step for step in actions if step.startswith("settings:data-accent=")]) == 6, sorted(actions)
    for step in actions:
        line = status(steps[("actions", step)])
        assert line.startswith(saved) and '<span translate="no">' in line, (step, line)
        assert steps[("actions", step)]["theme"] == "nostromo", step
    gates = {step: snap for (name, step), snap in steps.items() if name == "gates"}
    assert {"settings", "about"} <= set(gates) and all(snap["theme"] == "gates" for snap in gates.values())
    for mode in ("system", "dark", "light"):
        line = status(gates[f"settings:data-mode={mode}"])
        assert line == html.escape(P(english["settings.status.saved"]).replace("{setting}", P(english[f"settings.setting.mode_{mode}"])),
                                   quote=False), (mode, line)
    for accent in ("system", "blue", "teal", "purple", "rose", "orange", "green"):
        line = status(gates[f"settings:data-accent={accent}"])
        assert line == html.escape(P(english["settings.status.saved"]).replace("{setting}", P(english[f"nav.colour.title.{accent}"])),
                                   quote=False), (accent, line)
        assert html.escape(P(english[f"settings.theme.accent.{accent}"]), quote=False) in gates["settings"]["body"], accent
    assert not result["problems"]
    found = set(scan_english(result))
    assert found <= set(english_left.recorded()["dashboard"]), sorted(found - set(english_left.recorded()["dashboard"]))


def test_the_made_up_supporters_are_names_the_scan_takes_out(tmp_path: Path) -> None:
    """#121: the scan's dev server shows About the dev server's made-up supporters list (devserver.DEV_SUPPORTERS), never the
    live one, so the scan stays on 127.0.0.1 and its record does not follow live data. Its tiers and names are data, taken
    out as names, so the record holds none of them; About's own words stay in the scan. Taking a name out hides any text
    that holds it, so none of them is page text, a recorded entry or part of another name."""
    from usage_monitor.ui import devserver

    names = english_left.dashboard_supporter_names()
    every = english_left.dashboard_names()
    assert names and set(names) <= set(every)
    page = "\n".join((english_left.WEBUI / name).read_text(encoding="utf-8").lower()
                     for name in ("app.js", "index.html", "i18n/en.json"))
    recorded = english_left.recorded()["dashboard"]
    others = [name for name in every if name not in names]
    for name in names:
        assert name.lower() not in page, name
        assert not [text for text in recorded if name.lower() in text.lower()], name
        assert not [other for other in others if name.lower() in other.lower()], name
    server, settings = english_left.scan_server("normal", tmp_path)
    try:
        assert server._supporters._opener is devserver.dev_supporters
        payload = server._supporters.get()
    finally:
        settings.close()
    made_up = [name for group in payload["tiers"] for name in (group["tier"], *group["names"])]
    assert payload["error"] is None and made_up == ["Example tier one", "Avery Example", "Rowan Sample", "Example tier two",
                                                    "Mira Placeholder"]
    assert set(names) == {*made_up, *(name.upper() for name in made_up)}
    assert english(made_up) == set(made_up) and english([" · ".join(made_up)], names) == set()     # English, taken out
    assert not hasattr(english_left, "SCAN_SUPPORTERS")                          # one made-up list, the dev server's


class FakeNode:
    """tests/english_scan.js in english_left's place: runs ``during`` (with the guard's state then) and answers a clean scan."""

    def __init__(self, during: Any = None) -> None:
        self.during = during
        self.runs: list[list[str]] = []

    def run(self, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.runs.append(args)
        if self.during is not None:
            self.during()
        return subprocess.CompletedProcess(args, 0, json.dumps({"shell": "", "snapshots": [], "problems": []}), "")


def test_the_scan_fails_when_anything_leaves_loopback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                      guarded: list[str]) -> None:
    """While the scan runs, a step off 127.0.0.1 in its process (here a lookup of GitHub's raw host, as the live supporters
    list made) fails the scan, even when what took it swallowed the error: scan_dashboard reads tests/net_guard.py's record."""
    def lookup() -> None:
        try:
            socket.getaddrinfo("raw.githubusercontent.com", 443)
        except OSError:
            pass                                                                # swallowed, as the supporters list does

    fake = FakeNode(lookup)
    monkeypatch.setattr(english_left, "shutil", types.SimpleNamespace(which=lambda name: "node"))
    monkeypatch.setattr(english_left, "subprocess", types.SimpleNamespace(run=fake.run))
    with net_guard.refusals() as caught, pytest.raises(RuntimeError, match=r"must not leave 127\.0\.0\.1"):
        english_left.scan_dashboard("normal", ["dev"], tmp_path)
    assert len(fake.runs) == 1 and len(caught) == 1 and "raw.githubusercontent.com" in caught[0]
    assert [call for call in guarded if call.startswith(OFF_LOOPBACK)] == []


def test_the_scan_installs_the_guard_itself(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, guarded: list[str]) -> None:
    """The scan's own Python (``english_left.py --here dashboard``, a fresh child) has no conftest.py: scan_dashboard installs
    the guard, which is in place while node runs."""
    seen: list[bool] = []
    fake = FakeNode(lambda: seen.append(net_guard.installed()))
    monkeypatch.setattr(english_left, "shutil", types.SimpleNamespace(which=lambda name: "node"))
    monkeypatch.setattr(english_left, "subprocess", types.SimpleNamespace(run=fake.run))
    net_guard.uninstall()
    try:
        assert not net_guard.installed()
        english_left.scan_dashboard("normal", ["dev"], tmp_path)
    finally:
        net_guard.install()
    assert seen == [True]


@ui_only
def test_the_scans_about_page_lists_the_made_up_supporters(tmp_path: Path, guarded: list[str]) -> None:
    """The scan's About, end to end: node asks the scan's dev server for /api/supporters and the card lists every made-up
    tier and name, with no reason line (a list that failed to load would have one)."""
    node()
    from usage_monitor.ui import devserver

    cards = [re.search(r'<section[^>]*data-card="about-supporters".*?</section>', snap["body"], re.S)
             for snap in english_left.scan_dashboard("normal", ["dev"], tmp_path)["snapshots"] if snap["step"] == "about"]
    assert len(cards) == 1 and cards[0]
    card = cards[0].group(0)
    for group in devserver.DEV_SUPPORTERS["tiers"]:
        for name in (group["tier"], *(member if isinstance(member, str) else member["name"] for member in group["members"])):
            assert f">{html.escape(name)}<" in card, name
    assert "Reason:" not in card


class _Counted(BaseHTTPRequestHandler):
    """A tiny server on 127.0.0.1 for the scan's origin test: answers each path from ``self.server.files`` and counts."""

    def do_GET(self) -> None:  # noqa: N802 (http.server's name)
        self.server.asked.append(self.path)                                     # type: ignore[attr-defined]
        body = self.server.files.get(self.path.split("?", 1)[0], "")             # type: ignore[attr-defined]
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8" if body.startswith("<") else "text/javascript")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:
        pass


@ui_only
def test_the_scan_asks_its_dev_server_alone(tmp_path: Path) -> None:
    """tests/english_scan.js asks only the server its page came from (#121): a request or a script off that origin is a
    problem and is never made, and a page that is not on 127.0.0.1 is not scanned at all. Both servers here are on
    127.0.0.1, so the test itself never leaves the PC."""
    found = node()
    servers = []
    for files in ({}, {}):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Counted)
        server.files, server.asked = files, []                                  # type: ignore[attr-defined]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
    page, other = servers
    elsewhere = f"http://127.0.0.1:{other.server_port}"
    page.files.update({                                                         # type: ignore[attr-defined]
        "/": f'<!DOCTYPE html><html lang="pseudo"><head><title>t</title><script src="/static/x.js"></script>'
             f'<script src="{elsewhere}/static/y.js"></script></head><body><main id="main"></main></body></html>',
        "/static/x.js": f'fetch("{elsewhere}/api/state").then(function () {{}}, function () {{}});'})

    def scan(url: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([found, str(english_left.SCAN_JS), str(english_left.WEBUI), url,
                               str(int(english_left.SCAN_NOW.timestamp() * 1000)), json.dumps(["dev"])],
                              env={**os.environ, "TZ": english_left.NODE_TZ}, capture_output=True, encoding="utf-8",
                              timeout=120, check=False, creationflags=english_left.NO_WINDOW)

    try:
        done = scan(f"http://127.0.0.1:{page.server_port}/")
        assert done.returncode == 0 and not done.stderr.strip(), done.stderr[-2000:]
        problems = json.loads(done.stdout)["problems"]
        assert sorted(problem.split(": ", 1)[1] for problem in problems) == [
            f"a request off the dev server: {elsewhere}/api/state", f"a script off the dev server: {elsewhere}/static/y.js"], problems
        assert other.asked == [] and "/static/x.js" in page.asked                # type: ignore[attr-defined]
        asked = len(page.asked)                                                 # type: ignore[attr-defined]
        refused = scan(f"http://localhost:{page.server_port}/")
        assert refused.returncode != 0 and "on 127.0.0.1 only" in refused.stderr, refused.stderr[-2000:]
        assert len(page.asked) == asked and other.asked == []                   # type: ignore[attr-defined]
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


@ui_only
def test_the_language_trial_pass_shows_the_previous_half_in_english_alone(tmp_path: Path) -> None:
    """#115: the prompt after a language change. The language-trial pass shows a trial from English on the Overview and
    Settings, its count at 15 seconds and at 1: the prompt's own half and each button's first line are the pseudo-locale's;
    its previous half and each button's second line are en.json's words marked lang="en" (english_scan.js reads them apart,
    and scan_dashboard holds them: trial_previous_problems), so the scan skips them and the pass adds no English to the
    record. The check finds a previous half that is not English's words."""
    node()
    english = json.loads((english_left.WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert set(english_left.TRIAL_PASSES) <= set(english_left.PASSES["normal"])
    result = english_left.scan_dashboard("normal", list(english_left.TRIAL_PASSES), tmp_path)
    trials = result["trials"]
    assert [seen["step"] for seen in trials] == ["overview:15", "settings:15", "overview:1", "settings:1"]
    sentence = {count: english["language.trial.body"][form].replace("{language}", "English").replace("{count}", count)
                for count, form in (("15", "other"), ("1", "one"))}
    assert [seen["previous"]["body"] for seen in trials] == [sentence["15"]] * 2 + [sentence["1"]] * 2
    for seen in trials:
        assert [button["lines"][0] for button in seen["buttons"]] == [
            {"text": P(english[key]), "lang": None} for key in english_left.TRIAL_BUTTON_KEYS.values()], seen["buttons"]
    title = html.escape(P(english["language.trial.title"]), quote=False)
    assert len(result["snapshots"]) == 4 and all(title in snap["body"] for snap in result["snapshots"])
    assert english_left.trial_previous_problems(result, english_left.TRIAL_PASSES) == []
    found = set(scan_english(result))
    assert entry(english["language.trial.title"]) not in found and not found - set(english_left.recorded()["dashboard"]), sorted(found)
    seen = trials[0]
    for name, changed in [("title", {"previous": {**seen["previous"], "title": P(english["language.trial.title"])}}),
                          ("count", {"previous": {**seen["previous"], "body": sentence["15"].replace("seconds", "second")}}),
                          ("name", {"previous": {**seen["previous"], "name": {**seen["previous"]["name"], "translate": None}}}),
                          ("button", {"buttons": [{**seen["buttons"][0], "lines": seen["buttons"][0]["lines"][:1]}, seen["buttons"][1]]}),
                          ("halves", {"halves": ["previous", "previous"]})]:
        assert len(english_left.trial_previous_problems({"trials": [{**seen, **changed}]}, english_left.TRIAL_PASSES)) == 1, name
    assert english_left.trial_previous_problems({}, english_left.TRIAL_PASSES) == ["the language-trial pass read no prompt"]
    assert english_left.trial_previous_problems({}, ["dev"]) == []


def test_the_export_passes_are_the_scans_own() -> None:
    """english_left.py's EXPORT_ANSWERS are tests/english_scan.js's (#99), and DATA_ENGLISH is what the scan's answers make the
    page show as data: the save dialog's error as the scan's dialog gives it, and the browser's words for a request that
    could not be made as the scan's fetch fails with them (Chromium's and WebView2's own)."""
    source = english_left.SCAN_JS.read_text(encoding="utf-8")
    table = re.search(r"^const EXPORT_ANSWERS = \{(.*?)^\};$", source, re.S | re.M)
    assert table and tuple(re.findall(r"^  (\w+): \{", table.group(1), re.M)) == english_left.EXPORT_ANSWERS
    error = re.search(r'error: \{ bridge: \{ ok: false, error: "(.*?)" \} \}', table.group(1)).group(1)
    assert json.loads('"' + error + '"') == english_left.DATA_ENGLISH["export:error"]
    assert "failed: { route: \"fail\" }" in table.group(1)
    assert 'Promise.reject(new TypeError("Failed to fetch"))' in source and english_left.DATA_ENGLISH["export:failed"] == "Failed to fetch"
    assert set(english_left.DATA_ENGLISH) <= {f"export:{answer}" for answer in english_left.EXPORT_ANSWERS}


def test_the_status_details_are_the_data_layers_and_off_the_record() -> None:
    """#98's status passes send the detail the data layer gives each status: its English (details.english) and, since #102,
    its code and values beside it, which the page words, so the record holds none of the four any more. (The record's
    dashboard half is empty since #102: the check below holds trivially; the scan against the record,
    test_the_dashboard_shows_only_the_english_on_record, is what proves the page shows none.)"""
    from usage_monitor.data import details

    assert set(english_left.STATUS_DETAILS) == set(english_left.STATUS_DETAIL_CODES) == {"offline", "rate_limited", "paused", "loading"}
    for code, sent in english_left.STATUS_DETAIL_CODES.items():
        assert details.english(details.Detail(sent["code"], sent["values"])) == english_left.STATUS_DETAILS[code], code
    assert english_left.STATUS_DETAILS["paused"] == details.english(details.Detail(details.PAUSED))
    assert english_left.STATUS_DETAILS["loading"] == details.english(details.Detail(details.LOADING))
    offline, limited = details.offline("timed_out"), details.Detail(details.RATE_LIMITED)
    assert english_left.STATUS_DETAILS["offline"].startswith(details.english(offline) + "; next try at ")
    assert english_left.STATUS_DETAILS["rate_limited"].startswith(details.english(limited) + "; next try at ")
    recorded = set(english_left.recorded()["dashboard"])
    for text in english_left.STATUS_DETAILS.values():
        assert entry(text) not in recorded and english([text]), text


def test_the_record_holds_sorted_entries_each_of_them_english() -> None:
    record = english_left.recorded()
    assert set(record) == set(english_left.HALVES)
    for half, texts in record.items():
        assert texts == sorted(set(texts)), half
        assert [t for t in texts if entry(t) != t] == [], half                 # written as the scan writes them
        assert english(texts, ()) == set(texts), half                          # each is English on its own


# ── Telling English from the pseudo-locale ───────────────────────────────────────────────────────────────────────

def test_a_word_the_pseudo_locale_made_is_not_english_and_a_plain_one_is() -> None:
    assert english([P("Resets {time}"), P("Weekly"), "42%", "1,234.5", "—", "4:12", "x", "RESETS 4:12 PM"]) == {
        "RESETS #:## PM"}
    assert english_left.MAPPED_LETTERS == frozenset("aceginosuyACEGINOSUY")
    assert set("ıİğşéñ") <= english_left.PSEUDO_LETTERS and not english_left.PSEUDO_LETTERS & set("[] abcXYZ")


def test_a_pseudo_string_in_capitals_is_not_english_and_english_in_capitals_is() -> None:
    """#98: the page sets some catalog text in capitals itself (FMT.upper, tUpper). pseudo_text's dotless ı has no capital
    of its own outside Turkish, so its capital is a plain I: beside a look-alike it is the pseudo-locale's, while an
    English word in capitals keeps a plain letter that pseudo_text would have changed."""
    shouted = casing.upper(P("Uplink live"), "en")
    assert "I" in shouted and english([shouted]) == set()
    inside = P("Session").replace("]", " IT]")                   # English in capitals inside a pseudo string
    assert english(["UPLINK LIVE", "LINK " + shouted, "IT", inside]) == {"UPLINK LIVE", entry("LINK " + shouted), "IT",
                                                                          entry(inside)}


def test_english_with_accents_and_english_beside_a_pseudo_string_are_found() -> None:
    mixed = P("Resets") + " weekly 2%"
    assert english(["Café usage", "Señor", "Über", P("Cafe"), mixed, "Session " + P("Resets")]) == {
        "Café usage", "Señor", "Über", entry(mixed), entry("Session " + P("Resets"))}


def test_a_word_that_reads_the_same_both_ways_is_english_only_outside_a_pseudo_string() -> None:
    """"MB" and "PM" have no letter pseudo_text changes. Inside a pseudo string, even one markup split, they are its own
    words; anywhere else they are English."""
    split = "<p>" + P("{n} MB").replace("{n}", "<b>12</b>") + "</p>"
    runs = html_texts(split, "pseudo")
    assert runs[:2] == ["[", "12"] and runs[2].startswith("MB ") and html_english(split, "pseudo", ()) == set()
    assert html_english("<p>Total <b>12</b> MB</p>", "pseudo", ()) == {"Total", "MB"}
    assert english(["MB", "PM", "[MB]"]) == {"MB", "PM", "[MB]"}              # brackets with no pseudo word in them


def test_a_bracketed_string_cut_with_an_ellipsis_is_the_pseudo_locales() -> None:
    """A widget cuts a long word with an ellipsis (#94's fits), and the letters a cut leaves of a pseudo word can read
    the same both ways ("[THRÖTTLÉD" cut to "[THR…"). A run that ends inside its brackets with the ellipsis was cut
    from pseudo_text's string, so its words are the pseudo-locale's; English, and a word outside brackets or in closed
    ones, is still found."""
    cut = P("THROTTLED")[:4] + "…"
    assert cut == "[THR…" and english([cut]) == set()
    assert english(["THR…", "[THR…]", "[GUA…"]) == {"THR…", "[THR…]", "[GUA…"}


def test_a_bracketed_string_cut_with_dots_is_the_pseudo_locales() -> None:
    """Night City cuts with three dots, its own mark (#95), where the other skins cut with an ellipsis: a run that
    ends inside its brackets with them was cut too. English, and a word outside brackets or in closed ones, is still
    found."""
    cut = P("THROTTLED")[:4] + "..."
    assert cut == "[THR..." and english([cut]) == set()
    assert english(["THR...", "[THR...]", "[GUA..."]) == {"THR...", "[THR...]", "[GUA..."}


def test_a_name_a_cut_ends_inside_is_a_name() -> None:
    """A Night City band cuts its cause where the room ends, which can be inside the product's name (#95): "CLAUDE
    CO..." is the start of a name, not English. Only the name's start at a word's start goes, and only before a cut
    mark: English before it, a word that only looks like a name's start, and a name cut with no mark are found."""
    names = ("CLAUDE CODE",)
    cause = P("RELINK // USE {product}").replace("{product}", "CLAUDE CODE")
    for size in range(1, len("CLAUDE CODE")):
        cut = cause[:cause.index("CLAUDE") + size] + "..."
        assert english([cut], names) == set(), cut
    assert english(["USE CLAUDE CO...", "[ÜŞÉ XCLAUDE...", "[ÜŞÉ CLAUDE CO", "[ÜŞÉ CLAUDE CO…]"], names) == {
        "USE CLAUDE CO...", "[ÜŞÉ XCLAUDE...", "[ÜŞÉ CLAUDE CO", "[ÜŞÉ CLAUDE CO…]"}


def test_digits_fold_and_spaces_collapse() -> None:
    assert english(["Resets 4:12\u202fPM", "Resets  4:59 PM", " Resets 11:59 PM "]) == {"Resets #:## PM",
                                                                                         "Resets ##:## PM"}


def test_the_pseudo_locales_number_shapes_are_englishs_entries() -> None:
    """#91 (D15 of its plan): the page writes the pseudo-locale's numbers with U+202F groups and a U+00A0 before "%",
    which fold to English's entries, so the record never grows for them; a U+202F that is not between digits, and a
    U+00A0 that is not before "%", stay spaces."""
    assert english(["Session 34\u00a0% used", "1\u202f234 requests", "1\u202f234\u202f567 tokens"]) == {
        "Session ##% used", "#,### requests", "#,###,### tokens"}
    assert english(["Session 34% used", "1,234 requests"]) == {"Session ##% used", "#,### requests"}
    assert english(["Resets 4:12\u202fPM", "Used 34\u00a0of 50"]) == {"Resets #:## PM", "Used ## of ##"}


def test_a_wrapped_percent_folds_as_a_glued_one() -> None:
    """A widget's wrap gives the pseudo-locale's U+00A0 before "%" back as a plain space (engine.wrap_words), so a
    digit, a space and "%" are the entry a digit and "%" are (#93). A space before "%" with no digit before it stays."""
    assert entry("SESSION 13 %") == entry("SESSION 13\u00a0%") == entry("SESSION 13%") == "SESSION ##%"
    assert entry("(CAP 90 %). RESUMES") == "(CAP ##%). RESUMES"
    assert entry("CAP %") == "CAP %" and entry("13  %") == "## %"


def test_names_are_taken_out_before_a_run_is_judged() -> None:
    dashboard = (PRODUCT, *DASHBOARD_MARKS)
    assert english(["Claude Usage Monitor", "// Onboard Computer"], dashboard) == set()       # #101: the header's marks as written
    assert english(["About Claude Usage Monitor", "Claude usage"], dashboard) == {"About Claude Usage Monitor",
                                                                                   "Claude usage"}   # a widget mark
    widget = (PRODUCT, *WIDGET_MARKS, *english_left.skin_names())
    assert {"Claude Code", "CLAUDE CODE", "Fable", "FABLE"} <= set(widget)    # the sample states' scoped model
    assert english(["FABLE", "CLAUDE//USAGE", "Send Claude Code a message.", "FABLE WEEKLY"], widget) == {
        "Send Claude Code a message.", "FABLE WEEKLY"}


def test_a_toast_is_judged_with_its_data_taken_out_and_english_beside_it_is_found() -> None:
    """A toast holds data the scan must not take for English (#97): the names of the limits the sweep words, a command
    (/mcp), a currency code, a release version. Each is taken out, the codes, commands and versions as whole words
    only; an English word beside any of them is still found."""
    names, words = english_left.toast_names(), english_left.toast_format_words()
    assert {"USD", "EUR", "usd", "/mcp", "/login", "3.0.0-rc.1", "v3.0.0-rc.1", "v3.10.12-rc.1"} <= set(words)
    assert {"Fable", "Claude Instant", "Claude_code", "Istanbul", "Design weekly", "Claude Opus 4.5 Thinking"} <= set(names)
    credits = P("Used {used} of {limit}").replace("{used}", "1\u202f234.56").replace("{limit}", "10\u202f000.00 USD")
    note = P("type {command} there").replace("{command}", "/mcp")
    title = P("{app} v{version} is available").replace("{app}", PRODUCT).replace("{version}", "3.0.0-rc.1")
    alert = P("{name} limit at {percent}").replace("{name}", "Design weekly").replace("{percent}", "80\u00a0%")
    assert english([credits, note, title, alert, P("Used {used}").replace("{used}", "5.96 EUR")], names, words) == set()
    beside = ["Used 1\u202f234.56 USD", P("type") + " /mcp now", PRODUCT + " v3.0.0-rc.1 available",
              "Design weekly limit at 80%", P("used") + " 2.50 usd left"]
    assert english(beside, names, words) == {entry(text) for text in beside}
    assert english([credits], english_left.widget_names(), english_left.pseudo_format_words()) == {entry(credits)}
    assert english(["USDT", "/mcpx", "rc"], names, words) == {"USDT", "/mcpx", "rc"}      # whole words only


def test_the_widget_half_reads_every_toast_in_the_pseudo_locale(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every toast of the sweep in the pseudo-locale is read by the widget half, judged with the toasts' data taken
    out; an English one would be on record (it holds none)."""
    import toast_words

    seen = english_left._toasts()
    swept = toast_words.toast_sweep(i18n.PSEUDO)
    assert set(seen) == {text for texts in swept.values() for text in texts}
    assert all(where.startswith("toast app.toast.") for where in seen.values())
    monkeypatch.setattr(english_left, "_drawn", lambda: {})
    monkeypatch.setattr(english_left, "_toasts", lambda: {**seen, "Usage credits in use": "toast here"})
    assert english_left._widgets_english() == {"Usage credits in use": "toast here"}


def test_the_pseudo_locales_format_words_and_the_dev_mark_are_no_english_on_the_widgets() -> None:
    """#91 gives the pseudo-locale English's formats, so its weekday names and AM/PM are English's, Gates' age
    unit "min" (#96) and the age's AGO, which Starbase draws as the model writes it (#62): the widget half treats them as formats, as it treats numbers, and takes them out as whole words
    only. The dev instance's "(dev)" is a developer's mark (#93). The dashboard half takes out its own (#98, below)."""
    from usage_monitor import app

    days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    words = english_left.pseudo_format_words()
    assert set(words) == {*days, *(day.upper() for day in days), "AM", "PM", "min", "AGO"}
    names = english_left.widget_names()
    assert english_left.DEV_MARK == app.DEV_MARK.strip() and english_left.DEV_MARK in names
    held = P("guard holding, resumes {clock} (in {countdown})").replace("{clock}", "Fri 9:59 PM").replace(
        "{countdown}", "2d 3h")
    assert english([held, P("RESETS {clock}").replace("{clock}", "SAT 4:00 AM")], names, words) == set()
    assert english([held], names) == {entry(held)}                         # without the format words it is English
    assert english([P("live") + " (dev)"], names, words) == set()
    assert english([P("stale") + " · 41 min"], names, words) == set()                 # Gates' pill beside its age
    assert english([P("stale") + " · 41 min"], names, [w for w in words if w != "min"]) == {
        entry(P("stale") + " · 41 min")}
    assert english(["minute", "admin"], names, words) == {"minute", "admin"}
    assert english([P("live") + " (dev)"], (PRODUCT, *WIDGET_MARKS), words) == {entry(P("live") + " (dev)")}
    assert english(["AMP", "Monk", "SUNK", "Friday", P("weekly") + " Monday"], names, words) == {
        "AMP", "Monk", "SUNK", "Friday", entry(P("weekly") + " Monday")}    # whole words only
    page = {"shell": '<html lang="pseudo"><body></body></html>',
            "snapshots": [{"pass": "dev", "step": "cost", "title": "", "body": "<body><p>FRI</p><p>Friday</p></body>"}]}
    assert scan_english(page) == {"Friday": "dev/cost"}                     # the page's own format words, as whole words (#98)


def test_the_dashboard_half_takes_out_the_pages_format_words_and_the_names_its_sentences_hold() -> None:
    """#98: the catalog's sentences on the dashboard hold dates in English's shapes (the pseudo-locale's formats, #91:
    "SAT 3:12 PM", "NOV 1 - DEC 1") and data names as plain text (a theme's entrance moves an element's own text): a
    plan's name in the ratio note, a limit's scope in its tag and meta, a surface beside its share. The dashboard half
    takes out the page's weekday and month names and AM/PM as whole words, and the dev server's plan, scope and surface
    names, as given and in capitals, and the languages' own names. It keeps "Unknown plan", English the page words itself, and English beside a name."""
    days, months = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"), ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL",
                                                                       "AUG", "SEP", "OCT", "NOV", "DEC")
    assert set(english_left.dashboard_format_words()) == {*days, *months, *(w.title() for w in days + months), "AM", "PM", "and"}
    names = english_left.dashboard_names()
    assert set(names) == {"Max 5x", "MAX 5X", "Fable", "FABLE", "Claude Code", "CLAUDE CODE", "Chats", "CHATS", "Cowork", "COWORK",
                          *english_left.dashboard_report_names(), *english_left.dashboard_supporter_names(),
                          "English", "Français", "Español", "Türkçe"}
    words = english_left.dashboard_format_words()
    every = (PRODUCT, *DASHBOARD_MARKS, *names)
    tip = P("{day}: {cost} API-equivalent, {count} requests").replace("{day}", "FRI, NOV 3").replace("{cost}", "$1.20")
    meta = P("{range} · at list prices").replace("{range}", "NOV 1 - DEC 1")
    note = P("1 cell = {count} month of {plan} plan").replace("{plan}", "Max 5x")
    tag, scoped = P("{name} weekly").replace("{name}", "Fable"), P("scoped to {name}").replace("{name}", "FABLE")
    assert english([tip, meta, note, tag, scoped], every, words) == set()
    assert english([tip, meta], every) == {entry(tip), entry(meta)}                # the format words are what goes
    # #100: the guard's watched limits, each the catalog's phrase, joined in a sentence as English's list joins them ("and")
    story = P("Watching {limits}.").replace("{limits}", P("the session limit at {percent}") + " and " + P("the weekly limit at {percent}"))
    assert english([story], every, words) == set() and english([story], every) == {entry(story)}
    # the same text from a join written in a script ("a + ' and ' + b") is held at the source instead, where the scan cannot
    # tell it from FMT.list's (#100's review): test_no_page_script_joins_words_with_a_hard_coded_and
    assert hard_coded_joins('line = P(a) + " and " + P(b);') == [" and "]
    assert english([note, tag], (PRODUCT,), words) == {entry(note), entry(tag)}     # and the names
    assert english(["Unknown plan", P("1 cell = {count} month of {plan} plan").replace("{plan}", "Unknown plan"), "Maybe",
                    "Max 5x plan", note + " (detected)"], every, words) == {
        "Unknown plan", entry(P("1 cell = {count} month of {plan} plan").replace("{plan}", "Unknown plan")), "Maybe", "Max #x plan",
        entry(note + " (detected)")}
    page = {"shell": '<html lang="pseudo"><body></body></html>',
            "snapshots": [{"pass": "installed", "step": "load", "title": "", "body": f"<body><p>{html.escape(note)}</p></body>"}]}
    assert scan_english(page) == {}


def hard_coded_joins(code: str) -> list[str]:
    """The quoted string literals of a script (comments left out, ${...} too) whose one word is "and": a join of two strings
    written in code ("a + ' and ' + b")."""
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    code = re.sub(r"(?m)^\s*//.*$|\s// .*$", "", code)
    found = []
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'|`((?:[^`\\]|\\.)*)`', code):
        text = next(group for group in m.groups() if group is not None)
        if re.findall(r"[A-Za-z]+", re.sub(r"\$\{[^}]*\}", " ", text)) == ["and"]:
            found.append(text)
    return found


def test_no_page_script_joins_words_with_a_hard_coded_and() -> None:
    """#100's review: "and" is one of the page's format words (formats.js's English list join, dashboard_format_words), so the
    English scan takes it out of every run and cannot tell a join written in a script ("a + ' and ' + b", what #91's FMT.list
    replaced) from FMT.list's own. So no page script writes one but FMT.list's English join, which another language's own
    join (Intl.ListFormat) replaces."""
    found = {path.relative_to(english_left.WEBUI).as_posix(): hard_coded_joins(path.read_text(encoding="utf-8"))
             for path in sorted(english_left.WEBUI.rglob("*.js"))}
    assert {name: joins for name, joins in found.items() if joins} == {"formats.js": [" and "]}, found
    source = (english_left.WEBUI / "formats.js").read_text(encoding="utf-8")
    assert source.count('" and "') == 1 and re.search(r'function list\(items, type\) \{[^}]*" and " \+ items\[items\.length - 1\]', source)
    assert len(found) >= 6 and {"app.js", "charts.js", "motion.js"} <= set(found)
    assert hard_coded_joins("x = a + ' and ' + b; y = \"and\"; z = `${a} and ${b}`; w = ', and ';") == [" and ", "and", "${a} and ${b}", ", and "]
    assert hard_coded_joins('w = "Tokens and cost"; v = "And"; /* " and " */ u = 1; // " and "\nt = 2;  // " and "\n') == []


def test_the_statistics_pages_names_are_the_dev_servers_report_names() -> None:
    """#99: the statistics pages put the reports' data beside the catalog's words: the models by their report names, the
    tools, the MCP servers, the folders and their paths, the session titles, the model with no price and the effort levels
    (Claude Code's own setting values, names as written: owner question 1), with the words the page inserts as they are
    (the export's formats, /compact). The report's own "default" effort is not a name: #102 words it."""
    names = english_left.dashboard_report_names()
    for name in ("Opus 5.5", "Haiku 4.5", "Haiku", "Bash", "WebSearch", "github", "n8n-mcp", "atlas-web", r"C:\Demo\atlas-web",
                 "Investigate the flaky integration tests", "claude-opus-6-preview", "low", "medium", "high", "xhigh", "CSV", "JSON",
                 "/compact"):
        assert name in names, name
    assert "default" not in names and not any(name.startswith("mcp__") for name in names)
    assert "/compact" in i18n.COMMANDS


def test_the_effort_mix_keeps_no_english_default() -> None:
    """#99 moved the effort mix's tip into the catalog (efficiency.effort.tip): its levels are names, but the report names the
    requests with no level "default", the report's own id, which #102 words (efficiency.effort.default). So the record holds
    no effort row or tip with that English in it; the levels Claude Code names stay names. (The record's dashboard half is
    empty since #102, so this holds trivially; test_the_dashboard_shows_only_the_english_on_record is the scan that proves
    the page shows none.)"""
    recorded = english_left.recorded()["dashboard"]
    assert not [line for line in recorded if line == "default" or line.startswith("[default: ")]
    assert english(["[default: x]"]) == {"[default: x]"}                   # the scan would still see the word


def test_the_widget_half_draws_in_the_pseudo_locale_and_reads_the_menu(monkeypatch: pytest.MonkeyPatch) -> None:
    """The frames, every sample state's tooltip (plain and as a dev instance) and the tray menu with every row are read
    in the pseudo-locale a dev instance shows (#93)."""
    from usage_monitor import app
    from usage_monitor.render import dump

    pseudo = i18n.dev_locale(i18n.PSEUDO)
    dumped: list[Any] = []
    tips: list[tuple[str, bool]] = []
    menus: list[tuple[Any, int]] = []
    real_tip, real_menu = app.tray_tooltip, app.menu_items

    def dump_frames(folder: Any, **options: Any) -> None:
        dumped.append(options.get("locale"))

    def tray_tooltip(model: Any, **options: Any) -> str:
        tips.append((model.locale, options.get("dev", False)))
        return real_tip(model, **options)

    def menu_items(**options: Any) -> Any:
        menus.append((options.get("locale"), options["waiting"]))
        return real_menu(**options)

    monkeypatch.setattr(dump, "dump_frames", dump_frames)
    monkeypatch.setattr(app, "tray_tooltip", tray_tooltip)
    monkeypatch.setattr(app, "menu_items", menu_items)
    seen = english_left._drawn()
    assert dumped == [pseudo]
    assert sorted(tips, key=repr) == sorted([(pseudo, dev) for _ in dump.DUMP_STATE_NAMES for dev in (False, True)],
                                            key=repr)
    assert menus and all(locale == pseudo for locale, _waiting in menus) and {w for _l, w in menus} == {1, 2}
    rows = {item.id: item.label for waiting in (1, 2) for item in real_menu(
        floating_on=True, taskbar_on=True, guard_on=True, waiting=waiting, update_version="2.1.0",
        **{name: (lambda: None) for name in ("open_dashboard", "toggle_floating", "toggle_taskbar", "toggle_guard",
                                             "resume_waiting", "refresh", "report_bug", "update", "quit_app")},
        locale=pseudo) if not item.separator}
    assert {"resume_waiting", "update", "exit"} <= set(rows)
    assert all(seen.get(label) == "tray menu" for label in rows.values())
    assert any(where.endswith(", dev") for where in seen.values())


# ── Reading the dashboard's markup ───────────────────────────────────────────────────────────────────────────────

def test_markup_marked_as_data_is_skipped_with_all_inside_it() -> None:
    markup = ('<html lang="pseudo"><head><title>Claude Usage Monitor</title><style>p{}</style></head><body>'
              '<p title="Copy">Calls <span lang="en" translate="no">Bash <b>Read</b></span> today<br/>'
              '<code class="nm-path" lang="en" translate="no">claude update</code><input placeholder="Search">'
              '<img alt="Logo"><span translate="no">v2.4.0</span><span lang="PSEUDO">[Şéşşıöñ]</span>'
              '<span lang>Weekly</span><span lang="">Session</span><script>var x = "never";</script></p></body></html>')
    assert html_texts(markup, "pseudo") == ["Claude Usage Monitor", "Copy", "Search", "Logo", "Calls", "today",
                                            "[Şéşşıöñ]", "Weekly", "Session"]


def test_end_tags_html_leaves_out_do_not_hide_what_follows() -> None:
    for markup in ('<ul><li translate="no">a<li>Visible English</ul>',
                   '<select><option translate="no">A<option>Visible English</select>',
                   '<table><tr><td translate="no">A<td>Visible English</table>',
                   '<dl><dt translate="no">A<dd>Visible English</dl>',
                   '<p translate="no">A<div>Visible English</div>'):
        assert html_texts(markup, "pseudo") == ["Visible English"], markup


def test_a_block_holds_its_inline_runs_and_an_attribute_is_a_block_of_its_own() -> None:
    assert html_blocks('<p>Hi <b>there</b>, <a title="Go">you</a></p><div>Next<svg><text>A</text></svg></div>') == [
        ["Go"], ["Hi", "there", ",", "you"], ["Next"], ["A"]]


def test_a_run_of_the_page_is_read_with_its_title_and_each_snapshot() -> None:
    run = {"shell": '<html lang="pseudo"><head><title>Claude Usage Monitor</title></head><body><p>ACQUIRING</p>'
                    '</body></html>',
           "snapshots": [{"pass": "installed", "step": "cost", "title": "Claude Usage Monitor",
                          "body": '<body><p>LIVE</p><p translate="no">C:\\Dev\\x</p><p>Claude usage</p></body>'},
                         {"pass": "dev", "step": "about", "title": "Claude Usage Monitor", "body": "<body><p>LIVE</p>"}]}
    assert scan_english(run) == {"ACQUIRING": "as served", "LIVE": "installed/cost", "Claude usage": "installed/cost"}


# ── The record ───────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def scratch_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, dict[str, str]]:
    """The record in tmp_path, with scans that answer what the test puts in ``now``."""
    path = tmp_path / "english_left.json"
    path.write_text(json.dumps({"widgets": ["OLD", "SESSION"], "dashboard": ["About"]}), encoding="utf-8")
    now: dict[str, dict[str, str]] = {"widgets": {"SESSION": "here"}, "dashboard": {"About": "here"}}
    monkeypatch.setattr(english_left, "RECORD", path)
    monkeypatch.setattr(english_left, "widgets", lambda: now["widgets"])
    monkeypatch.setattr(english_left, "dashboard", lambda: now["dashboard"])
    return now


def test_recording_strikes_what_is_gone_and_adds_nothing_unless_told(scratch_record: dict[str, dict[str, str]],
                                                                    capsys: pytest.CaptureFixture[str]) -> None:
    assert english_left.main(["--record", "widgets"]) == 0
    assert english_left.recorded() == {"widgets": ["SESSION"], "dashboard": ["About"]}       # OLD struck, the rest kept
    scratch_record["widgets"] = {"SESSION": "here", "NEW WORDS": "nostromo/amber/normal3 floating"}
    assert english_left.main(["--record"]) == 1
    out = capsys.readouterr().out
    assert "  new: NEW WORDS" in out and "Nothing written" in out
    assert english_left.recorded()["widgets"] == ["SESSION"]
    assert english_left.main(["--record", "widgets", "--allow-new"]) == 0
    assert english_left.recorded() == {"widgets": ["NEW WORDS", "SESSION"], "dashboard": ["About"]}
    assert english_left.main(["--record", "--sideways"]) == 2


def test_the_command_line_scans_only_through_the_pinned_runner(monkeypatch: pytest.MonkeyPatch,
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[str] = []
    monkeypatch.setattr(english_left, "_pinned", lambda half: seen.append(half) or {"WORD": "there"})
    assert english_left.main(["widgets"]) == 0 and seen == ["widgets"]
    assert json.loads(capsys.readouterr().out) == {"WORD": "there"}


def test_the_pinned_runner_runs_this_file_with_the_time_zone_pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], str, int]] = []

    def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kwargs["env"]["TZ"], kwargs["creationflags"]))
        return subprocess.CompletedProcess(args, 0, stdout='{"A": "b"}', stderr="")

    monkeypatch.setattr(english_left.subprocess, "run", run)
    assert english_left._pinned("dashboard") == {"A": "b"}
    assert calls[0][0][-2:] == ["--here", "dashboard"] and calls[0][1:] == ("UTC0", english_left.NO_WINDOW)


# ── The small DOM the dashboard's scan runs on ───────────────────────────────────────────────────────────────────

DOM_CHECKS = r"""
const D = require(process.argv[1]);
const doc = D.createDocument('<!doctype html><html lang="x"><head><title>T &amp; U</title></head><body>' +
  '<div id="main" class="a b"><p title="x &quot;y&quot;">Hi <b>there</b><ul><li translate="no">a<li data-k="v w">b</ul>' +
  '<select id="s"><option value="1">One<option value="2" selected>Two</select><input type="checkbox" data-key="k">' +
  '<span data-lbl-for="k">OFF</span><svg viewBox="0 0 1 1"><linearGradient id="g"/><text x="1">LBL</text></svg>' +
  '<template id="t"></template></div><script>var a = "<b>";</script></body></html>', { width: 640 });
const main = doc.getElementById("main");
const out = { title: doc.title, items: main.querySelectorAll("li").length, quoted: main.querySelector('[data-k="v w"]').textContent,
  descendant: doc.querySelector("#main .a"), child: !!doc.querySelector("div.a.b > p"), list: doc.querySelectorAll("#main li, #s option").length };
const s = doc.getElementById("s"); out.select = [s.value, s.selectedIndex]; s.value = "1"; out.select.push(s.value);
const t = doc.getElementById("t"); t.innerHTML = '<section data-state="ready"><h2>Card</h2></section>';
out.template = t.content.firstElementChild.tagName;
const box = main.querySelector('input[data-key="k"]'); box.click(); out.checked = box.checked;
const heard = []; main.addEventListener("click", (e) => heard.push(e.target.tagName + ">" + e.currentTarget.id));
main.querySelector("b").click(); out.heard = heard;
out.svg = main.querySelector("svg").innerHTML; out.hover = main.matches(":hover");
out.not = main.querySelector("li:not([translate])").textContent;
main.querySelector('[data-lbl-for="k"]').textContent = "ON <b>"; out.written = main.querySelector('[data-lbl-for="k"]').outerHTML;
out.script = doc.querySelector("script").textContent;
try { doc.querySelector("a!b"); out.bad = "read"; } catch (e) { out.bad = e.name; }
console.log(JSON.stringify(out));
"""


@ui_only
def test_the_small_dom_reads_writes_finds_and_dispatches_as_a_browser_does() -> None:
    run = subprocess.run([node(), "-e", DOM_CHECKS, str(Path(__file__).parent / "mini_dom.js")], capture_output=True,
                         encoding="utf-8", timeout=60, check=False, creationflags=english_left.NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    out: dict[str, Any] = json.loads(run.stdout)
    assert out == {"title": "T & U", "items": 2, "quoted": "b", "descendant": None, "child": True, "list": 4,
                   "select": ["2", 1, "1"], "template": "SECTION", "checked": True, "heard": ["B>main"],
                   "svg": '<linearGradient id="g"></linearGradient><text x="1">LBL</text>', "hover": False, "not": "b",
                   "written": '<span data-lbl-for="k">ON &lt;b&gt;</span>', "script": 'var a = "<b>";',
                   "bad": "SyntaxError"}


# ── The looks' own words (#101) ────────────────────────────────────────────────────────────────────────────────────

def test_the_words_sheet_is_judged_word_by_word(tmp_path: Path) -> None:
    """#101: the dashboard half reads the words the looks' stylesheets draw from i18n.page_css's sheet: each word of the
    pseudo-locale's is pseudo, and on a page whose catalog has none of them (an empty fr.json beside en.json, as French
    was before #104: #104's a0) each English word is found, the alt text's empty string no word; night_city's matrix
    noise is night_city.js' made-up hex, taken out as names."""
    assert english_left.css_words_english(i18n.page_css(i18n.PSEUDO)) == set()
    english = i18n.load_catalog("en").english()
    drawn = {english[key].upper() for key in i18n.PAGE_CSS_WORDS if key not in i18n.PAGE_CSS_MARKS}
    (tmp_path / "en.json").write_bytes((i18n.CATALOG_DIR / "en.json").read_bytes())
    (tmp_path / "fr.json").write_text("{}", encoding="utf-8")
    assert english_left.css_words_english(i18n.page_css("fr", tmp_path)) == {text.strip() for text in drawn} | {
        "NC//USAGE", "USAGE", "// MONITOR"}
    assert english_left.css_words_english(':root{--nm-word-x:"WARN" / "";--nm-word-y:"[ŴÁŘÑ]";}') == {"WARN"}
    assert set(english_left.boot_noise()) == {"BD", "E9", "1C", "55", "FF", "7A", "A1", "00"}
    assert "Claude Usage Monitor  //  Onboard Computer" in DASHBOARD_MARKS


@ui_only
def test_the_looks_own_words_show_no_english_in_the_pseudo_locale(tmp_path: Path) -> None:
    """#101: the words sheet and every look's boot and the nav decoration on a pseudo-locale page (tests/page_words.js --boots,
    the catalog the dev server serves) show no English to the scan but the product, the marks and the matrix noise."""
    node()
    assert english_left.theme_words_english(tmp_path) == {}

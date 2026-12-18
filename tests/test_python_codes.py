"""Python's words as codes (#102): every line Python gives the dashboard or the uninstaller carries a code and the values its
catalog key is filled with, and en.json filled with them says what Python says.

- every setup line is a Note with a code whose ``setup.<code>`` key exists, with exactly its values' placeholders; every
  error the local API answers, every export error and every failure of the supporters list carries a code;
- en.json says what Python says: each setup line's key filled with its values is the line (so its code may stand for its
  words), and so is each error the page words, each export error and each status detail;
- a line built by adding text to another (Note.__add__) cannot be worded by its code: it goes as English;
- every _HttpError the server raises resolves to a code, and each code is one the page words (with its key) or one it
  never words;
- a scoped limit over its cap names its model; each theme's tagline is its key filled with its variants' names;
- the supporters list's failures are codes, cached as codes.

The cases are tests/python_words.py's (the record's driver), run on fakes in this process.
"""
from __future__ import annotations

import ast
import contextlib
import json
import re
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

import python_words
from usage_monitor import i18n
from usage_monitor.agent import guard as agent_guard
from usage_monitor.agent import setup
from usage_monitor.data import details
from usage_monitor.themes import all_themes
from usage_monitor.ui import server

REPO = Path(__file__).resolve().parent.parent
EN: dict[str, Any] = {key: value for key, value in json.loads((i18n.CATALOG_DIR / "en.json").read_text(encoding="utf-8")).items()
                      if not key.startswith("_")}
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")

# The local API's error codes the page words (#102), each with its key: the statistics reasons the page already had, and
# the reasons of the status line under Settings. The setup two are worded by action (server.reason.setup_<action>_...).
WORDED_ERRORS = {
    "statistics_unavailable": "stats.reason.unavailable", "statistics_busy": "stats.reason.busy",
    "statistics_closed": "stats.reason.closed", "internal": "stats.reason.internal", "token": "stats.reason.token",
    "unknown_setting": "server.reason.unknown_setting", "invalid_setting": "server.reason.invalid_setting",
    "setting_refused": "server.reason.setting_refused", "startup_failed": "server.reason.startup_failed",
    "unknown_theme": "server.reason.unknown_theme", "variant_not_theirs": "server.reason.variant_not_theirs",
    "refresh_unavailable": "server.reason.refresh_unavailable", "resume_failed": "server.reason.resume_failed",
    "setup_unavailable": "server.reason.setup_{action}_unavailable", "setup_failed": "server.reason.setup_{action}_failed",
}
# The ones it never words: no page reads them as a sentence (a query, the host, a method, a body, a route, the themes, the
# update status, the dashboard's notice, a settings body that is no object, a setup action), #97's update words (the update
# routes' reasons, read by updateRefusal by status), and the key page, which Python words itself.
UNWORDED_ERRORS = {
    "themes_unavailable", "query_bad", "query_unknown", "query_repeated", "query_invalid", "query_missing", "host", "not_found",
    "method", "unknown_report", "index_missing", "update_status_unavailable", "update_status_failed", "settings_not_object",
    "notice_pid", "notice_unmanaged", "notice_failed", "setup_action", "length_required", "length_bad", "body_too_large",
    "body_not_json", "update_unavailable", "update_failed", "key_page",
}
# The export's error codes the page words, with their keys; "format", "not_local" and "refused" never reach a page.
WORDED_EXPORT = {"dialog_open": "history.export.reason_dialog_open", "save_failed": "history.export.reason_save_failed",
                 "not_ready": "history.export.reason_not_ready", "http": "history.export.reason_http",
                 "unreachable": "history.export.reason_unreachable", "too_large": "history.export.reason_too_large",
                 "write_failed": "history.export.reason_write_failed"}
SUPPORTERS_CODES = {"timed_out", "unreachable", "http", "too_large", "not_understood", "failed"}


@pytest.fixture(scope="module")
def now() -> list[dict]:
    """The driver's cases as the code answers them now (one run for the module)."""
    return python_words.answers()


@pytest.fixture(scope="module")
def setup_lines(tmp_path_factory: pytest.TempPathFactory) -> list[tuple[str, str, Any]]:
    """Every line of every setup case of the driver, as setup.py makes it (before the server turns it into JSON): (case,
    field, line). Plus the server's own three reasons."""
    root = tmp_path_factory.mktemp("setup-lines")
    lines = []
    for name, asked, make, around in python_words.SETUP_CASES:
        rig = make(root / name)
        with around(rig) if around else contextlib.nullcontext():
            result = (setup.status(rig.ctx) if asked == "status" else setup.install(rig.ctx) if asked == "install"
                      else setup.remove(rig.ctx) if asked == "remove" else setup.remove(rig.ctx, only_here=True))
        for field in python_words.SETUP_FIELDS:
            value = result.get(field)
            lines += [(name, field, line) for line in (value if isinstance(value, list) else [value] if value else [])]
    asker = python_words.Asker(root / "servers")
    try:
        with python_words.quiet_machine():
            dev = asker.server(setup_cb=None)
            lines.append(("dev-instance", "reason", dev._default_setup_cb()["status"]()["reason"]))
            lines.append(("unavailable-here", "reason", asker.server(setup_cb={})._setup_status_now()["reason"]))
            failing = asker.server(setup_cb={"status": python_words.raises(RuntimeError("claude hung"))})
            lines.append(("unreadable-now", "reason", failing._setup_status_now()["reason"]))
    finally:
        asker.close()
    return lines


def as_note(line: Any) -> Any:
    """A line as setup.py made it: one the server already gave as {text, code, values} (b2 on) back as a Note."""
    if isinstance(line, dict) and "text" in line:
        return setup.Note(line["text"], line.get("code", ""), {k: as_note(v) for k, v in (line.get("values") or {}).items()})
    return line


def notes_in(line: Any) -> list[setup.Note]:
    """A line and the lines inside its values."""
    line = as_note(line)
    found = [line] if isinstance(line, setup.Note) else []
    for value in getattr(line, "values", {}).values():
        found += notes_in(value)
    return found


def body_of(case: dict) -> dict | None:
    return case["answer"] if case["kind"] == "http" and case["type"] == "json" else None


def test_the_driver_answers_the_same_every_time(now: list[dict]) -> None:
    """The cases run on fakes of their own each time (a claude in memory changes as setup adds or removes its tool), so every
    run in one process gives the same answers: the records' tests, this file's and the page's ask more than once."""
    assert python_words.answers() == now


# ── P1: a code for every line, and a key for every code ──────────────────────────────────────────────────────────────

def test_every_line_python_words_has_a_code_and_a_key(setup_lines: list[tuple[str, str, Any]], now: list[dict]) -> None:
    """Each setup line (and each line inside one) is a Note with a code whose setup.<code> key exists and holds exactly its
    values' placeholders; each error the server answers as JSON, each export error and each failure of the supporters
    list has a code; a code the page words has its key, holding exactly the values' placeholders."""
    assert len(setup_lines) >= 150
    for case, field, line in setup_lines:
        assert isinstance(as_note(line), setup.Note), (case, field, line)          # never a plain string
        for note in notes_in(line):
            assert isinstance(note, setup.Note) and note.code, (case, field, str(note))
            key = "setup." + note.code
            assert key in EN, (case, key)
            assert set(PLACEHOLDER.findall(EN[key])) == set(note.values), (case, key, sorted(note.values))
    bodies = [(case["name"], body_of(case)) for case in now if body_of(case) is not None]
    assert len(bodies) >= 50
    for name, body in bodies:
        assert isinstance(body.get("code"), str) and body["code"], name
        assert body["code"] in WORDED_ERRORS or body["code"] in UNWORDED_ERRORS, (name, body["code"])
        if body["code"] in WORDED_ERRORS and not (body["code"] == "setting_refused" and not body.get("values")):
            key = WORDED_ERRORS[body["code"]].format(**body.get("values", {}))
            assert key in EN and set(PLACEHOLDER.findall(EN[key])) <= set(body.get("values", {})), (name, key)
    exports = [case for case in now if case["kind"] == "export" and case["answer"]["error"] is not None]
    assert len(exports) == 10
    for case in exports:
        code = case["answer"]["code"]
        assert code in WORDED_EXPORT or code in ("format", "not_local"), (case["name"], code)
        if code in WORDED_EXPORT:
            assert set(PLACEHOLDER.findall(EN[WORDED_EXPORT[code]])) == set(case["answer"]["values"]), case["name"]
    for case in now:
        if case["kind"] == "export" and case["answer"]["error"] is None:
            assert "code" not in case["answer"], case["name"]          # a saved or cancelled export: as before
    failures = [case["answer"] for case in now if case["kind"] == "supporters"]
    assert [answer["code"] for answer in failures] == ["timed_out", "not_understood", "too_large"]
    for code in SUPPORTERS_CODES:
        assert "about.supporters.failure." + code in EN, code


# ── P2: en.json says what Python says ────────────────────────────────────────────────────────────────────────────────

def fill(key: str, values: dict) -> str:
    return i18n.fill(EN[key], values)


def test_the_catalog_says_what_python_says(setup_lines: list[tuple[str, str, Any]], now: list[dict]) -> None:
    """Each setup line's setup.<code>, filled with its values, is the line, word for word (so the page may word the code,
    and the uninstaller too); so is each error the page words, each export error it words and each status detail."""
    for case, field, line in setup_lines:
        for note in notes_in(line):
            assert setup._fits(note, EN), (case, field, note.code, str(note), fill("setup." + note.code, note.values))
    worded = 0
    for name, body in [(case["name"], body_of(case)) for case in now if body_of(case) is not None]:
        if body["code"] in WORDED_ERRORS:
            values = body.get("values", {})
            key = WORDED_ERRORS[body["code"]].format(**values)
            assert fill(key, values) == body["error"], (name, key)
            worded += 1
    assert worded == 20
    for case in now:
        answer = case["answer"]
        if case["kind"] == "export" and answer.get("code") in WORDED_EXPORT:
            assert fill(WORDED_EXPORT[answer["code"]], answer["values"]) == answer["error"], case["name"]
    # the status details as the page will word them: the code (and the advice of a refused one) picks the key
    for case in now:
        if case["kind"] != "detail" or case["answer"]["detail"]["code"] in (details.UPDATED, details.NO_SIGN_IN):
            continue
        detail = case["answer"]["detail"]
        code, values = detail["code"], dict(detail["values"])
        if code == details.REFUSED:
            key, values = f"status.detail.refused_{values['advice']}", {"http": values["http"], "product": "Claude Code",
                                                                         "command": "/login"}
        elif code == details.OFFLINE:
            reason = fill("status.detail.reason." + values["reason"], {"http": values.get("http")})
            key, values = "status.detail.offline" + ("_next" if details.NEXT_TRY in values else ""), {
                "reason": reason, "clock": values.get(details.NEXT_TRY)}
        elif code == details.RATE_LIMITED:
            key, values = "status.detail.rate_limited" + ("_next" if details.NEXT_TRY in values else ""), {
                "clock": values.get(details.NEXT_TRY)}
        else:
            key, values = "status.detail." + code, {"product": "Claude Code"}
        assert fill(key, values) == case["answer"]["status_detail"], case["name"]


# ── P3: a line made longer goes as English ───────────────────────────────────────────────────────────────────────────

def test_a_line_python_cannot_word_whole_goes_as_english() -> None:
    """A line built by adding text to another keeps its code (main.py's filter reads it) but not its values, so en.json's
    key does not say it: the page gets it as plain English and the uninstaller writes its English, in any language."""
    line = setup.NO_CLAUDE_LEFT + " Remove it by hand."
    assert line.code == "no_claude_left" and not setup._fits(line, EN)
    assert setup.note_json(line, EN) == str(line) and isinstance(setup.note_json(line, EN), str)
    french = {"setup.no_claude_left": "FR {product} {tool} {command}"}
    assert setup.worded(line, french, EN) == str(line)
    whole = setup.Note(f"{setup.NO_CLAUDE_LEFT} Remove it by hand with: claude mcp remove claude-usage -s user",
                       "no_claude_left", {"product": "Claude Code", "tool": "claude-usage",
                                          "command": "claude mcp remove claude-usage -s user"})
    assert setup.note_json(whole, EN)["code"] == "no_claude_left"
    assert setup.worded(whole, french, EN) == "FR Claude Code claude-usage claude mcp remove claude-usage -s user"


# ── P4: a code for every error the server raises ─────────────────────────────────────────────────────────────────────

def test_every_error_reply_carries_a_code() -> None:
    """Every _HttpError in ui/server.py resolves to a code: a fixed text by ERROR_CODES, a formatted one by its own code=.
    Each code is one the page words, with its key in en.json, or one it never words; and the internal error goes out
    through _HttpError too (its code from the same table)."""
    tree = ast.parse((REPO / "usage_monitor" / "ui" / "server.py").read_text(encoding="utf-8"))
    codes = set()
    sites = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "_HttpError"]
    assert len(sites) >= 46
    for node in sites:
        given = next((k.value for k in node.keywords if k.arg == "code"), None)
        if given is not None:
            assert isinstance(given, ast.Constant) and isinstance(given.value, str), ast.unparse(node)
            codes.add(given.value)
            continue
        status, text = node.args[0], node.args[1]
        assert isinstance(status, ast.Constant) and isinstance(text, ast.Constant), ast.unparse(node)
        assert (status.value, text.value) in server.ERROR_CODES, ast.unparse(node)
        codes.add(server.ERROR_CODES[(status.value, text.value)])
    assert codes == set(server.ERROR_CODES.values()) | {
        "body_not_json", "query_unknown", "query_repeated", "query_invalid", "query_missing", "unknown_setting",
        "invalid_setting", "setting_refused", "update_unavailable", "update_failed", "setup_unavailable", "setup_failed",
        "key_page"}
    assert len(codes) == 40
    assert codes == set(WORDED_ERRORS) | UNWORDED_ERRORS and not set(WORDED_ERRORS) & UNWORDED_ERRORS
    for code, key in WORDED_ERRORS.items():
        for action in server.GUARD_SETUP_ACTIONS if "{action}" in key else [None]:
            assert key.format(action=action) in EN, (code, key)
    assert '_HttpError(500, "internal error").body()' in (REPO / "usage_monitor" / "ui" / "server.py").read_text(encoding="utf-8")


# ── P10, P11: the model of a scoped limit, the taglines ──────────────────────────────────────────────────────────────

def test_a_scoped_limit_over_its_cap_names_its_model() -> None:
    """The dashboard names a scoped limit over its cap as its card does (#102), so the guard's over item carries the
    model's name; the session's, the week's and a scoped limit of no model carry none (their items are as before)."""
    moment = datetime(2026, 10, 21, 16, 12, tzinfo=timezone.utc)
    week = (moment + timedelta(days=2)).isoformat()
    doc = {"session": {"label": "SESSION", "model": None, "percent": 96.0, "resets_at": week},
           "weekly": {"label": "WEEKLY", "model": None, "percent": 91.5, "resets_at": week},
           "scoped": [{"label": "FABLE WEEKLY", "model": "Fable", "percent": 84.0, "resets_at": week},
                      {"label": "CLAUDE CODE WEEKLY", "model": None, "percent": 81.0, "resets_at": week}]}
    policy = {"enabled": True, "session_cap": 95, "weekly_cap": 90, "scoped_cap": 80}
    over = agent_guard.evaluate(doc, policy, moment)["over"]
    assert [item.get("model") for item in over] == [None, None, "Fable", None]
    assert [sorted(item) for item in over] == [["cap", "label", "name", "percent", "resets_at"]] * 2 + [
        ["cap", "label", "model", "name", "percent", "resets_at"], ["cap", "label", "name", "percent", "resets_at"]]


def test_each_tagline_is_its_theme_files_english() -> None:
    """A theme's tagline comes from the catalog (settings.theme.tagline.<id>), its variants' names as placeholders filled by
    the page: filled with them, the English key is the theme file's tagline, for every theme."""
    themes = sorted((REPO / "usage_monitor" / "themes").glob("*.json"))
    assert {path.stem for path in themes} == set(all_themes())
    for path in themes:
        theme = json.loads(path.read_text(encoding="utf-8"))
        key = "settings.theme.tagline." + theme["id"]
        assert key in EN, key
        names = {variant["id"]: variant["name"] for variant in theme["variants"]}
        assert set(PLACEHOLDER.findall(EN[key])) <= set(names), key
        assert i18n.fill(EN[key], names) == theme["tagline"], key
    assert set(PLACEHOLDER.findall(EN["settings.theme.tagline.night_city"])) == {"edgerun", "blackwall"}


# ── P12: the supporters list's failures, as codes ────────────────────────────────────────────────────────────────────

class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.mark.parametrize(("failure", "code", "values", "words"), [
    (urllib.error.HTTPError("https://example.com/x", 503, "Service Unavailable", {}, None), "http", {"status": 503}, "HTTPError"),
    (urllib.error.URLError(TimeoutError("timed out")), "timed_out", {}, "URLError: <urlopen error timed out>"),
    (TimeoutError("timed out"), "timed_out", {}, "TimeoutError"),
    (urllib.error.URLError(ConnectionRefusedError(10061, "refused")), "unreachable", {}, "URLError"),
    (OSError("no route to host"), "unreachable", {}, "OSError: no route to host"),
    (b"not json", "not_understood", {}, "JSONDecodeError"),
    (b'{"unexpected": {"shape": true}}', "not_understood", {}, "ValueError: supporters.json has an unexpected shape"),
    (RuntimeError("a bug"), "failed", {}, "RuntimeError: a bug"),
])
def test_the_supporters_lists_failures_are_codes(failure: Any, code: str, values: dict, words: str) -> None:
    """Owner, 2026-12-03: the page words why the list could not be had, so Python sends a code for each way it can fail
    (and the values its words need: an HTTP status, as written); "error" keeps its English for logs and curl. The
    five-minute cache holds the code, never words in a language; a list that came has no code, as before."""
    calls = []

    def opener(url: str, timeout: float) -> bytes:
        calls.append(url)
        if isinstance(failure, bytes):
            return failure
        raise failure

    clock = Clock()
    fetch = server._Supporters("https://example.com/supporters.json", opener, clock)
    first = fetch.get()
    assert (first["code"], first["values"], first["supporters"]) == (code, values, [])
    assert first["error"].startswith(words)
    clock.now += 60
    again = fetch.get()
    assert len(calls) == 1 and again == {**first, "cached": True}
    fine = server._Supporters("https://example.com/supporters.json", lambda url, timeout: b'["Ada"]', clock).get()
    assert fine == {"supporters": ["Ada"], "tiers": [{"tier": "", "names": ["Ada"]}], "error": None, "cached": False}


def test_a_supporters_list_too_large_is_its_own_code(monkeypatch: pytest.MonkeyPatch) -> None:
    class Huge:
        def __enter__(self) -> "Huge":
            return self

        def __exit__(self, *_exc: Any) -> None:
            return None

        def read(self, size: int = -1) -> bytes:
            return b" " * size

    monkeypatch.setattr(server.urllib.request, "urlopen", lambda request, timeout=0: Huge())
    answer = server._Supporters("https://example.com/supporters.json", server._default_opener, Clock()).get()
    assert (answer["code"], answer["error"]) == ("too_large", "ValueError: supporters.json is larger than 512 KB")


# ── G11: the reports name no row by a word of their own ──────────────────────────────────────────────────────────────

def test_the_reports_name_no_row_in_english(now: list[dict]) -> None:
    """#102: the reports name no row with an English word of their own: the folded rest ("other"), a folder unknown or
    temporary are ids with no name, which the page words; the effort level of no setting is the id "default"; the odometer's
    comparisons are keys with no label. Every other row keeps its name."""
    from usage_monitor.data import analytics

    reports = {case["part"]: case["answer"] for case in now if case["kind"] == "report"}
    ids = {"other", analytics.UNKNOWN_FOLDER, analytics.TEMP_FOLDER}
    for part, key in (("by_folder", "folder"), ("by_project", "project")):
        assert any(row[key] in ids for row in reports[part]), part
        for row in reports[part]:
            assert (row["name"] is None) == (row[key] in ids), (part, row[key], row["name"])
    assert "default" in [row["effort"] for row in reports["effort"]]
    assert reports["comparisons"] and all(sorted(row) == ["key", "value"] for row in reports["comparisons"])

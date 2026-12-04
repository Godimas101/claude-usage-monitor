"""The English that Python makes and the dashboard or the uninstaller shows (#102), from every branch, as the code says it.

    python tests/net_guard.py -m tests.python_words --answers   prints each case as its route answers it (JSON), for
                                                                tests/page_words.js --python (the page's views of them)
    python tests/net_guard.py -m tests.python_words --english   prints what the record holds of each case (JSON)
    python tests/net_guard.py -m tests.python_words --record    writes tests/fixtures/python_words_english.json (refused
                                                                once it exists): made once, from the code before #102 (a
                                                                copy of it at ff2fa46: git archive), never made again

(From the repo folder: tests/net_guard.py keeps the run on 127.0.0.1 and puts the repo first on the path, where tests/ is a
package of no __init__. The tests import it as python_words.)

Every case runs the code in this process, on fakes, and asks it as the page or the uninstaller does:
- agent/setup.py's status, install and remove (the guard card's forms, through a real ApiServer's /api/guard and
  /api/guard/setup) and remove(only_here=True) (the uninstaller's), each on a Context of its own: a settings folder in a
  temporary folder, a claude kept in memory (FakeClaude: it answers --version and mcp get, add and remove), a fixed clock.
  A failure of the operating system is raised by a stand-in with the words "Access is denied", never by this PC;
- a real ApiServer on 127.0.0.1, asked for each error it answers (every _HttpError and the internal error), with a fake
  supporters opener, a fake startup entry, the English locale and throwaway settings;
- ui/dashboard.py's DashboardApi.save_export, with a window double, for each error and the save dialog's filter labels;
- each status detail (data/details.py) with the status the data layer pairs it with;
- the supporters list's failures, /api/themes, the report ids (a seeded throwaway database, a fixed price table) and the
  guard's over items (agent/guard.py's evaluate).

Paths of the temporary folder are written as made-up ones (C:\\Users\\demo\\...), and the Windows accent is the record's
(RECORD_ACCENT), so the answers are the same on every PC.
Nothing here reads a real ~/.claude, runs a real claude, opens a window, writes the Run entry or leaves 127.0.0.1.

The record holds each case's English, as [field, text] lines: setup lines, error texts, export errors and labels, status
details, supporters failures, theme names and taglines, over labels. A report case holds the ids it answers with instead: its
names ("Other", "(unknown)", "(temp)", "default") and the comparison labels are the page's to word (the page record holds
them). A line that comes as an object ({"text", ...}) is read by its text. tests/test_python_words.py holds the record.
"""
from __future__ import annotations

import contextlib
import copy
import dataclasses
import http.client
import json
import logging
import os
import sqlite3
import sys
import tempfile
import types
import urllib.error
from collections.abc import Callable, Iterator, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from usage_monitor import i18n
from usage_monitor.agent import guard as agent_guard
from usage_monitor.agent import setup
from usage_monitor.agent.setup import Ran
from usage_monitor.data import details
from usage_monitor.data import models
from usage_monitor.data.pricing import Pricing
from usage_monitor.data.store import Store
from usage_monitor.settings import Settings
from usage_monitor.ui import dashboard
from usage_monitor.ui import server

RECORD = Path(__file__).resolve().parent / "fixtures" / "python_words_english.json"
NOW = datetime(2026, 10, 21, 16, 12, tzinfo=timezone.utc)     # the page's moment (tests/fixtures/page_words_inputs.json)
EXPORT_NOW = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)  # noon UTC: the export's file is named by the local day,
                                                                 # the same one from UTC-11 to UTC+11
BACKUP_TIME = datetime(2026, 10, 21, 16, 12, 0)                # the backup's stamp (setup's clock is local)
TOKEN_HEADER = "X-Monitor-Token"

# The made-up places the answers name in place of the temporary folder.
DEMO_SETTINGS = "C:\\Users\\demo\\.claude"
DEMO_DOCUMENTS = "C:\\Users\\demo\\Documents"
EXE = "C:\\Users\\demo\\AppData\\Local\\Programs\\ClaudeUsageMonitor\\ClaudeUsageMonitor.exe"
RISKY_EXE = "C:\\Users\\demo\\Apps & Tools\\ClaudeUsageMonitor\\ClaudeUsageMonitor.exe"   # cmd.exe misreads "&"
CLAUDE_EXE = "C:\\Users\\demo\\.local\\bin\\claude.exe"
CLAUDE_CMD = "C:\\Users\\demo\\AppData\\Roaming\\npm\\claude.cmd"
OTHER_TOOL = ("C:\\Users\\demo\\tools\\other-usage.exe", ["--serve"])
GET_TEXT = ("claude-usage:\n  Scope: User config (available in all your projects)\n  Status: Connected\n  Type: stdio\n"
            "  Command: {command}\n  Args: {args}\n  Environment:\n\n"
            'To remove this server, run: claude mcp remove "claude-usage" -s user\n')
URL_TEXT = ("claude-usage:\n  Scope: User config (available in all your projects)\n  Status: Connected\n  Type: http\n"
            "  URL: https://usage.example/mcp\n")
OS_WORDS = "Access is denied"                                  # the operating system's words, as a stand-in says them
DEMO_TIERS = {"tiers": [{"tier": "Example tier one", "members": [{"name": "Avery Example"}, "Rowan Sample"]},
                        {"tier": "Example tier two", "members": ["Mira Placeholder"]}]}
# A price table of its own (pricing.py wants five rows; the requests use the first), so the report ids' figures never
# follow the bundled one.
PRICES = {"version": "python-words", "source": "https://example.com/prices", "currency": "USD", "unit": "per_million_tokens",
          "cache_write_multipliers": {"5m": 1.25, "1h": 2.0},
          "models": [{"id": f"claude-demo-{n}", "name": f"Demo {n}", "input": 10, "output": 50, "cache_read": 1,
                      "fast_multiplier": None, "long_context": None} for n in range(1, 6)]}


# ── A claude kept in memory, and a Context around it ─────────────────────────────────────────────────────────────

class FakeClaude:
    """The claude command, in memory: --version, and mcp get / add / remove as Claude Code answers them. ``tool`` is the
    claude-usage tool's (command, args), or None; ``forced`` answers one kind of call ("version", "get", "add",
    "remove") with a Ran of its own."""

    def __init__(self, version: str = "2.1.316 (Claude Code)", tool: tuple[str, list[str]] | None = None,
                 forced: dict[str, Ran] | None = None) -> None:
        self.version = version
        self.tool = tool
        self.forced = dict(forced or {})

    def __call__(self, argv: Sequence[str]) -> Ran:
        rest = list(argv)[1:]
        if rest == ["--version"]:
            return self.forced.get("version") or Ran(0, f"{self.version}\n", "")
        if rest == ["mcp", "get", setup.MCP_NAME]:
            if "get" in self.forced:
                return self.forced["get"]
            if self.tool is None:
                return Ran(1, "", 'No MCP server found with name: "claude-usage".\n')
            return Ran(0, GET_TEXT.format(command=self.tool[0], args=" ".join(self.tool[1])), "")
        if rest[:2] == ["mcp", "add"]:
            if "add" in self.forced:
                return self.forced["add"]
            tail = rest[rest.index("--") + 1:]
            self.tool = (tail[0], tail[1:])
            return Ran(0, "Added stdio MCP server claude-usage to user config\n", "")
        if rest == ["mcp", "remove", setup.MCP_NAME, "-s", "user"]:
            if "remove" in self.forced:
                return self.forced["remove"]
            self.tool = None
            return Ran(0, "Removed MCP server claude-usage from user config\n", "")
        raise AssertionError(f"an unexpected claude call: {rest}")


@dataclasses.dataclass
class Rig:
    """One setup case's machine: its settings folder and file, its Context."""

    folder: Path
    ctx: setup.Context

    @property
    def settings(self) -> Path:
        return self.folder / setup.SETTINGS_NAME

    def write(self, doc: Any) -> None:
        """The settings file: bytes or text as they are, anything else as JSON."""
        self.folder.mkdir(parents=True, exist_ok=True)
        raw = doc if isinstance(doc, bytes) else doc.encode("utf-8") if isinstance(doc, str) else json.dumps(doc, indent=2).encode()
        self.settings.write_bytes(raw)


def make_rig(folder: Path, *, frozen: bool = True, exe: str = EXE, claude: str | None = CLAUDE_EXE, on_path: bool = True,
             fake: FakeClaude | None = None) -> Rig:
    """A Context whose config folder is ``folder``: setup reads and writes its settings.json there, and nowhere else. Its claude
    is a copy of ``fake``: a run changes the copy's tool, never the case's, so the cases answer the same every time."""
    ctx = setup.Context(frozen=frozen, executable=exe, env={setup.CONFIG_ENV: str(folder)}, home=folder.parent / "home",
                        which=lambda name: claude if name == setup.CLAUDE_COMMAND else None,
                        run=copy.deepcopy(fake) if fake is not None else FakeClaude(),
                        now=lambda: BACKUP_TIME, on_path=lambda name: name if on_path else None)
    return Rig(folder, ctx)


def ours(exe: str = EXE) -> dict:
    """The hooks setup writes for ``exe``, as a settings document."""
    doc: dict[str, Any] = {"hooks": {}}
    for event, *_rest in setup.HOOKS:
        doc["hooks"][event] = [setup.wanted_group(event, exe)]
    return doc


def one_different(exe: str = EXE) -> dict:
    """This app's SessionStart hook with other args, the rest missing: Install updates one and adds four."""
    group = setup.wanted_group("SessionStart", exe)
    group["hooks"][0]["args"] = ["--hook"]
    return {"model": "opus", "hooks": {"SessionStart": [group]}}


def with_gate(exe: str = EXE) -> dict:
    """The hooks and a --gate entry the user added by hand (it stays, and the uninstaller says so)."""
    doc = ours(exe)
    doc["hooks"]["PreToolUse"] = [{"matcher": "Agent|Workflow", "hooks": [
        {"type": "command", "command": setup.command_of(exe), "args": ["--gate", "--session", "95"], "timeout": 45}]}]
    return doc


@contextlib.contextmanager
def patched(owner: Any, name: str, value: Any) -> Iterator[None]:
    """``owner.name`` is ``value`` inside the block, and what it was after it."""
    old = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, old)


def os_error(*_args: Any, **_kwargs: Any) -> Any:
    raise PermissionError(13, OS_WORDS)


@contextlib.contextmanager
def unreadable(rig: Rig) -> Iterator[None]:
    """The settings file cannot be read: Path.read_text of it raises the operating system's refusal."""
    real = Path.read_text
    target = rig.settings

    def read_text(self: Path, *args: Any, **kwargs: Any) -> str:
        if self == target:
            raise PermissionError(13, OS_WORDS)
        return real(self, *args, **kwargs)

    with patched(Path, "read_text", read_text):
        yield


@contextlib.contextmanager
def changed_while_working(rig: Rig) -> Iterator[None]:
    """Something writes the settings file right after setup has read it (Claude Code saves it too)."""
    real = setup.read_settings

    def read_then_saved(path: Path) -> Any:
        found = real(path)
        with path.open("a", encoding="utf-8") as out:
            out.write("\n ")
        return found

    with patched(setup, "read_settings", read_then_saved):
        yield


@contextlib.contextmanager
def unwritable(rig: Rig) -> Iterator[None]:
    """The new settings file cannot be written: the write raises the operating system's refusal."""
    with patched(setup, "write_settings", os_error):
        yield


# ── The setup cases ───────────────────────────────────────────────────────────────────────────────────────────────

# Each: (name, what is asked, how the machine is set up, a block around the asking). What is asked: "status" (GET
# /api/guard's setup), "install" or "remove" (POST /api/guard/setup), "here" (remove(only_here=True), the uninstaller's).
SetupCase = tuple[str, str, Callable[[Path], Rig], Callable[[Rig], Any] | None]


def rig_with(doc: Any = None, **options: Any) -> Callable[[Path], Rig]:
    def make(folder: Path) -> Rig:
        rig = make_rig(folder, **options)
        if doc is not None:
            rig.write(doc)
        return rig
    return make


NOT_UTF8 = b"\xff\xfe{\x00}"
INVALID_JSON = "{ nope"
NOT_OBJECT = "[1, 2]"
HOOKS_NOT_OBJECT = {"hooks": []}
EVENT_NOT_LIST = {"hooks": {"Stop": {"hooks": []}}}
TOO_LARGE = '{"hooks": {}, "big": 1e999}'          # reads as infinity: cannot be written back as strict JSON
FAILED = Ran(1, "", "Error: something went wrong in the config\n")
SILENT = Ran(3, "", "")
TIMED_OUT = Ran(None, "", "timed out")
NOT_STARTED = Ran(None, "", "FileNotFoundError")
UNKNOWN_GET = Ran(1, "", "Error: could not read the MCP configuration\n")
EXISTS = Ran(1, "", "MCP server claude-usage already exists in user config\n")


def claude_says(**options: Any) -> FakeClaude:
    return FakeClaude(**options)


SETUP_CASES: list[SetupCase] = [
    # where setup stands (only the reason and the errors are Python's words)
    ("status-from-source", "status", rig_with(frozen=False), None),
    ("status-no-claude", "status", rig_with(claude=None), None),
    ("status-no-claude-invalid-json", "status", rig_with(INVALID_JSON, claude=None), None),
    ("status-not-utf8", "status", rig_with(NOT_UTF8), None),
    ("status-unreadable", "status", rig_with({}), unreadable),
    ("status-invalid-json", "status", rig_with(INVALID_JSON), None),
    ("status-not-object", "status", rig_with(NOT_OBJECT), None),
    ("status-hooks-not-object", "status", rig_with(HOOKS_NOT_OBJECT), None),
    ("status-event-not-list", "status", rig_with(EVENT_NOT_LIST), None),
    # Install refused before anything was written
    ("install-from-source", "install", rig_with(frozen=False), None),
    ("install-no-claude", "install", rig_with(claude=None), None),
    ("install-version-unknown", "install", rig_with(fake=claude_says(forced={"version": FAILED})), None),
    ("install-version-unknown-off-path", "install", rig_with(on_path=False, fake=claude_says(version="Claude Code")), None),
    ("install-too-old", "install", rig_with(claude=CLAUDE_CMD, fake=claude_says(version="2.1.94 (Claude Code)")), None),
    ("install-too-old-off-path", "install", rig_with(on_path=False, fake=claude_says(version="2.1.94 (Claude Code)")), None),
    ("install-too-old-invalid-json", "install", rig_with(INVALID_JSON, fake=claude_says(version="2.1.94 (Claude Code)")), None),
    ("install-not-utf8", "install", rig_with(NOT_UTF8), None),
    ("install-unreadable", "install", rig_with({}), unreadable),
    ("install-invalid-json", "install", rig_with(INVALID_JSON), None),
    ("install-not-object", "install", rig_with(NOT_OBJECT), None),
    ("install-hooks-not-object", "install", rig_with(HOOKS_NOT_OBJECT), None),
    ("install-event-not-list", "install", rig_with(EVENT_NOT_LIST), None),
    ("install-settings-changed", "install", rig_with({}), changed_while_working),
    ("install-too-large", "install", rig_with(TOO_LARGE), None),
    ("install-write-failed", "install", rig_with({}), unwritable),
    # Install: the hooks, then the MCP tool
    ("install-fresh", "install", rig_with(), None),
    ("install-updated", "install", rig_with(one_different()), None),
    ("install-in-place", "install", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]))), None),
    ("install-cmd-shim", "install", rig_with(exe=RISKY_EXE, claude=CLAUDE_CMD), None),
    ("install-other-removed", "install", rig_with(ours(), fake=claude_says(tool=OTHER_TOOL)), None),
    ("install-other-url-removed", "install", rig_with(ours(), fake=claude_says(forced={"get": Ran(0, URL_TEXT, "")})), None),
    ("install-other-stuck", "install", rig_with(ours(), fake=claude_says(tool=OTHER_TOOL, forced={"remove": FAILED})), None),
    ("install-other-stuck-timeout", "install", rig_with(ours(), fake=claude_says(tool=OTHER_TOOL, forced={"remove": TIMED_OUT})),
     None),
    ("install-exists-unknown", "install", rig_with(ours(), fake=claude_says(forced={"get": UNKNOWN_GET, "add": EXISTS})), None),
    ("install-exists-unknown-off-path", "install",
     rig_with(ours(), on_path=False, fake=claude_says(forced={"get": UNKNOWN_GET, "add": EXISTS})), None),
    ("install-add-failed", "install", rig_with(ours(), fake=claude_says(forced={"add": FAILED})), None),
    ("install-add-failed-silent", "install", rig_with(ours(), fake=claude_says(forced={"add": SILENT})), None),
    ("install-add-timeout", "install", rig_with(ours(), fake=claude_says(forced={"add": TIMED_OUT})), None),
    ("install-add-not-started", "install", rig_with(ours(), fake=claude_says(forced={"add": NOT_STARTED})), None),
    # Remove, the guard card's
    ("remove-from-source", "remove", rig_with(frozen=False), None),
    ("remove-not-utf8", "remove", rig_with(NOT_UTF8), None),
    ("remove-unreadable", "remove", rig_with({}), unreadable),
    ("remove-invalid-json", "remove", rig_with(INVALID_JSON), None),
    ("remove-hooks-not-object", "remove", rig_with(HOOKS_NOT_OBJECT), None),
    ("remove-settings-changed", "remove", rig_with(ours()), changed_while_working),
    ("remove-too-large", "remove", rig_with(json.dumps(ours())[:-1] + ', "big": 1e999}'), None),
    ("remove-write-failed", "remove", rig_with(ours()), unwritable),
    ("remove-all", "remove", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]))), None),
    ("remove-nothing", "remove", rig_with({}), None),
    ("remove-other-left", "remove", rig_with(ours(), fake=claude_says(tool=OTHER_TOOL)), None),
    ("remove-mcp-unknown", "remove", rig_with(ours(), fake=claude_says(forced={"get": UNKNOWN_GET})), None),
    ("remove-mcp-unknown-off-path", "remove", rig_with(ours(), on_path=False, fake=claude_says(forced={"get": UNKNOWN_GET})),
     None),
    ("remove-mcp-failed", "remove", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]), forced={"remove": FAILED})), None),
    ("remove-mcp-timeout", "remove", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]), forced={"remove": TIMED_OUT})),
     None),
    ("remove-no-claude", "remove", rig_with(ours(), claude=None), None),
    # Remove, the uninstaller's (only_here): nothing is left to press, so what could not be done is done by hand
    ("here-from-source", "here", rig_with(frozen=False), None),
    ("here-not-utf8", "here", rig_with(NOT_UTF8, claude=None), None),
    ("here-unreadable", "here", rig_with({}, claude=None), unreadable),
    ("here-invalid-json", "here", rig_with(INVALID_JSON, fake=claude_says(tool=(EXE, ["--mcp"]))), None),
    ("here-hooks-not-object", "here", rig_with(HOOKS_NOT_OBJECT, claude=None), None),
    ("here-settings-changed", "here", rig_with(ours(), claude=None), changed_while_working),
    ("here-too-large", "here", rig_with(json.dumps(ours())[:-1] + ', "big": 1e999}', claude=None), None),
    ("here-write-failed", "here", rig_with(ours(), claude=None), unwritable),
    ("here-all", "here", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]))), None),
    ("here-gate-left", "here", rig_with(with_gate(), fake=claude_says(tool=(EXE, ["--mcp"]))), None),
    ("here-nothing-no-claude", "here", rig_with({}, claude=None), None),
    ("here-mcp-failed", "here", rig_with(ours(), fake=claude_says(tool=(EXE, ["--mcp"]), forced={"remove": SILENT})), None),
]


# ── A server to ask ───────────────────────────────────────────────────────────────────────────────────────────────

class Asker:
    """Real ApiServers on 127.0.0.1, made for this run and stopped at its end, and the requests to them."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.started: list[server.ApiServer] = []
        self.settings: list[Settings] = []
        self.count = 0

    def server(self, **overrides: Any) -> server.ApiServer:
        self.count += 1
        folder = self.root / f"server-{self.count}"
        folder.mkdir(parents=True)
        settings = Settings(folder / "settings.json", save_delay_s=0.0)
        self.settings.append(settings)
        options: dict[str, Any] = dict(
            state_provider=lambda: None, settings=settings, refresh_cb=lambda: None,
            update_cb={"check": lambda: {"available": False, "checked": True}, "apply": lambda: {"mode": "browser"},
                       "skip": lambda: {"skipped": True}},
            dashboard_closed_cb=lambda pid: True, version="2.4.0-words", dev=True, wall_clock=lambda: NOW,
            supporters_opener=lambda url, timeout: json.dumps(DEMO_TIERS).encode(), guard_dir=folder / "guard",
            locale_provider=lambda: i18n.ENGLISH, update_status=lambda: {"phase": "idle"})
        options.update(overrides)
        api = server.ApiServer(**options)
        api.start()
        self.started.append(api)
        return api

    def close(self) -> None:
        for api in self.started:
            api.stop()
        for settings in self.settings:
            settings.close()


def ask(api: server.ApiServer, method: str, path: str, *, body: bytes | None = None, headers: dict[str, str] | None = None,
        token: bool = True, key: bool = True, host: str | None = None, length: str | None = None) -> tuple[int, str, str]:
    """(status, content type, body text) of one request, made as the page makes it: the token on /api/, the key on /."""
    conn = http.client.HTTPConnection("127.0.0.1", api.port, timeout=10)
    try:
        target = f"/?k={api.token}" if key and path == "/" else path
        conn.putrequest(method, target, skip_host=host is not None, skip_accept_encoding=True)
        if host is not None:
            conn.putheader("Host", host)
        sent = dict(headers or {})
        if token and path.startswith("/api/"):
            sent.setdefault(TOKEN_HEADER, api.token)
        if body is not None:
            sent.setdefault("Content-Type", "application/json")
        if length is not None:
            sent["Content-Length"] = length
        elif body is not None and "Transfer-Encoding" not in sent:
            sent["Content-Length"] = str(len(body))
        for name, value in sent.items():
            conn.putheader(name, value)
        conn.endheaders()
        if body is not None:
            conn.send(body)
        response = conn.getresponse()
        data = response.read().decode("utf-8")
        return response.status, response.getheader("Content-Type") or "", data
    finally:
        conn.close()


def http_case(name: str, route: str, answer: tuple[int, str, str]) -> dict:
    """An error the server answered: its status and its body (JSON, or the text of a plain one)."""
    status, kind, text = answer
    plain = kind.startswith("text/plain")
    return {"name": name, "kind": "http", "route": route, "status": status, "type": "plain" if plain else "json",
            "answer": text if plain else json.loads(text)}


def post(body: Any) -> bytes:
    return json.dumps(body).encode("utf-8")


class BrokenStore:
    """A statistics database whose every query fails on SQLite (the reader tries twice, then gives up)."""

    def __getattr__(self, name: str) -> Any:
        def fail(*_args: Any, **_kwargs: Any) -> Any:
            raise sqlite3.OperationalError("database is locked")
        return fail

    def close(self) -> None:
        pass


def raises(error: BaseException) -> Callable[..., Any]:
    def call(*_args: Any, **_kwargs: Any) -> Any:
        raise error
    return call


class RefusingSettings(Settings):
    """Settings whose own rules refuse a change the endpoint's specs let through (settings.py's last line), with its words."""

    def update(self, mapping: Any) -> None:
        from usage_monitor import settings as settings_module
        settings_module._check("show_floating", None)


def server_cases(asker: Asker) -> list[dict]:
    plain = asker.server()
    cases = [
        http_case("http-host", "*", ask(plain, "GET", "/api/state", host="evil.example")),
        http_case("http-key-page", "GET /", ask(plain, "GET", "/", key=False)),
        http_case("http-token", "*", ask(plain, "GET", "/api/state", token=False)),
        http_case("http-not-found", "GET /elsewhere", ask(plain, "GET", "/elsewhere")),
        http_case("http-method", "POST /", ask(plain, "POST", "/", body=b"")),
        http_case("http-unknown-report", "GET /api/analytics", ask(plain, "GET", "/api/analytics/forecast")),
        http_case("http-unknown-update", "POST /api/update", ask(plain, "POST", "/api/update/rollback", body=b"")),
        http_case("http-unknown-route", "GET /api/elsewhere", ask(plain, "GET", "/api/elsewhere")),
        http_case("http-static-catalog", "GET /static", ask(plain, "GET", "/static/i18n/xx.js")),
        http_case("http-static-unsafe", "GET /static", ask(plain, "GET", "/static/themes%5Cnostromo.css")),
        http_case("http-static-missing", "GET /static", ask(plain, "GET", "/static/themes/elsewhere.css")),
    ]
    empty = asker.root / "empty-webui"
    empty.mkdir()
    cases.append(http_case("http-index-missing", "GET /", ask(asker.server(webui_dir=empty), "GET", "/")))
    cases.append(http_case("http-update-status-none", "GET /api/update/status",
                           ask(asker.server(update_status=None), "GET", "/api/update/status")))
    cases.append(http_case("http-update-status-failed", "GET /api/update/status",
                           ask(asker.server(update_status=raises(RuntimeError("no record"))), "GET", "/api/update/status")))
    # the statistics routes: the query, then the database
    stats = asker.server(analytics_store=lambda: Store(asker.root / "stats.db"))
    cases += [
        http_case("http-query-bad", "GET /api/analytics", ask(stats, "GET", "/api/analytics/cost?window=%ff")),
        http_case("http-query-unknown", "GET /api/analytics", ask(stats, "GET", "/api/analytics/cost?windw=week")),
        http_case("http-query-repeated", "GET /api/analytics", ask(stats, "GET", "/api/analytics/cost?window=week&window=week")),
        http_case("http-query-window", "GET /api/analytics", ask(stats, "GET", "/api/analytics/cost?window=decade")),
        http_case("http-query-days", "GET /api/analytics", ask(stats, "GET", "/api/analytics/history?days=3")),
        http_case("http-export-format", "GET /api/export", ask(stats, "GET", "/api/export?format=xml")),
        http_case("http-export-missing", "GET /api/export", ask(stats, "GET", "/api/export")),
    ]
    no_stats = asker.server(analytics_store=None)
    busy = asker.server(analytics_store=BrokenStore)
    closed = asker.server(analytics_store=raises(OSError(13, OS_WORDS)))
    cases += [
        http_case("http-stats-unavailable", "GET /api/analytics", ask(no_stats, "GET", "/api/analytics/cost")),
        http_case("http-stats-busy", "GET /api/analytics", ask(busy, "GET", "/api/analytics/cost")),
        http_case("http-stats-closed", "GET /api/analytics", ask(closed, "GET", "/api/analytics/cost")),
        http_case("http-export-unavailable", "GET /api/export", ask(no_stats, "GET", "/api/export?format=csv")),
        http_case("http-export-busy", "GET /api/export", ask(busy, "GET", "/api/export?format=csv")),
        http_case("http-export-closed", "GET /api/export", ask(closed, "GET", "/api/export?format=csv")),
    ]
    # the settings
    cases += [
        http_case("http-settings-not-object", "POST /api/settings", ask(plain, "POST", "/api/settings", body=post([]))),
        http_case("http-settings-unknown", "POST /api/settings", ask(plain, "POST", "/api/settings", body=post({"shiny": 1}))),
        http_case("http-settings-invalid", "POST /api/settings", ask(plain, "POST", "/api/settings", body=post({"billing_day": 99}))),
        http_case("http-settings-theme", "POST /api/settings", ask(plain, "POST", "/api/settings", body=post({"theme_id": "sepia"}))),
        http_case("http-settings-variant", "POST /api/settings",
                  ask(plain, "POST", "/api/settings", body=post({"theme_id": "gates", "theme_variant": "amber"}))),
    ]
    refusing_folder = asker.root / "refusing"
    refusing_folder.mkdir()
    refusing = RefusingSettings(refusing_folder / "settings.json", save_delay_s=0.0)
    asker.settings.append(refusing)
    cases.append(http_case("http-settings-refused", "POST /api/settings",
                           ask(asker.server(settings=refusing), "POST", "/api/settings", body=post({"show_floating": False}))))
    installed = asker.server(dev=False)
    cases.append(http_case("http-settings-startup", "POST /api/settings",
                           ask(installed, "POST", "/api/settings", body=post({"launch_on_startup": True}))))
    with patched(server, "importlib", types.SimpleNamespace(import_module=raises(ImportError("no themes")))):
        cases.append(http_case("http-themes-unavailable", "GET /api/themes", ask(plain, "GET", "/api/themes")))
    # the buttons' routes
    cases.append(http_case("http-refresh-unavailable", "POST /api/refresh",
                           ask(asker.server(refresh_cb=None), "POST", "/api/refresh", body=b"")))
    cases.append(http_case("http-notice-pid", "POST /api/dashboard/closed", ask(plain, "POST", "/api/dashboard/closed", body=post({}))))
    cases.append(http_case("http-notice-unmanaged", "POST /api/dashboard/closed",
                           ask(asker.server(dashboard_closed_cb=None), "POST", "/api/dashboard/closed", body=post({"pid": 4242}))))
    cases.append(http_case("http-notice-failed", "POST /api/dashboard/closed",
                           ask(asker.server(dashboard_closed_cb=raises(RuntimeError("gone"))), "POST", "/api/dashboard/closed",
                               body=post({"pid": 4242}))))
    no_updates = asker.server(update_cb={})
    failing_updates = asker.server(update_cb={op: raises(RuntimeError("GitHub said no")) for op in server.UPDATE_OPERATIONS})
    for op in server.UPDATE_OPERATIONS:
        cases.append(http_case(f"http-update-{op}-unavailable", f"POST /api/update/{op}",
                               ask(no_updates, "POST", f"/api/update/{op}", body=b"")))
        cases.append(http_case(f"http-update-{op}-failed", f"POST /api/update/{op}",
                               ask(failing_updates, "POST", f"/api/update/{op}", body=b"")))
    blocked = asker.root / "guard-is-a-file"
    blocked.write_text("", encoding="utf-8")
    cases.append(http_case("http-resume-failed", "POST /api/guard/resume",
                           ask(asker.server(guard_dir=blocked), "POST", "/api/guard/resume", body=b"")))
    cases.append(http_case("http-setup-action", "POST /api/guard/setup", ask(plain, "POST", "/api/guard/setup",
                                                                             body=post({"action": "repair"}))))
    no_setup = asker.server(setup_cb={})
    failing_setup = asker.server(setup_cb={action: raises(RuntimeError("setup broke")) for action in server.GUARD_SETUP_ACTIONS})
    for action in server.GUARD_SETUP_ACTIONS:
        cases.append(http_case(f"http-setup-{action}-unavailable", "POST /api/guard/setup",
                               ask(no_setup, "POST", "/api/guard/setup", body=post({"action": action}))))
        cases.append(http_case(f"http-setup-{action}-failed", "POST /api/guard/setup",
                               ask(failing_setup, "POST", "/api/guard/setup", body=post({"action": action}))))
    # the body of a request
    cases += [
        http_case("http-body-chunked", "POST /api/settings", ask(plain, "POST", "/api/settings",
                                                                 headers={"Transfer-Encoding": "chunked"})),
        http_case("http-body-length", "POST /api/settings", ask(plain, "POST", "/api/settings", length="many")),
        http_case("http-body-negative", "POST /api/settings", ask(plain, "POST", "/api/settings", length="-1")),
        http_case("http-body-large", "POST /api/settings", ask(plain, "POST", "/api/settings", body=b" " * (70 * 1024))),
        http_case("http-body-not-json", "POST /api/settings", ask(plain, "POST", "/api/settings", body=b"{")),
        # a handler that raised: the same answer on every route
        http_case("http-internal", "*", ask(asker.server(state_provider=raises(RuntimeError("a bug"))), "GET", "/api/state")),
    ]
    return cases


# ── Setup, through the server ─────────────────────────────────────────────────────────────────────────────────────

def setup_cases(asker: Asker) -> list[dict]:
    holder: dict[str, setup.Context] = {}
    api = asker.server(setup_cb={"status": lambda: setup.status(holder["ctx"]), "install": lambda: setup.install(holder["ctx"]),
                                 "remove": lambda: setup.remove(holder["ctx"])})
    cases = []
    for name, asked, make, around in SETUP_CASES:
        folder = asker.root / name
        rig = make(folder)
        holder["ctx"] = rig.ctx
        with around(rig) if around else contextlib.nullcontext():
            if asked == "status":
                answer = guard_setup(api)
                kind = "setup-status"
            elif asked == "here":
                answer = json.loads(json.dumps(server.to_jsonable(setup.remove(rig.ctx, only_here=True)), ensure_ascii=False))
                kind = "uninstall"
            else:
                status, _type, text = ask(api, "POST", "/api/guard/setup", body=post({"action": asked}))
                assert status == 200, (name, status, text)
                answer = json.loads(text)
                kind = "setup"
        cases.append(scrubbed({"name": name, "kind": kind, "action": asked, "answer": answer}, folder, DEMO_SETTINGS))
    # the server's own: a dev instance, a status it has no getter for, a status that failed
    dev = asker.server(setup_cb=None)
    cases.append({"name": "status-dev-instance", "kind": "setup-status", "action": "status", "answer": guard_setup(dev)})
    for action in server.GUARD_SETUP_ACTIONS:
        status, _type, text = ask(dev, "POST", "/api/guard/setup", body=post({"action": action}))
        assert status == 200, text
        cases.append({"name": f"{action}-dev-instance", "kind": "setup", "action": action, "answer": json.loads(text)})
    cases.append({"name": "status-unavailable-here", "kind": "setup-status", "action": "status",
                  "answer": guard_setup(asker.server(setup_cb={}))})
    cases.append({"name": "status-unreadable-now", "kind": "setup-status", "action": "status",
                  "answer": guard_setup(asker.server(setup_cb={"status": raises(RuntimeError("claude hung"))}))})
    return cases


def guard_setup(api: server.ApiServer) -> Any:
    """GET /api/guard's setup, once the server has the status (it answers with what it has after half a second)."""
    api._setup_status.clear()
    api._setup_status.get()
    status, _type, text = ask(api, "GET", "/api/guard")
    assert status == 200, text
    return json.loads(text)["setup"]


def scrubbed(value: Any, folder: Path, stand_in: str) -> Any:
    """``value`` with the temporary ``folder`` written as ``stand_in`` (and its forward-slash form as such)."""
    if isinstance(value, str):
        return value.replace(str(folder), stand_in).replace(folder.as_posix(), stand_in.replace("\\", "/"))
    if isinstance(value, list):
        return [scrubbed(item, folder, stand_in) for item in value]
    if isinstance(value, dict):
        return {key: scrubbed(item, folder, stand_in) for key, item in value.items()}
    return value


# ── The export, through the app's window ──────────────────────────────────────────────────────────────────────────

class SaveWindow:
    """pywebview's window, as far as the save dialog goes: it answers with ``answer`` and keeps the labels it was given."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.labels: list[list[str]] = []

    def create_file_dialog(self, dialog_type: Any = None, directory: str = "", allow_multiple: bool = False,
                           save_filename: str = "", file_types: Any = ()) -> Any:
        self.labels.append(list(file_types))
        return self.answer(save_filename) if callable(self.answer) else self.answer


class Unreachable:
    def open(self, request: Any, timeout: float = 0) -> Any:
        raise urllib.error.URLError(ConnectionRefusedError(10061, "nobody is listening"))


def export_cases(asker: Asker) -> list[dict]:
    db = asker.root / "export.db"
    Store(db).close()
    api = asker.server(analytics_store=lambda: Store(db), wall_clock=lambda: EXPORT_NOW)
    base = f"http://127.0.0.1:{api.port}"
    folder = asker.root / "export"
    folder.mkdir()
    there = lambda name: (str(folder / name),)        # noqa: E731 (the dialog's answer: the name it suggested, here)
    cases: list[dict] = []
    labels: dict[str, list[str]] = {}

    def save(name: str, fmt: Any, answer: Any = there, *, token: str | None = None, at: str | None = None, bound: bool = True,
             busy: bool = False) -> None:
        bridge = dashboard.DashboardApi(token or api.token, at or base)
        window = SaveWindow(answer)
        if bound:
            bridge._bind(window)
        if busy:
            bridge._saving.acquire()
        result = bridge.save_export(fmt)
        if window.labels and fmt in dashboard.EXPORT_FORMATS:
            labels.setdefault(fmt, window.labels[0])
        cases.append(scrubbed({"name": name, "kind": "export", "fmt": fmt, "answer": result}, folder, DEMO_DOCUMENTS))

    with fake_webview():
        save("export-saved-csv", "csv")
        save("export-saved-json", "json")
        save("export-cancelled", "csv", None)
        save("export-dialog-open", "csv", busy=True)
        save("export-dialog-raises", "csv", raises(RuntimeError("the dialog broke")))
        save("export-format", "xml")
        save("export-not-ready", "csv", bound=False)
        save("export-refused", "csv", token="not-the-monitors-token")
        no_stats = asker.server(analytics_store=None)
        save("export-refused-unavailable", "csv", token=no_stats.token, at=f"http://127.0.0.1:{no_stats.port}")
        with patched(dashboard, "_local_opener", lambda: Unreachable()):
            save("export-unreachable", "json")
        save("export-not-local", "csv", at="http://example.com:80")
        with patched(dashboard, "MAX_EXPORT_BYTES", 5):         # the JSON export of an empty database is longer than that
            save("export-too-large", "json")
        with patched(dashboard, "_write_atomic", os_error):
            save("export-write-failed", "csv")
    cases.append({"name": "export-dialog-labels", "kind": "dialog", "answer": labels})
    return cases


@contextlib.contextmanager
def fake_webview() -> Iterator[None]:
    """pywebview's module as far as the save dialog's kind goes (the window double opens nothing), and after the block
    whatever was there before."""
    old = sys.modules.get("webview")
    sys.modules["webview"] = types.SimpleNamespace(FileDialog=types.SimpleNamespace(SAVE=30))   # type: ignore[assignment]
    try:
        yield
    finally:
        if old is None:
            sys.modules.pop("webview", None)
        else:
            sys.modules["webview"] = old


# ── Status details, supporters, themes, reports, over items ───────────────────────────────────────────────────────

NEXT = "16:17:00"
DETAILS: list[tuple[str, str, details.Detail, int | None]] = [
    ("detail-loading", "loading", details.Detail(details.LOADING), None),
    ("detail-paused", "paused", details.Detail(details.PAUSED), None),
    ("detail-updated", "live", details.Detail(details.UPDATED, {"clock": "16:11:48"}), None),
    ("detail-expired", "stale", details.Detail(details.EXPIRED), None),
    ("detail-refused-renew", "stale", details.refused(401), 401),
    ("detail-refused-login", "stale", details.refused(403), 403),
    ("detail-no-sign-in", "no_credentials", details.Detail(details.NO_SIGN_IN), None),
    ("detail-rate-limited", "rate_limited", details.Detail(details.RATE_LIMITED), None),
    ("detail-rate-limited-next", "rate_limited", details.Detail(details.RATE_LIMITED).with_next_try(NEXT), None),
    *[(f"detail-offline-{reason.replace('_', '-')}", "offline", details.offline(reason), None) for reason in details._REASONS],
    ("detail-offline-http", "offline", details.offline("http", 503), None),
    ("detail-offline-next", "offline", details.offline("timed_out").with_next_try(NEXT), None),
]


def detail_cases() -> list[dict]:
    out = []
    for name, status, detail, refused in DETAILS:
        answer = {"status": status, "status_detail": details.english(detail), "detail": server.to_jsonable(detail),
                  "signin_refused": refused}
        out.append({"name": name, "kind": "detail", "answer": answer})
    return out


def supporters_cases(asker: Asker) -> list[dict]:
    def get(opener: Callable[[str, float], bytes]) -> Any:
        status, _type, text = ask(asker.server(supporters_opener=opener), "GET", "/api/supporters")
        assert status == 200, text
        return json.loads(text)

    class Huge:
        def __enter__(self) -> "Huge":
            return self

        def __exit__(self, *_exc: Any) -> None:
            return None

        def read(self, size: int = -1) -> bytes:
            return b" " * size

    # urlopen's timeout: a URLError whose reason is the socket's TimeoutError (#102 tells the timeout apart by it; the words
    # are the ones a string reason gave)
    out = [{"name": "supporters-timeout", "kind": "supporters",
            "answer": get(raises(urllib.error.URLError(TimeoutError("timed out"))))},
           {"name": "supporters-shape", "kind": "supporters", "answer": get(lambda url, timeout: b'"everyone"')}]
    # the real opener, its download larger than the list may be (urllib's urlopen answering, never the network)
    with patched(server.urllib.request, "urlopen", lambda request, timeout=0: Huge()):
        out.append({"name": "supporters-too-large", "kind": "supporters", "answer": get(server._default_opener)})
    return out


def themes_case(asker: Asker) -> dict:
    status, _type, text = ask(asker.server(), "GET", "/api/themes")
    assert status == 200, text
    return {"name": "themes", "kind": "themes", "answer": json.loads(text)}


def report_cases(asker: Asker) -> list[dict]:
    """The rows whose name is an id the page words: the folded "other" rows of folders and launch folders, a request with
    no folder ("(unknown)") and one in a temporary folder ("(temp)"), effort "default", and the odometer's comparisons."""
    prices = Pricing.from_dict(copy.deepcopy(PRICES))
    db = asker.root / "reports.db"
    day = NOW - timedelta(days=2)
    records = []
    for i in range(18):           # three past the fifteen each list names; the first two spend most, so they are named
        cwd = None if i == 0 else "C:\\Users\\demo\\AppData\\Local\\Temp\\scratch-1" if i == 1 else f"C:\\Users\\demo\\code\\project-{i:02d}"
        records.append(models.RequestRecord(
            key=f"r{i:02d}", message_id=f"msg_r{i:02d}", request_id=f"req_r{i:02d}", ts=day + timedelta(minutes=i),
            session_id=f"s{i:02d}", project=f"C--Users-demo-code-project-{i:02d}", cwd=cwd, git_branch="main",
            is_subagent=False, agent_id=None, model="claude-demo-1", input_tokens=(18 - i) * 100_000, output_tokens=1000,
            effort=None if i % 2 else "high"))
    with Store(db) as store:
        store.add_items(records, prices)
    api = asker.server(analytics_store=lambda: Store(db), pricing_provider=lambda: prices)

    def report(path: str) -> Any:
        status, _type, text = ask(api, "GET", path)
        assert status == 200, text
        return json.loads(text)

    cost = report("/api/analytics/cost?window=all")["breakdowns"]
    effort = report("/api/analytics/efficiency?window=all")["effort"]
    comparisons = report("/api/analytics/history")["odometer"]["comparisons"]
    return [
        {"name": "report-folders", "kind": "report", "report": "cost", "part": "by_folder", "answer": cost["by_folder"]},
        {"name": "report-launch-folders", "kind": "report", "report": "cost", "part": "by_project", "answer": cost["by_project"]},
        {"name": "report-effort", "kind": "report", "report": "efficiency", "part": "effort", "answer": effort},
        {"name": "report-comparisons", "kind": "report", "report": "history", "part": "comparisons", "answer": comparisons},
    ]


def over_case() -> dict:
    """The guard holding on all four kinds of limit: the session, the week, a model's week and a surface's week."""
    resets = (NOW + timedelta(hours=3, minutes=27)).isoformat()
    week = (NOW + timedelta(days=2)).isoformat()
    doc = {"session": {"label": "SESSION", "model": None, "percent": 96.0, "resets_at": resets},
           "weekly": {"label": "WEEKLY", "model": None, "percent": 91.5, "resets_at": week},
           "scoped": [{"label": "FABLE WEEKLY", "model": "Fable", "percent": 84.0, "resets_at": week},
                      {"label": "CLAUDE CODE WEEKLY", "model": None, "percent": 81.0, "resets_at": week}]}
    policy = {"enabled": True, "enabled_at": (NOW - timedelta(hours=2)).isoformat(), "session_cap": 95, "weekly_cap": 90,
              "scoped_cap": 80, "stagger_s": 120}
    return {"name": "guard-over", "kind": "over", "answer": server.to_jsonable(agent_guard.evaluate(doc, policy, NOW))}


# ── All of it ─────────────────────────────────────────────────────────────────────────────────────────────────────

# The Windows accent the page record (page_words_english_python.json) was made under. /api/themes sends Gates' "system"
# colours as applied (themes.live_variant), from this PC's accent, so every run reads this one instead: the answers are then
# the same on every PC, a CI runner's included.
RECORD_ACCENT = "#d0000c"


@contextlib.contextmanager
def quiet_machine() -> Iterator[None]:
    """What a run must never touch: the Run entry (a stand-in that says it is off and refuses a change), a dev shell's
    USAGE_MONITOR_DEV_INSTANCE, which would make every server a dev one, and this PC's Windows accent (RECORD_ACCENT's)."""
    from usage_monitor import themes  # noqa: PLC0415  (the module the server's /api/themes imports)

    fake_startup = types.SimpleNamespace(is_enabled=lambda: False, set_enabled=os_error)
    dev = os.environ.pop(server.DEV_ENV, None)
    try:
        with patched(server, "startup", fake_startup), patched(themes, "_platform_accent", lambda: RECORD_ACCENT):
            yield
    finally:
        if dev is not None:
            os.environ[server.DEV_ENV] = dev


def answers() -> list[dict]:
    """Every case, as its route answers it, in the record's order."""
    with tempfile.TemporaryDirectory(prefix="python-words-") as temp, quiet_machine():
        asker = Asker(Path(temp))
        try:
            cases = (setup_cases(asker) + server_cases(asker) + export_cases(asker) + detail_cases()
                     + supporters_cases(asker) + [themes_case(asker)] + report_cases(asker) + [over_case()])
        finally:
            asker.close()
    names = [case["name"] for case in cases]
    assert len(names) == len(set(names)), "two cases share a name"
    return cases


def answers_file() -> dict:
    """What --answers prints, for tests/page_words.js --python: the moment the cases are at (the page's) and every case."""
    return {"now": NOW.isoformat(), "cases": answers()}


def text_of(line: Any) -> str:
    """A line's English: a string as it is, an object by its text."""
    return line["text"] if isinstance(line, dict) else line


SETUP_FIELDS = ("reason", "errors", "warnings", "changed", "unchanged")


def english(case: dict) -> list[list[str]]:
    """What the record holds of a case's words: [field, text] lines in the answer's order."""
    kind, answer = case["kind"], case["answer"]
    lines: list[list[str]] = []
    if kind in ("setup-status", "setup", "uninstall"):
        for field in SETUP_FIELDS:
            value = answer.get(field)
            for line in value if isinstance(value, list) else [value] if value else []:
                lines.append([field, text_of(line)])
    elif kind == "http":
        lines.append(["text" if case["type"] == "plain" else "error", answer if case["type"] == "plain" else answer["error"]])
    elif kind == "export":
        if answer.get("error") is not None:
            lines.append(["error", answer["error"]])
    elif kind == "dialog":
        lines += [[fmt, label] for fmt in sorted(answer) for label in answer[fmt]]
    elif kind == "detail":
        lines.append(["status_detail", answer["status_detail"]])
    elif kind == "supporters":
        lines.append(["error", answer["error"]])
    elif kind == "themes":
        for theme in answer["themes"]:
            lines += [[theme["id"] + ".name", theme["name"]], [theme["id"] + ".tagline", theme["tagline"]]]
            lines += [[theme["id"] + "." + variant["id"], variant["name"]] for variant in theme["variants"]]
    elif kind == "over":
        lines += [[item["name"], item["label"]] for item in answer["over"]]
    return lines


def record_case(case: dict) -> dict:
    """A case as the record holds it: its name and kind, what names its branch (a route and status, an action, a format, a
    detail's code and values, a report's ids), and its English lines (a report's: none, the page words its ids)."""
    out: dict[str, Any] = {"name": case["name"], "kind": case["kind"]}
    if case["kind"] == "http":
        out.update(route=case["route"], status=case["status"], type=case["type"])
    elif case["kind"] in ("setup-status", "setup", "uninstall"):
        out["action"] = case["action"]
    elif case["kind"] == "export":
        out["fmt"] = case["fmt"]
    elif case["kind"] == "detail":
        out.update(status=case["answer"]["status"], detail=case["answer"]["detail"])
    elif case["kind"] == "report":
        key = {"by_folder": "folder", "by_project": "project", "effort": "effort", "comparisons": "key"}[case["part"]]
        out.update(report=case["report"], part=case["part"], ids=[row[key] for row in case["answer"]])
        return out
    out["english"] = english(case)
    return out


ABOUT = ("Python's own English that the dashboard and the uninstaller show, before #102 gave it codes and the catalog's words: "
         "every branch of agent/setup.py's status, install and remove (the guard card's and the uninstaller's), every error the "
         "local API answers, the export's errors and its save dialog's labels, each status detail, the supporters list's "
         "failures, the themes' names and taglines, the report ids and the guard's over labels. tests/python_words.py --record "
         "on the code at ff2fa46 (a copy of it), on fakes. Each case: its name and kind, what names its branch, and its English "
         "as [field, text] lines (a report: its ids, which the page words). Never re-recorded.")


def format_record(cases: list[dict]) -> str:
    """The record as JSON, one case a line, so a change reads as a diff of the lines it touches."""
    lines = [json.dumps(record_case(case), ensure_ascii=False) for case in cases]
    return ('{\n "_about": ' + json.dumps([ABOUT], ensure_ascii=False) + ',\n "cases": [\n  '
            + ",\n  ".join(lines) + "\n ]\n}\n")


def main(argv: list[str]) -> int:
    if argv not in (["--answers"], ["--english"], ["--record"]):
        raise SystemExit("usage: python tests/net_guard.py -m tests.python_words --answers | --english | --record")
    if argv == ["--record"] and RECORD.exists():
        raise SystemExit(f"{RECORD} exists: the record is made once, from the code before the change")
    logging.getLogger("usage_monitor").addHandler(logging.NullHandler())    # the cases log failures on purpose
    if argv == ["--answers"]:
        said = json.dumps(answers_file(), ensure_ascii=False)
    elif argv == ["--english"]:
        said = json.dumps([record_case(case) for case in answers()], ensure_ascii=False, indent=1)
    else:
        RECORD.write_bytes(format_record(answers()).encode("utf-8"))
        said = f"recorded {RECORD}"
    sys.stdout.buffer.write((said + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

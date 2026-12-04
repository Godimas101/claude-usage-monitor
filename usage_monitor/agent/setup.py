"""One-click setup for the usage guard (#27): the Claude Code hooks and the MCP tool, written for the user.

Setup does what docs/AGENT_HOOK.md asks the user to do by hand. It adds five hooks to Claude Code's user settings
(SessionStart, UserPromptSubmit, PostToolUse and SubagentStart, each starting this exe with ``--hook``, and Stop, which
starts it with ``--watch`` in the background) and registers the ``claude-usage`` MCP tool. It works only in the installed app: from source there is no exe to point the hooks at, and a
python.exe or a dev path never goes into a user's settings. ``--gate`` stays opt-in and manual: this module neither adds
nor removes it, and leaves a user's own ``--gate`` entry alone.

The settings file is edited the careful way. It is read first and refused when it is not a JSON object; an existing file
is copied to ``settings.json.usage-monitor-backup-<stamp>`` beside it before any change; only the handlers whose command is this
exe are touched (every other key and hook is kept); nothing is written when nothing changes, so running install twice
changes nothing; and the write goes through a temporary file and ``os.replace``. The MCP tool goes through the
``claude`` command, run with an argument list (never a shell), a timeout and no console window.

Pure functions (``hook_states``, ``merge_install``, ``merge_remove``, ``parse_mcp_get`` and the rest) do the thinking.
``Context`` holds everything that touches the machine (the exe, the environment, the home folder, ``which``, the runner
of ``claude`` and the clock), so a test hands in fakes and never reads a real ``~/.claude`` or runs a real ``claude``.

The monitor otherwise never runs ``claude``. This module does it only for the Settings page and the uninstaller:
``claude --version`` and ``claude mcp get`` (both read-only) to show the status, and ``claude mcp add`` / ``remove`` when
the user clicks Install or Remove, or uninstalls. Neither the credentials file nor any token is read, printed or logged,
and output of ``claude`` reaches a result only as a short, cleaned phrase.
"""
from __future__ import annotations

import contextlib
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from usage_monitor.agent.cli import WATCH_TIMEOUT_S
from usage_monitor.log import get_logger

log = get_logger(__name__)

# The first Claude Code whose asyncRewake hook (the Stop watch) reports a missing program once, instead of waking Claude
# over and over (2.1.287). It also sends the Stop hook its background work (2.1.145) and reads "args" in a hook (2.1.139).
MIN_CLAUDE = (2, 1, 287)
MIN_CLAUDE_TEXT = "2.1.287"
MCP_NAME = "claude-usage"
MANUAL_DOC = "docs/AGENT_HOOK.md"  # the setup to do by hand, when this one is unavailable
SETTINGS_NAME = "settings.json"
BACKUP_INFIX = ".usage-monitor-backup-"      # settings.json.usage-monitor-backup-<YYYYMMDD-HHMMSS>
# Copies from before v2.3 have the app's initials as their prefix, built here rather than written out. They count toward
# KEEP_BACKUPS too, so they age out. Only that prefix: a user's own settings.json.old-backup-<stamp> is not ours.
_LEGACY_PREFIX = "".join(word[0] for word in "claude usage monitor".split())
_BACKUP_NAME = r"\.(?:usage-monitor|" + re.escape(_LEGACY_PREFIX) + r")-backup-\d{8}-\d{6}(?:-\d+)?"
CLAUDE_COMMAND = "claude"


class Note(str):
    """A line of a setup result: its English text, which the card shows and the tests compare, with a ``code`` and the
    ``values`` the catalog's ``setup.<code>`` is filled with (#102; a value that is a Note is a line inside the line). Code
    acts on the code (main.py's uninstaller), never on the words (#90). ``base`` is a problem's text without the card's
    advice (_problem)."""

    code: str
    values: dict
    base: "str | None" = None

    def __new__(cls, text: str, code: str = "", values: Mapping[str, Any] | None = None) -> "Note":
        note = super().__new__(cls, text)
        note.code, note.values = code, dict(values or {})
        return note

    def __add__(self, other: str) -> "Note":
        """The line with more text after it keeps its code; its values describe the text it had, so they go."""
        return Note(str.__add__(self, other), self.code)


def _problem(base: str, code: str, advice: str = "") -> Note:
    """A problem the card shows: ``base``, then ``advice`` (to try again), which the uninstaller leaves out. Its values
    are the base's (the card's sentence holds both, so it has a code of its own)."""
    note = Note(f"{base} {advice}" if advice else base, code, getattr(base, "values", None))
    note.base = base
    return note


_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _fill(text: str, values: Mapping[str, Any]) -> str:
    """i18n.fill's rule (this module loads no catalog: the agent modes import it, #90)."""
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)


def _fits(line: Any, english: Mapping[str, Any]) -> bool:
    """Whether en.json's ``setup.<code>``, filled with the line's values (a nested Note by its text), is the line's own
    English. Only then may the code stand for the words: a line built by adding text to another (Note.__add__) is not."""
    template = english.get("setup." + line.code) if isinstance(line, Note) and line.code else None
    return isinstance(template, str) and _fill(template, line.values) == str(line)


def note_json(line: Any, english: Mapping[str, Any]) -> Any:
    """A line as the page gets it (#102): ``{"text", "code", "values"}`` (a nested Note the same way) when its code stands
    for its words (_fits), else its English as plain text. ``english`` is en.json."""
    if not _fits(line, english):
        return str(line)
    values = {name: note_json(value, english) if isinstance(value, Note) else value for name, value in line.values.items()}
    return {"text": str(line), "code": line.code, "values": values}


def worded(line: Any, own: Mapping[str, Any], english: Mapping[str, Any]) -> str:
    """A line in a language: its catalog's ``setup.<code>`` (``own``, else en.json's) filled with its values, nested lines
    worded first, when its code stands for its words (_fits); else its English, as it is. For the uninstaller's report."""
    if not _fits(line, english):
        return str(line)
    template = own.get("setup." + line.code)
    values = {name: worded(value, own, english) if isinstance(value, Note) else value for name, value in line.values.items()}
    return _fill(template if isinstance(template, str) else english["setup." + line.code], values)


CLAUDE_TIMEOUT_S = 20.0
CONFIG_ENV = "CLAUDE_CONFIG_DIR"   # Claude Code's own override of its config folder
GATE_FLAG = "--gate"
WATCH_FLAG = "--watch"
# The values of the lines' names (#102): the catalog holds them as placeholders, never inline.
PRODUCT = "Claude Code"
EDITOR = "VS Code"
SHELL = "cmd.exe"                  # what Windows runs an npm .cmd shim through
INSTALL_BUTTON = "Install"         # the card's button (settings.guard.setup.install on the page)
VSCODE_WARNING = Note("This card checks only the claude command. Claude Code in VS Code has its own version: "
                      f"in VS Code, check under Extensions that it is {MIN_CLAUDE_TEXT} or newer.",   # #38: not a check
                      "vscode_warning", {"program": "claude", "product": PRODUCT, "editor": EDITOR, "min": MIN_CLAUDE_TEXT})
NOT_INSTALLED_REASON = Note("One-click setup works in the installed app. This copy runs from source.", "not_installed")
NO_CLAUDE_REASON = Note("Claude Code was not found on this PC: there is no claude command on the PATH. The copy inside "
                        "the VS Code extension is not on it; install Claude Code itself (see the README).", "no_claude",
                        {"product": PRODUCT, "program": "claude", "editor": EDITOR})
NO_CLAUDE_LEFT = Note(f"Claude Code was not found, so the {MCP_NAME} MCP tool was left alone.", "no_claude_left")
HOOK_DOCS_URL = "https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md"
# After an uninstall there is no Remove to press again, so what could not be done is done by hand.
BY_HAND_IF_THERE = f"If this app's hooks are in it, delete them by hand: {HOOK_DOCS_URL} says how."
BY_HAND = f"Delete them by hand: {HOOK_DOCS_URL} says how."
GATE_LEFT = Note("A --gate hook of this app stays in Claude Code's settings. It was added by hand, so delete it by hand.",
                 "gate_left", {"flag": "--gate", "product": PRODUCT})
KEEP_BACKUPS = 5                   # the newest backups of the settings file kept beside it; older ones go
_STAMP_UNKNOWN = ("unknown",)      # a settings file whose size and time cannot be read

# What setup writes: (event, matcher, args, timeout in seconds, more fields of the hook). The Stop hook watches, for up to
# a day, while the conversation waits for its background work (#41). Claude Code must run it in the background, or every
# turn's end waits for it: asyncRewake does, and wakes Claude when it exits with 2; async too, for a Claude Code that
# does not know asyncRewake, which then never wakes but never waits either.
HOOKS = (
    ("SessionStart", None, ("--hook", "--always"), 30, {}),
    ("UserPromptSubmit", None, ("--hook",), 10, {}),
    ("PostToolUse", "*", ("--hook",), 10, {}),
    ("SubagentStart", None, ("--hook",), 10, {}),
    ("Stop", None, (WATCH_FLAG,), WATCH_TIMEOUT_S, {"async": True, "asyncRewake": True}),
)
EVENTS = tuple(item[0] for item in HOOKS)

_CMD_UNSAFE = frozenset('%^&|<>"')  # what cmd.exe reads inside an argument, when claude is an npm .cmd shim
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_TOKENISH = re.compile(r"sk-[A-Za-z0-9_-]{8,}|\bBearer\s+\S+|\b[A-Za-z0-9_-]{32,}\b", re.IGNORECASE)
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_LOCK = threading.Lock()           # one install or remove at a time: both rewrite the same file


class Ran(NamedTuple):
    """What a run of ``claude`` came to. ``returncode`` is None when it did not start or did not finish in time."""

    returncode: int | None
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Context:
    """Everything that touches the machine, so a test hands in fakes."""

    frozen: bool                          # the installed build: only then is sys.executable this app's exe
    executable: str                       # sys.executable
    env: Mapping[str, str]
    home: Path
    which: Callable[[str], str | None]    # shutil.which
    run: Callable[[Sequence[str]], Ran]   # runs an argument list; run_claude
    now: Callable[[], datetime]           # names the backup
    on_path: Callable[[str], str | None] = lambda name: name   # on_a_path: None when no PATH has the command


def default_context() -> Context:
    return Context(frozen=bool(getattr(sys, "frozen", False)), executable=sys.executable, env=os.environ,
                   home=Path.home(), which=find_command, run=run_claude, now=datetime.now, on_path=on_a_path)


def find_command(name: str) -> str | None:
    """on_a_path, and last the folder of Anthropic's Windows installer. That installer does not add its folder to the PATH,
    so the sign-in help starts Claude Code by its full path (#42), and a claude installed that way is on no PATH (#43)."""
    found = on_a_path(name)
    if found or sys.platform != "win32":
        return found
    return shutil.which(name, path=str(_installer_folder()))


def on_a_path(name: str) -> str | None:
    """shutil.which, and when that finds nothing, again on the PATH that Windows holds now. A process keeps the PATH it
    started with, so a folder added to the PATH while the monitor runs is not on the monitor's own."""
    found = shutil.which(name)
    if found or sys.platform != "win32":
        return found
    fresh = _registry_path()
    return shutil.which(name, path=fresh) if fresh else None


def _installer_folder() -> Path:
    """%USERPROFILE%/.local/bin, where Anthropic's Windows installer puts claude.exe."""
    return Path(os.environ.get("USERPROFILE") or Path.home()) / ".local" / "bin"


def _registry_path() -> str | None:
    """The machine PATH and then the user PATH, as new processes get them, with %VARIABLES% expanded."""
    import winreg

    parts = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as handle:
                value, _kind = winreg.QueryValueEx(handle, "Path")
        except OSError:
            continue
        if isinstance(value, str) and value.strip():
            parts.append(os.path.expandvars(value))
    return os.pathsep.join(parts) or None


def run_claude(argv: Sequence[str]) -> Ran:
    """Run ``argv`` as an argument list (never through a shell) with a timeout, no console window and captured output.

    At the timeout the whole process tree goes: an npm ``claude.cmd`` runs node.exe under cmd.exe, and node holds the
    output pipes, so ending cmd.exe alone would leave this waiting for node."""
    try:
        process = subprocess.Popen(
            list(argv), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True,
            encoding="utf-8", errors="replace", shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, ValueError) as exc:  # not found, not allowed, a bad argument
        return Ran(None, "", type(exc).__name__)
    try:
        stdout, stderr = process.communicate(timeout=CLAUDE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        _end_tree(process)
        with contextlib.suppress(subprocess.TimeoutExpired, OSError, ValueError):
            process.communicate(timeout=5)
        return Ran(None, "", "timed out")
    return Ran(process.returncode, stdout or "", stderr or "")


def _end_tree(process: subprocess.Popen) -> None:
    if sys.platform == "win32":
        taskkill = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "taskkill.exe"
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run([str(taskkill), "/T", "/F", "/PID", str(process.pid)], capture_output=True, timeout=10,
                           check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with contextlib.suppress(OSError):
        process.kill()


# ── Pure helpers: paths, versions and the shape of what `claude` says ───────────────────

def settings_path(env: Mapping[str, str], home: Path) -> Path:
    """Claude Code's user settings file: $CLAUDE_CONFIG_DIR/settings.json when that is set, else
    %USERPROFILE%/.claude/settings.json (the folder rule of paths.claude_dir(), with the environment passed in)."""
    override = (env.get(CONFIG_ENV) or "").strip()
    if override:
        return Path(override).expanduser() / SETTINGS_NAME
    return Path(env.get("USERPROFILE") or home) / ".claude" / SETTINGS_NAME


def command_of(exe: str) -> str:
    """The exe as a hook's ``command``: the full path with forward slashes, which JSON needs and Windows accepts."""
    return exe.replace("\\", "/")


def _key(path: Any) -> str:
    """A path for comparing: case folded, slashes normalised, surrounding quotes and spaces dropped."""
    return str(path).strip().strip('"').replace("\\", "/").lower() if isinstance(path, str) else ""


def parse_version(text: str) -> tuple[int, int, int] | None:
    """The (major, minor, patch) in ``claude --version`` ("2.1.139 (Claude Code)"), or None."""
    found = _VERSION.search(text or "")
    return (int(found.group(1)), int(found.group(2)), int(found.group(3))) if found else None


def parse_mcp_get(text: str, returncode: int | None, exe: str) -> str:
    """What ``claude mcp get claude-usage`` says about the tool, for this exe: ``registered`` (starts this exe with
    --mcp), ``missing``, ``other`` (a claude-usage tool that starts something else) or ``unknown``."""
    text = _ANSI.sub("", text or "")
    if re.search(r"no mcp server found", text, re.IGNORECASE):
        return "missing"
    if returncode != 0:
        return "unknown"
    command = re.search(r"^[ \t]*Command:[ \t]*(.+?)[ \t]*$", text, re.MULTILINE)
    if command is None:
        # a tool that is not a program (a URL) is another tool; an answer in a shape we do not know is not an answer
        return "other" if re.search(r"^[ \t]*URL:", text, re.MULTILINE) else "unknown"
    args_line = re.search(r"^[ \t]*Args:[ \t]*(.*?)[ \t]*$", text, re.MULTILINE)
    target = _key(exe)
    if args_line is not None:
        same, args = _key(command.group(1)) == target, args_line.group(1).split()
    else:  # one line holding the program and its arguments
        line = _key(command.group(1))
        same, args = line == target or line.startswith(target + " "), line[len(target):].split()
    return "registered" if same and "--mcp" in args else "other"


def is_cmd_shim(claude: str) -> bool:
    """Whether the claude found is a batch file, which Windows starts through cmd.exe (an npm install does this)."""
    return Path(claude).suffix.lower() in (".cmd", ".bat")


def risky_for_cmd(path: str) -> bool:
    """Whether ``path`` holds a character that cmd.exe would read as a command rather than as part of an argument."""
    return any(char in _CMD_UNSAFE for char in path)


def manual_mcp_command(exe: str, claude: str = CLAUDE_COMMAND) -> str:
    """The PowerShell line of docs/AGENT_HOOK.md for this exe, with ``claude`` as typed_claude gives it. The bare -- stays
    quoted: PowerShell swallows it when claude is an npm script."""
    quoted = "'" + exe.replace("'", "''") + "'"
    return f"{claude} mcp add --transport stdio --scope user {MCP_NAME} '--' {quoted} --mcp"


def typed_claude(ctx: Context, claude: str | None) -> str:
    """What a person types in PowerShell to start ``claude``: the name, or its full path when no PATH has it (#43)."""
    if claude is None or ctx.on_path(CLAUDE_COMMAND):
        return CLAUDE_COMMAND
    return "& '" + claude.replace("'", "''") + "'"


def _clean(text: str, limit: int = 160) -> str:
    """A short phrase from the output of a program, safe to show: one line, no escape codes, nothing token-like."""
    return _TOKENISH.sub("[hidden]", " ".join(_ANSI.sub("", text or "").split()))[:limit]


def _os_reason(exc: OSError) -> str:
    """What the operating system said, in its own words ("Access is denied"), else the kind of error."""
    return _clean(exc.strerror or "") or type(exc).__name__


def _ran_reason(ran: Ran) -> Note:
    """Why a run of claude came to nothing: it timed out, did not start, or its exit code and what it said (a short
    phrase of its output, as it said it)."""
    if ran.returncode is None:
        if ran.stderr == "timed out":
            return Note("it did not finish in time", "ran_timeout")
        return Note("it could not be started", "ran_not_started")
    detail = _clean(ran.stderr or ran.stdout)
    if detail:
        return Note(f"exit code {ran.returncode}: {detail}", "ran_exit_said", {"code": ran.returncode, "said": detail})
    return Note(f"exit code {ran.returncode}", "ran_exit", {"code": ran.returncode})


# ── Pure helpers: the hooks in a settings document ──────────────────────────────────────

def _groups(doc: Mapping[str, Any], event: str) -> list:
    hooks = doc.get("hooks")
    groups = hooks.get(event) if isinstance(hooks, dict) else None
    return groups if isinstance(groups, list) else []


def _handlers(doc: Mapping[str, Any], event: str) -> Iterator[Any]:
    for group in _groups(doc, event):
        inner = group.get("hooks") if isinstance(group, dict) else None
        if isinstance(inner, list):
            yield from inner


def _is_ours(handler: Any, exe_key: str) -> bool:
    """A command hook that starts this app's exe with --hook or --watch. It is told by the exe's file name, not its
    folder: an app reinstalled elsewhere leaves hooks with the old path, which Install must replace and Remove must take
    out. A --gate entry is the user's own, and stays."""
    if not isinstance(handler, dict) or handler.get("type") != "command":
        return False
    program, args = _program_and_args(handler)
    return (bool(program) and _name(program) == _name(exe_key) and ("--hook" in args or WATCH_FLAG in args)
            and GATE_FLAG not in args)


def _program_and_args(handler: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The program a command hook starts (as a _key) and its arguments: from the exec form (``command`` and
    ``args``), or from one command line ("C:/x/app.exe" --hook) written by hand."""
    command, args = handler.get("command"), handler.get("args")
    if not isinstance(command, str):
        return "", []
    if isinstance(args, list):
        return _key(command), [str(arg) for arg in args]
    found = re.match(r'\s*"([^"]+)"\s*(.*)$', command) or re.match(r"\s*(\S+)\s*(.*)$", command)
    return (_key(found.group(1)), found.group(2).split()) if found else ("", [])


def _name(key: str) -> str:
    return key.rsplit("/", 1)[-1]


def wanted_group(event: str, exe: str) -> dict:
    """The entry setup writes for ``event``: a matcher group holding one command hook in the exec form."""
    for name, matcher, args, timeout, extra in HOOKS:
        if name == event:
            group: dict[str, Any] = {"matcher": matcher} if matcher else {}
            group["hooks"] = [{"type": "command", "command": command_of(exe), "args": list(args), "timeout": timeout,
                               **extra}]
            return group
    raise KeyError(event)


def hook_states(doc: Mapping[str, Any], exe: str) -> dict[str, str]:
    """Per event of setup: ``installed`` (a hook with this exe and exactly the args and the more fields setup writes),
    ``different`` (this app's hook with other args, without a field such as the Stop hook's asyncRewake, or with the
    path of an exe that moved) or ``missing``."""
    key = _key(exe)
    states = {}
    for event, _matcher, args, _timeout, extra in HOOKS:
        mine = [handler for handler in _handlers(doc, event) if _is_ours(handler, key)]
        if any(handler.get("args") == list(args) and _key(handler.get("command")) == key
               and all(handler.get(field) == value for field, value in extra.items()) for handler in mine):
            states[event] = "installed"
        else:
            states[event] = "different" if mine else "missing"
    return states


def hooks_summary(states: Mapping[str, str]) -> dict[str, Any]:
    installed = sum(1 for state in states.values() if state == "installed")
    if installed == len(states):
        state = "installed"
    else:
        state = "missing" if all(value == "missing" for value in states.values()) else "partial"
    return {"state": state, "installed": installed, "total": len(states)}


def hooks_problem(doc: Mapping[str, Any]) -> Note | None:
    """Why setup must not edit the hooks of ``doc`` (a shape it would have to guess at), or None."""
    hooks = doc.get("hooks")
    if hooks is None:
        return None
    if not isinstance(hooks, dict):
        return Note('The "hooks" setting in the Claude Code settings file is not an object, so setup left it alone.',
                    "hooks_not_object", {"setting": "hooks", "product": PRODUCT})
    for event in EVENTS:
        if event in hooks and not isinstance(hooks[event], list):
            return Note(f'The "{event}" hooks in the Claude Code settings file are not a list, so setup left them alone.',
                        "event_not_list", {"event": event, "product": PRODUCT})
    return None


def _merge_event(groups: list, wanted: dict, exe_key: str) -> list:
    """``groups`` with this exe's hooks replaced by ``wanted``. A group that held only this exe's hook becomes
    ``wanted`` where it stands; a group shared with someone else's hook keeps that hook; any further copy goes."""
    merged: list = []
    placed = False
    for group in groups:
        inner = group.get("hooks") if isinstance(group, dict) else None
        if not isinstance(inner, list) or not any(_is_ours(handler, exe_key) for handler in inner):
            merged.append(group)
            continue
        rest = [handler for handler in inner if not _is_ours(handler, exe_key)]
        if rest:
            merged.append({**group, "hooks": rest})
        elif not placed:
            merged.append(wanted)
            placed = True
    if not placed:
        merged.append(wanted)
    return merged


def merge_install(doc: Mapping[str, Any], exe: str) -> tuple[dict, list[str]]:
    """``doc`` with the hooks of this exe in place, and the events that changed. ``doc`` is not modified.
    Every other key and every other hook is kept as it is. The caller has checked hooks_problem(): the shapes it
    names are the ones this would have to guess at."""
    key = _key(exe)
    new = copy.deepcopy(dict(doc))
    hooks = new.get("hooks")
    if not isinstance(hooks, dict):
        hooks = {}
    changed = []
    for event in EVENTS:
        groups = hooks.get(event, [])
        merged = _merge_event(groups, wanted_group(event, exe), key)
        if merged != groups:
            hooks[event] = merged
            changed.append(event)
    if changed:
        new["hooks"] = hooks
    return new, changed


def _another_copy(handler: Any, exe_key: str) -> bool:
    """Whether a hook starts a copy of this app that is not this one and is still on this PC. A bare name says nothing
    about where, and would be looked up in the current folder: the uninstaller's is this copy's."""
    program = _program_and_args(handler)[0]
    return program != exe_key and Path(program).is_absolute() and Path(program).is_file()


def _gate_left(doc: Mapping[str, Any], exe: str) -> bool:
    """Whether a --gate hook of this exe stays in ``doc``."""
    key = _key(exe)
    hooks = doc.get("hooks")
    for event in hooks if isinstance(hooks, dict) else ():
        for handler in _handlers(doc, event):
            program, args = _program_and_args(handler) if isinstance(handler, dict) else ("", [])
            if program == key and GATE_FLAG in args:
                return True
    return False


def merge_remove(doc: Mapping[str, Any], exe: str, *, only_here: bool = False) -> tuple[dict, list[str]]:
    """``doc`` without the hooks of this exe in the events of setup, and the events that lost one. An event
    list, or the ``hooks`` object, that this leaves empty goes too. A ``--gate`` entry and everything else stays.
    ``only_here``: the hooks of another copy that is still on this PC stay too."""
    key = _key(exe)

    def goes(handler: Any) -> bool:
        return _is_ours(handler, key) and not (only_here and _another_copy(handler, key))

    new = copy.deepcopy(dict(doc))
    hooks = new.get("hooks")
    if not isinstance(hooks, dict):
        return new, []
    removed = []
    for event in EVENTS:
        groups = hooks.get(event)
        if not isinstance(groups, list):
            continue
        kept: list = []
        touched = False
        for group in groups:
            inner = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(inner, list) or not any(goes(handler) for handler in inner):
                kept.append(group)
                continue
            touched = True
            rest = [handler for handler in inner if not goes(handler)]
            if rest:
                kept.append({**group, "hooks": rest})
        if touched:
            removed.append(event)
            if kept:
                hooks[event] = kept
            else:
                del hooks[event]
    if removed and not hooks:
        del new["hooks"]
    return new, removed


# ── The settings file ───────────────────────────────────────────────────────────────────

def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not allowed in JSON")


def read_settings(path: Path) -> tuple[dict | None, Note | None]:
    """(document, problem). The settings as a dict ({} when there is no file, or an empty one, which Claude Code also
    reads as no settings), or None and why setup must leave the file alone: it cannot be read, is not valid JSON or is
    not an object."""
    try:
        text = path.read_text(encoding="utf-8-sig")   # a byte order mark from an editor is not part of the JSON
    except FileNotFoundError:
        return {}, None
    except UnicodeDecodeError:
        return None, Note("The Claude Code settings file is not UTF-8 text, so setup left it alone.", "not_utf8",
                          {"product": PRODUCT})
    except OSError as exc:
        reason = _os_reason(exc)
        return None, Note(f"The Claude Code settings file could not be read ({reason}), so setup left it alone.",
                          "unreadable", {"product": PRODUCT, "reason": reason})
    if not text.strip():
        return {}, None
    try:
        doc = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None, _problem(Note("The Claude Code settings file is not valid JSON, so setup left it alone.",
                                   "invalid_json_base", {"product": PRODUCT}),
                              "invalid_json", "Fix it or move it aside, then try again.")
    if not isinstance(doc, dict):
        return None, Note("The Claude Code settings file does not hold a JSON object, so setup left it alone.",
                          "not_object", {"product": PRODUCT})
    return doc, None


def backup_settings(path: Path, now: datetime) -> Path:
    """Copy the settings file to settings.json.usage-monitor-backup-<YYYYMMDD-HHMMSS> beside it (numbered when that name is
    taken), and drop all but the newest KEEP_BACKUPS of those copies. Returns the copy."""
    stamp = now.strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}{BACKUP_INFIX}{stamp}")
    number = 1
    while target.exists():
        number += 1
        target = path.with_name(f"{path.name}{BACKUP_INFIX}{stamp}-{number}")
    shutil.copyfile(path, target)
    _prune_backups(path, keep=target)
    return target


def _prune_backups(path: Path, *, keep: Path) -> None:
    def age(copy: Path) -> float:
        try:
            return copy.stat().st_mtime
        except OSError:
            return 0.0

    pattern = re.compile(re.escape(path.name) + _BACKUP_NAME)
    copies = sorted((item for item in path.parent.iterdir() if item != keep and pattern.fullmatch(item.name)),
                    key=age, reverse=True)
    for old in copies[KEEP_BACKUPS - 1:]:
        with contextlib.suppress(OSError):
            old.unlink()


def settings_text(doc: Mapping[str, Any]) -> str:
    """``doc`` as setup writes it: JSON with a 2-space indent and a trailing newline. Raises ValueError for what cannot
    be written back as strict JSON in UTF-8, so setup refuses before it touches the file: a number too large for JSON
    (1e999 reads as infinity) or half of a broken character (a lone surrogate)."""
    text = json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    text.encode("utf-8")
    return text


def _stamp(path: Path) -> tuple:
    """The settings file's change time and size, to tell whether something wrote it while setup was working."""
    try:
        info = path.stat()
    except FileNotFoundError:
        return ()
    except OSError:
        return _STAMP_UNKNOWN
    return (info.st_mtime_ns, info.st_size)


def write_settings(path: Path, doc: Mapping[str, Any]) -> None:
    """Write ``doc`` as settings_text() lays it out, through a temp file in the same folder and os.replace, so a
    failure leaves the old file as it was. A settings file that is a link (a dotfiles folder) stays one: the file it
    points at is the one replaced."""
    if path.is_symlink():
        path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = settings_text(doc)
    handle, temp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise


# ── Talking to claude ───────────────────────────────────────────────────────────────────

def claude_version(ctx: Context, claude: str) -> tuple[int, int, int] | None:
    ran = ctx.run([claude, "--version"])
    return parse_version(ran.stdout) if ran.returncode == 0 else None


def _mcp_state(ctx: Context, claude: str, exe: str) -> str:
    return _mcp_get(ctx, claude, exe)[0]


def _mcp_get(ctx: Context, claude: str, exe: str) -> tuple[str, str]:
    """(state, what the tool starts): parse_mcp_get's state, and for a tool that starts a program, that program and its
    arguments as a short phrase ("" when it says none)."""
    ran = ctx.run([claude, "mcp", "get", MCP_NAME])
    text = _ANSI.sub("", f"{ran.stdout}\n{ran.stderr}")
    command = re.search(r"^[ \t]*Command:[ \t]*(.+?)[ \t]*$", text, re.MULTILINE)
    args = re.search(r"^[ \t]*Args:[ \t]*(.*?)[ \t]*$", text, re.MULTILINE)
    starts = _clean(" ".join(part.group(1) for part in (command, args) if part)) if command else ""
    return parse_mcp_get(text, ran.returncode, exe), starts


def _availability(ctx: Context) -> tuple[str | None, str | None, str | None]:
    """(exe, claude, reason): this app's exe (None from source), the claude command (None when not found) and why
    setup is off (None when it is on)."""
    if not ctx.frozen:
        return None, None, NOT_INSTALLED_REASON
    claude = ctx.which(CLAUDE_COMMAND)
    return ctx.executable, claude, None if claude else NO_CLAUDE_REASON


def _version_text(version: tuple[int, int, int]) -> str:
    return ".".join(str(part) for part in version)


# ── The public three: status, install, remove ───────────────────────────────────────────

def unavailable_status(reason: str) -> dict:
    """The status of a setup that cannot run here, in the shape status() answers."""
    return {"available": False, "can_remove": False, "reason": reason, "manual": MANUAL_DOC, "exe": None,
            "settings_path": None, "errors": [],
            "hooks": {"state": "unknown", "installed": 0, "total": len(HOOKS), "events": {}},
            "mcp": {"state": "unknown"},
            "claude": {"found": False, "path": None, "version": None, "min_version": MIN_CLAUDE_TEXT, "supported": None}}


def refused(action: str, reason: str) -> dict:
    """The result of an install or a remove that did not run, in the shape those answer."""
    return _finish({**_new_result(action), "errors": [reason]})


def status(ctx: Context | None = None) -> dict:
    """Where setup stands. Reads the settings file and runs ``claude --version`` and ``claude mcp get`` (both read-only).

        available     setup can run here; ``reason`` says why not when it cannot, ``manual`` where to do it by hand
        can_remove    Remove can run: it needs the installed app, not Claude Code (a file it cannot edit is a refusal)
        hooks         ``state`` installed | partial | missing | unknown, ``installed`` of ``total``, and ``events``:
                      the state of each, installed | different | missing
        mcp           ``state`` registered | missing | other | unknown
        claude        found, path, version ("2.1.160" or None), min_version, ``supported`` (None when unknown) and
                      ``command``, what a person types to start it
        errors        why the settings file cannot be edited, when it cannot
    """
    ctx = ctx or default_context()
    exe, claude, reason = _availability(ctx)
    out = unavailable_status(reason or "")
    out.update(available=reason is None, reason=reason, exe=command_of(exe) if exe else None)
    if exe is None:
        return out
    out["can_remove"] = True
    path = settings_path(ctx.env, ctx.home)
    out["settings_path"] = str(path)
    doc, problem = read_settings(path)
    problem = problem or (hooks_problem(doc) if doc is not None else None)
    if problem:
        out["errors"].append(problem)
    elif doc is not None:
        states = hook_states(doc, exe)
        out["hooks"] = {**hooks_summary(states), "events": states}
    if claude is not None:
        version = claude_version(ctx, claude)
        out["claude"] = {"found": True, "path": claude, "version": _version_text(version) if version else None,
                         "min_version": MIN_CLAUDE_TEXT, "supported": None if version is None else version >= MIN_CLAUDE,
                         "command": typed_claude(ctx, claude)}
        out["mcp"] = {"state": _mcp_state(ctx, claude, exe)}
    return out


def _new_result(action: str) -> dict:
    return {"ok": True, "action": action, "changed": [], "unchanged": [], "backup": None, "warnings": [],
            "errors": [], "manual": None, "settings_path": None}


def _finish(result: dict) -> dict:
    result["ok"] = not result["errors"]
    return result


def install(ctx: Context | None = None) -> dict:
    """Put the hooks into Claude Code's settings and register the MCP tool.

    Returns ``{ok, action, changed, unchanged, backup, warnings, errors, manual, settings_path}``: what was done and what
    was already in place, the backup file made (None when nothing was written), notes, what went wrong in plain words,
    and the command to run by hand when the MCP tool could not be registered. It refuses, writing nothing, when setup is
    unavailable, the settings file is not a JSON object or Claude Code is older than 2.1.287. A failure of the MCP step
    leaves the hooks written and says so in ``errors``.
    """
    ctx = ctx or default_context()
    with _LOCK:
        return _install(ctx)


def _install(ctx: Context) -> dict:
    result = _new_result("install")
    exe, claude, reason = _availability(ctx)
    if reason or exe is None or claude is None:
        result["errors"].append(reason or NOT_INSTALLED_REASON)
        return _finish(result)
    path = settings_path(ctx.env, ctx.home)
    result["settings_path"] = str(path)
    version = claude_version(ctx, claude)
    if version is None:
        check = f"{typed_claude(ctx, claude)} --version"
        result["errors"].append(Note("Could not tell which version of Claude Code is installed, so setup changed nothing. "
                                     f"Hooks need {MIN_CLAUDE_TEXT} or newer; check with: {check}",
                                     "version_unknown", {"product": PRODUCT, "min": MIN_CLAUDE_TEXT, "command": check}))
    elif version < MIN_CLAUDE:
        found, update = _version_text(version), f"{typed_claude(ctx, claude)} update"
        result["errors"].append(Note(f"Claude Code {found} (the claude at {claude}) is older than "
                                     f"{MIN_CLAUDE_TEXT}, which hooks need, so setup changed nothing. Update it with: {update}",
                                     "too_old", {"product": PRODUCT, "version": found, "program": "claude", "path": claude,
                                                 "min": MIN_CLAUDE_TEXT, "command": update}))
    stamp = _stamp(path)
    doc, problem = read_settings(path)
    problem = problem or (hooks_problem(doc) if doc is not None else None)
    if problem:
        result["errors"].append(problem)
    if doc is None or result["errors"]:
        return _finish(result)

    states = hook_states(doc, exe)
    merged, changed = merge_install(doc, exe)
    if changed:
        problem = _write_problem(path, stamp, merged)
        if problem:
            result["errors"].append(Note(f"{problem} The hooks were not added.", "not_added", {"problem": problem}))
            return _finish(result)
        try:
            if path.exists():
                result["backup"] = str(backup_settings(path, ctx.now()))
            write_settings(path, merged)
        except OSError as exc:
            reason = _os_reason(exc)
            result["errors"].append(Note(f"Could not write the Claude Code settings file ({reason}), "
                                         "so the hooks were not added.", "write_failed_add",
                                         {"product": PRODUCT, "reason": reason}))
            return _finish(result)
        result["changed"] += [Note(f"Added the {event} hook.", "hook_added", {"event": event}) if states[event] == "missing"
                              else Note(f"Updated the {event} hook.", "hook_updated", {"event": event})
                              for event in changed]
        log.info("setup: hooks written (%s)", ", ".join(changed))
    else:
        result["unchanged"].append(Note("The hooks were already in place.", "hooks_in_place"))
    _install_mcp(ctx, claude, exe, result)
    result["warnings"].append(VSCODE_WARNING)
    return _finish(result)


def _write_problem(path: Path, stamp: tuple, doc: Mapping[str, Any]) -> Note | None:
    """Why the new settings must not be written, or None: something else wrote the file since setup read it (Claude
    Code saves it too), or the document cannot be written back as strict JSON."""
    if _stamp(path) != stamp or stamp == _STAMP_UNKNOWN:
        return _problem(Note("The Claude Code settings file changed while setup was working, so setup left it alone.",
                             "settings_changed_base", {"product": PRODUCT}),
                        "settings_changed", "Try again.")
    try:
        settings_text(doc)
    except ValueError:
        return Note("The Claude Code settings file holds a value that cannot be written back as it is (a number too large "
                    "for JSON, or a broken character), so setup left it alone.", "unwritable_value", {"product": PRODUCT})
    return None


def _install_mcp(ctx: Context, claude: str, exe: str, result: dict) -> None:
    state, starts = _mcp_get(ctx, claude, exe)
    if state == "registered":
        result["unchanged"].append(Note(f"The {MCP_NAME} MCP tool was already registered.", "mcp_already", {"tool": MCP_NAME}))
        return
    if is_cmd_shim(claude) and risky_for_cmd(exe):
        result["warnings"].append(Note("The MCP tool was not registered: claude here is an npm script that Windows runs "
                                       "through cmd.exe, and this app's path has characters cmd.exe would misread. "
                                       "Register it by hand with the command below.", "mcp_cmd_shim",
                                       {"program": "claude", "shell": SHELL}))
        result["manual"] = manual_mcp_command(exe, typed_claude(ctx, claude))
        return
    remove_it = f"{typed_claude(ctx, claude)} mcp remove {MCP_NAME} -s user"
    if state == "other":
        ran = ctx.run([claude, "mcp", "remove", MCP_NAME, "-s", "user"])
        if ran.returncode != 0:
            reason = _ran_reason(ran)
            result["errors"].append(Note(f"A {MCP_NAME} MCP tool that starts another program is registered and could not be "
                                         f"removed ({reason}). Remove it with: {remove_it}", "mcp_other_stuck",
                                         {"tool": MCP_NAME, "reason": reason, "command": remove_it}))
            result["manual"] = manual_mcp_command(exe, typed_claude(ctx, claude))
            return
        result["changed"].append(Note(f"Removed a {MCP_NAME} MCP tool that started another program ({starts}).",
                                      "removed_other_starts", {"tool": MCP_NAME, "starts": starts}) if starts
                                 else Note(f"Removed a {MCP_NAME} MCP tool that started another program.", "removed_other",
                                           {"tool": MCP_NAME}))
    ran = ctx.run([claude, "mcp", "add", "--transport", "stdio", "--scope", "user", MCP_NAME, "--", exe, "--mcp"])
    if ran.returncode != 0 and state == "unknown" and re.search(r"already exists", f"{ran.stdout}\n{ran.stderr}",
                                                                 re.IGNORECASE):
        result["warnings"].append(Note(f"A {MCP_NAME} MCP tool is already registered, but Claude Code did not say what it "
                                       f"starts, so it was left as it is. If it is not this app, remove it with: {remove_it}, "
                                       f"then press {INSTALL_BUTTON} again.", "mcp_exists_unknown",
                                       {"tool": MCP_NAME, "product": PRODUCT, "command": remove_it, "button": INSTALL_BUTTON}))
        return
    if ran.returncode != 0:
        reason = _ran_reason(ran)
        result["errors"].append(Note(f"Claude Code did not register the {MCP_NAME} MCP tool ({reason}). "
                                     "The hooks are in place; register the tool by hand with the command below.",
                                     "mcp_not_registered", {"product": PRODUCT, "tool": MCP_NAME, "reason": reason}))
        result["manual"] = manual_mcp_command(exe, typed_claude(ctx, claude))
        return
    result["changed"].append(Note(f"Registered the {MCP_NAME} MCP tool.", "mcp_registered", {"tool": MCP_NAME}))
    log.info("setup: MCP tool registered")


def remove(ctx: Context | None = None, *, only_here: bool = False) -> dict:
    """Take this app's hooks out of Claude Code's settings and unregister the MCP tool when it starts this exe.

    Same result shape as install(). Only the handlers whose command is this exe in the three events of setup go (a
    ``--gate`` entry stays), with the event lists or the ``hooks`` object that this leaves empty; the file is backed up
    first and written atomically. A tool registered for another program is left alone.

    ``only_here`` is the uninstaller's: this copy leaves the PC, so another copy's hooks stay, and a ``--gate`` hook that
    would start a program that is gone is mentioned.
    """
    ctx = ctx or default_context()
    with _LOCK:
        return _remove(ctx, only_here)


def _remove(ctx: Context, only_here: bool = False) -> dict:
    result = _new_result("remove")
    exe, claude, _reason = _availability(ctx)
    if exe is None:
        result["errors"].append(NOT_INSTALLED_REASON)
        return _finish(result)
    path = settings_path(ctx.env, ctx.home)
    result["settings_path"] = str(path)
    problem = _remove_hooks(ctx, path, exe, result, only_here)
    if problem is not None:
        result["errors"].append(problem)
        if not only_here:       # the card: nothing more until the file is put right and Remove is pressed again
            return _finish(result)
    _remove_mcp(ctx, claude, exe, result)     # the tool lives in another file: the uninstaller takes it out regardless
    return _finish(result)


def _remove_hooks(ctx: Context, path: Path, exe: str, result: dict, only_here: bool) -> Note | None:
    """Takes this app's hooks out of the settings file at ``path``. Returns why it could not, in the words for who asked:
    the card says to try again, and the uninstaller (``only_here``) to finish by hand, as nothing is left to press."""
    stamp = _stamp(path)
    doc, problem = read_settings(path)
    problem = problem or (hooks_problem(doc) if doc is not None else None)
    if problem or doc is None:
        problem = problem or NOT_INSTALLED_REASON
        return (Note(f"{_without_advice(problem)} {BY_HAND_IF_THERE}", "left_if_there",
                     {"problem": _without_advice(problem), "url": HOOK_DOCS_URL}) if only_here else problem)

    merged, removed = merge_remove(doc, exe, only_here=only_here)
    if removed:
        problem = _write_problem(path, stamp, merged)
        if problem:
            return (Note(f"{_without_advice(problem)} The hooks were not removed. {BY_HAND}", "not_removed_by_hand",
                         {"problem": _without_advice(problem), "url": HOOK_DOCS_URL}) if only_here
                    else Note(f"{problem} The hooks were not removed.", "not_removed", {"problem": problem}))
        try:
            result["backup"] = str(backup_settings(path, ctx.now()))
            write_settings(path, merged)
        except OSError as exc:
            reason = _os_reason(exc)
            problem = Note(f"Could not write the Claude Code settings file ({reason}), so the hooks were not removed.",
                           "write_failed_remove", {"product": PRODUCT, "reason": reason})
            return (Note(f"{problem} {BY_HAND}", "by_hand", {"problem": problem, "url": HOOK_DOCS_URL}) if only_here
                    else problem)
        result["changed"] += [Note(f"Removed the {event} hook.", "hook_removed", {"event": event}) for event in removed]
        log.info("setup: hooks removed (%s)", ", ".join(removed))
    else:
        result["unchanged"].append(Note("The settings file held no hooks of this app.", "no_hooks_here"))
    if only_here and _gate_left(merged, exe):
        result["warnings"].append(GATE_LEFT)
    return None


def _without_advice(problem: str) -> str:
    """``problem`` without the card's advice to try again, which the uninstaller has no button to act on."""
    return problem.base if isinstance(problem, Note) and problem.base is not None else problem


def _remove_mcp(ctx: Context, claude: str | None, exe: str, result: dict) -> None:
    command = f"{typed_claude(ctx, claude)} mcp remove {MCP_NAME} -s user"
    by_hand = f"Remove it by hand with: {command}"
    if claude is None:
        result["warnings"].append(Note(f"{NO_CLAUDE_LEFT} {by_hand}", NO_CLAUDE_LEFT.code,
                                       {"product": PRODUCT, "tool": MCP_NAME, "command": command}))
        return
    state = _mcp_state(ctx, claude, exe)
    if state == "registered":
        ran = ctx.run([claude, "mcp", "remove", MCP_NAME, "-s", "user"])
        if ran.returncode == 0:
            result["changed"].append(Note(f"Removed the {MCP_NAME} MCP tool.", "mcp_removed", {"tool": MCP_NAME}))
            log.info("setup: MCP tool removed")
        else:
            reason = _ran_reason(ran)
            result["errors"].append(Note(f"Claude Code did not remove the {MCP_NAME} MCP tool ({reason}). {by_hand}",
                                         "mcp_not_removed",
                                         {"product": PRODUCT, "tool": MCP_NAME, "reason": reason, "command": command}))
    elif state == "other":
        result["unchanged"].append(Note(f"A {MCP_NAME} MCP tool that starts another program was left alone.",
                                        "mcp_other_left", {"tool": MCP_NAME}))
    elif state == "missing":
        result["unchanged"].append(Note(f"No {MCP_NAME} MCP tool was registered.", "mcp_none", {"tool": MCP_NAME}))
    else:
        result["warnings"].append(Note(f"Could not tell whether the {MCP_NAME} MCP tool is registered, so it was left alone. "
                                       f"{by_hand}", "mcp_unknown_left", {"tool": MCP_NAME, "command": command}))

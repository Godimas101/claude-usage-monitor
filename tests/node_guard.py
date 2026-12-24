"""The run-time check that the plain run starts no node (#135; AGENTS.md, Tests).

The tests that run the dashboard's scripts under node are gated: they run only with USAGE_MONITOR_UI_TESTS=1, as CI's second
step runs tests/test_webui.py, tests/test_motion.py and tests/test_english_left.py. The gate checks read those files for a
test that reaches node without the mark, and node_binary() (test_webui.py, test_motion.py) and node() (test_english_left.py)
fail a test that calls them in the plain run, before node starts. Neither sees a test that names "node" itself, or finds it
as tests/english_left.py does (shutil.which). This module does: tests/conftest.py installs it for the whole plain run, beside
tests/console_guard.py, and from then on every start of node in the test process is refused before the process exists,
whoever makes it there: a test, a helper, a fixture or the code under test.

It is an audit hook (sys.addaudithook) on the events that start a program: subprocess.Popen (and so run, call, check_call,
check_output and asyncio's subprocesses), _winapi.CreateProcess, os.system, os.spawn*, os.exec* and os.startfile. A start
whose program is node (node or node.exe by its name, from any folder; the command a cmd /c or /k runs too) raises
AssertionError and is recorded in ``violations``, which conftest.py turns into a failure of the test that was running, since
the code under test may swallow the error, or of the run when no test was. subprocess.Popen's event is the one that reads a
command line: _winapi.CreateProcess's names only the program it was handed, if any (its command line comes garbled on
Python 3.14). An audit hook cannot be taken away, so uninstall() switches it off.

tests/english_left.py runs its scans in a Python of their own (--here), where no conftest runs. While this guard is on,
english_left.py starts that Python with ENV set, and that Python installs the guard itself, writing each refusal to its
stderr as it happens (ECHO and the line); english_left.py records those here too (record_child) and fails the scan. By
hand the guard is off, so english_left.py still runs node (--record, --here).

What it cannot see: a start of node in any other process, such as a Python child that does not install it, or a launcher
(npx, an npm .cmd shim) that starts node itself.
"""
from __future__ import annotations

import contextlib
import os
import re
import sys
import traceback
from collections.abc import Iterator
from typing import Any, TextIO

NODE_NAMES = ("node", "node.exe")
ENV = "USAGE_MONITOR_NODE_GUARD"        # "1": tests/english_left.py's own Python installs this guard (english_left._pinned)
ECHO = "NODE_GUARD refused: "           # what that Python writes to its stderr before each refusal, as it happens

# One line per refused start, in order: "test_x.py:12: 'node --version', a start of node in the plain run".
violations: list[str] = []

_on = False                     # refusing (installed)
_hooked = False                 # the audit hook is added (once for the process: it cannot be removed)
_echo: TextIO | None = None     # where install(echo=...) also writes each refusal


def _text(value: Any) -> str:
    return os.fsdecode(value) if isinstance(value, (bytes, os.PathLike)) else str(value)


def _first_word(line: str) -> tuple[str, str]:
    """A command line's first word, as Windows reads it (in double quotes, or up to the first space or tab), and the rest."""
    line = line.lstrip()
    if line.startswith('"'):
        end = line.find('"', 1)
        return (line[1:end], line[end + 1:]) if end > 0 else (line[1:], "")
    found = re.match(r"(\S*)\s*(.*)", line, re.S)
    return (found.group(1), found.group(2)) if found else ("", "")


def _name(path: str) -> str:
    return re.split(r"[\\/]", path.strip())[-1].lower()


def programs(executable: Any, command: Any) -> list[str]:
    """The names of the programs a start runs, in lower case: its executable's, its command's first word's (a command line,
    or a list's first item) and, when that is cmd, the first word of the command it runs (cmd /c or /k)."""
    names = [_name(_text(executable))] if executable is not None else []
    if isinstance(command, (list, tuple)):
        line = _text(command[0]) if command else ""
        rest = " ".join(_text(part) for part in command[1:])
        word = line
    elif command is not None:
        word, rest = _first_word(_text(command))
    else:
        return names
    names.append(_name(word))
    if _name(word) in ("cmd", "cmd.exe"):
        shell = re.match(r'\s*/[ck]\s+"?(.*)', rest, re.I | re.S)
        if shell:
            names.append(_name(_first_word(shell.group(1))[0]))
    return names


# event: (the place of its executable, of its command) in the event's arguments
_STARTS = {"subprocess.Popen": (0, 1), "_winapi.CreateProcess": (0, 1), "os.system": (None, 0), "os.spawn": (1, None),
           "os.exec": (0, None), "os.startfile": (0, None)}


def _where() -> str:
    """The first frame of the caller that is not the process machinery (subprocess, os, asyncio), the console guard's wrapper
    round Popen or this module."""
    for frame in reversed(traceback.extract_stack()[:-2]):
        name = frame.filename.replace("\\", "/")
        if not (name.endswith(("/subprocess.py", "/os.py", "/console_guard.py", "/node_guard.py")) or "/asyncio/" in name):
            return f"{name.rsplit('/tests/', 1)[-1]}:{frame.lineno}"
    return "?"


def _audit(event: str, args: tuple[Any, ...]) -> None:
    if not _on or event not in _STARTS:
        return
    at_executable, at_command = _STARTS[event]
    executable = args[at_executable] if at_executable is not None and len(args) > at_executable else None
    command = args[at_command] if at_command is not None and len(args) > at_command else None
    if any(name in NODE_NAMES for name in programs(executable, command)):
        shown = " ".join(_text(part) for part in (executable, command) if part is not None).strip()
        message = f"{_where()}: {shown[:160]!r}, a start of node in the plain run"
        violations.append(message)
        if _echo is not None:
            _echo.write(f"{ECHO}{message}\n")
            _echo.flush()
        raise AssertionError("the plain run starts no node (only USAGE_MONITOR_UI_TESTS=1 runs the tests that need it; "
                             "gate the test with ui_only): " + message)


def install(echo: TextIO | None = None) -> None:
    """Start refusing node. Safe to repeat. ``echo`` also gets each refusal as it happens (ECHO and the line): the stderr of
    tests/english_left.py's own Python, which english_left.py reads back."""
    global _on, _hooked, _echo
    if echo is not None:
        _echo = echo
    if not _hooked:
        sys.addaudithook(_audit)
        _hooked = True
    _on = True


def uninstall() -> None:
    global _on, _echo
    _on = False
    _echo = None


def installed() -> bool:
    return _on


def record_child(stderr: str) -> list[str]:
    """The starts of node that tests/english_left.py's own Python refused, as it wrote them to its ``stderr`` (read once it
    ended), recorded in ``violations`` here too: conftest.py fails the test that ran the scan for them, even when that test
    swallowed the scan's error, or the run when no test was running."""
    refused = [line[len(ECHO):] for line in stderr.splitlines() if line.startswith(ECHO)]
    violations.extend(refused)
    return refused


def fail_if_refused_since(mark: int) -> None:
    """Fail the running test when a start of node was refused after ``violations`` had ``mark`` entries (conftest.py, after
    each test)."""
    refused = violations[mark:]
    if refused:
        import pytest     # here, not at the top: tests/english_left.py imports this module outside pytest too

        pytest.fail("the plain run refused a start of node (only the gated run, USAGE_MONITOR_UI_TESTS=1, starts it):\n  "
                    + "\n  ".join(refused), pytrace=False)


@contextlib.contextmanager
def refusals() -> Iterator[list[str]]:
    """For the tests of this check: the starts refused inside the block are handed back and do not count against the test."""
    start = len(violations)
    caught: list[str] = []
    try:
        yield caught
    finally:
        caught.extend(violations[start:])
        del violations[start:]

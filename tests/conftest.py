"""Test-wide setup: the run-time guards against a console window (tests/console_guard.py), against node in the plain run
(tests/node_guard.py, #135) and against the network (tests/net_guard.py, #121), and a test run that never reads this PC's
language (#87).

Every child process a test starts, or the code under test starts, carries creationflags=CREATE_NO_WINDOW; none is node
unless the run is the gated one (USAGE_MONITOR_UI_TESTS=1), and nothing a test runs leaves 127.0.0.1. This installs the
three checks for the whole run (the node check only in the plain run) and fails the test that was running when a start or a
step off loopback was refused, even when the code under test swallowed the exception. A start of node or a step off
loopback refused while no test ran (collection, a module or session fixture's set-up or tear-down, a thread after its test
ended) fails the run at its end.
"""
from __future__ import annotations

import ipaddress
import os
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any

import pytest

import console_guard
import net_guard
import node_guard
from usage_monitor import i18n

PLAIN_RUN = os.environ.get("USAGE_MONITOR_UI_TESTS") != "1"       # the gated run is the one whose tests start node


def pytest_configure(config: pytest.Config) -> None:
    console_guard.install()
    if PLAIN_RUN:
        node_guard.install()
    net_guard.install()


def pytest_unconfigure(config: pytest.Config) -> None:
    net_guard.uninstall()
    node_guard.uninstall()
    console_guard.uninstall()


@pytest.fixture(autouse=True)
def no_windows_language(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test runs as if Windows said nothing about its language, whatever this PC is set to (#87): the app, the
    server and the dashboard come up in English unless a test gives them a reader. A dev shell's USAGE_MONITOR_LANG
    and USAGE_MONITOR_OFFER are dropped too. The one test of the real Windows calls builds its reader itself."""
    monkeypatch.delenv(i18n.DEV_LANG_ENV, raising=False)
    monkeypatch.delenv(i18n.DEV_OFFER_ENV, raising=False)
    monkeypatch.setattr(i18n, "windows_reader", i18n.NoWindows)


@pytest.fixture(autouse=True)
def no_console_window_was_opened() -> Iterator[None]:
    mark = len(console_guard.violations)
    yield
    console_guard.fail_if_refused_since(mark)


@pytest.fixture(autouse=True)
def no_node_in_the_plain_run() -> Iterator[None]:
    """A start of node that tests/node_guard.py refused while the test ran fails it (#135), even when the code under test
    swallowed the error: a test that names node itself, finds it as tests/english_left.py does (here or in that file's own
    Python), or reaches it some other way in this process, without ui_only. One refused while no test ran fails the run at
    its end (pytest_sessionfinish)."""
    mark = len(node_guard.violations)
    yield
    node_guard.fail_if_refused_since(mark)


class _Outside:
    """The steps off loopback refused while no test ran (#121): each test's no_connection_left_loopback marks where it
    started and ended in net_guard.violations, and what lies between two tests, or after the last, is outside."""

    def __init__(self) -> None:
        self.end = 0                     # len(net_guard.violations) when the last test ended
        self.refused: list[str] = []

    def test_starts(self) -> int:
        mark = len(net_guard.violations)
        self.refused.extend(net_guard.violations[self.end:mark])
        self.end = mark
        return mark

    def test_ends(self) -> None:
        self.end = len(net_guard.violations)

    def run_ends(self) -> list[str]:
        self.test_starts()
        return self.refused


OUTSIDE = _Outside()


@pytest.fixture(autouse=True)
def no_connection_left_loopback() -> Iterator[None]:
    """A step off 127.0.0.1 that tests/net_guard.py refused while the test ran fails it (#121), on whatever thread it was
    taken, even when the code under test swallowed the error. One refused while no test ran fails the run at its end
    (pytest_sessionfinish)."""
    mark = OUTSIDE.test_starts()
    yield
    OUTSIDE.test_ends()
    net_guard.fail_if_refused_since(mark)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """A step off 127.0.0.1 refused while no test ran fails the run (#121), and so does any start of node the plain run
    refused (#135: one inside a test has failed it already); pytest_terminal_summary names each."""
    outside = OUTSIDE.run_ends()
    if (outside or node_guard.violations) and session.exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter: Any, exitstatus: int, config: pytest.Config) -> None:
    """Names each step off 127.0.0.1 refused while no test ran (#121), and each start of node the plain run refused (#135):
    the summary line counts only the tests."""
    if node_guard.violations:
        terminalreporter.write_sep("=", "a start of node refused in the plain run (only USAGE_MONITOR_UI_TESTS=1 runs the "
                                        "tests that need it): the run fails (tests/node_guard.py)", red=True)
        for line in node_guard.violations:
            terminalreporter.write_line(f"  {line}", red=True)
    if not OUTSIDE.refused:
        return
    terminalreporter.write_sep("=", "a step off 127.0.0.1 outside any test (a fixture's set-up or tear-down, collection, "
                                    "a late thread): the run fails (tests/net_guard.py)", red=True)
    for line in OUTSIDE.refused:
        terminalreporter.write_line(f"  {line}", red=True)


# ── For the tests that step off loopback on purpose (#121) ───────────────────────────────────────────────────────────

OFF_LOOPBACK = "off loopback: "             # how ``guarded`` lists a call that reached a stub with a target off loopback


def _plainly_loopback(host: Any) -> bool:
    """This file's own idea of loopback, not the guard's: 127.0.0.0/8, ::1, localhost, or no host."""
    if host is None:
        return True
    host = host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else str(host)
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host.split("%", 1)[0]).is_loopback
    except ValueError:
        return False


def _target(name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    if name == "set_proxy":                      # the request's own host
        return urllib.parse.urlsplit(args[0].full_url).hostname
    if name in ("connect", "connect_ex", "bind"):
        address = args[1]
    elif name == "sendto":
        address = args[-1]
    else:
        address = args[0] if args else kwargs.get("host")
    return address[0] if isinstance(address, tuple) and address else address


def _stub(name: str, real: Callable[..., Any], reached: list[str]) -> Callable[..., Any]:
    def call(*args: Any, **kwargs: Any) -> Any:
        target = _target(name, args, kwargs)
        if name.startswith("open"):               # a browser: never opened, whatever the page
            if _plainly_loopback(urllib.parse.urlsplit(str(target)).hostname or "not a host"):
                reached.append(f"{name} {target!r}")
                return True
        elif _plainly_loopback(target):
            reached.append(f"{name} {target!r}")
            return real(*args, **kwargs)
        reached.append(f"{OFF_LOOPBACK}{name} {target!r}")
        raise AssertionError(f"the real {name} was reached for {target!r}")
    return call


@pytest.fixture
def guarded(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """For a test that steps off loopback on purpose: the guard must be installed, every real call it makes once a step is
    judged to stay on loopback is replaced by a stub that lets a loopback target through (a browser is never opened) and
    raises AssertionError for anything else, and urlopen's default opener has no proxy. So a fault in the guard meets a
    stub, never the network, and a proxy on this PC never carries the request. Returns one line per call a stub saw, a
    call off loopback starting with OFF_LOOPBACK (code under test may swallow the stub's AssertionError).
    The guard still records each step it refuses, and no_connection_left_loopback fails the test at its end for each: wrap
    the deliberate steps in ``net_guard.refusals()``, which hands them back (and lets the test assert on them)."""
    assert net_guard.installed(), "tests/net_guard.py is not installed (tests/conftest.py installs it for the run)"
    reached: list[str] = []
    for name in list(net_guard._real):
        monkeypatch.setitem(net_guard._real, name, _stub(name, net_guard._originals[name], reached))
    monkeypatch.setattr(urllib.request, "_opener", urllib.request.build_opener(urllib.request.ProxyHandler({})))
    return reached

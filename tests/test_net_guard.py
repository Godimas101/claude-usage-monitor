"""tests/net_guard.py, the guard that keeps the tests on this PC (#121): installed for the whole run by tests/conftest.py, it
refuses every name lookup, connection, datagram, bind and browser page off 127.0.0.1 before it happens, turns proxies off,
and fails the test that took such a step even when the code under test swallowed the error (the run, for a step no test
was running for). A child started through it says the guard is on and names each refusal on its stderr.

Each test here steps off loopback on purpose, under the ``guarded`` fixture (tests/conftest.py): every real call the guard
makes once a step is judged to stay on loopback is a stub that lets loopback through and raises for anything else. So a
fault in the guard meets a stub, never the network, and the tests below can show the guard refusing without a packet ever
leaving. Hosts off loopback: GitHub's (what the dev server's supporters list reached before #121), 192.0.2.1 and
2001:db8::1, addresses kept for documentation that are never routed, and names under example.com, kept the same way.
"""
from __future__ import annotations

import ctypes
import errno
import http.client
import io
import json
import re
import runpy
import socket
import sys
import types
import urllib.error
import urllib.request
import webbrowser
from ctypes import wintypes
from pathlib import Path
from typing import Any

import pytest

import conftest
import net_guard
from conftest import OFF_LOOPBACK
from usage_monitor.settings import Settings
from usage_monitor.ui.server import SUPPORTERS_URL, ApiServer

HOST = "raw.githubusercontent.com"
OFF = "192.0.2.1"
OFF6 = "2001:db8::1"
HERE = "tests/test_net_guard.py"


def line_of(statement: str) -> int:
    """The line of this file that is ``statement``, as the guard names where a step was taken."""
    lines = Path(__file__).read_text(encoding="utf-8").splitlines()
    found = [number for number, line in enumerate(lines, 1) if line.strip() == statement]
    assert len(found) == 1, (statement, found)
    return found[0]


def what(refusals: list[str]) -> list[str]:
    """Each refusal without the place it names."""
    return [line.split(": ", 1)[1] for line in refusals]


def off_loopback(guarded: list[str]) -> list[str]:
    """The real calls a stub saw with a target off loopback: none, unless the guard let a step through."""
    return [call for call in guarded if call.startswith(OFF_LOOPBACK)]


def supporters(server: ApiServer) -> tuple[int, dict[str, Any]]:
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    try:
        conn.request("GET", "/api/supporters", headers={"X-Monitor-Token": server.token})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def test_the_guard_is_installed_for_the_whole_run() -> None:
    assert net_guard.installed()
    assert socket.getaddrinfo is net_guard.getaddrinfo and socket.gethostbyaddr is net_guard.gethostbyaddr
    assert socket.getnameinfo is net_guard.getnameinfo
    assert socket.socket.connect is net_guard.connect and socket.socket.bind is net_guard.bind
    assert webbrowser.open is net_guard.open_page and urllib.request.getproxies is net_guard.no_proxies
    assert urllib.request.Request.set_proxy is net_guard.set_proxy


def test_a_lookup_off_loopback_is_refused_before_it_happens(guarded: list[str]) -> None:
    with net_guard.refusals() as caught:
        with pytest.raises(socket.gaierror, match=HOST):
            socket.getaddrinfo(HOST, 443)
        with pytest.raises(socket.gaierror, match=HOST):
            socket.gethostbyname(HOST)
        with pytest.raises(socket.gaierror, match=HOST):
            socket.gethostbyname_ex(HOST)
        with pytest.raises(socket.herror, match=OFF):
            socket.gethostbyaddr(OFF)
        with pytest.raises(socket.gaierror, match=OFF):
            socket.getnameinfo((OFF, 443), 0)
        with pytest.raises(socket.gaierror, match=re.escape(OFF6)):           # numeric host or not: refused all the same
            socket.getnameinfo((OFF6, 443, 0, 0), socket.NI_NUMERICHOST | socket.NI_NUMERICSERV)
    assert caught[0] == f"{HERE}:{line_of('socket.getaddrinfo(HOST, 443)')}: a name lookup of {HOST!r}"
    assert all(line.startswith(HERE + ":") for line in caught)
    assert what(caught) == [f"a name lookup of {HOST!r}"] * 3 + [f"a reverse lookup of {OFF!r}"] * 2 + [
        f"a reverse lookup of {OFF6!r}"]
    assert guarded == []                                                    # no real call was reached at all


def test_a_name_that_only_looks_like_loopback_is_refused(guarded: list[str]) -> None:
    """localhost and 127.0.0.1 are loopback; a name that starts with either under a domain of its own is a host on the
    network, for a lookup and a browser page alike."""
    names = ("localhost.example.com", "127.0.0.1.example.com")
    with net_guard.refusals() as caught:
        for name in names:
            with pytest.raises(socket.gaierror, match=re.escape(name)):
                socket.getaddrinfo(name, 443)
            with pytest.raises(socket.gaierror, match=re.escape(name)):
                socket.gethostbyname(name)
        assert webbrowser.open("http://localhost.example.com/") is False
    assert what(caught) == [f"a name lookup of {name!r}" for name in names for _call in range(2)] + [
        "a browser opened at 'http://localhost.example.com/'"]
    assert guarded == []


def test_a_connection_a_datagram_or_a_bind_off_loopback_is_refused(guarded: list[str]) -> None:
    with net_guard.refusals() as caught:
        with socket.socket() as tcp:
            with pytest.raises(ConnectionRefusedError):
                tcp.connect((OFF, 443))
            assert tcp.connect_ex((OFF, 443)) == errno.ECONNREFUSED
            for address in (("0.0.0.0", 0), ("", 0), (OFF, 0)):           # a port open to the network asks the firewall
                with pytest.raises(PermissionError):
                    tcp.bind(address)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            with pytest.raises(PermissionError):
                udp.sendto(b"x", (OFF, 9))
            with pytest.raises(PermissionError):
                udp.sendto(b"x", 0, (OFF, 9))
        with socket.socket(socket.AF_INET6) as tcp6:
            with pytest.raises(ConnectionRefusedError):
                tcp6.connect((OFF6, 443, 0, 0))
            with pytest.raises(PermissionError):
                tcp6.bind(("::", 0))
    assert what(caught) == [f"a connection to {(OFF, 443)!r}", f"a connection to {(OFF, 443)!r}",
                            "a bind to ('0.0.0.0', 0)", "a bind to ('', 0)", f"a bind to {(OFF, 0)!r}",
                            f"a datagram to {(OFF, 9)!r}", f"a datagram to {(OFF, 9)!r}",
                            f"a connection to {(OFF6, 443, 0, 0)!r}", "a bind to ('::', 0)"]
    assert all(line.startswith(HERE + ":") for line in caught)
    assert off_loopback(guarded) == []


def test_urllib_meets_the_guard_at_the_name_lookup(guarded: list[str]) -> None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with net_guard.refusals() as caught, pytest.raises(urllib.error.URLError) as raised:
        opener.open(SUPPORTERS_URL, timeout=5)
    assert SUPPORTERS_URL.startswith(f"https://{HOST}/")
    assert isinstance(raised.value.reason, socket.gaierror) and HOST in str(raised.value.reason)
    assert caught == [f"{HERE}:{line_of('opener.open(SUPPORTERS_URL, timeout=5)')}: a name lookup of {HOST!r}"]
    assert off_loopback(guarded) == []


def test_loopback_is_left_alone(guarded: list[str], tmp_path: Path) -> None:
    settings = Settings(tmp_path / "settings.json")
    server = ApiServer(lambda: None, settings, refresh_cb=None, update_cb={}, version="t", dev=True,
                       supporters_opener=lambda url, timeout: b'{"supporters": ["Avery Example"]}')
    with net_guard.refusals() as caught:
        assert socket.getaddrinfo("localhost", 80) and socket.getaddrinfo("127.0.0.1", 80) and socket.getaddrinfo(None, 80)
        assert socket.gethostbyname("127.0.0.2") == "127.0.0.2"
        assert socket.getnameinfo(("127.0.0.1", 80), socket.NI_NUMERICHOST | socket.NI_NUMERICSERV) == ("127.0.0.1", "80")
        with socket.socket(socket.AF_INET6) as tcp6:
            tcp6.bind(("::1", 0))
        server.start()
        try:
            assert supporters(server) == (200, {"supporters": ["Avery Example"], "tiers": [{"tier": "", "names": ["Avery Example"]}],
                                                "error": None, "cached": False})
            assert webbrowser.open(server.url) is True                    # through to the stub, which opens no browser
        finally:
            server.stop()
            settings.close()
    assert caught == [] and off_loopback(guarded) == []
    assert {"getaddrinfo 'localhost'", "getaddrinfo None", "getnameinfo '127.0.0.1'", "bind '::1'", "bind '127.0.0.1'",
            f"open {server.url!r}"} <= set(guarded)


def test_a_refusal_the_server_swallows_still_fails_the_test(guarded: list[str], tmp_path: Path) -> None:
    """An ApiServer with no supporters opener fetches the live list (ui/server.py's _default_opener). The guard refuses the
    lookup; the server turns that into a 200 that holds the reason, as it does any failure, so only the record of the
    refusal can fail the test, and conftest.py's fixture does (net_guard.fail_if_refused_since)."""
    settings = Settings(tmp_path / "settings.json")
    server = ApiServer(lambda: None, settings, refresh_cb=None, update_cb={}, version="t", dev=True)
    mark = len(net_guard.violations)
    with net_guard.refusals() as caught:
        server.start()
        try:
            status, payload = supporters(server)
        finally:
            server.stop()
            settings.close()
        with pytest.raises(pytest.fail.Exception, match=HOST):
            net_guard.fail_if_refused_since(mark)
    assert status == 200 and payload["supporters"] == [] and payload["error"].startswith("URLError: ")
    assert len(caught) == 1 and caught[0].startswith("usage_monitor/ui/server.py:")         # the opener, on the server's thread
    assert caught[0].endswith(f"a name lookup of {HOST!r}")
    assert len(net_guard.violations) == mark                               # handed back, so this test passes
    assert off_loopback(guarded) == []


def short_spelling(path: Path) -> str:
    """``path`` as Windows' 8.3 short names spell it (C:\\Users\\LONGFO~1\\...), or as it is where the volume keeps none."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    get_short = kernel32.GetShortPathNameW
    get_short.argtypes = (wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD)
    get_short.restype = wintypes.DWORD
    buffer = ctypes.create_unicode_buffer(32768)
    size = get_short(str(path), buffer, len(buffer))
    return buffer.value if 0 < size < len(buffer) else str(path)


def test_a_file_in_the_repo_is_named_by_its_repo_path_however_the_run_reached_it() -> None:
    """#147: a refusal names the frame's file by its path in the repo. A run reached through the repo's 8.3 short path
    (cmd's %~sI, or a folder opened by its short name) gives Python's frames the short spelling, while REPO is resolved to
    the long one; another letter case or the other separator must not matter either. Each spelling below is the file name
    of a real frame that asks the guard where it is."""
    server = net_guard.REPO / "usage_monitor" / "ui" / "server.py"
    spellings = [short_spelling(server), str(server).swapcase(), str(server).replace("\\", "/"),
                 short_spelling(server).swapcase().replace("\\", "/")]
    for spelling in spellings:
        scope: dict[str, Any] = {"net_guard": net_guard}
        exec(compile("where = net_guard._where()\n", spelling, "exec"), scope)
        assert scope["where"] == "usage_monitor/ui/server.py:1", spelling
    # The machinery is matched in the same form, and a name that is no path is shown as it is.
    assert net_guard._named(short_spelling(Path(socket.__file__)).upper())[1].endswith("/socket.py")
    assert net_guard._named("<frozen runpy>") == ("<frozen runpy>", "<frozen runpy>")
    outside = Path(socket.__file__).resolve()
    if not outside.is_relative_to(net_guard.REPO):                         # a virtual environment inside the repo aside
        assert net_guard._named(short_spelling(outside))[0] == outside.as_posix()


def test_every_test_fails_when_it_left_loopback(request: pytest.FixtureRequest, guarded: list[str]) -> None:
    """conftest.py's no_connection_left_loopback runs for every test (this one does not ask for it) and fails one that took
    a step the guard refused, even a step it swallowed. Driven here as pytest drives it: set up, the step, torn down."""
    assert "no_connection_left_loopback" in request.fixturenames
    # pytest keeps no public way to a fixture's own function; its fixture manager has one (pytest 8)
    definitions = request._fixturemanager.getfixturedefs("no_connection_left_loopback", request.node)
    assert definitions
    watch = definitions[-1].func()
    with net_guard.refusals() as caught:
        next(watch)
        try:
            socket.getaddrinfo(HOST, 443, type=socket.SOCK_STREAM)
        except OSError:
            pass                                                             # swallowed, as the supporters list does
        with pytest.raises(pytest.fail.Exception, match=HOST):
            next(watch)
    assert len(caught) == 1 and off_loopback(guarded) == []


def test_a_proxy_set_on_this_pc_carries_no_request(guarded: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """With proxies off, a request names its own host and meets the guard there. With a proxy, on loopback it would pass the
    guard (the proxy then fetches), and off loopback the refusal would name the proxy instead. An opener built before the
    guard was installed (update_check's, usage_api's, at import) still holds the proxies: its request is refused where it
    is sent through one, naming its own host."""
    with socket.socket() as spare:
        spare.bind(("127.0.0.1", 0))
        hostport = f"127.0.0.1:{spare.getsockname()[1]}"                   # a port nothing listens on
    proxy = f"http://{hostport}"
    monkeypatch.setenv("HTTPS_PROXY", proxy)
    monkeypatch.setenv("HTTP_PROXY", proxy)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    monkeypatch.setattr(urllib.request, "_opener", None)                   # urlopen builds its default opener, as at a first call
    assert urllib.request.getproxies() == {} and urllib.request.ProxyHandler().proxies == {}
    with net_guard.refusals() as caught, pytest.raises(urllib.error.URLError) as raised:
        urllib.request.urlopen(SUPPORTERS_URL, timeout=5)
    assert isinstance(raised.value.reason, socket.gaierror) and HOST in str(raised.value.reason)
    assert what(caught) == [f"a name lookup of {HOST!r}"]

    built_before = urllib.request.build_opener(urllib.request.ProxyHandler({"https": proxy, "http": proxy}))
    for url in (SUPPORTERS_URL, f"http://{HOST}/"):
        with net_guard.refusals() as caught, pytest.raises(urllib.error.URLError) as raised:
            built_before.open(url, timeout=5)
        assert isinstance(raised.value.reason, ConnectionRefusedError) and HOST in str(raised.value.reason)
        assert caught == [f"{HERE}:{line_of('built_before.open(url, timeout=5)')}: "
                          f"a proxied request to {HOST!r} via {hostport!r}"]
    assert off_loopback(guarded) == []


def test_install_drops_the_default_opener_urlopen_kept(guarded: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """urlopen keeps the opener it built at its first call, with the proxies of that moment. install() drops it, so the
    next urlopen builds one with no proxy and its request meets the guard at its own name, not at a proxy."""
    kept = urllib.request.build_opener(urllib.request.ProxyHandler({"https": "http://127.0.0.1:9"}))
    monkeypatch.setattr(urllib.request, "_opener", None)                    # put back after the test
    try:
        net_guard.uninstall()
        urllib.request._opener = kept                                       # type: ignore[attr-defined]
        net_guard.install()
    finally:
        net_guard.install()
    assert net_guard.installed()
    with net_guard.refusals() as caught, pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(SUPPORTERS_URL, timeout=5)
    assert what(caught) == [f"a name lookup of {HOST!r}"]
    assert off_loopback(guarded) == []


def test_a_browser_is_never_opened_at_a_page_off_loopback(guarded: list[str]) -> None:
    """The app hands GitHub's pages to the browser (update_check, the dashboard's links): a test that reached one would open
    the browser on the desktop and leave the PC. Only a page on loopback goes through (to the stub, which opens nothing)."""
    page = "https://github.com/Godimas101/claude-usage-monitor/releases"
    with net_guard.refusals() as caught:
        assert webbrowser.open(page) is False
        assert webbrowser.open_new(page) is False
        assert webbrowser.open_new_tab(page) is False
        assert webbrowser.open("mailto:someone@example.com") is False
        assert webbrowser.open("http://127.0.0.1:9/") is True
    assert what(caught) == [f"a browser opened at {page!r}"] * 3 + ["a browser opened at 'mailto:someone@example.com'"]
    assert guarded == ["open 'http://127.0.0.1:9/'"]


def test_uninstall_puts_the_real_calls_back_not_a_tests_stubs(guarded: list[str]) -> None:
    try:
        net_guard.uninstall()
        assert not net_guard.installed()
        assert socket.getaddrinfo is net_guard._originals["getaddrinfo"] and socket.socket.connect is net_guard._originals["connect"]
        assert webbrowser.open is net_guard._originals["open"]
        assert urllib.request.getproxies is net_guard._originals["getproxies"]
        assert urllib.request.Request.set_proxy is net_guard._originals["set_proxy"]
    finally:
        net_guard.install()
    assert net_guard.installed()


def test_a_refusal_no_test_was_running_for_fails_the_run(request: pytest.FixtureRequest, guarded: list[str],
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """A step off loopback refused while no test ran (collection, a module or session fixture's set-up or tear-down, a
    thread after its test ended) fails the run at its end: conftest.py's pytest_sessionfinish sets the exit status and its
    pytest_terminal_summary names the step, but not again a step a test already failed on. Driven here as pytest drives
    them, on a watch of this test's own: a test, a step between tests, a test that steps, a step after the last test,
    the end of the run."""
    hooks = request.config.hook
    assert conftest.pytest_sessionfinish in [hook.function for hook in hooks.pytest_sessionfinish.get_hookimpls()]
    assert conftest.pytest_terminal_summary in [hook.function for hook in hooks.pytest_terminal_summary.get_hookimpls()]
    watch = request._fixturemanager.getfixturedefs("no_connection_left_loopback", request.node)[-1].func
    outside = conftest._Outside()
    outside.end = len(net_guard.violations)
    monkeypatch.setattr(conftest, "OUTSIDE", outside)
    written: list[str] = []
    reporter = types.SimpleNamespace(write_sep=lambda _char, title, **_markup: written.append(title),
                                     write_line=lambda text, **_markup: written.append(text.strip()))
    passed = types.SimpleNamespace(exitstatus=pytest.ExitCode.OK)
    interrupted = types.SimpleNamespace(exitstatus=pytest.ExitCode.INTERRUPTED)
    conftest.pytest_terminal_summary(reporter, pytest.ExitCode.OK, request.config)
    assert written == []                                                    # nothing outside a test yet: nothing said
    with net_guard.refusals() as caught:
        first = watch()
        next(first)
        next(first, None)                                                   # a test that stepped nowhere ends
        with pytest.raises(socket.gaierror):
            socket.getaddrinfo(HOST, 443)                                   # between two tests
        second = watch()
        next(second)
        with pytest.raises(socket.gaierror):
            socket.gethostbyname(HOST)                                      # inside the second
        with pytest.raises(pytest.fail.Exception, match=HOST):
            next(second)
        with pytest.raises(socket.gaierror):
            socket.gethostbyname_ex(HOST)                                   # after the last test
        conftest.pytest_sessionfinish(passed, pytest.ExitCode.OK)
        conftest.pytest_sessionfinish(interrupted, pytest.ExitCode.INTERRUPTED)
        conftest.pytest_terminal_summary(reporter, pytest.ExitCode.OK, request.config)
    assert len(caught) == 3
    assert passed.exitstatus == pytest.ExitCode.TESTS_FAILED and interrupted.exitstatus == pytest.ExitCode.INTERRUPTED
    assert written[0].startswith("a step off 127.0.0.1 outside any test")
    assert written == [written[0], caught[0], caught[2]]                   # not the one the second test failed on
    assert off_loopback(guarded) == []


def test_a_child_started_through_the_guard_says_so_and_names_each_refusal_as_it_happens(
        guarded: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """``python tests/net_guard.py -m MODULE ARG...`` (the two dev servers tests start, in test_devserver.py and
    test_server.py): run_child installs the guard echoing to stderr, writes GUARD_ON there, and runs MODULE as ``python -m``
    from the repo would. Each refusal is written as it happens, since terminate() ends a child with no code run at its end;
    child_refusals reads them back, and fails a child that never said the guard was on."""
    stderr = io.StringIO()
    ran: list[tuple[Any, ...]] = []
    monkeypatch.setattr(net_guard, "_echo", None)                          # put back after the test: no echo in pytest
    monkeypatch.setattr(sys, "stderr", stderr)
    monkeypatch.setattr(sys, "argv", ["tests/net_guard.py", "-m", "some.module", "--offline"])
    monkeypatch.setattr(sys, "path", [str(Path(__file__).resolve().parent), *sys.path])
    monkeypatch.setattr(runpy, "run_module", lambda name, **kwargs: ran.append(
        (name, kwargs, list(sys.argv), sys.path[0], stderr.getvalue())))
    net_guard.run_child(sys.argv[1:])
    assert ran == [("some.module", {"run_name": "__main__", "alter_sys": True}, ["some.module", "--offline"],
                    str(net_guard.REPO), net_guard.GUARD_ON + "\n")]
    with net_guard.refusals() as caught:
        with pytest.raises(socket.gaierror):
            socket.getaddrinfo(HOST, 80)
        assert stderr.getvalue().splitlines()[-1] == net_guard.ECHO + net_guard.violations[-1]   # as it happened
    assert stderr.getvalue() == f"{net_guard.GUARD_ON}\n{net_guard.ECHO}{caught[0]}\n"
    assert net_guard.child_refusals(stderr.getvalue()) == caught
    assert net_guard.child_refusals(net_guard.GUARD_ON + "\r\ndevserver url=http://127.0.0.1:1/\r\n") == []
    with pytest.raises(AssertionError, match="never said"):
        net_guard.child_refusals("devserver scenario=normal url=http://127.0.0.1:1/\n")
    with pytest.raises(SystemExit):
        net_guard.run_child(["some.module"])
    assert off_loopback(guarded) == []

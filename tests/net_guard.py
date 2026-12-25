"""The run-time guard that keeps the tests on this PC (#121; AGENTS.md, Tests).

The suite is offline: every server a test starts listens on 127.0.0.1, and every request a test makes goes there. While
this module is installed (tests/conftest.py installs it for the whole run, tests/english_left.py in the English scan's
child, and ``python tests/net_guard.py -m MODULE`` in a child of its own) each step off loopback below is refused before
it happens, whoever takes it: a test, a helper, a server's thread or the app code a test runs.

- A name lookup (``socket.getaddrinfo``, ``gethostbyname``, ``gethostbyname_ex``) raises ``socket.gaierror``, a reverse
  one ``socket.herror`` (``gethostbyaddr``) or ``socket.gaierror`` (``getnameinfo``, whatever its flags).
  ``socket.create_connection``, and so ``http.client`` and ``urllib``, looks the name up first, so a request is refused
  at its lookup.
- A connection (``socket.socket.connect``) raises ``ConnectionRefusedError``; ``connect_ex`` returns ``ECONNREFUSED``.
- A datagram (``sendto``) raises ``PermissionError``, and so does a bind to any address but loopback's: ``""``,
  ``0.0.0.0`` and ``::`` too (a port open to the network also asks for the firewall).
- ``webbrowser.open``, ``open_new`` and ``open_new_tab`` of a page whose host is not loopback open nothing and return
  False.
- Proxies are off: ``urllib.request.getproxies`` answers ``{}``, so an opener built from then on has none, and urlopen's
  default opener is built again. An opener built earlier still holds this PC's proxies, so ``Request.set_proxy``, which
  every proxied urllib request calls, refuses one whose own host is not loopback (``urllib.error.URLError``). So a proxy
  set on this PC, on loopback or not, never carries a urllib request out, and a refusal names the request's own host.

Loopback is 127.0.0.0/8, ``::1``, ``localhost`` and a lookup with no host. Only IPv4 and IPv6 sockets are judged.

Each refusal is also recorded in ``violations``: "tests/test_x.py:12: a name lookup of 'example.com'", the first frame
outside the socket machinery and this module. A file inside the repo is named by its path in the repo however the run
reached it (#147): a frame's file and the repo's root are compared resolved (long names, never 8.3 short ones), case-folded
and part by part. conftest.py turns a refusal into a failure of the test that was running, or
of the run when no test was, since the code under test may swallow the error (the supporters list turns any failure into
a 200 that holds the reason).

A child Python started as ``python tests/net_guard.py -m MODULE ARG...`` (run_child) runs MODULE as ``python -m`` from
the repo would, under this guard: it writes GUARD_ON to its stderr first, then each refusal as it happens (ECHO and the
line), and its parent reads them with child_refusals once it ended. The two dev servers the tests start run so.

What it cannot see: other processes (node, a browser, WebView2, a Python child that neither installs it nor is started
through this file; the probes' dev servers pass ``--offline`` instead, which tests/test_devserver.py holds), asyncio's
proactor connecting a numeric address, ``socket.socket.sendmsg`` (Windows' Python has none), a proxy on loopback asked
by hand (http.client's ``set_tunnel``; no code here does any of these three), ``webbrowser.get(...).open`` and a page
opened through the shell.
"""
from __future__ import annotations

import contextlib
import errno
import functools
import ipaddress
import runpy
import socket
import sys
import traceback
import types
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, TextIO

# One line per refusal, in order.
violations: list[str] = []

GUARD_ON = "NET_GUARD on"                 # what a child started through this file writes to its stderr first
ECHO = "NET_GUARD refused: "              # and before each refusal, as it happens

REPO = Path(__file__).resolve().parent.parent
_REPO_PARTS = tuple(part.casefold() for part in REPO.parts)
_LOOPBACK_NAMES = frozenset({"localhost", "localhost."})
# Frames that are the machinery between the caller and the socket, never the caller.
_MACHINERY_FILES = ("/socket.py", "/ssl.py", "/selectors.py", "/socketserver.py", "/http/client.py", "/http/server.py",
                    "/urllib/request.py", "/webbrowser.py", "/net_guard.py")
_MACHINERY_FOLDERS = ("/asyncio/", "/concurrent/futures/")

# What install() replaces, as it was (uninstall() puts these back), and the real calls the wrappers make once a step is
# judged to stay on loopback. The tests of this guard stub the entries of _real, never _originals.
_originals: types.MappingProxyType[str, Any] = types.MappingProxyType({
    "getaddrinfo": socket.getaddrinfo, "gethostbyname": socket.gethostbyname,
    "gethostbyname_ex": socket.gethostbyname_ex, "gethostbyaddr": socket.gethostbyaddr,
    "getnameinfo": socket.getnameinfo,
    "connect": socket.socket.connect, "connect_ex": socket.socket.connect_ex, "sendto": socket.socket.sendto,
    "bind": socket.socket.bind,
    "open": webbrowser.open, "open_new": webbrowser.open_new, "open_new_tab": webbrowser.open_new_tab,
    "set_proxy": urllib.request.Request.set_proxy, "getproxies": urllib.request.getproxies,
})
_real: dict[str, Callable[..., Any]] = {name: call for name, call in _originals.items() if name != "getproxies"}
_installed = False
_echo: TextIO | None = None              # where install(echo=...) also writes each refusal


def _loopback(host: Any) -> bool:
    """True for a host that is this PC: 127.0.0.0/8, ::1 (a zone after "%" aside), localhost, or none at all."""
    if host is None:
        return True
    if isinstance(host, (bytes, bytearray)):
        host = bytes(host).decode("ascii", "replace")
    text = str(host).strip().lower()
    if text in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(text.split("%", 1)[0]).is_loopback
    except ValueError:
        return False


def _host(address: Any) -> Any:
    return address[0] if isinstance(address, tuple) and address else address


def _judged(sock: socket.socket) -> bool:
    return sock.family in (socket.AF_INET, socket.AF_INET6)


@functools.lru_cache(maxsize=None)
def _named(filename: str) -> tuple[str, str]:
    """A frame's file in one form (#147): (the name a refusal shows, the key the machinery is matched on).

    The file is resolved, as REPO is, so a run reached through a Windows 8.3 short path (C:\\LONGFO~1\\...), another letter
    case or the other separator meets the same long name, and it is compared with REPO part by part, case-folded. Inside
    the repo the name shown is the path in it ("usage_monitor/ui/server.py"); outside, the resolved path. A name that is
    not a path ("<frozen runpy>", "<string>") is shown as it is. Cached: a frame's file is resolved once per run."""
    path = Path(filename)
    if path.is_absolute():
        try:
            path = path.resolve()
        except (OSError, ValueError):
            pass
        parts = path.parts
        if len(parts) > len(_REPO_PARTS) and tuple(part.casefold() for part in parts[:len(_REPO_PARTS)]) == _REPO_PARTS:
            shown = "/".join(parts[len(_REPO_PARTS):])
        else:
            shown = path.as_posix()
    else:
        shown = filename.replace("\\", "/")
    return shown, path.as_posix().casefold() if path.is_absolute() else shown.casefold()


def _where() -> str:
    """The first frame of the caller that is not the socket machinery or this module, relative to the repo when inside it."""
    for frame in reversed(traceback.extract_stack()):
        shown, key = _named(frame.filename)
        if key.endswith(_MACHINERY_FILES) or any(part in key for part in _MACHINERY_FOLDERS):
            continue
        return f"{shown}:{frame.lineno}"
    return "?"


def _refuse(what: str) -> str:
    message = f"{_where()}: {what}"
    violations.append(message)
    if _echo is not None:
        _echo.write(f"{ECHO}{message}\n")
        _echo.flush()
    return "the tests never leave 127.0.0.1 (tests/net_guard.py refused it): " + message


# ── The wrappers ─────────────────────────────────────────────────────────────────────────────────────────────────────

def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
    if not _loopback(host):
        raise socket.gaierror(socket.EAI_NONAME, _refuse(f"a name lookup of {host!r}"))
    return _real["getaddrinfo"](host, *args, **kwargs)


def gethostbyname(host: Any) -> Any:
    if not _loopback(host):
        raise socket.gaierror(socket.EAI_NONAME, _refuse(f"a name lookup of {host!r}"))
    return _real["gethostbyname"](host)


def gethostbyname_ex(host: Any) -> Any:
    if not _loopback(host):
        raise socket.gaierror(socket.EAI_NONAME, _refuse(f"a name lookup of {host!r}"))
    return _real["gethostbyname_ex"](host)


def gethostbyaddr(host: Any) -> Any:
    if not _loopback(host):
        raise socket.herror(socket.EAI_NONAME, _refuse(f"a reverse lookup of {host!r}"))
    return _real["gethostbyaddr"](host)


def getnameinfo(sockaddr: Any, flags: Any) -> Any:
    host = _host(sockaddr)
    if not _loopback(host):
        raise socket.gaierror(socket.EAI_NONAME, _refuse(f"a reverse lookup of {host!r}"))
    return _real["getnameinfo"](sockaddr, flags)


def connect(self: socket.socket, address: Any) -> Any:
    if _judged(self) and not _loopback(_host(address)):
        raise ConnectionRefusedError(errno.ECONNREFUSED, _refuse(f"a connection to {address!r}"))
    return _real["connect"](self, address)


def connect_ex(self: socket.socket, address: Any) -> Any:
    if _judged(self) and not _loopback(_host(address)):
        _refuse(f"a connection to {address!r}")
        return errno.ECONNREFUSED
    return _real["connect_ex"](self, address)


def sendto(self: socket.socket, data: Any, *args: Any) -> Any:
    address = args[-1] if args else None
    if _judged(self) and not _loopback(_host(address)):
        raise PermissionError(errno.EACCES, _refuse(f"a datagram to {address!r}"))
    return _real["sendto"](self, data, *args)


def bind(self: socket.socket, address: Any) -> Any:
    host = _host(address)
    if _judged(self) and (host in ("", "0.0.0.0", "::") or not _loopback(host)):
        raise PermissionError(errno.EACCES, _refuse(f"a bind to {address!r}"))
    return _real["bind"](self, address)


def _page_on_loopback(url: Any) -> bool:
    try:
        host = urllib.parse.urlsplit(str(url)).hostname
    except ValueError:
        return False
    return host is not None and _loopback(host)


def open_page(url: Any, *args: Any, **kwargs: Any) -> Any:
    if not _page_on_loopback(url):
        _refuse(f"a browser opened at {str(url)!r}")
        return False
    return _real["open"](url, *args, **kwargs)


def open_page_new(url: Any) -> Any:
    if not _page_on_loopback(url):
        _refuse(f"a browser opened at {str(url)!r}")
        return False
    return _real["open_new"](url)


def open_page_new_tab(url: Any) -> Any:
    if not _page_on_loopback(url):
        _refuse(f"a browser opened at {str(url)!r}")
        return False
    return _real["open_new_tab"](url)


def set_proxy(self: urllib.request.Request, host: Any, *args: Any, **kwargs: Any) -> Any:
    """Request.set_proxy: a request an opener built before install() would still send through a proxy (its ProxyHandler
    kept this PC's proxies) is refused unless its own host is loopback."""
    target = urllib.parse.urlsplit(self.full_url).hostname
    if target is None or not _loopback(target):
        raise urllib.error.URLError(ConnectionRefusedError(
            errno.ECONNREFUSED, _refuse(f"a proxied request to {target!r} via {host!r}")))
    return _real["set_proxy"](self, host, *args, **kwargs)


def no_proxies() -> dict[str, str]:
    """urllib.request.getproxies while the guard is installed: no proxy, whatever this PC has set."""
    return {}


_WRAPPERS: dict[str, tuple[Any, str, Callable[..., Any]]] = {
    "getaddrinfo": (socket, "getaddrinfo", getaddrinfo), "gethostbyname": (socket, "gethostbyname", gethostbyname),
    "gethostbyname_ex": (socket, "gethostbyname_ex", gethostbyname_ex),
    "gethostbyaddr": (socket, "gethostbyaddr", gethostbyaddr), "getnameinfo": (socket, "getnameinfo", getnameinfo),
    "connect": (socket.socket, "connect", connect), "connect_ex": (socket.socket, "connect_ex", connect_ex),
    "sendto": (socket.socket, "sendto", sendto), "bind": (socket.socket, "bind", bind),
    "open": (webbrowser, "open", open_page), "open_new": (webbrowser, "open_new", open_page_new),
    "open_new_tab": (webbrowser, "open_new_tab", open_page_new_tab),
    "set_proxy": (urllib.request.Request, "set_proxy", set_proxy),
    "getproxies": (urllib.request, "getproxies", no_proxies),
}


# ── Installing ───────────────────────────────────────────────────────────────────────────────────────────────────────

def install(echo: TextIO | None = None) -> None:
    """Start refusing every step off loopback, and turn proxies off. Safe to repeat. ``echo`` also gets each refusal as it
    happens (ECHO and the line): a child's stderr, which its parent reads, since a child stopped by terminate() runs no
    code at its end."""
    global _installed, _echo
    if echo is not None:
        _echo = echo
    if _installed:
        return
    for owner, name, wrapper in _WRAPPERS.values():
        setattr(owner, name, wrapper)
    urllib.request._opener = None        # type: ignore[attr-defined]   # urlopen's default opener is built again, with no proxy
    _installed = True


def uninstall() -> None:
    global _installed, _echo
    if not _installed:
        return
    for key, (owner, name, _wrapper) in _WRAPPERS.items():
        setattr(owner, name, _originals[key])
    urllib.request._opener = None        # type: ignore[attr-defined]
    _installed = False
    _echo = None


def installed() -> bool:
    """True while every wrapper is in place."""
    return _installed and all(getattr(owner, name) is wrapper for owner, name, wrapper in _WRAPPERS.values())


def fail_if_refused_since(mark: int) -> None:
    """Fail the running test when a step was refused after ``violations`` had ``mark`` entries (conftest.py, after each test)."""
    refused = violations[mark:]
    if refused:
        import pytest     # here, not at the top: tests/english_left.py uses this module outside pytest too

        pytest.fail("a test left 127.0.0.1 (the suite is offline; tests/net_guard.py refused each step before it happened):\n  "
                    + "\n  ".join(refused), pytrace=False)


@contextlib.contextmanager
def refusals() -> Iterator[list[str]]:
    """For a test that steps off loopback on purpose (with conftest.py's ``guarded``): the refusals inside the block are
    handed back and do not count against the test. Without it, conftest.py fails the test at its end for each one."""
    start = len(violations)
    caught: list[str] = []
    try:
        yield caught
    finally:
        caught.extend(violations[start:])
        del violations[start:]


# ── A child of its own ───────────────────────────────────────────────────────────────────────────────────────────────

def run_child(argv: list[str]) -> None:
    """``python tests/net_guard.py -m MODULE ARG...``: MODULE runs as ``python -m MODULE ARG...`` from the repo would, with
    this guard installed and echoing to stderr, after GUARD_ON there."""
    if len(argv) < 2 or argv[0] != "-m":
        raise SystemExit("usage: python tests/net_guard.py -m MODULE [ARG...]")
    install(echo=sys.stderr)
    if not installed():
        raise SystemExit("tests/net_guard.py could not install itself")
    sys.stderr.write(GUARD_ON + "\n")
    sys.stderr.flush()
    sys.path[0] = str(REPO)              # python -m puts the folder it runs in first (the repo), not this file's folder
    sys.argv[:] = argv[1:]
    runpy.run_module(argv[1], run_name="__main__", alter_sys=True)


def child_refusals(stderr: str) -> list[str]:
    """The refusals a child started through this file wrote to its ``stderr``, read once it ended. Raises AssertionError
    when it never wrote GUARD_ON: a child the guard was not installed in must not pass as one that stepped nowhere."""
    lines = stderr.splitlines()
    if GUARD_ON not in lines:
        raise AssertionError(f"the child never said tests/net_guard.py was on in it (started without it?):\n{stderr[-2000:]}")
    return [line[len(ECHO):] for line in lines if line.startswith(ECHO)]


if __name__ == "__main__":
    import net_guard     # this file again, by the name every other module imports it by (its folder is sys.path[0])

    net_guard.run_child(sys.argv[1:])

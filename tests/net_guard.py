"""The run-time guard that keeps the tests on this PC (#121; AGENTS.md, Tests).

The suite is offline: every server a test starts listens on 127.0.0.1, and every request a test makes goes there. While
this module is installed (tests/conftest.py installs it for the whole run, tests/english_left.py in the English scan's
child too) every step off loopback is refused before it happens, whoever takes it: a test, a helper, a server's thread or
the app code a test runs.

- A name lookup (``socket.getaddrinfo``, ``gethostbyname``, ``gethostbyname_ex``) raises ``socket.gaierror``, a reverse
  one (``gethostbyaddr``) ``socket.herror``. ``socket.create_connection``, and so ``http.client`` and ``urllib``, looks
  the name up first, so a request is refused at its lookup.
- A connection (``socket.socket.connect``) raises ``ConnectionRefusedError``; ``connect_ex`` returns ``ECONNREFUSED``.
- A datagram (``sendto``) raises ``PermissionError``, and so does a bind to any address but loopback's: ``""``,
  ``0.0.0.0`` and ``::`` too (a port open to the network also asks for the firewall).
- ``webbrowser.open``, ``open_new`` and ``open_new_tab`` of a page whose host is not loopback open nothing and return
  False.
- Proxies are off (``urllib.request.getproxies`` answers ``{}``), so a proxy set on this PC, on loopback or not, never
  carries a request out, and a refused request names its own host.

Loopback is 127.0.0.0/8, ``::1``, ``localhost`` and a lookup with no host. Only IPv4 and IPv6 sockets are judged.

Each refusal is also recorded in ``violations``: "tests/test_x.py:12: a name lookup of 'example.com'", the first frame
outside the socket machinery and this module. conftest.py turns a refusal into a failure of the test that was running, since
the code under test may swallow the error (the supporters list turns any failure into a 200 that holds the reason).

What it cannot see: other processes (node, a browser, WebView2, a Python child that does not install it; every dev server a
test or probe starts on the command line passes ``--offline`` instead, which tests/test_devserver.py holds), asyncio's
proactor connecting a numeric address (no code here does), ``webbrowser.get(...).open`` and a page opened through the shell.
"""
from __future__ import annotations

import contextlib
import errno
import ipaddress
import socket
import traceback
import types
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

# One line per refusal, in order.
violations: list[str] = []

_REPO = Path(__file__).resolve().parent.parent.as_posix().lower() + "/"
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
    "connect": socket.socket.connect, "connect_ex": socket.socket.connect_ex, "sendto": socket.socket.sendto,
    "bind": socket.socket.bind,
    "open": webbrowser.open, "open_new": webbrowser.open_new, "open_new_tab": webbrowser.open_new_tab,
    "getproxies": urllib.request.getproxies,
})
_real: dict[str, Callable[..., Any]] = {name: call for name, call in _originals.items() if name != "getproxies"}
_installed = False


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


def _where() -> str:
    """The first frame of the caller that is not the socket machinery or this module, relative to the repo when inside it."""
    for frame in reversed(traceback.extract_stack()):
        name = frame.filename.replace("\\", "/")
        lowered = name.lower()
        if lowered.endswith(_MACHINERY_FILES) or any(part in lowered for part in _MACHINERY_FOLDERS):
            continue
        return f"{name[len(_REPO):] if lowered.startswith(_REPO) else name}:{frame.lineno}"
    return "?"


def _refuse(what: str) -> str:
    message = f"{_where()}: {what}"
    violations.append(message)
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


def no_proxies() -> dict[str, str]:
    """urllib.request.getproxies while the guard is installed: no proxy, whatever this PC has set."""
    return {}


_WRAPPERS: dict[str, tuple[Any, str, Callable[..., Any]]] = {
    "getaddrinfo": (socket, "getaddrinfo", getaddrinfo), "gethostbyname": (socket, "gethostbyname", gethostbyname),
    "gethostbyname_ex": (socket, "gethostbyname_ex", gethostbyname_ex),
    "gethostbyaddr": (socket, "gethostbyaddr", gethostbyaddr),
    "connect": (socket.socket, "connect", connect), "connect_ex": (socket.socket, "connect_ex", connect_ex),
    "sendto": (socket.socket, "sendto", sendto), "bind": (socket.socket, "bind", bind),
    "open": (webbrowser, "open", open_page), "open_new": (webbrowser, "open_new", open_page_new),
    "open_new_tab": (webbrowser, "open_new_tab", open_page_new_tab),
    "getproxies": (urllib.request, "getproxies", no_proxies),
}


# ── Installing ───────────────────────────────────────────────────────────────────────────────────────────────────────

def install() -> None:
    """Start refusing every step off loopback, and turn proxies off. Safe to repeat."""
    global _installed
    if _installed:
        return
    for owner, name, wrapper in _WRAPPERS.values():
        setattr(owner, name, wrapper)
    urllib.request._opener = None        # type: ignore[attr-defined]   # urlopen's default opener is built again, with no proxy
    _installed = True


def uninstall() -> None:
    global _installed
    if not _installed:
        return
    for key, (owner, name, _wrapper) in _WRAPPERS.items():
        setattr(owner, name, _originals[key])
    urllib.request._opener = None        # type: ignore[attr-defined]
    _installed = False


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
    """For the tests of this guard: the refusals inside the block are handed back and do not count against the test."""
    start = len(violations)
    caught: list[str] = []
    try:
        yield caught
    finally:
        caught.extend(violations[start:])
        del violations[start:]

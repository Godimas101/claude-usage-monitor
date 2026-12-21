"""The app's languages: which one to show, its format tag and clock, and the catalogs of text (#87, epic #49).

Chris's rule (2026-11-21): English by default, plus French, Spanish and Turkish. The app follows the Windows display
language when it is one the app offers, and falls back to English. ``OFFERED`` holds the languages it offers: all four since
#107. A language joins it once its draft is whole and its checks pass in every theme (#108), and is fixed from feedback
after (Chris, 2026-11-21); until then Windows' language can never pick its half-done catalog.

No UI imports. Windows is read through a small reader object, so everything here is pure under test: the resolver,
the format tag and the clock take what Windows said as arguments, and ``LocaleSource`` takes the reader it uses. The
formats themselves are usage_monitor/formats.py and letter case usage_monitor/casing.py (#91).

Catalogs are JSON files in ``webui/i18n`` (``<lang>.json``), shared with the dashboard, which gets them through the
local server (``/static/i18n/<lang>.js``, built from the JSON); the widgets, the tray tooltip and the tray menu read
them through ``app_catalog`` (#93). ``en.json`` is the source of truth: a key missing from
another catalog shows its English text, and the lookup says so, so the caller can mark it as English (``lang="en"``)
and case it by English rules (a Turkish page would otherwise turn ``SESSION`` into ``SESSİON``).
"""
from __future__ import annotations

import ctypes
import functools
import json
import math
import os
import re
import sys
import threading
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from usage_monitor.log import get_logger

log = get_logger(__name__)

DEFAULT = "en"
LANGUAGES: tuple[str, ...] = ("en", "fr", "es", "tr")       # every catalog the app has
# The languages Windows' language or the setting may pick (#107). The change that adds one also moves its [Languages] entry in
# installer.iss into the release build (#103; tests/test_installer_words.py): CONTRIBUTING.md, "Add a language".
OFFERED: tuple[str, ...] = ("en", "fr", "es", "tr")
# Only Windows' first preferred language counts (#86's default). Setup reads Windows' display language, the same one
# unless the first is not yet applied or has no display pack (#103, #108). True takes the first offered language
# anywhere in Windows' list instead (#86's other choice).
WALK_DISPLAY_LANGUAGES = False
SETTING_VALUES: tuple[str, ...] = ("system", *LANGUAGES)
# The app's own pseudo-locale (#89): en.json with accented look-alikes, longer and bracketed, so English left over, a
# missing glyph and a cut end all show. For dev instances, frame dumps and tests only; never offered, never a setting.
PSEUDO = "pseudo"
DEV_LANGUAGES: tuple[str, ...] = (*LANGUAGES, PSEUDO)       # what a dev instance's USAGE_MONITOR_LANG may show
# The CLDR plural categories each catalog's plural entries use, exactly (the pseudo-locale takes English's).
PLURAL_CATEGORIES: Mapping[str, tuple[str, ...]] = {
    "en": ("one", "other"), "tr": ("one", "other"), "fr": ("one", "many", "other"), "es": ("one", "many", "other"),
}
# The commands the app shows. A catalog string never holds one: commands are placeholders, inserted as they are (#87).
COMMANDS: tuple[str, ...] = ("claude", "claude update", "/login", "/mcp", "/compact")
# pywebview's own rule for a Save dialog's filter labels (webview/util.py, parse_file_type), which raises on anything
# else: letters, digits and spaces, then " (*.ext)". Catalog keys ending in ".filter" are such labels.
FILE_FILTER = re.compile(r"^([\w ]+)\((\*(?:\.(?:\w+|\*))*(?:;\*(?:\.(?:\w+|\*))*)*)\)$")
# Each language named in itself, the way the Language setting lists them (never translated).
NAMES: Mapping[str, str] = {"en": "English", "fr": "Français", "es": "Español", "tr": "Türkçe"}
# The format each language uses when Windows' regional format is of another language (#86's default).
BASE_FORMATS: Mapping[str, str] = {"en": "en-US", "fr": "fr-FR", "es": "es-ES", "tr": "tr-TR"}
CATALOG_DIR = Path(__file__).resolve().parent / "webui" / "i18n"

DEV_INSTANCE_ENV = "USAGE_MONITOR_DEV_INSTANCE"
DEV_LANG_ENV = "USAGE_MONITOR_LANG"   # a dev instance only: shows a catalog language that is not offered yet
DEV_OFFER_ENV = "USAGE_MONITOR_OFFER"   # a dev instance only: offers catalog languages that are not offered yet (#115)

_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_PLACEHOLDER_SPLIT = re.compile(r"(\{[A-Za-z_][A-Za-z0-9_]*\})")
_KEY = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*(?:\.[a-z0-9]+(?:_[a-z0-9]+)*)+")     # dotted; "_" joins words in a part
_MARKUP = re.compile(r"<[A-Za-z/!?]|&(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#[xX][0-9A-Fa-f]+);")


def _command_pattern(command: str) -> str:
    """A command as a word of its own: not part of a name, a host or a path ("claude-usage", "claude.ai",
    "C:\\claude\\"). A bare "claude" is matched as written, so the product name "Claude" is not one; a command of
    several words ("claude update") is matched in any case, as a translator might capitalise it."""
    body = re.escape(command)
    if " " in command:
        body = f"(?i:{body})"
    return r"(?<![\w\-./\\])" + body + r"(?![\w\-/\\]|\.\w)"


_COMMAND = re.compile("|".join(_command_pattern(command) for command in COMMANDS))
_TAG = re.compile(r"^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$")


# ── Pure rules ────────────────────────────────────────────────────────────────

def primary(tag: Any) -> str:
    """The primary subtag of a BCP 47 tag, lower case: ``fr-CA`` → ``fr``. Anything that is not a tag gives ""."""
    if not isinstance(tag, str):
        return ""
    tag = tag.strip().replace("_", "-")
    if not _TAG.match(tag):
        return ""
    return tag.split("-", 1)[0].lower()


def resolve_system(preferred: Sequence[str], offered: Sequence[str] | None = None, *, walk: bool | None = None) -> str:
    """The language "System default" stands for: the first Windows display language when it is offered, else English.

    ``preferred`` is Windows' ordered display-language list. Only its first entry counts, the one the installer reads
    too, so the app and Setup agree. ``walk`` (the other choice on #86) takes the first offered language anywhere in
    the list instead. ``offered`` and ``walk`` default to ``OFFERED`` and ``WALK_DISPLAY_LANGUAGES``, read at call time,
    so a test (or the sign-off change) that sets them is seen everywhere."""
    offered = OFFERED if offered is None else offered
    walk = WALK_DISPLAY_LANGUAGES if walk is None else walk
    for tag in preferred if walk else list(preferred)[:1]:
        language = primary(tag)
        if language in offered:
            return language
    return DEFAULT


def resolve(setting: Any, preferred: Sequence[str], offered: Sequence[str] | None = None, *,
            dev_override: str | None = None, walk: bool | None = None) -> str:
    """The app's language. A dev instance's override wins (any catalog language, offered or not, or the pseudo-locale);
    then an explicit setting, if offered; anything else (``system``, an unknown value, a language not offered) follows
    Windows."""
    if dev_override in DEV_LANGUAGES:
        return str(dev_override)
    offered = OFFERED if offered is None else offered
    if isinstance(setting, str) and setting in offered:
        return setting
    return resolve_system(preferred, offered, walk=walk)


def format_tag(language: str, regional: str | None) -> str:
    """The format tag (dates, numbers, money) for ``language``. English keeps today's en-US (#86's default). French,
    Spanish and Turkish use Windows' regional format when it is of the same language (fr-CA, es-MX), else their base."""
    base = BASE_FORMATS.get(language, BASE_FORMATS[DEFAULT])
    if language == DEFAULT:
        return base
    if regional and primary(regional) == language:
        return regional.strip().replace("_", "-")
    return base


def clock_hours(language: str, short_time: str | None) -> int:
    """12 or 24. English keeps today's 12-hour clock (#86's default); French, Spanish and Turkish follow Windows' own
    short-time pattern (``H`` is a 24-hour hour, ``h`` a 12-hour one), so the strip matches the taskbar clock beside
    it, and fall back to their own 24-hour clock. The pseudo-locale keeps English's: #91 gave it English's formats with
    two changes, and the 12-hour clock is the longer."""
    if language in (DEFAULT, PSEUDO):
        return 12
    if short_time:
        pattern = re.sub(r"'[^']*'", "", short_time)            # quoted literal text is not a field
        if "H" in pattern:
            return 24
        if "h" in pattern:
            return 12
    return 24


def plural_category(language: str, count: float) -> str:
    """The CLDR plural category of ``count`` in ``language`` (CLDR 49 rules for the four languages): en and tr have
    one and other; fr and es have one, many and other. French counts 0 and 1, and 1.5, as one. A count that is not a
    finite number is "other", as Intl.PluralRules has it."""
    if isinstance(count, bool) or not isinstance(count, (int, float)) or not math.isfinite(count):
        return "other"
    n = abs(count)
    whole = int(n)
    integer = n == whole
    if language == "fr":
        if whole in (0, 1):
            return "one"
        return "many" if integer and whole != 0 and whole % 1_000_000 == 0 else "other"
    if language == "es":
        if n == 1:
            return "one"
        return "many" if integer and whole != 0 and whole % 1_000_000 == 0 else "other"
    # en and tr: "one" only for exactly 1 with no fraction shown (callers pass whole counts).
    return "one" if n == 1 else "other"


def fill(text: str, values: Mapping[str, Any] | None = None) -> str:
    """Put named values into ``{name}`` placeholders. An unknown placeholder is left as written."""
    if not values:
        return text
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)


# ── Windows ───────────────────────────────────────────────────────────────────

class WindowsLanguage(Protocol):
    """What the app reads from Windows. Each call may fail; a failure reads as "nothing known"."""

    def display_languages(self) -> list[str]: ...
    def regional_format(self) -> str | None: ...
    def short_time(self) -> str | None: ...


class NoWindows:
    """A reader that knows nothing: English, the base formats. For tests, tools and other platforms."""

    def display_languages(self) -> list[str]:
        return []

    def regional_format(self) -> str | None:
        return None

    def short_time(self) -> str | None:
        return None


class Win32Language:
    """The real reader, through kernel32. Never raises: a call that fails, by an error code or an exception, reads as
    nothing (the app shows English), and the first failure of each call is logged as a warning.

    It reads the display languages, never ``locale.getlocale()`` or ``getdefaultlocale()``: those report the regional
    format, which "is not a language itself" (Microsoft's NLS terminology)."""

    MUI_LANGUAGE_NAME = 0x8
    LOCALE_SSHORTTIME = 0x79
    LOCALE_NAME_MAX_LENGTH = 85

    def __init__(self) -> None:
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._preferred = kernel32.GetUserPreferredUILanguages
        self._preferred.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.ULONG), wintypes.LPWSTR,
                                    ctypes.POINTER(wintypes.ULONG)]
        self._preferred.restype = wintypes.BOOL
        self._default_ui = kernel32.GetUserDefaultUILanguage
        self._default_ui.argtypes = []
        self._default_ui.restype = wintypes.WORD
        self._lcid_name = kernel32.LCIDToLocaleName
        self._lcid_name.argtypes = [wintypes.DWORD, wintypes.LPWSTR, ctypes.c_int, wintypes.DWORD]
        self._lcid_name.restype = ctypes.c_int
        self._locale_name = kernel32.GetUserDefaultLocaleName
        self._locale_name.argtypes = [wintypes.LPWSTR, ctypes.c_int]
        self._locale_name.restype = ctypes.c_int
        self._locale_info = kernel32.GetLocaleInfoEx
        self._locale_info.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.LPWSTR, ctypes.c_int]
        self._locale_info.restype = ctypes.c_int
        self._failed: set[str] = set()

    def _failure(self, call: str, reason: str) -> None:
        if call not in self._failed:
            self._failed.add(call)
            log.warning("Windows %s unreadable (%s); the default stands in", call, reason)

    @staticmethod
    def _error() -> str:
        return f"error {ctypes.get_last_error()}"

    def display_languages(self) -> list[str]:
        from ctypes import wintypes
        try:
            count, size = wintypes.ULONG(0), wintypes.ULONG(0)
            if self._preferred(self.MUI_LANGUAGE_NAME, ctypes.byref(count), None, ctypes.byref(size)) and size.value:
                buffer = ctypes.create_unicode_buffer(size.value)
                if self._preferred(self.MUI_LANGUAGE_NAME, ctypes.byref(count), buffer, ctypes.byref(size)):
                    names = [name for name in buffer[:size.value].split("\x00") if name]
                    if names:
                        return names
            names = self._default_ui_language()
            if not names:
                self._failure("display languages", self._error())
            return names
        except (OSError, ValueError) as exc:
            self._failure("display languages", type(exc).__name__)
            return []

    def _default_ui_language(self) -> list[str]:
        lcid = self._default_ui()
        buffer = ctypes.create_unicode_buffer(self.LOCALE_NAME_MAX_LENGTH)
        if lcid and self._lcid_name(lcid, buffer, len(buffer), 0) > 0 and buffer.value:
            return [buffer.value]
        return []

    def regional_format(self) -> str | None:
        try:
            buffer = ctypes.create_unicode_buffer(self.LOCALE_NAME_MAX_LENGTH)
            if self._locale_name(buffer, len(buffer)) <= 0:
                self._failure("regional format", self._error())
                return None
            return buffer.value or None
        except (OSError, ValueError) as exc:
            self._failure("regional format", type(exc).__name__)
            return None

    def short_time(self) -> str | None:
        try:
            buffer = ctypes.create_unicode_buffer(80)
            # None is LOCALE_NAME_USER_DEFAULT: the user's own setting, with any change they made to the format.
            if self._locale_info(None, self.LOCALE_SSHORTTIME, buffer, len(buffer)) <= 0:
                self._failure("short time", self._error())
                return None
            return buffer.value or None
        except (OSError, ValueError) as exc:
            self._failure("short time", type(exc).__name__)
            return None


def windows_reader() -> WindowsLanguage:
    """The reader for this platform: kernel32 on Windows, ``NoWindows`` elsewhere or when kernel32 cannot be bound."""
    if sys.platform != "win32":
        return NoWindows()
    try:
        return Win32Language()
    except (OSError, AttributeError) as exc:
        log.warning("Windows language calls unavailable (%s); using English", type(exc).__name__)
        return NoWindows()


class LazyWindows:
    """The app's reader: ``windows_reader()``, made on first use rather than when the app is built, so the log is set
    up by then and a reader that cannot bind kernel32 says so in it."""

    def __init__(self) -> None:
        self._reader: WindowsLanguage | None = None
        self._lock = threading.Lock()

    def _get(self) -> WindowsLanguage:
        with self._lock:
            if self._reader is None:
                self._reader = windows_reader()
            return self._reader

    def display_languages(self) -> list[str]:
        return self._get().display_languages()

    def regional_format(self) -> str | None:
        return self._get().regional_format()

    def short_time(self) -> str | None:
        return self._get().short_time()


# ── The locale ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Locale:
    """What the app shows text and formats in. ``system`` is what "System default" resolves to, so Settings can
    name it even while another language is chosen."""

    setting: str
    language: str
    system: str
    format: str
    clock: int
    offered: tuple[str, ...]

    def as_json(self) -> dict[str, Any]:
        return {"setting": self.setting, "language": self.language, "system": self.system, "format": self.format,
                "clock": self.clock, "offered": list(self.offered)}


ENGLISH = Locale(setting="system", language=DEFAULT, system=DEFAULT, format=BASE_FORMATS[DEFAULT], clock=12,
                 offered=OFFERED)


def setting_value(value: Any) -> str:
    """The stored ``language`` setting as the app reads it: anything that is not a known value reads as ``system``."""
    return value if isinstance(value, str) and value in SETTING_VALUES else "system"


def dev_override(env: Mapping[str, str]) -> str | None:
    """``USAGE_MONITOR_LANG``, honoured only in a dev instance (``USAGE_MONITOR_DEV_INSTANCE=1``)."""
    if env.get(DEV_INSTANCE_ENV) != "1":
        return None
    value = (env.get(DEV_LANG_ENV) or "").strip().lower()
    return value or None


def dev_offered(env: Mapping[str, str], *, frozen: bool | None = None) -> tuple[str, ...] | None:
    """``USAGE_MONITOR_OFFER=fr,es,tr`` (#115): English and those catalog languages are offered, in that process, so a
    language change and its trial can be tried before a language is offered; ``en`` offers English alone, as before #107
    (Settings then has no Language row, as the records of English hold it). Honoured only in a dev instance
    (``USAGE_MONITOR_DEV_INSTANCE=1``) that is not the installed build (frozen); an id that is no catalog language is left
    out. None where it does not apply: OFFERED stands. Unlike USAGE_MONITOR_LANG it shows nothing by itself: the setting
    still decides, and USAGE_MONITOR_LANG would win over it, so the two are not set together."""
    if env.get(DEV_INSTANCE_ENV) != "1" or (bool(getattr(sys, "frozen", False)) if frozen is None else frozen):
        return None
    asked = {part.strip().lower() for part in (env.get(DEV_OFFER_ENV) or "").split(",")}
    extra = tuple(language for language in LANGUAGES if language != DEFAULT and language in asked)
    return (DEFAULT, *extra) if extra or DEFAULT in asked else None


def build_locale(setting: Any, windows: WindowsLanguage, *, regional: str | None = None,
                 short_time: str | None = None, preferred: Sequence[str] | None = None,
                 offered: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> Locale:
    """The locale for ``setting``, from what Windows says (``preferred``, ``regional`` and ``short_time`` are read
    from ``windows`` when not given). A stored language that is not offered reads, and is reported, as ``system``:
    settings.json keeps it, so the release that offers it picks the choice up."""
    offered = tuple(OFFERED if offered is None else offered)
    stored = setting_value(setting)
    languages = list(preferred) if preferred is not None else windows.display_languages()
    system = resolve_system(languages, offered)
    language = resolve(stored, languages, offered, dev_override=dev_override(env or {}))
    region = regional if regional is not None else windows.regional_format()
    pattern = short_time if short_time is not None else windows.short_time()
    reported = stored if stored == "system" or stored in offered else "system"
    return Locale(setting=reported, language=language, system=system, format=format_tag(language, region),
                  clock=clock_hours(language, pattern), offered=offered)


def dev_locale(language: str) -> Locale:
    """What a dev instance shows for ``USAGE_MONITOR_LANG=language`` on a Windows that says nothing: the language, its
    base format tag and its own clock (24-hour for fr, es and tr; 12-hour for en and the pseudo-locale). The dev
    server's ``--lang`` gives the same. For tools that draw in a language without a Windows set to it (#93).
    ValueError for anything but a DEV_LANGUAGES id."""
    if language not in DEV_LANGUAGES:
        raise ValueError(f"no such language: {language!r} (one of {', '.join(DEV_LANGUAGES)})")
    return build_locale("system", NoWindows(), env={DEV_INSTANCE_ENV: "1", DEV_LANG_ENV: language})


class LocaleSource:
    """The app's current ``Locale``, from the ``language`` setting and Windows. Thread-safe; cheap to call.

    Windows is read on first use, not when the source is made, so the app's log is set up by then. The display
    languages are read once: changing them signs the user out, so a running app never sees a new one. The regional
    format and the clock are read again on ``refresh()``, which the app calls on WM_SETTINGCHANGE "intl". A reader that
    raises anything reads as nothing: the app runs in English rather than not at all. Without ``offered``, a dev
    instance's USAGE_MONITOR_OFFER (``dev_offered``), else OFFERED, says which languages are offered."""

    def __init__(self, read_setting: Callable[[], Any], *, windows: WindowsLanguage | None = None,
                 env: Mapping[str, str] | None = None, offered: Sequence[str] | None = None) -> None:
        self._read_setting = read_setting
        self._windows = windows if windows is not None else NoWindows()
        self._env = dict(env if env is not None else os.environ)
        self._offered = tuple(offered) if offered is not None else dev_offered(self._env)
        self._lock = threading.Lock()
        self._loaded = False
        self._preferred: list[str] = []
        self._regional: str | None = None
        self._short_time: str | None = None

    @staticmethod
    def _read(call: Callable[[], Any], fallback: Any) -> Any:
        try:
            return call()
        except Exception as exc:   # a reader is outside code: whatever it raises, the app shows English
            log.warning("language reader failed (%s); English stands in", type(exc).__name__)
            return fallback

    def _ensure(self) -> None:
        with self._lock:
            if self._loaded:
                return
            self._loaded = True
            self._preferred = [tag for tag in (self._read(self._windows.display_languages, []) or [])
                               if isinstance(tag, str)]
            self._regional = self._read(self._windows.regional_format, None)
            self._short_time = self._read(self._windows.short_time, None)

    def refresh(self) -> None:
        """Read the regional format and the clock again (the user changed them in Settings > Time & language)."""
        self._ensure()
        regional = self._read(self._windows.regional_format, None)
        short_time = self._read(self._windows.short_time, None)
        with self._lock:
            self._regional, self._short_time = regional, short_time

    def __call__(self) -> Locale:
        return self.for_setting(self._read_setting())

    def for_setting(self, value: Any) -> Locale:
        """The locale the ``language`` setting ``value`` would give now, with the Windows reads already made: the language
        trial asks it whether a change changes what is shown (#115)."""
        self._ensure()
        with self._lock:
            preferred, regional, short_time = list(self._preferred), self._regional, self._short_time
        return build_locale(value, self._windows, regional=regional or "", short_time=short_time or "",
                            preferred=preferred, offered=self._offered, env=self._env)


# ── Catalogs ──────────────────────────────────────────────────────────────────

def _read_catalog(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("catalog %s unreadable (%s); its keys show English", path.name, type(exc).__name__)
        return {}
    if not isinstance(data, dict):
        log.warning("catalog %s is not an object; its keys show English", path.name)
        return {}
    return {key: value for key, value in data.items() if not key.startswith("_")}   # "_comment" and the like


class Text(str):
    """Catalog text that knows the language it came from (English when the language's catalog lacks the key), so a
    caller that changes its case uses that language's rules, and marks it ``lang="en"`` where it is English.

    The language is the template's. A value filled in may have been cased by another language's rules: a scoped
    row's label (render.model.Row) holds its name in the model language's capitals inside English's words while that
    language lacks the key. Such a text is final, and nothing cases it again."""

    language: str = DEFAULT

    def __new__(cls, value: str, language: str = DEFAULT) -> "Text":
        text = super().__new__(cls, value)
        text.language = language
        return text


@dataclass(frozen=True)
class Found:
    """A catalog entry and the language it came from (English when the language's catalog lacks the key)."""

    value: Any
    language: str


class Catalog:
    """One language's text, with English behind it. Keys are dotted names; plural entries are objects keyed by the
    language's CLDR categories."""

    def __init__(self, language: str, own: Mapping[str, Any], english: Mapping[str, Any]) -> None:
        self.language = language
        self._own = dict(own)
        self._english = dict(english)
        self._missing: set[str] = set()

    def lookup(self, key: str) -> Found | None:
        if self.language != DEFAULT and key in self._own:
            return Found(self._own[key], self.language)
        if key in self._english:
            return Found(self._english[key], DEFAULT)
        return None

    def _missed(self, what: str, key: str) -> None:
        """Log a missing key once per catalog: the tray's tooltip is worded on every blink."""
        if key not in self._missing:
            self._missing.add(key)
            log.warning("catalog %s %r missing", what, key)

    def text(self, key: str, values: Mapping[str, Any] | None = None) -> Text:
        """The text for ``key`` with its placeholders filled; the key itself when no catalog has it (a bug, logged
        once). It carries the language it came from."""
        found = self.lookup(key)
        if found is None or not isinstance(found.value, str):
            self._missed("key", key)
            return Text(key, DEFAULT)
        return Text(fill(found.value, values), found.language)

    def plural(self, key: str, count: float, values: Mapping[str, Any] | None = None) -> Text:
        """The plural entry for ``count`` (``{count}`` is filled in too). The category is chosen by the language the
        entry came from, so an English fallback follows English rules."""
        found = self.lookup(key)
        if found is None or not isinstance(found.value, dict):
            self._missed("plural", key)
            return Text(key, DEFAULT)
        forms = found.value
        form = forms.get(plural_category(found.language, count)) or forms.get("other") or ""
        return Text(fill(str(form), {"count": count, **dict(values or {})}), found.language)

    def english(self) -> dict[str, Any]:
        return dict(self._english)

    def own(self) -> dict[str, Any]:
        return dict(self._own)


_PSEUDO_LETTERS = str.maketrans({
    "a": "á", "c": "ç", "e": "é", "g": "ğ", "i": "ı", "n": "ñ", "o": "ö", "s": "ş", "u": "ü", "y": "ý",
    "A": "Á", "C": "Ç", "E": "É", "G": "Ğ", "I": "İ", "N": "Ñ", "O": "Ö", "S": "Ş", "U": "Ü", "Y": "Ý",
})
_PSEUDO_PAD = "ıİğşéñ"


def pseudo_text(text: str) -> str:
    """``text`` in the pseudo-locale (#89): accented look-alikes (the Turkish İ ı ğ ş among them), about 40% longer,
    and bracketed, so English left over, a missing glyph and a cut end all show. Placeholders stay as written."""
    parts = _PLACEHOLDER_SPLIT.split(text)
    letters = sum(len(part) for part in parts[::2])
    pad = "".join(_PSEUDO_PAD[i % len(_PSEUDO_PAD)] for i in range(math.ceil(letters * 0.4)))
    body = "".join(part if i % 2 else part.translate(_PSEUDO_LETTERS) for i, part in enumerate(parts))
    return "[" + body + (" " + pad if pad else "") + "]"


def pseudo_filter(label: str) -> str:
    """A Save-dialog filter label (a key ending in ".filter") in the pseudo-locale, as pywebview still takes it (#102):
    its words' letters accented and padded as ``pseudo_text`` does, with no brackets, and the pattern as written. A label
    off the rule is ``pseudo_text``'s."""
    found = FILE_FILTER.match(label)
    if found is None:
        return pseudo_text(label)
    words = found.group(1).strip()
    pad = "".join(_PSEUDO_PAD[i % len(_PSEUDO_PAD)] for i in range(math.ceil(len(words) * 0.4)))
    return f"{words.translate(_PSEUDO_LETTERS)} {pad} ({found.group(2)})"


def pseudo_catalog(english: Mapping[str, Any]) -> dict[str, Any]:
    """en.json in the pseudo-locale: every string, and every plural form, through ``pseudo_text``; a Save-dialog filter
    label through ``pseudo_filter``."""
    return {key: ({form: pseudo_text(str(text)) for form, text in value.items()} if isinstance(value, dict)
                  else pseudo_filter(str(value)) if key.endswith(".filter") else pseudo_text(str(value)))
            for key, value in english.items()}


def load_catalog(language: str, directory: Path = CATALOG_DIR) -> Catalog:
    """The catalog for ``language`` (any catalog language, or the pseudo-locale), English behind it."""
    english = _read_catalog(directory / f"{DEFAULT}.json")
    if language == PSEUDO:
        return Catalog(PSEUDO, pseudo_catalog(english), english)
    own = english if language == DEFAULT else _read_catalog(directory / f"{language}.json")
    return Catalog(language if language in LANGUAGES else DEFAULT, own, english)


@functools.lru_cache(maxsize=None)
def app_catalog(language: str) -> Catalog:
    """The catalog the widgets, the tray tooltip and the tray menu read (#93): the shipped one, read once per language
    and process, since the tooltip is worded on every blink. A test that needs other text patches this function or
    calls ``app_catalog.cache_clear()``."""
    return load_catalog(language)


def page_script(language: str, directory: Path = CATALOG_DIR) -> str:
    """The catalog as the dashboard loads it (``/static/i18n/<lang>.js``): one script that sets ``MonitorI18n``.
    Built from the JSON on request, so each catalog exists once and the page's script-src stays 'self'. The format
    tag and the clock are not in it: they come with the locale (the ``monitor-locale`` meta and ``/api/state``)."""
    catalog = load_catalog(language, directory)
    payload = {
        "language": catalog.language,
        "strings": catalog.own() if catalog.language != DEFAULT else {},
        "fallback": catalog.english(),
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    # "</" can never end the script early: the JSON's own slashes are escaped where they could.
    return "window.MonitorI18n = " + body.replace("</", "<\\/") + ";\n"


# The words the looks' stylesheets draw with CSS content (#101), by key: each sheet writes `content: var(--nm-word-<name>)`,
# where <name> is the key after "page." with its dots as "-" (css_word_name). MARKS are #86's brand marks, kept as written
# in every language. Starbase's short title is the widget's own word (#66), widget.starbase.title.short, which a variant
# draws where its design writes USAGE (--nm-word-widget-starbase-title-short).
PAGE_CSS_WORDS: tuple[str, ...] = (
    "page.night_city.brand", "page.night_city.nav.top", "page.night_city.nav.bottom", "page.night_city.chip.warn",
    "page.night_city.chip.crit", "page.night_city.theme.active", "page.night_city.error.mark",
    "page.night_city.update.mark", "page.night_city.chart.waiting", "page.nostromo.chart.waiting",
    "widget.starbase.title.short",
)
PAGE_CSS_MARKS: frozenset[str] = frozenset({"page.night_city.brand", "page.night_city.nav.top", "page.night_city.nav.bottom"})


def css_word_name(key: str) -> str:
    """The custom property a stylesheet reads ``key``'s word from: "page.night_city.chip.warn" -> "--nm-word-night_city-chip-warn",
    and a key outside page.* whole: "widget.starbase.title.short" -> "--nm-word-widget-starbase-title-short"."""
    return "--nm-word-" + key.removeprefix("page.").replace(".", "-")


def _css_string(text: str) -> str:
    """``text`` as a CSS string: a backslash, a double quote and every control character escaped (a hex escape ends with
    a space, which the parser drops)."""
    out = []
    for ch in text:
        if ch in '\\"':
            out.append("\\" + ch)
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\{ord(ch):x} ")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def page_css(language: str, directory: Path = CATALOG_DIR) -> str:
    """The words the looks' stylesheets draw (#101) as the dashboard loads them (``/static/i18n/<lang>.css``): one rule of
    custom properties on :root, PAGE_CSS_WORDS's in the capitals of the language each comes from. These are the page's one
    set of capitals made in code, not by text-transform: a pseudo-element takes its host's language, so text-transform
    would case English standing in by the page's rules (a Turkish page's ACTİVE).
    A brand mark (PAGE_CSS_MARKS) is as written, in English's capitals. A word that is English standing in on another
    language's page is drawn and silent: its alt text is empty, and the page says its state another way (the field's
    aria-invalid and its error line, the theme button's pressed state, the banner's name, a held chart's aria-hidden) or,
    for the severity chip, in an element of its own marked lang="en" (app.js, sevWord)."""
    from usage_monitor import casing   # casing imports this module

    catalog = load_catalog(language, directory)
    rules = []
    for key in PAGE_CSS_WORDS:
        found = catalog.lookup(key)
        text = found.value if found is not None and isinstance(found.value, str) else ""
        if key in PAGE_CSS_MARKS:
            value = _css_string(casing.upper(text, DEFAULT))
        elif found is not None and found.language != catalog.language:
            value = _css_string(casing.upper(text, found.language)) + ' / ""'
        else:
            value = _css_string(casing.upper(text, catalog.language))
        rules.append(f"{css_word_name(key)}:{value};")
    return f"/* The words the looks' stylesheets draw, in {catalog.language} (#101) */\n:root{{{''.join(rules)}}}\n"


# ── The catalog check (#89) ───────────────────────────────────────────────────

@dataclass(frozen=True)
class CatalogReport:
    """What the check found in one catalog: ``errors`` always fail it; ``missing`` (keys en.json has and it lacks)
    fails only a language that is offered, and is a to-do list for one that is not."""

    language: str
    errors: tuple[str, ...]
    missing: tuple[str, ...]

    def failed(self, offered: Sequence[str] | None = None) -> bool:
        offered = OFFERED if offered is None else offered
        return bool(self.errors) or (self.language in offered and bool(self.missing))


def _text_errors(key: str, text: Any) -> list[str]:
    if not isinstance(text, str):
        return [f"{key}: not text"]
    errors = []
    if unicodedata.normalize("NFC", text) != text:
        errors.append(f"{key}: not NFC (the skins draw one character at a time)")
    if _MARKUP.search(text):
        errors.append(f"{key}: holds a tag or an entity (strings are plain text)")
    if _COMMAND.search(text):
        errors.append(f"{key}: holds a command (commands are placeholders)")
    if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) for name in re.findall(r"\{([^}]*)\}", text)):
        errors.append(f"{key}: a placeholder that is not a plain {{name}}")
    if re.search(r"[{}]", re.sub(r"\{[^{}]*\}", "", text)):
        errors.append(f"{key}: a brace that opens or closes no placeholder (placeholders are {{name}})")
    if key.endswith(".filter") and not FILE_FILTER.match(text):
        errors.append(f"{key}: not a Save-dialog filter pywebview takes (letters, digits, spaces, then (*.ext))")
    return errors


def _forms(value: Any) -> list[Any]:
    return list(value.values()) if isinstance(value, dict) else [value]


def _placeholders(value: Any) -> set[str]:
    return {name for form in _forms(value) if isinstance(form, str) for name in _PLACEHOLDER.findall(form)}


def _read_strictly(path: Path) -> tuple[dict[str, Any], list[str]]:
    """A catalog as the check reads it. The app shows English for a catalog it cannot read (``_read_catalog``); the
    check reports it instead: a file that is missing, unreadable, not a JSON object, or that gives a key twice."""
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        seen = [key for key, _ in items]
        twice.extend(sorted({key for key in seen if seen.count(key) > 1}))
        return dict(items)

    twice: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs)
    except FileNotFoundError:
        return {}, [f"{path.name}: missing"]
    except (OSError, ValueError) as exc:
        return {}, [f"{path.name}: unreadable ({type(exc).__name__}: {exc})"]
    if not isinstance(data, dict):
        return {}, [f"{path.name}: not a JSON object"]
    errors = [f"{key}: given twice in {path.name}" for key in twice]
    return {key: value for key, value in data.items() if not key.startswith("_")}, errors


def check_catalog(language: str, directory: Path = CATALOG_DIR) -> CatalogReport:
    """The catalog check (#89) for one catalog language: both files can be read; no key en.json lacks, and none given
    twice; keys are dotted names; strings are plain NFC text with plain {name} placeholders, no stray brace, no
    command and the same placeholders as English; plural entries use exactly the language's CLDR categories;
    Save-dialog filter labels pass pywebview's rule. The keys it lacks are listed apart (``CatalogReport.missing``)."""
    english, errors = _read_strictly(directory / f"{DEFAULT}.json")
    if language == DEFAULT:
        own = english
    else:
        own, own_errors = _read_strictly(directory / f"{language}.json")
        errors += own_errors
    categories = set(PLURAL_CATEGORIES.get(language, PLURAL_CATEGORIES[DEFAULT]))
    errors += [f"{key}: not in en.json" for key in sorted(set(own) - set(english))]
    for key in sorted(own):
        value = own[key]
        if not _KEY.fullmatch(key):
            errors.append(f"{key}: not a dotted name")
        if isinstance(value, dict):
            if set(value) != categories:
                errors.append(f"{key}: plural forms {sorted(value)}, not {sorted(categories)}")
        for form in _forms(value):
            errors.extend(_text_errors(key, form))
        if key in english and language != DEFAULT:
            if isinstance(value, dict) != isinstance(english[key], dict):
                errors.append(f"{key}: plural in one catalog and not in the other")
            elif _placeholders(value) != _placeholders(english[key]):
                errors.append(f"{key}: placeholders {sorted(_placeholders(value))}, English has "
                              f"{sorted(_placeholders(english[key]))}")
    missing = tuple(key for key in sorted(english) if key not in own)
    return CatalogReport(language=language, errors=tuple(dict.fromkeys(errors)), missing=missing)


def main(argv: Sequence[str] | None = None) -> int:
    """``python -m usage_monitor.i18n [--dir FOLDER]``: the catalog check for every catalog language. Exit 1 when one
    fails."""
    import argparse

    parser = argparse.ArgumentParser(prog="python -m usage_monitor.i18n",
                                     description="The catalog check (#89) for every catalog language.")
    parser.add_argument("--dir", type=Path, default=CATALOG_DIR, help="the catalog folder (default: the app's own)")
    args = parser.parse_args(argv)
    failed = False
    for language in LANGUAGES:
        report = check_catalog(language, args.dir)
        state = "offered" if language in OFFERED else "not offered"
        print(f"{language} ({state}): {len(report.errors)} errors, {len(report.missing)} keys missing")
        for error in report.errors:
            print(f"  error: {error}")
        if report.missing and language not in OFFERED:
            print(f"  to do: {', '.join(report.missing)}")
        failed = failed or report.failed()
    return 1 if failed else 0


if __name__ == "__main__":  # pragma: no cover - python -m usage_monitor.i18n
    raise SystemExit(main())

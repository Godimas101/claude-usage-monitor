"""The "no English left" scan (#89): the English the widgets draw and the dashboard shows under the pseudo-locale.
tests/test_english_left.py compares it with tests/fixtures/english_left.json, the English that the extraction
tickets (L8 #93 to L16 #101) have yet to move into the catalog. The record only shrinks: ``--record`` strikes what is
no longer English and refuses to add anything unless told to (``--allow-new``).

How English is told from the pseudo-locale. ``i18n.pseudo_text`` changes every a, c, e, g, i, n, o, s, u and y (and
their capitals) into a look-alike, pads the string and brackets it. So a word that still holds one of those letters as
plain ASCII was never made pseudo: it is English ("usage", "Café", "OFF"). A word with a look-alike letter and none of
those plain ones is pseudo; so is one whose only plain one is a capital I, the dotless ı in capitals (#98). A word
with neither ("PM", "MB") could be either: it counts as English only outside a bracketed pseudo string, which the scan
follows across the runs of text one block of the page holds (markup can split a string). Numbers are no words (a word has two ASCII letters in a row). Names are taken out of a run before it is judged:
the product name and #86's brand marks on both halves, and on the widgets the names the skins draw (SKIN_NAMES), since
a frame has no markup to mark them. On the dashboard, an element marked ``translate="no"``, or with a ``lang`` other
than the page's, is skipped with all inside it (``tName``, ``tPath`` and ``tCode`` in app.js mark names, paths and
commands so); an unmarked name, id or path is reported, for the ticket that words its card to mark. An entry is a run
of text as the page or the frame holds it, digits as "#" and spaces collapsed, so the same words with other figures are
one entry; the pseudo-locale's number shapes (#91: groups set off by U+202F, a U+00A0 before "%") are English's there,
and a digit, a plain space and "%" is a digit and "%" (a widget's wrap gives a glued U+00A0 back as a plain space).

The widgets: the frame dump (``render/dump.py``) at scale 1.0 in the pseudo-locale (a dev instance's, i18n.dev_locale),
every theme, variant, state, strip height and tray size, with nothing saved; the tray tooltip of each sample state, as
an installed monitor and as a dev instance show it; and the tray menu with every row shown (#93). Other scales draw the
same words. Text drawn on the dump's contact sheet (a developer's overview, not the widgets) is left out. Besides the
names, the widget half takes out the dev instance's "(dev)" mark and, as whole words, the pseudo-locale's format words
(its weekday names and AM/PM, English's since #91): they are formats, as numbers are. The widget half also reads every
toast and usage alert the tray can show in the pseudo-locale (#97: tests/toast_words.toast_sweep), each judged with the
data a toast holds taken out too (toast_names, toast_format_words): the names of the limits it words, the commands, the
currency codes and the release versions.

The dashboard: tests/english_scan.js runs the page (index.html, formats.js, the catalog, charts.js and app.js, from the
dev server) on a small DOM, for every scenario of the dev server under the pseudo-locale, in the passes PASSES lists:
every page and segment as an installed monitor and as a dev instance shows them, and in some scenarios every action
and control, the update banner, Settings during an update in each state of its run (#58), what each update button says
for every answer the monitor gives (#97), the reports' loading and failed states, and every change failing; and since
#98 the statuses no scenario shows (with the data layer's detail, STATUS_DETAILS), the link lost, the figures old after a
failed refresh and the Gates theme, on Overview and Limits, and since #99 on Cost & value, Efficiency and History too, with
every outcome of History's export (EXPORT_ANSWERS); since #100 the actions pass presses the theme picker's buttons too, and
the Gates pass opens Settings and About and presses Gates' own colours and modes. Since #101 the half also judges the words
the looks' stylesheets draw (i18n.page_css's sheet for the pseudo-locale) and every look's boot as drawn on a pseudo-locale
page (tests/page_words.js --boots, the nav decoration with it), night_city's matrix noise (night_city.js' CODES and
BOOT_NOISE, made-up hex) taken out as names (theme_words_english). Besides the names, the dashboard half takes out
the page's format words, as whole words (its weekday and month names and AM/PM, English's in the pseudo-locale since #91),
and the dev server's data names that the catalog's sentences hold (#98: a plan's name, a limit's scope), which a sentence
holds as plain text (a theme's entrance moves an element's own text). About's supporters list is the dev server's made-up
one (devserver.DEV_SUPPORTERS, #121), whose tiers and names are data, taken out as names too. The scan never leaves
127.0.0.1: it runs under tests/net_guard.py, which fails it on any step off loopback, and english_scan.js refuses a request
off its dev server.

Both halves run in a fresh Python with the time zone pinned (the dev server's clock and the page's are pinned too), so
a record made here matches one made on CI. In the plain run of the tests that Python refuses node, as the tests' own
process does (tests/node_guard.py, #135).

    python tests/english_left.py widgets       the widgets' English, as JSON: each entry and where it was first seen
    python tests/english_left.py dashboard     the dashboard's English, the same way (needs node)
    python tests/english_left.py --record [widgets|dashboard] [--allow-new]
                                               strike what is no longer English from tests/fixtures/english_left.json;
                                               --allow-new also adds what is (English reworded, or the dev server's data
                                               changed: new English text goes through the catalog instead)
"""
from __future__ import annotations

import html.parser
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import net_guard  # noqa: E402   (tests/, beside this file: on sys.path as a script and under pytest)
import node_guard  # noqa: E402
import update_check  # noqa: E402
from usage_monitor import i18n  # noqa: E402
from usage_monitor.data import details  # noqa: E402

RECORD = Path(__file__).resolve().parent / "fixtures" / "english_left.json"
SCAN_JS = Path(__file__).resolve().parent / "english_scan.js"
WEBUI = REPO / "usage_monitor" / "webui"
PINNED_TZ = "UTC0"           # the C runtime's spelling, as tests/frame_digests.py pins it
NODE_TZ = "UTC"              # node's (ICU's) spelling of the same zone
SCAN_NOW = datetime(2026, 11, 18, 20, 0, tzinfo=timezone.utc)     # the dev server's clock and the page's, every run
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HALVES = ("widgets", "dashboard")

# The look-alikes pseudo_text writes, and the plain letters it never leaves plain.
PSEUDO_LETTERS = frozenset(i18n.pseudo_text(string.ascii_letters)) - frozenset(string.ascii_letters + "[] ")
MAPPED_LETTERS = frozenset(ch for ch in string.ascii_letters if i18n.pseudo_text(ch)[1] != ch)
# The marks a cut ends with: the ellipsis, and Night City's three dots (its own mark, kept by #95).
CUT_MARKS: tuple[str, ...] = ("…", "...")
PRODUCT = "Claude Usage Monitor"
# #86's brand marks, kept as written. The dashboard header writes its mark in two pieces, the product's name and
# "// Onboard Computer" (shell.brand.mark), in natural case since #101 (nostromo and night_city set capitals by CSS), and
# nostromo's boot writes it whole on its first line (page.nostromo.boot.mark). night_city's NC//USAGE and Usage // Monitor
# are catalog words since #101 (page.night_city.brand, .nav.*), which the pseudo-locale makes pseudo as it does every word.
DASHBOARD_MARKS: tuple[str, ...] = ("Claude Usage Monitor", "// Onboard Computer", "Claude Usage Monitor  //  Onboard Computer")
WIDGET_MARKS: tuple[str, ...] = ("CLAUDE//USAGE", "Claude usage")          # Night City's widget, Gates' widget
DEV_MARK = "(dev)"          # a dev instance's tray tooltip ends with it (app.DEV_MARK): a developer's mark, not a word
ATTRIBUTES = ("aria-label", "title", "data-tip", "placeholder", "alt")
# The dev server's scenarios each pass runs in (english_scan.js says what a pass does). Every scenario is seen as an
# installed monitor and as a dev instance; the actions in the scenarios that have their own (the sign-in help, the
# guard); the rest in "normal".
EVERY_SCENARIO = ("installed", "dev")
# The states of a running update that Settings shows (#58): one update-run pass each, in "normal".
UPDATE_RUNS: tuple[str, ...] = ("downloading", "unknown", "connecting", "checking", "starting", "restarting", "stalled",
                                *(f"failed-{code}" for code in update_check.REASONS))
# The monitor's answers to the update buttons (#97): one update-said pass each, in "normal".
UPDATE_SAID: tuple[str, ...] = ("found", "none", "unchecked", "error", "internal", "unavailable", "token", "http", "lost", "hang")
# The statuses the dev server's scenarios never show (#98): one status pass each, in "normal", with the detail the data
# layer sends for it, as /api/state does: its English (status_detail, details.english; the next try five minutes after the
# scan's moment, as the usage API's clock writes it) and its code and values (detail), which the page words (#102).
_NEXT_TRY = (SCAN_NOW + timedelta(minutes=5)).strftime("%H:%M:%S")
_STATUS_DETAIL_OF: dict[str, details.Detail] = {
    "offline": details.offline("timed_out").with_next_try(_NEXT_TRY),
    "rate_limited": details.Detail(details.RATE_LIMITED).with_next_try(_NEXT_TRY),
    "paused": details.Detail(details.PAUSED),
    "loading": details.Detail(details.LOADING),
}
STATUS_DETAILS: dict[str, str] = {code: details.english(detail) for code, detail in _STATUS_DETAIL_OF.items()}
STATUS_DETAIL_CODES: dict[str, dict[str, Any]] = {code: {"code": detail.code, "values": dict(detail.values)}
                                                  for code, detail in _STATUS_DETAIL_OF.items()}
# #98's passes besides the statuses: the link lost, the figures old, and the Gates theme (english_scan.js says what each does).
# Since #99 they and the status passes open Cost & value, Efficiency and History too; since #100 the Gates pass opens Settings
# and About as well and presses the theme picker's buttons.
LOOK_PASSES: tuple[str, ...] = ("link-lost", "reports-stale", "gates")
# History's export, every outcome (#99): one export pass each, in "normal" (english_scan.js's EXPORT_ANSWERS: the save dialog
# of the app's window, or the export route without one).
EXPORT_ANSWERS: tuple[str, ...] = ("preparing", "saved", "unnamed", "cancelled", "error", "unknown", "throws", "downloaded", "http",
                                   "failed", "unreadable")
# English the export line shows as data (#99's decision 6), marked lang="en" translate="no" as a path is (tPath), so the scan
# skips it and the record never holds it: by pass, the browser's own words for a request that could not be made ("Failed to
# fetch", Chromium's and WebView2's) and the save dialog's error, Python's text (it has no code: #102 words a coded one). Held by
# test_the_statistics_passes_show_only_pseudo_and_102s.
DATA_ENGLISH: dict[str, str] = {"export:failed": "Failed to fetch",
                                "export:error": r"[Errno 13] Permission denied: 'C:\\Users\\demo\\x.csv'"}
PASSES: dict[str, tuple[str, ...]] = {
    "normal": (*EVERY_SCENARIO, "actions", "update", "update-self", "pending", "reports-503", "reports-501",
               "reports-failed", "lookups-failed", "posts-failed", *(f"update-run:{state}" for state in UPDATE_RUNS),
               *(f"update-said:{answer}" for answer in UPDATE_SAID), *(f"status:{code}" for code in STATUS_DETAILS),
               *LOOK_PASSES, *(f"export:{answer}" for answer in EXPORT_ANSWERS)),
    "no_login": (*EVERY_SCENARIO, "actions", "posts-failed"),
    "refused": (*EVERY_SCENARIO, "actions"),
    "stale": (*EVERY_SCENARIO, "actions"),
    "guard": (*EVERY_SCENARIO, "actions", "posts-failed"),
}
# The prompt after a language change (#115): one language-trial pass, in "normal" (english_scan.js says what it does). Its
# previous half is English's words, marked lang="en", which the scan skips: trial_previous_problems holds them.
TRIAL_PASSES: tuple[str, ...] = ("language-trial",)
PASSES["normal"] += TRIAL_PASSES
TRIAL_BUTTON_KEYS = {"trial-keep": "language.trial.keep", "trial-revert": "language.trial.revert"}


# ── Telling English from the pseudo-locale ───────────────────────────────────────────────────────────────────────

def _kind(word: str) -> str | None:
    """"pseudo", "english", "either" (no letter pseudo_text changes, so it reads the same both ways) or None (no word:
    fewer than two ASCII letters in a row). A plain capital I in a word with a look-alike is pseudo_text's dotless ı set
    in capitals (the page's FMT.upper and tUpper, #98: "[ÜPLIÑK LIVÉ …]"), which has no capital of its own outside
    Turkish: such a word is pseudo when I is its only plain letter of those pseudo_text changes."""
    plain = {ch for ch in word if ch in MAPPED_LETTERS}
    looks_alike = any(ch in PSEUDO_LETTERS for ch in word)
    if plain and not (looks_alike and plain == {"I"}):
        return "english" if re.search(r"[A-Za-z]{2}", word) else None
    if looks_alike:
        return "pseudo"
    return "either" if re.search(r"[A-Za-z]{2}", word) else None


def _english_runs(runs: Sequence[str], names: Iterable[str], format_words: Iterable[str] = ()) -> list[str]:
    """The runs of one block that hold English, as given. A word that reads the same both ways is English only outside
    a bracketed string with a pseudo word in it; the brackets are followed from run to run. A bracketed string that a
    run ends inside with an ellipsis, or Night City's three dots, was cut (#94's and #95's fits, CUT_MARKS): it is
    pseudo_text's, whose bracket opened it, even when the letters left ("[THR…", "[THR...") read the same both ways;
    and a name the cut ends inside is a name ("CLAUDE CO..." of "CLAUDE CODE", _cut_name). ``names`` are taken out wherever they stand, ``format_words`` only
    as whole words ("Mon" is no part of "Monthly")."""
    names = sorted(set(names), key=len, reverse=True)          # a longer name first: "Claude Code" before "Claude"
    words_out = sorted(set(format_words), key=len, reverse=True)
    as_words = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words_out)) + r")(?!\w)") if words_out else None
    spans: list[bool] = []                                     # for each bracketed string: has it a pseudo word?
    open_: list[int] = []
    words: list[list[tuple[str, tuple[int, ...]]]] = []
    for run in runs:
        rest = run
        for name in names:
            rest = rest.replace(name, " ")
        rest = _cut_name(rest, names)
        if as_words is not None:
            rest = as_words.sub(" ", rest)
        found = []
        for token in re.finditer(r"\[|\]|[^\s\[\]]+", rest):
            text = token.group(0)
            if text == "[":
                spans.append(False)
                open_.append(len(spans) - 1)
            elif text == "]":
                if open_:
                    open_.pop()
            elif re.fullmatch(r"\{[A-Za-z_][A-Za-z0-9_]*\}", text):
                continue                                       # a placeholder's name, not a word of the page
            else:
                kind = _kind(text)
                if kind == "pseudo":
                    for span in open_:
                        spans[span] = True
                if kind in ("english", "either"):
                    found.append((kind, tuple(open_)))
        if rest.rstrip().endswith(CUT_MARKS):
            for span in open_:                                 # cut inside its brackets
                spans[span] = True
        words.append(found)
    return [run for run, found in zip(runs, words)
            if any(kind == "english" or not any(spans[s] for s in inside) for kind, inside in found)]


def _cut_name(rest: str, names: Sequence[str]) -> str:
    """``rest`` with the start of a name taken out where a cut ends inside it: a run cut with a CUT_MARK whose last
    letters before the mark begin one of ``names`` at a word's start ("USE CLAUDE CO..." of CLAUDE CODE, which a
    Night City band cuts, #95). The longest such start goes; a run with no cut mark comes back as it was."""
    stripped = rest.rstrip()
    mark = next((mark for mark in CUT_MARKS if stripped.endswith(mark)), None)
    if mark is None:
        return rest
    body = stripped[:-len(mark)]
    starts = [name[:size] for name in names for size in range(1, len(name))
              if body.endswith(name[:size]) and (size == len(body) or not body[-size - 1].isalnum())]
    return body[:-len(max(starts, key=len))] + " " + mark if starts else rest


def entry(text: str) -> str:
    """A run of text as the record holds it: digits as "#", spaces collapsed. The pseudo-locale's number shapes fold to
    English's first (#91, D15 of its plan): a U+202F between digits is a ",", a U+00A0 before "%" is nothing, so a figure
    the page's formats write the pseudo way is the entry it always was. A plain space between a digit and "%" is
    nothing too: it is a U+00A0 that a widget's wrap gave back as a space (engine.wrap_words); English writes no space
    there (#93)."""
    text = re.sub(r"(?<=\d)\u202f(?=\d)", ",", text).replace("\u00a0%", "%")
    text = re.sub(r"(?<=\d) %", "%", text)
    return re.sub(r"\s+", " ", re.sub(r"\d", "#", text)).strip()


def english(texts: Iterable[str], names: Iterable[str] = (PRODUCT,), format_words: Iterable[str] = ()) -> set[str]:
    """The entries of the texts that hold English, each text judged on its own."""
    names, format_words = tuple(names), tuple(format_words)
    return {entry(text) for text in texts if _english_runs([text], names, format_words)}


# ── Reading the dashboard's markup ───────────────────────────────────────────────────────────────────────────────

_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"})
# Elements that sit inside a line of text, so a string the page split with them is still one block.
_INLINE = frozenset({"a", "abbr", "b", "bdi", "bdo", "br", "cite", "code", "data", "del", "dfn", "em", "font", "i", "img",
                     "input", "ins", "kbd", "label", "mark", "output", "q", "s", "samp", "small", "span", "strong", "sub",
                     "sup", "time", "tspan", "u", "var", "wbr"})
# The end tags HTML leaves out (the same rules as tests/mini_dom.js): a start tag closes an open element in its first
# set, unless an element in the second lies between.
_IMPLIED: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "li": (frozenset({"li"}), frozenset({"ul", "ol", "menu"})),
    "option": (frozenset({"option"}), frozenset({"select", "datalist", "optgroup"})),
    "optgroup": (frozenset({"optgroup", "option"}), frozenset({"select"})),
    "td": (frozenset({"td", "th"}), frozenset({"tr", "table"})),
    "th": (frozenset({"td", "th"}), frozenset({"tr", "table"})),
    "tr": (frozenset({"tr", "td", "th"}), frozenset({"table", "thead", "tbody", "tfoot"})),
    "thead": (frozenset({"thead", "tbody", "tfoot", "tr", "td", "th"}), frozenset({"table"})),
    "tbody": (frozenset({"thead", "tbody", "tfoot", "tr", "td", "th"}), frozenset({"table"})),
    "tfoot": (frozenset({"thead", "tbody", "tfoot", "tr", "td", "th"}), frozenset({"table"})),
    "dt": (frozenset({"dt", "dd"}), frozenset({"dl"})),
    "dd": (frozenset({"dt", "dd"}), frozenset({"dl"})),
}
_CLOSES_P = frozenset({"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset", "figcaption",
                       "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "main", "menu",
                       "nav", "ol", "p", "pre", "section", "table", "ul"})


def _primary(tag: str | None) -> str:
    return (tag or "").strip().split("-")[0].lower()


class _Blocks(html.parser.HTMLParser):
    """The runs of text and the ATTRIBUTES of some HTML, grouped in blocks (a run of inline content; each attribute is a
    block of its own), leaving out every element marked translate="no" or with a lang other than the page's, all inside
    it, scripts and styles. An empty lang is no language."""

    def __init__(self, page_lang: str | None) -> None:
        super().__init__(convert_charrefs=True)
        self.page_lang = _primary(page_lang) or None
        self.blocks: list[list[str]] = []
        self._runs: list[str] = []
        self._open: list[tuple[str, bool]] = []

    def _skipping(self) -> bool:
        return any(skip for _, skip in self._open)

    def _flush(self) -> None:
        if self._runs:
            self.blocks.append(self._runs)
            self._runs = []

    def _close_to(self, index: int) -> None:
        del self._open[index:]

    def _find(self, names: frozenset[str], stops: frozenset[str]) -> int:
        for index in range(len(self._open) - 1, -1, -1):
            tag = self._open[index][0]
            if tag in names:
                return index
            if tag in stops:
                return -1
        return -1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        rule = _IMPLIED.get(tag)
        if rule:
            found = self._find(*rule)
            if found >= 0:
                self._close_to(found)
        if tag in _CLOSES_P:
            found = self._find(frozenset({"p"}), frozenset({"button", "table", "ul", "ol", "li", "td", "th"}))
            if found >= 0:
                self._close_to(found)
        values = dict(attrs)
        lang = values.get("lang")
        own_lang = bool(_primary(lang)) and _primary(lang) != self.page_lang
        skip = values.get("translate") == "no" or own_lang or tag in ("script", "style")
        if tag not in _INLINE:
            self._flush()
        if not (skip or self._skipping()):
            for name in ATTRIBUTES:
                if values.get(name):
                    self.blocks.append([str(values[name])])
        if tag not in _VOID:
            self._open.append((tag, skip))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in _VOID and self._open and self._open[-1][0] == tag:
            self._open.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag not in _INLINE:
            self._flush()
        for index in range(len(self._open) - 1, -1, -1):
            if self._open[index][0] == tag:
                self._close_to(index)
                return

    def handle_data(self, data: str) -> None:
        if data.strip() and not self._skipping():
            self._runs.append(data.strip())

    def close(self) -> None:
        super().close()
        self._flush()


def html_blocks(markup: str, page_lang: str | None = None) -> list[list[str]]:
    """The blocks of runs of ``markup`` the scan reads, for a page in ``page_lang``."""
    parser = _Blocks(page_lang)
    parser.feed(markup)
    parser.close()
    return parser.blocks


def html_texts(markup: str, page_lang: str | None = None) -> list[str]:
    """Every run of text and attribute of ``markup`` the scan reads, in order."""
    return [run for block in html_blocks(markup, page_lang) for run in block]


def html_english(markup: str, page_lang: str | None, names: Iterable[str], format_words: Iterable[str] = ()) -> set[str]:
    names, format_words = tuple(names), tuple(format_words)
    return {entry(run) for block in html_blocks(markup, page_lang) for run in _english_runs(block, names, format_words)}


def page_language(shell: str) -> str | None:
    found = re.search(r'<html\b[^>]*\slang="([^"]*)"', shell)
    return found.group(1) if found else None


def scan_english(run: dict[str, Any], names: Iterable[str] | None = None,
                 format_words: Iterable[str] | None = None) -> dict[str, str]:
    """The English of one run of tests/english_scan.js (the page as the server sent it, then each snapshot's title and
    body), each entry with the pass and step it was first seen at. By default the product, #86's marks and the dev
    server's data names are taken out (dashboard_names), and the page's format words as whole words
    (dashboard_format_words)."""
    names = tuple((PRODUCT, *DASHBOARD_MARKS, *dashboard_names()) if names is None else names)
    format_words = tuple(dashboard_format_words() if format_words is None else format_words)
    lang = page_language(run["shell"])
    found: dict[str, str] = {}
    for text in html_english(run["shell"], lang, names, format_words):
        found.setdefault(text, "as served")
    for shot in run["snapshots"]:
        where = f"{shot['pass']}/{shot['step']}"
        for text in english([shot["title"]], names, format_words) | html_english(shot["body"], lang, names, format_words):
            found.setdefault(text, where)
    return found


def dashboard_format_words() -> tuple[str, ...]:
    """The page's format words in the pseudo-locale: the weekday and month names webui/formats.js writes for English (#91
    gives the pseudo-locale English's formats), in capitals as the page shows them and as written, AM and PM, and the word
    its English list joins the last item with ("X, Y and Z", #91; the guard's watched limits in a catalog sentence, #100). The
    scan cannot tell that join from one written in a script, so test_english_left.py holds the scripts to none (#100's review)."""
    source = (WEBUI / "formats.js").read_text(encoding="utf-8")
    names: list[str] = []
    for table, count in (("WEEKDAYS", 7), ("MONTHS", 12)):
        found = re.search(rf"var {table} = \[([^\]]*)\];", source)
        words = re.findall(r'"([A-Z]{3})"', found.group(1)) if found else []
        if len(words) != count:
            raise RuntimeError(f"webui/formats.js's {table} is not the {count} names the scan expects: {words}")
        names += words
    join = re.search(r'\+ " ([a-z]+) " \+ items\[items\.length - 1\]', source)
    if join is None:
        raise RuntimeError("webui/formats.js's English list join is not the one the scan expects")
    return tuple(dict.fromkeys([*names, *(name.title() for name in names), "AM", "PM", join.group(1)]))


def dashboard_names() -> tuple[str, ...]:
    """The dev server's data names that the page puts beside the catalog's words (#98), as given and in capitals: each
    scenario's plan name (ratio.note), where the sign-in names a subscription ("Unknown plan" is English the page words
    itself), each scoped limit's model or surface (limit.name.scoped, limits.meta.scoped), and the surfaces of the week's
    split (the Limits page's bar names them in its tips, "Chats: 12%"). Then the statistics pages' own (#99,
    dashboard_report_names), as given, and About's made-up supporters (#121, dashboard_supporter_names). And the languages'
    own names (i18n.NAMES), which Settings' Language row names System default's language with (#107)."""
    from usage_monitor.data.identity import scope_name
    from usage_monitor.ui import devserver

    found: list[str] = []
    for scenario in devserver.SCENARIOS:
        state = devserver.fake_state(scenario, SCAN_NOW)
        if state.plan is not None and state.plan.subscription_type is not None and state.plan.name:
            found.append(state.plan.name)
        for limit in state.usage.limits if state.usage is not None else []:
            name = scope_name(limit.scope_model, limit.scope_surface)
            if limit.kind == "weekly_scoped" and name:
                found.append(name)
        found += [row.name for row in state.usage.breakdown if row.name] if state.usage is not None else []
    return tuple(dict.fromkeys([*found, *(name.upper() for name in found), *dashboard_report_names(),
                                *dashboard_supporter_names(), *i18n.NAMES.values()]))


def dashboard_supporter_names() -> tuple[str, ...]:
    """The tiers and names of the dev server's made-up supporters list (devserver.DEV_SUPPORTERS, #121), as the server
    serves them (server._supporter_groups) and in capitals. About shows them as the list gives them: data, so the record
    holds none of them."""
    from usage_monitor.ui import devserver, server

    found = [name for group in server._supporter_groups(devserver.DEV_SUPPORTERS) for name in (group["tier"], *group["names"])
             if name]
    return tuple(dict.fromkeys([*found, *(name.upper() for name in found)]))


def dashboard_report_names() -> tuple[str, ...]:
    """The names the statistics pages (#99) put beside the catalog's words, from the dev server's invented history: the
    models by the names the reports give them (Opus 5.5), the model Cost & value counts apart (Haiku), the built-in tools
    and the MCP servers, the folders by name and by path, the session titles, the model with no price, and the effort levels,
    Claude Code's own setting values (#99's owner question 1: names, as written); and the words the page inserts as they
    are: the export's formats (CSV, JSON) and Claude Code's /compact. The report's own effort id "default" is not one of
    them: #102 words it."""
    from usage_monitor.data import analytics, pricing
    from usage_monitor.ui import devserver

    prices = pricing.Pricing.load()
    models = [model for model, _ in (*devserver._RECENT_MODELS, *devserver._OLDER_MODELS)] + [*devserver._SUBAGENT_MODELS,
                                                                                            *devserver._MONTH_MODELS]
    tools = [name for name, _ in devserver._TOOLS]
    folders = [folder for folder, _ in devserver._FOLDERS]
    unpriced = [model for scenario in devserver.SCENARIOS for model in devserver.fake_state(scenario, SCAN_NOW).unpriced_models]
    found = [*(prices.display_name(model) for model in models), "Haiku",
             *(name for name in tools if not name.startswith("mcp__")), *(name.split("__")[1] for name in tools if name.startswith("mcp__")),
             *(analytics.project_name(folder, folder) for folder in folders), *folders, *devserver._TITLES, *unpriced,
             *(effort for effort, _ in devserver._EFFORTS if effort), "CSV", "JSON", "/compact"]
    return tuple(dict.fromkeys(found))


# ── The widgets ──────────────────────────────────────────────────────────────────────────────────────────────────

def skin_names() -> tuple[str, ...]:
    """The names the skins draw: Claude Code (the sign-in hints name it), each scoped model of the sample states and the plan's
    name the sign-in gives (Overseer's band, #77), as given and in capitals."""
    from usage_monitor.render import dump

    states = [state for name in dump.DUMP_STATE_NAMES for state in [dump.sample_state(name)] if state is not None]
    models = {limit.scope_model for state in states if state.usage is not None for limit in state.usage.limits
              if limit.scope_model}
    models |= {state.plan.name for state in states if state.plan.subscription_type}
    return ("Claude Code", "CLAUDE CODE", *sorted(models), *sorted(model.upper() for model in models))


def widget_names() -> tuple[str, ...]:
    """What the widget half takes out of a run before judging it: the product, #86's widget marks, the dev mark and the
    names the skins draw."""
    return (PRODUCT, *WIDGET_MARKS, DEV_MARK, *skin_names())


def pseudo_format_words() -> tuple[str, ...]:
    """The pseudo-locale's format words: its weekday names and its AM and PM, as written and in capitals (the skins draw
    both), Gates' unit words of two letters or more as Gates writes them (its age's "min", #96), and the age's own word
    ("12 S AGO": model.format_age, which Starbase draws as it is). They are English's, since #91 gives the pseudo-locale
    English's formats. The widget half treats them as formats, as it treats
    numbers (#93); the dashboard half's record still lists the date names the page shows."""
    from usage_monitor import casing, formats
    from usage_monitor.render.model import format_age
    from usage_monitor.render.skins import gates

    locale = i18n.dev_locale(i18n.PSEUDO)
    words = [formats.weekday(day, locale) for day in range(7)]
    now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    words.append(format_age(now - timedelta(seconds=12), now, locale).split()[-1])
    words += [formats.clock(datetime(2026, 1, 1, hour), locale).split()[-1] for hour in (0, 12)]
    units = [unit for unit in (*gates.AGE_UNITS.values(), *gates.COUNTDOWN_UNITS.values()) if len(unit) >= 2]
    return tuple(dict.fromkeys([*words, *(casing.upper(word, locale.language) for word in words), *units]))


def toast_names() -> tuple[str, ...]:
    """What the widget half takes out of a toast before judging it, wherever it stands: the widget names, and the names
    the sweep puts in an alert's title, each as written and with its first letter in capitals (as the pseudo-locale
    writes one that starts a title): every model's and surface's name of tests/toast_words.sweep_shapes(), and the name
    of a kind no catalog has words for, from its code (identity text, #93 D4)."""
    from usage_monitor import casing
    from usage_monitor.data.identity import scope_name

    import toast_words

    found: list[str] = []
    for kind, label, model, surface in toast_words.sweep_shapes().values():
        for name in (model, scope_name(model, surface), kind.replace("_", " ") if label.strip() and kind not in (
                "session", "weekly_all", "weekly_scoped") else None):
            name = " ".join(str(name or "").split())
            if name:
                found += [name, casing.cased("{name}", "sentence", i18n.PSEUDO, name=name)]
    return tuple(dict.fromkeys([*widget_names(), *found]))


def toast_format_words() -> tuple[str, ...]:
    """What the widget half takes out of a toast as whole words: the pseudo-locale's format words, every command the
    app shows (i18n.COMMANDS: the note's /mcp), the currency codes the sweep's credits carry (written as the code is
    given, English's shapes put it after the amount), and the sweep's release versions, bare and after a "v"."""
    import toast_words

    codes = {currency for _used, _limit, currency in toast_words.SPENDS.values() if currency}
    versions = [text for version in toast_words.SWEEP_VERSIONS for text in (version, "v" + version)]
    return tuple(dict.fromkeys([*pseudo_format_words(), *i18n.COMMANDS, *sorted(codes), *versions]))


def _toasts() -> dict[str, str]:
    """Every toast the tray can show in the pseudo-locale (tests/toast_words.toast_sweep), each with its box."""
    import toast_words

    seen: dict[str, str] = {}
    for box, texts in toast_words.toast_sweep(i18n.PSEUDO).items():
        for text in texts:
            seen.setdefault(text, f"toast {box}")
    return seen


def _menu_labels(locale: i18n.Locale) -> list[str]:
    """The tray menu's labels in ``locale`` with every row shown: sessions waiting (one, then two) and an update on
    offer."""
    from usage_monitor import app

    def nothing() -> None:
        return None

    labels: list[str] = []
    for waiting in (1, 2):
        items = app.menu_items(floating_on=True, taskbar_on=True, guard_on=True, waiting=waiting,
                               update_version="2.1.0", open_dashboard=nothing, toggle_floating=nothing,
                               toggle_taskbar=nothing,
                               toggle_guard=nothing, resume_waiting=nothing, refresh=nothing, report_bug=nothing,
                               update=nothing, quit_app=nothing, locale=locale)
        labels += [item.label for item in items if not item.separator]
    return labels


def _drawn() -> dict[str, str]:
    """Every run of text the frame dump draws at scale 1.0 in the pseudo-locale, each sample state's tray tooltip there
    (plain and with the dev mark) and the tray menu's labels, each with where it was first drawn (in this process).
    Text reaches the frames through engine.Canvas.text_layer, gates' Ink.put, Starbase's Board.text, or Pillow's
    ImageDraw.text (a skin may draw with it directly); all four are listened to."""
    from PIL import ImageDraw

    from usage_monitor import app
    from usage_monitor.render import dump, engine
    from usage_monitor.render.skins import gates
    from usage_monitor.render.skins.starbase.common import Board

    pseudo = i18n.dev_locale(i18n.PSEUDO)
    seen: dict[str, str] = {}
    where = [""]
    state = [""]
    real = (engine.Canvas.text_layer, gates.Ink.put, ImageDraw.ImageDraw.text, dump._save, dump._contact_sheet,
            dump.sample_model, dump.get_skin, Board.text)

    def layer(self, text, *args, **kwargs):  # type: ignore[no-untyped-def]
        seen.setdefault(str(text), where[0])
        return real[0](self, text, *args, **kwargs)

    def put(self, text, *args, **kwargs):  # type: ignore[no-untyped-def]
        seen.setdefault(str(text), where[0])
        return real[1](self, text, *args, **kwargs)

    def draw(self, xy, text, *args, **kwargs):  # type: ignore[no-untyped-def]
        seen.setdefault(str(text), where[0])
        return real[2](self, xy, text, *args, **kwargs)

    def board(self, text, *args, **kwargs):  # type: ignore[no-untyped-def]
        seen.setdefault(str(text), where[0])
        return real[7](self, text, *args, **kwargs)

    def save(image, path, report):  # type: ignore[no-untyped-def]
        report.files += 1

    def model(name, *args, **kwargs):  # type: ignore[no-untyped-def]
        state[0] = name
        return real[5](name, *args, **kwargs)

    class Told:
        """A skin whose renders say what they draw: theme, variant, state and the frame's kind."""

        def __init__(self, skin: Any) -> None:
            self._skin = skin

        def __getattr__(self, name: str) -> Any:
            attr = getattr(self._skin, name)
            if not name.startswith("render_"):
                return attr

            def render(model, theme, variant, *args, **kwargs):  # type: ignore[no-untyped-def]
                where[0] = f"{theme.id}/{variant.id}/{state[0]} {name[len('render_'):]}"
                return attr(model, theme, variant, *args, **kwargs)
            return render

    engine.Canvas.text_layer, gates.Ink.put, ImageDraw.ImageDraw.text, Board.text = layer, put, draw, board
    dump._save, dump._contact_sheet = save, (lambda theme, skin, path, variant_filter=None, **_kwargs: path)
    dump.sample_model, dump.get_skin = model, (lambda theme_id: Told(real[6](theme_id)))
    try:
        with tempfile.TemporaryDirectory(prefix="english-left-") as folder:
            dump.dump_frames(folder, scales=(1.0,), locale=pseudo)
    finally:
        (engine.Canvas.text_layer, gates.Ink.put, ImageDraw.ImageDraw.text, dump._save, dump._contact_sheet,
         dump.sample_model, dump.get_skin, Board.text) = real
    for name in dump.DUMP_STATE_NAMES:
        model = dump.sample_model(name, locale=pseudo)
        for dev in (False, True):
            seen.setdefault(app.tray_tooltip(model, dev=dev), f"tray tooltip, state {name}" + (", dev" if dev else ""))
    for label in _menu_labels(pseudo):
        seen.setdefault(label, "tray menu")
    return seen


def _widgets_english() -> dict[str, str]:
    names, format_words = widget_names(), pseudo_format_words()
    found: dict[str, str] = {}
    for text, where in _drawn().items():
        for hit in english([text], names, format_words):
            found.setdefault(hit, where)
    names, format_words = toast_names(), toast_format_words()
    for text, where in _toasts().items():
        for hit in english([text], names, format_words):
            found.setdefault(hit, where)
    return dict(sorted(found.items()))


# ── The dashboard ────────────────────────────────────────────────────────────────────────────────────────────────

def scan_server(scenario: str, folder: Path) -> tuple[Any, Any]:
    """The dev server a scan runs against, not started: ``scenario`` under the pseudo-locale, its clock at SCAN_NOW, its
    settings under ``folder``, About's supporters list the made-up one (make_server's default, devserver.DEV_SUPPORTERS:
    never the network, #121)."""
    from usage_monitor.ui import devserver

    return devserver.make_server(scenario, 0, settings_dir=folder / scenario, lang=i18n.PSEUDO, clock=lambda: SCAN_NOW)


def scan_dashboard(scenario: str, passes: Sequence[str], folder: Path) -> dict[str, Any]:
    """One run of tests/english_scan.js: the dev server's ``scenario`` under the pseudo-locale (its settings under
    ``folder``), in ``passes`` (scan_server). Raises when the scan failed, the page met an error or wrote anything to the
    console, or anything in this process stepped off 127.0.0.1 meanwhile: tests/net_guard.py refuses it, and this installs
    the guard itself, since the scan's own Python (``--here``) has no conftest (#121)."""
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("node is not installed, so the dashboard cannot be scanned")
    net_guard.install()
    mark = len(net_guard.violations)
    server, settings = scan_server(scenario, folder)
    try:
        server.start()
        run = subprocess.run([node, str(SCAN_JS), str(WEBUI), server.url, str(int(SCAN_NOW.timestamp() * 1000)),
                              json.dumps(list(passes)), json.dumps(STATUS_DETAILS), json.dumps(STATUS_DETAIL_CODES)],
                             env={**os.environ, "TZ": NODE_TZ},
                             capture_output=True,
                             encoding="utf-8", timeout=1200, check=False, creationflags=NO_WINDOW)
    finally:
        server.stop()
        settings.close()
    if net_guard.violations[mark:]:
        raise RuntimeError(f"the English scan must not leave 127.0.0.1 (#121), and on the {scenario} scenario it tried to:\n"
                           + "\n".join(net_guard.violations[mark:]))
    if run.returncode or run.stderr.strip():
        raise RuntimeError(f"tests/english_scan.js failed on the {scenario} scenario (exit {run.returncode}):\n"
                           f"{run.stderr[-3000:]}")
    result: dict[str, Any] = json.loads(run.stdout)
    if result["problems"]:
        raise RuntimeError(f"the page met errors on the {scenario} scenario:\n" + "\n".join(result["problems"][:40]))
    trial = trial_previous_problems(result, passes)
    if trial:
        raise RuntimeError(f"the language prompt on the {scenario} scenario:\n" + "\n".join(trial[:40]))
    return result


def trial_previous_problems(result: dict[str, Any], passes: Sequence[str], english: dict[str, Any] | None = None) -> list[str]:
    """What is wrong with the language-trial pass's prompts (#115), as english_scan.js read them apart (``trials``): none read
    in a run with the pass; a step without the prompt's two halves (the page's, then the previous one); a previous half (the
    previous language is English) whose title and sentence are not en.json's words, the sentence's plural form not its
    count's, or the language's name in it not marked as a name (lang="en" translate="no"); a button whose second line is
    not en.json's word in lang="en". The scan reads the rest of the prompt for English as it reads the page."""
    english = english if english is not None else json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    trials = result.get("trials") or []
    problems = [] if trials or not set(TRIAL_PASSES) & set(passes) else ["the language-trial pass read no prompt"]
    for seen in trials:
        where = f"language-trial/{seen['step']}"
        previous = seen.get("previous") or {}
        if seen["halves"] != ["chosen", "previous"]:
            problems.append(f"{where}: the prompt's halves are {seen['halves']}")
            continue
        if previous["title"] != english["language.trial.title"]:
            problems.append(f"{where}: the previous half's title is {previous['title']!r}")
        name = previous.get("name") or {}
        count = re.search(r"\d+", previous["body"] or "")
        form = english["language.trial.body"]["one" if count and count.group() == "1" else "other"]
        want = form.replace("{language}", str(name.get("text"))).replace("{count}", count.group() if count else "?")
        if (name.get("lang"), name.get("translate")) != ("en", "no") or previous["body"] != want:
            problems.append(f"{where}: the previous half's sentence is {previous['body']!r} (its name {name}), not {want!r}")
        for button in seen["buttons"]:
            second = button["lines"][1:]
            if second != [{"text": english[TRIAL_BUTTON_KEYS[button["action"]]], "lang": "en"}]:
                problems.append(f"{where}: {button['action']}'s second line is {second}")
    return problems


def _dashboard_english() -> dict[str, str]:
    """Every scenario of the dev server under the pseudo-locale, in its passes, through tests/english_scan.js (in this
    process). Raises when the page met an error or wrote anything to the console."""
    from usage_monitor.ui import devserver

    found: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="english-left-") as folder:
        for scenario in devserver.SCENARIOS:
            result = scan_dashboard(scenario, PASSES.get(scenario, EVERY_SCENARIO), Path(folder))
            for text, where in scan_english(result).items():
                found.setdefault(text, f"{scenario}/{where}")
        for text, where in theme_words_english(Path(folder)).items():
            found.setdefault(text, where)
    return dict(sorted(found.items()))


# ── The looks' own words (#101) ──────────────────────────────────────────────────────────────────────────────────

def boot_noise() -> tuple[str, ...]:
    """night_city's made-up hex in its boot's code matrix and the sidebar's decoration (night_city.js' CODES and
    BOOT_NOISE): no words, taken out as names."""
    source = (WEBUI / "themes" / "night_city.js").read_text(encoding="utf-8")
    noise: list[str] = []
    for table in ("CODES", "BOOT_NOISE"):
        found = re.search(rf"var {table} = \[([^\]]*)\];", source)
        codes = re.findall(r'"([0-9A-F]{2})"', found.group(1)) if found else []
        if not codes:
            raise RuntimeError(f"webui/themes/night_city.js's {table} is not the hex the scan expects")
        noise += codes
    return tuple(dict.fromkeys(noise))


def css_words_english(sheet: str, names: Iterable[str] = (PRODUCT, *DASHBOARD_MARKS)) -> set[str]:
    """The English among the words a stylesheet of i18n.page_css draws: each custom property's strings (before an alt
    text's "/")."""
    texts = [re.sub(r"\\(.)", r"\1", value) for value in re.findall(r'--nm-word-[\w-]+:"((?:[^"\\]|\\.)*)"', sheet)]
    if not texts:
        raise RuntimeError("the words sheet holds no word the scan can read")
    return english(texts, names)


def theme_words_english(folder: Path) -> dict[str, str]:
    """The English the looks' own words show in the pseudo-locale (#101), each with where it was seen: the words sheet
    (i18n.page_css), and each look's boot and the nav decoration as tests/page_words.js --boots draws them on a pseudo-locale
    page (the catalog's own strings, English's as its fallback, as the dev server serves it), the product's name, the marks
    and night_city's matrix noise taken out. Raises when node is missing or a boot was not drawn."""
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("node is not installed, so the boots cannot be scanned")
    found = {text: "words sheet" for text in css_words_english(i18n.page_css(i18n.PSEUDO))}
    page = folder / "boots-pseudo.json"
    page.write_text(json.dumps({"locale": i18n.dev_locale(i18n.PSEUDO).as_json(),
                                "catalog": {"language": i18n.PSEUDO, "strings": i18n.load_catalog(i18n.PSEUDO).own(),
                                            "fallback": i18n.load_catalog(i18n.DEFAULT).english()}}), encoding="utf-8")
    run = subprocess.run([node, str(Path(__file__).resolve().parent / "page_words.js"), str(WEBUI), "--boots", "--catalog", str(page)],
                         env={**os.environ, "TZ": NODE_TZ}, capture_output=True, encoding="utf-8", timeout=300, check=False,
                         creationflags=NO_WINDOW)
    if run.returncode:
        raise RuntimeError(f"tests/page_words.js --boots failed:\n{run.stderr[-3000:]}")
    boots = json.loads(run.stdout)
    if boots["problems"] or not boots["boots"]:
        raise RuntimeError(f"the boots met problems: {boots['problems'][:20]}")
    names = (PRODUCT, *DASHBOARD_MARKS, *boot_noise())
    for look, boot in [*boots["boots"].items(), *boots.get("added", {}).items()]:       # #81: the boots added since the record
        for part, markup in (("boot", boot["markup"]), ("decoration", boot.get("deco", {}).get("markup", ""))):
            for text in html_english(markup, i18n.PSEUDO, names):
                found.setdefault(text, f"{part}/{look}")
    return found


# ── Running ──────────────────────────────────────────────────────────────────────────────────────────────────────

def _pinned(half: str) -> dict[str, str]:
    """``python tests/english_left.py --here HALF`` in a fresh Python with the time zone pinned, importing this repo. While
    tests/node_guard.py is on here (the plain run of the tests, #135) that Python refuses node too: what it refused is
    recorded here as well, so conftest.py fails the test that ran the scan, and the scan fails."""
    env = {name: value for name, value in os.environ.items() if name != node_guard.ENV}
    if node_guard.installed():
        env[node_guard.ENV] = "1"
    done = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--here", half], cwd=REPO,
                          env={**env, "TZ": PINNED_TZ, "PYTHONPATH": str(REPO)}, capture_output=True,
                          encoding="utf-8", timeout=2400, check=False, creationflags=NO_WINDOW)
    refused = node_guard.record_child(done.stderr or "")
    if refused:
        raise RuntimeError(f"the {half} scan's own Python tried to start node, and the plain run starts no node (only "
                           "USAGE_MONITOR_UI_TESTS=1 runs the tests that need it; gate the test with ui_only):\n  "
                           + "\n  ".join(refused))
    if done.returncode:
        raise RuntimeError(f"the {half} scan failed:\n{done.stderr[-3000:]}")
    return json.loads(done.stdout)


def widgets() -> dict[str, str]:
    """The widgets' English, each entry with where it was first drawn."""
    return _pinned("widgets")


def dashboard() -> dict[str, str]:
    """The dashboard's English, each entry with the scenario, pass and step it was first seen at."""
    return _pinned("dashboard")


def recorded() -> dict[str, list[str]]:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def record(halves: Sequence[str] = HALVES, allow_new: bool = False) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Rewrite the record for ``halves`` from a fresh scan: what is no longer English is struck. English the record
    lacks is added only with ``allow_new``; otherwise nothing is written. Returns (added, struck) for each half."""
    was = recorded() if RECORD.exists() else {half: [] for half in HALVES}
    now = {half: (widgets() if half == "widgets" else dashboard()) for half in halves}
    added = {half: sorted(set(now[half]) - set(was.get(half, []))) for half in halves}
    struck = {half: sorted(set(was.get(half, [])) - set(now[half])) for half in halves}
    if any(added.values()) and not allow_new:
        return added, struck
    fresh = {half: sorted(now[half]) if half in now else was[half] for half in HALVES}
    RECORD.write_text(json.dumps(fresh, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return added, struck


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--here" and argv[1] in HALVES:
        if os.environ.get(node_guard.ENV) == "1":                  # _pinned, while the plain run's guard is on (#135)
            sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]   # as _pinned reads it
            node_guard.install(echo=sys.stderr)
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        print(json.dumps(_widgets_english() if argv[1] == "widgets" else _dashboard_english(), ensure_ascii=False))
        return 0
    if len(argv) == 1 and argv[0] in HALVES:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        print(json.dumps(widgets() if argv[0] == "widgets" else dashboard(), ensure_ascii=False, indent=1))
        return 0
    if argv[:1] == ["--record"]:
        rest = argv[1:]
        allow_new = "--allow-new" in rest
        halves = [h for h in rest if h in HALVES] or list(HALVES)
        if set(rest) - set(HALVES) - {"--allow-new"}:
            print(__doc__)
            return 2
        added, struck = record(halves, allow_new)
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        for half in halves:
            print(f"{half}: {len(struck[half])} struck, {len(added[half])} new")
            for text in added[half]:
                print(f"  new: {text}")
        if any(added.values()) and not allow_new:
            print("Nothing written: the scan found English the record lacks. Put new text through the catalog; if the "
                  "English was only reworded, or the dev server's data changed, record with --allow-new.")
            return 1
        print(f"wrote {RECORD}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Static checks on the dashboard's web files: usage_monitor/webui (index.html, app.js, charts.js, the
theme files of all three themes).

No browser, no window, no server and no network: the files are read as text and checked against the
Python side they depend on (the statistics routes, the settings whitelist, the window names) and
against the rules the page has to keep (no inline handlers, no literal colours, no external addresses,
every figure explained, motion honoured). The one test that starts a process (node --check) is skipped
unless USAGE_MONITOR_UI_TESTS=1, like every test that starts a process.

The scripts themselves run under node, in tests/webui_checks.js: charts.js and app.js are loaded into a vm
context with a small fake DOM and window.__USAGE_MONITOR_TEST__ set, so app.js hands back its helpers (the test hook at its
end) and the tests below assert on what they return: escaping, the percent formats, the pace band, the model mix,
the currency of real money, the plan multiple, the health rows, the plan price, the card layout of every page before
any number has arrived, the update banner, the forecast line, the sign-in help and the pages of a PC with no Claude Code.
A syntax error, a lost x100 or an unescaped title fails there. Those tests start node, so they need USAGE_MONITOR_UI_TESTS=1 like every test that starts a
process (a test below holds each to its ui_only mark, #135); .github/workflows/tests.yml sets it for this file (and a test below checks that it does).

What these cannot show is how the page looks and behaves; that is checked by loading it in a browser
against the dev server (python -m usage_monitor.ui.devserver).
"""
from __future__ import annotations

import ast
import functools
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import unicodedata
import urllib.parse
from collections.abc import Callable
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

import added_themes
from usage_monitor import casing, cldr, formats, i18n, paths, themes
from usage_monitor.data import analytics, windows
from usage_monitor.render import model as widget_model
from usage_monitor.themes import colour
from usage_monitor.ui import dashboard, server

WEBUI = paths.resource_dir() / "usage_monitor" / "webui"
CHECKS_JS = Path(__file__).resolve().parent / "webui_checks.js"
WORKFLOW = paths.resource_dir() / ".github" / "workflows" / "tests.yml"
UI_TESTS = os.environ.get("USAGE_MONITOR_UI_TESTS") == "1"
ui_only = pytest.mark.skipif(not UI_TESTS, reason="needs USAGE_MONITOR_UI_TESTS=1 (starts a child process)")
# A child process of a test must not open a console window on the desktop of whoever runs the tests.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PAGES = ["overview", "limits", "cost", "efficiency", "history", "settings", "about"]
ALERT_KEYS = ["alerts_enabled", "alert_thresholds", "alert_on_threshold", "alert_on_reset",
              "alert_on_credits", "alert_quiet_hours"]


def read(name: str) -> str:
    return (WEBUI / name).read_text(encoding="utf-8")


APP = read("app.js")
CHARTS = read("charts.js")
INDEX = read("index.html")
CSS = read("themes/nostromo.css")
FX = read("themes/nostromo.js")
THEME_IDS = added_themes.with_file(".css")                 # the themes with a sheet: a new one is held from the day it lands
THEME_CSS = {theme_id: read(f"themes/{theme_id}.css") for theme_id in THEME_IDS}
THEME_JS = {theme_id: read(f"themes/{theme_id}.js") for theme_id in added_themes.with_file(".js")}
# Each theme's sheet, then its motion sheet where it has one.
THEME_SHEETS = [f"themes/{theme_id}{suffix}" for theme_id in THEME_IDS for suffix in (".css", ".motion.css")
                if theme_id in added_themes.with_file(suffix)]
ALL_SCRIPTS = {"app.js": APP, "charts.js": CHARTS, "formats.js": read("formats.js"),
               **{f"themes/{theme_id}.js": source for theme_id, source in THEME_JS.items()}}


def strip_comments(text: str) -> str:
    """The source without /* */ blocks and whole-line // comments (a // inside a string, as in a URL, stays)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def function_body(source: str, name: str) -> str:
    """The text of ``function name(...) { ... }``, found by counting braces outside string literals and comments."""
    start = source.index(f"function {name}(")
    depth, i, quote = 0, source.index("{", start), ""
    begin = i
    while i < len(source):
        ch = source[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif source.startswith("//", i):                  # a comment may hold an apostrophe or a brace
            i = source.index("\n", i)
        elif source.startswith("/*", i):
            i = source.index("*/", i) + 1
        elif ch in "\"'":
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return source[begin:i + 1]
        i += 1
    raise AssertionError(f"no end found for function {name}")


APP_CODE = APP[APP.index("(function () {"):]          # without the header comment
APP_DOC = APP[:APP.index("(function () {")]           # the markup contract for theme authors


def why_table() -> dict[str, str]:
    """Each figure's explanation by its id: app.js's WHY names the catalog key (#99), one literal key a line; the text is
    en.json's, its names filled in as the page fills them."""
    block = APP[APP.index("  var WHY = {"):APP.index("  var S = {")]
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    names = {"product": "Claude Code", "model": "Haiku", "command": "/compact"}
    rows = re.findall(r'^    "([a-z0-9-]+)": function \(\) \{ return tLine\("((?:cost|efficiency|history)\.why\.[a-z0-9_]+)"(?:, \{[^}]*\})?\); \},?$',
                      block, re.M)
    assert len(rows) == block.count("function ()"), "a line of WHY the scan cannot read"
    assert all(key.endswith(".why." + fid.replace("-", "_")) for fid, key in rows), rows
    return {fid: re.sub(r"\{(\w+)\}", lambda m: names[m.group(1)], english[key]) for fid, key in rows}


# ── The pages and the statistics they read ────────────────────────────────────────

def test_no_placeholder_pages_remain() -> None:
    assert "Phase 2" not in APP
    assert "futurePanel" not in APP
    assert "arrives with analytics" not in APP
    assert "nm-future" not in CSS and "nm-future" not in APP


def test_the_router_and_the_nav_name_the_same_pages() -> None:
    routed = re.findall(r'\{ key: "([a-z]+)" \}', APP)
    nav = re.findall(r'data-page="([a-z]+)"', INDEX)
    assert routed == PAGES
    assert nav == PAGES


def test_every_statistics_report_is_read_through_its_real_route() -> None:
    calls = re.findall(r'statEntry\("([a-z]+)"(?:, \{([^}]*)\})?\)', APP_CODE)
    names = {name for name, _ in calls}
    assert names <= set(server.ANALYTICS_NAMES)
    # sessions is not read: the cost report already carries the five costliest sessions of the week
    assert names == set(server.ANALYTICS_NAMES) - {"sessions"}
    assert "top_sessions_week" in APP_CODE
    for name, params in calls:
        asked = set(re.findall(r"(\w+):", params))
        assert asked <= set(server.REPORT_PARAMS[name]), f"{name} asks for {asked - set(server.REPORT_PARAMS[name])}"
    # the URL is built from the name, so a typo in a name cannot hide in a string
    assert '"/api/analytics/" + key' in APP_CODE


def test_the_windows_are_the_ones_the_server_knows() -> None:
    """The report windows are the server's, in its order, and each of their three tables (#99) gives every one of them its own
    literal key of the catalog: window.<id>.label, .segment and .phrase."""
    order = re.search(r"var WINDOW_ORDER = \[([^\]]*)\]", APP_CODE).group(1)
    assert tuple(re.findall(r'"(\w+)"', order)) == analytics.WINDOW_NAMES
    windows = [(name, name) for name in analytics.WINDOW_NAMES]
    seg = re.search(r"var WINDOW_SEG = \[(.*?)\n  \];", APP_CODE, re.S).group(1)
    assert re.findall(r'\["(\w+)", function \(\) \{ return tLine\("window\.(\w+)\.segment"\); \}\]', seg) == windows
    for table, part in (("WINDOW_LABEL", "label"), ("WINDOW_PHRASE", "phrase")):
        body = re.search(rf"var {table} = \{{(.*?)\}};", APP_CODE, re.S).group(1)
        assert re.findall(r'(\w+): function \(\) \{ return tLine\("window\.(\w+)\.' + part + r'"\); \}', body) == windows, table
    for name in analytics.WINDOW_NAMES:
        assert all(f"window.{name}.{part}" in ENGLISH_CATALOG for part in ("label", "segment", "phrase")), name


def test_export_goes_through_the_bridge_and_falls_back_to_the_route() -> None:
    assert "save_export" in APP_CODE
    assert "/api/export?format=" in APP_CODE
    assert "X-Monitor-Token" in APP_CODE
    assert set(re.findall(r'data-format="(\w+)"', APP_CODE)) == set(server.EXPORT_FORMATS)
    # the page names only the format, and its language for the dialog's labels (#102): no path goes to the bridge
    assert re.findall(r"save_export\(([^)]*)\)", APP_CODE) == ["fmt, I18N.language"]


def test_the_history_page_has_both_heatmaps_the_odometer_and_the_streaks() -> None:
    body = function_body(APP_CODE, "historyPage")
    for needle in ("CHARTS.calendar", "CHARTS.matrix", "odometerHTML", "streak-current", "streak-longest",
                   "busiest-day", "first-use", 'data-action="export"'):
        assert needle in body, needle
    # Monday first: English's names are formats.js's (#91), which app.js's WEEKDAYS_MON takes in the page's language
    assert "WEEKDAYS_MON" in APP_CODE and read("formats.js").count('"MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"') == 1


def test_money_is_labelled_apart_from_list_price_cost() -> None:
    """The one card of real money says so, and every other figure is API-equivalent at list prices; the Fast mode card says
    fast-mode use is paid from usage credits (#99: the words are the catalog's)."""
    cost = function_body(APP_CODE, "costPage")
    en = ENGLISH_CATALOG
    assert "is-real" in cost and 'tLine("limits.credits.meta")' in cost and en["limits.credits.meta"] == "real money"
    assert 'tHtml("cost.credits.only_real")' in cost and en["cost.credits.only_real"].endswith(" API-equivalent at list prices.")
    assert 'tLine("cost.fast.title")' in cost and en["cost.fast.title"] == "Fast mode"
    assert 'tLine("cost.fast.meta")' in cost and "usage credits" in en["cost.fast.meta"] and "usage credits" in en["cost.fast.note"]
    assert "fast.requests > 0" in cost           # the callout only when there is fast-mode use


# ── Settings ──────────────────────────────────────────────────────────────────────

def posted_setting_keys() -> set[str]:
    keys: set[str] = set()
    for pattern in (r'toggleRow\("([a-z_]+)"', r'selectRow\("([a-z_]+)"', r'capRow\("([a-z_]+)"', r'data-key="([a-z_]+)"',
                    r"saveSettings\(\{ ([a-z_]+):", r"patch = \{ ([a-z_]+):"):
        keys.update(re.findall(pattern, APP_CODE))
    return keys


def test_every_setting_the_page_posts_is_on_the_servers_whitelist() -> None:
    keys = posted_setting_keys()
    assert keys, "found no settings in the page"
    assert keys <= set(server.SETTING_SPECS), keys - set(server.SETTING_SPECS)
    assert set(ALERT_KEYS) <= keys
    assert {"plan_price_override", "billing_day"} <= keys


def test_the_retired_notifications_key_is_gone() -> None:
    assert "notifications_enabled" not in APP


def test_the_forms_apply_the_servers_own_limits() -> None:
    specs = server.SETTING_SPECS
    price = specs["plan_price_override"].check
    assert price(10_000) and not price(10_001) and not price(0) and price(0.01)
    assert re.search(r"value <= 0 \|\| value > PRICE_MAX", APP_CODE) and "var PRICE_MAX = 10000;" in APP_CODE  # the form refuses what the server would
    levels = specs["alert_thresholds"].check
    assert levels([1, 2, 3, 4, 5]) and not levels([1, 2, 3, 4, 5, 6]) and not levels([0]) and not levels([101])
    assert "levels.length >= LEVELS_MAX" in APP_CODE and re.search(r"\+raw < PERCENT_MIN \|\| \+raw > PERCENT_MAX", APP_CODE)
    assert "var LEVELS_MAX = 5;" in APP_CODE and "var PERCENT_MIN = 1;" in APP_CODE and "var PERCENT_MAX = 100;" in APP_CODE
    assert specs["billing_day"].check(31) and not specs["billing_day"].check(32)
    assert "{ length: 31 }" in APP_CODE
    quiet = specs["alert_quiet_hours"].check
    assert quiet({"start": "22:00", "end": "07:00"}) and not quiet({"start": "24:00", "end": "07:00"})
    assert r"/^\d\d:\d\d$/" in APP_CODE


def test_settings_errors_are_shown_inline_and_announced() -> None:
    assert 'role="alert"' in function_body(APP_CODE, "errLine")
    field_error = function_body(APP_CODE, "fieldError")
    assert "aria-invalid" in field_error
    for key in ("alert_thresholds", "alert_quiet_hours", "plan_price_override", "billing_day"):
        assert f'errLine("{key}")' in APP_CODE, key
    # a refusal from the server lands under the field, with the server's words
    assert "errorText(res)" in function_body(APP_CODE, "saveSettings")
    # a change that moves the numbers refetches them
    assert "invalidateStats" in function_body(APP_CODE, "saveSettings")


# ── Figures explain themselves ────────────────────────────────────────────────────

def test_every_figure_has_a_one_line_explanation() -> None:
    why = why_table()
    used = set(re.findall(r'(?:statTile|statBlock)\("([a-z0-9-]+)"', APP_CODE))
    assert used == set(why), (used - set(why), set(why) - used)
    assert len(used) >= 40
    for key, text in why.items():
        assert text[:1].isupper() and text.endswith("."), key
        assert 20 < len(text) <= 140, (key, len(text))
    assert len(set(why.values())) == len(why), "two figures share one explanation"


def test_a_stat_is_a_focusable_group_with_a_title_and_a_description() -> None:
    for name in ("statTile", "statBlock"):
        body = function_body(APP_CODE, name)
        for needle in ('role="group"', 'tabindex="0"', "title=", "aria-describedby=", "aria-labelledby=", "data-tip=", "nm-why nm-sr"):
            assert needle in body, (name, needle)


def test_the_one_tooltip_is_in_the_shell_and_wired() -> None:
    assert re.search(r'<div class="nm-tip" id="tip" role="tooltip" hidden></div>', INDEX)
    assert "CHARTS.bind(main, tipEl)" in APP_CODE
    bind = function_body(CHARTS, "bind")
    for needle in ("mouseover", "focusin", "focusout", "Escape", "data-tip", "aria-label", "keydown"):
        assert needle in bind, needle


# ── Hygiene the page depends on ───────────────────────────────────────────────────

@pytest.mark.parametrize("name", list(ALL_SCRIPTS))
def test_no_inline_handlers_or_dynamic_code(name: str) -> None:
    code = strip_comments(ALL_SCRIPTS[name])
    assert not re.search(r"""\bon[a-z]+\s*=\s*["']""", code), "an inline event handler (the CSP forbids it)"
    assert "eval(" not in code and "new Function" not in code and "javascript:" not in code
    assert "document.write" not in code
    assert not re.search(r"\b(console\.log|debugger)\b", code)
    assert not re.search(r"\b(TODO|FIXME|XXX)\b", ALL_SCRIPTS[name])


def test_index_html_is_the_shell_the_server_and_the_scripts_expect() -> None:
    assert INDEX.count('<meta name="monitor-token" content="">') == 1     # the server fills this in
    assert INDEX.count('<meta name="monitor-locale" content="">') == 1    # and this, the language (#87)
    assert INDEX.count('<html lang="en"') == 1                                # and the page's language
    scripts = re.findall(r'<script src="([^"]+)"', INDEX)
    # app.js last: it starts the page. The catalog before charts.js (the server names its language), so the first paint
    # has the text; only the formats (#91) and the motion layer before that, the formats first, so that any script after
    # them can use them.
    assert scripts[-3:] == ["/static/i18n/en.js", "/static/charts.js", "/static/app.js"]
    assert scripts[:-3] == ["/static/formats.js", "/static/motion.js"]
    assert not re.search(r"<script(?![^>]*\bsrc=)", INDEX), "an inline script (the CSP forbids it)"
    for needle in ('id="theme-css"', 'id="main"', 'id="menu"', 'id="variants"', 'id="refresh"', 'id="boot"'):
        assert needle in INDEX, needle


def test_the_pages_make_no_requests_beyond_the_monitor_and_the_about_links() -> None:
    links = re.search(r"var LINKS = \{(.*?)\};", APP_CODE, re.S).group(1)
    allowed = set(re.findall(r'"(https://[^"]+)"', links))
    # the repository, the bug form, Patreon, the guard's manual setup (docs/AGENT_HOOK.md), and the README section on using
    # Claude on the web or in the app, which the sign-in help links (#28)
    assert len(allowed) == 5
    # The install command the sign-in help shows for the user to run in PowerShell (#28). It is text in a code element: nothing
    # links, opens or fetches it (test_the_commands_are_shown_and_copied_and_never_linked_or_fetched), so the page still asks
    # claude.ai for nothing.
    shown = {"https://claude.ai/install.ps1"}
    namespaces = {"http://www.w3.org/2000/svg"}          # the name of the SVG markup language: an identifier, never fetched
    for name, text in ALL_SCRIPTS.items():
        assert set(re.findall(r"https?://[^\s\"')]+", strip_comments(text))) <= allowed | shown | namespaces, name
    for theme_id, css in THEME_CSS.items():
        code = strip_comments(css)
        assert set(re.findall(r"https?://[^\s\"')]+", code)) <= namespaces, theme_id
        # A sheet's url() names the monitor's own files, or a small shape drawn inline as SVG (Starbase's masks, #66): a data:
        # URL is part of the sheet and never fetched, and the page's CSP lets images come from data: (server._CSP).
        assert not re.search(r"@import|url\(\s*(?![\"']?(?:/static/|data:image/svg\+xml,))", code), theme_id
        for path in re.findall(r'url\("(/static/[^"]+)"\)', css):
            assert (WEBUI / path[len("/static/"):]).is_file(), (theme_id, path)


@pytest.mark.parametrize("name", list(ALL_SCRIPTS))
def test_scripts_carry_no_literal_colours(name: str) -> None:
    code = strip_comments(ALL_SCRIPTS[name])
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", code), "colours come from CSS variables"


def test_chart_styles_only_use_variables() -> None:
    style = re.search(r"var STYLE = \[(.*?)\]\.join", CHARTS, re.S).group(1)
    painted = re.findall(r"\b(fill|stroke|background|color):([^;\"}]+)", style)
    assert len(painted) > 20
    for prop, value in painted:
        assert value.strip() in ("none", "transparent", "currentColor") or value.strip().startswith("var("), (prop, value)
    assert "--chart-mark" in style and "--chart-hot" in style and "--chart-text" in style


def test_storage_is_always_guarded_and_the_dashboards_choices_live_in_the_settings() -> None:
    for source in (APP_CODE, *(strip_comments(js) for js in THEME_JS.values())):
        for m in re.finditer(r"(?:local|session)Storage\.", source):
            assert "try {" in source[max(0, m.start() - 260):m.start()], "storage used outside a try block"
    # #54: browser storage belongs to the page's origin, whose port is new on every run, so the page keeps nothing there
    assert "localStorage." not in strip_comments(APP_CODE) and "sessionStorage." not in strip_comments(APP_CODE)
    assert "loadPrefs(SAVED_PREFS);" in APP_CODE                 # the saved choices are taken before the first paint
    init = APP_CODE[APP_CODE.index("  function init() {"):]
    init = init[:init.index("\n  }\n")]
    assert init.index("loadPrefs(SAVED_PREFS);") < init.index("renderPage(")   # ... before anything in init can paint
    choices = re.search(r"var PREF_CHOICES = \{(.*?)\};", APP_CODE, re.S).group(1)
    assert set(re.findall(r"(\w+):", choices)) == set(server.DASHBOARD_PREF_CHOICES)
    assert '<meta name="monitor-prefs" content="">' in INDEX


# ── Charts ────────────────────────────────────────────────────────────────────────

def test_charts_js_offers_every_chart_the_pages_need() -> None:
    exported = re.search(r"root\.MonitorCharts = \{(.*?)\};", CHARTS, re.S).group(1)
    for name in ("sparkline", "line", "columns", "hbars", "stackedBar", "calendar", "matrix", "bind",
                 "niceStep", "levels", "refresh", "pips"):
        assert re.search(rf"\b{name}\b", exported), name
    for call in ("CHARTS.calendar(", "CHARTS.matrix(", "CHARTS.hbars(", "CHARTS.stackedBar(", "CHARTS.line(",
                 "CHARTS.columns(", "CHARTS.sparkline("):
        assert call in APP_CODE, call


def test_chart_items_are_keyboard_and_screen_reader_stops() -> None:
    item = function_body(CHARTS, "item")
    for needle in ("mon-item", "tabindex", 'role="img"', "aria-label", "data-i"):
        assert needle in item, needle
    navigate = function_body(CHARTS, "navigate")
    for key in ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"):
        assert key in navigate, key
    assert 'data-nav="' in CHARTS


def test_charts_are_drawn_at_the_width_of_their_host_and_redrawn_on_resize() -> None:
    assert "host.clientWidth" in function_body(APP_CODE, "hydrateCharts")
    assert "ResizeObserver" in APP_CODE
    assert "redrawAfterStyles" in APP_CODE            # a theme's stylesheet decides --chart-pips and sizes
    assert 'getPropertyValue("--chart-pips")' in CHARTS


@ui_only
def test_a_chart_drawn_before_its_font_came_is_drawn_again(checks: dict[str, Any]) -> None:
    """#108: a chart sizes its label columns by its words as measured when it is drawn, so one drawn before the look's web font
    loaded kept the stand-in font's widths (French's "LUN." ran 1.9 px past History's calendar). When the fonts are in, each
    chart is built once more: one that comes out otherwise takes the old one's place, one that does not is not written again,
    and any other pass leaves a chart drawn already alone. A chart that fails says so, and comes back on the next."""
    got = checks["fontsCame"]
    assert got["first"][0][1] == 1 and got["first"][1:] == [["plain", 1], ["fine", 1]]
    assert got["again"] == got["first"]
    assert got["fonts"][0][0] > got["first"][0][0] and got["fonts"][0][1] == 2          # the labels' column grew: drawn again
    assert got["fonts"][1:] == got["first"][1:] and got["twice"] == got["fonts"]
    assert got["failed"] is True and got["back"][2][0] == "fine" and got["back"][:2] == got["fonts"][:2]
    assert re.search(r'document\.fonts\.addEventListener\("loadingdone", function \(\) \{ hydrateCharts\(main, true\); \}\);', APP_CODE)


# ── Every theme ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_class_the_markup_uses_is_styled_by_every_theme(theme_id: str) -> None:
    css = THEME_CSS[theme_id]
    used = set(re.findall(r"\bnm-[a-z0-9-]+", APP_CODE)) | set(re.findall(r"\bnm-[a-z0-9-]+", INDEX))
    defined = set(re.findall(r"\.(nm-[a-z0-9-]+)", css))
    assert not used - defined, sorted(used - defined)
    modifiers = set(re.findall(r"\b(?:is|span)-[a-z0-9]+\b", re.sub(r"'[^']*is-[^']*'", "", APP_CODE)))
    styled = set(re.findall(r"\.((?:is|span)-[a-z0-9]+)", css))
    assert not modifiers - styled, sorted(modifiers - styled)


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_sets_the_pips_flag_and_the_chart_colours(theme_id: str) -> None:
    css = THEME_CSS[theme_id]
    flag = re.search(r"--chart-pips:\s*([01])\b", css)
    assert flag, "a theme decides whether charts draw pips (1) or solid bars (0)"
    assert flag.group(1) == ("1" if theme_id == "nostromo" else "0")
    for variable in ("--chart-mark", "--chart-hot", "--chart-line", "--chart-text", "--chart-track"):
        assert variable in css, (theme_id, variable)


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_stops_its_motion_for_reduced_motion(theme_id: str) -> None:
    css = THEME_CSS[theme_id]
    assert 'html[data-reduce-motion="1"]' in css and "prefers-reduced-motion" in css


def test_the_tests_lists_hold_every_theme_that_has_the_files() -> None:
    """The lists here and in test_motion.py are read from the files, so a look that lost one would leave them unseen."""
    for suffix in (".css", ".js", ".motion.css"):
        assert set(added_themes.RECORDED) <= set(added_themes.with_file(suffix)) <= set(THEME_IDS), suffix


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_ships_the_files_the_server_offers_for_it(theme_id: str) -> None:
    """/api/state lists a theme's css and js only when the file exists; the script registers its start hook."""
    assert (WEBUI / "themes" / f"{theme_id}.css").is_file() and (WEBUI / "themes" / f"{theme_id}.js").is_file()
    assert f"USAGE_MONITOR_THEME_FX.{theme_id} = {{ start: start }}" in THEME_JS[theme_id]


# ── Nostromo ──────────────────────────────────────────────────────────────────────


def test_the_markup_contract_lists_exactly_the_classes_in_use() -> None:
    """The comment at the top of app.js is what the Night City and Gates stylists work from."""
    used = set(re.findall(r"\bnm-[a-z0-9-]+", APP_CODE)) | set(re.findall(r"\bnm-[a-z0-9-]+", INDEX))
    documented = set(re.findall(r"\bnm-[a-z0-9-]+", APP_DOC))
    assert documented - used == set(), f"documented but not used: {sorted(documented - used)}"
    assert used - documented == set(), f"used but not documented: {sorted(used - documented)}"
    for heading in ("Markup contract for theme authors", "Shell", "Page", "Card", "Stat", "Tables", "Controls", "Charts", "Motion"):
        assert heading in APP_DOC, heading


def test_nostromo_sets_the_pips_flag_in_its_root_block() -> None:
    root = re.search(r":root\s*\{(.*?)\n\}", CSS, re.S).group(1)
    assert "--chart-pips: 1" in root


def test_the_page_stops_its_own_animation_for_reduced_motion() -> None:
    for body in (function_body(APP_CODE, "syncCompareTimer"), function_body(APP_CODE, "playOdometer")):
        assert "reduceMotion()" in body
    assert 'getAttribute("data-reduce-motion") === "1"' in APP_CODE


# ── Theme-neutral wording and the cost figure's fit ───────────────────────────────

def test_notes_do_not_describe_colours_in_terms_a_theme_may_invert() -> None:
    """Nostromo lights the busy days, a light theme darkens them: the page says only "stronger" (its words are the catalog's,
    #99)."""
    code = strip_comments(APP_CODE)
    words = json.dumps(ENGLISH_CATALOG)
    assert not re.search(r"\b(darker|brighter|lighter|dimmer)\b", code + words, re.I)
    assert all(ENGLISH_CATALOG[f"history.calendar.note_{metric}"].startswith("A stronger colour is more ") for metric in ("cost", "tokens"))
    assert 'tHtml("history.calendar.note_cost")' in code and 'tHtml("history.calendar.note_tokens")' in code


def test_the_cost_figure_tells_the_theme_its_length_and_nostromo_fits_it() -> None:
    # ALL's left column (costLeft, #126: a sub-tab's cost card keeps it hidden for its room) and a window's (scopeCostCard)
    assert 'style="--n:\' + heroText.length' in function_body(APP_CODE, "costLeft")
    assert 'style="--n:\' + heroText.length' in function_body(APP_CODE, "scopeCostCard")
    assert '--n:<characters>' in APP_DOC                       # documented for the other stylists
    assert "container-type: inline-size" in CSS and "100cqw" in CSS and "var(--n" in CSS
    # the plan text beside the figure may wrap rather than run across the divider into the chart
    assert re.search(r"\.nm-plan \.nm-facts \{[^}]*white-space: normal", CSS)


def test_stat_figures_tell_the_theme_their_length_and_nostromo_fits_them_to_the_tile() -> None:
    """A seven-digit figure wrapped in a narrow tile ("+70,71" over "9") until the tile sized the figure. The figure may be a
    line (#99): its length is its text's."""
    tile = function_body(APP_CODE, "statTile")
    assert "var shown = String(lineText(value));" in tile and "style=\"--n:' + shown.length" in tile
    assert APP_DOC.count("--n:<characters>") == 2             # the cost figure and the stat figures
    assert re.search(r"\.nm-stat \{[^}]*container-type: inline-size", CSS)
    assert re.search(r"\.nm-stat-v\.is-big:not\(\.is-text\) \{ font-size: clamp\(24px, calc\(100cqw", CSS)
    assert "max(124px, calc((100% - 48px) / 4))" in CSS        # never more than four tiles across


def test_nostromo_fits_the_overview_in_the_default_window() -> None:
    """The default window is about 741 px tall inside its frame; the limit cards need 201 px normally and 187 px
    with the short-window rhythm, and the overview's floors must be what its content needs. Since #118 the rows grow with
    their cards (minmax(auto, ...), as Night City's did), so a note moved under its title never cuts a card: from 1001 px every
    card but the burn card is at least as tall as its content, and the floors sit on the cards' inner boxes, inside the card's
    1 px frame (the rows' old floors less 2 px): the limit cards 199 and 186 px, the model mix and surfaces cards 152 and 142
    (the last row's 154 and 144: the burn card's trace ran over its figures at 140). The burn card keeps min-height: 0 in
    English, so its short-window squeeze stays as designed; outside English it grows with its words."""
    base = re.search(r"\.nm-grid \{ flex: 1 1 auto; min-height: (\d+)px;.*?grid-template-rows: ([^;]+);", CSS, re.S)
    assert base and base.group(1) == "657" and base.group(2) == "minmax(auto, 196fr) minmax(auto, 276fr) minmax(auto, 146fr)"
    floors = [block for block in re.findall(r"^@media \(min-width: 1001px\) \{\n(.*?)\n\}", CSS, re.S | re.M) if "limit-" in block]
    assert len(floors) == 1
    assert '.nm-grid > .nm-card:not([data-card="burn"]) { min-height: auto; }' in floors[0]
    assert '.nm-grid > [data-card^="limit-"] > .nm-card-in { min-height: 199px; }' in floors[0]
    assert '.nm-grid > :is([data-card="models"], [data-card="surfaces"]) > .nm-card-in { min-height: 152px; }' in floors[0]
    short = re.search(r"@media \(min-width: 1001px\) and \(max-height: (\d+)px\) \{(.*?)\n\}", CSS, re.S)
    assert short and int(short.group(1)) < 800 and ".nm-grid { min-height: 634px; }" in short.group(2)
    assert "grid-template-rows" not in short.group(2)                 # the base rule's rows, which grow, hold there too
    assert '.nm-grid > [data-card^="limit-"] > .nm-card-in { min-height: 186px; }' in short.group(2)
    assert '.nm-grid > :is([data-card="models"], [data-card="surfaces"]) > .nm-card-in { min-height: 142px; }' in short.group(2)
    assert ".nm-sub { max-width: 680px; }" in short.group(2)
    # the burn card is content-sized outside English alone
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S))
    burn = [" ".join(sel.split()) for sel, body in rules if "min-height: auto" in body and re.search(r'(?<!:not\()\[data-card="burn"\]', sel)]
    assert burn == [':root:not(:lang(en)) .nm-grid > [data-card="burn"]'], burn


def test_nostromo_keeps_a_long_card_note_inside_the_card() -> None:
    """A note too long for its card's title line drops under the title, right-aligned, and the card grows: on the pages and,
    since #118, on the Overview, whose rows grow with their cards (Nostromo and Night City; Gates' title rows always wrapped).
    Only a title row that holds a note wraps there, so the burn card's title keeps its line. No sheet cuts a note with an
    ellipsis any more. In Nostromo's narrow band (1001 to 1100 px), and outside English in Nostromo and Night City, the
    Overview cost card's note keeps a line of its own, so it does not move under its title when the cost report lands and
    drop every card below (#117's critic, finding 3)."""
    for theme_id in ("nostromo", "night_city"):
        css = re.sub(r"/\*.*?\*/", "", THEME_CSS[theme_id], flags=re.S)
        assert ".nm-pgrid .nm-card-t, .nm-grid .nm-card-t:has(> .nm-meta-t), .nm-chart-t { flex-wrap: wrap; row-gap: 0; }" in css, theme_id
        assert ":root:not(:lang(en)) .nm-grid > #cost > .nm-card-in > .nm-card-t > .nm-meta-t { flex-basis: 100%; text-align: right; }" in css, theme_id
    for theme_id in THEME_IDS:
        css = re.sub(r"/\*.*?\*/", "", THEME_CSS[theme_id], flags=re.S)
        assert not re.search(r"\.nm-meta-t[^{}]*\{[^}]*text-overflow: ellipsis", css), theme_id
    assert re.search(r"^@media \(min-width: 1001px\) and \(max-width: 1100px\) \{\n  \.nm-grid > #cost > \.nm-card-in > \.nm-card-t > "
                     r"\.nm-meta-t \{ flex-basis: 100%; text-align: right; \}\n\}", CSS, re.M)


def test_night_citys_overview_rows_grow_alone() -> None:
    """#117's critic, finding 2 (decided: a taller card grows its own row, not every row): Night City's Overview rows share
    the grid's height in their proportions (194 / 283 / 149, and 182 / 258 / 143 in a short window), each row its share of
    the height less the two gaps, and never less than its cards' content (min-content). Its fr rows grew every row by the
    row that needed most: a warned scoped limit card whose note moved under its title stretched the cost row and the last
    row with it (Edgerun's default window scrolled 51 px). The stand-in's scoped states hold the behaviour: no card outside
    the scoped card's row grows."""
    css = THEME_CSS["night_city"]
    base = re.search(r"^\.nm-grid \{ flex: 1 1 auto; [^}]*grid-template-rows: ([^;]+); gap: (\d+)px; \}$", css, re.M)
    short = re.search(r"^  \.nm-grid \{ gap: (\d+)px; grid-template-rows: ([^;]+); \}$", css, re.M)
    assert base and short
    for value, gap, weights in ((base.group(1), int(base.group(2)), [194, 283, 149]), (short.group(2), int(short.group(1)), [182, 258, 143])):
        tracks = re.findall(r"minmax\(min-content, calc\(\(100% - (\d+)px\) \* (\d+) / (\d+)\)\)", value)
        assert [int(share) for _, share, _ in tracks] == weights, value
        assert all(int(gaps) == 2 * gap and int(total) == sum(weights) for gaps, _, total in tracks), value
        assert "fr" not in value, value


# ── The overview in a tall window and the title bar in a narrow one ───────────────

@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_a_tall_window_does_not_stretch_the_overview_cards(theme_id: str) -> None:
    """The three rows shared the whole height of a maximised window, so at 1920 x 1040 every card was half empty. From
    1100 px wide (where the default layout holds) the grid stops growing a sixth past what the default window gives it
    and the rest of the window stays page."""
    match = re.search(r"@media \(min-width: 1100px\) \{\s*\.nm-grid \{ max-height: (\d+)px; \}\s*\}", THEME_CSS[theme_id])
    assert match, theme_id
    assert 640 <= int(match.group(1)) <= 760, theme_id


def test_an_overview_limit_cards_facts_make_room_beside_or_under_its_figure() -> None:
    """#117 (its critic, finding 1): in Nostromo and Gates an Overview limit card's row of figure and facts wraps, and its facts
    column fills what the figure leaves but never narrows below its widest piece (min-content), pushed to the right, so where
    even that does not fit beside the figure the facts move under it and the card grows: they never run off the card or
    over the figure. Nostromo's labels wrap over their time, which keeps one line, and in every language: the column's rule
    beats the Outside English block's min-width (one more class), whose 60 % still holds. No chip's word wraps or is cut
    (#117 took the chip's designed cut out: the facts make room for it). Night City lays its facts out as a row of their own
    and hides the chip there, so it needs neither."""
    nostromo, gates = THEME_CSS["nostromo"], THEME_CSS["gates"]
    column = ".nm-grid > [data-limit] > .nm-card-in > .nm-row2 > .nm-facts { flex: 1 1 0; min-width: min-content; margin-left: auto;"
    assert re.search(r"^\.nm-grid > \[data-limit\] \.nm-row2 \{ flex-wrap: wrap; row-gap: 6px; \}$", nostromo, re.M)
    assert re.search("^" + re.escape(column) + r" white-space: normal; \}$", nostromo, re.M)
    assert re.search(r"^\.nm-grid > \[data-limit\] \.nm-row2 > \.nm-facts b \{ white-space: nowrap; \}$", nostromo, re.M)
    assert re.search(r"^\.nm-grid > \[data-limit\] \.nm-row2 \{ flex-wrap: wrap; \}$", gates, re.M)
    assert re.search("^" + re.escape(column) + " }$", gates, re.M)
    for theme_id, css in (("nostromo", nostromo), ("gates", gates)):
        # the rules hold in every window, not in a media query, and before the Outside English block
        rules = css[:css.index("/* Outside English (#98, owner question 1")]
        assert rules.count(column) == 1 and css.count(column) == 1, theme_id
        assert "max-width: 60%" in dict(outside_english_rules(theme_id))[":root:not(:lang(en)) .nm-row2 > .nm-facts"], theme_id
        assert not re.search(r"\.nm-chip[^{]*\{[^}]*(text-overflow|white-space: normal)", css), theme_id
    assert ".nm-facts { display: contents; }" in THEME_CSS["night_city"] and ".nm-facts > .nm-chip { display: none; }" in THEME_CSS["night_city"]


def test_nostromo_keeps_refresh_on_screen_in_a_720_px_window() -> None:
    """The title bar is one row that does not wrap, and at 720 px it was 55 px too long: REFRESH, the only manual
    control, was cut off. At 800 px and below the caption after the title leaves it. The data age stays (#158: there the
    side panel's health box is hidden, so the bar is the only place it can be read): measured in a browser at a 704 px
    page (a 720 px window), REFRESH ends at 692 px and the name's words end 68 px or more before the link. Outside English
    the age gives way first, under 1101 px."""
    assert re.search(r"@media \(max-width: 800px\) \{\s*\.nm-brand em \{ display: none; \}\s*\}", CSS)
    assert not re.search(r"@media \(max-width: 800px\) \{[^}]*#data-age", CSS)          # #158: the age stays in English
    assert re.search(r"@media \(max-width: 1100px\) \{\s*:root:not\(:lang\(en\)\) #data-age \{ display: none; \}\s*\}", CSS)
    assert re.search(r"<em\b", INDEX) and 'id="data-age"' in INDEX and 'id="uplink"' in INDEX     # the rule names real elements


# ── Night City ────────────────────────────────────────────────────────────────────

DEFAULT_PAGE_HEIGHT = 741                 # the default 1200 x 780 window, less its frame
NAV_ROOM_AT_DEFAULT = 110                 # px in the navigation column between the menu and the health block there
RETICLE, MATRIX_REDUCED, MATRIX_FULL = 82, 104, 152           # px each needs, as measured in a browser


def nav_room(page_height: int) -> int:
    """The column gets every px of height the window has beyond the default."""
    return NAV_ROOM_AT_DEFAULT + page_height - DEFAULT_PAGE_HEIGHT


def test_night_city_shows_its_navigation_decoration_in_the_default_window() -> None:
    """The reticle (Blackwall) and the code matrix (Edgerun) were hidden below 760 and 800 px of page, so neither showed in
    the default window the approved mock draws them in. Each is now shown from the first height it fits at, and the
    matrix keeps two rows between 735 and 785 px."""
    css = THEME_CSS["night_city"]
    found = {
        "deco": re.search(r"@media \(max-height: (\d+)px\) \{ \.nm-nav > \.nc-deco \{ display: none !important; \} \}", css),
        "matrix": re.search(r"@media \(max-height: (\d+)px\) \{ \.nc-matrix \{ display: none !important; \} \}", css),
        "rows": re.search(r"@media \(max-height: (\d+)px\) \{\s*\.nc-matrix \{ margin-top: 12px; \}\s*"
                          r"\.nc-mx i:nth-child\(n\+11\) \{ display: none; \}", css),
    }
    assert all(found.values()), found
    at = {name: int(match.group(1)) for name, match in found.items() if match}
    for name, needs in (("deco", RETICLE), ("matrix", MATRIX_REDUCED), ("rows", MATRIX_FULL)):
        assert nav_room(at[name] + 1) >= needs, name        # shown only where it fits: the column would scroll otherwise
    assert at["deco"] < DEFAULT_PAGE_HEIGHT and at["matrix"] < DEFAULT_PAGE_HEIGHT <= at["rows"]
    assert "max-height: 759px" not in css and "max-height: 799px" not in css          # the old breakpoints are gone


def test_only_edgerun_draws_the_time_left_bar() -> None:
    """Night City draws the bar in Edgerun only. Outside Edgerun a rule may set only its label's capitals (#98: the label is
    the catalog's natural-case words, and the hidden bar keeps the capitals it always had), which draws nothing."""
    css = THEME_CSS["night_city"]
    rules = re.findall(r"^([^{}\n]*\.nm-remain[^{}\n]*)\{([^}]*)\}", css, re.M)
    selectors = [(part.strip(), body.strip()) for rule, body in rules for part in rule.split(",")]
    assert selectors and all(part.startswith(':root[data-variant="edgerun"] ') or (part == ".nm-remain .l" and body == "text-transform: uppercase;")
                             for part, body in selectors), selectors
    for theme_id in (t for t in THEME_IDS if t != "night_city"):               # the others read the reset in the facts
        assert re.search(r"^\.nm-remain \{ display: none; \}", THEME_CSS[theme_id], re.M), theme_id
    assert '".nm-remain{display:none}"' in APP_CODE                            # and so does a theme that says nothing


def test_the_longer_words_rules_hold_only_outside_english() -> None:
    """#98's owner question 1: outside English a line longer than its room wraps. Each theme sheet ends with its block of those
    rules, and every rule in it (in a media query too) is held to a page whose language is not English, or to one language
    of the app's that is not (#108), so English's layout cannot change; no other rule of the sheet names a language."""

    def top_level(prelude: str) -> list[str]:                 # a selector list split at its own commas, not :is()'s
        parts, depth, start = [], 0, 0
        for i, ch in enumerate(prelude):
            depth += {"(": 1, ")": -1}.get(ch, 0)
            if ch == "," and depth == 0:
                parts.append(prelude[start:i].strip())
                start = i + 1
        return parts + [prelude[start:].strip()]

    for theme_id in THEME_IDS:
        css = THEME_CSS[theme_id]
        mark = css.index("/* Outside English (#98, owner question 1)")
        assert ":lang(" not in re.sub(r"/\*.*?\*/", "", css[:mark], flags=re.S), theme_id
        block = re.sub(r"/\*.*?\*/", "", css[mark:], flags=re.S)
        selectors = [part for prelude in re.findall(r"([^{}]+)\{", block) if not prelude.strip().startswith("@media")
                     for part in top_level(prelude.strip())]
        assert selectors, theme_id
        outside = (":root:not(:lang(en)) ", *(f":root:lang({language}) " for language in i18n.LANGUAGES if language != i18n.DEFAULT))
        stray = [part for part in selectors if not part.startswith(outside)]
        assert not stray, (theme_id, stray)


# #112: the Overview's cost card outside English, word for word in each sheet's Outside English block (Nostromo's plan block
# too), and English's own cost card rules as they were before it (the grid, the hero row, the plan block's min-width: 0)
COST_ROOM_RULES = {
    "nostromo": [(":root:not(:lang(en)) .nm-tiles", "display: flex; flex-wrap: wrap; row-gap: 8px;"),
                 (":root:not(:lang(en)) .nm-tile", "flex: 1 1 0; min-width: min-content;"),
                 (":root:not(:lang(en)) .nm-cost .nm-hero", "flex-wrap: wrap; row-gap: 8px;"),
                 (":root:not(:lang(en)) .nm-cost .nm-plan", "flex: 1 1 0; min-width: min-content;")],
    "night_city": [(":root:not(:lang(en)) .nm-tiles", "display: flex; flex-wrap: wrap; row-gap: 8px;"),
                   (":root:not(:lang(en)) .nm-tile", "flex: 1 1 0; min-width: min-content;")],
    "gates": [(":root:not(:lang(en)) .nm-tiles", "display: flex; flex-wrap: wrap; row-gap: 8px;"),
              (":root:not(:lang(en)) .nm-tile", "flex: 1 1 0; min-width: min-content;"),
              (":root:not(:lang(en)) .nm-grid > #cost", "min-height: auto;"),
              # #126, Chris's answer 6: a sub-tab's own cost column stands its share under the figure with no gap, on a line
              # box of the figure's size, so the card keeps ALL's height (ALL's column, shown or hidden, keeps its own); where
              # the share stands beside the figure the row keeps the figure's old line box, 48 px and 44 in a short or narrow
              # window, so nothing there moves (the review of answer 6). One selector, its two rules in the sheet's order
              (":root:not(:lang(en)) .nm-cost.is-scope > .nm-cost-l:not(.nm-cost-room) > .nm-hero", "row-gap: 0; min-height: 48px;"),
              (":root:not(:lang(en)) .nm-cost.is-scope > .nm-cost-l:not(.nm-cost-room) > .nm-hero", "min-height: 44px;"),
              (":root:not(:lang(en)) .nm-cost.is-scope > .nm-cost-l:not(.nm-cost-room) > .nm-hero > .nm-big.h", "line-height: 1;")],
    "starbase": [(":root:not(:lang(en)) .nm-tiles", "display: flex; flex-wrap: wrap; row-gap: 8px;"),
                 (":root:not(:lang(en)) .nm-tile", "flex: 1 1 0; min-width: min-content;"),
                 (":root:not(:lang(en)) .nm-cost .nm-hero", "flex-wrap: wrap; row-gap: 8px;"),
                 (":root:not(:lang(en)) .nm-cost .nm-plan", "flex: 1 1 0; min-width: min-content;"),
                 # #167: no room rule: the space before the percent sign in Dominion's pink key, a digit wide in its face
                 (':root:not(:lang(en)) :is([data-variant="dominion"] .nm-plan > .nm-big.m:has(> small))', "word-spacing: -.35em;")],
    # #80: Overseer's plan block is under the big figure in every language, so only the tiles take room outside English
    "overseer": [(":root:not(:lang(en)) .nm-tiles", "display: flex; flex-wrap: wrap; row-gap: 8px;"),
                 (":root:not(:lang(en)) .nm-tile", "flex: 1 1 0; min-width: min-content;")],
}
COST_ENGLISH_RULES = {
    "nostromo": [".nm-hero { display: flex; align-items: flex-end; gap: 20px; min-width: 0; }",
                 ".nm-plan { display: flex; flex-direction: column; gap: 6px; padding-bottom: 4px; min-width: 0; }",
                 ".nm-tiles { margin-top: auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; "
                 "padding-top: 10px; border-top: 1px solid var(--ghost); }"],
    "night_city": [".nm-hero { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; min-width: 0; }",
                   ".nm-plan { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; min-width: 0; }",
                   ".nm-tiles { margin-top: auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; "
                   "padding-top: 10px; box-shadow: inset 0 1px 0 var(--nc-hair); }",
                   ".nm-tile { padding-left: 10px; box-shadow: inset 2px 0 0 var(--nc-line-a); }"],
    "gates": [".nm-hero { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 14px; min-width: 0; }",
              ".nm-plan { flex: 1 1 96px; display: flex; flex-flow: row wrap; align-items: center; gap: 3px 8px; min-width: 0; }",
              ".nm-tiles { margin-top: auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; "
              "padding-top: 8px; border-top: 1px solid var(--border-dim); }"],
    "starbase": [".nm-hero { display: flex; align-items: flex-end; gap: 16px; min-width: 0; }",
                 ".nm-plan { display: flex; flex-direction: column; gap: 6px; padding-bottom: 4px; min-width: 0; }",
                 ".nm-tiles { margin-top: auto; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; "
                 "padding-top: 10px; border-top: 1px solid var(--sb-rule); }"],
    "overseer": [".nm-hero { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; min-width: 0; }",
                 ".nm-plan { display: flex; align-items: center; gap: 10px; min-width: 0; margin: 2px 0 2px; }",
                 ".nm-tiles { margin-top: auto; display: flex; gap: 22px; padding-top: 6px; border-top: 1px solid var(--border-dim); }"],
}


def test_the_cost_figures_make_room_outside_english_and_english_keeps_its_rules() -> None:
    """#112 (the owner's Q1, 2026-12-10: (a)): outside English the Overview's cost card gives a figure the room it needs. Each
    sheet's Outside English block has the tiles' two rules word for word (side by side while both fit, else the second under
    the first), and Nostromo's and Starbase's the plan block's two (beside the big figure while it fits, else under it); every
    sheet is held (#69: COST_ROOM_RULES names them all, so a new sheet cannot be skipped); Gates' cost card
    keeps its content's height (from 1100 px wide its Overview is held to 690 px, and a card may be shorter than its
    content), and since Chris's answer 6 on #126 a sub-tab's own cost column there stands its share under the figure with no
    gap, keeping the figure's line box where the share stands beside it (a selector whose rules are named twice has them in
    that order, the second in the short or narrow window's media query); no other rule of a sheet sets them; English's own
    rules for the hero row, the plan block and the tiles' grid are as they were."""
    assert set(COST_ROOM_RULES) == set(COST_ENGLISH_RULES) == set(THEME_IDS)
    for theme_id, wanted in COST_ROOM_RULES.items():
        rules = outside_english_rules(theme_id)
        for sel in dict.fromkeys(s for s, _ in wanted):
            assert [b.strip() for s, b in rules if s == sel] == [b for s, b in wanted if s == sel], (theme_id, sel)
        if theme_id == "gates":
            # the sub-tab's row keeps the figure's own line box (.nm-big.h's, and the short or narrow window's), so its two
            # min-heights are those line boxes, the second in that window's media query
            css = re.sub(r"/\*.*?\*/", "", THEME_CSS["gates"], flags=re.S)
            short = "@media (max-height: 769px), (min-width: 1001px) and (max-width: 1100px) {"
            hero = ":root:not(:lang(en)) .nm-cost.is-scope > .nm-cost-l:not(.nm-cost-room) > .nm-hero"
            assert re.search(r"^\.nm-big\.h \{ font-size: 44px; line-height: 48px; \}$", css, re.M), theme_id
            assert re.search(re.escape(short) + r"(?:\s*[^{}]+\{[^{}]*\})*?\s*\.nm-grid \.nm-big\.h \{ font-size: 40px; line-height: 44px; \}", css), theme_id
            assert re.search(re.escape(short) + r"\s*" + re.escape(hero) + r" \{ min-height: 44px; \}\s*\}", css), theme_id
        english = THEME_CSS[theme_id][:THEME_CSS[theme_id].index("/* Outside English (#98, owner question 1")]
        for line in COST_ENGLISH_RULES[theme_id]:
            assert re.search("^" + re.escape(line) + "$", english, re.M), (theme_id, line)
        assert not re.search(r"^\.nm-(tiles|tile|hero|plan)\b[^{]*\{[^}]*row-gap: 8px", english, re.M), theme_id
        others = [s for s, _ in rules if re.search(r"\.nm-(tiles|tile|hero|plan)\b|#cost$", s)]
        assert sorted(others) == sorted(sel for sel, _ in wanted), (theme_id, others)


def outside_english_rules(theme_id: str) -> list[tuple[str, str]]:
    """Each rule of a theme sheet's Outside English block (#98's owner question 1), in a media query too: (selector, body),
    with the comments taken out."""
    css = THEME_CSS[theme_id]
    block = re.sub(r"/\*.*?\*/", "", css[css.index("/* Outside English (#98, owner question 1"):], flags=re.S)
    return [(" ".join(sel.split()), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", block)]


def test_outside_english_long_text_follows_the_owners_rules() -> None:
    """#98's owner question 1, as decided on #98, in each sheet's Outside English block: nothing shrinks (no font, no scale,
    no zoom, no hyphenation); no rule of the block cuts with an ellipsis (#117 gave Nostromo's pace chip, its last designed
    cut, the room its word needs); since #118 the Overview's card metas move under their titles in every look and language, as Gates' always did (no meta
    rule keeps one line, holds the title to 70 % of the row or cuts with an ellipsis, in English or the block), and Night
    City's warned card has its note on a line of its own on the Overview too (#101's rule); nothing sets a nav tab, the link's words, a
    sentence line or a chip's own word on one line but the chip, which never wraps; a card's title row wraps, so a chip
    moves below its title; a nav tab that wraps grows where its tab has a fixed height (Night City, Gates); a word longer
    than a sentence's line breaks (overflow-wrap: break-word in Nostromo's pace column, anywhere in Night City's and Gates'
    wrapping pace rows); the link's words wrap; a limit's facts wrap within 60 % of the row with their figure on one line;
    and the meter's bar keeps tests/browser/page_checks.js's BAR_FLOOR."""
    checks_js = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    floor = re.search(r"^var BAR_FLOOR = (\d+);$", checks_js, re.M).group(1)
    for theme_id in THEME_IDS:
        rules = outside_english_rules(theme_id)
        bodies = {sel: body for sel, body in rules}
        for sel, body in rules:
            assert not re.search(r"(^|[;\s])font(-size)?\s*:|hyphens|scale\(|zoom", body), (theme_id, sel)
            assert "ellipsis" not in body, (theme_id, sel)
            if re.search(r"\.nm-menu|\.nm-uplink|\.nm-pace|\.fc\b|\.nm-story", sel):
                assert "nowrap" not in body and "ellipsis" not in body, (theme_id, sel)
            if re.search(r"(?<!:not\()\.nm-chip\b", sel):                # a chip itself, not an element that is not one
                assert "white-space: normal" not in body, (theme_id, sel)
            if ".nm-meta-t" in sel and ".nm-grid" in sel:
                assert "overflow: visible" not in body and "text-overflow" not in body, (theme_id, sel)
        uplink = [body for sel, body in rules if sel.endswith(" .nm-uplink")]
        assert uplink and all("white-space: normal" in body for body in uplink), theme_id
        assert re.search(rf"minmax\({floor}px, 1fr\)", bodies[":root:not(:lang(en)) .nm-meter"]), theme_id
        assert "max-width: 60%" in bodies[":root:not(:lang(en)) .nm-row2 > .nm-facts"], theme_id
        assert any(sel.endswith(" b") and ".nm-facts" in sel and "white-space: nowrap" in body for sel, body in rules), theme_id
        # a word longer than its line breaks: Nostromo's pace is a column, where break-word does it; Night City's and Gates' pace
        # rows wrap their items, and only anywhere lets one narrow below its longest word (#98's second review)
        wrap = "overflow-wrap: break-word" if theme_id == "nostromo" else "overflow-wrap: anywhere"
        assert any(".nm-pace" in sel and wrap in body for sel, body in rules), theme_id
        assert theme_id == "nostromo" or not any(".nm-pace" in sel and "overflow-wrap: break-word" in body for sel, body in rules), theme_id
        # a nav tab that wraps grows with its two lines where the look's tab has a fixed height (Nostromo's two lines fit its 34 px)
        assert theme_id == "nostromo" or any(sel == ":root:not(:lang(en)) .nm-menu a" and "height: auto" in body for sel, body in rules), theme_id
        if theme_id == "gates":
            assert re.search(r"^\.nm-card-t \{ display: flex; flex-wrap: wrap;", THEME_CSS["gates"], re.M)
            assert not any(".nm-meta-t" in sel for sel, _ in rules)
            assert any(sel == ":root:not(:lang(en)) .nm-menu a" and "white-space: normal" in body for sel, body in rules)
        else:
            # #118: no rule keeps an Overview card's meta on its title's line, holds the title to 70 %, or cuts the meta
            assert not any(".nm-meta-t" in sel and re.search(r"nowrap|70%|ellipsis", body) for sel, body in rules), theme_id
            assert not any(".nm-grid" in sel and ".nm-meta-t" in sel and "flex-wrap: nowrap" in body for sel, body in rules), theme_id
            # a card's title row wraps, so a chip or a note moves below its title (Gates' row wraps in every language)
            assert "flex-wrap: wrap" in bodies[":root:not(:lang(en)) .nm-card-t"], theme_id
    # #101's rule, on the Overview too since #118: a warned card's note has a line of its own under the name and the chip
    night = dict(outside_english_rules("night_city"))
    assert "flex-basis: 100%" in night[":root:not(:lang(en)) :is(.nm-card.is-warn, .nm-card.is-crit) > .nm-card-in > .nm-card-t > .nm-meta-t"]
    assert not any(".nm-pgrid > :is(.nm-card.is-warn" in sel for sel in night)
    assert "white-space: normal" in dict(outside_english_rules("night_city"))[":root:not(:lang(en)) .nm-menu a"]


def test_gates_colour_buttons_and_night_citys_help_heading_wrap_outside_english() -> None:
    """#100 (plan 2.7): two rules the pseudo-locale's words do not need, since a real word can be longer. Gates' colour buttons
    in Settings (86 px each, one line in English: .nm-btn is nowrap) let a longer word wrap to a second line inside the
    button, a word wider than the button breaking anywhere, centred; Night City's sign-in help heading (a banner heading,
    nowrap in English) wraps. Neither cuts, shrinks or changes English's own rules."""
    gates = dict(outside_english_rules("gates"))
    body = gates[":root:not(:lang(en)) .nm-variants .nm-btn"]
    assert "white-space: normal" in body and "overflow-wrap: anywhere" in body and "text-align: center" in body
    assert re.search(r"^\.nm-btn, \.nm-refresh \{[^}]*white-space: nowrap;", THEME_CSS["gates"], re.M | re.S)
    assert re.search(r"html\[data-g-swatches\] \.nm-variants \.nm-btn \{[^}]*width: 86px;", THEME_CSS["gates"])
    night = dict(outside_english_rules("night_city"))
    assert "white-space: normal" in night[":root:not(:lang(en)) .nm-help > b"]
    assert re.search(r"^\.nm-msg b \{[^}]*white-space: nowrap; \}", THEME_CSS["night_city"], re.M)
    for theme_id in THEME_IDS:
        assert not any(re.search(r"ellipsis|nowrap", body) for sel, body in outside_english_rules(theme_id)
                       if ".nm-variants" in sel or ".nm-help" in sel or ".nm-row-set" in sel or ".nm-lede" in sel), theme_id


def test_nostromos_sign_in_help_keeps_its_words_inside_its_box_outside_english() -> None:
    """#100's review: Nostromo's sign-in help is a column (align-items: flex-start) that sizes a paragraph and the steps to
    their longest word, so the pseudo-locale's pad (one long word) ran past the box's border at 720 x 480. Outside English they
    keep English's 90ch at most, never wider than the box, and a longer word breaks there (no hyphen, no "…"); English's rule
    is untouched. The stand-in's widths step measures it (a banner's words must stay inside it)."""
    body = dict(outside_english_rules("nostromo"))[":root:not(:lang(en)) .nm-help :is(p, ol)"]
    assert "max-width: min(90ch, 100%)" in body and "overflow-wrap: break-word" in body
    css = THEME_CSS["nostromo"]
    assert re.search(r"^\.nm-help \{ flex-direction: column; align-items: flex-start;", css, re.M)
    assert re.search(r"^\.nm-help p, \.nm-help ol \{ max-width: 90ch; \}$", css, re.M)


def test_the_cost_card_notes_say_where_the_words_go() -> None:
    """#112: outside English the Overview's cost card makes room for a figure or a word that does not fit, so the notes tell
    translators where the words go: the two tile labels' notes give the room (half the cost column) and say that beside a
    wider figure it is less, that the tiles stack where two do not fit side by side or a single word is longer than the
    room, and that a label wraps and is never cut; the plan block's four notes say that in Nostromo a word longer than
    about 11 capitals can move the block under the cost figure, never cut."""
    for key in ("overview.cost.today", "overview.cost.week"):
        note = ENGLISH_CATALOG["_note." + key]
        assert re.search(r"room about \d+ px, about \d+ capitals in the default window", note), key
        assert "Beside a wider cost figure in the other tile it has less" in note, key
        assert "or a single word is longer than the room, the tiles stack" in note and "it is never cut" in note, key
    for key in ("your_plan", "plan_price", "price_unknown", "set_price"):
        note = ENGLISH_CATALOG["_note.overview.cost." + key]
        assert note.endswith("On the Overview in Nostromo, a single word longer than about 11 capitals (88 px, the widest plan "
                             "multiple) can move this block under the cost figure in a narrow window (the card grows); it is "
                             "never cut."), key


def test_the_constrained_keys_notes_give_their_room() -> None:
    """#98's owner question 1, as decided: each constrained key's note in en.json gives translators its room, as the stand-in
    measured it (tests/browser/page_probe.js's rooms step, which fails a note more than 1 px or 1 capital off): every key
    its ROOM_KEYS names says "room about N px, about C capitals". The header's link words say they are never cut, and a
    sentence line's note asks for no shorthand. #99 adds the statistics pages' 15: Cost's windows table (its headers, its
    row labels and its "Not open" cell, at the narrowest window), the top sessions table's two number headers among them, the
    tool mix chart's whole row and the calendar legend's "more" word. The segment buttons' words have no px room (one or two
    words; the control wraps under its card's title): not in ROOM_KEYS. #100 adds Settings' 9: Gates' seven colour buttons
    (86 px each, a longer word wraps inside) and the switches' two words (a longer one widens the switch). The guard card's
    row labels have none: each row spans the card (373 px or more beside its value at 720 x 480), so they are not in it. #101
    adds the 4 words night_city's stylesheet draws that keep one line: the two severity chips, the chosen theme's chip and the
    update banner's plate; its boots' lines wrap outside English (their notes give the leader's column), so they are not in it.
    #112 adds the Overview's two cost tile labels (half the cost column; the narrowest look's in the default window)."""
    probe = (Path(__file__).resolve().parent / "browser" / "page_probe.js").read_text(encoding="utf-8")
    listed = re.search(r"^const ROOM_KEYS = \{(.*?)^\};$", probe, re.S | re.M).group(1)
    keys = re.findall(r"'([a-z_]+(?:\.[a-z_]+)+)'", listed)
    assert len(keys) == len(set(keys)) == 63
    assert {"overview.cost.today", "overview.cost.week"} <= set(keys)
    assert {"page.night_city.chip.warn", "page.night_city.chip.crit", "page.night_city.theme.active", "page.night_city.update.mark"} <= set(keys)
    assert not any(key.startswith(("page.nostromo.boot.", "page.night_city.boot.", "page.gates.")) for key in keys)
    assert {f"settings.theme.accent.{accent}" for accent in ("system", "blue", "teal", "purple", "rose", "orange", "green")} | {
        "settings.switch.on", "settings.switch.off"} <= set(keys)
    assert not any(key.startswith(("settings.guard.", "settings.theme.mode.")) for key in keys)
    assert {f"shell.nav.{page}" for page in PAGES} <= set(keys)
    assert {"cost.head.window", "cost.head.requests", "cost.head.tokens", "cost.head.cache_hit", "cost.head.saved", "cost.head.api_equiv",
            "cost.windows.not_open", "efficiency.tool_mix.other", "chart.calendar.more",
            *(f"window.{name}.label" for name in ("session", "today", "week", "month", "cycle", "all"))} <= set(keys)
    assert not any(key.startswith(("cost.folder_mode.", "history.metric.")) or key.endswith(".segment") for key in keys)
    for key in keys:
        assert key in ENGLISH_CATALOG, key
        assert re.search(r"room about \d+ px, about \d+ capitals", ENGLISH_CATALOG["_note." + key]), key
    for code in ("live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "lost"):
        assert "never cut" in ENGLISH_CATALOG[f"_note.header.link.{code}"], code
        assert "never cut" in ENGLISH_CATALOG[f"_note.page.gates.link.{code}"], code
    for key in ("limit.pace.line", "limit.diff.ahead", "limit.forecast.weekly", "limit.forecast.at_risk"):
        assert "no shorthand" in ENGLISH_CATALOG["_note." + key], key


def test_the_overview_notes_say_a_long_note_moves_under_its_title() -> None:
    """#118: an Overview card's note that does not fit beside its title moves to a line of its own under it, in every look and
    language, so the ten notes of the Overview's metas tell the translator so, with their rooms as they were, and none says
    it is cut, and the cost card's two say Nostromo and Night City give it that line outside English whatever its length;
    night_city's two chips say the card's note has a line of its own on the Overview too (#101's rule); the card names read
    the meta with the name, and the chip's word with it, which no look cuts. #117: the six pace chips' notes say a longer chip
    moves the card's facts under its figure, rooms as they were, and none says it is cut; since #117's review that the room is
    the default window's, that a longer chip widens the facts column past its 60 %, and that where the facts move depends on
    the window, the look and the figure (no width is given for it), and the three facts' notes that their column grows past
    its 60 % only for the time or the chip's word."""
    metas = ["limit.meta.session", "limit.meta.weekly", "overview.limit.no_scoped", "overview.cost.meta", "overview.cost.meta_range",
             "overview.efficiency.cycle", "overview.efficiency.month", "overview.models.cycle", "overview.models.month",
             "overview.surfaces.meta"]
    for key in metas:
        note = ENGLISH_CATALOG["_note." + key]
        assert re.search(r"Beside the card's (tag|title) on the Overview: room about \d+ px, about \d+ capitals; a longer one moves to "
                         r"a line of its own under the (tag|title) in every look \(the card grows\), and wraps there if it is longer "
                         r"than the card\.", note), key
        assert "ellipsis" not in note and "height is fixed" not in note, key
    for key in ("overview.cost.meta", "overview.cost.meta_range"):
        assert ENGLISH_CATALOG["_note." + key].endswith(" Outside English Nostromo and Night City give it that line whatever its "
                                                        "length, so it stays put when the cost report lands."), key
    for key in ("page.night_city.chip.warn", "page.night_city.chip.crit"):
        assert ENGLISH_CATALOG["_note." + key].endswith("outside English the card's note moves to a line of its own, on the Overview too."), key
    assert "may cut" not in ENGLISH_CATALOG["_note.overview.card.name"]
    chip = ENGLISH_CATALOG["_note.overview.card.name_chip"]
    assert "(no look cuts the chip)" in chip and "may cut" not in chip and "meta or chip" not in chip
    for key in ("limit.pace.unused", "limit.pace.no_draw", "limit.pace.ahead", "limit.pace.under", "limit.pace.on", "limit.pace.no_clock"):
        note = ENGLISH_CATALOG["_note." + key]
        assert re.search(r"its words have room about \d+ px, about \d+ capitals \(with the figure at its widest, 100 % as French "
                         r"writes it\) in the default window, less in a narrower one\. A longer chip widens the facts column, past "
                         r"its 60 % if need be, and where it no longer fits beside the figure \(that depends on the window, the look "
                         r"and the figure\) the card's facts move under the figure, where the chip has the card's width "
                         r"\(Nostromo and Gates; Night City shows no chip there\); it is never cut\.", note), key
        assert "ellipsis" not in note and "tooltip" not in note and "beyond that" not in note, key
    for key in ("limit.fact.share", "limit.fact.resets", "limit.fact.in"):
        assert ("in a column of at most 60 % of the row (wider only where the time or the chip's word needs it): room about "
                in ENGLISH_CATALOG["_note." + key]), key
    assert not [key for key, note in ENGLISH_CATALOG.items() if key.startswith("_note.") and "Overview" in note and "cut it with an ellipsis" in note]


def test_the_cost_card_note_in_a_window_gives_the_cost_meta_room() -> None:
    """#126: on a sub-tab the cost card's note (overview.cost.meta_window) stands where ALL's (overview.cost.meta) does, and
    its translator note gives that note's room. The rooms step measures ALL's alone, so #141's review found the window's note
    still at the room before #141: here the two notes give the same px and capitals and name the same narrowest looks, and
    the French, Spanish and Turkish reviewer questions that quote the room quote ALL's."""
    room = re.compile(r"room about (\d+) px, about (\d+) capitals")
    meta = ENGLISH_CATALOG["_note.overview.cost.meta"]
    window = ENGLISH_CATALOG["_note.overview.cost.meta_window"]
    assert room.search(window).groups() == room.search(meta).groups()
    assert "as overview.cost.meta's" in window
    looks = re.search(r"[^.]* gives it the least room, [^.]* the fewest capitals\.", meta).group(0).strip()
    assert looks in window
    docs = Path(__file__).resolve().parents[1] / "docs" / "l10n"
    px, caps = room.search(meta).groups()
    for lang in ("fr", "es", "tr"):
        quoted = re.findall(r"the cost card's note about (\d+) px, about (\d+) capitals, as `overview\.cost\.meta`",
                            (docs / f"{lang}.md").read_text(encoding="utf-8"))
        assert quoted == [(px, caps)], lang


def test_the_time_left_bar_keeps_both_texts_readable_over_the_fill_and_the_track() -> None:
    """The label and the time left each span the whole bar and are painted from one hard-stop gradient that flips where
    the fill ends (ink on the fill, the signal colour on the track), so both read from a fresh window to an empty one.
    The approved still only shows the middle: the time, in the signal colour, vanished into the fill above ~90 % left."""
    css = THEME_CSS["night_city"]
    text = re.search(r'\.nm-remain \.l, :root\[data-variant="edgerun"\] \.nm-remain \.v \{(.*?)\n\}', css, re.S)
    assert text
    body = text.group(1)
    assert "inset: 0" in body and "color: transparent" in body and "background-clip: text" in body
    assert "linear-gradient(90deg, var(--nc-ink) var(--r, 0%), var(--nc-signal) var(--r, 0%))" in body
    assert re.search(r"\.nm-remain::before \{[^}]*width: var\(--r, 0%\);[^}]*background: var\(--nc-signal\);", css)
    edgerun = themes.get_theme("night_city").variant("edgerun")
    ink, signal, track = (edgerun.extras[name] for name in ("ink", "signal", "track"))
    assert colour.contrast_ratio(ink, signal) >= 4.5, "the label and the time over the fill"
    assert colour.contrast_ratio(signal, track) >= 4.5, "the label and the time over the track"


# ── JavaScript (child processes: only with USAGE_MONITOR_UI_TESTS=1) ────────────────────────

# Loads charts.js in node (no DOM needed to build a string) and looks for text or marks drawn outside the
# chart's own width, and for text drawn over text. Text is taken as 7.9 px a character, as charts.js itself does. First
# charts.js alone, in English as the script tests have it; then as a page in French, Spanish, Turkish and the
# pseudo-locale (#99): the month, weekday and percent labels formats.js writes in each, charts.js's own legend from the
# catalog (English's where the language has none), a weekly line chart's seven weekdays, a bar chart's whole row; and once
# with French formats and long words (a long legend, a matrix's full weekday names).
CHART_BOUNDS_JS = r"""
const fs = require('fs'), vm = require('vm');
const [chartsPath, formatsPath, enPath] = process.argv.slice(1);
const CHAR = 7.9, problems = [];
const en = JSON.parse(fs.readFileSync(enPath, 'utf8')), EN = {};
Object.keys(en).filter((k) => !k.startsWith('_')).forEach((k) => { EN[k] = en[k]; });
function chartsIn(language, format, strings) {
  const box = {};
  box.window = box;
  if (language) {
    const locale = JSON.stringify({ setting: language, language, system: language, format, clock: 24, offered: ['en', language] });
    const meta = { getAttribute: (k) => (k === 'content' ? locale : null) };
    box.document = { querySelector: (sel) => (sel === 'meta[name="monitor-locale"]' ? meta : null), getElementById: () => ({}) };
    box.MonitorI18n = { language, strings: strings || {}, fallback: EN };
  }
  vm.createContext(box);
  if (language) { vm.runInContext(fs.readFileSync(formatsPath, 'utf8'), box); }
  vm.runInContext(fs.readFileSync(chartsPath, 'utf8'), box);
  return { C: box.MonitorCharts, F: language ? box.MonitorFormats.active() : null };
}
function check(name, svg) {
  const W = +svg.match(/viewBox="0 0 ([\d.]+) /)[1], texts = [];
  for (const m of svg.matchAll(/<text class="([^"]*)"(?: lang="[^"]*")? x="([-\d.]+)" y="([-\d.]+)">([^<]*)<\/text>/g)) {   // a word's lang, where it is not the page's
    const text = m[4].replace(/&(amp|lt|gt|quot|#39);/g, (e, n) => ({ amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" })[n]);
    const w = text.length * CHAR, x = +m[2];
    const l = m[1].includes('is-end') ? x - w : m[1].includes('is-mid') ? x - w / 2 : x;
    texts.push({ label: text, l: l, r: l + w, y: +m[3] });
  }
  texts.forEach((t) => { if (t.l < -0.5 || t.r > W + 0.5) problems.push(name + ': text "' + t.label + '" leaves the chart'); });
  for (const m of svg.matchAll(/<rect[^>]* x="([-\d.]+)" y="[-\d.]+" width="([\d.]+)"/g)) {
    if (+m[1] < -0.5 || +m[1] + +m[2] > W + 0.5) problems.push(name + ': a rect leaves the chart');
  }
  for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++) {
    const a = texts[i], b = texts[j];
    if (Math.abs(a.y - b.y) < 9 && a.l < b.r - 0.5 && b.l < a.r - 0.5) problems.push(name + ': "' + a.label + '" overlaps "' + b.label + '"');
  }
}
function yearOf(end) {      // 371 consecutive days up to and including `end`
  return Array.from({ length: 371 }, (_, i) => {
    const d = new Date(end.getFullYear(), end.getMonth(), end.getDate() - 370 + i);
    return { date: d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'), value: (i * 37) % 50, tip: 't' };
  });
}
const grid = Array.from({ length: 7 }, (_, r) => Array.from({ length: 24 }, (_, c) => (r * c) % 9));
const colLabels = [0, 3, 6, 9, 12, 15, 18, 21].map((h) => ({ c: h, text: String(h).padStart(2, '0') }));
const LONG = { 'chart.calendar.less': "Moins d'activité", 'chart.calendar.more': "Bien plus d'activité" };
for (const [pass, language, format, strings] of [['en'], ['fr', 'fr', 'fr-FR'], ['es', 'es', 'es-ES'], ['tr', 'tr', 'tr-TR'],
  ['pseudo', 'pseudo', 'en-US'], ['long', 'fr', 'fr-FR', LONG]]) {
  const { C, F } = chartsIn(language, format, strings);
  const day = (i) => (F ? F.upper(F.weekday(i)) : ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'][i]);
  const pct = (v) => (F ? F.percent(String(v)) : v + '%');
  const rowLabels = pass === 'long' ? ['LUNDI', 'MARDI', 'MERCREDI', 'JEUDI', 'VENDREDI', 'SAMEDI', 'DIMANCHE'] : [0, 1, 2, 3, 4, 5, 6].map(day);
  const name = (n) => (pass === 'en' ? n : pass + ' ' + n);
  for (const w of [180, 220, 260, 300, 340, 400, 500, 700, 1000]) {
    for (const label of ['AVG $26', 'AVG $9.87', 'AVG $1.2K', 'AVG $123']) {
      const costs = Array.from({ length: 30 }, (_, i) => (i * 7) % 23);
      check(name('columns ' + w + ' ' + label), C.columns(costs, { width: w, height: 132, gutterRight: 68, step: 5, pips: true, current: 29,
        tips: costs.map(String), avg: { value: 9.87, label: label },
        labels: [{ i: 29, text: 'TODAY' }, { i: 21, text: 'OCT 1' }, { i: 0, text: 'SEP 22' }] }));
    }
    check(name('line ' + w), C.line({ width: w, height: 190, xMin: 0, xMax: 100, yMin: 0, yMax: 100,
      yTicks: [0, 25, 50, 75, 100].map((v) => ({ v: v, label: pct(v), limit: v === 100 })),
      xTicks: [{ t: 0, label: day(0) }, { t: 50, label: day(3) }, { t: 100, label: day(6) }],
      marks: [{ t: 99, label: 'NOW' }, { t: 3, label: 'NOW' }],
      series: [{ kind: 'actual', points: [[0, 0], [50, 30], [99, 41]], tips: ['a', 'b', 'c'] }, { kind: 'forecast', points: [[99, 41], [100, 55]] }] }));
    if (pass !== 'en' && pass !== 'pseudo') {   // a weekly window: a weekday at each midnight (English's, the pseudo-locale's
      // too, keep today's code: their own fonts fit them, this estimate does not)
      check(name('weekly line ' + w), C.line({ width: w, height: 176, xMin: 0, xMax: 168, yMin: 0, yMax: 120,
        yTicks: [0, 25, 50, 75, 100, 120].map((v) => ({ v: v, label: pct(v), limit: v === 100 })),
        xTicks: [0, 1, 2, 3, 4, 5, 6].map((i) => ({ t: 9 + 24 * i, label: day((6 + i) % 7) })) }));
    }
  }
  for (const w of [300, 340, 400, 500, 700, 1000]) {
    const rows = ['atlas-web', 'a-very-long-folder-name-for-a-project', 'x', 'home-automation'].map((l, i) => ({ label: l, value: 10 - i, text: '$12,345.67 · 100%' }));
    check(name('hbars ' + w), C.hbars(rows, { width: w }));
    check(name('hbars valueWidth ' + w), C.hbars(rows, { width: w, valueWidth: 70 }));
    if (pass !== 'en') {   // the tool mix: ten tools and a whole row of the catalog's words, never cut
      const tools = ['Bash', 'Read', 'Edit', 'Grep', 'Glob', 'TodoWrite', 'Write', 'Task', 'WebSearch', 'WebFetch'].map((l, i) => ({ label: l, value: 1019 - i * 90, text: String(1019 - i * 90) }));
      check(name('hbars whole ' + w), C.hbars(tools.concat([{ label: '12 autres outils intégrés', value: 31, text: '31', whole: true }]), { width: w, valueWidth: 70 }));
    }
  }
  for (const w of [260, 340, 500, 700, 1000]) {
    // the last column holds the first days of a month on some end dates: its name must be pulled back inside
    for (const end of [new Date(2026, 9, 1), new Date(2026, 9, 3), new Date(2026, 9, 7), new Date(2026, 0, 2), new Date(2026, 9, 22)]) {
      check(name('calendar ' + w + ' ' + end.toDateString()), C.calendar(yearOf(end), { width: w, maxCell: 22, legend: pass === 'en' ? ['LESS', 'MORE'] : undefined }));
    }
    check(name('matrix ' + w), C.matrix(grid, { width: w, rowLabels: rowLabels, colLabels: colLabels }));
  }
}
console.log(JSON.stringify(Array.from(new Set(problems))));
"""


def node_binary() -> str:
    """The node executable. A machine without it skips these tests; CI (CI=true) fails instead, since a skipped
    script test is exactly how a broken script once shipped green. The plain run never gets here (#135): a test that starts
    node is ui_only, so one that reaches this without USAGE_MONITOR_UI_TESTS=1 lacks the mark, and fails before node starts
    (test_every_test_that_starts_node_is_gated_once finds it in the source too)."""
    if not UI_TESTS:
        pytest.fail("this test starts node, which the plain run never does: give it @ui_only (USAGE_MONITOR_UI_TESTS=1)")
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is not installed on this CI runner, so the dashboard scripts cannot be tested")
        pytest.skip("node is not installed")
    return node


@ui_only
@pytest.mark.parametrize("name", list(ALL_SCRIPTS))
def test_scripts_parse(name: str) -> None:
    run = subprocess.run([node_binary(), "--check", str(WEBUI / name)], capture_output=True, text=True, timeout=60,
                         check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-400:]


@ui_only
def test_chart_text_and_marks_stay_inside_their_chart() -> None:
    """No chart's text or mark leaves the chart and no text lies on another (CHART_BOUNDS_JS): in English as the script tests
    have it, and as a page in French, Spanish, Turkish and the pseudo-locale (#99), whose weekdays, months and percents are
    the language's, with charts.js's own legend from the catalog, and with long words (a legend, a matrix's full weekday
    names). The calendar's weekday column, the matrix's row labels, the line chart's y labels and the legend take the room
    their words need; a weekly line chart outside English leaves out an x label that would overlap; a whole row's words
    are never cut."""
    run = subprocess.run([node_binary(), "-e", CHART_BOUNDS_JS, str(WEBUI / "charts.js"), str(WEBUI / "formats.js"),
                          str(WEBUI / "i18n" / "en.json")], capture_output=True, text=True, timeout=60, check=False, encoding="utf-8",
                         env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-400:]
    assert json.loads(run.stdout) == []


# charts.js in a language (#99): its own words from the catalog, the x labels a line chart drops outside English, and the
# rows of a bar chart that are never cut. Prints one JSON object, which the chart_words fixture below reads.
CHART_LOCALE_JS = r"""
const fs = require('fs'), vm = require('vm');
const [chartsPath, formatsPath, enPath] = process.argv.slice(1);
const en = JSON.parse(fs.readFileSync(enPath, 'utf8'));
const EN = {};
Object.keys(en).filter((k) => !k.startsWith('_')).forEach((k) => { EN[k] = en[k]; });
// charts.js as a page in language (formats of the tag, the catalog's own strings, English behind them); none: charts.js alone
function chartsIn(language, format, strings) {
  const box = {};
  box.window = box;
  if (language) {
    const locale = JSON.stringify({ setting: language, language, system: language, format, clock: 24, offered: ['en', language] });
    const meta = { getAttribute: (k) => (k === 'content' ? locale : null) };
    box.document = { querySelector: (sel) => (sel === 'meta[name="monitor-locale"]' ? meta : null), getElementById: () => ({}) };
    box.MonitorI18n = { language, strings: strings || {}, fallback: EN };
  }
  vm.createContext(box);
  if (language) { vm.runInContext(fs.readFileSync(formatsPath, 'utf8'), box); }
  vm.runInContext(fs.readFileSync(chartsPath, 'utf8'), box);
  return { C: box.MonitorCharts, F: language ? box.MonitorFormats.active() : null };
}
const texts = (svg) => [...svg.matchAll(/<text class="([^"]*)"(?: lang="([^"]*)")? x="([-\d.]+)" y="([-\d.]+)">([^<]*)<\/text>/g)]
  .map((m) => ({ cls: m[1], lang: m[2] || null, x: +m[3], y: +m[4], text: m[5] }));
const head = (svg) => (svg.match(/^<svg [^>]*aria-label="([^"]*)"/) || [])[1];
const DAY = 86400000;
const days = Array.from({ length: 60 }, (_, i) => {
  const d = new Date(2026, 7, 23 + i);
  return { date: d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'), value: i % 7, tip: 't' };
});
// the words: each builder's own name, the ring, a bar's row and the calendar's legend
function words(C) {
  return {
    trend: head(C.sparkline([1, 2, 3])), line: head(C.line({ width: 300 })), columns: head(C.columns([1, 2, 3], { width: 300 })),
    bars: head(C.hbars([{ label: 'Bash', value: 3, text: '3' }], { width: 400 })), share: head(C.stackedBar([{ value: 2 }, { value: 1 }])),
    heatmap: head(C.heatmap([[0, 1]])), calendar: head(C.calendar([], {})), calendarHeatmap: head(C.calendar(days, { width: 700 })),
    matrix: head(C.matrix([[1, 2], [3, 4]], { width: 400 })), ring: head(C.ring(34.5)), ringWhole: head(C.ring(100)),
    row: (C.hbars([{ label: 'Bash', value: 3, text: '3' }], { width: 400 }).match(/<g class="mon-row[^"]*"[^>]*aria-label="([^"]*)"/) || [])[1],
    legend: texts(C.calendar(days, { width: 700 })).slice(-2).map((t) => t.text),
    given: texts(C.calendar(days, { width: 700, legend: ['FEW', 'MANY'] })).slice(-2).map((t) => t.text),
  };
}
const FRENCH = { 'chart.label.trend': 'tendance', 'chart.label.line': 'courbe', 'chart.label.columns': 'colonnes', 'chart.label.bars': 'barres',
  'chart.label.share': 'parts', 'chart.label.heatmap': 'carte de chaleur', 'chart.label.calendar': 'calendrier',
  'chart.label.calendar_heatmap': 'calendrier de chaleur', 'chart.label.matrix_heatmap': 'grille de chaleur', 'chart.ring': '{percent} pour cent',
  'chart.row': '{label} : {value}', 'chart.calendar.less': 'moins', 'chart.calendar.more': 'plus' };
const out = { words: {
  alone: words(chartsIn(null).C), english: words(chartsIn('en', 'en-US').C), french: words(chartsIn('fr', 'fr-FR', FRENCH).C),
  frenchFallback: words(chartsIn('fr', 'fr-FR').C),
  turkish: words(chartsIn('tr', 'tr-TR', { 'chart.calendar.less': 'daha az', 'chart.calendar.more': 'daha çok iş' }).C),
} };
// the x labels of a weekly line chart (a weekday at each midnight) in each language, at a card's widths
out.drop = {};
for (const [name, language, format] of [['en', 'en', 'en-US'], ['pseudo', 'pseudo', 'en-US'], ['fr', 'fr', 'fr-FR'], ['es', 'es', 'es-ES'], ['tr', 'tr', 'tr-TR'], ['alone', null, null]]) {
  const { C, F } = chartsIn(language, format);
  out.drop[name] = {};
  for (const w of [200, 260, 300, 340, 400, 500, 1000]) {
    const t0 = Date.UTC(2026, 9, 17, 15, 12);
    const ticks = Array.from({ length: 7 }, (_, i) => ({ t: Date.UTC(2026, 9, 18 + i), label: F ? F.upper(F.weekday((6 + i) % 7)) : ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][i] }));
    const svg = C.line({ width: w, height: 176, xMin: t0, xMax: t0 + 7 * DAY, yMin: 0, yMax: 100, xTicks: ticks,
      yTicks: [0, 25, 50, 75, 100].map((v) => ({ v, label: F ? F.percent(String(v)) : v + '%', limit: v === 100 })) });
    // each tick's label where it would be (the first starts at its grid line, the last ends there, the others centred;
    // 7.9 px a character, as charts.js measures without a page) and whether it is drawn
    const xs = texts(svg).filter((t) => t.y === 168);
    const gridX = [...svg.matchAll(/<line class="mon-grid" x1="([\d.]+)" x2="\1" /g)].map((m) => +m[1]);
    out.drop[name][w] = { ticks: ticks.map((t) => t.label), drawn: xs.map((t) => t.text), grid: gridX.length,
      boxes: ticks.map((t, i) => {
        const tw = t.label.length * 7.9, x = gridX[i];
        const l = i === 0 ? x : i === ticks.length - 1 ? x - tw : x - tw / 2;
        return [l, l + tw, xs.some((d) => d.text === t.label && Math.abs(d.x - x) < 0.06)];
      }) };
  }
}
// a bar chart's rows: a data name too long for its column is cut in its middle (its row's label keeps it whole); a row
// of the catalog's words (whole) is never cut, its column grown to it; a whole row that fits changes nothing
{
  const { C } = chartsIn('fr', 'fr-FR');
  const name = 'atlas-web-packages-design-system-and-tokens';
  const rows = [{ label: name, value: 5, text: '1,00 $', tip: name + ' : 1,00 $' }, { label: '12 autres outils intégrés de Claude Code', value: 3, text: '3', whole: true, alt: true }];
  const svg = C.hbars(rows, { width: 500, valueWidth: 70 });
  const plain = C.hbars(rows.map((r) => Object.assign({}, r, { whole: false })), { width: 500, valueWidth: 70 });
  const fits = [{ label: 'Bash', value: 5, text: '5' }, { label: '2 other built-in tools', value: 3, text: '3', alt: true }];
  out.rows = {
    labels: texts(svg).filter((t) => t.x === 0).map((t) => t.text),
    rowLabels: [...svg.matchAll(/<g class="mon-row[^"]*"[^>]*aria-label="([^"]*)"/g)].map((m) => m[1]),
    bar: +(svg.match(/<rect class="mon-(?:track|mark)[^"]*" x="([\d.]+)"/) || [])[1],
    plainBar: +(plain.match(/<rect class="mon-(?:track|mark)[^"]*" x="([\d.]+)"/) || [])[1],
    plainLabels: texts(plain).filter((t) => t.x === 0).map((t) => t.text),
    fitsSame: C.hbars(fits.map((r, i) => Object.assign({ whole: i === 1 }, r)), { width: 700, valueWidth: 70 }) === C.hbars(fits, { width: 700, valueWidth: 70 }),
  };
}
// a page that measures (#99's review): a text's width by its probe's lang, 6 px a character in English and 8 in the page's
// Turkish, so a whole row marked lang="en" is measured, and its label cut or not, in English's widths
{
  const element = (tag) => ({ localName: tag, attributes: {}, parentNode: null, textContent: '',
    setAttribute(k, v) { this.attributes[k] = String(v); }, removeAttribute(k) { delete this.attributes[k]; },
    getAttribute(k) { return k in this.attributes ? this.attributes[k] : null; },
    appendChild(c) { c.parentNode = this; return c; }, insertBefore(c) { c.parentNode = this; return c; },
    getComputedTextLength() { return String(this.textContent).length * (this.attributes.lang === 'en' ? 6 : 8); } });
  const locale = JSON.stringify({ setting: 'tr', language: 'tr', system: 'tr', format: 'tr-TR', clock: 24, offered: ['en', 'tr'] });
  const meta = { getAttribute: (k) => (k === 'content' ? locale : null) };
  const box = { document: { head: element('head'), body: element('body'), documentElement: element('html'), getElementById: () => null,
    querySelector: (sel) => (sel === 'meta[name="monitor-locale"]' ? meta : null), createElement: element, createElementNS: (_ns, tag) => element(tag) },
    MonitorI18n: { language: 'tr', strings: {}, fallback: EN }, getComputedStyle: () => ({ getPropertyValue: () => '' }) };
  box.window = box;
  vm.createContext(box);
  vm.runInContext(fs.readFileSync(formatsPath, 'utf8'), box);
  vm.runInContext(fs.readFileSync(chartsPath, 'utf8'), box);
  const C = box.MonitorCharts;
  const other = { label: '12 other built-in tools', value: 3, text: '3', whole: true };        // 23 characters: 138 px in English, 184 in Turkish
  const bar = (svg) => +(svg.match(/<rect class="mon-(?:track|mark)[^"]*" x="([\d.]+)"/) || [])[1];
  const label = (svg) => texts(svg).filter((t) => t.x === 0).map((t) => [t.text, t.lang]).slice(-1)[0];
  const draw = (lang, whole) => C.hbars([{ label: 'Bash', value: 5, text: '5' }, Object.assign({}, other, { lang, whole })], { width: 300, valueWidth: 70 });
  out.measured = { en: [bar(draw('en', true)), label(draw('en', true))], tr: [bar(draw(undefined, true)), label(draw(undefined, true))],
    enAgain: [bar(draw('en', true)), label(draw('en', true))], enCut: label(draw('en', false)) };
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def chart_words() -> dict[str, Any]:
    """What CHART_LOCALE_JS found: charts.js's words, a weekly chart's x labels and a bar chart's rows, by language."""
    run = subprocess.run([node_binary(), "-e", CHART_LOCALE_JS, str(WEBUI / "charts.js"), str(WEBUI / "formats.js"), str(WEBUI / "i18n" / "en.json")],
                         capture_output=True, text=True, timeout=60, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"},
                         creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


@ui_only
def test_charts_take_their_words_from_the_catalog(chart_words: dict[str, Any]) -> None:
    """#99: charts.js writes its own words from the catalog: each builder's name when the page gives none, the ring's, a
    bar's row when it has no tip of its own ({label}: {value}) and the calendar's legend, the legend in the capitals of the
    language its words come from (Turkish DAHA ÇOK İŞ), the ring's number in the page's format (34,5). A French page whose
    catalog lacks them shows English's (LESS, MORE), and a legend the page passes is drawn as given. charts.js alone (no
    formats, no catalog: the script tests) and with English's catalog writes today's English."""
    words = chart_words["words"]
    english = {"trend": "trend", "line": "line chart", "columns": "columns", "bars": "bars", "share": "share", "heatmap": "heatmap",
               "calendar": "calendar", "calendarHeatmap": "calendar heatmap", "matrix": "matrix heatmap", "ring": "34.5 percent",
               "ringWhole": "100 percent", "row": "Bash: 3", "legend": ["LESS", "MORE"], "given": ["FEW", "MANY"]}
    assert words["alone"] == english
    assert words["english"] == english
    assert words["french"] == {"trend": "tendance", "line": "courbe", "columns": "colonnes", "bars": "barres", "share": "parts",
                               "heatmap": "carte de chaleur", "calendar": "calendrier", "calendarHeatmap": "calendrier de chaleur",
                               "matrix": "grille de chaleur", "ring": "34,5 pour cent", "ringWhole": "100 pour cent", "row": "Bash : 3",
                               "legend": ["MOINS", "PLUS"], "given": ["FEW", "MANY"]}
    assert words["frenchFallback"] == dict(english, ring="34,5 percent")
    assert words["turkish"]["legend"] == ["DAHA AZ", "DAHA ÇOK İŞ"]


@ui_only
def test_the_line_chart_drops_an_x_label_rather_than_overlap(chart_words: dict[str, Any]) -> None:
    """#99 (decision 2 of the build): outside English, a line chart's x label that would overlap one already placed (a gap
    under 0) is left out, the first and the last kept and every tick's grid line still drawn: French weekdays at 300 px
    (DIM. LUN. MAR. ...) overlapped. English (and the pseudo-locale, whose weekdays are English's) takes today's code: every
    label drawn at every width, overlapping or not (its own fonts are narrower than this test's 7.9 px a character)."""
    drop = chart_words["drop"]
    for name, widths in drop.items():
        for width, seen in widths.items():
            assert seen["grid"] == 7, (name, width)
            if name in ("en", "pseudo", "alone"):
                assert seen["drawn"] == seen["ticks"], (name, width)
                continue
            assert seen["drawn"][0] == seen["ticks"][0] and seen["drawn"][-1] == seen["ticks"][-1], (name, width)
            assert [t for t in seen["ticks"] if t in seen["drawn"]] == seen["drawn"], (name, width)       # in order, none new
            drawn = [(l, r) for l, r, shown in seen["boxes"] if shown]
            assert len(drawn) == len(seen["drawn"]), (name, width)
            # no two drawn labels overlap (touching is fine), and each one left out overlapped a label that is drawn
            assert all(a[1] <= b[0] for a, b in zip(sorted(drawn), sorted(drawn)[1:])), (name, width, seen["drawn"])
            for l, r, shown in seen["boxes"]:
                assert shown or any(l < dr and r > dl for dl, dr in drawn), (name, width, seen["drawn"], l, r)
    assert len(drop["fr"]["300"]["drawn"]) < 7 and drop["fr"]["1000"]["drawn"] == drop["fr"]["1000"]["ticks"]
    assert drop["en"]["300"]["ticks"] == ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
    assert drop["fr"]["300"]["ticks"][:2] == ["DIM.", "LUN."]


@ui_only
def test_a_whole_row_is_never_cut_and_names_still_are(chart_words: dict[str, Any]) -> None:
    """#99: a bar chart's row of the catalog's words (whole: Efficiency's "N other built-in tools", which app.js marks whole
    outside English only) is drawn whole, its label column grown to it, so a translation is never cut; a data name too long
    for the column (a folder, a model) is still cut in its middle, its row's label holding it whole. A whole row that fits
    draws the chart as before, byte for byte; English's row is not whole, and is cut as it always was
    (test_the_tool_mix_draws_englishs_other_row_as_before)."""
    rows = chart_words["rows"]
    name = "atlas-web-packages-design-system-and-tokens"
    assert rows["labels"][1] == "12 autres outils intégrés de Claude Code"
    assert "…" in rows["labels"][0] and rows["labels"][0] != name
    assert rows["rowLabels"][0] == name + " : 1,00 $"
    assert rows["bar"] > rows["plainBar"]
    assert "…" in rows["plainLabels"][1]                          # the same row not marked whole is cut
    assert rows["fitsSame"] is True
    # measured in its own language (charts.js's probe takes the row's lang): English's 6 px a character on a page whose own
    # text is 8, so its column is 140 px, not 186, and the row is still whole; without the mark, the page's language's widths
    measured = chart_words["measured"]
    assert measured["en"] == measured["enAgain"] == [150, ["12 other built-in tools", "en"]], measured
    assert measured["tr"] == [196, ["12 other built-in tools", None]], measured
    assert "…" in measured["enCut"][0] and measured["enCut"][1] == "en"


def test_every_key_charts_js_uses_is_in_english() -> None:
    """#99: charts.js asks the catalog for its words with word("key", "English"): each key a literal that en.json has, its
    literal (the words with no catalog: the script tests) English's text as charts.js shows it (the legend's in capitals),
    and every chart.* key of en.json asked for, so none is left over."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    code = strip_comments(CHARTS)
    calls = re.findall(r'(?<![\w.$])(?<!function )word\(([^,)]*)(?:,\s*([^)]*))?\)', code)
    assert calls
    used = set()
    for key, literal in calls:
        assert re.fullmatch(r'"[a-z_.]+"', key), ("a key that is not a literal", key)
        key = key.strip('"')
        assert key in english, key
        assert re.fullmatch(r'"[^"]*"', literal.strip()), (key, literal)
        text = literal.strip()[1:-1]
        assert text in (english[key], casing.upper(english[key], "en")), (key, text, english[key])
        used.add(key)
    assert used == {key for key in english if key.startswith("chart.")}, sorted({key for key in english if key.startswith("chart.")} ^ used)


class Markup(HTMLParser):
    """The tags and text of a piece of the page's markup, as a browser would read them."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def find(self, tag: str) -> list[dict[str, str | None]]:
        return [attrs for name, attrs in self.tags if name == tag]


# Every format tag of French, Spanish and Turkish (#91): webui_checks.js writes the page's money boxes in each.
CLDR_TAGS = sorted(set(cldr.REGIONS) | {i18n.BASE_FORMATS[language] for language in cldr.BASES})


@pytest.fixture(scope="module")
def checks() -> dict[str, Any]:
    """What tests/webui_checks.js found out by running formats.js, charts.js and app.js (one node run for the module)."""
    run = subprocess.run([node_binary(), str(CHECKS_JS), str(WEBUI), json.dumps(CLDR_TAGS)], capture_output=True,
                         text=True, timeout=60, check=False, encoding="utf-8", creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


HOSTILE = "<img src=x onerror=alert(1)> \"quoted\" 'single' & done"


@ui_only
def test_esc_leaves_no_markup_in_session_titles_folder_names_and_chart_labels(checks: dict[str, Any]) -> None:
    assert checks["esc"] == "&lt;img src=x onerror=alert(1)&gt; &quot;quoted&quot; &#39;single&#39; &amp; done"
    assert checks["escNull"] == "||0"
    page = Markup(checks["sessionsTable"])
    assert page.find("img") == [] and page.find("b") == []             # nothing in a title or a folder became a tag
    cells = [attrs for attrs in page.find("td") if "lead" in (attrs.get("class") or "")]
    assert cells and cells[0]["title"].startswith(HOSTILE + " · <m> · 1 pull request")   # the attribute holds it whole
    assert HOSTILE in page.text                                                         # and the cell shows it as text
    assert "<b>name</b>" in page.text and any(a.get("title") == 'p"q<' for a in page.find("td"))
    svg = Markup(checks["chartLabelMarkup"])
    assert svg.find("img") == [] and svg.find("b") == []
    assert any(a.get("aria-label") == HOSTILE for a in svg.find("g"))                    # charts.js escapes its own labels
    assert "Untitled session" in Markup(checks["sessionsTableUntitled"]).text


@ui_only
def test_a_heat_map_says_how_many_columns_it_has_and_says_it_right(checks: dict[str, Any]) -> None:
    """The motion layer wipes a heat map on a column at a time and reads that count from one attribute (data-cols) on the
    svg, so it never walks the ~540 cells of a year. The count has to be the columns the cells really sit in."""
    found = checks["heatCols"]
    assert found["calendar"]["said"] == found["calendar"]["drawn"] == 54          # 371 days from a Friday: 54 week columns
    assert found["matrix"]["said"] == found["matrix"]["drawn"] == 24              # one column an hour
    assert found["empty"] is None                                                 # an empty calendar draws nothing to wipe
    assert found["other"] == [None, None]                                         # no other chart carries one


FOLDERS = ["se-infolcd-apex-advanced", "se-infolcd-apex-update", "se-infolcd-apex-server", "SpaceEngineersModSDK",
           "claude-usage-monitor", "x"]
ELLIPSIS = "…"


@ui_only
@pytest.mark.parametrize("per_char", ["6", "7.9", "9"])
def test_chart_labels_are_cut_to_the_measured_width_in_the_middle(checks: dict[str, Any], per_char: str) -> None:
    """The label column assumed 7.9 px a character and cut the end off, so with Gates' proportional font three
    different folders all read "se-infolcd-apex-..." while the column had room to spare."""
    shown = checks["labels"][per_char]
    room = 138 - 2                                          # the label column of a 406 px chart, less the margin
    for original, label in zip(FOLDERS, shown):
        assert len(label) * float(per_char) <= room + 1e-9 or label == original[:1] + ELLIPSIS, (original, label)
        if len(original) * float(per_char) <= room:
            assert label == original                        # what fits is never touched
        else:
            assert ELLIPSIS in label and label.startswith(original[:6]) and label.endswith(original[-4:]), (original, label)
    assert len(set(shown[:3])) == 3                         # the three told apart by their ends stay told apart


@ui_only
def test_a_narrow_chart_still_tells_the_long_names_apart(checks: dict[str, Any]) -> None:
    narrow = checks["labelsNarrow"]
    assert len(set(narrow[:3])) == 3 and all(ELLIPSIS in label for label in narrow[:5])
    assert narrow[5] == "x"


@ui_only
def test_the_value_text_is_measured_and_the_measure_is_asked_again_after_refresh(checks: dict[str, Any]) -> None:
    assert checks["barWidth"]["six"] == 406 - 138 - (72 + 2) - 20             # 12 characters of 6 px, plus 2
    assert checks["barWidthStale"] == checks["barWidth"]["six"]               # answers are kept between passes
    assert checks["barWidthWide"] == 406 - 138 - (120 + 2) - 20               # and asked again after refresh()


def test_no_chart_guesses_a_text_width_from_its_length_any_more() -> None:
    code = strip_comments(CHARTS)
    assert code.count(".length * CHAR_W") == 1                              # only textWidth()'s fallback, where there is no page
    assert code.count("textWidth(") >= 6 and "function fitLabel(" in code


@ui_only
def test_percent_formats_scale_a_ratio_to_a_percentage(checks: dict[str, Any]) -> None:
    assert checks["fmtRate"] == ["87.0%", "0.0%", "100.0%", "--", "87.65%"]     # a cache hit rate of 0.87 is 87 %, not 0.9
    assert checks["fmtPct"] == ["12%", "13%", "12.3%", "--"]


@ui_only
def test_the_model_mix_is_shown_in_percent_of_cost(checks: dict[str, Any]) -> None:
    assert checks["modelShares"] == [75, 25]                                    # the report's share is 0..1
    page = Markup(checks["modelMixCard"])
    values = [t for t in page.text if t.endswith("%")]
    assert values == ["75%", "25%"]
    assert len([a for a in page.find("i") if a.get("class") == "on"]) == 15 + 5         # 20 cells, 15 and 5 lit
    assert checks["cacheHit"] == pytest.approx(0.6) and checks["multiplier"] == pytest.approx(0.4)


@ui_only
def test_the_page_calls_a_pace_what_the_widgets_and_the_pacing_report_call_it(checks: dict[str, Any]) -> None:
    assert checks["paceBand"] == windows.PACE_BAND_POINTS == 10
    names = {"ahead": "ahead", "behind": "behind", "on_pace": "on_pace"}
    for delta, (kind, diff) in checks["pace"].items():
        assert diff == pytest.approx(float(delta))
        assert kind == names[widget_model.pace_for(50 + float(delta), 0.5)], delta
    assert checks["pace"]["7"][0] == "on_pace" and checks["pace"]["9"][0] == "on_pace"
    assert checks["pace"]["10"][0] == "on_pace" and checks["pace"]["11"][0] == "ahead"
    assert checks["pace"]["-10"][0] == "on_pace" and checks["pace"]["-11"][0] == "behind"


def test_the_pace_band_in_the_script_is_the_one_in_the_data_layer() -> None:
    match = re.search(r"var PACE_BAND = (\d+);", APP_CODE)
    assert match and float(match.group(1)) == windows.PACE_BAND_POINTS
    assert "diff > 10" not in APP_CODE and "diff < -10" not in APP_CODE          # no second copy of the number


@ui_only
def test_real_money_is_shown_in_the_currency_the_account_is_billed_in(checks: dict[str, Any]) -> None:
    def amounts(html: str) -> tuple[str, str]:
        page = Markup(html)
        big = next(text for text in page.text if re.search(r"\d", text) and "used" not in text and not text.startswith("Of"))
        of = next(text for text in page.text if text.startswith("Of "))       # limits.credits.of, in natural case (#98)
        return big, of

    assert amounts(checks["spend"]["EUR"]) == ("\u20ac12.50", "Of \u20ac50.00")      # the toast says "Used 12.50 of 50.00 EUR"
    assert amounts(checks["spend"]["GBP"]) == ("\u00a312.50", "Of \u00a350.00")
    assert amounts(checks["spend"]["USD"]) == ("$12.50", "Of $50.00")
    assert amounts(checks["spend"]["none"]) == ("$12.50", "Of $50.00")            # no currency reported: read as USD
    assert amounts(checks["spend"]["lower"]) == ("\u20ac12.50", "Of \u20ac50.00")
    assert amounts(checks["spend"]["bad"]) == ("12.50 EURO", "Of 50.00 EURO")      # a code the browser cannot use
    assert amounts(checks["spend"]["jpy"]) == ("\u00a513", "Of \u00a550")          # whole units where the currency has none
    assert checks["fmtMoney"] == ["\u20ac1,234.50", "--", "$0.00"]
    assert checks["fmtUsdUnchanged"] == ["$12.50", "$1,235"]                       # API-equivalent cost stays dollars


@ui_only
@pytest.mark.parametrize(("ratio", "cells", "lit", "part", "unit"), [
    ("0", 1, 0, None, 1), ("0.01", 1, 0, None, 1), ("1", 1, 1, None, 1), ("2.3", 3, 2, "30", 1),
    ("23.5", 24, 23, "50", 1), ("24", 24, 24, None, 1),
    ("24.5", 13, 12, "25", 2), ("28.15", 15, 14, "7", 2), ("30.5", 16, 15, "25", 2),     # a $20 plan at $609
    ("48", 24, 24, None, 2), ("100", 20, 20, None, 5), ("1000", 24, 23, "81", 42),
])
def test_the_plan_multiple_keeps_growing_past_24_months(checks: dict[str, Any], ratio: str, cells: int, lit: int,
                                                        part: str | None, unit: int) -> None:
    """It was a solid row of 24 cells from 24 months on, whatever the multiple: 30.5x and 100x looked the same."""
    row = checks["ratio"][ratio]
    assert (row["count"], row["on"], row["part"], row["scale"]) == (cells, lit, part, unit)
    caption = f"1 cell = {unit} month{'' if unit == 1 else 's'} of Pro plan"
    assert row["note"] == caption
    assert row["label"] == ("r" if unit == 1 else f"r, 1 cell = {unit} months")


@ui_only
def test_the_link_row_is_ok_only_while_the_link_is_live(checks: dict[str, Any]) -> None:
    """Gates drew every failed state ("Sign-in needed", "Offline", ...) in the ok green beside a grey pill."""
    link = checks["link"]
    assert link["live"] == "ok"
    for status in ("loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "nolink", "nostate"):
        assert link[status] == "is-down", status


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_styles_the_down_link_value(theme_id: str) -> None:
    css = THEME_CSS[theme_id]
    assert re.search(r"\.nm-kv b\.ok, \.nm-kv b\.is-down \{", css), theme_id        # the lamp beside the word keeps its layout


def test_gates_greys_the_down_link_value_like_the_pill_beside_it() -> None:
    css = THEME_CSS["gates"]
    assert re.search(r"\.nm-kv b\.is-down \{ color: var\(--text-dim\); \}", css)
    assert re.search(r"\.nm-uplink\.is-down \{ color: var\(--text-dim\);", css)
    assert re.search(r"\.nm-kv b\.ok \{ color: var\(--ok\); \}", css)
    assert not re.search(r"\.nm-kv b\.is-down[^{]*\{[^}]*var\(--ok\)", css)


@ui_only
def test_the_price_override_wins_where_a_price_is_used_and_the_detected_price_stays_known(checks: dict[str, Any]) -> None:
    price = checks["price"]
    assert price["detected"] == [100, 100]
    assert price["override"] == [50, 100]            # the settings hint reads the detected one, the reports the override
    assert price["overrideFallback"] == 50
    assert "<span>Price</span><b>$50 / mo</b>" in price["pipeline"]      # natural case: Nostromo and Night City's CSS sets the capitals (#99)
    assert price["cleared"] == [100, 100]


@ui_only
def test_the_plan_price_hint_says_what_the_latest_state_says(checks: dict[str, Any]) -> None:
    """The hint was built once, with the page. Loaded on #settings that is before the first state, and a first sign-in or a new
    plan changes the plan under a page that is open, so it kept the text of that moment until Settings was left (#46)."""
    hint = checks["planHint"]

    def said(detected: str, writes: int) -> dict[str, Any]:
        return {"text": f"USD a month. Blank uses the detected price ({detected}).", "writes": writes}

    assert hint["before"] == said("no price known", 0)
    assert hint["firstState"] == said("Max 5x, $100 a month", 1)
    assert hint["sameState"] == said("Max 5x, $100 a month", 1)         # a poll that changes nothing writes nothing
    assert hint["override"] == said("Max 5x, $100 a month", 1)          # the override is not the detected price
    assert hint["newPlan"] == said("Max 20x, $200 a month", 2)
    assert hint["noPrice"] == said("no price known", 3)
    assert hint["signedIn"] == said("Pro, $20 a month", 4)
    assert hint["noPlan"] == said("no price known", 5)
    hostile = hint["hostileName"]
    assert "<img" in hostile and hint["hostile"] == said(f"{hostile}, $20 a month", 6)    # a plan name is text, on update
    assert hint["drawnAgain"] == said(f"{hostile}, $20 a month", 6)     # the page draws the same words, so nothing is written over them
    assert hint["drawnEscaped"] is True and hint["asMarkup"] == 0       # and on first paint


@ui_only
def test_the_settings_update_line_is_about_the_release_on_offer(checks: dict[str, Any]) -> None:
    """Nothing cleared what the last click said, so a release found later stood beside "You are up to date." or the skip of an
    older one until the window closed (#47). The banner already kept its text to one release. The lines are the catalog's in
    natural case since #97 (Nostromo and Night City set them in capitals by CSS)."""
    line = checks["updateLine"]

    def offered(version: str) -> dict[str, Any]:
        return {"line": f"Version {version} is available.", "install": True}

    assert line["upToDate"] == {"line": "You are up to date.", "install": False}
    assert line["foundLater"] == offered("2.3.0")
    assert line["checking"] == {"line": "Checking\u2026", "install": True}            # a state on the way changes nothing
    assert line["checked"] == {"line": "An update is available.", "install": True}
    assert 'role="status"></p>' in line["banner"]                                      # a check's words stay out of the banner
    assert line["linkLost"] == {"line": "Check failed: the dashboard lost its link", "install": True}
    assert line["noGithub"] == {"line": "Could not reach GitHub; try again later.", "install": True}
    assert line["newerAfterThat"] == offered("2.4.0")
    assert line["skipped"] == {"line": "This version will be skipped.", "install": True}
    assert line["newerAfterSkip"] == offered("2.5.0")
    assert line["installing"] == {"line": "Opened the release page in your browser.", "install": True}
    assert line["newerAfterInstall"] == offered("2.6.0")
    assert line["installSkipped"] == {"line": "Opened the release page in your browser.", "install": True}   # a click on a skipped
    assert line["skipSkipped"] == {"line": "This version will be skipped.", "install": True}                 # release gets its answer


@ui_only
def test_the_start_with_windows_note_follows_the_state(checks: dict[str, Any]) -> None:
    """A dev instance loaded on #settings is drawn before the state says it is one, so the note said what a real install does (#47)."""
    hint = checks["startupHint"]
    normal, dev = "Run the monitor when you sign in.", "Dev instance: this is not saved to Windows."
    assert hint["before"] == {"text": normal, "writes": 0}
    assert hint["dev"] == {"text": dev, "writes": 1}
    assert hint["sameState"] == {"text": dev, "writes": 1}
    assert hint["notDev"] == {"text": normal, "writes": 2}
    assert hint["drawnAgain"] == {"text": dev, "writes": 3}                              # the page draws the same words itself


@ui_only
def test_a_supporters_list_that_failed_is_asked_for_at_the_next_visit(checks: dict[str, Any]) -> None:
    """One failed ask stayed "unavailable" until the window closed, though the monitor only holds a failure for five minutes (#47)."""
    list_ = checks["supporters"]
    assert list_["failed"] == {"asks": 1, "unavailable": True, "named": False}
    assert list_["sameVisit"] == {"asks": 1, "unavailable": True, "named": False}        # a new state asks nothing
    assert list_["nextVisit"] == {"asks": 2, "unavailable": False, "named": True}
    assert list_["visitAfterThat"] == {"asks": 2, "unavailable": False, "named": True}   # one that worked is not asked for again
    assert list_["linkLost"] == {"asks": 3, "unavailable": True, "named": False}
    assert list_["afterLinkLost"] == {"asks": 4, "unavailable": False, "named": True}


@ui_only
def test_the_time_left_in_a_window_is_a_bar_the_themes_may_draw(checks: dict[str, Any]) -> None:
    """Edgerun's approved limit card has a TIME REMAINING bar where the other themes have the RESETS and IN facts."""
    def bar(html: str) -> tuple[dict[str, str | None], list[str]]:
        page = Markup(html)
        (div,) = [attrs for attrs in page.find("div") if attrs.get("class") == "nm-remain"]
        return div, page.text

    remain = checks["remain"]
    div, text = bar(remain["mid"])
    assert div["style"] == "--r:75.0%" and div["role"] == "img"                      # the share of the window that is left
    assert div["aria-label"].startswith("Time remaining 3 H 45 M, resets ") and div["title"] == div["aria-label"]
    assert text == [ENGLISH_CATALOG["limit.remain.title"], "3 H 45 M"]               # the label in natural case (#98), the time a badge
    assert bar(remain["fresh"])[0]["style"] == "--r:100.0%" and bar(remain["fresh"])[1][1] == "5 H 0 M"
    assert bar(remain["week"])[0]["style"] == "--r:50.0%" and bar(remain["week"])[1][1] == "3 D 12 H"
    done, text = bar(remain["done"])
    assert done["style"] == "--r:0.0%" and text[1] == "NOW"                           # a finished window is an empty bar
    assert remain["none"] == ""                                                       # no reset time, nothing to draw
    card = remain["card"]
    assert card.index('class="nm-row2"') < card.index('class="nm-remain"') < card.index('class="nm-pace"')
    assert "<span>Resets <b>" in card and re.search(r"<span>In \d+ h \d+ m</span>", card)   # the other themes read the facts


# ── The Efficiency page, under its old name too ───────────────────────────────────

def test_the_efficiency_page_is_called_efficiency_wherever_a_user_reads_it() -> None:
    assert '{ key: "efficiency" }' in APP_CODE and 'tLine("heading.efficiency.title")' in APP_CODE
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert english["heading.efficiency.title"] == english["shell.nav.efficiency"] == "Efficiency"         # #98: the catalog's
    assert '<a href="#efficiency" data-page="efficiency"><i>04</i><span data-i18n="shell.nav.efficiency">Efficiency</span></a>' in INDEX
    visible = strip_comments(APP + INDEX + "".join(THEME_CSS.values()))
    assert "nerds only" not in visible.lower() and "NERDS ONLY" not in visible
    assert 'PAGE_ALIASES = { nerds: "efficiency" }' in APP_CODE            # an old link or bookmark still opens it
    assert 'data-page="efficiency"' in THEME_CSS["gates"] and 'data-page="nerds"' not in THEME_CSS["gates"]


@ui_only
def test_an_old_nerds_link_still_opens_the_efficiency_page(checks: dict[str, Any]) -> None:
    assert checks["pageKeys"] == PAGES
    assert checks["alias"] == "efficiency" and checks["aliasNew"] == "efficiency"
    assert checks["aliasUnknown"] == "overview"


@ui_only
def test_the_dashboards_choices_come_from_the_page_and_are_saved_in_the_monitors_settings(checks: dict[str, Any]) -> None:
    """#54: the page reads the choices the server put in it, and saves each change through POST /api/settings."""
    loaded = {"costWindow": "month", "efficiencyWindow": "week", "folderMode": "launch", "calMetric": "cost", "matrixMetric": "cost",
              "overviewScope": "all"}
    assert checks["prefsAfterOldNameAlone"] == {"costWindow": "cycle", "efficiencyWindow": "cycle", "folderMode": "folder",
                                                "calMetric": "cost", "matrixMetric": "cost",
                                                "overviewScope": "all"}   # nerdsWindow is not carried over
    assert checks["loadedPrefs"] == loaded                          # an unknown value ("bogus") and an old name are skipped
    assert checks["loadedPrefsAfterJunk"] == loaded                 # nothing that is not a set of choices changes them
    assert checks["prefChoices"] == {name: list(values) for name, values in server.DASHBOARD_PREF_CHOICES.items()}
    assert checks["savedPrefsWithoutMeta"] is None
    # Only the choice that changed is sent: the server merges it into the ones it holds, so windows never undo each other's.
    assert checks["savedPrefsPost"] == [{"url": "/api/settings", "method": "POST", "token": True,
                                         "body": {"dashboard_prefs": {"costWindow": "month"}}}]
    assert checks["savedPrefsUnknown"] == [] and checks["segmentUnknown"] == []
    assert checks["segmentPost"] == [{"url": "/api/settings", "method": "POST", "token": True,
                                      "body": {"dashboard_prefs": {"folderMode": "folder"}}}]
    assert checks["segmentShown"]["folderMode"] == "folder"
    assert checks["savedPrefsFromMeta"] == {"costWindow": "week", "calMetric": "tokens", "folderMode": "nope"}
    assert checks["prefsFromMeta"] == {"costWindow": "week", "efficiencyWindow": "cycle", "folderMode": "folder",
                                       "calMetric": "tokens", "matrixMetric": "cost", "overviewScope": "all"}
    assert checks["savedPrefsBadMeta"] is None and checks["savedPrefsEmptyMeta"] is None


# ── The Overview's sub-tabs (#126) ────────────────────────────────────────────────────────────────────────────

SUB_ALL = ["all", "All", "every limit window"]
SUB_SESSION = ["session", "5H", "5-hour window"]
SUB_WEEKLY = ["weekly", "7D", "7-day window"]
SUB_SCOPED = ["scoped", "Fable", "its weekly limit"]


def sub_day(ms: float) -> str:
    """A day as the node checks' English page writes it in a cost card's note (dayLabel in capitals: "DEC 21"), kept whole on
    its line by a no-break space (#126's review)."""
    from datetime import datetime
    day = datetime.fromtimestamp(ms / 1000)           # node and this process read the same local day
    return f"{day.strftime('%b').upper()}\u00a0{day.day}"


@ui_only
def test_the_overviews_sub_tabs_show_while_a_limit_is_reported_and_this_pc_has_claude_code(checks: dict[str, Any]) -> None:
    """Chris's answers on #126: ALL, 5H while the session limit is reported, 7D while the weekly one is, and one tab for the
    first scoped limit, named by its model as the usage API names it. No row (the page as it always was) before the first
    state, without a usage reply, with no limit, or while this PC has no Claude Code activity (the plan's critic, M1: every
    tab's cards would say there is nothing to count); no scoped tab for a scope that is not a weekly limit's model (M2: a
    surface, an unnamed scope, a legacy window that comes first, the placeholder before the reply)."""
    tabs = checks["subtabs"]["tabs"]
    assert tabs["noState"] == tabs["noUsage"] == tabs["noLimits"] == tabs["limitsOnly"] == []
    assert tabs["full"] == tabs["twoScoped"] == [SUB_ALL, SUB_SESSION, SUB_WEEKLY, SUB_SCOPED]   # one tab, the first's
    for case in ("noScoped", "surface", "unnamed", "legacyFirst", "placeholder"):
        assert tabs[case] == [SUB_ALL, SUB_SESSION, SUB_WEEKLY], case
    assert tabs["sessionOnly"] == [SUB_ALL, SUB_SESSION] and tabs["scopedOnly"] == [SUB_ALL, SUB_SCOPED]
    assert "nm-subtabs" not in checks["subtabs"]["headNoState"] and checks["subtabs"]["gridNoUsage"] is None


@ui_only
def test_the_sub_tabs_are_a_tab_list_with_one_tab_stop_whose_panel_is_the_overviews_grid(checks: dict[str, Any]) -> None:
    """The tab pattern (the plan's 2): the row is a tab list named "Limit window", each tab a button with role tab, the chosen
    one selected and the only Tab stop, each naming the grid it controls, which is the tab panel the chosen tab labels. A tab
    holds its word as its own text (a look sets its case) and again in data-word; its name is its word and the window it
    counts, the word first (WCAG 2.5.3). The heading and the sentence stay the page's own on every tab (the plan's critic,
    H1). On a French page the scoped tab is a name (translate="no") and English's words are marked."""
    sub = checks["subtabs"]
    for head, chosen in ((sub["head"], "all"), (sub["headSession"], "session")):
        page = Markup(head)
        row = [a for a in page.find("div") if a.get("role") == "tablist"]
        assert row == [{"class": "nm-subtabs nm-seg", "role": "tablist", "aria-label": "Limit window"}]
        tabs = page.find("button")
        assert [t["data-scope"] for t in tabs] == ["all", "session", "weekly", "scoped"]
        for tab, (scope, word, window) in zip(tabs, (SUB_ALL, SUB_SESSION, SUB_WEEKLY, SUB_SCOPED)):
            on = scope == chosen
            assert tab == {"type": "button", "role": "tab", "id": f"ov-tab-{scope}", "data-scope": scope, "data-fid": f"ov-tab-{scope}",
                           **({"class": "on"} if on else {}), "aria-selected": "true" if on else "false", "aria-controls": "ov-panel",
                           "tabindex": "0" if on else "-1", "aria-label": f"{word}, {window}", "data-word": word}
        assert "".join(page.text) == "OverviewAll5H7DFableSession telemetry for the current window. Pace is usage against elapsed time."
        assert head.index('<h1 class="nm-h1">') < head.index('class="nm-subtabs') < head.index('<p class="nm-sub">')
    assert sub["gridAll"] == {"id": "ov-panel", "role": "tabpanel", "aria-labelledby": "ov-tab-all"}
    assert sub["gridSession"] == {"id": "ov-panel", "role": "tabpanel", "aria-labelledby": "ov-tab-session"}
    assert sub["gridNoScoped"] == sub["gridAll"]
    french = {t["data-scope"]: t for t in Markup(sub["headFrench"]).find("button")}
    assert french["scoped"]["translate"] == "no" and "lang" not in french["scoped"]           # a name: never translated
    assert french["all"]["aria-label"] == "Tout, every limit window" and "lang" not in french["all"]
    assert french["session"]["lang"] == "en" and "translate" not in french["session"]       # English's word, marked


@ui_only
def test_the_sub_tabs_keys_are_left_right_home_and_end_and_the_choice_is_kept(checks: dict[str, Any]) -> None:
    """Automatic activation (the plan's 2): Left and Right choose the tab before or after, round the ends, Home and End the
    first and the last; the tab takes the focus before the page is drawn again (so it keeps it) and the choice is saved
    with the dashboard's others, alone. Up and Down are the page's to scroll (the plan's critic, M6), and a key with a
    modifier, Enter (the button's own click) and Tab are not the row's. A click chooses once; choosing the chosen tab saves
    nothing; a scope that is not one of the four is refused. A tab that goes (its limit no longer reported) shows ALL and
    keeps the choice (M1)."""
    sub = checks["subtabs"]
    keys = sub["keys"]
    for name, to in (("rightFromAll", "session"), ("leftFromAll", "scoped"), ("rightFromLast", "all"), ("home", "all"), ("end", "scoped")):
        assert keys[name] == {"handled": True, "prevented": True, "chosen": to, "focus": [[to, True]],
                              "saved": [{"dashboard_prefs": {"overviewScope": to}}]}, name
    for name, stays in (("down", "all"), ("up", "weekly"), ("ctrlRight", "all"), ("shiftRight", "all"), ("altLeft", "weekly"),
                        ("enter", "all"), ("tab", "all")):
        assert keys[name] == {"handled": False, "prevented": False, "chosen": stays, "focus": [], "saved": []}, name
    assert keys["notATab"] is False
    assert sub["click"] == {"chosen": "weekly", "focus": [["weekly", True]], "saved": [["/api/settings", {"dashboard_prefs": {"overviewScope": "weekly"}}]]}
    assert sub["clickAgain"] == {"chosen": "weekly", "focus": [["weekly", True]], "saved": 0}
    assert sub["clickBogus"] == {"chosen": "weekly", "focus": [], "saved": 0}
    assert sub["loadedSession"] == "session" and sub["loadedBogus"] == "session"           # loadPrefs drops what is not a scope
    assert sub["scopeWithScoped"] == "scoped" and sub["scopeWithoutScoped"] == "all" and sub["keptChoice"] == "scoped"
    assert 'data-scope="scoped"' not in sub["headWithoutScoped"] and 'id="ov-tab-all" data-scope="all" data-fid="ov-tab-all" class="on"' in sub["headWithoutScoped"]
    # the row's keys come before the page's own, and a click on a tab before the segments'
    handler = APP_CODE[APP_CODE.index('main.addEventListener("keydown"'):]
    assert handler.index("if (subTabKey(event)) {") < handler.index('"alert-add"') < handler.index('closest(\'.nm-subtabs [role="tab"][data-scope]\')') < handler.index('closest("button[data-seg]")')


@ui_only
def test_each_sub_tab_counts_its_window_and_the_scoped_tab_its_models_rows(checks: dict[str, Any]) -> None:
    """Chris's answers 4, 5 and 7 on #126: 5H and 7D count the state's session and week windows as the monitor counts them on
    this PC (the requests, cost, cache hit rate, thinking share, caching saved and the top models); the scoped tab counts the
    week's rows whose name holds the scope's (Chris, 2026-12-24: Fable 5.1, Fable 5, an unpriced claude-fable-6 and Fabled 1, as
    anything with Fable in its name is Fable), its model mix those rows and the other models together, by share of the week's
    cost, the largest first, at most four (the plan's critic, L2: Fabled 1's 2.5 % is the fifth). The
    share of the cycle: the window's cost over the cycle's so far; a window that began before the cycle counts from the
    cycle's start (Chris, 2026-12-23: H2), where a session or a week holds the whole cycle so far and the scoped tab its
    model's rows of the cycle. No cycle cost yet: no share. No block open, or no request of the model: a line in words."""
    sub = checks["subtabs"]
    session, weekly, scoped = (sub["numbers"][k] for k in ("session", "weekly", "scoped"))
    assert {k: session[k] for k in ("cost", "requests", "hit", "thinking", "saved", "share", "from", "cycle", "own", "open", "none")} == {
        "cost": 12, "requests": 60, "hit": 0.9, "thinking": 0.25, "saved": 6, "share": 2, "from": None, "cycle": 600, "own": False,
        "open": True, "none": ""}
    assert session["models"] == [["Opus 5.5", "Opus 5.5", 75], ["Sonnet 5.5", "Sonnet 5.5", 25]]
    assert {k: weekly[k] for k in ("cost", "requests", "share", "from")} == {"cost": 200, "requests": 900, "share": 100, "from": sub["cycleStart"]}
    assert weekly["models"] == [["Opus 5.5", "Opus 5.5", 75], ["Fable 5.1", "Fable 5.1", 15], ["Fable 5", "Fable 5", 5],
                                ["claude-fable-6", "claude-fable-6", 2.5]]
    assert {k: scoped[k] for k in ("cost", "requests", "hit", "saved", "weekCost", "name", "share", "from")} == {
        "cost": 50, "requests": 300, "hit": 0.9, "saved": 25, "weekCost": 200, "name": "Fable", "share": 5, "from": sub["cycleStart"]}
    assert scoped["models"] == [["", "other", 75], ["Fable 5.1", "Fable 5.1", 15], ["Fable 5", "Fable 5", 5],
                                ["claude-fable-6", "claude-fable-6", 2.5]]                  # Fabled 1 counts: the fifth row
    late = sub["numbersLateCycle"]
    assert [late[k]["share"] for k in ("session", "weekly", "scoped")] == [100, 100, 5]
    assert {late[k]["from"] for k in ("session", "weekly", "scoped")} == {sub["lateCycleStart"]}
    assert sub["numbersNoCycle"]["share"] is None and sub["numbersNoCycle"]["cycle"] is None
    block, fable = sub["numbersNoBlock"], sub["numbersNoFable"]
    assert block["open"] is False and block["cost"] is None and block["none"] == "No 5-hour block is open on this PC."
    assert fable["cost"] is None and fable["models"] == [] and fable["none"] == "No Fable requests on this PC in the 7-day window."
    assert sub["numbersOwn"]["own"] is True and sub["ownMeta"] == "block, this PC · at list prices"      # Chris's answer 8a
    assert sub["shares"] == ["0.0%", "2.4%", "10.0%", "10%", "26%", "100%", "--"]


@ui_only
def test_the_scoped_tab_counts_every_row_whose_name_or_id_holds_its_models_name(checks: dict[str, Any]) -> None:
    """Chris's answer of 2026-12-24 on #126 (it widens his answer 7): a row counts for the scoped tab when its name or id has
    the scope's name in it, whatever the case and the separators. Both are lower-cased, every run of spaces, hyphens,
    underscores and full stops is one space, and then the row's text holds the scope's. The app counts Claude's models only,
    so anything with Fable in its name is Fable, and the same for every other family. Held against every model of the price
    list by its name and by its id, today's ids (claude-fable-5-2 joined the price list with #142), ids with a date or a
    provider's prefix and suffix, the older ids that put the family after the version (claude-3-opus), each against each
    family the price list names, in the usage API's case, in capitals and in lower case: a row counts for its own family and
    no other. Then names written together (Fable5, claude-fable5), Fabled (Fable is in it), a longer scope (Opus 4 holds Opus
    4.1; claude-opus-4-1-20250805 holds Opus 4.1 and opus-4.1), underscores as separators (fable_5_1 and claude_opus_4_1 hold
    Fable 5.1 and Opus 4.1), a run of separators as one space in the row's name and in the scope's (Fable  5.1,
    claude--fable--5 and Fable -_. 5 hold theirs, Fable 5.1 holds fable__5..1), and the empty ones."""
    sub = checks["subtabs"]
    priced = json.loads((WEBUI.parent / "data" / "pricing.json").read_text(encoding="utf-8"))["models"]
    family_of = {m["name"]: m["name"].split()[0] for m in priced} | {m["id"]: m["name"].split()[0] for m in priced}
    family_of |= {"claude-fable-5-2": "Fable", "claude-opus-5-5": "Opus", "claude-sonnet-5-5": "Sonnet", "claude-haiku-5-5": "Haiku",
                  "claude-opus-4-1-20250805": "Opus", "us.anthropic.claude-opus-4-1-20250805-v1:0": "Opus", "claude-opus-4-1@20250805": "Opus",
                  "claude-3-opus": "Opus", "claude-3-7-sonnet": "Sonnet", "CLAUDE-HAIKU-4-5": "Haiku"}
    families = sorted({m["name"].split()[0] for m in priced})
    assert families == ["Fable", "Haiku", "Mythos", "Opus", "Sonnet"]
    assert {"claude-fable-5-2", "claude-mythos-5-2", "claude-opus-5-6", "claude-sonnet-5-6"} <= {m["id"] for m in priced}   # #142
    seen = {(key, model): got for key, model, got in sub["matchFamilies"]}
    assert len(seen) == len(family_of) * len(families) * 3                       # every row, each family in three cases
    for (key, model), got in seen.items():
        assert got is (family_of[key] == model.capitalize()), (key, model)
    wrong = [(key, model, got) for i, (key, model, got) in enumerate(sub["match"]) if got is not (i < 16)]   # 16 hold, 6 do not
    assert len(sub["match"]) == 22 and wrong == []


@ui_only
def test_a_sub_tab_recounts_three_cards_and_leaves_the_rest_as_they_are(checks: dict[str, Any]) -> None:
    """B, re-scope (Chris's answers 1, 5 and 6 on #126): on 5H, 7D and the scoped tab the cost, cache and model mix cards count
    the window, and only the chosen limit's card is marked (data-chosen; on 7D the weekly card alone, the plan's critic, L1);
    WHERE THE WEEK WENT and BURN RATE are as on ALL, byte for byte. The cost card shows the window's share of the cycle in
    place of the plan's multiple, and its tiles as drawn: REQUESTS and AVG PER HOUR (5H), TODAY and AVG PER DAY (7D), REQUESTS
    and OF WEEK'S COST (the scoped tab). ALL's left column stays in the card, hidden, so the card keeps its height (H1). Its
    chart half is the limit's pace line on 5H and the scoped tab (the usage service's: .is-usage, M4), the week's days on 7D.
    The model mix keeps ALL's rows (hidden where the window has fewer). The window's cards say so in their names (M7)."""
    pages = checks["subtabs"]["pages"]
    keys = ["limit-session", "limit-weekly", "limit-scoped", "cost", "efficiency", "models", "surfaces", "burn"]
    for scope, page in pages.items():
        assert list(page["cards"]) == keys, scope
        for key in ("surfaces", "burn"):
            assert page["cards"][key] == pages["all"]["cards"][key], (scope, key)
        chosen = [key for key in keys if "data-chosen" in page["cards"][key]["html"]]
        assert chosen == {"all": [], "session": ["limit-session"], "weekly": ["limit-weekly"], "scoped": ["limit-scoped"]}[scope]
        assert all(card["state"] == "ready" for card in page["cards"].values()), scope
    assert pages["all"]["cards"]["cost"]["needs"] == ["cost?window=cycle", "history"] and "is-scope" not in pages["all"]["cards"]["cost"]["html"]
    tiles = {"session": ["Requests", "Avg per hour"], "weekly": ["Today", "Avg per day"], "scoped": ["Requests", "Of week's cost"]}
    titles = {"session": "API-equivalent cost, this block", "weekly": "API-equivalent cost, this week", "scoped": "Fable cost, this week"}
    for scope in ("session", "weekly", "scoped"):
        cost = pages[scope]["cards"]["cost"]
        assert cost["needs"] == (["cost?window=cycle"] if scope == "weekly" else ["cost?window=cycle", "pacing"])
        html = cost["html"]
        assert html.startswith(f'<section class="nm-card wide" id="cost" aria-label="{titles[scope]}" data-scope="{scope}" data-card="cost"')
        room, own = html.split('<div class="nm-cost-l nm-cost-room" aria-hidden="true">', 1)[1].split('<div class="nm-cost-l">', 1)
        assert "Your plan" in room and "Your plan" not in own and "nm-ratio" not in own and "×" not in own   # no plan multiple
        # the week began before the cycle (3 days ago): its share counts from the cycle's start, which a note under the share
        # says (#126's review: beside the share the line grew to three lines and the card with it), its date whole on its line;
        # the session (2 hours) did not
        facts = re.search(r'<div class="nm-facts">(.*?)</div>', own).group(1)
        assert facts == "<span>Of this cycle</span><span>$600.00 so far</span>"
        note = re.findall(r'<div class="nm-note">([^<]*)</div>', own)
        assert note == ([] if scope == "session" else [f"Counted from {sub_day(checks['subtabs']['cycleStart'])}."])
        assert [unescape(t) for t in re.findall(r"<small>([^<]*)</small>", own)] == tiles[scope]
        assert ('class="nm-cost-r is-usage"' in html) == (scope != "weekly")
        assert ("% of the limit" in html) == (scope != "weekly") and ("Daily · this week" in html) == (scope == "weekly")
    session_models = pages["session"]["cards"]["models"]["html"]
    assert session_models.count('<div class="nm-mrow">') == 2 and session_models.count('<div class="nm-mrow nm-room" aria-hidden="true">') == 2
    names = {scope: [re.search(r'aria-label="([^"]*)"', pages[scope]["cards"][key]["html"]).group(1) for key in ("efficiency", "models")]
             for scope in ("session", "weekly", "scoped")}
    assert names == {"session": ["Cache and thinking, this block", "Model mix, share of cost, block"],
                     "weekly": ["Cache and thinking, this week", "Model mix, share of cost, week"],
                     "scoped": ["Cache and thinking, Fable", "Model mix, share of cost, week"]}     # Chris's answer 8c


@ui_only
def test_each_recounted_cards_title_and_note_keep_alls_words_as_their_room(checks: dict[str, Any]) -> None:
    """Chris's answer 4 of 2026-12-24 on #126: at 1060 x 640 in English no card moves between tabs, each card's note keeping
    the line it has on ALL. On 5H, 7D and the scoped tab the cost card's title and note, and the cache and model mix cards'
    notes, carry ALL's words for the same element (data-room, ALL's text as costCard, efficiencyCard and modelMixCard write it
    there), which the structural sheet stands as a hidden line of no height under the note's own words (so the note is as
    wide as ALL's at least, its words at its end) and Dominion's sheet behind its wrapping cost title and note (their lines).
    ALL's own cards carry none. Where a tab's words are longer the room cannot hold them, so 5H's English words are no longer
    than ALL's: "this block" (the app's word for this PC's 5-hour window, overview.window.session_own) where ALL's say "this
    cycle", and the cost card's note "5-hour block" where the session card says "5-hour window". The subtabs step holds the
    boxes in every look (no English entry in SUBTAB_KNOWN)."""
    pages = checks["subtabs"]["pages"]
    first = lambda html, tag, cls: re.search(rf'<{tag} class="{cls}"([^>]*)>([^<]*)</{tag}>', html)
    room = lambda attrs: (re.search(r' data-room="([^"]*)"', attrs) or [None, None])[1]
    for key, tag, cls in (("cost", "h2", "nm-ttl"), ("cost", "span", "nm-meta-t"), ("efficiency", "span", "nm-meta-t"), ("models", "span", "nm-meta-t")):
        attrs, words = first(pages["all"]["cards"][key]["html"], tag, cls).groups()
        assert room(attrs) is None, key                                                    # ALL is as it always was
        for scope in ("session", "weekly", "scoped"):
            assert room(first(pages[scope]["cards"][key]["html"], tag, cls).group(1)) == words, (scope, key, cls)
    session_meta = first(pages["session"]["cards"]["cost"]["html"], "span", "nm-meta-t").group(2)
    assert unescape(session_meta) == "5-hour block · at list prices"
    en = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert (en["overview.efficiency.session"], en["overview.efficiency.cycle"]) == ("this block", "this cycle")
    assert (en["overview.models.session"], en["overview.models.cycle"]) == ("share of cost, block", "share of cost, cycle")
    assert (en["overview.cost.title_session"], en["overview.cost.title"]) == ("API-equivalent cost, this block", "API-equivalent cost, this cycle")
    assert (en["overview.window.session"], en["limit.meta.session"]) == ("5-hour block", "5-hour window")
    for language in ("fr", "es", "tr"):                                                     # every catalog has the new key
        assert "overview.window.session" in json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8")), language
    sheet = APP_CODE[APP_CODE.index("var BASE_CSS"):]
    assert '".nm-meta-t[data-room]::after{content:attr(data-room);display:block;height:0;overflow:hidden;visibility:hidden}"' in sheet


@ui_only
def test_the_seven_day_chart_and_the_pace_line_in_the_cost_card(checks: dict[str, Any]) -> None:
    """7D's chart is the cost report's days of the weekly window (week_days, the first counted from the window's start: the
    plan's critic, M3), with the daily chart's kind of note (the largest day); 5H's is the session's pace line at the daily
    chart's height (a host of .nm-daily, H1), titled as the limit's usage (M4); until the pacing report answers it is the
    chart's frame, and when it fails, the Limits page's words."""
    sub = checks["subtabs"]
    week = Markup(sub["weekChart"])
    assert "".join(week.text) == "Daily · this weekTop $50.00"                         # as ALL's daily chart writes its top
    assert [a["class"] for a in week.find("div") if "nm-chart-host" in (a.get("class") or "")] == ["nm-chart-host nm-daily"]
    waiting = Markup(sub["paceWaiting"])
    assert "".join(waiting.text) == "SESSION · usage% of the limit"
    assert [a for a in waiting.find("div") if "nm-chart-host" in (a.get("class") or "")][0]["class"] == "nm-chart-host nm-daily is-pace"
    assert 'class="nm-error" role="status"' in sub["paceFailed"] and "Statistics could not be loaded" in sub["paceFailed"]


# ── The Overview's sub-tabs: #126's review ───────────────────────────────────────────────────────────────────────────

LEGACY_REPLY = {
    "five_hour": {"utilization": 41.0, "resets_at": "2026-10-22T02:39:59.903Z"},
    "seven_day": {"utilization": 17.5, "resets_at": "2026-10-28T19:59:59.903359+00:00"},
    "seven_day_oauth_apps": {"utilization": 2.0, "resets_at": "2026-10-28T19:59:59.903359+00:00"},
    "seven_day_opus": {"utilization": 9.0, "resets_at": "2026-10-28T19:59:59.903359+00:00"},
    "seven_day_cowork": {"utilization": 1.0, "resets_at": "2026-10-28T19:59:59.903359+00:00"},
}


@ui_only
def test_a_legacy_replys_surface_windows_get_no_scoped_tab_and_its_model_window_does(checks: dict[str, Any]) -> None:
    """#126's review (B1): a usage reply without limits[] gives its seven_day_<x> windows as weekly limits scoped to x. The
    parser takes oauth_apps and cowork for surfaces (their label is as before), so the page gives the first scoped limit, OAuth
    apps, no tab, and Opus alone has one. The node check's limits are the parser's own output for that reply, field by field
    (the shape the build's first check had, a kind of seven_day_cowork, is one the parser never makes)."""
    from datetime import datetime, timezone
    from usage_monitor.data import usage_api
    parsed = [server.to_jsonable(limit) for limit in usage_api.parse_usage(LEGACY_REPLY, datetime(2026, 10, 21, 16, 12, tzinfo=timezone.utc)).limits]
    review = checks["subtabs"]["review"]
    fields = ("kind", "group", "label", "percent", "severity", "is_active", "window_seconds", "scope_model", "scope_surface",
              "allowance_pct", "used_pct_of_weekly")
    assert [{k: limit[k] for k in fields} for limit in review["legacyLimits"]] == [{k: limit[k] for k in fields} for limit in parsed]
    assert [(limit["label"], limit["scope_model"], limit["scope_surface"]) for limit in parsed[2:]] == [
        ("OAUTH APPS WEEKLY", None, "Oauth Apps"), ("OPUS WEEKLY", "Opus", None), ("COWORK WEEKLY", None, "Cowork")]
    assert review["legacyTabs"] == [SUB_ALL, SUB_SESSION, SUB_WEEKLY]                       # the first scoped limit is a surface's
    assert review["legacyOpusTabs"] == [SUB_ALL, SUB_SESSION, SUB_WEEKLY, ["scoped", "Opus", "its weekly limit"]]


@ui_only
def test_seven_days_today_is_todays_part_of_the_window(checks: dict[str, Any]) -> None:
    """#126's review (B2): 7D's TODAY counts today inside the weekly window. On the week's first day (its reset came after
    local midnight) that is the window's own cost, not the whole day's, which held hours of the week before; on a later day
    it is today's (the state's today window, or the cost report's while the state has none)."""
    review = checks["subtabs"]["review"]
    assert review["todayFirstDay"] == {"today": 4, "cost": 4, "tile": "$4.00"}
    assert review["todayLaterDay"] == 24
    assert review["todayNoTodayWindow"][0] == review["todayNoTodayWindow"][1]


@ui_only
def test_a_window_whose_cycle_report_failed_says_so_where_its_share_stands(checks: dict[str, Any]) -> None:
    """#126's review (G3): with a billing day set no month of the monitor's stands in for the cycle, so while the cost report is
    on its way the share holds its slot (data-pending), and once it has failed the share is "--" and the line beside it is the
    card's short failed line, which never waits for an answer that is not coming. scopeCostCard's own words: since Chris's
    answer 8b the Overview draws ALL's failed cards on a tab while the report has failed (the next test)."""
    review = checks["subtabs"]["review"]
    failed = review["failedShare"].split('<div class="nm-cost-l">', 1)[1]
    plan = re.search(r'<div class="nm-plan">(.*?)</div></div>', failed).group(1)
    assert plan == '<div class="nm-big m">--</div><div class="nm-facts"><span>Of this cycle</span><span>Could not be loaded. Trying again shortly.</span>'
    assert "data-pending" not in failed.split('<div class="nm-cost-r')[0]
    waiting = review["waitingShare"].split('<div class="nm-cost-l">', 1)[1]
    assert '<div class="nm-big m" data-pending="">00.0%</div>' in waiting and '<span data-pending="">$000.00 so far</span>' in waiting


@ui_only
def test_a_tab_draws_alls_failed_cards_while_the_cost_report_has_failed(checks: dict[str, Any]) -> None:
    """Chris's answer 8b on #126 (2026-12-24): while the cost report has failed and no month of the monitor's stands in (a
    billing day is set), ALL's cost, cache and model mix cards are their short failed cards, and 5H, 7D and the scoped tab
    draw the same three, byte for byte (each card's title, note and one failed line), so no card moves between tabs. Before,
    a tab drew its whole cards from the state's windows, taller than ALL's, and the cards moved in every language (97 px in
    Gates at 1200 x 780). The chosen limit's card stays marked, and the panel stays its tab's."""
    pages = checks["subtabs"]["review"]["failedPages"]
    for key in ("cost", "efficiency", "models"):
        card = pages["all"]["cards"][key]
        assert card["state"] == "error" and '<p class="nm-error" role="status">Could not be loaded. Trying again shortly.</p>' in card["html"], key
        for scope in ("session", "weekly", "scoped"):
            assert pages[scope]["cards"][key] == card, (scope, key)
    for scope in ("session", "weekly", "scoped"):
        chosen = [key for key, card in pages[scope]["cards"].items() if "data-chosen" in card["html"]]
        assert chosen == ["limit-" + scope] and pages[scope]["grid"]["aria-labelledby"] == "ov-tab-" + scope, scope


@ui_only
def test_the_scoped_tab_counts_the_weekly_limits_window_and_at_most_four_rows(checks: dict[str, Any]) -> None:
    """#126's review: the scoped tab counts the week, the weekly limit's window, so whether it is this PC's own is the weekly
    limit's to say, not the scoped limit's reset two hours off (N1); its model mix shows at most four rows, as 5H's, 7D's and
    ALL's, so the card never grows on that tab (N2); and with no week window the session's words are never 7D's (N3)."""
    review = checks["subtabs"]["review"]
    assert review["scopedOwnApart"] is False and review["scopedOwnOldWeek"] is True
    assert review["scopedRows"] == ["other", "Fable 5.1", "Fable 5", "Fable 4.9"]
    assert review["noWeek"] == {"weekly": "", "scoped": "No Fable requests on this PC in the 7-day window."}


@ui_only
def test_a_window_with_nothing_to_show_keeps_the_model_mix_as_tall_as_alls(checks: dict[str, Any]) -> None:
    """#126's review (R2): a window with no request of the scoped model, no open block, or no request yet says so in the model
    mix across as many hidden rows as ALL shows (.nm-mix.is-held), so the card and the row of cards under it keep their
    boxes. ALL's own card is as it always was. #126's recheck (RC1): the line laid over the rows took no room of its own and
    ran out of a card whose ALL showed one row, so the rows and the line now share one grid: row n of the room in grid row n,
    the line across all of them (child n + 1 spans n rows, for every room ALL can show: MIX_ROWS), and the mix is ALL's
    height while the line fits and taller only when it must be (the probe's held state reads it in every look)."""
    review = checks["subtabs"]["review"]
    rows = review["allModels"].count('<div class="nm-mrow">')
    assert rows == 4 and "is-held" not in review["allModels"]
    for key, line in (("heldNoFable", "No Fable requests on this PC in the 7-day window."), ("heldNoBlock", "No 5-hour block is open on this PC."),
                      ("heldEmpty", "No model mix yet.")):
        mix = review[key].split('<div class="nm-mix is-held">', 1)[1]
        # the line after the rows it stands across, so a look's rule for the first row (Overseer's plate) sizes the first of them
        assert mix.endswith(f'<p class="nm-empty">{line}</p></div></div></section>'), key
        assert mix.count('<div class="nm-mrow nm-room" aria-hidden="true">') == rows and '<div class="nm-mrow">' not in mix, key
    mix_rows = int(re.search(r"var MIX_ROWS = (\d+);", APP_CODE).group(1))
    sheet = re.search(r"var BASE_CSS = \[(.*?)\]\.join\(", APP_CODE, re.S).group(1)
    sheet = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', re.sub(r"(?m)^\s*//.*$", "", sheet)))
    assert ".nm-mix.is-held{display:grid;grid-template-columns:minmax(0,1fr)}" in sheet and ".nm-mix.is-held>*{grid-column:1}" in sheet
    assert ".nm-mix.is-held>.nm-empty{margin:0;align-self:start}" in sheet and "position:absolute" not in sheet.split(".nm-mix.is-held", 1)[1]
    for n in range(1, mix_rows + 1):
        assert f".nm-mix.is-held>.nm-mrow:nth-child({n}){{grid-row:{n}}}" in sheet, n
        assert f".nm-mix.is-held>.nm-empty:nth-child({n + 1}){{grid-row:1/span {n}}}" in sheet, n
    assert ".nm-mix.is-held>.nm-mrow:nth-child(%d)" % (mix_rows + 1) not in sheet


@ui_only
def test_a_dates_full_stop_never_doubles_the_lines_own(checks: dict[str, Any]) -> None:
    """#126's recheck (RC2): French's short months end in a full stop of their own in 8 months of 12 (janv., févr., avr., juil.,
    sept., oct., nov., déc.), and "Comptée depuis le {date}." read "1 déc.." early in most cycles. A value that ends in a full
    stop where the line's own follows it loses its own, in every catalog fill (oneStop): so no language doubles a date's
    stop, here the cost card's note early in a cycle (scopeCostCard) for the first day of each month, in every language the
    app has, and every fill's text of the same line; a stop inside a value, or one where the line goes on, stays. A plural
    entry's fill and the language trial's (tHtmlPlural, trialWord) keep one stop too, on a made-up plural line: their real
    lines can end so (French's and Turkish's trial line end in {language} and a stop)."""
    counted = checks["subtabs"]["recheck"]["countedFrom"]
    assert set(counted) == {"en", "fr", "es", "tr"}
    for lang, months in counted.items():
        assert len(months) == 12, lang
        for m, said in enumerate(months, 1):
            texts = [said["card"], said["t"], said["line"], said["html"], said["htmlLine"]]
            assert len(set(texts)) == 1 and texts[0], (lang, m, said)
            assert ".." not in texts[0] and texts[0].endswith(".") and said["date"].rstrip(".") in texts[0], (lang, m, said)
    stops = [said["date"] for said in counted["fr"] if said["date"].endswith(".")]
    assert len(stops) == 8, stops                              # the case the note met in 8 months of 12
    assert counted["fr"][11]["card"] == "Comptée depuis le 1\u00a0DÉC." and counted["en"][11]["card"] == "Counted from DEC\u00a01."
    assert checks["subtabs"]["recheck"]["oneStop"] == {
        "before": "Not saved: it was refused.", "inside": "Not saved: v2.4. it was refused.",
        "notBefore": "3 readings. 100% at 9 PM.", "html": "Not saved: it was refused.",
        "plural": "Not saved, 2 fields: it was refused.", "trial": "Not saved, 2 fields: it was refused."}


@ui_only
def test_the_cost_cards_pace_line_is_thinned_where_it_is_built(checks: dict[str, Any]) -> None:
    """#126's recheck (RC3): the review's test drew charts.line itself, so the cost card's own call could drop thin and every
    suite still passed. The pace line on 5H and the scoped tab, built as scopeChart builds it (its spec drawn at 200 px), asks
    charts.line for thinned hour labels at the daily chart's sizes; the probe's subtabs step reads each tab's chart text too."""
    specs = checks["subtabs"]["recheck"]["paceSpecs"]
    for scope in ("session", "scoped"):
        assert specs[scope]["drawn"] == [{"thin": True, "height": 132}], scope
        assert specs[scope]["sizes"] == {"height": ["--chart-daily-h", 132], "gutter": ["--chart-daily-gutter", 68]}, scope


@ui_only
def test_the_now_marks_label_turns_before_its_line_where_it_would_run_past_the_plot(checks: dict[str, Any]) -> None:
    """#126's recheck: French MAINTENANT (the NOW mark) ran 7 px past the cost card's pace chart, half a card wide, because
    a label turned before its line only within 40 px of the plot's right edge (where English's NOW has turned since #99). It
    now turns wherever it would run past the plot as well: ten capitals 60 px from the edge stand before their line, inside
    the plot. English's NOW at that spot stays after its line, and 30 px from the edge turns, as it always has."""
    marks = checks["subtabs"]["recheck"]["nowMarks"]
    for name, edge in (("long", 60), ("now", 60), ("nearEdge", 30)):
        mark = marks[name]
        assert mark["plot"] and mark["plot"][1] - mark["line"] == pytest.approx(edge, abs=0.1), (name, mark)
    long, now, near = marks["long"], marks["now"], marks["nearEdge"]
    assert long["text"] == "MAINTENANT" and long["end"] and long["x"] == pytest.approx(long["line"] - 4), long
    assert now["text"] == "NOW" and not now["end"] and now["x"] == pytest.approx(now["line"] + 4), now
    assert near["text"] == "NOW" and near["end"] and near["x"] == pytest.approx(near["line"] - 4), near
    for name, mark in marks.items():
        left, right = (mark["x"] - mark["width"], mark["x"]) if mark["end"] else (mark["x"], mark["x"] + mark["width"])
        assert mark["plot"][0] <= left and right <= mark["plot"][1], (name, mark)          # no text past the plot


@ui_only
def test_the_tiles_averages_wait_and_the_seven_day_charts_first_column_says_from_when(checks: dict[str, Any]) -> None:
    """#126's review (T3): AVG PER HOUR is "--" for the window's first quarter of an hour and AVG PER DAY for its first hour (an
    average over a few minutes says little); after that each is the window's cost over its time so far. 7D's first column
    says in its tip from what time of its day it counts, the clock alone (the tip names the day); the others are the daily
    chart's."""
    review = checks["subtabs"]["review"]
    rates = review["rates"]
    assert rates[0] is None and rates[2] is None
    assert rates[1] == pytest.approx(36, rel=0.01) and rates[3] == pytest.approx(144, rel=0.01)
    tips = review["weekTips"]
    assert len(tips) == 5
    assert re.fullmatch(r"[A-Z]{3}, [A-Z]{3} \d{1,2} from \d{1,2}:\d{2} [AP]M: \$20\.00 API-equivalent, 100 requests", tips[0]), tips[0]
    assert all(" from " not in tip and re.fullmatch(r"[A-Z]{3}, [A-Z]{3} \d{1,2}: \$\d+\.00 API-equivalent, 200 requests", tip) for tip in tips[1:]), tips


@ui_only
def test_the_pace_lines_hour_labels_are_thinned_a_space_apart_in_english_too(checks: dict[str, Any]) -> None:
    """#126's review (T2): in the cost card's half the pace line's hours collided ("8 PM9 PM"), so its labels are thinned by
    width in English too (thin): the first and the last always drawn, one between only when it stands a space (THIN_GAP) off
    every label kept; a chart that is not thinned draws every hour in English, as it always has, and a roomy one thins none."""
    thin = checks["subtabs"]["review"]["thin"]
    hours = [f"{i} PM" for i in range(1, 7)]
    assert [label["text"] for label in thin["wide"]] == hours and [label["text"] for label in thin["roomy"]] == hours
    kept = thin["thinned"]
    assert kept[0]["text"] == "1 PM" and kept[-1]["text"] == "6 PM" and len(kept) < len(hours)
    gap = int(re.search(r"var THIN_GAP = (\d+);", CHARTS).group(1))
    width = lambda label: len(label["text"]) * thin["pxPerChar"]
    left = lambda label: label["x"] - (width(label) if label["anchor"] == "is-end" else width(label) / 2 if label["anchor"] == "is-mid" else 0)
    for a, b in zip(kept, kept[1:]):
        assert left(b) - (left(a) + width(a)) >= gap, (a, b)
    dropped = [h for h in hours if h not in [label["text"] for label in kept]]
    assert dropped == ["2 PM", "4 PM", "5 PM"]


def test_every_look_greys_the_pace_line_with_the_limits_when_the_reading_is_old() -> None:
    """#126's review (T1, the plan's critic M4): the pace line in the cost card is the usage service's readings, so each look's
    rule that greys the limits when the reading is old (.nm-screen.is-stale) names it too (.nm-cost-r.is-usage). The probe's
    subtabs step draws it so in a stale reading (page_probe.js); this holds every sheet to it."""
    for look in ("nostromo", "night_city", "gates", "starbase", "overseer"):
        sheet = read(f"themes/{look}.css")
        rules = [m.group(1) for m in re.finditer(r"([^{}]*\.nm-screen\.is-stale[^{}]*)\{", sheet)]
        assert any(".nm-cost-r.is-usage" in selector for selector in rules), look


def test_night_citys_chosen_segment_keeps_its_plate_under_the_pointer() -> None:
    """#126's review (R4): Night City's hover brightens an outlined segment's word, and its rule outranked the chosen segment's,
    so on Edgerun's yellow plate a chosen tab under the pointer read 1.13 : 1. The chosen segment's own hover keeps its plate's
    ink (the Overview's sub-tabs and Cost & value's toolbar both)."""
    sheet = read("themes/night_city.css")
    rule = re.search(r"\.nm-seg button\.on:hover:not\(:disabled\) \{([^}]*)\}", sheet)
    assert rule and "color: var(--nc-on-fg)" in rule.group(1) and "--oc: var(--nc-on-line)" in rule.group(1)
    assert sheet.index(".nm-seg button:hover:not(:disabled)") < rule.start()


def page_scripts() -> dict[str, str]:
    """Every script the dashboard runs: app.js, charts.js, the formats (#91), the motion layer and each theme's own."""
    return {"app.js": APP_CODE, "charts.js": CHARTS, "formats.js": read("formats.js"), "motion.js": read("motion.js"),
            **{f"themes/{theme_id}.js": source for theme_id, source in THEME_JS.items()}}


PAGE_SCRIPTS = page_scripts()


def test_the_page_never_reads_the_browsers_language() -> None:
    """The monitor decides the language (#87): navigator.language can disagree with the setting and with Windows."""
    for name, source in PAGE_SCRIPTS.items():
        assert "navigator.language" not in strip_comments(source), name          # navigator.languages too
    assert re.search(r"var LANGUAGE_NAMES = \{ en: \"English\", fr: \"Français\", es: \"Español\", tr: \"Türkçe\" \};", APP_CODE)


@ui_only
def test_the_page_takes_its_text_from_the_catalog_and_marks_english(checks: dict[str, Any]) -> None:
    """#87: the page's own strings first, English behind them; English on a French page is marked lang="en", so it is
    cased by English rules. Values are escaped unless they are markup the page built."""
    i = checks["i18n"]
    assert (i["own"], i["ownLang"]) == ("Clé x", "fr")
    assert (i["english"], i["englishLang"]) == ("Session <b> & 1", "en")
    assert i["missing"] == "no.such.key" and i["unfilled"] == "Clé {name}"
    assert i["html"] == '<span lang="en">Session &lt;b&gt; &amp; &lt;i&gt;</span>'
    assert i["htmlMarkup"] == "Clé <code>claude</code>"
    assert i["htmlForged"] == "Clé [object Object]"                   # only markup() passes; data never does
    assert i["code"] == '<code class="nm-path" lang="en" translate="no">claude --resume &lt;id&gt;</code>'
    assert i["path"] == '<span class="nm-path" lang="en" translate="no">C:\\Users\\t &amp; co</span>'
    assert i["name"] == '<span translate="no">Opus &lt;4&gt;</span>'            # a name: cased by the page's language (#91)
    assert (i["pluralZero"], i["pluralTwo"], i["pluralMillion"]) == ("0 session", "2 sessions", "1000000 de sessions")
    assert i["pluralFallbackZero"] == "0 sessions"                         # English text follows English rules
    assert i["locale"]["format"] == "fr-CA" and i["known"] is True and i["names"] == dict(i18n.NAMES)
    assert checks["i18nDefaultCatalog"] == "Language"                       # the real en.json, as the app serves it
    assert checks["i18nEnglishHtml"] == "Language"                         # an English page wraps nothing in lang="en"
    assert checks["i18nNoCatalog"] == "settings.language.label"            # no catalog loaded: the key, easy to see


@ui_only
def test_the_page_and_the_app_choose_the_same_plural_forms(checks: dict[str, Any]) -> None:
    """The page has its own copy of the CLDR rules, so a WebView with other ICU data cannot disagree with the app."""
    assert len(checks["i18nPlurals"]) == 56
    for language, count, category in checks["i18nPlurals"]:
        assert i18n.plural_category(language, float(count)) == category, (language, count)


def split_top(text: str) -> list[str]:
    """``text`` split at its top-level commas: a comma inside brackets or a string literal does not count."""
    parts, depth, quote, current, i = [], 0, "", "", 0
    while i < len(text):
        ch = text[i]
        current += ch
        if quote:
            if ch == "\\" and i + 1 < len(text):
                current += text[i + 1]
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(current[:-1])
            current = ""
        i += 1
    parts.append(current)
    return [part.strip() for part in parts]


def call_tail(code: str, start: int) -> str:
    """The rest of a call's argument list, from ``start`` up to its own ")"."""
    depth, quote, i = 0, "", start
    while i < len(code):
        ch = code[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return code[start:i]
            depth -= 1
        i += 1
    raise AssertionError(f"a call with no end at {start}")


def literal_names(text: str) -> set[str] | None:
    """The property names of an object literal written in the call (``{ a: 1, b }``); None for anything else."""
    text = text.strip()
    if not (text.startswith("{") and text.endswith("}")):
        return None
    names = set()
    for part in split_top(text[1:-1]):
        if part:
            m = re.match(r"([A-Za-z_$][\w$]*)\s*(?::|$)", part)
            if m is None:
                return None                                   # a quoted, computed or spread name
            names.add(m.group(1))
    return names


def i18n_calls(code: str) -> list[tuple[str, str, set[str] | None]]:
    """Every t, tHtml, tHtmlLine, tLang, tPlural, tHtmlPlural, tPluralLine, tLine and tUpper call with a literal key: (function, key, the
    placeholders it fills). The placeholders are None when the scan cannot read them: a key built from parts, values not written in the
    call as an object literal, or arguments the function does not take."""
    calls = []
    for m in re.finditer(r'(?<![\w.$])(t|tHtml|tHtmlLine|tLang|tPlural|tHtmlPlural|tPluralLine|tLine|tUpper)\("([^"]+)"', code):
        name, key = m.group(1), m.group(2)
        first, *rest = split_top(call_tail(code, m.end()))
        given: set[str] | None
        if first:                                             # "a." + part: not one key
            given = None
        elif name == "tLang":
            given = set() if not rest else None
        elif name in ("tPlural", "tHtmlPlural", "tPluralLine"):
            names = literal_names(rest[1]) if len(rest) == 2 else set() if len(rest) == 1 else None
            given = None if names is None else names | {"count"}
        else:
            given = set() if not rest else literal_names(rest[0]) if len(rest) == 1 else None
        calls.append((name, key, given))
    return calls


def test_the_key_scan_reads_every_shape_of_call() -> None:
    """The scan below, on the call shapes the dashboard tickets (#98 to #101) will add."""
    samples = [
        ('t("a.b")', ("t", "a.b", set())),
        ('t("a.b", { x: 1, y: f(2, 3) })', ("t", "a.b", {"x", "y"})),
        ('tHtml("k", { cmd: tCode(c), path: tPath(p), })', ("tHtml", "k", {"cmd", "path"})),
        ('tHtml("k", { n })', ("tHtml", "k", {"n"})),
        ('tPlural("p", n, { a: [1, 2], b: "x, y" })', ("tPlural", "p", {"count", "a", "b"})),
        ('tPlural("p", count)', ("tPlural", "p", {"count"})),
        ('tHtmlPlural("p", n, { count: markup(b), x: 1 })', ("tHtmlPlural", "p", {"count", "x"})),
        ('tHtmlPlural("p", n)', ("tHtmlPlural", "p", {"count"})),
        ('tPluralLine("p", n, { count: fmtInt(n), kind: w })', ("tPluralLine", "p", {"count", "kind"})),
        ('tLang("k")', ("tLang", "k", set())),
        ('tLine("k", { status: status })', ("tLine", "k", {"status"})),
        ('tLine("k")', ("tLine", "k", set())),
        ('tUpper("k", { amount: fmtUsd(a) })', ("tUpper", "k", {"amount"})),
        ('tHtmlLine("k", { time: markup(b) })', ("tHtmlLine", "k", {"time"})),
        ('t("x.fn", pick(a, b))', ("t", "x.fn", None)),
        ('t("x.v", values)', ("t", "x.v", None)),
        ('t("x." + part)', ("t", "x.", None)),
        ('tHtml("q", { "quoted": 1 })', ("tHtml", "q", None)),
    ]
    for code, expected in samples:
        assert i18n_calls(code) == [expected], code


# Plural entries chosen by a figure their text does not show (#99's critic 15): the odometer comparison's unit, which a language
# may make agree with the figure shown above it, in another element.
UNSHOWN_COUNT = {"history.compare.war_and_peace.unit", "history.compare.britannica.unit", "history.compare.pages.unit_km",
                 "history.compare.pages.unit_m"}


def test_every_key_the_page_and_the_shell_use_is_in_english_with_its_placeholders() -> None:
    """en.json is the source of truth (#87): each key app.js or index.html asks for is there, and a call names exactly
    the placeholders its text has. Keys are literal strings and values are object literals written in the call, so
    this scan (and a translator's tools) can read them."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    code = strip_comments(APP_CODE)
    assert not re.findall(r'(?<![\w.$])(?<!function )(?:t|tHtml|tHtmlLine|tLang|tPlural|tHtmlPlural|tPluralLine|tLine|tUpper)\((?!")', code), "a key that is not a literal"
    calls = i18n_calls(code)
    shell = re.findall(r'\sdata-i18n(?:-[a-z-]+)?="([^"]+)"', INDEX)
    assert calls and shell
    for key in [key for _, key, _ in calls] + shell:
        assert key in english, key
    for name, key, given in calls:
        assert given is not None, (name, key, "values the scan cannot read")
        if name == "tLang":
            continue                                          # it asks only which language the text comes from
        forms = list(english[key].values()) if isinstance(english[key], dict) else [english[key]]
        wanted = set().union(*(re.findall(r"\{([A-Za-z_]\w*)\}", form) for form in forms))
        if key in UNSHOWN_COUNT:
            # a plural form chosen by a figure the text does not show: the call gives {count}, the text has none
            assert name == "tPlural" and "count" not in wanted and given == wanted | {"count"}, (key, given, wanted)
            continue
        assert given == wanted, (key, given, wanted)
    assert UNSHOWN_COUNT <= {key for _, key, _ in calls}


def test_the_page_formats_in_the_monitors_locale_only() -> None:
    """#87: no page script may take the browser's own locale. A later change formats with LOCALE.format; none may leave
    the locale out (or pass [] or undefined), which would follow the WebView's language instead."""
    for name, source in PAGE_SCRIPTS.items():
        code = strip_comments(source)
        assert not re.search(r"\.toLocale(?:Upper|Lower)?(?:Case|String|DateString|TimeString)?\(\s*(?:\)|\[\]|undefined|null)", code), name
        assert not re.search(r"\bIntl\.\w+\(\s*(?:\)|\[\]|undefined|null)", code), name


# ── Formats (#91) ─────────────────────────────────────────────────────────────────────────────────────────────────

FORMATS_JS = Path(__file__).resolve().parent / "webui_formats.js"
FORMATS_ENGLISH = Path(__file__).resolve().parent / "fixtures" / "webui_formats_english.json"


def english_formats() -> dict[str, Any]:
    return json.loads(FORMATS_ENGLISH.read_text(encoding="utf-8"))


def test_the_pages_english_formats_record_is_whole() -> None:
    """So the check below cannot pass on a thin record: every formatter step 2.0 of #91's plan froze has its cases, and
    the record holds the shapes Chris kept for English ($5.96, CA$, 2 D 3 H, X, Y and Z, 7:39 PM with an ASCII space)."""
    english = english_formats()
    assert len(english) == 43 and sum(len(cases) for cases in english.values() if isinstance(cases, dict)) == 3454
    assert all(english[name] for name in english), [name for name in english if not english[name]]
    assert english["fmtUsd"]["(5.96)"] == "$5.96" and english["fmtUsd"]["(-1234.5)"] == "-$1,235"
    assert english["fmtUsd"]["(999.995)"] == "$1000.00" and english["fmtUsd"]["(-999.995)"] == "-$1000.00"  # no group
    assert english["fmtMoney"]['(5.96, "CAD")'] == "CA$5.96" and english["fmtMoney"]['(5.96, "EURO")'] == "5.96 EURO"
    assert english["fmtRemain"]["(183600000)"] == "2 D 3 H"
    assert english["listWords"]['(["A","B","C"])'] == "A, B and C"
    assert english["clockText"][f"({19 * 3600000 + 39 * 60000 + 1792540800000})"] == "7:39 PM"
    assert english["fmtPct"]["(33.5, 1)"] == "33.5%" and english["fmtUsdTile"]["(1234.5)"] == "$1.2K"
    assert english["odometerHTML"]["(null, true)"] == ["-- tokens, all time", "0,000,000,000"]


# The entries whose words moved into the catalog in natural case (#98), held to the record through the capitals a theme
# shows them in: the health box's and the limit cards' forecast lines and the daily chart's meta, which Nostromo and Night
# City set in capitals by CSS (Gates through gates.js before), and the Efficiency page's pipeline card (#99). Markup is compared as a browser shows it: the tags as they are,
# the text between them in English's capitals with its entities read ("&middot;" is the "·" the catalog writes).
SHOWN_IN_CAPITALS = {"health", "weeklyForecast", "dailyChart", "pipelineCard"}


def in_capitals(value: Any) -> Any:
    """A recorded value as Nostromo shows it: the text outside tags in English's capitals, entities read."""
    if isinstance(value, list):
        return [in_capitals(item) for item in value]
    if not isinstance(value, str):
        return value
    return "".join(part if part.startswith("<") else casing.upper(part, "en") for part in re.split(r"(<[^>]*>)", unescape(value)))


@ui_only
def test_the_pages_english_formats_are_the_recorded_ones() -> None:
    """Every formatter of the page, run under node on the record's grid (tests/webui_formats.js, TZ=UTC, the page's clock
    still), writes exactly what it wrote before #91 changed the page: English must not change by a byte. The entries in
    SHOWN_IN_CAPITALS are compared through English's capitals, as Nostromo shows them (#98: the words are the catalog's,
    in natural case, and the record held their capitals)."""
    run = subprocess.run([node_binary(), str(FORMATS_JS), str(WEBUI)], capture_output=True, text=True, timeout=60,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    found, english = json.loads(run.stdout), english_formats()
    assert list(found) == list(english)
    shown = (lambda name, value: in_capitals(value) if name in SHOWN_IN_CAPITALS else value)
    for name, cases in english.items():
        if isinstance(cases, dict):
            changed = [(key, cases[key], found[name].get(key)) for key in cases
                       if shown(name, found[name].get(key)) != shown(name, cases[key])]
            assert not changed and list(found[name]) == list(cases), (name, changed[:5])
        else:
            assert found[name] == cases, name


NB, NNB = "\u00a0", "\u202f"            # what CLDR writes before "%" and "$", and French's group separator
SPACE_BESIDE_THE_DOLLAR = re.compile(r"\s\$|\$\s")


def as_the_cldr_writes(versions: dict[str, Any], forms: dict[str, Any], found: Any) -> None:
    """found is the form listed for the CLDR version of the node that wrote it (process.versions.cldr), where CLDR's
    versions write a figure otherwise (CLDR 48 moved Turkish's compact "$" before the number). A version not listed
    fails with what its page wrote, to be checked against CLDR and listed."""
    cldr_version = versions["cldr"]
    assert cldr_version in forms, f"CLDR {cldr_version} is not listed ({', '.join(sorted(forms))}); it wrote {found!r}"
    assert found == forms[cldr_version], (f"CLDR {cldr_version}", found, forms[cldr_version])


def sign_last(text: str) -> str:
    """A money box's figure with a "$" that comes first (before or after its minus) moved to the end: the boxes count
    characters, so the side CLDR puts the sign on does not change what they measure (Turkish's compact figures are
    "99,9 Mn$" on CLDR 47 and "$99,9 Mn" on CLDR 48)."""
    return re.sub(r"^(-?)\$(-?)(.*)$", r"\1\2\3$", text)


@ui_only
def test_the_formats_keep_englishs_shapes_and_the_pseudo_locales_two_changes(checks: dict[str, Any]) -> None:
    """formats.js on its own: English as the page writes it today (a minus after the "$" in a compact figure, as the
    tiles had it; a code Intl refuses after the number); the pseudo-locale the same with U+202F groups and a U+00A0
    before "%"; any language without formats of its own as English."""
    en, pseudo = checks["formats"]["en"], checks["formats"]["pseudo"]
    assert (en["tag"], en["english"], en["signs"]) == ("en-US", True, [",", "."])
    assert en["number"] == ["1,234.5", "1234.5", "1,234.5", "1,234.50", "-0", "-0.0", "x", "1,234", "12,345"]
    assert en["percent"] == ["34%", "33.5%", "-34%", "34%"]
    assert en["parts"] == [["", "34", "%"], ["", "-34", "%"], ["", "34", "%"]]
    assert en["usd"] == ["$5.96", "-$5.96", "$1,235", "$1,234.50", "-$1,235", "$1.2K", "$-1.2K", "$5.96", "$1.2K"]
    assert en["money"] == ["$5.96", "€5.96", "5.96 EURO", "$1,234.50"]
    assert en["compact"] == ["1.5K", "1.5M", "-1.5K"]
    assert (pseudo["tag"], pseudo["english"], pseudo["signs"]) == ("en-US", True, [NNB, "."])
    assert pseudo["number"] == [f"1{NNB}234.5", "1234.5", f"1{NNB}234.5", f"1{NNB}234.50", "-0", "-0.0", "x",
                                f"1{NNB}234", f"12{NNB}345"]
    assert pseudo["percent"] == [f"34{NB}%", f"33.5{NB}%", f"-34{NB}%", "34%"]
    assert pseudo["usd"][2:5] == [f"$1{NNB}235", f"$1{NNB}234.50", f"-$1{NNB}235"] and pseudo["money"][3] == f"$1{NNB}234.50"
    assert {key: pseudo[key] for key in ("compact", "parts")} == {"compact": en["compact"], "parts": [
        ["", "34", f"{NB}%"], ["", "-34", f"{NB}%"], ["", "34", "%"]]}
    tags = checks["formatsTags"]
    assert tags == ["fr-FR", "fr-FR", "fr-CA", "tr-TR", "es-419", "en-US", "en-US", "en-US", "en-US", "en-US"]


@ui_only
def test_the_formats_follow_the_format_tag_in_french_spanish_and_turkish(checks: dict[str, Any]) -> None:
    """#91's cases, as Intl writes them for the format tag: fr 34 % (U+00A0), tr %34, es-ES 1234 but 12.345 (CLDR's
    minimum grouping), fr-FR's U+202F and fr-CA's U+00A0 groups, US dollars as the plain "$" (5,96 $, never $US),
    fr-CH's currency decimal, Turkish's B for a thousand, and tight: no space before the "$" or the "%". Where CLDR's
    versions write a figure otherwise, each version's form is listed (as_the_cldr_writes)."""
    fr, ca, ch = checks["formats"]["frFR"], checks["formats"]["frCA"], checks["formats"]["frCH"]
    es, mx, tr = checks["formats"]["esES"], checks["formats"]["esMX"], checks["formats"]["trTR"]
    assert [f["english"] for f in (fr, ca, ch, es, mx, tr)] == [False] * 6
    assert (fr["signs"], ca["signs"], es["signs"], mx["signs"], tr["signs"]) == (
        [NNB, ","], [NB, ","], [".", ","], [",", "."], [".", ","])
    assert fr["number"][:4] == [f"1{NNB}234,5", "1234,5", f"1{NNB}234,5", f"1{NNB}234,50"] and fr["number"][5] == "-0,0"
    assert ca["number"][0] == f"1{NB}234,5" and tr["number"][0] == "1.234,5"
    assert es["number"][0] == "1234,5" and es["number"][-2:] == ["1234", "12.345"] and mx["number"][-2:] == ["1,234", "12,345"]
    assert fr["percent"] == [f"34{NB}%", f"33,5{NB}%", f"-34{NB}%", "34%"] and es["percent"][0] == f"34{NB}%"
    assert tr["percent"] == ["%34", "%33,5", "-%34", "%34"]
    assert fr["parts"] == [["", "34", f"{NB}%"], ["-", "34", f"{NB}%"], ["", "34", "%"]]
    assert tr["parts"] == [["%", "34", ""], ["-%", "34", ""], ["%", "34", ""]]
    assert fr["usd"] == [f"5,96{NB}$", f"-5,96{NB}$", f"1{NNB}235{NB}$", f"1{NNB}234,50{NB}$", f"-1{NNB}235{NB}$",
                         f"1,2{NB}k{NB}$", f"-1,2{NB}k{NB}$", "5,96$", f"1,2{NB}k$"]
    assert mx["usd"][:5] == ["$5.96", "-$5.96", "$1,235", "$1,234.50", "-$1,235"] and mx["usd"][7] == "$5.96"
    assert tr["usd"][:3] == ["$5,96", "-$5,96", "$1.235"] and tr["usd"][7] == "$5,96"
    # Turkish's compact dollar, tight: CLDR 47 writes its sign last ("1,2 B $"), CLDR 48 first ("$1,2 B", no space).
    as_the_cldr_writes(checks["versions"], {"47.0": f"1,2{NB}B$", "48.0": f"$1,2{NB}B"}, tr["usd"][8])
    assert es["usd"][2] == f"1235{NB}$" and ch["usd"][0] == f"5.96{NB}$" and ch["number"][0] == f"1{NNB}234,5"
    assert fr["money"] == [f"5,96{NB}$", f"5,96{NB}EUR", f"5,96{NB}EURO", f"1{NNB}234,50{NB}$"]
    assert ch["money"][2] == f"5.96{NB}EURO" and mx["money"][1:3] == [f"EUR{NB}5.96", f"EURO{NB}5.96"]
    assert tr["compact"][0] == f"1,5{NB}B" and fr["compact"] == [f"1,5{NB}k", f"1,5{NB}M", f"-1,5{NB}k"]
    assert es["compact"][0] == f"1,5{NB}mil"


@ui_only
def test_the_page_takes_its_formats_from_the_monitor_locale_meta(checks: dict[str, Any]) -> None:
    """MonitorFormats.active() reads the meta the server fills in, once; with no meta, one it cannot read, one with no
    language, or no page at all, the page formats in English (as app.js's LOCALE falls back)."""
    assert checks["formatsActive"] == [["tr-TR", "%34", True]] + [["en-US", "34%", True]] * 5


def locale_of(language: str, tag: str) -> i18n.Locale:
    return i18n.Locale(setting="system", language=language, system="en", format=tag, clock=24, offered=("en",))


@ui_only
def test_the_pages_figures_follow_the_format_tag(checks: dict[str, Any]) -> None:
    """#91 step 2.2: the page's numbers, percents, money and compact figures in the locale: fr 33,5 % (U+00A0), tr %34,
    fr 5,96 $ (the plain dollar), es-ES 1234 (CLDR's minimum grouping), tr 1,5 B (a thousand); the odometer's separators
    are the locale's group sign; the figures the page writes into sentences, cards and charts follow it too."""
    fr, ca, es, mx, tr = (checks["pageFormats"][name] for name in ("frFR", "frCA", "esES", "esMX", "trTR"))
    assert fr["percent"] == [f"33,5{NB}%", f"34{NB}%", f"33,5{NB}%", f"34,5{NB}%", f"0{NB}%"]
    assert tr["percent"] == ["%33,5", "%34", "%33,5", "%34,5", "%0"]
    assert fr["usd"] == [f"5,96{NB}$", f"-5,96{NB}$", f"1{NNB}235{NB}$", f"1{NNB}234,50{NB}$", f"1,2{NB}k{NB}$",
                         f"100{NB}$", f"17,50{NB}$"]                 # outside the money boxes, CLDR's spaces stay
    assert mx["usd"][:4] == ["$5.96", "-$5.96", "$1,235", "$1,234.50"] and tr["usd"][:3] == ["$5,96", "-$5,96", "$1.235"]
    assert es["count"][3:5] == ["1234", "12.345"] and es["usd"][2] == f"1235{NB}$" and mx["count"][3] == "1,234"
    assert tr["count"][:2] == [f"1,5{NB}B", f"1,5{NB}Mn"] and fr["count"][:3] == [f"1,5{NB}k", f"1,5{NB}M", "999"]
    assert fr["count"][3:] == [f"1{NNB}234", f"12{NNB}345", "6,0×", f"1{NNB}235", "12", "-3,3", f"1{NNB}234 requests"]
    assert ca["count"][3] == f"1{NB}234"
    assert fr["money"] == [f"5,96{NB}$", f"5,96{NB}EUR", f"5,96{NB}EURO"] and mx["money"][1] == f"EUR{NB}5.96"
    assert fr["prose"] == ["You are using this window 12,3 points faster than an even pace.",
                           f"<b>Ends ~33{NB}%</b> · budget 14{NB}%/day", f"33,5{NB}%", "1,2"]     # #98: the catalog's words
    assert tr["prose"][1] == "<b>Ends ~%33</b> · budget %14/day"
    assert tr["ticks"] == ["%0", "%25", "%50", "%75", "%100", "%140"] and fr["ticks"][4] == f"100{NB}%"
    assert fr["odometer"] == [[f"1{NNB}234{NNB}567 tokens, all time", f"1{NNB}234{NNB}567", 2],
                              ["-- tokens, all time", f"0{NNB}000{NNB}000{NNB}000", 3]]
    assert ca["odometer"][0] == [f"1{NB}234{NB}567 tokens, all time", f"1{NB}234{NB}567", 2]
    assert es["odometer"][1] == ["-- tokens, all time", "0.000.000.000", 3]


@ui_only
def test_a_count_in_the_billions_keeps_its_own_digits_in_every_language(checks: dict[str, Any]) -> None:
    """#91's review: Spanish has no unit for 10^9 to 10^10 and writes those counts in millions, so fmtCount's two decimals
    of a billion would read "2250,00 M" for 2,254,000,000 tokens; the page writes the unrounded count in millions
    instead ("2254 M"). From 10^10 Spanish has its unit ("12,50 mil M"); French, Turkish and English are as they were."""
    billions = checks["review"]["billions"]
    assert billions["es-ES"] == [f"2254{NB}M", f"9995{NB}M", f"1500{NB}M", f"12,50{NB}mil{NB}M", f"-2254{NB}M"]
    assert billions["es-MX"] == billions["es-US"] == [f"2254{NB}M", f"9995{NB}M", f"1500{NB}M", f"12.50{NB}mil{NB}M",
                                                      f"-2254{NB}M"]
    assert billions["fr-FR"] == [f"2,25{NB}Md", f"9,99{NB}Md", f"1,50{NB}Md", f"12,50{NB}Md", f"-2,25{NB}Md"]
    assert billions["tr-TR"][:2] == [f"2,25{NB}Mr", f"9,99{NB}Mr"] and billions["fr-CA"][0] == f"2,25{NB}G"
    assert billions["en-US"] == ["2.25B", "9.99B", "1.50B", "12.50B", "-2.25B"]


@ui_only
def test_money_in_another_currency_is_written_with_its_code(checks: dict[str, Any]) -> None:
    """#91's review: in French, Spanish and Turkish a currency other than US dollars is written with its code, as the
    widgets' and the alerts' formats.py writes it, never with a local symbol: fr-CA's own symbol for CAD and es-MX's for
    MXN are the plain "$" the page's US-dollar figures use. English keeps Intl's en-US symbols (CA$5.96)."""
    money = checks["review"]["money"]
    assert money["fr-CA"] == [f"5,96{NB}CAD", f"5,96{NB}MXN", f"-1{NB}234,50{NB}EUR", f"5,96{NB}$"]
    assert money["es-MX"] == [f"CAD{NB}5.96", f"MXN{NB}5.96", f"-EUR{NB}1,234.50", "$5.96"]
    assert money["fr-FR"][2] == f"-1{NNB}234,50{NB}EUR" and money["es-ES"][0] == f"5,96{NB}CAD"
    assert money["tr-TR"][:2] == [f"CAD{NB}5,96", f"MXN{NB}5,96"]
    assert all(row[0] != row[3] and row[1] != row[3] for row in money.values())       # never the US dollars' text
    assert money["en-US"] == ["CA$5.96", "MX$5.96", "-€1,234.50", "$5.96"]


@ui_only
def test_the_alert_levels_percents_follow_the_format_tag(checks: dict[str, Any]) -> None:
    """#91's review: Settings' alert levels and the error for a level set twice write their percent through the formats
    (Turkish %80, French 80 %); the remove buttons' names keep the plain number until their words' text ticket."""
    levels = checks["review"]["levels"]
    assert levels["en-US"] == {"chips": ["50%", "80%"], "error": "80% is already a level.",
                               "labels": ["Remove the 50 percent level", "Remove the 80 percent level"]}
    assert (levels["tr-TR"]["chips"], levels["tr-TR"]["error"]) == (["%50", "%80"], "%80 is already a level.")
    assert (levels["fr-FR"]["chips"], levels["fr-FR"]["error"]) == ([f"50{NB}%", f"80{NB}%"], f"80{NB}% is already a level.")
    assert levels["es-ES"]["chips"] == [f"50{NB}%", f"80{NB}%"] and levels["es-MX"]["chips"] == ["50%", "80%"]
    assert all(row["labels"] == levels["en-US"]["labels"] for row in levels.values())


@ui_only
def test_a_pending_money_note_takes_the_locales_shape(checks: dict[str, Any]) -> None:
    """#91's review: the daily chart's "TOP $00.00" and the cost toolbar's "$000.00", shown until their figure comes, are
    the locale's money with zeros for digits, so the note keeps its shape when the figure lands (English as it was)."""
    pending = checks["review"]["pending"]
    note = "the last 7 days, {} API-equivalent at list prices"      # the catalog's case since #99 (shown the same: CSS, gates.js)
    assert pending["en-US"] == ["Top $00.00", note.format("$000.00"), note.format("$123.45")]   # overview.daily.top (#98)
    assert pending["fr-FR"] == [f"Top 00,00{NB}$", note.format(f"000,00{NB}$"), note.format(f"123,45{NB}$")]
    assert pending["tr-TR"] == ["Top $00,00", note.format("$000,00"), note.format("$123,45")]
    assert pending["es-MX"] == pending["en-US"]


@ui_only
def test_no_month_label_is_cut_and_englishs_column_stays(checks: dict[str, Any]) -> None:
    """#91's review: the month-by-month chart's label column grows to its widest label (fr-CA JUILL. 26), measured here
    with charts.js's own estimate, which is wider than the themes' fonts; English's column stays 64 px (its bars start at
    74, the column and the gap), as before."""
    months = checks["review"]["months"]
    for tag, row in months.items():
        assert row["labels"] == row["full"] and len(row["full"]) == 12, (tag, row["labels"])
        assert not any(ELLIPSIS in label for label in row["labels"]), tag
    assert months["en-US"]["bars"] == months["en-US"]["plain"] == "74"
    assert "JUILL. 26" in months["fr-CA"]["full"] and float(months["fr-CA"]["bars"]) > float(months["fr-CA"]["plain"])
    assert months["tr-TR"]["bars"] == months["es-ES"]["bars"] == "74"


@ui_only
def test_the_money_boxes_take_the_dollar_without_its_space(checks: dict[str, Any]) -> None:
    """Chris's decision on #91 (Q1 (a)): the cost tiles and the big cost figure are sized for English's six characters,
    so French and Spanish drop the space before "$" there, as usage_monitor/formats.py's money does with tight=True for
    the widgets' boxes; the sign keeps its side (es-MX $5.96, tr $5,96), and a compact figure keeps the space before its
    unit. Everywhere else the space stays. A compact figure's side is CLDR's, which CLDR 48 moved for Turkish ($1,2 B):
    the tile is the page's own compact figure without the space beside the "$", on either side."""
    for name, language, tag in (("frFR", "fr", "fr-FR"), ("frCA", "fr", "fr-CA"), ("esES", "es", "es-ES"),
                                ("esMX", "es", "es-MX"), ("trTR", "tr", "tr-TR")):
        page, locale = checks["pageFormats"][name], locale_of(language, tag)
        assert page["tile"][0] == page["hero"][0] == formats.money(5.96, "USD", locale, tight=True), name
        assert page["tile"][1] == formats.money(-5.96, "USD", locale, tight=True), name
        assert page["usd"][0] == formats.money(5.96, "USD", locale), name
        assert not [text for text in page["tile"] + page["hero"] if SPACE_BESIDE_THE_DOLLAR.search(text)], name
    fr, tr, mx = checks["pageFormats"]["frFR"], checks["pageFormats"]["trTR"], checks["pageFormats"]["esMX"]
    assert fr["tile"] == ["5,96$", "-5,96$", "123$", f"1,2{NB}k$", f"1,2{NB}M$"]
    assert fr["hero"] == ["5,96$", f"1{NNB}235$", f"12,3{NB}k$", f"1,2{NB}M$"]
    # Turkish's compact tiles: the digits and the unit with its space, one "$" at an end, on the side fmtUsdShort's
    # compact figure has it (1,2 B $ and 1,2 B$ on CLDR 47; $1,2 B on CLDR 48).
    assert [text.replace("$", "", 1) for text in tr["tile"][3:]] == [f"1,2{NB}B", f"1,2{NB}Mn"]
    assert all(text.count("$") == 1 and "$" in (text[0], text[-1]) for text in tr["tile"][3:]), tr["tile"]
    assert tr["tile"][3] == re.sub(r"\s*\$\s*", "$", tr["usd"][4]) and mx["hero"][:2] == ["$5.96", "$1,235"]
    assert tr["tile"][4].startswith("$") == tr["tile"][3].startswith("$"), tr["tile"]    # both on fmtUsdShort's side


@ui_only
def test_the_pseudo_pages_figures_are_englishs_with_two_changes(checks: dict[str, Any]) -> None:
    """The pseudo-locale's page writes English's figures with U+202F groups and a U+00A0 before "%", and nothing else
    changes: a tile, which has no group and no space, is English's; English is English."""
    pseudo, english = checks["pageFormats"]["pseudo"], checks["pageFormats"]["en"]
    assert pseudo["percent"] == [f"33.5{NB}%", f"34{NB}%", f"33.5{NB}%", f"34.5{NB}%", f"0{NB}%"]
    assert english["percent"] == ["33.5%", "34%", "33.5%", "34.5%", "0%"]
    assert pseudo["count"][3:5] == [f"1{NNB}234", f"12{NNB}345"] and english["count"][3:5] == ["1,234", "12,345"]
    assert pseudo["tile"] == english["tile"] == ["$5.96", "-$5.96", "$123", "$1.2K", "$1.2M"]
    assert pseudo["odometer"][1] == ["-- tokens, all time", f"0{NNB}000{NNB}000{NNB}000", 3]
    assert english["odometer"] == [["1,234,567 tokens, all time", "1,234,567", 2], ["-- tokens, all time", "0,000,000,000", 3]]
    folded = json.dumps(pseudo, ensure_ascii=False).replace(NNB, ",").replace(NB + "%", "%")
    assert json.loads(folded) == english


@ui_only
def test_the_budgets_measure_the_money_boxes_with_what_the_page_writes(checks: dict[str, Any]) -> None:
    """tests/budgets.py's PAGE_MONEY is what the cost tiles and the big cost figure write (#91): each figure, tight as
    those boxes take it, is what the page writes there for one of its language's format tags, at an amount where
    English's own figure has six characters at most (French's and Spanish's exactly; Turkish's with its "$" on either
    side, sign_last, since CLDR 48 puts Turkish's compact "$" first and the boxes count characters); nothing the page
    writes there in any of those tags is wider, so budgets.over() measures the widest (test_budgets.py's ACCEPTED_CUTS
    lists what runs past); and none of it has a space beside the "$"."""
    import budgets

    money = checks["pageMoney"]
    assert money["english"] and max(len(text) for text in money["english"]) <= 6
    assert sorted(money["tags"]) == CLDR_TAGS
    chars = budgets.Measure("chars")
    assert set(budgets.PAGE_MONEY) == {"fr", "es", "tr"}
    for language, figures in budgets.PAGE_MONEY.items():
        written = {text for tag, texts in money["tags"].items() if i18n.primary(tag) == language for text in texts}
        assert not [text for text in written if SPACE_BESIDE_THE_DOLLAR.search(text)], language
        tight = {budgets.tight(figure) for figure in figures}
        side = sign_last if language == "tr" else str
        missing = {side(text) for text in tight} - {side(text) for text in written}
        assert not missing, (language, missing)
        assert max(chars.width(text) for text in tight) == max(chars.width(text) for text in written), language


# ── Dates, times, durations, lists and case on the page (#91, steps 2.3 to 2.7) ──────────────────────────────────

def folded_spaces(texts: Any) -> Any:
    """A 12-hour clock with its U+202F as U+0020: Intl's DateTimeFormat writes the one for the other (node and the
    WebView alike; V2 lists it), so the clock assertions hold either way."""
    return json.loads(json.dumps(texts).replace("\\u202f", " "))


@ui_only
def test_the_pages_dates_and_times_follow_the_format_tag_and_the_clock(checks: dict[str, Any]) -> None:
    """#91 step 2.3: the page's clocks, dates, weekdays and months in the locale, on the clock the monitor follows
    (Windows' 12- or 24-hour setting), and in the page's capitals cased by the language's rule (Turkish NİS, EKİ): fr-CA
    16 H 12, es-ES SÁB, 16:12, tr 12-hour ÖS 4:12. The calendar's names follow the page; charts.js with no formats layer
    keeps English's. English and the pseudo-locale keep English's shapes (the record holds them byte for byte)."""
    d = checks["pageDates"]
    en, pseudo, fr, fr12, ca, es, mx12, tr, tr12 = (d[name] for name in (
        "en", "pseudo", "frFR", "frFR12", "frCA", "esES", "esMX12", "trTR", "trTR12"))
    assert tr["constants"]["MONTHS"] == ["OCA", "ŞUB", "MAR", "N\u0130S", "MAY", "HAZ", "TEM", "AĞU", "EYL", "EK\u0130", "KAS", "ARA"]
    assert tr["constants"]["WEEKDAYS_MON"] == ["PZT", "SAL", "ÇAR", "PER", "CUM", "CMT", "PAZ"]
    assert tr["constants"]["DAYS"][:2] == ["PAZ", "PZT"] and fr["constants"]["WEEKDAYS_MON"][0] == "LUN."
    assert es["constants"]["MONTHS"][8] == "SEPT" and mx12["constants"]["MONTHS"][8] == "SEP"
    assert fr["clock"] == ["16:12", "09:05", "SAM. 16:12"] and ca["clock"] == ["16 H 12", "09 H 05", "SAM. 16 H 12"]
    assert es["clock"] == ["16:12", "9:05", "SÁB, 16:12"] and tr["clock"] == ["16:12", "09:05", "CMT 16:12"]
    assert folded_spaces([fr12["clock"], mx12["clock"], tr12["clock"]]) == [
        ["4:12 PM", "9:05 AM", "SAM. 4:12 PM"], ["4:12 P.M.", "9:05 A.M.", "SÁB 4:12 P.M."], ["ÖS 4:12", "ÖÖ 9:05", "CMT ÖS 4:12"]]
    assert (fr["stamp"], fr["day"], fr["date"], fr["hour"]) == (
        "24 OCT., 16:12", ["SAM. 24 OCT.", "SAM. 24 OCT. 2026"], "24 OCT. 2026", ["16 H", "09 H"])
    assert (tr["stamp"], tr["date"], tr["range"], tr["labels"]) == (
        "24 EK\u0130 16:12", "24 EK\u0130 2026", "1 N\u0130S - 24 EK\u0130", ["9 N\u0130S", "EK\u0130 26", "OCA 27"])
    assert folded_spaces(tr12["hourRange"]) == "ÖS 4 to ÖS 5" and fr["hourRange"] == "16 H to 17 H"
    assert tr["calendar"] == ["OCA 26", "ŞUB", "MAR", "N\u0130S", "PZT", "ÇAR", "CUM"]
    assert fr["calendar"] == ["JANV. 26", "FÉVR.", "MARS", "AVR.", "LUN.", "MER.", "VEN."]
    assert en["calendar"] == ["JAN 26", "FEB", "MAR", "APR", "MON", "WED", "FRI"]
    assert checks["chartsAlone"] == ["DEC", "JAN 27", "FEB", "MON", "WED", "FRI", "LESS", "MORE"]
    assert en["constants"] == {"DAYS": ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"],
                               "WEEKDAYS_MON": ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"],
                               "MONTHS": ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]}
    assert (en["clock"], en["stamp"], en["day"], en["hourRange"], en["labels"]) == (
        ["4:12 PM", "9:05 AM", "SAT 4:12 PM"], "OCT 24 4:12 PM", ["SAT, OCT 24", "SAT, OCT 24, 2026"], "4 PM to 5 PM",
        ["APR 9", "OCT 26", "JAN 27"])
    assert {key: value for key, value in pseudo.items() if key != "plural"} == {
        key: value for key, value in en.items() if key != "plural"}
    assert "\u0307" not in json.dumps([tr, tr12], ensure_ascii=False)


@ui_only
def test_the_pages_durations_are_the_widgets_countdowns_in_cldrs_narrow_units(checks: dict[str, Any]) -> None:
    """#91 step 2.4 (D14): fmtRemain and the ages in French, Spanish and Turkish are CLDR's narrow units, in capitals on a
    badge and as written inside a sentence, with the widgets' parts (no zero tail): the page's countdown is
    render.model.format_countdown's in every tag. Turkish writes its reader's units (#106): 3SA 27DK. English keeps
    2 D 3 H, 2 D 0 H and 3 M; NOW stays English's word (its text ticket's)."""
    d = checks["pageDates"]
    assert d["trTR"]["remain"] == ["2G 3SA", "2G", "3SA 27DK", "1SA", "27DK", "NOW"]
    assert d["frFR"]["remain"] == ["2J 3H", "2J", "3H 27MIN", "1H", "27MIN", "NOW"] and d["frCA"]["remain"][2] == "3H 27M"
    assert d["en"]["remain"] == d["pseudo"]["remain"] == ["2 D 3 H", "2 D 0 H", "3 H 27 M", "1 H 0 M", "27 M", "NOW"]
    for name, language, tag in (("frFR", "fr", "fr-FR"), ("frCA", "fr", "fr-CA"), ("esES", "es", "es-ES"),
                                ("esMX12", "es", "es-MX"), ("trTR", "tr", "tr-TR")):
        locale = locale_of(language, tag)
        assert d[name]["remain"][:5] == [widget_model.format_countdown(s, locale) for s in (183600, 172800, 12420, 3600, 1620)], name
    assert d["trTR"]["age"] == [["0SN", "0sn"], ["12SN", "12sn"], ["3DK", "3dk"], ["1SA", "1sa"], ["3SA", "3sa"], ["2G", "2g"]]
    assert d["frFR"]["age"][2] == ["3MIN", "3min"] and d["esES"]["age"][5] == ["2D", "2d"]
    assert d["en"]["age"] == [["0 S", "0 s"], ["12 S", "12 s"], ["3 M", "3 m"], ["1 H", "1 h"], ["3 H", "3 h"], ["2 D", "2 d"]]
    assert checks["formatsCase"]["englishDuration"].startswith("MonitorFormats.duration serves French, Spanish and Turkish")


@ui_only
def test_lists_keep_englishs_join_and_plurals_their_rules_with_the_locales_number(checks: dict[str, Any]) -> None:
    """#91 step 2.5 (D12, D13): English joins "X, Y and Z" (no Oxford comma, as the page always did); French, Spanish and
    Turkish join as Intl.ListFormat does. plural() keeps English's s rule for its English words, and its number is the
    locale's."""
    d = checks["pageDates"]
    assert d["en"]["list"] == d["pseudo"]["list"] == ["", "A", "A and B", "A, B and C"]
    assert (d["frFR"]["list"][3], d["esES"]["list"][3], d["trTR"]["list"][3]) == ("A, B et C", "A, B y C", "A, B ve C")
    assert d["frFR"]["list"][:3] == ["", "A", "A et B"]
    assert d["en"]["plural"] == ["1 session", "1,234 requests"] and d["esES"]["plural"] == ["1 session", "1234 requests"]
    assert d["frFR"]["plural"][1] == "1\u202f234 requests" and d["trTR"]["plural"][1] == "1.234 requests"


@ui_only
def test_names_in_capitals_follow_the_pages_language_and_english_words_englishs(checks: dict[str, Any]) -> None:
    """#91 step 2.7 (D7): a name (a model, a surface) in capitals is cased by the page's language, so Haiku is HAİKU on a
    Turkish page (Chris's decision); English words kept English's rule in capitals (SESSIONS, never SESSİONS) until their text
    ticket gave them their catalog's language: the guard's rows and a failure's reason (#100) are lines in natural case with
    the language they came from (lang="en" where it is not the page's), the monitor's reason as it came. formats.js's upper
    and lower take a language or a tag and never leave a combining dot; tName is translate="no" and no lang of its own, so CSS
    capitals follow the page."""
    d = checks["pageDates"]
    assert d["trTR"]["named"] == ["HA\u0130KU 4.5", "CLAUDE \u0130N CHROME"]
    assert d["en"]["named"] == d["frFR"]["named"] == ["HAIKU 4.5", "CLAUDE IN CHROME"]
    english = [{"text": "4:07 PM · 2 agents only", "lang": "en"}, {"text": "2 teammates", "lang": "en"}, "signing is missing"]
    assert d["trTR"]["english"] == d["en"]["english"] == d["frFR"]["english"] == english
    case = checks["formatsCase"]
    assert case["tr"] == ["\u0130STANBUL ILIK", "istanbul \u0131l\u0131k", "i", "I", "i"]
    assert case["en"] == ["I", "\u0130", "\u0130", "\u0131", "i\u0307"]               # English is Unicode's own rule, as str.lower()
    assert case["hours"] == [24, 12, 12, 24, 12]                        # English and the pseudo-locale: always 12-hour
    assert checks["i18n"]["name"] == '<span translate="no">Opus &lt;4&gt;</span>'


# The bare case calls app.js may make: ids, never words (D8 of #91's plan); some reach the page as id-derived text (an
# export format, an accent's letters, an unknown currency code). Words go through the formats:
# FMT.upper(text) for a name (the page's language) and FMT.upper(text, "en") for English words (English's rule, until
# the text tickets #98 to #101 give each its catalog's language).
APP_BARE_CASE_CALLS = {
    'String(currency || "USD").trim().toUpperCase()': "fmtMoney: the currency's ISO code",
    'String(limit.severity || "").toLowerCase()': "severityOf: a severity id",
    "name.toLowerCase() !== accent.toLowerCase()": "accentTitled: a colour's name against its id",
    "var label = fmt.toUpperCase();": "exportData: the export format's id (CSV, JSON)",
    "accent.slice(0, 3).toUpperCase()": "accentShort: an accent id's first letters (a name's: Night City's)",
    'String(limit.label || "scoped").toLowerCase()': "guardOverOf (#128): a scoped limit's id, as agent/guard.py names it",
}
CASE_CALL = re.compile(r"\.to(?:Locale)?(?:Upper|Lower)Case\b")


def test_app_js_cases_text_through_the_formats_and_ids_alone_with_the_bare_calls() -> None:
    """D8 of #91's plan: every bare upper- or lower-case call in app.js is one of the ids listed, each once; text people
    read is cased through the formats (FMT.upper, FMT.lower), by the page's language for a name and by English's rule
    for English words."""
    code = strip_comments(APP_CODE)
    calls = [m.start() for m in CASE_CALL.finditer(code)]
    allowed: set[int] = set()
    for snippet in APP_BARE_CASE_CALLS:
        assert code.count(snippet) == 1, snippet
        at = code.index(snippet)
        allowed |= {m.start() + at for m in CASE_CALL.finditer(snippet)}
    stray = [code[max(0, i - 60):i + 14].strip().splitlines()[-1] for i in calls if i not in allowed]
    assert not stray, stray
    assert len(calls) == len(allowed) == 7


# ── V2 of #91's plan (D1): the page's formats are the widgets', for every format tag ──────────────────────────────

CLDR_JS = Path(__file__).resolve().parent / "webui_cldr.js"
# The grid tests/webui_cldr.js writes with formats.js and python_formats() with formats.py. Times are UTC wall times;
# day 0 is Monday 2026-10-19.
CLDR_GRID: dict[str, Any] = {
    "numbers": ["1234.5", "12345", "-1234567.25", "0.5", "1234"], "ungrouped": ["1234.5"],
    "percents": ["34", "-34", "33.5", "1234"], "tight": ["34", "100"],
    "amounts": [5.96, -5.96, 1234.56], "code": "EURO", "codes": ["EUR", "CAD"],
    "times": [[0, 5], [9, 39], [12, 0], [16, 12], [23, 59]],
    "dayTimes": [[day, 16, 12] for day in range(7)] + [[5, 9, 5]],
    "durations": [[[2, "d"], [3, "h"]], [[1, "d"]], [[21, "d"], [1, "h"]], [[1, "h"]], [[3, "h"], [27, "m"]],
                  [[2, "h"], [1, "m"]], [[27, "m"]], [[1, "m"]], [[12, "s"]], [[1, "s"]], [[0, "s"]]],
    "cases": ["Haiku", "istanbul \u0131l\u0131k", "\u0130STANBUL ILIK", "HAFTALIK", "Claude Instant", "N\u0130S EK\u0130", "ÇĞÖŞÜ çğöşü"],
}
CLOCKS_12 = ("clock12", "dayClock12")


def python_formats(tag: str) -> dict[str, list[str]]:
    """CLDR_GRID through usage_monitor/formats.py and casing.py, field by field as tests/webui_cldr.js names them."""
    from datetime import datetime

    from usage_monitor import casing

    language, g = i18n.primary(tag), CLDR_GRID
    row: dict[str, list[str]] = {}
    for clock in (24, 12):
        locale = i18n.Locale(setting="system", language=language, system="en", format=tag, clock=clock, offered=("en",))
        if clock == 24:
            row["number"] = [formats.number(d, locale) for d in g["numbers"]] + [
                formats.number(d, locale, group=False) for d in g["ungrouped"]]
            row["percent"] = [formats.percent(d, locale) for d in g["percents"]] + [
                formats.percent(d, locale, tight=True) for d in g["tight"]]
            row["usd"] = row["moneyUsd"] = [formats.money(a, "USD", locale) for a in g["amounts"]]
            row["usdTight"] = [formats.money(a, "USD", locale, tight=True) for a in g["amounts"]]
            row["moneyCode"] = [formats.money(a, g["code"], locale) for a in g["amounts"]]
            row["moneyIso"] = [formats.money(a, code, locale) for code in g["codes"] for a in g["amounts"]]
            row["weekday"] = [formats.weekday(i, locale) for i in range(7)]
            row["month"] = [formats.month(i, locale) for i in range(12)]
            row["duration"] = row["durationUnits"] = [
                formats.duration([(count, unit) for count, unit in parts], locale) for parts in g["durations"]]
            row["upper"] = [casing.upper(text, language) for text in g["cases"]]
            row["lower"] = [casing.lower(text, language) for text in g["cases"]]
        row[f"clock{clock}"] = [formats.clock(datetime(2026, 10, 19, h, m), locale) for h, m in g["times"]]
        row[f"dayClock{clock}"] = [formats.day_clock(datetime(2026, 10, 19 + day, h, m), locale) for day, h, m in g["dayTimes"]]
    return row


# The spaces a 12-hour clock writes inside or beside its day period, and the day periods of fr, es and tr's 12-hour
# clocks as cldr.py's am_pm and node's Intl write them (AM, a. m. with its space inside, a.m., ÖÖ), with a space on
# either side: Turkish writes the period before the time.
_CLOCK_SPACE = "[ \u00a0\u202f]"
_DAY_PERIOD = re.compile(rf"{_CLOCK_SPACE}?(?<!\w)(?:AM|PM|ÖÖ|ÖS|[ap]\.{_CLOCK_SPACE}?m\.)(?!\w){_CLOCK_SPACE}?")


def clock_spaces_folded(text: str) -> str:
    """A 12-hour clock with each space inside its day period or beside it as U+0020. Which of U+0020, U+00A0 and U+202F
    sits there is the one difference V2 lets pass in a 12-hour clock, on both sides (KNOWN_CLOCK_SPACES): it is safe,
    since the widgets draw U+202F as U+00A0 (engine.drawn, #92), as wide as a space, so the clock reads the same. A
    space missing or added, another period, another digit, or another space anywhere else still differs."""
    return _DAY_PERIOD.sub(lambda m: re.sub(_CLOCK_SPACE, " ", m.group(0)), text)


SEEN = "node v24.13.0, ICU 77.1, CLDR 47.0"
SEEN_48 = "node v20.20.2, ICU 78.2, CLDR 48.0"            # CI's run 45563782300 (windows-latest)
TABLE = "cldr.py: CLDR 47, Babel 2.18.0"
# The two spaces clock_spaces_folded lets differ in every 12-hour clock, each with what the page writes on each CLDR
# version it was seen on (its example's clock12 at 16:12, checked on that version) and what cldr.py writes.
KNOWN_CLOCK_SPACES = (
    {"tags": "every tag", "fields": CLOCKS_12, "page": {"47.0": "4:12 PM", "48.0": "4:12 PM"}, "python": "4:12\u202fPM",
     "example": "fr-FR", "page_versions": (SEEN, SEEN_48), "python_version": TABLE,
     "why": "Intl's DateTimeFormat writes U+0020 where CLDR's 12-hour patterns put U+202F beside the day period"},
    {"tags": "Spanish's", "fields": CLOCKS_12, "page": {"47.0": "4:12 p.\u00a0m.", "48.0": "4:12 p. m."},
     "python": "4:12\u202fp.\u202fm.", "example": "es-ES", "page_versions": (SEEN, SEEN_48), "python_version": TABLE,
     "why": "the space inside Spanish's day period: Intl writes U+00A0 from ICU 77.1 (CLDR 47.0) and U+0020 from "
            "ICU 78.2 (CLDR 48.0); Babel 2.18.0's day periods hold U+202F"},
)
# Where node's Intl and cldr.py differ beyond those two: (tag, field) -> what each writes for the field's grid row,
# with the versions it was seen on and why (known() adds one). The regions #91 listed (es-AR, es-CO, es-GQ, es-PY,
# fr-MA, tr-CY) follow the page since #111, through tests/cldr_gen.py's PAGE_RULES and formats.money's tight. What is
# left is one node build's own data, not the page's.
KNOWN_CLDR_DIFFERENCES: dict[tuple[str, str], dict[str, Any]] = {}


def known(tag: str, field: str, page: list[str], python: list[str], why: str, seen: str = SEEN) -> None:
    KNOWN_CLDR_DIFFERENCES[(tag, field)] = {"page": page, "python": python, "page_versions": seen, "python_version": TABLE,
                                           "why": why}


_MA_NODE_PERIODS = ("node 20's full ICU 78.2 data writes fr-MA's day periods as French's AM and PM. Chromium's ICU 78.2 "
                    "data (VS Code's Electron, the build WebView2 carries) and node 24's ICU 77.1 write a.m. and p.m., "
                    "which the widgets follow (#111)")
known("fr-MA", "clock12", ["12:05 AM", "9:39 AM", "12:00 PM", "4:12 PM", "11:59 PM"],
      [f"12:05{NNB}a.m.", f"9:39{NNB}a.m.", f"12:00{NNB}p.m.", f"4:12{NNB}p.m.", f"11:59{NNB}p.m."], _MA_NODE_PERIODS,
      seen=SEEN_48)
known("fr-MA", "dayClock12",
      [f"{day}. 4:12 PM" for day in ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")] + ["sam. 9:05 AM"],
      [f"{day}. 4:12{NNB}p.m." for day in ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")] + [f"sam. 9:05{NNB}a.m."],
      _MA_NODE_PERIODS, seen=SEEN_48)


@pytest.fixture(scope="module")
def cldr_page() -> dict[str, Any]:
    """What tests/webui_cldr.js wrote with formats.js for every format tag over CLDR_GRID (one node run, TZ=UTC)."""
    run = subprocess.run([node_binary(), str(CLDR_JS), str(WEBUI), json.dumps(CLDR_TAGS), json.dumps(CLDR_GRID)],
                         capture_output=True, text=True, timeout=120, check=False, encoding="utf-8",
                         env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


def node_versions(page: dict[str, Any]) -> str:
    versions = page["versions"]
    return f"node {versions['node']}, ICU {versions['icu']}, CLDR {versions['cldr']}"


def page_differences(pages: dict[str, dict[str, list[str]]]) -> dict[tuple[str, str], dict[str, list[str]]]:
    """Each (tag, field) where the page's row is not what python_formats(tag) writes: a 12-hour clock compared after
    clock_spaces_folded on both sides, every other field as written. Each entry holds both rows as written."""
    found: dict[tuple[str, str], dict[str, list[str]]] = {}
    for tag, page in pages.items():
        for field, values in python_formats(tag).items():
            if field in CLOCKS_12:
                differs = list(map(clock_spaces_folded, page[field])) != list(map(clock_spaces_folded, values))
            else:
                differs = page[field] != values
            if differs:
                found[(tag, field)] = {"page": page[field], "python": values}
    return found


def not_on_the_list(found: dict[tuple[str, str], dict[str, list[str]]]) -> dict[str, dict[str, list[str]]]:
    """The differences KNOWN_CLDR_DIFFERENCES does not list with exactly these two rows."""
    listed = {key: {"page": entry["page"], "python": entry["python"]} for key, entry in KNOWN_CLDR_DIFFERENCES.items()}
    return {f"{tag} {field}": diff for (tag, field), diff in found.items() if listed.get((tag, field)) != diff}


@ui_only
def test_the_pages_formats_are_the_widgets_in_every_format_tag(cldr_page: dict[str, Any]) -> None:
    """V2 of #91's plan (D1): in every format tag of French, Spanish and Turkish, the page's numbers, percents, money,
    12- and 24-hour clocks, day clocks, weekdays, months, durations (both ways, D14) and letter case (formats.js through
    node's Intl) are what formats.py and casing.py write from cldr.py, except the differences listed above, each with
    both values and both versions. A difference not on the list fails with its entry: check which side is right first
    (a wrong table is fixed in tests/cldr_gen.py, a wrong page in formats.js), then list it with the versions it was
    seen with. On the versions the list was made with, a listed difference that is gone fails too; on each CLDR version
    a clock rule lists, its example is what that version writes."""
    versions = node_versions(cldr_page)
    print(f"V2: the page's Intl on {versions}; the widgets' {TABLE}")
    assert sorted(cldr_page["tags"]) == CLDR_TAGS
    for tag in CLDR_TAGS:
        assert cldr_page["tags"][tag]["tag"] == tag, (tag, cldr_page["tags"][tag]["tag"])
    found = page_differences(cldr_page["tags"])
    unknown = not_on_the_list(found)
    assert not unknown, f"{versions} against {TABLE}, not on the list: " + json.dumps(unknown)
    seen_here = {key for key, entry in KNOWN_CLDR_DIFFERENCES.items() if entry["page_versions"] == versions}
    assert sorted(seen_here - set(found)) == [], "listed, no longer different"
    cldr_version = cldr_page["versions"]["cldr"]
    for rule in KNOWN_CLOCK_SPACES:
        if cldr_version in rule["page"]:
            assert cldr_page["tags"][rule["example"]]["clock12"][3] == rule["page"][cldr_version], (cldr_version, rule)
        assert python_formats(rule["example"])["clock12"][3] == rule["python"], rule


def test_v2s_12_hour_fold_lets_only_the_space_beside_a_day_period_differ() -> None:
    """V2's one fold in a 12-hour clock (clock_spaces_folded): es-ES's page as CLDR 47 writes it (U+00A0 inside the day
    period) and as CLDR 48 writes it (U+0020) are the widgets' clocks (U+202F); a page that differs from them by
    anything else in the same field (the space inside or before the period gone, a space added, the other period, a
    digit, the space after the weekday) is a difference V2 does not list, so it fails V2. node is not needed: the pages
    are made from formats.py's own rows."""
    python = python_formats("es-ES")

    def page_with(change: Any) -> dict[str, dict[str, list[str]]]:
        rows: dict[str, Any] = {field: list(values) for field, values in python.items()}
        for field in CLOCKS_12:
            rows[field] = [change(text) for text in rows[field]]
        return {"es-ES": {"tag": "es-ES", **rows}}

    def on_47(text: str) -> str:
        return text.replace("\u202fa.\u202fm.", " a.\u00a0m.").replace("\u202fp.\u202fm.", " p.\u00a0m.")

    def on_48(text: str) -> str:
        return text.replace("\u202f", " ")

    assert "\u202fp.\u202fm." in python["clock12"][3] and "\u202fa.\u202fm." in python["dayClock12"][7]
    assert on_47(python["clock12"][3]) == "4:12 p.\u00a0m." and on_48(python["clock12"][3]) == "4:12 p. m."
    assert page_differences(page_with(on_47)) == page_differences(page_with(on_48)) == {}
    both = {("es-ES", "clock12"), ("es-ES", "dayClock12")}
    for change, fields in (
            (lambda t: on_48(t).replace("a. m.", "a.m.").replace("p. m.", "p.m."), both),      # inside the period: gone
            (lambda t: on_48(t).replace(" a. m.", "a. m.").replace(" p. m.", "p. m."), both),  # before it: gone
            (lambda t: on_48(t).replace("p. m.", "p.  m."), both),                              # a space added
            (lambda t: on_48(t).replace("p. m.", "a. m."), both),                               # the other period
            (lambda t: on_47(t).replace("4:12", "4:13"), both),                                 # a digit
            (lambda t: on_48(t).replace(", ", ",\u00a0"), {("es-ES", "dayClock12")})):          # after the weekday
        found = page_differences(page_with(change))
        assert set(found) == fields and set(not_on_the_list(found)) == {f"{tag} {field}" for tag, field in fields}
    for rule in KNOWN_CLOCK_SPACES:
        assert {clock_spaces_folded(text) for text in rule["page"].values()} == {clock_spaces_folded(rule["python"])}


@ui_only
def test_a_duration_is_the_same_with_intls_duration_format_and_without(cldr_page: dict[str, Any]) -> None:
    """D14 of #91's plan: formats.js writes a duration with Intl.DurationFormat where the WebView has it, else each unit
    through NumberFormat, joined as a unit list. The two must write the same text in every tag; if they ever differ,
    DURATION_FORMAT = false in formats.js writes them all the second way. A node without DurationFormat (node 20) skips
    this, and runs only the second way (which V2 holds to formats.py)."""
    assert cldr_page["versions"]["unitsWithDurationFormat"] is False          # the second way ran without it
    if not cldr_page["versions"]["durationFormat"]:
        pytest.skip(f"{node_versions(cldr_page)} has no Intl.DurationFormat: only the NumberFormat way runs here")
    differ = {tag: [row["duration"], row["durationUnits"]] for tag, row in cldr_page["tags"].items()
              if row["duration"] != row["durationUnits"]}
    assert not differ, differ
    assert cldr_page["tags"]["tr-TR"]["duration"][3:5] == ["1sa", "3sa 27dk"]                # #106's reader's units


def test_the_language_row_is_wired_into_the_settings_page() -> None:
    """#87: the row is on the Settings page, follows the stored choice, and its button saves it; a new state checks the
    locale before anything else."""
    assert "languageRow()" in function_body(APP_CODE, "settingsPage")
    assert "syncLanguage(main);" in function_body(APP_CODE, "syncSettings")
    assert re.search(r'action === "language-apply"\) \{\s*applyLanguage\(\);', function_body(APP_CODE, "settingsClick"))
    assert re.match(r"\{\s*if \(localeReload\(\)\) \{", function_body(APP_CODE, "onState"))


def test_the_language_rows_list_sits_under_its_words_in_every_look() -> None:
    """#108: the row stacks (.is-stack). Beside its words, where Settings has two columns, the list and its button left the
    sentence 64 px in English in a 1060 px window and 11 px in French, where it ran under the list. The quiet hours' row,
    with the same .nm-quiet, keeps its boxes at the right. Outside English a word longer than its line breaks in a row's
    help in every look. The stand-in's widths step and the real web view measure it (formChecks, ROW_WORDS_MIN)."""
    assert '<div class="nm-row-set is-stack"><span><span class="t" id="language-t">' in function_body(APP_CODE, "languageRow")
    for theme_id in THEME_IDS:
        css = THEME_CSS[theme_id]
        assert re.search(r"^\.nm-row-set\.is-stack \{ grid-template-columns: minmax\(0, 1fr\);", css, re.M), theme_id
        assert re.search(r"^\.nm-row-set\.is-stack > \.nm-quiet \{ justify-content: flex-start; \}", css, re.M), theme_id
        assert re.search(r"^\.nm-quiet \{[^}]*justify-content: flex-end; \}", css, re.M), theme_id
        assert any(".nm-row-set .d" in sel and "overflow-wrap: break-word" in body for sel, body in outside_english_rules(theme_id)), theme_id


@ui_only
def test_the_language_row_shows_once_a_second_language_is_offered(checks: dict[str, Any]) -> None:
    row = checks["i18n"]["row"]
    assert ('<select class="nm-select" id="set-language" aria-labelledby="language-t" aria-describedby="language-d"'
            ' data-synced="fr">') in row                                              # no data-key: Apply saves it
    assert 'data-key="language"' not in row
    assert '<option value="system" lang="en">System default (Türkçe)</option>' in row  # names what system resolves to
    assert ('<option value="en" lang="en">English</option><option value="fr" lang="fr" selected>Français</option>'
            '<option value="tr" lang="tr">Türkçe</option>') in row                    # each named in itself
    assert '<span lang="en">Language</span>' in row                                   # English on a French page
    assert '<button class="nm-btn" type="button" data-action="language-apply"><span lang="en">Apply</span></button>' in row
    assert checks["i18nEnglishRow"] == ""                                              # English alone: nothing to choose
    assert '<option value="fr" lang="fr">Français</option>' in checks["i18nDevRow"]    # a dev instance's language


@ui_only
def test_the_language_list_keeps_a_pick_until_it_is_applied(checks: dict[str, Any]) -> None:
    assert checks["i18nSync"] == {"kept": "tr", "followed": "system", "synced": "system"}
    assert checks["i18nApply"] == [{"url": "/api/settings", "method": "POST", "body": {"language": "tr"}}]
    assert checks["i18nApplyClick"] == [{"url": "/api/settings", "method": "POST", "body": {"language": "es"}}]


@ui_only
def test_a_language_change_reloads_the_page_once(checks: dict[str, Any]) -> None:
    """The language, the format or the clock: a reload, once. Never on a page that did not know its own locale, and
    never twice in a row for the same locale in a window, so a server that kept serving another locale could not loop
    the page."""
    assert checks["i18nChanged"] == [False, False, False, True, True, True, False]
    assert checks["i18nLocaleReload"] == [[False, 0], [False, 0], [False, 0], [True, 1]]   # own locale, none, null, new
    assert checks["i18nReloads"] == 1
    mark = "usage-monitor-locale-reload:en|en-US|12"
    assert checks["i18nMarks"] == [{"answered": True, "count": 1, "name": mark},          # the first time: a reload
                                   {"answered": False, "count": 0, "name": mark},         # the same again: no loop
                                   {"answered": True, "count": 1, "name": mark}]          # after another locale: again
    assert checks["i18nUnknownPage"] == [{"answered": False, "count": 0, "name": ""}] * 3
    assert checks["i18nArrived"] == ""                                      # it came in the marked locale: done
    assert checks["i18nNotArrived"] == "usage-monitor-locale-reload:en|en-US|12"
    english = {**i18n.ENGLISH.as_json(), "offered": ["en"]}                 # the page's own fallback, whatever is offered
    assert checks["i18nDefaultLocale"] == english == checks["i18nBadMeta"] and checks["i18nBadMetaKnown"] is False


# ── The language trial's prompt (#115) ────────────────────────────────────────────

# tests/page_words.js --language-trial: the real page (index.html, formats.js, the catalog, charts.js, app.js, and motion.js with
# each look's theme script where an opening plays) on the small DOM, its small server holding a trial from French (made-up
# words) to the page's language and answering POST /api/language/trial as language_trial.py does.
TRIAL_JS = Path(__file__).resolve().parent / "page_words.js"
from test_motion import css_rules as motion_css_rules  # noqa: E402  (T35 reads the prompt's rules whole)
# the records' five looks, and Starbase's four (#69): its opening's overlay fades for 300 ms, and the prompt waits for it too;
# Overseer's Pip (#81): its hack is the same in all five colours, and its overlay fades for 300 ms too
TRIAL_LOOKS = ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light",
               *(f"starbase-{v.id}" for v in themes.get_theme("starbase").variants), "overseer-pip"]
TRIAL_SHEET_RULES = {"nostromo": ".nm-trial-actions .nm-btn { height: auto; min-height: 28px; padding-block: 4px; white-space: normal; }",
                     "night_city": ".nm-trial-actions .nm-btn { height: auto; min-height: 28px; padding-block: 4px; white-space: normal; }",
                     "gates": ".nm-trial-actions .nm-btn { height: auto; min-height: 32px; padding-block: 4px; white-space: normal; }",
                     "starbase": ".nm-trial-actions .nm-btn { height: auto; min-height: 28px; padding-block: 4px; white-space: normal; }",
                     "overseer": ".nm-trial-actions .nm-btn { height: auto; min-height: 24px; padding-block: 4px; white-space: normal; }"}


@pytest.fixture(scope="module")
def trial_page() -> dict[str, Any]:
    """What tests/page_words.js --language-trial found (one node run for the module, the inputs' TZ)."""
    run = subprocess.run([node_binary(), str(TRIAL_JS), str(WEBUI), "--language-trial"], capture_output=True, text=True, timeout=300,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    found = json.loads(run.stdout)
    assert found["problems"] == []
    return found


@ui_only
@pytest.mark.parametrize("key", ["Enter", "Space", "Escape"])
@pytest.mark.parametrize("look", TRIAL_LOOKS)
def test_a_key_that_ends_the_opening_never_answers_the_prompt(trial_page: dict[str, Any], look: str, key: str) -> None:
    """#115's critic 1: in each look, Enter, Space or Esc pressed during the reopened window's opening ends it, and the prompt
    opens after it with focus on Keep; that key never keeps or reverts, tapped (the prompt opens a task after it: Chromium's
    Enter would click a Keep focused in the same task) or held (its repeats on Keep answer nothing). The review: nor with
    its keypress coming once the prompt is open (late: on Windows it is an input event of its own; the keydown is
    cancelled, so none comes), nor a second key pressed while the opening's overlay leaves (again: the prompt waits for the
    overlay, and that key's keypress, once the prompt is open, never comes either)."""
    for how in ("tap", "held", "late", "again"):
        run = trial_page["keys"][f"{look}|{key}|{how}"]
        assert run["during"] == {"bootUp": True, "open": False} and run["atKey"] is False, how     # no prompt over the opening
        assert run["answered"] == [], how
        assert run["open"] is True and run["focus"] == "trial-keep" and run["bootUp"] is False and run["shown"] is True, how
    assert trial_page["keys"][f"{look}|{key}|again"]["again"] == {"overlay": True, "open": False}   # no prompt under it


@ui_only
@pytest.mark.parametrize("look", TRIAL_LOOKS)
def test_the_prompt_shows_after_the_opening(trial_page: dict[str, Any], look: str) -> None:
    """T28: left alone, the prompt opens as the opening ends and its overlay has gone (never while its curtain or overlay is
    up, the overlay still leaving included: #115's review) and says shown then; with reduced motion there is no opening and
    it opens with the first state; a trial for another locale than the page's (an old window the monitor is about to
    close) shows none."""
    run = trial_page["afterOpening"][look]
    assert run["wasUp"] is True and run["overlap"] is False
    assert run["ended"] is not None and run["opened"] == run["ended"] == run["shownAt"]
    reduced = trial_page["reduced"]
    assert reduced["open"] is True and reduced["inert"] is True and reduced["focus"] == "trial-keep" and reduced["shown"] == ["shown"]
    assert trial_page["otherLocale"] == {"open": False, "posts": 0}


@ui_only
def test_an_overlay_that_never_leaves_holds_the_prompt_for_its_limit_only(trial_page: dict[str, Any]) -> None:
    """#115's review: the prompt waits for the opening's overlay to leave, but one that never goes holds it for
    TRIAL_OVERLAY_MS (1.5 s) after the key that ended the opening, and no longer: it opens then and says shown, so the
    monitor's show limit need not revert it."""
    assert trial_page["stuckOverlay"] == {"opened": 1500, "shownAt": 1500, "answered": []}
    assert re.search(r"var TRIAL_OVERLAY_MS = 1500;", APP)


def test_the_prompt_waits_for_every_looks_opening_overlay() -> None:
    """#69: app.js's TRIAL_OVERLAYS names each look's opening overlay while it is drawn (Starbase's has no "on" class: it is in
    the page only while drawn), one for each theme that has an opening (motion.js's BOOT_KEYS), so a new theme's opening
    cannot open the prompt under its fading overlay; page_checks.js's trial reading, which the real web view and the stand-in
    run, reads the same list. #81: Overseer's (.ov-boot) is "on" until overseer.js takes it out, 340 ms after its hand-over
    or a skip, inside TRIAL_OVERLAY_MS."""
    overlays = re.search(r'var TRIAL_OVERLAYS = "([^"]+)";', APP).group(1)
    assert overlays == "#boot.is-on, .g-boot.is-on, .nc-boot.is-on, .sb-boot, .ov-boot.is-on"
    booted = set(re.findall(r'(\w+): "[\w-]+-boot-session"', read("motion.js")))
    assert booted == set(added_themes.with_file(".js")) == {"nostromo", "night_city", "gates", "starbase", "overseer"}
    overseer = read("themes/overseer.js")
    fade, removed = (int(re.search(rf"\b{k}: (\d+)", overseer).group(1)) for k in ("fade", "removed"))
    assert "hideTimer = window.setTimeout(hide, OH.fade + 40);" in overseer and fade + 40 <= 1500 and removed == 2490
    checks_js = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    assert f'document.querySelectorAll("{overlays}")' in checks_js


@ui_only
def test_the_prompt_markup_speaks_both_languages(trial_page: dict[str, Any]) -> None:
    """T29: an alertdialog labelled and described by both halves; the new language's half from the page's catalog, the previous
    one's from the monitor's words with its lang; the language's name in itself, lang and translate="no"; each button a line a
    language. The previous half and the second lines are left out where they read the same (an empty fr.json today)."""
    two = trial_page["markupFrench"]["markup"]
    name = '<span lang="fr" translate="no">Français</span>'
    assert two.startswith('<div class="nm-trial" id="language-trial" role="alertdialog" aria-modal="true" tabindex="-1" '
                          'aria-labelledby="trial-t trial-t2" aria-describedby="trial-d trial-d2"><div class="nm-trial-box">')
    assert ('<section class="nm-trial-half" data-trial-half="chosen"><h2 class="nm-trial-t" id="trial-t">Keep this language?</h2>'
            f'<p class="nm-trial-d" id="trial-d">Going back to {name} in 15 seconds.</p></section>') in two
    assert ('<section class="nm-trial-half" data-trial-half="previous" lang="fr"><h2 class="nm-trial-t" id="trial-t2">Garder cette '
            f'langue ?</h2><p class="nm-trial-d" id="trial-d2">Retour au {name} dans 15 secondes.</p></section>') in two
    assert ('<div class="nm-trial-actions"><button class="nm-btn solid" type="button" data-action="trial-keep"><span>Keep</span>'
            '<span lang="fr">Garder</span></button><button class="nm-btn" type="button" data-action="trial-revert"><span>Revert</span>'
            '<span lang="fr">Revenir</span></button></div>') in two
    assert "aria-live" not in two                                          # read once when it opens, not at each tick
    one = trial_page["markupEnglish"]
    assert 'aria-labelledby="trial-t" aria-describedby="trial-d"' in one and "trial-t2" not in one and 'data-trial-half="previous"' not in one
    assert "<span>Keep</span></button>" in one and "<span>Revert</span></button>" in one
    system = trial_page["markupSystem"]
    assert f"Going back to System default ({name}) in 15 seconds." in system
    assert f"Retour au Langue du système ({name}) dans 15 secondes." in system
    # the review: a stored language that is not offered reads as System, and the prompt names what a revert shows
    assert trial_page["markupNotOffered"] == system and 'lang="es"' not in trial_page["markupNotOffered"]


@ui_only
def test_the_prompt_keyboard(trial_page: dict[str, Any]) -> None:
    """T30: focus on Keep when it opens; Tab and Shift+Tab stay on Keep and Revert; Enter on Keep keeps, on Revert reverts (the
    button's own action), on the dialog keeps; Esc reverts. After Keep focus goes back to the page, and after each answer
    the page behind is live again (no inert left: #115's review)."""
    assert trial_page["tab"] == ["trial-keep", "trial-revert", "trial-keep", "trial-revert", "trial-keep"]
    assert trial_page["enterOn"]["keep"] == {"answered": ["keep"], "open": False, "focus": "main", "inert": False}
    revert = trial_page["enterOn"]["revert"]
    assert revert["answered"] == ["revert"] and revert["open"] is False and revert["inert"] is False
    assert trial_page["enterOn"]["dialog"] == {"answered": ["keep"], "open": False, "focus": "main", "inert": False}
    assert trial_page["escape"] == {"answered": ["revert"], "open": False, "inert": False}


@ui_only
def test_the_page_never_reverts_by_itself(trial_page: dict[str, Any]) -> None:
    """T31: the sentence counts the seconds the trial's view says are left (remaining_ms 9000 -> 9), on the page's clock between
    states, in both halves; at 0 it stays at 0 and asks allow_focus once (the window a revert opens may take the front), and
    the page sends nothing: the monitor reverts."""
    run = trial_page["countdown"]
    assert run["bodies"] == ["Going back to Français in 9 seconds.", "Going back to Français in 8 seconds.",
                             "Going back to Français in 5 seconds.", "Going back to Français in 1 second.",
                             "Going back to Français in 0 seconds.", "Going back to Français in 0 seconds."]
    assert run["previousBody"] == "Retour au Français dans 0 seconde."              # French's one: 0 and 1
    assert run["answered"] == [] and run["posts"] == [] and run["open"] is True and run["focusAsks"] == 1


@ui_only
def test_a_trial_page_waits_for_its_window_to_close(trial_page: dict[str, Any]) -> None:
    """T32 and critic 3: a page whose monitor moved to another locale does not reload while the trial is closing its window
    (reopening, reverting); with no window to reopen (showing: a browser, the dev server) it reloads once, and forgets every
    opening's flag first (only those), so the reloaded page plays its opening."""
    reload = trial_page["reload"]
    flags = ["g-boot-session", "nc-boot-session", "nm-boot-session", "other-key", "ov-boot-session", "sb-boot-session"]   # sorted; #69, #81
    assert reload["reopening"] == {"reloads": 0, "flags": flags} and reload["reverting"] == {"reloads": 0, "flags": flags}
    assert reload["showing"] == {"reloads": 1, "flags": ["other-key"]}


@ui_only
def test_the_countdown_runs_only_while_the_prompt_can_be_seen(trial_page: dict[str, Any]) -> None:
    """#115's critic 6: a page hidden when the prompt opens says nothing (the monitor's show limit runs); seen, it says shown
    and the count runs; hidden again (minimized, or covered where WebView2 says so) it says hidden and the count waits with
    what was left; seen again, shown, and it goes on from there."""
    steps = trial_page["visibility"]
    assert steps[0] == {"open": True, "posts": [], "phase": "showing"}
    assert steps[1] == {"open": True, "posts": ["shown"], "phase": "counting", "left": 12000}
    assert steps[2] == {"open": True, "posts": ["shown", "hidden"], "phase": "showing", "left": 12000}
    assert steps[3] == {"open": True, "posts": ["shown", "hidden", "shown"], "phase": "counting", "left": 9000}


@ui_only
def test_shown_waits_for_allow_focus_and_keep_needs_no_grant(trial_page: dict[str, Any]) -> None:
    """#115's critic 17: the page asks allow_focus and waits for its answer before it says shown (and before Revert); a bridge
    that never answers holds it FOCUS_WAIT_MS (1 s) at most. Keep asks for no grant: it reopens nothing."""
    assert trial_page["focusHeld"] == {"before": {"asks": 1, "posts": []}, "waiting": [], "after": ["shown"]}
    assert trial_page["focusNever"] == {"early": [], "late": [[1000, "shown"]]}
    assert trial_page["focusKeep"] == {"asks": 0, "answered": ["keep"], "focus": "main", "inert": False}
    assert trial_page["focusRevert"] == {"asks": 1, "beforeGrant": [], "after": ["revert"]}


@ui_only
def test_an_answer_the_monitor_did_not_hear_brings_the_prompt_back(trial_page: dict[str, Any]) -> None:
    """#115's review: the prompt goes at once on Keep; a Keep the monitor did not hear (answered with an error status, or a
    request that failed) brings it back as it opened, focus on Keep and the page behind inert, while the monitor still
    counts. A changed state that lands while Revert waits for allow_focus does not reopen the prompt it answered; the
    revert goes once, on the grant."""
    for fails in ("status", "reject"):
        assert trial_page["answerLost"][fails] == {"answered": ["keep"], "open": True, "focus": "trial-keep", "inert": True}, fails
    assert trial_page["pollBeforeAnswer"] == {"waiting": {"open": False, "answered": [], "states": 1}, "after": ["revert"], "open": False}


@ui_only
def test_the_boot_says_when_it_is_done_and_can_forget(trial_page: dict[str, Any]) -> None:
    """T33: motion.js says mon:boot-done at end() and at a release() with no overlay up, never at begin() (whose release() has
    one up); forget() takes every opening's flag (#69: Starbase's too) and nothing else, and blocked storage throws nothing."""
    assert trial_page["bootDone"] == {"counts": {"begin": 0, "end": 1, "release": 1, "beginAgain": 0, "releaseUp": 0},
                                      "kept": ["other-key"], "threw": False}


def test_the_language_trial_is_wired_into_the_page() -> None:
    """The prompt follows each state after the page's own render, and its listeners start with the page; the reload rule
    reads the trial before it reloads; Apply asks allow_focus before it saves the language."""
    assert re.search(r"render\(\);\s*syncTrial\(\);\s*// the language prompt", function_body(APP_CODE, "onState"))
    assert "watchTrial();" in function_body(APP_CODE, "init")
    assert "afterFocus(function () {" in function_body(APP_CODE, "applyLanguage")
    assert "language_trial" in function_body(APP_CODE, "localeReload")


def test_the_page_holds_no_countdown_of_its_own() -> None:
    """T13's page half: the seconds come from the trial's view (countdown_s, remaining_ms); the trial's code holds no 15."""
    start = APP_CODE.index("// ── The language trial")
    block = strip_comments(APP_CODE[start:APP_CODE.index("/* The hint beside the override", start)])
    assert "countdown_s" in block and "remaining_ms" in block
    assert not re.search(r"\b15\b|\b15000\b", block)


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_the_prompts_buttons_grow_in_every_look(theme_id: str) -> None:
    """T35: each sheet's prompt block (after its update banner's rules) lets the buttons grow to two lines, a span a line (Gates'
    row buttons stack them); and nothing of the prompt moves: no rule that names it (read whole, each declaration on any of
    its lines: #115's review) is a hover or press rule or sets an animation, a transition, or a transform, translate, scale
    or rotate."""
    css = THEME_CSS[theme_id]
    assert css.count(TRIAL_SHEET_RULES[theme_id] + "\n") == 1
    assert ".nm-trial-actions .nm-btn > span { display: block; }" in css
    assert (".nm-trial-actions .nm-btn { flex-direction: column; gap: 0; }" in css) == (theme_id == "gates")
    assert css.index(".nm-trial {") > css.index(".nm-update > .nm-uprog")
    rules = [rule for rule in motion_css_rules(css) if rule.is_style_rule and ".nm-trial" in rule.header]
    assert len(rules) >= 10, [rule.header for rule in rules]
    assert not [rule.header for rule in rules if re.search(r":hover|:active", rule.header)]
    moves = re.compile(r"animation|transition|(?<![-\w])(?:transform|translate|scale|rotate)\s*:")
    assert not [(rule.header, rule.body.strip()) for rule in rules if moves.search(rule.body)]


def test_the_trial_keys_have_notes() -> None:
    """T36: the prompt's four keys are in en.json with a note each, the sentence a plural with one and other."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    for key in ("language.trial.title", "language.trial.body", "language.trial.keep", "language.trial.revert"):
        assert key in english and english.get("_note." + key), key
    assert set(english["language.trial.body"]) == {"one", "other"}
    assert all("{language}" in form and "{count}" in form for form in english["language.trial.body"].values())


@ui_only
def test_the_two_compaction_and_context_figures_say_they_are_different_counters(checks: dict[str, Any]) -> None:
    compactions, context = checks["counters"]
    assert "Size at compaction" in compactions and "Claude Code&#39;s own count" in compactions
    assert "Largest request" in context and "prompt tokens per request, API count" in context
    assert "so the two can differ" in context
    why = why_table()
    assert "own token count" in why["ctx-max"] and "compaction" in why["ctx-max"]
    assert "own count" in why["compact-pre"] and "API" in why["compact-pre"]


@ui_only
def test_the_plan_is_named_by_its_plan_name_never_by_the_internal_tier(checks: dict[str, Any]) -> None:
    pipeline = checks["pipeline"]
    assert "<span>Plan</span><b>MAX 5X</b>" in pipeline        # the label natural case (#99), the name in the page's capitals as before
    assert "DEFAULT" not in pipeline.upper() and "TIER" not in pipeline.upper()


def test_the_supporters_label_is_thank_you_and_a_theme_that_wants_capitals_writes_them_in_css() -> None:
    assert ENGLISH_CATALOG["about.supporters.meta"] == "Thank You" and ENGLISH_CATALOG["about.supporters.meta_unavailable"] == "List unavailable"
    assert '<span class="nm-meta-t" id="about-supporters-meta"\' + lineAttrs(thanks) + ">" + esc(thanks.text) + "</span>' in APP_CODE
    assert 'said ? tLine("about.supporters.meta_unavailable") : tLine("about.supporters.meta")' in function_body(APP_CODE, "renderSupporters")
    assert "thank you" not in APP_CODE.lower()


# ── A page is never empty ─────────────────────────────────────────────────────────

CARDS = {
    "overview": ["limit-session", "limit-weekly", "limit-scoped", "cost", "efficiency", "models", "surfaces", "burn"],
    "limits": ["limit-session", "limit-weekly", "limit-scoped-0", "credits-surfaces"],
    "cost": ["value", "monthly", "windows", "by-model", "by-folder", "threads", "haiku", "fast", "sessions", "credits"],
    "efficiency": ["cache", "thinking", "compactions", "context", "tools", "tool-mix", "mcp-mix", "productivity", "effort",
                   "tokens", "api-web", "pipeline", "not-priced"],
    "history": ["odometer", "calendar", "matrix", "streaks", "export"],
}


@ui_only
def test_a_page_opens_as_its_whole_card_layout_before_any_number_has_arrived(checks: dict[str, Any]) -> None:
    """The tab was empty (a line of text) until its reports came; now every card, title and track is there at once."""
    for page, keys in CARDS.items():
        model = checks["empty"][page]
        assert [c["key"] for c in model["cards"]] == keys, page
        assert model["top"][:3] == ["hazard", "head", "update"]            # the update banner sits under the heading
        for card in model["cards"]:
            html = card["html"]
            assert f'data-card="{card["key"]}"' in html and f'data-state="{card["state"]}"' in html, (page, card["key"])
            assert re.search(r'class="nm-(?:ttl|tag)"', html), (page, card["key"])           # its title is there
            if card["state"] == "pending":
                assert 'aria-busy="true"' in html, (page, card["key"])
        waiting = [c["state"] for c in model["cards"] if c["key"] != "export"]
        assert set(waiting) == {"pending"}, page                                              # export has nothing to wait for


@ui_only
def test_the_placeholder_layout_has_the_cards_of_the_real_one(checks: dict[str, Any]) -> None:
    """A card that appears or goes when the numbers land would move everything under it."""
    def keys(states: list[str]) -> list[str]:
        return [s.split(":")[0] for s in states]

    assert keys(checks["arrived"]["efficiency"]) == CARDS["efficiency"]
    assert keys(checks["arrived"]["history"]) == CARDS["history"]
    assert keys(checks["lastKnown"]) == CARDS["cost"]
    for page in ("overview", "limits"):
        assert keys(checks["stateOnly"][page]) == CARDS[page]


# ── Part 3 (#90): the scripts read ids, never the words on the page ──────────────────────────────────────────

TONE_IDS = {"ok", "warn", "alert", "acc", "neutral"}


def tone_in(html: str) -> str | None:
    found = re.search(r'<span class="nm-chip[^"]*"[^>]*data-tone="([^"]*)"', html)
    return found.group(1) if found else None


@ui_only
def test_every_card_names_itself_by_its_key_the_settings_and_about_cards_too(checks: dict[str, Any]) -> None:
    for page in ("overview", "limits", "cost", "efficiency", "history"):
        keys = [card["key"] for card in checks["empty"][page]["cards"]]
        assert checks["cards"][page] == keys, page
        assert all(checks["cards"][page]), page                                       # no card without a key
    assert checks["cards"]["settings"] == ["theme", "widgets", "data-plan", "alerts", "guard", "system"]
    assert checks["cards"]["about"] == ["about-app", "about-links", "about-credits", "about-fonts", "about-supporters"]
    assert checks["cards"]["limitsInner"] == ["credits", "surfaces"]                  # the Limits wrapper's two sections
    assert checks["cards"]["none"] == ["none"] and "unpriced" in checks["cards"]["unpriced"]


# Each card's Gates icon, as the theme drew it while the icons followed the card titles; Data and plan gained its icon in #90,
# when they began to follow the cards. A key that loses, swaps or gains a glyph fails here.
GATES_CARD_GLYPHS = {
    "cost": "E8C7", "value": "E8C7", "credits": "E8C7", "fast": "E8C7",
    "efficiency": "E945", "cache": "E945", "thinking": "E945", "productivity": "E945",
    "models": "E9F9", "by-model": "E9F9", "effort": "E9F9", "haiku": "E9F9", "tool-mix": "E9F9", "mcp-mix": "E9F9",
    "monthly": "E9F9",
    "surfaces": "E7C4", "by-folder": "E7C4", "threads": "E7C4", "windows": "E7C4",
    "burn": "E9D2", "compactions": "E9D2", "context": "E9D2", "tools": "E9D2", "api-web": "E9D2", "pipeline": "E9D2",
    "tokens": "E9D2",
    "sessions": "E81C", "streaks": "E81C",
    "odometer": "E787", "calendar": "E787", "matrix": "E787",
    "export": "E896", "theme": "E790", "widgets": "E7F4", "data-plan": "E8F1", "alerts": "EA8F", "guard": "EA18",
    "system": "E713", "about-app": "E946", "none": "E946", "about-links": "E71B", "about-supporters": "EB51",
    "unpriced": "E7BA", "not-priced": "E7BA",
}


def test_each_gates_card_keeps_its_icon() -> None:
    rules = re.findall(r'((?:\.nm-card\[data-card="[^"]+"\],?\s*)+)\{\s*--g-ico:\s*"[^0-9A-F"]([0-9A-F]{4})";\s*\}',
                       THEME_CSS["gates"])
    glyphs: dict[str, str] = {}
    for selectors, glyph in rules:
        for key in re.findall(r'data-card="([^"]+)"', selectors):
            assert key not in glyphs, f"{key} is named twice"
            glyphs[key] = glyph
    assert glyphs == GATES_CARD_GLYPHS


@ui_only
def test_gates_names_only_cards_the_pages_build(checks: dict[str, Any]) -> None:
    """Each data-card key gates.css names is carried by a card the page builds; Data and plan is the Settings card's key."""
    named = set(re.findall(r'\[data-card="([^"]+)"\]', THEME_CSS["gates"]))
    built = {key for keys in checks["cards"].values() for key in keys}
    assert named <= built, sorted(named - built)
    assert "data-plan" in named


@ui_only
def test_every_gates_chip_carries_a_tone_id_and_an_unknown_one_is_neutral(checks: dict[str, Any]) -> None:
    tags = list(checks["chipTags"])
    for html in checks["guard"]["live"].values():
        tags += re.findall(r'<span class="nm-chip[^"]*"[^>]*>', html)
    assert len(tags) >= 10
    for tag in tags:
        tone = re.search(r'data-tone="([^"]*)"', tag)
        assert tone and tone.group(1) in TONE_IDS, tag
    assert checks["tones"]["pace"]["noClock"] == "neutral"


@ui_only
def test_a_chip_takes_its_tone_from_its_status_id_not_from_its_words(checks: dict[str, Any]) -> None:
    assert checks["tones"]["pace"] == {"ahead": "warn", "behind": "ok", "onPace": "ok", "noClock": "neutral", "unused": "neutral", "noDraw": "neutral"}
    assert checks["tones"]["session"] == ["alert", "warn", "ok", "neutral", "neutral", "neutral"]     # LIMITED, AT_RISK, SAFE, IDLE, UNKNOWN, unknown
    assert checks["tones"]["weekly"] == ["warn", "ok", "ok", "neutral", "neutral"]                   # AHEAD, ON_PACE, BEHIND, UNKNOWN, unknown
    assert checks["burnTone"] == {"IDLE": "neutral", "SLOW": "neutral", "NORMAL": "ok", "FAST": "acc", "VERY FAST": "warn", "constructor": "neutral"}
    assert checks["paceWords"] == ["Ahead of pace", "Under pace", "No draw"]                         # the catalog's (#98), natural case
    guard = checks["guard"]["live"]
    assert (tone_in(guard["off"]), tone_in(guard["armed"]), tone_in(guard["holding"])) == ("neutral", "ok", "alert")


@ui_only
def test_the_uplink_line_and_the_age_are_written_from_codes_and_units(checks: dict[str, Any]) -> None:
    assert checks["uplinkWords"] == {                                                 # #98: the catalog's, in natural case
        "live": "Live", "loading": "Acquiring", "stale": "Auth lost", "offline": "No carrier", "rate_limited": "Rate limited",
        "no_credentials": "No login", "paused": "Paused", "unknown": "Acquiring", "nolink": "No link"}
    assert [(row["badge"], row["sentence"]) for row in checks["age"]] == [
        ("0 S", "0 s"), ("0 S", "0 s"), ("59 S", "59 s"), ("1 M", "1 m"), ("59 M", "59 m"),
        ("1 H", "1 h"), ("47 H", "47 h"), ("2 D", "2 d"), ("4 D", "4 d")]
    assert checks["ageNone"] == "--"
    assert "These figures are from 3 m ago." in checks["staleBanner"]                 # the sentence reads as it did
    assert ".toLowerCase()" not in function_body(APP_CODE, "staleBanner") and ".toLowerCase()" not in function_body(APP_CODE, "renderAge")
    assert 'replace("UPLINK "' not in APP_CODE


@ui_only
def test_the_scoped_limits_are_matched_by_kind_and_model_so_one_label_can_serve_two(checks: dict[str, Any]) -> None:
    assert checks["scoped"] == {"fable": 10, "opus": 90, "unnamed": 10, "none": None}      # the label is shared; the model is not
    assert checks["scopedSurface"] == {"code": 40, "cowork": 5, "fable": 70}               # no model: the surface tells them apart
    assert ".label" not in function_body(APP_CODE, "matchScoped")


@ui_only
def test_the_accent_tooltip_follows_the_theme_name_and_not_the_colour_word(checks: dict[str, Any]) -> None:
    assert checks["accentTitled"] == {"amber": True, "blue": True, "blackwall": False, "unnamed": False}


@ui_only
def test_the_total_row_of_the_token_table_is_marked_by_a_code(checks: dict[str, Any]) -> None:
    assert checks["tokensTotal"] == "is-today" and checks["tokensToday"] == 1
    assert 'row[0] === "Total"' not in APP_CODE


def test_gates_has_no_english_chip_words_and_its_script_reads_the_tone_attribute() -> None:
    script = read("themes/gates.js")
    assert "TONES" not in script and '"AT RISK"' not in script and '"UNDER PACE"' not in script
    assert 'getAttribute("data-tone")' in function_body(script, "toneChip")


@ui_only
def test_every_card_is_marked_by_how_its_numbers_are_doing(checks: dict[str, Any]) -> None:
    only = checks["stateOnly"]
    assert only["overview"][:3] == ["limit-session:ready", "limit-weekly:ready", "limit-scoped:ready"]   # these come with the state
    assert "cost:pending" in only["overview"] and "efficiency:pending" in only["overview"]                # these need the cost report
    assert only["history"][-1] == "export:ready" and only["history"][0] == "odometer:pending"
    assert all(s.endswith(":ready") for s in checks["arrived"]["history"])
    assert [s for s in checks["arrived"]["efficiency"] if not s.endswith(":ready")] == ["pipeline:pending", "not-priced:pending"]


@ui_only
def test_a_window_that_has_not_come_yet_shows_the_last_windows_numbers_where_they_do_not_depend_on_it(checks: dict[str, Any]) -> None:
    states = dict(s.split(":") for s in checks["lastKnown"])
    assert {k for k, v in states.items() if v == "ready"} == {"value", "monthly", "windows", "sessions"}
    assert {k for k, v in states.items() if v == "pending"} == {"by-model", "by-folder", "threads", "haiku", "fast", "credits"}


@ui_only
def test_a_failed_report_replaces_the_placeholder_inside_its_own_cards_only(checks: dict[str, Any]) -> None:
    for page, failing in (("efficiency", CARDS["efficiency"][:-2]), ("cost", CARDS["cost"][:-1])):
        model = checks["failed"][page]
        assert [c["key"] for c in model["cards"]] == CARDS[page], page             # no card goes
        for card in model["cards"]:
            if card["key"] in failing:
                assert card["state"] == "error", (page, card["key"])
                assert 'class="nm-error"' in card["html"] and 'class="nm-ttl"' in card["html"]      # its title and one line
                assert "nm-stat-v" not in card["html"] and "nm-cells" not in card["html"]            # and no figures
            else:
                assert card["state"] != "error", (page, card["key"])               # a card that does not use the report stands
    assert "Not ready yet" in checks["failed"]["efficiency"]["cards"][0]["html"]       # a 503, the database is still being built
    assert "Could not be loaded" in checks["failed"]["cost"]["cards"][0]["html"]        # anything else


@ui_only
def test_the_toolbar_note_is_a_placeholder_only_while_its_report_is_on_its_way(checks: dict[str, Any]) -> None:
    """A placeholder outside a card has no error swap: left pending after a failed report it would shimmer or flicker for ever."""
    toolbar = checks["toolbar"]
    for name in ("costWaiting", "efficiencyWaiting"):
        assert 'class="nm-toolbar-n" data-pending="" aria-hidden="true"' in toolbar[name], name
    for name in ("costFailed", "efficiencyFailed"):
        assert 'class="nm-toolbar-n"' in toolbar[name] and "data-pending" not in toolbar[name], name
        assert "not loaded" in toolbar[name], name


def test_the_page_keeps_the_last_good_report_of_each_page_in_memory_and_says_when_it_refreshes() -> None:
    code = strip_comments(APP_CODE)
    assert "function lastGoodEntry(" in code and "function syncUpdating(" in code and "UPDATING_DELAY_MS" in code
    assert 'setAttribute("data-updating", "")' in code
    for name in ("data-pending", "data-final", "data-fill", "data-fresh", "data-state", "data-needs"):
        assert name in code, name
    assert "[data-pending],[data-pending] *{color:transparent!important" in code          # a placeholder's text only sizes the slot


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_draws_its_placeholders_and_the_updating_cue(theme_id: str) -> None:
    css = strip_comments(THEME_CSS[theme_id])
    assert "[data-pending]" in css and "[data-updating]" in css, theme_id
    assert re.search(r"\.nm-stat-v[^{]*\{[^}]*background", css), theme_id             # a figure that is not in yet is a block


# ── The hook contract for the motion layer ────────────────────────────────────────

def test_the_header_documents_the_hooks_the_motion_layer_may_implement() -> None:
    for needle in ("enter(main, page)", "cancel(main)", "arrive(card, info)", "mon:card-data", "mon:page-rendered",
                   "fx-run", "fx-quiet", "data-pending", "data-final", "data-fill", "data-fresh", "data-state=pending | ready | error",
                   "data-updating", "window.USAGE_MONITOR_THEME_FX[id]", "fx-hold, which kept the page hidden"):
        assert needle in APP_DOC, needle
    assert "Pending: a page is never empty" in APP_DOC


def test_the_page_calls_the_hooks_and_does_not_wait_for_the_reports() -> None:
    code = strip_comments(APP_CODE)
    for name in ("themeFx", "themeReady", "wantEnter", "playEnterIfDue", "cancelFx", "announce"):
        assert f"function {name}(" in code, name
    assert 'fx.enter(main, key)' in code and 'fx.arrive(u.el, info)' in code and 'fx.cancel(main)' in code
    assert '"mon:card-data"' in code and '"mon:page-rendered"' in code
    assert 'classList.add("fx-hold")' not in code and "pageReady" not in code          # the entrance is not held back by the reports
    assert 'classList.add("fx-quiet")' in code and 'classList.remove("fx-quiet")' in code
    body = function_body(APP_CODE, "playEnterIfDue")
    assert "themeReady()" in body and 'document.visibilityState === "hidden"' in body and "reduceMotion()" in body
    assert "reduceMotion()" in function_body(APP_CODE, "announce")                      # nothing is called under reduced motion


# ── The update banner ─────────────────────────────────────────────────────────────

@ui_only
def test_the_update_banner_is_there_only_while_an_unskipped_release_is_waiting(checks: dict[str, Any]) -> None:
    banner = checks["banner"]
    for hidden in ("none", "noBlock", "skipped", "skippedByVersion", "hostileVersion", "skippedHere"):
        value = banner[hidden]
        assert (value["html"] if isinstance(value, dict) else value) == "", hidden
    available = banner["available"]
    page = Markup(available["html"])
    assert "Claude Usage Monitor v2.1.0 is available" in "".join(page.text)
    assert [(a["data-action"], a.get("type")) for a in page.find("button")] == [
        ("update-now", "button"), ("update-notes", "button"), ("update-skip", "button")]
    assert [a for a in page.find("div") if a.get("class") == "nm-update"][0]["role"] == "status"
    assert available["found"] == {"version": "2.1.0", "url": "https://github.com/Godimas101/claude-usage-monitor/releases/tag/v2.1.0", "self": True}
    assert "Update now installs it" in "".join(page.text)
    assert "Update now opens the release page" in "".join(Markup(banner["browser"]["html"]).text)
    assert banner["newerThanSkipped"]["found"]["version"] == "2.2.0"                   # a newer release than the skipped one comes back
    assert banner["fromInfo"]["found"]["version"] == "3.0"                              # the block's info carries it too
    assert banner["foreignUrl"]["found"]["url"] == ""                                   # only a github.com link is ever opened
    assert [a["data-action"] for a in Markup(banner["foreignUrl"]["html"]).find("button")] == ["update-now", "update-skip"]


@ui_only
def test_the_update_banner_status_is_shown_only_for_the_release_it_is_about(checks: dict[str, Any]) -> None:
    assert "skipped" not in checks["banner"]["staleStatus"]
    assert 'role="status"></p>' in checks["banner"]["staleStatus"]


def test_the_update_banner_uses_the_update_routes_and_sits_first_on_every_page() -> None:
    code = strip_comments(APP_CODE)
    for route in ("/api/update/apply", "/api/update/skip", "/api/update/check"):
        assert f'"{route}"' in code, route
    page_model = function_body(APP_CODE, "pageModel")
    assert page_model.index("hazard") < page_model.index("update") < page_model.index("problem")
    assert "updateBanner()" in page_model                  # every page the page model draws has it, unless a page passes its own
    for page in ("overviewPage", "limitsPage", "costPage", "efficiencyPage", "historyPage"):
        assert "pageModel(" in function_body(APP_CODE, page), page
    # the buttons work from any page that shows the banner
    assert 'closest(".nm-update button[data-action]")' in code


@ui_only
@pytest.mark.parametrize("page", ["overview", "limits", "cost", "efficiency", "history"])
def test_the_update_banner_is_on_every_page_not_only_the_overview(checks: dict[str, Any], page: str) -> None:
    """The toast says "open the tray menu or the dashboard to update" and a click on it only brings the dashboard forward, so
    the dashboard has to offer the update on whichever page it is on."""
    shown = checks["bannerPages"][page]
    banner = Markup(shown["shown"])
    assert "Claude Usage Monitor v2.1.0 is available" in "".join(banner.text)
    assert [a["data-action"] for a in banner.find("button")] == ["update-now", "update-notes", "update-skip"]
    assert shown["none"] == "" and shown["skipped"] == ""                  # and nothing while no release waits, or after a skip


@ui_only
def test_the_about_page_keeps_its_update_banner_in_step_by_hand(checks: dict[str, Any]) -> None:
    about = checks["bannerAbout"]
    assert about["shown"]["hasSlot"] and about["none"]["hasSlot"]
    assert "Claude Usage Monitor v2.1.0 is available" in "".join(Markup(about["shown"]["html"]).text)
    assert about["none"]["html"] == ""
    assert about["shown"]["again"] and about["none"]["again"]              # an unchanged banner is not rebuilt (it would drop focus)
    assert about["shown"]["sig"] == about["shown"]["html"]
    assert 'id="about-update" style="display:contents"' in function_body(APP_CODE, "aboutPage")


@ui_only
def test_the_overview_says_so_when_the_cost_report_failed_and_nothing_stands_in(checks: dict[str, Any]) -> None:
    """With a billing day set (the month is not the cycle) or no month in the state, the cost report is the only source of the
    Overview's cost, efficiency and model-mix cards. When it failed they stayed placeholders for ever, with nothing saying why,
    while the Cost and Efficiency pages showed the failure."""
    cost = checks["overviewCost"]
    for name in ("failedBilling", "failedNoMonth", "failed501"):
        shown = cost[name]
        assert shown["states"] == ["cost:error", "efficiency:error", "models:error"], name
        assert shown["errorLines"] == 3 and shown["stillPending"] is False, name      # one line each, and no placeholder left
        assert "<b>Statistics unavailable</b>" in shown["problem"], name                 # banner.stats.unavailable_title (#98)
    assert "not available in this build" in cost["failed501"]["problem"]              # the same sentence the other pages give
    assert "HTTP 500" in cost["failedBilling"]["problem"]
    # a report that is only on its way is still a placeholder, and the monitor's own month still stands in when there is one
    assert cost["waiting"]["states"] == ["cost:pending", "efficiency:pending", "models:pending"] and cost["waiting"]["problem"] == ""
    assert cost["fallback"]["states"] == ["cost:ready", "efficiency:ready", "models:ready"] and cost["fallback"]["problem"] == ""


@ui_only
def test_the_waiting_cost_card_holds_the_monitors_own_figures_outside_english(checks: dict[str, Any]) -> None:
    """#112: with a billing day set and the cost report on its way, outside English's formats the Overview's cost card holds
    the monitor's own figures (today, the week, and the cycle when the state has one; the multiple when the price is known),
    still waiting (its figures hidden until the report lands), so it takes its final shape at once (a figure wider than
    English's six characters stacks the tiles or moves Nostromo's plan block before it shows, not when it lands). English and
    the pseudo-locale keep their zeros, as page_words_english.json records them."""
    cost = checks["waitingCost"]
    for name in ("frFR", "esES"):
        card = cost[name]
        assert card["state"] == "cost:pending", name
        assert card["tiles"] == card["own"]["tiles"] and card["hero"] == card["own"]["hero"], name
        assert card["multiple"] == card["own"]["multiple"], name
    assert cost["esES"]["tiles"][1] == "12,3 mil$"                     # Spain's format: wider than English's six
    assert cost["noCycle"]["tiles"] == cost["noCycle"]["own"]["tiles"]      # no cycle window: the big figure waits as zeros
    assert cost["noCycle"]["hero"] == cost["noCycle"]["zeros"]["hero"] and cost["noCycle"]["multiple"] == cost["noCycle"]["zeros"]["multiple"]
    assert cost["noPrice"]["hero"] == cost["noPrice"]["own"]["hero"]        # no price: the multiple waits as zeros
    assert cost["noPrice"]["multiple"] == cost["noPrice"]["zeros"]["multiple"]
    for name in ("en", "pseudo"):
        card = cost[name]
        assert card["state"] == "cost:pending", name
        assert card["tiles"] == [card["zeros"]["tile"]] * 2 and card["hero"] == card["zeros"]["hero"], name
        assert card["multiple"] == card["zeros"]["multiple"], name


@ui_only
def test_the_fast_mode_card_says_the_same_thing_before_its_report_and_after(checks: dict[str, Any]) -> None:
    """Only the tone changes with the data: the same sentence, in the same box, so the card is as tall in all three states
    (it grew from one line to a boxed note when the report landed, and the cards below it dropped by 21 to 59 px)."""
    fast = checks["fast"]
    assert [fast[k]["state"] for k in ("pending", "none", "some")] == ["pending", "ready", "ready"]

    def callout(card: dict[str, Any]) -> re.Match[str]:
        found = re.search(r'<div class="nm-callout( is-warn)?" role="note"( data-pending="")?>(.*?)</div>', card["html"], re.S)
        assert found, card["html"]
        return found

    pending, none, some = callout(fast["pending"]), callout(fast["none"]), callout(fast["some"])
    assert pending.group(3) == none.group(3) == some.group(3)                          # the very same words
    assert "billed to your usage credits" in pending.group(3)
    assert (pending.group(2), none.group(2), some.group(2)) == (' data-pending=""', None, None)      # a placeholder only before the report
    assert (pending.group(1), none.group(1), some.group(1)) == (None, None, " is-warn")              # the warning tone only with requests
    frame = [re.match(r'<section class="([^"]*)"', fast[k]["html"]).group(1) for k in ("pending", "none", "some")]
    assert ["is-warn" in classes.split() for classes in frame] == [False, False, True]               # and so is the card's own frame
    for key in ("pending", "none", "some"):
        assert '<div class="nm-stat is-wide"' in fast[key]["html"]                    # the tile has the card's width, so its sub line never wraps by itself
        assert "No fast-mode requests in this window" not in fast[key]["html"]        # that sentence changed the line count


@ui_only
def test_the_placeholder_threads_have_a_request_count_as_long_as_a_real_one(checks: dict[str, Any]) -> None:
    """"97% · 2,670 requests" wraps in a narrow tile and "0% · 0 requests" did not, so the Main and subagents card grew a line
    when its report landed. The placeholder text is never shown (it is transparent); it only sizes the tile."""
    html = checks["threadsPending"]["html"]
    sub = re.findall(r'<div class="nm-stat-s">([^<]*)</div>', html)
    assert len(sub) == 2 and all(len(text) >= len("97% · 2,670 requests") for text in sub), sub


@ui_only
def test_a_failure_line_is_one_sentence_in_natural_case(checks: dict[str, Any]) -> None:
    """The refresh line (#100) and the update buttons' lines (#97) follow #87's case rule: the catalog's whole sentences in
    natural case (Nostromo and Night City set them in capitals by CSS, Gates shows them as written; in Gates' English the status
    line is written in capitals for gates.js, as before #100, test_the_status_line_is_one_sentence_each_time). The refresh line
    keeps the monitor's reason as it came ("update apply failed"), or its HTTP status when it gave none; the update buttons'
    lines are worded by the answer's status, so a 503 that gives a reason is "HTTP 503" (test_each_answer_is_worded_by_its_status)."""
    lines = checks["failureLines"]
    assert lines["reason"] == {
        "refresh": "Refresh failed: update apply failed", "check": "Check failed: HTTP 503",
        "install": "Update failed: HTTP 503", "skip": "Could not skip: HTTP 503"}
    assert lines["status"] == {
        "refresh": "Refresh failed: HTTP 502", "check": "Check failed: HTTP 502",
        "install": "Update failed: HTTP 502", "skip": "Could not skip: HTTP 502"}                # no reason from the monitor: its status
    assert lines["lost"] == {"refresh": "Refresh failed: the dashboard lost its link", "check": "Check failed: the dashboard lost its link"}
    assert set(lines) == {"reason", "status", "lost"}
    assert checks["failureLinesNatural"] is True


@ui_only
def test_check_for_updates_does_not_say_up_to_date_when_it_could_not_look(checks: dict[str, Any]) -> None:
    said = checks["checkText"]
    assert said["notChecked"] == "Could not reach GitHub; try again later."
    assert said["upToDate"] == said["oldMonitor"] == said["noResult"] == "You are up to date."
    assert said["found"] == said["foundBefore"] == "An update is available."          # a release an earlier check found is still on offer


def test_every_failure_status_line_goes_through_fail_reason() -> None:
    """The static half of the checks above: no line is built as a prefix plus the monitor's own reason. Refresh, resume, a
    change that was not saved, the guard's setup and the supporters list say one catalog sentence each, the reason in it from
    failReason (#100: the monitor's words as they came, or HTTP and its status); the update buttons' lines go through
    updateRefusal since #97, which words the answer's status and reads its error only to tell a 500's rare "internal error"
    from the step's own failure."""
    code = strip_comments(APP_CODE)
    assert not re.search(r'": " \+ (?:FMT\.upper\()?errorText\(', code) and "failedText" not in code
    reason = strip_comments(function_body(APP_CODE, "failReason"))
    assert reason.count(".error") == 2 and 'tHtml("settings.status.reason_http", { status: res ? String(res.status) : "?" })' in reason
    for key in ("settings.status.refresh_failed", "settings.status.resume_failed", "settings.status.not_saved", "settings.field.not_saved",
                "settings.guard.setup.result.failed"):
        assert re.search(r'tHtmlLine\("' + re.escape(key) + r'", \{ reason: (?:failReason\(res\)|why) \}\)', code), key
    assert "var why = failReason(res);" in function_body(APP_CODE, "saveSettings")
    assert "reason: failReason(res)" in function_body(APP_CODE, "aboutPage")
    for prefix in ("CHECK FAILED", "UPDATE FAILED", "COULD NOT SKIP"):
        assert prefix not in code, prefix
    for name in ("checkUpdateText", "installUpdate", "skipUpdate", "updateRefusal"):
        body = strip_comments(function_body(APP_CODE, name))
        assert "failReason(" not in body and "errorText(" not in body, name
    click = function_body(APP_CODE, "settingsClick")
    check = click[click.index('action === "check-update"'):click.index('action === "install-update"')]
    assert "failReason(" not in check and "errorText(" not in check
    refusal = strip_comments(function_body(APP_CODE, "updateRefusal"))
    assert refusal.count(".error") == 1 and 'res.data.error === "internal error"' in refusal


# ── The update lines (#97) ────────────────────────────────────────────────────────

# Every line under the update buttons (Settings' and the banner's), as app.js said it before #97 and as the Gates theme
# showed it, with the catalog key that holds it since: tests/fixtures/update_lines_english.json, made in step b1 of #97
# from the code before the move.
UPDATE_LINES: list[dict[str, Any]] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "update_lines_english.json").read_text(encoding="utf-8"))["lines"]


def test_the_update_lines_record_is_whole() -> None:
    """Each answer of each update button once: the check's three results, the install's three modes, the skip, the two
    waits, the offered line, and for each button every refusal the monitor gives (500, its rare internal error, 501, 401,
    another status, a lost link). The lines were in capitals, the offered one in natural case."""
    said = [line["said"] for line in UPDATE_LINES]
    reasons = ("error", "internal", "unavailable", "token", "http", "lost")
    assert sorted(said) == sorted(["check:checking", "check:found", "check:up_to_date", "check:unreached", "install:installing",
                                   "install:browser", "install:installer", "install:not_started", "skip:skipping", "offered",
                                   *(f"{op}:{reason}" for op in ("check", "install", "skip") for reason in reasons)])
    assert len({line["key"] for line in UPDATE_LINES}) == len(UPDATE_LINES)
    for line in UPDATE_LINES:
        name = line["said"]
        assert line["today"] == (line["gates"] if name == "offered" else line["today"].upper()), name
        assert line["gates"] and line["gates"].upper() == line["today"].upper(), name


@ui_only
def test_the_update_lines_render_todays_english(checks: dict[str, Any]) -> None:
    """#87's case rule for the update lines (#97): each update button's answer, through the page's real click paths, is its
    catalog key's sentence in natural case, which is what the Gates theme showed before the move (and shows, as written:
    test_gates_js_changes_no_word_and_no_title), and in English's capitals, which nostromo and night_city set by CSS
    (test_the_update_texts_take_their_capitals_from_css_in_every_look), it is the line they showed."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    said = checks["updateSaid"]
    assert set(said) == {line["said"] for line in UPDATE_LINES}
    for line in UPDATE_LINES:
        name = line["said"]
        text = english[line["key"]]
        for placeholder, value in line["values"].items():
            text = text.replace("{" + placeholder + "}", value)
        assert said[name] == {"text": line["gates"], "lang": "en"}, name
        assert text == line["gates"], name
        assert casing.upper(text, "en") == line["today"].upper() and (name == "offered" or casing.upper(text, "en") == line["today"]), name


@ui_only
def test_each_answer_is_worded_by_its_status(checks: dict[str, Any]) -> None:
    """The failure lines word the HTTP status of the monitor's answer (#97; an answer with a code is worded by it, #102): on the update routes
    501 is a step this monitor does not have, 500 a step that failed, or its rare "internal error" (that exact error only), 401
    the dashboard's token; any other status is named by its number, and no answer at all is a lost link."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    for op, words in checks["updateRefusals"].items():
        key = f"settings.update.failed.{op}."
        en = {reason: {"text": english[key + reason], "lang": "en"} for reason in ("error", "internal", "unavailable", "token", "lost")}
        assert words["failed"] == words["bare500"] == words["internalOtherwise"] == en["error"], op
        assert words["internal"] == en["internal"] and words["unavailable"] == en["unavailable"], op
        assert words["token"] == en["token"] and words["lost"] == en["lost"], op
        assert words["forbidden"] == {"text": english[key + "http"].replace("{status}", "403"), "lang": "en"}, op
        assert words["teapot"] == {"text": english[key + "http"].replace("{status}", "418"), "lang": "en"}, op


@ui_only
def test_an_update_failure_never_shows_the_servers_words(checks: dict[str, Any]) -> None:
    """The monitor's `error` is English, and the page never puts it on an update line: through each button's click, every
    status the server can answer with carries an error of its own words here, and no line shows them."""
    shown = checks["updateServerWords"]
    assert len(shown) == 18 and checks["updateServerWordsSeen"] == []
    assert shown["install:403"] == "Update failed: HTTP 403" and shown["skip:500"] == "Could not skip: update skip failed"


@ui_only
def test_english_on_a_french_page_is_marked(checks: dict[str, Any]) -> None:
    """On another language's page an update line its catalog lacks is English's, and the element that shows it carries
    lang="en" (the line under Settings' buttons, set by syncUpdate; the banner's line, in its markup), so it is cased by
    English's rules; a line the catalog has is not marked. The buttons' and the banner's words go through tHtml's lang="en"
    span, the toggle row's too, and the product's name through tName (translate="no")."""
    french = checks["updateFrench97"]
    assert french["offered"] == {"text": "Version 2.4.0 is available.", "lang": "en"}
    assert french["found"] == {"text": "Une mise à jour est disponible.", "lang": None}
    assert french["failed"] == {"text": "Check failed: update check failed", "lang": "en"}
    installed = french["installed"]
    assert installed["said"] == {"text": "Opened the release page in your browser.", "lang": "en"}
    assert installed["line"] == {"text": "Opened the release page in your browser.", "lang": "en"}
    banner = installed["banner"]
    assert '<p class="nm-status" role="status" lang="en">Opened the release page in your browser.</p>' in banner
    assert '<b><span lang="en"><span translate="no">Claude Usage Monitor</span> v2.4.0 is available</span></b>' in banner
    for words in ("Update now", "Release notes", "Skip this version", "Update now installs it and restarts the monitor."):
        assert f'<span lang="en">{words}</span>' in banner, words
    assert 'aria-label="Update available"' in banner
    assert '<p class="nm-status" role="status"></p>' in french["bannerEmpty"]
    settings = french["settings"]
    for words in ("Check for updates", "Look for a newer release once in a while.", "Check for updates now", "Install update",
                  "Skip this version"):
        assert f'<span lang="en">{words}</span>' in settings, words


# What each look does to the update texts' case (text-transform): Nostromo sets them all in capitals, Night City (Blackwall
# and Edgerun) all but the banner's sentence and the toggle row's help, Gates none.
UPDATE_CASE = {
    "nostromo": {"settings.line": "uppercase", "settings.check": "uppercase", "settings.install": "uppercase",
                 "settings.skip": "uppercase", "settings.rowLabel": "uppercase", "settings.rowHelp": "none",
                 "settings.chip": "uppercase", "settings.story": "none", "settings.runLine": "uppercase",
                 "banner.title": "uppercase", "banner.sentence": "uppercase", "banner.now": "uppercase",
                 "banner.notes": "uppercase", "banner.skip": "uppercase", "banner.line": "uppercase",
                 "banner.chip": "uppercase", "banner.story": "none", "banner.runLine": "uppercase"},
}
UPDATE_CASE["night_city"] = UPDATE_CASE["edgerun"] = {**UPDATE_CASE["nostromo"], "banner.sentence": "none"}
UPDATE_CASE["gates-dark"] = UPDATE_CASE["gates-light"] = {name: "none" for name in UPDATE_CASE["nostromo"]}


@ui_only
def test_the_update_texts_take_their_capitals_from_css_in_every_look(checks: dict[str, Any]) -> None:
    """#97 (critic 11 of its plan): the case of each update text as the cascade of its look's stylesheets gives it, on the
    page's own markup (webui_checks.js's updateCase reads every rule that sets text-transform and matches the element or an
    ancestor, by importance, specificity and order), not one rule read alone, so a more specific rule that undid the capitals
    (".nm-update .nm-status { text-transform: none }") fails here. Each update line is stored in natural case, and where
    the look sets capitals, English's capitals of it are the line before #97; Gates shows it as stored. The page's own
    structural styles set no case. A running update's block (#58) takes its case from the same cascade in the banner's slot
    (#114) as in Settings' System card: its chips, its sizes and its status line, each as on Settings."""
    assert "text-transform" not in strip_comments(APP_CODE) and "text-transform" not in strip_comments(CHARTS)
    found = checks["updateCase"]
    assert set(found) == set(UPDATE_CASE)
    for look, wanted in UPDATE_CASE.items():
        assert {name: (shown or {}).get("value") for name, shown in found[look].items()} == wanted, look
        for part in ("chip", "story", "runLine"):
            banner, settings = found[look][f"banner.{part}"], found[look][f"settings.{part}"]
            assert (banner["value"], banner["text"]) == (settings["value"], settings["text"]), (look, part)
    for look in ("nostromo", "night_city", "edgerun"):
        assert found[look]["settings.line"]["value"] == found[look]["banner.line"]["value"] == "uppercase"
    lines = {line["gates"]: line["today"] for line in UPDATE_LINES}
    for line, today in lines.items():
        assert casing.upper(line, "en") == today.upper()


# ── A running update on Settings (#58) ────────────────────────────────────────────

# The status line of each failure code (update_check.REASONS), as en.json words it.
UPDATE_FAILURE_TEXTS = {
    "timeout": "The download stopped: nothing arrived for 60 seconds.",
    "network": "The download stopped: the connection to GitHub failed.",
    "http": "The download stopped: GitHub answered HTTP 404.",
    "redirect": "The download stopped: it was redirected to an address that is not HTTPS, which the monitor does not follow.",
    "too_large": "The download stopped: the installer is larger than 512 MB.",
    "cut_short": "The download stopped before the whole installer arrived.",
    "digest": "The download did not match the release's SHA-256 and was deleted; the release page was opened in your browser.",
    "rejected": "The installer link is not this project's release download; the release page was opened in your browser.",
    "helper": "The installer could not be started.",
    "local": "The update stopped: a file it needs could not be written or moved on this PC.",
    "error": "The update could not be installed.",
}
UPDATE_LOST = "The dashboard lost its link to the monitor during the update."
UPDATE_GONE = "The monitor is closing to install the update. Open the dashboard again from the tray icon once it is back."
UPDATE_STALLED = "The download has stalled; it carries on if data starts to arrive again."
STEP_TONE = {"done": "ok", "now": "acc", "next": "neutral", "stalled": "warn", "failed": "alert"}
STEP_CLASSES = {"done": "is-ok", "now": "", "next": "", "stalled": "solid is-warn", "failed": "solid is-crit"}
NOTHING = {"view": None, "html": ""}


def update_run(checks: dict[str, Any]) -> dict[str, Any]:
    return checks["updateProgress"]


def test_the_update_reasons_agree_with_the_updater() -> None:
    """The page words every code and every phase the updater's record can hold (update_check.REASONS, ACTIVE_PHASES), and
    builds each failure's words when it draws them: the table holds functions, not texts taken at load time."""
    import update_check

    table = APP[APP.index("  var UPDATE_FAILED = {"):]
    table = table[:table.index("\n  };")]
    assert re.findall(r"^    (\w+): ", table, re.M) == list(update_check.REASONS)
    assert re.findall(r"^    (\w+): function \(", table, re.M) == list(update_check.REASONS)
    steps = re.search(r"var UPDATE_STEP_OF = \{([^}]*)\};", APP).group(1)
    assert re.findall(r"(\w+): \d", steps) == list(update_check.ACTIVE_PHASES)
    assert set(update_check.PHASES) == {*update_check.ACTIVE_PHASES, "idle", "failed"}
    assert f'var UPDATE_STATUS_PATH = "{server.UPDATE_STATUS_PATH}";' in APP
    assert 'api("GET", UPDATE_STATUS_PATH)' in function_body(APP_CODE, "askUpdateStatus")


def test_the_update_asks_and_the_check_hold_are_one_number_each() -> None:
    """The cadence of #58's plan, and owner question 1's hold on the Check step: 0, so the Check chip shows done as soon as
    the record has passed it (the SHA-256 is worked out as the file arrives)."""
    for line in ("var UPDATE_POLL_MS = 500;", "var UPDATE_IDLE_POLL_MS = 3000;", "var UPDATE_LOST_AFTER = 3;",
                 "var UPDATE_CLICK_GRACE_MS = 3000;", "var UPDATE_CHECK_HOLD_MS = 0;"):
        assert APP_CODE.count(line) == 1, line
    assert "UPDATE_CHECK_HOLD_MS" in function_body(APP_CODE, "progressView")


@ui_only
def test_the_update_shows_its_bytes_and_a_bar_that_fills(checks: dict[str, Any]) -> None:
    """4404020 of 22020096 bytes is 4.2 of 21.0 MB (1 MB = 1,048,576 bytes, one decimal), six of the 32 cells lit and the next
    one partly, and 20 for a screen reader. The done is floored and the total rounded: 4466934 bytes (4.26 MB) reads 4.2, and
    22015000 of the same total reads 20.9, where rounding both would read 21.0 before the end."""
    b = update_run(checks)["bytes"]
    fifth = b["fifth"]
    assert fifth["size"] == fifth["text"] == "4.2 of 21.0 MB"
    assert (fifth["lit"], fifth["part"], fifth["partFill"], fifth["now"], fifth["pending"]) == (6, 1, "40.0", 20, False)
    for attribute in ('role="progressbar"', 'aria-label="Update download"', 'aria-valuemin="0"', 'aria-valuemax="100"',
                      'aria-valuenow="20"', 'aria-valuetext="4.2 of 21.0 MB"'):
        assert attribute in fifth["html"], attribute
    assert "data-pending" not in fifth["html"]
    assert b["nearlyRoundsUp"]["size"] == "20.9 of 21.0 MB" and b["nearlyRoundsUp"]["now"] == 99
    assert b["midTenth"]["size"] == "4.2 of 21.0 MB"                       # 4.26 MB: floored, never rounded up
    assert b["whole"]["size"] == "21.0 of 21.0 MB" and (b["whole"]["lit"], b["whole"]["now"]) == (32, 100)
    assert b["nothingYet"]["size"] == "0.0 of 21.0 MB" and b["nothingYet"]["lit"] == 0 and not b["nothingYet"]["pending"]


@ui_only
def test_the_done_never_reads_the_totals_figure_before_the_end(checks: dict[str, Any]) -> None:
    """A total of 22,060,000 bytes rounds to 21.0 and a done of 22,030,000 floors to 21.0 as well: the done is written a tenth
    lower until the last byte, and as the total at the end."""
    b = update_run(checks)["bytes"]
    assert b["sameTenth"]["size"] == "20.9 of 21.0 MB"
    assert b["sameTenthEnd"]["size"] == "21.0 of 21.0 MB"
    assert b["sizes"] == [{"done": "4.2", "total": "21.0"}, {"done": "20.9", "total": "21.0"}, {"done": "20.9", "total": "21.0"},
                          {"done": "0.0", "total": "1.0"}, {"done": "0.9", "total": "1.0"}, {"done": "0.0", "total": "100.0"}]


@ui_only
def test_an_unknown_size_is_a_pending_bar(checks: dict[str, Any]) -> None:
    """No Content-Length: the bar carries data-pending, so each theme draws its own placeholder bar, with no figure for a
    screen reader and no cell lit; the sizes line counts what has arrived. Before the first byte it says it is connecting."""
    u = update_run(checks)["unknown"]
    so_far = u["soFar"]
    assert so_far["pending"] and so_far["now"] is None and so_far["lit"] == 0
    assert 'data-pending=""' in so_far["html"] and "aria-valuenow" not in so_far["html"]
    assert so_far["size"] == so_far["text"] == "4.2 MB so far"
    assert so_far["line"] == "Downloading version 2.4.0; the server did not say how large it is."
    assert u["connecting"]["size"] == "Connecting to GitHub…" and u["connecting"]["pending"]
    assert u["connecting"]["line"] == "Downloading version 2.4.0."
    assert u["stalledUnknown"]["pending"] and u["stalledUnknown"]["tone"] == "is-warn"


@ui_only
def test_the_steps_follow_the_phase(checks: dict[str, Any]) -> None:
    """Download, Check and Restart: the steps before the current one done, the current one under way (or stalled, or
    failed), the rest still to come, each with the guard card's tone for it. The words are natural case: Nostromo and Night
    City set the chips in capitals in their CSS."""
    run = update_run(checks)
    expected = {"connecting": ["now", "next", "next"], "downloading": ["now", "next", "next"],
                "stalled": ["stalled", "next", "next"], "checking": ["done", "now", "next"],
                "starting": ["done", "done", "now"], "restarting": ["done", "done", "now"]}
    failed = {"downloading": ["failed", "next", "next"], "checking": ["done", "failed", "next"],
              "starting": ["done", "done", "failed"], "restarting": ["done", "done", "failed"], "none": ["failed", "next", "next"]}
    for views, wanted in ((run["steps"], expected), (run["failedIn"], failed)):
        for name, stands in wanted.items():
            view = views[name]
            assert view["steps"] == stands, name
            assert view["tones"] == [STEP_TONE[s] for s in stands], name
            assert view["classes"] == [STEP_CLASSES[s] for s in stands], name
    assert re.findall(r'data-step="\w+">([^<]+)<', run["steps"]["checking"]["html"]) == ["Download", "Check", "Restart"]


@ui_only
def test_a_stall_and_each_failure_say_so(checks: dict[str, Any]) -> None:
    """A stall: the warn look and its own line, the run still going. A failure: the crit look, the line in the error tone,
    the bar drawn hot where it stopped, and Install update free again. Every code the updater can record has words of its
    own; an unknown code, or an HTTP failure with no status, reads as the plain failure."""
    import update_check

    run = update_run(checks)
    stall = run["stall"]
    assert (stall["tone"], stall["err"], stall["busy"], stall["hot"]) == ("is-warn", False, True, False)
    assert stall["line"] == UPDATE_STALLED and stall["size"] == "7.3 of 21.0 MB" and stall["lit"] == 11
    failures = run["failures"]
    assert set(UPDATE_FAILURE_TEXTS) == set(update_check.REASONS)
    for code, text in UPDATE_FAILURE_TEXTS.items():
        view = failures[code]
        assert unescape(view["line"]) == text, code
        assert (view["kind"], view["tone"], view["err"], view["hot"], view["busy"]) == ("failed", "is-crit", True, True, False), code
        assert 'class="nm-status is-err"' in view["html"] and 'class="nm-cells hot"' in view["html"], code
    assert unescape(failures["unknownCode"]["line"]) == unescape(failures["httpWithoutStatus"]["line"]) == UPDATE_FAILURE_TEXTS["error"]
    assert failures["tooLargeAnnounced"]["size"] == "0.0 of 600.0 MB" and failures["tooLargeAnnounced"]["lit"] == 0
    assert failures["rejectedNoVersion"]["size"] == ""
    assert unescape(failures["rejectedNoVersion"]["line"]) == UPDATE_FAILURE_TEXTS["rejected"]


@ui_only
def test_the_failure_words_are_the_catalogs_when_they_are_drawn(checks: dict[str, Any]) -> None:
    """A text changed in the catalog after the page loaded shows at the next draw: nothing holds a copy taken at load."""
    assert update_run(checks)["drawnAtDrawTime"] == "Changed after the page loaded."


@ui_only
def test_the_sizes_are_written_in_the_locale(checks: dict[str, Any]) -> None:
    """A French page (fr-FR) whose catalog has no update text yet: the figures in French numbers inside English's words,
    which are marked lang="en" (so a theme's capitals follow English's rules)."""
    fr = checks["updateFrench"]
    assert fr["size"] == '<span lang="en">4,2 of 21,0 MB</span>'
    assert fr["text"] == "4,2 of 21,0 MB"
    assert fr["soFar"] == '<span lang="en">4,2 MB so far</span>'
    assert fr["step"].count('<span lang="en">') == 3
    assert fr["timeout"] == '<span lang="en">The download stopped: nothing arrived for 60 seconds.</span>'
    assert fr["tooLarge"] == '<span lang="en">The download stopped: the installer is larger than 512 MB.</span>'


@ui_only
def test_only_the_release_on_offer_shows_its_run(checks: dict[str, Any]) -> None:
    """A run, or a failure, of another version, no release on offer, no run, or a monitor with no status route: nothing,
    and the line under the buttons as it is today. A failure whose link named no version is the offer's."""
    offer = update_run(checks)["offer"]
    assert offer == {name: NOTHING for name in ("otherVersion", "otherVersionFailed", "nothingOnOffer", "idle", "none")}
    assert update_run(checks)["failures"]["rejectedNoVersion"]["kind"] == "failed"


@ui_only
def test_a_page_opened_mid_update_shows_it_at_the_first_ask(checks: dict[str, Any]) -> None:
    """Settings opened while a run goes (a tray click, another window): the first ask, made as the page is built, shows it,
    the line under the buttons gives way to it and Install update is busy."""
    opened = update_run(checks)["flow"]["opened"]
    assert opened["calls"] == ["GET /api/update/status"]
    assert opened["shown"] and opened["cls"] == "nm-uprog" and opened["steps"] == ["now", "next", "next"]
    assert opened["size"] == "4.2 of 21.0 MB" and opened["said"] == "Downloading version 2.4.0."
    assert opened["lineHidden"] and opened["line"] == "" and opened["busy"] == "true" and opened["quick"] == 1


@ui_only
def test_the_status_is_asked_only_while_it_matters(checks: dict[str, Any]) -> None:
    """Every half second while a run shows; every 3 s from the page's tick while Settings is open, or (#114) another page's
    update banner shows, with a release on offer; none while the window is hidden, on a page with neither (here another page
    whose release was skipped, so it has no banner) or with nothing on offer; none after a 404 or a 501 (an older monitor,
    the dev server without its demo); and a page change stops the quick asks. Settings to About with a run (#114): the quick
    ask is called off, the banner draws the run it knows as it opens, before any answer, and asks at once."""
    flow = update_run(checks)["flow"]
    asks = {name: len(flow[name]["calls"]) for name in flow if "calls" in flow[name]}
    assert asks["again"] == 2 and flow["again"]["quick"] == 1
    assert asks["idle"] == 3 and flow["idle"]["quick"] == 0
    assert not flow["idle"]["shown"] and flow["idle"]["line"] == "Version 2.4.0 is available." and not flow["idle"]["lineHidden"]
    assert flow["idle"]["busy"] is None                                   # no run: today's line, Install free
    assert asks["tickEarly"] == 3 and asks["tickDue"] == 4
    assert asks["hidden"] == asks["otherPage"] == asks["noOffer"] == 4
    assert asks["notFound"] == 5                                          # the 404 is asked once, then nothing more
    assert flow["notAvailable"]["calls"] == ["GET /api/update/status"] and flow["notAvailable"]["none"] is True
    assert flow["pageChange"] == {"quickBefore": 1, "calledOff": True, "timer": 0, "calls": ["GET /api/update/status"]}
    moved = flow["toBanner"]
    assert moved["quickBefore"] == 1 and moved["calledOff"] and moved["calls"] == ["GET /api/update/status"] and moved["askedAt"] > 0
    assert moved["banner"] and moved["shown"] and moved["steps"] == ["now", "next", "next"] and moved["size"] == "4.2 of 21.0 MB"
    assert moved["lineHidden"] and moved["busy"] == "true" and moved["draws"] == 1
    assert "S.progress.askedAt = 0;" in function_body(APP_CODE, "stopUpdateAsks")
    first = function_body(APP_CODE, "syncBannerRun")
    assert re.search(r"syncUpdateProgress\(main\);\s*if \(!S\.progress\.askedAt && !S\.progress\.flight && updateAsksWanted\(\)\) "
                     r"\{\s*askUpdateStatus\(\);", first)
    render = function_body(APP_CODE, "renderPage")
    assert re.search(r"var report = paint\(main, model, S\.repaint\);\s*S\.repaint = false;\s*syncBannerRun\(main\);", render)
    assert re.search(r"syncAboutBanner\(main\);\s*syncBannerRun\(main\);", function_body(APP_CODE, "aboutPage"))


@ui_only
def test_an_older_failure_does_not_show_after_a_click(checks: dict[str, Any]) -> None:
    """For 3 s after Install update started a run, a record with no run in it yet (none, idle, or a failure older than the
    click) shows the run's start; a failure younger than the click is the new run's; a running record is shown as it is,
    however old (a run the tray started, which the click's request joined)."""
    after = update_run(checks)["afterClick"]
    for name in ("nothingYet", "idle", "olderFailure"):
        view = after[name]
        assert (view["kind"], view["size"], view["pending"], view["busy"]) == ("start", "Connecting to GitHub…", True, True), name
        assert view["steps"] == ["now", "next", "next"] and view["line"] == "Downloading version 2.4.0.", name
    assert after["newFailure"]["kind"] == "failed"
    assert after["olderRun"]["kind"] == "run" and after["olderRun"]["size"] == "4.2 of 21.0 MB"
    assert after["graceOver"] == NOTHING
    click = update_run(checks)["click"]
    assert click["started"]["calls"] == ["POST /api/update/apply", "GET /api/update/status"]
    assert click["started"]["size"] == "Connecting to GitHub…" and click["started"]["busy"] == "true"
    assert click["started"]["lineHidden"] and click["started"]["quick"] == 1
    assert click["running"]["size"] == "4.2 of 21.0 MB"


@ui_only
def test_a_lost_link_and_a_restart_read_differently(checks: dict[str, Any]) -> None:
    """Three asks with no answer: while the update downloads or is checked, the dashboard lost its link (the crit look, the
    step it was on failed, asked again every 3 s); once the monitor has begun to close for the installer, it is closing (no
    version claimed: if the installer cannot run, the old version starts again) and nothing more is asked. Never with no run:
    a monitor that quits keeps today's line (the header says the link is lost)."""
    lost = update_run(checks)["lost"]
    down = lost["downloading"]
    assert (down["kind"], unescape(down["line"]), down["tone"], down["err"]) == ("lost", UPDATE_LOST, "is-crit", True)
    assert down["steps"] == ["failed", "next", "next"] and down["size"] == "4.2 of 21.0 MB" and down["hot"]
    assert lost["checking"]["kind"] == "lost" and lost["checking"]["steps"] == ["done", "failed", "next"]
    for name in ("restarting", "starting"):
        view = lost[name]
        assert (view["kind"], unescape(view["line"]), view["tone"], view["err"]) == ("gone", UPDATE_GONE, "", False), name
        assert view["steps"] == ["done", "done", "now"] and view["busy"] and view["lit"] == 32, name
    assert lost["twoMisses"]["kind"] == "run"
    assert lost["noRun"] == NOTHING
    assert lost["afterClickNoAnswer"]["kind"] == "lost" and lost["afterClickNoAnswer"]["size"] == ""
    paths = update_run(checks)["linkLost"]
    down, gone, idle = paths["downloading"], paths["restarting"], paths["idle"]
    assert [s["said"] for s in down["seen"]] == ["Downloading version 2.4.0."] * 2 + [UPDATE_LOST]
    assert down["seen"][2]["cls"] == "nm-uprog is-crit" and down["seen"][2]["busy"] is None and down["seen"][2]["quick"] == 0
    assert len(down["after"]["calls"]) == len(down["seen"][2]["calls"]) + 1          # still asked, every 3 s
    assert gone["seen"][2]["said"] == UPDATE_GONE and gone["seen"][2]["busy"] == "true"
    assert gone["after"]["calls"] == gone["seen"][2]["calls"]                        # nothing asked once it has gone
    assert not any(s["shown"] for s in idle["seen"]) and not idle["after"]["shown"]
    assert idle["after"]["line"] == "Version 2.4.0 is available."


@ui_only
def test_a_failure_lasts_until_the_next_click_on_an_update_button(checks: dict[str, Any]) -> None:
    """Owner question 4 on #58: a failure stays while its release is on offer, until a click on Check for updates now,
    Install update or Skip this version gives the line under the buttons a new answer, which then shows; or until a new run
    starts. An answer given while a run goes stays under the run's block."""
    run = update_run(checks)
    assert run["lasts"]["sameAnswer"]["kind"] == "failed"
    assert run["lasts"]["newAnswer"] == run["lasts"]["neverShown"] == NOTHING
    click = run["click"]
    old = click["oldFailure"]
    assert old["shown"] and old["cls"] == "nm-uprog is-crit" and old["lineHidden"] and old["busy"] is None
    assert unescape(old["said"]) == UPDATE_FAILURE_TEXTS["network"]
    checked = click["checked"]
    assert not checked["shown"] and checked["line"] == "An update is available." and not checked["lineHidden"]
    failed = click["failed"]
    assert failed["shown"] and failed["cls"] == "nm-uprog is-crit" and unescape(failed["said"]) == UPDATE_FAILURE_TEXTS["cut_short"]
    assert failed["line"] == "An update is available." and not failed["lineHidden"] and failed["busy"] is None
    assert not click["skipped"]["shown"] and click["skipped"]["line"] == "This version will be skipped."
    assert click["trayRun"]["shown"] and click["trayRun"]["steps"] == ["now", "next", "next"]
    assert click["trayFailed"]["shown"] and click["trayFailed"]["steps"] == ["done", "done", "failed"]
    assert unescape(click["trayFailed"]["said"]) == UPDATE_FAILURE_TEXTS["helper"] and click["trayFailed"]["lineHidden"]


@ui_only
def test_a_failure_a_click_ended_stays_ended_and_a_later_runs_failure_shows(checks: dict[str, Any]) -> None:
    """Question 4: the next answer of the run whose failure a click ended does not bring it back (its age_s has grown with
    the clock: the same run); a run that began later, which the tray started and which failed before an ask saw it going,
    shows its failure, over the line under the buttons as a first failure does, and a click ends that one in turn."""
    again = update_run(checks)["again"]
    assert again["shown"]["shown"] and unescape(again["shown"]["said"]) == UPDATE_FAILURE_TEXTS["network"]
    for name in ("checked", "sameRun", "laterRunEnded"):
        view = again[name]
        assert not view["shown"] and view["line"] == "An update is available." and not view["lineHidden"], name
    later = again["laterRun"]
    assert later["shown"] and later["cls"] == "nm-uprog is-crit" and later["lineHidden"]
    assert unescape(later["said"]) == UPDATE_FAILURE_TEXTS["http"].replace("{status}", "404")
    assert len(again["laterRunEnded"]["calls"]) == 6                  # each step above was asked, none was skipped


@ui_only
def test_a_failure_with_no_version_belongs_to_the_release_it_was_shown_under(checks: dict[str, Any]) -> None:
    """A link that was not this project's leaves a failure with no version: it is the release's that was on offer when it
    showed, so a newer release found later (the six-hourly check, no click) is not drawn under it; its line shows instead."""
    no_version = update_run(checks)["noVersion"]
    assert no_version["underItsOffer"]["kind"] == "failed" and no_version["underANewerOne"] == NOTHING
    assert no_version["named"]["kind"] == "failed"                    # a failure that names its version needs no such mark
    newer = update_run(checks)["newerOffer"]
    assert newer["shown"]["shown"] and unescape(newer["shown"]["said"]) == UPDATE_FAILURE_TEXTS["rejected"]
    assert not newer["after"]["shown"] and newer["after"]["line"] == "Version 2.5.0 is available." and not newer["after"]["lineHidden"]


@ui_only
def test_the_patches_keep_the_bar_and_the_line_in_step(checks: dict[str, Any]) -> None:
    """The block is drawn once at the start of a run and patched after: the bar's figure for a screen reader comes with the
    size, the pending mark goes (the theme's placeholder would stay over a filling bar), the bar turns hot and the line takes
    the error tone at a failure, and a new run clears both."""
    patched = update_run(checks)["patched"]
    assert patched["draws"] == 1
    assert patched["connecting"] == {"now": None, "text": "Connecting to GitHub…", "pending": True, "cells": "nm-cells", "line": "nm-status"}
    assert patched["sized"] == {"now": "20", "text": "4.2 of 21.0 MB", "pending": False, "cells": "nm-cells", "line": "nm-status"}
    assert patched["failed"] == {"now": "20", "text": "4.2 of 21.0 MB", "pending": False, "cells": "nm-cells hot", "line": "nm-status is-err"}
    assert patched["newRun"] == {"now": "4", "text": "1.0 of 21.0 MB", "pending": False, "cells": "nm-cells", "line": "nm-status"}


@ui_only
def test_the_link_back_shows_the_run_again_and_misses_count_only_in_a_row(checks: dict[str, Any]) -> None:
    """After three asks with no answer the run reads as lost; the first answer after shows it again, asked every half second.
    Asks that went unanswered one at a time, each followed by an answer, never add up to a lost link."""
    back = update_run(checks)["linkBack"]
    assert unescape(back["lost"]["said"]) == UPDATE_LOST
    for name in ("back", "spread"):
        view = back[name]
        assert view["shown"] and view["cls"] == "nm-uprog" and view["said"] == "Downloading version 2.4.0.", name
        assert view["steps"] == ["now", "next", "next"] and view["quick"] == 1 and view["busy"] == "true", name
    assert back["back"]["size"] == "5.1 of 21.0 MB"


@ui_only
def test_install_update_over_a_failure_keeps_the_block_while_the_click_is_answered(checks: dict[str, Any]) -> None:
    """Install update again over a failure that shows: the block becomes the new run's start at once and stays while the
    monitor answers (the card neither drops to the one line nor grows back), Install busy and its Installing… line hidden.
    Started: the start until the record has the run, and a failure of the new run shows at its first answer, even a second
    after the last one began. Any other answer shows in the block's place; an answer that never comes leaves the line once
    the click's grace is over."""
    rerun = update_run(checks)["rerun"]
    for name, case in rerun.items():
        assert case["shown"]["shown"] and unescape(case["shown"]["said"]) == UPDATE_FAILURE_TEXTS["network"], name
        asking = case["asking"]
        assert asking["calls"] == ["POST /api/update/apply"], name
        assert asking["shown"] and asking["steps"] == ["now", "next", "next"] and asking["size"] == "Connecting to GitHub…", name
        assert asking["said"] == "Downloading version 2.4.0." and asking["lineHidden"] and asking["busy"] == "true", name
    again = rerun["failedAgain"]["answered"]
    assert again["calls"] == ["POST /api/update/apply", "GET /api/update/status"]
    assert again["shown"] and unescape(again["said"]) == UPDATE_FAILURE_TEXTS["cut_short"] and again["lineHidden"]
    started = rerun["started"]["answered"]
    assert started["shown"] and started["size"] == "Connecting to GitHub…" and started["lineHidden"] and started["busy"] == "true"
    for name, line in (("browser", "Opened the release page in your browser."), ("linkLost", "Update failed: the dashboard lost its link")):
        answered = rerun[name]["answered"]
        assert not answered["shown"] and answered["line"] == line and not answered["lineHidden"] and answered["busy"] is None, name
    assert rerun["hung"]["answered"]["shown"] and rerun["hung"]["answered"]["lineHidden"]
    after = rerun["hung"]["afterGrace"]
    assert not after["shown"] and after["line"] == "Installing…" and not after["lineHidden"] and after["busy"] is None


@ui_only
def test_a_second_click_on_install_sends_nothing_while_a_run_goes(checks: dict[str, Any]) -> None:
    """Install update is aria-disabled while a run goes (it keeps the keyboard focus) and settingsClick sends nothing for it;
    the other buttons still work, and their answers show under the run."""
    click = update_run(checks)["click"]
    assert click["secondClick"]["calls"] == [] and click["secondClick"]["busy"] == "true"
    during = click["checkDuringRun"]
    assert during["calls"] == ["POST /api/update/check"]
    assert during["shown"] and during["line"] == "An update is available." and not during["lineHidden"]
    assert re.search(r'action === "install-update"\) \{\s*if \(!updateRunBusy\(\)\) \{[^\n]*\n\s*installUpdateFromSettings\(\);',
                     function_body(APP_CODE, "settingsClick"))
    assert "\n    installUpdate();\n" in function_body(APP_CODE, "installUpdateFromSettings")


@ui_only
def test_the_hold_on_the_check_step_is_off_and_works_when_set(checks: dict[str, Any]) -> None:
    """Owner question 1: no hold today. Set (here to 1 s, through progressView's own argument), the Check chip stays the current
    step for that long after the record passed it, and no longer."""
    hold = update_run(checks)["hold"]
    assert hold["constant"] == 0
    assert hold["byDefault"]["steps"] == ["done", "done", "now"]           # the Check chip shows done at once
    assert hold["holding"]["steps"] == ["done", "now", "next"]             # a hold of 1 s, 0.3 s after the check passed
    assert unescape(hold["holding"]["line"]) == "Checking the download against the release's SHA-256."
    assert hold["heldLongEnough"]["steps"] == ["done", "done", "now"]


@ui_only
def test_the_bar_is_redrawn_when_part_of_a_cell_fills(checks: dict[str, Any]) -> None:
    """The block is drawn once and then patched part by part: the same answer touches nothing, a block that moves only the
    part of a cell redraws the cells (a 32nd of 21 MB can take many seconds on a slow line), a new step redraws the chips."""
    patches = update_run(checks)["patches"]
    assert patches["first"] == patches["same"] == {"box": 1, "steps": 0, "cells": 0, "size": 0, "line": 0}
    assert patches["partMoved"] == {"box": 1, "steps": 0, "cells": 1, "size": 0, "line": 0}
    assert patches["cellsHtml"].count('class="on"') == 6 and "--f:53.9%" in patches["cellsHtml"]
    assert patches["nextStep"] == {"box": 1, "steps": 1, "cells": 2, "size": 1, "line": 1}
    assert patches["hiddenAfter"] and patches["emptyAfter"]


@ui_only
def test_the_banner_and_the_update_line_are_untouched_by_a_run(checks: dict[str, Any]) -> None:
    """The banner's markup and the line under Settings' buttons say what they said before #58, run or no run: #114 draws the
    run into the banner's slot after each paint (its markup never holds the run, so a part is rebuilt only when its words
    change)."""
    untouched = update_run(checks)["untouched"]
    assert untouched["busy"] is True
    assert untouched["with"] == untouched["without"]
    assert "Downloading and checking the update" in untouched["with"]["banner"]


@ui_only
def test_the_block_holds_no_figure_night_city_glitches(checks: dict[str, Any]) -> None:
    """Night City glitches .nm-big, .nm-stat-v and .nm-cmp-n whenever their text changes, which would be twice a second
    here; the block is the guard card's parts only, and the page sets no motion mark of its own."""
    run = update_run(checks)
    views = [run["stall"]]
    for group in ("bytes", "unknown", "steps", "failedIn", "failures", "afterClick", "lost", "hold", "lasts"):
        views += [view for view in run[group].values() if isinstance(view, dict) and "html" in view]
    markup = [view["html"] for view in views if view["html"]]
    assert len(markup) > 40
    allowed = {"nm-verdict", "nm-chip", "nm-chip is-ok", "nm-chip solid is-warn", "nm-chip solid is-crit", "nm-cells",
               "nm-cells hot", "nm-story", "nm-status", "nm-status is-err", "on", "part"}
    for html in markup:
        assert not re.search(r"nm-big|nm-stat-v|nm-cmp-n|data-fx", html), html[:200]
        assert set(re.findall(r'class="([^"]+)"', html)) <= allowed, html[:200]


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_draws_the_update_block_with_what_it_has(theme_id: str) -> None:
    """Each sheet lays the block out and lets its chips wrap (a long word in another language fits a narrow window), tells
    the three steps apart (Gates by the chips' own tones, which gates.js reads from data-tone), dims the next step as it dims
    a disabled control (at that control's opacity; in Night City with a button's ink on a button's frame, dimmed once), keeps
    the sizes line a line high when it is empty (a failure before the first byte would shrink the block), and colours a
    stalled and a failed bar its own way. No rule of the block moves anything."""
    css = THEME_CSS[theme_id]
    assert re.search(r"\.nm-uprog \{ display: flex; flex-direction: column;", css)
    assert re.search(r"\.nm-uprog \.nm-verdict \{ flex-wrap: wrap;", css)
    rules = re.findall(r"([^{}\n]*\.nm-uprog[^{}]*)\{([^}]*)\}", css)
    assert rules and not any(re.search(r"\b(?:animation|transition)\b", body) for _, body in rules)
    disabled = re.search(r'\.nm-btn\[aria-disabled="true"\][^{]*\{[^}]*opacity: (\.\d+);', css).group(1)
    upcoming = re.search(r'\.nm-uprog \.nm-chip\[data-step="next"\] \{([^}]*)\}', css).group(1)
    assert f"opacity: {disabled};" in upcoming                          # as a disabled control is
    assert ".nm-uprog .nm-story:empty { min-height: 1lh; }" in css
    if theme_id == "gates":
        assert ".nm-uprog.is-warn { --g-fill: var(--warn); }" in css and ".nm-uprog.is-crit { --g-fill: var(--alert); }" in css
        assert re.search(r'\.nm-chip\[data-g-tone="acc"\] \{[^}]*color: var\(--text\)', css)
        assert re.search(r'\.nm-chip\[data-g-tone="neutral"\] \{[^}]*color: var\(--text-dim\)', css)
        assert "color: var(--text);" in upcoming                         # a button's text, at a disabled button's opacity
    else:
        assert re.search(r'\.nm-uprog \.nm-chip\[data-step="done"\] \{[^}]+\}', css)
    if theme_id == "night_city":                                         # a button as a disabled one is drawn: dimmed once
        assert upcoming.strip() == "--oc: var(--nc-line-a); color: var(--nc-ink-2); opacity: .45;"
        assert re.search(r"\n\.nm-btn, [^{]*\{[^}]*color: var\(--nc-ink-2\);\s*--oc: var\(--nc-line-a\);", css)
    if theme_id == "nostromo":
        assert ".nm-cells.hot i.on { background: var(--hot); }" in css and ".nm-cells.hot i.part {" in css
        assert '.nm-err::before { content: "! ";' in css and '.nm-uprog .nm-chip.is-crit::before { content: "! "; }' in css
    if theme_id == "night_city":
        for tone in ("is-warn", "is-crit"):
            assert f".nm-uprog.{tone} .nm-cells i.on" in css and f".nm-uprog.{tone} .nm-cells i.part" in css


# ── A running update in the update banner (#114): the slot, the clicks, the asks, the sheets ──────────────────

UPDATE_SLOT = '<div class="nm-uprog" id="update-banner-progress" aria-live="off" hidden></div>'
INSTALLER_LINE = "Downloading and checking the update; if it checks out, the monitor closes and restarts by itself."


@ui_only
def test_the_banner_holds_an_empty_hidden_slot_after_its_line(checks: dict[str, Any]) -> None:
    """#114: the banner ends with the run's slot, after its line, so every reader of the banner's line finds it first: always
    empty and hidden in the markup (the run is drawn into it after each paint, never by rebuilding the banner), with
    aria-live off (the banner is a status region: only the block's own status line speaks). On every page that has the
    banner, About's too."""
    banner = checks["banner"]
    for name in ("available", "browser", "newerThanSkipped", "fromInfo", "foreignUrl"):
        html = banner[name]["html"]
        assert html.endswith('</p>' + UPDATE_SLOT + "</div>") and html.count("nm-uprog") == 1, name
    for page, shown in checks["bannerPages"].items():
        assert shown["shown"].endswith("</p>" + UPDATE_SLOT + "</div>"), page
    assert checks["bannerAbout"]["shown"]["html"].endswith("</p>" + UPDATE_SLOT + "</div>")


@ui_only
def test_update_now_shows_the_run_in_the_banner(checks: dict[str, Any]) -> None:
    """#114, on the page's own path (About keeps its banner by hand, so renderPage, aboutPage and syncBannerRun run): the banner
    asks as it opens; Update now posts the click and, once the monitor started the update, the banner shows its start
    (Connecting to GitHub…), then the bytes, then each step through to Restart, asked every half second. Its line (the
    installer's, which says what the block now shows) is hidden while it is the run's own, and Update now is aria-disabled.
    Each answer that changes the banner's words draws it again with an empty slot, which the run fills in the same task."""
    banner = update_run(checks)["banner"]
    opened = banner["opened"]
    assert opened["banner"] and opened["calls"] == ["GET /api/update/status"]
    assert not opened["shown"] and not opened["lineHidden"] and opened["busy"] is None and opened["quick"] == 0
    started = banner["started"]
    assert started["calls"] == ["POST /api/update/apply", "GET /api/update/status"] and started["rebuilt"] == 3
    assert started["shown"] and started["cls"] == "nm-uprog" and started["steps"] == ["now", "next", "next"]
    assert started["size"] == "Connecting to GitHub…" and started["said"] == "Downloading version 2.4.0."
    assert started["line"] == INSTALLER_LINE and started["lineHidden"] and started["busy"] == "true" and started["quick"] == 1
    assert started["slot"] == UPDATE_SLOT and started["draws"] == 1
    running = banner["running"]
    assert running["size"] == "4.2 of 21.0 MB" and running["steps"] == ["now", "next", "next"] and running["quick"] == 1
    assert running["lineHidden"] and running["busy"] == "true" and running["draws"] == 1           # patched, not drawn again
    assert banner["checking"]["steps"] == ["done", "now", "next"]
    assert unescape(banner["checking"]["said"]) == "Checking the download against the release's SHA-256."
    assert banner["restarting"]["steps"] == ["done", "done", "now"] and banner["restarting"]["busy"] == "true"
    assert banner["restarting"]["rebuilt"] == 3                    # no answer of the run changed the banner's words


@ui_only
def test_a_second_update_now_sends_nothing_while_a_run_goes(checks: dict[str, Any]) -> None:
    """#114: Update now is Install update's twin: while a run goes a click sends nothing (it stays aria-disabled); Skip this
    version still works, and its banner goes at once."""
    banner = update_run(checks)["banner"]
    assert banner["secondClick"]["calls"] == [] and banner["secondClick"]["busy"] == "true"
    assert banner["skipped"]["calls"] == ["POST /api/update/skip"] and not banner["skipped"]["banner"]
    assert re.search(r'action === "update-now"\) \{\s*if \(!updateRunBusy\(\)\) \{\s*installUpdateFromSettings\(\);',
                     function_body(APP_CODE, "updateAction"))


@ui_only
def test_update_now_over_a_failure_keeps_the_block_in_the_banner(checks: dict[str, Any]) -> None:
    """#114, as Install update does on Settings: over a failure that shows (the crit block, the line hidden, Update now free),
    Update now makes the block the new run's start at once, in the banner drawn again for the click, and keeps it while the
    monitor answers; an answer that opened the release page ends it and the line says so; an answer that never comes leaves
    the line once the click's grace is over."""
    rerun = update_run(checks)["bannerRerun"]
    for name in ("browser", "hung"):
        shown, asking = rerun[name]["shown"], rerun[name]["asking"]
        assert shown["shown"] and shown["cls"] == "nm-uprog is-crit" and shown["lineHidden"] and shown["busy"] is None, name
        assert unescape(shown["said"]) == UPDATE_FAILURE_TEXTS["network"], name
        assert asking["calls"] == ["POST /api/update/apply"] and asking["rebuilt"] == shown["rebuilt"] + 1, name
        assert asking["shown"] and asking["cls"] == "nm-uprog" and asking["steps"] == ["now", "next", "next"], name
        assert asking["size"] == "Connecting to GitHub…" and asking["lineHidden"] and asking["busy"] == "true", name
    answered = rerun["browser"]["answered"]
    assert not answered["shown"] and answered["line"] == "Opened the release page in your browser." and not answered["lineHidden"]
    assert answered["busy"] is None
    assert rerun["hung"]["answered"]["shown"] and rerun["hung"]["answered"]["lineHidden"]
    after = rerun["hung"]["afterGrace"]
    assert not after["shown"] and after["line"] == "Installing…" and not after["lineHidden"] and after["busy"] is None


@ui_only
def test_the_banner_reads_lost_and_gone(checks: dict[str, Any]) -> None:
    """#114: three asks with no answer read in the banner as on Settings: while the update downloads, the dashboard lost its
    link (the crit block, Update now free again, still asked every 3 s); once the monitor has begun to close for the
    installer, it is closing, Update now stays busy and nothing more is asked."""
    lost = update_run(checks)["bannerLost"]
    down, gone = lost["downloading"], lost["restarting"]
    assert [s["said"] for s in down["seen"]] == ["Downloading version 2.4.0."] * 2 + [UPDATE_LOST]
    assert down["seen"][2]["cls"] == "nm-uprog is-crit" and down["seen"][2]["busy"] is None and down["seen"][2]["quick"] == 0
    assert down["seen"][2]["lineHidden"] and len(down["after"]["calls"]) == len(down["seen"][2]["calls"]) + 1
    assert gone["seen"][2]["said"] == UPDATE_GONE and gone["seen"][2]["busy"] == "true"
    assert gone["after"]["calls"] == gone["seen"][2]["calls"]


@ui_only
def test_the_banner_asks_only_while_it_shows(checks: dict[str, Any]) -> None:
    """#114's owner question 1 (the default): every page asks as Settings does while its banner shows, so the banner shows a
    run it did not start (the tray menu's, or a failure on record): Overview, Limits, Cost & value, Efficiency, History and
    About, and Settings once its form is drawn. None while the release is skipped (here, or in the monitor's settings: no
    banner), the window is hidden, nothing is on offer or the release has no check info (no run can start), and only once
    after a 404 or a 501."""
    asks = update_run(checks)["bannerAsks"]
    for page in ("overview", "limits", "cost", "efficiency", "history", "about", "settings"):
        assert asks[page] == {"open": True, "wanted": True, "calls": ["GET /api/update/status"]}, page
    for name, open_ in (("settingsNotDrawn", False), ("skippedHere", False), ("skippedInSettings", False), ("hidden", True),
                        ("nothingOnOffer", False), ("noInfo", True)):
        assert asks[name] == {"open": open_, "wanted": False, "calls": []}, name
    for name in ("notFound", "notAvailable"):
        assert asks[name] == {"calls": ["GET /api/update/status"], "none": True}, name
    assert "pendingUpdate() !== null" in function_body(APP_CODE, "updateHostOpen")
    assert "updateHostOpen()" in function_body(APP_CODE, "updateAsksWanted")


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_places_the_run_in_the_banner(theme_id: str) -> None:
    """#114: each sheet puts the block on a row of its own under the banner's line (the whole width of a flex row; gates: the
    grid's full row, a little apart from the line) and reaches the banner's own line as its child, so the block's status
    line (a .nm-status too) is drawn as on Settings. No rule that names the block moves anything."""
    css = strip_comments(THEME_CSS[theme_id])
    placement = (".nm-update > .nm-uprog { grid-column: 1 / -1; margin-top: 4px; }" if theme_id == "gates" else
                 ".nm-update > .nm-uprog { flex: 1 0 100%; margin-top: 0; }")
    assert css.count(placement) == 1
    assert css.count(".nm-update > .nm-status {") == 1 and css.count(".nm-update > .nm-status:empty { display: none; }") == 1
    assert not re.search(r"\.nm-update \.nm-status", css)
    for header, body in re.findall(r"([^{}\n]*\.nm-update[^{}]*)\{([^}]*)\}", css):
        if "nm-uprog" in header:
            assert not re.search(r"\b(?:animation|transition)\b", body), header


def test_the_banners_run_has_settings_words_and_their_notes_say_so() -> None:
    """#114: the banner's run is worded by Settings' keys (settings.update.progress.*: the same words in the same room; no key of
    the banner's own), and the note of each says it shows in the update banner too, for whoever translates it."""
    notes = {key: note for key, note in ENGLISH_CATALOG.items() if key.startswith("_note.settings.update.progress.")}
    assert len(notes) == 26
    for key, note in notes.items():
        assert note.startswith("Settings, System card, and the update banner on the other pages"), key
    assert not [key for key in ENGLISH_CATALOG if key.startswith(("banner.update.progress", "_note.banner.update.progress"))]


# ── The theme picker ──────────────────────────────────────────────────────────────

# Starbase's four looks as its theme file names them (#69): a name each, which is its id in natural case, and no modes
STARBASE_THEME = themes.get_theme("starbase")
STARBASE_IDS = [v.id for v in STARBASE_THEME.variants]
STARBASE_NAMES = [v.name for v in STARBASE_THEME.variants]
# Overseer's five colours as its theme file names them (#82): a name each (Hot Rod's is not its id: hotrod), and no modes
OVERSEER_THEME = themes.get_theme("overseer")
OVERSEER_IDS = [v.id for v in OVERSEER_THEME.variants]
OVERSEER_NAMES = [v.name for v in OVERSEER_THEME.variants]


@ui_only
def test_the_theme_picker_shows_one_swatch_per_accent(checks: dict[str, Any]) -> None:
    swatches = checks["swatches"]
    for key in ("gatesDark", "gatesLight", "gatesOther"):
        assert len(swatches[key]) == 7 == len(set(swatches[key])), key               # Gates has seven accents, not fourteen swatches
    assert len(swatches["nostromo"]) == 6 and len(swatches["nightCity"]) == 4
    assert swatches["gatesDark"] != swatches["gatesLight"]                           # the mode of the page picks the colours shown
    # Starbase (#69) and Overseer (#82), from their theme files: one swatch per variant, in its own accent, chosen or not
    assert swatches["starbase"] == swatches["starbaseChosen"] == [v.colors["accent"] for v in STARBASE_THEME.variants]
    assert swatches["overseer"] == swatches["overseerChosen"] == [v.colors["accent"] for v in OVERSEER_THEME.variants]
    assert len(swatches["overseer"]) == 5 == len(set(swatches["overseer"]))


NOSTROMO_PHOSPHORS = ["amber", "green", "white", "red", "blue", "purple"]
NOSTROMO_NAMES = ["RAY TUBE", "TERMINAL", "STATIC", "ALERT", "CRYO", "PLASMA"]


@ui_only
def test_the_colour_buttons_say_each_colours_name(checks: dict[str, Any]) -> None:
    labels = checks["accentLabels"]
    assert labels["nostromo"] == NOSTROMO_NAMES
    assert labels["nightCity"] == ["BLACKWALL", "RELIC", "EDGERUN", "MOX"]                   # its names are its ids
    assert labels["gates"] == ["SYSTEM", "BLUE", "TEAL", "PURPLE", "ROSE", "ORANGE", "GREEN"]  # a dark and a light variant each
    assert labels["starbase"] == [name.upper() for name in STARBASE_NAMES] == ["FEDERATION", "EMPIRE", "REPUBLIC", "DOMINION"]
    assert labels["overseer"] == [name.upper() for name in OVERSEER_NAMES] == ["BOY", "PIP", "ROCKET", "HOT ROD", "TESLA"]
    assert labels["retired"] == "CYAN" and labels["noTheme"] == "AMBER"


@ui_only
def test_the_sidebar_names_nostromos_phosphors_and_keeps_the_short_labels_elsewhere(checks: dict[str, Any]) -> None:
    sidebar = checks["sidebar"]
    nostromo = Markup(sidebar["nostromo"]["html"])
    buttons = nostromo.find("button")
    assert sidebar["nostromo"]["label"] == "Phosphor"                                 # #98: Nostromo sets it in capitals
    assert nostromo.text == NOSTROMO_NAMES
    assert [b["data-accent"] for b in buttons] == NOSTROMO_PHOSPHORS == [b["title"] for b in buttons]   # the tooltip says the colour
    assert [b["aria-pressed"] for b in buttons] == ["false", "false", "false", "false", "true", "false"]
    assert sidebar["nightCity"]["label"] == "Accent" and Markup(sidebar["nightCity"]["html"]).text == ["BLA", "REL", "EDG", "MOX"]
    assert Markup(sidebar["gates"]["html"]).text == ["Sys", "Blu", "Tea", "Pur", "Ros", "Org", "Grn"]   # #101: as stored
    # Starbase's looks are names, cut to three letters as Night City's are; the tooltip is the look's id
    starbase = Markup(sidebar["starbase"]["html"]).find("button")
    assert sidebar["starbase"]["label"] == "Accent" and Markup(sidebar["starbase"]["html"]).text == ["FED", "EMP", "REP", "DOM"]
    assert [b["data-accent"] for b in starbase] == STARBASE_IDS == [b["title"] for b in starbase]
    assert [b["aria-pressed"] for b in starbase] == ["false", "false", "true", "false"]
    # #82: Overseer's five keys say its colours' names in full, under ACCENT (its sheet prints it beside the knob); a tooltip
    # would only say the colour's id, so none does ("hotrod" on HOT ROD)
    overseer = Markup(sidebar["overseer"]["html"]).find("button")
    assert sidebar["overseer"]["label"] == "Accent" and Markup(sidebar["overseer"]["html"]).text == ["BOY", "PIP", "ROCKET", "HOT ROD", "TESLA"]
    assert [b["data-accent"] for b in overseer] == OVERSEER_IDS and all("title" not in b for b in overseer)
    assert [b["aria-pressed"] for b in overseer] == ["false", "false", "false", "true", "false"]
    # a page with no theme yet, and a theme the table does not know: ACCENT, its colours' codes and tooltips, as before
    assert sidebar["noTheme"] == {"label": "Accent", "html": ""}
    unknown = Markup(sidebar["unknown"]["html"]).find("button")
    assert sidebar["unknown"]["label"] == "Accent" and Markup(sidebar["unknown"]["html"]).text == ["AMB"] and unknown[0]["title"] == "amber"
    assert all("lang" not in b for key in sidebar for b in Markup(sidebar[key]["html"]).find("button"))     # English: as before


@ui_only
def test_the_sidebar_colour_buttons_mark_englishs_words_on_another_languages_page(checks: dict[str, Any]) -> None:
    """#98's review (critic 8's words): on a French page a colour button whose tooltip, or in Gates whose three letters, are
    English's carries lang="en" on the button; one whose words are all French carries none. Nostromo's names are its own
    (English names, cased by English's rule), so its tooltip alone decides; Night City's ids are names, with no language."""
    french = checks["sidebarFrench"]
    nostromo = Markup(french["nostromo"]["html"]).find("button")
    assert [(b["data-accent"], b["title"], b.get("lang")) for b in nostromo] == [
        ("amber", "amber", "en"), ("green", "green", "en"), ("white", "white", "en"), ("red", "red", "en"), ("blue", "bleu", None),
        ("purple", "purple", "en")]
    gates = Markup(french["gates"]["html"])
    assert gates.text == ["Sys", "BLE", "Tea", "Pur", "Ros", "Org", "Grn"]     # #101: as stored (the test catalog's BLE too)
    assert [(b["title"], b.get("lang")) for b in gates.find("button")] == [
        ("system", "en"), ("bleu", None), ("sarcelle", "en"), ("purple", "en"), ("rose", "en"), ("orange", "en"), ("green", "en")]
    for theme in ("nightCity", "starbase", "overseer"):           # names and their cuts, with no language of their own
        assert all(b.get("lang") is None for b in Markup(french[theme]["html"]).find("button")), theme


@ui_only
def test_the_settings_colour_buttons_use_the_names_and_keep_the_colour_as_a_tooltip(checks: dict[str, Any]) -> None:
    picker = checks["settingsAccents"]
    nostromo = Markup(picker["nostromo"]["accents"])
    assert nostromo.text == NOSTROMO_NAMES
    assert [b["title"] for b in nostromo.find("button")] == NOSTROMO_PHOSPHORS
    assert [b["data-accent"] for b in nostromo.find("button") if "solid" in (b["class"] or "")] == ["blue"]
    assert picker["nostromo"]["meta"] == "nostromo · CRYO"              # the names as given (#100): the capitals are the look's
    for key, words in (("nightCity", ["Blackwall", "Relic", "Edgerun", "Mox"]),
                       ("gates", ["System", "Blue", "Teal", "Purple", "Rose", "Orange", "Green"]),
                       ("starbase", STARBASE_NAMES), ("overseer", OVERSEER_NAMES)):
        page = Markup(picker[key]["accents"])
        assert page.text == words, key
        # the name is the colour: no tooltip; nor on Overseer's Hot Rod, whose tooltip would only say hotrod (#82: COLOUR_SWITCHES)
        assert all("title" not in b for b in page.find("button")), key
    assert [b["data-accent"] for b in Markup(picker["starbase"]["accents"]).find("button") if "solid" in (b["class"] or "")] == ["republic"]
    overseer = Markup(picker["overseer"]["accents"]).find("button")
    assert [b["data-accent"] for b in overseer] == OVERSEER_IDS
    assert [(b["data-accent"], b["aria-pressed"]) for b in overseer if "solid" in (b["class"] or "")] == [("hotrod", "true")]


@ui_only
def test_saving_a_colour_names_it_and_sends_its_id(checks: dict[str, Any]) -> None:
    saves = checks["colourSaves"]
    assert saves["nostromo"] == {"saving": "Saving CRYO…", "saved": "Saved CRYO",
                                 "posts": ['/api/settings {"theme_variant":"blue"}']}
    assert saves["gates"] == {"saving": "Saving teal…", "saved": "Saved teal",                 # Gates' accent by its word, in lower case
                              "posts": ['/api/settings {"theme_variant":"teal"}']}
    assert saves["sidebar"] == {"saving": "Saving PLASMA…", "saved": "Saved PLASMA",
                                "posts": ['/api/settings {"theme_variant":"purple"}']}
    assert saves["starbase"] == {"saving": "Saving Dominion…", "saved": "Saved Dominion",          # Starbase's look by its name
                                 "posts": ['/api/settings {"theme_variant":"dominion"}']}
    # Overseer's colour by its name, on Settings and from a key in its footer (#82), and its id sent
    assert saves["overseer"] == {"saving": "Saving Hot Rod…", "saved": "Saved Hot Rod", "posts": ['/api/settings {"theme_variant":"hotrod"}']}
    assert saves["overseerKey"] == {"saving": "Saving Tesla…", "saved": "Saved Tesla", "posts": ['/api/settings {"theme_variant":"tesla"}']}


# The colour switch of each theme (#82): an entry of app.js's COLOUR_SWITCHES, the switch's word, what its buttons say and
# whether they carry a tooltip, read by the sidebar's switch (renderVariants: Overseer's five keys too) and by Settings
COLOUR_SWITCH_ENTRY = re.compile(r'^    (\w+): \{ label: function \(\) \{ return tLine\("(nav\.colour\.label\.\w+)"\); \}, '
                                 r'names: (true|false), tip: (true|false) \},?$', re.M)


def test_each_themes_colour_switch_is_its_entry_in_one_table() -> None:
    """#82: a theme's colour switch is its entry in COLOUR_SWITCHES, one for every shipped theme (read from the theme files, so
    a new theme fails here until its switch is decided), in the picker's order; never a branch on a theme's id. renderVariants
    and syncThemePicker read it through colourSwitch and name no theme. The table's words are catalog keys in every language.
    Today: Nostromo says PHOSPHOR and its names; Overseer ACCENT, its names in full and no tooltip (it would only say the id); the
    others ACCENT and codes. A theme the table does not know (ANY_SWITCH) is as the others."""
    block = re.search(r"\n  var COLOUR_SWITCHES = \{\n(.*?)\n  \};\n", APP_CODE, re.S).group(1)
    entries = {theme: (key, names == "true", tip == "true") for theme, key, names, tip in COLOUR_SWITCH_ENTRY.findall(block)}
    assert len(entries) == len(block.splitlines())                       # every line is an entry the pattern reads
    assert list(entries) == list(added_themes.SHIPPED)
    accent, phosphor = "nav.colour.label.accent", "nav.colour.label.phosphor"
    assert entries == {"nostromo": (phosphor, True, True), "night_city": (accent, False, True), "gates": (accent, False, True),
                       "starbase": (accent, False, True), "overseer": (accent, True, False)}
    assert re.search(r'\n  var ANY_SWITCH = \{ label: function \(\) \{ return tLine\("nav\.colour\.label\.accent"\); \}, names: false, '
                     r'tip: true \};\n', APP_CODE)
    for language in i18n.LANGUAGES:
        catalog = json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8"))
        assert all(isinstance(catalog.get(key), str) and catalog[key] for key, _, _ in entries.values()), language
    # no branch on a theme: its id compared or named in either quote (#82's review, TS-4: a single-quoted one was not seen), nor
    # a look's own test (gatesLook() and the like, a branch by another name)
    ids = "|".join(added_themes.SHIPPED)
    looks = "|".join(sorted(set(re.findall(r"\bfunction (\w+Look)\(", APP_CODE))))
    assert {"gatesLook", "starbaseLook", "overseerLook"} <= set(looks.split("|"))
    for name in ("renderVariants", "syncThemePicker"):
        body = function_body(APP_CODE, name)
        assert 'var sw = colourSwitch(theme ? theme.id : "");' in body, name
        assert not re.search(rf'\.id\s*[!=]==?\s*["\']|["\'](?:{ids})["\']|\b(?:{looks})\(', body), name


@ui_only
def test_the_colour_switch_table_words_each_themes_switch(checks: dict[str, Any]) -> None:
    """#82: colourSwitch as the page asks it: each shipped theme's entry, and ANY_SWITCH for a theme the table does not know
    and for a page with no theme yet: ACCENT, codes and tooltips, as Night City, Gates and Starbase have them (before #82 every
    theme had them but Nostromo, and Overseer, whose keys said its names in full since #80)."""
    got = checks["colourSwitches"]
    assert checks["colourSwitchIds"] == list(added_themes.SHIPPED)
    assert got["nostromo"] == {"label": "Phosphor", "names": True, "tip": True}
    assert got["overseer"] == {"label": "Accent", "names": True, "tip": False}
    for theme in ("night_city", "gates", "starbase", "made-up", ""):
        assert got[theme] == {"label": "Accent", "names": False, "tip": True}, theme


# The window sizes Overseer's sheet lays out apart: each breakpoint's width at a full height, and the short windows
OV_WINDOWS = ((1200, 760), (1100, 760), (1000, 760), (800, 760), (720, 760), (1200, 600), (720, 480))
OV_WEIGHTS = {"normal": 400, "bold": 700}


def ov_px(value: str) -> float:
    """A length the sheet writes in px (or 0) as a number."""
    return 0.0 if value == "0" else float(re.fullmatch(r"(-?[\d.]+)px", value).group(1))


def ov_sides(sheet: css_cascade.Sheet, path: list[css_cascade.Node]) -> tuple[float, float]:
    """The left and right padding that may win on an element: the widest of its padding shorthand's and of any longhand's
    (the cascade gives each as written, not which of them wins)."""
    said = [ov_px(v) for v in (sheet.value(path, "padding") or "0").split()]
    lefts, rights = [said[{1: 0, 2: 1, 3: 1, 4: 3}[len(said)]]], [said[{1: 0, 2: 1, 3: 1, 4: 1}[len(said)]]]
    for side, props in ((lefts, ("padding-left", "padding-inline-start")), (rights, ("padding-right", "padding-inline-end"))):
        side += [ov_px(v) for v in (sheet.value(path, p) for p in props) if v]
    inline = (sheet.value(path, "padding-inline") or "").split()
    if inline:
        lefts.append(ov_px(inline[0]))
        rights.append(ov_px(inline[-1]))
    return max(lefts), max(rights)


def ov_key_type(sheet: css_cascade.Sheet, path: list[css_cascade.Node]) -> dict[str, Any]:
    """What may win on a key's word: its font's sizes, weights and families (the font shorthand's and any longhand's: the
    cascade gives each as written, so all are held), its tracking in px, its case and its wrapping."""
    font = sheet.value(path, "font")
    m = re.fullmatch(r"((?:\S+ )*?)([\d.]+)px(?:/\S+)? (.+)", font)
    assert m, font
    weights = [int(OV_WEIGHTS.get(w, w)) for w in m.group(1).split() if w in OV_WEIGHTS or w.isdigit()] or [400]   # none: normal
    weights += [int(OV_WEIGHTS.get(w, w)) for w in [sheet.value(path, "font-weight")] if w]
    sizes = [float(m.group(2))] + [ov_px(v) for v in [sheet.value(path, "font-size")] if v]
    families = [m.group(3)] + [v for v in [sheet.value(path, "font-family")] if v]
    tracking = sheet.value(path, "letter-spacing") or "0"
    em = re.fullmatch(r"([\d.]+)em", tracking)
    return {"size": max(sizes), "weight": max(weights), "families": families,
            "tracking": float(em.group(1)) * max(sizes) if em else ov_px(tracking),
            "case": sheet.value(path, "text-transform"), "wrap": sheet.value(path, "white-space")}


# What can take room across a row, by kind (#82's recheck, recheck-1): a margin, border or padding at either side in any form
# (the shorthand, -left and -right, -inline, -inline-start and -inline-end; a border's -width, and its -style, which alone
# draws a 3 px border), a width or inline-size or a floor or cap on it, and a flex basis or shrink
OV_ACROSS = {"margin": r"margin(?:-(?:left|right|inline(?:-start|-end)?))?",
             "border": r"border(?:-(?:left|right|inline(?:-start|-end)?))?(?:-width|-style)?",
             "padding": r"padding(?:-(?:left|right|inline(?:-start|-end)?))?",
             "width": r"(?:min-|max-)?(?:width|inline-size)", "flex": r"flex(?:-basis|-shrink)?"}


def ov_across(sheet: css_cascade.Sheet, path: list[css_cascade.Node], *kinds: str) -> list[str]:
    """The properties of those kinds (every kind when none is named) that win on an element, by name: what it says that can
    take room across its row."""
    pattern = "|".join(OV_ACROSS[kind] for kind in kinds or OV_ACROSS)
    return sorted(prop for prop in sheet.declared(path, len(path) - 1) if re.fullmatch(pattern, prop))


def test_overseers_keys_hold_its_colours_names_in_full() -> None:
    """#82 (the guide's 4.8; Appendix B, item 39): Overseer's switch says its colours' names in full (COLOUR_SWITCHES), on keys
    of a fixed size. What wins on each key is asked of the sheet through the cascade (tests/css_cascade.py), at every breakpoint
    and in the short windows, each key chosen and not, so no rule at any size can narrow a key, pad it, enlarge or embolden its
    word or widen its tracking unseen (#82's review, TS-3): 92 px, 8 px a side, so a word has 76 px, in 11 px capitals of the
    print's face (--ov-txt, the theme's body face) with .08em of tracking, at most 600, the chosen key's weight and its widest.
    Each name, measured in that face at that weight, leaves at least 8 px of its room: a longer name fails here before it
    spills off its key. And the five keys, with their gaps, fit the row .nm-phos leaves them (480 px of 480 today), so none is
    squeezed. That room is .nm-phos' width less its padding, and nothing else may take from it (#82's recheck, recheck-1): a
    margin on a key, a margin, border, padding or width on the row, or a border or cap on .nm-phos each squeezed every key below
    its 92 px face in Chromium, and a flex .nm-phos set its word beside the keys and pushed them out of the window, all unseen
    here. (In the browser HOT ROD, the widest, measured 48.7 px chosen, at every width from 1200 to 720 px, in English, French,
    Spanish, Turkish and the pseudo-locale: the names are names, the same in every language.)"""
    from PIL import ImageFont

    assert OVERSEER_THEME.fonts["body"]["family"] == "IBM Plex Sans Condensed"
    face = ImageFont.truetype(str(WEBUI / "fonts" / "ibmplexsanscondensed" / "IBMPlexSansCondensed-SemiBold.ttf"), 11)
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variants[0])
    taken: dict[str, float] = {}
    for (width, height), lang in [(size, "en") for size in OV_WINDOWS] + [(OV_WINDOWS[0], "fr"), (OV_WINDOWS[-1], "fr")]:
        sheet = ov_sheet(width, height, lang, tokens)
        widths = []
        for k, name in enumerate(OVERSEER_NAMES, 1):
            for chosen in (None, k):
                path, keys = ov_keys(chosen)
                at, where = path + [keys[k - 1]], (width, height, lang, name, chosen)
                key, (left, right) = ov_px(sheet.value(at, "width")), ov_sides(sheet, at)
                assert ov_across(sheet, at, "margin", "width", "flex") == ["width"], where   # no margin, floor, cap or flex
                assert sheet.value(at, "box-sizing") == "border-box", where
                kind = ov_key_type(sheet, at)
                assert (key, left, right, kind["size"]) == (92, 8, 8, 11), (where, key, left, right, kind)
                assert kind["weight"] <= 600 and kind["case"] == "uppercase" and kind["wrap"] == "nowrap", (where, kind)
                assert all(re.match(r'"?IBM Plex Sans Condensed"?(,|$)', family) for family in kind["families"]), (where, kind)
                word = face.getlength(casing.upper(name, "en")) + kind["tracking"] * len(name)
                taken[name] = max(taken.get(name, 0), word)
                assert word <= key - left - right - 8, (where, round(word, 1), key - left - right)
            widths.append(key)
        path, _keys = ov_keys(4)
        phos, sw = path[:-1], path
        # the room is .nm-phos' width less its padding and nothing else (recheck-1): no border or cap on .nm-phos, its word
        # above the keys (a block), and no margin, border, padding, width or flex of the row's own (.nm-sw) taking from it
        assert sheet.value(phos, "display") in (None, "block") and sheet.value(sw, "display") == "flex", (width, height)
        assert sheet.value(sw, "flex-wrap") in (None, "nowrap") and sheet.value(phos, "box-sizing") == "border-box"
        assert ov_across(sheet, phos, "border", "width") == ["width"], (width, height)
        assert ov_across(sheet, sw) == [], (width, height)
        gap = max((ov_px(v.split()[-1]) for v in (sheet.value(sw, p) for p in ("gap", "column-gap")) if v), default=0.0)
        room = ov_px(sheet.value(phos, "width")) - sum(ov_sides(sheet, phos))
        assert sum(widths) + 4 * gap <= room, (width, height, sum(widths) + 4 * gap, room)
    assert max(taken, key=taken.get) == "Hot Rod" and taken["Hot Rod"] <= 68, taken


# ── Gates: the live accent ────────────────────────────────────────────────────────

def test_gates_fixed_accents_fill_usage_and_the_glow_follows_the_live_accent() -> None:
    css = THEME_CSS["gates"]
    # the literal defaults stay (tests/test_themes.py reads them); a variant on the page makes the fill the accent unless the
    # server sent a fill of its own, which it does for the system accent
    assert re.search(r"--accent-fill: #60cdff; --accent-soft: #60cdff24; --accent-tint: #60cdff14;", css)
    assert ":root[data-variant] { --accent-fill: var(--accent); }" in css
    assert "--g-wash: color-mix(in srgb, var(--accent) 8%, transparent);" in css
    screen = re.search(r"\.nm-screen \{[^}]*\}", css, re.S).group(0)
    assert "var(--g-wash)" in screen and "--accent-tint" not in screen and "--accent-fill" not in screen
    assert re.search(r"\.nm-theme\[aria-pressed=\"true\"\] \{[^}]*var\(--g-wash\)", css)
    assert re.search(r"\.nm-variants \.nm-btn\[aria-pressed=\"true\"\] \{[^}]*var\(--g-soft\)", css)


def test_the_gates_loading_screen_corner_glow_is_the_live_accent_like_the_rest_of_its_chrome() -> None:
    """The boot's top-left wash read --accent-tint, which comes from the fill colour. A system accent too near a status colour
    (a red Windows accent) keeps its glyph, centre glow and the dashboard's own wash but gets Gates' default blue as its fill, so
    the loading screen showed a blue corner under a red glyph, then the corner turned red as the dashboard faded in."""
    boot = re.search(r'html\[data-theme="gates"\] \.g-boot \{[^}]*\}', read("themes/gates.motion.css"), re.S).group(0)
    assert "var(--g-wash)" in boot
    assert "--accent-tint" not in boot and "--accent-fill" not in boot


# ── Switched-off settings and the time fields ─────────────────────────────────────

@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_a_switched_off_group_dims_its_controls_and_never_its_words(theme_id: str) -> None:
    css = strip_comments(THEME_CSS[theme_id])
    assert not re.search(r"\.nm-set\.is-off[^{]*\{[^}]*opacity", css), theme_id        # the rows kept 55 %: too faint to read
    assert re.search(r"\.nm-input:disabled[^{]*\{[^}]*opacity", css), theme_id           # the controls dim themselves
    assert re.search(r"\.nm-toggle input:disabled[^{]*\{[^}]*opacity", css), theme_id


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_the_quiet_hours_fields_are_as_wide_as_the_time_the_locale_writes_in_them(theme_id: str) -> None:
    """A fixed 112 px (Nostromo) cut the AM / PM off in a 12-hour locale; the field now takes the width its content needs."""
    rule = re.search(r"\.nm-input\.is-time \{([^}]*)\}", strip_comments(THEME_CSS[theme_id])).group(1)
    assert "width: auto" in rule, theme_id
    assert int(re.search(r"min-width: (\d+)px", rule).group(1)) >= 140, theme_id


# ── The usage guard card (#27) ─────────────────────────────────────────────────────

GUARD_KEYS = ["guard_enabled", "guard_session_cap", "guard_weekly_cap", "guard_scoped_cap", "guard_resume_stagger_s"]
GUARD_CAPS, GUARD_STAGGER = GUARD_KEYS[1:4], GUARD_KEYS[4]
GUARD_EXPLANATION = ("When plan usage reaches a cap, working Claude sessions are told to wrap up, and sessions that wait are "
                     "woken when every limit is under its cap again. Nothing is blocked.")
GUARD_COST = "Adds a quick check after each tool call (about a quarter of a second)."
GUARD_FUNCTIONS_100 = ("overLine", "sessionLabel", "waiterLabel", "sinceLine", "workLine", "whoLine", "toldCount", "watchingHtml",
                       "hooksWords", "mcpWords", "claudeWords")
GUARD_FUNCTIONS = ("capRow", "guardCard", "guardView", "guardLiveHtml", "guardSetupHtml", "guardResultHtml", "syncGuard",
                   "pollGuard", "guardTick", "guardResume", "guardSetup")


def js_string(name: str) -> str:
    """The text of ``var NAME = "...";`` in app.js."""
    return re.search(rf'var {name} = "([^"]*)";', APP_CODE).group(1)


def test_the_guard_card_sits_between_alerts_and_system_and_has_a_control_for_every_guard_setting() -> None:
    page = function_body(APP_CODE, "settingsPage")
    assert page.index("alertsCard() +") < page.index("guardCard() +") < page.index('data-card="system"')
    card = function_body(APP_CODE, "guardCard")
    assert 'aria-label="\' + esc(title.text) + \'" data-card="guard"' in card and 'var title = tLine("settings.guard.title");' in card
    assert 'toggleRow("guard_enabled", tLine("settings.guard.row.guard_enabled.title"), tLine("settings.guard.row.guard_enabled.help"))' in card
    assert (ENGLISH_CATALOG["settings.guard.title"], ENGLISH_CATALOG["settings.guard.row.guard_enabled.title"]) == ("Usage guard", "Arm the guard")
    for key in GUARD_CAPS + [GUARD_STAGGER]:
        assert f'capRow("{key}"' in card, key
    assert 'id="guard-live"' in card and 'id="guard-setup"' in card
    assert set(GUARD_KEYS) <= posted_setting_keys() <= set(server.SETTING_SPECS)
    assert "errLine(key)" in function_body(APP_CODE, "capRow")                    # a refusal lands under its field, announced


def test_the_guard_says_what_it_does_in_the_words_it_was_given() -> None:
    assert ENGLISH_CATALOG["settings.guard.row.guard_enabled.help"] == GUARD_EXPLANATION
    assert ENGLISH_CATALOG["settings.guard.setup.cost"] == GUARD_COST
    assert '\'<p class="nm-lede">\' + tHtml("settings.guard.setup.cost") + "</p>"' in function_body(APP_CODE, "guardSetupHtml")


def test_the_guard_fields_apply_the_limits_the_server_and_settings_apply() -> None:
    specs = server.SETTING_SPECS
    for key in GUARD_CAPS:
        check = specs[key].check
        assert check(None) and check(1) and check(100) and not check(0) and not check(101) and not check(True)
    stagger = specs[GUARD_STAGGER].check
    assert stagger(0) and stagger(600) and not stagger(601) and not stagger(-1) and not stagger(None)
    change = function_body(APP_CODE, "settingsChange")
    assert 'key === "guard_session_cap" || key === "guard_weekly_cap" || key === "guard_scoped_cap"' in change
    assert re.search(r"\+cap < PERCENT_MIN \|\| \+cap > PERCENT_MAX", change) and re.search(r"\+stagger > STAGGER_MAX", change)
    assert "var STAGGER_MAX = 600;" in APP_CODE
    assert 'value = null;' in change[change.index("guard_session_cap"):]               # a blank cap is "not watched"


def test_the_guard_talks_to_the_monitor_only_through_its_three_routes() -> None:
    routes = set(re.findall(r'api\("(?:GET|POST)", "(/api/guard[^"]*)"', APP_CODE))
    assert routes == {"/api/guard", "/api/guard/resume", "/api/guard/setup"}
    assert 'api("POST", "/api/guard/setup", { action: action })' in function_body(APP_CODE, "guardSetup")
    click = function_body(APP_CODE, "settingsClick")
    for action in ("guard-resume", "guard-install", "guard-remove"):
        assert f'"{action}"' in click, action
    resume = function_body(APP_CODE, "guardResume")                                     # one sentence each, its reason from failReason
    assert 'tHtmlLine("settings.status.resume_failed", { reason: failReason(res) })' in resume and 'tHtmlLine("settings.status.resume_lost")' in resume


def test_the_guard_asks_again_only_while_the_settings_page_is_on_screen_and_one_ask_at_a_time() -> None:
    tick = function_body(APP_CODE, "guardTick")
    for needle in ('S.page !== "settings"', 'S.formKey !== "settings"', 'visibilityState === "hidden"', "S.guardFlight", "GUARD_POLL_MS"):
        assert needle in tick, needle
    assert "guardTick();" in function_body(APP_CODE, "tick") and "var GUARD_POLL_MS = 3000;" in APP_CODE
    assert "if (S.guardFlight) {" in function_body(APP_CODE, "pollGuard")
    assert "pollGuard();" in function_body(APP_CODE, "saveSettings")                   # a change of a guard setting shows at once


def test_the_guard_has_no_motion_of_its_own_and_never_touches_a_token() -> None:
    """Whatever moves in the card is the theme's (the entrance, the pending shimmer, the hover), and so it obeys reduce_motion. The
    functions that word its rows (#100) too."""
    for name in GUARD_FUNCTIONS + GUARD_FUNCTIONS_100:
        body = strip_comments(function_body(APP_CODE, name))
        assert not re.search(r"requestAnimationFrame|setTimeout|setInterval|\.animate\(|animation|transition", body), name
        assert not re.search(r"TOKEN|token|credential|Authorization|localStorage|sessionStorage", body, re.I), name


def test_the_guard_blocks_are_built_from_the_existing_parts_and_open_as_placeholders() -> None:
    live, setup = function_body(APP_CODE, "guardLivePlaceholder"), function_body(APP_CODE, "guardSetupHtml")
    assert 'data-pending=""' in live and "disabled" in live                             # the shape of the common case, no button live yet
    assert "kvGrid([[hooks, HOOK_WORDS.missing(), true], [mcp, MCP_WORDS.missing(), true]" in setup  # the rows exist from the first frame, pending
    for name in ("guardLiveHtml", "guardSetupHtml", "guardResultHtml"):
        assert "esc(" in function_body(APP_CODE, name) or "englishData(" in function_body(APP_CODE, name), name   # all it was told is escaped
    assert "markup(I18N.language === \"en\" ? esc(text) :" in function_body(APP_CODE, "englishData")
    grid = function_body(APP_CODE, "kvGrid")
    assert 'function kvGrid(pairs, cls)' in APP_CODE and 'row[3] ? \' title="\'' in grid and 'row[5] ? \' class="\'' in grid


def test_the_gates_theme_gives_the_guard_card_its_icon_and_the_other_themes_need_none() -> None:
    assert re.search(r'\.nm-card\[data-card="guard"\] \{ --g-ico: "\\[0-9A-F]{4}"; \}', THEME_CSS["gates"])
    for theme_id in (t for t in THEME_IDS if t != "gates"):
        assert "--g-ico" not in THEME_CSS[theme_id], theme_id


def test_gates_colours_a_chip_by_its_tone_attribute_and_the_guard_has_no_override() -> None:
    """gates.js copies a chip's data-tone to data-g-tone; the colours are keyed by that, for the ARMED and HOLDING chips too
    (they carry ok and alert), so the guard block needs no rule of its own to win over a neutral tone."""
    css = THEME_CSS["gates"]
    for tone, colour in (("ok", "--ok"), ("alert", "--alert")):
        assert re.search(rf'\.nm-chip\[data-g-tone="{tone}"\][^{{]*\{{ color: var\({colour}\)', css), tone
    assert "#guard-live .nm-chip" not in css


def test_gates_picks_its_card_icons_by_data_card_and_never_by_an_english_title() -> None:
    """The English title of a card is for people; the icon is picked by the card's key (data-card), so a translated title keeps it."""
    css = THEME_CSS["gates"]
    assert "[aria-label=" not in css
    keys = re.findall(r'\[data-card="([^"]+)"\]', css)
    assert keys and len(keys) == len(set(keys)), keys
    assert re.search(r'\.nm-card\[data-card="data-plan"\] \{ --g-ico: "\\[0-9A-F]{4}"; \}', css)      # the Data and plan card has its icon


def test_the_night_city_refresh_pairs_a_card_by_its_key_not_its_title() -> None:
    body = function_body(read("themes/night_city.js"), "ownerKey")
    assert 'getAttribute("data-card")' in body and "aria-label" not in body


def test_the_manual_setup_the_card_points_at_is_in_the_repository() -> None:
    links = re.search(r"var LINKS = \{(.*?)\};", APP_CODE, re.S).group(1)
    assert 'hooks: "https://github.com/Godimas101/claude-usage-monitor/blob/main/docs/AGENT_HOOK.md"' in links
    assert 'data-external="1">docs/AGENT_HOOK.md</a>' in function_body(APP_CODE, "guardSetupHtml")
    assert (paths.resource_dir() / "docs" / "AGENT_HOOK.md").is_file()


def kv(html: str) -> list[tuple[str, str]]:
    """The label and value of each row of a kvGrid, as text."""
    rows = re.findall(r'<div class="nm-kv"><span[^>]*>([^<]*)</span><b[^>]*>([^<]*)</b></div>', html)
    return [(unescape(label), unescape(value)) for label, value in rows]


def chip(html: str) -> tuple[str, str]:
    found = re.search(r'<span class="nm-chip([^"]*)"[^>]*>([^<]*)</span>', html)
    return found.group(1), found.group(2)


def story(html: str) -> str:
    return unescape(re.search(r'<p class="nm-story"[^>]*>([^<]*)</p>', html).group(1))


def resume_disabled(html: str) -> bool:
    return bool(re.search(r'<button[^>]*(?:data-action="guard-resume"|data-fid="guard-resume")[^>]* disabled', html))


def resume_busy(html: str) -> bool:
    """A Resume now on its way: aria-disabled, not disabled, so the keyboard focus stays on it."""
    return bool(re.search(r'<button[^>]*data-action="guard-resume"[^>]* aria-disabled="true"', html)) and not resume_disabled(html)


@ui_only
def test_the_guard_card_has_its_toggle_four_fields_and_the_two_blocks_the_page_fills(checks: dict[str, Any]) -> None:
    card = Markup(checks["guard"]["card"])
    fields = {attrs["data-key"]: attrs for attrs in card.find("input") if attrs.get("data-key")}
    assert list(fields) == GUARD_KEYS and fields["guard_enabled"]["type"] == "checkbox"
    for key in GUARD_CAPS:
        assert (fields[key]["type"], fields[key]["min"], fields[key]["max"], fields[key]["placeholder"]) == ("number", "1", "100", "OFF")  # the look's
        assert "err-" + key in fields[key]["aria-describedby"]                           # the field says where its refusal is announced
    assert (fields[GUARD_STAGGER]["min"], fields[GUARD_STAGGER]["max"], fields[GUARD_STAGGER]["placeholder"]) == ("0", "600", "120")
    ids = {attrs["id"] for _tag, attrs in card.tags if attrs.get("id")}
    assert {"guard-live", "guard-setup", *("err-" + key for key in GUARD_CAPS + [GUARD_STAGGER])} <= ids
    assert card.find("section")[0]["aria-label"] == "Usage guard"
    assert GUARD_EXPLANATION in " ".join(card.text)
    for title in ("Session cap", "Weekly cap", "Model weekly cap", "Stagger", "One-click setup"):
        assert title in card.text, title
    assert checks["guard"]["labels"] == [{"text": words, "lang": "en"} for words in (
        "usage guard", "session cap", "weekly cap", "model weekly cap", "stagger", "poll interval ms", "no such setting")]   # an id with no words: its own


@ui_only
def test_the_guard_status_says_off_armed_or_holding(checks: dict[str, Any]) -> None:
    live = checks["guard"]["live"]
    assert chip(live["off"]) == ("", "Off") and "The guard is off" in story(live["off"])
    assert chip(live["armed"]) == (" is-ok", "Armed")
    assert story(live["armed"]) == "Watching the session limit at 95% and the weekly limit at 90%. Every watched limit is under its cap."
    assert "each model’s weekly limit at 80%" in story(live["armedThree"]) and "the weekly limit at 90% and each" in story(live["armedThree"])
    assert story(live["armedNoCaps"]) == "No cap is set, so no limit is watched. Set at least one cap above."
    assert chip(live["holding"]) == (" solid is-crit", "Holding") and story(live["holding"]).startswith("A cap was reached.")
    for state in ("off", "armed", "armedThree", "armedNoCaps"):
        assert kv(live[state]) == [], state                                              # nothing but the sentence until something waits


@ui_only
def test_the_card_lists_the_conversations_the_stop_hook_watches(checks: dict[str, Any]) -> None:
    """#41: a conversation that waits for its workflow is watched, and woken when the guard holds. The card says which
    are watched, since when and for what work, but not while the guard is off: the watches end with it."""
    live, clock = checks["guard"]["live"], checks["guard"]["clock"]
    assert kv(live["armedWatching"]) == [("Watching", "1 conversation"),
                                          ("3f9a1c2e", "Since " + clock["watched"] + " · 1 workflow, 2 agents")]
    assert kv(live["offWatching"]) == []
    many = kv(live["holdingWatchingMany"])
    at = [label for label, _value in many].index("Watching")
    assert many[at] == ("Watching", "7 conversations") and many[at + 1] == ("5d2b7e40", "Since " + clock["watched"] + " · 1 agent")
    assert many[at + 6] == ("And 2 more", "")
    odd = kv(live["watchingOdd"])                                            # what came back is not trusted
    assert odd[0] == ("Watching", "2 conversations") and odd[1][0] == "unknown session" and " · " not in odd[1][1]
    assert odd[2][0] == "abc" and odd[2][1].endswith(" · 1 teammate")


@ui_only
def test_the_card_counts_conversations_and_agents_apart_and_names_a_conversation_not_told(checks: dict[str, Any]) -> None:
    """#41: the card said two sessions were told when only a workflow's agents had heard, and its conversation had not."""
    rows = kv(checks["guard"]["live"]["holdingAgents"])
    assert rows[2] == ("Told this episode", "1 conversation, 3 agents")
    assert rows[3][0] == "3f9a1c2e" and rows[3][1].endswith(" · 3 agents only")
    assert rows[4][0] == "5d2b7e41" and rows[4][1].endswith(" · conversation")
    assert rows[5] == ("Not told", "1 conversation: its agents were")


@ui_only
def test_while_holding_it_names_what_is_over_when_it_ends_who_was_told_and_who_waits(checks: dict[str, Any]) -> None:
    rows, clock = kv(checks["guard"]["live"]["holding"]), checks["guard"]["clock"]
    assert rows[:2] == [("Session", "96% of a 95% cap"), ("Fable weekly", "91.5% of a 90% cap")]      # percent against cap, as the limit is named
    assert rows[2] == ("Resumes", f"{clock['resumes']} · in 3 h 27 m")                                 # local time and a countdown
    assert rows[3] == ("Told this episode", "2 conversations")                            # a list from before #41 counted conversations
    assert rows[4] == ("3f9a1c2e", clock["told"] + " · conversation") and rows[5][0] == "3f9a1c2e" and rows[5][1] != rows[4][1]
    assert rows[6] == ("Waiting", "1 session") and rows[7] == ("atlas-web · 77b0aa10", f"Since {clock['since']}")   # the folder, and since when
    assert 'title="C:\\Demo\\atlas-web"' in checks["guard"]["live"]["holding"]                          # the whole path is one hover away
    assert len(rows) == 8


@ui_only
def test_resume_now_is_enabled_only_while_something_waits(checks: dict[str, Any]) -> None:
    live = checks["guard"]["live"]
    for state in ("off", "armed", "armedThree", "armedNoCaps", "holdingNobody", "holdingNoResetTime", "holdingAMomentLeft", "pending",
                  "beforeTheFirstCycle"):
        assert resume_disabled(live[state]), state
    for state in ("holding", "holdingMany", "armedStillWaiting", "holdingHostile"):
        assert not resume_disabled(live[state]), state                                   # a session that is still waiting can be released
    assert 'data-action="guard-resume"' in live["holding"] and ">Resume now</button>" in live["holding"]
    assert ">Resuming…</button>" in live["holdingBusy"] and resume_busy(live["holdingBusy"])  # a click on its way keeps the focus


@ui_only
def test_the_status_says_when_no_session_can_hear_the_guard(checks: dict[str, Any]) -> None:
    live = checks["guard"]["live"]
    said = "The hooks are not all installed, so sessions may not be told: press Install below."
    assert said in live["armedNoHooks"] and said in live["holdingPartHooked"]
    assert said not in live["armedHooked"] and said not in live["armed"]                # installed, or setup not known yet


@ui_only
def test_the_hold_says_so_when_it_does_not_know_when_it_ends_and_when_it_is_about_to(checks: dict[str, Any]) -> None:
    live = checks["guard"]["live"]
    assert ("Resumes", "No reset time known") in kv(live["holdingNoResetTime"])
    assert kv(live["holdingAMomentLeft"])[1] == ("Resumes", f"{checks['guard']['clock']['resumes']} · now")
    assert kv(live["holdingNobody"])[2:] == [("Told this episode", "None yet"), ("Waiting", "None")]
    assert kv(live["armedStillWaiting"])[0] == ("Waiting", "1 session")                  # the hold just ended but a session has not woken yet


@ui_only
def test_a_long_list_of_sessions_is_cut_and_counted(checks: dict[str, Any]) -> None:
    rows = kv(checks["guard"]["live"]["holdingMany"])
    labels = [label for label, _value in rows]
    assert rows[labels.index("Told this episode")][1] == "7 conversations" and rows[labels.index("Waiting")][1] == "7 sessions"
    # the limit, when it ends, the told header and its five and a "more" row, the waiting header and its five and a "more" row
    assert labels.count("And 2 more") == 2 and len(rows) == 1 + 1 + 1 + 5 + 1 + 1 + 5 + 1
    assert [row for row in rows if row[0] == "And 2 more"] == [("And 2 more", "")] * 2


@ui_only
def test_the_guard_blocks_open_as_placeholders_and_say_so_when_the_monitor_does_not_answer(checks: dict[str, Any]) -> None:
    live, setup = checks["guard"]["live"], checks["guard"]["setup"]["pending"]
    for html in (live["pending"], live["beforeTheFirstCycle"], live["odd"]):
        assert 'class="nm-chip" data-pending=""' in html and '<p class="nm-story" data-pending=""' in html and resume_disabled(html)
        assert html.count('data-pending=""') == 2 == html.count('data-pending="" aria-hidden="true"')     # nothing to read yet, so nothing is read out
    assert setup.count('data-pending=""') == 3 == setup.count('data-pending="" aria-hidden="true"') and kv(setup)[0][0] == "Hooks"
    assert 'class="nm-error"' in live["lost"] and "could not get the guard" in live["lost"] and "data-pending" not in live["lost"]
    assert live["pending"] != live["off"]


@ui_only
def test_everything_the_card_was_told_is_escaped(checks: dict[str, Any]) -> None:
    """Session ids, folders, limit labels and every message of setup arrive from outside the page: none may become markup."""
    for html in (checks["guard"]["live"]["holdingHostile"], checks["guard"]["setup"]["hostile"]):
        page = Markup(html)
        assert page.find("img") == [] and not any("onerror" in attrs for _tag, attrs in page.tags)
        assert "<img" not in html.lower()
    shown = " ".join(Markup(checks["guard"]["setup"]["hostile"]).text)
    assert shown.count(HOSTILE) == 7                      # the reason, what changed and what did not, the backup, the warning, the error, the command
    assert HOSTILE in " ".join(Markup(checks["guard"]["live"]["holdingHostile"]).text)   # a label is shown as text (the look sets its capitals)


@ui_only
def test_the_setup_status_line_says_hooks_the_tool_and_the_claude_code_version(checks: dict[str, Any]) -> None:
    setup = checks["guard"]["setup"]
    assert kv(setup["missing"]) == [("Hooks", "Not installed"), ("MCP tool", "Not registered"), ("Claude Code", "2.1.160")]
    assert kv(setup["installed"]) == [("Hooks", "Installed"), ("MCP tool", "Registered"), ("Claude Code", "2.1.160")]
    assert kv(setup["partial"]) == [("Hooks", "Partly installed (2 of 3)"), ("MCP tool", "A different program"), ("Claude Code", "2.1.160")]
    assert kv(setup["tooOld"])[2] == ("Claude Code", "2.1.94 · needs 2.1.139 or newer") and "older than 2.1.139" in setup["tooOld"]
    assert kv(setup["versionUnknown"])[2] == ("Claude Code", "Version unknown") and kv(setup["noClaude"])[2] == ("Claude Code", "Not found")
    assert kv(setup["fromSource"])[:2] == [("Hooks", "Unknown"), ("MCP tool", "Unknown")]
    # a bare version is data (nm-data: as written in every look); "needs … or newer" is the catalog's line, in the look's capitals
    assert '<b class="nm-data">2.1.160</b>' in setup["missing"] and '<b>2.1.94 · needs 2.1.139 or newer</b>' in setup["tooOld"]
    assert "The Claude Code settings file is not valid JSON" in setup["unreadable"]       # what setup would refuse, said before the click


def buttons(html: str) -> dict[str, str]:
    """Install and Remove: "disabled" (it cannot work here), "busy" (aria-disabled while a click is on its way, so the
    keyboard focus stays) or "" (it can be pressed)."""
    def state(name: str) -> str:
        tag = re.search(rf'<button[^>]*data-action="guard-{name}"[^>]*>', html)
        attrs = tag.group(0) if tag else ""
        return "disabled" if " disabled" in attrs else "busy" if 'aria-disabled="true"' in attrs else ""

    return {name: state(name) for name in ("install", "remove")}


@ui_only
def test_install_and_remove_are_there_when_setup_can_run_and_the_cost_is_always_said(checks: dict[str, Any]) -> None:
    setup = checks["guard"]["setup"]
    for name in ("missing", "installed", "partial", "tooOld", "versionUnknown", "unreadable"):
        assert buttons(setup[name]) == {"install": "", "remove": ""}, name
    for name in ("pending", "fromSource"):                                                    # no answer yet, or no setup here
        assert buttons(setup[name]) == {"install": "disabled", "remove": "disabled"}, name
    assert buttons(setup["noClaude"]) == {"install": "disabled", "remove": ""}                 # Remove needs no Claude Code
    for name in ("installing", "removing"):                                                   # one click on its way
        assert buttons(setup[name]) == {"install": "busy", "remove": "busy"}, name
    assert ('(<span class="nm-path" lang="en" translate="no">C:\\Users\\t\\AppData\\Roaming\\npm\\claude.CMD</span>) is older than 2.1.139'
            in setup["tooOldAt"])
    assert 'Update it with <span class="nm-path" lang="en" translate="no">claude update</span>' in setup["tooOld"]
    assert ('Update it with <span class="nm-path" lang="en" translate="no">&amp; &#39;C:\\Users\\t\\.local\\bin\\claude.exe&#39; update</span>'
            in setup["tooOldOnNoPath"])   # #43
    for name, html in setup.items():
        assert f'<p class="nm-lede">{GUARD_COST}</p>' in html, name                              # what it costs is said whatever the state
        install = "Installing…" if name == "installing" else "Install"                          # the label of a click on its way says so
        remove = "Removing…" if name == "removing" else "Remove"
        assert re.findall(r'data-action="guard-(?:install|remove)"[^>]*>([^<]*)</button>', html) == [install, remove], name


@ui_only
def test_when_setup_cannot_run_it_says_why_and_points_at_the_manual_setup(checks: dict[str, Any]) -> None:
    setup = checks["guard"]["setup"]
    for name, reason in (("fromSource", "One-click setup works in the installed app. This copy runs from source."),
                         ("noClaude", "Claude Code was not found on this PC")):
        page = Markup(setup[name])
        assert "Setup is not available here." in page.text and any(reason in text for text in page.text), name
        link = [attrs for attrs in page.find("a")][0]
        assert link["href"].endswith("/docs/AGENT_HOOK.md") and link["data-external"] == "1", name
        assert "docs/AGENT_HOOK.md" in page.text, name
        assert buttons(setup[name])["install"] == "disabled", name
    assert "Setup is not available" not in setup["missing"]


@ui_only
def test_a_click_shows_what_changed_the_backup_the_warnings_and_the_errors_each_in_its_place(checks: dict[str, Any]) -> None:
    setup = checks["guard"]["setup"]
    done = setup["installed_ok"]
    assert '<div class="nm-callout" role="status"><b>Installed.</b> Added the SessionStart hook. Registered the claude-usage MCP tool.<br>' in done
    assert 'Backup: <span class="nm-path" lang="en" translate="no">C:\\Users\\t\\.claude\\settings.json.usage-monitor-backup-20261028-180509</span>' in done
    assert '<div class="nm-callout is-warn" role="note">This card checks only the claude command. Claude Code in VS Code has its own version: in VS Code, check under Extensions that it is 2.1.139 or newer.</div>' in done
    assert "<b>Removed.</b> Removed the PostToolUse hook." in setup["removed_ok"]
    assert "<b>Nothing to change.</b> The three hooks were already in place." in setup["nothing"]
    refused = setup["refused"]
    assert '<p class="nm-error" role="alert">Claude Code 2.1.94 is older than 2.1.139' in refused and "nm-callout" not in refused   # no empty box above it
    by_hand = setup["byHand"]
    assert "To do it by hand, run: <span class=\"nm-path\" lang=\"en\" translate=\"no\">claude mcp add --transport stdio --scope user claude-usage" in by_hand
    assert "<b>Installed.</b> Added the SessionStart hook." in by_hand and '<div class="nm-callout is-warn" role="note">The MCP tool was not registered.' in by_hand


@ui_only
def test_each_block_is_rewritten_only_when_it_changed(checks: dict[str, Any]) -> None:
    sync = checks["guard"]["sync"]
    assert sync["first"] == 2 and sync["unchanged"] == 2 and sync["afterOneChange"] == 3 and sync["liveHasButtonDisabled"] is True


@ui_only
def test_the_card_asks_for_the_guard_once_the_page_is_up_and_visible_and_it_is_time(checks: dict[str, Any]) -> None:
    polling = checks["guard"]["polling"]
    assert polling["due"] == ["GET /api/guard"]
    for name in ("notYet", "inFlight", "elsewhere", "hidden", "pageNotBuilt"):
        assert polling[name] == [], name


@ui_only
def test_resume_now_posts_once_says_so_and_asks_for_the_new_state(checks: dict[str, Any]) -> None:
    actions = checks["guard"]["actions"]
    assert actions["resume"]["calls"] == ["POST /api/guard/resume", "GET /api/guard"] and actions["resume"]["learned"] is True
    assert actions["resume"]["status"] == {"html": "Resume requested", "lang": "en", "error": False} and actions["resume"]["busy"] is False
    assert actions["resumeTwice"] == []                                                  # a click while one is on its way is ignored
    for name, text in (("resumeRefused", "Resume failed: could not record the resume request"),
                       ("resumeLost", "Resume failed: the dashboard lost its link")):
        # one sentence, the monitor's reason as it came (#100), the same in every look (#101)
        assert actions[name]["status"] == {"html": text, "lang": "en", "error": True} and actions[name]["busy"] is False, name


@ui_only
def test_install_and_remove_post_their_action_show_the_result_and_look_again(checks: dict[str, Any]) -> None:
    actions = checks["guard"]["actions"]
    assert actions["install"]["calls"] == ['POST /api/guard/setup {"action":"install"}', "GET /api/guard"]
    assert actions["whileRunning"]["busy"] == "install" and "Installing…" not in actions["install"]["shown"]
    assert actions["install"]["busy"] == "" and actions["install"]["result"]["changed"] == ["Added the SessionStart hook."]
    assert "<b>Installed.</b> Added the SessionStart hook." in actions["install"]["shown"]                  # the block shows what it said
    assert actions["remove"]["calls"] == ['POST /api/guard/setup {"action":"remove"}', "GET /api/guard"]
    assert actions["remove"]["result"]["action"] == "remove"
    assert actions["refusedByTheMonitor"]["result"]["errors"] == ["not valid JSON"]
    # a click the monitor refused or did not hear: no result, the page's own line in its place (#100), under the buttons
    assert actions["serverError"]["result"] is None
    assert actions["serverError"]["failure"] == {"html": "The monitor could not run setup (setup install failed).", "lang": "en"}
    assert '<p class="nm-error" role="alert">The monitor could not run setup (setup install failed).</p>' in actions["serverError"]["shown"]
    assert actions["serverErrorNoReason"]["failure"] == {"html": "The monitor could not run setup (HTTP 502).", "lang": "en"}
    assert actions["setupLost"]["result"] is None and actions["setupLost"]["busy"] == ""
    assert actions["setupLost"]["failure"] == {"html": "The dashboard lost its link to the monitor.", "lang": "en"}
    assert actions["setupLost"]["calls"] == ['POST /api/guard/setup {"action":"remove"}']
    assert actions["setupTwice"] == []                                                   # one at a time


@ui_only
@pytest.mark.parametrize(("label", "key", "posted"), [
    ("capBlank", "guard_session_cap", None), ("capSpaces", "guard_weekly_cap", None), ("cap1", "guard_session_cap", 1),
    ("cap95", "guard_session_cap", 95), ("cap100", "guard_scoped_cap", 100), ("stagger0", "guard_resume_stagger_s", 0),
    ("stagger120", "guard_resume_stagger_s", 120), ("stagger600", "guard_resume_stagger_s", 600),
])
def test_a_field_the_server_would_take_is_posted_as_a_whole_number_or_null(checks: dict[str, Any], label: str, key: str,
                                                                          posted: int | None) -> None:
    result = checks["guard"]["actions"]["fields"][label]
    assert result["wrote"] == [{key: posted}] and result["error"] == "" and result["shown"] is False
    assert result["status"].startswith("Saved ") and server.SETTING_SPECS[key].check(posted)


@ui_only
@pytest.mark.parametrize(("label", "key", "value", "line"), [
    ("cap0", "guard_session_cap", "0", "Enter a whole number from 1 to 100"), ("cap101", "guard_weekly_cap", "101", "Enter a whole number from 1 to 100"),
    ("capDecimal", "guard_session_cap", "9.5", "Enter a whole number from 1 to 100"), ("capNegative", "guard_scoped_cap", "-5", "Enter a whole number from 1 to 100"),
    ("capText", "guard_session_cap", "abc", "Enter a whole number from 1 to 100"), ("capExp", "guard_session_cap", "1e2", "Enter a whole number from 1 to 100"),
    ("capLong", "guard_session_cap", "0095", "Enter a whole number from 1 to 100"),
    ("capBadInput", "guard_session_cap", "", "Enter a whole number from 1 to 100"),  # "9e" in the box: not a blank cap
    ("stagger601", "guard_resume_stagger_s", "601", "Enter a whole number of seconds from 0 to 600"),
    ("staggerBlank", "guard_resume_stagger_s", "", "Enter a whole number of seconds from 0 to 600"),
    ("staggerNegative", "guard_resume_stagger_s", "-1", "Enter a whole number of seconds from 0 to 600"),
    ("staggerDecimal", "guard_resume_stagger_s", "1.5", "Enter a whole number of seconds from 0 to 600"),
])
def test_a_field_the_server_would_refuse_is_refused_in_the_page_under_the_field(checks: dict[str, Any], label: str, key: str,
                                                                               value: str, line: str) -> None:
    result = checks["guard"]["actions"]["fields"][label]
    assert result["wrote"] == [] and result["lines"] == 0 and result["shown"] is True and result["error"].startswith(line)


@ui_only
def test_a_guard_setting_asks_the_guard_for_its_new_status_and_no_other_setting_does(checks: dict[str, Any]) -> None:
    actions = checks["guard"]["actions"]
    assert actions["toggle"]["calls"] == ['POST /api/settings {"guard_enabled":true}', "GET /api/state", "GET /api/guard"]
    assert actions["toggle"]["status"] == "Saved usage guard"
    assert actions["otherSettingDoesNotAskTheGuard"] == []


# ── The sign-in help and the pages of a PC with no Claude Code (#28) ────────────────

# Someone who uses Claude on the web or in the app has no Claude Code on this PC: no sign-in for the monitor to read the plan's
# limits with, and no transcript for the cost, efficiency and history pages to count. These are the words the page was given.
README_WEB_AND_APP = "https://github.com/Godimas101/claude-usage-monitor#-using-claude-on-the-web-or-in-the-app"
INSTALL_COMMAND = "irm https://claude.ai/install.ps1 | iex"
# Anthropic's installer leaves the PATH alone, so "claude" is not found after it (#42): this runs it from the installer's folder,
# for any user name
START_COMMAND = r'& "$env:USERPROFILE\.local\bin\claude.exe"'
SIGNIN_HEAD = "No Claude sign-in yet"                # natural case (#100): Nostromo and Night City set it in capitals
SIGNIN_WHY = ("The monitor reads your plan's limits through the sign-in that Claude Code saves on this PC. Signing in to Claude Code "
              "once is enough, even if you use Claude on the web or in the Claude app. Claude Code needs a paid plan such as Pro or Max.")
SIGNIN_STEPS = ["Open PowerShell: press Start and type PowerShell.", "Install Claude Code:", "Start Claude Code:",
                "Come back here and press Check again."]
SIGNIN_PATH_NOTE = "If it warns that a folder is not in your PATH, carry on. The next step does not need it."      # under the second step's command
SIGNIN_SIGN_IN = "Then sign in with your Claude account in the browser that opens."      # the end of the third step, under its command
# "when you use it", not "each time it runs": an open but idle Claude Code lets the sign-in run out (#52)
SIGNIN_RENEWS = "Claude Code renews the sign-in when you use it. If the monitor later says the sign-in has expired, send Claude Code a message."
SIGNIN_EXPIRED = "Claude Code renews the sign-in when you use it. Send it a message, or run claude in PowerShell, then press Check again."
# an HTTP 403: using Claude Code does not fix it, only a new sign-in does (#55)
SIGNIN_REFUSED = "Only a new sign-in fixes this. Run claude in PowerShell, type /login and sign in, then press Check again."
# an older Claude app took the name "claude" on some PCs, so typing it opens the app (Anthropic's install troubleshooting page)
SIGNIN_NOT_FOUND = "If PowerShell says claude is not recognized, or the Claude app opens instead, run this:"
COPY_TITLES = {"install": "Copy the install command", "start": "Copy the command that starts Claude Code"}
CHECK_NONE, CHECK_STALE, CHECK_FAILED = "Still no sign-in found.", "Still no working sign-in.", "Could not check just now. Try again."
NO_ACTIVITY = "No Claude Code activity on this PC"
NO_ACTIVITY_WHY = ("These pages count the work Claude Code records on this PC. Claude on the web and in the Claude app keeps no records "
                   "here, so there is nothing to count. Your limits, pace and alerts work as usual.")
HELP_FUNCTIONS = ("needsSignIn", "codeText", "copyButton", "commandRow", "signInHelp", "checkAgain", "syncCheck", "selectCommand",
                  "copyCommand", "helpAction", "limitsOnly", "noActivityPage")
JARGON = r"\b(token|oauth|credentials?|api|json|http)\b"            # words the page's own copy keeps out of a reader's way


def plain(html: str) -> str:
    """The text of a piece of markup, as a reader sees it (blocks run together: the markup has no whitespace between them)."""
    return unescape(re.sub(r"<[^>]+>", "", html))


def paragraphs(html: str) -> list[str]:
    return [plain(p) for p in re.findall(r"<p>(.*?)</p>", html, re.S)]


def commands(html: str) -> list[str]:
    return [unescape(c) for c in re.findall(r'<code class="nm-path" lang="en" translate="no">(.*?)</code>', html)]


def help_text(key: str) -> str:
    """A sign-in help text of the catalog as the page fills it in English: the product's name, the commands and the button's words."""
    return (ENGLISH_CATALOG[key].replace("{product}", "Claude Code").replace("{command}", "claude").replace("{login}", "/login")
            .replace("{check}", ENGLISH_CATALOG["signin.check"]))


def test_the_help_and_the_no_activity_pages_say_what_they_were_given_to_say() -> None:
    assert js_string("INSTALL_COMMAND") == INSTALL_COMMAND and help_text("signin.missing.title") == SIGNIN_HEAD
    # the one command in single quotes (it holds double ones), each backslash written twice
    assert "var START_COMMAND = '" + START_COMMAND.replace("\\", "\\\\") + "';" in APP_CODE
    assert "var COMMANDS = { install: INSTALL_COMMAND, start: START_COMMAND };" in APP_CODE
    assert (js_string("CLAUDE_COMMAND"), js_string("LOGIN_COMMAND")) == ("claude", "/login")
    assert (help_text("signin.copy.title.install"), help_text("signin.copy.title.start")) == tuple(COPY_TITLES.values())
    assert help_text("signin.missing.why") == SIGNIN_WHY and help_text("signin.missing.renews") == SIGNIN_RENEWS
    assert (help_text("signin.check_none"), help_text("signin.check_stale"), help_text("signin.check_failed")) == (CHECK_NONE, CHECK_STALE, CHECK_FAILED)
    assert [help_text("signin.missing.step." + step) for step in ("open", "install", "start", "back")] == SIGNIN_STEPS
    assert (help_text("signin.missing.step.install_note"), help_text("signin.missing.step.start_note")) == (SIGNIN_PATH_NOTE, SIGNIN_SIGN_IN)
    assert (help_text("signin.expired.renew"), help_text("signin.expired.refused")) == (SIGNIN_EXPIRED, SIGNIN_REFUSED)
    assert help_text("signin.expired.not_found") == SIGNIN_NOT_FOUND
    # the pages with no Claude Code records: the catalog's words since #99, the product's name filled in as written
    assert ENGLISH_CATALOG["stats.no_activity.title"].replace("{product}", "Claude Code") == NO_ACTIVITY
    assert ENGLISH_CATALOG["stats.no_activity.why"].replace("{product}", "Claude Code") == NO_ACTIVITY_WHY
    no_activity = function_body(APP_CODE, "noActivityPage")
    assert 'tLine("stats.no_activity.title", { product: CLAUDE_CODE })' in no_activity                 # plain in the typed title
    assert 'tHtml("stats.no_activity.why", { product: nameInLine(CLAUDE_CODE) })' in no_activity
    links = re.search(r"var LINKS = \{(.*?)\};", APP_CODE, re.S).group(1)
    assert f'readme: "{README_WEB_AND_APP}"' in links
    body = function_body(APP_CODE, "signInHelp")
    # the installer's note must not stop anyone; no "new window": the PATH does not matter
    assert ('tHtml("signin.missing.step.install", { product: product }) + commandRow("install") + tHtml("signin.missing.step.install_note")'
            in body)
    assert 'tHtml("signin.missing.step.start", { product: product }) + commandRow("start") + tHtml("signin.missing.step.start_note")' in body
    assert 'var check = t("signin.check");' in body and 'tHtml("signin.missing.step.back", { check: check })' in body
    one_line = re.sub(r"\s+", " ", body)
    assert 'tHtml("signin.expired.not_found", { command: tCode(CLAUDE_COMMAND) }) + "</p>" + commandRow("start")' in one_line
    # the heading in natural case, the capitals Nostromo's and Night City's; Gates shows it as written, as it showed what gates.js
    # made of the old capitals
    assert 'var head = missing ? tLine("signin.missing.title") : line;' in body


def test_the_help_copy_keeps_jargon_out_of_a_readers_way() -> None:
    for text in (SIGNIN_HEAD, SIGNIN_WHY, *SIGNIN_STEPS, SIGNIN_PATH_NOTE, SIGNIN_SIGN_IN, SIGNIN_RENEWS, SIGNIN_EXPIRED, SIGNIN_REFUSED,
                 SIGNIN_NOT_FOUND,
                 *COPY_TITLES.values(), CHECK_NONE, CHECK_STALE, CHECK_FAILED, NO_ACTIVITY, NO_ACTIVITY_WHY, "Copy", "Copied", "Press Ctrl+C",
                 "More in the README"):
        assert not re.search(JARGON, text, re.I), text
    # every text of the help in the catalog (#100), as a translation starts from it
    for key in [key for key in ENGLISH_CATALOG if key.startswith("signin.")]:
        assert not re.search(JARGON, help_text(key), re.I), key


def test_the_readme_link_is_one_the_dashboard_will_open_and_the_install_command_is_not_a_link() -> None:
    assert dashboard._external_allowed(README_WEB_AND_APP)                 # github.com: the bridge opens it in the browser
    assert not dashboard._external_allowed("https://claude.ai/install.ps1")
    assert "claude.ai" not in dashboard.EXTERNAL_HOSTS
    body = function_body(APP_CODE, "signInHelp")
    link = re.search(r'<a href="\' \+ esc\(LINKS\.readme\) \+ \'" data-external="1">\' \+ tHtml\("signin\.readme"\) \+ "</a>', body)
    assert ENGLISH_CATALOG["signin.readme"] == "More in the README"
    assert link, "the README link opens the way the page opens its other external links"


def test_the_commands_are_shown_and_copied_and_never_linked_or_fetched() -> None:
    code = strip_comments(APP_CODE)
    assert code.count("claude.ai") == 1                                    # the one constant
    for name in ("INSTALL_COMMAND", "START_COMMAND"):                      # each is only defined and put in COMMANDS
        uses = [line.strip() for line in code.splitlines() if re.search(rf"\b{name}\b", line)]
        assert len(uses) == 2 and uses[0].startswith(f"var {name} = ") and uses[1].startswith("var COMMANDS = {"), (name, uses)
    uses = [line.strip() for line in code.splitlines() if re.search(r"\bCOMMANDS\b", line)]
    assert len(uses) == 4, uses                                            # defined, shown, the key checked, copied
    assert uses[0].startswith("var COMMANDS = {") and "codeText(COMMANDS[which])" in uses[1]
    assert "hasOwnProperty.call(COMMANDS, which)" in uses[2] and "clip.writeText(COMMANDS[which])" in uses[3]
    assert not re.search(r"COMMAND[^\n]*(href|fetch|open|api\()|(href|fetch|open|api\()[^\n]*COMMAND", code)


def test_the_help_buttons_are_wired_like_the_update_banners_and_nothing_is_inline() -> None:
    code = strip_comments(APP_CODE)
    assert 'closest(".nm-help button[data-action]")' in code
    assert 'helpAction(help.getAttribute("data-action"), help.getAttribute("data-command"))' in code
    action = function_body(APP_CODE, "helpAction")
    assert 'action === "check-again"' in action and "checkAgain()" in action
    assert 'action === "copy-command"' in action and "copyCommand(which)" in action
    html = function_body(APP_CODE, "signInHelp") + function_body(APP_CODE, "copyButton") + function_body(APP_CODE, "commandRow")
    assert 'data-action="check-again"' in html and 'data-action="copy-command" data-command="' in html
    assert not re.search(r"""\bon[a-z]+\s*=\s*["']""", html)


def test_check_again_asks_the_monitor_to_look_through_the_pages_own_client_and_one_at_a_time() -> None:
    check = function_body(APP_CODE, "checkAgain")
    assert 'api("POST", "/api/refresh")' in check and "fetch(" not in check
    assert check.index("if (S.check.busy) {") < check.index('api("POST", "/api/refresh")')        # a click while one is on its way sends nothing
    assert "poll(true)" in check                                                                # and the state of the cycle it started is asked for
    # busy, not disabled: a disabled button drops the keyboard focus of whoever pressed it, and the redraw cannot give it back
    html = function_body(APP_CODE, "signInHelp")
    assert "aria-disabled" in html and " disabled" not in html
    assert "syncCheck()" in function_body(APP_CODE, "onState") and "syncCheck()" in function_body(APP_CODE, "tick")


def test_the_help_has_no_motion_of_its_own_and_touches_no_storage() -> None:
    """What moves on these pages is the theme's (the entrance, the pending shimmer, the hover), so it obeys reduce_motion."""
    for name in HELP_FUNCTIONS:
        body = strip_comments(function_body(APP_CODE, name))
        assert not re.search(r"requestAnimationFrame|setInterval|\.animate\(|animation|transition|localStorage|sessionStorage|TOKEN", body), name
        if name != "copyCommand":
            assert "setTimeout" not in body, name
    assert strip_comments(function_body(APP_CODE, "copyCommand")).count("window.setTimeout(") == 1     # how long the button's answer stays


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_theme_draws_the_help_panel_its_command_row_and_a_busy_button(theme_id: str) -> None:
    css = strip_comments(THEME_CSS[theme_id])
    panel = re.search(r"\.nm-help \{([^}]*)\}", css)
    assert panel and "flex-direction: column" in panel.group(1), theme_id           # the status line, grown into a panel
    for selector in (r"\.nm-help > b", r"\.nm-help ol", r"\.nm-help li::marker", r"\.nm-help code", r"\.nm-cmd \{", r"\.nm-cmd code",
                     r"\.nm-help \.nm-status"):
        assert re.search(selector, css), (theme_id, selector)
    assert re.search(r'\.nm-btn\[aria-disabled="true"\][^{]*\{[^}]*opacity', css), theme_id      # a button that is checking looks it
    assert re.search(r"\.nm-help p, \.nm-help ol \{[^}]*max-width", css), theme_id      # one measure for the sentences and the steps


def test_nostromo_sets_the_help_in_natural_case_under_a_heading_in_capitals() -> None:
    """The dashed status line is all capitals in Nostromo; the steps are read, so the panel takes that off the text only."""
    css = strip_comments(THEME_CSS["nostromo"])
    assert "text-transform: none" in re.search(r"\.nm-help \{([^}]*)\}", css).group(1)
    assert "text-transform: uppercase" in re.search(r"\.nm-help > b \{([^}]*)\}", css).group(1)


def test_gates_gives_the_no_activity_card_an_icon_like_its_neighbours() -> None:
    assert re.search(r'\.nm-card\[data-card="none"\][^{]*\{ --g-ico: "\\[0-9A-F]{4}"; \}', THEME_CSS["gates"])


@ui_only
def test_the_help_is_the_status_banner_for_a_missing_or_an_expired_sign_in_only(checks: dict[str, Any]) -> None:
    banner = checks["signIn"]["banner"]
    assert banner["live"] == ""
    for status in ("stale", "no_credentials"):
        assert Markup(banner[status]).find("div")[0]["class"] == "nm-msg nm-help", status
    # every other state stays the plain line it was: the heading and the monitor's reason
    for status, heading in (("loading", "Acquiring"), ("offline", "No carrier"), ("rate_limited", "Rate limited"), ("paused", "Paused")):
        assert banner[status] == f'<div class="nm-msg" role="status"><b>{heading}</b>detail of {status}</div>', status


@ui_only
@pytest.mark.parametrize("page", ["overview", "limits", "cost", "efficiency", "history"])
def test_the_help_is_on_every_page_that_has_a_status_banner(checks: dict[str, Any], page: str) -> None:
    html = checks["signIn"]["onPages"][page]
    assert Markup(html).find("div")[0]["class"] == "nm-msg nm-help" and f"<b>{SIGNIN_HEAD}</b>" in html


@ui_only
def test_with_no_sign_in_the_help_says_what_to_do_in_the_words_it_was_given(checks: dict[str, Any]) -> None:
    html = checks["signIn"]["banner"]["no_credentials"]
    page = Markup(html)
    panel = page.find("div")[0]
    assert panel["role"] == "region" and panel["aria-label"] == "Claude sign-in"          # a landmark, not a live region that re-reads itself
    assert html.startswith(f'<div class="nm-msg nm-help" role="region" aria-label="Claude sign-in"><b>{SIGNIN_HEAD}</b><p>')
    assert paragraphs(html) == [SIGNIN_WHY, SIGNIN_RENEWS]
    steps = [plain(item) for item in re.findall(r"<li>(.*?)</li>", html, re.S)]
    assert steps == [SIGNIN_STEPS[0], SIGNIN_STEPS[1] + INSTALL_COMMAND + "Copy" + SIGNIN_PATH_NOTE,
                     SIGNIN_STEPS[2] + START_COMMAND + "Copy" + SIGNIN_SIGN_IN, SIGNIN_STEPS[3]]
    assert commands(html) == [INSTALL_COMMAND, START_COMMAND]                             # each command as code, the way it is typed
    assert '<div class="nm-cmd" data-command="install"><code class="nm-path" lang="en" translate="no">irm https://claude.ai/install.ps1 | iex</code><button class="nm-btn"' in html
    assert (r'<div class="nm-cmd" data-command="start"><code class="nm-path" lang="en" translate="no">&amp; &quot;$env:USERPROFILE\.local\bin\claude.exe&quot;</code>'
            '<button class="nm-btn"') in html
    buttons = page.find("button")
    assert [(attrs["data-action"], attrs.get("data-command")) for attrs in buttons] == [
        ("copy-command", "install"), ("copy-command", "start"), ("check-again", None)]
    assert all(attrs["type"] == "button" for attrs in buttons)
    copy_install, copy_start, check = buttons
    assert check["class"] == "nm-btn solid" and "aria-disabled" not in check
    assert (copy_install["aria-label"], copy_start["aria-label"]) == (COPY_TITLES["install"], COPY_TITLES["start"])
    assert (copy_install["data-fid"], copy_start["data-fid"]) == ("signin-copy-install", "signin-copy-start")    # each keeps its own focus
    assert page.text.count("Copy") == 2
    assert "Check again" in page.text and not [t for t in page.text if "Still no" in t or "Checking" in t]      # nothing found yet
    (link,) = page.find("a")
    assert link["href"] == README_WEB_AND_APP and link["data-external"] == "1" and "More in the README" in page.text
    assert not any(name.startswith("on") for _tag, attrs in page.tags for name in attrs)             # no inline handler
    assert not re.search(JARGON, plain(html), re.I)


@ui_only
def test_an_expired_sign_in_keeps_the_monitors_reason_and_adds_the_one_thing_to_do(checks: dict[str, Any]) -> None:
    html = checks["signIn"]["expired"]
    assert html.startswith('<div class="nm-msg nm-help" role="region" aria-label="Claude sign-in"><b>Auth lost</b>')       # the banner's own heading
    assert paragraphs(html) == ["The Claude sign-in has expired; send Claude Code a message to renew it", SIGNIN_EXPIRED, SIGNIN_NOT_FOUND]
    page = Markup(html)
    assert page.find("ol") == [] and page.find("a") == []                              # no steps to start from nothing, no manual to read
    # no install command to copy; the command that starts Claude Code where claude is not found (#42)
    assert [(attrs["data-action"], attrs.get("data-command")) for attrs in page.find("button")] == [("copy-command", "start"), ("check-again", None)]
    assert commands(html) == ["claude", "claude", START_COMMAND]
    assert html.index("opens instead, run this:</p>") < html.index('<div class="nm-cmd" data-command="start">') < html.index('class="nm-actions"')
    assert paragraphs(checks["signIn"]["noDetail"]) == [SIGNIN_EXPIRED, SIGNIN_NOT_FOUND]   # no reason sent: the heading and what to do


@ui_only
def test_a_sign_in_turned_down_with_403_asks_for_a_new_sign_in_not_a_message(checks: dict[str, Any]) -> None:
    """#55: a 403 is a sign-in that works for Claude Code but cannot read usage. Using Claude Code does not fix it."""
    html = checks["signIn"]["refused"]
    assert paragraphs(html) == ["Claude did not accept the sign-in (HTTP 403); sign in to Claude Code again with /login",
                                SIGNIN_REFUSED, SIGNIN_NOT_FOUND]
    assert "message" not in plain(html).lower()
    assert commands(html) == ["claude", "/login", "claude", START_COMMAND]
    assert paragraphs(checks["signIn"]["refused401"])[1] == SIGNIN_EXPIRED     # a 401 is renewed by use: the expired help


@ui_only
def test_everything_the_help_was_told_is_escaped(checks: dict[str, Any]) -> None:
    html = checks["signIn"]["hostile"]
    page = Markup(html)
    assert page.find("img") == [] and not any("onerror" in attrs for _tag, attrs in page.tags) and "<img" not in html.lower()
    assert HOSTILE in " ".join(page.text)                                              # the monitor's reason is shown as text


@ui_only
def test_check_again_posts_the_refresh_says_checking_and_then_what_it_found(checks: dict[str, Any]) -> None:
    actions = checks["signInActions"]
    still = actions["still"]
    assert still["calls"] == ["POST /api/refresh", "GET /api/state"]                   # one request to look, one to learn what it found
    busy = still["during"]
    assert busy["check"]["busy"] is True and ">Checking…</button>" in busy["html"] and 'aria-disabled="true"' in busy["html"]
    assert "Still no" not in busy["html"]
    assert (still["check"]["busy"], still["check"]["still"]) == (False, True)
    assert f'<p class="nm-status" role="status">{CHECK_NONE}</p>' in still["html"] and ">Check again</button>" in still["html"]
    assert "aria-disabled" not in still["html"]
    expired = actions["stillExpired"]
    assert (expired["check"]["busy"], expired["check"]["still"]) == (False, True)
    assert f'<p class="nm-status" role="status">{CHECK_STALE}</p>' in expired["html"]        # it says "working", for a sign-in that is there but expired


@ui_only
def test_check_again_sends_one_request_at_a_time(checks: dict[str, Any]) -> None:
    actions = checks["signInActions"]
    assert actions["twice"] == ["POST /api/refresh", "GET /api/state"]                 # three clicks, one check
    assert actions["busyIgnores"] == []                                                # a click while a check is on its way sends nothing


@ui_only
def test_a_check_ends_when_the_cycle_it_asked_for_is_published_or_after_a_while(checks: dict[str, Any]) -> None:
    actions = checks["signInActions"]
    found = actions["found"]
    assert found["check"]["busy"] is False and found["check"]["still"] is False and found["html"] == ""      # signed in: nothing left to say
    assert actions["waiting"]["ended"] is False and actions["waiting"]["check"]["busy"] is True        # updated_at has not moved: still looking
    late = actions["late"]
    assert late["ended"] is True and late["check"]["still"] is True and f">{CHECK_NONE}</p>" in late["html"]     # waited long enough
    assert actions["notSentYet"]["ended"] is False                                     # not before the monitor has answered the click
    assert actions["outlived"]["ended"] is True and actions["outlived"]["check"]["still"] is False       # what it said goes with the panel


@ui_only
def test_a_check_the_monitor_refuses_or_cannot_hear_says_so(checks: dict[str, Any]) -> None:
    for name in ("refused", "lost"):
        failed = checks["signInActions"][name]
        assert failed["calls"] == ["POST /api/refresh"], name                          # no state is asked for: nothing was started
        assert failed["check"]["busy"] is False and failed["check"]["failed"] is True, name
        assert f'<p class="nm-status" role="status">{CHECK_FAILED}</p>' in failed["html"], name


@ui_only
def test_copy_puts_the_command_on_the_clipboard_or_selects_it_and_says_which(checks: dict[str, Any]) -> None:
    copy = checks["signInActions"]["copy"]

    def label(html: str, which: str = "install") -> str:
        return re.search(rf'<button[^>]*data-command="{which}"[^>]*>([^<]*)</button>', html).group(1)

    def spoken(html: str, which: str) -> str:
        """What a screen reader says for the button."""
        return re.search(rf'<button[^>]*data-command="{which}"[^>]*aria-label="([^"]*)"', html).group(1)

    written = copy["written"]
    assert written["writes"] == [INSTALL_COMMAND] and (written["copy"], written["copyOf"]) == ("copied", "install")
    assert label(written["html"]) == "Copied" and label(written["html"], "start") == "Copy"      # only the button that was pressed answers
    assert (spoken(written["html"], "install"), spoken(written["html"], "start")) == ("Copied to the clipboard", COPY_TITLES["start"])
    assert written["timers"] == [3000] and (written["after"]["copy"], written["after"]["copyOf"]) == ("", "")      # for a moment
    assert label(written["after"]["html"]) == "Copy"
    assert written["after"]["painted"] == [["copied", "install"], ["", ""]]            # the page is drawn with the answer, then without it
    for name in ("refused", "throws", "missing", "noClipboard"):                       # nothing to write to, or it says no: select it instead
        shown = copy[name]
        assert (shown["copy"], shown["copyOf"]) == ("select", "install") and label(shown["html"]) == "Press Ctrl+C", name
        assert label(shown["html"], "start") == "Copy", name
        assert spoken(shown["html"], "install") == "Press Ctrl+C to copy the selected command", name
        assert spoken(shown["html"], "start") == COPY_TITLES["start"], name
        assert shown["timers"] == [8000] and label(shown["after"]["html"]) == "Copy", name       # long enough to read it and act
        assert shown["after"]["painted"] == [["select", "install"], ["", ""]], name
    assert copy["refused"]["writes"] == [INSTALL_COMMAND] and copy["throws"]["writes"] == copy["missing"]["writes"] == []
    # "Press Ctrl+C" must leave the command of the button pressed selected, or Ctrl+C takes the wrong one; a copy that worked selects nothing
    target = '.nm-help .nm-cmd[data-command="{}"] code'
    picked = checks["signInActions"]["selected"]
    assert picked["install"] == [target.format("install")]
    assert picked["start"] == picked["expiredStart"] == [target.format("start")]
    assert picked["copied"] == []
    # the second button pressed within the moment: the answer moves to it, and the first press's timer cannot end it early
    moved = checks["signInActions"]["handOver"]
    assert moved["writes"] == [INSTALL_COMMAND, START_COMMAND] and moved["copyOf"] == "start"
    assert label(moved["html"]) == "Copy" and label(moved["html"], "start") == "Copied"
    assert moved["cleared"][-1] == 1 and moved["timers"] == 2
    for name in ("start", "expiredStart"):                                             # the second command, with no sign-in or an expired one
        shown = copy[name]
        assert shown["writes"] == [START_COMMAND] and (shown["copy"], shown["copyOf"]) == ("copied", "start"), name
        assert label(shown["html"], "start") == "Copied" and label(shown["after"]["html"], "start") == "Copy", name
    assert label(copy["start"]["html"]) == "Copy"                                      # the install command's button says nothing
    assert "data-command=\"install\"" not in copy["expiredStart"]["html"]
    for name in ("unknownCommand", "noCommand"):                                       # a command the panel does not have copies nothing
        shown = copy[name]
        assert shown["writes"] == [] and (shown["copy"], shown["copyOf"]) == ("", "") and shown["timers"] == [], name
    unknown = checks["signInActions"]["unknownAction"]                                 # an action the panel does not have does nothing
    assert unknown["calls"] == [] and unknown["copy"] == "" and unknown["check"]["busy"] is False


@ui_only
def test_limits_only_is_decided_only_after_an_ingest_has_finished(checks: dict[str, Any]) -> None:
    decided = checks["limitsOnly"]
    assert decided["done"] is True                                                     # an ingest is done, and the all-time window holds no request
    for name in ("noState", "noIngest", "firstIngestRunning", "firstIngestFailed", "doneNoTotals", "noWindow", "withRequests"):
        assert decided[name] is False, name                                            # not before a state, nor while the first ingest runs
    assert decided["doneWithErrors"] is False                                          # nor when files could not be read: they may hold requests
    assert decided["laterIngestFromNothing"] is False                                  # an ingest that runs before anything was decided decides nothing
    assert decided["laterIngestHolds"] is True                                         # one that runs after (every minute) does not undo it
    assert decided["aRequestEndsIt"] is False                                          # and a counted request ends it


@ui_only
@pytest.mark.parametrize("page", ["cost", "efficiency", "history"])
def test_a_page_that_counts_claude_code_is_one_explanatory_card_where_there_is_none(checks: dict[str, Any], page: str) -> None:
    model = checks["noRecords"]["pages"][page]
    assert model["cls"] == "nm-pgrid" and model["top"] == ["hazard", "head", "update", "status", "problem", "stale"]
    assert [(card["key"], card["state"]) for card in model["cards"]] == [("none", "ready")]
    html = model["cards"][0]["html"]
    assert html.startswith(f'<section class="nm-card wide" aria-label="{NO_ACTIVITY}" data-card="none" data-state="ready">')
    parsed = Markup(html)
    assert parsed.find("h2")[0]["class"] == "nm-ttl" and NO_ACTIVITY in parsed.text and NO_ACTIVITY_WHY in parsed.text
    for left_out in ("data-needs", "nm-big", "nm-stat", "nm-cells", "nm-table", "nm-chart-host", "nm-toolbar", "nm-seg"):
        assert left_out not in html, left_out                                          # no figure, no chart, no window to pick
    assert checks["noRecords"]["top"][page] == {"problem": "", "stale": ""}            # and no banner about a report nobody asked for


@ui_only
def test_the_overviews_record_cards_say_so_and_the_others_stay(checks: dict[str, Any]) -> None:
    cards = {card["key"]: card for card in checks["noRecords"]["overview"]["cards"]}
    assert list(cards) == CARDS["overview"]                                            # the same eight cards, in the same places
    titles = {"cost": "API-equivalent cost, this cycle", "efficiency": "Cache &amp; thinking", "models": "Model mix"}
    for key, title in titles.items():
        html = cards[key]["html"]
        assert cards[key]["state"] == "ready" and "data-needs" not in html, key
        assert f'<h2 class="nm-ttl">{title}</h2>' in html, key                          # the frame and the title stay
        # plain text in English, as before #98 (nameInLine; #98's review): a name's span only off English
        assert html.endswith(f'<p class="nm-empty">{NO_ACTIVITY}.</p></div></section>'), key
        assert not re.search(r"nm-big|nm-mrow|nm-kpi|nm-tile|nm-chart|nm-cost|nm-cells", html), key
    for french in checks["noRecords"]["frenchOverview"]:       # off English the name keeps its span (tName)
        assert french["html"].endswith('<p class="nm-empty"><span lang="en">No <span translate="no">Claude Code</span> activity on '
                                       'this PC.</span></p></div></section>'), french["key"]
    assert [c["key"] for c in checks["noRecords"]["frenchOverview"]] == ["cost", "efficiency", "models"]
    for key in ("limit-session", "limit-weekly", "limit-scoped", "surfaces", "burn"):
        assert "No Claude Code activity" not in cards[key]["html"], key
        assert cards[key]["state"] == "ready", key
    assert [s.split(":")[0] for s in checks["noRecords"]["limits"]] == ["limit-session", "limit-weekly", "credits", "surfaces"]   # Limits is unchanged


@ui_only
def test_nothing_is_asked_for_that_there_is_nothing_to_count(checks: dict[str, Any]) -> None:
    assert checks["noRecords"]["stats"] == {"overview": ["pacing"], "limits": ["pacing"], "cost": [], "efficiency": [], "history": []}
    assert checks["records"]["stats"] == ["cost?window=cycle"]                         # with records the Cost page asks for its report as before
    failed = checks["noRecords"]["failedReport"]
    assert failed["problem"] == "" and failed["stale"] == ""                           # a report that was never wanted has not failed
    assert [s.split(":")[1] for s in failed["states"]] == ["ready"] * 8


@ui_only
def test_a_pc_with_records_or_a_first_ingest_still_running_keeps_the_pages_it_had(checks: dict[str, Any]) -> None:
    for name in ("records", "firstIngest"):
        found = checks[name]
        for page in ("overview", "cost", "efficiency", "history"):
            assert [s.split(":")[0] for s in found[page]] == CARDS[page], (name, page)
        assert {"cost:pending", "efficiency:pending", "models:pending"} <= set(found["overview"]), name       # waiting for the cost report, as before
        assert "none:ready" not in found["cost"] + found["efficiency"] + found["history"], name


# ── Top sessions ──────────────────────────────────────────────────────────────────

@ui_only
def test_the_folder_column_is_as_wide_as_the_longest_folder_name_needs(checks: dict[str, Any]) -> None:
    column = {k: int(v) for k, v in checks["folderColumn"].items()}
    assert column["short"] == 14 and column["short"] < column["usual"] < column["long"] == 40      # a share of the table, 14 to 40 %
    assert "style=\"width:' + folderPct + '%\"" in function_body(APP_CODE, "sessionsTable")


# ── The forecast of a weekly or scoped limit ──────────────────────────────────────

@ui_only
def test_the_forecast_runs_from_now_at_the_average_rate_to_the_reset_or_to_100_percent(checks: dict[str, Any]) -> None:
    forecast = checks["forecast"]
    below = forecast["below"]
    assert below["reaches"] is None and below["end"] == 40
    assert below["points"][0][1] == 10 and below["points"][1] == [forecast["reset"], 40]       # to the reset, at the report's own figure
    crossing = forecast["crossing"]
    assert crossing["reaches"] == pytest.approx(forecast["expectCross"])
    assert crossing["points"][1] == [crossing["reaches"], 100] and crossing["points"][0][0] < crossing["reaches"] < forecast["reset"]
    assert forecast["exact"]["reaches"] == forecast["reset"]                                  # 100 % exactly at the reset
    assert forecast["reached"] is None and forecast["noProjection"] is None and forecast["over"] is None


@ui_only
def test_the_forecast_line_marks_when_it_crosses_100_percent_and_agrees_with_the_card(checks: dict[str, Any]) -> None:
    card = checks["forecastCard"]
    assert card["crossingForecastDrawn"] and card["stayingForecastDrawn"]
    assert card["crossingLabel"] and card["crossingLabel"] == card["crossingClock"]            # "100% ~ <the moment>" on the chart
    assert card["crossingTip"] == f"Reaches 100% about {card['crossingLabel']} at this rate"
    assert card["crossingFacts"] == ["120.4%", card["crossingLabel"]]                         # Projected end, Limit reached
    assert card["stayingLabel"] is False and card["stayingFacts"] == ["40.0%", False]         # no crossing, no marker, no fact


# ── CI ────────────────────────────────────────────────────────────────────────────

def test_ci_runs_the_script_tests_with_node() -> None:
    """Plain `python -m pytest` skips every test that starts a process, node included, so a syntax error in
    app.js passed CI. The workflow runs this file once more with USAGE_MONITOR_UI_TESTS=1."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "USAGE_MONITOR_UI_TESTS" in text and "tests/test_webui.py" in text and "setup-node" in text
    assert "tests/test_motion.py" in text                                          # motion.js is run under node there too
    # The node step itself (not a comment) runs the three files, the dashboard's "no English left" scan among them, with
    # the switch set in that step.
    step = text[text.index("- name: Run the dashboard script tests"):]
    run_line = next(line.strip() for line in step.splitlines() if line.strip().startswith("run:"))
    assert run_line == "run: python -m pytest tests/test_webui.py tests/test_motion.py tests/test_english_left.py"
    assert "USAGE_MONITOR_UI_TESTS: '1'" in step[:step.index(run_line)]


def test_every_test_that_starts_node_is_gated_once() -> None:
    """The plain run starts no node process (#135): every test here that starts node is ui_only (USAGE_MONITOR_UI_TESTS=1), as
    this module's docstring, AGENTS.md and tests.yml's plain step have it, and no test carries the mark twice. A test starts
    node when it calls node_binary(), or a function or fixture that does, or takes such a fixture: read from the source, so a
    new fixture is held the day it lands. #108's chart test took the checks fixture without the mark, and the plain run
    started node for it. test_motion.py holds its own tests the same way (#81)."""
    functions = {fn.name: fn for fn in ast.parse(Path(__file__).read_text(encoding="utf-8")).body
                 if isinstance(fn, ast.FunctionDef)}
    fixtures = {name for name, fn in functions.items()
                if any(ast.unparse(mark).startswith("pytest.fixture") for mark in fn.decorator_list)}
    uses: dict[str, set[str]] = {}
    for name, fn in functions.items():          # what each calls by name, and the fixtures a test or a fixture takes
        uses[name] = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        if name in fixtures or name.startswith("test_"):
            uses[name] |= {arg.arg for arg in fn.args.args + fn.args.kwonlyargs} & fixtures
    starts = {"node_binary"}
    while more := {name for name, used in uses.items() if used & starts} - starts:
        starts |= more
    marks = {name: sum(isinstance(mark, ast.Name) and mark.id == "ui_only" for mark in fn.decorator_list)
             for name, fn in functions.items() if name.startswith("test_")}
    tests = sorted(starts & marks.keys())
    assert {"checks", "chart_words", "held_checks"} <= starts and len(tests) >= 250, tests
    assert {"test_scripts_parse", "test_a_chart_drawn_before_its_font_came_is_drawn_again"} <= set(tests)
    assert [name for name in tests if marks[name] != 1] == []
    assert [name for name, count in marks.items() if count > 1] == []


def test_the_test_hook_is_inert_unless_a_test_sets_it() -> None:
    code = strip_comments(APP_CODE)
    assert code.count("__USAGE_MONITOR_TEST__") == 2                                         # the guard and the hand-over
    hook = code[code.index("if (window.__USAGE_MONITOR_TEST__)"):]
    assert hook.index("return;") < hook.index("init();")                           # the page is not started under test

# ── Gates' own words (#98) ────────────────────────────────────────────────────────────────────────────────────────

LINK_CODES = ["live", "loading", "stale", "offline", "rate_limited", "no_credentials", "paused", "lost"]
ENGLISH_CATALOG: dict[str, Any] = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))


@ui_only
def test_gates_takes_its_own_words_and_the_others_never_do(checks: dict[str, Any]) -> None:
    """#98 (G2): where gates.js turned the capitals into other words (the link's states, DATA AGE, TOK / MIN), Gates now
    gets them from page.gates.*: in the header, the health box's link row, the status line under the heading and the burn
    rate's unit. Nostromo and Night City get the header's words and never one of Gates'. A French page with no
    translation shows the English of its look, marked lang="en"."""
    en = ENGLISH_CATALOG
    words = checks["gatesWords"]
    gates_only = {en[k] for k in en if k.startswith("page.gates.") and en[k] not in
                  {en[j] for j in en if j.startswith(("header.", "nav.", "overview.burn."))}}
    assert gates_only >= {"Connecting", "Sign-in needed", "Offline", "Not signed in", "No connection", "Tokens / min"}
    for look in ("gates", "frenchGates", "nostromo", "nightCity", "frenchNostromo"):
        gates = look.endswith(("gates", "Gates"))
        mark = "en" if look.startswith("french") else None
        for code in LINK_CODES:
            shown = words[look][code]
            header = en["page.gates.link." + code] if gates else en["header.link." + code]
            health = header if gates or code != "live" else en["nav.health.live"]
            assert (shown["uplink"], shown["uplinkLang"], shown["link"], shown["linkLang"]) == (header, mark, health, mark), (look, code)
            template = en["page.gates.age"] if gates else en["header.age"]
            if mark:                                                     # French writes the unit its own way
                lead, tail = template.split("{age}")
                assert shown["age"].startswith(lead) and shown["age"].endswith(tail), (look, code, shown["age"])
            else:
                assert shown["age"] == template.replace("{age}", "12 s"), (look, code, shown["age"])
            assert shown["ageLang"] == mark and shown["unit"] == [' lang="en"' if mark else None,
                                                                   en["page.gates.burn.unit" if gates else "overview.burn.unit"]]
            if code in ("loading", "offline", "rate_limited", "paused", "stale"):
                heading = re.search(r'<b( lang="en")?>([^<]*)</b>', shown["banner"])
                assert heading and heading.group(2) == header and (heading.group(1) or None) == (' lang="en"' if mark else None), (look, code)
            if not gates:
                assert not any(text in json.dumps(shown, ensure_ascii=False) for text in gates_only), (look, code)
        before = words[look]["none"]
        assert (before["uplink"], before["age"], before["link"]) == (
            en["page.gates.link.loading" if gates else "header.link.loading"], en["page.gates.age_none" if gates else "header.age_none"], "--")


@ui_only
def test_gates_says_the_burn_rates_cost_an_hour_its_own_way_before_there_is_a_rate(checks: dict[str, Any]) -> None:
    """#98: with no burn rate the card's cost an hour is "-- / hour"; gates.js made "-- / Hour" of today's capitals (its
    sentence case raises the first word after the dashes), so Gates has its own words for it. With a rate it is the same
    line in every look."""
    en, words = ENGLISH_CATALOG, checks["gatesWords"]
    for look in ("gates", "frenchGates", "nostromo", "nightCity", "frenchNostromo"):
        mark = ' lang="en"' if look.startswith("french") else None
        none = en["page.gates.burn.per_hour_none"] if look.lower().endswith("gates") else en["overview.burn.per_hour"].replace("{amount}", "--")
        assert words[look]["none"]["hour"] == [mark, none], look
        assert words[look]["live"]["hour"][0] == mark and words[look]["live"]["hour"][1].endswith(" / hour"), look
    assert en["page.gates.burn.per_hour_none"] == "-- / Hour"


# ── Starbase's hooks (#66) ──────────────────────────────────────────────────────────────────────────────────────
# What the page carries for Starbase's four variants to draw (tests/webui_checks.js's starbaseHooks): the header's link word
# and #uplink's data-status, a limit card's severity word, a percent's sign as an element of its own, the daily chart's sizes
# from its host, the words sheet's short title and the usage guard's mark. The shipped looks get none of it but the
# data-status, which none of their sheets reads. Overseer (#80) takes the header's word, the severity word and the percent's
# sign in its own words, and no guard mark: the check holds it in one of its five colours, which write one markup (#82).

STARBASE_VARIANTS = ("federation", "empire", "republic", "dominion")
SHIPPED_LOOKS = ("nostromo", "night_city", "gates")
OVERSEER_LOOK = "overseer"
# the check's pages, each with the language of its own catalog: English, French and Turkish with theirs, and a French page
# whose catalog has none of the words (English stands in, marked lang="en")
HOOK_PAGES = {"en": "en", "fr": "fr", "tr": "tr", "frNone": None}
HOOK_LOCALES = {"en": ("en", "en-US"), "fr": ("fr", "fr-FR"), "tr": ("tr", "tr-TR"), "frNone": ("fr", "fr-FR")}
HOOK_CATALOGS = {language: json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8")) for language in ("en", "fr", "tr")}
NO_GUARD = [None, None, None, None, ["uplink", "data-age", "refresh"]]


def hook_word(page: str, key: str, **values: str) -> tuple[str, str | None]:
    """A catalog word as a page of the hooks' check shows it: its text, and its element's lang ("en" while English stands in
    on another language's page)."""
    language = HOOK_PAGES[page]
    own = HOOK_CATALOGS[language] if language else {}
    text, lang = (own[key], None) if key in own else (ENGLISH_CATALOG[key], None if page == "en" else "en")
    for name, value in values.items():
        text = text.replace("{" + name + "}", value)
    return text, lang


def starbase_key(variant: str, name: str) -> str:
    """The key of a Starbase word in a variant, as the skin's Words picks it (render/skins/starbase/common.py): the variant's
    own, widget.starbase.<variant>.<name>, where en.json has one, else the shared widget.starbase.<name>."""
    own = f"widget.starbase.{variant}.{name}"
    return own if own in ENGLISH_CATALOG else f"widget.starbase.{name}"


def test_starbases_words_on_the_page_are_the_widgets_as_its_skin_picks_them() -> None:
    """#66: app.js's STARBASE_WORDS holds, for each word the page says in Starbase (the link's seven states, the two
    severities, the cap a held card reached (#128), the guard's three), the key the skin's Words picks in each variant: the
    variant's own where en.json has one, else the shared one (the table's ""). Each key is a literal (the catalog check reads
    it), and every variant key of those words that en.json has is in the table, so a word the catalog gains for a variant is
    not left unsaid on the page."""
    block = re.search(r"var STARBASE_WORDS = \{(.*?)\n  \};", APP_CODE, re.S).group(1)
    table = {name: {quoted or bare: key for quoted, bare, key in
                    re.findall(r'(?:"(\w*)"|(\w+)): function \([^)]*\) \{ return tLine\("([^"]+)"', body)}
             for name, body in re.findall(r'"([a-z_.]+)": \{(.*?)\n    \}', block, re.S)}
    names = [f"status.{code}" for code in ("live", "stale", "offline", "paused", "rate_limited", "no_credentials", "loading")] + [
        "severity.warning", "severity.critical", "cap.tag", "guard.mark", "guard.hold", "guard.hold_for"]
    assert list(table) == names
    assert re.search(r'var STARBASE_VARIANTS = \["federation", "empire", "republic", "dominion"\];', APP_CODE)
    for name, words in table.items():
        assert set(words) <= {"", *STARBASE_VARIANTS}, name
        for variant in STARBASE_VARIANTS:
            assert words.get(variant, words.get("")) == starbase_key(variant, name), (name, variant)
        assert ("" in words) == any(variant not in words for variant in STARBASE_VARIANTS), name
        assert all(key in ENGLISH_CATALOG and isinstance(ENGLISH_CATALOG[key], str) for key in words.values()), name
    own = {key for key in ENGLISH_CATALOG if re.fullmatch(r"widget\.starbase\.(federation|empire|republic|dominion)\."
                                                           r"(status\.\w+|severity\.\w+|cap\.tag|guard\.(mark|hold|hold_for))", key)}
    assert own == {key for words in table.values() for variant, key in words.items() if variant}


@ui_only
def test_starbase_says_the_widgets_link_word_and_every_look_marks_the_links_state(checks: dict[str, Any]) -> None:
    """#66, hooks 1 and 2: in Starbase the header's link word (#uplink-text, its own text through writeLine, so it is
    translated and read aloud) is the widget's status word in the variant's words, for each of the seven states; the page's
    own "lost" says the offline word, and a state the page does not know the loading word, as before. The health box keeps
    its own row words (the other looks' and Starbase's are the same). #uplink carries data-status in every look: the state
    whose word the header shows, from the first chrome on. The shipped looks' words are as before (Gates' its own).
    Overseer (#80; #82 holds it here) says the widget's word too, and its health box's LINK cell says the same word: on
    French and Turkish pages in theirs, and marked lang="en" where English stands in."""
    hooks = checks["starbaseHooks"]
    got = hooks["header"]
    assert hooks["looks"] == [*SHIPPED_LOOKS, *STARBASE_VARIANTS, OVERSEER_LOOK]
    status = {"lost": "offline", "made_up": "loading", "none": "loading"}
    for page in HOOK_PAGES:
        for look in (*SHIPPED_LOOKS, *STARBASE_VARIANTS, OVERSEER_LOOK):
            seen = got[page][look]
            for code in (*LINK_CODES, "made_up", "none"):
                text, lang, data_status, health, guard = seen[code]
                assert data_status == status.get(code, code) and guard is None, (page, look, code)
                if look in STARBASE_VARIANTS:
                    assert (text, lang) == hook_word(page, starbase_key(look, "status." + status.get(code, code))), (page, look, code)
                    assert health == got[page]["nostromo"][code][3], (page, look, code)
                elif look == OVERSEER_LOOK:
                    assert (text, lang) == hook_word(page, "widget.overseer.status." + status.get(code, code)), (page, look, code)
                    assert health == (got[page]["nostromo"][code][3] if code == "none" else text), (page, look, code)
                else:
                    word = ("page.gates.link." if look == "gates" else "header.link.") + (code if code in LINK_CODES else "loading")
                    assert (text, lang) == hook_word(page, word), (page, look, code)
            word = starbase_key(look, "status.loading") if look in STARBASE_VARIANTS else "widget.overseer.status.loading" if (
                look == OVERSEER_LOOK) else "page.gates.link.loading" if look == "gates" else "header.link.loading"
            assert seen["first"] == [*hook_word(page, word), "loading"], (page, look)
    en = got["en"]
    assert [en[look]["live"][0] for look in STARBASE_VARIANTS] == ["ONLINE", "TRACKING", "LINKED", "ACTIVE"]
    assert [en[look]["lost"][0] for look in STARBASE_VARIANTS] == ["OFFLINE", "NO LINK", "NO LINK", "NO LINK"]
    assert [en[look]["paused"][0] for look in STARBASE_VARIANTS] == ["PAUSED", "PAUSED", "SUSPENDED", "PAUSED"]
    assert en["federation"]["live"][3] == "Live" and en["federation"]["lost"][3] == en["nostromo"]["lost"][0]


@ui_only
def test_starbase_limit_cards_say_their_severity_and_set_the_percent_sign_apart(checks: dict[str, Any]) -> None:
    """#66, hooks 3 and 4. A warned or critical limit card, on the Overview (limitCard) and on Limits (pacingCard), shows its
    severity word in Starbase right after its title: <span class="nm-sev">, the widget's word in the variant's words, with
    the line's lang; none for a normal card and never Night City's screen-reader word (.nm-sr.nm-sev). The card's name is
    the same in every look: the word is the card's own text, read in its place after the title, not said twice. A limit
    card's figure and the cache card's two percents carry the sign as <small>%</small> in Starbase, where the locale writes
    it (after the digits, after French's no-break space, before Turkish's digits); their text is the locale's percent. The
    shipped looks' cards have neither: their head is the title, the meta and sevWord's word, their figures the text. Overseer
    (#80; #82 holds it here) does as Starbase does, the word its plate's: the widget's WARNING and CRITICAL in the page's
    language."""
    got = checks["starbaseHooks"]["cards"]
    for page in HOOK_PAGES:
        for look in (*SHIPPED_LOOKS, *STARBASE_VARIANTS, OVERSEER_LOOK):
            seen = got[page][look]
            fmt = seen["fmt"]                                        # 47 %, 94.8 % and 20 % as the locale writes them
            starbase = look in (*STARBASE_VARIANTS, OVERSEER_LOOK)   # a look that shows the severity word and the sign apart
            for severity in ("normal", "warning", "critical"):
                card = seen[severity]
                assert card["label"] == got[page]["nostromo"][severity]["label"], (page, look, severity)
                for head, big in ((card["head"], card["big"]), (card["pacingHead"], card["pacingBig"])):
                    assert "<small>" not in head and "nm-sr" not in big, (page, look)
                    if starbase:
                        shown = re.fullmatch(r'<span class="nm-tag"[^>]*>[^<]*</span>(?:<span class="nm-sev"( lang="en")?>([^<]*)</span>)?'
                                             r'<span class="nm-meta-t"[^>]*>[^<]*</span>', head)
                        assert shown, (page, look, severity, head)
                        key = "widget.overseer.severity." + severity if look == OVERSEER_LOOK else starbase_key(look, "severity." + severity)
                        word = None if severity == "normal" else hook_word(page, key)
                        assert (None if shown.group(2) is None else (shown.group(2), "en" if shown.group(1) else None)) == word, (page, look)
                        assert big.count("<small>%</small>") == 1 and big.replace("<small>%</small>", "%") == fmt[0], (page, look, big)
                    else:
                        assert re.fullmatch(r'<span class="nm-tag"[^>]*>[^<]*</span><span class="nm-meta-t"[^>]*>[^<]*</span>'
                                            r'(<span class="nm-sr nm-sev" lang="en">[^<]*</span>)?', head), (page, look, head)
                        assert big == fmt[0], (page, look, big)
            if starbase:
                assert [figure.replace("<small>%</small>", "%") for figure in seen["cache"]] == fmt[1:], (page, look)
                assert all(figure.count("<small>%</small>") == 1 for figure in seen["cache"]), (page, look)
            else:
                assert seen["cache"] == fmt[1:], (page, look)
            assert seen["cacheNone"] == ["--", "--"]
    assert got["en"]["federation"]["warning"]["big"] == "47<small>%</small>"
    assert got["fr"]["federation"]["warning"]["big"] in ("47 <small>%</small>", "47 <small>%</small>")
    assert got["tr"]["federation"]["warning"]["big"] == "<small>%</small>47"
    assert got["en"]["empire"]["critical"]["head"].count('<span class="nm-sev">DANGER</span>') == 1
    assert '<span class="nm-sev" lang="en">CAUTION</span>' in got["frNone"]["federation"]["warning"]["head"]
    assert got["en"][OVERSEER_LOOK]["critical"]["head"].count('<span class="nm-sev">CRITICAL</span>') == 1
    assert got["tr"][OVERSEER_LOOK]["warning"]["big"] == "<small>%</small>47"
    assert '<span class="nm-sev" lang="en">WARNING</span>' in got["frNone"][OVERSEER_LOOK]["warning"]["pacingHead"]


@ui_only
def test_the_daily_chart_takes_its_height_and_gutter_from_its_host(checks: dict[str, Any]) -> None:
    """#66, hook 5: the Overview's daily chart takes its height and its right gutter from --chart-daily-h and
    --chart-daily-gutter on its host (.nm-daily), read from the host's computed style as charts.js reads --chart-pips, each a
    plain px length, else 132 and 68 as before: a host that sets neither (every shipped look) draws the chart as it was, the
    average's label in the gutter. A gutter of 0 drops the label and its room: the average's line runs the chart's width
    (the chart's name still says the average). A gutter narrower than the label still makes room for it, as before.
    hydrateCharts draws the chart again when its host's sizes change, and not when nothing did. Overseer's sheet (#80) sets
    both on the host: its daily chart 128 px high, with no gutter (#82 holds it here)."""
    got = checks["starbaseHooks"]["charts"]
    assert got["sizes"] == {"height": ["--chart-daily-h", 132], "gutter": ["--chart-daily-gutter", 68]}
    for look in (*SHIPPED_LOOKS, *STARBASE_VARIANTS, OVERSEER_LOOK):
        seen = got["looks"][look]
        assert seen["same"] is True and seen["defaults"]["viewBox"] == "0 0 600 132" and seen["defaults"]["line"] == "532", look
        avg = seen["defaults"]["texts"][0]
        assert avg.casefold().startswith("avg"), look
        assert seen["tall"] == {"viewBox": "0 0 600 180", "texts": seen["defaults"]["texts"][1:], "line": "600"}, look
        assert seen["narrow"]["viewBox"] == "0 0 600 132" and seen["narrow"]["texts"][0] == avg and 532 < float(seen["narrow"]["line"]) < 576, look
    default = {"values": {"height": 132, "gutter": 68}, "key": "|132|68"}
    assert got["read"] == [default, {"values": {"height": 180, "gutter": 0}, "key": "|180|0"},
                           {"values": {"height": 96, "gutter": 24.5}, "key": "|96|24.5"}, default, default, default,
                           {"values": {}, "key": ""}]
    assert got["hydrate"] == [[1, "0 0 600 132"], [1, "0 0 600 132"], [2, "0 0 600 200"], [3, "0 0 600 200"]]
    for theme_id in SHIPPED_LOOKS:
        assert "--chart-daily" not in THEME_CSS[theme_id] + read(f"themes/{theme_id}.motion.css"), theme_id
    daily = [css_node("html", data_theme="overseer"), css_node("div.nm-daily")]
    assert (ov_sheet().value(daily, "--chart-daily-h"), ov_sheet().value(daily, "--chart-daily-gutter")) == ("128", "0")


@ui_only
def test_starbase_marks_the_usage_guard_in_its_header_from_the_state(checks: dict[str, Any]) -> None:
    """#66, hook 7: the state the page polls carries the usage guard (state.guard: armed or holding, and when it resumes), so
    Starbase's header marks it with no request of its own: #screen's data-guard ("armed" or "holding") and #guard-mark, a
    span after the data age, before Refresh, that holds the words as its own text: GUARD while armed, HOLD and the time left
    while it holds (HOLD alone with no resume time), in the variant's words (Republic's HOLD · 2H 14M), the time as the
    widgets write it. A hold shows while the link is down (it is not old); there is none while the guard is off or missing,
    or with no usage reading (as the widgets: render/model.py's _guard_mark). The mark goes when the guard does. The shipped
    looks get neither, nor does Overseer (#80: its figures draw no guard on the dashboard; #82 holds it here)."""
    got = checks["starbaseHooks"]["guard"]
    with_mark = ["uplink", "data-age", "guard-mark", "refresh"]
    for page in HOOK_PAGES:
        locale = locale_of(*HOOK_LOCALES[page])
        for look in (*SHIPPED_LOOKS, OVERSEER_LOOK):
            assert all(seen == NO_GUARD for seen in got[page][look].values()), (page, look)
        for look in STARBASE_VARIANTS:
            seen = got[page][look]

            def shown(state: str, name: str, seconds: int | None = None) -> list[Any]:
                values = {} if seconds is None else {"countdown": widget_model.format_countdown(seconds, locale)}
                text, lang = hook_word(page, starbase_key(look, name), **values)                         # noqa: B023
                return [state, text, state, lang, with_mark]

            assert seen["armed"] == seen["again"] == shown("armed", "guard.mark"), (page, look)
            assert seen["holding"] == seen["holdStale"] == shown("holding", "guard.hold_for", 2 * 3600 + 14 * 60 + 30), (page, look)
            assert seen["days"] == shown("holding", "guard.hold_for", 2 * 86400 + 3 * 3600 + 30), (page, look)
            assert seen["soon"] == shown("holding", "guard.hold_for", 20), (page, look)
            assert seen["holdNoResume"] == shown("holding", "guard.hold"), (page, look)
            for name in ("off", "holdNoReading", "missing", "offAgain"):
                assert seen[name] == NO_GUARD, (page, look, name)
    assert got["en"]["federation"]["holding"][1] == "HOLD 2H 14M" and got["en"]["republic"]["holding"][1] == "HOLD · 2H 14M"


@ui_only
def test_the_guards_countdown_is_the_widgets(checks: dict[str, Any]) -> None:
    """#66: the time left in Starbase's guard mark (countdownWords) is render/model.py's format_countdown in every tag: 2D 3H,
    2H 14M, 9M and <1M in English and the pseudo-locale, CLDR's narrow units in capitals elsewhere (2J 3H, Turkish's reader's
    3SA 27DK), no zero tail, and <1M under a minute or past the time."""
    got = checks["starbaseHooks"]["countdown"]
    seconds = (183600, 172800, 12420, 3600, 1620, 60, 59, 30, -5)
    for name, language, tag in (("en", "en", "en-US"), ("pseudo", i18n.PSEUDO, "en-US"), ("frFR", "fr", "fr-FR"),
                                ("esES", "es", "es-ES"), ("trTR", "tr", "tr-TR")):
        assert got[name] == [widget_model.format_countdown(s, locale_of(language, tag)) for s in seconds], name
    assert got["en"][:5] == ["2D 3H", "2D", "3H 27M", "1H", "27M"] and got["en"][-1] == "<1M"


def test_starbases_stale_rule_reaches_every_limit_card_by_a_hook_no_shipped_look_reads() -> None:
    """#66, hook 8: with no sign-in the Overview's limit cards wait for a first reading (emptyLimitCard: no data-limit), so
    Starbase's stale rule reaches every limit's card by the page's card keys too, [data-card^="limit-"]: limit-session,
    limit-weekly, limit-scoped (the Overview), limit-scoped-<n> and limit-none (Limits), and no other card's key starts so.
    The usage service's whole area goes grey with the week's split and the credits. The card keys are the page's markup as
    it was (Nostromo already lays its Overview out by them), so the hook changes no markup. No shipped look's sheet reads
    #uplink's data-status, #screen's data-guard, #guard-mark or the daily chart's sizes, so none of them changes."""
    keys = set(re.findall(r'cardPart\("(limit-[\w-]*)"', APP_CODE))
    assert keys == {"limit-session", "limit-weekly", "limit-scoped", "limit-scoped-", "limit-none"}
    others = set(re.findall(r'(?:cardPart\(|key: )"([\w-]+)"', APP_CODE)) - keys       # the other cards' keys (and the pages')
    assert others and not any(key.startswith("limit-") for key in others)
    stale = re.search(r"html \.nm-screen\.is-stale :is\(([^)]*)\),\n", THEME_CSS["starbase"])
    assert stale and '[data-card^="limit-"]' in stale.group(1) and "[data-limit]" in stale.group(1)
    for theme_id in SHIPPED_LOOKS:
        sheets = THEME_CSS[theme_id] + read(f"themes/{theme_id}.motion.css")
        for hook in ("data-status", "data-guard", "guard-mark", "--chart-daily"):
            assert hook not in sheets, (theme_id, hook)
    assert "data-status" not in read("motion.css") and "data-guard" not in read("motion.css")


def test_starbases_sheet_shows_its_severity_word_and_leaves_the_percent_sign_to_the_variants() -> None:
    """#66, hooks 3 and 4 in the shared part: Night City's screen-reader word stays hidden (.nm-sev), the limit card's own
    word (.nm-sev without .nm-sr) shows as a plate in the severity's colour, and a figure's <small> sign keeps the figure's
    face, size and colour until a variant sets its own."""
    css = THEME_CSS["starbase"]
    assert ".nm-sev { display: none; }" in css
    assert re.search(r"\.nm-card-t > \.nm-sev:not\(\.nm-sr\) \{ display: block;[^}]*background: var\(--sb-warn\); color: var\(--sb-ink\);", css)
    assert ".nm-card.is-crit > .nm-card-in > .nm-card-t > .nm-sev:not(.nm-sr) { background: var(--sb-alert); }" in css
    assert ".nm-big > small { font: inherit; color: inherit; }" in css


# ── The banners', Overview's and Limits' words (#98) ─────────────────────────────────────────────────────────────

# What ui/server.py answers the statistics routes with: each text the page compares to tell two reasons of one status apart
SERVER_CODE = (Path(__file__).resolve().parent.parent / "usage_monitor" / "ui" / "server.py").read_text(encoding="utf-8")


def test_the_reason_texts_the_page_compares_are_the_servers() -> None:
    """#98: statReason tells a report's reasons apart by the answer's status and, within a status, by the monitor's text,
    compared whole. Each text in app.js's table, with its status, is one ui/server.py answers: a change on either side fails
    here, not silently on the page (where the reason would be the monitor's English text as it came, never the catalog's)."""
    table = re.search(r"var STAT_ERRORS = \{(.*?)\};", APP_CODE, re.S).group(1)
    texts = dict(re.findall(r'(\w+): "([^"]+)"', table))
    statuses = {code: int(status) for code, status in re.findall(r"(\w+): (\d{3})", re.search(
        r"var STAT_ERROR_STATUS = \{(.*?)\};", APP_CODE, re.S).group(1))}
    assert set(texts) == set(statuses) == {"unavailable", "busy", "closed", "internal", "token"}
    for code, text in texts.items():
        status = statuses[code]
        raised = f'_HttpError({status}, "{text}")' in SERVER_CODE
        sent = f'self._send_json(req, {status}, {{"error": "{text}"}})' in SERVER_CODE
        assert raised or sent, (code, status, text)
    # and they are the catalog's English for those reasons (#97's rule: every answer the monitor gives reads as before)
    assert all(ENGLISH_CATALOG["stats.reason." + code] == text for code, text in texts.items())


@ui_only
def test_each_stats_answer_is_worded_by_its_status(checks: dict[str, Any]) -> None:
    """#98: a failed report's reason in the banners and the problem lines is the catalog's when the page knows it: chosen by
    the answer's status (and the monitor's text where a status has two reasons). Any other text the monitor sends (a query it
    refused, an unknown report, a 500 or 503 with another text) is shown as it came, escaped, as English always showed it;
    "HTTP {status}" names only an answer with no text. So English reads as it did before #98 for every answer. On a French
    page the reason is French where the catalog has it, else English's, and the monitor's own text, marked lang="en", inside
    the French sentence."""
    reasons = checks["stageB"]["reasons"]
    codes = {name: found["code"] for name, found in reasons.items()}
    assert codes == {"lost": "lost", "token": "token", "token_blank": "http", "unavailable": "unavailable", "internal": "internal",
                     "internal_blank": "http", "internal_other": "sent", "busy": "busy", "closed": "closed", "busy_other": "sent",
                     "bad_gateway": "http", "query": "sent", "unknown_report": "sent", "wrong_status": "sent", "markup": "sent"}
    said = {"lost": "the dashboard lost its link", "token": "missing or wrong token", "token_blank": "HTTP 401",
            "unavailable": "statistics are not available", "internal": "internal error", "internal_blank": "HTTP 500",
            "internal_other": "database is locked", "busy": "statistics are not available right now",
            "closed": "the statistics database could not be opened", "busy_other": "the disk is on fire", "bad_gateway": "HTTP 502",
            "query": "invalid days: expected a whole number from 7 to 800", "unknown_report": "unknown report",
            "wrong_status": "internal error", "markup": "unknown parameter: &lt;b&gt;&amp;x"}
    sent = {name for name, code in codes.items() if code == "sent"}
    for name, found in reasons.items():
        assert found["stale"] == ('<div class="nm-msg" role="status"><b>Statistics old</b>The latest refresh failed ('
                                  f"{said[name]}). These figures are from 3 m ago.</div>"), name
        problem = re.sub(r"^.*</b>", "", found["problem"])[:-len("</div>")]
        status = {"unavailable": 501, "busy": 503, "closed": 503, "busy_other": 503, "wrong_status": 503}.get(name)
        assert problem == {501: ENGLISH_CATALOG["stats.problem.unavailable"], 503: ENGLISH_CATALOG["stats.problem.not_ready"]}.get(
            status, f"Statistics could not be loaded ({said[name]}). Trying again shortly."), name
        french = found["frenchStale"]
        assert french.startswith('<div class="nm-msg" role="status"><b lang="en">Statistics old</b>OLD-FR ('), name
        assert ("(BUSY-FR)" in french) == (name == "busy") and (f'(<span lang="en">{said[name]}</span>)' in french) == (name != "busy"), name
        if name in sent:          # the monitor's text, marked on its own: the sentence around it is the French catalog's
            assert f'FAILED-FR (<span lang="en">{said[name]}</span>)' in found["frenchProblem"] or status in (501, 503), name
    assert reasons["internal"]["frenchProblem"].endswith('FAILED-FR (<span lang="en">internal error</span>)</div>')
    assert "<b>&x" not in reasons["markup"]["problem"] + reasons["markup"]["stale"] + reasons["markup"]["frenchStale"]


@ui_only
def test_a_time_left_inside_a_sentence_is_in_lower_case(checks: dict[str, Any]) -> None:
    """#98: inside a sentence ("In {time}") the time left is written as a sentence writes it (English "3 h 27 m", CLDR's
    units as they are elsewhere), so Nostromo and Night City set it in capitals with the words around it and Gates shows it
    as written; alone (a badge, the facts' value) it keeps today's form in the default look (Gates writes the sentence's
    units there, #101: "Now" with its first letter raised). Under a minute it is format.now: "now" and "NOW"."""
    remain = checks["stageB"]["remain"]
    assert remain["en"] == {"sentence": ["3 h 27 m", "2 d 3 h", "59 m", "now", "now"], "badge": ["3 H 27 M", "2 D 3 H", "59 M", "NOW", "NOW"]}
    fr = remain["fr"]
    assert fr["sentence"][1] == "maintenant" and fr["badge"][1] == "MAINTENANT"
    assert fr["badge"][0] == casing.upper(fr["sentence"][0], "fr") != fr["sentence"][0]
    assert "<span>In 3 h 27 m</span>" in remain["card"]                                # the card's fact takes the sentence's form


@ui_only
def test_the_daily_tips_count_requests_with_the_languages_plural(checks: dict[str, Any]) -> None:
    """#98: a column's tip counts its requests with the plural form of the language the tip's words came from (the page's
    CLDR rules): French counts 0 and 1 as one, Spanish only 1, English only 1."""
    tips = checks["stageB"]["tips"]                                   # the last three days, whatever today is
    assert all(re.match(r"[A-Z]{3}, [A-Z]{3} \d{1,2}: ", tip) for tip in tips["en"]), tips["en"]
    assert [tip.split(": ", 1)[1] for tip in tips["en"]] == ["$1.50 API-equivalent, 0 requests", "$1.50 API-equivalent, 1 request",
                                                            "$1.50 API-equivalent, 2 requests"]
    assert [tip.split()[-1] for tip in tips["fr"]] == ["R-ONE", "R-ONE", "R-OTHER"]
    assert [tip.split()[-1] for tip in tips["es"]] == ["R-OTHER", "R-ONE", "R-OTHER"]


@ui_only
def test_english_limit_tags_are_the_limits_own_and_other_languages_name_the_kind(checks: dict[str, Any]) -> None:
    """#98: in English a limit's tag is its own label, the identity string the data layer gives (#90), as a name, and the
    pacing card's aria-label keeps it, capitals and all. Another language names the limit from its kind and scope (the
    widgets' rule, #93): "{name} weekly" with the scope as the usage API names it, the scoped placeholder "Scoped", and a
    kind it has no words for keeps the label. A name's element is marked translate="no" there; English keeps its markup.
    Outside English the Overview card's meta carries its whole text in a title and the card a name (#98's owner question 1);
    in English the meta's title alone (Chris on #98, 2026-11-27)."""
    tags = checks["stageB"]["tags"]
    en = {name: (tag["text"], tag["lang"], tag.get("name", False)) for name, tag in tags["en"].items()}
    assert en == {"scoped": ("FABLE WEEKLY", "", True), "surface": ("CLAUDE_CODE WEEKLY", "", True), "unnamed": ("WEEKLY SCOPED", "", True),
                  "pending": ("SCOPED", "", True), "session": ("SESSION", "", True), "unlabelled": ("Session", "en", False),
                  "weekly": ("WEEKLY", "", True), "other": ("MONTHLY THING", "", True), "otherBare": ("MONTHLY THING", "", True)}
    fr = {name: (tag["text"], tag["lang"], tag.get("name", False)) for name, tag in tags["fr"].items()}
    assert fr == {"scoped": ("Fable HEBDO-FR", "fr", False), "surface": ("claude_code HEBDO-FR", "fr", False),
                  "unnamed": ("Weekly scoped", "en", False), "pending": ("Scoped", "en", False), "session": ("SESSION-FR", "fr", False),
                  "unlabelled": ("SESSION-FR", "fr", False), "weekly": ("Weekly", "en", False), "other": ("MONTHLY THING", "", True),
                  "otherBare": ("MONTHLY THING", "", True)}
    markup = checks["stageB"]["tagMarkup"]
    assert '<span class="nm-tag">FABLE WEEKLY</span><span class="nm-meta-t" title="7-day window">7-day window</span>' in markup["en"]
    assert '<span class="nm-tag">Fable HEBDO-FR</span><span class="nm-meta-t" lang="en" title="7-day window">7-day window</span>' in markup["fr"]
    assert markup["fr"].startswith('<section class="nm-card" data-limit="weekly_scoped" aria-label="Fable HEBDO-FR, 7-day window, ')
    assert '<span class="nm-tag" lang="en">Weekly</span>' in markup["frWeekly"]
    assert 'aria-label="SESSION"' in markup["pacingEn"] and '<span class="nm-tag">SESSION</span>' in markup["pacingEn"]
    assert 'aria-label="SESSION-FR"' in markup["pacingFr"]
    assert "translate=" not in markup["en"] + markup["pacingEn"]


@ui_only
def test_an_unknown_plan_is_worded_by_the_page(checks: dict[str, Any]) -> None:
    """#90's hand-off, done here: a plan whose sign-in names no subscription keeps "Unknown plan" in the data layer's name;
    the page shows plan.unknown in its place (English as before, another language its own words). A plan with a
    subscription keeps its name, and a plan with no name the cost card's fallback. plan.unknown is the catalog's word, not
    a name: never translate="no", and marked with its language where it is not the plan line's (#98's review). In English
    the cost card's plan line is plain text, as before #98: a plan's own name too."""
    plan = checks["stageB"]["plan"]
    assert plan["words"] == ["Unknown plan", "Forfait inconnu", "Max 5x", None, "", "Team"]
    assert plan["unknown"] == [True, False, False, False]
    assert "<span>UNKNOWN PLAN · $50 / month</span>" in plan["en"]
    assert "<span>MAX 5X · $50 / month</span>" in plan["named"]["en"]
    assert "translate=" not in plan["en"] + plan["named"]["en"]
    assert '<span lang="en"><span lang="fr">FORFAIT INCONNU</span> · 50' in plan["fr"] and "Unknown plan" not in plan["fr"]
    assert '<span><span lang="en">UNKNOWN PLAN</span> - 50' in plan["partial"]          # an English word inside a French line
    assert '<span translate="no">MAX 5X</span>' in plan["named"]["fr"]          # a name is marked as one off English
    assert 'translate="no">FORFAIT' not in plan["fr"] and 'translate="no">UNKNOWN' not in plan["partial"]
    assert "1 cell = 1 month of Forfait inconnu plan" in plan["fr"]          # ratio.note, plain text (the Cost page escapes it)


@ui_only
def test_the_overviews_cut_lines_keep_their_whole_text_outside_english(checks: dict[str, Any]) -> None:
    """#98's owner question 1, as decided: outside English the Overview once cut a limit card's pace chip and a card's meta with
    an ellipsis (designed cuts; since #118 a meta moves under its title, and since #117 the chip has its room: the markup is
    unchanged). Each keeps its whole text in
    the element, in its title, and in the card's name (aria-label: overview.card.name, overview.card.name_chip for a limit
    card). Every Overview card subtitle carries its
    whole text in a title in English too (Chris on #98, 2026-11-27: a cut subtitle can be read), the cost card's daily
    chart's too; otherwise English keeps its markup: no title on a chip, no name on a limit card, each other card named by
    its title as before."""
    def opening(markup: str) -> str:
        return re.match(r"<section[^>]*>", markup).group(0)

    def name(markup: str) -> str:
        return unescape(re.search(r' aria-label="([^"]*)"', opening(markup)).group(1))

    english = checks["q1"]["en"]
    for card, markup in english.items():
        metas = [(attrs, text) for attrs, text in re.findall(r'<span class="nm-meta-t"([^>]*)>([^<]*)</span>', markup) if text != "&nbsp;"]
        assert metas, card
        for attrs, text in metas:
            title = re.search(r' title="([^"]*)"', attrs)
            assert title and unescape(title.group(1)) == unescape(text), (card, attrs, text)
        assert not re.search(r'class="nm-chip[^"]*"[^>]*title=', markup), card
    assert "aria-label" not in opening(english["limit"]) and "aria-label" not in opening(english["empty"])
    assert [name(english[card]) for card in ("cost", "efficiency", "models", "surfaces")] == [
        ENGLISH_CATALOG["overview.cost.title"], ENGLISH_CATALOG["overview.efficiency.label"], ENGLISH_CATALOG["overview.models.title"],
        ENGLISH_CATALOG["overview.surfaces.title"]]
    french = checks["q1"]["fr"]
    for card, markup in french.items():
        attrs, text = re.search(r'<span class="nm-meta-t"([^>]*)>([^<]*)</span>', markup).groups()
        title = re.search(r' title="([^"]*)"', attrs)
        assert title and unescape(title.group(1)) == unescape(text), card
        assert unescape(text) in name(markup), card
    attrs, word = re.search(r'<span class="nm-chip[^"]*"([^>]*)>([^<]*)</span>', french["limit"]).groups()
    assert word == "sous le rythme" and f' title="{word}"' in attrs
    assert name(french["limit"]) == "Session, fen\u00eatre de 5 heures, sous le rythme"     # name_chip, English's form behind it
    assert name(french["surfaces"]) == "Where the week went : part, 7 jours"           # the page's own overview.card.name
    assert name(french["efficiency"]) == "Cache and thinking : this cycle"


@ui_only
def test_the_pacing_cards_hidden_texts_are_in_the_pages_words_and_formats(checks: dict[str, Any]) -> None:
    """#98's critic 14: until the pacing report answers, a card holds a hidden sentence as long as the one it waits for. It is
    the catalog's sentence in the page's formats: the clock of noon (English 12:00 PM, French 12:00) and the language's 00.0."""
    pending = checks["stageB"]["pending"]
    en = ENGLISH_CATALOG
    assert [s["text"] for s in pending["en"]] == [en["limits.story.session.pending"].replace("{time}", "12:00 PM"),
                                                  en["limits.story.weekly.behind"]["other"].replace("{count}", "00.0")]
    assert [s["text"] for s in pending["fr"]] == [en["limits.story.session.pending"].replace("{time}", "12:00"),
                                                  en["limits.story.weekly.behind"]["other"].replace("{count}", "00,0")]
    assert {s["chip"] for s in pending["en"]} == {"Unknown"} and all(s["toneId"] == "neutral" for s in pending["en"])


@ui_only
def test_a_pacing_charts_label_is_one_sentence_with_both_parts(checks: dict[str, Any]) -> None:
    """#98's critic 25: what a screen reader reads for a limit's chart is one key, limits.chart.label, with the readings and
    the forecast as its two parts, so a translator sees the whole and may change their order."""
    label = checks["stageB"]["chartLabel"]
    assert label["en"].startswith("Weekly usage readings, 2 points. Reaches 100% about ") and label["en"].endswith(" at this rate")
    assert label["fr"].startswith(f"Reaches 100{NB}% about ") and label["fr"].endswith(" at this rate // Weekly usage readings, 2 points")


@ui_only
def test_a_forecasts_end_label_has_the_languages_percent(checks: dict[str, Any]) -> None:
    """#98's review: the label above a forecast's end is limits.chart.end_label, filled with the language's percent (French
    "100 %" with a no-break space, Turkish "%100"), as its tooltip has it; English reads "100% ~ <clock>" as before. The
    pseudo scan cannot see it, since it holds no words."""
    end = checks["stageB"]["endLabel"]
    assert ENGLISH_CATALOG["limits.chart.end_label"] == "{percent} ~ {time}"
    for lang, percent in (("en", "100%"), ("fr", f"100{NB}%"), ("tr", "%100")):
        label, tip = end[lang]["label"], end[lang]["tip"]
        clock = label.split(" ~ ", 1)[1]
        assert label == f"{percent} ~ {clock}" and tip.startswith(f"Reaches {percent} about {clock} "), (lang, end[lang])
    assert re.fullmatch(r"100% ~ [A-Z]{3} \d{1,2}:\d{2} [AP]M", end["en"]["label"])


@ui_only
def test_a_limits_severity_is_worded_from_its_code(checks: dict[str, Any]) -> None:
    severity = checks["stageB"]["severity"]
    assert "Severity</span><b>nominal</b>" in severity["en"] and "<b>normal-fr</b>" in severity["fr"]


@ui_only
def test_a_chart_label_is_in_capitals_but_its_values_keep_their_case(checks: dict[str, Any]) -> None:
    """tUpper (#98): an SVG label's words in the capitals of the language they come from (Turkish's dotted İ, English's own
    rule for an English fallback), its values filled in afterwards as they are ("1,2 k$" keeps its k)."""
    assert checks["tUpper"] == {"own": "ORT. 1,2 k$ GÜN", "plain": "BUGÜN", "english": "TODAY i", "missing": "no.such.key",
                                "unfilled": "ORT. {amount} GÜN"}


# ── The page's English in every look (#98) ────────────────────────────────────────

# The dashboard's English before #98 moved its words into the catalog, as a person sees it in each of the five looks:
# tests/page_words.js on the code at c05f45d (tests/fixtures/page_words_english.json, never re-recorded), from the frozen
# answers in tests/fixtures/page_words_inputs.json.
PAGE_WORDS_JS = Path(__file__).resolve().parent / "page_words.js"
PAGE_WORDS_RECORD: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "page_words_english.json").read_text(encoding="utf-8"))
PAGE_LOOKS = [{"name": "nostromo", "theme": "nostromo", "variant": "amber"},
              {"name": "night_city", "theme": "night_city", "variant": "blackwall"},
              {"name": "edgerun", "theme": "night_city", "variant": "edgerun"},
              {"name": "gates-dark", "theme": "gates", "variant": "blue-dark"},
              {"name": "gates-light", "theme": "gates", "variant": "blue-light"}]
CHROME_REGIONS = ["chrome:brand", "chrome:uplink", "chrome:age", "chrome:refresh", "chrome:nav"]
OVERVIEW_CARDS = ["card:limit-session", "card:limit-weekly", "card:limit-scoped", "card:cost", "card:efficiency",
                  "card:models", "card:surfaces", "card:burn"]
BEFORE_STATE = {"before-state", "before-state-tick", "first-poll-failed"}     # Gates' theme script comes with the state


def page_views(record: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """case|look|page -> region -> {text, attrs, and gates where the record has it}."""
    strings = record["strings"]
    views: dict[str, dict[str, dict[str, Any]]] = {}
    for key, regions in record["views"].items():
        views[key] = {}
        for name, refs in regions.items():
            region: dict[str, Any] = {"text": strings[refs[0]], "attrs": json.loads(strings[refs[1]])}
            if len(refs) > 2:
                region["gates"] = None if refs[2] is None else strings[refs[2]]
            views[key][name] = region
    return views


def without_added_themes(name: str, region: dict[str, Any]) -> dict[str, Any]:
    """A view's region now, without what the themes added since the records put in it (added_themes.py)."""
    return {field: added_themes.without(name, value) if field in ("text", "gates") and value is not None else value
            for field, value in region.items()}


def test_about_lists_the_fonts_each_theme_bundles() -> None:
    """Read from the themes, so a theme or a face added to one cannot be missed (Gates bundles none)."""
    table = re.search(r"var BUNDLED_FONTS = \[(.*?)\n  \];", APP_CODE, re.S).group(1)
    listed = [(name, re.findall(r'"([^"]+)"', families)) for name, families in re.findall(r'theme: "([^"]+)", families: \[(.*?)\]', table)]
    bundled = [(theme.name, added_themes.bundled_families(theme)) for theme in added_themes.SHIPPED.values()]
    assert listed == [(name, families) for name, families in bundled if families]
    readme = (WEBUI.parents[1] / "README.md").read_text(encoding="utf-8")
    fonts = next(line for line in readme.splitlines() if line.startswith("Fonts, all under the SIL Open Font License 1.1:"))
    assert all(family in fonts for _name, families in listed for family in families)


def test_about_wraps_a_fonts_name_its_row_cannot_hold_in_every_look() -> None:
    """#143: a font's name in About's fonts card that its row cannot hold (IBM Plex Sans Condensed in Nostromo at a 1060 px
    window, 192 px in a 171 px row) wraps onto a second line, in every theme's sheet at each of the page probe's windows,
    where the supporters' names keep their one line and their ellipsis. Nostromo's second line hangs under the name: its
    indent is its "> " mark, two characters of its monospace face and their tracking, and the first line starts where it did.
    The page probe's widths step holds it as drawn (--pages about: no name wider than its row, in every look and language)."""
    node = css_cascade.node
    # About's two lists of names as the page lays them out (aboutPage, fontsCardBody): the path from html to a name's li
    page = [node("html"), node("body"), node("div#screen.nm-screen"), node("div.nm-content"), node("div.nm-app"),
            node("main#main.nm-main"), node("div.nm-pgrid")]
    name = [node("div.nm-card-in"), node("ul.nm-supp"), node("li")]
    fonts = [*page, node("section.nm-card", data_card="about-fonts"), *name]
    supporters = [*page, node("section.nm-card.wide", data_card="about-supporters"), *name]
    for theme_id in THEME_IDS:
        for width, height in ((1184, 741), (1044, 601), (704, 441)):     # the probe's three windows, less WebView2's frame
            sheet = css_cascade.Sheet(THEME_CSS[theme_id], {}, width, height)
            where = (theme_id, width)
            assert sheet.value(fonts, "white-space") == "normal", where
            assert sheet.value(supporters, "white-space") == "nowrap", where
            assert sheet.value(supporters, "text-overflow") == "ellipsis", where
    nostromo = css_cascade.Sheet(THEME_CSS["nostromo"], {})
    assert nostromo.value(fonts, "content", "::before") == '"> "'
    assert nostromo.value(fonts, "letter-spacing") == ".04em" and '"IBM Plex Mono"' in nostromo.value(fonts, "font")
    assert nostromo.value(fonts, "padding-left") == "calc(2ch + .08em)"          # two characters, each tracked .04em
    assert nostromo.value(fonts, "text-indent") == "calc(-2ch - .08em)"          # so the mark starts at the li's edge


THEN = page_views(PAGE_WORDS_RECORD)
# The answers the first record lacked (#98's review: the statistics routes' own texts the page does not word), recorded later
# from the same code at c05f45d by page_words.js's --record-more, so the first record stays as it was made.
PAGE_WORDS_MORE: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "page_words_english_more.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def page_words() -> dict[str, Any]:
    """What tests/page_words.js reads off the page now (one node run for the module, with the record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI)], capture_output=True, text=True, timeout=600,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def words_in(page: str, region: str, look: str = "nostromo") -> str:
    """Every text the record holds for a region of a page in one look, joined."""
    return "\n".join(r["text"] for key, view in THEN.items() if key.endswith("|" + look + "|" + page)
                     for name, r in view.items() if name == region or (region.endswith("*") and name.startswith(region[:-1])))


def test_the_page_words_record_is_whole() -> None:
    """The record covers what #98 moves (its critic 3): the shell, the header and the sidebar; Overview and Limits; the
    heading and banners of every page; the sign-in help's heading; Cost's value and credits cards and Efficiency's
    pipeline card; in all five looks. Its cases reach every status and a lost link, the page before its first state, at
    its first tick and after a failed first poll, every answer a report can get (each failure, pending, stale), every
    verdict, pace chip and velocity, credits on and off, no, one and two scoped limits, the plan's price known, unknown and
    overridden for an unknown plan, an ingest, unpriced models, no Claude Code activity and an update on offer."""
    record = PAGE_WORDS_RECORD
    assert record["looks"] == PAGE_LOOKS
    assert len(record["strings"]) == len(set(record["strings"]))
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in PAGE_LOOKS for page in c["pages"]]
    assert list(THEN) == keys
    for c in record["cases"]:
        assert c["pages"] and set(c["pages"]) <= set(PAGES), c
        for look in PAGE_LOOKS:
            for i, page in enumerate(c["pages"]):
                view = THEN[c["name"] + "|" + look["name"] + "|" + page]
                assert ([r for r in view if r.startswith("chrome:")] == CHROME_REGIONS) == (i == 0), (c, page)
                assert "top:head" in view, (c, page)
                if page == "overview":
                    assert all(card in view for card in OVERVIEW_CARDS), (c, look)
                if page == "limits":
                    assert any(r.startswith("card:limit-") for r in view) and any(r.startswith("card:credits") for r in view)
                if page == "cost" and c["name"] != "no-activity":
                    assert "card:value" in view and "card:credits" in view, (c, look)
                if page == "efficiency" and c["name"] != "no-activity":
                    assert "card:pipeline" in view, (c, look)
                gated = look["theme"] == "gates" and c["name"] in BEFORE_STATE
                assert all(("gates" in r) == gated for r in view.values()), (c, look, page)
    pages_of = {c["name"]: c["pages"] for c in record["cases"]}
    assert set(pages_of["live"]) == set(PAGES) and set(pages_of["before-state"]) == set(PAGES)
    uplink = words_in("overview", "chrome:uplink")
    for word in ("UPLINK LIVE", "ACQUIRING", "AUTH LOST", "NO CARRIER", "RATE LIMITED", "NO LOGIN", "PAUSED", "NO LINK"):
        assert word in uplink, word
    assert "DATA AGE --" in words_in("overview", "chrome:age") and "DATA AGE 3 H" in words_in("overview", "chrome:age")
    assert "INGEST 28%" in words_in("overview", "chrome:nav") and "UNPRICED2" in words_in("overview", "chrome:nav")
    status = words_in("overview", "top:status")
    for heading in ("ACQUIRING", "AUTH LOST", "NO CARRIER", "RATE LIMITED", "NO CLAUDE SIGN-IN YET", "PAUSED"):
        assert heading in status, heading
    for page in ("overview", "limits", "cost", "efficiency", "history"):
        assert "STATISTICS OLD" in words_in(page, "top:stale"), page
        assert ("STATISTICS UNAVAILABLE" in words_in(page, "top:problem")) == (page != "limits"), page   # Limits says it in its cards
    assert "Statistics could not be loaded (HTTP 502)." in words_in("limits", "card:limit-session")
    problem = words_in("cost", "top:problem")
    for reason in ("THE DASHBOARD LOST ITS LINK", "INTERNAL ERROR", "IS NOT READY YET", "NOT AVAILABLE IN THIS BUILD"):
        assert reason in problem, reason
    limits_cards = words_in("limits", "card:limit-*") + words_in("overview", "card:limit-*")
    for word in ("LIMITED", "AT RISK", "SAFE", "IDLE", "UNKNOWN", "AHEAD", "ON PACE", "BEHIND", "UNUSED", "NO DRAW",
                 "AHEAD OF PACE", "UNDER PACE", "NO CLOCK", "NO RESET TIME", "LIMIT REACHED", "LIMIT ~", "SAFE UNTIL RESET",
                 "IDLE NO RECENT DRAW", "FORECAST NEEDS MORE READINGS", "PROJECTION NEEDS MORE TIME", "BUDGET"):
        assert word in limits_cards, word
    burn = words_in("overview", "card:burn")
    for velocity in ("IDLE", "SLOW", "NORMAL", "FAST", "VERY FAST", "WARP"):
        assert "BURN RATE" + velocity in burn, velocity
    credits = words_in("limits", "card:credits*") + words_in("cost", "card:credits")
    assert "USAGE CREDITS ARE OFF" in credits and "25% USED" in credits
    assert "CLAUDE CODE WEEKLY" in words_in("limits", "card:limit-scoped-1") and "card:limit-scoped" in THEN["scoped-none|nostromo|overview"]
    cost = words_in("overview", "card:cost")
    assert "PLAN PRICE UNKNOWN" in cost and "PLAN · $50 / MONTH" in cost and "1 CELL = 1 MONTH OF PLAN PLAN" in cost
    assert "NO CLAUDE CODE ACTIVITY ON THIS PC." in cost
    assert "IS AVAILABLE" in words_in("about", "top:about-update")


def gates_first_frame(key: str) -> bool:
    """A Gates view before the first state: gates.js has not come yet (it comes with the state's theme)."""
    case, look, _ = key.split("|")
    return case in BEFORE_STATE and look.startswith("gates")


# The main record's Gates first frames (#101): every region's first text is what Gates shows once its state is in. Against the
# record's first text (the shell's or the page's capitals then) 106 regions differ: #98's 100 (critic 11) and the brand's 6 (M8,
# letter case only: the brand is stored in natural case now, as Gates showed it once gates.js had run).
FIRST_FRAMES_MAIN = 106
BRAND_FIRST = ("CLAUDE USAGE MONITOR// ONBOARD COMPUTER", "Claude Usage Monitor// Onboard Computer")

# The owner's change of #82 (correct-others-3, Chris 2026-12-23): before its first state the page writes the look's own word over
# the colour switch (renderFirstChrome reads COLOUR_SWITCHES), where the served shell's PHOSPHOR, Nostromo's word, stood in every
# look. In the main record that is the sidebar of the three views before a state (BEFORE_STATE) in Night City, Edgerun and both
# Gates looks, 12 regions: the word alone, ACCENT for PHOSPHOR, and in what Gates shows once gates.js has run, Accent for
# Phosphor. Derived here, as approved_markup_101 derives #101's: the record itself is never re-recorded.
SWITCH_WORD_82 = {"text": ("PHOSPHOR", "ACCENT"), "gates": ("Phosphor", "Accent")}
SWITCH_LOOKS_82 = ("night_city", "edgerun", "gates-dark", "gates-light")


def approved_82(key: str, name: str, region: dict[str, Any]) -> dict[str, Any]:
    """A region of the main record as the owner's change of #82 makes it (SWITCH_WORD_82); every other region as recorded."""
    case, look, _ = key.split("|")
    if case not in BEFORE_STATE or look not in SWITCH_LOOKS_82 or name != "chrome:nav":
        return region
    region = dict(region)
    for field, (old, new) in SWITCH_WORD_82.items():
        if field in region:
            assert region[field].count(old) == 1, (key, field, region[field])
            region[field] = region[field].replace(old, new)
    return region


def test_the_owners_switch_word_change_names_its_regions_exactly() -> None:
    """#82's derived change to the main record (approved_82) moves the sidebar before the first state in Night City, Edgerun
    and both Gates looks, 12 regions, the word alone: PHOSPHOR to ACCENT, and in Gates' shown text Phosphor to Accent, the
    catalog's words. After it no view outside Nostromo, whose word it is, holds the word."""
    assert ENGLISH_CATALOG["nav.colour.label.phosphor"] == "Phosphor" and ENGLISH_CATALOG["nav.colour.label.accent"] == "Accent"
    moved = []
    for key, regions in THEN.items():
        for name, region in regions.items():
            new = approved_82(key, name, region)
            if new != region:
                moved.append(key + " " + name)
                assert new["attrs"] == region["attrs"], key
                for field, (old, word) in SWITCH_WORD_82.items():
                    assert (field in new) == (field in region) and new.get(field, "").replace(word, old) == region.get(field, ""), (key, field)
            elif not key.split("|")[1] == "nostromo":
                assert "PHOSPHOR" not in region["text"].upper() and "PHOSPHOR" not in (region.get("gates") or "").upper(), (key, name)
    assert sorted(moved) == sorted(f"{case}|{look}|overview chrome:nav" for case in BEFORE_STATE for look in SWITCH_LOOKS_82)
    assert len(moved) == 12


@ui_only
def test_the_switch_says_the_looks_own_word_before_the_first_state(checks: dict[str, Any]) -> None:
    """#82 (correct-others-3): renderFirstChrome, the page's first render before any state, writes the switch's word of the look
    on <html> (COLOUR_SWITCHES): PHOSPHOR in Nostromo alone, ACCENT in every other look, and in a look the table does not know
    or on a page with none, as renderVariants writes it once a state is in; never the served shell's PHOSPHOR in another look."""
    accent, phosphor = ENGLISH_CATALOG["nav.colour.label.accent"], ENGLISH_CATALOG["nav.colour.label.phosphor"]
    assert checks["firstSwitchWord"] == {"nostromo": phosphor, "night_city": accent, "gates": accent, "starbase": accent,
                                         "overseer": accent, "made-up": accent, "": accent}
    assert checks["firstSwitchWord"]["overseer"] == checks["colourSwitches"]["overseer"]["label"]


@ui_only
def test_the_page_shows_todays_english_in_every_look(page_words: dict[str, Any]) -> None:
    """#98: the shell, the header, the sidebar, the page headings and banners, Overview and Limits (and the cards elsewhere
    that share their code) read as they did before their words moved into the catalog, byte for byte, in every look: each
    region's text as drawn (the look's CSS capitals, and in Gates what it shows: gates.js' re-casing when recorded, the
    page's own case since #101) and every attribute people read. The page met no error on the way.

    One difference is recorded (#98's critic 11): before its first state, Gates showed the shell's own capitals until
    gates.js came with the theme ("ACQUIRING", "REFRESH", "OVERVIEW"); now its words are Gates' from app.js's first render
    (init, before any state; the served shell's own words show until app.js has run). What
    it shows once its state is in is still the record's, byte for byte. Since #101 every region of Gates' first frame shows
    that already (the brand too: M8, BRAND_FIRST), FIRST_FRAMES_MAIN of them other than the record's first text.

    And the owner's change of #82 (approved_82): before the first state the sidebar says the look's own word over the colour
    switch, ACCENT, where the record has the shell's PHOSPHOR, in Night City, Edgerun and both Gates looks (12 regions)."""
    assert page_words["problems"] == []
    now = page_views(page_words)
    assert list(now) == list(THEN)
    differences, first_frames, brand = [], 0, []
    for key, recorded in THEN.items():
        regions = {name: approved_82(key, name, region) for name, region in recorded.items()}
        for name in sorted(set(regions) | set(now[key])):
            then, shown = regions.get(name), now[key].get(name)
            if gates_first_frame(key) and then and shown:
                same = then["attrs"] == shown["attrs"] and then["gates"] == shown["gates"] == shown["text"]
                if then["text"] != shown["text"]:
                    first_frames += 1
                    if name == "chrome:brand":
                        brand.append((key, then["text"].strip(), shown["text"].strip()))
            else:
                same = then == shown
            if not same:
                differences.append(f"{key} {name}:\n  then {json.dumps(then, ensure_ascii=False)[:600]}\n"
                                   f"  now  {json.dumps(shown, ensure_ascii=False)[:600]}")
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])
    assert first_frames == FIRST_FRAMES_MAIN
    assert sorted(brand) == sorted((f"{case}|{look}|overview", *BRAND_FIRST) for case in BEFORE_STATE
                                   for look in ("gates-dark", "gates-light"))


@ui_only
def test_the_overviews_sub_tabs_read_as_the_catalog_words_them_in_every_look(page_words: dict[str, Any]) -> None:
    """#126: the records were made before the Overview's sub-tabs, so both readers of the page's words (page_words.js's
    region and the stand-in's regions) read the row apart from the heading's region, which holds the heading and the
    sentence as recorded (the test above, byte for byte). The row itself, as each look draws it: ALL, 5H, 7D and FABLE in the
    looks' capitals, Gates as written, and the names a screen reader reads, in every view of the main record whose Overview
    has a limit and Claude Code activity; none before the first state, without a sign-in or without activity, and no FABLE
    without a scoped limit."""
    rows = page_words["subtabs"]
    names = [["aria-label", "Limit window"], ["aria-label", "All, every limit window"], ["aria-label", "5H, 5-hour window"],
             ["aria-label", "7D, 7-day window"], ["aria-label", "Fable, its weekly limit"]]
    overviews = {key for key in page_views(page_words) if key.endswith("|overview")}
    without = {key.split("|")[0] for key in overviews - set(rows)}
    assert without == {"before-state", "before-state-tick", "first-poll-failed", "no-activity", "status-no-credentials"}
    for key, row in rows.items():
        case, look, page = key.split("|")
        assert page == "overview" and key in overviews, key
        scoped = case != "scoped-none"
        words = ["All", "5H", "7D"] + (["Fable"] if scoped else [])
        assert row["text"] == "".join(words if look.startswith("gates") else [w.upper() for w in words]), key
        assert row["attrs"] == (names if scoped else names[:4]), key


def test_the_later_record_holds_the_answers_the_first_lacked() -> None:
    """The second record (#98's review) is the first's kind, made from the same code: a refused query (400), an unknown
    report (404) and a refresh refused with a query's text (the stale banner), each as English showed the monitor's own text
    before #98, and a plan the data layer names "Unknown plan" (a sign-in with no subscription, a price the user set), from
    the cost report and from the state, in all five looks."""
    more = PAGE_WORDS_MORE
    assert more["looks"] == PAGE_LOOKS and more["_about"][0].startswith("Cases tests/fixtures/page_words_english.json lacked")
    assert [c["name"] for c in more["cases"]] == ["reports-400", "reports-404", "reports-stale-400", "plan-unknown-named",
                                                  "plan-unknown-named-pending"]
    assert not set(page_views(more)) & set(THEN)
    texts = "\n".join(more["strings"])
    assert "STATISTICS COULD NOT BE LOADED (INVALID DAYS: EXPECTED A WHOLE NUMBER FROM 7 TO 800). TRYING AGAIN SHORTLY." in texts
    assert "Statistics could not be loaded (unknown report). Trying again shortly." in texts
    assert "THE LATEST REFRESH FAILED (UNKNOWN PARAMETER: WINDW). THESE FIGURES ARE FROM 2 M AGO." in texts
    assert "HTTP 4" not in texts
    assert "YOUR PLANUNKNOWN PLAN · $50 / MONTH" in texts and "Your planUnknown plan · $50 / month" in texts    # Nostromo, Gates


# Each record as tests/page_words.js first made it (--record, --record-more, on the code at c05f45d), by its sha256. Since then
# both differ from that by one deliberate change alone (Chris on #98, 2026-11-27): every Overview card subtitle (.nm-meta-t on
# the Overview's cards) carries its full text in a title, in English too, derived from the record (nothing on screen moved).
FIRST_MAKING = {"page_words_english.json": "1a05b790667797d3007db97201bb3fbc9c7b48fb715c8cdb8bb058dab5c160ec",
                "page_words_english_more.json": "7bcbfe92adafa0c47feef5352668445b7ceea64534dad6395f5661aa15a06653"}
# The subtitles each Overview card can show (en.json's keys), by region: the limit cards', the cost card's and its daily
# chart's, efficiency's, model mix's and the surfaces card's. The burn card has none.
SUBTITLE_KEYS = {"limit": ["limit.meta.session", "limit.meta.weekly", "overview.limit.no_scoped"],
                 "cost": ["overview.cost.meta", "overview.cost.meta_range"],
                 "daily": ["overview.daily.top", "overview.daily.no_use", "overview.daily.pip"],
                 "efficiency": ["overview.efficiency.cycle", "overview.efficiency.month"],
                 "models": ["overview.models.cycle", "overview.models.month"], "surfaces": ["overview.surfaces.meta"]}


def record_text(record: dict[str, Any]) -> str:
    """A record as tests/page_words.js's format() writes it: one case, string or view a line."""
    def dumps(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    def lines(items: list[str]) -> str:
        return ",\n".join("  " + item for item in items)
    views = [dumps(key) + ": " + dumps(view) for key, view in record["views"].items()]
    return "\n".join(["{", ' "_about": ' + dumps(record["_about"]) + ",", ' "looks": ' + dumps(record["looks"]) + ",",
                      ' "cases": [', lines([dumps(c) for c in record["cases"]]), " ],",
                      ' "strings": [', lines([dumps(t) for t in record["strings"]]), " ],",
                      ' "views": {', lines(views), " }", "}", ""])


def record_pack(views: dict[str, dict[str, dict[str, Any]]]) -> tuple[list[str], dict[str, dict[str, list[Any]]]]:
    """page_views' views as tests/page_words.js's pack() keeps them: every distinct text once, in the order first met."""
    strings: list[str] = []
    index: dict[str, int] = {}

    def ref(value: Any) -> int:
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        if text not in index:
            index[text] = len(strings)
            strings.append(text)
        return index[text]
    packed = {key: {name: [ref(r["text"]), ref(r["attrs"])] + ([None if r["gates"] is None else ref(r["gates"])] if "gates" in r else [])
                    for name, r in regions.items()} for key, regions in views.items()}
    return strings, packed


def test_the_records_differ_from_their_first_making_by_the_subtitle_titles_alone() -> None:
    """The one deliberate change to English's records (Chris on #98, 2026-11-27, attributes only): each Overview card's
    subtitle carries its full text in a title. Take every such title out of both records and each is, byte for byte, the
    file tests/page_words.js first made (FIRST_MAKING), its _about without the sentence that says so. Each title taken out
    sits on an Overview card, is a subtitle the card's text shows (en.json's English for one of the meta keys), and every
    card has its subtitle's: one on each card but the burn card (none) and the cost card (two where its daily chart shows
    a subtitle beside its title). In Gates, which draws no capitals of its own, each is the subtitle as the card shows it
    (the title follows the words: the cost card's "Oct 1 - Nov 1 · at list prices", not "OCT 1"; gates.js made it so when
    recorded, app.js since #101)."""
    english = ENGLISH_CATALOG

    def pattern(key: str) -> re.Pattern[str]:
        return re.compile(".+".join(re.escape(part) for part in re.split(r"\{\w+\}", english[key])), re.S)

    shapes = {group: [pattern(key) for key in keys] for group, keys in SUBTITLE_KEYS.items()}
    daily = re.compile(r"daily · last \d+ days?(.)", re.I | re.S)
    for name, sha in FIRST_MAKING.items():
        path = Path(__file__).resolve().parent / "fixtures" / name
        record = json.loads(path.read_text(encoding="utf-8"))
        # the recorder's own form, whatever line ends the checkout gave the file (Git for Windows' autocrlf writes CRLF)
        assert path.read_bytes().replace(b"\r\n", b"\n") == record_text(record).encode("utf-8"), name
        assert len(record["_about"]) == 2 and "Chris on #98, 2026-11-27" in record["_about"][1], name
        views = page_views(record)
        taken = 0
        for key, regions in views.items():
            for region, r in regions.items():
                if not (key.endswith("|overview") and region.startswith("card:")):
                    continue                    # every other region as first made: the sha256 below holds it
                shown = (r["gates"] if r.get("gates") else r["text"]).casefold()
                added = [attr == "title" and bool(value) and value.casefold() in shown for attr, value in r["attrs"]]
                titles = [value for (_, value), new in zip(r["attrs"], added) if new]
                r["attrs"] = [attr for attr, new in zip(r["attrs"], added) if not new]
                taken += len(titles)
                group = "limit" if region.startswith("card:limit-") else region[5:]
                if group == "burn":
                    assert not titles, (name, key)
                    continue
                with_daily = group == "cost" and (found := daily.search(shown)) is not None and found.group(1) != "\u00a0"
                assert len(titles) == 1 + with_daily, (name, key, region, titles)
                assert any(shape.fullmatch(titles[0]) for shape in shapes[group]), (name, key, region, titles)
                assert not with_daily or any(shape.fullmatch(titles[1]) for shape in shapes["daily"]), (name, key, titles)
                # Gates draws no capitals of its own (the subtitle's words and its title in Gates' case: gates.js' when
                # recorded, app.js' since #101; #98's third review): each title is the subtitle exactly as the card shows it,
                # once the first state has come
                if key.split("|")[1].startswith("gates") and "gates" not in r:
                    assert all(title in r["text"] for title in titles), (name, key, region, titles)
        assert taken > 0, name
        strings, packed = record_pack(views)
        first = dict(record, _about=record["_about"][:1], strings=strings, views=packed)
        assert hashlib.sha256(record_text(first).encode("utf-8")).hexdigest() == sha, name


@ui_only
def test_the_page_shows_todays_english_for_the_answers_the_first_record_lacked(page_words: dict[str, Any]) -> None:
    """#98's review: a statistics answer whose text the page does not word (a query the monitor refused, a report it does not
    know) reads in English as the monitor sent it, as before #98, byte for byte in every look: the banners and the Limits
    cards' problem lines, against the second record; and so does the cost card of a plan the data layer names "Unknown
    plan"."""
    shown = page_views(page_words["more"])
    then = page_views(PAGE_WORDS_MORE)
    assert list(shown) == list(then)
    differences = [f"{key} {name}:\n  then {json.dumps(then[key].get(name), ensure_ascii=False)[:400]}\n"
                   f"  now  {json.dumps(shown[key].get(name), ensure_ascii=False)[:400]}"
                   for key in then for name in sorted(set(then[key]) | set(shown[key])) if then[key].get(name) != shown[key].get(name)]
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])


@ui_only
def test_englishs_cards_carry_no_translate_mark(page_words: dict[str, Any]) -> None:
    """#98's review: in English a name inside a card is plain text, as before #98 (a span would split its text run and draw it
    a sub-pixel apart): no card of the record's pages holds an element marked translate. Another language marks a name
    translate="no" (tName, lineAttrs)."""
    assert page_words["marked"] == []


@ui_only
def test_the_shell_and_app_js_agree_before_the_first_state(page_words: dict[str, Any]) -> None:
    """#98's critic 10, 11 and 17: before the monitor has answered, the header shows index.html's own text (which the server
    fills from the same keys) in Nostromo and Night City, as the page opens and at its first 1 s tick, and the health box
    its words once that tick has drawn it; a first poll that fails says No link. Gates shows its own words from app.js's first
    render, as the page opens (the served shell's words, the header's keys in every look, show until app.js has run). Only
    the words: the link's mark stays as the shell has it until a state or a failed poll says how the link is."""
    en = ENGLISH_CATALOG
    first = page_words["first"]
    shell = first["shell"]
    assert (shell["uplink"], shell["age"], shell["health"]) == (en["header.link.loading"], en["header.age_none"], "")
    health = (en["nav.health.title"] + en["nav.health.link"] + "{link}" + en["nav.health.updated"] + "--" + en["nav.health.sources"]
              + "--" + en["nav.health.unpriced"] + "0")
    assert set(first["looks"]) == {look["name"] for look in PAGE_LOOKS}
    for look in PAGE_LOOKS:
        gates = look["theme"] == "gates"
        moments = first["looks"][look["name"]]
        loading = en["page.gates.link.loading"] if gates else shell["uplink"]
        none = en["page.gates.age_none"] if gates else shell["age"]
        lost = en["page.gates.link.lost" if gates else "header.link.lost"]
        for moment in ("opened", "tick"):
            shown = moments[moment]
            assert (shown["uplink"], shown["age"], shown["uplinkLang"], shown["ageLang"]) == (loading, none, None, None), (look, moment)
            assert (shown["uplinkClass"], shown["dotClass"]) == (shell["uplinkClass"], shell["dotClass"]), (look, moment)
        assert moments["opened"]["health"] == "" and moments["tick"]["health"] == health.replace("{link}", "--"), look
        failed = moments["failed"]
        assert (failed["uplink"], failed["age"], failed["health"]) == (lost, none, health.replace("{link}", lost)), look
        assert (failed["uplinkClass"], failed["dotClass"]) == ("nm-uplink is-down", "nm-alive is-off"), look


@ui_only
def test_each_themes_entrance_moves_every_word_of_what_it_animates(page_words: dict[str, Any]) -> None:
    """#98's critic 2: Nostromo's entrance types an element's first text node (FX.text.firstText) and Night City's decodes
    its own text nodes (FX.text.directText), so a word in a span of its own inside an animated element (a name, or English
    marked on another language's page) would show at once while the rest moves. Every element the two themes' directors
    name (read from their scripts) holds all its words in the text they animate: on Overview and Limits, live and before the
    first state, and on every page's heading, in English and on a French page showing English's words; and (#100) on Settings
    with the guard holding, About, and the sign-in help with no sign-in and an expired one."""
    moving = page_words["entrance"]
    assert moving["untyped"] == []
    checked = moving["checked"]
    assert len(checked) == 2 * 2 * (len(PAGES) + 2 + 4)
    for key, counts in checked.items():
        look, _, case, page = key.split("|")
        assert counts[".nm-h1"] == 1 and (look != "nostromo" or counts[".nm-sub"] == 1), key
        if page in ("overview", "limits"):
            assert counts[".nm-tag, .nm-ttl"] >= 5, key
    for lang in ("en", "fr"):
        overview, limits = checked[f"nostromo|{lang}|live|overview"], checked[f"nostromo|{lang}|live|limits"]
        assert overview[".nm-mrow .k"] >= 7 and overview[".nm-meta-t"] >= 8 and limits[".nm-kv-grid .nm-kv b"] >= 20
        assert checked[f"night_city|{lang}|live|limits"][".nm-mrow .v, .nm-kv-grid .nm-kv b"] >= 30


@ui_only
def test_english_on_a_french_page_is_marked_on_overview_and_limits(page_words: dict[str, Any]) -> None:
    """#98: on a French page whose catalog has none of these words yet, every English word of Overview and Limits sits in
    an element marked lang="en" (a name in one marked translate="no"), live and before the first state, in Nostromo and
    Night City; what has no mark is the page's own French figures, dates and durations. Charts' SVG labels are cased by
    their own language (tUpper) and are left out."""
    unmarked = page_words["entrance"]["unmarked"]
    assert set(unmarked) == {f"{look}|fr|{case}|{page}" for look in ("nostromo", "night_city") for case in ("live", "before-state")
                             for page in ("overview", "limits")}
    texts = [value for value in ENGLISH_CATALOG.values() for value in (value.values() if isinstance(value, dict) else [value])]
    english = {word.lower() for text in texts for word in re.findall(r"[A-Za-z]{4,}", text)}
    for key, found in unmarked.items():
        assert found, key                                                   # the figures are there to read
        words = [text for text in found if {word.lower() for word in re.findall(r"[A-Za-z]{4,}", text)} & english]
        assert not words, (key, words)


# ── Refresh and the reports' age (#116) ───────────────────────────────────────────

# The reports each page with statistics draws from (pageStats), at the windows the page opens with.
PAGE_REPORTS = {"overview": ["cost?window=cycle", "pacing", "history"], "limits": ["pacing"], "cost": ["cost?window=cycle"],
                "efficiency": ["efficiency?window=cycle"], "history": ["history"]}


def test_the_refresh_button_runs_refresh_all() -> None:
    """The header's Refresh runs refreshAll (#116), the function tests/webui_checks.js presses: the monitor reads the usage
    now, then the page asks for the state again and marks every report to be fetched again (invalidateStats)."""
    assert 'refresh.addEventListener("click", refreshAll);' in APP_CODE
    body = function_body(APP_CODE, "refreshAll")
    assert 'api("POST", "/api/refresh")' in body and "poll(true);" in body and "invalidateStats();" in body


@ui_only
def test_refresh_asks_again_for_each_report_once_and_a_failed_one_after_the_retry_wait(checks: dict[str, Any]) -> None:
    """#116: when the page asks for a report again, which the stale banner's fix leaves as it was. A look inside every
    report's TTL asks for nothing. Refresh (refreshAll) asks again for each report the page draws from, once, though none
    is past its TTL. A report that failed is not asked for inside the retry wait (STAT_RETRY_MS, 5 s), and is, once, after
    it. Refresh pressed inside a retry wait asks again at once (invalidateStats ends the wait). When the report answers,
    the stale banner goes, and a look inside the TTL after that asks for nothing."""
    pages = checks["refreshStale"]["pages"]
    assert list(pages) == list(PAGE_REPORTS)
    for page, reports in PAGE_REPORTS.items():
        assert pages[page] == {"first": reports, "insideTtl": [], "refresh": reports, "cooling": [], "retried": reports,
                               "refreshCooling": reports, "answered": reports, "bannerAfter": "", "afterAnswer": []}, page


@pytest.fixture(scope="module")
def refresh_words() -> dict[str, Any]:
    """What tests/page_words.js --refresh reads off the pages after the header's Refresh (one node run for the module, the
    records' TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--refresh"], capture_output=True, text=True, timeout=600,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@ui_only
def test_refresh_then_a_failed_report_dates_the_figures_from_when_they_were_fetched(refresh_words: dict[str, Any]) -> None:
    """#116: the header's Refresh, pressed through its own listener 15 s after the reports came, while every report fails.
    Each page with statistics keeps its figures and says they are from 15 s ago (before the fix, 20747 d: the days since
    1970), and 6 s on, once each report was asked for again after its retry wait and failed again, from 20 s ago. In every
    look the banner is the record's stale banner for the same failure (reports-stale) with only its age changed: the same
    words, capitals and attributes. The click asked the monitor to read the usage, then for the state and for each of the
    page's reports, once; no report was asked for between the page's first look and the click."""
    assert refresh_words["problems"] == []
    assert refresh_words["looks"] == PAGE_LOOKS
    views, requests = refresh_words["views"], refresh_words["requests"]
    for case, age in (("refresh-failed", 15), ("refresh-failed-again", 20)):
        for look in PAGE_LOOKS:
            for page, reports in PAGE_REPORTS.items():
                key = f"{case}|{look['name']}|{page}"
                then = THEN[f"reports-stale|{look['name']}|{page}"]["top:stale"]
                text = then["text"].replace(" 2 M AGO.", f" {age} S AGO.").replace(" 2 m ago.", f" {age} s ago.")
                assert text != then["text"], key
                assert views[key].get("top:stale") == {"text": text, "attrs": then["attrs"]}, key
                assert "top:problem" not in views[key], key                     # the figures stay on screen
                made = requests[key]
                assert [r for t, r in made if t >= 15000][:2] == ["POST /api/refresh", "GET /api/state"], key
                asked = [[t, r.removeprefix("GET /api/analytics/")] for t, r in made if t > 0 and "/api/analytics/" in r]
                again = [[20000, r] for r in reports] if case == "refresh-failed-again" else []
                assert asked == [[15000, r] for r in reports] + again, key


@ui_only
def test_after_refresh_the_newest_report_stands_in_for_a_window_on_its_way(checks: dict[str, Any]) -> None:
    """#116: Cost's reports for the cycle, the week and today came 5 s apart, and the week's was fetched again 30 s after
    today's, so it is the newest but neither the first nor the last in the cache. Refresh then asks again for the page's own
    (the week's), which fails. A window whose report has not come yet shows the window-free parts of the newest report of
    the kind (lastGoodEntry): the week's. Refresh used to wipe the time each was fetched, and the first in the cache won."""
    stale = checks["refreshStale"]
    assert stale["lastGoodAgain"] == ["cost?window=week"]
    assert stale["lastGoodAsked"] == ["cost?window=week"]
    assert stale["lastGood"] == "cost?window=week"


@ui_only
def test_a_saved_billing_day_or_plan_price_keeps_the_age_of_the_figures_on_screen(checks: dict[str, Any]) -> None:
    """#116: a saved billing day or plan price marks the reports as Refresh does (saveSettings calls invalidateStats). Called
    here with Cost on screen, it asks for Cost's report again at once (saveSettings itself runs on the Settings page, which
    draws from no report: the next test), and when that fails the banner counts from when the figures on screen were
    fetched, 15 s before."""
    stale = checks["refreshStale"]
    assert stale["settingsAsked"] == ["cost?window=cycle"]
    assert stale["settingsBanner"] == ('<div class="nm-msg" role="status"><b>Statistics old</b>The latest refresh failed '
                                       "(statistics are not available right now). These figures are from 15 s ago.</div>")


@ui_only
def test_refresh_and_a_saved_billing_day_mark_the_reports_of_every_page(checks: dict[str, Any]) -> None:
    """#116: the mark reaches every report, not only those of the page on screen. Overview's reports came at T0. Refresh
    pressed on Cost 5 s later asks for Cost's report only, and Overview, looked at 5 s after that, inside every TTL, asks
    again for the rest (pacing, history). invalidateStats called on the Settings page, as saveSettings is, asks for
    nothing there; at the next looks, inside every TTL, Cost asks again for its report and Overview for the rest."""
    stale = checks["refreshStale"]
    assert stale["refreshOnCost"] == ["cost?window=cycle"]
    assert stale["refreshLaterOverview"] == ["pacing", "history"]
    assert stale["settingsPageAsked"] == []
    assert stale["settingsLaterCost"] == ["cost?window=cycle"]
    assert stale["settingsLaterOverview"] == ["pacing", "history"]


@ui_only
def test_a_report_whose_link_was_lost_after_refresh_is_asked_for_again_after_the_retry_wait(checks: dict[str, Any]) -> None:
    """#116: Refresh 15 s after Cost's report came, and the request is lost (the fetch rejects: the dashboard lost its link).
    The report keeps its mark: 1 s later it is in its retry wait and not asked for, the banner counts from when the figures
    were fetched, and 6 s after Refresh it is asked for again, though its figures (21 s old) are inside cost's TTL (30 s)."""
    stale = checks["refreshStale"]
    assert stale["lostAsked"] == ["cost?window=cycle"]
    assert stale["lostCooling"] == []
    assert stale["lostBanner"] == ('<div class="nm-msg" role="status"><b>Statistics old</b>The latest refresh failed '
                                   "(the dashboard lost its link). These figures are from 16 s ago.</div>")
    assert stale["lostRetried"] == ["cost?window=cycle"]


# ── The statistics pages' English and the charts' (#99) ───────────────────────────

# Cost & value, Efficiency and History before #99 moved their words into the catalog, as a person sees them in each of the
# five looks: tests/page_words.js --record-stats on the code at 12245c9 (tests/fixtures/page_words_english_stats.json), from
# the same frozen answers as #98's records. And every chart as charts.js drew it there: tests/webui_charts.js --record
# (tests/fixtures/charts_english.json). Neither is ever re-recorded: each is held to the sha256 it was made with (the
# recorder's own LF form, whatever line ends the checkout gave the file).
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
RECORDS_99 = {"page_words_english_stats.json": "3417b82dedfec949f597301ec0114f1fae8d28a9c6e5222420a8720c5fec15d4",
              "charts_english.json": "d207affdc20fd0be633bcd95040a1de102a957bc6ff49320bdcd452bc22f22fa"}
STATS_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "page_words_english_stats.json").read_text(encoding="utf-8"))
STATS_THEN = page_views(STATS_RECORD)
CHARTS_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "charts_english.json").read_text(encoding="utf-8"))
CHARTS_JS_RECORDER = Path(__file__).resolve().parent / "webui_charts.js"
STATS_PAGES = ["cost", "efficiency", "history"]
# Every card each statistics page draws once its reports are in (Cost's unpriced card only when a model has no price)
STATS_CARDS = {
    "cost": ["value", "monthly", "windows", "toolbar", "by-model", "by-folder", "threads", "haiku", "fast", "sessions", "credits"],
    "efficiency": ["toolbar", "cache", "thinking", "compactions", "context", "tools", "tool-mix", "mcp-mix", "productivity", "effort",
                   "tokens", "api-web", "pipeline", "not-priced"],
    "history": ["odometer", "calendar", "matrix", "streaks", "export"],
}
# The English words of the three pages and their shared tables at 12245c9 (app.js's display literals, each piece of markup
# apart, entities read): every one is in some view of the record, so moving it into the catalog is held by the record.
STATS_LITERALS = (
    "SESSION (5 H", "TODAY", "7 DAYS", "THIS MONTH", "BILLING CYCLE", "ALL TIME", "SESSION", "MONTH", "CYCLE",
    "ALL", "this session", "the last 7 days", "this month", "this billing cycle", "all time", "Claude Code",
    "No Claude Code activity on this PC",
    "These pages count the work Claude Code records on this PC. Claude on the web and in the Claude app keeps no records here, so there is nothing to count. Your limits, pace and alerts work as usual",
    "API-equivalent at list prices",
    "Fast mode on Pro and Max plans is billed to your usage credits, not to your plan’s limits",
    "How much of what Claude read came from the cache instead of being sent fresh. Higher means cheaper and faster",
    "What the same tokens would have cost with no caching, minus what they cost. List prices, not a bill",
    "Input tokens sent fresh, with no cache involved. This is the expensive kind of input",
    "Tokens read back from the cache, billed at a small fraction of the normal input price",
    "Tokens stored in the 5-minute cache. Writing costs 25% more than normal input",
    "Tokens stored in the 1-hour cache. Writing costs twice the normal input price",
    "The part of Claude's output that was extended thinking rather than visible text. Thinking is billed as output",
    "Output tokens Claude spent on extended thinking", "Everything Claude wrote back to you, thinking included",
    "The average size of a request: everything Claude read, fresh and cached together",
    "Half of your requests carried less context than this",
    "Nineteen in twenty requests carried less than this. High values mean long sessions close to the context limit",
    "The largest single request in this window, by the API's own token count. Claude Code counts a compaction itself, so the two can differ",
    "Times Claude Code summarised the conversation to make room. Auto means it ran out of space; manual means you ran /compact",
    "Compactions per day you used Claude Code. Fewer usually means shorter, more focused sessions",
    "The average conversation size just before a compaction, by Claude Code's own count. The API's request counts can differ",
    "Local days with at least one request in this window",
    "Tool calls Claude made: reading and editing files, running commands, calling MCP servers",
    "Tool calls that came back with an error. Some are normal, like a failing test or a file that is not there",
    "Errors divided by tool calls. A rate that keeps climbing can mean Claude is fighting your setup",
    "Lines Claude added to files through its edit and write tools",
    "Lines Claude removed from files through its edit tools", "New files Claude created with its write tool",
    "Git commits Claude ran from the shell in this window. A failed commit is not counted",
    "Git pushes Claude ran from the shell in this window", "Pull requests Claude opened in this window",
    "API-equivalent cost of this window divided by the pull requests opened in it",
    "API-equivalent cost per 100 changed lines (added plus removed",
    "Times the API itself failed a request, such as overloaded or rate limited. Not tool errors",
    "Web searches Claude ran for you", "Web pages Claude fetched for you",
    "Days in a row, ending today (or yesterday if you have not started today), with at least one request",
    "The longest run of days in a row with at least one request",
    "The day with the highest API-equivalent cost, across all time", "The first request this monitor has seen",
    "Days with at least one request, across all time",
    "Haiku is the small, cheap model Claude Code uses for background work. A high share usually means subagents are doing a lot of the work",
    "Haiku work in the conversations you drive yourself",
    "Haiku work done by subagents that Claude started on its own", "Work in the conversations you drive yourself",
    "Work done by subagents that Claude started on its own",
    "Fast mode answers quicker at a higher price. On Pro and Max plans it is paid from usage credits, not from your plan limits",
    "Which tools Claude reached for. MCP tools are grouped by the server that provides them",
    "How hard Claude was set to think on each request. Higher effort costs more tokens", "since the first request",
    "NOT OPEN", "THIS CYCLE", "PLAN PRICE UNKNOWN", "Set the plan price in", "Settings",
    "to see how many times over the plan pays for itself", "YOUR PLAN", "months of the plan", "a month",
    "your override", "Cycle so far", "Projected", "needs an hour of data", "Cycle", "Plan", "/ month",
    "Value of your plan", "this cycle", "not amounts billed to your plan", "so far", "API-equivalent", "the plan",
    "tokens", "API-equivalent cost by month",
    "The bar is the month’s API-equivalent cost; the multiple is against the plan price", "No monthly history yet",
    "Month by month", "API-equivalent, with the plan multiple", "unknown", "of cost", "and", "more, smaller",
    "No usage in this window", "No sessions this week yet", "The five most expensive sessions this week",
    "Session", "Folder", "API-equiv", "Requests", "Untitled session", "pull request", "subagents",
    "Breakdowns for", "Window for the breakdowns", "not loaded", "Windows", "requests, tokens and cost by window",
    "Cost by time window, API-equivalent at list prices", "Window", "Tokens", "Cache hit", "Saved by cache",
    "By model", "share of cost", "By launch folder", "By folder", "Group by", "FOLDER", "LAUNCH FOLDER",
    "Where Claude Code was started. One launch folder can hold work from many repositories",
    "Where the work happened: the repository the files live in. Worktrees count toward their repository",
    "Main and subagents", "cost split", "Main threads", "Subagents",
    "Cost split between main threads and subagents", "Haiku share", "Haiku share of cost", "Fast mode",
    "paid from usage credits", "Fast-mode requests", "Heads up", "Top sessions this week",
    "by API-equivalent cost", "Usage credits", "real money",
    "Only this card is real money. Every other figure on this page is", "Not priced yet", "excluded from cost",
    "Cache", "prompt tokens from cache", "Cache hit rate", "Caching saved", "list prices", "Cache reads",
    "Fresh input", "Writes, 5 min", "Writes, 1 hour", "Read from cache", "Written to cache",
    "Where prompt tokens came from: cache reads, cache writes, fresh input",
    "Prompt tokens: cache reads, cache writes, fresh input", "Thinking", "share of output", "Thinking share",
    "Thinking tokens", "Output tokens", "Compactions", "conversation summaries", "auto", "manual",
    "Per active day", "Active days", "Size at compaction", "tokens, average, Claude Code's own count",
    "Context size", "prompt tokens per request, API count", "Average", "Median (p50", "Largest request",
    "requests measured, by the API’s token counts. The size at compaction is Claude Code’s own count, so the two can differ",
    "Tool health", "calls and errors", "Tool calls", "Tool errors", "Error rate", "other built-in tools",
    "MCP server", "across", "Tool mix: built-in", "calls by tool", "Calls by tool", "Built-in tool calls",
    "No tool calls in this window", "Tool mix: MCP", "calls by server", "MCP server calls",
    "MCP tools are grouped by the server that provides them", "No MCP servers were called", "Productivity",
    "what the tokens produced", "Lines added", "Lines removed", "Files created", "Commits", "Pushes",
    "Pull requests", "Cost per PR", "Per 100 changed lines", "Effort mix", "cost by effort level",
    "Cost by effort", "Cost by effort level", "No requests in this window", "Output", "Total",
    "Exact token counts", "this window", "Exact token counts for the chosen window", "API errors and web",
    "outside the tools", "API errors", "Web searches", "Web fetches", "RUNNING", "IDLE", "FILES", "LINK",
    "FETCHED", "UPDATED", "INGEST", "LAST INGEST", "LAST ERROR", "NONE", "PLAN", "PRICE", "UNKNOWN", "Pipeline",
    "data health", "Not priced", "models without a price row", "active day", "Oct 00 - Nov 00", "00 active days",
    "Figures for", "Window for the figures", "tokens, all time", "copies of War and Peace",
    "Everything Claude has written back to you, thinking included, would fill this many copies",
    "sets of the Encyclopaedia Britannica",
    "Every token you have exchanged, cache reads included, would fill this many complete sets", "of printed pages",
    "Claude’s output printed at 500 words a page and stacked, 0.1 mm a sheet, would stand this tall",
    "Nothing to compare yet", "All-time odometer", "tokens, everything Claude has read and written", "requests",
    "output tokens", "active days", "no activity", "Every day", "Colour each day by", "COST", "TOKENS", "Daily",
    "heatmap", "days", "LESS", "MORE", "A stronger colour is more", "API-equivalent cost",
    "Today is outlined. Arrow keys move between days", "When you work", "Colour each hour by", "REQUESTS",
    "Activity by weekday and hour of day, local time", "Local time, Monday first, over the last",
    "Streaks and records", "Current streak", "Longest streak", "Busiest day", "First use", "ago", "Days used",
    "of days since first use", "Export", "daily totals",
    "One row for each day you used Claude Code: requests, tokens by kind, and cost",
    "Prompts, replies and code are never included", "Export CSV", "Export JSON", "the monitor answered",
    "PREPARING", "SAVED", "the file you chose", "EXPORT CANCELLED", "NOT SAVED", "unknown error",
    "NOT SAVED: THE SAVE DIALOG COULD NOT OPEN", "DOWNLOADED", "the download failed",
)
# The English with no singular today (#99's critic 4): a count of one reads as any other count, and the record holds it
COUNTS_OF_ONE = ["1 requests measured", "1 other built-in tools", "Daily cost heatmap, 1 days", "Daily token heatmap, 1 days",
                 "over the last 1 days.", "1 tokens, all time", "1 requests", "1 output tokens", "1 active days", "IDLE, 1 FILES",
                 "and 1 more, smaller", "1 other built-in tools: 1 call", "github (MCP server): 1 call across 1 tool",
                 "1 pull request", "1 day ago", "1 active day"]


def stats_texts(record: dict[str, Any]) -> str:
    """Every text and attribute a record holds, entities read, in one string."""
    return unescape("\n".join(record["strings"]))


def test_the_statistics_and_chart_records_are_as_their_recorders_made_them() -> None:
    """#99's two records are never re-recorded or edited: each file is, byte for byte, what its recorder wrote on the code at
    12245c9 (in the recorder's LF form, whatever line ends the checkout gave it)."""
    for name, sha in RECORDS_99.items():
        data = (FIXTURES_DIR / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == sha, f"{name} is not the file its recorder made"


def test_the_statistics_record_is_whole() -> None:
    """The second record of #99 covers what #99 moves: every card of Cost & value, Efficiency and History and the parts above
    them, in all five looks, with each attribute people read and the charts' text. Its cases reach each window of both
    toolbars, both folder groupings and both metrics, a window's report on its way (the hidden notes), every answer a report
    can get, the page before its first state, no Claude Code activity, every link state (the pipeline card), the plan's price
    known, unknown and overridden, an ingest running, failed and never run, unpriced models, credits on, the cost report's
    long and empty lists, a window that is not open and one open to now, more than ten tools, none, no MCP server, every
    count of one (critic 4), the history's sparse streaks, each comparison (metres and km, an unknown one, none), and every
    line the export card can show (the save dialog's answers and the download's). Every English literal of the three pages
    at 12245c9 is in some view."""
    record = STATS_RECORD
    assert record["looks"] == PAGE_LOOKS and record["_about"][0].startswith("The statistics pages' English before #99")
    assert len(record["strings"]) == len(set(record["strings"]))
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in PAGE_LOOKS for page in c["pages"]]
    assert list(STATS_THEN) == keys
    names = [c["name"] for c in record["cases"]]
    assert len(names) == len(set(names))
    windows = ("session", "today", "week", "month", "all")
    wanted = {"live", "cost-launch-folder", "history-tokens-requests", "cost-window-week-pending", "efficiency-window-session-pending",
              "efficiency-window-week-pending", "reports-pending", "reports-503-busy", "reports-503-closed", "reports-501",
              "reports-500", "reports-400", "reports-401", "reports-404", "reports-502", "reports-lost", "reports-stale",
              "reports-stale-seconds", "before-state", "first-poll-failed", "no-activity", "link-lost", "plan-unknown",
              "plan-override-unknown", "plan-unknown-named", "plan-override-detected", "ingest-running", "ingest-error",
              "ingest-never", "unpriced", "credits-on", "fast-none", "breakdowns-long", "breakdowns-none", "windows-closed-and-open",
              "tools-many", "tools-none", "counts-one", "counts-one-other-metrics", "history-sparse", "compare-britannica",
              "compare-pages-metres", "compare-pages-km", "compare-unknown", "compare-none", "export-preparing", "export-saved",
              "export-saved-unnamed", "export-cancelled", "export-error", "export-no-answer", "export-throws", "export-rejects",
              "export-download-preparing", "export-downloaded", "export-downloaded-unnamed", "export-http-404",
              "export-network-failure", "export-download-failed"}
    wanted |= {f"cost-window-{w}" for w in windows} | {f"efficiency-window-{w}" for w in windows}
    wanted |= {f"status-{code}" for code in ("loading", "stale", "offline", "rate-limited", "no-credentials", "paused", "unknown")}
    assert wanted <= set(names), sorted(wanted - set(names))
    pages_of = {c["name"]: c["pages"] for c in record["cases"]}
    assert all(pages_of[name] == STATS_PAGES for name in ("live", "reports-pending", "before-state", "no-activity", "counts-one"))
    for c in record["cases"]:
        assert c["pages"] and set(c["pages"]) <= set(STATS_PAGES), c
        for look in PAGE_LOOKS:
            for page in c["pages"]:
                view = STATS_THEN[c["name"] + "|" + look["name"] + "|" + page]
                assert "top:head" in view and not any(r.startswith("chrome:") for r in view), (c, page)
                cards = [r[5:] for r in view if r.startswith("card:")]
                if c["name"] == "no-activity":
                    assert cards == ["none"], (look, page)
                else:
                    assert [card for card in cards if card != "unpriced"] == STATS_CARDS[page], (c, look, page)
                    assert ("unpriced" in cards) == (c["name"] == "unpriced" and page == "cost"), (c, page)
                gated = look["theme"] == "gates" and c["name"] in BEFORE_STATE
                assert all(("gates" in r) == gated for r in view.values()), (c, look, page)
    texts = stats_texts(record)
    folded = texts.casefold()
    missing = [literal for literal in STATS_LITERALS if literal.casefold() not in folded]
    assert not missing, missing
    for words in COUNTS_OF_ONE:
        assert words in texts, words
    # the export card's every line, in Nostromo's capitals where the page writes them and the path or reason as it came
    lines = words_of(STATS_THEN, "export-*", "card:export")
    for line in ("PREPARING CSV\u2026", "PREPARING JSON\u2026", "SAVED CSV TO C:\\Users\\demo\\Documents\\claude-usage-daily-2026-10-21.csv",
                 "SAVED JSON TO the file you chose", "EXPORT CANCELLED", "NOT SAVED: [Errno 13] Permission denied",
                 "NOT SAVED: unknown error", "NOT SAVED: THE SAVE DIALOG COULD NOT OPEN", "DOWNLOADED claude-usage-daily-2026-10-21.csv",
                 "DOWNLOADED claude-usage-daily.json", "NOT SAVED: the monitor answered 404", "NOT SAVED: Failed to fetch",
                 "NOT SAVED: the download failed"):
        assert line in lines, line
    # each window's toolbar note, and the hidden ones that hold a note's room while its report is on its way
    notes = words_of(STATS_THEN, "*-window-*", "card:toolbar") + words_of(STATS_THEN, "live", "card:toolbar")
    for phrase in ("this session", "today", "the last 7 days", "this month", "this billing cycle", "all time"):
        assert phrase in notes.casefold(), phrase
    assert "Oct 00 - Nov 00, 00 active days" in words_of(STATS_THEN, "efficiency-window-week-pending", "card:toolbar", "gates-dark")


def words_of(views: dict[str, dict[str, dict[str, Any]]], case: str, region: str, look: str = "nostromo") -> str:
    """Every text a record holds for a region in one look, for the cases a name or a pattern (* for any part) picks."""
    pattern = re.compile("^" + ".*".join(re.escape(part) for part in case.split("*")) + "$")
    return "\n".join(r["text"] + "\n" + "\n".join(value for _, value in r["attrs"]) for key, view in views.items()
                     if pattern.match(key.split("|")[0]) and key.split("|")[1] == look for name, r in view.items() if name == region)


@pytest.fixture(scope="module")
def stats_words() -> dict[str, Any]:
    """What tests/page_words.js --stats reads off the three statistics pages now (one node run for the module, the record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--stats"], capture_output=True, text=True, timeout=600,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@ui_only
def test_the_statistics_pages_show_todays_english_in_every_look(stats_words: dict[str, Any]) -> None:
    """#99: Cost & value, Efficiency and History read as they did before their words moved into the catalog, byte for byte,
    in every look and every case of the record: each region's text as drawn (the look's CSS capitals, and in Gates what it
    shows: gates.js' re-casing when recorded, the page's own case since #101), every attribute people read (titles, labels,
    tips, the charts' labels and their text) and the
    export card's lines. The page met no error on the way.

    Gates before its first state is held as #98's record holds it (critic 11): its theme script comes with the state, and
    before #99 the page wrote these pages' words in capitals, which the script then set in sentence case; their words are the
    catalog's natural case now, as Gates shows them. So there each region's attributes and its text once gates.js has run
    are the record's, byte for byte, and its first text is the record's letter for letter, only some of them in another case
    (the page's old capitals; and the hidden range under Efficiency's toolbar, "OCT 00 - NOV 00" as the real one is written
    now, where it was a literal "Oct 00 - Nov 00"). Since #101 each first text is what Gates shows once its state is in, so 40
    regions differ (M5: the four more are the streaks card's range, "WED, MAY 20 to WED, AUG 26" then "Wed, May 20 to Wed, Aug
    26", before the state and after a first poll that failed, two Gates looks)."""
    assert stats_words["problems"] == []
    now = page_views(stats_words)
    assert list(now) == list(STATS_THEN)
    differences, first_frames = [], 0
    for key, then in STATS_THEN.items():
        for name in sorted(set(then) | set(now[key])):
            was, shown = then.get(name), now[key].get(name)
            if gates_first_frame(key) and was and shown:
                same = was["attrs"] == shown["attrs"] and was["gates"] == shown["gates"] == shown["text"]
                if was["text"] != shown["text"]:
                    first_frames += 1
                    same = same and recased_alike(was["text"], shown["text"])
            else:
                same = was == shown
            if not same:
                differences.append(f"{key} {name}:\n  then {json.dumps(was, ensure_ascii=False)[:600]}\n"
                                   f"  now  {json.dumps(shown, ensure_ascii=False)[:600]}")
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])
    assert first_frames == 40          # 10 regions of the three pages, before the state and after a first poll that failed, two Gates looks


def recased_alike(then: str, now: str) -> bool:
    """Two texts with the same characters but for the case of some letters: the only change Gates' first frame shows on the
    statistics pages (#99)."""
    return len(then) == len(now) and then != now and all(a == b or (a.isalpha() and a.lower() == b.lower()) for a, b in zip(then, now))


@ui_only
def test_charts_draw_todays_english() -> None:
    """#99: charts.js draws every chart as it did before its words moved into the catalog and its gutters were measured, byte
    for byte (by each SVG's sha256): test_webui.py's bounds grid and the pages' own shapes at a card's widths, each builder's
    own label, the ring and the old heatmap; alone (no formats, no catalog), with English formats, with the English catalog,
    and on a page that measures its text."""
    run = subprocess.run([node_binary(), str(CHARTS_JS_RECORDER), str(WEBUI)], capture_output=True, text=True, timeout=120, check=False,
                         encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    drawn = json.loads(run.stdout)
    record = CHARTS_RECORD
    assert list(drawn) == record["settings"] == ["alone", "formats", "catalog", "measured"]
    differences = []
    for setting, cases in record["charts"].items():
        assert list(drawn[setting]) == list(cases), setting
        for name, index in cases.items():
            then, svg = record["svgs"][index], drawn[setting][name]
            if hashlib.sha256(svg.encode("utf-8")).hexdigest() == then["sha256"]:
                continue
            texts = re.findall(r"<text\b[^>]*>[^<]*</text>", svg)
            head = svg[:svg.index(">") + 1]
            changed = [(a, b) for a, b in zip(then["texts"], texts) if a != b][:2]
            differences.append(f"{setting} {name}: {len(svg)} characters (then {then['length']})" +
                               (f"\n  then {then['head']}\n  now  {head}" if head != then["head"] else "") +
                               "".join(f"\n  then {a}\n  now  {b}" for a, b in changed) +
                               (f"\n  {len(then['texts'])} texts then, {len(texts)} now" if len(texts) != len(then["texts"]) else ""))
    assert not differences, f"{len(differences)} charts differ:\n" + "\n".join(differences[:12])


def test_the_chart_record_is_whole() -> None:
    """The chart record holds every chart builder and the shapes the pages draw, in each of its four settings, each SVG
    once; the small ones whole, every one with its texts. In the record English draws the same chart alone, with its formats
    and with its catalog (the words are the same), and the calendar's own legend is today's LESS and MORE."""
    record = CHARTS_RECORD
    assert record["settings"] == ["alone", "formats", "catalog", "measured"]
    assert record["_about"][0].startswith("The charts' English before #99")
    cases = list(record["charts"]["alone"])
    assert all(list(record["charts"][setting]) == cases for setting in record["settings"])
    hashes = [entry["sha256"] for entry in record["svgs"]]
    assert len(hashes) == len(set(hashes)) == len(record["svgs"])
    used = {index for setting in record["charts"].values() for index in setting.values()}
    assert used == set(range(len(record["svgs"])))
    for prefix in ("bounds columns ", "bounds line ", "bounds hbars ", "bounds calendar ", "bounds matrix ", "overview daily ", "overview burn",
                   "overview surfaces", "limits session ", "limits weekly ", "limits pending ", "cost monthly ", "cost by model ",
                   "cost by folder ", "efficiency tool mix ", "efficiency mcp ", "efficiency effort ", "cost threads", "efficiency cache",
                   "history calendar ", "history calendar own legend ", "history matrix ", "own sparkline", "own line", "own columns",
                   "own bars", "own hbars", "own stack", "own heatmap", "own calendar", "own matrix", "ring "):
        assert any(name.startswith(prefix) for name in cases), prefix
    alone, formats, catalog = (record["charts"][s] for s in ("alone", "formats", "catalog"))
    assert alone == formats == catalog
    for entry in record["svgs"]:
        assert entry["head"].startswith("<svg ") and entry["length"] > 0
        if "svg" in entry:
            assert hashlib.sha256(entry["svg"].encode("utf-8")).hexdigest() == entry["sha256"] and len(entry["svg"]) == entry["length"]
    own = record["svgs"][alone["history calendar own legend 1000"]]["texts"]
    assert own[-2].endswith(">LESS</text>") and own[-1].endswith(">MORE</text>")
    ring = record["svgs"][alone["ring 34.5"]]
    assert 'aria-label="34.5 percent"' in ring["svg"]
    assert 'aria-label="line chart"' in record["svgs"][alone["own line"]]["head"]


# ── History's odometer as laid out before #122 ────────────────────────────────────────────────────────────────────────

# History's odometer row as the code at c07f51d laid it out in headless Chromium: tests/browser/page_probe.js --steps odometer
# --record-odometer on a git archive of that code (tests/fixtures/odometer_layout.json), every look in English, the
# pseudo-locale and French; each view odometer()'s reading (tests/browser/page_checks.js) once History's report has landed,
# and from 1000 px up and in the default and narrow windows also before it lands. Never re-recorded: held to the sha256 it
# was made with (the recorder's LF form).
ODOMETER_RECORD_SHA = "b6f64670957132d9745b10485ecf855eb7a95f566e1f47e790f94dc29346fb32"
ODOMETER_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "odometer_layout.json").read_text(encoding="utf-8"))
ODOMETER_LOOKS = ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light"]
ODOMETER_FIELDS = ["narrow", "stacked", "pending", "n", "chars", "box", "digits", "past", "over", "cols", "cmp", "pad", "border",
                   "shadow", "cmpPast", "cmpLines", "facts", "rowH", "card"]


def test_the_odometer_record_is_as_its_recorder_made_it() -> None:
    """#122's record is never re-recorded or edited: the file is, byte for byte, what page_probe.js --record-odometer wrote on
    the code at c07f51d (in the recorder's LF form)."""
    data = (FIXTURES_DIR / "odometer_layout.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == ODOMETER_RECORD_SHA, "odometer_layout.json is not the file its recorder made"


def test_the_odometer_record_is_whole() -> None:
    """The odometer record holds every look in English, the pseudo-locale and French at each of its windows (every 10 px from
    720 to 1200 and where the row changes, 640 px tall, and the default and narrow windows): odometer()'s fields once the
    report has landed (an 11-digit total) and, from 1000 px up and in those two windows, before it (the 10-digit
    placeholder). It holds #122 as found, the same in every language: nostromo's narrow rules lose to its plain ones (in the
    narrow layout its comparison stays beside the odometer, and at 720 px the digits run more than 100 px past their box and
    over the comparison's words); from 1017 px every look's digits run past their box (nostromo's to 1101, night_city's to
    1120 and over the comparison's words to 1030, gates' to 1050); every look fits in the default window. And what moves
    when the report lands today: the columns and the comparison's left and width never; the odometer card's height only where
    the row is one column and the facts under the odometer take another line (night_city at 720 x 480 in English and French,
    gates in the pseudo-locale); the odometer itself, where the facts wrap otherwise (nostromo in the default window)."""
    record = ODOMETER_RECORD
    assert record["_about"].startswith("History's odometer row as the dashboard laid it out before #122 (the code at c07f51d")
    sizes = record["sizes"]
    assert sizes == [f"{w}x640" for w in sorted({*range(720, 1201, 10), 1001, 1016, 1017, 1101, 1125})] + ["1200x780", "720x480"]
    views = record["views"]
    assert list(views) == [f"{look}|{lang}|{size}" for look in ODOMETER_LOOKS for lang in ("en", "pseudo", "fr") for size in sizes]
    for key, view in views.items():
        w, h = map(int, key.split("|")[2].split("x"))
        assert list(view) == (["after", "before"] if w >= 1000 or h != 640 else ["after"]), key
        for state, reading in view.items():
            assert list(reading) == ODOMETER_FIELDS, key
            assert reading["pending"] is (state == "before") and reading["narrow"] is (w <= 1016), key
            assert (reading["n"], reading["chars"]) == ((10, 13) if state == "before" else (11, 14)), key
    width = lambda size: int(size.split("x")[0])
    widths = sorted({width(size) for size in sizes})
    past = {"nostromo": [w for w in widths if w <= 900 or 1017 <= w <= 1101], "night_city": [w for w in widths if 1017 <= w <= 1120],
            "gates-dark": [w for w in widths if 1017 <= w <= 1050]}
    past["edgerun"], past["gates-light"] = past["night_city"], past["gates-dark"]
    for look in ODOMETER_LOOKS:
        en = {size: views[f"{look}|en|{size}"] for size in sizes}
        for lang in ("en", "pseudo", "fr"):
            after = {size: views[f"{look}|{lang}|{size}"]["after"] for size in sizes}
            assert sorted({width(s) for s, r in after.items() if r["past"] > 0.5}) == past[look], (look, lang)
            for size, reading in after.items():
                assert reading["stacked"] is (reading["narrow"] and look != "nostromo"), (look, lang, size)
                for field in ("digits", "past", "cols", "narrow", "stacked"):
                    assert reading[field] == en[size]["after"][field], (look, lang, size, field)
            assert after["1200x780"]["past"] < 0 and after["1200x780"]["over"] == 0, (look, lang)
            if look == "nostromo":
                assert all(after[s]["past"] > 100 and after[s]["over"] > 0 for s in ("720x640", "720x480")), lang
            if look in ("night_city", "edgerun"):
                assert after["1060x640"]["past"] > 40, lang
                assert [width(s) for s, r in after.items() if r["over"] > 0] == [1017, 1020, 1030], lang
    grew, moved = [], []
    for key, view in views.items():
        if "before" in view:
            after, before = view["after"], view["before"]
            assert after["cols"] == before["cols"] and after["cmp"][0::2] == before["cmp"][0::2], key
            if after["card"] != before["card"]:
                grew.append(key)
            if after["box"][1] != before["box"][1]:
                moved.append(key)
    assert grew == ["night_city|en|720x480", "night_city|fr|720x480", "edgerun|en|720x480", "edgerun|fr|720x480",
                    "gates-dark|pseudo|720x480", "gates-light|pseudo|720x480"]
    assert "nostromo|en|1200x780" in moved and "nostromo|en|1060x640" not in moved


# ── History's odometer row: its rules (#122) ──────────────────────────────────────────────────────────────────────────

# The sheets whose @media blocks the dead-rule check reads: each look's sheet and its motion sheet.
MEDIA_SHEETS = THEME_SHEETS
_SIDES = ("top", "right", "bottom", "left")
_BORDER = ("width", "style", "color")
# The longhands a shorthand sets, so a narrow rule's padding-left is seen undone by a later padding (and the other way round).
CSS_LONGHANDS: dict[str, list[str]] = {
    "padding": [f"padding-{side}" for side in _SIDES], "margin": [f"margin-{side}" for side in _SIDES], "inset": list(_SIDES),
    "border": [f"border-{side}-{part}" for side in _SIDES for part in _BORDER],
    **{f"border-{side}": [f"border-{side}-{part}" for part in _BORDER] for side in _SIDES},
    **{f"border-{part}": [f"border-{side}-{part}" for side in _SIDES] for part in _BORDER},
    "grid-template": ["grid-template-columns", "grid-template-rows", "grid-template-areas"],
    "gap": ["row-gap", "column-gap"], "overflow": ["overflow-x", "overflow-y"], "flex": ["flex-grow", "flex-shrink", "flex-basis"],
    "flex-flow": ["flex-direction", "flex-wrap"],
}


def css_style_rules(css: str) -> list[tuple[tuple[str, ...], list[str], dict[str, str]]]:
    """Each style rule of a sheet in source order: the @media and @supports blocks it sits in (their preludes, whitespace
    folded), its selectors (a list split at its own commas, each whitespace folded) and its declarations by longhand (a
    shorthand gives each longhand it sets its value). @keyframes, @font-face and the like are skipped."""
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules: list[tuple[tuple[str, ...], list[str], dict[str, str]]] = []

    def split(body: str, sep: str) -> list[str]:            # at sep outside brackets and quotes
        parts, depth, quote, start = [], 0, "", 0
        for i, ch in enumerate(body):
            if quote:
                quote = "" if ch == quote else quote
            elif ch in "\"'":
                quote = ch
            elif ch in "([":
                depth += 1
            elif ch in ")]":
                depth -= 1
            elif ch == sep and depth == 0:
                parts.append(body[start:i])
                start = i + 1
        return [" ".join(part.split()) for part in parts + [body[start:]] if part.strip()]

    def walk(body: str, stack: tuple[str, ...]) -> None:
        i, start = 0, 0
        while i < len(body):
            if body[i] == "{":
                head = " ".join(body[start:i].split())
                depth, j = 1, i + 1
                while j < len(body) and depth:
                    depth += {"{": 1, "}": -1}.get(body[j], 0)
                    j += 1
                inner = body[i + 1:j - 1]
                if head.startswith(("@media", "@supports")):
                    walk(inner, stack + (head,))
                elif not head.startswith("@"):
                    declared: dict[str, str] = {}
                    for declaration in split(inner, ";"):
                        name, _, value = declaration.partition(":")
                        for longhand in CSS_LONGHANDS.get(name.strip().lower(), [name.strip().lower()]):
                            declared[longhand] = value.strip()
                    rules.append((stack, split(head, ","), declared))
                i = start = j
                continue
            if body[i] in ";}":
                start = i + 1
            i += 1

    walk(text, ())
    return rules


def media_rules_undone(css: str) -> list[str]:
    """Each declaration in an @media (or @supports) block that a later rule of the same selector outside any such block
    undoes wherever it applies: one that sets the same longhand (a shorthand counts for each longhand it sets). The earlier
    one is dead: the same specificity, later in the sheet. One marked !important is left alone. What it leaves out:
    selectors that match the same elements but are written otherwise (each selector of a list is compared as written, an
    :is() list as one), a later rule of another selector that wins by its specificity, and a later rule in a block (the same
    query, where a sheet may mean it, or a broader one: it undoes the earlier one only where both apply)."""
    rules = css_style_rules(css)
    found = []
    for index, (stack, selectors, declared) in enumerate(rules):
        if not stack:
            continue
        for later_stack, later_selectors, later_declared in rules[index + 1:]:
            if later_stack:
                continue
            for selector in set(selectors) & set(later_selectors):
                for longhand, value in declared.items():
                    if longhand in later_declared and "!important" not in value:
                        found.append(f"{stack[-1]} {selector} {{ {longhand}: {value} }} is undone by a later "
                                     f"{selector} {{ {longhand}: {later_declared[longhand]} }}")
    return found


def test_no_rule_in_a_theme_sheets_media_blocks_is_undone_by_a_later_plain_rule() -> None:
    """#122: nostromo's narrow rules for History's odometer row sat in its (max-width: 1000px) block above the plain rules of
    the same selectors, which undid them at every width. No declaration of a look's sheet or its motion sheet (MEDIA_SHEETS)
    in an @media or @supports block is undone so (media_rules_undone, which says what it leaves out); and the check finds one
    in a made-up sheet, through a shorthand too, and passes the ones that work."""
    for name in MEDIA_SHEETS:
        assert media_rules_undone(read(name)) == [], name
    made = ("@media (max-width: 1000px) {\n  .row, .other { padding-left: 0; }\n  .edge { border-left: 0; }\n  .gap { gap: 4px; }\n}\n"
            ".row { padding: 0 0 0 28px; }\n.edge { color: red; }\n.gap { row-gap: 2px; }\n"
            "@media (max-width: 1000px) {\n  .row { padding-left: 0; }\n  .edge { border-left: 0 !important; }\n}\n.edge { border: 1px; }\n")
    assert media_rules_undone(made) == [
        "@media (max-width: 1000px) .row { padding-left: 0 } is undone by a later .row { padding-left: 0 0 0 28px }",
        "@media (max-width: 1000px) .edge { border-left-width: 0 } is undone by a later .edge { border-left-width: 1px }",
        "@media (max-width: 1000px) .edge { border-left-style: 0 } is undone by a later .edge { border-left-style: 1px }",
        "@media (max-width: 1000px) .edge { border-left-color: 0 } is undone by a later .edge { border-left-color: 1px }",
        "@media (max-width: 1000px) .gap { row-gap: 4px } is undone by a later .gap { row-gap: 2px }"]


ODOMETER_RESERVE = 12        # the digits each look's odometer keeps room for (#122: the placeholder has 10, the dev total 11)


def css_rule_body(css: str, selector: str, media: str | None = None) -> tuple[int, str]:
    """The one rule of ``selector`` in ``css`` outside any block (media None) or in the block whose prelude is ``media``:
    where it starts in the sheet (comments taken out) and its body."""
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if media is None:
        found = [(m.start(), m.group(1)) for m in re.finditer(r"^" + re.escape(selector) + r" \{([^}]*)\}", text, re.M)]
    else:
        found = [(block.start(), m.group(1)) for block in re.finditer(r"^" + re.escape(media) + r" \{\n(.*?)^\}", text, re.M | re.S)
                 for m in re.finditer(r"^  " + re.escape(selector) + r" \{([^}]*)\}", block.group(1), re.M)]
    assert len(found) == 1, (selector, media, len(found))
    return found[0]


# #122's review: how wide a placeholder's figure in the odometer's facts is in each sheet, as wide as a real figure of about
# six characters (measured against the dev server's "41,911", "216.2M", "$8,842": nostromo's and gates' figures are
# monospaced, night_city's are not; #66: starbase's four faces' figures measure 5.2 to 6.1 of their 0's widths there, in
# English and French, Dominion's monospaced ones 6)
ODOMETER_PENDING_FIGURE = {"nostromo": "6ch", "night_city": "5ch", "gates": "6ch", "starbase": "6ch",
                            "overseer": "calc(6ch + 5.28px)"}         # its row spaces the letters by .88 px, counted too (#164)


def test_the_odometer_row_rules_hold_in_every_sheet() -> None:
    """#122, the rules (the stand-in's odometer step and the History window test hold what they draw): in each look's sheet
    the odometer's column is never narrower than its digits (minmax(min-content, 1.7fr)), and the odometer keeps room for
    ODOMETER_RESERVE digits, their group signs and the gaps between them (as wide as the sheet's own digit, sign and gap), so
    the column does not move when the total replaces the placeholder; in a narrow window (up to 1000 px) the row is one
    column and the comparison drops its divider, in a rule after the plain ones (so they cannot undo it, as they did in
    nostromo), and so with a total of page_checks.js's ODO_LONG[0] digits or more in a page up to ODO_LONG[1] px wide;
    outside English a word longer than the comparison's line breaks, in its sentence and its unit; and a placeholder's figure
    in the facts under the odometer is as wide as a real one of about six characters (ODOMETER_PENDING_FIGURE; the active
    days' three), so the facts take as many lines before the report lands as after (#122's review: nothing moves)."""
    checks_js = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    digits, page = json.loads(re.search(r"^var ODO_LONG = (\[\d+, \d+\]);$", checks_js, re.M).group(1))
    long_row = f".nm-odo-row:has(.nm-od-d:nth-child({digits} of .nm-od-d))"
    for theme_id in THEME_IDS:
        css = THEME_CSS[theme_id]
        row_at, row = css_rule_body(css, ".nm-odo-row")
        assert "grid-template-columns: minmax(min-content, 1.7fr) minmax(0, 1fr);" in row, theme_id
        narrow_at, narrow = css_rule_body(css, ".nm-odo-row", "@media (max-width: 1000px)")
        assert narrow.strip() == "grid-template-columns: minmax(0, 1fr);" and narrow_at > row_at, theme_id
        compare_at, compare = css_rule_body(css, ".nm-compare")
        divider = "box-shadow: none" if theme_id == "night_city" else "border-left: 0"
        narrow_at, narrow = css_rule_body(css, ".nm-compare", "@media (max-width: 1000px)")
        assert divider in narrow and "padding-left: 0" in narrow and narrow_at > compare_at, theme_id
        assert css_rule_body(css, long_row, f"@media (max-width: {page}px)")[1].strip() == "grid-template-columns: minmax(0, 1fr);", theme_id
        long_compare = css_rule_body(css, long_row + " > .nm-compare", f"@media (max-width: {page}px)")[1]
        assert divider in long_compare and "padding-left: 0" in long_compare, theme_id
        digit = re.search(r"(?:^|; )width: ([\d.]+em);", css_rule_body(css, ".nm-od-d")[1]).group(1)
        sign = re.search(r"(?:^|; )width: ([\d.]+em);", css_rule_body(css, ".nm-od-sep")[1]).group(1)
        odo = re.findall(r"^\.nm-odo \{([^}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S), re.M)
        assert len(odo) == 2, theme_id
        gap = re.search(r"(?:^| )gap: (\d+px);", odo[0]).group(1)
        signs = (ODOMETER_RESERVE - 1) // 3
        assert odo[1].strip() == (f"min-width: calc({ODOMETER_RESERVE} * {digit} + {signs} * {sign} + "
                                  f"{ODOMETER_RESERVE + signs - 1} * {gap});"), theme_id
        rules = dict(outside_english_rules(theme_id))
        assert rules.get(":root:not(:lang(en)) :is(.nm-cmp-t, .nm-cmp-u)", "").strip() == "overflow-wrap: break-word;", theme_id
        scope = ".nm-card " if theme_id == "gates" else ""
        pending = css_rule_body(css, f"{scope}.nm-odo-facts b[data-pending]")[1].strip()
        assert pending == f"display: inline-block; min-width: {ODOMETER_PENDING_FIGURE[theme_id]};", theme_id
        assert css_rule_body(css, f"{scope}.nm-odo-facts > span:last-child b[data-pending]")[1].strip() == (
            "min-width: calc(3ch + 2.64px);" if theme_id == "overseer" else "min-width: 3ch;"), theme_id
        # #164: a group sign stands at its cell's middle in the looks whose number face gives it a wider room than the cell
        if theme_id in ("starbase", "overseer"):
            assert "display: flex; justify-content: center;" in css_rule_body(css, ".nm-od-sep")[1], theme_id


def test_a_long_figure_and_a_percents_sign_read_as_one_in_the_new_looks() -> None:
    """#167, the rules the page probe's figureFaults() measures: Dominion's tiles count on its face's own width a character,
    Republic's pink key draws the percent sign in the key's ink, and where the locale writes a space before the sign (French,
    Spanish) Overseer and Dominion's key narrow it, a figure's full space being as wide as a digit; Turkish writes the sign first."""
    starbase, overseer = read("themes/starbase.css"), read("themes/overseer.css")
    for selector, characters, most in ((".nm-stat-v:not(.is-text)", 6, 26), (".nm-stat-v.is-big:not(.is-text)", 5, 36)):
        rule = css_rule_body(starbase, f':root[data-variant="dominion"] {selector}')[1].strip()
        assert rule == f"font-size: clamp(16px, calc(100cqw / (.62 * var(--n, {characters}))), {most}px);"
    assert css_rule_body(starbase, ':root[data-variant="republic"] .nm-plan > .nm-big.m > small')[1].strip() == "color: inherit;"
    assert ':is([data-variant="dominion"] .nm-plan > .nm-big.m:has(> small)) { word-spacing: -.35em; }' in starbase
    assert css_rule_body(overseer, ":root:not(:lang(en)) .nm-big:has(> small)")[1].strip() == "word-spacing: -.5em;"
    assert css_rule_body(overseer, ":root:lang(tr) .nm-big > small")[1].strip() == "margin: 0 2px 0 0;"


def test_the_odometers_facts_wait_in_the_words_real_counts_take() -> None:
    """#164: before History's report lands its counts are 0, and French writes 0 with its singular ("0 requête"), some 10 px
    narrower than the plural that lands: each counted fact takes its words from a count of 2 until then."""
    assert "var words = function (value) { return skel ? 2 : countOf(value); };" in APP
    for fact, count in (("requests", "od.requests"), ("output", "od.output_tokens"), ("active_days", "h.active_days")):
        assert f'tHtmlPlural("history.odometer.{fact}", words({count}), {{' in APP, fact
    for lang in ("en", "es", "fr", "tr"):                   # the form 2 takes, and nearly every real count
        table = json.loads((WEBUI / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        for fact in ("requests", "output", "active_days"):
            assert "other" in table[f"history.odometer.{fact}"], (lang, fact)


# ── The sidebar as laid out before #124 ───────────────────────────────────────────────────────────────────────────────

# Every look's sidebar as the code at c07f51d laid it out in headless Chromium: tests/browser/page_probe.js --steps sidebar
# --record-sidebar on a git archive of that code (tests/fixtures/sidebar_layout.json), on the Overview in English, the
# pseudo-locale and French, in the narrow window and in 1017, 1060 and 1200 px wide windows 480 to 780 px tall, in a browser
# whose scrollbars take no room (hidden) and in one whose scrollbars take room as WebView2's do (classic); each view
# sidebar()'s reading (tests/browser/page_checks.js). Never re-recorded: held to the sha256 it was made with (the recorder's
# LF form).
SIDEBAR_RECORD_SHA = "baa02025d2892f6e64175e06da9252073e6c05f4bba8db723fc6a75b40c48464"
SIDEBAR_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "sidebar_layout.json").read_text(encoding="utf-8"))
SIDEBAR_FIELDS = ["dir", "w", "cw", "sw", "ch", "sh", "bar", "hbar", "end", "lines", "tabs", "blocks"]


def test_the_sidebar_record_is_as_its_recorder_made_it() -> None:
    """#124's record is never re-recorded or edited: the file is, byte for byte, what page_probe.js --record-sidebar wrote on
    the code at c07f51d (in the recorder's LF form)."""
    data = (FIXTURES_DIR / "sidebar_layout.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == SIDEBAR_RECORD_SHA, "sidebar_layout.json is not the file its recorder made"


def test_the_sidebar_record_is_whole() -> None:
    """The sidebar record holds every look in English, the pseudo-locale and French at each of its windows (the narrow one,
    where every sidebar is a row, and 1017, 1060 and 1200 px wide from 480 to 780 px tall), in both browsers: sidebar()'s
    fields, seven tabs and four blocks each, its end reachable. In the hidden browser no scrollbar takes room and no
    sidebar runs past its inner width; in the classic one a sidebar shows its scrollbar where it is taller than its box, and
    where none shows it is laid out as in the hidden one. It holds #124 as found: night_city's sidebar (200 px wide, its
    tabs 186 px in items 10 px in from its left edge) is 196 px wide inside, so wherever its thin scrollbar shows (10 px:
    190 px inside, as WebView2 measured it at 1060 x 640) it runs 6 px past and a sideways scrollbar shows too: in English
    and French in the windows up to 640 px tall, in the pseudo-locale in every two-column window, the default one included.
    nostromo's and gates' sidebars never run past (nostromo 192 px inside with its 15 px scrollbar at 1060 x 640, gates 222
    px at 1060 x 560). English and French tabs take one line, the pseudo-locale's two at most; no tab's words run into its
    padding; night_city's narrow row has a pseudo tab wider than 186 px."""
    record = SIDEBAR_RECORD
    assert record["_about"].startswith("The sidebar as the dashboard laid it out before #124 (the code at c07f51d")
    assert record["modes"] == ["hidden", "classic"]
    sizes = record["sizes"]
    columns = [f"{w}x{h}" for w in (1017, 1060, 1200) for h in (480, 520, 560, 600, 640, 680, 700, 720, 760, 780)]
    assert sizes == ["720x480"] + columns
    views = record["views"]
    looks = ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light"]
    assert list(views) == [f"{mode}|{look}|{lang}|{size}" for mode in record["modes"] for look in looks
                           for lang in ("en", "pseudo", "fr") for size in sizes]
    scrolls: dict[tuple[str, str], list[str]] = {}
    for key, view in views.items():
        mode, look, lang, size = key.split("|")
        assert list(view) == SIDEBAR_FIELDS and len(view["blocks"]) == 4, key
        assert len(view["tabs"]) == 7 and all(list(tab) == ["a", "li", "lines", "room"] for tab in view["tabs"]), key
        assert view["dir"] == ("row" if size == "720x480" else "column") and view["end"] <= 0, key
        assert view["lines"] in ((1, 2) if lang == "pseudo" else (1,)), key
        assert all(tab["room"] >= 0 for tab in view["tabs"]), key
        if mode == "hidden":
            assert view["bar"] == view["hbar"] == 0 and view["sw"] <= view["cw"], key
        else:
            assert (view["bar"] > 0) is (view["dir"] == "column" and view["sh"] > view["ch"]), key
            if view["bar"]:
                scrolls.setdefault((look, lang), []).append(size)
            else:
                assert view == views[f"hidden|{look}|{lang}|{size}"], key
        if look in ("night_city", "edgerun") and view["dir"] == "column":
            assert view["w"] == 200 and view["sw"] == max(view["cw"], 196), key
            assert all(tab["a"][2] == 186 and tab["li"][2] == view["cw"] - 10 for tab in view["tabs"]), key
            assert (view["sw"] > view["cw"]) is (view["bar"] > 0), key
            if view["bar"]:
                assert (view["cw"], view["bar"], view["hbar"]) == (190, 10, 10), key
        if look not in ("night_city", "edgerun"):
            assert view["sw"] <= view["cw"] and view["hbar"] == 0, key
    for look in ("night_city", "edgerun"):
        for lang in ("en", "fr"):
            assert scrolls[(look, lang)] == [size for size in columns if int(size.split("x")[1]) <= 640], (look, lang)
        assert scrolls[(look, "pseudo")] == columns, look
        assert max(tab["a"][2] for tab in views[f"hidden|{look}|pseudo|720x480"]["tabs"]) > 186, look
    nostromo, gates = views["classic|nostromo|en|1060x640"], views["classic|gates-dark|en|1060x560"]
    assert (nostromo["cw"], nostromo["bar"], gates["cw"], gates["bar"]) == (192, 15, 222, 10)
    assert views["classic|gates-dark|en|1060x640"]["bar"] == 0


def test_the_sidebar_rules_keep_night_citys_tabs_inside_it() -> None:
    """#124, the rules (the stand-in's sidebar step and the sidebar window test hold what they draw): night_city's sidebar
    scrolls up and down, never sideways (overflow: hidden auto, its thin scrollbar kept); a tab, 10 px in from its left edge,
    is 186 px but leaves its item 3 px for its hover jitter's first step (max-width: calc(100% - 3px): 177 px while the 10 px
    scrollbar shows, 186 px, as before, where none does), and its right padding gives back 6 px of that while the scrollbar
    shows (16 px, as before, in a 190 px item; 10 px in a 180 px one); in the narrow row a tab is as wide as its words
    (width: auto, max-width: none) with its own padding. nostromo's and gates' tabs set no width of their own: they follow
    their item, as before."""
    css = THEME_CSS["night_city"]
    nav = css_rule_body(css, ".nm-nav")[1]
    assert " overflow: hidden auto;" in nav and " scrollbar-width: thin;" in nav
    assert css_rule_body(css, ".nm-menu li")[1].strip() == "margin-left: 10px;"
    assert " width: 186px; max-width: calc(100% - 3px); height: 34px; padding: 0 clamp(10px, calc(100% - 174px), 16px) 0 22px;" in css_rule_body(css, ".nm-menu a")[1]
    assert css_rule_body(css, ".nm-menu a", "@media (max-width: 1000px)")[1].startswith(" width: auto; max-width: none; height: 28px; padding: 0 16px;")
    for theme_id in ("nostromo", "gates"):
        assert not re.search(r"(?:^|[\s;])(?:min-|max-)?width:", css_rule_body(THEME_CSS[theme_id], ".nm-menu a")[1]), theme_id


# ── The Overview's cost card as found (#112) ──────────────────────────────────────

# The Overview's cost card as the code at 7b9aab7 laid it out in headless Chromium: tests/browser/page_probe.js --steps cost
# --record-cost on a git archive of that code (tests/fixtures/cost_card_layout.json), every look in English, the pseudo-locale
# and French, at each window of the cost step, in each of costStress()'s modes (tests/browser/page_checks.js): as shown, with
# the widest figure in both tiles and the big figure, with it in the second tile only, and in English with English's known
# "$1000.0K". Never re-recorded: held to the sha256 it was made with (the recorder's LF form).
COST_RECORD_SHA = "4e79e87da0aad211dd1a455f140bea6d7131619fa69042cf30144e79ef60e21f"
COST_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "cost_card_layout.json").read_text(encoding="utf-8"))
COST_LOOKS = ["nostromo", "night_city", "edgerun", "gates-dark", "gates-light"]
COST_FIELDS = ["vw", "vh", "lang", "n", "heroPx", "costL", "hero", "multiple", "plan", "planMin", "planUnder", "tiles", "stacked",
               "colGap", "need", "room", "card", "clip", "bottom", "mode"]


def test_the_cost_record_is_as_its_recorder_made_it() -> None:
    """#112's record is never re-recorded or edited: the file is, byte for byte, what page_probe.js --record-cost wrote on the
    code at 7b9aab7 (in the recorder's LF form)."""
    data = (FIXTURES_DIR / "cost_card_layout.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == COST_RECORD_SHA, "cost_card_layout.json is not the file its recorder made"


def cost_runs_past(view: dict[str, Any]) -> dict[str, bool]:
    """What runs past in a view of the cost record: a tile's figure past its tile's content box (by more than 0.5 px) or its own
    box (sw > cw + 1), the first tile's figure over the second's (side by side), the plan block's multiple or the big figure
    past the cost column (0.5 px)."""
    tiles = view["tiles"]
    first, second = tiles[0]["figure"]["rect"], tiles[1]["figure"]["rect"]
    return {
        "tile": any(t["figure"]["rect"][0] + t["figure"]["rect"][2] > t["inner"][1] + 0.5 or t["figure"]["sw"] > t["figure"]["cw"] + 1
                    for t in tiles),
        "over": not view["stacked"] and first[0] + first[2] > second[0],
        "multiple": view["multiple"] is not None and view["multiple"][0] + view["multiple"][2] > view["costL"][1] + 0.5,
        "hero": view["hero"][0] + view["hero"][2] > view["costL"][1] + 0.5,
    }


def test_the_cost_record_is_whole() -> None:
    """The cost record holds every look in English, the pseudo-locale and French at each window of the cost step (every 10 px
    from 1010 to 1200 px wide and 1017, 640 px tall; the default window, the narrow one and 1400 x 900) in each mode: costCard()'s
    fields, two tiles each, the page the window less its frame. The widest figure is English's own in English ("$99.9K" in
    Nostromo, "$99.9M" where a proportional font draws it wider) and outside English the widest drawn of English's and
    COST_WIDEST's (Spanish's "99,9 mil$", in Gates Turkish's "99,9 Mn$"); the browser wrote COST_WIDEST's figures (its
    Turkish "$" first). It holds the card as found before #112: the tiles side by side in a grid and Nostromo's plan block
    beside the figure everywhere; English's widest fits every look at every size, and so do the figures as shown in every
    language; English's "$1000.0K" runs past its tile in Nostromo from 1017 to 1190 px and in Night City from 1017 to 1150 px;
    outside English the widest runs past its tile (into the next one's figure in Nostromo) in Nostromo at every two-column
    window up to the default one but not at 1400 x 900, in Night City up to 1130 px, in Gates never, and Nostromo's multiple
    runs past the column up to 1190 px; in one column (1010 x 640, 720 x 480) nothing runs past; and the card cuts its
    content (4 px) only in Gates' pseudo-locale with the widest figure at 1120 to 1140 px."""
    record = COST_RECORD
    assert record["_about"].startswith("The Overview's cost card as the dashboard laid it out before #112 (the code at 7b9aab7")
    sizes = record["sizes"]
    assert sizes == [f"{w}x640" for w in sorted({1017, *range(1010, 1201, 10)})] + ["1200x780", "720x480", "1400x900"]
    modes = {"en": ["shown", "widest", "beside", "known"], "pseudo": ["shown", "widest", "beside"], "fr": ["shown", "widest", "beside"]}
    assert record["modes"] == modes
    views = record["views"]
    assert list(views) == [f"{look}|{lang}|{mode}|{size}" for look in COST_LOOKS for lang in modes for mode in modes[lang] for size in sizes]
    checks_js = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    widest = json.loads(re.search(r"^var COST_WIDEST = (\{.*\});$", checks_js, re.M).group(1).replace("fr:", '"fr":')
                        .replace("es:", '"es":').replace("tr:", '"tr":'))
    width = lambda size: int(size.split("x")[0])
    for key, view in views.items():
        look, lang, mode, size = key.split("|")
        w, h = map(int, size.split("x"))
        assert list(view) == COST_FIELDS + {"widest": ["widths", "writes"], "beside": ["widths"]}.get(mode, []), key
        assert len(view["tiles"]) == 2 and all(list(tile) == ["box", "inner", "label", "figure", "minW"] for tile in view["tiles"]), key
        assert (view["vw"], view["vh"], view["lang"], view["mode"]) == (w - 16, h - 39, lang, mode), key
        assert view["stacked"] is False and abs(view["need"] - (view["tiles"][0]["minW"] + view["colGap"] + view["tiles"][1]["minW"])) < 0.11, key
        texts = [tile["figure"]["text"] for tile in view["tiles"]]
        if mode == "widest":
            want = ("$99.9K" if look == "nostromo" else "$99.9M") if lang == "en" else ("99,9\u00a0Mn$" if look.startswith("gates") else "99,9\u00a0mil$")
            assert texts == [want, want] and view["n"] == len(want), key
            assert [view["writes"][x][0] for x in ("fr", "es")] == [widest["fr"], widest["es"]], key
            assert view["writes"]["tr"][1] in (widest["tr"], "$" + widest["tr"][:-1]), key
        if mode == "known":
            assert texts == ["$1000.0K", "$1000.0K"] and view["n"] == 8, key
        if mode == "beside":
            assert texts[1] == views[f"{look}|{lang}|widest|{size}"]["tiles"][0]["figure"]["text"], key
            assert texts[0] == ("$5.96" if lang in ("en", "pseudo") else "5,96$"), key
        if mode == "shown" and lang == "pseudo":
            assert texts == [tile["figure"]["text"] for tile in views[f"{look}|en|shown|{size}"]["tiles"]], key    # English's money
        assert view["planUnder"] is {"nostromo": False, "night_city": True, "edgerun": True}.get(look, view["planUnder"]), key
        past = cost_runs_past(view)
        if mode == "shown" or (lang == "en" and mode != "known") or width(size) < 1017:
            assert not any(past.values()), (key, past)
    two = [size for size in sizes if 1017 <= width(size) <= 1200]
    tile_past = {"nostromo": two, "night_city": [size for size in two if width(size) <= 1130 and size.endswith("x640")], "gates-dark": []}
    known_past = {"nostromo": [size for size in two if width(size) <= 1190 and size.endswith("x640")],
                  "night_city": [size for size in two if width(size) <= 1150 and size.endswith("x640")], "gates-dark": []}
    for theirs, same in (("edgerun", "night_city"), ("gates-light", "gates-dark")):
        tile_past[theirs], known_past[theirs] = tile_past[same], known_past[same]
    found = lambda look, lang, mode, what: [size for size in sizes if cost_runs_past(views[f"{look}|{lang}|{mode}|{size}"])[what]]
    for look in COST_LOOKS:
        assert found(look, "en", "known", "tile") == known_past[look], look
        for lang in ("pseudo", "fr"):
            assert found(look, lang, "widest", "tile") == found(look, lang, "beside", "tile") == tile_past[look], (look, lang)
            assert found(look, lang, "widest", "over") == (two if look == "nostromo" else []), (look, lang)
            assert found(look, lang, "beside", "over") == [], (look, lang)
            assert found(look, lang, "widest", "multiple") == (tile_past["nostromo"][:-2] if look == "nostromo" else []), (look, lang)
            assert found(look, lang, "widest", "hero") == [], (look, lang)
    clipped = [key for key, view in views.items() if view["clip"] > 0 or view["bottom"] < 4]
    assert clipped == [f"{look}|pseudo|widest|{w}x640" for look in ("gates-dark", "gates-light") for w in (1120, 1130, 1140)]


# ── The form pages' English (#100) ────────────────────────────────────────────────

# Settings (every card, the theme picker and the guard card among them, and the status line under them), About and the
# sign-in help before #100 moved their words into the catalog, as a person sees them in each of the five looks:
# tests/page_words.js --record-forms on the code at 70a1783 (tests/fixtures/page_words_english_forms.json), from the same
# frozen answers as #98's and #99's records. Never re-recorded: held to the sha256 it was made with (the recorder's LF form).
FORMS_RECORD_SHA = "5ace4add459d9c807a852329a15c634b3e70183042fb76ae0b384c2a48541681"
FORMS_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "page_words_english_forms.json").read_text(encoding="utf-8"))
FORMS_AS_RECORDED = page_views(FORMS_RECORD)
# #104, the owner's change (2026-12-10): Settings' language help says what Apply has done since #115, no longer that it reloads
# the dashboard. The record is never edited: its strings are read with the sentence old for new
# (tests/fixtures/english_approved_104.json, which test_server.py's forms tests and the stand-in read too).
ENGLISH_APPROVED_104: list[tuple[str, str]] = [
    (was, now) for was, now in json.loads((FIXTURES_DIR / "english_approved_104.json").read_text(encoding="utf-8"))["forms"]]
for _was, _now in ENGLISH_APPROVED_104:
    FORMS_RECORD = dict(FORMS_RECORD, strings=[text.replace(_was, _now) for text in FORMS_RECORD["strings"]])
FORMS_THEN = page_views(FORMS_RECORD)
# The regions each page's view holds: Settings' and About's cards by their data-card, and the parts above Overview's cards
# (the sign-in help is its status banner)
FORMS_REGIONS = {
    "settings": ["top:head", "card:theme", "card:widgets", "card:data-plan", "card:alerts", "card:guard", "card:system", "top:set-status"],
    "about": ["top:head", "top:about-update", "card:about-app", "card:about-links", "card:about-credits", "card:about-fonts",
              "card:about-supporters"],
    "overview": ["top:hazard", "top:head", "top:status"],
}
# What the status line says once each change is saved (labelFor, a theme's or an accent's name, the mode), by case, in
# Nostromo; in Gates the theme picker's own words (its accents and modes) and the Night City card's line (#100's start
# comment; since #101 Gates shows the line as written: FORMS_APPROVED_101)
FORMS_TOGGLES = ("show_floating", "show_taskbar", "float_transparent_bg", "float_text_fx", "taskbar_transparent_bg", "taskbar_text_fx",
                 "hide_floating_in_fullscreen", "reduce_motion", "alerts_enabled", "alert_on_threshold", "alert_on_reset",
                 "alert_on_credits", "guard_enabled", "launch_on_startup", "check_updates")
FORMS_FIELDS = ("show_scoped_rows", "poll_interval_ms", "billing_day", "plan_price_override", "guard_session_cap", "guard_weekly_cap",
                "guard_scoped_cap", "guard_resume_stagger_s")
FORMS_GUARD_WORDS = {"guard_enabled": "USAGE GUARD", "guard_session_cap": "SESSION CAP", "guard_weekly_cap": "WEEKLY CAP",
                     "guard_scoped_cap": "MODEL WEEKLY CAP", "guard_resume_stagger_s": "STAGGER"}
FORMS_SAVED = {
    **{("saved-" + key, "nostromo"): "SAVED " + FORMS_GUARD_WORDS.get(key, key.replace("_", " ").upper())
       for key in FORMS_TOGGLES + FORMS_FIELDS},
    ("saved-quiet-hours-on", "nostromo"): "SAVED QUIET HOURS", ("saved-quiet-hours-off", "nostromo"): "SAVED QUIET HOURS",
    ("saved-quiet-hours-changed", "nostromo"): "SAVED QUIET HOURS", ("saved-level-added", "nostromo"): "SAVED ALERT LEVELS",
    ("saved-level-removed", "nostromo"): "SAVED ALERT LEVELS", ("saved-language", "nostromo"): "SAVED LANGUAGE",
    ("saved-theme-nostromo", "nostromo"): "SAVED NOSTROMO", ("saved-theme-night_city", "nostromo"): "SAVED NIGHT CITY",
    ("saved-theme-gates", "nostromo"): "SAVED GATES", ("saved-theme-night_city", "gates-dark"): "Saved night city",
    **{(f"saved-accent-{i + 1}", "nostromo"): "SAVED " + name
       for i, name in enumerate(["RAY TUBE", "TERMINAL", "STATIC", "ALERT", "CRYO", "PLASMA"])},
    **{(f"saved-accent-{i + 1}", "night_city"): "SAVED " + name for i, name in enumerate(["BLACKWALL", "RELIC", "EDGERUN", "MOX"])},
    **{(f"saved-accent-{i + 1}", "gates-dark"): "Saved " + name
       for i, name in enumerate(["system", "blue", "teal", "purple", "rose", "orange", "green"])},
    **{(f"saved-mode-{mode}", "gates-light"): "Saved mode " + mode for mode in ("system", "dark", "light")},
    ("saving", "nostromo"): "SAVING FLOAT TRANSPARENT BG\u2026", ("not-saved", "nostromo"): "NOT SAVED: INVALID VALUE FOR BILLING_DAY",
    ("not-saved-capitals", "nostromo"): "NOT SAVED: INVALID VALUE FOR SETTING 'SHOW_FLOATING': NONETYPE NONE",
    ("not-saved-capitals", "gates-dark"): "Not saved: invalid value for setting 'show_floating': nonetype none",
    ("not-saved-http", "nostromo"): "NOT SAVED: HTTP 502", ("not-saved-lost", "nostromo"): "NOT SAVED: THE DASHBOARD LOST ITS LINK",
    ("refresh-requested", "nostromo"): "REFRESH REQUESTED", ("refresh-failed", "nostromo"): "REFRESH FAILED: INTERNAL ERROR",
    ("refresh-failed-501", "nostromo"): "REFRESH FAILED: REFRESH IS NOT AVAILABLE",
    ("refresh-failed-http", "nostromo"): "REFRESH FAILED: HTTP 502", ("refresh-lost", "nostromo"): "REFRESH FAILED: THE DASHBOARD LOST ITS LINK",
    ("guard-resume", "nostromo"): "RESUME REQUESTED", ("guard-resume-failed", "nostromo"): "RESUME FAILED: COULD NOT RECORD THE RESUME REQUEST",
    ("guard-resume-failed-http", "nostromo"): "RESUME FAILED: HTTP 502",
    ("guard-resume-lost", "nostromo"): "RESUME FAILED: THE DASHBOARD LOST ITS LINK",
}
# The English words of Settings, the guard card, the theme picker, the sign-in help and About and their shared tables at
# 70a1783 (app.js's display literals, each piece of markup apart, entities read; the attributes people read among them;
# four are a literal with its number: DAY 1, DAY 31, 2 MIN and a level's remove button): every one is in some view of the
# record, so moving it into the catalog is held by the record.
FORMS_LITERALS = (
    # the shared tables and constants (the select's minutes, the guard's words, the sign-in help's, About's basis)
    "1 MIN", "5 MIN", "10 MIN", "15 MIN", "30 MIN", "60 MIN",
    "When plan usage reaches a cap, working Claude sessions are told to wrap up, and sessions that wait are woken when every limit is under its cap again. Nothing is blocked.",
    "Adds a quick check after each tool call (about a quarter of a second).",
    "USAGE GUARD", "SESSION CAP", "WEEKLY CAP", "MODEL WEEKLY CAP", "STAGGER",
    "INSTALLED", "PARTLY INSTALLED", "NOT INSTALLED", "UNKNOWN", "REGISTERED", "NOT REGISTERED", "A DIFFERENT PROGRAM",
    "irm https://claude.ai/install.ps1 | iex", '& "$env:USERPROFILE\\.local\\bin\\claude.exe"',
    "Copy the install command", "Copy the command that starts Claude Code", "NO CLAUDE SIGN-IN YET",
    "The monitor reads your plan's limits through the sign-in that Claude Code saves on this PC. Signing in to Claude Code once is enough, even if you use Claude on the web or in the Claude app. Claude Code needs a paid plan such as Pro or Max.",
    "Claude Code renews the sign-in when you use it. If the monitor later says the sign-in has expired, send Claude Code a message.",
    "Still no sign-in found.", "Still no working sign-in.", "Could not check just now. Try again.", "Claude Code",
    "API-equivalent at list prices", "HTTP",
    # Settings: the cards, the rows, the hints and the switches
    "OFF", "ON", "Alerts", "Windows notifications from the tray",
    "Show a Windows notice when a limit reaches a level or starts over. Off silences every alert below.", "Levels",
    "A notice appears the first time a limit reaches each level in its window. One to five levels, each from 1 to 100.",
    "Alert levels", "New level, percent", "Add level", "Level reached", "Notify when a limit reaches one of the levels above.",
    "Limit reset", "Notify when a limit window starts over.", "Usage credits in use",
    "Notify, at most once a day, when usage credits start being spent. That is real money.", "Quiet hours",
    "No notices between these times. They may cross midnight.", "Quiet hours start", "to", "Quiet hours end", "Theme",
    "Widgets and display", "Widgets & display", "floating and taskbar", "Floating widget", "Show the always-on-top widget on the desktop.",
    "Taskbar strip", "Show the strip beside the clock.", "Transparent widget", "No plate behind the floating widget.",
    "Widget text effects", "Glow and flicker on the floating widget.", "Transparent strip", "No plate behind the taskbar strip.",
    "Strip text effects", "Glow on the taskbar strip.", "Hide in fullscreen", "Hide the floating widget while an app is fullscreen.",
    "Scoped rows", "Show rows for scoped limits on the widget.", "AUTO", "ALWAYS", "NEVER", "Reduce motion",
    "Stop the boot sequences, page entrances, hover effects (here and on the desktop widgets), flicker, blinking and the rotating comparison.",
    "Data and plan", "Data & plan", "how often, and what you pay", "Fetch usage every",
    "How often the usage API is asked. The minimum is one minute.", "Billing day",
    "The day of the month your billing cycle starts. Blank uses the calendar month.", "CALENDAR MONTH", "DAY 1", "DAY 31",
    "Plan price override", "Refresh now", "System", "start-up and updates", "Start with Windows", "2 MIN", "a month",
    "no price known", "USD a month. Blank uses the detected price (", "Dev instance: this is not saved to Windows.",
    "Run the monitor when you sign in.", "Remove the 80 percent level", "No levels set",
    # the guard card
    "Usage guard", "tells working sessions to wrap up", "Arm the guard", "Session cap",
    "Percent of the 5-hour session limit, 1 to 100. Blank leaves it unwatched.", "Weekly cap",
    "Percent of the weekly limit, 1 to 100. Blank leaves it unwatched.", "Model weekly cap",
    "Percent of a model\u2019s own weekly limit, such as Fable\u2019s, 1 to 100. Blank leaves it unwatched.", "Stagger",
    "Seconds between waking the sessions that wait, so they do not all start at once. 0 to 600.", "Status", "One-click setup",
    "Adds the hooks and the MCP tool to Claude Code for you. Your other settings keep their values, a backup is kept, and the file is saved in a standard layout.",
    "the session limit", "the weekly limit", "each model\u2019s weekly limit", "ARMED",
    "Watching the session limit at 95% and the weekly limit at 90%. Every watched limit is under its cap.", "Resume now",
    "CONVERSATION +", "CONVERSATION", "ONLY", "SESSION", "The dashboard could not get the guard\u2019s status from the monitor.",
    "The guard is off. Nothing is watched, and no session is told anything.", "Watching", ". Every watched limit is under its cap.",
    "No cap is set, so no limit is watched. Set at least one cap above.", "HOLDING",
    "A cap was reached. Working sessions are told once to wrap up, and sessions that wait wake when every watched limit is under its cap again.",
    "The hooks are not all installed, so sessions may not be told: press Install below.", "OF A", "CAP", "RESUMES",
    "NO RESET TIME KNOWN", "\u00b7 IN", "\u00b7 NOW", "TOLD THIS EPISODE", "NONE YET", "unknown session", "AND", "MORE", "NOT TOLD",
    "1 CONVERSATION: ITS AGENTS WERE", ": THEIR AGENTS WERE", "WATCHING", "SINCE", "WAITING", "NONE", "unknown folder",
    "Resuming\u2026", "PARTLY INSTALLED (", "OF", "NOT FOUND", "VERSION UNKNOWN", "\u00b7 NEEDS", "OR NEWER", "Removed.", "Installed.",
    "Nothing to change.", "Partly done.", "Backup:", "To do it by hand, run:", "HOOKS", "MCP TOOL", "CLAUDE CODE",
    "Setup is not available here.", "Set it up by hand instead:", "docs/AGENT_HOOK.md", "is older than",
    ", which the hooks need. Update it with", "Installing\u2026", "Install", "Removing\u2026", "Remove", "RESUME REQUESTED",
    "RESUME FAILED", "RESUME FAILED: THE DASHBOARD LOST ITS LINK", "The monitor could not run setup (",
    "The dashboard lost its link to the monitor.",
    # the theme picker
    "Themes load with the dashboard.", "MODE",
    # the sign-in help
    "Claude sign-in", "Copied", "Press Ctrl+C", "Copy", "Copied to the clipboard", "Press Ctrl+C to copy the selected command",
    "Open PowerShell: press Start and type PowerShell.", "Install Claude Code:",
    "If it warns that a folder is not in your PATH, carry on. The next step does not need it.", "Start Claude Code:",
    "Then sign in with your Claude account in the browser that opens.", "Come back here and press Check again.",
    "Only a new sign-in fixes this. Run", "in PowerShell, type", "/login", "and sign in, then press Check again.",
    "Claude Code renews the sign-in when you use it. Send it a message, or run", "in PowerShell, then press Check again.",
    "If PowerShell says", "is not recognized, or the Claude app opens instead, run this:", "Checking\u2026", "Check again",
    "More in the README",
    # About
    "Nostromo", "Michroma", "IBM Plex Mono", "VT323", "Night City", "Chakra Petch", "Rajdhani", "Share Tech Mono",
    "Gates uses fonts from your own Windows install (Segoe UI Variable, Segoe Fluent Icons and Cascadia Mono, with Segoe UI and Consolas as fallbacks) and bundles none.",
    "The licence text of each bundled font sits beside it in the app\u2019s fonts folder.", "Claude Usage Monitor",
    "A local monitor for Claude Code plan limits. It reads the usage API with your existing Claude Code sign-in,",
    "and your own transcripts. It never sends a model request.", "Free and open source, under the MIT licence.",
    "Cost figures are", ": what the same tokens would cost at the published API prices.",
    "They are not amounts billed to your plan. Only the usage credits card shows real money.", "Links", "opens in your browser",
    "Repository on GitHub", "Issues: report a bug", "Support on Patreon", "Credits", "built with Claude Code", "AUTHORS",
    "CHRIS CARPENTER, WITH CLAUDE", "Version 2 was built with Claude Code: Claude Opus 5.5, with Sonnet 5.5 and Haiku 5.5 subagents.",
    "Version 1 was built with Claude Sonnet 4.6.", "Fonts", "SIL Open Font License 1.1", "Supporters", "Thank You",
    "Loading the supporters list\u2026", "VERSION", "\u00b7 DEV", "VERSION --", "the dashboard lost its link", "Reason:",
    "The supporters list is unavailable right now.", "No supporters listed yet.", "List unavailable",
    # the status line and the lines under a field
    "SAVING", "SAVED", "NOT SAVED:", "Not saved:", "NOT SAVED: THE DASHBOARD LOST ITS LINK",
    "Not saved: the dashboard lost its link to the monitor.", "QUIET HOURS", "Enter both times as hours and minutes.",
    "Enter a whole number from 1 to 100.", "is already a level.", "At most five levels. Remove one first.", "ALERT LEVELS",
    "At least one level is needed. Turn \u201cLevel reached\u201d off to stop these alerts.",
    "Enter a price above 0 and up to 10,000, or leave it blank to use the detected price.",
    "Enter a whole number from 1 to 100, or leave it blank to stop watching this limit.",
    "Enter a whole number of seconds from 0 to 600.", "REFRESH REQUESTED", "REFRESH FAILED",
    "REFRESH FAILED: THE DASHBOARD LOST ITS LINK", "LANGUAGE",
)
# Lines the page joins from fragments today, each as Nostromo shows it (its capitals where the page writes them, a session
# id, a path or a reason as it came): the record holds every one, so a line rebuilt from a catalog sentence is held whole.
FORMS_JOINED = (
    # the guard's rows
    "SESSION96% OF A 95% CAP", "FABLE WEEKLY84% OF A 80% CAP", "WEEKLY91.5% OF A 90% CAP", "CLAUDE CODE WEEKLY81% OF A 80% CAP",
    "WEEKLY92% OF A 90% CAP", "LIMIT97% OF A 95% CAP", "RESUMES7:39 PM \u00b7 IN 3 H 27 M", "RESUMESFRI 6:12 PM \u00b7 IN 2 D 2 H",
    "RESUMES4:12 PM \u00b7 NOW", "RESUMESNO RESET TIME KNOWN", "TOLD THIS EPISODE7 CONVERSATIONS", "TOLD THIS EPISODE1 CONVERSATION, 1 AGENT",
    "TOLD THIS EPISODE2 CONVERSATIONS, 5 AGENTS", "TOLD THIS EPISODE4 AGENTS", "TOLD THIS EPISODE2 SESSIONS", "TOLD THIS EPISODE1 SESSION",
    "TOLD THIS EPISODENONE YET", "3f9a1c203:32 PM \u00b7 CONVERSATION + 1 AGENT", "3f9a1c203:32 PM \u00b7 3 AGENTS ONLY",
    "3f9a1c223:40 PM \u00b7 CONVERSATION + 2 AGENTS", "3f9a1c203:32 PM \u00b7 SESSION", "AND 2 MORE", "NOT TOLD1 CONVERSATION: ITS AGENTS WERE",
    "NOT TOLD2 CONVERSATIONS: THEIR AGENTS WERE",
    "WATCHING1 CONVERSATION5d2b7e40SINCE 3:47 PM \u00b7 1 WORKFLOW, 1 AGENT, 1 TEAMMATE, 1 CLOUD SESSION",
    "WATCHING2 CONVERSATIONS5d2b7e40SINCE 3:47 PM \u00b7 2 WORKFLOWS, 2 AGENTS, 2 TEAMMATES, 2 CLOUD SESSIONS5d2b7e41SINCE 3:48 PM",
    "SINCE 3:47 PM \u00b7 1 MONITOR, 2 WORKFLOWSunknown sessionSINCE --", "WATCHING7 CONVERSATIONS", "WAITING7 SESSIONS",
    "WAITING1 SESSIONatlas-web \u00b7 77b0aa10SINCE 3:54 PM", "unknown folderSINCE 4:09 PMunknown folder \u00b7 77b0aa19SINCE 4:10 PM",
    "unknown session4:07 PM \u00b7 CONVERSATION", "WAITINGNONE",
    # the guard's setup
    "HOOKSPARTLY INSTALLED (2 OF 3)MCP TOOLA DIFFERENT PROGRAM", "HOOKSUNKNOWNMCP TOOLUNKNOWN", "HOOKSINSTALLEDMCP TOOLREGISTERED",
    "CLAUDE CODE2.1.94 \u00b7 NEEDS 2.1.287 OR NEWER", "CLAUDE CODEVERSION UNKNOWN", "CLAUDE CODENOT FOUND",
    "HOOKSNOT INSTALLEDMCP TOOLNOT REGISTEREDCLAUDE CODE2.1.160",
    "Claude Code 2.1.94 (C:\\Users\\demo\\AppData\\Roaming\\npm\\claude.cmd) is older than 2.1.287, which the hooks need. Update it with claude update first.",
    "Claude Code 2.1.94 is older than 2.1.287, which the hooks need. Update it with claude update first.",
    'Update it with & "C:\\Users\\demo\\.local\\bin\\claude.exe" update first.',
    "Setup is not available here. One-click setup works in the installed app. This copy runs from source. Set it up by hand instead: docs/AGENT_HOOK.md.",
    "Setup is not available here.  Set it up by hand instead: docs/AGENT_HOOK.md.",
    "Installed. Added the SessionStart hook. Added the UserPromptSubmit hook. Added the PostToolUse hook. Registered the claude-usage MCP tool.",
    "Nothing to change. The hooks were already in place. The claude-usage MCP tool was already registered.",
    "Removed. Removed the SessionStart hook.", "Partly done. Added the SessionStart hook.",
    "Backup: C:\\Users\\demo\\.claude\\settings.json.usage-monitor-backup-20261021-161200",
    "To do it by hand, run: claude mcp add --transport stdio", "The monitor could not run setup (setup install failed).",
    "The monitor could not run setup (HTTP 502).", "INSTALLING\u2026", "REMOVING\u2026", "RESUMING\u2026",
    # Settings'
    "USD a month. Blank uses the detected price (Max 5x, $100 a month).", "USD a month. Blank uses the detected price (no price known).",
    "60 MIN2 MIN", "CALENDAR MONTHDAY 1DAY 2", "80%\u00d790%\u00d7100%\u00d7", "Not saved: invalid value for billing_day.", "Not saved: HTTP 502.",
    "90% is already a level.",
    # About's
    "VERSION 2.3.0", "VERSION 2.3.0 \u00b7 DEV", "VERSION --",
    "Cost figures are API-equivalent at list prices: what the same tokens would cost at the published API prices.",
    "Reason: URLError: <urlopen error timed out>", "Reason: internal error", "Reason: HTTP 502", "Reason: the dashboard lost its link",
    # the sign-in help's
    "Only a new sign-in fixes this. Run claude in PowerShell, type /login and sign in, then press Check again.",
    "Claude Code renews the sign-in when you use it. Send it a message, or run claude in PowerShell, then press Check again.",
    "If PowerShell says claude is not recognized, or the Claude app opens instead, run this:",
)


def test_the_forms_record_is_as_its_recorder_made_it() -> None:
    """#100's record is never re-recorded or edited: the file is, byte for byte, what tests/page_words.js --record-forms wrote
    on the code at 70a1783 (in the recorder's LF form, whatever line ends the checkout gave it)."""
    data = (FIXTURES_DIR / "page_words_english_forms.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == FORMS_RECORD_SHA, "page_words_english_forms.json is not the file its recorder made"


def test_the_forms_record_is_whole() -> None:
    """The record of #100 covers what #100 moves: every card of Settings and the status line under them, every card of About
    and its update slot, and the sign-in help on Overview, in all five looks, with each attribute people read (placeholders
    among them). Its cases reach the page before its first state and after a first poll that failed; a dev instance; the
    themes not loaded; the plan's price known, unknown and overridden; a billing day, an odd poll value, every switch both
    ways, quiet hours, alerts off and no, three and five levels; every state of the guard (pending, lost, refused, before its
    first cycle, an unknown state, off, armed with one, two, three and no caps, watching each kind of work at one and two,
    seven watched, holding with each kind of limit, seven told and seven waiting, agents only, sessions, no reset time, a
    moment left, nobody, odd data) and of Resume now; every state of the one-click setup and every answer to Install and
    Remove; each setting saved (the status line names it), a theme, every accent and Gates' modes; saving, not saved (a
    reason, one with capitals, none, a lost link), Refresh now's lines and every line under a field; About's version and
    supporters list in each state; and the sign-in help in each state, with the copy buttons' and Check again's answers.
    Every English literal of these pages at 70a1783 and every line they join from fragments is in some view, and the status
    line says each setting's words."""
    record = FORMS_RECORD
    assert record["looks"] == PAGE_LOOKS and record["_about"][0].startswith("The form pages' English before #100")
    assert len(record["strings"]) == len(set(record["strings"]))
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in PAGE_LOOKS for page in c["pages"]]
    assert list(FORMS_THEN) == keys
    names = [c["name"] for c in record["cases"]]
    assert len(names) == len(set(names))
    wanted = {"live", "before-state", "first-poll-failed", "dev-instance", "themes-pending", "plan-unknown", "plan-no-price", "plan-override",
              "billing-day-set", "poll-odd", "switches-flipped", "quiet-on", "alerts-off", "levels-none", "levels-five",
              "guard-pending", "guard-lost", "guard-refused", "guard-before-cycle", "guard-unknown-state", "guard-off",
              "guard-armed-one-cap", "guard-armed-three-caps", "guard-armed-no-caps", "guard-armed-waiting", "guard-watching-one",
              "guard-watching-two", "guard-watching-odd", "guard-watching-many", "guard-holding", "guard-holding-weekly",
              "guard-holding-agents", "guard-holding-agents-two", "guard-holding-sessions", "guard-holding-one-session",
              "guard-holding-old-told", "guard-holding-moment", "guard-holding-nobody", "guard-holding-odd", "guard-resume",
              "guard-resuming", "guard-resume-failed", "guard-resume-failed-http", "guard-resume-lost", "setup-installed",
              "setup-partial", "setup-unknown", "setup-no-hooks-field", "setup-too-old", "setup-too-old-no-path", "setup-too-old-command",
              "setup-version-unknown", "setup-not-found", "setup-from-source", "setup-no-reason", "setup-unreadable", "setup-installing",
              "setup-removing", "setup-done-installed", "setup-done-nothing", "setup-done-removed", "setup-done-refused",
              "setup-done-partly", "setup-done-by-hand", "setup-done-http-500", "setup-done-http-502", "setup-done-lost", "saving",
              "not-saved", "not-saved-capitals", "not-saved-http", "not-saved-lost", "refresh-requested", "refresh-failed",
              "refresh-failed-501", "refresh-failed-http", "refresh-lost", "field-price-negative", "field-price-high", "field-cap-high",
              "field-cap-zero", "field-stagger", "field-quiet-times", "field-level-bad", "field-level-duplicate", "field-level-six",
              "field-level-last", "about-no-version", "about-flat", "about-none", "about-loading", "about-unavailable",
              "about-http-500", "about-http-502", "about-lost", "signin-none", "signin-stale", "signin-stale-no-detail",
              "signin-refused", "signin-copy-install", "signin-copy-start", "signin-copy-stale", "signin-copy-refused",
              "signin-copy-throws", "signin-copy-none", "signin-copy-over", "signin-check-busy", "signin-check-still",
              "signin-check-still-stale", "signin-check-still-refused", "signin-check-failed", "signin-check-lost"}
    wanted |= {case for case, _ in FORMS_SAVED}
    assert wanted <= set(names), sorted(wanted - set(names))
    pages_of = {c["name"]: c["pages"] for c in record["cases"]}
    assert all(pages_of[name] == ["settings", "about"] for name in ("live", "before-state", "first-poll-failed", "dev-instance"))
    for c in record["cases"]:
        assert c["pages"] and set(c["pages"]) <= set(FORMS_REGIONS), c
        for look in PAGE_LOOKS:
            for page in c["pages"]:
                view = FORMS_THEN[c["name"] + "|" + look["name"] + "|" + page]
                assert list(view) == FORMS_REGIONS[page], (c, look, page)
                gated = look["theme"] == "gates" and c["name"] in BEFORE_STATE
                assert all(("gates" in r) == gated for r in view.values()), (c, look, page)
    assert all(pages_of[name] == ["overview"] for name in names if name.startswith("signin-"))
    assert all("about" in pages_of[name] for name in names if name.startswith("about-"))
    texts = stats_texts(record)
    folded = texts.casefold()
    missing = [literal for literal in FORMS_LITERALS if literal.casefold() not in folded]
    assert not missing, missing
    nostromo = unescape("\n".join(r["text"] for key, view in FORMS_THEN.items() if key.split("|")[1] == "nostromo" for r in view.values()))
    missing = [line for line in FORMS_JOINED if line not in nostromo]
    assert not missing, missing
    # the status line once each change is saved, as each look said it
    said = {(case, look): FORMS_THEN[f"{case}|{look}|settings"]["top:set-status"]["text"] for case, look in FORMS_SAVED}
    assert said == FORMS_SAVED
    # Gates' placeholders: gates.js sets them in sentence case once the state has come (#100's critic 1)
    placeholders = [value for r in FORMS_THEN["live|gates-dark|settings"].values() for name, value in r["attrs"] if name == "placeholder"]
    assert placeholders == ["Auto", "95", "Off", "Off", "Off", "120"]
    placeholders = [value for r in FORMS_THEN["live|nostromo|settings"].values() for name, value in r["attrs"] if name == "placeholder"]
    assert placeholders == ["AUTO", "95", "OFF", "OFF", "OFF", "120"]


@ui_only
def test_the_stand_in_answers_the_forms_cases_as_the_record_was_made() -> None:
    """#100's stand-in (tests/browser/page_probe.js) answers a real browser as the forms record's small server answered the
    page: tests/page_words.js --worlds forms:<name> prints a forms case's world, the forms world (the guard armed with two caps,
    its setup not done, the made-up supporters list, guard_enabled on) changed by the case, its steps and its pages, and the
    form pages' routes' answers (null: as the small server answers by default) and the clipboard. A name without the prefix
    is still #98's or #99's case, with none of those fields."""
    names = ["forms:live", "forms:setup-too-old", "forms:signin-copy-none", "forms:not-saved", "live"]
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--worlds", ",".join(names)], capture_output=True, text=True,
                         timeout=120, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    worlds = json.loads(run.stdout)
    assert list(worlds) == names
    forms_fields = {"guard", "guardAnswer", "settingsAnswer", "resumeAnswer", "setupResult", "setupAnswer", "supporters",
                    "supportersAnswer", "refreshAnswer", "themesAnswer", "clipboard"}
    assert not forms_fields & set(worlds["live"])
    live = worlds["forms:live"]
    assert forms_fields <= set(live) and live["pages"] == ["settings", "about"] and live["steps"] == []
    assert live["state"]["settings"]["guard_enabled"] is True and live["guard"]["guard"]["state"] == "armed"
    assert (live["guard"]["guard"]["policy"]["session_cap"], live["guard"]["guard"]["policy"]["weekly_cap"]) == (95, 90)
    assert live["guard"]["setup"]["hooks"]["state"] == "missing" and live["supporters"]["tiers"][0]["tier"] == "Example tier one"
    assert all(live[k] is None for k in forms_fields - {"guard", "supporters"})
    old = worlds["forms:setup-too-old"]["guard"]["setup"]["claude"]
    assert (old["version"], old["supported"]) == ("2.1.94", False)
    assert worlds["forms:signin-copy-none"]["clipboard"] == "none" and worlds["forms:signin-copy-none"]["pages"] == ["overview"]
    assert worlds["forms:signin-copy-none"]["steps"] == [{"click": 'button[data-command="install"]'}]
    assert worlds["forms:not-saved"]["settingsAnswer"] == {"status": 400, "body": {"error": "invalid value for billing_day"}}


@pytest.fixture(scope="module")
def forms_words() -> dict[str, Any]:
    """What tests/page_words.js --forms reads off Settings, About and the sign-in help now (one node run for the module, the
    record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--forms"], capture_output=True, text=True, timeout=600,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


# The owner's change (#101, Q1, 2026-12-04): Gates shows the status line as written, as the other looks do, no longer lower-cased by
# gates.js. In the forms record, Settings' status line in both Gates looks of two cases, letter case only: old for new. The table is
# tests/fixtures/gates_status_approved.json's, which the stand-in (tests/browser/page_probe.js) and test_server.py's forms
# capitals judge read too.
GATES_STATUS_APPROVED = json.loads((Path(__file__).resolve().parent / "fixtures" / "gates_status_approved.json").read_text(encoding="utf-8"))
FORMS_APPROVED_101 = {case: (old, new) for case, (old, new) in GATES_STATUS_APPROVED["forms"].items()}
STATUS_REGION = "top:set-status"


def approved_101(key: str, name: str, region: dict[str, Any], table: dict[str, tuple[str, str]]) -> dict[str, Any]:
    """A region of a record as the owner's change of #101 makes it: in Gates' looks, the status line of a case the table names,
    its old text for its new (letter case only); every other region as recorded."""
    case, look, _ = key.split("|")
    if case not in table or name != STATUS_REGION or not look.startswith("gates"):
        return region
    old, new = table[case]
    assert region["text"] == old and recased_alike(old, new), (key, region)
    return dict(region, text=new)


def test_the_language_help_change_is_one_sentence_of_the_language_row() -> None:
    """#104's approved change (ENGLISH_APPROVED_104): the sentence the record holds is the one en.json no longer has, its
    replacement is settings.language.help's own last sentence, and in the record it moves exactly the Widgets card of the
    cases whose Settings show the language row (three strings: the card as each look's case draws it), nothing else."""
    [(was, now)] = ENGLISH_APPROVED_104
    help_line = ENGLISH_CATALOG["settings.language.help"]
    assert help_line.endswith(" " + now) and was not in help_line
    raw = json.loads((FIXTURES_DIR / "page_words_english_forms.json").read_text(encoding="utf-8"))
    assert sum(was in text for text in raw["strings"]) == 3 and not any(now in text for text in raw["strings"])
    moved = {name for key, regions in FORMS_AS_RECORDED.items() for name, region in regions.items()
             if FORMS_THEN[key].get(name) != region}
    assert moved == {"card:widgets"}
    assert all(set(FORMS_THEN[key]) == set(regions) for key, regions in FORMS_AS_RECORDED.items())


def test_the_owners_status_line_change_names_its_forms_regions_exactly() -> None:
    """#101's moved pins M1 and M2: the forms record's regions the owner's change moves are exactly the status line of
    FORMS_APPROVED_101's cases in the two Gates looks."""
    moved = sorted(key + " " + name for key, regions in FORMS_THEN.items() for name, region in regions.items()
                   if approved_101(key, name, region, FORMS_APPROVED_101) != region)
    assert moved == sorted(f"{case}|{look}|settings {STATUS_REGION}" for case in FORMS_APPROVED_101
                           for look in ("gates-dark", "gates-light"))


@ui_only
def test_settings_about_and_the_help_show_todays_english_in_every_look(forms_words: dict[str, Any]) -> None:
    """#100: Settings (every card and the status line), About and the sign-in help read as they did before their words moved
    into the catalog, byte for byte, in every look and every case of the record: each region's text as drawn (the look's CSS
    capitals, and in Gates what it shows once its state is in: gates.js' re-casing when recorded, the page's own case since
    #101) and
    every attribute people read (titles, labels, placeholders). The page met no error on the way.

    Gates before its first state is held as #98's and #99's records hold it (#98's critic 11): its theme script comes with the
    state, and before #100 the page wrote these pages' words in capitals (the switches' OFF, the lists' 1 MIN and CALENDAR
    MONTH, the guard's ARMED and HOOKS, About's VERSION -- and AUTHORS) and the placeholders AUTO and OFF, which the script then
    set in sentence case; they are the catalog's natural case now, as Gates shows them (the placeholders as stored: #100's
    critic 1). So there each region's text once gates.js has run is the record's byte for byte, and its first text and its
    attributes are the record's letter for letter, only some of them in another case. Since #101 each first text is what Gates
    shows once its state is in, and Gates shows the status line as written: the owner's change, FORMS_APPROVED_101 (M1, M2)."""
    assert forms_words["problems"] == []
    now = page_views(forms_words)
    assert list(now) == list(FORMS_THEN)
    differences, first_frames, first_attrs = [], 0, 0
    for key, then in FORMS_THEN.items():
        for name in sorted(set(then) | set(now[key])):
            was, shown = then.get(name), now[key].get(name)
            was = approved_101(key, name, was, FORMS_APPROVED_101) if was else was
            if name == added_themes.FONTS and shown:
                shown = without_added_themes(name, shown)
            if gates_first_frame(key) and was and shown and shown["text"] != shown["gates"]:
                same = False
            elif gates_first_frame(key) and was and shown and was != shown:
                first_frames += 1
                first_attrs += was["attrs"] != shown["attrs"]
                same = (was["gates"] == shown["gates"] and (was["text"] == shown["text"] or recased_alike(was["text"], shown["text"])) and
                        len(was["attrs"]) == len(shown["attrs"]) and all(a[0] == b[0] and (a[1] == b[1] or recased_alike(a[1], b[1]))
                                                                        for a, b in zip(was["attrs"], shown["attrs"])))
            else:
                same = was == shown
            if not same:
                differences.append(f"{key} {name}:\n  then {json.dumps(was, ensure_ascii=False)[:600]}\n"
                                   f"  now  {json.dumps(shown, ensure_ascii=False)[:600]}")
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])
    # 7 regions (Settings' widgets, data and plan, alerts, guard and system cards; About's product and credits cards), before the
    # state and after a first poll that failed, two Gates looks; the placeholders' attributes in the data and plan and guard cards
    assert (first_frames, first_attrs) == (28, 8)


# ── The form pages' words (#100): from the catalog ─────────────────────────────────────────────────────────────────

# FORMS_LITERALS that stay quoted literals in app.js, each with its reason (#100's critic 21: quoted literals only, comments left
# out; a markup literal's text and attribute values are its pieces)
FORMS_LITERALS_KEPT = {
    "irm https://claude.ai/install.ps1 | iex": "INSTALL_COMMAND: a command, inserted as it is",
    '& "$env:USERPROFILE\\.local\\bin\\claude.exe"': "START_COMMAND: a command",
    "/login": "LOGIN_COMMAND: Claude Code's command, a placeholder's value (#87)",
    "Claude Code": "CLAUDE_CODE: the product's name",
    "Claude Usage Monitor": "APP_NAME: the product's name",
    "API-equivalent at list prices": "BASIS: the skeletons' basis field, never shown",
    "HTTP": "errorText's reason for the statistics reports (#98's statReason), not these pages'",
    "the dashboard lost its link": "the statistics reports' e.error, data statReason words (#98), not these pages'",
    "SESSION": "the skeletons' limit name, as the monitor sends it (data)",
    "UNKNOWN": "a verdict's id (SESSION_VERDICT, WEEKLY_VERDICT), never shown",
    "Nostromo": "BUNDLED_FONTS: a theme's name", "Night City": "BUNDLED_FONTS: a theme's name",
    "Michroma": "a font's name", "IBM Plex Mono": "a font's name", "VT323": "a font's name", "Chakra Petch": "a font's name",
    "Rajdhani": "a font's name", "Share Tech Mono": "a font's name", "SIL Open Font License 1.1": "FONT_LICENCE: the licence's name",
    "docs/AGENT_HOOK.md": "the setup guide's file name, the link's text",
}


def js_literals(code: str) -> set[str]:
    """The pieces of every quoted string literal in ``code`` (comments left out, a line's trailing // comment too): the literal's
    text, and for one that holds markup each run of text between its tags and each attribute value, entities read, spaces trimmed."""
    escapes = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}
    pieces: set[str] = set()
    code = re.sub(r"(?m)\s// .*$", "", code)
    for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', code):
        raw = m.group(1) if m.group(1) is not None else m.group(2)
        text = re.sub(r"\\u([0-9a-fA-F]{4})|\\(.)", lambda e: chr(int(e.group(1), 16)) if e.group(1) else escapes.get(e.group(2), e.group(2)), raw)
        pieces.add(text.strip())
        pieces.update(unescape(part).strip() for part in re.split(r"<[^>]*>|[<>]", text))     # a tag cut across literals too
        pieces.update(unescape(value).strip() for value in re.findall(r'[\w-]+="([^"]*)"', text))
    return {piece for piece in pieces if piece}


def test_the_forms_words_come_from_the_catalog() -> None:
    """#100: none of the English the form pages showed at 70a1783 (FORMS_LITERALS: Settings, the guard card, the theme picker,
    the sign-in help and About) is a quoted literal of app.js any more, but the commands, the names, an id and the data other
    pages and the skeletons hold (FORMS_LITERALS_KEPT, each with its reason): its words are the catalog's."""
    literals = js_literals(strip_comments(APP_CODE))
    left = [text for text in FORMS_LITERALS if text in literals and text not in FORMS_LITERALS_KEPT]
    assert not left, left
    assert set(FORMS_LITERALS_KEPT) <= set(FORMS_LITERALS) and all(text in literals for text in FORMS_LITERALS_KEPT)
    assert js_literals('var A = "x <b>Arm \\u2019 it</b>"; b(\'<span title="Kept here">to</span>\');') >= {"Arm ’ it", "Kept here", "to"}
    assert js_literals('a = 1;  // "Said in a comment"\nb = "https://example.invalid/x";') == {"https://example.invalid/x"}
    assert "Kept" in js_literals("c('<a href=\"' + url + '\" data-x=\"1\">Kept</a>');")


def test_every_setting_the_page_saves_has_its_words() -> None:
    """#100: the status line names each change (Saved {setting}) by the setting's words, settings.setting.<id> (#100's start
    comment: today's English, words of their own). Every setting a Settings card shows (a row's data-key), every setting the
    page posts and each change it names apart (quiet hours, alert levels, the language, Gates' three modes) has its line in
    SETTING_WORDS, one literal key a line, and the table is exactly the catalog's settings.setting.* keys."""
    table = re.search(r"var SETTING_WORDS = \{(.*?)\n  \};", APP_CODE, re.S).group(1)
    words = dict(re.findall(r'\n    ([a-z_]+): function \(\) \{ return tLine\("settings\.setting\.([a-z_]+)"\); \}', table))
    assert all(key == words[key] for key in words) and len(words) == table.count("function ()")
    assert set(words) == {key[len("settings.setting."):] for key in ENGLISH_CATALOG if key.startswith("settings.setting.")}
    shown = set()
    for name in ("settingsPage", "alertsCard", "guardCard"):
        body = function_body(APP_CODE, name)
        shown |= set(re.findall(r'(?:toggleRow|selectRow|capRow)\("([a-z_]+)"', body)) | set(re.findall(r'data-key="([a-z_]+)"', body))
    named = set(re.findall(r'settingLine\("([a-z_]+)"\)', APP_CODE))
    modes = {"mode_" + mode for mode in ("system", "dark", "light")}
    assert 'settingLine("mode_" + mode)' in function_body(APP_CODE, "settingsClick")
    posted = posted_setting_keys() - {"theme_id", "theme_variant", "theme_mode", "alert_quiet_hours", "alert_thresholds"}
    assert len(shown) == 23 and named == {"quiet_hours", "alert_levels", "language"}
    assert shown | named | modes | posted <= set(words), sorted((shown | named | modes | posted) - set(words))


def test_no_page_code_calls_plural() -> None:
    """#100: the page's counts are the catalog's plural forms (tPlural, tPluralLine, tHtmlPlural), chosen by each language's
    rules. plural() is English's s rule; it stays defined for #91's formats record (webui_formats.js), and nothing calls it but
    the test hook."""
    code = strip_comments(APP_CODE)
    calls = [m.start() for m in re.finditer(r"(?<![\w.$])plural\(", code)]
    definition = code.index("function plural(")
    assert calls == [definition + len("function ")], len(calls)
    assert "plural: plural," in code                                      # the test hook (webui_formats.js reads it)


@ui_only
def test_the_new_capitals_come_from_css_on_the_forms(checks: dict[str, Any]) -> None:
    """#100 (plan 1.6, the four rules): a switch's On and Off, the guard card's rows (but a row whose label or value is data, a
    session id, a folder, Claude Code's version: nm-data) and About's authors line are written in natural case and set in
    capitals by Nostromo's and Night City's stylesheets (Night City's guard rows and authors already were), by classes,
    attributes and :not() only; Gates shows them as written. A data label stays as written in Nostromo, as it did, and in
    capitals in Night City, as it was."""
    caps = checks["forms100"]["caps"]
    assert set(caps) == {"nostromo", "night_city", "edgerun", "gates-dark", "gates-light"}
    for look, found in caps.items():
        up = "none" if look.startswith("gates") else "uppercase"
        assert found["switch"] == [up, "Off"] and found["label"] == [up, "Session"] and found["value"] == [up, "96% of a 95% cap"], look
        assert found["hooks"] == [up, "Hooks"] and found["authors"] == [up, "Authors"] and found["byline"] == [up, "Chris Carpenter, with Claude"], look
        data = "uppercase" if look in ("night_city", "edgerun") else "none"
        assert found["session"] == [data, "3f9a1c2e"] and found["version"] == [data, "2.1.160"], look
    rules = [line for line in THEME_CSS["nostromo"].splitlines() + THEME_CSS["night_city"].splitlines()
             if re.search(r'\.nm-toggle \.lbl|data-card="guard"|\.nm-authors', line) and "text-transform" in line]
    assert len(rules) == 4, rules                       # Nostromo's three, Night City's switch words
    assert not any(re.search(r":(?!not\()[a-z-]+", line.split("{")[0]) for line in rules), rules     # classes, attributes and :not() alone


@ui_only
def test_options_and_placeholders_take_the_looks_capitals(checks: dict[str, Any]) -> None:
    """#100 (plan 2.6, critic 1): a list's choices (the open list is the browser's own popup, which may not take the theme's
    text-transform) and a box's placeholder (an attribute) are written in the look's capitals outside Gates and as stored in
    Gates (Auto and Off, what Gates showed), the page's words in their language's capitals (Turkish HİÇBİR); and again when the
    look changes. English on another language's page is marked lang="en" (an option, a box). The Language list (#87) is left
    as it is."""
    lists = checks["forms100"]["lists"]
    minutes = ["1 MIN", "5 MIN", "10 MIN", "15 MIN", "30 MIN", "60 MIN", "2 MIN"]
    days = ["CALENDAR MONTH", *(f"DAY {day}" for day in range(1, 32))]
    def texts(found: dict[str, Any], key: str) -> list[str]:
        return [text for text, _lang in found["options"][key]]
    for drawn, look in (("en", "nostromo"), ("enFromGates", "night_city")):
        shown = lists[drawn][look]
        assert texts(shown, "show_scoped_rows") == ["AUTO", "ALWAYS", "NEVER"] and texts(shown, "poll_interval_ms") == minutes, drawn
        assert texts(shown, "billing_day") == days, drawn
        assert shown["placeholders"] == [["plan_price_override", "AUTO", None], ["alert-add", "95", None], ["guard_session_cap", "OFF", None],
                                         ["guard_weekly_cap", "OFF", None], ["guard_scoped_cap", "OFF", None], ["guard_resume_stagger_s", "120", None]], drawn
    for drawn in ("en", "enFromGates"):
        gates = lists[drawn]["gates"]
        assert texts(gates, "show_scoped_rows") == ["Auto", "Always", "Never"], drawn
        assert texts(gates, "poll_interval_ms") == [text.replace("MIN", "min") for text in minutes], drawn
        assert texts(gates, "billing_day") == ["Calendar month", *(f"Day {day}" for day in range(1, 32))], drawn
        assert [p[1] for p in gates["placeholders"]] == ["Auto", "95", "Off", "Off", "Off", "120"], drawn
    assert all(lang is None for found in (lists["en"]["nostromo"], lists["en"]["gates"]) for options in found["options"].values()
               for _text, lang in options)
    # a French page with none of these words: English, marked; its own words cased by its own rules, unmarked
    fr = lists["fr"]["nostromo"]
    assert fr["options"]["billing_day"][0] == ["CALENDAR MONTH", "en"] and fr["placeholders"][0] == ["plan_price_override", "AUTO", "en"]
    assert fr["language"] == lists["fr"]["gates"]["language"] and fr["language"] and not any(text.isupper() for text in fr["language"])
    own = lists["frOwn"]
    assert own["nostromo"]["options"]["billing_day"][0] == ["MOIS CIVIL", None] and own["gates"]["options"]["billing_day"][0] == ["Mois civil", None]
    assert own["nostromo"]["placeholders"][2] == ["guard_session_cap", "DÉSACTIVÉ", None] and own["gates"]["placeholders"][2][1] == "Désactivé"
    tr = lists["trOwn"]
    assert tr["night_city"]["options"]["show_scoped_rows"][2] == ["H\u0130\u00c7B\u0130R ZAMAN", None]
    assert tr["night_city"]["placeholders"][0] == ["plan_price_override", "OTOMAT\u0130K", None]
    assert tr["gates"]["options"]["show_scoped_rows"][2] == ["Hiçbir zaman", None]


@ui_only
def test_the_guard_counts_follow_the_languages_plurals(checks: dict[str, Any]) -> None:
    """#100: the guard's counts (conversations, agents, sessions, each kind of work and a kind the page has no words for, And n
    more, the conversations not told) and the minutes of Fetch usage every are plural forms chosen by the rules of the
    language the form came from (#87), with test catalogs' forms (#100's critic 15: made up, never fr.json's): French counts 0
    and 1 as one and a million as many; Turkish and English 1 as one. English's words are today's."""
    plurals = checks["forms100"]["plurals"]
    en = plurals["en"]
    assert en["1"] == {"conversations": "1 conversation", "agents": "1 agent", "sessions": "1 session", "workflow": "1 workflow",
                       "agent": "1 agent", "teammate": "1 teammate", "cloud": "1 cloud session", "unknown": "1 monitor",
                       "more": "And 1 more", "untold": "1 conversation: its agents were", "minutes": "1 min"}
    assert en["2"] == {"conversations": "2 conversations", "agents": "2 agents", "sessions": "2 sessions", "workflow": "2 workflows",
                       "agent": "2 agents", "teammate": "2 teammates", "cloud": "2 cloud sessions", "unknown": "2 monitors",
                       "more": "And 2 more", "untold": "2 conversations: their agents were", "minutes": "2 min"}
    assert en["0"]["sessions"] == "0 sessions" and en["0"]["minutes"] == "0 min"
    prefixes = {"conversations": "CONV", "agents": "AGENT", "sessions": "SESS", "workflow": "FLOW", "agent": "WAGENT", "teammate": "MATE",
                "cloud": "CLOUD", "unknown": "monitor KIND", "more": "MORE", "untold": "UNTOLD", "minutes": "MIN"}
    for language, counts in (("fr", {"0": "ONE", "1": "ONE", "2": "OTHER", "1000000": "MANY"}), ("tr", {"1": "ONE", "2": "OTHER"})):
        for count, category in counts.items():
            shown = "1\u202f000\u202f000" if count == "1000000" else count
            for name, prefix in prefixes.items():
                said = plurals[language][count][name]
                if count == "0" and name in ("workflow", "agent", "teammate", "cloud", "unknown", "more", "untold"):
                    assert said is None, (language, count, name, said)   # no work, none more, none untold: no words
                    continue
                if count == "0" and name in ("conversations", "agents"):
                    prefix = "SESS"                                       # none told reads as no sessions, as before #100
                assert said == f"{shown} {prefix}-{category}", (language, count, name, said)


@ui_only
def test_the_work_list_joins_as_the_language_lists_units(checks: dict[str, Any]) -> None:
    """#100: the background work a watched conversation waits for is a list of amounts that make one whole: English joins it
    with commas as before (1 workflow, 2 agents); another language as Intl's unit list does (Turkish with no word between,
    where its conjunction would put ve). A kind the page has no words for is the monitor's English word, marked."""
    work = checks["forms100"]["work"]
    assert [line["text"] for line in work["en"]] == ["1 workflow, 2 agents", "1 workflow, 2 agents, 3 teammates", "1 agent, 2 monitors"]
    assert [line["lang"] for line in work["en"]] == ["en", "en", "en"]
    for line, (unit, conjunction) in zip(work["tr"], work["trIntl"]):
        assert line == {"text": unit, "lang": "tr"} and unit != conjunction, (line, unit, conjunction)
    assert work["tr"][2]["lang"] == "en" and work["tr"][2]["text"].endswith("2 monitors")


@ui_only
def test_the_status_line_is_one_sentence_each_time(checks: dict[str, Any]) -> None:
    """#100 (plan 2.3, critic 5 and 6): each status line is one catalog sentence (Saving {setting}…, Saved {setting}, Not saved:
    {reason}, Refresh failed: {reason}, Resume requested), the setting's words its own line (settings.setting.*, an id with none as
    its words, in English), a theme's or a colour's name as written, the monitor's reason as it came or HTTP and its status. On an
    English page it is one text node, as before #100, in natural case in every look (#101: Gates shows it as written, the other
    looks set capitals by CSS). On another language's page it is markup: the setting's English words, the
    monitor's reason and a name each in a span marked as they are, the element marked lang="en" only when the sentence itself is
    English. The line under a field is the same sentence's other form."""
    status = checks["forms100"]["status"]
    en, gates = status["en"], status["enGates"]
    assert {name: line["text"] for name, line in en.items()} == {
        "saved": "Saved show floating", "saving": "Saving show floating…", "theme": "Saved Night City", "accent": "Saved CRYO",
        "unknown": "Saved new thing", "refused": "Not saved: invalid value for setting 'show_floating': NoneType None",
        "badGateway": "Not saved: HTTP 502", "lost": "Not saved: the dashboard lost its link", "refresh": "Refresh failed: internal error",
        "resumed": "Resume requested"}
    assert gates == en                                                                   # #101: one line in every look
    for page in (en, gates):
        assert all(line["lang"] is None and line["html"] == "" for line in page.values())
    assert en["refused"]["field"] == ["Not saved: invalid value for setting 'show_floating': NoneType None.", "", None]
    assert en["badGateway"]["field"][0] == "Not saved: HTTP 502." and en["lost"]["field"][0] == "Not saved: the dashboard lost its link to the monitor."
    # a French page whose catalog has none of these words: English sentences, the element marked; their parts marked too
    fr = status["fr"]
    assert fr["saved"]["html"] == 'Saved <span lang="en">show floating</span>' and fr["saved"]["lang"] == "en"
    assert fr["theme"]["html"] == 'Saved <span translate="no">Night City</span>' and fr["accent"]["html"] == 'Saved <span translate="no">CRYO</span>'
    assert fr["refused"]["html"] == "Not saved: <span lang=\"en\">invalid value for setting &#39;show_floating&#39;: NoneType None</span>"
    # its own words: the sentence and the setting's words unmarked, the monitor's reason marked English, HTTP and its status worded
    own, own_gates = status["frOwn"], status["frOwnGates"]
    assert own["saved"]["html"] == "Enregistré : widget flottant" and own["saved"]["lang"] is None
    assert own["saving"]["html"] == "Enregistrement de widget flottant…"
    assert own["unknown"]["html"] == 'Enregistré : <span lang="en">new thing</span>'
    assert own["refused"]["html"] == 'Non enregistré : <span lang="en">invalid value for setting &#39;show_floating&#39;: NoneType None</span>'
    assert own["refused"]["field"] == ["", 'Non enregistré : <span lang="en">invalid value for setting &#39;show_floating&#39;: NoneType None</span>.', None]
    assert own["badGateway"]["html"] == "Non enregistré : HTTP 502" and own["lost"]["html"] == "Non enregistré : le tableau de bord a perdu le lien"
    assert own_gates == own                                                              # Gates' capitals path is English's alone
    assert fr["refresh"]["html"] == 'Refresh failed: <span lang="en">internal error</span>' and fr["refresh"]["lang"] == "en"


@ui_only
def test_the_status_line_is_written_once_in_every_look(checks: dict[str, Any]) -> None:
    """#101 (replaces #100's review's rewrite on a look change): the status line is written once, as said, and reads the same
    in every look: said in gates it is the line said in night_city, and a look that changes under it never writes it again
    (Settings' next sync leaves what is there), in English and in another language. The line the page keeps (S.status) is
    the line and whether it is an error, with no look of its own."""
    relook = checks["forms100"]["relook"]
    en, fr = relook["en"], relook["fr"]
    assert en == {"written": "Saved Night City", "kept": ["error", "html", "lang"], "inGates": "Saved Night City", "gates": "kept",
                  "back": "kept", "lang": None}
    assert fr["written"] == fr["inGates"] == 'Saved <span translate="no">Night City</span>'
    assert fr["kept"] == ["error", "html", "lang"] and fr["gates"] == fr["back"] == "kept"


# Settings' status line in English as the code at c07f51d drew it, before #123 pinned it in view: the stand-in's pin step
# (tests/browser/page_probe.js --steps pin --record-pin) on a copy of that code, every look at three windows at 100, 125 and
# 150 % display scaling (tests/fixtures/status_line_english.json). The line and its slot only (critic F4): the empty line's
# computed style, attributes, height and place, and the saved line's words. Never re-recorded: held to the sha256 it was
# made with (the recorder's LF form).
STATUS_LINE_RECORD_SHA = "4916d42cbc5cfbe76c6ba84c97e16affd9996601be172457c15f8475da4e79e3"
STATUS_LINE_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "status_line_english.json").read_text(encoding="utf-8"))
STATUS_LINE_STYLE = ["position", "z-index", "flex-shrink", "background-color", "padding-top", "padding-bottom", "margin-top",
                     "margin-bottom", "box-shadow", "text-transform", "color", "font", "letter-spacing", "min-height"]


def test_the_status_line_record_is_as_its_recorder_made_it() -> None:
    """#123's record is never re-recorded or edited: byte for byte (in its recorder's LF form) what the stand-in's pin step
    wrote on the code at c07f51d."""
    data = (FIXTURES_DIR / "status_line_english.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == STATUS_LINE_RECORD_SHA, "status_line_english.json is not the file its recorder made"


def test_the_status_line_record_is_whole() -> None:
    """#123's record holds every look at every window and scaling (45 views), each with the empty line and the saved line.
    Today's line: in the page's flow after the cards (static, no z-index), as app.js built it (role status, aria-live polite,
    class nm-status, no lang), as tall as its look's min-height (nostromo and night_city 14 px, gates 16 px), below the
    lowest card and before the page's end. The saved line is the catalog's "Saved {setting}" with the switch's words
    (SETTING_WORDS.float_text_fx) on one line: shown in capitals where the look sets them, as stored in gates."""
    record = STATUS_LINE_RECORD
    assert record["_about"].startswith("Settings' status line (#set-status) in English as the dashboard drew it before #123 "
                                       "(the code at c07f51d, a copy made with git archive)")
    looks = {"nostromo": "nostromo", "night_city": "night_city", "edgerun": "night_city", "gates-dark": "gates", "gates-light": "gates"}
    views = record["views"]
    assert set(views) == {f"{look}|{window}|{scale}" for look in looks for window in ("1200x780", "1060x640", "720x480")
                          for scale in (100, 125, 150)}
    assert re.search(r'\n    float_text_fx: function \(\) \{ return tLine\("settings\.setting\.float_text_fx"\); \}', APP_CODE)
    saved = ENGLISH_CATALOG["settings.status.saved"].replace("{setting}", ENGLISH_CATALOG["settings.setting.float_text_fx"])
    assert saved == "Saved float text fx"
    for key, view in views.items():
        theme = looks[key.split("|")[0]]
        empty, shown = view["empty"], view["shown"]
        assert set(view) == {"empty", "shown"} and set(empty) == {"style", "role", "live", "cls", "lang", "h", "below", "toEnd"}, key
        assert list(empty["style"]) == STATUS_LINE_STYLE, key
        assert (empty["style"]["position"], empty["style"]["z-index"], empty["style"]["flex-shrink"]) == ("static", "auto", "1"), key
        assert (empty["role"], empty["live"], empty["cls"], empty["lang"]) == ("status", "polite", "nm-status", None), key
        height = 16 if theme == "gates" else 14
        assert empty["style"]["min-height"] == f"{height}px" and empty["h"] == height, key
        assert empty["style"]["text-transform"] == ("none" if theme == "gates" else "uppercase"), key
        assert empty["below"] > 0 and empty["toEnd"] > 0, key
        assert set(shown) == {"stored", "shown", "cls", "lang", "lines", "words"} and set(shown["words"]) == {"h", "below", "inSlot"}, key
        assert (shown["stored"], shown["shown"]) == (saved, saved if theme == "gates" else saved.upper()), key
        assert (shown["cls"], shown["lang"], shown["lines"]) == ("nm-status", None, 1) and shown["words"]["h"] > 0, key


# Settings' status line pinned while it shows (#123): each look's sheet, before its Outside English block, makes the line a
# sticky bar at the foot of #main (tests/test_motion.py's reading of the sheets; @starting-style read here, critic 12).
import test_motion  # noqa: E402  (its CSS reader: every block, @media entered)

PIN_SHEETS = ["motion.css"] + THEME_SHEETS
PIN_MOVES = ("animation", "transition", "transform", "translate", "rotate", "scale", "opacity", "offset")
POINTER_STATES = re.compile(r":hover|:active|:focus|\[data-fx-(?:hot|play)\]")


def pin_rules(theme_id: str) -> list[Any]:
    """The rules of a theme's sheet before its Outside English block (#98), comments out, @media entered."""
    css = THEME_CSS[theme_id]
    return test_motion.css_rules(css[:css.index("/* Outside English (#98, owner question 1")])


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_the_status_line_is_pinned_while_it_shows_in_every_theme(theme_id: str) -> None:
    """#123: while Settings' status line has words, each look draws it as a bar pinned to the foot of the page: one rule for
    #set-status:not(:empty), so the empty line is today's (sticky at #main's bottom edge: its bottom, bottom margin and bottom
    padding on --pin-b, #main's bottom padding; margin-top the negative of padding-top, so its words sit where they sat;
    flex: none, so it never shrinks under its words; an opaque band from a token with a hairline above; no z-index: it is
    #main's last part and paints over the cards, critic 9), and while it shows #main's scroll padding is the bar's height
    (--pin-h, which app.js keeps) and a little, so Tab or focus() leaves a control above it (critic 2); in Starbase's pages
    under 704 px, without the little (#161: it pushed a control that just fits out at the top). No rule of a page sheet
    that names the line moves it (animation, transition, a transform, opacity, @starting-style): it appears in place. app.js
    builds it as #main's last part, after the cards."""
    rules = pin_rules(theme_id)
    bars = [r for r in rules if r.is_style_rule and r.header.startswith("#set-status")]
    assert [r.header for r in bars] == ["#set-status:not(:empty)"] and bars[0].ancestors == (), theme_id
    bar = dict(test_motion.declarations(bars[0].body))
    assert set(bar) == {"position", "bottom", "flex", "margin", "padding", "background", "box-shadow"}, (theme_id, bar)
    assert (bar["position"], bar["bottom"], bar["flex"]) == ("sticky", "calc(-1 * var(--pin-b))", "none"), (theme_id, bar)
    margin, padding = bar["margin"].split(" ", 2), bar["padding"].split(" ", 2)
    assert margin[2] == "calc(-1 * var(--pin-b))" and padding[2] == "var(--pin-b)" and margin[1] == padding[1] == "0", (theme_id, bar)
    assert re.fullmatch(r"-(\d+)px", margin[0]) and margin[0] == "-" + padding[0], (theme_id, bar)
    assert re.fullmatch(r"var\(--[\w-]+\)", bar["background"]), (theme_id, bar)
    assert re.fullmatch(r"0 -1px 0 var\(--[\w-]+\)", bar["box-shadow"]), (theme_id, bar)
    base = [r for r in rules if r.header == ".nm-main" and r.ancestors == () and "--pin-b" in r.body]
    assert len(base) == 1 and re.fullmatch(r"--pin-b: \d+px", base[0].body.strip().rstrip(";")), theme_id
    room = [r for r in rules if "#set-status" in r.header and r.header != "#set-status:not(:empty)"]
    narrow = [(".nm-main:has(> #set-status:not(:empty))", ("@media (max-width: 703px)",))] if theme_id == "starbase" else []
    assert [(r.header, r.ancestors) for r in room] == [(".nm-main:has(> #set-status:not(:empty))", ())] + narrow, theme_id
    assert re.fullmatch(r"scroll-padding-bottom: calc\(var\(--pin-h, 0px\) \+ \d+px\)", room[0].body.strip().rstrip(";")), theme_id
    assert all(r.body.strip().rstrip(";") == "scroll-padding-bottom: var(--pin-h, 0px)" for r in room[1:]), theme_id
    for sheet in PIN_SHEETS:
        for rule in test_motion.css_rules(read(sheet)):
            if rule.header.startswith("@starting-style"):
                assert "status" not in rule.body, (sheet, rule.header)
            elif rule.is_style_rule and re.search(r"set-status|nm-status|\.nm-main:has", rule.header):
                moves = [p for p, _ in test_motion.declarations(rule.body) if p.split("-")[0] in PIN_MOVES]
                assert not moves, (sheet, rule.header, moves)
    built = APP.count('"</div>" +\n        \'<p class="nm-status" id="set-status" role="status" aria-live="polite"></p>\';\n')
    assert built == 1 and APP.count('id="set-status"') == 1


def test_no_pointer_state_raises_anything_over_the_status_line() -> None:
    """#123 (critic 9): the bar has no z-index; it paints over the cards because it is #main's last part and nothing in a card
    sets a z-index outside the card's own stacking context (the stand-in's pin step reads that on the page, every look). No
    rule of a page sheet raises anything on hover, press or focus (a z-index under a pointer state) that could scroll under
    the bar and paint over it."""
    raised = [(sheet, rule.header) for sheet in PIN_SHEETS for rule in test_motion.css_rules(read(sheet))
              if rule.is_style_rule and POINTER_STATES.search(rule.header)
              and any(p == "z-index" for p, _ in test_motion.declarations(rule.body))]
    assert not raised, raised


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_the_pin_reaches_mains_bottom_edge_in_every_window(theme_id: str) -> None:
    """#123: the bar reaches #main's bottom edge because --pin-b is #main's bottom padding: each block of a look's sheet (the
    base, or an @media) that sets .nm-main's bottom padding (padding or padding-bottom) sets --pin-b to the same value in a rule
    of its own in the same block, after it; no block sets --pin-b without one."""
    rules = [r for r in pin_rules(theme_id) if r.is_style_rule and r.header == ".nm-main"]
    pads: dict[tuple[str, ...], list[str]] = {}
    pins: dict[tuple[str, ...], list[str]] = {}
    for rule in rules:
        for prop, value in test_motion.declarations(rule.body):
            if prop == "padding":
                parts = value.split()
                pads.setdefault(rule.ancestors, []).append(parts[2] if len(parts) > 2 else parts[0])
            elif prop in ("padding-bottom", "padding-block", "padding-block-end"):
                pads.setdefault(rule.ancestors, []).append(value.split()[-1])
            elif prop == "--pin-b":
                pins.setdefault(rule.ancestors, []).append(value)
    assert pads and pins == pads, (theme_id, pads, pins)
    for block in pads:
        here = [i for i, r in enumerate(rules) if r.ancestors == block]
        first_pin = min(i for i in here if "--pin-b" in rules[i].body)
        assert any("padding" in rules[i].body for i in here if i < first_pin), (theme_id, block)


def test_the_pin_is_mains_bottom_padding_in_each_of_starbases_looks() -> None:
    """#161: Starbase's four looks set #main's padding and --pin-b in rules of their own, over the shared ones the test above
    reads: as the page works them out, in every window, --pin-b is #main's bottom padding there too. Empire's was 6 px over a
    padding of 4, so its status line ended 2 px past #main."""
    for variant in ("federation", "empire", "republic", "dominion"):
        for width in (469, 563, 704, 720, 760, 800, 1000, 1001, 1100, 1184, 1500):
            for height in (294, 441, 601, 741, 900):
                sheet = css_cascade.Sheet(THEME_CSS["starbase"], {}, width, height)
                main = [css_node("html", lang="en", data_theme="starbase", data_variant=variant), css_node("body"),
                        css_node("div#screen.nm-screen"), css_node("div.nm-content"), css_node("div.nm-app"), css_node("main#main.nm-main")]
                parts = (sheet.value(main, "padding") or "").split()
                assert parts, (variant, width, height)
                foot = parts[2] if len(parts) > 2 else parts[0]
                assert float((sheet.value(main, "--pin-b") or "").removesuffix("px")) == float(foot.removesuffix("px")), (
                    variant, width, height, foot, sheet.value(main, "--pin-b"))


# Settings' status line clears itself (#123, the owner's answer to Q1): tests/webui_checks.js's statusClear, a page of its own
# whose clock and timers the checks move.


@ui_only
def test_the_status_line_clears_about_six_seconds_after_its_last_change(checks: dict[str, Any]) -> None:
    """#123: a status line stays STATUS_CLEAR_MS (6 s, one constant) after it was written, then clears at once, its count
    looking every STATUS_STEP_MS: still there at 5.5 s, gone by 6.5 s, and the slot back to today's empty line: no words, class
    nm-status, no lang, its role and aria-live as built; the line the page keeps (S.status) cleared with it; no timer left."""
    c = checks["statusClear"]
    assert (c["STATUS_CLEAR_MS"], c["STATUS_STEP_MS"]) == (6000, 500)
    cleared = c["cleared"]
    assert cleared["written"]["text"] == cleared["at55"]["text"] == "Saved float text fx" and cleared["at55"]["timers"] == 1
    assert cleared["at"] is not None and 6000 <= cleared["at"] <= 6500, cleared["at"]
    assert cleared["after"] == {"text": "", "cls": "nm-status", "lang": None, "role": "status", "live": "polite",
                                "kept": {"html": "", "lang": "", "error": False}, "timers": 0, "room": None}


@ui_only
def test_a_new_status_line_starts_the_count_again(checks: dict[str, Any]) -> None:
    """#123: a line written 4 s after another (a refusal after a save) shows its own 6 s: still there 5 s after it, cleared
    6 to 6.5 s after it, the refusal's red (is-err) gone with it."""
    restart = checks["statusClear"]["restart"]
    assert restart["at9"]["text"] == "Not saved: HTTP 502" and restart["at9"]["cls"] == "nm-status is-err"
    assert restart["at"] is not None and 4000 + 6000 <= restart["at"] <= 4000 + 6500, restart["at"]
    assert restart["after"]["text"] == "" and restart["after"]["cls"] == "nm-status" and restart["after"]["timers"] == 0


@ui_only
@pytest.mark.parametrize("hold", ["hover", "hidden"])
def test_the_status_lines_count_waits_while_the_pointer_is_on_it_or_the_window_is_hidden(checks: dict[str, Any], hold: str) -> None:
    """#123: with the pointer moved onto the line (or the window hidden) from 1 s to 21 s after it was written, the line stays
    the whole time and the count goes on where it stopped once the pointer leaves (or the window shows): the line shows 4.5 s
    more, and clears 5 to 5.5 s after (6 s in all)."""
    seen = checks["statusClear"][hold]
    assert seen["held"]["text"] == seen["freed"]["text"] == "Saved float text fx" and seen["held"]["timers"] == 1
    assert seen["at"] is not None and 21000 + 5000 <= seen["at"] <= 21000 + 5500 and seen["after"]["text"] == "", seen["at"]


@ui_only
def test_the_status_line_clears_without_a_word_for_a_screen_reader(checks: dict[str, Any]) -> None:
    """#123: a screen reader hears each line once, as it is written (role status, aria-live polite, as before), and nothing as
    it clears: the clear only takes the words away (its text emptied, or on another language's page its markup, its lang mark
    gone) and puts the class back; it writes no word, no space and no attribute that would be read, and nothing after. Every
    line alike: a refusal on an English page, a French page's line marked lang="en"."""
    announce = checks["statusClear"]["announce"]
    assert announce["en"]["writes"] == [["text", ""], ["class", "nm-status"]] and announce["en"]["later"] == 0
    assert announce["fr"]["written"]["lang"] == "en" and announce["fr"]["written"]["kept"]["html"] == 'Saved <span lang="en">float text fx</span>'
    assert announce["fr"]["writes"] == [["html", ""], ["unattr", "lang"], ["class", "nm-status"]]
    for after in (announce["en"]["after"], announce["fr"]["after"]):
        assert (after["text"], after["cls"], after["lang"], after["role"], after["live"]) == ("", "nm-status", None, "status", "polite")
        assert after["kept"] == {"html": "", "lang": "", "error": False} and after["timers"] == 0


@ui_only
def test_leaving_settings_ends_the_status_lines_count(checks: dict[str, Any]) -> None:
    """#123: Settings left 2 s after a line (renderPage on another page): the count's timer is gone, the line the page keeps is
    cleared, the bar's height observer is let go and #main keeps no height; nothing is written to the old line after."""
    leave = checks["statusClear"]["leave"]
    assert leave["error"] is None and leave["page"] == "about"
    assert leave["shown"]["timers"] == 1 and leave["shown"]["room"] == "38px"
    assert leave["left"]["timers"] == 0 and leave["left"]["kept"] == {"html": "", "lang": "", "error": False} and leave["left"]["room"] is None
    assert leave["writes"] == [] and leave["disconnects"] == 1


@ui_only
def test_main_keeps_the_status_bars_height_while_it_shows(checks: dict[str, Any]) -> None:
    """#123 (critic 2): while the line shows, #main keeps the bar's height as --pin-h (its border box, rounded up: 37.39 px is
    38px), which each look's scroll-padding-bottom reads, so a control Tab or focus() scrolls to stays above a bar of any
    number of lines; one observer for the line however many lines are written; none once the line is empty."""
    room = checks["statusClear"]["room"]
    assert room["observed"] == [{"line": True, "opts": {"box": "border-box"}}]
    assert room["shown"] == "38px" and room["after"] is None and room["disconnects"] == 0


@ui_only
def test_a_pointer_resting_where_the_status_bar_appears_does_not_hold_it(checks: dict[str, Any]) -> None:
    """#123's review: a bar laid out under a pointer that has not moved matches :hover and gets the boundary events (and maybe
    a move of nothing), but nobody pointed at it: the count goes on and the line clears 6 to 6.5 s after it was written. Only a
    move onto the line holds it, and a new line written under that pointer starts unheld: it clears 6 to 6.5 s after it."""
    resting, rewritten = checks["statusClear"]["resting"], checks["statusClear"]["rewritten"]
    assert resting["hovered"] is True and resting["at"] is not None and 6000 <= resting["at"] <= 6500, resting["at"]
    assert resting["after"]["text"] == "" and resting["after"]["timers"] == 0
    assert rewritten["held"]["text"] == "Saved float text fx" and rewritten["held"]["timers"] == 1
    assert rewritten["at"] is not None and 4000 + 6000 <= rewritten["at"] <= 4000 + 6500, rewritten["at"]
    assert rewritten["after"]["text"] == "" and rewritten["after"]["cls"] == "nm-status"


@ui_only
@pytest.mark.parametrize("how", ["hidden", "asleep"])
def test_a_late_look_after_a_hidden_or_sleeping_window_counts_one_second_at_most(checks: dict[str, Any], how: str) -> None:
    """#123's review: a hidden page's timers are slowed, and a PC asleep runs none: the count's next look can come a minute or an
    hour late (here 60 s, the window hidden 1 s after the line and one look while hidden; or an hour, the PC asleep from 1 s).
    That look counts STATUS_STEP_MS twice at most, so the line is not missed: still there at the late look and 3 s after, and
    cleared 4 to 4.5 s after it (1 s counted before, 1 s for the late look, then the looks on time)."""
    late = checks["statusClear"]["late"][how]
    assert late["lateAt"] == (61500 if how == "hidden" else 3601000)
    assert late["atLate"]["text"] == late["at3"]["text"] == "Saved float text fx" and late["at3"]["timers"] == 1
    assert late["at"] is not None and 4000 <= late["at"] - late["lateAt"] <= 4500, (late["lateAt"], late["at"])
    assert late["after"]["text"] == "" and late["after"]["timers"] == 0


@ui_only
def test_the_control_in_use_is_scrolled_clear_of_the_status_bar(checks: dict[str, Any]) -> None:
    """#123's review: a change made at the window's foot raises a bar over the control just used. Each line written, #main
    takes the bar's height at once and the control in use, if the bar covers it, is scrolled just above the bar at once
    (scrollIntoView, nearest, instant: #main's scroll padding is that height): the focused switch in #main by its whole switch;
    with the focus outside #main, the control the change or press came from. A control clear of the bar is left where it is,
    nothing is scrolled with nothing in use, and the observer's later turns (a resize) scroll nothing: once a write."""
    off = checks["statusClear"]["offControl"]
    how = {"block": "nearest", "inline": "nearest", "behavior": "instant"}
    assert off["under"]["scrolls"] == [{"of": "switch", "opts": how, "room": "38px"}]
    assert off["under"]["resized"] == 0 and off["under"]["again"] == 1
    assert off["pressed"] == [{"of": "button", "opts": how, "room": "38px"}]
    assert off["clear"] == {"scrolls": [], "resized": 0, "again": 0} and off["none"] == []


@ui_only
def test_the_hidden_guard_status_uses_the_catalogs_words(checks: dict[str, Any]) -> None:
    """#100: the guard's status block before the monitor answers is hidden sizing text of the common case's shape: the armed
    chip, the armed story over the default caps (95 and 90, in the page's percent format, listed as the language lists) and
    Resume now, each from the catalog, as the real block says them, in English, the pseudo-locale and French."""
    hidden = checks["forms100"]["hiddenGuard"]
    def parts(html: str) -> tuple[str, str, str]:
        chip = re.search(r'<span class="nm-chip"[^>]*>(.*?)</span>', html).group(1)
        story = re.search(r'<p class="nm-story"[^>]*>(.*?)</p>', html).group(1)
        button = re.search(r"<button[^>]*>(.*?)</button>", html).group(1)
        return chip, story, button
    assert parts(hidden["en"]["html"]) == ("Armed", "Watching the session limit at 95% and the weekly limit at 90%. Every watched limit is under its cap.",
                                           "Resume now")
    pseudo95, pseudo90 = hidden["pseudo"]["percents"]
    assert parts(hidden["pseudo"]["html"]) == ("[Árméd]", f"[Wátçhıñğ [thé şéşşıöñ lımıt át {pseudo95}] and [thé wééklý lımıt át {pseudo90}].]",
                                               "[Réşümé ñöw]")
    assert hidden["en"]["percents"] == ["95%", "90%"]
    percent95, percent90 = hidden["fr"]["percents"]
    assert percent95 != "95%" and percent95.startswith("95")
    assert parts(hidden["fr"]["html"]) == ("Armée", f"Surveille la limite de session à {percent95} et la limite hebdomadaire à {percent90}. "
                                           "Chaque limite surveillée est sous son plafond.", "Reprendre maintenant")
    chip, story, button = parts(hidden["frEnglish"]["html"])
    assert 'lang="en"' in hidden["frEnglish"]["html"] and story.startswith('<span lang="en">Watching ') and percent95 in story


@ui_only
def test_names_on_the_forms_are_marked_outside_english(checks: dict[str, Any]) -> None:
    """#100: on another language's page a name is marked translate="no" on its own element: a theme's name on its card and the
    theme and colour in the Theme card's meta (the element: Nostromo types it), a colour's name on its button, a font and the
    theme it is bundled with, a supporter and a tier (#102's note: the list's data), a session id and a folder in the guard's
    rows, Claude Code's version. A theme's tagline is the theme's English (lang="en"). An English page's markup has none."""
    named = checks["forms100"]["named"]
    fr, en = named["fr"], named["en"]
    assert '<b translate="no">Nostromo</b><small lang="en">Amber phosphor.</small>' in fr["cards"]
    assert fr["metaTranslate"] == "no" and fr["meta"] == "Nostromo · CRYO"
    assert re.findall(r'<button[^>]*translate="no">([^<]*)</button>', fr["accents"]) == ["RAY TUBE", "CRYO"]
    assert '<p class="nm-note nm-tier" translate="no">Nostromo</p>' in fr["fonts"] and '<li translate="no">Michroma</li>' in fr["fonts"]
    assert ('<p class="nm-note nm-tier" translate="no">Example tier one</p><ul class="nm-supp"><li translate="no">Avery Example</li></ul>'
            in fr["supporters"])
    assert '<span class="nm-data" translate="no">3f9a1c2e</span>' in fr["live"] and '<span class="nm-data" translate="no">5d2b7e40</span>' in fr["live"]
    assert '<span class="nm-data" title="C:\\Demo\\atlas-web" translate="no">atlas-web · 77b0aa10</span>' in fr["live"]
    assert '<b class="nm-data" translate="no">2.1.160</b>' in fr["setup"]
    assert '<span title="C:/c/claude.exe" translate="no">Claude Code</span>' in fr["setup"]
    for name, html in en.items():
        assert "translate=" not in str(html) and "lang=" not in str(html), name
    assert en["metaTranslate"] is None and en["meta"] == "Nostromo · CRYO"


@ui_only
def test_the_sign_in_help_keeps_its_commands_as_placeholders(checks: dict[str, Any]) -> None:
    """#100: the help's commands are the catalog's placeholders ({command}, {login}), inserted as they are, in a code element
    marked English and untranslated (the catalog check refuses a command in a string); {check} is the Check again button's own
    words, so a translation names the button as it reads."""
    help_ = checks["forms100"]["help"]
    en = help_["en"]
    assert commands(en["missing"]) == [INSTALL_COMMAND, START_COMMAND]
    assert commands(en["stale"]) == ["claude", "claude", START_COMMAND] and commands(en["refused"]) == ["claude", "/login", "claude", START_COMMAND]
    for name, html in en.items():
        assert html.count(">Check again</button>") == 1 and "press Check again." in plain(html), name
    fr = help_["frOwn"]
    assert commands(fr["stale"]) == ["claude", "claude", START_COMMAND] and commands(fr["refused"]) == ["claude", "/login", "claude", START_COMMAND]
    for name in ("stale", "refused"):
        assert ">Vérifier</button>" in fr[name] and "appuyez sur Vérifier." in plain(fr[name]), name
    assert "Lancez claude dans PowerShell" in plain(fr["stale"])


@ui_only
def test_english_on_a_french_page_is_marked_on_the_forms(page_words: dict[str, Any]) -> None:
    """#100: on a French page whose catalog has none of these words, every English word of Settings (the guard holding), About and
    the sign-in help (no sign-in, and expired) sits in an element marked lang="en" (a name in one marked translate="no"), in
    Nostromo and Night City; what has no mark is the page's own French figures, dates and durations."""
    unmarked = page_words["entrance"]["unmarkedForms"]
    assert set(unmarked) == {f"{look}|fr|{case}|{page}" for look in ("nostromo", "night_city")
                             for case, page in (("guard-holding", "settings"), ("forms-live", "about"), ("signin-none", "overview"),
                                                ("signin-stale", "overview"))}
    texts = [value for value in ENGLISH_CATALOG.values() for value in (value.values() if isinstance(value, dict) else [value])]
    english = {word.lower() for text in texts for word in re.findall(r"[A-Za-z]{4,}", text)}
    for key, found in unmarked.items():
        words = [text for text in found if {word.lower() for word in re.findall(r"[A-Za-z]{4,}", text)} & english]
        assert not words, (key, words)
    assert any(unmarked[key] for key in unmarked if "|settings" in key)                 # the figures are there to read


@pytest.fixture(scope="module")
def gates_held_words() -> dict[str, Any]:
    """Gates' views of the main, more, statistics, forms and update records' cases once the state is in, with gates.js held back
    (tests/page_words.js --gates-held: one node run for the module, the records' TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--gates-held"], capture_output=True, text=True, timeout=900,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@ui_only
def test_gates_shows_what_the_page_stores_in_every_record(page_words: dict[str, Any], stats_words: dict[str, Any],
                                                          forms_words: dict[str, Any], update_words: dict[str, Any],
                                                          gates_held_words: dict[str, Any]) -> None:
    """#101 (#100's critic 4, whose count of what gates.js still changed, 112 status lines and 4 guard cards, is none now: M6):
    once the state is in, every Gates view of the main, more, statistics, forms and update records' cases reads the same with
    gates.js held back as with it, each region's text and attributes. Gates shows what the page stores: a word written in
    capitals cannot hide behind the script."""
    assert gates_held_words["problems"] == []
    shown = {"main": page_views(page_words), "more": page_views(page_words["more"]), "stats": page_views(stats_words),
             "forms": page_views(forms_words), "update": page_views(update_words)}
    assert set(gates_held_words["records"]) == set(shown)
    differences = []
    for record, pack in gates_held_words["records"].items():
        held = page_views(pack)
        assert held and all(key.split("|")[1].startswith("gates") for key in held), record
        assert {key.split("|")[0] for key in held}.isdisjoint(BEFORE_STATE), record
        for key, regions in held.items():
            for name, region in regions.items():
                after = shown[record][key][name]
                if region != {"text": after["text"], "attrs": after["attrs"]}:
                    differences.append(f"{record} {key} {name}:\n  held {json.dumps(region, ensure_ascii=False)[:400]}\n"
                                       f"  with {json.dumps(after, ensure_ascii=False)[:400]}")
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:10])
    assert sum(len(page_views(pack)) for pack in gates_held_words["records"].values()) > 500


# What gates.js may still hold of case: the swatch colour's hex, lowered (a colour, not a word: gates.js' swatchRules)
GATES_CASE_CALLS = ("v.colors.accent.slice(0, 7).toLowerCase()",)


def test_gates_js_holds_no_word_list_and_no_case_call() -> None:
    """#101 (B2-1, the source): gates.js changes no word, so it holds no list of words (an object keyed by a word in capitals, a
    string of capital words) and calls no toLowerCase or toUpperCase but GATES_CASE_CALLS (a check of the source; the small DOM
    test below runs it)."""
    code = strip_comments(read("themes/gates.js"))
    calls = re.findall(r"[\w.()\[\], ]*\.to(?:Lower|Upper)Case\(\)", code)
    assert [call.strip() for call in calls] == list(GATES_CASE_CALLS)
    assert not re.findall(r"[{,]\s*['\"]?[A-Z]{2,}(?: [A-Z]+)*['\"]?\s*:", code)         # { SUN: "Sun", "UPLINK LIVE": ... }
    assert not re.findall(r"(['\"])[A-Z]{2,}(?: [A-Z/]+)*\1", code)                       # "CLAUDE CODE", 'MON'


MINI_DOM_JS = Path(__file__).resolve().parent / "mini_dom.js"
MINI_DOM_OBSERVED = r"""
const D = require(process.argv[1]);
const doc = D.createDocument('<html><body><div id="screen"><p id="p">One <b>two</b></p><i id="i">x</i></div><div id="off">z</div></body></html>');
const screen = doc.getElementById("screen");
const heard = [];
const name = (n) => (n.nodeType === 3 ? "#" + n.data : n.localName + (n.id ? "#" + n.id : ""));
const mo = new D.MutationObserver((records) => heard.push(records.map((r) => r.type + ":" + name(r.target) + ":" +
  r.addedNodes.map(name).join(",") + "/" + r.removedNodes.map(name).join(",") + (r.attributeName ? ":" + r.attributeName : ""))));
mo.observe(screen, { childList: true, subtree: true, characterData: true });
const attrs = [];
new D.MutationObserver((records) => attrs.push(records.map((r) => r.attributeName + "=" + r.oldValue))).observe(doc.documentElement,
  { attributes: true, attributeFilter: ["data-theme"] });
doc.getElementById("p").firstChild.nodeValue = "Uno ";
doc.getElementById("i").textContent = "y";
screen.querySelector("b").innerHTML = "<u>three</u>";
doc.getElementById("off").textContent = "unheard";
doc.documentElement.setAttribute("data-theme", "gates");
doc.documentElement.setAttribute("data-variant", "x");
const sync = heard.length;
const walker = doc.createTreeWalker(screen, D.NodeFilter.SHOW_TEXT, null);
const texts = [];
for (let n = walker.nextNode(); n; n = walker.nextNode()) { texts.push(n.data); }
const loose = doc.createElement("span");
Promise.resolve().then(() => {
  mo.disconnect();
  doc.getElementById("i").textContent = "after";
  return Promise.resolve();
}).then(() => {
  console.log(JSON.stringify({ sync, heard, attrs, texts, connected: [screen.isConnected, loose.isConnected, screen.firstChild.firstChild.isConnected] }));
});
"""


@ui_only
def test_the_small_dom_hears_changes_and_walks_text_as_a_browser_does() -> None:
    """tests/mini_dom.js (for tests/page_words.js, #98): a MutationObserver hears a text change, children added and removed
    and an attribute named in its filter, only under what it observes, in one batch a microtask later, and nothing once it
    is disconnected; createTreeWalker gives the text nodes in document order; isConnected says whether a node is in the page.
    gates.js rewords the page with exactly these."""
    run = subprocess.run([node_binary(), "-e", MINI_DOM_OBSERVED, str(MINI_DOM_JS)], capture_output=True, encoding="utf-8",
                         timeout=60, check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    assert out["sync"] == 0                                                             # nothing is heard synchronously
    # one batch, #off's change unheard; markup parsed into the page is heard level by level (a browser sends the one record
    # of <u>), which an observer that walks what was added reads the same
    assert out["heard"] == [["characterData:#Uno :/", "childList:i#i:/#x", "childList:i#i:#y/", "childList:b:/#two",
                             "childList:b:u/", "childList:u:#three/"]]
    assert out["attrs"] == [["data-theme=null"]]                                        # data-variant is not in the filter
    assert out["texts"] == ["Uno ", "three", "y"]
    assert out["connected"] == [True, False, True]


MINI_DOM_RAW_AFTER_DOTTED_I = r"""
const D = require(process.argv[1]);
const doc = D.createDocument('<html><body><p>' + "İ".repeat(12) + '</p><script src="a.js"></script><SCRIPT src="b.js">x<\/b' +
  '</Script><style>p{}</style><p id="after">z</p></body></html>');
console.log(JSON.stringify({ scripts: doc.querySelectorAll("script").map((s) => [s.getAttribute("src"), s.textContent]),
  style: doc.querySelector("style").textContent, after: doc.getElementById("after").textContent }));
"""


@ui_only
def test_the_small_dom_ends_a_script_where_its_closing_tag_is_after_a_dotted_capital_i() -> None:
    """tests/mini_dom.js (#98): a script's or a style's text ends at its own closing tag in any case, also after text whose
    lowercase is longer than it (Turkish's İ lowercases to two code units). The pseudo-locale's shell holds many, and the
    parser once found the end in a lowercased copy and lost the next script (charts.js, for the English-left scan)."""
    run = subprocess.run([node_binary(), "-e", MINI_DOM_RAW_AFTER_DOTTED_I, str(MINI_DOM_JS)], capture_output=True,
                         encoding="utf-8", timeout=60, check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    assert json.loads(run.stdout) == {"scripts": [["a.js", ""], ["b.js", "x</b"]], "style": "p{}", "after": "z"}


GATES_LEAVES_WORDS = r"""
const fs = require("fs");
const vm = require("vm");
const D = require(process.argv[1]);
const doc = D.createDocument('<html lang="en" data-theme="gates"><head></head><body><div id="screen"><main id="main">' +
  '<section data-card="cost"><div class="nm-card-t"><h2 class="nm-ttl">Cost</h2><span class="nm-meta-t" id="range" ' +
  'title="OCT 1 - NOV 1 · at list prices, as app.js wrote it">OCT 1 - NOV 1 · at list prices</span></div>' +
  '<div class="nm-big" id="big">13%</div></section>' +
  '<section data-card="limit-session"><div class="nm-card-t"><span class="nm-tag" id="tag" title="SESSION">SESSION</span>' +
  '<span class="nm-meta-t" id="window" title="5-hour window">5-hour window</span></div>' +
  '<span class="nm-chip" id="chip" data-tone="ok">UNDER PACE</span><div class="nm-mrow"><span class="k" id="model">OPUS 5.5</span></div>' +
  '<p class="nm-story" id="story">RESETS WED 7:39 PM. 3 MIN, 1.5M, UPLINK LIVE, DATA AGE 3 H</p>' +
  '<svg class="mon-chart"><text class="mon-t" id="svg">TODAY</text></svg><input id="box" placeholder="AUTO"></section>' +
  '<section data-card="surfaces"><div class="nm-card-t"><span class="nm-meta-t" id="bare">SHARE, 7 DAYS</span></div></section>' +
  '</main><div class="nm-tip" id="tip">FRI, OCT 2: $1.20 api-equivalent</div></div></body></html>');
const box = { document: doc, MutationObserver: D.MutationObserver, NodeFilter: D.NodeFilter, WeakRef, console,
  fetch: () => Promise.reject(new Error("no server here")) };
Object.setPrototypeOf(box, D.Target.prototype);
box.window = box;
box.self = box;
doc.defaultView = box;
vm.createContext(box);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), box, { filename: "gates.js" });
const IDS = ["range", "tag", "window", "model", "story", "svg", "bare", "tip"];
const read = () => {
  const out = Object.fromEntries(IDS.map((id) => {
    const el = doc.getElementById(id);
    return [id, [el.textContent, el.getAttribute("title")]];
  }));
  out.box = doc.getElementById("box").getAttribute("placeholder");
  out.tone = doc.getElementById("chip").getAttribute("data-g-tone");
  out.big = doc.getElementById("big").childNodes.map((n) => (n.nodeType === 3 ? n.nodeValue : n.localName + ":" + n.textContent));
  return out;
};
const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
const out = {};
(async () => {
  box.USAGE_MONITOR_THEME_FX.gates.start();
  await tick();
  out.started = read();
  // app.js draws the card again in capitals, and changes words in place
  doc.querySelector('[data-card="cost"] .nm-card-t').innerHTML = '<h2 class="nm-ttl">Cost</h2><span class="nm-meta-t" id="range" ' +
    'title="SEP 1 - OCT 1 · at list prices, as app.js wrote it">SEP 1 - OCT 1 · at list prices</span>';
  doc.getElementById("model").firstChild.nodeValue = "SONNET 4.5";
  doc.getElementById("tip").textContent = "SAT, OCT 3: $2.40 api-equivalent";
  await tick();
  out.redrawn = read();
  doc.documentElement.setAttribute("data-theme", "nostromo");     // another look: what this script changed goes back
  await tick();
  out.left = read();
  doc.documentElement.setAttribute("data-theme", "gates");
  await tick();
  out.back = read();
  console.log(JSON.stringify(out));
})();
"""


@ui_only
def test_gates_js_changes_no_word_and_no_title() -> None:
    """#101 (B2-1 on the small DOM, and #98's subtitle titles): gates.js changes no word the page writes, whatever its case:
    capitals given to it directly in a card's tag and subtitle, a model row, a story with dates, units, a magnitude, a link
    state and a data age, a chart's text, a placeholder, a subtitle with no title, and the tooltip, as app.js first draws them,
    draws them again and changes them in place; and no title (a subtitle keeps the title app.js gave it, which says the words
    it shows in every look since #101). It still does its own work: a chip's tone, a big percentage's small sign (put back
    when another look takes over)."""
    run = subprocess.run([node_binary(), "-e", GATES_LEAVES_WORDS, str(MINI_DOM_JS), str(WEBUI / "themes" / "gates.js")],
                         capture_output=True, encoding="utf-8", timeout=60, check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    written = {"range": ["OCT 1 - NOV 1 · at list prices", "OCT 1 - NOV 1 · at list prices, as app.js wrote it"],
               "tag": ["SESSION", "SESSION"], "window": ["5-hour window", "5-hour window"], "model": ["OPUS 5.5", None],
               "story": ["RESETS WED 7:39 PM. 3 MIN, 1.5M, UPLINK LIVE, DATA AGE 3 H", None], "svg": ["TODAY", None],
               "bare": ["SHARE, 7 DAYS", None], "tip": ["FRI, OCT 2: $1.20 api-equivalent", None], "box": "AUTO"}
    redrawn = dict(written, range=["SEP 1 - OCT 1 · at list prices", "SEP 1 - OCT 1 · at list prices, as app.js wrote it"],
                   model=["SONNET 4.5", None], tip=["SAT, OCT 3: $2.40 api-equivalent", None])
    assert out["started"] == dict(written, tone="ok", big=["13", "small:%"])
    assert out["redrawn"] == dict(redrawn, tone="ok", big=["13", "small:%"])
    assert out["left"] == dict(redrawn, tone=None, big=["13%"])
    assert out["back"] == out["redrawn"]


# The motion sheets index.html links after the theme's own, in its order: motion.css and each theme's (#69: Starbase's too)
INDEX_MOTION_SHEETS = re.findall(r'<link rel="stylesheet" href="/static/((?:themes/\w+\.)?motion\.css)">', INDEX)
CASE_SHEETS_JS = r"""
console.log(JSON.stringify(require(process.argv[1]).SHEETS("t")));
"""


@ui_only
def test_the_case_check_reads_every_motion_sheet_the_page_links() -> None:
    """tests/css_case.js reads a look's sheets as index.html links them: the theme's own, then motion.css and every theme's
    motion sheet, in the page's order. Its list is written out, so a theme whose motion sheet the page links and the list
    left out would go unread (#69: Starbase's was)."""
    assert INDEX_MOTION_SHEETS[0] == "motion.css"
    assert INDEX_MOTION_SHEETS[1:] == [f"themes/{theme_id}.motion.css" for theme_id in added_themes.with_file(".motion.css")]
    run = subprocess.run([node_binary(), "-e", CASE_SHEETS_JS, str(Path(__file__).resolve().parent / "css_case.js")],
                         capture_output=True, encoding="utf-8", timeout=60, check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    assert json.loads(run.stdout) == ["themes/t.css", *INDEX_MOTION_SHEETS]


CASE_RESET_JS = r"""
const C = require(process.argv[1]);
const D = require(process.argv[2]);
const rules = C.caseRules(process.argv[3], "t");
const doc = D.createDocument('<html><body><div class="bar"><span id="s">a</span><button id="b">b<span id="bs">c</span></button>' +
  '<button class="up" id="u">d</button><input id="i"><select id="sel"></select><textarea id="ta"></textarea></div></body></html>');
const out = {};
for (const id of ["s", "b", "bs", "u", "i", "sel", "ta"]) { out[id] = C.caseOf(doc.getElementById(id), rules, new Map()).value; }
out.shown = C.shownIn("Refresh", out.u);
console.log(JSON.stringify(out));
"""


@ui_only
def test_the_case_check_knows_the_browsers_reset_of_buttons_and_fields(tmp_path: Path) -> None:
    """tests/css_case.js (#98's critic 21): a button, an input, a select and a textarea take the browser's own
    text-transform: none, not their parent's, unless a rule names them; what is inside a button takes the button's. So a
    capitals rule on the header's right side does not pass for capitals on its Refresh button."""
    (tmp_path / "themes").mkdir()
    (tmp_path / "themes" / "t.css").write_text(".bar { text-transform: uppercase; }\n.up { text-transform: uppercase; }\n",
                                               encoding="utf-8")
    for sheet in INDEX_MOTION_SHEETS:
        (tmp_path / sheet).write_text("", encoding="utf-8")
    run = subprocess.run([node_binary(), "-e", CASE_RESET_JS, str(Path(__file__).resolve().parent / "css_case.js"),
                          str(MINI_DOM_JS), str(tmp_path)], capture_output=True, encoding="utf-8", timeout=60, check=False,
                         creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    assert json.loads(run.stdout) == {"s": "uppercase", "b": "none", "bs": "none", "u": "uppercase", "i": "none", "sel": "none",
                                      "ta": "none", "shown": "REFRESH"}


# ── The statistics pages' words (#99): marks, plurals, hidden text, the export line, the capitals ──────────────────────

@ui_only
def test_names_on_the_statistics_pages_are_marked_outside_english(checks: dict[str, Any]) -> None:
    """#99: on a French page whose catalog has none of these words, a name is marked translate="no" on its own element (a
    session's title and folder, a model id, the plan's name, a chart's row of a tool, a model or an effort level) and the
    monitor's own text is marked as English (the pipeline's last error, nm-data only while it is shown); the page's words for
    a missing name are English words, not names (Untitled session, None, the row with no name). English keeps the markup it
    had: no translate mark anywhere."""
    en, fr = checks["stats99"]["marks"]["en"], checks["stats99"]["marks"]["fr"]
    assert f'<td class="lead nm-trunc" translate="no" title="Fix the login loop · Opus 5.5 · 1 pull request · subagents 1,00{NB}$">Fix the login loop</td>' in fr["sessions"]
    assert '<td class="nm-trunc" translate="no" title="C:\\Demo\\atlas-web">atlas-web</td>' in fr["sessions"]
    assert f'<td class="lead nm-trunc" lang="en" title="Untitled session ·  · subagents 0,00{NB}$">Untitled session</td>' in fr["sessions"]
    assert '<li translate="no">claude-next-1</li>' in fr["unpriced"] and '<li class="nm-none" lang="en">None</li>' in fr["none"]
    assert '<b translate="no">MAX 5X</b>' in fr["pipeline"] and '<b lang="en">None</b>' in fr["pipeline"] and "nm-data" not in fr["pipeline"]
    assert '<b class="nm-data" lang="en">database is locked</b>' in fr["pipelineError"]
    assert '<td colspan="5" class="r nm-closed" lang="en">Not open</td>' in fr["windowClosed"]
    assert all(named for label, named, whole, lang in fr["named"][:10]) and fr["named"][10] == ["1 other built-in tools", False, True, "en"]
    assert '<text class="mon-t" lang="en" x="0"' in fr["tools"] and fr["tools"].count("lang=") == 1      # the other row, English
    assert fr["tools"].count('translate="no"') == 10 and fr["breakdown"] == [["Opus 5.5", True], ["(unknown)", False]]
    assert fr["effort"].count('<text class="mon-t" translate="no"') == 1
    # English: as before, no mark of either kind on a name; the last error's class only while it is shown
    for name, html in en.items():
        assert "translate=" not in json.dumps(html) and "lang=" not in json.dumps(html), name
    assert '<td class="lead nm-trunc" title="Fix the login loop · Opus 5.5 · 1 pull request · subagents $1.00">Fix the login loop</td>' in en["sessions"]
    assert "<li>claude-next-1</li>" in en["unpriced"] and '<li class="nm-none">None</li>' in en["none"]
    assert "<b>MAX 5X</b>" in en["pipeline"] and "<b>None</b>" in en["pipeline"] and '<b class="nm-data">database is locked</b>' in en["pipelineError"]
    assert not any(named for _, named, _, _ in en["named"]) and en["breakdown"] == [["Opus 5.5", False], ["(unknown)", False]]
    assert en["named"][10] == ["1 other built-in tools", False, False, "en"]       # English's row: not whole, as it always was


@ui_only
def test_the_tool_mix_draws_englishs_other_row_as_before(checks: dict[str, Any]) -> None:
    """#99's review: the tool mix's "N other built-in tools" row is whole (never cut, its label column grown to it) outside
    English only. In English app.js's own rows (21 tools: "11 other built-in tools") draw every chart width from 300 to 560
    px byte for byte as the same rows with no whole flag, the row cut in its middle where its column is too narrow, as
    12245c9 drew it; on a French page whose catalog lacks the words the row is whole (English's words, marked lang="en")
    and the column grows for it where it is narrow."""
    mix = checks["stats99"]["toolMix"]
    en, fr = mix["en"], mix["fr"]
    assert en["other"] == ["11 other built-in tools", False, "en"]
    assert all(en["same"].values()) and len(en["same"]) == 9, en["same"]
    cut = [w for w, label in en["labels"].items() if "…" in label]
    assert cut and cut == [w for w, label in en["labels"].items() if ">11 other built-in tools<" not in label], en["labels"]
    assert all('lang=' not in label for label in en["labels"].values())
    assert fr["other"] == ["11 other built-in tools", True, "en"]
    assert all(label.endswith(' lang="en" x="0" y="257">11 other built-in tools</text>') for label in fr["labels"].values()), fr["labels"]
    assert not all(fr["same"].values()) and all(not fr["same"][w] for w in cut), fr["same"]     # grown where English cuts


@ui_only
def test_charts_own_words_carry_their_language_on_another_languages_page(checks: dict[str, Any]) -> None:
    """#99's review: a text of charts.js's own words that is not in the page's language (English behind a French catalog that
    lacks the calendar legend) carries lang="en" on its <text>, so a look's CSS capitals take English's rules; the ring's name
    on its <svg> (its only words). A French catalog's own legend, a legend the page gives (unless it says its legendLang is
    another) and English's page carry none, as before. A bar chart's row label carries the row's lang where it is not the
    page's."""
    langs = checks["stats99"]["chartLangs"]
    assert [re.sub(r' x="[^"]*" y="[^"]*"', "", tag) for tag in langs["en"]] == ['<text class="mon-t is-end">LESS</text>', '<text class="mon-t">MORE</text>']
    assert [re.sub(r' x="[^"]*" y="[^"]*"', "", tag) for tag in langs["fr"]] == ['<text class="mon-t is-end" lang="en">LESS</text>',
                                                                               '<text class="mon-t" lang="en">MORE</text>']
    assert [re.sub(r' x="[^"]*" y="[^"]*"', "", tag) for tag in langs["frOwn"]] == ['<text class="mon-t is-end">MOINS</text>', '<text class="mon-t">PLUS</text>']
    assert all("lang=" not in tag for tag in langs["frGiven"] + langs["enGivenEnglish"]) and len(langs["frGiven"]) == 2
    assert [tag.count(' lang="en"') for tag in langs["frGivenEnglish"]] == [1, 1]
    ring = langs["ring"]
    assert ring["en"].startswith('<svg class="mon-chart mon-ring" viewBox="0 0 72 72" role="img" aria-label="34.5 percent">')
    assert ring["fr"].startswith('<svg class="mon-chart mon-ring" viewBox="0 0 72 72" role="img" lang="en" aria-label="34,5 percent">')
    assert 'lang=' not in ring["frOwn"] and 'aria-label="34,5 pour cent"' in ring["frOwn"]
    assert "lang=" not in langs["rowEn"]
    assert langs["rowFr"].count('lang="en"') == 1 and '<text class="mon-t" lang="en" x="0" y="17">Bash</text>' in langs["rowFr"]


@ui_only
def test_the_statistics_plurals_follow_the_languages_rules(checks: dict[str, Any]) -> None:
    """#99: each plural sentence of the three pages takes the form its language's rules give the figure as shown: English
    "1 request" and "2 requests" (and "1 requests" where English always wrote the one form, critic 4); French one for 0, 1
    and 1.5 (the comparison's unit, whose figure is shown to one place below 10), many for a million; Spanish one only for
    1; Turkish one and other. A comparison's unit takes the form of its figure as shown, rounded (#99's review): 1.96 shows
    as 2,0 and takes French other, 0.96 shows as 1,0 and takes Spanish one, 999,999.6 shows as a million and takes many; the
    metres and kilometres alike (1,990 m shows as 2,0 km). English's units are as they were. The calendar's tooltip, the MCP
    tooltip's two counts (each its own), the odometer's facts and the comparison's unit are the catalog's forms, never
    English's in another language."""
    p = checks["stats99"]["plurals"]
    en = p["en"]
    assert en["1"]["tip"] == "WED, OCT 21, 2026: $1.00 API-equivalent, 5 tokens, 1 request"
    assert en["2"]["tip"] == "WED, OCT 21, 2026: $1.00 API-equivalent, 5 tokens, 2 requests"
    assert en["0"]["tip"] == "WED, OCT 21, 2026: no activity"
    assert en["1"]["mcp"] == "github (MCP server): 1 call across 2 tools" and en["2"]["mcp"] == "github (MCP server): 2 calls across 1 tool"
    assert en["1"]["odometer"] == "<span><b>1</b> requests</span><span><b>0</b> output tokens</span><span><b>$0.00</b> API-equivalent</span><span><b>1</b> active days</span>"
    assert en["1"]["unit"] == en["2"]["unit"] == "copies of War and Peace"
    fr = p["fr"]
    assert fr["0"]["tip"].endswith(": no activity")                                   # no request: the catalog's other sentence
    assert fr["1"]["tip"].startswith("TIP-ONE ") and fr["2"]["tip"].startswith("TIP-OTHER ") and fr["1000000"]["tip"].startswith("TIP-MANY ")
    assert fr["1.5"]["tip"].startswith("TIP-OTHER ") and fr["1.5"]["tip"].endswith(" 2")          # shown as 2: rounded, like the figure
    assert "CALLS-ONE 1" in fr["1"]["mcp"] and "TOOLS-OTHER 2" in fr["1"]["mcp"] and "CALLS-OTHER 2" in fr["2"]["mcp"] and "TOOLS-ONE 1" in fr["2"]["mcp"]
    assert "REQ-ONE <b>0</b>" in fr["0"]["odometer"] and "DAYS-ONE <b>0</b>" in fr["0"]["odometer"] and "REQ-MANY <b>1" in fr["1000000"]["odometer"]
    assert (fr["1"]["unit"], fr["1.5"]["unit"], fr["2"]["unit"], fr["1000000"]["unit"]) == ("UNIT-ONE", "UNIT-ONE", "UNIT-OTHER", "UNIT-MANY")
    es, tr = p["es"], p["tr"]
    assert es["1"]["tip"].startswith("TIP-ONE ") and es["2"]["tip"].startswith("TIP-OTHER ") and es["1000000"]["tip"].startswith("TIP-MANY ")
    assert tr["1"]["tip"].startswith("TIP-ONE ") and tr["2"]["tip"].startswith("TIP-OTHER ") and "CALLS-ONE 1" in tr["1"]["mcp"]
    assert checks["stats99"]["countOf"] == [1, 2, None, 2]
    units = checks["stats99"]["compareUnits"]
    assert [row[2:] for row in units["en"]] == [
        ["1.0", "copies of War and Peace"], ["1.0", "copies of War and Peace"], ["1.5", "copies of War and Peace"],
        ["2.0", "copies of War and Peace"], ["1,000,000", "copies of War and Peace"], ["2.0", "sets of the Encyclopaedia Britannica"],
        ["2.0", "metres of printed pages"], ["150", "metres of printed pages"], ["2.0", "km of printed pages"],
        ["1000.0", "km of printed pages"]]
    assert [row[2:] for row in units["fr"]] == [
        ["1,0", "UNIT-ONE"], ["1,0", "UNIT-ONE"], ["1,5", "UNIT-ONE"], ["2,0", "UNIT-OTHER"], [f"1{NNB}000{NNB}000", "UNIT-MANY"],
        ["2,0", "sets of the Encyclopaedia Britannica"], ["2,0", "M-OTHER"], ["150", "M-OTHER"], ["2,0", "KM-OTHER"], ["1000,0", "KM-OTHER"]]
    assert [row[3] for row in units["es"][:5]] == ["UNIT-ONE", "UNIT-ONE", "UNIT-OTHER", "UNIT-OTHER", "UNIT-MANY"]


@ui_only
def test_hidden_sizing_text_uses_the_catalogs_words(checks: dict[str, Any]) -> None:
    """#99: the text that holds a note's room while its report is on its way is the real note's: Efficiency's toolbar note in
    the form a count of ten takes (the form most counts take; French reads 0 as one, critic 14) over a range as the page
    writes one, the range's and the count's digits zeroed and the window's own words as they are; the cost toolbar's
    cost.toolbar.note over the locale's money zeroed; the comparison's the first comparison's words, its unit in the form of
    ten. In English, the pseudo-locale and French, and on a French page with English's words (marked lang="en")."""
    h = checks["stats99"]["hidden"]
    pending = ' data-pending="" aria-hidden="true"'
    assert h["en"]["efficiency-week"] == [pending, "the last 7 days, OCT 00 - NOV 00, 00 active days"]
    assert h["en"]["efficiency-session"] == [pending, "this session, 00 active days"]
    assert h["en"]["cost"] == [pending, "the last 7 days, $000.00 API-equivalent at list prices"]
    assert ('<div class="nm-cmp-u" data-pending="" aria-hidden="true">copies of War and Peace</div><p class="nm-cmp-t" data-pending="" '
            'aria-hidden="true">Everything Claude has written back to you, thinking included, would fill this many copies.</p>') in h["en"]["compare"]
    # the pseudo-locale's own forms around English's window words (its catalog here has only the notes): marked as English
    assert h["pseudo"]["efficiency-week"] == [pending + ' lang="en"', "[OTHER the last 7 days, OCT 00 - NOV 00, 00]"]
    assert h["pseudo"]["efficiency-session"] == [pending + ' lang="en"', "[OTHER this session, 00]"]
    fr = h["fr"]
    assert fr["efficiency-week"] == [pending, f"OTHER les 7 derniers jours, 00 OCT. - 00 NOV., 00"]
    assert fr["efficiency-session"] == [pending, "OTHER cette session, 00"]
    assert fr["cost"] == [pending, f"les 7 derniers jours : 000,00{NB}$ en équivalent API"]
    assert ">exemplaires de Guerre et Paix</div>" in fr["compare"] and ">Tout ce que Claude vous a répondu remplirait autant d&#39;exemplaires.</p>" in fr["compare"]
    english = h["frEnglish"]
    assert english["efficiency-week"] == [pending + ' lang="en"', "the last 7 days, 00 OCT. - 00 NOV., 00 active days"]
    assert ' lang="en">copies of War and Peace</div>' in english["compare"]


@ui_only
def test_the_export_line_is_one_sentence_each_time(checks: dict[str, Any]) -> None:
    """#99: the export card's line is one catalog sentence for each thing that can happen, in natural case (Nostromo and Night
    City set the capitals; English shows as before, the record holds it): the file's path, the name of a download and the save
    dialog's own error (Python's, #102's) as they came in the path's span (lang="en" translate="no"); a reason the page words
    (the file you chose, unknown error, the monitor's refusal by its status, a download that failed) in the same span as
    words: no translate mark, and its language marked only where it is not the line's; the browser's own text when the
    request could not be made ("Failed to fetch", #99's decision 6) as it came, as English. The line's element is marked with
    the language of its words."""
    en = checks["stats99"]["exportLines"]["en"]
    path = '<span class="nm-path" lang="en" translate="no">'
    assert en["preparing-saved"] == ["Preparing CSV\u2026", "en"]
    assert en["saved"] == [f"Saved CSV to {path}C:\\Users\\demo\\x.csv</span>", "en", False, True, None]
    assert en["chosen"][:3] == ['Saved CSV to <span class="nm-path">the file you chose</span>', "en", False]
    assert en["cancelled"][:3] == ["Export cancelled", "en", False]
    assert en["error"][:3] == [f"Not saved: {path}[Errno 13] Permission denied</span>", "en", True]
    assert en["unknown"][:3] == ['Not saved: <span class="nm-path">unknown error</span>', "en", True]
    assert en["throws"][:3] == en["rejects"][:3] == ["Not saved: the save dialog could not open", "en", True]
    assert en["downloaded"] == [f"Downloaded {path}claude-usage-daily-2026-10-21.json</span>", "en", False]
    assert en["refused"] == ['Not saved: <span class="nm-path">the monitor answered 404</span>', "en", True]
    assert en["network"] == [f"Not saved: {path}Failed to fetch</span>", "en", True]
    assert en["unreadable"] == ['Not saved: <span class="nm-path">the download failed</span>', "en", True]
    english = ENGLISH_CATALOG
    for key in ("preparing", "saved", "chosen_file", "cancelled", "failed", "no_dialog", "downloaded", "reason_unknown", "reason_http", "reason_download"):
        text = english["history.export." + key]
        assert text[:1].islower() or text == text[:1] + text[1:].lower().replace("csv", "CSV") or "{" in text, key   # natural case, not capitals
    # a French page with English's words: the line's element is marked, the phrase inside it is not (it is the line's language)
    fr = checks["stats99"]["exportLines"]["fr"]
    assert fr["saved"][1:] == ["en", False, True, "en"] and fr["chosen"][0] == en["chosen"][0] and fr["refused"] == en["refused"]
    # the French line, an English reason: the reason's span says so, and is still never translate="no"
    own = checks["stats99"]["exportLines"]["frOwn"]
    assert own["refused"] == ['Non enregistré : <span class="nm-path" lang="en">the monitor answered 404</span>', "fr", True]
    assert own["chosen"][:2] == ['CSV enregistré dans <span class="nm-path" lang="en">the file you chose</span>', "fr"]
    assert own["error"][0] == f"Non enregistré : {path}[Errno 13] Permission denied</span>" and own["error"][4] is None
    for lines in (en, fr, own):
        for name, line in lines.items():
            assert line[0].count('translate="no"') == (name in ("saved", "error", "downloaded", "network")), name


@ui_only
def test_the_new_capitals_come_from_css_on_the_statistics_pages(checks: dict[str, Any]) -> None:
    """#99 (plan 1.6): the words the page wrote in capitals and now writes in natural case get their capitals from the looks'
    stylesheets, by classes, attributes and :not() only (tests/css_case.js reads them): the windows table's row labels and its
    "Not open", the pipeline card's rows (Nostromo's new rule; Night City sets every row's value in capitals already) and a
    model list's "None", in Nostromo, Night City and Edgerun; Gates shows them as written. A session's title stays data in its
    own case everywhere, and the pipeline's last error (the monitor's own text, nm-data) stays as it came in Nostromo, as it
    did, and in capitals in Night City, as it was. Starbase sets the model list's "None" in capitals too (#73)."""
    caps = checks["stats99"]["caps"]
    assert set(caps) == {"nostromo", "night_city", "edgerun", "gates-dark", "gates-light"}
    for look, found in caps.items():
        gates = look.startswith("gates")
        up = "none" if gates else "uppercase"
        assert found["windowLabel"] == [up, "Today"] and found["notOpen"] == [up, "Not open"], look
        assert found["pipelineLabel"] == [up, "Link"] and found["pipelineLink"] == [up, "Uplink live"], look
        assert found["pipelineNone"] == [up, "None", None] and found["none"] == [up, "None"], look
        assert found["sessionTitle"] == ["none", "Fix the login loop"], look
        error = "none" if look in ("nostromo", "gates-dark", "gates-light") else "uppercase"
        assert found["pipelineError"] == [error, "database is locked"], look
    rules = [line for theme in THEME_IDS for line in THEME_CSS[theme].splitlines()
             if re.search(r"nm-closed|nm-none|nm-data|data-card=\"(?:windows|pipeline)\"\] \.nm-(?:table|kv)", line) and "text-transform" in line
             and 'data-card="guard"' not in line]                # #100's guard rule names nm-data too: its own test holds it
    # Nostromo's three, Night City's three, Gates' one, Starbase's one (#73), Overseer's four (#80: Limits' facts too)
    assert len(rules) == 12, rules
    assert not any(re.search(r":(?!not\()[a-z-]+", line.split("{")[0]) for line in rules), rules     # classes, attributes and :not() alone


@ui_only
def test_english_on_a_french_page_is_marked_on_the_statistics_pages(page_words: dict[str, Any]) -> None:
    """#99: on a French page whose catalog has none of these words, every English word of Cost & value, Efficiency and History
    sits in an element marked lang="en" (a name in one marked translate="no"), live, in Nostromo and Night City; what has no
    mark is the page's own French figures, dates and durations. Charts' SVG text is left out (its labels are formats and
    names)."""
    unmarked = page_words["entrance"]["unmarkedStats"]
    assert set(unmarked) == {f"{look}|fr|live|{page}" for look in ("nostromo", "night_city") for page in ("cost", "efficiency", "history")}
    texts = [value for value in ENGLISH_CATALOG.values() for value in (value.values() if isinstance(value, dict) else [value])]
    english = {word.lower() for text in texts for word in re.findall(r"[A-Za-z]{4,}", text)}
    for key, found in unmarked.items():
        assert found, key                                                   # the figures are there to read
        words = [text for text in found if {word.lower() for word in re.findall(r"[A-Za-z]{4,}", text)} & english]
        assert not words, (key, words)


# ── A running update in the update banner (#114) ──────────────────────────────────

# A running update as Settings, Overview and About showed it before #114 drew the run into the update banner, in each of the
# five looks: tests/page_words.js --record-update on the code at 70a1783 (tests/fixtures/page_words_english_update.json), from
# #98's frozen answers with a release on offer that the monitor installs itself and the update status route answering one
# record of a run. Never re-recorded: held to the sha256 it was made with (the recorder's LF form).
RECORDS_114 = {"page_words_english_update.json": "f354d08cc0108e5b3a7eba5e7fc55b1dbb968f0866a6e042e205cc07a7ec475d"}
UPDATE_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "page_words_english_update.json").read_text(encoding="utf-8"))
UPDATE_THEN = page_views(UPDATE_RECORD)
# The banner's region on the pages the record views it on
BANNER_REGION = {"overview": "top:update", "about": "top:about-update"}


def test_the_update_record_is_as_first_made() -> None:
    """#114's record is never re-recorded or edited: the file is, byte for byte, what page_words.js --record-update wrote on
    the code at 70a1783 (in the recorder's LF form). It covers each state of a run that the English scan's update-run passes
    show at their first ask (english_left.UPDATE_RUNS: every phase, a stall, every failure code), a record with no run, and
    two runs Settings had seen before the banner's page was opened again, in all five looks: on Settings the System card
    and the run's block, on Overview and About the banner with its one line."""
    import english_left

    for name, sha in RECORDS_114.items():
        data = (FIXTURES_DIR / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == sha, f"{name} is not the file its recorder made"
    record = UPDATE_RECORD
    assert record["looks"] == PAGE_LOOKS and record["_about"][0].startswith("A running update before #114")
    assert len(record["strings"]) == len(set(record["strings"]))
    runs = [f"update-run:{state}" for state in english_left.UPDATE_RUNS]
    carried = ["update-carried:downloading", "update-carried:failed-network"]
    assert [c["name"] for c in record["cases"]] == runs + ["update-idle"] + carried
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in PAGE_LOOKS for page in c["pages"]]
    assert list(UPDATE_THEN) == keys
    for key, view in UPDATE_THEN.items():
        case, _look, page = key.split("|")
        if page == "settings":
            block = view["block:update"]["text"]
            assert (block == "") == (case == "update-idle"), key
            assert block in view["card:system"]["text"], key
        else:
            banner = view[BANNER_REGION[page]]["text"]
            assert "9.9.9 IS AVAILABLE" in banner.upper() and "UPDATE NOW" in banner.upper(), key
            assert "DOWNLOAD" not in banner.upper().replace("DOWNLOADING AND CHECKING", ""), key    # no run in it yet
    steps = "\n".join(view["block:update"]["text"] for key, view in UPDATE_THEN.items() if key.endswith("|nostromo|settings"))
    for words in ("DOWNLOADCHECKRESTART", "4.2 of 21.0 MB", "Connecting to GitHub", "DOWNLOADING VERSION 9.9.9.",
                  "CHECKING THE DOWNLOAD", "THE DOWNLOAD HAS STALLED", "THE DOWNLOAD STOPPED: GITHUB ANSWERED HTTP 404."):
        assert words in steps, words


@pytest.fixture(scope="module")
def update_words() -> dict[str, Any]:
    """What tests/page_words.js --update reads off Settings, Overview and About during a run now (one node run for the
    module, the record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--update"], capture_output=True, text=True, timeout=600,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def banner_with_run(key: str, then: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """A view of #114's record as the page shows it once the banner shows the run: Settings as it was; on Overview and About
    the banner's region is its text followed by the text of the run's block on Settings in the same state and look (the slot
    comes after the banner's line), with the block's attributes after the banner's own, and every other region as it was.
    With no run (update-idle) the block is hidden and empty, so the view is the record's."""
    case, look, page = key.split("|")
    if page == "settings":
        return then
    block = UPDATE_THEN[f"update-run:{case.split(':', 1)[1]}|{look}|settings" if ":" in case else key.replace(page, "settings")]["block:update"]
    region = BANNER_REGION[page]
    return {**then, region: {"text": then[region]["text"] + block["text"], "attrs": then[region]["attrs"] + block["attrs"]}}


@ui_only
def test_settings_keeps_its_run_and_the_banner_shows_it_as_settings_does(update_words: dict[str, Any]) -> None:
    """#114: during a run Settings reads as the record has it, byte for byte, in every look; Overview and About read as the
    record has them with the run's block in the banner, under its line, its text and attributes Settings' block's in the
    same state and look (banner_with_run): the same words, the same case from the look's sheets (and in gates after
    gates.js), the same figures. Each view is a fresh page that shows what its first ask was answered: the banner asks at
    once, not a tick later (#114's critic 1: page_words.js fires no timer). The carried cases open Settings, then stop
    answering and open the banner's page again: what it shows of the run is drawn as the page opens, before any answer
    (critic 2). The page met no error on the way."""
    assert update_words["problems"] == []
    now = page_views(update_words)
    assert list(now) == list(UPDATE_THEN)
    differences = []
    for key, then in UPDATE_THEN.items():
        wanted = banner_with_run(key, then)
        for name in sorted(set(wanted) | set(now[key])):
            if wanted.get(name) != now[key].get(name):
                differences.append(f"{key} {name}:\n  want {json.dumps(wanted.get(name), ensure_ascii=False)[:600]}\n"
                                   f"  now  {json.dumps(now[key].get(name), ensure_ascii=False)[:600]}")
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])
    shown = [key for key in UPDATE_THEN if not key.endswith("|settings") and not key.startswith("update-idle|")]
    assert len(shown) == 18 * 5 * 2 + 2 * 5 * 2
    assert all(now[key][BANNER_REGION[key.split("|")[2]]]["text"] != UPDATE_THEN[key][BANNER_REGION[key.split("|")[2]]]["text"]
               for key in shown)


@ui_only
def test_english_in_the_banners_run_is_marked_on_a_french_page(update_words: dict[str, Any]) -> None:
    """#114: on a French page whose catalog has none of the run's words, the banner's run is English's, every word of it in an
    element marked lang="en" (tHtml), as the rest of the banner is: Overview and About, every state of the record, in nostromo
    and gates-dark. The sizes are written in French numbers inside English's words."""
    french = update_words["french"]
    cases = [c for c in UPDATE_RECORD["cases"]]
    assert set(french) == {f"{c['name']}|{look}|{page}" for c in cases for look in ("nostromo", "gates-dark")
                           for page in c["pages"] if page != "settings"}
    for key, found in french.items():
        assert found["banner"] and found["unmarked"] == [], (key, found["unmarked"])
        assert (found["run"] != "") == (not key.startswith("update-idle|")), key
    assert "4,2 of 21,0 MB" in french["update-run:downloading|nostromo|overview"]["run"]
    assert "Download" in french["update-run:downloading|gates-dark|about"]["run"]


# ── Python's words on the page (#102) ─────────────────────────────────────────────

# The page's views of Python's own English before #102 gave it codes and the catalog's words, in each of the five looks:
# tests/page_words.js --record-python on the code at ff2fa46, given the answers tests/python_words.py --answers made from the
# same code (tests/fixtures/page_words_english_python.json). Never re-recorded: held to the sha256 it was made with (the
# recorder's LF form). Beside each region's text and attributes it holds its markup (html: elements, classes, lang and
# translate marks), so the rewritten readers keep English's markup too (#102's critic 9).
PYTHON_PAGE_RECORD_SHA = "e5e0f9527490332ab1a97afba41b8be047125d3b12ce9244995a602d44d90a97"
PYTHON_PAGE_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "page_words_english_python.json").read_text(encoding="utf-8"))
PYTHON_PAGE_THEN = page_views(PYTHON_PAGE_RECORD)
# The routes whose error replies the page reads (page_words.js's PYTHON_READERS), and those every route answers alike (the
# token's, the internal error's: each reader reads them)
PYTHON_PAGE_ROUTES = {"POST /api/settings", "POST /api/refresh", "POST /api/guard/resume", "POST /api/guard/setup",
                      "POST /api/update/check", "POST /api/update/apply", "POST /api/update/skip", "GET /api/analytics",
                      "GET /api/export", "GET /api/supporters"}
PYTHON_PAGE_KINDS = {"setup-status", "setup", "export", "detail", "supporters", "themes", "report", "over"}


def python_page_html(record: dict[str, Any]) -> dict[str, dict[str, str]]:
    """case|look|page -> region -> its markup."""
    return {key: {name: record["strings"][ref] for name, ref in regions.items()} for key, regions in record["html"].items()}


def test_the_python_page_record_is_as_its_recorder_made_it() -> None:
    """#102's page record is never re-recorded or edited (its sha256), and it is whole: a case for each answer of the Python
    record that some part of the page reads (every setup status and result, every error reply of a route the page asks and
    each one every route answers alike but the host check, every export answer, status detail and supporters failure, the
    themes, the report ids, the over labels), none for the rest (the uninstaller's, the save dialog's labels, routes no page
    asks); each in every look, with the regions it keeps, their markup beside them. It holds what #102's check asked for
    (finding 3): every statistics failure the server answers (501, 503 twice, 500, 401), on screen and once a report went
    stale, and every update refusal, as the page draws them. Python's words are in it as the page shows them in English: the
    report ids' names, the taglines, the over labels."""
    import python_words

    data = (FIXTURES_DIR / "page_words_english_python.json").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == PYTHON_PAGE_RECORD_SHA, "page_words_english_python.json is not the file its recorder made"
    record = PYTHON_PAGE_RECORD
    assert record["looks"] == PAGE_LOOKS and record["_about"][0].startswith("The page's views of Python's own English before #102")
    assert len(record["strings"]) == len(set(record["strings"]))
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in PAGE_LOOKS for page in c["pages"]]
    assert list(PYTHON_PAGE_THEN) == keys and list(record["html"]) == keys
    assert all(list(record["html"][key]) == list(PYTHON_PAGE_THEN[key]) and PYTHON_PAGE_THEN[key] for key in keys)
    python = json.loads(python_words.RECORD.read_text(encoding="utf-8"))["cases"]
    read = [c["name"] for c in python if c["kind"] in PYTHON_PAGE_KINDS or (c["kind"] == "http" and (
        c["route"] in PYTHON_PAGE_ROUTES or (c["route"] == "*" and c["status"] in (401, 500))))]
    assert list(dict.fromkeys(c["from"] for c in record["cases"])) == read
    assert all(c["name"] == c["from"] or c["name"].startswith(c["from"] + "@") for c in record["cases"])
    names = {c["name"] for c in record["cases"]}
    for failure in ("http-stats-unavailable", "http-stats-busy", "http-stats-closed", "http-internal@analytics", "http-token@analytics"):
        assert {failure, failure + ("-stale" if "@" in failure else "@stale")} <= names, failure
    for op in ("check", "apply", "skip"):
        assert {f"http-update-{op}-unavailable", f"http-update-{op}-failed", f"http-internal@update-{op}", f"http-token@update-{op}"} <= names
    shown = {key: "\n".join(r["text"] for r in view.values()).casefold() for key, view in PYTHON_PAGE_THEN.items()}
    for key, words in (("report-folders|gates-dark|cost", "(unknown)"), ("report-folders|gates-dark|cost", "(temp)"),
                       ("report-folders@folded|gates-dark|cost", "Other"), ("report-launch-folders@folded|gates-dark|cost", "Other"),
                       ("report-effort|gates-dark|efficiency", "default"), ("report-comparisons|gates-dark|history", "War and Peace"),
                       ("report-comparisons@1|gates-dark|history", "Encyclopaedia Britannica"), ("guard-over|nostromo|settings", "Fable weekly"),
                       ("themes|gates-dark|settings", "Amber P3 phosphor on CRT black"),
                       ("detail-offline-next|gates-dark|overview", "Usage API unreachable (timed out); next try at 16:17:00"),
                       ("install-fresh|gates-dark|settings", "Registered the claude-usage MCP tool."),
                       ("export-refused|gates-dark|history", "the monitor answered 401"),
                       ("supporters-timeout|gates-dark|about", "Reason: URLError: <urlopen error timed out>")):
        assert words.casefold() in shown[key], (key, words)


@pytest.fixture(scope="module")
def python_page_words(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """What tests/page_words.js --python reads off the page now, given tests/python_words.py's answers now (one Python run and
    one node run for the module, the record's TZ)."""
    import python_words

    answers = tmp_path_factory.mktemp("python-words") / "answers.json"
    answers.write_text(json.dumps(python_words.answers_file(), ensure_ascii=False), encoding="utf-8")
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--python", str(answers)], capture_output=True, text=True,
                         timeout=600, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


# The one change of English on screen #102 makes, the owner's (2026-12-03): About's supporters list, when the monitor could not
# have it, says why in the page's words, by the code Python sends, no longer with Python's exception text. Each failure the
# record holds: its reason as the record has it, and as the page words it now. Nothing else of any view may differ.
APPROVED_SUPPORTERS = {
    "supporters-timeout": ("URLError: <urlopen error timed out>", "the list did not answer in time"),
    "supporters-shape": ("ValueError: supporters.json has an unexpected shape", "the list's answer could not be read"),
    "supporters-too-large": ("ValueError: supporters.json is larger than 512 KB", "the list is larger than 512 KB"),
}
APPROVED_REGION = "card:about-supporters"
# The same change for each code Python sends (#102 review): the record holds the first three; the others' old English was
# Python's exception text as it came (measured at ff2fa46: "URLError: <urlopen error [Errno 10061] refused>", "HTTPError:
# HTTP Error 503: Service Unavailable", "RuntimeError: a bug"), and each now reads as below ({status} as Python sent it).
APPROVED_SUPPORTERS_CODES = {
    "timed_out": "the list did not answer in time",
    "not_understood": "the list's answer could not be read",
    "too_large": "the list is larger than 512 KB",
    "unreachable": "the list could not be reached",
    "http": "the list's server answered HTTP {status}",
    "failed": "an unexpected error",
}


def page_esc(text: str) -> str:
    """app.js's esc(): & < > " and ' as entities."""
    return "".join({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}.get(c, c) for c in text)


def text_node(text: str) -> str:
    """Text as innerHTML gives a text node back: & < > as entities, quotes as they are."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def approved(key: str, name: str, then: str, markup: bool) -> str:
    """A region of the record as the owner's change makes it: the supporters failure's reason, old for new (as a text node in markup),
    found once in each of the five looks' views of those cases; every other region as recorded."""
    case = key.split("|")[0]
    if case not in APPROVED_SUPPORTERS or name != APPROVED_REGION:
        return then
    old, new = APPROVED_SUPPORTERS[case]
    old, new = ("Reason: " + text_node(old), "Reason: " + text_node(new)) if markup else ("Reason: " + old, "Reason: " + new)
    assert then.count(old) == 1, (key, then)
    return then.replace(old, new)


def digestless(key: str, markup: str) -> str:
    """A report case's markup with its charts' data digests (data-d) left out; any other case's as it is."""
    return re.sub(r' data-d="[^"]*"', ' data-d=""', markup) if key.startswith("report-") else markup


def test_the_approved_change_is_to_the_supporters_failures_alone() -> None:
    """The owner's one change (APPROVED_SUPPORTERS) names each supporters failure the record holds, in every look, and its new
    words are the catalog's for Python's code of it (about.supporters.failure.*); APPROVED_SUPPORTERS_CODES names the words of
    each of the six codes Python sends, the record's three and the three it does not hold."""
    import python_words

    cases = [c["name"] for c in PYTHON_PAGE_RECORD["cases"] if c["name"].startswith("supporters-")]
    assert cases == list(APPROVED_SUPPORTERS)
    keys = [key for key in PYTHON_PAGE_THEN if key.split("|")[0] in APPROVED_SUPPORTERS]
    assert len(keys) == 3 * len(PAGE_LOOKS) and all(APPROVED_REGION in PYTHON_PAGE_THEN[key] for key in keys)
    said = {c["name"]: c["english"][0][1] for c in json.loads(python_words.RECORD.read_text(encoding="utf-8"))["cases"]
            if c["kind"] == "supporters"}
    codes = {"supporters-timeout": "timed_out", "supporters-shape": "not_understood", "supporters-too-large": "too_large"}
    for case, (old, new) in APPROVED_SUPPORTERS.items():
        assert said[case] == old, case
        assert ENGLISH_CATALOG["about.supporters.failure." + codes[case]] == new == APPROVED_SUPPORTERS_CODES[codes[case]], case
    # every code Python sends is in the approved change, its words en.json's
    assert set(APPROVED_SUPPORTERS_CODES) == test_python_codes.SUPPORTERS_CODES
    assert {code: ENGLISH_CATALOG["about.supporters.failure." + code] for code in APPROVED_SUPPORTERS_CODES} == APPROVED_SUPPORTERS_CODES


# The owner's change of #101 (Q1, 2026-12-04) in this record: Gates shows Settings' status line as written, Python's own text with
# its capitals, no longer lower-cased by gates.js (M3): seven cases, both Gates looks, letter case only, old for new.
PYTHON_APPROVED_101 = {case: (old, new) for case, (old, new) in GATES_STATUS_APPROVED["python"].items()}
# And in its markup (M4), attributes nobody reads that hold what Gates shows: the facts' figures of three Limits cards (data-final,
# the roll's last frame) in the eleven statistics failures' cases, and the sidebar's colour buttons (data-sig, the markup's
# signature) in the theme list's case, each in both Gates looks; letter case only, old for new.
PYTHON_FINAL_CASES_101 = ("http-internal@analytics", "http-query-bad", "http-query-days", "http-query-repeated", "http-query-unknown",
                          "http-query-window", "http-stats-busy", "http-stats-closed", "http-stats-unavailable", "http-token@analytics",
                          "http-unknown-report")
PYTHON_FINAL_101 = {
    "card:limit-session": (("3 H 27 M", "3 h 27 m"), ("OCT 21 2:39 PM", "Oct 21 2:39 PM"), ("OCT 21 7:39 PM", "Oct 21 7:39 PM")),
    "card:limit-weekly": (("2 D 23 H", "2 d 23 h"), ("OCT 17 3:12 PM", "Oct 17 3:12 PM"), ("OCT 24 3:12 PM", "Oct 24 3:12 PM")),
    "card:limit-scoped-0": (("2 D 23 H", "2 d 23 h"), ("OCT 17 3:12 PM", "Oct 17 3:12 PM"), ("OCT 24 3:12 PM", "Oct 24 3:12 PM")),
}
PYTHON_SIG_CASE_101, PYTHON_SIG_REGION_101 = "themes", "chrome:nav"
SIDEBAR_SHORT_101 = (("SYS", "Sys"), ("BLU", "Blu"), ("TEA", "Tea"), ("PUR", "Pur"), ("ROS", "Ros"), ("ORG", "Org"), ("GRN", "Grn"))


def approved_markup_101(key: str, name: str, markup: str) -> str:
    """A region's markup of #102's Python record as the owner's change of #101 makes it (M3, M4); every other region as recorded."""
    case, look, _ = key.split("|")
    if not look.startswith("gates"):
        return markup
    if case in PYTHON_APPROVED_101 and name == STATUS_REGION:
        old, new = PYTHON_APPROVED_101[case]
        assert markup.count(text_node(old)) == 1, (key, markup)
        return markup.replace(text_node(old), text_node(new))
    if case in PYTHON_FINAL_CASES_101 and name in PYTHON_FINAL_101:
        for old, new in PYTHON_FINAL_101[name]:
            assert f'data-final="{old}"' in markup, (key, name, old)
            markup = markup.replace(f'data-final="{old}"', f'data-final="{new}"')
        return markup
    if case == PYTHON_SIG_CASE_101 and name == PYTHON_SIG_REGION_101:
        sigs = [sig for sig in re.findall(r' data-sig="[^"]*"', markup) if "&gt;SYS&lt;" in sig]     # the colour buttons' signature
        assert len(sigs) == 1, (key, markup[:200])
        value = sigs[0]
        for old, new in SIDEBAR_SHORT_101:
            assert value.count(f"&gt;{old}&lt;") == 1, (key, old)
            value = value.replace(f"&gt;{old}&lt;", f"&gt;{new}&lt;")
        return markup.replace(sigs[0], value)
    return markup


# The owner's change of #82 (correct-others-4, Chris 2026-12-23): the sidebar's colour switch is a group its word names
# (index.html: #variants role="group" aria-labelledby="phos-label"). In the markup of #102's Python record that is the sidebar of
# the theme list's case in every look, 5 regions: the two attributes after the switch's id, nothing else. Derived here, as
# approved_markup_101 derives #101's: the record itself is never re-recorded. The main record keeps the attributes people read
# alone (page_words.js' TEXT_ATTRS), so it does not move.
SWITCH_GROUP_82 = ('<div class="nm-sw" id="variants" ', '<div class="nm-sw" id="variants" role="group" aria-labelledby="phos-label" ')


def approved_markup_82(key: str, name: str, markup: str) -> str:
    """A region's markup of #102's Python record as the owner's change of #82 makes it (SWITCH_GROUP_82); every other as recorded."""
    if name != "chrome:nav" or 'id="variants"' not in markup:
        return markup
    old, new = SWITCH_GROUP_82
    assert markup.count(old) == 1, (key, markup[:200])
    return markup.replace(old, new)


def test_the_sidebars_colour_switch_is_a_group_its_word_names() -> None:
    """#82 (correct-others-4): the sidebar's colour buttons stand in a group that the switch's word names, so a screen reader says
    which switch they are; the shell's markup holds it (#variants, role group, labelled by #phos-label), and Settings' colours,
    which stand in its named Theme section, keep their markup as it was."""
    shell = (WEBUI / "index.html").read_text(encoding="utf-8")
    assert '<div class="nm-sw" id="variants" role="group" aria-labelledby="phos-label"></div>' in shell
    assert shell.count('id="phos-label"') == 1 and shell.count('aria-labelledby="phos-label"') == 1
    assert '<div class="nm-variants" id="set-accents"></div>' in APP_CODE


def test_the_owners_switch_group_change_names_its_python_regions_exactly() -> None:
    """#82's derived change to #102's Python record (approved_markup_82) moves the sidebar's markup of the theme list's case in
    every look, 5 regions, by the two attributes alone; no other region of any case holds the switch."""
    then = python_page_html(PYTHON_PAGE_RECORD)
    moved = []
    for key, regions in then.items():
        for name, markup in regions.items():
            new = approved_markup_82(key, name, markup)
            if new != markup:
                moved.append(key + " " + name)
                assert new.replace(' role="group" aria-labelledby="phos-label"', "", 1) == markup, key
    assert sorted(moved) == sorted(f"themes|{look['name']}|settings chrome:nav" for look in PAGE_LOOKS)


def test_the_owners_status_line_change_names_its_python_regions_exactly() -> None:
    """#101's moved pins M3 and M4 in #102's Python record: the text that moves is the status line of PYTHON_APPROVED_101's seven
    cases in both Gates looks (14 regions); the markup that moves is those, the three Limits cards' figures in eleven cases (66)
    and the sidebar's signature in one (2), 82 in all; each a change of letter case alone."""
    moved = sorted(key + " " + name for key, regions in PYTHON_PAGE_THEN.items() for name, region in regions.items()
                   if approved_101(key, name, region, PYTHON_APPROVED_101) != region)
    gates = ("gates-dark", "gates-light")
    assert moved == sorted(f"{case}|{look}|settings {STATUS_REGION}" for case in PYTHON_APPROVED_101 for look in gates)
    then = python_page_html(PYTHON_PAGE_RECORD)
    changed = {}
    for key, regions in then.items():
        for name, markup in regions.items():
            new = approved_markup_101(key, name, markup)
            if new != markup:
                assert recased_alike(markup, new), (key, name)
                changed[key.split("|")[0] + " " + name] = changed.get(key.split("|")[0] + " " + name, 0) + 1
    assert len(changed) == 7 + 3 * 11 + 1 and set(changed.values()) == {2} and sum(changed.values()) == 82
    assert {name.split(" ")[1] for name in changed} == {STATUS_REGION, PYTHON_SIG_REGION_101, *PYTHON_FINAL_101}


@ui_only
def test_the_page_shows_pythons_words_as_recorded(python_page_words: dict[str, Any]) -> None:
    """#102: Python's words, as the code answers now, read on the page as the record has them, byte for byte, in every look and
    every case: each region's text as drawn (the look's CSS capitals, gates after gates.js) and every attribute people read,
    but for the owner's one change (APPROVED_SUPPORTERS: the supporters list's failure, now worded by its code), and #101's
    (PYTHON_APPROVED_101: Gates shows the status line as written). The page met no error on the way."""
    assert python_page_words["problems"] == []
    now = page_views(python_page_words)
    assert list(now) == list(PYTHON_PAGE_THEN)
    for key, regions in now.items():
        if key.startswith("themes|") and added_themes.PICKER in regions:
            regions[added_themes.PICKER] = without_added_themes(added_themes.PICKER, regions[added_themes.PICKER])
    expected = {key: {name: approved_101(key, name, dict(region, text=approved(key, name, region["text"], False)), PYTHON_APPROVED_101)
                      for name, region in regions.items()} for key, regions in PYTHON_PAGE_THEN.items()}
    differences = [f"{key} {name}:\n  then {json.dumps(then.get(name), ensure_ascii=False)[:600]}\n"
                   f"  now  {json.dumps(now[key].get(name), ensure_ascii=False)[:600]}"
                   for key, then in expected.items() for name in sorted(set(then) | set(now[key])) if then.get(name) != now[key].get(name)]
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])


@ui_only
def test_pythons_words_keep_todays_english_markup(python_page_words: dict[str, Any]) -> None:
    """#102 (critic 9): in English the readers of Python's words draw today's markup, byte for byte, in every look and case:
    the same elements, classes, lang and translate marks (a command or a path in its span as today, no span where there was
    none), not only the same text; but for the owner's one change (APPROVED_SUPPORTERS), whose words change and nothing else,
    and #101's in Gates' looks (approved_markup_101: the status line's text, two attributes nobody reads, letter case only), and
    #82's (approved_markup_82: the sidebar's colour switch a group its word names)."""
    then, now = python_page_html(PYTHON_PAGE_RECORD), python_page_html(python_page_words)
    assert list(now) == list(then)
    for key, regions in now.items():               # an added theme's card in the picker, and the card in the list's signature
        for theme in added_themes.ADDED if key.startswith("themes|") and added_themes.PICKER in regions else ():
            for start, end in (('<button type="button" class="nm-theme" data-theme-id="{}"', "</button>"),
                               ("&lt;button type=&quot;button&quot; class=&quot;nm-theme&quot; data-theme-id=&quot;{}&quot;", "&lt;/button&gt;")):
                card = re.findall(re.escape(start.format(theme.id)) + ".*?" + re.escape(end), regions[added_themes.PICKER], re.S)
                regions[added_themes.PICKER] = added_themes.cut_once(regions[added_themes.PICKER], card)
    then = {key: {name: approved_markup_82(key, name, approved_markup_101(key, name, approved(key, name, markup, True)))
                  for name, markup in regions.items()} for key, regions in then.items()}
    # A chart's host holds a digest of the report it drew (data-d, which the page compares to redraw only what changed): the
    # reports' id rows lost their English names (#102, b3), so a breakdown's digest is another; nothing people read.
    then, now = ({key: {name: digestless(key, markup) for name, markup in regions.items()} for key, regions in side.items()}
                 for side in (then, now))
    differences = [f"{key} {name}:\n  then {then[key].get(name, '')[:600]}\n  now  {now[key].get(name, '')[:600]}"
                   for key in then for name in sorted(set(then[key]) | set(now[key])) if then[key].get(name) != now[key].get(name)]
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:12])


# ── Python's words outside English (#102, b2) ────────────────────────────────────────────────────────────────────────

PYTHON_CHECKS_JS = Path(__file__).resolve().parent / "python_words_checks.js"
import test_python_codes  # noqa: E402  (the codes Python sends that the page words, and their keys)


@pytest.fixture(scope="module")
def python_words_checks(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """What tests/python_words_checks.js makes of tests/python_words.py's answers now on an English page, on a French page whose
    catalog is en.json's own values and in the pseudo-locale (one Python run and one node run for the module)."""
    import python_words

    folder = tmp_path_factory.mktemp("python-words-checks")
    answers, pseudo = folder / "answers.json", folder / "pseudo.json"
    answers.write_text(json.dumps(python_words.answers_file(), ensure_ascii=False), encoding="utf-8")
    pseudo.write_text(json.dumps(i18n.load_catalog(i18n.PSEUDO).own(), ensure_ascii=False), encoding="utf-8")
    run = subprocess.run([node_binary(), str(PYTHON_CHECKS_JS), str(WEBUI), str(answers), str(pseudo)], capture_output=True,
                         text=True, timeout=300, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"},
                         creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


def text_of_html(markup: str) -> str:
    """What a reader sees of some markup: its text, the tags gone and the entities read."""
    return unescape(re.sub(r"<[^>]*>", "", markup))


SETUP_CODES = {key[len("setup."):] for key in ENGLISH_CATALOG if key.startswith("setup.")}
ENGLISH_VALUES = ("said", "starts", "value")          # PY_MARKS' English written by Claude Code or Python: lang="en"


def line_values(values: Any) -> list[tuple[str, Any]]:
    """A line's values and those of the lines inside it, as (placeholder, value) pairs."""
    out: list[tuple[str, Any]] = []
    for name, value in (values or {}).items():
        out.append((name, value))
        if isinstance(value, dict) and "code" in value:
            out += line_values(value.get("values"))
    return out


def marked_as_written(line: dict[str, Any]) -> str:
    """A worded line's markup with its English values' spans taken out, each checked to be exactly PY_MARKS' (#102 review):
    Claude Code's or Python's English (said, starts, value) in a span marked lang="en" and translate="no", the operating
    system's words (a reason that came as a string) translate="no" with no language of its own."""
    rest = line["html"]
    for name, value in line_values(line.get("values")):
        if isinstance(value, str) and name in ENGLISH_VALUES:
            span = f'<span lang="en" translate="no">{page_esc(value)}</span>'
            assert span in rest, (name, line)
            rest = rest.replace(span, "")
        elif isinstance(value, str) and name == "reason":
            assert f'<span translate="no">{page_esc(value)}</span>' in rest, (name, line)
    return rest


def worded_card(card: dict[str, Any]) -> bool:
    """A guard card with a line the page words from its code (a card whose lines all came as strings stays one English run)."""
    return any(line["code"] in SETUP_CODES for line in card["lines"])


def card_shows_its_lines(card: dict[str, Any]) -> None:
    """Outside English a worded guard card holds each coded line as noteLine draws it, and no coded line as English data."""
    for line in card["lines"]:
        if line["code"] in SETUP_CODES:
            assert line["html"] in card["html"], (card["case"], line)
            assert f'<span lang="en">{page_esc(line["text"])}' not in card["html"], (card["case"], line)


@ui_only
def test_the_page_words_pythons_codes_as_python_says_them(python_words_checks: dict[str, Any]) -> None:
    """G3: on a page whose language's catalog holds en.json's own words, every line Python sent with a code the page knows reads,
    worded from its code, as Python's English, word for word: each setup line (and each one inside it), each error reply the page
    words, each export error, each status detail (a next try's clock as the language writes it), each over label and each
    tagline. So the keys the page reads are the ones Python's words are in. Each value is marked as PY_MARKS says (the review),
    and the guard card shows each coded line as noteLine draws it, never as English data."""
    fr = python_words_checks["fr"]
    worded = [line for line in fr["setup"] if line.get("code")]
    assert len(worded) >= 150
    for line in worded:
        assert 'lang="en"' not in marked_as_written(line).replace('class="nm-path" lang="en"', ""), line
        assert text_of_html(line["html"]) == line["text"], line
    marks = {name for line in worded for name, value in line_values(line["values"]) if isinstance(value, str)}
    assert {"said", "starts", "reason", "button"} <= marks, marks
    assert all("press " + ENGLISH_CATALOG["settings.guard.setup.install"] + " again" in line["html"]
               for line in worded if line["code"] == "mcp_exists_unknown")
    # the guard card: each Install's or Remove's result and each status's setup block, each coded line as noteLine draws it
    cards = [card for card in fr["cards"] if worded_card(card)]
    assert len(cards) >= 40 and {card["kind"] for card in cards} == {"result", "status"}
    for card in cards:
        card_shows_its_lines(card)
    http = [reply for reply in fr["http"] if reply["worded"] is not None]
    assert len(http) == 20 and {reply["code"] for reply in http} == set(test_python_codes.WORDED_ERRORS)
    for reply in http:
        assert text_of_html(reply["worded"]) == reply["text"] == text_of_html(reply["html"]), reply
        assert 'lang="en"' not in marked_as_written(dict(reply, html=reply["worded"])).replace('class="nm-path" lang="en"', ""), reply
    assert any(name == "value" for reply in http for name, _ in line_values(reply["values"]))
    exports = [e for e in fr["export"] if e["html"] is not None]
    assert {e["code"] for e in exports} == set(test_python_codes.WORDED_EXPORT)
    for e in exports:
        assert text_of_html(e["html"]) == e["text"], e
    details = [d for d in fr["detail"] if d["code"] not in ("updated", "no_sign_in")]
    assert len(details) == 14 and all(d["html"] is not None for d in details)
    assert {d["code"] for d in details if d["next"]} == {"rate_limited", "offline"}
    for d in details:
        said = d["text"]
        if d["next"]:              # a next try at the clock the page's language writes (the harness's, from Python's HH:MM:SS)
            assert d["clock"] != d["nextTry"] and said.count(d["nextTry"]) == 1, d
            said = said.replace(d["nextTry"], d["clock"])
        assert text_of_html(d["html"]) == said, d
    over = fr["over"][0]
    assert over["withModel"][2] == {"text": over["items"][2]["label"], "lang": "fr"}        # Python's "Fable weekly", from its model
    assert [theme["id"] for theme in fr["themes"]] == [*added_themes.SHIPPED, "made-up", "gates-other"]
    for theme in fr["themes"][:-2]:
        assert text_of_html(theme["html"]) == theme["text"] and theme["lang"] == "fr", theme


@ui_only
def test_pythons_words_are_pseudo_in_the_pseudo_locale(python_words_checks: dict[str, Any]) -> None:
    """G4: in the pseudo-locale every line Python sent with a code is the catalog's (bracketed, accented), English left only in
    the values that are data or names (a command, a path, Claude Code's output, marked so), in the guard card too; the
    Install button a line names is the page's word for it; a line that came as a string stays Python's English, marked
    lang="en", as before, and so does a guard card whose lines all came so (one run). A next try's words are the catalog's."""
    pseudo = python_words_checks["pseudo"]

    def bare(markup: str) -> str:
        """The markup without the values a line holds as data or names (a command's span, data, a name)."""
        return re.sub(r'<span[^>]*translate="no"[^>]*>[^<]*</span>', "", markup)

    coded = [line for line in pseudo["setup"] if line.get("code")]
    assert coded and all(text_of_html(line["html"]).startswith("[") for line in coded)
    assert all('<span lang="en">' not in bare(line["html"]) for line in coded)
    assert all(not re.search(r"\b(the|was|is|not|of)\b", text_of_html(bare(line["html"]))) for line in coded), [
        line for line in coded if re.search(r"\b(the|was|is|not|of)\b", text_of_html(bare(line["html"])))][:3]
    install = i18n.pseudo_text(ENGLISH_CATALOG["settings.guard.setup.install"])
    pressed = [text_of_html(line["html"]) for line in coded if line["code"] == "mcp_exists_unknown"]
    assert pressed and all(install in text and "Install" not in text for text in pressed), pressed
    plain = [line for line in pseudo["setup"] if not line.get("code")]
    assert plain and all(line["html"] == f'<span lang="en">{page_esc(line["text"])}</span>' for line in plain), plain
    cards = [card for card in pseudo["cards"] if worded_card(card)]
    assert len(cards) >= 40
    for card in cards:
        card_shows_its_lines(card)
    english = {card["case"]: card for card in pseudo["cards"] if not worded_card(card)}
    assert english["hand-made-result"]["html"] == ('<div class="nm-callout" role="status"><b>' + i18n.pseudo_text(
        ENGLISH_CATALOG["settings.guard.setup.result.installed"]) + '</b> <span lang="en">Added the SessionStart hook. Registered the '
        'claude-usage MCP tool.</span></div><div class="nm-callout is-warn" role="note"><span lang="en">The MCP tool was not '
        'registered.</span></div>')
    assert ('<span lang="en">One-click setup works in the installed app. This copy runs from source.</span>'
            in english["hand-made-status"]["html"])
    for key, code in (("status.detail.offline_next", "offline"), ("status.detail.rate_limited_next", "rate_limited")):
        lead = re.split(r"\}|\[", i18n.pseudo_text(ENGLISH_CATALOG[key]).split("{clock}")[0])[-1]     # "; ñéxt trý át "
        assert lead.strip() and all(lead in text_of_html(d["html"]) for d in pseudo["detail"] if d["code"] == code and d["next"]), key
    for kind in ("http", "export", "detail", "supporters"):
        found = [item for item in pseudo[kind] if (item.get("worded") if kind == "http" else item["html"]) is not None]
        assert found, kind
        for item in found:
            shown = item["worded"] if kind == "http" else item["html"]
            assert text_of_html(shown).lstrip().startswith("[") and '<span lang="en">' not in bare(shown), (kind, item)
    assert all(text_of_html(theme["html"]).startswith("[") for theme in pseudo["themes"][:-2])


@ui_only
def test_the_detail_is_worded_only_with_its_own_status(python_words_checks: dict[str, Any]) -> None:
    """G5: a status detail is worded only when it is the detail of the state's status (#90's pairs); a detail of another status,
    a state without one, the live status's "Updated" and a reason the page does not know read as the monitor's English (none
    worded). A next try's clock is the page language's (FMT.clock), never Python's 16:17:00. English is never worded."""
    fr, en = python_words_checks["fr"]["codes"]["detail"], python_words_checks["en"]["codes"]["detail"]
    assert fr["foreign"] is None and fr["none"] is None and fr["updated"] is None and fr["unknownReason"] is None
    assert text_of_html(fr["own"]) == ENGLISH_CATALOG["status.detail.expired"].replace("{product}", "Claude Code")
    assert fr["fmtClock"] != "16:17:00" and text_of_html(fr["clock"]) == f"Usage API rate limited; next try at {fr['fmtClock']}"
    assert all(value is None for name, value in en.items() if name != "fmtClock")
    for d in python_words_checks["en"]["detail"]:
        assert d["html"] is None, d
        if d["code"] not in ("updated", "no_sign_in"):              # the live status shows no line; no sign-in shows the help's own
            assert d["text"] in text_of_html(d["banner"]), d


@ui_only
def test_each_reader_takes_the_code_first_and_todays_rule_without_one(python_words_checks: dict[str, Any]) -> None:
    """G6: statReason and updateRefusal read an answer's code first, in every language, its status still the code's; failReason
    and the export's reason word a known code with its values outside English; without a code (or with one they do not know, or
    without the values its words need) each reads as before #102: statReason by its text, updateRefusal by its status, the rest
    as Python's English."""
    for language in ("en", "fr"):
        codes = python_words_checks[language]["codes"]
        assert codes["stat"] == {"busy": "busy", "busyOtherText": "busy", "busyNoCode": "busy", "wrongStatus": "sent", "closed": "closed",
                                 "noCodeOther": "sent"}, language
        update = {name: line["text"] for name, line in codes["update"].items()}
        assert update == {"failed": ENGLISH_CATALOG["settings.update.failed.check.error"],
                          "internal": ENGLISH_CATALOG["settings.update.failed.check.internal"],
                          "internalNoCode": ENGLISH_CATALOG["settings.update.failed.check.internal"],
                          "failedNoCode": ENGLISH_CATALOG["settings.update.failed.check.error"],
                          "unavailable": ENGLISH_CATALOG["settings.update.failed.check.unavailable"],
                          "token": ENGLISH_CATALOG["settings.update.failed.check.token"],
                          "teapot": ENGLISH_CATALOG["settings.update.failed.check.http"].replace("{status}", "418"),
                          "internalOtherText": ENGLISH_CATALOG["settings.update.failed.check.internal"],
                          "unavailableAt500": ENGLISH_CATALOG["settings.update.failed.check.unavailable"]}, language
    fr, en = python_words_checks["fr"]["codes"], python_words_checks["en"]["codes"]
    assert fr["fail"]["coded"] == 'invalid value for <span class="nm-path" lang="en" translate="no">billing_day</span>'
    for name in ("noCode", "unknownCode", "noValues"):
        assert fr["fail"][name].startswith('<span lang="en">invalid value for '), name
    assert en["fail"] == {"coded": "invalid value for billing_day", "noCode": "invalid value for billing_day",
                          "unknownCode": "invalid value for billing_day", "noValues": "invalid value for setting &#39;x&#39;: int 1",
                          "empty": ENGLISH_CATALOG["settings.status.reason_http"].replace("{status}", "500")}
    assert text_of_html(fr["export"]["coded"]) == "the monitor answered 503" and fr["export"]["noCode"] is None
    assert fr["export"]["noValues"] is None and all(value is None for value in en["export"].values())
    for reply in python_words_checks["fr"]["http"]:
        if reply["code"] in ("statistics_unavailable", "statistics_busy", "statistics_closed", "internal", "token"):
            assert reply["stat"] == test_python_codes.WORDED_ERRORS[reply["code"]].split(".")[-1], reply


@ui_only
def test_claude_code_names_in_pythons_words_are_names(python_words_checks: dict[str, Any]) -> None:
    """G7 (the owner, 2026-11-21 and 2026-12-03: the Turkish rule): outside English a name from Claude Code in #102's sentences
    (the product, a hook event) is marked not to translate and carries no language of its own, so the theme's capitals follow
    the page's (HAİKU on a Turkish page), in the setup lines, the status line and the sign-in help. In English it is plain
    text, in no span."""
    fr = python_words_checks["fr"]
    lines = "\n".join(line["html"] for line in fr["setup"] if line.get("code"))
    assert '<span translate="no">Claude Code</span>' in lines and '<span translate="no">SessionStart</span>' in lines
    assert not re.search(r'<span[^>]*lang="en"[^>]*>(Claude Code|SessionStart|UserPromptSubmit|Stop)</span>', lines)
    banners = [d["banner"] for d in fr["detail"] if d["code"] in ("expired", "refused")]
    assert banners and all('<span translate="no">Claude Code</span>' in banner for banner in banners)
    assert '<span translate="no">Claude Code</span>' in fr["codes"]["help"] and 'lang="en" translate="no">Claude Code' not in fr["codes"]["help"]
    english = python_words_checks["en"]
    assert all("<span" not in line["html"].replace('<span lang="en">', "") or "nm-path" in line["html"] for line in english["setup"])
    assert "Claude Code</span>" not in "\n".join([line["html"] for line in english["setup"]] +
                                                 [card["html"] for card in english["cards"] if card["kind"] == "result"])


@ui_only
def test_the_guard_card_keeps_todays_english(python_words_checks: dict[str, Any]) -> None:
    """#102 review: on an English page the guard card shows Python's English as before: an Install's or a Remove's changed and
    unchanged lines as one run joined by spaces, each warning and error as it came, and a status's reason and errors, all
    plain text (no span of their own)."""
    cards = python_words_checks["en"]["cards"]
    assert len(cards) >= 60
    for card in cards:
        said = [line for line in card["lines"] if line["field"] in ("changed", "unchanged")]
        if said:
            run = re.escape(page_esc(" ".join(line["text"] for line in said)))
            assert re.search(rf'(?:</b> |role="status">){run}(?:</div>|<br>)', card["html"]), card["case"]
        for line in card["lines"]:
            assert line["html"] == page_esc(line["text"]) and line["html"] in card["html"], (card["case"], line)


@ui_only
def test_codes_go_in_as_written(python_words_checks: dict[str, Any]) -> None:
    """G8 (#102's critic 17): an exit code, an HTTP status and a number Python sends as a code go into the words as written, never
    as a number of the page's language (fr-FR here would group -1073741819 and 4040)."""
    for language in ("fr", "pseudo"):
        written = python_words_checks[language]["codes"]["written"]
        assert "-1073741819" in written["exit"] and "403" in written["http"] and "401" in written["renew"], language
        assert "4040" in written["supporters"], language


@ui_only
def test_a_scoped_over_label_is_worded_off_english(python_words_checks: dict[str, Any]) -> None:
    """G9: outside English a scoped limit over its cap is named as its card names it (limitTag of the state's limit of that name),
    else by the model the guard sent (limit.name.scoped), else as the monitor said it (its English, marked); the session and the
    week by their names; in English the labels are today's."""
    fr, en = python_words_checks["fr"]["over"][0], python_words_checks["en"]["over"][0]
    scoped = {"text": ENGLISH_CATALOG["limit.name.scoped"].replace("{name}", "Fable"), "lang": "fr"}    # the French page's words
    assert fr["withCard"] == [{"text": ENGLISH_CATALOG["limit.name.session"], "lang": "fr"},
                              {"text": ENGLISH_CATALOG["limit.name.weekly"], "lang": "fr"}, scoped, {"text": "claude code weekly", "lang": "en"}]
    assert fr["withModel"][2] == scoped
    assert fr["withNeither"][2] == {"text": "Fable weekly", "lang": "en"} and fr["withNeither"][3] == {"text": "claude code weekly", "lang": "en"}
    assert [line["text"] for line in en["withCard"]] == [line["text"] for line in en["withNeither"]] == [
        ENGLISH_CATALOG["limit.name.session"], ENGLISH_CATALOG["limit.name.weekly"], "Fable weekly", "claude code weekly"]


@ui_only
def test_a_theme_without_a_stylesheet_is_shown_with_nostromos_and_asks_for_no_missing_file(checks: dict[str, Any]) -> None:
    """#75: a theme's file may land before its sheet. The page then keeps the theme's id and colours and loads Nostromo's
    sheet, once; a theme whose sheet does not load takes it too, and does not ask again."""
    found, fallback = checks["themeSheets"], "/static/themes/nostromo.css"
    assert found["without"] == {"asked": [fallback], "theme": "overseer", "vars": {"--accent": "#14ff17", "--screen-hi": "#2c5f2b"}}
    assert found["variant"] == {"asked": [], "theme": "overseer", "vars": {"--accent": "#83a3ee"}}
    assert found["own"] == {"asked": ["/static/themes/gates.css"], "theme": "gates", "vars": {"--accent": "#60cdff"}}
    assert found["failed"] == {"asked": [fallback], "again": None}
    assert found["scripts"] == []


@ui_only
def test_a_theme_sheet_that_failed_as_the_page_opened_gives_way_to_nostromos(checks: dict[str, Any]) -> None:
    """#82 (the review's correct-others-6): the server writes the theme's own link into the shell (#theme-css, its data-theme
    set), so loadThemeCss leaves it alone, and the page allows no inline onerror: a sheet that failed as the page opened left
    the page bare. Now init's first step (rescueThemeCss) gives the failed sheet's place to Nostromo's, as a theme chosen
    later gets it, and draws again once it has come. A browser runs app.js only once the sheets above it have loaded or failed,
    so the link then says how its load ended: no sheet, or as Chromium leaves a failed load (measured: an error answer gives a
    sheet with no rules, no answer one whose rules may not be read). A sheet that loaded, a page that cannot tell, Nostromo's
    own sheet and a page with no link are left alone."""
    rescue, own, nostromo = checks["themeSheets"]["rescue"], "/static/themes/overseer.css", "/static/themes/nostromo.css"
    assert rescue["none"] == rescue["empty"] == rescue["unreadable"] == [nostromo, "overseer", "function"]
    assert rescue["loaded"] == rescue["unknown"] == [own, "overseer", "undefined"]
    assert rescue["nostromo"] == [nostromo, "overseer", "undefined"] and rescue["noLink"] == "nothing thrown"
    assert function_body(APP_CODE, "init").split("\n")[1:3] == ["    installBaseStyle();", "    rescueThemeCss();"]


@ui_only
def test_the_tagline_comes_from_the_catalog_only_for_the_shipped_theme(python_words_checks: dict[str, Any]) -> None:
    """#102 (check finding 1): a tagline is the catalog's only when the monitor's is the shipped one (the catalog's English
    filled with the theme's variants' names); a theme the catalog does not know, or one whose tagline is another, shows the
    monitor's English as before. In English the shipped taglines are their files' text, names plain; elsewhere a variant's name
    inside one is a name (translate="no")."""
    for language in ("en", "fr"):
        themes = {theme["id"]: theme for theme in python_words_checks[language]["themes"]}
        assert themes["made-up"] == {"id": "made-up", "html": "A made-up look.", "lang": "en"}
        assert themes["gates-other"] == {"id": "gates-other", "html": "Fluent surfaces.", "lang": "en"}
    english = {theme["id"]: theme for theme in python_words_checks["en"]["themes"]}
    assert all(english[tid]["html"] == page_esc(english[tid]["text"]) for tid in added_themes.SHIPPED)
    french = {theme["id"]: theme for theme in python_words_checks["fr"]["themes"]}
    assert '<span translate="no">Edgerun</span>' in french["night_city"]["html"] and '<span translate="no">Blackwall</span>' in french["night_city"]["html"]


def test_the_pages_python_tables_are_the_codes_python_sends() -> None:
    """#102: the page's tables of Python's codes (one literal key a line) are the codes Python sends that the page words: every
    setup code (en.json's setup.*), the error replies' worded codes, the export's, the supporters list's failures, the status
    details', and the theme ids."""
    def table(name: str) -> list[str]:
        body = re.search(rf"var {name} = \{{(.*?)\n  \}};", APP_CODE, re.S).group(1)
        return re.findall(r"^    (\w+): function", body, re.M)

    assert table("SETUP_WORDS") == [key[len("setup."):] for key in ENGLISH_CATALOG if key.startswith("setup.")]
    assert all(f'return tHtml("setup.{code}"' in APP_CODE for code in table("SETUP_WORDS"))
    assert set(table("SERVER_REASONS")) == set(test_python_codes.WORDED_ERRORS)
    assert set(table("EXPORT_REASONS")) == set(test_python_codes.WORDED_EXPORT)
    assert set(table("SUPPORTERS_REASONS")) == test_python_codes.SUPPORTERS_CODES
    assert all(re.search(rf'^    {code}: function \(v?\) \{{ return tHtml\("about\.supporters\.failure\.{code}"', APP_CODE, re.M)
               for code in table("SUPPORTERS_REASONS"))
    assert set(table("DETAIL_WORDS")) == {"loading", "paused", "expired", "refused", "rate_limited", "offline"}
    assert set(table("TAGLINES")) == {path.stem for path in (WEBUI.parent / "themes").glob("*.json")}


def test_a_tagline_wraps_in_its_theme_card_outside_english() -> None:
    """#102: a theme's tagline is in the page's language, so outside English it wraps inside its theme card and a word longer than
    its line breaks (#98's rule: wrap first, never shrink), in every theme's sheet; and tests/browser/page_checks.js measures a theme
    card's words against that card, not only against the Theme card around it (the real-web-view tests run it)."""
    for theme_id in THEME_IDS:
        rules = dict(outside_english_rules(theme_id))
        assert "overflow-wrap: break-word" in rules.get(":root:not(:lang(en)) .nm-theme small", ""), theme_id
    checks_js = (Path(__file__).resolve().parent / "browser" / "page_checks.js").read_text(encoding="utf-8")
    assert "const theme = el.closest('.nm-theme');" in checks_js and "const box = theme || card || bar || nav || msg;" in checks_js


@ui_only
def test_variant_names_are_names_in_the_sidebar(checks: dict[str, Any]) -> None:
    """#102 (D2: names stay names): outside English a variant's name in the sidebar (nostromo's phosphors) and night_city's cut
    of one are marked translate="no", so they stay as written, and so is starbase's cut of a look's name (#69) and overseer's
    names in full (#82); gates' colour words are words, never marked. English's markup carries no mark (the page record holds
    it)."""
    french = checks["sidebarFrench"]
    for theme in ("nostromo", "nightCity", "starbase", "overseer"):
        buttons = Markup(french[theme]["html"]).find("button")
        assert buttons and all(b.get("translate") == "no" for b in buttons), theme
    assert all(b.get("translate") is None for b in Markup(french["gates"]["html"]).find("button"))
    for theme in ("nostromo", "nightCity", "gates", "starbase", "overseer"):
        assert "translate=" not in checks["sidebar"][theme]["html"], theme


@ui_only
def test_the_breakdown_words_its_own_rows(python_words_checks: dict[str, Any]) -> None:
    """#102 (G12): a breakdown's row the report names by an id (the folded rest, a folder unknown or temporary) is labelled with
    the page's word for it, in its tip too, and is a word, not a name (never marked translate="no"); every other row keeps its
    name, a name outside English. In English the words are the ones the report used to send, and a folder's tip ends with the
    id, as before; outside English the tip leaves the id out (it is English: #102's review), so none shows in the pseudo-locale.
    The word's row carries the language its word is in (its lang mark where that is not the page's)."""
    words = {"other": "cost.breakdown.other", "(unknown)": "cost.breakdown.unknown", "(temp)": "cost.breakdown.temp"}
    for language in ("en", "fr", "pseudo"):
        rows = python_words_checks[language]["reports"]
        assert {row["id"] for row in rows} >= set(words), language
        for row in rows:
            if row["id"] in words:
                word = ENGLISH_CATALOG[words[row["id"]]] if language != "pseudo" else i18n.pseudo_text(ENGLISH_CATALOG[words[row["id"]]])
                assert row["label"] == word and word in row["tip"] and row["name"] is False and row["lang"] == language, (language, row)
                if language == "en" and row["part"] == "by_folder":
                    assert row["tip"].endswith(". " + row["id"]), row
                elif language != "en":
                    assert not row["tip"].rstrip("]").rstrip("ıİğşéñ ").endswith(row["id"]), (language, row)
                    assert language != "pseudo" or row["id"] not in row["tip"], row
            else:
                assert row["label"] == row["given"] and row["name"] is (language != "en"), (language, row)


@ui_only
def test_a_word_the_catalog_lacks_is_marked_english_in_a_chart(python_words_checks: dict[str, Any]) -> None:
    """#102 review: a report id's word and effort's "default" are words of the page's; where the language's catalog lacks
    them the row is English's word marked lang="en" (charts.js writes it on the label, so English's capitals and voice
    apply), and where it has them the row is in the page's language. In English no mark is written."""
    bare = python_words_checks["bare"]
    words = [row for row in bare["rows"] if row["label"] in ("Other", "(unknown)", "(temp)", "default")]
    assert sorted({row["label"] for row in words}) == ["(temp)", "(unknown)", "Other", "default"]
    assert all(row["lang"] == "en" and row["name"] is False for row in words), words
    labels = re.findall(r'<text class="mon-t"([^>]*)>([^<]*)</text>', bare["chart"])
    assert all(' lang="en"' in attrs for attrs, label in labels if label in ("Other", "(unknown)", "(temp)", "default"))
    assert all("lang=" not in attrs for attrs, label in labels if label not in ("Other", "(unknown)", "(temp)", "default"))
    for language in ("en", "fr", "pseudo"):
        effort = {row["id"]: row for row in python_words_checks[language]["effort"]}
        assert effort["default"]["lang"] == language and effort["default"]["name"] is False, language
        assert all(row["lang"] is None for row in effort.values() if row["id"] != "default"), language


@ui_only
def test_every_supporters_failure_reads_its_own_words(python_words_checks: dict[str, Any]) -> None:
    """#102 review: each failure code Python sends for the supporters list (the record holds three) reads as its own key's
    words in every language (an HTTP status as written), English's and the French page's being en.json's; an answer without
    a code, with one the page does not know, or an HTTP failure without its status reads as the monitor's English (None)."""
    for language in ("en", "fr", "pseudo"):
        said = python_words_checks[language]["codes"]["supporters"]
        assert set(said) == test_python_codes.SUPPORTERS_CODES | {"noCode", "unknownCode", "httpNoStatus"}, language
        assert said["noCode"] is None and said["unknownCode"] is None and said["httpNoStatus"] is None, language
        for code in test_python_codes.SUPPORTERS_CODES:
            words = ENGLISH_CATALOG["about.supporters.failure." + code].replace("{status}", "503")
            if language == "pseudo":
                assert text_of_html(said[code]) == i18n.pseudo_text(ENGLISH_CATALOG["about.supporters.failure." + code]).replace(
                    "{status}", "503") and 'lang="en"' not in said[code], (code, said[code])
            else:
                assert text_of_html(said[code]) == words, (language, code, said[code])


@ui_only
def test_the_page_words_python_where_it_shows_it(python_words_checks: dict[str, Any]) -> None:
    """#102 review: the call sites, not only the helpers. Outside English the export line exportData writes for a save dialog's
    error the page words holds exportReason's words, never Python's text as a path; a shipped theme's tagline in its theme
    card is in the page's language (no lang="en"), while a theme the catalog does not know, or one whose tagline is another,
    keeps the monitor's English, marked so. In English the export line is Python's text, as before."""
    for language in ("fr", "pseudo"):
        page = python_words_checks[language]
        reasons = {e["case"]: e for e in page["export"]}
        lines = [line for line in page["exportLines"] if reasons[line["case"]]["html"] is not None]
        assert {line["code"] for line in lines} == set(test_python_codes.WORDED_EXPORT), language
        for line in lines:
            assert line["error"] and reasons[line["case"]]["html"] in line["line"], (language, line)
            assert f'translate="no">{page_esc(line["text"])}</span>' not in line["line"], (language, line)
        cards = {card["id"]: card["small"] for card in page["themeCards"]}
        assert set(cards) == {*added_themes.SHIPPED, "made-up", "gates-other"}, language
        assert all(cards[tid].startswith("<small>") for tid in added_themes.SHIPPED), (language, cards)
        assert cards["made-up"] == '<small lang="en">A made-up look.</small>', language
        assert cards["gates-other"] == '<small lang="en">Fluent surfaces.</small>', language
    for line in python_words_checks["en"]["exportLines"]:
        assert line["error"] and f'translate="no">{page_esc(line["text"])}</span>' in line["line"], line


# ── The theme words before #101: the CSS words as drawn, and Gates' chart tooltips ──────────────────────────────────────

# The words the looks' stylesheets draw with CSS content, as drawn, before #101 moved them into the catalog:
# tests/css_case.js --record-words on the code at 923f04d (tests/fixtures/css_words_english.json). And Gates' chart tooltips
# as gates.js re-cased them: tests/page_words.js --record-gates-tips on the same code (tests/fixtures/gates_tips_english.json).
# Never re-recorded: each is held to the sha256 it was made with (the recorder's LF form).
RECORDS_101 = {"css_words_english.json": "eee8931201f49c8ca1cc968c92391e91d2cf977e5c671ce526f23aab77780d3c",
               "gates_tips_english.json": "ca8d7499eb1ab4bb29c4b712b098456b56c288b6acb0ca391fbd08a1717eafb5"}
CSS_WORDS_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "css_words_english.json").read_text(encoding="utf-8"))
GATES_TIPS_RECORD: dict[str, Any] = json.loads((FIXTURES_DIR / "gates_tips_english.json").read_text(encoding="utf-8"))
CSS_CASE_JS = Path(__file__).resolve().parent / "css_case.js"
# The ten words (#101's plan, 1.2) in each look that draws them, in the record's order: (look, sheet, text, case)
CSS_WORDS_THEN = [("nostromo", "themes/nostromo.motion.css", "AWAITING DATA", "none")] + [
    (look, sheet, text, case) for look in ("night_city", "edgerun") for sheet, text, case in (
        ("themes/night_city.css", "NC//USAGE", "uppercase"), ("themes/night_city.css", "Usage", "uppercase"),
        ("themes/night_city.css", "// Monitor", "uppercase"), ("themes/night_city.css", "WARN", "none"),
        ("themes/night_city.css", "CRIT", "none"), ("themes/night_city.css", "ACTIVE", "uppercase"),
        ("themes/night_city.css", "ERR // ", "none"), ("themes/night_city.css", "UPDATE", "none"),
        ("themes/night_city.motion.css", "SYNCING", "none"))]
GATES_LOOKS = [look for look in PAGE_LOOKS if look["theme"] == "gates"]
CHART_PAGES = ["overview", "limits", "cost", "efficiency", "history"]


def css_strings(value: str) -> list[str]:
    """The strings of a CSS content value, decoded (an escape: a backslash and up to six hex digits with one optional space,
    or a backslash and the character), before any "/" (the alt text)."""
    out = []
    for m in re.finditer(r'/|"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'', value, flags=re.S):
        if m.group(0) == "/":
            break
        raw = m.group(1) if m.group(1) is not None else m.group(2)
        out.append(re.sub(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", lambda e: chr(int(e.group(1), 16)) if e.group(1) else e.group(2), raw))
    return out


def sheet_rules(css: str) -> list[tuple[list[str], str]]:
    """Each style rule of a sheet (those inside @media and the like too): its selectors, whitespace made single, and its body."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [([" ".join(s.split()) for s in re.split(r",(?![^()\[\]]*[)\]])", m.group(1)) if s.strip()], m.group(2))
            for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if not m.group(1).strip().startswith("@")]


def test_the_theme_word_records_are_as_their_recorders_made_them() -> None:
    """#101's records of the CSS words and of Gates' tooltips are never re-recorded or edited: each file is, byte for byte,
    what its recorder wrote on the code at 923f04d (in the recorder's LF form, whatever line ends the checkout gave it)."""
    for name, sha in RECORDS_101.items():
        data = (FIXTURES_DIR / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == sha, f"{name} is not the file its recorder made"


def test_the_css_words_record_is_whole() -> None:
    """The record holds the ten words of #101 in each look that draws them: night_city's nine in blackwall and edgerun,
    nostromo's one, gates' none. Each as drawn: its text in its pseudo-element's case (the host's: the brand, the nav's heading
    and the theme card's name are upper case in night_city). Every word a theme or motion sheet writes with content today is
    in it, and each rule it names is still a rule of its sheet."""
    record = CSS_WORDS_RECORD
    assert record["_about"][0].startswith("The words the looks' stylesheets drew with CSS content before #101")
    assert record["looks"] == PAGE_LOOKS
    words = record["words"]
    assert [(w["look"], w["sheet"], w["text"], w["case"]) for w in words] == CSS_WORDS_THEN
    for w in words:
        assert w["drawn"] == (w["text"].upper() if w["case"] == "uppercase" else w["text"]), w
        assert css_strings(w["content"]) == [w["text"]] and w["selector"] == w["host"] + w["pseudo"], w
        assert w["pseudo"] in ("::before", "::after"), w
        assert any(w["selector"] in selectors for selectors, _ in sheet_rules(read(w["sheet"]))), w
    found = {(sheet, text) for sheet in ["motion.css", *THEME_SHEETS] for _, body in sheet_rules(read(sheet))
             for m in re.finditer(r"(?:^|;)\s*content\s*:\s*([^;]+)", body) for text in css_strings(m.group(1))
             if any(c.isalpha() for c in text)}
    assert found <= {(w["sheet"], w["text"]) for w in words}, found


# Each word of the CSS words record by its catalog key (#101): the sheets draw it from the variable i18n.css_word_name(key)
# names, which the words sheet an English page loads (i18n.page_css("en")) sets in English's capitals.
CSS_WORD_KEYS = {"AWAITING DATA": "page.nostromo.chart.waiting", "NC//USAGE": "page.night_city.brand",
                 "Usage": "page.night_city.nav.top", "// Monitor": "page.night_city.nav.bottom", "WARN": "page.night_city.chip.warn",
                 "CRIT": "page.night_city.chip.crit", "ACTIVE": "page.night_city.theme.active",
                 "ERR // ": "page.night_city.error.mark", "UPDATE": "page.night_city.update.mark",
                 "SYNCING": "page.night_city.chart.waiting"}


def page_css_values(css: str) -> dict[str, str]:
    """The custom properties a words sheet (i18n.page_css) sets on :root, each value as written."""
    body = re.search(r":root\{(.*)\}", css, flags=re.S).group(1)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r'(--[\w-]+):((?:"(?:[^"\\]|\\.)*"|[^;"])*);', body)}


@ui_only
def test_the_css_words_read_as_todays_english(tmp_path: Path) -> None:
    """#101: the words the looks' sheets draw with content read now as the record has them, rule for rule and look for look:
    the same rule, host and case and the same word as drawn (tests/css_case.js --words: each rule's host, and the case its
    pseudo-element takes there, as a browser's cascade decides it; each variable read from the words sheet an English page
    loads, i18n.page_css("en")). Each rule draws its word from its variable now (content: var(--nm-word-...)), stored in
    capitals: the nav heading's two marks, written "Usage" and "// Monitor" before under the heading's capitals, are stored
    "USAGE" and "// MONITOR" and drawn the same."""
    words_css = tmp_path / "en.css"
    words_css.write_text(i18n.page_css("en"), encoding="utf-8")
    run = subprocess.run([node_binary(), str(CSS_CASE_JS), str(WEBUI), "--words", "--vars", str(words_css)], capture_output=True,
                         text=True, timeout=120, check=False, encoding="utf-8", creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    now = json.loads(run.stdout)
    assert now["looks"] == CSS_WORDS_RECORD["looks"]
    then, shown = CSS_WORDS_RECORD["words"], now["words"]
    held = ("look", "sheet", "selector", "pseudo", "host", "case", "drawn")
    assert len(shown) == len(then), [(w["look"], w["text"]) for w in shown]
    differences = [f"then {json.dumps(a, ensure_ascii=False)}\n  now  {json.dumps(b, ensure_ascii=False)}"
                   for a, b in zip(then, shown) if any(a[field] != b[field] for field in held)]
    assert not differences, f"{len(differences)} words differ:\n" + "\n".join(differences[:10])
    for a, b in zip(then, shown):
        assert b["content"] == f"var({i18n.css_word_name(CSS_WORD_KEYS[a['text']])})", b
        assert b["text"] == (a["text"].upper() if a["case"] == "uppercase" else a["text"]), b


def gates_tips(record: dict[str, Any]) -> dict[str, dict[str, list[list[str | None]]]]:
    """record:case|look|page -> region -> its tooltip targets in document order, each [aria-label, data-tip, shown]."""
    strings, lists = record["strings"], record["lists"]
    return {key: {name: [[None if i is None else strings[i] for i in item] for item in lists[ref]] for name, ref in regions.items()}
            for key, regions in record["views"].items()}


GATES_TIPS_THEN = gates_tips(GATES_TIPS_RECORD)
# Each region whose tooltips gates.js re-cased, with one target of it as bind showed it and as Gates did: the six dated tips of
# #101's plan (2.5), the daily chart's, Limits' readings and forecast, the monthly bars', the calendar's and the matrix's
GATES_TIPS_RECASED = {
    ("overview", "card:cost"): ("FRI, OCT 16: $0.00 API-equivalent, 0 requests", "Fri, Oct 16: $0.00 API-equivalent, 0 requests"),
    ("limits", "card:limit-weekly"): ("Reaches 100% about THU 7:33 PM at this rate", "Reaches 100% about Thu 7:33 PM at this rate"),
    ("limits", "card:limit-scoped-0"): ("MON 11:00 PM: 0.0% used", "Mon 11:00 PM: 0.0% used"),
    ("limits", "card:limit-scoped-1"): ("MON 11:00 PM: 0.0% used", "Mon 11:00 PM: 0.0% used"),
    ("cost", "card:monthly"): ("APR 26: $1,165.79 API-equivalent, 11.7\u00d7 the plan, 4,403 requests, 1.48B tokens",
                               "Apr 26: $1,165.79 API-equivalent, 11.7\u00d7 the plan, 4,403 requests, 1.48B tokens"),
    ("history", "card:calendar"): ("FRI, APR 10, 2026: no activity", "Fri, Apr 10, 2026: no activity"),
    ("history", "card:matrix"): ("FRI 1 AM to 2 AM: no activity", "Fri 1 AM to 2 AM: no activity"),
}


def test_the_gates_tips_record_is_whole() -> None:
    """The record holds every case of the main, more and statistics records (#98, #99) on its pages with charts, in both Gates
    looks, each view's tooltip targets by region. Every target showed a tooltip whose words are what bind shows (its data-tip,
    else its aria-label) but for letter case, and the regions whose case gates.js changed are those of the six dated tips."""
    record = GATES_TIPS_RECORD
    assert record["_about"][0].startswith("Gates' chart tooltips before #101") and record["looks"] == GATES_LOOKS
    cases = [(prefix + c["name"], [p for p in c["pages"] if p in CHART_PAGES])
             for prefix, source in (("main:", PAGE_WORDS_RECORD), ("more:", PAGE_WORDS_MORE), ("stats:", STATS_RECORD))
             for c in source["cases"]]
    assert [(c["name"], c["pages"]) for c in record["cases"]] == [(name, pages) for name, pages in cases if pages]
    keys = [c["name"] + "|" + look["name"] + "|" + page for c in record["cases"] for look in GATES_LOOKS for page in c["pages"]]
    assert list(GATES_TIPS_THEN) == keys
    assert len(record["strings"]) == len(set(record["strings"]))
    assert len(record["lists"]) == len({json.dumps(items) for items in record["lists"]})
    recased: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for key, regions in GATES_TIPS_THEN.items():
        for name, items in regions.items():
            assert items, (key, name)
            for label, tip, shown in items:
                said = tip or label
                assert said and shown is not None and shown.casefold() == said.casefold(), (key, name, label, tip, shown)
                if shown != said:
                    recased.setdefault((key.split("|")[2], name), set()).add((said, shown))
    assert set(recased) == set(GATES_TIPS_RECASED)
    assert all(pair in recased[region] for region, pair in GATES_TIPS_RECASED.items())
    assert sum(len(pairs) for pairs in recased.values()) == 916


@pytest.fixture(scope="module")
def gates_tips_now() -> dict[str, Any]:
    """What tests/page_words.js --gates-tips reads off Gates' tooltips now (one node run for the module, the record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--gates-tips"], capture_output=True, text=True,
                         timeout=600, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@ui_only
def test_gates_tooltips_read_as_recorded(gates_tips_now: dict[str, Any]) -> None:
    """#101: Gates' tooltips read now as the record has them, target for target in every view: the same aria-label and
    data-tip on each, and the same text in #tip once it is hovered and gates.js has run. Since b2 that text is bind's own
    (data-tip, else data-tip-look, else aria-label): the six dated tips carry their Gates case in data-tip-look, which no other
    look's chart has. The page met no error on the way."""
    assert gates_tips_now["problems"] == []
    assert gates_tips_now["tipLooks"]["gates"] > 0 and gates_tips_now["tipLooks"]["other"] == 0
    assert gates_tips_now["looks"] == GATES_TIPS_RECORD["looks"] and gates_tips_now["cases"] == GATES_TIPS_RECORD["cases"]
    now = gates_tips(gates_tips_now)
    assert list(now) == list(GATES_TIPS_THEN)
    differences = [f"{key} {name}:\n  then {json.dumps(then.get(name), ensure_ascii=False)[:600]}\n"
                   f"  now  {json.dumps(now[key].get(name), ensure_ascii=False)[:600]}"
                   for key, then in GATES_TIPS_THEN.items() for name in sorted(set(then) | set(now[key]))
                   if then.get(name) != now[key].get(name)]
    assert not differences, f"{len(differences)} regions differ:\n" + "\n".join(differences[:10])


# ── The theme words from the catalog (#101): the boots, the nav decoration and the CSS words ─────────────────────────────

def test_no_theme_sheet_writes_words_with_css_content() -> None:
    """#101: no theme or motion sheet draws a word with a CSS content string any more (a string holding a letter, escapes read,
    the alt text after "/" left out): the words are the catalog's, each from its variable (var(--nm-word-...)), which the words
    sheet an English page or another language's page loads sets (i18n.page_css). Punctuation and icons ("// ", "> ", "! ",
    "- - -", Gates' glyphs) are no words. Every variable a sheet reads is one i18n.PAGE_CSS_WORDS names, and each of those is
    read."""
    found = [(sheet, text) for sheet in ["motion.css", *THEME_SHEETS] for _, body in sheet_rules(read(sheet))
             for m in re.finditer(r"(?:^|;)\s*content\s*:\s*([^;]+)", body) for text in css_strings(m.group(1))
             if any(c.isalpha() for c in text)]
    assert found == []
    read_vars = {m.group(1) for sheet in ["motion.css", *THEME_SHEETS] for m in re.finditer(r"var\(\s*(--nm-word-[\w-]+)\s*\)", read(sheet))}
    assert read_vars == {i18n.css_word_name(key) for key in i18n.PAGE_CSS_WORDS if key not in CSS_WORDS_NOT_DRAWN_YET}
    assert not {i18n.css_word_name(key) for key in CSS_WORDS_NOT_DRAWN_YET} & read_vars


# The words sheet's words that no sheet draws yet. None now: Starbase's short title (USAGE) is drawn by Empire's header tab,
# Republic's title and Dominion's nav heading (#66). A key added to i18n.PAGE_CSS_WORDS before a sheet draws it waits here,
# and the sheet that first reads its variable takes it out (the test above fails until it does).
CSS_WORDS_NOT_DRAWN_YET: tuple[str, ...] = ()
# The words sheet's words the shipped looks do not draw: Starbase's (#66), which the CSS words record (made before them) does
# not know.
STARBASE_CSS_WORDS = ("widget.starbase.title.short",)


def test_the_css_words_are_todays_as_drawn() -> None:
    """#101: each word of the CSS words record is drawn now from its variable: the rule the record names (its sheet, its
    selector) writes content: var(--nm-word-<key>) and nothing else, and the value an English page's words sheet
    (i18n.page_css("en")) gives that variable, through the case the record found there, is the word as the record has it
    drawn. The record's ten words are i18n.PAGE_CSS_WORDS's ten keys of the shipped looks; the eleventh is Starbase's
    (STARBASE_CSS_WORDS, #66), which no shipped look draws."""
    values = page_css_values(i18n.page_css("en"))
    shipped = [key for key in i18n.PAGE_CSS_WORDS if key not in STARBASE_CSS_WORDS]
    assert sorted(set(CSS_WORD_KEYS.values())) == sorted(shipped) and len(shipped) == 10 and len(i18n.PAGE_CSS_WORDS) == 11
    assert set(values) == {i18n.css_word_name(key) for key in i18n.PAGE_CSS_WORDS}
    for w in CSS_WORDS_RECORD["words"]:
        name = i18n.css_word_name(CSS_WORD_KEYS[w["text"]])
        contents = [m.group(1).strip() for selectors, body in sheet_rules(read(w["sheet"])) if w["selector"] in selectors
                    for m in re.finditer(r"(?:^|;)\s*content\s*:\s*([^;]+)", body)]
        # the rule that wins is the last of them (the WARN rule names the critical card too; the CRIT rule after it wins there)
        assert contents and contents[-1] == f"var({name})" and all(c.startswith("var(--nm-word-") for c in contents), w
        stored = css_strings(values[name])
        assert values[name].endswith('"') and len(stored) == 1, (w, values[name])
        assert (stored[0].upper() if w["case"] == "uppercase" else stored[0]) == w["drawn"], w


def test_the_css_words_take_their_languages_capitals_and_fallback_is_silent(tmp_path: Path) -> None:
    """#101: i18n.page_css writes each word as a CSS string in the capitals of the language it comes from. On a Turkish page a
    word its catalog has is in Turkish capitals (Etkin: ETKİN) and plain; one it lacks is English's, in English's capitals,
    drawn and silent (its alt text is empty: the page says its state another way, or for the severity chip in an element of
    its own, app.js's sevWord). A brand mark is as written in English's capitals in every language, never silent (a Turkish
    catalog's // Monitor is // MONITOR, never MONİTOR). An English page's words are all plain. A double quote, a backslash and
    a control character are escaped (a hex escape ends with a space)."""
    english = json.loads((i18n.CATALOG_DIR / "en.json").read_text(encoding="utf-8"))
    (tmp_path / "en.json").write_text(json.dumps(english, ensure_ascii=False), encoding="utf-8")
    turkish = {"page.night_city.theme.active": "Etkin", "page.night_city.nav.bottom": "// Monitor",
               "page.night_city.update.mark": 'Yeni "sürüm" \\ var\n'}
    (tmp_path / "tr.json").write_text(json.dumps(turkish, ensure_ascii=False), encoding="utf-8")
    tr = page_css_values(i18n.page_css("tr", tmp_path))
    en = page_css_values(i18n.page_css("en", tmp_path))
    name = i18n.css_word_name
    assert set(tr) == set(en) == {name(key) for key in i18n.PAGE_CSS_WORDS}
    assert tr[name("page.night_city.theme.active")] == '"ETKİN"'
    assert tr[name("page.night_city.nav.bottom")] == '"// MONITOR"' and tr[name("page.night_city.brand")] == '"NC//USAGE"'
    assert tr[name("page.night_city.update.mark")] == '"YENİ \\"SÜRÜM\\" \\\\ VAR\\a "'
    assert css_strings(tr[name("page.night_city.update.mark")]) == [casing.upper(turkish["page.night_city.update.mark"], "tr")]
    for key in i18n.PAGE_CSS_WORDS:
        upper = casing.upper(english[key], "en")
        assert en[name(key)] == '"' + upper + '"', key                                       # English: plain, in its capitals
        if key in i18n.PAGE_CSS_MARKS:
            assert tr[name(key)] == '"' + upper + '"', key                                   # a mark: as written, never silent
        elif key not in turkish:
            assert tr[name(key)] == '"' + upper + '" / ""', key                              # English standing in: silent
    assert tr[name("page.night_city.chip.crit")] == '"CRIT" / ""'


def test_the_words_sheet_follows_the_catalog_check() -> None:
    """#101: every key the words sheet reads is in en.json, a plain string; the variables' names are the keys' (a key's part
    after "page.", its dots as "-"), so no two keys share one."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    assert all(isinstance(english.get(key), str) for key in i18n.PAGE_CSS_WORDS)
    assert i18n.PAGE_CSS_MARKS <= set(i18n.PAGE_CSS_WORDS)
    names = [i18n.css_word_name(key) for key in i18n.PAGE_CSS_WORDS]
    assert len(set(names)) == len(names) and i18n.css_word_name("page.night_city.chip.warn") == "--nm-word-night_city-chip-warn"
    assert i18n.css_word_name("widget.starbase.title.short") == "--nm-word-widget-starbase-title-short"


def test_the_words_sheet_carries_starbases_short_title_in_each_language() -> None:
    """#66: the words sheet carries Starbase's short title, the widget's own word (widget.starbase.title.short: USAGE), so a
    variant draws it with content: var(--nm-word-widget-starbase-title-short) where its design writes it (Empire's header
    tab, Dominion's nav heading): in each language's catalog's capitals, plain (it is that language's own word), and in the
    pseudo-locale its pseudo word. Not a brand mark: a language says it its own way."""
    assert "widget.starbase.title.short" in i18n.PAGE_CSS_WORDS and "widget.starbase.title.short" not in i18n.PAGE_CSS_MARKS
    name = i18n.css_word_name("widget.starbase.title.short")
    for language in i18n.LANGUAGES:
        word = json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8"))["widget.starbase.title.short"]
        assert page_css_values(i18n.page_css(language))[name] == '"' + casing.upper(word, language) + '"', language
    assert page_css_values(i18n.page_css("en"))[name] == '"USAGE"'
    pseudo = page_css_values(i18n.page_css(i18n.PSEUDO))[name]
    assert pseudo != '"USAGE"' and not pseudo.endswith('/ ""')


# The theme scripts' keys: their helpers read a key the caller names (word(key), logStep(key), putWord(el, key), WORDS.line(key));
# every other call names its key as a literal, so the scan below (and a translator's tools) read them all.
THEME_WORD_CALL = re.compile(r"\b(?:WORDS\.line|word|logStep)\(\s*([^,)]*)|\bputWord\([^,()]*(?:\([^()]*\))?[^,()]*,\s*([^,)]*)")


def theme_word_keys(code: str) -> list[str]:
    """The keys a theme script reads its words by: each literal of a word call, and none but the helpers' own `key` that is not."""
    keys = []
    for m in THEME_WORD_CALL.finditer(strip_comments(code)):
        arg = (m.group(1) if m.group(1) is not None else m.group(2)).strip()
        literal = re.fullmatch(r'"([a-z0-9_.]+)"', arg)
        assert literal or arg == "key", f"a word read by a key that is not a literal: {m.group(0)}"
        if literal:
            keys.append(literal.group(1))
    return keys


def test_every_key_the_theme_scripts_and_the_words_sheet_read_is_in_english() -> None:
    """#101, the key scan's half for the theme scripts and the words sheet: each key a theme script reads its words by
    (theme_word_keys: literals only) is in en.json as a plain string, and so is each key of i18n.PAGE_CSS_WORDS.
    So that the scan cannot pass by missing a call shape: every key a script names (each "page.<...>" literal in its code)
    is one the scan read, and a script reads keys exactly when it takes the page's words (window.USAGE_MONITOR_WORDS). A
    script with no words of its own (starbase.js: its opening, #68, shows no words) names none and reads none."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    read_keys = {theme_id: theme_word_keys(source) for theme_id, source in THEME_JS.items()}
    for theme_id, source in THEME_JS.items():
        code = strip_comments(source)
        named = set(re.findall(r'"(page\.[a-z0-9_.]+)"', code))
        assert set(read_keys[theme_id]) == named, (theme_id, sorted(named - set(read_keys[theme_id])))
        assert bool(read_keys[theme_id]) == ("USAGE_MONITOR_WORDS" in code), theme_id
    assert all(read_keys[theme_id] for theme_id in added_themes.RECORDED), read_keys     # the three shipped looks' words
    for theme_id, keys in read_keys.items():
        for key in keys:
            assert isinstance(english.get(key), str), (theme_id, key)
            assert key.startswith("page."), (theme_id, key)
    for key in i18n.PAGE_CSS_WORDS:
        assert isinstance(english.get(key), str), key
    samples = [('word("page.a.b")', ["page.a.b"]), ('putWord(box.querySelector(".x .y"), "page.c.d", true)', ["page.c.d"]),
               ("WORDS.line(key)", []), ('putWord(el, "page.e.f")', ["page.e.f"]), ('logStep("page.g.h", ok)', ["page.g.h"])]
    for code, keys in samples:
        assert theme_word_keys(code) == keys, code
    with pytest.raises(AssertionError):
        theme_word_keys('word("page." + part)')


def object_members(body: str) -> list[str]:
    """The names a JavaScript object literal's body gives its own members (what nested braces hold left out)."""
    flat = body
    while re.search(r"\{[^{}]*\}", flat):
        flat = re.sub(r"\{[^{}]*\}", "", flat)
    return re.findall(r"(?:^|,)\s*([A-Za-z_]\w*)\s*:", flat)


def test_the_theme_scripts_words_object_is_described_as_app_js_publishes_it() -> None:
    """#81's review: window.USAGE_MONITOR_WORDS gained english(key) and version() for Overseer's opening, and the architecture
    doc still gave it three members. The doc's sentence on it and the theme scripts' stand-in (tests/theme_scripts_checks.js)
    name every member app.js gives it, so a script's author reads the object as it is."""
    published = object_members(re.search(r"window\.USAGE_MONITOR_WORDS = \{(.*?)\n  \};", APP_CODE, re.S).group(1))
    assert published == ["line", "product", "page", "english", "version"]
    doc = (paths.resource_dir() / "docs" / "UI_ARCHITECTURE.md").read_text(encoding="utf-8")
    said = " ".join(doc[doc.index("`window.USAGE_MONITOR_WORDS` ("):doc.index("); a theme script reads it")].split())
    assert all(re.search(rf"`{name}\b", said) for name in published), said
    stand_in = (Path(__file__).resolve().parent / "theme_scripts_checks.js").read_text(encoding="utf-8")
    assert object_members(re.search(r"\nconst WORDS = \{(.*?)\n\};", stand_in, re.S).group(1)) == published


# overseer's 9 boot keys (#81's boot, owner on #101, 2026-12-04; option B, Chris 2026-12-23, put miss and hit, one whole line
# each, in place of denied, in_place and accepted). #81's boot reads every one, so the allowance of keys read by nothing
# (UNREAD_PAGE_KEYS) is empty.
OVERSEER_BOOT_KEYS = tuple(f"page.overseer.boot.{name}" for name in ("name", "rights", "code", "tries", "words", "answer",
                                                                     "guesses", "miss", "hit"))
# the small screen's line (#81, option B): 41 characters of its 12 px Azeret Mono, tracked .02em (8.04 px a character), in its
# 334 px (360 less its rim and its 10 px insets); the code's line (hit) one less, for the steady cursor that follows it (its
# 0.6 em block, 7.2 px: #81's review cut it by 2.84 px after a 41-character line)
OVERSEER_LINE_CHARS = 41
OVERSEER_HIT_CHARS = OVERSEER_LINE_CHARS - 1
UNREAD_PAGE_KEYS: tuple[str, ...] = ()


def test_every_page_word_key_is_read() -> None:
    """#101: each key of a theme's own words (page.<theme id>.*) is read: by app.js (a literal key), by a theme script
    (theme_word_keys) or by the words sheet (i18n.PAGE_CSS_WORDS). overseer's boot keys were the one allowance until #81 built
    the boot; overseer.js reads all nine now (option B's), and no key is left unread."""
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    page_keys = {key for key in english if key.startswith("page.")}
    app_keys = {key for _, key, _ in i18n_calls(strip_comments(APP_CODE))}
    read_keys = app_keys | set(i18n.PAGE_CSS_WORDS) | {key for source in THEME_JS.values() for key in theme_word_keys(source)}
    assert page_keys - read_keys == set(UNREAD_PAGE_KEYS) == set()
    assert set(OVERSEER_BOOT_KEYS) <= set(theme_word_keys(THEME_JS["overseer"]))


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_overseers_boot_words_follow_their_list_rules(language: str) -> None:
    """#101 (owner, 2026-12-04; #81's boot, option B): overseer's 9 boot keys are in en.json, each with its note, and in each
    language's catalog (#107), stored in the language's capitals and NFC. The word list is eleven words of one length, none
    twice, each of eight letters at most (a slot's place plus the word's length is at most 15, and option B's slots start as
    late as 7: test_motion.py's test_every_languages_hack_list_fits_the_dumps_slots holds each slot), with one space between
    each; the code is one of them, and so are the three guesses, the last of which is the code and the first two not, each
    closer to it. The name keeps a {version}; a miss's line names the guess ({word}) and its letters in place ({n}, worked out
    by the page), the hit's line the guess; no other key has a placeholder. A miss's line fits the small screen's 41
    characters, the hit's 40 (the cursor's block follows it), with the list's longest word and the highest count in it."""
    notes = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    raw = json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8"))
    for key in OVERSEER_BOOT_KEYS:
        value = raw[key]
        assert isinstance(value, str) and notes.get(f"_note.{key}"), key
        shown = value.replace("{version}", "").replace("{n}", "").replace("{word}", "")
        assert shown == casing.cased(shown, "upper", language) and unicodedata.normalize("NFC", value) == value, key
        assert "#81" in notes[f"_note.{key}"] and "capitals" in notes[f"_note.{key}"], key
    words = raw["page.overseer.boot.words"].split(" ")
    assert len(words) == 11 and len(set(words)) == 11 and len({len(word) for word in words}) == 1
    assert all(word.isalpha() and len(word) <= 8 for word in words)
    answer = raw["page.overseer.boot.answer"]
    guesses = raw["page.overseer.boot.guesses"].split(" ")
    assert answer in words and len(guesses) == 3 and all(guess in words for guess in guesses)
    assert guesses[-1] == answer and answer not in guesses[:2]
    places = [sum(a == b for a, b in zip(guess, answer)) for guess in guesses]
    assert places == sorted(places) and 0 < places[0] < places[1] < len(answer), places          # each guess comes closer
    placeholders = {key: set(re.findall(r"\{(\w+)\}", raw[key])) for key in OVERSEER_BOOT_KEYS}
    assert placeholders.pop("page.overseer.boot.name") == {"version"}
    assert placeholders.pop("page.overseer.boot.miss") == {"word", "n"}
    assert placeholders.pop("page.overseer.boot.hit") == {"word"}
    assert all(not names for names in placeholders.values()), placeholders
    for retired in ("denied", "in_place", "accepted"):
        assert f"page.overseer.boot.{retired}" not in raw and f"_note.page.overseer.boot.{retired}" not in notes, retired
    longest = "W" * len(words[0])
    miss = raw["page.overseer.boot.miss"].replace("{word}", longest).replace("{n}", str(len(longest)))
    hit = raw["page.overseer.boot.hit"].replace("{word}", longest)
    assert len(miss) <= OVERSEER_LINE_CHARS and len(hit) <= OVERSEER_HIT_CHARS, (len(miss), miss, len(hit), hit)
    for key, room in (("miss", OVERSEER_LINE_CHARS), ("hit", OVERSEER_HIT_CHARS)):           # the notes say so
        assert f"{room} characters" in notes[f"_note.page.overseer.boot.{key}"], key


def test_overseers_small_screen_lines_fit_in_the_pseudo_locale() -> None:
    """#81 (option B): the pseudo-locale's lines fit the small screen too (its labels its own, padded and bracketed; its list
    English's, as its bracketed list breaks the puzzle's rules): a miss's line, with English's longest word and the highest
    count, 41 characters at most, and the hit's line 40 (the cursor's block follows it)."""
    pseudo = i18n.load_catalog(i18n.PSEUDO).own()
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    longest = max(english["page.overseer.boot.words"].split(" "), key=len)
    miss = pseudo["page.overseer.boot.miss"].replace("{word}", longest).replace("{n}", str(len(longest)))
    hit = pseudo["page.overseer.boot.hit"].replace("{word}", longest)
    assert miss.startswith("[") and len(miss) <= OVERSEER_LINE_CHARS and len(hit) <= OVERSEER_HIT_CHARS, (len(miss), len(hit))


# The prompt's column and the lamps' row (#81, option B; the motion sheet's .ov-b-ask and .ov-b-lamps), in px
OVERSEER_PROMPT_PX = 112
OVERSEER_TRIES_PX = 4 * 24 + 3 * 2


@pytest.mark.parametrize("language", [*i18n.LANGUAGES, i18n.PSEUDO])
def test_overseers_prompt_and_tries_fit_their_rooms_in_every_language(language: str) -> None:
    """#81's review: the opening's prompt (page.overseer.boot.code) is printed on the metal in a 112 px column, its words
    wrapping there, four lines at most (PROMPT_LINES, test_server.py), and TRIES (page.overseer.boot.tries) above the four
    lamps, 102 px (four 24 px rings 2 px apart). Nothing cuts either, so a word too wide for its room would run past it, TRIES
    over the knob group. Measured as the page prints them: the case's print (.nm-lbl), IBM Plex Sans Condensed at its
    heaviest print weight (600; 500 at 1x), 11 px, tracked .08em a letter, without kerning (a little wider than Chromium draws
    them), the prompt's words laid in lines as a browser wraps them. In every language, and in the pseudo-locale, padded and
    bracketed. (Chromium at 1x: TRIES 32.6 px in English, the widest INTENTOS 55.5 px; the prompt on two lines everywhere.)"""
    from PIL import ImageFont

    face = ImageFont.truetype(str(WEBUI / "fonts" / "ibmplexsanscondensed" / "IBMPlexSansCondensed-SemiBold.ttf"), 11)
    tracked = lambda text: face.getlength(text) + 11 * 0.08 * len(text)             # noqa: E731
    english = json.loads((WEBUI / "i18n" / "en.json").read_text(encoding="utf-8"))
    words = i18n.load_catalog(i18n.PSEUDO).own() if language == i18n.PSEUDO else \
        json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8"))
    tries = words.get("page.overseer.boot.tries", english["page.overseer.boot.tries"])
    prompt = words.get("page.overseer.boot.code", english["page.overseer.boot.code"])
    assert tracked(tries) <= OVERSEER_TRIES_PX, (tries, round(tracked(tries), 1))
    lines: list[str] = []
    for word in prompt.split(" "):
        assert tracked(word) <= OVERSEER_PROMPT_PX, (word, round(tracked(word), 1))
        if lines and tracked(lines[-1] + " " + word) <= OVERSEER_PROMPT_PX:
            lines[-1] += " " + word
        else:
            lines.append(word)
    assert len(lines) <= 4, lines
    motion = (WEBUI / "themes" / "overseer.motion.css").read_text(encoding="utf-8")       # the rooms are the sheet's
    assert re.search(r"\.ov-b-ask \{ flex: none; width: 112px;", motion) and re.search(r"\.ov-b-lamps \{ display: flex; gap: 2px; \}", motion)
    assert re.search(r"\.ov-b-lamp \{ margin: 0; \}", motion) and ".nm-gap i, .nm-lbl { font: var(--os-print-weight) 11px/1.1 var(--ov-txt); letter-spacing: .08em;" in \
        (WEBUI / "themes" / "overseer.css").read_text(encoding="utf-8")


# The words today's boots and the nav decoration draw (#101's boots record), each run of words of a text node as drawn: the marks
# between them (a line's "> ", its leader dots, the line ends) taken out, and night_city's matrix noise and counts, no words.
BOOTS_RECORD_101 = json.loads((FIXTURES_DIR / "page_words_english_boots.json").read_text(encoding="utf-8"))
# the boots added since (#81: Overseer's hack, option B), whose English is new: a record of their own (tests/page_words.js
# --record-boots-b)
BOOTS_B_RECORD = json.loads((FIXTURES_DIR / "page_words_english_boots_b.json").read_text(encoding="utf-8"))
MATRIX_NOISE = {"BD", "E9", "1C", "55", "FF", "7A", "A1", "00"}
# Theme-script literals that read like one of those words but are code (#100's FORMS_LITERALS_KEPT pattern), with the reason
BOOT_LITERALS_KEPT = {("gates", "ok"): "gates.js: a chip's tone id (data-tone), not a word",
                      ("gates", "warn"): "gates.js: a chip's tone id (data-tone), not a word"}


def drawn_phrases() -> set[str]:
    """The boots record's words as drawn and the CSS words record's words, each run with its spaces made single. A line's
    prompt mark goes, with its space or without (Night City's "> JACK-IN"), and so does the spaced middle dot between parts of
    a line (Overseer's "LIMITS · CODE ACCEPTED", option B's), so each part is a phrase of its own."""
    phrases = set()
    for boot in [*BOOTS_RECORD_101["boots"].values(), *BOOTS_B_RECORD["boots"].values()]:
        for markup in (boot["markup"], boot.get("deco", {}).get("markup", "")):
            for text in re.findall(r">([^<]+)<", markup):
                for line in unescape(text).split("\n"):
                    for part in re.split(r"\s*\.{3,}\s*|\s+\u00b7\s+", re.sub(r"^>\s?", "", line)):
                        part = " ".join(part.split())
                        if re.search(r"[A-Za-z]{2}", part) and part not in MATRIX_NOISE:
                            phrases.add(part)
    return phrases | {" ".join(w["text"].split()) for w in CSS_WORDS_RECORD["words"]}


def test_the_boots_take_their_words_from_the_catalog() -> None:
    """#101: no word today's boots, the nav decoration or the looks' CSS draw (the boots and CSS words records, as drawn) is
    a quoted literal of a theme script any more, in any case, nor a sentence of them inside one: their words are the
    catalog's (and Gates' title the product's name app.js gives). Two of Gates' tone ids read like a word and are kept
    (BOOT_LITERALS_KEPT, each with its reason)."""
    phrases = {phrase.casefold(): phrase for phrase in drawn_phrases()}
    assert {"getting your usage ready", "jacking in", "link established", "code matrix", "awaiting data"} <= set(phrases)
    assert {"access code required", "tries", "independent", "unofficial", "tokens", "limits", "code accepted", "denied", "1 in place"} <= set(phrases)     # #81: Overseer's, option B
    left = []
    for theme_id, source in THEME_JS.items():
        for literal in js_literals(strip_comments(source)):
            flat = " ".join(literal.split()).casefold()
            hit = [p for p in phrases if flat == p or (" " in p and p in flat)]
            if hit and (theme_id, literal) not in BOOT_LITERALS_KEPT:
                left.append((theme_id, literal, hit))
    assert not left, left
    kept = {theme_id: js_literals(strip_comments(source)) for theme_id, source in THEME_JS.items()}
    assert all(literal in kept[theme_id] for theme_id, literal in BOOT_LITERALS_KEPT)


@ui_only
def test_a_severity_chip_that_is_english_on_another_page_is_said_in_english(checks: dict[str, Any]) -> None:
    """#101: night_city draws a warning or critical card's chip word from the words sheet, where a word that is English standing
    in on another language's page is silent (i18n.page_css), and nothing else in those cards says the severity (measured on
    #101). So app.js says it there in an element of its own at the end of the card's title row, marked lang="en" (sevWord), on
    each card that takes the chip: the Overview's and Limits' limit cards and a card() with the class (Cost's Fast mode card).
    Nothing in English (the chip is read as it always was), when the page's catalog has the word (read in the page's own
    voice), or on a card with neither class. Only night_city says it: nostromo's and Gates' sheets hide .nm-sev, and
    night_city.css shows it on those cards (visually hidden, .nm-sr)."""
    said = {"warn": '<span class="nm-sr nm-sev" lang="en">Warn</span>', "crit": '<span class="nm-sr nm-sev" lang="en">Crit</span>'}
    want = {"overview-warning": "warn", "limits-warning": "warn", "card-warn": "warn", "overview-critical": "crit", "limits-critical": "crit"}
    words = checks["sevWords"]
    assert set(words) == {"en", "fr", "frOwn"}
    for name, rows in words.items():
        assert set(rows) == {*want, "overview-normal", "limits-normal", "card-plain"}, name
        for row, html in rows.items():
            expect = said[want[row]] if name == "fr" and row in want else ""
            assert html.count("nm-sev") == (1 if expect else 0) and html.endswith(expect), (name, row, html)
    assert (".nm-card.is-warn > .nm-card-in > .nm-card-t > .nm-sev, .nm-card.is-crit > .nm-card-in > .nm-card-t > .nm-sev "
            "{ display: block; }") in THEME_CSS["night_city"]
    for theme_id in ("nostromo", "gates"):
        rules = [(selectors, body) for selectors, body in sheet_rules(THEME_CSS[theme_id]) if any("nm-sev" in s for s in selectors)]
        assert rules == [([".nm-sev"], " display: none; ")], (theme_id, rules)


# ── Overseer's dashboard (#80) ──────────────────────────────────────────────────────────────────────────────────────

import overseer_frame  # noqa: E402  (the frame's presses as the app guards them)

OVERSEER_DESIGN = paths.resource_dir() / "design" / "mockups" / "overseer"


def test_overseers_sheet_holds_the_approved_frame_as_it_is() -> None:
    """#80: the window's metal is design/mockups/overseer/frame/dashboard/frame.css, which Chris approved (DESIGN_NOTES 12):
    overseer.css holds it whole, its rules unchanged but the keys' press (tests/overseer_frame.py: behind the reduced-motion
    guards, #120), with its parts' paths made the app's (/static/themes/overseer/parts), and every part it names is in the
    webui, byte for byte the approved part: the case's 115, and since #81 the opening's access screen's collar (access.webp,
    drawn by build_parts.py from the same photographs, parts.json and the frame's list), which only the opening lays."""
    frame = (OVERSEER_DESIGN / "frame" / "dashboard" / "frame.css").read_text(encoding="utf-8")
    served = frame.replace('url("../parts/', 'url("/static/themes/overseer/parts/')
    for old, new in overseer_frame.PRESSES:            # the keys' press behind the reduced-motion guards (#120), and nothing else
        assert served.count(old) == 1
        served = served.replace(old, new)
    assert served != frame and served in THEME_CSS["overseer"]
    named = set(re.findall(r'url\("/static/themes/overseer/parts/([a-z0-9-]+\.webp)"\)', THEME_CSS["overseer"]))
    shipped = {path.name for path in (WEBUI / "themes" / "overseer" / "parts").iterdir()}
    assert len(named) == 116 and named == shipped and "access.webp" in named
    for name in named:
        assert (WEBUI / "themes" / "overseer" / "parts" / name).read_bytes() == (OVERSEER_DESIGN / "frame" / "parts" / name).read_bytes(), name
    # the screens' grain and mottle, the tile texture.py writes (DESIGN_NOTES 6), and the parts' licence and sources beside them
    assert (WEBUI / "themes" / "overseer" / "noise-grain.png").read_bytes() == (OVERSEER_DESIGN / "frame" / "dashboard" / "noise-grain.png").read_bytes()
    for name in ("LICENSE-TEXTURES.md", "SOURCES.json"):
        assert (WEBUI / "themes" / "overseer" / name).read_bytes() == (OVERSEER_DESIGN / "frame" / name).read_bytes(), name


def test_overseers_case_greys_are_the_theme_files_chrome() -> None:
    """#80: every colour the look draws is a token. The case's greys are not the server's (one set for all five variants, in
    overseer.json's extras.chrome), so the sheet carries them as --ov-<name>, each the theme file's value, and the variants'
    own fades of what is not live are palette.py's (DESIGN_NOTES 3.7: .93 Pip, .85 Hot Rod, .75 the other three)."""
    css = THEME_CSS["overseer"]
    chrome = {name: value for name, value in OVERSEER_THEME.extras["chrome"].items() if name != "note"}
    assert len(chrome) == 10
    for name, value in chrome.items():
        assert re.search(rf"--ov-{name.replace('_', '-')}: {value};", css), name
    assert re.search(r":root \{[^}]*--ov-fade-old: \.75;[^}]*--ov-fade-card: \.75;", css)
    assert ':root[data-variant="pip"] { --ov-fade-card: .93; }' in css and ':root[data-variant="hotrod"] { --ov-fade-card: .85; }' in css
    # #132: Boy leads the five and is the default, so a variant the page does not know (OVERSEER_VARIANTS[0]) reads as Boy
    assert [v.id for v in OVERSEER_THEME.variants] == ["boy", "pip", "rocket", "hotrod", "tesla"]
    assert OVERSEER_THEME.default_variant.id == OVERSEER_THEME.variants[0].id == "boy"
    assert re.search(r'var OVERSEER_VARIANTS = \["boy", "pip", "rocket", "hotrod", "tesla"\];', APP)


def test_overseers_colours_change_colours_only() -> None:
    """#126 (the review of Chris's answer 6): the sub-tabs' page check (tests/browser/page_probe.js) draws Overseer in one
    colour, as a colour moves nothing on the page: the theme file's five variants differ only in their colors (one mode, one
    set of fonts for all five), and the look's rules for one colour set a custom property (the fade of what is not live) or a
    colour (the nav's word under the pointer), never a box."""
    raw = json.loads((paths.resource_dir() / "usage_monitor" / "themes" / "overseer.json").read_text(encoding="utf-8"))
    assert [v["id"] for v in raw["variants"]] == ["boy", "pip", "rocket", "hotrod", "tesla"]
    assert all(set(v) == {"id", "name", "mode", "default", "colors"} for v in raw["variants"]), [sorted(v) for v in raw["variants"]]
    assert {v["mode"] for v in raw["variants"]} == {"dark"}
    for name in ("themes/overseer.css", "themes/overseer.motion.css"):
        rules = [r for r in motion_css_rules(read(name)) if r.is_style_rule and "data-variant" in r.header]
        assert rules, name
        for rule in rules:
            props = [d.split(":", 1)[0].strip() for d in rule.body.split(";") if d.strip()]
            assert props and all(p.startswith("--") or p == "color" for p in props), (name, rule.header, props)


def test_overseers_words_on_the_page_are_the_catalogs() -> None:
    """#80: the header's words are the catalog's: the widget's own (widget.overseer.*, as its skin says them) and the
    dashboard's two (page.overseer.brand, USAGE; page.overseer.age, DATA AGE), each with its note in English and drafted in
    French, Spanish and Turkish; the age's screen holds the age alone in this look."""
    table = APP[APP.index("  var OVERSEER_WORDS = {"):APP.index("  function overseerWord(")]
    keys = re.findall(r'tLine\("([a-z0-9_.]+)"', table)
    assert len(keys) == 18 and all(key in ENGLISH_CATALOG for key in keys)
    assert {"widget.overseer.cap.tag", "widget.overseer.guard.hold"} <= set(keys)          # #128: a held card's plate
    assert {key for key in keys if key.startswith("page.")} == {"page.overseer.brand", "page.overseer.age"}
    for key in ("page.overseer.brand", "page.overseer.age"):
        assert ENGLISH_CATALOG[f"_note.{key}"].startswith("Overseer's dashboard (#80)")
        for language in ("fr", "es", "tr"):
            said = json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8"))[key]
            assert said and said == said.upper() and said != ENGLISH_CATALOG[key], (language, key)
    assert 'return bareLine(ageWords(age, AGE_UNIT));' in function_body(APP_CODE, "ageLine")


def test_overseers_header_parts_are_written_only_in_its_look() -> None:
    """#80: app.js writes the header's new parts (the brand's word, the three gauges, LINK and DATA AGE on the metal) only while
    the look is Overseer, and takes them away when it leaves; every other sheet hides their classes, so no other look shows
    them, and #screen's data-plate, which lights Overseer's lamp, goes with them."""
    head = function_body(APP_CODE, "renderOverseerHead")
    assert "if (!overseerLook() || !brand || !up || !age) {" in head and 'screen.removeAttribute("data-plate")' in head
    for name in ("nm-brand-k", "nm-gap", "nm-gauge", "nm-lbl"):
        assert name in head
        for theme_id in set(THEME_IDS) - {"overseer"}:
            assert ".nm-brand-k, .nm-gap, .nm-gauge, .nm-lbl { display: none; }" in THEME_CSS[theme_id], theme_id
    assert "renderOverseerHead(linkDown ? \"lost\" : code);" in function_body(APP_CODE, "renderChrome")
    assert 'renderOverseerHead("loading");' in function_body(APP_CODE, "renderFirstChrome")


def test_overseers_marks_are_the_designs() -> None:
    """#80: the trefoil (critical and nothing else) and the thumb (every limit normal) are the design's own shapes (marks.py),
    drawn as masks in the look's colours; the trefoil stands only on a critical limit card's plate, never on a gauge's face
    (Chris, 2026-12-23, #131), and the thumb only beside LIVE with every limit normal (DESIGN_NOTES 3.6, 7). The trefoil's
    one other use is a mark of the dashboard's tab row and carries no reading: one at each of its ends (Chris, 2026-12-23,
    #138)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("overseer_marks", OVERSEER_DESIGN / "marks.py")
    marks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(marks)
    css = THEME_CSS["overseer"]
    assert marks.svg_path(marks.trefoil_polys(12, 12, 11.5)) in css and marks.svg_path(marks.thumb_polys(0, 0, 24)) in css
    uses = {mark: [selectors for selectors, body in sheet_rules(css) if f"var(--ov-{mark})" in body] for mark in ("trefoil", "thumb")}
    assert uses["trefoil"] == [[".nm-menu::before", ".nm-menu::after"], [".nm-card.is-crit .nm-sev::before"]], uses["trefoil"]   # #138
    assert uses["thumb"] and all('[data-plate="none"]' in selector for selectors in uses["thumb"] for selector in selectors), uses


# What Overseer's sheet draws, asked of a cascade (tests/css_cascade.py) as a browser works it out, in the states the page puts
# its elements in (#80's review: B1 to B7, D2, D3, D5). The server's colours stand in as words, so a value says where it came from.
import css_cascade  # noqa: E402
from css_cascade import node as css_node  # noqa: E402

OV_VARS = {"--ok": "OK", "--warn": "WARN", "--alert": "ALERT", "--stale": "STALE", "--accent": "ACCENT", "--text": "TEXT",
           "--text-bright": "BRIGHT", "--text-dim": "DIM", "--border": "BORDER", "--border-dim": "BDIM", "--track": "TRACK"}
OV_LIVE = ("live", "paused")


def ov_sheet(width: int = 1200, height: int = 760, lang: str = "en", root_vars: dict[str, str] | None = None) -> css_cascade.Sheet:
    return css_cascade.Sheet(THEME_CSS["overseer"], root_vars or OV_VARS, width, height, page_lang=lang)


def ov_screen(status: str = "live", plate: str | None = None, variant: str = "pip") -> list[css_cascade.Node]:
    """The page down to #screen as app.js leaves it in a link state, in a colour (html's data-variant, the variant's id, which
    applyTheme writes): is-stale unless live or paused (renderChrome), data-plate only then (renderOverseerHead)."""
    return [css_node("html", data_theme="overseer", data_variant=variant), css_node("body"),
            css_node("div#screen.nm-screen" + ("" if status in OV_LIVE else ".is-stale"), **({"data_plate": plate} if plate else {}))]


def ov_lamp_path(status: str, plate: str | None = None, held: bool = False) -> list[css_cascade.Node]:
    """The LINK lamp's element (#uplink-dot) in a link state: #uplink as renderChrome marks it (data-status, and is-down while
    the link is not live: paused too), the dot is-off then; and data-held while the usage guard holds on a limit (#130, as
    renderOverseerHead marks it)."""
    down = "" if status == "live" else ".is-down"
    return ov_screen(status, plate) + [css_node("div.nm-content"), css_node("header.nm-bar"), css_node("div.nm-bar-r"),
                                       css_node("span#uplink.nm-uplink" + down, data_status=status, **({"data_held": ""} if held else {})),
                                       css_node("i#uplink-dot.nm-alive" + (".is-off" if down else ""))]


def ov_lamp(sheet: css_cascade.Sheet, status: str, plate: str | None = None, held: bool = False) -> dict[str, str | None]:
    """The LINK lamp (#uplink-dot's ::after) in a link state, its shape and colour (ov_lamp_path)."""
    path = ov_lamp_path(status, plate, held)
    return {prop: sheet.value(path, prop, "::after") for prop in ("background", "border-width", "border-style", "border-color", "inset")}


def test_overseers_lamp_takes_each_link_states_shape() -> None:
    """#80 (review B1, B2, D5; DESIGN_NOTES 3.7): the LINK lamp, 9 px across in the frame's ring in every state. Live, a disc in
    ok, or in warn or alert with the reading's plate; paused, the same disc with a 2 px gap down its middle, in the colour live
    would have (paused is "is-down" too, and keeps every colour); stale, no sign-in and reading, the hollow ring in stale;
    no link (and the page's own lost link, data-status offline) the ring with a bar across its lower half; rate limited a 1 px
    ring, its lower half lit. Nothing else in the sheet may draw over the state's own shape."""
    sheet = ov_sheet()
    frame_ring = {"border-width": "1px", "border-style": "solid", "border-color": "#090909", "inset": "7.5px"}
    ring = {"background": "transparent", "border-width": "2px", "border-style": "solid", "border-color": "STALE", "inset": "7.5px"}
    split = "linear-gradient(90deg, {0} 0 calc(50% - 1px), transparent 0 calc(50% + 1px), {0} 0)"
    for plate, lit in (("none", "OK"), ("warning", "WARN"), ("critical", "ALERT")):
        assert ov_lamp(sheet, "live", plate) == {"background": lit, **frame_ring}, plate
        assert ov_lamp(sheet, "paused", plate) == {"background": split.format(lit), **frame_ring}, plate
    for status in ("stale", "no_credentials", "loading"):
        assert ov_lamp(sheet, status) == ring, status
    assert ov_lamp(sheet, "offline") == {**ring, "background": "linear-gradient(transparent 50%, STALE 50% 80%, transparent 80%)"}
    assert ov_lamp(sheet, "rate_limited") == {**ring, "border-width": "1px", "background": "linear-gradient(transparent 50%, STALE 50%)"}


from usage_monitor.render.skins.overseer import look as overseer_look  # noqa: E402  (HELD: the widgets' lamp on a hold)

OV_LINK_STATES = ("live", "paused", "stale", "offline", "rate_limited", "no_credentials", "loading")


def test_overseers_lamp_is_at_half_while_the_guard_holds() -> None:
    """#130 (DESIGN_NOTES 3.8: every lamp marks a hold by keeping its colour at half its opacity): with #uplink[data-held], which
    renderOverseerHead writes while the usage guard holds on a limit, a live or paused LINK lamp is laid at the widgets' own half
    (the skin's look.HELD), in each plate's colour, its shape and colour as without the hold; the ring it sits in, on the metal,
    stays at full. Only a live or paused lamp dims: a lamp that is not live keeps its stale look, at full, whatever #uplink
    carries. Without the mark every lamp is at full, so the lamp is at full again when the hold ends."""
    sheet = ov_sheet()
    for status in OV_LINK_STATES:
        for plate in ("none", "warning", "critical") if status in OV_LIVE else (None,):
            for held in (False, True):
                where = (status, plate, held)
                path = ov_lamp_path(status, plate, held)
                lit = sheet.value(path, "opacity", "::after")
                if held and status in OV_LIVE:
                    assert lit is not None and float(lit) == overseer_look.HELD == 0.5, where
                else:
                    assert lit is None, where
                assert ov_lamp(sheet, status, plate, held) == ov_lamp(sheet, status, plate), where
                assert sheet.value(path, "opacity") is None and sheet.value(path, "opacity", "::before") is None, where


AGE_LOOKS = [("nostromo", None), ("night_city", "blackwall"), ("night_city", "edgerun"), ("gates", None), ("starbase", "federation"),
             ("starbase", "empire"), ("starbase", "republic"), ("starbase", "dominion"), ("overseer", "boy"), ("overseer", "pip")]


def test_the_data_age_can_be_read_in_every_look_language_and_window() -> None:
    """#158: every look hides the side panel's health box in a narrow window (up to 1000 px), and some hide the header's data age
    there too, where the bar has no room for it: the age could be read nowhere. Now each look keeps it in the bar, or stands the
    health box's UPDATED row at the end of the tabs (Chris's option 2): the tabs join the nav's own row (.nm-menu is contents),
    the box keeps a width so a longer age never moves the page, and of its rows only UPDATED shows. Where it stands there the
    bar's own age is hidden, so it is never said twice. In a page under 704 px (Windows' larger text size) the age in the bar of
    Nostromo, Federation and Republic pushed REFRESH out of the window: there the row stands at the tabs in English too, and in Gates up to 640 px, whose bar has always dropped the age there. (The guard's plates and the drawn boxes are the header step's,
    tests/browser/page_probe.js.)"""
    row = {"nostromo": [("fr", 1000)], "night_city": [("fr", 800)], "federation": [], "empire": [("en", 800), ("fr", 1000)],
           "republic": [("fr", 1000)], "dominion": [("en", 800), ("fr", 1000)]}
    for theme, variant in AGE_LOOKS:
        beside = row.get(variant if theme == "starbase" else theme, [])
        for lang in ("en", "fr", "es", "tr"):
            upto = max([width for code, width in beside if code == lang or code == "fr" and lang != "en"],
                       default={"nostromo": 703, "starbase": 703, "gates": 640}.get(theme, 0))
            for width in (469, 563, 640, 641, 703, 704, 760, 800, 801, 900, 1000, 1001, 1100, 1101, 1200):
                sheet = css_cascade.Sheet(THEME_CSS[theme], {}, width, 760, page_lang=lang)
                root = [css_node("html", lang=lang, data_theme=theme, **({"data_variant": variant} if variant else {})), css_node("body"),
                        css_node("div#screen.nm-screen"), css_node("div.nm-content")]
                nav = root + [css_node("div.nm-app"), css_node("nav.nm-nav")]
                box = nav + [css_node("div#health.nm-health")]
                rows = [css_cascade.Node("div", "", (name,), index=i) for i, name in enumerate(("nm-kick", "nm-kv", "nm-kv", "nm-kv", "nm-kv"), 1)]
                bar = sheet.value(root + [css_node("header.nm-bar"), css_node("div.nm-bar-r"), css_node("span#data-age")], "display") != "none"
                panel = sheet.value(box, "display") != "none" and sheet.value(box + [rows[2]], "display") != "none"
                where = (theme, variant, lang, width)
                assert bar or panel, where
                at_the_tabs = sheet.value(nav + [css_node("ol#menu.nm-menu")], "display") == "contents"
                assert at_the_tabs == (width <= upto), where
                if at_the_tabs:
                    assert panel and not bar, where
                    assert [sheet.value(box + [r], "display") == "none" for r in rows] == [True, True, False, True, True], where
                    margin = "4px 0 4px auto" if variant == "empire" else "0 0 0 auto"      # Empire's tabs reach 4 px past their row
                    if width < 704:                     # a few px flatter, for a row of its own above a long status line
                        margin = {"empire": "1px 0 0 auto", "republic": "-2px 0 -3px auto"}.get(variant or "", margin)
                    assert (sheet.value(box, "margin"), sheet.value(box, "align-self"), sheet.value(box, "justify-content")) == (margin, "center", "flex-end"), where
                    assert re.fullmatch(r"\d+px", sheet.value(box, "min-width") or ""), where
                    assert sheet.value(box + [rows[2]], "white-space") == "nowrap" and sheet.value(nav, "align-items") == "stretch", where


SB_LINK_STATES = ("live", "paused", "loading", "stale", "offline", "rate_limited", "no_credentials")


@functools.lru_cache(maxsize=None)
def sb_bar_sheet(width: int, lang: str) -> css_cascade.Sheet:
    """Starbase's sheet in a window, of its rules those that name a part of the header (the sheet is long, and sb_bar asks much)."""
    sheet = css_cascade.Sheet(THEME_CSS["starbase"], {}, width, 760, page_lang=lang)
    sheet.rules = [rule for rule in sheet.rules if re.search(r"nm-bar|nm-brand|uplink|guard-mark", " ".join(rule.selectors))]
    return sheet


def sb_bar(variant: str, width: int, lang: str, guard: str = "off", status: str = "live") -> Callable[..., str | None]:
    """Starbase's header as index.html and app.js lay it out (renderChrome, renderGuardMark: #screen's data-guard, the guard's
    plate, #uplink's data-status), asked of the sheet's cascade: a part by its name, a property, and a pseudo-element."""
    sheet = sb_bar_sheet(width, lang)
    link = css_node("span#uplink.nm-uplink" + ("" if status == "live" else ".is-down"), data_status=status)
    bar, right = css_node("header.nm-bar"), css_node("div.nm-bar-r")
    screen = css_node("div#screen.nm-screen" + ("" if status in ("live", "paused") else ".is-stale"), **({} if guard == "off" else {"data_guard": guard}))
    screen.inside = ((css_node("div.nm-content"), bar, right, link),)
    page = [css_node("html", lang=lang, data_theme="starbase", data_variant=variant), css_node("body"), screen, css_node("div.nm-content"), bar]
    parts = {"bar": page, "group": page + [right], "name": page + [css_node("div.nm-brand")], "link": page + [right, link],
             "words": page + [right, link, css_node("span#uplink-text")], "hold": page + [right, css_node("span#guard-mark", data_guard=guard)]}
    return lambda part, prop, pseudo=None: sheet.value(parts[part], prop, pseudo)


def test_republics_name_keeps_its_two_lines_while_the_guard_holds() -> None:
    """#159: while the guard holds beside a link that is not live, Republic's bar has two keys, and up to 736 px wide the name took
    a third line, across the keystone's inner lines, in English and French. #152's first step: the two keys', the short title's
    and the name's letters close up, and the name may stand 8 px from the keys, up to 747 px (the longest hold, 23H 59M). Nothing
    else in English moves: not with the guard off or armed, not beside a live link (whose key the hold takes) or STALE, which
    left the name two lines, and not above 747 px."""
    wide = ("16px", ".16em", ".32em", ".14em", ".14em")
    close = ("8px", ".08em", ".14em", ".06em", ".06em")
    for width in (704, 736, 747, 748, 800):
        for guard in ("off", "armed", "holding"):
            for status in SB_LINK_STATES:
                look = sb_bar("republic", width, "en", guard, status)
                letters = [re.search(r"[\d.]+em", look(part, "letter-spacing", pseudo) or "").group(0)
                           for part, pseudo in (("name", None), ("name", "::before"), ("link", None), ("hold", None))]
                holds = guard == "holding" and status not in ("live", "stale") and width <= 747
                assert (look("bar", "gap"), *letters) == (close if holds else wide), (width, guard, status)
                # English's name, key and plate are laid out as they were
                assert (look("name", "display"), look("name", "grid-template-columns"), look("name", "flex-shrink")) == ("flex", None, "1000")
                assert (look("link", "height"), look("link", "margin-right"), look("link", "line-height"), look("words", "white-space")) == ("20px", None, None, "nowrap")
                assert look("link", "right", "::before") == "7px", (width, guard, status)


def test_republics_bar_gives_way_in_the_rules_order_outside_english() -> None:
    """#159, #152's order in Republic's bar outside English, whatever the guard says: the space before the keys narrows to 8 px; the
    name gives way before the keys (its flex-shrink), to two lines and no third: its floor is CLAUDE USAGE on one line, measured
    91.5 px with the letters it has up to 800 px, 104 up to 1000 and 116.5 above; and only then the link's words take a second
    line, their key growing with them (two lines of 14 px: 28, inside the keystone's inner 32) with 3 px of the gap after it for
    the plate's lean. Under 704 px (Windows' larger text size) the name keeps no floor, so REFRESH has the room."""
    for width, floor in ((563, None), (703, None), (704, 92), (800, 92), (801, 105), (1000, 105), (1001, 117), (1184, 117)):
        for guard in ("off", "armed", "holding"):
            for status in SB_LINK_STATES:
                look, where = sb_bar("republic", width, "fr", guard, status), (width, guard, status)
                assert (look("bar", "gap"), look("name", "flex-shrink"), look("name", "min-width")) == ("8px", "99999", "min-content"), where
                assert look("name", "display") == ("grid" if floor else "flex"), where
                assert look("name", "grid-template-columns") == (f"max-content minmax({floor}px, max-content)" if floor else None), where
                assert look("words", "white-space") == "normal", where
                assert [look("link", prop) for prop in ("height", "min-height", "line-height", "margin-right")] == ["auto", "20px", "14px", "-3px"], where
                # the plate stands where English's does: 3 px of the key's own box at its right, taken back by the margin
                assert look("link", "right", "::before") == "calc(7px + 3px)" and look("link", "left", "::before") == "7px", where
                assert look("link", "padding-right") == ("20px" if status in ("stale", "no_credentials", "loading") else "22px"), where


def test_empires_name_keeps_its_two_lines_beside_the_hold_outside_english() -> None:
    """#159: in Empire outside English the name takes a second line and no third, which stood in the band over it (French, holding,
    at 704 px): its floor is CLAUDE USAGE on one line, measured 113.1 px with the closer letters it has up to 800 px and 128.7
    above. Up to 743 px, while the guard holds beside a link that is not live, the tab's and the link's letters close up, the
    spaces after the tab, before the link and before Refresh narrow from 16 to 8 px (the plate keeps its 8 px from the link), and
    the name goes to its second line before the link's words do. English has none of it."""
    for lang in ("en", "fr"):
        for width in (563, 703, 704, 743, 744, 800, 801, 1184):
            for guard in ("off", "armed", "holding"):
                for status in SB_LINK_STATES:
                    look, where = sb_bar("empire", width, lang, guard, status), (lang, width, guard, status)
                    floor = None if lang == "en" or width < 704 else 114 if width <= 800 else 129
                    assert look("name", "grid-template-columns") == (f"max-content minmax({floor}px, max-content)" if floor else None), where
                    assert look("name", "display") == ("grid" if floor else "flex"), where
                    steps = lang != "en" and width <= 743 and guard == "holding" and status != "live"
                    assert (look("bar", "gap"), look("group", "gap")) == (("8px", "8px") if steps else ("16px", "16px")), where
                    assert look("name", "flex-shrink") == ("99999" if steps else None), where
                    tab = ".08em" if steps else ".16em" if lang != "en" and width <= 800 else ".26em"
                    assert look("name", "letter-spacing", "::before") == tab, where
                    assert look("name", "margin-right", "::before") == ("8px" if steps else None), where
                    assert look("link", "letter-spacing") == (".06em" if steps else ".14em"), where
                    assert look("hold", "margin-left") == ("0" if steps else "-8px"), where


def test_federations_blocks_give_way_to_the_link_while_the_guard_holds() -> None:
    """#159, #152's first step: while the guard holds, the two coloured blocks left of it, peach and rose, shrink before the link's
    words take a second line, which would push the name down, outside English. In English they keep their 89 px."""
    for width in (704, 760, 800, 1184):
        for guard in ("off", "armed", "holding"):
            english, french = (sb_bar("federation", width, lang, guard) for lang in ("en", "fr"))
            assert english("group", "flex-shrink", "::before") is None, (width, guard)
            assert french("group", "flex-shrink", "::before") == ("99999" if guard == "holding" else None), (width, guard)
            assert english("group", "flex", "::before") == french("group", "flex", "::before") == ("0 0 89px" if guard == "holding" else "523 1 0"), (width, guard)
        assert sb_bar("federation", width, "fr", "holding")("group", "min-width", "::before") == "0", width


def test_overseers_header_gives_way_in_the_rules_order_outside_english() -> None:
    """#160, #152's order in Overseer's header outside English: LINK's words never wrapped (their column was max-content, and the
    right-hand group flex: none), so words longer than their room pushed REFRESH out of the window. Now the bare metal round the
    gauges goes first, down to 12 px at each side of them, then from 1101 px the 12 px between them (half in each one's column,
    84 px down to 72); then the LINK screen narrows, never under its longest word, and its words take a second line of 15 px (two
    stand inside its 32 px). The labels, DATA AGE and REFRESH keep their width, and beside LIVE the thumb its 24 px. The metal's
    marks keep their place. English has none of it."""
    def parts(lang: str, width: int, status: str) -> Callable[..., str | None]:
        sheet = ov_sheet(width, lang=lang)
        bar = ov_screen(status) + [css_node("div.nm-content"), css_node("header.nm-bar")]
        right = bar + [css_node("div.nm-bar-r")]
        link = right + [css_node("span#uplink.nm-uplink", data_status=status)]
        where = {"metal": bar + [css_node("div.nm-gap")], "gauge": bar + [css_node("div.nm-gap"), css_node("span")], "group": right, "link": link,
                 "words": link + [css_node("span#uplink-text")], "label": right + [css_node("span.nm-lbl", data_lbl="age")],
                 "age": right + [css_node("span#data-age")], "refresh": right + [css_node("button#refresh.nm-refresh")]}
        return lambda part, prop, pseudo=None: sheet.value(where[part], prop, pseudo)

    for width in (704, 800, 1001, 1100, 1101, 1184):
        for status in ("live", "paused", "offline"):
            english, french = parts("en", width, status), parts("fr", width, status)
            assert (english("metal", "min-width"), english("metal", "margin"), english("gauge", "width")) == ("0", None, "72px"), width
            assert (english("group", "flex"), english("link", "white-space"), english("words", "line-height")) == ("none", "nowrap", None), width
            assert english("words", "grid-template-columns") == "max-content minmax(18px, 1fr)", width
            assert (french("metal", "min-width"), french("metal", "margin")) == ("min-content", "0 -8px"), width
            # the box reaches 8 px further at each side, so its marks are drawn 8 px less past it: where they were
            assert [english("metal", side, "::before") for side in ("left", "right")] == ["-60px", "-20px"], width
            assert [french("metal", side, "::before") for side in ("left", "right")] == ["-52px", "-12px"], width
            column = (french("metal", "gap"), french("gauge", "flex"), french("gauge", "width"), french("gauge", "min-width"))
            assert column == (("0", "0 1 84px", "auto", "72px") if width >= 1101 else ("0", None, "72px", None)), width
            assert (french("group", "flex"), french("group", "min-width"), french("link", "white-space")) == ("0 1 auto", "min-content", "normal"), width
            assert [french(part, "flex") for part in ("label", "age", "refresh")] == ["none"] * 3 and french("link", "flex") is None, width
            room = "24px" if status == "live" else "18px"
            assert french("words", "grid-template-columns") == f"minmax(min-content, max-content) minmax({room}, 1fr)", (width, status)
            assert french("words", "line-height") == "15px", width


def test_overseers_old_cards_draw_their_charts_in_the_stale_grey() -> None:
    """#80 (review B5; DESIGN_NOTES 12): on a page whose readings are not live, the limit cards are grey, their charts too:
    the --chart-* colours the charts draw with are pointed at the grey again on those cards (a custom property is inherited
    as it was worked out on .nm-screen, so re-pointing --accent alone leaves them live, as Starbase's stale cards found). A
    live page's cards, and a card of what the PC counted on a stale page, keep the live colours."""
    def card(status: str, grid: str, **card_attrs: str) -> list[css_cascade.Node]:
        return ov_screen(status) + [css_node("div.nm-content"), css_node("div.nm-app"), css_node("main#main.nm-main"),
                                    css_node("div." + grid), css_node("section.nm-card", **card_attrs), css_node("div.nm-card-in"),
                                    css_node("div.nm-chart-host")]
    sheet = ov_sheet()
    grey = {"--chart-mark": "STALE", "--chart-mark-2": "STALE", "--chart-hot": "STALE", "--chart-line": "STALE", "--chart-text": "STALE",
            "--chart-text-strong": "STALE", "--chart-limit": "STALE", "--chart-track": "color-mix(in srgb, STALE 12%, #000)",
            "--chart-grid": "color-mix(in srgb, STALE 55%, #000)"}
    live = {"--chart-mark": "ACCENT", "--chart-mark-2": "BDIM", "--chart-hot": "BRIGHT", "--chart-line": "ACCENT", "--chart-text": "DIM",
            "--chart-text-strong": "BRIGHT", "--chart-limit": "ALERT", "--chart-track": "TRACK", "--chart-grid": "BDIM"}
    for path in (card("stale", "nm-pgrid", data_limit="session"), card("offline", "nm-grid", data_card="limit-weekly")):
        assert {name: sheet.value(path, name) for name in grey} == grey
    for path in (card("live", "nm-pgrid", data_limit="session"), card("stale", "nm-grid", data_card="cost")):
        assert {name: sheet.value(path, name) for name in live} == live


def test_overseers_health_screens_keep_their_collars_and_give_way_outside_english() -> None:
    """#80 (review B4, B7): a DATA HEALTH screen's collar, soot and mud are drawn round it (frame.css: the cell's ::before and
    ::after, outside its box), so nothing clips the cell. Outside English the printed labels wrap over their screens at every
    width, and a cell that still finds no room before the knob gives way as a whole: the row wraps and its second line lies
    under the case, 40 px below the footer's 58, each cell as tall as the row so the first line stands where one line did.
    English keeps its one row as approved."""
    def cell(lang: str) -> list[css_cascade.Node]:
        return [css_node("html", lang=lang), css_node("body"), css_node("div#screen.nm-screen"), css_node("div.nm-content"),
                css_node("div.nm-app"), css_node("nav.nm-nav"), css_node("div#health.nm-health"), css_node("div.nm-kv")]
    english, french = ov_sheet(lang="en"), ov_sheet(lang="fr")
    screen = cell("en") + [css_node("b")]
    assert english.value(screen, "overflow") is None and english.value(screen, "content", "::before") == '""'
    assert english.value(screen, "content", "::after") == '""'
    assert english.value(cell("en")[:-1], "flex-wrap") is None and english.value(cell("en"), "min-width") == "max-content"
    row = cell("fr")[:-1]
    assert (french.value(row, "flex-wrap"), french.value(row, "align-content"), french.value(row, "row-gap"), french.value(row, "height")) == (
        "wrap", "flex-start", "40px", "58px")
    assert (french.value(cell("fr"), "min-width"), french.value(cell("fr"), "height"), french.value(cell("fr"), "justify-content")) == (
        "min-content", "58px", "center")
    assert french.value(cell("fr") + [css_node("span")], "white-space") == "normal"
    # #153: a screen is never narrower than its collar's two end pieces, and the cells stand 4 px apart to give it the room
    assert (french.value(cell("fr") + [css_node("b")], "min-width"), french.value(row, "column-gap")) == ("66px", "4px")
    assert (english.value(screen, "min-width"), english.value(cell("en")[:-1], "column-gap")) == (None, None)


def test_overseers_error_line_reads_at_4_5_to_1_in_every_colour() -> None:
    """#80 (review B6; DESIGN_NOTES 3.6): small words in warn fall under 4.5:1 on two screens, so a status line that says an
    error is in the screen's bright words, 4.5:1 or more on screen_hi in all five colours, and warn marks it as a rule beside
    it (as .nm-err and .nm-error do), not in its letters."""
    for variant in OVERSEER_THEME.variants:
        tokens = themes.css_variables(OVERSEER_THEME, variant)
        sheet = ov_sheet(root_vars=tokens)
        line = ov_screen() + [css_node("div.nm-content"), css_node("div.nm-app"), css_node("main#main.nm-main"),
                              css_node("p.nm-status.is-err")]
        said = sheet.value(line, "color")
        assert colour.contrast_ratio(said, tokens["--screen-hi"]) >= 4.5, (variant.id, said)
        assert sheet.value(line, "border-left") == f"2px solid {tokens['--warn']}", variant.id


def test_overseers_limits_facts_are_in_capitals() -> None:
    """#80 (review D2; guide 3.3): on Limits a card's facts, labels and status words, are in capitals as every label of the
    look is, beside the page's own capitals; the usage service's own words for a locked limit (marked .nm-data in Overseer)
    keep their case, and a facts grid on another page keeps its own."""
    sheet = ov_sheet()
    def fact(*leaf: css_cascade.Node, limit: bool = True) -> list[css_cascade.Node]:
        card = css_node("section.nm-card", **({"data_limit": "session"} if limit else {"data_card": "about"}))
        return ov_screen() + [css_node("main#main.nm-main"), css_node("div.nm-pgrid"), card, css_node("div.nm-card-in"),
                              css_node("div.nm-kv-grid"), css_node("div.nm-kv"), *leaf]
    assert sheet.value(fact(css_node("span")), "text-transform") == "uppercase"
    assert sheet.value(fact(css_node("b")), "text-transform") == "uppercase"
    assert sheet.value(fact(css_node("b.nm-data")), "text-transform") is None
    assert sheet.value(fact(css_node("span"), limit=False), "text-transform") is None
    assert 'rows.push([tLine("limits.fact.label.locked"), limit.locked_reason, null, null, overseerLook() ? "nm-data" : null]);' in APP


def test_overseers_tall_window_cap_holds_wherever_the_overview_has_three_columns() -> None:
    """#80 (review D3): a tall window does not hand its height to the Overview's cards wherever they stand in three columns,
    from 1001 px wide: the grid stops at 640 px, as tall as the figures' between 760 and 915 px tall; at 1000 px and under
    the cards are one column and the grid is not capped."""
    grid = ov_screen() + [css_node("div.nm-content"), css_node("div.nm-app"), css_node("main#main.nm-main"), css_node("div.nm-grid")]
    for width in (1001, 1044, 1060, 1099, 1184, 1920):
        assert ov_sheet(width, 1340).value(grid, "max-height") == "640px", width
        assert ov_sheet(width, 800).value(grid, "max-height") == "calc(100vh - 275px)", width
    assert ov_sheet(1000, 1340).value(grid, "max-height") == "none"


def ov_screens(status: str = "live", **cell: str) -> dict[str, list[css_cascade.Node]]:
    """Overseer's screens as index.html and app.js lay them out, in a link state: the big screen (.nm-app), a header gauge
    (renderOverseerHead), LINK, DATA AGE, and a DATA HEALTH cell (renderHealth: LINK's, the box's second child after its title),
    the cell with ``cell``'s attributes."""
    page = ov_screen(status) + [css_node("div.nm-content")]
    right = page + [css_node("header.nm-bar"), css_node("div.nm-bar-r")]
    return {"main": page + [css_node("div.nm-app")],
            "gauge": page + [css_node("header.nm-bar"), css_node("div.nm-gap"), css_node("span"), css_node("b.nm-gauge")],
            "link": right + [css_node("span#uplink.nm-uplink", data_status=status)],
            "age": right + [css_node("span#data-age")],
            "cell": page + [css_node("div.nm-app"), css_node("nav.nm-nav"), css_node("div#health.nm-health"),
                            css_cascade.Node("div", classes=("nm-kv",), index=2), css_node("b", **cell)]}


def ov_layers(sheet: css_cascade.Sheet, path: list[css_cascade.Node]) -> list[str]:
    """An element's background as its layers, its var()s worked out: the pictures, then the colour under them."""
    value, layers, depth, start = sheet.value(path, "background") or "", [], 0, 0
    for i, ch in enumerate(value):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            layers.append(value[start:i].strip())
            start = i + 1
    return layers + [value[start:].strip()]


def test_overseers_screens_each_fade_over_their_own_height() -> None:
    """#133 (DESIGN_NOTES 5 and 6, recipe T3: a screen fades to black over 0.11 of its height), asked of the cascade in the
    default window and a bigger one. The big screen's fade follows the window, clamp(40px, (100vh - 170px) * .11, 96px), and
    its own rule draws it: its four 14 px corners (the bites, transparent 13.5px), the light, the fade across and down, the
    grain, its 8 px scan lines and the plateau, in the screens' hue. The shared rule for the small screens weighs as much as
    the id in its list (#data-age), so the big screen is not in that list: there the shared rule beat the big screen's own, and
    the big screen took a small screen's fade (2.9 px, nearly all under its collar's metal) and lost its corners. The small
    screens keep the fade of their own heights (the gauges 48 px, LINK and DATA AGE 26, the health cells 22) and scan lines 2 px
    apart, the health cells too, which sit in the big screen and took its 8. The shared rule keeps its weight, so a pending
    health cell keeps its texture (the placeholders' rule would make it a flat track block); a screen that is not live keeps the
    stale plateau, and the big screen stays live on a stale page. #81 (option B on the dashboard's case): the opening's big
    screen, which stands on the main screen's box, is drawn by the main screen's own rule, the same glass layer for layer, so
    nothing of it changes at the hand-over; the opening's small screen keeps the shared fade of its own height (overseer.js
    sets its --ov-h)."""
    fade = "clamp(40px, (100vh - 170px) * .11, 96px)"
    plateau, stale = "PLATEAU", "color-mix(in srgb, STALE 18%, #000)"
    scan = "repeating-linear-gradient(rgb(0 0 0 / .18) 0 calc(2 * .35px), transparent calc(2 * .35px) calc(2 * 1px)) padding-box"
    for width, height in ((1184, 741), (1440, 900)):
        sheet = ov_sheet(width, height, root_vars={**OV_VARS, "--screen-plateau": plateau})
        live = ov_screens()
        main = ov_layers(sheet, live["main"])
        assert sheet.value(live["main"], "--ov-fade") == fade, (width, sheet.value(live["main"], "--ov-fade"))
        assert (sheet.value(live["main"], "--ov-hue"), sheet.value(live["main"], "--ov-plateau")) == ("TEXT", plateau)
        assert len(main) == 10 and [layer for layer in main if "transparent 13.5px" in layer] == main[:4], main
        assert f"calc({fade} * .25)" in main[5] and f"calc({fade} * .25)" in main[6] and main[-1] == plateau
        assert main[-2] == "repeating-linear-gradient(rgb(0 0 0 / .18) 0 2.8px, transparent 2.8px 8px) padding-box"
        for name, tall in (("gauge", 48), ("link", 26), ("age", 26), ("cell", 22)):
            layers = ov_layers(sheet, live[name])
            assert sheet.value(live[name], "--ov-fade") == f"calc({tall} * .11px)", name
            assert len(layers) == 6 and f"calc(calc({tall} * .11px) * .25)" in layers[1], (name, layers)
            assert layers[-2] == scan and layers[-1] == plateau, (name, layers[-2:])
            assert (sheet.value(live[name], "--ov-hue"), sheet.value(live[name], "--ov-plateau")) == ("TEXT", plateau), name
        pending = ov_screens(data_pending="")["cell"]
        assert ov_layers(sheet, pending) == ov_layers(sheet, live["cell"])
        old = ov_screens("stale")
        for name in ("gauge", "link", "age", "cell"):
            grey = ov_layers(sheet, old[name])
            assert (sheet.value(old[name], "--ov-hue"), sheet.value(old[name], "--ov-plateau")) == ("STALE", stale), name
            assert "STALE 6%" in grey[0] and grey[1:-1] == ov_layers(sheet, live[name])[1:-1] and grey[-1] == stale, (name, grey)
        assert ov_layers(sheet, old["main"]) == main
        big = ov_screen() + [css_node("div.ov-boot.is-on"), css_node("div.ov-b-lip.ov-b-big"), css_node("div.ov-b-scr")]
        assert sheet.value(big, "--ov-fade") == fade and ov_layers(sheet, big) == main, ov_layers(sheet, big)
        small = ov_screen() + [css_node("div.ov-boot.is-on"), css_node("div.ov-b-band"), css_node("div.ov-b-lip.ov-b-log"),
                               css_node("div.ov-b-scr")]
        assert sheet.declared(small, len(small) - 1).get("--ov-fade") == "calc(var(--ov-h, 26) * .11px)"
        assert len(ov_layers(sheet, small)) == 6 and ov_layers(sheet, small)[-1] == plateau


def test_overseers_gauges_bear_no_mark_and_the_plate_keeps_its_trefoil() -> None:
    """#131 (Chris, 2026-12-23), asked of the cascade: a header gauge's face bears no mark of its reading, as the widget's PEAK
    gauge bears none. A gauge as app.js writes it, live or paused, has no content in its ::before, so no box is drawn there;
    and the page gives it no severity to read (Chris, 2026-12-24: data-sev went with the faint trefoil, so neither app.js nor
    Overseer's sheets and script name it). A critical limit card's plate keeps its trefoil, 10 px in the plate's ink, held or
    not."""
    sheet = ov_sheet(root_vars={**OV_VARS, "--plate-ink": "INK"})
    for status in OV_LIVE:
        gauge = ov_screens(status)["gauge"][:-1] + [css_node("b.nm-gauge")]
        assert sheet.value(gauge, "content", "::before") in (None, "none"), status
    named = {name: read(name) for name in ("app.js", "themes/overseer.css", "themes/overseer.motion.css", "themes/overseer.js")}
    assert [name for name, text in named.items() if "data-sev" in text] == []
    for held in (False, True):
        plate = held_title("overseer", "en", held) + [css_node("span.nm-sev")]
        mark = sheet.declared(plate, len(plate) - 1, "::before")
        assert (sheet.value(plate, "content", "::before"), mark.get("width"), mark.get("height")) == ('""', "10px", "10px"), held
        assert sheet.value(plate, "background", "::before") == "INK", held
        assert mark.get("mask") == mark.get("-webkit-mask") == "var(--ov-trefoil) center / contain no-repeat", held


def test_overseers_tab_row_ends_in_two_trefoils_where_its_squares_stood() -> None:
    """#138 (Chris, 2026-12-23, his answer to the name and IP check, #84): the dashboard's tab row ends in a small trefoil at
    each end, where a 14 px square outlined in the row's --border stood. It is the CRITICAL plate's own drawing (its mask,
    --ov-trefoil, as the plate writes it), 14 x 14 and filled in --border, in every colour; what places it is the square's (its
    box, flex none, centred on the row) and it has no border, so nothing else in the row moves. Under a contrast theme it is
    drawn in the system's text colour, as the square's outline was, and in a window 800 px wide or less neither shows, as
    before. The sub-tabs (#126) draw no mark, and the plate keeps its own."""
    plate = held_title("overseer", "en", False) + [css_node("span.nm-sev")]
    for variant in OVERSEER_THEME.variants:
        tokens = themes.css_variables(OVERSEER_THEME, variant)
        menu = [css_node("html", data_theme="overseer", data_variant=variant.id), css_node("body"), css_node("div#screen.nm-screen"),
                css_node("div.nm-content"), css_node("div.nm-app"), css_node("nav.nm-nav"), css_node("ol#menu.nm-menu")]
        subtab = menu[:4] + [css_node("main#main.nm-main"), css_node("div.nm-head"), css_node("div.nm-subtabs"),
                             css_node("button.on", role="tab")]
        sheet = ov_sheet(root_vars=tokens)
        trefoil = sheet.declared(plate, len(plate) - 1, "::before")["mask"]
        assert trefoil == "var(--ov-trefoil) center / contain no-repeat"
        for pseudo in ("::before", "::after"):
            end = sheet.declared(menu, len(menu) - 1, pseudo)
            assert sheet.value(menu, "content", pseudo) == '""', (variant.id, pseudo)
            assert [end.get(prop) for prop in ("width", "height", "flex", "align-self")] == ["14px", "14px", "none", "center"], variant.id
            assert end.get("mask") == end.get("-webkit-mask") == trefoil, (variant.id, pseudo)
            assert sheet.value(menu, "background", pseudo) == tokens["--border"], (variant.id, pseudo)
            assert not [prop for prop in end if prop.startswith("border")], (variant.id, pseudo, end)
            assert sheet.value(menu, "display", pseudo) is None, (variant.id, pseudo)
            for width, height in ((800, 600), (704, 441)):
                assert ov_sheet(width, height, root_vars=tokens).value(menu, "display", pseudo) == "none", (variant.id, width)
            contrast = css_cascade.Sheet(THEME_CSS["overseer"], tokens, 1200, 760, {"forced-colors": "active"})
            assert contrast.value(menu, "background", pseudo) == "CanvasText", (variant.id, pseudo)
            assert contrast.value(menu, "forced-color-adjust", pseudo) == "none", (variant.id, pseudo)
            for row in (subtab, subtab[:-1]):
                assert "--ov-trefoil" not in str(sheet.declared(row, len(row) - 1, pseudo)), (variant.id, pseudo)


OV_STATUS_WORDS = {"live": "LIVE", "paused": "PAUSED", "stale": "STALE", "offline": "NO LINK", "rate_limited": "WAIT",
                   "no_credentials": "NO SIGN-IN", "loading": "READING"}


@ui_only
def test_overseers_header_follows_each_link_state(checks: dict[str, Any]) -> None:
    """#80 (review T1, N2): renderChrome in each link state, in Overseer. The LINK screen and the health box's LINK cell say
    the widget's one word for the state (the page's own lost link is no link, its word in both places, in French too);
    #uplink carries the state in data-status and is "is-down" unless live; #screen is stale (grey) unless live or paused,
    and carries data-plate only while the readings are live or paused; the gauges carry no attribute but their class and
    style (the needle's turn) in any state, though the session's reading is at a warning (#131, Chris 2026-12-24: a gauge
    marks no severity). The look's leaving takes the header's parts, the plate and the fainter letter's marks away."""
    for code, word in OV_STATUS_WORDS.items():
        assert ENGLISH_CATALOG[f"widget.overseer.status.{code}"] == word
    got = checks["overseerHooks"]
    for code in ("live", "paused", "stale", "offline", "rate_limited", "no_credentials", "loading", "lost"):
        status = "offline" if code == "lost" else code
        live = code in OV_LIVE
        assert got["states"][code] == [OV_STATUS_WORDS[status], status, "nm-uplink" + ("" if code == "live" else " is-down"), not live,
                                       "critical" if live else None, OV_STATUS_WORDS[status], [[], [], []]], code
    french = json.loads((WEBUI / "i18n" / "fr.json").read_text(encoding="utf-8"))
    lost = got["words"]["fr"]["lost"]
    assert lost[0] == lost[5] == french["widget.overseer.status.offline"] and lost[1] == "offline"
    assert got["gone"] == {"made": 0, "plate": None, "health": False}


@ui_only
def test_overseers_plate_takes_the_worst_of_every_limit(checks: dict[str, Any]) -> None:
    """#80 (review B3; DESIGN_NOTES 3.7: no lamp disagrees with another lamp or with the plates): the plate that lights the
    lamp and lets the thumb stand is the worst severity of every limit, as the Limits page and the widget's plate read them,
    not only the three the gauges show: a second scoped limit at a warning or critical sets it, paused too, while the
    gauges show their own three readings. With every limit normal, or none, it is "none"."""
    worst = checks["overseerHooks"]["worst"]
    assert [worst[name][4] for name in ("normal", "secondWarning", "secondCritical", "pausedSecondCritical", "none")] == [
        "none", "warning", "critical", "critical", "none"]
    assert all(worst[name][6] == [[], [], []] for name in ("normal", "secondWarning", "secondCritical", "pausedSecondCritical"))
    assert worst["none"][6] == [[], []]


@ui_only
def test_overseers_header_keeps_three_places_before_the_first_reading(checks: dict[str, Any]) -> None:
    """#80 (review N5): before the first reading the gauges' row holds three empty gauges (the session, the week and a
    scoped limit's place), so the centred row does not move when the reading comes; the link reads loading."""
    first = checks["overseerHooks"]["first"]
    assert first[:2] == [OV_STATUS_WORDS["loading"], "loading"] and first[6] == [[], [], []]


OV_UPRIGHT = {"x1": "32", "y1": "28", "x2": "32", "y2": "9"}      # the needle, from the hub to r-4, before it is turned


@ui_only
def test_overseers_needles_turn_in_place_to_a_new_reading(checks: dict[str, Any]) -> None:
    """#127 (T2, T3; the guide's 7: a change in value moves the needle to its new position over 240 ms): the needle is drawn
    upright and turned by its gauge's --ov-a, the reading's angle to a tenth of a degree (DESIGN_NOTES 7; just under 50 % is
    0.0, not -0.0). renderChrome writes the gauges' row again only when its shape changes, the markup less --ov-a (a needle
    that comes or goes, a caption, a gauge more or less); a new reading, and readings gone stale, are written in place on the
    same gauges, so the sheet turns the same needle (the harness's row makes its gauges from the markup it is given and counts
    its writes, and each gauge its style writes). Every gauge is held to it, not only the session's: the week's and the scoped
    limit's each turn in place as their readings take a severity, change it and drop it, alone, two together and all three at
    once (week, both, all, scoped), and no gauge carries an attribute but its class and style in any step (#131, Chris
    2026-12-24: a gauge marks no severity). A reading past the scale's end, or a change under a tenth of a degree, writes
    nothing; a row that has not one gauge a slot is written again whatever its data-sig says. After every step the gauges and
    captions are what a fresh page draws for the same state in one write, in English and in the pseudo-locale (long captions,
    no fainter letter). The look's leaving takes the row, and its return writes a new one, every needle at its reading."""
    needle = checks["overseerHooks"]["needle"]
    steps = needle["steps"]
    expected = {  # step: (the row's writes so far, each gauge's --ov-a, its style writes so far)
        "s0": (1, [None, None, None], [0, 0, 0]),
        "s1": (2, ["-27.0deg", "-81.0deg", "-118.8deg"], [0, 0, 0]),
        "s2": (2, ["27.0deg", "-67.5deg", "-118.8deg"], [1, 1, 0]),
        "s3": (2, ["59.4deg", "-67.5deg", "-118.8deg"], [2, 1, 0]),
        "s4": (2, ["121.5deg", "-67.5deg", "-118.8deg"], [3, 1, 0]),
        "s5": (2, ["121.5deg", "-67.5deg", "-118.8deg"], [3, 1, 0]),
        "week": (2, ["121.5deg", "81.0deg", "-118.8deg"], [3, 2, 0]),
        "both": (2, ["121.5deg", "124.2deg", "94.5deg"], [3, 3, 1]),
        "all": (2, ["-27.0deg", "-67.5deg", "124.2deg"], [4, 4, 2]),
        "scoped": (2, ["-27.0deg", "-67.5deg", "0.0deg"], [4, 4, 3]),
        "s6": (3, ["-27.0deg", "-81.0deg", "-27.0deg"], [0, 0, 0]),
        "s7": (4, [None, "-81.0deg", "-27.0deg"], [0, 0, 0]),
        "over": (5, ["135.0deg", "-81.0deg", "-27.0deg"], [0, 0, 0]),
        "further": (5, ["135.0deg", "-81.0deg", "-27.0deg"], [0, 0, 0]),
        "back": (5, ["-27.0deg", "-81.0deg", "-27.0deg"], [1, 0, 0]),
        "hair": (5, ["-27.0deg", "-81.0deg", "-27.0deg"], [1, 0, 0]),
        "two": (6, ["-27.0deg", "-81.0deg"], [0, 0]),
        "lost": (8, ["-27.0deg", "-81.0deg"], [0, 0]),      # its gauges written over (7), then the row again
        "s8": (1, ["27.0deg", "-67.5deg", "-118.8deg"], [0, 0, 0]),
    }
    assert list(steps) == list(expected)

    def holds(name: str, got: dict[str, Any], drawn: dict[str, Any]) -> None:
        writes, turns, style_writes = expected[name]
        assert (got["writes"], [g["turn"] for g in got["gauges"]], got["styleWrites"]) == (writes, turns, style_writes), name
        for gauge in got["gauges"]:          # a needle is the upright line and has a turn; a gauge with no needle has none
            assert gauge["needle"] in (OV_UPRIGHT, None) and (gauge["needle"] is None) == (gauge["turn"] is None), name
            assert gauge["classes"] == ["nm-gauge"] and gauge["marks"] == [], name
        assert drawn["writes"] == 1 and (drawn["gauges"], drawn["captions"]) == (got["gauges"], got["captions"]), name

    for name in expected:
        holds(name, steps[name], needle["fresh"][name])
    assert [caption for caption, _ in steps["s6"]["captions"]] == ["5H", "7D", "OPUS 7D"]
    assert steps["s1"]["captions"][2] == ["FABLE 7D", {"data-ov-fade": "fable-7d"}]
    assert steps["s8"]["left"] == [0, None]
    for name in ("s0", "s1", "s2", "s3"):
        holds(name, needle["pseudo"][name], needle["pseudoFresh"][name])
        assert all(caption.startswith("[") and attrs == {} for caption, attrs in needle["pseudo"][name]["captions"]), name
    assert needle["turns"] == {"-5": "-135.0deg", "0": "-135.0deg", "25": "-67.5deg", "49.99": "0.0deg", "50": "0.0deg",
                               "50.01": "0.0deg", "75": "67.5deg", "100": "135.0deg", "104": "135.0deg"}
    line = '<line class="ov-g-needle" x1="32" y1="28" x2="32" y2="9"/>'
    drawing = needle["drawing"]
    assert drawing["reading"].count(line) == 1 and drawing["reading"].replace(line, "") == drawing["none"]
    assert "ov-g-needle" not in drawing["none"]


@ui_only
def test_overseers_needles_rise_with_the_entrance_that_opens_the_dashboard(checks: dict[str, Any]) -> None:
    """#127 (T5; Chris, 2026-12-22: a power-on rise): the entrance that opens the dashboard raises the header's needles from 0.
    playEnterIfDue marks each gauge that has a needle fx-rise (overseer.motion.css's ovx-rise) when that entrance starts, and a
    440 ms timer takes the mark away. That entrance is the first the page decides, or one parked under an opening (a theme
    switch into Overseer that plays it): its needles rise at the hand-over, mon:boot-done, which the one listener
    watchOverseerRise adds (init calls it) hears, and not before. A page switch, a switch into Overseer whose opening was
    seen, an opening's end with no rise waiting, an entrance with no theme script to play it, reduced motion (the setting or
    the system's, at the start or switched on during the opening) and another theme during the opening mark nothing; the
    opening counts even where reduced motion plays no entrance, so the next entrance is not it. A gauge with no reading has no
    needle and does not rise, and a reading that comes after the entrance stands at its reading. A window hidden when the page
    opens rises when it is shown. Readings that are not live rise too (in the stale grey, to the last reading). While the
    needles rise, a new reading waits and turns its needle when the mark goes; a row written again while they rise has no
    marks."""
    rise = checks["overseerHooks"]["rise"]
    still = [False, False, False]
    up = [False, True, True]                                   # the session's gauge has no reading, the other two have one

    def snap(rising: list[bool] | None, timers: list[int], due: bool = False, entered: list[str] | None = None) -> dict[str, Any]:
        return {"entered": entered if entered is not None else ["overseer:overview"], "rising": rising, "timers": timers, "due": due,
                "opened": True}

    assert rise["listeners"] == {"mon:boot-done": 1}
    assert "watchOverseerRise();" in function_body(APP_CODE, "init")
    assert rise["first"] == {"at": snap(up, [440]), "fired": [440], "after": still}
    assert rise["pageSwitch"] == rise["strayDone"] == snap(still, [], entered=["overseer:overview", "overseer:limits"])
    for how in ("setting", "system"):
        assert rise[f"reduced_{how}"] == {"at": snap(still, [], entered=[]), "next": snap(still, [], entered=["overseer:limits"])}, how
    assert rise["parked"] == {"parked": snap(still, [], due=True), "handover": snap(up, [440])}
    assert rise["parkedReduced"] == snap(still, [])
    assert rise["parkedLeft"] == {"left": snap(still, []), "gone": snap(None, []), "back": snap(still, [])}
    switched = ["nostromo:overview", "overseer:overview"]
    assert rise["switchSeen"] == {"at": snap(still, [], entered=switched), "handover": snap(still, [], entered=switched)}
    assert rise["switchDue"] == {"at": snap(still, [], due=True, entered=switched), "handover": snap(up, [440], entered=switched)}
    assert rise["stale"] == snap(up, [440])
    assert rise["noReading"] == {"at": snap([False, False], []), "then": snap(still, [])}
    held = rise["heldTurn"]
    first = [["-27.0deg", 0], ["-81.0deg", 0], ["-118.8deg", 0]]
    assert held["at"] == held["during"] == {"rising": [True, True, True], "gauges": first}
    assert held["fired"] == [440] and held["after"] == {"rising": still, "gauges": [["27.0deg", 1], ["-81.0deg", 0], ["-118.8deg", 0]]}
    assert rise["rewriteDuringRise"] == {"during": snap(still, [440]), "fired": [440], "after": still}
    assert rise["hidden"] == {"hidden": {**snap(still, [], entered=[]), "opened": False}, "shown": snap(up, [440])}
    assert rise["noEngine"] == snap(still, [], entered=[])


@ui_only
def test_overseers_gauge_is_drawn_again_whole_when_its_needle_ends_a_move(checks: dict[str, Any]) -> None:
    """#148 (its review): at 100 % display scaling the parts of a gauge's screen drawn while its needle moved kept a faint seam
    and brighter tick edges once it stopped (after the rise 30 px, after a turn 107 px, by up to 36 levels), until something
    else drew the gauge. watchOverseerNeedles, which init calls, listens on the document for the end and the cancel of a
    transition and of an animation, one listener each, and each one on a needle toggles fx-redraw on that needle's gauge alone
    (overseer.css draws the gauge again for it: test_motion.py); an event on anything that is not a needle, the gauge itself
    among them, changes nothing (tests/browser/needle_probe.js holds what a browser draws)."""
    redraw = checks["overseerHooks"]["redraw"]
    assert "watchOverseerNeedles();" in function_body(APP_CODE, "init")
    assert redraw["listeners"] == {"transitionend": 1, "transitioncancel": 1, "animationend": 1, "animationcancel": 1}
    assert redraw["needles"] == [True, True, True]
    assert redraw["steps"] == [
        ["turnEnd", [True, False, False]], ["riseEnd", [True, True, False]], ["turnEndAgain", [False, True, False]],
        ["riseCancel", [False, True, True]], ["turnCancel", [False, False, True]], ["gauge", [False, False, True]],
        ["noClass", [False, False, True]], ["none", [False, False, True]]]


@ui_only
def test_overseers_colour_keys_carry_the_colours_names(checks: dict[str, Any]) -> None:
    """#80 (review D1; guide 4.8, 5.5, 5.6 and every approved figure): Overseer's five colour keys carry the colours' names in
    full, BOY, PIP, ROCKET, HOT ROD, TESLA (the theme file's names in capitals; a 92 px key leaves its word 76 px), the chosen
    one marked on; Nostromo's phosphors are named as they were."""
    keys = checks["overseerHooks"]["keys"]
    assert keys["overseer"] == [["BOY", ""], ["PIP", ""], ["ROCKET", "on"], ["HOT ROD", ""], ["TESLA", ""]]
    assert [name for name, _ in keys["overseer"]] == [v.name.upper() for v in OVERSEER_THEME.variants]
    assert [name for name, _ in keys["nostromo"]] == ["RAY TUBE", "TERMINAL", "STATIC", "ALERT", "CRYO", "PLASMA"]


# ── Overseer's colour switch, round 4 (#82; the guide's 4.8 and 11.4): the chosen key stays pushed in, with no light of its own,
# and says so to a screen reader; the knob turns to it and lights its tick in the colour's ok ────────────────────────────────

@ui_only
def test_overseers_chosen_key_says_it_is_pressed_to_a_screen_reader(checks: dict[str, Any]) -> None:
    """#82, round 4: with each colour chosen in turn, its key is the one marked on (what keeps it pushed in and turns the knob)
    and the one aria-pressed="true"; the other four are aria-pressed="false", so a screen reader says which is chosen as
    "pressed" while nothing on the key lights. Under ACCENT, the keys say the names in full and no tooltip repeats them."""
    pressed = checks["overseerHooks"]["pressed"]
    assert list(pressed) == OVERSEER_IDS
    for chosen, seen in pressed.items():
        assert seen["label"] == "Accent"
        assert seen["keys"] == [[vid, name.upper(), "on" if vid == chosen else "", "true" if vid == chosen else "false", None]
                                for vid, name in zip(OVERSEER_IDS, OVERSEER_NAMES)], chosen


@ui_only
def test_a_choice_made_from_the_keyboard_keeps_its_place_and_is_heard_pressed(checks: dict[str, Any]) -> None:
    """#82 (the review's correct-others-1): a choice draws its buttons again (.on or .solid, aria-pressed), and a button that
    leaves the page takes the focus with it, to the page itself: a key chosen with Enter or Space was then never heard as
    pressed, and the next Tab began again at the first colour. Now the button that had the focus has it again, kept by what it
    chooses (replaceHtml with data-accent, data-theme-id or data-mode): in the sidebar's switch and on Settings, in every theme;
    a theme card and a mode on Settings too; a key that was not the one chosen keeps it as well, and a focus outside the
    switch is left where it is. On the real shell, on a DOM that loses an element's focus with the element (mini_dom.js)."""
    kept = checks["keyboardChoice"]
    chosen = {"overseer": "tesla", "nostromo": "blue", "night_city": "mox", "gates": "green", "starbase": "dominion"}
    assert set(kept["sidebar"]) == set(kept["settings"]) == set(added_themes.SHIPPED) == set(chosen)
    for theme, accent in chosen.items():
        assert kept["sidebar"][theme] == {"before": ["button", accent, "false", ""], "after": ["button", accent, "true", "on"]}, theme
        assert kept["settings"][theme] == {"before": ["button", accent, "false", "nm-btn"], "after": ["button", accent, "true", "nm-btn solid"]}, theme
    assert kept["otherKey"]["after"] == kept["otherKey"]["before"] == ["button", "boy", "false", ""]
    assert kept["refresh"]["after"] == kept["refresh"]["before"] == ["button", "refresh", None, "nm-refresh"]
    assert kept["card"] == {"before": ["button", "nostromo", "false", "nm-theme"], "after": ["button", "nostromo", "true", "nm-theme"]}
    assert kept["mode"] == {"before": ["button", "light", "false", ""], "after": ["button", "light", "true", "on"]}
    for name, key in (("renderVariants", "data-accent"), ("syncThemePicker", "data-theme-id"), ("syncThemePicker", "data-accent"),
                      ("syncThemePicker", "data-mode")):
        assert re.search(rf'replaceHtml\(\w+, [^;]*"{key}"\);', function_body(APP_CODE, name)), (name, key)
    assert not re.search(r"\b(?:box|cards|accents|mode)\.innerHTML = (?!\"\")", function_body(APP_CODE, "renderVariants") +
                         function_body(APP_CODE, "syncThemePicker"))


def ov_keys(chosen: int | None, status: str = "live", hover: bool = False,
            variant: str = "pip") -> tuple[list[css_cascade.Node], list[css_cascade.Node]]:
    """The footer's switch as app.js leaves it with the chosen-th key marked on (renderVariants; None: none is), on a page in
    that colour (#82's review, TS-1: a rule the sheet keys on one colour is met only on its page), each node knowing what lies
    inside it for :has(): .nm-phos (the knob) and #variants (the keys), and the keys under #variants."""
    keys = [css_cascade.Node("button", classes=("on",) if i == chosen else (), attrs={"data-accent": vid, "aria-pressed": str(i == chosen).lower()},
                             index=i, states=("hover",) if hover and i == chosen else ()) for i, vid in enumerate(OVERSEER_IDS, 1)]
    sw = css_cascade.Node("div", "variants", ("nm-sw",), inside=tuple((key,) for key in keys))
    phos = css_cascade.Node("div", "", ("nm-phos",), inside=tuple((sw, key) for key in keys))
    return ov_screen(status, variant=variant) + [css_node("div.nm-content"), css_node("div.nm-app"), css_node("nav.nm-nav"), phos, sw], keys


def test_the_cascade_reads_has_over_what_lies_inside_a_node() -> None:
    """#82: the knob's rules are :has(), which tests/css_cascade.py matches over what a Node says lies inside it, as a browser
    does: "x" anywhere inside the node, "> x" a child of it only, a sibling never (a path holds none), and nothing at all for a
    node that says nothing of what is inside it (every other test's). Its weight is its argument's, as a browser counts it."""
    key = css_cascade.Node("button", classes=("on",), index=2)
    sw = css_cascade.Node("div", "variants", ("nm-sw",), inside=((key,),))
    phos = css_cascade.Node("div", "", ("nm-phos",), inside=((sw, key),))

    def hit(selector: str, n: css_cascade.Node) -> bool:
        return css_cascade.matches(selector, [css_node("html"), n], 1)

    assert hit(".nm-phos:has(.nm-sw button:nth-child(2).on)", phos) and hit(".nm-phos:has(button.on)", phos)
    assert hit(".nm-phos:has(> .nm-sw)", phos) and hit(".nm-sw:has(> button.on)", sw)
    assert not hit(".nm-phos:has(> button.on)", phos)                             # a grandchild is not a child
    assert not hit(".nm-phos:has(+ .nm-sw)", phos) and not hit(".nm-phos:has(~ div)", phos)
    assert not hit(".nm-phos:has(.nm-sw button:nth-child(3).on)", phos) and not hit(".nm-phos:has(.nm-phos)", phos)
    assert not hit(".nm-phos:has(.nm-sw)", css_cascade.Node("div", "", ("nm-phos",)))
    assert css_cascade.specificity(".nm-phos:has(.nm-sw button:nth-child(2).on)") == (0, 4, 1)


def test_the_cascade_does_not_match_an_nth_child_it_cannot_count() -> None:
    """#82's review (TS-6): :nth-child(An+B of S) counts only the siblings S matches, which a path does not hold, so the cascade
    does not match it, as it does not match anything else it does not know, and never raises. Since :has() reads its argument,
    the odometer row's rule (.nm-odo-row:has(.nm-od-d:nth-child(13 of .nm-od-d)), in every sheet from 1100 px down) meets
    any row that says what lies inside it; the plain form of :nth-child still counts."""
    digit = css_cascade.Node("div", "", ("nm-od-d",), index=13)
    row = css_cascade.Node("div", "", ("nm-odo-row",), inside=((digit,),))
    page = [css_node("html", data_theme="overseer", data_variant="pip"), css_node("body"), row]
    assert not css_cascade.matches(".nm-odo-row:has(.nm-od-d:nth-child(13 of .nm-od-d))", page, 2)
    assert not css_cascade.matches(".x:nth-child(2n+1 of .y)", [css_node("html"), css_cascade.Node("div", "", ("x", "y"), index=3)], 1)
    assert css_cascade.matches(".nm-odo-row:has(.nm-od-d:nth-child(13))", page, 2)
    assert css_cascade.matches(".x:nth-child(2n+1)", [css_node("html"), css_cascade.Node("div", "", ("x",), index=3)], 1)
    for width in (1200, 1100, 1000):
        assert isinstance(ov_sheet(width).declared(page, 2), dict)


def ov_lit(sheet: css_cascade.Sheet, path: list[css_cascade.Node], tokens: dict[str, str]) -> list[str]:
    """What on a key, its ring or its face takes a colour of the variant: the declared values that hold one of its lit roles."""
    lit = {tokens[name].lower() for name in ("--accent", "--accent-alt", "--ok", "--warn", "--alert", "--text", "--text-bright",
                                             "--text-dim", "--glow")}
    found = []
    for pseudo in (None, "::before", "::after"):
        for prop, value in sheet.declared(path, len(path) - 1, pseudo).items():
            said = sheet.resolve(value, path, len(path) - 1, pseudo).lower()
            found += [f"{pseudo or ''} {prop}: {said}" for colour in lit if colour[:7] in said]
    return found


def test_overseers_chosen_key_stays_pushed_in_with_no_light_of_its_own() -> None:
    """#82, round 4 (Chris, 2026-12-17; the guide's 4.8 and 11.4): painted metal does not glow, so the chosen key takes no colour.
    It stays pushed in: its face is the pressed picture (key-<id>-pressed.webp), darker (brightness .86), sunk 2 px at the top
    and 1.5 px at the sides with the black gap of its slot above it, its word 3 px lower; under the pointer too, and on a stale
    page (the kit marks the chosen key whatever the link). Every other key shows its own face as drawn. No value on the chosen
    key, its ring or its face holds a colour of the variant, in any of the five; its word is the print's, as on the others.
    In Windows' contrast themes, where the metal's pictures go, the system's Highlight marks it. Each colour on its own page
    (data-variant), so a rule for one colour is held too."""
    for variant in OVERSEER_THEME.variants:
        tokens = themes.css_variables(OVERSEER_THEME, variant)
        sheet = ov_sheet(root_vars=tokens)
        for chosen, vid in enumerate(OVERSEER_IDS, 1):
            for status, hover in (("live", False), ("live", True), ("stale", False)):
                path, keys = ov_keys(chosen, status, hover, variant.id)
                for key in keys:
                    at = path + [key]
                    part = f'url("/static/themes/overseer/parts/key-{key.attrs["data-accent"]}'
                    if key.index == chosen:
                        assert sheet.value(at, "background-image", "::after") == part + '-pressed.webp"), none', (variant.id, vid)
                        assert sheet.value(at, "filter", "::after") == "brightness(.86)" and sheet.value(at, "inset", "::after") == "2px 1.5px 0"
                        assert sheet.value(at, "box-shadow", "::after").startswith("0 -2px 0 1px #060605,")
                        assert sheet.value(at, "padding-top") == "3px", (variant.id, vid, status)
                        assert ov_lit(sheet, at, tokens) == [], (variant.id, vid, status, hover)
                    else:
                        assert sheet.value(at, "background-image", "::after") is None and sheet.value(at, "filter", "::after") is None
                        assert sheet.value(at, "background", "::after").startswith(part + '.webp") 0 0 / 92px 30px no-repeat')
                        assert sheet.value(at, "padding-top") is None
                    assert sheet.value(at, "color") == "rgb(239 239 235 / .95)", (variant.id, key.index)
        contrast = css_cascade.Sheet(THEME_CSS["overseer"], tokens, 1200, 760, {"forced-colors": "active"})
        path, keys = ov_keys(1, variant=variant.id)
        assert contrast.value(path + [keys[0]], "border-width") == "3px" and contrast.value(path + [keys[0]], "border-color") == "Highlight"
        assert contrast.value(path + [keys[1]], "border-color") == "ButtonText"


def ov_ticks(name: str) -> list[float]:
    """The angles of the knob's ticks in a mask of the sheet's (--ov-ticks: all five; --ov-tick: the lit one), in degrees
    clockwise from straight up, each tick's line read from its inner end, about the dial's centre (20, 20) of its 40 px box."""
    svg = urllib.parse.unquote(re.search(rf"--{name}: url\(\"data:image/svg\+xml,(.*?)\"\);", THEME_CSS["overseer"]).group(1))
    lines = re.findall(r"<line x1='([\d.]+)' y1='([\d.]+)' x2='([\d.]+)' y2='([\d.]+)'/>", svg)
    return [round(math.degrees(math.atan2(float(x1) - 20, 20 - float(y1)))) for x1, y1, _x2, _y2 in lines]


def test_overseers_knob_turns_to_the_chosen_key_and_lights_its_tick_in_the_colour() -> None:
    """#82, round 4 (Chris asked to keep it, 2026-12-17; the guide's 11.4): the knob's five ticks stand at -120, -60, 0, 60 and
    120 degrees, in frame_hi, about the dial's centre, (22, 30) in .nm-phos, where the pointer turns too. With the k-th key
    chosen (.on, from renderVariants) the pointer turns to the k-th tick (--turn) and that tick lights in the variant's ok (not
    its accent: Rocket's is under 3:1 on the metal), the lit tick and the pointer at the same angle, in all five colours, each on
    its own page (data-variant), and on a stale page (the switch is a setting, not a reading). With no key chosen nothing is lit
    and the pointer rests at the first. The angles are read from the two masks the sheet defines (--ov-ticks, all five;
    --ov-tick, the lit one), so the rules that draw them are held through the cascade too (#82's review, TS-2): the grey ticks
    draw --ov-ticks and the lit tick --ov-tick, each whole in its 44 px box, and the lit tick turns about its box's centre."""
    css = THEME_CSS["overseer"]
    assert ov_ticks("ov-ticks") == [-120, -60, 0, 60, 120] and ov_ticks("ov-tick") == [0]
    masks = {name: re.search(rf'--{name}: (url\("data:image/svg\+xml,[^"]*"\));', css).group(1) for name in ("ov-ticks", "ov-tick")}
    # the ticks' box is laid out from the keys' row: .nm-sw holds its pseudo-elements (will-change: transform makes it their
    # containing block), and .nm-phos, placed absolutely, holds the pointer's
    path, _keys = ov_keys(1)
    assert ov_sheet().value(path, "will-change") == "transform" and ov_sheet().value(path[:-1], "position") == "absolute"
    knob = re.search(r"\.nm-phos \{ right: -3px; width: 534px; padding: ([\d.]+)px 0 0 ([\d.]+)px; --os-knob-x: ([\d.]+)px; --os-knob-y: ([\d.]+)px; \}", css)
    kick = re.search(r"\.nm-phos > \.nm-kick \{ height: ([\d.]+)px; margin-bottom: ([\d.]+)px;", css)
    box = re.search(r"\.nm-sw::before, \.nm-sw::after \{ content: \"\"; position: absolute; left: (-?[\d.]+)px; top: (-?[\d.]+)px; width: 44px; height: 44px;", css)
    pointer = re.search(r"\.nm-phos::after \{ content: \"\"; position: absolute; left: ([\d.]+)px; top: ([\d.]+)px; width: ([\d.]+)px; height: ([\d.]+)px;", css)
    pad_top, pad_left, centre_x, centre_y = (float(v) for v in knob.groups())
    ticks_x, ticks_y = pad_left + float(box.group(1)) + 22, pad_top + float(kick.group(1)) + float(kick.group(2)) + float(box.group(2)) + 22
    left, top, width, height = (float(v) for v in pointer.groups())
    assert (ticks_x, ticks_y) == (centre_x, centre_y) == (round(left + width, 2), round(top + height / 2, 2)) == (22, 30)
    for variant in OVERSEER_THEME.variants:
        tokens = themes.css_variables(OVERSEER_THEME, variant)
        sheet = ov_sheet(root_vars=tokens)
        for status in ("live", "stale"):
            for chosen in range(1, 6):
                path, _keys = ov_keys(chosen, status, variant=variant.id)
                phos, sw = path[:-1], path
                turn = sheet.value(phos, "--turn")
                assert turn == f"{60 * chosen - 90}deg", (variant.id, chosen)
                assert sheet.value(phos, "transform", "::after") == f"rotate({turn})" and sheet.value(phos, "transform-origin", "::after") == "100% 50%"
                assert sheet.value(sw, "transform", "::after") == f"rotate(calc({turn} - 90deg))"
                pointer_at, tick_at = -90 + int(turn[:-3]), ov_ticks("ov-tick")[0] + int(turn[:-3]) - 90   # the pointer is drawn pointing left
                assert pointer_at == tick_at == ov_ticks("ov-ticks")[chosen - 1], (variant.id, chosen)
                assert sheet.value(sw, "background", "::after") == tokens["--ok"], (variant.id, chosen, status)
                assert sheet.value(sw, "background", "::before") == OVERSEER_THEME.extras["chrome"]["frame_hi"]
                # what each draws, whole in its box, and where the lit tick turns: about its box's centre, the dial's
                for pseudo, mask in (("::before", "ov-ticks"), ("::after", "ov-tick")):
                    for prop in ("mask", "-webkit-mask"):
                        assert sheet.value(sw, prop, pseudo) == masks[mask] + " 0 0 / 44px 44px no-repeat", (variant.id, chosen, pseudo, prop)
                    assert (sheet.value(sw, "width", pseudo), sheet.value(sw, "height", pseudo)) == ("44px", "44px"), (variant.id, pseudo)
                    assert all(sheet.value(sw, prop, pseudo) is None for prop in ("mask-size", "-webkit-mask-size", "mask-image",
                               "-webkit-mask-image", "mask-position", "-webkit-mask-position", "mask-origin", "-webkit-mask-origin"))
                assert sheet.value(sw, "transform-origin", "::after") in (None, "50% 50%", "center"), (variant.id, chosen)
        path, _keys = ov_keys(None, variant=variant.id)
        assert sheet.value(path[:-1], "--turn") == "-30deg" and sheet.value(path, "background", "::after") is None
        assert sheet.value(path, "mask", "::after") is None and sheet.value(path, "mask", "::before") == masks["ov-ticks"] + " 0 0 / 44px 44px no-repeat"
    # the lit tick takes the role ok, never accent (Boy's, Pip's and Hot Rod's are one colour; Rocket's and Tesla's are not)
    assert {v.id for v in OVERSEER_THEME.variants if themes.css_variables(OVERSEER_THEME, v)["--ok"] != themes.css_variables(OVERSEER_THEME, v)["--accent"]} == {"rocket", "tesla"}
    path, _keys = ov_keys(3)
    assert ov_sheet().value(path, "background", "::after") == "OK"


@ui_only
def test_overseers_fainter_letter_marks_only_the_measured_words(checks: dict[str, Any]) -> None:
    """#80 (review D4; DESIGN_NOTES 4): the printed words keep the one fainter letter frame/dashboard/demo.css measured for
    USAGE, FABLE 7D, DATA AGE, DATA HEALTH and SOURCES. app.js marks a word (data-ov-fade, whose numbers the sheet holds)
    only while it is one of those words, in whatever language's page: none in the pseudo-locale, and in French only its
    SOURCES, the same word. No :lang rule is needed (none may stand before the Outside English block)."""
    fade = checks["overseerHooks"]["fade"]
    assert fade["en"]["made"] == [["nm-brand-k", "USAGE", "usage"], ["nm-gap", "", None], ["nm-lbl", "LINK", None],
                                  ["nm-lbl", "DATA AGE", "data-age"]]
    assert fade["en"]["captions"] == [["5H", ""], ["7D", ""], ["FABLE 7D", "fable-7d"]]
    assert fade["en"]["health"] == [["Data health", "data-health"], ["Link", ""], ["Updated", ""], ["Sources", "sources"], ["Unpriced", ""]]
    pseudo = fade["pseudo"]
    assert [m[2] for m in pseudo["made"]] == [None] * 4 and {m[1] for m in pseudo["captions"] + pseudo["health"]} == {""}
    assert [m[1] for m in fade["fr"]["health"]] == ["", "", "", "sources", ""] and [m[2] for m in fade["fr"]["made"]] == [None] * 4
    css = THEME_CSS["overseer"]
    for fade_id, numbers in (("usage", "--fade: 57px; --fade-w: 18px; --fade-ink: .88;"), ("fable-7d", "--fade: 6px; --fade-w: 7px; --fade-ink: .86;"),
                             ("data-age", "--fade: 38.5px; --fade-w: 7.5px; --fade-ink: .88;"),
                             ("data-health", "--fade: 57px; --fade-w: 5.5px; --fade-ink: .88;"), ("sources", "--fade: 30px; --fade-w: 7px; --fade-ink: .86;")):
        assert f'[data-ov-fade="{fade_id}"] {{ {numbers}' in css, fade_id


# ── A limit card the usage guard holds on (#128) ──────────────────────────────────────────────────────────────────
# While the guard holds, a limit card it holds on is drawn as that limit's row on the widget: critical whatever its severity,
# and named by the cap it reached (CAP 95%). tests/held_cards.py makes the states (the real agent/guard.py's verdict where the
# guard could have said it; blocks made by hand where the page must read one as the widgets read it), tests/held_cards_checks.js
# draws their limit cards with the real app.js in every look and page language, and the skins are asked here what the same
# states' rows say.

import contextlib  # noqa: E402
from collections.abc import Iterator  # noqa: E402
from unittest import mock  # noqa: E402

import held_cards  # noqa: E402
from usage_monitor.render.skins import gates as gates_skin  # noqa: E402
from usage_monitor.render.skins import night_city as night_city_skin  # noqa: E402
from usage_monitor.render.skins import nostromo as nostromo_skin  # noqa: E402
from usage_monitor.render.skins.overseer import words as overseer_words  # noqa: E402
from usage_monitor.render.skins.starbase import common as starbase_common  # noqa: E402

HELD_CHECKS_JS = Path(__file__).resolve().parent / "held_cards_checks.js"
# The page languages: English, French, Spanish and Turkish with their catalogs, the pseudo-locale, and a French page whose
# catalog has none of the words (English stands in, marked lang="en"). Each: (its language, the catalog the page has)
HELD_LANGS = {"en": ("en", "en"), "fr": ("fr", "fr"), "es": ("es", "es"), "tr": ("tr", "tr"), "pseudo": (i18n.PSEUDO, "pseudo"),
              "frNone": ("fr", "none")}
PLATE_LOOKS = (*STARBASE_VARIANTS, "overseer")          # the looks whose limit card says its word on a plate (.nm-sev)
HELD_LOOKS = (("nostromo", "nostromo", "amber"), ("night_city", "night_city", "blackwall"), ("gates", "gates", "blue-dark"),
              *((variant, "starbase", variant) for variant in STARBASE_VARIANTS), ("overseer", "overseer", "pip"))
HELD_LOOK_NAMES = tuple(look for look, _theme, _variant in HELD_LOOKS)
HELD_CASES = {case.name: case for case in held_cards.cases()}


@pytest.fixture(scope="module")
def held_checks(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """What tests/held_cards_checks.js drew of tests/held_cards.py's cases, each serialised as /api/state sends it, in every look
    and page language, each language in the locale a dev instance gives it (one node run for the module)."""
    folder = tmp_path_factory.mktemp("held-cards")
    given = {"now": held_cards.NOW.isoformat().replace("+00:00", "Z"),
             "cases": [{"name": case.name, "state": server.to_jsonable(case.state), "page": case.page} for case in HELD_CASES.values()],
             "langs": {name: {"locale": i18n.dev_locale(language).as_json(), "catalog": catalog}
                       for name, (language, catalog) in HELD_LANGS.items()},
             "looks": [list(look) for look in HELD_LOOKS], "pseudo": i18n.load_catalog(i18n.PSEUDO).own()}
    cases = folder / "cases.json"
    cases.write_text(json.dumps(given, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    run = subprocess.run([node_binary(), str(HELD_CHECKS_JS), str(WEBUI), str(cases)], capture_output=True, text=True, timeout=300,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@contextlib.contextmanager
def widget_catalog(lang: str) -> Iterator[None]:
    """The widgets' catalog for a page language. The French page with no catalog of its own is asked of a widget whose
    catalog is English's (i18n.app_catalog patched, as tests/test_widget_words.py's catalogs fixture does), in French formats."""
    if HELD_LANGS[lang][1] != "none":
        yield
        return
    english, shipped = i18n.load_catalog(i18n.DEFAULT), i18n.app_catalog
    with mock.patch.object(i18n, "app_catalog", lambda language: english if language == "fr" else shipped(language)):
        yield


def widget_says(case: str, look: str, lang: str) -> list[tuple[bool, str | None, str | None]]:
    """What each row of a case's widget says in a look with a plate (a Starbase variant, Overseer) in a page language, in the
    page's order (the session, the week, then every scoped limit as the reading lists them: show_scoped="always"): (whether
    the guard holds on it, Reading.over; its word, Reading.word; "en" where that word is English on another language's page)."""
    language = HELD_LANGS[lang][0]
    with widget_catalog(lang):
        model = widget_model.build_model(HELD_CASES[case].state, held_cards.NOW, show_scoped="always", locale=i18n.dev_locale(language))
        rows = (overseer_words.read(model, "pip").view if look == "overseer" else starbase_common.read(model, look)).rows
        return [(row.over, None if row.word is None else str(row.word),
                 None if row.word is None or row.word.language == language else row.word.language) for row in rows]


def row_of(card: dict[str, Any]) -> int | None:
    """The widget row a page's limit card shows (widget_says' order): the session's, the week's, a scoped limit's by its place
    (the Overview's one scoped card is the first); None for a card with no limit (waiting, or none to show)."""
    key = card["key"]
    if card["kind"] is None:
        return None
    if key.startswith("limit-scoped-"):
        return 2 + int(key[len("limit-scoped-"):])
    return {"limit-session": 0, "limit-weekly": 1, "limit-scoped": 2}[key]


def drawn_cards(held_checks: dict[str, Any], looks: tuple[str, ...], *, asked: bool = False) -> Iterator[tuple[str, str, str, str, dict[str, Any]]]:
    """(lang, look, case, page, card) of every limit card held_checks drew in ``looks``; asked: only the cases the widgets can
    be asked about."""
    for lang, by_look in held_checks["cards"].items():
        for look in looks:
            for case, pages in by_look[look].items():
                if asked and not HELD_CASES[case].oracle:
                    continue
                for page, cards in pages.items():
                    for card in cards:
                        yield lang, look, case, page, card


def held_words(held_checks: dict[str, Any], lang: str, look: str, case: str, part: str = "sev", page: str = "limits") -> list[str | None]:
    """The words a page's limit cards say in a part of their title row (sev: the plate; cap: the shipped looks' cap)."""
    return [unescape(card[part][0]) if card[part] else None for card in held_checks["cards"][lang][look][case][page]]


@ui_only
def test_a_held_limit_card_says_what_the_widgets_row_says(held_checks: dict[str, Any]) -> None:
    """#128: in Starbase's four variants and in Overseer, a limit card on the Overview and on Limits is held (data-held) exactly
    where the widget's row of the same state is (the skin's Reading.over: the guard holds and names the limit, by the pair
    agent/guard.py names it with, never its name alone; the limit has a reading; the readings are live or paused). Its plate
    (.nm-sev) says the row's word: the cap it reached as the row writes it (the over entry's cap, which beats the policy's; else
    the policy's for the limit's own kind; its percent with no space: CAP 95%, SEUIL 95%), or HOLD where the guard names none,
    and a cap the widgets refuse (true, "95", 0, -5) is none. A card that is not held says its severity's word as before. In
    every page language, lang="en" only where English stands in: the French page with no catalog is asked of a widget whose
    catalog is English's, in French formats. Every case the widgets can be asked about: the real guard's verdicts, the blocks
    made by hand, the old and paused statuses."""
    said: dict[tuple[str, str, str], list[tuple[bool, str | None, str | None]]] = {}
    held = 0
    for lang, look, case, page, card in drawn_cards(held_checks, PLATE_LOOKS, asked=True):
        where = (lang, look, case, page, card["key"])
        row = row_of(card)
        if row is None:
            assert not card["held"] and card["sev"] is None, where
            continue
        if (case, look, lang) not in said:
            said[case, look, lang] = widget_says(case, look, lang)
        over, word, mark = said[case, look, lang][row]
        assert card["held"] == over, where
        assert (card["sev"] and [unescape(card["sev"][0]), card["sev"][1]]) == ([word, mark] if word else None), (*where, card["sev"], word)
        held += card["held"]
    assert held > 1000
    # what the rule must say, in words: the entry's cap; the policy's for each kind; none (HOLD), refused caps among them; a
    # fraction; French's percent with no space; a scoped limit by its pair (Fable and the surface's, not Opus; Fable's, not the
    # surface's of the same label)
    assert held_words(held_checks, "en", "federation", "critical") == ["CAP 95%", None, None]
    assert held_words(held_checks, "en", "empire", "entry-cap") == ["CAP 80%", None, None]
    assert held_words(held_checks, "en", "overseer", "policy-caps") == ["CAP 90%", "CAP 85%", "CAP 70%"]
    assert held_words(held_checks, "en", "dominion", "no-cap")[0] == "HOLD"
    assert set(held_words(held_checks, "en", "republic", "bad-caps")) == {"HOLD"}
    assert held_words(held_checks, "en", "federation", "bad-caps-policy")[:2] == ["CAP 90%", "CAP 85%"]
    assert held_words(held_checks, "en", "federation", "fraction")[0] == "CAP 95.5%"
    assert held_words(held_checks, "fr", "federation", "fraction")[0] == "SEUIL 95,5%"
    assert held_words(held_checks, "fr", "federation", "critical")[0] == "SEUIL 95%"
    assert held_words(held_checks, "tr", "overseer", "full") == ["EŞİK %100"] * 3
    assert held_words(held_checks, "en", "federation", "scoped") == [None, None, "CAP 80%", None, "CAP 80%"]
    assert held_words(held_checks, "en", "federation", "same-label") == [None, None, "CAP 80%", None]
    assert held_checks["cards"]["frNone"]["federation"]["critical"]["limits"][0]["sev"] == ["CAP 95%", "en"]


@ui_only
def test_a_held_card_is_drawn_critical_whatever_its_severity(held_checks: dict[str, Any]) -> None:
    """#128: a held card is .is-crit, never .is-warn, whatever its severity: a cap set at 10 % is as final to the user as the
    API's critical (DESIGN_NOTES 2.8; Overseer's 3.8), as every widget draws the held row. So the held normal session (13 % at a
    cap of 10) and the held warning one (78 % at 75), which were not critical before, are critical, on both pages, in every
    look."""
    held = 0
    for lang, look, case, page, card in drawn_cards(held_checks, HELD_LOOK_NAMES):
        if card["held"]:
            held += 1
            assert "is-crit" in card["cls"] and "is-warn" not in card["cls"], (lang, look, case, page, card["key"])
    assert held
    for look in HELD_LOOK_NAMES:
        for case, before in (("normal", []), ("warning", ["is-warn"])):
            for page in ("overview", "limits"):
                session = held_checks["cards"]["en"][look][case][page][0]
                assert session["held"] and [c for c in session["cls"] if c.startswith("is-")] == ["is-crit"], (look, case, page)
                was = re.search(r'\sclass="([^"]*)"', session["bareOpen"]).group(1).split()
                assert [c for c in was if c.startswith("is-")] == before, (look, case, page)


@ui_only
def test_every_other_state_of_a_limit_card_is_unchanged(held_checks: dict[str, Any]) -> None:
    """#128: a card the guard does not hold is byte for byte the card of the same state with no guard block, in every look and
    page language: where the guard is off or armed (an over list left in its block too), holds on another limit, names a scoped limit
    by another's pair, lists a reading that is not a number, gives an over list that is not a list, or holds while the readings
    are old (stale, offline, rate-limited, loading, no sign-in, a status the page does not know, the page's own lost link), and
    with no reading at all. Paused raises its card. A held card changes its section's tag (.is-crit, data-held) and its title row
    alone: its figure, chips, facts (the API's severity among them), pace and bars are as they were. heldOf is null with no state,
    no reading, no limit, a placeholder or a limit with no number."""
    held_in = set()
    for lang, look, case, page, card in drawn_cards(held_checks, HELD_LOOK_NAMES):
        where = (lang, look, case, page, card["key"])
        if not card["held"]:
            assert card["same"], (*where, card.get("open"), card.get("head"))
            continue
        held_in.add(case)
        assert card["bodySame"], where
        assert re.sub(r' data-held=""| is-(?:crit|warn)', "", card["open"]) == re.sub(r" is-(?:crit|warn)", "", card["bareOpen"]), where
    assert held_in == set(held_cards.HELD), sorted(held_in ^ set(held_cards.HELD))
    assert held_checks["cards"]["en"]["federation"]["paused"]["overview"][0]["held"]
    assert held_checks["heldOf"] == {"noState": None, "noReading": None, "noLimit": None, "placeholder": None, "noPercent": None,
                                     "held": {"cap": 95}, "firstPoll": {"cap": 95}, "lost": None}


def shipped_words(case: str, look: str, lang: str) -> list[tuple[str | None, str | None]]:
    """The cap each row of a case's widget names in a shipped look (Nostromo, Night City, Gates) in a page language, in the
    page's order: for a row the guard holds on (Reading.over: the page's rule), the skin's own word (nostromo._cap_text,
    night_city._chip_word, and Gates' catalog word with the language's percent, as gates._cap_badge writes it on the floating
    widget) with "en" where it is English on another language's page; (None, None) for a row not held, and for a held row
    whose widget names nothing (Nostromo and Gates where the guard names no cap)."""
    language = HELD_LANGS[lang][0]
    locale = i18n.dev_locale(language)
    with widget_catalog(lang):
        model = widget_model.build_model(HELD_CASES[case].state, held_cards.NOW, show_scoped="always", locale=locale)
        words: list[Any] = []
        for row, reading in zip(model.rows, starbase_common.read(model, "federation").rows):
            cap = model.guard.caps.get(row.key) if model.guard is not None else None
            if not reading.over:
                words.append(None)
            elif look == "nostromo":
                words.append(nostromo_skin._cap_text(model, row))
            elif look == "night_city":
                words.append(night_city_skin._chip_word(model, row))
            else:
                words.append(None if cap is None else gates_skin._words(locale).text(
                    gates_skin.KEY + "cap.tag", {"percent": formats.percent(gates_skin._number(cap), locale)}))
        return [(None, None) if word is None else (str(word), None if word.language == language else word.language) for word in words]


@ui_only
def test_a_held_shipped_card_says_its_widgets_cap(held_checks: dict[str, Any]) -> None:
    """#128, Nostromo, Night City and Gates: a held card names the cap its widget names after the held row's name, in an element
    of its own after its title (.nm-cap, with the line's lang): Nostromo's CAP 95% and Gates' Cap 95% with the language's percent
    (its space: SEUIL 95 %), Night City's chip CAP 95, a bare number, and HOLD where the guard names no cap. Nostromo and Gates
    name nothing where the guard names no cap, as their widgets do (the card is critical all the same). Gates' widget raises no
    row while paused (its _dim); the page keeps one rule in every look (a pause does not dim it), so the paused card names its
    cap there. A card that is not held has no .nm-cap, and the looks with a plate never write one."""
    said: dict[tuple[str, str, str], list[tuple[str | None, str | None]]] = {}
    held = 0
    for lang, look, case, page, card in drawn_cards(held_checks, HELD_LOOK_NAMES):
        where = (lang, look, case, page, card["key"])
        row = row_of(card)
        if look in PLATE_LOOKS or row is None or not card["held"] or not HELD_CASES[case].oracle:
            assert card["cap"] is None or (card["held"] and look in SHIPPED_LOOKS), where
            continue
        if (case, look, lang) not in said:
            said[case, look, lang] = shipped_words(case, look, lang)
        word, mark = said[case, look, lang][row]
        assert (card["cap"] and [unescape(card["cap"][0]), card["cap"][1]]) == ([word, mark] if word else None), (*where, card["cap"], word)
        held += 1
    assert held > 500
    french = i18n.dev_locale("fr")
    assert held_words(held_checks, "en", "nostromo", "critical", "cap") == ["CAP 95%", None, None]
    assert held_words(held_checks, "fr", "nostromo", "critical", "cap")[0] == "SEUIL " + formats.percent("95", french) != "SEUIL 95%"
    assert held_words(held_checks, "en", "night_city", "critical", "cap")[0] == "CAP 95"
    assert held_words(held_checks, "fr", "night_city", "fraction", "cap")[0] == "SEUIL 95,5"
    assert held_words(held_checks, "en", "night_city", "no-cap", "cap")[0] == "HOLD"
    assert held_words(held_checks, "en", "gates", "critical", "cap")[0] == "Cap 95%"
    assert held_words(held_checks, "tr", "gates", "full", "cap") == ["Eşik %100"] * 3
    assert held_words(held_checks, "en", "gates", "no-cap", "cap")[0] is None and held_words(held_checks, "en", "nostromo", "no-cap", "cap")[0] is None
    paused = widget_model.build_model(HELD_CASES["paused"].state, held_cards.NOW, show_scoped="always")
    assert not gates_skin._over_cap(paused, paused.rows[0]) and nostromo_skin._over_cap(paused, paused.rows[0])
    assert held_words(held_checks, "en", "gates", "paused", "cap")[0] == "Cap 10%"


@ui_only
def test_night_citys_held_chip_is_said_once(held_checks: dict[str, Any]) -> None:
    """#128: Night City's held card says its cap in an element of its own (.nm-cap, read in its place after the name) and no
    longer writes the critical chip's screen-reader word (.nm-sr.nm-sev: "Crit" where the CSS word is English standing in), so
    the card says one word, the cap, marked lang="en" on the French page with no catalog. A critical card that is not held keeps
    its screen-reader word."""
    held = 0
    for lang, _look, case, page, card in drawn_cards(held_checks, ("night_city",)):
        if card["held"]:
            held += 1
            assert card["sr"] is None and card["cap"] and card["cap"][1] == ("en" if lang == "frNone" else None), (lang, case, page, card)
    assert held
    frnone = held_checks["cards"]["frNone"]["night_city"]
    assert frnone["critical"]["overview"][0]["cap"] == ["CAP 95", "en"] and frnone["critical"]["overview"][0]["sr"] is None
    assert frnone["off"]["overview"][0]["sr"] == ["Crit", "en"] and not frnone["off"]["overview"][0]["held"]


NC_WORDS = {"--nm-word-night_city-chip-warn": '"WARN"', "--nm-word-night_city-chip-crit": '"CRIT"'}
# The colours the sheets draw a held card's word with stand in as words (OV_VARS' tokens; Night City's ink and hazard colour),
# so a value says where it came from: Nostromo's --bright is the token --accent (ACCENT), and on an old page the stale grey.
HELD_VARS = {**OV_VARS, **NC_WORDS, "--nc-ink": "INK", "--nc-hz-a": "HAZARD"}


def held_title(theme: str, lang: str, held: bool, *, crit: bool = True, stale: bool = False, variant: str | None = None) -> list[css_cascade.Node]:
    """A limit card's title row as app.js writes it, the card critical (held or not), on a page whose readings are live, or old
    (#screen.is-stale: the page's lost link keeps a held card until the minute's redraw)."""
    card = css_node("section.nm-card" + (".is-crit" if crit else ""), data_limit="session", **({"data_held": ""} if held else {}))
    return [css_node("html", lang=lang, data_theme=theme, **({"data_variant": variant} if variant else {})), css_node("body"),
            css_node("div#screen.nm-screen" + (".is-stale" if stale else "")), css_node("div.nm-content"), css_node("div.nm-app"),
            css_node("main#main.nm-main"), css_node("div.nm-grid"), card, css_node("div.nm-card-in"), css_node("div.nm-card-t")]


def held_cap(theme: str, lang: str = "en", *, stale: bool = False) -> list[css_cascade.Node]:
    """The cap a held limit card names in its title row (.nm-cap, right after the title)."""
    return held_title(theme, lang, True, stale=stale) + [css_node("span.nm-cap")]


def padding_sides(sheet: css_cascade.Sheet, path: list[css_cascade.Node], pseudo: str | None = None) -> list[str]:
    """An element's padding, side by side (top, right, bottom, left): the shorthand that wins, split as CSS splits one, then a
    side the sheet sets on its own after it (Night City's critical chip: padding-left)."""
    words = (sheet.value(path, "padding", pseudo) or "0").split()
    picks = {1: (0, 0, 0, 0), 2: (0, 1, 0, 1), 3: (0, 1, 2, 1), 4: (0, 1, 2, 3)}[len(words)]
    return [sheet.value(path, "padding-" + side, pseudo) or words[pick] for side, pick in zip(("top", "right", "bottom", "left"), picks)]


def font_parts(font: str) -> tuple[str, float]:
    """A font shorthand's face (the shorthand without its line height) and its line height in px."""
    return re.sub(r"/[\d.]+px", "", font), float(re.search(r"/([\d.]+)px", font).group(1))


def test_the_held_chip_is_each_sheets_own() -> None:
    """#128, asked of each sheet's cascade (tests/css_cascade.py), each look as Chris's answer on #128 (2026-12-22) words it:
    - Night City's chip reads CAP 95 instead of CRIT: the held card draws no CSS word after its name (its title row's ::after has
      no content; the rule comes after the critical chip's, whose specificity it has, so the cascade's order decides it), a
      critical card that is not held keeps CRIT, and the cap (.nm-cap) is drawn as that chip: its place after the name, its
      face, tracking and padding, its ink fill, hazard words and hazard edge, and its cut corner.
    - Nostromo's outlined CAP 95% after the card title, the pill its widget draws after the held row's name: a 1 px frame and
      words in the look's bright colour (--bright, as its critical chip's frame) on no fill, in the title's face and tracking,
      16 px tall as the title row (its 14 px line and its two 1 px frames).
    - Gates' alert-coloured Cap 95% badge: a critical chip's capsule (its height, padding, radius and face), the alert colour on
      alert 16 %.
    - Each comes right after the title (the note stays at the row's end), keeps one line in every language and is never faded.
    - On an old page (#screen.is-stale: the page's lost link, until the minute's redraw drops the hold) each keeps or loses its
      colours as the look's own critical chip does: Nostromo's greys with the page, Night City's and Gates' keep theirs.
    Starbase and Overseer hide .nm-cap (they say the cap on their plate). Nostromo and Gates keep their one .nm-sev rule."""
    for lang in ("en", "fr"):
        for stale in (False, True):
            where = (lang, "old page" if stale else "live")
            sheets = {theme_id: css_cascade.Sheet(THEME_CSS[theme_id], HELD_VARS, page_lang=lang) for theme_id in SHIPPED_LOOKS}
            night, nostromo, gates = sheets["night_city"], sheets["nostromo"], sheets["gates"]
            crit = held_title("night_city", lang, False, stale=stale)                 # a critical card's chip, CSS's ::after
            assert night.value(held_title("night_city", lang, True, stale=stale), "content", "::after") == "none", where
            assert night.value(crit, "content", "::after") == '"CRIT"', where
            cap = held_cap("night_city", lang, stale=stale)
            for prop in ("order", "margin-right", "font", "letter-spacing", "background", "color", "box-shadow", "clip-path"):
                assert night.value(cap, prop) == night.value(crit, prop, "::after") is not None, (*where, prop)
            assert padding_sides(night, cap) == padding_sides(night, crit, "::after") == ["1px", "6px", "0", "12px"], where
            assert [night.value(cap, prop) for prop in ("background", "color", "box-shadow")] == ["INK", "HAZARD", "inset 7px 0 0 HAZARD"], where
            cap = held_cap("nostromo", lang, stale=stale)
            title = held_title("nostromo", lang, True, stale=stale)
            bright = "STALE" if stale else "ACCENT"                                    # --bright: the accent, grey on an old page
            assert nostromo.value(title + [css_node("span.nm-chip")], "border-color") == nostromo.value(cap, "--bright") == bright, where
            assert [nostromo.value(cap, prop) for prop in ("border-width", "border-style", "border-color", "color", "background")] == [
                "1px", "solid", bright, bright, None], where
            face, line = font_parts(nostromo.value(cap, "font"))
            tag = title + [css_node("span.nm-tag")]
            assert (face, nostromo.value(cap, "letter-spacing")) == (font_parts(nostromo.value(tag, "font"))[0], nostromo.value(tag, "letter-spacing")), where
            assert line + 2 * 1 == font_parts(nostromo.value(tag, "font"))[1] == float(nostromo.value(title, "min-height").removesuffix("px")) == 16, where
            cap = held_cap("gates", lang, stale=stale)
            chip = held_title("gates", lang, True, stale=stale) + [css_node("span.nm-chip.is-crit")]
            for prop in ("display", "align-items", "height", "padding", "border-radius", "font", "letter-spacing", "white-space", "color",
                         "background", "opacity"):
                assert gates.value(cap, prop) == gates.value(chip, prop), (*where, prop)
            assert [gates.value(cap, prop) for prop in ("color", "background")] == ["ALERT", "color-mix(in srgb, ALERT 16%, transparent)"], where
            for theme_id, sheet in sheets.items():
                row = held_title(theme_id, lang, True, stale=stale)
                order = [int(sheet.value(row + [css_node(leaf)], "order") or 0) for leaf in ("span.nm-tag", "span.nm-cap", "span.nm-meta-t")]
                assert order == sorted(order), (*where, theme_id, order)                # in the markup's order: title, cap, note
                cap = held_cap(theme_id, lang, stale=stale)
                assert [sheet.value(cap, prop) for prop in ("margin-right", "white-space", "opacity", "filter")] == ["auto", "nowrap", None, None], (*where, theme_id)
                assert sheet.value(cap, "display") != "none", (*where, theme_id)
    for theme_id in ("starbase", "overseer"):
        assert css_cascade.Sheet(THEME_CSS[theme_id], OV_VARS).value(held_cap(theme_id), "display") == "none", theme_id
    for theme_id in ("nostromo", "gates"):
        rules = [(selectors, body) for selectors, body in sheet_rules(THEME_CSS[theme_id]) if any("nm-sev" in s for s in selectors)]
        assert rules == [([".nm-sev"], " display: none; ")], (theme_id, rules)


@ui_only
def test_overseers_header_takes_a_hold_as_critical(checks: dict[str, Any]) -> None:
    """#128 (DESIGN_NOTES 3.7: no lamp disagrees with another lamp or with the plates): in Overseer's header a limit the guard
    holds on reads critical, as its card's cap plate does: #screen's data-plate (the LINK lamp's colour, the thumb), while the
    readings are live or paused, though the limit is normal (13 % at a cap of 10); its gauge, as every gauge, carries no mark
    (#131, Chris 2026-12-24). Old readings show no plate; armed, and a hold on a limit the reading does not have, change
    nothing."""
    held = checks["overseerHooks"]["held"]
    for name in ("live", "paused"):
        assert (held[name][4], held[name][6]) == ("critical", [[], [], []]), name
    for name in ("stale", "lost"):
        assert (held[name][4], held[name][6]) == (None, [[], [], []]), name
    for name in ("armed", "other"):
        assert (held[name][4], held[name][6]) == ("none", [[], [], []]), name


@ui_only
def test_overseers_lamp_dims_while_the_guard_holds(checks: dict[str, Any]) -> None:
    """#130 (DESIGN_NOTES 3.8: every lamp marks a hold, and all of them match): renderChrome marks #uplink with data-held, which lays
    the LINK lamp at half (the sheet's test above), exactly while the guard holds on a limit as the limit cards read it (#128's
    heldOf): live and paused; on the session, the week, or a second scoped limit no gauge shows. Then the plate is critical, as
    a held card's is. Never while the readings are old (every status that is not live or paused, and the page's own lost link,
    which data-status says as offline), armed, off, with no guard block, or on a hold on a limit the reading does not have (no
    card is held then). One page, step by step: the mark goes when the hold ends or the link goes, and comes back with a hold.
    The look's leaving takes it away, no other look carries it, and the look's return brings it back."""
    lamp = checks["overseerHooks"]["lamp"]
    held = ["", "critical"]
    expected = {
        "held": ["live", *held], "armed": ["live", None, "none"], "again": ["live", *held], "off": ["live", None, "none"],
        "again2": ["live", *held], "none": ["live", None, "none"], "paused": ["paused", *held],
        "pausedArmed": ["paused", None, "none"], "pausedAgain": ["paused", *held],
        "stale": ["stale", None, None], "back": ["live", *held], "offline": ["offline", None, None], "back2": ["live", *held],
        "rate_limited": ["rate_limited", None, None], "back3": ["live", *held], "no_credentials": ["no_credentials", None, None],
        "back4": ["live", *held], "loading": ["loading", None, None], "back5": ["live", *held], "lost": ["offline", None, None],
        "back6": ["live", *held], "weekly": ["live", *held], "scoped": ["live", *held], "other": ["live", None, "none"],
        "last": ["live", *held],
    }
    assert lamp["steps"] == expected
    assert list(lamp["steps"]) == list(expected)                     # in this order: each mark that goes was there a step before
    assert {look: got[1] for look, got in lamp["looks"].items()} == {
        "nostromo": None, "night_city": None, "gates": None, "federation": None, "empire": None, "republic": None, "dominion": None,
        "overseer": ""}
    assert list(lamp["looks"])[0] == "nostromo" and list(lamp["looks"])[-1] == "overseer"


HELD_KEYS = ("widget.starbase.cap.tag", "widget.starbase.guard.hold", "widget.overseer.cap.tag", "widget.overseer.guard.hold",
             "widget.nostromo.cap.tag", "widget.night_city.cap.tag", "widget.night_city.guard.hold", "widget.gates.cap.tag")


def test_the_cap_words_notes_name_the_dashboard() -> None:
    """#128: a held card says the widgets' own words (no new key), each drafted in French, Spanish and Turkish; their notes tell
    a translator the dashboard shows them too, and where."""
    for key in HELD_KEYS:
        assert "dashboard" in ENGLISH_CATALOG[f"_note.{key}"] and "(#128)" in ENGLISH_CATALOG[f"_note.{key}"], key
        for language in ("fr", "es", "tr"):
            assert json.loads((WEBUI / "i18n" / f"{language}.json").read_text(encoding="utf-8")).get(key), (language, key)


def held_paint(sheet: css_cascade.Sheet, theme: str, variant: str, stale: bool) -> str | None:
    """The colour a held card's word is set in or on: the cap's words in the looks that write .nm-cap; the plate's fill in Starbase
    and Overseer (its ::before's where the plate itself is clear: Republic's key)."""
    title = held_title(theme, "en", True, stale=stale, variant=variant)
    if theme in SHIPPED_LOOKS:
        return sheet.value(title + [css_node("span.nm-cap")], "color")
    plate = title + [css_node("span.nm-sev")]
    fill = sheet.value(plate, "background")
    return sheet.value(plate, "background", "::before") if fill == "transparent" else fill


# Each theme as the docs name it, and its variants
HELD_DOC_LOOKS = {"nostromo": ("Nostromo", ("amber",)), "night_city": ("Night City", ("blackwall", "relic", "edgerun", "mox")),
                  "gates": ("Gates", ("blue",)), "starbase": ("Starbase", STARBASE_VARIANTS), "overseer": ("Overseer", ("pip",))}


def test_the_hold_paragraph_says_what_the_page_does() -> None:
    """#128: docs/UI_ARCHITECTURE.md's paragraph "On the dashboard (#128)" says what the page and these tests do, and asks
    nothing Chris has answered:
    - Overseer's LINK lamp at half during a hold (Chris on #128, 2026-12-22) is built (#130): the paragraph says the lamp reads
      the hold with heldOf, as the cards do, and dims to half through #uplink's data-held, and no longer that it stays at full.
    - A card held when the page's link went keeps its word until the minute's redraw: in grey in the looks whose sheet greys it
      on an old page, in its own colours in the others (the sheets' cascade on #screen.is-stale). The paragraph puts each look on
      its side.
    - The widgets are asked about every case of tests/held_cards.py but the two only the page is told (its lost link, a status
      the monitor never sends), which are held to the card with no guard block: the paragraph says so, and names the two."""
    docs = (paths.resource_dir() / "docs" / "UI_ARCHITECTURE.md").read_text(encoding="utf-8")
    paragraph = " ".join(re.search(r"^\*\*On the dashboard \(#128\)\.\*\*(.+?)\n\n", docs, re.M | re.S).group(1).split())
    sentences = re.split(r"(?<=\.) (?=[A-Z`])", paragraph)
    lamp = [s for s in sentences if "#130" in s]
    assert "question" not in paragraph and "full brightness" not in paragraph and len(lamp) == 1, lamp
    assert all(words in lamp[0] for words in ("Overseer's LINK lamp on the page reads the hold the same way (#130)", "`heldOf`",
                                              "`#uplink` carries `data-held`", "half its opacity", "stale look")), lamp
    said = dict(re.findall(r"in (grey|its own colours) where [^()]+ \(([^()]+)\)", next(s for s in sentences if "before the link went" in s)))
    grey: set[str] = set()
    kept: set[str] = set()
    for theme, (name, variants) in HELD_DOC_LOOKS.items():
        sheet = css_cascade.Sheet(THEME_CSS[theme], HELD_VARS)
        for variant in variants:
            live, old = (held_paint(sheet, theme, variant, stale) for stale in (False, True))
            assert live and old in (live, "STALE"), (theme, variant, live, old)
            (kept if old == live else grey).add(name)
    assert not grey & kept and {side: set(names.split(", ")) for side, names in said.items()} == {"grey": grey, "its own colours": kept}, said
    told = sorted((case.name, tuple(case.page)) for case in HELD_CASES.values() if not case.oracle)
    assert told == [("lost", ("link",)), ("made-up", ("status",))]
    assert ("every state a widget can be asked about" in paragraph and
            "the two that only the page is told (its own lost link, a status the monitor never sends) to the card drawn with no guard block" in paragraph)


# ── The first answer after a lost link (#134) ──────────────────────────────────────────────────────────────────────

LINK_BACK_STATUSES = ("live", "paused", "stale")


def link_header(reading: dict[str, Any]) -> dict[str, Any]:
    """A reading of tests/webui_checks.js's linkBack without the page's part (its held cards, how often it was drawn): the
    header, Overseer's gauges and the health box's link row."""
    return {key: value for key, value in reading.items() if key not in ("held", "renders")}


@ui_only
def test_the_first_answer_after_a_lost_link_draws_the_header_and_the_page_again(checks: dict[str, Any]) -> None:
    """#134: a failed poll draws the header alone, as the lost link (#uplink[data-status=offline], #screen.is-stale, no plate,
    Refresh disabled), and while it lasts the minute's redraw raises no held card (heldOf). The first answer after it draws the
    header and the page again from the state the page has: a 304 (the state has not changed) as a 200 does. Before, the 304 only
    set the link up, so the header said the link was lost until the state next changed, and the next minute's redraw put the
    held card back under that header (in Overseer its cap plate, while #screen had no plate). The real page polled through
    poll(), in every look and with the monitor's status live, paused (the guard holds on the session: its card is held, and
    Overseer's plate is critical; its gauges mark nothing, #131) and stale (no held card, no plate): after the 304 the header,
    the gauges, the health box's link row and the held cards are what they were before the link went, the page drawn once
    more; a 304 with the link up draws neither (the header's link word, written over before it, stays); and a 200 after a lost
    link does the same as the 304."""
    got = checks["linkBack"]
    assert list(got) == [*SHIPPED_LOOKS, *STARBASE_VARIANTS, OVERSEER_LOOK]
    for look, by_status in got.items():
        assert list(by_status) == list(LINK_BACK_STATUSES), look
        for status, seen in by_status.items():
            where = (look, status)
            first, lost, minute, back = seen["first"], seen["lost"], seen["minute"], seen["back"]
            # the state's own header and page: live and paused hold the session's card, stale (old numbers) holds none
            old = status == "stale"
            assert (first["status"], first["stale"], first["refresh"]) == (status, old, False), where
            assert first["held"] == ([] if old else ["limit-session"]), where
            if look == OVERSEER_LOOK:
                assert (first["plate"], first["gauges"]) == (None if old else "critical", [[], [], []]), where
            else:
                assert (first["plate"], first["gauges"]) == (None, []), where
            # the failed poll: the header alone says the link is lost; the page is drawn again only by the minute's redraw
            assert (lost["status"], lost["stale"], lost["plate"], lost["refresh"]) == ("offline", True, None, True), where
            assert lost["word"] != first["word"] and lost["health"] != first["health"], where
            assert lost["gauges"] == ([[], [], []] if look == OVERSEER_LOOK else []), where
            assert (lost["held"], lost["renders"]) == (first["held"], first["renders"]), where
            assert link_header(minute) == link_header(lost) and (minute["held"], minute["renders"]) == ([], lost["renders"] + 1), where
            # the link back, answered 304: the header and the page as they were before the link went
            assert link_header(back) == link_header(first) and back["held"] == first["held"], where
            assert back["renders"] == minute["renders"] + 1, where
            # a 304 with the link up draws nothing
            assert seen["again"] == {**back, "word": "untouched"}, where
            # the link lost again, then back with a new state, answered 200: the same
            assert link_header(seen["lostAgain"]) == link_header(lost) and seen["minuteAgain"]["held"] == [], where
            assert link_header(seen["back200"]) == link_header(first) and seen["back200"]["held"] == first["held"], where
            assert seen["back200"]["renders"] == seen["minuteAgain"]["renders"] + 1, where


# ── Gates' case without gates.js (#101, b2) ───────────────────────────────────────────────────────────────────────

FORMATS_NATURAL_JS = r"""
const fs = require("fs");
const vm = require("vm");
const box = { console };
box.window = box;
vm.createContext(box);
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), box, { filename: "formats.js" });
const english = { language: "en", format: "en-US", clock: 12 };
const caps = box.MonitorFormats.make(english), natural = box.MonitorFormats.make(english, { names: "natural" });
const pairs = [];
const at = (f, ...args) => pairs.push([f + "(" + args.join(", ") + ")", caps[f](...args), natural[f](...args)]);
for (let day = 0; day < 366; day += 1) {
  for (const hour of [0, 9, 12, 23]) {
    const d = new Date(Date.UTC(2026, 0, 1 + day, hour, 39));
    for (const f of ["clock", "dayClock", "hour", "stamp", "monthDay", "date"]) { at(f, d.getTime()); }
    at("dayDate", d.getTime(), true);
    at("dayDate", d.getTime(), false);
  }
}
for (let i = 0; i < 12; i += 1) { at("monthYear", 2026, i); at("month", i); }
for (let i = 0; i < 7; i += 1) { at("weekday", i); }
for (const n of ["0", "1234.5", "-0.25", "1000000000"]) { at("number", n); at("percent", n); at("usd", n); }
console.log(JSON.stringify({ pairs, upper: pairs.map((p) => caps.upper(p[2])), lower: pairs.map((p) => caps.lower(p[1])) }));
"""


@ui_only
def test_englishs_natural_formats_are_its_capitals() -> None:
    """#101: Gates' English formats (formats.js' make(locale, {names: "natural"}), app.js's FMT_N) are the page's English
    formats in natural case: every date, time, weekday and month of a year, and the figures, in English's capitals are the
    page's byte for byte; each weekday and month name is its capitals' first letter and the rest lowered ("Wed", "Oct"); and
    no other word moves (a figure is the same)."""
    run = subprocess.run([node_binary(), "-e", FORMATS_NATURAL_JS, str(WEBUI / "formats.js")], capture_output=True, encoding="utf-8",
                         timeout=120, check=False, env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout)
    pairs = out["pairs"]
    assert len(pairs) == 366 * 4 * 8 + 12 * 2 + 7 + 4 * 3
    differ = [(call, caps, natural) for (call, caps, natural), upper in zip(pairs, out["upper"]) if upper != caps]
    assert not differ, differ[:5]
    names = {call: natural for call, caps, natural in pairs if call.startswith(("month(", "weekday("))}
    assert list(names.values()) == ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
                                    "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for call, caps, natural in pairs:
        words = re.findall(r"[A-Za-z]+", natural)
        assert all(w in ("AM", "PM") or w == w[0] + w[1:].lower() for w in words), (call, natural)
        if not re.search(r"[A-Za-z]", caps):
            assert natural == caps, (call, caps, natural)
    assert next(p for p in pairs if p[0].startswith("dayDate(") and p[0].endswith("true)"))[1:] == ["THU, JAN 1, 2026", "Thu, Jan 1, 2026"]


@ui_only
def test_a_gates_page_in_another_language_writes_each_chart_label_in_one_case(checks: dict[str, Any]) -> None:
    """#101: on a French, Spanish or Turkish page whose catalog has none of the charts' words, Gates writes each chart label as
    the formats and the catalog give it, and nostromo the same labels in the language's capitals: the daily chart's dates,
    Today and Avg, the calendar's months, weekdays and legend, the matrix's weekdays, the monthly bars' months, Limits' hours,
    days and Now. Each Gates month and weekday is Intl's own name as Intl writes it ("janv.", "lun."), never in capitals: before
    #101 gates.js left another language's capitals as they were (LUN., JANV.) and only set English's in sentence case."""
    found = checks["gates101"]
    for lang in ("fr", "es", "tr"):
        gates, nostromo = found["labels"][lang]["gates"], found["labels"][lang]["nostromo"]
        names = found["names"][lang]
        assert set(gates) == {"daily", "history", "monthly", "limits"}
        for chart, labels in gates.items():
            assert labels and [casing.upper(text, lang) for text in labels] == nostromo[chart] != labels, (lang, chart)
        assert "Today" in gates["daily"] and any(text.startswith("Avg ") for text in gates["daily"])
        assert "Now" in gates["limits"] and {"Less", "More"} <= set(gates["history"])
        assert set(names["weekdays"]) <= set(gates["history"]) and set(names["weekdays"]) <= set(gates["limits"])
        months = {text.split(" ")[0] for text in gates["monthly"] + gates["history"] if not re.search(r"\d.*[$%×]", text)}
        assert set(names["months"]) <= months, (lang, sorted(months))
        for text in gates["daily"] + gates["history"] + gates["monthly"] + gates["limits"]:
            letters = re.sub(r"[^\w]|\d|_", "", text)
            assert len(letters) < 2 or letters != casing.upper(letters, lang), (lang, text)     # never all capitals


@ui_only
def test_gates_keeps_a_french_month_and_a_turkish_capital_whole(checks: dict[str, Any]) -> None:
    """#101: Cost's cycle range on a Gates page is the formats' own text in the catalog's span (format.span: English's
    "{start} - {end}" where the test's French catalog has none of its own): "1 déc. - 1 janv." in French where nostromo writes "1 DÉC. - 1
    JANV."; English's "Dec 1 - Jan 1" in Gates, "DEC 1 - JAN 1" elsewhere. A Turkish catalog's word with a dotted capital is
    shown as stored in gates ("İleri", never a small i with a combining dot), in Turkish capitals in nostromo ("İLERİ")."""
    found = checks["gates101"]
    assert found["range"] == {"fr-gates": "1 déc. - 1 janv.", "fr-nostromo": "1 DÉC. - 1 JANV.", "es-gates": "1 dic - 1 ene",
                              "es-nostromo": "1 DIC - 1 ENE", "tr-gates": "1 Ara - 1 Oca", "tr-nostromo": "1 ARA - 1 OCA",
                              "en-gates": "Dec 1 - Jan 1", "en-nostromo": "DEC 1 - JAN 1"}
    gates, nostromo = found["turkish"]["gates"], found["turkish"]["nostromo"]
    assert {"İz", "İleri"} <= set(gates["history"]) and {"İZ", "İLERİ"} <= set(nostromo["history"])
    assert "Bugün" in gates["daily"] and "BUGÜN" in nostromo["daily"]
    assert all("\u0307" not in text and unicodedata.normalize("NFC", text) == text for chart in gates.values() for text in chart)


@ui_only
def test_the_label_rule_is_for_englishs_identity_text_only(checks: dict[str, Any]) -> None:
    """#101: Gates shows English's identity labels (the data layer's capitals: a limit's label, a plan's name, the guard's over
    label, a kind with no words) by labelCase: the first letter upper and the rest lower, but a magnitude after its digits
    (Sonnet 1M) and each word of the limit's name that has a capital after its first letter, as the data gave it (API, GitHub:
    never "Api weekly"). nostromo shows them as the data gives them, in capitals. The attributes that say a label (the Limits
    card's name) keep today's capitals in every look. On a French page a catalog word and a name are never re-cased (a French
    tag with an acronym, a name with inner capitals); only English's identity text is. An id no table words (made up: the
    windows table's row and a colour button's three letters) is labelCase's in gates and in capitals in night_city and
    nostromo; an id's acronym with no name to keep it by is lowered (Api_week)."""
    rule = checks["gates101"]["rule"]
    assert rule["gates"]["tags"] == {"fable": "Fable weekly", "api": "API weekly", "github": "GitHub weekly", "sonnet": "Sonnet 1M weekly",
                                     "surface": "Claude_code weekly", "session": "Session", "kind": "Weekly api thing"}
    assert rule["nostromo"]["tags"] == {"fable": "FABLE WEEKLY", "api": "API WEEKLY", "github": "GITHUB WEEKLY", "sonnet": "SONNET 1M WEEKLY",
                                        "surface": "CLAUDE_CODE WEEKLY", "session": "SESSION", "kind": "WEEKLY API THING"}
    assert rule["gates"]["cards"] == rule["nostromo"]["cards"] == {name: tag for name, tag in rule["nostromo"]["tags"].items() if name != "kind"}
    assert rule["gates"]["plans"] == {"Max 5x": "Max 5x", "Team Premium": "Team premium", "Pro": "Pro", "Context 1M": "Context 1M"}
    assert rule["nostromo"]["plans"] == {"Max 5x": "MAX 5X", "Team Premium": "TEAM PREMIUM", "Pro": "PRO", "Context 1M": "CONTEXT 1M"}
    assert rule["gates"]["over"] == {"api": "API weekly", "code": "Claude code weekly"}
    assert rule["nostromo"]["over"] == {"api": "API WEEKLY", "code": "CLAUDE CODE WEEKLY"}
    french = {"fable": "Fable : semaine", "api": "API : semaine", "github": "GitHub : semaine", "sonnet": "Sonnet 1M : semaine",
              "surface": "claude_code : semaine", "session": "Fenêtre de 5 h (IA)"}
    for look in ("frGates", "frNostromo"):
        assert {name: tag for name, tag in rule[look]["tags"].items() if name != "kind"} == french == rule[look]["cards"], look
        assert rule[look]["over"] == {"api": "API : semaine", "code": "Claude Code : semaine"}, look
    assert rule["frGates"]["tags"]["kind"] == "Weekly api thing" and rule["frNostromo"]["tags"]["kind"] == "WEEKLY API THING"
    assert rule["frGates"]["plans"] == rule["gates"]["plans"] and rule["frNostromo"]["plans"] == rule["nostromo"]["plans"]
    unknown = checks["gates101"]["unknown"]
    assert unknown["gates"] == {"windows": {"fortnight": "Fortnight", "api_week": "Api_week"}, "accent": "Cya"}
    for look in ("night_city", "nostromo"):
        assert unknown[look] == {"windows": {"fortnight": "FORTNIGHT", "api_week": "API_WEEK"}, "accent": "CYA"}, look


def test_the_sidebars_colour_words_are_stored_as_gates_shows_them() -> None:
    """#101: Gates' sidebar shows its seven colour words as the catalog stores them (no script re-cases them now), so English
    stores them as Gates showed them: three letters, the first a capital (Sys, Blu, ...), and each note says so."""
    short = {key: value for key, value in ENGLISH_CATALOG.items() if key.startswith("nav.colour.short.")}
    assert list(short.values()) == ["Sys", "Blu", "Tea", "Pur", "Ros", "Org", "Grn"]
    for key, value in short.items():
        assert len(value) == 3 and value == value[0].upper() + value[1:].lower(), key
        note = ENGLISH_CATALOG["_note." + key]
        assert "the first a capital, as Gates shows them" in note and "sentence case" not in note, key

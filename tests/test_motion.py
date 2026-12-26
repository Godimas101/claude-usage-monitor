"""The dashboard's motion layer: motion.js, motion.css and the three themes' motion sheets and scripts.

Two kinds of test. The static ones read the files: what may loop, what may animate, that every rule is scoped to its theme
and its hover only where hover exists, that no hover rule moves, clips or animates its own target on :hover alone (it hangs
on the marks motion.js sets once per entry of the pointer), that motion stops for reduced motion, the Fluent numbers of the
Gates loading screen, the budgets, and the hygiene the rest of the dashboard's scripts keep. The node ones run motion.js on a
minimal fake DOM (no browser) and check the engine itself: the easing, the figure formats, the roller, the typer, the decoder,
the job loop, reduced motion (the setting and the OS preference, also switched on while something plays), the once-per-session
boot flags, the stagger clamp and the hover marks (an entry, a card that moves off a resting pointer and back, the cool-down).
They start node, so they need USAGE_MONITOR_UI_TESTS=1 like every test that starts a process.

What the motion looks like in a real browser (frames, boots, performance) is checked by hand with Playwright; see
docs/UI_ARCHITECTURE.md, "Motion". The hover rule has a probe of its own that drives a real Chromium against the dev server:
tests/browser/hover_probe.js, and reduced motion under the pointer another, tests/browser/still_probe.js (neither part of pytest).
"""
from __future__ import annotations

import ast
import hashlib
import json
import operator
import os
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

import added_themes
import css_cascade
from usage_monitor import i18n, paths, themes

WEBUI = paths.resource_dir() / "usage_monitor" / "webui"
UI_TESTS = os.environ.get("USAGE_MONITOR_UI_TESTS") == "1"
ui_only = pytest.mark.skipif(not UI_TESTS, reason="needs USAGE_MONITOR_UI_TESTS=1 (starts a child process)")
# A child process of a test must not open a console window on the desktop of whoever runs the tests.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

THEME_IDS = added_themes.with_file(".motion.css")          # the themes with a motion sheet, and those with a script: a new theme's
SCRIPT_IDS = added_themes.with_file(".js")                 # files are held from the day they land
MOTION_CSS = ["motion.css"] + [f"themes/{theme_id}.motion.css" for theme_id in THEME_IDS]
SCRIPTS = ["motion.js"] + [f"themes/{theme_id}.js" for theme_id in SCRIPT_IDS]


def read(name: str) -> str:
    return (WEBUI / name).read_text(encoding="utf-8")


def strip_js_comments(text: str) -> str:
    """The source without /* */ blocks and whole-line // comments (a // inside a string, as in a URL, stays)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def strip_css_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def split_selectors(selector: str) -> list[str]:
    """A selector list split at its top-level commas (the commas inside :is(), :where(), :not() stay)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(selector):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(selector[start:i].strip())
            start = i + 1
    parts.append(selector[start:].strip())
    return [p for p in parts if p]


class Rule:
    """One CSS block: its header (a selector list or an at-rule), the at-rules around it and its text."""

    def __init__(self, header: str, ancestors: tuple[str, ...], body: str) -> None:
        self.header = " ".join(header.split())
        self.ancestors = ancestors
        self.body = body

    @property
    def is_style_rule(self) -> bool:
        return not self.header.startswith("@")


def css_rules(css: str) -> list[Rule]:
    """Every block of a stylesheet, depth first. @media and @supports are entered (their rules carry them as ancestors);
    @keyframes, @property and the like are listed but their content is not read as rules."""
    css = strip_css_comments(css)
    rules: list[Rule] = []

    def walk(text: str, stack: tuple[str, ...]) -> None:
        i, n, start = 0, len(text), 0
        while i < n:
            ch = text[i]
            if ch == "{":
                header = text[start:i].strip()
                depth, j = 1, i + 1
                while j < n and depth:
                    depth += {"{": 1, "}": -1}.get(text[j], 0)
                    j += 1
                body = text[i + 1:j - 1]
                rules.append(Rule(header, stack, body))
                if header.startswith(("@media", "@supports")):
                    walk(body, stack + (" ".join(header.split()),))
                i, start = j, j
                continue
            if ch == ";":
                start = i + 1
            i += 1

    walk(css, ())
    return rules


CSS = {name: css_rules(read(name)) for name in MOTION_CSS}


# ── The files are there ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("name", MOTION_CSS + SCRIPTS)
def test_the_motion_files_exist(name: str) -> None:
    assert (WEBUI / name).is_file() and (WEBUI / name).stat().st_size > 500


@pytest.mark.parametrize("name", SCRIPTS[1:])
def test_a_theme_script_takes_the_engine_as_optional(name: str) -> None:
    """The source half: every theme script reads the engine as `window.USAGE_MONITOR_FX || null` and makes its director only when there is
    one. That a script then really works without it is test_a_theme_script_runs_without_the_engine, which runs it."""
    code = read(name)
    assert re.search(r"var FX = window\.USAGE_MONITOR_FX \|\| null;", code)
    assert "FX ? FX.director(" in code


# The looks whose arrive hook is a function of their own, by its name (#129: Overseer's fades a card's numbers that changed in
# place). It hands the card to the engine first, as every other look's hook is the engine's own (FX.noticeCard), so a card
# filled in place still lands its placeholders; test_overseers_numbers_fade_in_when_they_change_in_place_... runs it.
OWN_ARRIVE = {"overseer": "arrived"}


@pytest.mark.parametrize("theme_id", SCRIPT_IDS)
def test_a_theme_script_gives_the_page_its_three_hooks(theme_id: str) -> None:
    code = read(f"themes/{theme_id}.js")
    assert f"USAGE_MONITOR_THEME_FX.{theme_id} = {{ start: start }}" in code
    arrive = OWN_ARRIVE.get(theme_id, "FX.noticeCard")
    for hook, source in (("enter", "dir.enter"), ("cancel", "dir.cancel"), ("arrive", arrive)):
        assert re.search(rf"USAGE_MONITOR_THEME_FX\.{theme_id}\.{hook} = {re.escape(source)};", code), (theme_id, hook)
    if theme_id in OWN_ARRIVE:
        first = re.search(rf"\n  function {arrive}\(card\) \{{\n\s*([^\n]*)\n", code)
        assert first and first.group(1) == "FX.noticeCard();", theme_id


def test_the_engine_exports_what_the_theme_scripts_use() -> None:
    code = read("motion.js")
    for name in ("FX.director", "FX.boot", "FX.watch", "FX.arrive", "FX.arriveIn", "FX.onReduced", "FX.noticeCard", "FX.jobs",
                 "FX.roller", "FX.typer", "FX.decoder", "FX.prepare", "FX.text", "FX.ghost", "FX.ease", "FX.easeInv"):
        assert re.search(rf"{re.escape(name)}\s*=", code), name
    used = set(re.findall(r"\bFX\.([A-Za-z]+)", "".join(read(f"themes/{t}.js") for t in SCRIPT_IDS)))
    assert used <= set(re.findall(r"\bFX\.([A-Za-z]+)\s*=", code)) | {"boot", "text"}, sorted(used)


# ── Hygiene the scripts keep ──────────────────────────────────────────────────────

@pytest.mark.parametrize("name", SCRIPTS)
def test_the_motion_scripts_carry_no_inline_handlers_dynamic_code_or_literal_colours(name: str) -> None:
    code = strip_js_comments(read(name))
    assert not re.search(r"""\bon[a-z]+\s*=\s*["']""", code), "an inline event handler (the CSP forbids it)"
    assert "eval(" not in code and "new Function" not in code and "javascript:" not in code and "document.write" not in code
    assert not re.search(r"\b(console\.log|debugger)\b", code)
    assert not re.search(r"\b(TODO|FIXME|XXX)\b", read(name))
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", code), "colours come from CSS variables"
    assert not re.findall(r"https?://", code), "the layer makes no requests"


@pytest.mark.parametrize("name", SCRIPTS)
def test_the_motion_scripts_use_storage_only_for_the_boot_flags_and_guard_it(name: str) -> None:
    code = strip_js_comments(read(name))
    assert "localStorage" not in code
    for m in re.finditer(r"sessionStorage\.", code):
        assert "try {" in code[max(0, m.start() - 260):m.start()], "storage used outside a try block"
    keys = set(re.findall(r'"([a-z]+-boot-session)"', code))
    assert keys <= {"nm-boot-session", "nc-boot-session", "g-boot-session", "sb-boot-session", "ov-boot-session"}


@pytest.mark.parametrize("name", MOTION_CSS)
def test_the_motion_sheets_hold_no_literal_colours_requests_or_imports(name: str) -> None:
    css = strip_css_comments(read(name))
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", css), "colours come from the theme's variables"
    assert not re.search(r"@import|url\(|https?://", css)


# ── Reduced motion ────────────────────────────────────────────────────────────────

def test_the_shared_sheet_stops_every_animation_for_reduced_motion() -> None:
    rules = CSS["motion.css"]
    setting = [r for r in rules if r.is_style_rule and r.header.startswith('html[data-reduce-motion="1"] *')]
    assert setting and all("animation: none !important" in r.body and "transition: none !important" in r.body for r in setting)
    media = [r for r in rules if r.header.startswith("@media (prefers-reduced-motion: reduce)")]
    assert media and "animation: none !important" in media[0].body and "transition: none !important" in media[0].body


def test_nothing_in_the_layer_plays_without_the_run_class_a_placeholder_or_an_overlay() -> None:
    """Entrance motion hangs on main.fx-run (or a landing class); the rest is a placeholder, an overlay or a hover (the one-shot
    ones hang on [data-fx-play], which motion.js sets once per entry of the pointer, never on :hover). Overseer's header needles
    (#127) are two kinds more: their rise hangs on .fx-rise, which app.js puts on a gauge for the entrance that opens the
    dashboard, and a needle's turn to a new reading is a transition, not an animation."""
    allowed = re.compile(r"\.fx-run|\.fx-land|data-fx-pend|data-fx\]|data-fx-play\]|\.fx-t\b|\.nc-boot|\.nc-b-|\.g-boot|\.g-b-|"
                         r"\.g-ring|\.nm-boot|\.sb-boot|\.sb-b-|\.ov-boot|\.ov-b-|:hover|:active|\.is-typing|\.fx-u|\.mon-|\.nm-od-|"
                         r"\.nm-cmp|\.is-|\.fx-rise\b")
    for theme_id in THEME_IDS:
        for rule in CSS[f"themes/{theme_id}.motion.css"]:
            if rule.is_style_rule and re.search(r"(?<![-\w])animation(-name)?\s*:", rule.body):
                assert allowed.search(rule.header), (theme_id, rule.header)


# ── Reduced motion under the pointer (#120) ───────────────────────────────────────
# The guards above stop animations and transitions, which leaves a plain transform or size under :hover, :active or a hover
# mark jumping instead of easing. So a pointer-state rule that moves or resizes anything sits behind both guards: the setting
# (:not([data-reduce-motion="1"]) on its root compound) and the system's preference (an @media that holds only with
# (prefers-reduced-motion: no-preference)). Its look (colour, border, shadow, filter) stays outside them.

# the hover marks with or without a value (motion.js sets them empty: [data-fx-hot=""] matches too); any case, as a browser reads
# the pseudo-classes and HTML attribute names
POINTER_STATE = re.compile(r":hover|:active|:focus(?:-visible|-within)?(?![-\w])|\[\s*data-fx-(?:hot|play)\s*(?:[~|^$*]?=[^\]]*)?\]",
                           re.I)
# What moves a thing or resizes it (and so moves what is beside it), for the properties listed here: a transform, a position,
# a size (physical, logical, an aspect ratio, an SVG shape's geometry), a margin or padding, a gap, a flex or grid size, a font
# and its metrics, a text indent, a border's width. A colour, a border's colour, a shadow, an outline, a filter and an SVG
# stroke's width are feedback, not motion.
MOVES_OR_RESIZES = re.compile(r"transform|translate|scale|rotate|zoom|top|left|right|bottom|inset(-[a-z-]+)?|width|height|"
                              r"(min|max)-(width|height)|(min-|max-)?(block|inline)-size|aspect-ratio|r|rx|ry|cx|cy|x|y|d|"
                              r"margin(-[a-z-]+)?|padding(-[a-z-]+)?|(row-|column-|grid-(row-|column-)?)?gap|"
                              r"flex(-basis|-grow|-shrink)?|grid-template(-[a-z]+)?|font|font-size|font-weight|letter-spacing|"
                              r"word-spacing|text-indent|line-height|border(-[a-z]+)*-width")
BORDER_SHORTHAND = re.compile(r"border(-(top|right|bottom|left|block|inline)(-(start|end))?)?")
BORDER_STYLE = re.compile(r"border(-[a-z]+)*-style")
# a border shorthand's literal width (a lone 0 too; values are whitespace-normalised), and a border taken away
A_WIDTH = re.compile(r"\d(px|em|rem|ex|ch|pt|vw|vh)\b|\b(thin|medium|thick)\b|(?:^|\s)0(?=\s|$)")
NO_BORDER = re.compile(r"\b(none|hidden)\b")
SETTING_OFF = ':not([data-reduce-motion="1"])'
# a selector's first compound when it is the root: html or :root, then attributes and pseudo-classes, with one level of
# parentheses inside a pseudo-class's own (the Outside English prefix, :root:not(:lang(en)))
ROOT_COMPOUND = re.compile(r"(?:html|:root)(?:\[[^\]]*\]|:[\w-]+(?:\((?:[^()]|\([^()]*\))*\))?)*")


def declarations(body: str) -> list[tuple[str, str]]:
    """A rule's declarations as (property, value)."""
    out = []
    for part in body.split(";"):
        prop, colon, value = part.partition(":")
        if colon and prop.strip():
            out.append((prop.strip().lower(), " ".join(value.split())))
    return out


def is_a_move(prop: str, value: str, moving_variables: set[str]) -> bool:
    if prop.startswith("--"):
        return prop in moving_variables
    if BORDER_SHORTHAND.fullmatch(prop):
        return bool(A_WIDTH.search(value) or NO_BORDER.search(value))
    if BORDER_STYLE.fullmatch(prop):
        return bool(NO_BORDER.search(value))
    return bool(MOVES_OR_RESIZES.fullmatch(prop))


def js_strings(code: str) -> list[str]:
    """The double-quoted string literals of a piece of script (its whole-line // comments left out), unescaped."""
    code = re.sub(r"(?m)^\s*//.*$", "", code)
    return [re.sub(r"\\(.)", r"\1", s) for s in re.findall(r'"((?:[^"\\]|\\.)*)"', code)]


def injected_css() -> dict[str, str]:
    """The CSS the scripts put in the page: charts.js's STYLE, app.js's BASE_CSS and the rule gates.js writes per accent
    (its pieces joined: the selector and the custom property it sets)."""
    charts = re.search(r"var STYLE = \[(.*?)\]\.join\(", read("charts.js"), re.S)
    base = re.search(r"var BASE_CSS = \[(.*?)\]\.join\(", read("app.js"), re.S)
    swatch = re.search(r"rules\.push\((.*?)\);", read("themes/gates.js"), re.S)
    assert charts and base and swatch
    return {"charts.js": "\n".join(js_strings(charts.group(1))), "app.js": "\n".join(js_strings(base.group(1))),
            "themes/gates.js": "".join(js_strings(swatch.group(1)))}


def page_sheets() -> dict[str, str]:
    """Every stylesheet of the page (webui/**/*.css, by its path) and the CSS its scripts inject."""
    sheets = {p.relative_to(WEBUI).as_posix(): p.read_text(encoding="utf-8") for p in sorted(WEBUI.rglob("*.css"))}
    return {**sheets, **injected_css()}


def moving_variables(sheets: dict[str, str]) -> set[str]:
    """The custom properties that a move reads (var(--x) in a transform, a size, a font, ...): a pointer state that sets one moves
    too. A border shorthand with a literal width reads only its colour (and style) from a var, so those are not moves; one with
    no literal width may read its width from a var, so its vars count."""
    found: set[str] = set()
    for css in sheets.values():
        for rule in css_rules(css):
            if rule.is_style_rule:
                for prop, value in declarations(rule.body):
                    if MOVES_OR_RESIZES.fullmatch(prop) or (BORDER_SHORTHAND.fullmatch(prop) and not A_WIDTH.search(value)):
                        found |= set(re.findall(r"var\(\s*(--[\w-]+)", value))
    return found


def pointer_moves(sheets: dict[str, str]) -> list[tuple[str, str, Rule]]:
    """(sheet, selector, rule) of each pointer-state rule that moves or resizes something, sheet by sheet in source order."""
    moving = moving_variables(sheets)
    out = []
    for name, css in sorted(sheets.items()):
        for rule in css_rules(css):
            if rule.is_style_rule and POINTER_STATE.search(rule.header) \
                    and any(is_a_move(prop, value, moving) for prop, value in declarations(rule.body)):
                out += [(name, selector, rule) for selector in split_selectors(rule.header)]
    return out


def waits_for_motion(ancestors: tuple[str, ...]) -> bool:
    """An @media around the rule holds only while the system asks for no reduced motion: it names
    (prefers-reduced-motion: no-preference) and nothing that would let it hold without that (a comma, or, not)."""
    return any(a.startswith("@media") and "(prefers-reduced-motion: no-preference)" in a and not re.search(r",|\bor\b|\bnot\b", a)
               for a in ancestors)


def is_guarded(selector: str, rule: Rule) -> bool:
    root = ROOT_COMPOUND.match(selector)
    return bool(root) and SETTING_OFF in root.group(0) and waits_for_motion(rule.ancestors)


def unguarded_moves(sheets: dict[str, str]) -> list[tuple[str, str]]:
    return [(name, selector) for name, selector, rule in pointer_moves(sheets) if not is_guarded(selector, rule)]


def guarded_looks(sheets: dict[str, str]) -> list[tuple[str, str, tuple[str, ...]]]:
    """(sheet, header, properties) of each pointer-state rule behind a guard that holds more than moves: a look there would stop
    following the pointer under reduced motion."""
    moving = moving_variables(sheets)
    out = []
    for name, css in sorted(sheets.items()):
        for rule in css_rules(css):
            if rule.is_style_rule and POINTER_STATE.search(rule.header) \
                    and (waits_for_motion(rule.ancestors) or SETTING_OFF in rule.header):
                stray = [prop for prop, value in declarations(rule.body) if not is_a_move(prop, value, moving)]
                if stray:
                    out.append((name, rule.header, tuple(stray)))
    return out


# at-rules whose content css_rules() reads as rules (it enters them), and those that hold no style rule
ENTERED_AT_RULES = {"@media", "@supports"}
NO_STYLE_RULES_INSIDE = {"@keyframes", "@font-face", "@property", "@page", "@counter-style", "@font-feature-values"}


def unread_blocks(sheets: dict[str, str]) -> list[tuple[str, str]]:
    """(sheet, header) of each block whose rules css_rules() cannot read: an at-rule it does not enter that can hold style rules
    (@layer, @container, @scope, @starting-style, ...) and a style rule with a rule nested in it (&:hover). A move there would
    pass the check unseen, so the check fails instead; it has to learn the form first."""
    out = []
    for name, css in sorted(sheets.items()):
        for rule in css_rules(css):
            if rule.is_style_rule:
                if "{" in rule.body:
                    out.append((name, rule.header))
            elif re.match(r"@[\w-]+", rule.header).group(0).lower() not in ENTERED_AT_RULES | NO_STYLE_RULES_INSIDE:
                out.append((name, rule.header))
    return out


# the ways a script can put CSS in the page; only the scripts injected_css() reads may use one
STYLE_INJECTION = re.compile(r"""createElement\(\s*["']style["']\s*\)|\.insertRule\(|adoptedStyleSheets|new\s+CSSStyleSheet\b""")


def style_injectors(scripts: dict[str, str]) -> set[str]:
    return {name for name, code in scripts.items() if STYLE_INJECTION.search(code)}


def test_nothing_under_the_pointer_moves_or_resizes_under_reduced_motion() -> None:
    """A rule on a pointer state (:hover, :active, :focus, :focus-visible, :focus-within, [data-fx-hot], [data-fx-play]) that
    moves or resizes something sits behind both guards, in every sheet of the page and in the CSS its scripts inject. A move is
    a transform, translate, scale or rotate, a zoom, a position or an inset, a size (physical or logical, an aspect ratio, an
    SVG shape's geometry), a margin or a padding, a gap, a flex or grid size, a font or its size or weight, letter or word
    spacing, a text indent, line height, a border's width or its removal; or a custom property that one of those reads. CSS
    the check cannot read (an at-rule it does not enter, a nested rule, a script that injects CSS another way) fails it too.
    Before #120 the lifts, nudge, growth and presses of gates, its switch's knob and the menu nudge of nostromo moved under the
    setting and the preference alike: they only lost their easing."""
    injecting = style_injectors({p.relative_to(WEBUI).as_posix(): p.read_text(encoding="utf-8") for p in WEBUI.rglob("*.js")})
    assert injecting == set(injected_css()), f"a script that injects a style has to be read here: {sorted(injecting)}"
    unread = unread_blocks(page_sheets())
    assert not unread, f"the check cannot read these blocks: {unread}"
    unguarded = unguarded_moves(page_sheets())
    assert not unguarded, "moves under reduced motion:\n" + "\n".join(f"{name}: {selector}" for name, selector in unguarded)


GATES_MOVING = 'html[data-theme="gates"]:not([data-reduce-motion="1"])'
NOSTROMO_MOVING = 'html[data-theme="nostromo"]:not([data-reduce-motion="1"])'
HOVERING = "@media (hover: hover) and (prefers-reduced-motion: no-preference)"
MOVING = "@media (prefers-reduced-motion: no-preference)"
# (sheet, the @media around it, selector, declarations): every pointer move of the page, in source order
MOTION_MOVES = [
    ("themes/gates.css", MOVING, 'html:not([data-reduce-motion="1"]) .nm-toggle:hover .box::after', "top: 2px; width: 14px; height: 14px"),
    ("themes/gates.css", MOVING, 'html:not([data-reduce-motion="1"]) .nm-toggle:hover input:checked + .box::after', "left: 21px"),
    ("themes/gates.motion.css", HOVERING, f"{GATES_MOVING} .nm-card:is(:hover, [data-fx-hot])", "transform: translateY(-2px)"),
    ("themes/gates.motion.css", HOVERING, f"{GATES_MOVING} .nm-stat:is(:hover, [data-fx-hot])", "transform: translateY(-1px)"),
    ("themes/gates.motion.css", HOVERING, f"{GATES_MOVING} .nm-menu a:is(:hover, [data-fx-hot])", "transform: translateX(2px)"),
    ("themes/gates.motion.css", HOVERING, f"{GATES_MOVING} .nm-sw button:is(:hover, [data-fx-hot])", "transform: scale(1.12)"),
    ("themes/gates.motion.css", MOVING, f"{GATES_MOVING} .nm-card:active", "transform: translateY(-1px) scale(.992)"),
    ("themes/gates.motion.css", MOVING, f"{GATES_MOVING} .nm-menu a:active", "transform: scale(.985)"),
    ("themes/gates.motion.css", MOVING, f"{GATES_MOVING} :is(.nm-btn, .nm-refresh):active", "transform: scale(.97)"),
    ("themes/gates.motion.css", MOVING, f"{GATES_MOVING} .nm-sw button:active", "transform: scale(.94)"),
    ("themes/nostromo.motion.css", HOVERING, f"{NOSTROMO_MOVING} .nm-menu a:is(:hover, [data-fx-hot])", "transform: translateX(1px)"),
    # #80: Overseer's case (frame.css): a key's press moves its word 2 px down, the chosen key's kept at its 3 px
    ("themes/overseer.css", MOVING, 'html:not([data-reduce-motion="1"]) :is(.os-refresh, .nm-refresh, :where(.os-keys, .nm-sw) button):active:not(:disabled)',
     "padding-top: 2px"),
    ("themes/overseer.css", MOVING, 'html:not([data-reduce-motion="1"]) :is(.os-keys, .nm-sw) button.on:active:not(:disabled)', "padding-top: 3px"),
]


def test_with_motion_the_pointer_moves_what_it_always_did() -> None:
    """With motion each look moves exactly what it moved before #120 (which only put the moves behind the guards): in gates
    the card's 2 px lift, the stat tile's 1 px, the menu link's 2 px nudge, the swatch's growth, the presses, the switch's knob
    growing from 12 to 14 px; in nostromo the menu link's 1 px nudge. In overseer (#80) a key's press, its word 2 px down. A hover move only where a pointer can hover, and the
    presses after the hover moves: both have the same specificity, so a press still wins over a lift."""
    found = [(name, " ".join(rule.ancestors), selector, "; ".join(f"{p}: {v}" for p, v in declarations(rule.body)))
             for name, selector, rule in pointer_moves(page_sheets())]
    assert found == MOTION_MOVES


SWATCH_FILL = "var(--g-swatch, var(--track))"


def test_reduced_motion_keeps_the_hover_look_outside_the_guard() -> None:
    """Under reduced motion the pointer still gets an answer, at once. The guards hold moves only, never a look (a colour, a
    border, a shadow, a filter): the gates card still takes its shadow and border, the nostromo card its brightness. Where a
    move was the only answer, the gates accent swatches in the sidebar and accent tiles in Settings (they grow or shrink, nothing
    else of theirs changes), reduced motion gives them a colour instead, the buttons' hover and press mixes of the text colour
    put into their own colour: on hover and on press, under the setting and under the system's preference, and never with
    motion."""
    sheets = page_sheets()
    assert not guarded_looks(sheets)

    def looks(name: str, selector: str) -> dict[str, str]:
        """The declarations of the rule with that selector that holds under reduced motion too."""
        rules = [r for r in css_rules(sheets[name]) if r.is_style_rule and r.header == selector
                 and not any("prefers-reduced-motion" in a for a in r.ancestors) and "data-reduce-motion" not in r.header]
        assert len(rules) == 1, (name, selector, len(rules))
        return dict(declarations(rules[0].body))

    card = looks("themes/gates.motion.css", 'html[data-theme="gates"] .nm-card:is(:hover, [data-fx-hot])')
    assert "box-shadow" in card and "border-color" in card
    assert "filter" in looks("themes/nostromo.motion.css", 'html[data-theme="nostromo"] .nm-card:is(:hover, [data-fx-hot])')

    gates = [r for r in css_rules(sheets["themes/gates.css"]) if r.is_style_rule]
    buttons = {r.header: dict(declarations(r.body)) for r in gates if not r.ancestors}
    hover = buttons[".nm-btn:hover, .nm-refresh:hover"]["background"]
    press = buttons[".nm-btn:active, .nm-refresh:active"]["background"]
    assert "var(--surface-alt)" in hover and "var(--surface-alt)" in press and hover != press
    for state, mix in ((":hover", hover), (":active", press)):
        colour = mix.replace("var(--surface-alt)", SWATCH_FILL)
        for thing in (f".nm-sw button{state}", f".nm-variants .nm-btn{state}::before"):
            setting = f'html[data-reduce-motion="1"][data-g-swatches] {thing}'
            system = f"html[data-g-swatches] {thing}"
            for selector, ancestors in ((setting, ()), (system, ("@media (prefers-reduced-motion: reduce)",))):
                found = [r for r in gates if r.ancestors == ancestors and selector in split_selectors(r.header)]
                assert len(found) == 1 and declarations(found[0].body) == [("background", colour)], (selector, found and found[0].body)
    # never with motion: a pointer state that colours a round swatch or an accent tile holds only under one of the guards
    for rule in gates:
        for selector in split_selectors(rule.header):
            if "[data-g-swatches]" in selector and POINTER_STATE.search(selector):
                assert selector.startswith('html[data-reduce-motion="1"]') \
                    or "@media (prefers-reduced-motion: reduce)" in rule.ancestors, selector


GATES_SHEET_SCOPE = 'html[data-theme="gates"]'


def test_the_reduced_motion_check_finds_each_unguarded_move() -> None:
    """The check of test_nothing_under_the_pointer_moves_or_resizes_under_reduced_motion, on copies of the sheets in memory (no
    file is written), each with one rule more: it finds exactly that rule's selector (what it finds on the copy less what it
    finds on the sheets, so this holds whatever the sheets are) when the rule has no setting guard, no media query, a guard not
    on the root or a media query that holds without the preference, for the moves the check lists; and nothing for a rule that
    is guarded right or only gives feedback."""
    base = page_sheets()
    before = Counter(unguarded_moves(base))

    def found(name: str, extra: str) -> list[tuple[str, str]]:
        return sorted((Counter(unguarded_moves({**base, name: base[name] + "\n" + extra + "\n"})) - before).elements())

    g, motion, gates = GATES_SHEET_SCOPE, "themes/gates.motion.css", "themes/gates.css"
    stat = f"{g} .nm-stat:is(:hover, [data-fx-hot])"
    assert found(motion, f"{HOVERING} {{ {stat} {{ transform: translateY(-1px); }} }}") == [(motion, stat)]   # no setting guard
    press = f"{GATES_MOVING} .nm-card:active"
    assert found(motion, f"{press} {{ transform: scale(.99); }}") == [(motion, press)]                       # no media
    link = f'{g} :not([data-reduce-motion="1"]) .nm-menu a:is(:hover, [data-fx-hot])'
    assert found(motion, f"{HOVERING} {{ {link} {{ transform: translateX(2px); }} }}") == [(motion, link)]    # not on the root
    card = f"{GATES_MOVING} .nm-card:is(:hover, [data-fx-hot])"
    for media in ("@media (hover: hover), (prefers-reduced-motion: no-preference)",                          # holds without it
                  "@media not all and (prefers-reduced-motion: no-preference)",
                  "@media (hover: hover) or (prefers-reduced-motion: no-preference)"):
        assert found(motion, f"{media} {{ {card} {{ transform: translateY(-2px); }} }}") == [(motion, card)], media
    night_city = "themes/night_city.css"
    assert found(night_city, ".nm-btn:focus-visible { transform: scale(1.02); }") == [(night_city, ".nm-btn:focus-visible")]
    for declaration in ("border-width: 2px", "border: 2px solid var(--g-accent)", "font-weight: 600", "font: 600 14px/20px serif",
                        "margin-left: 2px", "min-height: 40px", "inset-inline-start: 1px", "letter-spacing: .02em"):
        assert found(gates, f".nm-seg button:hover {{ {declaration}; }}") == [(gates, ".nm-seg button:hover")], declaration
    lift = ".nm-stat { translate: 0 var(--g-lift, 0); }\n.nm-stat:hover { --g-lift: -1px; }"
    assert found(gates, lift) == [(gates, ".nm-stat:hover")]                                                   # through a variable
    assert found("charts.js", ".mon-col:hover .mon-mark{transform:scaleY(1.05)}") == [("charts.js", ".mon-col:hover .mon-mark")]
    assert found("app.js", ".nm-cells:hover{height:12px}") == [("app.js", ".nm-cells:hover")]
    # guarded right (the Outside English prefix too), or feedback only: nothing
    assert found(motion, f"{HOVERING} {{ {card} {{ transform: translateY(-2px); }} }}") == []
    outside_english = ':root:not(:lang(en)):not([data-reduce-motion="1"]) .nm-menu a:hover'
    assert found(gates, f"{MOVING} {{ {outside_english} {{ padding-left: 14px; }} }}") == []
    feedback = "color: var(--text); border-color: var(--g-accent); box-shadow: 0 0 0 1px var(--g-accent); outline-width: 2px"
    assert found(gates, f".nm-seg button:hover {{ {feedback}; filter: brightness(1.1); --oc: var(--g-accent); }}") == []
    assert found("charts.js", ".mon-dot.mon-item:hover{stroke-width:3}") == []


def added(check, base: dict[str, str], name: str, extra: str) -> list:
    """What check() finds on a copy of the sheets with one rule more in sheet name, less what it finds on the sheets."""
    before = Counter(check(base))
    return sorted((Counter(check({**base, name: base[name] + "\n" + extra + "\n"})) - before).elements())


def test_the_reduced_motion_check_reads_every_form_of_a_move() -> None:
    """The same checks on copies in memory, for the forms review found missing: a logical size, an aspect ratio, an SVG shape's
    geometry, a gap, a flex or grid size, a text indent, word spacing and a border taken away are moves; a hover mark with a
    value and a pseudo-class in capitals are pointer states; a colour variable is not a move, unless a border shorthand with no
    literal width may read its width from it; a look behind a guard is found; a block the walker cannot read (@layer,
    @container, @scope, a nested rule) and a script that injects CSS another way fail the check."""
    base = page_sheets()
    g, motion, gates, night_city = GATES_SHEET_SCOPE, "themes/gates.motion.css", "themes/gates.css", "themes/night_city.motion.css"
    seg = ".nm-seg button:hover"
    for declaration in ("block-size: 30px", "inline-size: 40px", "min-block-size: 30px", "aspect-ratio: 2", "gap: 12px",
                        "row-gap: 4px", "flex: 0 0 30px", "flex-basis: 30px", "grid-template-columns: 1fr 2fr",
                        "text-indent: 3px", "word-spacing: 3px", "border: none", "border: 0", "border-style: none"):
        assert added(unguarded_moves, base, gates, f"{seg} {{ {declaration}; }}") == [(gates, seg)], declaration
    assert added(unguarded_moves, base, "charts.js", ".mon-dot.mon-item:hover{r:4}") == [("charts.js", ".mon-dot.mon-item:hover")]
    row = 'html[data-theme="night_city"] .nm-card:hover .nm-row2'
    assert added(unguarded_moves, base, night_city, f"@media (hover: hover) {{ {row} {{ gap: 12px; }} }}") == [(night_city, row)]
    for selector in (f'{g} .nm-stat[data-fx-hot=""]', f"{g} .nm-stat[ data-fx-hot ]", f"{g} .nm-seg button:HOVER"):
        assert added(unguarded_moves, base, motion, f"@media (hover: hover) {{ {selector} {{ transform: translateY(-1px); }} }}") \
            == [(motion, selector)], selector
    # feedback, and colour variables (a border shorthand with a literal width reads only its colour from them): nothing
    assert added(unguarded_moves, base, gates, f"{seg} {{ border-color: var(--g-accent); border-style: solid; outline-width: 2px; }}") == []
    assert added(unguarded_moves, base, gates, f"{g} .nm-card:hover {{ --border: var(--g-accent); }}") == []
    assert added(unguarded_moves, base, gates, ".nm-btn:hover { --g-accent: red; }") == []
    assert added(unguarded_moves, base, gates, ".x { border: var(--bw) solid var(--border); }\n.x:hover { --bw: 2px; }") \
        == [(gates, ".x:hover")]
    # a look behind a guard, a colour variable too
    guarded = f'html:not([data-reduce-motion="1"]) {seg}'
    assert added(guarded_looks, base, gates, f"{MOVING} {{ {guarded} {{ --border: var(--g-accent); }} }}") \
        == [(gates, guarded, ("--border",))]
    # what the walker cannot read
    lift = ".nm-card:hover { transform: translateY(-2px); }"
    for block, header in ((f"@layer hover {{ {lift} }}", "@layer hover"),
                          (f"@container (min-width: 1px) {{ {lift} }}", "@container (min-width: 1px)"),
                          (f"@scope (.nm-main) {{ {lift} }}", "@scope (.nm-main)"),
                          (".nm-menu a { &:hover { transform: translateX(2px); } }", ".nm-menu a")):
        assert added(unread_blocks, base, motion, block) == [(motion, header)], block
    scripts = {"a.js": "var s = new CSSStyleSheet();", "b.js": "sheet.insertRule(rule, 0);", "c.js": "document.adoptedStyleSheets = [s];",
               "d.js": "var s = document.createElement('style');", "e.js": 'el.style.transform = "scale(1.1)";'}
    assert style_injectors(scripts) == {"a.js", "b.js", "c.js", "d.js"}


# The gates hover and press rules outside the guards keep their timing (acceptance 2: the lift, the spring and the presses are
# unchanged): header -> (the @media around it, transition-duration, transition-timing-function)
GATES_TIMING = {
    f"{GATES_SHEET_SCOPE} .nm-card:is(:hover, [data-fx-hot])":
        ("@media (hover: hover)", "420ms, 260ms, 160ms", "var(--gx-spring), var(--gx-out), var(--gx-out)"),
    f"{GATES_SHEET_SCOPE} .nm-stat:is(:hover, [data-fx-hot])":
        ("@media (hover: hover)", "320ms, 220ms, 160ms", "var(--gx-spring-s), var(--gx-out), var(--gx-out)"),
    f"{GATES_SHEET_SCOPE} .nm-menu a:is(:hover, [data-fx-hot])": ("@media (hover: hover)", "100ms, 380ms", "linear, var(--gx-spring-s)"),
    f"{GATES_SHEET_SCOPE} .nm-sw button:is(:hover, [data-fx-hot])":
        ("@media (hover: hover)", "320ms, 160ms, 100ms", "var(--gx-spring-s), var(--gx-out), linear"),
    f"{GATES_SHEET_SCOPE} .nm-card:active": ("", "90ms", "var(--gx-out)"),
    f"{GATES_SHEET_SCOPE} .nm-menu a:active": ("", "90ms", "var(--gx-out)"),
    f"{GATES_SHEET_SCOPE} :is(.nm-btn, .nm-refresh):active": ("", "90ms", None),
    f"{GATES_SHEET_SCOPE} .nm-sw button:active": ("", "90ms", "var(--gx-out)"),
}


def test_with_motion_the_gates_lift_springs_and_the_presses_snap_as_before() -> None:
    """#120 took the moves out of these eight gates rules and left their timing: the card's lift on its spring (420 ms), the
    stat tile's (320 ms), the menu link's nudge and the swatch's growth on the small spring, and the 90 ms presses."""
    timing = sorted((rule.header, " ".join(rule.ancestors), found.get("transition-duration"), found.get("transition-timing-function"))
                    for rule in css_rules(read("themes/gates.motion.css")) if rule.is_style_rule and rule.header in GATES_TIMING
                    for found in [dict(declarations(rule.body))])
    assert timing == sorted((header, *values) for header, values in GATES_TIMING.items())


# ── What may loop, fill, animate ──────────────────────────────────────────────────

def test_only_placeholders_and_the_loading_orbit_loop() -> None:
    for theme_id in THEME_IDS:
        for rule in CSS[f"themes/{theme_id}.motion.css"]:
            if rule.is_style_rule and re.search(r"\binfinite\b", rule.body):
                assert re.search(r"data-fx-pend|\.g-ring", rule.header), (theme_id, rule.header)
    assert not [r for r in CSS["motion.css"] if re.search(r"\binfinite\b", r.body)]


def test_a_finished_animation_never_holds_a_value_on_page_content() -> None:
    """fill-mode forwards/both would keep an animated value after the entrance; only overlays and the one sweep line may."""
    allowed = re.compile(r"\.nc-boot|\.nc-b-|\.g-boot|\.g-b-|\.sb-boot|\.sb-b-|\.ov-boot|\.ov-b-|\.nm-card-in::after")
    for theme_id in THEME_IDS:
        for rule in CSS[f"themes/{theme_id}.motion.css"]:
            if rule.is_style_rule and re.search(r"\b(forwards|both)\b", rule.body):
                assert allowed.search(rule.header), (theme_id, rule.header)


CHEAP = {"transform", "opacity", "clip-path", "--t"}
# --ov-n: Overseer's needle angle (#148), a registered <angle> that turns one 2 px line by its transform, so the page draws the
# line alone again (a moving transform is the compositor's, and while it moved the page drew what came after it otherwise)
SMALL_THINGS = {"filter", "text-shadow", "box-shadow", "background-color", "background", "background-position",
                "animation-timing-function", "--ov-n"}
LAYOUT = {"width", "height", "top", "left", "right", "bottom", "margin", "padding", "font-size", "line-height", "border-width",
          "letter-spacing", "gap", "flex", "grid-template-columns", "min-width", "max-width"}


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_keyframes_animate_cheap_properties_or_small_things_and_never_layout(theme_id: str) -> None:
    seen: set[str] = set()
    for rule in CSS[f"themes/{theme_id}.motion.css"]:
        if rule.header.startswith("@keyframes"):
            seen |= set(re.findall(r"(--[a-z-]+|[a-z-]+)\s*:", rule.body))
    assert seen, "no keyframes found"
    assert not seen & LAYOUT, sorted(seen & LAYOUT)
    assert seen <= CHEAP | SMALL_THINGS, sorted(seen - CHEAP - SMALL_THINGS)
    assert seen & CHEAP >= {"transform", "opacity", "clip-path"}


def test_the_registered_property_used_for_counting_is_declared_once() -> None:
    assert len([r for r in CSS["motion.css"] if r.header.startswith("@property --t")]) == 1


def test_overseers_needle_angle_is_registered_once_and_no_sheet_moves_a_needles_transform() -> None:
    """#148: Overseer's needle turns by --ov-n, its own angle, which overseer.css registers once as an <angle> (so a transition
    and a keyframe ease it), not inherited, 0deg when the gauge has no reading. No sheet transitions or animates the needle's
    transform: a moving transform is the compositor's, and while one ran, the page drew what is painted after the needle (the
    next gauges' collars, LINK's and DATA AGE's words) on a layer of its own, otherwise rounded (tests/browser/needle_probe.js
    holds what a browser draws)."""
    sheet = re.sub(r"/\*.*?\*/", "", read("themes/overseer.css"), flags=re.S)
    found = re.findall(r"@property\s+(--[\w-]+)\s*\{([^}]*)\}", sheet)
    assert [(name, sorted(declarations(body))) for name, body in found] == [
        ("--ov-n", [("inherits", "false"), ("initial-value", "0deg"), ("syntax", '"<angle>"')])]
    assert not any("--ov-n" in r.header for name in MOTION_CSS for r in CSS[name] if r.header.startswith("@property"))
    for name in MOTION_CSS:
        for rule in CSS[name]:
            if "ov-g-needle" in rule.header:
                for prop, value in declarations(rule.body):
                    assert not (prop.startswith("transition") and "transform" in value), (name, rule.header, value)
    rise = [r for r in CSS["themes/overseer.motion.css"] if r.header == "@keyframes ovx-rise"]
    assert len(rise) == 1 and "transform" not in rise[0].body


def test_overseers_redraw_mark_draws_a_gauge_again_with_nothing_to_see() -> None:
    """#148 (its review): the end of a needle's move toggles fx-redraw on its gauge (app.js's watchOverseerNeedles,
    tests/test_webui.py), so the gauge's whole box is drawn again: at 100 % the parts of the screen drawn while the needle moved
    kept a faint seam and brighter tick edges. overseer.css gives the mark one rule and one declaration, a box shadow of no
    offset, no blur, no spread and no colour (a change of it draws the box again; nobody sees it, either way). No other rule
    of any sheet names the mark, and no other rule gives the gauge a shadow, so the mark's coming and going is always a change."""
    rules = [r for r in css_rules(read("themes/overseer.css")) if "fx-redraw" in r.header]
    assert [(r.header, r.ancestors, declarations(r.body)) for r in rules] == [
        (".nm-gauge.fx-redraw", (), [("box-shadow", "0 0 0 0 transparent")])]
    for name in MOTION_CSS + [f"themes/{theme_id}.css" for theme_id in THEME_IDS]:
        if name != "themes/overseer.css":
            assert "fx-redraw" not in strip_css_comments(read(name)), name
    shadows = [r.header for r in css_rules(read("themes/overseer.css")) if "nm-gauge" in r.header and "box-shadow" in r.body]
    assert shadows == [".nm-gauge.fx-redraw"], shadows


# ── Scope and hover ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_rule_of_a_theme_sheet_is_scoped_to_its_theme(theme_id: str) -> None:
    scope = f'html[data-theme="{theme_id}"]'
    rules = [r for r in CSS[f"themes/{theme_id}.motion.css"] if r.is_style_rule]
    assert len(rules) > 20
    for rule in rules:
        if rule.header[:1].isdigit() or rule.header in ("from", "to"):
            continue                                              # a keyframe step
        for selector in split_selectors(rule.header):
            assert selector.startswith(scope), (theme_id, selector)


HOVER_HOOK = re.compile(r":hover|\[data-fx-hot\]|\[data-fx-play\]")
# what a rule does to the thing the pointer is on (or cuts out of it): the things a hover must not hang on :hover alone
MOVES_ITS_TARGET = re.compile(r"(?<![-\w])(animation|animation-name|transform|translate|scale|rotate|clip-path)\s*:")


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_hover_effects_only_exist_where_a_pointer_can_hover(theme_id: str) -> None:
    hovered = [r for r in CSS[f"themes/{theme_id}.motion.css"] if r.is_style_rule and HOVER_HOOK.search(r.header)]
    assert hovered
    for rule in hovered:
        assert any("hover: hover" in a for a in rule.ancestors), (theme_id, rule.header)


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_no_hover_rule_moves_cuts_or_animates_its_target_on_the_pseudo_class_alone(theme_id: str) -> None:
    """A rule that moves what the pointer is on (a lift, a nudge, a settle), cuts it (Night City's tear clips slits out of the
    card) or animates it takes its own ground away: the pointer rests at an edge or on a slit, the target moves off it, :hover
    goes, the target comes back, :hover returns, and the effect starts again, as long as the pointer rests there (Night City's
    glitch played about 30 times a second on a fill bar by the edge of the "Cache and thinking" card). So such a rule hangs on
    what motion.js sets from the pointer's entries: [data-fx-play] (a one-shot, once per entry) or [data-fx-hot] (a state, kept
    while the target moves under a pointer that has not)."""
    for rule in CSS[f"themes/{theme_id}.motion.css"]:
        if rule.is_style_rule and ":hover" in rule.header and MOVES_ITS_TARGET.search(rule.body):
            assert re.search(r"\[data-fx-(hot|play)\]", rule.header), (theme_id, rule.header)


def test_no_sheet_of_the_dashboard_moves_or_animates_a_target_on_hover_alone() -> None:
    """The same rule for every other sheet: the base themes' :hover rules colour things, light a border or draw a thumb larger
    inside a control that does not move; nothing there moves, clips or animates the element that the pointer is on."""
    for sheet in sorted(WEBUI.rglob("*.css")):
        if sheet.name.endswith(".motion.css"):
            continue
        for rule in css_rules(sheet.read_text(encoding="utf-8")):
            if rule.is_style_rule and ":hover" in rule.header and MOVES_ITS_TARGET.search(rule.body):
                assert False, (sheet.name, rule.header)


@pytest.mark.parametrize("theme_id", ["night_city", "nostromo"])
def test_a_one_shot_hover_animation_waits_for_a_quiet_page_and_for_the_entrance(theme_id: str) -> None:
    """The jitter, the tear, the fringe and the settle start only when the page is neither entering (fx-run) nor just
    redrawn under a resting pointer (fx-quiet); the menu and the buttons are not page content and are not gated."""
    gated = 0
    for rule in CSS[f"themes/{theme_id}.motion.css"]:
        if rule.is_style_rule and "[data-fx-play]" in rule.header and re.search(r"\.nm-card|\.nm-stat", rule.header) \
                and re.search(r"(?<![-\w])animation\s*:", rule.body):
            gated += 1
            assert ":not(.fx-run)" in rule.header and ":not(.fx-quiet)" in rule.header, (theme_id, rule.header)
    assert gated


def test_a_card_that_the_pointer_rests_on_keeps_its_look_when_the_page_is_redrawn() -> None:
    """fx-quiet takes the motion away, not the look: Nostromo's and Gates' hover is a state with a transition, so the
    transition is what the quiet page switches off (a refresh of the data must not un-light the card under the pointer).
    The state still answers to :hover itself, so that a card the redraw just made, under a pointer that has not moved, is lit
    at once, before motion.js has heard of it."""
    for theme_id in ("nostromo", "gates"):
        rules = CSS[f"themes/{theme_id}.motion.css"]
        hover = [r for r in rules if r.is_style_rule and re.search(r"\.nm-card:is\(:hover, \[data-fx-hot\]\)$", r.header)
                 and not re.search(r"(?<![-\w])animation\s*:", r.body)]
        assert hover and all(".fx-quiet" not in r.header for r in hover), theme_id
        quiet = [r for r in rules if r.is_style_rule and ".nm-main.fx-quiet" in r.header and "transition" in r.body]
        assert quiet, theme_id


def ov_targets(variant: str = "pip", quiet: bool = False, hot: str | None = None) -> dict[str, tuple[list[css_cascade.Node], str | None, str]]:
    """What Overseer's hover lights, as index.html and app.js lay the page out (#screen > .nm-content > the nav's menu, and
    .nm-app > main#main > a card): {name: (its path from <html>, its pseudo-element, the property the hover changes)}. The
    variant is on <html>; main#main is fx-quiet on a page redrawn under a resting pointer; hot puts the pointer on each target,
    as the browser's :hover ("hover") or as motion.js's mark ("mark", data-fx-hot)."""
    node = css_cascade.node

    def target(spec: str) -> css_cascade.Node:
        found = node(spec)
        if hot == "hover":
            found.states = ("hover",)
        elif hot == "mark":
            found.attrs["data-fx-hot"] = ""
        return found

    root = [css_cascade.Node("html", attrs={"data-theme": "overseer", "data-variant": variant}), node("body"),
            node("div#screen.nm-screen"), node("div.nm-content")]
    grid = root + [node("div.nm-app"), node("main#main.nm-main" + (".fx-quiet" if quiet else "")), node("div.nm-grid")]
    card = grid + [target("section.nm-card")]
    title = card + [node("div.nm-card-in"), node("div.nm-card-t")]
    inner = grid + [node("section.nm-card"), node("div.nm-card-in")]
    menu = root + [node("nav.nm-nav"), node("div.nm-menu")]
    return {"card": (card, None, "border-color"), "its rule": (title, "::before", "background-color"),
            "its tick": (title, "::after", "background-color"), "stat tile": (inner + [target("div.nm-stat")], None, "border-color"),
            "button's frame": (inner + [target("button.nm-btn")], None, "border-color"),
            "button's word": (inner + [target("button.nm-btn")], None, "color"), "tab's word": (menu + [target("a")], None, "color"),
            "tab's number": (menu + [target("a"), node("i")], None, "color"),
            "chosen tab's number": (menu + [target("a.on"), node("i")], None, "color")}


def test_overseers_hover_steps_in_over_120_ms_and_a_quiet_page_keeps_the_look_without_it() -> None:
    """#81 (the guide's 7 and 11.5; the shared guide's fx-quiet): every look the hover lights steps in over 120 ms in two steps,
    as the widget's screens do (every transition of the motion sheet is that, or none, but one that is no hover: a header
    needle's turn to a new reading, #127's 240 ms ease-out, which
    test_overseers_needle_turns_to_a_new_reading_over_240_ms_and_jumps_under_reduced_motion holds), and on a page redrawn under
    a resting pointer (main#main.fx-quiet) the card, its head's rule and tick, a stat tile and a button take none, so their look
    is there at once; the tab row is not page content and keeps its steps. #81's review: the stat tiles' and the buttons' rule
    named #main, whose id outweighed the quiet rule (1,2,1 against 0,4,1), so on a quiet page they still eased in."""
    for rule in CSS["themes/overseer.motion.css"]:
        for prop, value in declarations(rule.body):
            if prop == "transition" and value != "none":
                if rule.header == 'html[data-theme="overseer"] .ov-g-needle':          # #127: the needle's turn, that one rule alone
                    assert value == "--ov-n 240ms ease-out", (rule.header, value)            # its angle's, #148
                    continue
                assert all(re.fullmatch(r"[a-z-]+ 120ms steps\(2, end\)", part) for part in split_selectors(value)), (rule.header, value)
    sheet = css_cascade.Sheet(read("themes/overseer.motion.css"), {}, 1184, 741, {"hover": "hover"})
    step = "{} 120ms steps(2, end)".format
    awake = {"card": step("border-color"), "its rule": step("background-color"), "its tick": step("background-color"),
             "stat tile": step("border-color") + ", " + step("color"), "button's frame": step("border-color") + ", " + step("color"),
             "tab's word": step("color"), "tab's number": step("color")}
    for quiet in (False, True):
        for name, (path, pseudo, _) in ov_targets(quiet=quiet).items():
            if name in awake:
                want = "none" if quiet and not name.startswith("tab") else awake[name]
                assert sheet.declared(path, len(path) - 1, pseudo).get("transition") == want, (name, quiet)


OV_METAL = re.compile(r"\.os-|\.nm-(?:screen|app|bar|gap|gauge|uplink|alive|refresh|sw|phos|brand|lbl|kick|health)\b|#(?:data-age|uplink)\b")


def luminance(colour: str) -> float:
    """A #rrggbb colour's relative luminance (WCAG's); transparent is below black."""
    if colour == "transparent":
        return -1.0
    found = re.fullmatch(r"#([0-9a-f]{6})", colour.strip().lower())
    assert found, colour
    rgb = [int(found.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_overseers_hover_lights_the_screens_one_step_up_in_every_colour_and_never_the_metal() -> None:
    """#81 (the guide's 7, 7.1 and 11.5): the hover lights a screen's lines and leaves the grey metal as it is. Every hover rule
    of the motion sheet changes a colour (a border, a rule, a word) of a card, its head's rule and tick, a stat tile, a button
    or a tab, never of the case, a key, the knob, a gauge, a printed word or the header's screens (REFRESH's and the colour
    keys' faces keep the approved frame's own lightening, overseer.css). Asked of a cascade of overseer.css and the motion
    sheet in each of the five colours, under the pointer (:hover) and under motion.js's mark (data-fx-hot), each of those looks
    is brighter than at rest: a tab's number steps from text_dim to text, or to text_bright where the two are one colour (Boy,
    Rocket, Hot Rod and Tesla), as the widget's words do; the chosen tab's number is text_bright and stays."""
    hovered = [r for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and HOVER_HOOK.search(r.header)]
    assert len(hovered) >= 7
    for rule in hovered:
        assert not OV_METAL.search(rule.header), rule.header
        assert {prop for prop, _ in declarations(rule.body)} <= {"border-color", "background-color", "color"}, rule.header
    theme = json.loads((paths.resource_dir() / "usage_monitor" / "themes" / "overseer.json").read_text(encoding="utf-8"))
    css = read("themes/overseer.css") + "\n" + read("themes/overseer.motion.css")
    assert [v["id"] for v in theme["variants"]] == ["boy", "pip", "rocket", "hotrod", "tesla"]
    for variant in theme["variants"]:
        tokens = {"--" + name.replace("_", "-"): colour for name, colour in variant["colors"].items()}
        sheet = css_cascade.Sheet(css, tokens, 1184, 741, {"hover": "hover"})
        for hot in ("hover", "mark"):
            lit = ov_targets(variant["id"], hot=hot)
            for name, (path, pseudo, prop) in ov_targets(variant["id"]).items():
                before = sheet.value(path, prop, pseudo) or sheet.value(path, prop.replace("-color", ""), pseudo)
                after = sheet.value(lit[name][0], prop, pseudo)
                if name == "chosen tab's number":
                    assert before == after == tokens["--text-bright"], (variant["id"], hot, before, after)
                else:
                    assert luminance(after) > luminance(before), (variant["id"], hot, name, before, after)


def hover_targets() -> list[str]:
    """The selector list motion.js sets the hover marks on."""
    match = re.search(r'var HOVER_TARGETS = "([^"]+)";', read("motion.js"))
    assert match, "motion.js has no HOVER_TARGETS"
    return [part.strip() for part in match.group(1).split(",")]


def test_the_sheets_hang_hover_effects_on_marks_that_motion_js_sets_on_exactly_the_things_they_style() -> None:
    script = strip_js_comments(read("motion.js"))
    assert 'setAttribute("data-fx-hot"' in script and 'setAttribute("data-fx-play"' in script
    assert 'removeAttribute("data-fx-hot")' in script and 'removeAttribute("data-fx-play")' in script
    targets = hover_targets()
    # the one thing in the markup that is a card, a stat tile, a menu link or a button is a target; nothing else is
    assert targets == [".nm-card", ".nm-stat", ".nm-menu a", ".nm-refresh", ".nm-sw button", ".nm-btn"]
    for theme_id in THEME_IDS:
        for rule in CSS[f"themes/{theme_id}.motion.css"]:
            if rule.is_style_rule and re.search(r"\[data-fx-(hot|play)\]", rule.header):
                # a theme that hangs a hover on a new kind of element has to add it to HOVER_TARGETS (and to the list above)
                assert any(target in rule.header for target in targets), (theme_id, rule.header)


def test_every_one_shot_is_finite_and_ends_before_motion_js_takes_its_mark_off() -> None:
    play_ms = int(re.search(r"var PLAY_MS = (\d+);", read("motion.js")).group(1))
    seen = 0
    for theme_id in THEME_IDS:
        for rule in CSS[f"themes/{theme_id}.motion.css"]:
            if not (rule.is_style_rule and "[data-fx-play]" in rule.header):
                continue
            value = re.search(r"(?<![-\w])animation\s*:\s*([^;]+)", rule.body)
            assert value, (theme_id, rule.header)
            for one in split_selectors(value.group(1)):              # the comma-separated animations of the shorthand
                seen += 1
                assert "infinite" not in one and one.split()[-1] == "1", (theme_id, one)
                assert int(re.search(r"(\d+)ms", one).group(1)) <= play_ms - 100, (theme_id, one, play_ms)
    assert seen >= 7


def test_the_hover_marks_come_from_pointerenter_of_the_target_and_never_from_a_bubbling_mouseover() -> None:
    """pointerenter does not bubble, which is the point: a bar coming under the pointer is not a new entry of the card. The
    capturing listener on the document is how a non-bubbling event of every element is heard once."""
    script = strip_js_comments(read("motion.js"))
    assert 'document.addEventListener("pointerenter", onPointerEnter, true)' in script
    assert 'document.addEventListener("pointerleave", onPointerLeave, true)' in script
    assert "mouseover" not in script and "mouseenter" not in script and "pointerover" not in script
    for theme_id in SCRIPT_IDS:
        assert "mouseover" not in strip_js_comments(read(f"themes/{theme_id}.js"))


# ── The Gates loading screen: Windows 11 style, Fluent numbers ────────────────────

def test_the_gates_sheet_uses_the_fluent_curves_and_durations() -> None:
    css = strip_css_comments(read("themes/gates.motion.css"))
    assert "cubic-bezier(0.1, 0.9, 0.2, 1)" in css                  # decelerate
    assert "cubic-bezier(0.7, 0, 1, 0.5)" in css                    # accelerate
    for ms in ("167ms", "250ms", "333ms"):
        assert ms in css, ms
    assert re.search(r"--gx-out:\s*cubic-bezier\(0\.1, 0\.9, 0\.2, 1\)", css)
    assert re.search(r"--gx-in:\s*cubic-bezier\(0\.7, 0, 1, 0\.5\)", css)


def test_the_gates_loading_screen_is_the_glyph_the_name_five_dots_and_a_status_line() -> None:
    code = read("themes/gates.js")
    # the product's name as app.js gives it, and the status line the catalog's (#101)
    assert "WORDS.product" in code and 'WORDS.line("page.gates.boot.status")' in code
    english = json.loads(read("i18n/en.json"))
    assert english["page.gates.boot.status"] == "Getting your usage ready"
    assert code.count("<i></i>") == 5
    assert 'querySelector(".nm-brand svg")' in code                  # the dashboard's own glyph, so the two never differ
    hold = int(re.search(r"BOOT_HOLD_MS = (\d+)", code).group(1))
    leave = int(re.search(r"BOOT_LEAVE_MS = (\d+)", code).group(1))
    assert leave == 333                                             # Fluent's long duration
    assert 1200 <= hold + leave <= 1800                             # 1.2 to 1.8 s in all
    for key in ('"click"', '"Escape"', '"Enter"', '" "'):
        assert key in code, key                                     # skippable by click and keys
    css = strip_css_comments(read("themes/gates.motion.css"))
    assert ".g-boot" in css and ".g-ring" in css and ".g-b-status" in css and ".g-boot.is-out" in css


def test_the_night_city_jack_in_ends_in_a_collapse_and_can_be_skipped() -> None:
    code = read("themes/night_city.js")
    # its heading and its last plate are the catalog's (#101), set in capitals by night_city.motion.css
    assert 'word("page.night_city.boot.title")' in code and '"page.night_city.boot.granted"' in code
    english = json.loads(read("i18n/en.json"))
    assert (english["page.night_city.boot.title"], english["page.night_city.boot.granted"]) == ("Jacking in", "Access granted")
    assert re.search(r"go: 2040", code) and re.search(r"hide: 240", code)
    for key in ('"click"', '"Escape"', '"Enter"', '" "'):
        assert key in code, key
    assert ".nc-boot" in read("themes/night_city.motion.css")


def test_the_starbase_opening_flashes_once_and_can_be_skipped() -> None:
    """#68: the opening (the style guide's 7.4). Its timeline is ST in starbase.js, read by the sheet as custom properties:
    the hand-over at 1560 ms, a 300 ms fade, one flash from 1240 to 1400 ms. A click, Esc, Enter or Space skips it, and a skip
    takes the streak (.sb-b-rot) and the flash (.sb-b-flash) away before the fade, so a skip never sets off a flash (what a
    skip does on a page is test_the_starbase_opening_plays_once_hands_over_and_a_skip_sets_off_no_flash). The flash is one
    keyframe run, up to .85 once; the opening has no words, and the header's gauge glyph flies in the variant's colours: a copy
    in accent and a lit copy in text_bright that glows (which glyph flies on a page is the test named above)."""
    code = read("themes/starbase.js")
    st = re.search(r"var ST = \{(.*?)\};", code).group(1)
    assert re.search(r"handover: 1560", st) and re.search(r"fade: 300", st) and re.search(r"flash: \[1240, 1400\]", st)
    for key in ('"click"', '"Escape"', '"Enter"', '" "'):
        assert key in code, key
    assert 'part("sb-b-rot")' in code and 'part("sb-b-flash")' in code
    leave = re.search(r"function leave\(skipped\) \{(.*?)\n    \}", code, re.S).group(1)
    assert leave.index("dropLight();") < leave.index('classList.add("is-leave")') < leave.index("FX.boot.end();")
    assert re.search(r"\[built\.rot, built\.flash\]\.forEach", code)
    assert "USAGE_MONITOR_WORDS" not in code and 'createElementNS' not in code
    css = strip_css_comments(read("themes/starbase.motion.css"))
    assert ".sb-boot" in css and ".sb-boot.is-leave" in css and ".sb-b-rot" in css and ".sb-b-flash" in css
    flash = [r for r in CSS["themes/starbase.motion.css"] if r.header == "@keyframes sbx-flash"]
    assert len(flash) == 1 and flash[0].body.count("opacity: .85") == 1
    assert re.search(r"animation: sbx-flash var\(--sb-d-flash\) linear var\(--sb-t-flash\) both;", css)
    glyph = {r.header: " ".join(r.body.split()) for r in CSS["themes/starbase.motion.css"] if ".sb-b-g .sb-b-g" in r.header}
    assert glyph == {'html[data-theme="starbase"] .sb-b-g .sb-b-gs': "stroke: var(--sb-accent);",
                     'html[data-theme="starbase"] .sb-b-g .sb-b-gl': "stroke: var(--sb-bright); "
                                                                      "animation: sbx-glow var(--sb-d-glow) ease-in-out var(--sb-t-glow) both;"}


# ── The Overseer opening: the terminal hack (#81) ────────────────────────────────────────────────────────────────────
# Option B as Chris approved it (2026-12-23): the big screen holds a one-line head and the dump; the access panel (the prompt
# printed on the metal, a small screen with its log, TRIES and four lamps) stands in DATA HEALTH's box; and it all plays on
# the dashboard's own case, with no metal of its own (round 3's A).

OVERSEER_KEYS = {name: f"page.overseer.boot.{name}" for name in ("name", "rights", "code", "tries", "words", "answer", "guesses",
                                                                     "miss", "hit")}
# the keys the first build read and option B retired (their words are in miss and hit now)
OVERSEER_RETIRED_KEYS = ("denied", "in_place", "accepted")
JUNK_B = "!@#$%^&*()-_=+[]{}<>~\\;:'\",./?"
SLOTS_B = [[0, 2, 5], [0, 5, 2], [0, 8, 6], [1, 6, 3], [0, 11, 4], [1, 1, 7], [1, 9, 1], [2, 4, 5], [2, 1, 2], [2, 8, 7], [2, 11, 3]]


def overseer_hack() -> dict[str, Any]:
    """overseer.js's OH, HACK and LOG as numbers: the timeline, the dump's regions, width, columns, rows, tries and word slots,
    and the small screen's height."""
    code = strip_js_comments(read("themes/overseer.js"))
    oh = re.search(r"var OH = \{(.*?)\};", code, re.S).group(1)
    timeline = {k: json.loads(v) for k, v in re.findall(r"(\w+): (\[[\d, ]+\]|[\d.]+)", oh)}
    hack = re.search(r"var HACK = \{(.*?)\n  \};", code, re.S).group(1)
    slots = json.loads(re.search(r"slots: (\[\[.*?\]\])", hack, re.S).group(1))
    numbers = {k: int(v, 0) for k, v in re.findall(r"\b(width|cols|tries|rows|shortRows|tallAt|guesses): (0x[0-9A-F]+|\d+)", hack)}
    bases = [int(v, 0) for v in re.search(r"bases: \[([^\]]*)\]", hack).group(1).split(",")]
    junk = json.loads('"' + re.search(r'junk: "((?:[^"\\]|\\.)*)"', hack).group(1) + '"')
    log = {k: int(v) for k, v in re.findall(r"(\w+): (\d+)", re.search(r"var LOG = \{(.*?)\};", code).group(1))}
    return {"OH": timeline, "slots": slots, "junk": junk, "bases": bases, "LOG": log, **numbers}


def hack_list_breaks(words: list[str], code: str, guesses: list[str], slots: list[list[int]], width: int, junk: str) -> list[str]:
    """What breaks the puzzle's rules in a list (the catalog's notes, and overseer.js's listFits at run time): a word stands in
    its slot with a space either side, so a slot's place is 1 or more and its place plus the word's length is under the row's
    width."""
    found = []
    if len(words) != len(slots) or len(set(words)) != len(words):
        found.append("not eleven distinct words")
    if len({len(word) for word in words}) != 1:
        found.append("words of more than one length")
    found += [f"{word} runs past its row ({slot[2]} + {len(word)} + 1 > {width})" for word, slot in zip(words, slots)
              if slot[2] < 1 or slot[2] + len(word) + 1 > width]
    found += [f"{word} is not letters" for word in words if any(c.isspace() or c.isdigit() or c in junk for c in word)]
    if code not in words or len(guesses) != 3 or any(guess not in words for guess in guesses):
        found.append("the code or a guess is not a word of the list")
    elif guesses[-1] != code or code in guesses[:-1]:
        found.append("the last guess is not the code, or an earlier one is")
    return found


def test_the_overseer_hack_guesses_three_words_and_ends_on_code_accepted() -> None:
    """#81 (the guide's 7.1; option B, Chris 2026-12-23): the timeline is OH, as before: the screens on over 200 ms, the head from
    200 ms at 3.5 ms a step and 30 ms gaps, a row every 12 ms, the guesses at 900, 1200 and 1500 ms typed 20 ms a letter and
    entered 200 ms in, the hand-over at 2150 ms with a 300 ms fade, the overlay removed at 2490 ms (the fade's end and 40 ms). A
    click, Esc, Enter or Space skips to the fade; a resize ends it at once (cut). The dump is seeded (no Math.random): three
    columns, each a region of its own (C1A0, 7E40, 3B10), 16 characters a row at 0x10 a row, of 30 symbols with ~ where | was,
    so no upright stroke is junk; 20 rows from a 550 px big screen, else 12; four tries, as lamps; every word slot's row is
    under 12 and its place 1 to 7, so a word of up to eight letters fits with a space either side. The words are the catalog's
    keys, never English in the script: a miss logs one whole line, miss, its {n} from inPlace(), and puts out a lamp; the code
    logs hit, last, in the input line's place; nothing says ACCESS GRANTED (Night City's). What it plays is
    test_the_overseer_opening_plays_once_hands_over_and_can_be_skipped."""
    hack = overseer_hack()
    assert hack["OH"] == {"on": 200, "print": 200, "perChar": 3.5, "lineGap": 30, "rowStep": 12, "guess": [900, 1200, 1500], "key": 20,
                          "enter": 200, "handover": 2150, "fade": 300, "removed": 2490}
    assert hack["OH"]["removed"] == hack["OH"]["handover"] + hack["OH"]["fade"] + 40
    assert hack["bases"] == [0xC1A0, 0x7E40, 0x3B10]
    assert (hack["width"], hack["cols"], hack["tries"], hack["rows"], hack["shortRows"], hack["tallAt"]) == (16, 3, 4, 20, 12, 550)
    assert hack["junk"] == JUNK_B and len(set(hack["junk"])) == 30 and "|" not in hack["junk"]
    assert hack["slots"] == SLOTS_B and len({tuple(slot[:2]) for slot in SLOTS_B}) == 11
    assert all(row < hack["shortRows"] and 1 <= place and place + 8 + 1 <= hack["width"] for _, row, place in hack["slots"])
    assert hack["LOG"] == {"h": 58, "under": 8}
    source = read("themes/overseer.js")
    code = strip_js_comments(source)
    assert "Math.random" not in code and "function hash(n)" in code and "FAILSAFE_MS = OH.removed + 500" in code
    # the skips, read where they are heard: a " " or a "click" elsewhere in the script (.split(" "), removeEventListener) says
    # nothing about them
    on_key = re.search(r"function onKey\(event\) \{(.*?)\n    \}", code, re.S)
    assert on_key and set(re.findall(r'event\.key === ("[^"]*")', on_key.group(1))) == {'"Escape"', '"Enter"', '" "'}
    for heard in ('ov.addEventListener("click", onSkip);', 'document.addEventListener("keydown", onKey);',
                  'window.addEventListener("resize", cut);', 'window.removeEventListener("resize", cut);',
                  "safeTimer = window.setTimeout(cut, FAILSAFE_MS);", "bootAbort = cut;"):
        assert heard in code, heard
    for key in OVERSEER_KEYS.values():
        assert f'word("{key}"' in code, key
    for name in OVERSEER_RETIRED_KEYS:
        assert f"page.overseer.boot.{name}" not in code, name
    assert 'word("page.overseer.boot.miss", { word: "{word}", n: inPlace(g, list.code) })' in code
    assert 'word("page.overseer.boot.hit", { word: "{word}" })' in code
    right = re.search(r"if \(right\) \{(.*?)\} else \{(.*?)\n        \}", code, re.S)
    assert right and "boot.hit" in right.group(1) and "replaceChild(hit, input)" in right.group(1), right
    assert "boot.miss" in right.group(2) and 'lamps[left].classList.add("gone")' in right.group(2)
    assert "ACCESS GRANTED" not in source.upper() and "page.night_city" not in code
    english = json.loads(read("i18n/en.json"))
    words = {w for key in OVERSEER_KEYS.values() for w in re.findall(r"[A-Z]{3,}", english[key])} - {"CLAUDE", "USAGE", "MONITOR"}
    assert words and not [w for w in words if re.search(rf"\b{w}\b", code)], "the script holds English words, not keys"
    # nor in another case, in a string the page could show (one with a space or a capital: a key, a class name or a property
    # name is none), as a stand-in "Code accepted" would be
    said = {w.casefold() for key in OVERSEER_KEYS.values() for w in re.findall(r"[^\W\d_]{3,}", re.sub(r"\{\w+\}", "", english[key]))}
    said -= {"claude", "usage", "monitor"}
    shown = [s for s in js_strings(code) if not s.startswith("page.") and (" " in s or s != s.lower())]
    found = [(s, w) for s in shown for w in said if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", s.casefold())]
    assert {"accepted", "code", "tries", "denied", "place"} <= said and not found, found
    assert english[OVERSEER_KEYS["hit"]] == "{word} · CODE ACCEPTED" and english[OVERSEER_KEYS["tries"]] == "TRIES"
    assert english[OVERSEER_KEYS["miss"]] == "{word} · DENIED · {n} IN PLACE"
    for name in OVERSEER_RETIRED_KEYS:
        assert f"page.overseer.boot.{name}" not in english and f"_note.page.overseer.boot.{name}" not in english, name
    places = [sum(a == b for a, b in zip(guess, english[OVERSEER_KEYS["answer"]])) for guess in english[OVERSEER_KEYS["guesses"]].split()]
    assert places == [1, 4, 6]                                     # TOKENS 1 IN PLACE, DIGITS 4 IN PLACE, LIMITS the code
    css = strip_css_comments(read("themes/overseer.motion.css"))
    assert re.search(r"\.ov-boot\.is-leave \{ animation: ovx-out var\(--ov-fade\) ease both;", css)
    assert re.search(r"\.ov-b-scr \{[^}]*animation: ovx-on var\(--ov-on\) ease-out both;", css)
    assert re.search(r"\.ov-b-lamp::after \{ animation: ovx-on var\(--ov-on\) ease-out both; \}", css)
    boot = [r for r in CSS["themes/overseer.motion.css"] if r.header in ("@keyframes ovx-on", "@keyframes ovx-out")]
    assert len(boot) == 2 and all(set(re.findall(r"([a-z-]+)\s*:", r.body)) == {"opacity"} for r in boot)
    # one steady cursor: no animation on it, never hidden; the picked word boxed, not in inverse video
    cursor = [r for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ".ov-cur" in r.header]
    assert cursor and not any(re.search(r"animation|visibility|opacity", r.body) for r in cursor)
    picked = [r for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ".is-sel" in r.header]
    assert [r.header for r in picked] == ['html[data-theme="overseer"] .ov-h-w.is-sel::after'], [r.header for r in picked]


OVERSEER_THEME = themes.get_theme("overseer")


def overseer_page_css() -> str:
    """Overseer's sheets as the page has them, in its order: the look's own, the shared motion sheet and its motion sheet (the
    other looks' motion sheets are scoped to their own themes, so they never reach it)."""
    return "\n".join(read(name) for name in ("themes/overseer.css", "motion.css", "themes/overseer.motion.css"))


def ov_hack(variant: str = "pip", small: bool = False, leaving: bool = False) -> dict[str, tuple[list[css_cascade.Node], str | None]]:
    """The opening as overseer.js builds it in #screen: {part: (its path from <html>, its pseudo-element)}. The overlay
    (.ov-boot, .is-leave from the hand-over) holds the big screen (.ov-b-lip.ov-b-big: its dark, .ov-b-off, and its screen,
    .ov-b-scr, with the text, .ov-h, .is-small when it took the small type), the access panel (.ov-b-band) and the covers
    (.ov-c). The head (.ov-h-hd) holds its words as typed spans, the name and the version in .ov-h-tb, and the rule
    (.ov-h-rule: its line the ::before, its end tick the ::after); a dump row (.ov-h-row, .off until it shows) holds its address
    (.ov-h-a), its junk as text and a word (.ov-h-w, .is-sel while it is guessed: its box the ::after). The panel: the prompt
    printed on the metal (.nm-lbl.ov-b-ask), the small screen (.ov-b-lip.ov-b-log: its collar the ::after; its screen, its log
    .ov-r with a line for each entry, .ov-r-ln, the code's .ov-r-ok, and the input line, .ov-r-in, with the cursor .ov-cur,
    whose block is its ::before), and TRIES (.nm-lbl.ov-b-lbl) over four lamps (.os-lamp.ov-b-lamp: the lit lens its ::after,
    the out lens its ::before; a spent one .gone). A cover: .ov-c-scr on a screen (.ov-c-late on a DATA HEALTH cell), .ov-c-lens
    on the LINK lamp."""
    node = css_cascade.node
    boot = [css_cascade.Node("html", attrs={"data-theme": "overseer", "data-variant": variant}), node("body"),
            node("div#screen.nm-screen.ov-wait"), node("div.ov-boot.is-on.is-leave" if leaving else "div.ov-boot.is-on")]
    big = boot + [node("div.ov-b-lip.ov-b-big")]
    screen = big + [node("div.ov-b-scr")]
    text = screen + [node("div.ov-h.is-small" if small else "div.ov-h")]
    head = text + [node("div.ov-h-hd")]
    dump = text + [node("div.ov-h-body")]
    row = dump + [node("div.ov-h-col"), node("div.ov-h-row")]
    band = boot + [node("div.ov-b-band")]
    lip = band + [node("div.ov-b-lip.ov-b-log")]
    log = lip + [node("div.ov-b-scr"), node("div.ov-r")]
    tries = band + [node("div.ov-b-tries")]
    lamps = tries + [node("div.ov-b-lamps")]
    cursor = log + [node("div.ov-r-in"), node("span.ov-cur")]
    parts = {"overlay": boot, "big rim": big, "big dark": big + [node("div.ov-b-off")], "big screen": screen, "text": text,
             "head": head, "name": head + [node("span.ov-h-tb"), node("span")], "rights": head + [node("span"), node("span")],
             "rule": head + [node("span.ov-h-rule")], "dump": dump, "column": dump + [node("div.ov-h-col")], "row": row,
             "row not shown": dump + [node("div.ov-h-col"), node("div.ov-h-row.off")], "address": row + [node("span.ov-h-a")],
             "word": row + [node("span.ov-h-w")], "picked word": row + [node("span.ov-h-w.is-sel")], "band": band,
             "prompt": band + [node("span.nm-lbl.ov-b-ask")], "small rim": lip, "small screen": lip + [node("div.ov-b-scr")],
             "log": log, "entry": log + [node("div.ov-r-ln")], "accepted": log + [node("div.ov-r-ln.ov-r-ok")],
             "input line": log + [node("div.ov-r-in")], "cursor": cursor, "tries": tries,
             "tries label": tries + [node("span.nm-lbl.ov-b-lbl")], "lamps": lamps, "lamp": lamps + [node("i.os-lamp.ov-b-lamp")],
             "spent lamp": lamps + [node("i.os-lamp.ov-b-lamp.gone")], "cover": boot + [node("i.ov-c.ov-c-scr")],
             "late cover": boot + [node("i.ov-c.ov-c-scr.ov-c-late")], "lens cover": boot + [node("i.ov-c.ov-c-lens")]}
    return {**{name: (path, None) for name, path in parts.items()}, "cursor's block": (cursor, "::before"),
            "rule's line": (parts["rule"], "::before"), "rule's tick": (parts["rule"], "::after"),
            "box": (parts["picked word"], "::after"), "collar": (lip, "::after"), "lit lens": (parts["lamp"], "::after"),
            "out lens": (parts["lamp"], "::before"), "spent lens": (parts["spent lamp"], "::after")}


def inherited(sheet: css_cascade.Sheet, path: list[css_cascade.Node], prop: str) -> str | None:
    """An inherited property (color) on the last node of path: the nearest declaration up the path, its var()s worked out on
    the element that declares it, as a browser computes it."""
    for i in range(len(path) - 1, -1, -1):
        found = sheet.declared(path, i).get(prop)
        if found is not None:
            return " ".join(sheet.resolve(found, path, i).split())
    return None


def ov_dashboard(*parts: str | css_cascade.Node, fx_boot: bool = False, waiting: bool = False, case_in: bool = True,
                 plate_in: bool = True) -> list[css_cascade.Node]:
    """A path into the dashboard's case under the opening (index.html and app.js's Overseer header): <html> (data-fx-boot while
    the curtain is up), #screen (.ov-wait while the opening plays; .ov-case-in once the case is in under the curtain, which
    overseer.js sets only then: case_in, while the curtain is up; .fx-plate-in once the bare plate's pictures are in, which
    motion.js sets then: plate_in, while the curtain is up) and .nm-content, then parts (a short form, or a Node)."""
    node = css_cascade.node
    attrs = {"data-theme": "overseer", "data-variant": "pip", **({"data-fx-boot": "overseer"} if fx_boot else {})}
    screen = "div#screen.nm-screen" + (".ov-wait" if waiting else "") + (".ov-case-in" if fx_boot and case_in else "") + \
        (".fx-plate-in" if fx_boot and plate_in else "")
    return [css_cascade.Node("html", attrs=attrs), node("body"), node(screen), node("div.nm-content")] + \
        [p if isinstance(p, css_cascade.Node) else node(p) for p in parts]


def test_the_overseer_hack_wears_the_guides_colours_in_every_colour() -> None:
    """#81 (the guide's 7.1, "Colour"; option B on the dashboard's case): by token only, the same in all five colours, asked of
    the page's sheets on the opening as overseer.js builds it, with each colour's tokens on the root. The overlay draws no metal:
    no background and no shadow of its own, and the big screen's rim is clear (the case's own collar is under it). The big
    screen's glass is the main screen's (its plateau, by the main screen's own rule), on a dark of bezel; the small screen's is
    the variant's plateau in every screen's texture, in a collar of the case's own (the --os-access part) over the case's hollow
    (inside). The name and the version are text_bright; the rights, the dump, the log and the input line text; the rule and its
    tick border_dim; the addresses text_dim; CODE ACCEPTED's line text_bright; the cursor text. The picked word stays text and
    its box is text, not the accent (Chris, 2026-12-23: as the chosen sub-tab's marks, so Rocket and Tesla, whose accent is not
    their text, box it in text too). The prompt and TRIES are the case's print (.nm-lbl's ink). A lamp is the case's lamp: its
    ring the frame's lamp picture, its lit lens ok, whatever the reading (the try lamps are the one exception to the lamp-colour
    rule: they count tries, not the link), its out lens led_off with a bezel edge. The covers are bezel, the LINK lamp's out lens
    led_off with a bezel edge. No rule of the opening is a colour's own."""
    chrome = OVERSEER_THEME.extras["chrome"]
    hack = [r.header for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ".ov-" in r.header]
    assert hack and not [header for header in hack if "data-variant" in header]
    css = overseer_page_css()
    roles = {"name": "--text-bright", "rights": "--text", "head": "--text", "row": "--text", "address": "--text-dim",
             "word": "--text", "picked word": "--text", "entry": "--text", "input line": "--text", "accepted": "--text-bright"}
    assert [v.id for v in OVERSEER_THEME.variants] == ["boy", "pip", "rocket", "hotrod", "tesla"]
    for variant in OVERSEER_THEME.variants:
        tokens = themes.css_variables(OVERSEER_THEME, variant)
        sheet = css_cascade.Sheet(css, tokens, 1184, 741)
        part = ov_hack(variant.id)

        def val(name: str, prop: str) -> str | None:
            return sheet.value(part[name][0], prop, part[name][1])

        assert val("overlay", "background") is None and val("overlay", "box-shadow") is None, variant.id
        assert val("big rim", "background") is None and val("big rim", "border-color") == "transparent", variant.id
        assert val("big dark", "background") == chrome["bezel"], variant.id
        main = ov_dashboard("div.nm-app")
        big = part["big screen"][0]
        assert sheet.declared(big, len(big) - 1)["background"] == sheet.declared(main, len(main) - 1)["background"], variant.id
        assert val("big screen", "background") == sheet.value(main, "background"), variant.id      # the main screen's own rule
        assert val("big screen", "background").endswith(" padding-box, " + tokens["--screen-plateau"]), variant.id
        assert val("small screen", "--ov-plateau") == tokens["--screen-plateau"] and val("small screen", "--ov-p") == "2", variant.id
        assert val("small rim", "background") == f"{chrome['inside']} padding-box", variant.id
        assert val("collar", "background") == 'url("/static/themes/overseer/parts/access.webp") 0 0 / 380px 82px no-repeat'
        for name, role in roles.items():
            assert inherited(sheet, part[name][0], "color") == tokens[role], (variant.id, name, role)
        assert val("rule's line", "background") == val("rule's tick", "background") == tokens["--border-dim"], variant.id
        assert (val("box", "border-width"), val("box", "border-style"), val("box", "border-color")) == ("2px", "solid", tokens["--text"])
        assert val("picked word", "background") is None, variant.id                       # no inverse video
        assert val("cursor's block", "background") == tokens["--text"], variant.id
        ink = inherited(sheet, ov_dashboard("header.nm-bar", "div.nm-bar-r", "span.nm-lbl"), "color")
        assert ink and inherited(sheet, part["prompt"][0], "color") == inherited(sheet, part["tries label"][0], "color") == ink
        lamp = ov_dashboard("header.nm-bar", "div.nm-bar-r", "span.nm-uplink", "i.nm-alive")
        ring = 'url("/static/themes/overseer/parts/lamp.webp") 0 0 / 24px 24px no-repeat'
        assert val("lamp", "background") == sheet.value(lamp, "background") == ring, variant.id
        assert val("lit lens", "background") == val("spent lens", "background") == tokens["--ok"], variant.id
        assert val("spent lens", "visibility") == "hidden" and val("lit lens", "visibility") is None, variant.id
        assert (val("out lens", "background"), val("out lens", "border-color")) == (chrome["led_off"], chrome["bezel"]), variant.id
        assert val("cover", "background") == val("late cover", "background") == chrome["bezel"], variant.id
        assert (val("lens cover", "background"), val("lens cover", "border-color")) == (chrome["led_off"], chrome["bezel"]), variant.id
    pip = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    assert pip["--text-dim"] != pip["--text"] != pip["--text-bright"] and chrome["led_off"] != chrome["bezel"]
    for variant in ("rocket", "tesla"):                    # the accent is not the text: the box is drawn in text, not the accent
        tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant(variant))
        assert tokens["--accent"] != tokens["--text"], variant


def test_the_overseer_hacks_screens_are_laid_out_as_the_guide_draws_them() -> None:
    """#81 (the guide's 7.1, "Layout"; option B on the dashboard's case), asked of the page's sheets on the opening as overseer.js
    builds it. The overlay covers the window (inset 0) and draws no metal (no corners, no background, no shadow). A screen's box
    is its rim's outer box, a clear 3 px rim with 9 px corners, as the case's screens are, and the screen fills its padding box:
    the big one with the main screen's 14 px corners (overseer.js places its rim on the main screen's box: the node tests hold
    the place), over a dark of its own, both drawn from 1 px inside the padding box (the main collar's lap stays the case's);
    the small one with 6 px corners; a cover's corners 5 px. The big screen's text is Azeret Mono 500, tracked
    .02em, never cased, nothing wrapping: 16 px on 24 px lines inset 14 and 18 px; 12 px on 17 px lines inset 10 and 12 px in a
    window 900 px wide or less and on a screen too short for the big type (.is-small); the head and every row one line high; the
    head's rule takes the rest of the line, its line 1 px, its end tick 3 x 7 px; the three columns spread at least 3ch apart,
    within 108ch, half a line under the head. The picked word's box stands round its capitals, 4 px out each side, 2 px wide,
    and takes no width. The panel is one row in its box, on the small screen's middle line: the prompt in a 112 px column with
    its words wrapping and 10 px after it; the small screen 360 x 58 with its rim, its collar laid 12 px over and under it and
    10 px out at its sides (the 380 x 82 part: the ::after stands 15 and 13 px outside the rim's padding box); its log 12 px on
    14 px lines inset 5 and 10 px, aligned to the bottom; 16 px, then TRIES 4 px over four 24 px lamps 2 px apart, a spent
    lamp's lit lens hidden, not taken out, its out lens 9 px across where the lit one was. The cursor takes no width (its .6em x
    1em block is its ::before). So the panel ends 600 px from its left: 622 px into the page."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    css = overseer_page_css()
    sheets = {size: css_cascade.Sheet(css, tokens, *size) for size in ((1184, 741), (901, 741), (900, 741), (704, 441))}
    wide = sheets[(1184, 741)]

    def own(sheet: css_cascade.Sheet, name: str, *props: str, small: bool = False) -> tuple[str | None, ...]:
        path, pseudo = ov_hack(small=small)[name]
        return tuple(sheet.value(path, prop, pseudo) for prop in props)

    assert own(wide, "overlay", "position", "inset", "overflow", "border-radius", "background", "box-shadow") == (
        "absolute", "0", "hidden", None, None, None)
    for rim in ("big rim", "small rim"):
        assert own(wide, rim, "border-width", "border-style", "border-color", "border-radius") == ("3px", "solid", "transparent", "9px"), rim
    assert own(wide, "big rim", "position", "padding") == ("absolute", None)
    assert own(wide, "big screen", "position", "inset", "border-radius") == ("absolute", "0", "14px")
    assert own(wide, "big dark", "position", "inset", "border-radius") == ("absolute", "0", "14px")
    assert own(wide, "small screen", "position", "inset", "border-radius") == ("absolute", "0", "6px")
    # the big screen and its dark drawn from the px inside the padding box where the main collar laps onto the glass (#81's
    # review: that px stays the dashboard's own, so the hand-over does not cross-fade it), round the glass's 14 px corners; a
    # cover stands as far in (overseer.js: 4 px into its screen's box), round the small glass's 6 px corners
    assert own(wide, "big rim", "clip-path") == ("inset(4px round 13px)",)
    assert own(wide, "cover", "position", "border-radius") == ("absolute", "5px")
    assert own(wide, "lens cover", "border-radius") == ("50%",)
    big, little = ("500 16px/24px", "14px 18px", "24px"), ("500 12px/17px", "10px 12px", "17px")
    for size, small, want in (((1184, 741), False, big), ((901, 741), False, big), ((900, 741), False, little),
                              ((704, 441), False, little), ((1184, 741), True, little)):
        sheet = sheets[size]
        font, inset = own(sheet, "text", "font", "inset", small=small)
        assert font.startswith(want[0] + ' "Azeret Mono"') and inset == want[1], (size, small, font, inset)
        assert own(sheet, "text", "letter-spacing", "text-transform", "white-space", "overflow", "position", small=small) == (
            ".02em", "none", "pre", "hidden", "absolute"), (size, small)
        for name in ("head", "row"):
            assert own(sheet, name, "height", "flex", small=small) == (want[2], "none"), (size, small, name)
    hidden = own(wide, "row not shown", "visibility", "display")
    assert hidden[0] == "hidden" and hidden[1] != "none", hidden
    assert own(wide, "head", "display", "align-items") == ("flex", "center")
    assert own(wide, "rule", "flex", "min-width", "overflow") == ("1 1 0", "0", "hidden")
    assert own(wide, "rule's line", "content", "height", "flex", "margin-left") == ('""', "1px", "1 0 8px", "1ch")
    assert own(wide, "rule's tick", "content", "width", "height", "flex") == ('""', "3px", "7px", "none")
    assert own(wide, "dump", "display", "justify-content", "gap", "max-width", "margin-top") == (
        "flex", "space-between", "3ch", "108ch", "calc(24px / 2)")
    assert own(wide, "column", "display", "flex-direction") == ("flex", "column")
    assert own(wide, "word", "position") == ("relative",)
    assert own(wide, "box", "content", "position", "left", "right", "top", "height", "border-width") == (
        '""', "absolute", "-4px", "-4px", "calc(.239em - 4px)", "calc(.698em + 8px)", "2px")
    assert own(wide, "band", "position", "display", "align-items") == ("absolute", "flex", "center")
    assert own(wide, "prompt", "flex", "width", "margin", "white-space") == ("none", "112px", "0 10px 0 0", "normal")
    assert own(wide, "small rim", "position", "flex", "width", "height") == ("relative", "none", "360px", "58px")
    assert own(wide, "collar", "content", "position", "inset", "z-index") == ('""', "absolute", "-15px -13px", "1")
    assert own(wide, "log", "position", "inset", "display", "flex-direction", "justify-content", "overflow", "white-space") == (
        "absolute", "5px 10px", "flex", "column", "flex-end", "hidden", "pre")
    assert own(wide, "log", "font")[0].startswith('500 12px/14px "Azeret Mono"')
    for name in ("entry", "accepted", "input line"):
        assert own(wide, name, "height", "flex") == ("14px", "none"), name
    assert own(wide, "tries", "flex", "margin-left", "display", "flex-direction") == ("none", "16px", "flex", "column")
    assert own(wide, "tries label", "margin") == ("0 0 4px",)
    assert own(wide, "lamps", "display", "gap") == ("flex", "2px")
    assert own(wide, "lamp", "width", "height", "margin", "display") == ("24px", "24px", "0", "block")
    assert own(wide, "spent lamp", "display", "visibility", "width") == ("block", None, "24px")
    assert own(wide, "out lens", "content", "position", "inset", "border-width", "border-radius") == ('""', "absolute", "7.5px", "1px", "50%")
    assert own(wide, "lit lens", "inset", "border-radius") == ("7.5px", "50%")
    assert own(wide, "cursor", "display", "position", "width") == ("inline-block", "relative", "0")
    assert own(wide, "cursor's block", "content", "position", "left", "top", "width", "height") == (
        '""', "absolute", "0", "0", ".6em", "1em")
    # the panel's widths, end to end: the prompt's column and its gap, the small screen, the gap, the four lamps 2 px apart
    widths = [112 + 10, 360, 16, 4 * 24 + 3 * 2]
    assert sum(widths) == 600 and 22 + sum(widths) == 622


# The opening's rules (the motion sheet's .ov-* rules but the header needles' .ov-g-*, and the curtain's and the waiting
# group's), and the motions they may have
OV_OPENING_RULE = re.compile(r"\.ov-(?!g-)|data-fx-boot=\"overseer\"|#screen\.ov-wait")


def ov_opening_rules() -> list[Any]:
    return [r for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and OV_OPENING_RULE.search(r.header)]


def test_the_overseer_opening_draws_no_metal_and_moves_nothing_on_it() -> None:
    """#81 (option B on the dashboard's case; Chris: "lighting up metal parts" is out, lights are set into the metal): the overlay
    draws no metal of its own (no background, no frame greys, none of the case's classes: the case under it is the dashboard's),
    and the only motions of the opening are the screens' and the lit lenses' power-on (ovx-on, opacity) and the overlay's own
    fade at the hand-over (ovx-out): no rule of the opening, the curtain's and the waiting group's among them, puts a filter, a
    shadow, a text shadow, a transition or another animation on anything, so the metal, the print, the collar, the rings and
    the knob never change while it plays. The case's parts are the frame's variables (the collar --os-access): the motion sheet
    names no file."""
    rules = ov_opening_rules()
    assert len(rules) > 30
    moving = {(r.header, prop, " ".join(value.split())) for r in rules for prop, value in declarations(r.body)
              if prop.startswith(("animation", "transition", "filter", "box-shadow", "text-shadow", "backdrop-filter"))}
    assert moving == {('html[data-theme="overseer"] .ov-boot.is-leave', "animation", "ovx-out var(--ov-fade) ease both"),
                      ('html[data-theme="overseer"] .ov-b-scr', "animation", "ovx-on var(--ov-on) ease-out both"),
                      ('html[data-theme="overseer"] .ov-b-lamp::after', "animation", "ovx-on var(--ov-on) ease-out both")}, moving
    overlay = [r for r in rules if r.header == 'html[data-theme="overseer"] .ov-boot']
    assert len(overlay) == 1 and not re.search(r"background|box-shadow|border", overlay[0].body), overlay
    sheet = strip_css_comments(read("themes/overseer.motion.css"))
    assert not re.search(r"--ov-frame|url\(", sheet) and "var(--os-access)" in sheet
    code = strip_js_comments(read("themes/overseer.js"))
    assert not re.search(r"os-(?:case|main|plate)|nm-screen", " ".join(js_strings(code)))
    named = re.findall(r'--os-access: url\("/static/themes/overseer/parts/([\w-]+\.webp)"\);', read("themes/overseer.css"))
    assert named == ["access.webp"]


def test_the_overseer_curtain_is_the_dark_console_and_a_failed_sheet_keeps_the_shared_one() -> None:
    """#81 (round 3's A, Chris 2026-12-23: the curtain before the opening is the same dark console in CSS): while the opening is
    due and overseer.js has not taken over (html[data-fx-boot="overseer"]), the page shows its case, not motion.css's empty
    window, once the case is in (#screen.ov-case-in: overseer.js sets it when the colour keys, every picture of the case but the
    access screen's collar and the fonts are, test_the_curtain_and_the_opening_wait_for_the_keys_pictures and
    test_the_curtain_and_the_opening_wait_for_the_rest_of_the_cases_pictures; before that, #81's review saw the case shown while the
    page filled it in, its print, its gauges and its keys coming in one by one, so
    until then the shared curtain holds and hides the page): the case's parts in place (the header, the main screen's collar,
    the knob and the keys), the page and the readings not drawn (the tab row, the page, the gauges' faces, LINK's words), DATA
    HEALTH waiting for the access panel, every screen dark (bezel, its words clear) and the LINK lamp's lens out (led_off, a
    bezel edge, whole even while the usage guard holds, whose half-lit lamp is a reading, #130), nothing under the pointer
    (a click on REFRESH or a colour key did its work under the curtain): so the opening's first frame adds only the panel.
    Where the panel would stand too near the knob group (a page narrower than 1183 px), the knob group waits too. In a Windows contrast
    theme DATA AGE's reading is not drawn either (its words would turn CanvasText). Only with overseer.css in: its
    --ov-curtain lets the case show, and a page whose sheet failed (#82's rescue puts Nostromo's sheet in its place) keeps the
    shared curtain, which hides the whole page. Without the boot due, none of it holds."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    chrome = OVERSEER_THEME.extras["chrome"]
    full = css_cascade.Sheet(overseer_page_css(), tokens, 1184, 741)
    lost = css_cascade.Sheet(read("motion.css") + "\n" + read("themes/overseer.motion.css"), tokens, 1184, 741)
    for due in (True, False):
        content = ov_dashboard(fx_boot=due)
        assert full.value(content, "visibility") == ("visible" if due else None), due
        assert full.value(content, "pointer-events") == ("none" if due else None), due
        assert lost.value(content, "visibility") == ("hidden" if due else None), due     # the shared curtain: the whole page
    assert full.value(ov_dashboard(fx_boot=True, case_in=False), "visibility") == "hidden"   # the case not in yet: hidden
    held = css_cascade.Node("span", classes=("nm-uplink",), attrs={"data-held": "", "data-status": "live"})
    for due in (True, False):
        lens = ov_dashboard("header.nm-bar", "div.nm-bar-r", held, "i.nm-alive", fx_boot=due)
        assert full.value(lens, "opacity", "::after") == ("1" if due else ".5"), due       # whole in the curtain, #130's half at rest
    forced = css_cascade.Sheet(overseer_page_css(), tokens, 1184, 741, features={"forced-colors": "active"})
    for due in (True, False):
        age = ov_dashboard("header.nm-bar", "div.nm-bar-r", "span#data-age", fx_boot=due)
        got = tuple(forced.value(age, prop) for prop in ("forced-color-adjust", "color", "background"))
        assert (got == ("none", "transparent", "Canvas padding-box")) is due, (due, got)
        for hidden in (["div.nm-app", "nav.nm-nav", "ol.nm-menu"], ["div.nm-app", "main.nm-main"], ["div.nm-app", "nav.nm-nav", "div.nm-health"],
                       ["header.nm-bar", "div.nm-gap", "span", "b.nm-gauge", "svg"],
                       ["header.nm-bar", "div.nm-bar-r", "span.nm-uplink", "span#uplink-text"]):
            assert full.value(ov_dashboard(*hidden, fx_boot=due), "visibility") == ("hidden" if due else None), (due, hidden)
        for screen in (["div.nm-app"], ["header.nm-bar", "div.nm-gap", "span", "b.nm-gauge"],
                       ["header.nm-bar", "div.nm-bar-r", "span.nm-uplink"], ["header.nm-bar", "div.nm-bar-r", "span#data-age"]):
            path = ov_dashboard(*screen, fx_boot=due)
            got = (full.value(path, "background"), full.value(path, "color"))
            assert (got == (f"{chrome['bezel']} padding-box", "transparent")) is due, (due, screen, got)
        lens = ov_dashboard("header.nm-bar", "div.nm-bar-r", "span.nm-uplink", "i.nm-alive", fx_boot=due)
        got = (full.value(lens, "background", "::after"), full.value(lens, "border-color", "::after"))
        assert (got == (chrome["led_off"], chrome["bezel"])) is due, (due, got)
        for metal in (["header.nm-bar"], ["header.nm-bar", "div.nm-brand"], ["div.nm-app", "nav.nm-nav", "div.nm-phos"]):
            assert full.value(ov_dashboard(*metal, fx_boot=due), "visibility") is None, (due, metal)
    for collar in ("::before", "::after"):                         # the main screen's collar is the case's, curtain or not
        assert full.value(ov_dashboard("div.nm-app", fx_boot=True), "background", collar) == \
            full.value(ov_dashboard("div.nm-app"), "background", collar) is not None, collar
    assert re.search(r"--ov-curtain: visible;", read("themes/overseer.css"))


# The knob group and the panel (Chris, 2026-12-24): the knob group waits under the panel wherever the knob's ring would stand
# nearer the fourth try lamp's ring than the try lamps' rings stand to each other: 8 px of metal between two lamps' rings, on the
# lamps' middle row, as the page draws them. The panel's last lamp ends 622 px into the page (22 + 600); the knob group
# (.nm-phos) starts 553 px before the page's right end (its 534 px, 3 px into the main screen's rim, and the case's 19 px side);
# the knob's ring, drawn by its ::before, reaches 3 px before that box on that row, and the lamp's ring leaves 3 px of its box
# clear, so the rings meet at 1175 px and stand 8 px apart at 1183. The test below works it out from the sheets and both pictures.
KNOB_REACH = 1183


def drawn_ring(name: str, size: tuple[float, float], row: int) -> list[int]:
    """The px of a box of size px (its columns from 0 at its left) that the opaque part of a picture of the case
    (parts/<name>.webp, drawn into the box at 200%) covers on the box's row `row` (from 0 at its top), as the page draws it: each
    px shows the mean of the picture's 2 x 2 px under it, and is the picture's where that mean alpha is at least half (128 of
    255). The box stands on whole px, as Chromium snaps it."""
    from PIL import Image
    with Image.open(WEBUI / "themes" / "overseer" / "parts" / f"{name}.webp") as picture:
        alpha = picture.convert("RGBA").getchannel("A")
    assert alpha.size == (2 * size[0], 2 * size[1]), (name, alpha.size, size)
    return [x for x in range(int(size[0]))
            if sum(alpha.getpixel((2 * x + i, 2 * row + j)) for i in (0, 1) for j in (0, 1)) >= 4 * 128]


def calc_px(value: str) -> float:
    """A length as the sheet resolves it, in px: "24px", or one sum or difference of two ("calc(22px - 80px)")."""
    found = re.fullmatch(r"calc\(\s*(-?[\d.]+)px\s*([-+])\s*(-?[\d.]+)px\s*\)", value)
    if found:
        return float(found[1]) + (1 if found[2] == "+" else -1) * float(found[3])
    assert value.endswith("px"), value
    return float(value[:-2])


def test_the_knob_group_waits_under_the_access_panel_wherever_the_panel_would_stand_too_near_it() -> None:
    """#81 (round 3's A; the critic's fix, 2026-12-23; Chris's answer of 2026-12-24; its review): while the opening plays
    (#screen.ov-wait) DATA HEALTH waits under the access panel at every width, and the knob, ACCENT and the colour keys (.nm-phos)
    wait too wherever the panel would stand too near them: a page narrower than 1183 px, not only at 1000 px or less, where DATA
    HEALTH is not shown. Chris chose that the knob's ring never stand nearer the fourth try lamp's ring than the try lamps' rings
    stand to each other. Measured as the page draws them, on the lamps' middle row (the panel stands in DATA HEALTH's box, TRIES
    over the lamps, the two centred in it; .nm-phos stands at the same top): the px of metal between two lamps' rings (their 2 px
    gap and what each ring's picture leaves clear of its box) and between the fourth lamp's ring and the knob's (drawn by
    .nm-phos's ::before, its picture placed by the box's --os-knob-x and --os-knob-y and the knob's layer of its background).
    The knob group may show from the first width where the second is at least the first: 1183 px, with 7 px at 1182 and 9 at
    1184 (the review's browser films: 8 and 9 px of metal at 1183 and 1184, and the lamps' 8). So a change to either picture,
    to the knob's place or to the panel's widths moves the reach, and fails here until the query follows. (The first version read
    the lamp's picture alone and took the knob group's box for the knob's ring.) The curtain holds the same rule at the same
    widths, by the same query, so the opening's first frame never takes the knob group away (before #81's critic, the curtain
    showed it from 1001 to 1174 px and the first frame hid it). Out of the opening (no ov-wait, no curtain) nothing waits."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    css = overseer_page_css()
    sheet = css_cascade.Sheet(css, tokens, 1184, 741)
    part = ov_hack()
    px = lambda name, prop: calc_px(sheet.value(part[name][0], prop, part[name][1]))        # noqa: E731
    lamp, lamp_h, gap = px("lamp", "width"), px("lamp", "height"), px("lamps", "gap")
    panel = px("prompt", "width") + float(sheet.value(part["prompt"][0], "margin").split()[1][:-2]) + px("small rim", "width") + \
        px("tries", "margin-left") + 4 * lamp + 3 * gap
    side = float(sheet.value(ov_dashboard(), "padding").split()[1][:-2]) + \
        float(sheet.value(ov_dashboard("div.nm-app"), "border-width")[:-2])     # the case's side and the rim: the panel's left
    phos = ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-phos")
    health = ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-health")
    knob = side + calc_px(sheet.value(phos, "right")) + calc_px(sheet.value(phos, "width"))    # its box's left, from the right end
    # the lamps' middle row, in the panel's box (DATA HEALTH's, whose top .nm-phos shares): TRIES (its type's line) and its gap,
    # then the lamps, the two centred in the box's height
    assert sheet.value(health, "top") == sheet.value(phos, "top") and sheet.value(part["band"][0], "align-items") == "center"
    assert sheet.value(part["tries"][0], "flex-direction") == "column"
    label = re.search(r"([\d.]+)px/([\d.]+)", sheet.value(part["tries label"][0], "font"))
    label_h = float(label[1]) * float(label[2])
    label_gap = calc_px(sheet.value(part["tries label"][0], "margin").split()[2])
    lamp_top = (calc_px(sheet.value(health, "height")) - (label_h + label_gap + lamp_h)) / 2 + label_h + label_gap
    middle = round(lamp_top + lamp_h / 2)
    ring = drawn_ring("lamp", (lamp, lamp_h), middle - round(lamp_top))
    left, right = ring[0], lamp - 1 - ring[-1]                     # the lamp's box clear of its ring, either side
    spacing = right + gap + left                                   # the metal between two lamps' rings
    # the knob: its picture's box in .nm-phos's (the ::before's place, and the knob's layer of its background)
    layer = re.search(r'url\("[^"]*/knob\.webp"\) (-?[\d.]+)px (-?[\d.]+)(?:px)? / ([\d.]+)px ([\d.]+)px',
                      sheet.value(phos, "background", "::before"))
    knob_x = calc_px(sheet.value(phos, "left", "::before")) + float(layer[1])
    knob_y = calc_px(sheet.value(phos, "top", "::before")) + float(layer[2])
    knob_ring = drawn_ring("knob", (float(layer[3]), float(layer[4])), middle - round(knob_y))
    first = knob_x + knob_ring[0]                                  # the knob's ring's first px, from .nm-phos's left
    # the metal on that row between the fourth lamp's ring (its last px: side + panel - 1 - right) and the knob's, in a page this wide
    metal = lambda width: (width - knob + first) - (side + panel - 1 - right) - 1        # noqa: E731
    assert (side, panel, knob) == (22, 600, 553), (side, panel, knob)
    assert (round(lamp_top, 2), middle, middle - round(lamp_top)) == (25.05, 37, 12) and (left, right, spacing) == (3, 3, 8)
    assert (knob_x, knob_y, knob_ring[0], first) == (-10, -2, 7, -3), (knob_x, knob_y, knob_ring[:1], first)
    assert (metal(1182), metal(KNOB_REACH), metal(1184)) == (7, 8, 9)
    assert next(width for width in range(1000, 1400) if metal(width) >= spacing) == KNOB_REACH
    queries = {r.ancestors for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ".nm-phos" in r.header}
    assert queries == {(f"@media (max-width: {KNOB_REACH - 1}.98px)",)}, queries
    phos_rules = [r.header for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ".nm-phos" in r.header]
    assert len(phos_rules) == 1 and "#screen.ov-wait .nm-phos" in phos_rules[0] and '[data-fx-boot="overseer"] .nm-phos' in phos_rules[0]
    for width in (704, 1000, 1001, 1100, 1174, 1175, 1182, KNOB_REACH, 1184, 1440):
        here = css_cascade.Sheet(css, tokens, width, 741)
        for due, waiting in ((True, False), (False, True)):
            keys = here.value(ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-phos", fx_boot=due, waiting=waiting), "visibility")
            health = here.value(ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-health", fx_boot=due, waiting=waiting), "visibility")
            assert keys == ("hidden" if width < KNOB_REACH else None), (width, due, waiting, keys)
            assert health == "hidden", (width, due, waiting, health)
        assert here.value(ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-phos"), "visibility") is None, width
        assert here.value(ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-health"), "visibility") is None, width


def test_the_page_on_the_main_screen_waits_while_the_opening_plays() -> None:
    """#81's review (tests/browser/opening_probe.js): the big screen stands 4 px into the main screen's box, so the 1 px the
    collar laps onto the glass is the case's. The page reaches that px where the screen cuts it (a card at the screen's foot at
    1100 x 700, the menu's rule at its sides), and it changed there while the opening played, as the readings came in. So while
    the opening plays (#screen.ov-wait) the menu and #main wait undrawn, as under the curtain, and come on at the hand-over,
    when ov-wait comes off with the entrance
    (test_data_health_waits_under_the_access_panel_until_the_hand_over_however_the_opening_ends). The rest of the case stays
    drawn: the main screen itself, the header's instruments and the knob group where the panel does not reach it. Out of the
    opening nothing of the page waits."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    css = overseer_page_css()
    menu = ("div.nm-app", "nav.nm-nav", "ol#menu.nm-menu")
    page = ("div.nm-app", "main#main.nm-main")
    for width in (704, 1100, KNOB_REACH, 1184, 1440):
        sheet = css_cascade.Sheet(css, tokens, width, 741)
        for parts in (menu, page):
            assert sheet.value(ov_dashboard(*parts, waiting=True), "visibility") == "hidden", (width, parts)
            assert sheet.value(ov_dashboard(*parts, fx_boot=True), "visibility") == "hidden", (width, parts)
            assert sheet.value(ov_dashboard(*parts), "visibility") is None, (width, parts)
        for parts in (("div.nm-app",), ("header.nm-bar", "div.nm-bar-r", "span#uplink.nm-uplink")):
            assert sheet.value(ov_dashboard(*parts, waiting=True), "visibility") is None, (width, parts)
        keys = sheet.value(ov_dashboard("div.nm-app", "nav.nm-nav", "div.nm-phos", waiting=True), "visibility")
        assert keys == ("hidden" if width < KNOB_REACH else None), (width, keys)


def test_the_overseer_hand_over_gives_data_health_back_in_one_step() -> None:
    """#81 (round 3's A): at 2150 ms, in the frame the overlay takes is-leave, the access panel goes in one step (no fade: it is
    hidden, not faded), with the big screen's dark under its opaque screen, and DATA HEALTH is back in its place (overseer.js
    takes ov-wait off #screen in the same frame: the node test holds it), its cells under covers that show from then and fade
    with the overlay; the other covers and the big screen fade with it. Before the hand-over the cells' covers are not drawn
    (the panel stands there). Nothing of the panel animates out."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    sheet = css_cascade.Sheet(overseer_page_css(), tokens, 1184, 741)
    for leaving in (False, True):
        part = ov_hack(leaving=leaving)
        for name in ("band", "big dark"):
            assert sheet.value(part[name][0], "visibility") == ("hidden" if leaving else None), (leaving, name)
        assert sheet.value(part["late cover"][0], "visibility") == (None if leaving else "hidden"), leaving
        for name in ("cover", "lens cover", "big screen", "big rim"):
            assert sheet.value(part[name][0], "visibility") is None, (leaving, name)
        overlay = part["overlay"][0]
        assert sheet.declared(overlay, len(overlay) - 1).get("animation") == ("ovx-out var(--ov-fade) ease both" if leaving else None)
        for name in ("band", "prompt", "small rim", "lamp", "tries label"):
            assert sheet.value(part[name][0], "animation") is None and sheet.value(part[name][0], "transition") is None, name


@ui_only
def test_the_overseer_opening_plays_once_hands_over_and_can_be_skipped(engine: dict[str, Any]) -> None:
    """#81 (option B on the dashboard's case), on the small page with motion.js and overseer.js and the catalog's words, the
    clock moved a frame at a time. The overlay is up at once (aria-hidden, the curtain gone, the entrance parked) and holds the
    big screen and the access panel and nothing else (no metal; the page has no layout here, so no covers, and the mockup
    grid's place): the big screen's rim over its dark and its screen, which sets no height of its own (the main screen's rule
    draws its glass and its fade); the panel 3 px in and 8 px under the big screen, 58 px tall: the prompt, the small screen
    (52 px of glass inside its rim) and TRIES over four lamps, each the case's lamp. 20 rows in three columns from C1A0, 7E40
    and 3B10, 16 characters a row, each word in its slot with a space either side, the only letters in the dump. The head
    types from 200 ms, 3.5 ms a step (a letter, the version), its rule at 378.5 ms; the rows show from 420.5 ms and all 20 by
    648.5, the input line at 678.5. TOKENS is picked at 900 ms, logs its one line (DENIED, 1 IN PLACE) at 1100 and the
    rightmost lit lamp goes out; DIGITS 4 at 1400; LIMITS logs CODE ACCEPTED at 1700 in the input line's place, last, and puts
    none out. Nothing changes from then to 2149 ms; at 2150 the hand-over sets the flag and starts the fade, and the page
    enters under it; the overlay is gone by 2500. A variant change does not play it again. A click, Esc, Enter or Space during
    the first guess goes to the fade at once (the print stops where it is), the overlay gone 340 ms later; a resize takes it
    away at once, with no fade (the covers, the big screen and the panel were measured in the old layout); another key does
    nothing. Reduce motion coming on mid-play or during the fade, and a theme change, take the overlay away at once and set the
    flag; under reduced motion none plays and the flag is set; once seen, none plays."""
    b = engine["overseerBoot"]
    built = b["built"]
    english = json.loads(read("i18n/en.json"))
    assert built["up"] and built["on"] and built["hidden"] == "true" and built["active"] is True
    assert built["curtainBefore"] == "overseer" and built["curtain"] is None and built["flag"] is None
    assert built["times"] == ["200ms", "300ms"] and built["overlay"] == "ov-boot is-on"
    assert built["parts"] == ["ov-b-lip ov-b-big", "ov-b-band"], built["parts"]
    assert built["big"] == ["18.00px", "84.00px", "1148.00px", "579.00px"] and built["bigParts"] == ["ov-b-off", "ov-b-scr"]
    assert built["bigH"] is None
    assert built["band"] == ["21.00px", "671.00px", "1145.00px", "58.00px"], built["band"]
    assert built["panel"] == ["nm-lbl ov-b-ask", "ov-b-lip ov-b-log", "ov-b-tries"] and built["smallH"] == "52"
    assert built["labels"] == [english[OVERSEER_KEYS["code"]], english[OVERSEER_KEYS["tries"]]]
    assert built["lampClasses"] == ["os-lamp ov-b-lamp"] * 4 and built["lamps"] == 4
    assert built["rows"] == 20 and built["addresses"] == ["C1A0  ", "C2D0  ", "7E40  ", "7F70  ", "3B10  ", "3C40  "]
    listed = english[OVERSEER_KEYS["words"]].split(" ")
    assert sorted(built["words"]) == sorted(listed) and built["slotted"] == dict(zip(listed, SLOTS_B)), built["slotted"]
    assert len(built["dump"]) == 60 and all(len(row) == 16 for row in built["dump"])
    junk = re.sub("|".join(f" {w} " for w in listed), "", "".join(built["dump"]))
    assert set(junk) <= set(JUNK_B) and "|" not in "".join(built["dump"])
    at = b["at"]
    name = english[OVERSEER_KEYS["name"]].replace("{version}", "2.4.0") + " \u00b7 " + english[OVERSEER_KEYS["rights"]]
    assert at["199"]["printed"] == [""] and at["212"]["printed"] == ["CLA"]          # 203.5, 207 and 210.5 ms
    assert at["377"]["printed"] == [name] and not at["377"]["rule"] and at["380"]["rule"]
    assert [at[t]["shown"] for t in ("420", "421", "648", "649")] == [0, 1, 19, 20]
    assert at["678"]["log"] == [[">", "ov-r-in off", None]] and at["679"]["log"] == [[">", "ov-r-in", None]]
    assert at["679"]["sel"] == [] and at["900"]["sel"] == ["TOKENS"] and at["1000"]["log"] == [[">TOKEN", "ov-r-in", None]]
    miss = english[OVERSEER_KEYS["miss"]]
    first = [miss.replace("{word}", "TOKENS").replace("{n}", "1"), "ov-r-ln", None]
    second = [miss.replace("{word}", "DIGITS").replace("{n}", "4"), "ov-r-ln", None]
    assert at["1101"]["log"] == [first, [">", "ov-r-in", None]] and at["1101"]["sel"] == [] and at["1101"]["lamps"] == 3
    assert at["1195"]["lamps"] == 3 and at["1401"]["log"] == [first, second, [">", "ov-r-in", None]] and at["1401"]["lamps"] == 2
    assert at["1500"]["sel"] == ["LIMITS"] and at["1612"]["log"][-1] == [">LIMIT", "ov-r-in", None]
    hit = [english[OVERSEER_KEYS["hit"]].replace("{word}", "LIMITS"), "ov-r-ln ov-r-ok", None]
    assert at["1701"]["log"] == [first, second, hit] and at["1701"]["lamps"] == 2
    for t in ("2140", "2149"):
        assert at[t] == at["1701"] and not at[t]["leaving"] and at[t]["flag"] is None and at[t]["active"] is True, t
    assert at["2150"]["leaving"] and at["2150"]["flag"] == "1" and at["2150"]["active"] is False
    assert b["handover"]["leaving"] and b["beforeRemoved"]["up"] and not b["removed"]["up"] and not b["variantChange"]["up"]
    for way in ("click", "Escape", "Enter", " "):
        skip = b["skips"][way]
        assert skip["at"]["leaving"] and skip["at"]["flag"] == "1" and skip["at"]["active"] is False, way
        assert skip["typing"]["log"] == [[">TOKEN", "ov-r-in", None]], way             # the print stopped where it was
        assert skip["later"]["up"] and not skip["gone"]["up"], way
    for when, state in b["skips"]["resize"].items():
        assert not state["up"] and state["flag"] == "1" and state["active"] is False, when
    assert not b["skips"]["a"]["at"]["leaving"] and b["skips"]["a"]["gone"]["up"] and b["skips"]["a"]["gone"]["flag"] is None
    for state in (b["reducedMidPlay"], b["reducedLeaving"], b["themeMidPlay"]):
        assert not state["up"] and state["flag"] == "1" and state["active"] is False
    assert b["reduced"]["up"] is False and b["reduced"]["flag"] == "1" and b["reduced"]["curtainBefore"] is None
    assert b["seen"]["up"] is False and b["seen"]["curtainBefore"] == "overseer" and b["seen"]["curtain"] is None


@ui_only
def test_data_health_waits_under_the_access_panel_until_the_hand_over_however_the_opening_ends(engine: dict[str, Any]) -> None:
    """#81 (round 3's A): from the frame the overlay goes up, #screen carries ov-wait, under which the motion sheet keeps DATA
    HEALTH undrawn, and the knob group where the panel would stand too near it
    (test_the_knob_group_waits_under_the_access_panel_wherever_the_panel_would_stand_too_near_it). It comes off in the frame
    that adds is-leave, so DATA HEALTH is back in one step as the panel goes: waiting at 2149 ms, not at 2150. On a click, Esc,
    Enter or Space it comes off with the skip's is-leave; on a resize, reduce motion, a theme change or the failsafe with the
    overlay, at once. It is never put on when no opening plays: under reduced motion, once seen, with Nostromo's sheet standing
    in, or while a theme just switched to waits for its sheet."""
    b = engine["overseerBoot"]
    assert b["built"]["waiting"] is True
    for t in ("679", "1701", "2149"):
        assert b["at"][t]["waiting"] and not b["at"][t]["leaving"], t
    assert not b["at"]["2150"]["waiting"] and b["at"]["2150"]["leaving"]                # the same frame
    assert not b["handover"]["waiting"] and not b["removed"]["waiting"]
    for way in ("click", "Escape", "Enter", " "):
        assert b["skips"][way]["at"]["leaving"] and not b["skips"][way]["at"]["waiting"], way
    assert not b["skips"]["resize"]["at"]["up"] and not b["skips"]["resize"]["at"]["waiting"]
    assert b["skips"]["a"]["at"]["waiting"] and b["skips"]["a"]["gone"]["waiting"]        # another key changes nothing
    for name in ("reducedMidPlay", "reducedLeaving", "themeMidPlay", "reduced", "seen"):
        assert not b[name]["waiting"], name
    assert not b["sheets"]["lost"]["waiting"] and b["sheets"]["own"]["waiting"]
    assert b["failsafe"]["before"]["waiting"] and not b["failsafe"]["after"]["waiting"]
    w = b["waiting"]
    assert not w["start"]["waiting"] and not w["sheet"]["waiting"] and w["up"]["waiting"] and w["beforeHandover"]["waiting"]
    assert not w["handover"]["waiting"]
    for how in ("theme", "reduced", "failed"):
        assert not w[how]["at"]["waiting"] and not w[how]["later"]["waiting"], how


@ui_only
def test_a_resize_takes_the_overseer_opening_away_at_once_even_during_its_fade(engine: dict[str, Any]) -> None:
    """#81 (round 3's critics): the covers, the big screen and the panel are placed by measure once, so a resize would leave them
    off their screens for as long as the overlay stays. A resize during the first guess takes it all away at once
    (test_the_overseer_opening_plays_once_hands_over_and_can_be_skipped), and so does one during the fade after a skip, where it
    once did nothing (the skip had already started the fade): the overlay gone in that frame, the flag set and the entrance
    played, and the window's resize listener gone with it."""
    f = engine["overseerBoot"]["resizedInFade"]
    assert f["before"]["up"] and f["before"]["leaving"] and f["before"]["flag"] == "1"
    assert not f["at"]["up"] and f["at"]["flag"] == "1" and f["at"]["active"] is False
    assert f["listening"] == 0


@ui_only
def test_the_overseer_opening_skips_itself_when_nostromos_sheet_stands_in_for_overseers(engine: dict[str, Any]) -> None:
    """#81 (round 3's critics, with #82): when overseer.css does not load, app.js's rescue points the theme's link
    (#theme-css) at Nostromo's sheet. The page is then not drawn as the case, so the opening would play over a page that is
    not Overseer's: it is skipped as under reduced motion, with no overlay, the flag set and the curtain gone, so the page
    shows at once. With the server's own link it plays. A sheet that fails while a theme just switched to is waiting for it
    ends the wait the same way at the next look: the flag set, and no overlay ever."""
    s = engine["overseerBoot"]["sheets"]
    assert s["lost"]["curtainBefore"] == "overseer" and s["lost"]["curtain"] is None
    assert not s["lost"]["up"] and s["lost"]["flag"] == "1" and s["lost"]["active"] is False
    assert s["own"]["up"] and s["own"]["flag"] is None and s["own"]["active"] is True
    failed = engine["overseerBoot"]["waiting"]["failed"]
    for when in ("at", "later"):
        assert not failed[when]["up"] and failed[when]["flag"] == "1" and failed[when]["active"] is False, when


@ui_only
def test_a_language_plays_its_own_hack_list_or_englishs_marked_as_english(engine: dict[str, Any]) -> None:
    """#81: on a French page whose list keeps the rules, the dump holds French's words, unmarked, each guess is French's and
    the code's line is French's hit; a list that breaks them (a word longer than the rest, a word twice, words too long for
    their slots, the code guessed first, a code that is no guess's last, a guess that is no word of the list, a word with a
    digit, one with a junk symbol, the pseudo-locale's bracketed list) gives way to English's three, each word in the dump and
    each guess in its line marked lang="en", while the lines, the prompt and TRIES stay the page's. Where the page keeps its
    list but has no lines of its own, each line is English standing in (lang="en") and the French guess in it is marked as
    French. The name and the version are a brand mark (lang="en" translate="no")."""
    lists = engine["overseerBoot"]["lists"]
    french = json.loads(read("i18n/fr.json"))
    english = json.loads(read("i18n/en.json"))
    labels = [[french[OVERSEER_KEYS["code"]], None], [french[OVERSEER_KEYS["tries"]], None]]
    found = lists["french"]
    assert sorted(found["words"]) == sorted([w, None] for w in french[OVERSEER_KEYS["words"]].split(" "))
    assert found["guesses"] == [[g, None] for g in french[OVERSEER_KEYS["guesses"]].split(" ")]
    code = french[OVERSEER_KEYS["answer"]]
    assert found["log"][-1] == [french[OVERSEER_KEYS["hit"]].replace("{word}", code), "ov-r-ln ov-r-ok", None]
    lines = lists["englishLines"]
    assert sorted(lines["words"]) == sorted(found["words"]) and lines["guesses"] == [[g, "fr"] for g in french[OVERSEER_KEYS["guesses"]].split(" ")]
    assert lines["log"][-1] == [english[OVERSEER_KEYS["hit"]].replace("{word}", code), "ov-r-ln ov-r-ok", "en"]
    assert [line[2] for line in lines["log"]] == ["en"] * 3
    for name in ("long", "twice", "wide", "codeFirst", "notCode", "notWord", "digit", "symbol", "pseudo"):
        assert sorted(lists[name]["words"]) == sorted([w, "en"] for w in english[OVERSEER_KEYS["words"]].split(" ")), name
        assert lists[name]["guesses"] == [[g, "en"] for g in english[OVERSEER_KEYS["guesses"]].split(" ")], name
        hit = french[OVERSEER_KEYS["hit"]].replace("{word}", english[OVERSEER_KEYS["answer"]])
        assert lists[name]["log"][-1] == [hit, "ov-r-ln ov-r-ok", None], name
    for found in lists.values():
        assert found["head"][:2] == [["CLAUDE USAGE MONITOR V", "en", "no"], ["2.4.0", "en", "no"]]
        assert found["head"][2:] == [[" \u00b7 ", None, None], [french[OVERSEER_KEYS["rights"]], None, None]]
        assert found["labels"] == labels


@ui_only
def test_every_languages_print_ends_by_the_first_guess(engine: dict[str, Any]) -> None:
    """#81 (the guide's 7.1; option B): the head and the dump are printed, and the input line shown, before the first guess
    (900 ms) in every language, the pseudo-locale's longest head among them: English's 50 steps of 3.5 ms and the rule end at
    378.5 ms, the 20 rows at 648.5 and the input line shows at 678.5 (the first even frame after it here). No language needs the
    squeeze any more (the head is one line), but a head too long for 3.5 ms a step still types faster so its print ends by the
    first guess: an English page whose rights line is 150 letters long shows its input line before 900 ms, the whole head
    printed and nothing picked yet."""
    ends = engine["overseerBoot"]["printEnd"]
    assert set(ends) == {*i18n.LANGUAGES, i18n.PSEUDO, "squeezed"}
    for lang, end in ends.items():
        assert end["shown"] is not None and end["shown"] < 900, (lang, end["shown"])
        assert end["printed"] == end["head"] and len(end["head"]) == 1 and end["sel"] == [], (lang, end["sel"])
    assert ends["en"]["shown"] == 680 and ends["squeezed"]["shown"] > ends[i18n.PSEUDO]["shown"] > ends["en"]["shown"]
    assert ends["squeezed"]["head"][0].endswith("X" * 150)


@ui_only
def test_every_language_logs_each_miss_with_its_letters_in_place_and_ends_on_its_code(engine: dict[str, Any]) -> None:
    """#81's review, option B's lines: the counts are inPlace()'s in every language, not only English's: each language's run
    logs one line for each miss, its miss with the guess and its letters in place, worked out here from its own list (French
    MODULE 5 against MODÈLE, Turkish SAYAÇ 1 against SINIR), and its hit for the code, last, in the input line's place, with
    two lamps left. The pseudo-locale's lines are its own, its list English's."""
    ends = engine["overseerBoot"]["printEnd"]
    english = json.loads(read("i18n/en.json"))
    for lang, end in ends.items():
        if lang == "squeezed":
            continue
        labels = i18n.load_catalog(i18n.PSEUDO).own() if lang == i18n.PSEUDO else json.loads(read(f"i18n/{lang}.json"))
        listed = english if lang == i18n.PSEUDO else labels
        code = listed[OVERSEER_KEYS["answer"]]
        want = []
        for guess in listed[OVERSEER_KEYS["guesses"]].split(" "):
            if guess == code:
                want.append(labels[OVERSEER_KEYS["hit"]].replace("{word}", guess))
                continue
            count = sum(a == b for a, b in zip(guess, code))
            want.append(labels[OVERSEER_KEYS["miss"]].replace("{word}", guess).replace("{n}", str(count)))
        assert end["log"] == want and end["lamps"] == 2, (lang, end["log"], want)
    assert "MODULE · REFUSÉ · 5 EN PLACE" in ends["fr"]["log"] and "SAYAÇ · REDDEDİLDİ · 1 YERİNDE" in ends["tr"]["log"]


@ui_only
def test_a_short_big_screen_plays_the_twelve_row_dump(engine: dict[str, Any]) -> None:
    """#81 (option B): where the big screen, its rim included, is under 550 px tall the dump has 12 rows, the least that shows
    every word (each sits in a row under 12): the columns run C1A0 to C250, 7E40 to 7EF0 and 3B10 to 3BC0, every row 16
    characters; the 12th row shows at 552.5 ms, the input line one gap later (582.5 ms), and the run ends on CODE ACCEPTED with
    two lamps lit, as at 20 rows. Played on the app's smallest page (704 x 441) with no layout: the mockup grid's screen, 279 px
    tall."""
    short = engine["overseerBoot"]["short"]
    built, at = short["built"], short["at"]
    english = json.loads(read("i18n/en.json"))
    assert built["big"] == ["18.00px", "84.00px", "668.00px", "279.00px"] and built["rows"] == 12
    assert built["addresses"] == ["C1A0  ", "C250  ", "7E40  ", "7EF0  ", "3B10  ", "3BC0  "]
    assert sorted(built["words"]) == sorted(english[OVERSEER_KEYS["words"]].split(" "))      # all eleven, in their slots
    assert at["550"]["shown"] == 11 and at["553"]["shown"] == 12
    assert at["582"]["log"][-1] == [">", "ov-r-in off", None] and at["584"]["log"][-1] == [">", "ov-r-in", None]
    assert at["1701"]["log"][-1] == [english[OVERSEER_KEYS["hit"]].replace("{word}", "LIMITS"), "ov-r-ln ov-r-ok", None]
    assert at["1701"]["lamps"] == 2


@ui_only
def test_the_hacks_lines_close_only_as_far_as_its_type_and_a_short_screen_takes_the_small_type(engine: dict[str, Any]) -> None:
    """#81's review (option B's one head line): in a window shorter than the guide's smallest the screen's lines close up once,
    before anything shows, until the head, half a line and every row fit (fitLines), but never past the type's own block, which
    the pick's box fills (19 px at 16 px, 14 px at 12 px: Azeret Mono's ascent and descent): a screen too short for the big
    type's lines takes the small type first (.is-small: 12 px on 17 px lines, inset 10 and 12 px, the 900 px rule's). On a
    laid-out page of each size (the big screen 38 x 164 px less than the page, as Chromium measures it): 1184 x 741 and 1184 x
    714 (20 rows on exactly their room) untouched; 1184 x 713 drops to 12 rows; 1184 x 521 and 1184 x 455 close the big type's
    lines to 23 and 19 px; 1184 x 454 takes the small type, whose 17 px lines then fit, as they do at 1184 x 441 and in the
    smallest window (704 x 441, already small)."""
    fit = engine["overseerBoot"]["fit"]
    assert fit == {
        "1184x741": {"rows": 20, "small": False, "hl": None, "size": "16px", "line": "24px", "room": 543},
        "1184x714": {"rows": 20, "small": False, "hl": None, "size": "16px", "line": "24px", "room": 516},
        "1184x713": {"rows": 12, "small": False, "hl": None, "size": "16px", "line": "24px", "room": 515},
        "1184x521": {"rows": 12, "small": False, "hl": "23px", "size": "16px", "line": "23px", "room": 323},
        "1184x455": {"rows": 12, "small": False, "hl": "19px", "size": "16px", "line": "19px", "room": 257},
        "1184x454": {"rows": 12, "small": True, "hl": None, "size": "12px", "line": "17px", "room": 264},
        "1184x441": {"rows": 12, "small": True, "hl": None, "size": "12px", "line": "17px", "room": 251},
        "704x441": {"rows": 12, "small": False, "hl": None, "size": "12px", "line": "17px", "room": 251},
    }, fit
    for found in fit.values():                                    # every line fits, and holds its type's block
        size, line = float(found["size"][:-2]), float(found["line"][:-2])
        assert (1.5 + found["rows"]) * line <= found["room"] and line >= round(size * 1.2), found
    sheet = CSS["themes/overseer.motion.css"]
    narrow = [r.body for r in sheet if r.header == 'html[data-theme="overseer"] .ov-h' and r.ancestors == ("@media (max-width: 900px)",)]
    short = [r.body for r in sheet if r.header == 'html[data-theme="overseer"] .ov-h.is-small' and not r.ancestors]
    assert [" ".join(body.split()) for body in narrow + short] == ["--hf: 12px; --hl: 17px; inset: 10px 12px;"] * 2   # one small type
    assert "var LINE_MIN_EM = 1.2;" in read("themes/overseer.js")


@ui_only
def test_the_opening_stands_in_the_dashboards_own_places_as_measured_under_the_curtain(engine: dict[str, Any]) -> None:
    """#81 (round 3's A): on a page laid out under the curtain the big screen's rim is the main screen's box (.nm-app) as
    measured, in #screen's own coordinates (the overlay is #screen's child), so the one screen is where the dashboard's is at
    any size of the window and wherever #screen sits in it; the dump has 20 rows where that box, its rim included, is 550 px
    tall or more (a 1184 x 714 page) and 12 below it (1184 x 713). The access panel's band stands in DATA HEALTH's box (#health:
    its left, its top and its 58 px) and runs to the big screen's right edge; in a page 1000 px wide or less, which shows no
    DATA HEALTH, in the same place: 3 px in from the big screen's left, 8 px under it."""
    assert {k: {n: v for n, v in found.items() if n in ("big", "rows", "band")} for k, found in engine["overseerBoot"]["placed"].items()} == {
        "1184x741": {"big": ["19.00px", "85.00px", "1146.00px", "577.00px"], "rows": 20, "band": ["22.00px", "670.00px", "1143.00px", "58.00px"]},
        "1184x714": {"big": ["19.00px", "85.00px", "1146.00px", "550.00px"], "rows": 20, "band": ["22.00px", "643.00px", "1143.00px", "58.00px"]},
        "1184x713": {"big": ["19.00px", "85.00px", "1146.00px", "549.00px"], "rows": 12, "band": ["22.00px", "642.00px", "1143.00px", "58.00px"]},
        "1440x900": {"big": ["19.00px", "85.00px", "1402.00px", "736.00px"], "rows": 20, "band": ["22.00px", "829.00px", "1399.00px", "58.00px"]},
        "1000x741": {"big": ["19.00px", "85.00px", "962.00px", "577.00px"], "rows": 20, "band": ["22.00px", "670.00px", "959.00px", "58.00px"]},
        "704x441": {"big": ["19.00px", "85.00px", "666.00px", "277.00px"], "rows": 12, "band": ["22.00px", "370.00px", "663.00px", "58.00px"]},
        "1184x741 at 6,4": {"big": ["19.00px", "85.00px", "1146.00px", "577.00px"], "rows": 20, "band": ["22.00px", "670.00px", "1143.00px", "58.00px"]},
    }, engine["overseerBoot"]["placed"]
    assert overseer_hack()["tallAt"] == 550


@ui_only
def test_the_opening_covers_the_dashboards_small_screens_and_puts_its_lamp_out(engine: dict[str, Any]) -> None:
    """#81 (round 3's A): while the opening plays, the dashboard's instruments are dark. On a page laid out under the curtain the
    overlay covers each small screen the page shows, 4 px inside the element's box (inside its 3 px rim and the 1 px its
    collar's picture laps onto the glass, which stays the collar's: #81's review saw the covers hide it, so a ring of every
    covered collar changed as the opening began and cross-faded back at the hand-over): the header's three gauges, LINK and
    DATA AGE, and the four DATA HEALTH cells, whose covers show from the hand-over (ov-c-late: the panel stands there until
    then); and it puts the LINK lamp out, a 9 px lens 7.5 px inside its 24 px ring. Every cover is the overlay's own child, so
    it goes with the overlay's fade and the screens and the lamp come on as the page enters. A screen the page does not show
    (the gauges and DATA HEALTH in a page 1000 px wide or less) gets none."""
    placed = engine["overseerBoot"]["placed"]
    gauge, cell = ["58.00px", "46.00px"], ["104.75px", "20.00px"]
    assert placed["1184x741"]["covers"] == [
        ["ov-c ov-c-scr", "364.45px", "12.00px", *gauge], ["ov-c ov-c-scr", "448.45px", "12.00px", *gauge],
        ["ov-c ov-c-scr", "532.45px", "12.00px", *gauge], ["ov-c ov-c-scr", "785.38px", "30.00px", "126.00px", "24.00px"],
        ["ov-c ov-c-scr", "993.00px", "30.00px", "58.00px", "24.00px"],
        ["ov-c ov-c-scr ov-c-late", "146.00px", "696.55px", *cell], ["ov-c ov-c-scr ov-c-late", "266.75px", "696.55px", *cell],
        ["ov-c ov-c-scr ov-c-late", "387.50px", "696.55px", *cell], ["ov-c ov-c-scr ov-c-late", "508.25px", "696.55px", *cell],
        ["ov-c ov-c-lens", "765.38px", "37.50px", "9.00px", "9.00px"]], placed["1184x741"]["covers"]
    assert placed["1184x741 at 6,4"]["covers"] == placed["1184x741"]["covers"]            # in #screen's own coordinates
    for size in ("1000x741", "704x441"):
        assert [c[0] for c in placed[size]["covers"]] == ["ov-c ov-c-scr", "ov-c ov-c-scr", "ov-c ov-c-lens"], size
    for found in placed.values():
        assert found["everyCover"] == len(found["covers"])                                  # all the overlay's own children
    assert overseer_hack()["OH"]["handover"] == 2150


@ui_only
def test_a_theme_switched_to_overseer_keeps_the_entrance_for_the_hand_over_while_its_sheet_comes(engine: dict[str, Any]) -> None:
    """#81's review: a switch to Overseer finds the page laid out by the last theme's sheet, so the hack waits for overseer.css
    (50 ms at a time, 600 at most) to measure the screens where Overseer puts them. The entrance waits with it (FX.boot.hold()
    before the wait): when the sheet comes in, app.js redraws the page and asks for its entrance, which once played at once,
    before the overlay was up, and none was left for the hand-over. Here the sheet comes at 120 ms and the entrance is asked
    for then: it parks, the overlay goes up at the next look, and the entrance plays under the fade at the hand-over, 2150 ms
    after the overlay. A theme change, reduce motion or the sheet failing (#82's rescue) during the wait ends it at once (the
    flag set for reduce motion and the failed sheet only), and no overlay ever goes up."""
    w = engine["overseerBoot"]["waiting"]
    assert w["start"]["curtain"] is None and not w["start"]["up"] and w["start"]["active"] is True and not w["start"]["run"]
    assert not w["sheet"]["up"] and w["sheet"]["active"] is True and not w["sheet"]["run"]           # asked for, and parked
    assert w["upAt"] is not None and 120 <= w["upAt"] <= 200 and w["up"]["up"] and not w["up"]["run"]
    assert w["beforeHandover"]["up"] and not w["beforeHandover"]["leaving"] and not w["beforeHandover"]["run"]
    assert w["handover"]["leaving"] and w["handover"]["run"] and w["handover"]["flag"] == "1" and w["handover"]["active"] is False
    for how, flag in (("theme", None), ("reduced", "1"), ("failed", "1")):
        assert w[how]["at"]["active"] is False and w[how]["at"]["flag"] == flag and not w[how]["at"]["up"], how
        assert not w[how]["later"]["up"] and w[how]["later"]["active"] is False, how


@ui_only
def test_the_overseer_failsafe_takes_the_overlay_away_when_the_hand_over_never_comes(engine: dict[str, Any]) -> None:
    """#81 (the guide's 7.1): whatever happens, the overlay goes at 2990 ms (its removal and 500). With the hand-over's timer
    lost, the overlay is still up at 2980 ms with the entrance parked and DATA HEALTH waiting, and by 3000 it is gone, the flag
    set, nothing waiting and the entrance played."""
    f = engine["overseerBoot"]["failsafe"]
    assert f["before"]["up"] and not f["before"]["leaving"] and f["before"]["active"] is True and not f["before"]["run"]
    assert not f["after"]["up"] and f["after"]["flag"] == "1" and f["after"]["active"] is False and f["after"]["run"]


@ui_only
def test_the_overseer_opening_goes_up_only_once_its_case_is_in(engine: dict[str, Any]) -> None:
    """#81's review (B1, B2, G1 and F2: the opening went up before its case was finished, so the metal changed under it). On
    a first open overseer.js comes with the first state, and so does the themes list: the colour keys, with the knob's turn to
    the chosen one and its lit tick, came in 17 to 35 ms after the overlay. On a switch the look's fonts (font-display: block)
    came in after the covers were placed and moved LINK, its lamp and the gauges 3 to 5 px from under them. And the access
    screen's collar, the one part of the case no rule names before the overlay, was asked for only then and showed a bare hole
    first. So the overlay goes up once the case is in, looked at every 50 ms: the keys drawn and no font loading (caseIn), the
    keys' pictures decoded (keysIn, test_the_curtain_and_the_opening_wait_for_the_keys_pictures; this page's sheet names none),
    and the rest of the case's (partsIn, test_the_curtain_and_the_opening_wait_for_the_rest_of_the_cases_pictures; none here
    either), and the collar's picture decoded (collarIn: asked for once, as soon as the sheet names it). Until the case is in the shared
    curtain holds (no ov-case-in), so the page is never shown while it is being filled in; from then the curtain is the dark
    console; the overlay takes the mark away with the curtain. The entrance asked for while it waits parks (FX.boot.hold():
    the curtain stays up) and plays under the hand-over. Here the keys come at 80 ms, the fonts at 150 and the collar at 220,
    and the overlay goes up at the next look. 600 ms at most: keys that never come (the themes list failed) leave it to go up on
    what is there, the case never shown dark first (the small page's frames are 16 ms, so its twelve looks of 50 ms end by
    800); a picture that does not decode holds nothing."""
    w = engine["overseerBoot"]["caseWait"]
    assert w["pictures"] == ["/static/themes/overseer/parts/access.webp"] and w["asks"] == 1
    start, asked, keys, fonts, up = w["start"], w["asked"], w["keys"], w["fonts"], w["up"]
    assert not start["up"] and start["curtain"] == "overseer" and start["active"] is True and not start["caseIn"]
    assert not asked["up"] and not asked["run"] and asked["active"] is True and asked["curtain"] == "overseer"
    assert not keys["up"] and not keys["caseIn"] and keys["curtain"] == "overseer"          # the keys in, a font loading
    assert not fonts["up"] and fonts["caseIn"] and fonts["curtain"] == "overseer"           # the case in, the collar not
    assert 220 < w["upAt"] <= 290, w["upAt"]
    assert up["up"] and up["curtain"] is None and not up["caseIn"] and up["waiting"] and up["active"] is True and not up["run"]
    h = w["handover"]
    assert h["leaving"] and h["run"] and h["flag"] == "1" and h["active"] is False
    capped = w["capped"]
    assert not capped["before"]["up"] and capped["before"]["curtain"] == "overseer" and not capped["before"]["caseIn"]
    assert 600 <= capped["upAt"] <= 800 and capped["up"]["up"] and capped["up"]["curtain"] is None and not capped["up"]["caseIn"]
    assert w["failed"]["upAt"] is not None and w["failed"]["upAt"] <= 80, w["failed"]


OV_KEY_PICTURE = re.compile(r'(--os-key-[\w-]+): url\("(/static/themes/overseer/parts/[\w-]+\.webp)"\);')


def overseer_root_key_pictures() -> dict[str, str]:
    """Every key's picture overseer.css names on :root: {name: its URL}."""
    roots = [r.body for r in css_rules(read("themes/overseer.css")) if r.header == ":root" and not r.ancestors]
    return dict(OV_KEY_PICTURE.findall("".join(roots)))


def test_the_overseer_wait_asks_for_every_keys_pictures_the_sheet_names() -> None:
    """#81's recheck: the wait decodes every key's pictures the sheet names on :root (KEYS in overseer.js, each with its ring,
    its face and its pressed face), REFRESH's and the five colours', Boy before Pip: a key added to the sheet without its name
    in the list, or a name the sheet does not set, fails here."""
    script = read("themes/overseer.js")
    listed = re.search(r"var KEYS = (\[[^\]]*\]);", script)
    endings = re.search(r"KEYS\.forEach\(function \(key\) \{\s*(\[[^\]]*\])\.forEach", script)
    assert listed and endings, "overseer.js lists no keys whose pictures its wait decodes"
    keys, ends = json.loads(listed.group(1)), json.loads(endings.group(1))
    named = [f"--os-key-{key}{end}" for key in keys for end in ends]
    assert keys == ["refresh", "boy", "pip", "rocket", "hotrod", "tesla"] and ends == ["-ring", "", "-pressed"]
    pictures = overseer_root_key_pictures()
    assert len(pictures) == 18 and sorted(named) == sorted(pictures), (named, sorted(pictures))
    assert "var keysIn = pictures(KEY_PICTURES);" in script and "var collarIn = pictures([\"--os-access\"]);" in script


@ui_only
def test_the_curtain_and_the_opening_wait_for_the_keys_pictures(engine: dict[str, Any]) -> None:
    """#81's recheck (RC1): the wait held for the colour keys' buttons, not their photographed faces. A key's ring, face and
    pressed face were asked for only once the themes list drew its button, and came 6 to 15 ms after it, so the dark console
    could show the keys as bare words for a frame, and with the pictures late the opening went up over bare keys and their
    faces came in under it. Now every key's pictures the sheet names on :root (REFRESH's and the five colours', 18) are asked
    for at the first look with the sheet in, with the collar, all at once and once only, and decoded in the same wait: the case
    is in (ov-case-in: the curtain may show it) only once they are, so the console's first frame shows the faces, and the
    overlay goes up with them. Here the keys come at 80 ms, the fonts and the collar at 150: at 446 ms, the keys' pictures
    still on their way, nothing shows (no ov-case-in, the curtain up, no overlay); they come then and the overlay goes up at
    the next look. They come past half the wait's 600 ms (#81's second recheck, F1: at 300 ms a wait that stopped waiting for
    them after 300 passed). With the keys' pictures in first and the collar late, the curtain shows the case as soon as they
    are, and the overlay goes up with the collar. A picture that does not decode holds nothing."""
    w = engine["overseerBoot"]["keyWait"]
    held = w["held"]
    assert not held["up"] and not held["caseIn"] and held["curtain"] == "overseer" and held["active"] is True, held
    wanted = ["/static/themes/overseer/parts/access.webp", *overseer_root_key_pictures().values()]
    assert sorted(w["asked"]) == sorted(wanted) and w["asks"] == 19, w["asked"]
    assert not w["start"]["up"] and not w["start"]["caseIn"] and w["start"]["curtain"] == "overseer"
    assert w["upAt"] is not None and 446 < w["upAt"] <= 520, w["upAt"]
    assert w["up"]["up"] and w["up"]["curtain"] is None and not w["up"]["run"]
    assert not w["noFaces"]["caseIn"] and not w["noFaces"]["up"] and w["noFaces"]["curtain"] == "overseer"
    assert w["faces"]["caseIn"] and not w["faces"]["up"] and w["faces"]["curtain"] == "overseer"
    assert w["collarUpAt"] is not None and 160 < w["collarUpAt"] <= 240, w["collarUpAt"]
    assert w["failedUpAt"] is not None and w["failedUpAt"] <= 80, w["failedUpAt"]


OV_ROOT_PICTURE = re.compile(r'(--os-[\w-]+): url\("(/static/themes/overseer/parts/[\w-]+\.webp)"\);')


def overseer_root_pictures() -> dict[str, str]:
    """Every picture overseer.css names on :root, in its order: {name: its URL} (the block build_css.py writes from parts.json:
    the case's parts, the keys' among them, and the access screen's collar)."""
    roots = [r.body for r in css_rules(read("themes/overseer.css")) if r.header == ":root" and not r.ancestors]
    return dict(OV_ROOT_PICTURE.findall("".join(roots)))


def test_the_overseer_wait_asks_for_every_picture_of_the_case_the_sheet_names() -> None:
    """#81's second recheck (N1): the wait decoded the keys' pictures and the collar, 19 of the case's 116, and trusted the rest
    to come first. PARTS in overseer.js names every other picture the sheet names on :root, in the sheet's order, so the wait's
    three lists, PARTS, the keys' (KEYS) and the collar, are the sheet's block, every name in one of them once: a part added to
    parts.json without its name here, or a name the sheet does not set, fails. The curtain shows the case only with them in."""
    script = read("themes/overseer.js")
    listed = re.search(r"var PARTS = (\[[^\]]*\]);", script)
    assert listed, "overseer.js lists none of the rest of the case's pictures for its wait"
    parts = [f"--os-{part}" for part in json.loads(listed.group(1))]
    every, keys = list(overseer_root_pictures()), overseer_root_key_pictures()
    assert len(every) == 116 and len(keys) == 18 and len(set(parts)) == len(parts) == 97, (len(every), len(keys), len(parts))
    assert parts == [name for name in every if name not in keys and name != "--os-access"], parts
    assert 'var PART_PICTURES = PARTS.map(function (part) { return "--os-" + part; });' in script
    assert "var partsIn = pictures(PART_PICTURES);" in script and "if (faced && parted && caseIn()) {" in script


@ui_only
def test_the_curtain_and_the_opening_wait_for_the_rest_of_the_cases_pictures(engine: dict[str, Any]) -> None:
    """#81's second recheck (N1): the wait decoded the keys' pictures and the collar, 19 of the case's 116, and trusted the rest
    (the plate, the case's edges, corners and screws, the screens' collars, the knob, the lamp, the wear) to come first, as the
    sheet asks for them as soon as it applies, before the keys': held back 300 ms, the opening went up over a bare window and
    the whole case filled in under it. Now every picture the sheet names on :root is asked for at the first look with the sheet
    in, all at once and once only, and decoded in the same wait. Here the keys, the fonts, the keys' pictures and the collar are
    in at 30 ms: at 446, the rest still on its way, nothing shows (no ov-case-in, the curtain up, no overlay); they come then
    and the overlay goes up at the next look: past half the wait's 600 ms, so a wait that stops waiting for them after 300 ms
    fails (#81's second recheck, F1). With them in and the collar late, the curtain shows the case as soon as they are, and
    the overlay goes up with the collar. A part that does not decode holds nothing."""
    w = engine["overseerBoot"]["partWait"]
    held = w["held"]
    assert not held["up"] and not held["caseIn"] and held["curtain"] == "overseer" and held["active"] is True, held
    every = overseer_root_pictures()
    assert len(every) == 116 and sorted(w["asked"]) == sorted(every.values()) and w["asks"] == 116, w["asked"]
    assert w["upAt"] is not None and 446 < w["upAt"] <= 520, w["upAt"]
    assert w["up"]["up"] and w["up"]["curtain"] is None and not w["up"]["run"]
    assert w["console"]["caseIn"] and not w["console"]["up"] and w["console"]["curtain"] == "overseer", w["console"]
    assert w["collarUpAt"] is not None and 160 < w["collarUpAt"] <= 240, w["collarUpAt"]
    assert w["failedUpAt"] is not None and w["failedUpAt"] <= 80, w["failedUpAt"]


OV_GRAIN = "/static/themes/overseer/noise-grain.png"


def test_the_screens_grain_is_named_on_root_and_the_opening_waits_for_it_by_that_name() -> None:
    """#81 (the lead's call after the second recheck): the screens' grain (noise-grain.png, the tile every screen's glass is
    drawn with) was a 117th picture that neither the opening's wait nor the opening probe's rule held. Its two rules named the
    file itself and nothing named it on :root, so the wait, which reads the pictures' names there, could not ask for it: asked
    for about 100 ms before the overlay, it was in 3 to 5 ms after the page asked, by luck. overseer.css names it on :root
    (--ov-grain) as the case's pictures are named, both rules draw it by that name and no rule names the file; overseer.js
    decodes it before the overlay goes up (grainIn, with the collar), not before the curtain's case, which keeps every screen
    dark (test_the_opening_waits_for_the_screens_grain)."""
    css = strip_css_comments(read("themes/overseer.css"))
    roots = "".join(r.body for r in css_rules(read("themes/overseer.css")) if r.header == ":root" and not r.ancestors)
    assert re.findall(r'--ov-grain: url\("([^"]+)"\);', roots) == [OV_GRAIN], "overseer.css names no grain on :root"
    assert css.count("var(--ov-grain) 0 0 / 256px 256px padding-box") == 2 and css.count("noise-grain.png") == 1
    script = read("themes/overseer.js")
    assert 'var grainIn = pictures(["--ov-grain"]);' in script and "ready = collared && grained;" in script


@ui_only
def test_the_opening_waits_for_the_screens_grain(engine: dict[str, Any]) -> None:
    """#81 (the lead's call after the second recheck): the screens' grain is asked for at the first look with the sheet in,
    with the case's 116 pictures (117 in all), and decoded before the overlay goes up. Here every other picture of the case,
    the keys and the fonts are in at 30 ms and the grain comes at 450: at 446 ms the curtain shows the case (the grain is drawn
    only on glass, which the curtain keeps dark) and no overlay is up; the grain comes and the overlay goes up at the next look.
    A grain that does not decode holds nothing."""
    w = engine["overseerBoot"]["grainWait"]
    assert OV_GRAIN in w["asked"] and w["asks"] == 117, w["asked"]
    held = w["held"]
    assert held["caseIn"] and not held["up"] and held["curtain"] == "overseer" and held["active"] is True, held
    assert w["upAt"] is not None and 450 < w["upAt"] <= 520, w["upAt"]
    assert w["up"]["up"] and w["up"]["curtain"] is None and not w["up"]["run"]
    assert w["failedUpAt"] is not None and w["failedUpAt"] <= 80, w["failedUpAt"]


def overseer_plate_pictures() -> tuple[list[str], list[str]]:
    """The bare plate's pictures: what #screen's ::before and ::after draw (overseer.css's two rules), each URL once, in order:
    (those the rules name themselves, those they draw through --os-losses)."""
    css = read("themes/overseer.css")
    rules = {r.header: r.body for r in css_rules(css) if not r.ancestors}
    roots = "".join(r.body for r in css_rules(css) if r.header == ":root" and not r.ancestors)
    every = overseer_root_pictures()
    own = [every[n] for pseudo in ("::before", "::after") for n in re.findall(r"var\((--os-[\w-]+)\)", rules[f":is(.os-case, .nm-screen){pseudo}"])
           if n in every]
    losses = [every[n] for n in re.findall(r"var\((--os-[\w-]+)\)", re.search(r"--os-losses:([^;]*);", roots).group(1)) if n in every]
    return list(dict.fromkeys(own)), list(dict.fromkeys(losses))


@ui_only
def test_the_bare_plate_comes_in_whole_once_its_pictures_are_in(engine: dict[str, Any]) -> None:
    """#81 (the second recheck's F2; Chris's answer 2 of 2026-12-24: the bare plate, then the console, so that nothing appears
    piece by piece). The shared curtain hides only .nm-content, so #screen's own drawing, the bare plate (45 of the case's 97
    parts: 19 its two rules name, 26 they draw through --os-losses), was drawn under it as its pictures came: with slow files it
    filled in over 7 to 12 frames. Under the curtain of a look that holds its plate (motion.js's PLATED: Overseer) motion.js
    asks for every picture #screen's ::before and ::after draw, once each, at the first frame, and marks #screen fx-plate-in
    once they are all in; the motion sheet keeps the window dark until then
    (test_the_window_stays_dark_under_the_curtain_until_the_plate_is_in). Here they come at 196 ms: until then no mark, then
    the mark at once, the bare plate whole, while the rest of the case is out (no ov-case-in, no console yet); the rest comes at
    296 and the overlay goes up at the next look. A picture of the plate that fails holds nothing; a page with no Image holds
    none; nothing is asked for while another sheet stands in the look's own's place (its theme link names another), and all of
    it at the next frame once the look's own is in; a curtain that goes first (reduce motion) leaves no mark and nothing more is
    asked for; another look's curtain (Gates') holds no plate."""
    own, losses = overseer_plate_pictures()
    assert (len(own), len(losses)) == (19, 26) and not set(own) & set(losses)
    p = engine["overseerBoot"]["plateWait"]
    assert p["before"]["curtain"] == "overseer" and not p["before"]["plateIn"]
    assert sorted(p["asked"]) == sorted(own + losses), p["asked"]
    held, at, shown = p["held"], p["at"], p["plate"]
    assert not held["plateIn"] and not held["caseIn"] and held["curtain"] == "overseer" and not held["up"], held
    assert at["plateIn"] and not at["caseIn"] and at["curtain"] == "overseer", at
    assert shown["plateIn"] and not shown["caseIn"] and shown["curtain"] == "overseer" and not shown["up"], shown
    assert p["upAt"] is not None and 296 < p["upAt"] <= 370 and p["up"]["up"] and p["up"]["curtain"] is None, p["upAt"]
    assert p["failed"]["plateIn"] and p["noImage"]["plateIn"]
    assert p["otherSheet"] == {"asked": 0, "plateIn": False} and p["ownSheet"]["asked"] == 45, (p["otherSheet"], p["ownSheet"])
    released = p["released"]
    assert not released["plateIn"] and released["curtain"] is None and released["askedAfter"] == 0, released
    assert p["gates"] == {"curtain": "gates", "asked": 0, "plateIn": False}


def test_the_window_stays_dark_under_the_curtain_until_the_plate_is_in() -> None:
    """#81 (the second recheck's F2), asked of the page's sheets: under Overseer's curtain the window's own drawing (#screen's
    ::before and ::after, the bare plate) and everything in the window (the page, the scan and tip layers, the boot's place) wait
    undrawn, the window the case's hollow (inside, the first open's dark frame), until #screen carries fx-plate-in (motion.js:
    the plate's pictures are in) or ov-case-in (overseer.js: the whole case is, the plate among it). Then the plate is drawn,
    whole, the page still under the shared curtain until the console shows it. With Nostromo's sheet in overseer.css's place
    (#82's rescue: motion.css and the motion sheets alone here) the window is the variant's background. With no curtain nothing
    waits, nor under another look's curtain."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    inside = OVERSEER_THEME.extras["chrome"]["inside"]
    full = css_cascade.Sheet(overseer_page_css(), tokens, 1184, 741)
    lost = css_cascade.Sheet(read("motion.css") + "\n" + read("themes/overseer.motion.css"), tokens, 1184, 741)
    node = css_cascade.node
    for plate_in, case_in, holds in ((False, False, True), (True, False, False), (False, True, False), (True, True, False)):
        path = ov_dashboard(fx_boot=True, case_in=case_in, plate_in=plate_in)
        screen, content = path[:3], path
        for pseudo in ("::before", "::after"):
            assert full.value(screen, "visibility", pseudo) == ("hidden" if holds else None), (plate_in, case_in, pseudo)
        for child in ("div.nm-scan", "div.nm-vig", "div.nm-tip", "div#boot.nm-boot"):
            assert full.value(screen + [node(child)], "visibility") == ("hidden" if holds else None), (plate_in, case_in, child)
        want = "hidden" if holds or not case_in else "visible"        # the shared curtain until the console
        assert full.value(content, "visibility") == want, (plate_in, case_in, full.value(content, "visibility"))
        assert full.value(screen, "background") == inside, (plate_in, case_in)
        assert lost.value(screen, "background") == (tokens["--bg"] if holds else None), (plate_in, case_in)
    for pseudo in ("::before", "::after"):
        assert full.value(ov_dashboard()[:3], "visibility", pseudo) is None
        gates = [css_cascade.Node("html", attrs={"data-theme": "gates", "data-fx-boot": "gates"}), node("body"), node("div#screen.nm-screen")]
        assert full.value(gates, "visibility", pseudo) is None
    rules = [r for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and ":not(.fx-plate-in)" in r.header]
    assert rules and all(':not(.fx-plate-in):not(.ov-case-in)' in r.header and 'html[data-theme="overseer"][data-fx-boot="overseer"]' in r.header
                         for r in rules), [r.header for r in rules]


@ui_only
def test_a_switch_into_overseer_shows_the_dark_console_while_its_wait_holds(engine: dict[str, Any]) -> None:
    """#81 (Chris's answer 3 of 2026-12-24): a switch into Overseer from another look waits for its case as a first open does,
    and while it waited the window showed the look's sheet with no case and no print, then the page in the case, before the
    opening covered it. Now the switch raises Overseer's curtain in the task it is made in (motion.js, before the look's script
    or sheet has come), so the window holds as a first open's does: dark while another look's sheet is still in and until the
    bare plate's pictures are in (none is asked for before Overseer's sheet is in, then all 45 at the next frame), then the bare
    plate whole, then the dark console once the case is in (ov-case-in: the case in place, every screen dark, the LINK lamp out,
    nothing under the pointer, test_the_overseer_curtain_is_the_dark_console_and_a_failed_sheet_keeps_the_shared_one), and the
    console goes in the step the overlay goes up. The page hears mon:boot-done once, at the hand-over. Here the sheet comes
    40 ms after the switch and the script at 60, the plate's pictures at 96, the rest of the case at 296 and the collar then:
    the overlay goes up at the next look."""
    s = engine["overseerBoot"]["switchIn"]
    flip, old, dark, plate, console, up = s["flip"], s["oldSheet"], s["dark"], s["plate"], s["console"], s["up"]
    assert flip["curtain"] == "overseer" and not flip["plateIn"] and not flip["caseIn"] and not flip["up"] and flip["heard"] == [], flip
    assert old["curtain"] == "overseer" and not old["plateIn"] and old["asked"] == 0, old
    own, losses = overseer_plate_pictures()
    assert sorted(s["plateAsked"]) == sorted(own + losses), s["plateAsked"]
    assert dark["curtain"] == "overseer" and not dark["plateIn"] and not dark["caseIn"] and dark["active"] is True, dark
    assert plate["curtain"] == "overseer" and plate["plateIn"] and not plate["caseIn"] and not plate["up"], plate
    assert console["curtain"] == "overseer" and console["caseIn"] and not console["up"] and console["heard"] == [], console
    assert s["upAt"] is not None and 296 < s["upAt"] <= 370, s["upAt"]
    assert up["up"] and up["curtain"] is None and not up["caseIn"] and up["waiting"] and up["heard"] == [], up
    assert s["beforeHandover"]["heard"] == [] and s["beforeHandover"]["up"]
    handover = s["handover"]
    assert handover["flag"] == "1" and handover["active"] is False and len(handover["heard"]) == 1, handover
    assert handover["heard"][0][1] >= s["upAt"] + 2150 and not s["end"]["up"] and s["end"]["heard"] == handover["heard"]


@ui_only
def test_a_switchs_console_goes_at_once_on_every_other_way_out(engine: dict[str, Any]) -> None:
    """#81 (Chris's answer 3): with the switch's console up (the case in, the collar not), a theme change, reduce motion or the
    sheet failing (#82's rescue points the link at Nostromo's sheet; seen at the next look) takes the curtain and ov-case-in
    away at once, no overlay ever goes up and the page hears mon:boot-done once, then; the flag is set for reduce motion and the
    failed sheet, as on a first open, and not for a theme change (nothing was seen). At the wait's cap (the collar never comes)
    the overlay goes up on what is there and the console goes in that step; mon:boot-done comes once, at its hand-over. A resize
    does not end the wait, as on a first open (nothing is measured until the overlay is built, and the console is the sheets'
    alone, so it follows the window): the console stays, the overlay goes up with the collar, the console gone in that step,
    and a resize then takes the opening away at once, the flag set and mon:boot-done heard once. A switch away before the look's
    script has come takes the curtain the switch raised away at once, with mon:boot-done once."""
    o = engine["overseerBoot"]["switchOut"]
    for how in o:
        before = o[how]["before"]
        assert before["curtain"] == "overseer" and before["caseIn"] and not before["up"] and before["heard"] == [], (how, before)
    for how, flag in (("theme", None), ("reduced", "1"), ("failed", "1")):
        at, end = o[how]["at"], o[how]["end"]
        assert at["curtain"] is None and not at["caseIn"] and not at["up"] and at["flag"] == flag and at["active"] is False, (how, at)
        assert len(at["heard"]) == 1 and (at["heard"][0][1] == at["t"] if how != "failed" else 296 < at["heard"][0][1] <= at["t"]), (how, at)
        assert not end["up"] and end["heard"] == at["heard"] and end["flag"] == flag, (how, end)
    capped = o["capped"]
    assert capped["at"]["curtain"] == "overseer" and capped["at"]["caseIn"] and capped["at"]["heard"] == []
    assert capped["upAt"] is not None and 600 <= capped["upAt"] <= 1000, capped["upAt"]
    assert capped["up"]["up"] and capped["up"]["curtain"] is None and not capped["up"]["caseIn"] and capped["up"]["heard"] == []
    assert len(capped["end"]["heard"]) == 1 and capped["end"]["heard"][0][1] >= capped["upAt"] + 2150 and capped["end"]["flag"] == "1"
    resize = o["resize"]
    assert resize["at"]["curtain"] == "overseer" and resize["at"]["caseIn"] and not resize["at"]["up"] and resize["at"]["heard"] == []
    assert resize["shown"]["up"] and resize["shown"]["curtain"] is None and not resize["shown"]["caseIn"] and resize["shown"]["heard"] == []
    cut = resize["cut"]
    assert not cut["up"] and cut["flag"] == "1" and cut["heard"] == [["mon:boot-done", cut["t"]]] and resize["end"]["heard"] == cut["heard"]
    away = engine["overseerBoot"]["switchAway"]
    assert away["at"]["curtain"] is None and away["at"]["heard"] == [["mon:boot-done", 30]] and away["later"]["heard"] == away["at"]["heard"]
    assert not away["later"]["up"] and away["later"]["curtain"] is None


@ui_only
def test_a_switchs_curtain_waits_for_the_looks_script_when_reduce_motion_or_a_failed_sheet_comes_first(engine: dict[str, Any]) -> None:
    """#81 (the review of Chris's answer 3): reduce motion switched on, or overseer.css failing (#82's rescue points the link at
    Nostromo's sheet), after a switch into Overseer and before overseer.js has come: the curtain the switch raised stays until
    the script comes, as a first open's does, and goes in the step it comes, whose first check sets the flag (no opening plays);
    the page hears mon:boot-done once, then. So "at once" holds from the script's coming: before it, nothing would say the
    opening is over (the script's own check would announce it a second time when it came), and the look's sheet may not be in.
    A script that never comes leaves the curtain to its failsafe, 3.5 s after the switch, as on a first open."""
    e = engine["overseerBoot"]["switchEarly"]
    for how in ("reduced", "failed"):
        at, before, came, end = e[how]["at"], e[how]["before"], e[how]["came"], e[how]["end"]
        assert at["curtain"] == "overseer" and at["heard"] == [] and at["flag"] is None, (how, at)
        assert before["curtain"] == "overseer" and before["heard"] == [] and not before["up"], (how, before)
        assert came["curtain"] is None and came["flag"] == "1" and came["heard"] == [["mon:boot-done", 300]] and not came["up"], (how, came)
        assert end["curtain"] is None and not end["up"] and end["heard"] == came["heard"] and end["flag"] == "1", (how, end)
    lost = e["noScript"]
    assert lost["before"]["curtain"] == "overseer" and lost["before"]["heard"] == [], lost["before"]
    after = lost["after"]
    assert after["curtain"] is None and len(after["heard"]) == 1 and 3500 <= after["heard"][0][1] <= 3510 and after["flag"] is None, after


@ui_only
def test_a_switch_back_before_the_opening_shows_the_dark_console_once_the_script_has_come(engine: dict[str, Any]) -> None:
    """#81 (the review of Chris's answer 3): a switch into Overseer, away again before overseer.js had come, then back once it had.
    The script came while Nostromo was shown, so app.js never started it; on the switch back app.js starts it in the switch's own
    task, before motion.js hears of the switch, and its wait for the case is on by then. motion.js took a loaded script for one
    that had decided, so it raised no curtain: the window showed the look's sheet with no case, then the page in its case, before
    the opening covered it. Now it asks the script (pending(): its one check not made, or its wait on), so the curtain is up from
    the switch back and the window holds as on a first open: dark while Nostromo's sheet is still in (nothing asked for), dark
    until the plate's pictures are in, the bare plate whole, the dark console once the case is in, and the curtain goes in the step
    the overlay goes up; no step from the switch back to the overlay shows the look with neither. The page hears mon:boot-done at
    the switch away (no opening was up then) and once more at the hand-over. A script loaded and never started when motion.js
    hears of a switch (an order app.js does not make) has its check still to make: the curtain goes up, and it takes it over."""
    b = engine["overseerBoot"]["switchBack"]
    gone = [["mon:boot-done", 20]]
    assert b["away"]["curtain"] is None and b["away"]["heard"] == gone, b["away"]
    back = b["back"]
    assert back["curtain"] == "overseer" and not back["plateIn"] and not back["caseIn"] and not back["up"] and back["heard"] == gone, back
    assert b["bare"] == [], b["bare"]
    assert b["loaded"]["registered"] and b["loaded"]["pending"] and b["loaded"]["curtain"] is None and not b["loaded"]["active"], b["loaded"]
    started = b["started"]
    assert started["pending"] and started["active"] is True and started["curtain"] is None and not started["up"], started
    assert b["oldSheet"]["curtain"] == "overseer" and b["oldSheet"]["asked"] == 0 and not b["oldSheet"]["plateIn"], b["oldSheet"]
    assert b["dark"]["curtain"] == "overseer" and not b["dark"]["plateIn"] and not b["dark"]["caseIn"], b["dark"]
    assert b["plate"]["curtain"] == "overseer" and b["plate"]["plateIn"] and not b["plate"]["caseIn"], b["plate"]
    assert b["console"]["curtain"] == "overseer" and b["console"]["caseIn"] and not b["console"]["up"] and b["console"]["heard"] == gone
    assert b["upAt"] is not None and 620 < b["upAt"] <= 700, b["upAt"]
    up = b["up"]
    assert up["up"] and up["curtain"] is None and not up["caseIn"] and up["heard"] == gone and not b["pendingUp"], up
    end = b["end"]
    assert not end["up"] and end["flag"] == "1" and len(end["heard"]) == 2 and end["heard"][0] == gone[0], end
    assert end["heard"][1][1] >= b["upAt"] + 2150, end["heard"]
    assert b["unstarted"]["curtain"] == "overseer" and b["unstarted"]["pending"] and b["unstarted"]["heard"] == [], b["unstarted"]
    assert b["unstartedUpAt"] is not None and b["unstartedUp"]["curtain"] is None and b["unstartedUp"]["up"], b["unstartedUp"]


@ui_only
def test_a_switch_raises_no_curtain_where_no_opening_will_play(engine: dict[str, Any]) -> None:
    """#81 (Chris's answer 3): a switch into Overseer raises its curtain only when its opening is due and still to come: not when
    the opening was seen this session, nor under reduced motion, nor when overseer.js has made its one check of the page load and
    has no wait on (a switch in, its wait ended by a switch away, then back: app.js starts the script with the switch back, which
    plays nothing, so a curtain would stand to its 3.5 s failsafe; and the page hears nothing more); the same look written on
    <html> again (app.js, with each new state) is no switch; and a switch to another look raises no curtain (Gates': other looks
    are as they were)."""
    n = engine["overseerBoot"]["noCurtain"]
    decided = n["decided"]
    rest = {name: found for name, found in n.items() if name != "decided"}
    assert rest == {"seen": {"curtain": None, "heard": []}, "reduced": {"curtain": None, "heard": []},
                    "again": {"curtain": None}, "gates": {"curtain": None}}, rest
    heard = [["mon:boot-done", 100]]
    assert decided == {"curtain": None, "heard": heard, "pending": False, "later": {"up": False, "curtain": None, "heard": heard}}, decided


def test_a_switch_into_overseer_shows_no_page_before_its_sheet_is_in() -> None:
    """#81 (Chris's answer 3), asked of the sheets: between the switch and overseer.css coming in, another look's sheet is still
    in (Nostromo's here), with Overseer on <html> and its curtain up. The window's own drawing and everything in it wait undrawn
    and the window is the variant's background, so no frame shows the last look's page, or anything, in Overseer's colours; once
    overseer.css is in, the same rules hold the window as on a first open (the case's hollow until the plate is in), and the
    console is the first open's own rules: the curtain names no switch."""
    tokens = themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip"))
    old = css_cascade.Sheet(read("themes/nostromo.css") + "\n" + read("motion.css") + "\n" + read("themes/overseer.motion.css"),
                            tokens, 1184, 741)
    node = css_cascade.node
    path = ov_dashboard(fx_boot=True, case_in=False, plate_in=False)
    screen = path[:3]
    assert old.value(screen, "background") == tokens["--bg"], old.value(screen, "background")
    for pseudo in ("::before", "::after"):
        assert old.value(screen, "visibility", pseudo) == "hidden", pseudo
    for child in ("div.nm-content", "div.nm-scan", "div.nm-vig", "div#boot.nm-boot", "div.nm-tip"):
        assert old.value(screen + [node(child)], "visibility") == "hidden", child
    curtain = [r.header for r in CSS["themes/overseer.motion.css"] if r.is_style_rule and "data-fx-boot" in r.header]
    assert curtain and not any("switch" in h for h in curtain)


@ui_only
def test_an_opening_given_up_while_it_waits_on_a_first_open_takes_the_curtain_away_at_once(engine: dict[str, Any]) -> None:
    """#81's recheck (RC3): the wait once ran only on a switch, where there is no curtain; on a first open it waits under one,
    so giving it up must take the curtain away too (stopWait() always releases it; with only end() when it had waited, the
    curtain stayed up to motion.js's 3.5 s failsafe). A first open with the curtain up and the keys not in (and once with the
    keys in and the collar not, ov-case-in on): reduce motion switched on, or another theme taking the page, during the wait
    takes the curtain and ov-case-in away at once, no overlay ever goes up (the keys and the collar that come later change
    nothing), and the page hears mon:boot-done once, at that moment (#115's language prompt waits for it). Reduce motion sets
    the flag, as at the start; a theme change leaves it unset, as on a switch
    (test_a_theme_switched_to_overseer_keeps_the_entrance_for_the_hand_over_while_its_sheet_comes): nothing was seen."""
    for how, flag in (("reduced", "1"), ("theme", None), ("caseIn", "1")):
        found = engine["overseerBoot"]["abandoned"][how]
        before, at, later = found["before"], found["at"], found["later"]
        assert before["curtain"] == "overseer" and before["active"] is True and not before["up"], (how, before)
        assert before["heard"] == [] and before["caseIn"] is (how == "caseIn"), (how, before)
        assert at["curtain"] is None and not at["caseIn"] and not at["up"] and at["active"] is False, (how, at)
        assert at["flag"] == flag and at["heard"] == [["mon:boot-done", 120]], (how, at)
        assert later["curtain"] is None and not later["up"] and later["flag"] == flag and later["heard"] == at["heard"], (how, later)


@ui_only
def test_a_wait_that_begins_late_keeps_the_curtain_up_until_the_opening(engine: dict[str, Any]) -> None:
    """#81's recheck (RC4): motion.js lifts any curtain 3.5 s after the page opens (its failsafe, for a theme script that never
    comes), and FX.boot.hold() left it running: with the first state about 3 s late, Overseer's wait straddled it, the curtain
    lifted in the middle of the wait and the whole dashboard showed for 137 to 334 ms before the opening covered it. hold(ms)
    now moves the failsafe to ms and a second (HOLD_SLACK) past the hold, if that is later, never sooner. Here overseer.js
    starts at 3000 ms with the keys not in: at 3520 the curtain is still up and nothing shows; the keys come and the overlay
    goes up at the next look, taking the curtain away. A wait whose looks stop leaves the curtain to the failsafe at 4600 ms
    (3000 + 600 + 1000). A wait that starts at once leaves it at 3.5 s, as every other look's curtain is
    (test_the_curtain_lifts_by_itself_after_3_5_s_when_no_theme_script_takes_it)."""
    s = engine["overseerBoot"]["lateStart"]
    held = s["held"]
    assert held["curtain"] == "overseer" and not held["up"] and held["active"] is True, held
    assert s["upAt"] is not None and 3520 < s["upAt"] <= 3600 and s["up"]["up"] and s["up"]["curtain"] is None, s
    assert s["stuck"]["before"]["curtain"] == "overseer" and s["stuck"]["after"]["curtain"] is None, s["stuck"]
    assert s["quick"]["before"]["curtain"] == "overseer" and s["quick"]["after"]["curtain"] is None, s["quick"]
    assert "var HOLD_SLACK = 1000;" in read("motion.js") and "FX.boot.hold(WAIT_MS);" in read("themes/overseer.js")


@ui_only
def test_the_covers_follow_a_font_that_comes_in_while_the_opening_plays(engine: dict[str, Any]) -> None:
    """#81's review (B2): a font that comes in after the covers were placed (past the wait's 600 ms, or one the page asks for
    late) moves what is under them; here LINK and its lamp move 5 px to the right and a gauge 2.9 px. While the overlay is up it
    listens to the page's font set (loadingdone) and places its covers again from the page as it is then, each made anew (as
    many as before, all the overlay's own), the big screen and the panel with them; a move nobody tells it of leaves them where
    they were. It stops listening when it goes."""
    f = engine["overseerBoot"]["follow"]
    assert f["listening"] == 1 and f["unheard"] == f["before"]
    before, after = f["before"], f["after"]
    moved = {0: "367.35px", 3: "790.38px", 9: "770.38px"}                 # the first gauge, LINK and its lamp's lens, moved
    assert len(after) == len(before) == f["every"] == 10
    for i, (was, now) in enumerate(zip(before, after)):
        assert now == ([was[0], moved[i], *was[2:]] if i in moved else was), (i, was, now)
    assert f["gone"] == {"up": False, "listening": 0}


@ui_only
def test_overseers_numbers_fade_in_when_they_change_in_place_and_never_under_reduced_motion(engine: dict[str, Any]) -> None:
    """#129 (the guide's 7, "Numbers": a change in value fades the number over 150 ms). app.js fills a card in place, marks
    each figure whose text changed data-fresh and calls the look's arrive(card, info). Overseer's (overseer.js and motion.js on
    the small page) hands the card to the engine first, so a placeholder that got its figure lands as #81 made it, and then
    puts .fx-land, the mark the sheet fades in over 150 ms, on each fresh number of its list: a card's big figure, a stat
    tile's figure, a mix row's value and a key-value grid's value, at once and for LAND_MS (on at 176 ms, gone by 208), as an
    arrival wears it. A number that shows what it showed, a placeholder, a line of words, a stat tile's sub-line and History's
    comparison (not filled in place: the sheet fades it as it turns) do not fade. Under reduced motion (the setting, or the
    system's preference), in a hidden page and once another look has the page, nothing fades, the arrival included, and the
    card still goes to the engine. In a card app.js marks data-ingesting (Efficiency's pipeline card while the monitor reads
    its transcripts: a backfill changes its numbers at every poll; Chris, 2026-12-24) no number fades in place, and its arrival
    still lands. A page switch or a theme change (the entrance's cancel(main)) ends a fade that is still on."""
    found = engine["overseerInPlace"]
    fades = ["big", "stat", "mix", "kv", "arriving"]
    assert found["moving"] == {"notices": 1, "at": fades, "held": fades, "after": [], "jobs": 0}
    for name in ("setting", "preference", "hidden", "elsewhere"):
        assert found[name] == {"notices": 1, "at": [], "held": [], "after": [], "jobs": 0}, name
    assert found["ingesting"] == {"notices": 1, "at": ["arriving"], "held": ["arriving"], "after": [], "jobs": 0}
    assert found["cancelled"] == {"before": fades, "after": [], "jobs": 0}


@pytest.mark.parametrize("language", [*i18n.LANGUAGES, i18n.PSEUDO])
def test_every_languages_hack_list_fits_the_dumps_slots(language: str) -> None:
    """#81 (the guide's 7.1, proposed and built; option B's rows): each language's list for Overseer's opening, as its catalog
    gives it, takes HACK's word slots in order, the n-th word the n-th slot, and fits: eleven distinct words of one length, each
    of letters only and inside its row with a space either side (its slot's place is 1 or more, and its place plus its length
    at most 15), the code and three guesses among them, the last guess the code and the first two not (hack_list_breaks,
    overseer.js's listFits). The pseudo-locale's longer, bracketed list breaks them, so it plays English's
    (test_a_language_plays_its_own_hack_list_or_englishs_marked_as_english)."""
    hack = overseer_hack()
    catalog = i18n.load_catalog(language).own() if language == i18n.PSEUDO else json.loads(read(f"i18n/{language}.json"))
    breaks = hack_list_breaks(catalog[OVERSEER_KEYS["words"]].split(" "), catalog[OVERSEER_KEYS["answer"]],
                              catalog[OVERSEER_KEYS["guesses"]].split(" "), hack["slots"], hack["width"], hack["junk"])
    assert bool(breaks) is (language == i18n.PSEUDO), breaks
    if language == i18n.PSEUDO:
        assert any("not letters" in b or "eleven" in b for b in breaks), breaks


# ── Budgets and the stagger ───────────────────────────────────────────────────────

TIME_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def css_time_ms(text: str, env: dict[str, float]) -> float:
    """A time of a motion sheet, in ms: a number in ms, calc(), min() and max(), and var() as env gives it, else its fallback."""
    def var(found: re.Match[str]) -> str:
        name, _, fallback = found.group(1).partition(",")
        return str(env[name.strip()]) if name.strip() in env else fallback.strip()

    expr = text
    while "var(" in expr:
        expr = re.sub(r"var\(([^()]*)\)", var, expr)
    expr = re.sub(r"(\d+(?:\.\d+)?)ms\b", r"\1", expr)
    expr = re.sub(r"(\d+(?:\.\d+)?)s\b", lambda m: str(float(m.group(1)) * 1000), expr).replace("calc(", "(")

    def value(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in TIME_OPS:
            return TIME_OPS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("min", "max") and not node.keywords:
            return (min if node.func.id == "min" else max)(value(arg) for arg in node.args)
        raise AssertionError(f"not a time in ms: {text!r}")

    return value(ast.parse(expr, mode="eval").body)


def animation_words(one: str) -> list[str]:
    """One animation of a shorthand split at its spaces, a bracket's contents kept whole."""
    words, depth, start = [], 0, 0
    for i, ch in enumerate(one + " "):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == " " and depth == 0:
            words.append(one[start:i].strip())
            start = i + 1
    return [w for w in words if w]


def is_a_time(word: str) -> bool:
    return bool(re.fullmatch(r"[\d.]+m?s", word)) or word.startswith(("calc(", "min(", "max(", "var("))


def animation_ends(shorthand: str, env: dict[str, float]) -> list[float]:
    """When each animation of an animation shorthand ends, in ms: its delay (the second time) and its duration (the first)."""
    ends = []
    for one in split_selectors(shorthand):
        times = [w for w in animation_words(one) if is_a_time(w)]
        ends.append(sum(css_time_ms(t, env) for t in times[:2]))
    return ends


EASINGS = re.compile(r"linear|ease(?:-in|-out|-in-out)?|step-(?:start|end)|(?:steps|cubic-bezier|linear)\(.*\)")
FILL_MODES = {"none", "forwards", "backwards", "both"}


def animation_parts(shorthand: str | None) -> dict[str, str | None] | None:
    """A shorthand of one animation as its parts: the keyframes' name, the duration, the easing, the delay and the fill mode,
    each as written (None where it sets none); None for no animation."""
    if shorthand is None:
        return None
    (one,) = split_selectors(shorthand)
    words = animation_words(one)
    times = [w for w in words if is_a_time(w)]
    easing = [w for w in words if EASINGS.fullmatch(w)]
    fill = [w for w in words if w in FILL_MODES]
    name = [w for w in words if w not in times and w not in easing and w not in fill]
    return {"name": " ".join(name) or None, "duration": times[0] if times else None, "easing": easing[0] if easing else None,
            "delay": times[1] if len(times) > 1 else None, "fill": fill[0] if fill else None}


def test_the_entrances_end_inside_their_budgets() -> None:
    assert re.search(r"total: 1240", read("themes/nostromo.js"))            # Nostromo: 1.2 s and the cursor's last beat
    assert re.search(r"total: 940", read("themes/night_city.js"))
    assert re.search(r"total: 940", read("themes/gates.js"))
    assert re.search(r"total: 1000", read("themes/starbase.js"))           # Starbase: Republic's 1.0 s; the other three end by 0.94 s
    stagger = int(re.search(r"var STAGGER_MAX = (\d+);", read("motion.js")).group(1))
    assert stagger == 8
    # Overseer (#81), measured from its sheet, not restated: every animation that hangs on the entrance (fx-run) ends by the
    # director's total, the head's, the cards' and the bars' by 300 ms (the guide's 7: they fade in together and fill once over
    # 300 ms; a heat map's wipe takes 4 ms a column and 400 at most); an arrival (fx-land) ends while its class is on, a
    # figure's 150 ms fade (the guide's 7, "Numbers") inside overseer.js's LAND_MS, a bar's fill inside the director's landMs.
    # A bar's lit cells start at --gk-d and take --gk-l, which the engine keeps to barMs together. What plays (a fade, a wipe and
    # a growth from the left) is the next test's.
    code = read("themes/overseer.js")
    director = re.search(r"FX\.director\(\{(.*?)\n  \}\)", code, re.S).group(1)
    cfg = {k: int(v) for k, v in re.findall(r"\b(c0|step|total|landMs|barMs): (\d+)", director)}
    assert cfg == {"c0": 0, "step": 0, "total": 400, "landMs": 400, "barMs": 300}
    land_ms = int(re.search(r"var LAND_MS = (\d+);", code).group(1))
    measured = {"run": 0, "land": 0, "figure": 0}
    for rule in CSS["themes/overseer.motion.css"]:
        found = re.search(r"(?<![-\w])animation\s*:\s*([^;]+)", rule.body) if rule.is_style_rule else None
        if not found or not re.search(r"\.fx-(?:run|land)\b", rule.header):
            continue
        env = {"--fx-i": stagger, "--fx-cn": 10 ** 6}
        end = max(max(animation_ends(found.group(1), {**env, "--gk-d": d, "--gk-l": cfg["barMs"] - d})) for d in (0, cfg["barMs"]))
        if ".fx-run" in rule.header:
            measured["run"] += 1
            assert end <= cfg["total"], (rule.header, end)
            assert end <= 300 or ".mon-calendar" in rule.header, (rule.header, end)
        if ".fx-land" in rule.header and ".nm-big" in rule.header:
            measured["figure"] += 1
            assert end == 150 and end <= land_ms, (rule.header, end, land_ms)
        elif ".fx-land" in rule.header:
            measured["land"] += 1
            assert end <= cfg["landMs"], (rule.header, end)
    assert measured == {"run": 4, "land": 3, "figure": 1}, measured


def test_overseers_entrance_fades_the_head_and_the_cards_in_together_and_fills_the_bars_from_the_left() -> None:
    """#81 (the guide's 7: "the bars fill once from the left, over 300 ms, and the cards fade in together over 300 ms"), asked of
    the page's sheets on the page's own markup: under main.fx-run the page head, a toolbar and every card fade in (ovx-in, from
    opacity 0) over 300 ms, ease-out, with no delay, so all together (the director's c0 and step are 0); a bar's lit cells
    (.nm-cells and .nm-ratio, .on and .part) are wiped on from the left (ovx-wipe), linear, each cell at its share of the fill
    (--gk-d and --gk-l, which the engine lays on its decelerate curve), and its unlit ones are left alone; a stacked bar's
    segments grow from their left edge (ovx-grow, from scaleX(0); transform-origin 0 50% on their own box) over 300 ms,
    ease-out. An arrival (.fx-land, on a page not entering) plays the same fills and fades a figure in over 150 ms; with no run
    class nothing of the entrance plays. A heat map's one wipe has a test of its own (every theme's). #81's review: the budget
    test's rewrite measured when each animation ends and no longer said what plays, so cards that did not fade in, a stacked
    bar that faded in instead of growing and a bar wiped on an eased curve all passed."""
    sheet = css_cascade.Sheet(overseer_page_css(), themes.css_variables(OVERSEER_THEME, OVERSEER_THEME.variant("pip")), 1184, 741)
    node = css_cascade.node

    def page(main: str) -> dict[str, list[css_cascade.Node]]:
        top = [css_cascade.Node("html", attrs={"data-theme": "overseer", "data-variant": "pip"}), node("body"),
               node("div#screen.nm-screen"), node("div.nm-content"), node("div.nm-app"), node(main)]
        card = top + [node("div.nm-grid"), node("section.nm-card")]
        inner = card + [node("div.nm-card-in")]
        chart = inner + [node("div.nm-chart-host")]
        return {"head": top + [node("div.nm-head")], "toolbar": top + [node("div.nm-grid"), node("div.nm-toolbar.wide")], "card": card,
                "lit cell": inner + [node("div.nm-cells"), node("i.on")], "part cell": inner + [node("div.nm-cells"), node("i.part")],
                "ratio's cell": inner + [node("div.nm-ratio"), node("i.on")], "unlit cell": inner + [node("div.nm-cells"), node("i")],
                "segment": chart + [node("svg.mon-chart.mon-stack"), node("rect.mon-seg.mon-s-main")],
                "arriving cell": inner + [node("div.nm-cells.fx-land"), node("i.on")],
                "arriving segment": chart + [node("svg.mon-chart.mon-stack.fx-land"), node("rect.mon-seg.mon-s-main")],
                "arriving figure": inner + [node("div.nm-big.fx-land")]}

    def plays(path: list[css_cascade.Node]) -> dict[str, str | None] | None:
        return animation_parts(sheet.declared(path, len(path) - 1).get("animation"))

    fade = {"name": "ovx-in", "duration": "300ms", "easing": "ease-out", "delay": None, "fill": "backwards"}
    grow = {"name": "ovx-grow", "duration": "300ms", "easing": "ease-out", "delay": "var(--fx-c0, 0ms)", "fill": "backwards"}
    entering, still = page("main#main.nm-main.fx-run"), page("main#main.nm-main")
    for name in ("head", "toolbar", "card"):
        assert plays(entering[name]) == fade, (name, plays(entering[name]))
    for found in (entering["lit cell"], entering["part cell"], entering["ratio's cell"], still["arriving cell"]):
        wipe = plays(found)
        assert wipe and (wipe["name"], wipe["easing"], wipe["fill"]) == ("ovx-wipe", "linear", "backwards"), wipe
        assert "var(--gk-l, " in wipe["duration"] and "var(--gk-d, " in wipe["delay"], wipe
    assert plays(entering["unlit cell"]) is None
    for found in (entering["segment"], still["arriving segment"]):
        assert plays(found) == grow, plays(found)
        own = sheet.declared(found, len(found) - 1)
        assert (own.get("transform-origin"), own.get("transform-box")) == ("0 50%", "fill-box"), own
    assert plays(still["arriving figure"]) == dict(fade, duration="150ms")
    for name in ("head", "toolbar", "card", "lit cell", "part cell", "ratio's cell", "segment"):
        assert plays(still[name]) is None, name
    keyframes = {r.header.split()[-1]: " ".join(r.body.split()) for r in CSS["themes/overseer.motion.css"]
                 if r.header.startswith("@keyframes ovx-")}
    assert keyframes["ovx-in"] == "from { opacity: 0; }" and keyframes["ovx-grow"] == "from { transform: scaleX(0); }"
    assert keyframes["ovx-wipe"] == "from { clip-path: inset(0 100% 0 0); } to { clip-path: inset(0 0 0 0); }"


def test_the_loading_states_are_styled_by_every_theme_for_every_kind_of_slot() -> None:
    for theme_id in THEME_IDS:
        css = strip_css_comments(read(f"themes/{theme_id}.motion.css"))
        for kind in ("num", "bar", "chart"):
            assert f'[data-fx-pend="{kind}"]' in css, (theme_id, kind)


HEAT_WIPE = {"nostromo": "nmx-draw", "night_city": "ncx-reveal", "gates": "gx-reveal", "starbase": "sbx-wipe", "overseer": "ovx-wipe"}


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_a_heat_map_comes_in_as_one_wipe_four_ms_a_column_at_most_400_ms(theme_id: str) -> None:
    """One animation for the whole map, not one for each cell: a year of days is about 540 cells, and a timeline and a style
    write apiece left History at 46 to 59 of 90 frames in its first 1.5 s at a 4x CPU slowdown (one wipe keeps 77 or more).
    The wipe goes left to right in a step a column (Gates: on its decelerate curve, fading up), 4 ms a column and 400 ms at most."""
    rules = CSS[f"themes/{theme_id}.motion.css"]
    cells = [r for r in rules if r.is_style_rule and ".mon-cell" in r.header and re.search(r"(?<![-\w])animation(-name)?\s*:", r.body)]
    assert not cells, [r.header for r in cells]                              # no cell has a timeline of its own
    wipes = [r for r in rules if r.is_style_rule and ".mon-calendar" in r.header and ".mon-matrix" in r.header]
    assert len(wipes) == 1, theme_id
    assert wipes[0].header.endswith(":is(.mon-calendar, .mon-matrix)")      # the svg itself, and what is in it comes with it
    body, name = wipes[0].body, HEAT_WIPE[theme_id]
    assert f"animation: {name} " in body and "min(var(--fx-cn, 1) * 4ms, 400ms)" in body
    if theme_id != "gates":
        assert "steps(var(--fx-cn, 1), end)" in body                         # a step a column, the way the theme draws everything
    else:
        assert "var(--gx-out)" in body and "+ 220ms" in body                 # the decelerate curve, and 220 ms to settle after the wipe
    keyframes = [r for r in rules if r.header == f"@keyframes {name}"]
    assert len(keyframes) == 1 and "clip-path: inset(0 100% 0 0)" in keyframes[0].body and "clip-path: inset(0 0 0 0)" in keyframes[0].body
    assert ("opacity" in keyframes[0].body) is (theme_id == "gates")


def test_the_heat_maps_say_how_many_columns_they_have_and_the_engine_passes_it_on() -> None:
    """charts.js puts data-cols on each heat map's svg; motion.js turns it into --fx-cn on that svg (once a map, not once a cell).
    Nothing writes or reads the old per-cell --fx-cc any more."""
    charts = read("charts.js")
    assert 'data-cols="' in charts
    assert charts.count('{ role: "group", nav: "grid", cols: cols }') == 2            # the calendar and the matrix
    assert '.setProperty("--fx-cn"' in read("motion.js")
    for name in ["charts.js", "app.js", *MOTION_CSS, *SCRIPTS]:
        assert "--fx-cc" not in read(name), name


def test_the_pending_marks_the_engine_reads_are_the_apps() -> None:
    """motion.js reads the marks app.js writes (data-pending, or .is-pending) and writes data-fx-pend for the sheets."""
    code = read("motion.js")
    assert 'var PENDING = "[data-pending], .is-pending";' in code
    assert "data-fx-pend" in code


def test_the_update_block_adds_no_animation_or_transition() -> None:
    """#58: the update's block on Settings moves only as each theme's existing pending bar and bar arrival do. A motion sheet
    names it only to hold that pending bar still while the download stalls (Gates' sweep and Night City's scan would say
    data is coming while the line says none is); no rule of a theme sheet that names it sets an animation or a transition,
    and the page's code for it starts no animation of its own (it writes data-pending, which motion.js reads; never a motion
    mark)."""
    hold = re.compile(r'html\[data-theme="\w+"\] \.nm-uprog\.is-warn \.nm-cells\[data-fx-pend="bar"\]::after')
    held = set()
    for name in MOTION_CSS:
        for rule in css_rules(read(name)):
            if "nm-uprog" in rule.header:
                assert hold.fullmatch(rule.header), (name, rule.header)
                assert " ".join(rule.body.split()) == "animation: none; display: none;", (name, rule.header)
                held.add(name)
    assert held == {"themes/gates.motion.css", "themes/night_city.motion.css"}    # Nostromo's pending bar is a still pattern
    for theme_id in added_themes.with_file(".css"):
        named = [rule for rule in css_rules(read(f"themes/{theme_id}.css")) if "nm-uprog" in rule.header]
        assert named, theme_id
        for rule in named:
            assert not re.search(r"\b(?:animation|transition)(?:-[a-z]+)?\s*:", rule.body), (theme_id, rule.header)
    app = read("app.js")
    section = app[app.index("// ── The update's progress (#58)"):]
    section = section[:section.index("// ── ", 10)]
    assert "data-pending" in section
    assert not re.search(r"requestAnimationFrame|setInterval|\.animate\(|animation|transition|data-fx", section)


# ── Overseer's needles (#127) ─────────────────────────────────────────────────────
# What the page's sheets give a header gauge's needle, asked of a cascade (tests/css_cascade.py) as a browser works it out.
# app.js's own small sheet (BASE_CSS, inserted first) names no gauge, and the words' sheet is left out.

def theme_page_css(theme_id: str) -> str:
    """Every stylesheet index.html links, in its order, #theme-css pointed at the theme's own sheet (as applyTheme points it)."""
    links = re.findall(r'<link (?:id="([\w-]+)" )?rel="stylesheet" href="/static/([^"]+)">', read("index.html"))
    assert [name for _, name in links[:2]] == ["themes/nostromo.css", "motion.css"] and links[0][0] == "theme-css"
    names = [f"themes/{theme_id}.css" if link_id == "theme-css" else name for link_id, name in links if link_id != "words-css"]
    assert f"themes/{theme_id}.motion.css" in names
    return "".join(read(name) for name in names)


def ov_needle(setting: bool = False, system: bool = False, rising: bool = False) -> dict[str, Any]:
    """The needle of a header gauge (div.nm-gap > span > b.nm-gauge > svg > line.ov-g-needle), with motion or under the reduce
    motion setting (html[data-reduce-motion="1"]) or the system's preference, its gauge marked fx-rise or not: the values the
    cascade gives (transition, animation, transform-origin) and every declaration that wins on it, as written."""
    sheet = css_cascade.Sheet(theme_page_css("overseer"), {}, 1200, 760,
                              features={"prefers-reduced-motion": "reduce" if system else "no-preference"})
    html = css_cascade.node("html", data_theme="overseer", data_variant="pip", **({"data_reduce_motion": "1"} if setting else {}))
    path = [html] + [css_cascade.node(spec) for spec in ("body", "div#screen.nm-screen", "div.nm-content", "header.nm-bar",
                                                         "div.nm-gap", "span", "b.nm-gauge.fx-rise" if rising else "b.nm-gauge",
                                                         "svg", "line.ov-g-needle")]
    out = {prop: sheet.value(path, prop) for prop in ("transition", "animation", "transform-origin")}
    out["declared"] = sheet.declared(path, len(path) - 1)
    return out


def ov_longhands(needle: dict[str, Any]) -> list[str]:
    """What wins on a needle and may not: a longhand of transition or animation beside the shorthands (the cascade here does
    not split them, and a browser would let one win) and a transform-box (an svg element's own, the view box, puts the origin
    on the hub; fill-box would turn the needle about its own box)."""
    return [prop for prop in needle["declared"] if prop == "transform-box" or prop.startswith(("transition-", "animation-"))]


def test_overseers_needle_turns_to_a_new_reading_over_240_ms_and_jumps_under_reduced_motion() -> None:
    """#127 (T1; the guide's 7, Needle: "a change in value moves the needle to its new position over 240 ms"): the needle is
    turned about the hub, (32, 28) in the gauge's viewBox (DESIGN_NOTES 7), by its gauge's --ov-a, which app.js changes in
    place, and a change of it is a 240 ms transition, ease-out: of --ov-n, the needle's own angle that takes the gauge's --ov-a
    (#148: the angle moves, never the transform). Under reduced motion, the setting or the system's, the guards take the
    transition away and the needle jumps. The turn is read as written (a var() that names no fallback is worked out on
    its gauge); no transform-box is set (an svg element's own, the view box, puts the origin on the hub; fill-box would turn
    the needle about its own box), and no longhand of transition or animation is set beside the shorthands (the cascade here
    does not split them, and a browser would let one win)."""
    for setting, system in ((False, False), (True, False), (False, True)):
        needle = ov_needle(setting, system)
        assert needle["transition"] == ("none" if setting or system else "--ov-n 240ms ease-out"), (setting, system)
        assert needle["declared"]["transform"] == "rotate(var(--ov-n))", (setting, system)
        assert needle["declared"]["--ov-n"] == "var(--ov-a)", (setting, system)
        assert needle["transform-origin"] == "32px 28px", (setting, system)
        assert not ov_longhands(needle), (setting, system, ov_longhands(needle))


def test_overseers_needles_rise_from_0_with_the_opening_entrance_and_never_under_reduced_motion() -> None:
    """#127 (T4; Chris, 2026-12-22: a power-on rise): while app.js marks a gauge fx-rise (the entrance that opens the dashboard,
    tests/test_webui.py), its needle rises from 0 over the entrance's 300 ms, ease-out, filling backwards as every entrance rule
    does: ovx-rise names one step, from, the scale's 0 (-135 deg, DESIGN_NOTES 7, as the needle's angle --ov-n: #148), and no
    end, so it lands on the needle's own turn and no rule ever holds a needle at 0. The 240 ms turn stays beside it. Without the mark nothing plays; under reduced
    motion, the setting or the system's, the rise is taken away and the needle stands at its reading. As on the turn's path
    (T1), the rising needle turns about the hub and nothing else wins on it: no longhand of animation or transition (a delay
    would hold the needles at 0 behind the cards, another timing or duration would not land with them) and no transform-box."""
    for setting, system in ((False, False), (True, False), (False, True)):
        needle = ov_needle(setting, system, rising=True)
        motion = not setting and not system
        assert needle["animation"] == ("ovx-rise 300ms ease-out backwards" if motion else "none"), (setting, system)
        assert needle["transition"] == ("--ov-n 240ms ease-out" if motion else "none"), (setting, system)
        assert needle["declared"]["transform"] == "rotate(var(--ov-n))", (setting, system)
        assert needle["declared"]["--ov-n"] == "var(--ov-a)", (setting, system)
        assert needle["transform-origin"] == "32px 28px", (setting, system)
        assert not ov_longhands(needle), (setting, system, ov_longhands(needle))
        assert ov_needle(setting, system)["animation"] == (None if motion else "none"), (setting, system)
    keyframes = [r for r in CSS["themes/overseer.motion.css"] if r.header == "@keyframes ovx-rise"]
    assert len(keyframes) == 1
    steps = re.findall(r"([\w%]+)\s*\{([^{}]*)\}", keyframes[0].body)
    assert [(step, declarations(body)) for step, body in steps] == [("from", [("--ov-n", "-135deg")])]
    assert sum(r.header.startswith("@keyframes ovx-rise") for name in MOTION_CSS for r in CSS[name]) == 1


# ── Overseer's numbers that change in place (#129) ────────────────────────────────
# The plan's list is overseer.js's NUMBERS. Each is asked of the page's sheets on the markup app.js draws it in, inside a card.
OV_NUMBER_PATHS = {".nm-big": ["div.nm-big"], ".nm-stat-v": ["div.nm-stats", "div.nm-stat", "div.nm-stat-v"],
                   ".nm-mrow .v": ["div.nm-mix", "div.nm-mrow", "span.v"], ".nm-kv-grid .nm-kv b": ["div.nm-kv-grid", "div.nm-kv", "b"]}


def ov_numbers() -> list[str]:
    """overseer.js's NUMBERS: the numbers of a card that fade in when they change in place, one selector each."""
    found = re.search(r'\n  var NUMBERS = "([^"]+)";', read("themes/overseer.js"))
    assert found, "overseer.js names the numbers that fade when they change in place (NUMBERS)"
    return split_selectors(found.group(1))


def test_overseers_numbers_that_change_in_place_fade_in_over_150_ms_on_opacity_and_never_under_reduced_motion() -> None:
    """#129 (the guide's 7: "a change in value fades the number over 150 ms"; motion stays on opacity, nothing loops, reduced
    motion stops everything). The numbers that count (overseer.js's NUMBERS) are the figures an arrival fades, motion.js's num
    slots, all but History's comparison, which is not filled in place (it fades as it turns, the next test): a card's big
    figure, a stat tile's figure, a mix row's value and a key-value grid's value. Each of them, wearing .fx-land in a card in
    #main, is asked of the page's sheets (a cascade): it fades in from opacity 0 (ovx-in, which animates opacity and nothing
    else) over 150 ms, ease-out, with no delay, once (no iteration count) and filling backwards, so the new number never shows
    at full strength before its fade, and no longhand of animation wins beside it; overseer.js keeps the mark on for the whole
    fade (LAND_MS). Under reduced motion, the setting or the system's, nothing plays: the number changes at once. #81's arrival
    fade is the same rule, left as it was (test_overseers_entrance_fades_the_head_...)."""
    numbers = ov_numbers()
    slots = split_selectors(re.search(r'\n    num: "([^"]+)"', read("motion.js")).group(1))
    assert numbers == [slot for slot in slots if slot != ".nm-cmp-n"], (numbers, slots)
    assert int(re.search(r"var LAND_MS = (\d+);", read("themes/overseer.js")).group(1)) >= 150
    for setting, system in ((False, False), (True, False), (False, True)):
        sheet = css_cascade.Sheet(theme_page_css("overseer"), {}, 1200, 760,
                                  features={"prefers-reduced-motion": "reduce" if system else "no-preference"})
        html = css_cascade.node("html", data_theme="overseer", data_variant="pip", **({"data_reduce_motion": "1"} if setting else {}))
        for selector in numbers:
            *outer, own = OV_NUMBER_PATHS[selector]
            path = [html] + [css_cascade.node(spec) for spec in ("body", "div#screen.nm-screen", "div.nm-content", "div.nm-app",
                                                                 "main#main.nm-main", "div.nm-grid", "section.nm-card",
                                                                 "div.nm-card-in", *outer, own + ".fx-land")]
            motion = not setting and not system
            assert sheet.value(path, "animation") == ("ovx-in 150ms ease-out backwards" if motion else "none"), (selector, setting, system)
            declared = sheet.declared(path, len(path) - 1)
            assert not [prop for prop in declared if prop.startswith("animation-")], (selector, setting, system, declared)
    keyframes = [r for r in CSS["themes/overseer.motion.css"] if r.header == "@keyframes ovx-in"]
    assert len(keyframes) == 1 and " ".join(keyframes[0].body.split()) == "from { opacity: 0; }"


# History's comparison as app.js draws it on History's odometer card, drawn anew each time it turns (.is-in)
CMP_PATH = ["body", "div#screen.nm-screen", "div.nm-content", "div.nm-app", "main#main.nm-main", "div.nm-pgrid",
            "section#odometer.nm-card.wide", "div.nm-card-in", "div.nm-odo-row", "div#compare.nm-compare", "div.nm-cmp-body.is-in"]


def test_historys_comparison_fades_in_when_it_turns_in_overseer_as_in_the_shipped_looks() -> None:
    """#129 (Chris, 2026-12-24): History's comparison turns to the next one every 8 s (updateCompare on a timer, which app.js
    keeps only with motion), and app.js draws it anew then, .nm-cmp-body marked is-in (none under reduced motion). Nostromo,
    Night City and Gates have always faded it in by their own sheets; Overseer now does too, the way it fades a number that
    changed in place: from opacity 0 (ovx-in) over 150 ms, ease-out, once, filling backwards, with no longhand beside it. Under
    reduced motion, the setting or the system's, nothing plays in any of the four."""
    for theme_id, variant in (("nostromo", "amber"), ("night_city", "blackwall"), ("gates", "blue"), ("overseer", "pip")):
        for setting, system in ((False, False), (True, False), (False, True)):
            sheet = css_cascade.Sheet(theme_page_css(theme_id), {}, 1200, 760,
                                      features={"prefers-reduced-motion": "reduce" if system else "no-preference"})
            html = css_cascade.node("html", data_theme=theme_id, data_variant=variant, **({"data_reduce_motion": "1"} if setting else {}))
            path = [html] + [css_cascade.node(spec) for spec in CMP_PATH]
            played = sheet.value(path, "animation")
            where = (theme_id, setting, system)
            if setting or system:
                assert played == "none", where
            elif theme_id == "overseer":
                assert played == "ovx-in 150ms ease-out backwards", where
                assert not [prop for prop in sheet.declared(path, len(path) - 1) if prop.startswith("animation-")], where
            else:
                assert played not in (None, "none") and "infinite" not in played, where


# ── The Motion section's lists (docs/UI_ARCHITECTURE.md) ──────────────────────────
# Where a reader looks up a mark on the page or a boot's flag: each list is held to the scripts it describes.

def motion_doc(lead: str) -> str:
    """The one paragraph of docs/UI_ARCHITECTURE.md that opens with **<lead>.**"""
    text = (paths.resource_dir() / "docs" / "UI_ARCHITECTURE.md").read_text(encoding="utf-8")
    assert text.count(f"\n**{lead}.**") == 1, lead
    return text.split(f"\n**{lead}.**")[1].split("\n\n")[0]


def test_the_motion_docs_name_every_mark_a_script_puts_on_the_page() -> None:
    """The paragraph "Classes and marks" names every fx- mark a dashboard script puts on an element (classList.add or toggle):
    #main's fx-run and fx-quiet, an arrival's fx-land and the rise's fx-rise on Overseer's header gauges (#127), whose rule
    hangs on it and not on fx-run."""
    scripts = sorted([*WEBUI.glob("*.js"), *(WEBUI / "themes").glob("*.js")])
    put_on = re.compile(r'classList\.(?:add|toggle)\(\s*"(fx-[\w-]+)"')
    marks = {mark for script in scripts for mark in put_on.findall(strip_js_comments(script.read_text(encoding="utf-8")))}
    assert {"fx-run", "fx-quiet", "fx-land", "fx-rise"} <= marks
    text = motion_doc("Classes and marks")
    assert [mark for mark in sorted(marks) if not re.search(rf"`\.?{mark}`", text)] == []


def test_the_motion_docs_name_every_looks_boot_flag() -> None:
    """The paragraph "Boots" lists the sessionStorage flags of motion.js's BOOT_KEYS, one for each look's opening (Overseer's
    ov-boot-session among them)."""
    keys = re.search(r"var BOOT_KEYS = \{([^}]*)\}", read("motion.js"))
    assert keys
    flags = sorted(re.findall(r'\w+: "([\w-]+)"', keys.group(1)))
    assert "ov-boot-session" in flags and all(flag.endswith("-boot-session") for flag in flags)
    assert sorted(set(re.findall(r"`([\w-]+-boot-session)`", motion_doc("Boots")))) == flags


# ── The engine on a minimal fake DOM (node) ───────────────────────────────────────

MOTION_CHECKS_JS = r"""
"use strict";
const vm = require("vm");
const fs = require("fs");
const path = require("path");

const webui = process.argv[2];

class TextNode {
  constructor(v) { this.nodeType = 3; this.nodeValue = v; this.parentNode = null; }
  get nextSibling() { return sibling(this); }
}

function sibling(n) {
  const p = n.parentNode;
  if (!p) { return null; }
  const i = p.childNodes.indexOf(n);
  return p.childNodes[i + 1] || null;
}

function detach(n) {
  if (n.parentNode) { n.parentNode.removeChild(n); }
}

class El {
  constructor(tag) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.childNodes = [];
    this.parentNode = null;
    this._a = {};
    this._cls = new Set();
    this._lists = {};
    this._ls = {};
    this.rect = null;                          // what getBoundingClientRect answers; a hover scenario moves it
    this.gone = false;                         // a redraw took the element out of the page
    const vars = {};
    this.style = {
      setProperty(k, v) { vars[k] = String(v); },
      removeProperty(k) { delete vars[k]; },
      getPropertyValue(k) { return k in vars ? vars[k] : ""; },
      vars
    };
  }
  get firstChild() { return this.childNodes[0] || null; }
  get nextSibling() { return sibling(this); }
  set textContent(v) { this.childNodes.slice().forEach((n) => { n.parentNode = null; }); this.childNodes = []; if (String(v)) { this.appendChild(new TextNode(String(v))); } }
  get children() { return this.childNodes.filter((n) => n.nodeType === 1); }
  get className() { return Array.from(this._cls).join(" "); }
  set className(v) { this._cls = new Set(String(v).split(/\s+/).filter(Boolean)); }
  get classList() {
    const s = this;
    return {
      add(...c) { c.forEach((x) => s._cls.add(x)); },
      remove(...c) { c.forEach((x) => s._cls.delete(x)); },
      contains(c) { return s._cls.has(c); }
    };
  }
  setAttribute(k, v) { this._a[k] = String(v); if (k === "class") { this.className = v; } }
  getAttribute(k) { return k in this._a ? this._a[k] : null; }
  hasAttribute(k) { return k in this._a; }
  removeAttribute(k) { delete this._a[k]; }
  appendChild(n) { detach(n); this.childNodes.push(n); n.parentNode = this; return n; }
  insertBefore(n, ref) { detach(n); const i = ref ? this.childNodes.indexOf(ref) : this.childNodes.length; this.childNodes.splice(i, 0, n); n.parentNode = this; return n; }
  removeChild(n) { const i = this.childNodes.indexOf(n); if (i >= 0) { this.childNodes.splice(i, 1); n.parentNode = null; } return n; }
  replaceChild(n, old) { detach(n); const i = this.childNodes.indexOf(old); this.childNodes.splice(i, 1, n); n.parentNode = this; old.parentNode = null; return old; }
  // a copy, as the DOM makes one: the classes and attributes, and with deep the children too
  cloneNode(deep) {
    const copy = new El(this.tagName);
    copy.className = this.className;
    Object.keys(this._a).forEach((k) => copy.setAttribute(k, this._a[k]));
    if (deep) { this.childNodes.forEach((c) => copy.appendChild(c.nodeType === 1 ? c.cloneNode(true) : new TextNode(c.nodeValue))); }
    return copy;
  }
  get textContent() { return this.childNodes.map((c) => (c.nodeType === 3 ? c.nodeValue : c.textContent)).join(""); }
  // a page is a list of lists: main.querySelectorAll(selector) answers from what a scenario registered, nothing else
  querySelector(sel) { return (this._lists[sel] || [])[0] || null; }
  querySelectorAll(sel) { return (this._lists[sel] || []).slice(); }
  addEventListener(type, fn) { (this._ls[type] = this._ls[type] || []).push(fn); }
  removeEventListener(type, fn) { this._ls[type] = (this._ls[type] || []).filter((f) => f !== fn); }
  // enough of a selector list for the hover targets: ".a", "tag" and ".a tag", separated by commas
  matches(sel) {
    return String(sel).split(",").some((part) => {
      const bits = part.trim().split(/\s+/);
      const last = bits[bits.length - 1];
      const own = last.startsWith(".") ? this._cls.has(last.slice(1)) : this.tagName === last.toUpperCase();
      if (!own) { return false; }
      if (bits.length === 1) { return true; }
      for (let n = this.parentNode; n; n = n.parentNode) { if (n._cls && n._cls.has(bits[0].slice(1))) { return true; } }
      return false;
    });
  }
  closest() { return null; }
  getBoundingClientRect() { return this.rect || { left: 0, top: 0, right: 0, bottom: 0 }; }
  get isConnected() { return !this.gone; }
  get offsetWidth() { return 100; }
  // an element made in a world with a layout (overseerWorld's opts.layout) answers its height from it; else it has none
  get clientHeight() { return this.world && this.world.boxHeight ? this.world.boxHeight(this) : undefined; }
}

/* One page-like world per scenario, with a manual clock, a manual requestAnimationFrame and manual timers. */
function world(opts) {
  opts = opts || {};
  const w = {
    now: 0, frames: [], timers: [], timerId: 0, observers: [], mediaListeners: [], store: Object.assign({}, opts.store), reducedPref: !!opts.reducedPref,
    listeners: {}, windowListeners: {}, hovering: []
  };
  const root = new El("html");
  root.setAttribute("data-theme", opts.theme || "gates");
  const main = new El("main");
  main.setAttribute("id", "main");
  const byId = { main };
  if (opts.screen) {                           // the window a boot overlay is put in (#screen)
    byId.screen = new El("div");
    byId.screen.setAttribute("id", "screen");
  }
  const sandbox = {
    console, Math, JSON, Object, Array, String, Number, RegExp, Set, WeakMap, Promise, Date, parseFloat, parseInt, isFinite, isNaN,
    queueMicrotask,
    document: {
      documentElement: root,
      visibilityState: "visible",
      createElement: (t) => new El(t),
      createTextNode: (t) => new TextNode(t),
      getElementById: (id) => byId[id] || null,
      addEventListener(type, fn) { (w.listeners[type] = w.listeners[type] || []).push(fn); },
      removeEventListener(type, fn) { w.listeners[type] = (w.listeners[type] || []).filter((f) => f !== fn); },
      // the only query the engine makes of the whole document: what is still marked as under the pointer
      querySelectorAll: (sel) => (sel === "[data-fx-hot]" ? w.hovering.filter((e) => e.hasAttribute("data-fx-hot")) : [])
    },
    location: { hash: "#overview" }
  };
  sandbox.window = sandbox;
  sandbox.addEventListener = (type, fn) => { (w.windowListeners[type] = w.windowListeners[type] || []).push(fn); };
  sandbox.removeEventListener = (type, fn) => { w.windowListeners[type] = (w.windowListeners[type] || []).filter((f) => f !== fn); };
  sandbox.performance = { now: () => w.now };
  sandbox.requestAnimationFrame = (cb) => { w.frames.push(cb); return w.frames.length; };
  sandbox.setTimeout = (fn, ms) => { const id = ++w.timerId; w.timers.push({ id, at: w.now + (ms || 0), fn }); return id; };
  sandbox.clearTimeout = (id) => { w.timers = w.timers.filter((t) => t.id !== id); };
  sandbox.getComputedStyle = () => ({ color: "rest-colour", textShadow: "rest-shadow" });
  sandbox.matchMedia = () => ({
    get matches() { return w.reducedPref; },
    addEventListener(type, fn) { w.mediaListeners.push(fn); }
  });
  sandbox.MutationObserver = class { constructor(cb) { this.cb = cb; w.observers.push(this); } observe() {} disconnect() {} };
  sandbox.sessionStorage = {
    getItem(k) { if (opts.blockedStorage) { throw new Error("blocked"); } return k in w.store ? w.store[k] : null; },
    setItem(k, v) { if (opts.blockedStorage) { throw new Error("blocked"); } w.store[k] = String(v); }
  };
  vm.createContext(sandbox);
  // opts.locale: the page has the formats layer (#91), loaded before motion.js as index.html loads it, with the locale
  // in its monitor-locale meta. Without it the page has no formats.js, and motion.js has to work all the same.
  if (opts.locale) {
    const meta = { getAttribute: (k) => (k === "content" ? JSON.stringify(opts.locale) : null) };
    sandbox.document.querySelector = (sel) => (sel === 'meta[name="monitor-locale"]' ? meta : null);
    vm.runInContext(fs.readFileSync(path.join(webui, "formats.js"), "utf8"), sandbox, { filename: "formats.js" });
  }
  vm.runInContext(fs.readFileSync(path.join(webui, "motion.js"), "utf8"), sandbox, { filename: "motion.js" });
  w.FX = sandbox.USAGE_MONITOR_FX;
  w.root = root;
  w.main = main;
  w.sandbox = sandbox;
  // runs the frames and the timers up to time t (ms), one frame per 16 ms
  w.advance = (t) => {
    while (w.now < t) {
      w.now = Math.min(t, w.now + 16);
      w.timers.filter((x) => x.at <= w.now).forEach((x) => { w.timers = w.timers.filter((y) => y !== x); x.fn(); });
      const run = w.frames; w.frames = [];
      run.forEach((cb) => cb(w.now));
    }
  };
  // a pointer event as the browser delivers it to the document's listeners (capturing ones see it first, which is all there are)
  w.fire = (type, target, x, y, extra) => {
    const ev = Object.assign({ type, target, clientX: x, clientY: y, pointerType: "mouse" }, extra || {});
    (w.listeners[type] || []).slice().forEach((fn) => fn(ev));
    return ev;
  };
  w.fireWindow = (type) => { (w.windowListeners[type] || []).slice().forEach((fn) => fn({ type })); };
  return w;
}

function figure(text, tag) {
  const el = new El(tag || "div");
  el.appendChild(new TextNode(text));
  return el;
}

const out = {};

// easing
{
  const { FX } = world();
  let mono = true;
  let prev = -1;
  for (let i = 0; i <= 200; i++) { const y = FX.ease(i / 200); if (y < prev - 1e-9) { mono = false; } prev = y; }
  let roundTrip = 0;
  for (let i = 1; i < 20; i++) { roundTrip = Math.max(roundTrip, Math.abs(FX.easeInv(FX.ease(i / 20)) - i / 20)); }
  const accelerate = FX.bezier(0.7, 0, 1, 0.5);
  out.easing = {
    ends: [FX.ease(0), FX.ease(1)], mid: FX.ease(0.5), early: FX.ease(0.1), monotonic: mono, roundTrip,
    accelerateMid: accelerate(0.5), accelerateEnds: [accelerate(0), accelerate(1)]
  };
}

// figure formats
{
  const { FX } = world();
  const t = FX.text;
  const a = t.parseNum("$1,107.50 x");
  const b = t.parseNum("13%");
  const c = t.parseNum("6.0×");
  out.formats = {
    money: a, moneyZero: t.fmtNum(a, 0), moneyFull: t.fmtNum(a, 1107.5), moneyHalf: t.fmtNum(a, 553.75),
    percent: b, percentMid: t.fmtNum(b, 6.4), times: c.val, timesDec: c.dec, timesMid: t.fmtNum(c, 3.04).length,
    none: t.parseNum("Mon")
  };
}

// the formats layer (#91): a page with a locale has formats.js, loaded before motion.js; a page without has none
{
  const fr = world({ locale: { setting: "system", language: "fr", system: "fr", format: "fr-FR", clock: 24, offered: ["en", "fr"] } });
  const en = world({ locale: { setting: "system", language: "en", system: "en", format: "en-US", clock: 12, offered: ["en"] } });
  const none = world();
  const t = en.FX.text;
  const a = t.parseNum("$1,107.50 x");
  out.formatsLayer = {
    fr: fr.sandbox.MonitorFormats ? fr.sandbox.MonitorFormats.active().percent("34") : null,
    en: en.sandbox.MonitorFormats ? en.sandbox.MonitorFormats.active().percent("34") : null,
    none: typeof none.sandbox.MonitorFormats,
    english: [a, t.fmtNum(a, 553.75)]
  };
}

// the rolling figures in the page's signs (#91): a page with a locale reads its figures in that locale's group and decimal
// signs (a sign-first percent too) and writes them back the same way
{
  const page = (language, format) => world({ locale: { setting: "system", language, system: language, format, clock: 24,
    offered: ["en", language] } });
  const read = (w, texts, values) => texts.map((text) => {
    const p = w.FX.text.parseNum(text);
    return p === null ? null : [[p.pre, p.val, p.dec, p.comma, p.post], values.map((v) => w.FX.text.fmtNum(p, v))];
  });
  const VALUES = [0, 17.25, 1234.5];
  out.localeFigures = {
    frFR: read(page("fr", "fr-FR"), ["34,5\u00a0%", "1\u202f234,50\u00a0$", "6,0×", "12\u202f345 tokens", "5,96$"], VALUES),
    frCA: read(page("fr", "fr-CA"), ["34\u00a0%", "1\u00a0234\u00a0567"], VALUES),
    esES: read(page("es", "es-ES"), ["1234,5", "12.345", "34\u00a0%", "12.345."], VALUES),
    trTR: read(page("tr", "tr-TR"), ["%34", "%33,5", "1.234,5", "$5,96"], VALUES),
    pseudo: read(page("pseudo", "en-US"), ["1\u202f234.5", "34\u00a0%"], VALUES),
    // fr-CH writes an amount with the currency's decimal point and a number with a comma (#91's review)
    frCH: read(page("fr", "fr-CH"), ["1\u202f107.50\u00a0$", "5.96\u00a0$", "5.96$", "34,5\u00a0%", "1\u202f234,5", "21.10.2026"], VALUES),
    en: read(page("en", "en-US"), ["$1,107.50 x", "13%", "6.0×", "1,234,567", "12, 13"], VALUES),
    none: read(world(), ["$1,107.50 x", "13%", "6.0×", "1,234,567", "12, 13"], VALUES)
  };
  // a French figure rolls through its value (34,5 % once counted to 345: its comma was read as a group sign)
  const w = page("fr", "fr-FR");
  const el = figure("34,5\u00a0%");
  const job = w.FX.roller("o", el, 0, 500, null);
  const first = el._a["data-fx"];
  job.update(250);
  out.localeRoll = { first, mid: el._a["data-fx"], done: job.update(600), text: el.firstChild.nodeValue };
  // an fr-CH amount rolls too, in its own decimal point (it once stayed still: "1 107.50 $" read as 1107, ".50 $" after)
  const ch = page("fr", "fr-CH");
  const amount = figure("1\u202f107.50\u00a0$");
  const roll = ch.FX.roller("o", amount, 0, 500, null);           // null: the figure would not roll
  const start = amount._a["data-fx"];
  if (roll) {
    roll.update(250);
  }
  const signs = ch.sandbox.MonitorFormats.active();
  out.localeRollCH = { first: start, mid: amount._a["data-fx"], done: roll ? roll.update(600) : null,
    text: amount.firstChild.nodeValue, signs: [signs.decimal, signs.currencyDecimal] };
}

// roller
{
  const { FX } = world();
  const el = figure("$1,107.50");
  const style = { c: "colour", s: "shadow" };
  const job = FX.roller("o", el, 100, 500, style);
  const first = el._a["data-fx"];
  job.update(50);
  const before = el._a["data-fx"];
  job.update(350);
  const mid = el._a["data-fx"];
  const textKept = el.firstChild.nodeValue;
  const vars = { gc: el.style.vars["--fx-gc"], gs: el.style.vars["--fx-gs"] };
  const done = job.update(700);
  const after = { done, hasFx: el.hasAttribute("data-fx"), gc: el.style.vars["--fx-gc"] };
  const el2 = figure("13%");
  const j2 = FX.roller("o", el2, 0, 400, style);
  j2.cancel();
  const guards = ["0%", "Mon", "Oct 25 9:16", "0.00", "12 / 30"].map((s) => FX.roller("o", figure(s), 0, 400, style) === null);
  out.roller = { first, before, mid, textKept, vars, after, cancelled: { hasFx: el2.hasAttribute("data-fx") }, guards };
}

// typer
{
  const { FX } = world();
  const el = figure("ABCDEFGH");
  const node = el.firstChild;
  const job = FX.typer("o", node, 100, 44, 330, 90);
  const shape = el.childNodes.map((n) => n.className || "");
  const per = Math.min(44, 330 / 8);
  const texts = (t) => { job.update(t); return el.childNodes.map((n) => n.textContent); };
  const start = texts(99);
  const quarter = texts(100 + per * 3 + 1);
  const full = texts(100 + per * 8 - 1);
  const alwaysWhole = [99, 150, 200, 300, 420, 430].every((t) => texts(t).join("") === "ABCDEFGH");
  const done = job.update(100 + per * 8 + 90 + 1);
  out.typer = {
    shape, start, quarter, full, alwaysWhole, done, restored: el.childNodes.length === 1 && el.firstChild === node && node.nodeValue === "ABCDEFGH",
    empty: FX.typer("o", figure("").firstChild, 0, 10, 10, 0) === null
  };
  const el2 = figure("12345");
  const n2 = el2.firstChild;
  const j2 = FX.typer("o", n2, 0, 40, 200, 50);
  j2.update(60);
  j2.cancel();
  out.typer.cancelled = el2.childNodes.length === 1 && el2.firstChild === n2;
  const capped = figure("A".repeat(40));
  const jc = FX.typer("o", capped.firstChild, 0, 44, 330, 0);
  out.typer.capDoneAt = (() => { for (let t = 0; t < 1000; t += 5) { if (jc.update(t) === true) { return t; } } return -1; })();
}

// decoder
{
  const w = world();
  const { FX } = w;
  w.sandbox.Math = Object.create(Math);
  w.sandbox.Math.random = () => 0.99999;     // every scramble is the last hex digit or the last letter
  const el = figure("A1-b2");
  const job = FX.decoder("o", el, 100, 400, { c: "colour", s: "shadow" }, 38, false);
  const at = (t) => { job.update(t); return el._a["data-fx"]; };
  const early = job.update(50);
  const first = at(150);
  const lock0 = 100 + 400 * (0.22 + 0.78 * 1 / 5);
  const afterFirstLock = at(lock0 + 40);
  const throttled = (() => { const b = el._a["data-fx"]; job.update(lock0 + 41); return b === el._a["data-fx"]; })();
  const lock3 = 100 + 400 * (0.22 + 0.78 * 4 / 5);
  const nearEnd = at(lock3 + 40);
  const flagged = el.hasAttribute("data-fx-d");
  const done = job.update(500);
  out.decoder = {
    early, first, afterFirstLock, throttled, nearEnd, flagged, done,
    cleaned: !el.hasAttribute("data-fx") && !el.hasAttribute("data-fx-d") && !("--fx-gc" in el.style.vars),
    textKept: el.firstChild.nodeValue === "A1-b2", empty: FX.decoder("o", figure(""), 0, 100, null, 38, false) === null
  };
  const pre = figure("123");
  FX.decoder("o", pre, 1000, 400, null, 38, true);
  out.decoder.preroll = pre._a["data-fx"];
}

// the job loop
{
  const w = world();
  const { FX } = w;
  const log = [];
  const mk = (owner, until) => ({ owner, update: (t) => { log.push(owner); return t >= until; }, cancel: () => log.push("cancel-" + owner) });
  FX.jobs.add(mk("a", 100));
  FX.jobs.add(mk("b", 1000));
  const counts = [FX.jobs.count()];
  FX.jobs.cancel("b");
  counts.push(FX.jobs.count());
  w.advance(200);
  counts.push(FX.jobs.count());
  out.jobs = { counts, cancelled: log.filter((x) => x.startsWith("cancel")), idle: w.frames.length === 0 };
}

// reduced motion, the director
function director(w) {
  const made = [];
  const dir = w.FX.director({
    id: "gates", c0: 30, step: 30, total: 940, landMs: 700, barMs: 520, ghost: false, defer: false,
    card: [{ sel: ".nm-big", at: 70, dur: 500 }], fallback: { at: 70, dur: 500 },
    make: () => { made.push(1); return null; }
  });
  return { dir, made };
}

{
  const w = world();
  const { dir, made } = director(w);
  w.root.setAttribute("data-reduce-motion", "1");
  dir.enter(w.main, "overview");
  const bySetting = { run: w.main.classList.contains("fx-run"), jobs: w.FX.jobs.count(), reduced: w.FX.reduced() };
  const w2 = world({ reducedPref: true });
  const d2 = director(w2);
  d2.dir.enter(w2.main, "overview");
  const byPreference = { run: w2.main.classList.contains("fx-run"), reduced: w2.FX.reduced() };
  const w3 = world();
  const d3 = director(w3);
  d3.dir.enter(w3.main, "overview");
  const playing = w3.main.classList.contains("fx-run");
  w3.advance(500);
  const midway = w3.main.classList.contains("fx-run");
  d3.dir.cancel(w3.main);
  const cancelled = !w3.main.classList.contains("fx-run");
  d3.dir.enter(w3.main, "overview");
  w3.advance(w3.now + 940 + 41);
  const endedAlone = !w3.main.classList.contains("fx-run");
  out.reduced = { bySetting, byPreference, playing, midway, cancelled, endedAlone, made: made.length };
}

// reduced motion switched on while an entrance plays, and who is told
{
  const w = world();
  const { dir } = director(w);
  const told = [];
  w.FX.onReduced(() => { throw new Error("a subscriber that fails"); });
  w.FX.onReduced(() => told.push("second"));
  dir.enter(w.main, "overview");
  const before = w.main.classList.contains("fx-run");
  w.root.setAttribute("data-reduce-motion", "1");
  w.observers.forEach((o) => o.cb());
  const w2 = world();
  const d2 = director(w2);
  d2.dir.enter(w2.main, "overview");
  const told2 = [];
  w2.FX.onReduced(() => told2.push("x"));
  w2.observers.forEach((o) => o.cb());                      // nothing changed: not reduced, nothing is told, nothing ends
  const w3 = world();
  const d3 = director(w3);
  d3.dir.enter(w3.main, "overview");
  w3.reducedPref = true;
  w3.mediaListeners.forEach((fn) => fn());                  // the OS preference changed
  out.switched = {
    before, after: w.main.classList.contains("fx-run"), told, notReduced: { told: told2.length, run: w2.main.classList.contains("fx-run") },
    byPreference: !w3.main.classList.contains("fx-run")
  };
}

// the stagger clamp and the bars
{
  const w = world();
  const cards = [];
  for (let i = 0; i < 12; i++) { cards.push(new El("section")); }
  w.main._lists[".nm-card"] = cards;
  w.FX.prepare(w.main, {});
  const bar = new El("div");
  const cells = [];
  for (let i = 0; i < 10; i++) {
    const c = new El("i");
    if (i < 6) { c.classList.add("on"); } else if (i === 6) { c.classList.add("part"); c.style.setProperty("--f", "50"); }
    cells.push(c);
    bar.appendChild(c);
  }
  w.main._lists[".nm-cells, .nm-ratio"] = [bar];
  w.FX.prepare(w.main, { barMs: 520 });
  const lit = cells.slice(0, 7);
  const starts = lit.map((c) => Number(c.style.vars["--gk-d"]));
  const lens = lit.map((c) => Number(c.style.vars["--gk-l"]));
  const heat = new El("svg");
  heat.setAttribute("data-cols", "54");
  const heatCells = [];
  for (let i = 0; i < 6; i++) { const c = new El("rect"); c.setAttribute("data-c", String(Math.floor(i / 2))); heatCells.push(c); }
  heat._lists[".mon-cell"] = heatCells;
  const unsaid = new El("svg");                              // a heat map that does not say (an old chart): a one-step wipe
  const nonsense = new El("svg");
  nonsense.setAttribute("data-cols", "many");
  w.main._lists[".mon-calendar, .mon-matrix"] = [heat, unsaid, nonsense];
  w.FX.prepare(w.main, {});
  out.heat = {
    columns: [heat, unsaid, nonsense].map((svg) => svg.style.vars["--fx-cn"]),
    cellWrites: heatCells.map((c) => Object.keys(c.style.vars).length),
  };
  out.stagger = {
    order: cards.map((c) => Number(c.style.vars["--fx-i"])),
    barOrder: lit.map((c) => Number(c.style.vars["--fx-k"])),
    starts, lens, lastEnd: starts[6] + lens[6], unlit: cells.slice(7).every((c) => !("--gk-d" in c.style.vars))
  };
}

// boots: once per session, per theme
{
  const w = world();
  const b = w.FX.boot;
  const first = { gates: b.due("gates"), night_city: b.due("night_city"), nostromo: b.due("nostromo"), starbase: b.due("starbase"),
    overseer: b.due("overseer"), unknown: b.due("windows") };
  b.mark("gates");
  const after = { gates: b.due("gates"), night_city: b.due("night_city"), keys: Object.keys(w.store).sort() };
  const w2 = world({ blockedStorage: true });
  let threw = false;
  try { w2.FX.boot.mark("gates"); } catch (e) { threw = true; }
  out.boots = {
    first, after, blocked: { due: w2.FX.boot.due("gates"), threw }, reduced: world({ reducedPref: true }).FX.boot.due("gates"),
    curtainWhenDue: world({ theme: "night_city" }).root.getAttribute("data-fx-boot"),
    curtainWhenReduced: world({ theme: "night_city", reducedPref: true }).root.getAttribute("data-fx-boot")
  };
  // the engine's own failsafe (#81's Notes: keep both): a boot is due and no theme script ever takes the curtain, so the engine
  // lifts it 3.5 s after the page loads, whatever happens
  const lifted = {};
  for (const id of ["nostromo", "night_city", "gates", "starbase", "overseer"]) {
    const lone = world({ theme: id });
    const up = lone.root.getAttribute("data-fx-boot");
    lone.advance(3490);
    const before = lone.root.getAttribute("data-fx-boot");
    lone.advance(3510);
    lifted[id] = { up, before, after: lone.root.getAttribute("data-fx-boot"), active: lone.FX.boot.active };
  }
  out.boots.lifted = lifted;
}

// the Starbase opening (#68): motion.js and starbase.js on the small page, the clock moved by hand. What flies is the header's
// gauge glyph (index.html's .nm-brand svg; sized here, so a copy can be seen to drop the size); opts.noGlyph: a page without it
function starbaseWorld(opts) {
  const w = world(Object.assign({ theme: "starbase", screen: true }, opts));
  w.curtain = w.root.getAttribute("data-fx-boot");          // raised by motion.js as it loads, before the script is there
  if (opts && opts.seen) { w.store["sb-boot-session"] = "1"; }
  w.brand = new El("svg");
  w.brand.setAttribute("viewBox", "0 0 16 16");
  w.brand.setAttribute("width", "16");
  w.brand.setAttribute("height", "16");
  w.brand.appendChild(new El("circle"));
  w.sandbox.document.querySelector = (sel) => (sel === ".nm-brand svg" && !(opts && opts.noGlyph) ? w.brand : null);
  vm.runInContext(fs.readFileSync(path.join(webui, "themes", "starbase.js"), "utf8"), w.sandbox, { filename: "starbase.js" });
  w.hooks = w.sandbox.USAGE_MONITOR_THEME_FX.starbase;
  w.screen = w.sandbox.document.getElementById("screen");
  w.overlay = () => w.screen.childNodes.filter((n) => n.nodeType === 1 && n.classList.contains("sb-boot"))[0] || null;
  w.key = (key) => (w.listeners.keydown || []).slice().forEach((fn) => fn({ type: "keydown", key }));
  w.state = () => {
    const ov = w.overlay();
    return { up: !!ov, parts: ov ? ov.children.map((n) => n.className) : null, leaving: !!ov && ov.classList.contains("is-leave"),
      flag: w.store["sb-boot-session"] || null, active: w.FX.boot.active, curtain: w.root.getAttribute("data-fx-boot") };
  };
  return w;
}
{
  const played = starbaseWorld();
  played.hooks.start();
  const ov = played.overlay();
  const flies = (o) => o.children[1].children[0].children[0];      // .sb-b-x > .sb-b-y > .sb-b-g
  const built = Object.assign(played.state(), {
    curtainBefore: played.curtain, hidden: ov.getAttribute("aria-hidden"),
    stars: ov.children[0].children.length, sizes: ov.children[0].children.map((s) => s.style.vars.width).join(" "),
    flies: flies(ov).className,
    glyphs: flies(ov).children.map((n) => ({ tag: n.tagName, cls: n.getAttribute("class"), viewBox: n.getAttribute("viewBox"),
      sized: n.hasAttribute("width") || n.hasAttribute("height"), parts: n.children.length, copy: n !== played.brand })),
    brandSized: played.brand.getAttribute("width") === "16" && played.brand.getAttribute("height") === "16",
    times: ["--sb-d-space", "--sb-d-fly", "--sb-t-glow", "--sb-d-glow", "--sb-t-out", "--sb-d-out", "--sb-t-streak", "--sb-d-streak",
      "--sb-t-flash", "--sb-d-flash", "--sb-d-fade"].map((k) => ov.style.vars[k])
  });
  played.advance(1550);
  const beforeHandover = played.state();
  played.advance(1570);
  const handover = played.state();
  played.advance(1890);
  const beforeRemoved = played.state();
  played.advance(1910);
  const removed = played.state();
  played.hooks.start();                                      // app.js calls start() again for a variant change
  const variantChange = played.state();
  played.advance(4000);
  const skips = {};
  for (const way of ["click", "Escape", "Enter", " ", "a"]) {
    const w = starbaseWorld();
    w.hooks.start();
    w.advance(1300);                                         // the flash is under way
    const o = w.overlay();
    if (way === "click") { (o._ls.click || []).slice().forEach((fn) => fn({ type: "click" })); } else { w.key(way); }
    const at = w.state();
    w.advance(1300 + 330);
    const later = w.state();
    w.advance(1300 + 350);
    skips[way] = { at, later, gone: w.state() };
  }
  const reducedMidPlay = starbaseWorld();
  reducedMidPlay.hooks.start();
  reducedMidPlay.advance(600);
  reducedMidPlay.reducedPref = true;
  reducedMidPlay.mediaListeners.forEach((fn) => fn({ matches: true }));
  const themeMidPlay = starbaseWorld();
  themeMidPlay.hooks.start();
  themeMidPlay.advance(600);
  themeMidPlay.root.setAttribute("data-theme", "gates");
  themeMidPlay.observers.forEach((o) => o.cb([]));
  const reduced = starbaseWorld({ reducedPref: true });
  reduced.hooks.start();
  const seen = starbaseWorld({ seen: true });
  seen.hooks.start();
  const bare = starbaseWorld({ noGlyph: true });
  bare.hooks.start();
  const noGlyph = { built: Object.assign(bare.state(), { flies: flies(bare.overlay()).children.length }) };
  bare.advance(1910);
  noGlyph.removed = bare.state();
  out.starbaseBoot = {
    built, beforeHandover, handover, beforeRemoved, removed, variantChange, skips,
    reducedMidPlay: reducedMidPlay.state(), themeMidPlay: themeMidPlay.state(),
    reduced: Object.assign(reduced.state(), { curtainBefore: reduced.curtain }),
    seen: Object.assign(seen.state(), { curtainBefore: seen.curtain }), noGlyph
  };
}

// the Overseer opening (#81): motion.js and overseer.js on the small page with the catalog's words (a page's own list in its
// language, English's beside it), the clock moved by hand; the page has no layout here, so the screen takes the mockup grid
const EN = JSON.parse(fs.readFileSync(path.join(webui, "i18n", "en.json"), "utf8"));
// the pseudo-locale's boot words, made by usage_monitor.i18n (no file of the page holds them): the test passes them in
const PSEUDO_BOOT = process.argv[3] ? JSON.parse(fs.readFileSync(process.argv[3], "utf8")) : {};
const fill = (text, values) => String(text).replace(/\{(\w+)\}/g, (m, k) => (values && k in values ? String(values[k]) : m));
// opts.size: the page's size, [width, height] (the window less its frame), else the default window's. opts.layout: the page is
// laid out as overseer.css lays it out and as Chromium measures it: the big screen (.nm-app) 19 px from the left, 85 from the top,
// 38 px narrower and 164 shorter than the page; the header's three gauges (66 x 54, 84 px apart, round the page's middle), LINK
// (134 x 32, its lamp's 24 px ring 23.5 px before it) and DATA AGE (66 x 32) at the right; in a page wider than 1000 px DATA
// HEALTH (#health: from 22 px, 8 px under the big screen, 58 px tall, up to 545 px before the main screen's right edge) and its
// four cells (112.75 x 28), which a page 1000 px wide or less does not show (no box); and the hack's text box as the motion
// sheet sizes it (inset 10 px with 12 px type on 17 px lines in a page 900 px wide or less or with .is-small, else inset 14 px
// with 16 px type on 24 px lines; an inline --hl over the lines; test_the_overseer_hacks_screens_are_laid_out_as_the_guide_draws_them
// holds the sheet to these). opts.origin: where #screen sits in the window, [x, y] (else its top left corner). opts.switched:
// the theme was just switched to (no curtain: that is a first load's). opts.unstyled: overseer.css is not in yet (no --ov-frame on
// the root) until the scenario sets w.styled. opts.sheet: the theme link's href (#theme-css), as the server writes it
// ("/static/themes/overseer.css") or #82's rescue leaves it when the sheet failed ("/static/themes/nostromo.css"); none by default.
// What the opening waits for besides the sheet (#81's review), each absent unless asked for: opts.keys, the colour keys' row
// (#variants) with that many keys, more added by w.addKeys(n); opts.fonts, the page's font set (document.fonts) in that status,
// w.fontsIn() its loads done (its loadingdone heard); opts.collar, the access screen's collar named by the sheet (--os-access) and
// an Image to decode it, w.collarIn(true) decoded, w.collarIn(false) failed (w.pictures: each picture asked for); opts.keyPictures
// (#81's recheck), every key's pictures named on :root as overseer.css names them (KEY_URLS) and an Image to decode them,
// w.facesIn(true) decoded, w.facesIn(false) failed; opts.parts (#81's second recheck), the rest of the case's pictures named
// there (PART_URLS: all but the keys' and the collar), w.partsIn(true) decoded, w.partsIn(false) failed; opts.grain, the screens'
// grain named there as overseer.css names it (--ov-grain, GRAIN), w.grainIn(true) decoded, w.grainIn(false) failed. A picture
// settled stays so for any asked for later.
const ACCESS = 'url("/static/themes/overseer/parts/access.webp")';
const KEY_URLS = {};
const PART_URLS = {};
let GRAIN = "";
{
  const declared = /(--os-[\w-]+):\s*(url\("[^"]+"\))/g;
  const sheet = fs.readFileSync(path.join(webui, "themes", "overseer.css"), "utf8");
  for (let m = declared.exec(sheet); m; m = declared.exec(sheet)) {
    if (m[1].startsWith("--os-key-")) { KEY_URLS[m[1]] = m[2]; } else if (m[1] !== "--os-access") { PART_URLS[m[1]] = m[2]; }
  }
  GRAIN = (/--ov-grain:\s*(url\("[^"]+"\))/.exec(sheet) || ["", ""])[1];
}
// The bare plate (#81, the second recheck's F2): what #screen's ::before and ::after draw, as overseer.css's two rules name it
// (--os-losses written out), as Chromium answers their background-image (PLATE_IMAGES) and each picture once (PLATE_URLS).
// opts.plate answers it for #screen's ::before and ::after once the sheet is in, and gives the page an Image; w.plateIn(true)
// decodes those pictures, w.plateIn(false) fails them.
const PLATE_IMAGES = {};
const PLATE_URLS = [];
{
  const sheet = fs.readFileSync(path.join(webui, "themes", "overseer.css"), "utf8");
  const losses = (/--os-losses:([\s\S]*?);/.exec(sheet) || ["", ""])[1];
  for (const pseudo of ["::before", "::after"]) {
    const rule = new RegExp("\\n:is\\(\\.os-case, \\.nm-screen\\)" + pseudo + " \\{([^}]*)\\}").exec(sheet);   // its own rule, not the shared one
    const names = ((rule ? rule[1] : "").replace("var(--os-losses)", losses).match(/var\(--os-[\w-]+\)/g) || []).map((v) => v.slice(4, -1));
    PLATE_IMAGES[pseudo] = names.map((n) => PART_URLS[n]).filter(Boolean).join(", ");
    names.forEach((n) => { const u = (PART_URLS[n] || "").slice(5, -2); if (u && PLATE_URLS.indexOf(u) < 0) { PLATE_URLS.push(u); } });
  }
}
function overseerWorld(opts) {
  opts = opts || {};
  const w = world(Object.assign({ theme: "overseer", screen: true }, opts));
  if (opts.switched) {
    w.root.removeAttribute("data-fx-boot");
    w.timers = [];
  }
  w.curtain = w.root.getAttribute("data-fx-boot");
  // what the page hears on the document, [type, time]: mon:boot-done, which motion.js dispatches once no opening is up
  w.heard = [];
  w.sandbox.CustomEvent = class { constructor(type) { this.type = type; } };
  w.sandbox.document.dispatchEvent = (ev) => { w.heard.push([ev.type, w.now]); return true; };
  if (opts.seen) { w.store["ov-boot-session"] = "1"; }
  const size = opts.size || [1184, 741];
  if (opts.size) {
    w.sandbox.innerWidth = size[0];
    w.sandbox.innerHeight = size[1];
  }
  w.styled = !opts.unstyled;
  const small = (box) => box.classList.contains("is-small") || size[0] <= 900;
  const computed = w.sandbox.getComputedStyle;
  w.sandbox.getComputedStyle = (el, pseudo) => {
    if (opts.plate && el && el.getAttribute && el.getAttribute("id") === "screen" && (pseudo === "::before" || pseudo === "::after")) {
      return { backgroundImage: w.styled ? PLATE_IMAGES[pseudo] : "" };
    }
    if (el === w.root) {
      return { getPropertyValue: (k) => (k === "--ov-frame" && w.styled ? "set" : k === "--os-access" && opts.collar && w.styled ? ACCESS :
        k in KEY_URLS && opts.keyPictures && w.styled ? KEY_URLS[k] : k in PART_URLS && opts.parts && w.styled ? PART_URLS[k] :
        k === "--ov-grain" && opts.grain && w.styled ? GRAIN : "") };
    }
    if (opts.layout && el.classList && el.classList.contains("ov-h")) {
      return { fontSize: small(el) ? "12px" : "16px", lineHeight: el.style.vars["--hl"] || (small(el) ? "17px" : "24px") };
    }
    return computed(el);
  };
  const ids = {};
  const lists = {};
  if (opts.sheet) {
    ids["theme-css"] = new El("link");
    ids["theme-css"].setAttribute("href", opts.sheet);
    w.sheetLink = ids["theme-css"];
  }
  if (opts.keys !== undefined) {
    ids.variants = new El("div");
    w.addKeys = (n) => { for (let k = 0; k < n; k++) { ids.variants.appendChild(new El("button")); } };
    w.addKeys(opts.keys);
  }
  if (opts.fonts) {
    const heard = {};
    w.fonts = { status: opts.fonts, heard,
      addEventListener(type, fn) { (heard[type] = heard[type] || []).push(fn); },
      removeEventListener(type, fn) { heard[type] = (heard[type] || []).filter((f) => f !== fn); } };
    w.sandbox.document.fonts = w.fonts;
    w.fontsIn = () => { w.fonts.status = "loaded"; (heard.loadingdone || []).slice().forEach((fn) => fn({ type: "loadingdone" })); };
  }
  if (opts.collar || opts.keyPictures || opts.parts || opts.grain || opts.plate) {
    w.pictures = [];
    const settled = [];                                      // [which, ok], the last settled first
    const outcome = (src) => { const s = settled.filter(([which]) => which.test(src))[0]; return s ? s[1] : undefined; };
    w.sandbox.Image = class {
      constructor() { w.pictures.push(this); this.waits = []; }
      // a thenable the scenario settles, at once for one settled already
      decode() {
        return { then: (ok, no) => { const o = outcome(this.src); if (o !== undefined) { (o ? ok : no)(); } else { this.waits.push([ok, no]); } } };
      }
    };
    const settle = (which, ok) => {
      settled.unshift([which, ok]);
      w.pictures.filter((p) => which.test(p.src)).forEach((p) => p.waits.splice(0).forEach(([yes, no]) => (ok ? yes : no)()));
    };
    w.collarIn = (ok) => settle(/\/access\.webp$/, ok);
    w.facesIn = (ok) => settle(/\/key-[\w-]+\.webp$/, ok);
    w.partsIn = (ok) => settle(/\/parts\/(?!key-|access\.)[\w-]+\.webp$/, ok);
    w.grainIn = (ok) => settle(/\/noise-grain\.png$/, ok);
    w.plateIn = (ok) => settle({ test: (src) => PLATE_URLS.indexOf(src) >= 0 }, ok);
  }
  if (opts.layout) {
    const [W, H] = size;
    const [ox, oy] = opts.origin || [0, 0];
    const at = (tag, x, y, width, height) => { const e = new El(tag); e.rect = { left: ox + x, top: oy + y, width, height }; return e; };
    const app = at("div", 19, 85, W - 38, H - 164);
    w.sandbox.document.getElementById("screen").rect = { left: ox, top: oy, width: W, height: H };
    w.sandbox.document.querySelector = (sel) => (sel === ".nm-app" ? app : null);
    const wide = W > 1000;
    const gauges = [0, 1, 2].map((i) => (wide ? at("b", W / 2 - 231.55 + 84 * i, 8, 66, 54) : at("b", 0, 0, 0, 0)));
    ids.uplink = at("span", W - 402.62, 26, 134, 32);
    ids["data-age"] = at("span", W - 195, 26, 66, 32);
    ids["uplink-dot"] = at("i", W - 426.12, 30, 24, 24);
    ids.health = wide ? at("div", 22, H - 71, W - 589, 58) : at("div", 0, 0, 0, 0);
    lists[".nm-gauge, #uplink, #data-age"] = gauges.concat([ids.uplink, ids["data-age"]]);
    lists["#health .nm-kv b"] = [0, 1, 2, 3].map((i) => (wide ? at("b", 142 + 120.75 * i, H - 48.45, 112.75, 28) : at("b", 0, 0, 0, 0)));
    lists["#uplink-dot"] = [ids["uplink-dot"]];
    const make = w.sandbox.document.createElement;
    w.sandbox.document.createElement = (t) => { const e = make(t); e.world = w; return e; };
    // the text box: its screen is the big screen's rim's padding box (the rim less 3 px a side), the box the screen less its
    // insets (.ov-h > .ov-b-scr > .ov-b-lip.ov-b-big)
    w.boxHeight = (el) => (el.classList.contains("ov-h") && el.parentNode && el.parentNode.parentNode ?
      parseFloat(el.parentNode.parentNode.style.vars.height) - 6 - 2 * (small(el) ? 10 : 14) : undefined);
  }
  const byId = w.sandbox.document.getElementById;
  w.sandbox.document.getElementById = (id) => ids[id] || byId(id);
  const hot = w.sandbox.document.querySelectorAll;
  w.sandbox.document.querySelectorAll = (sel) => (sel in lists ? lists[sel].slice() : hot(sel));
  w.ids = ids;
  w.lists = lists;
  const own = opts.own || {};
  const page = opts.page || "en";
  w.sandbox.USAGE_MONITOR_WORDS = {
    page, product: "Claude Usage Monitor", version: () => "2.4.0",
    line: (key, values) => (key in own ? { text: fill(own[key], values), lang: page } : { text: fill(EN[key], values), lang: "en" }),
    english: (key) => ({ text: EN[key], lang: "en" })
  };
  // the look's script, as app.js adds it: at once, or (opts.later) when the scenario calls w.load(), as after a switch
  w.load = () => {
    vm.runInContext(fs.readFileSync(path.join(webui, "themes", "overseer.js"), "utf8"), w.sandbox, { filename: "overseer.js" });
    w.hooks = w.sandbox.USAGE_MONITOR_THEME_FX.overseer;
  };
  if (!opts.later) { w.load(); }
  w.screen = w.sandbox.document.getElementById("screen");
  w.overlay = () => w.screen.childNodes.filter((n) => n.nodeType === 1 && n.classList.contains("ov-boot"))[0] || null;
  w.key = (key) => (w.listeners.keydown || []).slice().forEach((fn) => fn({ type: "keydown", key }));
  const find = (root, cls) => {
    const found = [];
    const walk = (n) => { if (n.nodeType === 1) { if (n.classList.contains(cls)) { found.push(n); } n.childNodes.forEach(walk); } };
    if (root) { walk(root); }
    return found;
  };
  w.find = find;
  w.box = (e) => ["left", "top", "width", "height"].map((k) => e.style.vars[k]);
  const printed = (n) => (n.nodeType === 3 ? n.nodeValue : n.classList.contains("off") ? "" : n.childNodes.map(printed).join(""));
  w.state = () => {
    const ov = w.overlay();
    const log = find(ov, "ov-r")[0];
    const rule = find(ov, "ov-h-rule")[0];
    return { up: !!ov, on: !!ov && ov.classList.contains("is-on"), leaving: !!ov && ov.classList.contains("is-leave"),
      flag: w.store["ov-boot-session"] || null, active: w.FX.boot.active, curtain: w.root.getAttribute("data-fx-boot"),
      waiting: w.screen.classList.contains("ov-wait"), caseIn: w.screen.classList.contains("ov-case-in"),
      plateIn: w.screen.classList.contains("fx-plate-in"),
      head: find(ov, "ov-h-hd").map((l) => l.textContent), printed: find(ov, "ov-h-hd").map(printed), rule: !!rule && !rule.classList.contains("off"),
      shown: find(ov, "ov-h-row").filter((r) => !r.classList.contains("off")).length / 3,
      log: log ? log.children.map((l) => [l.textContent, l.className, l.getAttribute("lang")]) : null,
      sel: find(ov, "is-sel").map((e) => e.textContent),
      lamps: ov ? find(ov, "ov-b-lamp").filter((i) => !i.classList.contains("gone")).length : null };
  };
  return w;
}
{
  const played = overseerWorld();
  played.hooks.start();
  const ov = played.overlay();
  const big = ov.children[0];
  const band = played.find(ov, "ov-b-band")[0];
  const rows = played.find(ov, "ov-h-row");
  const n = rows.length / 3;
  const built = Object.assign(played.state(), {
    curtainBefore: played.curtain, hidden: ov.getAttribute("aria-hidden"), times: [ov.style.vars["--ov-on"], ov.style.vars["--ov-fade"]],
    overlay: ov.className, parts: ov.children.map((c) => c.className), big: played.box(big), bigParts: big.children.map((c) => c.className),
    bigH: (big.children[1] && big.children[1].style.vars["--ov-h"]) || null, band: band ? played.box(band) : null,
    panel: band ? band.children.map((c) => c.className) : null,
    smallH: band && played.find(band, "ov-b-scr")[0] ? played.find(band, "ov-b-scr")[0].style.vars["--ov-h"] : null,
    labels: ["ov-b-ask", "ov-b-lbl"].map((cls) => (played.find(band, cls)[0] || { textContent: null }).textContent),
    lampClasses: played.find(ov, "ov-b-lamp").map((l) => l.className),
    rows: n, addresses: [0, n - 1, n, 2 * n - 1, 2 * n, 3 * n - 1].map((i) => (rows[i] ? rows[i].children[0].textContent : null)),
    dump: rows.map((r) => r.textContent.slice(6)), words: played.find(ov, "ov-h-w").map((e) => e.textContent),
    // each word where it stands: [column, row, place in the row's 16 characters]
    slotted: Object.fromEntries(played.find(ov, "ov-h-w").map((e) => {
      const row = rows.indexOf(e.parentNode);
      return [e.textContent, [Math.floor(row / n), row % n, e.parentNode.textContent.slice(6).indexOf(e.textContent)]];
    }))
  });
  const at = {};
  for (const t of [199, 212, 377, 380, 420, 421, 648, 649, 678, 679, 900, 1000, 1101, 1195, 1401, 1500, 1612, 1701, 2140, 2149, 2150]) {
    played.advance(t);
    at[t] = played.state();
  }
  played.advance(2160);
  const handover = played.state();
  played.advance(2480);
  const beforeRemoved = played.state();
  played.advance(2500);
  const removed = played.state();
  played.hooks.start();                                      // app.js calls start() again for a variant change
  const variantChange = played.state();
  const skips = {};
  for (const way of ["click", "Escape", "Enter", " ", "resize", "a"]) {
    const w = overseerWorld();
    w.hooks.start();
    w.advance(1000);                                         // the first guess is being typed
    const o = w.overlay();
    if (way === "click") { (o._ls.click || []).slice().forEach((fn) => fn({ type: "click" })); }
    else if (way === "resize") { w.fireWindow("resize"); }
    else { w.key(way); }
    const at = w.state();
    w.advance(1200);                                         // the second guess would have started
    const typing = w.state();
    w.advance(1000 + 330);
    const later = w.state();
    w.advance(1000 + 350);
    skips[way] = { at, typing, later, gone: w.state() };
  }
  // a resize during the fade (after a click): the covers and the big screen go at once, not 340 ms on
  const fading = overseerWorld();
  fading.hooks.start();
  fading.advance(1000);
  (fading.overlay()._ls.click || []).slice().forEach((fn) => fn({ type: "click" }));
  fading.advance(1100);
  const midFade = fading.state();
  fading.fireWindow("resize");
  const resizedInFade = { before: midFade, at: fading.state(), listening: (fading.windowListeners.resize || []).length };
  const reducedMidPlay = overseerWorld();
  reducedMidPlay.hooks.start();
  reducedMidPlay.advance(600);
  reducedMidPlay.reducedPref = true;
  reducedMidPlay.mediaListeners.forEach((fn) => fn({ matches: true }));
  const reducedLeaving = overseerWorld();
  reducedLeaving.hooks.start();
  reducedLeaving.advance(2200);
  reducedLeaving.reducedPref = true;
  reducedLeaving.mediaListeners.forEach((fn) => fn({ matches: true }));
  const themeMidPlay = overseerWorld();
  themeMidPlay.hooks.start();
  themeMidPlay.advance(600);
  themeMidPlay.root.setAttribute("data-theme", "gates");
  themeMidPlay.observers.forEach((o) => o.cb([]));
  const reduced = overseerWorld({ reducedPref: true });
  reduced.hooks.start();
  const seen = overseerWorld({ seen: true });
  seen.hooks.start();
  // #82's rescue: overseer.css failed and Nostromo's sheet stands in; the server's own link plays as ever
  const sheets = {};
  for (const [name, sheet] of [["lost", "/static/themes/nostromo.css"], ["own", "/static/themes/overseer.css"]]) {
    const w = overseerWorld({ sheet });
    w.hooks.start();
    sheets[name] = Object.assign(w.state(), { curtainBefore: w.curtain });
  }
  // a page in another language: its own list where it keeps the rules; English's, marked lang="en", where it does not
  const FR = JSON.parse(fs.readFileSync(path.join(webui, "i18n", "fr.json"), "utf8"));
  const frOwn = {};
  Object.keys(FR).filter((k) => k.indexOf("page.overseer.boot.") === 0).forEach((k) => { frOwn[k] = FR[k]; });
  const lists = {};
  const bad = {
    french: {}, long: { "page.overseer.boot.words": FR["page.overseer.boot.words"].replace("BUDGET", "BUDGETS") },
    twice: { "page.overseer.boot.words": FR["page.overseer.boot.words"].replace("QUOTAS", "BUDGET") },
    wide: { "page.overseer.boot.words": "ABCDEFGHI JKLMNOPQR STUVWXYZA BCDEFGHIJ KLMNOPQRS TUVWXYZAB CDEFGHIJK LMNOPQRST UVWXYZABC DEFGHIJKL MNOPQRSTU",
            "page.overseer.boot.answer": "MNOPQRSTU", "page.overseer.boot.guesses": "ABCDEFGHI JKLMNOPQR MNOPQRSTU" },
    codeFirst: { "page.overseer.boot.guesses": "MODÈLE MODULE MODÈLE" },
    notCode: { "page.overseer.boot.answer": "BUDGET" },
    // each of these breaks one rule alone: a guess that is no word of the list; a word with a digit; one with a junk symbol
    notWord: { "page.overseer.boot.guesses": "BUDGET MODULO MODÈLE" },
    digit: { "page.overseer.boot.words": FR["page.overseer.boot.words"].replace("QUOTAS", "QUO7AS") },
    symbol: { "page.overseer.boot.words": FR["page.overseer.boot.words"].replace("QUOTAS", "QUOT~S") },
    pseudo: { "page.overseer.boot.words": "[ŤŐĶĔŃŜ ßÛĎĞĔŤ one two]", "page.overseer.boot.answer": "[ĹÎМÎŤŜ]", "page.overseer.boot.guesses": "[ŤŐĶĔŃŜ]" },
    // French's list kept, but no line of its own: the miss and hit lines are English standing in
    englishLines: {}
  };
  for (const name of Object.keys(bad)) {
    const own = Object.assign({}, frOwn, bad[name]);
    if (name === "englishLines") { delete own["page.overseer.boot.miss"]; delete own["page.overseer.boot.hit"]; }
    const w = overseerWorld({ page: "fr", own });
    w.hooks.start();
    w.advance(2100);
    const ov = w.overlay();
    const word = (line) => { const s = line.children.filter((c) => !c.classList.contains("ov-cur"))[0]; return s ? [s.textContent, s.getAttribute("lang")] : null; };
    lists[name] = { words: w.find(ov, "ov-h-w").map((e) => [e.textContent, e.getAttribute("lang")]), log: w.state().log,
      guesses: (w.find(ov, "ov-r")[0] || { children: [] }).children.map(word),
      head: (w.find(ov, "ov-h-hd")[0] || { children: [] }).children.filter((c) => !c.classList.contains("ov-h-rule") && !c.classList.contains("ov-cur"))
        .map((c) => [c.textContent, c.getAttribute("lang"), c.getAttribute("translate")]),
      labels: ["ov-b-ask", "ov-b-lbl"].map((cls) => { const e = w.find(ov, cls)[0]; return e ? [e.textContent, e.getAttribute("lang")] : null; }) };
  }
  // every language's print ends by the first guess (900 ms) (the pseudo-locale's labels are its own, its list English's), and
  // the whole log each language's run leaves; and an English page whose rights line is 150 letters long (squeezed), a head too
  // long for 3.5 ms a step, which types faster so its print still ends by then
  const printEnd = {};
  for (const lang of ["en", "fr", "es", "tr", "pseudo", "squeezed"]) {
    const mine = {};
    if (lang === "pseudo") {
      Object.assign(mine, PSEUDO_BOOT);
    } else if (lang === "squeezed") {
      mine["page.overseer.boot.rights"] = "X".repeat(150);
    } else if (lang !== "en") {
      const CAT = JSON.parse(fs.readFileSync(path.join(webui, "i18n", lang + ".json"), "utf8"));
      Object.keys(CAT).filter((k) => k.indexOf("page.overseer.boot.") === 0).forEach((k) => { mine[k] = CAT[k]; });
    }
    const w = overseerWorld({ page: lang === "squeezed" ? "en" : lang, own: mine });
    w.hooks.start();
    let shown = null;
    for (let t = 600; t <= 900 && shown === null; t += 2) {
      w.advance(t);
      const st = w.state();
      if (st.log && st.log[st.log.length - 1][1] === "ov-r-in") { shown = t; }
    }
    const st = w.state();
    w.advance(2100);
    const end = w.state();
    printEnd[lang] = { shown, printed: st.printed, head: st.head, sel: st.sel, log: (end.log || []).map((line) => line[0]), lamps: end.lamps };
  }
  // a big screen under 550 px tall: the app's smallest page with no layout, so the mockup grid's 279 px screen
  const short = overseerWorld({ size: [704, 441] });
  short.hooks.start();
  const shortOv = short.overlay();
  const shortRows = short.find(shortOv, "ov-h-row");
  const sn = shortRows.length / 3;
  const shortBuilt = Object.assign(short.state(), {
    big: short.box(shortOv.children[0]), rows: sn,
    addresses: [0, sn - 1, sn, 2 * sn - 1, 2 * sn, 3 * sn - 1].map((i) => shortRows[i] && shortRows[i].children[0].textContent),
    dump: shortRows.map((r) => r.textContent.slice(6)), words: short.find(shortOv, "ov-h-w").map((e) => e.textContent)
  });
  const shortAt = {};
  for (const t of [550, 553, 582, 584, 1701]) {
    short.advance(t);
    shortAt[t] = short.state();
  }
  // the text box on a laid-out page (#81's review): its lines close up only as far as the type's block, so a screen too short
  // for the big type's lines takes the small type first
  const fit = {};
  for (const size of [[1184, 741], [1184, 714], [1184, 713], [1184, 521], [1184, 455], [1184, 454], [1184, 441], [704, 441]]) {
    const w = overseerWorld({ size, layout: true });
    w.hooks.start();
    const ov = w.overlay();
    const box = w.find(ov, "ov-h")[0];
    const style = w.sandbox.getComputedStyle(box);
    fit[size.join("x")] = { rows: w.find(ov, "ov-h-row").length / 3, small: box.classList.contains("is-small"),
      hl: box.style.vars["--hl"] || null, size: style.fontSize, line: style.lineHeight, room: box.clientHeight };
  }
  // where the screens stand (#81's review; option B): on a laid-out page the big screen's rim is the main screen's box (.nm-app)
  // as measured, in #screen's own coordinates (once with #screen 6 px right and 4 px down in the window), and the dump has 20 rows
  // from a rim 550 px tall (a 1184 x 714 page) and 12 below it (1184 x 713); the access panel stands in DATA HEALTH's box, or,
  // in a page 1000 px wide or less, which shows no DATA HEALTH, the same place under the big screen; and the dashboard's small
  // screens and its lamp's lens are covered, each cover in the overlay
  const placed = {};
  for (const [size, origin] of [[[1184, 741]], [[1184, 714]], [[1184, 713]], [[1440, 900]], [[1000, 741]], [[704, 441]], [[1184, 741], [6, 4]]]) {
    const w = overseerWorld({ size, layout: true, origin });
    w.hooks.start();
    const ov = w.overlay();
    placed[size.join("x") + (origin ? " at " + origin.join(",") : "")] = {
      big: w.box(ov.children[0]), rows: w.find(ov, "ov-h-row").length / 3,
      band: w.find(ov, "ov-b-band").length ? w.box(w.find(ov, "ov-b-band")[0]) : null,
      covers: ov.children.filter((c) => c.classList.contains("ov-c")).map((c) => [c.className, ...w.box(c)]),
      everyCover: w.find(ov, "ov-c").length };
  }
  // a theme just switched to (#81's review): the page is laid out by the last theme's sheet and overseer.css is on its way, so
  // the hack waits for it; the sheet comes in at 120 ms, and app.js redraws the page and asks for its entrance at once
  const switchedIn = (opts) => overseerWorld(Object.assign({ layout: true, unstyled: true, switched: true }, opts));
  const running = (w) => Object.assign(w.state(), { run: w.main.classList.contains("fx-run") });
  const sw = switchedIn();
  sw.hooks.start();
  const waiting = { start: running(sw) };
  sw.advance(120);
  sw.styled = true;
  sw.hooks.enter(sw.main, "overview");
  waiting.sheet = running(sw);
  let upAt = null;
  for (let t = 136; t <= 1000 && upAt === null; t += 16) {
    sw.advance(t);
    if (sw.overlay()) { upAt = sw.now; }
  }
  waiting.upAt = upAt;
  waiting.up = running(sw);
  sw.advance(upAt + 2140);
  waiting.beforeHandover = running(sw);
  sw.advance(upAt + 2160);
  waiting.handover = running(sw);
  // the wait ended by a theme change (the link names the next theme's sheet), by reduce motion, or by the sheet failing (#82:
  // loadThemeCss points the link at Nostromo's sheet)
  for (const how of ["theme", "reduced", "failed"]) {
    const w = switchedIn({ sheet: "/static/themes/overseer.css" });
    w.hooks.start();
    w.advance(70);
    if (how === "theme") {
      w.root.setAttribute("data-theme", "gates");
      w.sheetLink.setAttribute("href", "/static/themes/gates.css");
      w.observers.forEach((o) => o.cb([]));
    } else if (how === "reduced") {
      w.reducedPref = true;
      w.mediaListeners.forEach((fn) => fn({ matches: true }));
    } else {
      w.sheetLink.setAttribute("href", "/static/themes/nostromo.css");
      w.advance(130);                                         // the next look, 50 ms on
    }
    const at = w.state();
    w.styled = true;
    w.advance(1000);
    waiting[how] = { at, later: w.state() };
  }
  // the hand-over's timer lost (#81's review): the failsafe takes the overlay away at 2990 ms, sets the flag, and the entrance
  // that waited plays
  const lost = overseerWorld();
  lost.hooks.start();
  lost.timers = lost.timers.filter((x) => x.at !== 2150);
  lost.hooks.enter(lost.main, "overview");
  lost.advance(2980);
  const failsafe = { before: running(lost) };
  lost.advance(3000);
  failsafe.after = running(lost);
  // what the opening waits for (#81's review): a first open whose colour keys, fonts and collar come after overseer.js has
  // started. The keys come at 80 ms, the fonts at 150 (the case in: the curtain may show it), the collar is decoded at 220; the
  // entrance asked for at once parks, and the overlay goes up at the next look after the collar. (until: the first time from
  // `from` the overlay is up, looked at each frame)
  const until = (w, from, to) => { for (let t = from; t <= to; t += 16) { w.advance(t); if (w.overlay()) { return w.now; } } return null; };
  const late = overseerWorld({ layout: true, keys: 0, fonts: "loading", collar: true });
  late.hooks.start();
  const caseWait = { start: running(late), pictures: late.pictures.map((p) => p.src) };
  late.hooks.enter(late.main, "overview");
  caseWait.asked = running(late);
  late.advance(80);
  late.addKeys(5);
  late.advance(150);
  caseWait.keys = running(late);
  late.fontsIn();
  late.advance(220);
  caseWait.fonts = running(late);
  late.collarIn(true);
  caseWait.upAt = until(late, 226, 600);
  caseWait.up = running(late);
  late.advance(caseWait.upAt + 2160);
  caseWait.handover = running(late);
  caseWait.asks = late.pictures.length;
  // the keys never come (the themes list failed): the overlay goes up 600 ms on whatever is there, the case never shown dark
  const never = overseerWorld({ layout: true, keys: 0 });
  never.hooks.start();
  never.advance(560);
  caseWait.capped = { before: running(never), upAt: until(never, 576, 1200) };
  caseWait.capped.up = running(never);
  // a collar that does not decode holds nothing: the overlay goes up at the next look
  const broken = overseerWorld({ layout: true, keys: 5, collar: true });
  broken.hooks.start();
  broken.advance(30);
  broken.collarIn(false);
  caseWait.failed = { upAt: until(broken, 46, 400) };
  // the keys' pictures (#81's recheck): the themes list's buttons asked for their rings and faces only once drawn, a frame or more
  // late. Every key's pictures the sheet names on :root are asked for at the first look with the sheet in, with the collar, and
  // decoded in the same wait: the case is in (the curtain may show it) only once they are, and the overlay goes up with them.
  // Here the keys come at 80 ms, the fonts and the collar at 150, the keys' pictures at 446 (past half the wait's 600 ms, so a
  // wait that stops waiting for them early is caught: #81's second recheck's F1)
  const faces = overseerWorld({ layout: true, keys: 0, fonts: "loading", collar: true, keyPictures: true });
  faces.hooks.start();
  const keyWait = { asked: faces.pictures.map((p) => p.src), start: running(faces) };
  faces.advance(80);
  faces.addKeys(5);
  faces.advance(150);
  faces.fontsIn();
  faces.collarIn(true);
  faces.advance(446);
  keyWait.held = running(faces);
  faces.facesIn(true);
  keyWait.upAt = until(faces, 450, 700);
  keyWait.up = running(faces);
  keyWait.asks = faces.pictures.length;
  // the keys' pictures in first and the collar late: the curtain shows the case once they are, the overlay waits for the collar
  const early = overseerWorld({ layout: true, keys: 5, fonts: "loaded", collar: true, keyPictures: true });
  early.hooks.start();
  early.advance(100);
  keyWait.noFaces = running(early);
  early.facesIn(true);
  early.advance(160);
  keyWait.faces = running(early);
  early.collarIn(true);
  keyWait.collarUpAt = until(early, 176, 400);
  // a key's picture that does not decode holds nothing
  const brokenFaces = overseerWorld({ layout: true, keys: 5, collar: true, keyPictures: true });
  brokenFaces.collarIn(true);
  brokenFaces.hooks.start();
  brokenFaces.advance(30);
  brokenFaces.facesIn(false);
  keyWait.failedUpAt = until(brokenFaces, 46, 400);
  // the rest of the case's pictures (#81's second recheck): the sheet asks for them as soon as it applies, before the keys', and
  // they were trusted to come first. Every picture the sheet names on :root is asked for at the first look with the sheet in and
  // decoded in the same wait: here the keys, the fonts, the keys' pictures and the collar are in at 30 ms and the rest of the
  // case's pictures come at 446 (past half the wait, as the keys' pictures above); with them in and the collar late, the curtain
  // shows the case and the overlay waits for the collar; a part that does not decode holds nothing
  const whole = { layout: true, keys: 5, fonts: "loaded", collar: true, keyPictures: true, parts: true };
  const rest = overseerWorld(whole);
  rest.hooks.start();
  const partWait = { asked: rest.pictures.map((p) => p.src) };
  rest.advance(30);
  rest.facesIn(true);
  rest.collarIn(true);
  rest.advance(446);
  partWait.held = running(rest);
  rest.partsIn(true);
  partWait.upAt = until(rest, 450, 700);
  partWait.up = running(rest);
  partWait.asks = rest.pictures.length;
  const shown = overseerWorld(whole);
  shown.hooks.start();
  shown.advance(30);
  shown.facesIn(true);
  shown.partsIn(true);
  shown.advance(160);
  partWait.console = running(shown);
  shown.collarIn(true);
  partWait.collarUpAt = until(shown, 176, 400);
  const brokenParts = overseerWorld(whole);
  brokenParts.collarIn(true);
  brokenParts.facesIn(true);
  brokenParts.hooks.start();
  brokenParts.advance(30);
  brokenParts.partsIn(false);
  partWait.failedUpAt = until(brokenParts, 46, 400);
  // the screens' grain (the lead's call after #81's second recheck): every other picture of the case, the keys and the fonts in
  // at 30 ms and the grain at 450 ms; the curtain shows the case (the grain is drawn only on glass, which the curtain keeps dark)
  // and the overlay waits for it; a grain that does not decode holds nothing
  const grained = Object.assign({ grain: true }, whole);
  const grainy = overseerWorld(grained);
  grainy.hooks.start();
  const grainWait = { asked: grainy.pictures.map((p) => p.src) };
  grainWait.asks = grainy.pictures.length;
  grainy.advance(30);
  grainy.facesIn(true);
  grainy.partsIn(true);
  grainy.collarIn(true);
  grainy.advance(446);
  grainWait.held = running(grainy);
  grainy.grainIn(true);
  grainWait.upAt = until(grainy, 450, 700);
  grainWait.up = running(grainy);
  const brokenGrain = overseerWorld(grained);
  brokenGrain.collarIn(true);
  brokenGrain.facesIn(true);
  brokenGrain.partsIn(true);
  brokenGrain.hooks.start();
  brokenGrain.advance(30);
  brokenGrain.grainIn(false);
  grainWait.failedUpAt = until(brokenGrain, 46, 400);
  // the bare plate held (#81, the second recheck's F2): on a first open motion.js asks, at the first frame, for every picture
  // #screen's ::before and ::after draw, and #screen carries fx-plate-in once they are in. Here they come at 196 ms, the keys'
  // pictures and the collar too, and the rest of the case at 296: the bare plate shows from 196, the console from 296
  const plated = { layout: true, keys: 5, fonts: "loaded", collar: true, keyPictures: true, parts: true, plate: true };
  const pw = overseerWorld(plated);
  const plateWait = { before: running(pw) };
  pw.advance(16);
  plateWait.asked = pw.pictures.map((p) => p.src);          // motion.js's, before overseer.js starts
  pw.hooks.start();
  pw.advance(196);
  plateWait.held = running(pw);
  pw.plateIn(true);
  plateWait.at = running(pw);                               // at once, as the last of them is decoded
  pw.facesIn(true);
  pw.collarIn(true);
  pw.advance(296);
  plateWait.plate = running(pw);
  pw.partsIn(true);
  plateWait.upAt = until(pw, 300, 600);
  plateWait.up = running(pw);
  // a picture of the plate that fails holds nothing; with no Image the plate is in at the first frame; nothing is asked for
  // while another sheet stands in the look's own's place (the theme link names another sheet), and all of it at the first frame
  // once the look's own is in; the curtain going first (reduce motion at 100 ms) leaves the plate unmarked and asks for nothing
  const failing = overseerWorld(plated);
  failing.advance(16);
  failing.plateIn(false);
  plateWait.failed = running(failing);
  const imageless = overseerWorld(plated);
  delete imageless.sandbox.Image;
  imageless.advance(16);
  plateWait.noImage = running(imageless);
  const other = overseerWorld(Object.assign({ sheet: "/static/themes/overseer.css" }, plated));
  other.sheetLink.sheet = { href: "http://127.0.0.1/static/themes/nostromo.css" };
  other.advance(80);
  plateWait.otherSheet = { asked: other.pictures.length, plateIn: running(other).plateIn };
  other.sheetLink.sheet = { href: "http://127.0.0.1/static/themes/overseer.css" };
  other.advance(96);
  plateWait.ownSheet = { asked: other.pictures.length };
  const gone = overseerWorld(Object.assign({ keys: 0 }, plated));
  gone.hooks.start();
  gone.advance(100);
  gone.reducedPref = true;
  gone.mediaListeners.forEach((fn) => fn({ matches: true }));
  const goneAsked = gone.pictures.length;
  gone.plateIn(true);
  gone.advance(400);
  plateWait.released = Object.assign(running(gone), { askedAfter: gone.pictures.length - goneAsked });
  // another look's curtain holds no plate: Gates' window, drawing the same pictures, an Image to hand
  const gw = world({ theme: "gates", screen: true });
  let gatesAsked = 0;
  gw.sandbox.Image = class { constructor() { gatesAsked += 1; } decode() { return { then: () => {} }; } };
  const gatesComputed = gw.sandbox.getComputedStyle;
  gw.sandbox.getComputedStyle = (el, pseudo) => (pseudo === "::before" || pseudo === "::after" ? { backgroundImage: PLATE_IMAGES[pseudo] } : gatesComputed(el));
  gw.advance(100);
  plateWait.gates = { curtain: gw.root.getAttribute("data-fx-boot"), asked: gatesAsked,
    plateIn: gw.sandbox.document.getElementById("screen").classList.contains("fx-plate-in") };
  // a switch into the look (#81, Chris's answer 3 of 2026-12-24): the page shows Nostromo (its opening seen); app.js writes the
  // look on <html> (w.flip) and points the theme link at overseer.css, whose sheet comes 40 ms later (until then the link's sheet
  // is Nostromo's: w.sheetIn), and adds overseer.js, which comes at 60 ms and starts. Here the plate's pictures come at 96 ms,
  // the keys', the rest of the case's and the grain at 200 (the console) and the collar at 300 (the overlay)
  const SWITCH = { theme: "nostromo", store: { "nm-boot-session": "1" }, later: true, layout: true, unstyled: true,
    sheet: "/static/themes/overseer.css", keys: 5, fonts: "loaded", collar: true, keyPictures: true, parts: true, plate: true, grain: true };
  const switchTo = (opts) => {
    const w = overseerWorld(Object.assign({}, SWITCH, opts));
    w.sheetLink.sheet = { href: "http://127.0.0.1/static/themes/nostromo.css" };
    w.flip = () => { w.root.setAttribute("data-theme", "overseer"); w.observers.forEach((o) => o.cb([])); };
    w.sheetIn = () => { w.styled = true; w.sheetLink.sheet = { href: "http://127.0.0.1/static/themes/overseer.css" }; };
    w.heardNow = (extra) => Object.assign(running(w), { heard: w.heard.slice() }, extra || {});
    return w;
  };
  const begun = (opts) => {
    const w = switchTo(opts);
    w.flip();
    w.advance(40);
    w.sheetIn();
    w.advance(60);
    w.load();
    w.hooks.start();
    return w;
  };
  const sw2 = switchTo();
  sw2.flip();
  const switchIn = { flip: sw2.heardNow() };
  sw2.advance(32);
  switchIn.oldSheet = sw2.heardNow({ asked: sw2.pictures.length });     // the plate not asked for while Nostromo's sheet is in
  sw2.sheetIn();
  sw2.advance(48);
  switchIn.plateAsked = sw2.pictures.map((p) => p.src);
  sw2.advance(60);
  sw2.load();
  sw2.hooks.start();
  sw2.advance(96);
  switchIn.dark = sw2.heardNow();
  sw2.plateIn(true);
  switchIn.plate = sw2.heardNow();
  sw2.facesIn(true);
  sw2.partsIn(true);
  sw2.grainIn(true);
  sw2.advance(296);
  switchIn.console = sw2.heardNow();
  sw2.collarIn(true);
  switchIn.upAt = until(sw2, 300, 600);
  switchIn.up = sw2.heardNow();
  sw2.advance(switchIn.upAt + 2140);
  switchIn.beforeHandover = sw2.heardNow();
  sw2.advance(switchIn.upAt + 2160);
  switchIn.handover = sw2.heardNow();
  sw2.advance(switchIn.upAt + 2600);
  switchIn.end = sw2.heardNow();
  // each way out of the switch's wait with the console up (296 ms): a theme change, reduce motion, the sheet failing (#82's
  // rescue points the link at Nostromo's sheet: seen at the next look), a resize (nothing is measured yet: the console stays,
  // and the opening goes up with the collar, then a resize takes it away at once), and the wait's cap (the collar never comes)
  const switchOut = {};
  for (const how of ["theme", "reduced", "failed", "resize", "capped"]) {
    const w = begun();
    w.plateIn(true);
    w.facesIn(true);
    w.partsIn(true);
    w.grainIn(true);
    w.advance(296);
    const before = w.heardNow();
    if (how === "theme") {
      w.root.setAttribute("data-theme", "gates");
      w.sheetLink.setAttribute("href", "/static/themes/gates.css");
      w.observers.forEach((o) => o.cb([]));
    } else if (how === "reduced") {
      w.reducedPref = true;
      w.mediaListeners.forEach((fn) => fn({ matches: true }));
    } else if (how === "failed") {
      w.sheetLink.setAttribute("href", "/static/themes/nostromo.css");
      w.advance(360);                                         // the next look
    } else if (how === "resize") {
      w.fireWindow("resize");
    }
    const at = w.heardNow({ t: w.now });
    let upAt = null;
    let cut = null;
    let shown = null;
    if (how === "resize") {
      w.collarIn(true);
      upAt = until(w, w.now + 16, 800);
      shown = w.heardNow();
      w.advance(upAt + 100);
      w.fireWindow("resize");
      cut = w.heardNow({ t: w.now });
    } else if (how === "capped") {
      upAt = until(w, w.now + 16, 1400);
    } else {
      w.collarIn(true);
    }
    const up = w.heardNow();
    w.advance(5000);
    switchOut[how] = { before, at, upAt, shown, up, cut, end: w.heardNow() };
  }
  // a switch away before the look's script has come (30 ms): motion.js takes the curtain it raised away at once
  const away = switchTo();
  away.flip();
  away.advance(30);
  away.root.setAttribute("data-theme", "gates");
  away.observers.forEach((o) => o.cb([]));
  const switchAway = { at: away.heardNow({ t: away.now }) };
  away.advance(4000);
  switchAway.later = away.heardNow();
  // reduce motion switched on (20 ms), or the sheet failing (30 ms: #82's rescue points the link at Nostromo's sheet), after a
  // switch and before the look's script has come (300 ms): the curtain stays, as a first open's does, and goes in the step the
  // script comes, which sets the flag; the page hears mon:boot-done once, then. A script that never comes leaves the curtain
  // to its failsafe, 3.5 s after the switch
  const switchEarly = {};
  for (const how of ["reduced", "failed"]) {
    const w = switchTo();
    w.flip();
    if (how === "reduced") {
      w.advance(20);
      w.reducedPref = true;
      w.mediaListeners.forEach((fn) => fn({ matches: true }));
    } else {
      w.advance(30);
      w.sheetLink.setAttribute("href", "/static/themes/nostromo.css");
    }
    const at = w.heardNow({ t: w.now });
    w.advance(40);
    if (how === "reduced") { w.sheetIn(); }                   // (the failed sheet's place holds Nostromo's)
    w.advance(299);
    const before = w.heardNow({ t: w.now });
    w.advance(300);
    w.load();
    w.hooks.start();
    const came = w.heardNow({ t: w.now });
    w.advance(4000);
    switchEarly[how] = { at, before, came, end: w.heardNow() };
  }
  const scriptless = switchTo();
  scriptless.flip();
  scriptless.advance(40);
  scriptless.sheetIn();
  scriptless.plateIn(true);
  scriptless.advance(3490);
  switchEarly.noScript = { before: scriptless.heardNow({ t: scriptless.now }) };
  scriptless.advance(3510);
  switchEarly.noScript.after = scriptless.heardNow({ t: scriptless.now });
  // a switch away before the look's script has come, and back once it has (#81's review of Chris's answer 3): the script comes at
  // 60 ms while Nostromo is shown, so app.js starts nothing; at 500 the switch back, as app.js makes it in one task (the look on
  // <html>, the link pointed at overseer.css, the script found loaded and started: its one check made and its wait on), heard by
  // motion.js in the microtask after it. The sheet comes at 540, the plate's pictures at 572, the rest of the case at 572 too, the
  // collar at 620: the overlay goes up at the next look. Every 16 ms step from the switch back to the overlay is read (bare: one
  // with the look on <html>, no curtain and no overlay)
  const bareTo = (w, to, bare) => {
    while (w.now < to) {
      w.advance(Math.min(to, w.now + 16));
      const s = w.state();
      if (w.root.getAttribute("data-theme") === "overseer" && !s.curtain && !s.up) { bare.push(w.now); }
    }
  };
  const pendingOf = (w) => (typeof w.hooks.pending === "function" ? w.hooks.pending() : null);   // the script's own say
  const back = switchTo();
  back.flip();
  back.advance(20);
  back.root.setAttribute("data-theme", "nostromo");
  back.sheetLink.setAttribute("href", "/static/themes/nostromo.css");
  back.observers.forEach((o) => o.cb([]));
  const switchBack = { away: back.heardNow({ t: back.now }) };
  back.advance(60);
  back.load();                                                  // app.js's onload: another look is shown, so no start()
  switchBack.loaded = back.heardNow({ registered: !!back.hooks, pending: pendingOf(back) });
  back.advance(500);
  back.root.setAttribute("data-theme", "overseer");
  back.sheetLink.setAttribute("href", "/static/themes/overseer.css");
  back.hooks.start();
  switchBack.started = back.heardNow({ pending: pendingOf(back) });
  back.observers.forEach((o) => o.cb([]));
  switchBack.back = back.heardNow({ t: back.now });
  const backBare = [];
  bareTo(back, 540, backBare);
  switchBack.oldSheet = back.heardNow({ asked: back.pictures.length });
  back.sheetIn();
  bareTo(back, 572, backBare);
  switchBack.dark = back.heardNow();
  back.plateIn(true);
  switchBack.plate = back.heardNow();
  back.facesIn(true);
  back.partsIn(true);
  back.grainIn(true);
  bareTo(back, 620, backBare);
  switchBack.console = back.heardNow();
  back.collarIn(true);
  switchBack.upAt = null;
  while (switchBack.upAt === null && back.now < 1000) {
    bareTo(back, back.now + 16, backBare);
    if (back.overlay()) { switchBack.upAt = back.now; }
  }
  switchBack.bare = backBare;
  switchBack.up = back.heardNow();
  switchBack.pendingUp = pendingOf(back);
  back.advance(switchBack.upAt + 2600);
  switchBack.end = back.heardNow();
  // the script loaded and never started when motion.js hears of a switch (an order app.js does not make: the script's own say
  // decides): its one check is still to be made, so the curtain goes up, and the script, started then, takes it over
  const unstarted = switchTo({ later: false });
  unstarted.flip();
  switchBack.unstarted = unstarted.heardNow({ pending: pendingOf(unstarted) });
  unstarted.hooks.start();
  unstarted.advance(40);
  unstarted.sheetIn();
  unstarted.advance(60);
  unstarted.plateIn(true);
  unstarted.facesIn(true);
  unstarted.partsIn(true);
  unstarted.grainIn(true);
  unstarted.collarIn(true);
  switchBack.unstartedUpAt = until(unstarted, 76, 400);
  switchBack.unstartedUp = unstarted.heardNow();
  // no curtain on a switch: the look's opening seen this session; reduce motion on; its script loaded and its one check made (a
  // switch in, its wait ended by a switch away at 100 ms, then back at 200: app.js starts the script with the switch, which plays
  // nothing, the builder's question 2); the same look written again (app.js, with each new state) after a first open's curtain
  // went; a switch to Gates
  const noCurtain = {};
  for (const [name, opts] of [["seen", { store: { "nm-boot-session": "1", "ov-boot-session": "1" } }], ["reduced", { reducedPref: true }]]) {
    const w = switchTo(opts);
    w.flip();
    noCurtain[name] = { curtain: w.root.getAttribute("data-fx-boot"), heard: w.heard.slice() };
  }
  const decided = begun();
  decided.advance(100);
  decided.root.setAttribute("data-theme", "nostromo");
  decided.sheetLink.setAttribute("href", "/static/themes/nostromo.css");
  decided.observers.forEach((o) => o.cb([]));
  decided.advance(200);
  decided.root.setAttribute("data-theme", "overseer");
  decided.sheetLink.setAttribute("href", "/static/themes/overseer.css");
  decided.hooks.start();
  decided.observers.forEach((o) => o.cb([]));
  noCurtain.decided = { curtain: decided.root.getAttribute("data-fx-boot"), heard: decided.heard.slice(), pending: pendingOf(decided) };
  decided.advance(1500);
  noCurtain.decided.later = { up: !!decided.overlay(), curtain: decided.root.getAttribute("data-fx-boot"), heard: decided.heard.slice() };
  const again = overseerWorld({});
  again.FX.boot.release();
  again.root.setAttribute("data-theme", "overseer");
  again.observers.forEach((o) => o.cb([]));
  noCurtain.again = { curtain: again.root.getAttribute("data-fx-boot") };
  const toGates = world({ theme: "nostromo", screen: true, store: { "nm-boot-session": "1" } });
  toGates.root.setAttribute("data-theme", "gates");
  toGates.observers.forEach((o) => o.cb([]));
  noCurtain.gates = { curtain: toGates.root.getAttribute("data-fx-boot") };
  // an opening given up while it waits on a first open (#81's recheck): the curtain up, the keys not in (or the keys in and the
  // collar not: ov-case-in on); reduce motion is switched on, or another theme takes the page, at 120 ms. The curtain goes at
  // once, no overlay ever goes up and the page hears mon:boot-done once, then
  const abandoned = {};
  for (const how of ["reduced", "theme", "caseIn"]) {
    const w = overseerWorld(how === "caseIn" ? { layout: true, keys: 5, collar: true } : { layout: true, keys: 0 });
    w.hooks.start();
    w.advance(120);
    const before = Object.assign(running(w), { heard: w.heard.slice() });
    if (how === "theme") {
      w.root.setAttribute("data-theme", "gates");
      w.observers.forEach((o) => o.cb([]));
    } else {
      w.reducedPref = true;
      w.mediaListeners.forEach((fn) => fn({ matches: true }));
    }
    const at = Object.assign(running(w), { heard: w.heard.slice() });
    if (how === "caseIn") { w.collarIn(true); } else { w.addKeys(5); }
    w.advance(4000);
    abandoned[how] = { before, at, later: Object.assign(running(w), { heard: w.heard.slice() }) };
  }
  // a first state slow to come (#81's recheck): overseer.js starts 3 s after the page opened, the keys not in, so its wait
  // straddles the 3.5 s at which motion.js lifts any curtain; the wait moves that failsafe to a second past its 600 ms (hold), so
  // the curtain stays up until the overlay takes it away. A wait whose looks stop leaves the curtain to the failsafe then; a
  // wait that starts at once leaves it at 3.5 s
  const lateStart = {};
  const slow = overseerWorld({ layout: true, keys: 0 });
  slow.advance(3000);
  slow.hooks.start();
  slow.advance(3520);
  lateStart.held = running(slow);
  slow.addKeys(5);
  lateStart.upAt = until(slow, 3536, 3800);
  lateStart.up = running(slow);
  const stuck = overseerWorld({ layout: true, keys: 0 });
  stuck.advance(3000);
  stuck.hooks.start();
  stuck.timers = stuck.timers.filter((x) => x.at !== 3050);  // its next look never comes
  stuck.advance(4590);
  lateStart.stuck = { before: running(stuck) };
  stuck.advance(4610);
  lateStart.stuck.after = running(stuck);
  const quick = overseerWorld({ layout: true, keys: 0 });
  quick.hooks.start();
  quick.timers = quick.timers.filter((x) => x.at !== 50);
  quick.advance(3490);
  lateStart.quick = { before: running(quick) };
  quick.advance(3510);
  lateStart.quick.after = running(quick);
  // a font that comes in while the overlay is up (past the wait, or asked for late) moves what is under the covers: LINK and its
  // lamp 5 px to the right, a gauge 2.9 px; the covers, the big screen and the panel are placed again from the page as it is
  // then (each cover made anew: as many as before), and the overlay stops listening when it goes
  const moved = overseerWorld({ layout: true, fonts: "loaded" });
  moved.hooks.start();
  const covers = (w) => w.overlay().children.filter((c) => c.classList.contains("ov-c")).map((c) => [c.className, ...w.box(c)]);
  const follow = { before: covers(moved), listening: (moved.fonts.heard.loadingdone || []).length };
  [moved.ids.uplink, moved.ids["uplink-dot"]].forEach((e) => { e.rect.left += 5; });
  moved.lists[".nm-gauge, #uplink, #data-age"][0].rect.left += 2.9;
  moved.advance(500);
  follow.unheard = covers(moved);
  moved.fontsIn();
  follow.after = covers(moved);
  follow.every = moved.find(moved.overlay(), "ov-c").length;
  moved.advance(2600);
  follow.gone = { up: !!moved.overlay(), listening: (moved.fonts.heard.loadingdone || []).length };
  out.overseerBoot = {
    built, at, handover, beforeRemoved, removed, variantChange, skips, resizedInFade, lists, printEnd, sheets,
    reducedMidPlay: reducedMidPlay.state(), reducedLeaving: reducedLeaving.state(), themeMidPlay: themeMidPlay.state(),
    reduced: Object.assign(reduced.state(), { curtainBefore: reduced.curtain }),
    seen: Object.assign(seen.state(), { curtainBefore: seen.curtain }),
    short: { built: shortBuilt, at: shortAt }, fit, placed, waiting, failsafe, caseWait, follow, keyWait, partWait, grainWait,
    plateWait, switchIn, switchOut, switchAway, switchEarly, switchBack, noCurtain, abandoned, lateStart
  };
}

// a number that changes in place (#129): app.js fills a card in place, marks each figure whose text changed data-fresh and
// hands the card to the look's arrive(card, info). Overseer's gives it to the engine first (FX.noticeCard: here a placeholder
// that got its figure lands, #81), then fades in each fresh number of its list. The card's figures, as app.js draws them:
// [name, the element's path in the card (tag.class), marked data-fresh, still a placeholder (data-pending)]
const IN_PLACE_FIGURES = [
  ["big", ["div.nm-big"], true],
  ["same", ["div.nm-big"], false],                                         // it shows what it showed
  ["stat", ["div.nm-stats", "div.nm-stat", "div.nm-stat-v"], true],
  ["mix", ["div.nm-mix", "div.nm-mrow", "span.v"], true],
  ["kv", ["div.nm-kv-grid", "div.nm-kv", "b"], true],
  ["compare", ["div.nm-compare", "div.nm-cmp-body", "div.nm-cmp-n"], true], // History's comparison: the sheet fades it as it turns
  ["facts", ["div.nm-facts", "span"], true],                               // lines of words, which just appear
  ["story", ["p.nm-story"], true],
  ["sub", ["div.nm-stats", "div.nm-stat", "div.nm-stat-s"], true],
  ["pending", ["div.nm-big"], true, true],                                 // a placeholder is not a number yet
  ["arriving", ["div.nm-big"], true]                                       // it was a placeholder at the engine's last look
];
function inPlaceWorld(opts) {
  const w = overseerWorld(Object.assign({ seen: true }, opts));
  w.hooks.start();                                                         // the opening was seen: the page at once
  const card = new El("section");
  card.className = "nm-card";
  card.setAttribute("data-card", "limit-session");
  w.main.appendChild(card);
  w.els = {};
  IN_PLACE_FIGURES.forEach(([name, path, fresh, pending]) => {
    let parent = card;
    path.forEach((spec) => {
      const [tag, ...cls] = spec.split(".");
      const el = new El(tag);
      el.className = cls.join(" ");
      parent.appendChild(el);
      parent = el;
    });
    parent.appendChild(new TextNode("62%"));
    if (fresh) { parent.setAttribute("data-fresh", ""); }
    if (pending) { parent.setAttribute("data-pending", ""); }
    w.els[name] = parent;
  });
  // the card answers a query from its own elements, as a page does (El.matches reads ".a", "tag" and ".a ... tag")
  const inside = [];
  const walk = (n) => n.children.forEach((c) => { inside.push(c); walk(c); });
  walk(card);
  card.querySelectorAll = (sel) => inside.filter((el) => el.matches(sel));
  // the arriving figure is one of the page's number slots, a placeholder when the engine last looked: app.js has filled it
  const arriving = w.els.arriving;
  arriving.setAttribute("data-pending", "");
  arriving.closest = (sel) => (sel === "[data-pending], .is-pending" && arriving.hasAttribute("data-pending") ? arriving : null);
  w.main._lists[".nm-big, .nm-stat-v, .nm-mrow .v, .nm-kv-grid .nm-kv b, .nm-cmp-n"] = [arriving];
  w.FX.scan();
  arriving.removeAttribute("data-pending");
  w.notices = 0;                                                           // how often the card went to the engine
  const notice = w.FX.noticeCard;
  w.FX.noticeCard = () => { w.notices += 1; notice(); };
  w.card = card;
  return w;
}
{
  const landed = (w) => Object.keys(w.els).filter((name) => w.els[name].classList.contains("fx-land"));
  // the hook as app.js calls it, then what wears .fx-land at once, 176 ms on (the last frame before LAND_MS) and 208 ms on
  const run = (opts, setup) => {
    const w = inPlaceWorld(opts);
    if (setup) { setup(w); }
    const t0 = w.now;
    w.hooks.arrive(w.card, { page: "overview", card: "limit-session", first: false, fresh: 10, entering: false, reduced: false });
    const at = landed(w);
    w.advance(t0 + 176);
    const held = landed(w);
    w.advance(t0 + 208);
    return { notices: w.notices, at, held, after: landed(w), jobs: w.FX.jobs.count() };
  };
  out.overseerInPlace = {
    moving: run({}),
    setting: run({}, (w) => w.root.setAttribute("data-reduce-motion", "1")),
    preference: run({ reducedPref: true }),
    hidden: run({}, (w) => { w.sandbox.document.visibilityState = "hidden"; }),
    elsewhere: run({}, (w) => w.root.setAttribute("data-theme", "gates")),
    // Efficiency's pipeline card while the monitor reads its transcripts (#129: app.js marks it data-ingesting)
    ingesting: run({}, (w) => { w.card.setAttribute("data-card", "pipeline"); w.card.setAttribute("data-ingesting", ""); })
  };
  // a page switch or a theme change: the entrance's cancel(main) ends a fade that is still on, as it ends an arrival's
  const cut = inPlaceWorld();
  cut.hooks.arrive(cut.card, {});
  const before = landed(cut);
  cut.hooks.cancel(cut.main);
  out.overseerInPlace.cancelled = { before, after: landed(cut), jobs: cut.FX.jobs.count() };
}

// hover: once per entry of the pointer (data-fx-hot while it is on the target, data-fx-play for the one-shots)
function hoverWorld(opts) {
  const w = world(opts);
  const card = new El("section");
  card.className = "nm-card";
  card.rect = { left: 100, top: 100, right: 300, bottom: 200 };
  const bar = new El("div");
  bar.className = "nm-cells";
  card.appendChild(bar);
  w.main.appendChild(card);
  w.hovering.push(card);
  w.card = card;
  w.bar = bar;
  w.plays = [];                                // when data-fx-play was put on the card
  const set = card.setAttribute.bind(card);
  card.setAttribute = (k, v) => { if (k === "data-fx-play") { w.plays.push(w.now); } set(k, v); };
  w.FX.watch(w.main);
  return w;
}
const marks = (el) => ({ hot: el.hasAttribute("data-fx-hot"), play: el.hasAttribute("data-fx-play") });
const HIGH = { left: 100, top: 98, right: 300, bottom: 198 };      // the card moved up 2 px (a lift, a jitter, a settle)
const HOME = { left: 100, top: 100, right: 300, bottom: 200 };

// one listener of each kind, however often the page is watched; an entry sets both marks, a child's entry sets none, the
// one-shot ends by itself and the card stays hot
{
  const w = hoverWorld();
  const listening = {
    enter: (w.listeners.pointerenter || []).length, leave: (w.listeners.pointerleave || []).length,
    move: (w.listeners.pointermove || []).length, blur: (w.windowListeners.blur || []).length
  };
  w.FX.watch(w.main);
  const again = { enter: (w.listeners.pointerenter || []).length, move: (w.listeners.pointermove || []).length };
  w.fire("pointerenter", w.card, 150, 150);
  const entered = marks(w.card);
  w.fire("pointerenter", w.bar, 150, 150);                  // a child coming under the pointer is not an entry
  const child = marks(w.bar);
  w.fire("pointerenter", w.card, 150, 150);                 // the card entered again while it is hot and playing: nothing new
  w.advance(330);
  out.hoverEntry = { listening, again, entered, child, settled: marks(w.card), plays: w.plays.length };
}

// the loop: the card moves off a pointer that rests at its edge and comes back, over and over; the pointer never moved
{
  const w = hoverWorld();
  w.fire("pointerenter", w.card, 150, 199);                 // 1 px inside the bottom edge
  const hot = [];
  for (let i = 0; i < 30; i++) {
    w.advance(w.now + 16);
    w.card.rect = HIGH;                                     // it moved off the pointer: the browser says the pointer left
    w.fire("pointerleave", w.card, 150, 199);
    hot.push(marks(w.card).hot);
    w.advance(w.now + 16);
    w.card.rect = HOME;                                     // and it came back: the browser says the pointer entered
    w.fire("pointerenter", w.card, 150, 199);
    hot.push(marks(w.card).hot);
  }
  w.advance(w.now + 1000);
  out.hoverLoop = { plays: w.plays.length, alwaysHot: hot.every((x) => x === true), after: marks(w.card) };
}

// the pointer really leaves: the mark goes at once, a quick return does not replay, a return after the cool-down does
{
  const w = hoverWorld();
  w.fire("pointerenter", w.card, 150, 150);
  w.advance(330);
  w.fire("pointerleave", w.card, 450, 150);                 // 150 px from the card: gone
  const left = marks(w.card);
  w.advance(w.now + 100);
  w.fire("pointerenter", w.card, 150, 150);                 // 100 ms later: inside the cool-down
  const quick = marks(w.card);
  const playsAfterQuick = w.plays.length;
  w.fire("pointerleave", w.card, 450, 150);
  w.advance(w.now + 450);
  w.fire("pointerenter", w.card, 150, 150);                 // 450 ms after leaving: a new entry
  const real = marks(w.card);
  const playsAfterReal = w.plays.length;
  w.advance(w.now + 330);
  w.fire("pointerleave", w.card, 150, 230);                 // 30 px under the card
  w.advance(w.now + 450);
  w.fire("pointerenter", w.card, 150, 150);
  out.hoverRearm = { left, quick, playsAfterQuick, real, playsAfterReal, playsAfterThird: w.plays.length, third: marks(w.card) };
}

// a card that moved off a resting pointer stays hot until the pointer is more than 4 px from where the card is now
{
  const w = hoverWorld();
  w.fire("pointerenter", w.card, 150, 199);
  w.advance(330);
  w.card.rect = HIGH;
  w.fire("pointerleave", w.card, 150, 199);                 // 1 px under the moved card
  const resting = marks(w.card).hot;
  w.fire("pointermove", w.main, 150, 201);                  // 3 px under it: still the same rest
  const nudged = marks(w.card).hot;
  w.fire("pointermove", w.main, 150, 205);                  // 7 px under it: the pointer is away
  const away = marks(w.card).hot;
  w.advance(w.now + 100);
  w.card.rect = HOME;
  w.fire("pointerenter", w.card, 150, 150);                 // inside the cool-down
  const quick = marks(w.card);
  out.hoverHold = { resting, nudged, away, quick, plays: w.plays.length };
}

// something else took the mark off a card the pointer never left: the browser's next pointerenter is not a new entry
{
  const w = hoverWorld();
  w.fire("pointerenter", w.card, 150, 150);
  w.advance(330);
  w.card.removeAttribute("data-fx-hot");
  w.fire("pointerenter", w.card, 150, 150);
  out.hoverStray = { plays: w.plays.length, marks: marks(w.card) };
}

// a held card that a redraw removed from the page is let go of at the next move
{
  const w = hoverWorld();
  w.fire("pointerenter", w.card, 150, 199);
  w.card.rect = HIGH;
  w.fire("pointerleave", w.card, 150, 199);
  const held = marks(w.card).hot;
  w.card.gone = true;
  w.fire("pointermove", w.main, 150, 199);
  out.hoverGone = { held, after: marks(w.card).hot };
}

// who plays and who does not: the entrance, a redraw under a resting pointer, reduced motion, a hidden page, a touch, a menu link
{
  const found = {};
  const entry = (name, setup, who) => {
    const w = hoverWorld();
    const nav = new El("nav");
    nav.className = "nm-menu";
    const link = new El("a");
    nav.appendChild(link);
    w.root.appendChild(nav);
    w.hovering.push(link);
    const other = new El("p");
    w.main.appendChild(other);
    setup(w);
    const target = who === "link" ? link : who === "other" ? other : w.card;
    w.fire("pointerenter", target, 150, 150, who === "touch" ? { pointerType: "touch" } : {});
    found[name] = marks(target);
    return w;
  };
  entry("plain", () => {});
  entry("entering", (w) => w.main.classList.add("fx-run"));
  entry("quiet", (w) => w.main.classList.add("fx-quiet"));
  entry("reduced", (w) => w.root.setAttribute("data-reduce-motion", "1"));
  entry("hidden", (w) => { w.sandbox.document.visibilityState = "hidden"; });
  entry("touch", () => {}, "touch");
  entry("menuWhileEntering", (w) => w.main.classList.add("fx-run"), "link");
  entry("notATarget", () => {}, "other");
  const quiet = entry("quietThenMove", (w) => w.main.classList.add("fx-quiet"));
  quiet.main.classList.remove("fx-quiet");                  // the pointer moved: the quiet page wakes
  quiet.fire("pointermove", quiet.card, 151, 150);
  found.quietThenMove = marks(quiet.card);
  out.hoverWho = found;
}

// the pointer leaves the window, the window loses focus, the page is hidden: nothing stays lit
{
  const w = hoverWorld();
  const stat = new El("div");
  stat.className = "nm-stat";
  stat.rect = { left: 400, top: 100, right: 500, bottom: 160 };
  w.main.appendChild(stat);
  w.hovering.push(stat);
  w.fire("pointerenter", w.card, 150, 150);
  w.fire("pointerenter", stat, 450, 150);
  const both = [marks(w.card).hot, marks(stat).hot];
  w.fire("pointerleave", w.root, 0, 0);
  const afterWindowLeave = [marks(w.card).hot, marks(stat).hot];
  w.advance(w.now + 450);
  w.fire("pointerenter", w.card, 150, 150);
  w.fireWindow("blur");
  const afterBlur = marks(w.card).hot;
  w.advance(w.now + 450);
  w.fire("pointerenter", stat, 450, 150);
  w.sandbox.document.visibilityState = "hidden";
  w.fire("visibilitychange", w.sandbox.document);
  out.hoverWindow = { both, afterWindowLeave, afterBlur, afterHidden: marks(stat).hot };
}

// a running update on Settings (#58): the bar of a download whose size is not known yet is a placeholder (data-pending),
// which the engine marks for the theme as it marks any other; when the size comes, the theme's arrival plays, only with motion
function updateBarWorld(opts) {
  const w = world(opts);
  const dir = w.FX.director({
    id: "gates", c0: 30, step: 30, total: 940, landMs: 700, barMs: 520, ghost: false, defer: false, card: [],
    fallback: { at: 70, dur: 500 }, make: () => null
  });
  w.pends = [];
  w.arrivals = [];
  dir.pend = (el, kind) => { w.pends.push(kind); };
  dir.arrive = (list) => { w.arrivals.push(list.map((s) => s.kind + ":" + s.key)); };
  const card = new El("section");
  card.className = "nm-card";
  card.setAttribute("data-card", "system");
  const block = new El("div");
  block.className = "nm-uprog";
  const bar = new El("div");
  bar.className = "nm-cells";
  bar.setAttribute("data-pending", "");
  block.appendChild(bar);
  card.appendChild(block);
  w.main.appendChild(card);
  bar.closest = (sel) => (sel === "[data-pending], .is-pending" ? (bar.hasAttribute("data-pending") ? bar : null) :
    /\.nm-card/.test(sel) ? card : null);
  w.main._lists[".nm-cells, .nm-ratio"] = [bar];
  const before = w.observers.length;
  w.FX.watch(w.main);
  w.landed = () => {                           // app.js takes the mark off when the size comes; the observer hears it
    bar.removeAttribute("data-pending");
    w.observers[before].cb([{ type: "attributes", target: bar, attributeName: "data-pending" }]);
  };
  w.bar = bar;
  return w;
}

async function updateBar() {
  const turn = () => new Promise((resolve) => setImmediate(resolve));
  const run = async (opts, reduce) => {
    const w = updateBarWorld(opts);
    if (reduce) { w.root.setAttribute("data-reduce-motion", "1"); }
    await turn();
    const marked = w.bar.getAttribute("data-fx-pend");
    w.landed();
    await turn();
    return { pends: w.pends, marked, arrivals: w.arrivals, markAfter: w.bar.getAttribute("data-fx-pend") };
  };
  out.updateBar = { moving: await run({}, false), reducedBySetting: await run({}, true), reducedByPreference: await run({ reducedPref: true }, false) };
}

updateBar().then(() => console.log(JSON.stringify(out)), (error) => { console.error(error && error.stack ? error.stack : String(error)); process.exit(1); });
"""


def node_binary() -> str:
    """The node executable. A machine without it skips these tests; CI (CI=true) fails instead, since a skipped
    script test is exactly how a broken script once shipped green. The plain run never gets here, as in test_webui.py
    (#135): a test that starts node is ui_only, so one that reaches this without USAGE_MONITOR_UI_TESTS=1 lacks the mark,
    and fails before node starts (test_every_test_that_starts_node_is_gated_once finds it in the source too)."""
    if not UI_TESTS:
        pytest.fail("this test starts node, which the plain run never does: give it @ui_only (USAGE_MONITOR_UI_TESTS=1)")
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is not installed on this CI runner, so the motion engine cannot be tested")
        pytest.skip("node is not installed")
    return node


@pytest.fixture(scope="module")
def engine(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """What running motion.js on the fake DOM found out (one node run for the module). The pseudo-locale's Overseer boot words
    go in a file beside the script: usage_monitor.i18n makes them, and no file of the page holds them."""
    folder = Path(tmp_path_factory.mktemp("motion"))
    script = folder / "motion_checks.js"
    script.write_text(MOTION_CHECKS_JS, encoding="utf-8")
    pseudo = folder / "pseudo_boot.json"
    pseudo.write_text(json.dumps({key: text for key, text in i18n.load_catalog(i18n.PSEUDO).own().items()
                                  if key.startswith("page.overseer.boot.")}), encoding="utf-8")
    run = subprocess.run([node_binary(), str(script), str(WEBUI), str(pseudo)], capture_output=True, text=True, timeout=60,
                         check=False, encoding="utf-8", creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


THEME_SCRIPTS_JS = Path(__file__).resolve().parent / "theme_scripts_checks.js"


@pytest.fixture(scope="module")
def theme_scripts() -> dict[str, Any]:
    """What tests/theme_scripts_checks.js found out by running each theme script with no motion.js (one node run)."""
    run = subprocess.run([node_binary(), str(THEME_SCRIPTS_JS), str(WEBUI)], capture_output=True, text=True, timeout=60,
                         check=False, encoding="utf-8", creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


@ui_only
@pytest.mark.parametrize("theme_id", SCRIPT_IDS)
def test_a_theme_script_runs_without_the_engine(theme_scripts: dict[str, Any], theme_id: str) -> None:
    """The page is complete and still without motion.js, so a theme script may use the engine only behind `if (FX)`. Run with
    no window.USAGE_MONITOR_FX it has to load, register its start hook and nothing else (the motion hooks exist only with an engine), and
    start() (twice, as app.js calls it), the frames and timers it leaves behind, being switched off and on again and a
    reduced-motion preference must not throw. A later unguarded `FX.x()` took the whole theme script down and a test that read
    the source for `var FX = window.USAGE_MONITOR_FX || null;` stayed green."""
    found = theme_scripts[theme_id]
    assert found["engine"] == "undefined", "the scenario must run with no engine"
    assert found["loaded"] is True and found["error"] is None, found["error"]
    assert found["startIsFunction"] is True and found["hooks"] == ["start"]
    for scenario in (found, found["reduced"]):
        assert scenario["start"] is None and scenario["restart"] is None, scenario
        assert scenario["settled"] is True and scenario["thrown"] == [], scenario
    assert found["themeSwitch"]["thrown"] == [], found["themeSwitch"]


@ui_only
def test_the_nostromo_boot_finishes_and_flags_the_session_with_no_engine_to_tell_it_the_page_is_ready(theme_scripts: dict[str, Any]) -> None:
    boot = theme_scripts["nostromoBoot"]
    assert boot["thrown"] == [] and boot["settled"] is True
    assert boot["flagged"] is True and boot["overlayHidden"] is True        # the log typed itself, the overlay left and the flag is set
    assert boot["typed"].upper() == NOSTROMO_LOG                             # the catalog's words, in natural case (#101)
    seen = theme_scripts["nostromoSeen"]
    assert seen["thrown"] == [] and seen["overlayHidden"] is True           # a second visit in the session shows no boot
    bare = theme_scripts["nostromoBootNoWords"]                             # no words from app.js: an empty log, and it still ends
    assert bare["thrown"] == [] and bare["settled"] is True and bare["flagged"] is True and bare["overlayHidden"] is True
    assert bare["typed"] == ""


@ui_only
def test_the_night_city_nav_decoration_is_added_once_and_goes_with_the_theme_with_no_engine(theme_scripts: dict[str, Any]) -> None:
    deco = theme_scripts["nightCityDecoration"]
    assert deco["thrown"] == []
    assert (deco["added"], deco["afterOff"], deco["afterOn"]) == (1, 0, 1)    # start() ran twice and made one; the theme left; it came back
    assert deco["hiddenAtFirst"] == "none"                                    # a theme that does not know it never shows it


@ui_only
def test_the_starbase_opening_needs_the_engine_and_plays_nothing_without_it(theme_scripts: dict[str, Any]) -> None:
    """#68: the opening hands the page over through FX.boot, so with no motion.js starbase.js puts no overlay in the window and
    keeps no flag, whether start() runs twice or three times or the theme leaves and comes back."""
    assert theme_scripts["starbaseNoEngine"] == {"overlays": 0, "flags": [], "observers": 1, "thrown": []}


@ui_only
def test_the_overseer_opening_needs_the_engine_and_plays_nothing_without_it(theme_scripts: dict[str, Any]) -> None:
    """#81: the hack hands the page over through FX.boot, so with no motion.js overseer.js puts no overlay in the window and
    keeps no flag, through start() run again and the theme leaving and coming back, and nothing throws."""
    assert theme_scripts["overseerNoEngine"] == {"overlays": 0, "flags": [], "observers": 1, "thrown": []}


PAGE_WORDS_JS = Path(__file__).resolve().parent / "page_words.js"


@pytest.fixture(scope="module")
def in_place() -> dict[str, Any]:
    """What tests/page_words.js --in-place found on the real page (one node run for the module, the inputs' TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--in-place"], capture_output=True, text=True, timeout=300,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    found = json.loads(run.stdout)
    assert found["problems"] == []
    return found


@ui_only
def test_on_the_real_page_only_the_numbers_that_changed_in_place_fade_and_none_under_reduced_motion(in_place: dict[str, Any]) -> None:
    """#129 through the whole page (tests/page_words.js --in-place: index.html, app.js, motion.js and overseer.js on the small
    DOM, Overseer in Pip, the clock moved a frame at a time). The session's reading moves on a point while Overview is open, and
    again on Limits, and the page's next poll (within 2 s) draws it: app.js fills the session card in place and hands it to the
    look's arrive hook. The numbers that changed wear .fx-land from that very task until the last frame before LAND_MS (190 ms),
    and nothing else on the page does: on Overview the card's figure, on Limits its figure and its meter's use, a mix row's
    value. The card's bar changed too but is no number; the facts, the other cards and the figures that kept their value do not
    fade. Under reduced motion, the setting or the system's, the page draws the new reading at once, calls no hook and nothing
    fades. Then Efficiency (Chris, 2026-12-24): while the monitor reads its transcripts the pipeline card carries
    data-ingesting, and a count that moves on (its start, and the next count of a backfill, as at every poll) is drawn and
    handed to the hook, and nothing on the page fades; once the reading is done the mark goes, and the values that changed
    (the ingest's line and the last ingest's time) fade as any number does."""
    figures = {"overview": [("nm-big", "14%")], "limits": [("nm-big", "15%"), ("v", "15%")]}
    for page, faded in figures.items():
        seen = in_place["moving"][page]
        assert seen["drawn"] == faded[0][1], (page, seen)
        assert [(f["card"], f["cls"], f["text"]) for f in seen["faded"]] == [("limit-session", *figure) for figure in faded], (page, seen)
        assert all(0 < f["first"] <= 2000 and 150 <= f["last"] - f["first"] < 190 for f in seen["faded"]), (page, seen["faded"])
        assert [card for card, _first, _fresh in seen["announced"]] == ["limit-session"] and seen["announced"][0][1] is False, (page, seen)
        for name in ("setting", "preference"):
            still = in_place[name][page]
            assert (still["faded"], still["announced"], still["drawn"]) == ([], [], faded[0][1]), (name, page, still)
    for step, ingesting, changes in (("ingestStarts", True, 1), ("ingestRuns", True, 1), ("ingestEnds", False, 2)):
        seen = in_place["moving"][step]
        assert (seen["ingesting"], len(seen["changed"])) == (ingesting, changes), (step, seen)
        assert [(card, first) for card, first, fresh in seen["announced"]] == [("pipeline", False)], (step, seen)
        assert seen["announced"][0][2] >= changes, (step, seen)
        if ingesting:
            assert seen["faded"] == [], (step, seen)
        else:
            assert [(f["card"], f["cls"], f["text"]) for f in seen["faded"]] == [("pipeline", "", now) for _was, now in seen["changed"]], seen
            assert all(0 < f["first"] <= 2000 and 150 <= f["last"] - f["first"] < 190 for f in seen["faded"]), seen["faded"]
        for name in ("setting", "preference"):
            still = in_place[name][step]
            assert (still["faded"], still["announced"], still["ingesting"], still["changed"]) == ([], [], ingesting, seen["changed"]), (name, step)


@ui_only
@pytest.mark.parametrize("name", SCRIPTS)
def test_the_motion_scripts_parse(name: str) -> None:
    run = subprocess.run([node_binary(), "--check", str(WEBUI / name)], capture_output=True, text=True, timeout=60,
                         check=False, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-400:]


NODE_FIXTURES = {"engine", "theme_scripts", "boots_now", "boots_elsewhere", "in_place"}       # each runs node over its script once


def test_every_test_that_starts_node_is_gated_once() -> None:
    """Every test here that starts node takes a fixture that runs it (NODE_FIXTURES) or calls node_binary() itself, and starts
    a process, so the plain run skips it: ui_only (USAGE_MONITOR_UI_TESTS=1), as this module's docstring, AGENTS.md and
    tests.yml's plain step have it; no test carries the mark twice. #81's build left three new scenario tests without it and
    moved the parse test's onto the test it put above it."""
    source = Path(__file__).read_text(encoding="utf-8")
    starts, gates = set(), {}
    for fn in ast.parse(source).body:
        if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_")):
            continue
        gates[fn.name] = sum(isinstance(d, ast.Name) and d.id == "ui_only" for d in fn.decorator_list)
        calls = {n.func.id for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        if {a.arg for a in fn.args.args} & NODE_FIXTURES or "node_binary" in calls:
            starts.add(fn.name)
    assert len(starts) >= 40 and "test_the_motion_scripts_parse" in starts, sorted(starts)
    assert [name for name in sorted(starts) if gates[name] != 1] == []
    assert [name for name, marks in gates.items() if marks > 1] == []


@ui_only
def test_the_fluent_decelerate_curve_is_the_one_every_roll_and_bar_uses(engine: dict[str, Any]) -> None:
    e = engine["easing"]
    assert e["ends"] == [0, 1] and e["monotonic"] is True
    assert e["early"] > 0.5 and 0.95 < e["mid"] < 0.98          # cubic-bezier(0.1, 0.9, 0.2, 1): fast out, long settle
    assert e["roundTrip"] < 1e-6                                # the bar timing inverts it
    assert e["accelerateEnds"] == [0, 1] and 0.05 < e["accelerateMid"] < 0.2      # cubic-bezier(0.7, 0, 1, 0.5)


@ui_only
def test_figures_are_parsed_and_formatted_with_their_prefix_decimals_commas_and_suffix(engine: dict[str, Any]) -> None:
    f = engine["formats"]
    assert f["money"] == {"pre": "$", "val": 1107.5, "dec": 2, "comma": True, "post": " x"}
    assert (f["moneyZero"], f["moneyFull"], f["moneyHalf"]) == ("$0.00 x", "$1,107.50 x", "$553.75 x")
    assert f["percent"]["val"] == 13 and f["percent"]["post"] == "%" and f["percentMid"] == "6%"
    assert f["times"] == 6 and f["timesDec"] == 1 and f["timesMid"] == 4
    assert f["none"] is None


@ui_only
def test_a_page_with_a_locale_has_the_formats_layer_before_motion_js(engine: dict[str, Any]) -> None:
    """#91: index.html loads formats.js just before motion.js. A scenario with a locale does the same, with the locale in
    its monitor-locale meta, so the layer reads it there; one without has no formats.js, and an English page's figures
    roll alike with the layer and without it."""
    layer = engine["formatsLayer"]
    assert (layer["fr"], layer["en"], layer["none"]) == ("34\u00a0%", "34%", "undefined")
    assert layer["english"] == [engine["formats"]["money"], engine["formats"]["moneyHalf"]]


NB, NNB = "\u00a0", "\u202f"


@ui_only
def test_a_rolling_figure_is_read_and_written_in_the_pages_signs(engine: dict[str, Any]) -> None:
    """#91 step 2.6: parseNum reads a figure in the page's group and decimal signs, a sign-first percent too, and fmtNum
    writes it back the same way: French 34,5 % is 34.5 (it once counted to 345) and rolls through 33,3 %, Spanish 12.345
    is twelve thousand, Turkish %34 keeps its sign first. A group sign counts only between digits, so fr-CA's 34 %
    keeps the U+00A0 it groups with. English (and a page without formats.js) reads and writes as it always did."""
    f = engine["localeFigures"]
    assert f["frFR"][0] == [["", 34.5, 1, False, f"{NB}%"], [f"0,0{NB}%", f"17,3{NB}%", f"1234,5{NB}%"]]
    assert f["frFR"][1] == [["", 1234.5, 2, True, f"{NB}$"], [f"0,00{NB}$", f"17,25{NB}$", f"1{NNB}234,50{NB}$"]]
    assert f["frFR"][2][0] == ["", 6, 1, False, "×"] and f["frFR"][3][0] == ["", 12345, 0, True, " tokens"]
    assert f["frCA"][0][0] == ["", 34, 0, False, f"{NB}%"] and f["frCA"][1][1][2] == f"1{NB}235"
    assert f["esES"][0][0] == ["", 1234.5, 1, False, ""] and f["esES"][1] == [["", 12345, 0, True, ""], ["0", "17", "1235"]]
    assert f["esES"][3][0] == ["", 12345, 0, True, "."]                  # a full stop after a figure is not its group
    assert f["trTR"][0] == [["%", 34, 0, False, ""], ["%0", "%17", "%1235"]] and f["trTR"][1][0][1:3] == [33.5, 1]
    assert f["trTR"][2][1][2] == "1.234,5" and f["pseudo"][0][1][2] == f"1{NNB}234.5"
    assert f["en"] == f["none"]
    assert f["en"][0] == [["$", 1107.5, 2, True, " x"], ["$0.00 x", "$17.25 x", "$1,234.50 x"]]
    assert f["en"][4][0] == ["", 12, 0, True, " 13"]                     # English's own reading, kept: "12," is 12, grouped
    roll = engine["localeRoll"]
    assert roll == {"first": f"0,0{NB}%", "mid": f"33,3{NB}%", "done": True, "text": f"34,5{NB}%"}


@ui_only
def test_an_amount_in_its_currencys_own_decimal_sign_rolls_and_is_written_back_so(engine: dict[str, Any]) -> None:
    """#91's review: fr-CH writes an amount with a decimal point ("5.96 $", CLDR's currency decimal) and a number with a
    comma ("34,5 %"). parseNum reads either, and fmtNum writes the figure back with the sign it was read with, so fr-CH's
    money rolls in its own sign ("1 107.50 $" counts up through values like "369.17 $") and ends on its own text; a date
    is still not a figure."""
    f = engine["localeFigures"]["frCH"]
    assert f[0] == [["", 1107.5, 2, True, f"{NB}$"], [f"0.00{NB}$", f"17.25{NB}$", f"1{NNB}234.50{NB}$"]]
    assert f[1] == [["", 5.96, 2, False, f"{NB}$"], [f"0.00{NB}$", f"17.25{NB}$", f"1234.50{NB}$"]]
    assert f[2][0] == ["", 5.96, 2, False, "$"]
    assert f[3] == [["", 34.5, 1, False, f"{NB}%"], [f"0,0{NB}%", f"17,3{NB}%", f"1234,5{NB}%"]]
    assert f[4][0] == ["", 1234.5, 1, True, ""] and f[4][1][2] == f"1{NNB}234,5"
    assert f[5][0] == ["", 21.1, 2, False, ".2026"]                     # the roller leaves it: digits after the figure
    roll = engine["localeRollCH"]
    assert roll["signs"] == [",", "."] and roll["first"] == f"0.00{NB}$" and roll["done"] is True
    assert re.fullmatch(rf"\d+\.\d\d{NB}\$", roll["mid"].replace(NNB, "")) and roll["mid"] != roll["first"]
    assert roll["text"] == f"1{NNB}107.50{NB}$"


@ui_only
def test_gates_sets_a_big_percents_sign_smaller_on_the_side_its_language_writes_it(theme_scripts: dict[str, Any]) -> None:
    """#91 step 2.6: Gates' small percent sign (splitPercent) stays where the page's language writes it, with its space:
    13% in English, 34 % in French (U+00A0, grouped digits too), %34 in Turkish. Anything else is left as it is."""
    found = theme_scripts["gatesPercent"]
    assert found["observers"] == 1 and found["thrown"] == []
    split = found["split"]
    assert split["13%"] == [["text", "13"], ["small", "%"]] and split["100%"] == [["text", "100"], ["small", "%"]]
    assert split[f"34{NB}%"] == [["text", "34"], ["small", f"{NB}%"]]
    assert split[f"33,5{NB}%"] == [["text", "33,5"], ["small", f"{NB}%"]]
    assert split[f"1{NNB}234{NB}%"] == [["text", f"1{NNB}234"], ["small", f"{NB}%"]]
    assert split["%34"] == [["small", "%"], ["text", "34"]] and split["%33,5"] == [["small", "%"], ["text", "33,5"]]
    for text in ("13 %x", "Mon", "-%34", f"34{NB}", f"34{NB}{NB}%"):
        assert split[text] == [["text", text]], text


@ui_only
def test_the_roller_counts_up_a_ghost_and_never_touches_the_real_text(engine: dict[str, Any]) -> None:
    r = engine["roller"]
    assert r["first"] == "$0.00" and r["before"] == "$0.00"
    assert r["mid"].startswith("$1,0") and r["mid"] != "$1,107.50"      # ease(0.5) of 1,107.50, with its comma and two decimals
    assert r["textKept"] == "$1,107.50"
    assert r["vars"] == {"gc": "colour", "gs": "shadow"}
    assert r["after"] == {"done": True, "hasFx": False} and r["cancelled"] == {"hasFx": False}
    assert r["guards"] == [True] * 5                                    # zero, words, a date, 0.00 and a ratio are left alone


@ui_only
def test_the_typer_types_a_copy_and_puts_the_original_text_back(engine: dict[str, Any]) -> None:
    t = engine["typer"]
    assert t["shape"] == ["fx-t", "fx-u"]
    assert t["start"] == ["", "ABCDEFGH"] and t["quarter"] == ["ABCD", "EFGH"] and t["full"] == ["ABCDEFGH", ""]
    assert t["alwaysWhole"] is True                                     # typed + the rest is always the whole text: nothing moves
    assert t["done"] is True and t["restored"] is True and t["cancelled"] is True and t["empty"] is True
    assert t["capDoneAt"] == 330                                        # a long text still ends in its cap


@ui_only
def test_the_decoder_locks_left_to_right_keeps_punctuation_and_leaves_no_trace(engine: dict[str, Any]) -> None:
    d = engine["decoder"]
    assert d["early"] is False
    assert d["first"] == "ZF-zF"                                        # digits scramble to hex digits, letters keep their case, "-" stays
    assert d["afterFirstLock"] == "AF-zF" and d["nearEnd"] == "A1-bF"   # character i locks at start + dur * (0.22 + 0.78 * (i + 1) / n)
    assert d["throttled"] is True and d["flagged"] is True
    assert d["done"] is True and d["cleaned"] is True and d["textKept"] is True and d["empty"] is True
    assert d["preroll"] == "FFF"


@ui_only
def test_one_frame_loop_runs_every_job_and_stops_when_none_is_left(engine: dict[str, Any]) -> None:
    j = engine["jobs"]
    assert j["counts"] == [2, 1, 0] and j["cancelled"] == ["cancel-b"] and j["idle"] is True


@ui_only
def test_a_pending_bar_in_settings_gets_the_placeholder_mark_and_lands_only_with_motion(engine: dict[str, Any]) -> None:
    """#58: an update whose size is not known draws its bar with data-pending inside the System card. The engine marks it
    data-fx-pend="bar" (each theme's placeholder bar) and, when app.js takes the mark off, hands it to the theme's arrival,
    which nothing calls under reduced motion, by the setting or by the system's preference."""
    bar = engine["updateBar"]
    assert bar["moving"] == {"pends": ["bar"], "marked": "bar", "arrivals": [["bar:card:system|bar#1"]], "markAfter": None}
    for reduced in ("reducedBySetting", "reducedByPreference"):
        assert bar[reduced] == {"pends": ["bar"], "marked": "bar", "arrivals": [], "markAfter": None}, reduced


@ui_only
def test_reduced_motion_schedules_nothing_by_setting_or_by_preference(engine: dict[str, Any]) -> None:
    r = engine["reduced"]
    assert r["bySetting"] == {"run": False, "jobs": 0, "reduced": True}
    assert r["byPreference"] == {"run": False, "reduced": True}
    assert r["made"] == 0


@ui_only
def test_an_entrance_ends_when_cancelled_and_on_its_own_inside_its_budget(engine: dict[str, Any]) -> None:
    r = engine["reduced"]
    assert r["playing"] is True and r["midway"] is True and r["cancelled"] is True and r["endedAlone"] is True


@ui_only
def test_reduced_motion_switched_on_mid_entrance_ends_it_and_tells_every_subscriber(engine: dict[str, Any]) -> None:
    s = engine["switched"]
    assert s["before"] is True and s["after"] is False
    assert s["told"] == ["second"]                                      # the first subscriber threw; the second was still told
    assert s["notReduced"] == {"told": 0, "run": True}                  # a change that is not "reduced" stops nothing
    assert s["byPreference"] is True                                    # the OS preference counts like the setting


@ui_only
def test_the_stagger_is_clamped_and_a_bar_opens_its_cells_on_the_fluent_curve(engine: dict[str, Any]) -> None:
    s = engine["stagger"]
    assert s["order"] == [0, 1, 2, 3, 4, 5, 6, 7, 8, 8, 8, 8]           # the ninth card and every later one share the last slot
    assert s["barOrder"] == list(range(7))
    assert s["starts"][0] == 0 and s["starts"] == sorted(s["starts"])
    assert all(length >= 16 for length in s["lens"])
    assert 519 <= s["lastEnd"] <= 521                                   # the last cell ends with the bar: barMs = 520
    assert s["unlit"] is True                                           # an empty cell has no timing


@ui_only
def test_a_heat_map_is_told_its_column_count_once_and_its_cells_are_left_alone(engine: dict[str, Any]) -> None:
    heat = engine["heat"]
    assert heat["columns"] == ["54", "1", "1"]            # the count it says; one step for a map that says nothing sensible
    assert heat["cellWrites"] == [0] * 6                  # not one style write for a cell: that cost 540 of them a visit


@ui_only
def test_a_boot_plays_once_per_session_per_theme_and_never_under_reduced_motion(engine: dict[str, Any]) -> None:
    b = engine["boots"]
    assert b["first"] == {"gates": True, "night_city": True, "nostromo": True, "starbase": True, "overseer": True, "unknown": False}
    assert b["after"] == {"gates": False, "night_city": True, "keys": ["g-boot-session"]}
    assert b["blocked"] == {"due": True, "threw": False}                # blocked storage: the boot plays again, nothing throws
    assert b["reduced"] is False
    assert b["curtainWhenDue"] == "night_city" and b["curtainWhenReduced"] is None


@ui_only
def test_the_curtain_lifts_by_itself_after_3_5_s_when_no_theme_script_takes_it(engine: dict[str, Any]) -> None:
    """While a boot is due and its look's script has not taken over, html[data-fx-boot] hides the dashboard; if that script never
    comes, the engine lifts the curtain 3.5 s after the page loads, whatever happens (docs/UI_ARCHITECTURE.md, "Boots"; #81's
    Notes: keep both failsafes, the overlay's at 2990 ms and this one). For every look with a boot (BOOT_KEYS), with no theme
    script: the curtain is up at load and still at 3490 ms, gone by 3510 ms, and no overlay is counted as up. #81's review:
    nothing read the number, so a failsafe of 35 s passed (older than #81)."""
    keys = re.search(r"var BOOT_KEYS = \{(.*?)\};", read("motion.js"), re.S)
    assert keys
    lifted = engine["boots"]["lifted"]
    assert set(lifted) == set(re.findall(r'(\w+): "[\w-]+"', keys.group(1))), sorted(lifted)
    for theme_id, found in lifted.items():
        assert found == {"up": theme_id, "before": theme_id, "after": None, "active": False}, (theme_id, found)


@ui_only
def test_the_starbase_opening_plays_once_hands_over_and_a_skip_sets_off_no_flash(engine: dict[str, Any]) -> None:
    """#68, on the small page with motion.js and starbase.js: the overlay is up (aria-hidden, 48 stars, the header's gauge glyph
    flying as two copies of it, which leave the header's own as it was, the streak and the flash, ST's times) and the curtain
    gone; at 1560 ms it fades with the streak and the flash still there, the flag set and the entrance free; at 1900 ms it is
    gone, and start() again (a variant change) plays nothing. A click, Esc, Enter or Space during the flash takes the streak and
    the flash away at once and fades the rest, gone 340 ms later; another key does nothing. Reduced motion or another theme
    mid-play ends it at once; under reduced motion it never plays, and a second load in the session shows none: either way the
    flag is set and the curtain lifted. A page without the glyph flies nothing and plays the rest."""
    b = engine["starbaseBoot"]
    all_parts = ["sb-b-stars", "sb-b-x", "sb-b-rot", "sb-b-flash"]
    built = b["built"]
    assert built["curtainBefore"] == "starbase" and built["curtain"] is None and built["active"] is True
    assert built["up"] and built["parts"] == all_parts and built["hidden"] == "true" and not built["leaving"] and built["flag"] is None
    assert built["stars"] == 48 and built["sizes"] == " ".join(["1px"] * 40 + ["2px"] * 8)
    glyph = {"tag": "SVG", "viewBox": "0 0 16 16", "sized": False, "parts": 1, "copy": True}
    assert built["flies"] == "sb-b-g" and built["glyphs"] == [{**glyph, "cls": "sb-b-gs"}, {**glyph, "cls": "sb-b-gl"}]
    assert built["brandSized"] is True                                  # the header's own glyph is left as it was
    assert built["times"] == ["200ms", "720ms", "760ms", "240ms", "1000ms", "120ms", "1000ms", "260ms", "1240ms", "160ms", "300ms"]
    assert b["beforeHandover"]["up"] and not b["beforeHandover"]["leaving"] and b["beforeHandover"]["flag"] is None
    assert b["handover"] == {"up": True, "parts": all_parts, "leaving": True, "flag": "1", "active": False, "curtain": None}
    assert b["beforeRemoved"]["up"] and not b["removed"]["up"] and not b["variantChange"]["up"]
    for way in ("click", "Escape", "Enter", " "):
        skip = b["skips"][way]
        assert skip["at"] == {"up": True, "parts": ["sb-b-stars", "sb-b-x"], "leaving": True, "flag": "1", "active": False,
                              "curtain": None}, way
        assert skip["later"]["up"] and not skip["gone"]["up"], way
    other = b["skips"]["a"]
    assert other["at"]["parts"] == all_parts and not other["at"]["leaving"] and other["at"]["flag"] is None
    for name in ("reducedMidPlay", "themeMidPlay"):
        assert b[name] == {"up": False, "parts": None, "leaving": False, "flag": "1", "active": False, "curtain": None}, name
    for name in ("reduced", "seen"):
        assert not b[name]["up"] and b[name]["flag"] == "1" and b[name]["curtain"] is None and b[name]["active"] is False, name
    assert b["reduced"]["curtainBefore"] is None and b["seen"]["curtainBefore"] == "starbase"
    bare = b["noGlyph"]
    assert bare["built"]["up"] and bare["built"]["parts"] == all_parts and bare["built"]["flies"] == 0
    assert not bare["removed"]["up"] and bare["removed"]["flag"] == "1" and bare["removed"]["curtain"] is None


# ── Hover: once per entry of the pointer ─────────────────────────────────────────

@ui_only
def test_an_entry_of_the_pointer_marks_the_target_hot_and_due_once_and_a_child_is_not_an_entry(engine: dict[str, Any]) -> None:
    h = engine["hoverEntry"]
    assert h["listening"] == {"enter": 1, "leave": 1, "move": 1, "blur": 1}     # capturing listeners on the document, once
    assert h["again"] == {"enter": 1, "move": 1}                                 # watching the page again does not listen twice
    assert h["entered"] == {"hot": True, "play": True}
    assert h["child"] == {"hot": False, "play": False}                           # pointerenter of a child (a bar) is not the card's
    assert h["settled"] == {"hot": True, "play": False}                          # the one-shot ended by itself; the card is still hot
    assert h["plays"] == 1


@ui_only
def test_a_card_that_moves_off_a_resting_pointer_and_back_never_plays_again(engine: dict[str, Any]) -> None:
    """The reported loop: the glitch moves the card, the pointer at its edge is off it, the card comes back, the pointer is on it
    again, and the glitch starts again. Thirty such leave-and-enter pairs without the pointer moving play the glitch once."""
    loop = engine["hoverLoop"]
    assert loop["plays"] == 1
    assert loop["alwaysHot"] is True                                              # and the lifted look never blinked off
    assert loop["after"] == {"hot": True, "play": False}


@ui_only
def test_a_pointer_that_really_left_clears_the_mark_and_a_return_plays_again_only_after_the_cool_down(engine: dict[str, Any]) -> None:
    r = engine["hoverRearm"]
    assert r["left"] == {"hot": False, "play": False}
    assert r["quick"] == {"hot": True, "play": False} and r["playsAfterQuick"] == 1      # 100 ms after leaving: lit, no replay
    assert r["real"] == {"hot": True, "play": True} and r["playsAfterReal"] == 2         # 450 ms after leaving: a new entry
    assert r["third"] == {"hot": True, "play": True} and r["playsAfterThird"] == 3


@ui_only
def test_a_card_that_moved_stays_hot_until_the_pointer_is_more_than_four_pixels_from_where_it_is_now(engine: dict[str, Any]) -> None:
    h = engine["hoverHold"]
    assert h["resting"] is True and h["nudged"] is True and h["away"] is False
    assert h["quick"] == {"hot": True, "play": False} and h["plays"] == 1


@ui_only
def test_an_entry_the_pointer_did_not_make_after_the_mark_was_lost_does_not_replay(engine: dict[str, Any]) -> None:
    """A target is armed again only when the pointer really leaves it, not when its mark goes missing."""
    stray = engine["hoverStray"]
    assert stray["plays"] == 1 and stray["marks"] == {"hot": True, "play": False}


@ui_only
def test_a_held_card_that_a_redraw_removed_from_the_page_is_let_go(engine: dict[str, Any]) -> None:
    assert engine["hoverGone"] == {"held": True, "after": False}


@ui_only
def test_the_one_shot_waits_for_the_entrance_a_quiet_page_and_motion_and_never_comes_from_a_touch(engine: dict[str, Any]) -> None:
    who = engine["hoverWho"]
    lit_and_playing = {"hot": True, "play": True}
    lit_not_playing = {"hot": True, "play": False}
    assert who["plain"] == lit_and_playing
    assert who["entering"] == lit_not_playing               # main.fx-run: the cards are still coming in
    assert who["quiet"] == lit_not_playing                  # main.fx-quiet: the page was redrawn under a resting pointer
    assert who["quietThenMove"] == lit_not_playing          # and the pointer moving inside the card afterwards is not an entry
    assert who["reduced"] == lit_not_playing                # reduced motion keeps the look and takes the motion
    assert who["hidden"] == lit_not_playing
    assert who["touch"] == {"hot": False, "play": False}    # a finger is not a hover
    assert who["notATarget"] == {"hot": False, "play": False}
    assert who["menuWhileEntering"] == lit_and_playing      # the menu is not page content: the entrance does not hold it back


@ui_only
def test_nothing_stays_lit_when_the_pointer_leaves_the_window_the_window_blurs_or_the_page_is_hidden(engine: dict[str, Any]) -> None:
    w = engine["hoverWindow"]
    assert w["both"] == [True, True]
    assert w["afterWindowLeave"] == [False, False]
    assert w["afterBlur"] is False and w["afterHidden"] is False


# ── The boots' English (#101) ─────────────────────────────────────────────────────

# Each look's boot as drawn before #101 moved its words into the catalog: tests/page_words.js --record-boots on the code at
# 923f04d (tests/fixtures/page_words_english_boots.json), motion.js and the look's theme script on the small DOM with motion
# not reduced. Never re-recorded: held to the sha256 it was made with (the recorder's LF form).
PAGE_WORDS_JS = Path(__file__).resolve().parent / "page_words.js"
BOOTS_RECORD_FILE = Path(__file__).resolve().parent / "fixtures" / "page_words_english_boots.json"
BOOTS_RECORD_SHA = "6c542985b7b4f154f701dbc7905829f4782721703b5246e0d8b039cb9403c975"
BOOTS_RECORD: dict[str, Any] = json.loads(BOOTS_RECORD_FILE.read_text(encoding="utf-8"))
BOOT_LOOKS = [{"name": "nostromo", "theme": "nostromo", "variant": "amber"},
              {"name": "night_city", "theme": "night_city", "variant": "blackwall"},
              {"name": "edgerun", "theme": "night_city", "variant": "edgerun"},
              {"name": "gates-dark", "theme": "gates", "variant": "blue-dark"},
              {"name": "gates-light", "theme": "gates", "variant": "blue-light"}]
BOOT_OVERLAYS = {"nostromo": "#boot", "night_city": ".nc-boot", "gates": ".g-boot"}
# The boots added since that record (#81: Overseer's hack), whose English is new: a record of their own, made once by
# tests/page_words.js --record-boots-b from the code that built option B (Chris, 2026-12-23). The first build's record
# (page_words_english_boots_added.json) retired with that build's words: nothing reads it.
BOOTS_B_FILE = Path(__file__).resolve().parent / "fixtures" / "page_words_english_boots_b.json"
BOOTS_B_SHA = "71a9b7779974de3ab0bb672d076ac7e2937a6fe0b1c524041c68541d69277d6b"
BOOTS_B: dict[str, Any] = json.loads(BOOTS_B_FILE.read_text(encoding="utf-8"))
NOSTROMO_LOG = ("CLAUDE USAGE MONITOR  //  ONBOARD COMPUTER  REV 2\n\n"
                "> LINK ESTABLISHED ................. OK\n"
                "> READING SESSION LOG .............. OK\n"
                "> PACE CURVES CALIBRATED ........... OK\n"
                "> MONEY FIGURES ARE API-EQUIVALENT AT LIST PRICES\n\n"
                "> ALL SYSTEMS NOMINAL. HAVE A PRODUCTIVE SHIFT.")
NIGHT_CITY_BOOT_WORDS = ("NC//USAGE", "JACKING IN", "NETRUNNER LINK  REV 2", "> JACK-IN " + "." * 25 + "OK",
                         "> ICE BYPASSED " + "." * 20 + "OK", "> DAEMONS LOADED " + "." * 18 + "4/4",
                         "> RAM ALLOCATED " + "." * 19 + "32/32", "> COSTS ARE API-EQUIVALENT AT LIST PRICES",
                         "BREACH PROTOCOL", "RAM32/32", "ACCESS GRANTED// STAY SHARP")


def test_the_boot_record_is_as_its_recorder_made_it() -> None:
    """#101's boots record is never re-recorded or edited: the file is, byte for byte, what tests/page_words.js --record-boots
    wrote on the code at 923f04d (in the recorder's LF form, whatever line ends the checkout gave it)."""
    data = BOOTS_RECORD_FILE.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == BOOTS_RECORD_SHA, "page_words_english_boots.json is not the file its recorder made"


def test_the_boot_record_is_whole() -> None:
    """The record holds every look's boot, its theme's: nostromo's typed log, night_city's jack-in in both its looks and gates'
    loading screen in both, each at the frame it keeps (nostromo once typed, night_city at access granted, gates before it
    leaves) with its text, attributes and markup as drawn, and the boots' timing: nostromo types in 135 steps of 14 ms and its
    overlay goes 900 + 700 ms later, night_city grants at its first frame from 1640 ms and goes 240 ms after its collapse at
    2040, gates goes 1350 + 373 ms in. Beside them nostromo's typed frames and night_city's nav decoration, every word of
    today's boots as drawn (the CSS capitals of .mh and the decoration's heading included)."""
    record = BOOTS_RECORD
    assert record["_about"][0].startswith("The boots' English before #101") and record["looks"] == BOOT_LOOKS
    assert list(record["boots"]) == [look["name"] for look in BOOT_LOOKS]
    for look in BOOT_LOOKS:
        boot = record["boots"][look["name"]]
        assert boot["theme"] == look["theme"] and boot["overlay"] == BOOT_OVERLAYS[look["theme"]], look
        assert boot["text"] and boot["attrs"] == [] and boot["markup"].startswith("<div class=") and 'is-on"' in boot["markup"], look
        assert ("typed" in boot) == ("steps" in boot) == (look["theme"] == "nostromo"), look
        assert ("deco" in boot) == (look["theme"] == "night_city"), look
    nostromo = record["boots"]["nostromo"]
    assert nostromo["text"] == NOSTROMO_LOG and (nostromo["ms"], nostromo["gone"]) == (1876, 3476)
    assert nostromo["markup"].startswith('<div class="nm-boot is-on" id="boot" aria-live="polite"><span id="boot-text">CLAUDE')
    assert nostromo["steps"] == 135
    assert [(f["step"], f["ms"], f["text"]) for f in nostromo["typed"]] == [
        (1, 0, NOSTROMO_LOG[:2]), (2, 14, NOSTROMO_LOG[:4]), (67, 924, NOSTROMO_LOG[:134]), (134, 1862, NOSTROMO_LOG[:268]),
        (135, 1876, NOSTROMO_LOG)]
    for name in ("night_city", "edgerun"):
        city = record["boots"][name]
        assert (city["ms"], city["gone"]) == (1648, 2288), name
        assert all(word in city["text"] for word in NIGHT_CITY_BOOT_WORDS), name
        assert '<div class="nc-b-grant is-on">' in city["markup"] and 'class="mh">BREACH PROTOCOL<' in city["markup"], name
        assert city["deco"]["text"].startswith("CODE MATRIX") and city["deco"]["attrs"] == [], name
        assert city["deco"]["markup"].startswith('<div id="nc-deco" class="nc-deco" aria-hidden="true">'), name
    for name in ("gates-dark", "gates-light"):
        gates = record["boots"][name]
        assert gates["text"] == "Claude Usage MonitorGetting your usage ready" and (gates["ms"], gates["gone"]) == (0, 1723), name
        assert '<div class="g-b-title">Claude Usage Monitor</div>' in gates["markup"], name
        assert '<div class="g-b-status">Getting your usage ready</div>' in gates["markup"], name


@pytest.fixture(scope="module")
def boots_now() -> dict[str, Any]:
    """What tests/page_words.js --boots reads off each look's boot now (one node run for the module, the record's TZ)."""
    run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--boots"], capture_output=True, text=True, timeout=300,
                         check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
    assert run.returncode == 0, run.stderr[-2000:]
    return json.loads(run.stdout)


@ui_only
def test_the_boots_read_as_todays_english(boots_now: dict[str, Any]) -> None:
    """#101: each look's boot as the page plays it now reads as the record has it, byte for byte: the frame kept, its text,
    attributes and markup as drawn (a word stored in another case under a CSS capital reads as the literal did), when the
    overlay went, nostromo's step count and typed frames, night_city's decoration. The page met no error on the way."""
    assert boots_now["problems"] == []
    assert boots_now["looks"] == BOOTS_RECORD["looks"] and list(boots_now["boots"]) == list(BOOTS_RECORD["boots"])
    differences = [f"{look} {field}:\n  then {json.dumps(then.get(field), ensure_ascii=False)[:700]}\n"
                   f"  now  {json.dumps(boots_now['boots'][look].get(field), ensure_ascii=False)[:700]}"
                   for look, then in BOOTS_RECORD["boots"].items()
                   for field in sorted(set(then) | set(boots_now["boots"][look])) if then.get(field) != boots_now["boots"][look].get(field)]
    assert not differences, f"{len(differences)} fields differ:\n" + "\n".join(differences[:10])


def test_the_added_boots_record_is_as_its_recorder_made_it() -> None:
    """#81 (option B): the added boots' record is never re-recorded or edited: the file is, byte for byte, what
    tests/page_words.js --record-boots-b wrote on the code that built option B (in the recorder's LF form, whatever line ends
    the checkout gave it). The first build's record is gone with its words."""
    data = BOOTS_B_FILE.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == BOOTS_B_SHA, "page_words_english_boots_b.json is not the file its recorder made"
    assert not (BOOTS_B_FILE.parent / "page_words_english_boots_added.json").exists()


def test_the_added_boots_record_is_whole() -> None:
    """#81 (option B): Overseer's hack has a record of its own (its English is new, so the boots record of #101 cannot hold
    it): the frame kept once the code is accepted, before the fade, 1712 ms in (the first frame after 1700), the overlay gone at
    2490 ms (the hand-over at 2150, a 300 ms fade and 40 ms), the first frame at once. Its text is the catalog's English as
    drawn: the head's one line (the name and version, the rights line), the dump's 20 rows in three columns from C1A0, 7E40 and
    3B10 with the eleven words, each with a space either side, then the access panel: the prompt, the small screen's three
    lines (the two misses and CODE ACCEPTED, last) and TRIES; no ACCESS GRANTED. Its markup: the big screen, the panel with two
    lamps lit and two spent, and the covers the recorder's page lays out (ten)."""
    record = BOOTS_B
    about = record["_about"][0]
    assert about.startswith("The English of the boots added since") and "option B" in about and "Never re-recorded" in about
    assert record["looks"] == [{"name": "overseer", "theme": "overseer", "variant": "pip"}] and list(record["boots"]) == ["overseer"]
    boot = record["boots"]["overseer"]
    assert (boot["theme"], boot["overlay"], boot["ms"], boot["gone"], boot["first"]) == ("overseer", ".ov-boot", 1712, 2490, 0)
    assert boot["attrs"] == [] and boot["markup"].startswith('<div class="ov-boot is-on" aria-hidden="true"><div class="ov-b-lip ov-b-big">')
    english = json.loads(read("i18n/en.json"))
    word = lambda name: english[f"page.overseer.boot.{name}"]                                        # noqa: E731
    assert boot["text"].startswith(word("name").replace("{version}", "2.3.0") + " \u00b7 " + word("rights") + "C1A0  ")
    assert all(f" {w} " in boot["text"] for w in word("words").split(" ")) and "ACCESS GRANTED" not in boot["text"]
    lines = [word("miss").replace("{word}", "TOKENS").replace("{n}", "1"), word("miss").replace("{word}", "DIGITS").replace("{n}", "4"),
             word("hit").replace("{word}", "LIMITS")]
    assert boot["text"].endswith("3C40  " + boot["text"].split("3C40  ")[1][:16] + word("code") + "".join(lines) + word("tries"))
    assert all(f"{base:X}  " in boot["text"] for base in (0xC1A0, 0xC2D0, 0x7E40, 0x7F70, 0x3B10, 0x3C40))
    assert boot["markup"].count('class="ov-h-row"') == 60 and '<span class="ov-h-w is-sel">LIMITS</span>' in boot["markup"]
    assert boot["markup"].count('<i class="os-lamp ov-b-lamp"></i>') == boot["markup"].count('<i class="os-lamp ov-b-lamp gone"></i>') == 2
    assert boot["markup"].count('<i class="ov-c ') == 10


@ui_only
def test_the_added_boots_read_as_their_record(boots_now: dict[str, Any]) -> None:
    """#81: Overseer's hack as the page plays it now reads as its record has it, byte for byte (the frame kept, its text,
    attributes and markup as drawn, when the overlay went, its frames)."""
    assert boots_now["problems"] == [] and list(boots_now["added"]) == list(BOOTS_B["boots"])
    for look, then in BOOTS_B["boots"].items():
        now = boots_now["added"][look]
        assert {k: v for k, v in now.items() if v != then.get(k)} == {}, look


@ui_only
def test_the_overseer_boot_marks_english_on_another_page_and_shows_none_in_the_pseudo_locale(
        boots_elsewhere: dict[str, dict[str, Any]]) -> None:
    """#81 (#101's rules; option B): on a Turkish page whose catalog has none of the boot's words, every word element is marked
    lang="en" (the name and version a brand mark, translate="no" too) and the boot reads as English's record, with no dotted
    \u0130: the rights line, the prompt, TRIES, the eleven words of the dump and each line of the small screen, whose guess is
    English as its line is, so it takes no mark of its own. In the pseudo-locale the labels and the lines are the
    pseudo-locale's, its bracketed list breaks the puzzle's rules so English's list plays, every word of it marked lang="en", in
    the dump and in each line, and the scan finds no English left (an element marked as English is not the page's)."""
    import english_left

    tr = boots_elsewhere["tr"]["added"]["overseer"]
    then = BOOTS_B["boots"]["overseer"]
    assert (tr["text"], tr["ms"], tr["gone"]) == (then["text"], then["ms"], then["gone"]) and "\u0130" not in tr["text"]
    assert '<span class="ov-h-tb" lang="en" translate="no"><span>CLAUDE USAGE MONITOR V</span>' in tr["markup"]
    english = json.loads(read("i18n/en.json"))
    assert f'<span lang="en"><span>{english["page.overseer.boot.rights"]}</span>' in tr["markup"]
    for name, cls in (("code", "nm-lbl ov-b-ask"), ("tries", "nm-lbl ov-b-lbl")):
        assert f'<span class="{cls}" lang="en">{english["page.overseer.boot." + name]}</span>' in tr["markup"], name
    for w in english["page.overseer.boot.words"].split(" "):
        assert re.search(rf'<span class="ov-h-w( is-sel)?" lang="en">{w}</span>', tr["markup"]), w
    assert tr["markup"].count('<div class="ov-r-ln" lang="en"><span>') == 2
    assert '<div class="ov-r-ln ov-r-ok" lang="en"><span>LIMITS</span> \u00b7 CODE ACCEPTED' in tr["markup"]
    pseudo = boots_elsewhere["pseudo"]["added"]["overseer"]
    assert boots_elsewhere["pseudo"]["problems"] == []
    for key in ("code", "tries"):
        assert i18n_pseudo(f"page.overseer.boot.{key}") in pseudo["text"], key
    assert i18n_pseudo("page.overseer.boot.hit").replace("{word}", "LIMITS") in pseudo["text"]
    for w in english["page.overseer.boot.words"].split(" "):
        assert re.search(rf'<span class="ov-h-w( is-sel)?" lang="en">{w}</span>', pseudo["markup"]), w
    assert pseudo["markup"].count('<span lang="en">') == 3                                    # each guess in its line
    assert english_left.html_english(pseudo["markup"], "pseudo", (english_left.PRODUCT,)) == set()


# ── The boots' words on another language's page (#101) ────────────────────────────────────────────────────────────────

# The theme scripts' made-up noise: night_city's code matrix and its buffer cells (CODES, BOOT_NOISE), which hold no words.
NIGHT_CITY_NOISE = ("BD", "E9", "1C", "55", "FF", "7A", "A1", "00")
# A Turkish page's catalog with three of the boots' words (made up here), the rest English's
TURKISH_BOOT_WORDS = {"page.nostromo.boot.rev": "Sürüm 2", "page.night_city.boot.granted": "Erişim verildi",
                      "page.gates.boot.status": "Kullanımınız hazırlanıyor"}
# Each word element of the boots and the nav decoration, as its opening tag reads on a page in another language while its word
# is English standing in: lang="en" (set in English's capitals), and the brand mark and the product's name, kept as written,
# translate="no" too (the product's name in Gates, which writes no capitals, translate="no" only).
MARKED_ENGLISH = {
    "night_city": ['<span class="nc-b-plate" lang="en" translate="no">', '<span class="nc-b-title" lang="en">',
                   '<span class="nc-b-rev" lang="en">', '<span class="mh" lang="en">', '<span class="nc-b-lab" lang="en">',
                   '<div class="nc-b-grant is-on"><span class="nc-b-plate" lang="en">', '<span class="tag" lang="en">'],
    "gates": ['<div class="g-b-title" translate="no">', '<div class="g-b-status" lang="en">'],
}


@pytest.fixture(scope="module")
def boots_elsewhere(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, Any]]:
    """tests/page_words.js --boots on pages in other languages (--catalog): Turkish with an empty catalog, Turkish with
    TURKISH_BOOT_WORDS, and the pseudo-locale (every word made longer). One node run each."""
    from usage_monitor import i18n

    folder = tmp_path_factory.mktemp("boots")
    english = i18n.load_catalog("en").english()
    pages = {"tr": ("tr", {}), "tr-words": ("tr", TURKISH_BOOT_WORDS), "pseudo": ("pseudo", i18n.load_catalog("pseudo").own())}
    found = {}
    for name, (language, strings) in pages.items():
        page = folder / f"{name}.json"
        page.write_text(json.dumps({"locale": i18n.dev_locale(language).as_json(),
                                    "catalog": {"language": language, "strings": strings, "fallback": english}}), encoding="utf-8")
        run = subprocess.run([node_binary(), str(PAGE_WORDS_JS), str(WEBUI), "--boots", "--catalog", str(page)], capture_output=True,
                             text=True, timeout=300, check=False, encoding="utf-8", env={**os.environ, "TZ": "UTC"}, creationflags=NO_WINDOW)
        assert run.returncode == 0, run.stderr[-2000:]
        found[name] = json.loads(run.stdout)
    return found


@ui_only
def test_every_boot_word_on_a_turkish_page_is_marked(boots_elsewhere: dict[str, dict[str, Any]]) -> None:
    """#101: on a Turkish page whose catalog has none of the boots' words, every word element carries its mark (MARKED_ENGLISH;
    nostromo's log one element a word, its brand mark lang="en" translate="no", each other word lang="en", the marks between
    them plain text), so each is drawn in English's capitals: every boot reads as English's record does, with no dotted İ and
    in English's time. Where the catalog has a word (TURKISH_BOOT_WORDS: nostromo's revision, night_city's last plate, Gates'
    status line), its element has no mark and is drawn in Turkish capitals; the brand mark beside the revision keeps its own."""
    empty, words = boots_elsewhere["tr"], boots_elsewhere["tr-words"]
    assert empty["problems"] == [] and words["problems"] == []
    for look, then in BOOTS_RECORD["boots"].items():
        now = empty["boots"][look]
        assert (now["text"], now["ms"], now["gone"], now.get("steps")) == (then["text"], then["ms"], then["gone"], then.get("steps")), look
        assert "\u0130" not in now["text"] + now["markup"] + now.get("deco", {}).get("markup", ""), look
        for opening in MARKED_ENGLISH.get(then["theme"], []):
            assert opening in now["markup"], (look, opening)
        if then["theme"] == "night_city":
            assert now["deco"]["text"] == then["deco"]["text"] and '<span class="mh" lang="en">CODE MATRIX</span>' in now["deco"]["markup"]
            assert now["markup"].count('<span class="tx" lang="en">') == 5, look
            assert now["markup"].count('<span class="st is-hot" lang="en">OK</span>') == 2, look          # the counts are figures: no mark
            assert '<span class="st is-hot">4/4</span>' in now["markup"] and '<span class="st is-hot">32/32</span>' in now["markup"], look
    english = json.loads(read("i18n/en.json"))
    log = re.search(r'<span id="boot-text">(.*)<span class="nm-boot-cur"', empty["boots"]["nostromo"]["markup"], flags=re.S).group(1)
    spans = re.findall(r"<span([^>]*)>([^<]*)</span>", log)
    assert spans == [(' lang="en" translate="no"', english["page.nostromo.boot.mark"].upper())] + [
        (' lang="en"', english[f"page.nostromo.boot.{key}"].upper()) for key in
        ("rev", "link", "ok", "log", "ok", "pace", "ok", "prices", "nominal")]
    assert not re.search(r"[A-Za-z]", re.sub(r"<span[^>]*>[^<]*</span>", "", log).replace("&gt;", ">"))      # between the words: marks only
    nostromo = words["boots"]["nostromo"]["markup"]
    assert '<span lang="en" translate="no">CLAUDE USAGE MONITOR  //  ONBOARD COMPUTER</span>  <span>SÜRÜM 2</span>' in nostromo
    for look in ("night_city", "edgerun"):
        city = words["boots"][look]["markup"]
        assert '<div class="nc-b-grant is-on"><span class="nc-b-plate">ERİŞİM VERİLDİ</span>' in city, look
        assert '<span class="nc-b-plate" lang="en" translate="no">NC//USAGE</span>' in city, look
    for look in ("gates-dark", "gates-light"):
        gates = words["boots"][look]["markup"]
        assert '<div class="g-b-title" translate="no">Claude Usage Monitor</div>' in gates, look
        assert '<div class="g-b-status">Kullanımınız hazırlanıyor</div>' in gates, look


def i18n_pseudo(key: str) -> str:
    """key's English in the pseudo-locale."""
    from usage_monitor import i18n

    return i18n.pseudo_text(json.loads(read("i18n/en.json"))[key])


@ui_only
def test_the_nostromo_boot_types_in_englishs_time_in_any_language(boots_elsewhere: dict[str, dict[str, Any]]) -> None:
    """#101: a longer log types more characters a step, never for longer: the pseudo-locale's log (every word about 40 %
    longer) is typed whole in at most English's 135 steps, and ends no later than English's (1,876 ms)."""
    pseudo = boots_elsewhere["pseudo"]["boots"]["nostromo"]
    english = BOOTS_RECORD["boots"]["nostromo"]
    assert len(pseudo["text"]) > len(english["text"]) * 1.25
    assert pseudo["steps"] <= english["steps"] == 135 and pseudo["ms"] <= english["ms"] == 1876
    assert all(i18n_pseudo(f"page.nostromo.boot.{key}").upper() in pseudo["text"] for key in
               ("mark", "rev", "link", "log", "pace", "ok", "prices", "nominal"))                   # typed whole


@ui_only
def test_the_boots_show_no_english_in_the_pseudo_locale(boots_elsewhere: dict[str, dict[str, Any]]) -> None:
    """#101: in the pseudo-locale every boot and the nav decoration hold no English, as tests/english_left.py judges a page:
    the words are the catalog's; the product's name in Gates (translate="no"), the brand marks the scan takes out, the counts
    (figures) and night_city's matrix noise (NIGHT_CITY_NOISE, made up, no words) are all that is not pseudo."""
    import english_left

    found = boots_elsewhere["pseudo"]
    assert found["problems"] == []
    names = (english_left.PRODUCT, *NIGHT_CITY_NOISE)
    for look, boot in found["boots"].items():
        for markup in (boot["markup"], boot.get("deco", {}).get("markup", "")):
            assert set(re.findall(r"<i[^>]*>([^<]+)</i>", markup)) <= set(NIGHT_CITY_NOISE), look
            assert english_left.html_english(markup, "pseudo", names) == set(), look

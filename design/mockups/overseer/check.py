"""Check the Overseer mockups, in about two minutes:

    python design/mockups/overseer/check.py                  all five colours
    python design/mockups/overseer/check.py --only boy       one colour
    python design/mockups/overseer/check.py --all            print every failure, not the first eight

Every required figure exists; no text is cut, wraps where it must not, or lies on other text (measured in the browser); the widgets,
hover cards and strips say what their model says, at the sizes DESIGN_NOTES.md gives (the strips of the languages board too), and the
strip's slot is one box in every state, an even number of px wide in every language, on whole pixels, with the thumb, the word, or a
plate's mark and word in its middle (across, within half a pixel); the thumb beside LIVE stands in the middle of the room its words
leave in its cell, with room at each side;
every text stands out from what is behind it
(4.5:1, 3:1 from 24 px), a faded one composited as the browser draws it; the palette's 239 rules hold (check_palette.py), and its
screen_hi is the brightest point the screens draw; the trefoil marks critical alone; each row of the tray figure is its sample's
link at its sample's reading, to the pixel, and the tray's states differ enough at any reading, and so do the strip's (the app's
rule for both); every lamp, the strip's, the widget's, the hover card's and the dashboard's, is lit in its reading's plate colour,
or ok with no plate, as the browser paints them, and the lamps of one reading light alike; and the frame is the approved one: its
folder is as git has it, and every picture of the metal is frame.py's own, to the pixel. Exit code 1 when a check fails.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True        # before the imports: no __pycache__ in the repository

import build  # noqa: E402
import check_palette  # noqa: E402
import kit  # noqa: E402
import palette  # noqa: E402
import samples  # noqa: E402
import tray  # noqa: E402
from PIL import Image  # noqa: E402
from usage_monitor.render.model import severity_for  # noqa: E402
from usage_monitor.themes.colour import contrast_ratio, relative_luminance  # noqa: E402

HERE = Path(__file__).resolve().parent
TEXT, LARGE = 4.5, 3.0


def node(script: str, *args: object) -> None:
    subprocess.run(["node", str(HERE / script), *map(str, args)], check=True, stdout=subprocess.DEVNULL,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ── The tray ─────────────────────────────────────────────────────────────────

LINK_STATES = ("live", "paused", "stale", "offline", "limited")       # the app's five (tests/test_skin_states.py)
SEVERITIES = ("normal", "warning", "critical")
TRAY_LEAST: dict[int, tuple[int, str]] = {}                           # the closest pair at each size, for the notes
TRAY_SAME: dict[int, tuple[int, str]] = {}                            # the closest pair at the same reading
# a sample model's status -> the link its tray icon shows, where the two names differ
STATUS_LINK = {"rate_limited": "limited", "loading": "no_reading", "no_credentials": "no_reading"}


def trays(vid: str) -> list[str]:
    """What is wrong with the tray icons: their size, half clear pixels, two link states that look too alike. Every state is
    drawn at each of samples.TRAY_PERCENTS, since the bolt's fill is the percent (paused shows the pause icon instead, the same at
    every percent). Live and paused draw in the reading's colour
    (Chris, 2026-12-18), so they are drawn at each percent in each severity it can have: the app's rule gives warning from 75 %
    and critical from 90 %, and the usage API's own word wins over the rule (render/model.py severity_for). Every row of the
    figure, drawn as the figure draws it, is to the pixel the icon of its sample's link at its sample's reading, and that icon is
    in the sweep; the link is read from the sample model's status, not from samples.TRAY_LINK, so a slip in either shows. Any two
    of the five link states, at any two of those readings, differ by max(8, size² / 32) pixels, as tests/test_skin_states.py
    counts them: so paused differs from live at the same reading, in any colour. And paused, whose pause icon is now the only
    sign of the reading (paused_icons), is lit in the reading's palette colour, with critical's rim."""
    bad = []
    rows = {}                                                         # a row of the figure -> its link, percent and severity
    for state, name in samples.TRAY_STATES.items():
        status = samples.status_key(samples.model(name))
        rows[state] = (STATUS_LINK.get(status, status), *samples.tray_reading(state))
    for size in samples.TRAY_SIZES:
        icons = {}                                                    # (link, percent, severity) -> the icon
        for state in (*LINK_STATES, "no_reading"):
            for p in samples.TRAY_PERCENTS:
                for severity in SEVERITIES if state in tray.READING_LINKS else (severity_for(None, p),):
                    icons[state, p, severity] = kit.tray_icon(vid, state, size, p, severity)
        for state, (link, percent, severity) in rows.items():
            want = icons.setdefault((link, percent, severity), kit.tray_icon(vid, link, size, percent, severity))
            shown = kit.tray_icon(vid, state, size)                   # as build.py draws the figure's row
            n = tray.differing(shown, want) if (shown.size, shown.mode) == (want.size, want.mode) else size * size
            if n:
                bad.append(f"the figure's {state} row at {size} px: {n} pixels differ from {link} at {percent:g}% {severity}")
        for (state, p, severity), icon in icons.items():
            at = f"{state} at {size} px, {p:g}% {severity}"
            if icon.size != (size, size) or icon.mode != "RGBA":
                bad.append(f"{at}: {icon.mode} {icon.size}, not a {size} px RGBA image")
            elif set(icon.getchannel("A").tobytes()) - {0, 255}:
                bad.append(f"{at}: a half clear pixel (alpha is 0 or 255)")
        bad += paused_icons(vid, size, icons)
        drawn = {key: tray.pixels(icon.convert("RGBA")) for key, icon in icons.items() if key[0] in LINK_STATES}
        for a, b in itertools.combinations(drawn, 2):
            if a[0] == b[0]:
                continue
            pixels = sum(p != q for p, q in zip(drawn[a], drawn[b]))     # tray.differing, on pixels read once
            pair = f"{a[0]} {a[1]:g}% {a[2]} / {b[0]} {b[1]:g}% {b[2]}"
            if size not in TRAY_LEAST or pixels < TRAY_LEAST[size][0]:
                TRAY_LEAST[size] = (pixels, pair)
            if a[1:] == b[1:] and (size not in TRAY_SAME or pixels < TRAY_SAME[size][0]):
                TRAY_SAME[size] = (pixels, pair)
            if pixels < tray.least_difference(size):
                bad.append(f"at {size} px: {pair} differ by {pixels} pixels, under {tray.least_difference(size)}")
    return bad


def paused_icons(vid: str, size: int, icons: dict) -> list[str]:
    """Paused at ``size``, in each severity (Chris, 2026-12-18, 14.3: the colours as drawn agreed): what is lit on the plate, every
    pixel inside the rim that is not ``bg``, is one colour, the palette's ok, warn or alert for the reading, read from
    palette.colours and not from tray.colours; the rim is alert when the reading is critical and the strip's steel otherwise; the
    icon is the same at every percent (no fill) and stands as far from the plate's left side as from its right, and from its top
    as from its bottom."""
    bad = []
    roles = palette.colours(vid)
    bg, steel = roles["bg"][:7].lower(), "#%02x%02x%02x" % kit.fr.STEEL_LIT
    inside = tray.cut_square(size, 1, kit.TRAY_CUT[size])
    hex_of = lambda pixel: "#%02x%02x%02x" % pixel[:3]               # noqa: E731
    for severity, role in zip(SEVERITIES, ("ok", "warn", "alert")):
        at, tone = f"paused {severity} at {size} px", roles[role][:7].lower()
        shown = [icons["paused", p, severity] for p in samples.TRAY_PERCENTS]
        if any(tray.differing(icon, shown[0]) for icon in shown[1:]):
            bad.append(f"{at}: the pause icon changes with the percent")
        icon = shown[0].convert("RGBA")
        lit = {(x, y): hex_of(icon.getpixel((x, y))) for y in range(size) for x in range(size) if inside(x + 0.5, y + 0.5)}
        lit = {xy: colour for xy, colour in lit.items() if colour != bg}
        if set(lit.values()) != {tone}:
            bad.append(f"{at}: lit in {sorted(set(lit.values()))}, not {role} {tone}")
        else:
            xs, ys = [x for x, _y in lit], [y for _x, y in lit]
            if min(xs) != size - 1 - max(xs) or min(ys) != size - 1 - max(ys):
                bad.append(f"{at}: the pause icon is off centre, x {min(xs)}..{max(xs)}, y {min(ys)}..{max(ys)}")
        rim, want = hex_of(icon.getpixel((0, size // 2))), roles["alert"][:7].lower() if severity == "critical" else steel
        if rim != want:
            bad.append(f"{at}: the rim is {rim}, not {'alert' if severity == 'critical' else 'steel'} {want}")
    return bad


# ── The trefoil means critical, and nothing else (Chris, 2026-12-18) ─────────

def trefoils(vid: str) -> list[str]:
    """Where a figure shows the trefoil, something on it is critical; where nothing is, it shows none. It stands on a plate
    alone, never on a gauge's face (Chris, 2026-12-23, #131: the faint one came off; the kit follows the app, 2026-12-24). A
    grey widget keeps an old critical row's word and its trefoil, in grey; a grey strip shows the link's word. The one other
    use is no reading's: one at each end of the dashboard's tab row, in every state (Chris, 2026-12-23, #138)."""
    bad = []
    uses = lambda html: html.count('href="#ov-trefoil"')            # noqa: E731
    off_plate = lambda html: uses(html) - html.count('<svg class="tref"')     # noqa: E731  (a plate's mark: trefoil(10, "tref"))
    row_ends = lambda html: len(re.findall(r'<nav class="d-nav">(<svg class="ico" .*?</svg>)<a .*</a>\1</nav>', html))  # noqa: E731
    for name in samples.WIDGET_STATES:
        model = samples.model(name)
        want = any(kit.severity(model, row) == "critical" for row in model.rows)
        if bool(uses(kit.widget(model))) != want:
            bad.append(f"the widget {name}: {uses(kit.widget(model))} trefoils, and {'a' if want else 'no'} critical row")
        if off_plate(kit.widget(model)):
            bad.append(f"the widget {name}: {off_plate(kit.widget(model))} trefoils off a plate")
    for name in samples.HOVER_STATES:
        model = samples.model(name)
        want = any(kit.severity(model, row) == "critical" for row in model.rows)
        if bool(uses(kit.widget(model, hover=True))) != want:
            bad.append(f"the hover card {name}: {uses(kit.widget(model, hover=True))} trefoils, and {'a' if want else 'no'} critical row")
        if off_plate(kit.widget(model, hover=True)):
            bad.append(f"the hover card {name}: {off_plate(kit.widget(model, hover=True))} trefoils off a plate")
    for name, state in samples.STRIP_STATES.items():
        model = samples.model(state)
        want = not model.stale and kit.worst(model) == "critical"
        if bool(uses(kit.strip_mark(model))) != want:
            bad.append(f"the strip {name}: a trefoil {'missing' if want else 'where nothing is critical'}")
    for kind in ("normal", "severity", "stale"):
        html, cards = kit.overview(vid, kind), samples.LIMIT_CARDS[kind]
        want = sum(card[-1] == "critical" for card in cards)                                     # its card's plate
        if row_ends(html) != 1 or off_plate(html) != 2 or uses(html) != want + 2:
            bad.append(f"the overview {kind}: {uses(html)} trefoils, {off_plate(html)} off a plate, not {want} (one per critical "
                       "card, none on a gauge) and the tab row's two ends")
    return bad


# ── The strip's link states: the app's rule (docs/UI_ARCHITECTURE.md, "Lamp kinds") ─────────────

ACT_OR_WAIT = ("stale", "offline", "rate-limited")


def strips_apart(vid: str, page: Path, folder: Path) -> list[str]:
    """Stale, no link and rate limited differ by at least 16 x scale² pixels on every strip, and paused from live and from those
    three, as tests/test_skin_states.py counts them for the app's skins. Shot at 1x and 2x with their words; a pixel counts when
    a channel moves by more than 32, so the browser's noise in the texture does not."""
    bad = []
    states = ("normal", "paused", *ACT_OR_WAIT)
    ids = [f"{vid}-strip-{state}-{bar}-{tone}" for state in states for bar in samples.STRIP_HEIGHTS for tone in samples.TASKBARS]
    pairs = [*itertools.combinations(ACT_OR_WAIT, 2), *(("paused", other) for other in ("normal", *ACT_OR_WAIT))]
    for scale in (1, 2):
        shots = folder / f"strips@{scale}x"
        node("shoot.js", page, shots, "--scale", scale, *ids)
        for bar in samples.STRIP_HEIGHTS:
            for tone in samples.TASKBARS:
                seen = {state: Image.open(shots / f"{vid}-strip-{state}-{bar}-{tone}.png").convert("RGB") for state in states}
                for a, b in pairs:
                    moved = sum(max(abs(p - q) for p, q in zip(x, y)) > 32 for x, y in zip(seen[a].getdata(), seen[b].getdata()))
                    if moved < 16 * scale * scale:
                        bad.append(f"{bar} px {tone}, {scale}x: {a} and {b} differ by {moved} pixels, under {16 * scale * scale}")
    return bad


# ── Every lamp lights as its reading's plate (Chris, 2026-12-18) ────────────

LAMP_SEEN: Counter = Counter()                 # the lamps held, by surface and what lit them, for the notes
TONES = ("ok", "warn", "alert")                # what lights a live or paused lamp with no plate, a WARNING one, a CRITICAL one


def lamp_kind(names: str) -> str:
    """The link a lamp's shape shows: lamp-<kind> on the desktop surfaces; the dashboard's is lit, paused (the disc with a gap),
    or hollow when old."""
    split = names.split()
    if "os-lamp" in split:
        return "stale" if "is-hollow" in split else "paused" if "is-paused" in split else "live"
    return next(name.removeprefix("lamp-") for name in split if name.startswith("lamp-"))


def figure_reading(vid: str, fig: str) -> str | None:
    """The sample a widget, hover card or strip figure draws, so the lamps of one reading are held to one another."""
    for surface, states in (("widget", samples.WIDGET_STATES), ("hover", samples.HOVER_STATES)):
        for name in states:
            if fig == f"{vid}-{surface}-{build.slug(name)}":
                return name
    return next((name for key, name in samples.STRIP_STATES.items() if fig.startswith(f"{vid}-strip-{build.slug(key)}-")), None)


# the dashboard's figures -> the link of the reading each draws (kit.overview, kit.history): only the sign-in expired is old
DASH_LINK = {"overview": "live", "overview-severity": "live", "overview-stale": "stale", "history": "live"}


def lamps(vid: str, audit: dict) -> list[str]:
    """Every lamp of every figure, the strip's, the widget's, the hover card's and the dashboard's, as the browser paints it: a
    live or paused lamp lights in the colour of the worst severity plate its own surface shows, warn with WARNING, alert with
    CRITICAL (or a cap), ok with none, and those plates are their palette colours; a lamp that is not live keeps its stale grey;
    and the lamps of one sample reading light alike on the widget, the hover card and every strip. What lights a lamp is its
    disc's fill (a gradient's colours too), or its ring when it has none. Its shape, live, paused or not live, is the one its
    reading's link gives: a sample's lamp as the app's own model has it (render/model.py), the dashboard's by its figure
    (DASH_LINK); only a figure that draws no sample (options, languages) is taken at its markup's word. Read against the
    palette and the app's model, not from the kit's own rule, so a slip in either shows. A live or paused lamp whose reading's
    guard holds is drawn at half its opacity, every other lamp at full (Chris, 2026-12-18)."""
    bad = []
    c = {role: colour.lower() for role, colour in palette.colours(vid).items() if isinstance(colour, str)}
    by_reading: dict[str, dict[str, list[str]]] = {}
    links: dict[str, str] = {}                                        # a sample -> the lamp its model gives
    holds: dict[str, bool] = {}                                       # a sample -> whether its guard holds
    for fig, found in audit["figures"].items():
        reading = figure_reading(vid, fig)
        if reading and reading not in links:
            model = samples.model(reading)
            links[reading] = model.lamp
            holds[reading] = model.guard is not None and model.guard.holding
        for n, drawn in enumerate(found["lamps"]):
            at = f"#{fig} ({drawn['surface']}{f' {n + 1}' if len(found['lamps']) > 1 else ''})"
            kind = lamp_kind(drawn["kind"])
            want = links[reading] if reading else DASH_LINK.get(fig.removeprefix(f"{vid}-")) if drawn["surface"] == "dashboard" else None
            if want and kind != want:
                bad.append(f"{at}: a {kind} lamp, where its reading's link is {want}")
            kind = want or kind
            plates = [("critical" if "is-critical" in plate["kind"].split() else "warning", ink_of(plate["colour"])[0])
                      for plate in drawn["plates"]]
            worst = max((sev for sev, _ink in plates), key=SEVERITIES.index, default="normal")
            tone = TONES[SEVERITIES.index(worst)] if kind in ("live", "paused") else "stale"
            if tone != "stale":
                bad += [f"{at}: a {sev} plate is {ink}, not {c[TONES[SEVERITIES.index(sev)]]}" for sev, ink in plates
                        if ink != c[TONES[SEVERITIES.index(sev)]]]
            lit = sorted({ink for ink, alpha in map(ink_of, drawn["fill"]) if alpha > 0}
                         or {ink for ink, alpha in map(ink_of, drawn["ring"]) if alpha > 0})
            if lit != [c[tone]]:
                bad.append(f"{at}: the {kind} lamp is lit in {lit}, not {tone} {c[tone]} ({'no' if worst == 'normal' else worst} plate)")
            held = bool(reading and holds[reading] and kind in ("live", "paused"))
            if abs(drawn["opacity"] - (0.5 if held else 1.0)) > 0.01:
                bad.append(f"{at}: the {kind} lamp's opacity is {drawn['opacity']}, not {0.5 if held else 1.0} "
                           f"({'the guard holds' if held else 'no hold on a live or paused lamp'})")
            LAMP_SEEN[drawn["surface"], tone] += 1
            if reading:
                by_reading.setdefault(reading, {})[at] = [*lit, drawn["opacity"]]
    for reading, seen in sorted(by_reading.items()):
        if len({tuple(lit) for lit in seen.values()}) > 1:
            bad.append(f"the lamps of the {reading} reading differ: " + "; ".join(f"{at} {lit}" for at, lit in seen.items()))
    return bad


# ── The palette's brightest point ────────────────────────────────────────────

# every kind of screen the figures draw, bare: (name, width, height, --h, scan pitch)
SCREENS = (("widget", 280, 179, 179, 3), ("hover", 280, 254, 254, 3), ("strip", 276, 26, 26, 2), ("small", 241, 19, 19, 2),
           ("peak", 116, 30, 30, 2), ("dial", 60, 48, 48, 2), ("cell", 230, 22, 22, 2), ("dash", 1162, 598, 600, 8))


def brightest(vid: str, folder: Path) -> tuple[list[str], str, dict[str, str]]:
    """(what is wrong, what was found, each plateau's brightest point): screen_hi, the point the palette checks words against, is
    at least as bright as any pixel the screens draw. Rocket's and Boy's screen_hi were once taken from a page that had lost the
    grain. The grey screen of a surface that is not live is drawn too: its brightest pixel is what a faded word must stand out
    from (texts)."""
    page = folder / "screens.html"
    body = "".join(f'<div class="{cls}" style="display:inline-block;padding:4px"><i id="{vid}-scr-{name}{tail}" data-fig class="scr t3" '
                   f'style="display:block;width:{w}px;height:{h}px;--h:{css_h};--p:{pitch}"></i></div>'
                   for tail, cls in (("", f"v-{vid}"), ("-stale", f"v-{vid} is-stale")) for name, w, h, css_h, pitch in SCREENS)
    page.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{build.sheet((vid,), folder)}</style></head>'
                    f'<body style="background:#000">{body}</body></html>', encoding="utf-8")
    node("shoot.js", page, folder / "screens")

    def top(tail: str) -> str:
        return max((hexed(pixel) for name, *_size in SCREENS
                    for pixel in Image.open(folder / "screens" / f"{vid}-scr-{name}{tail}.png").convert("RGB").getdata()), key=relative_luminance)
    found, grey = top(""), top("-stale")
    recorded = palette.colours(vid)["screen_hi"]
    bad = [] if relative_luminance(found) <= relative_luminance(recorded) else [f"the screens reach {found}, brighter than screen_hi {recorded}"]
    points = {palette.colours(vid)["screen_plateau"].lower(): recorded, palette.stale_plateau(vid).lower(): grey}
    return bad, f"the brightest screen pixel is {found}, screen_hi {recorded}; a grey screen's (not live) is {grey}", points


# ── What the browser drew ────────────────────────────────────────────────────

def hexed(rgb) -> str:
    return "#" + "".join(f"{max(0, min(255, round(band))):02x}" for band in rgb)


def ink_of(colour: str) -> tuple[str, float]:
    """(#rrggbb, alpha) of a computed colour: "rgb(1, 2, 3)", "rgba(...)" or "color(srgb .1 .2 .3 / .4)"."""
    numbers = [float(n) for n in re.findall(r"[\d.]+(?:e-?\d+)?", colour.split("(", 1)[1])]
    if colour.startswith("color("):
        numbers[:3] = [n * 255 for n in numbers[:3]]
    return hexed(numbers[:3]), numbers[3] if len(numbers) > 3 else 1.0


def behind(picture: Image.Image, box: list[float]) -> list[str]:
    """What lies behind a run of text: each colour that covers a quarter of its box, else its worst 5%: the brightest or the
    darkest twentieth of its pixels, whichever is nearer the ink (the frame README's measure for print on the metal)."""
    left, top, right, bottom = max(0, round(box[0])), max(0, round(box[1])), min(picture.width, round(box[2])), min(picture.height, round(box[3]))
    if right <= left or bottom <= top:
        return []
    pixels = tray.pixels(picture.crop((left, top, right, bottom)))
    common = [colour for colour, count in Counter(pixels).most_common(4) if count >= len(pixels) / 4]
    if common:
        return [hexed(colour) for colour in common]
    ranked = sorted(pixels, key=sum)
    tail = max(1, len(ranked) // 20)
    return [hexed([sum(band) / tail for band in zip(*part)]) for part in (ranked[:tail], ranked[-tail:])]


LOWEST: dict[str, tuple[float, str]] = {}      # the lowest contrast of each kind of text, for the notes


def channels(colour: str) -> list[int]:
    return list(bytes.fromhex(colour[1:7]))


def over(top: str, under: str, part: float) -> str:
    """``part`` of one colour laid over another, as the browser composites (in sRGB, to whole values)."""
    return hexed([a * part + b * (1 - part) for a, b in zip(channels(top), channels(under))])


def unmix(seen: str, plate: str, part: float) -> str:
    """What lies under a faded plate, from what is seen: ``seen`` is ``part`` of ``plate`` over it."""
    return seen if part >= 1 else hexed([(c - part * p) / (1 - part) for c, p in zip(channels(seen), channels(plate))])


def inks(text: dict, backs: list[str], points: dict[str, str]) -> list[tuple[str, str]]:
    """(the ink as the browser draws it, what lies behind it), for each colour behind a run of text. A text in a faded part of a
    screen (not live, overseer.css --fade) is drawn first on its plate, if it has one, then laid over the screen at the fade, so
    its ink is composited, not read from CSS: over each pixel behind it, and over the screen's plateau and its brightest point
    (``points``, by plateau). An ink with its own alpha is composited over what is behind it."""
    ink, alpha = ink_of(text["colour"])
    fade = text.get("fade", 1.0)
    plate = ink_of(text["plate"])[0] if text.get("plate") and fade < 1 else None

    def drawn(under: str) -> tuple[str, str]:
        if plate:
            return over(over(ink, plate, alpha), under, fade), over(plate, under, fade)
        return over(ink, under, alpha * fade), under
    pairs = [(drawn(unmix(back, plate, fade) if plate else back)[0], back) for back in backs]
    if fade < 1 and text.get("plateau"):
        plateau = ink_of(text["plateau"])[0]
        pairs += [drawn(under) for under in (plateau, points.get(plateau)) if under]
    return pairs


def texts(audit: dict, folder: Path, points: dict[str, str]) -> list[list[str]]:
    """(cut, lying on other text, too faint), one line each. ``points``: each screen plateau's brightest point (brightest)."""
    cut, laid, faint = [], [], []
    for fig, found in audit["figures"].items():
        picture = Image.open(folder / f"{fig}.png").convert("RGB") if found["texts"] else None
        for text in found["texts"]:
            name = f"#{fig}: .{text['part']} \"{text['words']}\""
            if text["over"] > 0.75:
                cut.append(f"{name} is {text['over']:.1f} px outside its box")
            elif text["clipped"]:
                cut.append(f"{name} is clipped")
            elif text["single"] and text["lines"] > 1:
                cut.append(f"{name} wraps")
            floor = LARGE if text["size"] >= 24 or (text["size"] >= 18.66 and text["weight"] >= 700) else TEXT
            _ink, alpha = ink_of(text["colour"])
            ratio, back, ink = min(((contrast_ratio(seen, colour), colour, seen) for seen, colour in inks(text, behind(picture, text["box"]), points)),
                                   default=(21.0, "", _ink))
            if alpha < 0.85 or ratio < floor:              # the floor itself, no slack
                faint.append(f"{name}: {ink} on {back} is {ratio:.3f}:1, under {floor}")
            kind = ("printed on the metal" if re.search(r"\b(prn|os-print|pr)\b", text["part"])
                    else f"faded, not live (fade {text['fade']:.2f})" if text.get("fade", 1.0) < 1 else "on a screen or a plate")
            if ratio < LOWEST.get(kind, (99.0, ""))[0]:
                LOWEST[kind] = (ratio, f"{name}, {ink} on {back}")
        if found["spill"] > 2:
            cut.append(f"#{fig}: the page is {found['spill']} px taller than its window")
        laid += [f"#{fig}: .{a} lies on .{b} ({w} x {h} px)" for a, b, w, h in found["overlaps"]]
    return [list(dict.fromkeys(lines)) for lines in (cut, laid, faint)]


SLOT_SLACK = 0.5                               # px: how far the slot's word, or mark and word, may stand from its middle
SLOT_WORST: dict[str, tuple[float, str]] = {}  # the farthest, by language, for the notes


def words(vid: str, audit: dict) -> tuple[list[str], list[str]]:
    """(what a widget, hover card or strip says that its model does not, the facts it leaves out)."""
    bad, left_out = [], []
    cases = [(f"{vid}-widget-{build.slug(name)}", name, False) for name in samples.WIDGET_STATES]
    cases += [(f"{vid}-hover-{build.slug(name)}", name, True) for name in samples.HOVER_STATES]
    for fig, name, hover in cases:
        model, found = samples.model(name), audit["figures"].get(fig, {}).get("widgets", [])
        if len(found) != 1:
            continue                                   # a missing figure is told once, elsewhere
        drawn = found[0]

        def expect(what: str, got: str | None, want: str | None, may_hide: bool = False) -> None:
            if got == want or (not got and not want):
                return
            if may_hide and not got:
                left_out.append(f"#{fig}: {what}, {want}")
            else:
                bad.append(f"#{fig}: {what} reads {got!r}, the model has {want!r}")
        guard = kit.guard_word(model)
        if guard and not any(guard in (text or "") for text in (drawn["guard"], drawn["block"])) and not (hover and drawn["block"]):
            bad.append(f"#{fig}: {guard} is not shown")
        expect("the title", drawn["title"], f"[{kit.WORDS['title']}]")
        expect("the age", drawn["age"], model.age_text or "--")
        expect("the status", drawn["status"], kit.status_word(model))
        expect("the message", drawn["message"], kit.message(model))
        if not hover:
            peak = max((row.percent for row in model.rows if row.percent is not None), default=None)
            expect("PEAK", drawn["peak"], f"{kit.WORDS['peak']} {kit.whole(peak)}%" if peak is not None else f"{kit.WORDS['peak']} --")
        expect("the number of rows", str(len(drawn["rows"])), str(len(model.rows)))
        for row, got in zip(model.rows, drawn["rows"]):
            number = (kit.exact if hover else kit.whole)(row.percent)
            expect(f"{row.label}'s percent", got["percent"], f"{number}%" if number is not None else "--")
            expect("a label", got["label"], row.label)
            expect(f"{row.label}'s word", got["chip"], kit.chip(model, row))
            expect(f"{row.label}'s reset", got["reset"], kit.reset(row, always=hover))
            if hover:
                expect(f"{row.label}'s pace", got["pace"], kit.pace(row))
                expect(f"{row.label}'s share", got["share"], row.share_text)
        lines = kit.message_lines(kit.message(model))
        want = (kit.hover_height(len(model.rows), lines, kit.guard_block(model)[1]) if hover else kit.widget_height(len(model.rows), lines))
        if drawn["size"] != [300, want]:
            bad.append(f"#{fig}: {drawn['size'][0]} x {drawn['size'][1]} px, not 300 x {want}")
    sizes = {name: audit["figures"].get(f"{vid}-widget-{build.slug(name)}", {}).get("size")
             for name in ("normal3", "warning", "critical", "guard_armed", "guard_hold_session", "guard_hold_weekly")}
    if len({tuple(size) for size in sizes.values() if size}) > 1:
        bad.append(f"a severity or the guard changes the widget's size: {sizes}")
    strips = [(f"{vid}-strip-{build.slug(name)}-{bar}-{tone}", state, bar, "en") for name, state in samples.STRIP_STATES.items()
              for bar in samples.STRIP_HEIGHTS for tone in samples.TASKBARS]
    strips += [(f"{vid}-lang-{lang}-{build.slug(state)}-{bar}", state, bar, lang) for lang in kit.LANGS for state in build.LANG_STATES
               for bar in build.LANG_BARS]
    slots: dict[tuple[int, str, str], set[tuple[float, ...]]] = {}
    for fig, state, bar, lang in strips:
        model, found = samples.model(state), audit["figures"].get(fig, {}).get("strips", [])
        if len(found) != 1:
            continue
        drawn, width = found[0], kit.strip_width(bar, lang)
        if drawn["size"] != [width, bar]:
            bad.append(f"#{fig}: {drawn['size']}, not {width} x {bar}")
        want = [f"{kit.whole(r.percent)}%" if r.percent is not None else "--" for r in model.rows[:2]]
        if drawn["values"] != want:
            bad.append(f"#{fig}: reads {drawn['values']}, the model has {want}")
        mark = kit.strip_mark(model, bar, lang)
        wanted = "thumb" if 'class="thumb"' in mark else re.sub(r"<[^>]+>", "", mark)
        if drawn["mark"] != wanted:
            bad.append(f"#{fig}: the mark is {drawn['mark']!r}, not {wanted!r}")
        # the slot is one box, the same size and place in every state of a height and language, and the thumb stands in its middle;
        # the box is even in every language (Chris, 2026-12-22), so a thumb's middle is the box's on whole pixels where none is drawn
        box = [round(v, 2) for v in drawn["slot"]]
        if box[2:] != [kit.slot_box(bar, lang), kit.SLOT_HEIGHT]:
            bad.append(f"#{fig}: the slot is {box[2]} x {box[3]} px, not {kit.slot_box(bar, lang)} x {kit.SLOT_HEIGHT}")
        if box[2] % 2:
            bad.append(f"#{fig}: the slot is {box[2]:g} px wide, an odd number: a thumb's middle would stand half a px off the box's")
        if any(v != int(v) for v in box[:2]):
            bad.append(f"#{fig}: the slot stands at {box[0]}, {box[1]}, not on whole pixels")
        slots.setdefault((bar, lang, fig.rsplit("-", 1)[-1] if lang == "en" else ""), set()).add(tuple(box))
        if drawn["thumb"]:
            x, y, w, h = drawn["thumb"]
            if (round(x + w / 2 - box[0] - box[2] / 2, 2), round(y + h / 2 - box[1] - box[3] / 2, 2)) != (0, 0):
                bad.append(f"#{fig}: the thumb's middle is not the slot's ({drawn['thumb']} in {box})")
        # a word, or a plate's mark and word together, stands in the box's middle across (Chris's answer 2): its ink, measured
        if drawn.get("held"):
            x, _y, w, _h = drawn["held"]
            off = x + w / 2 - box[0] - box[2] / 2
            if abs(off) > SLOT_SLACK:
                bad.append(f"#{fig}: {drawn['mark']!r} stands {off:+.2f} px from the slot's middle, more than {SLOT_SLACK}")
            if abs(off) > abs(SLOT_WORST.get(lang, (0.0, ""))[0]):
                SLOT_WORST[lang] = (off, f"#{fig} {drawn['mark']!r}")
    bad += [f"the slot moves or changes size between states at {bar} px{f' ({lang})' if lang != 'en' else ''}: {sorted(boxes)}"
            for (bar, lang, _tone), boxes in slots.items() if len(boxes) > 1]
    return bad, left_out


THUMB_SLACK = 0.5                              # px: the thumb's box from the middle of its room (Chromium paints it on whole px)
THUMB_LEAST: list[tuple[float, str]] = []      # the least gap beside a thumb, for the notes


def thumbs(vid: str, audit: dict) -> list[str]:
    """The thumb beside LIVE in a framed cell, the band's LINK cell and the dashboard's two LINK screens (Chris, 2026-12-21): its
    middle is the middle of the room its words leave, from their end to the cell's right edge, and of the band's or the screen's
    height, within THUMB_SLACK; that room holds its ink and kit.THUMB_GAP at each side (DESIGN_NOTES.md 7). A widget or hover
    card has it in its band exactly when its model is live and every limit normal."""
    bad = []
    for fig, found in audit["figures"].items():
        for seen in found.get("thumbs", []):
            x, y, w, h = seen["thumb"]
            across = x + w / 2 - (seen["end"] + seen["edge"]) / 2
            down = y + h / 2 - (seen["top"] + seen["foot"]) / 2
            if abs(across) > THUMB_SLACK or abs(down) > THUMB_SLACK:
                bad.append(f"#{fig}: the thumb in .{seen['cell']} stands {across:+.2f}, {down:+.2f} px from the middle of its room")
            gap = (seen["edge"] - seen["end"] - kit.THUMB_INK) / 2
            if gap < kit.THUMB_GAP:
                bad.append(f"#{fig}: the thumb in .{seen['cell']} has {gap:.2f} px at each side, under {kit.THUMB_GAP}")
            if not THUMB_LEAST or gap < THUMB_LEAST[0][0]:
                THUMB_LEAST[:] = [(gap, f"#{fig} .{seen['cell'].split()[-1]}")]
    cases = [(f"{vid}-widget-{build.slug(name)}", name) for name in samples.WIDGET_STATES]
    cases += [(f"{vid}-hover-{build.slug(name)}", name) for name in samples.HOVER_STATES]
    for fig, name in cases:
        if fig not in audit["figures"]:
            continue
        model = samples.model(name)
        want = int(not model.stale and samples.status_key(model) == "live" and kit.worst(model) == "normal")
        got = sum(1 for seen in audit["figures"][fig].get("thumbs", []) if "is-link" in seen["cell"])
        if got != want:
            bad.append(f"#{fig}: {got} thumbs in the band, not {want}")
    return bad


# ── The frame ────────────────────────────────────────────────────────────────

def frame_unchanged(audit: dict) -> tuple[list[str], list[str]]:
    """(differences, what was compared): the frame's folder is as git has it, every picture of the metal on the page is loaded
    at the size of its surface, and each file holds frame.py's own drawing, pixel for pixel."""
    bad, same = [], []
    state = subprocess.run(["git", "status", "--porcelain", "--", "frame"], cwd=HERE, capture_output=True, text=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if state.returncode or state.stdout.strip():
        bad.append("frame/ differs from git: " + (state.stdout.strip() or state.stderr.strip()).replace("\n", "; "))
    else:
        same.append("frame/ is as committed")
    used = set()
    for fig, found in audit["figures"].items():
        for metal in found.get("metal", []):
            used.add(metal["name"])
            kind, w, h = re.match(r"(\w+)-(\d+)x(\d+)", metal["name"]).groups()
            if not metal["loaded"] or [metal["w"], metal["h"]] != [int(w), int(h)]:
                bad.append(f"#{fig}: the metal {metal['name']} is not shown at {w} x {h}")
    for name in sorted(used):
        kind, w, h = re.match(r"(\w+)-(\d+)x(\d+)", name).groups()
        for scale in build.SCALES:
            path = build.FIGURES / f"{name}@{scale}x.webp"
            drawn = build.draw_metal(kind, int(w), int(h), float(scale))
            if not path.is_file() or Image.open(path).convert("RGBA").tobytes() != drawn.convert("RGBA").tobytes():
                bad.append(f"{path.name} is not frame.py's drawing")
    same.append(f"{len(used) * len(build.SCALES)} pictures of the metal are frame.py's, pixel for pixel")
    return bad, same


def check(vid: str, folder: Path, show: int) -> bool:
    """Run every check on one colour, print what it found, and return whether all of them hold."""
    began = time.monotonic()
    page = build.build(vid)
    node("audit.js", page, folder)
    audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    have = set(audit["ids"])
    too_bright, light, points = brightest(vid, folder)
    cut, laid, faint = texts(audit, folder, points)
    wrong, left_out = words(vid, audit)
    unchanged, compared = frame_unchanged(audit)
    results = [("every figure is there", [f"#{fig} is missing" for fig in build.required(vid) if fig not in have] + audit["problems"]),
               ("no text is cut", cut), ("no text lies on other text", laid), ("the words, numbers and sizes are the model's", wrong),
               ("the thumb stands in the middle of the room its words leave", thumbs(vid, audit)),
               ("every text stands out from what is behind it", faint), ("the palette's rules hold", check_palette.failures() + too_bright),
               ("the trefoil marks critical alone", trefoils(vid)),
               ("the tray's states differ", trays(vid)), ("the strip's link states differ", strips_apart(vid, page, folder)),
               ("every lamp is lit as its reading's plate", lamps(vid, audit)), ("the frame is the approved one", unchanged)]
    notes = [f"{', '.join(compared)}", light] + [f"lowest contrast {kind}: {ratio:.3f}:1 ({where})" for kind, (ratio, where) in sorted(LOWEST.items())]
    notes.append("the tray's closest link states: " + "; ".join(f"{size} px {pixels} ({pair}), floor {tray.least_difference(size)}"
                                                         for size, (pixels, pair) in sorted(TRAY_LEAST.items())))
    notes.append("the tray's closest link states at the same reading: " + "; ".join(f"{size} px {pixels} ({pair})"
                                                                              for size, (pixels, pair) in sorted(TRAY_SAME.items())))
    notes.append("the slot's word, or mark and word, farthest from its middle across: "
                 + "; ".join(f"{lang} {off:+.2f} px ({where})" for lang, (off, where) in sorted(SLOT_WORST.items())))
    if THUMB_LEAST:
        notes.append(f"the least room beside a thumb: {THUMB_LEAST[0][0]:.2f} px at each side ({THUMB_LEAST[0][1]})")
    THUMB_LEAST.clear()
    notes.append("the lamps held to their plates: " + "; ".join(
        f"{surface} " + ", ".join(f"{LAMP_SEEN[surface, tone]} {tone}" for tone in (*TONES, "stale") if LAMP_SEEN[surface, tone])
        for surface in ("strip", "widget", "hover", "dashboard")))
    LAMP_SEEN.clear()
    LOWEST.clear()
    TRAY_LEAST.clear()
    TRAY_SAME.clear()
    SLOT_WORST.clear()
    if left_out:
        notes.append(f"{len(left_out)} facts of the model are not shown: " + ("; ".join(left_out) if show > 99 else f"{left_out[0]} ..."))
    print(f"\n== {palette.variant(vid).name}  ({len(audit['figures'])} figures, {time.monotonic() - began:.0f} s)")
    for name, bad in results:
        print(f"  {'FAIL' if bad else 'ok  '} {name}{f': {len(bad)}' if bad else ''}")
        for line in bad[:show]:
            print(f"         {line}")
        if len(bad) > show:
            print(f"         and {len(bad) - show} more (--all shows them)")
    for line in notes:
        print(f"  note {line}")
    return not any(bad for _name, bad in results)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=palette.VARIANTS)
    parser.add_argument("--all", action="store_true", help="show every failure, and every fact a figure leaves out")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="overseer-check-"))
    ok = True
    for vid in [args.only] if args.only else palette.VARIANTS:
        ok &= check(vid, folder / vid, 10_000 if args.all else 8)
    if ok:
        shutil.rmtree(folder, ignore_errors=True)
    final = HERE / "final.html"
    if not final.is_file() or final.read_text(encoding="utf-8") != build.page(list(palette.VARIANTS), HERE):
        print("\nfinal.html is older than its sources: run build.py")
    print("\nall checks hold" if ok else "\nsome checks fail")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

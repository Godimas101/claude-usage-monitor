"""Check the Overseer mockups, in about two minutes:

    python design/mockups/overseer/check.py                  all five colours
    python design/mockups/overseer/check.py --only boy       one colour
    python design/mockups/overseer/check.py --all            print every failure, not the first eight

Every required figure exists; no text is cut, wraps where it must not, or lies on other text (measured in the browser); the widgets,
hover cards and strips say what their model says, at the sizes DESIGN_NOTES.md gives (the strips of the languages board too); every
text stands out from what is behind it (4.5:1, 3:1 from 24 px); the palette's 239 rules hold (check_palette.py), and its screen_hi is
the brightest point the screens draw; the tray's states differ enough, and so do the strip's (the app's rule for both); and the frame
is the approved one: its folder is as git has it, and every picture of the metal is frame.py's own, to the pixel. Exit code 1 when a
check fails.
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
from usage_monitor.themes.colour import contrast_ratio, relative_luminance  # noqa: E402

HERE = Path(__file__).resolve().parent
TEXT, LARGE = 4.5, 3.0


def node(script: str, *args: object) -> None:
    subprocess.run(["node", str(HERE / script), *map(str, args)], check=True, stdout=subprocess.DEVNULL,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ── The tray ─────────────────────────────────────────────────────────────────

def trays(vid: str) -> list[str]:
    """What is wrong with the tray icons: their size, half clear pixels, two link states that look too alike."""
    bad = []
    for size in samples.TRAY_SIZES:
        icons = {state: kit.tray_icon(vid, state, size) for state in samples.TRAY_STATES}
        for state, icon in icons.items():
            if icon.size != (size, size) or icon.mode != "RGBA":
                bad.append(f"{state} at {size}: {icon.mode} {icon.size}, not a {size} px RGBA image")
            elif set(icon.getchannel("A").tobytes()) - {0, 255}:
                bad.append(f"{state} at {size}: a half clear pixel (alpha is 0 or 255)")
        pairs = [*itertools.combinations(("live", "paused", "stale", "offline", "limited"), 2),
                 *(("thumb", other) for other in ("paused", "stale", "offline", "limited"))]          # candidate B's live state
        for a, b in pairs:
            pixels = tray.differing(icons[a], icons[b])
            if pixels < tray.least_difference(size):
                bad.append(f"at {size} px: {a} and {b} differ by {pixels} pixels, under {tray.least_difference(size)}")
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


# ── The palette's brightest point ────────────────────────────────────────────

# every kind of screen the figures draw, bare: (name, width, height, --h, scan pitch)
SCREENS = (("widget", 280, 179, 179, 3), ("hover", 280, 254, 254, 3), ("strip", 276, 26, 26, 2), ("small", 241, 19, 19, 2),
           ("peak", 116, 30, 30, 2), ("dial", 60, 48, 48, 2), ("cell", 230, 22, 22, 2), ("dash", 1162, 598, 600, 8))


def brightest(vid: str, folder: Path) -> tuple[list[str], str]:
    """(what is wrong, what was found): screen_hi, the point the palette checks words against, is at least as bright as any
    pixel the screens draw. Rocket's and Boy's screen_hi were once taken from a page that had lost the grain."""
    page = folder / "screens.html"
    body = "".join(f'<div class="v-{vid}" style="display:inline-block;padding:4px"><i id="{vid}-scr-{name}" data-fig class="scr t3" '
                   f'style="display:block;width:{w}px;height:{h}px;--h:{css_h};--p:{pitch}"></i></div>' for name, w, h, css_h, pitch in SCREENS)
    page.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{build.sheet((vid,), folder)}</style></head>'
                    f'<body style="background:#000">{body}</body></html>', encoding="utf-8")
    node("shoot.js", page, folder / "screens")
    found = max((hexed(pixel) for name, *_size in SCREENS for pixel in Image.open(folder / "screens" / f"{vid}-scr-{name}.png").convert("RGB").getdata()),
                key=relative_luminance)
    recorded = palette.colours(vid)["screen_hi"]
    bad = [] if relative_luminance(found) <= relative_luminance(recorded) else [f"the screens reach {found}, brighter than screen_hi {recorded}"]
    return bad, f"the brightest screen pixel is {found}, screen_hi {recorded}"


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


def texts(audit: dict, folder: Path) -> list[list[str]]:
    """(cut, lying on other text, too faint), one line each."""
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
            ink, alpha = ink_of(text["colour"])
            ratio, back = min(((contrast_ratio(ink, colour), colour) for colour in behind(picture, text["box"])), default=(21.0, ""))
            if alpha < 0.85 or ratio < floor:              # the floor itself, no slack
                faint.append(f"{name}: {ink} on {back} is {ratio:.3f}:1, under {floor}")
            kind = "printed on the metal" if re.search(r"\b(prn|os-print|pr)\b", text["part"]) else "on a screen or a plate"
            if ratio < LOWEST.get(kind, (99.0, ""))[0]:
                LOWEST[kind] = (ratio, f"{name}, {ink} on {back}")
        if found["spill"] > 2:
            cut.append(f"#{fig}: the page is {found['spill']} px taller than its window")
        laid += [f"#{fig}: .{a} lies on .{b} ({w} x {h} px)" for a, b, w, h in found["overlaps"]]
    return [list(dict.fromkeys(lines)) for lines in (cut, laid, faint)]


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
    return bad, left_out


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
    cut, laid, faint = texts(audit, folder)
    wrong, left_out = words(vid, audit)
    unchanged, compared = frame_unchanged(audit)
    too_bright, light = brightest(vid, folder)
    results = [("every figure is there", [f"#{fig} is missing" for fig in build.required(vid) if fig not in have] + audit["problems"]),
               ("no text is cut", cut), ("no text lies on other text", laid), ("the words, numbers and sizes are the model's", wrong),
               ("every text stands out from what is behind it", faint), ("the palette's rules hold", check_palette.failures() + too_bright),
               ("the tray's states differ", trays(vid)), ("the strip's link states differ", strips_apart(vid, page, folder)),
               ("the frame is the approved one", unchanged)]
    notes = [f"{', '.join(compared)}", light] + [f"lowest contrast {kind}: {ratio:.3f}:1 ({where})" for kind, (ratio, where) in sorted(LOWEST.items())]
    LOWEST.clear()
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

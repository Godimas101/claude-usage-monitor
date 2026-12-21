"""Check the Starbase mockups, in under two minutes:

    python design/mockups/starbase/check.py                     all four variants
    python design/mockups/starbase/check.py --only empire       one variant
    python design/mockups/starbase/check.py --approved DIR      also compare with a set of approved pictures, pixel by pixel

Every required figure exists; no text is cut or lies on other text (measured in the browser); the widgets' percents, times
and ages are the model's; every text stands out from what is behind it and the palette's rules hold (themes/colour.py); the
tray's states differ enough. DIR holds <widget|strip|dashboard>-<variant>.webp (README.md says which set); without it,
$STARBASE_APPROVED is used when it is set. Exit code 1 when a check fails.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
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
import palette  # noqa: E402
import samples  # noqa: E402
import tray  # noqa: E402
from kit import Variant, exact, whole  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402
from usage_monitor.themes.colour import contrast_ratio, delta_e76  # noqa: E402

HERE = Path(__file__).resolve().parent
TEXT, LARGE, GRAPHIC, APART, DECORATION = 4.5, 3.0, 3.0, 25.0, 20.0     # contrast ratios, then distances in dE


def node(script: str, *args: object) -> None:
    subprocess.run(["node", str(HERE / script), *map(str, args)], check=True, stdout=subprocess.DEVNULL,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ── The palette ──────────────────────────────────────────────────────────────

def colour_rules(variant_id: str) -> list[str]:
    """The rules of the palette that a variant breaks."""
    p, bad = palette.colours(variant_id), []

    def rule(name: str, value: float, floor: float) -> None:
        if value < floor:
            bad.append(f"{name}: {value:.2f}, under {floor}")
    for role in ("text", "text_bright", "text_dim", "stale"):
        rule(f"{role} on its worst surface", min(contrast_ratio(p[role], p[s]) for s in ("bg", "surface", "surface_alt")), TEXT)
    for a, b in itertools.combinations(("ok", "warn", "alert"), 2):
        rule(f"dE {a} / {b}", delta_e76(p[a], p[b]), APART)
    for live in ("ok", "warn", "alert", "accent", "text", "text_bright", "text_dim"):
        rule(f"dE stale / {live}", delta_e76(p["stale"], p[live]), APART)
    for severity in ("ok", "warn", "alert"):
        rule(f"{severity} on surface", contrast_ratio(p[severity], p["surface"]), GRAPHIC)
        rule(f"{severity} on track", contrast_ratio(p[severity], p["track"]), GRAPHIC)
        rule(f"ink on {severity}", contrast_ratio(p["ink"], p[severity]), TEXT)
    for severity in ("warn", "alert"):
        rule(f"dE accent_alt / {severity}", delta_e76(p["accent_alt"], p[severity]), DECORATION)
    rule("border on bg", contrast_ratio(p["border"], p["bg"]), GRAPHIC)
    if variant_id == "federation":                    # its chrome carries black words, its border draws the daily bars
        rule("dE warn / accent", delta_e76(p["warn"], p["accent"]), APART)
        rule("dE stale / border", delta_e76(p["stale"], p["border"]), APART)
        rule("text on border_dim", contrast_ratio(p["text"], p["border_dim"]), TEXT)
        for k in range(1, 7):
            rule(f"ink on chrome_{k}", contrast_ratio(p["ink"], p[f"chrome_{k}"]), TEXT)
    return bad


# ── The tray ─────────────────────────────────────────────────────────────────

def trays(v: Variant) -> list[str]:
    """What is wrong with the tray icons: their size, half clear pixels, two states that look too alike."""
    bad = []
    for size in samples.TRAY_SIZES:
        icons = {state: v.tray(state, size) for state in samples.TRAY_STATES}
        for state, icon in icons.items():
            if icon.size != (size, size) or icon.mode != "RGBA":
                bad.append(f"{state} at {size}: {icon.mode} {icon.size}, not a {size} px RGBA image")
            elif set(icon.getchannel("A").tobytes()) - {0, 255}:
                bad.append(f"{state} at {size}: a half clear pixel (alpha is 0 or 255)")
        for a, b in itertools.combinations(("live", "paused", "stale", "offline", "limited"), 2):
            pixels = tray.differing(icons[a], icons[b])
            if pixels < tray.least_difference(size):
                bad.append(f"at {size} px: {a} and {b} differ by {pixels} pixels, under {tray.least_difference(size)}")
    return bad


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
    """What lies behind a run of text: each colour that covers a quarter of its box, else the box's mean."""
    left, top, right, bottom = max(0, round(box[0])), max(0, round(box[1])), min(picture.width, round(box[2])), min(picture.height, round(box[3]))
    if right <= left or bottom <= top:
        return []
    pixels = tray.pixels(picture.crop((left, top, right, bottom)))
    common = [colour for colour, count in Counter(pixels).most_common(4) if count >= len(pixels) / 4]
    return [hexed(colour) for colour in common or [[sum(band) / len(pixels) for band in zip(*pixels)]]]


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
            if alpha < 1 or ratio < floor - 0.005:
                faint.append(f"{name}: {ink} on {back} is {ratio:.2f}:1, under {floor}")
        if found["spill"] > 2:
            cut.append(f"#{fig}: the page is {found['spill']} px taller than its window")
        cut += [f"#{fig}: an input does not hold \"{value}\"" for value in found["narrow"]]
        laid += [f"#{fig}: .{a} lies on .{b} ({w} x {h} px)" for a, b, w, h in found["overlaps"]]
    return [list(dict.fromkeys(lines)) for lines in (cut, laid, faint)]


def words(v: Variant, audit: dict) -> tuple[list[str], list[str]]:
    """(what a widget says that its model does not, the facts it leaves out)."""
    bad, left_out = [], []
    cases = [(f"{v.short}-widget-{build.slug(name)}", name, False) for name in samples.WIDGET_STATES]
    cases += [(f"{v.short}-hover-{build.slug(name)}", name, True) for name in samples.HOVER_STATES]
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
        hold = v.guard_word(model)
        if hold and not any(hold in (text or "") for text in (drawn["title"], drawn["guard"], drawn["block"])):
            bad.append(f"#{fig}: {hold} is not shown")
        expect("the age", drawn["age"], model.age_text, may_hide=True)
        expect("the status", drawn["status"], v.status(model), may_hide=True)
        expect("the message", drawn["message"], v.message(model))
        expect("the number of rows", str(len(drawn["rows"])), str(len(model.rows)))
        for row, got in zip(model.rows, drawn["rows"]):
            number = (exact if hover else whole)(row.percent)
            expect(f"{row.label}'s percent", got["percent"], f"{number}%" if number is not None else "--")
            expect("a label", got["label"], row.label)
            expect(f"{row.label}'s word", got["chip"], v.chip(model, row))
            if hover:
                expect(f"{row.label}'s reset", got["info"] or got["reset"], v.reset(row, always=True) or v.WORDS["reset"].format(clock="--"), may_hide=row.percent is None)
            else:
                expect(f"{row.label}'s reset", got["reset"], v.reset(row), may_hide=True)
        if drawn["size"][0] != 300:
            bad.append(f"#{fig}: {drawn['size'][0]} px wide, not 300")
    sizes = {name: audit["figures"].get(f"{v.short}-widget-{build.slug(name)}", {}).get("size")
             for name in ("normal3", "guard_armed", "guard_hold_session", "guard_hold_weekly")}
    if len({tuple(size) for size in sizes.values() if size}) > 1:
        bad.append(f"the guard changes the widget's size: {sizes}")
    return bad, left_out


# ── The approved pictures ────────────────────────────────────────────────────

APPROVED = (("widgets", "1.5", "widget"), ("strips", "1.5", "strip"), ("dash", "1", "dashboard"))


def compare(v: Variant, pictures: Path, folder: Path) -> tuple[list[str], list[str]]:
    """(differences, what is identical) between today's approved sheets and the approved pictures."""
    page = HERE / "build" / f"approved-{v.id}.html"
    build.write(page, build.approved(v, page.parent))
    bad, same = [], []
    for section, scale, name in APPROVED:
        node("shoot.js", page, folder / "approved", "--scale", scale, section)
        saved = folder / "approved" / f"{section}.png"
        now, then = (Image.open(path).convert("RGB") for path in (saved, pictures / f"{name}-{v.id}.webp"))
        if now.size != then.size:
            bad.append(f"{name}: {now.size} px now, {then.size} approved")
            continue
        difference = ImageChops.difference(now, then)
        pixels = sum(map(any, tray.pixels(difference)))
        if pixels:
            bad.append(f"{name}: {pixels} of {now.width * now.height} pixels differ, in the box {difference.getbbox()} (today's: {saved})")
        else:
            same.append(f"{name} {now.width} x {now.height}")
    return bad, same


def check(variant_id: str, pictures: Path | None, folder: Path, show: int) -> bool:
    """Run every check on one variant, print what it found, and return whether all of them hold."""
    began = time.monotonic()
    v = build.load(variant_id)
    page = build.build(variant_id)
    node("audit.js", page, folder)
    audit = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    have = set(audit["ids"])
    cut, laid, faint = texts(audit, folder)
    wrong, left_out = words(v, audit)
    results = [("every figure is there", [f"#{fig} is missing" for fig in build.required(v) if fig not in have] + audit["problems"]),
               ("no text is cut", cut), ("no text lies on other text", laid), ("the words and times are the model's", wrong),
               ("every text stands out from what is behind it", faint), ("the palette's rules hold", colour_rules(variant_id)),
               ("the tray's states differ", trays(v))]
    notes = []
    if left_out:
        notes.append(f"{len(left_out)} facts of the model are not shown: " + ("; ".join(left_out) if show > 99 else f"{left_out[0]} ..."))
    if pictures:
        different, same = compare(v, pictures, folder)
        results.append(("the approved figures are unchanged", different))
        if same:
            notes.append(f"0 pixels from the approved pictures: {', '.join(same)}")
    print(f"\n== {v.name}  ({len(audit['figures'])} figures, {time.monotonic() - began:.0f} s)")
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
    parser.add_argument("--only", choices=build.VARIANTS)
    parser.add_argument("--approved", type=Path, default=os.environ.get("STARBASE_APPROVED"), metavar="DIR")
    parser.add_argument("--all", action="store_true", help="show every failure, and every fact a widget leaves out")
    args = parser.parse_args()
    folder = Path(tempfile.mkdtemp(prefix="starbase-check-"))
    ok = True
    for variant_id in [args.only] if args.only else build.VARIANTS:
        ok &= check(variant_id, args.approved and Path(args.approved), folder / variant_id, 10_000 if args.all else 8)
    if ok:
        shutil.rmtree(folder, ignore_errors=True)
    if not args.only:
        fresh = build.page([build.load(vid) for vid in build.VARIANTS], HERE)
        final = HERE / "final.html"
        if not final.is_file() or final.read_text(encoding="utf-8") != fresh:
            print("\nfinal.html is older than its sources: run build.py")
    print("\nall checks hold" if ok else "\nsome checks fail")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())

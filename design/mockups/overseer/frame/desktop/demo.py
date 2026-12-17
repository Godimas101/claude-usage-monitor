"""Overseer: shows the desktop frames (frame.py) with screens in them, on a dark and on a light background.

    python demo.py <output folder> [--layers <folder>] [--scales 1,1.25,1.5,2] [--only widgets,strips,hover,colours,times]

--layers is the folder with the drawn mockups cut into layers (<colour>/<target>/full.png and labels.png, at 200%). It is not in the
repository. The sample screens and the printed label come from there. A size that has no mockup, and a run without --layers, gets
a plain textured screen. Pillow only, like frame.py.
"""
from __future__ import annotations

import argparse
import functools
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import frame as fr

DARK, LIGHT = (32, 32, 32), (243, 243, 243)
# screen plateau, lit colour
COLOURS = {"boy": ((36, 29, 11), (255, 182, 66)), "pip": ((24, 68, 22), (20, 255, 23)), "rocket": ((58, 18, 16), (242, 113, 108)),
           "hotrod": ((88, 34, 67), (255, 160, 221)), "tesla": ((15, 29, 75), (131, 163, 238))}
STALE = (207, 209, 211)
LAYERS: Path | None = None


# ---- the screens ---------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=32)
def layer(colour: str, target: str, name: str = "full") -> Image.Image | None:
    path = LAYERS / colour / target / f"{name}.png" if LAYERS else None
    return Image.open(path).convert("RGB") if path and path.is_file() else None


def plain(size: tuple[int, int], colour: str, scale: float) -> Image.Image:
    """A lit screen with nothing on it: dark edges and scan lines."""
    w, h = size
    edge = Image.new("L", size, 0)
    fade = max(2, round(min(h, 160 * scale) * .10))
    ImageDraw.Draw(edge).rectangle((fade, fade, w - fade - 1, h - fade - 1), fill=255)
    out = Image.composite(Image.new("RGB", size, COLOURS[colour][0]), Image.new("RGB", size, (4, 3, 2)),
                          edge.filter(ImageFilter.GaussianBlur(fade / 2)))
    draw, pitch = ImageDraw.Draw(out), max(2, round(3 * scale))
    for y in range(0, h, pitch):
        draw.line((0, y, w, y), fill=tuple(v * 8 // 10 for v in COLOURS[colour][0]))
    return out


def grey(screen: Image.Image) -> Image.Image:
    """The stale look: the same screen in grey."""
    value = functools.reduce(ImageChops.lighter, screen.split())
    return Image.merge("RGB", [value.point([v * c // 255 for v in range(256)]) for c in STALE])


def widget_screens(colour: str, rows: int, critical: bool) -> tuple[Image.Image, Image.Image] | None:
    """The two screens of the drawn widget at 200%. It has three rows of 90 px: for two rows the third is cut out, for four it is
    laid in twice."""
    page = layer(colour, "widget-crit" if critical else "widget")
    if page is None:
        return None
    top, bottom = (301, 391) if critical else (297, 387)
    end = 472 if critical else 468
    parts = [page.crop((20, 110, 580, top)), *[page.crop((20, top, 580, bottom))] * (rows - 2), page.crop((20, bottom, 580, end))]
    main = Image.new("RGB", (560, sum(p.height for p in parts)))
    y = 0
    for part in parts:
        main.paste(part, (0, y))
        y += part.height
    return page.crop((344, 19, 576, 79)), main


def put(canvas: Image.Image, box: fr.Box, screen: Image.Image) -> None:
    canvas.paste(screen if screen.size == box.size else screen.resize(box.size, fr.LANCZOS), box.xy)


def lamp(canvas: Image.Image, box: fr.Box, scale: float, colour: tuple[int, int, int], hollow: bool = False) -> None:
    """The lit disc is 1 px smaller than the lamp's box on every side: the dark between is the hole."""
    side, inset = box.size[0], max(1, int(scale + .5))
    mask = Image.new("L", (side * 8, side * 8), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((inset * 8, inset * 8, (side - inset) * 8 - 1, (side - inset) * 8 - 1), fill=255)
    if hollow:
        inner = inset + 1.5 * scale
        draw.ellipse((inner * 8, inner * 8, (side - inner) * 8 - 1, (side - inner) * 8 - 1), fill=0)
    canvas.paste((*colour, 255), box.xy, mask.reduce(8))


def finish(frame: fr.Frame, screens: dict[str, Image.Image], colour: tuple[int, int, int], hollow: bool = False) -> Image.Image:
    """What a skin does: screens, metal, lamp, label."""
    canvas = Image.new("RGBA", frame.size, fr.CLEAR)
    for name, box in frame.screens.items():
        put(canvas, box, screens[name])
    canvas.alpha_composite(frame.image)
    lamp(canvas, frame.lamp, frame.scale, colour, hollow)
    page = layer("boy", "widget", "labels")
    if frame.label is not None and page is not None:                  # [PLAN USAGE], drawn 98 x 17 px, its letter A faded
        room, size = frame.label, (fr._px(98, frame.scale), fr._px(17, frame.scale))
        if size[1] > room.size[1]:                                    # the hover card's smaller print
            size = size[0] * room.size[1] // size[1], room.size[1]
        mask = page.getchannel(0).crop((18, 35, 214, 69)).resize(size, fr.LANCZOS)
        a = (round(116 / 196 * size[0]), round(133 / 196 * size[0]))
        fr.print_label(canvas, frame, mask, (room.x0, (room.y0 + room.y1 - size[1]) // 2), faded=a)
    return canvas


def widget(colour: str, rows: int, scale: float, state: str = "normal") -> Image.Image:
    critical = state == "critical"
    frame = fr.widget_frame(300, 126 + 45 * rows + 2 * critical, scale)
    drawn = widget_screens(colour, rows, critical)
    if drawn:
        screens = dict(zip(("peak", "main"), drawn))
    else:
        screens = {name: plain(box.size, colour, scale) for name, box in frame.screens.items()}
    if state == "stale":
        screens = {name: grey(screen) for name, screen in screens.items()}
    return finish(frame, screens, STALE if state == "stale" else COLOURS[colour][1], state == "stale")   # critical: as on the mockup


def strip(colour: str, bar: int, scale: float, width: float | None = None) -> Image.Image:
    frame = fr.strip_frame(width or {32: 206.0, 30: 199.5}.get(bar, 224.25), bar, scale)
    box = frame.screens["main"]
    screen = None
    if width is None and bar in (48, 40, 36):                         # the drawing for 48 px; at 36 px its screen is 2 px lower
        page = layer(colour, "strip-dark48")
        cut = 2 if bar == 36 else 0
        screen = page.crop((46, 23 + cut, 430, 75 - cut)) if page else None
    elif width is None and bar in (32, 30):                           # at 32 px the drawing for 30 px, 2 px higher
        page = layer(colour, "strip-dark30")
        screen = page.crop((42, 12, 386, 50)) if page else None
    return finish(frame, {"main": screen or plain(box.size, colour, scale)}, COLOURS[colour][1])


def hover(colour: str, scale: float) -> Image.Image:
    """No mockup has a hover card: the widget's rows stand in for its words."""
    drawn = widget_screens(colour, 3, False)
    frame = fr.hover_frame(300, 219, scale)
    return finish(frame, {"main": drawn[1] if drawn else plain(frame.screens["main"].size, colour, scale)}, COLOURS[colour][1])


# ---- the sheets ------------------------------------------------------------------------------------------------------------------
def row(images: list[Image.Image], back: tuple[int, int, int], gap: int) -> Image.Image:
    out = Image.new("RGBA", (sum(i.width + gap for i in images) + gap, max(i.height for i in images) + 2 * gap), (*back, 255))
    x = gap
    for image in images:
        out.alpha_composite(image, (x, gap))
        x += image.width + gap
    return out.convert("RGB")


def stack(rows: list[Image.Image]) -> Image.Image:
    out, y = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), (90, 90, 94)), 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height
    return out


def times() -> None:
    """The first draw in a new process (files read from disk) and the cached one."""
    calls = {"widget, 4 rows": "fr.widget_frame(300, 306, 2.0)", "hover card": "fr.hover_frame(300, 260, 2.0)",
             "strip at 48 px": "fr.strip_frame(224.25, 48, 2.0)", "strip at 30 px": "fr.strip_frame(199.5, 30, 2.0)",
             "strip at 30 px, 100%": "fr.strip_frame(199.5, 30, 1.0)", "widget, 4 rows, 150%": "fr.widget_frame(300, 306, 1.5)"}
    for name, call in calls.items():
        code = (f"import sys, time; sys.path.insert(0, {str(fr.HERE)!r}); sys.dont_write_bytecode = True\n"
                f"import frame as fr\nt = time.perf_counter(); {call}; a = time.perf_counter()\n"
                f"for _ in range(200): {call}.image.copy()\nb = time.perf_counter(); print((a - t) * 1000, (b - a) * 5)")
        runs = [[float(v) for v in subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                                  check=True).stdout.split()] for _ in range(5)]
        print(f"{name:22} first {min(r[0] for r in runs):6.1f} to {max(r[0] for r in runs):6.1f} ms,"
              f" cached with a copy {max(r[1] for r in runs):5.2f} ms")


def main() -> None:
    global LAYERS
    ap = argparse.ArgumentParser(description="Shows the desktop frames with screens in them.")
    ap.add_argument("out", type=Path)
    ap.add_argument("--layers", type=Path)
    ap.add_argument("--scales", default="1,1.25,1.5,2")
    ap.add_argument("--only", default="widgets,strips,hover,colours,times")
    a = ap.parse_args()
    LAYERS = a.layers
    a.out.mkdir(parents=True, exist_ok=True)
    only = a.only.split(",")
    for scale in (float(v) for v in a.scales.split(",")):
        gap, tag = int(12 * scale), f"{scale * 100:.0f}"
        if "widgets" in only:
            shown = [widget("boy", 2, scale), widget("boy", 3, scale), widget("boy", 4, scale), widget("boy", 3, scale, "critical"),
                     widget("boy", 3, scale, "stale")]
            stack([row(shown, back, gap) for back in (DARK, LIGHT)]).save(a.out / f"widgets-{tag}.png")
        if "strips" in only:
            rows = []
            for bar in (48, 40, 36, 32, 30):
                shown = [strip("boy", bar, scale), strip("boy", bar, scale, 120)]
                rows += [row(shown, back, 0) for back in (DARK, LIGHT)]
            stack(rows).save(a.out / f"strips-{tag}.png")
        if "hover" in only:
            stack([row([hover("boy", scale)], back, gap) for back in (DARK, LIGHT)]).save(a.out / f"hover-{tag}.png")
    if "colours" in only:
        stack([row([widget(c, 3, 1.0) for c in COLOURS], DARK, 12), row([strip(c, 48, 1.0) for c in COLOURS], DARK, 12)]).save(
            a.out / "colours.png")
    if "times" in only:
        times()


if __name__ == "__main__":
    main()

"""Overseer: draws the few parts that only the desktop surfaces need. The rest comes from ../parts.

    python build_desktop_parts.py <folder with the photo sets> [--only name,name]

It uses the drawing code of ../build_parts.py, so the hover card is made of the same metal in the same light. Needs numpy and
Pillow (a design tool: the app never runs it).

    plate-desk    the left 300 px of ../parts/plate.webp. The whole plate takes 27 ms to open, this one 7 ms
    hover-head    the top of the hover card: case corners, two screws, the lamp's ring, the top of the screen's collar
    hover-foot    the bottom of the hover card: case corners with mud, the bottom of the collar
    side-left, side-right
                  the widget's sides from 64 to 152 px as they are on the approved picture: rubbed bright beside the first row.
                  The repeating sides of ../parts run under them and go on below
    widget-hair   the fine scratches under the widget's label
The two sides of the hover card are the widget's sides: the collar sits at the same place.
"""
import argparse
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
import build_parts as bp  # noqa: E402

WIDTH, HEIGHT = 300, 200                                              # the card the two parts are drawn on, CSS px
CASE, SCREEN = bp.Box(0, 0, WIDTH, HEIGHT, 14), bp.Box(7, 26, 286, HEIGHT - 26 - 8, 9)
BASE = dict(dash=False, roll=4.0, canvas=(0, 0, 1200, 800), corners=(1.0, .9, .4, .5), frame=CASE)
EDGE = [("T", 176, 26, 5.6, bp.BIG, 1), ("TR", -3, 17, 6.5, bp.WIDE, 1), ("TL", 3, 15, 5.5, bp.MID, 0),
        ("T", 70, 13, 2.8, bp.PAIR, 0), ("BR", 1, 14, 5, bp.TOOTH, 0), ("B", 196, 20, 3.4, bp.WIDE, 0)]
COLLAR = [("TR", 0, 15, 4.2, bp.MID, 1), ("T", 64, 26, 4.0, bp.BIG, 1), ("T", 200, 14, 3.4, bp.PAIR, 0),
          ("B", 168, 24, 4, bp.WIDE, 1), ("BL", 2, 12, 4, bp.TOOTH, 0)]
LABEL = (24, 6.5, 162, 13)                                            # nothing bright may lie here


def collar():
    return bp.lip(SCREEN, 1, 3.6, COLLAR, main=True)


def rail_light(y):
    """The rail is lit a little brighter at its top, like the widget's head."""
    return bp.np.where(y < 24, (1.05 - .09 * bp.np.clip(y / 24, 0, 1)) / .995, 1).astype(bp.F)


def hover_head():
    sc = bp.scene(case_jobs=EDGE, low=.1, light_fall=rail_light, rust_at=(300, 0),
                  parts=[collar(), dict(kind="screw", o=bp.disc(13.5, 13, 2.5), n=1),
                         dict(kind="screw", o=bp.disc(286.5, 13, 2.5), n=0), dict(kind="led", o=bp.disc(268, 13, 4))],
                  marks=[("f4", 206, 11, 8, 0, 0)], strokes=bp.scuffed(64, 230, 13, 22, 5, -.10),
                  rust_runs=[(196, 4, 15, 1.3, 911), (199.5, 4, 9, .8, 912)], zones=[LABEL], **BASE)
    out = bp.cut(bp.Sheet(0, 0, WIDTH, 76, 4), sc, (0, 0, WIDTH, 60), bp.widget_solid, bp.widget_mask, bp.flat_light(sc))
    return bp.ramps(out, bottom=8)


def hover_foot():
    sc = bp.scene(case_jobs=EDGE, low=.9, parts=[collar()],
                  mud=[(0, HEIGHT, 46, 12, 1.1), (WIDTH, HEIGHT, 30, 9, 1.0), (112, HEIGHT, 36, 4, .6),
                       (2, HEIGHT - 34, 5, 22, .6)], **BASE)
    out = bp.cut(bp.Sheet(0, HEIGHT - 76, WIDTH, 76, 4), sc, (0, HEIGHT - 60, WIDTH, 60), bp.widget_solid, bp.widget_mask)
    return bp.ramps(out, top=8)


def side(left):
    """No big losses here: those are pieces of their own (parts.json, chains)."""
    x = 0 if left else 288
    box = (x, 64, 12, 88)
    sc = bp.scene(frame=bp.WCASE, case_jobs=bp.WJOBS, low=.35, parts=[bp.lip(bp.WMAIN, 1, 3.6, bp.WLIP, main=True)], **bp.WSC)
    out = bp.cut(bp.Sheet(*bp.around((0 if left else 276, 64, 24, 88), 14, bp.WCASE), 4), sc, box, bp.widget_solid, bp.widget_mask)
    return bp.ramps(out, top=6, bottom=8)


def widget_hair():
    thin = [(line, width, amount * .7) for line, width, amount in bp.bundle(51, 98, 38, 3, -.30)]
    sc = dict(strokes=thin, light_fall=bp.widget_fall, **bp.WSC)
    return bp.ramps(bp.cut(bp.Sheet(74, 24, 48, 28, 4), bp.scene(**{**sc, "corners": None, "low": .1}), (80, 30, 36, 16)), 2, 2, 2, 2)


def main():
    ap = argparse.ArgumentParser(description="Draws the parts that only the desktop surfaces need.")
    ap.add_argument("photos", type=Path, help="the folder with the CC0 photo sets (../SOURCES.json)")
    ap.add_argument("--only", default="", help="names, with commas")
    a = ap.parse_args()
    bp.TEX = a.photos
    bp.check_photos(a.photos)
    out = HERE / "parts"
    out.mkdir(exist_ok=True)
    only = [n for n in a.only.split(",") if n]

    def save(name, image):
        image.save(out / f"{name}.webp", "WEBP", lossless=True, quality=100, method=6)
        print(f"{name:12} {image.width} x {image.height} px, {(out / f'{name}.webp').stat().st_size / 1024:.1f} KB")

    if not only or "plate-desk" in only:
        with Image.open(HERE.parent / "parts" / "plate.webp") as plate:
            save("plate-desk", plate.convert("RGB").crop((0, 0, WIDTH * bp.OUT, plate.height)))
    for name, draw in (("hover-head", hover_head), ("hover-foot", hover_foot), ("side-left", lambda: side(True)),
                       ("side-right", lambda: side(False)), ("widget-hair", widget_hair)):
        if not only or name in only:
            save(name, Image.fromarray(bp.to_bytes(draw())))


if __name__ == "__main__":
    main()

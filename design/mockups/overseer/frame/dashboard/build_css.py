"""Overseer: writes the long lists in frame.css (between its BEGIN and END marks) from ../parts.json.

    python build_css.py            # rewrites frame.css in place
    python build_css.py --check    # exit 1 if frame.css is not up to date

Five lists, each a custom property: the parts as url(), the losses along the case's four edges, the marks on the bare header and
on the bare footer, and the bites in the main screen's collar. Everything else in frame.css is written by hand. Standard library only.

How a piece knows that it does not fit, without a script: in background-position, 100% is the surface's length minus the
picture's. A piece at X that must end U before the far end fits while X + U <= 100%. When it does not, clamp() pushes it
far outside the surface in one go, so a piece is never cut and nothing else moves.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAYOUT = json.loads((HERE.parent / "parts.json").read_text(encoding="utf-8"))
PARTS = LAYOUT["parts"]
WIDEST, TALLEST = 5120, 2160        # the chains are written out for a window of this size, CSS px
SKIP = ("widget", "strip")          # parts the dashboard does not use


def _names(stem, letters):
    return [f"{stem}-{x}" for x in letters.split()]


# Longer lists than parts.json has. Its lists start again after three pieces, and in a tall or a wide window the biggest loss
# is then seen twice. Up to 1200 x 760 both give the same picture; beyond it the biggest pieces come back late, at uneven gaps.
LONGER = {
    "left": (_names("loss-left", "a b c a c a b c a c"), [12, 32, 64, 40, 96, 28, 172, 54, 110]),
    "right": (_names("loss-right", "a b c b c b a c b"), [16, 88, 52, 118, 44, 90, 70, 130]),
    "main bottom": (_names("bite-bottom", "a b a b b a b"), [337, 276, 150, 470, 380, 610, 290, 520]),
}
# Mud on the roll of the bottom edge of a wide window: it breaks the edge's own pattern, which comes back every 720 px.
SILT = {"from": 700, "until": 420, "pieces": ["ledge-c", "ledge-b", "ledge-a", "ledge-c", "ledge-a", "ledge-b"],
        "gaps": [190, 340, 130, 410, 260, 90, 380]}
# Bright chips that the eye finds again: each is laid once, with the first piece that carries it.
ONCE = {"rub-a", "rub-b", "flake-d", "twin"}


def longer(c, key):
    return {**c, "pieces": LONGER[key][0], "gaps": LONGER[key][1]} if key in LONGER else c


def num(v):
    return f"{v:g}"


def place(at, until):
    """The place of a piece along its edge: `at`, or far outside when less than `until` is left behind it."""
    return f"calc({num(at)}px + clamp(0px, ({num(at + until)}px - 100%) * 1e5, 9999px))"


def layer(name, x, y):
    p = PARTS[name]
    return f"var(--os-{name}) {x} {y} / {p['w']}px {p['h']}px no-repeat border-box"


def chain(c, side, longest, start=0, end=0, off=0):
    """One chain as background layers, riders first (they lie on top). The surface that carries it starts `start` px after
    the case's own edge and stops `end` px before the other one; `off` = its distance from the side it belongs to."""
    flat = side in ("top", "bottom")
    size = "w" if flat else "h"
    pos, i, pieces, riders, seen = c["from"], 0, [], [], set()
    while True:
        pos += c["gaps"][i % len(c["gaps"])]
        name = c["pieces"][i % len(c["pieces"])]
        long = PARTS[name][size]
        if pos + long > longest - c["until"]:
            break
        along = place(pos - start, c["until"] - end)
        far = f"calc(100% {'-' if off > 0 else '+'} {abs(off)}px)" if off else "100%"
        pieces.append(layer(name, along, far if side == "bottom" else "0") if flat
                      else layer(name, far if side == "right" else "0", along))
        for rider, dx, dy in c.get("riders", {}).get(name, []):
            r = PARTS[rider]
            if rider in ONCE & seen:
                continue
            seen.add(rider)
            if flat:                # a rider goes with its piece: the same end, whatever its own length is
                riders.append(layer(rider, place(pos - start + dx, c["until"] - end + long - r["w"] - dx), num(dy) + "px"))
            else:
                across = f"{num(dx)}px" if side == "left" else f"calc(100% - {num(PARTS[name]['w'] - dx - r['w'])}px)"
                riders.append(layer(rider, across, place(pos - start + dy, c["until"] - end + long - r["h"] - dy)))
        pos += long
        i += 1
    return riders + pieces


# The bare header (.os-gap, the stretch between the brand and the LINK screen, with the gauges in its middle).
# Its sheet starts 60 px before the element and ends 20 px behind it; the three gauges are 234 px wide together.
BEFORE, BEHIND, HALF = 60, 20, 117
# name, x from the element's left end, y from the window's top, the room it needs before the first gauge
FROM_LEFT = [("gouge", -27, 8, 104), ("hair-d", -51, 22, 32)]
# name, x from the middle, y, the room it needs: to the right end (x > 0) or to the left end (x < 0)
FROM_MIDDLE = [("flake-a", -161, 57, 0), ("ledge-a", -281, 60, -60), ("scuff", 121, 20, 52), ("hair-a", 195, 24, 46)]
# A wide window has more bare metal: mud on the seam, flakes and hairlines, as much of them as the approved header has, each side
# in its own order. The scuff and the gouge stay single. A ledge's y puts its own seam on the header's: 60 for a, 62 for b and c.
WIDE_LEFT = [("ledge-b", 170, 62), ("hair-b", 292, 10), ("flake-b", 415, 26), ("ledge-a", 452, 60), ("smear", 505, 34),
             ("flake-d", 690, 20), ("hair-c", 742, 40), ("flake-c", 905, 14), ("ledge-c", 905, 62), ("crumbs-a", 985, 30),
             ("hair-a", 1130, 20), ("ledge-a", 1180, 60), ("rub-c", 1342, 44), ("hair-b", 1610, 30), ("ledge-b", 1660, 62),
             ("crumbs-b", 1850, 12), ("ledge-c", 1985, 62), ("hair-c", 2080, 24)]
WIDE_RIGHT = [("ledge-c", 262, 62), ("hair-d", 402, 44), ("flake-a", 470, 34), ("ledge-a", 505, 60), ("twin", 596, 14),
              ("crumbs-a", 715, 14), ("hair-c", 801, 18), ("ledge-b", 962, 62), ("hair-b", 1042, 38), ("crumbs-b", 1120, 50),
              ("flake-d", 1214, 36), ("ledge-c", 1290, 62), ("smear", 1460, 8), ("ledge-a", 1580, 60), ("hair-a", 1665, 30),
              ("hair-d", 1930, 16), ("ledge-b", 2050, 62), ("rub-c", 2140, 40)]

# The bare footer of a wide window: the four screens stop at 260 px each, and the metal behind them, up to the knob, is bare.
# name, x from the left end of DATA HEALTH, y from 71 px above the window's bottom. A ledge lies on the footer's seam.
FOOT = [("flake-a", 1236, 18), ("hair-c", 1318, 33), ("ledge-c", 1352, 43), ("crumbs-a", 1496, 10), ("hair-b", 1640, 12),
        ("ledge-a", 1684, 41), ("rub-c", 1806, 22), ("flake-c", 1985, 26), ("hair-a", 2120, 8), ("ledge-b", 2196, 43),
        ("flake-d", 2318, 14), ("crumbs-b", 2475, 18), ("ledge-c", 2590, 43), ("hair-d", 2745, 20), ("flake-b", 2890, 12),
        ("ledge-a", 2985, 41), ("hair-c", 3130, 18), ("flake-a", 3290, 24)]


def gap_marks():
    """In the gap, 50% is half its sheet's length minus half the picture's: every place and every limit is written with it."""
    def lay(name, start, need, y):
        half = PARTS[name]["w"] / 2
        push = f"clamp(0px, ({num(need - half)}px - 50%) * 1e5, 9999px)"
        return layer(name, f"calc({start(half)} + {push})", f"{y}px")
    out = []
    for name, x, y, room in FROM_LEFT + [(n, x, y, PARTS[n]["w"] + 20) for n, x, y in WIDE_LEFT]:
        out.append(lay(name, lambda h, x=x: f"{x + BEFORE}px", x + room + HALF + (BEFORE + BEHIND) / 2, y))
    for name, x, y, room in FROM_MIDDLE + [(n, x, y, PARTS[n]["w"] + 8) for n, x, y in WIDE_RIGHT]:
        need = x + room - BEHIND if x > 0 else -x - 12 + room
        out.append(lay(name, lambda h, x=x: f"50% {h + (BEFORE - BEHIND) / 2 + x:+g}px".replace("+", "+ ").replace("-", "- "), need + (BEFORE + BEHIND) / 2, y))
    return out


def foot_marks():
    return [layer(name, place(x, 12), f"{y}px") for name, x, y in FOOT]


def lists():
    dash = LAYOUT["dashboard"]
    main, rim = dash["main"]["box"], dash["main"]["outset"]
    out = [f"  --os-{n}: url(\"../{p['file']}\");" for n, p in PARTS.items() if not n.startswith(SKIP)]
    case = [q for s in ("top", "right", "bottom", "left")
            for q in chain(longer(dash["chains"][s], s), s, WIDEST if s in ("top", "bottom") else TALLEST)]
    case += chain(SILT, "bottom", WIDEST, off=-8)
    below = 30                      # how far the collar's upper box reaches below the main screen (frame.css)
    x0, x1 = main["left"] - rim, main["right"] - rim
    y0, y1 = main["top"] - rim, main["bottom"] - below
    bites = [q for s in ("top", "right", "bottom", "left")
             for q in chain(longer(dash["main"]["chains"][s], "main " + s), s, WIDEST if s in ("top", "bottom") else TALLEST,
                            *((x0, x1) if s in ("top", "bottom") else (y0, y1)), off=below - 12 if s == "bottom" else 0)]
    return {"parts": "\n".join(out),
            "losses": "  --os-losses:\n    " + ",\n    ".join(case) + ";",
            "gap marks": "  --os-gap-marks:\n    " + ",\n    ".join(gap_marks()) + ";",
            "foot marks": "  --os-foot-marks:\n    " + ",\n    ".join(foot_marks()) + ";",
            "bites": "  --os-bites:\n    " + ",\n    ".join(bites) + ";"}


def main():
    path = HERE / "frame.css"
    old = text = path.read_text(encoding="utf-8")
    for name, body in lists().items():
        a, b = f"  /* BEGIN {name} */\n", f"\n  /* END {name} */"
        head, rest = text.split(a)
        text = head + a + body + b + rest.split(b, 1)[1]
    if "--check" in sys.argv:
        sys.exit(0 if text == old else "frame.css is not up to date: run build_css.py")
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"frame.css: {len(text.encode())} bytes")


if __name__ == "__main__":
    main()

"""The two marks, as plain geometry: one list of polygons per mark, shared by the mockups (inline SVG) and by
build_figures.py (Pillow). Pillow draws straight edges only, so every curve is a dense polyline here.
Screen geometry: 0 degrees is straight up, angles grow clockwise, y grows down.

Trefoil (radiation): a central disc and three 60-degree blades, 120 degrees apart, one pointing down (centred at
180, 60 and -60 degrees). Proportions used here: disc radius 0.2 R, blades from 0.5 R to R. These radii are the
kit's choice, not checked against the ISO 361 text.

Thumb (thumbs-up): our own silhouette on a 24 by 24 grid, straight edges only, in two parts: a cuff (4.5 x 10.5 units) and,
1.5 units to its right, a fist (15 x 12) whose thumb rises 9 units above the knuckles, tapering from 7.5 to 5.25 units and
leaning 3 units to the right. Corners cut by 1.5 units, no finger lines: at 16 px they vanish. Every level and upright edge is
on a multiple of 1.5 units, a whole pixel at 16 px (1x and 2x). The ink spans 1.5..22.5 on both axes, centred in its box.
No face, no hair, no character.
"""
import math

TREFOIL_DISC = 0.20
TREFOIL_INNER = 0.50
TREFOIL_BLADES = (180, 60, -60)     # centres of the three blades, degrees
ARC_STEPS = 24                      # points per arc of a blade edge
DISC_STEPS = 48

THUMB = [
    [(1.5, 12), (6, 12), (6, 22.5), (1.5, 22.5)],                                       # the cuff
    [(7.5, 12), (10.5, 3), (12, 1.5), (14.25, 1.5), (15.75, 3), (15, 10.5), (21, 10.5),  # the thumb, then the fist
     (22.5, 12), (22.5, 21), (21, 22.5), (9, 22.5), (7.5, 21)],
]


def _pt(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def trefoil_polys(cx, cy, R, disc=TREFOIL_DISC, inner=TREFOIL_INNER):
    """Polygons in the same units as R: the disc first, then the three blades. The tray icon passes its own inner radius."""
    polys = [[_pt(cx, cy, disc * R, 360 * k / DISC_STEPS) for k in range(DISC_STEPS)]]
    for c in TREFOIL_BLADES:
        outer = [_pt(cx, cy, R, c - 30 + 60 * k / ARC_STEPS) for k in range(ARC_STEPS + 1)]
        inner_arc = [_pt(cx, cy, inner * R, c + 30 - 60 * k / ARC_STEPS) for k in range(ARC_STEPS + 1)]
        polys.append(outer + inner_arc)
    return polys


def thumb_polys(x0, y0, size):
    """The thumb's two polygons (the cuff, then the hand) scaled into a square of `size` at (x0, y0)."""
    s = size / 24.0
    return [[(x0 + x * s, y0 + y * s) for x, y in poly] for poly in THUMB]


def svg_path(polys):
    """A path d for a list of polygons (fill-rule evenodd is not needed: the blades do not overlap the disc)."""
    out = []
    for poly in polys:
        out.append("M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in poly) + "Z")
    return "".join(out)


def trefoil_svg(size, cls="trefoil"):
    polys = trefoil_polys(12, 12, 11.5)
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true">'
            f'<path d="{svg_path(polys)}"/></svg>')


def thumb_svg(size, cls="thumb"):
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true">'
            f'<path d="{svg_path(thumb_polys(0, 0, 24))}"/></svg>')

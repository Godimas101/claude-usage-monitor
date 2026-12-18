"""The two marks, as plain geometry: one list of polygons per mark, shared by the mockups (inline SVG) and by
build_figures.py (Pillow). Pillow draws straight edges only, so every curve is a dense polyline here.
Screen geometry: 0 degrees is straight up, angles grow clockwise, y grows down.

Trefoil (radiation): a central disc and three 60-degree blades, 120 degrees apart, one pointing down (centred at
180, 60 and -60 degrees). Proportions used here: disc radius 0.2 R, blades from 0.5 R to R. These radii are the
kit's choice, not checked against the ISO 361 text.

Thumb (thumbs-up): our own silhouette on a 24 by 24 grid, straight edges only, with finger gaps (polish 1). No face, no hair, no character.
"""
import math

TREFOIL_DISC = 0.20
TREFOIL_INNER = 0.50
TREFOIL_BLADES = (180, 60, -60)     # centres of the three blades, degrees
ARC_STEPS = 24                      # points per arc of a blade edge
DISC_STEPS = 48

THUMB = [(6, 13), (6, 4), (7, 2), (9, 2), (10, 4), (10, 9), (18.5, 9), (20, 10), (20, 12), (17.5, 12.6), (20, 13.4),
         (20, 15.6), (17.5, 16.2), (20, 17), (20, 19.2), (18.5, 20), (18, 22), (10, 22), (8, 21.5), (6, 21)]
# finger gaps: three notches on the right edge (between the index, middle, ring and little fingers), 2.5 units deep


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
    """The thumb silhouette scaled into a square of `size` at (x0, y0)."""
    s = size / 24.0
    return [[(x0 + x * s, y0 + y * s) for x, y in THUMB]]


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

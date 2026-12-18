# Overseer: the screen texture, recipe T3 at the 75% level, as the style guide's kit drew it (texture.py, round 2), unchanged
# but for where it reads the colours (overseer.json, through palette.py) and where it writes. The Pillow twin of the CSS in
# overseer.css (.scr); the skin ports it (ticket #77). Pillow only, no numpy. Deterministic: every random value comes from an
# integer hash of (x, y, seed), never from random.* or the clock.
#     python texture.py <folder>     writes the three noise tiles and the four recipes (T1 to T4) there
# The dashboard's frame already carries the grain tile it uses (frame/dashboard/noise-grain.png).
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
import palette  # noqa: E402

HERE = Path(__file__).resolve().parent
REF_H = 1040          # height of the reference screen (the local reference image's screen box, 1040 px tall)
SEED = 20261120

# the hue of each variant: its accent in overseer.json
HUES = {vid: palette.colours(vid)["accent"] for vid in palette.VARIANTS}
LEVELS = {"100": 1.0, "75": 0.75, "55": 0.55}
RECIPES = {
    "T1": dict(grain=False, scan=False, streak=False, scratch=False),
    "T2": dict(grain=True, scan=False, streak=False, scratch=False),
    "T3": dict(grain=True, scan=True, streak=False, scratch=False),
    "T4": dict(grain=True, scan=True, streak=True, scratch=True),
}

# Parameters. Relative values are fractions of the screen height (H, device px)
# unless marked. "const" = same at every size.
P = dict(
    vig_fade=0.11,        # fade band width, fraction of H (scales with H); polish 2: was 0.10. Outer-10% ring median / centre median: reference 0.413, 0.10 gave 0.470 (too light), 0.11 gives about 0.41 (see polish-2.md)
    vig_floor=0.05,       # brightness at the very edge, fraction of plateau (const)
    light=(0.56, 0.36),   # bright spot, screen fractions (const)
    light_lift=0.06,      # lift at the bright spot (const)
    mottle_sd=0.04,       # relative sd (const). Review: the reference at our scale (600/1040) measures 0.036 to 0.039 of its plateau (blur 2 minus blur 10); 0.10 measured 0.09 to 0.10 in the mockups (2.5 times too strong)
    mottle_cell=16,       # cell at REF_H px, scaled by H, min 3 device px
    grain_sd=0.05,        # relative sd (const); grain is 1 device px. Review: the reference grain is about 0.049 of its plateau (texture research); 0.06 with the strong mottle read about 1.8 times the reference
    grain_blur=0.5,       # px (const)
    scan_dw=0.35,         # dark band as fraction of the pitch (const)
    scan_depth=0.18,      # dark band depth vs peak (const)
    streak_sd=0.02,       # relative sd of column streaks (const)
    streak_cell=24,       # vertical cell at REF_H px, scaled by H, min 4 device px
    scratch_per_area=8.0 / (280 * 160),  # scratches per device px of area (scales with area)
    scratch_len=(8, 22),  # px at REF_H, scaled by H, min 3 device px
    scratch_add=0.06,     # added brightness, fraction of the hue (const)
)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb2hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in c)


def palette_plateau(vid):
    """The plateau of a variant from overseer.json (the one source the CSS also reads)."""
    return hex2rgb(palette.colours(vid)["screen_plateau"])


def plateau(hue, level=1.0):
    """Centre tint at a level. Pip gives #1e5a1f (reference #1e5a28).

    A pure mix toward black gives Pip (7, 90, 8), too little red and blue.
    The reference has a grey lift, so: 0.255 * hue + 25 (a neutral grey),
    then the level scales it. Edge goes to near black through the vignette.
    """
    return tuple((c * 0.2553 + 25.0) * level for c in hex2rgb(hue))


def smooth(t):
    return t * t * (3 - 2 * t)


def hash_u(x, y, seed):
    """Integer hash to [0, 1). Same on every platform."""
    h = ((x * 0x27D4EB2D) ^ (y * 0x165667B1) ^ (seed * 0x9E3779B9)) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x2C1B3C6D) & 0xFFFFFFFF
    h ^= h >> 12
    h = (h * 0x297A2D39) & 0xFFFFFFFF
    h ^= h >> 15
    return h / 4294967296.0


def edge_profile(n, fade, floor):
    out = []
    for i in range(n):
        d = min(i + 0.5, n - i - 0.5)
        t = min(1.0, d / fade)
        out.append(floor + (1.0 - floor) * smooth(t))
    return out


def coarse_field(W, H, cell, seed, tag, cell_y=None):
    """Random 0..255 field, bicubic-upsampled from a grid of hash values."""
    cell_y = cell_y or cell
    gw = int(math.ceil(W / cell)) + 2
    gh = int(math.ceil(H / cell_y)) + 2
    small = Image.new("L", (gw, gh))
    small.putdata([int(hash_u(i, j, seed + tag) * 255.99) for j in range(gh) for i in range(gw)])
    big = small.resize((gw * cell, gh * cell_y), Image.Resampling.BICUBIC)
    # the grid starts one cell in, so every pixel sits inside the grid
    return list(big.crop((cell, cell_y, cell + W, cell_y + H)).getdata())


def scan_rows(H, pitch, dw, depth):
    """Row factors for dark bands every `pitch` px (may be fractional).

    Each dark band covers dw * pitch px. A row's darkness is its covered share.
    """
    out = []
    for y in range(H):
        a, b = float(y), y + 1.0
        k0 = int(a // pitch)
        cov = 0.0
        for k in (k0, k0 + 1):
            s0 = k * pitch
            s1 = s0 + dw * pitch
            cov += max(0.0, min(b, s1) - max(a, s0))
        out.append(1.0 - depth * min(1.0, cov))
    return out


def render(recipe, level, hue, css_w, css_h, dpr=1.0, pitch_css=3, seed=SEED, want_scratch_mask=False, base=None):
    """Draw one screen. css_w/css_h are CSS px; the image is css * dpr device px.

    pitch_css is the scan-line pitch in CSS px (the look is set in CSS px, so at
    1.5x a 3 px pitch becomes 4.5 device px, drawn with coverage).
    """
    cfg = RECIPES[recipe]
    W = int(round(css_w * dpr))
    H = int(round(css_h * dpr))
    base = tuple(base) if base is not None else plateau(hue, level)
    hr, hg, hb = hex2rgb(hue)
    fade = max(2.0, P["vig_fade"] * H)
    vx = edge_profile(W, fade, P["vig_floor"])
    vy = edge_profile(H, fade, P["vig_floor"])
    lx, ly = P["light"]
    # light lift per pixel (multiplier)
    lift = []
    for y in range(H):
        ny = (y + 0.5) / H
        for x in range(W):
            nx = (x + 0.5) / W
            lift.append(1.0 + P["light_lift"] * max(0.0, 1.0 - 2.0 * math.hypot(nx - lx, ny - ly)))
    n = W * H
    mot = grn = stk = None
    if cfg["grain"]:
        cell = max(3, int(round(P["mottle_cell"] * H / REF_H)))
        raw = coarse_field(W, H, cell, seed, 11)
        mot = [(v - 127.5) / 73.6 * P["mottle_sd"] for v in raw]
        # grain: hash noise, 1 px, lightly blurred, renormalised to the target sd
        gi = Image.new("L", (W, H))
        gi.putdata([int(128 + (hash_u(x, y, seed + 7) - 0.5) * math.sqrt(12) * 127.0)
                    for y in range(H) for x in range(W)])
        gi = gi.filter(ImageFilter.GaussianBlur(P["grain_blur"]))
        gv = [(v - 128.0) / 127.0 for v in gi.getdata()]
        sd = math.sqrt(sum(v * v for v in gv) / len(gv)) or 1.0
        k = P["grain_sd"] / sd
        grn = [v * k for v in gv]
    if cfg["streak"]:
        scell = max(4, int(round(P["streak_cell"] * H / REF_H)))
        cols = Image.new("L", (W, int(math.ceil(H / scell)) + 2))
        cols.putdata([int(hash_u(x, j, seed + 29) * 255.99)
                      for j in range(cols.size[1]) for x in range(W)])
        big = cols.resize((W, cols.size[1] * scell), Image.Resampling.BICUBIC)
        stk = [(v - 127.5) / 73.6 * P["streak_sd"] for v in big.crop((0, scell, W, scell + H)).getdata()]
    scratch = None
    if cfg["scratch"]:
        scratch = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(scratch)
        count = int(round(P["scratch_per_area"] * W * H))
        s = H / REF_H
        lo, hi = P["scratch_len"]
        for i in range(count):
            x0 = hash_u(i, 1, seed + 41) * W
            y0 = hash_u(i, 2, seed + 41) * H
            ang = math.radians(-35 + 20 * hash_u(i, 3, seed + 41))
            ln = max(3.0, (lo + (hi - lo) * hash_u(i, 4, seed + 41)) * s)
            dr.line([(x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln)], fill=255, width=1)
    rows = scan_rows(H, pitch_css * dpr, P["scan_dw"], P["scan_depth"]) if cfg["scan"] else [1.0] * H
    sc_list = list(scratch.getdata()) if scratch is not None else None
    data = []
    add_k = P["scratch_add"] * level
    i = 0
    for y in range(H):
        fy = rows[y] * vy[y]
        for x in range(W):
            m = 1.0
            if mot is not None:
                m += mot[i] + grn[i]
            if stk is not None:
                m += stk[i]
            mod = fy * vx[x] * lift[i] * m
            r = base[0] * mod
            g = base[1] * mod
            b = base[2] * mod
            if sc_list is not None and sc_list[i]:
                a = sc_list[i] / 255.0 * add_k
                r += a * hr
                g += a * hg
                b += a * hb
            data.append((max(0, min(255, int(r + 0.5))),
                         max(0, min(255, int(g + 0.5))),
                         max(0, min(255, int(b + 0.5)))))
            i += 1
    img = Image.new("RGB", (W, H))
    img.putdata(data)
    return img



def wrap_mottle(T, cell, seed):
    """Mottle for the CSS tile: hash values on a grid of T/cell cells, bilinear with a smoothstep, wrapping at the tile
    edge so the 256 px tile repeats without a seam. Same scale as render()'s mottle (sd = P['mottle_sd'])."""
    n = T // cell
    grid = [[hash_u(i, j, seed) for i in range(n)] for j in range(n)]
    out = []
    for y in range(T):
        fy = (y + 0.5) / cell - 0.5
        j0 = math.floor(fy)
        ty = smooth(fy - j0)
        for x in range(T):
            fx = (x + 0.5) / cell - 0.5
            i0 = math.floor(fx)
            tx = smooth(fx - i0)
            a = grid[j0 % n][i0 % n]
            b = grid[j0 % n][(i0 + 1) % n]
            c = grid[(j0 + 1) % n][i0 % n]
            d = grid[(j0 + 1) % n][(i0 + 1) % n]
            v = (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty
            out.append((v - 0.5) / 0.2886 * P["mottle_sd"])
    return out


def brightest_pixel(vid, recipe="T3", sizes=((280, 160), (1160, 600))):
    """The brightest rendered point (Pillow, relative luminance) of one variant's screen at the widget and dashboard
    sizes, with the palette's plateau. Returns the hex colour. Text is not drawn here."""
    best = (-1.0, None)
    hue = HUES[vid]
    for w, h in sizes:
        im = render(recipe, 1.0, hue, w, h, dpr=1.0, pitch_css=3, base=palette_plateau(vid))
        for px in im.getdata():
            lum = (0.2126 * px[0] + 0.7152 * px[1] + 0.0722 * px[2])
            if lum > best[0]:
                best = (lum, px)
    return rgb2hex(best[1])


# ---- noise tiles for screen.css (seeded; same numbers as the recipe) ----------------------------------------

def write_noise_tiles(out=HERE):
    """Write noise-grain.png, noise-streak.png and noise-scratch.png (256 px, seamless) beside screen.css."""
    T = 256
    def tile(cell, tag):
        vals = [int(hash_u(x, y, SEED + tag) * 255.99) for y in range(T) for x in range(T)]
        return vals
    # grain + mottle as signed field, alpha = |value| (white for lift, black for dip)
    grain = Image.new("L", (T, T))
    grain.putdata([int(128 + (hash_u(x, y, SEED + 7) - 0.5) * math.sqrt(12) * 127.0) for y in range(T) for x in range(T)])
    grain = grain.filter(ImageFilter.GaussianBlur(P["grain_blur"]))
    gv = [(v - 128.0) / 127.0 for v in grain.getdata()]
    sd = math.sqrt(sum(v * v for v in gv) / len(gv)) or 1.0
    eps = [v * P["grain_sd"] / sd for v in gv]
    def to_rgba(vals, pos, neg):
        px = []
        for e in vals:
            if e >= 0:
                px.append((255, 255, 255, min(255, int(round(e * pos * 255)))))
            else:
                px.append((0, 0, 0, min(255, int(round(-e * neg * 255)))))
        im = Image.new("RGBA", (T, T))
        im.putdata(px)
        return im
    mot = wrap_mottle(T, 8, SEED + 11)
    eps = [e + m for e, m in zip(eps, mot)]
    to_rgba(eps, 0.545, 1.0).save(out / "noise-grain.png")
    colvals = [int(hash_u(x, j, SEED + 29) * 255.99) for j in range(T // 32) for x in range(T)]
    blk = [[(v - 127.5) / 73.6 * P["streak_sd"] for v in colvals[j * T:(j + 1) * T]] for j in range(T // 32)]
    streak = []
    for y in range(T):
        streak.extend(blk[(y // 32) % (T // 32)])
    to_rgba(streak, 0.545, 1.0).save(out / "noise-streak.png")
    scr = Image.new("L", (T, T), 0)
    dr = ImageDraw.Draw(scr)
    count = int(round(P["scratch_per_area"] * T * T))
    lo, hi = P["scratch_len"]
    for i in range(count):
        x0 = hash_u(i, 1, SEED + 41) * T
        y0 = hash_u(i, 2, SEED + 41) * T
        ang = math.radians(-35 + 20 * hash_u(i, 3, SEED + 41))
        ln = lo + (hi - lo) * hash_u(i, 4, SEED + 41)
        dr.line([(x0, y0), (x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln)], fill=255, width=1)
    rgba = Image.new("RGBA", (T, T), (255, 255, 255, 0))
    rgba.putalpha(scr)
    rgba.save(out / "noise-scratch.png")
    return count


# ---- the figure: the four recipes at the widget size, Pip at 75% ----------------------------------------

def figure_sheet(out_path):
    """T1 to T4 side by side at 280 x 160 CSS px, default hue at the 75% level, drawn in Pillow. Returns the image."""
    hue = HUES[next(iter(HUES))]
    base = palette_plateau(next(iter(HUES)))   # the palette's plateau is already at the 75% level
    cell_w, cell_h, gap = 280, 160, 16
    sheet = Image.new("RGB", (cell_w * 2 + gap * 3, cell_h * 2 + gap * 3 + 22), (13, 13, 15))
    d = ImageDraw.Draw(sheet)
    for k, rec in enumerate(["T1", "T2", "T3", "T4"]):
        im = render(rec, 1.0, hue, cell_w, cell_h, dpr=1.0, pitch_css=3, base=base)
        x = gap + (k % 2) * (cell_w + gap)
        y = gap + (k // 2) * (cell_h + gap + 22)
        sheet.paste(im, (x, y + 22))
        d.text((x, y + 4), rec, fill=(230, 230, 230))
    return sheet


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python texture.py <folder>")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    n = write_noise_tiles(out)
    print("noise tiles written, scratches", n)
    figure_sheet(out / "texture-recipes.png").save(out / "texture-recipes.png")
    print("wrote texture-recipes.png")

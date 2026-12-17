"""Overseer: builds the parts of the weathered instrument case.

    python build_parts.py <folder with the photo sets> [--out parts] [--only name,name]

The folder holds the CC0 photo sets listed in SOURCES.json, as <id>/<id>_<Map>.jpg. They are not in the repository. Every file
is checked against its sha256 first. Needs numpy and Pillow (this is a design tool: the app never runs it).

How it works. The case is a height map in CSS px: a rolled edge, seams, a cast collar round every screen, key pockets, a knob in
its dial, screws, a gouge. One light from the top left shades it. What sits on it is cut out of photographs: lost paint, steel,
rust, soot, dirt and mud. The same code drew the approved picture in one piece. Here it draws each part alone on the same bare
plate, at the place it has in that picture, so the noise and the flakes are the same ones. A part is then the difference between
"with" and "without": colour and alpha, laid over the plate with a plain alpha composite.

A part that repeats is drawn with noise and photographs that wrap round at its period. It holds nothing remarkable: the big
losses are pieces of their own. Every random number is seeded. parts.json says where each part goes.
"""
import argparse
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
F = np.float32
OUT = 2                      # output px per CSS px
PLATE = (1024, 256)          # the period of the bare plate, CSS px
TEX = None                   # the folder of photo sets, set by main()


# ---- numbers and colour ----------------------------------------------------------------------------------------------
def rng(seed):
    return np.random.Generator(np.random.PCG64(seed))


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], F) / 255


def lin(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(F)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055).astype(F)


def step(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return (t * t * (3 - 2 * t)).astype(F)


def mix(a, b, m):
    return a + (b - a) * m[..., None]


def blur(a, s):
    """Gaussian blur, sigma in px, the border repeated outwards."""
    if s <= 0:
        return a
    if a.ndim == 3:
        return np.dstack([blur(a[..., i], s) for i in range(a.shape[2])])
    r = max(1, int(3 * s + .5))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k = (k / k.sum()).astype(F)
    n = len(k)

    def along(m):
        p = np.pad(m, ((r, r), (0, 0)), "edge")
        size = p.shape[0] + n - 1
        f = np.fft.rfft(p, size, axis=0) * np.fft.rfft(k, size)[:, None]
        return np.fft.irfft(f, size, axis=0)[2 * r:2 * r + m.shape[0]].astype(F)
    return along(along(a).T).T


def fade5(t):
    return t ** 3 * (t * (t * 6 - 15) + 10)


@lru_cache(64)
def grid_noise(shape, cell, seed, octaves):
    """Value noise on a pixel grid, 0..1. It breaks up the edge of the lost paint."""
    out, amp, tot = np.zeros(shape, F), 1.0, 0.0
    h, w = shape
    for o in range(octaves):
        c = max(1.0, cell / 2 ** o)
        g = rng(seed + 101 * o).random((int(h / c) + 3, int(w / c) + 3), F)
        y, x = np.arange(h) / c, np.arange(w) / c
        j, i = y.astype(int), x.astype(int)
        ty, tx = fade5((y - j)[:, None]), fade5((x - i)[None, :])
        a, b, d, e = g[j][:, i], g[j][:, i + 1], g[j + 1][:, i], g[j + 1][:, i + 1]
        out += amp * ((a * (1 - tx) + b * tx) * (1 - ty) + (d * (1 - tx) + e * tx) * ty).astype(F)
        tot += amp
        amp *= .5
    return out / tot


# ---- the photographs -------------------------------------------------------------------------------------------------
@lru_cache(None)
def raw(tid, tmap, ch="L"):
    im = Image.open(TEX / tid / f"{tid}_{tmap}.jpg").convert("RGB")
    return np.asarray(im.convert("L") if ch == "L" else im.split()["RGB".index(ch)], F) / 255


def resized(a, w, h):
    size = (max(1, w), max(1, h))
    return np.asarray(Image.fromarray(a.astype(F)).resize(size, Image.Resampling.LANCZOS), F)


@lru_cache(64)
def sized(tid, tmap, ch, f, mode):
    a = raw(tid, tmap, ch)
    a = resized(a, round(a.shape[1] * f), round(a.shape[0] * f))
    if mode == "rank":       # each value becomes its rank, so a threshold is a cover
        q = np.quantile(a[::3, ::3], np.linspace(0, 1, 513)) + np.arange(513) * 1e-7
        a = np.interp(a, q, np.linspace(0, 1, 513)).astype(F)
    if mode == "norm":
        a = np.clip((a - a.mean()) / (a.std() + 1e-6), -3, 3)
    return a


class Sheet:
    """A window on the case: W work px per CSS px, its top left corner at (x0, y0). Noise and photographs are placed by their
    position on the approved drawing, so a window shows the same marks there. tx, ty = (period, overlap) make them wrap."""
    grids = {}

    def __init__(s, x0, y0, w, h, W, tx=None, ty=None):
        s.W, s.tx, s.ty = W, tx, ty
        s.px, s.py, s.w, s.h = round(x0 * W), round(y0 * W), round(w * W), round(h * W)
        s.x = ((np.arange(s.w) + s.px + .5) / W).astype(F)
        s.y = ((np.arange(s.h) + s.py + .5) / W).astype(F)
        s.X, s.Y = np.meshgrid(s.x, s.y)
        s.shape = s.X.shape

    def field(s, fn, flat=False):
        """fn(x, y) over vectors of places. Where the sheet repeats, its start is blended with what follows its end. flat: the
        values keep their mean (pictures); otherwise they keep their spread (noise)."""
        def blend(v, spec, get, across):
            if not spec:
                return get(v)
            period, over = spec
            m = v % period
            a = get(m)
            k = np.flatnonzero(m < over)
            if len(k):
                t = m[k] / over
                w = t * t * (3 - 2 * t)
                w = w[None, :] if across else w[:, None]
                at = (slice(None), k) if across else (k,)
                a[at] = (a[at] * w + get(m[k] + period) * (1 - w)) / (1 if flat else np.sqrt(w * w + (1 - w) ** 2))
            return a
        return blend(s.y, s.ty, lambda y: blend(s.x, s.tx, lambda x: fn(x, y), True), False).astype(F)

    def noise(s, cell, seed, cy=None):
        """Value noise, mean 0, sd 1, turned by a seeded angle so its lattice never shows."""
        if seed not in s.grids:
            s.grids[seed] = rng(seed).random((512, 512), F)
        g, r = s.grids[seed], rng(seed + 7919)
        ox, oy = r.random(2) * 400
        a = r.random() * 6.283 if cy is None else 0

        def fn(x, y):
            X, Y = np.meshgrid(x, y)
            if cy is None:
                c, n = math.cos(a), math.sin(a)
                u, v = (X * c + Y * n) / cell + ox, (Y * c - X * n) / cell + oy
            else:
                u, v = X / cell + ox, Y / cy + oy
            i, j = np.floor(u), np.floor(v)
            tu, tv = fade5((u - i).astype(F)), fade5((v - j).astype(F))
            i, j = i.astype(np.int32), j.astype(np.int32)
            i0, i1, j0, j1 = i & 511, (i + 1) & 511, j & 511, (j + 1) & 511
            top = g[j0, i0] * (1 - tu) + g[j0, i1] * tu
            bot = g[j1, i0] * (1 - tu) + g[j1, i1] * tu
            return (((top * (1 - tv) + bot * tv) - .5) / .214).astype(F)
        return s.field(fn)

    def fbm(s, cell, seed, octs=4, gain=.5):
        out, e, a = np.zeros(s.shape, F), 0., 1.
        for o in range(octs):
            if cell / 2 ** o * s.W < 1.0:
                break
            out = out + a * s.noise(cell / 2 ** o, seed + 101 * o)
            e += a * a
            a *= gain
        return out / math.sqrt(e)

    def photo(s, tid, tmap, scale, ox=0, oy=0, ch="L", mode="norm", flip=False):
        """A photograph; scale = CSS px per photo px, ox and oy = where it starts in photo px."""
        f = scale * s.W
        a = sized(tid, tmap, ch, f, mode)
        a = a[:, ::-1] if flip else a

        def fn(x, y):
            i, j = np.floor(x * s.W).astype(int), np.floor(y * s.W).astype(int)
            return a[(j + int(oy * f)) % a.shape[0]][:, (i + int(ox * f)) % a.shape[1]]
        return s.field(fn, flat=mode != "norm")

    def stamp(s, out, crop, x, y, width, rot=0., flip=False):
        """One cut-out of a photographed mask of knocked-off paint, its border faded, laid at a place, joined by maximum."""
        left, t, r, b = crop
        a = raw("PaintedMetal004", "Metalness")
        a = a[np.arange(t, b) % a.shape[0]][:, np.arange(left, r) % a.shape[1]]
        a = a[:, ::-1] if flip else a
        h, w = a.shape
        fy, fx = (np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / (n * .10), 0, 1) for n in (h, w))
        a = a * fy[:, None] * fx[None, :]
        k = width * s.W / w
        size = (max(2, round(w * k)), max(2, round(h * k)))
        im = Image.fromarray(a.astype(F)).resize(size, Image.Resampling.LANCZOS)
        a = np.asarray(im.rotate(rot, Image.Resampling.BICUBIC, expand=True), F)
        a = step(blur(a, .45 * s.W * .5), .42, .62)
        y0, x0 = int(y * s.W - a.shape[0] / 2) - s.py, int(x * s.W - a.shape[1] / 2) - s.px
        ya, yb, xa, xb = max(0, y0), min(s.h, y0 + a.shape[0]), max(0, x0), min(s.w, x0 + a.shape[1])
        if ya < yb and xa < xb:
            out[ya:yb, xa:xb] = np.maximum(out[ya:yb, xa:xb], a[ya - y0:yb - y0, xa - x0:xb - x0])


# ---- outlines: d = distance (+ outside), s = the place along it, eight lengths: T TR R BR B BL L TL ---------------------
class Box:
    def __init__(s, x, y, w, h, r):
        s.x, s.y, s.w, s.h, s.r = x, y, w, h, min(r, w / 2, h / 2)

    def field(s, sh, grow=0.0):
        hw, hh = s.w / 2 + grow, s.h / 2 + grow
        r = max(.01, min(s.r + grow, hw, hh))
        px, py = sh.X - s.x - s.w / 2, sh.Y - s.y - s.h / 2
        ax, ay = np.abs(px) - (hw - r), np.abs(py) - (hh - r)
        d = np.hypot(np.maximum(ax, 0), np.maximum(ay, 0)) + np.minimum(np.maximum(ax, ay), 0) - r
        a, h, c = 2 * (hw - r), 2 * (hh - r), r * math.pi / 2
        lens = [a, c, h, c, a, c, h, c]
        st = np.concatenate([[0], np.cumsum(lens)])
        cor = (ax > 0) & (ay > 0)
        hor, ver = ~cor & (ay >= ax), ~cor & (ay < ax)
        th = np.arctan2(np.maximum(ax, 1e-6), np.maximum(ay, 1e-6)) / (math.pi / 2)
        right, low = px > 0, py > 0
        p = np.select([hor & ~low, cor & right & ~low, ver & right, cor & right & low,
                       hor & low, cor & ~right & low, ver & ~right, cor & ~right & ~low],
                      [px + a / 2, st[1] + c * th, st[2] + py + h / 2, st[3] + c * (1 - th),
                       st[4] + a / 2 - px, st[5] + c * th, st[6] + h / 2 - py, st[7] + c * (1 - th)], 0)
        return d.astype(F), p.astype(F), lens

    def low(s, sh):
        """-1 above, +1 below the middle: dirt gathers on the lower half."""
        return np.clip((sh.Y - s.y - s.h * .5) / (s.h * .5 + 3), -1, 1)


class Rail:
    """One straight side that repeats: T, R, B or L at a place, or TB = the top and the bottom of a box h high."""
    def __init__(s, side, at, period, h=0):
        s.side, s.at, s.period, s.h = side, at, period, h

    def field(s, sh, grow=0.0):
        X, Y, T, mid = sh.X, sh.Y, s.period, s.at + s.h / 2
        d, p, used = {"T": (s.at - Y, X % T, (0,)), "R": (X - s.at, Y % T, (2,)), "B": (Y - s.at, X % T, (4,)),
                      "L": (s.at - X, Y % T, (6,)),
                      "TB": (np.abs(Y - mid) - s.h / 2, np.where(Y < mid, X % T, T + X % T), (0, 4))}[s.side]
        return (d - grow).astype(F), p.astype(F), [T if k in used else 0 for k in range(8)]

    def low(s, sh):
        if s.side == "TB":
            return np.clip((sh.Y - s.at - s.h * .5) / (s.h * .5 + 3), -1, 1)
        return np.full(sh.shape, {"T": -1, "B": 1}.get(s.side, .2), F)


def disc(x, y, r):
    return Box(x - r, y - r, 2 * r, 2 * r, r)


def place(lens, side, t):
    """A place on an outline: T R B L with t = CSS px from the left or top end of the straight part, or a corner, offset."""
    st = np.concatenate([[0], np.cumsum(lens)])
    if len(side) == 1:
        return {"T": t, "R": st[2] + t, "B": st[5] - t, "L": st[7] - t}[side]
    return {"TR": st[1], "BR": st[3], "BL": st[5], "TL": st[7]}[side] + lens[1] / 2 + t


def lost_paint(sh, s, d, lens, jobs, seed, area, stretch=1.35, clean=.8):
    """Paint broken away along an outline. The silhouette is the photograph Rust001 (a solid foot with bays and islands),
    unrolled along the outline. d = CSS px into the paint. jobs: (side, t, half length, depth, where in the photograph 0..1,
    mirrored). area = (left, top, width, height) in work px of the drawing the jagged noise belongs to."""
    K, P, m = sh.W, sum(lens), np.zeros(d.shape, F)
    if not jobs:
        return m
    ax, ay, aw, ah = area
    rows = np.clip(np.arange(sh.h) + sh.py - ay, 0, ah - 1)
    cols = np.clip(np.arange(sh.w) + sh.px - ax, 0, aw - 1)
    nz = grid_noise((ah, aw), 3.2 * K, seed + 5, 4)[rows][:, cols] - .5
    wob = grid_noise((ah, aw), 14 * K, seed + 9, 3)[rows][:, cols] - .5
    src = raw("Rust001", "Opacity")
    for side, t, hl, dep, off, flip in jobs:
        u = (s - place(lens, side, t) + P / 2) % P - P / 2
        sel = (np.abs(u) < hl) & (d < dep * 1.35) & (d > -1.5)
        if not sel.any():
            continue
        uu, dd = u[sel], d[sel]
        env = np.clip(1 - (np.abs(uu) / hl) ** 2.2, 0, 1) ** .7 * np.clip(.86 + 1.3 * wob[sel], .25, 1.35)
        q = min(80 / max(dep * .62, 1.2), 34)
        T = blur(resized(src, int(2048 * K / q * stretch), int(512 * K / q)), min(.5, dep * .05) * K)
        T = T[:, ::-1] if flip else T
        o = (1 - off if flip else off) * T.shape[1]
        v = T.shape[0] - 1 - np.maximum(dd, 0) / np.maximum(env, .02) * K
        a = T[np.clip(v, 0, T.shape[0] - 1).astype(int), ((uu * K + o) % T.shape[1]).astype(int)]
        a = np.where(v >= 0, a, 0)
        a = a + nz[sel] * 1.5 * np.clip(1 - np.abs(a - .5) * .6, 0, 1) * (a > .03)
        m[sel] = np.maximum(m[sel], step(a, .42, .62))
    return np.minimum(m, step(blur(m, clean * .7 * K), .26, .46))     # hair-thin curls go


STEP = .25


def nicks(lens, share, thick, seed, mass=.8, ends=0):
    """Small nicks along an outline: the width of bare metal per quarter px, in specks and short runs that thin out at both ends
    and crowd in places. ends: CSS px over which they die away at the ends of a side that repeats."""
    g = rng(seed)
    st = np.concatenate([[0], np.cumsum(lens)])
    n = int(st[-1] / STEP) + 4
    w, m = np.zeros(n, F), g.random(int(st[-1] / 42) + 3)
    for i, length in enumerate(lens):
        pos = st[i] + g.exponential(5) * (share[i] < .5)
        while length > 0 and share[i] > 0 and pos < st[i + 1]:
            k = pos / 42
            f = m[int(k)] * (1 - k % 1) + m[int(k) + 1] * (k % 1)
            sh = min(.93, share[i] * ((1 - mass) + mass * 4.2 * f * f))
            p = g.random()
            ln = g.uniform(.8, 4) if p < .5 else g.uniform(5, 12) if p < .9 else g.uniform(13, 22)
            t = thick[i] * g.uniform(.45, 1) * min(1, .45 + ln / 14)
            if sh < .02:
                pos += 12
                continue
            a, b = int(pos / STEP), min(n, int((pos + ln) / STEP) + 1)
            u = np.linspace(0, 1, max(2, b - a))
            prof = np.sin(math.pi * np.clip(u, .02, .98)) ** g.uniform(.35, .8)
            prof = prof * (1 + .3 * np.interp(u * 6, range(7), g.uniform(-1, 1, 7)))
            w[a:b] = np.maximum(w[a:b], (t * prof)[:max(0, b - a)])
            pos += ln + g.exponential(max(.8, ln * (1 - sh) / sh))
        if ends and length > 0:
            at = np.arange(n) * STEP
            k = (at >= st[i]) & (at < st[i + 1])
            w[k] *= np.clip(np.minimum(at[k] - st[i], st[i + 1] - at[k]) / ends, 0, 1)
    return w


def sample(w, s):
    return w[np.clip((s / STEP).astype(np.int32), 0, len(w) - 1)]


def stroke(sh, out, pts, width, amp, taper=1.0, power=1.0):
    """A line through points, thin and faint towards both ends, joined by maximum."""
    pts = np.asarray(pts, float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    run_length = np.concatenate([[0], np.cumsum(seg)])
    best, along = np.full(sh.shape, 1e6, F), np.zeros(sh.shape, F)
    for k in range(len(seg)):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        t = np.clip(((sh.X - ax) * (bx - ax) + (sh.Y - ay) * (by - ay)) / max(1e-6, seg[k] ** 2), 0, 1)
        d = np.hypot(sh.X - ax - t * (bx - ax), sh.Y - ay - t * (by - ay))
        n = d < best
        along, best = np.where(n, (run_length[k] + t * seg[k]) / run_length[-1], along), np.where(n, d, best)
    e = np.clip(np.sin(math.pi * np.clip(along, 0, 1)), 0, 1) ** taper
    hw, aa = width / 2 * (.35 + .65 * e), .5 / sh.W
    np.maximum(out, (amp * e ** power * (1 - step(best, hw - aa, hw + aa + .25))).astype(F), out=out)


def trickle(sh, out, x, y, ln, width, alpha, seed):
    """A dried run: hard at its source, wandering a little, thinning to nothing."""
    g = rng(seed)
    ys = np.linspace(0, ln, 12)
    xs = x + np.cumsum(g.normal(0, .16, 12))
    yy = sh.y - y
    t = np.clip(yy / ln, 0, 1)[:, None]
    w = width * (1 - .55 * t) * (1 + .35 * np.interp(yy, ys, g.normal(0, 1, 12)))[:, None]
    a = np.clip((np.maximum(w, .3) * .5 - np.abs(sh.X - np.interp(yy, ys, xs)[:, None])) * sh.W * .7 + .5, 0, 1)
    a = a * alpha * (1 - t) ** .8 * np.clip(.8 + .5 * np.interp(yy, ys, g.normal(0, .6, 12)), .25, 1)[:, None]
    np.maximum(out, (a * ((yy >= 0) & (yy < ln))[:, None]).astype(F), out=out)


# ---- the wear of the approved drawing --------------------------------------------------------------------------------
# cut-outs of PaintedMetal004 Metalness, in photo px
P4 = dict(scuff=(380, 110, 820, 450), rub=(440, 600, 570, 860), rub2=(1478, 1180, 1608, 1440), smear=(1076, 36, 1325, 170),
          crumbs=(1205, 150, 1375, 310), f1=(690, 1110, 830, 1200), f2=(1240, 840, 1330, 920), f3=(560, 840, 720, 1010),
          f4=(680, 1790, 800, 1900), f8=(1560, 1040, 1720, 1180), twin=(600, 512, 760, 805))
# six stretches of Rust001: the deep mass, two flat ones, a pointed one, two small ones, a tall one
BIG, MID, WIDE, TOOTH, PAIR, LONE = .14, .648, .95, .40, .55, .80
RING = [("T", 20, 27, 7.0, MID, 0), ("T", 66, 17, 5.5, BIG, 0), ("TR", 4, 16, 7.5, WIDE, 0), ("R", 15, 8, 5, MID, 0),
        ("BR", -3, 12, 6.5, TOOTH, 0), ("B", 52, 28, 8.5, BIG, 1), ("B", 12, 12, 6, MID, 1), ("BL", 3, 15, 8, WIDE, 1),
        ("L", 11, 9, 6, MID, 1)]                                                              # the plate round REFRESH
KEYWEAR = {   # each key is worn in another place: (bites into its rim, fine nicks, thumb polish)
    "refresh": ([("BL", 2, 24, 9, BIG, 0), ("T", 22, 22, 5, WIDE, 0), ("BR", 0, 12, 5, TOOTH, 0)], .55, 1.25),
    "pip": ([("BR", 2, 22, 8, BIG, 0), ("T", 58, 14, 4, MID, 0)], .34, 1.1),
    "boy": ([("BL", 2, 17, 6.5, WIDE, 0), ("T", 60, 14, 3.6, MID, 1)], .24, .85),
    "rocket": ([("TL", 4, 17, 7, WIDE, 0), ("B", 52, 18, 3.6, MID, 0)], .26, .8),
    "hotrod": ([("T", 44, 24, 4.4, BIG, 0), ("BL", 0, 11, 5.5, TOOTH, 0)], .30, 1.0),
    "tesla": ([("TR", -2, 18, 7, BIG, 1), ("B", 24, 15, 3.6, PAIR, 0)], .24, .75)}
LITCHIPS = [("B", 22, 7, 3.2, MID, 0), ("BR", 0, 8, 4.6, BIG, 0), ("T", 66, 6, 2.8, WIDE, 0)]


def own_bites(kind, n, w):
    """The bites of a small screen or a colour key, from its number in the drawing."""
    g = rng(300 + n)
    if kind == "key":
        return [("BL" if n % 2 else "BR", 0, g.uniform(6, 11), g.uniform(2.4, 3.4), MID, n % 2),
                ("T" if n % 3 else "B", g.uniform(14, 66), g.uniform(7, 14), g.uniform(2.0, 3.0), PAIR, 0)]
    c = ["TL", "BR", "BL", "TR"][int(g.integers(4))]
    first = (c, 0, g.uniform(8, 17), g.uniform(3.4, 5.4), float(g.choice((MID, WIDE, BIG))), int(g.integers(2)))
    side = "T" if g.random() < .6 else "B"
    return [first, (side, g.uniform(8, max(10, w - 18)), g.uniform(7, 17), g.uniform(2.6, 4.2),
                    float(g.choice((TOOTH, PAIR, MID))), 0)]


# ---- the bare plate: everything on it wraps round at PLATE -------------------------------------------------------------
@lru_cache(2)
def plate_fields(W):
    s = Sheet(0, 0, PLATE[0], PLATE[1], W, tx=(PLATE[0], 160), ty=(PLATE[1], 64))
    fine, patch, broad, mid = s.fbm(1.5, 11, 2), s.fbm(34, 41, 3), s.fbm(150, 51, 2), s.fbm(5, 21, 3)
    cloud = (.6 * s.photo("Metal021", "Color", .5, 60, 1100, "G") + .5 * s.photo("metal_plate_02", "Diffuse", .55, 0, 1400, "G")
             + .5 * s.photo("rusty_metal_04", "Diffuse", .46, 640, 180))
    tone = (1 + .020 * np.clip(cloud, -2, 2) + .012 * s.photo("Rust005", "Color", .3, 0, 0, "G") + .010 * fine
            + .022 * patch + .026 * broad)
    pit = np.clip(-s.photo("Metal005", "Displacement", .34, 0, 300) - 2.25, 0, 1.1) * step(patch + .5 * mid, .3, 1.4) * .8
    skin = .055 * blur(s.photo("Metal021", "Displacement", .5, 400, 60), .3 * W)
    skin = skin + .044 * s.noise(4.6, 103) + .022 * s.noise(2.2, 101)
    stain = .62 * step(s.fbm(58, 131, 4, .55) + .25 * dirt_photo(s), 1.15, 1.9)
    return dict(tone=tone, pit=pit, skin=skin, stain=stain, warm=.50 * step(s.fbm(48, 171, 3), .45, 1.5),
                dust=s.fbm(30, 221, 4, .6))


def dirt_photo(s):
    return (.72 * s.photo("SurfaceImperfections016", "Opacity", .33, 100, 900)
            + .72 * s.photo("rusty_metal_04", "Diffuse", .22, 1500, 300, "R"))


def plate_at(sh):
    ph, pw = PLATE[1] * sh.W, PLATE[0] * sh.W
    j, i = (np.arange(sh.h) + sh.py) % ph, (np.arange(sh.w) + sh.px) % pw
    return {k: v[j][:, i] for k, v in plate_fields(sh.W).items()}


# ---- one scene ---------------------------------------------------------------------------------------------------------
def scene(**k):
    """What a scene may hold. All places are CSS px on the approved drawing."""
    base = dict(frame=None, roll=5.5, corners=None, nick=1.0, low=.4, seams=(), dash=True, strip=False, parts=(),
                case_jobs=(), canvas=(0, 0, 2400, 1522), marks=(), gouges=(), dents=(), strokes=(), mud=(), mudrow=(),
                tide=None, rust_runs=(), soot=(), runs=(), zones=(), rust_at=None, strip_corner=None, light_fall=None)
    base.update(k)
    return base


def render(sh, sc):
    """Draws a scene. Returns the picture (sRGB, 0..1) and the covers the cutting needs, all in work px."""
    W, X, Y, dash, strip = sh.W, sh.X, sh.Y, sc["dash"], sc["strip"]
    pl, low = plate_at(sh), np.zeros(sh.shape, F) + sc["low"]

    def zero():
        return np.zeros(sh.shape, F)

    def solid(h):
        return np.broadcast_to(hexc(h), sh.shape + (3,)).astype(F)

    zd = np.full(sh.shape, 99, F)                                    # the distance to the nearest printed label
    for x, y, w, h in sc["zones"]:
        zd = np.minimum(zd, Box(x, y, w, h, 3).field(sh)[0])
    near3, far3 = 1 - step(zd, .5, 4.5), step(zd, .5, 3.5)

    # break-up: photographs where they decide an edge, noise where only something soft is needed
    flake = blur(.80 * sh.photo("rusty_metal_04", "Diffuse", .17, 330, 120, "B")
                 + .62 * sh.photo("rusty_metal_04", "Diffuse", .29, 900, 1500, "B", flip=True), .3 * W)
    fine, mid, rag, patch = sh.fbm(1.5, 11, 2), sh.fbm(5, 21, 3), sh.fbm(2.4, 31, 3, .6), sh.fbm(34, 41, 3)
    wob = .22 * sh.noise(14, 61) + .10 * rag
    rag = .6 * rag + .8 * dirt_photo(sh)

    # 1. the object: height in CSS px. mat: 0 case, 1 rim, 2 key, 3 lit key, 4 knob, 5 screw, 6 screen
    H, mat, R = zero(), np.zeros(sh.shape, np.uint8), sc["roll"]
    if sc["frame"]:
        dfr, sfr, lfr = sc["frame"].field(sh)
        din = -dfr
        t = np.clip((din + wob * .8) / R, 0, 1)
        roll = R * .62 * (np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)) - 1)
        H += roll
    else:
        din, roll = np.full(sh.shape, 60, F), zero()
    jv = .42 + .58 * step(sh.noise(31, 65) + .5 * sh.noise(9, 66), -1.0, .3)
    for ys, _ in sc["seams"]:
        d = Y - ys + wob * .7
        H -= jv * (1.9 * np.exp(-(np.abs(d) / (.75 + .4 * jv)) ** 2.6) + .45 * np.exp(-(d / 3.0) ** 2))
    ridge = .62 + .38 * step(sh.noise(19, 63) + .5 * sh.noise(7, 64), -.7, .5)    # the collars are knocked down in places
    parts, slots = [], []
    for p in sc["parts"]:
        kind, o = p["kind"], p["o"]
        d, s, ln = o.field(sh)
        out, ins = d > 0, d <= 0
        if kind == "lip":
            c, lw = p["c"], 2.0 if strip else 3.0
            dw = d + wob * .55
            prof = step(dw, .2, 1.5) * (1 - step(dw, c - 1.5, c + .4)) * ridge
            H[out] += (1.55 * prof - .35 * np.exp(-((dw - c - .6) / .9) ** 2) - 1.6 * (1 - step(dw, -.2, 1.0)))[out]
            q = np.clip((d + lw / 2) / (lw / 2), -1, 1)
            H[ins] = (-1.5 + 1.15 * np.sqrt(np.clip(1 - q * q, 0, 1)))[ins]
            mat[ins] = 1
            mat[d < -lw - .3] = 6
        elif kind == "key":
            c, lit, down = 1.9, p.get("lit"), p.get("pressed")
            dw = d + wob * .4
            H[out] -= (1.9 * (1 - step(dw, .7, 1.9)) + .35 * (1 - step(dw, 1.5, 4.5)))[out]
            u = np.clip(-d / 2.6, 0, 1)
            px, py = (X - o.x - o.w / 2) / o.w * 2, (Y - o.y - o.h / 2) / o.h * 2
            dome = np.sqrt(np.clip(1 - (1 - u) ** 2, 0, 1))
            dip = np.clip(1 - px * px, 0, 1) * np.clip(1 - py * py, 0, 1)
            face = -2.5 + 1.1 * dome - .75 * dip if down else -.9 + 2.2 * dome - .55 * dip  # pressed: below the plate
            H[ins] = (face + wob * .25 * (not lit))[ins]
            mat[ins] = 3 if lit else 2
        elif kind == "knob":
            r, rd = o.r, 23.6
            cx, cy, c = o.x + r, o.y + r, rd - r
            a, dw = np.arctan2(Y - cy, X - cx), d + r - rd + wob * .5
            H[out] -= (.9 * (1 - step(dw, -1.3, .6)) - .5 * np.exp(-((dw - 1.2) / .9) ** 2) + 1.0 * (1 - step(d, .2, 1.6)))[out]
            u = np.clip(-d / 2.4, 0, 1)
            H[ins] = (-.8 + 4.4 * np.sqrt(np.clip(1 - (1 - u) ** 2, 0, 1)) + .42 * np.cos(a * 22) * (1 - step(-d, 1.6, 3.0))
                      - .7 * np.exp(-((d + 4.4) / .8) ** 2) - .5 * np.clip(1 - ((d + r) / (r - 5)) ** 2, 0, 1))[ins]
            mat[ins] = 4
        elif kind == "screw":
            c, r = 1.7, o.r
            a, x, y = [.7, 2.2, -.35, 1.25, .2, 1.9][p["n"] % 6], X - o.x - r, Y - o.y - r
            H[out] -= (1.5 * (1 - step(d, .3, 1.7)) - .45 * np.exp(-((d - 2.2) / .7) ** 2))[out]
            slot = np.abs(x * math.sin(a) - y * math.cos(a)) + wob * .2
            H[ins] = (-1.2 + 1.5 * np.sqrt(np.clip(1 - ((d + r) / (r + .2)) ** 2, 0, 1))
                      - 1.6 * (1 - step(slot, r * .12, r * .12 + .5)))[ins]
            mat[ins] = 5
            slots.append(ins & (slot < r * .12 + .25))
        else:                                                         # the ring of a lamp; the lamp itself is the app's
            c, dw = 3.0, d + wob * .4
            H[out] += (1.1 * step(dw, .2, 1.1) * (1 - step(dw, 1.6, 3.0)) - 1.0 * (1 - step(dw, 0, .8)))[out]
            H[ins] = -1
        parts.append((p, d, s, ln, c))
    case, key = mat == 0, (mat == 2) | (mat == 3)
    for x, y, rx, ry, dep in sc["dents"]:
        u, v = (X - x) / rx, (Y - y) / ry
        q = np.maximum(0, np.hypot(u, v + .22 * u * u) + .06 * sh.noise(7, 72))
        H += 1.7 * dep * (-np.clip(1 - (q / .95) ** 1.6, 0, 1) + .22 * np.exp(-((q - 1.12) / .22) ** 2)) * case
    Hp = H.copy()                                                     # the form alone, for the dirt: no soot in a dent
    gou, burr, gr = zero(), zero(), rng(700)
    for pts in sc["gouges"]:
        p, tt = np.array(pts, float), np.linspace(0, 1, 9)
        u = np.linspace(0, 1, len(p))
        pp = np.stack([np.interp(tt, u, p[:, 0]), np.interp(tt, u, p[:, 1])], 1)
        pp[:, 1] += 2.2 * np.sin(tt * math.pi) * gr.choice((-1, 1)) + np.cumsum(gr.normal(0, .35, 9))
        stroke(sh, gou, pp, 2.0, 1, .7, .4)
        stroke(sh, burr, pp + [.4, 1.0], 1.8, .8, .7, .6)
        o = gr.uniform(2.6, 4.2) * gr.choice((-1, 1))
        stroke(sh, gou, pp[int(gr.integers(0, 3)):int(gr.integers(6, 9))] + [gr.uniform(-4, 4), o], 1.0, .55, .7)
    gou *= np.clip(.62 + .34 * sh.noise(11, 71) + .22 * rag, .12, 1.15) * case * (1 - near3)
    burr *= np.clip(.5 + .5 * sh.noise(6, 73), 0, 1) * case * (1 - near3)
    H += -1.1 * gou + .42 * burr
    H0 = H.copy()

    # 2. lost paint: masses along the case edge, bites at the collars, a broken ring round REFRESH, single flakes
    loss, nick, kmask, flakes = zero(), zero(), zero(), zero()
    ends = 3 if (sh.tx or sh.ty) else 0
    if sc["frame"]:
        loss = lost_paint(sh, sfr, din, lfr, sc["case_jobs"], 207, sc["canvas"], clean=1.0)
        if sc["strip_corner"]:                                        # the strip has one bare corner, top right
            cx, cy = sc["strip_corner"]
            loss = np.maximum(loss, step(1 + .16 * sh.noise(3.2, 77) + .05 * rag - (cx - X) / 14 - (Y - cy) / 7.5, -.06, .06))
        share = [x * sc["nick"] for x in (.24, .4, .18, .3, .10, .3, .18, .5)]
        specks = sample(nicks(lfr, share, [1.5] * 8, 9100, ends=ends), sfr)
        loss = np.maximum(loss, step(specks * (1 + .28 * rag) - din, -.15, .35) * (specks > .05))
    for ys, k in sc["seams"]:                                         # the edge under a seam faces up
        span = sh.tx[0] if sh.tx else 1200 if dash else 300
        w = sample(nicks([span], [.22 if k == 0 else .16], [1.8], 9200 + k, .95, ends=ends), X % span)
        d = Y - ys - 1.35 + wob * .7
        loss = np.maximum(loss, step(w * (1 + .3 * rag) - np.abs(d - w * .35) * 1.5, -.1, .4) * (w > .05))
    for p, d, s, ln, c in parts:
        kind, o, n, area = p["kind"], p["o"], p.get("n", 0), (0, 0, 64, 64)
        if isinstance(o, Box):                                        # the window the drawing used for its jagged noise
            x0, y0 = int(max(0, (o.x - 16) * W)), int(max(0, (o.y - 16) * W))
            area = (x0, y0, min(sc["canvas"][2], math.ceil((o.x + o.w + 16) * W)) - x0,
                    min(sc["canvas"][3], math.ceil((o.y + o.h + 18) * W)) - y0)
        if kind == "lip":
            d2, s2, ln2 = o.field(sh, 1.0)
            loss = np.maximum(loss, lost_paint(sh, s2, d2, ln2, p.get("jobs", ()), 310 + n * 7, area, 1.8) * (d > .6))
            share = np.array([.20, .40, .10, .38, .07, .36, .16, .42]) * (.35 if strip else 1)
            w = sample(nicks(ln, share, [1.4, 2.2, 1.3, 2.2, 1.1, 2.2, 1.4, 2.4], 9300 + n, .9, ends), s)
            loss = np.maximum(loss, step(w * (1 + .3 * rag) - np.abs(d - c * .56) * 1.7, -.15, .4) * (w > .05) * case)
            share = np.array([.12, .30, .08, .34, .15, .34, .13, .28]) * (.25 if strip else 1)
            w = sample(nicks(ln, share, [1.3] * 8, 9800 + n, .7, ends), s)
            nick = np.maximum(nick, step(w * (1 + .3 * rag) - np.abs(d + .9) * 1.3, -.1, .35) * (w > .05) * (d < 0))
        elif kind == "key":
            bites, share, _ = KEYWEAR[p["name"]]
            bites = LITCHIPS if p.get("lit") else bites
            ki = lost_paint(sh, s, -d, ln, bites, 520 + n * 11, area, 1.5, clean=.6) * (d < 0)
            if not p.get("lit"):
                share = np.array([.30, .40, .22, .50, .40, .75, .50, .55]) * share * 1.6
                w = sample(nicks(ln, share, [1.4, 2.2, 1.3, 2.4, 1.5, 2.6, 1.5, 2.2], 9400 + n, .8), s)
                ki = np.maximum(ki, step(w * (1 + .3 * rag) - np.abs(-d - .9) * 1.35, -.15, .4) * (w > .05) * (d < 0))
            kmask = np.maximum(kmask, ki)
            d2, s2, ln2 = o.field(sh, 2.0)
            ring = RING if p["name"] == "refresh" else own_bites("key", n, o.w)
            loss = np.maximum(loss, lost_paint(sh, s2, d2, ln2, ring, 350 + n * 7, area, 1.6, clean=.6) * (d > 1.6))
        elif kind == "knob":
            w = sample(nicks(ln, [.4] * 8, [1.6] * 8, 9500, .6), s)
            loss = np.maximum(loss, step(w - np.abs(d - c - .4) * 1.5, -.15, .4) * (w > .05) * case)
    for name, x, y, width, rot, flip in sc["marks"]:
        sh.stamp(flakes, P4[name], x, y, width, rot, bool(flip))
    loss = np.maximum(loss, flakes) * case * far3
    kmask *= key * far3

    # 3. rubbed: paint burnished where hands and sleeves slide, through to the metal on the high spots
    rub = zero()
    if sc["corners"]:
        o = sc["frame"]
        for (px, py), v in zip(((o.x, o.y), (o.x + o.w, o.y), (o.x, o.y + o.h), (o.x + o.w, o.y + o.h)), sc["corners"]):
            q = np.hypot(X - px, Y - py)
            rub += v * 2.6 * np.exp(-np.maximum(0, q - o.r * .42) / (o.r * .55)) * np.exp(-din / 8)
    rub += (1.45 * np.exp(-np.abs(din - 2.0) / 2.4) * np.clip(.55 + .55 * sh.noise(38, 81), 0, 1.25) * step(-low, -1.2, -.2)
            * case * (.75 if strip else 1))
    for ys, _ in sc["seams"]:
        rub += .62 * np.exp(-np.maximum(0, Y - ys - 1) / 1.6) * (Y > ys) * (Y < ys + 8) * (.5 + .6 * sh.noise(30, 83))
    for p, d, s, ln, c in parts:
        kind, o = p["kind"], p["o"]
        if kind == "lip":
            rub += ((.95 if p.get("main") else .85) * np.exp(-((d - c * .56) / 1.2) ** 2)
                    * np.clip(.50 + .62 * sh.noise(26, 84), 0, 1.3) * case)
            if p.get("main") and isinstance(o, Box):
                for cx, cy, v in ((o.x, o.y, 1.0), (o.x + o.w, o.y, .9), (o.x, o.y + o.h, .35), (o.x + o.w, o.y + o.h, .6)):
                    rub += .9 * v * np.exp(-np.hypot(X - cx, Y - cy) / 13) * (d > 1.5) * case
        elif kind == "key":
            rub += (d < 0) * .8 * np.exp(-((-d - 1.0) / 1.1) ** 2) * (.5 + KEYWEAR[p["name"]][1])
            rub += (case * (1.35 if p["name"] == "refresh" else .45) * np.exp(-np.abs(d - 3.4) / 2.4)
                    * (.5 + .6 * sh.noise(17, 85)))
        elif kind == "knob":
            rub += (d < 0) * (1.15 * np.exp(-((-d - 2.2) / .9) ** 2) + .75 * np.exp(-((-d - 6) / 1.2) ** 2))
            rub += case * np.exp(-((d - c - .5) / 1.5) ** 2) * (.75 + .4 * sh.noise(15, 86))
        elif kind == "screw":
            rub += (d < 0) * .9 + case * .9 * np.exp(-((d - 2.2) / 1.0) ** 2)
        else:
            rub += case * .95 * np.exp(-((d - 1.4) / .9) ** 2)
    proud = np.clip(H0 - blur(H0, 1.3 * W), -1, 1)
    rubbed = (rub + .22 * flake + .12 * patch + .7 * np.clip(proud, 0, .6)) * (1 - .85 * near3)
    dry, polish = step(rubbed, 1.10, 1.50), step(rubbed, .35, 1.15)
    bare = np.maximum(np.maximum(loss, kmask), dry * .9) * (mat != 6) * (mat != 1) * (mat != 3)
    bare = np.maximum(bare, np.clip(.95 * gou + .5 * burr * gou, 0, .9))
    bare = np.maximum(bare, kmask * (mat == 3))
    hair = zero()
    for pts, width, amp in sc["strokes"]:
        stroke(sh, hair, pts, width, amp, .7)
    hair *= step(sh.noise(7, 95), -1.1, -.1) * (case | (mat == 2)) * (1 - .7 * near3)

    # 4. the skin: cast grain and pits from photographs of metal, and the thickness of the paint
    rough = np.select([case, mat == 2, mat == 4, mat == 5], [1, .30, .3, .5], 0).astype(F)
    H += rough * (pl["skin"] - .26 * pl["pit"])
    H -= .46 * blur(bare * (mat != 6) * (mat != 5), .22 * W) + .12 * hair

    # 5. dirt: what a rag cannot reach
    Hp -= roll
    cavs, cavl = np.clip(blur(Hp, 1.4 * W) - Hp, 0, 2), np.clip(blur(Hp, 5 * W) - Hp, 0, 2)
    contact, skirt = zero(), zero()
    for p, d, s, ln, c in parts:
        kind, o, main = p["kind"], p["o"], p.get("main")
        below = step(o.low(sh), -.2, 1.0)
        out = d > 0
        contact = np.maximum(contact, (1 - step(d, .7, 1.5)) * (d > -.4) * (.86 + .12 * np.clip(rag, -1, 1)))
        contact = np.maximum(contact, out * np.exp(-((d - c - .5) / .8) ** 2) * (.35 + .5 * below) * step(rag + .8 * mid, -1.3, .2))
        lam = (1.1 + (1.9 if main else 2.9) * below) * (1 + .35 * np.clip(mid, -1, 1))
        sk = out * np.exp(-np.maximum(0, d - c) / lam) * (.45 + .6 * below)
        if kind == "key" and not p.get("lit"):                        # on a key: 3 px from the rim, 6 px in the lower corners
            cnr = np.exp(-np.minimum(X - o.x, o.x + o.w - X) / 7) * below
            sk = np.maximum(sk, (d < 0) * .95 * np.exp(-np.maximum(0, -d - 1.2) / (1.0 + 2.1 * cnr))
                            * step(mid + .9 * below + 1.2 * cnr, -.1, 1.3))
        if kind == "knob":
            sk = np.maximum(sk, (d < 0) * .92 * np.exp(-np.maximum(0, -d - 1.8) / 2.6) * step(mid + 1.1 * below, -.2, 1.4))
        skirt = np.maximum(skirt, sk)
    for ys, _ in sc["seams"]:
        d = Y - ys + wob * .7
        contact = np.maximum(contact, (1 - step(np.abs(d), .75 * jv, 1.45 * jv)) * (.35 + .62 * jv))
        skirt = np.maximum(skirt, .80 * np.exp(-np.abs(d) / np.where(d < 0, 2.2, 1.1)) * step(patch + .6 * mid, -1.2, .8))
    gden = skirt + .55 * np.clip(cavs, 0, .8) + .30 * np.clip(cavl, 0, .8) + .06 * patch + .05 * low
    grime = np.clip(step(gden + .13 * rag + .05 * fine, .42, .86) * .92 + .38 * step(gden, .12, .7), 0, .95)
    grime = np.maximum(np.maximum(grime, contact * .97), .6 * np.clip(pl["pit"], 0, 1) * case)
    grime *= (1 - .8 * np.clip(bare, 0, 1) * (contact < .5)) * np.where(mat == 2, far3, 1)

    soot, run, rr, rc, leak = zero(), zero(), zero(), zero(), raw("Leaking001", "Opacity")
    for x0, y0, wide, scale, ox, k, reach in sc["soot"]:              # water took the dirt down from a ledge
        v, u = (Y - y0) / reach, (X - x0) / wide
        a = leak[np.clip((Y - y0) / .046, 0, 1023).astype(int), ((X - x0) / scale + ox).astype(int) % 2048]
        a = step(blur(a, .30 * W) - .30 * v, .12, .46) * (1 - np.clip(v, 0, 1)) ** .35
        a = a * step(u, 0, .10) * (1 - step(u, .88, 1)) * k
        soot = np.maximum(soot, (a * ((v >= 0) & (v <= 1))).astype(F))
    for x, y, ln, wd, a, seed in sc["runs"]:
        trickle(sh, run, x, y, ln, wd, a, seed)
    for p in sc["parts"]:
        if p["kind"] == "screw":
            o = p["o"]
            x, y = o.x + o.r + .4, o.y + 2 * o.r + .6
            trickle(sh, rr, x, y, 22 if dash else 9, 2.4, .7, int(x))
            trickle(sh, rc, x, y, 14 if dash else 6, 1.0, .8, int(x))
    for x, y, ln, wd, seed in sc["rust_runs"]:
        trickle(sh, rr, x, y, ln, wd * 2.1, .8, seed)
        trickle(sh, rc, x, y, ln * .8, wd * .85, .9, seed)
    clear = case * (1 - .6 * near3)
    soot, run, rr, rc = soot * clear, run * clear, rr * case * far3, rc * case * far3

    # rust creeps under the broken edge of the big losses, worst at the top right corner; its colour is a photograph
    tr = zero()
    if sc["rust_at"]:
        tx, ty = sc["rust_at"]
        tr = np.exp(-np.hypot((X - tx) / (95 if dash else 26), (Y - ty) / (70 if dash else 22)) ** 2).astype(F)
    creep = np.clip(blur(loss, 1.5 * W) * 2.0 - loss * 1.5, 0, 1) * case
    some = step(sh.fbm(26, 211, 3), .40, 1.10)
    rust = step(creep * ((1.05 if dash else .8) * tr + (.70 if dash else .45) * some) + .10 * flake, .34, .62)
    rust = np.maximum(rust, step(loss * tr * .56 + .16 * sh.fbm(5, 213, 3) + .12 * flake, .62, .86) * .85)
    rust = rust * (0 if strip else 1) * (1 - .7 * near3) * case * (np.maximum(loss, creep) > .02)

    # dried mud: thick where it is deep, a smooth skin elsewhere; its cracks are photographed
    mw = -1.1 + .55 * np.clip(cavl, 0, .7) + .35 * skirt + .10 * low
    for x, y, rx, ry, v in sc["mud"]:
        mw += 1.75 * v * np.exp(-.5 * (((X - x) / rx) ** 2 + ((Y - y) / ry) ** 2))
    for y, ry, v in sc["mudrow"]:
        mw += 1.75 * v * np.exp(-.5 * ((Y - y) / ry) ** 2)
    mf = mw + .26 * sh.fbm(19, 151, 3, .42) + .085 * rag + .06 * mid
    tide = zero()
    if sc["tide"] is not None:
        tide = step(Y - sc["tide"] + 7 * sh.noise(46, 155) + 2.5 * mid, -14, 26) * (.55 + .25 * np.clip(patch, -1, 1))
    silt = step(mf + .50 * tide, -.75, .15) * step(mf + .18 * rag + .15 * mid, -.55, .25) * case * (1 - .8 * near3)
    mud = step(mf, .05, .17) * case * (1 - .8 * near3) * (1 - step(bare, .3, .8) * .75)
    deep = np.clip(mf, 0, .9) * mud
    ml = sh.photo("mud_cracked_dry_riverbed_002", "Displacement", .070, 300, 200, mode="rank")
    md = sh.photo("mud_cracked_dry_riverbed_002", "Diffuse", .070, 300, 200, "G")
    crack = (1 - step(ml, .03, .15)) * step(mf + .26 * sh.noise(23, 165) + .08 * rag, .62, .98) * mud
    fill = step(mf, .22, .55) * mud
    H += (.85 * fill * np.clip(blur(Hp, 2.2 * W) - Hp, 0, 2) + 1.0 * deep
          + .06 * mud * np.clip(md, -2, 2) * step(mf, .3, .7) + .12 * mud * mid - .30 * crack)

    # 6. light, from the top left
    gy, gx = np.gradient(blur(H, .28 * W), 1 / W)
    gx, gy = np.clip(gx, -2.2, 2.2), np.clip(gy, -2.2, 2.2)
    lx, ly, lz = np.array([-.46, -.80, .78]) / math.sqrt(.46 ** 2 + .8 ** 2 + .78 ** 2)
    nn = 1 / np.sqrt(1 + gx * gx + gy * gy)
    ndl = np.clip((-gx * lx - gy * ly + lz) * nn, 0, 1) / lz
    hx, hy, hz = lx, ly, lz + 1
    hq = math.sqrt(hx * hx + hy * hy + hz * hz)
    ndh = np.clip((-gx * hx - gy * hy + hz) * nn / hq, 0, 1)
    occ, Hk = zero(), Hp + roll
    for k in (.7, 1.3, 2.0, 3.0, 4.2):                                # short shadows, thrown away from the light
        sx, sy = round(.5 * k * W), round(.86 * k * W)
        moved = np.full(sh.shape, -9, F)
        moved[sy:, sx:] = Hk[:sh.h - sy, :sh.w - sx]
        occ = np.maximum(occ, moved - Hk - k * 1.02)
    shadow = 1 - .55 * step(blur(occ, .35 * W), .05, .9)
    light = (.26 + .74 * ndl) * shadow * np.clip(1 - .34 * cavs - .24 * cavl, .3, 1)

    # 7. colour
    col = mix(solid("#41403f"), hexc("#413b34"), pl["warm"])
    tone = pl["tone"] * (1 if sc["light_fall"] is None else sc["light_fall"](Y))
    tone = tone * (1 - .12 * np.exp(-din / 9) * (1 - polish * .6))
    for m, c in ((2, "#454442"), (4, "#3b3937"), (5, "#67645f"), (1, "#1a1917"), (6, "#0a0908")):
        col = np.where((mat == m)[..., None], hexc(c), col)
    for p, *_ in parts:                                               # thumbs polish the middle of a key
        if p["kind"] == "key":
            o, n = p["o"], p["n"] - 10
            q = np.hypot((X - o.x - o.w * (.5 + .06 * ((n * 7) % 5 - 2))) / (o.w * .36), (Y - o.y - o.h * .55) / (o.h * .46))
            tone = tone * (1 + .10 * KEYWEAR[p["name"]][2] * np.exp(-q ** 2) * (mat == 2))
            tone = np.where((mat == 2) & bool(p.get("pressed")), tone * .86, tone)
    on = mat == 3
    tone = np.where((mat == 1) | (mat == 6), 1, tone)
    col = mix(col, hexc("#55534f"), .50 * polish * ((mat == 0) | (mat == 2) | (mat == 4)) * (1 - near3 * .8))
    col *= tone[..., None]
    core = step(blur(np.maximum(loss, kmask), 1.7 * W), .60, .97)     # the middle of a big loss is older: duller and browner
    old = core * step(sh.fbm(11, 97, 3) + .3 * flake, .35, 1.1) * (1 - .55 * tr)
    sv = np.clip(1 + .085 * sh.photo("Rust005", "Color", .3, 0, 0, "G")
                 + .05 * sh.photo("Metal021", "Color", .5, 900, 300, "G") + .05 * sh.noise(1.1, 203, 9), .7, 1.3)
    steel = solid("#7a7874") * sv[..., None]
    steel = mix(steel, hexc("#96948e"), .85 * step(.8 * sh.noise(6, 204) + .9 * proud - .4 * core, .45, 1.4))
    steel = mix(steel, hexc("#544b42"), .72 * old)
    steel = mix(steel, hexc("#5f5c57"), .9 * (dry > loss) * (1 - step(loss, .2, .6)))
    col = mix(col, steel, bare * np.where(on, 0, 1))
    col = mix(col, hexc("#73706b"), .62 * hair * (1 - bare))
    rim = np.clip(blur(flakes, 1.0 * W) * 2.0 - flakes, 0, 1) * case
    col = mix(col, hexc("#241f1b"), .28 * rim * (1 - bare))
    dust = step(pl["dust"] + .9 * np.exp(-din / 16) - .5 * low, .85, 1.9) * case * (1 - near3 * .5)
    col = mix(col, hexc("#57514a"), .34 * dust * (1 - bare))
    col = mix(col, hexc("#2d261f"), .55 * pl["stain"] * case * (1 - bare * .7))
    rp = np.stack([sh.photo("Rust005", "Color", .3, 200, 900, c, "raw") for c in "RGB"], -1) * np.array([.62, .74, .95], F)
    rp = np.clip(rp * np.minimum(1, .36 / np.maximum(rp[..., :1], 1e-3)), .04, 1)
    col = mix(col, rp, np.clip(rust, 0, 1) * .92)
    gcol = mix(solid("#1b1713"), hexc("#2e271f"), step(rag + .6 * mid, -.4, 1.4) * (1 - contact))
    col = mix(col, gcol, grime * np.where(on, contact, 1) * (mat != 6) * (mat != 1))
    col = mix(col, hexc("#1c1814"), np.clip(soot * .86, 0, 1))
    col = mix(col, hexc("#1d1814"), run * .9)
    col = mix(col, hexc("#56321f"), .80 * rr)
    col = mix(col, hexc("#2a1a12"), .72 * rc)
    mcol = step(.7 * sh.fbm(16, 231, 4, .5) + 1.3 * deep + .25 * np.clip(md, -2, 2), -.5, 1.7)
    mcol = mix(mix(solid("#43392c"), hexc("#685b46"), mcol), hexc("#2a231b"), .60 * crack)
    col = mix(col, hexc("#493f30"), .55 * silt * (1 - bare * .8))
    col = mix(col, mcol, mud * (.93 - .25 * contact * (1 - fill)))
    for m in slots:
        col[m] = hexc("#100e0c")
    for p, d, *_ in parts:
        if p["kind"] == "led":                                        # a lamp sits in a dark hole
            col = mix(col, hexc("#12100e"), 1 - step(d, -.6, .2))
    metal = np.clip(bare * (1 - grime) * (1 - mud), 0, 1) * (mat != 3) * (1 - .9 * np.clip(rust, 0, 1))
    gloss = np.select([mat == 1, mat == 2, mat == 4, mat == 5], [.10, .030, .035, .10], .016).astype(F)
    gloss = gloss * (1 - .8 * grime) * (1 - mud) * (1 - dust * .5)
    spec = (gloss * ndh ** 18 + .15 * metal * ndh ** 22) * shadow - (gloss * (hz / hq) ** 18) * (mat != 1)
    img = lin(np.clip(col, 0, 1)) * light[..., None] + np.clip(spec, -.01, 1)[..., None] * np.array([1.0, .985, .95], F)
    lipm, nk = mat == 1, .9 * nick[..., None]
    img = np.where(lipm[..., None], img * (1 - nk) + lin(hexc("#716f6a")) * nk * np.clip(light, .5, 1.3)[..., None], img)
    img = srgb(mix(img, lin(hexc("#2a231b")), .55 * step(rag + .7 * mid, .9, 1.9) * lipm))
    over = np.clip(img.max(-1) - .365, 0, 1)                          # beside a printed letter the metal stays dark
    img *= np.where(on, 1, 1 - near3 * over * .85 / np.maximum(img.max(-1), .01))[..., None]
    cover = 1 - (1 - np.clip(bare, 0, 1)) * (1 - mud) * (1 - np.clip(np.maximum(rust, rr), 0, 1) * case)
    return dict(img=img, cover=cover, mat=mat, din=din, parts=parts, light=light, bare=bare, contact=contact)


# ---- cutting -------------------------------------------------------------------------------------------------------------
def shrink(a, W):
    """Work px to output px, by averaging."""
    k = W // OUT
    if k == 1:
        return a.astype(F)
    h, w = a.shape[0] // k, a.shape[1] // k
    return a[:h * k, :w * k].reshape((h, k, w, k) + a.shape[2:]).mean((1, 3)).astype(F)


def crisp(a):
    return np.clip(a + .12 * (a - blur(a, .7)), 0, 1)                 # a careful export sharpens after scaling down


def matte(img, base, cover):
    """Colour and alpha, so that the part over the bare plate gives the picture. Shade becomes thin black, shine thin white, and
    what covers the plate is solid."""
    d = img - base
    thin = np.where(d > 0, d / (1 - base), -d / np.maximum(base, 1e-3)).max(-1)
    a = np.clip(np.maximum(step(cover, .12, .62), np.where(thin < 1.8 / 255, 0, thin)), 0, 1)
    c = np.where(a[..., None] > 0, base + d / np.maximum(a, 1e-3)[..., None], 0)
    return np.dstack([np.clip(c, 0, 1), a]).astype(F)


def cut(sh, sc, box, solid=None, mask=None, ref=None):
    """A part: a scene against the same sheet without it (ref = against another scene), cropped to box in CSS px.
    solid(r) = where the part hides the plate in any case; mask(r) = where the part exists."""
    r = render(sh, sc)
    b = render(sh, ref or scene(**{k: sc[k] for k in ("low", "light_fall", "dash", "strip", "zones")}))
    cover = np.maximum(r["cover"] - b["cover"], 0) if ref else r["cover"]
    if solid:
        cover = np.maximum(cover, solid(r))
    out = matte(crisp(shrink(r["img"], sh.W)), crisp(shrink(b["img"], sh.W)), shrink(cover, sh.W))
    if mask:
        out[..., 3] *= shrink(mask(r).astype(F), sh.W)
    x0, y0, w, h = box
    i, j = round(x0 * OUT) - sh.px * OUT // sh.W, round(y0 * OUT) - sh.py * OUT // sh.W
    out = out[j:j + round(h * OUT), i:i + round(w * OUT)]
    assert out.shape[:2] == (round(h * OUT), round(w * OUT)), (box, out.shape)
    return out


def ramps(a, left=0, right=0, top=0, bottom=0):
    """Fades the alpha to nothing over some CSS px at a side, so a corner melts into the edge that runs under it."""
    h, w = a.shape[:2]
    f = np.ones((h, w), F)
    x, y = (np.arange(w)[None, :] + .5) / OUT, (np.arange(h)[:, None] + .5) / OUT
    for n, v in ((left, x), (right, w / OUT - x), (top, y), (bottom, h / OUT - y)):
        if n:
            f = f * step(v, 0, n)
    return np.dstack([a[..., :3], a[..., 3] * f])


def around(box, m=14, clip=None):
    """The sheet for a box: a margin of m CSS px on every side, inside the case where there is one."""
    x0, y0, x1, y1 = box[0] - m, box[1] - m, box[0] + box[2] + m, box[1] + box[3] + m
    if clip:
        x0, y0, x1, y1 = max(x0, clip.x), max(y0, clip.y), min(x1, clip.x + clip.w), min(y1, clip.y + clip.h)
    return x0, y0, x1 - x0, y1 - y0


# ---- the dashboard --------------------------------------------------------------------------------------------------------
CASE, MAIN, HEAD_SEAM, FOOT_SEAM = Box(0, 0, 1200, 760, 26), Box(19, 85, 1162, 596, 9), 77.9, 747.9
CASE_CORNERS = (.9, 1.0, .35, .4)                                     # how far each corner is rubbed: TL TR BL BR
BRAND = [(23, 21.5, 160, 24), (23, 51.5, 152, 11)]
GAUGE_WORDS = [(394, 65, 15, 11), (478, 65, 14, 11), (543, 65, 52, 11)]
OVER = 10                                                             # CSS px a corner melts into its edges


def head_fall(Y):
    """The header is lit a little brighter at the top than at its seam."""
    return np.where(Y < HEAD_SEAM, (1.05 - .11 * np.clip(Y / HEAD_SEAM, 0, 1)) / .995, 1).astype(F)


def foot_fall(Y):
    return np.where(Y > FOOT_SEAM, (1.05 - .11 * np.clip((Y - FOOT_SEAM) / 12.1, 0, 1)) / .995, 1).astype(F)


def flat_light(sc):
    return scene(**{k: sc[k] for k in ("low", "dash", "strip", "zones")})


def rim_solid(r):
    """A collar and its rim hide what runs under them."""
    a = np.zeros(r["din"].shape, F)
    for p, d, s, ln, c in r["parts"]:
        if p["kind"] in ("lip", "led"):
            a = np.maximum(a, 1 - step(d, c + .2, c + 2.4))
    return a


def rim_mask(r):
    """Nothing inside a screen, but 1 CSS px of rim stays under its edge."""
    a = np.ones(r["din"].shape, F)
    for p, d, *_ in r["parts"]:
        if p["kind"] == "lip":
            a = a * step(d, -4.6, -4.2)
    return a


def key_strokes(n, x, y):
    g = rng(5200 + n)
    out = []
    for _ in range(5):
        a, ln = g.normal(-.25, .3), g.uniform(7, 24)
        x0, y0 = x + g.uniform(.04, .8) * 92, y + g.uniform(.15, .9) * 30
        out.append(([(x0, y0), (x0 + ln * math.cos(a), y0 + ln * math.sin(a))], g.uniform(.5, .8), g.uniform(.3, .7)))
    return out


def bundle(seed, x, y, n, turn=-.45):
    """A few faint hairlines side by side."""
    g, out = rng(seed), []
    a0 = turn + g.normal(0, .12)
    for _ in range(n):
        ln, a = g.uniform(12, 34), a0 + g.normal(0, .07)
        x0, y0 = x + g.uniform(-7, 5) - ln / 2 * math.cos(a), y + g.uniform(-5, 5) - ln / 2 * math.sin(a)
        out.append(([(x0, y0), (x0 + ln * math.cos(a), y0 + ln * math.sin(a))], g.uniform(.5, .8), g.uniform(.45, .9)))
    return out


def scuffed(seed, x, y, n, hgt, rot):
    """Many fine parallel lines: where something was dragged."""
    g, out = rng(seed), []
    for _ in range(int(hgt * 2.2)):
        o, u, ln = g.normal(0, hgt * .33), g.normal(0, n * .22), n * g.uniform(.25, .85)
        x0 = x + u - ln / 2 * math.cos(rot) - o * math.sin(rot)
        y0 = y + o * math.cos(rot) - ln / 2 * math.sin(rot)
        r2 = rot + g.normal(0, .035)
        out.append(([(x0, y0), (x0 + ln * math.cos(r2), y0 + ln * math.sin(r2))], g.uniform(.5, 1.0), g.uniform(.35, 1.0)))
    return out


def plate():
    m = 12
    sh = Sheet(-m, -m, PLATE[0] + 2 * m, PLATE[1] + 2 * m, 2, tx=(PLATE[0], 160), ty=(PLATE[1], 64))
    img = crisp(render(sh, scene())["img"])
    return img[m * OUT:-m * OUT, m * OUT:-m * OUT]


def head_light():
    """The fall of light over the header, as thin white above and thin black below."""
    f = head_fall((np.arange(156) + .5) / OUT)
    a = np.where(f > 1, (f - 1) * .25 / .75, 1 - f)
    out = np.zeros((156, 8, 4), F)
    out[..., :3], out[..., 3] = (f > 1)[:, None, None], a[:, None]
    return out


def edge_solid(a, b):
    return lambda r: 1 - step(r["din"], a, b)


SCREWS = dict(tl=(14.5, 13.5), tr=(1185.5, 13.5), bl=(10, 699), br=(1190, 699))      # their centres


def case_screw(which, n, jobs, low, **k):
    """A screw is drawn in its own corner, with the steel, the rust and the mud that lie there, and then cut against the same
    corner without it. So the wear runs up to the hole, and the mud fills it."""
    def draw():
        x, y = SCREWS[which]
        box = (x - 10, y - 10, 20, 40)
        base = dict(frame=CASE, corners=CASE_CORNERS, case_jobs=jobs, low=low, **k)
        sh = Sheet(*around(box, 16, CASE), 2)
        a = cut(sh, scene(parts=[dict(kind="screw", o=disc(x, y, 4.2), n=n)], **base), box,
                lambda r: 1 - step(r["parts"][0][1], .6, 1.6), lambda r: np.clip(r["din"] * 2 + .5, 0, 1), scene(**base))
        return ramps(a, 2, 2, 2, 2)
    return draw


def mud_foot(box, mud, left, right):
    """A thick bed of cracked mud along the footer's seam, next to a lower corner."""
    def draw():
        sc = scene(frame=CASE, corners=CASE_CORNERS, low=.95, light_fall=foot_fall, tide=726, seams=[(FOOT_SEAM, 1)], mud=mud)
        a = cut(Sheet(*around(box, 16, CASE), 2), sc, box, edge_solid(12, 20), lambda r: r["din"] > 0, flat_light(sc))
        return ramps(a, left=left, right=right, top=8)
    return draw


def case_corner(box, jobs, low, fade, **k):
    def draw():
        sc = scene(frame=CASE, corners=CASE_CORNERS, case_jobs=jobs, low=low, **k)
        sh = Sheet(*around(box, 16, CASE), 2)
        hole = step(MAIN.field(sh)[0], -4.6, -4.2)                    # nothing under the big screen
        return ramps(cut(sh, sc, box, edge_solid(12, 20), lambda r: np.clip(r["din"] * 2 + .5, 0, 1) * hole), **fade)
    return draw


def case_edge(side, at, period, depth, box, low, fade, **k):
    def draw():
        along = "tx" if side in "TB" else "ty"
        sh = Sheet(*around(box, 16, None), 2, **{along: (period, 96)})
        sc = scene(frame=Rail(side, at, period), low=low, **k)
        return ramps(cut(sh, sc, box, edge_solid(depth * .5, depth * .85), lambda r: r["din"] > 0, flat_light(sc)
                         if side == "B" else None), **fade)
    return draw


def case_piece(box, job, low):
    """One big loss on a case edge: the edge with it against the edge without it."""
    def draw():
        base = dict(frame=CASE, low=low, corners=CASE_CORNERS, rust_at=(1200, 0))
        sh = Sheet(*around(box, 14, CASE), 2)
        marks = [m for m in (("f1", 452, 752, 14, 0, 1), ("f8", 894, 752, 14, 10, 0))
                 if box[1] > 700 and box[0] < m[1] < box[0] + box[2]]
        return ends(cut(sh, scene(case_jobs=[job], marks=marks, **base), box, ref=scene(**base)), box)
    return draw


def ends(a, box):
    """A piece starts and ends at nothing."""
    return ramps(a, left=2, right=2) if box[2] > box[3] else ramps(a, top=2, bottom=2)


def lip(o, n, c, jobs=(), **k):
    return dict(kind="lip", o=o, n=n, c=c, jobs=jobs, **k)


COLLAR_CORNERS = [("TL", -4, 40, 7, MID, 0), ("TR", 6, 34, 6.5, MID, 1), ("BR", 6, 50, 7, WIDE, 0), ("BL", -4, 24, 5, LONE, 0)]


def main_corner(box, fade, low):
    def draw():
        sh = Sheet(*around(box, 12, None), 2)
        sc = scene(parts=[lip(MAIN, 5, 5.0, COLLAR_CORNERS, main=True)], low=low)
        return ramps(cut(sh, sc, box, rim_solid, rim_mask), **fade)
    return draw


def main_edge(side, at, period, box, low, runs=()):
    def draw():
        sh = Sheet(*around(box, 12, None), 2, **{"tx" if side in "TB" else "ty": (period, 96)})
        sc = scene(parts=[lip(Rail(side, at, period), 5, 5.0, main=True)], low=low, runs=runs)
        return cut(sh, sc, box, rim_solid, rim_mask)
    return draw


def main_runs(period):
    """Short dried runs under the big screen."""
    g = rng(6100)
    return [(g.uniform(14, period - 14), 686, g.uniform(4, 11), g.uniform(.9, 2.2), g.uniform(.35, .6), 800 + k)
            for k in range(11)]


def main_piece(box, job, low):
    def draw():
        sh = Sheet(*around(box, 12, None), 2)
        a, b = (scene(parts=[lip(MAIN, 5, 5.0, j, main=True)], low=low) for j in ([job], ()))
        return ends(cut(sh, a, box, mask=rim_mask, ref=b), box)
    return draw


SOFT = dict(left=2, right=2, top=2, bottom=3)                          # the dirt round a thing ends at nothing, not at a cut
SOFT_FOOT = {**SOFT, "bottom": 5}                                     # in the footer it would end on the mud


def small_screen(o, n, c, box, fade=SOFT, low=.1, zones=()):
    def draw():
        sh = Sheet(*around(box, 10, None), 2)
        sc = scene(parts=[lip(o, n, c, own_bites("lip", n, o.w))], low=low, zones=zones)
        return ramps(cut(sh, sc, box, rim_solid, rim_mask), **fade)
    return draw


def small_mid(y, h, c, n, period, box, low, bottom):
    def draw():
        sh = Sheet(*around(box, 10, None), 2, tx=(period, 64))
        return ramps(cut(sh, scene(parts=[lip(Rail("TB", y, period, h), n, c)], low=low), box, rim_solid, rim_mask), top=2, bottom=bottom)
    return draw


KEYS = dict(refresh=(10, 1085, 27), pip=(11, 701, 711.5), boy=(12, 798, 711.5), rocket=(13, 895, 711.5), hotrod=(14, 992, 711.5),
            tesla=(15, 1089, 711.5))


def key_scene(name, **state):
    n, x, y = KEYS[name]
    o = Box(x, y, 92, 30, 5)
    zones = [(x + 17, y + 9.5, 58, 11)] + ([(701, 694.5, 37, 12)] if name == "pip" else [])
    return o, scene(parts=[dict(kind="key", o=o, n=n, name=name, **state)], low=.1 if name == "refresh" else .93, zones=zones,
                    strokes=[] if state.get("lit") else key_strokes(n, x, y),
                    rust_runs=[(1105, 63, 12, 1.0, 910), (1162, 62, 13, 1.1, 911)] if name == "refresh" else ())


def key_ring(name, out):
    """The pocket round a key and the plate's losses there: the same picture for every state of the key."""
    def draw():
        o, sc = key_scene(name)
        box = (o.x - out, o.y - out, o.w + 2 * out, o.h + 2 * out)
        a = cut(Sheet(*around(box, 10), 2), sc, box, lambda r: 1 - step(r["parts"][0][1], 1.8, 3.6),
                lambda r: step(r["parts"][0][1], -2.2, -1.6))
        return ramps(a, **SOFT)
    return draw


def key_face(name, pressed):
    def draw():
        o, sc = key_scene(name, pressed=pressed)
        box = (o.x, o.y, o.w, o.h)
        return cut(Sheet(*around(box, 14), 2), sc, box, lambda r: np.ones(r["din"].shape, F),
                   lambda r: np.clip(.5 - r["parts"][0][1] * 2, 0, 1))
    return draw


def key_lit(pressed):
    """What lies over the flat accent face of the lit key: light on its rounded rim, three chips, the dark line round it."""
    def draw():
        o, sc = key_scene("boy", lit=True, pressed=pressed)
        sh = Sheet(*around((o.x, o.y, o.w, o.h), 14), 2)
        r = render(sh, sc)
        d, light = r["parts"][0][1], r["light"]
        e = 1 - step(-d, .9, 3.6 if pressed else 2.4)
        f = (1 + e * (np.clip(light, .45, 1.12) - 1)) ** (1 / 2.2)
        c, a = np.zeros(sh.shape + (3,), F) + (f > 1)[..., None], np.where(f > 1, (f - 1) * .8, 1 - f)
        gray = srgb(lin(hexc("#5e5a54")) * np.clip(light, .5, 1.3)[..., None])
        for col, k in ((gray, np.clip(r["bare"], 0, 1)), (hexc("#241c12"), r["contact"] * (d > -.45) * .9)):
            na = k + a * (1 - k)
            c = (col * k[..., None] + c * (a * (1 - k))[..., None]) / np.maximum(na, 1e-4)[..., None]
            a = na
        out = np.dstack([c, a * np.clip(.5 - d * 2, 0, 1)]).astype(F)
        return out[28:-28, 28:-28]
    return draw


def single(box, low=.1, m=10, **k):
    """A thing or a mark alone on the plate."""
    def draw():
        sc = scene(low=low, light_fall=head_fall if box[1] < 78 else None, **k)
        return ramps(cut(Sheet(*around(box, m), 2), sc, box), 1.5, 1.5, 1.5, 1.5)
    return draw


def round_part(box, part, low, mud=()):
    def draw():
        def solid(r):
            d = r["parts"][0][1]
            return 1 - step(d, *{"knob": (12, 14), "led": (3.2, 5)}[part["kind"]])
        sh = Sheet(*around(box, 10), 2)
        near = (lambda r: rim_mask(r) * (1 - step(r["parts"][0][1], 11, 16))) if mud else rim_mask      # only the mud in the dial
        return ramps(cut(sh, scene(parts=[part], low=low, mud=mud), box, solid, near), 2, 2, 2, 2)
    return draw


# ---- the widget: 300 px wide, any height ----------------------------------------------------------------------------------
WCASE, WMAIN, WPEAK = Box(0, 0, 300, 261, 14), Box(7, 52, 286, 185, 9), Box(169, 6.5, 122, 36, 9)
WSC = dict(dash=False, roll=4.0, canvas=(0, 0, 1200, 1048), corners=(.9, 1.0, .4, .5))
WJOBS = [("TR", -5, 27, 12, BIG, 1), ("TL", 2, 18, 8, WIDE, 1), ("T", 104, 32, 9, MID, 1), ("T", 206, 18, 3.4, PAIR, 0),
         ("B", 88, 22, 6, WIDE, 0), ("B", 206, 16, 3.4, TOOTH, 0)]
WSIDE = dict(left=[("L", 58, 12, 3.4, LONE, 0), ("L", 132, 30, 7, BIG, 1)], right=[("R", 82, 28, 7, WIDE, 0)])
WLIP = [("TL", 0, 16, 4.2, MID, 0), ("T", 176, 34, 4.2, BIG, 0), ("TR", 0, 14, 4.2, TOOTH, 0), ("B", 78, 26, 4, WIDE, 0),
        ("R", 108, 24, 3.8, MID, 0)]


def widget_fall(Y):
    return np.where(Y < 47, (1.05 - .11 * np.clip(Y / 47, 0, 1)) / .995, 1).astype(F)


def widget_mask(r):
    return np.clip(r["din"] * 4 + .5, 0, 1) * rim_mask(r)


def widget_solid(r):
    return np.maximum(rim_solid(r), 1 - step(r["din"], 4, 7))


def widget_head():
    sc = scene(frame=WCASE, case_jobs=WJOBS, low=.1, seams=[(47.0, 0)], rust_at=(300, 0), light_fall=widget_fall,
               parts=[lip(WPEAK, 0, 3.4, own_bites("lip", 0, 122)), lip(WMAIN, 1, 3.6, WLIP, main=True)],
               marks=[("smear", 134, 40, 22, 14, 0), ("f4", 121, 8, 10, 0, 0)], gouges=[[(113, 29), (134, 23), (161, 14)]],
               mud=[(52, 47, 50, 5, .75)], soot=[(193, 44.9, 70, .04, 1300, .8, 8)],
               rust_runs=[(122, 4, 36, 1.8, 900), (126, 4, 20, 1.0, 901), (119, 4, 14, .8, 902)],
               strokes=scuffed(61, 62, 9, 30, 6, -.04), zones=[(9, 17.5, 98, 17)], **WSC)
    box = (0, 0, 300, 76)
    return ramps(cut(Sheet(0, 0, 300, 92, 4), sc, box, widget_solid, widget_mask, flat_light(sc)), bottom=8)


def widget_foot():
    lamp = dict(kind="led", o=disc(150, 248, 4))
    sc = scene(frame=WCASE, case_jobs=WJOBS, low=.9, tide=247,
               parts=[lip(WMAIN, 1, 3.6, WLIP, main=True), dict(kind="screw", o=disc(13.5, 248, 2.5), n=0),
                      dict(kind="screw", o=disc(286.5, 248, 2.5), n=1), lamp],
               marks=[("f1", 94, 250, 11, 0, 0)],
               mud=[(0, 261, 58, 22, 1.15), (300, 261, 44, 19, 1.1), (172, 261, 40, 6, .6),
                    (2, 199, 6, 40, .75), (298, 213, 5, 26, .65)],
               **WSC)
    return ramps(cut(Sheet(0, 125, 300, 136, 4), sc, (0, 141, 300, 120), widget_solid, widget_mask), top=8)


def widget_side(left):
    def draw():
        side, at, inner, box = ("L", 0, 7, (0, 0, 12, 160)) if left else ("R", 300, 293, (288, 0, 12, 160))
        sh = Sheet(0 if left else 276, -12, 24, 184, 4, ty=(160, 48))
        sc = scene(frame=Rail(side, at, 160), low=.45, parts=[lip(Rail(side, inner, 160), 1, 3.6, main=True)],
                   **{**WSC, "corners": None})
        return cut(sh, sc, box, widget_solid, widget_mask)
    return draw


def widget_piece(left, box, job, run):
    def draw():
        sh = Sheet(*around((0 if left else 276, box[1], 24, box[3]), 12, WCASE), 4)
        a, b = (scene(frame=WCASE, case_jobs=j, low=.45, rust_runs=q, parts=[lip(WMAIN, 1, 3.6, main=True)], **WSC)
                for j, q in (([job], run), ((), ())))
        return ramps(cut(sh, a, box, mask=widget_mask, ref=b), top=2, bottom=2)
    return draw


# ---- the taskbar strip ------------------------------------------------------------------------------------------------------
# plate height: corner radius, the screen's inset on the left, the metal on the right, inset above, the screen's radius
STRIPS = {
    32: (8, 6, 20, 0, 9), 30: (8, 6, 20, 0, 9), 27: (7, 5, 18, 1, 7), 25: (6, 5, 18, 1, 6)}


def strip_part(h, which):
    """The strip is small and is drawn often: its caps and rails are whole pictures, the plate is inside them."""
    def draw():
        r, left, right, top, rr = STRIPS[h]
        sc = dict(dash=False, strip=True, roll=3.2, nick=.4, low=.4, canvas=(0, 0, 3760, 392))
        full = lambda q: np.ones(q["din"].shape, F)  # noqa: E731
        mask = lambda q: np.clip(q["din"] * 4 + .5, 0, 1) * strip_hole(q)  # noqa: E731
        if which == "mid":
            sh = Sheet(-12, 8, 184, h, 4, tx=(160, 48))
            s = scene(frame=Rail("TB", 8, 160, h), parts=[lip(Rail("TB", 8 + top, 160, h - 2 * top), 0, 2.4, main=True)], **sc)
            return cut(sh, s, (0, 8, 160, h), full, mask)
        o = Box(14, 8, 224, h, r)
        s = scene(frame=o, corners=(.35, .6, .2, .3), strip_corner=(238, 8), mud=[(14, 8 + h, 7, 9, 1.1)],
                  parts=[lip(Box(14 + left, 8 + top, 224 - left - right, h - 2 * top, rr), 0, 2.4, main=True),
                         dict(kind="led", o=disc(238 - right / 2, 8 + h / 2, 4))], **sc)
        x0, w = (14, 20) if which == "left" else (238 - 36, 36)
        return cut(Sheet(*around((x0, 8, w, h), 12, o), 4), s, (x0, 8, w, h), full, mask)
    return draw


def strip_hole(r):
    a = np.ones(r["din"].shape, F)
    for p, d, *_ in r["parts"]:
        if p["kind"] == "lip":
            a = a * step(d, -3.6, -3.2)
    return a


def print_wear():
    """How much of the ink is left, as alpha. It multiplies the alpha of every printed word."""
    s = Sheet(0, 0, 512, 64, 2, tx=(512, 64), ty=(64, 24))
    nz, nz2 = .5 + .15 * s.fbm(2.2, 881, 2), .5 + .214 * s.noise(13, 882)
    a = .985 - .045 * step(nz, .50, .75) - .06 * step(nz, .72, .80) - .02 * step(nz2, .72, .92)
    return np.dstack([np.ones(s.shape + (3,), F), np.maximum(a, .89)]).astype(F)


# ---- the list: name -> (how it is drawn, what parts.json says about it) ------------------------------------------------------
def R(x, y, w, h):
    return (x, y, w, h)


def catalogue():
    P = {}

    def add(name, draw, kind, repeat="none"):
        P[name] = (draw, dict(kind=kind, repeat=repeat))

    add("plate", plate, kind="plate", repeat="xy")
    add("head-light", head_light, kind="light", repeat="x")

    # the case. Each corner has a screw
    screws = []
    for name, box, jobs, low, fade, more in (
            ("case-tl", R(0, 0, 136, 140), [("TL", 4, 50, 17, WIDE, 1), ("T", 74, 22, 7, TOOTH, 0), ("L", 46, 26, 7, PAIR, 1)], .08,
             dict(right=OVER, bottom=OVER), dict(light_fall=head_fall, zones=BRAND, mud=[(8, 92, 14, 40, .55)])),
            ("case-tr", R(1064, 0, 136, 120), [("TR", -12, 92, 25, BIG, 1)], .08, dict(left=OVER, bottom=OVER),
             dict(light_fall=head_fall, rust_at=(1200, 0))),
            ("case-bl", R(0, 520, 240, 240), [], .92, dict(right=OVER, top=OVER),
             dict(zones=[(19, 712, 79, 12)], seams=[(FOOT_SEAM, 1)], tide=726, dents=[(9, 570, 6, 16, 1.2)],
                  gouges=[[(24, 719), (66, 730), (118, 734)]], strokes=scuffed(71, 74, 736, 30, 8, -.18),
                  mud=[(0, 760, 126, 37, 1.17), (5, 676, 15, 88, .9), (250, 760, 60, 13, .75), (330, 751, 150, 10, .80)])),
            ("case-br", R(1000, 560, 200, 200), [], .92, dict(left=OVER, top=OVER),
             dict(seams=[(FOOT_SEAM, 1)], tide=726, mud=[(1200, 760, 92, 30, 1.05), (1196, 670, 13, 58, .85), (950, 751, 170, 9, .72)]))):
        add(name, case_corner(box, jobs, low, fade, **more), kind="case corner")
        screws.append((name[-2:], case_screw(name[-2:], len(screws), jobs, low, **more)))
    add("case-top", case_edge("T", 0, 640, 24, R(0, 0, 640, 24), .05, dict(bottom=7), light_fall=head_fall), kind="case edge", repeat="x")
    add("case-bottom", case_edge("B", 760, 720, 30, R(0, 712, 720, 48), .95, dict(top=10), light_fall=foot_fall, tide=726,
                                 seams=[(FOOT_SEAM, 1)], mudrow=[(757, 12, .70)]), kind="case edge", repeat="x")
    add("case-left", case_edge("L", 0, 512, 20, R(0, 0, 20, 512), .45, dict(right=4)), kind="case edge", repeat="y")
    add("case-right", case_edge("R", 1200, 512, 20, R(1180, 0, 20, 512), .45, dict(left=4)), kind="case edge", repeat="y")
    for name, box, job in (
            ("loss-top-a", R(184, 0, 128, 20), ("T", 222, 62, 11, BIG, 0)),
            ("loss-top-b", R(452, 0, 52, 12), ("T", 452, 22, 4.5, LONE, 0)),
            ("loss-top-c", R(552, 0, 192, 24), ("T", 622, 92, 15, MID, 1)),
            ("loss-top-d", R(880, 0, 72, 12), ("T", 890, 34, 5.5, PAIR, 0)),
            ("loss-left-a", R(0, 152, 12, 48), ("L", 150, 20, 5, LONE, 0)),
            ("loss-left-b", R(0, 232, 20, 128), ("L", 270, 62, 12, BIG, 0)),
            ("loss-left-c", R(0, 424, 12, 84), ("L", 440, 40, 6, WIDE, 0)),
            ("loss-right-a", R(1180, 136, 20, 188), ("R", 205, 92, 13, WIDE, 1)),
            ("loss-right-b", R(1188, 412, 12, 68), ("R", 420, 30, 5.5, TOOTH, 0)),
            ("loss-right-c", R(1184, 532, 16, 84), ("R", 548, 38, 7, MID, 0)),
            ("loss-bottom-a", R(356, 740, 128, 20), ("B", 395, 60, 12, MID, 0)),
            ("loss-bottom-b", R(632, 744, 96, 16), ("B", 655, 44, 9, TOOTH, 1)),
            ("loss-bottom-c", R(860, 740, 140, 20), ("B", 905, 66, 11, WIDE, 0))):
        low = {"t": .05, "b": .95}.get(name[5], .45)
        add(name, case_piece(box, job, low), kind="edge loss")

    # the header seam, its mud
    add("seam-head", case_seam(800), kind="seam", repeat="x")
    add("ledge-a", ledge(R(204, 60, 336, 22), (372, 78, 104, 12.5, 1.14), GAUGE_WORDS), kind="mud")
    add("ledge-b", ledge(R(88, 62, 196, 20), (186, 78, 62, 10, .96), BRAND), kind="mud")
    add("ledge-c", ledge(R(908, 62, 160, 20), (988, 78, 50, 9, .92)), kind="mud")

    add("mud-foot-a", mud_foot(R(232, 724, 330, 36), [(0, 760, 126, 37, 1.17), (250, 760, 60, 13, .75), (330, 751, 150, 10, .80),
                                                      (330, 752, 75, 12, .42)], 12, 60), kind="mud")
    add("mud-foot-b", mud_foot(R(760, 724, 250, 36), [(1200, 760, 92, 30, 1.05), (870, 760, 110, 10, .7), (950, 751, 170, 9, .82),
                                                      (905, 752, 70, 12, .42)], 50, 12), kind="mud")

    # the big screen
    for name, box, low, fade in (("main-tl", R(7, 73, 84, 84), .2, dict(right=OVER, bottom=OVER)),
                                 ("main-tr", R(1109, 73, 84, 84), .2, dict(left=OVER, bottom=OVER)),
                                 ("main-bl", R(7, 609, 84, 88), .9, dict(right=OVER, top=OVER)),
                                 ("main-br", R(1109, 609, 84, 88), .9, dict(left=OVER, top=OVER))):
        add(name, main_corner(box, fade, low), kind="main corner")
    add("main-top", main_edge("T", 85, 560, R(0, 73, 560, 20), .15), kind="main edge", repeat="x")
    add("main-bottom", main_edge("B", 681, 560, R(0, 673, 560, 24), .9, main_runs(560)), kind="main edge", repeat="x")
    add("main-left", main_edge("L", 19, 448, R(7, 0, 20, 448), .45), kind="main edge", repeat="y")
    add("main-right", main_edge("R", 1181, 448, R(1173, 0, 20, 448), .45), kind="main edge", repeat="y")
    for name, box, job in (
            ("bite-top-a", R(160, 73, 128, 16), ("T", 196, 60, 5.5, WIDE, 0)),
            ("bite-top-b", R(560, 73, 216, 16), ("T", 640, 104, 6.5, BIG, 0)),
            ("bite-top-c", R(984, 73, 60, 16), ("T", 985, 26, 4.5, TOOTH, 0)),
            ("bite-bottom-a", R(428, 677, 208, 16), ("B", 505, 100, 6, MID, 1)),
            ("bite-bottom-b", R(912, 677, 84, 16), ("B", 925, 38, 5, PAIR, 0)),
            ("bite-left-a", R(7, 244, 16, 128), ("L", 215, 60, 6, WIDE, 1)),
            ("bite-right-a", R(1177, 140, 16, 92), ("R", 92, 42, 6, MID, 0)),
            ("bite-right-b", R(1177, 400, 16, 160), ("R", 385, 76, 6.5, BIG, 1))):
        add(name, main_piece(box, job, {"t": .15, "b": .9}.get(name[5], .45)), kind="collar bite")

    # the small screens: the gauges whole, the others as left cap, middle and right cap
    for i, x in enumerate((368, 452, 536)):
        box = R(x - 12, 0, 90, 74)
        add("gauge-" + "abc"[i], small_screen(Box(x, 8, 66, 54, 9), i, 4.0, box, zones=GAUGE_WORDS), kind="small screen")
    link, age = Box(797, 26, 134, 32, 9), Box(1005, 26, 66, 32, 9)
    add("link-left", small_screen(link, 3, 3.4, R(787, 14, 60, 56), {**SOFT, "right": 6}), kind="small screen")
    add("link-right", small_screen(link, 3, 3.4, R(889, 14, 52, 56), {**SOFT, "left": 6}), kind="small screen")
    add("age-left", small_screen(age, 4, 3.4, R(995, 14, 40, 56), {**SOFT, "right": 6}), kind="small screen")
    add("age-right", small_screen(age, 4, 3.4, R(1029, 14, 52, 56), {**SOFT, "left": 6}), kind="small screen")
    add("readout-mid", small_mid(26, 32, 3.4, 3, 192, R(0, 14, 192, 56), .1, 3), kind="small screen", repeat="x")
    for i, (x, left, right) in enumerate(((139, 36, 44), (264.5, 48, 36), (390, 48, 36))):
        o, words = Box(x, 711.5, 117.5, 28, 9), [(x, 696.5, 64, 12)]
        a, b = R(x - 8, 699.5, left + 8, 52), R(x + 117.5 - right, 699.5, right + 8, 52)
        add(f"cell-{'abc'[i]}-left", small_screen(o, 6 + i, 3.4, a, {**SOFT_FOOT, "right": 6}, .9, words), kind="small screen")
        add(f"cell-{'abc'[i]}-right", small_screen(o, 6 + i, 3.4, b, {**SOFT_FOOT, "left": 6}, .9), kind="small screen")
    add("cell-mid", small_mid(711.5, 28, 3.4, 8, 192, R(0, 699.5, 192, 52), .9, 5), kind="small screen", repeat="x")

    # keys, knob, screws, lamp
    for name, (n, x, y) in KEYS.items():
        o = 12 if name == "refresh" else 8
        add(f"key-{name}-ring", key_ring(name, o), kind="key ring")
        add(f"key-{name}", key_face(name, False), kind="key face")
        add(f"key-{name}-pressed", key_face(name, True), kind="key face")
    add("key-lit", key_lit(False), kind="key light")
    add("key-lit-pressed", key_lit(True), kind="key light")
    add("knob", round_part(R(637, 687, 64, 68), dict(kind="knob", o=disc(669, 719, 13.5)), .93, [(668, 743, 34, 13, .8)]), kind="knob")
    for which, draw in screws:
        add("screw-" + which, draw, kind="screw")
    add("lamp", round_part(R(774, 30, 24, 24), dict(kind="led", o=disc(786, 42, 4.5)), .1), kind="lamp ring")

    # loose marks
    for name, box, kw in (
            ("gouge", R(216, 8, 144, 56), dict(gouges=[[(224, 58), (262, 47), (304, 41), (352, 29)]], dents=[(300, 24, 15, 10, 1.2)])),
            ("scuff", R(606, 20, 56, 48), dict(marks=[("scuff", 633, 44, 46, 8, 0)])),
            ("flake-a", R(324, 57, 20, 16), dict(marks=[("f1", 334, 65, 15, 0, 0)])),
            ("flake-b", R(956, 58, 24, 18), dict(marks=[("f8", 968, 67, 16, 0, 0)])),
            ("flake-c", R(1046, 6, 24, 18), dict(marks=[("f2", 1058, 15, 15, 0, 0)])),
            ("flake-d", R(0, 374, 18, 20), dict(marks=[("f3", 9, 384, 12, 0, 0)], low=.45)),
            ("crumbs-a", R(782, 0, 28, 28), dict(marks=[("crumbs", 796, 13, 20, 12, 1)])),
            ("crumbs-b", R(584, 740, 28, 20), dict(marks=[("crumbs", 598, 752, 18, 0, 0)], low=.95)),
            ("rub-a", R(2, 182, 14, 28), dict(marks=[("rub", 9, 196, 12, 4, 0)], low=.45)),
            ("rub-b", R(1184, 338, 14, 28), dict(marks=[("rub2", 1191, 352, 11, 0, 0)], low=.45)),
            ("rub-c", R(112, 684, 20, 12), dict(marks=[("rub2", 121, 690, 7, 78, 0)], low=.9)),
            ("twin", R(1182, 470, 18, 32), dict(marks=[("twin", 1191, 486, 13, 6, 1)], low=.45)),
            ("smear", R(1106, 682, 44, 28), dict(marks=[("smear", 1128, 696, 34, 6, 1)], low=.9)),
            ("hair-a", R(680, 24, 56, 40), dict(strokes=bundle(51, 708, 44, 4))),
            ("hair-b", R(940, 8, 48, 36), dict(strokes=bundle(52, 964, 26, 3, .5))),
            ("hair-c", R(820, 64, 56, 14), dict(strokes=bundle(53, 848, 71, 3, -.1))),
            ("hair-d", R(192, 22, 32, 24), dict(strokes=scuffed(63, 208, 34, 16, 6, -.5))),
            ("drag", R(1112, 56, 56, 20), dict(strokes=scuffed(62, 1140, 66, 40, 7, -.08))),
            ("run-a", R(200, 0, 24, 68), dict(rust_runs=[(207, 2, 62, 1.6, 900), (212, 3, 34, 1.0, 901), (217, 2, 46, .9, 902)])),
            ("run-b", R(634, 4, 20, 46), dict(rust_runs=[(642, 7, 40, 1.6, 903), (647, 7, 22, .9, 904)])),
            ("run-c", R(256, 4, 12, 30), dict(rust_runs=[(262, 7, 24, 1.1, 905)])),
            ("run-left", R(2, 288, 16, 100), dict(rust_runs=[(10, 292, 92, 1.9, 906), (7, 300, 46, .9, 907)], low=.45)),
            ("run-right", R(1182, 218, 16, 128), dict(rust_runs=[(1191, 222, 120, 2.0, 908), (1188, 226, 60, .9, 909)], low=.45)),
            ("dark-left", R(0, 92, 12, 156), dict(runs=[(5.8, 96, 150, 1.9, .55, 136)], low=.45)),
            ("dark-right", R(1186, 106, 12, 136), dict(runs=[(1191.6, 110, 130, 1.9, .55, 8451)], low=.45)),
            ("soot-link", R(796, 57, 140, 28), dict(soot=[(799, 60.4, 132, .072, 1300, 1.0, 21)])),
            ("soot-age", R(1010, 57, 56, 20), dict(soot=[(1013, 60.4, 50, .06, 500, .7, 14)])),
            ("soot-refresh", R(1102, 55, 68, 20), dict(soot=[(1105, 57.9, 62, .06, 900, .7, 14)])),
            ("soot-cell-a", R(156, 738.5, 66, 14), dict(soot=[(159, 741.9, 60, .05, 200, .6, 9)], low=.9)),
            ("soot-cell-b", R(542.5, 738.5, 60, 14), dict(soot=[(545.5, 741.9, 54, .05, 1700, .6, 9)], low=.9))):
        add(name, single(box, **{"low": .1, **kw}), kind="mark")

    # the widget and the strip
    add("widget-head", widget_head, kind="widget")
    add("widget-left", widget_side(True), kind="widget", repeat="y")
    add("widget-right", widget_side(False), kind="widget", repeat="y")
    add("widget-foot", widget_foot, kind="widget")
    for name, left, box, job, run in (
            ("widget-loss-left-a", True, R(0, 58, 12, 28), WSIDE["left"][0], ()),
            ("widget-loss-left-b", True, R(0, 112, 12, 76), WSIDE["left"][1], [(3.4, 138, 46, 1.0, 903)]),
            ("widget-loss-right-a", False, R(288, 64, 12, 64), WSIDE["right"][0], [(296.5, 76, 40, 1.0, 904)])):
        add(name, widget_piece(left, box, job, run), kind="widget")
    for h in STRIPS:
        for which in ("left", "mid", "right"):
            add(f"strip-{h}-{which}", strip_part(h, which), kind="strip", repeat="x" if which == "mid" else "none")

    add("print-wear", print_wear, kind="mask", repeat="xy")
    return P


def case_seam(period):
    def draw():
        box = (0, 62, period, 28)
        sh = Sheet(*around(box, 12), 2, tx=(period, 96))
        sc = scene(seams=[(HEAD_SEAM, 0)], low=.1, light_fall=head_fall, mudrow=[(78, 7, .40)])
        return ramps(cut(sh, sc, box), top=4, bottom=4)
    return draw


def ledge(box, mud, zones=()):
    """Mud that dried on the header seam: the seam with it against the seam without it."""
    def draw():
        base = dict(seams=[(HEAD_SEAM, 0)], low=.1, light_fall=head_fall, zones=zones)
        a = cut(Sheet(*around(box, 12), 2), scene(mud=[mud], **base), box, ref=scene(**base))
        return ramps(a, left=4, right=4, top=2, bottom=3)
    return draw


# ---- files ----------------------------------------------------------------------------------------------------------------
def to_bytes(a):
    """8 bits, with the last bit or two dropped where the eye cannot see it: the files get a third smaller."""
    if a.shape[2] == 3:                                               # the plate: grain in grey, its tint held softly
        a = np.clip(a, 0, 1) * 255
        grey = a @ np.array([.2126, .7152, .0722], F)
        tint = blur(np.pad(a - grey[..., None], ((24, 24), (24, 24), (0, 0)), "wrap"), 8)[24:-24, 24:-24]
        return np.clip(np.round(grey / 2)[..., None] * 2 + np.round(tint), 0, 255).astype(np.uint8)
    al = np.round(np.clip(a[..., 3], 0, 1) * 255)
    al = np.where(al > 251, 255, np.where(al < 2, 0, np.where(al < 24, al, np.round(al / 4) * 4)))
    q, t = (np.select([al >= 200, al >= 96, al >= 32], v, 64)[..., None] for v in ((3, 6, 16), (1, 3, 8)))
    c = np.clip(a[..., :3], 0, 1) * 255
    grey = (c @ np.array([.2126, .7152, .0722], F))[..., None]        # the tint is kept finer than the grey: no green cast
    c = np.clip(np.round(grey / q) * q + np.round((c - grey) / t) * t, 0, 255)
    return np.dstack([np.where(al[..., None] > 0, c, 0), al]).astype(np.uint8)


def check_photos(folder):
    """Every photo must be the file that SOURCES.json names."""
    for s in json.loads((HERE / "SOURCES.json").read_text(encoding="utf-8"))["sets"]:
        for f in s["files"]:
            p = folder / f["file"]
            if not p.is_file():
                raise SystemExit(f"missing photo: {f['file']} (see {s['page']})")
            if hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
                raise SystemExit(f"not the expected file: {f['file']}")


def main():
    global TEX
    ap = argparse.ArgumentParser(description="Builds the parts of the Overseer case.")
    ap.add_argument("photos", type=Path, help="the folder with the CC0 photo sets (SOURCES.json)")
    ap.add_argument("--out", type=Path, default=HERE / "parts")
    ap.add_argument("--only", default="", help="names or beginnings of names, with commas")
    a = ap.parse_args()
    TEX = a.photos
    check_photos(TEX)
    a.out.mkdir(parents=True, exist_ok=True)
    only, total = tuple(x for x in a.only.split(",") if x), 0
    said = HERE / "parts.json"
    said = json.loads(said.read_text(encoding="utf-8"))["parts"] if said.is_file() else {}
    for name, (draw, meta) in catalogue().items():
        if only and not name.startswith(only):
            continue
        px = to_bytes(draw())
        path = a.out / f"{name}.webp"
        Image.fromarray(px).save(path, "WEBP", lossless=True, quality=100, method=6)
        total += path.stat().st_size
        if name in said and [said[name][k] * OUT for k in "wh"] != [px.shape[1], px.shape[0]]:
            print(f"parts.json gives another size for {name}")
        print(f"{name:22} {px.shape[1] / OUT:6g} x {px.shape[0] / OUT:<5g} {path.stat().st_size / 1024:7.1f} KB", flush=True)
    print(f"together {total / 1024:.0f} KB")


if __name__ == "__main__":
    main()

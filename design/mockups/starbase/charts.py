"""The three charts of the History figure, as the app's webui/charts.js draws them (solid bars, English).

The same classes and the same geometry, without the parts a still picture has no use for (tooltips, keyboard, focus rings):
calendar() and matrix() are the heat maps, columns() the daily chart with its average line and column tracks. A variant
colours them with the --chart-* variables (app.css) or restyles the mon-* classes, as it will in the app.
"""
from __future__ import annotations

from datetime import date
from math import ceil, floor

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


def _f(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _open(kind: str, width: float, height: float) -> str:
    return f'<svg class="mon-chart mon-{kind}" viewBox="0 0 {_f(width)} {_f(height)}" preserveAspectRatio="xMinYMin meet">'


def levels(values: list[float]) -> list[int]:
    """0 for nothing, else 1 to 4 by rank and by share of the top value."""
    used = sorted(v for v in values if v > 0)
    if not used:
        return [0] * len(values)
    q1, q2, q3 = (used[min(len(used) - 1, floor(p * len(used)))] for p in (0.25, 0.5, 0.75))
    return [0 if v <= 0 else max(1 if v <= q1 else 2 if v <= q2 else 3 if v <= q3 else 4, min(4, ceil(4 * v / used[-1])))
            for v in values]


def calendar(days: list[tuple[str, float]], width: float, text_w: float = 7.2, max_cell: int = 22) -> str:
    """Weeks in columns, Monday first. ``text_w`` is the width of a capital, for the month names' clearance."""
    gap, gutter, top = 3, 34, 20
    first = date.fromisoformat(days[0][0])
    dow0 = first.weekday()
    cols = ceil((dow0 + len(days)) / 7)
    cell = min(max_cell, max(7, floor((width - gutter + gap) / cols) - gap))
    pitch = cell + gap
    w, h = gutter + cols * pitch - gap, top + 7 * pitch - gap + 26
    out, end = [_open("calendar", w, h)], -1e9
    for i, (ymd, _value) in enumerate(days):
        day = date.fromisoformat(ymd)
        if day.day == 1:
            name = MONTHS[day.month - 1] + (f" {day.year % 100}" if day.month == 1 else "")
            x = min(gutter + (dow0 + i) // 7 * pitch, w - len(name) * text_w)
            if x >= end + 6:
                end = x + len(name) * text_w
                out.append(f'<text class="mon-t" x="{_f(x)}" y="12">{name}</text>')
    for k in (0, 2, 4):
        out.append(f'<text class="mon-t is-end" x="{gutter - 8}" y="{_f(top + k * pitch + cell / 2 + 4)}">{WEEKDAYS[k]}</text>')
    for i, level in enumerate(levels([value for _ymd, value in days])):
        col, row = divmod(dow0 + i, 7)
        today = " is-today" if i == len(days) - 1 else ""
        out.append(f'<rect class="mon-cell mon-l{level}{today}" x="{gutter + col * pitch}" y="{top + row * pitch}" width="{cell}" height="{cell}"/>')
    ly, lx = top + 7 * pitch - gap + 8, w - (5 * pitch + 78)
    out.append(f'<text class="mon-t is-end" x="{lx - 6}" y="{ly + cell - 1}">LESS</text>')
    out += [f'<rect class="mon-cell mon-l{k}" x="{lx + k * pitch}" y="{ly}" width="{cell}" height="{cell}"/>' for k in range(5)]
    out.append(f'<text class="mon-t" x="{lx + 5 * pitch + 4}" y="{ly + cell - 1}">MORE</text></svg>')
    return "".join(out)


def matrix(grid: list[list[float]], width: float, max_cell: int = 34) -> str:
    """Weekday by hour of the day."""
    gap, gutter, top, cols = 3, 40, 20, len(grid[0])
    cw = min(max_cell, max(8, floor((width - gutter + gap) / cols) - gap))
    ch = min(26, max(8, round(cw * 0.75)))
    out = [_open("matrix", gutter + cols * (cw + gap) - gap, top + len(grid) * (ch + gap) - gap + 4)]
    out += [f'<text class="mon-t is-mid" x="{_f(gutter + c * (cw + gap) + cw / 2)}" y="12">{c:02d}</text>' for c in range(0, cols, 3)]
    out += [f'<text class="mon-t is-end" x="{gutter - 8}" y="{_f(top + r * (ch + gap) + ch / 2 + 4)}">{name}</text>'
            for r, name in enumerate(WEEKDAYS)]
    for k, level in enumerate(levels([v for row in grid for v in row])):
        r, c = divmod(k, cols)
        out.append(f'<rect class="mon-cell mon-l{level}" x="{gutter + c * (cw + gap)}" y="{top + r * (ch + gap)}" width="{cw}" height="{ch}"/>')
    return "".join(out) + "</svg>"


def columns(values: list[float], width: float, height: float, average: str, labels: list[tuple[int, str]], gutter: float = 68) -> str:
    """Daily bars on their tracks, the average line with its label at the right, and the axis. ``labels`` are (column, text)."""
    top, plot = 4, height - 22
    pitch, peak = (width - gutter) / len(values), max(values)
    gap = max(1, min(4, pitch * 0.16))
    cw = max(1, pitch - gap)
    out = [_open("columns", width, height)]
    for i, value in enumerate(values):
        x, bar = i * pitch + gap / 2, max(1, value / peak * plot)
        out.append(f'<g class="mon-col"><rect class="mon-track" x="{_f(x)}" y="{top}" width="{_f(cw)}" height="{_f(plot)}" opacity=".35"/>')
        if value > 0:
            tone = "mon-hot" if i == len(values) - 1 else "mon-mark"
            out.append(f'<rect class="{tone}" x="{_f(x)}" y="{_f(top + plot - bar)}" width="{_f(cw)}" height="{_f(bar)}"/>')
        out.append("</g>")
    y = top + plot - sum(values) / len(values) / peak * plot
    out.append(f'<line class="mon-now" x1="0" x2="{_f(width - gutter)}" y1="{_f(y)}" y2="{_f(y)}"/>'
               f'<text class="mon-t is-strong" x="{_f(width - gutter + 6)}" y="{_f(y + 4)}">{average}</text>')
    for i, text in labels:
        anchor, x = ((" is-end", width - gutter) if i == len(values) - 1 else ("", 0) if i == 0
                     else (" is-mid", i * pitch + pitch / 2))
        out.append(f'<text class="mon-t{anchor}" x="{_f(x)}" y="{_f(height - 4)}">{text}</text>')
    return "".join(out) + "</svg>"

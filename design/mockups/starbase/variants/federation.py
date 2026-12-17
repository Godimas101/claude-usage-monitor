"""Federation: calm, technical, manual-like words; number blocks with every digit in a cell of its own; the tray icon."""
from __future__ import annotations

from html import escape
from math import sqrt

import samples
import tray
from kit import Variant as Shared

# The tray icon's whole pixels, by size: its shape is drawn by hand, never scaled.
#   edge the plate's rim; gap between the cap and the block; line an outline's width; split the black cut through a stale cap;
#   cap its width; round what each row gives up at the cap's corners; bars (first bar, cut) when paused; bite how deep it is
#   bitten when rate limited
GRID = {
    16: {"edge": 1, "gap": 1, "line": 1, "split": 2, "cap": 5, "round": (4, 2, 1, 1), "bars": (2, 1), "bite": 3},
    20: {"edge": 1, "gap": 1, "line": 1, "split": 2, "cap": 7, "round": (5, 3, 2, 1, 1), "bars": (3, 1), "bite": 4},
    24: {"edge": 2, "gap": 2, "line": 2, "split": 2, "cap": 7, "round": (5, 3, 2, 1, 1), "bars": (2, 2), "bite": 4},
    32: {"edge": 2, "gap": 2, "line": 2, "split": 4, "cap": 10, "round": (7, 5, 4, 3, 2, 1, 1), "bars": (4, 2), "bite": 6},
}


def _at(table: tuple[int, ...], row: int) -> int:
    return table[row] if 0 <= row < len(table) else 0


class Variant(Shared):
    id, short, name = "federation", "fed", "Federation"
    widget_cells, strip_cells, card_cells, meter_cells, month_cells = 20, 8, 32, 20, 6
    guard_in_title = ("holding",)
    page_width = 1010
    WORDS = {
        "title": "PLAN USAGE", "brand": "USAGE", "foot": "MONITOR 2.3",
        "sub": "Current window readings. Pace compares usage with elapsed time.",
        "status": {"live": "ONLINE", "stale": "STALE", "offline": "OFFLINE", "paused": "PAUSED", "rate_limited": "RETRYING",
                   "no_credentials": "NO SIGN-IN", "loading": "READING"},
        "message": {"expired": "SIGN-IN EXPIRED · USE CLAUDE CODE", "refused": "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE",
                    "no_login": "SIGN-IN REQUIRED · OPEN THE DASHBOARD", "offline": "NO CONNECTION · RETRYING"},
        "severity": {"warning": "CAUTION", "critical": "ALERT"},
        "reset": "RST {clock}", "cap": "CAP {percent}",
        "guard": "GUARD", "hold": "HOLD {countdown}", "hold_mark": "HOLD",
        "guard_armed": "GUARD ARMED", "guard_holding": "GUARD HOLDING", "resumes": "RESUMES {clock} (IN {countdown}).",
        "pace": {"ahead": "{points} PTS, AHEAD OF PACE", "on_pace": "{points} PTS, ON PACE", "behind": "{points} PTS, UNDER PACE",
                 "none": "PACE --"},
    }

    def digits(self, text: str) -> str:
        """Antonio's digits change width from 500 to 700: each sits in an equal cell (.dg), so no number shifts."""
        return "".join(f'<span class="dg">{c}</span>' if c.isdigit() else escape(c, quote=False) for c in text)

    def hover_row(self, model, row) -> str:
        """The reset stands under the cells, so its place on the first line holds a scoped limit's share."""
        return super().hover_row(model, row).replace('<span class="w-reset"></span>', f'<span class="w-reset">{escape(row.share_text or "")}</span>')

    def tray(self, state: str, size: int):
        """A lamp and a number block that fills from the bottom with the session percent, on a black plate. The lamp is the
        strip's half-pill cap and carries the link: whole, two bars (paused), cut through (stale), hollow (offline), bitten
        (rate limited). A warning puts a rail over and under the block, a critical reading an outline round it."""
        g, c, icon = GRID[size], tray.colours(self.id, state), tray.blank(size)
        edge, gap, line, split, wide, n = g["edge"], g["gap"], g["line"], g["split"], g["cap"], size - 2 * g["edge"]   # n: the art inside the plate's rim
        bitten, middle = state == "limited", n // 2
        corner = () if bitten else g["round"]

        def lamp(x: int, y: int) -> bool:
            if not (0 <= x < n and 0 <= y < n):
                return False
            if bitten:                                        # square where it was round, and a round bite out of it
                off = abs(y + 0.5 - n / 2) / (n / 2 - 1)
                return x < wide and not (off < 1 and x < round(g["bite"] * sqrt(1 - off * off)))
            return _at(corner, min(y, n - 1 - y)) <= x < wide

        def hollow(x: int, y: int) -> bool:
            return all(lamp(x + i, y + j) for i in range(-line, line + 1) for j in range(-line, line + 1))

        cut = {"stale": lambda x, y: middle - split // 2 <= y < middle + split // 2, "offline": hollow,
               "paused": lambda x, y: g["bars"][0] <= x < sum(g["bars"])}.get(state, lambda x, y: False)

        def plate(x: int, y: int) -> bool:                    # the rim follows the cap's curve; its other corners are just broken
            row, plain = min(y, size - 1 - y), (1,) if edge == 1 else (2, 1)
            return _at(corner or plain, row) <= x < size - _at(plain, row)

        tray.paint(icon, lambda x, y: plate(int(x), int(y)), c["bg"])
        tone = c["accent_alt"] if state == "paused" else c["stale"] if state in ("stale", "offline", "limited") else c["accent"]
        tray.paint(icon, lambda x, y: lamp(int(x) - edge, int(y) - edge) and not cut(int(x) - edge, int(y) - edge), tone)

        left, top, right, low = edge + wide + gap, edge, size - edge, size - edge
        if state in ("warning", "critical"):
            side = line if state == "critical" else 0
            tray.paint(icon, tray.rect(left, top, right, low), c["sev"])
            tray.paint(icon, tray.rect(left + side, top + line, right - side, low - line), c["bg"])
            inset = line + (1 if size < 32 else 2)
            left, top, right, low = left + (inset if side else 0), top + inset, right - (inset if side else 0), low - inset
        block = tray.rect(left, top, right, low)
        tray.paint(icon, block, c["track"])
        tray.paint(icon, tray.both(block, tray.rising(top, low, samples.tray_percent(state))), c["sev"])
        return icon

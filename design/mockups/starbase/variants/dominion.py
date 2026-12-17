"""Dominion: flat, imperative words with full stops; solid gauges that grow out of the spine."""
from __future__ import annotations

from html import escape

import samples
import tray
from kit import Variant as Shared, exact, whole


class Variant(Shared):
    id, short, name = "dominion", "dom", "Dominion"
    widget_cells = strip_cells = card_cells = meter_cells = month_cells = 0
    guard_in_title = ("armed", "holding")       # an unlit plate, a red one
    hover_keeps_reset = True        # the right wing hangs off the reset text
    page_width = 932
    WORDS = {
        "title": "PLAN USAGE", "brand": "USAGE", "foot": "",
        "sub": "Usage this window. Pace is usage against elapsed time.",
        # a status word is at most 8 characters: the head's side column holds no more
        "status": {"live": "ACTIVE", "stale": "STALE", "offline": "NO LINK", "paused": "PAUSED", "rate_limited": "WAIT",
                   "no_credentials": "NO LOGIN", "loading": "LOADING"},
        "message": {"expired": "SIGN-IN EXPIRED. USE CLAUDE CODE.", "refused": "REFUSED. RUN /login IN CLAUDE CODE.",
                    "no_login": "NO SIGN-IN FOUND. OPEN THE DASHBOARD.", "offline": "NO LINK. RETRYING."},
        "severity": {"warning": "WARNING", "critical": "CRITICAL"},
        "reset": "RST {clock}", "cap": "CAP {percent}",
        "guard": "GUARD", "hold": "HOLD {countdown}", "hold_mark": "",       # on the strip a barred plate says it, with no word
        "guard_armed": "GUARD ARMED", "guard_holding": "GUARD HOLDING", "resumes": "RESUMES {clock} (IN {countdown}).",
        "pace": {"ahead": "{points} PTS, AHEAD OF PACE", "on_pace": "{points} PTS, ON PACE", "behind": "{points} PTS, UNDER PACE",
                 "none": "PACE --"},
    }

    def reset(self, row, always: bool = False) -> str:
        """The right ledge is never bare: a limit with no reading yet says RST --."""
        return super().reset(row, always) or self.WORDS["reset"].format(clock="--")

    def hover_row(self, model, row) -> str:
        """The widget's row, taller: every row's reset stands on the right ledge, so a scoped limit's share moves under its
        label, beside the pace's plate on the axis. A long pace takes 2 px off each end of its plate, then the share's
        place. A tenth is set small."""
        html = self.widget_row(model, row, hover=True)
        html = html.replace(f'<span class="w-reset">{escape(self.reset(row))}</span>', f'<span class="w-reset">{escape(self.reset(row, always=True))}</span>')
        number = exact(row.percent) or ""
        if "." in number:
            html = html.replace(f"<b>{number}</b>", "<b>{}<small>.{}</small></b>".format(*number.split(".")))
        pace, share, names = self.pace(row), row.share_text or "", f"h-pace is-{row.pace or 'none'}"
        if share:                                   # a character is 6 px wide; the share starts 130 px left of the axis
            air = 130 - 6 * len(share) - 3 * len(pace)
            if air < 4 + 6:
                share = ""
            elif air < 4 + 8:
                names += " is-tight"
        share = share and f'<span class="h-share">{escape(share)}</span>'
        return f'<div class="h-item">{html}<div class="h-info">{share}<span class="{names}">{escape(pace)}</span></div></div>'

    def guard_block(self, model) -> str:
        """The guard's word on a plate, then a line for the caps (or the limits over them) and one for the resume time. A
        line that is too long breaks after a comma and nowhere else."""
        guard, words = model.guard, self.WORDS
        if guard is None:
            return ""
        if guard.holding:
            lines = [", ".join(f"{name.upper()} {whole(reading)}% (CAP {cap}%)" for name, reading, cap in guard.over_limits()) + ".",
                     words["resumes"].format(clock=(guard.resume_clock or "--").upper(), countdown=guard.resume_in)]
        else:
            lines = [", ".join(f"{name.upper()} {cap}%" for name, cap in guard.watched())]
        lines = [line.replace(" ", "\u00a0").replace(",\u00a0", ", ") for line in lines]
        word = words["guard_holding" if guard.holding else "guard_armed"]
        return f'<div class="h-guard is-{guard.state}"><b>{escape(word)}</b>{"".join(f"<span>{escape(line)}</span>" for line in lines)}</div>'

    def strip_item(self, model, row, key: str) -> str:
        html = super().strip_item(model, row, key)
        return html.replace('class="s-item', 'class="s-item is-full', 1) if (row.percent or 0) >= 99.5 else html

    def tray(self, state: str, size: int, over: str = ""):
        """A black screen in a wall plate, the spine down its middle. The spine is the lamp: solid (live), split (paused), a
        hollow outline (stale), one broken open at the top (offline), one with its lower half filled (limited). The session
        percent rises in a column on each side of it. The sizes are whole pixels of the left half; the right half is its
        mirror image.

        ``over`` is the severity, "warning" or "critical", of the reading under another ``state``: a paused icon keeps it,
        one that is not live hides it."""
        level = over or (state if state in ("warning", "critical") else "")
        dead, percent = state in ("stale", "offline", "limited"), samples.tray_percent(over or state)
        hot = level == "critical" and not dead
        c, icon = tray.colours(self.id, state if dead else level or state), tray.blank(size)
        mid, low, base, off_mid, off_low = (c[name] for name in ("spine_mid", "spine_low", "spine_base", "off_mid", "off_low"))
        half, wall, cut, n, gap = size // 2, size // 12, round(size / 11), size // 8, 2 if size < 24 else 3
        bottom, outer, near = size - wall, half - n, half - n - max(1, size // 16)      # the screen's end, the spine's edge, a gauge's end

        def plate(inset: int):
            return lambda x, y: inset <= x < size - inset and inset <= y < size - inset and min(x, size - x) + min(y, size - y) - 2 * inset > cut

        def put(colour: str, x0: int, y0: int, x1: int, y1: int) -> None:
            for a, b in ((x0, x1), (size - x1, size - x0)):
                tray.paint(icon, tray.both(plate(wall), tray.rect(a, y0, b, y1)), colour)

        def steps(reach: int) -> int:
            """Whole pixels of a gauge, at least one for any usage."""
            return 0 if percent <= 0 else max(1, round(reach * min(percent, 100) / 100))
        tray.paint(icon, plate(0), c["warn"] if level == "warning" and not dead else c["bg"])
        tray.paint(icon, plate(wall), c["surface"])
        if hot:
            # a red plate over the whole screen, which rises with the percent and closes round a black slot, all that is left
            # of the spine; paused splits the slot
            put(c["alert"], wall, bottom - steps(bottom - wall), half, bottom)
            core = size // 16
            put(c["ink"], half - core, wall + 3, half, bottom - 3)
            if state == "paused":
                put(c["alert"], half - core, half - gap, half, half + gap)
            return icon
        if size >= 32:                                                                              # the rails
            put(off_mid if dead else c["accent_alt"], 3, wall + 1, 4, bottom - 1)
        x0 = size // 6                                                                              # the gauge
        put(off_low if dead else c["track"], x0, x0, near, size - x0)
        put(c["sev"], x0, size - x0 - steps(size - 2 * x0), near, size - x0)
        if dead:                                                                                    # the spine
            top, edge = wall + round((bottom - wall) * 0.4) if state == "offline" else wall, 1 if size < 32 else 2
            put(c["stale"], outer, top, half, bottom)
            put(c["surface"], outer + edge, top if state == "offline" else top + edge, half, half if state == "limited" else bottom - edge)
        else:                                       # half its bars, from the outer one in to the core
            for k, colour in enumerate({2: (mid, c["accent"]), 3: (low, mid, c["accent"]), 4: (low, base, mid, c["accent"])}[n]):
                put(colour, outer + k, wall, outer + k + 1, bottom)
            if state == "paused":
                put(c["surface"], outer, half - gap, half, half + gap)
        return icon

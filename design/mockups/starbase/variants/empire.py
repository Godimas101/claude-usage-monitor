"""Empire: short, blunt, martial words; triangle cells; a row that gives way in a fixed order (fit)."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
from html import escape

from PIL import ImageFont

import fonts
import samples
import tray
from kit import Variant as Shared, whole
from usage_monitor.agent import guard
from usage_monitor.data.models import ApiStatus
from usage_monitor.i18n import ENGLISH
from usage_monitor.render import dump
from usage_monitor.render.model import Row, WidgetModel, build_model

ROW = 276                           # px: the line that holds a row's lamp, label, word, reset and percent
MESSAGE = 260                       # px: one line of the message plate
LAMP = {"normal": 10, "warning": 11, "critical": 10}
# draft words, to try the longest labels and messages; the real ones are the translators'
FRENCH = {"title": "USAGE PLAN", "live": "SUIVI", "severity": {"warning": "EN HAUSSE", "critical": "DANGER"}, "reset": "RAZ {clock}"}
TURKISH = {"title": "KULLANIM", "stale": "ESKİ", "reset": "BİTİŞ {clock}", "refused": "GİRİŞ REDDEDİLDİ · CLAUDE CODE'DA /login KOMUTUNU ÇALIŞTIRIN"}


@lru_cache(maxsize=None)
def _face(file: str, weight: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(fonts.APP_FONTS / file), 1000)
    font.set_variation_by_axes([weight])
    return font


def text_width(text: str, size: float, weight: int, tracking: float) -> float:
    """The width of a run in Empire's face, V and v taken from Oxanium, as the skin will measure it."""
    file = {"V": "oxanium/Oxanium-Variable.ttf"}
    return sum(_face(file.get(c.upper(), "kufam/Kufam-Variable.ttf"), weight).getlength(c) / 1000 * size + tracking * size for c in text)


class Variant(Shared):
    id, short, name = "empire", "emp", "Empire"
    widget_cells, strip_cells, card_cells, meter_cells, month_cells = 40, 8, 32, 20, 6
    page_width = 944
    WORDS = {
        "title": "PLAN USAGE", "brand": "USAGE", "foot": "",
        "sub": "Share of the plan spent this window. Pace measures spending against time.",
        "status": {"live": "TRACKING", "stale": "STALE", "offline": "NO LINK", "paused": "PAUSED", "rate_limited": "WAIT",
                   "no_credentials": "NO ACCESS", "loading": "READING"},
        "message": {"expired": "SIGN-IN LAPSED · USE CLAUDE CODE", "refused": "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE",
                    "no_login": "NO ACCESS GRANTED · OPEN THE DASHBOARD", "offline": "NO LINK. LAST READING SHOWN."},
        "severity": {"warning": "RISING", "critical": "DANGER"},
        "reset": "RST {clock}", "cap": "CAP {percent}",
        "guard": "GUARD", "hold": "HOLD {countdown}", "hold_mark": "HOLD",
        "guard_armed": "GUARD ARMED", "guard_holding": "HOLD", "resumes": "RESUMES {clock}",
        "pace": {"ahead": "{points} PTS, AHEAD OF PACE", "on_pace": "{points} PTS, ON PACE", "behind": "{points} PTS, UNDER PACE",
                 "none": "PACE --"},
    }

    # ── The row's line: what gives way ───────────────────────────────────────

    def fit(self, row: Row, word: str) -> tuple[str, bool, tuple[int, float]]:
        """(the reset as it fits beside the row's word, whether the row is set tight, the label's size and tracking).

        The steps, in order: everything at its normal set; everything tight; the reset's day without its clock, normal
        then tight; no reset; then the label gives up its tracking and shrinks to 11 and 10 px. A row with no word always
        has room in English. A scoped row's share has no shorter form."""
        full = super().reset(row)
        if row.percent is None:
            return full, False, (12, .06)
        number, critical = whole(row.percent), word != "" and word != self.WORDS["severity"]["warning"]
        lamp = (LAMP["critical"] if critical else LAMP["warning"] if word else LAMP["normal"]) + 6
        digits = text_width(number, 21, 800, 0) + text_width("%", 14, 800, 0)

        def room(tight: bool, label: tuple[int, float] = (12, .06)) -> float:
            """What is left for the reset, its own gap taken."""
            gap = 4 if tight else 6
            chip = text_width(word, 10, 800, .04 if tight else .08) + (12 if tight else 18) + gap if word else 0
            percent = digits + (11 if tight else 14) if critical else digits if tight else max(48, digits)
            return ROW - lamp - text_width(row.label, label[0], 700, label[1]) - chip - gap - percent - gap
        # the day alone, unless the reset is today or the row shows its share
        day = "" if row.share_text or row.resets_same_day is not False else self.WORDS["reset"].format(clock=row.resets_text.upper().split(" ")[0].strip(",."))
        for text in filter(None, (full, day)):
            for tight in (False, True):
                if text_width(text, 10, 600, 0 if tight else .04) <= room(tight):
                    return text, tight, (12, .06)
        for tight, label in ((False, (12, .06)), (True, (12, .06)), (True, (12, 0)), (True, (11, 0)), (True, (10, 0))):
            if room(tight, label) >= -6:
                return "", tight, label
        return "", True, (10, 0)

    def reset(self, row: Row, always: bool = False) -> str:
        return super().reset(row, always) if always else self.fit(row, self._word or self.WORDS["severity"].get(row.severity, ""))[0]

    _word = ""                      # the word of the row being drawn: the severity's or the guard's CAP nn%
    _tight = False                  # a row of this widget is set tight, so every row with a word is

    # ── Floating widget and hover card ───────────────────────────────────────

    def guard_word(self, model: WidgetModel) -> str | None:
        """HOLD gives up its time while the status is not live: its lamp and word need the room."""
        if model.guard is not None and model.guard.holding and samples.status_key(model) != "live":
            return self.WORDS["hold_mark"]
        return super().guard_word(model)

    def widget_row(self, model: WidgetModel, row: Row, *, hover: bool = False, pace_at: float | None = None) -> str:
        """The shared row, with its set (is-tight). In the hover card, on a live link, the cells past the guard's cap are hollow:
        in the floating widget the guard touches no row but the ones it holds on."""
        self._word = word = self.chip(model, row)
        html = super().widget_row(model, row, hover=hover, pace_at=pace_at)
        self._word = ""
        _reset, tight, (size, tracking) = ("", False, (12, .06)) if hover else self.fit(row, word)
        if tight or (self._tight and word and not hover):
            html = html.replace('class="w-row', 'class="w-row is-tight', 1)
        if (size, tracking) != (12, .06):
            html = html.replace('class="w-label"', f'class="w-label" style="font-size:{size}px;letter-spacing:{tracking}em"', 1)
        cap = model.guard.caps.get(row.key) if model.guard and hover and not model.stale else None
        if cap:
            count = self.widget_cells
            head, cells, tail = html.partition(self.cells(count, self.gauge(row, hover)))
            lit = cells.count('class="on"')
            html = head + "".join('<i class="on"></i>' if k < lit else '<i class="cap"></i>' if k / count * 100 >= cap else "<i></i>" for k in range(count)) + tail
        return html

    def widget(self, model: WidgetModel, **how) -> str:
        self._tight = any(self.fit(row, self.chip(model, row))[1] for row in model.rows)
        html, message = super().widget(model, **how), self.message(model)
        if message and " · " in message and text_width(message, 10, 800, 0) > MESSAGE:     # two lines, broken at the dot
            html = html.replace('class="w-msg is-long">' + escape(message), 'class="w-msg is-two">' + "<br>".join(map(escape, message.split(" · "))))
        return html

    def guard_block(self, model: WidgetModel) -> str:
        """The hover card's foot: a plate with the guard's state, then the caps it watches, or the resume time and the
        limits that reached their cap."""
        mark, words = model.guard, self.WORDS
        if mark is None:
            return ""
        if mark.holding:
            plate = super().guard_word(model)
            facts = [words["resumes"].format(clock=(mark.resume_clock or "--").upper())]
            facts += [f"{name.upper()} {whole(reading)}% (CAP {cap}%)" for name, reading, cap in mark.over_limits()]
        else:
            plate, facts = words["guard_armed"], [f"{name.upper()} {cap}%" for name, cap in mark.watched()]
        return f'<div class="h-guard is-{mark.state}"><b>{escape(plate)}</b><span>{"</span><span>".join(map(escape, facts))}</span></div>'

    # ── The controls board: what no sample state shows ───────────────────────

    def controls(self, board: str) -> str:
        old = "".join(self.limit_card(*card) for card in samples.LIMIT_CARDS["severity"])
        return super().controls(board + f'<div class="is-old d-grid span-12">{old}</div>' + self._cases())

    def _cases(self) -> str:
        """A word on every long row, French (the longest labels), the Turkish refusal (the longest message), a cap far under the
        warning level, and what meets on a dead link: a hold, a warning and a critical row. Then three strips like it."""
        def made(state, locale=ENGLISH, **change) -> WidgetModel:
            return build_model(replace(state, **change), samples.NOW, locale=locale)

        def usage(state, *values: float):
            return replace(state.usage, limits=[replace(limit, percent=value) for limit, value in zip(state.usage.limits, values)])

        def words(**change) -> "Variant":
            other = Variant()
            other.WORDS = {**self.WORDS, **change}
            return other
        status = self.WORDS["status"]
        french = words(title=FRENCH["title"], status={**status, "live": FRENCH["live"]}, severity=FRENCH["severity"], reset=FRENCH["reset"])
        turkish = words(title=TURKISH["title"], status={**status, "stale": TURKISH["stale"]}, reset=TURKISH["reset"], message={"refused": TURKISH["refused"]})
        critical, stale = map(dump.sample_state, ("critical", "stale3"))

        def held(limits):
            return guard.evaluate(guard.limits_doc(limits), {**dump.GUARD_SAMPLE_POLICY, "session_cap": 60}, samples.NOW)
        low, high_use = usage(critical, 62, 58, 12), usage(critical, 93, 78, 12)
        old = {"usage": high_use, "usage_fetched_at": samples.NOW - timedelta(minutes=41)}
        dead = made(critical, status=ApiStatus.OFFLINE, guard=held(high_use), **old)
        fr, tr = (replace(ENGLISH, setting=code, language=code, format=tag, clock=24) for code, tag in (("fr", "fr-FR"), ("tr", "tr-TR")))
        cases = (("A WORD ON EVERY LONG ROW", self.widget(made(critical, usage=usage(critical, 41, 78, 93)))),
                 ("FRENCH, THE LONGEST LABELS (DRAFT)", french.widget(made(critical, fr, usage=usage(critical, 78, 93, 100)))),
                 ("TURKISH, A MESSAGE OF TWO LINES (DRAFT)", turkish.widget(made(stale, tr, signin_refused=403))),
                 ("A CAP OF 60%, REACHED", self.widget(made(critical, usage=low, guard=held(low)))),
                 ("THE GUARD HOLDS, THE LINK IS DOWN", self.widget(dead)))
        strips = (("RATE LIMITED, ONE WARNING, ONE CRITICAL", made(critical, status=ApiStatus.RATE_LIMITED, **old)),
                  ("THE GUARD HOLDS, THE LINK IS DOWN", dead), ("PAUSED", samples.model("paused")))
        named = [f"<p>{name}</p>{art}" for name, art in cases]
        named.append("".join(f"<p>{name}</p>{self.taskbar(model, 'dark', 48)}" for name, model in strips))
        return '<div class="fit span-12">' + "".join(f"<div>{part}</div>" for part in named) + "</div>"

    # ── Tray icon ────────────────────────────────────────────────────────────

    def tray(self, state: str, size: int):
        """A flat-top hexagon in a red frame, 1 px up to 20 px and 2 px from 24 px, with a black gap of the same width inside: a
        tank that fills from the bottom with the session percent, on whole rows. A warning has the widget's rising triangle
        knocked out of the fill, a critical reading the forward one. A state that is not live is the status lamp instead: hollow
        (stale), one side gone (offline), the left and right pairs of its six triangles lit (paused), the lower three (limited),
        the top one alone (loading: no sample icon has it)."""
        c, icon, m = tray.colours(self.id, state), tray.blank(size), size / 2
        wall = 1 if size < 24 else 2
        lamps = {"paused": (0, 2, 3, 5), "limited": (3, 4, 5), "loading": (1,)}

        def hexagon(inset: float) -> tray.Shape:
            half = m - inset
            rise = half * 0.866
            return tray.polygon((m - half, m), (m - half / 2, m - rise), (m + half / 2, m - rise), (m + half, m), (m + half / 2, m + rise), (m - half / 2, m + rise))
        lit, rise = hexagon(2 * wall), (m - 2 * wall) * 0.866
        tray.paint(icon, hexagon(0), c["border_dim"] if state in ("stale", "offline", "limited", "loading") else c["border"])
        tray.paint(icon, hexagon(wall), c["bg"])
        if state in ("stale", "offline"):
            # the ring is 2 px thick, 3 at 32 px; offline it is open from the right corner to past the upper right one
            ring = tray.without(lit, hexagon(2 * wall + (2 if size < 32 else 3) * 1.155))
            gone = lambda x, y: y < m + 1 and x > m and (m - y) < 2.9 * (x - m)
            tray.paint(icon, tray.without(ring, gone) if state == "offline" else ring, c["stale"])
        elif state in lamps:
            tray.paint(icon, lit, c["track"])
            tray.paint(icon, tray.both(lit, tray.sector(m, m, *lamps[state])), c["text_dim"] if state == "loading" else c["sev"])
            # the seams between the six triangles: 1 px, 2 at 32 px; the level one is 2 px, as an even icon has no middle row
            seam = 1.0 if size < 32 else 2.0
            tray.paint(icon, tray.both(lit, lambda x, y: abs(y - m) < 1 or min(abs((y - m) - 1.732 * (x - m)), abs((y - m) + 1.732 * (x - m))) < seam), c["bg"])
        else:
            tray.paint(icon, lit, c["track"])
            tray.paint(icon, tray.both(lit, tray.rising(round(m - rise), round(m + rise), samples.tray_percent(state))), c["sev"])
            if state != "live":
                # the mark's rows, from its point: 60 degrees, one pixel wider a side every other row (or every row and a bit)
                long, deep = {16: (8, 7), 20: (10, 9), 24: (10, 9), 32: (14, 12)}[size]
                for k in range(deep):
                    half = max(1, round((k + 1) * long / 2 / deep))
                    if state == "warning":
                        y = m - deep // 2 + k - 1
                        tray.paint(icon, tray.rect(m - half, y, m + half, y + 1), c["bg"])
                    else:
                        x = m + deep - deep * 2 // 5 - k - 1
                        tray.paint(icon, tray.rect(x, m - half, x + 1, m + half), c["bg"])
        return icon

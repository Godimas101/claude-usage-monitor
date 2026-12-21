"""Republic: cold, formal, spaced words; slanted keys."""
from __future__ import annotations

from dataclasses import replace
from html import escape
from typing import Any, Sequence

import samples
import tray
from kit import Variant as Shared, exact, whole
from usage_monitor.data.models import ApiStatus
from usage_monitor.render.model import Row, WidgetModel

# The tray icon by size, in whole px: the plate's top and bottom rows and how far it narrows per side; its outline; the key's
# top and bottom rows, its left edge at the foot, its width and how far its head leans; the rim of a hollow key; the
# warning's base; the two ends of a broken key; the lamp's left, top, width and height, and its lean.
TRAY = {16: (1, 15, 1, 1, 3, 13, 4, 5, 4, 1, 1, 3, (2, 3, 3, 3, 1)),
        20: (1, 19, 1, 1, 4, 16, 5, 6, 5, 1, 2, 4, (3, 4, 3, 4, 2)),
        24: (2, 22, 2, 1, 5, 19, 6, 7, 6, 1, 2, 4, (3, 5, 4, 4, 2)),
        32: (2, 30, 2, 2, 7, 25, 8, 9, 8, 2, 3, 6, (6, 7, 5, 5, 2))}


class Variant(Shared):
    id, short, name = "republic", "rep", "Republic"
    widget_cells, strip_cells, card_cells, meter_cells, month_cells = 12, 8, 32, 20, 6
    page_width = 894
    WORDS = {
        "title": "PLAN USAGE", "brand": "USAGE", "foot": "",
        "sub": "Allowance consumed in the current window, measured against elapsed time.",
        "status": {"live": "LINKED", "stale": "STALE", "offline": "NO LINK", "paused": "SUSPENDED", "rate_limited": "RATE LIMIT",
                   "no_credentials": "NO IDENTITY", "loading": "AWAITING"},
        "message": {"expired": "CREDENTIALS LAPSED · USE CLAUDE CODE", "refused": "REFUSED · RUN /login IN CLAUDE CODE",
                    "no_login": "IDENTITY NOT SET · OPEN THE DASHBOARD", "offline": "NO LINK TO SERVICE"},
        "severity": {"warning": "ELEVATED", "critical": "CRITICAL"},
        "reset": "RST {clock}", "cap": "CAP {percent}",
        "guard": "GUARD", "hold": "HOLD · {countdown}", "hold_mark": "HOLD",
        "guard_armed": "GUARD ARMED", "guard_holding": "GUARD HOLDING", "resumes": "RESUMES {clock} (IN {countdown}).",
        "pace": {"ahead": "{points} PTS, AHEAD OF PACE", "on_pace": "{points} PTS, ON PACE", "behind": "{points} PTS, UNDER PACE",
                 "none": "PACE --"},
    }

    # ── Floating widget and hover card ───────────────────────────────────────

    def reset(self, row: Row, always: bool = False) -> str:
        """A limit with no reading keeps its line."""
        return super().reset(row, always) or self.WORDS["reset"].format(clock="--")

    def head_words(self, model: WidgetModel) -> tuple[str, str]:
        """The guard's key and the status key, "" for one that is not drawn. While the guard holds, its key takes the place of
        LINKED; any other status stays, so the guard gives up its countdown and stands beside it."""
        guard, status = self.guard_word(model) or "", self.status(model)
        if guard and model.guard.holding:
            return (guard, "") if samples.status_key(model) == "live" else (self.WORDS["hold_mark"], status)
        return guard, status

    def widget_head(self, model: WidgetModel) -> str:
        """The guard's key and the status key stand side by side from the right."""
        guard, status = self.head_words(model)
        if not guard:
            return super().widget_head(model)
        keys = f'<span class="w-guard">{escape(guard)}</span>' + (f'<span class="w-status">{escape(status)}</span>' if status else "")
        return (f'<div class="w-head"><span class="w-title">{escape(self.WORDS["title"])}</span><span class="w-keys">{keys}</span>'
                f'<span class="w-age">{escape(model.age_text or "")}</span></div>')

    def widget_row(self, model: WidgetModel, row: Row, *, hover: bool = False, pace_at: float | None = None) -> str:
        """A long label beside a key draws closer, then is set smaller; the hover card's tenths too. (The skin measures the
        words; a count of their letters stands in for it here.)"""
        html, letters = super().widget_row(model, row, hover=hover, pace_at=pace_at), len(row.label + self.chip(model, row))
        if self.chip(model, row) and letters > 17:
            html = html.replace('class="w-row', f'class="w-row {"is-squeezed" if letters > 21 else "is-close"}', 1)
        if hover and "." in (exact(row.percent) or ""):
            html = html.replace("<b>", '<b class="is-tenth">', 1)
        return html

    def widget(self, model: WidgetModel, *, hover: bool = False, options: Sequence[str] = (), pace_at: Sequence[float] = ()) -> str:
        html = super().widget(model, hover=hover, options=options, pace_at=pace_at)
        guard, status = self.head_words(model)
        lamp = status and samples.status_key(model) in ("live", "paused", "offline", "rate_limited")        # as wide as two letters
        if len(guard + status) + (2 if lamp else 0) > 14 or len(self.WORDS["title"]) > 10:
            html = html.replace('class="w ', 'class="w is-tight ', 1)
        message = self.message(model) or ""
        if len(message) > 38:                                    # two lines, cut at the dot
            lines = "".join(f"<span>{escape(line)}</span>" for line in message.split(" · "))
            html = html.replace(f'class="w-msg is-long">{escape(message)}', f'class="w-msg is-two">{lines}', 1)
        return html

    def guard_block(self, model: WidgetModel) -> str:
        """The lead, the limits and the resume time, each on a line of its own; a line too long breaks between two limits."""
        lead, span, rest = super().guard_block(model).replace("). ", ").\n").partition("<span>")
        limits, end, resumes = rest.partition("\n")
        return lead + span + limits.replace(" ", "\u00a0").replace(",\u00a0", ", ") + end + resumes

    def strip_item(self, model: WidgetModel, row: Row, key: str) -> str:
        """100% fills its keystone, so it keeps its place."""
        html = super().strip_item(model, row, key)
        return html.replace('class="s-item', 'class="s-item is-full', 1) if whole(row.percent) == "100" else html

    # ── The controls board: two keys in the head, an old limit, the longest words, and two states at once ──

    def controls(self, board: str) -> str:
        def card(title: str, meta: str, data: str, *widgets: str) -> str:
            return (f'<x-card names="span-12" title="{title}" meta="{meta}" data="{data}"><div style="display:flex;justify-content:space-around;'
                    f'align-items:flex-start;padding:6px 0 10px">{"".join(widgets)}</div></x-card>')

        armed, held = (samples.model(name) for name in ("guard_armed", "guard_hold_session"))
        tenths = replace(armed, rows=[replace(armed.rows[0], percent=78.6, severity="warning", pace="ahead"), *armed.rows[1:]])
        french, spanish, turkish = (Spoken(language) for language in LANGUAGES)
        old = f'<div class="is-old" style="width:372px">{self.limit_card(*samples.LIMIT_CARDS["severity"][1])}</div>'
        extra = card("TWO KEYS IN THE HEAD; AN OLD LIMIT", "HOLDING WHILE SUSPENDED · HOLDING WHILE STALE · A CRITICAL LIMIT, THE SIGN-IN EXPIRED", "head",
                     self.widget(replace(held, status=ApiStatus.PAUSED)), self.widget(replace(held, status=ApiStatus.STALE, stale=True)), old)
        extra += card("LONGER WORDS", "FRENCH, SPANISH, TURKISH: DRAFT WORDS, TO SHOW WHERE EACH ROOM ENDS", "words",
                      french.widget(french.said(samples.model("worst"))), spanish.widget(spanish.said(tenths), hover=True),
                      turkish.widget(turkish.said(samples.model("stale3"))))
        # what no sample state holds: a critical and a warning at once, then with the link down, then without the plate
        critical = samples.model("critical")
        both = replace(critical, rows=[critical.rows[0], replace(critical.rows[1], percent=78.0, severity="warning"), *critical.rows[2:]])
        strips = "".join(self.taskbar(replace(both, status=status, stale=status not in (ApiStatus.LIVE, ApiStatus.PAUSED)), tone, 48, options=options)
                         for status, tone, options in ((ApiStatus.STALE, "dark", ()), (ApiStatus.OFFLINE, "light", ()), (ApiStatus.LIVE, "light", ("clear",)),
                                                       (ApiStatus.OFFLINE, "light", ("clear",)), (ApiStatus.RATE_LIMITED, "light", ("clear",)), (ApiStatus.PAUSED, "light", ("clear",))))
        extra += card("TWO STATES AT ONCE", "STALE, NO LINK · THEN NO PLATE: LINKED, NO LINK, RATE LIMIT, SUSPENDED", "together",
                      f'<div style="display:grid;grid-template-columns:repeat(3,max-content);gap:8px 20px">{strips}</div>')
        # the guard armed is a key here too, as on the widget
        board = board.replace('<span class="nm-chip">{{guard}}</span>', '<span class="nm-chip is-armed">{{guard}}</span>')
        return super().controls(board + extra)

    # ── Tray icon ────────────────────────────────────────────────────────────

    def tray(self, state: str, size: int):
        """One leaning key on a keystone plate, filling from its foot with the session percent, under a pink lamp while the
        link is live. Not live: the key is cut in two bars (paused), grey (stale), broken (offline), hollow and half full
        (limited). A warning lights the plate's base, a critical its whole outline."""
        top, bottom, narrow, wall, head, foot, left, width, shift, rim, base, stub, (lx, ly, lw, lh, lean) = TRAY[size]
        c, icon, middle = tray.colours(self.id, state), tray.blank(size), (head + foot) // 2

        def plate(inset: int):
            def inside(x: float, y: float) -> bool:
                step = (int(y) - top) * (narrow + 1) // (bottom - top)         # even steps down the sides
                return top + inset <= y < bottom - inset and step + inset <= x < size - step - inset
            return inside

        def key(y0: int, y1: int, x0: int, wide: int, over: int, cut: int = 0):
            def inside(x: float, y: float) -> bool:
                edge = x0 + (y1 - 1 - int(y)) * (over + 1) // (y1 - y0)
                return y0 + cut <= y < y1 - cut and edge + cut <= x < edge + wide - cut
            return inside
        grey, whole = state in ("stale", "offline", "limited"), key(head, foot, left, width, shift)
        tray.paint(icon, plate(0), c["stale"] if grey else c["alert"] if state == "critical" else c["border"])
        tray.paint(icon, plate(wall), c["surface"])
        if size >= 32 and not grey:                                                                 # the inner outline
            tray.paint(icon, plate(wall + 1), c["border_dim"])
            tray.paint(icon, plate(wall + 2), c["surface"])
        # the unlit key is key_deep, its two bars when paused key_mid; a grey icon's is stale at 35% over surface: the gauges'
        # unlit tone is too dark for 16 px
        unlit = tray.mix(c["stale"], c["surface"], 0.35) if grey else c["key_mid"] if state == "paused" else c["key_deep"]
        if state == "offline":
            tray.paint(icon, tray.both(whole, lambda x, y: not head + stub <= y < foot - stub), c["stale"])
        elif state == "limited":
            tray.paint(icon, tray.without(whole, key(head, foot, left, width, shift, rim)), c["stale"])
            tray.paint(icon, tray.both(whole, lambda x, y: y >= middle), c["stale"])
        else:
            tray.paint(icon, whole, unlit)
            tray.paint(icon, tray.both(whole, tray.rising(head, foot, samples.tray_percent(state))), c["sev"])
            if state == "paused":
                bar = 2 if size < 24 else size // 10
                tray.paint(icon, key(head, foot, left + bar, width - 2 * bar, shift), c["surface"])
            elif not grey:
                tray.paint(icon, key(ly, ly + lh, lx, lw, lean), c["accent"])
        if state == "warning":
            tray.paint(icon, tray.both(plate(0), lambda x, y: y >= bottom - base), c["warn"])
        return icon


# Draft words for the fit test only: the app's catalogs will hold the real ones
LANGUAGES: dict[str, dict[str, Any]] = {
    "fr": {"title": "USAGE DU FORFAIT", "live": "CONNECTÉ", "critical": "CRITIQUE", "reset": "RAZ {clock}", "labels": ("SESSION", "HEBDOMADAIRE", "FABLE HEBDOMADAIRE"),
           "share": "PART 50 %", "clock": "MER. 23:59"},
    "es": {"title": "USO DEL PLAN", "live": "ENLAZADO", "warning": "ELEVADO", "reset": "HASTA {clock}", "labels": ("SESIÓN", "SEMANAL", "FABLE SEMANAL"), "share": "PARTE 50 %",
           "guard": "VIGÍA", "guard_armed": "VIGÍA ACTIVO", "cap_names": ("SESIÓN", "SEMANAL"), "clock": "SÁB 16:12",
           "pace": {"ahead": "{points} PUNTOS SOBRE EL RITMO", "on_pace": "{points} PUNTOS, AL RITMO", "behind": "{points} PUNTOS BAJO EL RITMO", "none": "RITMO --"}},
    "tr": {"title": "PLAN KULLANIMI", "stale": "ESKİ", "reset": "BİTİŞ {clock}", "labels": ("OTURUM", "HAFTALIK", "FABLE HAFTALIK"), "share": "%50 PAY",
           "expired": "OTURUM SÜRESİ DOLDU · CLAUDE CODE'U KULLANIN", "clock": "CMT 16:12"},
}


class Spoken(Variant):
    """The variant in another language, for the fit test."""

    def __init__(self, language: str) -> None:
        self.draft = draft = LANGUAGES[language]
        base = Variant.WORDS
        self.WORDS = {**base, **{key: value for key, value in draft.items() if key in base}}
        for group in ("status", "severity", "message"):
            self.WORDS[group] = {**base[group], **{key: value for key, value in draft.items() if key in base[group]}}

    def said(self, model: WidgetModel) -> WidgetModel:
        return replace(model, rows=[replace(row, label=label, resets_text=self.draft["clock"], share_text=row.share_text and self.draft["share"])
                                    for row, label in zip(model.rows, self.draft["labels"])])

    def guard_block(self, model: WidgetModel) -> str:
        session, weekly = self.draft.get("cap_names", ("SESSION", "WEEKLY"))
        return super().guard_block(model).replace("SESSION", session).replace("WEEKLY", weekly)

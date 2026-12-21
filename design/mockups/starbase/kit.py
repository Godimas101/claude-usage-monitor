"""The markup all four variants share: one class, one method per part, so a variant overrides only what differs.

A variant is a subclass in variants/<variant>.py. It gives the words (WORDS), how many cells each gauge has, and its tray
icon; its look is in <variant>.css. The classes of the approved figures (w-*, s-*, d-*, c-*, m-*) are as they were
approved. What the approved figures do not show adds classes and elements, and never changes those:

  widget     .w-msg.is-long (over 35 characters); .w.st-<status>.is-stale .is-armed .is-holding .is-clear .is-nofx; .w-guard; .w-row.is-over .is-empty .is-scoped .is-full (100%);
  strip      .s.s-<lamp> .is-holding; .s-item.sev-<severity> .is-over .is-empty; .s-hold
  hover      .w.is-hover; .h-item (a row and its .h-info: .h-reset, .h-pace); .h-guard.is-armed / .is-holding;
             .w-cap (the guard's cap on a gauge, hidden unless a variant draws it)
  dashboard  .dash.is-old (the readings are not live) .is-page; .d-msg; .c-sev (a limit card's severity word)
  pages      the app's own nm-* and mon-* classes, inside the approved cards (.c stands for .nm-card)
"""
from __future__ import annotations

import math
from datetime import date, datetime
from html import escape
from typing import Any, Sequence

import charts
import samples
from usage_monitor.render.model import Row, WidgetModel, pace_delta

NAV = ("OVERVIEW", "LIMITS", "COST & VALUE", "EFFICIENCY", "HISTORY", "SETTINGS", "ABOUT")


def cls(*names: str | None | bool) -> str:
    return " ".join(str(name) for name in names if name)


def whole(percent: float | None) -> str | None:
    """A percent as the widget and the strip round it: half up, never below 0."""
    return None if percent is None else str(max(0, int(percent + 0.5)))


def exact(percent: float | None) -> str | None:
    """A percent as the hover card writes it: to a tenth, ".0" dropped."""
    return None if percent is None else f"{max(0.0, percent):.1f}".removesuffix(".0")


class Variant:
    id = ""                         # federation ...
    short = ""                      # the figures' id prefix: fed ...
    name = ""
    # cells per gauge; 0 is one solid fill
    widget_cells = strip_cells = card_cells = meter_cells = month_cells = 0
    guard_in_title: tuple[str, ...] = ()        # the guard's states that take the title's place ("armed", "holding"); else a .w-guard mark
    hover_keeps_reset = False       # the hover card's rows keep their reset time, else it moves to the .h-info line
    page_width = 940                # the width charts have inside a full-width card on the History page
    WORDS: dict[str, Any] = {}

    # ── Small parts ──────────────────────────────────────────────────────────

    def digits(self, text: str) -> str:
        """A number as markup. Federation puts each digit in a cell of its own."""
        return escape(text, quote=False)

    def cells(self, count: int, percent: float) -> str:
        """A gauge's inside: whole cells, or one fill. Any usage lights one cell, and the last one lights at 100% only, so a
        gauge never looks full beside 98%."""
        if not count:
            return f'<i class="fill" style="width:{percent:g}%"></i>'
        lit = 0 if percent <= 0 else count if percent >= 100 else max(1, min(count - 1, round(percent / 100 * count)))
        return "".join('<i class="on"></i>' if k < lit else "<i></i>" for k in range(count))

    def gauge(self, row: Row, hover: bool = False) -> float:
        """The percent a row's gauge shows: 100 when the number beside it reads 100%, else the row's own."""
        return 100.0 if (exact if hover else whole)(row.percent) == "100" else row.percent or 0

    def message(self, model: WidgetModel) -> str | None:
        """What a widget that is not live tells the user, None when its status word says it all."""
        messages = self.WORDS["message"]
        return messages.get(model.stale_reason or samples.status_key(model))

    def status(self, model: WidgetModel) -> str:
        return self.WORDS["status"][samples.status_key(model)]

    def guard_word(self, model: WidgetModel) -> str | None:
        """GUARD while it is armed, HOLD and the time left while it holds, None while it is off. It stands in the head: the
        guard marks no row but the ones it holds on."""
        if model.guard is None:
            return None
        if not model.guard.holding:
            return self.WORDS["guard"]
        return self.WORDS["hold"].format(countdown=model.guard.resume_in)

    def over_cap(self, model: WidgetModel, row: Row) -> bool:
        """Old numbers raise no row: while the link is down the guard marks the head alone."""
        return not model.stale and model.guard is not None and model.guard.holding and row.key in model.guard.over_keys

    def chip(self, model: WidgetModel, row: Row) -> str:
        """The row's one word: its cap when the guard holds on it, else its severity's, else none."""
        if self.over_cap(model, row):
            return self.WORDS["cap"].format(percent=f"{model.guard.caps[row.key]}%")
        return self.WORDS["severity"].get(row.severity, "")

    def reset(self, row: Row, always: bool = False) -> str:
        """RST and the local time; a scoped limit shows its share instead, as the app does, except where ``always``."""
        if row.share_text and not always:
            return row.share_text
        return self.WORDS["reset"].format(clock=row.resets_text.upper()) if row.resets_text else ""

    def pace(self, row: Row) -> str:
        delta = pace_delta(row.percent, row.time_fraction)
        if delta is None or row.pace is None:
            return self.WORDS["pace"]["none"]
        points = round(delta)
        sign = "+" if points > 0 else "−" if points < 0 else ""
        return self.WORDS["pace"][row.pace].format(points=f"{sign}{abs(points)}")

    # ── Floating widget and hover card ───────────────────────────────────────

    def widget_head(self, model: WidgetModel) -> str:
        guard = self.guard_word(model)
        title, mark = self.WORDS["title"], ""
        if guard and model.guard.state in self.guard_in_title:
            title = guard
        elif guard:
            mark = f'<span class="w-guard">{escape(guard)}</span>'
        return (f'<div class="w-head"><span class="w-title">{escape(title)}</span><span class="w-status">{escape(self.status(model))}</span>'
                f'<span class="w-age">{escape(model.age_text or "")}</span>{mark}</div>')

    def widget_row(self, model: WidgetModel, row: Row, *, hover: bool = False, pace_at: float | None = None) -> str:
        """One limit. ``pace_at`` is the elapsed percent, the model's own unless the caller pins it."""
        number = exact(row.percent) if hover else whole(row.percent)
        empty, over = number is None, self.over_cap(model, row)
        severity = "critical" if over else row.severity
        elapsed = pace_at if pace_at is not None else (row.time_fraction or 0) * 100
        value = f"<b>{self.digits(number)}</b>%" if number is not None else "<b>--</b>"
        reset = "" if hover and not self.hover_keeps_reset else self.reset(row)
        cap = model.guard.caps.get(row.key) if model.guard and hover and not model.stale else None
        post = f'<em class="w-cap" style="--cap:{cap}%"></em>' if cap else ""
        names = cls("w-row", f"sev-{severity}", over and "is-over", empty and "is-empty", (row.percent or 0) >= 99.5 and "is-full", row.key.startswith("scoped:") and "is-scoped")
        return (f'<div class="{names}"><span class="w-label">{escape(row.label)}</span>'
                f'<span class="w-chip">{escape(self.chip(model, row))}</span><span class="w-reset">{escape(reset)}</span>'
                f'<span class="w-pct">{value}</span>'
                f'<span class="w-bar" style="--pace:{elapsed:.4g}%">{self.cells(self.widget_cells, self.gauge(row, hover))}<em class="w-pace"></em>{post}</span></div>')

    def hover_row(self, model: WidgetModel, row: Row) -> str:
        reset = self.reset(row, always=True) or self.WORDS["reset"].format(clock="--")
        return (f'<div class="h-item">{self.widget_row(model, row, hover=True)}<div class="h-info">'
                f'<span class="h-reset">{escape(reset)}</span><span class="h-pace is-{row.pace or "none"}">{escape(self.pace(row))}</span></div></div>')

    def guard_block(self, model: WidgetModel) -> str:
        """The hover card's line about the guard: its caps while it is armed; the limits over them and the resume time
        while it holds."""
        guard, words = model.guard, self.WORDS
        if guard is None:
            return ""
        if guard.holding:
            lead = words["guard_holding"]
            limits = ", ".join(f"{name.upper()} {whole(reading)}% (CAP {cap}%)" for name, reading, cap in guard.over_limits())
            rest = f"{limits}. " + words["resumes"].format(clock=(guard.resume_clock or "--").upper(), countdown=guard.resume_in)
        else:
            lead, rest = words["guard_armed"], ", ".join(f"{name.upper()} {cap}%" for name, cap in guard.watched())
        return f'<div class="h-guard is-{guard.state}"><b>{escape(lead)}</b> <span>{escape(rest)}</span></div>'

    def widget(self, model: WidgetModel, *, hover: bool = False, options: Sequence[str] = (), pace_at: Sequence[float] = ()) -> str:
        """The floating widget, or the hover card. ``options`` are "clear" (no plate) and "nofx" (no text effects)."""
        guard = model.guard.state if model.guard else ""
        worst = max((row.severity for row in model.rows), key=("normal", "warning", "critical").index)
        message = self.message(model)
        names = cls("w", f"w-{'stale' if model.stale else worst}", f"st-{samples.status_key(model)}", model.stale and "is-stale",
                    hover and "is-hover", guard == "armed" and "is-armed", guard == "holding" and "is-holding",
                    *(f"is-{option}" for option in options))
        rows = "".join(self.hover_row(model, row) if hover else
                       self.widget_row(model, row, pace_at=pace_at[i] if pace_at else None) for i, row in enumerate(model.rows))
        return (f'<div class="{names}"><i class="fx fx1"></i><i class="fx fx2"></i><i class="fx fx3"></i><i class="fx fx4"></i>'
                + self.widget_head(model) + (f'<div class="{cls("w-msg", len(message) > 35 and "is-long")}">{escape(message)}</div>' if message else "")
                + f'<div class="w-rows">{rows}</div>' + (self.guard_block(model) if hover else "")
                + f'<div class="w-foot" data-age="{escape(model.age_text or "")}"><span>{escape(self.WORDS["foot"])}</span></div></div>')

    # ── Taskbar strip ────────────────────────────────────────────────────────

    def strip_item(self, model: WidgetModel, row: Row, key: str) -> str:
        number, over = whole(row.percent), self.over_cap(model, row)
        names = cls("s-item", f"sev-{'critical' if over else row.severity}", over and "is-over", number is None and "is-empty")
        return (f'<span class="{names}"><span class="s-k">{key}</span><span class="s-v">{self.digits(f"{number}%") if number else "--"}</span>'
                f'<span class="s-bar">{self.cells(self.strip_cells, self.gauge(row))}</span></span>')

    def strip(self, model: WidgetModel, *, options: Sequence[str] = ()) -> str:
        holding = model.guard is not None and model.guard.holding
        names = cls("s", f"s-{model.lamp}", holding and "is-holding", *(f"is-{option}" for option in options))
        hold = f'<span class="s-hold">{escape(self.WORDS["hold_mark"])}</span>' if holding else ""
        return (f'<div class="{names}"><i class="fx fx1"></i><i class="fx fx2"></i>{self.strip_item(model, model.rows[0], "5H")}'
                f'{self.strip_item(model, model.rows[1], "7D")}<span class="s-lamp"></span>{hold}</div>')

    def taskbar(self, model: WidgetModel, tone: str, height: int, *, fig: str = "", wide: bool = False, options: Sequence[str] = ()) -> str:
        """The strip on a Windows taskbar. ``wide`` is the approved figure's, with its clock."""
        clock = '<span class="clock">4:12 PM<br>2026-10-21</span>' if wide else ""
        return (f'<div class="{cls("tb", tone, f"h{height}", not wide and "is-short")}"{f" id={fig}" if fig else ""}>'
                f'{self.strip(model, options=options)}{clock}</div>')

    # ── Dashboard: the approved Overview ─────────────────────────────────────

    def card(self, kind: str, title: str, meta: str, body: str, *, names: str = "", tag: bool = False, data: str = "") -> str:
        """An approved card: the frame (fx1, fx2), the head and whatever is in it."""
        head = f'<span class="{"tag" if tag else "c-meta"}">{meta}</span>' if meta and not meta.startswith("<") else meta
        return (f'<div class="{cls("c", kind and f"c-{kind}", names)}"{f" data-card={data}" if data else ""}><i class="fx fx1"></i><i class="fx fx2"></i>'
                f'<div class="c-head"><span class="c-title">{title}</span>{head}</div>{body}</div>')

    def meter(self, label: str, percent: float, value: str) -> str:
        return (f'<div class="m"><span class="m-k">{label}</span><span class="m-bar">{self.cells(self.meter_cells, percent)}</span>'
                f'<span class="m-v">{self.digits(value)}</span></div>')

    def limit_card(self, title: str, meta: str, pct: int, beside: str, chips: list[str], pace: int, verdict: str, forecast: str,
                   severity: str) -> str:
        word = self.WORDS["severity"].get(severity)
        mark = f'<span class="c-sev">{escape(word)}</span>' if word else ""
        chip_html = "".join(f'<span class="chip">{chip}</span>' for chip in chips)
        body = (f'<div class="c-big"><b>{self.digits(str(pct))}</b><small>%</small>{f"<em>{beside}</em>" if beside else ""}</div>'
                f'<div class="c-chips">{chip_html}</div><div class="c-bar" style="--pace:{pace}%">{self.cells(self.card_cells, pct)}<em class="c-pace"></em></div>'
                f'<div class="c-line"><span>USAGE {pct}% / TIME {pace}%</span><span class=tag>{verdict}</span></div>'
                f'<div class="c-line"><span>{forecast}</span></div>')
        head = f'<span class="c-meta">{meta}</span>{mark}'
        return self.card("limit", title, head, body, names=f"sev-{severity}")

    def spark(self) -> str:
        low, high = min(samples.SPARK), max(samples.SPARK)
        at = [(i * 300 / (len(samples.SPARK) - 1), 44 - (v - low) / (high - low) * 36) for i, v in enumerate(samples.SPARK)]
        dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2"/>' for x, y in at)
        return (f'<svg class="spark" viewBox="0 0 300 48" preserveAspectRatio="none"><polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in at)}"/>'
                f"{dots}</svg>")

    def cost_card(self) -> str:
        top = max(samples.DAILY)
        last = len(samples.DAILY) - 1
        bars = "".join(f'<i class="{"today" if i == last else ""}" style="height:{d / top * 100:.0f}%"></i>' for i, d in enumerate(samples.DAILY))
        n = self.digits
        left = (f'<div class="cost-l"><div class="c-big money"><b>{n("$526")}</b></div>'
                f'<div class="plan"><span class="mult">{n("5.3×")}</span><span>YOUR PLAN<br><small>MAX 5X · $100 / MONTH</small></span></div>'
                f'<div class="c-bar months">{self.cells(self.month_cells, 88)}</div>'
                '<p class="note">1 CELL = 1 MONTH OF MAX 5X PLAN</p><p class="fine">API-equivalent at list prices, not amounts billed to your plan.</p>'
                f'<div class="duo"><div><span class="k">TODAY</span><b>{n("$32.01")}</b></div><div><span class="k">7 DAYS</span><b>{n("$226")}</b></div></div></div>')
        right = ('<div class="cost-r"><div class="c-head sub"><span class="c-title">DAILY · LAST 30 DAYS</span><span class="c-meta">TOP $61.62</span></div>'
                 f'<div class="bars30">{bars}</div><div class="axis"><span>SEP 22</span><span>OCT 1</span><span>TODAY</span></div></div>')
        return self.card("cost", "API-EQUIVALENT COST, THIS CYCLE", "OCT 1 – NOV 1 · AT LIST PRICES", f'<div class="cost-cols">{left}{right}</div>')

    def overview_cards(self, kind: str) -> str:
        n = self.digits
        cache = (f'<p class="k">CACHE HIT RATE</p><div class="c-big mid"><b>{n("94.8")}</b><small>%</small></div>{self.meter("", 94.8, "")}'
                 f'<p class="k">THINKING SHARE OF OUTPUT</p><div class="c-big mid"><b>{n("20")}</b><small>%</small></div>{self.meter("", 20, "")}'
                 f'<div class="c-line end"><span>CACHING SAVED</span><b>{n("$2.5K")}</b></div>')
        mix = "".join(self.meter(name, share, f"{share}%") for name, share in
                      (("OPUS 5.5", 75), ("SONNET 5.5", 14), ("HAIKU 4.5", 6), ("HAIKU 5.5", 4)))
        week = "".join(self.meter(name, share, f"{share}%") for name, share in (("CLAUDE CODE", 100), ("CHATS", 0), ("COWORK", 0)))
        burn = (f'<div class="burn"><div class="c-big mid"><b>{n("1,212")}</b></div><div class="rate">TOK / MIN<br>$5.96 / HOUR</div></div>{self.spark()}')
        return ("".join(self.limit_card(*card) for card in samples.LIMIT_CARDS[kind]) + self.cost_card()
                + self.card("cache", "CACHE &amp; THINKING", "THIS CYCLE", cache) + self.card("mix", "MODEL MIX", "SHARE OF COST, CYCLE", mix)
                + self.card("week", "WHERE THE WEEK WENT", "SHARE, 7 DAYS", week) + self.card("burn", "BURN RATE", "NORMAL", burn, tag=True))

    def accent_switch(self, marks: dict[str, str] | None = None) -> str:
        """FED, EMP, REP, DOM. ``marks`` adds classes by name (the controls board's hover, focus and pressed)."""
        buttons = "".join(f'<button class="{cls(a.lower() == self.id[:3] and "on", (marks or {}).get(a))}">{a}</button>' for a in ("FED", "EMP", "REP", "DOM"))
        return f'<div class="d-accent"><p class="h">ACCENT</p><div class="sw">{buttons}</div></div>'

    def shell(self, page: str, main: str, *, status: str = "live", age: str = "12 S", names: str = "") -> str:
        """The dashboard's window round a page: the header, the nav with its health table, and the accent switch."""
        words, n = self.WORDS, self.digits
        nav = "".join(f'<a class="{"on" if name == page else ""}"><b>{i:02d}</b><span>{escape(name)}</span></a>' for i, name in enumerate(NAV, 1))
        health = (f'<div class="d-health"><p class="h">DATA HEALTH</p><div><span>LINK</span><b class="{status}">{"LIVE" if status == "live" else words["status"][status]}</b></div>'
                  f'<div><span>UPDATED</span><b>{n(f"{age} AGO")}</b></div><div><span>SOURCES</span><b>{n("4,210 OK")}</b></div>'
                  f'<div><span>UNPRICED</span><b>{n("0")}</b></div></div>')
        return (f'<div class="{cls("dash", f"dst-{status}", status != "live" and "is-old", names)}">' + "".join(f'<i class="fx dfx{k}"></i>' for k in range(1, 7))
                + f'<header class="d-bar"><span class="d-brand">{words["brand"]}</span><span class="d-name">CLAUDE USAGE MONITOR</span>'
                f'<span class="d-link"><i class="lamp"></i>{words["status"][status]}</span><span class="d-age">{n(f"DATA AGE {age}")}</span>'
                f'<button class="d-btn">REFRESH</button></header><nav class="d-nav">{nav}{health}{self.accent_switch()}</nav>'
                f'<main class="d-main">{main}</main></div>')

    def overview(self, kind: str = "normal") -> str:
        """The Overview: "normal" as approved, "severity" with a warning and a critical card, "stale" with the sign-in lost."""
        stale = kind == "stale"
        words = self.WORDS
        banner = f'<div class="d-msg">{escape(words["message"]["expired"])}</div>' if stale else ""
        return self.shell("OVERVIEW", f'<div class="d-head"><h1>OVERVIEW</h1><p>{words["sub"]}</p></div>{banner}<div class="d-grid">{self.overview_cards(kind)}</div>',
                          status="stale" if stale else "live", age="41 M" if stale else "12 S")

    # ── Dashboard: a dense page and the controls ─────────────────────────────

    def seg(self, *names: str) -> str:
        """The app's segmented control, its first button chosen."""
        return '<span class="nm-seg">' + "".join(f'<button class="{"on" if i == 0 else ""}">{name}</button>' for i, name in enumerate(names)) + "</span>"

    def stat(self, label: str, value: str, sub: str = "", names: str = "") -> str:
        """The app's stat tile."""
        return (f'<div class="{cls("nm-stat", "is-wide" in names and "is-wide")}"><div class="nm-stat-k">{label}</div>'
                f'<div class="{cls("nm-stat-v", "is-big" in names and "is-big", "is-text" in names and "is-text")}">{self.digits(value)}</div>'
                + (f'<div class="nm-stat-s">{sub}</div>' if sub else "") + "</div>")

    def daily_table(self, rows: Sequence[Sequence[Any]], peak: float) -> str:
        """The last days, newest first, today highlighted."""
        n = self.digits
        head = "".join(f'<th{" class=r" if i else ""}>{name}</th>' for i, name in enumerate(("DAY", "REQUESTS", "TOKENS", "OF TOP DAY", "API-EQUIV.")))
        body = "".join(f'<tr{" class=is-today" if i == 0 else ""}><td class="lead">{day_name(ymd)}</td><td class="r">{n(f"{requests:,}")}</td>'
                       f'<td class="r">{n(f"{tokens / 1e6:.1f}M")}</td><td class="r">{n(f"{cost / peak * 100:.0f}%")}</td><td class="r v">{n(f"${cost:.2f}")}</td></tr>'
                       for i, (ymd, requests, tokens, cost) in enumerate(rows))
        return f'<div class="nm-table-wrap"><table class="nm-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def history(self) -> str:
        """The dense page: the year's heat map, the daily chart with its average line, a daily table, the hours of the week
        and the records. The numbers are the app's dev data (history.json)."""
        doc, width = samples.history(), self.page_width
        days, streaks, busiest = doc["days"], doc["streaks"], doc["busiest_day"]
        last30 = [day[3] for day in days[-30:]]
        average = sum(last30) / len(last30)
        marks = [(29, "TODAY"), *((i, day_name(day[0])[4:]) for i, day in enumerate(days[-30:]) if i and day[0].endswith("-01")),
                 (0, day_name(days[-30][0])[4:])]
        half = math.floor((width - 40) / 2)
        used = doc["active_days"] / round((samples.NOW - datetime.fromisoformat(doc["first_use"])).total_seconds() / 86400) * 100
        year = charts.calendar([(day[0], day[3]) for day in days], width)
        bars = charts.columns(last30, half, 190, f"AVG ${average:.0f}", marks)
        records = ('<div class="nm-stats">' + self.stat("CURRENT STREAK", f'{streaks["current_days"]} DAYS', names="is-big")
                   + self.stat("LONGEST STREAK", f'{streaks["longest_days"]} DAYS', f'{day_name(streaks["longest_start"])[4:]} TO {day_name(streaks["longest_end"])[4:]}', "is-big")
                   + self.stat("BUSIEST DAY", day_name(busiest["date"]), f'${busiest["cost_usd"]:.2f} · {busiest["tokens"] / 1e6:.1f}M TOKENS', "is-wide is-text")
                   + self.stat("DAYS USED", str(doc["active_days"]), f"{used:.0f}% OF DAYS SINCE FIRST USE", "is-wide") + "</div>")
        cards = [
            self.card("", "EVERY DAY", self.seg("COST", "TOKENS"), f'<div class="nm-calendar">{year}</div><p class="nm-note">A stronger colour is more API-equivalent cost. Today is outlined.</p>',
                      names="span-12", data="calendar"),
            self.card("", "DAILY · LAST 30 DAYS", f"TOP ${max(last30):.2f}", f'<div class="nm-daily">{bars}</div>', names="span-6", data="daily"),
            self.card("", "LAST 7 DAYS", "REQUESTS, TOKENS AND COST", self.daily_table(days[-1:-8:-1], max(last30)), names="span-6", data="days"),
            self.card("", "WHEN YOU WORK", self.seg("COST", "REQUESTS"), f'<div class="nm-matrix">{charts.matrix(doc["hour_weekday_cost"], width * 0.66)}</div>'
                      '<p class="nm-note">Local time, Monday first, over the last 371 days.</p>', names="span-8", data="matrix"),
            self.card("", "STREAKS AND RECORDS", "ALL TIME", records, names="span-4", data="streaks"),
        ]
        return self.shell("HISTORY", '<div class="d-head"><h1>HISTORY</h1><p>A year of use, hour by hour, and the all-time odometer.</p></div>'
                          f'<div class="nm-pgrid">{"".join(cards)}</div>', names="is-page")

    def controls(self, board: str) -> str:
        """The controls board: ``board`` is controls.html, its {{...}} places filled with this variant's parts."""
        severity, days = self.WORDS["severity"], samples.history()["days"]
        fills = {"accent": self.accent_switch(), "accent_states": self.accent_switch({"EMP": "is-hover", "REP": "is-focus", "DOM": "is-down"}),
                 "warning": escape(severity["warning"]), "critical": escape(severity["critical"]), "guard": escape(self.WORDS["guard"]),
                 "hold": escape(self.WORDS["hold"].format(countdown="2H 14M")), "progress": '<i class="on"></i>' * 12 + '<i class="part" style="--f:86%"></i>' + "<i></i>" * 19,
                 "table": self.daily_table(days[-1:-5:-1], max(day[3] for day in days[-30:]))}
        for name, html in fills.items():
            board = board.replace("{{" + name + "}}", html)
        # a card is written as <x-card names="..." title="..." meta="...">body</x-card>
        out, rest = [], board
        while "<x-card" in rest:
            before, _, rest = rest.partition("<x-card")
            head, _, rest = rest.partition(">")
            body, _, rest = rest.partition("</x-card>")
            given = dict(part.split('="', 1) for part in head.strip().rstrip('"').split('" '))
            out += [before, self.card("", given["title"], given.get("meta", ""), body, names=given.get("names", ""), data=given.get("data", ""))]
        return f'<div class="board"><div class="nm-pgrid">{"".join(out)}{rest}</div></div>'

    # ── Tray icon ────────────────────────────────────────────────────────────

    def tray(self, state: str, size: int):
        """The tray icon as a Pillow RGBA image of size x size: ``state`` is one of samples.TRAY_STATES."""
        raise NotImplementedError


def day_name(ymd: str) -> str:
    """"WED, OCT 21" of 2026-10-21, as the app names a day."""
    day = date.fromisoformat(ymd)
    return f"{charts.WEEKDAYS[day.weekday()]}, {charts.MONTHS[day.month - 1]} {day.day}"

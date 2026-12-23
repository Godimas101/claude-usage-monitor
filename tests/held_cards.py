"""The states #128's checks draw limit cards from: a limit card the usage guard holds on names the cap it reached, as that
limit's row on the widget does, and every other card is as it was.

Each case is a MonitorState as the app publishes it (render/dump.py's _state), its guard block the real agent/guard.py's verdict
on that reading where the guard could have said it, else made by hand (a block the guard never writes, which the page must read
as the widgets read it: render/model.py's _guard_mark). tests/test_webui.py writes them, serialised as /api/state sends them
(ui/server.py's to_jsonable), for tests/held_cards_checks.js, which draws every case's limit cards with the real app.js, and
asks the skins (Starbase's common.read, Overseer's words.read, Nostromo's _cap_text, Night City's _chip_word, Gates' catalog
word) what the widget's row says of the same state. Every input is made up; nothing here opens a window or leaves the process.

A case is (name, state, page): page holds what only the page can be told (``link``: False for its lost link; ``status``: a
status the monitor never sends, written into the JSON), and a case with either has no widget to ask (``oracle`` False).
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone
from typing import Any, NamedTuple

from usage_monitor.agent import guard
from usage_monitor.data.models import ApiStatus, Limit, MonitorState
from usage_monitor.render import dump

NOW = datetime(2026, 10, 21, 16, 12, tzinfo=timezone.utc)     # the page's moment (tests/fixtures/page_words_inputs.json)
POLICY: dict[str, Any] = {"enabled": True, "session_cap": 95, "weekly_cap": 90, "scoped_cap": 80, "stagger_s": 120}


class Case(NamedTuple):
    name: str
    state: MonitorState
    page: dict[str, Any]

    @property
    def oracle(self) -> bool:
        """Whether the widgets can be asked about the case: not when it is told the page alone (a lost link, a made-up status)."""
        return not self.page


def limit(kind: str, label: str, percent: float, *, model: str | None = None, surface: str | None = None,
          severity: str | None = None) -> Limit:
    """A limit as the usage API gives it; a scoped one may use half the week."""
    session = kind == "session"
    return Limit(kind=kind, group="session" if session else "weekly", percent=percent, severity=severity,
                 resets_at=NOW + (timedelta(hours=3, minutes=27) if session else timedelta(days=2, hours=23)),
                 is_active=True, label=label, scope_model=model, scope_surface=surface,
                 window_seconds=18000 if session else 604800, allowance_pct=50.0 if kind == "weekly_scoped" else None)


def limits(session: float = 13.0, weekly: float = 20.0, *scoped: Limit) -> list[Limit]:
    return [limit("session", "SESSION", session), limit("weekly_all", "WEEKLY", weekly), *scoped]


def fable(percent: float = 6.0, label: str = "FABLE WEEKLY") -> Limit:
    return limit("weekly_scoped", label, percent, model="Fable")


def opus(percent: float = 40.0) -> Limit:
    return limit("weekly_scoped", "OPUS WEEKLY", percent, model="Opus")


def surface(percent: float, label: str = "CLAUDE CODE WEEKLY") -> Limit:
    """A limit scoped by surface: no model, so agent/guard.py names it by its label alone."""
    return limit("weekly_scoped", label, percent, surface="claude_code")


def judged(readings: list[Limit], status: ApiStatus = ApiStatus.LIVE, **policy: Any) -> MonitorState:
    """A state whose guard block is the real guard's verdict on its reading, under POLICY with ``policy`` on top."""
    state = dump._state(NOW, status, readings, 12)
    return dataclasses.replace(state, guard=guard.evaluate(guard.limits_doc(state.usage), {**POLICY, **policy}, NOW))


def blocked(readings: list[Limit] | None, block: Any, status: ApiStatus = ApiStatus.LIVE) -> MonitorState:
    """A state whose guard block is ``block``, made by hand."""
    return dataclasses.replace(dump._state(NOW, status, readings, 12), guard=block)


def over(name: str, label: str, percent: float | None, cap: Any = None, **more: Any) -> dict[str, Any]:
    """An entry of the guard's over list as agent/guard.py writes it; cap None leaves the cap out."""
    item: dict[str, Any] = {"name": name, "label": label, "percent": percent, "resets_at": None, **more}
    if cap is not None:
        item["cap"] = cap
    return item


def holding(items: Any, policy: Any = None, state: str = "holding") -> dict[str, Any]:
    return {"state": state, "over": items, "resume_at": None, "policy": POLICY if policy is None else policy}


SESSION_96 = over("session", "session", 96.0, 95)


def cases() -> list[Case]:
    """Every case, in the order the checks print them."""
    plain = {"enabled": True, "stagger_s": 120}                      # a policy that names no cap
    out = [
        # the real guard, holding: critical, normal and warning limits over their caps; the widest word (100 at a cap of 100)
        Case("critical", judged(limits(96, 58, fable(12)), scoped_cap=None), {}),
        Case("normal", judged(limits(13, 20, fable()), session_cap=10), {}),
        Case("warning", judged(limits(78, 20, fable()), session_cap=75), {}),
        Case("full", judged(limits(100, 100, fable(100)), session_cap=100, weekly_cap=100, scoped_cap=100), {}),
        Case("weekly", judged(limits(38, 60, fable()), weekly_cap=50), {}),
        # scoped limits: Fable over, Opus not, a limit scoped by surface (no model) over; then two scoped limits with one
        # label, Fable's over and the surface's not (matched by the pair the guard names them with, never the name alone)
        Case("scoped", judged(limits(13, 20, fable(84), opus(40), surface(81))), {}),
        Case("same-label", judged(limits(13, 20, fable(84, "SCOPED WEEKLY"), surface(40, "SCOPED WEEKLY"))), {}),
        # the cap: the entry's beats the policy's; the policy's for the limit's own kind where the entry has none; none at all
        # (HOLD); a fraction; caps the widgets refuse (true, "95", 0, -5), with and without a policy cap behind them
        Case("entry-cap", blocked(limits(96, 20, fable()), holding([over("session", "session", 96.0, 80)], {**POLICY, "session_cap": 50})), {}),
        Case("policy-caps", blocked(limits(96, 91, fable(84)), holding(
            [over("session", "session", 96.0), over("weekly", "weekly", 91.0), over("FABLE WEEKLY", "Fable weekly", 84.0, model="Fable")],
            {**plain, "session_cap": 90, "weekly_cap": 85, "scoped_cap": 70})), {}),
        Case("no-cap", blocked(limits(96, 20, fable()), holding([over("session", "session", 96.0)], plain)), {}),
        Case("fraction", blocked(limits(96, 20, fable()), holding([over("session", "session", 96.0, 95.5)])), {}),
        Case("bad-caps", blocked(limits(96, 91, fable(84), opus(81)), holding(
            [over("session", "session", 96.0, True), over("weekly", "weekly", 91.0, "95"),
             over("FABLE WEEKLY", "Fable weekly", 84.0, 0, model="Fable"), over("OPUS WEEKLY", "Opus weekly", 81.0, -5, model="Opus")],
            {**plain, "session_cap": True, "weekly_cap": "90", "scoped_cap": 0})), {}),
        Case("bad-caps-policy", blocked(limits(96, 91, fable()), holding(
            [over("session", "session", 96.0, True), over("weekly", "weekly", 91.0, "95")], {**plain, "session_cap": 90, "weekly_cap": 85})), {}),
        # blocks of another shape: an over list that is not a list, items that are not objects, a policy that is not an object
        Case("over-object", blocked(limits(96, 20, fable()), holding({"name": "session", "label": "session", "cap": 95})), {}),
        Case("over-items", blocked(limits(96, 91, fable()), holding([None, 7, "session", [], over("weekly", "weekly", 91.0, 90)])), {}),
        Case("policy-text", blocked(limits(96, 20, fable()), holding([over("session", "session", 96.0)], "session_cap=95")), {}),
        # no hold: armed, off, either still carrying an over list, no guard, a NaN reading the guard lists
        Case("armed", judged(limits(13, 20, fable())), {}),
        Case("off", judged(limits(96, 91, fable(84)), enabled=False), {}),
        Case("armed-over", blocked(limits(96, 20, fable()), holding([SESSION_96], state="armed")), {}),
        Case("off-over", blocked(limits(96, 20, fable()), holding([SESSION_96], state="off")), {}),
        Case("no-guard", dump._state(NOW, ApiStatus.LIVE, limits(96, 20, fable()), 12), {}),
        Case("nan", judged(limits(float("nan"), 20, fable()), session_cap=10), {}),
        # the readings' status: paused is live enough to raise a card, the others are old (made-up: a status the page does
        # not know); no reading at all; the page's own lost link
        Case("paused", judged(limits(13, 20, fable()), ApiStatus.PAUSED, session_cap=10), {}),
        *[Case(status.value, judged(limits(13, 20, fable()), status, session_cap=10), {})
          for status in (ApiStatus.STALE, ApiStatus.OFFLINE, ApiStatus.RATE_LIMITED, ApiStatus.LOADING, ApiStatus.NO_CREDENTIALS)],
        Case("made-up", judged(limits(13, 20, fable()), session_cap=10), {"status": "made_up"}),
        Case("no-usage", blocked(None, holding([SESSION_96])), {}),
        Case("lost", judged(limits(13, 20, fable()), session_cap=10), {"link": False}),
    ]
    return out


# The cases whose readings are live or paused and whose guard holds on a limit with a reading: a card or more is held there.
HELD = ("critical", "normal", "warning", "full", "weekly", "scoped", "same-label", "entry-cap", "policy-caps", "no-cap", "fraction",
        "bad-caps", "bad-caps-policy", "over-items", "policy-text", "paused")

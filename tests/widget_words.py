"""The English words of the view model, the tray tooltip and the tray menu, for tests/test_widget_words.py (#93).

tests/fixtures/widget_words_english.json holds what these said before #93 moved their words into the catalog, and the
test holds the code to it byte for byte. Reset times and resume clocks are local time, so the words are worked out in a
fresh Python with the time zone pinned to UTC (``collect``), as tests/frame_digests.py does for the frames.

What is recorded: every model text (status, stale message, age, each row's label, share and reset time, the guard's
labels and resume texts) for every dump state in every show_scoped mode, and for the edge states below; the tray
tooltip of each, without and with the dev mark; the guard's tooltip at each countdown shape, with and without a resume
time; and every tray menu the toggles, the waiting sessions and an update can give.

Also here: ``tooltip_sweep``, the worst-case tray tooltips a language can show (the guard holding, at a resume clock
and a countdown of every length; holding with no resume time; armed), for the fit tests.

    python tests/widget_words.py --print        the words of the code Python imports, as JSON
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
PINNED_TZ = "UTC0"              # the C runtime reads TZ when Python starts, so it is set for a fresh process
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
COUNTDOWNS = {"59s": timedelta(seconds=59), "9m": timedelta(minutes=9), "2h14m": timedelta(hours=2, minutes=14),
              "2d3h": timedelta(days=2, hours=3), "6d23h": timedelta(days=6, hours=23)}
WAITING = (0, 1, 2, 12, 1000)
UPDATES = (None, "2.1.0", "3.0.0-rc.1")


def _model_words(model: Any) -> dict[str, Any]:
    guard = model.guard
    return {
        "status_text": model.status_text, "stale_message": model.stale_message, "age_text": model.age_text,
        "rows": [[row.key, row.label, row.share_text, row.resets_text] for row in model.rows],
        "guard": None if guard is None else {
            "labels": dict(guard.labels), "over_limits": [list(item) for item in guard.over_limits()],
            "watched": [list(item) for item in guard.watched()], "resume_text": guard.resume_text,
            "resume_in": guard.resume_in, "resume_clock": guard.resume_clock,
        },
    }


def _tooltips(model: Any) -> list[str]:
    from usage_monitor import app

    return [app.tray_tooltip(model), app.tray_tooltip(model, dev=True)]


def _limit(kind: str, percent: float, at: Any, label: str, **extra: Any) -> Any:
    from usage_monitor.data.models import Limit

    group = "session" if kind == "session" else "weekly"
    window = 18000 if kind == "session" else 604800
    return Limit(kind=kind, group=group, percent=percent, severity=None, resets_at=at, is_active=True, label=label,
                 window_seconds=window, **extra)


def _edge_states() -> dict[str, Any]:
    """The states the dump has no sample of: a refused sign-in, scoped limits named every way a reading can name them,
    a kind with no words, and the guard holding over each of those and over a limit gone from the reading."""
    from usage_monitor.agent import guard
    from usage_monitor.data.identity import legacy_label
    from usage_monitor.data.models import ApiStatus
    from usage_monitor.render import dump

    now = dump.SAMPLE_NOW
    week = now + timedelta(days=3)
    base = [_limit("session", 40.0, now + timedelta(hours=3, minutes=27), "SESSION"),
            _limit("weekly_all", 20.0, week, "WEEKLY")]
    scoped = {
        "scoped_model": _limit("weekly_scoped", 60.0, week, legacy_label("weekly_scoped", "Fable", None),
                               scope_model="Fable", allowance_pct=50.0),
        "scoped_model_and_surface": _limit("weekly_scoped", 60.0, week, legacy_label("weekly_scoped", "Fable", "chat"),
                                           scope_model="Fable", scope_surface="chat", allowance_pct=33.4),
        "scoped_empty_label": _limit("weekly_scoped", 60.0, week, "", scope_model="Haiku", allowance_pct=25.0),
        "scoped_surface_only": _limit("weekly_scoped", 60.0, week, legacy_label("weekly_scoped", None, "claude_code"),
                                      scope_surface="claude_code", allowance_pct=25.0),
        "scoped_surface_only_unlabelled": _limit("weekly_scoped", 60.0, week, "", scope_surface="Claude Code"),
        "scoped_neither": _limit("weekly_scoped", 60.0, week, legacy_label("weekly_scoped", None, None)),
        "scoped_neither_unlabelled": _limit("weekly_scoped", 60.0, week, ""),
        "unknown_kind": _limit("design_weekly", 60.0, week, legacy_label("design_weekly", None, None)),
    }
    states: dict[str, Any] = {"refused": replace(dump.sample_state("stale3"), signin_refused=403),
                              "refused_401": replace(dump.sample_state("stale3"), signin_refused=401)}
    for status in ApiStatus:                    # no reading: the tooltip names every status, live and paused too
        states[f"no_reading/{status.name.lower()}"] = dump._state(now, status, None, 0)
    policy = {**dump.GUARD_SAMPLE_POLICY, "scoped_cap": 50}
    for name, limit in scoped.items():
        state = dump._state(now, ApiStatus.LIVE, [*base, limit], 12)
        states[name] = state
        verdict = guard.evaluate(guard.limits_doc(state.usage), policy, now)
        states[f"{name}/guard_holding"] = replace(state, guard=verdict)
    gone = dump._state(now, ApiStatus.LIVE, [*base, scoped["scoped_model"]], 12)
    block = guard.evaluate(guard.limits_doc(gone.usage), policy, now)
    block = {**block, "over": [*block["over"], {"name": "OPUS WEEKLY", "label": "Opus weekly", "percent": 99.0,
                                                "cap": 50, "resets_at": block["resume_at"]},
                               {"name": "", "label": "", "percent": 99.0}]}
    states["guard_over_a_limit_gone"] = replace(gone, guard=block)
    return states


def _guard_states() -> dict[str, Any]:
    """The guard holding the session limit with each countdown shape, on a live and on a rate-limited reading, and with
    no resume time."""
    from usage_monitor.render import dump

    now = dump.SAMPLE_NOW
    states: dict[str, Any] = {}
    for status_name in ("guard_hold_session", "rate_limited3"):
        held = dump.sample_state("guard_hold_session")
        source = dump.sample_state(status_name)
        for shape, delta in COUNTDOWNS.items():
            at = (now + delta).isoformat().replace("+00:00", "Z")
            block = {**held.guard, "resume_at": at}
            states[f"{status_name}/resume_in_{shape}"] = replace(source, guard=block)
        states[f"{status_name}/no_resume_time"] = replace(source, guard={**held.guard, "resume_at": None})
    armed = dump.sample_state("guard_armed")
    states["guard_armed_rate_limited"] = replace(dump.sample_state("rate_limited3"), guard=armed.guard)
    return states


def _menus() -> dict[str, Any]:
    from usage_monitor import app

    actions = ("open_dashboard", "toggle_floating", "toggle_taskbar", "toggle_guard", "resume_waiting", "refresh",
               "report_bug", "update", "quit_app")
    calls = {name: (lambda: None) for name in actions}
    named = {id(call): name for name, call in calls.items()}
    found: dict[str, Any] = {}
    for floating_on in (False, True):
        for taskbar_on in (False, True):
            for guard_on in (False, True):
                for waiting in WAITING:
                    for update in UPDATES:
                        items = app.menu_items(floating_on=floating_on, taskbar_on=taskbar_on, guard_on=guard_on,
                                               waiting=waiting, update_version=update, **calls)
                        key = f"floating={floating_on} taskbar={taskbar_on} guard={guard_on} waiting={waiting} " \
                              f"update={update}"
                        found[key] = [["-"] if item.separator else
                                      [item.label, item.checked, item.enabled, named.get(id(item.action), "?")]
                                      for item in items]
    return found


def words() -> dict[str, Any]:
    """The English words of the code this Python imports. Local times follow the process's time zone: see collect."""
    from usage_monitor.render import dump
    from usage_monitor.render.model import SHOW_SCOPED_MODES, build_model

    found: dict[str, Any] = {}
    for name in dump.DUMP_STATE_NAMES:
        for mode in SHOW_SCOPED_MODES:
            model = dump.sample_model(name, show_scoped=mode)
            found[f"model/{name}/{mode}"] = _model_words(model)
            found[f"tooltip/{name}/{mode}"] = _tooltips(model)
    for group in (_edge_states(), _guard_states()):
        for name, state in group.items():
            model = build_model(state, dump.SAMPLE_NOW, show_scoped="always")
            found[f"model/{name}"] = _model_words(model)
            found[f"tooltip/{name}"] = _tooltips(model)
    for key, menu in _menus().items():
        found[f"menu/{key}"] = menu
    return found


# The tray tooltip's worst cases (#93): two limits at 100 %, each status, the guard holding with a resume time and a
# countdown, a dev instance. The resume time in both of its forms (model.format_resets: the clock alone on the same
# day, the weekday and the clock on another) on every weekday at hours of one and two digits, before and after noon;
# the countdown at every minute under a day and every hour from a day to a week, and under a minute.
SWEEP_MONDAY = datetime(2026, 7, 13)            # a wall-clock Monday: only its weekdays and clocks are written
SWEEP_HOURS = (0, 1, 9, 10, 11, 12, 13, 21, 22, 23)
SWEEP_MINUTES = (0, 59)
SWEEP_COUNTDOWNS = (30, *range(60, 24 * 3600, 60), *range(24 * 3600, 7 * 24 * 3600 + 1, 3600))


def _units(text: str) -> int:
    """UTF-16 code units, as the shell counts the tooltip."""
    return len(text.encode("utf-16-le")) // 2


def sweep_locales(language: str) -> list[Any]:
    """The locales ``language`` (a DEV_LANGUAGES id) can show: one for English and the pseudo-locale; for French,
    Spanish and Turkish every format tag of theirs (cldr.py's regions and their base), on a 12-hour and a 24-hour
    clock."""
    from usage_monitor import cldr, i18n

    if language in (i18n.DEFAULT, i18n.PSEUDO):
        return [i18n.dev_locale(language)]
    tags = sorted({*cldr.REGIONS, *(i18n.BASE_FORMATS[base] for base in cldr.BASES)})
    return [i18n.Locale(setting="system", language=language, system=i18n.DEFAULT, format=tag, clock=clock,
                        offered=(i18n.DEFAULT,))
            for tag in tags if i18n.primary(tag) == language for clock in (12, 24)]


def sweep_clocks(locale: Any) -> list[str]:
    """The resume clocks the sweep tries in ``locale``: of the clocks it writes in both forms (formats.clock, for a
    resume on the same day, and formats.day_clock) for every weekday at SWEEP_HOURS and SWEEP_MINUTES, the first (in
    sorted order) of each length in UTF-16 units."""
    from usage_monitor import formats

    moments = [SWEEP_MONDAY + timedelta(days=day, hours=hour, minutes=minute)
               for day in range(7) for hour in SWEEP_HOURS for minute in SWEEP_MINUTES]
    clocks = {write(moment, locale) for moment in moments for write in (formats.clock, formats.day_clock)}
    by_length: dict[int, str] = {}
    for clock in sorted(clocks):
        by_length.setdefault(_units(clock), clock)
    return list(by_length.values())


def sweep_countdowns(locale: Any) -> list[int]:
    """The countdowns the sweep tries in ``locale``, in seconds: of SWEEP_COUNTDOWNS, the first of each length in
    UTF-16 units of the countdown the tooltip writes (app._tray_countdown: Turkish's one hour, "1 sa", is longer than
    its ten, "10s")."""
    from usage_monitor import app

    by_length: dict[int, int] = {}
    for seconds in SWEEP_COUNTDOWNS:
        by_length.setdefault(_units(app._tray_countdown(seconds, locale)), seconds)
    return list(by_length.values())


def tooltip_models(language: str) -> Iterator[Any]:
    """The view models of ``tooltip_sweep``'s tooltips, in its order, each with the guard it says."""
    from usage_monitor.data.models import ApiStatus
    from usage_monitor.render import dump
    from usage_monitor.render.model import GuardMark, build_model

    now = dump.SAMPLE_NOW
    limits = [_limit("session", 100.0, now, "SESSION"), _limit("weekly_all", 100.0, now, "WEEKLY")]
    for locale in sweep_locales(language):
        clocks, countdowns = sweep_clocks(locale), sweep_countdowns(locale)
        for status in ApiStatus:
            model = build_model(dump._state(now, status, limits, 360), now, locale=locale)
            for clock in clocks:
                for seconds in countdowns:
                    guard = GuardMark(state="holding", over_keys=("session",), resume_clock=clock,
                                      resume_seconds=seconds)
                    yield replace(model, guard=guard)
            # #108's note (closed in #104's a0): the guard's two forms with no resume time, whose own words a draft
            # could make longer than the holding one's
            yield replace(model, guard=GuardMark(state="holding", over_keys=("session",)))
            yield replace(model, guard=GuardMark(state="armed"))


def tooltip_sweep(language: str) -> Iterator[str]:
    """The worst-case tray tooltips ``language`` can show, as a dev instance says them (critic 2 of #93's plan), in each
    status: the guard holding with a resume time (sweep_clocks) and a countdown (sweep_countdowns), the guard holding
    with no resume time, and the guard armed (#108's note, closed in #104's a0). A tooltip's length, and so whether it
    fits, drops or is cut, hangs on the lengths of its words, its clock and its countdown alone, so one clock and one
    countdown of each length are used. They are paired freely, so a pair no real moment gives can be tried: that can
    only make the longest come out longer, not shorter. Pure: the resume times are written from wall clocks, so the
    process's time zone does not matter."""
    from usage_monitor import app

    for model in tooltip_models(language):
        yield app.tray_tooltip(model, dev=True)


def collect(repo: str | Path = REPO) -> dict[str, Any]:
    """The words of the code in ``repo``, worked out in a fresh Python with the time zone pinned. Raises when that
    Python imported usage_monitor from anywhere else."""
    root = Path(repo).resolve()
    done = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--print"], cwd=root,
                          env={**os.environ, "TZ": PINNED_TZ, "PYTHONPATH": str(root)}, capture_output=True,
                          encoding="utf-8", timeout=600, check=False, creationflags=NO_WINDOW)
    if done.returncode:
        raise RuntimeError(f"the widget words could not be worked out:\n{done.stderr[-3000:]}")
    result = json.loads(done.stdout)
    source = Path(result["source"]).resolve()
    if root not in source.parents:
        raise RuntimeError(f"usage_monitor came from {source}, not from {root}")
    return result["words"]


def main(argv: list[str]) -> int:
    if argv == ["--print"]:
        import usage_monitor

        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        print(json.dumps({"source": usage_monitor.__file__, "words": words()}, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

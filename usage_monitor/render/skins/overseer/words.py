"""What an Overseer frame says, in the widget's language: the model worded once, before anything is drawn or measured.

The rows, the link's word, the message and the guard's words are Starbase's View (skins/starbase/common.read), made with
Overseer's own catalog keys, widget.overseer.<group>.<name> (common.Words with skin="overseer"). Says adds what only Overseer
shows: the PEAK screen's reading, the band's keys, the plan's name, the hover card's legend and the strip's slot words. The
drawing (look.py, strip.py, tray.py) never reads the model, the catalog or a clock itself.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from usage_monitor import casing
from usage_monitor.render.model import SEVERITY_CRITICAL, SEVERITY_NORMAL, SEVERITY_WARNING, WidgetModel
from usage_monitor.render.skins.starbase.common import NO_READING, Board, View, Words, read as read_view

SKIN = "overseer"
# The strip's slot (DESIGN_NOTES.md 10.2): a severity's short word on its plate, or the link's word while the readings are old.
# The link's words are the band's (status.*); the short severities are the strip's own.
SLOT_KINDS = ("warning", "critical", "stale", "offline", "rate_limited")
_SLOT_KEYS = ("severity.warning_short", "severity.critical_short", "status.stale", "status.offline", "status.rate_limited")
_RANK = (SEVERITY_NORMAL, SEVERITY_WARNING, SEVERITY_CRITICAL)


@dataclass(frozen=True, slots=True)
class Says:
    """What a frame says. ``view`` holds the rows, the link, the message and the guard (common.View)."""
    view: View
    peak: str                   # "PEAK 93%", "PEAK --"
    peak_percent: float | None  # the highest reading, where the needle points; None for none
    keys: tuple[str, str, str]  # the band's keys: LINK, UPDATED, PLAN
    armed: str                  # the GUARD cell's value while armed: ARMED
    plan: str                   # the plan's name in the language's capitals, or "--"
    legend: str                 # the hover card's: PACE TICK: TIME ELAPSED
    slot: tuple[tuple[str, str], ...]   # the strip's slot words by kind (SLOT_KINDS): WARN, CRIT; STALE, NO LINK, WAIT
    ruler: Board | None = field(default=None, compare=False, repr=False)   # a board to measure words on (sizes)

    @property
    def worst(self) -> str:
        """The worst level of the rows as they are drawn: a row the guard holds on is critical."""
        return max((row.level for row in self.view.rows if row.percent is not None), key=_RANK.index, default=SEVERITY_NORMAL)

    @property
    def plate(self) -> str | None:
        """The one rule for the plate a reading shows and the colour of every lamp (the design's kit.plate_of): the worst
        severity's, warning or critical; None when every limit is normal or the readings are old."""
        worst = self.worst
        return None if self.view.old or worst == SEVERITY_NORMAL else worst

    @property
    def thumb(self) -> bool:
        """Every limit is normal on a live reading: the thumb stands after LIVE."""
        return self.view.status == "live" and not self.view.old and self.worst == SEVERITY_NORMAL

    @property
    def selected(self) -> int | None:
        """The row with the highest reading, whose label is inverted: the first of a tie; None when no row has a reading."""
        read = [(row.percent, -index) for index, row in enumerate(self.view.rows) if row.percent is not None]
        return -max(read)[1] if read else None


def read(model: WidgetModel, variant: str, ruler: Board | None = None) -> Says:
    """The model in Overseer's words."""
    view = read_view(model, variant, ruler, SKIN)
    words = Words(model.locale, variant, SKIN)
    readings = [row.percent for row in view.rows if row.percent is not None]
    peak = max(readings) if readings else None
    if peak is None:
        peak_text = words("peak.none")
    else:
        peak_text = words("peak.reading", percent=words.percent(str(max(0, int(peak + 0.5))), tight=False))
    plan = casing.upper(model.plan, model.locale.language) if model.plan else NO_READING
    return Says(view=view, peak=peak_text, peak_percent=peak, keys=(words("band.link"), words("band.updated"), words("band.plan")),
                armed=words("band.armed"), plan=plan, legend=words("legend"),
                slot=tuple((kind, words(key)) for kind, key in zip(SLOT_KINDS, _SLOT_KEYS)), ruler=ruler)


__all__ = ["SKIN", "SLOT_KINDS", "Says", "read"]

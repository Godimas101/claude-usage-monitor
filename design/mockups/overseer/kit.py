"""The markup of every Overseer figure: one look, five colours. A variant changes the colours (palette.py) and nothing else.

The desktop surfaces stand in the weathered case exactly as the skin will lay them (frame/desktop/frame.py): the screens are plain
textured boxes, the metal is the frame's own picture laid over them, then the lamp, the words and the printed label. The pictures
of the metal are the ones frame.py draws, at 1x and 2x (build.py writes them to figures/). The dashboard is the frame's CSS
(frame/dashboard/frame.css) round the app's own pages.

Classes:
  widget     .w .w-<worst severity or stale> .st-<status> .is-stale .is-armed .is-holding; .w-peak, .w-main (screens);
             .w-row .sev-<severity> .sel .is-over .is-empty; .w-band (LINK, UPDATED, PLAN or GUARD;
             .cell.is-link holds LINK, its word and the thumb); .lamp .lamp-<kind> .is-warn
             .is-alert (a live or paused lamp lit in its reading's plate colour: plate_of, lamp_tone) .is-holding (the same lamp
             at half its opacity while the guard holds)
  hover      .w.is-hover with .h-row (a row and its .h-info), .h-guard, .h-legend
  strip      .s .s-<lamp> .is-stale .is-holding; .s-item .sev-<severity>; .s-slot, one box in every state, with what it holds:
             .is-thumb, .is-warning, .is-critical, or .is-link (STALE, NO LINK or WAIT in its outline); .is-t0 .is-10 (a word that
             gave way); .lamp .is-warn .is-alert, as the widget's
  dashboard  .dash .is-old .is-page; the frame's .os-* hooks; .os-lamp .is-hollow .is-paused .is-warn .is-alert; .c (a card) .c-limit
             .sev-<severity> .is-stale
"""
from __future__ import annotations

import functools
import math
import sys
from datetime import date, datetime
from html import escape
from pathlib import Path
from typing import Iterable, Sequence

from PIL import ImageFont

import charts
import fonts
import palette
import samples
import tray
from marks import svg_path, thumb_polys, trefoil_polys
from usage_monitor.render.model import Row, WidgetModel, pace_delta, severity_for

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "frame" / "desktop"))
import frame as fr  # noqa: E402  (the approved frame, used as it is)

NAV = ("OVERVIEW", "LIMITS", "COST & VALUE", "EFFICIENCY", "HISTORY", "SETTINGS", "ABOUT")

# The words of the figures: the design's. The shipped ones live in the app's catalogs, so no word is drawn by CSS.
WORDS = {
    "title": "PLAN USAGE", "peak": "PEAK", "brand": "USAGE", "app": "CLAUDE USAGE MONITOR", "plan": "MAX 5X",
    "sub": "Usage this window. Pace compares usage with elapsed time.",
    "status": {"live": "LIVE", "stale": "STALE", "offline": "NO LINK", "paused": "PAUSED", "rate_limited": "WAIT",
               "no_credentials": "NO SIGN-IN", "loading": "READING"},
    "message": {"expired": "SIGN-IN EXPIRED · USE CLAUDE CODE", "refused": "SIGN-IN REFUSED · RUN /login IN CLAUDE CODE",
                "no_login": "NO SIGN-IN · OPEN THE DASHBOARD", "offline": "NO LINK · RETRYING"},
    "severity": {"warning": "WARNING", "critical": "CRITICAL"},
    # the strip's slot: a severity's short word, or the link's word while the readings are old (the band's LINK words)
    "short": {"warning": "WARN", "critical": "CRIT", "stale": "STALE", "offline": "NO LINK", "rate_limited": "WAIT"},
    "keys": ("5H", "7D"),
    "reset": "RST {clock}", "cap": "CAP {percent}",
    "band": {"link": "LINK", "updated": "UPDATED", "plan": "PLAN", "guard": "GUARD"},
    "armed": "ARMED", "hold": "HOLD {countdown}",
    "guard_armed": "GUARD ARMED", "guard_holding": "GUARD HOLDING", "resumes": "RESUMES {clock} (IN {countdown}).",
    "pace": {"ahead": "{points} PTS, AHEAD OF PACE", "on_pace": "{points} PTS, ON PACE", "behind": "{points} PTS, UNDER PACE",
             "none": "PACE --"},
    "legend": "PACE TICK: TIME ELAPSED",
}

# Draft words for French, Spanish and Turkish, to size the rooms (DESIGN_NOTES.md 3.11). Overseer's words are not in the app's
# catalogs yet, so each draft is the shipped word of the nearest key in usage_monitor/webui/i18n: the slot's words and the link's are
# widget.night_city.state.*, the strip's keys widget.night_city.window.*, the messages widget.stale.* (" · " for " - ", CLAUDE CODE
# for {product}, /login for {command}). Ticket #76 brings Overseer's own words to the catalogs.
LANGS = ("fr", "es", "tr")
DRAFTS = {
    "fr": {"short": {"warning": "ATTENTION", "critical": "CRITIQUE", "stale": "OBSOLÈTE", "offline": "COUPÉ", "rate_limited": "LIMITÉ"},
           "keys": ("5H", "7J"),
           "message": {"expired": "CONNEXION EXPIRÉE · UTILISEZ CLAUDE CODE", "refused": "CONNEXION REFUSÉE · EXÉCUTEZ /login DANS CLAUDE CODE",
                       "no_login": "AUCUNE CONNEXION TROUVÉE · OUVREZ LE TABLEAU DE BORD"}},
    "es": {"short": {"warning": "AVISO", "critical": "CRÍTICO", "stale": "OBSOLETO", "offline": "SIN RED", "rate_limited": "LIMITADA"},
           "keys": ("5H", "7D"),
           "message": {"expired": "ACCESO EXPIRADO · USA CLAUDE CODE", "refused": "ACCESO RECHAZADO · EJECUTA /login EN CLAUDE CODE",
                       "no_login": "NO SE ENCONTRÓ ACCESO · ABRE EL PANEL"}},
    "tr": {"short": {"warning": "DİKKAT", "critical": "KRİTİK", "stale": "ESKİ", "offline": "AĞ YOK", "rate_limited": "HIZ SINIRI"},
           "keys": ("5S", "7G"),
           "message": {"expired": "GİRİŞ SÜRESİ DOLDU · CLAUDE CODE KULLANIN", "refused": "GİRİŞ REDDEDİLDİ · CLAUDE CODE'DA /login KOMUTUNU ÇALIŞTIRIN",
                       "no_login": "GİRİŞ BULUNAMADI · PANOYU AÇIN"}},
}


def words(lang: str = "en") -> dict:
    """The words of a language: English, with a draft language's words laid over it. The link's word in the band is the slot's."""
    if lang == "en":
        return WORDS
    draft = DRAFTS[lang]
    status = {**WORDS["status"], **{key: draft["short"][key] for key in ("stale", "offline", "rate_limited")}}
    return {**WORDS, "short": {**WORDS["short"], **draft["short"]}, "keys": draft["keys"], "status": status,
            "message": {**WORDS["message"], **draft["message"]}}

# ── Sizes, in logical px. DESIGN_NOTES.md gives the reasons ──────────────────
ROW, HOVER_ROW, BAND, TOP_PAD = 45, 59, 40, 4       # a row, a hover card's row, the band with its margins, above the first row
MSG_LINE, MSG_GAP = 16, 4                            # the message: each line, and the gap under it
GUARD_LINE, LEGEND = 14, 16
MAIN_TEXT = 280 - 2 * 6                              # the room inside a main screen's padding
STRIP_WIDTH = {48: 308, 40: 308, 36: 308, 32: 268, 30: 268}     # the strip's plate in English, by taskbar height (DESIGN_NOTES.md, section 2)
# The slot: one box at the right end of the screen, the same size and in the same place in every state, and what it holds centred
# in it (DESIGN_NOTES.md 10.2). In English it is 48 x 16 at every height: inside the room both readings leave (49.58 and 49.19 px,
# measured in the figures), and even, so the 16 px thumb's middle is the box's on whole pixels. A word gives way in steps, (size,
# tracking, class); then the plate grows, and the box with it, by what the word still lacks, rounded up to an even number of px so
# the box stays even in every language (strip_width).
SLOT_BOX, SLOT_HEIGHT = 48, 16
SLOT_PAD = {"plate": 3, "outline": 5}  # the least room from the box's edge: to a plate's mark and word; to a word in the 1 px outline
SLOT_STEPS = ((11, 0.06, ""), (11, 0.0, "is-t0"), (10, 0.0, "is-10"))
SLOT_KINDS = ("warning", "critical", "stale", "offline", "rate_limited")
SLOT_MARGIN = 0.5                     # Pillow measures these words up to 0.15 px narrower than Chromium draws them
# The thumb beside LIVE (DESIGN_NOTES.md 7): centred in the room the words leave in their cell or screen, from the end of the wider
# word to the cell's right edge (the divider, or the screen's edge), and in the cell's height. It needs its 14 px of ink and
# THUMB_GAP at each side of it, the cell's own padding, the least room a word keeps from a divider; with less, it goes (3.11).
THUMB_INK, THUMB_GAP = 14, 6
BAND_CELL = (MAIN_TEXT - 2 - (12 + 13 + 13)) / 3      # 76: a band cell's content (less the band's lines, the padding, 2 dividers)
BAND_THUMB_ROOM = BAND_CELL + 6                       # 82: from the words' start to the divider, the cell's right padding with it


def cls(*names: object) -> str:
    return " ".join(str(name) for name in names if name)


def whole(percent: float | None) -> str | None:
    """A percent as the widget and the strip round it: half up, never below 0."""
    return None if percent is None else str(max(0, int(percent + 0.5)))


def exact(percent: float | None) -> str | None:
    """A percent as the hover card writes it: to a tenth, ".0" dropped."""
    return None if percent is None else f"{max(0.0, percent):.1f}".removesuffix(".0")


# ── Text widths, as Pillow measures them: the skin's own measure ─────────────

@functools.lru_cache(maxsize=None)
def _font(family: str, weight: int, size: float) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(fonts.path(family, weight)), size)
    if family == "Azeret Mono":
        face.set_variation_by_axes([weight])
    return face


def text_width(text: str, family: str = "Plex Condensed", weight: int = 600, size: float = 11, tracking: float = 0.0) -> float:
    """Logical px of a run of text, its tracking (in em) after every letter, as CSS sets it. Measured at 20 times the size, so the
    hinting of a small size does not round it (audit.js measures so too)."""
    return _font(family, weight, size * 20).getlength(text) / 20 + len(text) * tracking * size


MESSAGE_ROOM = MAIN_TEXT - 2 * (2 + 6)       # 252: the main screen's text, less the brackets and their padding


def message_lines(message: str | None) -> int:
    """The bracketed message takes one line, or two, broken after its dot, when it does not fit: 0, 1 or 2."""
    if not message:
        return 0
    return 1 if text_width(message, tracking=0.05) <= MESSAGE_ROOM else 2


def slot_need(word: str, kind: str, size: float = 11, tracking: float = 0.06) -> float:
    """The width a word needs in the slot's box: on a severity's plate, the mark, 2 px and the word, with 3 px at each side; in the
    outline of old readings, the word with 5 px at each side (the 1 px line and 4 px)."""
    if kind in ("warning", "critical"):
        return 2 * SLOT_PAD["plate"] + (6 if kind == "warning" else 10) + 2 + text_width(word, weight=700, size=size, tracking=tracking)
    return 2 * SLOT_PAD["outline"] + text_width(word, weight=600, size=size, tracking=tracking)


def slot_fit(word: str, kind: str, box: float) -> tuple[str, float]:
    """(the class of the first step at which the word fits the box, what it needs then); the last step when none does. A word at
    most 1e-6 px over the box fits, as in the skin (strip.fit), so float noise in a sum of widths never decides a step."""
    for size, tracking, name in SLOT_STEPS:
        width = slot_need(word, kind, size, tracking)
        if width + SLOT_MARGIN <= box + 1e-6:
            break
    return name, width


def strip_width(bar: int, lang: str = "en") -> int:
    """One width per taskbar height and language: the English plate, grown by what the language's widest slot word still lacks
    after its steps, rounded up to an even number of px, so the box stays even and a thumb's middle is the box's on whole pixels
    (Chris, 2026-12-22: Spanish lacks 8.6 px and grows 10, not 9). No state changes it, so the clock beside the strip never moves.
    The skin's rule to the 1e-6 (strip._growth): a lack at most 1e-6 px over a whole px is that px, so float noise never costs 2 px.
    tests/test_skin_overseer_strip.py holds this rule, and the widths, boxes and steps it gives, to the skin's."""
    short = words(lang)["short"]
    need = max(slot_fit(short[kind], kind, SLOT_BOX)[1] for kind in SLOT_KINDS)
    lacks = max(0, math.ceil(need + SLOT_MARGIN - SLOT_BOX - 1e-6))
    return STRIP_WIDTH[bar] + lacks + lacks % 2


def slot_box(bar: int, lang: str = "en") -> int:
    """The slot's box: 48 px in English, wider in a language by what its plate grew, an even number of px, so the box is even in
    every language; one box for every word of that language."""
    return SLOT_BOX + strip_width(bar, lang) - STRIP_WIDTH[bar]


def widget_height(rows: int, lines: int = 0) -> int:
    """126 + 45 per row; a message adds 20, or 36 on two lines. A severity, the link and the guard change nothing."""
    return 126 + ROW * rows + (MSG_LINE * lines + MSG_GAP if lines else 0)


def hover_height(rows: int, lines: int = 0, guard_lines: int = 0) -> int:
    """100 + 59 per row; a message as on the widget; the guard's block 4 + 14 per line."""
    return 100 + HOVER_ROW * rows + (MSG_LINE * lines + MSG_GAP if lines else 0) + (GUARD_LINE * guard_lines + 4 if guard_lines else 0)


# ── Small parts ──────────────────────────────────────────────────────────────

def _pt(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def _dial() -> tuple[str, str]:
    """The gauge's scale, the same in every gauge: (the arcs, the ticks), in its 64 x 50 box. They are SVG symbols, so their
    colours are CSS variables that the gauge's surface hands down (a stale screen greys them)."""
    cx, cy, r = 32, 28, 23

    def arc(a0: float, a1: float, colour: str) -> str:
        (x0, y0), (x1, y1) = _pt(cx, cy, r, a0), _pt(cx, cy, r, a1)
        return (f'<path style="fill:none;stroke:var({colour});stroke-width:3" '
                f'd="M{x0:.1f},{y0:.1f} A{r},{r} 0 {1 if a1 - a0 > 180 else 0} 1 {x1:.1f},{y1:.1f}"/>')
    arcs = arc(-135, 135, "--border-dim") + arc(_th(70), _th(90), "--warn") + arc(_th(90), _th(100), "--alert")
    ticks = []
    for p in (0, 25, 50, 75, 100):
        (x0, y0), (x1, y1) = _pt(cx, cy, r - 7, _th(p)), _pt(cx, cy, r - 4, _th(p))
        ticks.append(f'<line style="stroke:var(--text-dim);stroke-width:1.5" x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}"/>')
    for p in (70, 90):
        (x0, y0), (x1, y1) = _pt(cx, cy, r - 9, _th(p)), _pt(cx, cy, r - 2, _th(p))
        ticks.append(f'<line style="stroke:var(--text-bright);stroke-width:1.5" x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}"/>')
    return arcs, "".join(ticks)


def _th(p: float) -> float:
    """A percent's angle on the gauge: 0 at -135 degrees (the lower left), 100 at +135."""
    return -135 + 270 * max(0.0, min(100.0, p)) / 100


def gauge(value: float | None, ghost: bool = False) -> str:
    """The needle gauge: a 270 degree scale, 0 at the lower left, 100 at the lower right; warning arc 70 to 90, critical arc 90
    to 100; ticks at 0, 25, 50, 75 and 100, longer zone ticks at 70 and 90. ``ghost`` lays a faint trefoil on the face: only when
    critical, since the trefoil means critical and nothing else. No reading: no needle. The style guide's gauge_svg, with its scale
    drawn once (SYMBOLS)."""
    ghost_svg = '<use class="g-ghost" href="#ov-trefoil" x="22.6" y="18.6" width="18.8" height="18.8"/>' if ghost else ""
    needle = ""
    if value is not None:
        nx, ny = _pt(32, 28, 19, _th(value))
        needle = f'<line class="g-needle" x1="32" y1="28" x2="{nx:.1f}" y2="{ny:.1f}"/>'
    return (f'<svg class="gauge" viewBox="0 0 64 50" aria-hidden="true"><use href="#ov-arcs"/>{ghost_svg}<use href="#ov-ticks"/>'
            f'{needle}<circle class="g-hub" cx="32" cy="28" r="3"/></svg>')


# The two marks (marks.py) and the gauge's scale, once per page; every one is a <use> of them, coloured by its own fill
SYMBOLS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
           f'<symbol id="ov-trefoil" viewBox="0 0 24 24"><path d="{svg_path(trefoil_polys(12, 12, 11.5))}"/></symbol>'
           f'<symbol id="ov-thumb" viewBox="0 0 24 24"><path d="{svg_path(thumb_polys(0, 0, 24))}"/></symbol>'
           f'<symbol id="ov-arcs" viewBox="0 0 64 50">{_dial()[0]}</symbol><symbol id="ov-ticks" viewBox="0 0 64 50">{_dial()[1]}</symbol></svg>')


def knob(index: int) -> str:
    """The colour switch's knob: five ticks on an arc from -120 to +120 degrees; the chosen one lit, the pointer turned to it."""
    ticks = []
    for k in range(5):
        (x0, y0), (x1, y1) = _pt(20, 20, 15, -120 + 60 * k), _pt(20, 20, 18.5, -120 + 60 * k)
        ticks.append(f'<line class="{cls("d-tick", k == index and "d-on")}" x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}"/>')
    return (f'<svg class="knob" width="44" height="44" viewBox="0 0 40 40" aria-hidden="true">{"".join(ticks)}'
            f'<line class="d-point" style="--turn:{index}" x1="20" y1="20" x2="12.2" y2="24.5"/></svg>')





def trefoil(size: int, name: str = "trefoil") -> str:
    return f'<svg class="{name}" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true"><use href="#ov-trefoil"/></svg>'


def thumb(size: int = 16) -> str:
    return f'<svg class="thumb" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true"><use href="#ov-thumb"/></svg>'


def box(b: fr.Box, bleed: int = 0) -> str:
    """A frame's box as CSS, in logical px (a Frame at scale 1 is in logical px)."""
    return f"left:{b.x0 - bleed}px;top:{b.y0 - bleed}px;width:{b.x1 - b.x0 + 2 * bleed}px;height:{b.y1 - b.y0 + 2 * bleed}px"


def metal(kind: str, size: tuple[int, int]) -> str:
    """The frame's picture of a surface, at 1x and 2x (build.py writes them with frame.py)."""
    name = f"figures/{kind}-{size[0]}x{size[1]}"
    return (f'<img class="metal" src="{name}@1x.webp" srcset="{name}@2x.webp 2x" '
            f'width="{size[0]}" height="{size[1]}" alt="" data-metal="{kind}-{size[0]}x{size[1]}">')


def screen(b: fr.Box, h: int, pitch: int, inner: str, name: str) -> str:
    """A screen: its texture under the metal (1 px under the metal on each side, for a hole cut at a half px), and what it shows
    over the metal, clipped to the hole."""
    return (f'<i class="scr t3" style="{box(b, 1)};--h:{h};--p:{pitch}"></i>'
            f'<div class="scr-in {name}" style="{box(b)}">{inner}</div>')


LAMP_TONE = {"warning": "warn", "critical": "alert"}     # a lit lamp's colour with each plate (plate_of); ok with none


def plate_of(severities: Iterable[str], old: bool) -> str | None:
    """The one rule for the plate a reading shows and the colour every lamp lights in (Chris, 2026-12-18): the worst severity's
    plate, warning or critical, or None when every limit is normal or the readings are old (not live: the strip's slot shows the
    link's word instead). The strip's slot draws that plate, and every lamp lights in its colour, the strip's, the widget's, the
    hover card's and the dashboard's (lamp_tone), so no lamp can disagree with another lamp or with the plates."""
    sev = max(severities, key=("normal", "warning", "critical").index, default="normal")
    return None if old or sev == "normal" else sev


def lamp_tone(kind: str, plate: str | None) -> str | None:
    """The class that lights a live or paused lamp in its reading's plate colour, is-warn or is-alert; None with no plate (the
    lamp stays ok) or for a lamp that is not live (it keeps its stale shape and colour)."""
    return f"is-{LAMP_TONE[plate]}" if plate and kind in ("live", "paused") else None


def lamp(b: fr.Box, kind: str, holding: bool = False, plate: str | None = None) -> str:
    """The link lamp in the frame's hole: lit 1 px inside it. live a disc in ok; paused a disc with a gap down its middle;
    stale, no sign-in and loading a hollow ring; offline the ring with a bar across its lower half; limited the lower half lit.
    ``plate``: the plate its reading shows (reading_plate), and a live or paused lamp lights in that plate's colour, warn or
    alert, instead of ok (lamp_tone; Chris, 2026-12-18). The strip, the widget and the hover card all pass it.
    ``holding``: the guard holds, and a live or paused lamp keeps its colour at half its opacity (Chris, 2026-12-18; no bar
    on the metal). A lamp that is not live keeps its stale look, hold or not."""
    return f'<span class="{cls("lamp", f"lamp-{kind}", lamp_tone(kind, plate), holding and kind in ("live", "paused") and "is-holding")}" style="{box(b)}"></span>'


# ── Floating widget and hover card ───────────────────────────────────────────

def status_word(model: WidgetModel, lang: str = "en") -> str:
    return words(lang)["status"][samples.status_key(model)]


def message(model: WidgetModel, lang: str = "en") -> str | None:
    return words(lang)["message"].get(model.stale_reason or samples.status_key(model))


def message_html(text: str, lines: int) -> str:
    """The message, on two lines broken after its dot when it takes two (every draft's halves fit: DESIGN_NOTES.md 3.11)."""
    first, dot, rest = text.partition(" · ")
    return f"{escape(first)} · <br>{escape(rest)}" if lines == 2 and dot else escape(text)


def over_cap(model: WidgetModel, row: Row) -> bool:
    """Old numbers raise no row: while the link is down the guard marks the band alone."""
    return not model.stale and model.guard is not None and model.guard.holding and row.key in model.guard.over_keys


def severity(model: WidgetModel, row: Row) -> str:
    return "critical" if over_cap(model, row) else row.severity


def worst(model: WidgetModel) -> str:
    return max((severity(model, row) for row in model.rows), key=("normal", "warning", "critical").index, default="normal")


def chip(model: WidgetModel, row: Row) -> str:
    """The row's one word: its cap when the guard holds on it, else its severity's, else none."""
    if over_cap(model, row):
        return WORDS["cap"].format(percent=f"{model.guard.caps[row.key]}%")
    return WORDS["severity"].get(row.severity, "")


def reset(row: Row, always: bool = False) -> str:
    """RST and the local time; a scoped limit shows its share instead, except where ``always``. No reading: RST --."""
    if row.share_text and not always:
        return row.share_text
    return WORDS["reset"].format(clock=(row.resets_text or "--").upper())


def pace(row: Row) -> str:
    delta = pace_delta(row.percent, row.time_fraction)
    if delta is None or row.pace is None:
        return WORDS["pace"]["none"]
    points = round(delta)
    sign = "+" if points > 0 else "−" if points < 0 else ""
    return WORDS["pace"][row.pace].format(points=f"{sign}{abs(points)}")


def guard_word(model: WidgetModel) -> str | None:
    """ARMED, or HOLD and the time left, for the band's GUARD cell; None while the guard is off."""
    if model.guard is None:
        return None
    return WORDS["hold"].format(countdown=model.guard.resume_in) if model.guard.holding else WORDS["armed"]


def selected(model: WidgetModel) -> int | None:
    """The row with the highest reading: its label is inverted. None when no row has a reading."""
    read = [(row.percent, -i) for i, row in enumerate(model.rows) if row.percent is not None]
    return -max(read)[1] if read else None


def sev_chip(word: str, sev: str, name: str = "w-chip") -> str:
    """A severity word on its plate: an ink triangle for warning, an ink trefoil for critical (and a cap)."""
    if not word:
        return f'<span class="{name}"></span>'
    mark = '<i class="tri"></i>' if sev == "warning" else trefoil(10, "tref") if sev == "critical" else ""
    return f'<span class="{name} is-{sev}">{mark}{escape(word)}</span>'


def widget_row(model: WidgetModel, row: Row, index: int, *, hover: bool = False) -> str:
    number = exact(row.percent) if hover else whole(row.percent)
    sev, over = severity(model, row), over_cap(model, row)
    sel = index == selected(model)
    value = f"<b>{number}</b><small>%</small>" if number is not None else "<b>--</b>"
    elapsed = (row.time_fraction or 0) * 100
    fill = 0.0 if row.percent is None else 100.0 if number == "100" else min(100.0, max(0.0, row.percent))
    cap = model.guard.caps.get(row.key) if model.guard and not model.stale and row.percent is not None else None
    cap_mark = f'<em class="w-cap" style="--cap:{cap}%"></em>' if cap and (over or hover) else ""
    info = ""
    if hover:
        info = (f'<span class="h-info"><span class="h-pace is-{row.pace or "none"}">{escape(pace(row))}</span>'
                f'<span class="h-share">{escape(row.share_text or "")}</span></span>')
    names = cls("w-row", hover and "h-row", f"sev-{sev}", sel and "sel", over and "is-over", row.percent is None and "is-empty",
                row.key.startswith("scoped:") and "is-scoped")
    return (f'<div class="{names}"><span class="w-label">{escape(row.label)}</span><span class="w-pct">{value}</span>'
            f'<span class="w-meta">{sev_chip(chip(model, row), sev)}<span class="w-reset">{escape(reset(row, always=hover))}</span></span>'
            f'{info}<span class="w-bar" style="--pace:{elapsed:.4g}%"><i class="fill" style="width:{fill:.4g}%"></i>'
            f'<em class="w-pace"></em>{cap_mark}</span></div>')


def band_thumb(key: str, value: str) -> bool:
    """Whether the thumb stands in the LINK cell beside these words: the room from the wider word's end to the divider holds its
    ink and THUMB_GAP at each side (26 px: the wider word up to 56). Every language's words do (DESIGN_NOTES.md 3.11)."""
    words = max(text_width(key, tracking=0.06), text_width(value, tracking=0.04))
    return BAND_THUMB_ROOM - words >= THUMB_INK + 2 * THUMB_GAP


def band(model: WidgetModel, lang: str = "en") -> str:
    """LINK, UPDATED and PLAN; while the guard is on, GUARD takes PLAN's place. The thumb, when every limit is normal, stands in
    the LINK cell's second column, centred in the room its words leave (overseer.css .w-band .is-link)."""
    words = WORDS["band"]
    all_normal = not model.stale and samples.status_key(model) == "live" and worst(model) == "normal"
    word = status_word(model, lang)
    link = f'<b class="w-status">{escape(word)}</b>{thumb() if all_normal and band_thumb(words["link"], word) else ""}'
    guard = guard_word(model)
    if guard is None:
        third = f'<span class="k">{words["plan"]}</span><b class="w-plan">{WORDS["plan"]}</b>'
    elif model.guard.holding:
        third = f'<span class="k">{words["guard"]}</span><b class="w-guard is-holding">{escape(guard)}</b>'
    else:
        third = f'<span class="k">{words["guard"]}</span><b class="w-guard">{escape(guard)}</b>'
    return (f'<div class="w-band"><div class="cell is-link"><span class="k">{words["link"]}</span>{link}</div>'
            f'<div class="cell"><span class="k">{words["updated"]}</span><b class="w-age">{escape(model.age_text or "--")}</b></div>'
            f'<div class="cell">{third}</div></div>')


def printed(text: str, b: fr.Box, name: str, wear: str = "0 0") -> str:
    """A label printed on the metal, in its room (the frame's label box), with the frame's wear."""
    return f'<span class="prn {name}" style="{box(b)};--wear:{wear}">{escape(text)}</span>'


def guard_block(model: WidgetModel) -> tuple[str, int]:
    """The hover card's lines about the guard, and how many lines they take: the caps while armed; the limits over them and the
    resume time while it holds."""
    guard = model.guard
    if guard is None:
        return "", 0
    names = guard.labels
    if guard.holding:
        lead = WORDS["guard_holding"]
        limits = ", ".join(f"{names.get(key, key).upper()} {whole(reading)}% (CAP {cap}%)" for key, reading, cap in guard.over_limits())
        rest = f"{limits}. " + WORDS["resumes"].format(clock=(guard.resume_clock or "--").upper(), countdown=guard.resume_in)
    else:
        lead, rest = WORDS["guard_armed"], " · ".join(f"{names.get(key, key).upper()} {cap}%" for key, cap in guard.watched())
    lines = 1 if text_width(f"{lead} {rest}", tracking=0.04) <= MAIN_TEXT else 2
    return f'<div class="{cls("h-guard", f"is-{guard.state}", lines == 2 and "is-two")}"><b>{escape(lead)}</b> <span>{escape(rest)}</span></div>', lines


def widget(model: WidgetModel, *, hover: bool = False, options: Sequence[str] = (), lang: str = "en") -> str:
    """The floating widget, or the hover card. ``options``: "clear" (transparent_bg) and "nofx" (text_fx off). ``lang``: a draft
    language for the message and the link's word (the languages board)."""
    msg = message(model, lang)
    lines = message_lines(msg)
    guard_html, guard_lines = guard_block(model) if hover else ("", 0)
    rows = "".join(widget_row(model, row, i, hover=hover) for i, row in enumerate(model.rows))
    guard = model.guard.state if model.guard else ""
    names = cls("w", hover and "is-hover", f"w-{'stale' if model.stale else worst(model)}", f"st-{samples.status_key(model)}",
                model.stale and "is-stale", guard == "armed" and "is-armed", guard == "holding" and "is-holding",
                *(f"is-{option}" for option in options))
    msg_html = f'<div class="{cls("w-msg", lines == 2 and "is-two")}">{message_html(msg, lines)}</div>' if msg else ""
    if hover:
        h = hover_height(len(model.rows), lines, guard_lines)
        f = fr.hover_frame(300, h, 1.0)
        main = (msg_html + f'<div class="w-rows">{rows}</div>' + guard_html
                + f'<div class="h-legend"><i></i>{escape(WORDS["legend"])}</div>' + band(model, lang))
        body = (screen(f.screens["main"], f.screens["main"].size[1], 3, main, "w-main")
                + metal("hover", f.size) + lamp(f.lamp, model.lamp, model.guard is not None and model.guard.holding, reading_plate(model))
                + printed(f"[{WORDS['title']}]", f.label, "h-title", "-80px -12px"))
    else:
        h = widget_height(len(model.rows), lines)
        f = fr.widget_frame(300, h, 1.0)
        peak = max((row.percent for row in model.rows if row.percent is not None), default=None)
        ghost = worst(model) == "critical" and not model.stale          # the trefoil means critical, and nothing else
        peak_html = (f'{gauge(peak, ghost)}<span class="w-peak-v">{WORDS["peak"]} '
                     f'{f"{whole(peak)}%" if peak is not None else "--"}</span>')
        main = msg_html + f'<div class="w-rows">{rows}</div>' + band(model, lang)
        body = (screen(f.screens["peak"], 30, 2, peak_html, "w-peak") + screen(f.screens["main"], f.screens["main"].size[1], 3, main, "w-main")
                + metal("widget", f.size) + lamp(f.lamp, model.lamp, model.guard is not None and model.guard.holding, reading_plate(model))
                + printed(f"[{WORDS['title']}]", f.label, "w-title"))
    return f'<div class="{names}" style="height:{h}px" data-h="{h}">{body}</div>'


# ── Taskbar strip ────────────────────────────────────────────────────────────

def strip_item(model: WidgetModel, row: Row, key: str) -> str:
    number, sev = whole(row.percent), severity(model, row)
    fill = 0.0 if row.percent is None else 100.0 if number == "100" else min(100.0, row.percent)
    names = cls("s-item", f"sev-{sev}", over_cap(model, row) and "is-over", number is None and "is-empty")
    return (f'<span class="{names}"><span class="s-k">{key}</span><span class="s-v">{f"{number}%" if number else "--"}</span>'
            f'<span class="s-bar"><i class="fill" style="width:{fill:.4g}%"></i></span></span>')


def reading_plate(model: WidgetModel) -> str | None:
    """The plate a model's reading shows (plate_of): warning or critical, or None. The strip's slot draws it, and the strip's, the
    widget's and the hover card's lamps light in its colour, so they cannot disagree (Chris, 2026-12-18)."""
    return plate_of((severity(model, row) for row in model.rows), model.stale)


def strip_mark(model: WidgetModel, bar: int = 48, lang: str = "en") -> str:
    """The strip's slot: one box (slot_box x 16 px) at the right end of the screen, the same size and place in every state, and
    its one mark centred in it. Old readings: the link's word in the box's 1 px outline, STALE, NO LINK or WAIT, so the three kinds
    the lamp draws differ on the strip too. Else the worst severity's plate (reading_plate), filling the box, its mark and word centred
    together; or the thumb, alone, when every limit is normal. No reading at all (no sign-in, loading): the box is empty and
    unseen, the lamp says it. A word too long for the box gives way (slot_fit)."""
    short, box = words(lang)["short"], slot_box(bar, lang)
    names, inner = "", ""
    plate = reading_plate(model)
    if model.stale:
        if any(row.percent is not None for row in model.rows):
            kind = samples.status_key(model) if samples.status_key(model) in short else "stale"
            step, _need = slot_fit(short[kind], kind, box)
            names, inner = cls("is-link", kind != "stale" and f"is-{kind.replace(chr(95), chr(45))}", step), escape(short[kind])
    elif plate:
        step, _need = slot_fit(short[plate], plate, box)
        mark = '<i class="tri"></i>' if plate == "warning" else trefoil(10, "tref")
        names, inner = cls(f"is-{plate}", step), mark + escape(short[plate])
    elif samples.status_key(model) == "live":
        names, inner = "is-thumb", thumb()
    return f'<span class="{cls("s-slot", names)}" style="width:{box}px">{inner}</span>'


def strip(model: WidgetModel, bar: int, *, options: Sequence[str] = (), lang: str = "en") -> str:
    """The strip as tall as the taskbar, its plate in the middle (frame.strip_frame), as wide as its height and language want."""
    f = fr.strip_frame(strip_width(bar, lang), bar, 1.0)
    b = f.screens["main"]
    holding = model.guard is not None and model.guard.holding
    names = cls("s", f"s-{model.lamp}", model.stale and "is-stale", holding and "is-holding", "is-small" if bar <= 32 else "is-large",
                *(f"is-{option}" for option in options))
    keys = words(lang)["keys"]
    inner = strip_item(model, model.rows[0], keys[0]) + strip_item(model, model.rows[1], keys[1]) + strip_mark(model, bar, lang)
    return (f'<div class="{names}" style="width:{f.size[0]}px;height:{f.size[1]}px">'
            + screen(b, b.size[1], 2, inner, "s-main") + metal("strip", f.size) + lamp(f.lamp, model.lamp, holding, reading_plate(model))
            + "</div>")


def taskbar(model: WidgetModel, tone: str, bar: int, *, fig: str = "", options: Sequence[str] = (), lang: str = "en") -> str:
    return (f'<div class="{cls("tb", tone, f"h{bar}")}"{f" id={fig} data-fig" if fig else ""}>{strip(model, bar, options=options, lang=lang)}'
            f'<span class="clock">4:12 PM<br>2026-10-21</span></div>')


# ── Tray icon ────────────────────────────────────────────────────────────────

# Drawn per size on whole pixels and never scaled (DESIGN_NOTES.md 11). By size: the plate's corner cut; the bolt, drawn by hand
# ("#" is the bolt: the upper limb and the step row by row, the lower limb the upper one turned half round; the narrow, tall bolt
# Chris chose on 2026-12-18: 16 px 8 x 12, 20 px 10 x 14, 24 px 16 x 20, 32 px 18 x 24, about 0.7 to 0.8 as wide as tall); the
# pause icon that stands in the bolt's place while paused; the corner sign's glyph, the hourglass of rate limited (its upper left
# pixel, its side); the no-link line's width.
TRAY_CUT = {16: (2, 1), 20: (2, 1), 24: (3, 1), 32: (4, 2, 1)}
BOLT = {
    16: ("................",
         "................",
         "..........#.....",
         ".........##.....",
         "........##......",
         ".......##.......",
         "......###.......",
         ".....#######....",
         "....#######.....",
         ".......###......",
         ".......##.......",
         "......##........",
         ".....##.........",
         ".....#..........",
         "................",
         "................"),
    20: ("....................",
         "....................",
         "....................",
         ".............#......",
         "............##......",
         "..........###.......",
         ".........###........",
         "........###.........",
         ".......####.........",
         "......#########.....",
         ".....#########......",
         ".........####.......",
         ".........###........",
         "........###.........",
         ".......###..........",
         "......##............",
         "......#.............",
         "....................",
         "....................",
         "...................."),
    24: ("........................",
         "........................",
         ".................#......",
         "................##......",
         "...............##.......",
         "..............##........",
         "............###.........",
         "...........####.........",
         "..........####..........",
         ".........####...........",
         "........############....",
         "......#############.....",
         ".....#############......",
         "....############........",
         "...........####.........",
         "..........####..........",
         ".........####...........",
         ".........###............",
         "........##..............",
         ".......##...............",
         "......##................",
         "......#.................",
         "........................",
         "........................"),
    32: ("................................",
         "................................",
         "................................",
         "................................",
         ".....................#..........",
         "....................##..........",
         "...................##...........",
         "..................###...........",
         ".................###............",
         "................####............",
         "...............####.............",
         "..............#####.............",
         "............######..............",
         "...........######...............",
         "..........###############.......",
         ".........###############........",
         "........###############.........",
         ".......###############..........",
         "...............######...........",
         "..............######............",
         ".............#####..............",
         ".............####...............",
         "............####................",
         "............###.................",
         "...........###..................",
         "...........##...................",
         "..........##....................",
         "..........#.....................",
         "................................",
         "................................",
         "................................",
         "................................"),
}
# Paused shows no bolt: a pause icon alone on the plate, drawn by hand for each size (Chris, 2026-12-18: the bolt with a pause sign
# in its corner was too hard to read). Two upright bars, a row shorter than the bolt at each end, each bar about a fifth of the
# icon wide: 16 px bars 3, gap 2, 10 tall; 20 px 4, 2, 12; 24 px 5, 4, 18; 32 px 7, 4, 22. Centred on the plate on whole pixels.
PAUSE = {
    16: ("................",
         "................",
         "................",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "....###..###....",
         "................",
         "................",
         "................"),
    20: ("....................",
         "....................",
         "....................",
         "....................",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         ".....####..####.....",
         "....................",
         "....................",
         "....................",
         "...................."),
    24: ("........................",
         "........................",
         "........................",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         ".....#####....#####.....",
         "........................",
         "........................",
         "........................"),
    32: ("................................",
         "................................",
         "................................",
         "................................",
         "................................",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         ".......#######....#######.......",
         "................................",
         "................................",
         "................................",
         "................................",
         "................................"),
}
TRAY_SIGN = {16: (2, 2, 5), 20: (3, 3, 5), 24: (3, 3, 7), 32: (3, 3, 9)}       # its square of bg reaches 1 px further all round
TRAY_GLYPHS = {
    "hourglass": {5: ("#####", ".###.", "..#..", ".###.", "#####"),
                  7: ("#######", ".#####.", "..###..", "...#...", "..###..", ".#####.", "#######"),
                  9: ("#########", ".#######.", "..#####..", "...###...", "....#....", "...###...", "..#####..", ".#######.", "#########")},
}
TRAY_STRIKE = {16: 1, 20: 1, 24: 2, 32: 2}
TRAY_UNLIT = 0.40                     # the unlit part of the bolt: its colour this much over bg, so an empty bolt still shows


def tray_icon(variant_id: str, state: str, size: int, percent: float | None = None, severity: str | None = None):
    """A dark plate in a steel rim, and on it a lightning bolt that is the session's gauge: it fills from the bottom in whole rows
    with the session percent, at least one row for any usage; the lit part is the reading's colour, the unlit part that colour
    40 % over bg. ``state`` is a row of samples.TRAY_STATES or a link (live, paused, stale, offline, limited, no_reading); the
    reading is its sample's session row, or ``percent`` with ``severity`` (else the app's rule for that percent: render/model.py
    severity_for, 75 % warning, 90 % critical). Live and paused draw in the reading's severity colour, ok, warn or alert (Chris,
    2026-12-18: a paused warning stays warn). Paused shows no bolt: a pause icon, two bars, alone on the plate and wholly lit, with
    no fill for the percent (Chris, 2026-12-18: the bolt with a corner sign was too hard to read). Critical, live or paused, turns
    the plate's rim yellow too: no trefoil, the rim carries critical. Stale grey, the old reading kept; offline (no link) grey and
    struck through from corner to corner; limited (rate limited) grey with an hourglass in the corner; no_reading (no sign-in,
    loading) grey and unlit. Not live wins over severity (an old 93 % is grey, in a steel rim)."""
    link = samples.TRAY_LINK.get(state, state)
    if percent is None:
        percent, sample = samples.tray_reading(state)
        severity = severity or sample
    severity = severity or severity_for(None, percent)
    c, icon, cut = tray.colours(variant_id, link, severity), tray.blank(size), TRAY_CUT[size]
    tone, bg = c["sev"], c["bg"]
    critical = link in tray.READING_LINKS and severity == "critical"
    # the plate: dark, in a rim of the strip's rubbed steel (frame.py STEEL_LIT), so it stands out on either taskbar
    tray.paint(icon, tray.cut_square(size, 0, cut), c["alert"] if critical else "#%02x%02x%02x" % fr.STEEL_LIT)
    tray.paint(icon, tray.cut_square(size, 1, cut), bg)
    if link == "paused":
        tray.paint(icon, tray.drawn(PAUSE[size]), tone)
        return icon
    bolt = tray.drawn(BOLT[size])
    rows = [y for y, row in enumerate(BOLT[size]) if "#" in row]
    tray.paint(icon, bolt, tray.mix(tone, bg, TRAY_UNLIT))
    if link != "no_reading":
        tray.paint(icon, tray.both(bolt, tray.rising(rows[0], rows[-1] + 1, percent)), tone)
    if link == "limited":
        sx, sy, n = TRAY_SIGN[size]
        tray.paint(icon, tray.both(tray.cut_square(size, 1, cut), tray.rect(sx - 1, sy - 1, sx + n + 1, sy + n + 1)), bg)
        tray.paint(icon, tray.drawn(TRAY_GLYPHS["hourglass"][n], sx, sy), tone)
    if link == "offline":
        w = TRAY_STRIKE[size]
        tray.paint(icon, tray.both(bolt, lambda x, y: int(x) - int(y) == w), bg)                          # a gap of bg beside the line
        tray.paint(icon, tray.both(tray.cut_square(size, 1, cut), lambda x, y: 0 <= int(x) - int(y) < w), tone)
    return icon


# ── Dashboard ────────────────────────────────────────────────────────────────

def card(kind: str, title: str, meta: str, body: str, *, names: str = "", data: str = "") -> str:
    head = meta if meta.startswith("<") else f'<span class="c-meta">{meta}</span>' if meta else ""
    return (f'<div class="{cls("c", kind and f"c-{kind}", names)}"{f" data-card={data}" if data else ""}>'
            f'<div class="c-head"><i class="sq"></i><span class="c-title">{title}</span>{head}</div>{body}</div>')


def fills(percent: float) -> str:
    return f'<i class="fill" style="width:{percent:g}%"></i>'


def meter(label: str, percent: float, value: str, sel: bool = False) -> str:
    return (f'<div class="{cls("m", sel and "sel")}"><span class="m-k">{label}</span><span class="m-bar">{fills(percent)}</span>'
            f'<span class="m-v">{value}</span></div>')


def limit_card(title: str, meta: str, pct: int, beside: str, chips: list[str], pace_at: int, verdict: str, forecast: str, sev: str,
               stale: bool = False) -> str:
    word = WORDS["severity"].get(sev)
    sev_html = f'<span class="chip c-sev is-{sev}">{sev_chip(word, sev, "c-sev-in")}</span>' if word else ""
    chip_html = sev_html + "".join(f'<span class="chip">{c}</span>' for c in chips)
    body = (f'<div class="c-big"><span class="c-num"><b>{pct}</b><small>%</small></span>{f"<em>{beside}</em>" if beside else ""}</div>'
            f'<div class="c-chips">{chip_html}</div><div class="c-bar" style="--pace:{pace_at}%">{fills(pct)}<em class="c-pace"></em></div>'
            f'<div class="c-line"><span>USAGE {pct}% / TIME {pace_at}%</span><span class="tag">{verdict}</span></div>'
            f'<div class="c-line"><span>{forecast}</span></div>')
    return card("limit", title, meta, body, names=cls(f"sev-{sev}", stale and "is-stale"), data="limit")


def spark() -> str:
    low, high = min(samples.SPARK), max(samples.SPARK)
    at = [(i * 300 / (len(samples.SPARK) - 1), 44 - (v - low) / (high - low) * 36) for i, v in enumerate(samples.SPARK)]
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2"/>' for x, y in at)
    return (f'<svg class="spark" viewBox="0 0 300 48" preserveAspectRatio="none"><polyline class="sp-line" '
            f'points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in at)}"/>{dots}</svg>')


def overview_cards(kind: str) -> str:
    stale = kind == "stale"
    limits = "".join(limit_card(*c, stale=stale) for c in samples.LIMIT_CARDS[kind])
    top = max(samples.DAILY)
    bars = "".join(f'<i class="{"today" if i == len(samples.DAILY) - 1 else ""}" style="height:{d / top * 100:.0f}%"></i>' for i, d in enumerate(samples.DAILY))
    months = fills(88) + "".join(f'<b class="tk" style="left:{k * 100 / 6:.2f}%"></b>' for k in range(1, 6))
    cost = card("cost", "API-EQUIVALENT COST, THIS CYCLE", "OCT 1 – NOV 1 · AT LIST PRICES", (
        '<div class="cost-cols"><div class="cost-l"><div class="c-big money"><span class="c-num"><b>$526</b></span></div>'
        '<div class="plan"><span class="mult">5.3×</span><span class="plan-t">YOUR PLAN<br><small>MAX 5X · $100 / MONTH</small></span></div>'
        f'<div class="c-bar months">{months}</div><p class="note">1 CELL = 1 MONTH OF MAX 5X PLAN</p>'
        '<p class="fine">API-equivalent at list prices, not amounts billed to your plan.</p>'
        '<div class="duo"><div><span class="k">TODAY</span><b>$32.01</b></div><div><span class="k">7 DAYS</span><b>$226</b></div></div></div>'
        '<div class="cost-r"><div class="c-head sub"><i class="sq"></i><span class="c-title">DAILY · LAST 30 DAYS</span><span class="c-meta">TOP $61.62</span></div>'
        f'<div class="bars30">{bars}</div><div class="axis"><span>SEP 22</span><span>OCT 1</span><span>TODAY</span></div></div></div>'))
    cache = card("cache", "CACHE &amp; THINKING", "THIS CYCLE", (
        f'<p class="k">CACHE HIT RATE</p><div class="c-big mid"><span class="c-num"><b>94.8</b><small>%</small></span></div>{meter("", 94.8, "")}'
        f'<p class="k">THINKING SHARE OF OUTPUT</p><div class="c-big mid"><span class="c-num"><b>20</b><small>%</small></span></div>{meter("", 20, "")}'
        '<div class="c-line end"><span>CACHING SAVED</span><b>$2.5K</b></div>'))
    mix = card("mix", "MODEL MIX", "SHARE OF COST, CYCLE", "".join(
        meter(name, share, f"{share}%", sel=i == 0) for i, (name, share) in enumerate((("OPUS 5.5", 75), ("SONNET 5.5", 14), ("HAIKU 4.5", 6), ("HAIKU 5.5", 4)))))
    week = card("week", "WHERE THE WEEK WENT", "SHARE, 7 DAYS", "".join(
        meter(name, share, f"{share}%") for name, share in (("CLAUDE CODE", 100), ("CHATS", 0), ("COWORK", 0))), names=stale and "is-stale", data="surfaces")
    burn = card("burn", "BURN RATE", '<span class="tag">NORMAL</span>', (
        '<div class="burn"><div class="c-big mid"><span class="c-num"><b>1,212</b></span></div><div class="rate">TOK / MIN<br>$5.96 / HOUR</div></div>' + spark()))
    return limits + cost + cache + mix + week + burn


# where the wear lies under each printed word, and its one fainter letter (frame/dashboard/demo.css measured these for English)
WEAR = {"brand": "--fade:57px;--fade-w:18px;--fade-ink:.88", "app": "--wear:-210px -20px", "g0": "--wear:-60px -9px", "g1": "--wear:-130px -31px",
        "g2": "--wear:-300px -14px;--fade:6px;--fade-w:7px;--fade-ink:.86", "link": "--wear:-410px -40px",
        "age": "--wear:-95px -44px;--fade:38.5px;--fade-w:7.5px;--fade-ink:.88", "health": "--wear:-340px -28px;--fade:57px;--fade-w:5.5px;--fade-ink:.88",
        "f0": "--wear:-20px -50px", "f1": "--wear:-160px -5px", "f2": "--wear:-250px -36px;--fade:30px;--fade-w:7px;--fade-ink:.86",
        "f3": "--wear:-440px -17px", "accent": "--wear:-380px -52px"}


def shell(variant_id: str, page: str, main: str, *, status: str = "live", age: str = "12 S", gauges: tuple[float, float, float] = (27, 21, 4),
          severities: tuple[str, str, str] = ("normal", "normal", "normal"), names: str = "", height: int = 760) -> str:
    """The dashboard's window: the header (brand, three gauge screens, LINK, DATA AGE, REFRESH), the main screen with the nav and
    the page, and the footer (DATA HEALTH, the colour switch). Every metal part is the frame's (.os-* hooks of frame.css). A
    gauge carries the faint trefoil when its limit is critical, and only then. The readings are old when the link is not live or
    paused, as the widget's (paused keeps their colours, 3.7). The LINK lamp is lit, paused the disc with a gap down its middle, or
    a hollow ring when the readings are old; lit or paused, it takes the colour of the worst plate the limits show (plate_of,
    lamp_tone, as every lamp: Chris, 2026-12-18)."""
    old = status not in ("live", "paused")
    led = "is-hollow" if old else cls(status == "paused" and "is-paused", lamp_tone(status, plate_of(severities, old)))
    all_normal = status == "live" and all(sev == "normal" for sev in severities)
    word = WORDS["status"][status]
    dials = "".join(f'<div class="dg"><span class="lip os-gauge"><span class="scr t3 scr-dial">{gauge(value, sev == "critical" and not old)}</span></span>'
                    f'<span class="pr dg-k os-print" style="{WEAR[f"g{k}"]}">{cap}</span></div>'
                    for k, (cap, value, sev) in enumerate(zip(("5H", "7D", "FABLE 7D"), gauges, severities)))
    nav = ('<i class="ico"></i>' + "".join(f'<a class="{"on" if name == page else ""}"><b>{i:02d}</b><span>{escape(name)}</span></a>'
                                          for i, name in enumerate(NAV, 1)) + '<i class="ico"></i>')
    mark = thumb() if all_normal else ""          # beside the word, centred in the room it leaves on its screen (overseer.css)
    cells = [("LINK", f'<b class="live">{word}</b>{mark}'), ("UPDATED", f"<b>{age} AGO</b>"),
             ("SOURCES", "<b>4,210 OK</b>"), ("UNPRICED", "<b>0</b>")]
    health = "".join(f'<div class="fcell"><span class="pr fk os-print" style="{WEAR[f"f{k}"]}">{name}</span>'
                     f'<span class="lip os-cell"><span class="scr t3 scr-cell">{value}</span></span></div>' for k, (name, value) in enumerate(cells))
    index = palette.VARIANTS.index(variant_id)
    keys = "".join(f'<button class="{cls("key", vid == variant_id and "on")}" type="button" data-accent="{vid}"><span>{palette.variant(vid).name.upper()}</span></button>'
                   for vid in palette.VARIANTS)
    return (f'<div class="{cls("dash d os-case", old and "is-old", f"dst-{status}", names)}" style="height:{height}px">'
            f'<header class="d-bar os-bar"><div class="d-brand"><span class="pr d-tag os-print" style="{WEAR["brand"]}">{WORDS["brand"]}</span>'
            f'<span class="pr d-name os-print os-print-dim" style="{WEAR["app"]}">{WORDS["app"]}</span></div>'
            f'<div class="d-gauges os-gap">{dials}</div><div class="d-status">'
            f'<div class="d-linkgrp"><span class="pr os-print" style="{WEAR["link"]}">LINK</span><i class="{cls("led os-lamp", led)}"></i>'
            f'<span class="lip os-link"><span class="scr t3 scr-link"><b class="d-linkw">{word}</b>{mark}</span></span></div>'
            f'<div class="d-agegrp"><span class="pr os-print" style="{WEAR["age"]}">DATA AGE</span><span class="lip os-age"><span class="scr t3 scr-age">'
            f'<b class="d-agev">{age}</b></span></span></div><button class="key os-refresh" type="button"><span>REFRESH</span></button></div></header>'
            f'<span class="lip d-lip os-main"><span class="scr t3 scr-dash"><nav class="d-nav">{nav}</nav><main class="d-main os-scroll">{main}</main></span></span>'
            f'<footer class="d-foot"><div class="band os-cells"><p class="pr band-h os-print" style="{WEAR["health"]}">DATA HEALTH</p>{health}</div>'
            f'<div class="switch"><div class="knob-wrap os-knob">{knob(index)}</div><div class="sw-txt"><p class="pr os-print" style="{WEAR["accent"]}">ACCENT</p>'
            f'<div class="keys os-keys">{keys}</div></div></div></footer></div>')


def overview(variant_id: str, kind: str = "normal") -> str:
    """The Overview: "normal" (the dev server's numbers), "severity" (a warning and a critical limit) or "stale" (the sign-in
    expired: what the usage service said goes grey, the rest keeps its colours)."""
    stale = kind == "stale"
    sub = f'<p class="d-msg">{WORDS["message"]["expired"]}</p>' if stale else f'<p>{WORDS["sub"]}</p>'
    tabs = '<span class="subtabs">' + "".join(f'<b class="{"on" if i == 0 else ""}">{t}</b>' for i, t in enumerate(("ALL", "5H", "7D", "FABLE"))) + "</span>"
    main = f'<div class="d-head"><h1>OVERVIEW</h1>{tabs}{sub}</div><div class="d-grid">{overview_cards(kind)}</div>'
    gauges = {"normal": (27, 21, 4), "severity": (78, 93, 4), "stale": (27, 21, 4)}[kind]
    severities = tuple(card[-1] for card in samples.LIMIT_CARDS[kind])        # the header's gauges are the three limit cards
    return shell(variant_id, "OVERVIEW", main, status="stale" if stale else "live", age="41 M" if stale else "12 S", gauges=gauges,
                 severities=severities)


def day_name(ymd: str) -> str:
    day = date.fromisoformat(ymd)
    return f"{charts.WEEKDAYS[day.weekday()]}, {charts.MONTHS[day.month - 1]} {day.day}"


def seg(*names: str) -> str:
    return '<span class="nm-seg">' + "".join(f'<button class="{"on" if i == 0 else ""}">{name}</button>' for i, name in enumerate(names)) + "</span>"


def stat(label: str, value: str, sub: str = "", wide: bool = False) -> str:
    return (f'<div class="{cls("nm-stat", wide and "is-wide")}"><div class="nm-stat-k">{label}</div><div class="nm-stat-v">{value}</div>'
            + (f'<div class="nm-stat-s">{sub}</div>' if sub else "") + "</div>")


HISTORY_H = 990


def history(variant_id: str) -> str:
    """The dense page, drawn whole: the year's heat map, the daily chart with its average, the last seven days, the hours of the
    week and the records. The numbers are the app's dev data (history.json)."""
    doc = samples.history()
    days, streaks, busiest = doc["days"], doc["streaks"], doc["busiest_day"]
    last30 = [day[3] for day in days[-30:]]
    average = sum(last30) / len(last30)
    marks = [(29, "TODAY"), *((i, day_name(day[0])[4:]) for i, day in enumerate(days[-30:]) if i and day[0].endswith("-01")), (0, day_name(days[-30][0])[4:])]
    used = doc["active_days"] / round((samples.NOW - datetime.fromisoformat(doc["first_use"])).total_seconds() / 86400) * 100
    width = 1120
    peak = max(last30)
    head = "".join(f'<th{" class=r" if i else ""}>{name}</th>' for i, name in enumerate(("DAY", "REQUESTS", "TOKENS", "OF TOP DAY", "API-EQUIV.")))
    rows = "".join(f'<tr{" class=is-today" if i == 0 else ""}><td>{day_name(ymd)}</td><td class="r">{requests:,}</td><td class="r">{tokens / 1e6:.1f}M</td>'
                   f'<td class="r">{cost / peak * 100:.0f}%</td><td class="r v">${cost:.2f}</td></tr>' for i, (ymd, requests, tokens, cost) in enumerate(days[-1:-8:-1]))
    records = ('<div class="nm-stats">' + stat("CURRENT STREAK", f'{streaks["current_days"]} DAYS')
               + stat("LONGEST STREAK", f'{streaks["longest_days"]} DAYS', f'{day_name(streaks["longest_start"])[4:]} TO {day_name(streaks["longest_end"])[4:]}')
               + stat("BUSIEST DAY", day_name(busiest["date"]), f'${busiest["cost_usd"]:.2f} · {busiest["tokens"] / 1e6:.1f}M TOKENS', wide=True)
               + stat("DAYS USED", str(doc["active_days"]), f"{used:.0f}% OF DAYS SINCE FIRST USE", wide=True) + "</div>")
    cards = [
        card("", "EVERY DAY", seg("COST", "TOKENS"), f'<div class="nm-calendar">{charts.calendar([(d[0], d[3]) for d in days], width - 24, 6.4, 17)}</div>'
             '<p class="nm-note">A stronger colour is more API-equivalent cost. Today is outlined.</p>', names="span-12", data="calendar"),
        card("", "DAILY · LAST 30 DAYS", f"TOP ${peak:.2f}", f'<div class="nm-daily">{charts.columns(last30, 540, 190, f"AVG ${average:.0f}", marks)}</div>',
             names="span-6", data="daily"),
        card("", "LAST 7 DAYS", "REQUESTS, TOKENS AND COST", f'<table class="nm-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>',
             names="span-6", data="days"),
        card("", "WHEN YOU WORK", seg("COST", "REQUESTS"), f'<div class="nm-matrix">{charts.matrix(doc["hour_weekday_cost"], 700, 26)}</div>'
             '<p class="nm-note">Local time, Monday first, over the last 371 days.</p>', names="span-8", data="matrix"),
        card("", "STREAKS AND RECORDS", "ALL TIME", records, names="span-4", data="streaks"),
    ]
    main = ('<div class="d-head"><h1>HISTORY</h1><p>A year of use, hour by hour, and the all-time odometer.</p></div>'
            f'<div class="nm-pgrid">{"".join(cards)}</div>')
    return shell(variant_id, "HISTORY", main, names="is-page", height=HISTORY_H)

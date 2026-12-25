"""What Starbase's four looks share: what a frame says, the tools it is drawn with, and what a look must be.

Writing a look. The drawing recipe is design/mockups/starbase/DESIGN_NOTES.md: section 2 is this file, sections 3 to 6 are
one look each. A look is one module here, named for its variant, with one class: the Look protocol below says what it must
answer, and federation.py is the one to read first. __init__.py finds it by name. A look gets an Ask and gives back a picture:

    ask.view     what to say: words, readings and states, made from the widget's model (View, Reading). A look never reads
                 the model, the catalog or a clock itself, and never asks which language it is in.
    ask.pal      the variant's colours by name: pal.alert, pal.chrome_4 (Palette). There is no other colour.
    ask.now()    a colour while the link is up, and the tone of what is old while it is down.
    ask.board()  a picture to draw on, in logical px from its top left corner (Board). Level and upright edges land on whole
                 device px at every scale; only slants, curves and letters are smoothed.
    ask.lit()    the colour of the frame, brighter while the pointer is on it. Put it round the one colour that answers the
                 pointer, and the hover frames are made for you.

Rules the four keep: not live turns all that was read to view.off(pal) (ask.now), and the last reading stays. A severity is a
colour, a word and a shape. The guard changes no size. Options: transparent_bg is the look's work; text_fx and reduce_motion
change no frame. What does not fit gives way in the recipe's order: a shorter form, then tighter, then smaller (Board.fit); a
word is cut (Board.cut) only when no form of it fits.
"""
from __future__ import annotations

import functools
import math
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, NamedTuple, Protocol

from PIL import Image, ImageChops, ImageDraw

from usage_monitor import casing, formats, i18n
from usage_monitor.i18n import Locale
from usage_monitor.render import engine
from usage_monitor.render.engine import Color, Point, mix, parse_color
from usage_monitor.render.model import (
    GUARD_ARMED,
    LAMP_LOADING,
    LOGIN_COMMAND,
    PRODUCT,
    SEVERITY_CRITICAL,
    SEVERITY_NORMAL,
    SEVERITY_WARNING,
    GuardMark,
    Row,
    WidgetModel,
    countdown_units,
    format_age_short,
    format_countdown,
    pace_delta,
    unknown_kind_names,
)
from usage_monitor.render.skins import RenderOptions, variant_faces

ELLIPSIS = "…"
NO_READING = "--"
DOT = " · "                     # joins two facts of one line; the messages of three variants break at it

# The whole sizes a Windows taskbar has at 100 %, as the recipe gives the strip its sizes.
STRIP_SIZES = (36, 32, 30)      # 48, 40 and 36 are one size
TRAY_MIN = 8                    # px: a smaller icon is refused, as by the other skins


# ── What a look must answer ───────────────────────────────────────────────────

class Look(Protocol):
    """One variant's drawing. Every method is a pure function of what it is given: the same Ask, the same picture.

    The pictures are RGBA with real alpha. The widget, the hover card and the strip are drawn on one ask.board() each, the tray
    icon pixel by pixel on whole pixels. ``size`` is the one place that says how large a widget and a hover card are, so floating()
    and card() take theirs from it, and they fill it: no clear margin round the frame (__init__.content_insets). The hover frames
    are made by __init__ from the same methods (Ask.lit).
    """

    def size(self, view: View, card: bool = False) -> tuple[float, float]:
        """(width, height) of the floating widget, or of the hover card, in logical px. The card's height may need words
        measured (the guard's lines): measure on ``view.ruler``."""

    def floating(self, ask: Ask) -> Image.Image:
        """The floating widget. ask.opts.transparent_bg leaves out the plate and keeps what the recipe says stays."""

    def card(self, ask: Ask) -> Image.Image:
        """The hover card: exact percent, reset and pace per row, and the guard's lines. It ignores the options."""

    def strip(self, ask: Ask, height: float) -> Image.Image:
        """The taskbar strip's plate alone, for a taskbar ``height`` logical px tall (see strip_size). __init__ centres it
        in the bar and draws it smaller on a bar under 30 px, so a look never sees one."""

    def tray(self, ask: Ask, size: int) -> Image.Image:
        """The tray icon, ``size`` px square, alpha 0 or 255."""


# ── Words ─────────────────────────────────────────────────────────────────────

class Words:
    """The variant's words: catalog keys widget.starbase.<group>.<name>, in capitals in every language. A variant that says
    one in its own way has a key with its id in it, widget.starbase.<variant>.<group>.<name>, and that one wins. ``skin`` is
    the theme whose keys these are: Overseer's skin words its frames with the same names under widget.overseer."""

    def __init__(self, locale: Locale, variant: str, skin: str = "starbase") -> None:
        self.locale = locale
        self.variant = variant
        self.skin = skin
        self._catalog = i18n.app_catalog(locale.language)

    def __call__(self, name: str, /, **values: str) -> str:
        own = f"widget.{self.skin}.{self.variant}.{name}"
        key = own if self._catalog.lookup(own) is not None else f"widget.{self.skin}.{name}"
        return self._catalog.text(key, values)

    def capitals(self, text: str) -> str:
        """Data in the language's capitals: a model's name, a clock."""
        return casing.upper(text, self.locale.language)

    def percent(self, digits: str, tight: bool = True) -> str:
        """A percent as the locale writes it. ``tight``: with no space beside the sign, as in every reading and chip."""
        return formats.percent(digits, self.locale, tight=tight)


# ── What a frame says ─────────────────────────────────────────────────────────

class Figure(NamedTuple):
    """A percent in its parts, for a look that sets them in sizes of their own. ``text`` is all of it. The sign is in
    ``before`` in Turkish ("%13") and in ``after`` elsewhere."""
    before: str
    number: str
    tenth: str                  # ".4" with the locale's decimal sign; "" for none
    after: str

    @property
    def text(self) -> str:
        return self.before + self.number + self.tenth + self.after


@dataclass(frozen=True, slots=True)
class Reading:
    """One limit, as a row says it."""
    key: str
    scoped: bool                        # the weekly limit of one model or surface
    labels: tuple[str, ...]             # its name, the longest first; the shorter ones are for a row with no room
    percent: float | None
    elapsed: float | None               # the share of its window that has gone, 0 to 1: where the pace mark stands. None for none
    severity: str                       # the limit's own: "normal", "warning", "critical"
    level: str                          # as it is drawn: "critical" too for a row the guard holds on
    over: bool                          # the guard holds on it. Never while the link is down: its number is old then
    word: str | None                    # the severity's word, or the cap it reached ("CAP 95%"); None for a normal row
    whole: Figure | None                # the widget's and the strip's percent, rounded half up; None without a reading
    exact: Figure | None                # the hover card's, to a tenth
    share: str | None                   # a scoped limit's share of the week: "50% SHARE"
    reset: str | None                   # "RST 7:39 PM", "RST SAT 4:12 PM"
    reset_day: str | None               # "RST SAT", for a reset on another day; None for one today
    clock: str | None                   # the time alone: "SAT 4:12 PM"
    reset_none: str                     # "RST --"
    pace: str | None                    # "ahead", "on_pace", "behind" or None
    paces: tuple[str, ...]              # the pace in words, the longest first, down to its points; ("PACE --",) for none
    cap: float | None                   # the guard's cap on this limit while it is on and the link is up, else None

    def figure(self, exact: bool) -> Figure | None:
        """The percent of the hover card (``exact``), or of the widget."""
        return self.exact if exact else self.whole

    @property
    def second(self) -> str | None:
        """What stands after the label on the widget: a scoped limit's share, else the reset."""
        return self.share if self.scoped and self.share else self.reset

    def lit(self, cells: int, exact: bool = False) -> int:
        """How many of ``cells`` a gauge lights: none at 0, all of them when the number beside it reads 100, else at least
        one and at most one less than all, so a gauge never looks full beside 98 %."""
        if not self.percent or self.percent <= 0:
            return 0
        if self.full(exact):
            return cells
        return min(cells - 1, max(1, round(self.percent * cells / 100)))

    def full(self, exact: bool = False) -> bool:
        """Whether the number beside the gauge reads 100 % or more."""
        figure = self.figure(exact)
        return figure is not None and (figure.number == "100" and not figure.tenth or (self.percent or 0) > 100)


@dataclass(frozen=True, slots=True)
class View:
    """What a frame says, in the variant's words and the widget's language. Nothing here is drawn or measured yet."""
    variant: str
    status: str                         # "live", "stale", "offline", "paused", "rate_limited", "no_credentials", "loading"
    lamp: str                           # model.LAMP_KINDS: the status as a mark, for the surfaces with no words
    old: bool                           # not live: all that was read turns to off(). Paused is not old
    title: tuple[str, ...]              # "PLAN USAGE", then a shorter form
    word: str                           # the link's word: "ONLINE"
    message: str | None                 # what a widget that is not live tells the user; None when the word says it all
    age: str | None                     # "12 S AGO"; None before the first reading
    age_short: str | None               # "12 S"
    rows: tuple[Reading, ...]           # at least two: the session and the week, then the scoped limits
    windows: tuple[str, str]            # the strip's tags: "5H", "7D"
    armed: bool                         # the usage guard watches its caps
    holding: bool                       # a limit is at its cap
    guard: str                          # "GUARD", the armed mark
    holds: tuple[str, ...]              # "HOLD 2H 14M", "HOLD 2H", "HOLD": the longest first; empty unless holding
    guard_lead: str | None              # "GUARD ARMED" or "GUARD HOLDING"; None while the guard is off
    guard_caps: tuple[str, ...]         # while armed, each cap it watches: "SESSION 95%"
    guard_over: tuple[str, ...]         # while holding, each limit over its cap: "SESSION 96% (CAP 95%)"
    guard_resumes: tuple[str, ...]      # "RESUMES 6:26 PM (IN 2H 14M)", then without the time left; empty when unknown
    ruler: Board | None = field(default=None, compare=False, repr=False)   # a board to measure words on (Look.size)

    @property
    def loading(self) -> bool:
        """The first reading is awaited: not live, in text_dim in the place of stale."""
        return self.lamp == LAMP_LOADING

    def off(self, pal: Palette) -> Color:
        """The tone of all that was read while the link is not live."""
        return pal.text_dim if self.loading else pal.stale

    def tone(self, pal: Palette, reading: Reading) -> Color:
        """The colour of a reading: its severity's, or off() while it is old. A row that was critical when the link went
        down keeps its word and its shape, in off()."""
        return self.off(pal) if self.old else pal.level(reading.level)

    @property
    def tray_level(self) -> str:
        """The severity a tray icon shows, the session's: "" while the link is down or before a reading. No tray icon marks a hold,
        so a limit the guard holds on keeps its own."""
        session = self.rows[0]
        return "" if self.old or session.percent is None else session.severity


def halves(message: str) -> tuple[str, str] | None:
    """A message in its two halves, for a look that breaks a long one: at its dot, which goes, or after its first full
    stop. None for a message that has neither."""
    first, dot, second = message.partition(DOT)
    if dot:
        return first, second
    first, stop, second = message.partition(". ")
    return (first + ".", second) if stop else None


def read(model: WidgetModel, variant: str, ruler: Board | None = None, skin: str = "starbase") -> View:
    """The model in a variant's words (``skin``: whose keys, see Words). Old numbers raise no row: while the link is down the
    guard marks the head alone."""
    words = Words(model.locale, variant, skin)
    guard = model.guard
    holding = guard is not None and guard.holding
    status = model.status.name.lower()
    rows = [_reading(words, model, row) for row in model.rows]
    while len(rows) < 2:                # a model made by hand: the widget and the strip always have both windows
        rows.append(_reading(words, model, Row("", NO_READING, None, None, SEVERITY_NORMAL, None, None, None, None)))
    seconds = guard.resume_seconds if holding and guard is not None else None
    return View(
        variant=variant, status=status, lamp=model.lamp, old=model.stale,
        title=_distinct(words("title.full"), words("title.short")), word=words(f"status.{status}"),
        message=_message(words, model), age=model.age_text,
        age_short=format_age_short(model.age_seconds, model.locale) if model.age_seconds is not None else None,
        rows=tuple(rows), windows=(words("window.session"), words("window.weekly")),
        armed=guard is not None and guard.state == GUARD_ARMED, holding=holding, guard=words("guard.mark"),
        holds=_holds(words, seconds) if holding else (),
        guard_lead=None if guard is None else words("guard.holding" if holding else "guard.armed"),
        guard_caps=_caps(words, guard), guard_over=_over(words, guard), guard_resumes=_resumes(words, guard, seconds),
        ruler=ruler,
    )


def _distinct(*texts: str | None) -> tuple[str, ...]:
    return tuple(dict.fromkeys(text for text in texts if text))


def _finite(value: float | None) -> float | None:
    return value if value is not None and math.isfinite(value) else None


def _digits(value: float) -> str:
    """A cap as people write it: 95, not 95.0."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def _figure(words: Words, percent: float | None, exact: bool) -> Figure | None:
    if percent is None:
        return None
    text = f"{max(0.0, percent):.1f}".removesuffix(".0") if exact else str(max(0, int(percent + 0.5)))
    before, number, after = formats.percent_parts(text, words.locale, tight=True)
    cut = len(number) - 2 if "." in text else len(number)       # the decimal sign is the locale's: "99,4"
    return Figure(before, number[:cut], number[cut:], after)


def _reading(words: Words, model: WidgetModel, row: Row) -> Reading:
    percent, elapsed = _finite(row.percent), _finite(row.time_fraction)
    guard = model.guard
    over = (not model.stale and guard is not None and guard.holding and row.key in guard.over_keys and percent is not None)
    scoped = row.key.startswith("scoped:")
    cap = guard.caps.get(row.key) if guard is not None else None
    if over:
        word = words("cap.tag", percent=words.percent(_digits(cap))) if cap is not None else words("guard.hold")
    else:
        word = words(f"severity.{row.severity}") if row.severity != SEVERITY_NORMAL else None
    clock = words.capitals(row.resets_text) if row.resets_text else None
    day = (words.capitals(formats.weekday(row.resets_weekday, model.locale)).rstrip(".,")
           if row.resets_weekday is not None and row.resets_same_day is False else None)
    return Reading(
        key=row.key, scoped=scoped, labels=_labels(words, row.kind, row.scope_name, words.capitals(row.label), scoped),
        percent=percent, elapsed=None if percent is None or elapsed is None else min(1.0, max(0.0, elapsed)), severity=row.severity,
        level=SEVERITY_CRITICAL if over else row.severity, over=over, word=word, whole=_figure(words, percent, False),
        exact=_figure(words, percent, True),
        share=(words("share.of", percent=words.percent(str(round(row.share_pct)), tight=False))
               if scoped and row.share_pct is not None else None),
        reset=words("resets.at", clock=clock) if clock else None, reset_day=words("resets.at", clock=day) if day else None,
        clock=clock, reset_none=words("resets.none"), pace=row.pace, paces=_paces(words, row, percent, elapsed),
        cap=float(cap) if cap is not None and not model.stale else None,
    )


_NAMED = ("session", "weekly_all", "weekly_scoped")


def _labels(words: Words, kind: str | None, scope: str | None, label: str, scoped: bool) -> tuple[str, ...]:
    """A limit's name, worded from its kind, the longest form first. A kind with no words is named from its code, and a row
    or a limit with no kind by its own label."""
    if kind == "session":
        return (words("limit.session"),)
    if kind == "weekly_all":
        return (words("limit.weekly"),)
    if kind == "weekly_scoped":
        name = words.capitals(scope.strip()) if scope and scope.strip() else ""
        if not name:
            return _distinct(words("limit.scoped_unnamed"), words("limit.scoped_unnamed_short"))
        return _distinct(words("limit.scoped", name=name), words("limit.scoped_short", name=name), name)
    if kind:
        return _distinct(*unknown_kind_names(kind)) if scoped else (unknown_kind_names(kind)[0],)
    return (label.strip() or NO_READING,)


def _paces(words: Words, row: Row, percent: float | None, elapsed: float | None) -> tuple[str, ...]:
    """The pace in words, then shorter. Its points are signed with a real minus, as wide as the plus."""
    delta = pace_delta(percent, elapsed)
    if delta is None or row.pace is None:
        return (words("pace.none"),)
    points = round(delta)
    signed = f"{'+' if points > 0 else '−' if points < 0 else ''}{abs(points)}"
    if row.pace == "on_pace":
        return _distinct(words("pace.on", points=signed), words("pace.points", points=signed))
    return _distinct(words(f"pace.{row.pace}", points=signed), words(f"pace.{row.pace}_short", points=signed),
                     words("pace.points", points=signed))


def _message(words: Words, model: WidgetModel) -> str | None:
    name = {"stale": model.stale_reason or "expired", "no_credentials": "no_login",
            "offline": "offline"}.get(model.status.name.lower())
    if name is None:
        return None
    return words(f"message.{name}", product=words.capitals(PRODUCT), command=LOGIN_COMMAND)


def _holds(words: Words, seconds: int | None) -> tuple[str, ...]:
    """"HOLD 2H 14M", with the first unit alone, then the bare word. Only the bare word when no resume time is known."""
    bare = words("guard.hold")
    if seconds is None:
        return (bare,)
    units = countdown_units(seconds)
    first = None
    if len(units) > 1:
        count, unit = units[0]
        first = format_countdown(count * {"d": 86400, "h": 3600, "m": 60}[unit], words.locale)
    return _distinct(words("guard.hold_for", countdown=format_countdown(seconds, words.locale)),
                     words("guard.hold_for", countdown=first) if first else None, bare)


def _guard_name(words: Words, guard: GuardMark, key: str) -> str:
    """A limit the guard watches, named as its row is. A kind with no words, and a limit the reading no longer carries,
    keep the guard's own label."""
    kind = guard.kinds.get(key)
    label = words.capitals(guard.labels.get(key, key))
    return _labels(words, kind if kind in _NAMED else None, guard.scope_names.get(key), label, False)[0]


def _caps(words: Words, guard: GuardMark | None) -> tuple[str, ...]:
    if guard is None or guard.holding:
        return ()
    return tuple(words("guard.limit", name=_guard_name(words, guard, key), percent=words.percent(_digits(cap), tight=False))
                 for key, cap in guard.caps.items())


def _over(words: Words, guard: GuardMark | None) -> tuple[str, ...]:
    if guard is None or not guard.holding:
        return ()
    found = []
    for key in guard.over_keys:
        name, reading, cap = _guard_name(words, guard, key), guard.readings.get(key), guard.caps.get(key)
        if reading is not None:
            digits = str(max(0, int(reading + 0.5)))
            name = words("guard.limit", name=name, percent=words.percent(digits, tight=False))
        if cap is not None:
            name += " " + words("guard.cap", percent=words.percent(_digits(cap), tight=False))
        found.append(name)
    return tuple(found)


def _resumes(words: Words, guard: GuardMark | None, seconds: int | None) -> tuple[str, ...]:
    if guard is None or seconds is None or not guard.resume_clock:
        return ()
    clock = words.capitals(guard.resume_clock)
    return (words("guard.resumes_in", clock=clock, countdown=format_countdown(seconds, words.locale)),
            words("guard.resumes", clock=clock))


# ── Colours ───────────────────────────────────────────────────────────────────

class Palette:
    """A variant's colours by the names the theme file gives them: the sixteen roles (bg, surface, border, text, accent, ok,
    warn, alert, track, stale ...) and the variant's own tokens (ink, chrome_4, key_deep, spine_mid ...). A name the variant
    does not have is an error, so a look cannot draw in a colour that is not its own."""

    def __init__(self, colors: Mapping[str, Color], name: str = "") -> None:
        self._colors = dict(colors)
        self._name = name

    @classmethod
    def of(cls, theme: Any, variant: Any) -> Palette:
        extras = getattr(theme, "extras", None) or {}
        tokens = {**(extras.get("variant_tokens") or {}).get(variant.id, {}), **(getattr(variant, "extras", None) or {}),
                  **variant.colors}
        colors = {name: parse_color(value) for name, value in tokens.items()
                  if isinstance(value, str) and value.startswith("#")}
        return cls(colors, variant.id)

    def __getattr__(self, name: str) -> Color:
        if not name.startswith("_"):
            try:
                return self._colors[name]
            except KeyError:
                raise AttributeError(f"the variant {self._name!r} has no colour {name!r}") from None
        raise AttributeError(name)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Palette) and other._colors == self._colors

    def level(self, level: str) -> Color:
        """The colour of a severity: ok, warn or alert."""
        return {SEVERITY_WARNING: self.warn, SEVERITY_CRITICAL: self.alert}.get(level, self.ok)


# ── Letters ───────────────────────────────────────────────────────────────────

class Type(NamedTuple):
    """How a run is set: the weight, the size in logical px and the letter-spacing in em, which follows every letter, the
    last one too. ``cells``: each digit centred in a cell as wide as the widest, so a number does not move as it changes."""
    weight: int
    size: float
    tracking: float = 0.0
    cells: bool = False

    def at(self, size: float | None = None, tracking: float | None = None) -> Type:
        """The same type smaller, or tighter."""
        return self._replace(size=self.size if size is None else size,
                             tracking=self.tracking if tracking is None else tracking)

    def steps(self, tracking: float = 0.0, size: float = 10) -> tuple[Type, ...]:
        """The type, then drawn close, then smaller as well: what Board.fit tries in turn."""
        return self, self.at(tracking=tracking), self.at(size, tracking)


WEIGHTS = (500, 600, 700, 800)          # every weight the four looks set text in
_EM = 2048.0                            # a size where hinting rounds nothing away
_SS = 4                                 # letters are drawn this many times larger, then averaged: no hinting shows
_DIGITS = "0123456789"


_FACES: dict[tuple[str, str], dict[int, engine.Face]] = {}


def faces_of(theme: Any, variant: Any) -> dict[int, engine.Face]:
    """The variant's typeface at each of WEIGHTS, found once."""
    key = (theme.id, variant.id)
    if key not in _FACES:
        _FACES[key] = variant_faces(theme, variant, {weight: ("body", weight) for weight in WEIGHTS})
    return _FACES[key]


@functools.lru_cache(maxsize=4096)
def _letter(face: engine.Face, ch: str) -> tuple[engine.Face, float, float, float]:
    """(the face that draws ``ch``, its advance, its ink's top over the baseline, its ink's foot under it), in em."""
    index = engine.face_index(face.path, face.donors, ch)
    if index:
        donor = face.donors[index - 1]
        face = engine.Face(donor.path, donor.axes)
    font = engine.load_font(face.path, _EM, face.axes)
    box = font.getbbox(ch, anchor="ls")
    return face, font.getlength(ch) / _EM, -box[1] / _EM, box[3] / _EM


@functools.lru_cache(maxsize=64)
def _cell(face: engine.Face) -> float:
    return max(_letter(face, digit)[1] for digit in _DIGITS)


@functools.lru_cache(maxsize=4096)
def _advances(face: engine.Face, text: str, cells: bool) -> tuple[tuple[float, float], ...]:
    """(the room before the letter in its cell, the cell's width) of each letter, in em."""
    found = []
    for ch in text:
        own = _letter(face, ch)[1]
        cell = _cell(face) if cells and ch in _DIGITS else own
        found.append(((cell - own) / 2, cell))
    return tuple(found)


@functools.lru_cache(maxsize=2048)
def _run(face: engine.Face, size: float, text: str, tracking: float, cells: bool, phase: int, gamma: float
         ) -> tuple[Image.Image, int, int] | None:
    """One run's coverage at ``size`` device px, starting ``phase`` quarters of a px into its first column: (mask, its left
    from that column, its top from the baseline), cut to its ink. None for a run with none. Advances are the face's true
    ones, so a run is as wide at every scale."""
    big = size * _SS
    widths = _advances(face, text, cells)
    reach = math.ceil(size)                     # more than any letter leaves its cell or its line
    wide = math.ceil(sum(width for _lead, width in widths) * size + tracking * size * len(text)) + 2 * reach + 1
    mask = Image.new("L", (wide * _SS, 3 * reach * _SS), 0)
    draw = ImageDraw.Draw(mask)
    pen, base = float(reach * _SS + phase), 2 * reach * _SS
    for ch, (lead, width) in zip(text, widths):
        drawn_by = _letter(face, ch)[0]
        draw.text((pen + lead * big, base), ch, font=engine.load_face(drawn_by, round(big, 3)), fill=255, anchor="ls")
        pen += (width + tracking) * big
    mask = mask.reduce(_SS)
    box = mask.getbbox()
    if box is None:
        return None
    return mask.crop(box).point(_coverage(gamma)), box[0] - reach, box[1] - 2 * reach


@functools.lru_cache(maxsize=64)
def _coverage(gamma: float) -> list[int]:
    return [round(255 * (value / 255) ** gamma) for value in range(256)]


def _gamma(color: Color) -> float:
    """The browser draws light words heavier than plain coverage does, and black ones a touch lighter. Measured on the
    mockups; Gates' text takes the same curve."""
    light = (0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]) / 255
    return round(1.05 - 0.62 * light, 2)


# ── Shapes ────────────────────────────────────────────────────────────────────

_SMOOTH = 8                             # slants and curves are drawn this many times larger


@functools.lru_cache(maxsize=256)
def _corner(radius: float) -> Image.Image:
    """The top left quarter of a disc of ``radius`` device px, as coverage."""
    side = max(1, math.ceil(radius - 1e-6))
    big = Image.new("L", (side * _SMOOTH, side * _SMOOTH), 0)
    reach = 2 * radius * _SMOOTH - 1
    ImageDraw.Draw(big).ellipse((0, 0, reach, reach), fill=255)
    return big.reduce(_SMOOTH)


@functools.lru_cache(maxsize=512)
def _block(width: int, height: int, radii: tuple[float, float, float, float]) -> Image.Image:
    """A box's coverage with each corner round on its own: (top left, top right, bottom right, bottom left) in device px.
    Pillow's rounded_rectangle cannot: it shrinks a radius of more than half the box."""
    mask = Image.new("L", (width, height), 255)
    for index, radius in enumerate(radii):
        if radius <= 0:
            continue
        tile = _corner(round(radius, 3))
        right, low = index in (1, 2), index in (2, 3)
        if right:
            tile = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if low:
            tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        x, y = width - tile.width if right else 0, height - tile.height if low else 0
        part = ImageChops.darker(mask.crop((x, y, x + tile.width, y + tile.height)), tile)
        mask.paste(part, (x, y))
    return mask


@functools.lru_cache(maxsize=512)
def _polygons(shapes: tuple[tuple[Point, ...], ...], width: int, height: int) -> Image.Image:
    """The shapes' coverage, laid together before it is smoothed. Each is drawn in a box of its own whole px: Pillow's fill takes
    the far edge's small px in and drops fractions, so away from the box's corner an edge on a whole px would reach one small px
    over it, which shows as a faint row."""
    big = Image.new("L", (width * _SMOOTH, height * _SMOOTH), 0)
    for points in shapes:
        left, top = math.floor(min(x for x, _y in points)), math.floor(min(y for _x, y in points))
        right, foot = math.ceil(max(x for x, _y in points)), math.ceil(max(y for _x, y in points))
        alone = len(shapes) == 1
        own = big if alone else Image.new("L", (max(1, right - left) * _SMOOTH, max(1, foot - top) * _SMOOTH), 0)
        ImageDraw.Draw(own).polygon([((x - left) * _SMOOTH - 0.5, (y - top) * _SMOOTH - 0.5) for x, y in points], fill=255)
        if not alone:
            big.paste(255, (left * _SMOOTH, top * _SMOOTH), own)
    return big.reduce(_SMOOTH)


@functools.lru_cache(maxsize=256)
def _disc(radius: float, dx: float, dy: float, side: int) -> Image.Image:
    big = Image.new("L", (side * _SMOOTH, side * _SMOOTH), 0)
    ImageDraw.Draw(big).ellipse(((dx - radius) * _SMOOTH, (dy - radius) * _SMOOTH, (dx + radius) * _SMOOTH - 1,
                                 (dy + radius) * _SMOOTH - 1), fill=255)
    return big.reduce(_SMOOTH)


Radii = float | tuple[float, float, float, float]


class Board:
    """A picture drawn in logical px. Everything level or upright lands on whole device px: ``edge(v)`` is where, half up, and
    both edges of a part are rounded, never its width. A colour of None clears: the taskbar or the desktop shows there.

    The parts by what they are for: block and polygon fill a shape, mirrored a shape and its other half, rule draws a line, cells
    a gauge, disc a round mark, and trim gives the finished picture its outline. The frame check (tests/frame_layout.py) holds
    every word to one flat colour under it.
    """

    def __init__(self, width: float, height: float, scale: float, faces: Mapping[int, engine.Face]) -> None:
        self.width, self.height = float(width), float(height)
        self.k = float(scale)
        self.faces = faces
        self.image = Image.new("RGBA", (max(1, self.edge(width)), max(1, self.edge(height))), engine.TRANSPARENT)

    # Measuring

    def edge(self, value: float) -> int:
        """A logical px on the device's grid, half up. The sliver keeps 107.49999 from a sum of fractions at 107.5."""
        return math.floor(value * self.k + 0.5 + 1e-6)

    def snap(self, value: float) -> float:
        """``value`` moved to the device px edge() gives it, still in logical px."""
        return self.edge(value) / self.k

    def hair(self, value: float = 1.0) -> float:
        """A gap's or a line's thickness in logical px: rounded, and never under one device px."""
        return max(1, self.edge(value)) / self.k

    def width_of(self, text: str, type_: Type) -> float:
        """A run's width in logical px, the spacing after its last letter included."""
        text = engine.drawn(text)
        face = self._face(type_)
        return (sum(width for _lead, width in _advances(face, text, type_.cells)) + type_.tracking * len(text)) * type_.size

    def ink(self, text: str, type_: Type) -> tuple[float, float]:
        """(how far a run's ink reaches over its baseline, how far under it), in logical px: more than a capital's for É,
        İ and Ğ, and under the line for Ç and Ş."""
        face = self._face(type_)
        letters = [_letter(face, ch) for ch in engine.drawn(text) if ch.strip() and not ch.isspace()]
        if not letters:
            return 0.0, 0.0
        return max(top for _f, _w, top, _foot in letters) * type_.size, max(foot for _f, _w, _t, foot in letters) * type_.size

    # Fitting

    def fits(self, text: str, type_: Type, room: float) -> bool:
        return self.width_of(text, type_) <= room + 1e-6

    def fit(self, room: float, texts: Sequence[str], types: Sequence[Type]) -> tuple[str, Type]:
        """The first of ``texts`` that fits ``room`` in the first of ``types``; then the next type, for every text. The last
        of both, cut, when nothing fits."""
        for type_ in types:
            for text in texts:
                if self.fits(text, type_, room):
                    return text, type_
        return self.cut(texts[-1], types[-1], room), types[-1]

    def cut(self, text: str, type_: Type, room: float) -> str:
        """``text`` ended with "…" to fit ``room``, one letter at least."""
        if self.fits(text, type_, room):
            return text
        kept = text
        while len(kept) > 1 and not self.fits(kept.rstrip() + ELLIPSIS, type_, room):
            kept = kept[:-1]
        return kept.rstrip() + ELLIPSIS

    def centred(self, top: float, foot: float, *lines: tuple[str, Type], step: float = 0.0) -> float:
        """The baseline of the first of ``lines`` (each ``step`` under the one before) that stands their capitals and figures, as
        one block, in the middle of the room from ``top`` to ``foot`` as the board draws it: half a device px from it at most,
        at every scale (a tie goes down, as edge rounds). A mark, a sign or a tail does not count (CAPITALS), so a word stands
        where its plain capitals put it, and seat then keeps its marks in the room."""
        up, _foot = self.capitals(*lines[0])
        _top, down = self.capitals(*lines[-1])
        middle = (self.edge(top) + self.edge(foot)) / 2
        ideal = middle + (up - down - (len(lines) - 1) * step) * self.k / 2
        return math.floor(ideal + 0.5 + 1e-6) / self.k

    def across(self, text: str, type_: Type, baseline: float, left: float, right: float, middle: float = 0.0,
               lean: float = 0.0) -> float:
        """Where a run starts (text()'s ``x``) so that its ink stands in the middle of the room from ``left`` to ``right``, row by
        row over its capitals' height: the room's sides lean ``lean`` px right for each px up from ``middle`` (a slanted key's,
        whose ``left`` and ``right`` are its edges at that height), and an italic face's letters lean too. It reads the run's
        own ink as the board draws it, so it holds for any word in any language, at every scale: an advance would put the ink
        where its letters leave it, which differs from word to word."""
        text = engine.drawn(text)
        run = _run(self._face(type_), round(type_.size * self.k, 3), text, round(type_.tracking, 5), type_.cells, 0, 1.0)
        if run is None:
            return (left + right - self.width_of(text, type_)) / 2
        mask, ink_left, ink_top = run
        up, down = self.capitals(text, type_)
        base = self.edge(baseline)
        coverage, wide, starts = mask.tobytes(), mask.width, []
        for row in range(max(math.ceil(base - up * self.k - 1e-6), base + ink_top),
                         min(math.floor(base + down * self.k + 1e-6), base + ink_top + mask.height)):
            line = coverage[(row - base - ink_top) * wide:(row - base - ink_top + 1) * wide]
            lit = [index for index, value in enumerate(line) if value]
            if not lit:
                continue
            # The middle of the ink's two ends on this row (to the fraction of a px each edge covers), from where the run starts,
            # against the room's middle on the same row
            ink = ink_left + (lit[0] + 1 - line[lit[0]] / 255 + lit[-1] + line[lit[-1]] / 255) / 2
            starts.append((left + right) * self.k / 2 + lean * (middle * self.k - row - 0.5) - ink)
        if not starts:
            return (left + right - self.width_of(text, type_)) / 2
        return sum(starts) / len(starts) / self.k

    def capitals(self, text: str, type_: Type) -> tuple[float, float]:
        """(how far a run's plain capitals and figures reach over its baseline, how far under it), in logical px; an H's for a run
        that has none, as "--"."""
        face = self._face(type_)
        letters = [_letter(face, plain) for ch in engine.drawn(text) if (plain := capital(ch))] or [_letter(face, "H")]
        return max(top for _f, _w, top, _foot in letters) * type_.size, max(foot for _f, _w, _t, foot in letters) * type_.size

    def seat(self, text: str, type_: Type, baseline: float, top: float, foot: float) -> tuple[Type, float]:
        """(the type, the baseline) that keep the run's ink between ``top`` and ``foot``, as of a block it stands in. The
        baseline moves the least it must: Ş and Ç go up, É and İ down, and plain capitals stay. A run with marks on both sides,
        too tall for the room (tall), takes a smaller type first, down to SMALLEST px."""
        while self.tall(text, type_, top, foot) and type_.size > SMALLEST:
            type_ = type_.at(max(SMALLEST, type_.size - 1))
        return type_, self._seat_rows(*self._rows(text, type_), baseline, top, foot)

    def seat_line(self, runs: Sequence[tuple[str, Type]], baseline: float, top: float, foot: float) -> float | None:
        """The baseline that keeps the ink of several runs on one line between ``top`` and ``foot``, moved the least it must
        (seat); None when together they are taller than the room."""
        reach = [self._rows(text, type_) for text, type_ in runs if text]
        up, down = max((each[0] for each in reach), default=0), max((each[1] for each in reach), default=0)
        if up + down > self.edge(foot) - self.edge(top):
            return None
        return self._seat_rows(up, down, baseline, top, foot)

    def _seat_rows(self, up: int, down: int, baseline: float, top: float, foot: float) -> float:
        return min(max(self.edge(baseline), self.edge(top) + up), self.edge(foot) - down) / self.k

    def tall(self, text: str, type_: Type, top: float, foot: float) -> bool:
        """Whether the run's ink is taller than the room between ``top`` and ``foot``."""
        return sum(self._rows(text, type_)) > self.edge(foot) - self.edge(top)

    def _rows(self, text: str, type_: Type) -> tuple[int, int]:
        """The whole device px a run's ink takes over its baseline and under it."""
        up, down = self.ink(text, type_)
        return max(0, math.ceil(up * self.k - SOFT)), max(0, math.ceil(down * self.k - SOFT))

    # Drawing

    def block(self, x0: float, y0: float, x1: float, y1: float, color: Color | None, radii: Radii = 0.0) -> None:
        """A filled box. ``radii`` rounds its corners: one for all four, or (top left, top right, bottom right, bottom
        left)."""
        self._box(x0, y0, x1, y1, color, radii)

    def rule(self, x0: float, y0: float, x1: float, y1: float, color: Color | None) -> None:
        """A line, or a mark as thin as one."""
        self._box(x0, y0, x1, y1, color, 0.0)

    def cells(self, boxes: Sequence[tuple[float, float, float, float]], lit: int, on: Color, rest: Color) -> None:
        """A gauge of boxes, the first ``lit`` of them in ``on``."""
        for index, box in enumerate(boxes):
            self._box(*box, on if index < lit else rest, 0.0)

    def polygon(self, points: Sequence[Point], color: Color | None) -> None:
        """A shape with slanted sides, smoothed."""
        self.polygons([points], color)

    def polygons(self, shapes: Sequence[Sequence[Point]], color: Color | None) -> None:
        """Several shapes in one colour, as one: no seam where they touch."""
        if not shapes:
            return
        mask, x, y = self._polygon_mask(shapes)
        self._lay(mask, x, y, color)

    def mirrored(self, shapes: Sequence[Sequence[Point]], color: Color | None, left: float, right: float) -> None:
        """The shapes, and their mirror image in the box from ``left`` to ``right``. It is the same picture turned over, so both
        are alike to the px; drawn from turned points, each side would be smoothed a little differently."""
        mask, x, y = self._polygon_mask(shapes)
        self._lay(mask, x, y, color)
        self._lay(mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT), self.edge(left) + self.edge(right) - x - mask.width, y, color)

    def disc(self, cx: float, cy: float, radius: float, color: Color | None) -> None:
        x, y = math.floor((cx - radius) * self.k), math.floor((cy - radius) * self.k)
        side = math.ceil(2 * radius * self.k) + 2
        self._lay(_disc(round(radius * self.k, 3), round(cx * self.k - x, 3), round(cy * self.k - y, 3), side), x, y, color)

    def text(self, text: str, x: float, baseline: float, type_: Type, color: Color, align: str = "left") -> float:
        """A run of words on ``baseline``, which lands on a whole px. ``align``: "left", "right" (``x`` is the right edge,
        the spacing after the last letter included) or "centre". Gives back its width in logical px."""
        text = engine.drawn(text)
        width = self.width_of(text, type_)
        start = (x - (width if align == "right" else width / 2 if align == "centre" else 0.0)) * self.k
        quarters = math.floor(start * _SS + 0.5)
        column, phase = divmod(quarters, _SS)
        run = _run(self._face(type_), round(type_.size * self.k, 3), text, round(type_.tracking, 5), type_.cells, phase,
                   _gamma(color))
        if run is not None:
            mask, left, top = run
            self._lay(mask, column + left, self.edge(baseline) + top, color)
        return width

    def seated(self, text: str, x: float, baseline: float, type_: Type, color: Color, top: float, foot: float,
               align: str = "left") -> None:
        """A run in the room between ``top`` and ``foot``: an É or a Ş in it moves it the least it must (seat)."""
        type_, baseline = self.seat(text, type_, baseline, top, foot)
        self.text(text, x, baseline, type_, color, align)

    def trim(self, x0: float, y0: float, x1: float, y1: float, radii: Radii) -> None:
        """The finished picture's outline: all outside this box goes, its corners smoothed. Draw the parts square where they
        meet the outline, then cut: a corner smoothed twice leaves a dark line on a light desktop."""
        left, top, right, bottom = self.edge(x0), self.edge(y0), self.edge(x1), self.edge(y1)
        self._keep(_block(right - left, bottom - top, self._radii(radii)), left, top)

    def trim_shape(self, points: Sequence[Point]) -> None:
        """The finished picture's outline as a polygon (see trim)."""
        self._keep(*self._polygon_mask([points]))

    # Within

    def _face(self, type_: Type) -> engine.Face:
        return self.faces[type_.weight]

    def _radii(self, radii: Radii) -> tuple[float, float, float, float]:
        each = radii if isinstance(radii, tuple) else (radii,) * 4
        return tuple(round(radius * self.k, 3) for radius in each)      # type: ignore[return-value]

    def _box(self, x0: float, y0: float, x1: float, y1: float, color: Color | None, radii: Radii) -> None:
        left, top, right, bottom = self.edge(x0), self.edge(y0), self.edge(x1), self.edge(y1)
        if right <= left or bottom <= top:
            return
        if not any(self._radii(radii)) and (color is None or color[3] == 255):
            self.image.paste(color or engine.TRANSPARENT, (left, top, right, bottom))
            return
        self._lay(_block(right - left, bottom - top, self._radii(radii)), left, top, color)

    def _polygon_mask(self, shapes: Sequence[Sequence[Point]]) -> tuple[Image.Image, int, int]:
        # Rounded, so a corner on a whole px is 27 and never 26.999999, which would put the shape's box a px to the left
        points = [[(round(x * self.k, 4), round(y * self.k, 4)) for x, y in shape] for shape in shapes]
        xs = [x for shape in points for x, _y in shape]
        ys = [y for shape in points for _x, y in shape]
        left, top = math.floor(min(xs)), math.floor(min(ys))
        width, height = max(1, math.ceil(max(xs)) - left), max(1, math.ceil(max(ys)) - top)
        key = tuple(tuple((round(x - left, 3), round(y - top, 3)) for x, y in shape) for shape in points)
        return _polygons(key, width, height), left, top

    def _lay(self, mask: Image.Image, x: int, y: int, color: Color | None) -> None:
        """``color`` through ``mask`` at device px (x, y); None takes the picture away there."""
        left, top = max(0, x), max(0, y)
        right, bottom = min(self.image.width, x + mask.width), min(self.image.height, y + mask.height)
        if right <= left or bottom <= top:
            return
        if (left, top, right, bottom) != (x, y, x + mask.width, y + mask.height):
            mask = mask.crop((left - x, top - y, right - x, bottom - y))
        if color is None:
            region = self.image.crop((left, top, right, bottom))
            region.putalpha(ImageChops.subtract(region.getchannel("A"), mask))
            self.image.paste(region, (left, top))
            return
        if color[3] < 255:
            mask = mask.point([(value * color[3] + 127) // 255 for value in range(256)])
        layer = Image.new("RGBA", mask.size, color[:3] + (0,))
        layer.putalpha(mask)
        self.image.alpha_composite(layer, (left, top))

    def _keep(self, mask: Image.Image, x: int, y: int) -> None:
        whole = Image.new("L", self.image.size, 0)
        whole.paste(mask, (x, y))
        self.image.putalpha(ImageChops.multiply(self.image.getchannel("A"), whole))


SOFT = 0.1                      # device px of a letter's soft edge that may pass a block's: it does not show
SMALLEST = 9                    # logical px: no word is set smaller
CAPITALS = frozenset("ABCDEFGHIKLMNOPRSTUVWXYZ0123456789")      # what a word is centred by: Q and J reach under the line


def capital(ch: str) -> str | None:
    """The plain capital or figure ``ch`` is, its mark aside (É is E, Ş is S), or None for a sign, a stop or a small letter."""
    plain = unicodedata.normalize("NFD", ch)[:1]
    return plain if plain in CAPITALS else None


# ── The Ask ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Ask:
    """One picture to draw: what it says, in which colours and letters, at which scale, with which options."""
    view: View
    pal: Palette
    faces: Mapping[int, engine.Face]
    scale: float
    opts: RenderOptions = RenderOptions()
    lift: float = 0.0                   # how much brighter the frame is while the pointer is on it (HOVER_LIFTS)

    @property
    def clear(self) -> bool:
        """The plate is left out (transparent_bg)."""
        return self.opts.transparent_bg

    def board(self, width: float, height: float) -> Board:
        return Board(width, height, self.scale, self.faces)

    def now(self, color: Color) -> Color:
        """``color``, or the tone of all that was read while the link is down."""
        return self.view.off(self.pal) if self.view.old else color

    def lit(self, color: Color) -> Color:
        """The colour of the part that answers the pointer: the title block, the red frame, the outline, the wall."""
        return mix(color, self.pal.text_bright, self.lift) if self.lift else color


# The pointer response of the four looks (recipe 3.8): the frame brightens in two steps and stays so while the pointer does.
HOVER_LIFTS = (0.18, 0.35)
HOVER_STEP_MS = 60


# ── Small tools ───────────────────────────────────────────────────────────────

def strip_size(height: float) -> int:
    """Which of STRIP_SIZES a taskbar of ``height`` logical px takes: 36 for 36 and up, 32, or 30."""
    return next((size for size in STRIP_SIZES if height >= size - 1e-6), STRIP_SIZES[-1])


def tray_art(size: int, drawn: Sequence[int] = (16, 20, 24, 32)) -> tuple[int, float]:
    """(which drawn size an icon takes its numbers from, how many times larger they are). An icon is never scaled: between
    two drawn sizes it takes the smaller one's numbers as they are, and one over 32 px a whole or half multiple's."""
    if size < TRAY_MIN:
        raise ValueError(f"tray icon size must be at least {TRAY_MIN} px, not {size}")
    if size < drawn[0]:
        return drawn[0], size / drawn[0]
    base = max(each for each in drawn if each <= size)
    return base, max(1.0, size / base) if base == drawn[-1] else 1.0


def rising(rows: int, percent: float | None) -> int:
    """How many of a tray gauge's rows are lit from the foot: at least one for any usage, all of them at 100 %."""
    if percent is None or percent <= 0:
        return 0
    return max(1, round(rows * min(percent, 100.0) / 100))


__all__ = [
    "Ask", "Board", "CAPITALS", "DOT", "ELLIPSIS", "Figure", "HOVER_LIFTS", "HOVER_STEP_MS", "Look", "NO_READING", "Palette",
    "Radii", "Reading", "SMALLEST", "STRIP_SIZES", "TRAY_MIN", "Type", "View", "WEIGHTS", "Words", "capital", "faces_of", "halves",
    "read", "rising", "strip_size", "tray_art",
]

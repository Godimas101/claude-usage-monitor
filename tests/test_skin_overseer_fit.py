"""Overseer's fits (#79): what gives way where a language's words are longer than English's, by design/mockups/overseer/
DESIGN_NOTES.md 3.11. The look gives way by its helpers (look.message_lines, the row's plate and reset, the band's LINK value and
the thumb beside it, the guard's hold, the hover card's pace line and guard lines), read here step by step with made-up words;
then its frames are held to it in the four languages and the pseudo-locale: the link's word and a hold never go, nothing is cut
that a sample says, every percent stays, and no state, alone or with another, puts a word on an edge, on a mark or on another
word (frame_layout). English takes none of the steps but the one 3.11 gives it, NO LINK in the strip's slot at 10 px. The
thumb in each language's LINK cell and the hold's plate are held in tests/test_skin_overseer.py, the strip's slot words and the
plate's width per language in tests/test_skin_overseer_strip.py. As Starbase's are in tests/test_skin_starbase_fit.py."""
from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest

import frame_layout
import overseer_boxes
import starbase_looks
from usage_monitor import i18n
from usage_monitor.render import dump
from usage_monitor.render.skins import get_skin
from usage_monitor.render.skins import overseer as overseer_skin
from usage_monitor.render.skins.overseer import look, strip
from usage_monitor.render.skins.overseer.words import Says, read
from usage_monitor.render.skins.starbase import common
from usage_monitor.render.skins.starbase.common import Board

THEME = dump.load_theme_objects()["overseer"]
SKIN = get_skin("overseer")
VARIANT = THEME.variant("pip")                  # the five draw alike: one look in five colours
LANGUAGES = ("en", "fr", "es", "tr", i18n.PSEUDO)
STATES = dump.DUMP_STATE_NAMES
STATUSES = ("normal3", "stale3", "offline3", "paused3", "rate_limited3", "no_credentials", "loading")
P600, P700 = look.P600, look.P700
replace = dataclasses.replace


def model(state: str, language: str = "en") -> Any:
    return dump.sample_model(state) if language == "en" else dump.sample_model(state, locale=i18n.dev_locale(language))


def guarded(state: str, mark: str, language: str = "en") -> Any:
    """A sample state with the guard off, armed, or holding on the session: a guard and a link status are two facts."""
    base = model(state, language)
    if mark == "off":
        return replace(base, guard=None)
    return replace(base, guard=model("guard_armed" if mark == "armed" else "guard_hold_session", language).guard)


def ruler() -> Board:
    return Board(1, 1, 1.0, look.faces_of(THEME, VARIANT))


def says_of(shown: Any) -> Says:
    return read(shown, VARIANT.id, ruler())


def asked(shown: Any, **view: Any) -> look.Ask:
    """What the skin asks the look to draw for ``shown``, its view's words changed by ``view``: a made-up word in a real frame."""
    ask = overseer_skin._ask(shown, THEME, VARIANT, 1.0, None)
    return replace(ask, says=replace(ask.says, view=replace(ask.says.view, **view))) if view else ask


def words(draw: Callable[[], Any]) -> list[str]:
    return starbase_looks.words(draw)


@contextmanager
def thumbs() -> Iterator[list[Any]]:
    """Every thumb a frame draws: the one mark of two shapes (its cuff and its fist)."""
    seen: list[Any] = []
    real = Board.polygons

    def spy(self: Any, shapes: Any, color: Any) -> None:
        if len(shapes) == 2:
            seen.append(shapes)
        real(self, shapes, color)

    Board.polygons = spy  # type: ignore[method-assign]
    try:
        yield seen
    finally:
        Board.polygons = real  # type: ignore[method-assign]


def lengths(make: Callable[[str], Any], longest: int = 40, letter: str = "Q") -> list[Any]:
    """What a helper gives as one of its words grows a letter at a time (Q: no word of the frames starts with it)."""
    return [make(letter * count) for count in range(2, longest)]


def first(steps: list[Any], test: Callable[[Any], bool]) -> int:
    """The first step that ``test`` holds for, or one past the last."""
    return next((index for index, step in enumerate(steps) if test(step)), len(steps))


# ── In every language ─────────────────────────────────────────────────────────

def crossed(language: str) -> dict[str, Any]:
    """Two states at once, which the samples draw one by one: each link status with the guard armed and holding, a row at 100 %
    over its cap, four rows with tenths."""
    found = {f"{state}+{mark}": guarded(state, mark, language) for state in STATUSES for mark in ("armed", "holding")}
    held = model("guard_hold_weekly", language)
    found["full+holding"] = replace(held, rows=[replace(row, percent=100.0) for row in held.rows])
    base = model("normal3", language)
    found["four_rows+tenths"] = replace(base, rows=[*(replace(row, percent=99.94) for row in base.rows),
                                                    replace(base.rows[2], key="scoped:other", percent=100.0)])
    return found


@pytest.mark.parametrize("language", LANGUAGES)
def test_two_states_at_once_put_no_word_on_an_edge_a_mark_or_a_word(language: str) -> None:
    """The frame check of tests/frame_layout.py on what the samples have not: at 100 % and 150 %, on the widget, the hover card
    and the strip at 48 and 30 px."""
    found = []
    for name, shown in crossed(language).items():
        for scale in (1.0, 1.5):
            draws = {"widget": lambda: SKIN.render_floating(shown, THEME, VARIANT, scale),
                     "card": lambda: SKIN.render_tooltip(shown, THEME, VARIANT, scale),
                     "strip": lambda: SKIN.render_taskbar(shown, THEME, VARIANT, round(48 * scale), scale),
                     "low strip": lambda: SKIN.render_taskbar(shown, THEME, VARIANT, round(30 * scale), scale)}
            for surface, draw in draws.items():
                found += [(name, scale, surface, *finding) for finding in frame_layout.check(frame_layout.drawn(draw))]
    assert found == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_links_word_a_hold_and_every_percent_stay(language: str) -> None:
    """Whatever gives way, the widget says the link's word whole (the pseudo-locale's may be cut, never left out), a hold at least
    as its bare word (3.11: the countdown goes, the word stays), and every row's percent; the hover card every row's percent to a
    tenth; the strip both of its windows' percents, on the small strip too."""
    for state in STATUSES:
        for mark in ("off", "armed", "holding"):
            shown = guarded(state, mark, language)
            said = says_of(shown).view
            drawn = words(lambda: SKIN.render_floating(shown, THEME, VARIANT, 1.0))
            whole = said.word in drawn
            assert whole or language == i18n.PSEUDO and any(word[:2] == said.word[:2] for word in drawn), (state, mark, drawn)
            if said.holding:
                bare = said.holds[-1]
                assert any(word == bare or word.startswith(bare + " ") for word in drawn), (state, mark, drawn)
            numbers = "".join(drawn)
            assert all(reading.whole is None or reading.whole.number in numbers for reading in said.rows), (state, mark)
            on_card = "".join(words(lambda: SKIN.render_tooltip(shown, THEME, VARIANT, 1.0)))
            assert all(reading.exact is None or reading.exact.number + reading.exact.tenth in on_card for reading in said.rows)
            on_strip = words(lambda: SKIN.render_taskbar(shown, THEME, VARIANT, 30, 1.0))
            assert all(reading.whole is None or reading.whole.text in on_strip for reading in said.rows[:2]), (state, mark)


def test_english_takes_no_step() -> None:
    """In every sample state the widget and the hover card print the whole title, every row's first name and the message whole
    (or its two halves, 3.11), and nothing is cut. Every run in Plex 600 or 700 keeps the letter-spacing 3.3 gives it: no word
    has closed its letters. On the strip only NO LINK gives way, set at 10 px with none (3.11)."""
    for state in STATES:
        said = says_of(model(state)).view
        with starbase_looks.runs() as found:
            SKIN.render_floating(model(state), THEME, VARIANT, 1.0)
            SKIN.render_tooltip(model(state), THEME, VARIANT, 1.0)
        drawn = [run["text"] for run in found]
        assert drawn.count("[PLAN USAGE]") == 2, state
        assert not any(common.ELLIPSIS in text for text in drawn), state
        assert all(reading.labels[0] in drawn for reading in said.rows), state
        if said.message:
            halves = common.halves(said.message)
            assert said.message in drawn or halves and halves[1] in drawn and halves[0] + " ·" in drawn, state
        closed = [run["text"] for run in found if run["type"].weight in (P600, P700) and not run["type"].tracking]
        assert closed == [], (state, closed)
        for bar in (48, 30):
            with starbase_looks.runs() as found:
                SKIN.render_taskbar(model(state), THEME, VARIANT, bar, 1.0)
            for run in found:
                gave_way = run["type"].size < 11 or run["type"].weight in (P600, P700) and not run["type"].tracking
                assert gave_way == (run["text"] == "NO LINK"), (state, bar, run["text"], run["type"])
                assert run["text"] != "NO LINK" or (run["type"].size, run["type"].tracking) == (10, 0.0)


# ── What gives way, step by step (3.11) ───────────────────────────────────────

def test_a_message_breaks_after_its_dot_then_draws_in_then_is_cut() -> None:
    """3.11's message: one line while it holds 252 px; then two, broken after its dot, which ends the first (the widget grows 36,
    not 20); a message with no dot draws its letters in (.05 to 0), then is cut with an ellipsis."""
    board, shown = ruler(), model("stale")
    said = says_of(shown)

    def lines(message: str) -> tuple[str, ...]:
        return look.message_lines(replace(said, view=replace(said.view, message=message)), board)

    assert lines("SIGN-IN EXPIRED · USE CLAUDE CODE") == ("SIGN-IN EXPIRED · USE CLAUDE CODE",)
    long = "SIGN-IN EXPIRED LONG AGO NOW · PLEASE USE CLAUDE CODE TO SIGN IN AGAIN"
    assert lines(long) == ("SIGN-IN EXPIRED LONG AGO NOW ·", "PLEASE USE CLAUDE CODE TO SIGN IN AGAIN")
    sizes = {text: look.floating(asked(shown, message=text)).height for text in ("NO LINK", long)}
    assert sizes[long] - sizes["NO LINK"] == 16 and look.floating(asked(shown, message=None)).height == sizes["NO LINK"] - 20
    steps = lengths(lambda word: look.message_lines(replace(said, view=replace(said.view, message=word)), board), 40)
    assert all(len(step) == 1 for step in steps)                            # no dot: one line, whatever it is
    drawn = []
    for count in range(24, 44, 2):
        with starbase_looks.runs() as found:
            look.floating(asked(shown, message="Q" * count))
        drawn.append(next(run for run in found if run["text"].startswith("Q")))
    tracking = [run["type"].tracking for run in drawn]
    cut = [common.ELLIPSIS in run["text"] for run in drawn]
    assert tracking[0] == look.MESSAGE.tracking and 0.0 in tracking and cut[-1] and not cut[0]
    assert first(drawn, lambda run: not run["type"].tracking) <= first(drawn, lambda run: common.ELLIPSIS in run["text"])


def test_a_rows_reset_goes_before_its_plates_letters_close_and_the_plate_never_goes() -> None:
    """3.11's row on the widget: as the room shrinks, the reset goes first (the hover card always has it), then the plate's
    letter-spacing (.06 to 0); the plate never goes. The hover card, which keeps the reset on every row (9), draws its plate's
    letters in before its reset goes."""
    board = ruler()
    reading = says_of(model("warning")).view.rows[0]
    rooms = [float(room) for room in range(220, 40, -2)]
    widget = [look._meta(board, reading, room, False) for room in rooms]
    assert widget[0] == (look.PLATE, reading.reset)
    gone, tight = first(widget, lambda step: step[1] is None), first(widget, lambda step: step[0] != look.PLATE)
    assert gone < tight < len(widget) and all(step[0] is not None for step in widget)
    hover = [look._meta(board, reading, room, True) for room in rooms]
    tight, gone = first(hover, lambda step: step[0] != look.PLATE), first(hover, lambda step: step[1] is None)
    assert tight < gone < len(hover) and all(step[0] is not None for step in hover)


def test_the_link_cell_gives_up_the_thumb_then_its_letters_then_is_cut() -> None:
    """3.11's LINK value: the thumb beside it needs 26 px from the wider of LINK and its word to the divider, so the word may be
    56 px with it; wider, the thumb goes, then the word draws its letters in (.04 to 0), and only past the cell's 76 px is it
    cut. The word never goes."""
    shown = model("normal3")
    board = ruler()
    steps = []
    for count in range(4, 40):
        word = "I" * count                                  # a narrow letter: a step at a time
        with thumbs() as marks, starbase_looks.runs() as found:
            look.floating(asked(shown, word=word))
        run = next(run for run in found if run["text"].startswith("I"))
        steps.append((bool(marks), run["type"].tracking, common.ELLIPSIS in run["text"], board.width_of(word, look.VALUE)))
    assert steps[0][:3] == (True, look.VALUE.tracking, False)
    gone, closed = first(steps, lambda step: not step[0]), first(steps, lambda step: not step[1])
    cut = first(steps, lambda step: step[2])
    assert gone < closed < cut < len(steps)
    assert all(step[0] == (max(step[3], board.width_of("LINK", look.KEY)) <= 56 + 1e-6) for step in steps)


def test_a_hold_gives_up_its_letters_then_its_countdown() -> None:
    """3.11's hold: on its plate the words have 72 px; past them the letter-spacing goes (.04 to 0), then the countdown, and the
    plate says the bare word: the hover card says when work resumes."""
    shown = model("guard_hold_session")
    steps = []
    for count in range(2, 30):
        word = "I" * count                                  # a narrow letter: a step at a time
        with starbase_looks.runs() as found:
            look.floating(asked(shown, holds=(f"{word} 2H 14M", f"{word} 2H", word)))
        run = next(run for run in found if run["text"].startswith("I") and run["x"] == 201)
        steps.append((run["text"] == word, run["type"].tracking))
    assert steps[0] == (False, look.HOLD.tracking)
    closed, bare = first(steps, lambda step: not step[1]), first(steps, lambda step: step[0])
    assert closed < bare < len(steps) and steps[bare][1] == look.HOLD.tracking


def test_the_hover_cards_pace_line_gives_up_the_share_first() -> None:
    """3.11: the pace line has the card's 268 px, 10 px between the pace and a scoped limit's share; past it the share goes (the
    widget shows it), and the pace takes its shorter forms only once it alone does not hold."""
    shown = model("normal3")
    said = says_of(shown).view
    scoped = said.rows[2]
    assert scoped.scoped and scoped.share
    steps = []
    for count in range(4, 40, 2):
        paces = ("+1 PTS, " + "W" * count, "+1 PTS")
        rows = (*said.rows[:2], replace(scoped, paces=paces))
        drawn = words(lambda: look.card(asked(shown, rows=rows)))
        steps.append((scoped.share in drawn, paces[0] in drawn))
    assert steps[0] == (True, True)
    share, short = first(steps, lambda step: not step[0]), first(steps, lambda step: not step[1])
    assert share < short < len(steps)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_guards_lines_fit_and_keep_a_limit_with_its_cap(language: str) -> None:
    """3.11: the hover card's guard lines wrap between facts in its 268 px, the lead on the first, and no fact is cut (the
    pseudo-locale's facts are too long for any line: the card cuts them); the card grows by 4 px and 14 a line (9)."""
    board = ruler()
    for said in overseer_boxes.guard_says(language):
        lines = look.guard_lines(said, board)
        assert lines, said.view.guard_lead
        lead = board.width_of(lines[0][0], look.GUARD_LEAD) + board.width_of(" ", look.GUARD)
        for index, (_lead, line) in enumerate(lines):
            fits = board.width_of(line, look.GUARD) <= look.TEXT_W - (lead if index == 0 else 0) + 1e-6
            whole = line.count("(") == line.count(")") and not line.endswith(common.ELLIPSIS)
            assert fits and whole or language == i18n.PSEUDO, line
        plain = replace(said, view=replace(said.view, guard_lead=None))
        assert look.card_size(said)[1] - look.card_size(plain)[1] == 4 + 14 * len(lines)


def test_a_strip_key_wider_than_its_room_closes_its_letters_then_is_cut() -> None:
    """10.2: a key has the room the row leaves it with the slot's least gap, 18.41 px at the large size and 15.71 at the small
    (5H takes 17.8); a longer one closes its letters, then is cut. Only the pseudo-locale needs either."""
    board = ruler()
    for size, room in ((strip.LARGE, 18.41), (strip.SMALL, 15.71)):
        assert strip.key_room(size, board) == pytest.approx(room, abs=0.005)
        assert board.fit(strip.key_room(size, board), ("5H",), (size.key, size.key.at(tracking=0.0))) == ("5H", size.key)
        types = (size.key, size.key.at(tracking=0.0))
        steps = lengths(lambda word: board.fit(strip.key_room(size, board), (word,), types), 9, "I")
        closed, cut = first(steps, lambda step: not step[1].tracking), first(steps, lambda step: common.ELLIPSIS in step[0])
        assert closed <= cut < len(steps)


def test_every_language_draws_every_state_whole_at_every_scale() -> None:
    """Nothing a language draws in a sample state is cut on the widget, the hover card or the strip, at 100 % and 200 %: the
    catalogs' words all fit their rooms (3.11), the pseudo-locale aside."""
    for language in ("fr", "es", "tr"):
        for state in STATES:
            shown = model(state, language)
            for scale in (1.0, 2.0):
                drawn = words(lambda: (SKIN.render_floating(shown, THEME, VARIANT, scale),
                                       SKIN.render_tooltip(shown, THEME, VARIANT, scale),
                                       SKIN.render_taskbar(shown, THEME, VARIANT, round(48 * scale), scale),
                                       SKIN.render_taskbar(shown, THEME, VARIANT, round(30 * scale), scale)))
                assert not any(common.ELLIPSIS in text for text in drawn), (language, state, scale)


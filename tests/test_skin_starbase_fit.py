"""Starbase's fits (#62 to #65): what gives way where a language's words are longer than English's. Each look gives way by pure
helpers (fit_head, fit_line, the message's and the guard's lines), read here step by step with made-up words, then its frames are
held to it in the four languages and the pseudo-locale: the link's word and a hold never go, nothing is cut that a sample says,
every percent stays, and no state, alone or with another, puts a word on an edge, on a mark or on another word (frame_layout).
English takes none of the steps: its frames are the approved figures'."""
from __future__ import annotations

import dataclasses
from typing import Any

import pytest

import frame_layout
import starbase_looks
from starbase_looks import board_of, card, model, strip, view, widget, with_rows
from usage_monitor import i18n
from usage_monitor.data.models import ApiStatus
from usage_monitor.render.skins.starbase import common, dominion, empire, republic
from usage_monitor.render.skins.starbase import federation as fed
from usage_monitor.render.skins.starbase.common import Type

LOOKS = starbase_looks.LANDED
LANGUAGES = ("en", "fr", "es", "tr", i18n.PSEUDO)
STATES = starbase_looks.dump.DUMP_STATE_NAMES
STATUSES = ("normal3", "stale3", "offline3", "paused3", "rate_limited3", "no_credentials", "loading")
replace = dataclasses.replace


def guarded(state: str, mark: str, language: str = "en") -> Any:
    """A sample state with the guard off, armed, or holding on the session: a guard and a link status are two facts."""
    base = model(state, language)
    if mark == "off":
        return replace(base, guard=None)
    return replace(base, guard=model("guard_armed" if mark == "armed" else "guard_hold_session", language).guard)


def words(draw: Any) -> list[str]:
    return starbase_looks.words(draw)


# ── Every look, in every language ─────────────────────────────────────────────

def crossed(language: str) -> dict[str, Any]:
    """Two states at once, which the samples draw one by one: each link status with the guard armed and holding, a row at 100 %
    over its cap, four rows with the longest name, and a percent to a tenth."""
    found = {f"{state}+{mark}": guarded(state, mark, language) for state in STATUSES for mark in ("armed", "holding")}
    held = model("guard_hold_weekly", language)
    found["full+holding"] = replace(held, rows=[replace(row, percent=100.0) for row in held.rows])
    base = model("normal3", language)
    found["four_rows+tenths"] = replace(base, rows=[*(replace(row, percent=99.94) for row in base.rows),
                                                    replace(base.rows[2], key="scoped:other", percent=100.0)])
    return found


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("look", LOOKS)
def test_two_states_at_once_put_no_word_on_an_edge_a_mark_or_a_word(look: str, language: str) -> None:
    """The frame check of tests/frame_layout.py on what the samples have not: at 100 % and 150 %, widget, hover card and strip."""
    found = []
    for name, shown in crossed(language).items():
        for scale in (1.0, 1.5):
            for surface, draw in starbase_looks_surfaces(look, shown, scale):
                found += [(name, scale, surface, *finding) for finding in frame_layout.check(frame_layout.drawn(draw))]
    assert found == []


def starbase_looks_surfaces(look: str, shown: Any, scale: float) -> list[tuple[str, Any]]:
    return [("widget", lambda: widget(look, shown, scale)), ("card", lambda: card(look, shown, scale)),
            ("strip", lambda: strip(look, shown, 48, scale)), ("low strip", lambda: strip(look, shown, 30, scale))]


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_links_word_a_hold_and_every_percent_stay(look: str, language: str) -> None:
    """Whatever gives way, the widget says the link's word whole (on a live link a hold may stand in its place, in Empire and
    Republic), a hold at least as HOLD, every row's percent, and the strip both of its windows' percents."""
    for state in STATUSES:
        for mark in ("off", "armed", "holding"):
            shown = guarded(state, mark, language)
            said, drawn = view(shown, language, look), words(lambda: widget(look, shown))
            if not (said.holding and said.lamp == "live" and look in ("empire", "republic")):
                whole = said.word in drawn                                    # the pseudo-locale's may be cut, never left out
                assert whole or language == i18n.PSEUDO and any(word[:2] == said.word[:2] for word in drawn), (state, mark, drawn)
            if said.holding:
                assert any(word.startswith(said.holds[-1].split()[0]) for word in drawn), (state, mark, drawn)
            numbers = "".join(drawn)
            assert all(reading.whole is None or reading.whole.number in numbers for reading in said.rows), (state, mark)
            on_strip = "".join(words(lambda: strip(look, shown, 30)))
            assert all(reading.whole is None or reading.whole.number in on_strip for reading in said.rows[:2]), (state, mark)


@pytest.mark.parametrize("look", LOOKS)
def test_english_takes_no_step(look: str) -> None:
    """In every sample state the header has the whole title, or the guard's word in its place, and every name, word and message is
    drawn whole: no shorter form, nothing cut, nothing smaller than the recipe sets it."""
    for state in STATES:
        said = view(state, look=look)
        drawn = words(lambda: (widget(look, model(state)), card(look, model(state))))
        if not (look in ("federation", "dominion") and said.holding or look == "dominion" and said.armed):
            assert "PLAN USAGE" in drawn, state
        assert not any(common.ELLIPSIS in word for word in drawn), state
        assert all(reading.labels[0] in drawn for reading in said.rows if not reading.scoped), state
        if said.message and look != "empire":
            assert said.message in drawn or all(half in drawn for half in common.halves(said.message)), state


# ── Federation ────────────────────────────────────────────────────────────────

def test_federations_header_gives_up_the_guard_last() -> None:
    """The title takes its short form before it is cut, the armed GUARD goes only where a title would have no room, and the end
    cap's word stays whole, tighter or smaller in a long language."""
    board, said = board_of(), view("guard_armed")
    head = fed.fit_head(board, said)
    assert (head.word, head.title, head.guard) == ("ONLINE", "PLAN USAGE", "GUARD") and head.cap < fed.CAP_MOST
    head = fed.fit_head(board, dataclasses.replace(said, word="CONNECTION DROPPED", title=("PLAN USAGE OF TODAY", "USAGE")))
    assert (head.word, head.title, head.guard) == ("CONNECTION DROPPED", "USAGE", "GUARD") and head.word_type.tracking == 0
    head = fed.fit_head(board, dataclasses.replace(said, word="CONNECTION DROPPED", title=("CONSUMPTION",), guard="WATCHDOG"))
    assert (head.title, head.guard) == ("CONSUMPTION", None)
    for language in LANGUAGES:
        for state in STATES:
            said = view(state, language)
            head = fed.fit_head(board, said)
            assert board.width_of(head.word, head.word_type) <= fed.CAP_MOST and bool(head.guard) == said.armed, (language, state)


def test_federations_first_line_gives_up_its_reset_then_its_name() -> None:
    """On the widget the reset or the share goes first. The hover card keeps its share: the chip draws in, then the share moves
    under the gauge."""
    board = board_of()
    reading = dataclasses.replace(view("warning").rows[0], labels=("FABLE WEEKLY", "FABLE 7D", "FABLE"))
    full = fed.fit_line(board, reading, 182, reading.reset)
    assert (full.label, full.chip, full.second) == ("FABLE WEEKLY", fed.CHIP, reading.reset)
    assert fed.fit_line(board, reading, 150, reading.reset).second is None
    tight = fed.fit_line(board, reading, 120, None)
    assert (tight.label, tight.chip.tracking, tight.pad) == ("FABLE WEEKLY", 0, fed.CHIP_PADS[1])
    assert fed.fit_line(board, reading, 100, None).label == "FABLE 7D"
    cut = fed.fit_line(board, reading, 62, None)
    assert cut.label.endswith(common.ELLIPSIS) and cut.second is None
    kept = fed.fit_line(board, reading, 182, "50% SHARE", keep=True)
    moved = fed.fit_line(board, reading, 150, "50% SHARE", keep=True)
    assert (kept.second, kept.moved) == ("50% SHARE", False) and (moved.second, moved.moved) == (None, True)


@pytest.mark.parametrize("language", LANGUAGES)
def test_federations_guard_lines_keep_a_limit_and_its_cap_whole(language: str) -> None:
    board = board_of()
    for said in starbase_looks.guard_views(language, "federation"):
        pill, lines = fed.guard_lines(board, said)
        assert lines, said.guard_lead
        for index, line in enumerate(lines):
            room = fed.RIGHT - fed.LEFT - (0 if index else pill + fed.GUARD_AIR)
            assert board.width_of(line, fed.INFO) <= room + 1e-6 and line.count("(") == line.count(")"), line


# ── Empire ────────────────────────────────────────────────────────────────────

def lengths(make: Any, longest: int = 44) -> list[Any]:
    """What a helper gives as one of its words grows a letter at a time."""
    return [make("W" * count) for count in range(4, longest)]


def first(steps: list[Any], test: Any) -> int:
    """The first step that ``test`` holds for, or one past the last."""
    return next((index for index, step in enumerate(steps) if test(step)), len(steps))


def test_empires_head_gives_up_its_age_then_the_name_then_its_words_size() -> None:
    """Beside a longer and longer link word: the age goes first, then the name takes its short form, then the word draws in and
    shrinks to 9 px. Only then is the name cut. The word itself is never cut, nor does it go."""
    board = board_of("empire")
    steps = lengths(lambda word: empire.fit_head(board, replace(view(look="empire"), word=word)))
    assert steps[0] == empire.Head("PLAN USAGE", empire.TITLE, steps[0].tab, empire.Side("WWWW", empire.STATUS, "12 S AGO"))
    aged, short = first(steps, lambda head: head.side.age != "12 S AGO"), first(steps, lambda head: head.title == "USAGE")
    smaller, cut = first(steps, lambda head: head.side.word_type.size < 11), first(steps, lambda head: common.ELLIPSIS in head.title)
    assert aged < short < smaller < cut < len(steps)
    assert all(head.side.word == "W" * (index + 4) for index, head in enumerate(steps))
    assert {head.side.word_type.size for head in steps[cut:]} == {common.SMALLEST}


def test_empires_head_keeps_guard_and_hold() -> None:
    """Armed, GUARD stays and the link's word goes beside it only once it is at 9 px; a hold on a live link takes the word's place
    and gives up its time before the name is cut, and with the link down it is HOLD beside the word."""
    board = board_of("empire")
    armed = lengths(lambda word: empire.fit_head(board, replace(view("guard_armed", look="empire"), word=word)))
    assert all(head.side.mark == "GUARD" for head in armed)
    gone = first(armed, lambda head: head.side.word is None)
    assert gone < len(armed) and armed[gone - 1].side.word_type.size == common.SMALLEST
    held = view("guard_hold_session", look="empire")
    holds = [empire.fit_head(board, replace(held, holds=(f"{word} 2H 14M", f"{word} 2H", word))).side for word in
             ("HOLD", "ATTENTION", "W" * 22)]
    assert [side.mark for side in holds] == ["HOLD 2H 14M", "ATTENTION 2H 14M", "W" * 22] and holds[0].word is None
    down = view(replace(model("guard_hold_session"), status=ApiStatus.OFFLINE, stale=True), look="empire")
    assert empire.fit_head(board, down).side == empire.Side("NO LINK", empire.STATUS, mark="HOLD")


def test_empires_row_gives_up_its_clock_then_its_reset_then_its_names_size() -> None:
    """The recipe's order: the row set tight, the reset's day without its clock, no reset (the hover card has it), the label
    smaller, and only then its shorter names. The word never goes."""
    board, row = board_of("empire"), view("warning", look="empire").rows[0]
    steps = lengths(lambda name: empire.fit_line(board, replace(row, labels=(name, "SHORT"), reset_day="RST SAT")), 34)
    assert steps[0] == empire.Line("WWWW", empire.LABEL, row.reset, False)
    tight, day = first(steps, lambda line: line.tight), first(steps, lambda line: line.second == "RST SAT")
    none, smaller = first(steps, lambda line: line.second is None), first(steps, lambda line: line.label_type.size < 12)
    short = first(steps, lambda line: line.label == "SHORT")
    assert tight < day < none < smaller < short < len(steps)
    assert all(line.label_type.size >= 10 for line in steps)


def test_empires_message_draws_in_then_breaks_at_its_dot_then_shrinks() -> None:
    board, wide = board_of("empire"), empire.MESSAGE
    assert empire.message_lines(board, "NO LINK. LAST READING SHOWN.") == (("NO LINK. LAST READING SHOWN.",), wide)
    lines, type_ = empire.message_lines(board, "SIGN-IN LAPSED NOW · PLEASE USE CLAUDE CODE")
    assert lines == ("SIGN-IN LAPSED NOW · PLEASE USE CLAUDE CODE",) and type_.tracking < wide.tracking
    assert empire.message_lines(board, "SIGN-IN LAPSED NOW · PLEASE USE CLAUDE CODE TO GET IT BACK")[0] == (
        "SIGN-IN LAPSED NOW", "PLEASE USE CLAUDE CODE TO GET IT BACK")
    lines, type_ = empire.message_lines(board, "W" * 60)
    assert lines[0].endswith(common.ELLIPSIS) and type_.size == 9


# ── Republic ──────────────────────────────────────────────────────────────────

def test_republics_head_gives_up_its_boxes_then_the_names_room_then_guard() -> None:
    """Beside a longer and longer status word: the boxes after the name go, the name draws in, shrinks and takes its short form, then
    an armed GUARD goes, then the status word draws in and shrinks. The name is cut last, and the status word never."""
    board = board_of("republic")
    armed = lengths(lambda word: republic.fit_head(board, replace(view("guard_armed", look="republic"), word=word)))
    assert armed[0].cluster is not None and armed[0].title == "PLAN USAGE" and armed[0].guard == "GUARD"
    boxes, tighter = first(armed, lambda head: head.cluster is None), first(armed, lambda head: head.title_type != republic.TITLE)
    short, guard = first(armed, lambda head: head.title == "USAGE"), first(armed, lambda head: not head.guard)
    smaller, cut = first(armed, lambda head: head.word_type != republic.STATUS), first(armed, lambda head: common.ELLIPSIS in head.title)
    assert boxes < tighter < short < guard < smaller < cut < len(armed)
    assert all(head.word == "W" * (index + 4) for index, head in enumerate(armed[:cut + 1]))


def test_republics_hold_takes_the_place_of_linked_and_gives_up_its_time() -> None:
    board = board_of("republic")
    held = view("guard_hold_session", look="republic")
    steps = lengths(lambda word: republic.fit_head(board, replace(held, holds=(f"{word} · 2H 14M", f"{word} · 2H", word))), 30)
    assert all(head.word == "" for head in steps) and steps[0].guard == "WWWW · 2H 14M"
    minute, time = first(steps, lambda head: "14M" not in head.guard), first(steps, lambda head: "·" not in head.guard)
    cut = first(steps, lambda head: common.ELLIPSIS in head.title)
    assert minute < time < cut < len(steps)
    down = view(replace(model("guard_hold_session"), status=ApiStatus.OFFLINE, stale=True), look="republic")
    assert (republic.fit_head(board, down).guard, republic.fit_head(board, down).word) == ("HOLD", "NO LINK")


def test_republics_row_draws_its_key_in_before_its_name_gets_smaller() -> None:
    board, row = board_of("republic"), view("warning", look="republic").rows[0]
    steps = lengths(lambda name: republic.fit_line(board, replace(row, labels=(name, "SHORTER"))), 30)
    assert steps[0] == republic.LINES[0]._replace(label="WWWW")
    closer, key = first(steps, lambda line: line.type.tracking < 0.1), first(steps, lambda line: line.gap < 12)
    smaller, short = first(steps, lambda line: line.type.size < 12), first(steps, lambda line: line.label == "SHORTER")
    assert closer < key < smaller < short < len(steps)


def test_republics_message_breaks_at_its_dot_before_it_shrinks() -> None:
    board, said = board_of("republic"), view("stale", look="republic")

    def lines(message: str) -> tuple[Type, tuple[str, ...]]:
        return republic.message_lines(board, replace(said, message=message))

    assert lines("NO LINK TO SERVICE") == (republic.MESSAGE, ("NO LINK TO SERVICE",))
    assert lines("CREDENTIALS LAPSED NOW · USE CLAUDE CODE TODAY")[1] == ("CREDENTIALS LAPSED NOW", "USE CLAUDE CODE TODAY")
    type_, cut = lines("W" * 45)
    assert type_.size == 10 and cut[0].endswith(common.ELLIPSIS)


def test_republics_turkish_hundred_keeps_off_the_keystone() -> None:
    """"%100": the raised sign comes first, and the number is set a little smaller so the two keep to SIGN_FIRST."""
    board = board_of("republic")
    with starbase_looks.runs() as runs:
        widget("republic", with_rows("critical", 100.0, language="tr"))
    number = next(run for run in runs if run["text"] == "100")
    sign = next(run for run in runs if run["text"] == "%" and abs(run["baseline"] - number["baseline"]) < 8)
    assert number["type"].size < republic.ON_WIDGET.number.size and sign["x"] <= number["x"] - number["width"]
    assert number["width"] + sign["width"] <= republic.SIGN_FIRST and board.k == 1.0


# ── Dominion ──────────────────────────────────────────────────────────────────

def test_dominions_head_gives_up_its_wings_then_the_names_length_then_the_words_size() -> None:
    board = board_of("dominion")
    steps = lengths(lambda word: dominion.fit_head(board, replace(view(look="dominion"), word=word)), 22)
    assert steps[0].wings and steps[0].middle == "PLAN USAGE" and steps[0].age == "12 S AGO"
    wings, short = first(steps, lambda head: not head.wings), first(steps, lambda head: head.middle == "USAGE")
    smaller = first(steps, lambda head: head.status_type.size < 11)
    assert wings < short < smaller < len(steps) and all(head.age == "12 S AGO" for head in steps)
    held = lengths(lambda word: dominion.fit_head(board, replace(view("guard_hold_session", look="dominion"), word=word)), 22)
    minute, time = first(held, lambda head: "14M" not in head.middle), first(held, lambda head: head.middle == "HOLD")
    assert first(held, lambda head: not head.wings) < minute < time < first(held, lambda head: head.status_type.size < 11)


def test_dominions_row_gives_up_its_rst_before_its_name() -> None:
    """The reset gives up its RST before the label takes its shorter form; a word wider than its window shrinks, then is cut."""
    board, row = board_of("dominion"), view("warning", look="dominion").rows[0]
    steps = lengths(lambda name: dominion.fit_line(board, replace(row, labels=(name, "SHORTER"), reset="RST " + "9" * len(name),
                                                                     clock="9" * len(name))), 24)
    assert steps[0].label == "WWWW" and steps[0].second.startswith("RST ")
    clock, short = first(steps, lambda line: not line.second.startswith("RST")), first(steps, lambda line: line.label == "SHORTER")
    assert clock < short < len(steps)
    window = dominion.WINDOW[2] - dominion.WINDOW[0] - 2 * dominion.WORD_PAD
    for word in ("WARNING", "W" * 11, "W" * 20):
        line = dominion.fit_line(board, replace(row, word=word))
        assert board.width_of(line.word, line.word_type) <= window + 1e-6 and line.word_type.size >= common.SMALLEST, word
    assert dominion.fit_line(board, replace(row, word="W" * 20)).word.endswith(common.ELLIPSIS)


def test_dominions_message_and_pace_give_way_in_order() -> None:
    board, row = board_of("dominion"), view("normal3", look="dominion").rows[2]
    assert dominion.fit_message(board, "NO LINK. RETRYING.") == (("NO LINK. RETRYING.",), dominion.MESSAGE)
    assert dominion.fit_message(board, "NO SIGN-IN FOUND AT ALL. OPEN THE DASHBOARD.")[0] == (
        "NO SIGN-IN FOUND AT ALL.", "OPEN THE DASHBOARD.")
    lines, type_ = dominion.fit_message(board, "W" * 60)
    assert lines[0].endswith(common.ELLIPSIS) and type_.size == common.SMALLEST
    short, wide = (dominion.fit_pace(board, replace(row, paces=paces)) for paces in (("+1 PTS",), ("+26 PTS, AHEAD OF PACE",)))
    assert (short[2], short[3]) == (dominion.PACE_PADS[0], row.share) and (wide[2], wide[3]) == (dominion.PACE_PADS[1], row.share)
    assert dominion.fit_pace(board, replace(row, paces=("+26 PTS, CON ADELANTO DE RITMO",)))[3] is None


def test_dominions_digits_get_smaller_only_past_what_their_window_holds() -> None:
    board = board_of("dominion")
    sizes = [dominion._digits(board, common.Figure("", number, tenth, "%"), dominion.DIGITS).size
             for number, tenth in (("5", ""), ("100", ""), ("100", ".4"), ("1234", ""))]
    assert sizes[:2] == [dominion.DIGITS.size] * 2 and sizes[2] < sizes[1] and sizes[3] < sizes[1]


# ── The guard's lines on every hover card ─────────────────────────────────────

def guard_lines(look: str, said: common.View) -> list[tuple[str, float]]:
    """A look's guard lines, each with its room."""
    board = board_of(look)
    if look == "federation":
        pill, lines = fed.guard_lines(board, said)
        return [(line, board.width_of(line, fed.INFO) - (fed.RIGHT - fed.LEFT - (0 if index else pill + fed.GUARD_AIR)))
                for index, line in enumerate(lines)]
    if look == "empire":
        _lead, facts = empire.guard_facts(board, said)
        return [(text, board.width_of(text, type_) - empire.LINE) for line in facts for text, type_ in line]
    if look == "republic":
        return [(line, board.width_of(line, republic.INFO) - (republic.GUARD_END - republic.GUARD_LEFT))
                for line in republic.guard_lines(board, said)]
    return [(line, board.width_of(line, type_) - (dominion.WIDTH - 2 * dominion.LEFT)) for line, type_ in dominion.guard_lines(board, said)]


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("look", LOOKS)
def test_the_guards_lines_fit_and_keep_a_limit_with_its_cap(look: str, language: str) -> None:
    for said in starbase_looks.guard_views(language, look):
        lines = guard_lines(look, said)
        assert lines, said.guard_lead
        for line, over in lines:
            assert over <= 1e-6, line
            whole = line.count("(") == line.count(")") and not line.endswith(common.ELLIPSIS)
            assert whole or language == i18n.PSEUDO, line                     # the pseudo-locale's are too long for any line

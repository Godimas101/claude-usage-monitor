"""The record of today's language round trip (#115): tests/fixtures/language_round_trip_english.json, made by
tests/language_round_trip.py --record from the code at c07f51d, before the language trial gave a language change a new road.

- the record is the file its recorder made (its sha256), and the recorder refuses to make it again;
- it is whole: two runs, each naming its Windows, five steps each with every field, the same words wherever the same language
  shows, and each change of the round trip a real one in exactly one run;
- today's round trip reads as recorded: the runner, on the code now, gives every run and step as the record has it.
"""
from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

import pytest

if sys.platform != "win32":
    pytest.skip("the monitor's app layer is Windows only", allow_module_level=True)

import language_round_trip  # noqa: E402

# The record as tests/language_round_trip.py --record wrote it on the code at c07f51d (its LF form). Never re-recorded.
ROUND_TRIP_RECORD_SHA = "d43d9d06dbbc2b209b87ffa2825a0e560d304a5ad83e4246b165aadde2bd2196"
RECORD: dict[str, Any] = json.loads(language_round_trip.RECORD.read_text(encoding="utf-8"))
FIELDS = ("setting", "answer", "locale", "tooltip", "menu", "toasts", "page")
LOCALE_FIELDS = ("setting", "language", "system", "format", "clock", "offered")
PAGE_FIELDS = ("lang", "catalog", "words", "brand", "locale")
# The language each step shows, by the run's Windows: System is English on the one and French on the other.
SHOWN = {"en-US": ["en", "fr", "en", "en", "en"], "fr-FR": ["fr", "fr", "fr", "en", "fr"]}
MENU_IDS = ["open_dashboard", None, "floating", "taskbar", None, "guard", None, "refresh", "report_bug", "update", None, "exit"]
ENGLISH_BRAND = '<div class="nm-brand">'
MARKED_BRAND = '<div class="nm-brand" lang="en" translate="no">'


def test_the_round_trip_record_is_as_its_recorder_made_it() -> None:
    """The record is never re-recorded or edited: byte for byte (in its LF form) what tests/language_round_trip.py --record
    wrote on the code at c07f51d; and the recorder refuses to write it again."""
    data = language_round_trip.RECORD.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == ROUND_TRIP_RECORD_SHA, \
        "language_round_trip_english.json is not the file its recorder made"
    assert RECORD["_about"][0].startswith("What the monitor shows after each change of the language setting")
    with pytest.raises(SystemExit, match="exists: the record is made once"):
        language_round_trip.main(["--record"])


def test_the_round_trip_record_is_whole() -> None:
    """Two runs, an English and a French Windows, each stepping System, fr, System, en, System; every step with every field,
    Apply's answer for each change, the page's marks in the language shown; the same tooltip, menu and toast wherever the
    same language shows (the made-up French words where French does, none of them where English does); and each change of
    the round trip a real one in exactly one run (a quiet one in the other), so no change is held only as a quiet save."""
    assert list(RECORD) == ["_about", "inputs", "runs"]
    inputs = RECORD["inputs"]
    assert inputs["offered"] == ["en", "fr"] and inputs["steps"] == ["system", "fr", "system", "en", "system"]
    french = {value for value in inputs["french"].values() if isinstance(value, str)}
    assert inputs["release"] and inputs["french"]["tray.menu.exit"] and inputs["french"]["toast.update.body"]
    assert [run["windows"]["display_languages"] for run in RECORD["runs"]] == [["en-US"], ["fr-FR"]]
    words: dict[str, set[str]] = {}
    for run in RECORD["runs"]:
        windows = run["windows"]
        assert list(windows) == ["display_languages", "regional_format", "short_time"] and all(windows.values())
        steps = run["steps"]
        assert [step["setting"] for step in steps] == inputs["steps"]
        assert [step["locale"]["language"] for step in steps] == SHOWN[windows["display_languages"][0]]
        for index, step in enumerate(steps):
            where = f"{windows['display_languages'][0]} step {index} ({step['setting']})"
            assert tuple(step) == FIELDS, where
            assert step["answer"] == (None if index == 0 else
                                      {"status": 200, "ok": True, "applied": {"language": step["setting"]}}), where
            locale, page, language = step["locale"], step["page"], step["locale"]["language"]
            assert tuple(locale) == LOCALE_FIELDS and locale["setting"] == step["setting"], where
            assert locale["offered"] == inputs["offered"] and locale["system"] == windows["display_languages"][0][:2], where
            assert tuple(page) == PAGE_FIELDS and page["lang"] == language and page["locale"] == locale, where
            assert page["catalog"] == f"/static/i18n/{language}.js" and page["words"] == f"/static/i18n/{language}.css", where
            assert page["brand"] == (ENGLISH_BRAND if language == "en" else MARKED_BRAND), where
            assert step["tooltip"].startswith("Claude usage - ") and step["tooltip"].endswith(" (dev)"), where
            assert [row[0] if row else None for row in step["menu"]] == MENU_IDS, where
            assert all(row[1] for row in step["menu"] if row), where
            assert len(step["toasts"]) == 1, where
            assert step["toasts"][0][0].startswith(f"Claude Usage Monitor v{inputs['release']} ") and step["toasts"][0][1], where
            shown = json.dumps([step["tooltip"], step["menu"], step["toasts"]], ensure_ascii=False)
            words.setdefault(language, set()).add(shown)
            labels = {row[1] for row in step["menu"] if row} | set(step["toasts"][0])
            assert bool(labels & french) == (language == "fr"), where
    assert {language: len(said) for language, said in words.items()} == {"en": 1, "fr": 1}
    for index in range(1, len(inputs["steps"])):
        real = [run["steps"][index - 1]["locale"]["language"] != run["steps"][index]["locale"]["language"]
                for run in RECORD["runs"]]
        assert sorted(real) == [False, True], f"step {index}: a real change in {real.count(True)} runs"


def test_todays_round_trip_reads_as_recorded() -> None:
    """The runner on the code now: what it starts from, each run's Windows and every step, as the record holds them."""
    now = json.loads(json.dumps(language_round_trip.round_trip(), ensure_ascii=False))
    assert now["inputs"] == RECORD["inputs"]
    assert [run["windows"] for run in now["runs"]] == [run["windows"] for run in RECORD["runs"]]
    differences = []
    for run_was, run_now in zip(RECORD["runs"], now["runs"]):
        name = run_was["windows"]["display_languages"][0]
        assert len(run_now["steps"]) == len(run_was["steps"]), f"{name}: {len(run_now['steps'])} steps"
        for index, (was, is_) in enumerate(zip(run_was["steps"], run_now["steps"])):
            differences += [f"{name} step {index} ({was['setting']}) {field}:"
                            f"\n  then {json.dumps(was[field], ensure_ascii=False)}"
                            f"\n  now  {json.dumps(is_.get(field), ensure_ascii=False)}"
                            for field in FIELDS if was[field] != is_.get(field)]
            assert list(is_) == list(FIELDS), f"{name} step {index}: fields {list(is_)}"
    assert not differences, f"{len(differences)} fields differ:\n" + "\n".join(differences[:12])


def test_the_round_trip_through_a_trial_reads_as_recorded() -> None:
    """Each change of the round trip through the language trial (#115), on the app as run() builds it. While the trial is
    open the whole app already shows the step (the tooltip at once, the toast, the menu, the state's locale, the page's
    marks); Revert gives back the step before, field for field, with one reopen of its own; Apply again and Keep give the
    step, with no reopen for the Keep. A change that shows nothing new starts no trial and reopens nothing (Q1). Each change
    goes through a trial in one of the two runs."""
    read = FIELDS[2:]
    tried: list[int] = []
    for run_was, windows in zip(RECORD["runs"], language_round_trip.WINDOWS):
        steps, trials = run_was["steps"], 0
        with language_round_trip.open_rig(windows) as rig:
            reopened = rig.app.launcher.reopened
            for index in range(1, len(steps)):
                was, before = steps[index], steps[index - 1]
                where = f"{windows.display[0]} step {index} ({was['setting']})"
                expected, back = {field: was[field] for field in read}, {field: before[field] for field in read}
                assert rig.try_language(was["setting"]) == was["answer"], where
                if before["locale"]["language"] == was["locale"]["language"]:           # nothing shown changes
                    assert rig.finish_trial() is None and reopened == ["settings"] * 3 * trials, where
                    assert rig.read() == expected, where
                    continue
                tried.append(index)
                trials += 1
                assert rig.read() == expected, f"{where}: during the trial"
                assert rig.finish_trial("revert") is not None and reopened == ["settings"] * (3 * trials - 1), where
                assert rig.read() == back, f"{where}: after Revert"
                assert rig.try_language(was["setting"]) == was["answer"], where
                assert rig.finish_trial("keep") is not None and reopened == ["settings"] * 3 * trials, where
                assert rig.read() == expected, f"{where}: after Keep"
                assert rig.api.language_trial.view() is None, where
    assert sorted(tried) == [1, 2, 3, 4]

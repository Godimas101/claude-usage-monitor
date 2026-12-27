"""Golden frames (#32): every frame the widgets draw for the sample states is what the last release drew, pixel for
pixel, except the frames this release changes on purpose (CHANGED).

The guard tests compare guarded frames with unguarded ones drawn by the same code, so on their own they cannot show
that a widget with the guard off is what the release before drew. This pins every theme, variant and sample state
(the guard's states too): the floating widget, the taskbar strip at each height, the hover card and the tray icon, at
every scale and size. tests/frame_digests.py works the digests out, and says how to record them after a release.

The other languages (#108) have a record of their own: each theme's first variant in every state, in each language the app
has words for. It is recorded at a release like English's, and a language's part again in the change that words its widgets
otherwise.
"""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

import pytest

from frame_digests import PINNED_TZ, collect
from usage_monitor import i18n, themes

RECORD = Path(__file__).parent / "fixtures" / "frame_digests.json"
L10N_RECORD = Path(__file__).parent / "fixtures" / "frame_digests_l10n.json"
REPO = Path(__file__).resolve().parent.parent

# The frames this release draws differently on purpose, and why: patterns over "theme/variant/state". A theme the record does
# not have yet is here until its frames are recorded.
CHANGED: dict[str, str] = {
    "starbase/*/*": "a new theme (#60), drawn by its own skin since #62: not in the record yet",
    "overseer/*/*": "a new theme (#75), drawn by its own skin since #77 (its strip and tray since #78): not in the record yet",
}
# The same for the other languages' record, over "language/theme/variant/state": the frames a change draws otherwise on purpose
# while the record stays (record the language again rather than list them: tests/frame_digests.py).
L10N_CHANGED: dict[str, str] = {f"*/{pattern}": why for pattern, why in CHANGED.items()}
# #152 (Chris's answers 7 and 9, 2026-12-26): French Gates says RAZ for a reset, in the footer and under each row of the
# hover card (every state that draws a reset), and Night City's French stale band says SANS ID // VOIR LE TABLEAU.
L10N_CHANGED.update({f"fr/gates/*/{state}": "#152: French Gates says RAZ for a reset (Chris's answer 7)" for state in (
    "critical", "guard_armed", "guard_hold_session", "guard_hold_weekly", "normal2", "normal3", "offline", "offline3",
    "paused", "paused3", "rate_limited", "rate_limited3", "stale", "stale3", "warning")})
L10N_CHANGED["fr/night_city/*/no_credentials"] = "#152: Night City's French stale band, a shorter wording (Chris's answer 9)"
L10N_LANGUAGES = [language for language in i18n.LANGUAGES if language != i18n.DEFAULT]


@pytest.fixture(scope="module", params=["en", "l10n"])
def frames(request: pytest.FixtureRequest) -> tuple[dict[str, Any], dict[str, str], dict[str, str]]:
    """The record, the frames drawn now and the changes made on purpose: English's, then the other languages'."""
    if request.param == "en":
        return json.loads(RECORD.read_text(encoding="utf-8")), collect(REPO), CHANGED
    record = json.loads(L10N_RECORD.read_text(encoding="utf-8"))
    return {**record, "ref": json.dumps(record["refs"])}, collect(REPO, L10N_LANGUAGES), L10N_CHANGED


def test_every_frame_the_last_release_drew_is_drawn_the_same(frames):
    record, now, changed = frames
    old = record["frames"]

    def changed_why(key: str) -> str | None:
        return next((why for pattern, why in changed.items() if fnmatch.fnmatchcase(key, pattern)), None)

    gone = sorted(set(old) - set(now))
    assert not gone, f"frames {record['ref']} drew are no longer drawn: {gone}"
    new = sorted(key for key in set(now) - set(old) if changed_why(key) is None)
    assert not new, f"new frames, not in CHANGED: {new}"
    moved = sorted(key for key in old if key in now and now[key] != old[key] and changed_why(key) is None)
    assert not moved, (f"{len(moved)} frames are not what {record['ref']} drew. Compare python main.py --dump-frames "
                       f"DIR here and at the tag. Frames: {moved[:24]}")


def test_the_frames_this_release_changes_on_purpose_do_differ(frames):
    """So CHANGED stays true: a pattern that matches nothing, or a frame still drawn as before, is a stale entry."""
    record, now, changed = frames
    for pattern, why in changed.items():
        keys = [key for key in now if fnmatch.fnmatchcase(key, pattern)]
        assert keys, f"{pattern} ({why}) matches no frame"
        same = [key for key in keys if record["frames"].get(key) == now[key]]
        assert not same, f"{pattern} ({why}): still drawn as {record['ref']} drew them: {same}"


def test_the_record_is_of_a_release_with_the_time_zone_pinned(frames):
    """English's record is of a release. Each other language's is of a release or, until one is recorded from a tag, of the
    commit its words were signed off at."""
    record, now, changed = frames
    added = [key for key in now if key not in record["frames"] and any(fnmatch.fnmatchcase(key, pattern) for pattern in changed)]
    assert record["tz"] == PINNED_TZ and len(now) == len(record["frames"]) + len(added)
    if "refs" not in record:
        assert record["ref"].startswith("v")
        assert len(now) > 300                                          # every theme, variant and state, not a share
        assert {key.split("/")[0] for key in now} == set(themes.all_themes())
        return
    assert set(record["refs"]) == set(L10N_LANGUAGES)
    assert all(re.fullmatch(r"v\d+\.\d+\.\d+|[0-9a-f]{7,40}", ref) for ref in record["refs"].values()), record["refs"]
    drawn = {key.split("/")[1] for key in now}
    assert drawn == set(themes.all_themes())
    assert {key.split("/")[1] for key in record["frames"]} == {key.split("/")[0] for key in json.loads(RECORD.read_text(encoding="utf-8"))["frames"]}
    assert len(now) > 15 * len(L10N_LANGUAGES) * len(drawn)            # every language, theme and state, not a share


# What a theme the record does not have yet adds once the record is taken again (#65, #79): every variant in every sample state
# in English, Starbase's 4 x 17 and Overseer's 5 x 17; its first variant's 17 in each other language.
NOT_RECORDED_YET = {"starbase": 68, "overseer": 85}


def test_a_theme_not_in_the_record_yet_adds_every_variant_and_state(frames):
    """So the exact count above holds for the right reason: the frames it adds for a theme are all of that theme's, and all in
    CHANGED."""
    record, now, changed = frames
    at = 1 if "refs" in record else 0                                   # the theme's place in a key: fr/overseer/pip/normal3
    recorded = {key.split("/")[at] for key in record["frames"]}
    for theme, count in NOT_RECORDED_YET.items():
        if theme in recorded:
            continue                                                    # taken again after a tag: the record has it now
        keys = [key for key in now if key.split("/")[at] == theme]
        assert len(keys) == (17 * len(L10N_LANGUAGES) if at else count), (theme, len(keys))
        assert all(any(fnmatch.fnmatchcase(key, pattern) for pattern in changed) for key in keys), theme

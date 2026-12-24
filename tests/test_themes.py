"""Tests for usage_monitor.themes: shipped files, validation, resolve, v1 migration, CSS and fonts.

Everything runs offline and opens no window. The Windows readers are blocked unless a test
injects its own, so no test reads the registry. The font checks use this machine's files and
skip only a Windows font that is not installed here. Settings files are written under tmp_path.
"""
from __future__ import annotations

import dataclasses
import fnmatch
import html
import importlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import ImageFont

from usage_monitor import paths, themes
from usage_monitor.settings import Settings
from usage_monitor.themes import colour

SHIPPED = paths.resource_dir() / "usage_monitor" / "themes"
FONTS = paths.resource_dir() / "usage_monitor" / "webui" / "fonts"
DESIGN_ORDER = ("nostromo", "night_city", "gates", "starbase", "overseer")       # the one list here: a new theme adds its id to it
THEME_IDS = tuple(themes.load_themes(SHIPPED))
ROLES = (
    "bg", "surface", "surface_alt", "border", "border_dim", "text", "text_bright", "text_dim",
    "accent", "accent_alt", "ok", "warn", "alert", "track", "glow", "stale",
)
FONT_ROLES = ("display", "body", "mono")
ACCENTS = ("system", "blue", "teal", "purple", "rose", "orange", "green")
NOSTROMO_IDS = ("amber", "green", "white", "red", "blue", "purple")
NOSTROMO_NAMES = ("RAY TUBE", "TERMINAL", "STATIC", "ALERT", "CRYO", "PLASMA")
NOSTROMO_RETIRED = {"cyan": "blue", "orange": "amber"}       # 2.2: too close to Blue and Amber
NIGHT_CITY_IDS = ("blackwall", "relic", "edgerun", "mox")
STARBASE_IDS = ("federation", "empire", "republic", "dominion")
OVERSEER_IDS = ("boy", "pip", "rocket", "hotrod", "tesla")       # #132: Boy leads, and is the default
V1_NAMES = {
    "Default": "amber", "Red": "red", "Blue": "blue", "Green": "green",
    "Purple": "purple", "Cyan": "blue", "Orange": "amber", "White": "white",
}
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")


@pytest.fixture(autouse=True)
def windows_readers_blocked(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make usage_monitor.ui.platform unimportable, so resolve() uses the JSON values unless a
    test injects readers. The module's caches are cleared before and after each test."""
    monkeypatch.setitem(sys.modules, "usage_monitor.ui.platform", None)
    themes._platform.cache_clear()
    themes._WARNED.clear()
    yield
    themes._platform.cache_clear()
    themes._WARNED.clear()


@pytest.fixture(scope="module")
def shipped() -> dict[str, themes.Theme]:
    return themes.load_themes(SHIPPED)


def _raw(theme_id: str) -> dict[str, Any]:
    return json.loads((SHIPPED / f"{theme_id}.json").read_text(encoding="utf-8"))


def _rgb(hex_colour: str) -> tuple[int, int, int]:
    return (int(hex_colour[1:3], 16), int(hex_colour[3:5], 16), int(hex_colour[5:7], 16))


def _gates_system(
    mode: str, accent: str | None = None, light: bool | None = None,
) -> tuple[dict[str, str], dict[str, Any]]:
    """resolve() arguments for the Gates system accent, with optional injected readers."""
    settings = {"theme_id": "gates", "theme_variant": "system", "theme_mode": mode}
    kwargs: dict[str, Any] = {}
    if accent is not None:
        kwargs["accent_provider"] = lambda: accent
    if light is not None:
        kwargs["light_provider"] = lambda: light
    return settings, kwargs


# ── Shipped files ─────────────────────────────────────────────────────────────

def test_the_shipped_files_load_in_design_order(shipped: dict[str, themes.Theme]) -> None:
    assert tuple(shipped) == DESIGN_ORDER == themes._THEME_ORDER
    assert {path.stem for path in SHIPPED.glob("*.json")} == set(DESIGN_ORDER)
    assert tuple(v.id for v in shipped["nostromo"].variants) == NOSTROMO_IDS
    assert tuple(v.id for v in shipped["night_city"].variants) == NIGHT_CITY_IDS
    assert tuple(v.id for v in shipped["starbase"].variants) == STARBASE_IDS
    assert tuple(v.id for v in shipped["overseer"].variants) == OVERSEER_IDS
    gate_ids = {v.id for v in shipped["gates"].variants}
    assert gate_ids == {f"{a}-{m}" for a in ACCENTS for m in ("dark", "light")}


def test_the_nostromo_phosphors_carry_their_names(shipped: dict[str, themes.Theme]) -> None:
    assert tuple(v.name for v in shipped["nostromo"].variants) == NOSTROMO_NAMES


def test_retired_nostromo_ids_are_gone_from_every_per_variant_table(shipped: dict[str, themes.Theme]) -> None:
    extras = shipped["nostromo"].extras
    assert extras["retired_variants"] == NOSTROMO_RETIRED
    for table in ("accent_map", "variant_tokens", "contrast_label_tier_on_crt_approx"):
        assert set(extras[table]) == set(NOSTROMO_IDS), table


def test_overseers_tables_keyed_by_colour_list_them_in_the_variants_order(shipped: dict[str, themes.Theme]) -> None:
    """#132: Boy leads the five colours and is the default. The theme file's tables keyed by colour (extras.accent_map and
    extras.variant_tokens) list them in the variants' own order, Boy first, so no list of the five in the file reads another
    way."""
    extras = shipped["overseer"].extras
    for table in ("accent_map", "variant_tokens"):
        assert tuple(extras[table]) == OVERSEER_IDS, table
    raw = _raw("overseer")
    assert [v["id"] for v in raw["variants"] if v["default"]] == [OVERSEER_IDS[0]] == [raw["variants"][0]["id"]]


REPO = Path(__file__).resolve().parent.parent
# the short words that join two names ("X and Y", "X and then Y"); a note in brackets after a name, such as "(the default)", is
# part of its item
ORDER_JOINS = ("and", "or", "nor", "then", "to", "vs", "versus", "plus", "with", "before", "after")
# an HTML tag: it opens with a letter or a slash, so "a < b" in code is no tag (see _as_shown)
MARKUP_TAG = re.compile(r"</?[a-z][^<>]*>", re.IGNORECASE)


def _names_in_the_retired_order(first: str, second: str) -> re.Pattern[str]:
    """The second colour's name, or its possessive, and then the first's, in any case: one right after the other as in a list (any
    marks, spaces or line breaks between, or a short note in brackets after the name), or joined by one or two short words. A
    name may stand in an id, with the rest of the id after it (a figure's "-widget-stale3", up to eight parts) or before it (a
    class's "v-", up to four), so a list of ids counts too. Built from the ids, so no file spells the pair to find it. Each way
    through is one run of marks, and the rest of an id is taken whole or not at all, so a long run of marks, a long id or a
    long chain of the name costs no more than its length."""
    marks = r"[^a-z0-9]*"
    joined = rf"(?:\b(?:{'|'.join(ORDER_JOINS)})\b{marks}){{0,2}}"
    between = rf"(?:{marks}|[^a-z0-9(]*\([^()\n]{{0,40}}\)[^a-z0-9]*){joined}"
    tail = r"(?:['\u2019]s|(?>(?:[-_][a-z0-9]+){1,8}))?"              # a possessive, or the rest of an id (atomic: all of it)
    head = r"(?:(?<![a-z0-9])[a-z0-9]+[-_]){0,4}"                      # the start of an id, from the start of a word
    return re.compile(rf"(?<![a-z0-9]){second}{tail}{between}{head}{first}(?![a-z0-9])", re.IGNORECASE)


def _as_shown(text: str) -> str:
    """The text as a page shows it: each HTML tag a space (with the line breaks it held, so the lines keep their numbers) and each
    character reference the character, so two names with only tags or an &nbsp; between them stand side by side."""
    return html.unescape(MARKUP_TAG.sub(lambda tag: " " + "\n" * tag.group(0).count("\n"), text))


def _gitignore_rules(root: Path) -> list[tuple[bool, bool, bool, str]]:
    """root's .gitignore as rules, each (keeps a path again, folders only, from the top, pattern), in the plain forms this repo's
    file uses: a name at any depth, a path from the top, a trailing slash for a folder, * ? [...] and a leading ! to keep."""
    path = root / ".gitignore"
    rules = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        keep = line.startswith("!")
        pattern = line[1:] if keep else line
        folders = pattern.endswith("/")
        pattern = pattern.rstrip("/")
        rules.append((keep, folders, "/" in pattern, pattern.lstrip("/")))
    return rules


def _ignored(rules: list[tuple[bool, bool, bool, str]], path: str, folder: bool) -> bool:
    """Whether the rules leave this path out (from the top, with forward slashes): the last rule that matches it decides."""
    out = False
    for keep, folders, anchored, pattern in rules:
        if (folder or not folders) and fnmatch.fnmatchcase(path if anchored else path.rpartition("/")[2], pattern):
            out = not keep
    return out


def _repo_files(root: Path) -> list[Path]:
    """The files git tracks in the repo at root. An export of it (git archive) has no .git, and there every file in the tree is
    listed but those its .gitignore leaves out (the bytecode Python writes, DELETE ME, local notes): the same files."""
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        tracked = top.returncode == 0 and os.path.samefile(top.stdout.strip(), root)
    except OSError:
        tracked = False                                                  # no git here, or a top that is not on this disk
    if tracked:
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.decode("utf-8")
        return [root / name for name in listed.split("\0") if name]
    rules = _gitignore_rules(root)
    files = []
    for folder, subfolders, names in os.walk(root):
        here = Path(folder).relative_to(root).as_posix()
        prefix = "" if here == "." else here + "/"
        subfolders[:] = [name for name in subfolders if name != ".git" and not _ignored(rules, prefix + name, True)]
        files += [root / (prefix + name) for name in names if name != ".git" and not _ignored(rules, prefix + name, False)]
    return files


def _places_in_the_retired_order(root: Path, retired: re.Pattern[str]) -> tuple[int, list[str]]:
    """Every text file of the repo at root (_repo_files), read as it is on disk and again as a page shows it (_as_shown): how many
    were read, and each line where the pattern matches, as path:line: text."""
    read, places = 0, {}
    for path in _repo_files(root):
        data = path.read_bytes() if path.is_file() else b""
        if not data or b"\0" in data:
            continue                                                     # gone from the disk, or a picture or a font
        read += 1
        text = data.decode("utf-8", errors="replace")
        for seen in (text, _as_shown(text)):
            for match in retired.finditer(seen):
                at = f"{path.relative_to(root).as_posix()}:{seen.count(chr(10), 0, match.start()) + 1}"
                places.setdefault(at, f"{at}: {match.group(0)!r}")
    return read, list(places.values())


def test_every_tracked_text_file_puts_boy_before_pip(shipped: dict[str, themes.Theme]) -> None:
    """#132: Boy leads Overseer's colours. Wherever the two names stand together, Boy comes first: in the app, the docs, the
    design kit, captions, alt text, tests, code and comments. Side by side the other way they read as another product's
    registered name (the name check, #84). Every text file git tracks is read as it is on disk and again as a page shows it, and
    none may name the two in that order: in a list, of the names or of ids such as a figure's, or joined by a short word. A file
    that needs to say the rule says it with Boy first."""
    first, second = OVERSEER_IDS[:2]
    names = {variant.id: variant.name for variant in shipped["overseer"].variants}
    lead, follow = names[first], names[second]
    retired = _names_in_the_retired_order(first, second)
    # what it finds, and what it leaves, made from the names here so that this file holds neither order of the pair
    found = [f"{follow}, {lead}", f"{follow} (the default), {lead}", f"`{second}` (default), `{first}`", f'"{second}", "{first}"',
             f"{follow.upper()}, {lead.upper()}", f"{follow} and {lead}", f"{follow}'s, {lead}'s", f"{follow}-{lead}", second + first,
             f'"{second}": "{follow}",\n      "{first}"', f"| {follow} | {lead} |", f"#{second}, #{first}", f"{second}=(11, 701), {first}",
             f'("{second}", "{follow}"), ("{first}", "{lead}")', f"{follow} or {lead}", f"{follow}/{lead}", f"{second}_{first}",
             f"{follow} (the default) and {lead}", f"{follow}, and then {lead}",
             # ids with more to them, as in the theme board's and the kit's figure lists, and a page's classes
             f"fig={second}-tray,{first}-tray", f"{second}-widget-stale3,{first}-widget-normal3", f".v-{second}, .v-{first}",
             # only markup between, as in the frame's key rows and in final.html
             f"{follow}&nbsp;{lead}", f"{follow}<br>{lead}", f"<b>{follow.upper()}</b><b>{lead.upper()}</b>",
             f"{follow}&#x2019;s and {lead}&rsquo;s", f'<button data-accent="{second}"><span>{follow.upper()}</span></button>\n'
             f'<button class="key on"\n  data-accent="{first}"><span>{lead.upper()}</span></button>']
    left = [f"{lead}, {follow}", f"{lead} (the default), {follow}", f"{follow} install {lead}", f"{follow}s, {lead}",
            f"x{second}, {first}", f"{second}, {first}hood", f"{first}-tray,{second}-tray", f"{second}-cow{first}",
            f"{second}line-{first}", f"<b>{follow}</b> install <b>{lead}</b>", f"{second} < 3 and {first} > 2",
            f'<button data-accent="{first}">{lead.upper()}</button><button data-accent="{second}">{follow.upper()}</button>',
            # a long run of marks, a long id, a long chain of the name: no match, and soon
            second + " ()" * 4000 + " x", second + "-x" * 4000 + " x", f"{second}-" * 4000 + " x"]

    def caught(text: str) -> bool:
        return bool(retired.search(text) or retired.search(_as_shown(text)))

    assert [text for text in found if not caught(text)] == [] and [text for text in left if caught(text)] == []
    read, places = _places_in_the_retired_order(REPO, retired)
    assert read > 300, read                                                  # the tree was read, not an empty list
    assert places == [], "Boy comes before Pip (#132):\n" + "\n".join(places)


def test_the_order_guard_reads_an_export_with_no_git_as_git_lists_it(
    shipped: dict[str, themes.Theme], tmp_path: Path,
) -> None:
    """#132: an export of the repo (git archive) has no .git. There the guard reads every file in the tree but those the repo's
    .gitignore leaves out, the files git would list, and finds what it finds on a checkout."""
    first, second = OVERSEER_IDS[:2]
    names = {variant.id: variant.name for variant in shipped["overseer"].variants}
    shutil.copyfile(REPO / ".gitignore", tmp_path / ".gitignore")
    kept = ["README.md", "ClaudeUsageMonitor.spec", "docs/notes.md", "design/mockups/index.html", ".github/workflows/x.yml"]
    out = ["CLAUDE.md", "NOTES.md", "DELETE ME/old.md", "usage_monitor/__pycache__/x.md", "design/mockups/overseer/build/x.md",
           "design/mockups/shots/x.md", "design/mockups/overseer/review-img/x.md", "other.spec", "x.pyc", ".venv/x.md", ".git"]
    for name in kept + out:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(f"{names[second]}, {names[first]}\n", encoding="utf-8")       # the retired order in each
    assert sorted(path.relative_to(tmp_path).as_posix() for path in _repo_files(tmp_path)) == sorted([*kept, ".gitignore"])
    read, places = _places_in_the_retired_order(tmp_path, _names_in_the_retired_order(first, second))
    assert (read, sorted(place.partition(":")[0] for place in places)) == (len(kept) + 1, sorted(kept))


def test_the_default_variant_of_each_theme(shipped: dict[str, themes.Theme]) -> None:
    assert {theme_id: theme.default_variant.id for theme_id, theme in shipped.items()} == {
        "nostromo": "amber", "night_city": "blackwall", "gates": "system-dark", "starbase": "federation", "overseer": "boy"}


def test_all_themes_matches_the_shipped_folder(shipped: dict[str, themes.Theme]) -> None:
    assert list(themes.all_themes()) == list(shipped)


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_every_shipped_variant_has_every_role_as_lowercase_hex(
    theme_id: str, shipped: dict[str, themes.Theme]
) -> None:
    for variant in shipped[theme_id].variants:
        assert set(ROLES) <= set(variant.colors), variant.id
        for role in ROLES:
            value = variant.colors[role]
            assert HEX.fullmatch(value), f"{variant.id}.{role}={value}"
            assert value == value.lower(), f"{variant.id}.{role}"


def test_gates_modes_follow_the_variant_id(shipped: dict[str, themes.Theme]) -> None:
    for variant in shipped["gates"].variants:
        accent, mode = variant.id.rsplit("-", 1)
        assert accent in ACCENTS
        assert variant.mode == mode


def test_shipped_variant_extras_come_from_the_keyed_tables(
    shipped: dict[str, themes.Theme],
) -> None:
    assert shipped["nostromo"].variant("amber").extras["ghost"] == "#2a1c08"
    assert shipped["night_city"].variant("blackwall").extras["fg-hi"] == "#ffd9cf"
    assert shipped["night_city"].variant("mox").extras["bar"] == "#ef78c4"
    assert shipped["gates"].variant("teal-dark").extras["accent_soft"] == "#4dd6c224"


def test_gates_accent_rule_reproduces_every_shipped_accent_alt(
    shipped: dict[str, themes.Theme],
) -> None:
    """accent_alt = accent + 30 % of (surface - accent) per channel, for each fixed accent."""
    for variant in shipped["gates"].variants:
        if variant.id.startswith("system-"):
            continue
        accent = _rgb(variant.colors["accent"])
        surface = _rgb(variant.colors["surface"])
        predicted = [a + 0.30 * (s - a) for a, s in zip(accent, surface)]
        shipped_alt = _rgb(variant.colors["accent_alt"])
        assert all(abs(p - q) <= 1 for p, q in zip(predicted, shipped_alt)), variant.id


def test_gates_glow_is_the_accent_with_the_mode_alpha(shipped: dict[str, themes.Theme]) -> None:
    for variant in shipped["gates"].variants:
        glow = variant.colors["glow"]
        assert glow[:7] == variant.colors["accent"], variant.id
        assert glow[7:] == ("5c" if variant.mode == "dark" else "47"), variant.id


def test_variant_lookup_falls_back_to_the_default(shipped: dict[str, themes.Theme]) -> None:
    theme = shipped["night_city"]
    assert theme.variant("mox").id == "mox"
    assert theme.variant("no-such-variant").id == "blackwall"
    assert theme.variant(None).id == "blackwall"


@pytest.mark.parametrize(("retired", "replacement"), list(NOSTROMO_RETIRED.items()))
def test_a_retired_variant_id_gives_the_variant_that_replaced_it(
    retired: str, replacement: str, shipped: dict[str, themes.Theme]
) -> None:
    assert shipped["nostromo"].variant(retired).id == replacement


def test_a_retired_id_is_read_through_the_map_not_through_the_default(shipped: dict[str, themes.Theme]) -> None:
    """orange -> amber is also what the default gives, so move the default to green to tell the two apart."""
    nostromo = shipped["nostromo"]
    moved = dataclasses.replace(nostromo, variants=tuple(dataclasses.replace(v, default=v.id == "green")
                                                         for v in nostromo.variants))
    assert moved.variant("orange").id == "amber"
    assert moved.variant("cyan").id == "blue"
    assert moved.variant("pink").id == "green"                 # an id that is not retired still gives the default


def test_colour_roles_match_the_documented_sixteen() -> None:
    assert themes.ROLES == ROLES


# ── Validation ────────────────────────────────────────────────────────────────

def _break(mutate: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    data = _raw("nostromo")
    mutate(data)
    return data


BREAKAGES: list[tuple[str, Callable[[dict[str, Any]], None], str]] = [
    ("missing top-level key", lambda d: d.pop("tagline"), "missing keys: tagline"),
    ("bad hex colour", lambda d: d["variants"][0]["colors"].update(bg="#12345"),
     "not #rrggbb or #rrggbbaa: bg='#12345'"),
    ("hex without the hash", lambda d: d["variants"][0]["colors"].update(bg="090909"),
     "bg='090909'"),
    ("missing colour role", lambda d: d["variants"][0]["colors"].pop("glow"),
     "missing colour roles glow"),
    ("no default variant", lambda d: d["variants"][0].update(default=False),
     "exactly one variant must be default (found 0)"),
    ("two default variants", lambda d: d["variants"][1].update(default=True),
     "exactly one variant must be default (found 2)"),
    ("id not matching the file", lambda d: d.update(id="other"),
     "does not match the file name 'nostromo'"),
    ("font family missing", lambda d: d["fonts"]["mono"].pop("family"),
     "fonts.mono needs a family name"),
    ("font fallback not a list", lambda d: d["fonts"]["mono"].update(fallback="Consolas"),
     "fonts.mono.fallback must be a list of family names"),
    ("font fallback holding a number", lambda d: d["fonts"]["mono"].update(fallback=["Consolas", 3]),
     "fonts.mono.fallback must be a list of family names"),
    ("font fallback holding a blank", lambda d: d["fonts"]["body"].update(fallback=["Consolas", " "]),
     "fonts.body.fallback must be a list of family names"),
    ("font fallback naming its own family", lambda d: d["fonts"]["mono"].update(fallback=["Consolas", "vt 323"]),
     "fonts.mono.fallback must be a list of family names"),
    ("font fallback naming a family twice", lambda d: d["fonts"]["mono"].update(fallback=["Consolas", "consolas"]),
     "fonts.mono.fallback must be a list of family names"),
    ("no variants", lambda d: d.update(variants=[]), "variants must be a non-empty list"),
    ("duplicate variant id", lambda d: d["variants"][1].update(id="amber"), "duplicate id"),
    ("variant without colours", lambda d: d["variants"][2].pop("colors"),
     "missing keys colors"),
    ("unknown variant mode", lambda d: d["variants"][0].update(mode="grey"),
     "mode must be dark, light or null"),
    ("retired id still a variant", lambda d: d["extras"]["retired_variants"].update(green="amber"),
     "retired variant 'green' is still a variant"),
    ("retired id pointing nowhere", lambda d: d["extras"]["retired_variants"].update(cyan="teal"),
     "retired variant 'cyan' points to 'teal', which is not a variant"),
    ("retired id pointing at a list", lambda d: d["extras"]["retired_variants"].update(cyan=["blue"]),
     "retired variant 'cyan' points to ['blue'], which is not a variant"),
    ("retired ids not an object", lambda d: d["extras"].update(retired_variants=["cyan"]),
     "extras.retired_variants must be an object"),
    ("faces not an object", lambda d: d["extras"].update(faces=["VT323"]), "extras.faces must be an object"),
    ("a face not an object", lambda d: d["extras"].update(faces={"VT323": 75}), "extras.faces.VT323 must be an object"),
    ("a face with a key nobody reads", lambda d: d["extras"].update(faces={"VT323": {"widht": 75}}),
     "extras.faces.VT323: unknown keys widht"),
    ("a face width that is no width", lambda d: d["extras"].update(faces={"VT323": {"width": "75"}}),
     "extras.faces.VT323.width must be a number above 0"),
    ("a face whose digit cells are a number", lambda d: d["extras"].update(faces={"VT323": {"digit_cells": 1}}),
     "extras.faces.VT323.digit_cells must be true or false"),
    ("a face that borrows no letters", lambda d: d["extras"].update(faces={"VT323": {"letters_from": {"Michroma": ""}}}),
     "extras.faces.VT323.letters_from must map a family to the letters it lends"),
]


@pytest.mark.parametrize(
    ("mutate", "message"),
    [(mutate, message) for _name, mutate, message in BREAKAGES],
    ids=[name for name, _mutate, _message in BREAKAGES],
)
def test_broken_theme_definitions_are_rejected(
    tmp_path: Path, mutate: Callable[[dict[str, Any]], None], message: str
) -> None:
    (tmp_path / "nostromo.json").write_text(json.dumps(_break(mutate)), encoding="utf-8")
    with pytest.raises(themes.ThemeError, match=re.escape(message)):
        themes.load_themes(tmp_path)


def test_a_file_that_is_not_json_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "nostromo.json").write_text("{", encoding="utf-8")
    with pytest.raises(themes.ThemeError, match="not valid JSON"):
        themes.load_themes(tmp_path)


def test_the_top_level_must_be_an_object(tmp_path: Path) -> None:
    (tmp_path / "nostromo.json").write_text("[]", encoding="utf-8")
    with pytest.raises(themes.ThemeError, match="the top level must be a JSON object"):
        themes.load_themes(tmp_path)


def test_a_missing_folder_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(themes.ThemeError, match="theme folder not found"):
        themes.load_themes(tmp_path / "absent")


def test_every_broken_file_is_reported_in_one_error(tmp_path: Path) -> None:
    broken = _break(lambda d: d.pop("tagline"))
    (tmp_path / "nostromo.json").write_text(json.dumps(broken), encoding="utf-8")
    gates = json.loads((SHIPPED / "gates.json").read_text(encoding="utf-8"))
    gates["variants"][0]["colors"]["bg"] = "not-a-colour"
    (tmp_path / "gates.json").write_text(json.dumps(gates), encoding="utf-8")
    with pytest.raises(themes.ThemeError) as excinfo:
        themes.load_themes(tmp_path)
    message = str(excinfo.value)
    assert "nostromo.json: missing keys: tagline" in message
    assert "gates.json: variant 'system-dark'" in message


def test_colour_values_are_lowercased_on_load(shipped: dict[str, themes.Theme]) -> None:
    assert shipped["gates"].variant("system-dark").colors["accent"] == "#60cdff"


# ── Theme lookup ──────────────────────────────────────────────────────────────

def test_get_theme_falls_back_to_nostromo() -> None:
    assert themes.get_theme(None).id == "nostromo"
    assert themes.get_theme("no-such-theme").id == "nostromo"
    assert themes.get_theme("gates").id == "gates"


def test_get_theme_returns_the_cached_object() -> None:
    assert themes.get_theme("gates") is themes.get_theme("gates")


def test_all_themes_returns_a_copy_in_design_order() -> None:
    everything = themes.all_themes()
    assert tuple(everything) == DESIGN_ORDER
    everything.clear()
    assert tuple(themes.all_themes()) == DESIGN_ORDER


# ── resolve ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("mode", ["dark", "light", "system", None])
@pytest.mark.parametrize("variant_id", NOSTROMO_IDS)
def test_resolve_every_nostromo_variant_ignores_the_mode(
    variant_id: str, mode: str | None, shipped: dict[str, themes.Theme]
) -> None:
    settings = {"theme_id": "nostromo", "theme_variant": variant_id, "theme_mode": mode}
    theme, variant = themes.resolve(settings)
    assert theme.id == "nostromo"
    assert variant == shipped["nostromo"].variant(variant_id)


@pytest.mark.parametrize("mode", ["dark", "light", "system", None])
@pytest.mark.parametrize(("theme_id", "variant_id"), [("night_city", variant_id) for variant_id in NIGHT_CITY_IDS]
                         + [("starbase", variant_id) for variant_id in STARBASE_IDS]
                         + [("overseer", variant_id) for variant_id in OVERSEER_IDS])
def test_resolve_every_variant_of_a_dark_only_theme_ignores_the_mode(
    theme_id: str, variant_id: str, mode: str | None, shipped: dict[str, themes.Theme]
) -> None:
    settings = {"theme_id": theme_id, "theme_variant": variant_id, "theme_mode": mode}
    theme, variant = themes.resolve(settings)
    assert theme.id == theme_id
    assert variant == shipped[theme_id].variant(variant_id)
    assert variant.mode == "dark"


def test_unknown_or_missing_variants_use_the_theme_default() -> None:
    assert themes.resolve({"theme_id": "nostromo"})[1].id == "amber"
    assert themes.resolve({"theme_id": "nostromo", "theme_variant": "pink"})[1].id == "amber"
    assert themes.resolve({"theme_id": "night_city", "theme_variant": "nope"})[1].id == "blackwall"
    assert themes.resolve({"theme_id": "starbase", "theme_variant": "blackwall"})[1].id == "federation"
    assert themes.resolve({"theme_id": "overseer", "theme_variant": "blackwall"})[1].id == "boy"
    theme, variant = themes.resolve({"theme_id": "no-such-theme", "theme_variant": "red"})
    assert (theme.id, variant.id) == ("nostromo", "red")


@pytest.mark.parametrize(("retired", "replacement"), list(NOSTROMO_RETIRED.items()))
def test_a_saved_retired_nostromo_id_resolves_to_its_replacement_without_a_write(retired: str, replacement: str) -> None:
    settings: dict[str, Any] = {"theme_id": "nostromo", "theme_variant": retired}
    theme, variant = themes.resolve(settings)
    assert (theme.id, variant.id) == ("nostromo", replacement)
    assert settings == {"theme_id": "nostromo", "theme_variant": retired}


@pytest.mark.parametrize("light", [False, True])
@pytest.mark.parametrize("mode", ["dark", "light", "system"])
@pytest.mark.parametrize("accent", ACCENTS)
def test_resolve_every_gates_accent_mode_and_injected_reader(
    accent: str, mode: str, light: bool, shipped: dict[str, themes.Theme]
) -> None:
    settings = {"theme_id": "gates", "theme_variant": accent, "theme_mode": mode}
    theme, variant = themes.resolve(
        settings, accent_provider=lambda: "#123456", light_provider=lambda: light,
    )
    assert theme.id == "gates"
    chosen = ("light" if light else "dark") if mode == "system" else mode
    assert variant.id == f"{accent}-{chosen}"
    shipped_variant = shipped["gates"].variant(variant.id)
    if accent != "system":
        assert variant == shipped_variant
        return
    # #123456 is too dark for the dark window, so it is lifted there; the light window keeps it
    lifted = "#7a9fc7" if chosen == "dark" else "#123456"
    assert variant.colors["accent"] == lifted
    assert variant.colors["accent_alt"] == ("#647d99" if chosen == "dark" else "#597189")
    assert variant.colors["glow"] == lifted + shipped_variant.colors["glow"][7:]
    assert variant.extras["accent_fill"] == lifted
    for role in ROLES:
        if role not in ("accent", "accent_alt", "glow"):
            assert variant.colors[role] == shipped_variant.colors[role], role


def test_system_accent_values_for_dark_and_light(shipped: dict[str, themes.Theme]) -> None:
    _, dark = themes.resolve(
        {"theme_id": "gates", "theme_variant": "system", "theme_mode": "dark"},
        accent_provider=lambda: "#123456",
    )
    assert dark.id == "system-dark"
    assert dark.colors["accent"] == "#7a9fc7"            # lifted to OKLCH lightness 0.69, hue and chroma kept
    assert dark.colors["accent_alt"] == "#647d99"
    assert dark.colors["glow"] == "#7a9fc75c"
    assert dark.extras["accent_soft"] == "#7a9fc724"
    assert dark.extras["accent_tint"] == "#7a9fc714"
    assert dark.extras["accent_fill"] == "#7a9fc7"

    _, light = themes.resolve(
        {"theme_id": "gates", "theme_variant": "system", "theme_mode": "system"},
        accent_provider=lambda: "#123456", light_provider=lambda: True,
    )
    assert light.id == "system-light"
    assert light.colors["accent"] == "#123456"           # already below lightness 0.60: unchanged
    assert light.colors["accent_alt"] == "#597189"
    assert light.colors["glow"] == "#12345647"
    assert light.extras["accent_soft"] == "#12345624"


@pytest.mark.parametrize("reported", ["#ABCDEF", "abcdef", "  #abcdef  "])
def test_windows_accent_strings_are_normalised(reported: str) -> None:
    _, variant = themes.resolve(
        {"theme_id": "gates", "theme_variant": "system", "theme_mode": "dark"},
        accent_provider=lambda: reported,
    )
    assert variant.colors["accent"] == "#abcdef"       # already light enough for the dark window


def test_resolving_the_system_accent_leaves_the_cached_theme_unchanged() -> None:
    themes.resolve(
        {"theme_id": "gates", "theme_variant": "system", "theme_mode": "dark"},
        accent_provider=lambda: "#123456",
    )
    assert themes.get_theme("gates").variant("system-dark").colors["accent"] == "#60cdff"


def test_without_readers_the_system_variant_keeps_its_json_values(
    shipped: dict[str, themes.Theme],
) -> None:
    settings, _ = _gates_system("system")
    _, variant = themes.resolve(settings)
    assert variant == shipped["gates"].variant("system-dark")


@pytest.mark.parametrize("reported", [None, "", "not-a-colour", "#12345", 12345])
def test_unusable_accent_values_fall_back_to_the_json_accent(
    reported: Any, shipped: dict[str, themes.Theme]
) -> None:
    _, variant = themes.resolve(
        {"theme_id": "gates", "theme_variant": "system", "theme_mode": "dark"},
        accent_provider=lambda: reported,
    )
    assert variant == shipped["gates"].variant("system-dark")


def test_unknown_gates_accent_or_mode_mean_system(shipped: dict[str, themes.Theme]) -> None:
    settings = {"theme_id": "gates", "theme_variant": "pink", "theme_mode": "auto"}
    _, variant = themes.resolve(settings)
    assert variant == shipped["gates"].variant("system-dark")


def test_failing_readers_fall_back_to_the_json_and_warn_once(
    shipped: dict[str, themes.Theme], caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> str:
        raise RuntimeError("registry unavailable")

    settings = {"theme_id": "gates", "theme_variant": "system", "theme_mode": "system"}
    with caplog.at_level(logging.WARNING, logger="usage_monitor.themes"):
        for _ in range(3):
            _, variant = themes.resolve(settings, accent_provider=broken, light_provider=broken)
    assert variant == shipped["gates"].variant("system-dark")
    warnings = [
        r for r in caplog.records
        if r.levelno == logging.WARNING and r.name == "usage_monitor.themes"
    ]
    assert len(warnings) == 2  # one for the accent, one for the mode, however often resolve runs


def test_default_readers_come_from_the_platform_module_when_it_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = types.ModuleType("usage_monitor.ui.platform")
    fake.windows_accent_hex = lambda: "#ABCDEF"  # type: ignore[attr-defined]
    fake.apps_use_light_theme = lambda: True  # type: ignore[attr-defined]
    package = types.ModuleType("usage_monitor.ui")
    package.platform = fake  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "usage_monitor.ui", package)
    monkeypatch.setitem(sys.modules, "usage_monitor.ui.platform", fake)
    themes._platform.cache_clear()
    settings, _ = _gates_system("system")
    _, variant = themes.resolve(settings)
    assert variant.id == "system-light"
    assert variant.colors["accent"] == "#6484a3"         # a pale accent is darkened for the light window


def test_live_variant_is_what_choosing_the_variant_applies(shipped: dict[str, themes.Theme]) -> None:
    """The theme picker lists the variants. A system swatch showed the JSON accent while resolve() applied
    the live Windows accent."""
    gates, nostromo = shipped["gates"], shipped["nostromo"]
    for mode in ("dark", "light"):
        listed = themes.live_variant(gates, gates.variant(f"system-{mode}"), accent_provider=lambda: "#D0000C")
        applied = themes.resolve(
            {"theme_id": "gates", "theme_variant": "system", "theme_mode": mode},
            accent_provider=lambda: "#D0000C",
        )[1]
        assert listed == applied
        assert listed.colors["accent"] == ("#ff5145" if mode == "dark" else "#d0000c")
    fixed = gates.variant("blue-dark")
    assert themes.live_variant(gates, fixed, accent_provider=lambda: "#d0000c") is fixed
    amber = nostromo.variant("amber")
    assert themes.live_variant(nostromo, amber, accent_provider=lambda: "#d0000c") is amber
    system = gates.variant("system-dark")
    assert themes.live_variant(gates, system, accent_provider=lambda: None) == system     # no reading: the JSON values


def test_a_blocked_platform_module_stays_blocked_after_an_earlier_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Once any module has imported usage_monitor.ui.platform, the package keeps it as an attribute.
    A `from usage_monitor.ui import platform` would hand that module back and ignore the block, so
    the live Windows accent leaked into the "no readers" expectations of a full run."""
    monkeypatch.delitem(sys.modules, "usage_monitor.ui.platform")      # lift the fixture's block ...
    importlib.import_module("usage_monitor.ui.platform")                # ... so the attribute gets set
    monkeypatch.setitem(sys.modules, "usage_monitor.ui.platform", None)  # ... then block it again
    themes._platform.cache_clear()
    assert themes._platform() is None
    settings, _ = _gates_system("system")
    assert themes.resolve(settings)[1].colors["accent"] == themes.get_theme("gates").variant("system-dark").colors["accent"]


def test_resolve_without_theme_settings_is_the_fresh_install_default() -> None:
    theme, variant = themes.resolve({})
    assert (theme.id, variant.id) == ("nostromo", "amber")


# ── v1 migration ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("v1_name", "variant_id"), list(V1_NAMES.items()))
def test_migrate_v1_maps_every_v1_name(v1_name: str, variant_id: str) -> None:
    settings: dict[str, Any] = {"theme": v1_name}
    assert themes.migrate_v1(settings) is True
    assert settings == {"theme": v1_name, "theme_id": "nostromo", "theme_variant": variant_id}
    assert themes.resolve(settings)[1].id == variant_id


def test_migrate_v1_runs_once() -> None:
    settings: dict[str, Any] = {"theme": "Red"}
    assert themes.migrate_v1(settings) is True
    settings["theme_variant"] = "purple"  # a later choice must survive a second call
    assert themes.migrate_v1(settings) is False
    assert settings["theme_variant"] == "purple"


def test_migrate_v1_leaves_settings_that_already_have_a_theme_id_alone() -> None:
    settings: dict[str, Any] = {"theme": "Red", "theme_id": "gates", "theme_variant": "teal"}
    before = dict(settings)
    assert themes.migrate_v1(settings) is False
    assert settings == before


def test_migrate_v1_uses_amber_for_missing_and_unknown_names() -> None:
    fresh: dict[str, Any] = {}
    assert themes.migrate_v1(fresh) is True
    assert fresh == {"theme_id": "nostromo", "theme_variant": "amber"}
    unknown: dict[str, Any] = {"theme": "Pink"}
    assert themes.migrate_v1(unknown) is True
    assert unknown["theme_variant"] == "amber"


def test_resolve_reads_the_v1_name_without_writing_it() -> None:
    settings: dict[str, Any] = {"theme": "Cyan"}                # a v1 colour retired in 2.2 reads as Blue
    theme, variant = themes.resolve(settings)
    assert (theme.id, variant.id) == ("nostromo", "blue")
    assert settings == {"theme": "Cyan"}


def test_v1_map_agrees_with_the_nostromo_accent_map(shipped: dict[str, themes.Theme]) -> None:
    """Every live variant carries the v1 name of its colour, and each retired v1 colour gets the variant that
    replaced it (v1's "Cyan" was the variant id "cyan")."""
    nostromo = shipped["nostromo"]
    expected = {v1: variant for variant, v1 in nostromo.extras["accent_map"].items()}
    expected.update({retired.title(): new for retired, new in nostromo.extras["retired_variants"].items()})
    assert expected == themes.V1_NAME_TO_VARIANT


def test_a_v1_settings_file_is_migrated_and_saved(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"theme": "Purple", "poll_interval_ms": 900000}), encoding="utf-8")
    settings = Settings(path, save_delay_s=0)
    assert themes.migrate_v1(settings) is True
    assert themes.resolve(settings)[1].id == "purple"
    settings.save_now()  # synchronous, so the read below cannot race the zero-delay save timer
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["theme_id"] == "nostromo"
    assert saved["theme_variant"] == "purple"
    assert saved["theme"] == "Purple"
    assert saved["poll_interval_ms"] == 900000


# ── CSS variables ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_css_variables_mirror_every_colour_role(
    theme_id: str, shipped: dict[str, themes.Theme]
) -> None:
    theme = shipped[theme_id]
    for variant in theme.variants:
        css = themes.css_variables(theme, variant)
        for role in ROLES:
            css_name = "--" + role.replace("_", "-")
            assert css[css_name] == variant.colors[role], f"{variant.id} {role}"
        assert all(name.startswith("--") and value for name, value in css.items()), variant.id


def test_css_variables_carry_fonts_shape_and_extras(shipped: dict[str, themes.Theme]) -> None:
    nostromo = shipped["nostromo"]
    css = themes.css_variables(nostromo, nostromo.variant("amber"))
    assert css["--bg"] == "#090909"
    assert css["--text"] == "#e8a020"
    assert css["--surface-alt"] == "#100e09"
    assert css["--glow"] == "#ffb30099"
    assert css["--glow-soft"] == "#ffb30038"
    assert css["--ghost"] == "#2a1c08"
    assert css["--font-display"] == '"Michroma", system-ui, sans-serif'
    assert css["--font-mono"] == '"VT323", Consolas, monospace'
    assert css["--radius"] == "0px"
    assert css["--chamfer"] == "10px"
    assert css["--stroke"] == "1px"

    gates = shipped["gates"]
    css_gates = themes.css_variables(gates, gates.variant("system-dark"))
    assert css_gates["--radius"] == "8px"
    assert css_gates["--radius-control"] == "4px"
    assert css_gates["--font-body"] == '"Segoe UI Variable Text", system-ui, sans-serif'
    assert css_gates["--font-mono"] == '"Cascadia Mono", Consolas, monospace'

    night = shipped["night_city"]
    assert themes.css_variables(night, night.variant("blackwall"))["--fg-hi"] == "#ffd9cf"


def test_css_variables_follow_the_system_accent() -> None:
    settings, kwargs = _gates_system("dark", accent="#123456")
    theme, variant = themes.resolve(settings, **kwargs)
    css = themes.css_variables(theme, variant)
    assert css["--accent"] == "#7a9fc7"
    assert css["--accent-alt"] == "#647d99"
    assert css["--accent-soft"] == "#7a9fc724"
    assert css["--accent-fill"] == "#7a9fc7"


# ── Stale ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("theme_id", [theme_id for theme_id in THEME_IDS if theme_id != "gates"])
def test_the_stale_colour_is_readable_on_every_surface_it_is_drawn_on(
    theme_id: str, shipped: dict[str, themes.Theme]
) -> None:
    """Stale, offline, rate-limited, no-credentials and loading draw every tone, the big numeral and the sign-in
    banner in this one colour, so it has to pass the 4.5:1 text floor on its own variant's window and cards.
    Nostromo's red was 2.4:1 and its amber 3.6:1. (Gates draws stale text in text_3 and uses the stale colour
    for bars and the lamp only, which need 3:1.)"""
    for variant in shipped[theme_id].variants:
        stale = variant.colors["stale"][:7]
        for role in ("bg", "surface", "surface_alt"):
            backdrop = variant.colors[role][:7]
            assert colour.contrast_ratio(stale, backdrop) >= 4.5, (theme_id, variant.id, role)


def test_stale_stays_dimmer_than_live_text_in_every_nostromo_variant(shipped: dict[str, themes.Theme]) -> None:
    for variant in shipped["nostromo"].variants:
        live, stale = variant.colors["text_dim"], variant.colors["stale"]
        assert colour.relative_luminance(stale) < colour.relative_luminance(live), variant.id
        assert colour.relative_luminance(stale) < colour.relative_luminance(variant.colors["text"]), variant.id


def test_nostromo_css_defaults_to_the_amber_stale_token(shipped: dict[str, themes.Theme]) -> None:
    css = (SHIPPED.parent / "webui" / "themes" / "nostromo.css").read_text(encoding="utf-8")
    assert f"--stale: {shipped['nostromo'].variant('amber').colors['stale']};" in css


# ── Night City: the approved Relic and Mox palettes ───────────────────────────

# relic_a and mox_a of the palette proposals the owner approved (the stale colour and Relic's plate colour are the
# QA refinements, pinned in their own tests below).
RELIC_A = {
    "bg": "#0c0d11", "surface": "#151c26", "surface_alt": "#2a1218", "border": "#3fb0baa0", "border_dim": "#3fb0ba52",
    "text": "#7ddee7", "text_bright": "#d7d4d0", "text_dim": "#8ba5ad", "accent": "#7bacf9", "accent_alt": "#9cd5f0",
    "ok": "#7ddee7", "warn": "#f9d34c", "alert": "#ee6f6f", "track": "#4a2d33", "glow": "#7ddee766",
}
MOX_A = {
    "bg": "#0b0c22", "surface": "#15173f", "surface_alt": "#1d1f52", "border": "#e03ea1a0", "border_dim": "#e03ea152",
    "text": "#ef78c4", "text_bright": "#f9e4f8", "text_dim": "#d7a5db", "accent": "#2cc2e9", "accent_alt": "#90a8fc",
    "ok": "#c2f7fd", "warn": "#ffe600", "alert": "#ff5c47", "track": "#55245f", "glow": "#e03ea173",
}
NIGHT_CITY_SURFACE_TOKENS = ("bg-0", "bg-1", "bg-2", "panel", "page", "wall-a", "wall-b", "wall-c")


def _night_city_surfaces(variant: themes.Variant) -> dict[str, str]:
    """Every colour a Night City text sits on: the three role surfaces, the dashboard's panels and its page glows."""
    surfaces = {role: variant.colors[role] for role in ("bg", "surface", "surface_alt")}
    surfaces.update({key: variant.extras[key] for key in NIGHT_CITY_SURFACE_TOKENS})
    return {name: value[:7] for name, value in surfaces.items()}


@pytest.mark.parametrize(("variant_id", "name", "approved"), [("relic", "Relic", RELIC_A), ("mox", "Mox", MOX_A)])
def test_relic_and_mox_carry_the_approved_a_palettes_under_their_own_ids(
    shipped: dict[str, themes.Theme], variant_id: str, name: str, approved: dict[str, str]
) -> None:
    theme = shipped["night_city"]
    variant = theme.variant(variant_id)
    assert (variant.id, variant.name, variant.default, variant.mode) == (variant_id, name, False, "dark")
    for role, value in approved.items():
        assert variant.colors[role] == value, (variant_id, role)
    for other in theme.variants:                       # every key the other variants have
        assert set(variant.colors) == set(other.colors), (variant_id, other.id)
        assert set(variant.extras) == set(other.extras), (variant_id, other.id)
    assert variant.extras["bar"] == variant.colors["text"], "usage fills in the text colour, as the token notes say"


def test_relics_plates_are_a_colour_of_their_own(shipped: dict[str, themes.Theme]) -> None:
    """The selected tab and the plates are #0b8eb9: not the LIVE colour (ok), not the cyan text, and the dark ink on
    them still reads."""
    relic = shipped["night_city"].variant("relic")
    plate = relic.extras["signal"]
    assert plate == "#0b8eb9"
    for role in ("ok", "text", "accent"):
        assert colour.delta_e76(plate, relic.colors[role][:7]) >= 25, role
    assert colour.contrast_ratio(relic.extras["ink"][:7], plate) >= 4.5
    assert shipped["night_city"].variant("mox").extras["signal"] == MOX_A["text"], "Mox's plates stay pink"


@pytest.mark.parametrize("variant_id", ["relic", "mox"])
def test_the_stale_colour_is_clear_of_every_live_colour_and_readable_on_every_surface(
    shipped: dict[str, themes.Theme], variant_id: str
) -> None:
    """The sign-in-lost tone must not pass for the text, the dim text, the accent or any status colour (25 dE76), and
    must read (4.5:1) on every surface it can land on."""
    variant = shipped["night_city"].variant(variant_id)
    stale = variant.colors["stale"][:7]
    live = {role: variant.colors[role][:7] for role in ("text", "text_bright", "text_dim", "accent", "ok", "warn", "alert")}
    live["bar"] = variant.extras["bar"][:7]
    for name, value in live.items():
        assert colour.delta_e76(stale, value) >= 25, (variant_id, name)
    for name, surface in _night_city_surfaces(variant).items():
        assert colour.contrast_ratio(stale, surface) >= 4.5, (variant_id, name)
    assert variant.extras["stale"][:7] == stale, "the token and the role agree"


@pytest.mark.parametrize("variant_id", NIGHT_CITY_IDS)
def test_night_city_body_text_reads_on_every_surface(shipped: dict[str, themes.Theme], variant_id: str) -> None:
    variant = shipped["night_city"].variant(variant_id)
    for role in ("text", "text_bright", "text_dim"):
        for name, surface in _night_city_surfaces(variant).items():
            assert colour.contrast_ratio(variant.colors[role][:7], surface) >= 4.5, (variant_id, role, name)


@pytest.mark.parametrize("variant_id", ["relic", "mox"])
def test_ok_warn_and_alert_stay_distinct_in_the_a_palettes(shipped: dict[str, themes.Theme], variant_id: str) -> None:
    colors = shipped["night_city"].variant(variant_id).colors
    for first, second in (("ok", "warn"), ("ok", "alert"), ("warn", "alert")):
        assert colour.delta_e76(colors[first][:7], colors[second][:7]) >= 25, (variant_id, first, second)


def test_the_night_city_contrast_notes_describe_the_shipped_palettes(shipped: dict[str, themes.Theme]) -> None:
    """extras.contrast is documentation, so it must not drift from the tokens it describes."""
    theme = shipped["night_city"]
    for variant_id in ("relic", "mox"):
        variant = theme.variant(variant_id)
        notes = theme.extras["contrast"][variant_id]
        panel = variant.extras["panel"][:7]
        assert notes["fg_on_panel"] == pytest.approx(colour.contrast_ratio(variant.colors["text"][:7], panel), abs=0.01)
        assert notes["stale_on_panel"] == pytest.approx(colour.contrast_ratio(variant.colors["stale"][:7], panel), abs=0.01)
        assert notes["ink_on_signal"] == pytest.approx(
            colour.contrast_ratio(variant.extras["ink"][:7], variant.extras["signal"][:7]), abs=0.01)
        assert notes["stale_de_min"] >= 25 and notes["stale_min_on_any_surface"] >= 4.5


# ── Starbase: the colour rules, in every variant (#60) ────────────────────────

# The themes held to every rule below in every variant. A new theme with a palette of its own adds its id.
RULED_THEMES = ("starbase",)
RULED = [pytest.param(theme_id, variant.id, id=f"{theme_id}-{variant.id}")
         for theme_id in RULED_THEMES for variant in themes.get_theme(theme_id).variants]
# Text a theme sets on a plate of its own, beside the plates every variant has: (variant, the text, the plate). The closest is
# 4.58:1, Empire's name on its frame.
PLATES = {"starbase": (("federation", "text", "border_dim"), ("empire", "ink", "border"), ("empire", "stale", "border_dim"),
                       ("dominion", "ink", "accent_alt"))}
SURFACES = ("bg", "surface", "surface_alt")
TEXT_ROLES = ("text", "text_bright", "text_dim")
SEVERITY_ROLES = ("ok", "warn", "alert")


def _ruled(theme_id: str, variant_id: str) -> tuple[dict[str, str], dict[str, str]]:
    """A variant's colour roles and its extra tokens, the alpha bytes cut off the roles."""
    variant = themes.get_theme(theme_id).variant(variant_id)
    return {role: value[:7] for role, value in variant.colors.items()}, variant.extras


@pytest.mark.parametrize(("theme_id", "variant_id"), RULED)
def test_text_and_stale_read_on_every_dashboard_surface(theme_id: str, variant_id: str) -> None:
    colors, _ = _ruled(theme_id, variant_id)
    for role in (*TEXT_ROLES, "stale"):
        for surface in SURFACES:
            assert colour.contrast_ratio(colors[role], colors[surface]) >= 4.5, (role, surface)


@pytest.mark.parametrize(("theme_id", "variant_id"), RULED)
def test_text_on_a_plate_reads(theme_id: str, variant_id: str) -> None:
    """Ink sits on a plate in a severity colour, the stale one or the accent; an info chip and a button name the text on
    their own plate; PLATES names what one variant alone does: the keys Federation has not selected, the name on Empire's
    frame and on the same frame powered down, and the multiplier in Dominion's Cost card."""
    colors, tokens = _ruled(theme_id, variant_id)
    for role in (*SEVERITY_ROLES, "stale", "accent"):
        assert colour.contrast_ratio(tokens["ink"], colors[role]) >= 4.5, role
    for plate in ("chip", "button"):
        assert colour.contrast_ratio(tokens[f"{plate}_text"], tokens[plate]) >= 4.5, plate
    for own, text, plate in PLATES[theme_id]:
        if own == variant_id:
            assert colour.contrast_ratio({**tokens, **colors}[text], colors[plate]) >= 4.5, (text, plate)


@pytest.mark.parametrize(("theme_id", "variant_id"), RULED)
def test_ok_warn_and_alert_are_distinct_and_show_on_the_card_and_the_track(theme_id: str, variant_id: str) -> None:
    colors, _ = _ruled(theme_id, variant_id)
    for first, second in (("ok", "warn"), ("ok", "alert"), ("warn", "alert")):
        assert colour.delta_e76(colors[first], colors[second]) >= 25, (first, second)
    for role in SEVERITY_ROLES:
        for backdrop in ("surface", "track"):
            assert colour.contrast_ratio(colors[role], colors[backdrop]) >= 3.0, (role, backdrop)
    assert colour.contrast_ratio(colors["border"], colors["bg"]) >= 3.0


@pytest.mark.parametrize(("theme_id", "variant_id"), RULED)
def test_stale_is_clear_of_every_live_colour_and_the_second_accent_of_a_warning(theme_id: str, variant_id: str) -> None:
    colors, _ = _ruled(theme_id, variant_id)
    for role in (*TEXT_ROLES, *SEVERITY_ROLES, "accent", "accent_alt"):
        assert colour.delta_e76(colors["stale"], colors[role]) >= 25, role
    for role in ("warn", "alert"):
        assert colour.delta_e76(colors["accent_alt"], colors[role]) >= 20, role


def test_federations_chrome_takes_black_ink_and_stays_clear_of_its_states(shipped: dict[str, themes.Theme]) -> None:
    """Federation alone prints on coloured chrome. Its border draws the daily bars too, so stale keeps clear of it; and its
    warning keeps clear of the orange chrome."""
    variant = shipped["starbase"].variant("federation")
    colors, tokens = variant.colors, variant.extras
    chrome = [tokens[f"chrome_{n}"] for n in range(1, 7)]
    assert {colors["accent"], colors["accent_alt"], colors["border"], colors["text"]} <= set(chrome)
    assert tokens["ink"] == "#000000"
    for value in chrome:
        assert colour.contrast_ratio(tokens["ink"], value) >= 4.5, value
    assert colour.delta_e76(colors["warn"], colors["accent"]) >= 25
    assert colour.delta_e76(colors["stale"], colors["border"]) >= 25


# The colours of the approved look: each variant's roles in ROLES' order, then its own tokens by name.
APPROVED_STARBASE = {
    "federation": (
        "#000000 #08080e #12121c #9999cc #4c4c66 #ffcc99 #ffffff #c6a07a "
        "#ff9900 #cc99cc #99ccff #ffdd33 #ff3300 #262638 #ff990040 #a0a0a4",
        "ink #000000 chip #ff9966 chip_text #000000 button #ff9900 button_text #000000 "
        "chrome_1 #ff9900 chrome_2 #cc99cc chrome_3 #9999cc chrome_4 #ff9966 chrome_5 #cc6666 chrome_6 #ffcc99"),
    "empire": (
        "#000000 #060202 #140504 #e6200f #7c0b06 #e37a3f #ff9524 #c26a3e "
        "#ff8c1a #5a2b12 #ff8c1a #ffdd1f #ff4040 #58100a #ff8c1a40 #a9aaac",
        "ink #000000 chip #58100a chip_text #e37a3f button #58100a button_text #e37a3f"),
    "republic": (
        "#000000 #020807 #081a16 #14c8d4 #0c6670 #a9e4c6 #effff7 #6aae90 "
        "#f05a92 #7bc6a6 #43cc88 #f3b13d #ff5b3b #0c2c24 #14c8d440 #9ca5a2",
        "ink #000000 chip #7bc6a6 chip_text #000000 button #0b5c37 button_text #a9e4c6 key_mid #409274 key_deep #0b5c37"),
    "dominion": (
        "#2a2630 #000000 #1c1836 #7d72ea #463f7e #dcf2e0 #f3fdf5 #a9c4b0 "
        "#9cfcb2 #f872dc #9cfcb2 #ffcc33 #ff4d3d #123325 #9cfcb240 #ab9db8",
        "ink #000000 chip #1c1836 chip_text #dcf2e0 button #1c1836 button_text #f3fdf5 wall_tint #353041 bevel #3b3644 "
        "spine_mid #2f9064 spine_low #1d5a3f spine_base #0a2619 rib #47414f flange #4a4453 recess #1a171f "
        "off_mid #5a5464 off_low #3e3946 off_base #141217"),
}


@pytest.mark.parametrize("variant_id", STARBASE_IDS)
def test_starbase_keeps_the_colours_that_were_approved(variant_id: str, shipped: dict[str, themes.Theme]) -> None:
    """The rules above let a colour drift within them. The owner approved these values, so a change here is a decision, not a
    repair."""
    variant = shipped["starbase"].variant(variant_id)
    roles, tokens = APPROVED_STARBASE[variant_id]
    assert [variant.colors[role] for role in ROLES] == roles.split()
    names, values = tokens.split()[::2], tokens.split()[1::2]
    assert {name: value for name, value in variant.extras.items() if not name.startswith("face_")} \
        == dict(zip(names, values, strict=True))


def test_starbase_tokens_are_whole_in_every_variant(shipped: dict[str, themes.Theme]) -> None:
    """Every variant has the shared tokens, every token is a colour but the two faces, and no token hides behind a colour
    role of its name."""
    shared = {"face_display", "face_body", "ink", "chip", "chip_text", "button", "button_text"}
    for variant in shipped["starbase"].variants:
        assert shared <= set(variant.extras), variant.id
        assert not set(variant.extras) & set(variant.colors), variant.id
        for name, value in variant.extras.items():
            assert name.startswith("face_") or HEX.fullmatch(value), (variant.id, name)


# ── Overseer: the colour rules, in every variant (#75) ────────────────────────

# The rules design/mockups/overseer/check_palette.py printed for the approved mockups, 239 in all: 14 for the grey case, 45 for
# each variant. Its numbers are kept: words 4.5:1, graphics 3:1, states 25 dE apart, decoration 20 dE from a warning.
WORDS, GRAPHIC, APART, DECORATION, NOSTROMO_FLOOR = 4.5, 3.0, 25.0, 20.0, 12.0
OVERSEER_VARIANTS = [pytest.param(variant.id, id=variant.id) for variant in themes.all_themes()["overseer"].variants]
LIVE_ROLES = (*SEVERITY_ROLES, "accent", *TEXT_ROLES)
TASKBARS = {"dark": "#202020", "light": "#f3f3f3"}            # Windows 11's taskbar, dark and light
# The grey case, one set for all five (round 4, Chris, 2026-12-17: 25% darker); the ink on it is unchanged.
OVERSEER_CHROME = {"frame": "#3a3a3a", "frame_hi": "#9f9f9f", "frame_lo": "#1c1c1c", "seam": "#222222", "bezel": "#090909",
                   "inside": "#0a0908", "print": "#efefeb", "print_dim": "#cacac6", "led_off": "#2c2c2c", "key": "#454545"}


def _overseer(variant_id: str) -> dict[str, str]:
    """A variant's sixteen roles, the alpha bytes cut off, and its own tokens (plate_ink and the screen's three)."""
    variant = themes.all_themes()["overseer"].variant(variant_id)
    return {**variant.extras, **{role: value[:7] for role, value in variant.colors.items()}}


def _chrome() -> dict[str, str]:
    return {name: value for name, value in themes.all_themes()["overseer"].extras["chrome"].items() if name != "note"}


def _spread(value: str) -> int:
    channels = bytes.fromhex(value[1:7])
    return max(channels) - min(channels)


def test_overseers_grey_case_is_the_darker_set_and_its_print_reads() -> None:
    """The case is the same in every variant. Its printing reads on the metal, and the metal's edge shows on both taskbars."""
    chrome = _chrome()
    assert chrome == OVERSEER_CHROME
    for ink in ("print", "print_dim"):
        assert colour.contrast_ratio(chrome[ink], chrome["frame"]) >= WORDS, ink
        assert _spread(chrome[ink]) <= 8, ink                  # neutral or off-white
    assert colour.contrast_ratio(chrome["frame_hi"], TASKBARS["dark"]) >= GRAPHIC
    for edge in ("frame", "frame_lo"):
        assert colour.contrast_ratio(chrome[edge], TASKBARS["light"]) >= GRAPHIC, edge
    for grey in ("frame", "frame_hi", "frame_lo", "seam", "bezel", "led_off", "key"):
        assert _spread(chrome[grey]) == 0, grey                 # a neutral grey


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseers_words_read_on_the_screens_brightest_point_and_on_every_surface(variant_id: str) -> None:
    """screen_hi is the brightest point of the textured screen, under its light: words sit on it as well as on the flat
    colours. ok carries the word LIVE, and alert the hover card's small words, so both are held to the words' floor."""
    c = _overseer(variant_id)
    for role in (*TEXT_ROLES, "ok", "alert", "stale"):
        assert colour.contrast_ratio(c[role], c["screen_hi"]) >= WORDS, role
    for role in (*TEXT_ROLES, "stale"):
        for surface in SURFACES:
            assert colour.contrast_ratio(c[role], c[surface]) >= WORDS, (role, surface)


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseers_graphics_show_on_the_screen_the_card_the_track_and_the_metal(variant_id: str) -> None:
    c, chrome = _overseer(variant_id), _chrome()
    for role in ("warn", "alert", "accent", "border"):
        assert colour.contrast_ratio(c[role], c["screen_hi"]) >= GRAPHIC, role
    assert colour.contrast_ratio(c["border"], c["bg"]) >= GRAPHIC
    for role in SEVERITY_ROLES:
        for backdrop in ("surface", "track"):
            assert colour.contrast_ratio(c[role], c[backdrop]) >= GRAPHIC, (role, backdrop)
    for lamp in (*SEVERITY_ROLES, "stale"):
        assert colour.contrast_ratio(c[lamp], chrome["bezel"]) >= GRAPHIC, lamp     # the link lamp in its hole
    assert colour.contrast_ratio(c["ok"], chrome["frame"]) >= GRAPHIC                 # the knob's lit tick


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseers_screen_has_a_light_and_a_rim(variant_id: str) -> None:
    c = _overseer(variant_id)
    assert colour.contrast_ratio(c["screen_hi"], c["screen_plateau"]) >= 1.05
    assert colour.relative_luminance(c["screen_plateau"]) / max(colour.relative_luminance(c["screen_edge"]), 1e-6) >= 3.0


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseers_states_stay_apart_and_decoration_is_no_warning(variant_id: str) -> None:
    c = _overseer(variant_id)
    for first, second in (("ok", "warn"), ("ok", "alert"), ("warn", "alert")):
        assert colour.delta_e76(c[first], c[second]) >= APART, (first, second)
    for role in LIVE_ROLES:
        assert colour.delta_e76(c["stale"], c[role]) >= APART, role
    for role in ("warn", "alert"):
        assert colour.delta_e76(c["accent_alt"], c[role]) >= DECORATION, role


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseers_ink_reads_on_every_plate(variant_id: str) -> None:
    c = _overseer(variant_id)
    plates = themes.all_themes()["overseer"].extras["plates"]
    assert plates == ["accent", "warn", "alert", "stale"]
    for plate in plates:
        assert colour.contrast_ratio(c["plate_ink"], c[plate]) >= WORDS, plate


def test_overseer_has_one_critical_yellow_and_one_stale_grey() -> None:
    """Critical reads the same in every colour; a warning may take the variant's own orange (Boy's is redder, clear of its
    amber)."""
    variants = themes.all_themes()["overseer"].variants
    assert {variant.colors["alert"] for variant in variants} == {"#ffe600"}
    assert {variant.colors["stale"] for variant in variants} == {"#cfd1d3"}
    assert {variant.id: variant.colors["warn"] for variant in variants if variant.colors["warn"] != "#ffa41c"} \
        == {"boy": "#ff7b40"}


def test_only_the_accepted_variant_sits_close_to_a_nostromo_text(shipped: dict[str, themes.Theme]) -> None:
    """A variant's text stays 12 dE from every Nostromo phosphor, so the two themes do not pass for each other. Boy's amber is
    8.7 dE from Nostromo's, which Chris accepted (extras.accepted): the case and the screen carry the difference."""
    overseer = shipped["overseer"]
    nostromo = [variant.colors["text"] for variant in shipped["nostromo"].variants]
    near = {variant.id: min(colour.delta_e76(variant.colors["text"], text) for text in nostromo)
            for variant in overseer.variants}
    assert {variant_id for variant_id, value in near.items() if value < NOSTROMO_FLOOR} == set(overseer.extras["accepted"])
    assert set(overseer.extras["accepted"]) == {"boy"} and near["boy"] == pytest.approx(8.7, abs=0.05)


# The colours of the approved look: each variant's roles in ROLES' order, then its own tokens by name.
APPROVED_OVERSEER = {
    "boy": ("#0d0800 #513000 #6c4000 #db9403 #b16f00 #ffb642 #ffeabb #ffb642 "
            "#ffb642 #a5762d #ffb642 #ff7b40 #ffe600 #261000 #ffb64233 #cfd1d3",
            "plate_ink #0d0800 screen_plateau #241d0b screen_edge #070502 screen_hi #413722"),
    "pip": ("#040b03 #184416 #205a1d #00c400 #009a00 #14ff17 #d0ffcb #00e900 "
            "#14ff17 #009c03 #14ff17 #ffa41c #ffe600 #001f00 #14ff1733 #cfd1d3",
            "plate_ink #040b03 screen_plateau #184416 screen_edge #010301 screen_hi #2c5f2b"),
    "rocket": ("#0f0504 #3a1210 #4a1915 #e5847c #b55d53 #f97872 #ffb3a9 #f97872 "
               "#e24953 #b8202a #f97872 #ffa41c #ffe600 #2f0503 #f9787233 #cfd1d3",
               "plate_ink #0f0504 screen_plateau #3a1210 screen_edge #050201 screen_hi #542a29"),
    "hotrod": ("#0e050b #582243 #752d59 #dc80bc #b45c96 #ffa0dd #ffcaf3 #ffa0dd "
               "#ffa0dd #a76990 #ffa0dd #ffa41c #ffe600 #2c0220 #ffa0dd33 #cfd1d3",
               "plate_ink #0e050b screen_plateau #582243 screen_edge #040203 screen_hi #6f3b5b"),
    "tesla": ("#02050c #0f1d4b #142764 #6785ce #4864a9 #83a3ee #aecbff #83a3ee "
              "#7695df #697fb1 #83a3ee #ffa41c #ffe600 #071335 #83a3ee33 #cfd1d3",
              "plate_ink #02050c screen_plateau #0f1d4b screen_edge #010104 screen_hi #293762"),
}


@pytest.mark.parametrize("variant_id", OVERSEER_VARIANTS)
def test_overseer_keeps_the_colours_that_were_approved(variant_id: str, shipped: dict[str, themes.Theme]) -> None:
    """The rules above let a colour drift within them. Chris approved these values with the mockups (#74, rounds 1 and 2),
    so a change here is a decision, not a repair."""
    variant = shipped["overseer"].variant(variant_id)
    roles, tokens = APPROVED_OVERSEER[variant_id]
    assert [variant.colors[role] for role in ROLES] == roles.split()
    assert set(variant.colors) == set(ROLES)
    names, values = tokens.split()[::2], tokens.split()[1::2]
    assert variant.extras == dict(zip(names, values, strict=True))
    assert (variant.mode, variant.default) == ("dark", variant_id == "boy")


def test_overseer_under_the_fallback_sheet_keeps_that_sheets_own_names(shipped: dict[str, themes.Theme]) -> None:
    """Until Overseer has a stylesheet of its own, the page shows it with Nostromo's (app.js, FALLBACK_CSS) under its
    variables. A token named as one of that sheet's own aliases would repaint it, so Overseer has none."""
    css = (SHIPPED.parent / "webui" / "themes" / "nostromo.css").read_text(encoding="utf-8")
    root = re.search(r"^:root \{(.*?)^\}", css, re.S | re.M)
    assert root is not None
    aliases = set(re.findall(r"^\s*(--[a-z0-9-]+):", root.group(1), re.M))
    assert {"--plate", "--main", "--ghost", "--ink"} <= aliases
    roles = {"--" + role.replace("_", "-") for role in ROLES}
    for variant in shipped["overseer"].variants:
        assert not set(themes.css_variables(shipped["overseer"], variant)) & aliases - roles, variant.id


# ── The usable system accent ──────────────────────────────────────────────────

# The 48 swatches of Windows Settings > Personalization > Colors.
WINDOWS_SWATCHES = (
    "#ffb900 #ff8c00 #f7630c #ca5010 #da3b01 #ef6950 #d13438 #ff4343 "
    "#e74856 #e81123 #ea005e #c30052 #e3008c #bf0077 #c239b3 #9a0089 "
    "#0078d4 #0063b1 #8e8cd8 #6b69d6 #8764b8 #744da9 #b146c2 #881798 "
    "#0099bc #2d7d9a #00b7c3 #038387 #00b294 #018574 #00cc6a #10893e "
    "#7a7574 #5d5a58 #68768a #515c6b #567c73 #486860 #498205 #107c10 "
    "#767676 #4c4a48 #69797e #4a5459 #647c64 #525e54 #847545 #7e735f"
).split()


def _system(accent: str, mode: str) -> tuple[themes.Theme, themes.Variant]:
    settings = {"theme_id": "gates", "theme_variant": "system", "theme_mode": mode}
    return themes.resolve(settings, accent_provider=lambda: accent)


def _severity(theme: themes.Theme, variant: themes.Variant) -> dict[str, str]:
    """Every colour that means ok, warn, alert or stale in this variant's mode."""
    tokens = theme.extras["modes"][variant.mode]
    found = {role: variant.colors[role] for role in ("ok", "warn", "alert", "stale")}
    found.update({name: tokens[name] for name in ("usage_warn", "usage_alert")})
    return {name: value[:7] for name, value in found.items()}


def _cards(theme: themes.Theme, variant: themes.Variant) -> dict[str, str]:
    """What the usage bars and marks are drawn on: the widget card and the dashboard card."""
    return {"widget": theme.extras["modes"][variant.mode]["widget_bg"][:7], "surface": variant.colors["surface"]}


def test_there_are_48_stock_windows_swatches() -> None:
    assert len(WINDOWS_SWATCHES) == 48 and len(set(WINDOWS_SWATCHES)) == 48


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_no_stock_windows_accent_draws_normal_usage_in_a_severity_colour(mode: str) -> None:
    """The accent colours normal-severity fills. With the owner's red (#d0000c) a 12 % bar was the colour of a
    93 % one. Whatever Windows hands over, the fill stays 25 dE76 away from ok, warn, alert, the two usage
    bar colours and stale, and the chrome accent and the fill both reach 3:1 on the cards."""
    json_accent = themes.get_theme("gates").variant(f"system-{mode}").colors["accent"]
    kept = 0
    for swatch in WINDOWS_SWATCHES:
        theme, variant = _system(swatch, mode)
        fill, chrome = variant.extras["accent_fill"], variant.colors["accent"]
        assert fill in (chrome, json_accent), (swatch, mode)
        kept += fill == chrome
        for name, severity in _severity(theme, variant).items():
            assert colour.delta_e76(fill, severity) >= 25, (swatch, mode, name)
        for name, card in _cards(theme, variant).items():
            assert colour.contrast_ratio(fill, card) >= 3.0, (swatch, mode, name)
            assert colour.contrast_ratio(chrome, card) >= 3.0, (swatch, mode, name)
        for key in ("accent_soft", "accent_tint"):
            assert variant.extras[key].startswith(fill), (swatch, mode, key)
        assert variant.colors["glow"].startswith(chrome), (swatch, mode)
    assert 10 < kept < 48          # most reds, oranges, greens and greys fall back; the blues and purples stay


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_the_json_system_accent_is_itself_clear_of_every_severity_colour(mode: str) -> None:
    theme = themes.get_theme("gates")
    variant = theme.variant(f"system-{mode}")
    for name, severity in _severity(theme, variant).items():
        assert colour.delta_e76(variant.colors["accent"], severity) >= 25, name


def test_a_separated_accent_is_its_own_fill_and_a_colliding_one_falls_back_to_the_json_accent() -> None:
    _, blue = _system("#0078d4", "light")
    assert blue.extras["accent_fill"] == blue.colors["accent"] == "#0078d4"
    _, red_dark = _system("#d0000c", "dark")
    assert (red_dark.colors["accent"], red_dark.extras["accent_fill"]) == ("#ff5145", "#60cdff")
    _, red_light = _system("#d0000c", "light")
    assert (red_light.colors["accent"], red_light.extras["accent_fill"]) == ("#d0000c", "#0067c0")
    # the tints behind a fill follow the fill, the glow of the selection follows the chrome accent
    assert red_dark.extras["accent_soft"] == "#60cdff24" and red_dark.extras["accent_tint"] == "#60cdff14"
    assert red_dark.colors["glow"] == "#ff51455c"
    assert red_dark.colors["accent_alt"] == "#519ec1"       # the second series is drawn from the fill, like the first


@pytest.mark.parametrize("variant_id", [f"{a}-{m}" for a in ACCENTS if a != "system" for m in ("dark", "light")])
def test_the_designed_accents_are_inside_the_bounds_and_the_lift_leaves_them_alone(
    variant_id: str, shipped: dict[str, themes.Theme]
) -> None:
    variant = shipped["gates"].variant(variant_id)
    cards = [variant.colors["surface"], shipped["gates"].extras["modes"][variant.mode]["widget_bg"]]
    assert colour.lift_accent(variant.colors["accent"], variant.mode, cards) == variant.colors["accent"]


def test_gates_css_defaults_to_the_json_accents() -> None:
    """Before /api/state answers, the stylesheet shows the system variants' own values."""
    css = (SHIPPED.parent / "webui" / "themes" / "gates.css").read_text(encoding="utf-8")
    for mode in ("dark", "light"):
        accent = themes.get_theme("gates").variant(f"system-{mode}").colors["accent"]
        assert f"--accent: {accent};" in css and f"--accent-fill: {accent};" in css, mode


# ── Fonts ─────────────────────────────────────────────────────────────────────

def _is_bundled(family: str) -> bool:
    return (FONTS / re.sub(r"[^0-9a-z]", "", family.lower())).is_dir()


@pytest.mark.parametrize("theme_id", THEME_IDS)
@pytest.mark.parametrize("role", FONT_ROLES)
def test_font_path_finds_a_file_for_every_role_of_every_theme(
    theme_id: str, role: str, shipped: dict[str, themes.Theme]
) -> None:
    theme = shipped[theme_id]
    path = themes.font_path(theme, role)
    if path is None and not _is_bundled(theme.fonts[role]["family"]):
        family = theme.fonts[role]["family"]
        pytest.skip(f"Windows font {family!r} is not installed on this machine")
    assert path is not None and path.is_file(), f"{theme_id}/{role}"


@pytest.mark.parametrize("theme_id", THEME_IDS)
def test_resolved_font_files_load_as_truetype(
    theme_id: str, shipped: dict[str, themes.Theme]
) -> None:
    for role in FONT_ROLES:
        path = themes.font_path(shipped[theme_id], role)
        if path is not None:
            assert ImageFont.truetype(str(path), 12) is not None


@pytest.mark.parametrize(
    ("theme_id", "role", "weight", "file_name"),
    [
        ("nostromo", "body", "regular", "IBMPlexMono-Regular.ttf"),
        ("nostromo", "body", "semibold", "IBMPlexMono-SemiBold.ttf"),
        ("nostromo", "body", "bold", "IBMPlexMono-SemiBold.ttf"),  # no bold face: nearest heavier
        ("nostromo", "body", "medium", "IBMPlexMono-Regular.ttf"),  # CSS looks at 400 before 600
        ("nostromo", "display", "bold", "Michroma-Regular.ttf"),  # one face serves every weight
        ("nostromo", "mono", "semibold", "VT323-Regular.ttf"),
        ("night_city", "display", "regular", "ChakraPetch-Medium.ttf"),
        ("night_city", "display", "semibold", "ChakraPetch-SemiBold.ttf"),
        ("night_city", "display", "bold", "ChakraPetch-Bold.ttf"),
        ("night_city", "body", "regular", "Rajdhani-Medium.ttf"),
        ("night_city", "body", "bold", "Rajdhani-Bold.ttf"),
        ("night_city", "mono", "bold", "ShareTechMono-Regular.ttf"),
        ("overseer", "display", "semibold", "AzeretMono-wght.ttf"),  # one variable face: the skin sets its weight
        ("overseer", "mono", "regular", "AzeretMono-wght.ttf"),
        ("overseer", "body", "regular", "IBMPlexSansCondensed-Medium.ttf"),  # no 400: CSS looks at 500 first
        ("overseer", "body", "medium", "IBMPlexSansCondensed-Medium.ttf"),
        ("overseer", "body", "semibold", "IBMPlexSansCondensed-SemiBold.ttf"),
        ("overseer", "body", "bold", "IBMPlexSansCondensed-Bold.ttf"),
    ],
)
def test_font_weights_pick_the_css_matching_bundled_face(
    theme_id: str, role: str, weight: str, file_name: str, shipped: dict[str, themes.Theme]
) -> None:
    path = themes.font_path(shipped[theme_id], role, weight)
    assert path is not None and path.name == file_name
    assert path.parent.parent == FONTS


@pytest.mark.parametrize(
    ("family", "weight", "file_name"),
    [
        ("Segoe UI Variable Display", "semibold", "SegUIVar.ttf"),
        ("Segoe UI Variable Text", "regular", "SegUIVar.ttf"),
        ("Cascadia Mono", "bold", "CascadiaMono.ttf"),
        ("Segoe Fluent Icons", "regular", "SegoeIcons.ttf"),
        ("Consolas", "regular", "consola.ttf"),
        ("Consolas", "bold", "consolab.ttf"),
    ],
)
def test_windows_fonts_resolve_by_family_name(family: str, weight: str, file_name: str) -> None:
    path = themes.family_font_path(family, weight)
    if path is None:
        pytest.skip(f"Windows font {family!r} is not installed on this machine")
    assert path.name == file_name
    assert path.parent.name == "Fonts"
    assert path.is_file()


def test_fallback_paths_follow_the_json_order_and_skip_a_family_found_nowhere(
    shipped: dict[str, themes.Theme], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    night_city = shipped["night_city"]
    assert night_city.fonts["mono"]["fallback"] == ["Consolas", "IBM Plex Mono"]
    consolas = themes.family_font_path("Consolas")
    expected = ([consolas] if consolas is not None else []) + [FONTS / "ibmplexmono" / "IBMPlexMono-Regular.ttf"]
    assert list(themes.fallback_paths(night_city, "mono")) == expected
    assert themes.fallback_paths(night_city, "body") == ()
    assert all(themes.fallback_paths(shipped[theme_id], role) == ()
               for theme_id in THEME_IDS if theme_id != "night_city" for role in FONT_ROLES)
    monkeypatch.setattr(themes, "_windows_fonts_dir", lambda: tmp_path)
    with caplog.at_level(logging.WARNING, logger="usage_monitor.themes"):
        for _ in range(2):
            assert [path.name for path in themes.fallback_paths(night_city, "mono")] == ["IBMPlexMono-Regular.ttf"]
    notes = [record.getMessage() for record in caplog.records if "'Consolas'" in record.getMessage()]
    assert len(notes) == 1                                       # logged once


def test_night_citys_page_and_widgets_take_missing_letters_from_the_same_face(shipped: dict[str, themes.Theme]) -> None:
    """The widgets' first fallback is the face the dashboard falls to after Share Tech Mono, in both of its stacks
    (the server's --font-mono and the stylesheet's --f-data), so both draw Turkish letters from Consolas."""
    night_city = shipped["night_city"]
    first = night_city.fonts["mono"]["fallback"][0]
    stack = themes.css_variables(night_city, night_city.variant(None))["--font-mono"]
    families = [part.strip().strip('"') for part in stack.split(",")]
    assert families[:2] == [night_city.fonts["mono"]["family"], first]
    css = (SHIPPED.parent / "webui" / "themes" / "night_city.css").read_text(encoding="utf-8")
    data = re.search(r"--f-data:\s*var\(--font-mono,[^)]*\),\s*([^,;]+)", css)
    assert data is not None and data.group(1).strip().strip('"') == first


@pytest.mark.parametrize(("stem", "weight"), [
    ("TitilliumWeb-SemiBoldItalic", 600), ("TitilliumWeb-BoldItalic", 700), ("TitilliumWeb-Italic", 400),
    ("ChakraPetch-SemiBold", 600), ("IBMPlexMono-Regular", 400), ("Antonio-Variable", 400)])
def test_a_files_weight_is_read_from_its_name_italic_or_not(stem: str, weight: int) -> None:
    assert themes._face_weight(stem) == weight


# ── A face per variant (#61) ──────────────────────────────────────────────────

# Every variant that is set in a face of its own, with the roles it names one for.
FACED = [pytest.param(theme_id, variant.id, role, id=f"{theme_id}-{variant.id}-{role}")
         for theme_id, theme in themes.all_themes().items() for variant in theme.variants
         for role in FONT_ROLES if f"face_{role}" in variant.extras]


@pytest.mark.parametrize("weight", [400, 500, 600, 700, 800])
@pytest.mark.parametrize(("theme_id", "variant_id", "role"), FACED)
def test_every_variants_own_face_resolves_to_a_bundled_file_and_loads(
    theme_id: str, variant_id: str, role: str, weight: int, shipped: dict[str, themes.Theme]
) -> None:
    theme = shipped[theme_id]
    variant = theme.variant(variant_id)
    face = themes.variant_face(theme, variant, role, weight)
    assert face is not None and face.path.parent == FONTS / themes._family_key(variant.extras[f"face_{role}"])
    assert dict(face.axes)["wght"] == weight
    wanted = theme.extras.get("faces", {}).get(variant.extras[f"face_{role}"], {}).get("letters_from", {})
    assert {letters: lender.path.parent.name for letters, lender in face.lenders} \
        == {letters: themes._family_key(family) for family, letters in wanted.items()}
    for found in (face, *(lender for _letters, lender in face.lenders)):
        assert ImageFont.truetype(str(found.path), 12) is not None
        assert (found.path.parent / "OFL.txt").is_file()


def test_each_starbase_variant_is_set_in_the_face_its_design_gives_it(shipped: dict[str, themes.Theme]) -> None:
    theme = shipped["starbase"]
    found = {variant.id: themes.variant_face(theme, variant, "display", "bold") for variant in theme.variants}
    assert {variant_id: face.path.name for variant_id, face in found.items()} == {
        "federation": "Antonio-Variable.ttf", "empire": "Kufam-Variable.ttf",
        "republic": "TitilliumWeb-BoldItalic.ttf", "dominion": "MartianMono-Variable.ttf"}
    assert [variant_id for variant_id, face in found.items() if face.digit_cells] == ["federation"]
    assert dict(found["dominion"].axes) == {"wght": 700.0, "wdth": 75.0}
    (letters, oxanium), = found["empire"].lenders
    assert (letters, oxanium.path.name, oxanium.axes) == ("Vv", "Oxanium-Variable.ttf", (("wght", 700.0),))
    assert themes.variant_face(theme, theme.variant("republic"), "body", 600).path.name == "TitilliumWeb-SemiBoldItalic.ttf"
    assert {themes.variant_face(theme, variant, "mono", 600).path.name for variant in theme.variants} \
        == {"IBMPlexMono-SemiBold.ttf"}


def test_a_variant_without_a_face_of_its_own_takes_the_themes(shipped: dict[str, themes.Theme]) -> None:
    nostromo = shipped["nostromo"]
    for role in FONT_ROLES:
        face = themes.variant_face(nostromo, nostromo.variant("red"), role, "semibold")
        assert face is not None and face.path == themes.font_path(nostromo, role, "semibold")
        assert (face.lenders, face.digit_cells) == ((), False)


def test_a_variant_face_found_nowhere_is_none_a_missing_lender_is_left_out_and_each_is_logged_once(
    shipped: dict[str, themes.Theme], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A damaged install draws Empire's V as U: the log says why."""
    theme = shipped["starbase"]
    empire = theme.variant("empire")
    found = themes.family_font_path
    with caplog.at_level(logging.WARNING, logger="usage_monitor.themes"):
        assert themes.variant_face(theme, empire, "display").lenders and not caplog.records
        monkeypatch.setattr(themes, "family_font_path", lambda name, weight: None if name == "Oxanium" else found(name, weight))
        for role in ("display", "body", "display"):
            face = themes.variant_face(theme, empire, role)
            assert face is not None and face.path.name == "Kufam-Variable.ttf" and face.lenders == ()
        monkeypatch.setattr(themes, "family_font_path", lambda name, weight: None)
        assert themes.variant_face(theme, empire, "display") is None and themes.variant_face(theme, empire, "body") is None
    assert [record.getMessage() for record in caplog.records] == [
        "theme starbase: font 'Oxanium' is not installed", "theme starbase: font 'Kufam' is not installed"]


def test_the_page_gets_each_variants_face_in_the_font_variables(shipped: dict[str, themes.Theme]) -> None:
    theme = shipped["starbase"]
    for variant_id, family in (("federation", "Antonio"), ("empire", "Kufam"), ("republic", "Titillium Web"),
                               ("dominion", "Martian Mono")):
        css = themes.css_variables(theme, theme.variant(variant_id))
        assert css["--font-display"] == css["--font-body"] == f'"{family}", system-ui, sans-serif'
        assert css["--font-mono"] == '"IBM Plex Mono", Consolas, monospace'
        assert not {"--radius", "--radius-control", "--chamfer", "--stroke"} & set(css), "a size here reaches all four"


def test_starbase_under_the_fallback_sheet_keeps_that_sheets_own_names(shipped: dict[str, themes.Theme]) -> None:
    """A theme whose stylesheet is missing or fails to load is shown with Nostromo's (app.js, FALLBACK_CSS), under its own
    variables. A token named as one of that sheet's own aliases would repaint it (a "plate" in Federation's peach would
    be the whole page), so Starbase has none but ink, black on both."""
    css = (SHIPPED.parent / "webui" / "themes" / "nostromo.css").read_text(encoding="utf-8")
    root = re.search(r"^:root \{(.*?)^\}", css, re.S | re.M)
    assert root is not None
    aliases = set(re.findall(r"^\s*(--[a-z0-9-]+):", root.group(1), re.M))
    assert {"--plate", "--main", "--ghost"} <= aliases
    roles = {"--" + role.replace("_", "-") for role in ROLES}
    for variant in shipped["starbase"].variants:
        assert set(themes.css_variables(shipped["starbase"], variant)) & aliases - roles == {"--ink"}, variant.id


def test_unknown_families_and_roles_give_none(shipped: dict[str, themes.Theme]) -> None:
    assert themes.family_font_path("No Such Typeface") is None
    assert themes.family_font_path("") is None
    assert themes.font_path(shipped["gates"], "italic") is None
    odd = dataclasses.replace(
        shipped["nostromo"],
        fonts={**shipped["nostromo"].fonts, "display": {"family": "No Such Typeface"}},
    )
    assert themes.font_path(odd, "display") is None


def test_bundled_fonts_and_themes_come_from_resource_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A frozen build has no repo: the same relative layout under resource_dir() must work."""
    bundle = tmp_path / "bundle"
    font_dir = bundle / "usage_monitor" / "webui" / "fonts" / "michroma"
    theme_dir = bundle / "usage_monitor" / "themes"
    font_dir.mkdir(parents=True)
    theme_dir.mkdir(parents=True)
    shutil.copy(FONTS / "michroma" / "Michroma-Regular.ttf", font_dir)
    shutil.copy(SHIPPED / "nostromo.json", theme_dir)
    monkeypatch.setattr(themes, "resource_dir", lambda: bundle)

    loaded = themes.load_themes()
    assert list(loaded) == ["nostromo"]
    path = themes.font_path(loaded["nostromo"], "display")
    assert path == font_dir / "Michroma-Regular.ttf"
    assert path.is_file()

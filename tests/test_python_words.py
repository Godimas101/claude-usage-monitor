"""The record of Python's own English that the dashboard and the uninstaller show (#102):
tests/fixtures/python_words_english.json, made by tests/python_words.py --record from the code at ff2fa46, before #102 gave
those words codes and the catalog's words.

- the record is the file its recorder made (its sha256, never re-recorded);
- it is whole: every line the code can give a person, found by reading the code (each place a setup line is added or a
  problem returned, each error the server raises, each export error, each status detail code, the report ids, the themes'
  taglines), is said by some case of the record and by the driver now (so a branch the driver stops driving is missed);
- Python says what the record holds: the driver, run now, gives each case's English (and what names its branch) as the record
  has it. Codes and values added beside the words do not count; a line that comes as an object is read by its text.
"""
from __future__ import annotations

import ast
import hashlib
import itertools
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import added_themes
import python_words
from usage_monitor.agent import setup
from usage_monitor.data import analytics, details
from usage_monitor.ui import dashboard, server

REPO = Path(__file__).resolve().parent.parent
# The record as tests/python_words.py --record wrote it on the code at ff2fa46 (its LF form). Never re-recorded.
PYTHON_RECORD_SHA = "962f0aff8fcbadcce33c1ab30464d2359e4a87bd1db852a1a5c4b007aa35302e"
RECORD: dict[str, Any] = json.loads(python_words.RECORD.read_text(encoding="utf-8"))
HOLE = "\x00"                          # in a template: what the code fills in
# The themes the record knows: one added since has its words held to its file (below), not to the record.
RECORDED_THEMES = set(added_themes.RECORDED)


@pytest.fixture(scope="module")
def now() -> list[dict]:
    """The driver's cases as the code answers them now (one run for the module)."""
    return python_words.answers()


def test_the_python_record_is_as_its_recorder_made_it() -> None:
    """The record is never re-recorded or edited: byte for byte (in its LF form) what tests/python_words.py --record wrote on
    the code at ff2fa46, and its cases are in the recorder's shape."""
    data = python_words.RECORD.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == PYTHON_RECORD_SHA, "python_words_english.json is not the file its recorder made"
    assert RECORD["_about"][0].startswith("Python's own English that the dashboard and the uninstaller show")
    names = [case["name"] for case in RECORD["cases"]]
    assert len(names) == len(set(names))


def test_the_recorder_refuses_to_make_the_record_again() -> None:
    with pytest.raises(SystemExit, match="exists: the record is made once"):
        python_words.main(["--record"])


def test_every_run_reads_the_records_windows_accent(monkeypatch: pytest.MonkeyPatch) -> None:
    """/api/themes sends Gates' "system" colours from this PC's Windows accent, and the page record's theme card holds them
    as the record's PC had them: a run reads RECORD_ACCENT, never the PC's own (a CI runner's accent is another), and the
    PC's comes back after."""
    from usage_monitor import themes

    monkeypatch.setattr(themes, "_platform_accent", lambda: "#0078d4")
    with python_words.quiet_machine():
        assert themes._system_accent(None) == python_words.RECORD_ACCENT
        gates = themes.load_themes()["gates"]
        system = themes.live_variant(gates, gates.variant("system-dark"))
        pinned = themes.live_variant(gates, gates.variant("system-dark"), accent_provider=lambda: python_words.RECORD_ACCENT)
        assert system == pinned
    assert themes._system_accent(None) == "#0078d4"


def test_python_says_what_the_record_holds(now: list[dict]) -> None:
    """Every case, run now, names the same branch (a route and status, an action, a format, a detail's code and values, a
    report's ids) and says the same English, line for line, as the record: the cases in the record's order."""
    said = [python_words.record_case(case) for case in now]
    for case in said:
        if case["kind"] == "themes":
            case["english"] = [line for line in case["english"] if line[0].split(".")[0] in RECORDED_THEMES]
    assert [case["name"] for case in said] == [case["name"] for case in RECORD["cases"]]
    differences = [f"{was['name']}:\n  then {json.dumps(was, ensure_ascii=False)[:500]}\n  now  {json.dumps(is_, ensure_ascii=False)[:500]}"
                   for was, is_ in zip(RECORD["cases"], said) if was != is_]
    assert not differences, f"{len(differences)} cases differ:\n" + "\n".join(differences[:10])


# ── The record is whole: the lines the code can say, read from the code ──────────────────────────────────────────

class Templates:
    """The lines an expression of a module can make, as templates: its literal text with HOLE where the code fills in a value.
    A module constant is its value; a local name assigned once in its function is what was assigned; Note(text, ...) is its
    text and _problem(base, code, advice) its base and advice; a choice (x if c else y, x or y) is each side."""

    def __init__(self, module: Any) -> None:
        self.module = module
        self.tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        self.parents = {child: parent for parent in ast.walk(self.tree) for child in ast.iter_child_nodes(parent)}
        self.constants = {target.id for node in self.tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
                          for target in (node.targets if isinstance(node, ast.Assign) else [node.target]) if isinstance(target, ast.Name)}

    @staticmethod
    def called(node: ast.Call, name: str) -> bool:
        """Whether ``node`` calls ``name``, by itself or as a module's (agent_setup.Note: #102 gave server.py's reasons codes)."""
        return (isinstance(node.func, ast.Name) and node.func.id == name) or (
            isinstance(node.func, ast.Attribute) and node.func.attr == name)

    def function(self, node: ast.AST) -> ast.FunctionDef | None:
        while node in self.parents:
            node = self.parents[node]
            if isinstance(node, ast.FunctionDef):
                return node
        return None

    def of(self, node: ast.AST, depth: int = 0) -> list[str]:
        if depth > 8:
            return [HOLE]
        down = depth + 1
        if isinstance(node, ast.Constant):
            return [node.value] if isinstance(node.value, str) else [HOLE]
        if isinstance(node, ast.JoinedStr):
            parts = [[value.value] if isinstance(value, ast.Constant) else self.of(value.value, down) for value in node.values]
            return ["".join(choice) for choice in itertools.product(*parts)]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return [a + b for a in self.of(node.left, down) for b in self.of(node.right, down)]
        if isinstance(node, ast.IfExp):
            return self.of(node.body, down) + self.of(node.orelse, down)
        if isinstance(node, ast.BoolOp):
            return [text for value in node.values for text in self.of(value, down)]
        if isinstance(node, ast.Call) and self.called(node, "Note") and node.args:
            return self.of(node.args[0], down)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_problem" and len(node.args) >= 3:
            return [b + " " + a for b in self.of(node.args[0], down) for a in self.of(node.args[2], down)]
        if isinstance(node, ast.Name):
            if node.id in self.constants and isinstance(getattr(self.module, node.id, None), str):
                return [str(getattr(self.module, node.id))]
            scope = self.function(node)
            assigned = [n.value for n in ast.walk(scope) if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == node.id for t in n.targets)] if scope else []
            if len(assigned) == 1:
                return self.of(assigned[0], down)
        return [HOLE]


def wanted(templates: list[str]) -> Iterator[str]:
    """The templates that hold words of their own (one that is all holes passes a line on, its words come from elsewhere)."""
    for template in templates:
        if template.replace(HOLE, "").strip():
            yield template


def pattern(template: str) -> re.Pattern[str]:
    return re.compile(".*".join(re.escape(part) for part in template.split(HOLE)), re.DOTALL)


def setup_sites() -> list[tuple[str, list[str], bool]]:
    """agent/setup.py's lines for people, as (where, templates, whole): every result[...].append and += (and out["errors"]),
    every refused() and unavailable_status() asked, and what hooks_problem, read_settings, _write_problem, _remove_hooks and
    _ran_reason return. _write_problem's and _ran_reason's go inside a longer line (whole False)."""
    found = Templates(setup)
    sites = []
    for node in ast.walk(found.tree):
        where = f"setup.py:{getattr(node, 'lineno', 0)}"
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "append"
                and isinstance(node.func.value, ast.Subscript) and isinstance(node.func.value.value, ast.Name)
                and node.func.value.value.id in ("result", "out")):
            sites.append((where, found.of(node.args[0]), True))
        elif (isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add) and isinstance(node.target, ast.Subscript)
              and isinstance(node.target.value, ast.Name) and node.target.value.id == "result"):
            items = node.value.elts if isinstance(node.value, ast.List) else [node.value.elt] if isinstance(node.value, ast.ListComp) else [node.value]
            sites += [(where, found.of(item), True) for item in items]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("refused", "unavailable_status"):
            sites.append((where, found.of(node.args[-1]), True))
        elif isinstance(node, ast.Return) and node.value is not None:
            scope = found.function(node)
            name = scope.name if scope else ""
            if name in ("hooks_problem", "read_settings", "_write_problem", "_remove_hooks", "_ran_reason"):
                value = node.value.elts[-1] if isinstance(node.value, ast.Tuple) else node.value
                sites.append((where, found.of(value), name not in ("_write_problem", "_ran_reason")))
    return sites


def server_sites() -> list[tuple[str, list[str], bool]]:
    """ui/server.py's: every _HttpError's message, the internal error's body, and the reason of every setup it refuses."""
    found = Templates(server)
    sites = []
    for node in ast.walk(found.tree):
        where = f"server.py:{getattr(node, 'lineno', 0)}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_HttpError":
            sites.append((where, found.of(node.args[1]), True))
        elif isinstance(node, ast.Dict):
            sites += [(where, found.of(value), True) for key, value in zip(node.keys, node.values)
                      if isinstance(key, ast.Constant) and key.value == "error" and isinstance(value, ast.Constant)]
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("refused", "unavailable_status")
              and isinstance(node.func.value, ast.Name) and node.func.value.id == "agent_setup"):
            sites.append((where, found.of(node.args[-1]), True))
    sites.append(("server.py:KEY_PAGE", [server.KEY_PAGE], True))     # the key page's English (#102: worded by _key_page)
    return sites


def dashboard_sites() -> list[tuple[str, list[str], bool]]:
    """ui/dashboard.py's: every export error the page gets (_export_result's error) and every refusal fetch_export raises."""
    found = Templates(dashboard)
    sites = []
    for node in ast.walk(found.tree):
        where = f"dashboard.py:{getattr(node, 'lineno', 0)}"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_export_result":
            sites += [(where, found.of(keyword.value), True) for keyword in node.keywords if keyword.arg == "error"]
        elif (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and found.function(node) is not None
              and found.function(node).name == "fetch_export"):
            sites.append((where, found.of(node.exc.args[0]), True))
    return sites


def lines_of(cases: list[dict], kinds: tuple[str, ...]) -> list[str]:
    return [text for case in cases if case["kind"] in kinds for _field, text in case.get("english") or []]


def unsaid(sites: list[tuple[str, list[str], bool]], lines: list[str]) -> list[str]:
    """Each site's templates that no line says: whole, a line that is it; else, a line that holds it."""
    missing = []
    for where, templates, whole in sites:
        for template in wanted(templates):
            found = pattern(template)
            if not any((found.fullmatch(line) if whole else found.search(line)) for line in lines):
                missing.append(f"{where}: {template.replace(HOLE, '{}')!r}")
    return missing


@pytest.mark.parametrize("source", ["record", "now"])
def test_the_python_record_is_whole(source: str, now: list[dict]) -> None:
    """Every line the code can give a person, read from the code, is said by some case (in the record, and by the driver
    now): setup.py's (each place a result line is added, each problem returned, each refusal), the server's (each error it
    raises, the internal error, the setup reasons), the export's errors and its save dialog's labels, each status detail code,
    reason and advice, with a next try, the report ids, each theme file's name, tagline and variant names, and the over
    labels of each kind of limit."""
    cases = RECORD["cases"] if source == "record" else [python_words.record_case(case) for case in now]
    setup_lines = lines_of(cases, ("setup-status", "setup", "uninstall"))
    sites = setup_sites()
    assert len(sites) >= 40, len(sites)
    assert unsaid(sites, setup_lines) == []
    sites = server_sites()
    assert len(sites) >= 45, len(sites)
    assert unsaid(sites, lines_of(cases, ("http", "setup-status", "setup"))) == []
    sites = dashboard_sites()
    assert len(sites) >= 8, len(sites)
    assert unsaid(sites, lines_of(cases, ("export",))) == []
    labels = [text for case in cases if case["kind"] == "dialog" for _fmt, text in case["english"]]
    # the dialog's English labels: _EXPORT_FILTERS and the literal in export_filters (#102: _ask_where's labels moved there)
    ask_where = ast.get_source_segment(Path(dashboard.__file__).read_text(encoding="utf-8"),
                                       next(n for n in ast.walk(ast.parse(Path(dashboard.__file__).read_text(encoding="utf-8")))
                                            if isinstance(n, ast.FunctionDef) and n.name == "export_filters")) or ""
    assert sorted(set(labels)) == sorted(set(dashboard._EXPORT_FILTERS.values()) | set(re.findall(r'"(All files \([^"]*\))"', ask_where)))
    # each status detail: every code english() words, every offline reason, every advice, and a next try where one is added
    shown = [case["detail"] for case in cases if case["kind"] == "detail"]
    tree = ast.parse(Path(details.__file__).read_text(encoding="utf-8"))
    english_fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "english")
    codes = {getattr(details, n.comparators[0].id) for n in ast.walk(english_fn) if isinstance(n, ast.Compare)
             and isinstance(n.left, ast.Name) and n.left.id == "code" and isinstance(n.comparators[0], ast.Name)}
    assert len(codes) == 8 and codes <= {d["code"] for d in shown}, codes
    assert set(details._REASONS) | {"http"} <= {d["values"].get("reason") for d in shown if d["code"] == details.OFFLINE}
    assert set(details.ADVICE_TEXT) <= {d["values"].get("advice") for d in shown if d["code"] == details.REFUSED}
    assert {details.RATE_LIMITED, details.OFFLINE} <= {d["code"] for d in shown if details.NEXT_TRY in d["values"]}
    for case in [case for case in cases if case["kind"] == "detail"]:
        assert case["english"] == [["status_detail", details.english(details.Detail(case["detail"]["code"], case["detail"]["values"]))]]
    # the report ids the page words: the folded rows, a folder unknown and a temporary one, effort's default, the comparisons
    ids = {case["part"]: case["ids"] for case in cases if case["kind"] == "report"}
    assert {"other", analytics.UNKNOWN_FOLDER, analytics.TEMP_FOLDER} <= set(ids["by_folder"]) and "other" in ids["by_project"]
    assert "default" in ids["effort"] and "'default'" in Path(analytics.__file__).read_text(encoding="utf-8")
    assert ids["comparisons"] == re.findall(r'\{"key": "([a-z_]+)", ', Path(analytics.__file__).read_text(encoding="utf-8"))
    # each theme file's name, tagline and variant names (the record's: the themes it knows)
    themes = [case for case in cases if case["kind"] == "themes"]
    assert len(themes) == 1
    said = {tuple(line) for line in themes[0]["english"]}
    for path in sorted((REPO / "usage_monitor" / "themes").glob("*.json")):
        if source == "record" and path.stem not in RECORDED_THEMES:
            continue
        theme = json.loads(path.read_text(encoding="utf-8"))
        assert {(f"{theme['id']}.name", theme["name"]), (f"{theme['id']}.tagline", theme["tagline"])} <= said, path.name
        assert {(f"{theme['id']}.{v['id']}", v["name"]) for v in theme["variants"]} <= said, path.name
    # the guard's over labels: the session, the week, a model's week (its label from the model) and a surface's (lowered)
    over = [case["english"] for case in cases if case["kind"] == "over"]
    assert over == [[["session", "session"], ["weekly", "weekly"], ["FABLE WEEKLY", "Fable weekly"],
                     ["CLAUDE CODE WEEKLY", "claude code weekly"]]]

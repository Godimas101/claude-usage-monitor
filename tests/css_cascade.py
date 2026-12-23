"""A small CSS cascade for the tests: which declarations of a theme sheet win on an element, as a browser picks them.

tests/test_webui.py asks it what a look draws in a state its sheet must handle (the LINK lamp in each link state, the
charts' colours on a card that is not live, a rule under a window size), so a test holds what the page shows and not
the text of a rule. The element is given as its path from the root: a list of Node, html first. It knows what the theme
sheets use (type, #id, .class, [attr], [attr="v"], [attr^="v"], :root, :is(), :where(), :not(), :lang(), :nth-child()
with a node's index, :empty and the other states a Node says it is in, ::before and ::after, the descendant and child
combinators, @media on a window's width and height, and :has() over what a Node says lies inside it: Node.inside, each a
chain of nodes from a child down, "> x" a child of it and "x" anything inside it, #82) and never matches what it does not
know (siblings, :nth-child(An+B of S)), so a rule it cannot read is a rule that does not apply. Custom properties are
inherited as computed: a var() is worked out on the element that declares the property, as a browser does.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field

ROOT = 0


@dataclass
class Node:
    tag: str = "div"
    id: str = ""
    classes: tuple[str, ...] = ()
    attrs: dict[str, str] = field(default_factory=dict)
    index: int | None = None          # its place among its parent's children, from 1, when a rule asks
    states: tuple[str, ...] = ()      # pseudo-classes it is in: "empty", "hover", "last-child" ...
    inside: tuple[tuple[Node, ...], ...] = ()   # for :has(): what lies inside it, each a chain from a child down


_SCOPE = Node(tag="", states=("scope",))   # :has()'s own node, its argument matched under it: :scope, and nothing else


def node(spec: str, **attrs: str) -> Node:
    """A Node from a short form: tag#id.class.class, then its attributes (data_x for data-x)."""
    m = re.match(r"([a-z0-9]*)((?:#[\w-]+)?)((?:\.[\w-]+)*)$", spec)
    assert m, spec
    return Node(m.group(1) or "div", m.group(2)[1:], tuple(c for c in m.group(3).split(".") if c),
                {k.replace("_", "-"): v for k, v in attrs.items()})


def _split(text: str, sep: str) -> list[str]:
    """``text`` split at ``sep`` where it is not inside brackets or quotes."""
    parts, depth, quote, start = [], 0, "", 0
    for i, ch in enumerate(text):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    return parts + [text[start:]]


@dataclass
class Rule:
    selectors: list[str]
    decls: list[tuple[str, str, bool]]
    media: str | None
    order: int


def parse(css: str) -> list[Rule]:
    """The style rules of a sheet, those inside @media too, in source order. Other at-rules are left out."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules: list[Rule] = []

    def block(text: str, media: str | None) -> None:
        i = 0
        while i < len(text):
            open_at = text.find("{", i)
            if open_at < 0:
                return
            prelude = text[i:open_at].strip()
            depth, j = 1, open_at + 1
            while depth and j < len(text):
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            body = text[open_at + 1:j - 1]
            if prelude.startswith("@media"):
                block(body, prelude[len("@media"):].strip())
            elif not prelude.startswith("@"):
                decls = []
                for part in _split(body, ";"):
                    name, sep, value = part.partition(":")
                    if sep and name.strip():
                        value = value.strip()
                        important = value.endswith("!important")
                        decls.append((name.strip(), value.removesuffix("!important").strip(), important))
                rules.append(Rule([" ".join(s.split()) for s in _split(prelude, ",") if s.strip()], decls, media, len(rules)))
            i = j

    block(css, None)
    return rules


def media_matches(query: str | None, width: int, height: int, features: dict[str, str] | None = None) -> bool:
    """Whether an @media query holds in a window of ``width`` x ``height`` CSS px. Features other than the window's size are
    looked up in ``features`` ("prefers-reduced-motion": "reduce" ...); one it does not name does not hold."""
    if query is None:
        return True
    features = features or {}
    for alternative in _split(query, ","):
        ok = True
        for cond in re.findall(r"\(([^()]*)\)", alternative):
            name, _, value = (s.strip() for s in cond.partition(":"))
            px = float(value[:-2]) if re.fullmatch(r"[\d.]+px", value) else None
            if name in ("min-width", "max-width", "min-height", "max-height") and px is not None:
                size = width if name.endswith("width") else height
                ok = ok and (size >= px if name.startswith("min") else size <= px)
            else:
                ok = ok and features.get(name) == value
        if ok and alternative.strip():
            return True
    return False


_SIMPLE = re.compile(r"""\*|[a-zA-Z][\w-]*|\#[\w-]+|\.[\w-]+|\[[^\]]*\]|::?[\w-]+(?:\((?:[^()]|\([^()]*\))*\))?""")


def _compounds(selector: str) -> list[tuple[str, list[str]]]:
    """A complex selector as (combinator before it, its simple selectors), left to right."""
    out, comb, i = [], "", 0
    selector = selector.strip()
    while i < len(selector):
        if selector[i] in " >+~":
            j = i
            while j < len(selector) and selector[j] in " >+~":
                j += 1
            comb = selector[i:j].strip() or " "
            i = j
            continue
        parts, j = [], i
        while j < len(selector) and selector[j] not in " >+~":
            m = _SIMPLE.match(selector, j)
            if not m:
                raise ValueError(f"cannot read {selector!r} at {j}")
            parts.append(m.group(0))
            j = m.end()
        out.append((comb if out else "", parts))
        comb = ""
        i = j
    return out


def _args(simple: str) -> str:
    return simple[simple.index("(") + 1:-1]


@functools.lru_cache(maxsize=None)
def _chain(selector: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """A complex selector as (combinator before it, its simple selectors as written), left to right."""
    text, back = _mask(selector)
    return tuple((comb, tuple(back(s) for s in parts)) for comb, parts in _compounds(text))


@functools.lru_cache(maxsize=None)
def specificity(selector: str) -> tuple[int, int, int]:
    a = b = c = 0
    for _, parts in _chain(selector):
        for simple in parts:
            if simple.startswith("#"):
                a += 1
            elif simple.startswith("::"):
                c += 1
            elif simple.startswith((":is(", ":not(", ":has(", ":matches(")):
                best = max((specificity(s) for s in _split(_args(simple), ",")), default=(0, 0, 0))
                a, b, c = a + best[0], b + best[1], c + best[2]
            elif simple.startswith(":where("):
                pass
            elif simple.startswith((".", "[", ":")):
                b += 1
            elif simple != "*":
                c += 1
    return a, b, c


def _mask(selector: str):
    """The selector with the insides of its brackets hidden (so a space inside :is() is not a combinator), and a function
    that gives a piece of it back as written."""
    hidden, store = [], []
    depth, start = 0, 0
    for i, ch in enumerate(selector):
        if ch in "([":
            if depth == 0:
                start = i
            depth += 1
        elif ch in ")]":
            depth -= 1
            if depth == 0:
                store.append(selector[start + 1:i])
                hidden.append(selector[start] + f"\0{len(store) - 1}\0" + ch)
                continue
        if depth == 0:
            hidden.append(ch)
    text = "".join(hidden)

    def back(piece: str) -> str:
        return re.sub(r"\0(\d+)\0", lambda m: store[int(m.group(1))], piece)

    return text, back


def _lang_of(path: list[Node], i: int, page_lang: str) -> str:
    for n in reversed(path[:i + 1]):
        if "lang" in n.attrs:
            return n.attrs["lang"]
    return page_lang


def _nth(expr: str, index: int | None) -> bool:
    if index is None:
        return False
    expr = expr.replace(" ", "")
    if expr == "odd":
        expr = "2n+1"
    if expr == "even":
        expr = "2n"
    m = re.fullmatch(r"([+-]?\d*)n([+-]\d+)?", expr)
    if not m:
        # a plain index; any other form (An+B of S counts only the siblings S matches, which a path does not hold) is one it
        # does not know, so it does not match (#82's review: it raised once :has() came to read its argument)
        return re.fullmatch(r"[+-]?\d+", expr) is not None and index == int(expr)
    a = int(m.group(1)) if m.group(1) not in ("", "+", "-") else (-1 if m.group(1) == "-" else 1)
    b = int(m.group(2) or 0)
    return (index - b) * a >= 0 and (a == 0 and index == b or a != 0 and (index - b) % a == 0)


def _simple_matches(simple: str, path: list[Node], i: int, page_lang: str) -> bool:
    n = path[i]
    if simple == "*":
        return True
    if simple.startswith("#"):
        return n.id == simple[1:]
    if simple.startswith("."):
        return simple[1:] in n.classes
    if simple.startswith("["):
        m = re.fullmatch(r"\[\s*([\w-]+)\s*(?:([\^$*~|]?=)\s*\"?([^\"]*)\"?)?\s*\]", simple)
        assert m, simple
        name, op, value = m.groups()
        have = n.id if name == "id" else " ".join(n.classes) if name == "class" else n.attrs.get(name)
        if have is None or name == "id" and not n.id:
            return False
        return {None: True, "=": have == value, "^=": have.startswith(value or ""), "$=": have.endswith(value or ""),
                "*=": (value or "") in have, "~=": value in have.split()}.get(op, False)
    if simple.startswith(":"):
        name = simple[1:].split("(")[0]
        if name == "root":
            return i == ROOT
        if name in ("is", "matches", "where"):
            return any(matches(s, path, i, None, page_lang) for s in _split(_args(simple), ","))
        if name == "not":
            return not any(matches(s, path, i, None, page_lang) for s in _split(_args(simple), ","))
        if name == "lang":
            want = _args(simple).strip()
            have = _lang_of(path, i, page_lang)
            return have == want or have.startswith(want + "-")
        if name == "nth-child":
            return _nth(_args(simple), n.index)
        if name == "first-child":
            return n.index == 1
        if name == "has":
            # a relative selector, matched on each chain below the node from a stand-in for the node itself (:scope): "> x" is a
            # child of it, "x" anything inside it; "+ x" and "~ x" are its siblings, which a path does not hold
            return any(matches(":scope " + s.strip(), [_SCOPE, *chain], j, None, page_lang)
                       for s in _split(_args(simple), ",") for chain in n.inside for j in range(1, len(chain) + 1))
        return name in n.states                                  # siblings are never in a Node's states
    return n.tag == simple.lower()


def matches(selector: str, path: list[Node], i: int, pseudo: str | None = None, page_lang: str = "en") -> bool:
    """Whether ``selector`` matches path[i] (or its ``pseudo`` element, "::after" ...)."""
    chain = _chain(selector)
    last = chain[-1][1]
    own = [s for s in last if s.startswith("::")]
    if (own[0] if own else None) != pseudo:
        return False
    if not all(_simple_matches(s, path, i, page_lang) for s in last if not s.startswith("::")):
        return False

    def up(k: int, at: int) -> bool:                 # chain[k] matched path[at]; match what lies to its left
        if k == 0:
            return True
        comb = chain[k][0]
        left = chain[k - 1][1]
        if comb == ">":
            return at > 0 and all(_simple_matches(s, path, at - 1, page_lang) for s in left) and up(k - 1, at - 1)
        if comb == " ":
            return any(all(_simple_matches(s, path, j, page_lang) for s in left) and up(k - 1, j) for j in range(at - 1, -1, -1))
        return False                                  # + and ~: siblings are not in a path

    return up(len(chain) - 1, i)


def _longhands(name: str, value: str) -> list[tuple[str, str]]:
    if name == "border":
        if value.strip() in ("0", "none"):
            return [("border-width", "0"), ("border-style", "none"), ("border-color", "currentcolor")]
        words = _split(value, " ")
        width = [w for w in words if re.match(r"^[\d.]+(px)?$", w) or w in ("thin", "medium", "thick")]
        style = [w for w in words if w in ("solid", "dashed", "dotted", "double", "none", "hidden", "groove", "ridge", "inset", "outset")]
        color = [w for w in words if w and w not in width and w not in style]
        return [("border-width", width[0] if width else "medium"), ("border-style", style[0] if style else "none"),
                ("border-color", " ".join(color) or "currentcolor")]
    return [(name, value)]


class Sheet:
    """A theme sheet, read once, asked about elements in a window of a given size."""

    def __init__(self, css: str, root_vars: dict[str, str], width: int = 1200, height: int = 760,
                 features: dict[str, str] | None = None, page_lang: str = "en") -> None:
        self.rules = [r for r in parse(css) if media_matches(r.media, width, height, features)]
        self.root_vars = root_vars
        self.page_lang = page_lang

    def declared(self, path: list[Node], i: int, pseudo: str | None = None) -> dict[str, str]:
        """What wins on path[i] (or its pseudo element): each property's value as written, shorthands split."""
        found: dict[str, tuple[tuple, str]] = {}
        for rule in self.rules:
            hit = [specificity(s) for s in rule.selectors if matches(s, path, i, pseudo, self.page_lang)]
            if not hit:
                continue
            spec = max(hit)
            for name, value, important in rule.decls:
                for prop, v in _longhands(name, value):
                    key = (important, spec, rule.order)
                    if prop not in found or key >= found[prop][0]:
                        found[prop] = (key, v)
        return {prop: v for prop, (_, v) in found.items()}

    def custom(self, path: list[Node], i: int, name: str, pseudo: str | None = None) -> str | None:
        """A custom property's computed value on path[i] (or its pseudo element): declared there and worked out there, else
        inherited; on the root the page's own variables (set on html's style, as applyTheme sets them) come first."""
        if pseudo:
            own = self.declared(path, i, pseudo).get(name)
            if own is not None:
                return self.resolve(own, path, i, pseudo)
        if i == ROOT and name in self.root_vars:
            return self.root_vars[name]
        own = self.declared(path, i).get(name)
        if own is not None:
            return self.resolve(own, path, i)
        return self.custom(path, i - 1, name) if i > ROOT else None

    def resolve(self, value: str, path: list[Node], i: int, pseudo: str | None = None) -> str:
        """``value`` with each var() worked out on path[i]."""
        out, k = [], 0
        while True:
            at = value.find("var(", k)
            if at < 0:
                return "".join(out) + value[k:]
            depth, j = 1, at + 4
            while depth:
                depth += {"(": 1, ")": -1}.get(value[j], 0)
                j += 1
            name, _, fallback = value[at + 4:j - 1].partition(",")
            got = self.custom(path, i, name.strip(), pseudo)
            out.append(value[k:at] + (got if got is not None else self.resolve(fallback.strip(), path, i, pseudo)))
            k = j

    def value(self, path: list[Node], prop: str, pseudo: str | None = None) -> str | None:
        """A property's value on the last node of ``path`` (or its pseudo element), its var()s worked out."""
        i = len(path) - 1
        if prop.startswith("--"):
            return self.custom(path, i, prop, pseudo)
        got = self.declared(path, i, pseudo).get(prop)
        return None if got is None else " ".join(self.resolve(got, path, i, pseudo).split())

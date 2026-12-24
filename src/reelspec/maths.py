r"""Simple maths notation for the `math` element: `\frac{1}{x+1}`, `x^2`, `a_n`, `\sqrt{x}`,
`\sum_{n=1}^{\infty}`, `(1 + \frac{1}{n})^n`.

A small part of LaTeX, read here into nested nodes that the page sets out in the text's own
font (`runtime/elements/math.js`). Spaces do not count, except in `\text{...}`; `-` is a
minus, `>=` `<=` `!=` `->` are `≥` `≤` `≠` `→`, and any other character shows as it is.

Nodes: {k: row, c: [...]}, text {s}, op {s} (spaced on both sides), frac {a, b},
script {a, up?, down?}, big {s, up?, down?} (limits above and below), root {a, n?} and
fence {l, r, a} (brackets as tall as what they hold).
"""

import re
from typing import Any

from reelspec.elements import elements_of, timelines_of
from reelspec.model import Finding
from reelspec.vars import finding

Json = dict[str, Any]
LONGEST = 400  # characters
DEEPEST = 8  # fractions, roots, scripts and brackets inside one another

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ", "chi": "χ", "psi": "ψ",
    "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Pi": "Π",
    "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}  # fmt: skip
SYMBOLS = GREEK | {
    "infty": "∞", "partial": "∂", "nabla": "∇", "forall": "∀", "exists": "∃", "emptyset": "∅",
    "dots": "…", "ldots": "…", "cdots": "⋯", "prime": "′", "circ": "°", "R": "ℝ", "N": "ℕ",
    "Z": "ℤ", "Q": "ℚ", "C": "ℂ",
}  # fmt: skip
OPERATORS = {
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "le": "≤", "leq": "≤",
    "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠", "approx": "≈", "equiv": "≡", "sim": "∼",
    "to": "→", "rightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "iff": "⇔", "in": "∈",
    "notin": "∉", "subset": "⊂", "subseteq": "⊆", "cup": "∪", "cap": "∩", "mid": "∣",
}  # fmt: skip
BIG = {"sum": "∑", "prod": "∏", "int": "∫", "lim": "lim", "max": "max", "min": "min"}
NAMES = ("sin", "cos", "tan", "log", "ln", "exp", "gcd", "mod")
SPACES = {",": "\u2009", ";": "\u2005", " ": "\u00a0", "quad": "\u2003"}
SPACED = "+−=<>×·÷±≤≥≠≈≡→⇒⇔∈∉⊂⊆∪∩∣*"
RELATIONS = {">=": "≥", "<=": "≤", "!=": "≠", "->": "→", "=>": "⇒"}
CLOSES = {"(": ")", "[": "]"}
TOKEN = re.compile(r"\\([A-Za-z]+|.)|>=|<=|!=|->|=>|\s+|.", re.S)


class MathsError(ValueError):
    """Why a piece of maths cannot be read."""


def _pairs(toks: list[str]) -> set[int]:
    """Where the ( and [ that a ) or ] of the same group closes are."""
    out: set[int] = set()
    open_: list[int] = []
    for i, tok in enumerate(toks):
        if tok == "{" or tok in CLOSES:
            open_.append(i)
        elif tok == "}":
            while open_ and toks[open_.pop()] != "{":
                pass
        elif open_ and tok == CLOSES.get(toks[open_[-1]]):
            out.add(open_.pop())
    return out


class _Reader:
    def __init__(self, text: str) -> None:
        # brackets grow by themselves, so \left and \right say nothing
        text = re.sub(r"\\(left|right)(\s*\.|(?![A-Za-z]))", " ", text)
        self.toks = [m[0] for m in TOKEN.finditer(text)]
        self.i = 0
        self.pairs = _pairs(self.toks)

    def peek(self) -> str | None:
        while self.i < len(self.toks) and self.toks[self.i].isspace():
            self.i += 1
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self) -> str:
        tok = self.peek()
        if tok is None:
            raise MathsError("ends too early")
        self.i += 1
        return tok

    def row(self, until: str | None, depth: int) -> Json:
        """Nodes up to `until` (taken), or to the end of the text when None."""
        if depth > DEEPEST:
            raise MathsError(f"more than {DEEPEST} levels inside one another")
        out: list[Json] = []
        while (tok := self.peek()) != until:
            if tok is None:
                raise MathsError(f"a {until} is missing")
            if tok in "^_":
                self.script(out, depth)
            else:
                node = self.node(depth)
                if node["k"] == "text" and out and out[-1]["k"] == "text" and _joins(out, node):
                    out[-1]["s"] += node["s"]
                else:
                    out.append(node)
        if until is not None:
            self.take()
        return {"k": "row", "c": _signs(out)}

    def script(self, out: list[Json], depth: int) -> None:
        key = "up" if self.take() == "^" else "down"
        if not out or out[-1]["k"] == "op":
            raise MathsError(f"nothing before {'^' if key == 'up' else '_'} to put it on")
        base = out[-1]
        if base["k"] == "text" and len(base["s"]) > 1 and not base.get("whole"):
            tail = re.search(r"\d[\d.,]*$|.$", base["s"])  # 12^2 raises 12, ab^2 only b
            assert tail
            if tail.start():
                base["s"] = base["s"][: tail.start()]
                out.append({"k": "text", "s": tail[0]})
                base = out[-1]
        if base["k"] not in ("script", "big"):
            base = out[-1] = {"k": "script", "a": base}
        if key in base:
            raise MathsError(f"two {'exponents' if key == 'up' else 'indices'} on one thing")
        base[key] = self.group(depth)

    def group(self, depth: int) -> Json:
        """What a command or a script takes: `{...}`, or the next single thing."""
        if self.peek() == "{":
            self.take()
            return self.row("}", depth + 1)
        if self.peek() in (None, "}", "^", "_"):
            raise MathsError("something is missing after a command, ^ or _")
        return {"k": "row", "c": [self.node(depth + 1)]}

    def node(self, depth: int) -> Json:
        if depth > DEEPEST:
            raise MathsError(f"more than {DEEPEST} levels inside one another")
        tok = self.take()
        if tok == "{":
            return self.row("}", depth + 1)
        if tok == "}":
            raise MathsError("a } has no {")
        if tok in CLOSES:
            if self.i - 1 not in self.pairs:  # on its own, as in [0, 1)
                return {"k": "text", "s": tok}
            return {"k": "fence", "l": tok, "r": CLOSES[tok], "a": self.row(CLOSES[tok], depth + 1)}
        tok = RELATIONS.get(tok, "−" if tok == "-" else tok)
        if tok in SPACED:
            return {"k": "op", "s": tok}
        return self.command(tok[1:], depth) if tok[0] == "\\" else {"k": "text", "s": tok}

    def command(self, name: str, depth: int) -> Json:
        if name in ("frac", "dfrac", "tfrac"):
            return {"k": "frac", "a": self.group(depth), "b": self.group(depth)}
        if name == "sqrt":
            index = None
            if self.peek() == "[":
                self.take()
                index = self.row("]", depth + 1)
            root = {"k": "root", "a": self.group(depth)}
            return root | ({"n": index} if index else {})
        if name in ("text", "mathrm"):
            return {"k": "text", "s": self.raw(), "whole": True}
        if name in BIG:
            return {"k": "big", "s": BIG[name]}
        if name in OPERATORS:
            return {"k": "op", "s": OPERATORS[name]}
        if name in NAMES:
            return {"k": "text", "s": name, "whole": True, "name": True}
        if name in SYMBOLS or name in SPACES or name in tuple("{}%$&#_|"):
            return {"k": "text", "s": SYMBOLS.get(name) or SPACES.get(name, name)}
        known = r"\frac, \sqrt, \sum, \int, \lim, \text, \times, \le, \ge, \pi, \infty"
        raise MathsError(rf"\{name} is not known here; there are {known} and more")

    def raw(self) -> str:
        """`{...}` as written, spaces kept."""
        if self.peek() != "{":
            raise MathsError(r"\text needs its words in { }")
        words, depth, self.i = "", 1, self.i + 1
        for tok in self.toks[self.i :]:
            self.i += 1
            depth += {"{": 1, "}": -1}.get(tok, 0)
            if not depth:
                return words
            words += tok[1:] if tok[0] == "\\" and len(tok) == 2 else tok
        raise MathsError("a } is missing")


def _joins(out: list[Json], node: Json) -> bool:
    return not (out[-1].get("whole") or node.get("whole"))


def _signs(nodes: list[Json]) -> list[Json]:
    """A + or − with nothing (or another operator) before it is a sign, not spaced."""
    for i, n in enumerate(nodes):
        first = i == 0 or nodes[i - 1]["k"] == "op"
        if n["k"] == "op" and n["s"] in "+−±∓" and first:
            nodes[i] = {"k": "text", "s": n["s"]}
    return nodes


def _shows(node: Json) -> bool:
    if str(node.get("s", "")).strip() or node["k"] == "fence":
        return True
    kids = [node[k] for k in ("a", "b", "up", "down", "n") if k in node]
    return any(map(_shows, [*kids, *node.get("c", [])]))


def maths(text: str) -> Json:
    """The nodes of `text`; MathsError when it cannot be read."""
    if len(text) > LONGEST:
        raise MathsError(f"longer than {LONGEST} characters")
    nodes = _Reader(text).row(None, 0)
    if not _shows(nodes):
        raise MathsError("nothing to show")
    return nodes


def expand_maths(board: Json) -> list[Finding]:
    """Read the maths of every `math` element of a valid `board` in place, and that of the
    `set` and `flip` entries that change one; `E-SCHEMA` at what cannot be read."""
    found: list[Finding] = []

    def read(holder: Json, text: Any, at: list[str | int]) -> None:
        try:
            holder["_math"] = maths(str(text))
        except MathsError as e:
            found.append(finding("E-SCHEMA", at, f"maths {text!r}: {e}"))

    for i, scene in enumerate(board["scenes"]):
        ids = set()
        for parts, el in elements_of(scene):
            if el.get("type") == "math":
                ids.add(el.get("id"))
                read(el, el["text"], ["scenes", i, *parts, "text"])
        for parts, entries in timelines_of(scene):
            for j, entry in enumerate(entries):
                target = entry.get("target")
                named = target if isinstance(target, list) else [target]
                if entry["action"] not in ("set", "flip") or ids.isdisjoint(map(str, named)):
                    continue
                props = entry.get("props", {})
                if "text" in props:
                    at = ["scenes", i, *parts, j, "props", "text"]
                    read(props, props["text"], at)
                elif "text" in entry:
                    read(entry, entry["text"], ["scenes", i, *parts, j, "text"])
    return found

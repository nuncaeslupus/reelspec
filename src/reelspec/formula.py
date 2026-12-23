"""Formulas on a board: `2^x - 1` as a chart's curve (`fn` of a series, over the chart's
`domain`) or as motion (`along` with `path: {x, y, t, unit}`).

A formula is one line of arithmetic in one variable, written `x` or `t`: `+ - * / % ^`
(`**` too), brackets, `pi`, `e`, `tau` and the functions of `FUNCTIONS`. It is parsed to a
syntax tree and walked over floats, never run as code. Each is worked out here at evenly
spaced points, so the page gets plain numbers: a series' `data` (None where the formula has
no value, and at a pole, so the line breaks there) and a path's `pts`.
"""

import ast
import math
import statistics
from collections.abc import Callable
from functools import partial
from typing import Any

from reelspec.elements import elements_of, timelines_of
from reelspec.model import Finding
from reelspec.vars import finding

Json = dict[str, Any]
Fn = Callable[[float], float | None]
Parts = list[str | int]
Bad = Callable[[Parts, str], None]

FUNCTIONS: dict[str, Callable[..., float]] = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "exp": math.exp, "ln": math.log, "log2": math.log2, "log10": math.log10,
    "sqrt": math.sqrt, "abs": abs, "floor": math.floor, "ceil": math.ceil,
    "min": min, "max": max,
}  # fmt: skip
SEVERAL = ("min", "max")  # functions of two or more values; the rest take one
CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}
VARIABLES = ("x", "t")
SIGNS = str.maketrans({"^": "**", "−": "-", "–": "-", "×": "*", "·": "*", "÷": "/", "π": "pi"})
LONGEST = 200  # characters
STEPS = 400  # a curve's points, less one
LARGEST = 1e15  # a value past this counts as none, one below 1 / LARGEST^10 as 0
FARTHEST = 1e6  # px a motion may take its element away
STEEP = 20  # times a curve's median: a value this large beside a gap is on its way to infinity
CLOSER = 40  # times a search closes in on a pole
MOST_STEPS = 3000  # a long motion's points, less one


def _power(a: float, b: float) -> float:
    return math.pow(a, b)  # not `**`: a negative base to a fraction would be complex


BINARY: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: _power,
}


class FormulaError(ValueError):
    """A formula that cannot be read; the message says how to write it."""


def _compile(node: ast.AST) -> Callable[[float], float]:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        if isinstance(node.value, bool):
            raise FormulaError("use numbers, not True or False")
        try:
            number = float(node.value)
        except OverflowError:
            raise FormulaError("a number in it is too large") from None
        return lambda _: number
    if isinstance(node, ast.Name):
        if node.id in VARIABLES:
            return lambda v: v
        if node.id in CONSTANTS:
            constant = CONSTANTS[node.id]
            return lambda _: constant
        if node.id in FUNCTIONS:
            raise FormulaError(f"{node.id} needs brackets: {node.id}(x)")
        raise FormulaError(
            f"unknown name {node.id!r}; the variable is x or t, constants are"
            f" {', '.join(CONSTANTS)}, and a product needs its sign: 2*x"
        )
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
        inner = _compile(node.operand)
        return inner if isinstance(node.op, ast.UAdd) else lambda v: -inner(v)
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        op, a, b = BINARY[type(node.op)], _compile(node.left), _compile(node.right)
        return lambda v: op(a(v), b(v))
    if isinstance(node, ast.Call):
        name = node.func.id if isinstance(node.func, ast.Name) else ""
        if name == "log":
            raise FormulaError("log is ambiguous: write ln, log2 or log10")
        if name not in FUNCTIONS:
            raise FormulaError(
                f"{name or 'that'} is not a function here (a product needs its sign: 2*(x + 1));"
                f" functions: {', '.join(FUNCTIONS)}"
            )
        few = len(node.args) < 2 if name in SEVERAL else len(node.args) != 1
        if few or node.keywords or any(isinstance(a, ast.Starred) for a in node.args):
            need = "two or more values" if name in SEVERAL else "one value"
            raise FormulaError(f"{name} takes {need}")
        call, args = FUNCTIONS[name], [_compile(a) for a in node.args]
        return lambda v: call(*(arg(v) for arg in args))
    raise FormulaError("use numbers, x, + - * / % ^, brackets and functions such as sin(x)")


def formula(text: str | float) -> Fn:
    """`text` as a function of its variable: None where it has no finite value.
    FormulaError when it cannot be read."""
    source = str(text)
    if len(source) > LONGEST:
        raise FormulaError(f"longer than {LONGEST} characters")
    try:
        tree = ast.parse(source.translate(SIGNS).strip(), mode="eval")
        run = _compile(tree.body)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        if isinstance(exc, FormulaError):
            raise FormulaError(f"formula {source!r}: {exc}") from None
        raise FormulaError(
            f"formula {source!r} cannot be read; write it like 2^x - 1 or 3*sin(2*x),"
            " with a sign in every product"
        ) from None

    def value(v: float) -> float | None:
        try:
            out = float(run(v))
        except (ValueError, ArithmeticError):
            return None
        if not abs(out) <= LARGEST:  # nan too
            return None
        return out if abs(out) > LARGEST**-10 else 0.0

    return value


def _span(ends: list[Any]) -> tuple[float, float]:
    """`[from, to]`, each a number or a constant formula such as `2*pi`."""
    lo, hi = (formula(end)(math.nan) for end in ends)  # nan: an end that uses x has no value
    if lo is None or hi is None:
        raise FormulaError(f"{ends}: each end is a number or a constant such as 2*pi")
    if lo >= hi:
        raise FormulaError(f"{ends}: the first end must be below the second")
    return lo, hi


def _pole(fn: Fn, a: float, b: float) -> bool:
    """Whether `fn` runs off to infinity between a and b, where it has opposite signs: halving
    towards the change of sign, its values keep growing instead of shrinking or staying."""
    fa, fb = fn(a), fn(b)
    assert fa is not None and fb is not None
    halfway = 0.0
    for k in range(30):
        if k == 15:
            halfway = min(abs(fa), abs(fb))
        mid = (a + b) / 2
        fm = fn(mid)
        if fm is None:
            return True
        if (fm < 0) == (fa < 0):
            a, fa = mid, fm
        else:
            b, fb = mid, fm
    return min(abs(fa), abs(fb)) > 2 * halfway


def _peak(fn: Fn, x: float, step: float, lo: float, hi: float) -> bool:
    """Whether `fn` runs off to infinity, with one sign, within a step of x, its largest value
    there: closing in on the largest of nearby points in [lo, hi], the values never settle."""
    tops = [abs(fn(x) or 0.0)]
    for _ in range(CLOSER):
        for near in (max(lo, x - 0.55 * step), min(hi, x + 0.55 * step)):
            value = fn(near)
            if value is None:
                return True
            if abs(value) > tops[-1]:
                x, tops[-1] = near, abs(value)
        step *= 0.6  # not a half: a pole halfway would be met at once, by rounding, as a peak
        tops.append(tops[-1])
    return tops[-1] > 2 * tops[CLOSER // 2]  # a finite peak was found long before


def curve(fn: Fn, lo: float, hi: float, steps: int = STEPS) -> list[float | None]:
    """`fn` at `steps + 1` even points of [lo, hi], with None on a pole's side."""
    xs = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
    out = [fn(x) for x in xs]
    for i in range(steps):
        a, b = out[i], out[i + 1]
        if a is not None and b is not None and a * b < 0 and _pole(fn, xs[i], xs[i + 1]):
            out[i + 1] = None
    step = (hi - lo) / steps
    for i, v in enumerate(out):
        beside = out[max(0, i - 1) : i] + out[i + 1 : i + 2]
        sizes = [abs(w) for w in beside if w is not None]
        if v is None or len(sizes) < len(beside) or abs(v) < max(sizes):
            continue
        if abs(v) > 1.2 * min(sizes) and _peak(fn, xs[i], step, lo, hi):
            out[i] = None
    return [None if v is None else float(f"{v:.7g}") for v in out]


def _broken(values: list[float | None]) -> bool:
    """Whether a curve has a gap inside it, or runs off to infinity at one of its ends."""
    drawn = [k for k, v in enumerate(values) if v is not None]
    if len(drawn) <= drawn[-1] - drawn[0]:
        return True
    sizes = [abs(v) for v in values if v is not None]
    ends = [sizes[0]] * (drawn[0] > 0) + [sizes[-1]] * (drawn[-1] < len(values) - 1)
    return any(size > STEEP * statistics.median(sizes) for size in ends)


def _nice(v: float) -> float:
    """`v` rounded up to 1, 2, 2.5 or 5 x 10^k (as chart.js rounds an axis' end)."""
    if v <= 0:
        return 0.0
    unit = 10.0 ** math.floor(math.log10(v))
    return next(m * unit for m in (1, 2, 2.5, 5, 10) if m * unit >= v * (1 - 1e-6))


def _chart(el: Json, bad: Bad) -> None:
    data = el["data"]
    series = data["series"] if isinstance(data, dict) else []
    drawn = [j for j, s in enumerate(series) if "fn" in s]
    if not drawn:
        if "domain" in el:
            bad(["domain"], "domain is for series with fn; labels name the points of data")
        return
    if el.setdefault("kind", "line") not in ("line", "area"):
        return bad(["kind"], "a formula draws a line or an area")
    if len(drawn) < len(series):
        other = next(j for j in range(len(series)) if j not in drawn)
        return bad(["data", "series", other], "give every series fn, or every series data")
    if isinstance(el.get("highlight"), int):
        return bad(["highlight"], "a chart of formulas highlights a series by its name")
    if "domain" not in el:
        return bad(["domain"], "fn needs domain: [from, to], the values of x to draw")
    try:
        lo, hi = _span(el["domain"])
    except FormulaError as exc:
        return bad(["domain"], str(exc))
    el["domain"] = [lo, hi]
    broken = False
    for j, s in enumerate(series):
        at: Parts = ["data", "series", j, "fn"]
        try:
            s["data"] = curve(formula(s["fn"]), lo, hi)
        except FormulaError as exc:
            bad(at, str(exc))
            continue
        if all(v is None for v in s["data"]):
            bad(at, f"formula {s['fn']!r} has no value from {lo:g} to {hi:g}")
            continue
        broken = broken or _broken(s["data"])
    axes = el.get("axes")
    if (axes and "y" in axes) or not all("data" in s for s in series):
        return
    if broken:
        return bad(
            ["axes"],
            "a curve here has a gap or goes to infinity: set axes: {y: [lo, hi]}",
        )
    points = [v for s in series for v in s["data"] if v is not None] or [0.0]
    top, low = _nice(max(points)), -_nice(-min(points))
    el["_y"] = [low, top if top > low else low + 1]


def _path(entry: Json, bad: Bad) -> None:
    path = entry["path"]
    dur = float(entry.get("dur", 1))
    try:
        lo, hi = _span(path["t"]) if "t" in path else (0.0, dur or 1.0)
    except FormulaError as exc:
        return bad(["t"], str(exc))
    steps = max(STEPS, round(min(MOST_STEPS, 60 * dur)))
    unit, axes = path.get("unit", 1), []
    if not abs(unit) <= LARGEST:  # an int past a float's range cannot be multiplied
        return bad(["unit"], "unit is px, and this is too many")
    for key, sign in (("x", 1), ("y", -1)):  # y up, as in maths; the page's y runs down
        try:
            fn = formula(path.get(key, 0))
        except FormulaError as exc:
            return bad([key], str(exc))
        ts = [lo + (hi - lo) * i / steps for i in range(steps + 1)]
        values = [fn(t) for t in ts]
        if None in values:
            gap = ts[values.index(None)]
            return bad([key], f"formula {path[key]!r} has no value at t = {gap:.4g}")
        far = max(abs(unit * v) for v in values if v is not None)
        if not far <= FARTHEST:
            return bad([key], f"goes {far:.3g} px away; lower unit, or shorten t")
        axes.append([round(sign * unit * v, 2) for v in values if v is not None])
    entry["path"] = {"pts": [list(p) for p in zip(*axes, strict=True)]}


def expand_formulas(board: Json) -> list[Finding]:
    """Work out every formula of a valid `board` in place (resolve's own copy); `E-SCHEMA` at
    a formula that cannot be read or drawn."""
    found: list[Finding] = []

    def report(at: Parts, rel: Parts, message: str) -> None:
        found.append(finding("E-SCHEMA", [*at, *rel], message))

    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            if el.get("type") == "chart":
                _chart(el, partial(report, ["scenes", i, *parts]))
        for parts, entries in timelines_of(scene):
            for j, entry in enumerate(entries):
                path = entry.get("path")
                if entry["action"] == "along" and isinstance(path, dict) and "circle" not in path:
                    _path(entry, partial(report, ["scenes", i, *parts, j, "path"]))
    return found

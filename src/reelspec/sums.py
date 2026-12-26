"""Values worked out from a board's data: `{{= max(price) | fixed:2}}` in any text.

The `data` header names a CSV or JSON file, whose columns become lists (`price`, `hour`), or
several of them by name (`prices.eur`), or gives a list itself. So the figures of a video live in
one place, and the texts, charts and targets that use them follow when it changes.

A sum is one line: `+ - * / %`, brackets, `price[3]`, the board's vars and the functions of
`FUNCTIONS`. It is parsed to a syntax tree and walked, never run as code.
"""

import ast
import csv
import io
import json
import math
import operator
import re
from collections.abc import Callable, Mapping
from typing import Any

SUM = re.compile(r"\{\{=((?:(?!\}\})[^|]){0,1000})(?:\|((?:(?!\}\}).){0,1000}))?\}\}", re.DOTALL)
OPEN = "{{="  # one that SUM does not match is not closed
LONGEST = 200  # characters of a sum
MOST = 100_000  # cells of a file

OPS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}
FUNCTIONS: dict[str, Callable[[list[Any]], Any]] = {
    "min": min,
    "max": max,
    "sum": math.fsum,
    "mean": lambda v: math.fsum(v) / len(v),
    "count": len,
    "argmin": lambda v: v.index(min(v)),
    "argmax": lambda v: v.index(max(v)),
}
ONE: dict[str, Callable[[Any], Any]] = {
    "abs": abs,
    "round": lambda v: math.floor(v + 0.5),
    "floor": math.floor,
    "ceil": math.ceil,
}
HELP = (
    f"use + - * / %, brackets, price[0] and {', '.join([*FUNCTIONS, *ONE])}, as in max(price) * 3"
)


class SumError(ValueError):
    """A sum that cannot be worked out; the message says why. `missing`: a name with no value."""

    def __init__(self, message: str, missing: str | None = None) -> None:
        super().__init__(message)
        self.missing = missing


def number(value: Any) -> int | float | None:
    """`value` as a finite number, text such as "0.25" too; None when it is not one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        for kind in (int, float):
            try:
                return number(kind(value.strip()))
            except ValueError:
                continue
        return None
    if isinstance(value, int | float):
        try:
            return value if math.isfinite(value) else None
        except OverflowError:  # an int past float range
            return None
    return None


def _figure(value: Any, what: str) -> int | float:
    found = number(value)
    if found is None:
        kind = "a list: take one of it, as in price[0]" if isinstance(value, list) else repr(value)
        raise SumError(f"{what} needs a number, not {kind}")
    return found


def _named(name: str, values: Mapping[str, Any]) -> Any:
    if name in values:
        return values[name]
    known = ", ".join(values) or "none"
    raise SumError(f"nothing is called {name!r} here; there is: {known}", name)


def _walk(node: ast.AST, values: Mapping[str, Any]) -> Any:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.Name | ast.Attribute):
        return _named(ast.unparse(node), values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_figure(_walk(node.operand, values), "a minus")
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        sides = [_figure(_walk(n, values), "a sum") for n in (node.left, node.right)]
        return OPS[type(node.op)](*sides)
    if isinstance(node, ast.Subscript):
        cells, at = _walk(node.value, values), _figure(_walk(node.slice, values), "[ ]")
        if not isinstance(cells, list):
            raise SumError(f"{ast.unparse(node.value)} is one value, not a list")
        if at != int(at) or not 0 <= at < len(cells):
            raise SumError(f"{ast.unparse(node.value)} has places 0 to {len(cells) - 1}, not {at}")
        return cells[int(at)]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        name, args = node.func.id, [_walk(a, values) for a in node.args]
        if name in ONE and len(args) == 1:
            return ONE[name](_figure(args[0], name))
        if name in FUNCTIONS and args:
            cells = args[0] if len(args) == 1 and isinstance(args[0], list) else args
            if not cells:
                raise SumError(f"{name} of an empty list")
            return FUNCTIONS[name]([_figure(c, name) for c in cells] if name != "count" else cells)
    raise SumError(HELP)


def work_out(text: str, values: Mapping[str, Any]) -> Any:
    """What the sum `text` comes to: a number, a text of the data, or a whole list."""
    if len(text) > LONGEST:
        raise SumError(f"longer than {LONGEST} characters")
    try:
        found = _walk(ast.parse(text, mode="eval").body, values)
    except ZeroDivisionError:
        raise SumError("a division by zero") from None
    except (SyntaxError, RecursionError, MemoryError, OverflowError):
        raise SumError(HELP) from None
    if type(found) in (int, float) and number(found) is None:
        raise SumError("it has no finite value")
    if isinstance(found, float):
        tidy = float(f"{found:.12g}")  # 0.1 + 0.2
        return int(tidy) if tidy.is_integer() and abs(tidy) < 1e15 else tidy
    return found


def _cell(text: str, comma: bool) -> Any:
    plain = text.strip()
    if comma and re.fullmatch(r"-?\d+,\d+", plain):
        plain = plain.replace(",", ".")
    found = number(plain) if re.fullmatch(r"-?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", plain) else None
    return text.strip() if found is None else found


def _word(name: Any) -> str:
    """A column's heading as a name a sum can hold: "Price (EUR)" is Price_EUR."""
    word = re.sub(r"\W+", "_", str(name)).strip("_") or "column"
    return f"_{word}" if word[0].isdigit() else word


def columns(text: str, suffix: str) -> dict[str, list[Any]]:
    """A file's columns by name: CSV with a line of headings (separated by commas, semicolons or
    tabs), or JSON, a list of objects or an object of lists. ValueError when it is neither."""
    if suffix == ".json":
        doc = json.loads(text)
        if isinstance(doc, list) and doc and all(isinstance(r, dict) for r in doc):
            doc = {k: [r.get(k) for r in doc] for k in doc[0]}
        if not isinstance(doc, dict) or not all(isinstance(v, list) for v in doc.values()):
            raise ValueError("needs a list of objects or an object of lists")
        table = {str(k): list(v) for k, v in doc.items()}
    else:
        head = text.partition("\n")[0]
        mark = max(",;\t", key=head.count)
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=mark) if any(r)]
        if len(rows) < 2:
            raise ValueError("needs a line of headings and at least one row")
        short = next((i for i, r in enumerate(rows) if len(r) != len(rows[0])), None)
        if short is not None:
            raise ValueError(f"row {short} has {len(rows[short])} cells, not {len(rows[0])}")
        table = {
            name: [_cell(r[i], mark != ",") for r in rows[1:]] for i, name in enumerate(rows[0])
        }
    if sum(map(len, table.values())) > MOST:
        raise ValueError(f"holds more than {MOST} cells")
    named: dict[str, list[Any]] = {}
    for name, cells in table.items():
        if _word(name) in named:
            raise ValueError(f"two columns are called {_word(name)}")
        named[_word(name)] = cells
    return named

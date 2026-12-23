"""Formulas (`formula.py`): a chart's `fn` over its `domain`, and `along` with a path of x and
y formulas of t."""

import math
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.formula import FormulaError, curve, formula
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)


@pytest.mark.parametrize(
    ("text", "x", "want"),
    [
        ("2^x - 1", 3, 7),
        ("-x^2", 3, -9),
        ("2 × t − 1", 4, 7),
        ("log2(1 + x)", 7, 3),
        ("ln(e)", 0, 1),
        ("3*sin(π/2)", 0, 3),
        ("max(x, 2, 1)", 0, 2),
        (5, 9, 5),
        ("1/x", 0, None),
        ("sqrt(x)", -1, None),
        ("(-8)^(1/3)", 0, None),
        ("9^9^9^9", 0, None),
    ],
)
def test_values(text: Any, x: float, want: float | None) -> None:
    got = formula(text)(x)
    assert got == (None if want is None else pytest.approx(want))


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("2x", "sign"),
        ("2(x+1)", "sign"),
        ("log(x)", "log2"),
        ("sin", "brackets"),
        ("y + 1", "unknown name"),
        ("sin(x, 2)", "one value"),
        ("__import__('os').system('true')", "not a function"),
        ("x.real", "use numbers"),
        ("[1 for _ in 'a']", "use numbers"),
        ("x < 2", "use numbers"),
        ("", "cannot be read"),
        ("+".join("x" * 150), "longer"),
    ],
)
def test_unreadable(text: str, says: str) -> None:
    with pytest.raises(FormulaError, match=says):
        formula(text)


def test_curve_breaks_at_a_pole_only() -> None:
    tan = curve(formula("tan(x)"), 0, math.pi)
    assert tan.count(None) == 1
    assert None not in curve(formula("sin(5*x)"), -3, 3)
    assert None not in curve(formula("floor(x)"), -2.5, 2)
    for text, lo, hi in (
        ("1/x^2", -1, 1.001),  # one sign, and between two points
        ("1/x^2", -0.001, 2),  # in the first step
        ("1/sqrt(abs(x - 0.0025))", -1, 1),
    ):
        assert None in curve(formula(text), lo, hi), text
    for text, lo, hi in (("exp(-x^2)", -1995, 2005), ("sin(pi*x)", 0, 400), ("exp(-x)", 0, 9)):
        assert None not in curve(formula(text), lo, hi), text  # finite, if thinly sampled
    assert None not in curve(formula("exp(-(200*x)^2)"), -1, 1.001)  # a spike, but finite
    assert None not in curve(formula("abs(sin(9*x))"), -3, 3)


def _chart(series: list[Any], **fields: Any) -> dict[str, Any]:
    at = [100, 100, 800, 500]
    return {"id": "c", "type": "chart", "at": at, "data": {"series": series}, **fields}


def _board(elements: list[Any], tl: list[Any] | None = None) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl or []}
    return {"version": 1, "title": "formula", "scenes": [{"canvas": canvas, "dur": 4}]}


def _dot(eid: str = "dot") -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": "ellipse", "fill": "#36f", "at": [90, 590, 20, 20]}


EL = "/scenes/0/canvas/elements/0"
PATH = "/scenes/0/canvas/timeline/0/path"


@pytest.mark.parametrize(
    ("chart", "pointer", "says"),
    [
        (_chart([{"fn": "x^2"}]), EL + "/domain", "needs domain"),
        (_chart([{"fn": "x^2"}], domain=[2, 1]), EL + "/domain", "below"),
        (_chart([{"fn": "x^2"}], domain=[0, "x"]), EL + "/domain", "constant"),
        (_chart([{"fn": "2x"}], domain=[0, 1]), EL + "/data/series/0/fn", "sign"),
        (_chart([{"fn": "ln(x)"}], domain=[-2, -1]), EL + "/data/series/0/fn", "no value"),
        (_chart([{"fn": "x"}, {"data": [1]}], domain=[0, 1]), EL + "/data/series/1", "every"),
        (_chart([{"fn": "x"}], domain=[0, 1], kind="bar"), EL + "/kind", "line"),
        (_chart([{"fn": "1/x"}], domain=[-1, 1]), EL + "/axes", "axes"),
        (_chart([{"data": [1, 2]}], domain=[0, 1]), EL + "/domain", "fn"),
        (_chart([{"fn": "1/x"}], domain=[0, 2]), EL + "/axes", "axes"),
        (_chart([{"fn": "1/(x-1.999)"}], domain=[0, 2]), EL + "/axes", "axes"),
        (_chart([{"fn": "x"}], domain=[0, 1], highlight=2), EL + "/highlight", "name"),
        (_chart([{"name": "none"}]), EL + "/data/series/0", ""),
    ],
)
def test_chart_findings(chart: Any, pointer: str, says: str) -> None:
    out = resolve(_board([chart]), Path("."))
    assert [(f.pointer, f.code) for f in out.findings] == [(pointer, "E-SCHEMA")]
    assert says in out.findings[0].message


@pytest.mark.parametrize(
    ("path", "pointer", "says"),
    [
        ({"x": "2t"}, PATH + "/x", "sign"),
        ({"y": "1/t"}, PATH + "/y", "at t = 0"),
        ({"x": "t", "t": [1, 1]}, PATH + "/t", "below"),
        ({"x": "t", "unit": 1e308}, PATH + "/unit", "too many"),
        ({"x": "t", "unit": 1e9}, PATH + "/x", "away"),
        ({"x": "t", "unit": 10**400}, PATH + "/unit", "too many"),
        ({"unit": 4}, PATH, ""),
    ],
)
def test_path_findings(path: Any, pointer: str, says: str) -> None:
    tl = [{"at": 0, "target": "dot", "action": "along", "path": path}]
    out = resolve(_board([_dot()], tl), Path("."))
    assert [(f.pointer, f.code) for f in out.findings] == [(pointer, "E-SCHEMA")]
    assert says in out.findings[0].message


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as session:
        yield session


def _load(page: Session, elements: list[Any], tl: list[Any] | None = None) -> None:
    out = resolve(_board(elements, tl), Path("."))
    assert out.ok, out.findings
    timeline.load(page, out.board)


CURVE = """(j) => {
  const p = document.querySelector(`[data-series='${j}']`).getAttribute('d');
  const r = document.querySelector('[data-plot]');
  const box = ['x', 'y', 'width', 'height'].map((k) => +r.getAttribute(k));
  const points = (run) => run.split('L').map((q) => q.split(' ').map(Number));
  return [box, p.split('M').slice(1).map(points)];
}"""


def test_curve_is_drawn_where_the_formula_says(page: Session) -> None:
    series = [{"fn": "2^x - 1"}, {"fn": "log2(1 + x)"}]
    _load(page, [_chart(series, domain=[0, 4], axes={"y": [0, 16]})])
    page.seek(1)
    growth: list[Callable[[float], float]] = [lambda x: 2**x - 1, lambda x: math.log2(1 + x)]
    for j, fn in enumerate(growth):
        (x0, y0, w, h), runs = page.page.evaluate(CURVE, j)
        assert len(runs) == 1
        for x, y in runs[0]:
            want = y0 + h * (1 - fn((x - x0) / w * 4) / 16)
            assert abs(y - want) < 0.1


def test_curve_breaks_and_leaves_the_plot_unspoiled(page: Session) -> None:
    chart = _chart([{"fn": "1/x"}], domain=[-2, 2], axes={"y": [-5, 5]}, tip=True, kind="area")
    _load(page, [chart])
    page.seek(1)
    (_, y0, _, h), runs = page.page.evaluate(CURVE, 0)
    assert len(runs) == 2
    clip = page.page.evaluate(
        "() => { const r = document.querySelector('clipPath rect');"
        " return [+r.getAttribute('y'), +r.getAttribute('height')]; }"
    )
    assert clip == [y0 - 3, h + 6]
    texts = page.page.evaluate(
        "[...document.querySelectorAll('svg text')].map((n) => n.textContent)"
    )
    assert texts[-5:] == ["-2", "-1", "0", "1", "2"]


@pytest.mark.parametrize("fn", ["5e-324", "-5e-324", "1e14*x", "ln(x)", "sqrt(1 - x)", "0"])
def test_axis_of_unusual_curves_is_finite(fn: str) -> None:
    out = resolve(_board([_chart([{"fn": fn}], domain=[0, 4])]), Path("."))
    lo, hi = out.board["scenes"][0]["canvas"]["elements"][0]["_y"]
    assert out.ok and lo < hi and math.isfinite(hi - lo)


def test_tip_stays_where_a_curve_ends(page: Session) -> None:
    _load(page, [_chart([{"fn": "sqrt(4 - x^2)"}], domain=[0, 4], tip=True)])
    page.seek(1)
    (x0, y0, w, h), _ = page.page.evaluate(CURVE, 0)
    x, y = page.page.evaluate(
        "() => { const c = document.querySelector('[data-chart-tip] circle');"
        " return [+c.getAttribute('cx'), +c.getAttribute('cy')]; }"
    )
    assert abs(x - (x0 + w / 2)) < 0.1 and abs(y - (y0 + h)) < 0.1


def test_axis_numbers_of_a_small_range_differ(page: Session) -> None:
    _load(page, [_chart([{"fn": "x"}], domain=[0, 0.01])])
    page.seek(1)
    texts = page.page.evaluate(
        "[...document.querySelectorAll('svg text')].map((n) => n.textContent)"
    )
    assert texts == ["0", "0.0025", "0.005", "0.0075", "0.01"] * 2
    left = page.page.evaluate("document.querySelector('svg text').getBBox().x")
    assert left >= 0
    _load(page, [_chart([{"fn": "x"}], domain=[0, 1], axes={"y": [1, 0]})])  # y runs down
    page.seek(1)
    texts = page.page.evaluate(
        "[...document.querySelectorAll('svg text')].map((n) => n.textContent)"
    )
    assert texts[:5] == ["1", "0.75", "0.5", "0.25", "0"]


def test_axis_fits_the_curve() -> None:
    out = resolve(_board([_chart([{"fn": "3*sin(x)"}], domain=[0, "2*pi"])]), Path("."))
    el = out.board["scenes"][0]["canvas"]["elements"][0]
    assert out.ok and el["_y"] == [-5, 5] and el["domain"][1] == pytest.approx(math.tau)


CENTRE = """() => { const r = document.querySelector("[data-el='dot']").getBoundingClientRect();
  return [r.x + r.width / 2, r.y + r.height / 2]; }"""


def test_motion_is_where_the_formula_says(page: Session) -> None:
    path = {"x": "2^t - 1", "y": "t", "t": [0, 3], "unit": 50}  # rests at (100, 600), y is up
    move = {"at": 0.5, "target": "dot", "action": "along", "dur": 2, "path": path}
    _load(page, [_dot()], [move])
    for s, t in ((0, 0), (0.5, 0), (1, 0.75), (1.7, 1.8), (2.5, 3), (3.5, 3)):
        page.seek(s)
        x, y = page.page.evaluate(CENTRE)
        assert abs(x - (100 + 50 * (2**t - 1))) < 0.1
        assert abs(y - (600 - 50 * t)) < 0.1


def test_motion_starts_where_the_last_one_ended(page: Session) -> None:
    first = {"at": 0, "target": "dot", "action": "animate", "dur": 0.5, "to": {"at": [290, 390]}}
    then = {"at": 1, "target": "dot", "action": "along", "dur": 1, "path": {"y": "100*t"}}
    _load(page, [_dot()], [first, then])
    for s, want in ((0.9, [300, 400]), (1, [300, 400]), (1.5, [300, 350]), (3, [300, 300])):
        page.seek(s)
        assert page.page.evaluate(CENTRE) == pytest.approx(want, abs=0.1)


def test_bold_chart_is_thicker_and_larger(page: Session) -> None:
    look = """() => [document.querySelector('[data-series]').getAttribute('stroke-width'),
      document.querySelector('svg text').getAttribute('font-size')].map(Number)"""
    seen = []
    for weight in ("normal", "bold"):
        _load(page, [_chart([{"fn": "x"}], domain=[0, 1], weight=weight)])
        page.seek(1)
        seen.append(page.page.evaluate(look))
    assert seen[0] == [4, 18] and seen[1][0] == 10 and seen[1][1] == pytest.approx(32.4)

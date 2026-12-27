"""The newer kinds of `chart` (pie, donut, scatter, stacked bars), the values written on a
chart, and `animate` `to: {data}`, which takes a chart from some numbers to others.

Gate: `chart_kinds >= 7`, and every value drawn between its two states midway.
"""

import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.checks.browser import browser_checks
from reelspec.checks.static import static_checks
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
BOX = [100, 100, 800, 500]
RECTS = """(sel) => [...document.querySelectorAll(sel)].map((n) => {
  const r = n.getBoundingClientRect();
  return [r.x, r.y, r.width, r.height, +(n.getAttribute('opacity') ?? 1)];
})"""
TEXTS = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.textContent)"
LABELS = "[data-el] svg text:not([data-value])"
TWO = {"series": [{"name": "Books", "data": [10, 30]}, {"name": "Games", "data": [20, 5]}]}


def _board(tl: list[Any] | None = None, **chart: Any) -> dict[str, Any]:
    el = {"id": "c", "type": "chart", "at": BOX, **chart}
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [el], "timeline": tl or []}
    return {"version": 1, "title": "chart", "scenes": [{"canvas": canvas, "dur": 4}]}


def _to(data: Any, **entry: Any) -> dict[str, Any]:
    kw = {"at": 1, "dur": 1, "ease": "linear", **entry}
    return {"target": "c", "action": "animate", "to": {"data": data}, **kw}


def _errors(board: dict[str, Any]) -> list[tuple[str, str]]:
    out = resolve(board, Path("."))
    found = out.findings if not out.ok else static_checks(out.board)
    return [(f.code, f.pointer) for f in found if f.severity == "error"]


def _load(session: Session, tl: list[Any] | None = None, **chart: Any) -> None:
    board = _board(tl, **chart)
    assert _errors(board) == []
    timeline.load(session, resolve(board, Path(".")).board)


def _at(session: Session, t: float, sel: str) -> list[list[float]]:
    session.seek(t)
    found: list[list[float]] = session.page.evaluate(RECTS, sel)
    return found


def _texts(session: Session, sel: str = "[data-value]") -> list[str]:
    found: list[str] = session.page.evaluate(TEXTS, sel)
    return found


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


POINTS = [[1, 20], [4, 45], [9, 60]]
CHARTS: dict[str, tuple[dict[str, Any], str, Any]] = {
    "column": ({"data": [10, 30]}, "[data-bar]", [30, 6]),
    "bar": ({"kind": "bar", "data": [10, 30]}, "[data-bar]", [30, 6]),
    "stacked": ({"stack": True, "data": TWO}, "[data-bar]", {"series": [{"data": [5, 5]}] * 2}),
    "line": ({"kind": "line", "data": [10, 30, 5]}, "path[data-series]", [30, 6, 9]),
    "area": ({"kind": "area", "data": [10, 30, 5]}, "path[data-series]", [30, 6, 9]),
    "pie": ({"kind": "pie", "data": [10, 30, 5]}, "[data-share]", [30, 6, 9]),
    "donut": ({"kind": "donut", "data": [10, 30, 5]}, "[data-share]", [30, 6, 9]),
    "scatter": ({"kind": "scatter", "data": POINTS}, "[data-dot]", [[3, 50], [5, 21], [1, 30]]),
}


@pytest.mark.parametrize("name", CHARTS)
def test_chart_values_change_midway_between(session: Session, name: str) -> None:
    chart, sel, later = CHARTS[name]
    _load(session, [_to(later)], **chart)
    a, mid, b = (_at(session, t, sel) for t in (0.5, 1.5, 3))
    assert a != b and len(a) == len(mid) == len(b) > 0
    if name not in ("line", "area", "pie", "donut"):  # a path's box is no straight mix
        for p, q, r in zip(a, mid, b, strict=True):
            for x, y, z in zip(p, q, r, strict=True):
                assert y == pytest.approx((x + z) / 2, abs=0.6)
    assert mid not in (a, b)
    assert _at(session, 0.5, sel) == a  # seeking back gives the first numbers again


@pytest.mark.parametrize("name", CHARTS)
def test_axis_stays_still_while_the_values_change(session: Session, name: str) -> None:
    chart, _, later = CHARTS[name]
    _load(session, [_to(later)], **chart)
    seen = [(_at(session, t, LABELS), _texts(session, LABELS)) for t in (0.5, 1.5, 3)]
    assert seen[0] == seen[1] == seen[2]


def test_written_values_count_from_one_number_to_the_next(session: Session) -> None:
    _load(session, [_to([3000, 500])], data=[1000, 2500], values=True, prefix="$", format="en-US")
    said = []
    for t in (0.5, 1.5, 3):
        session.seek(t)
        said.append(_texts(session))
    assert said == [["$1,000", "$2,500"], ["$2,000", "$1,500"], ["$3,000", "$500"]]
    assert "$3,000" in _texts(session, LABELS)  # the axis writes its numbers the same way


@pytest.mark.parametrize(
    ("look", "axis"),
    [
        ({}, "3000"),
        ({"format": "de-DE", "suffix": " €"}, "3.000 €"),
        ({"format": "en-US"}, "3,000"),
    ],
)
def test_axis_numbers_take_a_unit_and_group_their_digits(
    session: Session, look: dict[str, Any], axis: str
) -> None:
    _load(session, data=[1000, 3000], axes={"y": [0, 3000], "ticks": 3}, **look)
    session.seek(1)
    assert axis in _texts(session, LABELS)


def test_axis_of_small_numbers_tells_its_steps_apart(session: Session) -> None:
    _load(session, kind="scatter", data=[[0.001, 0.0002], [0.002, 0.0004]])
    session.seek(1)
    said = _texts(session, LABELS)
    assert {"0.00025", "0.0015"} <= set(said) and len(set(said)) == len(said)


@pytest.mark.parametrize("kind", ["pie", "donut"])
def test_shares_take_their_part_of_the_circle(session: Session, kind: str) -> None:
    _load(session, kind=kind, data=[1, 2, 1], labels=["A", "B", "C"], values="percent")
    session.seek(1)
    assert sorted(_texts(session)) == ["25%", "25%", "50%"]
    areas = session.page.evaluate("""() =>
     [...document.querySelectorAll('[data-share]')].map((n) => {
      const L = n.getTotalLength(), N = 4000; let a = 0;
      for (let i = 0; i < N; i++) {
        const p = n.getPointAtLength(L * i / N), q = n.getPointAtLength(L * (i + 1) / N);
        a += p.x * q.y - q.x * p.y;
      }
      return Math.abs(a / 2);
    })""")
    assert areas[1] / areas[0] == pytest.approx(2, rel=0.03)
    assert areas[2] == pytest.approx(areas[0], rel=0.01)


def test_one_share_that_is_everything_is_a_whole_ring(session: Session) -> None:
    _load(session, [_to([0, 5])], kind="donut", data=[1, 1], labels=["A", "B"], values=True)
    [[_, _, w, h, _]] = _at(session, 3, "[data-share='1']")
    assert w == pytest.approx(h, abs=0.5) and w > 300
    assert _texts(session) == ["5"]  # a share of nothing says nothing


@pytest.mark.parametrize("kind", ["pie", "donut"])
@pytest.mark.parametrize("data", [[48, 27, 15, 10], [90, 3, 3, 2, 2], [1] * 12, [1, 0, 0]])
def test_names_of_shares_keep_off_the_circle_and_each_other(
    session: Session, kind: str, data: list[float]
) -> None:
    names = [f"Share {i}" for i in range(len(data))]
    _load(session, kind=kind, data=data, labels=names, values="percent")
    texts, shares = _at(session, 1, "[data-el] svg text"), _at(session, 1, "[data-share]")
    left, top = min(s[0] for s in shares), min(s[1] for s in shares)
    r = max(max(s[0] + s[2] for s in shares) - left, max(s[1] + s[3] for s in shares) - top) / 2
    cx, cy = BOX[0] + BOX[2] / 2, BOX[1] + BOX[3] / 2
    for x, y, w, h, _ in texts:
        near = (min(max(cx, x), x + w), min(max(cy, y + 3), y + h - 3))
        assert math.dist(near, (cx, cy)) > r
        assert x >= BOX[0] and x + w <= BOX[0] + BOX[2]
        assert y >= BOX[1] - 4 and y + h <= BOX[1] + BOX[3] + 4
    for i, a in enumerate(texts):
        for b in texts[i + 1 :]:
            apart = a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0]
            assert apart or abs(a[1] - b[1]) > 0.7 * min(a[3], b[3])


def test_sweep_opens_a_pie_and_rise_grows_its_shares(session: Session) -> None:
    _load(session, kind="pie", data=[1, 1, 1, 1], reveal="sweep", dur=2, ease="linear")
    assert [len(_at(session, t, "[data-share]")) for t in (0, 0.4, 0.9, 1.4, 3)] == [0, 1, 2, 3, 4]
    _load(session, kind="pie", data=[1, 1], reveal="rise", dur=1, stagger=1, ease="linear")
    [half] = _at(session, 0.5, "[data-share]")
    [one, _] = _at(session, 1.5, "[data-share]")
    assert half[2] == pytest.approx(one[2] / 2, abs=2)


@pytest.mark.parametrize("mark", [1, "B", "max"])
def test_highlighted_share_is_pulled_out(session: Session, mark: Any) -> None:
    _load(session, kind="pie", data=[1, 2, 1], labels=["A", "B", "C"], highlight=mark)
    assert [s[4] for s in _at(session, 1, "[data-share]")] == [0.3, 1, 0.3]


def test_names_that_change_side_fade_and_do_not_jump(session: Session) -> None:
    tl = [_to([10, 80, 10])]
    _load(session, tl, kind="pie", data=[60, 30, 10], labels=["A", "B", "C"])
    last: dict[str, list[float]] = {}
    for n in range(101):
        rows = _at(session, 1 + n / 100, "[data-el] svg text")
        now = dict(zip(_texts(session, "[data-el] svg text"), rows, strict=True))
        for name, row in now.items():
            if name in last and min(row[4], last[name][4]) > 0.15:
                assert math.dist(row[:2], last[name][:2]) < 40, (n, name)
        last = now


def test_stacked_series_stand_on_each_other(session: Session) -> None:
    _load(session, stack=True, legend=True, data=TWO, labels=["Q1", "Q2"])
    books, games = _at(session, 1, "[data-bar^='0-']"), _at(session, 1, "[data-bar^='1-']")
    for low, high in zip(books, games, strict=True):
        assert high[0] == low[0] and high[1] + high[3] == pytest.approx(low[1], abs=0.1)
    assert books[1][3] == pytest.approx(3 * books[0][3], abs=0.5)
    assert {"Books", "Games"} <= set(_texts(session, LABELS))


def test_stack_keeps_values_below_zero_below_it(session: Session) -> None:
    data = {"series": [{"data": [10]}, {"data": [-5]}, {"data": [10]}]}
    _load(session, stack=True, data=data)
    [a], [b], [c] = (_at(session, 1, f"[data-bar='{j}-0']") for j in range(3))
    assert b[1] == pytest.approx(a[1] + a[3], abs=0.1)
    assert c[1] + c[3] == pytest.approx(a[1], abs=0.1)


def test_points_stand_at_their_numbers_and_sizes(session: Session) -> None:
    axes = {"x": [0, 10], "y": [0, 100], "ticks": 4}
    _load(session, kind="scatter", data=[[0, 0, 1], [10, 100, 4], [5, 50, 4]], axes=axes)
    [plot] = _at(session, 1, "[data-plot]")
    dots = [(x + w / 2, y + h / 2, w) for x, y, w, h, _ in _at(session, 1, "[data-dot]")]
    assert dots[0][:2] == pytest.approx((plot[0], plot[1] + plot[3]), abs=0.6)
    assert dots[1][:2] == pytest.approx((plot[0] + plot[2], plot[1]), abs=0.6)
    assert dots[2][:2] == pytest.approx((plot[0] + plot[2] / 2, plot[1] + plot[3] / 2), abs=0.6)
    assert dots[1][2] == pytest.approx(2 * dots[0][2], abs=0.2)  # four times the area


@pytest.mark.parametrize("kind", ["column", "bar"])
def test_written_values_keep_in_the_chart(session: Session, kind: str) -> None:
    _load(session, kind=kind, data=[1200, -500, 900], labels=["A", "B", "C"], values=True)
    for x, y, w, h, _ in _at(session, 1, "[data-el] svg text"):
        assert x >= BOX[0] - 1 and x + w <= BOX[0] + BOX[2] + 1
        assert y >= BOX[1] - 1 and y + h <= BOX[1] + BOX[3] + 1


def test_series_change_by_name_and_not_by_place(session: Session) -> None:
    later = {"series": [{"name": "Games", "data": [1, 2]}, {"name": "Books", "data": [3, 4]}]}
    _load(session, [_to(later)], data=TWO, values=True)
    session.seek(3)
    assert _texts(session) == ["3", "4", "1", "2"]


def test_two_charts_changed_at_once_each_match_by_name(session: Session) -> None:
    board = _board([{**_to(TWO), "target": ["c", "d"]}], data=TWO, values=True)
    other = {"series": [{**s, "data": [1, 1]} for s in reversed(TWO["series"])]}
    second = {"id": "d", "type": "chart", "at": [950, 100, 300, 300], "data": other, "values": True}
    board["scenes"][0]["canvas"]["elements"].append(second)
    timeline.load(session, resolve(board, Path(".")).board)
    session.seek(3)
    assert _texts(session, "[data-el='c'] [data-value]") == ["10", "30", "20", "5"]
    assert _texts(session, "[data-el='d'] [data-value]") == ["20", "5", "10", "30"]


@pytest.mark.parametrize("n", [40, 80, 90, 300])
@pytest.mark.parametrize("kind", ["column", "line"])
def test_too_many_values_to_read_are_an_error(session: Session, n: int, kind: str) -> None:
    _load(session, kind=kind, data=[100] * n, values=True)
    session.seek(1)
    found = browser_checks(session.measure(), preset("readme-gif"))
    assert "E-FONT-MIN" in {f.code for f in found if "/data/" in f.pointer}


def test_values_of_lines_keep_apart_and_in_the_chart(session: Session) -> None:
    close = {"series": [{"data": [1e6, 2e6, 3e6]}, {"data": [1.05e6, 2.1e6, 2.95e6]}]}
    _load(session, kind="line", data=close, values=True, prefix="$", format="en-US")
    rows = _at(session, 1, "[data-value]")
    assert len(rows) == 6
    for i, (x, y, w, h, _) in enumerate(rows):
        assert x >= BOX[0] and x + w <= BOX[0] + BOX[2] + 0.5
        for x2, y2, w2, _, _ in rows[i + 1 :]:
            assert x + w <= x2 or x2 + w2 <= x or abs(y - y2) > 0.8 * h


def test_long_names_of_series_and_points_keep_in_the_chart(session: Session) -> None:
    names = [f"A rather long name {i}" for i in range(9)]
    many = {"series": [{"name": n, "data": [1, 2]} for n in names]}
    _load(session, legend=True, data=many)
    boxes = _at(session, 1, "[data-pointer$='/name']")
    many = {"series": [{"name": n[-6:], "data": [2e11, 1e11]} for n in names]}
    _load(session, legend=True, data=many, prefix="$", format="en-US")
    boxes += _at(session, 1, "[data-pointer$='/name']")
    _load(session, legend=True, data={"series": [{"name": " ".join(names), "data": [1, 2]}]})
    boxes += _at(session, 1, "[data-pointer$='/name']")
    _load(session, kind="scatter", data=[[1, 1], [9, 9]], labels=names[:2])
    boxes += _at(session, 1, "[data-pointer*='/labels/']")
    assert len(boxes) == 21
    assert all(x >= BOX[0] and x + w <= BOX[0] + BOX[2] + 1 for x, _, w, _, _ in boxes)


def test_labels_of_points_hold_when_series_come_in_another_order(session: Session) -> None:
    few = {"name": "B", "data": [[2, 2]]}
    many = {"name": "A", "data": [[1, 1], [2, 5], [9, 9]]}
    move = [_to({"series": [few, many]})]
    _load(session, move, kind="scatter", labels=["x", "y", "z"], data={"series": [many, few]})
    session.seek(3)
    assert {"x", "y", "z"} <= set(_texts(session, LABELS))


def test_series_with_one_name_change_as_they_come(session: Session) -> None:
    def data(*rows: list[int]) -> dict[str, Any]:
        return {"series": [{"name": "A", "data": r} for r in rows]}

    _load(session, [_to(data([5, 6], [7, 8]))], data=data([1, 2], [3, 4]), values=True)
    session.seek(3)
    assert sorted(_texts(session)) == ["5", "6", "7", "8"]


def test_action_on_a_bare_box_stands_beside_a_chart() -> None:
    glow = {"at": 0, "target": [10, 10, 50, 50], "action": "glow"}
    board = _board([_to([3, 4])], data=[1, 2])
    notes = {"elements": [{"type": "footnote", "text": "n"}], "timeline": [glow]}
    board["scenes"][0]["overlays"] = notes
    assert _errors(board) == []


def test_arrow_may_point_at_a_share_by_its_name(session: Session) -> None:
    pie: dict[str, Any] = {"kind": "pie", "data": [1, 2], "labels": ["A", "B"], "highlight": "B"}
    board = _board(**pie)
    arrow = {"id": "w", "type": "connector", "from": "d", "to": "c#highlight"}
    board["scenes"][0]["canvas"]["elements"] += [
        {"id": "d", "type": "shape", "at": [1100, 100, 50, 50], "fill": "#333333"},
        arrow,
    ]
    assert _errors(board) == []
    timeline.load(session, resolve(board, Path(".")).board)


def test_chart_fills_its_cell_in_a_container(session: Session) -> None:
    chart = {"id": "c", "type": "chart", "size": "fill", "data": [1, 2]}
    row = {
        "type": "split",
        "ratio": 0.4,
        "size": [1000, 300],
        "items": [{"type": "text", "text": "Hi"}, chart],
    }
    canvas = {"size": list(SIZE), "layout": "page", "elements": [row]}
    board = {"version": 1, "title": "t", "scenes": [{"canvas": canvas, "dur": 2}]}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    [[_, _, w, h, _]] = _at(session, 1, "[data-el='c']")
    assert 500 < w < 620 and h == pytest.approx(300, abs=1)


@pytest.mark.parametrize(
    ("chart", "field"),
    [
        ({"kind": "pie", "data": [1, -2]}, "data"),
        ({"kind": "pie", "data": [0, 0]}, "data"),
        ({"kind": "donut", "data": TWO}, "data"),
        ({"kind": "pie", "data": [1, 2], "axes": {"ticks": 2}}, "axes"),
        ({"kind": "pie", "data": [1, 2], "ref": {"y": 1}}, "ref"),
        ({"kind": "scatter", "data": [1, 2]}, "data"),
        ({"kind": "scatter", "data": POINTS, "tip": True}, "tip"),
        ({"data": POINTS}, "data"),
        ({"kind": "line", "data": [1, 2], "stack": True}, "stack"),
        ({"kind": "pie", "data": [1, 2], "hole": 0.5}, "hole"),
        ({"data": [1, 2], "colors": ["accent"]}, "colors"),
        ({"data": [1, 2], "values": "percent"}, "values"),
        ({"data": [1, 2], "legend": True}, "legend"),
        ({"data": [1, 2], "size": "fill"}, "size"),
        ({"kind": "pie", "data": [1, 2], "highlight": 5}, "highlight"),
        ({"kind": "pie", "data": [1, 2], "labels": ["A", "B"], "highlight": "C"}, "highlight"),
        ({"stack": True, "data": TWO, "axes": {"y": [20, 70]}}, "axes/y"),
    ],
)
def test_field_its_kind_does_not_take_is_an_error(chart: dict[str, Any], field: str) -> None:
    assert _errors(_board(**chart)) == [("E-ELEMENT", f"/scenes/0/canvas/elements/0/{field}")]


@pytest.mark.parametrize(
    ("chart", "later"),
    [
        ({"data": [1, 2]}, [1, 2, 3]),
        ({"data": [1, 2]}, TWO),
        ({"data": [1, 2]}, POINTS[:2]),
        ({"data": TWO}, {"series": [{"name": "Toys", "data": [1, 2]}, TWO["series"][0]]}),
        ({"kind": "pie", "data": [1, 2]}, [0, 0]),
        ({"data": TWO}, {"series": [*TWO["series"], TWO["series"][0]]}),
        ({"kind": "line", "data": {"series": [{"fn": "x"}]}, "domain": [0, 1]}, [1, 2]),
    ],
)
def test_data_of_another_shape_is_an_error(chart: dict[str, Any], later: Any) -> None:
    where = "/scenes/0/canvas/timeline/0/to/data"
    assert _errors(_board([_to(later)], **chart)) == [("E-ACTION", where)]


def test_data_of_what_is_no_chart_is_an_error() -> None:
    board = _board([_to([1])], data=[1])
    board["scenes"][0]["canvas"]["elements"][0] = {
        "id": "c",
        "type": "text",
        "text": "a",
        "at": [9, 9],
    }
    assert _errors(board) == [("E-ACTION", "/scenes/0/canvas/timeline/0/to/data")]


def test_text_size_sizes_the_labels(session: Session, tmp_path: Path) -> None:
    sizes = """() => [...new Set([...document.querySelectorAll("[data-el='c'] text")]
      .map((e) => parseFloat(e.getAttribute('font-size'))))].map(Math.round)"""
    for kind in ("column", "bar", "donut"):
        board = _board(kind=kind, data=[3, 7], labels=["a", "b"], text_size=36)
        session.load(resolve(board, tmp_path).board)
        session.seek(1)
        assert set(session.page.evaluate(sizes)) == {36}, kind


def test_bars_picked_out_in_their_colours_each_from_its_time(session: Session) -> None:
    mark = {"min": "#00ff00", "max": {"color": "#ff0000", "at": 1}, "0": "accent"}
    _load(session, data=[5, 2, 9, 4], highlight=mark)
    assert [row[4] for row in _at(session, 0.5, "[data-bar]")] == [1, 1, 1, 1]  # none is dimmed
    fills = "() => [...document.querySelectorAll('[data-pick]')].map((n) => n.dataset.pick)"
    assert session.page.evaluate(fills) == ["0", "1"]
    session.seek(2)
    assert session.page.evaluate(fills) == ["0", "1", "2"]
    assert _at(session, 2, "[data-pick='2']")[0] == _at(session, 2, "[data-bar='0-2']")[0]


@pytest.mark.parametrize("kind", ["column", "bar", "line", "pie", "scatter"])
def test_a_label_finds_the_least_and_the_most(session: Session, kind: str) -> None:
    data: list[Any] = [[1, 5], [2, 2], [3, 9]] if kind == "scatter" else [5, 2, 9]
    board = _board(kind=kind, data=data)
    notes = [
        {"type": "callout", "target": f"c#{to}", "text": to, "id": f"n{to}"}
        for to in ("min", "1", "max", "2")
    ]
    board["scenes"][0]["canvas"]["elements"] += notes
    assert _errors(board) == []
    timeline.load(session, resolve(board, Path(".")).board)
    least, one, most, two = (
        _at(session, 3, f"[data-el='n{to}']")[0] for to in ("min", "1", "max", "2")
    )
    assert abs(least[1] - one[1]) < 1 and abs(most[1] - two[1]) < 1


@pytest.mark.parametrize(
    "chart",
    [
        {"kind": "line", "data": [1, 2], "highlight": {"max": "red"}},
        {"data": [1, 2], "highlight": {"7": "red"}},
        {"data": [1, 2], "highlight": {"1": "red", "max": "blue"}},
        {"data": [1, 2], "highlight": {"max\n": "red"}},
        {"data": [1, 2], "highlight": {"9" * 5000: "red"}},
        {"data": [1, 2], "highlight": {"most": "red"}},
        {"data": TWO, "highlight": {"max": "red"}},
    ],
)
def test_picked_bars_that_cannot_be_are_told(chart: dict[str, Any]) -> None:
    assert [c for c, _ in _errors(_board(**chart))]

"""The `chart` element (R26, X3-a; `elements_chart.py`, `runtime/elements/chart.js`): kinds
`bar`, `column`, `line`, `area`, axes and labels, series, a `ref` line movable as
`<chart>.ref`, a `tip` halo, `highlight`, and `reveal: sweep|rise` with `stagger`.

Gate: `chart_value_error_px <= 1`, the largest distance in page px between a bar's drawn
length (and its base) and the length its value gives on the plot area, over column, bar and
two-series charts.
"""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
RED = "#ff0000"
RECT = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.getBoundingClientRect().toJSON())"


def _chart(**fields: Any) -> dict[str, Any]:
    return {"id": "c", "type": "chart", "at": [100, 100, 800, 500], **fields}


def _board(elements: list[Any], tl: list[Any] | None = None, dur: float = 4.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl or []}
    return {"version": 1, "title": "chart", "scenes": [{"canvas": canvas, "dur": dur}]}


def _load(session: Session, elements: list[Any], tl: list[Any] | None = None) -> None:
    out = resolve(_board(elements, tl), Path("."))
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    timeline.load(session, out.board)


def _rects(session: Session, sel: str) -> list[dict[str, float]]:
    rects: list[dict[str, float]] = session.page.evaluate(RECT, sel)
    return rects


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _bar_error(session: Session, values: list[float], lo: float, hi: float, kind: str) -> float:
    """Worst px error of the drawn bars against their values on the plot area."""
    plot = _rects(session, "[data-plot]")[0]
    bars = _rects(session, "[data-bar]")
    assert len(bars) == len(values)
    worst = 0.0
    for v, b in zip(values, bars, strict=True):
        if kind == "column":
            want = plot["height"] * (v - lo) / (hi - lo)
            worst = max(worst, abs(b["height"] - want), abs(b["y"] + b["height"] - plot["bottom"]))
        else:
            want = plot["width"] * (v - lo) / (hi - lo)
            worst = max(worst, abs(b["width"] - want), abs(b["x"] - plot["x"]))
    return worst


def chart_value_error_px(session: Session) -> float:
    """Worst bar error over a column chart, a bar chart and a two-series column chart."""
    data: list[float] = [12, 30, 55, 80]
    worst = 0.0
    for kind in ("column", "bar"):
        _load(session, [_chart(kind=kind, data=data, labels=["Q1", "Q2", "Q3", "Q4"],
                               axes={"y": [0, 100]})])  # fmt: skip
        session.seek(1.0)
        worst = max(worst, _bar_error(session, data, 0, 100, kind))
        print(f"{kind}: {worst:.3f}")
    series = [{"name": "a", "data": [10, 40, 25]}, {"name": "b", "data": [35, 5, 50], "color": RED}]
    _load(session, [_chart(kind="column", data={"series": series}, axes={"y": [0, 50]})])
    session.seek(1.0)
    values: list[float] = [10, 40, 25, 35, 5, 50]  # series by series
    return max(worst, _bar_error(session, values, 0, 50, "column"))


def test_chart_column_heights_match_data(session: Session) -> None:
    error = chart_value_error_px(session)
    print(f"chart_value_error_px = {error:.3f}")
    assert error <= 1


def _red_columns(session: Session, t: float) -> list[int]:
    session.seek(t)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    w, h = img.size
    px = img.load()
    assert px is not None
    cols = []
    for x in range(w):
        for y in range(h):
            r, g, b = px[x, y]  # type: ignore[misc]
            if r > 200 and g < 80 and b < 80:
                cols.append(x)
                break
    return cols


def test_chart_line_sweep_half_ends_round_at_half_width(session: Session) -> None:
    series = [{"data": [10, 60, 30, 90, 50], "color": RED}]
    line = _chart(kind="line", data={"series": series}, axes=False, reveal="sweep", dur=2,
                  ease="linear")  # fmt: skip
    _load(session, [line])
    session.seek(1.0)
    plot = _rects(session, "[data-plot]")[0]
    half = plot["x"] + plot["width"] / 2
    cols = _red_columns(session, 1.0)
    assert cols, "nothing drawn at half sweep"
    print(f"sweep half: right edge {max(cols)} vs {half:.1f}, left edge {min(cols)}")
    # the line ends at half the plot, plus its round end (half of its 4 px)
    assert abs(max(cols) + 1 - half - 2) <= 1
    assert min(cols) <= plot["x"] + 3
    full = _red_columns(session, 2.5)
    assert max(full) > plot["right"] - 4
    assert _red_columns(session, 0.0) == []


def test_chart_line_sweep_has_a_round_end_while_it_grows(session: Session) -> None:
    flat = _chart(kind="line", data={"series": [{"data": [50, 50, 50], "color": RED}]},
                  axes={"y": [0, 100]}, reveal="sweep", dur=2, ease="linear",
                  weight="bold")  # fmt: skip
    _load(session, [flat])
    session.seek(1.0)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    cols = _red_columns(session, 1.0)

    def height(x: int) -> int:
        return sum(img.getpixel((x, y)) == (255, 0, 0) for y in range(img.height))

    body, end = height(max(cols) - 20), height(max(cols))
    assert body >= 9 and end <= body - 4, (body, end)


def test_chart_sweep_stops_a_short_series_at_its_last_point(session: Session) -> None:
    """While the edge moves on, a shorter series and a lone point draw what they do at the end."""
    long, short, lone = {"data": [10, 20, 30, 40, 50]}, {"data": [40, 30]}, {"data": [50]}
    chart = _chart(kind="area", data={"series": [long, short, lone]}, reveal="sweep", dur=2,
                   ease="linear", tip=True)  # fmt: skip
    _load(session, [chart])

    def path(t: float, j: int) -> Any:
        session.seek(t)
        return session.page.evaluate(
            "j => document.querySelector(`[data-series='${j}']`).getAttribute('d')", j
        )

    for j in (1, 2):
        assert path(1.4, j) == path(3.0, j)
        session.seek(1.4)
        tip = _rects(session, f"[data-chart-tip='{j}']")
        session.seek(3.0)
        assert tip == _rects(session, f"[data-chart-tip='{j}']") != []
    assert path(1.4, 0) != path(3.0, 0)


EASES = ["linear", "in", "out", "in-out", "soft", "spring", "bounce", "elastic", "ease", "ease-in",
         "ease-out", "ease-in-out", {"bounce": 0.4}, {"elastic": 0.4}, {"spring": 0.3},
         [0.5, 0, 0.5, 0.8], "steps(4)"]  # fmt: skip


@pytest.mark.parametrize(
    "more", [{}, {"reveal": "rise", "dur": 1}]
    + [{"reveal": "sweep", "dur": 1, "ease": e} for e in EASES], ids=str
)  # fmt: skip
def test_chart_highlight_ring_on_the_last_point(session: Session, more: dict[str, Any]) -> None:
    """Its x and the plot's edge, and an ease's end and 1, may differ by a rounding error."""
    chart = _chart(kind="line", data=[1, 2, 3, 4, 5, 6, 7, 8], weight="bold", highlight=7,
                   at=[10, 10, 800, 400], **more)  # fmt: skip
    _load(session, [chart])
    session.seek(3.0)
    assert len(_rects(session, "circle[fill='var(--bg)']")) == 1


def _ref_y(session: Session) -> float:
    return _rects(session, "[data-ref]")[0]["y"]


def test_chart_ref_line_animate_moves_line(session: Session) -> None:
    chart = _chart(kind="line", data=[12, 30, 55, 80], axes={"y": [0, 100]},
                   ref={"y": 80, "dash": [4, 4], "label": "Target"})  # fmt: skip
    tl = [
        {
            "at": 1.0,
            "dur": 0.5,
            "target": "c.ref",
            "action": "animate",
            "to": {"y": 60},
            "ease": "linear",
        }
    ]
    _load(session, [chart], tl)
    session.seek(0.5)
    plot = _rects(session, "[data-plot]")[0]

    def at(v: float) -> float:
        return plot["bottom"] - plot["height"] * v / 100

    assert abs(_ref_y(session) - at(80)) <= 1
    session.seek(1.25)
    assert abs(_ref_y(session) - at(70)) <= 1.5  # halfway, eased
    session.seek(2.0)
    assert abs(_ref_y(session) - at(60)) <= 1
    session.seek(0.5)
    assert abs(_ref_y(session) - at(80)) <= 1
    # a target naming no ref, or a chart without one, is E-TARGET
    bad = resolve(_board([_chart(data=[1, 2])], tl), Path("."))
    assert bad.ok
    assert "E-TARGET" in {f.code for f in static_checks(bad.board)}


def test_chart_rise_stagger_bars_start_in_order(session: Session) -> None:
    chart = _chart(kind="column", data=[50, 50, 50, 50], axes={"y": [0, 100]}, reveal="rise",
                   dur=1, stagger=0.3, ease="linear")  # fmt: skip
    _load(session, [chart])
    session.seek(0.7)
    h = [b["height"] for b in _rects(session, "[data-bar]")]
    print(f"rise heights at 0.7 s: {[round(v, 1) for v in h]}")
    assert h[0] > h[1] > h[2] > 0
    assert h[3] == 0
    plot = _rects(session, "[data-plot]")[0]
    assert abs(h[0] - plot["height"] * 0.7 * 0.5) <= 1  # linear: 70 % of 50 % at t = 0.7
    session.seek(2.0)
    h = [b["height"] for b in _rects(session, "[data-bar]")]
    assert max(h) - min(h) <= 0.01 and abs(h[0] - plot["height"] / 2) <= 1


def test_chart_reverse_seek_identical_frames(session: Session) -> None:
    series = [
        {"name": "Plan", "data": [20, 35, 50, 65, 80]},
        {"name": "Actual", "data": [15, 40, 45, 70, 95], "color": RED},
    ]
    chart = _chart(kind="area", data={"series": series}, labels=list("ABCDE"),
                   axes={"y": [0, 100]}, ref={"y": 50, "label": "Goal"}, tip=True,
                   highlight="Actual", reveal="sweep", dur=1.5, stagger=0.4)  # fmt: skip
    column = {"id": "k", "type": "chart", "kind": "column", "data": [3, 7, 5], "highlight": 1,
              "at": [950, 100, 300, 300], "reveal": "rise", "stagger": 0.2}  # fmt: skip
    tl = [{"at": 1.5, "dur": 0.6, "target": "c.ref", "action": "animate", "to": {"y": 75}}]
    _load(session, [chart, column], tl)
    times = [round(0.1 * i, 2) for i in range(26)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 15
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0
    session.seek(2.5)
    tips = _rects(session, "[data-chart-tip]")
    assert len(tips) == 2  # one per series of the area chart

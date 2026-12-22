"""Story elements I (v0.7 R49; `elements_story.py`, `runtime/elements/story.js`): `kpi`
(count-up with a locale format, trend arrow in), `growth` (a preset over `chart`, the last
point pulsing) and `timeline` (the line draws, milestones pop in turn).

Gate: `reverse_seek_diffs == 0`, frames seeked backwards equal frames seeked forwards on a
board that lays all three out in containers.
"""

import hashlib
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
RECTS = (
    "(sel) => [...document.querySelectorAll(sel)].map((n) => n.getBoundingClientRect().toJSON())"
)
TEXTS = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.textContent)"
SERIES = [["2021", 12], ["2022", 30], ["2023", 55], ["2024", 80]]
ITEMS = [
    {"date": "2021", "title": "Founded", "text": "Two people, one idea"},
    {"date": "2022", "title": "Beta", "text": "First 100 teams"},
    {"date": "2023", "title": "Launch", "text": "General availability"},
    {"date": "2024", "title": "Series A"},
]


def _board(elements: list[Any], **canvas: Any) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": [], **canvas}
    return {"version": 1, "title": "story", "scenes": [{"canvas": canvas, "dur": 4}]}


def _resolve(elements: list[Any], **canvas: Any) -> Any:
    return resolve(_board(elements, **canvas), Path("."), font_mode="offline")


def _load(session: Session, elements: list[Any], **canvas: Any) -> None:
    out = _resolve(elements, **canvas)
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    timeline.load(session, out.board)


def _rects(session: Session, sel: str) -> list[dict[str, float]]:
    rects: list[dict[str, float]] = session.page.evaluate(RECTS, sel)
    return rects


def _texts(session: Session, sel: str) -> list[str]:
    texts: list[str] = session.page.evaluate(TEXTS, sel)
    return texts


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def test_kpi_count_up_reaches_value_and_formats_locale(session: Session) -> None:
    de = {"type": "kpi", "id": "de", "at": [80, 80], "value": 1234567.5, "format": "de-DE",
          "prefix": "€", "label": "Umsatz", "trend": "up", "delta": "+12 %", "dur": 1}  # fmt: skip
    us = {"type": "kpi", "id": "us", "at": [80, 360], "value": 4.2, "from": 1, "suffix": "M",
          "trend": "down", "delta": -3, "start": 0.5, "dur": 1}  # fmt: skip
    _load(session, [de, us])
    session.seek(0)
    assert _texts(session, "[data-kpi-value]") == ["€0,0", "1.0M"]
    trend = (
        "() => [...document.querySelectorAll('[data-kpi-trend]')]"
        ".map((n) => +getComputedStyle(n).opacity)"
    )
    assert session.page.evaluate(trend) == [0, 0]
    session.seek(0.5)
    mid = _texts(session, "[data-kpi-value]")[0]
    assert mid not in ("€0,0", "€1.234.567,5") and mid.startswith("€") and "," in mid
    session.seek(3)
    assert _texts(session, "[data-kpi-value]") == ["€1.234.567,5", "4.2M"]
    assert _texts(session, "[data-kpi-delta]") == ["+12 %", "-3"]
    assert session.page.evaluate(trend) == [1, 1]
    # the box holds the widest value from the first frame (laid out on final content)
    session.seek(0)
    w0 = _rects(session, '[data-el="de"]')[0]["width"]
    session.seek(3)
    assert _rects(session, '[data-el="de"]')[0]["width"] == w0


def _pulse(session: Session) -> list[dict[str, float]]:
    return _rects(session, "[data-growth-pulse]")


def test_growth_highlights_last_point(session: Session) -> None:
    line = {"type": "growth", "id": "g", "at": [80, 80, 640, 400], "series": SERIES,
            "note": "+38%", "dur": 1}  # fmt: skip
    bars = {"type": "growth", "id": "b", "at": [760, 80, 440, 400], "kind": "bar",
            "series": SERIES, "dur": 1}  # fmt: skip
    _load(session, [line, bars])
    session.seek(0.5)
    assert _pulse(session) == []  # pulses once drawn
    session.seek(1.2)
    rings = _pulse(session)
    assert len(rings) == 2
    plot = _rects(session, '[data-el="g"] [data-plot]')[0]
    ring = rings[0]
    cx, cy = ring["x"] + ring["width"] / 2, ring["y"] + ring["height"] / 2
    assert abs(cx - (plot["x"] + plot["width"])) <= 1  # the last point sits at the plot's right
    hi = 100  # the axis end chart picks for a max of 80
    assert abs(cy - (plot["y"] + plot["height"] * (1 - 80 / hi))) <= 1
    session.seek(1.6)
    later = _pulse(session)[0]
    assert later["width"] != ring["width"]  # it pulses with t
    assert _texts(session, '[data-el="g"] [data-growth-note]') == ["+38%"]
    opacity = "(sel) => [...document.querySelectorAll(sel)].map((n) => +n.getAttribute('opacity'))"
    dims = session.page.evaluate(opacity, '[data-el="b"] [data-bar]')
    assert dims == [0.3, 0.3, 0.3, 1]  # the last bar stands out
    # chart's label pointers point at the growth's series
    ptrs = (
        '() => [...document.querySelectorAll(\'[data-el="g"] text[data-pointer]'
        ":not([data-growth-note]):not([data-growth-value])')].map((n) => n.dataset.pointer)"
    )
    want = [f"/scenes/0/canvas/elements/0/series/{i}/0" for i in range(4)]
    assert session.page.evaluate(ptrs) == want


def test_timeline_line_draws_then_milestones_pop_in_turn(session: Session) -> None:
    tl = {"type": "timeline", "id": "t", "at": [80, 200, 1120, 260], "items": ITEMS, "now": 2,
          "dur": 1.5}  # fmt: skip
    _load(session, [tl])
    scale = (
        "() => [...document.querySelectorAll('[data-milestone] [data-dot]')]"
        ".map((n) => n.getBoundingClientRect().width)"
    )
    session.seek(0)
    assert session.page.evaluate(scale) == [0, 0, 0, 0]
    session.seek(0.75)  # the line is half drawn: the first two milestones are in or popping
    mid = session.page.evaluate(scale)
    assert mid[0] > 0 and mid[3] == 0
    session.seek(3)
    end = session.page.evaluate(scale)
    assert all(abs(w - end[0]) < 0.5 for w in end) and end[0] > 0
    now = "() => [...document.querySelectorAll('[data-milestone]')].map((n) => n.dataset.milestone)"
    assert session.page.evaluate(now) == ["past", "past", "now", "next"]


def test_story_a_fills_layout_cells(session: Session) -> None:
    kpis = [{"type": "kpi", "id": f"k{i}", "value": v, "label": "Metric"} for i, v in
            enumerate([4.2, 120000, 37])]  # fmt: skip
    grid = {"type": "grid", "id": "grid", "cols": 3, "items": kpis}
    split = {"type": "split", "id": "sp", "size": "fill", "items": [
        {"type": "growth", "id": "g", "series": SERIES},
        {"type": "timeline", "id": "t", "items": ITEMS, "orient": "vertical"},
    ]}  # fmt: skip
    _load(session, [grid, split], layout="stack")
    boxes = {r["target"]: r["box"] for r in session.boxes(0)}
    cell = boxes["grid"]["w"] / 3
    for i in range(3):
        assert abs(boxes[f"k{i}"]["w"] - (cell - 2 * 24 / 3)) <= 1  # stretched to its cell
    assert boxes["g"]["w"] >= 480 and boxes["g"]["h"] >= 300
    assert boxes["g"]["x"] + boxes["g"]["w"] <= boxes["t"]["x"]  # split side by side
    assert boxes["g"]["h"] == pytest.approx(boxes["sp"]["h"], abs=1)


def test_story_a_reverse_seek_equal(session: Session) -> None:
    kpis = [
        {"type": "kpi", "id": "rev", "value": 4.2, "prefix": "$", "suffix": "M", "trend": "up",
         "delta": "+38%", "label": "Revenue", "dur": 1.2},
        {"type": "kpi", "id": "users", "value": 120000, "format": "en-US", "trend": "flat",
         "label": "Users", "start": 0.3},
        {"type": "kpi", "id": "churn", "value": 1.8, "from": 4.5, "suffix": "%", "trend": "down",
         "delta": -2.7, "label": "Churn", "start": 0.6},
    ]  # fmt: skip
    row = {"type": "row", "id": "row", "justify": "evenly", "items": kpis}
    split = {"type": "split", "id": "sp", "size": "fill", "items": [
        {"type": "growth", "id": "g", "series": SERIES, "kind": "area", "note": "+45%", "dur": 1.5},
        {"type": "timeline", "id": "t", "items": ITEMS, "now": 2, "orient": "vertical"},
    ]}  # fmt: skip
    _load(session, [row, split], layout="stack")
    times = [round(0.1 * i, 2) for i in range(36)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 25
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


def _codes(out: Any) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in out.findings if f.severity == "error"]


def test_story_a_refuses_bad_values_in_python() -> None:
    el = "/scenes/0/canvas/elements/0"
    bad_locale = {"type": "kpi", "value": 1, "format": "en;color:red"}
    assert ("E-SCHEMA", f"{el}/format") in _codes(_resolve([bad_locale]))
    nan = {"type": "kpi", "value": math.nan}
    assert ("E-SCHEMA", f"{el}/value") in _codes(_resolve([nan]))
    inf = {"type": "growth", "series": [["a", 1], ["b", math.inf]]}
    assert ("E-SCHEMA", f"{el}/series/1/1") in _codes(_resolve([inf]))
    late = {"type": "timeline", "items": ITEMS, "now": 4}
    assert ("E-SCHEMA", f"{el}/now") in _codes(_resolve([late]))
    raw = {"type": "kpi", "value": 1, "color": "red"}  # no colour fields: style keys only
    assert _codes(_resolve([raw]))


def test_story_a_registered_with_measure_and_style_keys() -> None:
    for name in ("kpi", "growth", "timeline"):
        entry = ELEMENTS[name]
        assert entry.measure is not None and entry.style_keys, name
        w, h = entry.measure(entry.example)
        assert w > 0 and h > 0, name
    wide = ELEMENTS["timeline"].measure({"type": "timeline", "items": ITEMS})  # type: ignore[misc]
    tall = ELEMENTS["timeline"].measure(  # type: ignore[misc]
        {"type": "timeline", "items": ITEMS, "orient": "vertical"}
    )
    assert wide[0] > tall[0] and tall[1] > wide[1]

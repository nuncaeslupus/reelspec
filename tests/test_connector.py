"""`connector` (R23, `runtime/elements/connect.js`): ports, routes, ends that follow their
targets' boxes at t, `draw` growing it, and `E-TARGET` for an unknown id or port.

Gate: `connector_endpoint_error_px <= 1`, the largest distance in page px between a
connector's ends and the named ports of its targets' on-screen boxes, over every route and
over a target that moves and grows.
"""

import hashlib
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
PORTS = {"top": (0.5, 0), "right": (1, 0.5), "bottom": (0.5, 1), "left": (0, 0.5)}
ENDS = """(id) => {
  const p = document.querySelector(`[data-el='${id}'] path`), m = p.getScreenCTM();
  const at = (s) => {
    const q = p.getPointAtLength(s);
    return [m.a * q.x + m.c * q.y + m.e, m.b * q.x + m.d * q.y + m.f];
  };
  return [at(0), at(p.getTotalLength())];
}"""
RECT = "(id) => document.querySelector(`[data-el='${id}']`).getBoundingClientRect().toJSON()"


def _box(eid: str, at: list[float]) -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": "rect", "fill": "#3366ff", "at": at}


def _wire(eid: str, frm: str, to: str, **fields: Any) -> dict[str, Any]:
    return {"id": eid, "type": "connector", "from": frm, "to": to, **fields}


def _board(elements: list[Any], tl: list[Any]) -> dict[str, Any]:
    canvas = {"size": [1280, 720], "elements": elements, "timeline": tl}
    return {"version": 1, "title": "wires", "scenes": [{"canvas": canvas, "dur": 3.0}]}


def _load(session: Session, elements: list[Any], tl: list[Any]) -> None:
    board = _board(elements, tl)
    assert canvas_checks(board) == []
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _port(session: Session, ref: str) -> tuple[float, float]:
    eid, port = ref.split(".")
    r = session.page.evaluate(RECT, eid)
    fx, fy = PORTS[port]
    return r["x"] + r["width"] * fx, r["y"] + r["height"] * fy


def _error(session: Session, wire: str, frm: str, to: str) -> float:
    """The larger distance (page px) between the wire's ends and its named ports."""
    ends = session.page.evaluate(ENDS, wire)
    return max(math.dist(e, _port(session, ref)) for e, ref in zip(ends, (frm, to), strict=True))


def connector_endpoint_error_px(session: Session) -> float:
    """Worst end error over three routes, and over a target that moves and grows."""
    pairs = {"w1": ("a.right", "b.left"), "w2": ("a.bottom", "b.top"), "w3": ("a.top", "c.left")}
    routes = dict(zip(pairs, ("elbow", "straight", "curve"), strict=True))
    wires = [_wire(w, f, t, route=routes[w], corner=8) for w, (f, t) in pairs.items()]
    boxes = [_box("a", [100, 100, 160, 100]), _box("b", [600, 400, 160, 100])]
    boxes.append(_box("c", [900, 60, 120, 80]))
    tl = [
        {"at": 0.5, "dur": 1, "target": "b", "action": "animate", "to": {"at": [800, 250]}},
        {"at": 1.6, "dur": 0.6, "target": "c", "action": "grow", "to": [200, 160]},
    ]
    _load(session, [*wires, *boxes], tl)
    worst = 0.0
    for t in (0.2, 1.0, 1.9, 2.5):
        session.seek(t)
        worst = max(worst, *(_error(session, w, f, to) for w, (f, to) in pairs.items()))
    return worst


def test_connector_elbow_ports_end_on_target_sides(session: Session) -> None:
    wire = _wire("w", "a.right", "b.left", route="elbow", corner=8, dash=[4, 4], label="Starts")
    _load(session, [wire, _box("a", [100, 100, 160, 100]), _box("b", [600, 400, 160, 100])], [])
    session.seek(0.5)
    error = _error(session, "w", "a.right", "b.left")
    print(f"elbow endpoint error = {error:.3f} px")
    assert error <= 1
    js = "() => getComputedStyle(document.querySelector(\"[data-el='w'] path\")).strokeDasharray"
    assert session.page.evaluate(js) == "4px, 4px"
    worst = connector_endpoint_error_px(session)
    print(f"connector_endpoint_error_px = {worst:.3f}")
    assert worst <= 1


def test_connector_follows_moving_target_at_time(session: Session) -> None:
    tl = [{"at": 0.5, "dur": 1, "target": "b", "action": "animate", "to": {"at": [900, 100]}}]
    wire = _wire("w", "a.right", "b.left")
    _load(session, [_box("a", [100, 300, 160, 100]), _box("b", [600, 400, 160, 100]), wire], tl)
    seen = []
    for t in (0.2, 1.0, 2.0, 0.2):
        session.seek(t)
        seen.append(session.page.evaluate(ENDS, "w")[1])
        assert _error(session, "w", "a.right", "b.left") <= 1
    assert seen[0] == seen[3]
    assert seen[2][0] > seen[1][0] > seen[0][0]  # the end travelled with b


def test_connector_draw_half_shows_half_length(session: Session) -> None:
    tl = [{"at": 0, "dur": 1, "target": "w", "action": "draw", "ease": "linear"}]
    wire = _wire("w", "a.right", "b.left", route="elbow")
    _load(session, [_box("a", [100, 100, 160, 100]), _box("b", [600, 400, 160, 100]), wire], tl)
    shown = """() => { const p = document.querySelector("[data-el='w'] path");
      const d = getComputedStyle(p).strokeDasharray.split(',').map(parseFloat);
      const heads = [...document.querySelectorAll("[data-el='w'] path")].slice(1);
      return [d[0] / p.getTotalLength(), heads.map((h) => getComputedStyle(h).display)]; }"""
    session.seek(0.5)
    half, heads = session.page.evaluate(shown)
    assert abs(half - 0.5) < 0.01
    assert heads == ["none", "none"]  # the end head waits for the stroke
    session.seek(1.5)
    assert session.page.evaluate(shown)[1] == ["none", "inline"]


def test_connector_unknown_port_gives_e_target() -> None:
    def codes(frm: str, to: str) -> list[tuple[str, str]]:
        board = _board(
            [_box("a", [0, 0, 50, 50]), _box("b", [200, 0, 50, 50]), _wire("w", frm, to)], []
        )
        return [(f.pointer, f.code) for f in canvas_checks(board)]

    assert codes("a.right", "b") == []
    assert codes("a.side", "b") == [("/scenes/0/canvas/elements/2/from", "E-TARGET")]
    assert codes("a", "nope.left") == [("/scenes/0/canvas/elements/2/to", "E-TARGET")]


def test_connector_reverse_seek_identical_frames(session: Session) -> None:
    tl = [
        {"at": 0.2, "dur": 1, "target": "w", "action": "draw"},
        {"at": 0.6, "dur": 1.2, "target": "b", "action": "animate", "to": {"at": [700, 150]}},
        {"at": 1.4, "dur": 0.8, "target": "v", "action": "draw", "reverse": True},
    ]
    wires = [
        _wire("w", "a", "b", route="curve", label="ok", arrow="both"),
        _wire("v", "a.bottom", "b.bottom", route="elbow", corner=12, dash=[6, 3]),
    ]
    _load(session, [_box("a", [100, 300, 160, 100]), _box("b", [600, 400, 160, 100]), *wires], tl)
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 15
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0

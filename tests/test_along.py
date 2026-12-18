"""Action `along` (R22, `runtime/actions/motion.js`, registry entry in `actions_motion.py`):
an element moves along a connector, an `svg` path, a polyline or a circle, with a list of
targets and `stagger`, `repeat`, `trail` and `rotate: auto`.

Gate: `along_position_error_px <= 1`, the largest distance in page px between a moving
element's centre and the point of its path at the expected share of the path's length,
over a connector (one end moving), a polyline, a circle and an `svg` path.
"""

import hashlib
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks, resolve_at
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
CENTRE = """(id) => { const r = document.querySelector(`[data-el='${id}']`).getBoundingClientRect();
  return [r.x + r.width / 2, r.y + r.height / 2]; }"""
# the point at share s of an element's first path (connector or svg), in page px
ON_PATH = """([id, s]) => {
  const p = document.querySelector(`[data-el='${id}'] path`), m = p.getScreenCTM();
  const q = p.getPointAtLength(p.getTotalLength() * s);
  return [m.a * q.x + m.c * q.y + m.e, m.b * q.x + m.d * q.y + m.f]; }"""
ANGLE = """(id) => { const n = document.querySelector(`[data-el='${id}']`);
  const m = new DOMMatrix(getComputedStyle(n).transform);
  return Math.atan2(m.b, m.a) * 180 / Math.PI; }"""
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    '<path id="loop" d="M10 50 C10 0 90 0 90 50" fill="none" stroke="#000"/></svg>'
)


def _shape(eid: str, at: list[float], kind: str = "rect") -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": kind, "fill": "#3366ff", "at": at}


def _dot(eid: str, x: float = 40, y: float = 600) -> dict[str, Any]:
    return _shape(eid, [x, y, 20, 20], "ellipse")


def _wire(eid: str, frm: str, to: str, **fields: Any) -> dict[str, Any]:
    return {"id": eid, "type": "connector", "from": frm, "to": to, **fields}


def _along(target: Any, path: Any, at: float = 0, dur: float = 2, **kw: Any) -> dict[str, Any]:
    return {"at": at, "target": target, "action": "along", "path": path, "dur": dur, **kw}


def _board(elements: list[Any], tl: list[Any], dur: float = 6.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": tl}
    return {"version": 1, "title": "along", "scenes": [{"canvas": canvas, "dur": dur}]}


def _load(session: Session, elements: list[Any], tl: list[Any], base: Path = Path(".")) -> None:
    board = _board(elements, tl)
    assert canvas_checks(board) == []
    resolved = resolve(board, base)
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _centre(session: Session, eid: str) -> tuple[float, float]:
    x, y = session.page.evaluate(CENTRE, eid)
    return x, y


def _on_path(session: Session, eid: str, share: float) -> tuple[float, float]:
    x, y = session.page.evaluate(ON_PATH, [eid, share])
    return x, y


def along_position_error_px(session: Session, tmp: Path) -> float:
    """Worst centre-to-path error over a connector whose end moves while the dot travels,
    a polyline, a circle and an svg path, at linear progress."""
    (tmp / "loop.svg").write_text(SVG)
    elements = [
        _shape("a", [100, 100, 160, 100]),
        _shape("b", [600, 400, 160, 100]),
        _wire("w", "a.right", "b.left", route="elbow", corner=8),
        {"id": "pic", "type": "svg", "src": "loop.svg", "at": [800, 100, 300, 300]},
        *(_dot(d) for d in ("d1", "d2", "d3", "d4")),
    ]
    tl = [
        _along("d1", "w", ease="linear"),
        {"at": 0.5, "dur": 1, "target": "b", "action": "animate", "to": {"at": [700, 250]}},
        _along("d2", [[100, 650], [500, 650], [500, 450]], ease="linear"),
        _along("d3", {"circle": [640, 360, 120], "from": 90, "to": 270}, ease="linear"),
        _along("d4", "pic#loop", ease="linear"),
    ]
    _load(session, elements, tl, tmp)
    worst = 0.0
    for t in (0.4, 1.0, 1.7):
        session.seek(t)
        s = t / 2
        x, y = _on_path(session, "w", s)
        worst = max(worst, math.dist(_centre(session, "d1"), (x, y)))
        # polyline: 400 px then 200 px
        d = 600 * s
        expect: tuple[float, float] = (100 + d, 650) if d <= 400 else (500, 650 - (d - 400))
        worst = max(worst, math.dist(_centre(session, "d2"), expect))
        a = math.radians(90 + 180 * s)
        expect = (640 + 120 * math.cos(a), 360 + 120 * math.sin(a))
        worst = max(worst, math.dist(_centre(session, "d3"), expect))
        worst = max(worst, math.dist(_centre(session, "d4"), _on_path(session, "pic", s)))
    return worst


def test_along_connector_midway_is_path_midpoint(session: Session, tmp_path: Path) -> None:
    elements = [
        _shape("a", [100, 100, 160, 100]),
        _shape("b", [600, 400, 160, 100]),
        _wire("w", "a.right", "b.left", route="curve"),
        _dot("dot"),
    ]
    _load(session, elements, [_along("dot", "w", ease="linear")])
    session.seek(1.0)
    error = math.dist(_centre(session, "dot"), _on_path(session, "w", 0.5))
    print(f"connector midpoint error = {error:.3f} px")
    assert error <= 1
    worst = along_position_error_px(session, tmp_path)
    print(f"along_position_error_px = {worst:.3f}")
    assert worst <= 1


def test_along_stagger_list_offsets_start_times(session: Session) -> None:
    dots = ["d1", "d2", "d3"]
    entry = _along(dots, [[100, 100], [700, 100]], dur=1, stagger=0.3, ease="linear")
    assert resolve_at([entry]) == [(0.0, 1.6)]  # the last dot ends 2 x 0.3 s later
    _load(session, [_dot(d) for d in dots], [entry])
    session.seek(0.7)
    for d, p in zip(dots, (0.7, 0.4, 0.1), strict=True):
        assert math.dist(_centre(session, d), (100 + 600 * p, 100)) <= 1
    session.seek(2.0)
    assert all(math.dist(_centre(session, d), (700, 100)) <= 1 for d in dots)


def test_along_circle_orbit_returns_to_start(session: Session) -> None:
    orbit = {"circle": [640, 360, 200], "from": 0, "to": 360}
    entry = _along("moon", orbit, dur=2, repeat=2, ease="linear")
    assert resolve_at([entry]) == [(0.0, 4.0)]
    _load(session, [_dot("moon")], [entry])
    for t, expect in ((0.0, (840, 360)), (1.0, (440, 360)), (2.0, (840, 360)), (3.0, (440, 360))):
        session.seek(t)
        assert math.dist(_centre(session, "moon"), expect) <= 1, t
    session.seek(5.0)
    assert math.dist(_centre(session, "moon"), (840, 360)) <= 1


def test_along_rotate_auto_matches_tangent(session: Session) -> None:
    tl = [
        _along("arrow", [[100, 500], [500, 100]], rotate="auto"),
        _along(
            "sat", {"circle": [900, 360, 150], "from": 0, "to": 360}, rotate="auto", ease="linear"
        ),
    ]
    _load(session, [_shape("arrow", [0, 600, 40, 20]), _shape("sat", [0, 0, 40, 20])], tl)
    session.seek(1.0)
    assert abs(session.page.evaluate(ANGLE, "arrow") + 45) < 0.5  # up and right
    # a quarter turn clockwise (y down): at the bottom, heading left
    session.seek(0.5)
    assert abs(abs(session.page.evaluate(ANGLE, "sat")) - 180) < 0.5


def test_along_reverse_seek_identical_frames(session: Session, tmp_path: Path) -> None:
    (tmp_path / "loop.svg").write_text(SVG)
    elements = [
        _shape("a", [100, 100, 160, 100]),
        _shape("b", [600, 400, 160, 100]),
        _wire("w", "a.right", "b.left", route="elbow", corner=8),
        {"id": "pic", "type": "svg", "src": "loop.svg", "at": [800, 100, 300, 300]},
        *(_dot(d) for d in ("d1", "d2", "d3", "m", "s")),
    ]
    tl = [
        _along(["d1", "d2", "d3"], "w", dur=1, stagger=0.3, repeat="loop", trail=0.3),
        {"at": 0.6, "dur": 1.2, "target": "b", "action": "animate", "to": {"at": [700, 150]}},
        _along("m", {"circle": [400, 500, 100], "from": 0, "to": 360}, rotate="auto", repeat=3),
        _along("s", "pic#loop", at=0.4, dur=1.5, trail=0.2),
    ]
    _load(session, elements, tl, tmp_path)
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    session.seek(1.0)  # every dot with a trail draws its ghosts under a copy of itself
    js = "() => [...document.querySelectorAll(\"[data-warp='trail']\")]"
    js += ".map((l) => l.children.length)"
    assert session.page.evaluate(js) == [9, 9, 9, 9]
    assert len(set(forward.values())) > 20
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


def test_along_path_naming_nothing_gives_e_target() -> None:
    def codes(path: Any, target: Any = "dot") -> list[tuple[str, str]]:
        board = _board([_dot("dot"), _shape("a", [0, 0, 50, 50])], [_along(target, path)])
        return [(f.pointer, f.code) for f in canvas_checks(board)]

    ptr = "/scenes/0/canvas/timeline/0"
    assert codes([[0, 0], [10, 10]]) == []
    assert codes("nope") == [(f"{ptr}/path", "E-TARGET")]
    assert codes("a") == [(f"{ptr}/path", "E-TARGET")]  # a shape is no path
    assert codes([[0, 0], [10, 10]], ["dot", "ghost"]) == [(f"{ptr}/target", "E-TARGET")]

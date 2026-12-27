"""`solid` turns and grows inside its box; `room` has its floor where things stand."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.elements_space import SOLIDS
from reelspec.find import USES
from reelspec.resolve import resolve
from reelspec.runtime import Session


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1000, 600)) as page:
        yield page


def _board(*els: Any, line: Any = ()) -> dict[str, Any]:
    canvas = {"size": [1000, 600], "elements": list(els), "timeline": list(line)}
    return {"version": 1, "title": "t", "scenes": [{"dur": 4, "canvas": canvas}]}


def _load(session: Session, *els: Any, line: Any = ()) -> None:
    out = resolve(_board(*els, line=line), Path("."))
    assert out.ok, out.findings
    session.load(out.board)


def _solid(**more: Any) -> dict[str, Any]:
    return {"id": "v", "type": "solid", "kind": "box", "at": [300, 100, 400, 400], **more}


HTML = "() => document.querySelector('[data-el=\"v\"]').innerHTML"
FACES = """() => [...document.querySelectorAll('[data-el="v"] path')]
  .map((n) => n.getAttribute('d'))"""
SEEN = """() => {
  const b = document.querySelector('[data-el="v"]').getBoundingClientRect();
  const all = [...document.querySelectorAll('[data-el="v"] g path, [data-el="v"] g ellipse')]
    .filter((n) => n.style.display !== 'none').map((n) => n.getBoundingClientRect());
  const most = (side) => Math.max(...all.map((r) => r[side]));
  const least = (side) => Math.min(...all.map((r) => r[side]));
  return { n: all.length, w: most('right') - least('left'), h: most('bottom') - least('top'),
    out: Math.max(...all.flatMap((r) => [b.left - r.left, b.top - r.top, r.right - b.right,
      r.bottom - b.bottom])) }; }"""


@pytest.mark.parametrize("kind", SOLIDS)
def test_a_solid_turns_inside_its_box(session: Session, kind: str) -> None:
    assert f"solid:{kind}" in USES
    _load(session, _solid(kind=kind, spin=90, tilt=35, edges="all"))
    for t in (0, 0.4, 1.3, 3.1):
        session.seek(t)
        assert session.page.evaluate(SEEN)["out"] < 2, t
        assert "NaN" not in session.page.evaluate(HTML)


def test_only_the_faces_towards_us_are_drawn(session: Session) -> None:
    for turn, tilt, faces in ((0, 0, 1), (30, 0, 2), (30, 20, 3), (30, -20, 3), (0, 90, 1)):
        _load(session, _solid(turn=turn, tilt=tilt))
        session.seek(0)
        assert session.page.evaluate(SEEN)["n"] == faces, (turn, tilt)


def test_it_turns_and_grows(session: Session) -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"dims": [2, 4, 2]}, "dur": 1}
    _load(session, _solid(dims=[2, 1, 2], tilt=0, turn=0), line=[go])
    session.seek(0)
    low = session.page.evaluate(SEEN)
    session.seek(2)
    high = session.page.evaluate(SEEN)
    assert high["out"] < 2
    assert high["h"] == pytest.approx(low["h"] * 4, rel=0.02)
    assert high["w"] == pytest.approx(low["w"], rel=0.02)
    go = {"at": 0, "target": "v", "action": "animate", "to": {"turn": 120}, "dur": 1}
    drawn = []
    for line, own in (([go], {}), ([], {"turn": 120})):
        _load(session, _solid(**own), line=line)
        session.seek(2)
        drawn.append(session.page.evaluate(FACES))
    assert drawn[0] == drawn[1]


def test_a_frame_depends_on_its_time_alone(session: Session) -> None:
    _load(session, _solid(kind="cylinder", spin=70, edges="solid"))
    seen = []
    for t in (1.3, 3, 0.2, 1.3):
        session.seek(t)
        seen.append(session.page.evaluate(HTML))
    assert seen[0] == seen[3] != seen[1]


def test_only_a_solid_turns_in_space() -> None:
    for to in ({"turn": 90}, {"tilt": 10}, {"dims": [1, 1, 1]}):
        go = {"at": 0, "target": "v", "action": "animate", "to": to, "dur": 1}
        assert canvas_checks(_board(_solid(), line=[go])) == []
        shape = {"id": "v", "type": "shape", "at": [0, 0, 100, 100]}
        (found,) = canvas_checks(_board(shape, line=[go]))
        assert found.pointer.endswith(f"/to/{next(iter(to))}")


@pytest.mark.parametrize("floor", ["plain", "boards", "tiles"])
@pytest.mark.parametrize("depth", [0.05, 0.4, 0.9])
def test_a_room_fills_its_box(session: Session, floor: str, depth: float) -> None:
    room = {"id": "v", "type": "room", "floor": floor, "depth": depth}
    more = {"window": [0.5, 0.2, 0.3, 0.3], "door": [0.1, 0.3, 0.2, 0.7], "ground": "#336699"}
    _load(session, room | more | {"at": [0, 0, 1000, 600]})
    session.seek(1)
    html = session.page.evaluate(HTML)
    assert "NaN" not in html and html.count("<path") < 200
    at = """() => [...document.querySelectorAll('[data-el="v"] path')].filter((n) => {
      const p = n.ownerSVGElement.createSVGPoint(); p.x = 500; p.y = 598;
      return n.style.fill !== 'none' && n.isPointInFill(p); }).length"""
    assert session.page.evaluate(at) > 0

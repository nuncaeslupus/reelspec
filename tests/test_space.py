"""`solid` turns and grows inside its box; `room` has its floor where things stand."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.elements import ELEMENTS
from reelspec.elements_space import SOLIDS
from reelspec.find import USES
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.templates import _canvas_defs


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
@pytest.mark.parametrize("far", [0.05, 0.4, 0.9])
def test_a_room_fills_its_box(session: Session, floor: str, far: float) -> None:
    room = {"id": "v", "type": "room", "floor": floor, "far": far}
    more = {"window": [0.5, 0.2, 0.3, 0.3], "door": [0.1, 0.3, 0.2, 0.7], "ground": "#336699"}
    _load(session, room | more | {"at": [0, 0, 1000, 600]})
    session.seek(1)
    html = session.page.evaluate(HTML)
    assert "NaN" not in html and html.count("<path") < 200
    at = """() => [...document.querySelectorAll('[data-el="v"] path')].filter((n) => {
      const p = n.ownerSVGElement.createSVGPoint(); p.x = 500; p.y = 598;
      return n.style.fill !== 'none' && n.isPointInFill(p); }).length"""
    assert session.page.evaluate(at) > 0


@pytest.mark.parametrize("ease", ["ease-out", "elastic", {"spring": 1}])
def test_growing_stays_inside_the_box(session: Session, ease: Any) -> None:
    sizes = ([2, 10, 2], [2, 0.1, 2], [6, 1, 1])
    line = [
        {"at": i, "target": "v", "action": "animate", "to": {"dims": d}, "dur": 1, "ease": ease}
        for i, d in enumerate(sizes)
    ]
    _load(session, _solid(dims=[2, 2, 2]), line=line)
    for step in range(33):
        session.seek(step / 10)
        assert session.page.evaluate(SEEN)["out"] < 2, step


@pytest.mark.parametrize("own", [{"dims": [2, 10, 2]}, {"props": {"dims": [2, 10, 2]}}])
def test_a_size_that_is_set_stays_inside_the_box(session: Session, own: Any) -> None:
    _load(session, _solid(dims=[2, 1, 2]), line=[{"at": 1, "target": "v", "action": "set"} | own])
    session.seek(0)
    low = session.page.evaluate(SEEN)
    session.seek(2)
    high = session.page.evaluate(SEEN)
    assert high["out"] < 2 and high["h"] > 3 * low["h"]


def test_four_sides_are_as_wide_as_a_box(session: Session) -> None:
    wide = []
    for own in ({"kind": "box"}, {"kind": "prism", "sides": 4}):
        _load(session, _solid(dims=[2, 2.6, 2], turn=0, tilt=0, **own))
        session.seek(0)
        wide.append(session.page.evaluate(SEEN)["w"])
    assert wide[0] == wide[1]


PLAIN = {
    "vehicle": {"kind": "car"},
    "animal": {"kind": "cow"},
    "weather": {"kind": "sun"},
    "solid": {"kind": "box"},
    "room": {},
}


@pytest.mark.parametrize("kind", PLAIN)
def test_what_is_drawn_once_is_not_painted_later(kind: str) -> None:
    el = {"id": "v", "type": kind, "at": [0, 0, 300, 300]} | PLAIN[kind]
    for how in (
        {"action": "animate", "to": {"fill": "#ff0000"}, "dur": 1},
        {"action": "set", "fill": "#ff0000"},
        {"action": "set", "props": {"fill": "#ff0000"}},
    ):
        (found,) = canvas_checks(_board(el, line=[{"at": 0, "target": "v"} | how]))
        assert "second one" in found.message or "accept 'set'" in found.message


@pytest.mark.parametrize(
    ("kind", "own"),
    [("weather", {"kind": "rain"}), ("room", {"wall": "#ff0000"}), ("solid", {"edge-width": 9})],
)
def test_a_field_drawn_once_cannot_be_set(kind: str, own: Any) -> None:
    el = {"id": "v", "type": kind, "at": [0, 0, 300, 300]} | PLAIN[kind]
    go = {"at": 0, "target": "v", "action": "set", "props": own}
    (found,) = canvas_checks(_board(el, line=[go]))
    assert "second one" in found.message or "accept 'set'" in found.message


@pytest.mark.parametrize(
    ("el", "field"),
    [
        ({"type": "solid", "kind": "box", "sides": 5}, "sides"),
        ({"type": "room", "window": [0.7, 0.2, 0.8, 0.5]}, "window"),
        ({"type": "room", "door": [0.1, 0.5, 0.2, 0.7]}, "door"),
    ],
)
def test_a_field_that_does_not_fit_is_refused(el: Any, field: str) -> None:
    (found,) = canvas_checks(_board({"id": "v", "at": [0, 0, 300, 300]} | el))
    assert found.pointer.endswith("/" + field)


def test_no_element_takes_the_name_of_a_field_every_element_has() -> None:
    shared = set(_canvas_defs()["element"]["properties"])
    taken = {
        n: found for n, e in ELEMENTS.items() if (found := shared & set(e.schema["properties"]))
    }
    old = {"checklist": {"style"}, "hand": {"style"}}  # theirs is older than the shared one
    assert taken == old


@pytest.mark.parametrize(("side", "width"), [(100, 3), (360, 14)])
def test_hidden_edges_keep_gaps(session: Session, side: int, width: int) -> None:
    _load(session, _solid(edges="all", at=[100, 100, side, side], **{"edge-width": width}))
    session.seek(0)
    dash, gap, line = session.page.evaluate("""() => {
      const n = document.querySelector('[data-el="v"] path[stroke-dasharray]');
      const [a, b] = n.getAttribute('stroke-dasharray').split(' ').map(Number);
      return [a, b, +n.getAttribute('stroke-width')]; }""")
    assert dash > line and gap > 2 * line


@pytest.mark.parametrize("kind", SOLIDS)
def test_what_stands_touches_the_lower_edge(session: Session, kind: str) -> None:
    grow = {"at": 0, "target": "v", "action": "animate", "to": {"dims": [2, 3, 2]}, "dur": 2}
    for at in ([300, 100, 400, 400], [300, 100, 200, 400], [300, 100, 400, 200]):
        el = _solid(kind=kind, stands=True, dims=[2, 1, 2], tilt=15, spin=30, at=at)
        _load(session, el, line=[grow])
        for t in (0, 1, 3):
            session.seek(t)
            low = session.page.evaluate(LOWEST)
            assert abs(low - min(at[2:]) * 0.015) < 3, (at, t, low)


LOWEST = """() => { const n = document.querySelector('[data-el="v"]');
  const all = [...n.querySelectorAll('g path, g ellipse')]
    .filter((e) => e.style.display !== 'none');
  return n.getBoundingClientRect().bottom
    - Math.max(...all.map((e) => e.getBoundingClientRect().bottom)); }"""


def test_a_door_near_the_floor_ends_on_it(session: Session) -> None:
    bottoms = set()
    for high in (0.66, 0.7, 0.75):
        el = {"id": "v", "type": "room", "door": [0.1, 0.3, 0.17, high], "at": [0, 0, 1000, 600]}
        _load(session, el)
        bottoms.add(session.page.evaluate(FACES)[-1])
    assert len(bottoms) == 1

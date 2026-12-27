"""`animal`: every kind draws inside its box, on its ground, and no foot slides as it goes."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.elements_animals import COLORS, KINDS, PIECES, animal_of
from reelspec.find import USES
from reelspec.resolve import resolve
from reelspec.runtime import Session

FOUR = [k for k, v in KINDS.items() if v["shape"] == "four"]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1000, 600)) as page:
        yield page


def _load(session: Session, *els: Any, line: Any = ()) -> None:
    canvas = {"size": [1000, 600], "elements": list(els), "timeline": list(line)}
    board = {"version": 1, "title": "t", "scenes": [{"dur": 4, "canvas": canvas}]}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    session.load(out.board)


def _animal(**more: Any) -> dict[str, Any]:
    return {"id": "v", "type": "animal", "kind": "dog", "at": [100, 100, 400, 300], **more}


BOX = """() => { const n = document.querySelector('[data-el="v"]'), b = n.getBoundingClientRect();
  const all = [...n.querySelectorAll('path, ellipse')]
    .filter((p) => !p.closest('clipPath, [clip-path]'))
    .map((p) => p.getBoundingClientRect()).filter((r) => r.width);
  const most = (k) => Math.max(...all.map((r) => r[k]));
  const least = (k) => Math.min(...all.map((r) => r[k]));
  return [least('left') - b.left, b.right - most('right'), least('top') - b.top,
    b.bottom - most('bottom')]; }"""
HTML = "() => document.querySelector('[data-el=\"v\"] svg').innerHTML"
# a point of each foot, on the screen: [x, y] each
FEET = """() => [...document.querySelectorAll('[data-el="v"] .foot')].map((p) => {
    const [x, y] = p.getAttribute('d').match(/-?[\\d.]+/g).map(Number);
    const q = new DOMPoint(x, y).matrixTransform(p.getScreenCTM()); return [q.x, q.y]; })"""


BODY = "() => document.querySelector('[data-el=\"v\"]').getBoundingClientRect().x"


@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_stands_on_its_ground_inside_its_box(session: Session, kind: str) -> None:
    _load(session, _animal(kind=kind))
    assert f"animal:{kind}" in USES
    for t in (0, 0.2, 0.5, 1.1):
        session.seek(t)
        left, right, above, below = session.page.evaluate(BOX)
        assert min(left, right, above) > -14 and below > -10, (t, left, right, above, below)
    if KINDS[kind]["shape"] == "four":
        assert below < 12


@pytest.mark.parametrize("kind", ["rabbit", "dog"])
def test_a_hop_stays_in_the_box(session: Session, kind: str) -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"at": [500, 100]}, "dur": 3}
    _load(session, _animal(kind=kind, gait="hop"), line=[go | {"ease": "linear"}])
    for i in range(20):
        session.seek(1 + i / 20)
        assert session.page.evaluate(BOX)[2] > -6, i


@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize(("gait", "far"), [("walk", 500), ("run", 500), ("walk", 120), ("run", 60)])
def test_a_foot_on_the_ground_does_not_slide(
    session: Session, gait: str, far: int, flip: bool
) -> None:
    to = [500 - far, 100] if flip else [far, 100]
    go = {"at": 0, "target": "v", "action": "animate", "to": {"at": to}, "dur": 3}
    way = {"at": [500, 100, 400, 300]} if flip else {}
    _load(session, _animal(gait=gait, flip=flip, **way), line=[go | {"ease": "linear"}])
    seen = still = 0
    for i in range(30):
        frames = []
        for t in (1 + i / 30, 1 + i / 30 + 0.01):
            session.seek(t)
            frames.append(session.page.evaluate(FEET))
        ground = max(y for _, y in frames[0])
        for (x0, y0), (x1, y1) in zip(*frames, strict=True):
            if abs(y0 - ground) < 0.15 and abs(y1 - ground) < 0.15:
                seen += 1
                still += abs(x1 - x0) < 0.2 * far / 300  # the whole of it goes far / 300 px
    assert seen > 20 and still / seen > 0.9, (still, seen)


def test_it_stands_when_it_does_not_go_and_steps_at_a_speed(session: Session) -> None:
    _load(session, _animal())
    stands = []
    for t in (0.5, 1.5):
        session.seek(t)
        stands.append(session.page.evaluate(FEET))
    assert stands[0] == stands[1]
    _load(session, _animal(speed=150))
    session.seek(0.5)
    assert session.page.evaluate(FEET) != stands[0]


def test_a_frame_depends_on_its_time_alone(session: Session) -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"at": [500, 100]}, "dur": 3}
    _load(session, _animal(), line=[go])
    session.seek(1.3)
    first = session.page.evaluate(HTML)
    for t in (3, 0, 1.3):
        session.seek(t)
    assert session.page.evaluate(HTML) == first


def test_only_an_animal_has_a_head_to_lower() -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"head": 90}, "dur": 1}
    box = {"id": "v", "type": "shape", "at": [0, 0, 100, 100]}
    scene = {"dur": 2, "canvas": {"size": [1000, 600], "elements": [box], "timeline": [go]}}
    found = canvas_checks({"version": 1, "title": "t", "scenes": [scene]})
    assert [f.pointer for f in found] == ["/scenes/0/canvas/timeline/0/to/head"]


def test_it_lowers_its_head(session: Session) -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"head": 90}, "dur": 1}
    _load(session, _animal(kind="horse"), line=[go])
    eye = """() => document.querySelector('[data-el="v"] svg > g > g > g:last-child')
      .getBoundingClientRect().bottom"""
    session.seek(0)
    up = session.page.evaluate(eye)
    session.seek(2)
    assert session.page.evaluate(eye) > up + 60


@pytest.mark.parametrize("piece", PIECES)
def test_a_piece_changes_the_drawing(session: Session, piece: str) -> None:
    seen = set()
    for name in PIECES[piece]:
        _load(session, _animal(**{piece: name}))
        session.seek(0.5)
        html = session.page.evaluate(HTML)
        assert "NaN" not in html and "undefined" not in html, name
        seen.add(re.sub(r"rs-animal-\d+", "", html))
    assert len(seen) == len(PIECES[piece]) - (piece in ("tail", "coat"))  # `fan`, `bands`: others'


def test_its_own_proportions_and_colours() -> None:
    of = animal_of({"kind": "dog", "size_of": {"legs": 2, "fat": 0.5}, "colors": {"body": "red"}})
    assert (of["legs"], of["deep"]) == (KINDS["dog"]["legs"] * 2, KINDS["dog"]["deep"] / 2)
    assert of["colors"]["body"] == "red" and set(of["colors"]) <= set(COLORS)
    assert animal_of({"kind": "whale", "size_of": {"legs": 2}, "tail": "curl"})["tail"] == 48


@pytest.mark.parametrize("kind", ["bird", "eagle"])
def test_a_bird_flies_or_stands(session: Session, kind: str) -> None:
    drawn = []
    for fly in (True, False):
        _load(session, _animal(kind=kind, fly=fly))
        session.seek(0.4)
        drawn.append(session.page.evaluate(HTML))
    assert drawn[0] != drawn[1]


@pytest.mark.parametrize("more", [{"ease": "in-out"}, {}, {"ease": "linear", "repeat": "loop"}])
@pytest.mark.parametrize("dur", [1, 3])
def test_a_foot_does_not_slide_as_the_pace_changes(session: Session, dur: int, more: Any) -> None:
    go = {"at": 0, "target": "v", "action": "animate", "to": {"at": [500, 100]}, "dur": dur}
    if "repeat" in more:
        path = [[300, 250], [700, 250]]
        go = {"at": 0, "target": "v", "action": "along", "path": path, "dur": dur}
    _load(session, _animal(), line=[go | more])
    slid = gone = 0.0
    last: list[Any] = []
    was = 0.0
    for i in range(round(dur * 0.25 * 60), round(dur * 0.75 * 60)):
        session.seek(i / 60)
        now = session.page.evaluate(FEET)
        if last:
            gone += session.page.evaluate(BODY) - was
            slid += min(abs(a[0] - b[0]) for a, b in zip(now, last, strict=True))
        last, was = now, session.page.evaluate(BODY)
    assert gone > 60 and slid < 0.1 * gone, (slid, gone)


def test_a_cut_is_no_step(session: Session) -> None:
    go = {"at": 2, "target": "v", "action": "animate", "to": {"at": [500, 100]}, "dur": 0}
    _load(session, _animal(), line=[go])
    session.seek(1)
    first = session.page.evaluate(FEET)
    for t in (1.95, 2, 2.05):
        session.seek(t)
        now = session.page.evaluate(FEET)
        assert [y for _, y in now] == pytest.approx([y for _, y in first], abs=0.01), t
        assert now[0][0] - now[1][0] == pytest.approx(first[0][0] - first[1][0], abs=0.01), t


@pytest.mark.parametrize("gait", ["walk", "run"])
def test_legs_do_not_snap_as_it_starts_and_stops(session: Session, gait: str) -> None:
    # farther than one stride, so that the middle of the way has a whole one to compare with
    go = {"at": 1, "target": "v", "action": "animate", "to": {"at": [350, 100]}, "dur": 1}
    _load(session, _animal(gait=gait), line=[go | {"ease": "linear"}])
    most, last = [0.0, 0.0], None
    for i in range(20, 80):
        session.seek(i / 30)
        box = 100 + 250 * min(1, max(0, i / 30 - 1))
        feet = [x - box for x, _ in session.page.evaluate(FEET)]
        if last:
            step = max(abs(a - b) for a, b in zip(feet, last, strict=True))
            mid = 1.3 < i / 30 < 1.7
            most[mid] = max(most[mid], step)
        last = feet
    assert most[0] < 1.8 * most[1], most

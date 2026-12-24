"""`boil` (`runtime/actions/boil.js`): an element shakes between redrawn copies of itself."""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import timeline
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
TEXT = {"id": "x", "type": "text", "text": "1024", "at": [60, 120, 520, 120], "size": 90}
LINE = {"id": "x", "type": "shape", "kind": "rect", "fill": "#ff0000", "at": [60, 180, 500, 4]}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _load(session: Session, tl: list[Any], el: Any = TEXT) -> None:
    canvas = {"size": list(SIZE), "elements": [el], "timeline": tl}
    scene = {"canvas": canvas, "dur": 4.0, "transition": "cut", "pace": "hold"}
    got = resolve({"version": 1, "title": "boil", "scenes": [scene]}, Path("."))
    assert got.ok, got.findings
    timeline.load(session, got.board)


def _boil(**params: Any) -> Any:
    return {"at": 0, "target": "x", "action": "boil", **params}


def _shot(session: Session, t: float) -> str:
    session.seek(t)
    return hashlib.sha256(session.page.screenshot()).hexdigest()


def test_the_copies_come_round_and_a_frame_depends_on_t_alone(session: Session) -> None:
    _load(session, [])
    plain = _shot(session, 1)
    _load(session, [_boil(rate=4, versions=3)])
    times = [0.05 + 0.25 * k for k in range(15)]  # one for each change, to the scene's end
    there = [_shot(session, t) for t in times]
    assert len({*there[:3], plain}) == 4  # three copies, none of them the plain text
    assert there == (there[:3] * 5)
    assert [_shot(session, t) for t in reversed(times)] == there[::-1]
    assert _shot(session, 0.2) == there[0]  # and still between two changes
    _load(session, [_boil(rate=4, versions=3)])
    assert _shot(session, times[1]) == there[1]


@pytest.mark.parametrize("ease", ["linear", "spring"])
def test_with_a_dur_it_comes_to_rest(session: Session, ease: str) -> None:
    _load(session, [])
    plain = _shot(session, 3)
    _load(session, [_boil(at=1, dur=1, ease=ease)])
    times = (0.5, 1.2, 1.5, 1.9, 2.0, 2.5)
    assert [_shot(session, t) == plain for t in times] == [True, *[False] * 3, True, True]


@pytest.mark.parametrize("name", ["pixelate-in", "blur-in", "fade-in", "slide-in"])
def test_it_runs_beside_another_action(session: Session, name: str) -> None:
    """The element is still hidden until it enters, and both show."""
    enter = {"at": 1, "target": "x", "action": name, "dur": 1}
    _load(session, [enter])
    alone = [_shot(session, t) for t in (0.5, 1.6)]
    _load(session, [_boil(), enter])
    both = [_shot(session, t) for t in (0.5, 1.6)]
    assert both[0] == alone[0] and both[1] != alone[1]


def test_a_thin_line_is_not_cut(session: Session) -> None:
    """The room to move is in px, not a share of a box 4 px tall."""
    _load(session, [_boil(by=20)], LINE)
    rows: set[int] = set()
    for t in (0.05, 0.2, 0.3):
        session.seek(t)
        img: Any = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
        red = [
            y
            for y in range(SIZE[1])
            for x in range(80, 540, 4)
            if img.getpixel((x, y))[0] > 180 and img.getpixel((x, y))[1] < 90
        ]
        assert red
        rows |= set(red)
    assert max(rows) - min(rows) > 12  # it bends well past its own 4 px


@pytest.mark.parametrize("bad", [{"versions": 1}, {"rate": 0}, {"by": 0}, {"speed": 3}])
def test_bad_values_are_found(bad: Any) -> None:
    canvas = {"elements": [TEXT], "timeline": [_boil(**bad)]}
    board = {"version": 1, "title": "b", "scenes": [{"canvas": canvas, "dur": 1}]}
    assert not resolve(board, Path(".")).ok


def _reach(session: Session, t: float) -> tuple[int, int, int, int]:
    """Bounds of what differs from the background's own corner."""
    session.seek(t)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    back = Image.new("RGB", img.size, img.getpixel((2, 2)))
    diff = ImageChops.difference(img, back).convert("L").point(lambda v: 255 * (v > 24))
    box = diff.getbbox()
    assert box is not None
    return box


def test_nothing_that_leaves_the_box_is_cut(session: Session) -> None:
    """Letters that fly far, and an element that grows, show whole at any seek."""
    small = {**TEXT, "at": [260, 160, 120, 40], "size": 20}
    fly = {"at": 0, "target": "x", "action": "explode-in", "dur": 2, "by": 250}
    grow = {"at": 0, "target": "x", "action": "animate", "to": {"at": [40, 40, 560, 280]}, "dur": 1}
    rect = {**LINE, "at": [40, 40, 60, 30]}
    for el, entry, t in ((small, fly, 0.6), (rect, grow, 0.9)):
        _load(session, [entry], el)
        want = _reach(session, t)
        _load(session, [entry, _boil(by=0.01)], el)
        for before in (0, 3):
            session.seek(before)
            got = _reach(session, t)
            assert all(abs(a - b) <= 2 for a, b in zip(got, want, strict=True)), (got, want)


def test_a_spotlight_still_darkens_the_rest(session: Session) -> None:
    light = {"at": 0, "target": "x", "action": "spotlight", "dur": 3}
    corner = []
    away = {"at": 0, "target": "camera", "action": "pan", "to": [90, 60], "dur": 0.1}
    for tl in ([light, away], [light, away, _boil()], [away]):
        _load(session, tl, {**LINE, "at": [500, 300, 60, 30]})
        session.seek(1)
        img: Any = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
        corner.append(img.getpixel((3, 3)))
    assert corner[0] == corner[1] != corner[2]


def test_a_boiling_scene_is_not_still(session: Session) -> None:
    def codes(tl: list[Any], over: list[Any] | None = None) -> list[str]:
        scene = {"canvas": {"size": list(SIZE), "elements": [TEXT], "timeline": tl}, "dur": 8}
        if over:
            scene["overlays"] = {"elements": [{**TEXT, "id": "over"}], "timeline": over}
        got = resolve({"version": 1, "title": "b", "scenes": [scene]}, Path("."))
        assert got.ok, got.findings
        return [f.code for f in timeline.load(session, got.board).findings]

    assert "W-STATIC-HOLD" in codes([]) and "W-STATIC-HOLD" in codes([_boil(dur=1)])
    assert "W-STATIC-HOLD" not in codes([_boil()])
    assert "W-STATIC-HOLD" not in codes([], [{**_boil(), "target": "over"}])

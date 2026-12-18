"""Masks, containers, groups and marquee (R29, R30; `runtime/actions/motion.js`,
`runtime/elements/connect.js`, registry entries in `actions_motion.py` and
`elements_connect.py`): `wipe-in`/`wipe-out` from a side or radial, containers clipping
their children, `modal` `scope:`, `group` with shared actions and `marquee`.

Gate: `reverse_seek_diffs == 0` over a board with a clipped marquee group, wipes, a group
fade and a scoped modal, seeked forward then backward.
"""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
BG = (255, 255, 255)
BLUE = (51, 102, 255)
CENTRE = """(id) => { const r = document.querySelector(`[data-el='${id}']`).getBoundingClientRect();
  return [r.x + r.width / 2, r.y + r.height / 2]; }"""


def _shape(eid: str, at: list[Any], **kw: Any) -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": "rect", "fill": "#3366ff", "at": at, **kw}


def _board(elements: list[Any], tl: list[Any], dur: float = 8.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl}
    return {"version": 1, "title": "groups", "scenes": [{"canvas": canvas, "dur": dur}]}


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


def _pixels(session: Session, t: float) -> Any:  # an RGB image: getpixel gives (r, g, b)
    session.seek(t)
    return Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")


def _near(c: tuple[int, ...], want: tuple[int, ...], tol: int = 6) -> bool:
    return all(abs(a - b) <= tol for a, b in zip(c, want, strict=True))


def _centre(session: Session, eid: str) -> tuple[float, float]:
    x, y = session.page.evaluate(CENTRE, eid)
    return x, y


def test_wipe_in_left_half_reveals_left_half(session: Session) -> None:
    elements = [_shape("a", [100, 100, 400, 200]), _shape("b", [100, 400, 400, 200])]
    tl = [
        {"at": 0, "target": "a", "action": "wipe-in", "from": "left", "dur": 2, "ease": "linear"},
        {"at": 0, "target": "b", "action": "wipe-in", "from": "radial", "dur": 2},
    ]
    _load(session, elements, tl)
    img = _pixels(session, 1.0)
    assert _near(img.getpixel((120, 200)), BLUE) and _near(img.getpixel((290, 200)), BLUE)
    assert _near(img.getpixel((310, 200)), BG) and _near(img.getpixel((480, 200)), BG)
    img = _pixels(session, 0.0)
    assert _near(img.getpixel((300, 500)), BG)  # radial: nothing yet
    img = _pixels(session, 2.0)
    assert _near(img.getpixel((480, 200)), BLUE)
    assert _near(img.getpixel((102, 402)), BLUE)  # radial covers the corners at the end
    # wipe-out from the top keeps the bottom half at half way
    _load(session, elements[:1], [{"at": 0, "target": "a", "action": "wipe-out",
                                   "from": "top", "dur": 2, "ease": "linear"}])  # fmt: skip
    img = _pixels(session, 1.0)
    assert _near(img.getpixel((300, 280)), BLUE) and _near(img.getpixel((300, 120)), BG)


def test_card_clips_child_outside_box(session: Session) -> None:
    elements = [
        {"id": "c", "type": "card", "at": [100, 100, 300, 200]},
        _shape("inner", [150, 40, 300, 60], **{"in": "c"}),  # runs past the card's right edge
        _shape("x", [700, 100, 100, 100]),
        _shape("y", [760, 100, 100, 100]),
        {"id": "g", "type": "group", "items": ["x", "y"], "clip": True, "at": [700, 100, 120, 100]},
    ]
    _load(session, elements, [])
    img = _pixels(session, 0.5)
    assert _near(img.getpixel((350, 180)), BLUE)  # inside the card
    assert _near(img.getpixel((450, 180)), BG)  # past it: clipped
    assert _near(img.getpixel((810, 150)), BLUE)
    assert _near(img.getpixel((840, 150)), BG)  # past the group's box


def test_modal_scope_dims_only_container(session: Session) -> None:
    elements = [
        {"id": "phone", "type": "card", "at": [100, 100, 500, 500]},
        {
            "id": "m",
            "type": "modal",
            "title": "Allow?",
            "scope": "phone",
            "dim": 0.5,
            "at": [200, 250, 300, 200],
        },  # fmt: skip
    ]
    _load(session, elements[:1], [])
    plain = _pixels(session, 0.5).getpixel((130, 560))  # the card, undimmed
    _load(session, elements, [])
    img = _pixels(session, 0.5)
    inside, outside = img.getpixel((130, 560)), img.getpixel((900, 400))
    assert _near(outside, BG), outside  # the page outside the scope is not dimmed
    assert all(abs(c - p / 2) <= 3 for c, p in zip(inside, plain, strict=True)), (inside, plain)


def test_group_fade_out_hides_every_item(session: Session) -> None:
    elements = [
        _shape("c1", [100, 100, 100, 100]),
        _shape("c2", [300, 100, 100, 100]),
        _shape("c3", [500, 300, 100, 100]),
        {"id": "g", "type": "group", "items": ["c1", "c2", "c3"]},
    ]
    tl = [
        {"at": 0, "target": "g", "action": "animate", "to": {"at": [200, 200]}, "dur": 1},
        {"at": 0, "target": "c2", "action": "animate", "to": {"at": [300, 0]}, "dur": 1},
        {"at": 2, "target": "g", "action": "fade-out", "dur": 1},
    ]
    _load(session, elements, tl)
    session.seek(1.5)  # the group moved by (100, 100); c2's own move composes after it
    assert _centre(session, "c1") == pytest.approx((250, 250), abs=1)
    assert _centre(session, "c2") == pytest.approx((450, 150), abs=1)
    assert _centre(session, "c3") == pytest.approx((650, 450), abs=1)
    img = _pixels(session, 3.5)
    for xy in ((250, 250), (450, 150), (650, 450)):
        assert _near(img.getpixel(xy), BG), xy


def test_marquee_wraps_after_one_span(session: Session) -> None:
    chips = [_shape(f"k{i}", [100 + 200 * i, 300, 150, 60]) for i in range(5)]
    group = {"id": "strip", "type": "group", "items": [c["id"] for c in chips]}
    tl = [{"at": 1, "target": "strip", "action": "marquee", "by": -200, "speed": 40}]
    _load(session, [*chips, group], tl)
    for t, dx in ((0, 0), (1, 0), (3.5, -100), (5.9, -196), (6, 0), (7, -40)):
        session.seek(t)
        assert _centre(session, "k0")[0] == pytest.approx(175 + dx, abs=1), t


def test_group_marquee_reverse_seek_identical_frames(session: Session) -> None:
    chips = [_shape(f"k{i}", [100 + 200 * i, 300, 150, 60]) for i in range(6)]
    elements = [
        *chips,
        {
            "id": "strip",
            "type": "group",
            "items": [c["id"] for c in chips],
            "clip": True,
            "at": [100, 280, 800, 100],
        },  # fmt: skip
        {"id": "phone", "type": "card", "at": [900, 60, 300, 400]},
        {
            "id": "m",
            "type": "modal",
            "title": "Allow?",
            "scope": "phone",
            "at": [930, 160, 240, 160],
        },
        _shape("w1", [100, 500, 300, 150]),
        _shape("w2", [500, 500, 300, 150], kind="ellipse"),
    ]
    tl = [
        {"at": 0, "target": "strip", "action": "marquee", "by": -200, "speed": 90},
        {"at": 0.3, "target": "w1", "action": "wipe-in", "from": "right", "dur": 1},
        {"at": 0.5, "target": "w2", "action": "wipe-in", "from": "radial", "dur": 1},
        {"at": 0.2, "target": "m", "action": "pop-in"},
        {"at": 1.4, "target": "strip", "action": "animate", "to": {"at": [100, 220]}, "dur": 0.6},
        {"at": 2.0, "target": "strip", "action": "fade-out", "dur": 0.6},
        {"at": 1.8, "target": "w1", "action": "wipe-out", "from": "bottom", "dur": 0.6},
    ]
    _load(session, elements, tl)
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 20
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


def test_group_and_scope_naming_nothing_give_e_target() -> None:
    def codes(elements: list[Any], tl: list[Any] | None = None) -> list[tuple[str, str]]:
        return [(f.pointer, f.code) for f in canvas_checks(_board(elements, tl or []))]

    ptr = "/scenes/0/canvas/elements"
    a, b = _shape("a", [0, 0, 50, 50]), _shape("b", [60, 0, 50, 50])
    assert codes([a, b, {"id": "g", "type": "group", "items": ["a", "b"]}]) == []
    assert codes([a, {"id": "g", "type": "group", "items": ["a", "ghost"]}]) == [
        (f"{ptr}/1/items/1", "E-TARGET")
    ]
    twice = [a, {"id": "g", "type": "group", "items": ["a"]}, {"type": "group", "items": ["a"]}]
    assert codes(twice) == [(f"{ptr}/2/items/0", "E-TARGET")]
    nested = [{"id": "c", "type": "card"}, _shape("s", [0, 0, 9, 9], **{"in": "c"})]
    assert codes([*nested, {"type": "group", "items": ["s"]}]) == [(f"{ptr}/2/items/0", "E-TARGET")]
    assert codes([{"type": "modal", "scope": "nope"}]) == [(f"{ptr}/0/scope", "E-TARGET")]
    # a list target overlapping one of its ids on the same property is E-TIMELINE
    tl = [
        {"at": 0, "target": ["a", "b"], "action": "along", "path": [[0, 0], [9, 9]], "dur": 2},
        {"at": 1, "target": "b", "action": "along", "path": [[0, 0], [9, 9]]},
    ]
    assert codes([a, b], tl) == [("/scenes/0/canvas/timeline/1", "E-TIMELINE")]


def test_group_holding_itself_or_a_cycle_is_an_error() -> None:
    from reelspec.elements_connect import group_errors

    ids = {"a", "b", "x"}
    assert group_errors("a", ["a"], ids, {})[0][1].endswith("cannot hold themselves")
    placed: dict[str, str] = {}
    assert group_errors("a", ["b"], ids, placed) == []
    assert group_errors("b", ["a"], ids, placed)[0][1].endswith("cannot hold themselves")

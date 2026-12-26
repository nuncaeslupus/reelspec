"""`depth` on an element (`depth.py`, `runtime/canvas.js` `share`) and the camera's `turn`.

Gate: `depth_zero_frame_difference == 0`: a board with `depth: 0` draws what it draws
without; nor does any depth change a frame while the camera rests.
"""

import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
GO = {"at": 0.5, "target": "camera", "dur": 0.5}


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as session:
        yield session


def _block(eid: str, x: float, **more: Any) -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": "rect", "at": [x, 160, 40, 40], **more}


def _resolved(elements: Any, tl: Any = ()) -> Any:
    canvas = {"size": list(SIZE), "bg": "#20243a", "elements": elements, "timeline": list(tl)}
    board = {"version": 1, "title": "D", "scenes": [{"canvas": canvas, "dur": 2}]}
    return resolve(board, Path.cwd())


def _load(page: Session, elements: Any, tl: Any = ()) -> None:
    out = _resolved(elements, tl)
    assert out.ok, out.findings
    timeline.load(page, out.board)


def _errors(elements: Any, tl: Any = ()) -> list[tuple[str, str]]:
    out = _resolved(elements, tl)
    found = [*out.findings, *(canvas_checks(out.board) if out.ok else [])]
    return [(f.code, f.pointer) for f in found if f.severity == "error"]


def _shot(page: Session, t: float) -> bytes:
    page.seek(t)
    return page.screenshot("png")


def _middle(page: Session, eid: str, t: float) -> tuple[float, float, float]:
    """(x, y, width) of an element on the page."""
    page.seek(t)
    x, y, w = page.page.evaluate(
        "(id) => { const r = document.querySelector(`[data-el=${id}]`).getBoundingClientRect();"
        " return [r.x + r.width / 2, r.y + r.height / 2, r.width]; }",
        eid,
    )
    return x, y, w


def test_depth_near_moves_more_than_far(page: Session) -> None:
    row = [_block("near", 200, depth=-0.5), _block("on", 280), _block("far", 360, depth=1),
           _block("sky", 440, depth=3)]  # fmt: skip
    _load(page, row, [{**GO, "action": "pan", "by": [40, 20]}])
    ids = ("near", "on", "far", "sky")
    moved = []
    for eid in ids:
        (x, y, _), (x1, y1, _) = _middle(page, eid, 0.2), _middle(page, eid, 1.5)
        moved.append((round(x - x1, 1), round(y - y1, 1)))
    assert moved == [(80, 40), (40, 20), (20, 10), (10, 5)]


def test_a_zoom_reaches_far_things_less(page: Session) -> None:
    row = [_block("near", 200, depth=-0.5), _block("on", 280), _block("far", 360, depth=1)]
    _load(page, row, [{**GO, "action": "zoom-to", "to": [320, 180], "scale": 2}])
    widths = [_middle(page, eid, 1.5)[2] for eid in ("near", "on", "far")]
    assert widths == pytest.approx([160, 80, 40 * math.sqrt(2)], abs=0.5)


@pytest.mark.parametrize("depth", [0, 1, -0.5, 6])
def test_depth_draws_the_same_until_the_camera_moves(page: Session, depth: float) -> None:
    move = {"at": 0.2, "target": "a", "action": "slide-in", "from": "left"}
    pan = {**GO, "action": "pan", "by": [60, 0]}
    text = {"id": "t", "type": "text", "text": "Hills", "at": [240, 100], "size": 40}
    for tl, times in (([move], (0.3, 1.5)), ([move, pan], (0.3, 0.75, 1.5))):
        frames = []
        for more in ({}, {"depth": depth}):
            _load(page, [_block("a", 200, **more), text, _block("b", 220)], tl)
            frames.append([_shot(page, t) for t in times])
        same = [a == b for a, b in zip(*frames, strict=True)]
        assert same == [t < 0.5 or tl == [move] or depth == 0 for t in times]


def test_a_laid_out_container_takes_a_depth(page: Session) -> None:
    items = [{"id": "t", "type": "text", "text": "Hi", "size": 40}, {"type": "text", "text": "All"}]
    rows = []
    for more in ({}, {"depth": 1}):
        row = {"type": "row", "items": items, **more}
        canvas = {"size": list(SIZE), "layout": "page", "elements": [row],
                  "timeline": [{**GO, "action": "pan", "by": [40, 0]}]}  # fmt: skip
        board = {"version": 1, "title": "D", "scenes": [{"canvas": canvas, "dur": 2}]}
        out = resolve(board, Path.cwd())
        assert out.ok, out.findings
        timeline.load(page, out.board)
        rows.append([_middle(page, "t", t)[0] for t in (0.2, 1.5)])
    (x, x1), (y, y1) = rows
    assert y == x
    assert (x - x1, y - y1) == pytest.approx((40, 20))


def test_the_camera_gets_to_what_stands_at_a_depth(page: Session) -> None:
    for action in ("zoom-to", "pan", "follow"):
        for depth in (3, -0.5):
            _load(page, [_block("a", 420, depth=depth)], [{**GO, "action": action, "to": "a"}])
            assert _middle(page, "a", 1.5)[:2] == pytest.approx((320, 180), abs=0.5)


def test_a_turn_turns_the_picture_beside_a_zoom(page: Session) -> None:
    turn = {**GO, "action": "turn", "rotate": 90}
    _load(page, [_block("a", 420), _block("f", 420, depth=3)], [turn])
    assert _middle(page, "a", 0.2)[:2] == pytest.approx((440, 180))
    for eid in "af":  # clockwise: what was on the right is below
        assert _middle(page, eid, 1.5)[:2] == pytest.approx((320, 300))
    zoom = {**GO, "action": "zoom-to", "to": [320, 180], "scale": 0.5}
    back = {**turn, "at": 1.2, "rotate": 0}
    _load(page, [_block("a", 420)], [turn, zoom, back])
    assert _middle(page, "a", 1.1)[:2] == pytest.approx((320, 240))
    assert _middle(page, "a", 1.9)[:2] == pytest.approx((380, 180))
    forward = [_shot(page, t) for t in (0.6, 0.9, 1.4)]
    assert [_shot(page, t) for t in (1.4, 0.9, 0.6)] == forward[::-1]


def test_a_fast_turn_counts_as_camera_travel(page: Session) -> None:
    _load(page, [_block("a", 420)], [{**GO, "action": "turn", "rotate": 90}])
    (move,) = page.motion()
    assert (move["action"], move["cursor"]) == ("turn", False)
    assert move["px"] == pytest.approx(math.pi / 2 * 320)


def test_depth_belongs_to_what_holds_the_rest() -> None:
    card = {"id": "c", "type": "card", "at": [100, 100, 300, 200]}
    child = {**_block("a", 20), "at": [20, 20, 40, 40], "in": "c"}
    group = {"id": "g", "type": "group", "items": ["a"]}
    note = {"type": "footnote", "text": "Small"}
    assert _errors([{**card, "depth": 1}, child]) == []
    at = "/scenes/0/canvas/elements/{}/depth"
    assert _errors([card, {**child, "depth": 1}]) == [("E-ELEMENT", at.format(1))]
    assert _errors([_block("a", 100, depth=1), group]) == [("E-ELEMENT", at.format(0))]
    assert _errors([{**note, "depth": 1}]) == [("E-ELEMENT", at.format(0))]
    assert _errors([_block("a", 100, depth=-1)])[0][0] == "E-SCHEMA"


def test_what_points_at_another_depth_is_reported_when_the_camera_moves() -> None:
    pan = {**GO, "action": "pan", "by": [40, 0]}
    far, on = _block("far", 100, depth=2), _block("on", 300)
    mark = {"type": "highlight", "target": "far"}
    here = [("E-ELEMENT", "/scenes/0/canvas/elements/1/target")]
    assert _errors([far, mark], [pan]) == here
    assert _errors([far, mark]) == [], "the camera rests"
    assert _errors([far, {**mark, "depth": 2}], [pan]) == []
    wire = {"type": "connector", "from": "far.right", "to": "on"}
    assert ("E-ELEMENT", "/scenes/0/canvas/elements/2/from") in _errors([far, on, wire], [pan])
    assert _errors([far, {"type": "shine", "target": "far"}], [pan]) == []
    cursor = {"id": "ptr", "type": "cursor", "kind": "pointer", "at": [20, 20]}
    move = {"at": 0.1, "target": "ptr", "action": "move", "to": "far", "dur": 0.3}
    assert _errors([far, cursor], [move, pan]) == [("E-ELEMENT", "/scenes/0/canvas/timeline/0/to")]


def test_what_has_a_depth_may_be_larger_than_the_canvas() -> None:
    wide = {**_block("a", 0), "at": [-100, 0, 840, 360]}
    assert _errors([wide])[0][0] == "E-OVERFLOW"
    assert _errors([{**wide, "depth": 0}]) == _errors([{**wide, "depth": 4}]) == []


def test_a_text_is_measured_on_a_shape_at_the_same_depth(page: Session) -> None:
    """The layers of a depth hide nothing from the checks."""
    for depth in ({}, {"depth": 2}):
        plate = {**_block("p", 100), "at": [100, 100, 300, 160], "fill": "#ffffff", **depth}
        text = {"id": "t", "type": "text", "at": [120, 140], "text": "Pale", "color": "#f0f0f0"}
        _load(page, [plate, {**text, **depth}])
        row = next(m for m in page.measure() if m["pointer"].endswith("/text"))
        assert row["bg"] == [255, 255, 255]


@pytest.mark.parametrize("action", ["morph", "genie-out"])
def test_a_warped_element_stays_over_the_rest(page: Session, action: str) -> None:
    """As it does without a depth, the camera at rest."""
    go = {"at": 0.2, "target": "a", "action": action, "to": "b", "dur": 1}
    shots = []
    for more in ({}, {"depth": 1}):
        a, b = _block("a", 200, fill="#ffffff", **more), _block("b", 260, fill="#ff0000", **more)
        _load(page, [a, b, _block("c", 210, fill="#00ff00")], [go])
        shots.append([_shot(page, t) for t in (0.5, 0.7, 0.9)])
    assert shots[0] == shots[1]


def test_the_camera_ends_on_a_deep_element_named_by_its_pointer(page: Session) -> None:
    to = "/canvas/elements/0"
    _load(page, [_block("a", 420, depth=3)], [{**GO, "action": "zoom-to", "to": to}])
    assert _middle(page, "a", 1.5)[:2] == pytest.approx((320, 180), abs=0.5)


def test_a_shake_moves_near_and_far_alike(page: Session) -> None:
    mark = {"id": "h", "type": "highlight", "target": "a"}
    pan = {**GO, "action": "pan", "by": [60, 0], "at": 0}
    shake = {**GO, "action": "shake", "px": 30, "dur": 1}
    _load(page, [_block("a", 420, depth=3), mark], [shake])
    apart = [_middle(page, "a", t)[0] - _middle(page, "h", t)[0] for t in (0.2, 0.7, 0.9, 1.1)]
    assert apart == pytest.approx([0] * 4, abs=0.1)
    assert _middle(page, "a", 0.7)[0] != pytest.approx(440, abs=0.5)
    _load(page, [_block("a", 420, depth=3)], [pan, shake])
    assert _middle(page, "a", 1.8)[0] == pytest.approx(440 - 60 / 4, abs=0.1)


@pytest.mark.parametrize(
    ("elements", "tl", "at"),
    [
        ([{"type": "highlight", "target": "/canvas/elements/0"}], [], "elements/1/target"),
        ([{"type": "modal", "title": "Hi", "scope": "far"}], [], "elements/1/scope"),
        (
            [{"id": n, "type": "cursor", "at": [9, 9]} for n in ("p", "q")],
            [{"at": 0, "target": ["p", "q"], "action": "move", "to": "far"}],
            "timeline/1/to",
        ),
        (
            [
                {"id": "card", "type": "card", "at": [0, 0, 90, 90], "depth": 1},
                {"type": "highlight", "in": "card", "target": "far"},
            ],
            [],
            "elements/2/target",
        ),
        (
            [
                _block("b", 300, depth=2),
                {"id": "line", "type": "connector", "from": "far", "to": "b", "depth": 2},
                _block("dot", 10),
            ],
            [{"at": 0, "target": "dot", "action": "along", "path": "line"}],
            "timeline/1/path",
        ),
    ],
)
def test_every_link_between_two_depths_is_an_error(elements: Any, tl: Any, at: str) -> None:
    pan = {**GO, "action": "pan", "by": [60, 0]}
    found = _errors([_block("far", 420, depth=2), *elements], [pan, *tl])
    assert found == [("E-ELEMENT", "/scenes/0/canvas/" + at)]


def test_a_flow_stands_at_its_depth(page: Session) -> None:
    flow = {"id": "f", "type": "flow", "nodes": [{"id": "a"}, {"id": "b"}], "edges": [["a", "b"]]}
    pan = {**GO, "action": "pan", "by": [60, 0]}
    _load(page, [{**flow, "at": [100, 100, 300, 100], "depth": 1}], [pan])
    assert _middle(page, "f", 0)[0] - _middle(page, "f", 1.5)[0] == pytest.approx(30, abs=0.5)


def test_a_deep_flow_may_be_larger_than_the_canvas() -> None:
    flow = {"id": "f", "type": "flow", "nodes": [{"id": "a"}, {"id": "b"}], "edges": [["a", "b"]]}
    wide = {**flow, "at": [-300, 100, 200, 100]}
    assert _errors([wide]) != []
    assert _errors([{**wide, "depth": 2}]) == []
    listed = {"id": "l", "type": "list", "at": [20, 20, 200, 100], "items": [{"text": "One"}]}
    assert _errors([{**listed, "depth": 1}]) == []


@pytest.mark.parametrize("deep", [1, 0])
def test_a_mark_reads_the_depth_of_a_flow_in_a_layout(deep: float) -> None:
    flow = {"id": "f", "type": "flow", "nodes": [{"id": "a"}, {"id": "b"}], "edges": [["a", "b"]]}
    mark = {"type": "highlight", "target": "f", "depth": 1}
    canvas = {
        "size": list(SIZE),
        "layout": "stack",
        "elements": [{**flow, "depth": deep}, {**mark, "at": [0, 0]}],
        "timeline": [{**GO, "action": "pan", "by": [60, 0]}],
    }
    board = {"version": 1, "title": "D", "scenes": [{"canvas": canvas, "dur": 2}]}
    out = resolve(board, Path.cwd())
    assert out.ok, out.findings
    apart = [f for f in canvas_checks(out.board) if "`depth`" in f.message]
    assert bool(apart) == (deep == 0)


def test_an_overlay_on_a_pointer_stays_with_the_deep_element(page: Session) -> None:
    pan = {**GO, "action": "pan", "by": [60, 0]}
    block = _block("a", 420, depth=2)
    canvas = {"size": list(SIZE), "elements": [block], "timeline": [pan]}
    spot = {"at": 0.1, "target": "/canvas/elements/0", "action": "spotlight", "dur": 1.8}
    over = {"elements": [{"type": "footnote", "text": "Note"}], "timeline": [spot]}
    scene = {"canvas": canvas, "overlays": over, "dur": 2}
    out = resolve({"version": 1, "title": "D", "scenes": [scene]}, Path.cwd())
    assert out.ok, out.findings
    timeline.load(page, out.board)
    for t in (0.4, 0.7, 1.5):
        page.seek(t)
        a, hole = page.page.evaluate(
            "() => { const a = document.querySelector('[data-el=a]');"
            " const hole = [...document.querySelectorAll('[data-layer] > div, .canvas-stage div')]"
            ".find((n) => n.style.boxShadow.includes('4000px'));"
            " return [a, hole].map((n) => n.getBoundingClientRect().x); }"
        )
        assert hole == pytest.approx(a, abs=0.1)

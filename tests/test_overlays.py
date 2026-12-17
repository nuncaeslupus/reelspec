"""Overlays on any scene: annotation elements (`runtime/elements/annotations.js`, registry
entries in `elements_annotations.py`) placed on element ids, regions and template field
pointers, above template and canvas scenes alike.

Gate: `overlay_anchor_error_px <= 2`, the largest distance between an overlay's anchor and
what it targets: a highlight's box against the measured text box of a field, of a canvas
element and of a region; a cursor's tip against the centre of a field.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.presets import load_presets
from reelspec.render import page_board
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
ANNOTATIONS = ("arrow", "callout", "balloon", "highlight", "badge", "footnote", "cursor")
ANCHOR_PX = 2.0

Box = dict[str, float]


def _board(scenes: list[Any], **header: Any) -> dict[str, Any]:
    board = {"version": 1, "title": "overlays", **header, "scenes": scenes}
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _load(session: Session, board: dict[str, Any]) -> timeline.Timeline:
    return timeline.load(session, board)


def _boxes(session: Session, t: float) -> dict[str, dict[str, Any]]:
    return {r["target"]: r for r in session.boxes(t)}


def _text_box(session: Session, pointer: str) -> Box:
    rows = [m for m in session.measure() if m["pointer"] == pointer]
    assert len(rows) == 1, pointer
    box: Box = rows[0]["text"]
    return box


def _edge_error(a: Box, b: Box) -> float:
    """Largest gap between matching edges of two boxes."""
    edges = (
        (a["x"], b["x"]),
        (a["y"], b["y"]),
        (a["x"] + a["w"], b["x"] + b["w"]),
        (a["y"] + a["h"], b["y"] + b["h"]),
    )
    return max(abs(p - q) for p, q in edges)


def _centre(b: Box) -> tuple[float, float]:
    return b["x"] + b["w"] / 2, b["y"] + b["h"] / 2


TITLE: dict[str, Any] = {"title": {"text": "reelspec", "sub": "Promo videos from a checked board"}}
CANVAS: dict[str, Any] = {
    "size": [1080, 608],
    "elements": [{"id": "card", "type": "shape", "at": [200, 150, 300, 120]}],
}
CURSORS = ("pointer", "hand", "touch")


@pytest.fixture(scope="module")
def anchored(session: Session) -> dict[str, float]:
    """Anchor errors in px, by case: highlights on a field, a canvas element and a region;
    each cursor kind's tip on a field's centre."""
    overlays = [
        {"id": "hl", "type": "highlight", "target": "/title/text"},
        *({"id": f"cur-{k}", "type": "cursor", "kind": k, "target": "/title/sub"} for k in CURSORS),
    ]
    canvas_overlays = [
        {"id": "on-card", "type": "highlight", "kind": "circle", "target": "card"},
        {"id": "on-region", "type": "highlight", "kind": "marker", "target": [100, 400, 240, 60]},
    ]
    board = _board(
        [
            {**TITLE, "overlays": overlays, "dur": 2, "transition": "cut"},
            {"canvas": CANVAS, "overlays": canvas_overlays, "dur": 1, "transition": "cut"},
        ]
    )
    tl = _load(session, board)
    out: dict[str, float] = {}
    boxes = _boxes(session, 1.8)
    out["highlight field"] = _edge_error(
        boxes["hl"]["box"], _text_box(session, "/scenes/0/title/text")
    )
    sub = _centre(_text_box(session, "/scenes/0/title/sub"))
    for kind in CURSORS:
        tip = boxes[f"cur-{kind}"]["tip"]
        out[f"cursor {kind} tip"] = max(abs(tip["x"] - sub[0]), abs(tip["y"] - sub[1]))
    # canvas 1080x608 letterboxed into 1280x720: k = 1280 / 1080, top offset 0
    k = SIZE[0] / 1080
    oy = (SIZE[1] - 608 * k) / 2
    boxes = _boxes(session, tl.scenes[1].start + 0.5)
    card = {"x": 200 * k, "y": oy + 150 * k, "w": 300 * k, "h": 120 * k}
    region = {"x": 100 * k, "y": oy + 400 * k, "w": 240 * k, "h": 60 * k}
    out["highlight canvas element"] = _edge_error(boxes["on-card"]["box"], card)
    out["highlight region"] = _edge_error(boxes["on-region"]["box"], region)
    return out


def overlay_anchor_error_px(anchored: dict[str, float]) -> float:
    return max(anchored.values())


def test_overlay_anchors_on_template_field(anchored: dict[str, float]) -> None:
    error = overlay_anchor_error_px(anchored)
    print(f"overlay_anchor_error_px = {error:.3f} over {len(anchored)} anchors: {anchored}")
    assert anchored["highlight field"] <= ANCHOR_PX
    assert error <= ANCHOR_PX


def test_cursor_overlay_on_template_scene(anchored: dict[str, float]) -> None:
    assert [k for k in CURSORS if anchored[f"cursor {k} tip"] > ANCHOR_PX] == []


def _target_findings(board: dict[str, Any]) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in static_checks(board) if f.code == "E-TARGET"]


def test_overlay_unknown_target_reports_e_target() -> None:
    board = {
        "version": 1,
        "title": "t",
        "scenes": [
            {
                **TITLE,
                "overlays": [
                    {"type": "highlight", "target": "nope"},
                    {"type": "badge", "text": "new", "target": "/title/missing"},
                    {"type": "arrow", "from": [10, 10], "to": "/outro/text"},
                    {"type": "cursor", "target": "/title/sub"},
                ],
            },
            {
                "canvas": CANVAS,
                "overlays": [
                    {"type": "callout", "text": "here", "target": "card"},
                    {"type": "highlight", "target": "/canvas/size"},
                    {"type": "highlight", "target": "/canvas/elements/0"},
                ],
            },
        ],
    }
    assert _target_findings(board) == [
        ("E-TARGET", "/scenes/0/overlays/0/target"),
        ("E-TARGET", "/scenes/0/overlays/1/target"),
        ("E-TARGET", "/scenes/0/overlays/2/to"),
        ("E-TARGET", "/scenes/1/overlays/1/target"),
    ]


def test_footnote_inside_safe_area(session: Session) -> None:
    preset = load_presets()["tiktok"]  # wide margins on every side
    top, right, bottom, left = preset.safe_area
    w, h = preset.size
    note = "Simulated, with sample data; numbers are illustrative only"
    canvas = {"size": [1080, 608], "elements": [{"type": "shape", "at": [0, 0, 1080, 608]}]}
    board = _board(
        [
            {**TITLE, "overlays": [{"id": "fn", "type": "footnote", "text": note}], "dur": 1},
            {"canvas": canvas, "overlays": [{"id": "fn2", "type": "footnote", "text": note}]},
        ],
        preset="tiktok",
    )
    session.page.set_viewport_size({"width": w, "height": h})
    try:
        tl = timeline.load(session, page_board(board, preset))
        boxes = {**_boxes(session, 0.5), **_boxes(session, tl.scenes[1].start + 0.6)}
    finally:
        session.page.set_viewport_size({"width": SIZE[0], "height": SIZE[1]})
    # the canvas (1080x608 letterboxed at k = 1) ends above the safe area's bottom
    floor = {"fn": h - bottom, "fn2": min(h - bottom, (h - 608) / 2 + 608)}
    for key in ("fn", "fn2"):
        b = boxes[key]["box"]
        assert b["w"] > 0 and b["h"] > 0
        assert b["x"] >= left - 0.5 and b["y"] >= top - 0.5, (key, b)
        assert b["x"] + b["w"] <= w - right + 0.5 and b["y"] + b["h"] <= h - bottom + 0.5, (key, b)
        assert floor[key] - 40 <= b["y"] + b["h"] <= floor[key], (key, b)  # at the bottom


@pytest.fixture(scope="module")
def every_kind_board() -> dict[str, Any]:
    overlays = {
        "elements": [
            {"id": "hl", "type": "highlight", "kind": "spotlight", "target": "/title/text"},
            {"id": "box", "type": "highlight", "kind": "box", "target": "/title/sub"},
            {"id": "co", "type": "callout", "text": "the name", "target": "/title/text"},
            {
                "id": "bl",
                "type": "balloon",
                "text": "hi!",
                "side": "bottom",
                "target": "/title/sub",
            },
            {"id": "bd", "type": "badge", "text": "new", "target": "box"},
            {"id": "ar", "type": "arrow", "from": [120, 620], "to": "box", "kind": "hand"},
            {"id": "ar2", "type": "arrow", "from": "co", "to": [1100, 120], "kind": "curved"},
            {"id": "fn", "type": "footnote", "text": "Sample data", "align": "right"},
            {"id": "cur", "type": "cursor", "kind": "hand", "at": [900, 500]},
        ],
        "timeline": [
            {"at": 0, "target": "ar", "action": "draw"},
            {"at": 0.2, "target": "co", "action": "typewriter"},
            {"at": 0.5, "target": "/title/sub", "action": "spotlight"},
            {"at": 0.5, "target": [40, 40, 100, 100], "action": "pulse"},
        ],
    }
    return _board([{**TITLE, "overlays": overlays, "dur": 3}])


def test_every_annotation_renders_and_seeks_deterministically(
    session: Session, every_kind_board: dict[str, Any]
) -> None:
    tl = _load(session, every_kind_board)
    assert tl.scenes[0].anim == pytest.approx(2.0)  # the spotlight entry ends at 0.5 + 1.5
    boxes = _boxes(session, 2.5)
    for key in ("hl", "box", "co", "bl", "bd", "ar", "ar2", "fn", "cur"):
        assert boxes[key]["box"]["w"] > 0 and boxes[key]["box"]["h"] > 0, key
    assert abs(boxes["cur"]["tip"]["x"] - 900) <= ANCHOR_PX
    assert abs(boxes["cur"]["tip"]["y"] - 500) <= ANCHOR_PX
    order = [0.1, 0.4, 0.9, 2.5]
    shots = {}
    for t in order:
        session.seek(t)
        shots[t] = session.screenshot("png")
    for t in reversed(order):
        session.seek(t)
        assert session.screenshot("png") == shots[t], t
    assert len(set(shots.values())) == len(order)


def test_overlay_timeline_counts_in_python_anim(every_kind_board: dict[str, Any]) -> None:
    from reelspec.checks.static import default_anim

    assert default_anim(every_kind_board["scenes"][0]) == pytest.approx(2.0)


def test_annotation_elements_registered() -> None:
    assert set(ANNOTATIONS) <= set(ELEMENTS)
    for name in ANNOTATIONS:
        assert ELEMENTS[name].example.get("type") == name


def test_overlay_on_template_with_own_layout(session: Session) -> None:
    # gallery zoomIn reads its cells' geometry in its own layout hook; the overlay wrapper
    # must forward it, or the first frame finds no geometry
    items = [{"html": "<b>one</b>"}, {"html": "<b>two</b>"}]
    gallery = {"gallery": {"items": items, "zoomIn": True}, "dur": 3}
    board = _board([{**gallery, "overlays": [{"id": "fn", "type": "footnote", "text": "note"}]}])
    _load(session, board)
    for t in (0.5, 2.5, 0.1):
        session.seek(t)
    assert _boxes(session, 1.0)["fn"]["box"]["w"] > 0

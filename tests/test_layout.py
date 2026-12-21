"""Containers and the canvas `layout:` root (v0.7 T1, `layout.py`, `runtime/layout.js`).

Each board in `tests/fixtures/layout/` is resolved, loaded at its design size (so page px
are design px) and its boxes compared with `expected.json`, worked out by hand from the
CSS flex and grid rules the containers stand for.
"""

import copy
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import layout
from reelspec.canvas import canvas_checks, to_source
from reelspec.model import validate
from reelspec.resolve import load_board, resolve
from reelspec.runtime import Session

FIXTURES = Path(__file__).parent / "fixtures" / "layout"
EXPECTED: dict[str, dict[str, list[float]]] = json.loads((FIXTURES / "expected.json").read_text())
SIZE = (800, 450)
TOL = 1.0  # px: the plan's gate, layout_fixture_box_error_px <= 1

Boxes = dict[str, list[float]]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(name: str) -> dict[str, Any]:
    resolved = load_board(FIXTURES / f"{name}.yaml", font_mode="offline")
    assert [f for f in resolved.findings if f.severity == "error"] == []
    board: dict[str, Any] = resolved.board
    return board


def _boxes(session: Session, board: dict[str, Any], t: float = 0.0) -> Boxes:
    session.load(board)
    rows = session.boxes(t)
    return {r["target"]: [r["box"][k] for k in ("x", "y", "w", "h")] for r in rows}


def _error(got: Boxes, want: Boxes) -> float:
    return max(abs(g - w) for k in want for g, w in zip(got[k], want[k], strict=True))


def test_layout_fixtures_boxes_match_expected_within_1px(session: Session) -> None:
    errors = {}
    for name, want in EXPECTED.items():
        got = _boxes(session, _board(name))
        assert set(want) <= set(got), name
        errors[name] = _error(got, want)
    worst = max(errors.values())
    print(f"layout_fixture_box_error_px == {worst:.3f} over {len(errors)} fixtures")
    assert len(errors) == 8
    assert worst <= TOL, errors


def _in_form(board: dict[str, Any]) -> dict[str, Any]:
    """The board with every container's `items` written as `in:` elements appended to the
    list (breadth first), every container keeping its id."""
    out = copy.deepcopy(board)
    els = out["scenes"][0]["canvas"]["elements"]
    for el in els:  # grows while it runs: children appended are visited too
        for child in el.pop("items", []) if el["type"] in layout.CONTAINERS else []:
            els.append({**child, "in": el["id"]})
    return out


def test_layout_items_and_in_forms_give_same_boxes(session: Session) -> None:
    for name in ("page", "split", "nested"):
        written = _in_form(yaml.safe_load((FIXTURES / f"{name}.yaml").read_text()))
        assert validate(written) == []
        inline = _boxes(session, _board(name))
        flat = _boxes(session, resolve(written, FIXTURES, font_mode="offline").board)
        assert set(inline) == set(flat)
        assert _error(flat, inline) <= 0.01, name


def test_layout_boxes_equal_at_t0_and_end(session: Session) -> None:
    board = {
        "version": 1,
        "title": "frozen",
        "scenes": [
            {
                "dur": 3,
                "canvas": {
                    "size": list(SIZE),
                    "layout": "stack",
                    "elements": [
                        {"type": "text", "id": "h", "text": "Quarter in numbers"},
                        {"type": "list", "id": "l", "items": ["One"]},
                        {"type": "shape", "id": "s"},
                    ],
                    "timeline": [
                        {"at": 0, "target": "h", "action": "typewriter", "dur": 1},
                        {"at": 0.5, "target": "l", "action": "insert", "item": "Two"},
                        {"at": 1, "target": "l", "action": "insert", "item": "Three"},
                        {"at": 1.5, "target": "s", "action": "fade-in"},
                    ],
                },
            }
        ],
    }
    resolved = resolve(board, FIXTURES, font_mode="offline")
    assert [f for f in resolved.findings if f.severity == "error"] == []
    start = _boxes(session, resolved.board, 0.0)
    end = _boxes(session, resolved.board, 2.9)
    assert set(start) == {"h", "l", "s"}
    assert _error(end, start) <= 0.01
    assert start["s"][1] > start["l"][1] + 3 * 20  # the list was laid out with all its items
    # reverse seek on one loaded session: end, then back to 0
    rows = [session.boxes(t) for t in (2.9, 0.0)]
    back = {r["target"]: [r["box"][k] for k in ("x", "y", "w", "h")] for r in rows[1]}
    assert _error(back, start) <= 0.01


def test_flatten_moves_items_after_their_container_and_points_back() -> None:
    board: dict[str, Any] = {
        "version": 1,
        "title": "t",
        "scenes": [
            {
                "canvas": {
                    "elements": [
                        {"type": "row", "items": [{"type": "shape"}, {"type": "text", "text": 1}]},
                        {"type": "shape", "id": "x"},
                    ]
                }
            }
        ],
    }
    flat = layout.flatten(board)
    els = flat["scenes"][0]["canvas"]["elements"]
    assert [e.get("id") for e in els] == ["_row1", None, None, "x"]
    assert [e.get("in") for e in els] == [None, "_row1", "_row1", None]
    assert "items" not in els[0] and "items" in board["scenes"][0]["canvas"]["elements"][0]
    assert layout.source(flat, "/scenes/0/canvas/elements/2/text") == (
        "/scenes/0/canvas/elements/0/items/1/text"
    )
    assert layout.source(flat, "/scenes/0/canvas/elements/3") == "/scenes/0/canvas/elements/1"


def test_gap_steps_come_from_the_density_part() -> None:
    board: dict[str, Any] = {
        "theme": {"density": {"gap": 10, "padding": 8}},
        "scenes": [
            {
                "canvas": {
                    "layout": "page",
                    "elements": [
                        {"type": "stack", "gap": "loose", "pad": "tight"},
                        {"type": "row"},
                        {"type": "grid", "gap": 5},
                    ],
                }
            }
        ],
    }
    layout.resolve_gaps(board)
    canvas = board["scenes"][0]["canvas"]
    assert canvas["_gap"] == 10
    assert [(e["gap"], e["pad"]) for e in canvas["elements"]] == [(20, 4), (10, 0), (5, 0)]
    bare: dict[str, Any] = {"scenes": [{"canvas": {"elements": [{"type": "row"}]}}]}
    layout.resolve_gaps(bare)
    assert bare["scenes"][0]["canvas"]["elements"][0]["gap"] == layout.BASE_PX


@pytest.mark.parametrize(
    "bad",
    [
        {"gap": "1px;color:red"},
        {"pad": "calc(1px)"},
        {"align": "baseline;x"},
        {"size": ["100px", 20]},
        {"gap": 1e9},
    ],
)
def test_container_knobs_reject_raw_css(bad: dict[str, Any]) -> None:
    el = {"type": "row", "at": [0, 0], **bad}
    board = {"version": 1, "title": "t", "scenes": [{"canvas": {"elements": [el]}}]}
    assert validate(board) != []


def test_slot_off_a_page_and_split_without_two_children_are_e_layout() -> None:
    board = {
        "version": 1,
        "title": "t",
        "scenes": [
            {
                "dur": 1,
                "canvas": {
                    "layout": "stack",
                    "elements": [
                        {"type": "shape", "slot": "top"},
                        {"type": "split", "items": [{"type": "shape"}]},
                    ],
                },
            }
        ],
    }
    assert validate(board) == []
    flat = layout.flatten(board)
    found = [to_source(flat, f) for f in canvas_checks(flat) if f.code == "E-LAYOUT"]
    assert sorted(f.pointer for f in found) == [
        "/scenes/0/canvas/elements/0/slot",
        "/scenes/0/canvas/elements/1",
    ]


def test_v06_board_untouched_by_flatten() -> None:
    board = {"version": 1, "title": "t", "scenes": [{"canvas": {"elements": [{"type": "shape"}]}}]}
    assert layout.flatten(board) == board


def test_page_ignores_raw_css_in_knobs_that_skip_the_schema(session: Session) -> None:
    hostile = "red;background:url(x)"
    row = {"type": "row", "id": "r", "at": [0, 0], "gap": hostile, "pad": hostile,
           "align": hostile, "justify": hostile, "size": [hostile, 10]}  # fmt: skip
    canvas = {"size": list(SIZE), "elements": [row, {"type": "shape", "in": "r"}]}
    session.load({"version": 1, "title": "t", "scenes": [{"dur": 1, "canvas": canvas}]})
    css: str = session.page.evaluate("() => document.querySelector('[data-el=r]').style.cssText")
    assert "url(" not in css and "red" not in css

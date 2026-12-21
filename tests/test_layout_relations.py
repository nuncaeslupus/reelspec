"""Relations (v0.7 T2, `layout.py`, `runtime/layout.js`): `below`, `above`, `beside`,
`near` and `align: {to, edge}`, each with an optional `gap`.

Each board is resolved and loaded at its design size (page px are design px) and its boxes
compared with the boxes worked out by hand below: shapes are 160 x 100, icons 48 x 48, and
the default gap is the density `normal` step, 24 px.
"""

import copy
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import layout
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

HERE = Path(__file__).parent
SIZE = (800, 450)
TOL = 1.0  # px: the plan's gate, layout_fixture_box_error_px <= 1
Json = dict[str, Any]
Boxes = dict[str, list[float]]


def _board(*elements: Json, **canvas: Any) -> Json:
    scene = {"dur": 2, "canvas": {"size": list(SIZE), **canvas, "elements": list(elements)}}
    return {"version": 1, "title": "relations", "scenes": [scene]}


def _shape(id: str, **kw: Any) -> Json:
    return {"type": "shape", "id": id, **kw}


def _icon(id: str, **kw: Any) -> Json:
    return {"type": "icon", "id": id, "name": "check", **kw}


FIXTURES: dict[str, tuple[Json, Boxes]] = {
    "below-above": (
        _board(_shape("t", at=[320, 100]), _shape("b", below="t", gap=20), _icon("i", above="t")),
        {"t": [320, 100, 160, 100], "b": [320, 220, 160, 100], "i": [376, 28, 48, 48]},
    ),
    "beside": (
        _board(
            _shape("t", at=[300, 150]),
            _shape("r", beside="t", side="right", gap=10),
            _icon("l", beside="t", side="left"),
        ),
        {"t": [300, 150, 160, 100], "r": [470, 150, 160, 100], "l": [228, 176, 48, 48]},
    ),
    # listed before what they depend on: placed in dependency order, not list order
    "align-chain": (
        _board(
            _icon("b", below="a", align={"to": "t", "edge": "left"}),
            _icon("d", beside="t", align={"to": "a", "edge": "top"}),
            _icon("c", align={"to": "t", "edge": "right"}),
            _icon("a", below="t", gap="loose"),
            _shape("t", at=[100, 50]),
        ),
        {
            "t": [100, 50, 160, 100],
            "a": [156, 198, 48, 48],
            "b": [100, 270, 48, 48],
            "c": [212, 0, 48, 48],
            "d": [284, 198, 48, 48],
        },
    ),
    # a related element leaves the flow (k2 sits right after k1), inside a container too
    "flow": (
        _board(
            _shape("k1"),
            _shape("k2"),
            _icon("n", below="k1"),
            {
                "type": "row",
                "id": "r",
                "at": [400, 300, 400, 150],
                "items": [_shape("m"), _icon("q", above="m")],
            },  # fmt: skip
            layout="row",
        ),
        {
            "k1": [0, 0, 160, 100],
            "k2": [184, 0, 160, 100],
            "n": [56, 124, 48, 48],
            "m": [400, 300, 160, 100],
            "q": [456, 228, 48, 48],
        },
    ),
}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _resolved(board: Json) -> Json:
    resolved = resolve(copy.deepcopy(board), HERE, font_mode="offline")
    assert [f for f in resolved.findings if f.severity == "error"] == []
    out: Json = resolved.board
    return out


def _boxes(session: Session, board: Json, t: float = 0.0) -> Boxes:
    session.load(board)
    return {r["target"]: [r["box"][k] for k in ("x", "y", "w", "h")] for r in session.boxes(t)}


def _error(got: Boxes, want: Boxes) -> float:
    return max(abs(g - w) for k in want for g, w in zip(got[k], want[k], strict=True))


def test_relations_fixtures_match_expected_within_1px(session: Session) -> None:
    errors = {}
    for name, (board, want) in FIXTURES.items():
        assert validate(board) == [], name
        got = _boxes(session, _resolved(board))
        assert set(want) <= set(got), name
        errors[name] = _error(got, want)
    worst = max(errors.values())
    print(f"layout_fixture_box_error_px == {worst:.3f} over {len(errors)} relation fixtures")
    assert len(errors) == 4
    assert worst <= TOL, errors


def test_near_stays_inside_safe_area(session: Session) -> None:
    safe = (40, 40, 40, 40)  # top, right, bottom, left: the safe area is [40, 40, 720, 370]
    board = _board(
        _shape("t1", at=[620, 175]),  # no room on its right: near goes below
        _icon("n1", near="t1"),
        _shape("t2", at=[40, 340]),  # room on its right, nudged up into the safe area
        _icon("n2", near="t2"),
    )
    got = _boxes(session, {**_resolved(board), "_safe": list(safe)})
    assert _error(got, {"n1": [676, 299, 48, 48], "n2": [224, 362, 48, 48]}) <= TOL
    for n in ("n1", "n2"):
        x, y, w, h = got[n]
        assert x >= 40 and x + w <= 760 and y >= 40 and y + h <= 410, (n, got[n])


def _layout_errors(board: Json) -> list[tuple[str, str]]:
    assert validate(board) == []
    found = resolve(board, HERE, font_mode="offline").findings
    return sorted((f.pointer, f.message) for f in found if f.code == "E-LAYOUT")


def test_relation_cycle_gives_e_layout_naming_cycle() -> None:
    found = _layout_errors(_board(_shape("a", below="b"), _shape("b", beside="a")))
    assert len(found) == 1
    pointer, message = found[0]
    assert pointer == "/scenes/0/canvas/elements/0/below"
    assert "a below b" in message and "b beside a" in message
    # through a container: r is placed from x, which r holds
    found = _layout_errors(_board({"type": "row", "id": "r", "below": "x", "items": [_shape("x")]}))
    assert len(found) == 1 and "r below x" in found[0][1] and "x in r" in found[0][1]
    assert _layout_errors(_board(_shape("s", align={"to": "s", "edge": "left"})))[0][1] == (
        "relation cycle: s align s"
    )


def test_relation_to_unknown_or_unplaceable_id_is_e_layout() -> None:
    board = _board(
        _shape("a", below="ghost"),
        _shape("b", align={"to": "nobody", "edge": "top"}),
        _shape("c", at=[0, 0], beside="a"),
        _shape("d", below="a", near="a"),
        {"type": "callout", "id": "co", "text": "hi", "target": "a", "below": "a"},
        _shape("e", above="co"),
    )
    found = _layout_errors(board)
    pointers = [p for p, _ in found]
    assert pointers == [
        "/scenes/0/canvas/elements/0/below",
        "/scenes/0/canvas/elements/1/align/to",
        "/scenes/0/canvas/elements/2/beside",
        "/scenes/0/canvas/elements/3/near",
        "/scenes/0/canvas/elements/4/below",
        "/scenes/0/canvas/elements/5/above",
    ]
    assert "'ghost'" in found[0][1] and "'nobody'" in found[1][1]


def test_child_under_items_with_its_own_in_is_e_layout() -> None:
    board = _board(
        _shape("other", at=[0, 0]),
        {"type": "row", "id": "r", "items": [_shape("x", **{"in": "other"})]},
    )
    found = _layout_errors(board)
    assert [p for p, _ in found] == ["/scenes/0/canvas/elements/1/items/0/in"]


@pytest.mark.parametrize(
    "bad",
    [
        {"below": "a;color:red"},
        {"beside": "a", "side": "top"},
        {"align": {"to": "a", "edge": "calc(1px)"}},
        {"align": {"to": "a", "edge": "left", "x": 1}},
        {"below": "a", "gap": "1px"},
        {"below": "a", "gap": 1e9},
        {"side": "left"},
        {"gap": 4},
        {"align": "center"},
    ],
)
def test_relation_values_reject_raw_css(bad: Json) -> None:
    assert validate(_board(_shape("a", at=[0, 0]), _shape("z", **bad))) != []


def test_relation_align_on_text_keeps_its_text_align_field() -> None:
    board = _board(
        _shape("a", at=[0, 0]),
        {"type": "text", "id": "x", "text": "hi", "below": "a", "align": "center"},
        {"type": "text", "id": "y", "text": "hi", "align": {"to": "a", "edge": "left"}},
    )
    assert validate(board) == []
    els = _resolved(board)["scenes"][0]["canvas"]["elements"]
    assert els[1]["align"] == "center"
    assert "align" not in els[2] and els[2]["_rel"]["align"] == {"to": "a", "edge": "left"}
    assert layout.RELATIONS == ("below", "above", "beside", "near")

"""`at` in words, `blocks` of the board's own, and the scene that is too small for its frame."""

import copy
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render
from reelspec.checks.browser import layout_checks
from reelspec.resolve import resolve

ROOT = Path(__file__).parents[1]
TABLE = {"id": "table", "type": "shape", "at": [100, 300, 400, 100]}


def _board(*els: Any, line: Any = (), **more: Any) -> dict[str, Any]:
    canvas = {"size": [1000, 600], "elements": list(els), "timeline": list(line)}
    return {"version": 1, "title": "t", **more, "scenes": [{"canvas": canvas}]}


def _cup(**at: Any) -> dict[str, Any]:
    return {"id": "cup", "type": "shape", "at": at}


def _canvas(board: Any) -> Any:
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    return out.board["scenes"][0]["canvas"]


@pytest.mark.parametrize(
    ("at", "want"),
    [
        ({"above": "table", "size": [40, 60]}, [280, 240, 40, 60]),
        ({"above": "table", "size": [40, 60], "align": 0, "gap": 5}, [100, 235, 40, 60]),
        ({"below": "table", "size": [40, 60], "align": 1}, [460, 400, 40, 60]),
        ({"left_of": "table", "size": [40, 60], "gap": -10}, [70, 340, 40, 60]),
        ({"right_of": "table", "size": [40, 60], "align": 0}, [500, 300, 40, 60]),
        ({"above": "table"}, [220, 200, 160, 100]),  # the size a shape has by itself
        ({"in": "table", "size": ["50%", "50%"]}, [200, 325, 200, 50]),
        ({"in": "frame", "size": [100, "50%"], "align": [1, 1], "gap": 20}, [880, 280, 100, 300]),
    ],
)
def test_a_place_in_words_is_a_box(at: Any, want: Any) -> None:
    board = _board(_cup(**at), TABLE)  # what it goes by may come later in the list
    before = copy.deepcopy(board)
    assert _canvas(board)["elements"][0]["at"] == want
    assert board == before


def test_a_chain_a_group_and_an_overlay() -> None:
    spoon = {"id": "spoon", "type": "shape", "at": {"above": "cup", "size": [10, 10]}}
    both = {"id": "both", "type": "group", "items": ["table", "cup"]}
    bird = {"id": "bird", "type": "shape", "at": {"above": "both", "size": [20, 20]}}
    els = _canvas(_board(TABLE, spoon, _cup(above="table", size=[40, 60]), both, bird))["elements"]
    assert els[1]["at"] == [295, 230, 10, 10] and els[4]["at"] == [290, 220, 20, 20]
    board = _board(TABLE)
    board["scenes"][0]["overlays"] = [TABLE, _cup(above="table", size=[40, 60])]
    out = resolve(board, Path("."))
    assert out.ok and out.board["scenes"][0]["overlays"][1]["at"] == [280, 240, 40, 60]


@pytest.mark.parametrize(("to", "want"), [({}, [280, 200]), ({"size": [4, 4]}, [298, 296, 4, 4])])
def test_an_element_is_taken_to_a_place_in_words(to: Any, want: Any) -> None:
    cup = {"id": "cup", "type": "shape", "at": [0, 0, 40, 100]}
    go = {"at": 1, "target": "cup", "action": "animate", "to": {"at": {"above": "table", **to}}}
    assert _canvas(_board(TABLE, cup, line=[go]))["timeline"][0]["to"]["at"] == want


@pytest.mark.parametrize(
    ("at", "said"),
    [
        ({"above": "chair", "size": [4, 4]}, "no element is called 'chair'"),
        ({"above": "cup", "size": [4, 4]}, "wait for each other"),
        ({"size": [4, 4]}, "takes one of above"),
        ({"above": "table", "in": "table", "size": [4, 4]}, "takes one of above"),
        ({"above": "frame", "size": [4, 4]}, "goes with `in`"),
        ({"above": "words", "size": [4, 4]}, "in numbers to go by"),
        ({"above": "table", "size": [4, 4], "align": [0, 1]}, "one number as `align`"),
    ],
)
def test_a_place_that_is_none_is_said(at: Any, said: str) -> None:
    words = {"id": "words", "type": "text", "text": "a", "at": [0, 0]}
    found = resolve(_board(TABLE, words, _cup(**at)), Path(".")).findings
    wrong = [f for f in found if f.code == "E-TARGET"]
    assert [f.pointer for f in wrong] == ["/scenes/0/canvas/elements/2/at"]
    assert said in wrong[0].message


@pytest.mark.parametrize("at", [{"above": 3}, {"above": "table", "size": 4}, {"over": "table"}, {}])
def test_no_shape_of_a_place_breaks_it(at: Any) -> None:
    assert not resolve(_board(TABLE, _cup(**at)), Path(".")).ok


AFTER_A = {"right_of": "a", "size": [100, 100]}
LEG = {"id": "leg", "type": "shape", "at": {"below": "top", "size": [10, 90]}}
STOOL = {
    "size": [100, 100],
    "params": {"wood": {"type": "colour", "default": "#aa7744"}},
    "elements": [{"id": "top", "type": "shape", "fill": "{{wood}}", "at": [0, 0, 100, 10]}, LEG],
}


def test_a_boards_own_object_is_used_by_its_name_and_in_others() -> None:
    pair = {
        "size": [300, 100],
        "elements": [
            {"id": "a", "type": "stool", "at": [0, 0, 100, 100]},
            {
                "id": "b",
                "type": "stool",
                "wood": "{{c}}",
                "at": AFTER_A,
            },
        ],
        "params": {"c": {"type": "colour", "default": "#112233"}},
    }
    use = {"id": "p", "type": "pair", "c": "{{red}}", "at": {"above": "table", "size": [300, 100]}}
    more = {"blocks": {"stool": STOOL, "pair": pair}, "vars": {"red": "#ff0000"}}
    els = {e["id"]: e for e in _canvas(_board(TABLE, use, **more))["elements"]}
    assert els["p"]["at"] == [150, 200, 300, 100]
    assert els["p-b"]["at"] == [100, 0, 100, 100] and els["p-b"]["in"] == "p"
    assert els["p-b-leg"]["at"] == [45, 10, 10, 90] and els["p-b-leg"]["in"] == "p-b"
    assert (els["p-a-top"]["fill"], els["p-b-top"]["fill"]) == ("#aa7744", "#ff0000")


@pytest.mark.parametrize(
    ("blocks", "at"),
    [
        ({"a": {}}, "/blocks/a"),
        (3, "/blocks"),
        ({"shape": STOOL}, "/blocks/shape"),
        ({"a": {"elements": [{"type": "a"}]}}, "/scenes/0/canvas/elements/0"),
        (
            {"a": {"elements": [{"type": "text", "text": "{{x}}", "at": [0, 0]}]}},
            "/blocks/a",
        ),
        ({"a": {"elements": [LEG]}}, "/blocks/a/elements/0/at"),
    ],
)
def test_a_wrong_object_is_said_where_it_is(blocks: Any, at: str) -> None:
    use = {"id": "u", "type": "a", "at": [0, 0, 100, 100]}
    out = resolve(_board(use, blocks=blocks), Path("."))
    assert at in [f.pointer for f in out.findings if f.severity == "error"], out.findings


def test_a_small_scene_is_told_and_a_full_one_is_not() -> None:
    def row(j: int, *ink: float) -> dict[str, Any]:
        return {"pointer": f"/scenes/0/canvas/elements/{j}", "type": "shape", "element": f"e{j}",
                "laid": None, "parent": None, "frozen": list(ink), "ink": list(ink),
                "size": [1000, 600]}  # fmt: skip

    def codes(*rows: Any) -> list[str]:
        return [f.code for f in layout_checks(list(rows))]

    assert codes(row(0, 400, 250, 100, 80), row(1, 520, 250, 60, 80)) == ["I-SMALL"]
    assert codes(row(0, 400, 250, 100, 80), row(1, 0, 500, 1000, 100)) == []
    assert codes(row(0, 100, 250, 700, 80), row(1, 100, 250, 60, 60)) == []
    assert codes(row(0, 400, 250, 100, 80)) == []  # one alone: meant


def test_the_guides_boards_check(tmp_path: Path) -> None:
    guide = (ROOT / "skills/reelspec/references/composition.md").read_text("utf-8")
    scene, blocks = (yaml.safe_load(b) for b in re.findall(r"```yaml\n(.*?)```", guide, re.S))
    canvas = {"size": [1920, 1080], "elements": scene}
    board = {"version": 1, "title": "t", **blocks, "scenes": [{"dur": 1, "canvas": canvas}]}
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(board), "utf-8")
    assert [f for f in render.check(path).findings if f.severity == "error"] == []


def _two(at: Any) -> list[dict[str, Any]]:
    return [
        {"id": "b", "type": "shape", "at": [0, 300, 500, 200]},
        {"id": "a", "type": "shape", "at": at},
    ]


def test_a_place_in_a_block_takes_its_params() -> None:
    block = {
        "size": [500, 500],
        "params": {"g": {"type": "number", "default": 5}},
        "elements": _two({"above": "b", "size": [10, 10], "gap": "{{g}}"}),
        "timeline": [
            {"at": 0, "target": "b", "action": "animate", "to": {"at": {"in": "frame"}}},
        ],
    }
    for more, y in (({}, 285), ({"g": 40}, 250)):
        use = {"id": "q", "type": "bb", "at": [0, 0, 500, 500], **more}
        out = resolve(_board(use, blocks={"bb": block}), Path("."))
        assert out.ok, out.findings
        els = {e["id"]: e for e in out.board["scenes"][0]["canvas"]["elements"]}
        assert els["q-a"]["at"] == [245, y, 10, 10]


ODD = [
    [{"id": "g", "type": "group", "items": ["g"]}, *_two({"above": "g", "size": [9, 9]})],
    [{"id": "k", "type": "card", "at": [1, 2], "size": [1, 2, 3]}, *_two({"above": "k"})],
    _two({"above": "b", "size": [10, 10], "gap": float("inf")}),
    _two({"above": "b", "size": [10, 10], "gap": float("nan")}),
    [
        {
            "id": "s",
            "type": "stack",
            "at": [0, 0, 400, 400],
            "items": [{"id": "c", "type": "shape", "at": {"above": "b", "size": [9, 9]}}],
        },
        *_two([0, 0, 9, 9]),
    ],
]


@pytest.mark.parametrize("els", ODD)
def test_an_odd_place_is_a_finding_and_no_crash(els: list[Any]) -> None:
    out = resolve(_board(*els), Path("."))
    assert [f for f in out.findings if f.severity == "error"]


def test_a_block_leaves_with_what_it_is_made_of() -> None:
    inner = {
        "size": [100, 100],
        "elements": [{"id": "x", "type": "shape", "at": [0, 0, 9, 9]}],
        "leave": [{"at": 0, "target": "x", "action": "fade-out", "dur": 0.3}],
    }
    outer = {
        "size": [500, 500],
        "elements": [{"id": "i", "type": "inner", "at": [0, 0, 100, 100]}, *_two([0, 0, 9, 9])],
        "leave": [
            {"at": 0, "target": "i", "action": "leave"},
            {"at": 0, "target": "a", "action": "animate", "to": {"at": {"above": "b"}}},
        ],
    }
    board = _board(
        {"id": "q", "type": "outer", "at": [0, 0, 500, 500]},
        blocks={"inner": inner, "outer": outer},
    )
    board["scenes"][0]["canvas"]["timeline"] = [{"at": 1, "target": "q", "action": "leave"}]
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    line = out.board["scenes"][0]["canvas"]["timeline"]
    assert [(e["target"], e["action"]) for e in line] == [("q-i-x", "fade-out"), ("q-a", "animate")]


def test_a_place_that_cannot_be_is_said_once() -> None:
    board = _board(*_two([0, 0, 9, 9]))
    go = {"at": 0, "target": "a", "action": "animate", "to": {"at": {"above": "zz"}}}
    board["scenes"][0]["canvas"]["timeline"] = [go]
    found = resolve(board, Path(".")).findings
    assert [f.pointer for f in found] == ["/scenes/0/canvas/timeline/0/to/at"]


BLOCKED = {"bb": {"size": [500, 500], "params": {"g": {"type": "number", "default": 5}}}}


@pytest.mark.parametrize(
    "els",
    [
        _two({"above": "nope", "size": [10, 10]}),
        _two({"above": "b", "below": "b", "size": [10, 10]}),
        _two({"held_by": "nope", "size": [10, 10]}),
        [*_two([0, 0, 9, 9]), {"id": "t", "type": "text", "text": "hey", "at": {"above": "b"}}],
        [{"id": "s", "items": [{"id": "c", "type": "shape", "at": {"above": "b"}}]}],
        *ODD,
    ],
)
def test_a_wrong_place_is_told_by_check(els: list[Any], tmp_path: Path) -> None:
    for board in (
        _board(*els),
        _board({"id": "q", "type": "bb"}, blocks={"bb": BLOCKED["bb"] | {"elements": els}}),
    ):
        path = tmp_path / "board.yaml"
        path.write_text(yaml.safe_dump(board), "utf-8")
        found = [f for f in render.check(path).findings if f.severity == "error"]
        assert found and all(f.code not in ("E-RUNTIME", "E-RENDER") for f in found), found


def test_what_goes_by_a_param_waits_for_it() -> None:
    low = {"id": "b", "type": "shape", "at": [0, "{{g}}", 500, 200]}
    gone = {"id": "t", "type": "text", "text": "{{t}}", "at": [0, 300, 100, 50]}
    size = {"size": [10, 10]}
    els = [
        low,
        gone,
        {"id": "a", "type": "shape", "at": {"below": "b", **size}},
        {"id": "c", "type": "shape", "at": {"above": "t", **size}},
        {"id": "d", "type": "shape", "at": {"below": "a", "gap": "{{g}}", **size}},
    ]
    params = BLOCKED["bb"]["params"] | {"t": {"type": "text", "default": ""}}  # type: ignore[operator]
    block = {"size": [500, 500], "params": params, "elements": els}
    out = resolve(_board({"id": "q", "type": "bb"}, blocks={"bb": block}), Path("."))
    assert out.ok, out.findings
    at = {e["id"]: e.get("at") for e in out.board["scenes"][0]["canvas"]["elements"]}
    assert at["q-a"] == [245, 205, 10, 10] and at["q-d"] == [245, 220, 10, 10]
    assert at["q-c"] == [45, 290, 10, 10]


def test_a_wrong_place_in_a_block_is_said_once() -> None:
    block = BLOCKED["bb"] | {"elements": _two({"above": "nope", "size": [10, 10]})}
    out = resolve(_board({"id": "q", "type": "bb"}, blocks={"bb": block}), Path("."))
    assert [f.pointer for f in out.findings] == ["/blocks/bb/elements/1/at"]

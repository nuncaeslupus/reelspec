"""Boxes read back (v0.7 T3, `checks/browser.py`, `render.py`, `cli.py`): `Session.measure()`
gives every element's frozen box; `check` reports `E-OVERFLOW` for a laid-out element past
the safe area, `W-OVERLAP` for laid-out siblings that overlap outside an `overlay`, and
`W-CROWDED` for a container whose content needs more than its box; `check --boxes` prints
where each element landed; camera, connectors and cursors take laid-out ids.

Gate: `layout_defect_recall >= 1.0` over the defect corpus in `tests/fixtures/layout_checks/`
(each fixture's findings in `expected.json`), with no layout finding on the clean boards
(`tests/fixtures/layout/`) and none beyond the expected ones on the corpus.
"""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import cli, render, timeline
from reelspec.checks.static import crowded
from reelspec.elements import ELEMENTS, Element
from reelspec.model import Finding
from reelspec.resolve import load_board, resolve
from reelspec.runtime import Session

HERE = Path(__file__).parent
CORPUS = HERE / "fixtures" / "layout_checks"
CLEAN = sorted((HERE / "fixtures" / "layout").glob("*.yaml"))
EXPECTED: dict[str, list[list[str]]] = json.loads((CORPUS / "expected.json").read_text())
CODES = ("E-OVERFLOW", "W-OVERLAP", "W-CROWDED")
Json = dict[str, Any]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _check(session: Session, path: Path) -> render.Outcome:
    resolved = load_board(path, font_mode="offline")
    assert [f for f in resolved.findings if f.severity == "error"] == [], resolved.findings
    preset = render.pick_preset(resolved.board, None, path.parent)
    session.reset(preset.size)
    tl = timeline.load(session, render.page_board(resolved.board, preset))
    out = render.Outcome()
    out.findings = render.run_checks(session, resolved, tl, preset, out)
    return out


def _layout(found: list[Finding]) -> set[tuple[str, str]]:
    return {(f.code, f.pointer) for f in found if f.code in CODES}


def test_layout_defect_corpus_every_defect_found(session: Session) -> None:
    want = {name: {(c, p) for c, p in rows} for name, rows in EXPECTED.items()}
    hits, extra = 0, {}
    for name, expected in want.items():
        got = _layout(_check(session, CORPUS / f"{name}.yaml").findings)
        hits += len(expected & got)
        if got - expected:
            extra[name] = got - expected
    for path in CLEAN:
        if got := _layout(_check(session, path).findings):
            extra[path.stem] = got
    total = sum(len(v) for v in want.values())
    print(
        f"layout_defect_recall == {hits / total:.2f} ({hits}/{total}), false_positives == {extra}"
    )
    assert len(want) == 3 and total == 4
    assert hits == total
    assert extra == {}


def test_check_boxes_prints_one_line_per_element(
    session: Session, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _check(
        session, CORPUS / "crowded.yaml"
    )  # the CLI's own browser cannot open beside this one
    monkeypatch.setattr(render, "check", lambda *a, **kw: out)
    assert cli.main(["check", str(CORPUS / "crowded.yaml"), "--boxes"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "0/strip 40 40 400 120",
        "0/s1 40 40 160 100",
        "0/s2 224 40 160 100",
        "0/s3 408 40 160 100",
        "0/s4 592 40 160 100",
    ]
    assert cli.main(["check", str(CORPUS / "crowded.yaml"), "--boxes", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["boxes"] == out.boxes


def _board(elements: list[Json], timeline_: list[Json]) -> Json:
    canvas = {"size": [800, 450], "layout": "stack", "elements": elements, "timeline": timeline_}
    resolved = resolve(
        {"version": 1, "title": "t3", "scenes": [{"dur": 2, "canvas": canvas}]}, HERE
    )
    assert resolved.ok, resolved.findings
    board: Json = resolved.board
    return board


def _centre(b: dict[str, float]) -> tuple[float, float]:
    return b["x"] + b["w"] / 2, b["y"] + b["h"] / 2


def test_camera_focus_on_laid_out_id_centres_box(session: Session) -> None:
    """A camera zoom-to, a connector and a cursor click on ids the layout placed: the camera
    centres the laid-out box, the connector ends on the boxes, the cursor tip lands inside."""
    els: list[Json] = [
        {"type": "row", "id": "r", "items": [
            {"type": "shape", "id": "a"}, {"type": "shape", "id": "b"},
        ]},
        {"type": "shape", "id": "c", "below": "b"},
        {"type": "connector", "id": "ln", "from": "a", "to": "c"},
        {"type": "cursor", "id": "ptr", "at": [700, 400]},
    ]  # fmt: skip
    tl = [
        {"at": 0.1, "target": "ptr", "action": "move", "to": "c", "dur": 0.6},
        {"at": 1.0, "target": "camera", "action": "zoom-to", "to": "c", "scale": 1.5, "dur": 0.4},
    ]
    session.reset((800, 450))
    session.load(_board(els, tl))
    rest = {r["target"]: r for r in session.boxes(0.0)}
    frozen = {m["element"]: m["frozen"] for m in session.measure() if "frozen" in m}
    assert frozen["c"] == [rest["c"]["box"][k] for k in ("x", "y", "w", "h")]
    assert frozen["c"][1] == pytest.approx(frozen["b"][1] + 100 + 24, abs=1)
    end = {r["target"]: r for r in session.boxes(1.9)}
    cx, cy = _centre(end["c"]["box"])
    assert abs(cx - 400) <= 2 and abs(cy - 225) <= 2, end["c"]["box"]
    tip = {r["target"]: r for r in session.boxes(0.9)}["ptr"]["tip"]
    c = rest["c"]["box"]
    assert c["x"] <= tip["x"] <= c["x"] + c["w"] and c["y"] <= tip["y"] <= c["y"] + c["h"]
    line = rest["ln"]["box"]
    assert line["x"] <= _centre(rest["a"]["box"])[0] + 1
    assert line["y"] + line["h"] >= c["y"] - 1


def test_relation_to_a_flow_node_is_no_layout_error(session: Session) -> None:
    """Relations are checked before flows expand: a node id a flow generates is a target."""
    flow = {
        "type": "flow", "id": "f", "at": [40, 40, 500, 200],
        "nodes": [{"id": "api", "text": "API"}, {"id": "db", "text": "DB"}],
        "edges": [["api", "db"]],
    }  # fmt: skip
    els = [flow, {"type": "icon", "id": "tag", "name": "star", "below": "api", "gap": 10}]
    canvas = {"size": [800, 450], "elements": els}
    resolved = resolve(
        {"version": 1, "title": "t3", "scenes": [{"dur": 2, "canvas": canvas}]}, HERE
    )
    assert [f for f in resolved.findings if f.code == "E-LAYOUT"] == []
    session.reset((800, 450))
    session.load(resolved.board)
    boxes = {r["target"]: r["box"] for r in session.boxes(1.9)}
    api, tag = boxes["f.api"], boxes["tag"]
    assert tag["y"] == pytest.approx(api["y"] + api["h"] + 10, abs=1)


def test_crowded_static_uses_plugin_measure(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no browser, a plugin's `measure` hook sizes its elements for W-CROWDED."""
    tile = Element("tile", "test", {"type": "object"}, (), None, measure=lambda el: (200, 120))
    monkeypatch.setitem(ELEMENTS, "tile", tile)
    els: list[Json] = [
        {"type": "stack", "id": "s", "at": [0, 0], "size": [240, 200], "gap": 24, "pad": 0},
        {"type": "tile", "id": "t1", "in": "s"},
        {"type": "tile", "id": "t2", "in": "s"},
    ]
    board = {"scenes": [{"canvas": {"elements": els}}]}
    assert [(f.code, f.pointer) for f in crowded(board)] == [
        ("W-CROWDED", "/scenes/0/canvas/elements/0")
    ]
    els[0]["size"] = [240, 300]
    assert crowded(board) == []


def test_overlap_only_between_siblings_of_one_scene() -> None:
    from reelspec.checks.browser import layout_checks

    def row(scene: int) -> Json:
        return {"pointer": f"/scenes/{scene}/canvas/elements/0", "parent": None, "type": "text",
                "element": None, "laid": "flow", "frozen": [0, 0, 400, 100],
                "safe": {"x": 0, "y": 0, "w": 800, "h": 450}, "inner": None}  # fmt: skip

    assert [f.code for f in layout_checks([row(0), row(1)])] == []
    assert [f.code for f in layout_checks([row(0), row(0) | {"element": "b"}])] == ["W-OVERLAP"]


def test_text_against_the_side_of_its_card_is_crowded(session: Session, tmp_path: Path) -> None:
    def found(height: int, timeline: str = "[]") -> set[tuple[str, str]]:
        path = tmp_path / f"{height}.yaml"
        path.write_text(f"""
version: 1
title: t
description: t
scenes:
  - dur: 3
    canvas:
      size: [800, 450]
      elements:
        - {{ id: a, type: card, at: [70, 90, 660, {height}] }}
        - {{ type: text, in: a, at: [28, 12, 610, 38], text: Backups, size: 28 }}
        - {{ type: text, in: a, at: [28, 56, 610, 32], text: only what changed, size: 22, id: b }}
      timeline: {timeline}
""")
        return _layout(_check(session, path).findings)

    assert found(94) == {("W-CROWDED", "/scenes/0/canvas/elements/2")}
    assert found(130) == set()
    # a text on its way to another place, or in a card that grows, is not judged where it began
    for target, to in (("b", "at: [28, 40]"), ("a", "size: [660, 200]")):
        move = f"[{{ at: 0.5, target: {target}, action: animate, to: {{ {to} }} }}]"
        assert ("W-CROWDED", "/scenes/0/canvas/elements/2") not in found(94, move)
        put = f"[{{ at: 0.5, target: {target}, action: set, props: {{ {to} }} }}]"
        assert ("W-CROWDED", "/scenes/0/canvas/elements/2") not in found(94, put)

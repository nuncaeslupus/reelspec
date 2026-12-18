"""The `flow` element (R27, `elements_flow.py`): expanded at resolve into a `group` of
`card` nodes and `connector` edges placed by `flow_layout`, node ids targetable as
`<flow>.<node>` (or the bare id when unique), `reveal: grow`, and `E-LAYOUT` for nodes that
overlap or an edge that crosses a node after layout and `at` overrides.

Gate: `e_layout_recall >= 1.0` over a seeded corpus of overlapping and crossing overrides,
with no `E-LAYOUT` on the 12 layout fixtures.
"""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.flow_layout import layout
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
WHITE = (255, 255, 255)
FIXTURES = sorted((Path(__file__).parent / "fixtures" / "flow").glob("*.yaml"))
RECT = "(id) => document.querySelector(`[data-el='${id}']`).getBoundingClientRect().toJSON()"


def _flow(**fields: Any) -> dict[str, Any]:
    nodes = [{"id": "in", "text": "Input"}, {"id": "clean", "text": "Clean"}, {"id": "score"}]
    return {"type": "flow", "id": "pipe", "nodes": nodes, "edges": "auto", **fields}


def _board(elements: list[Any], tl: list[Any] | None = None, dur: float = 6.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl or []}
    return {"version": 1, "title": "flow", "scenes": [{"canvas": canvas, "dur": dur}]}


def _resolved(board: dict[str, Any]) -> dict[str, Any]:
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    resolved: dict[str, Any] = out.board
    return resolved


def _codes(board: dict[str, Any]) -> list[tuple[str, str]]:
    return [(f.pointer, f.code) for f in static_checks(_resolved(board))]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _pixel(session: Session, t: float, xy: tuple[float, float]) -> tuple[int, ...]:
    session.seek(t)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    px = img.getpixel((round(xy[0]), round(xy[1])))
    assert isinstance(px, tuple)
    return px


def test_flow_node_ids_are_targetable(session: Session) -> None:
    tl = [
        {"at": 0.5, "target": "pipe.score", "action": "pulse"},
        {"at": 1.0, "target": "clean", "action": "fade-out", "dur": 0.3},  # bare: unique
        {"at": 1.0, "target": "dot", "action": "along", "path": "pipe.e1", "dur": 1},
    ]
    dot = {"id": "dot", "type": "shape", "kind": "ellipse", "at": [0, 0, 12, 12]}
    board = _board([_flow(), dot], tl)
    assert _codes(board) == []
    out = _resolved(board)
    els = {e["id"]: e for e in out["scenes"][0]["canvas"]["elements"]}
    assert els["pipe"]["type"] == "group"
    assert {"pipe.in", "pipe.clean", "pipe.score", "pipe.e1", "pipe.e2"} <= set(els)
    assert els["pipe.e1"]["type"] == "connector" and els["pipe.score"]["type"] == "card"
    assert out["scenes"][0]["canvas"]["timeline"][1]["target"] == "pipe.clean"
    assert board["scenes"][0]["canvas"]["timeline"][1]["target"] == "clean"  # input kept
    want = layout(_flow()["nodes"], "auto", "lr", None, (0, 0, *SIZE))
    timeline.load(session, out)
    session.seek(0.2)
    for nid, (x, y, w, h) in want.nodes.items():
        r = session.page.evaluate(RECT, f"pipe.{nid}")
        assert [r["x"], r["y"], r["width"], r["height"]] == pytest.approx([x, y, w, h], abs=1)


def test_flow_bare_id_shared_by_two_flows_names_nothing() -> None:
    other = {**_flow(), "id": "pipe2", "at": [0, 400, 1280, 300]}
    board = _board(
        [_flow(at=[0, 0, 1280, 300]), other], [{"at": 0, "target": "in", "action": "pulse"}]
    )
    assert _codes(board) == [("/scenes/0/canvas/timeline/0/target", "E-TARGET")]


def test_flow_reveal_grow_node_appears_when_edge_finishes(session: Session) -> None:
    nodes = [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}]
    flow = {"type": "flow", "id": "f", "nodes": nodes, "edges": [["a", "b"]], "reveal": "grow"}
    out = _resolved(_board([{**flow, "start": 0.5, "step": 1.0}]))
    entries = {(e["target"], e["action"]): e for e in out["scenes"][0]["canvas"]["timeline"]}
    draw, show_a, show_b = (
        entries["f.e1", "draw"],
        entries["f.a", "fade-in"],
        entries["f.b", "fade-in"],
    )
    assert show_a["at"] == 0.5 and draw["dur"] == 1.0
    assert draw["at"] == pytest.approx(show_a["at"] + show_a["dur"])
    assert show_b["at"] == pytest.approx(draw["at"] + draw["dur"])
    timeline.load(session, out)
    els = {e["id"]: e for e in out["scenes"][0]["canvas"]["elements"]}
    x, y, w, h = els["f.b"]["at"]
    inside = (x + w / 2, y + h - 6)  # below the title: the card's panel colour when shown
    shown = show_b["at"] + show_b["dur"]
    assert _pixel(session, show_b["at"] - 0.05, inside) == WHITE
    assert _pixel(session, shown + 0.05, inside) != WHITE
    ax, ay, aw, ah = els["f.a"]["at"]
    assert _pixel(session, 0.2, (ax + aw / 2, ay + ah - 6)) == WHITE  # before start
    assert _pixel(session, show_a["at"] + show_a["dur"], (ax + aw / 2, ay + ah - 6)) != WHITE


SEEDED: list[tuple[str, dict[str, Any], int]] = [
    # (case, flow fields, index of the node the finding points at)
    (
        "override onto a node",
        {"nodes": [{"id": "a"}, {"id": "b"}, {"id": "c", "at": [0, 0]}], "edges": "auto"},
        2,
    ),
    (
        "two overrides overlap",
        {
            "nodes": [{"id": "a", "at": [100, 100]}, {"id": "b", "at": [150, 120]}, {"id": "c"}],
            "edges": [["a", "c"]],
        },
        1,
    ),
    (
        "overridden node's route crosses a node",
        {
            "nodes": [{"id": "a"}, {"id": "b"}, {"id": "c", "at": [1000, 280]}],
            "edges": [["a", "b"], ["a", "c"]],
        },
        2,
    ),
    (
        "tb override covers a lane neighbour",
        {
            "dir": "tb",
            "lanes": ["L", "R"],
            "nodes": [{"id": "a", "lane": "L"}, {"id": "b", "lane": "R", "at": [0, 0, 1280, 720]}],
            "edges": [],
        },
        1,
    ),
]


def test_flow_overlapping_overrides_give_e_layout() -> None:
    found = 0
    for case, fields, k in SEEDED:
        board = _board([{"type": "flow", "id": "f", "at": [0, 0, *SIZE], **fields}])
        codes = _codes(board)
        hit = ("/scenes/0/canvas/elements/0/nodes/" + str(k), "E-LAYOUT") in codes
        assert {c for _, c in codes} == {"E-LAYOUT"}, (case, codes)
        found += hit
    false_positives = 0
    for path in FIXTURES:
        graph = yaml.safe_load(path.read_text(encoding="utf-8"))
        board = _board([{"type": "flow", "id": "f", **graph}])
        false_positives += sum(c == "E-LAYOUT" for _, c in _codes(board))
    recall = found / len(SEEDED)
    print(
        f"e_layout_recall = {recall} ({found}/{len(SEEDED)}), false_positives = {false_positives}"
    )
    assert recall >= 1.0
    assert false_positives == 0


def test_flow_malformed_graph_gives_e_schema() -> None:
    bad = _flow(edges=[["in", "nowhere"]])
    out = resolve(_board([bad]), Path("."))
    assert [(f.pointer, f.code) for f in out.findings] == [
        ("/scenes/0/canvas/elements/0", "E-SCHEMA")
    ]
    assert "nowhere" in out.findings[0].message


def test_flow_bad_edge_option_points_at_the_field() -> None:
    """v0.5 eval: `dash: true` on a labelled back-edge reported the whole `edges` list."""
    from reelspec.model import validate

    edges = [["in", "clean", {"label": "ok"}], ["clean", "in", {"label": "again", "dash": True}]]
    found = validate(_board([_flow(edges=edges)]))
    assert [(f.pointer, f.code) for f in found] == [
        ("/scenes/0/canvas/elements/0/edges/1/2/dash", "E-SCHEMA")
    ]
    assert "[6, 4]" in found[0].message
    good = [["in", "clean", {"label": "ok"}], ["clean", "in", {"label": "again", "dash": [6, 4]}]]
    assert validate(_board([_flow(edges=good)])) == []


def test_flow_node_id_like_an_edge_id_gives_e_schema() -> None:
    bad = _flow(nodes=[{"id": "e1"}, {"id": "out"}], edges=[["e1", "out"]])
    out = resolve(_board([bad]), Path("."))
    assert [f.code for f in out.findings] == ["E-SCHEMA"]
    assert "reserved for edges" in out.findings[0].message


def test_flow_node_size_and_gaps_come_from_the_theme() -> None:
    board = _board([_flow()])
    board["theme"] = {"flow": {"node": [120, 60], "gap": [30, 20]}}
    els = {e["id"]: e for e in _resolved(board)["scenes"][0]["canvas"]["elements"]}
    (x1, _, w, h), (x2, *_) = els["pipe.in"]["at"], els["pipe.clean"]["at"]
    assert (w, h, x2 - x1) == pytest.approx((120, 60, 150))


def test_flow_reverse_seek_identical_frames(session: Session) -> None:
    flow = {
        "type": "flow",
        "id": "pipe",
        "lanes": ["Ingest", "Score"],
        "nodes": [
            {"id": "in", "text": "Input", "lane": "Ingest"},
            {"id": "clean", "text": "Clean", "lane": "Ingest"},
            {"id": "score", "text": "Score", "lane": "Score"},
            {"id": "ship", "text": "Ship", "lane": "Score"},
        ],
        "edges": [
            ["in", "clean"],
            ["clean", "score", {"label": "ok", "dash": [4, 4]}],
            ["score", "ship"],
            ["in", "ship"],
        ],  # fmt: skip
        "reveal": "grow",
        "step": 0.4,
    }
    tl = [{"at": 2.2, "target": "pipe.score", "action": "pulse"}]
    timeline.load(session, _resolved(_board([flow], tl, dur=3.0)))
    times = [round(0.1 * i, 2) for i in range(30)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 15
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0

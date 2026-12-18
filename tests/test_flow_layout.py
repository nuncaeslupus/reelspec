"""Layered `flow` layout: no overlaps, no edge through a node, fast, deterministic (T9)."""

from __future__ import annotations

import time
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec.flow_layout import Layout, edges_through_nodes, layout, node_overlaps

FIXTURES = sorted((Path(__file__).parent / "fixtures" / "flow").glob("*.yaml"))
BOX = (0.0, 0.0, 1920.0, 1080.0)


def _run(graph: dict[str, Any]) -> Layout:
    return layout(graph["nodes"], graph["edges"], graph.get("dir", "lr"), graph.get("lanes"), BOX)


def _load(path: Path) -> dict[str, Any]:
    graph: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return graph


def test_fixture_set_has_twelve_graphs() -> None:
    assert len(FIXTURES) == 12


@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_layout_fixture_graphs_have_no_overlaps(path: Path) -> None:
    graph = _load(path)
    out = _run(graph)
    assert set(out.nodes) == {n["id"] for n in graph["nodes"]}
    assert node_overlaps(out) == 0
    assert edges_through_nodes(out) == 0
    x0, y0, bw, bh = BOX
    for x, y, w, h in out.nodes.values():
        assert x >= x0 and y >= y0 and x + w <= x0 + bw and y + h <= y0 + bh
    for route in out.edges:
        assert len(route) >= 2
        for (ax, ay), (bx, by) in pairwise(route):
            assert ax == bx or ay == by  # orthogonal


def test_layout_sixteen_nodes_under_200_ms() -> None:
    graph = _load(next(p for p in FIXTURES if "sixteen" in p.stem))
    assert len(graph["nodes"]) == 16
    start = time.perf_counter()
    _run(graph)
    assert time.perf_counter() - start < 0.2


def test_layout_same_input_gives_same_output() -> None:
    for path in FIXTURES:
        graph = _load(path)
        assert _run(graph) == _run(_load(path))


def test_layout_node_at_override_is_kept() -> None:
    nodes: list[dict[str, Any]] = [
        {"id": "a"},
        {"id": "b"},
        {"id": "c", "at": [1500, 900]},
        {"id": "d", "at": [40, 40, 120, 60]},
    ]
    out = layout(nodes, [["a", "b"], ["b", "c"], ["c", "d"]], "lr", None, BOX)
    assert out.nodes["c"][:2] == [1500, 900]
    assert out.nodes["c"][2:] == out.nodes["a"][2:]
    assert out.nodes["d"] == [40, 40, 120, 60]
    bx, by, bw, bh = out.nodes["b"]
    cx, cy, _, ch = out.nodes["c"]
    assert out.edges[1][0] == [bx + bw, by + bh / 2]
    assert out.edges[1][-1] == [cx, cy + ch / 2]


def test_layout_lr_and_tb_run_along_their_axis() -> None:
    nodes = [{"id": "a"}, {"id": "b"}]
    lr = layout(nodes, "auto", "lr", None, BOX)
    tb = layout(nodes, "auto", "tb", None, BOX)
    assert lr.nodes["b"][0] > lr.nodes["a"][0] and lr.nodes["b"][1] == lr.nodes["a"][1]
    assert tb.nodes["b"][1] > tb.nodes["a"][1] and tb.nodes["b"][0] == tb.nodes["a"][0]


def test_layout_lanes_are_disjoint_bands_holding_their_nodes() -> None:
    graph = _load(next(p for p in FIXTURES if "three-lanes" in p.stem))
    out = _run(graph)
    assert list(out.lanes) == graph["lanes"]
    bands = sorted(out.lanes.values(), key=lambda b: b[1])
    for upper, lower in pairwise(bands):
        assert upper[1] + upper[3] <= lower[1] + 1e-6
    for node in graph["nodes"]:
        x, y, w, h = out.nodes[node["id"]]
        lx, ly, lw, lh = out.lanes[node["lane"]]
        assert ly <= y and y + h <= ly + lh


def test_layout_barycentre_untangles_a_crossing() -> None:
    nodes = [{"id": "a"}, {"id": "b"}, {"id": "x"}, {"id": "y"}]
    out = layout(nodes, [["a", "y"], ["b", "x"]], "lr", None, BOX)
    assert (out.nodes["a"][1] < out.nodes["b"][1]) == (out.nodes["y"][1] < out.nodes["x"][1])


@pytest.mark.parametrize(
    ("nodes", "edges", "lanes"),
    [
        ([{"id": "a"}, {"id": "a"}], [], None),
        ([{"id": "a"}], [["a", "zz"]], None),
        ([{"id": "a"}], [["a", "a"]], None),
        ([{"id": "a", "lane": "Nope"}], [], ["Yes"]),
        ([], [], ["Yes"]),
        ([{"text": "no id"}], [], None),
        (["a"], [], None),
        ([{"id": "a"}, {"id": "b"}], [["a"]], None),
        ([{"id": "a"}, {"id": "b"}], ["ab"], None),
        ([{"id": "a"}, {"id": "b"}], 3, None),
        ([{"id": "a", "at": [True, 0]}], [], None),
        ([{"id": "a", "at": [float("nan"), 0]}], [], None),
        ([{"id": "a", "at": [0, float("inf")]}], [], None),
        ([{"id": "a", "at": [0, 0, 0, 10]}], [], None),
        ([{"id": "a", "at": "0 0"}], [], None),
    ],
    ids=[
        "duplicate-id",
        "unknown-id",
        "self-loop",
        "unknown-lane",
        "no-nodes",
        "node-no-id",
        "node-not-mapping",
        "short-edge",
        "edge-string",
        "edges-number",
        "at-bool",
        "at-nan",
        "at-inf",
        "at-zero-width",
        "at-string",
    ],  # fmt: skip
)
def test_layout_rejects_bad_graphs(nodes: Any, edges: Any, lanes: list[str] | None) -> None:
    with pytest.raises(ValueError):
        layout(nodes, edges, "lr", lanes, BOX)


def test_overlap_metrics_count_what_overrides_break() -> None:
    nodes: list[dict[str, Any]] = [
        {"id": "a"},
        {"id": "b"},
        {"id": "c"},
        {"id": "d", "at": [0, 0, 1920, 1080]},
    ]
    out = layout(nodes, [["a", "b"], ["b", "c"]], "lr", None, BOX)
    assert node_overlaps(out) == 3
    assert edges_through_nodes(out) == 2


def test_layout_node_size_and_gaps_are_parameters() -> None:
    nodes = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    out = layout(nodes, [["a", "b"], ["a", "c"]], "lr", None, BOX, (120, 60), (30, 20))
    a, b, c = out.nodes["a"], out.nodes["b"], out.nodes["c"]
    assert a[2:] == [120, 60]
    assert b[0] - a[0] == 150 and c[1] - b[1] == 80

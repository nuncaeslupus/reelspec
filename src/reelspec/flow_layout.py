"""Layered layout for the `flow` element (R27, X1-a): pure Python, same input gives same output.

Longest-path layers, barycentre ordering with a fixed number of sweeps (ties by declaration
order), lanes as bands across the layers, orthogonal edge routes, per-node `at` overrides.
Edges that span several layers get a reserved slot in each layer they cross, so routes run
through gaps and reserved slots, never through a node.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from math import isfinite
from typing import Any

# Defaults of the theme's `flow: {node: [w, h], gap: [main, cross]}`: node size before the
# layout is scaled to fit its box, and the gaps between layers and between nodes of a layer.
NODE = (200.0, 80.0)
GAP = (80.0, 40.0)
SWEEPS = 4
EPS = 1e-6

Box = list[float]
Point = list[float]


@dataclass
class Layout:
    """`nodes[id] = [x, y, w, h]`, `edges[i]` = route points in edge order, `lanes[name]` = band;
    `size` = [w, h] of the whole at its own scale, before it was fitted to the box."""

    nodes: dict[str, Box]
    edges: list[list[Point]]
    lanes: dict[str, Box] = field(default_factory=dict)
    size: Point = field(default_factory=list)


def layout(
    nodes: Sequence[Mapping[str, Any]],
    edges: Sequence[Sequence[Any]] | str,
    dir: str = "lr",
    lanes: Sequence[str] | None = None,
    box: Sequence[float] = (0.0, 0.0, 1920.0, 1080.0),
    node: Sequence[float] = NODE,
    gap: Sequence[float] = GAP,
) -> Layout:
    """Lay out a flow graph inside `box`; raises ValueError on a malformed graph."""
    if dir not in ("lr", "tb"):
        raise ValueError(f"dir {dir!r}: expected lr or tb")
    if not all(isinstance(n, Mapping) and "id" in n for n in nodes):
        raise ValueError("every node needs an id")
    ids = [str(n["id"]) for n in nodes]
    if not ids:
        raise ValueError("a flow needs at least one node")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate node id")
    lane_names = list(lanes or [])
    lane_of: dict[str, int] = {}
    for n, nid in zip(nodes, ids, strict=True):
        lane = n.get("lane")
        if lane is not None and lane not in lane_names:
            raise ValueError(f"node {nid}: unknown lane {lane!r}")
        lane_of[nid] = lane_names.index(lane) if lane is not None else 0
    ends = edge_ends(edges, ids)
    (node_w, node_h), (gap_main, gap_cross) = node, gap

    back = _back_edges(ids, ends)
    dag = [(v, u) if b else (u, v) for (u, v), b in zip(ends, back, strict=True)]
    layer = _longest_path(ids, dag)
    rank = {nid: i for i, nid in enumerate(ids)}

    # Chains: each edge as one node per layer it touches, with dummies in the layers between.
    chains: list[list[str]] = []
    for k, (a, b) in enumerate(dag):
        chain = [a]
        for li in range(layer[a] + 1, layer[b]):
            dummy = f"\0{k}.{li}"
            layer[dummy], lane_of[dummy], rank[dummy] = li, lane_of[a], len(rank)
            chain.append(dummy)
        chains.append([*chain, b])
    preds: dict[str, list[str]] = {v: [] for v in layer}
    succs: dict[str, list[str]] = {v: [] for v in layer}
    for chain in chains:
        for p, q in pairwise(chain):
            succs[p].append(q)
            preds[q].append(p)

    layers: list[list[str]] = [[] for _ in range(max(layer.values(), default=-1) + 1)]
    for v in sorted(layer, key=lambda v: (lane_of[v], rank[v])):
        layers[layer[v]].append(v)
    _order(layers, preds, succs, lane_of, rank)

    main_size, cross_size = (node_w, node_h) if dir == "lr" else (node_h, node_w)
    pitch = cross_size + gap_cross
    slots = [
        max([1, *(sum(lane_of[v] == i for v in lay) for lay in layers)])
        for i in range(max(1, len(lane_names)))
    ]
    band_start = [sum(slots[:i]) for i in range(len(slots))]
    main: dict[str, float] = {}
    cross: dict[str, float] = {}  # centre line of the node's slot
    for li, lay in enumerate(layers):
        for i in range(len(slots)):
            in_lane = [v for v in lay if lane_of[v] == i]
            first = band_start[i] + (slots[i] - len(in_lane)) / 2
            for k, v in enumerate(in_lane):
                main[v] = li * (main_size + gap_main)
                cross[v] = (first + k) * pitch + cross_size / 2

    # Routes in (main, cross) space; vertical runs are spread across each gap.
    in_gap: dict[int, int] = {}
    for chain in chains:
        for p in chain[:-1]:
            in_gap[layer[p]] = in_gap.get(layer[p], 0) + 1
    used: dict[int, int] = {}
    routes: list[list[tuple[float, float]]] = []
    for chain in chains:
        pts = [(main[chain[0]] + main_size, cross[chain[0]])]
        for p, q in pairwise(chain):
            g = layer[p]
            used[g] = used.get(g, 0) + 1
            mid = main[p] + main_size + gap_main * used[g] / (in_gap[g] + 1)
            pts += [(mid, cross[p]), (mid, cross[q])]
        routes.append([*pts, (main[chain[-1]], cross[chain[-1]])])

    # Fit to the box: scale down if needed, then centre.
    extent_main = len(layers) * (main_size + gap_main) - gap_main
    extent_cross = sum(slots) * pitch - gap_cross
    margin_main, margin_cross = (gap_main / 2, gap_cross / 2) if lane_names else (0.0, 0.0)
    lo = (-margin_main, -margin_cross)
    size = (extent_main + 2 * margin_main, extent_cross + 2 * margin_cross)
    if dir == "tb":
        lo, size = (lo[1], lo[0]), (size[1], size[0])
    bx, by, bw, bh = (float(v) for v in box)
    s = min(1.0, bw / size[0], bh / size[1])
    ox, oy = bx + (bw - size[0] * s) / 2 - lo[0] * s, by + (bh - size[1] * s) / 2 - lo[1] * s

    def place(m: float, c: float) -> Point:
        x, y = (m, c) if dir == "lr" else (c, m)
        return [ox + x * s, oy + y * s]

    def rect(m: float, c: float, dm: float, dc: float) -> Box:
        x, y = place(m, c)
        w, h = (dm, dc) if dir == "lr" else (dc, dm)
        return [x, y, w * s, h * s]

    out_nodes = {v: rect(main[v], cross[v] - cross_size / 2, main_size, cross_size) for v in ids}
    out_edges: list[list[Point]] = []
    for raw, rev in zip(routes, back, strict=True):
        path = _simplify([place(m, c) for m, c in raw])
        out_edges.append(path[::-1] if rev else path)
    out_lanes = {
        name: rect(
            -gap_main / 2,
            band_start[i] * pitch - gap_cross / 2,
            extent_main + gap_main,
            slots[i] * pitch,
        )
        for i, name in enumerate(lane_names)
    }

    moved = set()
    for n, nid in zip(nodes, ids, strict=True):
        if "at" in n:
            out_nodes[nid] = _override(nid, n["at"], out_nodes[nid])
            moved.add(nid)
    for k, (u, v) in enumerate(ends):
        if u in moved or v in moved:
            out_edges[k] = _elbow(out_nodes[u], out_nodes[v], dir)
    return Layout(out_nodes, out_edges, out_lanes, list(size))


def overlapping_nodes(out: Layout) -> list[tuple[str, str]]:
    """(earlier, later) node id pairs whose boxes overlap (touching edges do not count)."""
    items = list(out.nodes.items())
    return [
        (a, b) for i, (a, ba) in enumerate(items) for b, bb in items[i + 1 :] if _inside(ba, bb)
    ]


def edges_crossing_nodes(out: Layout) -> list[tuple[int, str]]:
    """(edge index, node id) pairs where an orthogonal route passes through a node's interior."""
    return [
        (k, nid)
        for k, r in enumerate(out.edges)
        for nid, n in out.nodes.items()
        if any(
            _inside([min(p[0], q[0]), min(p[1], q[1]), abs(p[0] - q[0]), abs(p[1] - q[1])], n)
            for p, q in pairwise(r)
        )
    ]


def node_overlaps(out: Layout) -> int:
    return len(overlapping_nodes(out))


def edges_through_nodes(out: Layout) -> int:
    return len(edges_crossing_nodes(out))


def _inside(a: Box, b: Box) -> bool:
    """Interiors meet by more than rounding error (EPS px)."""
    return (
        a[0] < b[0] + b[2] - EPS
        and b[0] < a[0] + a[2] - EPS
        and a[1] < b[1] + b[3] - EPS
        and b[1] < a[1] + a[3] - EPS
    )


def edge_ends(edges: Sequence[Sequence[Any]] | str, ids: list[str]) -> list[tuple[str, str]]:
    """(from, to) node ids of each edge; `auto` joins the nodes in list order."""
    if edges == "auto":
        return list(pairwise(ids))
    if isinstance(edges, str) or not isinstance(edges, Sequence):
        raise ValueError(f"edges {edges!r}: expected a list or auto")
    known = set(ids)
    ends = []
    for edge in edges:
        if isinstance(edge, str) or not isinstance(edge, Sequence) or len(edge) not in (2, 3):
            raise ValueError(f"edge {edge!r}: expected [from, to] or [from, to, options]")
        u, v = str(edge[0]), str(edge[1])
        if u not in known or v not in known:
            raise ValueError(f"edge {u} -> {v}: unknown node id")
        if u == v:
            raise ValueError(f"edge {u} -> {v}: an edge needs two different nodes")
        ends.append((u, v))
    return ends


def _back_edges(ids: list[str], ends: list[tuple[str, str]]) -> list[bool]:
    """Edges that close a cycle, found by depth-first search in declaration order."""
    out: dict[str, list[int]] = {v: [] for v in ids}
    for k, (u, _) in enumerate(ends):
        out[u].append(k)
    state: dict[str, int] = {}  # 1 on the stack, 2 finished
    back = [False] * len(ends)
    for root in ids:
        if root in state:
            continue
        state[root] = 1
        stack = [(root, iter(out[root]))]
        while stack:
            u, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[u] = 2
                stack.pop()
                continue
            v = ends[nxt][1]
            if state.get(v) == 1:
                back[nxt] = True
            elif v not in state:
                state[v] = 1
                stack.append((v, iter(out[v])))
    return back


def _longest_path(ids: list[str], dag: list[tuple[str, str]]) -> dict[str, int]:
    """Each node one layer after its deepest predecessor (Kahn order over an acyclic graph)."""
    indeg = {v: 0 for v in ids}
    out: dict[str, list[str]] = {v: [] for v in ids}
    for u, v in dag:
        out[u].append(v)
        indeg[v] += 1
    layer = dict.fromkeys(ids, 0)
    ready = [v for v in ids if indeg[v] == 0]
    for u in ready:  # grows while iterating
        for v in out[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    return layer


def _order(
    layers: list[list[str]],
    preds: dict[str, list[str]],
    succs: dict[str, list[str]],
    lane_of: dict[str, int],
    rank: dict[str, int],
) -> None:
    """Barycentre sweeps, down then up; lanes stay grouped, ties keep declaration order."""
    for sweep in range(SWEEPS):
        down = sweep % 2 == 0
        for li in range(1, len(layers)) if down else range(len(layers) - 2, -1, -1):
            ref = {v: i for i, v in enumerate(layers[li - 1 if down else li + 1])}
            keys: dict[str, tuple[int, float, int]] = {}
            for i, v in enumerate(layers[li]):
                near = preds[v] if down else succs[v]
                bary = sum(ref[u] for u in near) / len(near) if near else float(i)
                keys[v] = (lane_of[v], bary, rank[v])
            layers[li].sort(key=keys.__getitem__)


def _simplify(pts: list[Point]) -> list[Point]:
    """Drop repeated points and points in the middle of a straight run."""
    out: list[Point] = []
    for p in pts:
        if out and p == out[-1]:
            continue
        if len(out) >= 2 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out[-1] = p
        else:
            out.append(p)
    return out


def _override(nid: str, at: Any, computed: Box) -> Box:
    if (
        not isinstance(at, (list, tuple))
        or len(at) not in (2, 4)
        or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in at)
        or not all(isfinite(v) for v in at)
        or (len(at) == 4 and min(at[2:]) <= 0)
    ):
        raise ValueError(f"node {nid}: at must be [x, y] or [x, y, w, h] (finite px, w, h > 0)")
    return [float(v) for v in at] + computed[2:] if len(at) == 2 else [float(v) for v in at]


def _elbow(src: Box, dst: Box, dir: str) -> list[Point]:
    """Route between an overridden node and its neighbour: out of the far side, one elbow, in."""
    if dir == "lr":
        start, end = [src[0] + src[2], src[1] + src[3] / 2], [dst[0], dst[1] + dst[3] / 2]
        mid = (start[0] + end[0]) / 2
        return _simplify([start, [mid, start[1]], [mid, end[1]], end])
    start, end = [src[0] + src[2] / 2, src[1] + src[3]], [dst[0] + dst[2] / 2, dst[1]]
    mid = (start[1] + end[1]) / 2
    return _simplify([start, [start[0], mid], [end[0], mid], end])

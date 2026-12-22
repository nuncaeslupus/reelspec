"""The `flow` element (R27, X1-a): a flowchart laid out by `flow_layout` at resolve.

`expand_flows` replaces each `flow` with a `group` of the same id holding one `connector`
per edge (`<flow>.e1`, ... in edge order, routed through the layout's points) and one
`card` per node (`<flow>.<node id>`); the generated elements go after the list's own, so
pointers to the others are unchanged. A timeline target, or a user connector end, naming a
bare node id that is unique in the scene (and no element's id) is renamed to the node's.
`reveal: grow` adds timeline entries: the nodes no edge reaches fade in at `start`, each
edge draws in `step` s once its source has appeared, and a node fades in when the first edge
reaching it finishes. Node size and gaps come from the theme's `flow` (see `flow_layout`).
The group keeps the layout as `_flow`, for `E-LAYOUT` (see `checks.static`).
"""

import re
from typing import Any

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.elements_connect import DASH, PORTS
from reelspec.flow_layout import GAP, NODE, Layout, edge_ends, layout
from reelspec.model import Finding, _pointer
from reelspec.presets import design_size, of_board
from reelspec.templates import ID_PATTERN, NUM, POS, STR, Json, obj

ENTER = 0.3  # s a node takes to fade in
STEP = 0.6  # s an edge takes to draw, by default
EDGE_OPTIONS = ("label", "dash")

NODE_SCHEMA = obj(
    ["id"],
    id={**STR, "pattern": ID_PATTERN},
    text=STR,
    lane=STR,
    at={"type": "array", "items": NUM, "minItems": 2, "maxItems": 4},
)
EDGE_SCHEMA: Json = {
    "type": "array",
    "prefixItems": [STR, STR, obj([], label=STR, dash=DASH)],
    "items": False,
    "minItems": 2,
}

FLOW_ELEMENTS: list[Element] = [
    Element(
        "flow",
        "A flowchart laid out automatically: `nodes` ({id, text, lane, at}), `edges` ([from, to,"
        " {label, dash}] or auto: list order), `dir` lr or tb, `lanes` as bands; nodes are"
        " targetable as `<id>.<node>` (or the bare node id when unique), edges as `<id>.e1`...;"
        " `reveal: grow` shows each node as the edge reaching it finishes (from `start` s,"
        " `step` s per edge). `E-LAYOUT` when nodes overlap or an edge crosses a node.",
        obj(
            ["nodes"],
            nodes={"type": "array", "items": NODE_SCHEMA, "minItems": 1},
            edges={"anyOf": [{"const": "auto"}, {"type": "array", "items": EDGE_SCHEMA}]},
            dir={"enum": ["lr", "tb"]},
            layout={"enum": ["layered"]},
            lanes={"type": "array", "items": STR, "uniqueItems": True},
            reveal={"enum": ["grow"]},
            start={"type": "number", "minimum": 0},
            step=POS,
        ),
        (*COMMON, "marquee"),
        example={"type": "flow", "id": "pipe", "nodes": [{"id": "in"}, {"id": "out"}]},
    ),
]


# How much of the design space's height a flow without `at` may take in a container: the rest
# is for its heading.
FLOW_SHARE = 0.65


def _room(el: Json, canvas: Json, size: tuple[float, ...]) -> tuple[float, float]:
    """The most a flow in a container may take: the design space less the `pad` of every
    container around it and its share of a `split`, `row` or `grid`."""
    w, h = float(size[0]), float(size[1])
    chain: list[tuple[Json, str]] = []
    kids: dict[str, list[str]] = {}
    byid = {e["id"]: e for e in canvas["elements"] if "id" in e}
    for e in canvas["elements"]:
        if "in" in e and "at" not in e:
            kids.setdefault(e["in"], []).append(e.get("id", ""))
    while "in" in el and len(chain) < len(byid):
        parent = byid[el["in"]]
        chain.append((parent, el.get("id", "")))
        el = parent
    for box, child in reversed(chain):
        pad, gap, n = box.get("pad", 0), box.get("gap", 0), len(kids[box["id"]])
        w, h = w - 2 * pad, h - 2 * pad
        if box["type"] == "split":
            ratio = box.get("ratio", 0.5)
            w = (w - gap) * (ratio if kids[box["id"]][0] == child else 1 - ratio)
        elif box["type"] in ("row", "grid"):
            cols = min(n, box.get("cols", n))
            w = (w - gap * (cols - 1)) / cols
    return max(w, 1.0), max(min(h, size[1] * FLOW_SHARE), 1.0)


def _natural(el: Json, room: tuple[float, float], theme: Json) -> tuple[float, float]:
    """The size a flow takes where a container places it: its nodes and gaps at their own
    size, scaled down to `room`."""
    far = (0.0, 0.0, 1e6, 1e6)
    out = layout(el["nodes"], el.get("edges", "auto"), el.get("dir", "lr"), el.get("lanes"),
                 far, theme.get("node", NODE), theme.get("gap", GAP))  # fmt: skip
    xs = [x for b in out.nodes.values() for x in (b[0], b[0] + b[2])]
    ys = [y for b in out.nodes.values() for y in (b[1], b[1] + b[3])]
    points = [p for route in out.edges for p in route]
    xs += [p[0] for p in points]
    ys += [p[1] for p in points]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    k = min(1.0, room[0] / w, room[1] / h)
    return w * k, h * k


def _side(box: list[float], p: list[float]) -> str:
    """The side of `box` a route end lies on."""
    x, y, w, h = box
    gaps = {"left": abs(p[0] - x), "right": abs(p[0] - x - w), "top": abs(p[1] - y)}
    gaps["bottom"] = abs(p[1] - y - h)
    return min(gaps, key=gaps.__getitem__)


def _reveal(fid: str, el: Json, ends: list[tuple[str, str]]) -> list[Json]:
    """`reveal: grow` timeline entries: node fade-ins and edge draws, all at fixed times."""
    start, step = float(el.get("start", 0)), float(el.get("step", STEP))
    ids = [str(n["id"]) for n in el["nodes"]]
    shown: dict[str, float] = {v: start for v in ids if all(b != v for _, b in ends)}
    while len(shown) < len(ids):  # first edges reaching each node; seed a cycle with no entry
        reach = {b: shown[a] + ENTER + step for a, b in ends if a in shown and b not in shown}
        if reach:
            first = min(reach.values())
            shown |= {b: t for b, t in reach.items() if t == first}
        else:
            shown[next(v for v in ids if v not in shown)] = start
    nodes = [
        {"at": shown[v], "target": f"{fid}.{v}", "action": "fade-in", "dur": ENTER} for v in ids
    ]
    edges = [
        {"at": shown[a] + ENTER, "target": f"{fid}.e{k + 1}", "action": "draw", "dur": step}
        for k, (a, _) in enumerate(ends)
    ]
    return nodes + edges


def _expand(fid: str, el: Json, box: tuple[float, ...], theme: Json) -> tuple[list[Json], Json]:
    """The generated elements and timeline entries of one flow, and its group."""
    clash = [str(n["id"]) for n in el["nodes"] if re.fullmatch(r"e\d+", str(n["id"]))]
    if clash:
        raise ValueError(f"node id {clash[0]!r} is reserved for edges ({fid}.e1, ...)")
    edges = el.get("edges", "auto")
    out: Layout = layout(
        el["nodes"],
        edges,
        el.get("dir", "lr"),
        el.get("lanes"),
        box,
        theme.get("node", NODE),
        theme.get("gap", GAP),
    )
    ends = edge_ends(edges, list(out.nodes))
    wires = []
    for k, ((u, v), route) in enumerate(zip(ends, out.edges, strict=True)):
        opts = edges[k][2] if edges != "auto" and len(edges[k]) > 2 else {}
        wires.append(
            {
                "id": f"{fid}.e{k + 1}",
                "type": "connector",
                "from": f"{fid}.{u}.{_side(out.nodes[u], route[0])}",
                "to": f"{fid}.{v}.{_side(out.nodes[v], route[-1])}",
                "route": "elbow",
                "via": route[1:-1],
                "corner": 8,
                **{key: opts[key] for key in EDGE_OPTIONS if key in opts},
            }
        )
    cards = [
        {"id": f"{fid}.{n['id']}", "type": "card", "title": n.get("text", n["id"]),
         "at": out.nodes[str(n["id"])], "_node": True}
        for n in el["nodes"]
    ]  # fmt: skip
    group: Json = {k: el[k] for k in ("in", "skin") if k in el}
    group |= {
        "id": fid,
        "type": "group",
        "items": [w["id"] for w in wires] + [c["id"] for c in cards],
        "_flow": {
            "nodes": out.nodes,
            "edges": out.edges,
            "ends": ends,
            "moved": [n["id"] for n in el["nodes"] if "at" in n],
        },
    }
    tl = _reveal(fid, el, ends) if el.get("reveal") == "grow" else []
    return [*wires, *cards], {"group": group, "timeline": tl}


def _renamed(scene: Json, alias: dict[str, str], spots: dict[str, str]) -> None:
    """Timeline targets and user connector ends naming a bare node id, renamed in the scene's
    own copies (see `expand_flows`)."""

    def name(ref: Any) -> Any:
        if not isinstance(ref, str):
            return [name(r) for r in ref] if isinstance(ref, list) else ref
        eid, dot, port = ref.rpartition(".")
        return alias.get(ref) or (
            alias[eid] + dot + port if eid in alias and port in PORTS else ref
        )

    for part in (scene.get("canvas"), scene.get("overlays")):
        if not isinstance(part, dict):
            continue
        for entry in part["timeline"]:
            entry["target"] = name(entry["target"])
        part["elements"] = [
            {**el, "from": name(el["from"]), "to": name(el["to"])}
            if el["type"] == "connector"
            else _rel_renamed(el, alias | spots)
            for el in part["elements"]
        ]


def _rel_renamed(el: Json, alias: dict[str, str]) -> Json:
    """A relation's (`_rel`, see `layout.relations`) targets renamed to the generated ids."""
    rel = el.get("_rel")
    if not rel:
        return el
    rel = {**rel, **({"to": alias.get(rel["to"], rel["to"])} if "to" in rel else {})}
    if "align" in rel:
        rel["align"] = {**rel["align"], "to": alias.get(rel["align"]["to"], rel["align"]["to"])}
    return {**el, "_rel": rel}


def _placed(el: Json, canvas: Json) -> bool:
    """Whether a container, a canvas `layout:` or a relation places this flow."""
    if "kind" in el.get("_rel", {}):
        return True
    if "in" not in el:
        return "layout" in canvas
    from reelspec.layout import CONTAINERS  # layout.py imports this module

    return any(e.get("id") == el["in"] and e["type"] in CONTAINERS for e in canvas["elements"])


def flow_id(parts: list[Any], el: Json) -> str:
    return str(el.get("id") or "flow" + str(parts[-1]))


def node_ids(scene: Json) -> dict[str, str]:
    """The ids a scene's flows will generate, each to itself (`<flow>.<node>`), and each bare
    node id that one flow alone has and no element takes, to its generated id."""
    counts: dict[str, int] = {}
    alias: dict[str, str] = {}
    out: dict[str, str] = {}
    for parts, el in elements_of(scene):
        if el.get("type") != "flow":
            continue
        for n in el.get("nodes", []):
            full = f"{flow_id(parts, el)}.{n['id']}"
            out[full] = full
            counts[n["id"]] = counts.get(n["id"], 0) + 1
            alias[n["id"]] = full
    taken = {e.get("id") for _, e in elements_of(scene)}
    return out | {k: v for k, v in alias.items() if counts[k] == 1 and k not in taken}


def expand_flows(board: Json) -> tuple[Json, list[Finding]]:
    """The board with every `flow` expanded (see the module doc); a flow whose graph does not
    lay out stays as it is, with an `E-SCHEMA` finding."""
    preset = of_board(board)
    theme = board.get("theme", {}).get("flow", {})
    found: list[Finding] = []
    scenes = []
    for i, scene in enumerate(board["scenes"]):
        flows = [(p, el) for p, el in elements_of(scene) if el["type"] == "flow"]
        if not flows:
            scenes.append(scene)
            continue
        scene = {**scene}
        for key in ("canvas", "overlays"):
            if isinstance(scene.get(key), dict):
                scene[key] = {**scene[key], "elements": list(scene[key]["elements"])}
                scene[key].setdefault("timeline", [])
                scene[key]["timeline"] = [dict(e) for e in scene[key]["timeline"]]
            elif isinstance(scene.get(key), list):
                scene[key] = list(scene[key])
        size = (scene.get("canvas") or {}).get("size") or (
            design_size(preset) if preset else (0, 0)
        )
        alias = node_ids(scene)
        spots: dict[str, str] = {}  # flow id -> the box a container places for it
        for parts, el in flows:
            fid = flow_id(parts, el)
            at = el.get("at")
            numeric = at and len(at) == 4 and all(isinstance(v, int | float) for v in at)
            box = tuple(at) if numeric else (0.0, 0.0, *size)
            canvas = scene["canvas"] if parts[0] == "canvas" else {}
            placed = not at and _placed(el, canvas)
            try:
                if placed:
                    box = (0.0, 0.0, *_natural(el, _room(el, canvas, size), theme))
                made, gen = _expand(fid, el, box, theme)
            except ValueError as exc:
                found.append(Finding(_pointer(["scenes", i, *parts]), "E-SCHEMA", "error",
                                     f"flow {fid!r}: {exc}", scene=i))  # fmt: skip
                continue
            holder = scene[parts[0]] if isinstance(scene[parts[0]], dict) else None
            elements = holder["elements"] if holder else scene["overlays"]
            if placed:
                # an empty box takes the flow's place in the container; the page moves the
                # nodes and bend points, laid out from (0, 0), onto it (`_on`, layout.js)
                spot = f"{fid}._box"
                keep = {k: el[k] for k in ("in", "slot", "_rel") if k in el}
                elements[parts[-1]] = {
                    **keep,
                    "id": spot,
                    "type": "overlay",
                    "size": list(box[2:]),
                    "gap": 0,
                    "pad": 0,
                }
                gen["group"].pop("in", None)
                made = [{**m, "_on": spot} for m in made]
                elements.append(gen["group"])
                spots[fid] = spot
            else:
                elements[parts[-1]] = gen["group"]
            elements += made
            if holder:
                holder["timeline"] += gen["timeline"]
        _renamed(scene, alias, spots)
        scenes.append(scene)
    return {**board, "scenes": scenes}, found

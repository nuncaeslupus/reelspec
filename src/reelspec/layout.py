"""Layout without coordinates (v0.7, R47): container elements, `items:` -> `in:`, page slots.

Containers are elements (`stack`, `row`, `grid`, `split`, `overlay`, `center`), drawn and
laid out by `runtime/layout.js` with CSS flex and grid, then frozen. Python only:

- registers the containers and their knobs (every knob is a closed enum or a bounded
  number in the schema, so no raw value reaches CSS; the page checks them again);
- `flatten`: a container's inline `items:` become elements right after it with `in:
  <container id>` in list order (a container without an id gets `_<type><n>`, which no
  board id can take), so there is one internal form; the scene's `_flat` maps each moved
  element's pointer back to where the board wrote it (`source`);
- `resolve_gaps`: `gap` and `pad` steps (`tight | normal | loose`) become px from the
  `density` part (`gap`, `padding`; 24 px each when unset), and a canvas `layout:` gets its
  root gap in `_gap`;
- `checks`: `E-LAYOUT` for a `slot` outside a `layout: page` canvas and a `split` without
  exactly two children;
- `relations`: relations (`below`, `above`, `beside` with `side`, `near`, `align: {to,
  edge}`, optional `gap`) checked (`E-LAYOUT`: an unknown id, a cycle named edge by edge,
  `at` beside a relation, two placing relations, an element placed on targets at either
  end, a child under `items:` with its own `in:`) and handed to the page as `_rel` with
  the gap in px; a relation `align` object leaves `align` (text keeps its own `align`).
  Relations run before flows expand, so a node id a `flow` generates (`<flow>.<node>`, or
  the bare node id when unique) is a target; `expand_flows` renames it in `_rel`.

A related element leaves the flow and is placed from its target's box (the page places
relations in dependency order after the flow froze); `align` alone keeps the element where
the flow put it and moves it on one axis. On a container or `sessions`, `gap` stays the
space between its children and the relation takes the default gap.

A canvas `layout:` (`stack | row | grid | page`) makes the canvas itself the root
container: its elements without `at` flow in the safe area. `page` is a grid with the
slots `top`, `main`, `aside` and `bottom` (`slot:`, default `main`); an empty slot takes
no space. Boards with no `layout`, container or `slot` are untouched.
"""

import copy
from typing import TYPE_CHECKING, Any

from reelspec.elements import ELEMENTS, Element, Parts, elements_of
from reelspec.elements_basic import COMMON
from reelspec.elements_flow import node_ids
from reelspec.templates import BOOL, ID_PATTERN, obj

if TYPE_CHECKING:
    from reelspec.model import Finding

Json = dict[str, Any]

CONTAINERS = ("stack", "row", "grid", "split", "overlay", "center")
ROOTS = ("stack", "row", "grid", "page")
SLOTS = ("top", "main", "aside", "bottom")
STEPS = {"tight": 0.5, "normal": 1.0, "loose": 2.0}
BASE_PX = 24.0  # the `normal` step when the density part sets no gap or padding
MAX_PX = 4000

PX: Json = {
    "anyOf": [{"enum": list(STEPS)}, {"type": "number", "minimum": 0, "maximum": MAX_PX}],
}
GAP: Json = {**PX, "description": "Space between children: a density step or px."}
PAD: Json = {**PX, "description": "Space inside the box: a density step or px (default 0)."}
ALIGN: Json = {
    "enum": ["start", "center", "end", "stretch"],
    "description": "Children across the flow.",
}
JUSTIFY: Json = {
    "enum": ["start", "center", "end", "between", "around", "evenly"],
    "description": "Children along the flow.",
}
SIZE: Json = {
    "anyOf": [
        {"enum": ["fill", "fit"]},
        {
            "type": "array",
            "items": {"type": "number", "exclusiveMinimum": 0, "maximum": MAX_PX},
            "minItems": 2,
            "maxItems": 2,
        },
    ],
    "description": "[w, h] px, fill (the room left in its parent) or fit (its content).",
}
COUNT: Json = {"type": "integer", "minimum": 1, "maximum": 24}
RELATIONS = ("below", "above", "beside", "near")
EDGES = ("left", "center", "right", "top", "middle", "bottom")
ALIGN_TO: Json = {
    "type": "object",
    "properties": {"to": {"type": "string", "pattern": ID_PATTERN}, "edge": {"enum": list(EDGES)}},
    "required": ["to", "edge"],
    "additionalProperties": False,
    "description": "Line its `edge` up with the same edge of element `to`.",
}
ITEMS: Json = {
    "type": "array",
    "items": {"$ref": "#/$defs/element"},
    "description": "Children inline; the same as elements with `in: <this id>`.",
}


def _knobs(**extra: Json) -> Json:
    return obj(
        [], items=ITEMS, gap=GAP, pad=PAD, align=ALIGN, justify=JUSTIFY, wrap=BOOL, size=SIZE,
        **extra,
    )  # fmt: skip


def _container(name: str, doc: str, example: Json, **extra: Json) -> Element:
    return Element(name, doc, _knobs(**extra), COMMON, None, {"type": name, **example})


_TWO = [{"type": "shape"}, {"type": "shape", "kind": "ellipse"}]
LAYOUT_ELEMENTS: list[Element] = [
    _container("stack", "Container: children in a column.", {"gap": "normal", "items": _TWO}),
    _container("row", "Container: children side by side.", {"align": "center", "items": _TWO}),
    _container(
        "grid",
        "Container: children in a grid by `cols`, `rows` or `min` (px per cell, default 240).",
        {"cols": 2, "items": _TWO},
        cols=COUNT,
        rows=COUNT,
        min={"type": "number", "exclusiveMinimum": 0, "maximum": MAX_PX},
    ),
    _container(
        "split",
        "Container: two children side by side, the first `ratio` of the width (default 0.5).",
        {"ratio": 0.6, "items": _TWO},
        ratio={"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1},
    ),
    _container("overlay", "Container: children on top of each other.", {"items": _TWO}),
    _container(
        "center", "Container: children centred in its box (default size fill).", {"items": _TWO}
    ),
]


def _ids(els: Any, out: set[str]) -> set[str]:
    for el in els if isinstance(els, list) else []:
        if isinstance(el, dict):
            if isinstance(el.get("id"), str):
                out.add(el["id"])
            _ids(el.get("items") if el.get("type") in CONTAINERS else None, out)
    return out


def _nested(els: list[Any]) -> bool:
    return any(isinstance(e, dict) and e.get("type") in CONTAINERS and "items" in e for e in els)


def _flat_list(
    els: list[Json], base: str, taken: set[str], moved: dict[str, str], clash: list[str]
) -> list[Json]:
    """The elements with every container's items after it, `in` its id, in list order (a
    child that names its own `in` goes in `clash`, as its flattened pointer to `in`)."""
    out: list[Json] = []
    counts: dict[str, int] = {}

    def walk(items: list[Json], src: str, parent: str | None) -> None:
        for j, raw in enumerate(items):
            el, here = dict(raw), f"{src}/{j}"
            kids = el.pop("items", None) if el["type"] in CONTAINERS else None
            if parent is not None:
                if "in" in el:
                    clash.append(f"{base}/{len(out)}/in")
                el["in"] = parent
            if kids and "id" not in el:
                n = counts.get(el["type"], 0)
                while f"_{el['type']}{n + 1}" in taken:
                    n += 1
                counts[el["type"]] = n + 1
                el["id"] = f"_{el['type']}{n + 1}"
                taken.add(el["id"])
            if f"{base}/{len(out)}" != here:
                moved[f"{base}/{len(out)}"] = here
            out.append(el)
            if kids:
                walk(kids, f"{here}/items", el["id"])

    walk(els, base, None)
    return out


def flatten(board: Json) -> Json:
    """A copy of a schema-valid board with containers' `items:` turned into `in:` (see the
    module doc); scenes without inline items are returned as they are."""
    scenes: list[Json] = []
    for scene in board["scenes"]:
        canvas, overlays = scene.get("canvas"), scene.get("overlays")
        lists: list[tuple[str, list[Json]]] = []
        if isinstance(canvas, dict):
            lists.append(("/canvas/elements", canvas["elements"]))
        if isinstance(overlays, list):
            lists.append(("/overlays", overlays))
        elif isinstance(overlays, dict):
            lists.append(("/overlays/elements", overlays["elements"]))
        if not any(_nested(els) for _, els in lists):
            scenes.append(scene)
            continue
        taken = _ids([el for _, els in lists for el in els], set())
        moved: dict[str, str] = {}
        clash: list[str] = []
        out = copy.copy(scene)
        for base, els in lists:
            flat = _flat_list(els, base, taken, moved, clash)
            if base == "/canvas/elements":
                out["canvas"] = {**scene["canvas"], "elements": flat}
            elif base == "/overlays":
                out["overlays"] = flat
            else:
                out["overlays"] = {**scene["overlays"], "elements": flat}
        out["_flat"] = moved
        if clash:
            out["_flat_in"] = clash
        scenes.append(out)
    return {**board, "scenes": scenes}


def source(board: Json, pointer: str) -> str:
    """The pointer as the board wrote it: an element `flatten` moved points back into its
    container's `items`; any other pointer is returned unchanged."""
    parts = pointer.split("/")
    if len(parts) < 3 or parts[1] != "scenes" or not parts[2].isdigit():
        return pointer
    i = int(parts[2])
    scenes = board.get("scenes", [])
    moved = scenes[i].get("_flat") if i < len(scenes) else None
    if not moved:
        return pointer
    rest = "/" + "/".join(parts[3:])
    for flat, src in moved.items():
        if rest == flat or rest.startswith(flat + "/"):
            return f"/scenes/{i}{src}{rest[len(flat) :]}"
    return pointer


def _px(value: Any, base: float, default: float) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, int | float):
        return float(value)
    return STEPS[value] * base if value in STEPS else default


def _density(board: Json) -> tuple[float, float]:
    """The density part's (gap, padding) in px (24 each when unset)."""
    theme = board.get("theme")
    density = theme.get("density") if isinstance(theme, dict) else None
    density = density if isinstance(density, dict) else {}
    return _px(density.get("gap"), 1.0, BASE_PX), _px(density.get("padding"), 1.0, BASE_PX)


def resolve_gaps(board: Json) -> None:
    """In place: each container's `gap` (default `normal`) and `pad` (default 0) in px from
    the board theme's `density` part, and a `layout:` canvas's root gap in `_gap`."""
    gap, pad = _density(board)
    for scene in board["scenes"]:
        canvas = scene.get("canvas")
        if isinstance(canvas, dict) and "layout" in canvas:
            canvas["_gap"] = gap
        for _, el in elements_of(scene):
            if el.get("type") in CONTAINERS:
                el["gap"] = _px(el.get("gap", "normal"), gap, gap)
                el["pad"] = _px(el.get("pad", 0), pad, 0.0)


def checks(board: Json) -> "list[Finding]":
    """E-LAYOUT for a `slot` on an element that is not directly on a `layout: page` canvas,
    and for a `split` that does not hold exactly two children (on a flattened board)."""
    from reelspec.model import Finding, _pointer  # model imports the element registry

    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        canvas = scene.get("canvas")
        page = isinstance(canvas, dict) and canvas.get("layout") == "page"
        els = elements_of(scene)
        kids: dict[str, int] = {}
        for _, el in els:
            if isinstance(el.get("in"), str) and "at" not in el and "_on" not in el:
                kids[el["in"]] = kids.get(el["in"], 0) + 1
        for parts, el in els:
            at: Parts = ["scenes", i, *parts]
            if "slot" in el and not (page and parts[0] == "canvas" and "in" not in el):
                msg = f"slot {el['slot']!r} needs the element directly on a `layout: page` canvas"
                out.append(Finding(_pointer([*at, "slot"]), "E-LAYOUT", "error", msg, scene=i))
            if el.get("type") == "split" and kids.get(el.get("id", ""), 0) != 2:
                n = kids.get(el.get("id", ""), 0)
                msg = f"a split holds two children (without `at`); this one holds {n}"
                out.append(Finding(_pointer(at), "E-LAYOUT", "error", msg, scene=i))
    return out


def relation_schema() -> tuple[Json, list[Json]]:
    """The element schema's relation fields and the conditions that admit `side` (with
    `beside`), `gap` (with a relation) and an `align` object; see `templates`."""
    ident: Json = {"type": "string", "pattern": ID_PATTERN}
    props: Json = {
        "below": {**ident, "description": "Placed below this element (leaves the flow)."},
        "above": {**ident, "description": "Placed above this element (leaves the flow)."},
        "beside": {**ident, "description": "Placed beside this element, on `side` (right)."},
        "near": {**ident, "description": "Placed next to this element, on a side that fits"
                 " the safe area."},
    }  # fmt: skip
    when = [
        {
            "if": {"required": ["beside"]},
            "then": {"properties": {"side": {"enum": ["left", "right"]}}},
        },
        {
            "if": {"anyOf": [{"required": [r]} for r in RELATIONS]},
            "then": {"properties": {"gap": {**PX, "description": "Space to its target."}}},
        },
        {
            "if": {"properties": {"align": {"type": "object"}}, "required": ["align"]},
            "then": {"properties": {"align": ALIGN_TO}},
        },
    ]
    return props, when


def with_align_to(frag: Json) -> Json:
    """An element's own schema with its `align` field also taking an `align: {to, edge}`."""
    own = frag.get("properties", {})
    if "align" not in own:
        return frag
    return {**frag, "properties": {**own, "align": {"anyOf": [own["align"], ALIGN_TO]}}}


def _on_targets(el: Json) -> bool:
    """Placed by the page from its targets, fixed on screen or holding others: a relation
    can neither place it nor read its box before the layout freezes."""
    d = ELEMENTS.get(el.get("type", ""))
    on = d is not None and any(f in el for f in d.targets)
    return on or el.get("type") in ("footnote", "group")


def relations(board: Json) -> "list[Finding]":
    """In place, on a flattened board with gaps resolved: each valid relation as `_rel`
    ({kind, to, gap, side} and/or {align}); E-LAYOUT findings for the rest (module doc)."""
    from reelspec.model import Finding, _pointer

    gap, _ = _density(board)
    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):

        def err(ptr: str, msg: str) -> None:
            out.append(Finding(ptr, "E-LAYOUT", "error", msg, scene=i))  # noqa: B023

        for ptr in scene.get("_flat_in", []):
            err(f"/scenes/{i}{ptr}", "a child under `items:` is in its container; drop its `in:`")
        els = elements_of(scene)
        byid = {el["id"]: el for _, el in els if isinstance(el.get("id"), str)}
        made = node_ids(scene)  # flows expand after this: their node ids are targets too
        deps: dict[str, list[tuple[str, str, str]]] = {}  # id -> [(label, target, pointer)]
        bad: set[int] = set()
        for parts, el in els:
            at: Parts = ["scenes", i, *parts]
            keys = [k for k in RELATIONS if k in el]
            align = el.get("align") if isinstance(el.get("align"), dict) else None
            if not keys and align is None:
                if isinstance(el.get("id"), str) and isinstance(el.get("in"), str):
                    deps[el["id"]] = [("in", el["in"], "")]
                continue
            named = [(k, el[k], _pointer([*at, k])) for k in keys]
            if align is not None:
                named.append(("align", align["to"], _pointer([*at, "align", "to"])))
            first = _pointer([*at, (keys or ["align"])[0]])
            problems = []
            if "at" in el:
                problems.append(
                    (first, f"`at` places it already; drop `at` or {keys[0] if keys else 'align'}")
                )
            if len(keys) > 1:
                problems.append((named[1][2], f"{keys[0]} and {keys[1]} both place it; keep one"))
            if _on_targets(el):
                problems.append(
                    (first, f"a {el['type']} is placed on its targets; it takes no relation")
                )
            for k, to, ptr in named:
                if to in made:
                    continue
                if to not in byid:
                    problems.append((ptr, f"{k} names no element {to!r} in this scene"))
                elif (block := _block_of(to, byid)) != _block_of(el.get("in"), byid, True):
                    near = f"relate to {block!r}, the block it is in" if block else "it is outside"
                    problems.append((ptr, f"{k} {to!r} is in another space; {near}"))
                elif _on_targets(byid[to]):
                    problems.append(
                        (ptr, f"{k} {to!r} is placed on its targets; relate to a laid-out element")
                    )
            if problems:  # the first is enough to fix
                err(*problems[0])
                bad.add(id(el))
            if isinstance(el.get("id"), str):
                deps[el["id"]] = [(k, to, ptr) for k, to, ptr in named] + (
                    [("in", el["in"], "")] if isinstance(el.get("in"), str) else []
                )
        bad |= _cycles(deps, byid, err)
        for _, el in els:
            align = el.get("align") if isinstance(el.get("align"), dict) else None
            keys = [k for k in RELATIONS if k in el]
            if (not keys and align is None) or id(el) in bad:
                continue
            rel: Json = {}
            if keys:
                own_gap = "gap" in ELEMENTS[el["type"]].schema.get("properties", {})
                rel = {"kind": keys[0], "to": el[keys[0]],
                       "gap": gap if own_gap else _px(el.get("gap"), gap, gap)}  # fmt: skip
                if keys[0] == "beside":
                    rel["side"] = el.get("side", "right")
            if align is not None:
                rel["align"] = el.pop("align")
            el["_rel"] = rel
    return out


def _block_of(ref: Any, byid: Json, itself: bool = False) -> str | None:
    """The `block` an element is in (or is, with `itself`), up its `in` chain."""
    seen: set[str] = set()
    ref = ref if itself else byid.get(ref, {}).get("in")
    while isinstance(ref, str) and ref in byid and ref not in seen:
        if byid[ref]["type"] == "block":
            return ref
        seen.add(ref)
        ref = byid[ref].get("in")
    return None


def _cycles(deps: dict[str, list[tuple[str, str, str]]], byid: Json, err: Any) -> set[int]:
    """E-LAYOUT for each relation cycle (`in` steps included: a container placed from its
    own child), named edge by edge; returns the elements on a cycle."""
    state: dict[str, int] = {}  # 1 visiting, 2 done
    path: list[tuple[str, str, str, str]] = []  # (id, label, target, pointer)
    out: set[int] = set()

    def visit(n: str) -> None:
        state[n] = 1
        for label, to, ptr in deps.get(n, []):
            path.append((n, label, to, ptr))
            if state.get(to) == 1:
                ring = path[[p[0] for p in path].index(to) :]
                if any(p[1] != "in" for p in ring):
                    named = ", ".join(f"{a} {lab} {b}" for a, lab, b, _ in ring)
                    err(next(p[3] for p in ring if p[1] != "in"), f"relation cycle: {named}")
                    out.update(id(byid[a]) for a, *_ in ring if a in byid)
            elif state.get(to) is None and to in deps:
                visit(to)
            path.pop()
        state[n] = 2

    for n in deps:
        if n not in state:
            visit(n)
    return out

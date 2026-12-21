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
  exactly two children.

A canvas `layout:` (`stack | row | grid | page`) makes the canvas itself the root
container: its elements without `at` flow in the safe area. `page` is a grid with the
slots `top`, `main`, `aside` and `bottom` (`slot:`, default `main`); an empty slot takes
no space. Boards with no `layout`, container or `slot` are untouched.
"""

import copy
from typing import TYPE_CHECKING, Any

from reelspec.elements import Element, Parts, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, obj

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


def _flat_list(els: list[Json], base: str, taken: set[str], moved: dict[str, str]) -> list[Json]:
    """The elements with every container's items after it, `in` its id, in list order."""
    out: list[Json] = []
    counts: dict[str, int] = {}

    def walk(items: list[Json], src: str, parent: str | None) -> None:
        for j, raw in enumerate(items):
            el, here = dict(raw), f"{src}/{j}"
            kids = el.pop("items", None) if el["type"] in CONTAINERS else None
            if parent is not None:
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
        out = copy.copy(scene)
        for base, els in lists:
            flat = _flat_list(els, base, taken, moved)
            if base == "/canvas/elements":
                out["canvas"] = {**scene["canvas"], "elements": flat}
            elif base == "/overlays":
                out["overlays"] = flat
            else:
                out["overlays"] = {**scene["overlays"], "elements": flat}
        out["_flat"] = moved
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


def resolve_gaps(board: Json) -> None:
    """In place: each container's `gap` (default `normal`) and `pad` (default 0) in px from
    the board theme's `density` part, and a `layout:` canvas's root gap in `_gap`."""
    theme = board.get("theme")
    density = theme.get("density") if isinstance(theme, dict) else None
    density = density if isinstance(density, dict) else {}
    gap = _px(density.get("gap"), 1.0, BASE_PX)
    pad = _px(density.get("padding"), 1.0, BASE_PX)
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
            if isinstance(el.get("in"), str) and "at" not in el:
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

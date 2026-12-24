"""The `connector` and `group` elements (R23, R30, drawn by `runtime/elements/connect.js`).

`from` and `to` name an element id, optionally with a port (`inbox.right`); without one the
page picks the side nearest the other end. The page recomputes both endpoints from the
targets' boxes at t, so a connector follows elements that move, grow or animate; `via`
bend points (design px, fixed) run between the ends, as `flow` routes its edges. `draw`
grows the stroke from its start (`reverse: true` from its end).

A `group` holds its `items` (element ids, each in at most one group and not `in` another
element): its box is their union, or its own `at` ([x, y, w, h] in px), and `clip: true`
clips them to it. Its actions move, fade, wipe and turn the items as one; the items' own
actions compose after the group's. `marquee` scrolls them inside the box.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, STR, XY, Json, obj

PORTS = ("top", "right", "bottom", "left", "center")
PX: Json = {"type": "number", "minimum": 0}
DASH: Json = {"type": "array", "items": PX, "minItems": 2, "maxItems": 2}
ENDPOINT: Json = {"type": "string", "description": "An element id, optionally .top, .right, ..."}


def endpoint_error(target: str, ids: set[str]) -> str | None:
    """Why a connector end names nothing (unknown id or port), or None."""
    if target in ids:
        return None
    eid, _, port = target.rpartition(".")
    if eid in ids:
        return None if port in PORTS else f"unknown port {port!r}; ports: {', '.join(PORTS)}"
    return f"{target!r} names no element of this scene"


def group_errors(
    group: str, items: list[str], ids: set[str], placed: dict[str, str]
) -> list[tuple[int, str]]:
    """(index, why) for each item of `group` that names no element, or one already in
    another group or element (`placed`: id -> its holder, updated with these items)."""
    out = []
    for n, item in enumerate(items):
        if item not in ids:
            out.append((n, f"{item!r} names no element of this scene"))
        elif item in placed:
            out.append((n, f"{item!r} is already in {placed[item]!r}"))
        elif item == group or _holds(placed, item, group):
            out.append((n, f"{item!r} would hold {group!r}: groups cannot hold themselves"))
        else:
            placed[item] = group
    return out


def _holds(placed: dict[str, str], outer: str, inner: str) -> bool:
    """True when `inner` already sits, at any depth, inside `outer`."""
    seen: set[str] = set()
    while inner in placed and inner not in seen:
        seen.add(inner)
        inner = placed[inner]
        if inner == outer:
            return True
    return False


CONNECT_ELEMENTS: list[Element] = [
    Element(
        "connector",
        "A line `from` one element (id, or `id.port`: top, right, bottom, left, center) `to`"
        " another, its ends on their boxes at t; `route` straight, elbow or curve, `arrow`"
        " none, start, end (default) or both, a `label` at the midpoint, `corner` px on"
        " elbows, `via` bend points (px), `dash`, `stroke`, `stroke-width`. `draw` grows it"
        " from its start.",
        obj(
            ["from", "to"],
            **{"from": ENDPOINT, "to": ENDPOINT},
            route={"enum": ["straight", "elbow", "curve"]},
            arrow={"enum": ["none", "start", "end", "both"]},
            label=STR,
            corner=PX,
            via={"type": "array", "items": XY, "description": "Bend points [x, y] in px."},
            dash=DASH,
            stroke=STR,
            **{"stroke-width": PX},
        ),
        (*COMMON, "draw"),
        example={"type": "connector", "from": "inbox.right", "to": "run.left", "route": "elbow"},
    ),
    Element(
        "block",
        "A design space of its own: the elements `in` it are placed in `size` px and scaled"
        " together to its box. A style's block used as an element becomes one.",
        obj(["size"], size={"type": "array", "items": PX, "minItems": 2, "maxItems": 2}),
        COMMON,
        example={"type": "block", "id": "note", "size": [800, 200], "at": [40, 40, 400, 100]},
    ),
    Element(
        "group",
        "Holds `items` (element ids) that move, fade, wipe and turn together; its box is"
        " their union, or `at`; `clip: true` clips them to it. Items keep their own actions,"
        " composed after the group's; `marquee` scrolls them, looping.",
        obj(["items"], items={"type": "array", "items": STR, "minItems": 1}, clip=BOOL),
        (*COMMON, "marquee"),
        example={"type": "group", "id": "strip", "items": ["chip1", "chip2"], "clip": True},
    ),
]

"""The `connector` element (R23, drawn by `runtime/elements/connect.js`).

`from` and `to` name an element id, optionally with a port (`inbox.right`); without one the
page picks the side nearest the other end. The page recomputes both endpoints from the
targets' boxes at t, so a connector follows elements that move, grow or animate. `draw`
grows the stroke from its start (`reverse: true` from its end).
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import STR, Json, obj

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


CONNECT_ELEMENTS: list[Element] = [
    Element(
        "connector",
        "A line `from` one element (id, or `id.port`: top, right, bottom, left, center) `to`"
        " another, its ends on their boxes at t; `route` straight, elbow or curve, `arrow`"
        " none, start, end (default) or both, a `label` at the midpoint, `corner` px on"
        " elbows, `dash`, `stroke`, `stroke-width`. `draw` grows it from its start.",
        obj(
            ["from", "to"],
            **{"from": ENDPOINT, "to": ENDPOINT},
            route={"enum": ["straight", "elbow", "curve"]},
            arrow={"enum": ["none", "start", "end", "both"]},
            label=STR,
            corner=PX,
            dash=DASH,
            stroke=STR,
            **{"stroke-width": PX},
        ),
        (*COMMON, "draw"),
        example={"type": "connector", "from": "inbox.right", "to": "run.left", "route": "elbow"},
    ),
]

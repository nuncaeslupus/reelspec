"""Property tweens (drawn by `runtime/actions/motion.js`, eased and mixed by
`runtime/tween.js`), R24.

`animate` tweens the keys of `to` from the element's value at its start (computed from
the timeline at t) to the given one: `at` ([x, y] top-left in the coordinates of the
element's own `at`, or [x, y, w, h]), `size` ([w, h]), `fill`, `stroke`, `color` (text;
mixed in OKLab, theme tokens or CSS colours), `opacity`, `rotate` (degrees, any value,
about `origin`) and `scale`. Every key it tweens is a property it drives, so two
`animate` entries overlapping on one key (or a `wiggle` over a `rotate`) are `E-TIMELINE`.
"""

from reelspec.actions import Action
from reelspec.templates import NUM, POS, STR, XY, Json, obj

BOX = {"type": "array", "items": NUM, "minItems": 4, "maxItems": 4}
MOTION_DRIVES = {
    "at": "position",
    "size": "size",
    "fill": "fill",
    "stroke": "stroke",
    "color": "color",
    "opacity": "opacity",
    "rotate": "rotate",
    "scale": "scale",
}
TO = obj(
    [],
    at={"anyOf": [XY, BOX]},
    size={"type": "array", "items": POS, "minItems": 2, "maxItems": 2},
    fill=STR,
    stroke=STR,
    color=STR,
    opacity={"type": "number", "minimum": 0, "maximum": 1},
    rotate=NUM,
    scale={"type": "number", "minimum": 0},
)


def animate_drives(entry: Json) -> set[str]:
    """The properties an `animate` entry drives: its `to` keys (a 4-number `at` also sizes)."""
    to = entry.get("to", {})
    extra = {"size"} if len(to.get("at", ())) == 4 else set()
    return {MOTION_DRIVES[k] for k in to if k in MOTION_DRIVES} | extra


ORIGIN = {"enum": ["center", "left", "right", "top", "bottom"]}

MOTION_ACTIONS: list[Action] = [
    Action(
        "animate",
        "Tween: the keys of `to` (`at`, `size`, `fill`, `stroke`, `color`, `opacity`,"
        " `rotate`, `scale`) from their value at its start; colours mix in OKLab; `rotate`"
        " turns about `origin` (default center).",
        obj(["to"], to={**TO, "minProperties": 1}, origin=ORIGIN),
        0.4,
        example={"at": 1, "target": "box", "action": "animate", "to": {"rotate": 30}},
        drives=tuple(MOTION_DRIVES.values()),
        every=True,
    ),
]

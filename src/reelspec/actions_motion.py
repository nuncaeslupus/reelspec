"""Property tweens (drawn by `runtime/actions/motion.js`, eased and mixed by
`runtime/tween.js`), R24.

`animate` tweens the keys of `to` from the element's value at its start (computed from
the timeline at t) to the given one: `at` ([x, y] top-left in the coordinates of the
element's own `at`, or [x, y, w, h]), `size` ([w, h]), `fill`, `stroke`, `color` (text;
mixed in OKLab, theme tokens or CSS colours), `opacity`, `rotate` (degrees, any value,
about `origin`), `scale`, `level` (a `waveform`'s) and `y` (a chart's `<id>.ref` line
value). Every key it tweens is a property it drives, so two `animate` entries overlapping
on one key (or a `wiggle` over a `rotate`) are `E-TIMELINE`.

`along` (R22) moves its target's centre along `path`: a `connector` id, `<svg id>#<path
id>`, a polyline `[[x, y], ...]` or `{circle: [cx, cy, r], from, to}` (degrees, clockwise
from 3 o'clock), or by formulas of t, `{x, y, t: [from, to], unit}` (see `formula`): `unit`
px right and up of where the element is, t running evenly over the pass. Each pass takes
`dur`. A list of targets starts each `stagger` s after the one before; `repeat: n` runs n
passes, `loop` until the scene ends. An entry spans
`dur x repeat + stagger x (targets - 1)` (`along_span`).

`wipe-in` / `wipe-out` (R29) reveal or hide an element by a clip that moves with t, from a
side or `radial` (a circle from the centre). `marquee` (R30) scrolls a `group`'s items by
`(speed x (t - at)) mod |by|` px along x, in the sign of `by`, until the scene ends, so a
strip whose items repeat every `|by|` px loops.

`morph` (R33) turns its target into the element `to` names: box, corner radius and fill
tween from the target's to `to`'s while the contents crossfade; `to` stays hidden until the
morph ends, and the target is hidden from then on.
"""

from typing import Any

from reelspec.actions import Action
from reelspec.actions_basic import EACH
from reelspec.cutout import MASK_TO
from reelspec.elements_chart import DATA
from reelspec.paints import FILTER_TO, PAINT
from reelspec.templates import BOOL, NUM, POS, SPAN, STR, XY, Json, obj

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
    "level": "level",
    "width": "width",
    "mask": "mask",
    "filter": "filter",
    "y": "value",
    "data": "data",
    "head": "head",
    "turn": "turn",
    "tilt": "tilt",
    "dims": "dims",
}
TO = obj(
    [],
    at={"anyOf": [XY, BOX]},
    size={"type": "array", "items": POS, "minItems": 2, "maxItems": 2},
    fill=PAINT,
    stroke=STR,
    color=PAINT,
    opacity={"type": "number", "minimum": 0, "maximum": 1},
    rotate=NUM,
    scale={"type": "number", "minimum": 0},
    level={"type": "number", "minimum": 0, "maximum": 1},
    width={"type": "number", "minimum": 0, "description": "Its line's width in px."},
    mask={**obj([], **MASK_TO), "minProperties": 1, "description": "Its `mask`, moved."},
    filter=FILTER_TO,
    data={
        **DATA,
        "description": "A chart's new values, as many as it has; `series` match by name.",
    },
    y={**NUM, "description": "A chart ref line's value (on `<chart id>.ref`)."},
    head={
        "type": "number",
        "minimum": -60,
        "maximum": 100,
        "description": "Degrees an `animal` lowers its head: 80 to eat.",
    },
    turn={**NUM, "description": "Degrees a `solid` has turned."},
    tilt={"type": "number", "minimum": -90, "maximum": 90},
    dims={
        "type": "array",
        "items": POS,
        "minItems": 3,
        "maxItems": 3,
        "description": "A `solid`'s [wide, high, deep].",
    },
)


def animate_drives(entry: Json) -> set[str]:
    """The properties an `animate` entry drives: its `to` keys (a 4-number `at` also sizes)."""
    to = entry.get("to", {})
    extra = {"size"} if len(to.get("at", ())) == 4 else set()
    return {MOTION_DRIVES[k] for k in to if k in MOTION_DRIVES} | extra


FORMULA = {"anyOf": [NUM, STR]}
PATH = {
    "description": "A connector id, <svg id>#<path id>, a diagram's arrow <id>#<from>-><to>,"
    " [[x, y], ...], {circle: [cx, cy, r]}, or formulas of t as"
    " offsets from the element's place, y up: {x: 2^t - 1, y: 0, t: [0, 3], unit: 185}"
    " (t defaults to the seconds of `dur`, unit to 1 px).",
    "anyOf": [
        STR,
        {"type": "array", "items": XY, "minItems": 2},
        obj(
            ["circle"],
            circle={"type": "array", "items": NUM, "minItems": 3, "maxItems": 3},
            **{"from": NUM, "to": NUM},
        ),
        {
            **obj([], x=FORMULA, y=FORMULA, t=SPAN, unit=NUM),
            "anyOf": [{"required": ["x"]}, {"required": ["y"]}],
        },
    ],
}
ORIGIN = {"enum": ["center", "left", "right", "top", "bottom"]}
WIPE: dict[str, Json] = {
    "from": {"enum": ["left", "right", "top", "bottom", "radial"]},
    "angle": {
        "type": "number",
        "minimum": -360,
        "maximum": 360,
        "description": "Any direction in place of `from`, in degrees: the way the edge travels,"
        " 0 to the right, 90 down, 45 to the bottom right corner.",
    },
    "soft": {
        "type": "number",
        "minimum": 0,
        "maximum": 1,
        "description": "How soft the edge is: the share of the way it fades over, from 0"
        " (default, a sharp edge) to 1 (the whole element, transparent to solid).",
    },
}


def _wipe(name: str, doc: str, **kw: Any) -> Action:
    example = {"at": 1, "target": "hero", "action": name, "from": "left"}
    params = {**obj([], unit=EACH, **WIPE), "not": {"required": ["from", "angle"]}}
    return Action(name, doc, params, 0.6, example=example, drives=("clip",), every=True, **kw)


MOTION_ACTIONS: list[Action] = [
    Action(
        "animate",
        "Tween: the keys of `to` (`at`, `size`, `fill`, `stroke`, `color`, `opacity`,"
        " `rotate`, `scale`, `level`; `y` on a chart's `<id>.ref`, `data` on a chart,"
        " `head` of an animal, `turn`, `tilt` and `dims` of a solid) from their value"
        " at its start; `at` is the top-left corner; colours mix in OKLab;"
        " `rotate` turns about `origin` (default center).",
        obj(["to"], to={**TO, "minProperties": 1}, origin=ORIGIN),
        0.4,
        example={"at": 1, "target": "box", "action": "animate", "to": {"rotate": 30}},
        drives=tuple(MOTION_DRIVES.values()),
        every=True,
    ),
    Action(
        "along",
        "Moves the element's centre along `path` (a connector id, `<svg id>#<path id>`, a diagram's"
        " arrow `<id>#<from>-><to>`, `[[x, y], ...]` or `{circle: [cx, cy, r], from: 0,"
        " to: 360}`, or formulas of t `{x: 2^t - 1, y: 0, t: [0, 3], unit: 185}`: px from"
        " its place, y up), `dur` a pass; `trail` (s) draws a fading tail; `rotate: auto`"
        " turns it to the tangent. What nothing moved before waits where points or formulas"
        " start.",
        obj(
            ["path"],
            path=PATH,
            trail={"type": "number", "minimum": 0},
            rotate={"const": "auto"},
        ),
        1.0,
        ease="linear",
        example={"at": 1, "target": "dot", "action": "along", "path": "wire1"},
        drives=("position",),
        every=True,
    ),
    _wipe(
        "wipe-in",
        "Enter: a clip reveals the element from side `from` (left default, right, top,"
        " bottom), `radial` from its centre, or at any `angle`; `soft` (0 to 1) fades the edge.",
        enter=True,
    ),
    _wipe(
        "wipe-out",
        "Exit: a clip hides the element from side `from` onward, `radial`, or at any `angle`;"
        " `soft` (0 to 1) fades the edge.",
    ),
    Action(
        "marquee",
        "On a `group`: scrolls its items `by` px along x (negative: left) at `speed` px/s"
        " (default 40) and wraps every `|by|` px, until the scene ends.",
        obj(["by"], by=NUM, speed={"type": "number", "exclusiveMinimum": 0}),
        0,
        ease="linear",
        example={"at": 0, "target": "strip", "action": "marquee", "by": -200, "speed": 40},
        drives=("marquee",),
    ),
    Action(
        "morph",
        "Turns the element into `to` (an element id): box, corner radius and fill tween"
        " while the contents crossfade; `to` stays hidden until the morph ends. `outline: true`:"
        " along the outline, so a star turns into a polygon.",
        obj(["to"], to=STR, outline=BOOL),
        0.5,
        ease="in-out",
        example={"at": 1, "target": "pop", "action": "morph", "to": "consent", "dur": 0.5},
        targets=("to",),
        drives=("opacity", "position", "size"),
        every=True,
    ),
]

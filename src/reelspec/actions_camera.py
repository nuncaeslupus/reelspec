"""Camera actions (drawn by `runtime/actions/camera.js`) on `target: camera`.

The camera is the design point at the frame centre and a zoom scale (1: the canvas as
laid out). `zoom-to` and `pan` ease it to the centre of `to` (an element id, a field
pointer, [x, y] or [x, y, w, h]) as laid out; `follow` eases onto an element and then
tracks it live (a cursor: its tip) until a later camera entry moves the camera elsewhere;
`turn` turns the picture about the frame's centre, beside any of these;
`shake` jitters it from a seed, so frame = f(t) holds.
"""

from reelspec.actions import Action
from reelspec.templates import NUM, POS, TARGET, XY, obj

SEED = {"type": "integer", "minimum": 0}


def _example(action: str, **params: object) -> dict[str, object]:
    return {"at": 1, "target": "camera", "action": action, **params}


PAN = obj([], to=TARGET, by=XY)
PAN |= {"anyOf": [{"required": ["to"]}, {"required": ["by"]}], "not": {"required": ["to", "by"]}}

CAMERA_ACTIONS: list[Action] = [
    Action(
        "zoom-to",
        "Camera: centres `to` (an element id, a field pointer, [x, y] or [x, y, w, h]) at"
        " zoom `scale` (default: the current scale).",
        obj(["to"], to=TARGET, scale=POS),
        0.9,
        camera=True,
        example=_example("zoom-to", to="ask", scale=1.5),
        targets=("to",),
        drives=("camera",),
    ),
    Action(
        "pan",
        "Camera: moves to centre `to`, or `by` [dx, dy] design px, at the same zoom.",
        PAN,
        0.8,
        camera=True,
        example=_example("pan", by=[200, 0]),
        targets=("to",),
        drives=("camera",),
    ),
    Action(
        "follow",
        "Camera: eases onto element `to` (at zoom `scale`) and keeps it centred as it moves,"
        " until the next camera entry.",
        obj(["to"], to=TARGET, scale=POS),
        0.5,
        camera=True,
        example=_example("follow", to="ptr", scale=1.4),
        targets=("to",),
        drives=("camera",),
    ),
    Action(
        "turn",
        "Camera: turns the picture to `rotate` degrees (clockwise; 0 is level) about the middle"
        " of the frame, beside a `zoom-to`, `pan` or `follow`. Zoom in a little so that no edge"
        " of what fills the canvas shows.",
        obj(["rotate"], rotate=NUM),
        0.9,
        camera=True,
        example=_example("turn", rotate=-6),
        drives=("turn",),
    ),
    Action(
        "shake",
        "Camera: a short jitter of `px` screen px (default 8), the same for the same `seed`.",
        obj([], px=POS, seed=SEED),
        0.4,
        camera=True,
        ease="linear",
        example=_example("shake", px=6, seed=1),
        drives=("shake",),
    ),
]

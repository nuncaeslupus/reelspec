"""`solid`, a geometric body seen in space, and `room`, a place to stand things in. Both are drawn
from numbers by runtime/elements/space.js, so they turn, tilt and grow with a frame's time."""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.paints import PAINT
from reelspec.templates import BOOL, NUM, POS, STR, Json, obj

SOLIDS = ("box", "sphere", "cylinder", "cone", "prism", "pyramid")
DIMS: Json = {"type": "array", "items": POS, "minItems": 3, "maxItems": 3}
TILT: Json = {"type": "number", "minimum": -90, "maximum": 90}
FLOORS = ("plain", "boards", "tiles")
SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
_ON_WALL: Json = {"type": "array", "items": SHARE, "minItems": 4, "maxItems": 4}

SOLID = Element(
    "solid",
    f"A body in 3D: `kind` {', '.join(SOLIDS)}; `dims` [wide, high, deep] in any unit: it"
    " fills its box at its largest, however it turns; `turn` and `tilt` in degrees, `spin`"
    " degrees a second. `animate` `to: {turn, tilt, dims}` turns it or lets it grow. `sides` of a"
    " prism or a pyramid (3 and 4); `edges`: `none`, `solid`, or `all`, with the hidden ones"
    " dashed, over a `fill` as see-through as `solidity` (1) says. `stands: true`: on the lower"
    " edge of its box, with its shadow on the floor.",
    obj(
        ["kind"],
        kind={"enum": list(SOLIDS)},
        dims=DIMS,
        turn=NUM,
        tilt=TILT,
        spin=NUM,
        sides={"type": "integer", "minimum": 3, "maximum": 24},
        fill=STR,
        solidity=SHARE,
        stands=BOOL,
        edges={"enum": ["none", "solid", "all"]},
        stroke=STR,
        **{"edge-width": {"type": "number", "minimum": 0}},
    ),
    (*COMMON, "set"),
    (400, 400),
    {"type": "solid", "kind": "box", "dims": [3, 2, 2], "turn": 35},
)
ROOM = Element(
    "room",
    "A room seen from the front: floor, back wall, two sides and ceiling, for things to stand in."
    " `far` 0 to 1: how deep it is; `wall`, `ground`, `ceiling` colours; `floor`"
    f" {', '.join(FLOORS)}; `window` and `door` [x, y, wide, high] as shares of the back wall;"
    " `sky` behind the window.",
    obj(
        [],
        far={"type": "number", "minimum": 0.05, "maximum": 0.9},
        wall=STR,
        ground=STR,
        ceiling=STR,
        floor={"enum": list(FLOORS)},
        window=_ON_WALL,
        door=_ON_WALL,
        sky=PAINT,
    ),
    COMMON,
    (1920, 1080),
    {"type": "room", "floor": "boards", "window": [0.58, 0.18, 0.28, 0.4]},
)
SPACE_ELEMENTS = [SOLID, ROOM]

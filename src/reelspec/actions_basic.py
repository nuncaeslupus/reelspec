"""Enter/exit and emphasis actions (drawn by `runtime/actions/basic.js`).

Enter actions (`*-in`, `typewriter`, `draw`) start their element hidden when they are its
first timeline entry; exit actions (`*-out`) leave it hidden after they end; emphasis
actions return the element to rest when they end.
"""

from reelspec.actions import Action
from reelspec.templates import BOOL, NUM, STR, Json, obj

SIDES: Json = {"enum": ["left", "right", "top", "bottom"]}
UNIT: Json = {"type": "number", "minimum": 0, "maximum": 1}
PX: Json = {"type": "number", "minimum": 0}
HOLD: Json = {
    "enum": [
        "center", "left", "right", "top", "bottom",
        "top-left", "top-right", "bottom-left", "bottom-right",
    ],
    "description": "The side or corner that stays still (default center).",
}  # fmt: skip
EACH: Json = {
    "enum": ["letter", "word", "line"],
    "description": "On a `text`: one letter, word or line after another within `dur`.",
}


def _pair(name: str, doc: str, dur: float, drives: tuple[str, ...], **params: Json) -> list[Action]:
    """`<name>-in` and `<name>-out` with the same params."""
    return [
        Action(
            f"{name}-in",
            f"Enter: {doc}",
            obj([], **params),
            dur,
            enter=True,
            example={"at": 0, "target": "hero", "action": f"{name}-in"},
            drives=drives,
        ),
        Action(
            f"{name}-out",
            f"Exit: {doc}",
            obj([], **params),
            dur,
            example={"at": 2, "target": "hero", "action": f"{name}-out"},
            drives=drives,
        ),
    ]


def _emphasis(name: str, doc: str, dur: float, drives: str, **params: Json) -> Action:
    example = {"at": 1, "target": "hero", "action": name}
    return Action(
        name, doc, obj([], **params), dur, ease="linear", example=example, drives=(drives,)
    )


BASIC_ACTIONS: list[Action] = [
    *_pair("fade", "opacity between 0 and 1.", 0.4, ("opacity",), unit=EACH),
    *_pair(
        "slide",
        "fades while moving `by` px (default 60) from or to side `from`.",
        0.5,
        ("opacity", "position"),
        unit=EACH,
        **{"from": SIDES, "by": PX},
    ),
    *_pair(
        "pop",
        "scales from 0 with a small overshoot, about `origin` (a side or corner; default center).",
        0.35,
        ("opacity", "scale"),
        origin=HOLD,
        unit=EACH,
    ),
    *_pair(
        "scale",
        "fades while scaling from `from` (default 0.9) to 1 about `origin` (a side or corner;"
        " default center), along `axis` x or y alone if given; `fade: false` keeps it solid.",
        0.4,
        ("opacity", "scale"),
        origin=HOLD,
        axis={"enum": ["x", "y"]},
        fade=BOOL,
        unit=EACH,
        **{"from": NUM},
    ),
    *_pair(
        "blur",
        "fades while blurring by `by` px (default 12).",
        0.5,
        ("opacity", "blur"),
        by=PX,
        unit=EACH,
    ),
    Action(
        "typewriter",
        "Enter: a text element's characters appear one by one over dur.",
        obj([]),
        1.0,
        enter=True,
        ease="linear",
        example={"at": 0, "target": "hero", "action": "typewriter", "dur": 1.2},
        drives=("text",),
    ),
    Action(
        "draw",
        "Enter: strokes of a shape, icon, svg or connector draw along their paths; fills fade"
        " in. `reverse: true` draws a connector from its end.",
        obj([], reverse=BOOL),
        1.0,
        enter=True,
        ease="in-out",
        example={"at": 0, "target": "hero", "action": "draw"},
        drives=("draw",),
    ),
    _emphasis(
        "pulse", "Emphasis: scales up to `scale` (default 1.08) and back.", 0.6, "scale", scale=NUM
    ),
    _emphasis(
        "wiggle",
        "Emphasis: rotates `deg` (default 6) back and forth, settling.",
        0.6,
        "rotate",
        deg=NUM,
    ),
    _emphasis(
        "glow",
        "Emphasis: a halo in `color` (default accent) rises, holds and fades.",
        1.2,
        "glow",
        color=STR,
    ),
    _emphasis(
        "spotlight",
        "Emphasis: dims the rest of the canvas by `dim` (default 0.6), then restores it.",
        1.5,
        "spotlight",
        dim=UNIT,
    ),
]

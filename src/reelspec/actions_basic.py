"""Enter/exit and emphasis actions (drawn by `runtime/actions/basic.js`).

Enter actions (`*-in`, `typewriter`, `draw`) start their element hidden when they are its
first timeline entry; exit actions (`*-out`) leave it hidden after they end; emphasis
actions return the element to rest when they end.
"""

from reelspec.actions import Action
from reelspec.templates import NUM, STR, Json, obj

SIDES: Json = {"enum": ["left", "right", "top", "bottom"]}
UNIT: Json = {"type": "number", "minimum": 0, "maximum": 1}
PX: Json = {"type": "number", "minimum": 0}


def _pair(name: str, doc: str, dur: float, **params: Json) -> list[Action]:
    """`<name>-in` and `<name>-out` with the same params."""
    return [
        Action(
            f"{name}-in",
            f"Enter: {doc}",
            obj([], **params),
            dur,
            enter=True,
            example={"at": 0, "target": "hero", "action": f"{name}-in"},
        ),
        Action(
            f"{name}-out",
            f"Exit: {doc}",
            obj([], **params),
            dur,
            example={"at": 2, "target": "hero", "action": f"{name}-out"},
        ),
    ]


def _emphasis(name: str, doc: str, dur: float, **params: Json) -> Action:
    example = {"at": 1, "target": "hero", "action": name}
    return Action(name, doc, obj([], **params), dur, ease="linear", example=example)


BASIC_ACTIONS: list[Action] = [
    *_pair("fade", "opacity between 0 and 1.", 0.4),
    *_pair(
        "slide",
        "fades while moving `by` px (default 60) from or to side `from`.",
        0.5,
        **{"from": SIDES, "by": PX},
    ),
    *_pair("pop", "scales from 0 with a small overshoot.", 0.35),
    *_pair("scale", "fades while scaling from `from` (default 0.9) to 1.", 0.4, **{"from": NUM}),
    *_pair("blur", "fades while blurring by `by` px (default 12).", 0.5, by=PX),
    Action(
        "typewriter",
        "Enter: a text element's characters appear one by one over dur.",
        obj([]),
        1.0,
        enter=True,
        ease="linear",
        example={"at": 0, "target": "hero", "action": "typewriter", "dur": 1.2},
    ),
    Action(
        "draw",
        "Enter: strokes of a shape, icon or svg draw along their paths; fills fade in.",
        obj([]),
        1.0,
        enter=True,
        ease="in-out",
        example={"at": 0, "target": "hero", "action": "draw"},
    ),
    _emphasis("pulse", "Emphasis: scales up to `scale` (default 1.08) and back.", 0.6, scale=NUM),
    _emphasis(
        "wiggle", "Emphasis: rotates `deg` (default 6) back and forth, settling.", 0.6, deg=NUM
    ),
    _emphasis(
        "glow",
        "Emphasis: a halo in `color` (default accent) rises, holds and fades.",
        1.2,
        color=STR,
    ),
    _emphasis(
        "spotlight",
        "Emphasis: dims the rest of the canvas by `dim` (default 0.6), then restores it.",
        1.5,
        dim=UNIT,
    ),
]

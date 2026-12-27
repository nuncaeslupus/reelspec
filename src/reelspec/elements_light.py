"""`light`: one source of light, which its settings make a sun, a lamp, a lighthouse or the light
of a window. Drawn by `runtime/elements/light.js` from what `resolve_bases` puts in `_of`."""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import EASE, NUM, POS, STR, Json, obj
from reelspec.textures import BASES, SHARE, over

PLACE: Json = {
    "type": "array",
    "items": {"type": "number", "minimum": -10, "maximum": 10},
    "minItems": 2,
    "maxItems": 2,
}
SECONDS: Json = {"type": "number", "minimum": 0}
LIGHT: Element = Element(
    "light",
    f"Light over what is listed before it: `kind: {'|'.join(BASES['light'])}`, and any setting"
    " over it. `place` [x, y] in parts of its box, and `to` another over `dur` s (a sun that"
    " rises); `color`, `amount` 0 to 1, `reach` px, `disc` px of its face, `rays`, `phase` of a"
    " moon, `soft`, `flicker`; `angle` and `spread` degrees of a cone, which `turn`s so many a"
    " second; `shafts`, how many come down through water; `panes` [across, down] and `size`"
    " of a window's; `dark` 0 to 1 is how dark it is"
    " elsewhere, in the colour `night`.",
    obj(
        ["kind"],
        kind={"enum": list(BASES["light"])},
        place=PLACE,
        to=PLACE,
        color=STR,
        amount=SHARE,
        reach=POS,
        disc=SECONDS,
        rays={"type": "integer", "minimum": 0, "maximum": 60},
        phase=SHARE,
        soft=SHARE,
        flicker=SHARE,
        angle=NUM,
        spread={"type": "number", "exclusiveMinimum": 0, "maximum": 360},
        turn=NUM,
        panes={
            "type": "array",
            "items": {"type": "integer", "minimum": 1, "maximum": 12},
            "minItems": 2,
            "maxItems": 2,
        },
        size={"type": "array", "items": POS, "minItems": 2, "maxItems": 2},
        dark=SHARE,
        night=STR,
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
        shafts={"type": "integer", "minimum": 0, "maximum": 30},
        seed={"type": "integer", "minimum": 0},
    ),
    COMMON,
    (1920, 1080),
    {"type": "light", "kind": "sun", "place": [0.7, 0.9], "to": [0.7, 0.2]},
)
LIGHT_ELEMENTS = [LIGHT]
PLAIN: Json = {  # what a preset leaves out
    "to": None, "disc": 0, "rays": 0, "shafts": 0, "phase": None, "soft": 0.5, "flicker": 0,
    "angle": 0,
    "spread": 360, "turn": 0, "panes": None, "size": [400, 400], "reach": 400, "dark": 0,
    "night": "#060a1c", "start": 0, "dur": 3, "ease": "in-out",
}  # fmt: skip


def light_of(el: Json) -> Json:
    """All the settings of a `light`."""
    names = LIGHT.schema["properties"].keys() - {"kind", "seed"}
    return over(PLAIN | BASES["light"][el["kind"]], {k: el[k] for k in names if k in el})


def alive(of: Json) -> bool:
    """Whether a light moves by itself all the time."""
    return bool(of["flicker"] or of["turn"] or of["rays"] or of["shafts"])


def example(kind: str) -> Json:
    """How a preset is written on a board of 1920 by 1080."""
    return {"type": "light", "kind": kind, "at": [0, 0, 1920, 1080]}

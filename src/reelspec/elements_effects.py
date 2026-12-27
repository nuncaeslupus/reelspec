"""Effects for any video, drawn by `runtime/elements/effects.js` from their props and t
(frame = f(t, seed): each piece's way is worked out from its number, so any seek order gives
the same frame).

- `particles`: many small pieces over the whole canvas, or over the area `at`. `confetti` and
  `sparks` are let go once, over `dur` s; the others go on, or for `dur` s.
  `target` (an element, or a point or box `[x, y, w, h]`) is where they come out of.
- `shine`: turning `rays` or short beating `lines` around its `target`.
- `bang`: a comic burst with a word in it; the `burst` action shoots it out.
- `countdown`: `from` seconds down to 0 in `digits`, inside a `ring` or on a `clock`.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.styles import MARK_KEYS
from reelspec.templates import EASE, NUM, POS, STR, TARGET, Json, obj

SECONDS: Json = {"type": "number", "minimum": 0}
SEED: Json = {"type": "integer", "minimum": 0, "description": "Another number, another draw."}
SPEED: Json = {"type": "number", "exclusiveMinimum": 0, "maximum": 10}
COUNT: Json = {"type": "integer", "minimum": 1, "maximum": 400}
COLORS: Json = {
    "type": "array",
    "items": STR,
    "minItems": 1,
    "description": "Theme colour roles or CSS colours, taken in turn.",
}
KINDS = ("confetti", "snow", "smoke", "sparks", "wind", "bubbles")
FACES = ("digits", "ring", "clock")

EFFECT_ELEMENTS: list[Element] = [
    Element(
        "particles",
        "`kind: confetti|snow|smoke|sparks|wind|bubbles` over the whole canvas, or over the"
        " area `at`."
        " `target` (an element, or `[x, y]`) is where they come out of; else confetti, snow"
        " and sparks fall from the top, smoke and bubbles rise from the bottom, wind"
        " crosses. `count`,"
        " `size` px, `speed` (1), `colors`, `seed`; `angle` the way they go (0 right, 90"
        " down), `spread` degrees, `drift` px/s sideways. Let go from `start`: confetti and"
        " sparks once, over `dur` s; the rest go on, or for `dur` s.",
        obj(
            ["kind"],
            kind={"enum": list(KINDS)},
            target=TARGET,
            count=COUNT,
            size=POS,
            speed=SPEED,
            colors=COLORS,
            seed=SEED,
            angle=NUM,
            spread={"type": "number", "minimum": 0, "maximum": 360},
            drift=NUM,
            start=SECONDS,
            dur=SECONDS,
        ),
        COMMON,
        example={"type": "particles", "kind": "confetti", "count": 80, "seed": 3},
        targets=("target",),
        style_keys=MARK_KEYS,
    ),
    Element(
        "shine",
        "Light around its `target` (or its box): `kind: rays` turn behind it (list it before"
        " the target), `lines` beat around it. `count`, `reach` px past the target (default"
        " 140, lines 40), `color` (default the accent), `speed` (1).",
        obj(
            [],
            kind={"enum": ["rays", "lines"]},
            target=TARGET,
            count={"type": "integer", "minimum": 3, "maximum": 60},
            reach=POS,
            color=STR,
            speed=SPEED,
        ),
        COMMON,
        (240, 240),
        {"type": "shine", "kind": "rays"},
        ("target",),
        MARK_KEYS,
    ),
    Element(
        "bang",
        "A comic burst with `text` in it: `points` spikes (default 14; `seed` for others),"
        " `fill` (default the accent), `color` of the text, `outline` (default the ink);"
        " `burst` shoots it out.",
        obj(
            ["text"],
            text=STR,
            points={"type": "integer", "minimum": 6, "maximum": 40},
            fill=STR,
            color=STR,
            outline=STR,
            seed=SEED,
        ),
        (*COMMON, "set", "burst", "stick"),
        (360, 260),
        {"type": "bang", "text": "Bang!"},
        style_keys=MARK_KEYS,
    ),
    Element(
        "countdown",
        "Counts `from` seconds down to 0 from `start`, in `kind: digits` (default), in a"
        " `ring` that empties or on a `clock` with a hand; minutes and seconds from 60 up."
        " `end` is the text at 0 (GO!). `dur` counts it in other than real seconds;"
        " `color` (default the accent).",
        obj(
            ["from"],
            kind={"enum": list(FACES)},
            start=SECONDS,
            dur=POS,
            ease=EASE,
            end=STR,
            color=STR,
            **{"from": {"type": "integer", "minimum": 1, "maximum": 5999}},
        ),
        COMMON,
        (240, 240),
        {"type": "countdown", "from": 3, "kind": "ring", "end": "GO!"},
        style_keys=MARK_KEYS,
    ),
]

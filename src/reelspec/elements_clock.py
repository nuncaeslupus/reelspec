"""The `clock` element: a clock face whose hands go from `time` to `to`, drawn as SVG by
`runtime/elements/clock.js`. Faces for a worksheet, that stand still and read the time in
words, are drawspec's (`diagram`, kind `clock`)."""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, EASE, POS, STR, Json, obj

SECONDS: Json = {"type": "number", "minimum": 0}
TIME: Json = {"type": "string", "pattern": r"^([01]?\d|2[0-3]):[0-5]\d$"}
STEPS = ("hours", "quarters", "none")

CLOCK = Element(
    "clock",
    'A clock face at `time` ("H:MM"); with `to`, its hands go there over `dur` s from `start`,'
    " always forward (past midnight too, `turns` whole days more). `numerals:"
    " hours|quarters|none`, `seconds: true` a second hand; `face`, `color` of the hands and"
    " numbers, `accent` of the second hand and centre, `width` px of the rim.",
    obj(
        ["time"],
        time=TIME,
        to=TIME,
        turns={"type": "integer", "minimum": 0, "maximum": 30},
        numerals={"enum": list(STEPS)},
        seconds=BOOL,
        face=STR,
        color=STR,
        accent=STR,
        width=POS,
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
    ),
    COMMON,
    (320, 320),
    {"type": "clock", "time": "8:00", "to": "17:30", "dur": 3, "ease": "in-out"},
)
CLOCK_ELEMENTS = [CLOCK]

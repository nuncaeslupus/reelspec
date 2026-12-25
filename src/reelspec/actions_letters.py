"""Text effects (drawn by `runtime/actions/letters.js`): a `text` or `math` element drawn
letter by letter while the action runs, each letter with its own place, turn and fade.

`<name>-in` ends, and `<name>-out` starts, exactly on the text at rest; `wave` and `glitch`
start and end there. Every letter's path comes from its number, never from chance, so the
same board gives the same frames.
"""

from reelspec.actions import Action
from reelspec.actions_basic import EACH, PX, _pair
from reelspec.templates import obj

_OWN = ("letters", "opacity")
PAIRS = {
    "scatter": ("letters fly off one after another, turning and shrinking (`by` px)", 1.0),
    "explode": ("letters burst out from the middle and fall (`by` px)", 1.0),
    "scramble": ("each letter flickers through others before it settles or goes", 1.0),
    "drop": ("letters fall one by one: in, they bounce as they land (`by` px)", 1.0),
    "dust": ("the text blows away as grains, from its left (`by` px)", 1.4),
}

LETTER_ACTIONS: list[Action] = [
    a
    for name, (doc, dur) in PAIRS.items()
    for a in _pair(
        name,
        f"{doc}.",
        dur,
        _OWN,
        **({} if name == "scramble" else {"by": PX}),
        **({} if name == "dust" else {"unit": EACH}),
    )
] + [
    Action(
        "wave",
        "Emphasis: a wave runs through the letters, `by` px high.",
        obj([], by=PX),
        1.6,
        ease="linear",
        example={"at": 1, "target": "hero", "action": "wave"},
        drives=("letters",),
    ),
    Action(
        "glitch",
        "Emphasis: the text jumps sideways in bands, with red and blue copies (`by` px).",
        obj([], by=PX),
        0.8,
        ease="linear",
        example={"at": 1, "target": "hero", "action": "glitch"},
        drives=("letters",),
    ),
]

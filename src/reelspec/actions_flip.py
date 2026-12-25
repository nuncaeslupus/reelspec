"""Effects any element takes (drawn by `runtime/actions/flip.js`): a turn in 3D about its
middle, and blocks that grow as it fades. `flip` with `text` changes the words while the
element stands edge on, so one word turns into another."""

from dataclasses import replace

from reelspec.actions import Action
from reelspec.actions_basic import EACH, _pair
from reelspec.templates import POS, STR, obj

AXIS = {"enum": ["x", "y"]}

FLIP_ACTIONS: list[Action] = [
    replace(a, every=True)
    for a in [
        *_pair(
            "flip",
            "turns in 3D from or to edge on, about its `axis` (y, the default, or x).",
            0.6,
            ("opacity", "flip"),
            axis=AXIS,
            unit=EACH,
        ),
        Action(
            "flip",
            "In place: turns in 3D; with `text`, its words change to it halfway. `axis` y"
            " (default) or x.",
            obj([], text=STR, axis=AXIS),
            0.7,
            ease="in-out",
            example={"at": 1, "target": "word", "action": "flip", "text": "After"},
            drives=("flip",),  # and the words, with `text` (`Action.drives_of`)
        ),
        *_pair(
            "pixelate",
            "fades in blocks as large as `size` px (default 28).",
            0.8,
            ("opacity", "pixels"),
            size=POS,
            unit=EACH,
        ),
    ]
]

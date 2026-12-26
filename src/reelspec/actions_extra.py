"""Actions of the deferred elements (drawn by `runtime/actions/extra.js`).

`burst` flings a sparkle's stars out from its centre and fades them; `stick` slaps a
sticker on: it drops from `from` times its size, settles with a small damped wobble and
lands at its tilt.
"""

from reelspec.actions import Action
from reelspec.templates import POS, obj

EXTRA_ACTIONS: list[Action] = [
    Action(
        "burst",
        "Enter: a sparkle's stars fly out from its centre, grow, spin and fade away; a bang"
        " shoots its spikes out and stays.",
        obj([]),
        0.9,
        enter=True,
        ease="linear",
        example={"at": 0.5, "target": "shine", "action": "burst"},
        drives=("burst",),
    ),
    Action(
        "stick",
        "Enter: a sticker drops from `from` times its size (default 1.8), wobbles and"
        " settles at its tilt.",
        obj([], **{"from": POS}),
        0.6,
        enter=True,
        ease="linear",
        example={"at": 0.5, "target": "tag", "action": "stick"},
        drives=("opacity", "scale"),
    ),
]

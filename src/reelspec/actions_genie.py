"""Genie (drawn by `runtime/actions/genie.js`): an element minimises into `to` (an element
id, a field pointer, [x, y] or [x, y, w, h]) or rises out of it.

The element is drawn as 24 horizontal strips, each a clipped copy of it with its own
transform: the strips nearest the target narrow and leave first, so the element pours into
the target through a curved neck. Every strip is f(t); none outlives its seek.
"""

from reelspec.actions import Action
from reelspec.templates import TARGET, obj

STRIPS = 24
DOC = (
    " in 24 horizontal strips, each with its own transform: the strips nearest `to` (an"
    " element id, a field pointer, [x, y] or [x, y, w, h]) narrow and move first."
)

GENIE_ACTIONS: list[Action] = [
    Action(
        "genie-in",
        "Enter: the element rises out of `to`" + DOC,
        obj(["to"], to=TARGET),
        0.6,
        enter=True,
        ease="in-out",
        example={"at": 0, "target": "win", "action": "genie-in", "to": "dock"},
        targets=("to",),
        drives=("opacity", "position", "scale"),
        every=True,
    ),
    Action(
        "genie-out",
        "Exit: the element minimises into `to`" + DOC,
        obj(["to"], to=TARGET),
        0.6,
        ease="in-out",
        example={"at": 2, "target": "win", "action": "genie-out", "to": "dock"},
        targets=("to",),
        drives=("opacity", "position", "scale"),
        every=True,
    ),
]

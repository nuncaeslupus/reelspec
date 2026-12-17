"""In-place actions (drawn by `runtime/actions/inplace.js`): UI that changes instead of
cutting (R19 r4).

`set` replaces props at its start; `insert` and `remove` slide list rows open or shut over
dur; `tick` checks a checklist row (or switches a connector row) with a drawn check;
`show-tooltip` brings a tooltip in.
"""

from reelspec.actions import Action
from reelspec.templates import BOOL, STR, Json, obj

INDEX: Json = {"type": "integer", "minimum": 0}
ROW: Json = {"anyOf": [STR, {"type": "object"}]}

INPLACE_ACTIONS: list[Action] = [
    Action(
        "set",
        "In place: from its start, the target's `props` replace its fields (any prop).",
        obj(["props"], props={"type": "object", "minProperties": 1}),
        0.0,
        ease="linear",
        example={"at": 1, "target": "save", "action": "set", "props": {"text": "Saved"}},
        drives=("props",),
    ),
    Action(
        "insert",
        "In place: `item` slides in as a row at `index` (default the end); rows below move down.",
        obj(["item"], item=ROW, index=INDEX),
        0.35,
        example={"at": 1, "target": "list", "action": "insert", "item": "GitHub", "index": 0},
        drives=("rows",),
    ),
    Action(
        "remove",
        "In place: the row at `index` (default the last) slides shut; rows below move up.",
        obj([], index=INDEX),
        0.35,
        example={"at": 1, "target": "list", "action": "remove", "index": 0},
        drives=("rows",),
    ),
    Action(
        "tick",
        "In place: checks row `index` (default the first unchecked) of a checklist, or"
        " switches a connector row on; `done: false` unchecks.",
        obj([], index=INDEX, done=BOOL),
        0.25,
        example={"at": 1, "target": "todo", "action": "tick", "index": 0},
        drives=("checks",),
    ),
    Action(
        "show-tooltip",
        "Enter: a tooltip rises in beside its target, optionally with new `text`.",
        obj([], text=STR),
        0.2,
        enter=True,
        example={"at": 1, "target": "tip", "action": "show-tooltip"},
        drives=("opacity", "position"),
    ),
]

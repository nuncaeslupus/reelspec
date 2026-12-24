"""In-place actions (drawn by `runtime/actions/inplace.js`): UI that changes instead of
cutting (R19 r4).

`set` replaces props at its start: the target's fields given beside `action`
(`text: Saved`), or under `props` (also for a field named like an entry key, such as
`at`); its `animate` keys (`opacity`, `rotate`, `fill`, ...) also apply as `animate` at its
end, with no tween (R25), and need not be fields of the target; `insert` and `remove`
slide list rows open or shut over dur; `tick` checks a checklist row (or switches a
connector row) with a drawn check; `show-tooltip` brings a tooltip in.
"""

from reelspec.actions import Action
from reelspec.templates import BOOL, STR, Json, obj

INDEX: Json = {"type": "integer", "minimum": 0}
ROW: Json = {"anyOf": [STR, {"type": "object"}]}
ENTRY_KEYS = ("at", "target", "action", "dur", "ease", "repeat", "props")  # no `set` field


def set_props(entry: Json) -> Json:
    """What a `set` entry sets: its fields beside `action`, then `props` over them."""
    props: Json = entry.get("props", {})
    # on a list of targets, `stagger` is the wait between them
    own = (*ENTRY_KEYS, "stagger") if isinstance(entry.get("target"), list) else ENTRY_KEYS
    return {k: v for k, v in entry.items() if k not in own} | props


INPLACE_ACTIONS: list[Action] = [
    Action(
        "set",
        "In place: from its start, the target's fields given here replace its own:"
        " `text: Saved` beside `action`, or `props: {text: Saved}`; `animate` keys"
        " (`opacity: 0.5`, `fill: accent`, ...) apply with no tween.",
        {  # open: the target's own fields, checked against its schema by the canvas checks
            "type": "object",
            "properties": {"props": {"type": "object", "minProperties": 1}},
            "additionalProperties": True,
        },
        0.0,
        ease="linear",
        example={"at": 1, "target": "save", "action": "set", "text": "Saved"},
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

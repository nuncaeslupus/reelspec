"""Cursor actions (drawn by `runtime/actions/cursor.js`) on the `cursor` element.

The cursor is "at" its own `target`, then at each `move`'s `to` (an element id, a field
pointer, [x, y] or [x, y, w, h]). `hover`, `click` and `tap` act on what it is at; a click
or tap makes that the clicked field, which a `type` on the cursor fills. `type` on a
`composer` fills it directly; `scroll` on a card, modal or popup scrolls its content (on
the cursor: the panel it is at). Paths are eased and drawn from t alone.
"""

from reelspec.actions import Action
from reelspec.templates import NUM, POS, STR, TARGET, XY, obj


def _example(action: str, **params: object) -> dict[str, object]:
    return {"at": 1, "target": "ptr", "action": action, **params}


CURSOR_ACTIONS: list[Action] = [
    Action(
        "move",
        "Cursor: glides on a slight arc to the centre of `to` (an element id, a field pointer,"
        " [x, y] or [x, y, w, h]).",
        obj(["to"], to=TARGET),
        0.8,
        ease="in-out",
        example=_example("move", to="send"),
        targets=("to",),
        drives=("position",),
    ),
    Action(
        "hover",
        "Cursor: the element it is at lifts slightly, then settles.",
        obj([]),
        0.6,
        ease="linear",
        example=_example("hover"),
        drives=("hover",),
    ),
    Action(
        "click",
        "Cursor: presses (0.12 s) on what it is at, which becomes the clicked field.",
        obj([]),
        0.12,
        ease="linear",
        example=_example("click"),
        drives=("press",),
    ),
    Action(
        "tap",
        "Cursor: a touch press with a ripple on what it is at, which becomes the clicked field.",
        obj([]),
        0.3,
        ease="linear",
        example=_example("tap"),
        drives=("press",),
    ),
    Action(
        "swipe",
        "Cursor: pressed, it drags `by` [dx, dy] px.",
        obj(["by"], by=XY),
        0.5,
        ease="in-out",
        example=_example("swipe", by=[-300, 0]),
        drives=("position", "press"),
    ),
    Action(
        "type",
        "Types `text` into the target (a composer) or, on a cursor, into the last clicked"
        " field; with `cps` and no `dur`, at `cps` characters per second.",
        obj(["text"], text=STR, cps=POS),
        1.0,
        ease="linear",
        example=_example("type", text="Add my GitHub", cps=14),
        drives=("text",),
    ),
    Action(
        "scroll",
        "Scrolls a card, modal or popup's content `by` px (down if positive); on a cursor, the"
        " panel it is at.",
        obj(["by"], by=NUM),
        0.6,
        ease="in-out",
        example=_example("scroll", by=200),
        drives=("scroll",),
    ),
]

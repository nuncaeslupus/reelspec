"""AI and data actions (drawn by `runtime/actions/ai.js`).

`stream` shows an agent message's text at `cps` characters a second; without `dur` it
lasts the characters / cps (filled in by `stream_durs` during resolve). `send` turns a
composer's text into a bubble above it. `count` rolls a counter and `grow` fills a bar to
`to`; with `axis` or `origin`, a `[w, h]` `to`, or on any other element (shape, svg, image,
card), `grow` resizes the box instead (R25), holding the `origin` side still.
"""

from typing import Any

from reelspec.actions import Action
from reelspec.elements import elements_of, timelines_of
from reelspec.templates import NUM, POS, STR, Json, obj

SIZE: Json = {"type": "array", "items": POS, "minItems": 2, "maxItems": 2}

CPS = 30.0  # default characters a second

AI_ACTIONS: list[Action] = [
    Action(
        "stream",
        "In place: the message's `text` (default its own) appears at `cps` characters a"
        f" second (default {CPS:g}); `dur` defaults to the characters / cps.",
        obj([], text=STR, cps=POS),
        1.0,
        enter=True,
        ease="linear",
        example={"at": 0.5, "target": "reply", "action": "stream", "cps": 40},
        drives=("text",),
    ),
    Action(
        "send",
        "In place: a composer's text rises into a bubble above it and the input clears.",
        obj([]),
        0.45,
        example={"at": 1, "target": "ask", "action": "send"},
        drives=("text",),
    ),
    Action(
        "count",
        "Data: a counter rolls from `from` (default its value) to `to`.",
        obj(["to"], to=NUM, **{"from": NUM}),
        1.2,
        example={"at": 0.5, "target": "stars", "action": "count", "to": 4200},
        drives=("value",),
    ),
    Action(
        "grow",
        "Data: a bar fills from `from` (default its value) to `to`. Box: the target's box"
        " grows along `axis` (x, y or both, the default) to `to` px (`[w, h]` for both),"
        " holding its `origin` side (left, right, top, bottom; default center) still.",
        obj(
            ["to"],
            to={"anyOf": [NUM, SIZE]},
            axis={"enum": ["x", "y", "both"]},
            origin={"enum": ["left", "right", "top", "bottom", "center"]},
            **{"from": NUM},
        ),
        0.8,
        example={"at": 0.5, "target": "coverage", "action": "grow", "to": 90},
        drives=("value", "size"),
    ),
]


def stream_durs(board: Json) -> None:
    """Fill each `stream` entry's missing `dur` with its characters / cps. Changes `board`
    in place (resolve's own copy)."""
    for scene in board["scenes"]:
        texts: dict[Any, Any] = {e.get("id"): e.get("text") for _, e in elements_of(scene)}
        for _, entries in timelines_of(scene):
            for entry in entries:
                if entry["action"] != "stream" or "dur" in entry:
                    continue
                target = entry["target"]  # a list streams for as long as its longest text
                own = [texts.get(t) for t in (target if isinstance(target, list) else [target])]
                said = [entry["text"]] if "text" in entry else own
                if lengths := [len(text) for text in said if isinstance(text, str)]:
                    entry["dur"] = max(lengths) / float(entry.get("cps", CPS))

"""The `run`, `sessions` and `edit-list` elements (issue #166), drawn by
`runtime/elements/run.js`, `sessions.js` and `editlist.js`.

An agent run as a line from a start square (`from`) to a goal (`to`) with its tool calls as
`stops` on it. The element times itself from `start`: the head moves between nodes at
`speed` px/s, waits each stop's `beat`, and the stop's `outcome` decides what follows
(`allow`/`pass` go on; `ask` shows an allow/deny prompt with `choice` lit; `block`, `ask`
denied or `fail` with no `reroute` end the run there; `fail` with a `reroute` backs up to the
previous node and comes back through the reroute's points, then passes). A stop's `detour`
leaves it through named waypoints and returns. `ends` are ghosted alternative endings fanning
out from the start. The page reports the run's end as scene animation, so a scene with no
`dur` lasts until the run is over.

`sessions` is a grid of parallel sessions (or PRs): `slots` (a count, or the first labels),
each with a status that `events` ({at, slot, status, label}) change over time; an event
with a `label` reuses the slot for the next session. It also times itself, to its last
event.

`edit-list` shows the lines of a file edited over time: `edits` ({at, line, op, text})
strike a line, remove it (the list closes up), reword it or add one after it. It times
itself, to its last edit.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import ID_PATTERN, POS, STR, XY, Json, obj

STATUSES = ["idle", "running", "done", "merged", "failed", "sent-back"]

POINTS: Json = {"type": "array", "items": XY, "description": "Bend points [x, y] in px."}
BEAT: Json = {"type": "number", "minimum": 0}
WAYPOINT = obj(["at"], at=XY, label=STR, icon=STR, beat=BEAT)
STOP = obj(
    [],
    id={**STR, "pattern": ID_PATTERN},
    at=XY,
    label=STR,
    icon=STR,
    outcome={"enum": ["none", "allow", "ask", "block", "pass", "fail"]},
    choice={"enum": ["allow", "deny"]},
    prompt=STR,
    beat=BEAT,
    via=POINTS,
    reroute=POINTS,
    detour={"type": "array", "items": WAYPOINT, "minItems": 1},
)
END = obj(["at"], at=XY, label=STR, via=POINTS)

RUN_ELEMENTS: list[Element] = [
    Element(
        "run",
        "An agent run: a line from `from` [x, y] to `to` that grows from `start` s at `speed`"
        " px/s, pausing at each of `stops` ({at, label, icon, outcome: none, allow, ask, block,"
        " pass or fail, choice: allow or deny for ask, prompt, beat s, via, reroute: points"
        " back to the stop after a fail, detour: [{at, label, icon}] visited and left});"
        " `ends` [{at, label}] are ghosted alternative endings, `label` names the start and"
        " `goal` the end, `route` straight or elbow, `color`, `accent`. It times itself.",
        obj(
            ["from", "to"],
            **{"from": XY, "to": XY},
            stops={"type": "array", "items": STOP},
            ends={"type": "array", "items": END},
            via=POINTS,
            route={"enum": ["straight", "elbow"]},
            start={"type": "number", "minimum": 0},
            speed=POS,
            label=STR,
            goal=STR,
            color=STR,
            accent=STR,
        ),
        COMMON,
        example={
            "type": "run",
            "from": [120, 360],
            "to": [1160, 360],
            "stops": [{"label": "Read", "icon": "file", "outcome": "allow"}],
            "goal": "Done",
        },
    ),
    Element(
        "sessions",
        "A grid of parallel sessions or PRs: `slots` (a count, or the first labels), `cols`,"
        " `gap`; `events` [{at, slot (0-based), status: idle, running, done, merged, failed"
        " or sent-back, label}] set each slot's status from `at` s (a `label` reuses the slot"
        " for the next session); `running` shows a moving bar. It times itself.",
        obj(
            [],
            slots={
                "anyOf": [
                    {"type": "integer", "minimum": 1},
                    {"type": "array", "items": STR, "minItems": 1},
                ]
            },
            cols={"type": "integer", "minimum": 1},
            gap={"type": "number", "minimum": 0},
            events={
                "type": "array",
                "items": obj(
                    ["at", "slot"],
                    at={"type": "number", "minimum": 0},
                    slot={"type": "integer", "minimum": 0},
                    status={"enum": STATUSES},
                    label=STR,
                ),
            },
        ),
        COMMON,
        size=(640, 280),
        example={
            "type": "sessions",
            "slots": ["#12", "#13", "#14"],
            "events": [{"at": 0.5, "slot": 0, "status": "running"}],
        },
    ),
    Element(
        "edit-list",
        "The lines of a file edited over time, as a diff: `lines`, `title`, `size` px;"
        " `edits` [{at, line (0-based), op: strike, remove (the list closes up), reword"
        " (`text` replaces it) or add (`text` after `line`, -1 for the top)}]. It times itself.",
        obj(
            ["lines"],
            lines={"type": "array", "items": STR},
            title=STR,
            size=POS,
            edits={
                "type": "array",
                "items": obj(
                    ["at", "line", "op"],
                    at={"type": "number", "minimum": 0},
                    line={"type": "integer", "minimum": -1},
                    op={"enum": ["strike", "remove", "reword", "add"]},
                    text=STR,
                ),
            },
        ),
        COMMON,
        size=(560, 300),
        example={
            "type": "edit-list",
            "lines": ["Use tabs", "Run tests"],
            "edits": [{"at": 1, "line": 0, "op": "reword", "text": "Use spaces"}],
        },
    ),
]

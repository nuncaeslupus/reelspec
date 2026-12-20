"""The `run` element (issue #166), drawn by `runtime/elements/run.js`.

An agent run as a line from a start square (`from`) to a goal (`to`) with its tool calls as
`stops` on it. The element times itself from `start`: the head moves between nodes at
`speed` px/s, waits each stop's `beat`, and the stop's `outcome` decides what follows
(`allow`/`pass` go on; `ask` shows an allow/deny prompt with `choice` lit; `block`, `ask`
denied or `fail` with no `reroute` end the run there; `fail` with a `reroute` backs up to the
previous node and comes back through the reroute's points, then passes). A stop's `detour`
leaves it through named waypoints and returns. `ends` are ghosted alternative endings fanning
out from the start. The page reports the run's end as scene animation, so a scene with no
`dur` lasts until the run is over.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import ID_PATTERN, POS, STR, XY, Json, obj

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
]

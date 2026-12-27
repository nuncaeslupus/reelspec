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

import itertools
import math
from typing import Any

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import ICON, ID_PATTERN, POS, STR, XY, Json, obj

STATUSES = ["idle", "running", "done", "merged", "failed", "sent-back"]

POINTS: Json = {
    "type": "array",
    "items": XY,
    "minItems": 1,
    "description": "Bend points [x, y] in px.",
}
BEAT: Json = {"type": "number", "minimum": 0}
WAYPOINT = obj(["at"], at=XY, label=STR, icon=ICON, beat=BEAT)
STOP = obj(
    [],
    id={**STR, "pattern": ID_PATTERN},
    at=XY,
    label=STR,
    icon=ICON,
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

# Mirrors of the page's timing (run.js `script`, sessions.js and editlist.js `span`), so
# `check` without a page times a scene these elements drive; test_run.py holds them equal.
RUN_SPEED = 260.0
RUN_BEAT = {"none": 0.35, "allow": 0.8, "pass": 0.8, "ask": 1.6, "block": 1.0, "fail": 1.0}
EDIT_OP = {"strike": 0.4, "remove": 0.9, "reword": 0.9, "add": 0.5}
Point = tuple[float, float]


def _length(points: list[Point]) -> float:
    return sum(math.dist(a, b) for a, b in itertools.pairwise(points))


def _route(p: Point, q: Point, via: Any, kind: Any) -> list[Point]:
    if via:
        return [p, *((float(x), float(y)) for x, y in via), q]
    if kind == "elbow" and p[0] != q[0] and p[1] != q[1]:
        m = (p[0] + q[0]) / 2
        return [p, (m, p[1]), (m, q[1]), q]
    return [p, q]


def run_span(el: Json) -> float:
    """A `run`'s end in scene seconds, as the page's `script(el).end`."""
    a = (float(el["from"][0]), float(el["from"][1]))
    b = (float(el["to"][0]), float(el["to"][1]))
    stops = el.get("stops", [])
    n = len(stops) + 1
    nodes = [a]
    for i, s in enumerate(stops):
        k = (i + 1) / n
        at = s.get("at")
        nodes.append(
            (float(at[0]), float(at[1]))
            if at
            else (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        )
    nodes.append(b)
    speed = float(el.get("speed", RUN_SPEED))
    t = float(el.get("start", 0))
    for i, s in enumerate(stops):
        o = s.get("outcome", "none")
        leg = _route(nodes[i], nodes[i + 1], s.get("via"), el.get("route"))
        t += _length(leg) / speed
        t += float(s.get("beat", RUN_BEAT[o]))
        denied = o == "ask" and s.get("choice", "allow") == "deny"
        if o == "block" or denied or (o == "fail" and not s.get("reroute")):
            return t
        if o == "fail":
            back = _route(nodes[i], nodes[i + 1], s["reroute"], None)
            t += (_length(leg) + _length(back)) / speed + RUN_BEAT["pass"]
        here = nodes[i + 1]
        for w in s.get("detour", []):
            p = (float(w["at"][0]), float(w["at"][1]))
            t += math.dist(here, p) / speed + float(w.get("beat", 0.5))
            here = p
        if s.get("detour"):
            t += math.dist(here, nodes[i + 1]) / speed
    last = _route(nodes[-2], nodes[-1], el.get("via"), el.get("route"))
    return t + _length(last) / speed + 0.6


def self_span(el: Json) -> float:
    """Scene seconds an element that times itself runs for; 0 for any other element."""
    if el.get("type") == "run":
        return run_span(el)
    if el.get("type") == "sessions":
        return max((float(e["at"]) for e in el.get("events", [])), default=0.0) + 0.3
    if el.get("type") == "edit-list":
        ends = [float(e["at"]) + EDIT_OP.get(e["op"], 0.5) for e in el.get("edits", [])]
        return max(ends, default=0.0)
    if el.get("type") in ("diagram", "map"):  # its reveal (`dur` is set as it is drawn)
        night = el.get("_night", {"at": 0, "dur": 0})
        shown = float(el.get("start", 0)) + float(el.get("dur", 0))
        return max(shown, float(night["at"]) + float(night["dur"]))
    if el.get("type") == "light" and "to" in el:
        return float(el.get("start", 0) + el.get("dur", 3))
    if el.get("type") == "clock" and "to" in el:
        return float(el.get("start", 0) + el.get("dur", 2))
    if el.get("type") == "periods":
        grown = float(el.get("start", 0)) + float(el.get("dur", 1))
        return max(grown, float(el.get("highlight_at", 0)) + 0.4 if "highlight" in el else 0.0)
    if el.get("type") == "chart" and isinstance(el.get("highlight"), dict):  # bars picked in turn
        times = [v.get("at") for v in el["highlight"].values() if isinstance(v, dict)]
        return max((float(t) + 0.4 for t in times if t is not None), default=0.0)
    if el.get("type") == "countdown":
        return float(el.get("start", 0)) + float(el["dur"] if "dur" in el else el["from"])
    if el.get("type") == "frame-terminal" and "cps" in el:
        return terminal_span(el)
    return 0.0


def terminal_span(el: Json) -> float:
    """When a typed terminal's last line is there (frames.js `script`)."""
    t, before = float(el.get("start", 0)), None
    for line in el.get("lines", []):
        typed = line.startswith("$ ")
        if before is not None:
            t += 0.8 if typed else 0.4 if before else 0.12
        if typed:
            t += (len(line) - 2) / float(el["cps"])
        before = typed
    return t


def index_errors(el: Json) -> list[tuple[list[str | int], str]]:
    """(relative parts, message) for a `sessions` event naming no slot, or an `edit-list`
    edit naming no line: the page would drop it while the scene still waits for it."""
    out: list[tuple[list[str | int], str]] = []
    if el.get("type") == "sessions":
        slots = el.get("slots", 6)
        n = len(slots) if isinstance(slots, list) else int(slots)
        for k, e in enumerate(el.get("events", [])):
            if e["slot"] >= n:
                out.append((["events", k, "slot"], f"slot {e['slot']} is past the {n} slots"))
    if el.get("type") == "edit-list":
        n = len(el.get("lines", []))
        for k, e in enumerate(el.get("edits", [])):
            low = -1 if e["op"] == "add" else 0
            if not low <= e["line"] < n:
                out.append((["edits", k, "line"], f"line {e['line']} names none of the {n} lines"))
    return out

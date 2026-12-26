"""`diagram`: a drawspec diagram under a title, revealed node by node, then a camera tour.

The diagram (`spec` or `src`, `reveal` default `steps`, `order`) reveals over `dur` s (default
`REVEAL`) from 0.3 s; then the camera zooms to each node of `tour` in turn (`<id>#<node>`,
at `scale`, default 1.8) and back out to the whole canvas. A `tour` node the diagram lacks is
`E-DIAGRAM` at `tour/N` (`elements_diagram`).
"""

from reelspec.canvas_presets.build import Canvas
from reelspec.templates import STR, Json, Template, obj

REVEAL = 3.0  # s
REVEALS = ("all", "nodes", "edges", "steps")  # as `elements_diagram` (imports would cycle)
LOOK = ("spec", "src", "reveal", "order", "weight", "enter", "hand", "colors")
ZOOM, HOLD = 0.8, 0.9  # s a camera move, s it stays on a node


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    c.title(fields)
    top = 130 if "title" in fields else 40
    start, dur = 0.3, fields.get("dur", REVEAL)
    el: Json = {"type": "diagram", "at": [80, top, 1120, 690 - top], "reveal": "steps"}
    el |= {k: fields[k] for k in LOOK if k in fields}
    el |= {"_tour": fields["tour"]} if "tour" in fields else {}  # checked against the nodes
    did = c.add(
        "",
        el | {"start": start, "dur": dur},
        spec="/spec",
        src="/src",
        order="/order",
        colors="/colors",
        _tour="/tour",
    )
    t = start + dur + 0.4
    for node in fields.get("tour", []):
        c.enter(
            t, "camera", "zoom-to", to=f"{did}#{node}", scale=fields.get("scale", 1.8), dur=ZOOM
        )
        t += ZOOM + HOLD
    if fields.get("tour"):
        c.enter(t, "camera", "zoom-to", to=[640, 360], scale=1, dur=ZOOM)
    return c.done()


DIAGRAM = Template(
    "diagram",
    "A drawspec diagram (`spec` or `src`) under a `title`, revealed by `reveal` (default"
    " steps) in `order` over `dur` s, then a camera `tour` of its nodes at zoom `scale`;"
    " `weight: bold` thick lines and large text; `enter`, `hand` and `colors` as the element's.",
    0.3 + REVEAL + 0.4 + 2 * ZOOM + HOLD,  # the example: reveal, one node toured, back out
    obj(
        [],
        title=STR,
        spec={"type": "object"},
        src=STR,
        reveal={"enum": list(REVEALS)},
        order={"type": "array", "items": STR},
        weight={"enum": ["normal", "bold"]},
        enter={"enum": ["fade", "draw", "grow"]},
        hand={"type": ["boolean", "integer"]},
        colors={"type": "object", "additionalProperties": STR},
        dur={"type": "number", "minimum": 0},
        tour={"type": "array", "items": STR},
        scale={"type": "number", "exclusiveMinimum": 0},
    ),
    {
        "title": "How a job runs",
        "spec": {
            "kind": "flow",
            "nodes": [{"id": "api", "text": "API"}, {"id": "worker", "text": "Worker"}],
            "edges": [{"from": "api", "to": "worker"}],
        },
        "tour": ["worker"],
    },
    expand,
)

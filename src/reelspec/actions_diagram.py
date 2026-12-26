"""`become`: a `diagram` turns into another (drawn by `runtime/elements/diagram.js` and
`become.js`; the other drawing is made at resolve, `elements_diagram`)."""

from reelspec.actions import Action
from reelspec.templates import STR, obj

BECOME_ACTION = Action(
    "become",
    "A `diagram` turns into another, `spec` or `src` as its own: pieces of the same name slide"
    " to their new place, new ones come in and missing ones leave.",
    obj(
        [],
        spec={"type": "object", "description": "A drawspec document (kind, nodes, edges, ...)."},
        src=STR,
    ),
    1,
    ease="in-out",
    example={
        "at": 1.5,
        "target": "job",
        "action": "become",
        "spec": {
            "kind": "flow",
            "nodes": [{"id": "ask", "text": "Ask"}, {"id": "ship", "text": "Ship"}],
            "edges": [{"from": "ask", "to": "ship"}],
        },
    },
    drives=("diagram",),
)

"""Action registry: name -> docs line, params schema, default duration.

Actions are what a timeline entry does to its target. An element entry lists the actions
it accepts; `camera` actions target the scene's camera instead of an element. Entries
arrive with the runtime tasks that draw them (`runtime/actions/*.js`).
"""

from dataclasses import dataclass, field
from typing import Any

Json = dict[str, Any]


@dataclass(frozen=True)
class Action:
    name: str
    doc: str
    params: Json  # closed object schema of the params (beside at, target, action, dur, ease)
    dur: float  # default seconds when an entry gives no `dur`
    camera: bool = False  # targets `camera`, not an element
    example: Json = field(default_factory=dict)


ACTIONS: dict[str, Action] = {}

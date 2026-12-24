"""`boil`, on every element (drawn by `runtime/actions/boil.js`): it shakes between a few
slightly redrawn copies of itself, as a cartoon drawn by hand does."""

from typing import Any

from reelspec.actions import Action
from reelspec.templates import NUM, obj

BOIL = Action(
    "boil",
    "Shakes between `versions` redrawn copies (default 3), `rate` times a second (default 8),"
    " lines moved about `by` px (default 5). Lasts to the scene's end unless `dur`,"
    " or until another `boil` of the element starts.",
    obj(
        [],
        versions={"type": "integer", "minimum": 2, "maximum": 8},
        rate=NUM | {"minimum": 1, "maximum": 30},
        by=NUM | {"exclusiveMinimum": 0, "maximum": 40},
    ),
    0.1,  # what a scene must leave for it; without `dur` it goes on to the scene's end
    example={"at": 0, "target": "word", "action": "boil", "rate": 8},
    drives=("boil",),
    every=True,
)


def boils_on(scene: dict[str, Any]) -> bool:
    """The scene has a `boil` without `dur`: something in it moves to its end."""
    from reelspec.elements import timelines_of  # which imports the actions

    entries = [e for _, line in timelines_of(scene) for e in line]
    return any(e.get("action") == "boil" and e.get("dur") is None for e in entries)

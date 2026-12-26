"""`depth`: how far an element stands behind (or, below 0, in front of) the canvas, for the
camera (`runtime/canvas.js` `share`).

The camera's travel and zoom reach an element at depth d by the share 1 / (1 + d): all of
them at 0, half at 1, twice at -0.5. Nothing changes while the camera rests. What sits `in`
another element, or in a group or a container, is at the depth of what holds it.
"""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # these import the actions
    from reelspec.templates import Json

DEPTH: "Json" = {
    "type": "number",
    "minimum": -0.8,
    "maximum": 20,
    "description": "How far behind the canvas it stands, for the camera: 1 moves half as much,"
    " 3 a quarter; -0.5 is in front and moves twice as much (default 0).",
}
TRAVELS = ("zoom-to", "pan", "follow")
LINKS = {"connector": ("from", "to"), "modal": ("scope",)}  # beside the `targets` of its type
FREE = ("shine",)  # follows its target on the page, whatever its depth


def _holders(elements: "list[Json]") -> dict[str, str]:
    """Element id -> the id of what holds it."""
    held = {el["id"]: el["in"] for el in elements if "id" in el and "in" in el}
    for el in elements:
        if el["type"] == "group" and "id" in el:
            held |= {i: el["id"] for i in el.get("items", []) if isinstance(i, str)}
    return held


def depth_errors(scene: "Json") -> "list[tuple[list[str | int], str]]":
    """(path below the scene, why) for a `depth` on what another element holds or on what stays
    on the screen, and for what points at an element of another depth while the camera moves:
    the two would drift apart."""
    from reelspec.actions import ACTIONS
    from reelspec.elements import ELEMENTS, elements_of
    from reelspec.model import _pointer
    from reelspec.timing import targets_of

    placed = elements_of(scene)
    if not any(el.get("depth") for _, el in placed):
        return []
    held = _holders([el for _, el in placed])
    byid = {el["id"]: el for _, el in placed if "id" in el}
    out: list[tuple[list[str | int], str]] = []
    for parts, el in placed:
        up = el.get("in", held.get(el.get("id", "")))
        if el.get("depth") and up is not None:
            why = f"it is in {up!r}, so it moves with that; give the `depth` to {up!r}"
            out.append(([*parts, "depth"], why))
        elif el.get("depth") and el["type"] == "footnote":
            out.append(([*parts, "depth"], "a footnote stays on the screen; it has no `depth`"))

    def depth(ref: Any) -> float | None:
        """The depth of what `ref` names: an id, `<id>#<part>` or `<id>.<port>`."""
        if not isinstance(ref, str) or ref.startswith("box:"):
            return None
        if ref.startswith("/"):  # an element's own pointer, or one of its fields'
            for parts, el in placed:
                at = _pointer(parts)
                if ref == at or ref.startswith(at + "/"):
                    return own_depth(el)
            return None
        name = next((n for n in (ref, ref.split("#")[0], ref.rsplit(".", 1)[0]) if n in byid), None)
        if name is None:
            return None
        for _ in byid:  # up to what holds it all
            name = byid[name].get("in", held.get(name)) if name in byid and name in held else name
        return float(byid[name].get("depth", 0)) if name in byid else 0.0

    def own_depth(el: "Json") -> float:
        up = depth(el["id"]) if "id" in el else depth(el["in"]) if "in" in el else None
        return float(el.get("depth", 0)) if up is None else up

    timeline: list[tuple[list[str | int], Json]] = [
        ([base, "timeline", k], e)
        for base in ("canvas", "overlays")
        if isinstance(scene.get(base), dict)
        for k, e in enumerate(scene[base].get("timeline") or [])
    ]
    if not any(e["action"] in TRAVELS for _, e in timeline):
        return out
    apart = "{} is at another `depth`, so the camera takes the two apart; give both the same"
    for parts, el in placed:
        if el["type"] in FREE:
            continue
        own = own_depth(el)
        ends = LINKS.get(el["type"], ())
        for key in (*ends, *(ELEMENTS[el["type"]].targets if el["type"] in ELEMENTS else ())):
            other = depth(el.get(key))
            if other is not None and other != own:
                out.append(([*parts, key], apart.format(repr(el[key]))))
    for parts, e in timeline:
        known = [d for d in map(depth, targets_of(e)) if d is not None]
        keys = ("path",) if e["action"] == "along" else ()
        for key in (*keys, *(ACTIONS[e["action"]].targets if e["action"] in ACTIONS else ())):
            other = depth(e.get(key))
            if other is not None and any(d != other for d in known):
                out.append(([*parts, key], apart.format(repr(e[key]))))
    return out

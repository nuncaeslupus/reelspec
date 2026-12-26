"""Colour filters, blend modes and gradients (drawn by `runtime/actions/paints.js`).

`filter` and `blend` are fields of every canvas element; a gradient stands where a `shape` takes
its `fill` and a `text` its `color`. `animate` moves a `filter` and turns one gradient (or a
plain colour) into another. The contrast check (`runtime/reelspec.js` `inks`) reads a text and
what is under it as they look once filtered and blended, and a gradient where the text stands.
"""

import math
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # these import the actions
    from reelspec.templates import Json

_MANY = {"type": "number", "minimum": 0, "maximum": 10}
_FIELDS: "Json" = {
    "blur": {"type": "number", "minimum": 0, "maximum": 200, "description": "Px of blur."},
    "brightness": {**_MANY, "description": "1 as it is, 0 black, 2 twice as bright."},
    "contrast": {**_MANY, "description": "1 as it is, 0 flat grey."},
    "saturation": {**_MANY, "description": "1 as it is, 0 black and white."},
    "hue": {"type": "number", "description": "Degrees round the colour wheel."},
    "tint": {
        "type": "object",
        "additionalProperties": False,
        "required": ["color"],
        "properties": {
            "color": {"type": "string"},
            "amount": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "description": "In shades of one `color`: all of it at `amount` 1 (default), half at 0.5.",
    },
}
FILTER: "Json" = {
    "type": "object",
    "additionalProperties": False,
    "minProperties": 1,
    "properties": _FIELDS,
    "description": "How its colours look, and what it holds: `blur` px, `brightness`, `contrast`,"
    " `saturation`, `hue`, `tint`. `animate` moves it.",
}
_TINT_TO: "Json" = {k: v for k, v in _FIELDS["tint"].items() if k != "required"}
FILTER_TO: "Json" = {  # under `animate`: a tint it has already keeps its colour
    **FILTER,
    "properties": {**_FIELDS, "tint": {**_TINT_TO, "minProperties": 1}},
    "description": "Its `filter`, moved: the fields left out stay as they are.",
}
BLEND: "Json" = {
    "enum": [
        *("multiply", "screen", "overlay", "darken", "lighten", "color-dodge", "color-burn"),
        *("hard-light", "soft-light", "difference", "exclusion"),
        *("hue", "saturation", "color", "luminosity"),
    ],
    "description": "How its colours mix with what is behind it on the canvas (in a group or"
    " another element: with what that holds). `multiply` darkens, `screen` lightens.",
}
GRADIENT: "Json" = {
    "type": "object",
    "additionalProperties": False,
    "required": ["gradient"],
    "properties": {
        "gradient": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 8},
        "angle": {
            "type": "number",
            "description": "Its way in degrees: 0 to the right (default), 90 down.",
        },
    },
}
PAINT: "Json" = {
    "anyOf": [{"type": "string"}, GRADIENT],
    "description": "A colour, or `{gradient: [colours], angle}` (0 to the right, 90 down).",
}
TAKES = {"fill": "shape", "color": "text"}  # field -> the element whose field may be a gradient


def paint_errors(scene: "Json") -> "list[tuple[list[str | int], str]]":
    """(path below the scene, why) for a `blend` in the overlays of a template scene, for a
    gradient that a timeline gives to what cannot draw one, and for one that a shape without a
    fill gets."""
    from reelspec.canvas import resolve_at
    from reelspec.elements import elements_of
    from reelspec.timing import targets_of

    placed = elements_of(scene)
    out: list[tuple[list[str | int], str]] = [
        ([*parts, "blend"], "an overlay is not drawn on the scene under it, so it cannot `blend`")
        for parts, el in placed
        if "blend" in el and parts[0] == "overlays"
    ]
    types = {el["id"]: el["type"] for _, el in placed if "id" in el}
    tinted = {el["id"]: 0.0 for _, el in placed if "id" in el and "tint" in el.get("filter", {})}
    entries = [
        ([base, "timeline", k], entry, start)
        for base in ("canvas", "overlays")
        if isinstance(held := scene.get(base), dict) and isinstance(held.get("timeline"), list)
        for k, (entry, (start, _)) in enumerate(
            zip(held["timeline"], resolve_at(held["timeline"]), strict=True)
        )
    ]
    for _, entry, start in entries:  # target -> when it first has a tint with a colour
        if any("color" in _tint(fields) for _, fields in _given(entry)):
            for n, t in enumerate(map(str, targets_of(entry))):
                at = start + entry.get("stagger", 0) * n
                tinted[t] = min(at, tinted.get(t, at))
    out += _outlined(placed, entries)
    for spot, entry, start in entries:
        tint = _tint(entry["to"]) if entry["action"] == "animate" else {}
        if tint and "color" not in tint:
            late = [
                t
                for n, t in enumerate(targets_of(entry))
                if tinted.get(str(t), math.inf) > start + entry.get("stagger", 0) * n
            ]
            if late:
                why = f"{late[0]!r} has no `tint` yet; give this one its `color`"
                out.append(([*spot, "to", "filter", "tint"], why))
        for path, fields in _given(entry):
            for key, kind in TAKES.items():
                if not isinstance(fields.get(key), dict):
                    continue
                wrong = [t for t in targets_of(entry) if types.get(str(t)) != kind]
                if wrong:
                    why = f"{wrong[0]!r} takes one colour; a gradient `{key}` is of a `{kind}`"
                    out.append(([*spot, *path, key], why))
    return out


def _given(entry: "Json") -> "list[tuple[list[str], Json]]":
    """The element fields that a timeline entry gives, and where: under `animate`'s `to`, and
    beside a `set` or in its `props` (these are checked later: they may be anything)."""
    found = {"animate": [["to"]], "set": [[], ["props"]]}.get(entry["action"], [])
    given = [(path, entry.get(path[0]) if path else entry) for path in found]
    return [(path, fields) for path, fields in given if isinstance(fields, dict)]


def _tint(fields: "Json") -> "Json":
    own = fields.get("filter")
    tint = own.get("tint") if isinstance(own, dict) else None
    return tint if isinstance(tint, dict) else {}


def _outlined(placed: Any, entries: Any) -> "list[tuple[list[str | int], str]]":
    """A gradient text cannot have an `outline`: its line would cover the letters."""
    from reelspec.timing import targets_of

    why = "a text in a gradient cannot have an `outline`: it would cover the letters"
    out: list[tuple[list[str | int], str]] = []
    for parts, el in placed:
        if el["type"] != "text":
            continue
        mine = [(spot, e) for spot, e, _ in entries if el.get("id") in map(str, targets_of(e))]
        given = [(parts, el)] + [
            ([*spot, *path], fields) for spot, e in mine for path, fields in _given(e)
        ]
        ramps = [p for p, f in given if isinstance(f.get("color"), dict)]
        lines = [p for p, f in given if f.get("outline")]
        if ramps and lines:
            out.append(([*lines[0], "outline"], why))
    return out

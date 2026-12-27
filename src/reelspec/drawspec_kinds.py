"""What drawspec can draw, for `find` and `describe`: each of its kinds with what it is for, its
fields and an example, read from the installed drawspec (none when it isn't there)."""

import functools
from collections.abc import Mapping
from typing import Any

from reelspec.templates import Json

# fields of any drawing, or that a board gives in another way
ANY = {"$schema", "version", "kind", "title", "description", "caption", "width", "height"}
ANY |= {"height_binding", "sketch", "theme"}
ENUM_MAX = 8


@functools.cache
def kinds() -> dict[str, tuple[str, Json]]:
    """Each kind of drawing with what it is for and an example `spec`."""
    try:
        from drawspec.examples import EXAMPLES, PURPOSE
    except ImportError:
        return {}
    return {
        name: (f"A `diagram` that drawspec draws: {use}.", example_of(EXAMPLES[name]))
        for name, use in PURPOSE.items()
        if name in EXAMPLES
    }


def example_of(document: Mapping[str, Any]) -> Json:
    return {"type": "diagram", "spec": {k: v for k, v in document.items() if k != "version"}}


def fields(kind: str) -> list[tuple[str, str]]:
    """The fields of a kind's `spec`, each with what it takes in a few letters."""
    from drawspec.schema import build_schema

    schema = build_schema()
    defs = schema.get("$defs", {})
    whole: Json = next((o for o in schema.get("oneOf", []) if o.get("title") == kind), {})
    must = whole.get("required", [])
    known = [(n, v) for n, v in whole.get("properties", {}).items() if n not in ANY]
    known.sort(key=lambda pair: pair[0] not in must)
    return [(n, _short(v, defs) + (" (required)" if n in must else "")) for n, v in known]


def _short(said: Any, defs: Json, inside: bool = False) -> str:
    if "$ref" in said:
        said = defs.get(said["$ref"].rpartition("/")[2], {})
    if "enum" in said:
        shown = [str(v) for v in said["enum"]]
        return "|".join(shown[:ENUM_MAX]) + ("|..." if len(shown) > ENUM_MAX else "")
    if said.get("type") == "array":
        return f"[{_short(said.get('items', {}), defs, inside)}]"
    if said.get("type") == "object" or "properties" in said:
        if inside:
            return "{...}"
        must = said.get("required", [])
        parts = []
        for name, value in said.get("properties", {}).items():
            told = _short(value, defs, True)
            plain = told in ("string", "any")
            parts.append(name + ("" if name in must else "?") + ("" if plain else f": {told}"))
        return "{" + ", ".join(parts) + "}"
    kind = said.get("type", "any")
    return "|".join(kind) if isinstance(kind, list) else str(kind)

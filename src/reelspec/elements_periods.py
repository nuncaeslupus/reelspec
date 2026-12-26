"""The `periods` element: a strip cut into named stretches (the hours of a day, the phases of a
year), drawn as SVG by `runtime/elements/periods.js`. Each item ends at its `to` and begins where
the one before ends, the first at `from`; two items with the same `text` get the same colour.
`<id>#<index>` is a stretch, for a label, an arrow or the camera (`targets`)."""

from typing import Any

from reelspec.elements import Element, Parts, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import EASE, NUM, POS, STR, Json, obj

SECONDS: Json = {"type": "number", "minimum": 0}
INDEX: Json = {"type": "integer", "minimum": 0}

PERIODS = Element(
    "periods",
    "A strip of named stretches, such as the hours of a day or the phases of a year: `items`"
    " [{to, text, color}], each from the one before (the first from `from`, 0) to its `to`,"
    " with the limits written below, as `unit` says (h). Same `text`, same colour. The strip"
    " grows over `dur` s from `start`; `highlight`, an index or a list, dims the others from"
    " second `highlight_at` on. `<id>#<index>` is a stretch, for a callout or an arrow;"
    " `text_size` its texts' px (28).",
    obj(
        ["items"],
        items={
            "type": "array",
            "items": obj(["to", "text"], to=NUM, text=STR, color=STR),
            "minItems": 1,
        },
        unit=STR,
        highlight={"anyOf": [INDEX, {"type": "array", "items": INDEX, "minItems": 1}]},
        highlight_at=SECONDS,
        text_size=POS,
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
        **{"from": NUM},
    ),
    COMMON,
    (900, 170),
    {
        "type": "periods",
        "unit": "h",
        "items": [
            {"to": 8, "text": "Night"},
            {"to": 18, "text": "Day"},
            {"to": 22, "text": "Peak", "color": "#e5484d"},
            {"to": 24, "text": "Night"},
        ],
        "highlight": 2,
        "highlight_at": 2,
    },
)
PERIODS_ELEMENTS = [PERIODS]


def _picked(el: Json) -> list[int]:
    mark = el.get("highlight", [])
    return mark if isinstance(mark, list) else [mark]


def targets(scene: Json) -> dict[str, str]:
    """`<periods id>#<index>` -> `chart`, a place to point at."""
    return {
        f"{el['id']}#{i}": "chart"
        for _, el in elements_of(scene)
        if el.get("type") == "periods" and "id" in el
        for i in range(len(el["items"]))
    }


def misfit(el: Json) -> tuple[Parts, str]:
    """(field, why) a `periods` cannot be drawn."""
    before: Any = el.get("from", 0)
    for i, item in enumerate(el["items"]):
        if item["to"] <= before:
            return ["items", i, "to"], f"each stretch ends after the one before: more than {before}"
        before = item["to"]
    many = len(el["items"])
    if any(i >= many for i in _picked(el)):
        return ["highlight"], f"there are {many} items, 0 to {many - 1}"
    return [], ""

"""`mask`, a field of every canvas element: it shows only inside a shape or a text (drawn by
`runtime/actions/cutout.js`).

`misfit` is what the schema cannot say; `MASK_TO` are the fields that `animate` moves, under
its `to.mask`. `checks/cutout.py` reports a mask that hides all of its element.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from reelspec.elements_basic import FONT_ROLES, FREE, WEIGHT
from reelspec.templates import BOOL, NUM, POS, STR, Json, obj

if TYPE_CHECKING:
    from reelspec.model import Finding

KINDS = ["rect", "ellipse", "circle", "polygon", "star", "path"]
# the fields that only some kinds have
KIND_FIELDS = {
    "radius": ("rect",),
    "sides": ("polygon",),
    "points": ("star",),
    "inner": ("star",),
    "path": ("path",),
}
TEXT_FIELDS = ("font", "weight", "size", "spacing")
SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
COORD: Json = {"anyOf": [NUM, {"type": "string", "pattern": r"^-?\d+(\.\d+)?%$"}]}

MASK_TO: Json = {
    "at": {
        "type": "array",
        "items": COORD,
        "minItems": 4,
        "maxItems": 4,
        "description": "[x, y, w, h] in the element, px or %; the whole element when left out.",
    },
    "scale": {**POS, "description": "Around its `origin`; many times over, it opens up whole."},
    "rotate": {**NUM, "description": "Degrees, around its `origin`."},
    "origin": {
        "type": "array",
        "items": SHARE,
        "minItems": 2,
        "maxItems": 2,
        "description": "[x, y] in parts of its box; the middle when left out.",
    },
    "soft": {"type": "number", "minimum": 0, "description": "Px of blur at its edge."},
}
MASK: Json = {
    "description": "Shows the element only inside a shape (`star`, or `{kind: star}` with its"
    " fields) or a text (`{text: SEA}`, as large as fits); `invert` shows it outside instead.",
    "anyOf": [
        {"enum": [k for k in KINDS if k != "path"]},
        {
            **obj(
                [],
                kind={"enum": KINDS},
                text={**STR, "minLength": 1},
                font=FONT_ROLES,
                weight=WEIGHT,
                size=POS,
                spacing=NUM,
                radius={"type": "number", "minimum": 0},
                **{k: FREE[k] for k in ("sides", "points", "inner", "path")},
                invert=BOOL,
                **MASK_TO,
            ),
            "minProperties": 1,
        },
    ],
}


AROUND = ("glow", "spotlight")  # actions that draw around an element
NO_BOX = ("chart-ref", "connector", "flow", "group")  # drawn as, in or between other elements


def inside(el: Json) -> bool:
    """`el` has a mask, and shows inside it."""
    mask = el.get("mask")
    return mask is not None and not (isinstance(mask, dict) and mask.get("invert"))


def no_box(board: Json) -> list[Finding]:
    """E-ELEMENT for a `mask` on an element with no box of its own."""
    from reelspec.elements import elements_of  # these import the actions, which import this
    from reelspec.model import Finding, _pointer

    return [
        Finding(
            _pointer(["scenes", i, *parts, "mask"]),
            "E-ELEMENT",
            "error",
            f"a `{el['type']}` takes no `mask`; give one to the elements it shows",
            scene=i,
        )
        for i, scene in enumerate(board["scenes"])
        for parts, el in elements_of(scene)
        if "mask" in el and el["type"] in NO_BOX
    ]


def misfit(el: Json) -> tuple[list[str], str]:
    """(field, why) the `mask` of `el` has a field that its shape or text does not take, or
    lacks one."""
    mask = el.get("mask")
    if not isinstance(mask, dict):
        return [], ""
    if "text" in mask:
        for key in ("kind", *KIND_FIELDS):
            if key in mask:
                return [key], f"a `mask` is a text or a shape; `{key}` is of a shape"
        return ([], "") if mask["text"].strip() else (["text"], "`text` has no letters")
    kind = mask.get("kind", "rect")
    for key in TEXT_FIELDS:
        if key in mask:
            return [key], f"`{key}` is for a `mask` with a `text`"
    for key, kinds in KIND_FIELDS.items():
        if key in mask and kind not in kinds:
            return [key], f"`{key}` is for `kind: {' or '.join(kinds)}`, not `{kind}`"
    if kind == "path" and "path" not in mask:
        return ["path"], "`kind: path` needs a `path`, SVG path data such as M0 0L10 5L0 10Z"
    return [], ""

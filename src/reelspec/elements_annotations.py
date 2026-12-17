"""Annotation elements (drawn by `runtime/elements/annotations.js`), usually overlays.

A target field (`target`, an arrow's `from` and `to`) names an element id, a field pointer
of the scene (`/title/text`; in a canvas, `/canvas/elements/<i>` or an overlay's pointer)
or a region `[x, y, w, h]` (`[x, y]` is a point) in design-space px. A targeted element is
placed on its target's box once the scene is built; without one it uses `at`. In a canvas
scene overlays move with the camera, except `footnote`, which stays in the safe area.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import NUM, POS, STR, Json, obj

TARGET: Json = {
    "description": "An element id, a field pointer such as /title/text, [x, y] or [x, y, w, h].",
    "anyOf": [STR, {"type": "array", "items": NUM, "minItems": 2, "maxItems": 4}],
}
SIDE: Json = {"enum": ["top", "bottom", "left", "right"]}
TEXTUAL = (*COMMON, "typewriter")
DRAWN = (*COMMON, "draw")


def _label(name: str, doc: str) -> Element:
    return Element(
        name,
        doc,
        obj(["text"], text=STR, target=TARGET, side=SIDE, color=STR),
        TEXTUAL,
        example={"type": name, "text": "Click here", "target": "/title/text", "side": "top"},
        targets=("target",),
    )


ANNOTATIONS: list[Element] = [
    Element(
        "arrow",
        "An arrow `from` one target `to` another (`kind`: straight, curved or hand-drawn).",
        obj(
            ["from", "to"],
            **{"from": TARGET, "to": TARGET},
            kind={"enum": ["straight", "curved", "hand"]},
            color=STR,
            width=POS,
        ),
        DRAWN,
        example={"type": "arrow", "from": [120, 600], "to": "/title/text", "kind": "curved"},
        targets=("from", "to"),
    ),
    _label("callout", "A label beside its target (`side`, default top), joined by a line."),
    _label("balloon", "A speech balloon beside its target (`side`), its tail pointing at it."),
    Element(
        "highlight",
        "Marks its target: `kind` box, circle, marker (translucent fill) or spotlight (dims"
        " the rest); `pad` px around it.",
        obj(
            [],
            target=TARGET,
            kind={"enum": ["box", "circle", "marker", "spotlight"]},
            color=STR,
            pad={"type": "number", "minimum": 0},
            width=POS,
        ),
        DRAWN,
        (200, 80),
        {"type": "highlight", "kind": "circle", "target": "/title/text"},
        ("target",),
    ),
    Element(
        "badge",
        "A small pill on a corner of its target (`corner`, default top-right).",
        obj(
            ["text"],
            text=STR,
            target=TARGET,
            corner={"enum": ["top-left", "top-right", "bottom-left", "bottom-right"]},
            color=STR,
        ),
        COMMON,
        example={"type": "badge", "text": "New", "target": "/title/text"},
        targets=("target",),
    ),
    Element(
        "footnote",
        "Small print at the bottom of the preset's safe area (or at `at`), fixed on screen.",
        obj(["text"], text=STR, align={"enum": ["left", "center", "right"]}, size=POS),
        TEXTUAL,
        example={"type": "footnote", "text": "Simulated, with sample data"},
    ),
    Element(
        "cursor",
        "A pointer, hand or touch cursor; its tip sits on `at` [x, y] or its target's centre.",
        obj([], kind={"enum": ["pointer", "hand", "touch"]}, target=TARGET),
        COMMON,
        (32, 32),
        {"type": "cursor", "kind": "pointer", "target": "/title/text"},
        ("target",),
    ),
]

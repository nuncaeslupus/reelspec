"""Elements from v0.2's deferred list (drawn by `runtime/elements/extra.js`).

`qr` draws its `text` as a QR code: the module matrix is computed here at resolve
(`segno`, `qr_matrices`) and put on the element as `_qr` (rows of `0`/`1`), so the page
only draws rects. `extension-popup` is a browser-toolbar popup with a pointer notch,
drawn from a browser skin (its content box holds elements placed `in` it, like a frame).
`sparkle` is a ring of 4-point stars around its target that `burst`s out; `model-badge` a
pill with a generic glyph and a model name; `sticker` a tilted, outlined label that
`stick`s on.
"""

from typing import TYPE_CHECKING

import segno

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import POS, STR, TARGET, Json, obj

if TYPE_CHECKING:
    from reelspec.model import Finding

ERROR_LEVELS: Json = {"enum": ["L", "M", "Q", "H"]}

EXTRA_ELEMENTS: list[Element] = [
    Element(
        "qr",
        "A QR code of `text` (error correction `error`, default M) in `color` on `bg`"
        " (default ink on white), with a quiet zone.",
        obj(["text"], text=STR, error=ERROR_LEVELS, color=STR, bg=STR),
        COMMON,
        (200, 200),
        {"type": "qr", "text": "https://example.com"},
    ),
    Element(
        "extension-popup",
        "A browser extension's popup under the toolbar: a pointer notch at `notch` px from"
        " its right edge, a header with `title`, and a content box; drawn from a browser"
        " `skin`.",
        obj([], title=STR, notch={"type": "number", "minimum": 0}),
        COMMON,
        (320, 360),
        {"type": "extension-popup", "skin": "chrome", "title": "Clipper"},
    ),
    Element(
        "sparkle",
        "A ring of `count` 4-point stars (default 6) around its `target` (or its box);"
        " `burst` flings them out and fades them.",
        obj(
            [],
            target=TARGET,
            count={"type": "integer", "minimum": 1, "maximum": 16},
            color=STR,
            size=POS,
        ),
        (*COMMON, "burst"),
        (160, 160),
        {"type": "sparkle", "count": 6},
        ("target",),
    ),
    Element(
        "model-badge",
        "A pill with a generic model glyph and the model's `name`, in `color` (default the"
        " accent).",
        obj(["name"], name=STR, color=STR),
        (*COMMON, "set"),
        (220, 48),
        {"type": "model-badge", "name": "Model 5"},
    ),
    Element(
        "sticker",
        "A label tilted `tilt` degrees (default -6) with a white outline and drop shadow;"
        " `stick` slaps it on.",
        obj(["text"], text=STR, tilt={"type": "number"}, color=STR),
        (*COMMON, "set", "stick"),
        (200, 72),
        {"type": "sticker", "text": "New!"},
    ),
]


def qr_matrices(board: Json) -> "list[Finding]":
    """Put `_qr` (the module rows, `0`/`1`) on every `qr` element. Changes `board` in
    place (resolve's own copy); E-QR-OVERFLOW for a `text` no QR code holds."""
    from reelspec.model import Finding, _pointer  # model imports the element registry

    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            if el.get("type") == "qr":
                try:
                    code = segno.make_qr(el["text"], error=el.get("error", "M"))
                except ValueError as exc:  # segno's DataOverflowError is a ValueError
                    ptr = _pointer(["scenes", i, *parts, "text"])
                    out.append(Finding(ptr, "E-QR-OVERFLOW", "error", str(exc), scene=i))
                    continue
                el["_qr"] = ["".join("1" if v else "0" for v in row) for row in code.matrix]
    return out

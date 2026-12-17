"""Basic canvas elements (drawn by `runtime/elements/basic.js`).

Colours take a theme token (`accent`, `ink`, `panel`, ...) or a CSS colour. File fields
(`src`) are assets: a path relative to the storyboard, inlined before `load`, or
`{html: ...}`.
"""

from reelspec.elements import Element
from reelspec.templates import ASSET, POS, STR, obj

ENTER_EXIT = tuple(
    f"{n}-{d}" for n in ("fade", "slide", "pop", "scale", "blur") for d in ("in", "out")
)
EMPHASIS = ("pulse", "wiggle", "glow", "spotlight")
COMMON: tuple[str, ...] = (*ENTER_EXIT, *EMPHASIS)
# Built-in stroke icons (24-unit grid); the page draws the same names.
ICONS = (
    "check", "x", "plus", "minus", "arrow-right", "arrow-left", "arrow-up", "arrow-down",
    "chevron-right", "search", "star", "heart", "user", "mail", "lock", "file", "folder",
    "play", "info", "alert", "link", "clock", "send",
)  # fmt: skip
FONT_ROLES = {"enum": ["heading", "body", "ui", "code"]}
ALIGN = {"enum": ["left", "center", "right"]}
WEIGHT = {"type": "integer", "minimum": 100, "maximum": 900}
RADIUS = {"type": "number", "minimum": 0}

BASIC_ELEMENTS: list[Element] = [
    Element(
        "text",
        "Text in a theme font role; wraps inside `at`'s width when given.",
        obj(
            ["text"],
            text=STR,
            size=POS,
            weight=WEIGHT,
            color=STR,
            font=FONT_ROLES,
            align=ALIGN,
        ),
        (*COMMON, "typewriter"),
        example={"type": "text", "text": "Ship it", "size": 40, "weight": 700},
    ),
    Element(
        "image",
        "A picture file, fitted to its box (`fit`: cover or contain).",
        obj(["src"], src=ASSET, fit={"enum": ["cover", "contain"]}, radius=RADIUS),
        COMMON,
        (320, 200),
        {"type": "image", "src": "shot.png", "radius": 12},
    ),
    Element(
        "svg",
        "An SVG file drawn inline, scaled to its box; `draw` traces its strokes.",
        obj(["src"], src=ASSET),
        (*COMMON, "draw"),
        (200, 200),
        {"type": "svg", "src": "diagram.svg"},
    ),
    Element(
        "html",
        "An HTML file or {html} snippet, clipped to its box.",
        obj(["src"], src=ASSET),
        COMMON,
        (320, 200),
        {"type": "html", "src": "card.html"},
    ),
    Element(
        "shape",
        "A rectangle or ellipse with a fill and an optional stroke.",
        obj(
            [],
            kind={"enum": ["rect", "ellipse"]},
            fill=STR,
            stroke=STR,
            width={"type": "number", "minimum": 0},
            radius=RADIUS,
        ),
        (*COMMON, "draw"),
        (160, 100),
        {"type": "shape", "kind": "rect", "fill": "accent", "radius": 16},
    ),
    Element(
        "icon",
        "A built-in stroke icon by `name`.",
        obj(["name"], name={"enum": list(ICONS)}, color=STR),
        (*COMMON, "draw"),
        (48, 48),
        {"type": "icon", "name": "check", "color": "accent2"},
    ),
    Element(
        "logo",
        "A logo: an image `src`, or a wordmark `text` after an optional letter `mark`.",
        obj([], src=ASSET, text=STR, mark=STR, color=STR),
        COMMON,
        (240, 64),
        {"type": "logo", "text": "reelspec", "mark": "r"},
    ),
    Element(
        "kbd",
        "Keyboard keys as keycaps, e.g. [Ctrl, K].",
        obj(["keys"], keys={"type": "array", "items": STR, "minItems": 1}, size=POS),
        COMMON,
        example={"type": "kbd", "keys": ["Ctrl", "K"]},
    ),
]

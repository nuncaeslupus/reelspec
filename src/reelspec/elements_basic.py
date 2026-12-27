"""Basic canvas elements (drawn by `runtime/elements/basic.js`).

Colours take a theme token (`accent`, `ink`, `panel`, ...) or a CSS colour. File fields
(`src`) are assets: a path relative to the storyboard, inlined before `load`, or
`{html: ...}`. Shapes and svg take stroke styles (R25): `dash: [on, off]`, `stroke`,
`stroke-width` and `fill: none`; a shape's `fill: shimmer` is a loading gradient whose phase
is a function of t.

Pictures (v0.7, R48): `image` and `video` take `fit`, `focal`, `kenburns` and `tint`
(`backgrounds.MEDIA_KNOBS`, drawn by `runtime/elements/media.js`); a `video`'s `src` is a
clip that resolve turns into frames (`media.resolve_media`), shown at
`floor((t - start) * speed * fps)` of the clip.
"""

from typing import Any

from reelspec.backgrounds import MEDIA_KNOBS
from reelspec.elements import Element
from reelspec.paints import PAINT
from reelspec.templates import ASSET, BOOL, ICON, NUM, POS, STR, obj
from reelspec.templates import ICONS as ICONS  # re-exported: defined beside the templates
from reelspec.textures import TEXTURE

ENTER_EXIT = tuple(
    f"{n}-{d}" for n in ("fade", "slide", "pop", "scale", "blur") for d in ("in", "out")
)
EMPHASIS = ("pulse", "wiggle", "glow", "spotlight")
# letter by letter (`actions_letters`), on text and maths
TEXT_EFFECTS = (
    *(
        f"{n}-{d}"
        for n in ("scatter", "explode", "scramble", "drop", "dust")
        for d in ("in", "out")
    ),
    "wave",
    "glitch",
)
COMMON: tuple[str, ...] = (*ENTER_EXIT, *EMPHASIS)
FONT_ROLES = {"enum": ["heading", "body", "ui", "code"]}
ALIGN = {"enum": ["left", "center", "right"]}
WEIGHT = {"type": "integer", "minimum": 100, "maximum": 900}
RADIUS = {"type": "number", "minimum": 0}
DASH = {"type": "array", "items": {**NUM, "minimum": 0}, "minItems": 2, "maxItems": 2}
STROKE = {"stroke": STR, "stroke-width": RADIUS, "dash": DASH}
GROW = (*COMMON, "grow")
PLACE: dict[str, Any] = {
    "oneOf": [
        {"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
        {"type": "number", "minimum": -720, "maximum": 720},
    ],
    "description": "A `line`'s end, [x, y] in parts of the box; an `arc`'s, degrees clockwise"
    " from the right.",
}
FREE: dict[str, Any] = {
    "sides": {"type": "integer", "minimum": 3, "maximum": 60},
    "points": {"type": "integer", "minimum": 3, "maximum": 60},
    "inner": {
        "type": "number",
        "minimum": 0.05,
        "maximum": 1,
        "description": "How far a star's inner corners stand from its middle; 1: as its points.",
    },
    "from": PLACE,
    "to": PLACE,
    "path": {"type": "string", "pattern": "^\\s*[Mm]", "description": "SVG path data."},
}
# the fields of `shape` that only some kinds have
KIND_FIELDS = {
    "sides": ("polygon",),
    "points": ("star",),
    "inner": ("star",),
    "from": ("line", "arc"),
    "to": ("line", "arc"),
    "path": ("path",),
}

TEXT_LOOK: dict[str, Any] = {
    "spacing": {"type": "number", "description": "Px added between letters; negative: closer."},
    "leading": {
        "type": "number",
        "minimum": 0.7,
        "maximum": 4,
        "description": "The height of a line, in the text's own size (default 1.25).",
    },
    "outline": {
        **obj(["width"], width=POS, color=STR),
        "description": "A line around the letters, `width` px outside them, in `color` (default"
        " the background's).",
    },
    "shadow": {
        "description": "true, or its `x`, `y` (0, 4) and `blur` (12) px and its `color`"
        " (black at 45%).",
        "anyOf": [
            {"type": "boolean"},
            obj([], x=NUM, y=NUM, blur={"type": "number", "minimum": 0}, color=STR),
        ],
    },
    "words": {
        "type": "object",
        "minProperties": 1,
        "description": "Words or phrases of the text, as written there, that look different.",
        "additionalProperties": {**obj([], color=STR, weight=WEIGHT), "minProperties": 1},
    },
}

BASIC_ELEMENTS: list[Element] = [
    Element(
        "text",
        "Text in a theme font role; wraps inside `at`'s width when given. `spacing` (px between"
        " letters), `leading` (line height, in sizes; 1.25), `outline`, `shadow`, and `words`"
        " with a `color` or `weight` of their own.",
        obj(
            ["text"],
            text=STR,
            size=POS,
            weight=WEIGHT,
            color=PAINT,
            font=FONT_ROLES,
            align=ALIGN,
            **TEXT_LOOK,
        ),
        (*COMMON, "typewriter", "set", *TEXT_EFFECTS),
        example={"type": "text", "text": "Ship it", "size": 40, "weight": 700},
    ),
    Element(
        "math",
        "Maths in the text's own font, in simple LaTeX (see `maths`): \\frac{1}{x+1}, x^2, a_n,"
        " \\sqrt{x}, \\sum_{n=1}^{\\infty}, \\le, \\pi, \\text{words}; brackets grow. `stroke`:"
        " its lines' width, of its `size` (default 48).",
        obj(
            ["text"],
            text=STR,
            size=POS,
            weight=WEIGHT,
            color=STR,
            font=FONT_ROLES,
            align=ALIGN,
            stroke={"type": "number", "minimum": 0.01, "maximum": 0.2},
        ),
        (*COMMON, "set", *TEXT_EFFECTS),
        example={"type": "math", "text": "\\frac{1}{2} + x^2", "size": 64},
    ),
    Element(
        "image",
        "A picture file, fitted to its box (`fit`: cover, contain or fill; `focal`,"
        " `kenburns`, `tint`).",
        obj(["src"], src=ASSET, radius=RADIUS, **MEDIA_KNOBS),
        GROW,
        (320, 200),
        {"type": "image", "src": "shot.png", "radius": 12},
    ),
    Element(
        "video",
        "A video clip's frame at t, no audio: `trim` [start, end] s, `speed`, `loop` (else"
        " held on the last frame); `fit`, `focal`, `kenburns`, `tint` as on `image`.",
        obj(
            ["src"],
            src=STR,
            trim={"type": "array", "items": {**NUM, "minimum": 0}, "minItems": 2, "maxItems": 2},
            speed=POS,
            loop={"type": "boolean"},
            radius=RADIUS,
            **MEDIA_KNOBS,
        ),
        GROW,
        (320, 180),
        {"type": "video", "src": "demo.mp4", "trim": [0, 4], "loop": True, "fit": "cover"},
    ),
    Element(
        "svg",
        "An SVG file drawn inline, scaled to its box; `draw` traces its strokes. `fill`,"
        " `stroke`, `stroke-width` and `dash` restyle every path in it;"
        " `colors: {'#cc3333': accent}` changes only those of its own colours.",
        obj(
            ["src"],
            src=ASSET,
            fill=STR,
            colors={
                "type": "object",
                "additionalProperties": STR,
                "minProperties": 1,
                "description": "Colours as the file writes them, and what each becomes.",
            },
            **STROKE,
        ),
        (*GROW, "draw"),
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
        "A rectangle, ellipse or free shape with a `fill` (default accent; `none`, or `shimmer`:"
        " a moving loading gradient) and an optional `stroke` (`stroke-width` or `width`, `dash`)."
        " `kind: polygon` (`sides`), `star` (`points`, `inner`) and `path` (your own SVG `path`)"
        " keep their proportions inside the box; `line` goes `from` a point `to` another, in parts"
        " of the box ([0, 0.5] to [1, 0.5]); `arc` from an angle to another (180 to 360; a `fill`"
        " makes it a slice)."
        " `hand: true`: one pen line by hand (default no fill, accent, 6 px; no `radius`; `seed`:"
        " another form);"
        " `texture` is what it is made of; `draw` draws it.",
        obj(
            [],
            kind={"enum": ["rect", "ellipse", "line", "arc", "polygon", "star", "path"]},
            **FREE,
            fill=PAINT,
            width={"type": "number", "minimum": 0},
            radius=RADIUS,
            hand=BOOL,
            seed={"type": "integer"},
            texture=TEXTURE,
            **STROKE,
        ),
        (*GROW, "draw", "set"),
        (160, 100),
        {"type": "shape", "kind": "rect", "fill": "accent", "radius": 16},
    ),
    Element(
        "icon",
        "A line icon by `name`: any of Lucide's 2,200 (`rocket`, `cloud-rain`; look one up with"
        " `reelspec find`); `width` px its lines (default 2 of its 24 units).",
        obj(["name"], name=ICON, color=STR, width=RADIUS),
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

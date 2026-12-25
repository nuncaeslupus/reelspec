"""Animated backgrounds: the `bg` object's types, knobs, schema, `describe` and size cost.

`bg` sits at board level (`defaults.bg`), on a scene, or on a canvas. It is a colour or
theme token as before, or `{type, colors?, speed?, seed?, motion?, src?, ...knobs}`; the
page (`runtime/backgrounds.js`) draws each type as a pure function of (t, seed). Every
motion is periodic, so a looping board's background loops too.

Knobs (v0.6, R38): `colors` take theme roles (`accent`), ramp steps (`primary.300`,
`secondary.N`, `neutral.N`) or CSS colours. Every type takes `GENERIC` (colour shift,
strength, grain, vignette, zoom); the placing knobs (`stops`, `angle`, `center`, `radius`,
`drift`) reach the types that list them in `uses`; a type may add its own (`own`). Unset
knobs leave a v0.5 type's frames unchanged.

Pictures (v0.7, R48): `image` and `video` take `MEDIA_KNOBS` (`fit`, `focal`, `kenburns`,
`tint`), as the `image` and `video` elements do; `video` also takes `trim`, `speed` and `loop`,
and its `src` becomes extracted frames (`media.resolve_media`). An image background with
none of the knobs keeps its v0.6 slow pan, zoom and `colors[0]` tint.

A background name (v0.6, R42) stands for its object wherever a `bg` or a theme's `background`
is a string: a project background part (`backgrounds/*.yaml`: a `bg` object plus `doc` and
`tags`), else a registered type, built-in or a plugin's (`{type: name}`). A plugin type draws
on the page through `reelspec.register.background(name, {init?, draw})`, as the built-ins do.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from jsonschema import Draft202012Validator

if TYPE_CHECKING:
    from reelspec.parts import Project

Json = dict[str, Any]
SPEEDS = ["slow", "medium", "fast"]
MOTIONS = ["auto", "none"]
KINDS = ["circle", "square", "triangle", "ring", "cross"]


def _num(lo: float, hi: float, default: Any, doc: str, kind: str = "number") -> Json:
    frag: Json = {"type": kind, "minimum": lo, "maximum": hi, "description": doc}
    return frag if default is None else {**frag, "default": default}


_COLOR = {
    "type": "string",
    "description": "A theme role (bg, accent, ...), a ramp step (primary.300, secondary.N,"
    " neutral.N) or a CSS colour.",
}
_UNIT = {"type": "number", "minimum": 0, "maximum": 1}
_POINT = {"type": "array", "items": _UNIT, "minItems": 2, "maxItems": 2}
_ZOOM = {"type": "number", "minimum": 1, "maximum": 3}
# what the page may write as a colour: a role or ramp step (`primary.300`), hex, or a CSS
# colour function of plain numbers; nothing that ends a declaration or loads a URL. Unanchored:
# Python matches it with re.fullmatch (`media.tint_checks`, which also names the colour); the
# schema anchors it ECMA-style, where `\Z` would be a literal Z.
TINT_COLOUR = (
    r"#[0-9a-fA-F]{3,8}"
    r"|(rgba?|hsla?|oklch|oklab)\([0-9.,%\s/]+\)"
    r"|[a-zA-Z][a-zA-Z0-9]*(\.[0-9]+)?"
)
MEDIA_KNOBS: Json = {
    "fit": {
        "enum": ["cover", "contain", "fill"],
        "description": "cover (default): fills the box, cropped; contain: whole, letterboxed;"
        " fill: stretched.",
    },
    "focal": {
        **_POINT,
        "description": "[x, y] 0-1: the point of the picture kept in view under cover"
        " (default centre).",
    },
    "kenburns": {
        "anyOf": [
            {"enum": ["in", "out", "left", "right"]},
            {
                "type": "object",
                "properties": {"from": _ZOOM, "to": _ZOOM, "pan": _POINT},
                "additionalProperties": False,
            },
        ],
        "description": "Slow zoom or pan eased over the time on screen: in, out, left, right,"
        " or {from, to, pan} (zoom 1-3 towards the point pan).",
    },
    "tint": {
        "type": "object",
        "required": ["color"],
        "properties": {
            "color": {
                "type": "string",
                "pattern": f"^({TINT_COLOUR})$",
                "description": "A role, ramp step (primary.300) or CSS colour.",
            },
            "alpha": {**_UNIT, "default": 0.3},
        },
        "additionalProperties": False,
        "description": "A colour laid over the picture at alpha.",
    },
}
COMMON: Json = {
    "colors": {
        "type": "array",
        "items": _COLOR,
        "minItems": 1,
        "maxItems": 6,
        "description": "Base first, then accents (gradient types: the stops in order);"
        " missing ones come from the theme.",
    },
    "speed": {
        "anyOf": [{"enum": SPEEDS}, {"type": "number", "exclusiveMinimum": 0}],
        "default": "slow",
        "description": "slow, medium, fast, or a multiplier (medium = 1).",
    },
    "seed": {"type": "integer", "default": 0, "description": "Another seed, another layout."},
    "motion": {"enum": MOTIONS, "default": "auto", "description": "none: one still frame."},
    "cycle": _num(
        0, 1, 0, "Colour shift: each colour drifts toward the next and back once a period."
    ),
    "intensity": _num(0, 1, 1, "Pattern strength over the base colour (0: base only)."),
    "grain": _num(0, 1, 0, "Film grain, the same on every frame."),
    "vignette": _num(0, 1, 0, "Darker edges."),
    "scale": _num(0.25, 4, 1, "Pattern size: above 1 zooms in, below 1 repeats it smaller."),
    "stops": {
        "type": "array",
        "items": _UNIT,
        "maxItems": 6,
        "description": "Positions 0-1 of the colours along the gradient (default: even).",
    },
    "angle": {"type": "number", "description": "Direction in degrees (default: from the seed)."},
    "center": {
        "type": "array",
        "items": _UNIT,
        "minItems": 2,
        "maxItems": 2,
        "description": "[x, y] as fractions of the frame.",
    },
    "radius": _num(0.05, 3, None, "Reach as a fraction of the half-diagonal."),
    "drift": _num(0, 1, 0, "How far the centre wanders on a closed path each period."),
}
GENERIC = ("colors", "speed", "seed", "motion", "cycle", "intensity", "grain", "vignette", "scale")
OWN: Json = {
    "src": {"type": "string", "description": "image: a picture path; video: a clip path."},
    "trim": {
        "type": "array",
        "items": {"type": "number", "minimum": 0},
        "minItems": 2,
        "maxItems": 2,
        "description": "video: [start, end] seconds of the clip.",
    },
    "loop": {"type": "boolean", "description": "video: start over at the end (else hold)."},
    **MEDIA_KNOBS,
    "repeat": _num(1, 8, 1, "conic: times the colours go round.", "integer"),
    "level": _num(0, 1, None, "How high the bands reach, as a share of the frame (0.42)."),
    "strength": _num(0, 1, 0, "Colour of the bands: 0 a tint of the ground, 1 the full colour."),
    "softness": _num(0, 1, None, "Width of the blend between the two colours."),
    "dot": {"enum": ["circle", "square", "line"], "default": "circle", "description": "Dot shape."},
    "lines": _num(3, 40, 12, "contours: number of levels.", "integer"),
    "width": _num(0.25, 4, 1, "contours: line width multiplier."),
    "count": _num(1, 64, None, "How many (rays: 16, shapes: 14).", "integer"),
    "kinds": {
        "type": "array",
        "items": {"enum": KINDS},
        "minItems": 1,
        "description": "shapes: which shapes float.",
    },
    "at": _num(0, 1, 0.5, "split: where the edge sits along the direction."),
}


@dataclass(frozen=True)
class Background:
    name: str
    cost: float  # extra GIF bytes per pixel-frame while it moves (measured below)
    doc: str
    example: Json
    uses: tuple[str, ...] = ()  # placing knobs from COMMON beyond GENERIC
    own: tuple[str, ...] = ()  # knobs from OWN
    defaults: Json = field(default_factory=dict)  # own defaults that differ per type


# `cost` measured 2026-12-17: a 6 s title scene at readme-gif (800 px, 15 fps, bayer dither),
# (bytes with the moving type - bytes without a bg) / (90 frames * 800 * 450). A moving
# gradient re-dithers the whole frame, so animated backgrounds cost 6-55x a still frame.
# The v0.6 types carry the cost of the v0.5 type they move most like (not yet measured).
BACKGROUNDS: dict[str, Background] = {
    b.name: b
    for b in [
        Background(
            "solid", 0.0, "One flat colour (colors[0]); never moves.", {"colors": ["#101522"]}
        ),
        Background(
            "gradient",
            0.16,
            "A soft two-tone linear gradient that slowly turns.",
            {},
            ("angle", "stops"),
        ),
        Background(
            "mesh", 0.46, "Large overlapping colour glows drifting like a mesh gradient.", {}
        ),
        Background("aurora", 0.15, "Soft curtains of light waving across the upper half.", {}),
        Background(
            "grid",
            0.19,
            "A fine line grid scrolling diagonally under a glow (at center).",
            {},
            ("center",),
        ),
        Background(
            "dots",
            0.2,
            "A dot matrix with a slow pulse travelling out of center.",
            {},
            ("center",),
        ),
        Background("noise", 0.28, "A smooth colour-noise field (plasma) that shifts slowly.", {}),
        Background("blobs", 0.25, "A few soft colour blobs orbiting, lava-lamp style.", {}),
        Background(
            "waves",
            0.05,
            "Layered wave bands rolling along the bottom; a sea with strength 1.",
            {},
            ("level", "strength"),
        ),
        Background(
            "stripes", 0.28, "Low-contrast stripes (at angle) scrolling slowly.", {}, ("angle",)
        ),
        Background("particles", 0.07, "Small drifting particles joined by faint lines.", {}),
        Background("bokeh", 0.1, "Out-of-focus light discs floating slowly.", {}),
        Background(
            "spotlight",
            0.3,
            "A soft light pool sweeping round center over a dark stage.",
            {},
            ("center", "radius"),
        ),
        Background(
            "image",
            0.07,
            "A picture (src), cover-fitted, slowly panned and zoomed, tinted by colors[0]; with"
            " fit, focal, kenburns or tint, placed and tinted by those instead.",
            {"src": "background.jpg"},
            own=("src", *MEDIA_KNOBS),
        ),
        Background(
            "radial",
            0.16,
            "A radial gradient from center out (colors are the stops), breathing.",
            {"colors": ["primary.300", "bg"], "center": [0.3, 0.7], "radius": 0.8},
            ("stops", "center", "radius", "drift"),
        ),
        Background(
            "conic",
            0.28,
            "A conic gradient turning round center (colors are the stops).",
            {"colors": ["bg", "primary.200", "secondary.200"], "repeat": 2},
            ("stops", "angle", "center", "drift"),
            ("repeat",),
        ),
        Background(
            "duotone",
            0.16,
            "Two colours meeting in a soft edge that sways across the frame.",
            {"colors": ["primary.800", "secondary.700"], "angle": 30},
            ("angle",),
            ("softness",),
            {"softness": 0.35},
        ),
        Background(
            "halftone",
            0.2,
            "A rotated halftone screen whose dots swell in waves from center.",
            {"dot": "circle", "angle": 45},
            ("angle", "center", "drift"),
            ("dot",),
        ),
        Background(
            "contours",
            0.28,
            "Topographic contour lines of a slowly shifting field.",
            {"lines": 10},
            (),
            ("lines", "width"),
        ),
        Background(
            "rays",
            0.3,
            "Sunburst rays turning slowly round center under a glow.",
            {"count": 20, "center": [0.5, 1.0]},
            ("angle", "center", "drift"),
            ("count",),
            {"count": 16},
        ),
        Background(
            "shapes",
            0.07,
            "Light geometric shapes (circles, squares, ...) floating up.",
            {"count": 10, "kinds": ["circle", "ring"]},
            (),
            ("count", "kinds"),
            {"count": 14},
        ),
        Background(
            "split",
            0.05,
            "Two colour fields split by an edge (at, angle) that sways a little.",
            {"colors": ["bg", "primary.100"], "at": 0.4, "angle": 20},
            ("angle",),
            ("at", "softness"),
            {"softness": 0.01},
        ),
        Background(
            "video",
            0.0,  # the clip's bytes come from `media.media_cost`
            "A video clip (src; speed: a playback multiplier), its frame at t, fitted, tinted,"
            " optionally panned and zoomed.",
            {"src": "media/loop.mp4", "fit": "cover", "tint": {"color": "bg", "alpha": 0.5}},
            own=("src", "trim", "loop", *MEDIA_KNOBS),
        ),
    ]
}

FIELDS: Json = {"type": {"enum": list(BACKGROUNDS)}, **COMMON, **OWN}


def bg_schema() -> Json:
    """`$defs/bg`: a colour, token or picture as before, or a background object."""
    return {
        "description": "A colour or theme token, `plain` (the theme's flat bg, no glow), or"
        " {type, colors, speed, seed, motion, ...knobs}; `describe bg:<type>` lists a type's"
        " knobs.",
        "anyOf": [
            {"type": "string"},
            {
                "type": "object",
                "required": ["type"],
                "properties": FIELDS,
                "additionalProperties": False,
                "if": {"properties": {"type": {"enum": ["image", "video"]}}},
                "then": {"required": ["src"]},
            },
        ],
    }


def named(value: Any, project: "Project") -> tuple[Any, str, str]:
    """A background name as its object, with its source (`project <file>` or `type`), and
    why a project part is not a background object (else ""); other values as they are."""
    if not isinstance(value, str):
        return value, "", ""
    part = project.get("background", value)
    if part is not None:
        obj = {k: v for k, v in part.entry.items() if k not in ("doc", "tags")}
        errors = Draft202012Validator(bg_schema()["anyOf"][1]).iter_errors(obj)
        why = "; ".join(sorted(e.message for e in errors))
        return obj, part.source, why
    if value in BACKGROUNDS:
        return {"type": value}, "type", ""
    return value, "", ""


def knobs(name: str) -> list[str]:
    """The knobs a type reads: the generic ones, its placing ones, then its own."""
    bg = BACKGROUNDS[name]
    return [*GENERIC, *bg.uses, *bg.own]


def slots(board: Json) -> list[tuple[list[str | int], Any]]:
    """Every `bg` of a board with its path: defaults, then each scene and canvas."""
    out: list[tuple[list[str | int], Any]] = []
    if "bg" in board.get("defaults", {}):
        out.append((["defaults", "bg"], board["defaults"]["bg"]))
    for i, scene in enumerate(board["scenes"]):
        if "bg" in scene:
            out.append((["scenes", i, "bg"], scene["bg"]))
        if isinstance(scene.get("canvas"), dict) and "bg" in scene["canvas"]:
            out.append((["scenes", i, "canvas", "bg"], scene["canvas"]["bg"]))
    return out


def moving(bg: Any) -> bool:
    """Whether a `bg` changes from frame to frame (a cost in GIF bytes)."""
    return isinstance(bg, dict) and bg.get("type") != "solid" and bg.get("motion", "auto") != "none"


def _cost(bg: Any) -> float:
    if not moving(bg) or bg["type"] == "video":  # a clip's bytes: `media.media_cost`
        return 0.0
    return BACKGROUNDS[bg["type"]].cost


def motion_cost(board: Json, durs: list[float]) -> float:
    """Seconds over a moving background times its type's cost (bytes per pixel-frame):
    a scene's own (or canvas) bg, else the board's."""
    board_bg = board.get("defaults", {}).get("bg")
    secs = 0.0
    for scene, dur in zip(board["scenes"], durs, strict=True):
        canvas = scene.get("canvas")
        own = canvas.get("bg") if isinstance(canvas, dict) and "bg" in canvas else None
        own = own if own is not None else scene.get("bg")
        secs += dur * max(_cost(own), _cost(board_bg))  # a scene bg is drawn over the board's
    return secs


def describe(name: str) -> Json | None:
    """`describe bg:<type>`; None for an unknown type."""
    bg = BACKGROUNDS.get(name)
    if bg is None:
        return None
    fields = [{"name": "type", "type": f'"{name}"', "required": True, "default": None, "doc": ""}]
    for k in knobs(name):
        frag = FIELDS[k]
        fields.append(
            {
                "name": k,
                "type": _kind(frag),
                "required": k == "src",
                "default": bg.defaults.get(k, frag.get("default")),
                "doc": frag.get("description", ""),
            }
        )
    return {
        "bg": name,
        "doc": bg.doc,
        "fields": fields,
        "example": {"type": name, **bg.example},
    }


def _kind(frag: Json) -> str:
    if "enum" in frag:
        return "|".join(map(str, frag["enum"]))
    if "anyOf" in frag:
        return " | ".join(_kind(f) for f in frag["anyOf"])
    return str(frag.get("type", "any"))

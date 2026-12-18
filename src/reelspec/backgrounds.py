"""Animated backgrounds: the `bg` object's types, schema, `describe` and size cost.

`bg` sits at board level (`defaults.bg`), on a scene, or on a canvas. It is a colour or
theme token as before, or `{type, colors?, speed?, seed?, motion?, src?}`; the page
(`runtime/backgrounds.js`) draws each type as a pure function of (t, seed). Every motion is
periodic, so a looping board's background loops too.
"""

from dataclasses import dataclass
from typing import Any

Json = dict[str, Any]
SPEEDS = ["slow", "medium", "fast"]
MOTIONS = ["auto", "none"]


@dataclass(frozen=True)
class Background:
    name: str
    cost: float  # extra GIF bytes per pixel-frame while it moves (measured below)
    doc: str
    example: Json


# `cost` measured 2026-12-17: a 6 s title scene at readme-gif (800 px, 15 fps, bayer dither),
# (bytes with the moving type - bytes without a bg) / (90 frames * 800 * 450). A moving
# gradient re-dithers the whole frame, so animated backgrounds cost 6-55x a still frame.
BACKGROUNDS: dict[str, Background] = {
    b.name: b
    for b in [
        Background(
            "solid", 0.0, "One flat colour (colors[0]); never moves.", {"colors": ["#101522"]}
        ),
        Background("gradient", 0.16, "A soft two-tone linear gradient that slowly turns.", {}),
        Background(
            "mesh", 0.46, "Large overlapping colour glows drifting like a mesh gradient.", {}
        ),
        Background("aurora", 0.15, "Soft curtains of light waving across the upper half.", {}),
        Background("grid", 0.19, "A fine line grid scrolling diagonally under a glow.", {}),
        Background("dots", 0.2, "A dot matrix with a slow pulse travelling through it.", {}),
        Background("noise", 0.28, "A smooth colour-noise field (plasma) that shifts slowly.", {}),
        Background("blobs", 0.25, "A few soft colour blobs orbiting, lava-lamp style.", {}),
        Background("waves", 0.05, "Layered wave bands rolling along the bottom.", {}),
        Background("stripes", 0.28, "Low-contrast diagonal stripes scrolling slowly.", {}),
        Background("particles", 0.07, "Small drifting particles joined by faint lines.", {}),
        Background("bokeh", 0.1, "Out-of-focus light discs floating slowly.", {}),
        Background("spotlight", 0.3, "A soft light pool sweeping over a dark stage.", {}),
        Background(
            "image",
            0.07,
            "A picture (src), cover-fitted, slowly panned and zoomed, tinted by colors[0].",
            {"src": "background.jpg"},
        ),
    ]
}

_COLOR = {"type": "string", "description": "A CSS colour or a theme token (bg, accent, ...)."}
FIELDS: Json = {
    "type": {"enum": list(BACKGROUNDS)},
    "colors": {
        "type": "array",
        "items": _COLOR,
        "minItems": 1,
        "maxItems": 4,
        "description": "Base first, then accents; missing ones come from the theme.",
    },
    "speed": {
        "anyOf": [{"enum": SPEEDS}, {"type": "number", "exclusiveMinimum": 0}],
        "default": "slow",
        "description": "slow, medium, fast, or a multiplier (medium = 1).",
    },
    "seed": {"type": "integer", "default": 0},
    "motion": {"enum": MOTIONS, "default": "auto", "description": "none: one still frame."},
    "src": {"type": "string", "description": "image: a picture path."},
}


def bg_schema() -> Json:
    """`$defs/bg`: a colour, token or picture as before, or a background object."""
    return {
        "description": "A colour or theme token, `plain` (the theme's flat bg, no glow), or"
        " {type, colors, speed, seed, motion, src}.",
        "anyOf": [
            {"type": "string"},
            {
                "type": "object",
                "required": ["type"],
                "properties": FIELDS,
                "additionalProperties": False,
                "if": {"properties": {"type": {"const": "image"}}},
                "then": {"required": ["src"]},
            },
        ],
    }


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
    return BACKGROUNDS[bg["type"]].cost if moving(bg) else 0.0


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
    fields = [
        {
            "name": k,
            "type": f'"{name}"' if k == "type" else _kind(v),
            "required": k == "type" or k == "src",
            "default": v.get("default"),
        }
        for k, v in FIELDS.items()
        if k != "src" or name == "image"
    ]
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

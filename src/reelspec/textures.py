"""`texture`: what a shape or a `relief` is made of. Few settings, of which many textures are made:
a preset (`assets/bases.yaml`) is only values of them, so whatever is given beside it wins.
Drawn by `runtime/texture.js`."""

from pathlib import Path

import yaml

from reelspec.templates import BOOL, NUM, POS, STR, Json, obj

BASES: Json = yaml.safe_load((Path(__file__).parent / "assets" / "bases.yaml").read_text())
SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
RANGE: Json = {"type": "array", "items": POS, "minItems": 2, "maxItems": 2}


def _said(schema: Json, why: str) -> Json:
    return {**schema, "description": why}


DRIFT: Json = {"type": "number", "minimum": -20000, "maximum": 20000}  # px a second
SETTINGS: Json = obj(
    [],
    kind={"enum": list(BASES["texture"])},
    grain=_said(
        obj([], size=RANGE, amount=SHARE, stretch=POS),
        "Specks: `size` [from, to] px, how many, how long.",
    ),
    lines=_said(
        obj(
            [],
            gap={"type": "number", "minimum": 0.5},
            width=POS,
            wave=SHARE,
            amount=SHARE,
            broken=SHARE,
            cross=BOOL,
        ),
        "Long lines `gap` px apart; `broken` into pieces, `cross`ed.",
    ),
    shine=_said(
        obj([], size=RANGE, amount=SHARE, twinkle=SHARE, stretch=POS, color=STR),
        "Glints: `size` [from, to] px, how many, how much each goes out, how long it lies.",
    ),
    angle=NUM,
    drift=_said(DRIFT, "Px a second it moves by itself."),
    scale={"type": "number", "minimum": 0.1, "maximum": 20},
    strength=SHARE,
    seed={"type": "integer", "minimum": 0},
)
TEXTURE: Json = {
    "anyOf": [{"enum": list(BASES["texture"])}, SETTINGS],
    "description": f"What it is made of: {', '.join(BASES['texture'])}, or `{{kind, ...}}` with"
    " settings of your own over it; it takes the colour of what it fills.",
}


def over(under: Json, given: Json) -> Json:
    """`given` over `under`; a setting that takes several keeps the ones not given."""
    return under | {
        k: over(under[k], v) if isinstance(v, dict) and isinstance(under.get(k), dict) else v
        for k, v in given.items()
    }


def texture_of(said: str | Json) -> Json:
    """All the settings of a `texture`: its preset's, and those given over them."""
    given = {"kind": said} if isinstance(said, str) else said
    return over(BASES["texture"].get(given.get("kind"), {}), given)


def moves(texture: Json) -> bool:
    """Whether a texture is never still: its glints come and go, or it drifts."""
    shine = texture.get("shine") or {}
    lit = shine.get("amount", 0.4) and shine.get("twinkle", 0.8) if shine else 0
    return bool(lit or texture.get("drift"))


def example(kind: str) -> Json:
    """How a preset is written on a board."""
    return {"type": "shape", "fill": "accent", "texture": kind, "at": [100, 100, 400, 300]}

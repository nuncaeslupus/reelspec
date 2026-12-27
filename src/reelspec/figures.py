"""What a drawn `person` looks like: `figure`, a kind from `assets/bases.yaml` or settings of
one's own over it. Each setting picks a piece of `assets/figures.yaml`; `figure_of` puts them
together as the drawing `runtime/elements/person.js` moves, so the page knows of no piece."""

from pathlib import Path
from typing import Any

import yaml

from reelspec.templates import STR, Json, obj
from reelspec.textures import BASES, SHARE

ASSETS = Path(__file__).parent / "assets"
PIECES: Json = yaml.safe_load((ASSETS / "figures.yaml").read_text(encoding="utf-8"))
PERSON: Json = yaml.safe_load((ASSETS / "people.yaml").read_text(encoding="utf-8"))["person"]
# what each picks when it says nothing: the person of people.yaml
PLAIN = dict(
    head="round", hair="short", beard="none", ears="none", nose="none", eyes="dots",
    glasses="none", hat="none", clothes="shirt", hold="none", build=0.5, young=0,
)  # fmt: skip
COLORS = ("skin", "hair", "shirt", "legs", "hat", "trim", "eyes", "face")
KINDS = tuple(BASES["figure"])
OWN: Json = {
    **{k: {"enum": list(PIECES[k])} for k in PLAIN if k in PIECES},
    "build": SHARE,
    "young": SHARE,
    "colors": obj([], **dict.fromkeys(COLORS, STR)),
}
SETTINGS_TEXT = (
    ", ".join(f"{k}: {'|'.join(PIECES[k])}" for k in PLAIN if k in PIECES)
    + ", build: 0 thin to 1 stout, young: 0 to 1 a baby, gait: how it walks,"
    + f" colors: {{{', '.join(COLORS)}}}"
)


def figure_schema(gait: Json) -> Json:
    return {
        "anyOf": [
            {"enum": list(KINDS)},
            obj([], kind={"enum": list(KINDS)}, **OWN, gait=gait),
        ],
        "description": f"What a drawn person looks like: {', '.join(KINDS)}; or settings over a"
        " `kind` or alone: "
        + "; ".join(f"`{k}` {', '.join(PIECES[k])}" for k in PLAIN if k in PIECES)
        + "; `build` 0 thin to 1 stout; `young` 0 adult to 1 baby; `gait` how it walks when a"
        f" `walk` says nothing; `colors: {{{', '.join(COLORS)}}}`.",
    }


def said_of(figure: str | Json) -> Json:
    """All a figure's settings: its own over its kind's."""
    own: Json = {"kind": figure} if isinstance(figure, str) else figure
    kind: Json = BASES["figure"].get(own.get("kind"), {})
    colors = {**kind.get("colors", {}), **own.get("colors", {})}
    return {**PLAIN, **kind, **own, "colors": colors}


def _wide(parts: list[Any], by: float) -> list[Any]:
    """Parts made `by` times as wide about the middle of the body."""
    if by == 1:
        return parts
    turn = f"translate({100 * (1 - by):g} 0) scale({by:g} 1)"
    return [[tag, {**a, "transform": turn}] for tag, a in parts]


def figure_of(figure: str | Json) -> Json:
    """The drawing of a figure, in the shape of people.yaml's `person`."""
    it = said_of(figure)
    clothes, hat, eyes = (PIECES[k][it[k]] for k in ("clothes", "hat", "eyes"))
    hair = PIECES["hair"][it["hair"]]
    if hat.get("all"):
        hair = {}
    elif not hat.get("bare") and "under" in hair:  # what stands up goes flat under a hat
        hair = PIECES["hair"][hair["under"]]
    more = it["build"] * 2 - 1  # -1 thin, 0 as drawn, 1 stout
    by = 1 + (0.4 if more > 0 else 0.18) * more
    leg, arm = dict(PERSON["leg"]), dict(PERSON["arm"])
    leg["width"] = round(leg["width"] + 3 * more, 2)
    leg["fill"] = clothes.get("legs", leg["fill"])
    arm["width"] = round(arm["width"] + 3 * more, 2)
    apart = 1 + (by - 1) * 0.8
    for of in (leg, arm):
        for side in ("left", "right"):
            x, y = of[side]
            of[side] = [round(100 + (x - 100) * (apart if of is arm else 1), 2), y]
    neck, torso = PERSON["parts"]
    young = it["young"]
    ink = [["path", {"fill": "skin", **PIECES["head"][it["head"]]}]]
    return {
        **PERSON,
        "behind": clothes.get("behind", []),
        "back": hat.get("back", []) + hair.get("back", []),
        "parts": [neck, *_wide([torso, *clothes.get("over", [])], round(by, 3))],
        "head": PIECES["ears"][it["ears"]] + ink + PIECES["beard"][it["beard"]],
        "front": PIECES["nose"][it["nose"]]
        + hair.get("front", [])
        + PIECES["glasses"][it["glasses"]]
        + hat.get("front", []),
        # seen from the side: a nose on a round head, and hair down the back of it, over the
        # hair of the front but under a hat (1 more than the pieces it goes over; 0: no hair)
        "snout": it["head"] == "round" and it["nose"] in ("none", "small", "long"),
        "nape": 1 + len(PIECES["nose"][it["nose"]] + hair.get("front", []))
        if hair.get("front") and it["hair"] not in ("balding", "mohawk")
        else 0,
        "hold": PIECES["hold"][it["hold"]],
        "reach": PIECES["reach"].get(it["hold"], 0),
        "grip": PIECES["grip"].get(it["hold"]),
        "eyes": {**PERSON["eyes"], **eyes},
        "leg": leg,
        "arm": arm,
        "big": round(1 + 0.6 * young, 3),  # the head, about the neck
        "size": round(1 - 0.42 * young, 3),  # all of it, about its feet
        "colors": {"hat": "shirt", "trim": "#ffffff", "eyes": "#ffe14d", **it["colors"]},
    }

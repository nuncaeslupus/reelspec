"""The `animal` element: `assets/animals.yaml` has each kind as numbers and the names of a few
pieces, any of which a board may change; `runtime/elements/animal.js` draws and moves it."""

from pathlib import Path
from typing import Any

import yaml

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import BOOL, NUM, STR, Json, obj

_DATA: Json = yaml.safe_load(
    (Path(__file__).parent / "assets" / "animals.yaml").read_text(encoding="utf-8")
)
KINDS: Json = _DATA["kinds"]
COLORS = (*_DATA["colors"], "head", "legs")
PIECES: dict[str, tuple[str, ...]] = {
    "ears": ("none", "small", "pointed", "round", "floppy", "side", "tall", "long", "big", "fan"),
    "horns": ("none", "short", "back", "antlers", "knobs"),
    "tail": (
        *("none", "stub", "ball", "thin", "tuft", "long", "up", "bushy", "hair", "curl"),
        "fan",
    ),
    "mane": ("none", "neck", "round"),
    "coat": ("plain", "stripes", "patches", "spots", "wool", "bands"),
}
GAITS = ("walk", "run", "hop")
_SIZE: Json = {"type": "number", "minimum": 0.4, "maximum": 2}
SIZES = {"body": "long", "legs": "legs", "neck": "neck", "head": "head", "fat": "deep"}


def animal_of(el: Json) -> Json:
    """All the numbers and pieces of an `animal`: its kind's, and its own over them."""
    kind: dict[str, Any] = KINDS[el["kind"]]
    own = {k: el[k] for k in (*PIECES, "gait") if k in el}
    if kind["shape"] != "four":  # the tail of the others is a number or their own piece
        own.pop("tail", None)
    size = {of: kind[of] * el["size_of"][k] for k, of in SIZES.items() if _sized(el, k, kind)}
    colors = {**_DATA["colors"], **kind.get("colors", {}), **el.get("colors", {})}
    more = {"speed": el.get("speed", 0), "fly": el.get("fly", bool(kind.get("flies")))}
    return {"gait": "walk", **kind, **own, **size, **more, "colors": colors}


def has_neck(el: Json) -> bool:
    """Its `head` goes down: not a fish's or a bee's."""
    return el.get("type") == "animal" and KINDS.get(el.get("kind", ""), {}).get("shape") in (
        "four",
        "bird",
    )


def _sized(el: Json, key: str, kind: Json) -> bool:
    return key in el.get("size_of", {}) and SIZES[key] in kind


ANIMAL = Element(
    "animal",
    f"An animal seen from the side: `kind` {', '.join(KINDS)}. It walks, flies or swims by itself"
    " as `animate` or `along` takes it, to the right (`flip: true`: to the left), or in place at"
    " `speed` px/s; it stands on the lower edge of its box. `gait` walk, run or hop; `head`"
    " degrees down (it eats, it drinks); `fly` for a bird; `size_of: {legs: 1.5}` changes its"
    f" proportions, `ears`, `horns`, `tail`, `mane` and `coat` its pieces, `colors`"
    f" {', '.join(COLORS)}.",
    obj(
        ["kind"],
        kind={"enum": list(KINDS)},
        **{k: {"enum": list(v)} for k, v in PIECES.items()},
        gait={"enum": list(GAITS)},
        size_of=obj([], **dict.fromkeys(SIZES, _SIZE)),
        colors=obj([], **dict.fromkeys(COLORS, STR)),
        head={**NUM, "minimum": -60, "maximum": 100},
        speed={"type": "number", "minimum": -20000, "maximum": 20000},
        fly=BOOL,
        flip=BOOL,
    ),
    (*COMMON, "set"),
    (400, 300),
    {"type": "animal", "kind": "dog", "colors": {"body": "#8a5a3b"}},
)
ANIMAL_ELEMENTS = [ANIMAL]

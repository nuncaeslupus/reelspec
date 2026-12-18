"""`box:<image-path>#<name>` targets (spec §5, v0.4 contracts): a named box from a capture's
box file (`<image>.boxes.json`, `{"size": [w, h], "boxes": {name: [x, y, w, h]}}`), placed
where that image is drawn in the same scene: an image element (a `device` screen is one), a
frame's screenshot or a `window` item. On a frame trimmed with `trim: auto` the box shifts by
the trim (`_trim`, `elements_frames.trim_sources`), and one outside the kept part is unresolved.

`resolve_boxes` runs after canvas presets expand and before assets inline. It gives each
scene that uses box targets `_boxes`: {target: {size, box, at}}, `at` being the pointer (in
the scene) of the asset that draws the image; the page (`runtime/boxes.js`) scales the box to
that image's drawn rect. A box target missing from `_boxes` (no such name, no box file, no
image, or the image is not drawn in the scene) is `E-TARGET` (see `canvas`).
"""

import json
import math
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from reelspec.canvas import _target_keys
from reelspec.elements import elements_of
from reelspec.elements_frames import FRAME_KINDS
from reelspec.model import _pointer

Json = dict[str, Any]
FileFn = Callable[[Path, str], tuple[Path | None, str]]
PREFIX = "box:"
KEY = "_boxes"
NOT_RASTER = (".svg", ".html", ".htm", ".txt")


def _targets(node: Any, keys: set[str]) -> Iterator[str]:
    """Every box target string under a target key, anywhere in a scene."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in keys and isinstance(v, str) and v.startswith(PREFIX):
                yield v
            else:
                yield from _targets(v, keys)
    elif isinstance(node, list):
        for v in node:
            yield from _targets(v, keys)


def _drawn_at(scene: Json, image: str) -> tuple[str, Json | None] | None:
    """The pointer of the first asset in the scene that draws `image`, and its `_trim`."""
    for parts, el in elements_of(scene):
        trim = el.get("_trim")
        drawn = trim["src"] if trim else el.get("src")
        if (el.get("type") == "image" or el.get("type") in FRAME_KINDS) and drawn == image:
            return _pointer([*parts, "src"]), trim
    items = scene.get("window", {}).get("items", [])
    hit = next((i for i, it in enumerate(items) if it.get("result") == image), None)
    return None if hit is None else (f"/window/items/{hit}/result", None)


def _trimmed(size: list[float], box: list[float], trim: Json) -> tuple[list[float], list[float]]:
    """`size` and `box` (box-file units) of the part of the picture a trim kept."""
    kx, ky = size[0] / trim["size"][0], size[1] / trim["size"][1]
    x, y, w, h = trim["box"]
    return [w * kx, h * ky], [box[0] - x * kx, box[1] - y * ky, box[2], box[3]]


def _numbers(v: Any, n: int) -> list[float] | None:
    """`v` if it is a list of `n` finite numbers (bools excluded), else None."""
    ok = isinstance(v, list) and len(v) == n
    nums = ok and all(isinstance(x, int | float) and not isinstance(x, bool) for x in v)
    return v if nums and all(math.isfinite(x) for x in v) else None


def _fits(size: Any, box: Any) -> bool:
    """A box file entry is usable: size [w, h] > 0, box [x, y, w, h] with w, h >= 0 inside it."""
    s, b = _numbers(size, 2), _numbers(box, 4)
    if s is None or b is None or min(s) <= 0:
        return False
    x, y, w, h = b
    return min(b) >= 0 and x + w <= s[0] and y + h <= s[1]


def _box(scene: Json, target: str, base: Path, file: FileFn) -> Json | None:
    image, sep, name = target.removeprefix(PREFIX).partition("#")
    if not sep or Path(image).suffix.lower() in NOT_RASTER:
        return None
    drawn = _drawn_at(scene, image)
    path, _ = file(base, str(Path(image).with_suffix(".boxes.json")))
    if drawn is None or path is None:
        return None
    at, trim = drawn
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        size, box = doc["size"], doc["boxes"][name]
    except (ValueError, KeyError, TypeError):
        return None
    if not _fits(size, box):
        return None
    if trim is not None:
        size, box = _trimmed(size, box, trim)
        if not _fits(size, box):
            return None
    return {"size": size, "box": box, "at": at}


def resolve_boxes(board: Json, base: Path, file: FileFn) -> None:
    """Give each scene with box targets its `_boxes` (in place); unresolved ones are left out."""
    keys = _target_keys()
    for scene in board["scenes"]:
        found = {t: _box(scene, t, base, file) for t in set(_targets(scene, keys))}
        if resolved := {t: b for t, b in found.items() if b is not None}:
            scene[KEY] = resolved

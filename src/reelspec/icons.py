"""The line icons: a board names one with `icon` (its `name`), or in the `icon` field of a
template or an element.

`ICONS` (templates.py) are drawn by the page itself. The rest are Lucide's (ISC), all of them:
`assets/lucide.json`, made by `scripts/build_icons.py`. The board takes along the drawings it
uses (`_icons`: name -> [[tag, attrs], ...]), read by `runtime/elements/basic.js`.
"""

import json
from collections.abc import Iterator
from difflib import get_close_matches
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from reelspec.templates import ICONS

if TYPE_CHECKING:
    from reelspec.templates import Json

LUCIDE = Path(__file__).with_name("assets") / "lucide.json"


@cache
def lucide() -> "Json":
    data: Json = json.loads(LUCIDE.read_text(encoding="utf-8"))
    return data


def nodes(name: str) -> "list[list[Any]] | None":
    """What draws a Lucide icon on its grid of 24 by 24."""
    data = lucide()
    found = data["icons"].get(data["renamed"].get(name, name))
    return found[0] if found else None


@cache
def names() -> dict[str, str]:
    """Every icon a board can name -> the words it is found by."""
    return dict.fromkeys(ICONS, "") | {name: said for name, (_, said) in lucide()["icons"].items()}


def _named(
    node: Any, path: "tuple[str | int, ...]" = ()
) -> "Iterator[tuple[tuple[str | int, ...], str]]":
    """(path, name) of each icon that a scene names."""
    if isinstance(node, dict):
        for key, value in node.items():
            is_icon = key == "icon" or (key == "name" and node.get("type") == "icon")
            if key == "type" and value == "run":
                yield (*path, key), "shield"  # a stop that blocks (runtime/elements/run.js)
            if is_icon and isinstance(value, str):
                yield (*path, key), value
            elif key != "spec":  # a diagram's own document
                yield from _named(value, (*path, key))
    elif isinstance(node, list):
        for k, value in enumerate(node):
            yield from _named(value, (*path, k))


def resolve_icons(board: "Json") -> list[Any]:
    """Put the drawings of the Lucide icons that the board names in it, as `_icons`."""
    from reelspec.model import Finding, _pointer

    out: list[Any] = []
    used: Json = {}
    for i, scene in enumerate(board["scenes"]):
        for path, name in _named(scene, ("scenes", i)):
            if name in ICONS:
                continue
            if drawn := nodes(name):
                used[name] = drawn
                continue
            near = get_close_matches(name, list(names()), 3, 0.6)
            hint = f"; did you mean {', '.join(near)}?" if near else "."
            why = f'no icon {name!r}{hint} Look for one with `reelspec find "WHAT IT SHOWS"`'
            out.append(Finding(_pointer([*path]), "E-ELEMENT", "error", why, scene=i))
    if used:
        board["_icons"] = used
    return out

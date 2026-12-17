"""Frame elements (drawn by `runtime/elements/frames.js`) and their skins.

Each frame draws a skin from `skins/*.yaml` of its own kind: `frame-window` an OS window
skin, `frame-browser` a browser skin over an OS window skin, `frame-device` a device shell,
`frame-terminal` a terminal skin. Elements placed `in` a frame sit in its content box
(below the title bar or toolbar, inside a device's screen).

A frame's `skin` defaults to the board's `defaults.skin` when that is of the frame's kind,
else to the kind's default (`macos-light`, `chrome`, `iphone`, `terminal-dark`). A browser
draws over `defaults.skin` when that is a window skin, else over its own `os`.
`resolve_skins` puts the resolved entry on each frame as `_skin` (with its `name`) for the
page, and reports `E-SKIN` for an unknown skin name or one of another kind.
"""

from typing import TYPE_CHECKING, Any

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import STR, Json, obj

if TYPE_CHECKING:
    from reelspec.model import Finding

FRAME_KINDS = {
    "frame-window": "window",
    "frame-browser": "browser",
    "frame-device": "device",
    "frame-terminal": "terminal",
}
# Frames, and other elements drawn from a skin of a frame kind (`elements_extra.py`).
SKINNED = {**FRAME_KINDS, "extension-popup": "browser"}
DEFAULT_SKIN = {
    "window": "macos-light",
    "browser": "chrome",
    "device": "iphone",
    "terminal": "terminal-dark",
}

FRAMES: list[Element] = [
    Element(
        "frame-window",
        "An app window drawn from an OS skin: a top bar with controls (or a phone status bar).",
        obj([], title=STR),
        COMMON,
        (640, 400),
        {"type": "frame-window", "skin": "macos-light", "title": "Assistant"},
    ),
    Element(
        "frame-browser",
        "A browser window: tabs, navigation and an address field over an OS window skin.",
        obj([], url=STR, title=STR),
        COMMON,
        (720, 450),
        {"type": "frame-browser", "skin": "chrome", "url": "example.com", "title": "Home"},
    ),
    Element(
        "frame-device",
        "A phone, tablet or laptop shell; its screen is the content box.",
        obj([]),
        COMMON,
        (280, 560),
        {"type": "frame-device", "skin": "iphone"},
    ),
    Element(
        "frame-terminal",
        "A terminal window; `lines` print in the code font, `$ ` lines as prompts.",
        obj([], title=STR, lines={"type": "array", "items": STR}),
        COMMON,
        (640, 360),
        {"type": "frame-terminal", "skin": "terminal-dark", "lines": ["$ reelspec check"]},
    ),
]


def _skins() -> dict[str, Json]:
    from reelspec.canvas import _data_files  # canvas imports the element registry

    return {n: {**e, "name": n} for f in _data_files("skin") for n, e in f.items()}


def resolve_skins(board: Json) -> "list[Finding]":
    """Put `_skin` on every frame element of `board` (in place); E-SKIN findings."""
    from reelspec.model import Finding, _pointer  # model imports the element registry

    skins = _skins()
    out: list[Finding] = []

    def bad(parts: list[Any], name: str, kind: str, scene: int | None = None) -> None:
        names = ", ".join(n for n, e in skins.items() if kind in ("", e["kind"]))
        got = skins.get(name, {}).get("kind")
        why = f"skin {name!r} is a {got} skin" if got else f"unknown skin {name!r}"
        message = f"{why}; skins: {names}"
        out.append(Finding(_pointer(parts), "E-SKIN", "error", message, scene=scene))

    default = board.get("defaults", {}).get("skin")
    if default is not None and default not in skins:
        bad(["defaults", "skin"], default, "")
        default = None
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            kind = SKINNED.get(el["type"])
            if kind is None:
                continue
            name = el.get("skin")
            if name is not None and skins.get(name, {}).get("kind") != kind:
                bad(["scenes", i, *parts, "skin"], name, kind, i)
                name = None
            if name is None:
                own = default is not None and skins[default]["kind"] == kind
                name = default if own else DEFAULT_SKIN[kind]
            skin = skins[name]
            if kind == "browser":
                os = default if default and skins[default]["kind"] == "window" else skin["os"]
                skin = {**skin, "window": skins[os]}
            el["_skin"] = skin
    return out

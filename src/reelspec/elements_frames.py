"""Frame elements (drawn by `runtime/elements/frames.js`) and their skins.

Each frame draws a skin from `skins/*.yaml` of its own kind: `frame-window` an OS window
skin, `frame-browser` a browser skin over an OS window skin, `frame-device` a device shell,
`frame-terminal` a terminal skin. Elements placed `in` a frame sit in its content box
(below the title bar or toolbar, inside a device's screen). A device with `screen: call` draws
a phone-call screen (R32) under them: the `caller`, a `timer` (seconds at t = 0) that
counts with t as mm:ss, and mute, keypad, speaker and end buttons.

A frame's `skin` defaults to the board's `defaults.skin` when that is of the frame's kind,
else to the kind's default (`macos-light`, `chrome`, `iphone`, `terminal-dark`). A browser
draws over `defaults.skin` when that is a window skin, else over its own `os`.
`resolve_skins` puts the resolved entry on each frame as `_skin` (with its `name`) for the
page, and reports `E-SKIN` for an unknown skin name or one of another kind.

Any frame may show a screenshot, `src`, filling its content box (cover, from the top left);
with `trim: auto`, `trim_sources` first cuts the screenshot's own window chrome
(`framing.py`) and puts the result on the frame as a PNG data URL, keeping the original path
and the cut in `_trim`. A `src` that is no picture is E-ASSET.
"""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import ASSET, STR, Json, obj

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

# A screenshot in the content box; `trim: auto` cuts its native chrome first.
SHOT = {"src": ASSET, "trim": {"enum": ["auto", "none"]}}

FRAMES: list[Element] = [
    Element(
        "frame-window",
        "An app window drawn from an OS skin: a top bar with controls (or a phone status bar).",
        obj([], title=STR, **SHOT),
        COMMON,
        (640, 400),
        {"type": "frame-window", "skin": "macos-light", "title": "Assistant"},
    ),
    Element(
        "frame-browser",
        "A browser window: tabs, navigation and an address field over an OS window skin.",
        obj([], url=STR, title=STR, **SHOT),
        COMMON,
        (720, 450),
        {"type": "frame-browser", "skin": "chrome", "url": "example.com", "title": "Home"},
    ),
    Element(
        "frame-device",
        "A phone, tablet or laptop shell; its screen is the content box. `screen: call`"
        " draws a phone-call screen: `caller`, a timer counting from `timer` s with t,"
        " and call buttons.",
        obj(
            [],
            screen={"enum": ["call"]},
            caller=STR,
            timer={"type": "number", "minimum": 0},
            **SHOT,
        ),
        COMMON,
        (280, 560),
        {"type": "frame-device", "skin": "iphone"},
    ),
    Element(
        "frame-terminal",
        "A terminal window; `lines` print in the code font, `$ ` lines as prompts.",
        obj([], title=STR, lines={"type": "array", "items": STR}, **SHOT),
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


def trim_sources(
    board: Json, base: Path, file: Callable[[Path, str], tuple[Path | None, str]]
) -> "list[Finding]":
    """Frames with `trim: auto` and a `src` path get the trimmed picture as `{src: data URL}`
    and `_trim`: {src: the original path, box: [x, y, w, h] kept, size: the picture's [w, h]}
    (in place), so box targets on the original shift with it (`boxes.py`). E-ASSET for a
    `src` that is no picture (svg, html, text, unreadable, over `framing.PIXELS`), which a
    frame could not draw. `file` confines paths to `base`."""
    import base64
    import io

    from reelspec.boxes import NOT_RASTER
    from reelspec.framing import BAD_IMAGE, content_box, load
    from reelspec.model import Finding, _pointer

    out: list[Finding] = []
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            src = el.get("src")
            if el["type"] not in FRAME_KINDS or not isinstance(src, str):
                continue
            pointer = _pointer(["scenes", i, *parts, "src"])
            if Path(src).suffix.lower() in NOT_RASTER:
                why = f"{src}: a frame shows a picture (PNG, JPEG, WebP), not this file"
                out.append(Finding(pointer, "E-ASSET", "error", why, scene=i))
                continue
            path, _ = file(base, src) if el.get("trim") == "auto" else (None, "")
            if path is None:
                continue  # not trimmed, or a bad path the asset step reports
            try:
                with load(path) as image:
                    x, y, w, h = content_box(image)
                    buf = io.BytesIO()
                    image.crop((x, y, x + w, y + h)).save(buf, "PNG")
                    size = list(image.size)
            except BAD_IMAGE as exc:
                out.append(Finding(pointer, "E-ASSET", "error", f"{src}: {exc}", scene=i))
                continue
            el["src"] = {
                "src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            }
            el["_trim"] = {"src": src, "box": [x, y, w, h], "size": size}
    return out

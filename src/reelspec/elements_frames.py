"""Frame elements (drawn by `runtime/elements/frames.js`) and their skins.

Each frame draws a skin from `skins/*.yaml` of its own kind: `frame-window` an OS window
skin, `frame-browser` a browser skin over an OS window skin, `frame-device` a device shell,
`frame-terminal` a terminal skin. Elements placed `in` a frame sit in its content box
(below the title bar or toolbar, inside a device's screen). A device with `screen: call` draws
a phone-call screen (R32) under them: the `caller`, a `timer` (seconds at t = 0) that
counts with t as mm:ss, and mute, keypad, speaker and end buttons.

A frame's `skin` defaults to the board's `defaults.skin` (a name, or a mapping like a frame's
own, `{name: macos-dark, radius: 0}`) when that is of the frame's kind,
else to the kind's default (`macos-light`, `chrome`, `iphone`, `terminal-dark`). A browser
draws over `defaults.skin` when that is a window skin, else over its own `os`.
`resolve_skins` puts the resolved entry on each frame as `_skin` (with its `name`) for the
page, and reports `E-SKIN` for an unknown skin name or one of another kind.

Skin knobs (v0.6 R41, catalogue in `SKIN_KNOBS` per kind): windows and terminals take
`radius`, `shadow`, `border` (`{width, color, style: solid | bevel}`), `titlebar` (`height`,
`style: flat | gradient | bevel`, `angle`, `align`, `controls`), `controls` (`shape: circle |
glyph | round | square`, `side`, `colors`), `colors` by part and `font`; browsers `os`,
`tabs`, `toolbar`, `address` plus radius, shadow and border; devices `radius`, `shadow`,
`bezel`, `screen_radius`, `color`, `screen`, `camera`, `base`. Colours take a theme role, a
ramp step (`primary.300`) or a CSS colour, resolved here to concrete colours from the
board's theme. Tune a skin in a project skin file (`extends: macos-light` plus knobs) or on
the frame (`skin: {extends: macos-light, radius: 0}`; `name` does the
same as `extends`). A bad knob is dropped (the base value stays) with `E-PART` in a project
file or `E-STYLE` on a frame or `defaults.skin`; `frames.js` checks every value again before
writing CSS.

Any frame may show a screenshot, `src`, filling its content box (cover, from the top left);
with `trim: auto`, `trim_sources` first cuts the screenshot's own window chrome
(`framing.py`) and puts the result on the frame as a PNG data URL, keeping the original path
and the cut in `_trim`. A `src` that is no picture is E-ASSET.
"""

import math
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.templates import ASSET, POS, STR, TEXT_PX, Json, obj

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

# A frame's own size where a container places it (`at` [x, y, w, h] sizes any other).
SIZE = {
    "type": "array",
    "items": {"type": "number", "exclusiveMinimum": 0, "maximum": 4000},
    "minItems": 2,
    "maxItems": 2,
    "description": "[w, h] px in a container, without `at`.",
}
# A screenshot in the content box; `trim: auto` cuts its native chrome first.
SHOT = {"src": ASSET, "trim": {"enum": ["auto", "none"]}, "size": SIZE}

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
        "A terminal window; `lines` print in the code font (`text_size` px, 14), `$ ` lines as"
        " prompts. With `cps`, from `start` s, each `$ ` line is typed at that many letters a"
        " second and what it prints follows it.",
        obj(
            [],
            title=STR,
            lines={"type": "array", "items": STR},
            text_size=TEXT_PX,
            cps=POS,
            start={"type": "number", "minimum": 0},
            **SHOT,
        ),
        COMMON,
        (640, 360),
        {"type": "frame-terminal", "skin": "terminal-dark", "lines": ["$ reelspec check"]},
    ),
]


def _skins() -> dict[str, Json]:
    from reelspec.canvas import _data_files  # canvas imports the element registry

    return {n: {**e, "name": n} for f in _data_files("skin") for n, e in f.items()}


# Skin knobs (v0.6 R41). A knob's spec: ("num", low, high), ("enum", values), ("colour",),
# ("colours", most), ("shadow",), ("bool",), ("skin", kind), ("map", {key: spec}); plus
# ("border",) (a width, or {width, color, style}) and ("controls",) (none, or a map).
# Every value that reaches the page's CSS is checked here (frames.js checks it again).
COLOUR_DOC = "a theme role (accent), a ramp step (primary.300) or a hex, rgb() or CSS name"
CONTROLS_MAP: Json = {
    "shape": ("enum", ("circle", "glyph", "round", "square")),
    "side": ("enum", ("left", "right")),
    "colors": ("colours", 3),
}
_WINDOW_COLOURS = ("chrome", "chrome2", "content", "ink", "title_ink", "line", "highlight", "shade")
_SHARED: dict[str, tuple[Any, Any, str]] = {
    "radius": (("num", 0, 64), 0, "Corner radius in px (0-64)."),
    "shadow": (("shadow",), None, "Drop shadow depth 0-1, or none; unset keeps the skin's own."),
    "border": (
        ("border",),
        {"width": 1, "color": "line", "style": "solid"},
        "Outer border: a width in px (0-12) or {width, color, style: solid | bevel}.",
    ),
}
_WINDOW: dict[str, tuple[Any, Any, str]] = {
    **_SHARED,
    "titlebar": (
        (
            "map",
            {
                "height": ("num", 0, 96),
                "style": ("enum", ("flat", "gradient", "bevel")),
                "angle": ("num", 0, 360),
                "align": ("enum", ("left", "center")),
                "status": ("bool",),
                "controls": ("controls",),
            },
        ),
        {"height": 28, "style": "flat", "angle": 90, "align": "left"},
        "Title bar: height px (0-96), style flat | gradient (chrome to chrome2 at angle) |"
        " bevel, align left | center, status (a phone status bar), controls.",
    ),
    "controls": (
        ("controls",),
        None,
        "Window controls: none, or {shape: circle | glyph | round | square, side: left |"
        " right, colors: up to 3}; same as titlebar.controls.",
    ),
    "colors": (
        ("map", dict.fromkeys(_WINDOW_COLOURS, ("colour",))),
        None,
        "Colours by part (chrome, chrome2, content, ink, title_ink, line, highlight, shade),"
        f" each {COLOUR_DOC}.",
    ),
    "font": (("enum", ("ui", "heading", "body", "code")), "ui", "A theme font role."),
}
_TERMINAL = {
    **_WINDOW,
    "colors": (
        ("map", dict.fromkeys((*_WINDOW_COLOURS, "prompt"), ("colour",))),
        None,
        "As a window's colours, plus prompt (the `$ ` of prompt lines).",
    ),
}
_BROWSER: dict[str, tuple[Any, Any, str]] = {
    **_SHARED,
    "os": (("skin", "window"), "windows-light", "The window skin under the toolbar."),
    "tabs": (("enum", ("none", "rounded", "square")), "rounded", "Tab shape, or none."),
    "toolbar": (("num", 20, 96), 38, "Toolbar height in px (20-96)."),
    "address": (
        ("map", {"radius": ("num", 0, 48), "align": ("enum", ("left", "center"))}),
        {"radius": 16, "align": "left"},
        "Address field: radius px (0-48), align left | center.",
    ),
}
_DEVICE: dict[str, tuple[Any, Any, str]] = {
    "radius": (("num", 0, 96), 40, "Body corner radius in px (0-96)."),
    "shadow": (("shadow",), None, "Drop shadow depth 0-1, or none; unset keeps the skin's own."),
    "bezel": (("num", 0, 60), 10, "Bezel width around the screen in px (0-60)."),
    "screen_radius": (("num", 0, 96), 30, "Screen corner radius in px (0-96)."),
    "color": (("colour",), "#1c1c1e", f"Body colour: {COLOUR_DOC}."),
    "screen": (("colour",), "#ffffff", f"Screen colour: {COLOUR_DOC}."),
    "camera": (("enum", ("island", "punch", "dot", "none")), "none", "Camera cut-out."),
    "base": (("num", 0, 80), 0, "A laptop's keyboard deck height in px (0 none)."),
}
_SPECS = {"window": _WINDOW, "terminal": _TERMINAL, "browser": _BROWSER, "device": _DEVICE}
META = ("doc", "kind", "extends", "name")


def _catalogue(spec: Any) -> Json:
    tag = spec[0]
    if tag == "num":
        return {"type": "number", "range": [spec[1], spec[2]]}
    if tag == "enum":
        return {"enum": list(spec[1])}
    if tag == "map":
        return {"type": "mapping", "keys": {k: _catalogue(v) for k, v in spec[1].items()}}
    if tag == "controls":
        return {
            "type": "none | mapping",
            "keys": {k: _catalogue(v) for k, v in CONTROLS_MAP.items()},
        }
    if tag == "skin":
        return {"type": f"{spec[1]} skin name"}
    names = {"colour": "colour", "colours": "list of colours", "shadow": "number 0-1 | none"}
    names |= {"bool": "boolean", "border": "number | mapping"}
    return {"type": names[tag]}


# The catalogue of skin knobs per frame kind: type, range or enum, default and a doc line.
SKIN_KNOBS: dict[str, dict[str, Json]] = {
    kind: {k: {**_catalogue(sp), "default": d, "doc": doc} for k, (sp, d, doc) in knobs.items()}
    for kind, knobs in _SPECS.items()
}


def _colour_ok(value: Any) -> bool:
    from reelspec import palettes
    from reelspec.look import CSS_COLOUR, RAMP_STEP  # look imports the element registry
    from reelspec.templates import THEME_COLORS

    return isinstance(value, str) and bool(
        value in THEME_COLORS
        or RAMP_STEP.fullmatch(value)
        or (CSS_COLOUR.fullmatch(value) and palettes.parse_css(value))
    )


def _check(
    value: Any, spec: Any, path: str, kinds: Mapping[str, str | None], out: list[tuple[str, str]]
) -> Any:
    """`value` with every bad part dropped (`_DROP` for the whole); (path, why) into `out`."""
    tag = spec[0]

    def bad(why: str) -> Any:
        out.append((path, why))
        return _DROP

    if tag == "num":
        number = isinstance(value, int | float) and not isinstance(value, bool)
        if number and math.isfinite(value) and spec[1] <= value <= spec[2]:
            return value
        return bad(f"{value!r} is not a number {spec[1]}-{spec[2]}")
    if tag == "enum":
        return value if value in spec[1] else bad(f"{value!r} is not one of {', '.join(spec[1])}")
    if tag == "bool":
        return value if isinstance(value, bool) else bad(f"{value!r} is not true or false")
    if tag == "colour":
        return value if _colour_ok(value) else bad(f"{value!r} is not {COLOUR_DOC}")
    if tag == "colours":
        if not isinstance(value, list) or len(value) > spec[1]:
            return bad(f"{value!r} is not a list of up to {spec[1]} colours")
        items = [_check(v, ("colour",), f"{path}/{i}", kinds, out) for i, v in enumerate(value)]
        return _DROP if _DROP in items else items
    if tag == "shadow":
        if value == "none":
            return value
        return _check(value, ("num", 0, 1), path, kinds, out)
    if tag == "skin":
        if isinstance(value, str) and kinds.get(value) == spec[1]:
            return value
        return bad(f"{value!r} is not a {spec[1]} skin")
    if tag == "border":
        if not isinstance(value, dict):
            width = _check(value, ("num", 0, 12), path, kinds, out)
            return _DROP if width is _DROP else {"width": width}
        border = {
            "width": ("num", 0, 12),
            "color": ("colour",),
            "style": ("enum", ("solid", "bevel")),
        }
        return _check(value, ("map", border), path, kinds, out)
    if tag == "controls":
        if value == "none" or value is False or value is None:
            return "none"
        return _check(value, ("map", CONTROLS_MAP), path, kinds, out)
    if not isinstance(value, dict):  # map
        return bad(f"{value!r} is not a mapping")
    kept = {}
    for k, v in value.items():
        if k not in spec[1]:
            out.append((f"{path}/{k}", f"unknown key {k!r}; keys: {', '.join(spec[1])}"))
            continue
        got = _check(v, spec[1][k], f"{path}/{k}", kinds, out)
        if got is not _DROP:
            kept[k] = got
    return kept


_DROP = object()


def check_knobs(
    entry: Json, kind: str, kinds: Mapping[str, str | None]
) -> tuple[Json, list[tuple[str, str]]]:
    """A skin entry's knobs with bad ones dropped, and (pointer under the entry, why) for each
    bad one. `kinds` maps every skin name to its kind (for `os`)."""
    out: list[tuple[str, str]] = []
    spec = ("map", {k: sp for k, (sp, _, _) in _SPECS[kind].items()})
    knobs = _check({k: v for k, v in entry.items() if k not in META}, spec, "", kinds, out)
    return knobs, out


def _merge(base: Json, over: Json) -> Json:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _settle(skin: Json) -> Json:
    """Top-level `controls` into the title bar; `none` removes them."""
    bar = dict(skin.get("titlebar", {}))
    controls = skin.get("controls")
    if controls is not None:
        bar["controls"] = (
            controls if controls == "none" else _merge(bar.get("controls", {}), controls)
        )
    if bar.get("controls") == "none":
        del bar["controls"]
    out = {k: v for k, v in skin.items() if k != "controls"}
    return {**out, "titlebar": bar} if "titlebar" in skin or controls is not None else out


def _hex_mix(a: str, b: str, k: float) -> str:
    from reelspec import palettes

    pa, pb = palettes.parse_css(a) or "#000000", palettes.parse_css(b) or "#000000"
    if not (pa.startswith("#") and pb.startswith("#")):
        return pb
    ca = [int(pa[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(pb[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * k + y * (1 - k)):02x}" for x, y in zip(ca, cb, strict=True))


def _roles(board: Json) -> Json:
    """Theme role -> colour: the board's resolved theme, else the default theme."""
    from reelspec.canvas import data_entry
    from reelspec.templates import THEME_COLORS

    theme = board.get("theme")
    flat = theme if isinstance(theme, dict) and "bg" in theme else data_entry("theme", "default")
    roles = {k: flat[k] for k in THEME_COLORS if isinstance(flat.get(k), str)}
    roles.setdefault(
        "line", _hex_mix(roles.get("ink", "#000000"), roles.get("bg", "#ffffff"), 0.22)
    )
    roles.setdefault("shadow", "#000000")
    return roles


def _paint(value: Any, roles: Json) -> Any:
    """Every role and ramp step in a skin as a concrete colour (hex or CSS as given)."""
    from reelspec import palettes
    from reelspec.look import RAMP_STEP
    from reelspec.templates import THEME_COLORS

    if isinstance(value, dict):
        return {k: _paint(v, roles) for k, v in value.items()}
    if isinstance(value, list):
        return [_paint(v, roles) for v in value]
    if isinstance(value, str) and value in THEME_COLORS:
        return roles[value]
    if isinstance(value, str) and RAMP_STEP.fullmatch(value):
        source, step = value.split(".")
        role = {"primary": "accent", "secondary": "accent2", "neutral": "dim"}[source]
        base = palettes.parse_css(roles[role]) or "#808080"
        lch = palettes.to_oklch(base) if base.startswith("#") else (0.6, 0.0, 0.0)
        return palettes.ramp(lch).get(int(step), base)
    return value


def _split(skin: Any) -> tuple[str, Any, Json]:
    """A `skin:` value as (the key that names its base, the name, its own knobs); the key is
    `extends` or `name`, "" for a plain name."""
    if not isinstance(skin, dict):
        return "", skin, {}
    key = "extends" if "extends" in skin else "name"
    return key, skin.get(key), {k: v for k, v in skin.items() if k != key}


def resolve_skins(board: Json, base: Path | None = None) -> "list[Finding]":
    """Put `_skin` on every frame element of `board` (in place); E-SKIN findings for unknown
    names, E-STYLE for a bad knob in a `skin:` mapping and E-PART for one in a
    project skin file (the bad knob is dropped, so the base skin's value stays)."""
    from reelspec.model import Finding, _pointer  # model imports the element registry
    from reelspec.parts import CONFIG, load_project

    skins = _skins()
    sources: dict[str, str] = {}
    if base is not None:
        for name, part in load_project(base).parts.get("skin", {}).items():
            if isinstance(part.entry, dict):
                skins[name] = {**part.entry, "name": name}
                sources[name] = part.source
    out: list[Finding] = []
    kinds = {n: _kind_of(n, skins) for n in skins}
    roles = _roles(board)

    done: dict[str, Json] = {}

    def expand(name: str, seen: tuple[str, ...] = ()) -> Json:
        """A named skin with its `extends` chain merged and its knobs checked (once)."""
        if name in done:
            return done[name]
        entry, kind = skins[name], kinds[name]
        assert kind is not None  # only skins of a known kind are expanded
        parent = entry.get("extends")
        under: Json = {}
        if isinstance(parent, str) and kinds.get(parent) == kind and parent not in seen:
            under = expand(parent, (*seen, name))
        elif parent is not None and name in sources:
            part_error(name, "/extends", f"{parent!r} is not a {kind} skin (or extends itself)")
        knobs, bad = check_knobs(entry, kind, kinds)
        if name in sources:
            for where, why in bad:
                part_error(name, where, why)
        meta = {k: entry[k] for k in ("doc",) if k in entry}
        done[name] = {**_settle(_merge(under, knobs)), **meta, "kind": kind, "name": name}
        return done[name]

    def part_error(name: str, where: str, why: str) -> None:
        rel = sources[name].removeprefix("project ")
        msg = f"{CONFIG}: skin {name} ({rel}) {where.lstrip('/')}: {why}"
        out.append(Finding("", "E-PART", "error", msg))

    for name in sources:
        if kinds[name] is None:
            part_error(name, "/kind", f"{skins[name].get('kind')!r} is not a skin kind")
        else:
            expand(name)  # report a bad project skin once, used or not

    def bad(parts: list[Any], name: str, kind: str, scene: int | None = None) -> None:
        names = ", ".join(n for n, k in kinds.items() if k and kind in ("", k))
        got = kinds.get(name) if isinstance(name, str) else None
        why = f"skin {name!r} is a {got} skin" if got else f"unknown skin {name!r}"
        message = f"{why}; skins: {names}"
        out.append(Finding(_pointer(parts), "E-SKIN", "error", message, scene=scene))

    def tuned(under: Json, own: Json, kind: str, at: list[Any], scene: int | None = None) -> Json:
        """The skin `under` with the knobs `own` over it; E-STYLE for a bad one."""
        skin = dict(under)
        if own:
            knobs, wrong = check_knobs(own, kind, kinds)
            for where, why in wrong:
                msg = f"skin {where.lstrip('/')}: {why}"
                out.append(Finding(_pointer(at) + where, "E-STYLE", "error", msg, scene=scene))
            skin = {**_settle(_merge(skin, knobs)), "name": skin["name"]}
        if skin["name"] in sources:
            skin["source"] = sources[skin["name"]]
        return skin

    at: list[Any] = ["defaults", "skin"]
    key, name, own = _split(board.get("defaults", {}).get("skin"))
    default: Json | None = None
    default_kind = kinds.get(name) if isinstance(name, str) else None
    if default_kind is not None:
        default = tuned(expand(name), own, default_kind, at)
    elif key and name is None:
        why = f"a skin mapping needs `name`; skins: {', '.join(n for n, k in kinds.items() if k)}"
        out.append(Finding(_pointer(at), "E-SKIN", "error", why))
    elif name is not None:
        bad([*at, *([key] if key else [])], name, "")
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            kind = SKINNED.get(el["type"])
            if kind is None:
                continue
            at = ["scenes", i, *parts, "skin"]
            key, given, own = _split(el.get("skin"))
            if given is not None and (not isinstance(given, str) or kinds.get(given) != kind):
                bad([*at, *([key] if key else [])], given, kind, i)
                given = None
            if given is not None:
                under = expand(given)
            elif default is not None and default_kind == kind:
                under = default
            else:
                under = expand(DEFAULT_SKIN[kind])
            skin = tuned(under, own, kind, at, i)
            if kind == "browser":
                window = default if default and default_kind == "window" else expand(skin["os"])
                frame = {k: skin[k] for k in ("radius", "shadow", "border") if k in skin}
                skin = {**skin, "window": {**window, **frame}}
            el["_skin"] = _paint(skin, roles)
    return out


def _kind_of(name: str, skins: dict[str, Json], seen: tuple[str, ...] = ()) -> str | None:
    """A skin's kind: its own `kind`, else its `extends` chain's."""
    entry = skins.get(name)
    if entry is None or name in seen:
        return None
    kind = entry.get("kind")
    if kind is None and isinstance(entry.get("extends"), str):
        return _kind_of(entry["extends"], skins, (*seen, name))
    return kind if kind in _SPECS else None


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
    from reelspec.framing import BAD_IMAGE, broken, content_box, load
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
            if path is None or broken(path):
                continue  # not trimmed, or a bad path or picture the asset step reports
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

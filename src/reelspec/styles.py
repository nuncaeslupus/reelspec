"""Style variety: motion profiles, panel surfaces, the v0.3 transitions, and what a theme
sets on the board.

- `theme.motion.profile` (`soft`, `snappy`, `bouncy`, `typewriter`, `minimal`) sets the
  entrance easing and speed of every template (the page's `pr`, see `runtime/styles.js`),
  the reveal mode the page exposes as `reelspec.profile.reveal`, and the canvas timeline's
  default `ease` (below, before `theme.apply_motion` fills it in).
- `theme.surface` (`soft`, `flat`, `hard`, `glass`, `glow`, `outline`, `pop`) is how panels,
  cards and headings are drawn (`runtime/styles.css`, keyed on `data-surface`).
- Part knobs (v0.6, set through a look; see `look`), drawn by `runtime/styles.js` only when
  given, so themes without them draw as before:
  - `surface: {style, blur (px), opacity (0-1 panel fill), border (a colour role or CSS
    colour), elevation (0-1 shadow depth; 0 none)}`;
  - `shape: {stroke (px border width; 0 none), corner (round, cut, square)}` beside `radius`;
  - `density: {gap (px between a template's blocks), padding (px inside bubbles, pills and
    code), text_scale (zoom of template text)}`;
  - `motion: {speed (entrance speed, 1 = the profile's), stagger (s between the targets of a
    list entry, filled below where an entry sets none), transition}`.
- `theme.transition` and `theme.background` fill `defaults.transition` and `defaults.bg`
  when the board sets none. Built-in theme backgrounds are `motion: none` (a still: GIFs
  stay small); a board's own `defaults.bg` can make them move.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # model and parts import templates, which imports this module
    from reelspec.model import Finding
    from reelspec.parts import Project

Json = dict[str, Any]


@dataclass(frozen=True)
class Profile:
    ease: str  # canvas timeline default (an EASES name)
    reveal: str  # word, line or type: how reveal pacing shows text
    doc: str


MOTION_PROFILES: dict[str, Profile] = {
    "soft": Profile("soft", "line", "Slow sine-eased fades and drifts."),
    "snappy": Profile("out", "word", "Quick expo-out entrances, 0.6x the time."),
    "bouncy": Profile("spring", "word", "Back-out entrances that overshoot and settle."),
    "typewriter": Profile("linear", "type", "Stepped entrances; text types in."),
    "minimal": Profile("out", "line", "Short, plain fades at half the time."),
}
SURFACES = ["soft", "flat", "hard", "glass", "glow", "outline", "pop"]
CORNERS = ["round", "cut", "square"]
NEW_TRANSITIONS = ["push", "iris", "blinds", "flip", "zoom-blur", "pixelate"]
LATER_TRANSITIONS = ["fade-through", "wave"]  # after 0.13; no theme or `style: auto` picks them


def apply_style(board: Json) -> None:
    """Fill `defaults.transition`, `defaults.bg`, `motion.ease` and list entries' `stagger`
    from the resolved theme. Changes `board` in place (resolve's own copy)."""
    theme = board.get("theme") or {}
    fills = {"transition": theme.get("transition"), "bg": theme.get("background")}
    for key, value in fills.items():
        if value is not None and key not in board.get("defaults", {}):
            board.setdefault("defaults", {})[key] = value
    motion = theme.get("motion", {})
    if "profile" in motion and "ease" not in motion:
        theme["motion"] = {**motion, "ease": MOTION_PROFILES[motion["profile"]].ease}
    stagger = motion.get("stagger")
    if stagger is not None:
        from reelspec.elements import timelines_of  # elements imports templates, which imports us
        from reelspec.timing import is_list

        for scene in board["scenes"]:
            for _, entries in timelines_of(scene):
                for entry in entries:
                    if is_list(entry.get("target")):
                        entry.setdefault("stagger", stagger)


# `styles:` and `class:` (v0.6 R43). A rule set maps style keys to values; `styles:` (board,
# scene, or a `styles/` part named by a string) maps selectors to rule sets: an element type,
# `.class`, `#id`, and `variants: {name: rules}` (used as `variant: name`). An element gets
# type < class (in its `class` order) < id < variant < its own `style:` mapping, a scene's
# selector over the board's key by key, as `_style`, which `runtime/styles.js` draws on its
# box. `checklist` and `hand` keep `style:` as their own enum field.
COLOR_VALUE: Json = {
    "type": "string",
    "description": "A theme colour role (accent, panel, ...) or a hex, rgb() or named CSS colour.",
}
PX: Json = {"type": "number", "minimum": 0}
STYLE_KEYS: dict[str, Json] = {
    "radius": {**PX, "description": "Corner radius in px."},
    "stroke": {**PX, "description": "Border width in px (the `line` colour); 0 none."},
    "shadow": {
        "anyOf": [{"const": "none"}, {"type": "number", "minimum": 0, "maximum": 1}],
        "description": "Shadow depth 0-1, or none.",
    },
    "fill": {
        **COLOR_VALUE,
        "description": "Background: a theme colour role or a hex, rgb() or named CSS colour.",
    },
    "color": {
        **COLOR_VALUE,
        "description": "Text colour: a theme colour role or a hex, rgb() or named CSS colour.",
    },
    "font": {
        "type": "string",
        "description": "heading, body, ui, code, or a font family (letters, digits, spaces, -).",
    },
    "padding": {**PX, "description": "Inner padding in px."},
    "opacity": {"type": "number", "minimum": 0, "maximum": 1, "description": "0-1."},
}
TEXT_KEYS = ("color", "font", "opacity")
MEDIA_KEYS = ("radius", "stroke", "shadow", "opacity")
MARK_KEYS = ("opacity",)
BOX_KEYS = tuple(STYLE_KEYS)
_KEYS_BY_NAME = {
    **dict.fromkeys(("text", "math", "footnote", "counter", "model-badge"), TEXT_KEYS),
    **dict.fromkeys(("image", "svg", "html", "logo", "brand-logo", "qr", "chart"), MEDIA_KEYS),
    **dict.fromkeys(
        (
            "cursor",
            "hand",
            "arrow",
            "connector",
            "highlight",
            "sparkle",
            "ripple",
            "group",
            "flow",
            "chart-ref",
            "waveform",
            "icon",
            "person",
            "shape",
            "sticker",
        ),
        MARK_KEYS,
    ),  # fmt: skip
}


def builtin_style_keys(name: str) -> tuple[str, ...]:
    """The style keys a built-in element takes: panels and widgets all, text its colour and
    font, media their frame, marks (drawn in SVG) their opacity."""
    return _KEYS_BY_NAME.get(name, BOX_KEYS)


# A font family the page may write as is (quoted): letters, digits, spaces and hyphens.
SAFE_FAMILY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 -]{0,63}")
FONT_ROLES = ("heading", "body", "ui", "code")


def _bad_value(key: str, value: Any) -> bool:
    """True unless `value` fits the key's schema and, for the keys the page writes into CSS
    text, is a theme colour role or a strict CSS colour (fill, color) or a font role or safe
    family name (font). `runtime/styles.js` checks the same again (the second lock)."""
    from jsonschema import Draft202012Validator

    from reelspec import palettes
    from reelspec.look import CSS_COLOUR  # look imports this module
    from reelspec.templates import THEME_COLORS

    if not Draft202012Validator(STYLE_KEYS[key]).is_valid(value):
        return True
    if key in ("fill", "color"):
        css = CSS_COLOUR.fullmatch(value) and palettes.parse_css(value)
        return not (value in THEME_COLORS or css)
    if key == "font":
        return not (value in FONT_ROLES or SAFE_FAMILY.fullmatch(value))
    return False


class _Styles:
    def __init__(self, found: list[Finding]) -> None:
        self.found = found

    def err(self, pointer: str, message: str) -> None:
        from reelspec.model import Finding

        self.found.append(Finding(pointer, "E-STYLE", "error", message))

    def rules(self, value: Any, at: str, allowed: tuple[str, ...] | None = None) -> Json:
        """The valid keys of one rule set (E-STYLE for the others)."""
        if not isinstance(value, dict):
            self.err(at, "a style rule set is a mapping of style keys")
            return {}
        out: Json = {}
        keys = allowed if allowed is not None else BOX_KEYS
        for key, v in value.items():
            if key not in keys:
                self.err(f"{at}/{key}", f"unknown style key {key!r}; allowed: {', '.join(keys)}")
            elif _bad_value(key, v):
                self.err(f"{at}/{key}", f"bad {key} {v!r}: {STYLE_KEYS[key]['description']}")
            else:
                out[key] = v
        return out

    def block(self, value: Any, at: str, project: Project) -> dict[str, tuple[Json, str]]:
        """A `styles:` block: selector -> (valid rules, pointer of the selector)."""
        from reelspec.elements import ELEMENTS

        if isinstance(value, str):
            part = project.get("style", value)
            if part is None:
                names = ", ".join(project.names("style")) or "none"
                self.err(at, f"no style part {value!r} in the project folder (has: {names})")
                return {}
            value = part.entry
        if not isinstance(value, dict):
            self.err(at, "styles: a mapping of selectors, or a style part name")
            return {}
        out: dict[str, tuple[Json, str]] = {}
        for sel, rules in value.items():
            here = f"{at}/{sel}"
            if sel == "variants":
                if not isinstance(rules, dict):
                    self.err(here, "variants: a mapping of variant names to rule sets")
                    continue
                for name, r in rules.items():
                    out["variant:" + name] = (self.rules(r, f"{here}/{name}"), f"{here}/{name}")
            elif sel.startswith((".", "#")):
                out[sel] = (self.rules(rules, here), here)
            elif sel in ELEMENTS:
                out[sel] = (self.rules(rules, here, ELEMENTS[sel].style_keys), here)
            else:
                self.err(
                    here, f"unknown selector {sel!r}: an element type, .class, #id or variants"
                )
        return out


def _merged(board: dict[str, tuple[Json, str]], scene: dict[str, tuple[Json, str]]) -> Any:
    """A scene's rules over the board's, key by key; the pointer of the nearer one."""
    out = dict(board)
    for sel, (rules, where) in scene.items():
        out[sel] = ({**board.get(sel, ({}, ""))[0], **rules}, where)
    return out


def apply_styles(board: Json, base: Path) -> list[Finding]:
    """Resolve `styles:`, `class:`, `variant:` and an element's own `style:` mapping into its
    `_style` (only when some rule applies). E-STYLE for an unknown selector, key or variant,
    a bad value, a missing style part, or a rule key the element it reaches does not take."""
    from reelspec.elements import ELEMENTS, elements_of
    from reelspec.parts import load_project

    found: list[Finding] = []
    st = _Styles(found)
    project = load_project(base)
    top = st.block(board["styles"], "/styles", project) if "styles" in board else {}
    for i, scene in enumerate(board["scenes"]):
        at = f"/scenes/{i}"
        own = st.block(scene["styles"], f"{at}/styles", project) if "styles" in scene else {}
        rules = _merged(top, own)
        for parts, el in elements_of(scene):
            if not isinstance(el, dict) or el.get("type") not in ELEMENTS:
                continue
            ptr = at + "".join(f"/{p}" for p in parts)
            keys = ELEMENTS[el["type"]].style_keys
            classes = el.get("class", [])
            sels = [
                el["type"],
                *("." + c for c in ([classes] if isinstance(classes, str) else classes)),
            ]
            if "id" in el:
                sels.append("#" + el["id"])
            variant = el.get("variant")
            if variant is not None:
                if "variant:" + variant in rules:
                    sels.append("variant:" + variant)
                else:
                    names = ", ".join(s[8:] for s in rules if s.startswith("variant:")) or "none"
                    st.err(f"{ptr}/variant", f"unknown variant {variant!r}; defined: {names}")
            style: Json = {}
            for sel in sels:
                got, where = rules.get(sel, ({}, ""))
                for key, value in got.items():
                    if key in keys:
                        style[key] = value
                    else:
                        allowed = ", ".join(keys)
                        msg = f"{el['type']} takes no style key {key!r}; allowed: {allowed}"
                        st.err(f"{where}/{key}", msg)
            if el["type"] not in ("checklist", "hand") and "style" in el:
                style |= st.rules(el["style"], f"{ptr}/style", keys)
            if style:
                el["_style"] = style
    return list({(f.pointer, f.message): f for f in found}.values())

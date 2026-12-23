"""Looks (v0.6, R36): a theme with dials, parts and knobs, resolved to today's flat theme.

```yaml
theme:
  name: calm                 # the theme (or `extends`); a plain string still works
  tone: dark                 # dials: tone, contrast, energy, roundness, density, depth, texture
  energy: 0.3
  palette: ocean             # parts: a name, a file path or an inline object
  type: { heading: "google:Fraunces:600" }
  shape: { radius: 20 }
  accent: "#ff8a00"          # a knob given inline: any flat theme key
```

- Order, last wins: the theme's keys -> dials -> parts -> knobs given inline -> the scene's
  `theme:` -> the element's `style`. The result is the flat theme of v0.5 (`bg`, ...,
  `fonts`, `motion`, `background`, `surface`, `radius`, `transition`), so the 12 old theme
  names resolve to exactly their v0.5 keys.
- `name` is the theme in a look (an object with a dial or a part) or when it names a
  built-in theme; otherwise, beside `extends` or alone, it is a brand kit's label as in v0.5.
- Dials: a theme's `dial_map` gives per dial the knob paths and their values from dial 0 to
  1 (`energy: {transition: [fade, push], motion.profile: [soft, snappy]}`): numbers are
  interpolated, other values picked by position; an enum dial (`tone`, `contrast`,
  `density`) sits at its index, a number dial also takes `DIAL_WORDS`
  (low, medium, high); a null value removes the knob (the built-in look). `dials`
  holds the theme's defaults. A dial the theme does not map moves `DIAL_MAP`'s knobs, so a
  dial means the same everywhere: contrast -> panel stroke, energy -> motion speed,
  roundness -> radius (`RADIUS_BOUNDS`), density -> gap, padding and text scale, depth ->
  surface elevation, texture -> background grain. `tone` picks the palette's derivation;
  without one it follows the theme's `bg` (dark below L 0.5).
- Parts: `palette` (a built-in name, a palette file, or an object with `primary`; see
  `palettes`) sets the colour roles; `type` a type set, scale, weight and fonts by role
  (see `typesets`); `shape` sets `radius`, and `stroke` and `corner` under `shape`;
  `surface` (`{style, blur, opacity, border, elevation}`) and `density` (`{gap, padding,
  text_scale}`) stay objects under their names (a plain `surface: glass` is the style;
  knobs: `styles`). A theme's own parts sit under the dials. A v0.4 `palette: {bg, ink,
  ...}` stays a kit's own colours (see `theme`).
- A palette with `bg` (a brand-coloured ground) replaces the `background` of the theme
  it is given over with that solid colour; a `background` given beside it stays.
- `motion.transition` becomes the theme's `transition`.
- Project parts (see `parts`): a theme, palette, type set (`type: {set: NAME}`) or
  background name from the board's project folder wins over a built-in of that name; a
  project theme may `extends` another project theme. A background name (project part or
  type, see `backgrounds.named`) becomes its object, with an I-LOOK line.
- A scene's `theme:` is a look over the board's: its keys, dials and parts win there. The
  scene keeps the colours, `radius` and `fonts` that differ (the page sets them on the scene),
  its `background` and `transition` unless it sets `bg` or `transition`; with its own
  colours its background's theme tokens become those colours. `surface`, `motion`,
  `density` and the shape knobs but `radius` are per board: setting them in a scene is
  `E-PART`.
- `I-LOOK` (info), for a look: the theme and dials at `/theme`, then one line per part with
  its source; a scene's look is one line, and scenes with the same look share it.
  `E-PART`: an unknown palette or a knob a part does not take, with the knobs it
  takes. `E-THEME` as in `theme`, at `/theme/name` or `/theme/extends`.
- The page writes the flat theme into CSS, so every value passes one check (`check_flat`)
  before it is returned, and a theme's `dial_map` values when the theme loads: colour roles
  a strict CSS colour, numbers finite within their bounds, enums in their enum, any other
  string free of `; { } < >` and quotes. A bad value is `E-PART` at where it came from (the
  `dial_map` entry when known) and dropped.
"""

import copy
import math
import re
from collections.abc import Collection
from pathlib import Path
from typing import Any

import yaml

from reelspec import palettes, plugins, typesets
from reelspec.backgrounds import BACKGROUNDS, named
from reelspec.canvas import registry_names
from reelspec.model import Finding
from reelspec.parts import SUFFIXES, Project, load_project
from reelspec.styles import CORNERS, MOTION_PROFILES, SURFACES
from reelspec.templates import (
    DIAL_WORDS,
    DIALS,
    DRAWSPEC_COLORS,
    EASES,
    THEME_COLORS,
    TRANSITIONS,
)
from reelspec.theme import (
    FILE_SUFFIXES,
    MERGED,
    UNDER_PALETTE,
    FileOf,
    ThemeError,
    aliases,
    expand,
    merge,
)

Json = dict[str, Any]
PART_KNOBS = {
    "type": typesets.KNOBS,
    "shape": ("radius", "stroke", "corner"),
    "surface": ("style", "blur", "opacity", "border", "elevation"),
    "density": ("gap", "padding", "text_scale"),
}
KNOB_ENUMS = {("surface", "style"): SURFACES, ("shape", "corner"): CORNERS}
# Numeric knobs and their (low, high) bounds, None for open; the page writes them into CSS,
# so anything else is E-PART here (and dropped again by styles.js).
KNOB_BOUNDS: dict[tuple[str, str], tuple[float, float | None]] = {
    ("surface", "blur"): (0, None),
    ("surface", "opacity"): (0, 1),
    ("surface", "elevation"): (0, 1),
    ("shape", "radius"): (0, None),
    ("shape", "stroke"): (0, None),
    ("density", "gap"): (0, None),
    ("density", "padding"): (0, None),
    ("density", "text_scale"): (0.5, 2),
}
# a CSS colour the page may write as is: hex, rgb()/rgba() of numbers, or a bare name
CSS_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}|rgba?\([0-9.,%\s/]+\)|[a-zA-Z]+")
RAMP_STEP = re.compile(rf"(?:{'|'.join(palettes.SOURCES)})\.\d+")
# what the page sets on a scene's element
SCENE_KEYS = (*THEME_COLORS, "brandGround", "radius", "fonts", "type_scale", "type_weights")
PER_BOARD = ("surface", "motion", "density")
RADIUS_BOUNDS = (0, 32)
# What each dial moves unless the theme's `dial_map` maps that dial itself; a null value
# leaves the built-in look ("normal"). `tone` picks the palette's derivation.
DIAL_MAP: Json = {
    "contrast": {"shape.stroke": [0, None, 2]},
    "energy": {"motion.speed": [0.7, 1, 1.6]},
    "roundness": {"radius": list(RADIUS_BOUNDS)},
    "density": {
        "density.gap": [10, None, 30],
        "density.padding": [10, None, 26],
        "density.text_scale": [0.92, None, 1.08],
    },
    "depth": {"surface.elevation": [0, 1]},
    "texture": {"background.grain": [0, 0.3]},
}
DEFAULT_COLORS = ("bg", "accent", "accent2", "panel")  # backgrounds.js, for colors not given
TOKENS = {**{c: c for c in THEME_COLORS}, **DRAWSPEC_COLORS, "card": "panel"}
# A string the page may write into CSS where no stricter check applies (fonts, background
# knobs, other keys): nothing that can end a declaration, a rule or the style element.
CSS_SAFE = re.compile(r"[^;{}<>\"'\\\n\r]*")
BG_WORD = re.compile(r"[A-Za-z0-9_. -]*")
MOTION_NUMBERS = {"speed": 0.0, "scale_in": 0.0, "cursor_speed": 0.0, "stagger": None}
ACTION_DUR = re.compile(r"[a-z][a-z0-9-]*( \d+(\.\d+)?)?")


def _palette_part(value: Any) -> bool:
    return isinstance(value, str) or (isinstance(value, dict) and "primary" in value)


def _is_part(key: str, value: Any) -> bool:
    return key in PART_KNOBS and isinstance(value, dict)


def _is_dial(key: str, value: Any) -> bool:
    return key in DIALS and not isinstance(value, dict)


def dial_value(dial: str, value: Any) -> Any:
    """A number dial's word (`high`) as its number; any other value as given."""
    return DIAL_WORDS.get(value, value) if DIALS[dial] is None and isinstance(value, str) else value


def _is_look(obj: Json) -> bool:
    return any(_is_dial(k, v) or _is_part(k, v) for k, v in obj.items()) or _palette_part(
        obj.get("palette")
    )


def selector(obj: Json, project_themes: Collection[str] = ()) -> str | None:
    """The key that names the theme: `extends`, else `name` in a look or naming a built-in
    or project theme."""
    if "extends" in obj:
        return "extends"
    name = obj.get("name")
    themes = (*registry_names()["theme"], *project_themes)
    if isinstance(name, str) and (_is_look(obj) or name in themes):
        return "name"
    return None


def _position(dial: str, value: Any) -> float:
    options = DIALS[dial]
    return options.index(value) / (len(options) - 1) if options else float(value)


def _at(values: list[Any], pos: float) -> Any:
    if all(isinstance(v, int | float) for v in values) and len(values) > 1:
        i = min(int(pos * (len(values) - 1)), len(values) - 2)
        frac = pos * (len(values) - 1) - i
        out = values[i] + (values[i + 1] - values[i]) * frac
        return round(out, 6)
    return values[round(pos * (len(values) - 1))]


def _set(flat: Json, path: str, value: Any) -> None:
    """Set a knob path; null removes it (the built-in look). A surface name becomes its
    `style`; a background that is a colour, or none, takes no knobs."""
    *heads, last = path.split(".")
    for head in heads:
        node = flat.get(head)
        if head == "surface" and isinstance(node, str):
            node = flat[head] = {"style": node}
        if node is None and head != "background":
            node = flat[head] = {}
        if not isinstance(node, dict):
            return
        flat = node
    if value is None:
        flat.pop(last, None)
    else:
        flat[last] = value


def _number(value: Any, low: float, high: float | None = None, strict: bool = False) -> bool:
    if not isinstance(value, int | float) or isinstance(value, bool) or not math.isfinite(value):
        return False
    return (value > low if strict else value >= low) and (high is None or value <= high)


def _colour(value: Any) -> bool:
    return isinstance(value, str) and bool(
        CSS_COLOUR.fullmatch(value) and palettes.parse_css(value)
    )


def _value_error(path: str, value: Any) -> str | None:
    """Why `value` may not sit at the flat theme's knob `path` (`bg`, `radius`,
    `surface.blur`, `background.colors`, ...), else None. The page writes these into CSS, so
    this is the one check every value a theme, a dial map or a knob gives passes."""
    if value is None:
        return None
    if isinstance(value, dict):
        for key, sub in value.items():
            if (bad := _value_error(f"{path}.{key}", sub)) is not None:
                return bad
        return None
    head, _, rest = path.partition(".")
    if head in THEME_COLORS and not rest:
        if not _colour(value):
            return f"{path} {value!r} is not a hex, rgb()/rgba() or named CSS colour"
    elif path == "radius":
        if not _number(value, 0):
            return f"radius {value!r} is not a number >= 0"
    elif path in ("transition", "motion.transition"):
        if value not in TRANSITIONS:
            return f"{path} {value!r} is not one of: {', '.join(TRANSITIONS)}"
    elif head in PART_KNOBS and head != "type":
        if not rest:
            if head == "surface" and value in SURFACES:
                return None
            return f"{head} {value!r} is not knobs ({', '.join(PART_KNOBS[head])})"
        enum = KNOB_ENUMS.get((head, rest))
        if rest not in PART_KNOBS[head]:
            return f"{head} takes no knob {rest!r}; knobs: {', '.join(PART_KNOBS[head])}"
        if enum is not None and value not in enum:
            return f"{head} {rest} {value!r} is not one of: {', '.join(enum)}"
        return _knob_error(head, rest, value)
    elif head == "motion" and rest:
        return _motion_error(rest, value)
    elif head == "background":
        return _background_error(path, rest, value)
    elif isinstance(value, list):
        for item in value:
            if (bad := _value_error(path, item)) is not None:
                return bad
    elif isinstance(value, float) and not math.isfinite(value):
        return f"{path} {value!r} is not a finite number"
    elif isinstance(value, str) and not CSS_SAFE.fullmatch(value):
        return f"{path} {value!r} holds a character CSS cannot take (; {{ }} < > quotes)"
    return None


def _motion_error(knob: str, value: Any) -> str | None:
    if knob == "profile" and value not in MOTION_PROFILES:
        return f"motion profile {value!r} is not one of: {', '.join(MOTION_PROFILES)}"
    if knob == "ease" and value not in EASES:
        return f"motion ease {value!r} is not one of: {', '.join(EASES)}"
    if knob in ("enter", "exit") and not (isinstance(value, str) and ACTION_DUR.fullmatch(value)):
        return f"motion {knob} {value!r} is not an action and its seconds ('fade-in 0.3')"
    if knob in MOTION_NUMBERS and not _number(value, 0, strict=MOTION_NUMBERS[knob] == 0.0):
        return f"motion {knob} {value!r} is not a number > 0" + (
            "" if MOTION_NUMBERS[knob] == 0.0 else " (or 0)"
        )
    return None


def _background_error(path: str, knob: str, value: Any) -> str | None:
    if not knob:  # a plain background: a colour, a token or a background name
        ok = isinstance(value, str) and (
            value in TOKENS or value in BACKGROUNDS or _colour(value) or RAMP_STEP.fullmatch(value)
        )
        return None if ok else f"background {value!r} is not a colour or a background name"
    if knob == "colors":
        items = value if isinstance(value, list) else [value]
        for c in items:
            if not (isinstance(c, str) and (c in TOKENS or RAMP_STEP.fullmatch(c) or _colour(c))):
                return (
                    f"background colour {c!r} is not a theme colour role, a palette ramp step"
                    " or a hex, rgb() or named CSS colour"
                )
        return None
    if knob == "type" and value not in BACKGROUNDS:
        return f"background type {value!r} is not one of: {', '.join(BACKGROUNDS)}"
    if isinstance(value, list):
        bad = next((v for v in value if _background_error(path, knob, v)), None)
        return None if bad is None else _background_error(path, knob, bad)
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return None if math.isfinite(value) else f"{path} {value!r} is not a finite number"
    if not (isinstance(value, str) and (BG_WORD.fullmatch(value) or _colour(value))):
        return f"{path} {value!r} is not a number, a word or a CSS colour"
    return None


def _leaves(path: str, value: Any) -> list[tuple[str, Any]]:
    if isinstance(value, dict) and path.partition(".")[0] in (
        *PART_KNOBS,
        "motion",
        "fonts",
        "background",
    ):
        return [leaf for k, v in value.items() for leaf in _leaves(f"{path}.{k}", v)]
    return [(path, value)]


def _drop(flat: Json, path: str) -> None:
    *heads, last = path.split(".")
    for head in heads:
        flat = flat.get(head)  # type: ignore[assignment]
        if not isinstance(flat, dict):
            return
    flat.pop(last, None)


def _check_dial_map(dial_map: Any, at: str, ref: Any = None) -> tuple[Json, list[Finding]]:
    """A theme's `dial_map` without the knob paths whose values the page could not take,
    and an E-PART per dropped path (checked when the theme loads)."""
    if not isinstance(dial_map, dict):
        return {}, [Finding(f"{at}/dial_map", "E-PART", "error", "dial_map is not an object")]
    out: Json = {}
    found: list[Finding] = []
    for dial, knobs in dial_map.items():
        if not isinstance(knobs, dict):
            msg = f"dial_map {dial} is not an object of knob paths"
            found.append(Finding(f"{at}/dial_map/{dial}", "E-PART", "error", msg))
            continue
        kept: Json = {}
        for path, values in knobs.items():
            where = f"{at}/dial_map/{dial}/{path}"
            if not isinstance(values, list) or not values:
                msg = f"dial_map {dial} {path}: not a list of values from dial 0 to 1"
                found.append(Finding(where, "E-PART", "error", msg))
                continue
            bad = next((b for v in values if (b := _value_error(str(path), v))), None)
            if bad is not None:
                msg = f"theme {ref} dial_map {dial}: {bad}; dropped"
                found.append(Finding(where, "E-PART", "error", msg))
                continue
            kept[path] = values
        out[dial] = kept
    return out, found


def check_flat(flat: Json, at: str, origins: dict[str, str] | None = None) -> list[Finding]:
    """The choke point: drop from the resolved flat theme every value the page could not
    write into CSS as is, with an E-PART at where it came from (`origins`: knob path -> the
    dial map entry that set it)."""
    origins = origins or {}
    found: list[Finding] = []
    for key, value in list(flat.items()):
        for path, leaf in _leaves(key, value):
            bad = _value_error(path, leaf)
            if bad is None:
                continue
            where = next(
                (origins[p] for p in (path, *_prefixes(path)) if p in origins),
                f"{at}/{path.replace('.', '/')}",
            )
            found.append(Finding(where, "E-PART", "error", f"{bad}; dropped"))
            _drop(flat, path)
    return found


def _prefixes(path: str) -> list[str]:
    parts = path.split(".")
    return [".".join(parts[:i]) for i in range(len(parts) - 1, 0, -1)]


def _tone(flat: Json, dials: Json) -> str:
    if "tone" in dials:
        return str(dials["tone"])
    bg = palettes.parse_css(flat.get("bg"))
    return "dark" if bg and palettes.to_oklch(bg)[0] < 0.5 else "light"


def _expand(
    ref: str, base: Path, file_of: FileOf, project: Project, seen: tuple[str, ...] = ()
) -> Json:
    """The theme `ref` names, expanded: a project theme (see `parts`) over what it extends,
    else a built-in or a theme file (see `theme`)."""
    part = project.get("theme", ref)
    if part is None:
        return expand({"extends": ref}, base, file_of)
    if ref in seen:
        raise ThemeError(f"theme {ref!r} extends itself: {' -> '.join((*seen, ref))}")
    own = aliases({k: v for k, v in part.entry.items() if k not in ("doc", "tags")})
    parent = own.pop("extends", None)
    return merge(_expand(parent, base, file_of, project, (*seen, ref)), own) if parent else own


def _beside(name: str, base: Path, file_of: FileOf) -> str | None:
    """`palettes/NAME.yaml` beside the board, which a palette name finds without a
    `reelspec.toml`; like a project part, it wins over a built-in."""
    refs = (f"palettes/{name}{suffix}" for suffix in SUFFIXES)
    return next((ref for ref in refs if file_of(base, ref)[0] is not None), None)


def _palette(
    value: Any, base: Path, file_of: FileOf, at: str, project: Project
) -> tuple[Json | None, str, list[Finding]]:
    """The palette entry a part names, its source, and E-PART or E-PALETTE."""
    part = project.get("palette", value)
    is_file = isinstance(value, str) and (value.endswith(FILE_SUFFIXES) or "/" in value)
    named_file = isinstance(value, str) and part is None and not is_file
    beside = _beside(value, base, file_of) if named_file else None
    shadow: list[Finding] = []
    if isinstance(value, dict):
        entry, source = value, "inline"
    elif part is not None:
        entry, source = part.entry, f"{value} ({part.source})"
    elif is_file or beside:
        value = beside or value
        path, why = file_of(base, value)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) if path else None
        except (yaml.YAMLError, UnicodeDecodeError) as exc:
            data, why = None, str(exc)
        one = next(iter(data.values())) if isinstance(data, dict) and len(data) == 1 else None
        if not isinstance(one, dict):
            msg = f"palette file {value} does not load: {why or 'one named palette expected'}"
            return None, "", [Finding(at, "E-PART", "error", msg)]
        entry, source = one, f"file {value}"
        if beside and Path(value).stem in palettes.builtin_names():
            msg = f"{value} shadows the built-in palette {Path(value).stem}"
            shadow = [Finding(at, "I-SHADOW", "info", msg)]
    elif value in palettes.builtin_names():
        entry, source = palettes.builtin(value), "built-in"
    else:
        msg = (
            f"unknown palette {value!r}: no palettes/{value}.yaml beside the board;"
            f" built-in: {', '.join(palettes.builtin_names())}"
        )
        return None, "", [Finding(at, "E-PART", "error", msg)]
    found = palettes.check_palette(entry, at)
    return (None if found else entry), source, found or shadow


def _layer(
    under: Json,
    own: Json,
    dial_map: Json,
    dials: Json,
    base: Path,
    file_of: FileOf,
    at: str,
    project: Project,
) -> tuple[Json, Json, list[Finding], list[Finding]]:
    """`own` (dials, parts, knobs) over the flat theme `under`: the flat theme, the dials in
    force, the errors and the I-LOOK lines of the parts."""
    flat = copy.deepcopy(under)
    palette = flat.pop("palette", None)
    over_bg = flat.pop(UNDER_PALETTE, False) or _palette_part(own.get("palette"))
    theme_parts = {p: flat.pop(p) for p in PART_KNOBS if isinstance(flat.get(p), dict)}
    errors, info = _apply_parts(
        flat, theme_parts, at, project
    )  # the theme's parts: under the dials
    dials = {**dials, **{d: own[d] for d in DIALS if d in own and _is_dial(d, own[d])}}
    dials = {d: dial_value(d, v) for d, v in dials.items()}
    origins: dict[str, str] = {}
    for dial, knobs in {**DIAL_MAP, **dial_map}.items():
        if dial in dials:
            for path, values in knobs.items():
                _set(flat, path, _at(values, _position(dial, dials[dial])))
                if dial in dial_map:
                    origins[path] = f"{at}/dial_map/{dial}/{path}"
    if _palette_part(own.get("palette")):
        palette = own["palette"]
    entry: Json | None = None
    if palette is not None:
        entry, source, found = _palette(palette, base, file_of, f"{at}/palette", project)
        errors += found
        if entry is not None:
            tone = _tone(flat, dials)
            roles, found = palettes.derive(entry, tone)
            errors += [Finding(f"{at}/palette", f.code, f.severity, f.message) for f in found]
            flat |= roles
            if "bg" in entry:
                flat["brandGround"] = True  # the page picks what is drawn on an accent
            if "bg" in entry and over_bg:  # the ground itself shows
                under_bg = flat.get("background")
                grain = under_bg.get("grain") if isinstance(under_bg, dict) else None
                flat["background"] = {"type": "solid", "colors": ["bg"]}
                if grain is not None:
                    flat["background"]["grain"] = grain
            what = f"{palette} (built-in)" if source == "built-in" else source
            info.append(Finding(f"{at}/palette", "I-LOOK", "info", f"palette {what}, tone {tone}"))
    found, more = _apply_parts(flat, {p: v for p, v in own.items() if _is_part(p, v)}, at, project)
    errors += found
    info += more
    border = flat["surface"].get("border") if isinstance(flat.get("surface"), dict) else None
    if entry is not None and isinstance(border, str) and RAMP_STEP.fullmatch(border):
        flat["surface"] = {**flat["surface"], "border": palettes.resolve_color(border, entry, tone)}
    for key, value in own.items():
        if _is_dial(key, value) or _is_part(key, value):
            continue
        if key == "palette" and _palette_part(value):
            continue
        if key == "surface" and isinstance(flat.get(key), dict):
            value = {**flat[key], "style": value}  # a surface name keeps the theme's knobs
        both = key in MERGED and isinstance(flat.get(key), dict) and isinstance(value, dict)
        flat[key] = flat[key] | value if both else value
    if isinstance(flat.get("motion"), dict) and "transition" in flat["motion"]:
        flat["transition"] = flat["motion"].pop("transition")
    name = flat.get("background")
    obj, source, why = named(name, project)
    if why:
        msg = f"{source}: background {name} is not a background: {why}"
        errors.append(Finding(f"{at}/background", "E-PART", "error", msg))
        flat.pop("background")
    elif source:
        flat["background"] = obj
        what = plugins.OWNERS.get(("background", str(name)), plugins.BUILTIN)
        what = what if source == "type" else source
        info.append(Finding(f"{at}/background", "I-LOOK", "info", f"background {name} ({what})"))
    errors += check_flat(flat, at, origins)
    return flat, dials, errors, info


def _apply_parts(
    flat: Json, parts: Json, at: str, project: Project
) -> tuple[list[Finding], list[Finding]]:
    """Each part's knobs onto `flat`: fonts by role, `radius` (other shape knobs under
    `shape`), surface and density knobs under their name; E-PART for a knob or value a part
    does not take, and an I-LOOK line per part."""
    errors: list[Finding] = []
    info: list[Finding] = []
    for part, knobs in parts.items():
        allowed = PART_KNOBS[part]
        known = {}
        for key, value in knobs.items():
            enum = KNOB_ENUMS.get((part, key))
            if key not in allowed:
                msg = f"{part} takes no knob {key!r}; knobs: {', '.join(allowed)}"
            elif enum is not None and value not in enum:
                msg = f"{part} {key} {value!r} is not one of: {', '.join(enum)}"
            elif (bad := _knob_error(part, key, value)) is not None:
                msg = bad
            else:
                known[key] = value
                continue
            errors.append(Finding(f"{at}/{part}/{key}", "E-PART", "error", msg))
        if not known:
            continue
        line = f"{part} inline: {', '.join(known)}"
        if part == "type":
            keys, whole, found, line = typesets.apply(known, f"{at}/type", project)
            errors += found
            fonts_of = keys.pop("fonts", {})
            flat["fonts"] = fonts_of if whole else {**flat.get("fonts", {}), **fonts_of}
            flat |= keys
        elif part == "shape":
            if "radius" in known:
                flat["radius"] = known.pop("radius")
            if known:
                flat["shape"] = {**flat.get("shape", {}), **known}
        else:
            under = flat.get(part)
            under = {"style": under} if isinstance(under, str) else under or {}
            flat[part] = {**under, **known}
        info.append(Finding(f"{at}/{part}", "I-LOOK", "info", line))
    return errors, info


def _knob_error(part: str, key: str, value: Any) -> str | None:
    """Why `value` is no good for a numeric knob or `surface.border`, else None."""
    bounds = KNOB_BOUNDS.get((part, key))
    if bounds is not None:
        low, high = bounds
        number = isinstance(value, int | float) and not isinstance(value, bool)
        if number and math.isfinite(value) and low <= value and (high is None or value <= high):
            return None
        span = f"{low}-{high}" if high is not None else f">= {low}"
        return f"{part} {key} {value!r} is not a number {span}"
    if (part, key) == ("surface", "border"):
        ok = isinstance(value, str) and (
            value in THEME_COLORS
            or RAMP_STEP.fullmatch(value)
            or (CSS_COLOUR.fullmatch(value) and palettes.parse_css(value))
        )
        if not ok:
            return (
                f"surface border {value!r} is not a theme colour role, a palette ramp step"
                " (primary.300) or a hex, rgb() or named CSS colour"
            )
    return None


def resolve_look(
    raw: Any,
    base: Path,
    file_of: FileOf,
    at: str = "/theme",
    over: tuple[Json, Json, Json] | None = None,
    project: Project | None = None,
) -> tuple[Json, Json, Json, list[Finding]]:
    """The flat theme of a theme or look `raw`, the theme's dial map, the dials in force, and
    findings. `over` is the board's (flat, dial map, dials) a scene's look sits on; `project`
    the board's project parts (see `parts`)."""
    project = project or Project()
    obj: Json = {"name": raw} if isinstance(raw, str) else dict(raw)
    key = "name" if isinstance(raw, str) else selector(obj, project.names("theme"))
    ref = obj.get(key) if key else None
    own = aliases({k: v for k, v in obj.items() if k != key})
    found: list[Finding] = []
    map_errors: list[Finding] = []
    if ref is None and over is not None:
        under, dial_map, dials = over
    else:
        try:
            under = _expand(ref, base, file_of, project) if ref else {}
        except ThemeError as exc:
            found.append(
                Finding(at if isinstance(raw, str) else f"{at}/{key}", "E-THEME", "error", str(exc))
            )
            if isinstance(raw, str):
                return {}, {}, {}, found
            under = {}
        dial_map, map_errors = _check_dial_map(under.pop("dial_map", {}), at, ref)
        dials = {
            **under.pop("dials", {}),
            **{d: under.pop(d) for d in DIALS if d in under and _is_dial(d, under[d])},
        }
    flat, dials, errors, info = _layer(under, own, dial_map, dials, base, file_of, at, project)
    errors = map_errors + errors
    part = project.get("theme", ref)
    shown = _is_look(obj) or part is not None  # a project theme names its source, look or not
    if shown and not found:
        builtin = "built-in" if ref in registry_names()["theme"] else f"file {ref}"
        source = (part.source if part else builtin) if ref else "inline"
        head = f"theme {ref} ({source})" if ref else f"theme ({'board' if over else 'inline'})"
        parent = part.entry.get("extends") if part else None
        while (up := project.get("theme", parent)) is not None and parent != ref:
            head += f", extends {parent} ({up.source})"
            parent = up.entry.get("extends")
        maps = {**DIAL_MAP, **dial_map}
        moved = [
            f"{d} {dials[d]} -> {', '.join(maps[d]) if d in maps else 'no knob'}"
            for d in DIALS
            if d in dials
        ]
        info.insert(
            0,
            Finding(at, "I-LOOK", "info", head + (f"; dials: {'; '.join(moved)}" if moved else "")),
        )
    named_bg = [f for f in info if f.pointer == f"{at}/background"]  # a name, look or not
    return flat, dial_map, dials, found + errors + (info if shown else named_bg)


def _tokens(bg: Any, flat: Json) -> Any:
    """A background with its theme tokens as `flat`'s colours (a scene's own colours)."""

    def hex_of(c: Any) -> Any:
        return flat.get(TOKENS[c], c) if isinstance(c, str) and c in TOKENS else c

    if bg == "plain":
        return {"type": "solid", "colors": [hex_of("bg")]}
    if not isinstance(bg, dict):
        return hex_of(bg)
    given = list(bg.get("colors", []))
    return {**bg, "colors": [hex_of(c) for c in given + list(DEFAULT_COLORS[len(given) :])]}


def _scene(
    scene: Json,
    i: int,
    board: Json,
    look: tuple[Json, Json, Json],
    base: Path,
    file_of: FileOf,
    project: Project,
) -> tuple[Json, list[Finding]]:
    at = f"/scenes/{i}/theme"
    raw = scene["theme"]
    flat, _, _, found = resolve_look(raw, base, file_of, at, look, project)
    top = look[0]
    out = {k: v for k, v in scene.items() if k != "theme"}
    if isinstance(raw, dict):
        msg = "is per board; set it in the board's theme"
        found += [
            Finding(f"{at}/{k}", "E-PART", "error", f"{k} {msg}") for k in PER_BOARD if k in raw
        ]
        shape = raw.get("shape")
        found += [
            Finding(f"{at}/shape/{k}", "E-PART", "error", f"shape {k} {msg}")
            for k in (shape if isinstance(shape, dict) else {})
            if k in PART_KNOBS["shape"] and k != "radius"
        ]
    own = {k: flat[k] for k in SCENE_KEYS if k in flat and flat[k] != top.get(k)}
    if flat.get("transition") not in (None, top.get("transition")):
        out.setdefault("transition", flat["transition"])
    new_bg = flat.get("background") if flat.get("background") != top.get("background") else None
    colours = own.keys() & set(THEME_COLORS)
    if colours or new_bg is not None:
        bg = (
            out.get("bg")
            or new_bg
            or board.get("defaults", {}).get("bg")
            or top.get("background")
            or "plain"
        )
        out["bg"] = _tokens(bg, flat) if colours else bg
    if own:
        out["theme"] = own
    return out, found


def resolve_theme(board: Json, base: Path, file_of: FileOf) -> tuple[Json, list[Finding]]:
    """The board with its theme as one flat object, each scene's `theme:` resolved over it,
    and the findings (E-THEME, E-PART, E-PALETTE, I-LOOK, and the project's E-PART and
    I-SHADOW)."""
    project = load_project(base)
    raw = board.get("theme")
    if raw is None and not any("theme" in s for s in board.get("scenes", [])):
        return board, project.findings
    flat, dial_map, dials, found = resolve_look(raw or {}, base, file_of, project=project)
    found = project.findings + found
    scenes = []
    looks: dict[str, list[str]] = {}  # a scene look's I-LOOK text -> the scenes that have it
    for i, scene in enumerate(board.get("scenes", [])):
        if "theme" in scene:
            scene, more = _scene(scene, i, board, (flat, dial_map, dials), base, file_of, project)
            found += [f for f in more if f.code != "I-LOOK"]
            if lines := [f.message for f in more if f.code == "I-LOOK"]:
                looks.setdefault("; ".join(lines), []).append(f"/scenes/{i}")
        scenes.append(scene)
    for text, at in looks.items():
        also = f" (also {', '.join(at[1:])})" if at[1:] else ""
        found.append(Finding(f"{at[0]}/theme", "I-LOOK", "info", text + also))
    return {**board, "theme": flat, "scenes": scenes}, found

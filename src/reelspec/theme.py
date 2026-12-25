"""Themes: an inline object, a built-in name or a theme file, each of which may `extends`.

- Built-ins are the entries of `themes/*.yaml` (`default`, `calm`, the v0.3 looks in
  `styles.yaml`). A theme file is a YAML or JSON theme object, a path relative to the
  storyboard and confined to its directory like any asset; a string that ends in `.yaml`,
  `.yml` or `.json`, or holds a `/`, is a path, any other string a name.
- Merging: the extending theme's keys win; `fonts`, `motion`, `brand`, `dials` and `dial_map`
  merge key by key.
- `palette: {bg, ink, ...}` (a v0.4 brand kit's colours, its roles) is the flat colour keys,
  nested; a brand kit is a theme with a `brand` block (see `brand`). A palette name, file or
  object with `primary` is a v0.6 palette part, and `motion: snappy` is `{profile: snappy}`;
  `look` resolves parts and dials over what this module merges.
- drawspec's names (colours `ground`, `rule`; fonts `sans`, `serif`, `mono`) become
  reelspec's, unless the same layer sets reelspec's own key, so one brand file serves both.
- `E-THEME` (raised as `ThemeError`, reported by `look`): an unknown name, a theme file
  that is missing, not YAML, or not a theme object, or an `extends` cycle.
- Motion: timeline entries without `ease` take `motion.ease`; entries of the `enter` or
  `exit` action (`fade-in 0.3`) without `dur` take its seconds; `scale-in` entries without
  `from` start at `motion.scale_in` (calm: 0.96, the small scale-in of a modal).
"""

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from reelspec.actions import ACTIONS
from reelspec.canvas import data_entry, registry_names
from reelspec.elements import timelines_of
from reelspec.kits import own_theme
from reelspec.templates import DRAWSPEC_COLORS, DRAWSPEC_FONTS, build_schema

Json = dict[str, Any]
FileOf = Callable[[Path, str], tuple[Path | None, str]]

FILE_SUFFIXES = (".yaml", ".yml", ".json")
MERGED = ("fonts", "motion", "brand", "dials", "dial_map")
UNDER_PALETTE = "_under_palette"
PALETTE_SOURCES = {"primary", "secondary", "neutral", "accents", "roles"}


class ThemeError(Exception):
    """A theme or `extends` reference that names nothing loadable."""


@cache
def _compiled(defs: str) -> Draft202012Validator:
    return Draft202012Validator({"$defs": json.loads(defs), "$ref": "#/$defs/theme"})


def _theme_validator() -> Draft202012Validator:
    """Of the live registries: another project's plugins may have other backgrounds."""
    return _compiled(json.dumps(build_schema()["$defs"], sort_keys=True))


def aliases(theme: Json) -> Json:
    """v0.4 `palette` colours and drawspec's colour and font names as reelspec's flat keys
    (a flat key of the same layer wins); a motion profile name as `motion`."""
    if isinstance(palette := theme.get("palette"), dict) and not palette.keys() & PALETTE_SOURCES:
        theme = palette | {k: v for k, v in theme.items() if k != "palette"}
    out = {k: v for k, v in theme.items() if k not in DRAWSPEC_COLORS}
    if isinstance(motion := out.get("motion"), str):
        out["motion"] = {"profile": motion}
    for alias, key in DRAWSPEC_COLORS.items():
        if alias in theme:
            out.setdefault(key, theme[alias])
    if isinstance(fonts := theme.get("fonts"), dict):
        out["fonts"] = {k: v for k, v in fonts.items() if k not in DRAWSPEC_FONTS}
        for alias, key in DRAWSPEC_FONTS.items():
            if alias in fonts:
                out["fonts"].setdefault(key, fonts[alias])
    return out


def _load(ref: str, base: Path, file_of: FileOf) -> Json:
    """The theme object `ref` names: a built-in entry or a theme file."""
    if not (ref.endswith(FILE_SUFFIXES) or "/" in ref):
        names = registry_names()["theme"]
        if ref not in names:
            raise ThemeError(f"unknown theme {ref!r}; built-in themes: {', '.join(names)}")
        return {k: v for k, v in data_entry("theme", ref).items() if k not in ("doc", "tags")}
    path, why = file_of(base, ref)
    if path is None:
        raise ThemeError(f"theme file does not load: {why}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        raise ThemeError(f"theme file {ref} does not load: {exc}") from exc
    error = next(iter(_theme_validator().iter_errors(data)), None)
    if error is not None:
        raise ThemeError(f"theme file {ref} is not a theme: {error.message}")
    owned: Json = own_theme(data, ref, base)
    return owned


def expand(theme: Json, base: Path, file_of: FileOf, seen: tuple[str, ...] = ()) -> Json:
    """`theme` over what it extends, recursively; `extends` itself is consumed."""
    theme = aliases(theme)
    ref = theme.pop("extends", None)
    if ref is None:
        return theme
    if ref in seen:
        raise ThemeError(f"theme {ref!r} extends itself: {' -> '.join((*seen, ref))}")
    parent = expand(_load(ref, base, file_of), base, file_of, (*seen, ref))
    return merge(parent, theme)


def merge(parent: Json, theme: Json) -> Json:
    """`theme` over `parent`. `UNDER_PALETTE` marks a `background` that comes from below the
    theme that gives the palette (see `look`: a brand-coloured ground replaces it)."""
    out = parent | theme
    for key in MERGED:
        if key in parent and key in theme:
            out[key] = parent[key] | theme[key]
    if "background" in theme:
        out.pop(UNDER_PALETTE, None)
    elif "palette" in theme and "background" in parent:
        out[UNDER_PALETTE] = True
    return out


def apply_motion(board: Json) -> None:
    """Fill each timeline entry's missing `ease` (unless its action has its own), `dur` of
    enter/exit actions and `from` of `scale-in`, from the theme's `motion`. Changes `board`
    in place (resolve's own copy)."""
    motion = board.get("theme", {}).get("motion", {})
    ease = motion.get("ease")
    durs: dict[str, float] = {}
    for key in ("enter", "exit"):
        action, _, seconds = motion.get(key, "").partition(" ")
        if seconds:
            durs[action] = float(seconds)
    scale_in = motion.get("scale_in")
    if ease is None and not durs and scale_in is None:
        return
    for scene in board["scenes"]:
        for _, entries in timelines_of(scene):
            for entry in entries:
                own = ACTIONS.get(entry["action"])
                if ease is not None and not (own and own.ease):
                    entry.setdefault("ease", ease)
                if entry["action"] in durs:
                    entry.setdefault("dur", durs[entry["action"]])
                if scale_in is not None and entry["action"] == "scale-in":
                    entry.setdefault("from", scale_in)

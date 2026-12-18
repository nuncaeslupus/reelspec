"""Themes: an inline object, a built-in name or a theme file, each of which may `extends`.

- Built-ins are the entries of `themes/*.yaml` (`default`, `calm`, the v0.3 looks in
  `styles.yaml`). A theme file is a YAML or JSON theme object, a path relative to the
  storyboard and confined to its directory like any asset; a string that ends in `.yaml`,
  `.yml` or `.json`, or holds a `/`, is a path, any other string a name.
- Merging: the extending theme's keys win; `fonts`, `motion` and `brand` merge key by key.
- `palette: {bg, ink, ...}` (a brand kit's colours) is the flat colour keys, nested; a
  brand kit is a theme with a `brand` block (see `brand`).
- drawspec's names (colours `ground`, `rule`; fonts `sans`, `serif`, `mono`) become
  reelspec's, unless the same layer sets reelspec's own key, so one brand file serves both.
- `E-THEME`: an unknown name (as `theme` or `extends`), a theme file that is missing, not
  YAML, or not a theme object, or an `extends` cycle; at `/theme` for a string theme, else
  at `/theme/extends`. What failed is dropped; an inline theme keeps its own keys.
- Motion: timeline entries without `ease` take `motion.ease`; entries of the `enter` or
  `exit` action (`fade-in 0.3`) without `dur` take its seconds; `scale-in` entries without
  `from` start at `motion.scale_in` (calm: 0.96, the small scale-in of a modal).
"""

from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from reelspec.actions import ACTIONS
from reelspec.canvas import data_entry, registry_names
from reelspec.elements import timelines_of
from reelspec.model import Finding
from reelspec.templates import DRAWSPEC_COLORS, DRAWSPEC_FONTS, build_schema

Json = dict[str, Any]
FileOf = Callable[[Path, str], tuple[Path | None, str]]

FILE_SUFFIXES = (".yaml", ".yml", ".json")
MERGED = ("fonts", "motion", "brand")


class ThemeError(Exception):
    """A theme or `extends` reference that names nothing loadable."""


@cache
def _theme_validator() -> Draft202012Validator:
    schema = build_schema()
    return Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/theme"})


def _aliases(theme: Json) -> Json:
    """`palette` colours and drawspec's colour and font names as reelspec's flat keys; a
    flat key of the same layer wins."""
    if isinstance(palette := theme.get("palette"), dict):
        theme = palette | {k: v for k, v in theme.items() if k != "palette"}
    out = {k: v for k, v in theme.items() if k not in DRAWSPEC_COLORS}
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
        return {k: v for k, v in data_entry("theme", ref).items() if k != "doc"}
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
    assert isinstance(data, dict)
    return data


def _expand(theme: Json, base: Path, file_of: FileOf, seen: tuple[str, ...] = ()) -> Json:
    """`theme` over what it extends, recursively; `extends` itself is consumed."""
    theme = _aliases(theme)
    ref = theme.pop("extends", None)
    if ref is None:
        return theme
    if ref in seen:
        raise ThemeError(f"theme {ref!r} extends itself: {' -> '.join((*seen, ref))}")
    parent = _expand(_load(ref, base, file_of), base, file_of, (*seen, ref))
    out = parent | theme
    for key in MERGED:
        if key in parent and key in theme:
            out[key] = parent[key] | theme[key]
    return out


def resolve_theme(board: Json, base: Path, file_of: FileOf) -> tuple[Json, list[Finding]]:
    """The board with its theme as one merged inline object, and any E-THEME finding."""
    raw = board.get("theme")
    if raw is None:
        return board, []
    named = isinstance(raw, str)
    try:
        theme = _expand({"extends": raw} if named else raw, base, file_of)
    except ThemeError as exc:
        pointer = "/theme" if named else "/theme/extends"
        theme = {} if named else _aliases({k: v for k, v in raw.items() if k != "extends"})
        return {**board, "theme": theme}, [Finding(pointer, "E-THEME", "error", str(exc))]
    return {**board, "theme": theme}, []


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

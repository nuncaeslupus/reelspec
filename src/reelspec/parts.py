"""Project parts (v0.6, R42): a project folder of data parts, found through `reelspec.toml`.

```toml
# reelspec.toml: beside the board, or in a parent directory up to the repo root
[parts]
dir = "reelspec"             # default; relative to this file, and inside its directory
[plugins]
paths = ["plugins/xpwindow"] # code plugins (see `plugins`); nothing else in the folder runs
```

- The parts folder holds one sub folder per kind: `themes/ palettes/ backgrounds/ skins/
  presets/ typesets/ styles/` of YAML files (`*.yaml`, `*.yml`), each a mapping of one or
  more named entries with the same schema as the built-ins, and `media/`, whose files are
  parts named by their file name (`{path: media/logo.svg}`).
- YAML is read with `safe_load` only, and no Python file in the folder is ever imported:
  code runs only from a plugin listed under `[plugins] paths` or installed as a package.
- A project name wins over a built-in of the same kind and gives `I-SHADOW` (info).
  `look` resolves project themes (`theme: house`, `extends: house`), palettes, type sets
  (`type: {set: NAME}`) and backgrounds by name; `resolve` a board's `preset` and `bg` names
  (see `resolve.project_names`); `scenes --kind`, `describe` and `options` list them.
- `E-PART`: a `reelspec.toml` that is not TOML or has a wrong `dir` or `paths` (not a
  string or a list of strings, or outside the config's directory), a part file that is not
  safe YAML or not a mapping of named mappings, or a name given twice in one kind.
"""

import os
import stat
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from reelspec.model import Finding, within

Json = dict[str, Any]
CONFIG = "reelspec.toml"
KINDS = ("theme", "palette", "background", "skin", "preset", "typeset", "style", "media")
SUFFIXES = (".yaml", ".yml")


@dataclass(frozen=True)
class Part:
    kind: str
    name: str
    entry: Any
    source: str  # "project <path from the config's directory>"


@dataclass
class Project:
    """The project folder a board belongs to; empty when no `reelspec.toml` is found."""

    config: Path | None = None
    plugin_paths: tuple[Path, ...] = ()
    parts: dict[str, dict[str, Part]] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    def get(self, kind: str, name: Any) -> Part | None:
        return self.parts.get(kind, {}).get(name) if isinstance(name, str) else None

    def names(self, kind: str) -> list[str]:
        return list(self.parts.get(kind, {}))


def _shared(folder: Path) -> bool:
    """A folder where other users of the computer may put files, as /tmp is. Not one of the
    user's own that a mounted disk shows as open to all (WSL does)."""
    if os.name != "posix":
        return False
    try:
        info = folder.stat()
    except OSError:
        return False
    mine = info.st_uid == os.geteuid() and not info.st_mode & stat.S_ISVTX
    return bool(info.st_mode & stat.S_IWOTH) and not mine


def climb(base: Path) -> Iterator[Path]:
    """`base` and the folders above it that its project may be in: up to the repo root (a
    `.git`), and never one where anyone may put files, nor above it."""
    for folder in (base.resolve(), *base.resolve().parents):
        if _shared(folder):
            return
        yield folder
        if (folder / ".git").exists():
            return


def find_config(base: Path) -> Path | None:
    """The nearest `reelspec.toml` from `base` up (see `climb`)."""
    return next((f / CONFIG for f in climb(base) if (f / CONFIG).is_file()), None)


def folder_of(config: Path) -> Path | None:
    """The parts folder a `reelspec.toml` names; None when that does not load."""
    try:
        data = tomllib.loads(config.read_text(encoding="utf-8"))
        return _inside(config.parent, data.get("parts", {}).get("dir", "reelspec"), "dir")[0]
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, AttributeError):
        return None


def builtin_names(kind: str) -> list[str]:
    """The built-in names a project part of `kind` may shadow."""
    from reelspec import palettes
    from reelspec.backgrounds import BACKGROUNDS
    from reelspec.canvas import registry_names
    from reelspec.presets import load_presets

    if kind in ("theme", "skin"):
        return registry_names()[kind]
    if kind == "palette":
        return palettes.builtin_names()
    if kind == "background":
        return list(BACKGROUNDS)
    if kind == "preset":
        return list(load_presets())
    return []


def _inside(root: Path, value: Any, what: str) -> tuple[Path | None, str]:
    if not isinstance(value, str):
        return None, f"{what} must be a string, got {value!r}"
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        return None, f"{what} {value!r} is outside {root}"
    return path, ""


def _entries(path: Path) -> tuple[Json, str]:
    """A part file's named entries, or why it does not load."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        return {}, f"is not safe YAML: {str(exc).splitlines()[0]}"
    if not isinstance(data, dict) or not all(
        isinstance(k, str) and isinstance(v, dict) for k, v in data.items()
    ):
        return {}, "is not a mapping of named parts"
    return data, ""


def _load_parts(root: Path, folder: Path) -> tuple[dict[str, dict[str, Part]], list[Finding]]:
    parts: dict[str, dict[str, Part]] = {kind: {} for kind in KINDS}
    found: list[Finding] = []
    for kind in KINDS:
        sub = folder / f"{kind}s" if kind != "media" else folder / "media"
        files = sorted(p for p in sub.glob("*") if p.is_file()) if sub.is_dir() else []
        for path in files:
            rel = path.relative_to(root).as_posix()
            if not within(root, path):
                msg = f"{CONFIG}: {rel} links outside {root}"
                found.append(Finding("", "E-PART", "error", msg))
                continue
            if kind == "media":
                entries: Json = {path.name: {"path": rel}}
            elif path.suffix in SUFFIXES:
                entries, why = _entries(path)
                if why:
                    found.append(Finding("", "E-PART", "error", f"{CONFIG}: {rel} {why}"))
            else:
                continue
            for name, entry in entries.items():
                if name in parts[kind]:
                    first = parts[kind][name].source.removeprefix("project ")
                    msg = f"{CONFIG}: {kind} {name} is in both {first} and {rel}"
                    found.append(Finding("", "E-PART", "error", msg))
                    continue
                parts[kind][name] = Part(kind, name, entry, f"project {rel}")
    for kind in KINDS:
        for name in parts[kind].keys() & set(builtin_names(kind)):
            src = parts[kind][name].source.removeprefix("project ")
            msg = f"project {kind} {name} ({src}) shadows the built-in {kind} {name}"
            found.append(Finding("", "I-SHADOW", "info", msg))
    return parts, found


def load_project(base: Path) -> Project:
    """The project of a board in `base`: its config, listed plugin paths (not imported here),
    data parts and findings (`E-PART`, `I-SHADOW`)."""
    config = find_config(base)
    if config is None:
        return Project()
    root = config.parent

    def bad(msg: str) -> Project:
        return Project(config, findings=[Finding("", "E-PART", "error", f"{config}: {msg}")])

    try:
        data = tomllib.loads(config.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return bad(f"not TOML: {exc}")
    folder, why = _inside(root, data.get("parts", {}).get("dir", "reelspec"), "[parts] dir")
    if folder is None:
        return bad(why)
    listed = data.get("plugins", {}).get("paths", [])
    if not isinstance(listed, list):
        return bad(f"[plugins] paths must be a list of strings, got {listed!r}")
    plugin_paths = []
    for value in listed:
        path, why = _inside(root, value, "[plugins] paths entry")
        if path is None:
            return bad(why)
        plugin_paths.append(path)
    parts, found = _load_parts(root, folder)
    return Project(config, tuple(plugin_paths), parts, found)

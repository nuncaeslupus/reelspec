"""Type sets (v0.6 R39): named font pairings and the `type` part's knobs.

```yaml
theme:
  name: calm
  type: { set: editorial, scale: 1.2, weight: light, code: "google:Fira Code:400" }
```

- `set`: a built-in pairing from `typesets.yaml` (`geometric`, `humanist`, `grotesk`,
  `editorial`, `classic-serif`, `slab`, `rounded`, `condensed`, `mono-tech`, `handwritten`).
  It replaces the theme's `fonts`; `ui` follows `body` unless the set gives it. No font is
  tied to a theme, so any theme takes any set.
- A project type set (`typesets/*.yaml` in the project folder, see `parts`) is named the same
  way and wins over a built-in of its name.
- `heading`, `body`, `ui`, `code`: one role's font (`google:…`, `system:…`, a font file or a
  family name, as in `fonts`), over the set's.
- `scale` (0.8–1.4): heading sizes times this (flat key `type_scale`, CSS `--type-scale`).
- `weight` (`light`, `regular`, `bold`): heading and body weights (flat key `type_weights`,
  CSS `--weight-h1`, `--weight-h2`, `--weight-body`).
- Every set's files are pinned by sha256 in the package's `reelspec.fonts.lock` and
  downloaded on first use (`fonts.google`). After editing `typesets.yaml`, re-pin with
  `uv run python -m reelspec.typesets`.
- `E-PART` for an unknown set or a knob value out of range, with what is allowed.
"""

import functools
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from reelspec import fonts
from reelspec.model import Finding

if TYPE_CHECKING:
    from reelspec.parts import Project

Json = dict[str, Any]
SETS_FILE = Path(__file__).with_name("typesets.yaml")
ROLES = ("heading", "body", "ui", "code")
KNOBS: tuple[str, ...] = ("set", "scale", "weight", *ROLES)
SCALE = (0.8, 1.4)
WEIGHTS = {
    "light": {"h1": 500, "h2": 500, "body": 300},
    "regular": {"h1": 800, "h2": 700, "body": 400},
    "bold": {"h1": 900, "h2": 800, "body": 500},
}


@functools.cache
def _builtins() -> dict[str, Json]:
    data: dict[str, Json] = yaml.safe_load(SETS_FILE.read_text(encoding="utf-8"))
    return data


def builtin_names() -> list[str]:
    return sorted(_builtins())


def builtin(name: str) -> Json:
    return dict(_builtins()[name])


def apply(
    knobs: Json, at: str, project: "Project | None" = None
) -> tuple[Json, bool, list[Finding], str]:
    """The flat theme keys of `type` knobs (`fonts`, `type_scale`, `type_weights`), whether
    `fonts` replaces the theme's (a set: a project type set, else a built-in), E-PART
    findings, and the I-LOOK line."""
    out: Json = {}
    errors: list[Finding] = []
    head = "type inline"
    name = knobs.get("set")
    own = project.get("typeset", name) if project is not None else None
    fonts_of: Json = {}
    if name is not None:
        if own is not None:
            fonts_of = {r: v for r, v in own.entry.items() if r in ROLES}
            head = f"type set {name} ({own.source})"
        elif name in _builtins():
            fonts_of = {r: v for r, v in builtin(name).items() if r in ROLES}
            head = f"type set {name} (built-in)"
        else:
            msg = f"unknown type set {name!r}; built-in: {', '.join(builtin_names())}"
            errors.append(Finding(f"{at}/set", "E-PART", "error", msg))
    fonts_of |= {r: knobs[r] for r in ROLES if r in knobs}
    if fonts_of:
        out["fonts"] = fonts_of
    if "scale" in knobs:
        scale = knobs["scale"]
        lo, hi = SCALE
        if isinstance(scale, int | float) and not isinstance(scale, bool) and lo <= scale <= hi:
            out["type_scale"] = scale
        else:
            msg = f"type scale {scale!r} is not a number from {lo} to {hi}"
            errors.append(Finding(f"{at}/scale", "E-PART", "error", msg))
    if "weight" in knobs:
        weight = knobs["weight"]
        if weight in WEIGHTS:
            out["type_weights"] = dict(WEIGHTS[weight])
        else:
            msg = f"type weight {weight!r}; one of: {', '.join(WEIGHTS)}"
            errors.append(Finding(f"{at}/weight", "E-PART", "error", msg))
    inline = [k for k in knobs if k != "set" and k in KNOBS]
    is_set = own is not None or name in _builtins()
    if is_set:
        line = head + (f"; inline: {', '.join(inline)}" if inline else "")
    else:
        line = f"{head}: {', '.join(k for k in knobs if k in KNOBS)}"
    return out, is_set, errors, line


def pin() -> None:
    """Download every set's fonts and write their pins to the package's font lock."""
    lock: Json = {}
    for spec in sorted({e[r] for e in _builtins().values() for r in ROLES if r in e}):
        fonts.google(spec, lock, "update")
    fonts.PACKAGE_LOCK.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    pin()

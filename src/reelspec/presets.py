"""Output presets (size, fps, limits) loaded from the bundled presets.yaml.

A project preset (`presets/*.yaml` in the project folder, see `parts`) takes the same keys
but `source` and `verified`, and a size of at most `MAX_SIDE` px per side (`E-PRESET`);
`resolve` copies the one a board names into `_preset`, so every
later step finds it through `of_board` without the project.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Any

import yaml

DEFAULT_PRESET = "readme-gif"
MAX_SIDE = 4096  # px: a project preset's size, per side (a frame is held in memory)
OWN = "_preset"  # a board's project preset, set by `resolve`


class PresetSizeError(ValueError):
    """A project preset's size is out of bounds: `E-PRESET`."""


@dataclass(frozen=True)
class Preset:
    name: str
    size: tuple[int, int]
    fps: int
    gif_width: int
    budget_bytes: int
    safe_area: tuple[int, int, int, int]
    outputs: tuple[str, ...]
    source: str
    verified: dt.date
    max_seconds: int | None = None
    note: str | None = None


def _build(name: str, raw: dict[str, Any]) -> Preset:
    w, h = raw["size"]
    top, right, bottom, left = raw["safe_area"]
    return Preset(
        name=name,
        size=(int(w), int(h)),
        fps=int(raw["fps"]),
        gif_width=int(raw["gif_width"]),
        budget_bytes=int(raw["budget_bytes"]),
        safe_area=(int(top), int(right), int(bottom), int(left)),
        outputs=tuple(raw["outputs"]),
        source=str(raw.get("source", "project")),
        verified=raw.get("verified", dt.date.min),
        max_seconds=raw.get("max_seconds"),
        note=raw.get("note"),
    )


@cache
def load_presets() -> dict[str, Preset]:
    """All bundled presets by name."""
    text = files("reelspec").joinpath("presets.yaml").read_text(encoding="utf-8")
    data: dict[str, dict[str, Any]] = yaml.safe_load(text)
    return {name: _build(name, raw) for name, raw in data.items()}


def preset(name: str) -> Preset:
    """One preset by name; raises KeyError for an unknown name."""
    return load_presets()[name]


def of_board(board: Any) -> Preset | None:
    """The preset a board names: its project preset (`_preset`), else a registered one."""
    name = board.get("preset", DEFAULT_PRESET)
    own = board.get(OWN)
    if isinstance(own, dict) and own.get("name") == name:
        return _build(name, own)
    return load_presets().get(name)


def own_entry(name: str, entry: dict[str, Any], source: str) -> dict[str, Any]:
    """A project preset's `_preset` value (JSON-safe); raises KeyError, TypeError or
    ValueError for a preset that does not build (PresetSizeError for its size)."""
    raw = {k: v for k, v in entry.items() if k not in ("doc", "tags", "verified")}
    raw |= {"name": name, "source": source}
    built = _build(name, raw)
    if not all(0 < side <= MAX_SIDE for side in built.size):
        raise PresetSizeError(f"size {list(built.size)} is not 1 to {MAX_SIDE} px per side")
    return raw


def as_entry(p: Preset) -> dict[str, Any]:
    """`p` as a `_preset` value (JSON-safe), for a board checked under another preset."""
    raw = {k: getattr(p, k) for k in ("name", "fps", "gif_width", "budget_bytes", "source")}
    return raw | {
        "size": list(p.size),
        "safe_area": list(p.safe_area),
        "outputs": list(p.outputs),
        "max_seconds": p.max_seconds,
    }


def output_width(p: Preset) -> int:
    """The narrowest width the preset's outputs are shown at (the GIF's, for GIF presets)."""
    width = p.size[0]
    return min(width, p.gif_width) if "gif" in p.outputs else width


def design_size(p: Preset) -> tuple[int, int]:
    """A canvas scene's default design space: the narrowest output's own px, so a design px
    shows as one px there (readme-gif: 800x450, letterboxed up to the 1280x720 frame)."""
    w, h = p.size
    ow = output_width(p)
    return (w, h) if ow == w else (ow, round(h * ow / w))

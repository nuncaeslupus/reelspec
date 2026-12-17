"""Output presets (size, fps, limits) loaded from the bundled presets.yaml."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Any

import yaml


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
        source=str(raw["source"]),
        verified=raw["verified"],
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

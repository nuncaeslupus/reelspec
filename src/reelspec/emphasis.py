"""Palette emphasis (v0.7 R51, issue #162): `emphasis: accent | series` on lists, tiles,
stages and connectors (`list`, `stepper`, `timeline`, `feature-grid`, `connector`).

`series` colours item k with the k-th colour of the look's series ramp (accent, accent2,
then hues spread round the accent's, cycling after `SERIES_N`); a connector takes colour
`item`. `accent` colours only item `item` (default 0) with the accent. Each series colour is
moved in lightness until it reaches 3:1 on both `bg` and `panel` (the v0.6 matrix floor for
graphics), so any theme × palette × tone stays readable. Resolve stamps the colours on the
element as `_emph` (one colour or None per item); the page draws them.
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

from reelspec import palettes
from reelspec.elements import Element, elements_of

Json = dict[str, Any]
ITEMS = {"list": "items", "stepper": "items", "timeline": "items", "feature-grid": "items"}
TYPES = (*ITEMS, "connector")
SERIES_N = 6
FLOOR = 3.0  # series colour on bg and on panel (graphics, as accent in the v0.6 matrix)
TINT = 0.16  # share of a series colour in a tile's tint; ink on it stays >= 4.5:1
OFFSETS = (60, 200, 110, 270, 160, 320, 30, 240)  # hues tried after accent and accent2
DEFAULTS = {"bg": "#0f1222", "panel": "#171b30", "accent": "#7c9cff", "accent2": "#5ee6c5"}
FIELDS: Json = {
    "emphasis": {"enum": ["accent", "series"]},
    "item": {"type": "integer", "minimum": 0},
}


def with_emphasis(el: Element) -> Element:
    """`el` with the `emphasis` and `item` fields when its type takes emphasis."""
    if el.name not in TYPES:
        return el
    schema = {**el.schema, "properties": {**el.schema["properties"], **FIELDS}}
    return replace(el, schema=schema)


def _readable(hex_: str, bg: str, panel: str) -> str:
    """`hex_` moved in lightness until it is FLOOR on both grounds (the darker one first)."""
    lch = palettes.to_oklch(hex_)
    for ground in sorted((bg, panel), key=lambda g: palettes.to_oklch(g)[0]):
        if palettes.contrast(hex_, ground) < FLOOR:
            hex_ = palettes._fix(lch, ground, FLOOR) or hex_
            lch = palettes.to_oklch(hex_)
    return hex_


def series(flat: Json, n: int = SERIES_N) -> list[str]:
    """The look's series ramp: accent, accent2, then hues spread round the accent's, each
    readable on `bg` and `panel`."""
    return list(_series(*(_colour(flat, k, d) for k, d in DEFAULTS.items()), n))


def _colour(flat: Json, key: str, default: str) -> str:
    value = palettes.parse_css(flat.get(key))
    return value if value and len(value) == 7 else default


@cache
def _series(bg: str, panel: str, accent: str, accent2: str, n: int) -> tuple[str, ...]:
    al, ac, ah = palettes.to_oklch(accent)
    chroma = min(max(ac, 0.11), 0.17)
    hues = [ah]
    second = palettes.to_oklch(accent2)
    picks = [accent]
    if abs((second[2] - ah + 180) % 360 - 180) >= 30 and second[1] >= 0.05:
        hues.append(second[2])
        picks.append(accent2)
    for off in OFFSETS:
        hue = (ah + off) % 360
        if all(abs((hue - h + 180) % 360 - 180) >= 30 for h in hues):
            hues.append(hue)
            picks.append(palettes.from_oklch(min(max(al, 0.55), 0.7), chroma, hue))
    return tuple(_readable(c, bg, panel) for c in picks[:n])


def _look(board: Json, scene: Json) -> Json:
    for theme in (scene.get("theme"), board.get("theme")):
        if isinstance(theme, dict) and "bg" in theme:
            return theme
    return _default()


@cache
def _default() -> Json:
    from reelspec.look import resolve_look
    from reelspec.resolve import _file

    return resolve_look({"name": "default"}, Path("."), _file)[0]


def stamp(board: Json) -> None:
    """In place, on a resolved board: `_emph` on every element with `emphasis`."""
    for scene in board.get("scenes", []):
        for _, el in elements_of(scene):
            mode = el.get("emphasis") if isinstance(el, dict) else None
            if mode not in ("accent", "series") or el.get("type") not in TYPES:
                continue
            ramp = series(_look(board, scene))
            pick = int(el.get("item", 0))
            if el["type"] == "connector":
                el["_emph"] = [ramp[pick % len(ramp)] if mode == "series" else ramp[0]]
                continue
            items = el.get(ITEMS[el["type"]])
            count = len(items) if isinstance(items, list) else 0
            el["_emph"] = [
                ramp[k % len(ramp)] if mode == "series" else ramp[0] if k == pick else None
                for k in range(count)
            ]

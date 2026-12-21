"""Story elements I (v0.7 R49): `kpi`, `growth`, `timeline`, drawn by
`runtime/elements/story.js` from their props and t (frame = f(t)).

- `kpi`: a number that counts up from `from` (default 0) to `value` with `prefix`,
  `suffix` and the digit grouping of a `format` locale (BCP 47, e.g. `de-DE`), its decimals
  those of `value` or `from`; a `label`, and a `trend` arrow with a `delta` that come in once
  the count ends.
- `growth`: a preset over `chart`: `series` `[[label, value], ...]` drawn on (`kind: line`
  and `area` sweep, `bar` columns rise in turn); `highlight: last` (default) marks the last
  point, which pulses once drawn, beside an optional `note`.
- `timeline`: `items: [{date, title, text}]`, `orient: horizontal|vertical`; the line draws
  over `dur` and each milestone pops when it reaches it; `now: <index>` marks the current
  one (earlier ones filled, later ones hollow).

Each times itself from `start` over `dur` s. No field takes a colour: the page paints with
palette roles (accent, accent2, ink, dim, line, bg) and `styles:` keys restyle the box.
Every value is checked here (schema, then the `story` check for what JSON Schema cannot say:
finite numbers, `now` inside `items`); the page checks the locale again before `Intl`.
The elements size to their content (kpi, timeline) or to their box with a minimum (growth),
so a `grid` or `stack` stretches them and a `row` gives them their natural size.
"""

import math
from typing import Any

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.plugins import Check
from reelspec.styles import BOX_KEYS, MEDIA_KEYS, TEXT_KEYS
from reelspec.templates import NUM, STR, Json, obj

SECONDS: Json = {"type": "number", "minimum": 0}
LOCALE: Json = {
    "type": "string",
    "pattern": r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$",
    "description": "A BCP 47 locale for digit grouping and decimals, e.g. en-US, de-DE.",
}
LABEL: Json = {"anyOf": [STR, NUM]}
POINT: Json = {"type": "array", "prefixItems": [LABEL, NUM], "minItems": 2, "maxItems": 2}
MILESTONE = obj(["title"], date=LABEL, title=STR, text=STR)
TIMING = {"start": SECONDS, "dur": SECONDS}
GROWTH_SIZE = (640.0, 400.0)  # at [x, y]; flowed it fills its cell, at least GROWTH_MIN
GROWTH_MIN = (480.0, 300.0)


def _decimals(*values: float) -> int:
    """The decimals the page shows: those written in the numbers, at most 6."""
    reprs = [repr(float(v)) for v in values]
    return min(6, max(len(r.partition(".")[2].rstrip("0")) if "e" not in r else 0 for r in reprs))


def _kpi_size(el: Json) -> tuple[float, float]:
    """Estimated box: the value's characters at 72 px, the trend, the label at 22 px."""
    value, start = el.get("value", 0), el.get("from", 0)
    digits = max(len(f"{abs(v):,.{_decimals(value, start)}f}") for v in (value, start)) + 1
    number = (len(el.get("prefix", "")) + digits + len(el.get("suffix", ""))) * 0.6 * 72
    trend = 40 + len(str(el.get("delta", ""))) * 0.55 * 26 if "trend" in el or "delta" in el else 0
    label = len(el.get("label", "")) * 0.5 * 22
    return max(number + trend, label), 76 + (34 if "label" in el else 0)


def _growth_size(el: Json) -> tuple[float, float]:
    return GROWTH_SIZE if "at" in el else GROWTH_MIN


def _timeline_size(el: Json) -> tuple[float, float]:
    """Estimated box: horizontal, a column of 150-240 px per item; vertical, a row each."""
    items = el.get("items", [])

    def width(it: Json) -> float:
        title, text = len(it.get("title", "")) * 0.55 * 24, len(it.get("text", "")) * 0.5 * 18
        return max(title, len(str(it.get("date", ""))) * 0.5 * 18, min(text, 240.0))

    if el.get("orient") == "vertical":
        rows = sum(28 + 32 + (24 if "text" in it else 0) for it in items)
        return 42 + max(map(width, items), default=0), rows + 18 * max(0, len(items) - 1)
    cols = [min(240.0, max(150.0, width(it))) for it in items]
    return sum(cols) + 16 * max(0, len(cols) - 1), 28 + 8 + 24 + 6 + 30 + 48


STORY_ELEMENTS: list[Element] = [
    Element(
        "kpi",
        "A key number: counts up from `from` (default 0) to `value` over `dur` s from `start`,"
        " grouped by the `format` locale (en-US, de-DE, ...) with `prefix`/`suffix`; `label`"
        " under it; `trend: up|down|flat` arrow and `delta` come in when the count ends.",
        obj(
            ["value"],
            value=NUM,
            prefix=STR,
            suffix=STR,
            format=LOCALE,
            label=STR,
            trend={"enum": ["up", "down", "flat"]},
            delta=LABEL,
            **{"from": NUM},
            **TIMING,
        ),
        COMMON,
        example={
            "type": "kpi",
            "value": 4.2,
            "prefix": "$",
            "suffix": "M",
            "label": "Revenue",
            "trend": "up",
            "delta": "+38%",
        },  # fmt: skip
        style_keys=BOX_KEYS,
        measure=_kpi_size,
    ),
    Element(
        "growth",
        "A growth chart (a `chart` preset): `series` [[label, value], ...], `kind:"
        " line|bar|area` drawn on over `dur` s from `start`; `highlight: last` (default, or"
        " false) pulses the last point once drawn, `note` beside it (e.g. +38%).",
        obj(
            ["series"],
            series={"type": "array", "items": POINT, "minItems": 2},
            kind={"enum": ["line", "bar", "area"]},
            highlight={"enum": ["last", False]},
            note=STR,
            **TIMING,
        ),
        COMMON,
        GROWTH_SIZE,
        {"type": "growth", "series": [["2022", 12], ["2023", 30], ["2024", 55]], "note": "+83%"},
        style_keys=MEDIA_KEYS,
        measure=_growth_size,
    ),
    Element(
        "timeline",
        "Milestones: `items` [{date, title, text}], `orient: horizontal|vertical`; the line"
        " draws over `dur` s from `start` and each milestone pops as it is reached; `now`"
        " (an item index) marks the current one, later ones hollow.",
        obj(
            ["items"],
            items={"type": "array", "items": MILESTONE, "minItems": 1, "maxItems": 12},
            orient={"enum": ["horizontal", "vertical"]},
            now={"type": "integer", "minimum": 0},
            **TIMING,
        ),
        COMMON,
        example={
            "type": "timeline",
            "now": 1,
            "items": [
                {"date": "2023", "title": "Beta"},
                {"date": "2024", "title": "Launch"},
                {"date": "2025", "title": "Scale"},
            ],
        },  # fmt: skip
        style_keys=TEXT_KEYS,
        measure=_timeline_size,
    ),
]


def _finite(v: Any) -> bool:
    return not isinstance(v, float) or math.isfinite(v)


def _story_findings(board: Json) -> list[Any]:
    """E-SCHEMA for a non-finite number (YAML's .nan, .inf pass JSON Schema's `number`) and a
    timeline `now` past its items."""
    from reelspec.model import Finding, _pointer  # model imports the element registry

    out: list[Finding] = []

    def bad(at: list[Any], i: int, msg: str) -> None:
        out.append(Finding(_pointer(["scenes", i, *at]), "E-SCHEMA", "error", msg, scene=i))

    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            kind = el.get("type")
            if kind == "kpi":
                for key in ("value", "from"):
                    if not _finite(el.get(key)):
                        bad([*parts, key], i, f"{key} must be a finite number")
            elif kind == "growth":
                for j, point in enumerate(el.get("series", [])):
                    if not _finite(point[1]):
                        bad([*parts, "series", j, 1], i, "a series value must be a finite number")
            elif kind == "timeline" and el.get("now", 0) >= len(el.get("items", [])):
                n = len(el.get("items", []))
                bad([*parts, "now"], i, f"now is an item index (0 to {n - 1})")
    return out


STORY_CHECK = Check("story", "Story elements' values JSON Schema cannot check.", _story_findings)

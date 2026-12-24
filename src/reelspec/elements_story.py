"""Story elements (v0.7 R49): `kpi`, `growth`, `timeline` (I) and `quote`, `team`,
`logo-wall`, `feature-grid`, `before-after`, `cta` (II), drawn by `runtime/elements/story.js`
from their props and t (frame = f(t)).

- `kpi`: a number that counts up from `from` (default 0) to `value` with `prefix`,
  `suffix` and the digit grouping of a `format` locale (BCP 47, e.g. `de-DE`), its decimals
  those of `value` or `from`; a `label`, and a `trend` arrow with a `delta` that come in once
  the count ends.
- `growth`: a preset over `chart`: `series` `[[label, value], ...]` drawn on (`kind: line`
  and `area` sweep, `bar` columns rise in turn); each bar's value is written above it as it
  stops rising (a line's or area's on its last point; values shrink to the bars' pitch, and
  bars too close for that show the last one's alone), with `prefix`, `suffix` and the
  `format` locale's digit grouping (`values: false` leaves them off); `highlight: last`
  (default) marks the last point, which pulses once drawn (on bars above the value, clear of
  the bar), beside an optional `note`.
- `timeline`: `items: [{date, title, text}]`, `orient: horizontal|vertical`; the line draws
  over `dur` and each milestone pops when it reaches it; `now: <index>` marks the current
  one (earlier ones filled, later ones hollow).

- `quote`: `text` revealed word by word over `dur`, then `author`, `role` and an `avatar`
  picture fade in.
- `team`: `people: [{name, role, photo}]` cards in `cols`, staggered in; a person with no
  `photo` gets their initials (first letters of the first and last words of `name`).
- `logo-wall`: `logos: [picture, ...]` in `cols`, staggered in, or `marquee: true`: one row
  scrolling left at `speed` px/s. No logo is built in (R6).
- `feature-grid`: `items: [{icon, title, text}]` cards in `cols` (icons: the `icon`
  element's names, Lucide's subset among them), staggered in.
- `before-after`: `before` and `after` (a picture, or `{id}` of an element on the same
  canvas, which is masked); the wipe handle moves from the right edge to `split`.
- `cta`: `text`, a `button` that pops in then pulses, and a `url` shown as text.

A picture field (`avatar`, `photo`, a logo, `before`, `after`) is a picture file path or
`{src, fit, focal}` (`fit`, `focal` as on `image`); `prepare` inlines it through the asset
step (beside the board, else in `<project>/media/`; E-ASSET when in neither) as
`{src: <asset>, fit?, focal?}` and stamps each story element's `_pad` and `_gap` (px) from
the board's `density` part, so a denser look packs them tighter.

Each times itself from `start` over `dur` s. No field takes a colour: the page paints with
palette roles (accent, accent2, ink, dim, line, bg) and `styles:` keys restyle the box.
Every value is checked here (schema, then the `story` check for what JSON Schema cannot say:
finite numbers, `now` inside `items`); the page checks the locale again before `Intl`.
The elements size to their content (kpi, timeline) or to their box with a minimum (growth
360 x 300, before-after 480 x 300),
so a `grid` or `stack` stretches them and a `row` gives them their natural size.
"""

import math
from collections.abc import Callable
from typing import Any

from reelspec.backgrounds import MEDIA_KNOBS
from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.elements_people import MANIFEST
from reelspec.plugins import Check
from reelspec.styles import BOX_KEYS, MEDIA_KEYS, TEXT_KEYS
from reelspec.templates import BOOL, EASE, ICONS, NUM, POS, STR, Json, obj

SECONDS: Json = {"type": "number", "minimum": 0}
LOCALE: Json = {
    "type": "string",
    "pattern": r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$",
    "description": "A BCP 47 locale for digit grouping and decimals, e.g. en-US, de-DE.",
}
LABEL: Json = {"anyOf": [STR, NUM]}
POINT: Json = {"type": "array", "prefixItems": [LABEL, NUM], "minItems": 2, "maxItems": 2}
MILESTONE = obj(["title"], date=LABEL, title=STR, text=STR)
TIMING = {"start": SECONDS, "dur": SECONDS, "ease": EASE}
GROWTH_SIZE = (640.0, 400.0)  # at [x, y]; flowed it fills its cell, at least GROWTH_MIN
GROWTH_MIN = (360.0, 300.0)  # narrow enough to sit beside a kpi on an 800 px canvas
WIPE_MIN = (480.0, 300.0)  # before-after, flowed
PAD = 24.0  # `_pad` and `_gap` when the density part sets neither (layout.BASE_PX)
PICTURE_PATH: Json = {
    "type": "string",
    "pattern": r"\.([Pp][Nn][Gg]|[Jj][Pp][Ee]?[Gg]|[Ww][Ee][Bb][Pp]|[Gg][Ii][Ff]|[Aa][Vv][Ii][Ff]"
    r"|[Ss][Vv][Gg])$",
    "description": "A picture file (PNG, JPEG, WebP, GIF, AVIF, SVG) beside the storyboard.",
}
PICTURE: Json = {
    "anyOf": [
        PICTURE_PATH,
        obj(["src"], src=PICTURE_PATH, fit=MEDIA_KNOBS["fit"], focal=MEDIA_KNOBS["focal"]),
    ]
}
PERSON = obj(["name"], name=STR, role=STR, photo=PICTURE)
FEATURE = obj(["title"], icon={"enum": [*ICONS, *MANIFEST["icons"]]}, title=STR, text=STR)
SIDE: Json = {"anyOf": [PICTURE, obj(["id"], id=STR)]}


def _cols(n: int, most: int, el: Json) -> int:
    return max(1, min(int(el.get("cols") or min(n, most)), max(n, 1)))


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


def _pad(el: Json) -> float:
    return float(el.get("_pad", PAD))


def _grid_size(el: Json, n: int, most: int, cell: tuple[float, float]) -> tuple[float, float]:
    """`n` cards of `cell` (padding excluded) in `cols` columns with `_gap` between."""
    cols, gap, pad = _cols(n, most, el), float(el.get("_gap", PAD)), _pad(el)
    rows = -(-n // cols)
    w, h = cell[0] + 2 * pad, cell[1] + 2 * pad
    return cols * w + (cols - 1) * gap, rows * h + (rows - 1) * gap


def _quote_size(el: Json) -> tuple[float, float]:
    """Estimated box: the text at 40 px wrapped at 720 px, the mark, the author row."""
    text = len(el.get("text", "")) * 0.5 * 40
    lines, pad = max(1, -(-int(text) // 720)), _pad(el)
    author = 64 + 16 if any(k in el for k in ("author", "role", "avatar")) else 0
    return min(text, 720.0) + 2 * pad, 2 * pad + 64 + lines * 52 + author


def _team_size(el: Json) -> tuple[float, float]:
    return _grid_size(el, len(el.get("people", [])), 4, (200, 112 + 12 + 30 + 4 + 24))


def _logo_wall_size(el: Json) -> tuple[float, float]:
    if el.get("marquee"):
        return 960.0, 96 + 2 * _pad(el)
    return _grid_size(el, len(el.get("logos", [])), 5, (180, 72))


def _feature_size(el: Json) -> tuple[float, float]:
    return _grid_size(el, len(el.get("items", [])), 3, (260, 52 + 16 + 32 + 8 + 50))


def _before_after_size(el: Json) -> tuple[float, float]:
    return GROWTH_SIZE if "at" in el else WIPE_MIN


def _cta_size(el: Json) -> tuple[float, float]:
    """Estimated box: the text at 48 px over the button at 26 px and the url at 24 px."""
    pad = _pad(el) * 1.5
    text = len(el.get("text", "")) * 0.55 * 48
    button = len(el.get("button", "")) * 0.55 * 26 + 80
    url = 20 + 30 if "url" in el else 0
    return max(text, button) + 2 * pad, 2 * pad + 60 + 20 + 70 + url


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
        " line|bar|area` drawn on over `dur` s from `start`; each bar shows its value (a line"
        " its last), with `prefix`/`suffix` and the `format` locale (`values: false`: none);"
        " `highlight: last` (default, or false) pulses the last point once drawn, `note`"
        " beside it (e.g. +38%).",
        obj(
            ["series"],
            series={"type": "array", "items": POINT, "minItems": 2},
            kind={"enum": ["line", "bar", "area"]},
            highlight={"enum": ["last", False]},
            note=STR,
            values=BOOL,
            prefix=STR,
            suffix=STR,
            format=LOCALE,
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
    Element(
        "quote",
        "A quote: `text` revealed word by word over `dur` s from `start`, then `author`,"
        " `role` and an `avatar` picture (a path or {src, fit, focal}) fade in.",
        obj(["text"], text=STR, author=STR, role=STR, avatar=PICTURE, **TIMING),
        COMMON,
        example={
            "type": "quote",
            "text": "We shipped in a week.",
            "author": "A. Founder",
            "role": "CEO",
        },  # fmt: skip
        style_keys=BOX_KEYS,
        measure=_quote_size,
    ),
    Element(
        "team",
        "People cards: `people` [{name, role, photo}] in `cols` (default up to 4), staggered"
        " in over `dur` s from `start`; initials stand in for a missing `photo`.",
        obj(
            ["people"],
            people={"type": "array", "items": PERSON, "minItems": 1, "maxItems": 12},
            cols={"type": "integer", "minimum": 1, "maximum": 6},
            **TIMING,
        ),
        COMMON,
        example={
            "type": "team",
            "people": [
                {"name": "Ada Byron", "role": "Founder"},
                {"name": "Alan Kay", "role": "CTO"},
            ],
        },  # fmt: skip
        style_keys=BOX_KEYS,
        measure=_team_size,
    ),
    Element(
        "logo-wall",
        "Your logos: `logos` [picture, ...] in `cols` (default up to 5), staggered in; or"
        " `marquee: true`, one row scrolling left at `speed` px/s (default 60). No logos built"
        " in.",
        obj(
            ["logos"],
            logos={"type": "array", "items": PICTURE, "minItems": 1, "maxItems": 24},
            cols={"type": "integer", "minimum": 1, "maximum": 8},
            marquee=BOOL,
            speed=POS,
            **TIMING,
        ),
        COMMON,
        example={"type": "logo-wall", "logos": ["acme.png", "globex.svg"]},
        style_keys=MEDIA_KEYS,
        measure=_logo_wall_size,
    ),
    Element(
        "feature-grid",
        "Feature cards: `items` [{icon, title, text}] (icon: an `icon` name, Lucide's subset"
        " among them) in `cols` (default up to 3), staggered in over `dur` s from `start`.",
        obj(
            ["items"],
            items={"type": "array", "items": FEATURE, "minItems": 1, "maxItems": 12},
            cols={"type": "integer", "minimum": 1, "maximum": 4},
            **TIMING,
        ),
        COMMON,
        example={
            "type": "feature-grid",
            "items": [{"icon": "zap", "title": "Fast"}, {"icon": "lock", "title": "Private"}],
        },  # fmt: skip
        style_keys=BOX_KEYS,
        measure=_feature_size,
    ),
    Element(
        "before-after",
        "A wipe between `before` and `after` (pictures, or {id} of an element on the canvas,"
        " masked): the handle moves from the right edge to `split` (0-1, default 0.5) over"
        " `dur` s from `start`; `labels` [before, after].",
        obj(
            ["before", "after"],
            before=SIDE,
            after=SIDE,
            split={"type": "number", "minimum": 0, "maximum": 1},
            labels={"type": "array", "items": STR, "minItems": 2, "maxItems": 2},
            **TIMING,
        ),
        COMMON,
        GROWTH_SIZE,
        {"type": "before-after", "before": "old.png", "after": "new.png", "split": 0.4},
        style_keys=MEDIA_KEYS,
        measure=_before_after_size,
    ),
    Element(
        "cta",
        "A call to action: `text`, a `button` that pops in then pulses, and a `url` shown as"
        " text, in over `dur` s from `start`.",
        obj(["text", "button"], text=STR, button=STR, url=STR, **TIMING),
        COMMON,
        example={
            "type": "cta",
            "text": "Try it today",
            "button": "Get started",
            "url": "example.com",
        },  # fmt: skip
        style_keys=BOX_KEYS,
        measure=_cta_size,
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
            elif kind == "before-after":
                ids = {e.get("id") for _, e in elements_of(scene)} - {el.get("id")}
                for key in ("before", "after"):
                    side = el.get(key)
                    if isinstance(side, dict) and "id" in side and side["id"] not in ids:
                        bad([*parts, key, "id"], i, f"no other element has id {side['id']!r}")
    return out


STORY = {e.name for e in STORY_ELEMENTS}
Asset = Callable[[Any, list[Any]], Json | None]


def _pictures(el: Json) -> list[list[Any]]:
    """Where `el`'s picture fields are, below the element."""
    kind = el.get("type")
    if kind == "quote" and "avatar" in el:
        return [["avatar"]]
    if kind == "team":
        return [["people", j, "photo"] for j, p in enumerate(el["people"]) if "photo" in p]
    if kind == "logo-wall":
        return [["logos", j] for j in range(len(el["logos"]))]
    if kind == "before-after":
        return [[k] for k in ("before", "after") if not isinstance(el[k], dict) or "src" in el[k]]
    return []


def prepare(board: Json, asset: Asset) -> None:
    """In place, on a valid board: each story element's pictures as {src: asset(path), fit?,
    focal?} (`asset` reports E-ASSET at the pointer it is given) and its `_pad`, `_gap` px
    from the board's density part."""
    from reelspec.layout import _density  # layout imports the element registry

    gap, pad = _density(board)
    for i, scene in enumerate(board["scenes"]):
        for parts, el in elements_of(scene):
            if el.get("type") not in STORY:
                continue
            el["_pad"], el["_gap"] = pad, gap
            for sub in _pictures(el):
                *up, last = sub
                node = el
                for k in up:
                    node = node[k]
                given = node[last]
                pic, at = (
                    (given, [*sub, "src"]) if isinstance(given, dict) else ({"src": given}, sub)
                )
                node[last] = {**pic, "src": asset(pic["src"], ["scenes", i, *parts, *at])}


STORY_CHECK = Check("story", "Story elements' values JSON Schema cannot check.", _story_findings)

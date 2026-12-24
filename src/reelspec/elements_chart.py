"""The `chart` element (R26, X3-a), drawn as SVG by `runtime/elements/chart.js`.

`kind: bar|column|line|area`; `data` is a list of numbers, or `{series: [{name, data, color}]}`;
`labels` name the categories; `axes: {y: [lo, hi], ticks}` (or `false`) draws the value ticks and
category labels. `reveal: sweep` shows each series from the left (bars clipped, a line drawn up to
the edge), `rise` grows values from the baseline; both from `start` s over `dur` s at `ease`, each
series (`sweep`, and `rise` on lines) or bar (`rise` on bars) `stagger` s after the one before.
`tip: true` puts a dot with a halo at each line's current end; `highlight` is a category index or a
series name, and dims the rest; `min` or `max` finds the category of the first series' smallest or
largest value. An arrow, a callout or a highlight may point at one value of the first series:
`<id>#<category index>`, or `<id>#highlight` (`targets`).

A series may give `fn`, a formula of x, instead of `data`, drawn over the chart's `domain`
(see `formula`): the x axis then shows numbers (or `labels`, spread evenly), and what runs
past `axes.y` is cut at the plot's edge. `weight: bold` draws thicker lines and larger
numbers, to be read over a video.

A chart with an `id` and a `ref` line gets a `chart-ref` element `<id>.ref` at resolve
(`chart_refs`), so the line is a timeline target: `animate` with `to: {y}` moves it.
"""

from reelspec.elements import Element, elements_of
from reelspec.elements_basic import COMMON
from reelspec.elements_connect import DASH
from reelspec.templates import BOOL, EASE, NUM, SPAN, STR, Json, obj

FORMULA: Json = {
    **STR,
    "description": "A formula of x: 2^x - 1, 3*sin(2*x), log2(x), ln, sqrt, abs, exp, pi.",
}
NUMS: Json = {"type": "array", "items": NUM, "minItems": 1}
SECONDS: Json = {"type": "number", "minimum": 0}
SERIES = {
    **obj([], name=STR, data=NUMS, fn=FORMULA, color=STR),
    "oneOf": [{"required": ["data"]}, {"required": ["fn"]}],
}
REF_FIELDS: Json = {"dash": DASH, "label": STR, "color": STR}
AXES: Json = {
    "anyOf": [
        {"const": False},
        obj(
            [],
            y={"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
            ticks={"type": "integer", "minimum": 1, "maximum": 10},
        ),
    ]
}

CHART_ELEMENTS: list[Element] = [
    Element(
        "chart",
        "A chart: `kind` bar, column (default), line or area; `data` [numbers] or {series:"
        " [{name, data, color}]}, or a formula per series, {series: [{name, fn: 2^x - 1}]}, over"
        " `domain: [from, to]`; `labels`, `axes: {y: [lo, hi], ticks}` or false; `ref: {y,"
        " dash, label}` a reference line, moved as `<id>.ref` (`animate` `to: {y}`); `tip`"
        " a dot with a halo at a line's end; `highlight` a category index, a series name, `min` or"
        " `max`; an arrow or callout points at one value with `<id>#<index>` or `<id>#highlight`;"
        " `weight: bold` thick lines and large numbers, to lay over a video;"
        " `reveal: sweep|rise` from `start` over `dur` s, `stagger` s per series or bar.",
        obj(
            ["data"],
            kind={"enum": ["bar", "column", "line", "area"]},
            data={
                "anyOf": [
                    NUMS,
                    obj(["series"], series={"type": "array", "items": SERIES, "minItems": 1}),
                ]
            },
            labels={"type": "array", "items": STR},
            axes=AXES,
            domain={**SPAN, "description": "The values of x that each `fn` is drawn over."},
            ref=obj(["y"], y=NUM, **REF_FIELDS),
            tip=BOOL,
            weight={"enum": ["normal", "bold"]},
            highlight={"anyOf": [{"type": "integer", "minimum": 0}, STR]},
            reveal={"enum": ["sweep", "rise"]},
            start=SECONDS,
            dur=SECONDS,
            stagger=SECONDS,
            ease=EASE,
        ),  # fmt: skip
        COMMON,
        (640, 400),
        {"type": "chart", "kind": "line", "data": [12, 30, 55, 80], "reveal": "sweep"},
    ),
    Element(
        "chart-ref",
        "Made at resolve from a chart's `ref` as `<chart id>.ref` (not written by hand): the"
        " chart draws its line at value `y`, which `animate` `to: {y}` moves.",
        obj(["chart", "y"], chart=STR, y=NUM, **REF_FIELDS),
        (),
        example={"type": "chart-ref", "chart": "c", "y": 80},
    ),
]


def targets(scene: Json) -> dict[str, str]:
    """`<chart id>#<category index>` and `#highlight` -> `chart`, for each chart of numbers."""
    out: dict[str, str] = {}
    for _, el in elements_of(scene):
        if el.get("type") != "chart" or "id" not in el or "domain" in el:
            continue
        data, mark = el["data"], el.get("highlight")
        series = [{"data": data}] if isinstance(data, list) else data["series"]
        values = series[0].get("data", [])
        out |= {f"{el['id']}#{i}": "chart" for i, v in enumerate(values) if v is not None}
        found = f"{el['id']}#{mark}" in out if isinstance(mark, int) else mark in ("min", "max")
        if found and all(s.get("name") != mark for s in series):
            out[f"{el['id']}#highlight"] = "chart"
    return out


def chart_refs(board: Json) -> None:
    """Add a `chart-ref` element `<id>.ref` beside every chart with an `id` and a `ref`.
    Changes `board` in place (resolve's own copy)."""
    for scene in board["scenes"]:
        holders: list[list[Json]] = []
        for key in ("canvas", "overlays"):
            part = scene.get(key)
            els = part.get("elements") if isinstance(part, dict) else part
            if isinstance(els, list):
                holders.append(els)
        charts = [el for _, el in elements_of(scene) if el.get("type") == "chart"]
        for els in holders:
            els += [
                {"id": f"{el['id']}.ref", "type": "chart-ref", "chart": el["id"], **el["ref"]}
                for el in charts
                if "id" in el and "ref" in el and any(e is el for e in els)
            ]

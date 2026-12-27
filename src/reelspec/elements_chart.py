"""The `chart` element (R26, X3-a), drawn as SVG by `runtime/elements/chart.js`.

`kind: bar|column|line|area`; `data` is a list of numbers, or `{series: [{name, data, color}]}`;
`labels` name the categories; `axes: {y: [lo, hi], ticks}` (or `false`) draws the value ticks and
category labels. `reveal: sweep` shows each series from the left (bars clipped, a line drawn up to
the edge), `rise` grows values from the baseline; both from `start` s over `dur` s at `ease`, each
series (`sweep`, and `rise` on lines) or bar (`rise` on bars) `stagger` s after the one before.
`tip: true` puts a dot with a halo at each line's current end; `highlight` is a category index or a
series name, and dims the rest; `min` or `max` finds the category of the first series' smallest or
largest value. An arrow, a callout or a highlight may point at one value of the first series:
`<id>#<category index>`, `<id>#min`, `<id>#max` or `<id>#highlight` (`targets`).

A series may give `fn`, a formula of x, instead of `data`, drawn over the chart's `domain`
(see `formula`): the x axis then shows numbers (or `labels`, spread evenly), and what runs
past `axes.y` is cut at the plot's edge. `weight: bold` draws thicker lines and larger
numbers, to be read over a video.

`kind: scatter` takes `[x, y]` or `[x, y, size]` points, `labels` naming those of the first
series; `pie` and `donut` one list of numbers, a share each (`runtime/elements/pie.js`), `labels`
naming them. `stack: true` puts the series of bars on each other, `legend: true` writes the series'
names above, `values: true` each value (`percent` on a pie), as `prefix`, `suffix` and the digit
groups of `format` say, the axis too. `animate` with `to: {data}` takes the values to others of the
same shape, series matched by name: `prepare` lists every state in the chart's `_states`, so
that its axis holds them all; `misfit` and `data_misfit` say what does not fit.

A chart with an `id` and a `ref` line gets a `chart-ref` element `<id>.ref` at resolve
(`chart_refs`), so the line is a timeline target: `animate` with `to: {y}` moves it.
"""

from typing import Any

from reelspec import timing
from reelspec.elements import Element, Parts, elements_of, timelines_of
from reelspec.elements_basic import COMMON
from reelspec.elements_connect import DASH
from reelspec.templates import BOOL, EASE, LOCALE, NUM, POS, SPAN, STR, Json, obj

FORMULA: Json = {
    **STR,
    "description": "A formula of x: 2^x - 1, 3*sin(2*x), log2(x), ln, sqrt, abs, exp, pi.",
}
NUMS: Json = {"type": "array", "items": NUM, "minItems": 1}
POINTS: Json = {
    "type": "array",
    "items": {"type": "array", "items": NUM, "minItems": 2, "maxItems": 3},
    "minItems": 1,
}
VALUES: Json = {"anyOf": [NUMS, POINTS]}
SECONDS: Json = {"type": "number", "minimum": 0}
SERIES = {
    **obj([], name=STR, data=VALUES, fn=FORMULA, color=STR),
    "oneOf": [{"required": ["data"]}, {"required": ["fn"]}],
}
PICKED = {"min": min, "max": max}
PICKS: Json = {
    "type": "object",
    "patternProperties": {
        "^(min|max|[0-9]{1,6})$": {"anyOf": [STR, obj([], color=STR, at=SECONDS)]}
    },
    "additionalProperties": False,
    "minProperties": 1,
    "description": "Bars in their own colour, the rest as they are; `at`: from that second on.",
}
REF_FIELDS: Json = {"dash": DASH, "label": STR, "color": STR}
AXES: Json = {
    "anyOf": [
        {"const": False},
        obj(
            [],
            y={"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
            x={"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
            ticks={"type": "integer", "minimum": 1, "maximum": 10},
        ),
    ]
}
DATA: Json = {
    "anyOf": [
        NUMS,
        POINTS,
        obj(["series"], series={"type": "array", "items": SERIES, "minItems": 1}),
    ]
}
ROUND = ("pie", "donut")
# the kinds each of these fields is for
KIND_FIELDS = {
    "stack": ("bar", "column"),
    "hole": ("donut",),
    "colors": ROUND,
    "legend": ("bar", "column", "line", "area", "scatter"),
    "values": ("bar", "column", "line", "area", *ROUND),
}
# fields the newer kinds have no place for (the older ones let some pass unread)
NOT_ON = {
    **dict.fromkeys(ROUND, ("axes", "ref", "tip", "domain")),
    "scatter": ("tip", "domain"),
}

CHART_ELEMENTS: list[Element] = [
    Element(
        "chart",
        "A chart: `kind` bar, column (default), line, area, pie, donut or scatter; `data` [numbers]"
        " ([[x, y], ...] or [x, y, size] on a scatter) or {series: [{name, data, color}]};"
        " `stack: true` bars on each other, `legend: true` the series' names, `values: true` each"
        " value written (`percent` on a pie), with `prefix`, `suffix` and the digit groups of"
        " `format` (en-US, de-DE), on the axis too; `colors` of a pie's shares, `hole` of a donut;"
        " `animate` `to: {data: [...]}` changes the values. Or a formula per"
        " series, {series: [{name, fn: 2^x - 1}]}, over"
        " `domain: [from, to]`; `labels`, `axes: {y: [lo, hi], ticks}` or false;"
        " `ref: {y, dash, label}` a reference line, moved as `<id>.ref` (`animate` `to: {y}`);"
        " `tip` a dot with a halo at a line's end; `highlight` a category index, a series name,"
        " `min` or `max`, the rest dimmed, or bars each in a colour, from a time on:"
        " `{min: green, max: {color: red, at: 5}}`; an arrow or callout points at one value with"
        " `<id>#<index>`, `<id>#min`, `<id>#max` or `<id>#highlight`;"
        " `text_size` its labels' px (18); `size: fill` takes its cell in"
        " a container; `weight: bold` thick"
        " lines and large numbers, to lay over a video;"
        " `reveal: sweep|rise` from `start` over `dur` s, `stagger` s per series or bar.",
        obj(
            ["data"],
            kind={"enum": ["bar", "column", "line", "area", "pie", "donut", "scatter"]},
            data=DATA,
            size={
                "anyOf": [
                    {"const": "fill"},
                    {"type": "array", "items": POS, "minItems": 2, "maxItems": 2},
                ],
                "description": "In a container: the cell it is in, or [w, h] (640 x 400).",
            },
            stack=BOOL,
            legend=BOOL,
            values={"anyOf": [BOOL, {"const": "percent"}]},
            format=LOCALE,
            prefix=STR,
            suffix=STR,
            colors={"type": "array", "items": STR, "minItems": 1},
            hole={"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1},
            labels={"type": "array", "items": STR},
            axes=AXES,
            domain={**SPAN, "description": "The values of x that each `fn` is drawn over."},
            ref=obj(["y"], y=NUM, **REF_FIELDS),
            tip=BOOL,
            weight={"enum": ["normal", "bold"]},
            text_size={**POS, "description": "The size of its labels in px (18)."},
            highlight={"anyOf": [{"type": "integer", "minimum": 0}, STR, PICKS]},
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
        if any(v is not None for v in values):
            out |= {f"{el['id']}#{end}": "chart" for end in ("min", "max")}
        if isinstance(mark, dict):
            continue
        named = el.get("kind") in ROUND and mark in el.get("labels", ())
        found = f"{el['id']}#{mark}" in out if isinstance(mark, int) else mark in ("min", "max")
        if named or found and all(s.get("name") != mark for s in series):
            out[f"{el['id']}#highlight"] = "chart"
    return out


def _series(data: Any) -> list[Json]:
    return [{"data": data}] if isinstance(data, list) else list(data["series"])


def _shape(data: Json) -> list[Json]:
    """What two states of a chart must share: each series' name and what each value is."""
    return [
        {
            "name": s.get("name"),
            "data": [len(v) if isinstance(v, list) else 0 for v in s.get("data", ())],
        }
        for s in _series(data)
    ]


def misfit(el: Json, data: Any = None) -> tuple[Parts, str]:
    """(field, why) a `chart` has a field or data its kind does not take. `data`: checked in
    place of the chart's own (what an `animate` turns it into)."""
    kind = el.get("kind", "column")
    if data is None:
        for key, kinds in KIND_FIELDS.items():
            if el.get(key) and kind not in kinds:
                return [key], f"`{key}` is for `kind: {' or '.join(kinds)}`, not `{kind}`"
        for key in NOT_ON.get(kind, ()):
            if el.get(key):
                return [key], f"a `{kind}` chart has no `{key}`"
        if isinstance(el.get("axes"), dict) and "x" in el["axes"] and kind != "scatter":
            return ["axes", "x"], "`axes: {x}` is for `kind: scatter`; others name x by `labels`"
        if el.get("values") == "percent" and kind not in ROUND:
            return ["values"], "`values: percent` is for a pie or a donut"
        if "domain" in el and el.get("values"):
            return ["values"], "a formula has no values to write; use `data`"
        if el.get("legend") and not any("name" in s for s in _series(el["data"])):
            return ["legend"], "`legend` writes the series' names; give `data: {series: [{name}]}`"
        if "size" in el and "at" in el:
            return ["size"], "`size` is for a chart in a container; at `at`, give [x, y, w, h]"
        if el.get("stack") and isinstance(el.get("axes"), dict) and "y" in el["axes"]:
            lo, hi = sorted(el["axes"]["y"])
            if lo > 0 or hi < 0:
                return ["axes", "y"], "a stack stands on 0: `axes: {y}` must hold it"
        data = el["data"]
        if isinstance(picks := el.get("highlight"), dict):
            if kind not in ("column", "bar") or el.get("stack") or len(_series(data)) > 1:
                return [
                    "highlight"
                ], "colours for single bars are for a `column` or `bar` of one list"
            many = len(_series(data)[0].get("data", ()))
            for key in picks:
                if key.endswith("\n"):  # `$` lets it through
                    return ["highlight", key], "a bar is `min`, `max` or an index"
                if key.isdigit() and int(key) >= many:
                    return ["highlight", key], f"there are {many} values, 0 to {many - 1}"
            values = _series(data)[0].get("data", ())
            if values and all(isinstance(v, int | float) for v in values):
                bars: dict[int, str] = {}
                for key in picks:
                    bar = int(key) if key.isdigit() else values.index(PICKED[key](values))
                    if bar in bars and not (key in PICKED and bars[bar] in PICKED):
                        return ["highlight", key], f"it is the same bar as `{bars[bar]}`"
                    bars[bar] = key
        elif kind in NOT_ON and "highlight" in el and isinstance(data, list):
            mark, many = el["highlight"], len(data)
            if isinstance(mark, int) and mark >= many:
                return ["highlight"], f"there are {many} values, 0 to {many - 1}"
            known = mark in ("min", "max") or (kind in ROUND and mark in el.get("labels", ()))
            if isinstance(mark, str) and not known:
                return ["highlight"], f"{mark!r} is no label here; use one, an index, min or max"
    if kind in ROUND and isinstance(data, dict):
        return ["data"], f"a `{kind}` takes one list of numbers, a share each"
    for j, s in enumerate(_series(data)):
        at: Parts = ["data"] if isinstance(data, list) else ["data", "series", j, "data"]
        values = s.get("data", [])
        points = [isinstance(v, list) for v in values]
        if "fn" not in s and any(p is not (kind == "scatter") for p in points):
            what = "[x, y] points" if kind == "scatter" else "numbers"
            return at, f"`kind: {kind}` takes {what}"
        if kind in ROUND and (min(values) < 0 or not any(values)):
            return at, f"the shares of a `{kind}` are 0 or more, and not all 0"
        if kind == "scatter" and any(len(v) == 3 and v[2] < 0 for v in values):
            return at, "a point's size is 0 or more"
    return [], ""


def _in_order(el: Json, data: Json) -> Json:
    """`data` with its series in the order the chart has them, when names say which is which."""
    names = [s.get("name") for s in _series(el["data"])]
    if isinstance(data, list) or None in names or len(set(names)) < len(names):
        return data
    given = {s.get("name"): s for s in data["series"]}
    return (
        {"series": [given[n] for n in names]}
        if set(given) == set(names) and len(data["series"]) == len(names)
        else data
    )


def data_misfit(el: Json, data: Json) -> str:
    """Why an `animate` cannot take the chart `el` to `data`, or ""."""
    if el.get("type") != "chart":
        return "`data` is a chart's"
    if any("fn" in s for s in [*_series(el["data"]), *_series(data)]):
        return "a formula's curve has no data to change"
    why = misfit(el, data)[1]
    if why:
        return why
    if isinstance(data, list) is not isinstance(el["data"], list):
        return "give `data` in the chart's own form: a list, or `{series: [...]}`"
    was, now = _shape(el["data"]), _shape(_in_order(el, data))
    if len(was) != len(now) or any(
        a["data"] != b["data"] or b["name"] not in (None, a["name"])
        for a, b in zip(was, now, strict=True)
    ):
        return "`data` needs the same series, and as many values in each, as the chart has"
    return ""


def prepare(board: Json) -> None:
    """Give each chart whose data an `animate` changes its `_states`, and all of them the
    `format` of `defaults.numbers`.
    Changes `board` in place (resolve's own copy); what does not fit is left to `check`."""
    numbers = (board.get("defaults") or {}).get("numbers")
    for scene in board["scenes"]:
        charts: dict[str, Json] = {}
        for parts, el in elements_of(scene):
            if el.get("type") == "chart":
                if numbers and "domain" not in el:
                    el.setdefault("format", numbers)
                charts |= {
                    key: el for key in (el.get("id"), "".join(f"/{p}" for p in parts)) if key
                }
        for _, entries in timelines_of(scene):
            for entry in entries:
                changed = entry.get("to", {}) if entry.get("action") == "animate" else {}
                named = [t for t in timing.targets_of(entry) if isinstance(t, str) and t in charts]
                for el in [charts[t] for t in named]:
                    if "data" in changed and not data_misfit(el, changed["data"]):
                        el.setdefault("_states", []).append(changed["data"])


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

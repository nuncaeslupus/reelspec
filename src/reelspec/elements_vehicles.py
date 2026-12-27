"""The `vehicle` element: what rolls, floats or flies, from `assets/vehicles.yaml`, moved by
`runtime/elements/vehicle.js`. A `road` body is made here from a few numbers; the others are parts.
The page gets one drawing (`_of`): what lies under, parts, wheels and what spins."""

from pathlib import Path
from typing import Any

import yaml

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.figures import figure_of, figure_schema
from reelspec.templates import BOOL, STR, Json, obj

_DATA: Json = yaml.safe_load(
    (Path(__file__).parent / "assets" / "vehicles.yaml").read_text(encoding="utf-8")
)
KINDS: Json = _DATA["kinds"]
COLORS = tuple(_DATA["colors"])
STANDS = ("seat", "road", "view", "wheels", "spokes", "sway", "spin", "siren", "float", "colors")
RIDDEN = tuple(k for k, v in KINDS.items() if "seat" in v)
Part = list[Any]


def _round(points: list[tuple[float, float]], radii: list[float]) -> str:
    """A closed path through the points, each corner rounded."""
    out: list[str] = []
    n = len(points)
    for i, (x, y) in enumerate(points):
        r, ends = radii[i], []
        for px, py in (points[i - 1], points[(i + 1) % n]):
            long = max(((px - x) ** 2 + (py - y) ** 2) ** 0.5, 1e-6)
            k = min(r / long, 0.5)
            ends.append((x + (px - x) * k, y + (py - y) * k))
        (ax, ay), (bx, by) = ends
        out.append(f"{'L' if out else 'M'}{ax:.1f} {ay:.1f}Q{x:.1f} {y:.1f} {bx:.1f} {by:.1f}")
    return "".join(out) + "Z"


def _road(road: Json, windows: int | None) -> tuple[list[float], list[Part]]:
    """The body, its windows, lamps and door lines, from its numbers."""
    long, tall, roof = road["long"], road["tall"], 1.5
    belt, low, x0 = tall - road["belt"], tall - road["clear"], road.get("back", 0) * long
    a, b, c, d = (share * long for share in road["cabin"])
    front, nose = long - 1, belt + road["nose"]
    body = [(x0 + 1, low), (x0 + 1, belt), (a, belt), (b, roof), (c, roof), (d, belt)]
    body += [(front, nose), (front, low)]
    if a - x0 < 0.02 * long:  # no boot: the back goes straight up
        del body[1:3]
        body.insert(1, (x0 + 1, belt + 4))
    corner = [6.0, *[8.0] * (len(body) - 2), 6.0]
    parts: list[Part] = [["path", {"fill": "body", "d": _round(body, corner)}]]
    pad, top, count = 5.0, roof + 6, windows if windows is not None else road["windows"]
    slope_b, slope_f = (b - a) / (belt - roof), (d - c) / (belt - roof)
    at_back = max(road.get("from", 0) * long, x0)
    left = [max(a + slope_b * (belt - y) + pad, at_back) for y in (belt, top)]
    right = [d - slope_f * (belt - y) - pad for y in (belt, top)]
    count = min(count, max(1, int((right[1] - left[1]) / 14)))  # as many as fit
    for i in range(count):  # posts stand upright between the slanted ends
        wide = (right[1] - left[1]) / count
        x1 = left if i == 0 else [left[1] + wide * i + 2] * 2
        x2 = right if i == count - 1 else [left[1] + wide * (i + 1) - 2] * 2
        pane = [(x1[0], belt), (x1[1], top), (x2[1], top), (x2[0], belt)]
        parts.append(["path", {"fill": "glass", "d": _round(pane, [3.0] * 4)}])
    line = {"fill": "none", "stroke": "dark", "stroke-opacity": 0.25, "stroke-width": 1.8}
    if count <= 3:
        door = left[1] + (right[1] - left[1]) * (0.5 if count > 1 else 0.1)
        handle = f"M{door:.1f} {belt + 1}V{low - 3}M{door - 14:.1f} {belt + 8}h8"
        parts.append(["path", {**line, "d": handle}])
    lamp = {"fill": "lamp", "x": front - 8, "y": nose + 5, "width": 8, "height": 7, "rx": 2}
    tail = {"fill": "tail", "x": x0 + 1, "y": belt + 6, "width": 5, "height": 9, "rx": 2}
    parts += [["rect", lamp], *([["rect", tail]] if not x0 else [])]
    parts.append(
        ["path", {"fill": "dark", "d": f"M{x0 + 4} {low - 4}H{front - 2}V{low}H{x0 + 4}Z"}]
    )
    return [long, tall], parts


def _rows(parts: list[Part]) -> list[Part]:
    """`rows`: one rectangle `count` times, each `step` further on."""
    out: list[Part] = []
    for tag, of in parts:
        if tag != "rows":
            out.append([tag, of])
            continue
        one = {k: v for k, v in of.items() if k not in ("step", "count")}
        out += [["rect", one | {"x": of["x"] + of["step"] * i}] for i in range(of["count"])]
    return out


def view_of(el: Json) -> tuple[float, float]:
    """How wide and high the drawing is, with the room for who rides it (vehicle.js)."""
    of = vehicle_of(el)
    wide, high = of["view"]
    if of["rider"]:
        high += of["seat"]["head"] + (36 if of["rider"]["grip"] else 0)
    return wide, high


def vehicle_of(el: Json) -> Json:
    """The whole drawing of a `vehicle`: its kind's, the kind that one is made on, and its own."""
    own: Json = KINDS[el["kind"]]
    base: Json = KINDS[own["under"]] if isinstance(own.get("under"), str) else {}
    kind = {k: own.get(k, base.get(k)) for k in STANDS}
    under = own["under"] if isinstance(own.get("under"), list) else base.get("under", [])
    view = kind["view"]
    parts: list[Part] = []
    if kind["road"]:
        view, parts = _road(kind["road"], el.get("windows"))
    parts = [*parts, *base.get("parts", []), *own.get("parts", [])]
    colors = {**_DATA["colors"], **(own.get("colors") or {}), **el.get("colors", {})}
    return {
        "view": view,
        "under": under,
        "parts": _rows(parts),
        "wheels": kind["wheels"] or [],
        "spokes": kind["spokes"] or 0,
        "spin": kind["spin"] or [],
        "siren": kind["siren"],
        "seat": kind["seat"],
        "rider": figure_of(el["rider"]) if "rider" in el and kind["seat"] else None,
        "colors": colors,
        "sway": el.get("sway", kind["sway"] or 0),
        "rocks": "sway" in el,
        "speed": el.get("speed", 0),
        "float": kind["float"],
    }


def rides(of: Json) -> bool:
    """Whether a resolved vehicle moves by itself."""
    return bool(
        of["rider"] or of["sway"] or of["spin"] or of["siren"] or (of["speed"] and of["wheels"])
    )


VEHICLE = Element(
    "vehicle",
    f"Something to go in, seen from the side: `kind` {', '.join(KINDS)}. It goes to the right"
    " (`flip: true`: to the left) and stands on the lower edge of its box; its wheels turn as far"
    " as `animate` or `along` takes it, or at `speed` px/s when the road moves instead. `sway` 0"
    " to 1 rocks it; a boat over a `sea` floats on its waves by itself; `windows` of a road one,"
    " as many as fit;"
    f" `rider`: who is on a {', '.join(RIDDEN)}, a figure's name or settings as `person` takes;"
    f" `colors: {{{', '.join(COLORS)}}}`.",
    obj(
        ["kind"],
        kind={"enum": list(KINDS)},
        colors=obj([], **dict.fromkeys(COLORS, STR)),
        windows={"type": "integer", "minimum": 0, "maximum": 20},
        speed={"type": "number", "minimum": -20000, "maximum": 20000},
        sway={"type": "number", "minimum": 0, "maximum": 1},
        flip=BOOL,
        rider={**figure_schema({}), "description": "As a `person`'s `figure`."},
    ),
    (*COMMON, "set"),
    (400, 200),
    {"type": "vehicle", "kind": "car", "colors": {"body": "#d0342c"}},
)
VEHICLE_ELEMENTS = [VEHICLE]

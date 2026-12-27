"""`map`: the world, a continent or some countries, with places and the routes between them.

Drawn here as an SVG in the layout of a diagram's (`elements_diagram`), so its pieces are
targets in the same way, `runtime/elements/map.js` colours it, and every action, camera move and
`along` that takes `<diagram id>#<piece>` takes `<map id>#ES`, `<map id>#madrid` and
`<map id>#madrid->tokyo`.

- Outlines: `assets/world.json`, made by `scripts/build_world.py` from Natural Earth 1:50m
  (public domain; borders as they are held on the ground). Its lines are shared by the two
  countries they part, so they are thinned out once, to what the drawing's size can show
  (`DETAIL` px, less when the camera zooms in), and no gap opens between neighbours.
- The world is drawn in the Equal Earth projection, without Antarctica; anything smaller in
  Lambert's equal-area one about its own middle, so a country keeps its shape and its size
  beside its neighbours, which are drawn as far as the box goes.
- `night` moves over it as it does on its date (`daylight.py`); `{sunset}` in a point's text is
  the time the sun sets there, and the point shows as the night gets to it.
- `highlight` colours countries one after another, then the `points` show, each route is drawn
  from one place to the next and the place it goes to shows as it arrives.
"""

import datetime as dt
import json
import math
from collections.abc import Callable, Iterable
from functools import cache
from html import escape
from pathlib import Path
from typing import Any

from reelspec import daylight
from reelspec.elements import Element, elements_of, timelines_of
from reelspec.elements_basic import COMMON
from reelspec.elements_weather import COLORS as SKY
from reelspec.elements_weather import KINDS as WEATHERS
from reelspec.templates import BOOL, EASE, NUM, POS, STR, Json, obj

XY = tuple[float, float]
Bounds = tuple[float, float, float, float]  # west, south, east, north (or px)
Projection = Callable[[float, float], XY | None]  # lon, lat -> x, y; None: not on the map
Back = Callable[[float, float], XY]  # x, y -> lon, lat
CLOCK: Json = {"anyOf": [STR, {"type": "integer", "minimum": 0}]}  # 17:30 bare is 1050 in YAML
Wrong = tuple[list[Any], str]  # path in the element, why
WORLD = Path(__file__).with_name("assets") / "world.json"
SIZE = (960.0, 540.0)
DETAIL = 0.6  # px a border may be off by
SPECK = 1.0  # px^2 below which an island that is not the whole country is left out
PAD = 0.06  # of the box, round what `area` names
STEP = 0.4  # s for each thing that shows, when no `dur` is given; a route takes two
EDGE = 4.0  # px of land drawn past the box, where its border line is not seen
FAR = math.radians(100)  # from the middle: beyond it the equal-area projection only smears
CONTINENTS = {
    # west, south, east, north: what a map of it shows, not every island that belongs to it
    "africa": ("AF", (-19, -36, 52, 38)),
    "asia": ("AS", (40, -11, 148, 56)),
    "europe": ("EU", (-12, 35, 42, 71)),
    "north-america": ("NA", (-150, 8, -55, 68)),
    "south-america": ("SA", (-82, -56, -34, 13)),
    "oceania": ("OC", (112, -48, 180, 4)),
    "antarctica": ("AN", (-180, -90, 180, -66)),
}
SIDES = ("right", "left", "top", "bottom")
LAT: Json = {"type": "number", "minimum": -90, "maximum": 90}
LON: Json = {"type": "number", "minimum": -180, "maximum": 180}
SECONDS: Json = {"type": "number", "minimum": 0}

MAP = Element(
    "map",
    "A map of the `area` (the world, a continent, a country or a list of them): countries to"
    " `highlight`, `points` by `lat` and `lon` or `country`, and `routes` between them, shown"
    " one by one over `dur` s from `start`. `<id>#ES`, `<id>#<point>` and `<id>#<from>-><to>`"
    " are targets of actions, the camera and `along`. `night: {date, zone}` darkens it as the sun"
    " sets, over `dur` s from `at`: a point whose text has `{sunset}` gets that time and shows as"
    " it comes. `water`: the sea's colour. Countries by code (ES, JPN) or English name.",
    obj(
        [],
        area={
            "anyOf": [STR, {"type": "array", "items": STR, "minItems": 1}],
            "description": "`world` (default), `europe`, `africa`, `asia`, `north-america`,"
            " `south-america`, `oceania`, `antarctica`, a country, or a list of countries.",
        },
        highlight={
            "anyOf": [
                {"type": "array", "items": STR, "minItems": 1},
                {"type": "object", "additionalProperties": STR, "minProperties": 1},
            ],
            "description": "Countries in the accent colour, or `{<country>: <colour>}`.",
        },
        points={
            "type": "array",
            "minItems": 1,
            "items": {
                **obj(
                    [],
                    id=STR,
                    lat=LAT,
                    lon=LON,
                    country=STR,
                    text=STR,
                    color=STR,
                    side={"enum": list(SIDES)},
                    size={"type": "number", "minimum": 0},
                    weather={"enum": list(WEATHERS)},
                ),
                "anyOf": [{"required": ["lat", "lon"]}, {"required": ["country"]}],
            },
            "description": "Places, by `lat` and `lon` or in the middle of a `country`, with a"
            " `text` at a `side` of the dot (`size` px across, 14; 0 for the text alone)."
            " `weather: rain` draws that there in place of the dot (90 px).",
        },
        routes={
            "type": "array",
            "minItems": 1,
            "items": obj(["from", "to"], to=STR, color=STR, bend=NUM, dash=BOOL, **{"from": STR}),
            "description": "Lines between points (their `id`) or countries; `bend` is how far"
            " they arch, in their length (0.2; 0 straight).",
        },
        fill={**STR, "description": "The land's colour."},
        stroke={**STR, "description": "The borders' colour."},
        water={**STR, "description": "The colour of the sea, over the whole box."},
        night={
            **obj(
                ["date"],
                date=STR,
                zone={"anyOf": [NUM, STR]},
                at=SECONDS,
                dur=POS,
                color=STR,
                **{"from": CLOCK, "to": CLOCK},
            ),
            "description": "The night of a `date` (2026-12-03) coming over the map, from `at` (0)"
            " over `dur` s (6). `from`, `to`: the clock then (16:00; 01:00 is past midnight), by"
            " default round the points' sunsets. `zone`: that clock, Europe/Madrid or hours ahead"
            " of UTC (0).",
        },
        width={"type": "number", "minimum": 0, "description": "The borders' width in px (1)."},
        around={
            **BOOL,
            "description": "What is round the `area` too (default true): the other"
            " countries, and the far lands of its own.",
        },
        edge={
            "enum": ["soft", "cut"],
            "description": "Land that goes on past the box fades out (default) or is cut there.",
        },
        text_size={**POS, "description": "The size of the points' texts in px (26)."},
        start=SECONDS,
        dur=SECONDS,
        ease=EASE,
    ),
    COMMON,
    SIZE,
    {
        "type": "map",
        "id": "trip",
        "area": "europe",
        "highlight": ["ES", "IT"],
        "points": [
            {"id": "madrid", "lat": 40.42, "lon": -3.7, "text": "Madrid"},
            {"id": "rome", "lat": 41.9, "lon": 12.5, "text": "Rome"},
        ],
        "routes": [{"from": "madrid", "to": "rome"}],
    },
)
MAP_ELEMENTS = [MAP]


@cache
def world() -> Json:
    """The countries by code: `name`, `short`, `a3`, `in` (a continent), `at` (where its name
    goes, [lon, lat]) and `polygons`, rings of the numbers of `arcs`, [(lon, lat), ...]."""
    data: Json = json.loads(WORLD.read_text(encoding="utf-8"))
    arcs = []
    for flat in data["arcs"]:
        x, y = flat[:2]
        line = [(x, y)]
        for k in range(2, len(flat), 2):
            x, y = x + flat[k], y + flat[k + 1]
            line.append((x, y))
        arcs.append([(a * data["step"], b * data["step"]) for a, b in line])
    return {"arcs": arcs, "countries": data["countries"]}


@cache
def _names() -> dict[str, str]:
    out: dict[str, str] = {}
    for code, c in world()["countries"].items():
        for name in (code, c["a3"], c["short"], c["name"]):
            if name:
                out.setdefault(name.casefold(), code)
    more = {"uk": "GB", "great britain": "GB", "england": "GB", "usa": "US", "holland": "NL"}
    more |= {"czech republic": "CZ", "south korea": "KR", "north korea": "KP", "burma": "MM"}
    more |= {"ivory coast": "CI", "turkey": "TR", "united states": "US", "russia": "RU"}
    return more | out


def country(name: object) -> str | None:
    """The code of a country by its code of two or three letters or its English name."""
    if not isinstance(name, str):  # a key that YAML read as something else: NO is false
        return None
    return _names().get(name.strip().casefold())


def _unknown(name: object) -> str:
    from difflib import get_close_matches

    if not isinstance(name, str):
        return f"YAML reads this key as {name}: put the code in quotes, as in 'NO'"
    near = get_close_matches(name.casefold(), list(_names()), 1, 0.7)
    hint = f"; did you mean {near[0]!r}?" if near else "; use its code (ES, JPN) or English name"
    return f"no country {name!r}{hint}"


def _ring(numbers: Iterable[int], arcs: list[list[XY]]) -> list[XY]:
    """The points of a ring, its longitudes going on past 180 where it crosses the date line."""
    out: list[XY] = []
    for n in numbers:
        line = arcs[n] if n >= 0 else arcs[~n][::-1]
        for lon, lat in line[1:] if out else line:
            turns = round((out[-1][0] - lon) / 360) if out else 0
            out.append((lon + 360 * turns, lat))
    return out


def _area(ring: list[XY]) -> float:
    pairs = zip(ring, ring[1:] + ring[:1], strict=True)
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs)) / 2


def _land(ring: list[XY]) -> float:
    """The area of a ring in degrees, as large as it is on the ground beside another."""
    return _area(ring) * math.cos(math.radians(sum(y for _, y in ring) / len(ring)))


def _box(points: Iterable[XY]) -> Bounds:
    xs, ys = zip(*points, strict=True)
    return min(xs), min(ys), max(xs), max(ys)


@cache
def _mainland(code: str) -> tuple[Bounds, frozenset[int]]:
    """The largest piece of a country, those near it and any nearly as large: their box, in
    degrees, and which of its polygons they are. A map of France, or a camera on it, leaves its
    far lands out."""
    data = world()
    pieces = [
        (_ring(p[0], data["arcs"]), k) for k, p in enumerate(data["countries"][code]["polygons"])
    ]
    pieces.sort(key=lambda p: -_land(p[0]))
    first, large = pieces[0][0], _land(pieces[0][0]) * 0.3
    main = w, s, e, n = _box(first)
    dx, dy = max(e - w, 6) / 6, max(n - s, 6) / 6
    kept = {pieces[0][1]}
    for ring, k in pieces[1:]:
        a, b, c, d = _box(ring)
        turn = 360 * round(((main[0] + main[2]) - (a + c)) / 720)
        a, c = a + turn, c + turn
        x, y = (a + c) / 2, (b + d) / 2
        near = main[0] - dx < x < main[2] + dx and main[1] - dy < y < main[3] + dy
        if near or _land(ring) > large:
            w, s, e, n = min(w, a), min(s, b), max(e, c), max(n, d)
            kept.add(k)
    return (w, s, e, n), frozenset(kept)


def _equal_earth(lon: float, lat: float) -> XY | None:
    a = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
    a2 = a * a
    a6 = a2**3
    down = 9 * 0.003796 * a6 * a2 + 7 * 0.000893 * a6 - 3 * 0.081106 * a2 + 1.340264
    x = 2 * math.sqrt(3) * math.radians(lon) * math.cos(a) / (3 * down)
    return x, -a * (1.340264 - 0.081106 * a2 + 0.000893 * a6 + 0.003796 * a6 * a2)


def _from_equal_earth(x: float, y: float) -> XY:
    a = max(-math.pi / 3, min(math.pi / 3, -y / 1.2))
    for _ in range(8):  # Newton's method
        a2 = a * a
        a6 = a2**3
        down = 9 * 0.003796 * a6 * a2 + 7 * 0.000893 * a6 - 3 * 0.081106 * a2 + 1.340264
        a -= (a * (1.340264 - 0.081106 * a2 + 0.000893 * a6 + 0.003796 * a6 * a2) + y) / down
        a = max(-math.pi / 3, min(math.pi / 3, a))  # the poles
    lon = x * 3 * down / (2 * math.sqrt(3) * math.cos(a))
    return math.degrees(lon), math.degrees(math.asin(2 / math.sqrt(3) * math.sin(a)))


def _from_about(lon0: float, lat0: float) -> Back:
    """The way back from `_about`."""
    p0 = math.radians(lat0)

    def at(x: float, y: float) -> XY:
        far = max(1e-12, math.hypot(x, y))
        c = 2 * math.asin(min(1.0, far / 2))
        up = -y / far * math.sin(c)
        lat = math.asin(max(-1.0, min(1.0, math.cos(c) * math.sin(p0) + up * math.cos(p0))))
        d = math.atan2(x / far * math.sin(c), math.cos(c) * math.cos(p0) - up * math.sin(p0))
        return lon0 + math.degrees(d), math.degrees(lat)

    return at


def _about(lon0: float, lat0: float) -> Projection:
    """Lambert's azimuthal equal-area projection about a point."""
    l0, p0 = math.radians(lon0), math.radians(lat0)

    def at(lon: float, lat: float) -> XY | None:
        d, p = math.radians(lon) - l0, math.radians(lat)
        c = math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(d)
        if c < math.cos(FAR):
            return None
        k = math.sqrt(2 / (1 + c))
        y = math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(d)
        return k * math.cos(p) * math.sin(d), -k * y

    return at


def _edge(w: float, s: float, e: float, n: float) -> list[XY]:
    parts = [k / 12.0 for k in range(13)]
    return [(w + (e - w) * k, y) for k in parts for y in (s, n)] + [
        (x, s + (n - s) * k) for k in parts for x in (w, e)
    ]


def _around(boxes: list[Bounds]) -> Bounds:
    west, south, east, north = zip(*boxes, strict=True)
    return min(west), min(south), max(east), max(north)


def _side_by_side(boxes: list[Bounds]) -> list[Bounds]:
    """The boxes with their longitudes going on from one to the next, past 180 if that is the
    shorter way round: Fiji and Samoa are neighbours across the date line."""
    ways = []
    for start in boxes:
        moved = []
        for w, s, e, n in boxes:
            turns = 360 * math.floor((w - start[0]) / 360)
            moved.append((w - turns, s, e - turns, n))
        ways.append((max(b[2] for b in moved) - min(b[0] for b in moved), moved))
    w, _, e, _ = _around(boxes)
    span, best = min(ways, key=lambda way: way[0])
    return best if span < e - w - 1e-6 else boxes


def _view(names: list[str], size: XY, sea: Iterable[XY] = ()) -> tuple[Projection, set[str], Back]:
    """lon, lat -> px in a box of `size`, for the area; the countries it names; and px -> lon, lat.
    Countries that no side of the globe shows together are on the world's projection. A map of
    the world has room for `sea`, points far from land."""
    names = ["antarctica" if country(n) == "AQ" else n for n in names]  # it is seen from the pole
    project: Projection
    back: Back = _from_equal_earth
    if names == ["world"]:
        codes = {k for k in world()["countries"] if k != "AQ"}
        edge = [(-160.0, 20.0), (180.0, -17.0), (0.0, -56.0), (0.0, 83.5)]  # its land, not its seas
        edge += sea
        project = _equal_earth
    else:
        boxes: list[Bounds] = []
        codes = set()
        for name in names:
            if name in CONTINENTS:
                key, box = CONTINENTS[name]
                codes |= {k for k, c in world()["countries"].items() if c["in"] == key}
                boxes.append((float(box[0]), float(box[1]), float(box[2]), float(box[3])))
            elif code := country(name):
                codes.add(code)
                w, s, e, n = _mainland(code)[0]
                more = max(0, 0.5 - max(e - w, n - s) / 2)  # a tiny one, with what is round it
                boxes.append((w - more, s - more, e + more, n + more))
        w, s, e, n = _around(near := _side_by_side(boxes))
        pole = names == ["antarctica"]
        middle = (w + e) / 2, -90.0 if pole else (s + n) / 2
        project, back = _about(*middle), _from_about(*middle)
        edge = [q for b in near for q in _edge(*b)]
        if len(names) > 1 and not all(project(*q) for q in edge):
            project, back = _equal_earth, _from_equal_earth
            edge = [(max(-180.0, min(180.0, x)), y) for b in boxes for x, y in _edge(*b)]
    x0, y0, x1, y1 = _box(q for q in (project(*p) for p in edge) if q)
    room = 1 - 2 * (PAD / 3 if project is _equal_earth else PAD)
    k = min(size[0] * room / max(x1 - x0, 1e-9), size[1] * room / max(y1 - y0, 1e-9))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def to_px(lon: float, lat: float) -> XY | None:
        q = project(lon, lat)
        return q and (size[0] / 2 + (q[0] - cx) * k, size[1] / 2 + (q[1] - cy) * k)

    def to_lonlat(x: float, y: float) -> XY:
        return back((x - size[0] / 2) / k + cx, (y - size[1] / 2) / k + cy)

    return to_px, codes, to_lonlat


def _thin(line: list[XY], off: float) -> list[int]:
    """The fewest points of a line that keep it within `off` px (Douglas-Peucker)."""
    keep, todo = {0, len(line) - 1}, [(0, len(line) - 1)]
    while todo:
        a, b = todo.pop()
        (ax, ay), (bx, by) = line[a], line[b]
        dx, dy = bx - ax, by - ay
        long = math.hypot(dx, dy)
        far, at = off, 0
        for i in range(a + 1, b):
            x, y = line[i][0] - ax, line[i][1] - ay
            d = abs(x * dy - y * dx) / long if long > 1e-9 else math.hypot(x, y)
            if d > far:
                far, at = d, i
        if at:
            keep.add(at)
            todo += [(a, at), (at, b)]
    return sorted(keep)


def _within(ring: list[XY], x0: float, y0: float, x1: float, y1: float) -> list[XY]:
    """The part of a ring inside a box (Sutherland-Hodgman)."""
    for axis, limit, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out: list[XY] = []
        for a, b in zip(ring[-1:] + ring[:-1], ring, strict=True):
            da, db = (a[axis] - limit) * sign, (b[axis] - limit) * sign
            if (da < 0) != (db < 0):
                k = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
            if db >= 0:
                out.append(b)
        ring = out
    return ring


def _path(points: list[XY]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"


def _opened(to_px: Projection) -> bool:
    """The projection opens the globe at the date line, as a map of the world does."""
    a, b = to_px(180, 0), to_px(-180, 0)
    return a is not None and b is not None and abs(a[0] - b[0]) > 1


def _unseen(name: object, code: str, codes: set[str], to_px: Projection) -> str:
    """Why a country has no outline on a map, and what to write instead."""
    ends = [to_px(*q) for q in _edge(*_mainland(code)[0])]
    seen = [q for q in ends if q]
    x0, y0, x1, y1 = _box(seen) if len(seen) == len(ends) else (0, 0, math.inf, 0)
    if code in codes or max(x1 - x0, y1 - y0) < 6:
        why = f"{name!r} is too small to see on this map: show it with a point instead,"
        return why + f" `points: [{{ country: {code} }}]`"
    if code == "AQ" and _opened(to_px):
        return "a map of the world leaves Antarctica out: it has a map of its own, `antarctica`"
    return f"{name!r} is not seen on this map: name it in `area` too"


def _outlines(
    to_px: Projection, size: XY, codes: Iterable[str], detail: float, far_too: bool
) -> dict[str, str]:
    """Country code -> what is seen of it in the box: the drawing of its mainland, and that of its
    far lands (marked, so that its middle and its size are the mainland's)."""
    data = world()
    lines: list[list[XY]] = []
    seen_whole = []
    for arc in data["arcs"]:
        px = [q for q in (to_px(*p) for p in arc) if q]
        seen_whole.append(len(px) == len(arc))
        lines.append([arc[i] for i in _thin(px, detail)] if seen_whole[-1] else arc)
    flat = _opened(to_px)  # the world, open at the date line
    box = (-EDGE, -EDGE, size[0] + EDGE, size[1] + EDGE)  # no country goes on far past the box
    out: dict[str, str] = {}
    for code in codes:
        shapes: list[tuple[bool, float, list[list[XY]]]] = []
        main = _mainland(code)[1]
        for k, polygon in enumerate(data["countries"][code]["polygons"]):
            if not far_too and k not in main:
                continue
            if not all(seen_whole[n if n >= 0 else ~n] for ring in polygon for n in ring):
                continue
            rings = [_ring(ring, lines) for ring in polygon]
            for turn in (0, 360, -360) if flat else (0,):
                drawn = [[(x + turn, y) for x, y in ring] for ring in rings]
                if flat:
                    drawn = [_within(ring, -180, -90, 180, 90) for ring in drawn]
                px_rings = [[q for q in (to_px(*p) for p in ring) if q] for ring in drawn]
                px_rings = [r for r in (_within(ring, *box) for ring in px_rings) if len(r) > 2]
                if px_rings:
                    shapes.append((k not in main, _area(px_rings[0]), px_rings))
        shapes.sort(key=lambda s: (s[0], -s[1]))
        kept = [s for k, s in enumerate(shapes) if k == 0 or s[1] >= SPECK]
        parts = ["".join(_path(r) for s in kept if s[0] == far for r in s[2]) for far in (0, 1)]
        marks = ("", ' data-far=""' if parts[0] else "")
        if kept:
            out[code] = "".join(
                f'<path d="{d}"{m}/>' for d, m in zip(parts, marks, strict=True) if d
            )
    return out


def _curve(a: XY, b: XY, bend: float) -> tuple[XY, XY, XY]:
    """From a to b, arching up (to the left of a line that goes straight up)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    up = bend if dx > 0 else -bend
    return a, ((a[0] + b[0]) / 2 + dy * up, (a[1] + b[1]) / 2 - dx * up), b


def _over(a: XY, b: XY, bend: float, to_px: Projection) -> list[tuple[XY, XY, XY]]:
    """The way from a to b over the date line, on a map open there: out at one side of the world
    and in at the other, at the same height."""
    east = [q for lat in range(-90, 91) if (q := to_px(180, lat))]  # from the bottom up
    middle = (to_px(0, 0) or (0, 0))[0]
    way = 1 if b[0] < a[0] else -1

    def half(y: float) -> float:  # of the world's width at that height
        k = next((k for k in range(1, len(east) - 1) if east[k][1] <= y), len(east) - 1)
        (x0, y0), (x1, y1) = east[k - 1], east[k]
        return x0 + (x1 - x0) * max(0, min(1, (y - y0) / (y1 - y0))) - middle

    a, m, far = _curve(a, (b[0] + 2 * way * half(b[1]), b[1]), bend)

    def cut(t: float) -> tuple[XY, XY, XY]:
        p, q = ((u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t) for u, v in ((a, m), (m, far)))
        return p, (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t), q

    low, high = 0.0, 1.0  # where it gets to that side
    for _ in range(30):
        t = (low + high) / 2
        x, y = cut(t)[1]
        low, high = (t, high) if (x - middle) * way < half(y) else (low, t)
    p, side, q = cut(low)
    back = 2 * way * half(side[1])
    return [(a, p, side), ((side[0] - back, side[1]), (q[0] - back, q[1]), b)]


def _place(name: str, points: list[Json]) -> XY | None:
    """The lon, lat a route's end stands for: a point's, or a country's."""
    for p in points:
        if name != (p.get("id") or p.get("text") or p.get("country")):
            continue
        if "lat" in p:
            return p["lon"], p["lat"]
        name = p["country"]
        break
    code = country(name)
    return world()["countries"][code]["at"] if code else None


def _round(route: Json, points: list[Json]) -> bool:
    """The way is shorter over the date line."""
    a, b = _place(route["from"], points), _place(route["to"], points)
    return bool(a and b and abs(a[0] - b[0]) > 180)


def draw(el: Json, size: XY, zoom: float = 1) -> tuple[Json, list[Wrong]]:
    """What the page needs of a map (`_svg`, `_parts`, `_steps`, `_size`, `_paint`), and what is
    wrong with it: (path in the element, why)."""
    wrong: list[Wrong] = []
    area = el.get("area", "world")
    names = [area] if isinstance(area, str) else area
    names = [n.casefold() if n.casefold() in (*CONTINENTS, "world") else n for n in names]
    for k, name in enumerate(names):
        if name not in (*CONTINENTS, "world") and not country(name):
            wrong.append((["area"] if isinstance(area, str) else ["area", k], _unknown(name)))
    chosen = el.get("highlight", {})
    picked: dict[str, str] = {}
    for k, name in enumerate(chosen):
        if code := country(name):
            picked[code] = chosen[name] if isinstance(chosen, dict) else "accent"
        else:
            wrong.append((["highlight", name if isinstance(chosen, dict) else k], _unknown(name)))
    if any(path[0] == "area" for path, _ in wrong):
        return {}, wrong
    if "world" in names:
        names = ["world"]
    points = el.get("points", [])
    if any("{sunset}" in p.get("text", "") for p in points) and "night" not in el:
        wrong.append((["points"], "`{sunset}` needs the map's `night: {date, zone}`"))
    sea = [(p["lon"], p["lat"]) for p in points if "lat" in p]
    if any(_round(r, points) for r in el.get("routes", [])):  # it leaves at the world's own sides
        sea += [(-180, 0), (180, 0)]
    to_px, codes, to_lonlat = _view(names, size, sea)
    around = el.get("around", True)
    shown = [c for c in world()["countries"] if c in codes or c in picked or around]
    if (
        _opened(to_px) and "AQ" not in codes
    ):  # the projection would smear Antarctica along the whole lower side
        shown = [c for c in shown if c != "AQ"]
    paths = _outlines(to_px, size, shown, DETAIL / max(1, zoom), around)
    for k, name in enumerate(chosen):
        if (code := country(name)) and code not in paths:
            why = _unseen(name, code, codes, to_px)
            wrong.append((["highlight", name if isinstance(chosen, dict) else k], why))
    picked = {code: color for code, color in picked.items() if code in paths}

    look = 'fill="land" stroke="border" fill-rule="evenodd" stroke-linejoin="round"'
    look += f' stroke-width="{el.get("width", 1)}"'
    # what is coloured is drawn over the rest, so that no border is half hidden, and has the
    # land under it, so that its colour comes in over that
    paths = {code: d.replace("<path ", f"<path {look} ") for code, d in paths.items()}
    body = [_piece(code, d) for code, d in paths.items() if code not in picked]
    body += [*(paths[code] for code in picked), *(_piece(code, paths[code]) for code in picked)]
    paint: dict[str, Json] = {code: {"fill": color} for code, color in picked.items()}
    night, whens = _night(el, to_lonlat, size, wrong)
    if whens:
        said = [p | whens[k][0] if k in whens else p for k, p in enumerate(points)]
        el = el | {"points": said}
    if night:
        body += [
            '<path data-night="" d="M0 0" fill="none" stroke="none" fill-rule="evenodd"/>'
            for _ in daylight.DUSK
        ]
    if "water" in el:
        body.insert(0, f'<rect data-water="" width="{size[0]:g}" height="{size[1]:g}"/>')
    spots, dots = _points(el, to_px, size, paths, paint, wrong)
    lines, trips = _routes(el, to_px, spots, paths, paint, wrong, names == ["world"])
    body += [*lines, *dots]

    # a point shows before the first line that leaves it, or as the first one gets to it
    steps = [[code] for code in picked]
    reached = {to: k for k, (_, _, to) in reversed([*enumerate(trips)])}
    left = {start: k for k, (_, start, _) in reversed([*enumerate(trips)])}
    late = {p for p, k in reached.items() if k < left.get(p, len(trips))}
    numbers = _numbers(el.get("points", []), spots)
    own = {name: whens[k][1] for name, k in numbers.items() if k in whens}
    steps += [[name] for name in spots if name not in late and name not in own]
    for k, (name, _, to) in enumerate(trips):
        steps += [[name], *([[to]] if to in spots and to in late and reached[to] == k else [])]
    w, h = size
    parts = [*[c for c in paths if c not in picked], *picked, *[t[0] for t in trips], *spots]
    out: Json = {"_size": [w, h], "_steps": steps, "_paint": paint, "_parts": parts}
    if any("weather" in p for p in el.get("points", [])):
        out["_sky"] = SKY
    if night:
        out |= {"_night": night, "_when": own}
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}">'
    return out | {"_svg": f"{svg}{''.join(body)}</svg>"}, wrong


def _numbers(points: list[Json], spots: dict[str, XY]) -> dict[str, int]:
    """Each spot's place in `points` (`spots` has them in that order, by the names they got)."""
    named = {p.get("id"): k for k, p in enumerate(points) if "id" in p}
    texts = {f"point:{k}": k for k in range(len(points))}
    for k, p in enumerate(points):
        texts.setdefault(p.get("text") or p.get("country") or "", k)
    return {name: named.get(name, texts.get(name, -1)) for name in spots}


def _night(
    el: Json, to_lonlat: Back, size: XY, wrong: list[Wrong]
) -> tuple[Json | None, dict[int, tuple[Json, float]]]:
    """What the page needs of the `night`, and for each point whose text says `{sunset}` its new
    text and the second at which the sun sets there."""
    said = el.get("night")
    if not said:
        return None, {}
    try:
        day = dt.date.fromisoformat(said["date"])
    except ValueError:
        wrong.append((["night", "date"], f"{said['date']!r} is no date such as 2026-12-03"))
        return None, {}
    zone = daylight.ahead(said.get("zone", 0), day)
    if zone is None:
        why = f"{said['zone']!r} is no time zone known here; give the hours ahead of UTC, as 1"
        wrong.append((["night", "zone"], why))
        return None, {}
    sets: dict[int, float] = {}
    for k, p in enumerate(el.get("points", [])):
        code = country(p.get("country", ""))
        if "lat" not in p and not code:
            continue  # told where the points are drawn
        lon, lat = (p["lon"], p["lat"]) if "lat" in p else world()["countries"][code]["at"]
        at = daylight.sunset(day, lon, lat, zone)
        if at is not None:
            sets[k] = at
        elif "{sunset}" in p.get("text", ""):
            wrong.append((["points", k, "text"], f"the sun does not set there on {day}"))
    middle = daylight.sunset(day, *to_lonlat(size[0] / 2, size[1] / 2), zone)
    told = [at for k, at in sets.items() if "{sunset}" in el["points"][k].get("text", "")]
    if told and max(told) - min(told) > 10 * 60 and not said.keys() & {"from", "to"}:
        why = "the sun sets there too many hours apart for one night: tell those of one side"
        wrong.append((["points"], f"{why} of the world, or give the night's `from` and `to`"))
        return None, {}
    near = told or [18 * 60.0 if middle is None else middle]
    ends = {"from": min(near) - 30, "to": max(near) + 60}
    for key in ends:
        if key in said:
            clock = daylight.minutes(said[key])
            if clock is None:
                wrong.append((["night", key], f"{said[key]!r} is no time such as 16:30"))
                return None, {}
            ends[key] = clock
    first, last = ends["from"], ends["to"]
    if last <= first or not said.keys() >= {"from", "to"}:
        last -= 24 * 60 * math.floor((last - first) / (24 * 60))  # past midnight
    if not 0 < last - first <= 12 * 60:
        why = "the night lasts up to 12 hours: `to` comes that long after `from`, at most"
        wrong.append((["night", "to" if "to" in said else "from"], why))
        return None, {}
    start, dur = said.get("at", 0), said.get("dur", 6)
    whens: dict[int, tuple[Json, float]] = {}
    for k, at in sets.items():
        text = el["points"][k].get("text", "")
        if "{sunset}" not in text:
            continue
        clock_ = daylight.clock(at)
        at += 24 * 60 * math.ceil((first - at) / (24 * 60))  # on whichever day it is
        if not first <= at <= last:
            why = f"the sun sets there at {clock_}, out of the night's `from` and `to`"
            wrong.append((["points", k, "text"], why))
        second = start + dur * (at - first) / (last - first)
        whens[k] = ({"text": text.replace("{sunset}", clock_)}, round(second, 3))
    suns = [daylight.sun(day, t - zone * 60) for t in (first, last)]
    grid = daylight.grid(size, to_lonlat)
    return {"at": start, "dur": dur, "suns": suns, "dusk": daylight.DUSK, **grid}, whens


def _piece(name: str, drawn: str) -> str:
    return f'<g data-id="{escape(name)}">{drawn}</g>'


def _points(
    el: Json,
    to_px: Projection,
    size: XY,
    paths: dict[str, str],
    paint: dict[str, Json],
    wrong: list[Wrong],
) -> tuple[dict[str, XY], list[str]]:
    """Where each point is, by name, and its drawing."""
    spots: dict[str, XY] = {}
    dots: list[str] = []
    text = float(el.get("text_size", 26))
    for k, p in enumerate(el.get("points", [])):
        name = p.get("id") or p.get("text") or p.get("country") or f"point:{k}"
        if name in paths and "id" not in p:  # its country has that name already
            name = f"point:{k}"
        if name in spots or name in paths:
            wrong.append((["points", k], f"{name!r} is there twice; give each point its own `id`"))
            continue
        if "lat" in p:
            lon, lat = p["lon"], p["lat"]
        elif code := country(p["country"]):
            lon, lat = world()["countries"][code]["at"]
        else:
            wrong.append((["points", k, "country"], _unknown(p["country"])))
            continue
        at = to_px(lon, lat)
        if not at or not (0 <= at[0] <= size[0] and 0 <= at[1] <= size[1]):
            wrong.append((["points", k], f"{name!r} is outside this map; widen `area`"))
            continue
        spots[name] = at
        sky = p.get("weather")
        r = p.get("size", 90 if sky else 14) / 2
        spot = 0 if sky else r  # a weather is drawn by the page, about a dot that is not seen
        dot = f'<circle cx="{at[0]:.1f}" cy="{at[1]:.1f}" r="{spot:g}"'
        dot += f' stroke-width="{spot * 0.4:g}"/>'
        if sky:
            where = f"translate({at[0]:.1f} {at[1]:.1f}) scale({r / 50:g})"
            dot += f'<g data-weather="{sky}" transform="{where}"/>'
            r *= 0.8  # its text stands closer: a cloud does not fill its square
        dots.append(_piece(name, (dot if r else "") + _label(p, at, r, text, size)))
        paint[name] = {"fill": p.get("color", "ink")}
    return spots, dots


def _routes(
    el: Json,
    to_px: Projection,
    spots: dict[str, XY],
    paths: dict[str, str],
    paint: dict[str, Json],
    wrong: list[Wrong],
    whole: bool,
) -> tuple[list[str], list[tuple[str, str, str]]]:
    """The drawing of each route, and its (name, from, to). On a map of the `whole` world, one that
    is shorter over the date line goes that way."""
    lines: list[str] = []
    trips: list[tuple[str, str, str]] = []
    for k, route in enumerate(el.get("routes", [])):
        ends: list[XY] = []
        for key in ("from", "to"):
            name = route[key]
            code = country(name)
            at = spots.get(name)
            if not at and code in paths:
                at = to_px(*world()["countries"][code]["at"])
            if at:
                ends.append(at)
                continue
            named = ", ".join(spots) or "none given"
            why = f"{name!r} is no point's `id` and no country on this map; points: {named}"
            wrong.append((["routes", k, key], why))
        name = f"{route['from']}->{route['to']}"
        if name in paint:
            wrong.append((["routes", k], f"{name} is there twice"))
        elif len(ends) == 2:
            paint[name] = {"stroke": route.get("color", "accent2")}
            dash = ' stroke-dasharray="10 8"' if route.get("dash") else ""
            bend = route.get("bend", 0.2)
            a, b = ends
            over = whole and _round(route, el.get("points", []))
            legs = _over(a, b, bend, to_px) if over else [_curve(a, b, bend)]
            look = f'fill="none" stroke="route" stroke-width="4" stroke-linecap="round"{dash}'
            drawn = [
                f'<path{on} d="M{a[0]:.1f} {a[1]:.1f}Q{m[0]:.1f} {m[1]:.1f}'
                f' {b[0]:.1f} {b[1]:.1f}" {look}/>'
                for on, (a, m, b) in zip(("", ' data-on=""'), legs, strict=False)
            ]
            lines.append(_piece(name, "".join(drawn)))
            trips.append((name, route["from"], route["to"]))
    return lines, trips


def _label(p: Json, at: XY, r: float, text: float, size: XY) -> str:
    said = p.get("text")
    if not said:
        return ""
    wide = len(said) * text * 0.6
    side = p.get("side") or ("left" if at[0] + r + wide > size[0] else "right")
    gap = r + text * 0.3 if r else 0
    x, y, anchor = at[0], at[1] + text * 0.35, "middle"
    if not r and "side" not in p:
        pass
    elif side in ("left", "right"):
        x, anchor = (x + gap, "start") if side == "right" else (x - gap, "end")
    else:
        y = at[1] - gap - text * 0.1 if side == "top" else at[1] + gap + text * 0.8
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{text:g}" font-weight="700"'
        f' font-family="sans-serif" text-anchor="{anchor}">{escape(said)}</text>'
    )


def resolve_maps(board: Json) -> list[Any]:
    """Draw each `map` of the board, in place, and cut out the pieces its timelines move."""
    from reelspec.elements_diagram import _cut
    from reelspec.model import Finding, _pointer

    out: list[Any] = []
    for i, scene in enumerate(board["scenes"]):
        maps = [(parts, el) for parts, el in elements_of(scene) if el.get("type") == "map"]
        for parts, el in maps:
            at = el.get("at", [])
            sized = len(at) == 4 and all(isinstance(v, (int, float)) for v in at[2:])
            size = (float(at[2]), float(at[3])) if sized else SIZE
            drawn, wrong = draw(el, size, _zoom(scene))
            for path, why in wrong:
                pointer = _pointer(["scenes", i, *parts, *path])
                out.append(Finding(pointer, "E-ELEMENT", "error", why, scene=i))
            if drawn:
                el |= drawn
                el.setdefault("start", 0)
                el.setdefault(
                    "dur",
                    round(
                        STEP * sum(1 + ("stroke" in el["_paint"][s[0]]) for s in el["_steps"]), 3
                    ),
                )
        if maps:
            _cut(scene)
    return out


def _zoom(scene: Json) -> float:
    """The closest the scene's camera comes."""
    said = [
        e.get("scale")
        for _, tl in timelines_of(scene)
        for e in tl
        if isinstance(e, dict) and e.get("target") == "camera"
    ]
    return max([1.0, *(float(v) for v in said if isinstance(v, (int, float)))])

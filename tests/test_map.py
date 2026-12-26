"""`map` (`elements_map.py`, `runtime/elements/map.js`): countries, places and routes.

Gate: `package_growth_total_mb <= 1`: what the map adds to the package, unpacked.
"""

import math
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.elements_map import CONTINENTS, WORLD, country, draw, world
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
FULL = [0, 0, 640, 360]
CITIES = {
    "ES": (40.42, -3.70),
    "US": (39.74, -104.99),
    "BR": (-15.79, -47.88),
    "ZA": (-26.20, 28.05),
    "RU": (55.75, 37.62),
    "JP": (36.65, 138.18),
    "AU": (-25.27, 133.77),
    "NZ": (-43.99, 170.46),
    "IN": (28.61, 77.21),
    "LS": (-29.6, 28.2),
}
IN_COUNTRY = """([code, id]) => {
  const dot = document.querySelector(`[data-id="${id}"] circle`);
  const at = new DOMPoint(+dot.getAttribute('cx'), +dot.getAttribute('cy'));
  return [...document.querySelectorAll('[data-id]')]
    .filter((g) => [...g.querySelectorAll('path')].some((p) => p.isPointInFill(at)))
    .map((g) => g.dataset.id);
}"""


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as session:
        yield session


def _resolved(fields: dict[str, Any], tl: Any = (), more: Any = ()) -> Any:
    el = {"type": "map", "id": "m", "at": FULL, **fields}
    canvas = {"size": list(SIZE), "bg": "#20243a", "elements": [el, *more], "timeline": list(tl)}
    return resolve(
        {"version": 1, "title": "M", "scenes": [{"canvas": canvas, "dur": 6}]}, Path.cwd()
    )


def _load(page: Session, fields: dict[str, Any], tl: Any = (), more: Any = ()) -> Any:
    out = _resolved(fields, tl, more)
    assert out.ok, out.findings
    timeline.load(page, out.board)
    return out.board["scenes"][0]["canvas"]["elements"][0]


def _errors(fields: dict[str, Any], tl: Any = (), more: Any = ()) -> list[tuple[str, str]]:
    out = _resolved(fields, tl, more)
    found = [*out.findings, *(canvas_checks(out.board) if out.ok else [])]
    return [
        (f.pointer.partition("elements/0/")[2], f.message) for f in found if f.severity != "warning"
    ]


def _opacity(page: Session, name: str, t: float) -> float:
    page.seek(t)
    said = page.page.evaluate(
        "(n) => document.querySelector(`[data-id='${n}']`).style.opacity", name
    )
    return float(said or 1)


def test_the_map_adds_less_than_a_megabyte() -> None:
    assert WORLD.stat().st_size <= 1_000_000


@pytest.mark.parametrize("code", CITIES)
@pytest.mark.parametrize("wide", [True, False])
def test_map_point_lands_in_its_country(code: str, wide: bool, page: Session) -> None:
    lat, lon = CITIES[code]
    _load(
        page, {"area": "world" if wide else code, "points": [{"id": "p", "lat": lat, "lon": lon}]}
    )
    page.seek(3)
    assert page.page.evaluate(IN_COUNTRY, [code, "p"]) == [code]


@pytest.mark.parametrize("area", ["world", *CONTINENTS, "FJ", "RU", "US", "FR", "AQ", ["ES", "PT"]])
def test_every_area_fits_its_box_and_shows_its_countries(area: Any, page: Session) -> None:
    el = _load(page, {"area": area, "at": [100, 50, 400, 250]})
    assert el["_size"] == [400, 250] and len(el["_parts"]) >= 1
    for wanted in area if isinstance(area, list) else [area]:
        if code := country(wanted):
            assert code in el["_parts"]
    assert _errors({"area": area, "at": [100, 50, 400, 250]}) == []


def test_the_world_is_not_torn_at_the_date_line(page: Session) -> None:
    """Russia, Fiji and New Zealand go on past 180: no piece of them spans the map."""
    el = _load(page, {})
    assert "AQ" not in el["_parts"]
    wide = page.page.evaluate(
        "() => [...document.querySelectorAll('[data-id] path')]"
        ".flatMap((p) => p.getAttribute('d').split('M').filter(Boolean).map((d) => {"
        " const xs = d.replace('Z', '').split('L').map((q) => +q.split(' ')[0]);"
        " return Math.max(...xs) - Math.min(...xs); }))"
    )
    assert max(wide) < 260  # Russia, 27 to 190 degrees east


def test_neighbours_share_their_border(page: Session) -> None:
    """Thinned out once for both, so that no gap opens between Spain and Portugal."""
    el = _load(page, {"area": ["ES", "PT"], "around": False, "width": 0})
    points = {}
    for code in ("ES", "PT"):
        d = el["_svg"].partition(f'data-id="{code}"')[2].partition(' d="')[2].partition('"')[0]
        points[code] = {q for ring in d.replace("Z", "").split("M") for q in ring.split("L") if q}
    assert len(points["ES"] & points["PT"]) > 20


def test_countries_go_by_code_or_name() -> None:
    names = ("es", "ESP", "Spain", "SPAIN", "uk", "GB", "United Kingdom", "USA", "Czech Republic")
    assert [country(n) for n in names] == ["ES", "ES", "ES", "ES", "GB", "GB", "GB", "US", "CZ"]
    assert country("Atlantis") is None
    assert all(c["in"] for c in world()["countries"].values())


def test_highlights_points_and_routes_show_in_turn(page: Session) -> None:
    fields = {
        "area": "europe",
        "highlight": ["ES", "IT"],
        "points": [{"id": "a", "country": "ES"}, {"id": "b", "country": "IT", "text": "Rome"}],
        "routes": [{"from": "a", "to": "b"}],
        "start": 1,
        "dur": 3,
    }
    el = _load(page, fields)
    assert el["_steps"] == [["ES"], ["IT"], ["a"], ["a->b"], ["b"]]  # b as the route gets there
    assert [_opacity(page, "ES", t) for t in (0.9, 1.6)] == [0, 1]
    assert [_opacity(page, "IT", t) for t in (1.4, 2.1)] == [0, 1]
    drawn = "() => document.querySelector(\"[data-id='a->b'] path\").style.strokeDasharray"
    page.seek(3)  # half way: 2.5 to 3.5
    on, rest = page.page.evaluate(drawn).split(", ")
    assert float(on.removesuffix("px")) == pytest.approx(
        float(rest.removesuffix("px")) / 2, rel=0.03
    )
    page.seek(4)
    assert page.page.evaluate(drawn) == ""


def test_a_loop_and_two_trips_show_each_place_before_it_is_left() -> None:
    points = [
        {"id": c, "country": code} for c, code in zip("abcd", ("ES", "FR", "IT", "DE"), strict=True)
    ]
    for trips, want in (
        (["ab", "ba"], ["a", "c", "d", "a->b", "b", "b->a"]),
        (["ab", "cd"], ["a", "c", "a->b", "b", "c->d", "d"]),
        (["ab", "bc", "bd"], ["a", "a->b", "b", "b->c", "c", "b->d", "d"]),
    ):
        fields = {
            "area": "europe",
            "points": points,
            "routes": [{"from": a, "to": b} for a, b in map(tuple, trips)],
        }
        el = _resolved(fields).board["scenes"][0]["canvas"]["elements"][0]
        assert [s[0] for s in el["_steps"]] == want


def test_the_camera_goes_to_the_mainland(page: Session) -> None:
    """The Canary Islands do not pull Spain's middle out to sea."""
    zoom = {"at": 0, "target": "camera", "action": "zoom-to", "to": "m#ES", "scale": 3, "dur": 1}
    for tl in ([zoom], [zoom, {"at": 3, "target": "m#ES", "action": "pulse"}]):
        _load(page, {"area": "europe", "points": [{"id": "madrid", "lat": 40.4, "lon": -3.7}]}, tl)
        page.seek(2)
        x, y = page.page.evaluate(
            "() => { const g = document.querySelector(\"[data-id='madrid']\");"
            " const r = g.getBoundingClientRect();"
            " return [r.x + r.width / 2, r.y + r.height / 2]; }"
        )
        assert math.dist((x, y), (320, 180)) < 30


def test_pieces_are_targets(page: Session) -> None:
    fields = {
        "area": "world",
        "highlight": {"ES": "#ff0000"},
        "points": [{"id": "a", "country": "ES"}, {"id": "b", "country": "JP"}],
        "routes": [{"from": "a", "to": "b", "dash": True}],
    }
    dot = {"id": "p", "type": "shape", "kind": "ellipse", "at": [0, 0, 10, 10]}
    tl = [
        {"at": 0.5, "target": "p", "action": "along", "path": "m#a->b", "dur": 1},
        {"at": 1, "target": "m#ES", "action": "pop-in"},
        {"at": 2, "target": ["m#a", "m#b"], "action": "pulse", "stagger": 0.1},
        {"at": 2, "target": "m#a->b", "action": "animate", "to": {"width": 8}},
    ]
    assert _errors(fields, tl, [dot]) == []
    el = _load(page, fields, tl, [dot])
    assert ["ES"] not in el["_steps"]  # its `pop-in` brings it
    page.seek(5)
    at = page.page.evaluate(
        "() => ['[data-el=p]', \"[data-id='b'] circle\"].map((s) => { const r ="
        " document.querySelector(s).getBoundingClientRect();"
        " return [r.x + r.width / 2, r.y + r.height / 2]; })"
    )
    assert math.dist(*at) < 1.5
    wrong = [{"at": 0, "target": "m#nowhere", "action": "pulse"}]
    assert _errors(fields, wrong, [dot])


def test_a_diagram_beside_a_map_keeps_one_set_of_pieces() -> None:
    spec = {"kind": "flow", "nodes": [{"id": "x", "text": "X"}, {"id": "y", "text": "Y"}]}
    spec["edges"] = [{"from": "x", "to": "y"}]
    diagram = {"id": "d", "type": "diagram", "at": [0, 0, 200, 100], "spec": spec}
    tl = [{"at": 1, "target": ["d#x", "m#ES"], "action": "pulse"}]
    out = _resolved({"area": "ES"}, tl, [diagram])
    assert out.ok, out.findings
    ids = [e["id"] for e in out.board["scenes"][0]["canvas"]["elements"]]
    assert sorted(ids) == ["d", "d#x", "m", "m#ES"]


@pytest.mark.parametrize(
    ("fields", "pointer", "said"),
    [
        ({"area": "Spian"}, "area", "did you mean 'spain'"),
        ({"area": ["ES", "Nowhere"]}, "area/1", "no country"),
        ({"highlight": ["ES", "Narnia"]}, "highlight/1", "no country"),
        ({"highlight": {"Narnia": "accent"}}, "highlight/Narnia", "no country"),
        ({"area": "JP", "highlight": ["ES"]}, "highlight/0", "not seen on this map"),
        ({"area": "JP", "points": [{"lat": 40, "lon": -3}]}, "points/0", "outside this map"),
        ({"points": [{"country": "Narnia"}]}, "points/0/country", "no country"),
        ({"points": [{"id": "a", "country": "ES"}] * 2}, "points/1", "there twice"),
        ({"points": [{"id": "ES", "country": "ES"}]}, "points/0", "there twice"),
        ({"routes": [{"from": "ES", "to": "home"}]}, "routes/0/to", "'home' is no point"),
        ({"routes": [{"from": "ES", "to": "FR"}] * 2}, "routes/1", "there twice"),
    ],
)
def test_what_is_not_on_the_map_is_said(fields: Any, pointer: str, said: str) -> None:
    ((at, why),) = _errors(fields)
    assert at == pointer and said in why


@pytest.mark.parametrize(
    "points", [[{"lat": 40}], [{"text": "?"}], [{"lat": 95, "lon": 0}], [{"lat": 0, "lon": 181}]]
)
def test_a_point_needs_a_place(points: Any) -> None:
    assert not _resolved({"points": points}).ok


def test_the_land_ends_with_the_box(page: Session) -> None:
    """Russia on a map of Europe is no larger than what is seen of it."""
    el = _load(page, {"area": "europe", "at": [100, 50, 400, 250]})
    d = el["_svg"].partition('data-id="RU"')[2].partition(' d="')[2].partition('"')[0]
    xy = [
        tuple(map(float, q.split()))
        for ring in d.replace("Z", "").split("M")
        if ring
        for q in ring.split("L")
    ]
    assert all(-4 <= x <= 404 and -4 <= y <= 254 for x, y in xy)
    page.seek(1)
    masks = "() => [...document.querySelectorAll('[data-el=m] svg')].map((s) => s.style.maskImage)"
    assert all(page.page.evaluate(masks))
    _load(page, {"area": "europe", "edge": "cut"})
    page.seek(1)
    assert not any(page.page.evaluate(masks))
    # nothing to fade where all of it ends before the edge
    _load(page, {"area": ["ES"], "around": False, "at": [40, 20, 1380, 870]})
    page.seek(1)
    assert not any(page.page.evaluate(masks))


def test_a_scene_lasts_as_long_as_its_map() -> None:
    from reelspec.elements_run import self_span

    el = _resolved({"highlight": ["ES", "FR"], "start": 2}).board["scenes"][0]["canvas"][
        "elements"
    ][0]
    assert self_span(el) == pytest.approx(2.8)


@pytest.mark.parametrize(
    "area",
    [["FJ", "WS"], ["WS", "FJ"], ["NZ", "WS"], ["AU", "US"], ["CA", "AU"], ["RU", "US"],
     ["BR", "JP"], ["europe", "NZ"], ["ES", "FR"]],
)  # fmt: skip
def test_every_country_of_the_area_is_on_the_map(area: list[str]) -> None:
    """Neighbours across the date line are side by side; far ones are on the world's projection."""
    codes = [c for c in area if len(c) == 2]
    el = {"area": area, "around": False, "highlight": codes}
    drawn, wrong = draw(el, (960, 540))
    assert wrong == [] and set(codes) <= set(drawn["_parts"])
    if area[0] in ("FJ", "WS"):  # not the whole world for two islands
        far = draw({"area": area, "points": [{"lat": 0, "lon": 0}]}, (960, 540))[1]
        assert far


def test_a_key_that_yaml_reads_as_false_is_said() -> None:
    ((path, why),) = draw({"area": "europe", "highlight": {False: "#f00"}}, (960, 540))[1]
    assert path[0] == "highlight" and "quotes" in why


@pytest.mark.parametrize("area", ["world", "europe", ["europe", "VA"], "VA"])
def test_a_country_too_small_to_see_asks_for_a_point(area: Any) -> None:
    ((_, why),) = draw({"area": area, "highlight": ["VA"]}, (960, 540))[1]
    assert "country: VA" in why
    assert not draw({"area": area, "points": [{"country": "VA"}]}, (960, 540))[1]


def test_the_world_by_any_spelling() -> None:
    size = (960, 540)
    same = [draw({"area": a}, size)[0]["_svg"] for a in ("world", "World", ["world"])]
    assert len(set(same)) == 1


@pytest.mark.parametrize(
    ("area", "code", "said"),
    [("africa", "CN", "name it in `area`"), ("asia", "EH", "name it in `area`"),
     ("world", "AQ", "`antarctica`")],
)  # fmt: skip
def test_a_large_country_off_the_map_is_not_called_small(area: str, code: str, said: str) -> None:
    ((_, why),) = draw({"area": area, "highlight": [code]}, (960, 540))[1]
    assert said in why


def test_an_unknown_name_beside_the_world_is_said() -> None:
    assert draw({"area": ["world", "Narnia"]}, (960, 540))[1]


def test_only_the_world_is_open_at_the_date_line() -> None:
    from reelspec.elements_map import _opened, _view

    areas = (["world"], ["FJ"], ["NZ"], ["asia"], ["oceania"])
    assert [_opened(_view(a, (960, 540))[0]) for a in areas] == [True] + [False] * 4


FAR = [
    {"id": "lima", "lat": -12, "lon": -77},
    {"id": "guam", "lat": 13.4, "lon": 144.8},
    {"id": "apia", "lat": -13.8, "lon": -171.8},
    {"id": "nome", "lat": 64.5, "lon": -165.4},
    {"id": "anadyr", "lat": 64.7, "lon": 177.5},
    {"id": "madrid", "lat": 40, "lon": -4},
]


def _legs(el: Any, name: str) -> list[list[tuple[float, float]]]:
    drawn, wrong = draw(el, (960, 540))
    assert wrong == []
    group = (
        drawn["_svg"].partition(f'data-id="{name.replace(">", "&gt;")}"')[2].partition("</g>")[0]
    )
    return [
        [(float(x), float(y)) for x, y in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)]
        for d in re.findall(r' d="([^"]+)"', group)
    ]


@pytest.mark.parametrize(
    ("route", "way"),
    [("lima->guam", -1), ("guam->lima", 1), ("nome->anadyr", -1), ("madrid->lima", 0)],
)
def test_a_route_over_the_pacific_goes_round_the_edges(route: str, way: int) -> None:
    a, b = route.split("->")
    legs = _legs({"points": FAR, "routes": [{"from": a, "to": b}]}, route)
    assert len(legs) == (2 if way else 1)
    assert all(0 <= x <= 960 and 0 <= y <= 540 for leg in legs for x, y in leg)
    if way:
        out, back = legs
        assert (out[-1][0] - out[0][0]) * way > 0 and (back[-1][0] - back[0][0]) * way > 0
        assert out[-1][1] == back[0][1]
    if a == "nome":  # neighbours: it leaves at the world's side there, not at the equator's
        assert abs(out[-1][0] - out[0][0]) + abs(back[-1][0] - back[0][0]) < 40


def test_lands_far_apart_keep_their_route_on_the_map() -> None:
    el = {"area": ["asia", "south-america"], "routes": [{"from": "JP", "to": "CL"}]}
    assert len(_legs(el, "JP->CL")) == 1


def test_a_route_in_two_is_drawn_as_one_line(page: Session) -> None:
    fields = {"points": FAR[:2], "routes": [{"from": "lima", "to": "guam"}], "start": 0, "dur": 4}
    dot = {"id": "p", "type": "shape", "kind": "ellipse", "at": [0, 0, 10, 10]}
    draws = [
        {"at": 1, "target": "m#lima->guam", "action": "draw", "dur": 2, "ease": "linear"},
        {"at": 1, "target": "p", "action": "along", "path": "m#lima->guam", "dur": 2},
    ]
    shares = """() => [...document.querySelectorAll('[data-id="lima->guam"] path')].map((n) =>
      n.style.visibility === 'hidden' ? 0 : n.style.strokeDasharray === '' ? 1
      : parseFloat(n.style.strokeDasharray) / n.getTotalLength())"""
    for tl in ([], draws, [{**draws[0], "reverse": True}]):
        _load(page, fields, tl, [dot])
        seen = []
        for k in range(40):
            page.seek(k / 10)
            first, last = page.page.evaluate(shares)
            seen.append((first, last))
            if "reverse" in (tl or [{}])[0]:  # it goes from its end
                first, last = last, first
            assert first > 0.99 or last == 0, (k, first, last)
        assert any(0 < a < 1 for a, _ in seen) and any(0 < b < 1 for _, b in seen)
        if len(tl) == 2:  # the dot goes along both, to the end
            page.seek(3.5)
            at = page.page.evaluate(
                "() => ['[data-el=p]', \"[data-id='guam'] circle\"].map((s) => { const r ="
                " document.querySelector(s).getBoundingClientRect();"
                " return [r.x + r.width / 2, r.y + r.height / 2]; })"
            )
            assert math.dist(*at) < 1.5

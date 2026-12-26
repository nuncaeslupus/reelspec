"""The `night` of a `map` (daylight.py): sunset times, and the edge of the night over the map."""

import datetime as dt
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import daylight, timeline
from reelspec.canvas import anim
from reelspec.elements_map import _view
from reelspec.model import parse_text
from reelspec.resolve import resolve
from reelspec.runtime import Session

# lat, lon, and the sunset on 3 December 2026 by the clock of Madrid (published times)
CITIES = {
    "Barcelona": (41.39, 2.17, "17:23"),
    "Palma": (39.57, 2.65, "17:26"),
    "Valencia": (39.47, -0.38, "17:39"),
    "Madrid": (40.42, -3.70, "17:49"),
    "A Coruña": (43.37, -8.40, "17:59"),
    "Sevilla": (37.39, -5.98, "18:07"),
}
POINTS = [
    {"id": n[:2], "lat": a, "lon": b, "text": n + " {sunset}"} for n, (a, b, _) in CITIES.items()
]
NIGHT = {"date": "2026-12-03", "zone": 1, "at": 1, "dur": 6}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _board(**fields: Any) -> dict[str, Any]:
    el = {"id": "m", "type": "map", "at": [100, 50, 1000, 620], "area": "ES", **fields}
    canvas = {"size": [1280, 720], "elements": [el]}
    return {"version": 1, "title": "t", "scenes": [{"canvas": canvas}]}


def test_the_sun_sets_when_it_does() -> None:
    day = dt.date(2026, 12, 3)
    for lat, lon, clock in CITIES.values():
        at = daylight.sunset(day, lon, lat, 1)
        assert at is not None and daylight.clock(at) == clock
    assert daylight.sunset(dt.date(2026, 6, 21), 20, 78, 0) is None  # Svalbard in June
    june = daylight.ahead("Europe/Madrid", dt.date(2026, 6, 21))
    assert (june, daylight.ahead("Europe/Madrid", day), daylight.ahead("Mars/Base", day)) == (
        2,
        1,
        None,
    )


def test_the_night_reaches_each_place_as_the_sun_sets_there(session: Session) -> None:
    out = resolve(_board(points=POINTS, night=NIGHT), Path("."))
    assert out.findings == []
    timeline.load(session, out.board)
    el = out.board["scenes"][0]["canvas"]["elements"][0]
    assert [p["text"].split()[-1] for p in el["points"]] != []
    inside = """(id) => {
      const g = document.querySelector('[data-id="' + id + '"]'), c = g.querySelector('circle');
      const p = c.ownerSVGElement.createSVGPoint();
      p.x = +c.getAttribute('cx'); p.y = +c.getAttribute('cy');
      return [document.querySelector('[data-night]').isPointInFill(p), +(g.style.opacity || 1),
        g.textContent];
    }"""
    for name, (_, _, clock) in CITIES.items():
        when = el["_when"][name[:2]]
        session.seek(when - 0.1)
        assert session.page.evaluate(inside, name[:2])[:2] == [False, 0], name
        session.seek(when + 0.5)
        dark, shown, text = session.page.evaluate(inside, name[:2])
        assert (dark, shown, text) == (True, 1, f"{name} {clock}")


def test_the_scene_lasts_as_long_as_the_night(session: Session) -> None:
    board = resolve(_board(night=NIGHT), Path(".")).board
    assert session.anims(board) == [pytest.approx(anim(board["scenes"][0]))] == [7]


@pytest.mark.parametrize(
    "area", ["world", "europe", "US", "CA", "AU", "antarctica", ["FJ", "NZ"], ["US", "JP"]]
)
def test_the_night_is_where_the_sun_is_down(session: Session, area: Any) -> None:
    night = NIGHT | {"zone": 0, "from": "17:00", "to": "20:00", "dur": 3, "at": 0}
    if area in ("AU", "antarctica", ["FJ", "NZ"]):
        night |= {"from": "7:00", "to": "10:00"}
    out = resolve(_board(area=area, water="#bcd", night=night), Path("."))
    assert out.findings == []
    timeline.load(session, out.board)
    session.seek(1)
    to_px = _view(area if isinstance(area, list) else [area], (1000, 620))[0]
    lon0, tilt = daylight.sun(dt.date(2026, 12, 3), (18 if night["from"] == "17:00" else 8) * 60)
    spots, down = [], []
    for lat in range(-87, 88, 3):
        for lon in range(-180, 180, 3):
            at = to_px(lon, lat)
            off = abs(abs((lon - lon0 + 180) % 360 - 180) - daylight.half_day(lat, tilt))
            if at and 0 < at[0] < 1000 and 0 < at[1] < 620 and off > 2:
                spots.append(at)
                down.append(abs((lon - lon0 + 180) % 360 - 180) > daylight.half_day(lat, tilt))
    inside = """(spots) => {
      const n = document.querySelector('[data-night]'), p = n.ownerSVGElement.createSVGPoint();
      return spots.map(([x, y]) => { p.x = x; p.y = y; return n.isPointInFill(p); });
    }"""
    drawn = session.page.evaluate(inside, spots)
    assert len(spots) > 40
    wrong = [p for p, a, b in zip(spots, drawn, down, strict=True) if a != b]
    assert len(wrong) <= len(spots) / 200, wrong[:5]


def test_a_night_goes_past_midnight_and_takes_bare_times() -> None:
    board = parse_text(
        "version: 1\ntitle: t\nscenes:\n- canvas:\n    size: [1280, 720]\n    elements:\n"
        "    - {id: m, type: map, at: [0, 0, 1000, 620], area: IS,"
        " points: [{lat: 64.1, lon: -21.9, text: 'R {sunset}'}],"
        " night: {date: 2026-06-21, from: 22:00, to: 02:00}}",
        "b.yaml",
    )
    out = resolve(board, Path("."))
    assert out.findings == []
    assert "R 0:03" in out.board["scenes"][0]["canvas"]["elements"][0]["_svg"]


@pytest.mark.parametrize(
    ("fields", "where", "said"),
    [
        ({"night": {"date": "3 December"}}, "/night/date", "no date"),
        ({"night": {"date": "2026-12-03", "zone": "Mars/Base"}}, "/night/zone", "hours ahead"),
        ({"night": NIGHT | {"from": "9"}}, "/night/from", "no time"),
        ({"night": NIGHT | {"from": "19:00", "to": "18:00"}}, "/night/to", "12 hours"),
        ({"night": NIGHT | {"from": "9" * 5000 + ":00"}}, "/night/from", "no time"),
        (
            {
                "area": "world",
                "night": {"date": "2026-12-03"},
                "points": [
                    {"lat": 35, "lon": 139, "text": "{sunset}"},
                    {"lat": 34, "lon": -118, "text": "LA {sunset}"},
                ],
            },
            "/points",
            "one side",
        ),
        ({"night": NIGHT | {"from": "1²:00"}}, "/night/from", "no time"),
        ({"night": NIGHT | {"zone": float("nan")}}, "/night/zone", "hours ahead"),
        ({"points": POINTS}, "/points", "night"),
        ({"points": POINTS[:1], "night": NIGHT | {"from": "18:00"}}, "/points/0/text", "17:23"),
    ],
)
def test_what_cannot_be_is_told(fields: dict[str, Any], where: str, said: str) -> None:
    found = resolve(_board(**fields), Path(".")).findings
    assert any(f.pointer.endswith(where) and said in f.message for f in found), found


def test_a_sunset_after_midnight_by_a_far_clock_is_in_its_night() -> None:
    point = {"lat": 34.05, "lon": -118.24, "text": "LA {sunset}"}
    for more in ({"from": "1:00", "to": "3:00"}, {"from": "1:00"}, {"to": "3:00"}):
        night = {"date": "2026-12-03", "zone": 1, **more}
        out = resolve(_board(area="US", points=[point], night=night), Path("."))
        assert out.findings == [], more
    assert "LA 1:44" in out.board["scenes"][0]["canvas"]["elements"][0]["_svg"]

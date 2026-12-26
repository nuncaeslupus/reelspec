"""The `night` of a `map` (daylight.py): sunset times, and the edge of the night over the map."""

import datetime as dt
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import daylight, timeline
from reelspec.canvas import anim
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


@pytest.mark.parametrize("area", ["world", "europe", "AU", "antarctica", ["US", "JP"]])
def test_any_area_has_a_night(session: Session, area: Any) -> None:
    out = resolve(_board(area=area, water="#bcd", night=NIGHT | {"zone": 0}), Path("."))
    assert out.findings == []
    timeline.load(session, out.board)
    session.seek(3)
    drawn = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-night]')].map((n) => n.getAttribute('points'))"
    )
    assert len(drawn) == 3 and "NaN" not in "".join(drawn)


@pytest.mark.parametrize(
    ("fields", "where", "said"),
    [
        ({"night": {"date": "3 December"}}, "/night/date", "no date"),
        ({"night": {"date": "2026-12-03", "zone": "Mars/Base"}}, "/night/zone", "hours ahead"),
        ({"night": NIGHT | {"from": "9"}}, "/night/from", "no time"),
        ({"night": NIGHT | {"from": "19:00", "to": "18:00"}}, "/night/to", "after"),
        ({"points": POINTS}, "/points", "night"),
        ({"points": POINTS[:1], "night": NIGHT | {"from": "18:00"}}, "/points/0/text", "17:23"),
    ],
)
def test_what_cannot_be_is_told(fields: dict[str, Any], where: str, said: str) -> None:
    found = resolve(_board(**fields), Path(".")).findings
    assert any(f.pointer.endswith(where) and said in f.message for f in found), found

"""`size: real`, the proportions of what stands side by side, and the pace of a walk (real.py)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.elements_animals import KINDS as ANIMALS
from reelspec.elements_vehicles import KINDS as VEHICLES
from reelspec.real import REAL, metres, pace
from reelspec.resolve import resolve
from reelspec.runtime import Session

ROAD = {"id": "road", "type": "shape", "at": [0, 800, 1920, 280]}


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session((1920, 1080)) as session:
        yield session


def _board(*els: Any, line: Any = (), **canvas: Any) -> dict[str, Any]:
    canvas = {"size": [1920, 1080], "elements": list(els), "timeline": list(line), **canvas}
    return {"version": 1, "title": "t", "scenes": [{"dur": 20, "canvas": canvas}]}


def _ready(*els: Any, line: Any = (), **canvas: Any) -> dict[str, Any]:
    out = resolve(_board(*els, line=line, **canvas), Path("."))
    assert out.ok, out.findings
    board: dict[str, Any] = out.board
    return board


def _codes(*els: Any, line: Any = ()) -> list[str]:
    return [
        f.code for f in canvas_checks(_ready(*els, line=line)) if f.code in ("W-SCALE", "W-PACE")
    ]


def _on(type: str, size: Any, **more: Any) -> dict[str, Any]:
    return {
        "id": more.get("kind", type),
        "type": type,
        "at": {"above": "road", "size": size},
        **more,
    }


def test_each_kind_has_its_size() -> None:
    assert set(REAL["vehicle"]) == set(VEHICLES) and set(REAL["animal"]) == set(ANIMALS)
    assert set(REAL["ground"]) <= {*VEHICLES, *ANIMALS}


def test_the_box_of_an_animal_has_the_shape_of_its_drawing(page: Session) -> None:
    els = [{"id": k, "type": "animal", "kind": k, "at": [0, 0, 300, 300]} for k in ANIMALS]
    page.load(_ready(*els))
    page.seek(0)
    views = page.page.evaluate("""() => Object.fromEntries(
      [...document.querySelectorAll('[data-el]')].map((n) => {
        return [n.dataset.el, n.querySelector('svg').getAttribute('viewBox').split(' ')]; }))""")
    for kind, (_, _, w, h) in views.items():
        wide, high = REAL["animal"][kind]
        assert wide / high == pytest.approx(float(w) / float(h), rel=0.35), kind


def test_real_sizes_go_by_the_metre() -> None:
    els = [
        _on("person", "real"),
        _on("vehicle", "real", kind="car"),
        _on("animal", "2x", kind="cow"),
    ]
    man, car, cow = (
        e["at"] for e in _ready(ROAD, *els, metre=100)["scenes"][0]["canvas"]["elements"][1:]
    )
    assert (man[3], car[2], cow[2]) == (189, 440, 560)
    assert {a[1] + a[3] for a in (man, car, cow)} == {800}
    man = _ready(ROAD, els[0])["scenes"][0]["canvas"]["elements"][1]["at"]
    assert man[3] == pytest.approx(1.89 * 0.14 * 1080, abs=0.1)


def test_a_real_size_is_for_what_has_one() -> None:
    out = resolve(_board(ROAD, _on("shape", "real")), Path("."))
    assert not out.ok and "is for a drawn person" in out.findings[0].message


def test_what_is_out_of_proportion_is_said() -> None:
    man = _on("person", "real")
    assert (
        _codes(ROAD, man, _on("vehicle", "real", kind="bus"), _on("animal", "real", kind="dog"))
        == []
    )
    assert _codes(ROAD, man, _on("vehicle", [200, 70], kind="car")) == ["W-SCALE"]
    assert _codes(ROAD, man, _on("animal", [900, 640], kind="dog")) == ["W-SCALE"]
    far = _on("vehicle", [200, 70], kind="car") | {"at": [900, 500, 200, 70]}
    big = _on("vehicle", [1300, 600], kind="car") | {"at": [500, 80, 1300, 600]}
    assert _codes(ROAD, man, big) == ["W-SCALE"]  # farther, and yet larger
    bee = _on("animal", [90, 90], kind="bee")
    assert _codes(ROAD, man, far, bee) == []


def test_who_rides_is_as_big_as_who_walks() -> None:
    long = metres({"type": "vehicle", "kind": "bicycle", "rider": "girl"})
    alone = metres({"type": "vehicle", "kind": "bicycle"})
    assert long and alone and long[0] == pytest.approx(alone[0], rel=0.1) and long[1] > 1.8


def test_a_walk_takes_its_time() -> None:
    def dur(figure: str, **more: Any) -> float:
        man = _on("person", "real", figure=figure)
        go = {"at": 0, "target": "person", "action": "walk", "by": [600, 0], **more}
        line = _ready(ROAD, man, line=[go])["scenes"][0]["canvas"]["timeline"]
        return float(line[0]["dur"])

    assert dur("man") == pytest.approx(600 / 151.2 / 1.25, rel=0.02)
    assert dur("grandpa") > 2.5 * dur("man") > 2.5 * dur("man", gait="run") * 2
    assert dur("girl") > dur("man") and dur("man", dur=9) == 9


def test_a_scene_too_short_for_a_walk_says_whose_time_it_is() -> None:
    man = _on("person", "real", figure="grandpa")
    raw = _board(ROAD, man, line=[{"at": 0, "target": "person", "action": "walk", "from": "left"}])
    raw["scenes"][0]["dur"] = 3
    (found,) = canvas_checks(resolve(raw, Path(".")).board)
    assert found.code == "E-TIMELINE" and "natural pace" in found.message


def test_a_walk_in_a_hurry_is_said() -> None:
    man = _on("person", "real", figure="grandpa")
    go = {"at": 0, "target": "person", "action": "walk", "from": "left", "dur": 2}
    assert _codes(ROAD, man, line=[go]) == ["W-PACE"]
    del go["dur"]
    assert _codes(ROAD, man, line=[go]) == []


def test_the_paces_are_in_order() -> None:
    order = ["old", "tired", "robot", "walk", "hurried", "run"]
    assert [pace(g) for g in order] == sorted(pace(g) for g in order)


def _durs(*line: Any, more: Any = ()) -> list[float]:
    man = {"id": "p", "type": "person", "figure": "man", "at": [200, 500, 200, 240]}
    out = _ready(man, *more, line=[{"target": "p", "action": "walk", **e} for e in line])
    return [e.get("dur") for e in out["scenes"][0]["canvas"]["timeline"]]


def test_a_walk_starts_where_the_last_one_ended() -> None:
    there, back = _durs({"at": 0, "to": [1100, 500]}, {"at": 8, "to": [300, 500]})
    assert back == pytest.approx(there * 8 / 9, abs=0.02)
    # written out of order, and with other things that take it elsewhere in between
    back, there = _durs({"at": 8, "to": [300, 500]}, {"at": 0, "to": [1100, 500]})
    assert back == pytest.approx(there * 8 / 9, abs=0.02)
    jump = {"at": 7, "action": "jump", "by": [100, 0]}
    assert _durs({"at": 0, "to": [1100, 500]}, jump, {"at": 8, "to": [300, 500]})[2] == there
    put = {"at": 1, "action": "animate", "to": {"at": [1100, 500]}, "dur": 1}
    assert _durs(put, {"at": 8, "by": [-900, 0]}, {"at": 16, "to": [1100, 500]})[1:] == [there] * 2
    gone = {"at": 1, "action": "along", "path": "M0 0L500 90", "dur": 1}
    assert _durs(gone, {"at": 8, "to": [300, 500]})[1] in (None, 2)


def test_a_walk_beside_something_is_natural_too(page: Session) -> None:
    box = {"id": "q", "type": "shape", "at": [1300, 500, 200, 240]}
    (dur,) = _durs({"at": 0, "to": "q"}, more=(box,))
    man = {"id": "p", "type": "person", "figure": "man", "at": [200, 500, 200, 240]}
    go = {"at": 0, "target": "p", "action": "walk", "to": "q"}
    page.load(_ready(man, box, line=[go]))
    left = "() => document.querySelector('[data-el=\"p\"]').getBoundingClientRect().x"
    page.seek(0)
    start = page.page.evaluate(left)
    page.seek(dur + 0.5)
    way = page.page.evaluate(left) - start
    assert _durs({"at": 0, "by": [round(way), 0]}) == [pytest.approx(dur, abs=0.03)]


def test_odd_sizes_and_kinds_get_a_finding() -> None:
    for more, size in (({"kind": ["car"]}, "real"), ({"kind": "car"}, "0x")):
        out = resolve(
            _board(
                ROAD, {"id": "v", "type": "vehicle", **more, "at": {"above": "road", "size": size}}
            ),
            Path("."),
        )
        assert not out.ok


def test_one_that_grows_is_not_out_of_proportion() -> None:
    car = _on("vehicle", [200, 70], kind="car")
    grow = {"at": 0, "target": "car", "action": "animate", "to": {"at": [900, 600, 665, 200]}}
    assert _codes(ROAD, _on("person", "real"), car, line=[grow]) == []


@pytest.mark.parametrize(
    "put",
    [
        {"action": "animate", "dur": 0.5, "to": {"at": [200, 500]}},
        {"action": "set", "props": {"at": [200, 500, 200, 240]}},
    ],
)
def test_who_is_put_elsewhere_after_a_walk_goes_on_from_there(page: Session, put: Any) -> None:
    line = ({"at": 0, "by": [600, 0], "dur": 2}, {"at": 4, **put}, {"at": 7, "to": [850, 500]})
    dur = _durs(*line)[2]
    man = {"id": "p", "type": "person", "figure": "man", "at": [200, 500, 200, 240]}
    page.load(_ready(man, line=[{"target": "p", "action": "walk", **e} for e in line]))
    left = "() => document.querySelector('[data-el=\"p\"]').getBoundingClientRect().x"
    seen = []
    for t in (6, 7 + dur + 0.5):
        page.seek(t)
        seen.append(page.page.evaluate(left))
    assert _durs({"at": 0, "by": [round(seen[1] - seen[0]), 0]}) == [pytest.approx(dur, abs=0.03)]

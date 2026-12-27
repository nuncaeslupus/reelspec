"""Who is drawn over whom (layers.py), and boats on the waves of a sea."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.resolve import resolve
from reelspec.runtime import Session

WATER = re.compile(r"L ?([-\d.]+)[ ,]+([-\d.]+)")


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session((1920, 1080)) as session:
        yield session


def _ready(*els: Any, line: Any = (), dur: float | None = 9, **canvas: Any) -> dict[str, Any]:
    canvas = {"size": [1920, 1080], "elements": list(els), "timeline": list(line), **canvas}
    scene = {"canvas": canvas} | ({"dur": dur} if dur is not None else {})
    out = resolve({"version": 1, "title": "t", "scenes": [scene]}, Path("."))
    assert out.ok, out.findings
    board: dict[str, Any] = out.board
    return board


def _orders(*els: Any, **more: Any) -> list[Any]:
    """[moment, ids from back to front]"""
    canvas = _ready(*els, **more)["scenes"][0]["canvas"]
    names = [e["id"] for e in canvas["elements"]]
    return [[t, [names[i] for i in order]] for t, order in canvas.get("_layers", [])]


def _dog(x: float, foot: float, **more: Any) -> dict[str, Any]:
    return {"id": "dog", "type": "animal", "kind": "dog", "at": [x, foot - 240, 330, 240], **more}


BOX = {"id": "box", "type": "solid", "kind": "box", "stands": True, "at": [1400, 830, 230, 230]}
MAN = {"id": "man", "type": "person", "figure": "man", "at": [600, 500, 300, 400]}
SEA = {"id": "sea", "type": "relief", "kind": "sea", "at": [0, 640, 1920, 440]}
SHIP = {"id": "ship", "type": "vehicle", "kind": "ship", "at": [600, 460, 640, 300]}


def test_who_stands_nearer_is_in_front() -> None:
    post = {"id": "post", "type": "shape", "at": [0, 0, 50, 900]}
    assert _orders(BOX, post, _dog(1300, 980)) == [[0, ["dog", "box", "post"]]]
    assert _orders(_dog(1300, 980), BOX) == []
    assert _orders(BOX, _dog(1300, 1065)) == []  # level: the list says
    assert _orders(BOX, _dog(1300, 980), layers="listed") == []
    bird = {"id": "bird", "type": "animal", "kind": "bird", "at": [1300, 700, 90, 90]}
    assert _orders(BOX, bird) == []
    assert _orders({k: v for k, v in BOX.items() if k != "stands"}, _dog(1300, 980)) == []


def test_who_is_on_it_is_not_behind_it() -> None:
    cat = {"id": "cat", "type": "animal", "kind": "cat", "at": {"above": "box", "size": [150, 90]}}
    assert _orders(BOX, cat) == []
    assert _orders(BOX, cat | {"at": [1440, 800, 150, 90]}) == []  # in the middle of its top


def test_what_is_held_goes_with_who_holds_it() -> None:
    cup = {"id": "cup", "type": "shape", "at": {"held_by": "man", "size": [40, 40]}}
    near = _dog(700, 1000)
    assert _orders(near, MAN, cup) == [[0, ["man", "cup", "dog"]]]


def test_the_order_changes_as_somebody_comes_nearer() -> None:
    go = {"at": 1, "target": "man", "action": "walk", "to": [900, 640], "dur": 4}
    (change,) = _orders(MAN, _dog(1000, 980), line=[go])
    assert 1 < change[0] < 5 and change[1] == ["dog", "man"]
    leap = {"at": 1, "target": "dog", "action": "animate", "to": {"at": [1350, 640]}, "dur": 1}
    assert _orders(BOX, _dog(900, 1060), line=[leap]) == []  # up on the box


def test_the_page_draws_them_so(page: Session) -> None:
    page.load(_ready(BOX, _dog(1300, 980)))
    z = "() => ['dog', 'box'].map((n) => +document.querySelector(`[data-el=${n}]`).style.zIndex)"
    page.seek(1)
    dog, box = page.page.evaluate(z)
    assert dog < box
    page.load(_ready(BOX, _dog(1300, 980), layers="listed"))
    page.seek(1)
    assert page.page.evaluate(z) == [0, 0]


def _ship(page: Session, t: float) -> tuple[float, float, list[float]]:
    """How far it is up or down, how it leans, and the line of the water on it."""
    page.seek(t)
    turned, clip = (
        page.page.evaluate("""() => { const g = document.querySelector('[data-el=ship] svg');
      return [g.firstChild.getAttribute('transform'), g.style.clipPath]; }""")
    )
    up, lean = re.findall(r"translate\(0 ([-\d.e]+)\) rotate\(([-\d.e]+)", turned)[0]
    return float(up), float(lean), [float(y) for _, y in WATER.findall(clip)[:-1]]


def test_a_ship_goes_with_the_waves(page: Session) -> None:
    page.load(_ready(SEA | {"kind": "storm", "at": [0, 430, 1920, 650]}, SHIP))
    seen = [_ship(page, t / 2) for t in range(10)]
    assert max(s[0] for s in seen) - min(s[0] for s in seen) > 3
    assert max(s[1] for s in seen) > 0.5 and min(s[1] for s in seen) < -0.5
    for _, _, water in seen:  # it hides the bottom of the hull, and not the ship
        assert 150 < sum(water) / len(water) < 300
    assert _ship(page, 1) == seen[2]


def test_a_ship_listed_before_its_sea_is_in_it() -> None:
    assert _orders(SHIP, SEA) == [[0, ["sea", "ship"]]]
    near = SHIP | {"id": "near", "at": [500, 600, 640, 300]}
    assert _orders(SEA, near, SHIP) == [[0, ["sea", "ship", "near"]]]


@pytest.mark.parametrize(
    "change", [{"at": [600, 100, 640, 300]}, {"kind": "car"}, {"kind": "submarine"}]
)
def test_what_does_not_float(change: Any) -> None:
    elements = _ready(SEA, SHIP | change)["scenes"][0]["canvas"]["elements"]
    assert not any("_afloat" in e for e in elements)


def test_no_boat_on_dunes() -> None:
    elements = _ready(SEA | {"kind": "dunes"}, SHIP)["scenes"][0]["canvas"]["elements"]
    assert "_afloat" not in elements[1]


def _man(name: str, x: float, y: float) -> dict[str, Any]:
    return {"id": name, "type": "person", "at": [x, y, 240, 290]}


def test_who_is_behind_a_table_stays_there() -> None:
    sits = _man("sits", 600, 330) | {"at": [600, 330, 240, 420]}
    table = {"id": "table", "type": "shape", "at": [480, 560, 520, 240]}
    guest = _man("guest", 700, 300)
    assert _orders(sits, table, guest) == []


def test_the_moment_is_that_of_the_page() -> None:
    m, n = _man("m", 300, 300), _man("n", 400, 420)
    jump = {"at": 2, "target": "n", "action": "jump", "dur": 2}
    walk = {"target": "m", "action": "walk", "to": [300, 600], "dur": 2}
    (said,), (plain,) = (_orders(m, n, line=[jump, walk | {"at": at}]) for at in ("+1", 5))
    assert said == plain and said[0] > 5


def test_each_of_a_stagger_has_its_own_moment() -> None:
    a, b = _man("a", 300, 300), _man("b", 620, 330)
    box = BOX | {"at": [720, 480, 230, 230]}
    go = {
        "at": 1,
        "target": ["a", "b"],
        "stagger": 3,
        "action": "animate",
        "to": {"at": [650, 480]},
    }
    changes = _orders(a, b, box, line=[go | {"dur": 1}])
    order = [names for t, names in changes if t <= 3.5][-1]
    assert order.index("b") < order.index("box") < order.index("a")
    assert changes[-1][0] > 4 and changes[-1][1].index("b") > changes[-1][1].index("box")


def test_a_repeat_goes_back_each_time() -> None:
    go = {"at": 1, "target": "man", "action": "animate", "to": {"at": [900, 700]}, "dur": 2}
    near = _dog(1000, 980)
    assert len(_orders(MAN, near, line=[go | {"repeat": 3}])) == 5
    assert len(_orders(MAN, near, line=[go | {"repeat": "loop"}])) > 5


def test_two_with_one_id_do_not_crash() -> None:
    assert _orders(_man("n", 300, 300), _man("n", 360, 420)) == []


def test_boats_keep_their_order_as_they_go_after_the_sea() -> None:
    assert _orders(SHIP | {"id": "a"}, SHIP | {"id": "b"}, SEA) == [[0, ["sea", "a", "b"]]]


def test_a_boat_that_leaves_the_water_is_whole_again(page: Session) -> None:
    up = {"at": 1, "target": "ship", "action": "animate", "to": {"at": [600, 60]}, "dur": 2}
    page.load(_ready(SEA, SHIP, line=[up]))
    lift, _, water = _ship(page, 4)
    assert min(water) > 300 and abs(lift) < 60
    half = SEA | {"at": [0, 640, 800, 440]}
    away = {"at": 1, "target": "ship", "action": "animate", "to": {"at": [1100, 460]}, "dur": 2}
    page.load(_ready(half, SHIP | {"at": [80, 460, 640, 300]}, line=[away]))
    assert min(_ship(page, 0)[2]) < 300 < min(_ship(page, 4)[2])


def test_a_loop_among_several_misses_no_change() -> None:
    m, a, b = _man("m", 300, 200), _man("a", 340, 280), _man("b", 380, 330)
    go = {"at": 1, "target": "m", "action": "animate", "to": {"at": [360, 560]}, "dur": 1}
    (*_, once) = _orders(m, a, b, line=[go], dur=60)
    changes = _orders(m, a, b, line=[go | {"repeat": "loop"}], dur=60)
    assert once[1] == ["a", "b", "m"]
    for n in range(1, 59):  # every pass passes both, up to the scene's end
        orders = [names for t, names in changes if n <= t + 1e-6 < n + 1 - 1e-3]
        assert ["a", "m", "b"] in orders and ["a", "b", "m"] in orders, n


def test_a_label_between_them_does_not_matter() -> None:
    label = {"id": "label", "type": "text", "text": "Hi", "at": [60, 60]}
    sun = {"id": "sun", "type": "light", "kind": "sun"}
    assert _orders(BOX, label, sun, _dog(1300, 980)) == [[0, ["dog", "box", "label", "sun"]]]


def test_a_boat_goes_from_one_sea_to_another(page: Session) -> None:
    far = SEA | {"id": "far", "at": [0, 200, 1920, 250]}
    ship = SHIP | {"at": [300, 60, 640, 300]}
    go = {"at": 1, "target": "ship", "action": "animate", "to": {"at": [500, 560]}, "dur": 2}
    page.load(_ready(far, SEA, ship, line=[go]))
    for t in (0.5, 4):
        assert min(_ship(page, t)[2]) < 300, t


def test_a_loop_goes_on_in_a_scene_of_no_given_length() -> None:
    m, a, b = _man("m", 300, 200), _man("a", 340, 280), _man("b", 380, 330)
    go = {"at": 1, "target": "m", "action": "animate", "to": {"at": [360, 560]}, "dur": 1}
    given = _orders(m, a, b, line=[go | {"repeat": "loop"}], dur=20)
    open_ = _orders(m, a, b, line=[go | {"repeat": "loop"}], dur=None)
    assert [c for c in open_ if c[0] < 19] == [c for c in given if c[0] < 19]


def test_a_place_with_no_size_is_followed_as_it_moves() -> None:
    dog = {"id": "dog", "type": "animal", "kind": "dog", "at": [800, 300]}
    go = {"at": 1, "target": "dog", "action": "animate", "to": {"at": [900, 560]}, "dur": 2}
    changes = _orders(_man("n", 880, 420), dog, line=[go], dur=6)
    assert [names for _, names in changes] == [["dog", "n"], ["n", "dog"]]


def test_boats_that_share_a_sea_are_ordered_though_one_was_in_another() -> None:
    far = SEA | {"id": "far", "at": [0, 200, 1920, 250]}
    near, came = SHIP | {"id": "near", "at": [560, 560, 300, 200]}, SHIP | {"id": "came"}
    came["at"] = [300, 200, 300, 200]
    go = {"at": 1, "target": "came", "action": "animate", "to": {"at": [500, 480]}, "dur": 2}
    names = _orders(far, SEA, near, came, line=[go])[-1][1]
    assert names.index("came") < names.index("near")

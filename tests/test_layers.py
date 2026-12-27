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


def _ready(*els: Any, line: Any = (), dur: float = 9, **canvas: Any) -> dict[str, Any]:
    canvas = {"size": [1920, 1080], "elements": list(els), "timeline": list(line), **canvas}
    out = resolve(
        {"version": 1, "title": "t", "scenes": [{"dur": dur, "canvas": canvas}]}, Path(".")
    )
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
    assert _orders(BOX, post, _dog(1300, 980)) == [[0, ["dog", "post", "box"]]]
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

"""`vehicle`: every kind draws inside its box, on its ground, and its wheels go as far as it."""

import re
from collections.abc import Iterator
from math import pi
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.elements_vehicles import COLORS, KINDS, rides, vehicle_of
from reelspec.find import USES
from reelspec.resolve import resolve
from reelspec.runtime import Session


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1000, 600)) as page:
        yield page


def _load(session: Session, *els: Any, line: Any = (), **more: Any) -> None:
    canvas = {"size": [1000, 600], "elements": list(els), "timeline": list(line)}
    board = {"version": 1, "title": "t", **more, "scenes": [{"dur": 3, "canvas": canvas}]}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    session.load(out.board)


def _car(**more: Any) -> dict[str, Any]:
    return {"id": "v", "type": "vehicle", "kind": "car", "at": [100, 100, 400, 200], **more}


BOX = """() => { const n = document.querySelector('[data-el="v"]'), s = n.querySelector('svg');
  const r = s.firstElementChild.getBoundingClientRect(), b = n.getBoundingClientRect();
  return [r.left - b.left, b.right - r.right, r.top - b.top, b.bottom - r.bottom]; }"""
TURNS = """() => [...document.querySelectorAll('[data-el="v"] g[transform*="rotate"]')]
  .map((n) => /translate\\(.*\\) rotate\\((.*)\\)/.exec(n.getAttribute('transform')))
  .filter((m) => m && !m[1].includes(' ')).map((m) => +m[1])"""


@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_stands_on_its_ground_inside_its_box(session: Session, kind: str) -> None:
    _load(session, _car(kind=kind, sway=0))
    left, right, _, below = session.page.evaluate(BOX)
    assert min(left, right) > -12 and -8 < below < 12, (left, right, below)
    assert f"vehicle:{kind}" in USES


@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_paints_with_its_own_colours(kind: str) -> None:
    of = vehicle_of({"kind": kind})
    used = {a[k] for _, a in [*of["under"], *of["parts"]] for k in ("fill", "stroke") if k in a}
    named = {u for u in used if not u.startswith("#") and u not in ("none", "accent")}
    assert named <= set(COLORS) and "body" in named
    assert vehicle_of({"kind": kind, "colors": {"body": "red"}})["colors"]["body"] == "red"


@pytest.mark.parametrize("flip", [False, True])
def test_wheels_turn_as_far_as_it_goes(session: Session, flip: bool) -> None:
    to = [0, 100] if flip else [300, 100]
    go = {"at": 0, "target": "v", "action": "animate", "to": {"at": to}, "dur": 2}
    _load(session, _car(flip=flip), line=[go])
    session.seek(0)
    start = session.page.evaluate(TURNS)
    session.seek(3)
    end = session.page.evaluate(TURNS)
    unit, radius = 2, KINDS["car"]["wheels"][0][2]
    gone = (100 if flip else 200) / unit  # both forwards: the way it faces
    assert start == [0, 0]
    assert end == pytest.approx([gone / radius * 180 / pi] * 2, rel=1e-3)


def test_wheels_turn_with_the_block_that_carries_it(session: Session) -> None:
    inner = _car(at=[0, 0, 400, 200])
    block = {"size": [400, 200], "elements": [inner]}
    use = {"id": "b", "type": "ride", "at": [0, 0, 400, 200]}
    go = {"at": 0, "target": "b", "action": "animate", "to": {"at": [300, 0]}, "dur": 1}
    _load(session, use, line=[go], blocks={"ride": block})
    session.seek(2)
    turns = session.page.evaluate(TURNS.replace('"v"', '"b-v"'))
    assert turns == pytest.approx([150 / 14 * 180 / pi] * 2, rel=1e-3)


def test_speed_turns_them_in_place(session: Session) -> None:
    _load(session, _car(speed=100))
    session.seek(2)
    assert session.page.evaluate(TURNS) == pytest.approx([100 / 14 * 180 / pi] * 2, rel=1e-3)


def test_what_moves_by_itself_is_told_apart() -> None:
    assert not rides(vehicle_of({"kind": "car"}))
    assert rides(vehicle_of({"kind": "car", "speed": 90}))
    assert rides(vehicle_of({"kind": "sailboat"}))
    assert not rides(vehicle_of({"kind": "sailboat", "sway": 0}))
    assert rides(vehicle_of({"kind": "helicopter", "sway": 0}))


@pytest.mark.parametrize("windows", [0, 1, 5, 12])
def test_a_bus_has_the_windows_asked_for(windows: int) -> None:
    parts = vehicle_of({"kind": "bus", "windows": windows})["parts"]
    panes = [a["d"] for _, a in parts if a.get("fill") == "glass"]
    assert len(panes) == windows
    for d in panes:
        xs = [float(x) for x in re.findall(r"[ML]([\d.-]+) ", d)]
        assert min(xs) >= 0 and max(xs) <= 330 and max(xs) - min(xs) > 5


def _turns(session: Session, line: Any, *times: float, el: Any = None, **more: Any) -> list[float]:
    _load(session, el or _car(), line=line, **more)
    find = TURNS.replace('"v"', '"b-v"') if el else TURNS
    out = []
    for t in times:
        session.seek(t)
        out.append(session.page.evaluate(find)[0])
    return out


def _go(target: str = "v", start: float = 0, dur: float = 1, **to: Any) -> dict[str, Any]:
    return {
        "at": start,
        "target": target,
        "action": "animate",
        "to": to,
        "dur": dur,
        "ease": "linear",
    }


@pytest.mark.parametrize(("size", "scale"), [((800, 400), 1), ((400, 200), 2), ((200, 100), 0.5)])
def test_a_block_drawn_at_another_size_turns_them_as_far(
    session: Session, size: tuple[int, int], scale: float
) -> None:
    block = {"size": [400, 200], "elements": [_car(at=[0, 0, 400, 200])]}
    use = {"id": "b", "type": "ride", "at": [0, 0, *size]}
    line = [_go("b", dur=0, scale=scale), _go("b", 0.5, at=[200, 0])]
    got = _turns(session, line, 0.4, 2, el=use, blocks={"ride": block})
    drawn = 2 * size[0] / 400 * scale  # px of the canvas in a unit of the drawing
    assert got[1] - got[0] == pytest.approx(200 / drawn / 14 * 180 / pi, rel=1e-3)


@pytest.mark.parametrize("later", [_go(start=1.5, scale=2), _go(start=1.5, size=[200, 100])])
def test_what_stands_does_not_turn_them(session: Session, later: Any) -> None:
    got = _turns(session, [_go(at=[300, 100]), later], 1.4, 1.7, 2.6)
    assert got == pytest.approx([got[0]] * 3, rel=1e-6)
    out = {"at": 1.5, "target": "v", "action": "pop-out", "dur": 0.5}
    got = _turns(session, [_go(at=[300, 100]), out], 1.4, 1.7, 1.95)
    assert got == pytest.approx([got[0]] * 3, rel=1e-6)


def test_a_road_uphill_is_as_long_as_it_is(session: Session) -> None:
    up = {"at": 0, "target": "v", "action": "along", "path": [[300, 500], [600, 100]], "dur": 1}
    got = _turns(session, [up | {"rotate": "auto", "ease": "linear"}], 0.2, 0.8)
    assert got[1] - got[0] == pytest.approx(0.6 * 500 / 2 / 14 * 180 / pi, rel=1e-3)


def test_wheels_turn_the_same_whatever_was_drawn_before(session: Session) -> None:
    line = [_go(at=[300, 100], dur=2.3), _go(start=2.4, scale=1.7, dur=0.4)]
    once = _turns(session, line, 2.77)
    assert _turns(session, line, 0.3, 2.9, 1.111, 2.77)[-1] == once[0]


@pytest.mark.parametrize("kind", [k for k, v in KINDS.items() if "road" in v])
def test_no_pane_is_inside_out(kind: str) -> None:
    for windows in (0, 1, 4, 20):
        parts = vehicle_of({"kind": kind, "windows": windows})["parts"]
        for d in [a["d"] for _, a in parts if a.get("fill") == "glass"]:
            xs = [float(x) for x in re.findall(r"[ML]([\d.-]+) ", d)]
            assert xs[0] <= max(xs) and max(xs) - min(xs) > 5, (windows, d)


def test_what_is_drawn_once_is_not_set_later() -> None:
    for props, ok in (({"speed": 90}, True), ({"kind": "bus"}, False)):
        go = {"at": 1, "target": "v", "action": "set", "props": props}
        canvas = {"size": [1000, 600], "elements": [_car()], "timeline": [go]}
        board = {"version": 1, "title": "t", "scenes": [{"dur": 3, "canvas": canvas}]}
        assert (canvas_checks(board) == []) is ok


def test_blocks_in_blocks_count_each_size(session: Session) -> None:
    inner = {"size": [400, 200], "elements": [_car(at=[0, 0, 400, 200])]}
    outer = {"size": [400, 200], "elements": [{"id": "i", "type": "in1", "at": [0, 0, 200, 100]}]}
    use = {"id": "b", "type": "out1", "at": [0, 0, 800, 400]}
    board = {"blocks": {"in1": inner, "out1": outer}}
    _load(session, use, line=[_go("b", at=[200, 0])], **board)
    session.seek(2)
    got = session.page.evaluate(TURNS.replace('"v"', '"b-i-v"'))[0]
    assert got == pytest.approx(200 / 2 / 14 * 180 / pi, rel=1e-3)  # x2 and x0.5: its own size


def test_one_that_leaves_is_still_measured(session: Session) -> None:
    out = {"at": 1.5, "target": "v", "action": "fade-out", "dur": 0.5}
    _load(session, _car(), line=[_go(at=[300, 100]), out])
    rows = [r for r in session.measure() if r["element"] == "v"]
    assert all(isinstance(n, int | float) for n in rows[0]["frozen"])


RIDDEN = [k for k, v in KINDS.items() if "seat" in v]
HANDS = """() => { const n = document.querySelector('[data-el="v"]'), b = n.getBoundingClientRect();
  const all = [...n.querySelectorAll('path, circle, ellipse, rect')]
    .map((e) => e.getBoundingClientRect()).filter((r) => r.width);
  return [Math.min(...all.map((r) => r.top - b.top)), n.innerHTML]; }"""


@pytest.mark.parametrize("kind", RIDDEN)
def test_a_rider_fits_in_the_box_and_moves(session: Session, kind: str) -> None:
    seen = []
    for who in ("girl", {"kind": "man", "hat": "helmet"}, {"hold": "umbrella"}):
        _load(session, _car(kind=kind, rider=who, speed=90, at=[300, 20, 270, 270]))
        for t in (0.2, 1.1):
            session.seek(t)
            top, html = session.page.evaluate(HANDS)
            assert top > -4 and "NaN" not in html, (who, t, top)
            seen.append(html)
    assert len(set(seen)) == 6


def test_a_rider_can_be_a_variant_and_others_have_none(session: Session) -> None:
    mine = {"figure": {"zoe": {"kind": "woman", "colors": {"shirt": "#123456"}}}}
    _load(session, _car(kind="bicycle", rider="zoe"), variants=mine)
    assert "#123456" in session.page.evaluate(HANDS)[1]
    bus = {"size": [1000, 600], "elements": [_car(kind="bus", rider="zoe")]}
    board = {"version": 1, "title": "t", "variants": mine, "scenes": [{"dur": 3, "canvas": bus}]}
    said = canvas_checks(board)
    assert len(said) == 1 and "a rider goes on a" in said[0].message

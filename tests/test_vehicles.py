"""`vehicle`: every kind draws inside its box, on its ground, and its wheels go as far as it."""

import re
from collections.abc import Iterator
from math import pi
from pathlib import Path
from typing import Any

import pytest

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

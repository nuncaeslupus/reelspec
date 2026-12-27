"""`weather`: each kind draws and moves by itself, alone and on a map's points."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.elements_weather import COLORS, KINDS
from reelspec.find import USES
from reelspec.resolve import resolve
from reelspec.runtime import Session


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1000, 600)) as page:
        yield page


def _load(session: Session, *els: Any) -> None:
    canvas = {"size": [1000, 600], "elements": list(els)}
    board = {"version": 1, "title": "t", "scenes": [{"dur": 4, "canvas": canvas}]}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    session.load(out.board)


HTML = "() => document.querySelector('[data-el=\"v\"]').innerHTML"
BOX = """(s) => { const n = document.querySelector('[data-el="v"]'), b = n.getBoundingClientRect();
  const all = [...n.querySelectorAll(s)].map((p) => p.getBoundingClientRect());
  return all.flatMap((r) => [r.left - b.left, r.top - b.top, b.right - r.right,
    b.bottom - r.bottom]); }"""


@pytest.mark.parametrize("kind", KINDS)
def test_a_kind_moves_inside_its_box(session: Session, kind: str) -> None:
    assert f"weather:{kind}" in USES
    _load(session, {"id": "v", "type": "weather", "kind": kind, "at": [100, 100, 200, 200]})
    seen = []
    for t in (0.3, 1.1, 2.6, 0.3):
        session.seek(t)
        seen.append(session.page.evaluate(HTML))
        assert min(session.page.evaluate(BOX, "path, circle")) > -6, t
    assert len(set(seen)) == 3 and seen[0] == seen[3] and "NaN" not in seen[1]


def test_its_colours_are_its_own(session: Session) -> None:
    for kind in KINDS:
        own = dict.fromkeys(COLORS, "#123456")
        _load(session, {"id": "v", "type": "weather", "kind": kind, "colors": own})
        session.seek(1)
        assert "rgb(18, 52, 86)" in session.page.evaluate(HTML)


def test_a_point_of_a_map_takes_one(session: Session) -> None:
    points = [
        {"id": "a", "lat": 40.4, "lon": -3.7, "weather": "rain", "text": "14°", "size": 100},
        {"id": "b", "lat": 37.4, "lon": -5.9, "text": "Seville"},
    ]
    board = {"id": "v", "type": "map", "area": "spain", "points": points, "dur": 2}
    _load(session, board | {"at": [0, 0, 1000, 600]})
    size = """() => { const r = document.querySelector('[data-weather]').getBoundingClientRect();
      return r.width; }"""
    wide = []
    for t in (0.1, 3):
        session.seek(t)
        wide.append(session.page.evaluate(size))
    assert wide[0] < wide[1] * 0.8 and 50 < wide[1] < 110  # it grows from its place
    falls = "() => document.querySelector('[data-weather] path').getAttribute('transform')"
    session.seek(3.1)
    first = session.page.evaluate(falls)
    session.seek(3.3)
    assert first and session.page.evaluate(falls) != first

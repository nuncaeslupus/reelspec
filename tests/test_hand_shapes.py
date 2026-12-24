"""`hand: true` on `shape` and `highlight`: one pen line drawn by hand, traced by `draw`,
the same in every frame, and following its box when that changes size."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.resolve import resolve
from reelspec.runtime import Session

PATH = "(id) => document.querySelector(`[data-el=${id}] path`).getAttribute('d')"
INK = """(id) => { const p = document.querySelector(`[data-el=${id}] path`);
  const s = getComputedStyle(p);
  return [s.fill, s.strokeWidth, +s.strokeDashoffset.replace('px', '')]; }"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _load(session: Session, elements: list[dict[str, Any]], tl: list[dict[str, Any]]) -> None:
    canvas = {"size": [1280, 720], "elements": elements, "timeline": tl}
    board = {"version": 1, "title": "hand", "scenes": [{"dur": 4, "canvas": canvas}]}
    out = resolve(board, Path("."), font_mode="offline")
    assert not [f for f in out.findings if f.severity == "error"]
    timeline.load(session, out.board)


@pytest.mark.parametrize("kind", ["rect", "ellipse"])
def test_a_hand_shape_is_an_unfilled_line_that_draws_itself(session: Session, kind: str) -> None:
    shape = {"type": "shape", "id": "s", "kind": kind, "hand": True, "at": [100, 100, 400, 200]}
    _load(
        session, [shape], [{"at": 0, "target": "s", "action": "draw", "dur": 2, "ease": "linear"}]
    )
    session.seek(1)
    first = session.page.evaluate(PATH, "s")
    fill, width, left = session.page.evaluate(INK, "s")
    assert (fill, width) == ("none", "6px") and left == pytest.approx(0.5, abs=0.02)
    session.seek(3)
    assert session.page.evaluate(PATH, "s") == first
    assert session.page.evaluate(INK, "s")[2] == 0


@pytest.mark.parametrize("kind", [{"type": "shape"}, {"type": "highlight", "kind": "box"}])
def test_a_hand_line_follows_its_box(session: Session, kind: dict[str, Any]) -> None:
    shape = {**kind, "id": "s", "hand": True, "at": [100, 100, 200, 100]}
    grow = {"at": 0, "target": "s", "action": "animate", "dur": 1, "to": {"size": [600, 300]}}
    _load(session, [shape], [grow])
    width = "(id) => document.querySelector(`[data-el=${id}] path`).getBBox().width"
    session.seek(0)
    before = session.page.evaluate(width, "s")
    session.seek(2)
    assert before == pytest.approx(200, abs=30)
    assert session.page.evaluate(width, "s") == pytest.approx(600, abs=30)


def test_a_hand_highlight_goes_round_its_target(session: Session) -> None:
    text = {"type": "text", "id": "t", "text": "prime", "at": [400, 300], "size": 48}
    mark = {"type": "highlight", "id": "h", "target": "t", "kind": "circle", "hand": True}
    _load(session, [text, mark], [])
    session.seek(1)
    box = """(s) => { const b = document.querySelector(s).getBoundingClientRect();
      return [b.left, b.right]; }"""
    left, right = session.page.evaluate(box, "[data-el=h] path")
    inner = session.page.evaluate(box, "[data-el=t]")
    assert left < inner[0] and right > inner[1]


def test_each_hand_line_has_a_form_of_its_own(session: Session) -> None:
    paths = "() => [...document.querySelectorAll('[data-el] path')].map((p) => p.getAttribute('d'))"

    def drawn(**more: Any) -> list[str]:
        mark = {"type": "shape", "id": "s", "hand": True, "at": [100, 100, 400, 200], **more}
        marks = [mark, mark, {**mark, "seed": 1}]
        scenes: list[dict[str, Any]] = [{"dur": 2, "canvas": {"elements": [m]}} for m in marks]
        for scene in (scenes[0], scenes[2]):
            scene["canvas"] = {
                "elements": [marks[0], {**scene["canvas"]["elements"][0], "id": "b"}]
            }
        out = resolve({"version": 1, "title": "hand", "scenes": scenes}, Path("."), None, "offline")
        assert not [f for f in out.findings if f.severity == "error"]
        timeline.load(session, out.board)
        forms: list[str] = session.page.evaluate(paths)
        return forms

    first = drawn()
    assert len(first) == len(set(first)) == 5  # by scene, element and seed
    assert drawn() == first  # and the same in every render
    # another seed, another form; the one with a seed of its own stays
    assert len(set(first) & set(drawn(seed=7))) == 1

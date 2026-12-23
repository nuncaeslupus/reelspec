"""Text effects (`runtime/actions/letters.js`), `flip` and `pixelate` (`runtime/actions/flip.js`).

Gate: a frame is f(t). Seeked in any order it has the same pixels, an effect that has ended
(or not begun) leaves exactly the plain text, and nothing it drew outlives its frame.
"""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.actions_letters import LETTER_ACTIONS, PAIRS
from reelspec.elements_basic import TEXT_EFFECTS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
TEXT = {"id": "x", "type": "text", "text": "AVA 50!", "at": [60, 120, 520, 90], "size": 64}
MATH = {"id": "x", "type": "math", "text": r"\frac{1}{2} + \sqrt{x}", "at": [60, 80], "size": 64}
ANY = ("flip", "pixelate")  # with -in and -out, on every element


def _board(el: Any, tl: list[Any], pace: str = "hold") -> Any:
    canvas = {"size": list(SIZE), "elements": [el], "timeline": tl}
    scene = {"canvas": canvas, "dur": 4.0, "transition": "cut", "pace": pace}
    return resolve({"version": 1, "title": "fx", "scenes": [scene]}, Path("."))


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _load(session: Session, el: Any, tl: list[Any], pace: str = "hold") -> None:
    got = _board(el, tl, pace)
    assert got.ok, got.findings
    timeline.load(session, got.board)


def _shot(session: Session, t: float) -> str:
    session.seek(t)
    return hashlib.sha256(session.page.screenshot()).hexdigest()


def test_the_names_match() -> None:
    assert {a.name for a in LETTER_ACTIONS} == set(TEXT_EFFECTS)


@pytest.mark.parametrize("el", [TEXT, MATH], ids=["text", "math"])
@pytest.mark.parametrize("name", [*PAIRS, *ANY])
def test_in_and_out(session: Session, name: str, el: Any) -> None:
    _load(session, el, [])
    plain = _shot(session, 1.5)
    _load(session, {**el, "text": " "} if el is TEXT else TEXT | {"text": " "}, [])
    empty = _shot(session, 1.5)
    tl = [
        {"at": 0.5, "target": "x", "action": f"{name}-in", "dur": 1},
        {"at": 2, "target": "x", "action": f"{name}-out", "dur": 1},
    ]
    _load(session, el, tl)
    times = [0.2, 0.9, 1.2, 1.5, 1.8, 2.2, 2.7, 3.0, 3.5]
    there = [_shot(session, t) for t in times]
    assert [_shot(session, t) for t in reversed(times)] == there[::-1]  # frame = f(t)
    assert [there[0], *there[-2:]] == [empty] * 3  # hidden before and after
    assert there[3] == there[4] == plain  # at rest, the plain text to the pixel
    assert len({there[k] for k in (1, 2, 5, 6)} - {plain, empty}) == 4  # and moving between
    session.seek(1.8)
    assert session.page.locator(".fx, [data-fx]").count() == 0


@pytest.mark.parametrize("name", ["wave", "glitch"])
def test_emphasis_returns_to_rest(session: Session, name: str) -> None:
    _load(session, TEXT, [{"at": 1, "target": "x", "action": name, "dur": 1}])
    before, during, after = (_shot(session, t) for t in (0.5, 1.4, 2.5))
    assert before == after != during


def test_letters_come_apart(session: Session) -> None:
    _load(session, TEXT, [{"at": 1, "target": "x", "action": "scatter-out", "dur": 1}])
    session.seek(1.5)
    at = session.page.evaluate(
        "[...document.querySelectorAll('.fx > span')]"
        ".map((e) => [e.textContent, e.style.transform])"
    )
    assert "".join(c for c, _ in at) in "AVA50!"
    still = [m.startswith("translate(0px, 0px)") for _, m in at]
    assert still[0] and not still[-1] and still == sorted(still, reverse=True)  # last leave first


def test_joined_scripts_move_by_the_word(session: Session) -> None:
    arabic = {**TEXT, "text": "مرحبا بكم"}
    _load(session, arabic, [{"at": 1, "target": "x", "action": "drop-out", "dur": 1}])
    session.seek(1.1)
    assert session.page.locator(".fx > span").all_text_contents() == ["مرحبا", "بكم"]


def test_an_entered_text_is_not_revealed_again(session: Session) -> None:
    """Under `pace: reveal` a text that came in letter by letter stays shown."""
    _load(session, TEXT, [{"at": 0, "target": "x", "action": "explode-in", "dur": 1}], "reveal")
    assert _shot(session, 1.02) == _shot(session, 3.5)


def test_flip_turns_one_word_into_another(session: Session) -> None:
    flip = {"at": 1, "target": "x", "action": "flip", "text": "PRIME", "dur": 1}
    _load(session, TEXT, [flip])
    seen = []
    for t in (0.5, 1.4, 1.6, 2.5):
        session.seek(t)
        seen.append(session.page.locator("[data-read]").inner_text())
    assert seen == ["AVA 50!", "AVA 50!", "PRIME", "PRIME"]
    ended = _shot(session, 2.5)
    _load(session, {**TEXT, "text": "PRIME"}, [])
    assert _shot(session, 2.5) == ended


def test_flip_text_needs_a_text() -> None:
    shape = {"id": "x", "type": "shape", "kind": "rect", "at": [10, 10, 100, 100]}
    flip = {"at": 1, "target": "x", "action": "flip"}
    assert _board(shape, [flip]).ok
    from reelspec.canvas import canvas_checks

    board = _board(shape, [{**flip, "text": "no"}]).board
    assert [f.code for f in canvas_checks(board)] == ["E-ACTION"]

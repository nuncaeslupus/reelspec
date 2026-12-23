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
from reelspec.canvas import canvas_checks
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


@pytest.mark.parametrize("name", ["drop-in", "scatter-in", "dust-in"])
def test_a_scene_waits_for_an_entered_text_to_be_read(session: Session, name: str) -> None:
    words = {**TEXT, "text": "one two three four five six " * 3, "size": 20}
    ends = []
    for action in ("fade-in", name):
        _load(session, words, [{"at": 0, "target": "x", "action": action, "dur": 1}], "reveal")
        (read,) = session.reads()
        assert read["words"] == 18
        ends.append(read["end"])
    assert ends[0] < ends[1] <= ends[0] + 1.1  # read from when the letters have landed


def test_an_effect_leaves_unread_words_hidden(session: Session) -> None:
    """Under `pace: reveal` a wave moves only the words shown so far."""
    slow = {**TEXT, "text": "one two three four", "size": 40}
    _load(session, slow, [{"at": 0.1, "target": "x", "action": "wave", "dur": 2}], "reveal")
    seen = []
    for t in (0.2, 0.5, 1.9):
        session.seek(t)
        seen.append("".join(session.page.locator(".fx > span").all_text_contents()))
    assert seen == ["one", "onetwo", "onetwothreefour"]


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


def test_scramble_fades_joined_words(session: Session) -> None:
    arabic = {**TEXT, "text": "مرحبا بكم"}
    _load(session, arabic, [{"at": 1, "target": "x", "action": "scramble-out", "dur": 1}])
    session.seek(1.4)
    words = session.page.locator(".fx > span").all_text_contents()
    assert words and set(words) <= {"مرحبا", "بكم"}


def test_dust_that_flies_far_still_draws(session: Session) -> None:
    far = {"at": 1, "target": "x", "action": "dust-out", "dur": 1, "by": 20000}
    _load(session, TEXT, [far])
    assert _shot(session, 1.5) != _shot(session, 0.5)


FLIPPED = [
    ({"type": "shape", "kind": "rect", "at": [10, 10, 100, 100]}, False),
    ({"type": "badge", "text": "New", "target": [10, 10, 100, 100]}, False),
    ({"type": "quote", "text": "Yes", "at": [10, 10, 500, 200]}, False),
    ({"type": "qr", "text": "Yes", "at": [10, 10]}, False),
    ({"type": "button", "text": "Yes", "at": [10, 10]}, True),
    ({"type": "sticker", "text": "Yes", "at": [10, 10]}, True),
    ({"type": "callout", "text": "Yes", "target": [10, 100, 100, 100]}, True),
]


@pytest.mark.parametrize(("el", "takes"), FLIPPED)
def test_flip_changes_the_text_or_says_it_cannot(session: Session, el: Any, takes: bool) -> None:
    flip = {"at": 1, "target": "x", "action": "flip", "text": "PRIME", "dur": 1}
    got = _board({**el, "id": "x"}, [flip])
    assert [f.code for f in canvas_checks(got.board)] == ([] if takes else ["E-ACTION"])
    if takes:
        timeline.load(session, got.board)
        session.seek(2.5)
        assert "PRIME" in session.page.locator("#root").inner_text()


@pytest.mark.parametrize("name", ["wave", "glitch"])
def test_an_emphasis_from_the_start_leaves_the_reveal(session: Session, name: str) -> None:
    """A wave beside a text's entrance: its words still show one by one, at the same times."""
    words = {**TEXT, "text": "one two three four five six seven eight", "size": 24}
    fade = {"at": 0, "target": "x", "action": "fade-in", "dur": 0.5}
    ends = []
    for tl in ([fade], [fade, {"at": 0, "target": "x", "action": name, "dur": 2}]):
        _load(session, words, tl, "reveal")
        ends.append(session.reads()[0]["end"])
        session.seek(1)
        assert session.page.evaluate("CSS.highlights.get('reelspec-hide').size") > 0
    assert ends[0] == ends[1]


@pytest.mark.parametrize("change", [{"text": "B"}, {"props": {"text": "B"}}])
def test_a_flip_and_a_set_of_the_text_at_once(change: dict[str, Any]) -> None:
    flip = {"at": 1, "target": "x", "action": "flip", "dur": 1}
    sets = {"at": 1.5, "target": "x", "action": "set", **change}

    def codes(*tl: Any) -> list[str]:
        return [f.code for f in canvas_checks(_board(TEXT, list(tl)).board)]

    assert codes({**flip, "text": "C"}, sets) == ["E-TIMELINE"]
    types = {"at": 0, "target": "x", "action": "typewriter", "dur": 2}
    assert codes(types, {**flip, "text": "C"}) == ["E-TIMELINE"]
    assert codes(flip, sets) == []  # a plain turn changes no words
    color = {"at": 1.5, "target": "x", "action": "set", "props": {"color": "accent"}}
    assert codes({**flip, "text": "C"}, color) == []

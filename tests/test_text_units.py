"""`unit: letter | word | line`: a text's entrances and exits, one unit after another."""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.canvas import canvas_checks
from reelspec.elements import ELEMENTS
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (800, 400)
BG = (16, 20, 36)
TEXT = "One two three\nfour, five six"
WHOLE = {"dust", "genie"}  # blown from the left as one cloud; pulled into a point as one sheet
PAIRS = [n for n in ACTIONS if n.endswith(("-in", "-out"))]
NAMES = [n for n in PAIRS if n in ELEMENTS["text"].actions or ACTIONS[n].every]
UNITS = [n for n in NAMES if n.rsplit("-", 1)[0] not in WHOLE]
GROUPS = "() => [...document.querySelectorAll('.fx > div')].map((d) => d.textContent)"


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(entry: dict[str, Any], **look: Any) -> dict[str, Any]:
    text = {"id": "x", "type": "text", "text": TEXT, "size": 60, "at": [60, 80], **look}
    tl = [{"at": 1, "target": "x", "dur": 1, **entry}]
    canvas = {"size": list(SIZE), "bg": "#101424", "elements": [text], "timeline": tl}
    board = {"version": 1, "title": "units", "defaults": {"pace": "hold"}}
    return {**board, "scenes": [{"canvas": canvas, "dur": 4}]}


def _load(session: Session, entry: dict[str, Any], **look: Any) -> None:
    board = _board(entry, **look)
    found = validate(board) or canvas_checks(board)
    assert found == [], found
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def _frame(session: Session, t: float) -> Image.Image:
    session.seek(t)
    return Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")


def _ink(img: Image.Image) -> tuple[int, int, int, int] | None:
    diff = ImageChops.difference(img, Image.new("RGB", SIZE, BG)).convert("L")
    return diff.point(lambda v: 255 if v > 30 else 0).getbbox()


def _amount(img: Image.Image) -> int:
    diff = ImageChops.difference(img, Image.new("RGB", SIZE, BG)).convert("L")
    return sum(v * n for v, n in enumerate(diff.histogram()))


def test_every_text_entrance_and_exit_takes_a_unit() -> None:
    lacking = [n for n in NAMES if "unit" not in ACTIONS[n].params["properties"]]
    assert {n.rsplit("-", 1)[0] for n in lacking} <= WHOLE
    assert len(UNITS) >= 20


@pytest.mark.parametrize("unit", ["word", "line", "letter"])
@pytest.mark.parametrize("name", UNITS)
def test_unit_word_order_and_final_frame(session: Session, name: str, unit: str) -> None:
    _load(session, {"action": name, "unit": unit})
    enter = name.endswith("-in")
    still = _frame(session, 3 if enter else 0.5)
    gone = _frame(session, 0.5 if enter else 3)
    assert _ink(gone) is None
    amounts = [_amount(_frame(session, t)) for t in (1.15, 1.5, 1.85)]
    assert len(set(amounts)) == 3 and _amount(still) > 0
    near = _frame(session, 1.9999 if enter else 1.0001)  # no jump to or from the still text
    diff = ImageChops.difference(near, still).convert("L").point(lambda v: 255 if v > 60 else 0)
    # a lone letter falls on whole px, as in every letter effect, and `scramble` and `pixelate`
    # show something else up to their very end
    rough = unit == "letter" or name.startswith(("scramble", "pixelate"))
    limit = 7500 if rough else 600 if name.startswith("explode") else 120
    assert diff.histogram()[255] < limit


@pytest.mark.parametrize(
    ("unit", "expected"),
    [
        ("word", ["One", "two", "three", "four,", "five", "six"]),
        ("line", ["One two three", "four, five six"]),
    ],
)
def test_units_are_whole_words_and_lines(session: Session, unit: str, expected: list[str]) -> None:
    _load(session, {"action": "wipe-out", "unit": unit})
    session.seek(1.001)
    assert session.page.evaluate(GROUPS) == expected
    _load(session, {"action": "wipe-out", "unit": unit}, words={"four": {"color": "accent"}})
    session.seek(1.001)
    assert session.page.evaluate(GROUPS) == expected  # a coloured word keeps its comma


def _far(a: Image.Image, b: Image.Image) -> int:
    diff = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 60 else 0)
    return diff.histogram()[255]


@pytest.mark.parametrize(
    "edge", [{"soft": 0.5}, {"angle": 30}, {"from": "radial", "soft": 0.4}, {"from": "right"}]
)
@pytest.mark.parametrize("name", ["wipe-in", "wipe-out"])
def test_every_edge_of_a_wipe_uncovers_the_units(
    session: Session, name: str, edge: dict[str, Any]
) -> None:
    _load(session, {"action": name, "unit": "line", **edge})
    still = _frame(session, 3 if name == "wipe-in" else 0.5)
    assert _far(_frame(session, 1.9999 if name == "wipe-in" else 1.0001), still) < 120
    assert 0.05 < _amount(_frame(session, 1.5)) / _amount(still) < 0.95


@pytest.mark.parametrize(
    "look",
    [{}, {"spacing": 5}, {"words": {"עולם": {"color": "accent"}}}, {"shadow": True}],
)
@pytest.mark.parametrize("unit", ["letter", "word", "line"])
@pytest.mark.parametrize("action", ["slide-out", "fade-out"])
@pytest.mark.parametrize(
    "text",
    [
        "מהדורה 12: שלום עולם (abc)",
        "שלום (עולם) [א] {ב} «ג»",
        "שלום ( עולם ) טוב, 3-5!",
        "مرحبا عالم! هنا (עולם)",
        "New: שלום עולם!",
        "ראשון (שני),\nשלישי!",
    ],
)
def test_right_to_left_text_does_not_jump(
    session: Session, text: str, action: str, unit: str, look: dict[str, Any]
) -> None:
    if "words" in look and "עולם" not in text:
        pytest.skip("no such word")
    _load(session, {"action": action, "unit": unit}, text=text, at=[200, 80], **look)
    # the edges of letters only; a bracket turned round is over 700
    assert _far(_frame(session, 1.0001), _frame(session, 0.5)) < 200


def test_text_comes_back_after_an_exit_that_does_not_fade(session: Session) -> None:
    gone = {"at": 1, "action": "scale-out", "from": 0.5, "fade": False, "unit": "word", "dur": 1}
    board = _board(gone)
    tl = board["scenes"][0]["canvas"]["timeline"]
    tl.append({"at": 2.5, "target": "x", "action": "fade-in", "unit": "word", "dur": 1})
    timeline.load(session, resolve(board, Path(".")).board)
    assert _ink(_frame(session, 2.2)) is None
    assert _frame(session, 3.8).tobytes() == _frame(session, 0.5).tobytes()


@pytest.mark.parametrize("second", [{"action": "wipe-in", "unit": "line"}, {"action": "glitch"}])
def test_two_unit_actions_at_once_are_an_error(second: dict[str, Any]) -> None:
    board = _board({"action": "slide-in", "unit": "word"})
    tl = board["scenes"][0]["canvas"]["timeline"]
    tl.append({"at": 1.2, "target": "x", "dur": 1, **second})
    assert [f.code for f in canvas_checks(board)] == ["E-TIMELINE"]


def test_wrapped_lines_are_units(session: Session) -> None:
    _load(
        session, {"action": "wipe-out", "unit": "line"}, text="aaa bbb ccc", at=[60, 40, 150, 300]
    )
    session.seek(1.001)
    assert session.page.evaluate(GROUPS) == ["aaa", "bbb", "ccc"]


def test_words_without_spaces_are_units(session: Session) -> None:
    _load(session, {"action": "wipe-out", "unit": "word"}, text="今日は動画を作る。AI video")
    session.seek(1.001)
    units = session.page.evaluate(GROUPS)
    assert "".join(units) == "今日は動画を作る。AIvideo"
    assert "動画" in " ".join(units) and len(units) >= 5 and units[-2:] == ["AI", "video"]
    _load(session, {"action": "wipe-out", "unit": "word"}, text="สวัสดีชาวโลก")
    session.seek(1.001)
    assert len(session.page.evaluate(GROUPS)) >= 2


@pytest.mark.parametrize("name", ["slide-in", "slide-out"])
def test_first_unit_goes_first(session: Session, name: str) -> None:
    _load(session, {"action": name, "unit": "word", "from": "left"}, text="One two three")
    left = _ink(_frame(session, 1.4))
    whole = _ink(_frame(session, 3 if name == "slide-in" else 0.5))
    assert left and whole
    if name == "slide-in":
        assert left[2] < whole[2] - 60
    else:
        assert left[0] > whole[0] + 20


def test_unit_keeps_the_look_and_the_settings_of_the_action(session: Session) -> None:
    look = {"spacing": 6, "outline": {"width": 4, "color": "#d02050"}, "shadow": True}
    entry = {"action": "scale-out", "unit": "word", "from": 0, "origin": "bottom", "fade": False}
    _load(session, entry, **look)
    diff = ImageChops.difference(_frame(session, 0.9), _frame(session, 1.0001)).convert("L")
    assert diff.point(lambda v: 255 if v > 60 else 0).histogram()[255] < 60
    _load(session, {**entry, "dur": 2}, text="One")
    before, half = _ink(_frame(session, 0.5)), _ink(_frame(session, 2.2))
    assert before and half and half[1] > before[1] + 5 and half[2] < before[2]


def test_frames_do_not_depend_on_seek_order(session: Session) -> None:
    _load(session, {"action": "wipe-in", "unit": "word", "soft": 0.5})
    ahead = [_frame(session, t).tobytes() for t in (0.5, 1.3, 1.6, 2.5)]
    assert ahead == [_frame(session, t).tobytes() for t in (2.5, 1.6, 1.3, 0.5)][::-1]


def test_unit_needs_a_text() -> None:
    board = _board({"action": "fade-in", "unit": "word"})
    board["scenes"][0]["canvas"]["elements"][0] = {"id": "x", "type": "card", "title": "T"}
    found = canvas_checks(board)
    assert [(f.code, f.pointer.rsplit("/", 1)[-1]) for f in found] == [("E-ACTION", "unit")]

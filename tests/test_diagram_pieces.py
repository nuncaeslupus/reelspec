"""A `diagram` moved piece by piece (`elements_diagram`, `runtime/elements/diagram.js`):
`<id>#<piece>` as the target of any action, `enter`, `hand` and `colors`.

Gate: `kinds_revealed_by_piece >= 49` of drawspec's 50.
"""

from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.elements_diagram import REST
from reelspec.resolve import resolve
from reelspec.runtime import Session

drawspec = pytest.importorskip("drawspec")
from drawspec.examples import EXAMPLES  # noqa: E402

SIZE = (960, 600)
BOX = [40, 40, 880, 520]
CYCLE = {
    "kind": "cycle",
    "nodes": [{"id": "a", "text": "Plan"}, {"id": "b", "text": "Do"}, {"id": "c", "text": "See"}],
    "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}, {"from": "c", "to": "a"}],
}


def _board(tl: list[Any] | None = None, **diagram: Any) -> dict[str, Any]:
    el = {"id": "d", "type": "diagram", "at": BOX, "spec": CYCLE, **diagram}
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [el], "timeline": tl or []}
    scenes = [{"canvas": canvas, "dur": 6}]
    return {"version": 1, "title": "pieces", "theme": {"ink": "#101010"}, "scenes": scenes}


def _resolved(tl: list[Any] | None = None, **diagram: Any) -> dict[str, Any]:
    out = resolve(_board(tl, **diagram), Path("."))
    found = out.findings if not out.ok else static_checks(out.board)
    assert [(f.pointer, f.message) for f in found if f.severity == "error"] == []
    board: dict[str, Any] = out.board
    return board


def _codes(tl: list[Any] | None = None, **diagram: Any) -> list[tuple[str, str]]:
    out = resolve(_board(tl, **diagram), Path("."))
    found = out.findings if not out.ok else static_checks(out.board)
    return [(f.code, f.pointer) for f in found if f.severity == "error"]


def _diagram(board: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = board["scenes"][0]["canvas"]["elements"][0]
    return found


def _frame(session: Session, t: float) -> Image.Image:
    session.seek(t)
    return Image.open(BytesIO(session.page.screenshot())).convert("L")


def _far(a: Image.Image, b: Image.Image, by: int = 48) -> int:
    """How many pixels of the two frames differ by more than `by` levels."""
    return sum(ImageChops.difference(a, b).histogram()[by:])


def _ink(frame: Image.Image) -> int:
    return sum(frame.histogram()[:200])


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _spec(kind: str) -> dict[str, Any]:
    return {k: v for k, v in EXAMPLES[kind].items() if k != "$schema"}


def test_every_kind_reveals_by_piece() -> None:
    named = []
    for kind in EXAMPLES:
        el = _diagram(_resolved(spec=_spec(kind), reveal="steps"))
        assert sorted(p for step in el["_steps"] for p in step) == sorted(el["_parts"]), kind
        if set(el["_parts"]) - {REST}:
            named.append(kind)
    assert len(named) >= 49


@pytest.mark.parametrize("kind", EXAMPLES)
def test_every_kind_is_one_drawing_cut_or_whole(session: Session, kind: str) -> None:
    spec = _spec(kind)
    whole = _resolved(spec=spec)
    timeline.load(session, whole)
    want = _frame(session, 5)
    assert _ink(want) > 200
    pieces = [f"d#{p}" for p in _diagram(whole)["_parts"]]
    pulse = {"target": pieces, "action": "pulse", "at": 3, "dur": 0.5}
    for more in ({"enter": "draw"}, {"enter": "grow"}):
        timeline.load(session, _resolved([pulse], spec=spec, reveal="nodes", dur=2, **more))
        assert _ink(_frame(session, 0)) < 0.02 * _ink(want) + 20
        half = [_ink(_frame(session, t)) for t in (0.6, 1.2, 1.8)]
        assert half == sorted(half) and half[0] < _ink(want), more
        assert _far(_frame(session, 5), want) < 0.02 * _ink(want) + 20, more


def test_pieces_stay_in_place_in_a_container(session: Session) -> None:
    pulse = {"target": "d#b", "action": "pulse", "at": 3, "dur": 0.5}
    frames = []
    for tl in ([], [pulse]):
        board = _board(tl)
        el = board["scenes"][0]["canvas"]["elements"][0]
        el.pop("at")
        stack = {"id": "s", "type": "stack", "at": [40, 40, 600, 500], "items": [el]}
        board["scenes"][0]["canvas"]["elements"] = [stack]
        out = resolve(board, Path("."))
        assert out.ok, out.findings
        timeline.load(session, out.board)
        frames.append(_frame(session, 5))
    assert _ink(frames[0]) > 200
    assert _far(frames[0], frames[1]) < 20


@pytest.mark.parametrize("enter", ["fade", "draw", "grow"])
def test_reveal_is_the_same_whatever_was_shown_before(session: Session, enter: str) -> None:
    timeline.load(session, _resolved(enter=enter, reveal="steps", dur=3))
    first = {t: _frame(session, t) for t in (0.4, 1.1, 2.6, 5)}
    for t in (5, 0.4, 2.6, 1.1):
        assert _far(_frame(session, t), first[t], by=1) == 0


def _box(session: Session, piece: str) -> list[float]:
    js = (
        '(id) => { const r = document.querySelector(`[data-el="${id}"] [data-cut]`)'
        ".getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }"
    )
    found: list[float] = session.page.evaluate(js, f"d#{piece}")
    return found


def test_a_piece_moves_alone_about_its_own_centre(session: Session) -> None:
    move = {"target": "d#b", "action": "animate", "at": 1, "dur": 1, "to": {"scale": 2}}
    timeline.load(session, _resolved([move]))
    session.seek(0.9)
    x, y, w, h = _box(session, "b")
    before = _frame(session, 0.9)
    session.seek(3)
    x2, y2, w2, h2 = _box(session, "b")
    assert w2 == pytest.approx(2 * w, rel=0.02) and h2 == pytest.approx(2 * h, rel=0.02)
    assert (x2 + w2 / 2, y2 + h2 / 2) == pytest.approx((x + w / 2, y + h / 2), abs=1)
    left = (0, 0, int(x - w), SIZE[1])
    assert _far(before.crop(left), _frame(session, 3).crop(left)) == 0


def test_a_piece_with_an_entrance_of_its_own_waits_for_it(session: Session) -> None:
    enter = {"target": "d#b", "action": "draw", "at": 3, "dur": 1}
    board = _resolved([enter], reveal="nodes", dur=1)
    assert all("b" not in step for step in _diagram(board)["_steps"])
    timeline.load(session, board)
    late, whole = _frame(session, 2.9), _frame(session, 5)
    x, y, w, h = _box(session, "b")
    area = (int(x - 2), int(y - 2), int(x + w + 2), int(y + h + 2))
    assert _ink(late.crop(area)) < 0.1 * _ink(whole.crop(area))


def test_piece_takes_a_colour_still_and_moving(session: Session) -> None:
    tint = {"target": "d#b", "action": "animate", "at": 1, "dur": 1, "to": {"stroke": "#ff0000"}}
    for hand in (False, True, 7):
        timeline.load(session, _resolved([tint], colors={"a": "#0000ff"}, hand=hand))
        session.seek(3)
        strokes = session.page.evaluate(
            '(ids) => ids.map((id) => [...document.querySelectorAll(`[data-id="${id}"] '
            ":is(path, rect, ellipse, polygon)[stroke]:not([stroke=none])`)]"
            ".map((n) => getComputedStyle(n).stroke))",
            ["a", "b"],
        )
        assert {c for c in strokes[0]} == {"rgb(0, 0, 255)"}, hand
        assert {c.replace(", 1)", ")").replace("rgba", "rgb") for c in strokes[1]} == {
            "rgb(255, 0, 0)"
        }, hand


def test_piece_line_grows_thicker(session: Session) -> None:
    wide = {"target": "d#b", "action": "animate", "at": 1, "dur": 1, "to": {"width": 12}}
    timeline.load(session, _resolved([wide]))
    inks = [_ink(_frame(session, t)) for t in (0.9, 1.5, 3)]
    assert inks[0] < inks[1] < inks[2]


def test_hand_is_steady_and_a_number_is_another_one(session: Session) -> None:
    drawn = [_diagram(_resolved(hand=h))["_svg"] for h in (True, True, 5, False)]
    assert drawn[0] == drawn[1]
    assert len(set(drawn)) == 3
    assert drawn[3] == _diagram(_resolved())["_svg"]


def test_unknown_shape_animates_from_outline(session: Session) -> None:
    """A shape reelspec has no code for (an SVG `line` and an odd `path`) is traced and grown."""
    odd = '<g data-id="new"><path d="M10 10 L200 10 L105 160 Z" fill="none" stroke="currentColor"'
    odd += ' stroke-width="4"/><line x1="10" y1="180" x2="200" y2="180" stroke="currentColor"'
    odd += ' stroke-width="4"/></g></svg>'
    for enter in ("draw", "grow"):
        board = _resolved(enter=enter, dur=2)
        el = _diagram(board)
        el["_svg"] = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 190">' + odd
        el["_steps"] = [["new"]]
        timeline.load(session, board)
        inks = [_ink(_frame(session, t)) for t in (0, 0.7, 1.4, 5)]
        assert inks[0] == 0
        assert inks[0] < inks[1] < inks[2] < inks[3], enter


def test_connector_follows_a_piece_that_moves(session: Session) -> None:
    move = {"target": "d#b", "action": "animate", "at": 1, "dur": 1, "to": {"at": [500, 460]}}
    board = _board([move])
    line = {"id": "k", "type": "connector", "from": "note", "to": "d#b"}
    note = {"id": "note", "type": "text", "text": "Here", "at": [60, 60], "size": 24}
    board["scenes"][0]["canvas"]["elements"] += [note, line]
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    ends = []
    for t in (0.9, 3):
        session.seek(t)
        ends.append(
            session.page.evaluate(
                "() => { const r = document.querySelector('[data-el=k] path')"
                ".getBoundingClientRect(); return r.bottom; }"
            )
        )
    assert ends[1] - ends[0] > 40


@pytest.mark.parametrize(
    ("tl", "field", "code", "pointer"),
    [
        ([{"target": "d#zz", "action": "pulse", "at": 1}], {}, "E-TARGET", "timeline/0/target"),
        ([{"target": "d#a", "action": "typewriter", "at": 1}], {}, "E-ACTION", "timeline/0/action"),
        (
            [{"target": "d#a", "action": "animate", "at": 1, "to": {"size": [9, 9]}}],
            {},
            "E-ACTION",
            "timeline/0/to/size",
        ),
        ([], {"colors": {"zz": "accent"}}, "E-DIAGRAM", "elements/0/colors/zz"),
    ],
)
def test_piece_that_is_none_is_an_error(
    tl: list[Any], field: dict[str, Any], code: str, pointer: str
) -> None:
    assert (code, f"/scenes/0/canvas/{pointer}") in _codes(tl, **field)


def _shown(session: Session, tl: list[Any], at: float, scene: Any = None, **el: Any) -> Image.Image:
    board = _board(tl, **el)
    board["scenes"][0] |= scene or {}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    return _frame(session, at)


def test_a_piece_turns_about_its_centre_when_the_page_is_laid_out_twice(session: Session) -> None:
    grow = {"target": "d#b", "action": "animate", "to": {"scale": 1.5}, "at": 1, "dur": 0.5}
    turn = {"target": "d", "action": "animate", "to": {"rotate": 30}, "at": 1, "dur": 0.5}
    for tl in ([grow], [grow, turn]):
        once = _shown(session, tl, 4)
        assert _far(once, _shown(session, tl, 4, {"fit": "shrink"})) < 20


def test_a_diagrams_colour_reaches_a_piece_that_moves(session: Session) -> None:
    red = {"target": "d", "action": "animate", "to": {"stroke": "#ff0000"}, "at": 1, "dur": 0.5}
    pulse = {"target": "d#b", "action": "pulse", "at": 2, "dur": 0.5}
    plain, whole = _shown(session, [], 4), _shown(session, [red], 4)
    assert _far(plain, whole) > 200
    assert _far(whole, _shown(session, [red, pulse], 4)) < 20


def test_a_piece_is_never_written_by_hand() -> None:
    board = _board([])
    board["scenes"][0]["canvas"]["elements"].append(
        {"id": "z", "type": "diagram-piece", "of": "d", "part": "b"}
    )
    found = resolve(board, Path(".")).findings
    assert [f.code for f in found if "is not written" in f.message] == ["E-DIAGRAM"]


def test_an_older_drawspec_says_what_it_lacks(monkeypatch: pytest.MonkeyPatch) -> None:
    import drawspec

    monkeypatch.delattr(drawspec, "scene_document")
    assert resolve(_board([]), Path(".")).ok
    for el in ({"hand": True}, {"hand": 0}, {"enter": "grow"}):
        found = resolve(_board([], **el), Path(".")).findings
        assert any("needs drawspec >= 0.8.0" in f.message for f in found), found


def test_a_diagram_that_says_nothing_of_how_it_shows_keeps_its_first_frames() -> None:
    pie = {"kind": "pie", "parts": [{"text": "A", "amount": 2}, {"text": "B", "amount": 1}]}
    steps = {}
    for how in ({}, {"reveal": "nodes"}):
        board = _board([])
        el = board["scenes"][0]["canvas"]["elements"][0]
        el.pop("reveal", None)
        el |= {"spec": pie, **how}
        out = resolve(board, Path("."))
        done = out.board["scenes"][0]["canvas"]["elements"][0]
        steps[bool(how)] = done["_steps"]
    assert steps[False] == [[]]
    assert len(steps[True]) == 2


def test_a_venns_shared_region_still_fades_in_with_its_sets() -> None:
    board = _board([])
    el = board["scenes"][0]["canvas"]["elements"][0]
    el.pop("reveal", None)
    el["spec"] = EXAMPLES["venn"]
    done = resolve(board, Path(".")).board["scenes"][0]["canvas"]["elements"][0]
    assert done["_steps"] == [["a", "b", "a+b"]]


def test_a_fill_pattern_is_no_piece() -> None:
    assert _diagram(_resolved(spec=EXAMPLES["pie"]))["_parts"][0] == "part:0"

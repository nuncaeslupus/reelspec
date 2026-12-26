"""A `diagram` moved piece by piece (`elements_diagram`, `runtime/elements/diagram.js`):
`<id>#<piece>` as the target of any action, `enter`, `hand` and `colors`.

Gate: `kinds_revealed_by_piece >= 49` of drawspec's 50.
"""

from collections.abc import Iterator
from copy import deepcopy
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from statistics import median
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.elements_diagram import REST, arrow_lines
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


def _shown(
    session: Session, tl: list[Any], when: float, scene: Any = None, **el: Any
) -> Image.Image:
    board = _board(tl, **el)
    board["scenes"][0] |= scene or {}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    return _frame(session, when)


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


# --- `become`: a diagram that turns into another -------------------------------------------

LONGER = {
    "kind": "flow",
    "nodes": [{"id": i, "text": w} for i, w in (("a", "Plan"), ("t", "Try"), ("b", "Do"))],
    "edges": [{"from": "a", "to": "t"}, {"from": "t", "to": "b"}],
}


def _turn(spec: Any, at: float = 1, **more: Any) -> dict[str, Any]:
    return {"at": at, "target": "d", "action": "become", "spec": spec, "dur": 1, **more}


def _boxes(session: Session, t: float) -> dict[str, list[float]]:
    """Where each piece that shows is at t: its middle, by name."""
    session.seek(t)
    found: dict[str, list[float]] = session.page.evaluate("""() => {
      const out = {};
      for (const g of document.querySelectorAll('[data-el=d] [data-id]')) {
        if (getComputedStyle(g).visibility === 'hidden') continue;
        const r = g.getBoundingClientRect();
        out[g.dataset.id] = [r.x + r.width / 2, r.y + r.height / 2];
      }
      return out;
    }""")
    return found


def test_diagram_change_moves_matching_ids(session: Session) -> None:
    timeline.load(session, _resolved([_turn(LONGER)], dur=0.5))
    was, mid, now = (_boxes(session, t) for t in (0.9, 1.5, 3))
    assert {"a", "b"} <= was.keys() & mid.keys() & now.keys()
    for piece in ("a", "b"):
        for x in (0, 1):
            assert abs(mid[piece][x] - (was[piece][x] + now[piece][x]) / 2) < 3, piece
    assert "c" in was and "c" not in now
    assert "t" not in was and "t" in now


def test_no_piece_jumps_on_its_way(session: Session) -> None:
    timeline.load(session, _resolved([_turn(LONGER, ease="linear")], dur=0.5))
    seen = [_boxes(session, 0.96 + k / 25) for k in range(29)]
    whole = [seen[0], seen[-1]]
    jumps = [
        piece
        for one, two in zip(seen, seen[1:], strict=False)
        for piece in ("a", "b")
        for x in (0, 1)
        if abs(one[piece][x] - two[piece][x])
        > 1 + 0.06 * abs(whole[0][piece][x] - whole[1][piece][x])
    ]
    print(f"pieces_that_jump = {len(jumps)}")
    assert jumps == []


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_every_kind_turns_into_another_and_ends_as_drawn(session: Session, kind: str) -> None:
    names = sorted(EXAMPLES)
    other = EXAMPLES[names[(names.index(kind) + 1) % len(names)]]
    timeline.load(session, _resolved([], spec=EXAMPLES[kind], dur=0.5))
    first = _frame(session, 0.9)
    timeline.load(session, _resolved([], spec=other, dur=0.5))
    second = _frame(session, 4)
    timeline.load(session, _resolved([_turn(other)], spec=EXAMPLES[kind], dur=0.5))
    mid = _frame(session, 1.5)
    assert _far(second, _frame(session, 4), 96) < 0.02 * _ink(second) + 20
    assert _far(first, _frame(session, 0.9), 96) < 0.02 * _ink(first) + 20
    assert _far(mid, _frame(session, 1.5), 1) == 0  # the same frame, however it is reached


def test_pieces_keep_their_colour_and_new_ones_can_be_moved(session: Session) -> None:
    red = {"target": "d#a", "action": "animate", "to": {"stroke": "#ff0000", "width": 9}}
    tl = [
        red | {"at": 0.6, "dur": 0.2},
        _turn(LONGER),
        {"target": "d#t", "action": "pop-in", "at": 3},
    ]
    timeline.load(session, _resolved(tl, dur=0.5))
    ask = (
        "() => [...document.querySelectorAll('[data-id=%s] rect')].map((n) => getComputedStyle(n))"
    )
    session.seek(4)
    got = session.page.evaluate(ask % "a" + ".map((c) => [c.stroke, c.visibility])")
    assert ["rgb(255, 0, 0)", "visible"] in got
    before, after = _frame(session, 2.9), _frame(session, 4)
    assert _far(before, after) > 200  # `t` waits for its own entrance
    back = _frame(session, 2.9)
    assert _far(before, back, 1) == 0


def test_the_camera_finds_a_piece_where_it_is_by_then(session: Session) -> None:
    zoom = {"target": "camera", "action": "zoom-to", "to": "d#b", "scale": 2, "dur": 0.5}
    timeline.load(session, _resolved([_turn(LONGER), zoom | {"at": 3}], dur=0.5))
    x, y = _boxes(session, 5)["b"]
    assert abs(x - SIZE[0] / 2) < 6 and abs(y - SIZE[1] / 2) < 6


def test_what_a_become_cannot_do_is_an_error() -> None:
    at = "/scenes/0/canvas/timeline/0"
    assert _codes([_turn(LONGER, at=0.2)], dur=0.5) == [("E-DIAGRAM", f"{at}/at")]
    assert _codes([{"at": 1, "target": "d", "action": "become"}]) == [("E-DIAGRAM", at)]
    assert _codes([_turn({"kind": "nope"})], dur=0.5) == [("E-DIAGRAM", f"{at}/spec/kind")]
    assert _codes([_turn(LONGER)], dur=0.5, colors={"t": "accent"}) == []


def test_one_become_turns_several_diagrams(session: Session) -> None:
    alone, board = _board([_turn(LONGER)], dur=0.5), _board([_turn(LONGER)], dur=0.5)
    canvas = board["scenes"][0]["canvas"]
    canvas["elements"].append(canvas["elements"][0] | {"id": "e"})
    canvas["timeline"][0]["target"] = ["d", "e"]
    frames = []
    for b in (alone, board):
        out = resolve(b, Path("."))
        assert out.ok, out.findings
        timeline.load(session, out.board)
        frames.append(_frame(session, 4))
    assert _far(frames[0], frames[1], 96) < 20


def test_a_become_keeps_its_place_in_containers_and_a_second_layout(session: Session) -> None:
    whole = _shown(session, [], 4, spec=LONGER, dur=0.5)
    pulse = {"target": "d#a", "action": "pulse", "at": 2.5, "dur": 0.4}
    got = _shown(session, [_turn(LONGER), pulse], 4, {"fit": "shrink"}, dur=0.5)
    assert _far(whole, got) < 20


def _middle(session: Session, t: float, piece: str, of: str = "d") -> tuple[float, float]:
    session.seek(t)
    ask = """(q) => [...document.querySelectorAll(q)].map((g) => [getComputedStyle(g).visibility,
      g.getBoundingClientRect()]).filter(([v]) => v !== 'hidden').map(([, r]) =>
      [r.x + r.width / 2, r.y + r.height / 2]).pop()"""
    x, y = session.page.evaluate(ask, f"[data-el={of}] [data-id='{piece}']")
    return x, y


@pytest.mark.parametrize("move", [True, False])
def test_follow_keeps_to_a_piece_through_the_turn(session: Session, move: bool) -> None:
    follow = {"target": "camera", "action": "follow", "to": "d#b", "scale": 2, "at": 0.5}
    moves = [{"target": "d#b", "action": "pulse", "at": 2.5, "dur": 0.4}] if move else []
    timeline.load(session, _resolved([follow | {"dur": 0.3}, _turn(LONGER), *moves], dur=0.5))
    for t in (0.95, 1.5, 4):
        x, y = _middle(session, t, "b")
        assert abs(x - SIZE[0] / 2) < 8 and abs(y - SIZE[1] / 2) < 8, t


def test_each_diagram_of_a_staggered_turn_has_its_own_time(session: Session) -> None:
    zoom = {"target": "camera", "action": "zoom-to", "to": "e#b", "scale": 2, "at": 1.6}
    board = _board([_turn(LONGER, target=["d", "e"], stagger=2), zoom | {"dur": 0.5}], dur=0.5)
    canvas = board["scenes"][0]["canvas"]
    canvas["elements"].append(canvas["elements"][0] | {"id": "e"})
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    x, y = _middle(session, 2.5, "b", "e")
    assert abs(x - SIZE[0] / 2) < 8 and abs(y - SIZE[1] / 2) < 8


def test_drawings_without_a_box_stay_as_large_as_by_themselves(session: Session) -> None:
    pulse = {"target": "d#a", "action": "pulse", "at": 2.5, "dur": 0.4}
    wide = EXAMPLES["timeline"]
    first = _shown(session, [], 0.9, spec=wide, dur=0.5, at=[40, 20])
    last = _shown(session, [], 4, spec=LONGER, dur=0.5, at=[40, 20])
    turned = _shown(session, [_turn(LONGER), pulse], 0.9, spec=wide, dur=0.5, at=[40, 20])
    assert _far(first, turned) < 20
    assert _far(last, _frame(session, 4)) < 20


def test_a_piece_moved_after_a_turn_goes_where_it_is_told(session: Session) -> None:
    to = {"target": "d#b", "action": "animate", "to": {"at": [100, 100]}, "at": 2.5, "dur": 0.5}
    timeline.load(session, _resolved([_turn(LONGER), to], dur=0.5))
    session.seek(4)
    ask = """() => [...document.querySelectorAll("[data-el=d] [data-piece]")].map((n) =>
      [getComputedStyle(n.querySelector('g')).visibility, n.getBoundingClientRect()])
      .filter(([v]) => v !== 'hidden').map(([, r]) => [r.x, r.y])"""
    places = session.page.evaluate(ask)
    assert places
    for x, y in places:
        assert abs(x - 100) < 6 and abs(y - 100) < 6


def test_a_become_happens_once() -> None:
    at = "/scenes/0/canvas/timeline/0/repeat"
    assert [p for _, p in _codes([_turn(LONGER, repeat=2)], dur=0.5)] == [at]


@pytest.mark.parametrize("turn", [True, False])
def test_follow_finds_a_piece_of_a_diagram_that_moves(session: Session, turn: bool) -> None:
    to = {"at": [300, 40], "scale": 0.6, "rotate": 20}
    tl = [
        {"target": "d", "action": "animate", "to": to, "at": 0.6, "dur": 1},
        {"target": "d#b", "action": "animate", "to": {"at": [500, 300]}, "at": 0.6, "dur": 1},
        {"target": "camera", "action": "follow", "to": "d#b", "scale": 2, "at": 1, "dur": 0.4},
        *([_turn(LONGER, at=2)] if turn else []),
    ]
    timeline.load(session, _resolved(tl, dur=0.5))
    for t in (1.5, 2.5, 4):
        x, y = _middle(session, t, "b")
        assert abs(x - SIZE[0] / 2) < 8 and abs(y - SIZE[1] / 2) < 8, t


def test_a_become_names_each_diagram_once_by_its_id() -> None:
    at = "/scenes/0/canvas/timeline/0/target"
    assert _codes([_turn(LONGER, target=["d", "d"])], dur=0.5) == [("E-DIAGRAM", at)]
    el = {"type": "diagram", "at": BOX, "spec": CYCLE, "dur": 0.5}
    tl = [_turn(LONGER, target="/overlays/elements/0")]
    scene = {"title": {"text": "T"}, "overlays": {"elements": [el], "timeline": tl}, "dur": 5}
    found = resolve({"version": 1, "title": "t", "scenes": [scene]}, Path(".")).findings
    assert ("E-DIAGRAM", "/scenes/0/overlays/timeline/0/target") in [
        (f.code, f.pointer) for f in found
    ]


@pytest.mark.parametrize("to", [{"rotate": 90}, {"scale": 1.6}, {"scale": 0.5, "at": [300, 300]}])
def test_a_scaled_or_turned_piece_does_not_jump_as_its_diagram_turns(
    session: Session, to: Any
) -> None:
    moved = {"target": "d#b", "action": "animate", "to": to, "at": 0.6, "dur": 0.3}
    follow = {"target": "camera", "action": "follow", "to": "d#b", "scale": 1.5, "at": 1}
    turn = _turn(LONGER, at=2, ease="linear")
    timeline.load(session, _resolved([moved, turn], dur=0.5))
    path = [_middle(session, 1.96 + k / 25, "b") for k in range(29)]
    whole = [abs(path[0][x] - path[-1][x]) for x in (0, 1)]
    for one, two in zip(path, path[1:], strict=False):
        assert all(abs(one[x] - two[x]) < 3 + 0.06 * whole[x] for x in (0, 1))
    timeline.load(session, _resolved([moved, turn, follow | {"dur": 0.3}], dur=0.5))
    for t in (1.9, 2.0, 2.5, 4):
        x, y = _middle(session, t, "b")
        assert abs(x - SIZE[0] / 2) < 8 and abs(y - SIZE[1] / 2) < 8, t


@pytest.mark.parametrize("to", [{"rotate": 90}, {"scale": 1.6}])
def test_changed_words_stay_on_a_scaled_or_turned_piece(session: Session, to: Any) -> None:
    moved = {"target": "d#b", "action": "animate", "to": to, "at": 0.5, "dur": 0.3}
    renamed: Any = deepcopy(LONGER)
    renamed["nodes"][2]["text"] = "Go"  # as wide as the old word, so both keep one middle
    timeline.load(session, _resolved([moved, _turn(renamed, at=2, ease="linear")], dur=0.5))
    ask = """() => {
      const mid = (n) => {
        const r = n.getBoundingClientRect();
        return [r.x + r.width / 2, r.y + r.height / 2]; };
      const all = (q) => [...document.querySelectorAll('[data-el=d] [data-id=b] ' + q)]
        .filter((n) => getComputedStyle(n).visibility !== 'hidden');
      return [mid(all(':is(rect, path, polygon)').at(-1)), ...all('text').map(mid)];
    }"""
    for t in (2.1, 2.25, 2.45, 2.7):
        session.seek(t)
        box, *words = session.page.evaluate(ask)
        assert words
        for x, y in words:
            assert abs(x - box[0]) < 14 and abs(y - box[1]) < 14, (t, box, words)


@pytest.mark.parametrize("side", ["left", "right", "top", "bottom"])
def test_a_piece_turned_about_a_side_does_not_jump(session: Session, side: str) -> None:
    moved = {"target": "d#b", "action": "animate", "to": {"rotate": 90}, "origin": side}
    turn = _turn(LONGER, at=2, ease="linear")
    timeline.load(session, _resolved([moved | {"at": 0.5, "dur": 0.3}, turn], dur=0.5))
    for t in (2, 3):
        (x, y), (u, v) = (_middle(session, t + d, "b") for d in (-0.001, 0.001))
        assert abs(x - u) < 3 and abs(y - v) < 3, (t, x, y, u, v)


@pytest.mark.parametrize(
    "more", [{}, {"weight": "bold"}, {"hand": True}, {"at": [60, 40, 300, 500]}]
)
def test_an_element_travels_along_an_arrow(session: Session, more: dict[str, Any]) -> None:
    dot = {"id": "dot", "type": "shape", "kind": "ellipse", "fill": "#c00", "at": [0, 0, 20, 20]}
    board = _board(
        [
            {"at": 0, "target": "dot", "action": "along", "path": "d#a->b", "dur": 1},
            {"at": 0, "target": "d", "action": "animate", "to": {"at": [100, 90]}, "dur": 0.2},
            {"at": 3, "target": "d#a->b", "action": "pulse"},
        ],
        **more,
    )
    board["scenes"][0]["canvas"]["elements"].append(dot)
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    ask = """(s) => {
      const line = document.querySelector('[data-el=d] [data-id="a->b"] path[fill=none]');
      const at = line.getPointAtLength(line.getTotalLength() * s);
      const q = at.matrixTransform(line.getScreenCTM());
      const r = document.querySelector('[data-el=dot]').getBoundingClientRect();
      return Math.hypot(q.x - r.x - r.width / 2, q.y - r.y - r.height / 2);
    }"""
    for t in (0.3, 0.6, 0.9):
        session.seek(t)
        assert session.page.evaluate(ask, t) < 1.5, t


def test_only_an_arrow_drawn_as_a_line_is_a_path() -> None:
    def codes(spec: Any, path: str) -> list[str]:
        go = {"at": 0, "target": "dot", "action": "along", "path": path}
        board = _board([go], spec=spec)
        board["scenes"][0]["canvas"]["elements"].append({"id": "dot", "type": "text", "text": "o"})
        out = resolve(board, Path("."))
        return [f.code for f in static_checks(out.board) if f.pointer.endswith("/path")]

    assert codes(CYCLE, "d#a->b") == []
    band = {
        "kind": "sankey",
        "unit": "MW",
        "nodes": [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}],
        "flows": [{"from": "a", "to": "b", "amount": 2}],
    }
    assert codes(CYCLE, "d#a") == codes(CYCLE, "d#a->z") == codes(band, "d#a->b") == ["E-TARGET"]


def _walk(
    session: Session, path: str, elements: list[Any], n: int = 25
) -> list[tuple[float, float]]:
    """Where a dot is at `n` even steps of its way `along` `path`."""
    dot = {"id": "dot", "type": "shape", "kind": "ellipse", "fill": "#c00", "at": [0, 0, 20, 20]}
    go = {"at": 0, "target": "dot", "action": "along", "path": path, "dur": 1, "ease": "linear"}
    board = _board([go])
    board["scenes"][0]["canvas"]["elements"] = [*elements, dot]
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    ask = """() => { const r = document.querySelector('[data-el=dot]').getBoundingClientRect();
      return [r.x + r.width / 2, r.y + r.height / 2]; }"""
    spots = []
    for i in range(n):
        session.seek(0.999 * i / (n - 1))
        x, y = session.page.evaluate(ask)
        spots.append((x, y))
    return spots


@pytest.mark.parametrize("hand", [False, True])
@pytest.mark.parametrize("kind", ["entities", "sequence", "familytree", "flow", "automaton"])
def test_a_head_or_a_second_stroke_is_no_part_of_the_way(
    session: Session, kind: str, hand: bool
) -> None:
    el = {"id": "d", "type": "diagram", "at": BOX, "spec": _spec(kind), "hand": hand}
    scene = _resolved(spec=_spec(kind), hand=hand)["scenes"][0]
    names = list(dict.fromkeys(arrow_lines(scene, "d#")))
    assert names
    for name in names:
        spots = _walk(session, f"d#{name}", [el])
        steps = [((a - x) ** 2 + (b - y) ** 2) ** 0.5 for (a, b), (x, y) in pairwise(spots)]
        assert max(steps) < 1.6 * median(steps) + 2, (name, steps)


def test_the_way_goes_on_after_a_cut(session: Session) -> None:
    """A network's line to the third net is cut where it crosses the second."""
    nets = [{"id": i, "text": i, "address": f"10.0.{n}.0/24"} for n, i in enumerate("xyz")]
    hosts = [{"id": "r", "text": "router", "networks": [{"network": i} for i in "xyz"]}]
    spec = {"kind": "network", "networks": nets, "hosts": hosts}
    el = {"id": "d", "type": "diagram", "at": BOX, "spec": spec}
    spots = _walk(session, "d#r->z", [el])
    ask = """() => [...document.querySelectorAll('[data-el=d] [data-id="r->z"] path[data-line]')]
      .flatMap((n) => [0, n.getTotalLength()].map((d) => {
        const q = n.getPointAtLength(d).matrixTransform(n.getScreenCTM());
        return [q.x, q.y];
      }))"""
    ends = session.page.evaluate(ask)
    assert len(ends) == 4
    assert spots[0] == pytest.approx(ends[0], abs=2)
    assert spots[-1] == pytest.approx(ends[-1], abs=2)


def test_the_way_goes_on_after_a_cut_at_a_bend(session: Session) -> None:
    texts = {"start": "A report arrives", "ask": "Does it reproduce?", "fix": "Schedule a fix"}
    nodes = [{"id": i, "text": t} for i, t in texts.items()]
    nodes[0]["role"], nodes[1]["role"] = "start", "decision"
    edges = [{"from": "start", "to": "ask"}, {"from": "ask", "to": "fix", "label": "yes"}]
    edges.append({"from": "fix", "to": "start", "label": "no"})
    edges += [{"from": "start", "to": "ask", "label": w} for w in ("x", "no", "x", "x")]
    spec = {"kind": "flow", "nodes": nodes, "edges": edges}
    el = {"id": "d", "type": "diagram", "at": BOX, "spec": spec}
    x, y = _walk(session, "d#start->ask#4", [el], 2)[-1]
    ask = """() => { const g = document.querySelector('[data-el=d] [data-id="start->ask#4"]');
      const r = g.querySelector('[data-head]').getBoundingClientRect();
      return [g.querySelectorAll('path[data-line]').length, r.x, r.y, r.right, r.bottom]; }"""
    parts, left, top, right, bottom = session.page.evaluate(ask)
    assert parts == 3
    assert left - 2 < x < right + 2
    assert top - 2 < y < bottom + 2


@pytest.mark.parametrize(
    ("inner", "ends"),
    [
        (
            '<svg x="50" y="50" width="50" height="50" viewBox="0 0 10 10">'
            '<path id="p" d="M0 0L10 10" fill="none"/></svg>',
            [(200, 200), (400, 400)],
        ),
        ('<path id="p" data-id="p" d="M0 0L100 100" fill="none"/>', [(0, 0), (400, 400)]),
    ],
)
def test_a_path_of_an_svg_element_is_found_by_its_id(
    session: Session, inner: str, ends: list[tuple[float, float]]
) -> None:
    drawn = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{inner}</svg>'
    el = {"id": "s", "type": "svg", "src": {"html": drawn}, "at": [0, 0, 400, 400]}
    spots = _walk(session, "s#p", [el], 2)
    assert spots[0] == pytest.approx(ends[0], abs=1)
    assert spots[1] == pytest.approx(ends[1], abs=1)

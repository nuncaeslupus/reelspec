"""What `filter` puts on any drawing, what a person holds, and a drawing's own colours."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">{}</svg>'
BALL = {"html": SVG.format('<circle cx="5" cy="5" r="4" fill="#cc3333"/>')}
SUN = {"id": "sun", "type": "light", "kind": "lamp", "at": [0, 0, 1000, 600]}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1000, 600)) as page:
        yield page


def _board(*els: Any, line: Any = (), **more: Any) -> dict[str, Any]:
    white = {"type": "solid", "colors": ["#ffffff"], "motion": "none"}
    canvas = {"size": [1000, 600], "bg": white, "elements": list(els), "timeline": list(line)}
    return {"version": 1, "title": "t", **more, "scenes": [{"dur": 3, "canvas": canvas}]}


def _load(session: Session, board: Any) -> None:
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    session.load(out.board)


def _pixels(session: Session, *points: tuple[int, int]) -> list[tuple[int, ...]]:
    import io

    from PIL import Image

    image = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    return [image.getpixel(p) for p in points]  # type: ignore[misc]


def _ball(**look: Any) -> dict[str, Any]:
    return {"id": "ball", "type": "svg", "src": BALL, "at": [400, 200, 200, 200], "filter": look}


def test_a_border_follows_the_outline(session: Session) -> None:
    _load(session, _board(_ball(border={"color": "#0000ff", "width": 10})))
    ring, corner, inside = _pixels(session, (500, 214), (404, 204), (500, 300))
    assert ring == (0, 0, 255) and corner == (255, 255, 255) and inside == (204, 51, 51)


def test_volume_is_light_on_one_side_and_dark_on_the_other(session: Session) -> None:
    for angle, sign in ((225, 1), (45, -1)):
        _load(session, _board(_ball(volume={"amount": 1, "from": angle, "shine": 0})))
        a, b, out = _pixels(session, (450, 250), (550, 350), (410, 210))
        assert (sum(a) - sum(b)) * sign > 60 and out == (255, 255, 255)


def test_a_texture_marks_the_drawing_alone(session: Session) -> None:
    _load(session, _board(_ball(texture="wood")))
    marks = {_pixels(session, (500, y))[0] for y in range(260, 340, 8)}
    assert len(marks) > 2 and _pixels(session, (404, 204)) == [(255, 255, 255)]


@pytest.mark.parametrize(("x", "side"), [(0.1, 1), (0.9, -1)])
def test_a_shadow_falls_away_from_its_light(session: Session, x: float, side: int) -> None:
    sun = SUN | {"place": [x, 0.2], "amount": 0}
    _load(session, _board(sun, _ball(shadow={"light": "sun", "soft": 0})))
    session.seek(1)
    near, far = _pixels(session, (500 + side * 60, 420), (500 - side * 60, 420))
    assert sum(near) < sum(far) - 200


def test_a_shadow_is_drawn_and_never_measured(session: Session) -> None:
    _load(session, _board(_ball(shadow={}), {**_ball(), "id": "b2", "filter": {"hue": 9}}))
    session.seek(1)
    count = "document.querySelectorAll('[data-cast]').length"
    assert session.page.evaluate(count) == 1
    rows = [r["pointer"] for r in session.measure()]
    assert len(rows) == len(set(rows))


def test_a_look_grows_from_none(session: Session) -> None:
    go = {"at": 0, "target": "ball", "action": "animate", "dur": 1, "ease": "linear"}
    look = {"border": {"color": "#0000ff"}, "volume": 1, "shadow": {"lean": 1}}
    _load(session, _board(_ball(hue=0), line=[go | {"to": {"filter": look}}]))
    session.seek(0)
    before = _pixels(session, (500, 218), (560, 420))
    session.seek(2)
    assert before == [(255, 255, 255)] * 2 and _pixels(session, (500, 218)) == [(0, 0, 255)]
    assert sum(_pixels(session, (560, 420))[0]) < 700


def test_only_the_colours_named_change(session: Session) -> None:
    two = SVG.format(
        '<g fill="#c33"><path d="M0 0h5v10H0z"/></g><path fill="blue" d="M5 0h5v10H5z"/>'
    )
    el = {"id": "x", "type": "svg", "src": {"html": two}, "at": [400, 200, 200, 200]}
    _load(session, _board(el | {"colors": {"#cc3333": "#00ff00"}}))
    assert _pixels(session, (450, 300), (550, 300)) == [(0, 255, 0), (0, 0, 255)]


PERSON = {"id": "ana", "type": "person", "at": [300, 100, 400, 480]}
WHERE = """([a, b]) => { const r = document.querySelector(`[data-el="${a}"]`)
  .getBoundingClientRect(), h = document.querySelector(`[data-el="${b}"]`)._hand;
  const m = (r.left + r.right) / 2; return [m, r.bottom, h(0).x, h(0).y, h(1).x, h(1).y]; }"""


@pytest.mark.parametrize("hand", ["left", "right", "both"])
def test_what_is_held_stays_in_the_hand(session: Session, hand: str) -> None:
    at = {"held_by": "ana", "hand": hand, "size": [60, 60], "align": [0.5, 1]}
    walk = {"at": 0, "target": "ana", "action": "walk", "to": [500, 100], "dur": 2}
    cup = {"id": "cup", "type": "svg", "src": BALL, "at": at}
    _load(session, _board(PERSON, cup, line=[walk]))
    for t in (0, 0.7, 1.3, 2.5):
        session.seek(t)
        x, y, lx, ly, rx, ry = session.page.evaluate(WHERE, ["cup", "ana"])
        want = {"left": (lx, ly), "right": (rx, ry), "both": ((lx + rx) / 2, (ly + ry) / 2)}[hand]
        assert (x, y) == pytest.approx(want, abs=1)


@pytest.mark.parametrize(
    ("at", "said"),
    [
        ({"held_by": "sun", "size": [9, 9]}, "is not a `person`"),
        ({"held_by": "ana", "gap": 3, "size": [9, 9]}, "goes alone"),
        ({"above": "ana", "hand": "left", "size": [9, 9]}, "`hand` goes with `held_by`"),
        ({"above": "cup", "size": [9, 9]}, "held in a hand"),
    ],
)
def test_a_wrong_hand_is_said(at: Any, said: str) -> None:
    cup = {"id": "cup", "type": "shape", "at": {"held_by": "ana", "size": [9, 9]}}
    found = resolve(_board(SUN, PERSON, cup, {"id": "x", "type": "shape", "at": at}), Path("."))
    assert [f.code for f in found.findings] == ["E-TARGET"] and said in found.findings[0].message


def test_a_shadow_names_a_light() -> None:
    found = canvas_checks(_board(SUN, _ball(shadow={"light": "ball"})))
    assert [(f.code, f.pointer) for f in found] == [
        ("E-ELEMENT", "/scenes/0/canvas/elements/1/filter/shadow/light")
    ]
    assert "'ball': sun" in found[0].message


def test_a_block_takes_a_look_and_keeps_its_own_names() -> None:
    inner = [{**SUN, "id": "lamp"}, PERSON, _ball(shadow={"light": "lamp"})]
    inner.append({"id": "cup", "type": "shape", "at": {"held_by": "ana", "size": [9, 9]}})
    block = {"size": [1000, 600], "elements": inner}
    use = {"id": "u", "type": "room", "at": [0, 0, 1000, 600], "filter": {"volume": 0.5}}
    out = resolve(_board(use, blocks={"room": block}), Path("."))
    assert out.ok, out.findings
    els = {e["id"]: e for e in out.board["scenes"][0]["canvas"]["elements"]}
    assert els["u"]["filter"] == {"volume": 0.5}
    assert els["u-ball"]["filter"]["shadow"]["light"] == "u-lamp"
    assert els["u-cup"]["_held"]["by"] == "u-ana"


def test_a_block_with_a_param_called_filter_keeps_it() -> None:
    text = {"type": "text", "text": "{{filter}}", "at": [0, 0]}
    block = {"size": [99, 99], "params": {"filter": {"type": "text"}}, "elements": [text]}
    use = {"id": "u", "type": "sift", "filter": "coffee", "at": [0, 0, 99, 99]}
    out = resolve(_board(use, blocks={"sift": block}), Path("."))
    assert out.ok and out.board["scenes"][0]["canvas"]["elements"][1]["text"] == "coffee"


@pytest.mark.parametrize("mood", ["laughing", "crying", "winking", {"smile": -1, "tears": 1}])
def test_a_face(session: Session, mood: Any) -> None:
    tears = mood == "crying" or isinstance(mood, dict)
    act = {"at": 1, "target": "ana", "action": "pose", "mood": "neutral", "dur": 0.5}
    _load(session, _board(PERSON | {"mood": mood}, line=[act]))
    blue = "[...document.querySelectorAll('[fill=\"#7cc4f5\"]')].map((n) => +n.style.opacity)"
    session.seek(0.5)
    assert session.page.evaluate(blue) == [float(tears)] * 2
    session.seek(2)
    assert session.page.evaluate(blue) == [0, 0]


CAST = "() => document.querySelector('[data-cast]').style.transform"
LOW = {"html": SVG.format('<rect width="10" height="7" fill="#cc3333"/>')}


def test_a_shadow_does_not_depend_on_what_was_drawn_before(session: Session) -> None:
    low = _ball(shadow={}) | {"src": LOW}
    _load(session, _board(low))
    session.seek(0)
    rest = session.page.evaluate(CAST)
    for go in (
        {"at": 1, "target": "ball", "action": "animate", "to": {"rotate": 180}, "dur": 0.5},
        {"at": 1, "target": "camera", "action": "turn", "rotate": 90, "dur": 0.5},
    ):
        _load(session, _board(low, line=[go]))
        for t in (0, 2, 0.5, 2.5):
            session.seek(t)
            assert session.page.evaluate(CAST) == rest, (go, t)


def test_a_turning_camera_leaves_a_light_where_it_is(session: Session) -> None:
    lit = _ball(shadow={"light": "sun"})
    seen = []
    for line in ([], [{"at": 0, "target": "camera", "action": "turn", "rotate": 45, "dur": 1}]):
        _load(session, _board(SUN | {"place": [0.1, 0.1]}, lit, line=line))
        session.seek(2)
        seen.append([float(n) for n in session.page.evaluate(CAST)[7:-1].split(",")])
    assert seen[0] == pytest.approx(seen[1], abs=0.05)


ANA = {"id": "ana", "type": "person", "at": [300, 200, 300, 360]}
KEPT = {"id": "kept", "type": "svg", "src": BALL, "at": {"held_by": "ana", "size": [40, 40]}}
OFF = """(id) => { const at = (n) => { const r = n.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + r.height / 2]; };
  const el = (x) => document.querySelector(`[data-el="${x}"]`), a = at(el(id + 'kept'));
  const h = el(id + 'ana')._hand(1); return Math.hypot(a[0] - h.x, a[1] - h.y); }"""


@pytest.mark.parametrize("how", ["camera", "block", "flip"])
def test_what_is_held_stays_there_when_all_is_turned(session: Session, how: str) -> None:
    held = [ANA, KEPT]
    if how == "camera":
        go = {"at": 0, "target": "camera", "action": "turn", "rotate": 70, "dur": 1}
        board = _board(*held, line=[go])
    else:
        both = {"size": [1000, 600], "elements": held}
        to = {"rotate": 90, "scale": 0.5}
        go = {"at": 0, "target": "b", "action": "animate", "to": to, "dur": 1}
        if how == "flip":
            go = {"at": 0, "target": "b", "action": "flip", "dur": 1}
        use = {"id": "b", "type": "both", "at": [0, 0, 1000, 600]}
        board = _board(use, line=[go], blocks={"both": both})
    _load(session, board)
    for t in (0, 0.4, 2):
        session.seek(t)
        assert session.page.evaluate(OFF, "" if how == "camera" else "b-") < 3, t


def test_what_points_at_a_held_thing_finds_it(session: Session) -> None:
    arrow = {"id": "to", "type": "arrow", "from": [900, 100], "to": "kept"}
    go = {"at": 0, "target": "camera", "action": "zoom-to", "to": "kept", "scale": 2, "dur": 1}
    _load(session, _board(ANA, KEPT, arrow))
    session.seek(1)
    off = """() => { const at = (s) => document.querySelector(s).getBoundingClientRect();
      const a = at('[data-el="to"] path'), k = at('[data-el="kept"]');
      return [a.left - k.right, a.bottom - k.top]; }"""
    dx, dy = session.page.evaluate(off)
    assert abs(dx) < 30 and abs(dy) < 40, (dx, dy)
    _load(session, _board(ANA, KEPT, line=[go]))
    session.seek(2)
    box = """() => { const r = document.querySelector('[data-el="kept"]').getBoundingClientRect();
      return [r.x + r.width / 2, r.y + r.height / 2]; }"""
    assert session.page.evaluate(box) == pytest.approx([500, 300], abs=4)


def test_a_held_thing_is_not_moved_by_itself() -> None:
    for go in (
        {"action": "animate", "to": {"at": [100, 100]}},
        {"action": "along", "path": [[0, 0], [50, 50]]},
    ):
        out = resolve(_board(ANA, KEPT, line=[{"at": 0, "target": "kept", **go}]), Path("."))
        found = [*out.findings, *canvas_checks(out.board)]
        assert any("held in a hand" in f.message for f in found), go


def test_a_shadow_in_a_block_may_take_its_light_later() -> None:
    to = {"filter": {"shadow": {"light": "sun"}}}
    go = {"at": 0, "target": "ball", "action": "animate", "to": to}
    block = {"size": [1000, 600], "elements": [SUN, _ball(shadow={})], "timeline": [go]}
    out = resolve(_board({"id": "q", "type": "bb"}, blocks={"bb": block}), Path("."))
    assert out.ok, out.findings
    assert canvas_checks(out.board) == []

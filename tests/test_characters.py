"""Characters: poses, moods and moves of `person`, drawn or an SVG with named parts."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.elements_people import GAITS, GESTURES, MOODS, POSES
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.textures import BASES

EXAMPLES = Path(__file__).parents[1] / "examples" / "explainers"
SIZE = (1280, 720)
SKINS = [None, "robot.svg", "monster.svg"]


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(*entries: dict[str, Any], others: Any = (), dur: float = 4, **fields: Any) -> Any:
    who = {"id": "ana", "type": "person", "at": [300, 200, 250, 300], **fields}
    canvas = {"size": list(SIZE), "elements": [who, *others], "timeline": list(entries)}
    raw = {"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": dur}]}
    return resolve(raw, EXAMPLES)


def _load(page: Session, *entries: dict[str, Any], **more: Any) -> None:
    out = _board(*entries, **more)
    assert out.ok, out.findings
    # walks here are short on purpose; that they are told is tested in test_real.py
    assert [f for f in canvas_checks(out.board) if f.code != "W-PACE"] == []
    timeline.load(page, out.board)


def _go(action: str, **fields: Any) -> dict[str, Any]:
    return {"at": 0.5, "target": "ana", "action": action, **fields}


def _shot(page: Session, t: float) -> bytes:
    page.seek(t)
    return page.screenshot("png")


def _box(page: Session, sel: str = "[data-el=ana] svg") -> dict[str, float]:
    js = "(s) => { const r = document.querySelector(s).getBoundingClientRect();"
    js += " return {x: r.x, y: r.y, w: r.width, h: r.height}; }"
    found: dict[str, float] = page.page.evaluate(js, sel)
    return found


FEET = """() => [...document.querySelectorAll('[data-el=ana] svg > g > g > polyline')].map((n) => {
  const p = n.points[2], q = p.matrixTransform(n.getScreenCTM()); return [q.x, q.y]; })"""


@pytest.mark.parametrize("src", SKINS)
def test_every_pose_and_mood_is_its_own_picture(page: Session, src: str | None) -> None:
    skin = {"src": src} if src else {}
    poses = set()
    for pose in POSES:
        _load(page, pose=pose, **skin)
        poses.add(_shot(page, 0))
    assert len(poses) == len(POSES)
    if src != "monster.svg":  # it has one mouth, for all of them
        moods = set()
        for mood in MOODS:
            _load(page, mood=mood, **skin)
            moods.add(_shot(page, 0))
        assert len(moods) >= (len(MOODS) if src is None else 4)


@pytest.mark.parametrize("src", SKINS)
@pytest.mark.parametrize("kind", GESTURES)
def test_a_gesture_moves_and_goes_back(page: Session, kind: str, src: str | None) -> None:
    _load(page, _go("gesture", kind=kind, dur=2), **({"src": src} if src else {}))
    rest = _shot(page, 0.2)
    assert _shot(page, 1.4) != rest
    assert _shot(page, 2.6) == rest


@pytest.mark.parametrize(
    "gait", [*GAITS, *BASES["gait"], {"kind": "old", "limp": 1}, {"kind": "walk", "limp": 0.3}, {}]
)
def test_a_foot_on_the_ground_stays_where_it_is(page: Session, gait: Any) -> None:
    """While a foot is on the ground it hardly moves, however fast the figure goes."""
    _load(page, _go("walk", by=[600, 0], dur=3, gait=gait, ease="linear"))
    page.seek(0)
    ground = max(y for _, y in page.page.evaluate(FEET))
    slid = on = 0.0
    before: Any = None
    for k in range(60, 130):  # past the first step, before the last
        page.seek(k / 50)
        feet = page.page.evaluate(FEET)
        assert max(y for _, y in feet) <= ground + 1.5
        if before:
            for (x0, y0), (x1, y1) in zip(before, feet, strict=True):
                if min(y0, y1) > ground - 0.05:
                    slid, on = slid + abs(x1 - x0), on + 600 / 3 / 50
        before = feet
    assert on > 0 and slid < 0.25 * on


def test_a_walk_goes_where_it_says(page: Session) -> None:
    post = {"id": "post", "type": "shape", "kind": "rect", "at": [900, 200, 100, 300]}
    ends: dict[str, tuple[dict[str, Any], int]] = {
        "by": ({"by": [200, 0]}, 500),
        "to a point": ({"to": [40, 200]}, 40),
        "in from the left": ({"from": "left"}, 300),
    }
    for fields, x in ends.values():
        _load(page, _go("walk", dur=2, **fields), others=[post])
        page.seek(3.5)
        assert _box(page)["x"] == pytest.approx(x, abs=1)
    _load(page, _go("walk", **{"from": "left"}))
    page.seek(0)  # before it starts it is out of the picture
    assert _box(page)["x"] + 250 <= 0
    for fields in ({"to": "right"}, {"to": "left"}):
        _load(page, _go("walk", dur=2, **fields))
        page.seek(3.5)
        assert _box(page)["x"] >= 1280 or _box(page)["x"] + 250 <= 0
    _load(page, _go("walk", to="post", dur=2), others=[post])
    page.seek(3.5)
    assert 600 < _box(page)["x"] < 900  # beside it, on the near side


def test_it_waits_out_of_the_picture_whatever_came_before(page: Session) -> None:
    first = {"at": 0, "target": "ana", "action": "fade-in", "dur": 0.3}
    _load(page, first, {**_go("walk", **{"from": "left"}, dur=1), "at": 2})
    page.seek(1)
    assert _box(page)["x"] + 250 <= 0
    # once it has walked, a second way in starts when it starts
    _load(
        page,
        _go("walk", by=[100, 0], dur=1),
        {**_go("walk", **{"from": "right"}, dur=1.5), "at": 2},
    )
    page.seek(1.8)
    assert _box(page)["x"] == pytest.approx(400, abs=1)


def test_a_balloon_stays_with_its_character_however_that_moves(page: Session) -> None:
    says = {"id": "b", "type": "balloon", "text": "Hi", "target": "ana", "side": "top"}
    back = {"at": 2, "target": "ana", "action": "animate", "to": {"at": [500, 250]}, "dur": 0.5}
    _load(page, _go("walk", by=[400, 0], dur=1), back, others=[says])
    page.seek(0)
    apart = _box(page, "[data-el=b]")["x"] - _box(page)["x"]
    for t in (1, 1.8, 2.2, 3):
        page.seek(t)
        assert _box(page, "[data-el=b]")["x"] - _box(page)["x"] == pytest.approx(apart, abs=1)


def test_a_balloon_with_its_own_way_goes_there(page: Session) -> None:
    says = {"id": "b", "type": "balloon", "text": "Hi", "target": "ana", "side": "top"}
    away = {"at": 0, "target": "b", "action": "animate", "to": {"at": [900, 100]}, "dur": 0.3}
    _load(page, away, _go("walk", by=[200, 0], dur=1), others=[says])
    page.seek(3)
    assert _box(page, "[data-el=b]")["x"] == pytest.approx(900, abs=1)


def test_a_balloon_rides_until_its_own_way_starts(page: Session) -> None:
    says = {"id": "b", "type": "balloon", "text": "Hi", "target": "ana", "side": "top"}
    away = {"at": 2.5, "target": "b", "action": "animate", "to": {"at": [900, 100]}, "dur": 1}
    _load(page, _go("walk", by=[400, 0], dur=1), away, others=[says])
    xs = []
    for t in (0, 2, 2.5, 2.52, 3.8):
        page.seek(t)
        xs.append(_box(page, "[data-el=b]")["x"])
    assert xs[1] == xs[2] == pytest.approx(xs[0] + 400, abs=1)
    assert abs(xs[3] - xs[2]) < 20 and xs[4] == pytest.approx(900, abs=1)


def test_what_moves_by_itself_is_not_dragged_along(page: Session) -> None:
    post = {"id": "post", "type": "shape", "kind": "rect", "at": [900, 200, 100, 100]}
    mouse = {"id": "mouse", "type": "cursor", "target": "ana"}
    move = {"at": 0, "target": "mouse", "action": "move", "to": "post", "dur": 0.4}
    _load(page, move, _go("walk", by=[200, 0], dur=1), others=[post, mouse])
    page.seek(0.45)
    before = _box(page, "[data-el=mouse]")
    page.seek(2)
    assert _box(page, "[data-el=mouse]") == before


def test_a_picture_that_is_no_svg_is_said(tmp_path: Path) -> None:
    (tmp_path / "p.html").write_text("<b>hi</b>")
    who = {"id": "ana", "type": "person", "src": "p.html"}
    raw = {"version": 1, "title": "x", "scenes": [{"canvas": {"elements": [who]}, "dur": 1}]}
    ((code, pointer),) = [(f.code, f.pointer) for f in resolve(raw, tmp_path).findings]
    assert (code, pointer) == ("E-ASSET", "/scenes/0/canvas/elements/0/src")


def test_it_turns_the_way_it_goes(page: Session) -> None:
    flip = "() => document.querySelector('[data-el=ana] svg > g').getAttribute('transform')"
    for by, mirrored in (([200, 0], False), ([-200, 0], True)):
        _load(page, _go("walk", by=by))
        page.seek(1.5)
        assert ("scale(-1 1)" in page.page.evaluate(flip)) is mirrored


def test_a_jump_leaves_the_ground_and_lands(page: Session) -> None:
    _load(page, _go("jump", height=80, dur=1))
    page.seek(0)
    ground = max(y for _, y in page.page.evaluate(FEET))
    highest = ground
    for k in range(50, 151, 4):
        page.seek(k / 100)
        highest = min(highest, max(y for _, y in page.page.evaluate(FEET)))
    assert ground - highest == pytest.approx(80, abs=6)
    page.seek(2)
    assert max(y for _, y in page.page.evaluate(FEET)) == pytest.approx(ground)


def test_it_keeps_looking_at_what_moves(page: Session) -> None:
    ball = {"id": "ball", "type": "shape", "kind": "ellipse", "at": [40, 250, 60, 60]}
    go = {"at": 1, "target": "ball", "action": "animate", "to": {"at": [1100, 250, 60, 60]}}
    _load(page, _go("look", to="ball"), {**go, "dur": 2}, others=[ball])
    eye = "() => +document.querySelector('[data-el=ana] ellipse').getAttribute('cx')"
    xs = []
    for t in (0, 1, 2, 3.2):
        page.seek(t)
        xs.append(page.page.evaluate(eye))
    assert xs[1] < xs[0] < xs[3] and xs[1] < xs[2]


def test_a_balloon_goes_with_its_character(page: Session) -> None:
    says = {"id": "b", "type": "balloon", "text": "Hi", "target": "ana", "side": "top"}
    _load(page, _go("walk", by=[400, 0]), others=[says])
    page.seek(0)
    start = _box(page, "[data-el=b]")["x"]
    page.seek(3.5)
    assert _box(page, "[data-el=b]")["x"] == pytest.approx(start + 400, abs=1)


@pytest.mark.parametrize("src", SKINS)
def test_a_frame_depends_on_its_time_alone(page: Session, src: str | None) -> None:
    moves = [
        _go("walk", by=[200, 0], dur=2),
        _go("talk", dur=2),
        {**_go("pose", pose=["sit", "wave"], mood="happy", dur=1), "at": 2.6},
    ]
    _load(page, *moves, idle=True, **({"src": src} if src else {}))
    first = [_shot(page, t) for t in (0.3, 1.1, 2.8, 3.4)]
    assert first == [_shot(page, t) for t in (0.3, 1.1, 2.8, 3.4)]
    assert _shot(page, 1.1) == first[1]


def test_idle_breathes_and_blinks_and_without_it_nothing_moves(page: Session) -> None:
    _load(page)
    assert _shot(page, 0) == _shot(page, 1.7)
    _load(page, idle=True, dur=8)
    lids = "() => +document.querySelector('[data-el=ana] ellipse').getAttribute('ry')"
    seen = []
    for k in range(80):
        page.seek(k / 10)
        seen.append(page.page.evaluate(lids))
    assert min(seen) < 0.6 * max(seen)


def test_an_svg_with_few_named_parts_still_moves(page: Session, tmp_path: Path) -> None:
    head = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    body = '<rect data-part="body" x="30" y="20" width="40" height="70" fill="#f80"/>'
    (tmp_path / "blob.svg").write_text(f"{head}{body}</svg>")
    (tmp_path / "bare.svg").write_text(f'{head}<circle cx="50" cy="50" r="40" fill="#08f"/></svg>')
    for name in ("blob.svg", "bare.svg"):
        who = {"id": "ana", "type": "person", "src": name, "at": [300, 200, 250, 300]}
        moves = [_go("walk", by=[200, 0], dur=1), {**_go("jump"), "at": 1.8}]
        canvas = {"size": list(SIZE), "elements": [who], "timeline": moves}
        out = resolve(
            {"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 3}]}, tmp_path
        )
        assert out.ok, out.findings
        timeline.load(page, out.board)
        assert len({_shot(page, t) for t in (0, 1, 2.2)}) == 3


def _skin(page: Session, tmp_path: Path, text: str, *entries: dict[str, Any], **who: Any) -> None:
    (tmp_path / "skin.svg").write_text(text)
    el = {"id": "ana", "type": "person", "src": "skin.svg", "at": [300, 200, 250, 300], **who}
    canvas = {"size": list(SIZE), "elements": [el], "timeline": list(entries)}
    out = resolve({"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 4}]}, tmp_path)
    assert out.ok, out.findings
    timeline.load(page, out.board)


def _wrapped(text: str, open_: str, close: str, view: str) -> str:
    text = re.sub(r"(<svg[^>]*>)", rf"\1{open_}", text, count=1).replace("</svg>", f"{close}</svg>")
    return re.sub(r'viewBox="[^"]*"', f'viewBox="{view}"', text, count=1)


def _alike(a: bytes, b: bytes) -> float:
    """The share of pixels that differ by more than a shade."""
    from io import BytesIO

    from PIL import Image, ImageChops

    one, two = (Image.open(BytesIO(x)).convert("L") for x in (a, b))
    hist = ImageChops.difference(one, two).histogram()
    return sum(hist[40:]) / sum(hist)


@pytest.mark.parametrize("pose", ["bow", "sit", "cheer", "lie"])
@pytest.mark.parametrize(
    ("open_", "close", "view"),
    [
        ("<g>", "</g>", "0 0 200 240"),
        ('<g transform="scale(2)"><g>', "</g></g>", "0 0 400 480"),
        ('<g transform="matrix(-1 0 0 1 200 0)"><g transform="matrix(-1 0 0 1 200 0)">',
         "</g></g>", "0 0 200 240"),
    ],
)  # fmt: skip
def test_the_layers_of_a_drawing_program_change_nothing(
    page: Session, tmp_path: Path, pose: str, open_: str, close: str, view: str
) -> None:
    text = (EXAMPLES / "robot.svg").read_text()
    _skin(page, tmp_path, text, pose=pose)
    plain = _shot(page, 0)
    _skin(page, tmp_path, _wrapped(text, open_, close, view), pose=pose)
    assert _alike(plain, _shot(page, 0)) < 0.001


LOWEST = """() => Math.max(...[...document.querySelectorAll('[data-el=ana] svg [id^=leg]')]
  .map((n) => n.getBoundingClientRect().bottom))"""


@pytest.mark.parametrize("src", ["robot.svg", "monster.svg"])
@pytest.mark.parametrize("at", [[300, 200, 250, 300], [300, 100, 150, 600]])
def test_an_svg_jumps_as_high_as_it_is_told(page: Session, src: str, at: list[int]) -> None:
    _load(page, _go("jump", height=80, dur=1), src=src, at=at)
    page.seek(0)
    ground = page.page.evaluate(LOWEST)
    tops = []
    for k in range(50, 151, 4):
        page.seek(k / 100)
        tops.append(ground - page.page.evaluate(LOWEST))
    assert max(tops) == pytest.approx(80, abs=14)


@pytest.mark.parametrize("src", ["robot.svg", "monster.svg"])
def test_the_foot_of_an_svg_stays_on_its_spot(page: Session, src: str) -> None:
    """While one leg carries it, the end of that leg moves far less than the figure."""
    feet = """() => [...document.querySelectorAll('[data-el=ana] svg [id^=leg]')].map((n) => {
      const end = n.querySelector('[id^=shin]') || n, b = end.getBBox();
      const q = new DOMPoint(b.x + b.width / 2, b.y + b.height).matrixTransform(end.getScreenCTM());
      return [q.x, q.y]; })"""
    _load(page, _go("walk", by=[600, 0], dur=3, ease="linear"), src=src)
    slid, before = [], None
    for k in range(60, 130):
        page.seek(k / 50)
        now = page.page.evaluate(feet)
        if before:
            on = 0 if now[0][1] > now[1][1] else 1
            slid.append(abs(now[on][0] - before[on][0]))
        before = now
    assert sorted(slid)[len(slid) // 2] < 0.4 * 600 / 3 / 50


def test_a_joint_can_be_said(page: Session, tmp_path: Path) -> None:
    text = (EXAMPLES / "robot.svg").read_text()
    moved = re.sub(r'<g id="arm-r"', '<g id="arm-r" data-joint="150 130"', text)
    (tmp_path / "a.svg").write_text(text)
    (tmp_path / "b.svg").write_text(moved)
    shots = []
    for name in ("a.svg", "b.svg"):
        who = {"id": "ana", "type": "person", "src": name, "pose": "point"}
        canvas = {"size": list(SIZE), "elements": [{**who, "at": [300, 200, 250, 300]}]}
        out = resolve(
            {"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 1}]}, tmp_path
        )
        timeline.load(page, out.board)
        shots.append(_shot(page, 0))
    assert shots[0] != shots[1]


@pytest.mark.parametrize(
    "entry",
    [
        _go("walk"),
        _go("walk", to="nobody"),
        _go("walk", to="right", by=[1, 0]),
        _go("look", to="nobody"),
        _go("gesture", kind="fly"),
        _go("pose", pose="float"),
        _go("pose"),
    ],
)
def test_a_wrong_move_is_said(entry: Any) -> None:
    out = _board(entry)
    assert not out.ok or canvas_checks(out.board)


def test_a_balloon_rides_through_what_starts_from_where_it_is(page: Session) -> None:
    says = {"id": "b", "type": "balloon", "text": "Hi", "target": "ana", "side": "top"}
    post = {"id": "post", "type": "shape", "kind": "rect", "at": [900, 100, 100, 100]}
    walk = _go("walk", by=[400, 0], dur=1)
    bob = {"x": "0", "y": "20*sin(6.28*t)", "t": [0, 1]}
    for at, own in (
        (0, {"action": "genie-in", "to": "post", "dur": 0.4}),
        (2.5, {"action": "along", "path": bob, "dur": 1}),
    ):
        _load(page, walk, {"at": at, "target": "b", **own}, others=[says, post])
        xs = []
        for t in (0.45, 2.4, 2.6, 3.6):
            page.seek(t)
            xs.append(_box(page, "[data-el=b]")["x"])
        assert xs[1:] == pytest.approx([xs[0] + 400] * 3, abs=3), own

"""Icons, people and the hand (R28, `elements_people.py`, `runtime/elements/people.js`):
Lucide's icons with their licence, `person` poses and a talking mouth, the
`pose` action, and the illustrated `hand` taking the cursor actions.

Gate: `unlicensed_assets == 0`: the icons' licence is committed beside them.
"""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.checks.static import static_checks
from reelspec.elements_people import POSES, data_line
from reelspec.icons import lucide, names
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_DIR, Session

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1280, 720)  # canvas size too, so page px are design px


def _board(elements: list[Any], tl: list[Any] | None = None, dur: float = 4.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl or []}
    out = resolve({"version": 1, "title": "people", "scenes": [{"canvas": canvas, "dur": dur}]},
                  Path("."))  # fmt: skip
    assert out.ok, out.findings
    board: dict[str, Any] = out.board
    assert [f for f in static_checks(board) if f.severity == "error"] == []
    return board


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _shot(session: Session, t: float) -> str:
    session.seek(t)
    return hashlib.sha256(session.screenshot("png")).hexdigest()


def unlicensed_assets() -> int:
    data = lucide()
    licence = ROOT / data["license_file"]
    known = data["license"] == "ISC" and licence.is_file()
    return 0 if known and "ISC License" in licence.read_text() else len(data["icons"])


def test_every_vendored_icon_has_its_licence() -> None:
    n = unlicensed_assets()
    print(f"unlicensed_assets == {n}")
    assert n == 0
    assert len(lucide()["icons"]) > 2000


def test_every_icon_name_draws(session: Session) -> None:
    """All of them on one page, each with something of its own to see."""
    canvas = {"size": list(SIZE), "elements": [{"type": "icon", "name": n} for n in names()]}
    board = {"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 1}]}
    out = resolve(board, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    drawn = session.page.evaluate(
        "() => [...document.querySelectorAll('.scene svg')].map((s) => {"
        " const b = s.getBBox(); return b.width + b.height; })"
    )
    assert len(drawn) == len(names())
    assert min(drawn) > 0


def test_a_board_takes_along_only_the_icons_it_names() -> None:
    icon = {"type": "icon", "name": "rocket", "at": [0, 0, 48, 48]}
    old = {**icon, "name": "trash-2"}  # as an older Lucide called it
    points = {"id": "f", "type": "feature-grid", "at": [0, 0, 600, 300]}
    points["items"] = [{"icon": "cloud-rain", "title": "Rain"}, {"icon": "check", "title": "Dry"}]
    assert sorted(_board([icon, old, points])["_icons"]) == ["cloud-rain", "rocket", "trash-2"]
    assert "_icons" not in _board([{**icon, "name": "check"}])


def test_people_js_data_matches_assets() -> None:
    js = (RUNTIME_DIR / "elements" / "people.js").read_text()
    assert data_line() in js.splitlines(), "run python -m reelspec.elements_people"


def test_an_icon_draws_and_an_unknown_name_is_an_error(session: Session) -> None:
    icon = {"id": "db", "type": "icon", "name": "database", "at": [600, 300, 96, 96]}
    timeline.load(session, _board([icon]))
    session.seek(0.5)
    ellipses = "() => document.querySelectorAll('[data-el=\"db\"] svg ellipse').length"
    n = session.page.evaluate(ellipses)
    assert n >= 1  # database's top ellipse
    canvas = {"size": list(SIZE), "elements": [{"type": "icon", "name": "rockett"}]}
    out = resolve({"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 1}]}, Path("."))
    ((code, pointer, said),) = [(f.code, f.pointer, f.message) for f in out.findings]
    assert (code, pointer) == ("E-ELEMENT", "/scenes/0/canvas/elements/0/name")
    assert "did you mean rocket" in said


def test_person_each_pose_renders_distinct_frame(session: Session) -> None:
    shots = {}
    for pose in POSES:
        person = {"id": "p", "type": "person", "pose": pose, "at": [540, 200, 200, 240]}
        timeline.load(session, _board([person]))
        shots[pose] = _shot(session, 0.0)
    assert len(set(shots.values())) == len(POSES) == 13


def test_person_talking_mouth_changes_with_time(session: Session) -> None:
    person = {"id": "p", "type": "person", "talking": True, "at": [540, 200, 200, 240]}
    timeline.load(session, _board([person]))
    mouth = (
        "() => document.querySelector('[data-el=\"p\"] ellipse:nth-of-type(3)').getAttribute('ry')"
    )
    rys = []
    for t in (0.0, 0.1, 0.2, 0.3, 0.45):
        session.seek(t)
        rys.append(float(session.page.evaluate(mouth)))
    assert len(set(rys)) >= 3
    quiet = {"id": "p", "type": "person", "at": [540, 200, 200, 240]}
    timeline.load(session, _board([quiet]))
    assert _shot(session, 0.1) == _shot(session, 0.3)


def test_pose_action_tweens_the_arms(session: Session) -> None:
    person = {"id": "p", "type": "person", "at": [540, 200, 200, 240]}
    tl = [
        {"at": 1.0, "target": "p", "action": "pose", "pose": "point", "dur": 0.4},
        {"at": 2.0, "target": "p", "action": "set", "pose": "wave"},
    ]
    timeline.load(session, _board([person], tl))
    arm = "() => document.querySelectorAll('[data-el=\"p\"] polyline')[3].getAttribute('points')"
    pts = []
    for t in (0.5, 1.2, 1.6, 2.1):
        session.seek(t)
        pts.append(session.page.evaluate(arm))
    assert len(set(pts)) == 4  # before, mid-tween, after, then `set pose: wave`
    assert ACTIONS["pose"].dur == 0.4


def test_hand_click_reaches_target_box(session: Session) -> None:
    button = {"id": "ok", "type": "button", "text": "OK", "at": [700, 420, 160, 56]}
    hand = {"id": "h", "type": "hand", "style": "illustrated", "at": [200, 600]}
    tl = [
        {"at": 0.2, "target": "h", "action": "move", "to": "ok", "dur": 0.6},
        {"at": "+0", "target": "h", "action": "click"},
    ]
    timeline.load(session, _board([button, hand], tl))
    t = 0.2 + 0.6 + ACTIONS["click"].dur / 2
    boxes = {r["target"]: r for r in session.boxes(t)}
    tip, b = boxes["h"]["tip"], boxes["ok"]["box"]
    off = max(abs(tip["x"] - (b["x"] + b["w"] / 2)), abs(tip["y"] - (b["y"] + b["h"] / 2)))
    print(f"hand_click_offset_px == {off:.2f}")
    assert off <= 2
    start = {r["target"]: r for r in session.boxes(0.0)}["h"]["tip"]
    assert abs(start["x"] - 200) <= 2 and abs(start["y"] - 600) <= 2


def test_people_reverse_seek_identical_frames(session: Session) -> None:
    els = [
        {"id": "p", "type": "person", "talking": True, "palette": ["#8d5524", "#222", "accent2"],
         "at": [300, 200, 200, 240]},
        {"id": "q", "type": "person", "pose": "laptop", "at": [700, 200, 200, 240]},
        {"type": "icon", "name": "cloud", "at": [1000, 100, 80, 80]},
        {"id": "h", "type": "hand", "style": "illustrated", "at": [100, 600]},
    ]  # fmt: skip
    tl = [
        {"at": 0.5, "target": "p", "action": "pose", "pose": "wave"},
        {"at": 1.5, "target": "q", "action": "pose", "pose": "phone-call", "dur": 0.6},
        {"at": 0.3, "target": "h", "action": "move", "to": "q", "dur": 1.0},
        {"at": "+0", "target": "h", "action": "tap"},
    ]
    timeline.load(session, _board(els, tl, dur=3.0))
    times = [round(0.1 * i, 2) for i in range(30)]
    forward = {t: _shot(session, t) for t in times}
    backward = {t: _shot(session, t) for t in reversed(times)}
    assert len(set(forward.values())) > 15
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


def test_hand_fingertip_on_target_centre_and_deterministic(session: Session) -> None:
    """The classic pointing-hand cursor: its index fingertip, alone at the top, sits on the target's
    centre, and two loads of the same board draw the same bytes."""
    button = {"id": "ok", "type": "button", "text": "Continue", "at": [600, 300, 160, 56]}
    hand = {
        "id": "h",
        "type": "hand",
        "style": "illustrated",
        "target": "ok",
        "palette": ["#c68642"],
    }
    els = [button, hand]  # a skin fill: the default white matches the button
    shots = []
    for _ in range(2):
        timeline.load(session, _board(els))
        session.seek(1.0)
        shots.append(session.screenshot("png"))
    assert shots[0] == shots[1]
    tip = {r["target"]: r for r in session.boxes(1.0)}["h"]["tip"]
    assert abs(tip["x"] - 680) <= 1 and abs(tip["y"] - 328) <= 1
    timeline.load(session, _board([button]))  # the same frame without the hand
    session.seek(1.0)
    pngs = (shots[0], session.screenshot("png"))
    img, bare = (Image.open(io.BytesIO(b)).convert("RGB") for b in pngs)
    x, y = round(tip["x"]), round(tip["y"])

    def drawn(px: tuple[int, int]) -> bool:  # the hand changed it (its soft shadow barely does)
        a, b = img.getpixel(px), bare.getpixel(px)
        assert isinstance(a, tuple) and isinstance(b, tuple)
        return max(abs(p - q) for p, q in zip(a, b, strict=True)) > 24

    assert drawn((x, y + 4))  # the finger is under the tip
    assert not drawn((x - 12, y + 4)) and not drawn((x + 12, y + 4))  # one finger up there
    assert not drawn((x + 16, y + 3))  # the folded fingers start lower down,
    assert drawn((x + 16, y + 26))  # beside the index finger


def test_hand_white_by_default_palette_skin_fills_it(session: Session) -> None:
    """The classic cursor hand is white with a dark outline; `palette`'s skin fills it."""
    els = [
        {"id": "a", "type": "hand", "style": "illustrated", "at": [300, 300]},
        {"id": "b", "type": "hand", "style": "illustrated", "at": [600, 300],
         "palette": ["#8d5524", "#222", "#2f6f4f"]},
    ]  # fmt: skip
    timeline.load(session, _board(els))
    session.seek(1.0)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    tips = {r["target"]: r["tip"] for r in session.boxes(1.0)}

    def at(name: str, dx: int, dy: int) -> tuple[int, ...]:
        v = img.getpixel((round(tips[name]["x"]) + dx, round(tips[name]["y"]) + dy))
        assert isinstance(v, tuple)
        return v

    assert min(at("a", 0, 12)) >= 245  # white finger
    assert max(at("a", -4, 12)) <= 60  # its dark outline beside it
    assert max(abs(c - e) for c, e in zip(at("b", 0, 12), (0x8D, 0x55, 0x24), strict=True)) <= 6


def test_emoji_come_from_a_colour_font_first(session: Session) -> None:
    """Some text fonts draw a few emoji (U+1F602) as line art; the colour font is asked before."""
    family = "() => getComputedStyle(document.querySelector('[data-el=e] div')).fontFamily"
    text = {"id": "e", "type": "text", "text": "\U0001f602", "at": [100, 100, 100, 100]}
    for theme in ({}, {"theme": {"fonts": {"body": "Georgia"}}}):
        timeline.load(session, {**_board([text]), **theme})
        names = [n.strip().strip("\"'") for n in session.page.evaluate(family).split(",")]
        assert names[1] == "Colour emoji"


def test_emoji_are_told_from_symbols() -> None:
    from reelspec.i18n import EMOJI

    assert all(EMOJI.search(c) for c in ("\U0001f602", "\u2705", "\u2b50", "\u2764\ufe0f"))
    assert not any(EMOJI.search(c) for c in ("\u2713", "\u2764", "\u2192", "7", "\u00a9"))

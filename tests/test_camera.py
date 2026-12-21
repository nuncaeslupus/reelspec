"""Camera actions on `target: camera` (`runtime/actions/camera.js`, registry entries in
`actions_camera.py`): zoom-to, pan, follow and shake; camera-aware boxes, measure() and
E-FONT-MIN.

Gate: `camera_target_center_error_px <= 2`, the largest distance between the frame centre
and the centre of what the camera moved to, once each camera entry has ended: an element
by id, by field pointer, a region, and a pan to an element.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.checks.browser import browser_checks
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

SIZE = (1280, 720)
CAMERA_ACTIONS = ("zoom-to", "pan", "follow", "shake")
CENTRE_PX = 2.0
K = min(SIZE[0] / 1080, SIZE[1] / 608)  # a 1080 x 608 canvas letterboxed into 1280 x 720
MID = (SIZE[0] / 2, SIZE[1] / 2)


def _board(scenes: list[Any]) -> dict[str, Any]:
    resolved = resolve({"version": 1, "title": "camera", "scenes": scenes}, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


def _canvas(elements: list[Any], tl: list[Any], dur: float, size: Any = (1080, 608)) -> Any:
    canvas = {"size": list(size), "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _boxes(session: Session, t: float) -> dict[str, dict[str, Any]]:
    return {r["target"]: r for r in session.boxes(t)}


def _centre(b: dict[str, float]) -> tuple[float, float]:
    return b["x"] + b["w"] / 2, b["y"] + b["h"] / 2


def _off(p: tuple[float, float], q: tuple[float, float]) -> float:
    return max(abs(p[0] - q[0]), abs(p[1] - q[1]))


ELEMENTS_ = [
    {"id": "ok", "type": "button", "text": "OK", "at": [820, 460, 160, 56]},
    {"id": "go", "type": "button", "text": "Go", "at": [120, 90, 140, 50]},
    {"id": "note", "type": "text", "text": "Hello there", "at": [500, 300]},
]
MOVES: list[
    tuple[dict[str, Any], Any]
] = [  # (camera entry, the id whose box it centres, or a region in design px)
    ({"action": "zoom-to", "to": "ok", "scale": 2}, "ok"),
    ({"action": "zoom-to", "to": "/canvas/elements/1", "scale": 1.5}, "go"),
    ({"action": "zoom-to", "to": [300, 400, 100, 60], "scale": 1}, [300, 400, 100, 60]),
    ({"action": "pan", "to": "note"}, "note"),
]


@pytest.fixture(scope="module")
def centred(session: Session) -> dict[str, float]:
    """Frame-centre error in px just after each camera entry ends."""
    tl = [{"at": "+0.3", "target": "camera", "dur": 0.8, **e} for e, _ in MOVES]
    timeline.load(session, _board([_canvas(ELEMENTS_, tl, 6)]))
    out: dict[str, float] = {}
    end = 0.0
    for e, want in MOVES:
        end += 0.3 + 0.8
        boxes = _boxes(session, end + 0.05)
        if isinstance(want, list):
            scale = boxes["ok"]["scale"]  # the camera's on-screen scale, the same on every row
            x, y, w, h = want
            # the region's centre, through the camera: it lands on the frame centre
            got = (MID[0], MID[1])
            assert scale == pytest.approx(K * e["scale"])
            ref = boxes["note"]["box"]  # note's laid-out design box is at (500, 300)
            cx = ref["x"] + (x + w / 2 - 500) * scale
            cy = ref["y"] + (y + h / 2 - 300) * scale
            out[f"{e['action']} {want}"] = _off((cx, cy), got)
        else:
            out[f"{e['action']} {e['to']}"] = _off(_centre(boxes[want]["box"]), MID)
    return out


def camera_target_center_error_px(centred: dict[str, float]) -> float:
    return max(centred.values())


def test_zoom_to_centres_target(session: Session, centred: dict[str, float]) -> None:
    error = camera_target_center_error_px(centred)
    print(f"camera_target_center_error_px = {error:.3f} over {len(centred)} moves: {centred}")
    assert error <= CENTRE_PX
    # zoomed in 2x on `ok` at the end of the first entry: its box is twice its rest size
    ok = _boxes(session, 1.15)["ok"]
    assert ok["box"]["w"] == pytest.approx(160 * K * 2, abs=1)
    assert ok["scale"] == pytest.approx(2 * K)


def test_camera_eases_and_seek_order_free(session: Session) -> None:
    tl = [{"at": 0.2, "target": "camera", "action": "zoom-to", "to": "ok", "scale": 2, "dur": 1}]
    timeline.load(session, _board([_canvas(ELEMENTS_, tl, 1.6)]))
    times = [0.1, 0.3, 0.5, 0.7, 0.9, 1.1, 1.4]
    forward = [_boxes(session, t)["ok"]["box"] for t in times]
    backward = [_boxes(session, t)["ok"]["box"] for t in reversed(times)][::-1]
    assert forward == backward
    ws = [b["w"] for b in forward]
    assert ws == sorted(ws) and ws[0] < ws[-1]


def test_follow_tracks_cursor(session: Session) -> None:
    cursor = {"id": "ptr", "type": "cursor", "at": [100, 100]}
    tl = [
        {"at": 0, "target": "camera", "action": "follow", "to": "ptr", "scale": 1.5, "dur": 0.4},
        {"at": 0.6, "target": "ptr", "action": "move", "to": "ok", "dur": 1},
        {"at": "+0.2", "target": "ptr", "action": "move", "to": [200, 500], "dur": 1},
    ]
    timeline.load(session, _board([_canvas([*ELEMENTS_, cursor], tl, 3.5)]))
    tips = {t: _boxes(session, t)["ptr"]["tip"] for t in (0.5, 0.9, 1.3, 1.7, 2.2, 2.6, 3.2)}
    errors = {t: _off((tip["x"], tip["y"]), MID) for t, tip in tips.items()}
    print(f"follow: tip-to-centre px {errors}")
    assert max(errors.values()) <= CENTRE_PX
    # the cursor does move, on the page as in the design: the camera tracks it
    world = {t: _boxes(session, t)["ok"]["box"]["x"] for t in (0.5, 1.7, 3.2)}
    assert len({round(x) for x in world.values()}) == 3


def test_pan_by_after_follow_leaves_the_target(session: Session) -> None:
    # follow lasts until the next camera entry: a pan `by` moves from where the camera was
    # when the pan started, and the camera then stays put while the cursor moves on
    cursor = {"id": "ptr", "type": "cursor", "at": [300, 200]}
    tl = [
        {"at": 0, "target": "camera", "action": "follow", "to": "ptr", "scale": 1.5, "dur": 0.4},
        {"at": 0.5, "target": "camera", "action": "pan", "by": [200, 0], "dur": 0.3},
        {"at": 1.0, "target": "ptr", "action": "move", "to": "ok", "dur": 1},
    ]
    timeline.load(session, _board([_canvas([*ELEMENTS_, cursor], tl, 2.5)]))
    tip = _boxes(session, 0.9)["ptr"]["tip"]
    assert _off((tip["x"], tip["y"]), (MID[0] - 200 * 1.5 * K, MID[1])) <= CENTRE_PX
    oks = [_boxes(session, t)["ok"]["box"] for t in (0.9, 1.5, 2.2)]
    assert all(_off((b["x"], b["y"]), (oks[0]["x"], oks[0]["y"])) <= 0.01 for b in oks)


def test_shake_is_seeded_and_ends_at_rest(session: Session) -> None:
    def frames(seed: int) -> list[float]:
        tl = [{"at": 0.2, "target": "camera", "action": "shake", "seed": seed, "dur": 0.6}]
        timeline.load(session, _board([_canvas(ELEMENTS_, tl, 1.2)]))
        return [_boxes(session, t)["ok"]["box"]["x"] for t in (0.1, 0.3, 0.4, 0.5, 0.6, 1.0)]

    a, b, c = frames(1), frames(1), frames(2)
    assert a == b and a != c
    assert a[0] == pytest.approx(a[-1], abs=0.01)  # at rest before and after
    assert len({round(x, 2) for x in a[1:5]}) > 1


def _font_min(session: Session, tl: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
    text = {"id": "small", "type": "text", "text": "Small print", "size": 24, "at": [520, 320]}
    timeline.load(session, _board([_canvas([text], tl, 2, size=SIZE)]))
    measures = session.measure()
    found = browser_checks(measures, preset("readme-gif"))  # 1280 px frame, 800 px GIF
    return [f.code for f in found], measures


def test_zoomed_out_small_text_reports_font_min(session: Session) -> None:
    # 24 px shows at 15 px in the 800 px GIF: readable at camera scale 1 ...
    codes, measures = _font_min(session, [])
    assert "E-FONT-MIN" not in codes
    assert [
        m["scale"]
        for m in measures
        if "frozen" not in m and m["pointer"].startswith("/scenes/0/canvas")
    ] == [1]
    # ... but at 7.5 px while the camera is zoomed out to 0.5, even if it zooms back in later
    tl = [
        {"at": 0, "target": "camera", "action": "zoom-to", "to": "small", "scale": 0.5},
        {"at": "+0.2", "target": "camera", "action": "zoom-to", "to": "small", "scale": 3},
    ]
    codes, measures = _font_min(session, tl)
    assert "E-FONT-MIN" in codes
    small = next(m for m in measures if m["pointer"] == "/scenes/0/canvas/elements/0/text")
    assert small["scale"] == pytest.approx(0.5)
    # overflow is judged at camera scale 1: zoomed in 3x the text runs off the frame, no error
    assert "E-OVERFLOW" not in codes


def test_font_min_samples_an_overshooting_zoom(session: Session) -> None:
    # `spring` overshoots: zooming out to 0.5 dips below 0.5 on the way
    tl = [{"at": 0, "target": "camera", "action": "zoom-to", "to": "small", "scale": 0.5,
           "ease": "spring", "dur": 1}]  # fmt: skip
    _, measures = _font_min(session, tl)
    small = next(m for m in measures if m["pointer"] == "/scenes/0/canvas/elements/0/text")
    assert small["scale"] < 0.48


def test_camera_entries_are_checked() -> None:
    tl = [
        {"at": 0, "target": "ok", "action": "zoom-to", "to": "ok"},
        {"at": 1, "target": "camera", "action": "follow", "to": "nope"},
        {"at": 2, "target": "camera", "action": "fade-in"},
        {"at": 3, "target": "camera", "action": "pan", "by": [40, 0]},
    ]
    board = _board([_canvas(ELEMENTS_, tl, 4)])
    found = [(f.code, f.pointer) for f in static_checks(board) if f.code.startswith("E-")]
    assert found == [
        ("E-ACTION", "/scenes/0/canvas/timeline/0/action"),
        ("E-TARGET", "/scenes/0/canvas/timeline/1/to"),
        ("E-ACTION", "/scenes/0/canvas/timeline/2/action"),
    ]


def test_camera_actions_registered() -> None:
    for name in CAMERA_ACTIONS:
        act = ACTIONS[name]
        assert act.camera and act.example["target"] == "camera" and act.example["action"] == name
    assert not any(set(CAMERA_ACTIONS) & set(e.actions) for e in ELEMENTS.values())


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(CAMERA_ACTIONS) <= set(names["actions"])
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)

"""Action `genie-out` / `genie-in` (`runtime/actions/genie.js`, registry entries in
`actions_genie.py`): an element drawn as 24 horizontal strips, each with its own
transform, minimises into (or rises out of) a point or an element.

Gate: `genie_reverse_seek_diffs == 0`, the number of frames whose PNG differs when the
genie scenes are seeked backwards instead of forwards (frame = f(t), no strip outlives
its seek).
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
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
K = min(SIZE[0] / 1080, SIZE[1] / 608)  # a 1080 x 608 canvas letterboxed into 1280 x 720
STRIPS = 24
WIN = {"id": "win", "type": "frame-window", "title": "Notes", "at": [140, 80, 520, 340]}
# a shape, not a button: a button's edges re-raster unevenly under anything that moves over
# them (any action, not only genie), which a pixel-exact seek-order test would pick up
DOCK = {
    "id": "dock",
    "type": "shape",
    "kind": "rect",
    "fill": "accent",
    "radius": 16,
    "at": [820, 500, 120, 60],
}
# the union of the strips' boxes, page px, at the current frame
STRIP_BOXES = """() => [...document.querySelectorAll('[data-warp="genie"]')]
  .flatMap((w) => [...w.children]).map((n) => n.getBoundingClientRect())
  .filter((r) => r.width > 0 || r.height > 0).map((r) => [r.left, r.top, r.right, r.bottom])"""


def _board(tl: list[Any], dur: float = 3.0) -> dict[str, Any]:
    canvas = {"size": [1080, 608], "elements": [WIN, DOCK], "timeline": tl}
    scene = {"canvas": canvas, "dur": dur, "transition": "cut"}
    resolved = resolve({"version": 1, "title": "genie", "scenes": [scene]}, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _strips(session: Session, t: float) -> list[list[float]]:
    session.seek(t)
    out: list[list[float]] = session.page.evaluate(STRIP_BOXES)
    return out


def _union(rects: list[list[float]]) -> tuple[float, float, float, float]:
    return (
        min(r[0] for r in rects),
        min(r[1] for r in rects),
        max(r[2] for r in rects),
        max(r[3] for r in rects),
    )


def test_genie_registered_in_and_out() -> None:
    assert ACTIONS["genie-in"].enter and not ACTIONS["genie-out"].enter
    assert ACTIONS["genie-out"].targets == ("to",)
    assert ACTIONS["genie-out"].params["required"] == ["to"]


def genie_reverse_seek_diffs(session: Session) -> int:
    tl = [
        {"at": 0.2, "target": "win", "action": "genie-out", "to": "dock", "dur": 1},
        {"at": 1.5, "target": "win", "action": "genie-in", "to": [900, 80], "dur": 1},
    ]
    timeline.load(session, _board(tl))
    times = [round(0.1 * i, 2) for i in range(30)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    # mid-flight frames really are strips, and the element is hidden after genie-out
    assert len(_strips(session, 0.7)) == STRIPS
    assert _strips(session, 1.35) == []
    return sum(forward[t] != backward[t] for t in times)


def test_genie_reverse_seek(session: Session) -> None:
    diffs = genie_reverse_seek_diffs(session)
    print(f"genie_reverse_seek_diffs = {diffs}")
    assert diffs == 0


def test_genie_ends_at_target_box(session: Session) -> None:
    tl = [{"at": 0.2, "target": "win", "action": "genie-out", "to": "dock", "dur": 1}]
    timeline.load(session, _board(tl, 2.0))
    dock = next(r for r in session.boxes(0) if r["target"] == "dock")["box"]
    want = (dock["x"], dock["y"], dock["x"] + dock["w"], dock["y"] + dock["h"])
    # just before the end the strips fill the dock's box; at the start, the window's
    near = _strips(session, 0.2 + 0.998)
    assert len(near) == STRIPS
    got = _union(near)
    print(f"genie end box {got} vs dock {want}")
    assert max(abs(a - b) for a, b in zip(got, want, strict=True)) <= 2
    first = _union(_strips(session, 0.2 + 0.002))
    win = next(r for r in session.boxes(0) if r["target"] == "win")["box"]
    rest = (win["x"], win["y"], win["x"] + win["w"], win["y"] + win["h"])
    assert max(abs(a - b) for a, b in zip(first, rest, strict=True)) <= 3
    # strips leave in order: the band nearest the target moves first (a curved neck)
    mid = _strips(session, 0.6)
    widths = [r[2] - r[0] for r in mid]
    assert widths[-1] < widths[0]


def test_genie_in_rises_from_a_point(session: Session) -> None:
    tl = [{"at": 0.5, "target": "win", "action": "genie-in", "to": [900, 80], "dur": 1}]
    timeline.load(session, _board(tl, 2.0))
    assert _strips(session, 0.2) == []  # hidden until it starts (an enter action)
    near = _union(_strips(session, 0.5 + 0.05))
    dock = next(r for r in session.boxes(0) if r["target"] == "dock")["box"]
    ox, oy = dock["x"] - 820 * K, dock["y"] - 500 * K  # the letterbox offset
    assert abs((near[0] + near[2]) / 2 - (900 * K + ox)) <= 3
    assert abs(near[1] - (80 * K + oy)) <= 3
    assert near[3] - near[1] <= 0.1 * 340 * K  # still near the point
    assert _strips(session, 1.6) == []  # at rest: the element itself, no strips


def _box(session: Session, target: str) -> tuple[float, float, float, float]:
    b = next(r for r in session.boxes(0) if r["target"] == target)["box"]
    return (b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"])


def _near(got: tuple[float, ...], want: tuple[float, ...], tol: float) -> bool:
    return max(abs(a - b) for a, b in zip(got, want, strict=True)) <= tol


def test_genie_after_slide_starts_displaced_and_ends_at_target(session: Session) -> None:
    # slide-out leaves the window 200 px to the right; genie then pours it from there into
    # the dock (the slide's offset is not added again on top of the target)
    tl = [
        {"at": 0.1, "target": "win", "action": "slide-out", "from": "right", "by": 200, "dur": 0.3},
        {"at": 0.5, "target": "win", "action": "genie-out", "to": "dock", "dur": 1},
    ]
    timeline.load(session, _board(tl, 2.0))
    x0, y0, x1, y1 = _box(session, "win")
    assert _near(_union(_strips(session, 0.5 + 0.002)), (x0 + 200 * K, y0, x1 + 200 * K, y1), 3)
    assert _near(_union(_strips(session, 0.5 + 0.998)), _box(session, "dock"), 2)


def test_genie_on_a_nested_element(session: Session) -> None:
    # an element `in` the window: its strips start on its own box and end on the dock's,
    # drawn there over everything (not clipped by the window, nor under the dock)
    card = {
        "id": "card",
        "type": "shape",
        "kind": "rect",
        "fill": "#ff0000",
        "in": "win",
        "at": [60, 40, 160, 90],
    }
    tl = [{"at": 0.2, "target": "card", "action": "genie-out", "to": "dock", "dur": 1}]
    canvas = {"size": [1080, 608], "elements": [WIN, DOCK, card], "timeline": tl}
    scene = {"canvas": canvas, "dur": 2.0, "transition": "cut"}
    resolved = resolve({"version": 1, "title": "genie", "scenes": [scene]}, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)
    assert _near(_union(_strips(session, 0.2 + 0.002)), _box(session, "card"), 3)
    dock = _box(session, "dock")
    assert _near(_union(_strips(session, 0.2 + 0.998)), dock, 2)
    shot = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    px = shot.getpixel((int((dock[0] + dock[2]) / 2), int((dock[1] + dock[3]) / 2)))
    assert isinstance(px, tuple)
    r, g, b = px[:3]
    assert r > 200 and g < 60 and b < 60, px

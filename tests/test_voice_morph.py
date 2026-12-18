"""Voice, call and morph (R32, R33): `waveform` and `ripple` (`elements_people.py`,
`runtime/elements/people.js`), `frame-device` `screen: call` (`elements_frames.py`,
`runtime/elements/frames.js`) and the `morph` action (`actions_motion.py`,
`runtime/actions/motion.js`).

Gate: `reverse_seek_diffs == 0` over a board with an animated-level waveform, a ripple, a
call screen and a popup morphing into a consent dialog.
"""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)  # canvas size too, so page px are design px
BARS = """(id) => [...document.querySelectorAll(`[data-el='${id}'] [data-bar]`)]
  .map((b) => b.getBoundingClientRect().height)"""
BOX = """(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
  return [r.x, r.y, r.width, r.height]; }"""
OPACITY = "(id) => Number(getComputedStyle(document.querySelector(`[data-el='${id}']`)).opacity)"
TEXT = "(sel) => document.querySelector(sel).textContent"


def _board(elements: list[Any], tl: list[Any], dur: float = 4.0) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "elements": elements, "timeline": tl}
    return {"version": 1, "title": "voice", "scenes": [{"canvas": canvas, "dur": dur}]}


def _load(session: Session, elements: list[Any], tl: list[Any], dur: float = 4.0) -> None:
    board = _board(elements, tl, dur)
    assert canvas_checks(board) == []
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _box(session: Session, sel: str) -> list[float]:
    box: list[float] = session.page.evaluate(BOX, sel)
    return box


def test_waveform_level_zero_draws_flat_bars(session: Session) -> None:
    elements = [
        {"id": "flat", "type": "waveform", "bars": 24, "level": 0, "at": [100, 100, 400, 80]},
        {"id": "live", "type": "waveform", "bars": 24, "level": 0.6, "at": [100, 300, 400, 80]},
        {"id": "fade", "type": "waveform", "level": 0.8, "at": [100, 500, 400, 80]},
    ]
    tl = [{"at": 0.5, "dur": 1, "target": "fade", "action": "animate", "to": {"level": 0}}]
    _load(session, elements, tl)
    session.seek(1.3)
    flat, live = session.page.evaluate(BARS, "flat"), session.page.evaluate(BARS, "live")
    assert len(flat) == len(live) == 24
    assert max(flat) - min(flat) < 0.01 and min(flat) > 0
    assert max(live) - min(live) > 10  # bars of a speaking level differ
    session.seek(1.7)
    assert session.page.evaluate(BARS, "live") != live  # and move with t
    session.seek(0.4)
    fading = session.page.evaluate(BARS, "fade")
    assert max(fading) - min(fading) > 10
    session.seek(1.5)  # the animated level reached 0
    fading = session.page.evaluate(BARS, "fade")
    assert max(fading) - min(fading) < 0.01


def test_ripple_rings_grow_and_fade_with_time(session: Session) -> None:
    _load(
        session,
        [{"id": "r", "type": "ripple", "rings": 3, "period": 1.5, "at": [500, 200, 200, 200]}],
        [],
    )
    radii = "() => [...document.querySelectorAll(\"[data-el='r'] circle\")]"
    radii += ".map((c) => c.r.baseVal.value)"
    session.seek(0.0)
    at0 = session.page.evaluate(radii)
    assert len(at0) == 3 and len(set(at0)) == 3  # rings evenly out of phase
    session.seek(1.5)  # one period later, the same picture
    assert session.page.evaluate(radii) == pytest.approx(at0, abs=1e-6)
    session.seek(0.5)
    assert session.page.evaluate(radii) != pytest.approx(at0, abs=1e-6)


def test_call_screen_timer_counts_with_time(session: Session) -> None:
    phone = {
        "id": "ph",
        "type": "frame-device",
        "screen": "call",
        "caller": "Support",
        "timer": 58,
        "at": [500, 80],
    }
    _load(session, [phone], [], dur=80)
    timer = "[data-el='ph'] [data-call='timer']"
    for t, shown in ((0.0, "00:58"), (1.99, "00:59"), (3.2, "01:01"), (70.0, "02:08")):
        session.seek(t)
        assert session.page.evaluate(TEXT, timer) == shown, t
    assert session.page.evaluate(TEXT, "[data-el='ph'] [data-call='caller']") == "Support"
    ends = "() => document.querySelectorAll(\"[data-el='ph'] [data-call='end']\").length"
    assert session.page.evaluate(ends) == 1


def _shapes() -> list[dict[str, Any]]:
    return [
        {"id": "pop", "type": "shape", "fill": "#3366ff", "radius": 8, "at": [100, 100, 200, 120]},
        {"id": "big", "type": "shape", "fill": "#ff6633", "radius": 40, "at": [500, 300, 400, 260]},
    ]


MORPH = {"at": 1, "dur": 1, "target": "pop", "action": "morph", "to": "big", "ease": "linear"}
LAYER = "[data-warp='morph']"


def test_morph_end_box_equals_target_box(session: Session) -> None:
    _load(session, _shapes(), [MORPH])
    session.seek(1.5)
    mid = _box(session, LAYER)
    assert max(abs(a - b) for a, b in zip(mid, [300, 200, 300, 190], strict=True)) <= 1
    radius = (
        "(sel) => parseFloat(getComputedStyle(document.querySelector(sel)).borderTopLeftRadius)"
    )
    assert abs(session.page.evaluate(radius, LAYER) - 24) <= 0.5
    fades = (
        f'() => [...document.querySelector("{LAYER}").children].map((c) => Number(c.style.opacity))'
    )
    assert session.page.evaluate(fades) == pytest.approx([0.5, 0.5])  # contents crossfade
    session.seek(1.999)
    end = _box(session, LAYER)
    error = max(abs(a - b) for a, b in zip(end, [500, 300, 400, 260], strict=True))
    print(f"morph_end_box_error_px = {error:.3f}")
    assert error <= 1
    assert abs(session.page.evaluate(radius, LAYER) - 40) <= 0.5
    session.seek(2.0)
    assert session.page.evaluate(f'() => document.querySelector("{LAYER}")') is None
    assert _box(session, "[data-el='big']") == pytest.approx([500, 300, 400, 260], abs=0.5)


def test_morph_target_hidden_until_end(session: Session) -> None:
    _load(session, _shapes(), [MORPH])
    for t, pop, big in ((0.0, 1, 0), (0.9, 1, 0), (1.5, 0, 0), (2.0, 0, 1), (3.0, 0, 1)):
        session.seek(t)
        assert session.page.evaluate(OPACITY, "pop") == pop, t
        assert session.page.evaluate(OPACITY, "big") == big, t
    bad = _board(_shapes(), [{**MORPH, "to": "ghost"}])
    findings = [(f.pointer, f.code) for f in canvas_checks(bad)]
    assert findings == [("/scenes/0/canvas/timeline/0/to", "E-TARGET")]


def test_voice_morph_reverse_seek_identical_frames(session: Session) -> None:
    elements = [
        {"id": "wave", "type": "waveform", "bars": 20, "level": 0.2, "at": [60, 60, 360, 90]},
        {"id": "ring", "type": "ripple", "rings": 3, "period": 1.2, "at": [80, 220, 220, 220]},
        {"id": "ph", "type": "frame-device", "screen": "call", "caller": "Front desk",
         "at": [460, 60]},
        {"id": "pop", "type": "popup", "title": "Sign in", "url": "accounts.example.com",
         "at": [800, 60]},
        {"id": "ok", "type": "consent", "title": "Allow access?", "items": ["Read files"],
         "allow": "Allow", "deny": "Cancel", "at": [780, 300]},
    ]  # fmt: skip
    tl = [
        {"at": 0.3, "dur": 1.2, "target": "wave", "action": "animate", "to": {"level": 0.9}},
        {"at": 0.8, "dur": 1.0, "target": "pop", "action": "morph", "to": "ok"},
    ]
    _load(session, elements, tl)
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 20
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0

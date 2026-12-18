"""Action `animate` (`runtime/actions/motion.js`, `runtime/tween.js`, registry entry in
`actions_motion.py`): property tweens (`at`, `size`, `fill`, `stroke`, `color`, `opacity`,
`rotate`, `scale`) with `ease` names, cubic-bezier lists and `steps(n)` (R24).

Gate: `reverse_seek_diffs == 0`, the number of frames whose PNG differs when an animated
scene is seeked backwards instead of forwards (frame = f(t)).
"""

import hashlib
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
BOX = {"id": "box", "type": "shape", "kind": "rect", "fill": "#ff0000", "at": [200, 200, 160, 100]}
LABEL = {"id": "label", "type": "text", "text": "Hello", "color": "#000000", "at": [600, 200]}


def _board(tl: list[Any], dur: float = 3.0) -> dict[str, Any]:
    canvas = {"size": [1080, 608], "elements": [BOX, LABEL], "timeline": tl}
    scene = {"canvas": canvas, "dur": dur, "transition": "cut"}
    return {"version": 1, "title": "animate", "scenes": [scene]}


def _resolved(tl: list[Any], dur: float = 3.0) -> dict[str, Any]:
    resolved = resolve(_board(tl, dur), Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _style(session: Session, selector: str, prop: str) -> str:
    js = "([s, p]) => getComputedStyle(document.querySelector(s))[p]"
    out: str = session.page.evaluate(js, [selector, prop])
    return out


def _rgb(css: str) -> tuple[float, ...]:
    return tuple(float(v) for v in css[css.index("(") + 1 : css.index(")")].split(",")[:3])


def _oklab(rgb: tuple[float, ...]) -> tuple[float, float, float]:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb)
    lc = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    mc = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    sc = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * lc + 0.7936177850 * mc - 0.0040720468 * sc,
        1.9779984951 * lc - 2.4285922050 * mc + 0.4505937099 * sc,
        0.0259040371 * lc + 0.7827717662 * mc - 0.8086757660 * sc,
    )


def _srgb(lab: tuple[float, float, float]) -> tuple[float, ...]:
    ll, a, b = lab
    lc = (ll + 0.3963377774 * a + 0.2158037573 * b) ** 3
    mc = (ll - 0.1055613458 * a - 0.0638541728 * b) ** 3
    sc = (ll - 0.0894841775 * a - 1.2914855480 * b) ** 3
    lin = (
        4.0767416621 * lc - 3.3077115913 * mc + 0.2309699292 * sc,
        -1.2684380046 * lc + 2.6097574011 * mc - 0.3413193965 * sc,
        -0.0041960863 * lc - 0.7034186147 * mc + 1.7076147010 * sc,
    )

    def enc(c: float) -> float:
        c = min(1.0, max(0.0, c))
        return 255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)

    return tuple(enc(c) for c in lin)


def _bezier(x1: float, y1: float, x2: float, y2: float, x: float) -> float:
    """CSS cubic-bezier progress at x, by bisection on the curve parameter (reference)."""

    def at(a: float, b: float, s: float) -> float:
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s**3

    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if at(x1, x2, mid) < x else (lo, mid)
    return at(y1, y2, (lo + hi) / 2)


def _eases(session: Session, spec: Any, xs: list[float]) -> list[float]:
    js = "([spec, xs]) => xs.map(reelspec.tween.ease(spec))"
    out: list[float] = session.page.evaluate(js, [spec, xs])
    return out


def test_animate_rotate_30_at_end_measures_30_degrees(session: Session) -> None:
    tl = [{"at": 0.5, "target": "box", "action": "animate", "dur": 0.4, "to": {"rotate": 30}}]
    timeline.load(session, _resolved(tl))
    session.seek(1.5)
    m = _style(session, '[data-el="box"]', "transform")
    a, b = (float(v) for v in m[m.index("(") + 1 :].split(",")[:2])
    deg = math.degrees(math.atan2(b, a))
    print(f"rotate at end = {deg:.3f} deg")
    assert abs(deg - 30) < 0.01


def test_animate_fill_midpoint_is_oklab_mix(session: Session) -> None:
    tl = [
        {"at": 0.5, "target": "box", "action": "animate", "dur": 1, "ease": "linear"}
        | {"to": {"fill": "#0000ff"}}
    ]
    timeline.load(session, _resolved(tl))
    session.seek(1.0)
    got = _rgb(_style(session, '[data-el="box"] rect', "fill"))
    a, b = _oklab((255, 0, 0)), _oklab((0, 0, 255))
    want = _srgb(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2))
    print(f"fill midpoint {got} vs OKLab {want}")
    assert max(abs(g - w) for g, w in zip(got, want, strict=True)) <= 2
    assert got[1] > 60  # an sRGB mix would be (128, 0, 128); OKLab's (140, 83, 162)
    session.seek(2.0)
    assert _rgb(_style(session, '[data-el="box"] rect', "fill")) == (0, 0, 255)
    session.seek(0.2)
    assert _rgb(_style(session, '[data-el="box"] rect', "fill")) == (255, 0, 0)


def test_cubic_bezier_ease_matches_reference_curve(session: Session) -> None:
    xs = [i / 20 for i in range(21)]
    curves: list[tuple[Any, tuple[float, float, float, float]]] = [
        ([0.2, 0, 0, 1], (0.2, 0, 0, 1)),
        ([0.68, -0.6, 0.32, 1.6], (0.68, -0.6, 0.32, 1.6)),
        ("ease", (0.25, 0.1, 0.25, 1)),
        ("ease-in-out", (0.42, 0, 0.58, 1)),
    ]
    for spec, (x1, y1, x2, y2) in curves:
        got = _eases(session, spec, xs)
        worst = max(abs(g - _bezier(x1, y1, x2, y2, x)) for g, x in zip(got, xs, strict=True))
        print(f"ease {spec}: worst error {worst:.5f}")
        assert worst <= 0.01, spec


def test_steps_four_ease_has_four_levels(session: Session) -> None:
    xs = [i / 100 for i in range(100)]  # [0, 1): the end (1) is its own level
    levels = sorted(set(_eases(session, "steps(4)", xs)))
    assert levels == [0, 0.25, 0.5, 0.75]
    assert _eases(session, "steps(4)", [1]) == [1]


def test_overlapping_animate_same_key_gives_e_timeline() -> None:
    def hits(tl: list[Any]) -> list[str]:
        return [f.pointer for f in canvas_checks(_board(tl)) if f.code == "E-TIMELINE"]

    fill = {"target": "box", "action": "animate", "dur": 1, "to": {"fill": "accent"}}
    turn = {"target": "box", "action": "animate", "dur": 1, "to": {"rotate": 90}}
    assert hits([{**fill, "at": 0}, {**fill, "at": 0.5}]) == ["/scenes/0/canvas/timeline/1"]
    assert hits([{**fill, "at": 0}, {**fill, "at": 1}]) == []  # back to back
    assert hits([{**fill, "at": 0}, {**turn, "at": 0.5}]) == []  # other keys at once
    assert hits([{**turn, "at": 0}, {"at": 0.2, "target": "box", "action": "wiggle"}]) == [
        "/scenes/0/canvas/timeline/1"
    ]


def test_animate_schema_and_every_element_accepts_it() -> None:
    entry = {"at": 0, "target": "label", "action": "animate", "to": {"color": "accent"}}
    for ease in ("ease-out", [0.2, 0, 0, 1], "steps(3)"):
        assert resolve(_board([{**entry, "ease": ease}]), Path(".")).ok, ease
        assert canvas_checks(_board([{**entry, "ease": ease}])) == []
    bad = resolve(_board([{**entry, "to": {"tilt": 3}}]), Path("."))
    assert [f.code for f in bad.findings] == ["E-SCHEMA"]
    assert "tilt" in bad.findings[0].message
    for ease in ("steps(0)", [0.2, 0, 1]):
        assert not resolve(_board([{**entry, "ease": ease}]), Path(".")).ok, ease


def reverse_seek_diffs(session: Session) -> int:
    tl = [
        {"at": 0.2, "target": "box", "action": "animate", "dur": 1, "ease": [0.2, 0, 0, 1]}
        | {"to": {"fill": "accent", "rotate": 45, "scale": 1.2, "at": [300, 260]}},
        {"at": 1.4, "target": "box", "action": "animate", "dur": 0.8, "ease": "steps(4)"}
        | {"to": {"fill": "#00aa55", "size": [220, 60], "opacity": 0.5, "stroke": "ink"}},
        {"at": 0.4, "target": "label", "action": "animate", "dur": 1, "ease": "spring"}
        | {"to": {"color": "accent", "rotate": -20}, "origin": "left"},
    ]
    timeline.load(session, _resolved(tl))
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 10  # it really moves
    return sum(forward[t] != backward[t] for t in times)


def test_animate_reverse_seek_identical_frames(session: Session) -> None:
    diffs = reverse_seek_diffs(session)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0

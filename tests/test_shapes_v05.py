"""`set`, `grow` and stroke styles (R25): `set` on text and shapes with `animate` keys
(`runtime/actions/inplace.js`), `grow` with `axis`, `origin` and `to` on shape, bar, svg,
image and card (`runtime/actions/ai.js`), and `dash`, `stroke-width`, `fill: none` and
`fill: shimmer` on shapes and svg (`runtime/elements/basic.js`).

Gate: `baseline_frame_hash_diffs == 0`, the frames of the v0.2–v0.4 boards in `V04_BOARDS`
that differ from `tests/baselines/v04_frame_hashes.json` (CI renders that baseline from the
base revision on its own runner and points `REELSPEC_V04_BASELINE` at it, as for v0.1).

Regenerate the baseline (only on purpose) with the base revision's code first on the path:
`PYTHONPATH=<base checkout>/src uv run python tests/test_shapes_v05.py <out.json>`.
"""

import hashlib
import json
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from test_v01_compat import held_frame_hashes, same_browser, v01_frame_hash_diffs

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
V04_BASELINE = ROOT / "tests" / "baselines" / "v04_frame_hashes.json"
V04_BOARDS = (
    "examples/clean/canvas-ask.yaml",
    "examples/brand/board.yaml",
    "tests/fixtures/shapes/v04-basics.yaml",
)
SIZE = (1280, 720)
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80">'
    '<path d="M10 70 L60 10 L110 70" fill="#ff0000" stroke="#00ff00" stroke-width="2"/></svg>'
)


def _shape(eid: str, at: list[float], **fields: Any) -> dict[str, Any]:
    return {"id": eid, "type": "shape", "kind": "rect", "fill": "#3366ff", "at": at, **fields}


def _board(elements: list[Any], tl: list[Any], dur: float = 3.0) -> dict[str, Any]:
    canvas = {"size": [1280, 720], "elements": elements, "timeline": tl}
    scene = {"canvas": canvas, "dur": dur, "transition": "cut"}
    return {"version": 1, "title": "shapes", "scenes": [scene]}


def _load(session: Session, elements: list[Any], tl: list[Any], base: Path = Path(".")) -> None:
    board = _board(elements, tl)
    assert canvas_checks(board) == []
    resolved = resolve(board, base)
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def v04_frame_hashes() -> dict[str, list[str]]:
    """Frame hashes of `V04_BOARDS`, rendered by the imported reelspec with `pace: hold`."""
    return {key: held_frame_hashes(ROOT / key) for key in V04_BOARDS}


def baseline_frame_hash_diffs() -> int:
    """Frames of `V04_BOARDS` whose hash differs from the baseline (missing or extra count)."""
    baseline = json.loads(Path(os.environ.get("REELSPEC_V04_BASELINE", V04_BASELINE)).read_text())
    diffs = 0
    for key, new in v04_frame_hashes().items():
        old = baseline[key]
        diffs += sum(a != b for a, b in zip(old, new, strict=False)) + abs(len(old) - len(new))
    return diffs


def test_v01_and_v04_baselines_unchanged() -> None:
    # first in the file: it renders with its own browser, before the module's session opens
    v01, v04 = v01_frame_hash_diffs(), baseline_frame_hash_diffs()
    print(f"v01_frame_hash_diffs = {v01}, baseline_frame_hash_diffs = {v04}")
    assert (v01, v04) == (0, 0)


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _rect(session: Session, eid: str) -> dict[str, float]:
    js = "(id) => document.querySelector(`[data-el='${id}']`).getBoundingClientRect().toJSON()"
    out: dict[str, float] = session.page.evaluate(js, eid)
    return out


def _style(session: Session, selector: str, prop: str) -> str:
    js = "([s, p]) => getComputedStyle(document.querySelector(s))[p]"
    out: str = session.page.evaluate(js, [selector, prop])
    return out


def test_grow_axis_x_origin_left_keeps_left_edge(session: Session) -> None:
    grow = {"at": 0.5, "dur": 1, "action": "grow", "ease": "linear", "axis": "x"}
    tl = [
        {**grow, "target": "a", "origin": "left", "to": 300},
        {**grow, "target": "b", "origin": "right", "to": 300},
        {**grow, "target": "c", "axis": "y", "origin": "bottom", "to": 120},
    ]
    _load(session, [_shape("a", [100, 100, 100, 60]), _shape("b", [100, 300, 100, 60]),
                    _shape("c", [600, 300, 100, 60])], tl)  # fmt: skip
    rects = {}
    for t in (0.2, 1.0, 2.0, 0.2):
        session.seek(t)
        rects[t] = {k: _rect(session, k) for k in "abc"}
    start, mid, end = rects[0.2], rects[1.0], rects[2.0]
    scale = start["a"]["width"] / 100  # the page's letterbox scale
    print(f"grow x/left: left {start['a']['left']:.2f} -> {end['a']['left']:.2f}")
    assert abs(end["a"]["width"] - 300 * scale) < 0.5
    assert start["a"]["width"] < mid["a"]["width"] < end["a"]["width"]
    for r in (mid, end):
        assert abs(r["a"]["left"] - start["a"]["left"]) < 0.5
        assert abs(r["a"]["height"] - start["a"]["height"]) < 0.5
        assert abs(r["b"]["right"] - start["b"]["right"]) < 0.5
        assert abs(r["c"]["bottom"] - start["c"]["bottom"]) < 0.5
    assert abs(end["c"]["height"] - 120 * scale) < 0.5
    assert abs(end["c"]["width"] - start["c"]["width"]) < 0.5


def test_set_text_on_text_element_changes_text_at_time(session: Session) -> None:
    label = {"id": "label", "type": "text", "text": "Hello", "at": [100, 100]}
    tl = [
        {"at": 1.0, "target": "label", "action": "set", "text": "Bye"},
        {"at": 1.5, "target": "box", "action": "set", "opacity": 0.5, "rotate": 90},
        {"at": 1.5, "target": "label", "action": "set", "color": "#ff0000"},
    ]
    _load(session, [label, _shape("box", [400, 100, 100, 60])], tl)
    text = "() => document.querySelector(\"[data-el='label']\").textContent"
    seen = {}
    for t in (0.5, 1.2, 2.0, 0.5):
        session.seek(t)
        seen[t] = (session.page.evaluate(text), _style(session, "[data-el='box']", "opacity"))
    assert seen[0.5] == ("Hello", "1")
    assert seen[1.2] == ("Bye", "1")
    assert seen[2.0] == ("Bye", "0.5")
    session.seek(2.0)
    assert _style(session, "[data-el='label'] div", "color") == "rgb(255, 0, 0)"
    assert _rect(session, "box")["height"] > _rect(session, "box")["width"]  # turned 90°


def test_set_and_grow_fields_are_checked() -> None:
    def codes(elements: list[Any], entry: dict[str, Any]) -> list[str]:
        board = _board(elements, [{"at": 0, "target": "x", **entry}])
        found = canvas_checks(board) + resolve(board, Path(".")).findings
        return [f.code for f in found]

    box = [_shape("x", [0, 0, 100, 100])]
    assert codes(box, {"action": "set", "fill": "accent", "scale": 1.2}) == []
    assert codes(box, {"action": "set", "opacity": 3}) == ["E-ACTION"]
    assert codes(box, {"action": "set", "text": "Hi"}) == ["E-ACTION"]
    assert codes(box, {"action": "grow", "to": [200, 80]}) == []
    assert codes(box, {"action": "grow", "to": 200, "axis": "z"}) == ["E-SCHEMA"]
    image = [{"id": "x", "type": "image", "src": "shot.png", "at": [0, 0, 80, 80]}]
    assert "E-ACTION" not in codes(image, {"action": "grow", "to": 120})
    card = [{"id": "x", "type": "card", "title": "T", "at": [0, 0, 80, 80]}]
    assert codes(card, {"action": "grow", "to": 120, "axis": "y", "origin": "top"}) == []


def test_fill_none_shape_has_no_accent_fill(session: Session) -> None:
    ring = _shape("ring", [100, 100, 200, 120], fill="none", stroke="#00ff00")
    bare = _shape("bare", [400, 100, 200, 120], fill="none")
    _load(session, [ring, bare], [{"at": 0.5, "target": "bare", "action": "draw"}])
    for t in (0.8, 2.0):
        session.seek(t)
        for eid in ("ring", "bare"):
            assert _style(session, f"[data-el='{eid}'] rect", "fill") == "none"
    assert _style(session, "[data-el='ring'] rect", "stroke") == "rgb(0, 255, 0)"


def test_dash_shape_stroke_has_dasharray(session: Session, tmp_path: Path) -> None:
    (tmp_path / "art.svg").write_text(SVG)
    box = _shape("box", [100, 100, 200, 120], stroke="#00ff00", dash=[6, 4])
    box["stroke-width"] = 3
    art: dict[str, Any] = {"id": "art", "type": "svg", "src": "art.svg", "at": [400, 100, 120, 80]}
    art |= {"dash": [8, 2], "fill": "none", "stroke": "#0000ff", "stroke-width": 5}
    _load(session, [box, art], [{"at": 0.5, "target": "box", "action": "draw", "dur": 1}], tmp_path)
    session.seek(1.0)  # drawing: the draw's own dash
    assert _style(session, "[data-el='box'] rect", "strokeDasharray") != "6px, 4px"
    session.seek(2.0)
    assert _style(session, "[data-el='box'] rect", "strokeDasharray") == "6px, 4px"
    assert _style(session, "[data-el='box'] rect", "strokeWidth") == "3px"
    path = "[data-el='art'] path"
    got = [_style(session, path, p) for p in ("strokeDasharray", "fill", "stroke", "strokeWidth")]
    assert got == ["8px, 2px", "none", "rgb(0, 0, 255)", "5px"]


def reverse_seek_diffs(session: Session) -> int:
    """Frames that differ when a shimmer, grow and set scene is seeked backwards."""
    tl = [
        {"at": 0.4, "target": "bar", "action": "grow", "axis": "x", "origin": "left", "to": 600},
        {"at": 0.9, "target": "skel", "action": "set", "fill": "#ff8800"},
        {"at": 1.2, "target": "skel", "action": "set", "fill": "shimmer"},
        {"at": 1.6, "target": "skel", "action": "grow", "to": [300, 160], "dur": 0.6},
    ]
    skel = _shape("skel", [100, 100, 400, 80], fill="shimmer", radius=12)
    bar = _shape("bar", [100, 300, 200, 40], fill="shimmer")
    _load(session, [skel, bar], tl)
    times = [round(0.1 * i, 2) for i in range(27)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    assert len(set(forward.values())) > 20  # the shimmer moves with t
    return sum(forward[t] != backward[t] for t in times)


def test_shimmer_reverse_seek_identical_frames(session: Session) -> None:
    diffs = reverse_seek_diffs(session)
    print(f"reverse_seek_diffs = {diffs}")
    assert diffs == 0


if __name__ == "__main__":
    import reelspec

    print(f"rendering with {Path(reelspec.__file__).parent}", file=sys.stderr)
    same_browser()
    Path(sys.argv[1]).write_text(json.dumps(v04_frame_hashes(), indent=1) + "\n")

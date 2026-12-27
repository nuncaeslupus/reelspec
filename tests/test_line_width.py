"""Line width: `width` on callout, balloon and icon, and `animate` `to: {width}` on every
element that draws a line."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.canvas import canvas_checks, has_line
from reelspec.elements import ELEMENTS
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

Json = dict[str, Any]
# 4 px wide on the page in a 100 px box: 20 units, drawn at a fifth
SVG = "<svg viewBox='0 0 500 500'><path d='M0 250H500' stroke='red' stroke-width='20'/></svg>"
# each lined element, and what draws its line
LINES: dict[str, tuple[Json, str]] = {
    "shape": ({"kind": "rect", "stroke": "accent", "at": [100, 100, 200, 100]}, "rect"),
    "svg": ({"src": "l.svg", "at": [100, 100, 100, 100]}, "path"),
    "arrow": ({"from": [100, 600], "to": [500, 300]}, "path"),
    "highlight": ({"target": "box"}, "rect"),
    "connector": ({"from": "box", "to": "far"}, "path"),
    "callout": ({"text": "Here", "target": "box"}, "line"),
    "balloon": ({"text": "Hello", "target": "box"}, "path"),
    "icon": ({"name": "check", "at": [600, 100, 96, 96]}, "svg"),
    "clock": ({"time": "8:00", "at": [600, 100, 200, 200]}, "circle"),
    "map": ({"area": "spain", "at": [600, 100, 300, 300]}, "path"),
}
WIDTH = """([sel]) => { const n = document.querySelector("[data-el='x'] " + sel);
  return parseFloat(getComputedStyle(n).strokeWidth); }"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _board(name: str, *entries: Json, **props: Any) -> Json:
    box = {"type": "shape", "kind": "rect", "at": [500, 300, 200, 100]}
    others = [{"id": "box", **box}, {"id": "far", **box, "at": [900, 500, 100, 100]}]
    el = {"id": "x", "type": name, **LINES[name][0], **props}
    canvas = {"size": [1280, 720], "elements": [*others, el], "timeline": list(entries)}
    return {"version": 1, "title": "t", "scenes": [{"canvas": canvas, "dur": 3}]}


def _width(session: Session, tmp: Path, name: str, board: Json, t: float) -> float:
    (tmp / "l.svg").write_text(SVG)
    resolved = resolve(board, tmp)
    assert resolved.ok, resolved.findings
    assert [*validate(board), *canvas_checks(resolved.board)] == []
    timeline.load(session, resolved.board)
    session.seek(2.9)  # and back: a frame depends on its time alone
    session.seek(t)
    out: float = session.page.evaluate(WIDTH, [LINES[name][1]])
    return out * {"icon": 96 / 24, "svg": 100 / 500}.get(name, 1)  # from units of the viewBox


def test_every_lined_element_is_covered() -> None:
    # a diagram's piece is never written: tests/test_diagram_pieces.py
    assert set(LINES) == {n for n in ELEMENTS if has_line(n)} - {"diagram-piece"}


@pytest.mark.parametrize(("name", "usual"), [("callout", 3), ("balloon", 0), ("icon", 8)])
def test_width_sets_the_line(session: Session, tmp_path: Path, name: str, usual: float) -> None:
    if usual:
        assert _width(session, tmp_path, name, _board(name), 1) == pytest.approx(usual)
    assert _width(session, tmp_path, name, _board(name, width=6), 1) == pytest.approx(6)


@pytest.mark.parametrize("name", LINES)
def test_animate_width_goes_from_the_own_width(session: Session, tmp_path: Path, name: str) -> None:
    go = {"at": 1, "target": "x", "action": "animate", "to": {"width": 20}, "dur": 1,
          "ease": "linear"}  # fmt: skip
    own = _width(session, tmp_path, name, _board(name), 0)
    own = 0 if name == "balloon" else own
    for t, share in ((0.5, 0), (1.5, 0.5), (2.5, 1)):
        got = _width(session, tmp_path, name, _board(name, go), t)
        assert got == pytest.approx(own + (20 - own) * share, abs=0.05) or (name, t) == (
            "balloon",
            0.5,
        )


def test_svg_width_is_px_while_the_picture_grows(session: Session, tmp_path: Path) -> None:
    to = {"width": 10, "size": [300, 300]}
    go = {"at": 0, "target": "x", "action": "animate", "to": to, "dur": 1, "ease": "linear"}
    for t, px in ((0.5, 9), (2, 10)):  # halfway: its own 4 px, grown to 8 with the picture, to 10
        got = _width(session, tmp_path, "svg", _board("svg", go), t)
        size = session.page.evaluate("document.querySelector(\"[data-el='x']\").offsetWidth")
        assert got / 100 * size == pytest.approx(px, abs=0.05)


def test_svg_width_of_a_non_scaling_stroke_is_px_already(session: Session, tmp_path: Path) -> None:
    global SVG
    plain = SVG
    SVG = plain.replace("<path", "<path vector-effect='non-scaling-stroke'")
    go = {"at": 0, "target": "x", "action": "animate", "to": {"width": 10}, "dur": 1}
    try:
        assert _width(session, tmp_path, "svg", _board("svg", go), 2) * 5 == pytest.approx(10)
    finally:
        SVG = plain


@pytest.mark.parametrize("side", ["top", "bottom", "left", "right"])
@pytest.mark.parametrize("name", ["callout", "balloon"])
@pytest.mark.parametrize("width", [1, 3, 6, 10, 16])
def test_a_thick_line_keeps_clear_of_the_target(
    session: Session, tmp_path: Path, name: str, side: str, width: int
) -> None:
    _width(session, tmp_path, name, _board(name, side=side, width=width), 1)
    gap = session.page.evaluate(
        """([name, side]) => {
      const el = document.querySelector("[data-el='x'] " + (name === 'callout' ? 'line' : 'path'));
      const m = el.getScreenCTM(), b = el.getBBox();
      const w = parseFloat(getComputedStyle(el).strokeWidth) / 2;
      const t = document.querySelector("[data-el='box']").getBoundingClientRect();
      const [x0, y0] = [m.e + b.x - w, m.f + b.y - w];
      const [x1, y1] = [x0 + b.width + 2 * w, y0 + b.height + 2 * w];
      return { top: t.top - y1, bottom: y0 - t.bottom, left: t.left - x1,
        right: x0 - t.right }[side]; }""",
        [name, side],
    )
    assert gap == pytest.approx(4, abs=0.1) or (name == "balloon" and 2 <= gap <= 8)


def test_balloon_outline_grows_with_a_longer_text(session: Session, tmp_path: Path) -> None:
    flip = {"at": 0.5, "target": "x", "action": "flip", "text": "one\ntwo\nthree", "dur": 0.4}
    _width(session, tmp_path, "balloon", _board("balloon", flip, width=4), 2)
    path, text = session.page.evaluate("""() => {
      const el = document.querySelector("[data-el='x']");
      return [el.querySelector('path').getBBox().height,
        el.querySelector('div').offsetHeight]; }""")
    assert text > 90 and path == pytest.approx(text)


def test_balloon_outline_leaves_nothing_under_its_text(session: Session, tmp_path: Path) -> None:
    kind = {"at": 0.2, "target": "x", "action": "typewriter", "dur": 2}
    board = _board("balloon", kind, text="one\ntwo\nthree", width=4, color="#ff000080")
    _width(session, tmp_path, "balloon", board, 0.6)
    seen = session.page.evaluate("""() => {
      const el = document.querySelector("[data-el='x']");
      const on = [...el.querySelectorAll('svg *')]
        .filter((n) => getComputedStyle(n).display !== 'none');
      return [on.map((n) => getComputedStyle(n).fill), on[0].getBBox().height,
        getComputedStyle(el.querySelector('div')).backgroundColor, el.offsetHeight]; }""")
    assert seen[0] == ["rgba(255, 0, 0, 0.5)"] and seen[2] == "rgba(0, 0, 0, 0)"
    assert seen[1] == pytest.approx(seen[3] + 12)  # the whole box and its tail, all along


@pytest.mark.parametrize(("name", "props", "more", "ok"), [
    ("shape", {"stroke": "none"}, [], False),
    ("shape", {"stroke": "none", "hand": True}, [], True),
    ("shape", {"stroke": "none"}, [{"action": "animate", "to": {"stroke": "ink"}}], True),
    ("shape", {"stroke": "none"}, [{"action": "set", "stroke": "ink"}], True),
    ("shape", {"stroke": "none"}, [{"action": "draw"}], True),
    ("highlight", {"kind": "marker"}, [], False),
    ("highlight", {"kind": "spotlight"}, [], False),
    ("highlight", {"kind": "circle"}, [], True),
])  # fmt: skip
def test_width_needs_a_line_drawn(name: str, props: Json, more: list[Json], ok: bool) -> None:
    go = {"at": 0, "target": "x", "action": "animate", "to": {"width": 9}, "dur": 1}
    board = _board(name, *({"at": 0, "target": "x", **e} for e in more), go, **props)
    assert ("E-ACTION" in [f.code for f in canvas_checks(board)]) is not ok


def test_set_replaces_an_animated_width(session: Session, tmp_path: Path) -> None:
    go = {"at": 0, "target": "x", "action": "animate", "to": {"width": 20}, "dur": 1}
    for field in ("width", "stroke-width"):
        then = {"at": 2, "target": "x", "action": "set", field: 5}
        assert _width(session, tmp_path, "shape", _board("shape", go, then), 2.5) == 5


@pytest.mark.parametrize("action", [{"action": "animate", "to": {"width": 9}},
                                    {"action": "set", "width": 9}])  # fmt: skip
def test_width_without_a_line_gives_e_action(action: Json) -> None:
    board = _board("shape", {"at": 0, "target": "word", **action})
    board["scenes"][0]["canvas"]["elements"].append(
        {"id": "word", "type": "text", "text": "a", "at": [0, 0]}
    )
    assert [f.code for f in canvas_checks(board)] == ["E-ACTION"]

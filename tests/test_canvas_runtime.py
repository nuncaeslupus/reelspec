"""The page's canvas engine (`runtime/canvas.js`): frame = f(t), layout, registries, anim.

The element and action registries fill up with the runtime tasks; these tests register
fixture entries in the page (and, for `anim`, the matching Python actions) and load raw
boards straight into the page.
"""

from collections.abc import Iterator
from typing import Any

import pytest

from reelspec import canvas
from reelspec.actions import ACTIONS, Action
from reelspec.elements import ELEMENTS
from reelspec.runtime import RUNTIME_PREFIX, PageError, Session
from reelspec.templates import obj

SIZE = (1280, 720)

# Fixture entries: a coloured box, a move, an enter fade and a camera zoom.
FIXTURE_JS = """() => {
  reelspec.element('box', {size: [100, 60], build(node, el) {
    node.style.background = el.fill || '#3a6';
    const c = document.createElement('div'); c.style.cssText = 'position:absolute;inset:10px';
    node.appendChild(c);
    return {content: c, update(st) { node.style.borderRadius = (st.props.round || 0) + 'px'; }};
  }});
  reelspec.action('nudge', {dur: 0.5, apply(st, p, e) {
    st.tx += (e.by ? e.by[0] : 40) * p; st.ty += (e.by ? e.by[1] : 0) * p; st.rotate += 20 * p;
    st.props.round = 30 * p;
  }});
  reelspec.element('stack', {size: [100, 20], build(node) {
    return {update(st) { node.style.height = st.props.items.length * 20 + 'px'; }};
  }});
  reelspec.action('push', {dur: 0.2, apply(st, p, e) { st.props.items.push(e.item); }});
  reelspec.action('fade-in', {dur: 0.4, enter: true, apply(st, p) { st.opacity *= p; }});
  reelspec.action('zoom-to', {dur: 0.9, apply(cam, p, e, ctx) {
    const b = ctx.box(e.to), s = e.scale || 1;
    cam.x += (b.x + b.w / 2 - cam.x) * p; cam.y += (b.y + b.h / 2 - cam.y) * p;
    cam.scale += (s - cam.scale) * p;
  }});
}"""
FIXTURE_ACTIONS = [
    Action("nudge", "Move by.", obj([]), 0.5),
    Action("fade-in", "Fade in.", obj([]), 0.4),
    Action("zoom-to", "Zoom the camera.", obj([]), 0.9, True),
]

CANVAS: dict[str, Any] = {
    "size": [800, 600],
    "bg": "#20243a",
    "elements": [
        {"id": "a", "type": "box", "at": [100, 50, 200, 100], "fill": "#c33"},
        {"id": "b", "type": "box", "at": ["50%", "50%"]},
        {"id": "c", "type": "box", "in": "a", "at": ["10%", 0, "50%", "50%"], "fill": "#fc3"},
        {"id": "d", "type": "box", "at": [600, 400, 120, 120], "fill": "#36c"},
    ],
    "timeline": [
        {"at": 0, "target": "a", "action": "fade-in"},
        {"at": "+0.1", "target": "b", "action": "nudge", "by": [120, 40], "ease": "spring"},
        {"at": 0.2, "target": "c", "action": "nudge", "ease": "soft"},
        {"at": "+0", "target": "camera", "action": "zoom-to", "to": "d", "scale": 1.5},
        {"at": 1.0, "target": "d", "action": "nudge", "dur": 0.8, "ease": "in-out", "by": [-80, 0]},
        {"at": "+0.2", "target": "camera", "action": "zoom-to", "to": "a", "ease": "linear"},
    ],
}
BOARD: dict[str, Any] = {
    "version": 1,
    "title": "canvas",
    "scenes": [{"canvas": CANVAS, "dur": 4}],
}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        s.page.evaluate(FIXTURE_JS)
        s.load(BOARD)
        yield s


def _frames(session: Session, times: list[float]) -> dict[float, bytes]:
    out: dict[float, bytes] = {}
    for t in times:
        session.seek(t)
        out[t] = session.screenshot("png")
    return out


def test_canvas_reverse_seek_identical_frames(session: Session) -> None:
    times = [i * 0.25 for i in range(17)]
    forward = _frames(session, times)
    backward = _frames(session, times[::-1])
    assert len(set(forward.values())) > 5  # the canvas does move
    assert [t for t in times if forward[t] != backward[t]] == []


def _boxes(session: Session, t: float) -> dict[str, dict[str, float]]:
    rows: list[dict[str, Any]] = session.page.evaluate("t => reelspec.boxes(t)", t)
    assert {r["scene"] for r in rows} == {0}
    return {r["target"]: r["box"] for r in rows}


def _near(box: dict[str, float], x: float, y: float, w: float, h: float) -> bool:
    return all(abs(box[k] - v) <= 0.5 for k, v in zip("xywh", (x, y, w, h), strict=True))


def test_canvas_layout_letterboxes_design_space(session: Session) -> None:
    # 800x600 in 1280x720: scale 1.2, offset 160 px left and right.
    boxes = _boxes(session, 0.0)
    assert _near(boxes["a"], 160 + 120, 60, 240, 120)
    assert _near(boxes["b"], 160 + 480, 360, 120, 72)  # default size, at 50% / 50%
    # inside a's content box (a minus 10 px each side: 180x80 design px)
    assert _near(boxes["c"], 280 + 12 + 18 * 1.2, 60 + 12, 90 * 1.2, 40 * 1.2)


def test_canvas_boxes_follow_actions_and_camera(session: Session) -> None:
    before = _boxes(session, 0.1)["b"]
    after = _boxes(session, 0.6)["b"]  # nudge on b runs 0.5 .. 1.0 with a spring ease
    assert after["x"] != before["x"]
    # camera centred on d's laid-out box at 1.5x by 1.6 s; d itself moved 80 design px left
    zoomed = _boxes(session, 1.9)["d"]
    cx, cy = zoomed["x"] + zoomed["w"] / 2, zoomed["y"] + zoomed["h"] / 2
    assert abs(cx - (640 - 80 * 1.5 * 1.2)) < 1 and abs(cy - 360) < 1
    assert zoomed["w"] > 120 * 1.2 * 1.4


def test_canvas_enter_first_element_hidden_before_its_entry(session: Session) -> None:
    opacity = "() => getComputedStyle(document.querySelector('[data-el=\"a\"]')).opacity"
    session.seek(0.0)
    assert float(session.page.evaluate(opacity)) == 0
    session.seek(0.5)
    assert float(session.page.evaluate(opacity)) == 1


@pytest.fixture
def py_actions(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for a in FIXTURE_ACTIONS:
        monkeypatch.setitem(ACTIONS, a.name, a)
    yield


@pytest.mark.usefixtures("py_actions")
def test_canvas_anim_is_latest_entry_end(session: Session) -> None:
    # entries end at 0.4, 0.9, 0.7, 1.6, 1.8 and 1.8 + 0.2 + 0.9 = 2.9
    unfixed = {**BOARD, "scenes": [{"canvas": CANVAS}]}
    anims = session.anims(unfixed)
    assert anims == pytest.approx([2.9])
    assert anims == pytest.approx([canvas.anim(unfixed["scenes"][0])])
    result = session.load(unfixed)
    assert result["scenes"][0]["anim"] == pytest.approx(2.9)
    session.load(BOARD)


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()  # a fresh page: no fixture entries
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)


def test_canvas_unknown_element_type_is_a_page_error(session: Session) -> None:
    bad = {**BOARD, "scenes": [{"canvas": {"elements": [{"type": "nope"}]}, "dur": 1}]}
    with pytest.raises(PageError, match="nope"):
        session.load(bad)
    session.load(BOARD)


def test_canvas_in_place_prop_mutation_does_not_persist_across_seeks(session: Session) -> None:
    stack: dict[str, Any] = {
        "elements": [{"id": "s", "type": "stack", "at": [0, 0], "items": ["a"]}]
    }
    stack["timeline"] = [{"at": 0.5, "target": "s", "action": "push", "item": "b"}]
    board = {**BOARD, "scenes": [{"canvas": stack, "dur": 2}]}
    try:
        session.load(board)
        fresh = _boxes(session, 1.0)["s"]
        for t in (1.5, 0.8, 1.9, 0.6):
            session.seek(t)
        again = _boxes(session, 1.0)["s"]
        assert again == fresh
        assert _boxes(session, 0.2)["s"]["h"] * 2 == fresh["h"]  # one item before the push
    finally:
        session.load(BOARD)


def _stage_bg(session: Session) -> str:
    js = "() => getComputedStyle(document.querySelector('.canvas-stage')).backgroundColor"
    out: str = session.page.evaluate(js)
    return out


@pytest.mark.parametrize(
    ("bg", "var"),
    [("card", "--panel"), ("accent2", "--ac2"), ("ground", "--bg"), ("userBubble", "--me")],
)
def test_canvas_bg_theme_tokens_resolve(session: Session, bg: str, var: str) -> None:
    board = {**BOARD, "scenes": [{"canvas": {"bg": bg, "elements": []}, "dur": 1}]}
    probe = "v => { const d = document.createElement('div'); d.style.background = `var(${v})`;"
    probe += " document.body.appendChild(d); const c = getComputedStyle(d).backgroundColor;"
    probe += " d.remove(); return c; }"
    try:
        session.load(board)
        session.seek(0.5)
        assert _stage_bg(session) == session.page.evaluate(probe, var)
    finally:
        session.load(BOARD)


def test_canvas_bg_unknown_bare_word_is_a_page_error(session: Session) -> None:
    for ok in ("tomato", "#123456"):
        session.load({**BOARD, "scenes": [{"canvas": {"bg": ok, "elements": []}, "dur": 1}]})
    bad = {**BOARD, "scenes": [{"canvas": {"bg": "crad", "elements": []}, "dur": 1}]}
    try:
        with pytest.raises(PageError, match="crad"):
            session.load(bad)
    finally:
        session.load(BOARD)


def test_canvas_positioned_text_has_real_layout_box(session: Session) -> None:
    # The camera centres on the text's layout box (ctx.box); a 0x0 box would aim at its corner.
    canvas = {
        "elements": [{"id": "t", "type": "text", "text": "Hello there", "at": [100, 100]}],
        "timeline": [{"at": 0, "target": "camera", "action": "zoom-to", "to": "t", "dur": 0.1}],
    }
    try:
        session.load({**BOARD, "scenes": [{"canvas": canvas, "dur": 1}]})
        live = _boxes(session, 0.5)["t"]
        assert live["w"] > 0 and live["h"] > 0
        cx, cy = live["x"] + live["w"] / 2, live["y"] + live["h"] / 2
        assert abs(cx - SIZE[0] / 2) <= 0.5 and abs(cy - SIZE[1] / 2) <= 0.5
    finally:
        session.load(BOARD)

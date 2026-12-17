"""Cursor actions on the `cursor` element (`runtime/actions/cursor.js`, registry entries in
`actions_cursor.py`): move, hover, click, tap, swipe, type and scroll.

Gate: `cursor_click_offset_px <= 2`, the largest distance between the cursor's tip and the
centre of what it moved to, at each click or tap: a canvas element by id, by field pointer
and a point, and a template field from an overlay timeline.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

SIZE = (1280, 720)
CURSOR_ACTIONS = ("move", "hover", "click", "tap", "swipe", "type", "scroll")
CLICK_PX = 2.0
K = SIZE[0] / 1080  # a 1080 x 608 canvas letterboxed into 1280 x 720
OY = (SIZE[1] - 608 * K) / 2


def _board(scenes: list[Any]) -> dict[str, Any]:
    resolved = resolve({"version": 1, "title": "cursor", "scenes": scenes}, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


def _canvas(elements: list[Any], tl: list[Any], dur: float) -> dict[str, Any]:
    canvas = {"size": [1080, 608], "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _boxes(session: Session, t: float) -> dict[str, dict[str, Any]]:
    return {r["target"]: r for r in session.boxes(t)}


def _page(x: float, y: float) -> tuple[float, float]:
    return x * K, OY + y * K


def _centre(b: dict[str, float]) -> tuple[float, float]:
    return b["x"] + b["w"] / 2, b["y"] + b["h"] / 2


BUTTONS = [
    {"id": "ok", "type": "button", "text": "OK", "at": [700, 420, 160, 56]},
    {"id": "go", "type": "button", "text": "Go", "at": [180, 120, 140, 50]},
]
CLICKS = [  # (move `to`, action at the target, the target's id or None for a point)
    ("ok", "click"),
    ("/canvas/elements/1", "click"),
    ([520, 300], "tap"),
]


@pytest.fixture(scope="module")
def clicked(session: Session) -> dict[str, float]:
    """Tip-to-centre distance in px at the middle of each click and tap."""
    tl: list[dict[str, Any]] = []
    for to, act in CLICKS:
        tl += [
            {"at": "+0.2", "target": "ptr", "action": "move", "to": to, "dur": 0.6},
            {"at": "+0", "target": "ptr", "action": act},
        ]
    cursor = {"id": "ptr", "type": "cursor", "at": [60, 560]}
    title = {"title": {"text": "reelspec", "sub": "Promo videos"}, "transition": "cut", "dur": 2}
    title["overlays"] = {
        "elements": [{"id": "hand", "type": "cursor", "kind": "hand", "at": [40, 40]}],
        "timeline": [
            {"at": 0.2, "target": "hand", "action": "move", "to": "/title/sub"},
            {"at": "+0", "target": "hand", "action": "click"},
        ],
    }
    board = _board([_canvas([*BUTTONS, cursor], tl, 4), title])
    scenes = timeline.load(session, board).scenes
    out: dict[str, float] = {}
    end = 0.0
    for i, (to, act) in enumerate(CLICKS):
        end += 0.2 + 0.6
        mid = end + ACTIONS[act].dur / 2
        end += ACTIONS[act].dur
        boxes = _boxes(session, mid)
        tip = boxes["ptr"]["tip"]
        if isinstance(to, list):
            want = _page(to[0], to[1])
        else:
            want = _centre(boxes["ok" if to == "ok" else "go"]["box"])
        out[f"{i} {act} {to}"] = max(abs(tip["x"] - want[0]), abs(tip["y"] - want[1]))
    t = scenes[1].start + 0.2 + ACTIONS["move"].dur + ACTIONS["click"].dur / 2
    tip = _boxes(session, t)["hand"]["tip"]
    session.seek(t)
    sub = next(m for m in session.measure() if m["pointer"] == "/scenes/1/title/sub")["text"]
    want = _centre(sub)
    out["overlay click /title/sub"] = max(abs(tip["x"] - want[0]), abs(tip["y"] - want[1]))
    return out


def cursor_click_offset_px(clicked: dict[str, float]) -> float:
    return max(clicked.values())


def test_cursor_tip_on_target_at_click(clicked: dict[str, float]) -> None:
    offset = cursor_click_offset_px(clicked)
    print(f"cursor_click_offset_px = {offset:.3f} over {len(clicked)} clicks: {clicked}")
    assert offset <= CLICK_PX


def test_move_path_is_eased_and_seek_order_free(session: Session) -> None:
    cursor = {"id": "ptr", "type": "cursor", "at": [100, 100]}
    tl = [{"at": 0.2, "target": "ptr", "action": "move", "to": [900, 500], "dur": 1}]
    timeline.load(session, _board([_canvas([cursor], tl, 1.6)]))
    times = [0.1, 0.3, 0.5, 0.7, 0.9, 1.1, 1.4]
    forward = [_boxes(session, t)["ptr"]["tip"] for t in times]
    backward = [_boxes(session, t)["ptr"]["tip"] for t in reversed(times)][::-1]
    assert forward == backward
    xs = [p["x"] for p in forward]
    assert xs == sorted(xs) and xs[0] < xs[-1]
    assert xs[2] - xs[1] < xs[3] - xs[2]  # eased: faster mid-path than near its start


def _text_of(session: Session, eid: str) -> str:
    text: str = session.page.evaluate(
        "(id) => [...document.querySelectorAll('[data-el=\"' + id + '\"]')]"
        ".find(n => n.closest('.scene').style.visibility === 'visible').textContent.trim()",
        eid,
    )
    return text


def test_type_fills_last_clicked_field(session: Session) -> None:
    fields = [
        {"id": "a", "type": "composer", "placeholder": "First", "at": [100, 100, 500, 64]},
        {"id": "b", "type": "composer", "placeholder": "Second", "at": [100, 300, 500, 64]},
        {"id": "ptr", "type": "cursor", "at": [800, 500]},
    ]
    tl = [
        {"at": 0.1, "target": "ptr", "action": "move", "to": "b", "dur": 0.5},
        {"at": "+0", "target": "ptr", "action": "click"},
        {"at": "+0.1", "target": "ptr", "action": "type", "text": "Hello there", "cps": 11},
        {"at": "+0.1", "target": "a", "action": "type", "text": "Direct", "dur": 0.6},
    ]
    timeline.load(session, _board([_canvas(fields, tl, 3)]))
    start = 0.1 + 0.5 + ACTIONS["click"].dur + 0.1
    session.seek(start - 0.05)
    assert (_text_of(session, "a"), _text_of(session, "b")) == ("First", "Second")
    session.seek(start + 0.5 + 0.02)  # 11 cps: 5 characters typed
    assert _text_of(session, "b") == "Hello"
    session.seek(start + 1 + 0.1 + 0.6 + 0.05)
    assert (_text_of(session, "a"), _text_of(session, "b")) == ("Direct", "Hello there")


def test_scroll_moves_panel_content(session: Session) -> None:
    rows = [
        {"id": f"r{i}", "type": "text", "text": f"Row {i}", "in": "panel", "at": [10, 10 + 60 * i]}
        for i in range(8)
    ]
    elements = [
        {"id": "panel", "type": "card", "title": "Inbox", "at": [100, 80, 360, 300]},
        *rows,
        {"id": "ptr", "type": "cursor", "at": [700, 500]},
    ]
    tl = [
        {"at": 0.2, "target": "panel", "action": "scroll", "by": 120, "dur": 0.5},
        {"at": "+0.1", "target": "ptr", "action": "move", "to": "panel", "dur": 0.4},
        {"at": "+0", "target": "ptr", "action": "scroll", "by": 60, "dur": 0.4},
    ]
    timeline.load(session, _board([_canvas(elements, tl, 2.2)]))
    y = {t: _boxes(session, t)["r0"]["box"]["y"] for t in (0.1, 0.45, 0.8, 1.9)}
    assert y[0.1] > y[0.45] > y[0.8] > y[1.9]
    assert y[0.1] - y[0.8] == pytest.approx(120 * K, abs=1.5)
    assert y[0.8] - y[1.9] == pytest.approx(60 * K, abs=1.5)
    assert _boxes(session, 1.9)["panel"]["box"] == _boxes(session, 0.1)["panel"]["box"]


def test_cursor_entries_are_checked() -> None:
    elements = [
        {"id": "c", "type": "composer", "at": [100, 100, 500, 64]},
        {"id": "ptr", "type": "cursor", "at": [10, 10]},
    ]
    tl = [
        {"at": 0, "target": "ptr", "action": "type", "text": "x"},
        {"at": 1, "target": "ptr", "action": "move", "to": "nope"},
        {"at": 2, "target": "ptr", "action": "move", "to": "/canvas/elements/0"},
        {"at": 3, "target": "ptr", "action": "click"},
        {"at": 4, "target": "ptr", "action": "type", "text": "y"},
        {"at": 5, "target": "c", "action": "scroll", "by": 10},
    ]
    board = _board([_canvas(elements, tl, 6)])
    found = [(f.code, f.pointer) for f in static_checks(board) if f.code.startswith("E-")]
    assert found == [
        ("E-ACTION", "/scenes/0/canvas/timeline/0/action"),
        ("E-TARGET", "/scenes/0/canvas/timeline/1/to"),
        ("E-ACTION", "/scenes/0/canvas/timeline/5/action"),
    ]


def test_cursor_accepts_its_actions() -> None:
    assert set(CURSOR_ACTIONS) <= set(ELEMENTS["cursor"].actions)
    assert "type" in ELEMENTS["composer"].actions
    for name in CURSOR_ACTIONS:
        assert ACTIONS[name].example["action"] == name


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(CURSOR_ACTIONS) <= set(names["actions"])
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)


def _ring_visible(session: Session, eid: str) -> bool:
    shown: bool = session.page.evaluate(
        "(id) => [...document.querySelectorAll('[data-el=\"' + id + '\"]')]"
        ".find(n => n.closest('.scene').style.visibility === 'visible')"
        ".querySelector('i:not([data-tip])').style.visibility !== 'hidden'",
        eid,
    )
    return shown


def test_click_ripple_ends_with_the_click(session: Session) -> None:
    cursor = {"id": "ptr", "type": "cursor", "at": [300, 300]}
    tl = [
        {"at": 0.2, "target": "ptr", "action": "click"},
        {"at": 0.6, "target": "ptr", "action": "tap"},
    ]
    timeline.load(session, _board([_canvas([cursor], tl, 1.5)]))
    seen = {}
    for t in (0.1, 0.2 + ACTIONS["click"].dur / 2, 0.45, 0.6 + ACTIONS["tap"].dur / 2, 1.2):
        session.seek(t)
        seen[t] = _ring_visible(session, "ptr")
    assert list(seen.values()) == [False, True, False, True, False]


def _type_findings(elements: list[Any], before: list[Any]) -> list[str]:
    tl = [*before, {"at": 3, "target": "ptr", "action": "type", "text": "x"}]
    cursor = {"id": "ptr", "type": "cursor", "at": [10, 10]}
    board = _board([_canvas([*elements, cursor], tl, 5)])
    return [f.pointer for f in static_checks(board) if f.code == "E-ACTION"]


FIELD = [{"id": "c", "type": "composer", "at": [100, 100, 500, 64]}]
OK = [{"id": "b", "type": "button", "text": "OK", "at": [100, 300, 160, 56]}]


@pytest.mark.parametrize(
    ("elements", "before", "bad"),
    [
        (FIELD, [{"at": 0, "target": "ptr", "action": "move", "to": "c"}], False),
        (FIELD, [{"at": 0, "target": "ptr", "action": "move", "to": "/canvas/elements/0"}], False),
        (FIELD, [{"at": 0, "target": "ptr", "action": "move", "to": [300, 300]}], True),
        (FIELD, [{"at": 0, "target": "ptr", "action": "move", "to": [100, 100, 50, 50]}], True),
        (OK, [{"at": 0, "target": "ptr", "action": "move", "to": "b"}], True),
        (
            FIELD,
            [
                {"at": 0, "target": "ptr", "action": "move", "to": "c"},
                {"at": 0.9, "target": "ptr", "action": "swipe", "by": [10, 0]},
            ],
            True,
        ),
        (
            [*FIELD, *OK],
            [
                {"at": 0, "target": "ptr", "action": "move", "to": "c"},
                {"at": 1, "target": "ptr", "action": "click"},
                {"at": 1.5, "target": "ptr", "action": "move", "to": "b"},
            ],
            True,
        ),
    ],
)
def test_cursor_types_only_into_a_clicked_field(
    elements: list[Any], before: list[Any], bad: bool
) -> None:
    before = [*before, {"at": 2, "target": "ptr", "action": "click"}]
    found = _type_findings(elements, before)
    assert found == (["/scenes/0/canvas/timeline/" + str(len(before)) + "/action"] if bad else [])


def test_cursor_type_after_template_field_click_is_an_error() -> None:
    title = {"title": {"text": "reelspec", "sub": "Promo"}, "transition": "cut", "dur": 3}
    title["overlays"] = {
        "elements": [{"id": "hand", "type": "cursor", "at": [40, 40]}],
        "timeline": [
            {"at": 0.2, "target": "hand", "action": "move", "to": "/title/sub"},
            {"at": "+0", "target": "hand", "action": "click"},
            {"at": "+0.1", "target": "hand", "action": "type", "text": "x"},
        ],
    }
    found = [(f.code, f.pointer) for f in static_checks(_board([title]))]
    assert ("E-ACTION", "/scenes/0/overlays/timeline/2/action") in found


def test_runtime_cursor_type_without_field_is_a_no_op(session: Session) -> None:
    elements = [*OK, {"id": "ptr", "type": "cursor", "at": [10, 10]}]
    tl = [
        {"at": 0, "target": "ptr", "action": "move", "to": "b", "dur": 0.3},
        {"at": "+0", "target": "ptr", "action": "click"},
        {"at": "+0.1", "target": "ptr", "action": "type", "text": "zz", "dur": 0.3},
        {"at": "+0", "target": "ptr", "action": "move", "to": [600, 400], "dur": 0.3},
        {"at": "+0", "target": "ptr", "action": "click"},
        {"at": "+0.1", "target": "ptr", "action": "type", "text": "zz", "dur": 0.3},
    ]
    scene = _canvas(elements, tl, 3)
    timeline.load(session, {"version": 1, "title": "raw", "scenes": [scene]})
    session.seek(2.5)
    assert _text_of(session, "b") == "OK"

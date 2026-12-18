"""UI kit elements and their in-place actions (`runtime/elements/uikit.js`,
`runtime/actions/inplace.js`; registry entries in `elements_uikit.py` and
`actions_inplace.py`).

Gate: `uikit_components_failing_behaviour == 0`. A component fails if its `describe`
example renders blank, or any in-place action it accepts leaves the frame after the action
byte-identical to the frame before it.
"""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

UIKIT = (
    "composer", "bubble", "button", "card", "list", "modal", "popup", "consent", "toast",
    "checklist", "connector-row", "tooltip", "search", "table", "stepper",
)  # fmt: skip
IN_PLACE = ("set", "insert", "remove", "tick", "show-tooltip")
SIZE = (480, 320)
BG = "#20243a"
START = 0.2

Pair = tuple[str, str]
PAIRS: list[Pair] = [(e, a) for e in UIKIT for a in ELEMENTS[e].actions if a in IN_PLACE]


def _scene(elements: list[dict[str, Any]], tl: list[dict[str, Any]], dur: float) -> Any:
    canvas = {"size": list(SIZE), "bg": BG, "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _placed(name: str) -> dict[str, Any]:
    return {**ELEMENTS[name].example, "id": "x", "at": [40, 30, 400, 260]}


def _params(element: str, action: str) -> dict[str, Any]:
    """Params that change something visible on the element's `describe` example."""
    if action == "set":
        ex, targets = ELEMENTS[element].example, ELEMENTS[element].targets
        key = next(
            k
            for k, v in ex.items()
            if k != "type" and k not in targets and isinstance(v, str | list)
        )
        return {"props": {key: "Changed" if isinstance(ex[key], str) else ["Changed"]}}
    if action == "insert":
        return {"item": "New row", "index": 0}
    return {"index": 0} if action == "remove" else {}


def _pair_scene(element: str, action: str) -> Any:
    entry = {"at": START, "target": "x", "action": action, **_params(element, action)}
    return _scene([_placed(element)], [entry], round(START + ACTIONS[action].dur + 0.4, 2))


def _board(scenes: list[Any], **extra: Any) -> dict[str, Any]:
    raw = {"version": 1, "title": "uikit", "scenes": scenes, **extra}
    resolved = resolve(raw, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _shot(session: Session, t: float) -> bytes:
    session.seek(t)
    return session.screenshot("png")


def uikit_components_failing_behaviour(session: Session) -> list[str]:
    scenes = [_scene([_placed(e)], [], 0.5) for e in UIKIT]
    scenes += [_pair_scene(*p) for p in PAIRS]
    scenes.append(_scene([{"type": "shape", "fill": "transparent"}], [], 0.5))
    tl = timeline.load(session, _board(scenes))
    blank = _shot(session, tl.scenes[-1].start + 0.2)
    failing = {
        e
        for e, st in zip(UIKIT, tl.scenes, strict=False)
        if _shot(session, st.start + 0.2) == blank
    }
    for (element, _), st in zip(PAIRS, tl.scenes[len(UIKIT) :], strict=False):
        before = _shot(session, st.start + START - 0.1)
        after = _shot(session, st.start + st.dur - 0.05)
        if before == after:
            failing.add(element)
    return sorted(failing)


def test_every_uikit_component_renders_and_changes_state(session: Session) -> None:
    assert {a for _, a in PAIRS} == set(IN_PLACE)
    failing = uikit_components_failing_behaviour(session)
    print(f"uikit_components_failing_behaviour = {len(failing)} of {len(UIKIT)}: {failing}")
    assert failing == []


def _rows(session: Session) -> dict[str, float]:
    """Text -> top y (page px) of each list row on screen."""
    rows: dict[str, float] = session.page.evaluate(
        "() => Object.fromEntries([...document.querySelectorAll('.canvas-stage [data-row]')]"
        ".filter(r => r.closest('.scene').style.visibility === 'visible')"
        ".map(r => [r.textContent.trim(), r.getBoundingClientRect().top]))"
    )
    return rows


def test_insert_slides_rows_and_reverse_seeks(session: Session) -> None:
    lst = {"id": "l", "type": "list", "at": [40, 30, 400, 260], "items": ["Drive", "Calendar"]}
    tl = [
        {"at": 0.5, "target": "l", "action": "insert", "item": "GitHub", "index": 0, "dur": 0.4},
        {"at": 1.5, "target": "l", "action": "remove", "index": 1, "dur": 0.4},
    ]
    timeline.load(session, _board([_scene([lst], tl, 2.5)]))
    session.seek(0.3)
    before = _rows(session)
    assert list(before) == ["Drive", "Calendar"]
    session.seek(0.7)
    mid = _rows(session)
    session.seek(1.2)
    after = _rows(session)
    assert list(after) == ["GitHub", "Drive", "Calendar"]
    # the rows below the new one slide down, through the middle of their path
    for name in ("Drive", "Calendar"):
        assert before[name] < mid[name] < after[name]
    session.seek(2.2)
    assert list(_rows(session)) == ["GitHub", "Calendar"]
    session.seek(1.7)
    assert _rows(session)["Calendar"] < after["Calendar"]  # sliding up into Drive's place
    times = [0.3, 0.55, 0.7, 0.85, 1.2, 1.6, 1.7, 1.85, 2.2]
    forward = [_shot(session, t) for t in times]
    backward = [_shot(session, t) for t in reversed(times)][::-1]
    assert forward == backward
    assert len(set(forward)) >= 6


def _luma(png: bytes, xy: tuple[int, int]) -> float:
    r, g, b = Image.open(io.BytesIO(png)).convert("RGB").getpixel(xy)  # type: ignore[misc]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_modal_dims_backdrop(session: Session) -> None:
    modal = {**ELEMENTS["modal"].example, "id": "m", "at": [120, 80, 240, 160]}
    tl = [{"at": 0.5, "target": "m", "action": "scale-in", "dur": 0.4}]
    scene = _scene([modal], tl, 1.5)
    scene["canvas"]["bg"] = "#f4f1ea"
    timeline.load(session, _board([scene]))
    hidden, shown = _shot(session, 0.2), _shot(session, 1.2)
    corner = (10, 10)
    assert _luma(shown, corner) < 0.75 * _luma(hidden, corner)  # backdrop dimmed
    inside = (240, 160)
    assert _luma(shown, inside) != _luma(shown, corner)  # the dialog itself is not dimmed


def test_calm_theme_scale_in_renders_small(session: Session) -> None:
    modal = {**ELEMENTS["modal"].example, "id": "m", "at": [120, 80, 240, 160]}
    tl = [{"at": 0.5, "target": "m", "action": "scale-in", "dur": 0.4, "ease": "linear"}]
    timeline.load(session, _board([_scene([modal], tl, 1.5)], theme="calm"))
    width = {
        t: next(b["box"]["w"] for b in session.boxes(t) if b["target"] == "m") for t in (0.5, 1.2)
    }
    assert width[0.5] / width[1.2] == pytest.approx(0.96, abs=0.005)


@pytest.mark.parametrize(
    ("element", "props"),
    [("modal", {"buttons": "x"}), ("list", {"items": "x"}), ("button", {"text": 5}),
     ("button", {"nope": "x"})],
)  # fmt: skip
def test_set_props_are_checked_against_the_target(element: str, props: dict[str, Any]) -> None:
    entry = {"at": 0.2, "target": "x", "action": "set", "props": props}
    board = _board([_scene([_placed(element)], [entry], 1)])
    found = [(f.code, f.pointer) for f in static_checks(board)]
    assert found == [("E-ACTION", "/scenes/0/canvas/timeline/0/props")]


def test_tooltip_stays_centred_after_text_change(session: Session) -> None:
    btn = {"id": "b", "type": "button", "text": "Copy", "at": [180, 140, 120, 40]}
    tip = {"id": "t", "type": "tooltip", "text": "Hi", "target": "b"}
    tl = [
        {"at": 0.5, "target": "t", "action": "set", "props": {"text": "A much longer tooltip"}},
        {"at": 1, "target": "t", "action": "show-tooltip", "text": "Mid"},
    ]
    timeline.load(session, _board([_scene([btn, tip], tl, 1.5)]))
    for t in (0.2, 0.8, 1.4):
        boxes = {b["target"]: b["box"] for b in session.boxes(t)}
        session.seek(t)
        label = session.page.evaluate(
            "() => { const r = [...document.querySelectorAll('[data-el=t]')].find("
            "n => n.closest('.scene').style.visibility === 'visible').firstChild"
            ".getBoundingClientRect(); return {x: r.x, w: r.width}; }"
        )
        target = boxes["b"]
        assert abs(label["x"] + label["w"] / 2 - target["x"] - target["w"] / 2) <= 2, t
        assert abs(boxes["t"]["w"] - label["w"]) <= 2, t


def test_calm_theme_scale_in_is_small() -> None:
    modal = {**ELEMENTS["modal"].example, "id": "m"}
    tl = [
        {"at": 0, "target": "m", "action": "scale-in"},
        {"at": 1, "target": "m", "action": "scale-out", "from": 0.5},
    ]
    board = _board([_scene([modal], tl, 2)], theme="calm")
    entries = board["scenes"][0]["canvas"]["timeline"]
    assert entries[0]["from"] == pytest.approx(0.96)
    assert entries[1]["from"] == 0.5  # an explicit `from` wins


def test_uikit_examples_are_their_own_type() -> None:
    for name in UIKIT:
        assert ELEMENTS[name].example.get("type") == name
    assert set(IN_PLACE) <= set(ACTIONS)


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(UIKIT) <= set(ELEMENTS)
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)

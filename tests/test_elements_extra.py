"""Elements from v0.2's deferred list and their actions (`runtime/elements/extra.js`,
`runtime/actions/extra.js`; registry entries in `elements_extra.py` and `actions_extra.py`).

Gate: `element_action_pairs_failing_reverse_seek == 0`. Every accepted (element, action)
pair of `qr`, `extension-popup`, `sparkle`, `model-badge` and `sticker` gets its own canvas
scene built from the element's `describe` example; a pair fails if its frames differ
between seeking forward and in reverse, or never change.
"""

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import segno

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

EXTRA = ("qr", "extension-popup", "sparkle", "model-badge", "sticker")
NEW_ACTIONS = ("burst", "stick")
SIZE = (480, 320)
BG = "#20243a"
START = 0.1

Pair = tuple[str, str]
PAIRS: list[Pair] = [(e, a) for e in EXTRA for a in ELEMENTS[e].actions]


def _scene(elements: list[dict[str, Any]], tl: list[dict[str, Any]], dur: float) -> Any:
    canvas = {"size": list(SIZE), "bg": BG, "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _placed(name: str) -> dict[str, Any]:
    return {**ELEMENTS[name].example, "id": "x", "at": [120, 60, 240, 200]}


def _params(element: str, action: str) -> dict[str, Any]:
    """Params that change something visible on the element's `describe` example."""
    if action == "set":
        ex = ELEMENTS[element].example
        key = next(k for k, v in ex.items() if k != "type" and isinstance(v, str))
        return {"props": {key: "Changed"}}
    return {}


def _dur(action: str, params: dict[str, Any]) -> float:
    return float(params.get("dur", ACTIONS[action].dur))


def _pair_scene(element: str, action: str) -> Any:
    params = _params(element, action)
    entry = {"at": START, "target": "x", "action": action, **params}
    return _scene([_placed(element)], [entry], round(START + _dur(action, params) + 0.3, 2))


def _board(scenes: list[Any]) -> dict[str, Any]:
    resolved = resolve({"version": 1, "title": "extra", "scenes": scenes}, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _times(start: float, dur: float) -> list[float]:
    """Before the entry, through it (off the quarter points: a wiggle rests there), after."""
    through = (start + START + 0.01 + max(dur - 0.02, 0) * k for k in (0.15, 0.4, 0.65, 0.9))
    return [start + START - 0.05, *through, start + START + dur + 0.2]


def _shoot(session: Session, order: list[float]) -> dict[float, bytes]:
    out: dict[float, bytes] = {}
    for t in order:
        session.seek(t)
        out[t] = session.screenshot("png")
    return out


def element_action_pairs_failing_reverse_seek(session: Session) -> list[Pair]:
    """Pairs whose frames differ between forward and reverse seeking, or never change."""
    tl = timeline.load(session, _board([_pair_scene(*p) for p in PAIRS]))
    times = {
        p: _times(st.start, _dur(p[1], _params(*p))) for p, st in zip(PAIRS, tl.scenes, strict=True)
    }
    flat = [t for p in PAIRS for t in times[p]]
    forward, backward = _shoot(session, flat), _shoot(session, flat[::-1])
    fwd = {p: [forward[t] for t in times[p]] for p in PAIRS}
    bwd = {p: [backward[t] for t in times[p]] for p in PAIRS}
    return [p for p in PAIRS if fwd[p] != bwd[p] or len(set(fwd[p])) < 2]


def test_extra_elements_reverse_seek(session: Session) -> None:
    assert {a for _, a in PAIRS} >= set(NEW_ACTIONS)
    failing = element_action_pairs_failing_reverse_seek(session)
    print(f"element_action_pairs_failing_reverse_seek = {len(failing)} of {len(PAIRS)}: {failing}")
    assert failing == []


def _visible(session: Session, selector: str, js: str) -> Any:
    """`js` (an arrow function of the node) on `selector` in the scene on screen."""
    return session.page.evaluate(
        f"() => ({js})([...document.querySelectorAll('.canvas-stage {selector}')]"
        ".find(n => n.closest('.scene').style.visibility === 'visible'))"
    )


def test_qr_text_too_long_is_a_finding() -> None:
    el = {"type": "qr", "id": "q", "text": "x" * 8000, "at": [40, 20, 280, 280]}
    board = {"version": 1, "title": "extra", "scenes": [_scene([el], [], 1)]}
    resolved = resolve(board, Path("."))
    assert [(f.code, f.pointer, f.scene) for f in resolved.findings] == [
        ("E-QR-OVERFLOW", "/scenes/0/canvas/elements/0/text", 0)
    ]


def test_elements_extra_imports_first() -> None:
    code = "import reelspec.elements_extra"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


@pytest.mark.parametrize("error", ["L", "H"])
def test_qr_matrix_matches_segno(session: Session, error: str) -> None:
    text = "https://github.com/nuncaeslupus/reelspec"
    el = {"type": "qr", "id": "q", "text": text, "error": error, "at": [40, 20, 280, 280]}
    board = _board([_scene([el], [], 1)])
    expected = [[bool(v) for v in row] for row in segno.make_qr(text, error=error).matrix]
    assert [[c == "1" for c in r] for r in board["scenes"][0]["canvas"]["elements"][0]["_qr"]] == (
        expected
    )
    timeline.load(session, board)
    session.seek(0.5)
    drawn = _visible(
        session,
        "[data-el=q] svg",
        "n => ({n: Number(n.dataset.modules),"
        " on: [...n.querySelectorAll('[data-m]')].map(r => r.dataset.m.split(',').map(Number))})",
    )
    size = len(expected)
    assert drawn["n"] == size
    on = {(x, y) for x, y, w in drawn["on"] for x in range(x, x + w)}
    assert on == {(x, y) for y in range(size) for x in range(size) if expected[y][x]}


def test_extension_popup_holds_elements_in_its_content_box(session: Session) -> None:
    pop = {**ELEMENTS["extension-popup"].example, "id": "p", "at": [100, 20, 280, 260]}
    inner = {"type": "text", "id": "t", "in": "p", "text": "Inside", "at": [10, 10]}
    timeline.load(session, _board([_scene([pop, inner], [], 1)]))
    session.seek(0.5)
    boxes = {b["target"]: b for b in session.page.evaluate("() => reelspec.boxes(0.5)")}
    content = boxes["p"]["content"]
    assert content["y"] > boxes["p"]["box"]["y"] + 20  # below the notch and header
    assert boxes["t"]["box"]["y"] >= content["y"]


def test_extra_examples_are_their_own_type() -> None:
    for name in EXTRA:
        assert ELEMENTS[name].example.get("type") == name
    assert set(NEW_ACTIONS) <= set(ACTIONS)
    assert "burst" in ELEMENTS["sparkle"].actions and "stick" in ELEMENTS["sticker"].actions


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(EXTRA) <= set(ELEMENTS)
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)


HOSTILE = 'red"><img src="http://127.0.0.1:9/x" onerror="window.pwned=1">'


@pytest.mark.parametrize("name", EXTRA)
def test_extra_text_and_colour_cannot_inject_markup(session: Session, name: str) -> None:
    el = _placed(name)
    board = _board([_scene([el], [], 1)])
    drawn = [k for k in ("text", "name", "title") if k in el and name != "qr"]  # qr encodes text
    props = {k: HOSTILE for k in ("color", *drawn)}
    board["scenes"][0]["canvas"]["elements"][0].update(props)
    errors: list[str] = []
    on_error = lambda e: errors.append(str(e))  # noqa: E731
    session.page.on("pageerror", on_error)
    try:
        timeline.load(session, board)
        session.seek(0.5)
    finally:
        session.page.remove_listener("pageerror", on_error)
    assert errors == []
    assert _visible(session, "[data-el=x]", "n => n.querySelectorAll('img').length") == 0
    assert not session.page.evaluate("() => window.pwned")

"""AI and data elements and their actions (`runtime/elements/ai.js`, `runtime/actions/ai.js`;
registry entries in `elements_ai.py` and `actions_ai.py`).

Gate: `ai_data_pairs_failing_reverse_seek == 0`. Every accepted (element, action) pair of
the AI and data elements, and the composer's `send`, gets its own canvas scene built from
the element's `describe` example; a pair fails if its frames differ between seeking
forward and in reverse, or never change.
"""

import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas, timeline
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

AI = ("prompt-box", "agent-message", "thinking", "tool-call", "diff", "file-tree")
DATA = ("counter", "bar")
NEW_ACTIONS = ("stream", "send", "count", "grow")
SIZE = (480, 320)
BG = "#20243a"
START = 0.1

Pair = tuple[str, str]
PAIRS: list[Pair] = [(e, a) for e in (*AI, *DATA) for a in ELEMENTS[e].actions]
PAIRS.append(("composer", "send"))


def _scene(elements: list[dict[str, Any]], tl: list[dict[str, Any]], dur: float) -> Any:
    canvas = {"size": list(SIZE), "bg": BG, "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _placed(name: str) -> dict[str, Any]:
    extra = {"text": "Hello there"} if name == "composer" else {}
    return {**ELEMENTS[name].example, **extra, "id": "x", "at": [40, 140, 400, 150]}


def _params(element: str, action: str) -> dict[str, Any]:
    """Params that change something visible on the element's `describe` example."""
    if action == "set":
        ex = ELEMENTS[element].example
        key = next(k for k, v in ex.items() if k != "type" and isinstance(v, str | list))
        return {"props": {key: "Changed" if isinstance(ex[key], str) else ["Changed"]}}
    by_action: dict[str, dict[str, Any]] = {
        "insert": {"item": "docs/", "index": 0},
        "remove": {"index": 0},
        "stream": {"cps": 30, "dur": 1.0},
        "count": {"to": 4200},
        "grow": {"to": 30},
        "type": {"text": " now"},
    }
    return by_action.get(action, {})


def _dur(action: str, params: dict[str, Any]) -> float:
    return float(params.get("dur", ACTIONS[action].dur))


def _pair_scene(element: str, action: str) -> Any:
    params = _params(element, action)
    entry = {"at": START, "target": "x", "action": action, **params}
    return _scene([_placed(element)], [entry], round(START + _dur(action, params) + 0.3, 2))


def _board(scenes: list[Any]) -> dict[str, Any]:
    resolved = resolve({"version": 1, "title": "ai", "scenes": scenes}, Path("."))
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


Frames = dict[Pair, list[bytes]]


def _shoot(session: Session, order: list[float]) -> dict[float, bytes]:
    out: dict[float, bytes] = {}
    for t in order:
        session.seek(t)
        out[t] = session.screenshot("png")
    return out


def ai_data_pairs_failing_reverse_seek(session: Session) -> list[Pair]:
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


def test_ai_and_data_pairs_reverse_seek(session: Session) -> None:
    assert {a for _, a in PAIRS} >= set(NEW_ACTIONS)
    failing = ai_data_pairs_failing_reverse_seek(session)
    print(f"ai_data_pairs_failing_reverse_seek = {len(failing)} of {len(PAIRS)}: {failing}")
    assert failing == []


def _visible(session: Session, selector: str, js: str) -> Any:
    """`js` (an arrow function of the node) on `selector` in the scene on screen."""
    return session.page.evaluate(
        f"() => ({js})([...document.querySelectorAll('.canvas-stage {selector}')]"
        ".find(n => n.closest('.scene').style.visibility === 'visible'))"
    )


def test_stream_shows_chars_by_cps(session: Session) -> None:
    text = "Here is the plan: connect GitHub, then open an issue."
    msg = {**ELEMENTS["agent-message"].example, "id": "m", "text": text, "at": [20, 20, 440, 200]}
    entry = {"at": 0.5, "target": "m", "action": "stream", "cps": 20}
    board = _board([_scene([msg], [entry], 4)])
    dur = board["scenes"][0]["canvas"]["timeline"][0]["dur"]
    assert dur == pytest.approx(len(text) / 20)  # dur defaults to the characters / cps
    timeline.load(session, board)
    times = [0.2, 0.637, 1.013, 1.5551, 2.3333, 3.1, 3.5]  # 3.5: past the end, all shown
    for t in [*times, *reversed(times)]:
        session.seek(t)
        n = _visible(session, '[data-el=m] [data-field="text"]', "n => n.textContent.length")
        expected = min(len(text), math.floor(20 * max(0.0, t - 0.5)))
        assert n == expected, t


def _counter(session: Session) -> tuple[str, list[float]]:
    value = _visible(session, "[data-el=c] [data-value]", "n => n.dataset.value")
    pos = session.page.evaluate(
        "() => [...document.querySelectorAll('.canvas-stage [data-el=c] [data-pos]')]"
        ".filter(n => n.closest('.scene').style.visibility === 'visible')"
        ".map(n => Number(n.dataset.pos))"
    )
    return value, pos


def test_count_rolls_to_target_value(session: Session) -> None:
    counter = {"id": "c", "type": "counter", "value": 980, "at": [40, 40, 300, 120]}
    tl = [{"at": 0.5, "target": "c", "action": "count", "to": 1234, "dur": 1.0}]
    timeline.load(session, _board([_scene([counter], tl, 2)]))
    session.seek(0.3)
    assert _counter(session)[0] == "980"
    session.seek(1.0)
    mid, rolling = _counter(session)
    assert 980 < int(mid) < 1234
    assert any(p != int(p) for p in rolling)  # a digit is between two values
    session.seek(1.8)
    end, digits = _counter(session)
    assert end == "1234"
    assert all(p == int(p) for p in digits)
    assert "".join(str(int(p) % 10) for p in digits) == "1234"


def test_a_big_counters_hidden_digits_are_not_outside_its_box(session: Session) -> None:
    counter = {"id": "c", "type": "counter", "value": 90, "size": 160, "at": [40, 40, 400, 190]}
    findings = timeline.load(session, _board([_scene([counter], [], 2)])).findings
    assert not [f for f in findings if f.code == "E-OVERFLOW"]
    size = "() => getComputedStyle(document.querySelector('[data-value]')).fontSize"
    assert session.page.evaluate(size) == "160px"


def test_send_turns_composer_text_into_bubble(session: Session) -> None:
    box = {"id": "p", "type": "prompt-box", "text": "Add my GitHub", "at": [40, 220, 400, 64]}
    tl = [{"at": 0.5, "target": "p", "action": "send"}]
    timeline.load(session, _board([_scene([box], tl, 2)]))
    bubbles = "n => [...n.querySelectorAll('[data-sent]')].map(b => b.textContent)"
    typed = "n => (n.querySelector('[data-field=\"text\"]') || {}).textContent || ''"
    session.seek(0.3)
    assert _visible(session, "[data-el=p]", bubbles) == []
    assert _visible(session, "[data-el=p]", typed) == "Add my GitHub"
    session.seek(1.5)
    assert _visible(session, "[data-el=p]", bubbles) == ["Add my GitHub"]
    assert _visible(session, "[data-el=p]", typed) == ""


def test_ai_examples_are_their_own_type() -> None:
    for name in (*AI, *DATA):
        assert ELEMENTS[name].example.get("type") == name
    assert set(NEW_ACTIONS) <= set(ACTIONS)
    assert "send" in ELEMENTS["composer"].actions


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(AI) | set(DATA) <= set(ELEMENTS)
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)


HOSTILE = 'red"><img src="http://127.0.0.1:9/x" onerror="window.pwned=1">'


def _load_raw(session: Session, el: dict[str, Any], **props: Any) -> tuple[list[str], list[str]]:
    """Load a board whose element then gets `props` past validation; page errors, requests."""
    board = _board([_scene([{**el, "id": "x", "at": [40, 140, 400, 150]}], [], 1)])
    board["scenes"][0]["canvas"]["elements"][0].update(props)
    errors: list[str] = []
    urls: list[str] = []
    page = session.page
    on_error = lambda e: errors.append(str(e))  # noqa: E731
    on_request = lambda r: urls.append(r.url)  # noqa: E731
    page.on("pageerror", on_error)
    page.on("request", on_request)
    try:
        timeline.load(session, board)
        session.seek(0.5)
    finally:
        page.remove_listener("pageerror", on_error)
        page.remove_listener("request", on_request)
    return errors, [u for u in urls if "127.0.0.1:9" in u]


def test_bar_colour_cannot_inject_markup(session: Session) -> None:
    errors, hits = _load_raw(session, ELEMENTS["bar"].example, color=HOSTILE)
    assert errors == [] and hits == []
    assert _visible(session, "[data-el=x]", "n => n.querySelectorAll('img').length") == 0
    assert not session.page.evaluate("() => window.pwned")
    _load_raw(session, ELEMENTS["bar"].example, color="accent2")
    fill = "n => n.querySelector('[data-fill]').style.background"
    assert _visible(session, "[data-el=x]", fill) == "var(--ac2)"


def test_tool_call_unknown_status_falls_back(session: Session) -> None:
    errors, _ = _load_raw(session, ELEMENTS["tool-call"].example, status="bogus")
    assert errors == []
    assert "Running" in _visible(session, "[data-el=x]", "n => n.textContent")


def test_set_unknown_status_is_e_action() -> None:
    el = {**ELEMENTS["tool-call"].example, "id": "x", "at": [0, 0, 100, 100]}
    tl = [{"at": 0, "target": "x", "action": "set", "props": {"status": "bogus"}}]
    found = canvas.canvas_checks(_board([_scene([el], tl, 1)]))
    assert [f.code for f in found] == ["E-ACTION"]

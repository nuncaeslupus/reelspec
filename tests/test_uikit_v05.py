"""UI-kit gaps (R31): `checklist style: select`, `table`, `stepper`, `search`, `type` on
input elements, a `button` on `connector-row`, `color` on `bubble` and list rows, `card`
`stack` and content-sized cards, wrapping `popup` titles and `bg: plain` on any scene
(`runtime/elements/uikit.js`, `elements_uikit.py`).

Gate: `uikit_cases_failing == 0`, the failing tests of this file.
"""

import hashlib
import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (960, 540)


def _board(elements: list[Any], tl: list[Any], dur: float = 2.5, **extra: Any) -> Any:
    canvas = {"size": list(SIZE), "bg": "#20243a", "elements": elements, "timeline": tl}
    scenes = [{"canvas": canvas, "dur": dur}]
    return {"version": 1, "title": "uikit v0.5", "scenes": scenes, **extra}


def _load(session: Session, board: dict[str, Any]) -> None:
    assert canvas_checks(board) == []
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def _eval(session: Session, js: str, arg: Any = None) -> Any:
    return session.page.evaluate(js, arg)


def _rect(session: Session, selector: str) -> dict[str, float]:
    js = "(s) => document.querySelector(s).getBoundingClientRect().toJSON()"
    out: dict[str, float] = _eval(session, js, selector)
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def test_checklist_select_ticks_without_strikethrough(session: Session) -> None:
    items = [{"text": "Bug", "done": True}, "Feature", "Docs"]
    pick = {"id": "pick", "type": "checklist", "style": "select", "at": [40, 40, 300, 150]}
    todo = {"id": "todo", "type": "checklist", "at": [400, 40, 300, 150]}
    tick = {"at": 0.5, "action": "tick", "index": 1, "dur": 0.3}
    tl = [{**tick, "target": "pick"}, {**tick, "target": "todo"}]
    _load(session, _board([{**pick, "items": items}, {**todo, "items": items}], tl))
    js = """(id) => [...document.querySelectorAll(`[data-el='${id}'] [data-text]`)]
        .map((n) => getComputedStyle(n).textDecorationLine)"""
    checked = """(id) => [...document.querySelectorAll(`[data-el='${id}'] [data-row] path`)]
        .map((n) => n.getAttribute('stroke-dashoffset'))"""
    session.seek(0.2)
    before = _eval(session, checked, "pick")
    session.seek(1.5)
    assert _eval(session, js, "pick") == ["none", "none", "none"]
    assert _eval(session, js, "todo")[:2] == ["line-through", "line-through"]
    assert before[1] == "1"
    assert _eval(session, checked, "pick")[:2] == ["0", "0"]  # both ticked, drawn in full


def test_table_rows_render_in_cells(session: Session) -> None:
    table = {
        "id": "tab", "type": "table", "at": [40, 40, 600, 220], "columns": ["Name", "Status"],
        "rows": [["Alpha", "Open"], ["Beta", "Closed"]], "highlight": 1,
    }  # fmt: skip
    tl = [{"at": 0.5, "target": "tab", "action": "insert", "dur": 0.3,
           "item": {"cells": ["Gamma", "New"]}}]  # fmt: skip
    _load(session, _board([table], tl))
    cells = """() => [...document.querySelectorAll("[data-el='tab'] [data-row]")].map((r) =>
        [...r.querySelectorAll('[data-cell]')]
        .map((c) => [c.textContent, c.getBoundingClientRect().left]))"""
    head = """() => [...document.querySelectorAll("[data-el='tab'] [data-head] [data-cell]")]
        .map((c) => [c.textContent, c.getBoundingClientRect().left])"""
    session.seek(0.2)
    rows = _eval(session, cells)
    assert [[c[0] for c in r] for r in rows] == [["Alpha", "Open"], ["Beta", "Closed"]]
    header = _eval(session, head)
    assert [c[0] for c in header] == ["Name", "Status"]
    for r in rows:  # cells line up under their column heads
        assert [round(c[1]) for c in r] == [round(c[1]) for c in header]
    bg = """(i) => getComputedStyle(document.querySelectorAll("[data-el='tab'] [data-row]")[i])
        .backgroundColor"""
    assert _eval(session, bg, 1) != _eval(session, bg, 0)  # the highlighted row
    session.seek(1.5)
    assert [[c[0] for c in r] for r in _eval(session, cells)][-1] == ["Gamma", "New"]


def test_type_on_search_field_shows_typed_text(session: Session) -> None:
    search = {"id": "q", "type": "search", "placeholder": "Search labels", "at": [40, 40, 400, 56]}
    prompt = {"id": "p", "type": "prompt-box", "placeholder": "Ask…", "at": [40, 200, 500, 64]}
    hand = {"id": "hand", "type": "cursor", "target": "p"}
    tl = [
        {"at": 0.3, "target": "q", "action": "type", "text": "bug", "dur": 0.6},
        {"at": 0.3, "target": "hand", "action": "click"},
        {"at": 0.6, "target": "hand", "action": "type", "text": "Hello", "dur": 0.5},
    ]
    _load(session, _board([search, prompt, hand], tl))
    field = """(id) => document.querySelector(`[data-el='${id}'] [data-field=text]`)
        ?.textContent ?? ''"""
    seen = {}
    for t in (0.2, 0.7, 2.0, 0.2):
        session.seek(t)
        seen[t] = (_eval(session, field, "q"), _eval(session, field, "p"))
    assert seen[0.2] == ("", "")
    assert "bug".startswith(seen[0.7][0]) and 0 < len(seen[0.7][0]) < 3  # typing
    assert seen[2.0] == ("bug", "Hello")
    magnifier = "() => !!document.querySelector(\"[data-el='q'] svg\")"
    assert _eval(session, magnifier)


def test_popup_long_title_wraps_inside_box(session: Session) -> None:
    title = "Create an account with Example Workspace to continue setting up"
    pop: dict[str, Any] = {"id": "pop", "type": "popup", "title": title, "url": "example.com"}
    pop["at"] = [40, 40, 320, 260]
    _load(session, _board([pop], []))
    session.seek(1.0)
    box, head = _rect(session, "[data-el='pop']"), _rect(session, "[data-el='pop'] [data-title]")
    lines = _eval(session, "(s) => { const r = document.createRange();"
                  " r.selectNodeContents(document.querySelector(s));"
                  " return new Set([...r.getClientRects()].map((b) => Math.round(b.top))).size; }",
                  "[data-el='pop'] [data-title]")  # fmt: skip
    assert lines >= 2  # two lines or more
    assert box["left"] <= head["left"] and head["right"] <= box["right"]
    assert head["bottom"] <= box["bottom"]


def _pixels(png: bytes, points: list[tuple[int, int]]) -> list[tuple[int, int, int]]:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    return [img.getpixel(p) for p in points]  # type: ignore[misc]


def test_bg_plain_title_scene_is_plain(session: Session) -> None:
    def corners(bg: str | None) -> list[tuple[int, int, int]]:
        scene: dict[str, Any] = {"title": {"text": "Plain title"}, "dur": 2}
        if bg:
            scene["bg"] = bg
        board = {"version": 1, "title": "plain", "theme": "glass", "scenes": [scene]}
        resolved = resolve(board, Path("."))
        assert resolved.ok, resolved.findings
        timeline.load(session, resolved.board)
        session.seek(1.5)
        w, h = SIZE
        points = [(5, 5), (w - 5, 5), (5, h - 5), (w - 5, h - 5), (w // 2, 8)]
        return _pixels(session.screenshot("png"), points)

    plain, mesh = corners("plain"), corners(None)
    assert len(set(mesh)) > 1  # the glass theme's mesh shows without it
    assert set(plain) == {(0x1D, 0x11, 0x50)}  # the theme's bg, flat


def _case_more_kit(session: Session) -> list[str]:
    """The other R31 additions; the names of the cases that fail."""
    els = [
        {"id": "row", "type": "connector-row", "name": "Drive", "button": "Connect",
         "at": [20, 20, 420, 64]},
        {"id": "me", "type": "bubble", "text": "Hi", "color": "#ff0000", "at": [480, 20, 200, 60]},
        {"id": "legend", "type": "list", "at": [20, 110, 260, 150],
         "items": [{"text": "Revenue", "color": "#00ff00"}, "Costs"]},
        {"id": "deck", "type": "card", "title": "Prompt", "stack": 3, "at": [320, 110, 260, 120]},
        {"id": "menu", "type": "card", "title": "Auto", "at": [620, 110]},
        {"id": "opts", "type": "list", "in": "menu", "at": [0, 0],
         "items": ["Slides", "Data analysis", "Documents"]},
        {"id": "steps", "type": "stepper", "at": [20, 300, 400, 200],
         "items": [{"text": "Created", "date": "Mon 3", "done": True},
                   {"text": "Shipped", "date": "Tue 4"}]},
    ]  # fmt: skip
    tl = [
        {"at": 0.3, "target": "steps", "action": "tick", "index": 1, "dur": 0.3},
        {"at": 0.3, "target": "deck", "action": "set", "fill": "#0000ff"},
    ]
    _load(session, _board(els, tl))
    session.seek(1.5)
    q = "(s) => [...document.querySelectorAll(s)].map((n) => n.textContent)"
    style = "([s, p]) => getComputedStyle(document.querySelector(s))[p]"
    failing = []
    if _eval(session, q, "[data-el='row'] [data-button]") != ["Connect"] or _eval(
        session, q, "[data-el='row'] [data-switch]"
    ):
        failing.append("connector-row button")
    paint = "backgroundColor"
    if _eval(session, style, ["[data-el='me'] [data-bubble]", paint]) != "rgb(255, 0, 0)":
        failing.append("bubble color")
    if _eval(session, style, ["[data-el='legend'] [data-marker]", paint]) != "rgb(0, 255, 0)":
        failing.append("list marker color")
    deck = _eval(session, style, ["[data-el='deck'] > div", paint])  # the card, not its stack
    if len(_eval(session, q, "[data-el='deck'] [data-stack]")) != 2 or deck != "rgb(0, 0, 255)":
        failing.append("card stack")
    menu, opts = _rect(session, "[data-el='menu']"), _rect(session, "[data-el='opts']")
    rows_px = 3 * 48 * menu["width"] / 320 - 2  # three whole rows, at the page's scale
    if not (opts["bottom"] <= menu["bottom"] and opts["height"] >= rows_px):
        failing.append("card sizes to its rows")
    if (
        _eval(session, q, "[data-el='steps'] [data-date]") != ["Mon 3", "Tue 4"]
        or len(_eval(session, q, "[data-el='steps'] [data-dot][data-done]")) != 2
    ):
        failing.append("stepper")
    return failing


def test_more_uikit_cases(session: Session) -> None:
    failing = _case_more_kit(session)
    print(f"uikit_cases_failing (more) = {len(failing)}: {failing}")
    assert failing == []


def test_new_fields_are_checked() -> None:
    def codes(el: dict[str, Any]) -> list[str]:
        board = _board([{"id": "x", "at": [0, 0, 200, 100], **el}], [])
        return [f.code for f in canvas_checks(board) + resolve(board, Path(".")).findings]

    assert codes({"type": "checklist", "items": ["a"], "style": "select"}) == []
    assert codes({"type": "checklist", "items": ["a"], "style": "radio"}) == ["E-SCHEMA"]
    assert codes({"type": "table", "columns": ["A"], "rows": [["1"]], "highlight": 0}) == []
    assert codes({"type": "card", "stack": 0}) == ["E-SCHEMA"]
    cursor = {"id": "c", "type": "cursor", "target": "x"}
    for field in ("search", "prompt-box"):
        tl = [{"at": 0, "target": "c", "action": "click"},
              {"at": 0.5, "target": "c", "action": "type", "text": "hi"}]  # fmt: skip
        board = _board([{"id": "x", "type": field, "at": [0, 0, 200, 50]}, cursor], tl)
        assert canvas_checks(board) == [], field


def test_uikit_v05_reverse_seek_identical_frames(session: Session) -> None:
    els = [
        {"id": "pick", "type": "checklist", "style": "select", "at": [20, 20, 280, 150],
         "items": ["One", "Two", "Three"]},
        {"id": "tab", "type": "table", "at": [320, 20, 420, 200], "columns": ["A", "B"],
         "rows": [["1", "2"]], "highlight": 0},
        {"id": "q", "type": "search", "placeholder": "Search", "at": [20, 240, 300, 52]},
        {"id": "steps", "type": "stepper", "at": [20, 320, 300, 200],
         "items": [{"text": "Start", "date": "May 1"}, {"text": "End", "date": "May 2"}]},
        {"id": "deck", "type": "card", "title": "Deck", "stack": 2, "at": [520, 280, 220, 120]},
        {"id": "pop", "type": "popup", "title": "A long popup title that wraps onto lines",
         "at": [360, 260, 140, 200]},
    ]  # fmt: skip
    tl = [
        {"at": 0.2, "target": "pick", "action": "tick", "index": 0},
        {"at": 0.6, "target": "pick", "action": "tick", "index": 2},
        {"at": 0.3, "target": "tab", "action": "insert", "item": {"cells": ["3", "4"]}},
        {"at": 0.4, "target": "q", "action": "type", "text": "labels", "dur": 0.8},
        {"at": 1.0, "target": "steps", "action": "tick", "index": 0},
        {"at": 1.3, "target": "deck", "action": "set", "title": "Deck 2"},
    ]
    _load(session, _board(els, tl, dur=2.0))
    times = [round(0.1 * i, 2) for i in range(19)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    diffs = sum(forward[t] != backward[t] for t in times)
    print(f"reverse_seek_diffs = {diffs}, distinct frames = {len(set(forward.values()))}")
    assert len(set(forward.values())) > 8
    assert diffs == 0

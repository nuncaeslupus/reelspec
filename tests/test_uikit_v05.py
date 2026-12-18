"""v0.5 UI-kit additions (R31): `checklist style: select`, `table`, `stepper`, `search`,
`type` on input elements, a `connector-row` button, `color` on bubbles and row markers,
`card stack` and cards that fit their rows, wrapping `popup` titles, `bg: plain`.

Gate: `uikit_cases_failing == 0`, the tests below.
"""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.canvas import TYPED
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (480, 320)
BG = "#20243a"


def _scene(elements: list[dict[str, Any]], tl: list[dict[str, Any]], dur: float) -> Any:
    canvas = {"size": list(SIZE), "bg": BG, "elements": elements, "timeline": tl}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _board(scenes: list[Any], **extra: Any) -> dict[str, Any]:
    raw = {"version": 1, "title": "uikit v0.5", "scenes": scenes, **extra}
    resolved = resolve(raw, Path("."))
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


def _load(session: Session, elements: list[Any], tl: list[Any], dur: float = 1.5) -> None:
    timeline.load(session, _board([_scene(elements, tl, dur)]))


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _js(session: Session, script: str) -> Any:
    return session.page.evaluate(script)


VISIBLE = (
    "[...document.querySelectorAll('.canvas-stage {sel}')]"
    ".filter(n => n.closest('.scene').style.visibility === 'visible')"
)


def _visible(sel: str) -> str:
    return VISIBLE.replace("{sel}", sel)


def _row_text_decoration(session: Session) -> list[str]:
    out: list[str] = _js(
        session,
        "() => "
        + _visible("[data-row] [data-text]")
        + ".map(n => getComputedStyle(n).textDecorationLine)",
    )
    return out


def test_checklist_select_ticks_without_strikethrough(session: Session) -> None:
    items = [{"text": "Read files", "done": False}, {"text": "Send email", "done": True}]
    tick = {"at": 0.2, "target": "c", "action": "tick", "index": 0}
    for style, struck in (("select", False), (None, True)):
        el = {"id": "c", "type": "checklist", "at": [40, 30, 400, 120], "items": items}
        if style:
            el["style"] = style
        _load(session, [el], [tick])
        session.seek(0.1)
        before = session.screenshot("png")
        session.seek(1.0)
        assert session.screenshot("png") != before  # the tick is drawn
        decorations = _row_text_decoration(session)
        assert decorations and all(("line-through" in d) == struck for d in decorations), (
            style,
            decorations,
        )


def test_table_rows_render_in_cells(session: Session) -> None:
    table = {
        "id": "t",
        "type": "table",
        "at": [20, 20, 440, 200],
        "columns": ["Tool", "Status"],
        "rows": [["Drive", "On"], ["Mail", "Off"], ["Calendar", 3]],
        "highlight": 1,
    }
    _load(session, [table], [])
    session.seek(0.5)
    cells: list[dict[str, Any]] = _js(
        session,
        "() => "
        + _visible("[data-cell]")
        + ".map(n => { const r = n.getBoundingClientRect(); return {text: n.textContent.trim(),"
        " row: +n.dataset.cell.split(',')[0], col: +n.dataset.cell.split(',')[1],"
        " x: r.left, y: r.top, w: r.width, h: r.height, hi: n.closest('[data-hi]') !== null}; })",
    )
    head = [c["text"] for c in cells if c["row"] < 0]
    body = [[c["text"] for c in cells if c["row"] == i] for i in range(3)]
    assert head == ["Tool", "Status"]
    assert body == [["Drive", "On"], ["Mail", "Off"], ["Calendar", "3"]]
    for i in range(-1, 3):  # one line per row, columns left to right
        row = [c for c in cells if c["row"] == i]
        assert len({round(c["y"]) for c in row}) == 1
        assert row[0]["x"] < row[1]["x"]
    for col in (0, 1):  # columns line up
        assert len({round(c["x"]) for c in cells if c["col"] == col}) == 1
    assert {c["row"] for c in cells if c["hi"]} == {1}


def test_type_on_search_field_shows_typed_text(session: Session) -> None:
    assert {"composer", "prompt-box", "search"} <= set(TYPED)
    for name in TYPED:
        assert "type" in ELEMENTS[name].actions, name
    search = {"id": "s", "type": "search", "at": [40, 40, 400, 56], "placeholder": "Search"}
    typed = {"at": 0.2, "target": "s", "action": "type", "text": "invoices", "dur": 0.8}
    _load(session, [search], [typed])
    field = "() => " + _visible("[data-field=text]") + ".map(n => n.textContent)"
    session.seek(0.1)
    assert _js(session, field) == []  # the placeholder shows
    session.seek(0.6)
    mid = _js(session, field)
    assert len(mid) == 1 and 0 < len(mid[0]) < len("invoices") and "invoices".startswith(mid[0])
    session.seek(1.2)
    assert _js(session, field) == ["invoices"]
    magnifier = "() => " + _visible("[data-magnifier]") + ".length"
    assert _js(session, magnifier) == 1


def test_popup_long_title_wraps_inside_box(session: Session) -> None:
    title = "Sign in to continue to the workspace and allow access"
    popup = {"id": "p", "type": "popup", "at": [40, 20, 300, 240], "title": title, "url": "x.io"}
    _load(session, [popup], [])
    session.seek(0.5)
    got: dict[str, Any] = _js(
        session,
        "() => { const t = " + _visible("[data-title]") + "[0];"
        " const box = t.closest('[data-popup]').getBoundingClientRect();"
        " const r = t.getBoundingClientRect();"
        " return {right: r.right, left: r.left, boxRight: box.right, boxLeft: box.left,"
        " h: r.height, line: parseFloat(getComputedStyle(t).lineHeight)}; }",
    )
    assert got["boxLeft"] <= got["left"] and got["right"] <= got["boxRight"], got
    assert got["h"] >= 1.5 * got["line"], got  # wrapped onto more than one line


def _px(png: bytes, xy: tuple[int, int]) -> tuple[int, ...]:
    px = Image.open(io.BytesIO(png)).convert("RGB").getpixel(xy)
    assert isinstance(px, tuple)
    return px


def test_bg_plain_title_scene_is_plain(session: Session) -> None:
    def title(bg: str | None, **extra: Any) -> bytes:
        scene: dict[str, Any] = {"title": {"text": "Hi"}, "dur": 1, "transition": "cut"}
        if bg:
            scene["bg"] = bg
        session.load(_board([scene], **extra))
        session.seek(0.9)
        return session.screenshot("png")

    theme_bg = _js(
        session,
        "() => { const c = document.createElement('canvas').getContext('2d');"
        " c.fillStyle = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();"
        " c.fillRect(0, 0, 1, 1); return [...c.getImageData(0, 0, 1, 1).data.slice(0, 3)]; }",
    )
    w, h = SIZE
    spots = [(5, 5), (w - 5, h - 5), (int(w * 0.3), int(h * 0.15)), (int(w * 0.8), h - 20)]
    glow = title(None)
    assert any(_px(glow, xy) != tuple(theme_bg) for xy in spots)  # the default glow shows
    for extra in ({}, {"defaults": {"bg": {"type": "gradient"}}}):
        plain = title("plain", **extra)
        assert [_px(plain, xy) for xy in spots] == [tuple(theme_bg)] * len(spots), extra


def _rich_scene() -> Any:
    els: list[dict[str, Any]] = [
        {
            "id": "c",
            "type": "checklist",
            "style": "select",
            "color": "#e5484d",
            "at": [10, 10, 220, 100],
            "items": ["Read", {"text": "Write", "color": "#22a06b"}],
        },
        {"id": "s", "type": "search", "at": [240, 10, 230, 48], "placeholder": "Find"},
        {
            "id": "st",
            "type": "stepper",
            "at": [10, 120, 220, 190],
            "items": [
                {"text": "Filed", "date": "Mon", "done": True},
                {"text": "Review", "date": "Tue"},
            ],
        },
        {"id": "k", "type": "card", "title": "Plan", "stack": 2, "at": [240, 70]},
        {
            "id": "l",
            "type": "list",
            "in": "k",
            "at": [0, 0, 200, 96],
            "color": "accent",
            "items": ["A", "B"],
        },
        {"id": "b", "type": "bubble", "text": "Hi", "color": "#7c3aed", "at": [240, 250, 230, 50]},
        {
            "id": "r",
            "type": "connector-row",
            "name": "Drive",
            "button": "Connect",
            "at": [10, 250, 220, 60],
        },
    ]
    tl = [
        {"at": 0.2, "target": "c", "action": "tick", "index": 0},
        {"at": 0.3, "target": "s", "action": "type", "text": "tax", "dur": 0.5},
        {"at": 0.6, "target": "st", "action": "tick", "index": 1},
        {"at": 0.8, "target": "st", "action": "insert", "item": {"text": "Ship", "date": "Wed"}},
        {"at": 1.0, "target": "r", "action": "tick"},
        {"at": 1.2, "target": "b", "action": "set", "color": "#22a06b"},
    ]
    return _scene(els, tl, 1.8)


def test_card_stacks_and_fits_its_rows(session: Session) -> None:
    timeline.load(session, _board([_rich_scene()]))
    session.seek(0.1)
    card: dict[str, Any] = _js(
        session,
        "() => { const n = " + _visible("[data-card]") + "[0];"
        " const r = n.getBoundingClientRect();"
        " return {h: r.height, layers: n.querySelectorAll('[data-stack]').length}; }",
    )
    assert card["layers"] == 2
    assert 96 < card["h"] < 200  # its rows (96 px) under the heading, not the 200 px default


def test_uikit_v05_reverse_seek_identical_frames(session: Session) -> None:
    timeline.load(session, _board([_rich_scene()]))
    times = [0.1, 0.25, 0.45, 0.7, 0.9, 1.1, 1.3, 1.7]
    forward = []
    for t in times:
        session.seek(t)
        forward.append(session.screenshot("png"))
    backward = []
    for t in reversed(times):
        session.seek(t)
        backward.append(session.screenshot("png"))
    assert forward == backward[::-1]
    assert len(set(forward)) >= 6

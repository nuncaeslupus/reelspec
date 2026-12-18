"""Basic canvas elements and their enter/exit and emphasis actions (`runtime/elements/basic.js`,
`runtime/actions/basic.js`; registry entries in `elements_basic.py` and `actions_basic.py`).

Every accepted (element, action) pair gets its own canvas scene, built from the element's
`describe` example; all pair scenes render in one board, seeked forward then in reverse.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.elements_basic import ICONS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

BASIC = ("text", "image", "svg", "html", "shape", "icon", "logo", "kbd")
SIZE = (320, 180)
BG = "#20243a"
DRAWING = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80">'
    '<path d="M10 70 L60 10 L110 70" fill="none" stroke="#5ee6c5" stroke-width="6"/>'
    '<circle cx="60" cy="50" r="14" fill="none" stroke="#ffb86c" stroke-width="5"/></svg>'
)
CARD = '<div style="background:#fff;color:#111;padding:12px;font:20px sans-serif">Card</div>'

Pair = tuple[str, str]
# `set` and `grow` need params; tests/test_shapes_v05.py covers them on these elements
PAIRS: list[Pair] = [(e, a) for e in BASIC for a in ELEMENTS[e].actions if a not in ("set", "grow")]


def _assets(base: Path) -> None:
    """The files the basic elements' `describe` examples name."""
    Image.new("RGB", (160, 100), "#2255cc").save(base / "shot.png")
    (base / "diagram.svg").write_text(DRAWING)
    (base / "card.html").write_text(CARD)


def _scene(elements: list[dict[str, Any]], timeline_: list[dict[str, Any]], dur: float) -> Any:
    canvas = {"size": list(SIZE), "bg": BG, "elements": elements, "timeline": timeline_}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _placed(name: str, eid: str = "x") -> dict[str, Any]:
    return {**ELEMENTS[name].example, "id": eid, "at": [60, 40, 200, 100]}


BLANK = _scene([{"type": "shape", "fill": "transparent"}], [], 0.5)


def _pair_scene(element: str, action: str) -> Any:
    entry = {"at": 0.1, "target": "x", "action": action}
    return _scene([_placed(element)], [entry], round(ACTIONS[action].dur + 0.3, 2))


def _board(base: Path, scenes: list[Any]) -> dict[str, Any]:
    resolved = resolve({"version": 1, "title": "basics", "scenes": scenes}, base)
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("basics")
    _assets(d)
    return d


def _times(start: float, dur: float) -> list[float]:
    """Before the entry, through it (off the quarter points: a wiggle rests there), after."""
    through = (start + 0.1 + (dur - 0.3) * k for k in (0.15, 0.4, 0.65, 0.9))
    return [start + 0.05, *through, start + dur - 0.1]


Frames = dict[Pair, list[bytes]]


@pytest.fixture(scope="module")
def frames(session: Session, base: Path) -> tuple[Frames, Frames, bytes]:
    """Each pair's frames seeked forward, then in reverse, and the blank canvas frame."""
    tl = timeline.load(session, _board(base, [_pair_scene(*p) for p in PAIRS] + [BLANK]))
    times = {p: _times(st.start, st.dur) for p, st in zip(PAIRS, tl.scenes, strict=False)}
    flat = [t for p in PAIRS for t in times[p]]

    def shoot(order: list[float]) -> dict[float, bytes]:
        out: dict[float, bytes] = {}
        for t in order:
            session.seek(t)
            out[t] = session.screenshot("png")
        return out

    forward, backward = shoot(flat), shoot(flat[::-1])
    session.seek(tl.scenes[-1].start + 0.2)
    blank = session.screenshot("png")
    fwd = {p: [forward[t] for t in times[p]] for p in PAIRS}
    bwd = {p: [backward[t] for t in times[p]] for p in PAIRS}
    return fwd, bwd, blank


def element_action_pairs_failing_reverse_seek(fwd: Frames, bwd: Frames) -> list[Pair]:
    """Pairs whose frames differ between forward and reverse seeking, or never change."""
    return [p for p in PAIRS if fwd[p] != bwd[p] or len(set(fwd[p])) < 2]


def test_every_basic_element_action_pair_reverse_seeks(
    frames: tuple[Frames, Frames, bytes],
) -> None:
    fwd, bwd, _ = frames
    assert len(PAIRS) >= len(BASIC) * 14
    failing = element_action_pairs_failing_reverse_seek(fwd, bwd)
    print(f"element_action_pairs_failing_reverse_seek = {len(failing)} of {len(PAIRS)}")
    assert failing == []


def test_basic_elements_render_nonblank(frames: tuple[Frames, Frames, bytes]) -> None:
    fwd, _, blank = frames
    # every element is visible once its pulse has ended, unlike the blank canvas
    assert [e for e in BASIC if fwd[(e, "pulse")][-1] == blank] == []


def test_enter_first_element_hidden_at_zero(frames: tuple[Frames, Frames, bytes]) -> None:
    fwd, _, blank = frames
    enters = [p for p in PAIRS if ACTIONS[p[1]].enter]
    assert {a for _, a in enters} >= {"fade-in", "slide-in", "pop-in", "typewriter", "draw"}
    assert [p for p in enters if fwd[p][0] != blank] == []
    # an exit-first element is visible before its entry, hidden after it
    exits = [p for p in PAIRS if p[1].endswith("-out")]
    assert [p for p in exits if fwd[p][0] == blank or fwd[p][-1] != blank] == []


def test_every_icon_name_draws(session: Session, base: Path) -> None:
    icons = [
        {"type": "icon", "name": n, "at": [i * 10 % 300, i * 10 // 300 * 10]}
        for i, n in enumerate(ICONS)
    ]
    timeline.load(session, _board(base, [_scene(icons, [], 0.5)]))
    session.seek(0.2)
    widths = session.page.evaluate(
        "() => [...document.querySelectorAll('.canvas-stage svg path')]"
        ".map(p => p.getTotalLength())"
    )
    assert len(widths) >= len(ICONS) and min(widths) > 0


def test_basic_names_in_both_registries(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(BASIC) <= set(names["elements"]) and set(BASIC) <= set(ELEMENTS)
    basic_actions = {a for e in BASIC for a in ELEMENTS[e].actions}
    assert basic_actions <= set(names["actions"]) and basic_actions <= set(ACTIONS)

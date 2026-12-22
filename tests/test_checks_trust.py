"""What `check` must see without anybody looking at a frame: text a squeezed box cuts off, a
UI element its parent cuts off, and text another element covers (`checks/browser.py`)."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import render, timeline
from reelspec.model import Finding
from reelspec.resolve import resolve
from reelspec.runtime import Session

Json = dict[str, Any]
CODES = ("E-OVERFLOW", "W-OVERLAP", "W-CONTRAST")


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _found(
    session: Session,
    *elements: Json,
    size: list[int] | None = None,
    timeline_: list[Json] | None = None,
    bg: Json | None = None,
) -> list[Finding]:
    canvas: Json = {"elements": list(elements), "timeline": timeline_ or []}
    if size:
        canvas["size"] = size
    board = {
        "version": 1,
        "title": "t",
        "defaults": {"pace": "hold"},
        "scenes": [{"dur": 3, "canvas": canvas, **({"bg": bg} if bg else {})}],
    }
    resolved = resolve(board, Path())
    assert not [f for f in resolved.findings if f.severity == "error"], resolved.findings
    preset = render.pick_preset(resolved.board, None)
    session.reset(preset.size)
    tl = timeline.load(session, render.page_board(resolved.board, preset))
    out = render.run_checks(session, resolved, tl, preset, render.Outcome())
    return [f for f in out if f.code in CODES]


def _tool(height: int) -> Json:
    call = {"name": "check", "args": "launch.yaml", "status": "done", "result": "text fits"}
    return {"type": "tool-call", "at": [140, 200, 520, height], **call}


@pytest.mark.parametrize("height", [60, 84, 96])
def test_text_squeezed_by_a_short_box_is_an_overflow(session: Session, height: int) -> None:
    found = _found(session, _tool(height))
    assert [(f.code, f.pointer) for f in found] == [("E-OVERFLOW", "/scenes/0/canvas/elements/0")]


def test_a_tool_call_at_its_own_size_is_clean(session: Session) -> None:
    assert _found(session, _tool(124)) == []


def _dialog(width: int) -> list[Json]:
    return [
        {"id": "dlg", "type": "modal", "at": [230, 140, 340, 170], "title": "Where to?"},
        {"type": "composer", "in": "dlg", "at": [0, 6, width, 46], "placeholder": "City"},
    ]


def test_a_field_wider_than_its_dialog_is_an_overflow(session: Session) -> None:
    (found,) = _found(session, *_dialog(320))
    assert (found.code, found.pointer) == ("E-OVERFLOW", "/scenes/0/canvas/elements/1")
    assert "'dlg' cuts off" in found.message and "right" in found.message


def test_a_field_that_fits_its_dialog_is_clean(session: Session) -> None:
    assert _found(session, *_dialog(280)) == []


LINE = {"id": "line", "type": "text", "text": "Four days in Oslo", "size": 24, "at": [200, 200]}


def test_text_under_a_toast_is_an_overlap(session: Session) -> None:
    toast = {"id": "ok", "type": "toast", "text": "Trip added", "at": [200, 190]}
    (found,) = _found(session, LINE, toast)
    assert (found.code, found.severity) == ("W-OVERLAP", "warning")
    assert found.pointer == "/scenes/0/canvas/elements/0/text"


def test_text_under_a_toast_that_left_or_a_dialog_is_clean(session: Session) -> None:
    toast = {"id": "ok", "type": "toast", "text": "Trip added", "at": [200, 190]}
    leaves = [{"at": 1, "target": "ok", "action": "fade-out"}]
    assert _found(session, LINE, toast, timeline_=leaves) == []
    modal = {"type": "modal", "at": [180, 120, 340, 170], "title": "Where to?"}
    assert _found(session, LINE, modal) == []


def test_text_wholly_replaced_by_another_element_is_clean(session: Session) -> None:
    card = {"type": "card", "title": "Later", "at": [180, 160, 400, 200]}
    assert _found(session, LINE, card) == []


@pytest.mark.parametrize("size", [None, [400, 225]])
def test_a_counter_with_rolling_digits_is_clean(session: Session, size: list[int] | None) -> None:
    """Also on a small canvas, scaled up: what is cut is compared in the font's own px."""
    number = {"type": "counter", "value": 86, "suffix": "%", "label": "x", "at": [40, 40, 200, 104]}
    assert _found(session, number, size=size) == []


HALVES = {"type": "gradient", "colors": ["#ff7a3c", "#ff7a3c"], "motion": "none"}


@pytest.mark.parametrize(("color", "codes"), [("#ff8a4c", ["W-CONTRAST"]), ("#1a0d05", [])])
def test_contrast_is_measured_on_the_drawn_background(
    session: Session, color: str, codes: list[str]
) -> None:
    assert [f.code for f in _found(session, {**LINE, "color": color}, bg=HALVES)] == codes


def test_contrast_reads_the_colours_under_the_text_not_the_base_colour(session: Session) -> None:
    """White text on the dark side of a glow whose base colour is white."""
    bg = {"type": "radial", "colors": ["#ffffff", "#101010"], "center": [0.95, 0.95],
          "radius": 0.3, "motion": "none"}  # fmt: skip
    assert _found(session, {**LINE, "color": "#ffffff"}, bg=bg) == []

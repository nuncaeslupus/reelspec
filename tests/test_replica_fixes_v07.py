"""Bugs found while building v0.7 replicas.

- `animate` with `to: {at}` on a card holding laid-out children renders (the layout pass
  settles before boxes exist), and the children move with the card.
- A scrolling card's content below the fold is clipped, not `E-OVERFLOW`: the laid-out-box
  check judges what the card leaves visible, and text a scrolled card cuts off is not
  reported; the same content in a card nothing scrolls, or a stack past the frame, still is.
- Text an exit carried past the frame (a sheet that slides out) is judged where it was last
  shown, not where it ends hidden; text past the frame before its exit still overflows.
"""

from pathlib import Path
from typing import Any

import yaml

from reelspec import render, timeline
from reelspec.checks.browser import layout_checks
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

PRESET = "blog-walkthrough"


def _write(tmp_path: Path, elements: list[Any], tl: list[Any]) -> Path:
    path = tmp_path / "board.yaml"
    scene = {"dur": 2, "canvas": {"bg": "#ffffff", "elements": elements, "timeline": tl}}
    board = {"version": 1, "title": "fix", "preset": PRESET, "scenes": [scene]}
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def _overflow(path: Path) -> list[str]:
    return [f.pointer for f in render.check(path).findings if f.code == "E-OVERFLOW"]


def _rows(n: int) -> list[dict[str, Any]]:
    return [{"type": "text", "text": f"Row {k}", "size": 16} for k in range(n)]


def _feed(scroll: bool) -> tuple[list[Any], list[Any]]:
    card = {"id": "c", "type": "card", "at": [100, 100, 400, 300]}
    stack = {"id": "s", "type": "stack", "in": "c", "at": [0, 0, 360, 900], "gap": 40,
             "items": _rows(14)}  # fmt: skip
    tl = [{"at": 0.2, "target": "c", "action": "scroll", "by": 200, "dur": 0.6}] if scroll else []
    return [card, stack], tl


def test_animate_at_on_card_with_children_moves_them(tmp_path: Path) -> None:
    card = {"id": "c", "type": "card", "at": [100, 100, 300, 200]}
    stack = {"id": "s", "type": "stack", "in": "c", "at": [0, 0, 260, 120], "gap": 8,
             "items": _rows(2)}  # fmt: skip
    tl = [{"at": 0.2, "target": "c", "action": "animate", "to": {"at": [500, 200]}, "dur": 0.5}]
    path = _write(tmp_path, [card, stack], tl)
    assert [f.code for f in render.check(path).findings if f.code == "E-RUNTIME"] == []
    board = resolve(yaml.safe_load(path.read_text()), path.parent).board
    pos = (
        "() => { const r = document.querySelector('[data-el=\"s\"]').getBoundingClientRect();"
        " return [r.left, r.top]; }"
    )
    with Session((1080, 608)) as session:
        timeline.load(session, render.page_board(board, preset(PRESET)))
        session.seek(0.0)
        x0, y0 = session.page.evaluate(pos)
        session.seek(1.9)
        x1, y1 = session.page.evaluate(pos)
    assert abs(x1 - x0 - 400) < 1 and abs(y1 - y0 - 100) < 1


def test_scrolling_card_content_below_fold_is_not_overflow(tmp_path: Path) -> None:
    assert _overflow(_write(tmp_path, *_feed(scroll=True))) == []


def test_unscrolled_card_cutting_text_still_overflows(tmp_path: Path) -> None:
    found = _overflow(_write(tmp_path, *_feed(scroll=False)))
    assert "/scenes/0/canvas/elements/1/items/13/text" in found


def test_laid_out_stack_past_frame_still_overflows(tmp_path: Path) -> None:
    stack = {"id": "s", "type": "stack", "at": [100, 100, 360, 900], "gap": 40, "items": _rows(14)}
    assert "/scenes/0/canvas/elements/0/items/13" in _overflow(_write(tmp_path, [stack], []))


def test_layout_checks_judge_children_by_their_clipping_parent() -> None:
    safe = {"x": 0, "y": 0, "w": 1000, "h": 600}

    def row(ptr: str, box: list[float], parent: str | None, **kw: Any) -> dict[str, Any]:
        return {"pointer": ptr, "element": None, "type": "stack", "laid": "flow",
                "frozen": box, "parent": parent, "safe": safe, **kw}  # fmt: skip

    card = row("/scenes/0/canvas/elements/0", [100, 100, 400, 300], None, laid=False, clips=True)
    below = row("/scenes/0/canvas/elements/1", [100, 700, 400, 50], card["pointer"])
    across = row("/scenes/0/canvas/elements/2", [100, 380, 400, 300], card["pointer"])
    loose = row("/scenes/0/canvas/elements/3", [100, 700, 400, 50], None)
    found = [(f.code, f.pointer) for f in layout_checks([card, below, across, loose])]
    assert found == [("E-OVERFLOW", loose["pointer"])]


SLIDE_OUT = {"at": 1.0, "target": "sh", "action": "slide-out", "from": "bottom", "by": 120}


def _leaving(y: int) -> list[Any]:
    sheet = {"id": "sh", "type": "card", "at": [100, y, 300, 60]}
    send = {"id": "go", "type": "center", "in": "sh", "at": [0, 0], "size": [260, 30],
            "items": [{"type": "text", "text": "Send", "size": 14}]}  # fmt: skip
    return [sheet, send]


def test_text_slid_out_is_judged_where_it_was_last_shown(tmp_path: Path) -> None:
    # the sheet's exit carries it 120 px down, past the frame, as it fades: hidden there
    tl = [SLIDE_OUT]
    assert _overflow(_write(tmp_path, _leaving(500), tl)) == []


def test_text_past_the_frame_before_its_exit_still_overflows(tmp_path: Path) -> None:
    tl = [SLIDE_OUT]
    assert _overflow(_write(tmp_path, _leaving(580), tl))

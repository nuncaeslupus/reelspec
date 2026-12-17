"""Timeline: computed durations (reading time + animation), overlaps, starts, W-READING-TIME."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.resolve import load_board
from reelspec.runtime import Session
from reelspec.templates import TEMPLATES, TEXT_FIELDS

THIRTY = " ".join(f"w{i}" for i in range(30))


def _board(*scenes: dict[str, Any], **header: Any) -> dict[str, Any]:
    return {"version": 1, "title": "t", "scenes": list(scenes), **header}


def _write(tmp_path: Path, board: dict[str, Any]) -> Path:
    p = tmp_path / "board.json"
    p.write_text(json.dumps(board))
    return p


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def test_text_fields_cover_every_template() -> None:
    assert set(TEXT_FIELDS) == set(TEMPLATES)


def test_scene_words_counts_text_fields_only() -> None:
    assert timeline.scene_words("title", {"text": "a b c", "sub": "d e"}) == 5
    lines = [{"cmd": "pip install x"}, {"out": "done"}]
    assert timeline.scene_words("terminal", {"lines": lines}) == 4
    assert timeline.scene_words("terminal", {"lines": "$ ls\nfile one"}) == 4
    assert timeline.scene_words("split", {"code": "a b c d", "caption": "hi"}) == 1
    data = {"columns": ["todo", "done"], "steps": ["go"], "cards": [{"title": "Write spec"}]}
    assert timeline.scene_words("board", {"data": data, "title": "Queue"}) == 6


def test_timeline_omitted_dur_uses_reading_time(session: Session, tmp_path: Path) -> None:
    board = _board({"title": {"text": THIRTY}}, defaults={"pace": "hold"})  # v0.2 timing
    res = load_board(_write(tmp_path, board))
    assert res.ok, res.findings
    tl = timeline.load(session, res.board)
    sc = tl.scenes[0]
    assert sc.reading == pytest.approx(10.0)
    assert sc.anim > 0
    assert sc.dur >= 10.0 + sc.anim
    assert tl.findings == []


def test_pace_wpm_default_is_used() -> None:
    board = _board({"title": {"text": THIRTY}}, defaults={"pace_wpm": 60})
    tl = timeline.compute(board, [1.0])
    assert tl.scenes[0].dur == pytest.approx(31.0)


def test_fixed_dur_shorter_than_reading_gives_warning() -> None:
    board = _board({"title": {"text": "hi"}}, {"title": {"text": THIRTY}, "dur": 4})
    tl = timeline.compute(board, [0.9, 0.9])
    assert tl.scenes[1].dur == 4
    assert [(f.code, f.severity, f.pointer, f.scene) for f in tl.findings] == [
        ("W-READING-TIME", "warning", "/scenes/1/dur", 1)
    ]


def test_fixed_dur_long_enough_has_no_warning() -> None:
    tl = timeline.compute(_board({"title": {"text": "hi there"}, "dur": 3}), [0.9])
    assert tl.findings == []
    assert tl.scenes[0].dur == 3


def test_overlaps_starts_and_total() -> None:
    board = _board(
        {"title": {"text": "a"}, "dur": 4},
        {"title": {"text": "b"}, "dur": 0.6},  # fade: min(0.5, 0.3, 2) = 0.3
        {"title": {"text": "c"}, "dur": 2, "transition": "cut"},
        {"title": {"text": "d"}, "dur": 3, "transition": "wipe"},
        defaults={"transition": "fade"},
    )
    tl = timeline.compute(board, [0.1] * 4)
    assert [s.overlap for s in tl.scenes] == [0, 0.3, 0, 0.5]
    assert [s.start for s in tl.scenes] == pytest.approx([0, 3.7, 4.3, 5.8])
    assert tl.total == pytest.approx(8.8)


def test_page_uses_python_durs_and_starts(session: Session, tmp_path: Path) -> None:
    board = _board(
        {"title": {"text": THIRTY, "sub": "more words here"}, "id": "intro"},
        {"chat": {"user": "Draw a diagram", "agent": "Here it is."}, "transition": "slide"},
        {"terminal": {"lines": [{"cmd": "pip install reelspec"}, {"out": "ok"}]}, "dur": 1},
        {"outro": {"text": "Try it", "cmd": "uvx reelspec"}, "transition": "cut"},
    )
    res = load_board(_write(tmp_path, board))
    assert res.ok, res.findings
    tl = timeline.load(session, res.board)
    page = tl.page
    assert [s["dur"] for s in page["scenes"]] == [s.dur for s in tl.scenes]
    assert [s["start"] for s in page["scenes"]] == [s.start for s in tl.scenes]
    assert [s["anim"] for s in page["scenes"]] == [s.anim for s in tl.scenes]
    assert page["total"] == tl.total
    assert [f.pointer for f in tl.findings] == ["/scenes/2/dur"]

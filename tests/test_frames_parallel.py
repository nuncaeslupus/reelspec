"""Frames are the same whichever page draws them, and in whatever order."""

import io
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec import frames, render
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
BOARDS = (
    "examples/clean/canvas-ask.yaml",  # 15 px of its glow differed on GitHub's runners
    "examples/clean/board-zoom.yaml",
)


def drawn(board: str, jobs: int) -> list[bytes]:
    resolved, preset, out = render._open(ROOT / board, None, None)
    with Session(preset.size) as session:
        assert render._start(session, resolved, preset, out), out.findings
        count = int(out.total * preset.fps + 1e-9) + 1
        got = [b""] * count
        times = [min(i / preset.fps, out.total) for i in range(count)]
        frames.draw(session, out.page, times, got.__setitem__, jobs)
    return got


def differences(one: list[bytes], many: list[bytes]) -> list[str]:
    """Each frame that differs: how many pixels, by how much and where."""
    found = []
    for i, (a, b) in enumerate(zip(one, many, strict=True)):
        if a != b:
            pics = [Image.open(io.BytesIO(x)).convert("RGB") for x in (a, b)]
            diff = ImageChops.difference(*pics).convert("L")
            n = sum(diff.histogram()[1:])
            found.append(f"frame {i}: {n} px, by up to {diff.getextrema()[1]}, in {diff.getbbox()}")
    return found


@pytest.mark.parametrize("board", BOARDS)
def test_parallel_pages_draw_the_same_frames(board: str) -> None:
    assert differences(drawn(board, 1), drawn(board, 4)) == []


STILL: dict[str, Any] = {
    "version": 1,
    "title": "Still",
    "defaults": {"pace": "hold"},
    "scenes": [
        {"id": "a", "dur": 2.4, "title": {"text": "One"}},
        {"id": "b", "dur": 2.4, "title": {"text": "Two"}},
    ],
}


def shots(
    path: Path, monkeypatch: pytest.MonkeyPatch, jobs: int = 1, names: bool = True
) -> tuple[list[bytes], int]:
    """Its frames, and how many screenshots they took."""
    taken: list[int] = []
    shoot = Session.screenshot

    def counted(self: Session, *args: Any) -> bytes:
        taken.append(1)
        return shoot(self, *args)

    with monkeypatch.context() as m:
        m.setattr(Session, "screenshot", counted)
        if not names:
            m.setattr(Session, "picture", lambda self: "")
        return drawn(str(path), jobs), len(taken)


@pytest.mark.parametrize("jobs", [1, 3])
def test_a_moment_that_stands_still_is_drawn_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, jobs: int
) -> None:
    board = tmp_path / "still.json"
    board.write_text(json.dumps(STILL))
    every, all_taken = shots(board, monkeypatch, names=False)
    assert all_taken == len(every)
    once, taken = shots(board, monkeypatch, jobs)
    assert differences(every, once) == []
    assert taken < 0.8 * all_taken


def test_words_that_appear_one_by_one_are_no_still_moment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What hides them is a CSS highlight: nothing in the page's HTML changes."""
    board = tmp_path / "words.json"
    scene = {"id": "a", "title": {"text": "Every word of this title comes in its own time"}}
    board.write_text(json.dumps({**STILL, "defaults": {"pace": "reveal"}, "scenes": [scene]}))
    every, _ = shots(board, monkeypatch, names=False)
    once, taken = shots(board, monkeypatch)
    assert differences(every, once) == []
    assert taken < len(every)


def test_a_text_that_comes_back_while_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its words are hidden again on new nodes: the frame is not the one with all of them read."""
    text = "Every word counts here too"
    words = {"Every": {"weight": 900}}  # its nodes are swapped, so its words are found by count
    title = {"type": "text", "id": "t", "at": [40, 40, 1200, 300], "text": text, "words": words}
    swaps = [
        {"at": 2, "action": "set", "target": "t", "text": "Something else entirely"},
        {"at": 2.5, "action": "set", "target": "t", "text": text},
    ]
    board = tmp_path / "back.json"
    scene = {"id": "a", "dur": 6, "canvas": {"elements": [title], "timeline": swaps}}
    defaults = {"pace": "reveal", "pace_wpm": 60}
    board.write_text(json.dumps({**STILL, "defaults": defaults, "scenes": [scene]}))
    every, _ = shots(board, monkeypatch, names=False)
    once, _ = shots(board, monkeypatch)
    assert differences(every, once) == []


def test_a_background_that_moves_is_drawn_every_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    board = tmp_path / "moving.json"
    board.write_text(json.dumps({**STILL, "defaults": {"pace": "hold", "bg": {"type": "aurora"}}}))
    got, taken = shots(board, monkeypatch)
    assert taken == len(got)

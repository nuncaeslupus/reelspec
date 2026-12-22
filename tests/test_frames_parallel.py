"""Frames are the same whichever page draws them, and in whatever order."""

import io
from pathlib import Path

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

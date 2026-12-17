"""The v0.2 walkthrough example: a calm product walkthrough on one canvas scene (R19)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from PIL import Image

from reelspec import render
from reelspec.fonts import LOCK_NAME

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "examples" / "walkthrough.yaml"
PACKAGED = ROOT / "src" / "reelspec" / "examples" / "walkthrough.yaml"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "reelspec", *args], capture_output=True, text=True, check=False
    )


def test_walkthrough_board_lines_at_most_70() -> None:
    assert len(BOARD.read_text().splitlines()) <= 70


def test_example_walkthrough_prints_the_board() -> None:
    result = run("example", "walkthrough")
    assert result.returncode == 0
    assert result.stdout == BOARD.read_text() == PACKAGED.read_text()


def test_walkthrough_shows_every_listed_feature() -> None:
    board = yaml.safe_load(BOARD.read_text())
    assert board["preset"] == "blog-walkthrough" and board["defaults"]["loop"] is True
    assert board["theme"]["extends"] == "calm"
    google = [f for f in board["theme"]["fonts"].values() if f.startswith("google:")]
    assert google and set(google) <= set(json.loads((BOARD.parent / LOCK_NAME).read_text()))
    [scene] = board["scenes"]
    types = {e["type"] for e in scene["canvas"]["elements"]}
    assert {"composer", "modal", "consent", "toast", "cursor"} <= types
    entries = scene["canvas"]["timeline"]
    assert {"type", "send", "click", "move"} <= {e["action"] for e in entries}
    zooms = [e["scale"] for e in entries if e["action"] == "zoom-to"]
    assert max(zooms) > 1 and zooms[-1] == 1  # camera in, then out
    assert [o["type"] for o in scene["overlays"]] == ["footnote"]


def test_walkthrough_checks_clean() -> None:
    result = run("check", str(BOARD), "--info", "--json")
    findings = json.loads(result.stdout)["findings"]
    print(f"walkthrough_check_findings={len(findings)}")
    assert result.returncode == 0 and findings == []


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_walkthrough_renders_gif_within_budget(tmp_path: Path) -> None:
    out = render.render(BOARD, tmp_path / "walkthrough", formats=("gif",))
    gif = out.outputs["gif"]
    with Image.open(gif) as im:
        seconds = getattr(im, "n_frames", 1) / 15
        assert im.size == (1080, 608)
    print(f"walkthrough_gif_bytes={gif.stat().st_size} seconds={seconds:.2f}")
    assert out.findings == []
    assert abs(seconds - 18) <= 2
    assert gif.stat().st_size < 5_000_000

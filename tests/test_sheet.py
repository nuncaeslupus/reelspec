"""`sheet`: one PNG, a tile per scene at its mid time, labelled, within 300 KB."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import render, sheet
from reelspec.cli import main
from reelspec.render import UsageError

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "examples" / "readme-demo.yaml"


@pytest.fixture(scope="module")
def reference(tmp_path_factory: pytest.TempPathFactory) -> tuple[render.Outcome, Path]:
    dest = tmp_path_factory.mktemp("sheet") / "demo.png"
    return sheet.sheet(REFERENCE, dest), dest


def test_sheet_reference_example_under_300kb(reference: tuple[render.Outcome, Path]) -> None:
    out, dest = reference
    scenes = yaml.safe_load(REFERENCE.read_text())["scenes"]
    assert out.findings == []
    assert out.outputs == {"png": dest}
    assert len(out.frame_hashes) == len(scenes)  # one tile per scene
    cols = min(sheet.MAX_COLS, len(scenes))
    rows = -(-len(scenes) // cols)
    with Image.open(dest) as im:
        tile_w = (im.width - (cols + 1) * sheet.GAP) // cols
        assert tile_w >= sheet.MIN_TILE_W
        assert im.height > rows * tile_w * 9 // 16
    size = dest.stat().st_size
    assert size <= sheet.MAX_BYTES
    print(f"sheet_png_bytes={size}")


def test_sheet_layout_grid() -> None:
    assert sheet.grid(1) == (1, 1)
    assert sheet.grid(4) == (4, 1)
    assert sheet.grid(5) == (4, 2)
    assert sheet.grid(9) == (4, 3)


def test_sheet_tile_times() -> None:
    from reelspec.timeline import SceneTime

    def scene(start: float, dur: float, overlap: float, motion: float) -> SceneTime:
        return SceneTime("s", start, dur, 0, 0, True, "fade", overlap, motion=motion)

    def canvas(*entries: tuple[float, str]) -> dict[str, Any]:
        timeline = [{"at": at, "target": "x", "action": a, "dur": 0.5} for at, a in entries]
        return {"canvas": {"elements": [], "timeline": timeline}}

    scenes = [
        scene(0.0, 2.0, 0.0, 0.0),  # nothing moves: the middle
        scene(1.5, 4.0, 0.5, 3.0),  # a late reveal: once it is in
        scene(5.0, 4.0, 0.5, 4.0),  # moves to its end: before the next transition
        scene(8.5, 4.0, 0.5, 3.5),  # an exit after the middle: before it starts
        scene(12.0, 4.0, 0.5, 1.0),  # an exit before the middle: the middle
    ]
    board = [
        {"title": {"text": "a"}},
        canvas((2.5, "fade-in")),
        canvas((3.5, "fade-in")),
        canvas((2.0, "fade-in"), (3.0, "fade-out")),
        canvas((0.5, "fade-out")),
    ]
    assert sheet.tile_times(scenes, board) == [1.0, 4.5, 8.5, 11.5, 14.0]


def test_cli_sheet_stops_on_errors(tmp_path: Path) -> None:
    board = tmp_path / "bad.yaml"
    board.write_text("version: 1\ntitle: t\nscenes: [{title: {}}]\n")
    dest = tmp_path / "s.png"
    assert main(["sheet", str(board), "-o", str(dest), "--json"]) == 1
    assert not dest.exists()


def test_cli_sheet_writes_png(tmp_path: Path) -> None:
    board = tmp_path / "b.yaml"
    board.write_text("version: 1\ntitle: t\nscenes: [{title: {text: hi}, dur: 0.5}]\n")
    dest = tmp_path / "s.png"
    assert main(["sheet", str(board), "-o", str(dest)]) == 0
    with Image.open(dest) as im:
        assert im.format == "PNG"


def test_sheet_of_moments(tmp_path: Path) -> None:
    board = tmp_path / "b.yaml"
    board.write_text(
        "version: 1\ntitle: t\nscenes: [{title: {text: hi}, dur: 2}, {title: {text: ho}, dur: 2}]\n"
    )
    dest = tmp_path / "s.png"
    assert main(["sheet", str(board), "--every", "0.25", "-o", str(dest)]) == 0
    with Image.open(dest) as im:
        many = im.size
    assert main(["sheet", str(board), "--t", "0.5,3", "-o", str(dest)]) == 0
    with Image.open(dest) as im:
        two = im.size
    assert many[0] > two[0] and many[1] > two[1]  # a row of two, and rows of six
    assert main(["sheet", str(board), "--t", "0.5,9", "-o", str(dest)]) == 2  # past the end
    assert main(["sheet", str(board), "--every", "0.05", "-o", str(dest)]) == 2  # too many


def test_sheet_moments_are_in_the_middle_of_their_steps() -> None:
    assert sheet._moments(3.2, 1, ()) == [0.5, 1.5, 2.5, 3.2]  # its end too
    assert sheet._moments(3 * 1.1, 1.1, ()) == [0.55, 1.65, 2.75]
    for every in (0, -1, 1e-9, float("inf")):
        with pytest.raises(UsageError, match="every"):
            sheet._moments(3.2, every, ())
    assert sheet._moments(0.3, 1, ()) == [0.3]
    assert sheet._moments(3.2, None, [0, 3.2]) == [0, 3.2]

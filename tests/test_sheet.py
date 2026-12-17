"""`sheet`: one PNG, a tile per scene at its mid time, labelled, within 300 KB."""

from pathlib import Path

import pytest
import yaml
from PIL import Image

from reelspec import render, sheet
from reelspec.cli import main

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


def test_sheet_mid_times() -> None:
    from reelspec.timeline import SceneTime

    scenes = [
        SceneTime("a", 0.0, 2.0, 0, 0, True, "cut", 0),
        SceneTime("b", 1.5, 3.0, 0, 0, True, "fade", 0.5),
    ]
    assert sheet.mid_times(scenes) == [1.0, 3.0]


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

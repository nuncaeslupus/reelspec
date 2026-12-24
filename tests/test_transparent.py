"""Transparent output for laying over footage: `render --format mov` (ProRes 4444 with alpha)
and `still --transparent`. Every background (theme, `bg`, a scene's, a canvas's) is left out;
the gif, mp4 and plain stills keep theirs."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import render
from reelspec.cli import main

BOX = [160, 90, 320, 180]
SHAPE = {"type": "shape", "kind": "rect", "fill": "#ff0000", "at": BOX}


def _write(folder: Path, canvas: dict[str, Any], **scene: Any) -> Path:
    board = {
        "version": 1,
        "title": "overlay",
        "preset": "readme-gif",
        "scenes": [
            {"dur": 0.4, "canvas": {"size": [640, 360], "elements": [SHAPE]} | canvas} | scene
        ],
    }
    path = folder / "board.json"
    path.write_text(json.dumps(board))
    return path


@pytest.mark.parametrize(
    ("canvas", "scene"),
    [
        ({}, {}),
        ({"bg": "#00ff00"}, {}),
        ({"bg": {"type": "aurora"}}, {}),
        ({}, {"bg": {"type": "gradient"}}),
    ],
)
def test_still_transparent_leaves_every_background_out(
    tmp_path: Path, canvas: dict[str, Any], scene: dict[str, Any]
) -> None:
    out = tmp_path / "s.png"
    board = _write(tmp_path, canvas, **scene)
    assert (
        main(["still", str(board), "--t", "0.3", "-o", str(out), "--transparent", "--force"]) == 0
    )
    with Image.open(out) as im:
        assert im.mode == "RGBA"
        w, h = im.size
        assert im.getpixel((5, 5)) == (0, 0, 0, 0)
        assert im.getpixel((w // 2, h // 2)) == (255, 0, 0, 255)


def test_mov_has_alpha_and_the_mp4_beside_it_a_background(tmp_path: Path) -> None:
    board = _write(tmp_path, {"bg": "#0000ff"})
    out = render.render(board, tmp_path / "v", ["mp4", "mov"], force=True, fresh=True)
    assert set(out.outputs) == {"mp4", "mov"}
    probe = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,profile,pix_fmt"]
    info = subprocess.run(
        [*probe, "-of", "csv=p=0", str(out.outputs["mov"])], capture_output=True, text=True
    ).stdout
    assert "prores" in info and "4444" in info and "yuva444p" in info
    corner: dict[str, Any] = {}
    middle: dict[str, Any] = {}
    for fmt, path in out.outputs.items():
        png = tmp_path / f"{fmt}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", png], check=True)
        with Image.open(png) as im:
            rgba = im.convert("RGBA")
            corner[fmt] = rgba.getpixel((5, 5))
            middle[fmt] = rgba.getpixel((rgba.width // 2, rgba.height // 2))
    assert corner["mov"][3] == 0 and middle["mov"][3] == 255
    assert corner["mp4"][3] == 255 and corner["mp4"][2] > 200
    assert middle["mov"][0] > 245 and max(middle["mov"][1:3]) < 10


def test_webm_has_alpha(tmp_path: Path) -> None:
    out = render.render(_write(tmp_path, {}), tmp_path / "v", ["webm"], force=True, fresh=True)
    png = tmp_path / "f.png"
    vp9 = ["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-i", str(out.outputs["webm"])]
    subprocess.run([*vp9, "-frames:v", "1", str(png)], check=True)
    with Image.open(png) as im:
        assert im.mode == "RGBA"
        corner: Any = im.getpixel((5, 5))
        middle: Any = im.getpixel((im.width // 2, im.height // 2))
    assert corner[3] == 0 and middle[3] == 255
    assert middle[0] > 240 and max(middle[1:3]) < 16


def test_mov_frames_are_kept_apart_from_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REELSPEC_REUSE", "1")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    board = _write(tmp_path, {})
    first = render.render(board, tmp_path / "v", ["gif", "mov"], force=True)
    again = render.render(board, tmp_path / "v", ["gif", "mov"], force=True)
    assert first.reused == 0 and again.reused == len(again.frame_hashes)
    assert again.frame_hashes == first.frame_hashes


def test_mov_keeps_its_colours_after_a_wholly_opaque_scene(tmp_path: Path) -> None:
    full = {**SHAPE, "at": [0, 0, 640, 360]}
    scenes = [
        {"dur": 0.4, "transition": "cut", "canvas": {"size": [640, 360], "elements": [el]}}
        for el in (full, {**SHAPE, "fill": "#00ff00"}, full)
    ]
    path = tmp_path / "b.json"
    path.write_text(
        json.dumps({"version": 1, "title": "o", "preset": "readme-gif", "scenes": scenes})
    )
    out = render.render(path, tmp_path / "v", ["mov"], force=True, fresh=True)
    png = tmp_path / "f.png"
    cut = ["ffmpeg", "-v", "error", "-ss", "0.6", "-i", str(out.outputs["mov"])]
    subprocess.run([*cut, "-frames:v", "1", str(png)], check=True)
    with Image.open(png) as im:
        rgba: Any = im.convert("RGBA").getpixel((im.width // 2, im.height // 2))
    assert rgba[1] > 245 and max(rgba[0], rgba[2]) < 10 and rgba[3] == 255

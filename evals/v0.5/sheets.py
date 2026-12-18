"""Render a replica board and build its contact sheets (plan T16).

Usage: uv run python evals/v0.5/sheets.py OUT_DIR BOARD... [--ref-dir DIR]

For each board: `reelspec render` to MP4 (and a small GIF), six frames per scene at the
same fractions of each scene ((i + 0.5) / 6) that the reference sheets are read at, a
3-column sheet of them, and, when DIR holds `<name>.png`, a side-by-side sheet: the
reference on the left, the render on the right.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml
from PIL import Image

TILE = (400, 225)


def _frames(mp4: Path, durs: list[float], out: Path) -> list[Path]:
    probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0"]
    total = float(subprocess.check_output([*probe, str(mp4)]).decode())
    scale = total / sum(durs)
    paths, start = [], 0.0
    for s, dur in enumerate(durs):
        for i in range(6):
            t = (start + dur * (i + 0.5) / 6) * scale
            p = out / f"f{s}-{i}.png"
            cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4)]
            subprocess.run([*cmd, "-frames:v", "1", str(p)], check=True)
            paths.append(p)
        start += dur
    return paths


def _grid(paths: list[Path]) -> Image.Image:
    rows = (len(paths) + 2) // 3
    sheet = Image.new("RGB", (TILE[0] * 3, TILE[1] * rows), "white")
    for k, p in enumerate(paths):
        im = Image.open(p).convert("RGB").resize(TILE)
        sheet.paste(im, ((k % 3) * TILE[0], (k // 3) * TILE[1]))
    return sheet


def build(board: Path, out: Path, ref_dir: Path | None) -> None:
    name = board.stem
    work = out / f".{name}"
    work.mkdir(parents=True, exist_ok=True)
    base = out / name
    cmd = [sys.executable, "-m", "reelspec", "render", str(board), "-o", str(base)]
    subprocess.run([*cmd, "--format", "mp4"], check=True)
    scenes = yaml.safe_load(board.read_text())["scenes"]
    sheet = _grid(_frames(base.with_suffix(".mp4"), [float(s.get("dur", 1)) for s in scenes], work))
    sheet.save(out / f"{name}-sheet.png")
    ref = ref_dir / f"{name}.png" if ref_dir else None
    if ref and ref.exists():
        left = Image.open(ref).convert("RGB")
        left = left.resize((sheet.width, round(left.height * sheet.width / left.width)))
        both = Image.new("RGB", (sheet.width * 2 + 16, max(left.height, sheet.height)), "black")
        both.paste(left, (0, 0))
        both.paste(sheet, (sheet.width + 16, 0))
        both.save(out / f"{name}-side.png")
    gif = ["ffmpeg", "-v", "error", "-y", "-i", str(base.with_suffix(".mp4"))]
    vf = "fps=10,scale=540:-1:flags=lanczos"
    subprocess.run([*gif, "-vf", vf, str(base.with_suffix(".gif"))], check=True)


def main(argv: list[str]) -> None:
    ref_dir = None
    if "--ref-dir" in argv:
        i = argv.index("--ref-dir")
        ref_dir = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2 :]
    out = Path(argv[0])
    for b in argv[1:]:
        build(Path(b), out, ref_dir)


if __name__ == "__main__":
    main(sys.argv[1:])

"""`sheet`: one contact-sheet PNG, a tile per scene at its mid time, for review by eye or LLM.

Same pipeline as `still`: resolve -> timeline -> run_checks (stop on errors unless force) ->
one seek per scene at start + dur/2 -> tiles on a grid of up to MAX_COLS columns, each
labelled "<index> · <template>" (index as in /scenes/<index>). The tile width shrinks until
the PNG fits MAX_BYTES.
"""

import hashlib
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from reelspec.fonts import FontMode
from reelspec.render import Outcome, Session, _blocked, _open, _start, one_locale
from reelspec.runtime import PageError
from reelspec.timeline import SceneTime, template_of

MAX_BYTES = 300_000
MAX_COLS = 4
GAP = 8
LABEL_H = 24
TILE_W = 480  # first try; shrunk by SHRINK until the PNG fits
MIN_TILE_W = 160
SHRINK = 0.85
BG = (24, 24, 27)
FG = (228, 228, 231)


def grid(n: int) -> tuple[int, int]:
    """(columns, rows) for n tiles."""
    cols = min(MAX_COLS, max(n, 1))
    return cols, -(-n // cols)


def mid_times(scenes: Sequence[SceneTime]) -> list[float]:
    return [s.start + s.dur / 2 for s in scenes]


def compose(frames: Sequence[Image.Image], labels: Sequence[str], tile_w: int) -> Image.Image:
    """Frames scaled to `tile_w` on a grid, each with its label underneath."""
    cols, rows = grid(len(frames))
    fw, fh = frames[0].size
    tile_h = round(tile_w * fh / fw)
    cell_h = tile_h + LABEL_H
    sheet = Image.new("RGB", (GAP + cols * (tile_w + GAP), GAP + rows * (cell_h + GAP)), BG)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=14)
    for i, (frame, label) in enumerate(zip(frames, labels, strict=True)):
        x = GAP + (i % cols) * (tile_w + GAP)
        y = GAP + (i // cols) * (cell_h + GAP)
        sheet.paste(frame.convert("RGB").resize((tile_w, tile_h), Image.Resampling.LANCZOS), (x, y))
        draw.text((x + 2, y + tile_h + 4), label, fill=FG, font=font)
    return sheet


def encode_png(frames: Sequence[Image.Image], labels: Sequence[str]) -> bytes:
    """The largest tile width (down to MIN_TILE_W) whose 256-colour PNG fits MAX_BYTES."""
    tile_w = TILE_W
    while True:
        img = compose(frames, labels, tile_w).quantize(256, dither=Image.Dither.NONE)
        buf = io.BytesIO()
        img.save(buf, "PNG", compress_level=9)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES or tile_w <= MIN_TILE_W:
            return data
        tile_w = max(MIN_TILE_W, int(tile_w * SHRINK))


def sheet(
    path: Path,
    dest: Path,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
) -> Outcome:
    """Write the contact sheet of `path` to `dest`; outputs stay empty when findings stop it."""
    loc = one_locale(path, locale)
    resolved, preset, out = _open(path, preset_name, variables, font_mode, loc)
    if _blocked(out.findings, force):
        return out
    frames: list[Image.Image] = []
    with Session(preset.size) as session:
        if not _start(session, resolved, preset, out) or _blocked(out.findings, force):
            return out
        try:
            for t in mid_times(out.scenes):
                session.seek(min(t, out.total))
                png = session.screenshot("png")
                out.frame_hashes.append(hashlib.sha256(png).hexdigest())
                frames.append(Image.open(io.BytesIO(png)))
        except PageError as exc:
            out.findings.append(exc.finding)
            out.frame_hashes = []
            return out
    names = [
        s["_from"]["template"] if "_from" in s else template_of(s) for s in resolved.board["scenes"]
    ]
    labels = [f"{i} · {name}" for i, name in enumerate(names)]
    dest.write_bytes(encode_png(frames, labels))
    out.outputs = {"png": dest}
    return out

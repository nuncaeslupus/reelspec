"""`sheet`: one contact-sheet PNG, a tile per scene once its items are in, for review by eye or LLM.

Same pipeline as `still`: resolve -> timeline -> run_checks (stop on errors unless force) ->
one seek per scene at its `tile_times` -> tiles on a grid of up to MAX_COLS columns, each
labelled "<index> · <template>" (index as in /scenes/<index>). The tile width shrinks until
the PNG fits MAX_BYTES.
"""

import hashlib
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from reelspec import kits
from reelspec.canvas import resolve_at
from reelspec.elements import timelines_of
from reelspec.fonts import FontMode
from reelspec.model import parse
from reelspec.render import (
    Outcome,
    Session,
    _blocked,
    _open,
    _start,
    one_locale,
    pick_preset,
)
from reelspec.resolve import resolve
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


def tile_times(
    scenes: Sequence[SceneTime], board: Sequence[dict[str, Any]], late: bool = False
) -> list[float]:
    """When each scene is drawn: its middle, or later, when everything it reveals is in
    (`motion`), but before an exit (a `*-out` entry) after the middle or the transition to the
    next scene takes something away; `late`: as late as that allows."""
    out = []
    for i, (s, scene) in enumerate(zip(scenes, board, strict=True)):
        mid = s.dur / 2
        ends = [s.dur - scenes[i + 1].overlap if i + 1 < len(scenes) else s.dur]
        for _, entries in timelines_of(scene):
            for entry, (start, _end) in zip(entries, resolve_at(entries), strict=True):
                if entry["action"].endswith("-out") and start > mid:
                    ends.append(start)
        out.append(s.start + max(mid, min(s.dur - 0.05 if late else s.motion, *ends)))
    return out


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
    board: dict[str, Any] | None = None,
) -> Outcome:
    """Write the contact sheet of `path` to `dest`; outputs stay empty when findings stop it.
    `board` is drawn as if it were that file, whatever its length: all of a style's blocks
    one after another are no video for the preset's limits."""
    if board is None:
        loc = one_locale(path, locale)
        resolved, preset, out = _open(path, preset_name, variables, font_mode, loc)
    else:
        resolved = resolve(board, path.parent, variables, font_mode, locale)
        preset = pick_preset(resolved.board, preset_name, path.parent)
        out = Outcome(findings=list(resolved.findings))
    if _blocked(out.findings, force):
        return out
    late = kits.KEY in resolved.board  # a block is made to be seen complete
    frames: list[Image.Image] = []
    with Session(preset.size) as session:
        started = _start(session, resolved, preset, out)
        if board is not None:
            out.findings = [f for f in out.findings if f.code not in ("E-LENGTH", "E-SIZE-BUDGET")]
        if not started or _blocked(out.findings, force):
            return out
        try:
            for t in tile_times(out.scenes, resolved.board["scenes"], late):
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
    if late:  # a block's own name
        given = (board or parse(path))["scenes"]
        drawn = zip(names, given, resolved.board["scenes"], strict=True)
        names = [next((k for k in own if k not in scene), name) for name, own, scene in drawn]
    numbered = [f"{i} · {name}" for i, name in enumerate(names)]
    dest.write_bytes(encode_png(frames, numbered))
    out.outputs = {"png": dest}
    return out

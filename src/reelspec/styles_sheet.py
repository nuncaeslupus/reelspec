"""`styles`: one PNG with the board drawn in every built-in theme, a tile per theme
(`tiles_sheet` draws any labelled variants, as `looks` does).

Each tile is the board with `theme` set to that theme (`tile`), at the middle of its middle scene;
tiles and size budget as `sheet`. Resolve errors stop it unless `force`; the browser checks
are left to `check`, so twelve themes cost twelve page loads and no measuring.
"""

import hashlib
import io
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from PIL import Image

from reelspec import timeline
from reelspec.canvas import data_entry, registry_names
from reelspec.fonts import FontMode
from reelspec.model import parse
from reelspec.render import Outcome, Session, _blocked, one_locale, page_board, pick_preset
from reelspec.resolve import resolve
from reelspec.runtime import PageError
from reelspec.sheet import encode_png


def tile(raw: dict[str, Any], name: str) -> dict[str, Any]:
    """`raw` in theme `name`. Under `style: auto` the theme's own background (else its plain
    `bg` colour) and transition fill the defaults the board leaves out before the pick does,
    so each tile shows its theme's look; the pick still sets the layouts."""
    board = {**raw, "theme": name}
    if raw.get("style") == "auto":
        theme = data_entry("theme", name)
        own = {"bg": theme.get("background", "bg"), "transition": theme.get("transition")}
        own = {k: v for k, v in own.items() if v is not None}
        board["defaults"] = {**own, **(raw.get("defaults") or {})}
    return board


def styles_sheet(
    path: Path,
    dest: Path,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
) -> Outcome:
    """Write the theme sheet of `path` to `dest`; outputs stay empty when findings stop it."""
    raw = parse(path)
    tiles = [(name, tile(raw, name)) for name in registry_names()["theme"]]
    return tiles_sheet(path, tiles, dest, preset_name, force, variables, font_mode, locale)


def tiles_sheet(
    path: Path,
    tiles: list[tuple[str, dict[str, Any]]],
    dest: Path,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
) -> Outcome:
    """Write one PNG of labelled boards (variants of the board at `path`) to `dest`."""
    loc = one_locale(path, locale)
    out = Outcome()
    frames: list[Image.Image] = []
    session: Session | None = None
    with ExitStack() as stack:
        for _, board in tiles:
            resolved = resolve(board, path.parent, variables, font_mode, loc)
            out.findings = list(resolved.findings)
            if _blocked(out.findings, force):
                return out
            preset = pick_preset(resolved.board, preset_name, path.parent)
            session = session or stack.enter_context(Session(preset.size))
            try:
                tl = timeline.load(session, page_board(resolved.board, preset))
                mid = tl.scenes[len(tl.scenes) // 2]
                session.seek(min(mid.start + mid.dur / 2, tl.total))
                png = session.screenshot("png")
            except PageError as exc:
                return Outcome([*out.findings, exc.finding])
            out.frame_hashes.append(hashlib.sha256(png).hexdigest())
            frames.append(Image.open(io.BytesIO(png)))
    dest.write_bytes(encode_png(frames, [label for label, _ in tiles]))
    return Outcome(out.findings, {"png": dest}, out.frame_hashes)

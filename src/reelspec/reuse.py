"""Keep a render's frames, so the next render of the same output draws only what changed.

A frame depends on the runtime's code, the browser, what every scene shares (theme, fonts,
defaults, page size), the scenes on screen with the clock of each, and, under a background that
moves, the video's own clock. `keys` hashes exactly that per frame, so a scene that only starts
earlier or later keeps its frames. Kept frames live in `~/.cache/reelspec/frames/<output>/`
(`$XDG_CACHE_HOME` honoured): one folder per output, holding its last render's frames only, with
the pieces of its MP4 (encode.py, film.py); the longest unused folders go when all of them pass
LIMIT.
"""

import hashlib
import json
import os
import shutil
from collections.abc import Sequence
from contextlib import suppress
from functools import cache
from pathlib import Path
from typing import Any

from reelspec import plugins
from reelspec.fonts import cache_dir
from reelspec.frames import JPEG_QUALITY
from reelspec.runtime import BROWSER_ARGS, RUNTIME_DIR, Session

LIMIT = 2_000_000_000  # bytes over all outputs; a 60 s video at 1080p is about 200 MB
# Not drawn (the fields that use them hold what `vars` and `data` give), or (scenes) hashed per
# frame. `_media` holds a video's frames under a key that is a hash of the clip and how it is
# cut, and the scene that plays it names that key.
NOT_SHARED = {"title", "description", "vars", "data", "scenes", "_media"}


def enabled() -> bool:
    """REELSPEC_REUSE=0 turns it off, as `render --fresh` does."""
    return os.environ.get("REELSPEC_REUSE", "") != "0"


def _sha(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        raw = part if isinstance(part, bytes) else json.dumps(part, sort_keys=True).encode()
        h.update(len(raw).to_bytes(8) + raw)
    return h.hexdigest()


@cache
def _code() -> str:
    files = sorted(p for p in RUNTIME_DIR.rglob("*") if p.is_file())
    return _sha(*(x for p in files for x in (str(p.relative_to(RUNTIME_DIR)), p.read_bytes())))


def keys(
    session: Session, board: dict[str, Any], times: Sequence[float], alpha: bool = False
) -> list[str]:
    """One key per time: two frames with the same key are the same picture. `session` holds
    `board`, loaded with its scenes' `dur` set; `alpha`: frames without a background."""
    shared = _sha(
        _code(),
        plugins.SCRIPTS,
        session.browser_version,
        BROWSER_ARGS,
        "png" if alpha else JPEG_QUALITY,
        session.size,
        session.scale,
        {k: v for k, v in board.items() if k not in NOT_SHARED},
    )
    scenes = [_sha(s) for s in board["scenes"]]
    out = []
    for view in session.views(times):
        on = [[scenes[s["scene"]], s] for s in view["on"]]
        for _, s in on:
            del s["scene"]  # its place in the board is not drawn
        out.append(_sha(shared, on, view["clock"]))
    return out


def folder(base: Path) -> Path:
    """Where the frames of the output `base` are kept."""
    return cache_dir().parent / "frames" / _sha(str(base.resolve()))[:32]


def load(home: Path, key: str) -> bytes | None:
    try:
        return (home / f"{key}.jpg").read_bytes()
    except OSError:
        return None


def save(home: Path, key: str, jpeg: bytes) -> None:
    """Best effort: a full or read-only disk costs the next render time, never this one."""
    part = home / f"{key}.{os.getpid()}.part"
    try:
        home.mkdir(parents=True, exist_ok=True)
        part.write_bytes(jpeg)
        part.replace(home / f"{key}.jpg")
    except OSError:
        with suppress(OSError):
            part.unlink(missing_ok=True)


def keep(part: Path, kept: Path) -> None:
    """A copy of a piece of the video, best effort as `save`."""
    draft = kept.with_suffix(f".{os.getpid()}.part")
    try:
        kept.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(part, draft)
        draft.replace(kept)
    except OSError:
        with suppress(OSError):
            draft.unlink(missing_ok=True)


def fetch(kept: Path, part: Path) -> bool:
    """`keep`'s copy, back as `part`; False when there is none."""
    try:
        shutil.copyfile(kept, part)
    except OSError:
        return False
    return True


def prune(home: Path, used: set[str], limit: int = LIMIT) -> None:
    """Drop `home`'s frames this render did not use, then the folders unused for longest while
    all of them together are over `limit` bytes."""
    try:
        for f in home.iterdir():
            if f.stem not in used:
                f.unlink(missing_ok=True)
        os.utime(home)
        homes = sorted((d for d in home.parent.iterdir() if d.is_dir()), key=_age)
        sizes = {d: sum(f.stat().st_size for f in d.iterdir()) for d in homes}
    except OSError:  # another render is at work in there: the next one tidies up
        return
    total = sum(sizes.values())
    for d in homes:
        if total <= limit:
            break
        total -= sizes[d]
        shutil.rmtree(d, ignore_errors=True)


def _age(d: Path) -> float:
    return d.stat().st_mtime

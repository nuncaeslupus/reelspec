"""Draw and encode an MP4 inside the browser pages, without a screenshot per frame.

`runtime/shot.js` paints the page into a canvas and hands each frame to the browser's own H.264
encoder, so a frame never leaves the page as a picture: several times faster than frames.py and
x264. It needs Chrome 157 or later; render.py keeps to screenshots elsewhere, and for a GIF or
a video without background.

The film is made in pieces that start where a scene does (`encode.pieces`), each by whichever
page is free. A piece is kept under the keys of its frames (reuse.py), so an edit films only the
pieces it touches.
"""

import hashlib
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reelspec import encode, frames, reuse
from reelspec.runtime import PageError, Session

BITS_PER_PIXEL = 0.13  # of a frame: 8 Mbit/s for 1080p at 30 fps
# (macroblocks a second, macroblocks a frame, High profile codec) of H.264 levels 4.0 to 5.2
LEVELS = (
    (245_760, 8_192, "avc1.640028"),
    (522_240, 8_704, "avc1.64002A"),
    (983_040, 36_864, "avc1.640033"),
    (2_073_600, 36_864, "avc1.640034"),
)
Settings = tuple[list[int], str, int, int]


@dataclass
class Film:
    files: list[Path]  # a piece each, in order
    names: set[str]  # what they are kept under, without suffix
    reused: int = 0  # frames in pieces kept from an earlier render
    requests: int = 0  # requests the helper pages made


def _settings(session: Session, fps: int) -> Settings | None:
    """What shot.js encodes with: (size, codec, bits a second, fps); None over every level."""
    w, h = (round(n * session.scale) // 2 * 2 for n in session.size)
    blocks = -(-w // 16) * -(-h // 16)
    for rate, frame, codec in LEVELS:
        if blocks <= frame and blocks * fps <= rate:
            return [w, h], codec, round(w * h * fps * BITS_PER_PIXEL), fps
    return None


def can(session: Session, fps: int) -> bool:
    """Whether the session's browser films its page at this size and rate. REELSPEC_FILM=0 says
    no: a screenshot a frame and x264, slower, for a file about half as large."""
    if os.environ.get("REELSPEC_FILM", "") == "0" or not encode.joins():
        return False
    settings = _settings(session, fps)
    return bool(settings and session.page.evaluate("a => reelspec.shot.can(...a)", settings))


def shoot(
    session: Session,
    board: dict[str, Any],
    times: list[float],
    keys: list[str],
    runs: list[tuple[int, int]],
    fps: int,
    folder: Path,
    home: Path | None,
    jobs: int | None = None,
    ready: Callable[[int], None] = lambda n: None,
) -> Film:
    """The H.264 of each of `runs` (first frame, how many) of the board `session` holds, on
    `frames.job_count(jobs)` pages. `keys` names each frame (reuse.py). `ready(n)` is told of n
    more frames, on the pages' threads. A PageError on any page stops them all and is raised
    here; a helper whose browser does not start leaves its pieces to the others."""
    settings = _settings(session, fps)
    assert settings is not None, "ask can() first"
    names = [_name(settings, keys[a : a + n]) for a, n in runs]
    film = Film([folder / f"{k}.h264" for k in range(len(runs))], set(names))
    todo = []
    for k, (_, n) in enumerate(runs):
        if home and reuse.fetch(home / f"{names[k]}.h264", film.files[k]):
            film.reused += n
            ready(n)
        else:
            todo.append(k)
    todo.sort(key=lambda k: -runs[k][1])  # the longest first: the pages end together
    left = iter(todo)
    lock = threading.Lock()
    errors: list[BaseException] = []

    def take() -> int | None:
        with lock:
            return None if errors else next(left, None)

    def work(page: Session) -> None:
        page.film_start()
        try:
            while (k := take()) is not None:
                first, n = runs[k]
                film.files[k].write_bytes(page.film(times[first : first + n], settings))
                if home:
                    reuse.keep(film.files[k], home / f"{names[k]}.h264")
                ready(n)
        finally:
            page.film_stop()

    def helper() -> None:
        page = Session(session.size, scale=session.scale)
        try:
            try:
                page.open()
                page.load(board)
            except Exception:  # no memory for one more browser: the other pages go on
                return
            work(page)
        except BaseException as exc:
            errors.append(exc)
        finally:
            with lock:
                film.requests += len(page.requests)
            page.close()

    pages = min(frames.job_count(jobs, sum(runs[k][1] for k in todo)), len(todo))
    helpers = [threading.Thread(target=helper, daemon=True) for _ in range(pages - 1)]
    for t in helpers:
        t.start()
    try:
        if todo:
            work(session)
    except BaseException as exc:
        errors.insert(0, exc)
    for t in helpers:
        t.join()
    if errors:
        raise next((e for e in errors if isinstance(e, PageError)), errors[0])
    return film


def _name(settings: Settings, keys: list[str]) -> str:
    return hashlib.sha256(repr((settings, keys)).encode()).hexdigest()

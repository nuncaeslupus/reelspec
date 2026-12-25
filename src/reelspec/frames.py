"""Draw a loaded board's frames with several browser pages at once.

Almost all of a frame's cost is the browser's screenshot, one CPU core per page, and a frame
is a pure function of t: any page may draw any frame and get the same bytes. The caller's
page starts on frame 0 at once; helper threads each open a browser of their own (Playwright's
sync API is bound to its thread), load the same board and take what is left.
"""

import os
import threading
from collections.abc import Callable
from typing import Any

from reelspec.runtime import PageError, Session

JPEG_QUALITY = 90
# A helper costs a browser start and a page load; fewer frames than this each are not worth it.
MIN_FRAMES = 60
# A helper takes a few hundred MB: `--jobs` or REELSPEC_JOBS goes past this default.
MAX_AUTO = 4


def job_count(jobs: int | None, frames: int) -> int:
    """Pages to draw with: `jobs`, else REELSPEC_JOBS, else one per CPU core up to MAX_AUTO,
    never so many that a page has under MIN_FRAMES to draw."""
    env = os.environ.get("REELSPEC_JOBS", "")
    if jobs is None and env.isdecimal() and int(env) > 0:
        jobs = int(env)
    if jobs is None:
        usable = getattr(os, "sched_getaffinity", None)
        jobs = min(MAX_AUTO, len(usable(0)) if usable else os.cpu_count() or 1)
    return max(1, min(jobs, frames // MIN_FRAMES))


def draw(
    session: Session,
    board: dict[str, Any],
    times: list[float],
    save: Callable[[int, bytes], None],
    jobs: int,
    alpha: bool = False,
) -> int:
    """`save(i, jpeg)` (with `alpha`, a PNG without background) for the frame at each of
    `times`, drawn by `session` (which holds `board`, its scenes' `dur` set) and `jobs - 1`
    helpers; `save` runs on their threads.
    Returns the requests the helpers' pages made. A PageError on any page stops them all and
    is raised here; a helper whose browser does not start leaves its frames to the others."""
    todo = iter(range(len(times)))
    lock = threading.Lock()
    errors: list[BaseException] = []
    requests = 0

    def take() -> int | None:
        with lock:
            return None if errors else next(todo, None)

    def work(page: Session) -> None:
        while (i := take()) is not None:
            page.seek(times[i])
            save(i, page.cutout() if alpha else page.screenshot("jpeg", JPEG_QUALITY))

    def helper() -> None:
        nonlocal requests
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
                requests += len(page.requests)
            page.close()

    helpers = [threading.Thread(target=helper, daemon=True) for _ in range(jobs - 1)]
    for t in helpers:
        t.start()
    try:
        work(session)
    except BaseException as exc:
        errors.insert(0, exc)
    for t in helpers:
        t.join()
    if errors:
        raise next((e for e in errors if isinstance(e, PageError)), errors[0])
    return requests

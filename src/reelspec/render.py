"""`check`, `still` and `render`: resolve, check, step the page's clock, screenshot, encode.

check: resolve.load_board -> timeline.load -> run_checks (static, timeline, browser).

render: resolve.load_board -> timeline.load -> run_checks (stop on errors unless force) ->
seek(i / fps) for every frame the last render of this output did not keep (reuse.py; on `jobs`
pages at once, see frames.py), JPEG (`mov`, `webm`: a PNG without background) into a temp dir
-> encode once -> temp dir removed. An MP4 alone is drawn and encoded inside the pages where
the browser can (film.py).
"""

import hashlib
import itertools
import math
import shutil
import tempfile
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from reelspec import encode, film, frames, i18n, reuse, timeline
from reelspec.canvas import to_source
from reelspec.checks.browser import FONT_MIN_PX, box_lines, browser_checks, moved
from reelspec.checks.cutout import mask_checks
from reelspec.checks.motion import fast_checks
from reelspec.checks.static import static_checks
from reelspec.fonts import FontMode
from reelspec.model import Finding, parse
from reelspec.parts import load_project
from reelspec.presets import (
    DEFAULT_PRESET,
    OWN,
    Preset,
    as_entry,
    design_size,
    load_presets,
    of_board,
    output_width,
    own_entry,
)
from reelspec.resolve import Resolved, load_board
from reelspec.runtime import PageError, Session

__all__ = [
    "Outcome",
    "PageError",
    "Session",
    "UsageError",
    "check",
    "render",
    "render_one",
    "run_checks",
    "still",
]

# Findings that leave no board to draw: --force cannot get past them.
FATAL = frozenset({"E-SCHEMA", "E-VERSION", "E-ELEMENT", "E-KIT", "E-BLOCK"})

Progress = Callable[[int, int], None]

DRAFT_SCALE, DRAFT_FPS = 0.5, 15  # `render --draft`: the layout and timing stay


class UsageError(Exception):
    """Bad arguments (unknown preset or format, time out of range): exit 2."""


@dataclass
class Outcome:
    findings: list[Finding] = field(default_factory=list)
    outputs: dict[str, Path] = field(default_factory=dict)
    frame_hashes: list[str] = field(default_factory=list)  # sha256 of each frame drawn
    total: float = 0.0
    scenes: list[timeline.SceneTime] = field(default_factory=list)  # set once the page loads
    page: dict[str, Any] = field(default_factory=dict)  # the board as the page loaded it
    frames_dir: Path = Path()
    reused: int = 0  # frames kept from the last render of this output (render only)
    page_requests: int = 0  # requests the page made beyond its runtime files (render only)
    boxes: list[str] = field(default_factory=list)  # `scene/id x y w h` per element (check --boxes)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]


def pick_preset(board: Any, name: str | None, base: Path | None = None) -> Preset:
    """--preset, else the board's `preset`, else readme-gif: the board's project preset
    (`_preset`), a registered one, or one in the project folder of `base`."""
    board = board if isinstance(board, dict) else {}
    chosen = name or board.get("preset") or DEFAULT_PRESET
    found = of_board({**board, "preset": chosen})
    part = load_project(base).get("preset", chosen) if found is None and base else None
    if part is not None:
        try:
            found = of_board({"preset": chosen, OWN: own_entry(chosen, part.entry, part.source)})
        except (KeyError, TypeError, ValueError) as exc:
            raise UsageError(f"project preset {chosen!r} does not load: {exc!r}") from exc
    if found is None:
        known = ", ".join(load_presets())
        raise UsageError(f"unknown preset {chosen!r}; known: {known} and the project's")
    return found


def run_checks(
    session: Session,
    resolved: Resolved,
    tl: timeline.Timeline,
    preset: Preset,
    out: Outcome | None = None,
) -> list[Finding]:
    """The full `check`: resolve's findings, static checks (with the page's anims and total), the
    timeline's W-READING-TIME, then the browser checks (and W-MOTION-FAST) on the loaded page.
    The page measures in a default locale, which a finding names only on a board with `locales`.
    With `out`, its `boxes` get where every element landed."""
    board = resolved.board
    if of_board(board) != preset:  # --preset or --fps overrides the board's
        board = {**board, "preset": preset.name, OWN: as_entry(preset)}
    anims = [sc.anim for sc in tl.scenes]
    measures = session.measure()
    if out is not None:
        out.boxes = box_lines(measures, board)
    browser = browser_checks(measures, preset, moved(board)) + fast_checks(
        session.motion(), preset.size[0]
    )
    browser += mask_checks(session, board, tl)
    if "_locale" not in board:
        browser = [replace(f, locale=None) for f in browser]
    placed = [to_source(board, f) for f in browser]
    found = [*resolved.findings, *static_checks(board, anims, tl.total), *tl.findings, *placed]
    faulty = {_scene_of(f) for f in found if f.severity != "info"}
    # `I-SMALL`: how big a ready block draws is its own matter, and a scene's faults come first
    return [
        f
        for f in found
        if f.code != "I-SMALL" or ("/canvas/" in f.pointer and _scene_of(f) not in faulty)
    ]


def _scene_of(finding: Finding) -> str:
    return "/".join(finding.pointer.split("/")[:3])


def _blocked(findings: list[Finding], force: bool) -> bool:
    errors = [f for f in findings if f.severity == "error"]
    return any(f.code in FATAL for f in errors) or (bool(errors) and not force)


def _open(
    path: Path,
    preset_name: str | None,
    variables: dict[str, Any] | None,
    font_mode: FontMode = "online",
    locale: str | None = None,
) -> tuple[Resolved, Preset, Outcome]:
    resolved = load_board(path, variables, font_mode, locale, preset_name)
    outcome = Outcome(findings=list(resolved.findings))
    return resolved, pick_preset(resolved.board, preset_name, path.parent), outcome


def page_board(board: dict[str, Any], preset: Preset) -> dict[str, Any]:
    """The board for the page's load(): with the preset's safe area (`_safe`, page px), the
    default design size of its canvas scenes (`_design`) and the smallest font `fit: shrink`
    may reach (`_fontMin`, page px)."""
    font_min = FONT_MIN_PX * preset.size[0] / output_width(preset)
    return {
        **board,
        "_safe": list(preset.safe_area),
        "_design": list(design_size(preset)),
        "_fontMin": font_min,
    }


def _start(session: Session, resolved: Resolved, preset: Preset, out: Outcome) -> bool:
    """Load the page and run the checks; False if the page threw (the static errors that
    explain it recorded, else the page's finding)."""
    try:
        board = page_board(resolved.board, preset)
        tl = timeline.load(session, board)
    except PageError as exc:
        static = [f for f in static_checks(resolved.board) if f.severity == "error"]
        # the page's words for a picture that an E-ASSET already names
        known = "element asset missing" in str(exc) and any(
            f.code == "E-ASSET" for f in resolved.findings
        )
        out.findings += static or ([] if known else [exc.finding])
        return False
    out.page = timeline.with_durs(board, tl)
    out.total = tl.total
    out.scenes = tl.scenes
    out.findings = run_checks(session, resolved, tl, preset, out)
    return True


def locales(path: Path, locale: str | None) -> list[str]:
    """`--locale` for `path`: None the default, `all` every one; UsageError if undeclared."""
    try:
        return i18n.chosen(parse(path), locale)
    except ValueError as exc:
        raise UsageError(str(exc)) from exc


def check(
    path: Path,
    preset_name: str | None = None,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = "all",
) -> Outcome:
    """Every finding for `path` in each locale (default: all, one browser session); a board
    that cannot load stops at its load findings. A problem every locale shares is listed
    once (see `i18n.merge`)."""
    per_locale: list[list[Finding]] = []
    out = Outcome()
    with ExitStack() as stack:
        session: Session | None = None
        for loc in locales(path, locale):
            resolved, preset, out = _open(path, preset_name, variables, font_mode, loc)
            if not any(f.code in FATAL for f in out.findings):
                session = session or stack.enter_context(Session(preset.size))
                _start(session, resolved, preset, out)
            per_locale.append(out.findings)
    # every locale has its own reading times: the length told is the last one's
    out.findings = i18n.merge(per_locale)
    return out


@contextmanager
def _session(preset: Preset, shared: Session | None, scale: float = 1) -> Iterator[Session]:
    """A new browser session at the preset's size, or `shared` reset to it (batch)."""
    if shared is None:
        with Session(preset.size, scale=scale) as session:
            yield session
    else:
        shared.reset(preset.size)
        yield shared


def one_locale(path: Path, locale: str | None) -> str:
    """The single locale `still`, `sheet` and `render_one` draw."""
    chosen = locales(path, locale)
    if len(chosen) > 1:
        raise UsageError("--locale all draws only with render")
    return chosen[0]


def formats_for(preset: Preset, formats: Sequence[str] | None) -> tuple[str, ...]:
    chosen = tuple(formats) if formats else tuple(f for f in preset.outputs if f in encode.FORMATS)
    if not chosen:
        raise UsageError(f"preset {preset.name!r} has no video outputs; pass --format gif,mp4")
    bad = [f for f in chosen if f not in encode.FORMATS]
    if bad:
        raise UsageError(f"unknown format {', '.join(bad)}; use gif, mp4, mov and/or webm")
    return chosen


def render(
    path: Path,
    base: Path | None = None,
    formats: Sequence[str] | None = None,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
    session: Session | None = None,
    jobs: int | None = None,
    fresh: bool = False,
    scale: float | None = None,
    fps: int | None = None,
    draft: bool = False,
    progress: Progress | None = None,
) -> Outcome:
    """Render each chosen locale (`--locale X` or `all`; default: the board's first) with
    `render_one`. With several, each base gets `.<locale>` unless it names `{{locale}}`, and
    the outputs are keyed `<locale>.<fmt>`. `session` reuses an open browser (batch); `jobs`
    pages draw at once (default: `frames.job_count`); `fresh` draws every frame again;
    `scale` and `fps` make the files larger, smaller or smoother than the preset's, and
    `draft` is a small, quick one, `<base>.draft.<fmt>`, so it never takes the place of the
    finished files or their kept frames (a shared `session` keeps its own scale). `progress`
    gets the frames ready and how many there are, for each set of them."""
    chosen = locales(path, locale)
    multi = len(chosen) > 1
    base = base or path.with_suffix("")
    if draft:
        base = base.with_name(f"{base.name}.draft")
    if not multi:
        b = i18n.output_base(base, chosen[0], False)
        return render_one(
            path,
            b,
            formats,
            preset_name,
            force,
            variables,
            font_mode,
            locale=chosen[0],
            session=session,
            jobs=jobs,
            fresh=fresh,
            scale=scale,
            fps=fps,
            draft=draft,
            progress=progress,
        )
    merged = Outcome()
    for loc in chosen:
        b = i18n.output_base(base, loc, True)
        one = render_one(
            path,
            b,
            formats,
            preset_name,
            force,
            variables,
            font_mode,
            locale=loc,
            session=session,
            jobs=jobs,
            fresh=fresh,
            scale=scale,
            fps=fps,
            draft=draft,
            progress=progress,
        )
        merged.findings += one.findings
        merged.outputs |= {f"{loc}.{fmt}": p for fmt, p in one.outputs.items()}
        merged.frame_hashes += one.frame_hashes
        merged.reused += one.reused
    return merged


def render_one(
    path: Path,
    base: Path | None = None,
    formats: Sequence[str] | None = None,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
    session: Session | None = None,
    jobs: int | None = None,
    fresh: bool = False,
    scale: float | None = None,
    fps: int | None = None,
    draft: bool = False,
    progress: Progress | None = None,
) -> Outcome:
    """Render `path` in one locale to `<base>.<fmt>`; outputs stay empty when findings stop
    the render. `session` reuses an open browser (batch); by default it opens its own."""
    loc = one_locale(path, locale)
    resolved, preset, out = _open(path, preset_name, variables, font_mode, loc)
    scale = scale or (DRAFT_SCALE if draft else 1)
    chosen = formats_for(preset, formats)
    # the checks judge the finished video (a draft too), at the rate its GIF would get
    judged = replace(preset, fps=min(fps, encode.GIF_FPS)) if fps and "gif" in chosen else preset
    preset = replace(preset, fps=fps or (min(preset.fps, DRAFT_FPS) if draft else preset.fps))
    encode.ffmpeg()  # fail before drawing when ffmpeg is missing
    if _blocked(out.findings, force):
        return out
    base = base or path.with_suffix("")
    with _session(preset, session, scale) as session:
        if not _start(session, resolved, judged, out) or _blocked(out.findings, force):
            return out
        folder = Path(tempfile.mkdtemp(prefix="reelspec-frames-"))
        out.frames_dir = folder
        try:
            home = reuse.folder(base) if reuse.enabled() and not fresh else None
            used: set[str] = set()
            asked = 0
            targets = {fmt: base.with_name(f"{base.name}.{fmt}") for fmt in chosen}
            cuts = [math.ceil(sc.start * preset.fps - 1e-9) for sc in out.scenes]
            if chosen == ("mp4",) and film.can(session, preset.fps):
                asked = _film(
                    session, preset, out, folder, home, used, jobs, cuts, targets["mp4"], progress
                )
            else:
                # with a background (gif, mp4) and without (mov, webm): two sets of frames
                for alpha in sorted({fmt in encode.ALPHA for fmt in chosen}):
                    asked += _draw_frames(
                        session, preset, out, folder, home, used, jobs, alpha, progress
                    )
                gif_width = round(preset.gif_width * min(scale, 1))
                used |= encode.encode(folder, preset.fps, gif_width, targets, cuts, home)
            if home:
                reuse.prune(home, used)
            out.outputs = targets
            out.page_requests = len(session.requests) + asked
        except PageError as exc:
            out.findings.append(exc.finding)
            out.frame_hashes = []
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    return out


def _times(out: Outcome, fps: int) -> list[float]:
    """The moment of each frame of the loaded board."""
    return [min(i / fps, out.total) for i in range(math.floor(out.total * fps + 1e-9) + 1)]


def _film(
    session: Session,
    preset: Preset,
    out: Outcome,
    folder: Path,
    home: Path | None,
    used: set[str],
    jobs: int | None,
    cuts: list[int],
    target: Path,
    progress: Progress | None = None,
) -> int:
    """The loaded board as an MP4 that the browser encodes itself (film.py), but for the pieces
    kept in `home`; the rest as `_draw_frames`. No picture is kept, so a frame's hash is the key
    of what it depends on."""
    times = _times(out, preset.fps)
    keys = reuse.keys(session, out.page, times)
    done = 0
    lock = threading.Lock()

    def ready(n: int) -> None:
        nonlocal done
        with lock:
            done += n
            if progress:
                progress(done, len(times))

    runs = encode.pieces(len(times), cuts)
    made = film.shoot(session, out.page, times, keys, runs, preset.fps, folder, home, jobs, ready)
    encode.join(made.files, preset.fps, len(times), target)
    used |= made.names
    out.reused += made.reused
    out.frame_hashes += keys
    return made.requests


def _draw_frames(
    session: Session,
    preset: Preset,
    out: Outcome,
    folder: Path,
    home: Path | None,
    used: set[str],
    jobs: int | None,
    alpha: bool,
    progress: Progress | None = None,
) -> int:
    """Every frame of the loaded board into `folder`, JPEG or (`alpha`) PNG without background,
    from the frames kept in `home` where they are; adds their hashes and reuse to `out` and
    their keys to `used`. Returns the requests the helper pages made."""
    times = _times(out, preset.fps)
    count = len(times)
    pattern = encode.ALPHA_PATTERN if alpha else encode.FRAME_PATTERN
    hashes = [""] * count
    ready = itertools.count(1)

    def save(i: int, image: bytes) -> None:
        (folder / (pattern % (i + 1))).write_bytes(image)
        hashes[i] = hashlib.sha256(image).hexdigest()
        if progress:
            progress(next(ready), count)

    def draw(j: int, image: bytes) -> None:
        save(todo[j], image)
        if home:
            reuse.save(home, keys[todo[j]], image)

    keys = reuse.keys(session, out.page, times, alpha) if home else []
    used |= set(keys)
    todo = []
    for i in range(count):
        image = reuse.load(home, keys[i]) if home else None
        if image is None:
            todo.append(i)
        else:
            save(i, image)
    out.reused += count - len(todo)
    jobs = frames.job_count(jobs, len(todo))
    asked = frames.draw(session, out.page, [times[i] for i in todo], draw, jobs, alpha)
    out.frame_hashes += hashes
    return asked


def still(
    path: Path,
    t: float,
    dest: Path,
    preset_name: str | None = None,
    force: bool = False,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
    transparent: bool = False,
) -> Outcome:
    """Write the frame at time `t`, in one locale, as a PNG of the preset's size;
    `transparent`: without its background."""
    loc = one_locale(path, locale)
    resolved, preset, out = _open(path, preset_name, variables, font_mode, loc)
    if _blocked(out.findings, force):
        return out
    with Session(preset.size) as session:
        if not _start(session, resolved, preset, out) or _blocked(out.findings, force):
            return out
        if not 0 <= t <= out.total:
            raise UsageError(f"--t {t:g} is outside the board's 0..{out.total:.2f} s")
        try:
            session.seek(t)
            dest.write_bytes(session.cutout() if transparent else session.screenshot("png"))
        except PageError as exc:
            out.findings.append(exc.finding)
            return out
        out.outputs = {"png": dest}
    return out

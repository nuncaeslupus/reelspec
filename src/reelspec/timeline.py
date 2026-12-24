"""Scene timing: Python is the source of truth for durations, overlaps and starts.

A scene's `dur` is given, or computed by its pace (`reelspec.pacing`): under `hold`, its
reading time (visible words at `defaults.pace_wpm`) plus the animation seconds the page
reports for it; under `reveal`, the later of its animation and its reveal end (from the
page's `reads()`) plus a capped hold. Non-cut transitions overlap two scenes by
min(0.5, dur/2, previous dur/2); the first scene and `cut` scenes do not overlap.
`load` hands the page a board whose every scene has its computed `dur`, so the page's
starts are these starts.
"""

import copy
import math
from dataclasses import dataclass, field
from typing import Any

from reelspec import pacing
from reelspec.actions_boil import boils_on
from reelspec.i18n import board_locale, reading_units
from reelspec.model import Finding
from reelspec.runtime import Session
from reelspec.templates import scene_kind, text_values

PACE_WPM = pacing.WPM["hold"]
TRANSITION = 0.5
PASSES = 3  # page loads with revealed durations, at most
SCENE_KEYS = ("dur", "transition", "id")


@dataclass(frozen=True)
class SceneTime:
    id: str
    start: float
    dur: float
    anim: float
    reading: float
    fixed: bool
    transition: str
    overlap: float
    pace: str = "hold"
    motion: float = 0.0  # scene seconds after which nothing moves or appears


@dataclass
class Timeline:
    scenes: list[SceneTime]
    total: float
    findings: list[Finding] = field(default_factory=list)
    page: dict[str, Any] = field(default_factory=dict)  # what the page's load() returned


def template_of(scene: dict[str, Any]) -> str:
    """The scene's template name, or `canvas`."""
    return scene_kind(scene)


def scene_words(name: str, fields: Any, locale: str = "en") -> float:
    """Reading units of the scene's text: words, or CJK characters / 2 (see `i18n`)."""
    return sum(reading_units(text, locale) for _, text in text_values(name, fields))


def compute(
    board: dict[str, Any], anims: list[float], reveals: list[pacing.Reveal] | None = None
) -> Timeline:
    """Durations, overlaps and starts for a valid board, given each scene's animation seconds
    and, from a loaded page, each scene's reveal; without `reveals` every scene is timed as
    `pace: hold` (static checks, which have no page)."""
    defaults = board.get("defaults", {})
    locale = board_locale(board)
    scenes: list[SceneTime] = []
    findings: list[Finding] = []
    quiet: list[tuple[float, float]] = []
    end = 0.0
    for i, (scene, anim) in enumerate(zip(board["scenes"], anims, strict=True)):
        pace = pacing.pace_of(board, scene) if reveals is not None else "hold"
        wpm = pacing.wpm(board, pace)
        fixed = scene.get("dur") is not None
        if pace == "reveal" and reveals is not None:
            rv = reveals[i]
            reading = rv.words / wpm * 60
            motion = max(anim, rv.end)
            need, what = motion, f"reveal end {rv.end:.1f} s"
            dur = scene["dur"] if fixed else motion + pacing.hold_s(board, rv.lines)
        else:
            name = template_of(scene)
            src = scene.get("_from")  # a canvas preset: read its template's fields
            words = (
                scene_words(src["template"], src["fields"], locale)
                if src
                else scene_words(name, scene[name], locale)
            )
            reading, motion = words / wpm * 60, anim
            need, what = reading + anim, f"reading time {reading:.1f} s"
            least = anim + pacing.least_hold_s(board, scene)
            dur = scene["dur"] if fixed else max(need, least)
        if fixed and dur < need:
            findings.append(
                Finding(
                    f"/scenes/{i}/dur",
                    "W-READING-TIME",
                    "warning",
                    f"dur {dur:g} s is shorter than {what} + animation {anim:.1f} s"
                    if pace == "hold"
                    else f"dur {dur:g} s is shorter than the {what} or animation {anim:.1f} s",
                    scene=i,
                )
            )
        kind = "cut" if i == 0 else scene.get("transition") or defaults.get("transition", "fade")
        overlap = 0.0 if kind == "cut" else min(TRANSITION, dur / 2, scenes[-1].dur / 2)
        start = max(0.0, end - overlap)
        if quiet:
            quiet[-1] = (quiet[-1][0], start)
        # W-STATIC-HOLD is for revealed scenes: under hold a still is the v0.2 timing
        still = pace == "reveal" and not boils_on(scene)
        quiet.append((start + min(motion, dur) if still else math.inf, start + dur))
        sid = scene.get("id") or f"scene{i + 1}"
        scenes.append(
            SceneTime(sid, start, dur, anim, reading, fixed, kind, overlap, pace, min(motion, dur))
        )
        end = start + dur
    findings += pacing.static_holds(quiet)
    return Timeline(scenes, end, findings)


def with_durs(board: dict[str, Any], tl: Timeline) -> dict[str, Any]:
    """A copy of `board` with each scene's computed `dur`, for the page's load()."""
    out = copy.deepcopy(board)
    for scene, st in zip(out["scenes"], tl.scenes, strict=True):
        scene["dur"] = st.dur
    return out


def load(session: Session, board: dict[str, Any]) -> Timeline:
    """Ask the page for animation times, compute the timeline, then load the page with it.
    A board with revealed scenes loads first with `hold` durations, for the page's `reads()`
    (when each block shows and how long it reads), then with the durations those reads give,
    again until the reads under the loaded durations are the ones that set them."""
    anims = session.anims(board)
    held = compute(board, anims)
    if all(pacing.pace_of(board, s) == "hold" for s in board["scenes"]):
        held.page = session.load(with_durs(board, held))
        return held
    session.load(with_durs(board, held))
    tl, used = held, None
    for _ in range(PASSES):  # templates time text from dur (window), so read until it holds
        reveals = [pacing.Reveal(r["end"], r["words"], r["lines"]) for r in session.reads()]
        if reveals == used:
            break
        used, tl = reveals, compute(board, anims, reveals)
        tl.page = session.load(with_durs(board, tl))
    return tl

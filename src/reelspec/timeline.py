"""Scene timing: Python is the source of truth for durations, overlaps and starts.

A scene's `dur` is given, or its reading time (visible words at `defaults.pace_wpm`) plus the
animation seconds the page reports for it. Non-cut transitions overlap two scenes by
min(0.5, dur/2, previous dur/2); the first scene and `cut` scenes do not overlap.
`load` hands the page a board whose every scene has its computed `dur`, so the page's
starts are these starts.
"""

import copy
from dataclasses import dataclass, field
from typing import Any

from reelspec.i18n import board_locale, reading_units
from reelspec.model import Finding
from reelspec.runtime import Session
from reelspec.templates import scene_kind, text_values

PACE_WPM = 180.0
TRANSITION = 0.5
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


def compute(board: dict[str, Any], anims: list[float]) -> Timeline:
    """Durations, overlaps and starts for a valid board, given each scene's animation seconds."""
    defaults = board.get("defaults", {})
    wpm = float(defaults.get("pace_wpm", PACE_WPM))
    locale = board_locale(board)
    scenes: list[SceneTime] = []
    findings: list[Finding] = []
    end = 0.0
    for i, (scene, anim) in enumerate(zip(board["scenes"], anims, strict=True)):
        name = template_of(scene)
        src = scene.get("_from")  # a canvas preset: read its template's fields
        words = (
            scene_words(src["template"], src["fields"], locale)
            if src
            else scene_words(name, scene[name], locale)
        )
        reading = words / wpm * 60
        fixed = scene.get("dur") is not None
        dur = scene["dur"] if fixed else reading + anim
        if fixed and dur < reading + anim:
            findings.append(
                Finding(
                    f"/scenes/{i}/dur",
                    "W-READING-TIME",
                    "warning",
                    f"dur {dur:g} s is shorter than reading time {reading:.1f} s"
                    f" + animation {anim:.1f} s",
                    scene=i,
                )
            )
        kind = "cut" if i == 0 else scene.get("transition") or defaults.get("transition", "fade")
        overlap = 0.0 if kind == "cut" else min(TRANSITION, dur / 2, scenes[-1].dur / 2)
        start = max(0.0, end - overlap)
        sid = scene.get("id") or f"scene{i + 1}"
        scenes.append(SceneTime(sid, start, dur, anim, reading, fixed, kind, overlap))
        end = start + dur
    return Timeline(scenes, end, findings)


def with_durs(board: dict[str, Any], tl: Timeline) -> dict[str, Any]:
    """A copy of `board` with each scene's computed `dur`, for the page's load()."""
    out = copy.deepcopy(board)
    for scene, st in zip(out["scenes"], tl.scenes, strict=True):
        scene["dur"] = st.dur
    return out


def load(session: Session, board: dict[str, Any]) -> Timeline:
    """Ask the page for animation times, compute the timeline, then load the page with it."""
    tl = compute(board, session.anims(board))
    tl.page = session.load(with_durs(board, tl))
    return tl

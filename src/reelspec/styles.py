"""Style variety: motion profiles, panel surfaces, the v0.3 transitions, and what a theme
sets on the board.

- `theme.motion.profile` (`soft`, `snappy`, `bouncy`, `typewriter`, `minimal`) sets the
  entrance easing and speed of every template (the page's `pr`, see `runtime/styles.js`),
  the reveal mode the page exposes as `reelspec.profile.reveal`, and the canvas timeline's
  default `ease` (below, before `theme.apply_motion` fills it in).
- `theme.surface` (`soft`, `flat`, `hard`, `glass`, `glow`, `outline`, `pop`) is how panels,
  cards and headings are drawn (`runtime/styles.css`, keyed on `data-surface`).
- `theme.transition` and `theme.background` fill `defaults.transition` and `defaults.bg`
  when the board sets none. Built-in theme backgrounds are `motion: none` (a still: GIFs
  stay small); a board's own `defaults.bg` can make them move.
"""

from dataclasses import dataclass
from typing import Any

Json = dict[str, Any]


@dataclass(frozen=True)
class Profile:
    ease: str  # canvas timeline default (an EASES name)
    reveal: str  # word, line or type: how reveal pacing shows text
    doc: str


MOTION_PROFILES: dict[str, Profile] = {
    "soft": Profile("soft", "line", "Slow sine-eased fades and drifts."),
    "snappy": Profile("out", "word", "Quick expo-out entrances, 0.6x the time."),
    "bouncy": Profile("spring", "word", "Back-out entrances that overshoot and settle."),
    "typewriter": Profile("linear", "type", "Stepped entrances; text types in."),
    "minimal": Profile("out", "line", "Short, plain fades at half the time."),
}
SURFACES = ["soft", "flat", "hard", "glass", "glow", "outline", "pop"]
NEW_TRANSITIONS = ["push", "iris", "blinds", "flip", "zoom-blur", "pixelate"]


def apply_style(board: Json) -> None:
    """Fill `defaults.transition`, `defaults.bg` and `motion.ease` from the resolved theme.
    Changes `board` in place (resolve's own copy)."""
    theme = board.get("theme") or {}
    fills = {"transition": theme.get("transition"), "bg": theme.get("background")}
    for key, value in fills.items():
        if value is not None and key not in board.get("defaults", {}):
            board.setdefault("defaults", {})[key] = value
    motion = theme.get("motion", {})
    if "profile" in motion and "ease" not in motion:
        theme["motion"] = {**motion, "ease": MOTION_PROFILES[motion["profile"]].ease}

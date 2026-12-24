"""Reading pace (spec §5, v0.3 "Pacing"): how long a scene holds its text.

- `hold` (v0.2): a scene lasts its animation plus the reading time of every text field at
  `pace_wpm` (default 180), and at least `defaults.hold` s, if set, after its animation.
- `reveal` (default): the page shows each `data-read` block (template titles, captions,
  items, bubbles; canvas `text` elements) unit by unit at `pace_wpm` (default 220) from
  when the block first shows, one block after another (`runtime/reveal.js`). The scene lasts
  until its animation and its reveal have ended, then holds `defaults.hold` s plus
  `LINE_S` a line of its longest block, at most `HOLD_CAP_S`. Text an animation types (a
  terminal, a chat message, a `type` or `typewriter` action) is read as it animates.
- `W-STATIC-HOLD`: a span longer than `STATIC_MAX_S` in which nothing moves and nothing is
  revealed: from a revealed scene's last motion to the next scene's start (or the board's
  end). Scenes under `hold` keep v0.2's timing and findings.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # reelspec.model imports the schema, which imports this module
    from reelspec.model import Finding

PACES = ["reveal", "hold"]
REVEALS = ["words", "lines", "type"]
WPM = {"hold": 180.0, "reveal": 220.0}
HOLD_S = 1.0
LINE_S = 0.15
HOLD_CAP_S = 2.0
STATIC_MAX_S = 2.5

DEFAULTS_SCHEMA: dict[str, Any] = {
    "pace": {"enum": PACES, "default": "reveal", "description": "reveal: text shows as read."},
    "reveal": {"enum": REVEALS, "default": "words"},
    "hold": {"type": "number", "minimum": 0, "default": HOLD_S},
}
SCENE_SCHEMA: dict[str, Any] = {"pace": DEFAULTS_SCHEMA["pace"]}


@dataclass(frozen=True)
class Reveal:
    """A scene's reveal, as the page's `reads()` reports it: when its last unit shows (scene
    seconds), its words, and the lines of its longest block."""

    end: float = 0.0
    words: int = 0
    lines: int = 0


def pace_of(board: dict[str, Any], scene: dict[str, Any]) -> str:
    pace: str = scene.get("pace") or board.get("defaults", {}).get("pace", "reveal")
    return pace


def wpm(board: dict[str, Any], pace: str) -> float:
    return float(board.get("defaults", {}).get("pace_wpm", WPM[pace]))


def least_hold_s(board: dict[str, Any], scene: dict[str, Any]) -> float:
    """Seconds a `pace: hold` scene holds after its animation at least: `defaults.hold`, if set."""
    hold = board.get("defaults", {}).get("hold", 0.0)
    return float(hold) if pace_of(board, scene) == "hold" else 0.0


def hold_s(board: dict[str, Any], lines: int) -> float:
    """Seconds a revealed scene holds after its last word."""
    base = float(board.get("defaults", {}).get("hold", HOLD_S))
    return min(HOLD_CAP_S, base + LINE_S * lines)


def static_holds(quiet: list[tuple[float, float]]) -> list["Finding"]:
    """W-STATIC-HOLD for each scene i whose (last motion, next start) span is too long
    (`since` is inf for a scene that is not checked). A scene that is meant to stand still, as
    a graphic over footage, says `pace: hold`."""
    from reelspec.model import Finding

    out = []
    for i, (since, until) in enumerate(quiet):
        if until - since > STATIC_MAX_S:
            msg = (
                f"nothing moves or appears for {until - since:.1f} s from {since:.1f} s;"
                f" keep still spans under {STATIC_MAX_S:g} s (a shorter dur), or set `pace: hold`"
                " on a scene that is meant to stand still, such as a graphic over footage"
            )
            out.append(Finding(f"/scenes/{i}", "W-STATIC-HOLD", "warning", msg, scene=i))
    return out

"""Motion checks (R19): motion too fast to follow.

- `W-MOTION-FAST` (browser): a cursor `move` or `swipe`, or a camera `zoom-to`, `pan`,
  `follow` or `turn`, travels faster than `MAX_WIDTHS_PER_S` frame widths a second on screen (its
  start-to-end travel over its dur, from the page's `motion()`; a zoom counts the half
  frame width per e-fold of scale), or a cursor `move` lasts under `MIN_MOVE_S`.
- `W-MOTION-CUTS` (static): more than `MAX_CUTS_PER_S` scene changes a second in some
  `CUT_WINDOW_S` window, i.e. more than 3 scene starts (after the first scene) less than
  3 s apart. Every scene change counts, whatever its transition.
"""

import math
from typing import Any

from reelspec.model import Finding
from reelspec.timeline import Timeline

MAX_WIDTHS_PER_S = 1.5
MIN_MOVE_S = 0.25
MAX_CUTS_PER_S = 1.0
CUT_WINDOW_S = 3.0
EPS = 1e-9


def _warn(pointer: str, code: str, message: str) -> Finding:
    parts = pointer.split("/")
    scene = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
    return Finding(pointer, code, "warning", message, scene=scene)


def fast_checks(moves: list[dict[str, Any]], width: float) -> list[Finding]:
    """W-MOTION-FAST from the page's motion() rows {pointer, action, cursor, dur, px}."""
    out: list[Finding] = []
    for m in moves:
        dur, who = float(m["dur"]), "cursor" if m["cursor"] else "camera"
        speed = m["px"] / width / dur if dur > EPS else math.inf if m["px"] > EPS else 0.0
        if speed > MAX_WIDTHS_PER_S + EPS:
            msg = f"{who} {m['action']} travels {speed:.2f} frame widths/s"
            out.append(_warn(m["pointer"], "W-MOTION-FAST", f"{msg}; keep it under 1.5"))
        elif m["cursor"] and m["action"] == "move" and dur < MIN_MOVE_S - EPS:
            msg = f"cursor move lasts {dur:g} s; give it at least {MIN_MOVE_S:g} s"
            out.append(_warn(m["pointer"], "W-MOTION-FAST", msg))
    return out


def too_many_cuts(cuts: list[float]) -> int | None:
    """Index of the first cut that ends a window holding too many cuts, else None."""
    most = round(MAX_CUTS_PER_S * CUT_WINDOW_S)
    for k in range(most, len(cuts)):
        if cuts[k] - cuts[k - most] < CUT_WINDOW_S - EPS:
            return k
    return None


def cut_checks(tl: Timeline) -> list[Finding]:
    """W-MOTION-CUTS on the scene whose start makes a window too busy (once a board)."""
    k = too_many_cuts([sc.start for sc in tl.scenes[1:]])
    if k is None:
        return []
    msg = f"more than {MAX_CUTS_PER_S:g} scene change a second within {CUT_WINDOW_S:g} s"
    return [_warn(f"/scenes/{k + 1}", "W-MOTION-CUTS", f"{msg}; lengthen or merge scenes")]

"""`style: auto`: a seeded pick of theme, background, transition and template layouts.

The seed is `--seed N` (set for the run with `seeded`), else a hash of the board title, so
one board always gets the same look and two boards seldom share one. A part the board sets
itself (`theme`, `defaults.bg`, `defaults.transition`, a scene's `layout`) is kept. Under a
brand kit only the `bg`, `transition` and `layout` its `allow` names are picked. The pick
is reported as one `I-STYLE` info finding (`check --info`).
"""

import hashlib
import random
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from reelspec.backgrounds import BACKGROUNDS
from reelspec.canvas import registry_names
from reelspec.layouts import LAYOUTS
from reelspec.model import Finding
from reelspec.styles import LATER_TRANSITIONS
from reelspec.templates import TEMPLATES, TRANSITIONS, scene_kind

Json = dict[str, Any]
_SEED: ContextVar[int | None] = ContextVar("reelspec_style_seed", default=None)
# `image` and `video` need a file, `solid` is the plain look auto is meant to avoid; `cut` too
BG_TYPES = [name for name in BACKGROUNDS if name not in ("image", "video", "solid")]
# Later ones stay out: they would change what a seed picks in the videos already made.
AUTO_TRANSITIONS = [n for n in TRANSITIONS if n not in ("cut", *LATER_TRANSITIONS)]


@dataclass(frozen=True)
class Pick:
    seed: int
    theme: str
    bg: str
    transition: str
    layouts: dict[str, str]

    def describe(self) -> str:
        layouts = ", ".join(f"{t}={v}" for t, v in self.layouts.items()) or "-"
        return (
            f"style auto (seed {self.seed}): theme {self.theme}, bg {self.bg}, "
            f"transition {self.transition}, layouts {layouts}"
        )


@contextmanager
def seeded(seed: int | None) -> Iterator[None]:
    """`--seed`: boards resolved inside use `seed` (None: each board's title hash)."""
    token = _SEED.set(seed)
    try:
        yield
    finally:
        _SEED.reset(token)


def seed_of(board: Json) -> int | None:
    """The seed `style: auto` uses for `board` now (`--seed`, else its title hash); None
    when the board does not say `style: auto`."""
    if board.get("style") != "auto":
        return None
    seed = _SEED.get()
    return title_seed(str(board.get("title", ""))) if seed is None else seed


def title_seed(title: str) -> int:
    return int(hashlib.sha256(title.encode()).hexdigest()[:8], 16)


def pick(seed: int, templates: Iterable[str]) -> Pick:
    """The look for `seed`; `templates` are those whose layout is picked (one per name)."""
    rng = random.Random(seed)
    theme = rng.choice(sorted(registry_names()["theme"]))
    bg = rng.choice(BG_TYPES)
    transition = rng.choice(AUTO_TRANSITIONS)
    names = sorted({t for t in templates if t in LAYOUTS})
    return Pick(seed, theme, bg, transition, {t: rng.choice(LAYOUTS[t]) for t in names})


def _within(chosen: Pick, allow: tuple[str, ...]) -> Pick:
    """`chosen` under a brand: its theme kept, and only what `allow` names picked ("-")."""
    return Pick(
        chosen.seed,
        "brand",
        chosen.bg if "bg" in allow else "-",
        chosen.transition if "transition" in allow else "-",
        chosen.layouts if "layout" in allow else {},
    )


def apply_auto(board: Json, allow: tuple[str, ...] | None = None) -> list[Finding]:
    """Fill the picked look into `board` (resolve's own copy) when it says `style: auto`;
    under a brand kit (`allow` given, see `brand`) only the parts it allows."""
    seed = seed_of(board)
    if seed is None:
        return []
    scenes = [s for s in board["scenes"] if scene_kind(s) in TEMPLATES]
    chosen = pick(seed, [scene_kind(s) for s in scenes])
    if allow is not None:
        chosen = _within(chosen, allow)
    board.setdefault("theme", chosen.theme)
    defaults = board.setdefault("defaults", {})
    if chosen.transition != "-":
        defaults.setdefault("transition", chosen.transition)
    if chosen.bg != "-":
        defaults.setdefault("bg", {"type": chosen.bg, "seed": seed % 1000, "motion": "none"})
    for scene in scenes:
        name = scene_kind(scene)
        if name in chosen.layouts and isinstance(scene[name], dict):
            scene[name].setdefault("layout", chosen.layouts[name])
    return [Finding("/style", "I-STYLE", "info", chosen.describe())]

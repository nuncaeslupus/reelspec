"""How big and how fast things really are: people, vehicles and animals side by side.

`at: {above: road, size: real}` gives an element the box of its true size: `metre` px of the canvas
to a metre (`metre` of the canvas; 0.14 of its height without it), and `size: 1.5x` half as much
again, for one that is nearer. `W-SCALE` names what stands on the same ground as another and is out
of proportion with it. A `walk` with no `dur` lasts as long as its way takes at the pace of its
`gait`, and `W-PACE` names one that is given much less than that.
"""

import math
from collections.abc import Iterable, Sequence, Set
from pathlib import Path
from typing import Any

import yaml

from reelspec.actions_inplace import set_props
from reelspec.templates import Json
from reelspec.textures import BASES

REAL: Json = yaml.safe_load((Path(__file__).parent / "assets" / "real.yaml").read_text())
METRE = 0.14  # of the canvas's height, when it says no `metre`
SIZE = r"^(real|(?=.*[1-9])\d+(\.\d+)?x)$"  # a `size` in words
SEATED = 127 * 0.8  # px of a vehicle's drawing to a metre of who rides it (person.js `rider`)
GROUND = 0.1  # of the canvas's height: how far apart two may stand and be as near
BEHIND = 0.25  # the same, for one that is farther and yet drawn larger: that is never so
OUT = 1.7  # times too large or too small, next to another, to be told
SMALL = 1.0  # m: what is smaller may be drawn larger, or nobody would see it
RUSHED = 1.8  # times its natural pace, to be told
PACE = {"walk": 1.25, "run": 3.4, "sneak": 0.6}  # m/s
_Stands = tuple[int, Json, float, float]  # index, element, its foot, px to a metre


def metres(el: Json) -> tuple[float, float] | None:
    """The box of a person, a vehicle or an animal, in metres; None for anything else."""
    from reelspec.elements_vehicles import KINDS, view_of

    kind = el.get("kind")
    if not isinstance(kind, str | None):  # said by the schema, which reads it later
        return None
    if el.get("type") == "person" and "src" not in el:
        w, h = REAL["person"]
        return w, h
    if el.get("type") == "animal" and kind in REAL["animal"]:
        w, h = REAL["animal"][kind]
        return w, h
    if el.get("type") == "vehicle" and kind in KINDS:
        wide, high = view_of(el)
        long = wide / SEATED if "rider" in el and "seat" in KINDS[kind] else REAL["vehicle"][kind]
        return long, long * high / wide
    return None


def boxed(el: Json, said: str, canvas: Json, high: float) -> tuple[float, float] | None:
    """The [w, h] in px of a `size` in words."""
    real, metre = metres(el), canvas.get("metre")
    if real is None:
        return None
    each = metre if isinstance(metre, int | float) and metre > 0 else METRE * high
    each *= 1 if said == "real" else float(said[:-1])
    return real[0] * each, real[1] * each


def _per_metre(el: Json, w: float, h: float) -> float:
    """px to a metre, as an element is drawn in a box."""
    real = metres(el)
    return min(w / real[0], h / real[1]) if real else 0


def _name(el: Json) -> str:
    return str(el.get("id") or el.get("kind") or el["type"])


def _near(a: _Stands, b: _Stands, high: float) -> bool:
    """Whether two must be in proportion: on the same ground, or the farther one drawn larger."""
    far, close = sorted((a, b), key=lambda o: o[2])
    apart = (close[2] - far[2]) / high
    return apart <= GROUND or (apart <= BEHIND and far[3] > close[3])


def out_of_scale(
    elements: list[Any], high: float, grows: Set[str] = frozenset()
) -> list[tuple[int, str]]:
    """(index, what to say) of each that is out of proportion with who stands beside it.

    `grows`: the ids of those that change size, so theirs may be so for a moment."""
    on: list[_Stands] = []
    for i, el in enumerate(elements):
        at = el.get("at")
        if el.get("type") not in ("person", "vehicle", "animal") or "_held" in el or "in" in el:
            continue
        if not isinstance(at, list) or len(at) != 4 or el.get("fly") or el.get("id") in grows:
            continue
        if any(isinstance(v, bool) or not isinstance(v, int | float) for v in at):
            continue
        real = metres(el)
        walks = el["type"] == "person" or el["kind"] in REAL["ground"]
        if real and walks and max(real) >= SMALL and min(at[2:]) > 0:
            on.append((i, el, at[1] + at[3], _per_metre(el, at[2], at[3])))
    out = []
    # by who is a person first: everybody knows how big one is
    for n, (i, el, foot, each) in enumerate(on):
        by = [o for k, o in enumerate(on) if k != n and _near(o, (i, el, foot, each), high)]
        by = [o for o in by if (o[1]["type"] == "person", -o[0]) > (el["type"] == "person", -i)]
        if not by:
            continue
        _, other, _, theirs = max(by, key=lambda o: (o[1]["type"] == "person", -o[0]))
        if 1 / OUT <= each / theirs <= OUT:
            continue
        w, h = (round(v * theirs) for v in metres(el) or (0, 0))
        size = (
            f"{theirs / each:.1f} times larger"
            if each < theirs
            else (f"{each / theirs:.1f} times smaller")
        )
        out.append(
            (
                i,
                f"beside {_name(other)}, {_name(el)} would really be {size}: [{w}, {h}];"
                " `size: real` in `at` gives each its own, or stand them farther apart",
            )
        )
    return out


def pace(gait: Any) -> float:
    """How fast an adult goes in a way of walking, in m/s."""
    if isinstance(gait, str):
        gait = BASES["gait"].get(gait, gait)
    if isinstance(gait, str):
        return PACE.get(gait, PACE["walk"])
    of = BASES["gait"].get(gait.get("kind"), {}) | gait
    n = of.get("energy", 0.5)
    fast = 0.5 + 1.5 * n + 3 * max(0.0, n - 0.7)
    for key, less in (("bent", 0.35), ("weight", 0.25), ("limp", 0.35), ("stiff", 0.2)):
        fast *= 1 - less * of.get(key, 0)
    return float(fast)


def _numbers(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(v, int | float) and not isinstance(v, bool) for v in value
    )


class Places:
    """Where each element of a canvas is, as its timeline is read in order: the box it has and
    how far it walked from it, or None once that can't be told in numbers."""

    def __init__(self, elements: Iterable[Json], wide: float) -> None:
        self.wide = wide
        self.at: dict[str, tuple[float, float, float, float] | None] = {}
        self.gone: dict[str, tuple[float, float]] = {}
        for el in elements:
            if isinstance(name := el.get("id"), str):
                size = [200, 240] if el.get("type") == "person" else []
                self._put(name, el.get("at"), size)

    def _put(self, name: str, at: Any, size: Sequence[float]) -> None:
        full = [*at[:2], *(at[2:] or size)] if _numbers(at) else []
        self.at[name] = (full[0], full[1], full[2], full[3]) if len(full) == 4 else None

    def box(self, name: Any) -> tuple[float, float, float, float] | None:
        """Where it is by now."""
        if not isinstance(name, str) or not (at := self.at.get(name)):
            return None
        dx, dy = self.gone.get(name, (0, 0))
        return at[0] + dx, at[1] + dy, at[2], at[3]

    def spot(self, to: Any, name: str) -> tuple[float, float] | None:
        """Where a `walk` says it starts or ends, as the page has it (person.js `place`)."""
        if (me := self.box(name)) is None:
            return None
        x, y, w, _ = me
        if to in ("left", "right"):
            return (-w * 1.1 if to == "left" else self.wide + w * 0.1), y
        if isinstance(to, list):
            return (to[0], to[1]) if _numbers(to) and len(to) > 1 else None
        if (other := self.box(to)) is None:
            return None
        middle = other[0] + other[2] / 2
        side = -1 if x + w / 2 < middle else 1  # the near side of it
        return middle + side * (other[2] + w) / 2 * 0.9 - w / 2, y

    def walk(self, entry: Json, name: str) -> float | None:
        """How far a `walk` goes, in px; it is there from now on."""
        me = self.box(name)
        here = me and me[:2]
        end = self.spot(entry["to"], name) if "to" in entry else here
        if end and "to" not in entry and "by" in entry:
            end = end[0] + entry["by"][0], end[1] + entry["by"][1]
        start = self.spot(entry["from"], name) if "from" in entry else here
        if end is None or me is None:
            self.at[name] = None
            return None
        dx, dy = self.gone.get(name, (0, 0))
        self.gone[name] = dx + end[0] - me[0], dy + end[1] - me[1]
        return math.dist(start, end) if start else None

    def read(self, entry: Json) -> None:
        """What an entry that is not a `walk` does to where its targets are."""
        does, named = entry.get("action"), entry.get("target")
        to = set_props(entry) if does == "set" else entry.get("to")
        for name in named if isinstance(named, list) else [named]:
            if not isinstance(name, str) or not (at := self.at.get(name)):
                continue
            by = entry.get("by")
            if does in ("move", "along"):
                self.at[name] = None
            elif does == "jump" and isinstance(by, list) and _numbers(by):
                dx, dy = self.gone.get(name, (0, 0))
                self.gone[name] = dx + by[0], dy + by[1]
            elif does in ("animate", "set") and isinstance(to, dict) and "at" in to:
                self._put(name, to["at"], list(at[2:]))
                self.gone.pop(name, None)  # it goes to that place, wherever it had walked


def natural(way: float, el: Json, gait: Any) -> float | None:
    """The seconds a `walk` of so many px takes at its natural pace."""
    from reelspec.figures import said_of

    at = el["at"]
    w, h = at[2:] if len(at) == 4 else (200, 240)
    small = 1 - 0.42 * said_of(el["figure"])["young"] if "figure" in el else 1
    each = _per_metre({"type": "person"}, w, h)
    return way / each / (pace(gait) * math.sqrt(small)) if each > 0 else None

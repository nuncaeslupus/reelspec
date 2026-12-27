"""How big and how fast things really are: people, vehicles and animals side by side.

`at: {above: road, size: real}` gives an element the box of its true size: `metre` px of the canvas
to a metre (`metre` of the canvas; 0.14 of its height without it), and `size: 1.5x` half as much
again, for one that is nearer. `W-SCALE` names what stands on the same ground as another and is out
of proportion with it. A `walk` with no `dur` lasts as long as its way takes at the pace of its
`gait`, and `W-PACE` names one that is given much less than that.
"""

import math
from pathlib import Path
from typing import Any

import yaml

from reelspec.templates import Json
from reelspec.textures import BASES

REAL: Json = yaml.safe_load((Path(__file__).parent / "assets" / "real.yaml").read_text())
METRE = 0.14  # of the canvas's height, when it says no `metre`
SIZE = r"^(real|\d+(\.\d+)?x)$"  # a `size` in words
SEATED = 127 * 0.8  # px of a vehicle's drawing to a metre of who rides it (person.js `rider`)
GROUND = 0.1  # of the canvas's height: how far apart two may stand and be as near
OUT = 1.7  # times too large or too small, next to another, to be told
SMALL = 1.0  # m: what is smaller may be drawn larger, or nobody would see it
RUSHED = 1.8  # times its natural pace, to be told
PACE = {"walk": 1.25, "run": 3.4, "sneak": 0.6}  # m/s
AFOOT: tuple[str, ...] = (
    "dog",
    "horse",
    "donkey",
    "zebra",
    "cow",
    "pig",
    "sheep",
    "goat",
    "deer",
    "camel",
)
AFOOT = (*AFOOT, "giraffe", "elephant", "lion", "tiger", "bear", "wolf", "fox")
ON_WHEELS: tuple[str, ...] = (
    "car",
    "hatchback",
    "suv",
    "sports-car",
    "taxi",
    "police-car",
    "van",
    "ambulance",
)
ON_WHEELS = (*ON_WHEELS, "bus", "truck", "fire-truck", "tractor", "motorbike", "scooter", "bicycle")


def metres(el: Json) -> tuple[float, float] | None:
    """The box of a person, a vehicle or an animal, in metres; None for anything else."""
    from reelspec.elements_vehicles import KINDS, view_of

    kind = el.get("kind")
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


def out_of_scale(elements: list[Any], high: float) -> list[tuple[int, str]]:
    """(index, what to say) of each that is out of proportion with who stands beside it."""
    on: list[tuple[int, Json, float, float]] = []
    for i, el in enumerate(elements):
        at = el.get("at")
        if el.get("type") not in ("person", "vehicle", "animal") or "_held" in el or "in" in el:
            continue
        if not isinstance(at, list) or len(at) != 4 or el.get("fly"):
            continue
        if any(isinstance(v, bool) or not isinstance(v, int | float) for v in at):
            continue
        real = metres(el)
        walks = el["type"] == "person" or el["kind"] in (*AFOOT, *ON_WHEELS)
        if real and walks and max(real) >= SMALL and min(at[2:]) > 0:
            on.append((i, el, at[1] + at[3], _per_metre(el, at[2], at[3])))
    out = []
    # by who is a person first: everybody knows how big one is
    for n, (i, el, foot, each) in enumerate(on):
        by = [o for k, o in enumerate(on) if k != n and abs(o[2] - foot) <= GROUND * high]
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


def natural(entry: Json, el: Json, gait: Any, wide: float) -> float | None:
    """The seconds a `walk` takes at its natural pace; None when its way is not in numbers."""
    from reelspec.figures import said_of

    at = el.get("at")
    if not isinstance(at, list) or any(not isinstance(v, int | float) for v in at):
        return None
    x, y, w, h = at if len(at) == 4 else (*at, 200, 240)
    ends = {"left": -w * 1.1, "right": wide + w * 0.1}

    def spot(value: Any) -> tuple[float, float] | None:
        if isinstance(value, str) and value in ends:
            return ends[value], y
        if isinstance(value, list) and all(isinstance(v, int | float) for v in value):
            return value[0], value[1]
        return None

    start = spot(entry["from"]) if "from" in entry else (x, y)
    end = spot(entry["to"]) if "to" in entry else (x, y)
    if start is None or end is None:
        return None
    by = entry.get("by", [0, 0])
    way = math.hypot(end[0] + by[0] - start[0], end[1] + by[1] - start[1])
    small = 1 - 0.42 * said_of(el["figure"])["young"] if "figure" in el else 1
    each = _per_metre({"type": "person"}, w, h)
    return way / each / (pace(gait) * math.sqrt(small)) if each > 0 else None

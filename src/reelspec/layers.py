"""Who is drawn over whom on a canvas: what stands on the ground is in front of what stands
farther up the picture, whatever the order of the list, and a boat goes into its sea.

`resolve_layers` puts `_layers` in a canvas whose list is not in that order: [moment, the places
in the list from the one at the back to the one in front], for each moment it changes. The page
only puts them so (canvas.js). `layers: listed` on the canvas keeps the list as it is."""

from collections.abc import Iterator
from itertools import combinations
from typing import Any

from reelspec.actions import ACTIONS
from reelspec.real import Places
from reelspec.templates import Json

SAME = 0.012  # of the canvas's height: feet as near as this stand on one line, so the list says
ON = 0.45  # the upper part of a solid's box, its top face: who rests there is on it, not behind it
SINKS = 0.08  # of the canvas's height: a boat this much over the water is let down on it
IN_THE_AIR = {"bird", "eagle", "butterfly", "bee", "fish", "shark", "dolphin", "whale"}
WATER = ("sea", "storm", "lake")  # the kinds of `relief` that carry boats
Box = tuple[float, float, float, float]


def _free(el: Json) -> bool:
    """It has a place of its own on the canvas, and goes with the camera as the rest."""
    return not any(k in el for k in ("in", "_held", "depth", "fixed", "target"))


def _stands(el: Json) -> bool:
    kind = el.get("kind")
    if not _free(el) or el.get("fly"):
        return False
    if el["type"] == "vehicle":
        return bool(el["_of"]["wheels"])
    if el["type"] == "animal":
        return kind not in IN_THE_AIR
    return el["type"] == "person" or (el["type"] == "solid" and el.get("stands") is True)


def _seas(elements: list[Json], high: float) -> None:
    """`_afloat` of each boat in or just over a water `relief`, and `_sea` of that."""
    for boat in elements:
        if boat["type"] != "vehicle" or not boat["_of"].get("float") or not _free(boat):
            continue
        if not (at := _box(boat)):
            continue
        for n, sea in enumerate(elements):
            if sea["type"] != "relief" or sea.get("kind") not in WATER or not _free(sea):
                continue
            if not (of := _box(sea)):
                continue
            top, foot = of[1] + of[3] * sea["_of"]["horizon"], at[1] + at[3]
            across = at[0] < of[0] + of[2] and of[0] < at[0] + at[2]
            moves = of[0] <= 0  # a sea as wide as the picture: it may come from outside
            if top - SINKS * high <= foot <= of[1] + of[3] and (across or moves):
                boat["_afloat"] = sea["_sea"] = n


def _box(el: Json) -> Box | None:
    at = el.get("at")
    if not isinstance(at, list) or not all(isinstance(v, int | float) for v in at):
        return None
    if len(at) == 2 and el["type"] == "person":
        at = [*at, 200, 240]
    return (at[0], at[1], at[2], at[3]) if len(at) == 4 else None


class _Feet:
    """How far down each thing stands, at any moment."""

    def __init__(self, elements: list[Json], who: list[int], canvas: Json, size: Any) -> None:
        self.names = {elements[i].get("id", f"#{i}"): i for i in who}
        self.elements = elements
        named = [el if "id" in el else {**el, "id": f"#{i}"} for i, el in enumerate(elements)]
        self.places = Places(named, size[0])
        self.near = SAME * size[1]
        self.ways: dict[int, list[tuple[float, float, float, float]]] = {
            i: [(0, 0, self._foot(name), self._foot(name))] for name, i in self.names.items()
        }
        line = canvas.get("timeline", [])
        for entry in sorted(line, key=lambda e: float(e.get("at", 0))):
            self._read(entry)

    def _foot(self, name: str) -> float:
        """Its lower edge, or a little nearer than what it stands on."""
        x, y, w, h = self.places.box(name) or (0.0, 0.0, 0.0, 0.0)
        foot = y + h
        for other in self.names:
            if other == name or not (box := self.places.box(other)):
                continue
            flat = self.elements[self.names[other]]["type"] == "solid"
            low = ON * box[3] if flat else self.near / 2
            if -self.near / 2 <= foot - box[1] <= low and box[0] < x + w / 2 < box[0] + box[2]:
                return float(box[1] + box[3] + 2 * self.near)
        return foot

    def _read(self, entry: Json) -> None:
        named = entry.get("target")
        names = [str(n) for n in (named if isinstance(named, list) else [named])]
        names = [n for n in names if n in self.names]
        starts = {n: self.ways[self.names[n]][-1][3] for n in names}
        if entry.get("action") == "walk":
            for n in names:
                if "from" in entry and (spot := self.places.spot(entry["from"], n)):
                    starts[n] += spot[1] - (self.places.box(n) or (0, spot[1]))[1]
                self.places.walk(entry, n)
        else:
            self.places.read(entry)
        action = ACTIONS.get(str(entry.get("action")))
        start = float(entry.get("at", 0))
        end = start + float(entry.get("dur", action.dur if action else 0) or 0)
        for n in names:
            if self.places.box(n):
                foot = self._foot(n)
                if foot != starts[n] or foot != self.ways[self.names[n]][-1][3]:
                    self.ways[self.names[n]].append((start, end, starts[n], foot))

    def at(self, i: int, t: float) -> float:
        start, end, a, b = next(w for w in reversed(self.ways[i]) if w[0] <= t)
        return float(b if t >= end else a + (b - a) * (t - start) / (end - start))

    def moments(self) -> list[float]:
        """When an order may change: as a way starts or ends, and as two are level."""
        ends = sorted({t for ways in self.ways.values() for w in ways for t in w[:2]})
        out = set(ends)
        for a, b in zip(ends, ends[1:], strict=False):
            for i, j in combinations(self.ways, 2):
                early = self.at(i, a + 1e-6) - self.at(j, a + 1e-6)
                late = self.at(i, b - 1e-6) - self.at(j, b - 1e-6)
                for level in (-self.near, self.near):
                    if (early - level) * (late - level) < 0:
                        out.add(a + (b - a) * (early - level) / (early - late) + 1e-3)
        return sorted(out)


def _order(elements: list[Json], feet: _Feet, kinds: dict[int, int], t: float) -> list[int]:
    """The places in the list from back to front."""
    held: dict[int, list[int]] = {}
    ids = {el["id"]: i for i, el in enumerate(elements) if "id" in el}
    for i, el in enumerate(elements):
        if "_held" in el and (by := ids.get(el["_held"]["by"])) in kinds:
            held.setdefault(by, []).append(i)
    gone = {i for some in held.values() for i in some}
    slots = [i for i in range(len(elements)) if i not in gone]
    for i in [i for i in slots if "_afloat" in elements[i]]:  # a boat before its sea: after it
        sea = elements[i]["_afloat"]
        if slots.index(i) < slots.index(sea):
            slots.remove(i)
            slots.insert(slots.index(sea) + 1, i)
    for kind in set(kinds.values()):
        mine: list[int] = []
        for i in [i for i in slots if kinds.get(i) == kind]:
            k = len(mine)
            while k and feet.at(mine[k - 1], t) > feet.at(i, t) + feet.near:
                k -= 1
            mine.insert(k, i)
        rest = iter(mine)
        slots = [next(rest) if kinds.get(i) == kind else i for i in slots]
    return [j for i in slots for j in sorted([i, *held.get(i, [])])]


def _changes(elements: list[Json], canvas: Json, size: Any) -> Iterator[list[Any]]:
    kinds = {i: el["_afloat"] for i, el in enumerate(elements) if "_afloat" in el}
    kinds |= {i: -1 for i, el in enumerate(elements) if i not in kinds and _stands(el)}
    kinds = {i: kind for i, kind in kinds.items() if _box(elements[i])}
    if not kinds:
        return
    feet = _Feet(elements, list(kinds), canvas, size)
    last = list(range(len(elements)))
    for t in feet.moments():
        if (order := _order(elements, feet, kinds, t)) != last:
            yield [round(t, 3), order]
            last = order


def resolve_layers(canvas: Json, size: Any) -> None:
    """Called once every element has its `_of`."""
    elements = canvas["elements"]
    _seas(elements, size[1])
    if canvas.get("layers") != "listed" and (changes := list(_changes(elements, canvas, size))):
        canvas["_layers"] = changes

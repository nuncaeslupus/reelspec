"""Who is drawn over whom on a canvas: what stands on the ground is in front of what stands
farther up the picture, whatever the order of the list, and a boat goes into its sea.

`resolve_layers` puts `_layers` in a canvas whose list is not in that order: [moment, the places
in the list from the one at the back to the one in front], for each moment it changes. The page
only puts them so (canvas.js). `layers: listed` on the canvas keeps the list as it is.

Only two that meet somewhere are put in order, and never across a drawing that stays between them
in the list and meets the one that would move: who sits behind a table is still behind it."""

import math
from collections.abc import Iterator
from itertools import pairwise
from typing import Any

from reelspec import timing
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.real import Places
from reelspec.templates import Json

SAME = 0.012  # of the canvas's height: feet as near as this stand on one line, so the list says
ON = 0.45  # the upper part of a solid's box, its top face: who rests there is on it, not behind it
SINKS = 0.08  # of the canvas's height: a boat this much over the water is let down on it
IN_THE_AIR = {"bird", "eagle", "butterfly", "bee", "fish", "shark", "dolphin", "whale"}
WATER = ("sea", "storm", "lake")  # the kinds of `relief` that carry boats
Box = tuple[float, float, float, float]
PASSES = 2000  # of a `repeat`, at most
LONG = 120  # seconds a scene with no `dur` may go on after its moves
WORK = 1_500_000  # pairs looked at in all, at most: a crowd is put in order only now and then
# what lies over a picture without standing in it: who goes behind it is not hidden by it
OVER = ("text", "balloon", "light", "weather", "particles")


def _free(el: Json, within: set[str]) -> bool:
    """It has a place of its own on the canvas, and goes with the camera as the rest."""
    apart = ("in", "_held", "depth", "fixed", "target")
    return not any(k in el for k in apart) and el.get("id") not in within


def _stands(el: Json) -> bool:
    if el.get("fly"):
        return False
    if el["type"] == "vehicle":
        return bool(el["_of"]["wheels"])
    if el["type"] == "animal":
        return el.get("kind") not in IN_THE_AIR
    return el["type"] == "person" or (el["type"] == "solid" and el.get("stands") is True)


def _box(el: Json) -> Box | None:
    at = el.get("at")
    if not isinstance(at, list) or not all(isinstance(v, int | float) for v in at):
        return None
    if len(at) == 2 and (size := ELEMENTS[el["type"]].size):
        at = [*at, *size]
    return (at[0], at[1], at[2], at[3]) if len(at) == 4 else None


def _meet(a: Box | None, b: Box | None) -> bool:
    """Whether two boxes share any of the picture; one whose place is not known may."""
    if a is None or b is None:
        return True
    across = a[0] < b[0] + b[2] and b[0] < a[0] + a[2]
    return across and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _both(a: Box, b: Box) -> Box:
    x, y = min(a[0], b[0]), min(a[1], b[1])
    return x, y, max(a[0] + a[2], b[0] + b[2]) - x, max(a[1] + a[3], b[1] + b[3]) - y


class _Ways:
    """Where each element goes, and how far down it stands at any moment."""

    def __init__(
        self, elements: list[Json], stand: set[int], canvas: Json, size: Any, ends: float
    ) -> None:
        self.elements, self.stand, self.near = elements, stand, SAME * size[1]
        self.ends = ends
        self.names = {str(el["id"]): i for i, el in enumerate(elements) if "id" in el}
        placed = [
            {"type": el["type"], "id": el.get("id", f"#{i}"), "at": [*(_box(el) or [])]}
            for i, el in enumerate(elements)
        ]
        self.places = Places(placed, size[0])
        self.rests: dict[int, list[Box]] = {}  # each place it stops at
        self.swept: dict[int, Box | None] = {}  # all of the picture it goes over
        self.ways: dict[int, list[tuple[float, float, float, float]]] = {}
        for i, el in enumerate(elements):
            self.swept[i] = box = self.places.box(el.get("id", f"#{i}"))
            self.rests[i] = [box] if box else []
        for i in stand:
            foot = self._foot(i)
            self.ways[i] = [(0, 0, foot, foot)]
        self._read(canvas.get("timeline", []))

    def _foot(self, i: int) -> float:
        """Its lower edge, or a little nearer than what it stands on."""
        x, y, w, h = self.rests[i][-1]
        foot = y + h
        for k in self.stand:
            if k == i or not self.rests[k]:
                continue
            box = self.rests[k][-1]
            low = ON * box[3] if self.elements[k]["type"] == "solid" else self.near / 2
            if -self.near / 2 <= foot - box[1] <= low and box[0] < x + w / 2 < box[0] + box[2]:
                foot = box[1] + box[3] + 2 * self.near
                break
        return foot

    def _read(self, line: list[Json]) -> None:
        from reelspec.canvas import resolve_at

        turns = [
            (begin, n, name, stop)
            for n, (entry, (start, end)) in enumerate(zip(line, resolve_at(line), strict=True))
            for name, begin, stop in timing.shares(entry, start, end)
            if isinstance(name, str) and name in self.names
        ]
        for begin, n, name, stop in sorted(turns):
            self._move(line[n], self.names[name], name, begin, stop)

    def _move(self, entry: Json, i: int, name: str, begin: float, stop: float) -> None:
        before = self.places.box(name)
        start = before
        if entry.get("action") == "walk":
            if before and "from" in entry and (spot := self.places.spot(entry["from"], name)):
                start = (*spot, *before[2:])
            self.places.walk(entry, name)
        else:
            self.places.read({**entry, "target": name})
        after = self.places.box(name)
        if after == before == start:
            return
        whole = self.swept[i]
        if not (whole and start and after):  # it goes where no numbers tell
            self.swept[i] = None
            return
        self.swept[i] = _both(whole, _both(start, after))
        self.rests[i].append(after)
        if i not in self.ways:
            return
        old = self.ways[i][-1][3]
        first = old if start == before else start[1] + start[3]
        last = self._foot(i)
        action = ACTIONS.get(str(entry.get("action")))
        once = float(entry.get("dur", action.dur if action else 0))
        passes = round((stop - begin) / once) if entry.get("repeat") and once > 0 else 1
        if entry.get("repeat") == "loop":
            passes = math.ceil(max(self.ends - begin, 0) / once) if once > 0 else 1
        for k in range(min(max(passes, 1), PASSES)):
            self.ways[i].append((begin + k * once, begin + (k + 1) * once, first, last))

    def at(self, i: int, t: float) -> float:
        start, end, a, b = next(w for w in reversed(self.ways[i]) if w[0] <= t)
        return b if t >= end else a + (b - a) * (t - start) / (end - start)

    def pairs(self) -> list[tuple[int, int]]:
        """Those that stand and meet, in the order of the list."""
        all_ = sorted(self.ways)
        return [
            (a, b)
            for n, a in enumerate(all_)
            for b in all_[n + 1 :]
            if _meet(self.swept[a], self.swept[b])
        ]

    def moments(self, pairs: list[tuple[int, int]]) -> list[float]:
        """When an order may change: as a way starts or ends, and as two are level."""
        out = {0.0}
        for i, j in pairs:
            ends = sorted({t for k in (i, j) for w in self.ways[k] for t in w[:2]})
            out |= set(ends)
            for a, b in pairwise(ends):
                early = self.at(i, a + 1e-6) - self.at(j, a + 1e-6)
                late = self.at(i, b - 1e-6) - self.at(j, b - 1e-6)
                for level in (-self.near, self.near):
                    if (early - level) * (late - level) < 0:
                        out.add(a + (b - a) * (early - level) / (early - late) + 1e-3)
        all_ = sorted(out)
        few = max(300, WORK // max(1, len(pairs)))
        return all_ if len(all_) <= few else all_[:: len(all_) // few + 1] + all_[-1:]


class _Order:
    """The places in the list from back to front, at any moment."""

    def __init__(self, elements: list[Json], ways: _Ways, seas: dict[int, list[int]]) -> None:
        self.ways, self.pairs = (
            ways,
            [
                (a, b)
                for a, b in ways.pairs()
                if (a in seas) == (b in seas) and (a not in seas or set(seas[a]) & set(seas[b]))
            ],
        )
        self.held: dict[int, list[int]] = {}
        for i, el in enumerate(elements):
            by = ways.names.get(str(el["_held"]["by"])) if "_held" in el else None
            if by in ways.stand:
                self.held.setdefault(by, []).append(i)
        gone = {i for some in self.held.values() for i in some}
        self.first = [i for i in range(len(elements)) if i not in gone]
        for i in reversed(sorted(seas)):  # a boat before its sea: after it
            last = max(seas[i], key=self.first.index)
            if self.first.index(i) < self.first.index(last):
                self.first.remove(i)
                self.first.insert(self.first.index(last) + 1, i)

    def _clear(self, i: int, between: list[int], feet: dict[int, float], back: bool) -> bool:
        """Whether `i` may go behind (`back`) or in front of all these."""
        for k in between:
            if not _meet(self.ways.swept[i], self.ways.swept[k]):
                continue
            if k not in feet:
                if back and self.ways.elements[k]["type"] in OVER:
                    continue
                return False
            nearer = feet[k] - feet[i]
            if (nearer if back else -nearer) < -self.ways.near:
                return False
        return True

    def at(self, t: float) -> list[int]:
        slots, feet = [*self.first], {i: self.ways.at(i, t) for i in self.ways.ways}
        apart = [p for p in self.pairs if abs(feet[p[0]] - feet[p[1]]) > self.ways.near]
        spot = {n: i for i, n in enumerate(slots)}
        for _ in range(len(slots)):
            moved = False
            for pair in apart:
                a, b = pair if feet[pair[0]] > feet[pair[1]] else pair[::-1]  # `a` is nearer
                i, j = spot[a], spot[b]
                if i > j:
                    continue
                if self._clear(b, slots[i + 1 : j], feet, True):
                    slots.insert(i, slots.pop(j))
                elif self._clear(a, slots[i + 1 : j], feet, False):
                    slots.insert(j, slots.pop(i))
                else:
                    continue
                moved = True
                spot = {n: i for i, n in enumerate(slots)}
            if not moved:
                break
        return [j for i in slots for j in sorted([i, *self.held.get(i, [])])]


def _seas(ways: _Ways, high: float, within: set[str]) -> dict[int, list[int]]:
    """Each water `relief` a boat is in, or just over, at some moment."""
    out: dict[int, list[int]] = {}
    for i, boat in enumerate(ways.elements):
        if boat["type"] != "vehicle" or not boat["_of"].get("float") or not _free(boat, within):
            continue
        for n, sea in enumerate(ways.elements):
            if sea["type"] != "relief" or sea.get("kind") not in WATER or not _free(sea, within):
                continue
            if not (of := _box(sea)):
                continue
            top = of[1] + of[3] * sea["_of"]["horizon"] - SINKS * high
            wet = [y + h for x, y, w, h in ways.rests[i] if x < of[0] + of[2] and of[0] < x + w]
            if any(top <= foot <= of[1] + of[3] for foot in wet):
                out.setdefault(i, []).append(n)
    return out


def _changes(elements: list[Json], canvas: Json, size: Any, ends: float) -> Iterator[list[Any]]:
    names = [el["id"] for el in elements if "id" in el]
    if len({str(n) for n in names}) < len(names):  # E-DUP-ID says so
        return
    within = {str(n) for el in elements if el["type"] == "group" for n in el.get("items", [])}
    boats = {i for i, el in enumerate(elements) if el["type"] == "vehicle" and el["_of"]["float"]}
    stand = {i for i, el in enumerate(elements) if _box(el) and _free(el, within)}
    stand = {i for i in stand if i in boats or _stands(elements[i])}
    if not stand:
        return
    ways = _Ways(elements, stand, canvas, size, ends)
    for i, el in enumerate(elements):
        if el.get("id") in within:  # it goes where its group goes
            ways.swept[i] = None
    seas = _seas(ways, size[1], within)
    for i in boats & stand - seas.keys():
        stand.discard(i)
        ways.ways.pop(i)
    for i, n in seas.items():
        elements[i]["_afloat"] = n
        for k in n:
            elements[k]["_sea"] = k
    if canvas.get("layers") == "listed":
        return
    order = _Order(elements, ways, seas)
    last = list(range(len(elements)))
    for t in ways.moments(order.pairs):
        if (now := order.at(t)) != last:
            yield [round(t, 3), now]
            last = now


def resolve_layers(scene: Json, size: Any) -> None:
    """Called once every element has its `_of`."""
    from reelspec.canvas import anim

    canvas = scene["canvas"]
    if isinstance(ends := scene.get("dur"), int | float):
        pass
    else:  # its length is known later: the voice and the hold may keep a loop going
        ends = anim(scene) + LONG + 0.6 * len(str(scene.get("narration", "")).split())
    if changes := list(_changes(canvas["elements"], canvas, size, float(ends))):
        canvas["_layers"] = changes

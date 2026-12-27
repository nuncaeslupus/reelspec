"""`at` in words: an element placed by another one, so nothing has to be worked out by hand.

`at: {above: table, size: [120, 90]}` is worked out into [x, y, w, h] before the schema, from the
box of what it names (its own `at`, in px or %, or in words too). `above`, `below`, `left_of`,
`right_of` and `in` take an element's id; `in: frame` is the canvas, or the block it is `in`.
`align` 0 to 1 is where along the other's edge (0 flush with its left or top, 1 with its right or
bottom); beside another, both stand on the same ground unless it says otherwise. `gap` px keeps
them apart; below 0, they overlap. `held_by: ana` puts it in the hand of a `person`, which the page
follows. An `animate` `to: {at: {above: shelf}}` takes the element there. All this looks at where
things start, not at where a timeline takes them.
"""

import re
from collections.abc import Callable
from math import isfinite
from typing import Any

from jsonschema import Draft202012Validator

from reelspec.elements import ELEMENTS, elements_of
from reelspec.real import SIZE, boxed
from reelspec.templates import NUM, STR, Json, obj

SIDES = ("above", "below", "left_of", "right_of", "in", "held_by")
FRAME = "frame"
_LONG: Json = {"anyOf": [NUM, {"type": "string", "pattern": r"^\d+(\.\d+)?%$"}]}
_SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
PLACED: Json = obj(
    [],
    **dict.fromkeys(SIDES, STR),
    size={
        "anyOf": [
            {"type": "array", "items": _LONG, "minItems": 2, "maxItems": 2},
            {"type": "string", "pattern": SIZE},
        ]
    },
    align={"anyOf": [_SHARE, {"type": "array", "items": _SHARE, "minItems": 2, "maxItems": 2}]},
    gap=NUM,
    hand={"enum": ["left", "right", "both"]},
)
PLACED["description"] = (
    "By another element: one of `above`, `below`, `left_of`, `right_of` or `in` with its id"
    " (`in: frame`, the canvas), `size` [w, h], or for a person, vehicle or animal `real` (its"
    " true size, `metre` px of the canvas to a metre) or `1.5x` that; `align` 0 to 1"
    " along it ([x, y] for `in`), `gap`;"
    " or `held_by` a `person`, in its `hand` (right, left, both), `align` where it is held."
)
_VALID = Draft202012Validator(PLACED)
Box = tuple[float, float, float, float]
NOT_YET = "goes by an element whose own `at` or `size` is not in numbers"
LINES = ("timeline", "leave")
Say = Callable[[list[str | int], str], None]  # (keys below the layer, what is wrong)


class _Wrong(Exception):
    pass


class _Later(Exception):
    """It goes by numbers that are not there yet: a block's param, or an `at` the schema refuses."""


def _px(value: Any, whole: float) -> float | None:
    """A length in px, or a share of `whole`; None when it is no number that can be drawn."""
    if isinstance(value, str) and (share := re.fullmatch(r"(-?\d+(?:\.\d+)?)%", value)):
        return float(share[1]) / 100 * whole
    if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value):
        return None
    return float(value)


def _round(value: float) -> float:
    if not isfinite(value):
        raise _Wrong("comes out at no place that can be drawn")
    value = round(value, 2)
    return int(value) if value == int(value) else value


def _waits(value: Any) -> bool:
    """A param is still to be filled in."""
    if isinstance(value, dict):
        return any(_waits(v) for v in value.values())
    if isinstance(value, list):
        return any(_waits(v) for v in value)
    return isinstance(value, str) and "{{" in value


def in_words(layer: Json) -> bool:
    """Some `at` is still in words: in a block, one that needs its params."""
    lines = [e for key in LINES for e in layer.get(key) or () if isinstance(e, dict)]
    ends = [e["to"].get("at") for e in lines if isinstance(e.get("to"), dict)]
    return any(isinstance(at, dict) for at in ends) or _held_in_words(layer["elements"])


def _held_in_words(items: Any) -> bool:
    return isinstance(items, list) and any(
        isinstance(e, dict) and (isinstance(e.get("at"), dict) or _held_in_words(e.get("items")))
        for e in items
    )


def place(layer: Any, frame: tuple[float, float], say: Say, filled: bool = True) -> Any:
    """The layer (`{elements, timeline, leave}`) with each `at` in words as numbers. Not `filled`: a
    block before its params; a place that needs one stays in words. What cannot be worked out is
    said, and stands in the corner, so that nothing after this meets a place in words."""
    els = layer.get("elements") if isinstance(layer, dict) else None
    if not isinstance(els, list):
        return layer
    known = {e["id"]: e for e in els if isinstance(e, dict) and isinstance(e.get("id"), str)}
    done: dict[int, Json] = {}  # id(element) -> its `at` worked out
    under_way: list[int] = []
    opened: list[int] = []  # the groups whose box is being worked out

    def space(el: Json) -> tuple[float, float]:
        holder = el.get("in")
        if holder is None:
            return frame
        size = known.get(holder, {}).get("size") if isinstance(holder, str) else None
        if _waits(size):
            raise _Later
        pair = [_px(v, 0) for v in size] if isinstance(size, list) else []
        if len(pair) != 2 or pair[0] is None or pair[1] is None:
            raise _Wrong(f"{holder!r}, which it is `in`, has no `size` in px")
        return pair[0], pair[1]

    def box(el: Json) -> Box | None:
        """Where it is, when that is said in numbers."""
        if _waits(el.get("at")) or _waits(el.get("size")):
            raise _Later
        at = worked(el) if isinstance(el.get("at"), dict) else el.get("at")
        if el.get("type") == "group" and at is None and isinstance(el.get("items"), list):
            if id(el) in opened:
                raise _Wrong(f"the group {el.get('id')!r} holds itself")
            opened.append(id(el))
            try:
                held = [box(known[i]) for i in el["items"] if isinstance(i, str) and i in known]
            finally:
                opened.pop()
            some = [b for b in held if b is not None]
            if not some or len(some) < len(held):
                return None
            x, y = min(b[0] for b in some), min(b[1] for b in some)
            return x, y, max(b[0] + b[2] for b in some) - x, max(b[1] + b[3] for b in some) - y
        if not isinstance(at, list) or len(at) not in (2, 4):
            return None
        whole = space(el)
        got = [_px(v, whole[k % 2]) for k, v in enumerate(at)]
        if len(at) == 2:
            entry = ELEMENTS.get(str(el.get("type")))
            size = el.get("size") if isinstance(el.get("size"), list) else entry and entry.size
            got += [_px(v, whole[k]) for k, v in enumerate(size)] if size and len(size) == 2 else []
        if len(got) != 4 or any(v is None for v in got):
            return None
        x, y, w, h = (float(v or 0) for v in got)
        return x, y, w, h

    def told(el: Json, said: Json) -> tuple[float, float] | None:
        """A `size` in words, in px."""
        if not isinstance(size := said.get("size"), str):
            return None
        if _waits(el.get("kind")) or _waits(el.get("rider")):
            raise _Later
        got = boxed(el, size, layer, frame[1])
        if got is None:
            raise _Wrong(f"`size: {size}` is for a drawn person, a vehicle or an animal")
        return got

    def held(el: Json, said: Json) -> Json:
        """In a hand: the page puts it there in every frame; what is known here is its size."""
        name, entry = said["held_by"], ELEMENTS.get(str(el.get("type")))
        if [k for k in SIDES if k in said] != ["held_by"] or "gap" in said:
            raise _Wrong("`held_by` goes alone, with `hand`, `size` and `align`")
        if known.get(name, {}).get("type") != "person":
            raise _Wrong(f"{name!r} is not a `person` of this scene")
        size = told(el, said) or said.get("size") or (entry and entry.size)
        if not size:
            raise _Wrong("needs `size` [w, h], since it has none of its own")
        return said | {"size": [_round(_px(v, frame[k]) or 0) for k, v in enumerate(size)]}

    def work(el: Json, said: Json, own: tuple[float, float] | None) -> list[float]:
        if "held_by" in said:
            raise _Wrong("what it goes by is held in a hand, which moves: name the person instead")
        if "hand" in said:
            raise _Wrong("`hand` goes with `held_by`")
        sides = [k for k in SIDES if k in said]
        if len(sides) != 1:
            raise _Wrong(f"takes one of {', '.join(SIDES)}, got {', '.join(sides) or 'none'}")
        side, name = sides[0], said[sides[0]]
        whole = space(el)
        if name == FRAME and side != "in":
            raise _Wrong("`frame` goes with `in`: `{in: frame, align: [0.5, 1]}`")
        if name == FRAME:
            there: Box | None = (0, 0, *whole)
        elif name not in known:
            raise _Wrong(f"no element is called {name!r}: {', '.join(known) or 'none has an id'}")
        elif known[name].get("in") != el.get("in"):
            raise _Wrong(f"{name!r} is not `in` the same element")
        else:
            there = box(known[name])
        if there is None:
            raise _Wrong(f"{name!r} has no `at` with a size in numbers to go by")
        tx, ty, tw, th = there
        if in_metres := told(el, said):
            w, h = in_metres
        elif "size" in said:
            w, h = (_px(v, (tw, th)[k]) or 0 for k, v in enumerate(said["size"]))
        elif own:
            w, h = own
        else:
            raise _Wrong("needs `size` [w, h], since it has none of its own")
        gap, align = said.get("gap", 0), said.get("align")
        pair = align if isinstance(align, list) else None
        if side == "in":
            u, v = pair or [0.5 if align is None else align, 0.5]
            x = tx + gap + (tw - w - 2 * gap) * u
            y = ty + gap + (th - h - 2 * gap) * v
        elif pair:
            raise _Wrong(f"`{side}` takes one number as `align`")
        elif side in ("above", "below"):
            x = tx + (tw - w) * (0.5 if align is None else align)
            y = ty - h - gap if side == "above" else ty + th + gap
        else:
            x = tx - w - gap if side == "left_of" else tx + tw + gap
            y = ty + (th - h) * (1 if align is None else align)
        return [_round(x), _round(y), _round(w), _round(h)]

    def worked(el: Json) -> list[float]:
        key = id(el)
        if key in done:
            return done[key]["at"]  # type: ignore[no-any-return]
        if key in under_way:
            raise _Wrong("it and what it is placed by wait for each other")
        if not words(el["at"]):
            raise _Later
        under_way.append(key)
        try:
            entry = ELEMENTS.get(str(el.get("type")))
            own = tuple(entry.size) if entry and entry.size else None
            done[key] = {"at": work(el, el["at"], own)}  # type: ignore[arg-type]
        finally:
            under_way.pop()
        return done[key]["at"]  # type: ignore[no-any-return]

    def words(at: Any) -> bool:
        return isinstance(at, dict) and _VALID.is_valid(at)  # the schema says of any other

    def moved(key: str) -> list[Any]:
        """The entries of a timeline, those that go to a place in words with its numbers."""
        out = []
        for j, entry in enumerate(layer[key]):
            to = entry.get("to") if isinstance(entry, dict) else None
            if isinstance(to, dict) and words(to.get("at")):
                try:
                    name = entry.get("target")
                    el = known.get(name) if isinstance(name, str) else None
                    if el is None:
                        raise _Wrong("a place in words takes one element as `target`")
                    now = box(el)
                    new = work(el, to["at"], now[2:] if now else None)
                    entry = entry | {"to": to | {"at": new if "size" in to["at"] else new[:2]}}
                except (_Wrong, _Later) as exc:
                    if why := missing(exc):
                        say([key, j, "to", "at"], why)
                        entry = entry | {"to": to | {"at": [0, 0]}}
            out.append(entry)
        return out

    def kept(items: list[Any], path: list[str | int], within: str) -> list[Any]:
        """What a container holds, which it places itself: none of it in words."""
        out = []
        for j, el in enumerate(items):
            if isinstance(el, dict):
                if words(el.get("at")):
                    why = f"a {within} places what it holds; put it outside to place it by another"
                    say([*path, j, "at"], why)
                    el = el | {"at": [0, 0]}
                if isinstance(el.get("items"), list):
                    kind = str(el.get("type", "container"))
                    el = el | {"items": kept(el["items"], [*path, j, "items"], kind)}
            out.append(el)
        return out

    def missing(exc: Exception) -> str | None:
        """What to say of a place that did not work out; None: nothing yet, or not here."""
        if isinstance(exc, _Later):
            return None if not filled else NOT_YET
        return str(exc)

    out = []
    for j, el in enumerate(els):
        if isinstance(el, dict) and words(el.get("at")):
            try:
                by_hand = "held_by" in el["at"]
                el = el | {"at": held(el, el["at"]) if by_hand else worked(el)}
            except (_Wrong, _Later) as exc:
                if why := missing(exc):
                    say(["elements", j, "at"], why)
                    el = el | {"at": [0, 0, 1, 1]}
        if isinstance(el, dict) and isinstance(el.get("items"), list):
            kind = str(el.get("type", "container"))
            el = el | {"items": kept(el["items"], ["elements", j, "items"], kind)}
        out.append(el)
    lines = {key: moved(key) for key in LINES if isinstance(layer.get(key), list)}
    return layer | {"elements": out} | lines


def hold(board: Json) -> None:
    """What is `held_by` a person, as the page takes it (`_held`): called on a valid board."""
    for scene in board["scenes"]:
        for _, el in elements_of(scene):
            if isinstance(at := el.get("at"), dict) and "held_by" in at:
                grip = at.get("align", 0.5)
                el["_held"] = {
                    "by": at["held_by"],
                    "hand": at.get("hand", "right"),
                    "grip": grip if isinstance(grip, list) else [grip, 0.5],
                }
                el["at"] = [0, 0, *at["size"]]

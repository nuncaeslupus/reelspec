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
from typing import Any

from jsonschema import Draft202012Validator

from reelspec.elements import ELEMENTS, elements_of
from reelspec.templates import NUM, STR, Json, obj

SIDES = ("above", "below", "left_of", "right_of", "in", "held_by")
FRAME = "frame"
_LONG: Json = {"anyOf": [NUM, {"type": "string", "pattern": r"^\d+(\.\d+)?%$"}]}
_SHARE: Json = {"type": "number", "minimum": 0, "maximum": 1}
PLACED: Json = obj(
    [],
    **dict.fromkeys(SIDES, STR),
    size={"type": "array", "items": _LONG, "minItems": 2, "maxItems": 2},
    align={"anyOf": [_SHARE, {"type": "array", "items": _SHARE, "minItems": 2, "maxItems": 2}]},
    gap=NUM,
    hand={"enum": ["left", "right", "both"]},
)
PLACED["description"] = (
    "By another element: one of `above`, `below`, `left_of`, `right_of` or `in` with its id"
    " (`in: frame`, the canvas), `size` [w, h], `align` 0 to 1 along it ([x, y] for `in`), `gap`;"
    " or `held_by` a `person`, in its `hand` (right, left, both), `align` where it is held."
)
_VALID = Draft202012Validator(PLACED)
Box = tuple[float, float, float, float]
Say = Callable[[list[str | int], str], None]  # (keys below the layer, what is wrong)


class _Wrong(Exception):
    pass


def _px(value: Any, whole: float) -> float | None:
    """A length in px, or a share of `whole`; None when it is no number."""
    if isinstance(value, str) and (share := re.fullmatch(r"(-?\d+(?:\.\d+)?)%", value)):
        return float(share[1]) / 100 * whole
    return None if isinstance(value, bool) or not isinstance(value, int | float) else float(value)


def _round(value: float) -> float:
    value = round(value, 2)
    return int(value) if value == int(value) else value


def place(layer: Any, frame: tuple[float, float], say: Say) -> Any:
    """The layer (`{elements, timeline}`) with each `at` in words as numbers."""
    els = layer.get("elements") if isinstance(layer, dict) else None
    if not isinstance(els, list):
        return layer
    known = {e["id"]: e for e in els if isinstance(e, dict) and isinstance(e.get("id"), str)}
    done: dict[int, Json] = {}  # id(element) -> its `at` worked out
    under_way: list[int] = []

    def space(el: Json) -> tuple[float, float]:
        holder = el.get("in")
        if holder is None:
            return frame
        size = known.get(holder, {}).get("size") if isinstance(holder, str) else None
        pair = [_px(v, 0) for v in size] if isinstance(size, list) else []
        if len(pair) != 2 or pair[0] is None or pair[1] is None:
            raise _Wrong(f"{holder!r}, which it is `in`, has no `size` in px")
        return pair[0], pair[1]

    def box(el: Json) -> Box | None:
        """Where it is, when that is said in numbers."""
        at = worked(el) if isinstance(el.get("at"), dict) else el.get("at")
        if el.get("type") == "group" and at is None and isinstance(el.get("items"), list):
            held = [box(known[i]) for i in el["items"] if isinstance(i, str) and i in known]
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
            got += [_px(v, whole[k]) for k, v in enumerate(size)] if size else []
        if len(got) != 4 or any(v is None for v in got):
            return None
        x, y, w, h = (float(v or 0) for v in got)
        return x, y, w, h

    def held(el: Json, said: Json) -> Json:
        """In a hand: the page puts it there in every frame; what is known here is its size."""
        name, entry = said["held_by"], ELEMENTS.get(str(el.get("type")))
        if [k for k in SIDES if k in said] != ["held_by"] or "gap" in said:
            raise _Wrong("`held_by` goes alone, with `hand`, `size` and `align`")
        if known.get(name, {}).get("type") != "person":
            raise _Wrong(f"{name!r} is not a `person` of this scene")
        size = said.get("size") or (entry and entry.size)
        if not size:
            raise _Wrong("needs `size` [w, h], since it has none of its own")
        return said | {"size": [_px(v, frame[k]) for k, v in enumerate(size)]}

    def work(el: Json, said: Json, own: tuple[float, float] | None) -> list[float]:
        if "held_by" in said:
            raise _Wrong("what goes by it is held in a hand, which moves")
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
        if "size" in said:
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

    if any(
        isinstance(e, dict) and isinstance(e.get("at"), dict) and not words(e["at"]) for e in els
    ):
        return layer
    out = []
    for j, el in enumerate(els):
        if isinstance(el, dict) and isinstance(el.get("at"), dict):
            try:
                by_hand = "held_by" in el["at"]
                el = el | {"at": held(el, el["at"]) if by_hand else worked(el)}
            except _Wrong as exc:
                say(["elements", j, "at"], str(exc))
        out.append(el)
    line = layer.get("timeline")
    moved = []
    for j, entry in enumerate(line if isinstance(line, list) else []):
        to = entry.get("to") if isinstance(entry, dict) else None
        if isinstance(to, dict) and words(to.get("at")):
            try:
                el = (
                    known.get(entry.get("target")) if isinstance(entry.get("target"), str) else None
                )
                if el is None:
                    raise _Wrong("a place in words takes one element as `target`")
                now = box(el)
                new = work(el, to["at"], now[2:] if now else None)
                entry = entry | {"to": to | {"at": new if "size" in to["at"] else new[:2]}}
            except _Wrong as exc:
                say(["timeline", j, "to", "at"], str(exc))
        moved.append(entry)
    return layer | {"elements": out} | ({"timeline": moved} if moved else {})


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

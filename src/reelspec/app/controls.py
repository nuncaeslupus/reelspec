"""What the window lets the user change of the thing they clicked, in plain words.

`describe` takes the storyboard as written, as resolved, and the place the page reports, and
gives the controls of that element, scene or block (or of the whole video): each with the place
in the file it changes, so the window needs to know nothing about storyboards. Whatever the
author wrote gets a control, and so do the few settings people look for first; the rest of the
schema's simple settings wait behind "More".
"""

import copy
import re
from typing import Any

from reelspec import kits
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.model import Finding
from reelspec.templates import TEMPLATES, build_schema

Json = dict[str, Any]

MOST = 40  # controls shown at once
_COLOR = re.compile(r"color|fill|stroke$|^bg$|^ink$|^dim$|accent|panel$|tint", re.I)
_HEX = re.compile(r"#[0-9a-fA-F]{3,8}")
# not for a panel of simple controls: how the file is wired, places and code
_HIDDEN = {
    *("type", "id", "in", "at", "target", "class", "version", "$schema", "styles", "vars", "src"),
    *("from", "to", "via", "path", "spec", "points", "seed", "ease", "format", "lang", "items_id"),
    *("timeline", "elements", "overlays", "canvas", "theme", "bg", "for", "locales", "skin"),
    *("sides", "inner"),
}
_FIRST = ("text", "title", "sub", "caption", "label", "color", "fill", "size", "weight", "align")
_WORDS = {
    "sub": "Second line",
    "color": "Colour",
    "colors": "Colour",
    "fill": "Fill",
    "stroke": "Outline",
    "stroke-width": "Outline width",
    "size": "Size",
    "weight": "Thickness",
    "align": "Alignment",
    "leading": "Line height",
    "spacing": "Letter spacing",
    "dur": "Length",
    "cmd": "Command",
    "url": "Address",
    "transition": "Comes in with",
    "pace": "Pace",
    "radius": "Round corners",
    "bg": "Background",
    "ink": "Text",
    "dim": "Quiet text",
    "accent": "Main colour",
    "accent2": "Second colour",
    "panel": "Boxes",
    "hand": "Hand-drawn",
}
_LOOK = ("accent", "accent2", "ink", "bg", "panel", "dim")
_RANGES: dict[str, tuple[float, float, float]] = {
    "size": (8, 240, 1),
    "weight": (100, 900, 100),
    "radius": (0, 80, 1),
    "width": (0, 60, 1),
}


def label(key: str) -> str:
    """`strokeWidth`, `stroke_width` -> `Stroke width`, or its everyday word."""
    if key in _WORDS:
        return _WORDS[key]
    words = re.sub(r"(?<=[a-z])(?=[A-Z])|[_-]", " ", key).lower()
    return words[:1].upper() + words[1:]


def _keys(pointer: str) -> list[str]:
    return [p.replace("~1", "/").replace("~0", "~") for p in pointer.split("/")[1:]]


def at(raw: Json, pointer: str) -> Any:
    """What the author wrote at `pointer`, None when nothing."""
    return _get(raw, _keys(pointer))


def _pointer(keys: list[Any]) -> str:
    return "".join("/" + str(k).replace("~", "~0").replace("/", "~1") for k in keys)


def _get(node: Any, keys: list[Any]) -> Any:
    for key in keys:
        if isinstance(node, list) and str(key).isdigit() and int(key) < len(node):
            node = node[int(key)]
        elif isinstance(node, dict) and key in node:
            node = node[key]
        else:
            return None
    return node


def describe(raw: Json, board: Json, pointer: str) -> Json:
    """The controls for `pointer`, a place in the resolved `board`; `""`: the whole video."""
    if not pointer:
        return {"at": "", "name": "The whole video", "fields": _whole(raw, board)}
    mine = _keys(kits.source(board.get(kits.KEY), Finding(pointer, "", "info", "")).pointer)
    owner = _owner(raw, mine)
    part = _get(raw, owner)
    if not isinstance(part, dict):
        return describe(raw, board, "")
    drawn = _keys(pointer)[: len(owner)] == owner and mine == _keys(pointer)
    fields = _Fields(raw, board, owner, drawn)
    element = len(owner) > 2
    if element:
        kind = str(part.get("type", ""))
        known = ELEMENTS.get(kind)
        fields.all_of(part, known.schema.get("properties", {}) if known else {}, owner)
        fields.times(part)
        name = label(kind)
    else:
        name = "Scene " + str(int(owner[1]) + 1)
        for key, value in part.items():
            template = TEMPLATES.get(key)
            if isinstance(value, dict) and key not in _HIDDEN:
                props = template.schema.get("properties", {}) if template else {}
                fields.all_of(value, props, [*owner, key])
        scene = build_schema()["$defs"]["scene"]["properties"]
        fields.one("dur", part.get("dur"), scene["dur"], owner, unit="s", span=(0.5, 20, 0.1))
        if int(owner[1]) > 0:
            fields.one("transition", part.get("transition"), scene["transition"], owner)
    out: Json = {"at": _pointer(owner), "name": name, "fields": fields.sorted()}
    out["picked"] = _pointer(mine)
    if element and (gone := _without(raw, owner, part)):
        out["remove"] = gone
    return out


def _owner(raw: Json, keys: list[str]) -> list[str]:
    """The element or the scene that `keys` is part of."""
    if len(keys) < 2 or keys[0] != "scenes":
        return []
    for head in (["canvas", "elements"], ["overlays", "elements"], ["overlays"]):
        n = 2 + len(head)
        inside = keys[2:n] == head and len(keys) > n and keys[n].isdigit()
        if inside and isinstance(_get(raw, keys[: n + 1]), dict):
            return keys[: n + 1]
    return keys[:2]


class _Fields:
    """Controls being collected for one element or scene."""

    def __init__(self, raw: Json, board: Json, owner: list[str], drawn: bool) -> None:
        self.raw, self.board, self.owner = raw, board, owner
        self.drawn = drawn  # the page draws it from the same place: it can show a change at once
        self.found: list[Json] = []

    def sorted(self) -> list[Json]:
        rank = {k: i for i, k in enumerate(_FIRST)}
        self.found.sort(key=lambda f: (f.get("more", False), f["time"], rank.get(f["key"], 99)))
        return self.found[:MOST]

    def all_of(self, part: Json, schema: Json, at: list[Any]) -> None:
        for key, value in part.items():
            if key not in _HIDDEN:
                self.one(key, value, schema.get(key, {}), at)
        for key, sub in schema.items():
            if key not in part and key not in _HIDDEN:
                self.one(key, None, sub, at, more=key not in _FIRST)

    def one(
        self,
        key: str,
        value: Any,
        schema: Json,
        at: list[Any],
        *,
        more: bool = False,
        name: str = "",
        unit: str = "",
        span: tuple[float, float, float] | None = None,
        deep: int = 0,
    ) -> None:
        name = name or label(key)
        place = [*at, key]
        if isinstance(value, dict | list):
            items = list(value.items()) if isinstance(value, dict) else list(enumerate(value))
            numbers = all(isinstance(v, int | float) for _, v in items)
            if deep >= 3 or len(items) > 12 or (numbers and key not in ("data", "values")):
                return
            for k, v in items:
                if str(k) not in _HIDDEN:
                    more_of = label(str(k)) if isinstance(k, str) else str(k + 1)
                    self.one(str(k), v, {}, place, name=f"{name} {more_of.lower()}", deep=deep + 1)
            return
        kind = _kind(key, at, value, schema)
        if kind is None:
            return
        found: Json = {
            "at": _pointer(place),
            "key": key,
            "label": name,
            "kind": kind,
            "value": value,
            "more": more,
            "time": False,
        }
        if kind == "choice":
            found["options"] = [{"value": v, "label": label(str(v))} for v in schema["enum"]]
        if kind == "number":
            low, high, step = span or _RANGES.get(key) or (None, None, None)
            found["min"] = schema.get("minimum", low)
            found["low"], found["high"] = low, schema.get("maximum", high)
            found["step"] = step or (1 if schema.get("type") == "integer" else 0.1)
            found["unit"] = unit
        if self.drawn:
            found["live"] = _pointer(place)
            shown = _get(self.board, place)
            if kind == "color" and isinstance(shown, str):
                found["shown"] = shown
        self.found.append(found)

    def times(self, part: Json) -> None:
        """When it comes in, moves and leaves; one that is simply there can get a moment."""
        name = part.get("id")
        home = self.owner[:3] if self.owner[2] == "canvas" else self.owner[:2]
        if self.owner[2] == "overlays" and len(self.owner) == 5:
            home = self.owner[:3]
        elif self.owner[2] == "overlays":
            return  # a bare list of overlays has no timeline
        entries = _get(self.raw, [*home, "timeline"])
        entries = entries if isinstance(entries, list) else None
        comes = False
        for i, entry in enumerate(entries or []):
            target = entry.get("target") if isinstance(entry, dict) else None
            if name is None or (
                target != name and not (isinstance(target, list) and name in target)
            ):
                continue
            action = str(entry.get("action", ""))
            known = ACTIONS.get(action)
            comes = comes or bool(known and known.enter)
            words = "Comes in" if known and known.enter else label(action)
            if action.endswith("-out"):
                words = "Leaves"
            at = [*home, "timeline", i]
            when = entry.get("at")
            self._time("at", f"{words} at", when, [*at, "at"], action)
            if known and isinstance(entry.get("dur", known.dur), int | float):
                lasts = entry.get("dur", known.dur)
                self._time("dur", f"{words}: takes", lasts, [*at, "dur"], action, more=True)
        if comes or not part.get("type"):
            return
        new_id = name or self._free(str(part["type"]))
        entry = {"at": None, "target": new_id, "action": "fade-in"}
        add: list[Json] = [] if name else [{"at": _pointer([*self.owner, "id"]), "value": new_id}]
        if entries is None:
            add.append({"at": _pointer([*home, "timeline"]), "value": [entry]})
        else:
            add.append({"at": _pointer([*home, "timeline", "-"]), "value": entry})
        self._time("at", "Comes in at", None, [], "fade-in")
        self.found[-1]["add"] = add

    def _time(
        self, key: str, name: str, value: Any, at: list[Any], action: str, more: bool = False
    ) -> None:
        after = isinstance(value, str)  # `+0.3`: seconds after the entry before it
        found: Json = {"at": _pointer(at), "key": key, "label": name, "kind": "number"}
        found |= {"value": float(value) if after else value, "more": more, "time": True, "min": 0}
        found |= {"low": 0, "high": None, "step": 0.1, "unit": "s", "plus": after}
        found["hint"] = label(action) + (", after the change before it" if after else "")
        self.found.append(found)

    def _free(self, kind: str) -> str:
        taken = set(re.findall(r"[\w-]+", repr(_get(self.raw, self.owner[:2]))))
        n = 1
        while f"{kind}{n}" in taken:
            n += 1
        return f"{kind}{n}"


def _kind(key: str, at: list[Any], value: Any, schema: Json) -> str | None:
    if "enum" in schema and (value is None or value in schema["enum"]):
        return "choice"
    of = schema.get("type")
    if isinstance(value, bool) or of == "boolean":
        return "switch"
    if isinstance(value, int | float) or of in ("number", "integer"):
        return "number"
    owner = at[-1] if str(key).isdigit() and at else key
    if isinstance(value, str) or of == "string":
        if value is not None and "{{" in value:
            return None  # a variable: its value is elsewhere
        return "color" if _COLOR.search(str(owner)) else "text"
    return None


def _whole(raw: Json, board: Json) -> list[Json]:
    """The colours of the whole video."""
    theme, shown = raw.get("theme"), board.get("theme", {})
    out: list[Json] = []
    for key in _LOOK:
        color = shown.get(key)
        if not isinstance(color, str) or not _HEX.fullmatch(color):
            continue
        found: Json = {"at": f"/theme/{key}", "key": key, "label": label(key), "kind": "color"}
        found |= {"value": color, "shown": color, "more": False, "time": False}
        if not isinstance(theme, dict):  # a name, or nothing: it stays as what the colours go over
            over: Json = {"extends": theme} if isinstance(theme, str) else {}
            found["add"] = [{"at": "/theme", "value": over | {key: None}}]
        out.append(found)
    return out


def _without(raw: Json, owner: list[str], part: Json) -> list[Json]:
    """The edits that take an element out, with its own moments; none when others need it."""
    names, i = _ids(part), int(owner[-1])
    if len(_get(raw, owner[:-1])) < 2:
        return []
    edits: list[Json] = []
    if names:
        rest = copy.deepcopy(_get(raw, owner[:2]))
        _get(rest, owner[2:-1]).pop(i)
        home = [*owner[:3], "timeline"]
        entries = _get(rest, home[2:]) if owner[-2] == "elements" else None
        for n in range(len(entries or []) - 1, -1, -1):
            assert entries
            if isinstance(entries[n], dict) and entries[n].get("target") in names:
                after = entries[n + 1 :][:1]
                if after and isinstance(after[0], dict) and isinstance(after[0].get("at"), str):
                    return []  # the next one counts from it
                entries.pop(n)
                edits.append({"at": _pointer([*home, n]), "drop": True})
        left = _wiring(rest)
        if any(re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", left) for name in names):
            return []
    return [*edits, {"at": _pointer(owner), "drop": True}]


def _ids(node: Any) -> list[str]:
    """The names of an element and of all those inside it."""
    if isinstance(node, list):
        return [name for one in node for name in _ids(one)]
    if not isinstance(node, dict):
        return []
    own = [str(node["id"])] if isinstance(node.get("id"), str | int) else []
    return own + [name for one in node.values() for name in _ids(one)]


def _wiring(node: Any, key: str = "") -> str:
    """Every text of a scene that may name an element."""
    if isinstance(node, dict):
        return " ".join(_wiring(v, k) for k, v in node.items())
    if isinstance(node, list):
        return " ".join(_wiring(v, key) for v in node)
    return str(node) if isinstance(node, str) and key not in ("text", "action", "type") else ""


def swatches(board: Json) -> list[str]:
    """The colours of the video's look, for one-click choices."""
    theme = board.get("theme", {})
    colors = [theme.get(k) for k in ("accent", "accent2", "ink", "dim", "panel", "bg")]
    return list(dict.fromkeys(c for c in colors if isinstance(c, str) and _HEX.fullmatch(c)))

"""Canvas scenes: one name space, "+s" timeline times, and the static canvas checks.

- `E-DUP-ID`: two elements of one scene (canvas and overlays together) share an `id`.
- `E-TARGET`: a timeline `target` names nothing. A canvas timeline targets an element id
  or `camera`; an overlay timeline targets an element id, a template field pointer such as
  `/title/text` (resolved in the scene), a region `[x, y, w, h]` or a capture's box
  `box:<image>#<name>` (see `boxes`). An element's target
  fields (`Element.targets`) take the same, plus a point `[x, y]`. In a canvas scene a
  pointer must lie in an element (`/canvas/elements/<i>...`); the page draws no other field.
  An action's target params (`Action.targets`, a `move`'s `to`) take the same as those.
  Target fields, target params and connector ends also take a drawspec diagram's part,
  `<diagram id>#<node id>` (see `elements_diagram`).
  A connector's `from` and `to` take an element id, optionally with a port (`id.right`).
  A `group`'s `items` name element ids, each in one group at most and not `in` another
  element; a `modal`'s `scope` names an element id.
  An entry may target a list of these (not `camera`); an `along`'s string `path` names a
  connector, `<svg id>#<path id>` or a diagram's arrow `<id>#<from>-><to>`.
- `E-ACTION`: the action is not registered, or the target does not accept it (an
  element's accepted actions; camera actions only on `camera`), or a `set` entry's fields
  (beside `action` or under `props`) do not fit the target element's own (unknown key or
  wrong type), or it sets nothing.
  A cursor's `type` needs an earlier click or tap on that cursor (the field it fills).
- `E-TIMELINE`: an entry ends after the scene's fixed `dur`, or it drives a property its
  target is already driven on (`Action.drives`) by an entry still running, or starting at
  the same instant (both timelines of the scene together; reported on the later entry).

`E-ELEMENT` (unknown element type) comes from `model.validate`, beside the schema.
"""

import copy
import functools
import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from reelspec import cutout, layout, timing
from reelspec.actions import ACTIONS
from reelspec.actions_inplace import set_props
from reelspec.actions_motion import TO
from reelspec.canvas_presets.build import Space
from reelspec.depth import depth_errors
from reelspec.elements import ELEMENTS, Parts, elements_of, timelines_of
from reelspec.elements_animals import PIECES, has_neck
from reelspec.elements_basic import KIND_FIELDS
from reelspec.elements_chart import data_misfit
from reelspec.elements_chart import misfit as chart_misfit
from reelspec.elements_chart import targets as chart_targets
from reelspec.elements_connect import endpoint_error, group_errors
from reelspec.elements_diagram import arrow_lines, piece_names
from reelspec.elements_diagram import targets as diagram_targets
from reelspec.elements_periods import misfit as periods_misfit
from reelspec.elements_periods import targets as periods_targets
from reelspec.elements_run import index_errors, self_span
from reelspec.elements_vehicles import RIDDEN
from reelspec.model import Finding, _pointer
from reelspec.paints import paint_errors
from reelspec.presets import DEFAULT_PRESET, design_size, of_board
from reelspec.real import RUSHED, out_of_scale
from reelspec.resolvers import RESOLVERS
from reelspec.templates import TEMPLATES

CANVAS_CODES = {"E-ELEMENT", "E-DUP-ID", "E-ACTION", "E-TIMELINE", "E-TARGET"}
CAMERA = "camera"
EPS = 1e-9
EDGE = 1.0  # px an element may run past the design space (rounding, borders)
DATA = Path(__file__).parent
KINDS = ("template", "element", "action", "skin", "theme", "resolver")

Json = dict[str, Any]


@functools.cache
def _parsed(kind: str) -> list[dict[str, Json]]:
    paths = sorted((DATA / f"{kind}s").glob("*.yaml"))
    return [yaml.safe_load(p.read_text(encoding="utf-8")) or {} for p in paths]


def _data_files(kind: str) -> list[dict[str, Json]]:
    """The YAML data files of a kind (`skins/*.yaml`, `themes/*.yaml`), one dict each: the
    package's files, parsed once per process, as a copy the caller may change."""
    return copy.deepcopy(_parsed(kind))


def data_entry(kind: str, name: str) -> Json:
    """One skin or theme entry by name."""
    return next(f[name] for f in _data_files(kind) if name in f)


def registry_names() -> dict[str, list[str]]:
    """Every registered name by kind; one name space, so `describe` needs no kind."""
    return {
        "template": list(TEMPLATES),
        "element": list(ELEMENTS),
        "action": list(ACTIONS),
        "skin": [n for f in _data_files("skin") for n in f],
        "theme": [n for f in _data_files("theme") for n in f],
        "resolver": list(RESOLVERS),
    }


def kind_of(name: str) -> str | None:
    return next((k for k, names in registry_names().items() if name in names), None)


def entry_dur(entry: Json) -> float:
    """The entry's `dur`, else len(text) / cps for a typing rate, else its action's
    default (0 for an unknown action), over its `repeat` and `stagger` (`timing`)."""
    if "dur" in entry:
        dur = float(entry["dur"])
    elif "cps" in entry and isinstance(entry.get("text"), str):
        dur = len(entry["text"]) / float(entry["cps"])
    else:
        action = ACTIONS.get(entry["action"])
        dur = action.dur if action else 0.0
    return timing.span(entry, dur)


def resolve_at(entries: list[Json]) -> list[tuple[float, float]]:
    """(start, end) seconds of each entry; `"+s"` starts s after the previous entry ends."""
    out: list[tuple[float, float]] = []
    prev = 0.0
    for entry in entries:
        at = entry["at"]
        start = prev + float(at[1:]) if isinstance(at, str) else float(at)
        prev = start + entry_dur(entry)
        out.append((start, prev))
    return out


def anim(scene: Json) -> float:
    """A scene's animation seconds: the latest timeline entry end, or a later end of an
    element that times itself (`run`, `sessions`, `edit-list`)."""
    ends = [end for _, entries in timelines_of(scene) for _, end in resolve_at(entries)]
    ends += [self_span(el) for _, el in elements_of(scene)]
    return max(ends, default=0.0)


def _resolves(doc: Any, pointer: str) -> bool:
    """True if the JSON pointer names a value inside `doc`."""
    for raw in pointer.split("/")[1:]:
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(doc, dict) and key in doc:
            doc = doc[key]
        elif isinstance(doc, list) and key.isdigit() and int(key) < len(doc):
            doc = doc[int(key)]
        else:
            return False
    return True


def _pointer_ok(scene: Json, pointer: str) -> bool:
    """A field pointer the page can place: inside an element, or a template scene's field."""
    if not _resolves(scene, pointer):
        return False
    under = [_pointer(parts) for parts, _ in elements_of(scene)]
    if "canvas" not in scene:
        under.append("/" + next(k for k in scene if k in TEMPLATES))
    return any(pointer == u or pointer.startswith(u + "/") for u in under)


def _target(scene: Json, overlay: bool, target: Any, types: dict[str, str]) -> str | None:
    """`camera`, `element:<type>`, `place` (pointer or region), or None if it names nothing."""
    if isinstance(target, list):
        return "place" if overlay else None
    if target == CAMERA and not overlay:
        return CAMERA
    if target.startswith("/"):
        return "place" if overlay and _pointer_ok(scene, target) else None
    if target.startswith("box:"):  # resolved into the scene's `_boxes` (see `boxes`)
        return "place" if overlay and target in scene.get("_boxes", {}) else None
    return f"element:{types[target]}" if target in types else None


def _path_ok(path: str, types: dict[str, str], lines: list[str]) -> bool:
    """An `along` path string names a connector, a path inside an svg element, or an arrow of a
    diagram that is drawn as a line."""
    eid, sep, pid = path.partition("#")
    if types.get(eid) in ("diagram", "map"):
        return pid in lines
    return types.get(eid) == ("svg" if sep else "connector") and (not sep or bool(pid))


def _accepts(kind: str, action: str) -> bool:
    entry = ACTIONS[action]
    if kind == CAMERA:
        return entry.camera
    if kind.startswith("element:"):
        element = ELEMENTS.get(kind.removeprefix("element:"))
        return element is not None and (entry.every or action in element.actions)
    return not entry.camera


def has_line(element: str) -> bool:
    """The element draws a line of its own, whose `width` an `animate` can change."""
    return not {"width", "stroke-width"}.isdisjoint(ELEMENTS[element].schema.get("properties", {}))


def _draws_line(scene: Json, entries: list[Json], target: Any, kind: str) -> bool:
    """`animate` `width` shows on this target: an element with a line. A `shape` has one with
    a `stroke`, by hand or while drawn; a `highlight` that is a marker or a spotlight, none."""
    if not kind.startswith("element:") or not has_line(kind.removeprefix("element:")):
        return False
    el: Json = next((e for p, e in elements_of(scene) if target in (e.get("id"), _pointer(p))), {})
    if el.get("type") == "highlight":
        return el.get("kind") not in ("marker", "spotlight")
    if (
        el.get("type") != "shape"
        or el.get("hand")
        or el.get("kind") == "line"
        or el.get("stroke", "none") != "none"
    ):
        return True
    mine = [e for e in entries if target in timing.targets_of(e)]
    fills = [el.get("fill"), *(set_props(e).get("fill", 0) for e in mine if e["action"] == "set")]
    if el.get("kind") == "arc" and any(f in (None, "none") for f in fills):
        return True
    return any(
        e["action"] == "draw" or "stroke" in e.get("to", {}) or "stroke" in set_props(e)
        for e in mine
        if e["action"] in ("draw", "animate", "set")
    )


def _bad_props(element: str, props: Json) -> str | None:
    """Why `set` props do not fit the element's own fields (its schema, nothing required),
    or, for a key that is no field of the element, `animate`'s `to`."""
    schema = {k: v for k, v in ELEMENTS[element].schema.items() if k != "required"}
    own = schema.get("properties", {})
    tweened = TO["properties"].keys() - (set() if has_line(element) else {"width"})
    motion = {k: v for k, v in props.items() if k not in own and k in tweened}
    fields = {k: v for k, v in props.items() if k not in motion}
    if "text" in fields:
        fields.pop("_math", None)  # what resolve read from a maths `text` (`maths`)
    errors = [*Draft202012Validator(schema).iter_errors(fields)]
    errors += Draft202012Validator(TO).iter_errors(motion)
    return errors[0].message if errors else None


def _redraws_text(kind: str | None) -> bool:
    """True for an element with a `text` that it draws anew when an action changes it."""
    element = ELEMENTS.get((kind or "").removeprefix("element:"))
    if element is None or "text" not in element.schema.get("properties", {}):
        return False
    return not {"set", "typewriter"}.isdisjoint(element.actions)


TYPED = (
    "composer",
    "prompt-box",
    "search",
)  # what a cursor's `type` fills (runtime/actions/cursor.js TYPED)


def _clicked_field(
    scene: Json, entries: list[Json], j: int, cursor: str, types: dict[str, str]
) -> bool:
    """True if the last click or tap of `cursor`, a target of entry j, before it lands on a
    TYPED element.

    The cursor is at its own `target`, then at each move's `to`, and at nothing after a
    swipe; an id or a pointer into an element names that element, anything else none."""
    times = {
        k: start
        for k, (e, (begin, end)) in enumerate(zip(entries, resolve_at(entries), strict=True))
        for target, start, _ in timing.shares(e, begin, end)
        if target == cursor
    }
    els = elements_of(scene)
    at: Any = next((e.get("target") for _, e in els if e.get("id") == cursor), None)
    clicked: Any = None
    for k in sorted(times, key=lambda k: times[k]):
        e = entries[k]
        if times[k] >= times[j]:
            continue
        if e["action"] == "move":
            at = e.get("to")
        elif e["action"] == "swipe":
            at = None
        elif e["action"] in ("click", "tap"):
            clicked = at
    if not isinstance(clicked, str):
        return False
    if not clicked.startswith("/"):
        return types.get(clicked) in TYPED
    hits = (e for p, e in els if clicked == _pointer(p) or clicked.startswith(_pointer(p) + "/"))
    el: Json = next(hits, {})
    return el.get("type") in TYPED


# what `set` cannot change: the page draws it once
FIXED = {
    "vehicle": ("kind", "colors", "windows"),
    "animal": ("kind", "colors", "size_of", "gait", *PIECES),
    "solid": ("kind", "sides", "solidity", "edges", "edge-width"),
    "weather": (),  # these two take no `set` at all
    "room": (),
}


PAINTS = ("fill", "stroke", "color")  # one colour over all its shades would flatten these


def _misfit(
    scene: Json, entries: list[Json], j: int, target: Any, kind: str, types: dict[str, str]
) -> tuple[Parts, str]:
    """(field, why) entry j cannot act on this target of its, or an empty why."""
    entry = entries[j]
    action = entry["action"]
    if not _accepts(kind, action):
        return ["action"], f"{target!r} does not accept {action!r}"
    if "unit" in entry and kind != "element:text":
        return ["unit"], f"`unit` takes a `text` apart; {target!r} is no `text`"
    own: Json = next((e for _, e in elements_of(scene) if e.get("id") == target), {})
    if "_held" in own or (isinstance(own.get("at"), dict) and "held_by" in own["at"]):
        to = entry.get("to")
        goes = isinstance(to, dict) and "at" in to
        if action == "along" or goes:
            held = f"{target!r} is held in a hand and goes with it: move the person or their pose,"
            return ["to", "at"] if goes else ["action"], held + " or have another one of it fly off"
    said = set_props(entry) if action == "set" else entry["to"] if action == "animate" else {}
    if kind.removeprefix("element:") in FIXED and (paint := [k for k in PAINTS if k in said]):
        beside = action == "set" and paint[0] not in entry.get("props", {})
        why = f"`{paint[0]}` of {target!r} stays as it is drawn: show a second one instead"
        return [] if beside else ["props" if action == "set" else "to", paint[0]], why
    if action == "set" and kind.startswith("element:"):
        props = set_props(entry)
        bad = _bad_props(kind.removeprefix("element:"), props) if props else "none given"
        if bad:
            beside = set(props) - set(entry.get("props", {})) or not props
            return [] if beside else ["props"], f"set fields do not fit {target!r}: {bad}"
        el: Json = next((e for _, e in elements_of(scene) if e.get("id") == target), {})
        if fixed := [k for k in props if k in FIXED.get(str(el.get("type")), ())]:
            why = f"`{fixed[0]}` of {target!r} stays as it is drawn: show a second one instead"
            return [] if fixed[0] not in entry.get("props", {}) else ["props"], why
        if el.get("type") == "shape" and props.keys() & {"kind", "hand", *KIND_FIELDS}:
            if props.get("kind", el.get("kind", "rect")) != el.get("kind", "rect"):
                return [], "`set` cannot change a shape's `kind`; `morph` with `outline: true` does"
            return [], _kind_misfit(el | props)[1]
    elif action == "animate" and "mask" in entry["to"] and not _has_mask(scene, target):
        return ["to", "mask"], f"{target!r} has no `mask` to move"
    elif action == "animate" and "data" in entry["to"]:
        el = next((e for p, e in elements_of(scene) if target in (e.get("id"), _pointer(p))), {})
        why = data_misfit(el, entry["to"]["data"])
        if why or "width" not in entry["to"]:
            return ["to", "data"], why
        return ["to", "width"], NO_LINE.format(target)
    elif (
        action == "animate"
        and (key := next((k for k in ("turn", "tilt", "dims") if k in entry["to"]), None))
        and kind != "element:solid"
    ):
        return ["to", key], f"{target!r} is no `solid`: `rotate` turns it on the page"
    elif action == "animate" and "head" in entry["to"] and not has_neck(own):
        return ["to", "head"], f"{target!r} has no head to lower, as an `animal` with a neck has"
    elif (
        action == "animate"
        and "width" in entry["to"]
        and not _draws_line(scene, entries, target, kind)
    ):
        return [
            "to",
            "width",
        ], NO_LINE.format(target)
    elif (
        action == "animate"
        and kind == "element:diagram-piece"
        and ("size" in entry["to"] or len(entry["to"].get("at", ())) == 4)
    ):
        field = "size" if "size" in entry["to"] else "at"
        return ["to", field], "a diagram's piece has no size to set; use `scale`"
    elif action in cutout.AROUND and kind.startswith("element:"):
        el = next((e for p, e in elements_of(scene) if target in (e.get("id"), _pointer(p))), {})
        why = f"the `mask` of {target!r} cuts away what `{action}` draws around it"
        return ["action"], why if cutout.inside(el) else ""
    elif action == "flip" and "text" in entry and not _redraws_text(kind):
        return ["text"], f"{target!r} has no `text` that a flip can change"
    elif (
        kind == "element:cursor"
        and action == "type"
        and not _clicked_field(scene, entries, j, target, types)
    ):
        where = "a field (" + ", ".join(TYPED) + ")"
        return ["action"], f"{target!r} types before a click on {where}"
    return [], ""


def _has_mask(scene: Json, target: Any) -> bool:
    return any(
        "mask" in el and target in (el.get("id"), _pointer(p)) for p, el in elements_of(scene)
    )


NO_LINE = "{!r} has no line whose width can change (a shape needs a `stroke`)"
LOST_WORD = "words: {!r} is no whole word or phrase of its text, case included"
UNSPACED = (
    "CJK ",
    "HIRAGANA ",
    "KATAKANA",
    "HALFWIDTH KATAKANA",
    "THAI ",
    "LAO ",
    "KHMER ",
    "MYANMAR ",
    "IDEOGRAPHIC ",
)


def _letter(c: str) -> bool:
    """True for a letter, mark or number of a script that puts spaces between words."""
    return (c == "_" or unicodedata.category(c)[0] in "LMN") and not unicodedata.name(
        c, ""
    ).startswith(UNSPACED)


def _holds(text: str, word: str) -> bool:
    """True when `text` holds `word` whole (runtime/elements/basic.js `spots`)."""
    at = text.find(word)
    while at >= 0:
        end = at + len(word)
        cut = at > 0 and _letter(word[0]) and _letter(text[at - 1])
        if not cut and not (end < len(text) and _letter(word[-1]) and _letter(text[end])):
            return True
        at = text.find(word, at + 1)
    return False


def lost_words(el: Json, texts: list[Any]) -> list[str]:
    """The keys of a text's `words` that none of these texts holds."""
    words = el.get("words") if el.get("type", "text") == "text" else None
    known = [str(t) for t in texts if t is not None]
    return [w for w in words or () if not w or not any(_holds(t, w) for t in known)]


def _said(eid: str | None, own: Any, scene: Json) -> list[Any]:
    """The texts an element shows: its own and those that timeline entries on it give."""
    out = [own]
    for _, entries in timelines_of(scene):
        for e in entries:
            targets = e["target"] if isinstance(e["target"], list) else [e["target"]]
            if eid is not None and eid in targets:
                out.append((set_props(e) if e["action"] == "set" else e).get("text"))
    return out


NUMBER = r"[\s,]*[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
DRAWS = re.compile(rf"\s*[Mm]{NUMBER}{NUMBER}[^\d]*?[\s,]*(?:[LlHhVvCcSsQqTtAa]{NUMBER}|{NUMBER})")


def _kind_misfit(el: Json) -> tuple[Parts, str]:
    """(field, why) this element has a field its kind does not take, or lacks one it needs."""
    if el.get("type") == "solid" and "sides" in el and el["kind"] not in ("prism", "pyramid"):
        return ["sides"], f"`sides` is for `kind: prism or pyramid`, not `{el['kind']}`"
    if el.get("type") == "room":
        for key in ("window", "door"):
            x, y, wide, high = el.get(key, (0, 0, 0, 0))
            if x + wide > 1.0001 or y + high > 1.0001:
                return [key], f"`{key}` runs off the back wall: x + wide and y + high are at most 1"
    if el.get("type") != "shape":
        return [], ""
    kind = el.get("kind", "rect")
    for key, kinds in KIND_FIELDS.items():
        if key in el and kind not in kinds:
            return [key], f"`{key}` is for `kind: {' or '.join(kinds)}`, not `{kind}`"
    if kind == "path" and "path" not in el:
        return ["path"], "`kind: path` needs a `path`, SVG path data such as M0 0L10 5L0 10Z"
    if "path" in el and not DRAWS.match(el["path"]):
        return ["path"], "`path` draws nothing; give SVG path data such as M0 0L10 5L0 10Z"
    if el.get("hand") and kind in ("arc", "path"):
        return ["hand"], f"`hand` does not draw `kind: {kind}`; `boil` shakes one by hand"
    for key in ("from", "to"):
        if key in el and isinstance(el[key], list) is (kind == "arc"):
            what = "an angle in degrees" if kind == "arc" else "a point [x, y] in parts of the box"
            return [key], f"`{key}` of `kind: {kind}` is {what}"
    return [], ""


def _scene_checks(i: int, scene: Json) -> list[Finding]:
    out: list[Finding] = []

    def err(parts: Parts, code: str, message: str) -> None:
        out.append(Finding(_pointer(["scenes", i, *parts]), code, "error", message, scene=i))

    types: dict[str, str] = {}
    for parts, el in elements_of(scene):
        eid = el.get("id")
        if eid in types:
            err([*parts, "id"], "E-DUP-ID", f"duplicate element id {eid!r} in this scene")
        elif eid is not None:
            types[eid] = el["type"]
    for spot, apart in depth_errors(scene):
        err(spot, "E-ELEMENT", apart)
    for spot, wrong in paint_errors(scene):
        err(spot, "E-ACTION" if "timeline" in spot else "E-ELEMENT", wrong)
    placed = {el["id"]: el["in"] for _, el in elements_of(scene) if "id" in el and "in" in el}
    # `<diagram id>#<part>` and `<chart id>#<value>`, for target fields
    places = types | diagram_targets(scene) | chart_targets(scene) | periods_targets(scene)
    for parts, el in elements_of(scene):
        entry = ELEMENTS.get(el["type"])
        for key in entry.targets if entry else ():
            target = el.get(key)
            if target is not None and _target(scene, True, target, places) is None:
                where = "an element id, a field pointer, a point or a region"
                err([*parts, key], "E-TARGET", f"{key} {target!r} names nothing; use {where}")
        if el["type"] == "connector":
            for key in ("from", "to"):
                why = endpoint_error(el[key], set(places))
                if why:
                    err([*parts, key], "E-TARGET", f"{key}: {why}")
        if el["type"] == "group":
            for n, why in group_errors(el.get("id", "a group"), el["items"], set(types), placed):
                err([*parts, "items", n], "E-TARGET", f"items: {why}")
        field, why = chart_misfit(el) if el["type"] == "chart" else _kind_misfit(el)
        if el["type"] == "periods":
            field, why = periods_misfit(el)
        if el["type"] == "vehicle" and "rider" in el and el["kind"] not in RIDDEN:
            some = (
                f"a rider goes on a {', '.join(RIDDEN)}; on a {el['kind']}, use a block of the two"
            )
            field, why = ["rider"], some
        if why:
            err([*parts, *field], "E-ELEMENT", why)
        bad, why = cutout.misfit(el)
        if why:
            err([*parts, "mask", *bad], "E-ELEMENT", why)
        for word in lost_words(el, _said(el.get("id"), el.get("text"), scene)):
            err([*parts, "words", word], "E-TARGET", LOST_WORD.format(word))
        for rel, why in index_errors(el):
            err([*parts, *rel], "E-TARGET", why)
        if el["type"] == "modal" and "scope" in el and el["scope"] not in types:
            err([*parts, "scope"], "E-TARGET", f"scope {el['scope']!r} names no element")
    fixed = scene.get("dur")
    for parts, entries in timelines_of(scene):
        overlay = parts[0] == "overlays"
        for j, (entry, (_, end)) in enumerate(zip(entries, resolve_at(entries), strict=True)):
            at: Parts = [*parts, j]
            action, several = entry["action"], timing.targets_of(entry)
            if action not in ACTIONS:
                known = ", ".join(ACTIONS) or "none registered"
                err([*at, "action"], "E-ACTION", f"unknown action {action!r}; actions: {known}")
            elif (misused := timing.error(entry)) is not None:
                err([*at, misused[0]], "E-ACTION", misused[1])
            for target in several:
                if isinstance(entry["target"], list) and target == CAMERA:
                    err([*at, "target"], "E-TARGET", "camera takes an entry of its own")
                    continue
                kind = _target(scene, overlay, target, types)
                if kind is None:
                    where = (
                        "an element id, a field pointer or a region"
                        if overlay
                        else "an element id or camera"
                    )
                    pieces = piece_names(scene, target)
                    where = f"one of its pieces: {', '.join(pieces)}" if pieces else where
                    message = f"target {target!r} names nothing; use {where}"
                    err([*at, "target"], "E-TARGET", message)
                elif action in ACTIONS:
                    rel, message = _misfit(scene, entries, j, target, kind, types)
                    if message:
                        err([*at, *rel], "E-ACTION", message)
                    elif action == "set" and kind == "element:text" and "words" in set_props(entry):
                        own = next(
                            e.get("text") for _, e in elements_of(scene) if e.get("id") == target
                        )
                        new = {"words": set_props(entry)["words"]}
                        for word in lost_words(new, _said(target, own, scene)):
                            err(at, "E-TARGET", LOST_WORD.format(word))
            path = entry.get("path") if action == "along" else None
            if isinstance(path, str) and not _path_ok(path, types, arrow_lines(scene, path)):
                where = "a connector id, <svg id>#<path id> or <diagram id>#<from>-><to>"
                err([*at, "path"], "E-TARGET", f"path {path!r} names nothing; use {where}")
            for key in ACTIONS[action].targets if action in ACTIONS else ():
                where = "an element id, a field pointer, a point or a region"
                if entry.get(key) in ACTIONS[action].words:
                    continue
                if key in entry and _target(scene, True, entry[key], places) is None:
                    err([*at, key], "E-TARGET", f"{key} {entry[key]!r} names nothing; use {where}")
            if fixed is not None and end > fixed + EPS:
                what = f"{action} of {target!r}" if isinstance(target, str) else str(action)
                msg = f"entry ends at {end:g} s ({what}), after the scene's dur {fixed:g} s"
                if entry.get("_paced"):
                    msg += "; that is its natural pace: a longer scene, a nearer start or a `dur`"
                err(at, "E-TIMELINE", msg)
    for at, msg in _conflicts(scene):
        err(at, "E-TIMELINE", msg)
    return out


def _conflicts(scene: Json) -> list[tuple[Parts, str]]:
    """(entry path, message) for each entry driving a property of its target while an
    earlier-starting entry on that target still drives it (or both start at once); each
    target of a list counts for its own seconds, and a `loop` goes on to the scene's end."""
    runs = sorted(
        (
            # an `along` loop has always given way to a later move, which draws over it
            (begin, math.inf if loops and entry["action"] != "along" else stop, target, [*parts, j])
            for parts, entries in timelines_of(scene)
            for j, (entry, (start, end)) in enumerate(
                zip(entries, resolve_at(entries), strict=True)
            )
            if entry["action"] in ACTIONS
            for loops in [entry.get("repeat") == "loop"]
            for target, begin, stop in timing.shares(entry, start, end)
        ),
        key=lambda run: (*run[:2], run[3], run[2]),
    )
    lines = {tuple(parts): entries for parts, entries in timelines_of(scene)}
    found: dict[tuple[str | int, ...], str] = {}
    for n, (start, _, target, at) in enumerate(runs):
        entry = lines[tuple(at[:-1])][int(at[-1])]
        drives = ACTIONS[entry["action"]].drives_of(entry)
        for s0, e0, other, before in runs[:n]:
            prev = lines[tuple(before[:-1])][int(before[-1])]
            if other != target or before == at or tuple(at) in found:
                continue
            shared = drives & ACTIONS[prev["action"]].drives_of(prev)
            if shared and (start < e0 - EPS or abs(start - s0) <= EPS):
                msg = f"{entry['action']!r} drives {', '.join(sorted(shared))} of {target!r} while"
                msg += f" {prev['action']!r} (at {s0:g} s) still does"
                loop = "; its loop runs to the scene's end, `repeat: n` stops" * (e0 == math.inf)
                found[tuple(at)] = msg + loop
    return [(list(at), msg) for at, msg in found.items()]


def _crosses(a: Sequence[float], b: Sequence[float], w: float, h: float) -> bool:
    """Whether the straight line from `a` to `b` meets the frame."""
    enter, leave = 0.0, 1.0
    for p, q, size in ((a[0], b[0], w), (a[1], b[1], h)):
        if p == q:
            if not 0 <= p <= size:
                return False
            continue
        near, far = sorted((-p / (q - p), (size - p) / (q - p)))
        enter, leave = max(enter, near), min(leave, far)
    return enter <= leave


def _comes_in(path: Any, w: float, h: float) -> bool:
    """Whether an `along` path shows its element whatever the element's own `at`: a formula
    counts from that place, and a list of points may stay outside the frame."""
    if isinstance(path, list):
        return any(_crosses(a, b, w, h) for a, b in pairwise(path))
    return not (isinstance(path, dict) and "circle" not in path)


def _off_canvas(i: int, scene: Json, default: tuple[int, int], name: str) -> list[Finding]:
    """E-OVERFLOW for each top-level canvas element (no `in`) placed with px `at` whose box
    runs past the design space (a cursor or hand may start off it, and so may what an
    `animate` moves to another `at` or an `along` carries: a leaf blown in from the side)."""
    canvas = scene.get("canvas")
    if not isinstance(canvas, dict):
        return []
    entries = [e for _, tl in timelines_of(scene) for e in tl]
    moved = [e for e in entries if e["action"] == "animate" and "at" in e["to"]]
    travels = {t for e in moved for t in timing.targets_of(e) if isinstance(t, str)}
    dw, dh = canvas.get("size") or default
    moved = [e for e in entries if e["action"] == "along" and _comes_in(e["path"], dw, dh)]
    travels |= {t for e in moved for t in timing.targets_of(e) if isinstance(t, str)}
    # larger than the canvas, so that a moving camera finds no edge of it; what a group holds too
    deep = {
        held
        for el in canvas["elements"]
        if el["type"] == "group" and "depth" in el
        for held in el.get("items", ())
    }
    out: list[Finding] = []
    for j, el in enumerate(canvas["elements"]):
        entry, at = ELEMENTS.get(el["type"]), el.get("at")
        size = list(at[2:]) if at and len(at) == 4 else list(entry.size or ()) if entry else []
        box = [*(at or [])[:2], *size]
        if "_cramped" in el:
            msg = "this text takes the room of the rest of the picture; make it shorter"
            ptr = _pointer(["scenes", i, "canvas", "elements", j])
            out.append(Finding(ptr, "E-OVERFLOW", "error", msg, scene=i))
        if "depth" in el or el.get("id") in deep:
            continue
        if "_bleed" in el:
            continue  # a screenshot meant to run off the picture's edge (shot, promo)
        if "in" in el or "_on" in el or el["type"] in ("cursor", "hand") or len(box) != 4:
            continue  # `_on`: a placed flow's node, scaled to its room on the page
        if el.get("id") in travels:
            continue
        if not all(isinstance(v, int | float) for v in box):
            continue  # "n%" coordinates stay inside by construction
        x, y, w, h = box
        if x < -EDGE or y < -EDGE or x + w > dw + EDGE or y + h > dh + EDGE:
            where = "a canvas without `size`" if "size" not in canvas else "this canvas"
            msg = f"element box [{x:g}, {y:g}, {w:g}, {h:g}] runs past the {dw}x{dh} design"
            msg += f" space ({where} on {name}); move it inside or set canvas `size`"
            if x <= 0 and y <= 0 and x + w >= dw and y + h >= dh:
                msg += "; scenery that is larger on purpose takes `depth: 0`"
            at_ptr = _pointer(["scenes", i, "canvas", "elements", j, "at"])
            out.append(Finding(at_ptr, "E-OVERFLOW", "error", msg, scene=i))
    return out


def _true_to_life(i: int, scene: Json, default: tuple[float, float]) -> list[Finding]:
    """W-SCALE and W-PACE (real.py): sizes side by side, and walks in a hurry."""
    if not isinstance(canvas := scene.get("canvas"), dict):
        return []
    path: list[str | int] = ["scenes", i, "canvas"]
    high = canvas.get("size", default)[1]
    grows = {
        str(name)
        for e in canvas.get("timeline", [])
        if e.get("action") == "animate" and {"at", "scale"} & set(e.get("to", {}))
        for name in (e["target"] if isinstance(e.get("target"), list) else [e.get("target")])
        if "scale" in e["to"] or len(e["to"]["at"]) == 4
    }
    out = [
        Finding(_pointer([*path, "elements", j, "at"]), "W-SCALE", "warning", why, scene=i)
        for j, why in out_of_scale(canvas["elements"], high, grows)
    ]
    for j, entry in enumerate(canvas.get("timeline", [])):
        natural, dur = entry.get("_natural"), entry.get("dur")
        if natural and dur and natural / dur > RUSHED:
            why = (
                f"walks {natural / dur:.1f} times as fast as its `gait` and size would: about"
                f" {natural:.1f} s is natural (what no `dur` gives), or `gait: run`"
            )
            spot = _pointer([*path, "timeline", j, "dur"])
            out.append(Finding(spot, "W-PACE", "warning", why, scene=i))
    return out


def canvas_checks(board: Json) -> list[Finding]:
    """E-DUP-ID, E-TARGET, E-ACTION, E-TIMELINE and E-LAYOUT (`layout.checks`) for a
    schema-valid board, and E-OVERFLOW
    for a canvas element placed past its design space (`presets.design_size` by default)."""
    name = board.get("preset", DEFAULT_PRESET)
    p = of_board(board)
    default = design_size(p) if p else (0, 0)
    out = [f for i, s in enumerate(board["scenes"]) for f in _scene_checks(i, s)]
    out += layout.checks(board)
    if p:
        out += [f for i, s in enumerate(board["scenes"]) for f in _off_canvas(i, s, default, name)]
    out += [f for i, s in enumerate(board["scenes"]) for f in _true_to_life(i, s, default)]
    return out


# Canvas presets (spec §5 "Templates and canvas presets"): a preset scene becomes a canvas
# scene before anything else sees it; `_from` keeps the template, its fields and each
# generated element's sources, for reading time and for pointing findings back.
FROM = "_from"


def _target_keys() -> set[str]:
    keys = {"target"} | {k for e in ELEMENTS.values() for k in e.targets}
    return keys | {k for a in ACTIONS.values() for k in a.targets}


def _generated(pointer: str, name: str, sources: list[dict[str, str]]) -> str:
    """A template field pointer (`/<name>/...`) as the generated element drawing it: an
    element field drawing exactly that field, else the first element drawing a field under
    it; unchanged when none does (so `E-TARGET` reports it)."""
    rel = pointer.removeprefix("/" + name)
    if rel == pointer or (rel and not rel.startswith("/")):
        return pointer
    exact = sorted(
        (field == "", j, field)
        for j, src in enumerate(sources)
        for field, sp in src.items()
        if sp == rel
    )
    if exact:  # a field drawing it, before an element drawn from it
        _, j, field = exact[0]
        return f"/canvas/elements/{j}" + (f"/{field}" if field else "")
    under = (
        j for j, src in enumerate(sources) if any(sp.startswith(rel + "/") for sp in src.values())
    )
    hit = next(under, None)
    return pointer if hit is None else f"/canvas/elements/{hit}"


def _moved(overlays: Any, name: str, sources: list[dict[str, str]], keys: set[str]) -> Any:
    """The overlays with target fields naming the template's fields moved to its elements."""

    def moved(ref: Any) -> Any:
        if isinstance(ref, list):
            return [moved(r) for r in ref]
        return _generated(ref, name, sources) if isinstance(ref, str) else ref

    def move(node: Json) -> Json:
        return {k: moved(v) if k in keys else v for k, v in node.items()}

    if isinstance(overlays, list):
        return [move(e) for e in overlays]
    timeline = (
        {"timeline": [move(e) for e in overlays["timeline"]]} if "timeline" in overlays else {}
    )
    return {**overlays, "elements": [move(e) for e in overlays["elements"]], **timeline}


def expand_board(board: Json, base: Path | None = None) -> Json:
    """A copy of a schema-valid board with each canvas-preset scene expanded to a canvas (a
    `fluid` one in the preset's own shape, its text shrunk to fit unless the board says not);
    overlay targets naming the template's fields are moved onto the generated elements."""
    scenes: list[Json] = []
    keys = _target_keys()
    space = Space.of(of_board(board), base)
    for scene in board["scenes"]:
        name = next(k for k in scene if k in TEMPLATES or k == "canvas")
        expand = TEMPLATES[name].expand if name in TEMPLATES else None
        if expand is None:
            scenes.append(scene)
            continue
        fluid = TEMPLATES[name].fluid
        canvas, sources = fluid(scene[name], space) if fluid else expand(scene[name])
        out = {k: v for k, v in scene.items() if k != name}
        if fluid and "fit" not in board.get("defaults", {}):
            out.setdefault("fit", "shrink")
        out |= {
            "canvas": canvas,
            FROM: {"template": name, "fields": scene[name], "sources": sources},
        }
        if "overlays" in scene:
            out["overlays"] = _moved(scene["overlays"], name, sources, keys)
        scenes.append(out)
    return {**board, "scenes": scenes}


def to_source(board: Json, finding: Finding) -> Finding:
    """The finding at the line its author wrote: `_to_board`'s, then through the board's
    style when it has one (see `kits.source`)."""
    from reelspec import kits

    return kits.source(board.get(kits.KEY), _to_board(board, finding))


def _of_diagram(board: Json, finding: Finding) -> Finding:
    """What is found on a `diagram-piece`, which no author wrote, at its diagram."""
    if finding.scene is None or finding.scene >= len(board["scenes"]):
        return finding
    found = [
        (_pointer(["scenes", finding.scene, *p]), e)
        for p, e in elements_of(board["scenes"][finding.scene])
    ]
    mine = next(
        (e for p, e in found if e.get("type") == "diagram-piece" and _under(finding.pointer, p)),
        None,
    )
    at = next((p for p, e in found if mine and e.get("id") == mine["of"]), None)
    return replace(finding, pointer=at) if at else finding


def _under(pointer: str, base: str) -> bool:
    return pointer == base or pointer.startswith(base + "/")


def _to_board(board: Json, finding: Finding) -> Finding:
    """The finding pointed at the container `items` entry an element came from (see
    `layout.source`), or at the template field behind a generated element (the scene's
    `dur` for `E-TIMELINE`); findings elsewhere are returned unchanged."""
    finding = _of_diagram(board, finding)
    moved = layout.source(board, finding.pointer)
    if moved != finding.pointer:
        return replace(finding, pointer=moved)
    parts = finding.pointer.split("/")
    if len(parts) < 4 or parts[1] != "scenes" or parts[3] != "canvas" or not parts[2].isdigit():
        return finding
    i = int(parts[2])
    src = board["scenes"][i].get(FROM) if i < len(board["scenes"]) else None
    if src is None:
        return finding
    base = f"/scenes/{i}/{src['template']}"
    if finding.code == "E-TIMELINE":
        pointer = f"/scenes/{i}/dur"
    elif len(parts) > 5 and parts[4] == "elements" and parts[5].isdigit():
        m = src["sources"][int(parts[5])]
        field = parts[6] if len(parts) > 6 else ""
        pointer = base + (m[field] + "".join("/" + p for p in parts[7:]) if field in m else m[""])
    else:
        pointer = base
    return replace(finding, pointer=pointer)

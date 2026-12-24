"""Styles (`kit: NAME` in a board): a look and blocks a person reuses in every video.

```
reelspec/kits/my-channel/    in a project (its parts folder); wins over the home one
~/.reelspec/kits/my-channel/ for every project of this computer
  kit.yaml                   look, defaults and blocks (KIT_SCHEMA)
  media/  fonts/             files the style brings
```

- `expand` runs after the vars and before the schema: what follows sees a normal board. The
  style's `preset`, `theme`, `defaults` and `styles` go under the board's own, key by key.
- A block is `{use, params, size, at, elements, timeline, leave}`. Its elements are drawn in a
  space of `size` px; `{{name}}` in them is a param. An element left without its text, picture
  or number (an optional param nobody gave) is dropped, with what targets it.
- As a scene, `{ boxed-note: {text: ...}, dur: 4 }` becomes a `canvas` with the block's own
  elements, centred or at its `at` (px of the style's preset; in a video of another shape it goes
  to the same side of the safe area), started `lead` seconds in (default 0.3).
- As an element, `{id: note, type: boxed-note, text: ..., at: ...}` becomes a `block` element
  that scales the block to its box, holding the block's elements as `note-<id>`. `play` starts
  it (else it starts with the scene), `leave` ends it: the block's `leave` timeline, or a fade.
- `extends: NAME` starts from another style: mappings merge, anything else replaces; a block
  with its own `elements` replaces the whole block.
- Data only: safe YAML, no Python. The style's `media/...` and `fonts/...` become
  `kit:NAME/media/...`, which `file` reads from inside the style's folder and nowhere else.
- `E-KIT`: the style is missing or wrong (at `/kit`, naming its file). `E-BLOCK`: a block is
  used wrongly (at the author's line). `source` points every later finding at the author's
  line too.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from reelspec import parts, presets
from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS
from reelspec.model import BoardError, Finding, _pointer, parse
from reelspec.templates import CANVAS, ID_PATTERN, NUM, POS, STR, TEMPLATES, VAR_TYPES, obj
from reelspec.vars import PLACEHOLDER, _as_number, _typed

Json = dict[str, Any]
Ptr = list[str | int]
PREFIX = "kit:"
FILE = "kit.yaml"
KEY = "_kit"
LOOK = ("preset", "theme", "defaults", "styles")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
OWN_FILE = re.compile(r"(media|fonts)/.+")
PARAM_TYPES = (*VAR_TYPES, "formula", "bool")
LEAD = 0.3  # seconds of a block's scene before it starts
FADE = 0.4  # seconds of a `leave` without a timeline of its own
ROOM = 0.95  # share of the safe area that a block may fill in a video of another shape
FILLS = ("text", "src", "value", "photo")  # an element without the one it was given goes
SCENE_REFS = ("target", "in", "scope")  # fields naming an element, on every type
RELATIONS = ("below", "above", "beside", "near")

_PAIR: Json = {"type": "array", "items": POS, "minItems": 2, "maxItems": 2}
_ENTRIES: Json = {"type": "array", "items": {"type": "object"}}
_PARAM: Json = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "type": {"enum": list(PARAM_TYPES), "default": "text"},
        "required": {"type": "boolean"},
        "default": {"description": "Its value when the author gives none."},
        "options": {"type": "array", "minItems": 1, "description": "The only values it takes."},
        "use": {**STR, "description": "What it is for."},
    },
}
_BLOCK = obj(
    ["elements"],
    use={**STR, "description": "When to use it, and how much text fits."},
    params={
        "type": "object",
        "propertyNames": {"pattern": r"^[A-Za-z_][\w-]*$"},
        "additionalProperties": _PARAM,
    },
    size={**_PAIR, "description": "The [w, h] in px its elements are placed in."},
    at={"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
    lead={"type": "number", "minimum": 0},
    elements={**_ENTRIES, "minItems": 1},
    timeline=_ENTRIES,
    leave=_ENTRIES,
)
KIT_SCHEMA: Json = obj(
    [],
    name=STR,
    version={"const": 1},
    description=STR,
    extends={**STR, "description": "Another style this one starts from."},
    preset=STR,
    theme={"type": ["object", "string"]},
    defaults={"type": "object"},
    styles={"type": ["object", "string"]},
    lead={"type": "number", "minimum": 0},
    blocks={
        "type": "object",
        "propertyNames": {"pattern": ID_PATTERN},
        "additionalProperties": _BLOCK,
    },
)


class KitError(Exception):
    """A style that does not load."""


@dataclass(frozen=True)
class Kit:
    name: str
    folder: Path
    data: Json  # merged over what it `extends`, its own files as `kit:NAME/...`

    @property
    def blocks(self) -> dict[str, Json]:
        return self.data.get("blocks") or {}


def home() -> Path:
    return Path.home() / ".reelspec" / "kits"


def project_dir(base: Path) -> Path | None:
    """The project's styles folder: in the parts folder of its `reelspec.toml`, else the
    nearest `reelspec/kits` from `base` up to the repo root; None when there is neither."""
    config = parts.find_config(base)
    if config is not None:
        folder = parts.folder_of(config)
        return folder / "kits" if folder else None
    for folder in (base.resolve(), *base.resolve().parents):
        if (folder / "reelspec" / "kits").is_dir():
            return folder / "reelspec" / "kits"
        if (folder / ".git").exists():
            return None
    return None


def found(base: Path) -> dict[str, Path]:
    """Every style's folder by name, a project's before the home one of the same name."""
    out: dict[str, Path] = {}
    for root in (project_dir(base), home()):
        for path in sorted(root.glob(f"*/{FILE}")) if root else ():
            if NAME.fullmatch(path.parent.name):
                out.setdefault(path.parent.name, path.parent)
    return out


def file(base: Path, ref: str) -> tuple[Path | None, str] | None:
    """`kit:NAME/path` as a file inside that style's folder, or None and why; None for a ref
    that is not a style's."""
    if not ref.startswith(PREFIX):
        return None
    name, _, rel = ref.removeprefix(PREFIX).partition("/")
    folder = found(base).get(name)
    if folder is None:
        return None, f"no style {name!r}"
    try:
        path = (folder / rel).resolve()
    except (OSError, ValueError, RuntimeError):
        return None, f"not a file path: {ref!r}"
    if not path.is_relative_to(folder.resolve()):
        return None, f"outside the style's folder: {rel}"
    return (path, "") if path.is_file() else (None, f"file not found in style {name}: {rel}")


@cache
def _validator() -> Draft202012Validator:
    return Draft202012Validator(KIT_SCHEMA)


def _owned(node: Any, name: str, key: str = "") -> Any:
    """The style's own `media/...` and `fonts/...` as `kit:NAME/...`; shown text stays."""
    if isinstance(node, dict):
        return {k: _owned(v, name, k) for k, v in node.items()}
    if isinstance(node, list):
        return [_owned(v, name, key) for v in node]
    if isinstance(node, str) and key not in ("text", "use") and OWN_FILE.fullmatch(node):
        return f"{PREFIX}{name}/{node}"
    return node


def merge(under: Any, over: Any) -> Any:
    """`over` on `under`: mappings key by key, anything else replaced."""
    if not isinstance(under, dict) or not isinstance(over, dict):
        return over
    return under | {k: merge(under[k], v) if k in under else v for k, v in over.items()}


def _extended(parent: Json, data: Json) -> Json:
    out: Json = merge(parent, data)
    for name, block in (data.get("blocks") or {}).items():
        if "elements" in block:
            out["blocks"][name] = block
    return out


def reserved() -> set[str]:
    """Names a param cannot take: fields every element has."""
    return {"type", "id", "at", "in", "slot", "skin", "class", "variant", "style", "side", "gap",
            "align", *RELATIONS}  # fmt: skip


def _load(name: str, base: Path, seen: tuple[str, ...]) -> Kit:
    if name in seen:
        raise KitError(f"style {name!r} extends itself: {' -> '.join((*seen, name))}")
    all_kits = found(base)
    if name not in all_kits:
        known = ", ".join(all_kits) or "none yet; `reelspec kit new NAME` makes one"
        raise KitError(f"no style {name!r}; styles: {known}")
    folder = all_kits[name]
    path = folder / FILE
    try:
        data = parse(path) or {}
    except BoardError as exc:
        raise KitError(f"{path}: {exc.findings[0].message}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise KitError(f"{path} does not load: {exc}") from exc
    if isinstance(data, dict) and isinstance(parent := data.get("extends"), str):
        under = _load(parent, base, (*seen, name)).data
        data = _extended(under, _owned({k: v for k, v in data.items() if k != "extends"}, name))
    else:
        data = _owned(data, name)
    error = next(iter(_validator().iter_errors(data)), None)
    if error is not None:
        raise KitError(f"{path} {_pointer(list(error.absolute_path)) or '/'}: {error.message}")
    for block, spec in data.get("blocks", {}).items():
        if block in ELEMENTS or block in TEMPLATES or block == CANVAS:
            raise KitError(f"{path}: block {block!r} has the name of a built-in; rename it")
        if taken := reserved() & set(spec.get("params", {})):
            msg = f"param {min(taken)!r} is a field of every element; rename it"
            raise KitError(f"{path}: block {block}: {msg}")
    return Kit(name, folder, data)


def load(name: Any, base: Path) -> Kit:
    """The style `name` as a board in `base` sees it; KitError when it does not load."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise KitError(f"a style's name is letters, digits, - and _, got {name!r}")
    return _load(name, base, ())


# --- filling a block -----------------------------------------------------------------

_GONE = object()  # a param without a value


def _wrong(value: Any, spec: Json) -> tuple[Any, str]:
    """The value as its param's type takes it, and why it does not fit ('' when it does)."""
    kind = spec.get("type", "text")
    if "options" in spec and value not in spec["options"]:
        return value, f"{value!r} is not one of {', '.join(map(str, spec['options']))}"
    if isinstance(value, str) and PLACEHOLDER.search(value):
        return value, ""  # a board var not filled yet
    if kind == "number":
        num = _as_number(value)
        return (value, f"{value!r} is not a number") if num is None else (num, "")
    if kind == "bool":
        return value, "" if isinstance(value, bool) else f"{value!r} is not true or false"
    if kind == "list":
        if isinstance(value, list):
            return value, ""
        return value, f"{value!r} is not a list"
    value, why = _typed(value, {"type": "text" if kind == "formula" else kind})
    return (str(value) if not why else value), why or ""


def _values(name: str, block: Json, given: Json, at: Ptr, err: "Err") -> Json:
    """Every param's value: given, else default, else `_GONE`; E-BLOCK for wrong ones."""
    specs: Json = block.get("params", {})
    out: Json = {}
    for key in given:
        if key not in specs:
            takes = ", ".join(specs) or "nothing"
            err([*at, key], f"block {name} has no {key!r}; it takes {takes}")
    for key, spec in specs.items():
        value = given.get(key, spec.get("default"))
        if value is None:
            if spec.get("required"):
                hint = f" ({spec['use']})" if "use" in spec else ""
                err([*at, key], f"block {name} needs {key!r}{hint}")
            out[key] = _GONE
            continue
        out[key], why = _wrong(value, spec)
        if why:
            err([*at, key], f"block {name}, {key}: {why}")
    return out


def _fill(node: Any, values: Json, path: str, origin: dict[str, str]) -> Any:
    """`node` with its params; `origin` learns which field (pointer) shows which param."""
    if isinstance(node, dict):
        pairs = ((k, _fill(v, values, f"{path}/{k}", origin)) for k, v in node.items())
        return {k: v for k, v in pairs if v is not _GONE}
    if isinstance(node, list):
        filled = [_fill(v, values, f"{path}/{i}", origin) for i, v in enumerate(node)]
        return [v for v in filled if v is not _GONE]
    if not isinstance(node, str):
        return node
    whole = PLACEHOLDER.fullmatch(node.strip())
    for name in PLACEHOLDER.findall(node):
        if name in values:
            origin.setdefault(path, name)
    if whole and whole[1] in values:
        return values[whole[1]]
    return PLACEHOLDER.sub(
        lambda m: (
            m[0] if m[1] not in values else "" if values[m[1]] is _GONE else str(values[m[1]])
        ),
        node,
    )


def _walk(els: list[Any]) -> list[Json]:
    """Every element of a list, those in containers' `items` too."""
    out: list[Json] = []
    for el in els:
        if isinstance(el, dict):
            out += [el, *_walk(el["items"] if _holds_elements(el) else [])]
    return out


def _holds_elements(el: Json) -> bool:
    items = el.get("items")
    return isinstance(items, list) and any(isinstance(i, dict) and "type" in i for i in items)


def _undefined(block: Json, values: Json) -> list[str]:
    used: set[str] = set()

    def look(node: Any) -> None:
        if isinstance(node, str):
            used.update(PLACEHOLDER.findall(node))
        for v in (
            node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
        ):
            look(v)

    look([block["elements"], block.get("timeline"), block.get("leave")])
    return sorted(used - set(values))


@dataclass
class _Made:
    """A block filled in: its elements and timelines, and where each field came from."""

    elements: list[Json]
    timeline: list[Json]
    leave: list[Json]
    origin: dict[str, str]  # pointer in {elements, timeline, leave} -> param
    gone: set[str] = field(default_factory=set)


def _make(name: str, block: Json, given: Json, at: Ptr, err: "Err") -> _Made:
    values = _values(name, block, given, at, err)
    for lost in _undefined(block, values):
        err(["kit"], f"block {name} uses {{{{{lost}}}}}, which is not one of its params")
    origin: dict[str, str] = {}
    gone: set[str] = set()

    def lacks(raw: Json, el: Json) -> bool:
        return any(k in raw and k not in el for k in FILLS)

    def keep(raws: list[Any], els: list[Any]) -> list[Any]:
        """The elements that still have what they show (each `raw` beside its filled one)."""
        out = []
        for raw, el in zip(raws, els, strict=True):
            if isinstance(el, dict) and lacks(raw, el):
                gone.update(e["id"] for e in _walk([el]) if "id" in e)
                continue
            if isinstance(el, dict) and _holds_elements(raw):
                el["items"] = keep(raw["items"], el["items"])
            out.append(el)
        return out

    elements = _fill(block["elements"], values, "/elements", origin)
    texts = {e["id"]: e.get("text") for e in _walk(elements) if isinstance(e.get("id"), str)}
    size = len(elements)
    elements = keep(block["elements"], elements)
    if gone or len(elements) != size:  # what pointed at a dropped element goes too
        elements = [e for e in elements if not gone & _named(e)]
        origin = {}
    lines: list[list[Json]] = []
    for key in ("timeline", "leave"):
        entries = _fill(block.get(key, []), values, f"/{key}", origin)
        lines.append([_paced(e, texts) for e in entries if e.get("target") not in gone])
    return _Made(elements, lines[0], lines[1], origin, gone)


def _named(el: Json) -> set[str]:
    """The ids an element cannot do without: its targets' and ends'."""
    return {str(el[k]).split(".")[0].split("#")[0] for k in _refs(el) if isinstance(el.get(k), str)}


def _paced(entry: Json, texts: dict[str, Any]) -> Json:
    """`cps` on an element's own text as the seconds it takes."""
    text, cps = texts.get(str(entry.get("target"))), _as_number(entry.get("cps"))
    if not cps or cps <= 0 or "dur" in entry or "text" in entry or not isinstance(text, str):
        return entry
    out = {k: v for k, v in entry.items() if k != "cps"}
    return out | {"dur": round(len(text) / cps, 2)}


def _refs(el: Json) -> tuple[str, ...]:
    """An element's fields that name another."""
    entry = ELEMENTS.get(str(el.get("type")))
    ends = ("from", "to") if el.get("type") == "connector" else ()
    return tuple(dict.fromkeys((*SCENE_REFS, *RELATIONS, *(entry.targets if entry else ()), *ends)))


def _renamed(ref: Any, ids: set[str], prefix: str) -> Any:
    """`id`, `id.port` or `id#part` under the block's own name."""
    if isinstance(ref, list):
        return [_renamed(r, ids, prefix) for r in ref]
    if isinstance(ref, str) and re.split(r"[.#]", ref, maxsplit=1)[0] in ids:
        return prefix + ref
    return ref


def _prefix(made: _Made, prefix: str) -> None:
    """Every id of the block, and every field naming one, under `prefix`."""
    els = _walk(made.elements)
    ids = {e["id"] for e in els if isinstance(e.get("id"), str)}
    for el in els:
        for key in _refs(el):
            if key in el:
                el[key] = _renamed(el[key], ids, prefix)
        if isinstance(el.get("align"), dict):
            el["align"] = {k: _renamed(v, ids, prefix) for k, v in el["align"].items()}
        if el.get("type") == "group" and isinstance(el.get("items"), list):
            el["items"] = _renamed(el["items"], ids, prefix)
        if "id" in el:
            el["id"] = prefix + str(el["id"])
    for entry in [*made.timeline, *made.leave]:
        action = ACTIONS.get(str(entry.get("action")))
        for key in ("target", "path", *(action.targets if action else ())):
            if key in entry:
                entry[key] = _renamed(entry[key], ids, prefix)


def _later(entries: list[Json], by: float) -> list[Json]:
    """The entries `by` seconds later; a `+s` stays after the one before it."""
    out = []
    for i, entry in enumerate(entries):
        at = entry.get("at")
        if isinstance(at, str) and at.startswith("+") and i == 0:
            at = _as_number(at[1:])
        if isinstance(at, int | float) and not isinstance(at, bool):
            entry = entry | {"at": round(at + by, 3)}
        out.append(entry)
    return out


def _delay(els: list[Json], by: float) -> None:
    """Elements that time themselves (`start`) start `by` seconds later."""
    for el in _walk(els) if by else ():
        entry = ELEMENTS.get(str(el.get("type")))
        if entry and "start" in entry.schema.get("properties", {}):
            start = _as_number(el.get("start", 0))
            if start is not None:
                el["start"] = round(start + by, 3)


# --- expanding a board ---------------------------------------------------------------

Err = Callable[[Ptr, str], None]


@dataclass
class _Scene:
    """One scene being expanded: `lines` maps a pointer below it to the author's (and what to
    say about the part of the block it is, '' when it is the author's own)."""

    kit: Kit
    at: Ptr
    err: Err
    lines: list[tuple[str, str, str]] = field(default_factory=list)

    def tell(self, new: str, old: str, what: str = "") -> None:
        self.lines.append((new, old, what))

    def fields(self, made: _Made, name: str, spots: dict[str, str], old: str) -> None:
        """Where each part of a block came from: `spots` maps its pointers to the scene's."""
        for here, there in spots.items():
            at = here.split("/")
            what = f"block {name}"
            if at[1] == "elements" and len(at) == 3:
                eid = made.elements[int(at[2])].get("id")
                what += f", its {eid}" if eid else ""
            self.tell(there, old, what)
            for ptr, param in made.origin.items():
                if ptr.startswith(here + "/"):
                    self.tell(there + ptr[len(here) :], f"{old}/{param}", what)


def _box(kit: Kit, block: Json, board: Json, base: Path) -> tuple[list[int] | None, int, int]:
    """A block's scene: the canvas `size` (None: the preset's own) and the block's corner."""
    (dw, dh), (left, top, sw, sh) = _design(board.get("preset"), base)
    (kw, kh), _ = _design(kit.data.get("preset", board.get("preset")), base)
    w, h = block.get("size", (kw, kh))
    x, y = block.get("at", ((kw - w) / 2, (kh - h) / 2))
    if abs(kw / kh - dw / dh) < 0.01:
        size = None if (kw, kh) == (dw, dh) else [kw, kh]
        return size, round(x), round(y)
    k = max(1.0, w / (ROOM * sw), h / (ROOM * sh))  # the canvas grows until the block fits
    fx = x / (kw - w) if kw != w else 0.5
    fy = y / (kh - h) if kh != h else 0.5
    ox, oy = left * k + fx * (sw * k - w), top * k + fy * (sh * k - h)
    return ([round(dw * k), round(dh * k)] if k > 1 else None), round(ox), round(oy)


def _design(name: Any, base: Path) -> tuple[tuple[int, int], tuple[float, float, float, float]]:
    """A preset's design px and, in them, its safe area as [x, y, w, h]; a project's preset
    too, and the default one for a name that is unknown."""
    name = name if isinstance(name, str) else presets.DEFAULT_PRESET
    part = parts.load_project(base).get("preset", name)
    try:
        own = {presets.OWN: presets.own_entry(name, part.entry, part.source)} if part else {}
        preset = presets.of_board({"preset": name, **own})
    except (KeyError, TypeError, ValueError):
        preset = None  # reported when the board's preset is read
    preset = preset or presets.preset(presets.DEFAULT_PRESET)
    w, h = presets.design_size(preset)
    k = w / preset.size[0]
    top, right, bottom, left = (v * k for v in preset.safe_area)
    return (w, h), (left, top, w - left - right, h - top - bottom)


def _moved(made: _Made, by: tuple[int, int], size: tuple[float, float]) -> None:
    """Every place the block gives in its own px (`at`, points, regions) moved by `by`."""

    def move(at: Any) -> Any:
        if not isinstance(at, list) or len(at) not in (2, 4):
            return at
        out = []
        for i, v in enumerate(at):
            share = re.fullmatch(r"(-?\d+(?:\.\d+)?)%", v) if isinstance(v, str) else None
            v = float(share[1]) / 100 * size[i % 2] if share else v
            if isinstance(v, bool) or not isinstance(v, int | float):
                return at
            out.append(v + by[i] if i < 2 else v)
        return out

    for el in made.elements:
        for key in ("at", *_refs(el)) if "in" not in el else _refs(el):
            if key in el:
                el[key] = move(el[key])
    held = {e.get("id") for e in made.elements if "in" in e}
    for entry in made.timeline:
        action, to = ACTIONS.get(str(entry.get("action"))), entry.get("to")
        for key in action.targets if action else ():
            if key in entry:
                entry[key] = move(entry[key])
        if isinstance(to, dict) and "at" in to and entry.get("target") not in held:
            entry["to"] = to | {"at": move(to["at"])}


def _as_scene(sc: _Scene, scene: Json, name: str, board: Json, base: Path) -> Json:
    block, given = sc.kit.blocks[name], scene[name]
    given = {} if given is None else given
    if not isinstance(given, dict):
        sc.err([*sc.at, name], f"block {name} takes its params as a mapping, got {given!r}")
        given = {}
    made = _make(name, block, given, [*sc.at, name], sc.err)
    size, ox, oy = _box(sc.kit, block, board, base)
    lead: float = {"lead": LEAD, **sc.kit.data, **block}["lead"]
    _moved(made, (ox, oy), block.get("size") or _design(board.get("preset"), base)[0])
    _delay(made.elements, lead)
    canvas: Json = {"elements": made.elements, "timeline": _later(made.timeline, lead)}
    if size:
        canvas["size"] = size
    spots = {f"/elements/{j}": f"/canvas/elements/{j}" for j in range(len(made.elements))}
    spots |= {f"/timeline/{j}": f"/canvas/timeline/{j}" for j in range(len(made.timeline))}
    sc.tell("/canvas", f"/{name}", f"block {name}")
    sc.fields(made, name, spots, f"/{name}")
    return {k: v for k, v in scene.items() if k != name} | {CANVAS: canvas}


def _seconds(entries: list[Json], at: Any) -> float:
    """When an entry at `at`, after these, starts."""
    from reelspec.canvas import resolve_at

    try:
        return resolve_at([*entries, {"at": at, "action": "play"}])[-1][0]
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return 0.0  # a broken entry, which the schema reports


@dataclass
class _Use:
    """A block used as an element."""

    name: str
    made: _Made
    old: str  # the author's element
    first: int = 0  # its elements' place in the layer's list
    played: bool = False


def _layer(sc: _Scene, part: Any, path: str, bare: str) -> Any:
    """A canvas or overlay part with its block elements expanded. `bare`: the pointer of the
    author's list when overlays are given as a plain list of elements."""
    els = part.get("elements") if isinstance(part, dict) else part
    blocks = sc.kit.blocks
    if not isinstance(els, list) or not any(e.get("type") in blocks for e in _walk(els)):
        return part
    taken = {e["id"] for e in _walk(els) if isinstance(e.get("id"), str)}
    uses: dict[str, _Use] = {}
    added: list[Json] = []

    def swap(items: list[Any], old: str) -> list[Any]:
        out = []
        for j, el in enumerate(items):
            here = f"{old}/{j}"
            if isinstance(el, dict) and _holds_elements(el):
                el = el | {"items": swap(el["items"], f"{here}/items")}
            out.append(one(el, here) if isinstance(el, dict) and el.get("type") in blocks else el)
        return out

    def one(el: Json, old: str) -> Json:
        name = el["type"]
        block = blocks[name]
        eid, n = el.get("id"), 2
        if not isinstance(eid, str):
            eid = name
            while eid in taken:
                eid, n = f"{name}-{n}", n + 1
            taken.add(eid)
        given = {k: v for k, v in el.items() if k not in reserved()}
        ptr: Ptr = [*sc.at, *(int(p) if p.isdigit() else p for p in old.split("/")[1:])]
        made = _make(name, block, given, ptr, sc.err)
        _prefix(made, f"{eid}-")
        held = {i for e in _walk(made.elements) if e.get("type") == "group" for i in e["items"]}
        for child in made.elements:
            if "in" not in child and child.get("id") not in held:
                child["in"] = eid
        uses[eid] = _Use(name, made, old, len(els) + len(added))
        added.extend(made.elements)
        size = block.get("size") or _design(sc.kit.data.get("preset"), sc.kit.folder)[0]
        common = {k: v for k, v in el.items() if k in reserved()}
        return common | {"type": "block", "id": eid, "size": list(size)}

    out = [*swap(els, bare), *added]
    timeline = part.get("timeline") if isinstance(part, dict) else None
    entries = _timeline(sc, timeline if isinstance(timeline, list) else [], path, uses)
    if bare != f"{path}/elements":
        sc.tell(f"{path}/elements", bare)
    for use in uses.values():
        n = len(use.made.elements)
        spots = {f"/elements/{j}": f"{path}/elements/{use.first + j}" for j in range(n)}
        sc.fields(use.made, use.name, spots, use.old)
    rest = {k: v for k, v in part.items()} if isinstance(part, dict) else {}
    return rest | {"elements": out} | ({"timeline": entries} if entries else {})


def _timeline(sc: _Scene, entries: list[Any], path: str, uses: dict[str, _Use]) -> list[Json]:
    """The author's timeline with each `play` and `leave` as the block's own entries; a block
    without a `play` starts with the scene."""
    out: list[Any] = []
    playing = {
        e.get("target") for e in entries if isinstance(e, dict) and e.get("action") == "play"
    }
    for eid, use in uses.items():
        if eid not in playing:
            for j, _ in enumerate(use.made.timeline):
                sc.tell(f"{path}/timeline/{len(out) + j}", use.old, f"block {use.name}")
            out += _later(use.made.timeline, 0)
    for j, entry in enumerate(entries):
        old = f"{path}/timeline/{j}"
        at: Ptr = [*sc.at, *path.split("/")[1:], "timeline", j]
        action = entry.get("action") if isinstance(entry, dict) else None
        if action not in ("play", "leave"):
            sc.tell(f"{path}/timeline/{len(out)}", old)
            out.append(entry)
            continue
        if entry.get("target") not in uses:
            has = ", ".join(uses) or "none here"
            sc.err([*at, "target"], f"{action} takes a block of this scene ({has})")
            continue
        for key in sorted(set(entry) - {"at", "target", "action"}):
            sc.err([*at, key], f"{action} takes no {key!r}")
        eid = entry["target"]
        use = uses[eid]
        when = _seconds(out, entry.get("at", 0))
        if action == "play":
            if use.played:
                sc.err(at, f"block {eid!r} plays once; add a second one to play it again")
                continue
            use.played = True
            _delay(use.made.elements, when)
            new = [{"at": when, "target": eid, "action": "fade-in", "dur": 0}] if when else []
            new += _later(use.made.timeline, when)
        elif use.made.leave:
            new = _later(use.made.leave, when)
        else:
            new = [{"at": when, "target": eid, "action": "fade-out", "dur": FADE}]
        for n in range(len(new)):
            sc.tell(f"{path}/timeline/{len(out) + n}", old, f"block {use.name}")
        out += new
    return out


def expand(board: Any, base: Path) -> tuple[Any, Json | None, list[Finding]]:
    """The board without blocks, over its style's look; what `source` needs to point findings
    back (attach it as `board[KEY]`), None for a board without `kit`; and the findings."""
    if not isinstance(board, dict) or "kit" not in board:
        return board, None, []
    findings: list[Finding] = []

    def err(at: Ptr, message: str) -> None:
        scene = at[1] if at[:1] == ["scenes"] and isinstance(at[1], int) else None
        code = "E-KIT" if at == ["kit"] else "E-BLOCK"
        findings.append(Finding(_pointer(at), code, "error", message, scene=scene))

    try:
        kit = load(board["kit"], base)
    except KitError as exc:
        err(["kit"], str(exc))
        return board, None, findings
    own = {k: board[k] for k in LOOK if k in board}
    out = {k: v for k, v in kit.data.items() if k in LOOK} | board
    out |= {k: merge(kit.data[k], board[k]) for k in LOOK if k in board and k in kit.data}
    lines: dict[int, list[tuple[str, str, str]]] = {}
    scenes: list[Any] = []
    for i, scene in enumerate(board["scenes"] if isinstance(board.get("scenes"), list) else []):
        if isinstance(scene, dict):
            sc = _Scene(kit, ["scenes", i], err)
            used = [k for k in scene if k in kit.blocks]
            if len(used) == 1 and not any(k in TEMPLATES or k == CANVAS for k in scene):
                scene = _as_scene(sc, scene, used[0], out, base)
            elif isinstance(scene.get(CANVAS), dict):
                canvas = _layer(sc, scene[CANVAS], "/canvas", "/canvas/elements")
                scene = scene | {CANVAS: canvas}
            if "overlays" in scene:
                over = scene["overlays"]
                bare = "/overlays" if isinstance(over, list) else "/overlays/elements"
                scene = scene | {"overlays": _layer(sc, over, "/overlays", bare)}
            lines[i] = sorted(sc.lines, key=lambda x: -len(x[0]))
        scenes.append(scene)
    if scenes:
        out["scenes"] = scenes
    notes: Json = {"own": own, "name": kit.name, "blocks": list(kit.blocks)}
    durs = [i for i, s in enumerate(scenes) if isinstance(s, dict) and "dur" in s]
    return out, notes | {"scenes": lines, "durs": durs, "file": str(kit.folder / FILE)}, findings


def look(board: Any, base: Path) -> Any:
    """The board over its style's look alone (its scenes untouched), for the verbs that read
    or change the look; as it is when it has no style that loads."""
    if not isinstance(board, dict) or "kit" not in board:
        return board
    try:
        kit = load(board["kit"], base)
    except KitError:
        return board
    out = {k: v for k, v in kit.data.items() if k in LOOK} | board
    return out | {k: merge(kit.data[k], board[k]) for k in LOOK if k in board and k in kit.data}


def _has(doc: Any, keys: list[str]) -> bool:
    for key in keys:
        if not isinstance(doc, dict) or key not in doc:
            return isinstance(doc, list)
        doc = doc[key]
    return True


def source(notes: Json | None, finding: Finding) -> Finding:
    """The finding at the author's own line: the block they used, or the param at fault, or
    `/kit` for a look the style sets."""
    if notes is None:
        return finding
    keys = finding.pointer.split("/")[1:]
    if keys and keys[0] in LOOK and not _has(notes["own"], keys):
        where = "" if finding.severity == "info" else f" ({notes['file']})"
        return replace(finding, pointer="/kit", message=finding.message + where)
    if len(keys) < 2 or keys[0] != "scenes" or not keys[1].isdigit():
        return finding
    i = int(keys[1])
    head, rest = f"/scenes/{i}", "".join("/" + k for k in keys[2:])
    message = finding.message
    if finding.code == "E-SCHEMA" and "; templates: " in message or finding.code == "E-ELEMENT":
        message += f"; blocks of {notes['name']}: {', '.join(notes['blocks']) or 'none'}"
    for new, old, what in notes["scenes"].get(i, ()):
        if rest != new and not rest.startswith(new + "/"):
            continue
        if not what:
            return replace(finding, pointer=head + old + rest[len(new) :], message=message)
        if finding.code == "E-TIMELINE" and new.startswith("/canvas") and i in notes["durs"]:
            own_scene = not old.startswith(("/canvas", "/overlays"))
            old = "/dur" if own_scene else old
        return replace(finding, pointer=head + old, message=f"{message} ({what})")
    return replace(finding, message=message)

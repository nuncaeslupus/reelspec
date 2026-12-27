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
- Data only: safe YAML, no Python. A file the style names (`media/logo.svg`) becomes
  `kit:NAME/media/logo.svg`, which `file` reads from the style's folder and nowhere else.
- The blocks of the starter style (`shipped`) work in every board, with or without `kit`, in the
  board's own look; a style's block of the same name goes before.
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
from reelspec.layout import ROOTS
from reelspec.model import BoardError, Finding, _pointer, parse, within
from reelspec.placing import in_words, place
from reelspec.templates import (
    CANVAS,
    ID_PATTERN,
    NUM,
    POS,
    RELATIVE_AT,
    STR,
    TEMPLATES,
    VAR_TYPES,
    obj,
)
from reelspec.timing import targets_of
from reelspec.variants import VARIANTS, use_variants
from reelspec.vars import PLACEHOLDER, _as_number, _typed

Json = dict[str, Any]
Ptr = list[str | int]
PREFIX = "kit:"
FILE = "kit.yaml"
KEY = "_kit"
STARTER = Path(__file__).parent / "starter" / FILE
FRAME = "_frame"  # on a block: the box its places in words are in
IN_BOARD = "_board"  # on a block that the board itself defines
MADE_FOR = "_preset"  # on a shipped block: the preset its `size` and `at` are px of
LOOK = ("preset", "theme", "defaults", "styles", "variants")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
OWN_DIR = re.compile(r"(\./)?(media|fonts)/.+\.\w+")
A_FILE = re.compile(  # a path to something reelspec reads, and no url
    r"(?![a-z]+:)[^\n]+\.(png|jpe?g|gif|webp|svg|avif|mp4|mov|webm|m4v|mkv|woff2?|ttf|otf|html?|txt"
    r"|json|ya?ml)",
    re.IGNORECASE,
)
BOX = "box:"  # a target in a picture: `box:media/a.png#name`
FILE_KEYS = ("src", "logo", "logos", "photo", "avatar", "before", "after", "extends", "palette")
PARAM_TYPES = (*VAR_TYPES, "formula", "bool")
LEAD = 0.3  # seconds of a block's scene before it starts
FADE = 0.4  # seconds of a `leave` without a timeline of its own
ROOM = 0.95  # share of the safe area that a block may fill in a video of another shape
FILLS = ("text", "src", "value", "photo")  # an element without the one it was given goes
ON_WHOLE = ("mask", "depth", "filter", "blend")  # of any element, a block too
SCENE_REFS = ("target", "in", "scope")  # fields naming an element, on every type
RELATIONS = ("below", "above", "beside", "near")
WHOLE = ("layout", "bg")  # a canvas's own fields, for a block that is a whole one
PLACED = {"at", *RELATIONS}  # fields that give an element its place
UNPLACED = ("group", "connector", "cursor", "hand", "footnote")  # place themselves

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
        "example": {"description": "Its value in the style's picture (`reelspec kit show`)."},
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
    at={
        "anyOf": [
            {"type": "array", "items": NUM, "minItems": 2, "maxItems": 2},
            {"const": "fill"},
        ],
        "description": "Its corner in a scene of its own (else centred); `fill`: it is the whole"
        " canvas there.",
    },
    layout={"enum": list(ROOTS), "description": "The canvas `layout` of an `at: fill` block."},
    bg={"type": ["object", "string"], "description": "The canvas `bg` of an `at: fill` block."},
    lead={"type": "number", "minimum": 0},
    elements={**_ENTRIES, "minItems": 1},
    timeline=_ENTRIES,
    leave=_ENTRIES,
)
BLOCKS: Json = {
    "type": "object",
    "propertyNames": {"pattern": ID_PATTERN},
    "additionalProperties": _BLOCK,
}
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
    variants=VARIANTS,
    lead={"type": "number", "minimum": 0},
    blocks=BLOCKS,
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
    folders = (f / "reelspec" / "kits" for f in parts.climb(base))
    return next((f for f in folders if f.is_dir()), None)


def found(base: Path, at_home: bool = False) -> dict[str, Path]:
    """Every style's folder by name, a project's before the home one of the same name;
    `at_home`: only the ones there, as every other project sees them."""
    out: dict[str, Path] = {}
    for root in (None if at_home else project_dir(base), home()):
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
def _validator(whole: bool = True) -> Draft202012Validator:
    """Of a style; `whole` off, of one that `extends` another, whose blocks may be partial."""
    if whole:
        return Draft202012Validator(KIT_SCHEMA)
    block = {k: v for k, v in _BLOCK.items() if k != "required"}
    props = KIT_SCHEMA["properties"]
    blocks = props["blocks"] | {"additionalProperties": block}
    return Draft202012Validator(KIT_SCHEMA | {"properties": props | {"blocks": blocks}})


def _own(ref: str, kit: str) -> str:
    """A file path a style gives as `kit:NAME/...`: read from the style's folder and never
    from the video's."""
    ours = A_FILE.fullmatch(ref) or OWN_DIR.fullmatch(ref)
    return f"{PREFIX}{kit}/{ref.removeprefix('./')}" if ours else ref


def _own_look(node: Any, folder: Path, key: str = "") -> Any:
    """The files of a style's look: its theme's fonts, palette, logo, background."""
    if isinstance(node, dict):
        return {k: _own_look(v, folder, k) for k, v in node.items()}
    if isinstance(node, list):
        return [_own_look(v, folder, key) for v in node]
    if not isinstance(node, str) or _own(node, folder.name) == node:
        return node
    ours = key in FILE_KEYS or OWN_DIR.fullmatch(node) or (folder / node).is_file()
    return _own(node, folder.name) if ours else node


def own_theme(theme: Any, ref: str, base: Path) -> Any:
    """What the theme file `ref` holds; the files it names are the style's when it is."""
    folder = found(base).get(ref.removeprefix(PREFIX).partition("/")[0])
    return _own_look(theme, folder) if ref.startswith(PREFIX) and folder else theme


class _Text(str):
    """A string that a style wrote; the others in a filled block are the video's."""

    kit: str


def _text(value: str, kit: str) -> _Text:
    out = _Text(value)
    out.kit = kit
    return out


def _signed(node: Any, kit: str) -> Any:
    """`node` with each string as the style's, so that it is known once a block is filled."""
    if isinstance(node, dict):
        return {k: _signed(v, kit) for k, v in node.items()}
    if isinstance(node, list):
        return [_signed(v, kit) for v in node]
    return _text(node, kit) if isinstance(node, str) else node


def filed(node: Any, key: str = "") -> Any:
    """A filled block with the style's files as `kit:NAME/...`: only the fields that name a
    file, as every other string is shown."""
    if isinstance(node, dict):
        return {k: filed(v, k) for k, v in node.items()}
    if isinstance(node, list):
        return [filed(v, key) for v in node]
    if isinstance(node, _Text):
        if node.startswith(BOX) and "#" in node:
            image, sep, name = node.removeprefix(BOX).partition("#")
            return BOX + _own(image, node.kit) + sep + name
        return _own(str(node), node.kit) if key in FILE_KEYS else str(node)
    return node


def merge(under: Any, over: Any) -> Any:
    """`over` on `under`: mappings key by key, anything else replaced."""
    if not isinstance(under, dict) or not isinstance(over, dict):
        return over
    return under | {k: merge(under[k], v) if k in under else v for k, v in over.items()}


def _looks(kit: Json, board: Json) -> Json:
    """The board over the style's look, key by key. A theme the board names replaces the
    style's; one the style names is what the board's own keys change."""
    out = {k: v for k, v in kit.items() if k in LOOK} | board
    for key in LOOK:
        if key in board and key in kit:
            under = kit[key]
            if key == "theme" and isinstance(under, str) and isinstance(board[key], dict):
                under = {"extends": under}
            out[key] = merge(under, board[key])
    return out


def _extended(parent: Json, data: Json) -> Json:
    out: Json = merge(parent, data)
    for name, block in (data.get("blocks") or {}).items():
        if isinstance(block, dict) and "elements" in block:
            out["blocks"][name] = block
    return out


def reserved() -> set[str]:
    """Names a param cannot take: fields every element has."""
    return {"type", "id", "at", "in", "slot", "skin", "class", "variant", "style", "side", "gap",
            "align", *RELATIONS}  # fmt: skip


def _load(name: str, base: Path, at_home: bool, seen: tuple[str, ...]) -> Kit:
    if name in seen:
        raise KitError(f"style {name!r} extends itself: {' -> '.join((*seen, name))}")
    all_kits = found(base, at_home)
    if name not in all_kits:
        known = ", ".join(all_kits) or "none yet; `reelspec kit new NAME` makes one"
        raise KitError(f"no style {name!r}; styles: {known}")
    folder = all_kits[name]
    path = folder / FILE
    if not within(folder, path):
        raise KitError(f"{path} links outside the style's folder")
    try:
        data = parse(path) or {}
    except BoardError as exc:
        raise KitError(f"{path}: {exc.findings[0].message}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise KitError(f"{path} does not load: {exc}") from exc
    parent = data.get("extends") if isinstance(data, dict) else None

    def valid(whole: bool) -> None:
        error = next(iter(_validator(whole).iter_errors(data)), None)
        if error is not None:
            where = _pointer(list(error.absolute_path)) or "/"
            raise KitError(f"{path} {where}: {error.message}")

    valid(whole=parent is None)
    data = {k: _own_look(v, folder) if k in LOOK else v for k, v in data.items() if k != "extends"}
    if "blocks" in data:
        data["blocks"] = _signed(data["blocks"], name)
    if parent is not None:
        data = _extended(_load(parent, base, at_home, (*seen, name)).data, data)
        valid(whole=True)
    for block, spec in data.get("blocks", {}).items():
        if wrong := _misnamed(block, spec):
            raise KitError(f"{path}: {wrong}")
    return Kit(name, folder, data)


def _misnamed(block: str, spec: Json) -> str:
    """What is wrong with a block that the schema lets through; '' when nothing is."""
    if block in ELEMENTS or block in TEMPLATES or block == CANVAS:
        return f"block {block!r} has the name of a built-in; rename it"
    if taken := reserved() & set(spec.get("params", {})):
        return f"block {block}: param {min(taken)!r} is a field of every element; rename it"
    if spec.get("at") != "fill" and (key := next((k for k in WHOLE if k in spec), "")):
        return f"block {block}: `{key}` needs `at: fill`"
    return ""


def _board_blocks(board: Json, err: "Err") -> Json:
    """The blocks that the board itself defines, for its own scenes."""
    given = board.get("blocks", {})
    wrong = next(iter(Draft202012Validator(BLOCKS).iter_errors(given)), None)
    if wrong is not None:
        err(["blocks", *wrong.absolute_path], wrong.message)
        return {}
    for name, spec in given.items():
        if said := _misnamed(name, spec):
            err(["blocks", name], said)
    made_for = board.get("preset")
    own = {MADE_FOR: made_for} if isinstance(made_for, str) else {}
    return {name: spec | own | {IN_BOARD: True} for name, spec in given.items()}


def load(name: Any, base: Path, at_home: bool = False) -> Kit:
    """The style `name` as a board in `base` sees it (`at_home`: see `found`); KitError when it
    does not load."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise KitError(f"a style's name is letters, digits, - and _, got {name!r}")
    return _load(name, base, at_home, ())


@cache
def _starter() -> dict[str, Json]:
    data = parse(STARTER)  # it names no file of its own, so nothing needs `_signed`
    return {name: spec | {MADE_FOR: data["preset"]} for name, spec in data["blocks"].items()}


def shipped() -> dict[str, Json]:
    """The blocks every board has; a template or element of that name (a plugin's) wins."""
    return {k: v for k, v in _starter().items() if k not in TEMPLATES and k not in ELEMENTS}


def example(block: Json) -> Json:
    """A block's params as a video would fill them: the required ones and those with an example."""
    specs = block.get("params", {}).items()
    return {k: spec["example"] for k, spec in specs if "example" in spec}


# --- filling a block -----------------------------------------------------------------

_GONE = object()  # a param without a value


def _wrong(value: Any, spec: Json) -> tuple[Any, str]:
    """The value as its param's type takes it, and why it does not fit ('' when it does)."""
    kind = spec.get("type", "text")
    if "options" in spec:
        if value not in spec["options"]:
            return value, f"{value!r} is not one of {', '.join(map(str, spec['options']))}"
        value = spec["options"][spec["options"].index(value)]  # the style's, its files too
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
    return (value if why or isinstance(value, str) else str(value)), why or ""


def taken(value: Any, kind: str) -> tuple[Any, str]:
    """`value` as a param of type `kind` takes it, and why it does not ('' when it does)."""
    return _wrong(value, {"type": kind})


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
    text = PLACEHOLDER.sub(
        lambda m: (
            m[0] if m[1] not in values else "" if values[m[1]] is _GONE else str(values[m[1]])
        ),
        node,
    )
    writer: Any = node
    if node.startswith(BOX):  # a box of a picture that the author gave is the author's
        image = PLACEHOLDER.fullmatch(node.removeprefix(BOX).partition("#")[0].strip())
        writer = values.get(image[1], node) if image else node
    return _text(text, writer.kit) if isinstance(writer, _Text) else text


def _walk(els: list[Any]) -> list[Json]:
    """Every element of a list, those in containers' `items` too."""
    out: list[Json] = []
    for el in els:
        if isinstance(el, dict):
            out += [el, *_walk(el["items"] if _holds_elements(el) else [])]
    return out


def _is_block(el: Any, blocks: Json) -> bool:
    kind = el.get("type") if isinstance(el, dict) else None
    return isinstance(kind, str) and kind in blocks


def _held(els: list[Json]) -> set[str]:
    """The ids that groups hold."""
    groups = (e.get("items") for e in _walk(els) if e.get("type") == "group")
    return {i for items in groups if isinstance(items, list) for i in items if isinstance(i, str)}


def _target(entry: Any) -> str | None:
    target = entry.get("target") if isinstance(entry, dict) else None
    return target if isinstance(target, str) else None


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

    look([block["elements"], block.get("timeline"), block.get("leave"), block.get("bg")])
    return sorted(used - set(values))


@dataclass
class _Made:
    """A block filled in: its elements and timelines, and where each field came from."""

    elements: list[Json]
    timeline: list[Json]
    leave: list[Json]
    origin: dict[str, str]  # pointer in {elements, timeline, leave, bg} -> param
    whole: Json  # the canvas's own fields


def _make(name: str, block: Json, given: Json, at: Ptr, err: "Err") -> _Made:
    values = _values(name, block, given, at, err)
    for lost in _undefined(block, values):
        spot: Ptr = ["blocks", name] if IN_BOARD in block else ["kit"]
        err([*spot], f"block {name} uses {{{{{lost}}}}}, which is not one of its params")
    raws, gone = _pruned(block["elements"], values)
    origin: dict[str, str] = {}
    elements = _fill(raws, values, "/elements", origin)
    texts = {e["id"]: e.get("text") for e in _walk(elements) if isinstance(e.get("id"), str)}
    lines = []
    for key in ("timeline", "leave"):  # what the dropped elements did goes too
        kept = [
            e
            for e in (_left(e, gone) for e in block.get(key, []))
            if not gone & _ids(e.get("target"))
            and not any(_no_box(e.get(k), values) for k in ("target", "to"))
        ]
        entries = _fill(kept, values, f"/{key}", origin)
        lines.append([_paced(e, texts) for e in entries])
    whole = {k: _fill(block[k], values, f"/{k}", origin) for k in WHOLE if k in block}
    part = {"elements": elements, "timeline": lines[0], "leave": lines[1]}
    if FRAME in block and in_words(part):  # a place that needed a param

        def lost_in(keys: Ptr, message: str) -> None:
            err(at, f"block {name}, {'/'.join(map(str, keys))}: {message}")

        part = place(part, block[FRAME], lost_in)
    line, leave = filed(part["timeline"]), filed(part["leave"])
    return _Made(filed(part["elements"]), line, leave, origin, filed(whole))


def _make_whole(sc: "_Scene", name: str, given: Json, at: Ptr, seen: tuple[str, ...]) -> _Made:
    """`_make`, and the blocks that this one is made of. What is wrong inside is said at `at`."""
    made = _make(name, sc.kit.blocks[name], given, at, sc.err)
    if not any(_is_block(e, sc.kit.blocks) for e in _walk(made.elements)):
        return made
    if name in seen:
        sc.err(at, f"block {name} is made of itself: {' -> '.join((*seen, name))}")
        return replace(made, elements=[], timeline=[], leave=[])
    within_it = _Scene(sc.kit, [], lambda _, message: sc.err(at, f"{message} (in block {name})"))
    part = {"elements": made.elements, "timeline": made.timeline, "leave": made.leave}
    part = _layer(within_it, part, "", "/elements", (*seen, name))
    lines = {k: part.get(k, []) for k in ("timeline", "leave")}
    return replace(made, elements=part["elements"], **lines)


def _left(entry: Json, gone: set[str]) -> Json:
    """The entry with a list of targets cut to those that stay, if any do."""
    target = entry.get("target")
    if not isinstance(target, list):
        return entry
    return entry | {"target": [t for t in target if not gone & _ids(t)] or target}


def _ids(ref: Any) -> set[str]:
    """The elements a reference (`id`, `id.port`, `id#part`, `{id: ...}` or a list) names."""
    if isinstance(ref, dict):
        return _ids(ref.get("id"))
    refs = ref if isinstance(ref, list) else [ref]
    return {re.split(r"[.#]", r, maxsplit=1)[0] for r in refs if isinstance(r, str)}


def _no_box(ref: Any, values: Json) -> bool:
    """Whether `ref` is a box of a picture that nobody gave."""
    box = isinstance(ref, str) and ref.startswith(BOX)
    return box and any(values.get(p) is _GONE for p in PLACEHOLDER.findall(ref))


def _pruned(raws: list[Json], values: Json) -> tuple[list[Json], set[str]]:
    """The block's elements without those whose text, picture or number nobody gave, those
    that point at them, and containers and groups left empty; and the ids that went."""
    gone: set[str] = set()

    def lost(el: Json) -> bool:
        for key in FILLS:
            whole = PLACEHOLDER.fullmatch(str(el.get(key, "")).strip())
            if whole and values.get(whole[1]) is _GONE:
                return True
        return any(gone & _ids(el[k]) or _no_box(el[k], values) for k in _refs(el) if k in el)

    def keep(els: list[Any]) -> list[Any]:
        out = []
        for el in els:
            items = el.get("items") if isinstance(el, dict) else None
            if isinstance(el, dict) and _holds_elements(el):
                el = el | {"items": keep(el["items"])}
            elif isinstance(items, list) and el.get("type") == "group":
                el = el | {"items": [i for i in items if not gone & _ids(i)]}
            if isinstance(el, dict) and (lost(el) or (items and not el["items"])):
                gone.update(e["id"] for e in _walk([el]) if isinstance(e.get("id"), str))
                continue
            out.append(el)
        return out

    before = -1
    while before != len(gone):
        before = len(gone)
        raws = keep(raws)
    return raws, gone


def _paced(entry: Json, texts: dict[str, Any]) -> Json:
    """`cps` on an element's own text as the seconds it takes."""
    cps, said = _as_number(entry.get("cps")), [texts.get(str(t)) for t in targets_of(entry)]
    text = max((t for t in said if isinstance(t, str)), key=len, default=None)
    if not cps or cps <= 0 or "dur" in entry or "text" in entry or text is None:
        return entry
    out = {k: v for k, v in entry.items() if k != "cps"}
    return out | {"dur": round(len(text) / cps, 2)}


def _refs(el: Json) -> tuple[str, ...]:
    """An element's fields that name another."""
    entry = ELEMENTS.get(str(el.get("type")))
    ends: tuple[str, ...] = ("from", "to") if el.get("type") == "connector" else ()
    if el.get("type") == "before-after":  # a picture, or {id} of an element
        ends = tuple(k for k in ("before", "after") if isinstance(el.get(k), dict))
    return tuple(dict.fromkeys((*SCENE_REFS, *RELATIONS, *(entry.targets if entry else ()), *ends)))


def _renamed(ref: Any, ids: set[str], prefix: str) -> Any:
    """`id`, `id.port`, `id#part` or `{id: ...}` under the block's own name."""
    if isinstance(ref, dict) and "id" in ref:
        return ref | {"id": _renamed(ref["id"], ids, prefix)}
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
        if isinstance(at := el.get("at"), dict) and "held_by" in at:
            el["at"] = at | {"held_by": _renamed(at["held_by"], ids, prefix)}
        _relit(el, ids, prefix)
        if el.get("type") == "group" and isinstance(el.get("items"), list):
            el["items"] = _renamed(el["items"], ids, prefix)
        if "id" in el:
            el["id"] = prefix + str(el["id"])
    for entry in [*made.timeline, *made.leave]:
        action = ACTIONS.get(str(entry.get("action")))
        for key in ("target", "path", *(action.targets if action else ())):
            if key in entry:
                entry[key] = _renamed(entry[key], ids, prefix)
        for key in ("to", "props"):  # `animate` and `set` change a `filter` too
            if isinstance(entry.get(key), dict):
                entry[key] = dict(entry[key])
                _relit(entry[key], ids, prefix)
        _relit(entry, ids, prefix)


def _relit(fields: Json, ids: set[str], prefix: str) -> None:
    """The light that a shadow falls away from, under its new name."""
    look = fields.get("filter")
    cast = look.get("shadow") if isinstance(look, dict) else None
    if isinstance(look, dict) and isinstance(cast, dict) and "light" in cast:
        lit = {"light": _renamed(cast["light"], ids, prefix)}
        fields["filter"] = look | {"shadow": cast | lit}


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
    (dw, dh), (left, top, sw, sh) = design(board.get("preset"), base)
    made_for = block.get(MADE_FOR) or kit.data.get("preset", board.get("preset"))
    (kw, kh), _ = design(made_for, base)
    w, h = block.get("size", (kw, kh))
    x, y = block.get("at", ((kw - w) / 2, (kh - h) / 2))
    if abs(kw / kh - dw / dh) < 0.01 and w <= kw and h <= kh:
        size = None if (kw, kh) == (dw, dh) else [kw, kh]
        return size, round(min(max(x, 0), kw - w)), round(min(max(y, 0), kh - h))
    k = max(1.0, w / (ROOM * sw), h / (ROOM * sh))  # the canvas grows until the block fits
    fx = min(1.0, max(0.0, x / (kw - w))) if kw > w else 0.5  # its place, kept inside
    fy = min(1.0, max(0.0, y / (kh - h))) if kh > h else 0.5
    ox, oy = left * k + fx * (sw * k - w), top * k + fy * (sh * k - h)
    return ([round(dw * k), round(dh * k)] if k > 1 else None), round(ox), round(oy)


def design(name: Any, base: Path) -> tuple[tuple[int, int], tuple[float, float, float, float]]:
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


def _moved(made: _Made, by: tuple[int, int], size: tuple[float, float]) -> bool:
    """Every place the block gives in its own px (`at`, points, regions) moved by `by`; False
    when one `to: {at: ...}` is both for elements inside a container and for others."""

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

    held = _held(made.elements)
    for el in made.elements:
        kind = ELEMENTS.get(str(el.get("type")))
        flows = kind is not None and not (kind.targets or el["type"] in UNPLACED)
        flows = flows and not isinstance(el.get("align"), dict)
        if flows and "in" not in el and str(el.get("id")) not in held and not el.keys() & PLACED:
            fills = el["type"] == "center" or el.get("size") == "fill"
            el["at"] = [0, 0, *size] if fills else [0, 0]
        for key in ("at", *_refs(el)) if "in" not in el else _refs(el):
            if key in el:
                el[key] = move(el[key])
    inner, clear = {str(e.get("id")) for e in made.elements if "in" in e}, True
    for entry in made.timeline:
        action, to = ACTIONS.get(str(entry.get("action"))), entry.get("to")
        for key in action.targets if action else ():
            if key in entry:
                entry[key] = move(entry[key])
        if isinstance(to, dict) and "at" in to:
            held_in = {str(t) in inner for t in targets_of(entry)}
            clear = clear and len(held_in) == 1
            if False in held_in:
                entry["to"] = to | {"at": move(to["at"])}
    return clear


def _as_scene(sc: _Scene, scene: Json, name: str, board: Json, base: Path) -> Json:
    block, given = sc.kit.blocks[name], scene[name]
    given = {} if given is None else given
    if not isinstance(given, dict):
        sc.err([*sc.at, name], f"block {name} takes its params as a mapping, got {given!r}")
        given = {}
    made = _make_whole(sc, name, given, [*sc.at, name], ())
    size: list[int] | None = block.get("size")
    lead: float = {"lead": LEAD, **sc.kit.data, **block}["lead"]
    if block.get("at") != "fill":
        own = size or design(board.get("preset"), base)[0]
        size, ox, oy = _box(sc.kit, block, board, base)
        if not _moved(made, (ox, oy), (own[0], own[1])):
            why = "moves elements `in` a container and others to one `at`; write two entries"
            sc.err([*sc.at, name], f"block {name} {why}")
    _delay(made.elements, lead)
    canvas: Json = {"elements": made.elements, "timeline": _later(made.timeline, lead)}
    if size:
        canvas["size"] = size
    canvas |= made.whole
    spots = {f"/elements/{j}": f"/canvas/elements/{j}" for j in range(len(made.elements))}
    spots |= {f"/timeline/{j}": f"/canvas/timeline/{j}" for j in range(len(made.timeline))}
    spots |= {f"/{k}": f"/canvas/{k}" for k in made.whole}
    sc.tell("/canvas", f"/{name}", f"block {name}")
    sc.fields(made, name, spots, f"/{name}")
    return {k: v for k, v in scene.items() if k != name} | {CANVAS: canvas}


def _seconds(entries: list[Json], at: Any) -> float | None:
    """When an entry at `at`, after these, starts; None for an `at` that is no time."""
    from reelspec.canvas import resolve_at

    if isinstance(at, str):
        if not re.fullmatch(RELATIVE_AT, at):
            return None
    elif isinstance(at, bool) or not isinstance(at, int | float) or not 0 <= at < 1e6:
        return None
    try:
        return resolve_at([*entries, {"at": at, "action": "play"}])[-1][0]
    except (AttributeError, KeyError, TypeError, ValueError, ZeroDivisionError):
        return 0.0  # a broken entry before it, which the schema reports


@dataclass
class _Use:
    """A block used as an element."""

    name: str
    made: _Made
    old: str  # the author's element
    first: int = 0  # its elements' place in the layer's list
    played: bool = False


def _layer(sc: _Scene, part: Any, path: str, bare: str, seen: tuple[str, ...] = ()) -> Any:
    """A canvas or overlay part with its block elements expanded. `bare`: the pointer of the
    author's list when overlays are given as a plain list of elements."""
    els = part.get("elements") if isinstance(part, dict) else part
    blocks = sc.kit.blocks
    if not isinstance(els, list) or not any(_is_block(e, blocks) for e in _walk(els)):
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
            out.append(one(el, here) if _is_block(el, blocks) else el)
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
        # how the whole of it looks, unless the block has a param of that name
        whole = set(ON_WHOLE) - set(block.get("params", {}))
        given = {k: v for k, v in el.items() if k not in reserved() | whole}
        ptr: Ptr = [*sc.at, *(int(p) if p.isdigit() else p for p in old.split("/")[1:])]
        if any(key in block for key in WHOLE):
            sc.err(ptr, f"block {name} is a whole scene; use it as one: `- {name}: {{...}}`")
        made = _make_whole(sc, name, given, ptr, seen)
        _prefix(made, f"{eid}-")
        held = _held(made.elements)
        for child in made.elements:
            if "in" not in child and str(child.get("id")) not in held:
                child["in"] = eid
        uses[eid] = _Use(name, made, old, len(els) + len(added))
        added.extend(made.elements)
        size = block.get("size") or design(sc.kit.data.get("preset"), sc.kit.folder)[0]
        common = {k: v for k, v in el.items() if k in reserved() | whole}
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
    if rest.get("leave"):  # of the block this layer is: its own blocks leave with it
        rest["leave"] = _timeline(sc, rest["leave"], path, uses, leaving=True)
    return rest | {"elements": out} | ({"timeline": entries} if entries else {})


def _timeline(
    sc: _Scene, entries: list[Any], path: str, uses: dict[str, _Use], leaving: bool = False
) -> list[Json]:
    """The author's timeline with each `play` and `leave` as the block's own entries; a block
    without a `play` starts with the scene. `leaving`: what a block does as it leaves."""
    out: list[Any] = []
    playing = {_target(e) for e in entries if isinstance(e, dict) and e.get("action") == "play"}
    for eid, use in uses.items():
        if eid not in playing and not leaving:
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
        eid = _target(entry) or ""
        if eid not in uses:
            has = ", ".join(uses) or "none here"
            sc.err([*at, "target"], f"{action} takes a block of this scene ({has})")
            continue
        for key in sorted(set(entry) - {"at", "target", "action"}):
            sc.err([*at, key], f"{action} takes no {key!r}")
        use = uses[eid]
        when = _seconds(out, entry.get("at"))
        if when is None:
            sc.err([*at, "at"], f"{action} needs its time: seconds, or '+s' after the entry above")
            continue
        if action == "play":
            if use.played or leaving:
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
    """`_expand`, then its `variants` and the style's (variants.py) put where they are named."""
    out, notes, findings = _expand(board, base)
    if any(f.code in ("E-KIT", "E-BLOCK") for f in findings):
        return out, notes, findings
    out, more = use_variants(out)
    return out, notes, findings + [source(notes, f) for f in more]


def _expand(board: Any, base: Path) -> tuple[Any, Json | None, list[Finding]]:
    """The board without blocks, over its style's look; what `source` needs to point findings
    back (attach it as `board[KEY]`), None for a board without `kit` or blocks; and the findings."""
    if not isinstance(board, dict):
        return board, None, []
    styled = "kit" in board
    findings: list[Finding] = []

    def err(at: Ptr, message: str) -> None:
        scene = at[1] if at[:1] == ["scenes"] and isinstance(at[1], int) else None
        code = "E-KIT" if at == ["kit"] else "E-BLOCK"
        findings.append(Finding(_pointer(at), code, "error", message, scene=scene))

    try:
        kit = load(board["kit"], base) if styled else Kit("reelspec", STARTER.parent, {})
    except KitError as exc:
        err(["kit"], str(exc))
        return board, None, findings
    own = {k: board[k] for k in LOOK if k in board}
    out = {k: v for k, v in _looks(kit.data, board).items() if k != "blocks"}
    mine = _board_blocks(board, err)
    if findings:
        return board, None, findings
    blocks = kit.blocks | mine
    for name, block in blocks.items():

        def lost(keys: Ptr, message: str, name: str = name) -> None:
            here = name in mine
            err(["blocks", name, *keys] if here else ["kit"], f"block {name}: {message}")

        made_for = block.get(MADE_FOR) or kit.data.get("preset", out.get("preset"))
        frame = block.get("size") or design(made_for, base)[0]
        blocks = blocks | {name: place(block, frame, lost, filled=False) | {FRAME: frame}}
    kit = replace(kit, data=kit.data | {"blocks": shipped() | blocks})
    lines: dict[int, list[tuple[str, str, str]]] = {}
    scenes: list[Any] = []
    lost_places: list[Finding] = []

    def misplaced(at: Ptr, message: str) -> None:
        found = Finding(_pointer(at), "E-TARGET", "error", message, scene=int(at[1]))
        lost_places.append(found)

    for i, scene in enumerate(board["scenes"] if isinstance(board.get("scenes"), list) else []):
        if isinstance(scene, dict):
            scene = _placed(scene, i, design(out.get("preset"), base)[0], misplaced)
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
    if not styled and not any(lines.values()) and not findings:
        return out, None, lost_places  # it uses no block
    findings += lost_places
    notes: Json = {"own": own, "name": kit.name, "blocks": list(kit.blocks)}
    notes["theme"] = kit.data.get("theme")
    durs = [i for i, s in enumerate(scenes) if isinstance(s, dict) and "dur" in s]
    kit_file = str(kit.folder / FILE) if styled else ""  # no style: the look is the board's own
    return out, notes | {"scenes": lines, "durs": durs, "file": kit_file}, findings


def _placed(scene: Json, i: int, frame: tuple[int, int], say: "Err") -> Json:
    """The scene with every `at` in words (placing.py) as numbers."""
    out = dict(scene)
    for key in (CANVAS, "overlays"):
        layer = scene.get(key)
        bare = isinstance(layer, list)
        part = {"elements": layer} if bare else layer
        if not isinstance(part, dict):
            continue
        size = part.get("size")
        own = (
            isinstance(size, list) and len(size) == 2 and all(type(v) in (int, float) for v in size)
        )
        new = place(
            part,
            (size[0], size[1]) if own and isinstance(size, list) else frame,
            lambda keys, message, key=key, bare=bare: say(  # type: ignore[misc]
                ["scenes", i, key, *(keys[1:] if bare else keys)], message
            ),
        )
        out[key] = new["elements"] if bare else new
    return out


def look(board: Any, base: Path) -> Any:
    """The board over its style's look alone (its scenes untouched), for the verbs that read
    or change the look; as it is when it has no style that loads."""
    if not isinstance(board, dict) or "kit" not in board:
        return board
    try:
        kit = load(board["kit"], base)
    except KitError:
        return board
    return _looks(kit.data, board)


def _has(doc: Any, keys: list[str]) -> bool:
    for key in keys:
        if not isinstance(doc, dict) or key not in doc:
            return isinstance(doc, list)
        doc = doc[key]
    return True


def filled(notes: Json) -> list[Ptr]:
    """Where the blocks' parts are in the expanded board, the fields that show a param too."""
    return [
        ["scenes", i, *(int(k) if k.isdigit() else k for k in new.split("/")[1:])]
        for i, lines in notes["scenes"].items()
        for new, _, what in lines
        if what
    ]


def source(notes: Json | None, finding: Finding) -> Finding:
    """The finding at the author's own line: the block they used, or the param at fault, or
    `/kit` for a look the style sets."""
    if notes is None:
        return finding
    keys = finding.pointer.split("/")[1:]
    if notes["file"] and keys and keys[0] in LOOK and not _has(notes["own"], keys):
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

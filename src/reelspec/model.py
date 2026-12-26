"""Load a storyboard (YAML or JSON), check its version and validate it against the schema."""

import copy
import datetime as dt
import json
import math
import re
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

import yaml
from jsonschema import Draft202012Validator, ValidationError

from reelspec.actions import ACTIONS
from reelspec.elements import ELEMENTS, Parts, elements_of, timelines_of
from reelspec.templates import CANVAS, SCHEMA_FILE, TEMPLATES, build_schema

SCHEMA_PATH = SCHEMA_FILE
VERSION = 1
SCENE_KEYS = (
    "overlays",
    "dur",
    "transition",
    "id",
    "pace",
    "theme",
    "for",
)  # beside the template key, not in it

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True)
class Finding:
    """One coded problem, located by a JSON pointer into the storyboard."""

    pointer: str
    code: str
    severity: Severity
    message: str
    locale: str | None = None
    scene: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


def findings_doc(findings: list[Finding], info: bool = False) -> dict[str, Any]:
    """Findings as the spec's JSON; `info` ones are left out unless `info` is set."""
    shown = [f for f in findings if info or f.severity != "info"]
    ok = not any(f.severity == "error" for f in shown)
    return {"ok": ok, "findings": [f.to_dict() for f in shown]}


class BoardError(Exception):
    """The storyboard could not be loaded; `findings` says where and why."""

    def __init__(self, findings: list[Finding]) -> None:
        super().__init__("; ".join(f"{f.code} {f.pointer}: {f.message}" for f in findings))
        self.findings = findings


@cache
def _compiled(schema: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads(schema))


def _validator() -> Draft202012Validator:
    """The schema built from the live registries (the committed file, unless a test adds
    fixture entries)."""
    return _compiled(json.dumps(build_schema(), sort_keys=True))


def _pointer(parts: list[str | int]) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def _narrow(err: ValidationError) -> list[ValidationError]:
    """For anyOf/oneOf, keep the errors of the one branch whose type fits the value."""
    if err.validator not in ("anyOf", "oneOf") or not err.context:
        return [err]
    branches: dict[Any, list[ValidationError]] = {}
    for sub in err.context:
        branches.setdefault(sub.relative_schema_path[0], []).append(sub)
    live = [errs for errs in branches.values() if not any(_mistyped(e) for e in errs)]
    if len(live) != 1:
        return [err]
    return [n for e in live[0] for n in _narrow(e)]


def _mistyped(err: ValidationError) -> bool:
    """A branch's own value is the wrong kind: a `type` miss, or a `const` of another type
    (`edges: auto` against a list), so the error is the other branch's to report."""
    if err.relative_path:
        return False
    if err.validator == "const":
        return type(err.instance) is not type(err.validator_value)
    return err.validator == "type"


def _then_props(schema: dict[str, Any], inst: Any) -> dict[str, Any]:
    """Properties of the allOf if/then branches whose `if` matches (registry fields)."""
    out: dict[str, Any] = {}
    for sub in schema.get("allOf", []):
        ((key, cond),) = sub.get("if", {}).get("properties", {"": {}}).items()
        if key and isinstance(inst, dict) and inst.get(key) == cond.get("const"):
            out |= sub["then"].get("properties", {})
    return out


def _takes_text(schema: dict[str, Any]) -> bool:
    """Whether a value under `schema` may be a string (itself or one of its alternatives)."""
    kind = schema.get("type", [])
    options = [*schema.get("anyOf", []), *schema.get("oneOf", [])]
    return "string" in ([kind] if isinstance(kind, str) else kind) or any(
        isinstance(s, dict) and _takes_text(s) for s in options
    )


def _schema_finding(err: ValidationError) -> Finding | None:
    path: list[str | int] = list(err.absolute_path)
    schema: dict[str, Any] = err.schema if isinstance(err.schema, dict) else {}
    props: dict[str, Any] = schema.get("properties", {})
    inst: Any = err.instance
    message = err.message
    if err.validator == "required":
        missing = next(n for n in schema["required"] if n not in inst)
        path.append(missing)
        message = f"required field {missing!r} is missing"
    elif err.validator in ("additionalProperties", "unevaluatedProperties"):
        extra = sorted((k for k in inst if k not in props | _then_props(schema, inst)), key=str)
        if not extra:
            return None  # a known field failed its own check, which is reported on its own
        path.append(extra[0])
        message = f"unknown field {extra[0]!r}"
        if isinstance(extra[0], bool):
            message += "; YAML reads a bare on/off/yes/no key as a boolean: quote it ('on')"
        elif " " in str(extra[0]):  # prose split off a flow-style value at a comma
            message += f"; {QUOTE_HINT}"
        elif path[:1] == ["scenes"] and "type" in inst and (own := _then_props(schema, inst)):
            message += f"; {inst['type']} takes {', '.join(own)}, and what every element takes"
        if path[:1] == ["scenes"] and len(path) == 3:
            message += f"; templates: {', '.join(TEMPLATES)}"
        elif path[:1] == ["scenes"] and len(path) == 4 and extra[0] in SCENE_KEYS:
            where = _pointer([*path[:2], extra[0]])
            message += f"; {extra[0]} goes at scene level, beside {path[2]}: {where}"
    elif err.validator == "anyOf" and all(s.keys() == {"required"} for s in schema["anyOf"]):
        message = f"needs one of {', '.join(s['required'][0] for s in schema['anyOf'])}"
    elif err.validator == "not" and (both := schema["not"].get("required")):
        path.append(both[-1])
        message = f"use one of {' and '.join(both)}, not both"
    elif err.validator == "pattern" and isinstance(inst, str) and inst.startswith("box:"):
        message = f"id {inst!r}: the prefix 'box:' is reserved for box targets"
    elif err.validator == "oneOf" and props.keys() >= TEMPLATES.keys() and isinstance(inst, dict):
        keys = [k for k in inst if k in TEMPLATES or k == CANVAS]
        if not keys and set(inst) - set(props):
            return None  # the unknown key is reported on its own
        message = f"a scene needs exactly one template key, found {keys or 'none'}"
    if isinstance(inst, bool) and _takes_text(schema):
        message += "; YAML reads a bare on/off/yes/no as a boolean: quote it ('on')"
    if path[-1:] == ["dash"]:
        message += "; dash is a [dash, gap] px pair, e.g. [6, 4]"
    scene = path[1] if path[:1] == ["scenes"] and len(path) > 1 else None
    return Finding(
        _pointer(path),
        "E-SCHEMA",
        "error",
        message,
        scene=scene if isinstance(scene, int) else None,
    )


def _unregistered(board: Any) -> tuple[list[Finding], list[Parts]]:
    """E-ELEMENT for each element of an unknown type, and the paths whose schema errors
    say nothing new: inside those elements, and inside entries with an unknown action
    (reported as E-ACTION by the canvas checks)."""
    scenes = board.get("scenes") if isinstance(board, dict) else None
    findings: list[Finding] = []
    muted: list[Parts] = []
    for i, scene in enumerate(scenes if isinstance(scenes, list) else []):
        for parts, el in elements_of(scene):
            kind = el.get("type") if isinstance(el, dict) else None
            if isinstance(kind, str) and kind not in ELEMENTS:
                at: Parts = ["scenes", i, *parts]
                known = ", ".join(ELEMENTS) or "none registered"
                msg = f"unknown element type {kind!r}; elements: {known}"
                findings.append(
                    Finding(_pointer([*at, "type"]), "E-ELEMENT", "error", msg, scene=i)
                )
                muted.append(at)
        for parts, entries in timelines_of(scene):
            for j, entry in enumerate(entries):
                action = entry.get("action") if isinstance(entry, dict) else None
                if isinstance(action, str) and action not in ACTIONS:
                    muted.append(["scenes", i, *parts, j])
    return findings, muted


def _knob_parts(board: Any) -> list[Parts]:
    """The look parts given as knobs (board and scene themes): look.py checks each knob and
    names it in an E-PART, so the schema's typed knobs only guide editors there."""
    if not isinstance(board, dict):
        return []
    themes: list[tuple[Parts, Any]] = [(["theme"], board.get("theme"))]
    scenes = board.get("scenes")
    for i, scene in enumerate(scenes if isinstance(scenes, list) else []):
        if isinstance(scene, dict):
            themes.append((["scenes", i, "theme"], scene.get("theme")))
    return [
        [*at, part]
        for at, theme in themes
        if isinstance(theme, dict)
        for part in KNOB_PARTS
        if isinstance(theme.get(part), dict)
    ]


# Scenes that passed the schema, by their text, for a program that reads one board again after
# every edit (`reelspec app` sets it to {}): the schema takes most of the time of a long board.
# The shortest is kept whole, a copy: `resolve` changes the board after it was validated.
VALID_SCENES: dict[str, Any] | None = None
_valid_for: Any = None  # the schema they passed; a plugin may add to it


def _known_scenes(board: Any) -> Any:
    """`board` with the shortest valid scene in the place of every scene known to be valid (the
    others keep their number, for the findings); None when there is none."""
    scenes = board.get("scenes") if isinstance(board, dict) else None
    if not VALID_SCENES or not isinstance(scenes, list) or _valid_for is not _validator():
        return None
    short = next(s for s in VALID_SCENES.values() if s is not None)
    return {**board, "scenes": [short if repr(s) in VALID_SCENES else s for s in scenes]}


def validate(board: Any) -> list[Finding]:
    """Version check, then schema and E-ELEMENT findings sorted by pointer. Empty means valid."""
    if isinstance(board, dict) and "version" in board:
        version = board["version"]
        if type(version) is not int or version != VERSION:
            return [
                Finding(
                    "/version",
                    "E-VERSION",
                    "error",
                    f"unsupported version {version!r}; this reelspec reads {VERSION}",
                )
            ]
    unknown, muted = _unregistered(board)
    muted += _knob_parts(board)
    known = _known_scenes(board)
    errors = [n for e in _validator().iter_errors(known or board) for n in _narrow(e)]
    errors = [e for e in errors if not any(list(e.absolute_path)[: len(m)] == m for m in muted)]
    findings = {f for f in map(_schema_finding, errors) if f} | set(unknown)
    if VALID_SCENES is not None and not findings and not muted and isinstance(board, dict):
        global _valid_for
        _valid_for = _validator()
        VALID_SCENES.clear()  # those of this board are enough: the next one is the same, edited
        VALID_SCENES.update((repr(s), None) for s in board["scenes"])
        short = min(board["scenes"], key=lambda s: len(repr(s)))
        VALID_SCENES[repr(short)] = copy.deepcopy(short)
    return sorted(findings, key=lambda f: (f.pointer, f.message))


KNOB_PARTS = ("surface", "shape", "density")


class _Plus(str):
    """A plain YAML scalar such as `+0.2`, kept as text while the board is read."""


class _Loader(yaml.SafeLoader):
    """SafeLoader that reads plain `+s` scalars as text, so a timeline `at: +0.2` means "0.2 s
    after the previous entry" (YAML would read a number); `_settle` turns every other one back
    into the number YAML would give."""


class _Fast(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):  # type: ignore[misc]
    """The same in C, several times faster, where there is one."""


for _loader in (_Loader, _Fast):
    _loader.add_implicit_resolver("tag:reelspec:plus", re.compile(r"^\+\d+(\.\d+)?$"), ["+"])
    _loader.yaml_implicit_resolvers["+"].insert(0, _loader.yaml_implicit_resolvers["+"].pop())
    _loader.add_constructor("tag:reelspec:plus", lambda loader, node: _Plus(node.value))


def _whole(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> str:
    """A text whose emoji, written as two escapes (`json.dumps` does), are one character."""
    halves = re.compile("[\ud800-\udbff][\udc00-\udfff]")
    return halves.sub(
        lambda m: m[0].encode("utf-16", "surrogatepass").decode("utf-16"), str(node.value)
    )


_Loader.add_constructor("tag:yaml.org,2002:str", _whole)


def _yaml(text: str) -> Any:
    try:
        return yaml.load(text, _Fast)
    except yaml.YAMLError:  # it takes no `\ud83d\ude00` (`json.dumps`), and has other messages
        return yaml.load(text, _Loader)


MAX_DEPTH = 100  # deeper than any board needs, shallow enough for the recursive checks


class _Shape(Exception):
    """A board value that is cyclic (a YAML alias inside its own anchor) or too deep."""

    def __init__(self, path: tuple[Any, ...], why: str) -> None:
        super().__init__(why)
        self.path, self.why = path, why


def _settle(node: Any, path: tuple[Any, ...] = (), open_: frozenset[int] = frozenset()) -> Any:
    if isinstance(node, dict | list):
        if id(node) in open_:
            raise _Shape(path, "a YAML alias here repeats an anchor that contains it (a cycle)")
        if len(path) >= MAX_DEPTH:
            raise _Shape(path, f"nested more than {MAX_DEPTH} levels deep")
        inner = open_ | {id(node)}
        if isinstance(node, dict):
            named = {str(k) if type(k) is int else k: v for k, v in node.items()}  # `{0: red}`
            return {k: _settle(v, (*path, k), inner) for k, v in named.items()}
        return [_settle(v, (*path, i), inner) for i, v in enumerate(node)]
    if isinstance(node, _Plus):
        if path[-1] == "at" and path[-3:-2] in (("timeline",), ("leave",)):  # leave: a block's
            return str(node)
        return float(node) if "." in node else int(node)
    if isinstance(node, float) and not math.isfinite(node):  # `.nan`, `.inf`: no number here
        return str(node)
    if type(node) is dt.date:  # a bare 2026-12-03: the text it is
        return node.isoformat()
    return node


QUOTE_HINT = 'quote text that holds `,` `:` or `#` ("a, b: c"), or use a block scalar (|)'


def within(root: Path, path: Path) -> bool:
    """Whether `path`, its links followed, is inside `root`: a file that a project links to
    elsewhere on the computer is not the project's to read or write."""
    try:
        return path.resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError):
        return False


NOT_UTF8 = "not UTF-8 text; save it as UTF-8"


def parse(path: Path) -> Any:
    """Read a storyboard file (JSON by suffix, else YAML) without validating it."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        msg = f"cannot parse {path.name}: {NOT_UTF8}"
        raise BoardError([Finding("", "E-SCHEMA", "error", msg)]) from exc
    return parse_text(text, path.name)


def parse_text(text: str, name: str) -> Any:
    """`parse` for the text of a storyboard file called `name`."""
    try:
        raw = name.endswith(".json")
        return _settle(json.loads(text, parse_constant=str) if raw else _yaml(text))
    except _Shape as exc:
        raise BoardError(
            [Finding(_pointer(list(exc.path)), "E-SCHEMA", "error", f"{name}: {exc.why}")]
        ) from exc
    except RecursionError as exc:  # the YAML or JSON parser itself, before `_settle`
        msg = f"cannot parse {name}: nested too deeply"
        raise BoardError([Finding("", "E-SCHEMA", "error", msg)]) from exc
    except (ValueError, LookupError, AttributeError, TypeError, yaml.YAMLError) as exc:
        # bad JSON, or what the YAML parser lets through: `2026-99-99`, `!!bool maybe`
        raise BoardError(
            [Finding("", "E-SCHEMA", "error", f"cannot parse {name}: {exc}\n{QUOTE_HINT}")]
        ) from exc


def load(path: Path) -> dict[str, Any]:
    """Read and validate a storyboard; raise BoardError with findings if it is invalid."""
    board = parse(path)
    findings = validate(board)
    if findings:
        raise BoardError(findings)
    assert isinstance(board, dict)
    return board

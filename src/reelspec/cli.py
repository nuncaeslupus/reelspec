"""Command-line entry point for reelspec."""

import argparse
import glob
import json
import math
import re
import shlex
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from reelspec import (
    __version__,
    backgrounds,
    brand_import,
    canvas,
    capture,
    catalog,
    drawspec_kinds,
    encode,
    find,
    framing,
    kit_verbs,
    kits,
    layout,
    mcp_server,
    palettes,
    placing,
    plugins,
    resolvers,
    timing,
    trust,
)
from reelspec.actions import ACTIONS
from reelspec.app import command as app_command
from reelspec.autostyle import seeded
from reelspec.elements import ELEMENTS
from reelspec.fonts import FontMode
from reelspec.icons import names as icon_names
from reelspec.model import BoardError, Finding, findings_doc, parse
from reelspec.parts import KINDS, load_project
from reelspec.templates import EASES, TEMPLATES, TRANSITIONS, Json, Template, build_schema
from reelspec.textures import BASES

if TYPE_CHECKING:
    from reelspec.render import Outcome

EXAMPLE = "readme-demo.yaml"
BOARDS = {"walkthrough": "walkthrough.yaml"}  # whole example boards, by name
_SKILL = Path(__file__).parent / "skill"  # the wheel's copy; a checkout reads skills/reelspec/
SKILL_DIR = _SKILL if _SKILL.is_dir() else Path(__file__).resolve().parents[2] / "skills/reelspec"
GUIDES = {  # `reelspec guide TOPIC`, under SKILL_DIR
    "promo": "references/promo-guide.md",
    "skill": "SKILL.md",
    "inputs": "references/project-inputs.md",
    "layouts": "references/story-layouts.md",
    "styles": "references/styles.md",
    "canvas": "references/canvas.md",
    "drawings": "references/drawings.md",
    "elements": "references/elements.md",
    "motion": "references/motion.md",
    "charts": "references/charts.md",
    "diagrams": "references/diagrams.md",
    "effects": "references/effects.md",
    "depth": "references/depth.md",
    "colour": "references/colour.md",
    "maps": "references/maps.md",
    "places": "references/places.md",
    "characters": "references/characters.md",
    "composition": "references/composition.md",
    "look": "references/look.md",
    "findings": "references/findings.md",
    "verbs": "references/verbs.md",
    "pictures": "references/store-pictures.md",
}
GUIDE_HINT = (
    "Before a promo or a repo demo, run `reelspec guide`: how to choose what to show and "
    "agree an outline first."
)
CATALOGUED = ("skin", "theme", "palette", "type", "background", "preset")  # `scenes` kinds


DEFS: Json = build_schema()["$defs"]


def _resolve(frag: Json, seen: frozenset[str]) -> tuple[Json, frozenset[str]]:
    """Follow `#/$defs/...` refs; a ref already on the path resolves to `{}` (cycle guard)."""
    if not isinstance(frag, dict):  # a boolean schema (`true`: anything) has no fields
        return {}, seen
    while "$ref" in frag:
        name = str(frag["$ref"]).rsplit("/", 1)[-1]
        if name in seen or name not in DEFS:
            return {}, seen
        frag, seen = DEFS[name], seen | {name}
    return frag, seen


def _branches(frag: Json, seen: frozenset[str]) -> list[tuple[Json, frozenset[str]]]:
    """The resolved alternatives `frag` can be, anyOf/oneOf flattened."""
    frag, seen = _resolve(frag, seen)
    alts = frag.get("anyOf") or frag.get("oneOf")
    if not alts:
        return [(frag, seen)]
    return [b for alt in alts for b in _branches(alt, seen)]


def _is_object(frag: Json) -> bool:
    return frag.get("type") == "object" and "properties" in frag


def _type(frag: Json, seen: frozenset[str] = frozenset()) -> str:
    """A short human type name for a schema fragment."""
    return " | ".join(dict.fromkeys(_one_type(b, s) for b, s in _branches(frag, seen)))


def _one_type(frag: Json, seen: frozenset[str]) -> str:
    if "const" in frag:
        return json.dumps(frag["const"])
    if "enum" in frag:
        return "|".join(map(str, frag["enum"]))
    kind = frag.get("type", "any")
    if _is_object(frag):
        need = set(frag.get("required", []))
        return "{" + ", ".join(k if k in need else f"{k}?" for k in frag["properties"]) + "}"
    if kind == "array":
        return f"list[{_type(frag.get('items', {}), seen)}]"
    return "|".join(kind) if isinstance(kind, list) else str(kind)


def _field(name: str, frag: Json, required: bool, seen: frozenset[str]) -> list[Json]:
    """The entry for `name`, then the paths inside it (`x[]` list items, `x.k` fields)."""
    entry = {"name": name, "type": _type(frag, seen), "required": required, "default": None}
    return [entry, *_inside(name, frag, required, seen)]


def _inside(path: str, frag: Json, required: bool, seen: frozenset[str]) -> list[Json]:
    out: list[Json] = []
    for branch, at in _branches(frag, seen):
        if _is_object(branch):
            need = set(branch.get("required", []))
            for key, sub in branch["properties"].items():
                out += _field(f"{path}.{key}", sub, key in need, at)
        elif branch.get("type") == "array":
            items = branch.get("items", {})
            if all(_is_object(b) for b, _ in _branches(items, at)):
                out += _inside(f"{path}[]", items, required, at)
            else:  # scalar items get their own `x[]` entry
                out += _field(f"{path}[]", items, required, at)
    return out


def _alternatives(kind: str) -> list[str]:
    """Split a type name on its top-level ` | ` only (not inside `list[...]` or `{...}`)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(kind):
        depth += (ch in "[{") - (ch in "]}")
        if depth == 0 and kind.startswith(" | ", i):
            parts.append(kind[start:i])
            start = i + 3
    return [*parts, kind[start:]]


def _merge(fields: list[Json]) -> list[Json]:
    """One entry per name; anyOf/oneOf branches that repeat a field union their types."""
    merged: dict[str, Json] = {}
    for f in fields:
        if (old := merged.get(f["name"])) is None:
            merged[f["name"]] = dict(f)
            continue
        kinds = _alternatives(old["type"]) + _alternatives(f["type"])
        old["type"] = " | ".join(dict.fromkeys(kinds))
        old["required"] = old["required"] or f["required"]
    return list(merged.values())


def _describe(tpl: Template) -> Json:
    required = set(tpl.schema.get("required", []))
    fields: list[Json] = []
    for name, frag in tpl.schema["properties"].items():
        fields += _field(name, frag, name in required, frozenset())
    fields = _merge(fields)
    fields += [
        {"name": "dur", "type": "number", "required": False, "default": "computed"},
        {
            "name": "transition",
            "type": "|".join(TRANSITIONS),
            "required": False,
            "default": "defaults.transition",
        },
        {"name": "id", "type": "string", "required": False, "default": None},
    ]
    return {"template": tpl.name, "doc": tpl.doc, "anim_seconds": tpl.anim, "fields": fields}


def _fields_of(schema: Json) -> list[Json]:
    required = set(schema.get("required", []))
    fields: list[Json] = []
    for name, frag in schema.get("properties", {}).items():
        fields += _field(name, frag, name in required, frozenset())
    return _merge(fields)


# Keys any element takes to be placed without `at` (v0.7 layout); `options` says how.
PLACE = ["in", "slot", *layout.RELATIONS, "align: {to, edge}", "gap"]


def _describe_element(name: str) -> Json:
    el = ELEMENTS[name]
    common = DEFS["element"]["properties"]
    fields = [
        {"name": "type", "type": json.dumps(name), "required": True, "default": None},
        *(f for k in ("id", "at", "in", "skin") for f in _field(k, common[k], False, frozenset())),
        *_fields_of(el.schema),
    ]
    size = list(el.size) if el.size else None
    return {
        "element": name,
        "doc": el.doc,
        "source": plugins.OWNERS.get(("element", name), plugins.BUILTIN),
        "size": size,
        "actions": list(el.actions),
        "place": PLACE,
        "fields": fields,
        "example": el.example,
    }


def _describe_action(name: str) -> Json:
    act = ACTIONS[name]
    repeats = [
        {"name": key, "type": kind, "required": False, "default": None}
        for key, kind, none in (
            ("repeat", "integer | loop", timing.NO_REPEAT),
            ("stagger", "number", timing.NO_STAGGER),
        )
        if name not in none
    ]
    fields = [
        {"name": "at", "type": "number | '+s'", "required": True, "default": None},
        {
            "name": "target",
            "type": "camera" if act.camera else "id | /pointer | region | [id, ...]",
            "required": True,
            "default": None,
        },
        {"name": "action", "type": json.dumps(name), "required": True, "default": None},
        {"name": "dur", "type": "number", "required": False, "default": act.dur},
        {
            "name": "ease",
            "type": f"{'|'.join(EASES)} | {{bounce: 0.4}}",
            "required": False,
            "default": None,
        },
        *_fields_of(act.params),
        *repeats,
    ]
    return {
        "action": name,
        "doc": act.doc,
        "source": plugins.OWNERS.get(("action", name), plugins.BUILTIN),
        "camera": act.camera,
        "fields": fields,
        "example": act.example,
    }


# The kinds with fields, in `canvas.kind_of` order: a bare name shared by two (`quote`,
# `stack`, `split`, `diagram` are a template and an element) describes the template and names
# the other as `element:NAME`, which picks it.
CODE_KINDS: dict[str, tuple[Mapping[str, Any], Callable[[str], Json]]] = {
    "template": (TEMPLATES, lambda n: _describe(TEMPLATES[n])),
    "element": (ELEMENTS, _describe_element),
    "action": (ACTIONS, _describe_action),
}


def describe_any(name: str) -> Json | None:
    """`describe` for any registered name, or bg:<type>: a project part of the working
    directory's project first, then the registries, then any other catalogue entry (palette,
    type set, background, preset, ...); None if nothing has it."""
    project = load_project(Path.cwd())
    for part_kind in KINDS:
        if part := project.get(part_kind, name):
            return {part_kind: name, "source": part.source, "data": part.entry}
    if name.startswith("field:") and (known := find.FIELDS.get(name[6:])):
        own = build_schema()["$defs"]["element"]["properties"]
        inside = own["filter"]["properties"]
        in_words = name[6:] in placing.SIDES
        takes = placing.PLACED if in_words else own.get(name[6:]) or inside.get(name[6:])
        return {"field": name[6:], "use": known[0], "takes": takes, "example": known[1]}
    if name.startswith(("bg:", "background:")):
        return backgrounds.describe(name.partition(":")[2])
    if res := resolvers.lookup(name):
        return res.describe()
    pick, _, bare = name.partition(":")
    if bare and pick in CODE_KINDS:  # `element:quote`: that kind, when a name is shared
        return CODE_KINDS[pick][1](bare) if bare in CODE_KINDS[pick][0] else None
    if pick == "icon" and bare in icon_names():
        icon = CODE_KINDS["element"][1]("icon")
        return {**icon, "example": {"type": "icon", "name": bare}}
    if (block := (bare if pick == "block" else name)) in (blocks := kits.shipped()):
        spec = blocks[block]
        asks = {k: dict(v) for k, v in spec["params"].items()}
        w, h = spec["size"]
        x, y = spec.get("at", ((1920 - w) // 2, (1080 - h) // 2))
        place = f"{{ id: b, type: {block}, <params>, at: [{x}, {y}, {w}, {h}] }}"
        return {
            "block": block,
            "use": spec["use"],
            "params": asks,
            "as a scene": {block: kits.example(spec)},
            "as an element": f"{place} on a 1920x1080 canvas; the actions `play`"
            " and `leave` say when",
        }
    if pick == "diagram" and bare in (drawn := drawspec_kinds.kinds()):
        doc, example = drawn[bare]
        return {
            "diagram": bare,
            "doc": doc,
            "spec": dict(drawspec_kinds.fields(bare)),
            "example": example,
            "of": "element:diagram",
        }
    if bare in find.DRAWN.get(pick, {}):  # `vehicle:car`: the element, whose `kind` it is
        info = describe_any(f"element:{pick}") or {}
        return info | {"example": info["example"] | {"kind": bare}}
    if bare in BASES.get(pick, {}):  # `relief:sea`: settings, and what takes them
        whole = {"gait": "action:walk", "texture": "element:shape"}.get(pick, f"element:{pick}")
        return {pick: bare, "settings": BASES[pick][bare], "of": describe_any(whole)}
    kind = canvas.kind_of(name)
    if kind in CODE_KINDS:  # a bare name shared by kinds: the first, and where the others are
        info = CODE_KINDS[kind][1](name)
        if also := [
            f"{k}:{name}" for k, (has, _) in CODE_KINDS.items() if k != kind and name in has
        ]:
            info["also"] = also
        return info
    if kind is not None:  # skins and themes are data: show the entry
        return {kind: name, "data": canvas.data_entry(kind, name)}
    for listed in catalog.catalogue(Path.cwd()).values():
        if entry := listed.get(bare if pick == listed.name else name):
            return {listed.name: entry.name, "doc": entry.doc, "source": entry.source}
    return None


# What every element or action takes: said once in the canvas guide, not in each answer.
COMMON_FIELDS = {
    "element": frozenset({"type", "id", "at", "in", "skin"}),
    "action": frozenset({"at", "target", "action", "repeat", "stagger"}),
}


def _print_described(info: Json) -> None:
    if "template" in info:
        print(f"{info['template']}: {info['doc']} (animation {info['anim_seconds']}s)")
    elif "element" in info:
        print(f"{info['element']}: {info['doc']} (actions: {', '.join(info['actions']) or '-'})")
        _print_source(info)
    elif "resolver" in info:
        print(f"{info['resolver']}: {info['doc']} ({info['source']})")
        print(f"  argument: {info['argument']}")
        return
    elif "bg" in info:
        print(f"bg:{info['bg']}: {info['doc']}")
    elif "action" in info:
        on = "camera" if info["camera"] else "elements"
        print(f"{info['action']}: {info['doc']} (on {on})")
        _print_source(info)
    else:
        print(yaml.safe_dump(info, sort_keys=False), end="")
        return
    known = COMMON_FIELDS.get(next(iter(info)), frozenset())
    # `at[]` says nothing that `at: list[number]` has not said; `items[].text` does
    rows = [f for f in info["fields"] if not f["name"].endswith("[]") and f["name"] not in known]
    for f in sorted(rows, key=lambda f: "." not in f["name"] and not f["required"]):
        if f["required"]:
            parent = f["name"].rpartition(".")[0].removesuffix("[]")
            where = f" in `{parent}`" if parent else ""
            print(f"  {f['name']}: {f['type']}  (required{where})")
        else:
            print(f"  {f['name']}: {f['type']}" + (f" = {f['default']}" if f["default"] else ""))
    if "action" in info:
        names = {f["name"] for f in info["fields"]}
        if lacks := [k for k in ("repeat", "stagger") if k not in names]:
            print(f"  takes no {' or '.join(lacks)}")
    if info.get("example"):
        print(f"  example: {json.dumps(info['example'])}")
    for other in info.get("also", []):
        print(f"  also: `reelspec describe {other}`")


def _print_source(info: Json) -> None:
    if info["source"] != plugins.BUILTIN:
        print(f"  from: {info['source']}")


def scenes_text(kind: str) -> str:
    """One line per name of `kind`; the parts beyond the registries (palettes, type sets,
    backgrounds, presets) and the data kinds come from the catalogue, so the working
    directory's project parts are listed too, each with its source."""
    if kind in CATALOGUED:
        entries = catalog.catalogue(Path.cwd())[kind].entries
        width = max((len(e.name) for e in entries), default=0)
        sources = [f"  [{e.source}]" if e.source != plugins.BUILTIN else "" for e in entries]
        return "".join(
            f"{e.name:<{width}}  {e.doc or kind}{source}\n"
            for e, source in zip(entries, sources, strict=True)
        )
    if kind == "block":
        docs = {n: b["use"] for n, b in kits.shipped().items()}
    elif kind == "template":
        docs = {t.name: t.doc for t in TEMPLATES.values()}
    elif kind == "element":
        docs = {e.name: e.doc for e in ELEMENTS.values()}
    elif kind == "action":
        docs = {a.name: a.doc for a in ACTIONS.values()}
    else:
        docs = {r.name: r.doc for r in resolvers.RESOLVERS.values()}
    width = max(map(len, docs), default=0)
    return "".join(f"{name:<{width}}  {doc}\n" for name, doc in docs.items())


def example_text(name: str | None) -> str | None:
    """A whole board as YAML: the README demo, or `name`'s; None for an unknown name."""
    if name in (blocks := kits.shipped()):
        block = {"version": 1, "title": f"{name} example"}
        return yaml.safe_dump(
            {**block, "scenes": [{name: kits.example(blocks[name])}]}, sort_keys=False
        )
    if name is not None and name not in {*TEMPLATES, *BOARDS}:
        return None
    if name is None or name in BOARDS:
        file = BOARDS[name] if name else EXAMPLE
        return files("reelspec").joinpath("examples", file).read_text(encoding="utf-8")
    tpl = TEMPLATES[name]
    board: Any = {"version": 1, "title": f"{name} example", "scenes": [{name: tpl.example}]}
    return _example_note(tpl.example) + yaml.safe_dump(board, sort_keys=False)


def _example_note(example: Any) -> str:
    """A comment line for an example with pictures: what to put in place of them."""
    if isinstance(example.get("image"), str):  # a field that takes a file only
        return f"# Put your own picture beside this file as {example['image']} first.\n"
    if "'html':" in str(example):
        return "# Each `html` stands in for a picture: put the path of your own there instead.\n"
    return ""


def unknown(name: str) -> str:
    bare = name.partition(":")[2] or name
    return (
        f"unknown name {name!r}; try `reelspec find {shlex.quote(bare)}`, or see `reelspec scenes`"
    )


def _var(text: str) -> tuple[str, str]:
    key, sep, value = text.partition("=")
    if not sep or not key:
        raise argparse.ArgumentTypeError(f"expected k=v, got {text!r}")
    return key, value


def _vars_file(text: str) -> dict[str, Any]:
    """`--vars FILE`: a YAML or JSON mapping of var names to values."""
    try:
        data = yaml.safe_load(Path(text).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise argparse.ArgumentTypeError(f"cannot read {text}: {exc}") from exc
    if not isinstance(data, dict):
        raise argparse.ArgumentTypeError(f"{text} must hold a mapping of names to values")
    return {str(k): v for k, v in data.items()}


def _var_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--var", type=_var, action="append", default=[], metavar="K=V")
    p.add_argument(
        "--vars", type=_vars_file, default={}, metavar="FILE", help="YAML/JSON vars, below --var"
    )


def _variables(args: argparse.Namespace) -> dict[str, Any]:
    return {**args.vars, **dict(args.var)}


def _locale_arg(p: argparse.ArgumentParser, default: str) -> None:
    p.add_argument(
        "--locale", metavar="X|all", help=f"a `locales` entry, or all (default: {default})"
    )


def _board_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    _locale_arg(p, "the first")
    p.add_argument("--preset", help="output preset (default: the board's, else readme-gif)")
    p.add_argument("--force", action="store_true", help="draw despite check errors")
    _var_args(p)
    p.add_argument("--json", action="store_true", help="findings as JSON on stdout")
    _font_args(p)
    _seed_arg(p)


def _seed_arg(p: argparse.ArgumentParser) -> None:
    p.add_argument("--seed", type=int, help="seed of `style: auto` (default: a title hash)")


def _font_args(p: argparse.ArgumentParser) -> None:
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline",
        dest="font_mode",
        action="store_const",
        const="offline",
        default="online",
        help="fonts and resolver results from the cache only, no network",
    )
    mode.add_argument(
        "--update-fonts",
        dest="font_mode",
        action="store_const",
        const="update",
        help="download google: fonts again and re-pin reelspec.fonts.lock",
    )


def print_findings(
    findings: list[Finding],
    as_json: bool,
    info: bool = False,
    boxes: list[str] | None = None,
    seconds: float = 0.0,
) -> None:
    """Findings as the spec's JSON on stdout, or one `CODE pointer: message` line each on stderr.

    `info` findings are left out unless `info` is set. `boxes` (`check --boxes`) go to
    stdout one line each, or under `boxes` in the JSON. `seconds`, the video's length (which
    transitions make shorter than its scenes together), goes to stderr."""
    if seconds:
        print(f"length: {seconds:.1f} s", file=sys.stderr)
    findings = [f for f in findings if info or f.severity != "info"]
    if as_json:
        doc = findings_doc(findings, info)
        if boxes is not None:
            doc["boxes"] = boxes
        print(json.dumps(doc, indent=2))
        return
    for line in boxes or []:
        print(line)
    for line in _told(findings):
        print(line, file=sys.stderr)


def _told(findings: Iterable[Finding]) -> list[str]:
    """A line per finding, each once; the same one on many items of a list is one line."""
    same: dict[tuple[str, ...], list[str]] = {}
    for f in findings:
        where = re.sub(r"(?<!^/scenes)/\d+$", "/*", f.pointer)
        same.setdefault((f.severity, f.code, where, f.message), []).append(f.pointer or "/")
    lines = []
    for (severity, code, _, message), pointers in same.items():
        first, *rest = dict.fromkeys(pointers)
        more = f" (and {len(rest)} more like it, to {rest[-1]})" if rest else ""
        lines.append(f"{severity} {code} {first}: {message}{more}")
    return lines


def _has_stores(path: Path) -> bool:
    """A board of store pictures; one that names a `preset` too is checked as a video."""
    board = parse(path)
    return isinstance(board, dict) and "stores" in board and "preset" not in board


def check_board(
    path: Path,
    preset: str | None,
    variables: dict[str, Any],
    font_mode: FontMode,
    locale: str | None,
    boxes: bool = False,
) -> "Outcome":
    """What `check` finds in every locale; a board for stores is checked at their sizes."""
    from reelspec import render  # Playwright loads only for the verbs that need a page

    loc = locale or "all"
    if preset is None and not boxes and _has_stores(path):
        from reelspec import pictures

        return pictures.pictures(path, None, None, False, variables, font_mode, loc, draw=False)
    return render.check(path, preset, variables, font_mode, loc)


def _check(args: argparse.Namespace) -> int:
    """`check`: findings as text or JSON; exit 1 on errors, 2 on usage problems."""
    from reelspec import render  # Playwright loads only for the verbs that need a page

    try:
        out = check_board(
            args.board, args.preset, _variables(args), args.font_mode, args.locale, args.boxes
        )
    except render.UsageError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except BoardError as exc:
        print_findings(exc.findings, args.json)
        return 1
    except OSError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    print_findings(out.findings, args.json, args.info, out.boxes if args.boxes else None, out.total)
    return 1 if out.errors else 0


def _draw(args: argparse.Namespace) -> int:
    from reelspec import render  # Playwright loads only for the verbs that draw

    variables, fm, loc = _variables(args), args.font_mode, args.locale
    try:
        if args.verb == "pictures":
            from reelspec import pictures

            names = args.store.split(",") if args.store else None
            out = pictures.pictures(
                args.board, args.o, names, args.force, variables, fm, loc, args.sheet
            )
        elif args.verb == "still":
            out = render.still(
                args.board,
                args.t,
                args.o,
                args.preset,
                args.force,
                variables,
                fm,
                loc,
                args.transparent,
            )
        elif args.verb == "sheet":
            from reelspec import sheet

            out = sheet.sheet(
                args.board,
                args.o,
                args.preset,
                args.force,
                variables,
                fm,
                loc,
                every=args.every,
                times=args.t,
            )
        elif args.verb == "styles":
            from reelspec.styles_sheet import styles_sheet

            out = styles_sheet(args.board, args.o, args.preset, args.force, variables, fm, loc)
        else:
            formats = args.format.split(",") if args.format else None
            out = render.render(
                args.board,
                args.o,
                formats,
                args.preset,
                args.force,
                variables,
                fm,
                loc,
                jobs=args.jobs,
                fresh=args.fresh,
                scale=args.scale,
                fps=args.fps,
                draft=args.draft,
            )
    except (render.UsageError, encode.FfmpegMissing) as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except BoardError as exc:
        print_findings(exc.findings, args.json)
        return 1
    except OSError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except encode.FfmpegFailed as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 1
    print_findings(out.findings, args.json)
    if not out.outputs:
        return 1
    kept = f" ({out.reused} of {len(out.frame_hashes)} frames reused)" if out.reused else ""
    for path in out.outputs.values():
        print(f"wrote {path}{kept}", file=sys.stderr)
    return 0


def _batch(args: argparse.Namespace) -> int:
    """`batch`: one output per row; exit 1 if names clash or any row failed."""
    from reelspec import batch, render  # Playwright loads only for the verbs that draw

    def report(res: batch.RowResult) -> None:
        if args.json:
            print(json.dumps(res.to_dict()), flush=True)
            return
        print_findings(res.findings, False)
        done = ", ".join(str(p) for p in res.outputs.values()) or "failed"
        print(f"row {res.row} {res.out}: {done}", file=sys.stderr)

    formats = args.format.split(",") if args.format else None
    try:
        rows = batch.load_rows(args.rows)
        results = batch.batch(
            args.board,
            rows,
            args.o,
            formats,
            args.preset,
            args.force,
            args.vars,
            dict(args.var),
            args.font_mode,
            report,
            args.locale,
        )
    except batch.BatchError as exc:
        if not exc.findings:
            print(f"reelspec: {exc}", file=sys.stderr)
            return 2
        print_findings(exc.findings, args.json)
        return 1
    except (render.UsageError, encode.FfmpegMissing, OSError) as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    return 0 if all(r.ok for r in results) else 1


def _boards(patterns: Sequence[str]) -> list[Path]:
    """`build`'s board globs (`**` included), expanded in order, each board once.

    Locale files (`i18n/`) and the build cache (`.reelspec/`) are not boards.
    """
    found: dict[Path, None] = {}
    for pattern in patterns:
        matches = sorted(glob.glob(pattern, recursive=True)) or [pattern]
        paths = (Path(m) for m in matches)
        found |= dict.fromkeys(p for p in paths if not {"i18n", ".reelspec"} & set(p.parts[:-1]))
    return list(found)


def _build(args: argparse.Namespace) -> int:
    """`build`: render boards whose input hash changed; exit 1 if any board failed."""
    from reelspec import build, render  # Playwright loads only for the verbs that draw

    def report(res: build.BoardResult) -> None:
        if args.json:
            print(json.dumps(res.to_dict()), flush=True)
            return
        print_findings(res.findings, False)
        state = "failed" if not res.ok else "wrote" if res.rendered else "unchanged"
        print(f"{res.board}: {state} {', '.join(res.outputs)}".rstrip(), file=sys.stderr)

    boards = _boards(args.boards)
    if missing := [str(b) for b in boards if not b.is_file()]:
        print(f"reelspec: no board matches {', '.join(missing)}", file=sys.stderr)
        return 2
    formats = args.format.split(",") if args.format else None
    try:
        results = build.build(
            boards,
            args.manifest,
            formats,
            args.preset,
            args.force,
            _variables(args),
            args.font_mode,
            args.locale or "all",
            report,
        )
    except (render.UsageError, encode.FfmpegMissing, OSError) as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    return 0 if all(r.ok for r in results) else 1


def _jobs(value: str) -> int:
    if not value.isdecimal() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"{value!r} is not a whole number of 1 or more")
    return int(value)


def _scale(value: str) -> float:
    if not 0.25 <= (number := float(value)) <= 4:
        raise argparse.ArgumentTypeError("a size from 0.25 to 4")
    return number


def _seconds(value: str) -> float:
    if not 0.05 <= (number := float(value)) < math.inf:
        raise argparse.ArgumentTypeError("0.05 seconds or more")
    return number


def _times(value: str) -> list[float]:
    try:
        return [float(t) for t in value.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("seconds with commas between, such as 0.5,3") from None


def _fps(value: str) -> int:
    if not 1 <= (number := int(value)) <= 60:
        raise argparse.ArgumentTypeError("1 to 60 frames a second")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelspec",
        description="Storyboards an agent can check, rendered to GIF and MP4.",
        epilog=GUIDE_HINT + " `reelspec guide skill` has the whole write, check, render loop.",
    )
    parser.add_argument("--version", action="version", version=f"reelspec {__version__}")
    sub = parser.add_subparsers(dest="verb")
    guide = sub.add_parser("guide", help="how to plan a good video; read it before a first board")
    guide.add_argument(
        "topic",
        nargs="?",
        choices=GUIDES,
        default="promo",
        help="promo (default): from a product to an agreed outline; skill: the whole loop; "
        "inputs: live numbers, screenshots, brand kits; layouts: scenes without coordinates; "
        "styles: a saved look and blocks for every video; canvas, elements, motion, look, "
        "findings, verbs, pictures: one part of the skill each",
    )
    scenes = sub.add_parser("scenes", help="list registered names with one docs line each")
    scenes.add_argument(
        "--kind", choices=(*canvas.KINDS, *CATALOGUED[2:], "block"), default="template"
    )
    describe = sub.add_parser("describe", help="fields of any registered name, with defaults")
    describe.add_argument(
        "names",
        nargs="+",
        metavar="name",
        help="one or more; bg:TYPE for a background; template:, element: or action: picks a "
        "shared name",
    )
    describe.add_argument("--json", action="store_true", help="machine-readable output")
    sub.add_parser("schema", help="print the storyboard JSON Schema")
    example = sub.add_parser("example", help="print an example storyboard")
    example.add_argument(
        "name", nargs="?", help="a template name, or walkthrough (default: the README demo)"
    )
    ready = sub.add_parser("setup", help="get this computer ready: ffmpeg and the browser")
    ready.add_argument("--json", action="store_true", help="machine-readable output")
    ready.add_argument(
        "--skill",
        action="store_true",
        help="also copy the skill to ~/.agents/skills/, and to ~/.claude/skills/ if you use it",
    )
    ready.add_argument(
        "--force", action="store_true", help="with --skill: replace a copy changed by hand"
    )
    check = sub.add_parser("check", help="find problems: text, timing, layout, budgets")
    check.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    check.add_argument("--preset", help="output preset (default: the board's, else readme-gif)")
    _var_args(check)
    _locale_arg(check, "all")
    check.add_argument("--json", action="store_true", help="findings as JSON on stdout")
    check.add_argument("--info", action="store_true", help="also show info findings")
    check.add_argument(
        "--boxes", action="store_true", help="print each element's box: scene/id x y w h"
    )
    _font_args(check)
    _seed_arg(check)
    still = sub.add_parser("still", help="PNG of the frame at time t")
    _board_args(still)
    still.add_argument("--t", type=float, required=True, help="time in seconds")
    still.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    still.add_argument("--transparent", action="store_true", help="leave the background out")
    sheet = sub.add_parser("sheet", help="contact-sheet PNG, one tile per scene or per moment")
    _board_args(sheet)
    pick = sheet.add_mutually_exclusive_group()
    pick.add_argument(
        "--every", type=_seconds, metavar="S", help="a tile every S seconds, not one per scene"
    )
    pick.add_argument(
        "--t", type=_times, default=(), metavar="T,T,...", help="a tile at each of these seconds"
    )
    sheet.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    styles = sub.add_parser("styles", help="PNG of the board in every built-in theme")
    _board_args(styles)
    styles.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    pics = sub.add_parser(
        "pictures", help="a picture per scene at each store's sizes; without a board, the stores"
    )
    pics.add_argument("board", type=Path, nargs="?", help="storyboard file (YAML or JSON)")
    pics.add_argument(
        "--store", metavar="A,B", help="comma list of stores (default: the board's `stores`)"
    )
    pics.add_argument(
        "-o", type=Path, metavar="DIR", help="output folder (default: <board>-pictures)"
    )
    pics.add_argument(
        "--sheet", type=Path, metavar="FILE.png", help="also every picture on one contact sheet"
    )
    pics.add_argument("--force", action="store_true", help="draw despite check errors")
    pics.add_argument("--json", action="store_true", help="findings as JSON on stdout")
    _locale_arg(pics, "the first")
    _var_args(pics)
    _font_args(pics)
    _seed_arg(pics)
    render = sub.add_parser("render", help="render to <base>.gif / .mp4 / .mov / .webm")
    _board_args(render)
    render.add_argument("-o", type=Path, metavar="BASE", help="output base (default: board name)")
    render.add_argument(
        "--format",
        help="comma list of gif, mp4, mov (to lay over footage in a video editor),"
        " webm (for a web page), these two without background; default: the preset's",
    )
    render.add_argument(
        "--jobs",
        type=_jobs,
        metavar="N",
        help="pages that draw frames at once (default: REELSPEC_JOBS, else one per CPU, up to 4)",
    )
    render.add_argument(
        "--fresh",
        action="store_true",
        help="draw every frame again, also those kept from the last render of this output",
    )
    render.add_argument(
        "--draft",
        action="store_true",
        help="a quick look, written to <out>.draft.<format>: half the size and at most 15 frames "
        "a second, same layout and timing",
    )
    render.add_argument(
        "--scale",
        type=_scale,
        metavar="N",
        help="picture size, times the preset's: 0.25 to 4 (2 on a 1080p preset gives 4K); "
        "a GIF never grows",
    )
    render.add_argument(
        "--fps",
        type=_fps,
        metavar="N",
        help="frames a second, 1 to 60 (default: the preset's); a GIF stops at 50",
    )
    batch = sub.add_parser("batch", help="one render per row of a CSV/JSON/JSONL/YAML file")
    _board_args(batch)
    batch.add_argument("--rows", type=Path, required=True, help="rows file; columns become vars")
    batch.add_argument(
        "-o", required=True, metavar="BASE", help='output base per row, e.g. "out/{{row.slug}}"'
    )
    batch.add_argument(
        "--format",
        "--formats",
        dest="format",
        help="comma list of gif, mp4, mov, webm (default: preset's)",
    )
    build = sub.add_parser("build", help="render only boards whose input hash changed")
    build.add_argument("boards", nargs="+", metavar="GLOB", help="board files or globs (** ok)")
    build.add_argument(
        "--manifest",
        type=Path,
        default=Path(".reelspec/manifest.json"),
        help="board -> input hash -> outputs (default: .reelspec/manifest.json)",
    )
    _locale_arg(build, "all")
    build.add_argument("--preset", help="output preset (default: each board's, else readme-gif)")
    build.add_argument("--force", action="store_true", help="draw despite check errors")
    build.add_argument(
        "--format",
        "--formats",
        dest="format",
        help="comma list of gif, mp4, mov, webm (default: preset's)",
    )
    _var_args(build)
    build.add_argument("--json", action="store_true", help="one JSON line per board on stdout")
    _font_args(build)
    _seed_arg(build)
    capture.add_parser(sub)
    framing.add_parser(sub)
    brand_import.add_parser(sub)
    palettes.add_parser(sub)
    find.add_parser(sub)
    catalog.add_parser(sub)
    kit_verbs.add_parser(sub)
    mcp_server.add_parser(sub)
    trust.add_parser(sub)
    app_command.add_parser(sub)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verb == "setup":
        if args.force and not args.skill:
            parser.error("--force goes with --skill")
        from reelspec import setup

        return setup.run(args, SKILL_DIR)
    if args.verb == "check":
        with seeded(args.seed):
            return _check(args)
    if args.verb == "pictures" and args.board is None:
        from reelspec import pictures

        print(pictures.listing(), end="")
        return 0
    if args.verb in ("pictures", "still", "sheet", "styles", "render"):
        with seeded(args.seed):
            return _draw(args)
    if args.verb == "batch":
        with seeded(args.seed):
            return _batch(args)
    if args.verb == "build":
        with seeded(args.seed):
            return _build(args)
    if args.verb == "capture":
        return capture.run(args)
    if args.verb == "frame":
        return framing.run(args)
    if args.verb == "brand":
        return brand_import.run(args)
    if args.verb == "palette":
        return palettes.run(args)
    if args.verb == "mcp":
        return mcp_server.run(args)
    if args.verb == "app":
        return app_command.run(args)
    if args.verb == "trust":
        return trust.run(args)
    if args.verb == "kit":
        return kit_verbs.run(args)
    if args.verb in catalog.VERBS:
        return catalog.run(args)
    if args.verb in ("find", "scenes", "describe", "schema"):  # installed and listed plugins too
        for f in plugins.load(Path.cwd()):
            print(f"reelspec: {f.code} {f.message}", file=sys.stderr)
    if args.verb == "find":
        return find.run(args)
    if args.verb == "scenes":
        sys.stdout.write(scenes_text(args.kind))
    elif args.verb == "describe":
        found = {name: describe_any(name) for name in args.names}
        for name in (n for n, info in found.items() if info is None):
            print(f"reelspec: {unknown(name)}", file=sys.stderr)
        infos = {n: info for n, info in found.items() if info is not None}
        if args.json and infos:  # one name: its object; several: one object by name
            print(
                json.dumps(infos if len(args.names) > 1 else next(iter(infos.values())), indent=2)
            )
        elif not args.json:
            for info in infos.values():
                _print_described(info)
            if any("element" in info for info in infos.values()):
                print("every element also takes id, a place, in, skin: `reelspec guide canvas`")
        return 2 if len(infos) < len(found) else 0
    elif args.verb == "schema":
        print(json.dumps(build_schema(), indent=2))
    elif args.verb == "example":
        board = example_text(args.name)
        if board is None:
            print(f"reelspec: {unknown(args.name)}", file=sys.stderr)
            return 2
        sys.stdout.write(board)
        print(f"reelspec: {GUIDE_HINT}", file=sys.stderr)  # stdout stays a clean board
    elif args.verb == "guide":
        sys.stdout.write((SKILL_DIR / GUIDES[args.topic]).read_text(encoding="utf-8"))
    else:
        parser.print_help()
    return 0

"""Command-line entry point for reelspec."""

import argparse
import json
import sys
from collections.abc import Sequence
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml

from reelspec import __version__, encode
from reelspec.model import BoardError, Finding
from reelspec.templates import TEMPLATES, TRANSITIONS, Json, Template, build_schema

EXAMPLE = "readme-demo.yaml"


def _type(frag: Json) -> str:
    """A short human type name for a schema fragment."""
    if "$ref" in frag:
        return str(frag["$ref"]).rsplit("/", 1)[-1]
    if "const" in frag:
        return json.dumps(frag["const"])
    if "enum" in frag:
        return "|".join(map(str, frag["enum"]))
    for key in ("anyOf", "oneOf"):
        if key in frag:
            return " | ".join(_type(f) for f in frag[key])
    kind = frag.get("type", "any")
    if kind == "object" and "properties" in frag:
        need = set(frag.get("required", []))
        return "{" + ", ".join(k if k in need else f"{k}?" for k in frag["properties"]) + "}"
    if kind == "array":
        return f"list[{_type(frag.get('items', {}))}]"
    return "|".join(kind) if isinstance(kind, list) else str(kind)


def _objects(frag: Json, path: str) -> list[tuple[str, Json]]:
    """(path, object schema) for each object `frag` can be, `[]` marking list items."""
    out: list[tuple[str, Json]] = []
    for branch in frag.get("anyOf") or frag.get("oneOf") or [frag]:
        if branch.get("type") == "object" and "properties" in branch:
            out.append((path, branch))
        elif branch.get("type") == "array":
            out += _objects(branch.get("items", {}), f"{path}[]")
    return out


def _nested(path: str, frag: Json) -> list[Json]:
    """Dotted entries for the fields inside `frag`; a list of plain values ends in `[]`."""
    out: list[Json] = []
    for at, schema in _objects(frag, path):
        need = set(schema.get("required", []))
        for key, sub in schema["properties"].items():
            name, kind = f"{at}.{key}", _type(sub)
            if sub.get("type") == "array" and not _objects(sub, ""):
                name, kind = f"{name}[]", _type(sub.get("items", {}))
            out.append({"name": name, "type": kind, "required": key in need, "default": None})
            out += _nested(name, sub)
    return out


def _describe(tpl: Template) -> Json:
    required = set(tpl.schema.get("required", []))
    fields: list[Json] = []
    for name, frag in tpl.schema["properties"].items():
        fields.append(
            {"name": name, "type": _type(frag), "required": name in required, "default": None}
        )
        fields += _nested(name, frag)
    fields = list({f["name"]: f for f in fields}.values())  # oneOf branches may repeat a field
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


def _example(name: str | None) -> str:
    if name is None:
        return files("reelspec").joinpath("examples", EXAMPLE).read_text(encoding="utf-8")
    tpl = TEMPLATES[name]
    board: Any = {"version": 1, "title": f"{name} example", "scenes": [{name: tpl.example}]}
    return yaml.safe_dump(board, sort_keys=False)


def _unknown(name: str) -> int:
    print(f"reelspec: unknown template {name!r}; see `reelspec scenes`", file=sys.stderr)
    return 2


def _var(text: str) -> tuple[str, str]:
    key, sep, value = text.partition("=")
    if not sep or not key:
        raise argparse.ArgumentTypeError(f"expected k=v, got {text!r}")
    return key, value


def _board_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    p.add_argument("--preset", help="output preset (default: the board's, else readme-gif)")
    p.add_argument("--force", action="store_true", help="draw despite check errors")
    p.add_argument("--var", type=_var, action="append", default=[], metavar="K=V")
    p.add_argument("--json", action="store_true", help="findings as JSON on stdout")


def print_findings(findings: list[Finding], as_json: bool) -> None:
    """Findings as the spec's JSON on stdout, or one `CODE pointer: message` line each on stderr."""
    if as_json:
        ok = not any(f.severity == "error" for f in findings)
        print(json.dumps({"ok": ok, "findings": [f.to_dict() for f in findings]}, indent=2))
        return
    for f in findings:
        print(f"{f.severity} {f.code} {f.pointer or '/'}: {f.message}", file=sys.stderr)


def _check(args: argparse.Namespace) -> int:
    """`check`: findings as text or JSON; exit 1 on errors, 2 on usage problems."""
    from reelspec import render  # Playwright loads only for the verbs that need a page

    try:
        out = render.check(args.board, args.preset, dict(args.var))
    except render.UsageError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except BoardError as exc:
        print_findings(exc.findings, args.json)
        return 1
    except OSError as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    print_findings(out.findings, args.json)
    return 1 if out.errors else 0


def _draw(args: argparse.Namespace) -> int:
    from reelspec import render  # Playwright loads only for the verbs that draw

    variables = dict(args.var)
    try:
        if args.verb == "still":
            out = render.still(args.board, args.t, args.o, args.preset, args.force, variables)
        elif args.verb == "sheet":
            from reelspec import sheet

            out = sheet.sheet(args.board, args.o, args.preset, args.force, variables)
        else:
            formats = args.format.split(",") if args.format else None
            out = render.render(args.board, args.o, formats, args.preset, args.force, variables)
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
    for path in out.outputs.values():
        print(f"wrote {path}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reelspec",
        description="Storyboards an agent can check, rendered to GIF and MP4.",
    )
    parser.add_argument("--version", action="version", version=f"reelspec {__version__}")
    sub = parser.add_subparsers(dest="verb")
    sub.add_parser("scenes", help="list templates with one docs line each")
    describe = sub.add_parser("describe", help="fields of a template, with types and defaults")
    describe.add_argument("template")
    describe.add_argument("--json", action="store_true", help="machine-readable output")
    sub.add_parser("schema", help="print the storyboard JSON Schema")
    example = sub.add_parser("example", help="print an example storyboard")
    example.add_argument("name", nargs="?", help="a template name (default: the README demo)")
    check = sub.add_parser("check", help="find problems: text, timing, layout, budgets")
    check.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    check.add_argument("--preset", help="output preset (default: the board's, else readme-gif)")
    check.add_argument("--var", type=_var, action="append", default=[], metavar="K=V")
    check.add_argument("--json", action="store_true", help="findings as JSON on stdout")
    still = sub.add_parser("still", help="PNG of the frame at time t")
    _board_args(still)
    still.add_argument("--t", type=float, required=True, help="time in seconds")
    still.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    sheet = sub.add_parser("sheet", help="contact-sheet PNG, one tile per scene")
    _board_args(sheet)
    sheet.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    render = sub.add_parser("render", help="render to <base>.gif / <base>.mp4")
    _board_args(render)
    render.add_argument("-o", type=Path, metavar="BASE", help="output base (default: board name)")
    render.add_argument("--format", help="comma list of gif, mp4 (default: the preset's)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verb == "check":
        return _check(args)
    if args.verb in ("still", "sheet", "render"):
        return _draw(args)
    if args.verb == "scenes":
        width = max(map(len, TEMPLATES))
        for tpl in TEMPLATES.values():
            print(f"{tpl.name:<{width}}  {tpl.doc}")
    elif args.verb == "describe":
        if args.template not in TEMPLATES:
            return _unknown(args.template)
        info = _describe(TEMPLATES[args.template])
        if args.json:
            print(json.dumps(info, indent=2))
        else:
            print(f"{info['template']}: {info['doc']} (animation {info['anim_seconds']}s)")
            for f in info["fields"]:
                need = "required" if f["required"] else f"default: {f['default'] or '-'}"
                print(f"  {f['name']}: {f['type']}  ({need})")
    elif args.verb == "schema":
        print(json.dumps(build_schema(), indent=2))
    elif args.verb == "example":
        if args.name is not None and args.name not in TEMPLATES:
            return _unknown(args.name)
        sys.stdout.write(_example(args.name))
    else:
        parser.print_help()
    return 0

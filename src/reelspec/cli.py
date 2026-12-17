"""Command-line entry point for reelspec."""

import argparse
import json
import sys
from collections.abc import Sequence
from importlib.resources import files
from typing import Any

import yaml

from reelspec import __version__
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
    if kind == "array":
        return f"list[{_type(frag.get('items', {}))}]"
    return "|".join(kind) if isinstance(kind, list) else str(kind)


def _describe(tpl: Template) -> Json:
    required = set(tpl.schema.get("required", []))
    fields: list[Json] = [
        {"name": name, "type": _type(frag), "required": name in required, "default": None}
        for name, frag in tpl.schema["properties"].items()
    ]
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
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

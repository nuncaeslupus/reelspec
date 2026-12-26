"""Local resolvers: `count:` (files matching a glob), `json:` (a value in a JSON file), `table:`
(the columns of a CSV or JSON file, as the `data` header takes them) and `env:` (a `REELSPEC_*`
environment variable). File paths are relative to the board and never leave
its directory."""

import json
import os
from pathlib import Path
from typing import Any

from reelspec import sums
from reelspec.resolvers import Resolver, inside, register
from reelspec.vars import ResolveError


def count(pattern: str, base: Path) -> int:
    if not pattern:
        raise ResolveError("count: needs a glob")
    if Path(pattern).is_absolute() or ".." in Path(pattern).parts:
        raise ResolveError(f"{pattern!r} is outside the board's directory")
    root = base.resolve()
    matches = [p for p in root.glob(pattern) if p.is_file()]
    for p in matches:
        inside(root, str(p.relative_to(root)))
    return len(matches)


def pointer(doc: Any, ptr: str) -> Any:
    """RFC 6901: `/a/0/b`, with `~1` for `/` and `~0` for `~`."""
    if not ptr:
        return doc
    node = doc
    for raw in ptr.lstrip("/").split("/"):
        key = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, dict) and key in node:
            node = node[key]
        elif isinstance(node, list) and key.isdigit() and int(key) < len(node):
            node = node[int(key)]
        else:
            raise ResolveError(f"no value at #{ptr}")
    return node


def json_value(arg: str, base: Path) -> Any:
    rel, _, ptr = arg.partition("#")
    path = inside(base, rel)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ResolveError(f"cannot read {rel}: {exc}") from exc
    return pointer(doc, ptr)


def table(arg: str, base: Path) -> Any:
    """Every column by name, or the one after `#`."""
    rel, _, name = arg.partition("#")
    path = inside(base, rel)
    try:
        found = sums.columns(path.read_text(encoding="utf-8-sig"), path.suffix.lower())
    except (OSError, ValueError) as exc:
        raise ResolveError(f"cannot read {rel}: {exc}") from exc
    if name and name not in found:
        raise ResolveError(f"{rel} has no column {name!r}; it has {', '.join(found)}")
    return found[name] if name else found


def env_value(name: str, base: Path) -> str:
    """Only `REELSPEC_*` variables: a board must not render tokens or other secrets."""
    if not name.startswith("REELSPEC_"):
        raise ResolveError(f"env: reads only REELSPEC_* variables, not {name!r}")
    if name not in os.environ:
        raise ResolveError(f"environment variable {name!r} is not set")
    return os.environ[name]


register(
    Resolver(
        "count:",
        "Number of files matching a glob.",
        "glob, relative to the board",
        "filesystem",
        count,
    )
)
register(
    Resolver(
        "json:",
        "A value from a JSON file.",
        "file#/json/pointer, relative to the board",
        "filesystem",
        json_value,
    )
)
register(
    Resolver(
        "table:",
        "A column of a CSV or JSON file, as a list (`type: list`); `data:` takes them all.",
        "file#column, relative to the board",
        "filesystem",
        table,
    )
)
register(
    Resolver(
        "env:", "A REELSPEC_* environment variable.", "variable name", "environment", env_value
    )
)

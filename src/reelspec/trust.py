"""`reelspec trust`: which project folders may run their own plugin code.

A plugin listed in a project's `reelspec.toml` is Python, and every verb reads the project, so a
downloaded one would run its code at the first `check`. So it stays off until the user says once,
for that folder, that it may run:

    reelspec trust [DIR]             the project DIR is in (default: here)
    reelspec trust [DIR] --remove    take that back
    reelspec trust --list            the folders trusted on this computer

- Kept in `~/.reelspec/trusted.json`, never in the project, which could trust itself there.
- It covers the folder with that `reelspec.toml` alone, not projects inside it, and stays when
  the plugins change, as a pull may do.
- Until then `plugins.load` runs none of the listed plugins and says so (`W-TRUST`). Installed
  plugins always load: installing one was the choice.
- `REELSPEC_TRUST=1` trusts every project, for CI and containers that run your own ones.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from reelspec.parts import CONFIG, load_project

ENV = "REELSPEC_TRUST"


def _file() -> Path:
    return Path.home() / ".reelspec" / "trusted.json"


def folders() -> list[str]:
    """The trusted folders; none when the file is not there or is not a list of them."""
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [f for f in data if isinstance(f, str)] if isinstance(data, list) else []


def _save(names: list[str]) -> None:
    file = _file()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(sorted(set(names)), indent=1) + "\n", encoding="utf-8")


def trusted(folder: Path) -> bool:
    """Whether the project whose `reelspec.toml` is in `folder` may run its plugins."""
    return os.environ.get(ENV) == "1" or str(folder.resolve()) in folders()


def add(folder: Path) -> None:
    _save([*folders(), str(folder.resolve())])


def remove(folder: Path) -> None:
    _save([f for f in folders() if f != str(folder.resolve())])


def add_parser(sub: Any) -> None:
    p = sub.add_parser("trust", help="let a project folder run its own plugins, asked once")
    p.add_argument("folder", type=Path, nargs="?", default=Path("."), help="default: here")
    p.add_argument("--remove", action="store_true", help="stop trusting it")
    p.add_argument("--list", action="store_true", help="the folders trusted on this computer")


def run(args: argparse.Namespace) -> int:
    if args.list:
        for name in folders():
            print(name)
        return 0
    project = load_project(args.folder)
    if project.config is None:
        print(f"reelspec: no {CONFIG} in {args.folder.resolve()} or above it", file=sys.stderr)
        return 2
    root = project.config.parent
    if args.remove:
        remove(root)
        print(f"{root} is no longer trusted: its plugins do not run", file=sys.stderr)
        return 0
    if not project.plugin_paths:
        print(f"nothing to trust: {project.config} lists no plugins", file=sys.stderr)
        return 0
    add(root)
    print(f"{root} is trusted: these plugins run from now on", file=sys.stderr)
    for path in project.plugin_paths:
        print(f"  {path.relative_to(root).as_posix()}", file=sys.stderr)
    return 0

"""Plugin API v1 (v0.6 R42): code plugins add elements, actions, backgrounds, transitions,
resolvers, checks and presets through one `api`, the one the built-ins use.

```python
reelspec_api = 1             # the plugin API this plugin was written for

def reelspec_plugin(api):    # api.version == 1
    api.element(Element(name="ticket", doc="…", schema={...}, actions=("fade-in",),
                        style_keys=("radius", "fill"), measure=lambda el: (320, 120)),
                js="ticket.js")
    api.action(Action(...), js=...)   api.background(Background(...))
    api.transition(name, doc, js=...) api.resolver(Resolver(...))
    api.check(Check(name, doc, run))  api.preset(Preset(...))
```

- A plugin is a package installed under the entry-point group `reelspec.plugins`, or a
  directory (a package) or `.py` file listed in `reelspec.toml` under `[plugins] paths`.
  Nothing else in a project folder is imported.
- Its JS files (paths relative to the plugin) are read here and injected by the Session
  after the built-in scripts. They call `reelspec.register.element(name, def)`, `.action`
  `.transition` and `.background` (`{init?, draw}`, as in `runtime/backgrounds.js`) on the page.
- A plugin's registrations apply only when it loads whole: a load error, an `api` version
  other than `API_VERSION`, a missing JS file or a name another source already has (a
  built-in or another plugin) is one `E-PLUGIN` with the plugin's path, and none apply.
- Each plugin loads once per process; its findings are returned on every later `load`.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from importlib.metadata import entry_points
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # imported late: the registries' modules import this one
    from reelspec.actions import Action
    from reelspec.backgrounds import Background
    from reelspec.elements import Element
    from reelspec.model import Finding
    from reelspec.presets import Preset
    from reelspec.resolvers import Resolver

Json = dict[str, Any]
API_VERSION = 1
GROUP = "reelspec.plugins"
BUILTIN = "built-in"
KINDS = ("element", "action", "background", "transition", "resolver", "check", "preset")


@dataclass(frozen=True)
class Check:
    name: str
    doc: str
    run: Callable[[Json], list[Finding]]  # a resolved board -> findings


OWNERS: dict[tuple[str, str], str] = {}  # (kind, name) -> the source that registered it
CHECKS: dict[str, Check] = {}
SCRIPTS: list[str] = []  # plugin JS, in load order; the Session injects what it lacks
LOADED: dict[str, list[Finding]] = {}  # plugin source -> its findings


class PluginError(Exception):
    pass


def _registry(kind: str) -> dict[str, Any] | list[str]:
    if kind == "element":
        from reelspec.elements import ELEMENTS

        return ELEMENTS
    if kind == "action":
        from reelspec.actions import ACTIONS

        return ACTIONS
    if kind == "background":
        from reelspec.backgrounds import BACKGROUNDS

        return BACKGROUNDS
    if kind == "transition":
        from reelspec.templates import TRANSITIONS

        return TRANSITIONS
    if kind == "resolver":
        from reelspec.resolvers import RESOLVERS

        return RESOLVERS
    if kind == "preset":
        from reelspec.presets import load_presets

        return load_presets()
    return CHECKS


def _add(kind: str, name: str, entry: Any) -> None:
    reg = _registry(kind)
    if isinstance(reg, list):
        reg.append(name)
        return
    reg[name] = entry
    if kind == "background":
        from reelspec.backgrounds import FIELDS

        FIELDS["type"]["enum"].append(name)


class Api:
    """What `reelspec_plugin(api)` registers through; nothing applies until `commit`."""

    version = API_VERSION

    def __init__(self, source: str, root: Path | None = None) -> None:
        self.source, self.root = source, root
        self._pending: list[tuple[str, str, Any]] = []
        self._scripts: list[str] = []

    def element(self, element: Element, js: str | None = None) -> None:
        self._put("element", element.name, element, js)

    def action(self, action: Action, js: str | None = None) -> None:
        for name in ("repeat", "stagger"):  # every timeline entry's own (`timing`)
            if name in action.params.get("properties", {}):
                raise PluginError(f"action {action.name!r}: rename its param {name!r}, which every"
                                  " action has now")  # fmt: skip
        self._put("action", action.name, action, js)

    def background(self, background: Background, js: str | None = None) -> None:
        self._put("background", background.name, background, js)

    def transition(self, name: str, doc: str, js: str | None = None) -> None:
        self._put("transition", name, doc, js)

    def resolver(self, resolver: Resolver) -> None:
        self._put("resolver", resolver.name, resolver, None)

    def check(self, check: Check) -> None:
        self._put("check", check.name, check, None)

    def preset(self, preset: Preset) -> None:
        self._put("preset", preset.name, preset, None)

    def _put(self, kind: str, name: str, entry: Any, js: str | None) -> None:
        owner = OWNERS.get((kind, name))
        if owner is None and self.source != BUILTIN and name in _registry(kind):
            owner = BUILTIN
        if owner is not None and owner != self.source:
            raise PluginError(f"{kind} {name!r} clashes with the one from {owner}")
        if any(k == kind and n == name for k, n, _ in self._pending):
            raise PluginError(f"{kind} {name!r} is registered twice")
        self._pending.append((kind, name, entry))
        if js is not None:
            path = (self.root or Path.cwd()) / js
            if not path.is_file():
                raise PluginError(f"JS file {js} is missing ({path})")
            text = path.read_text(encoding="utf-8")
            if text not in self._scripts:
                self._scripts.append(text)

    def commit(self) -> None:
        for kind, name, entry in self._pending:
            OWNERS[(kind, name)] = self.source
            _add(kind, name, entry)
        SCRIPTS.extend(self._scripts)


def _import_path(path: Path) -> ModuleType:
    """A listed plugin directory (package) or `.py` file, under a name of its own."""
    init = path / "__init__.py" if path.is_dir() else path
    if not init.is_file():
        raise PluginError("no such plugin (a package directory or a .py file)")
    name = "reelspec_plugin_" + hashlib.sha256(str(path).encode()).hexdigest()[:12]
    dirs = [str(path)] if path.is_dir() else None
    spec = importlib.util.spec_from_file_location(name, init, submodule_search_locations=dirs)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(source: str, get: Callable[[], Any], root: Callable[[Any], Path]) -> list[Finding]:
    """Load one plugin once: import it, check its api version, register, commit."""
    from reelspec.model import Finding

    if source in LOADED:
        return LOADED[source]
    try:
        obj = get()
        module = obj if isinstance(obj, ModuleType) else sys.modules[obj.__module__]
        version = getattr(module, "reelspec_api", None)
        if version != API_VERSION:
            raise PluginError(
                f"written for plugin api {version} (`reelspec_api`), this reelspec has"
                f" api {API_VERSION}"
            )
        api = Api(source, root(module))
        (obj if callable(obj) else module.reelspec_plugin)(api)
        api.commit()
        LOADED[source] = []
    except Exception as exc:  # a plugin's own code may raise anything
        why = str(exc) if isinstance(exc, PluginError) else f"{type(exc).__name__}: {exc}"
        LOADED[source] = [Finding("", "E-PLUGIN", "error", f"plugin {source}: {why}")]
    return LOADED[source]


def _module_dir(module: Any) -> Path:
    return Path(module.__file__).parent


def load(base: Path) -> list[Finding]:
    """Load the installed plugins and those the project of a board in `base` lists;
    `E-PLUGIN` findings for those that did not load."""
    from reelspec.parts import load_project

    found: list[Finding] = []
    for ep in sorted(entry_points(group=GROUP), key=lambda e: e.name):
        found += _run(f"{ep.name} ({ep.value})", ep.load, _module_dir)
    for path in load_project(base).plugin_paths:
        found += _run(str(path), partial(_import_path, path), _module_dir)
    return found


def run_checks(board: Json) -> list[Finding]:
    """Every plugin check's findings on a resolved board."""
    return [f for check in CHECKS.values() for f in check.run(board)]

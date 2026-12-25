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
  Nothing else in a project folder is imported, and those only once the user trusts the
  folder (see `trust`); until then they are one `W-TRUST`.
- Its JS files (paths relative to the plugin) are read here and injected by the Session
  after the built-in scripts. They call `reelspec.register.element(name, def)`, `.action`
  `.transition` and `.background` (`{init?, draw}`, as in `runtime/backgrounds.js`) on the page,
  which allows no `eval`.
- A plugin's registrations apply only when it loads whole: a load error, an `api` version
  other than `API_VERSION`, a missing JS file or a name another source already has (a
  built-in or another plugin) is one `E-PLUGIN` with the plugin's path, and none apply.
- An installed plugin loads once per process. A listed one stays registered while the boards
  read belong to its project: `load` for another project, or after a file of the plugin changed,
  takes its registrations back first, so a board sees only the plugins of its own project.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import sys
from collections.abc import Callable
from contextlib import suppress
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
SCRIPTS: list[str] = []  # plugin JS, in load order; the Session keeps its page to these
LOADED: dict[str, list[Finding]] = {}  # installed plugin -> its findings


@dataclass(frozen=True)
class _Listed:
    """A plugin of the current project: what it was read from, and what loading it gave."""

    path: Path
    js: tuple[Path, ...]
    stamp: tuple[Any, ...]  # `_stamp` when it loaded
    api: Api | None  # None: it did not load, so it registered nothing
    findings: list[Finding]


LISTED: list[_Listed] = []  # the current project's, in the order of its reelspec.toml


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


def _drop(kind: str, name: str) -> None:
    """Take back what `_add` did."""
    reg = _registry(kind)
    if isinstance(reg, list):
        reg.remove(name)
        return
    del reg[name]
    if kind == "background":
        from reelspec.backgrounds import FIELDS

        FIELDS["type"]["enum"].remove(name)


class Api:
    """What `reelspec_plugin(api)` registers through; nothing applies until `commit`."""

    version = API_VERSION

    def __init__(self, source: str, root: Path | None = None) -> None:
        self.source, self.root = source, root
        self._pending: list[tuple[str, str, Any]] = []
        self._scripts: list[str] = []
        self.js: list[Path] = []  # the JS files asked for, found or not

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
            self.js.append(path)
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

    def undo(self) -> None:
        for kind, name, _ in self._pending:
            del OWNERS[(kind, name)]
            _drop(kind, name)
        for text in self._scripts:
            SCRIPTS.remove(text)


def _module_name(path: Path) -> str:
    return "reelspec_plugin_" + hashlib.sha256(str(path).encode()).hexdigest()[:12]


def _import_path(path: Path) -> ModuleType:
    """A listed plugin directory (package) or `.py` file, under a name of its own."""
    init = path / "__init__.py" if path.is_dir() else path
    if not init.is_file():
        raise PluginError("no such plugin (a package directory or a .py file)")
    name = _module_name(path)
    dirs = [str(path)] if path.is_dir() else None
    spec = importlib.util.spec_from_file_location(name, init, submodule_search_locations=dirs)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run(
    source: str, get: Callable[[], Any], js: list[Path] | None = None
) -> tuple[Api | None, list[Finding]]:
    """Load one plugin: import it, check its api version, register, commit. The JS files it
    asked for are added to `js`, also when it does not load."""
    from reelspec.model import Finding

    api: Api | None = None
    try:
        obj = get()
        module = obj if isinstance(obj, ModuleType) else sys.modules[obj.__module__]
        version = getattr(module, "reelspec_api", None)
        if version != API_VERSION:
            raise PluginError(
                f"written for plugin api {version} (`reelspec_api`), this reelspec has"
                f" api {API_VERSION}"
            )
        api = Api(source, _module_dir(module))
        (obj if callable(obj) else module.reelspec_plugin)(api)
        api.commit()
        return api, []
    except Exception as exc:  # a plugin's own code may raise anything
        why = str(exc) if isinstance(exc, PluginError) else f"{type(exc).__name__}: {exc}"
        return None, [Finding("", "E-PLUGIN", "error", f"plugin {source}: {why}")]
    finally:
        if js is not None and api is not None:
            js += api.js


def _module_dir(module: Any) -> Path:
    return Path(module.__file__).parent


def _stamp(path: Path, js: tuple[Path, ...]) -> tuple[Any, ...]:
    """What tells an edited plugin from the one that loaded: its files' times and sizes."""
    own = [p for p in path.rglob("*") if "__pycache__" not in p.parts] if path.is_dir() else [path]
    out: list[Any] = []
    for file in sorted({*own, *js}):
        with suppress(OSError):  # one that is not there has no entry
            stat = file.stat()
            out.append((str(file), stat.st_mtime_ns, stat.st_size))
    return tuple(out)


def _unload() -> None:
    """Take back everything the current project's plugins registered. Their bytecode goes too:
    Python takes an edit in the same second that keeps a file's size for the old file."""
    while LISTED:
        plugin = LISTED.pop()
        if plugin.api is not None:
            plugin.api.undo()
        name = _module_name(plugin.path)
        for module in [m for m in sys.modules if m == name or m.startswith(name + ".")]:
            del sys.modules[module]
        for source in plugin.path.rglob("*.py") if plugin.path.is_dir() else [plugin.path]:
            with suppress(OSError):
                Path(importlib.util.cache_from_source(str(source))).unlink()


def _load_listed(listed: tuple[Path, ...]) -> list[Finding]:
    """Make `listed` the plugins of a project that are registered, unless they already are."""
    paths = list(dict.fromkeys(listed))  # one written twice (`p`, `./p`) is one plugin
    same = [p.path for p in LISTED] == paths
    if not same or any(p.stamp != _stamp(p.path, p.js) for p in LISTED):
        _unload()
        importlib.invalidate_caches()  # a module the plugin's folder gained since
        for path in paths:
            js: list[Path] = []
            api, found = _run(str(path), partial(_import_path, path), js)
            LISTED.append(_Listed(path, tuple(js), _stamp(path, tuple(js)), api, found))
    return [f for p in LISTED for f in p.findings]


def load(base: Path) -> list[Finding]:
    """Load the installed plugins and those the project of a board in `base` lists, and drop
    those of any other project; `E-PLUGIN` findings for those that did not load."""
    from reelspec import trust
    from reelspec.model import Finding
    from reelspec.parts import load_project

    found: list[Finding] = []
    for ep in sorted(entry_points(group=GROUP), key=lambda e: e.name):
        source = f"{ep.name} ({ep.value})"
        if source not in LOADED:
            _unload()  # an installed one goes first, whoever else has its names
            LOADED[source] = _run(source, ep.load)[1]
        found += LOADED[source]
    project = load_project(base)
    if project.config and project.plugin_paths and not trust.trusted(project.config.parent):
        root = project.config.parent
        names = ", ".join(repr(p.relative_to(root).as_posix()) for p in project.plugin_paths)
        why = (
            f"this project's own plugins ({names}) are code and did not run; if you trust it,"
            f" run `reelspec trust` once in {root}"
        )
        return [*found, *_load_listed(()), Finding("", "W-TRUST", "warning", why)]
    return found + _load_listed(project.plugin_paths)


def run_checks(board: Json) -> list[Finding]:
    """Every plugin check's findings on a resolved board."""
    return [f for check in CHECKS.values() for f in check.run(board)]

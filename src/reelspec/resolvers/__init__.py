"""Resolver registry and cache: `from:` strings in the `vars` header become values.

A from-string is a registered name followed by its argument: `count:assets/*.png`,
`gh:stars owner/repo`. Local resolvers (files, environment) run every time; network
resolvers go through `.reelspec/cache.json` beside the board, keyed by name and argument,
with the `fetched` time (TTL `defaults.var_ttl`, default 3600 s). Offline, a network
resolver gives its cached value, however old, or fails so the var's fallback applies.
"""

import json
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reelspec import vars
from reelspec.model import within
from reelspec.vars import ResolveError

DEFAULT_TTL = 3600.0
CACHE = Path(".reelspec") / "cache.json"


@dataclass(frozen=True)
class Resolver:
    name: str  # as written before the argument, e.g. "count:" or "gh:stars"
    doc: str
    argument: str
    source: str
    fetch: Callable[[str, Path], Any]  # (argument, board directory) -> value
    network: bool = False

    def describe(self) -> dict[str, Any]:
        return {
            "resolver": self.name,
            "doc": self.doc,
            "argument": self.argument,
            "source": self.source,
            "network": self.network,
        }


RESOLVERS: dict[str, Resolver] = {}


def register(res: Resolver) -> Resolver:
    RESOLVERS[res.name] = res
    return res


def lookup(name: str) -> Resolver | None:
    """A resolver by name; `count` finds `count:`."""
    return RESOLVERS.get(name) or RESOLVERS.get(name + ":")


def split(spec: str) -> tuple[Resolver, str]:
    """The resolver a from-string names (longest matching name) and its argument."""
    for name in sorted(RESOLVERS, key=len, reverse=True):
        if spec.startswith(name):
            return RESOLVERS[name], spec[len(name) :].strip()
    raise ResolveError(f"no resolver for {spec!r}; see `reelspec scenes --kind resolver`")


def inside(base: Path, rel: str) -> Path:
    """`rel` under `base`, symlinks followed; ResolveError when it leaves `base`."""
    root = base.resolve()
    path = (root / rel).resolve()
    if Path(rel).is_absolute() or not path.is_relative_to(root):
        raise ResolveError(f"{rel!r} is outside the board's directory")
    return path


class _Session:
    def __init__(self, base: Path, offline: bool, ttl: float) -> None:
        self.base, self.offline, self.ttl = base, offline, ttl
        self.file = base / CACHE
        self.tmp = self.file.with_name(self.file.name + ".tmp")
        self.own = within(base, self.file) and within(base, self.tmp)  # else go uncached
        self._cache: dict[str, Any] | None = None

    def cache(self) -> dict[str, Any]:
        if self._cache is None:
            try:
                data = json.loads(self.file.read_text(encoding="utf-8")) if self.own else {}
            except (OSError, ValueError):
                data = {}
            self._cache = data if isinstance(data, dict) else {}
        return self._cache

    def __call__(self, spec: str) -> Any:
        res, arg = split(spec)
        if not res.network:
            return _fetch(res, arg, self.base)
        key = f"{res.name} {arg}"
        entry = self.cache().get(key)
        if isinstance(entry, dict) and "value" in entry:
            fetched = entry.get("fetched")
            age = time.time() - (fetched if isinstance(fetched, int | float) else 0)
            if self.offline or age < self.ttl:
                return entry["value"]
        if self.offline:  # nothing cached for it
            raise ResolveError(f"offline and {key!r} is not in {CACHE}")
        value = _fetch(res, arg, self.base)
        self.cache()[key] = {"value": value, "fetched": time.time()}
        self._save()
        return value

    def _save(self) -> None:
        """Write the cache atomically; an unwritable directory just goes uncached."""
        if not self.own:
            return
        tmp = self.tmp
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(self.cache(), indent=2, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.file)
        except OSError:
            with suppress(OSError):
                tmp.unlink(missing_ok=True)


def _fetch(res: Resolver, arg: str, base: Path) -> Any:
    """A resolver's value; any failure surfaces as ResolveError."""
    try:
        return res.fetch(arg, base)
    except ResolveError:
        raise
    except Exception as exc:
        raise ResolveError(net.redact(f"{res.name} {arg}: {exc}")) from None


@contextmanager
def session(base: Path, offline: bool = False, ttl: float = DEFAULT_TTL) -> Iterator[None]:
    """Point `vars.resolve_source` at this board's resolvers while the block runs."""
    before = vars.resolve_source
    vars.resolve_source = _Session(base, offline, ttl)
    try:
        yield
    finally:
        vars.resolve_source = before


def ttl_of(raw: Any) -> float:
    """`defaults.var_ttl` when it is a non-negative number, else the default."""
    defaults = raw.get("defaults") if isinstance(raw, dict) else None
    ttl = defaults.get("var_ttl") if isinstance(defaults, dict) else None
    if isinstance(ttl, int | float) and not isinstance(ttl, bool) and ttl >= 0:
        return float(ttl)
    return DEFAULT_TTL


from reelspec.resolvers import local as local  # noqa: E402  (registers count:, json:, env:)
from reelspec.resolvers import net as net  # noqa: E402  (registers gh:*, npm:*, pypi:version)

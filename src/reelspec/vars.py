"""Typed vars: the `vars` header, sources by precedence, number formats and `{{name}}` filling.

A header entry is a plain value or `{value, from, type, format, fallback}`. Precedence,
highest first: `--var` and `--vars` (merged by the CLI, `--var` on top, passed in as
`overrides`), `REELSPEC_VAR_<NAME>`, the header `value`, its `from` source, then `fallback`.
`{{t.key}}` and `{{row.col}}` are reserved for i18n and batch, which pass them in `overrides`.
"""

import math
import os
import re
from collections.abc import Callable, Collection, Iterable, Mapping
from typing import Any

from reelspec.model import Finding, _pointer

Ptr = list[str | int]

PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][\w.-]*)\s*\}\}")
FORMATS = ("compact", "grouped", "percent", "fixed:N")
RESERVED = ("t", "row")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif")
HEX = re.compile(r"#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
COMPACT = ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k"))


class ResolveError(Exception):
    """A `from:` source could not give a value; the message is the resolver's reason."""


def _no_resolvers(spec: str) -> Any:
    raise ResolveError(f"no resolver for {spec!r}")


# Replaced by the resolver registry; called with the `from` string, returns the raw value.
resolve_source: Callable[[str], Any] = _no_resolvers


def scene_of(path: Ptr) -> int | None:
    return (
        path[1] if path[:1] == ["scenes"] and len(path) > 1 and isinstance(path[1], int) else None
    )


def finding(code: str, path: Ptr, message: str) -> Finding:
    return Finding(_pointer(path), code, "error", message, scene=scene_of(path))


def env_name(name: str) -> str:
    return "REELSPEC_VAR_" + re.sub(r"[-.]", "_", name).upper()


def _trim(x: float, digits: int) -> str:
    text = f"{x:.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def format_number(value: float, fmt: str) -> str:
    """`compact` 1.2k, `grouped` 1,234,567, `percent` (of 1) 42%, `fixed:N` N decimals."""
    if fmt == "compact":
        size, suffix = next(((n, u) for n, u in COMPACT if abs(round(value / n, 1)) >= 1), (1, ""))
        return _trim(value / size, 1) + suffix
    if fmt == "grouped":
        return f"{value:,}"
    if fmt == "percent":
        return _trim(value * 100, 1) + "%"
    digits = _fixed_digits(fmt)
    if digits is None:
        raise ValueError(f"unknown format {fmt!r}")
    return f"{value:.{digits}f}"


def _fixed_digits(fmt: str) -> int | None:
    match = re.fullmatch(r"fixed:(\d{1,2})", fmt)
    return int(match.group(1)) if match else None


def _valid_format(fmt: str) -> bool:
    return fmt in FORMATS[:3] or _fixed_digits(fmt) is not None


def _finite(num: int | float) -> int | float | None:
    try:
        return num if math.isfinite(num) else None
    except OverflowError:  # an int past float range
        return None


def _as_number(value: Any) -> int | float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return _finite(value)
    if isinstance(value, str):
        for kind in (int, float):
            try:
                num = kind(value.strip().replace("_", ""))
            except ValueError:
                continue
            return _finite(num)
    return None


def _typed(value: Any, spec: Mapping[str, Any]) -> tuple[Any, str | None]:
    """The value as its type and format give it, or (value, reason) when it does not fit."""
    kind, fmt = spec.get("type", "text"), spec.get("format")
    if kind == "number":
        num = _as_number(value)
        if num is None:
            return value, f"{value!r} is not a number"
        # unformatted: canonical text, which number fields take as the number (see resolve)
        return (format_number(num, fmt) if fmt else str(num)), None
    if kind == "list":
        if isinstance(value, str):
            value = [item.strip() for item in value.split(",") if item.strip()]
        if not isinstance(value, list) or any(isinstance(v, dict | list) for v in value):
            return value, f"{value!r} is not a list of plain values"
        return value, None
    plain = isinstance(value, str | int | float) and (kind == "text" or not isinstance(value, bool))
    if not plain:
        return value, f"{value!r} is not a {kind}"
    text = str(value)
    if kind == "image" and not text.lower().endswith(IMAGE_SUFFIXES):
        return value, f"{text!r} is not an image path ({', '.join(IMAGE_SUFFIXES)})"
    if kind == "colour" and not (HEX.fullmatch(text) or re.fullmatch(r"[a-zA-Z]\w*", text)):
        return value, f"{text!r} is neither a hex colour nor a theme colour token"
    return value, None


def _spec_findings(name: str, spec: Mapping[str, Any]) -> list[Finding]:
    fmt = spec.get("format")
    if fmt is None:
        return []
    if spec.get("type", "text") != "number":
        return [finding("E-VAR-TYPE", ["vars", name, "format"], "format needs type: number")]
    if not isinstance(fmt, str) or not _valid_format(fmt):
        allowed = ", ".join(FORMATS)
        return [
            finding(
                "E-VAR-TYPE", ["vars", name, "format"], f"unknown format {fmt!r}; use {allowed}"
            )
        ]
    return []


def _reserved(name: str) -> bool:
    return name.split(".", 1)[0] in RESERVED and "." in name


def collect(
    header: Any,
    overrides: Mapping[str, Any] | None = None,
    used: Iterable[str] = (),
    env: Mapping[str, str] | None = None,
) -> tuple[dict[str, Any], set[str], list[Finding]]:
    """Every var's value by precedence and type: (values, names that failed, findings).

    `used` names the board's placeholders, so an undeclared one can still come from the
    environment."""
    env = os.environ if env is None else env
    entries = header if isinstance(header, dict) else {}
    overrides = overrides or {}
    values: dict[str, Any] = {}
    failed: set[str] = set()
    findings: list[Finding] = []
    for name in dict.fromkeys([*entries, *overrides, *used]):
        if name not in entries and name not in overrides:
            if not _reserved(name) and env_name(name) in env:
                values[name] = env[env_name(name)]
            continue
        entry = entries.get(name)
        spec: Mapping[str, Any] = entry if isinstance(entry, dict) else {}
        spec_errors = _spec_findings(name, spec)
        if spec_errors:
            findings += spec_errors
            failed.add(name)
            continue
        if name in overrides:
            raw = overrides[name]
        elif not _reserved(name) and env_name(name) in env:
            raw = env[env_name(name)]
        elif not isinstance(entry, dict):
            raw = entry
        elif "value" in spec:
            raw = spec["value"]
        else:
            raw = _from(name, spec, findings, failed)
            if raw is None:
                continue
        value, reason = _typed(raw, spec)
        if reason:
            findings.append(finding("E-VAR-TYPE", ["vars", name], reason))
            failed.add(name)
        values[name] = value
    return values, failed, findings


def _from(name: str, spec: Mapping[str, Any], findings: list[Finding], failed: set[str]) -> Any:
    """The `from` source's value, else the fallback; None when neither gives one."""
    source = spec.get("from")
    if source is not None:
        try:
            return resolve_source(str(source))
        except ResolveError as exc:
            if "fallback" not in spec:
                findings.append(finding("E-VAR-RESOLVE", ["vars", name, "from"], str(exc)))
                failed.add(name)
                return None
    return spec.get("fallback")


def substitute(
    data: Any, values: Mapping[str, Any], failed: Collection[str] = ()
) -> tuple[Any, list[Finding], list[Ptr]]:
    """Replace `{{name}}` in every string except the `vars` header itself.

    A string that is exactly one placeholder takes the value with its own type (a list var
    fills the whole field); returns the new data, E-VAR / E-VAR-TYPE findings at the use, and
    the paths of whole-placeholder strings. Names in `failed` already have their finding.
    """
    findings: list[Finding] = []
    whole: list[Ptr] = []

    def text(s: str, path: Ptr) -> Any:
        match = PLACEHOLDER.fullmatch(s.strip())
        if match and match.group(1) in values:
            whole.append(path)
            return values[match.group(1)]
        for name in dict.fromkeys(PLACEHOLDER.findall(s)):
            if name not in values and name not in failed:
                findings.append(finding("E-VAR", path, f"unresolved variable {{{{{name}}}}}"))
            elif isinstance(values.get(name), list):
                msg = f"list variable {{{{{name}}}}} must be a field's whole value"
                findings.append(finding("E-VAR-TYPE", path, msg))
        return PLACEHOLDER.sub(
            lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), s
        )

    def walk(node: Any, path: Ptr) -> Any:
        if isinstance(node, str):
            return text(node, path)
        if isinstance(node, list):
            return [walk(v, [*path, i]) for i, v in enumerate(node)]
        if isinstance(node, dict):
            if path[-1:] == ["words"]:  # a text's words, which its keys name
                node = {
                    str(text(k, [*path, k])) if isinstance(k, str) else k: v
                    for k, v in node.items()
                }
            return {
                k: v if path == [] and k == "vars" else walk(v, [*path, k]) for k, v in node.items()
            }
        return node

    return walk(data, []), findings, whole


def _used(node: Any) -> list[str]:
    if isinstance(node, str):
        return PLACEHOLDER.findall(node)
    if isinstance(node, dict):
        words = node.get("words")  # not checked yet, so it may be anything
        keys = [k for k in words if isinstance(k, str)] if isinstance(words, dict) else []
        return [name for item in [*node.values(), *keys] for name in _used(item)]
    items = node if isinstance(node, list) else []
    return [name for item in items for name in _used(item)]


def resolve_vars(
    raw: Any, overrides: Mapping[str, Any] | None = None
) -> tuple[Any, list[Finding], list[Ptr]]:
    """Collect the vars, then fill every placeholder of the board."""
    header = raw.get("vars") if isinstance(raw, dict) else None
    values, failed, findings = collect(header, overrides, _used(raw))
    data, use_findings, whole = substitute(raw, values, failed)
    return data, findings + use_findings, whole

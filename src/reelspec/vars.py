"""Typed vars: the `vars` header, sources by precedence, number formats and `{{name}}` filling.

A header entry is a plain value or `{value, from, type, format, fallback}`. Precedence,
highest first: `--var` and `--vars` (merged by the CLI, `--var` on top, passed in as
`overrides`), `REELSPEC_VAR_<NAME>`, the header `value`, its `from` source, then `fallback`.
The `data` header's columns are values too, below all of these, and `{{= max(price) | compact}}`
works a value out from them (sums.py). `{{t.key}}` and `{{row.col}}`
are reserved for i18n and batch, which pass them in `overrides`.
"""

import copy
import math
import os
import re
from collections.abc import Callable, Collection, Iterable, Mapping
from typing import Any

from reelspec import sums
from reelspec.model import Finding, _pointer

Ptr = list[str | int]

PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][\w.-]*)\s*\}\}")
FORMATS = ("compact", "grouped", "percent", "percent:N", "fixed:N")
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


def format_number(value: float, fmt: str, locale: str = "en") -> str:
    """`compact` 1.2k, `grouped` 1,234,567, `percent` (of 1) 42%, `percent:N` and `fixed:N` with N
    decimals; the decimal sign and the thousands are those of `locale`."""
    if fmt == "compact":
        size, suffix = next(((n, u) for n, u in COMPACT if abs(round(value / n, 1)) >= 1), (1, ""))
        return _localised(_trim(value / size, 1), locale) + suffix
    if fmt == "grouped":
        return _localised(f"{value:,}", locale)
    if fmt == "percent":
        return _localised(_trim(value * 100, 1), locale) + _percent(locale)
    digits = _digits(fmt)
    if digits is None:
        raise ValueError(f"unknown format {fmt!r}")
    if fmt.startswith("percent"):
        return _localised(f"{value * 100:.{digits}f}", locale) + _percent(locale)
    return _localised(f"{value:.{digits}f}", locale)


# (thousands, decimal sign) by language; English and the rest have (",", ".")
POINT_COMMA, SPACE_COMMA = (".", ","), ("\u202f", ",")
SIGNS = {
    **dict.fromkeys(("es", "de", "it", "pt", "nl", "tr", "id", "da", "el", "ca"), POINT_COMMA),
    **dict.fromkeys(
        ("fr", "pl", "ru", "uk", "cs", "sk", "sv", "nb", "fi", "hu", "bg"), SPACE_COMMA
    ),
}
CLOSE_PERCENT = ("en", "it", "pt", "nl", "tr", "id", "el", "ja", "zh", "ko")


def _language(locale: str) -> str:
    return locale.replace("_", "-").split("-", 1)[0].lower()


def _localised(text: str, locale: str) -> str:
    thousands, decimal = SIGNS.get(_language(locale), (",", "."))
    return text.translate({ord(","): thousands, ord("."): decimal})


def _cell(value: Any) -> str:
    return "an empty cell" if value is None else str(value).lower()


def written(value: float, locale: str) -> str:
    """A number as text, with the decimal sign of `locale`: 0.25 or 0,25."""
    return _localised(repr(value) if type(value) is int else repr(float(value)), locale)


def numbers_locale(raw: Any) -> str:
    """`defaults.numbers`, the language that writes a board's numbers, else English."""
    defaults = raw.get("defaults") if isinstance(raw, dict) else None
    locale = defaults.get("numbers") if isinstance(defaults, dict) else None
    return locale if isinstance(locale, str) else "en"


def _percent(locale: str) -> str:
    return "%" if _language(locale) in CLOSE_PERCENT else "\u00a0%"


def _digits(fmt: str) -> int | None:
    match = re.fullmatch(r"(?:fixed|percent):(\d{1,2})", fmt)
    return int(match.group(1)) if match else None


def _valid_format(fmt: str) -> bool:
    return fmt in FORMATS[:3] or _digits(fmt) is not None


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


def _typed(value: Any, spec: Mapping[str, Any], locale: str = "en") -> tuple[Any, str | None]:
    """The value as its type and format give it, or (value, reason) when it does not fit."""
    kind, fmt = spec.get("type", "text"), spec.get("format")
    if kind == "number":
        num = _as_number(value)
        if num is None:
            return value, f"{value!r} is not a number"
        # unformatted: canonical text, which number fields take as the number (see resolve)
        return (format_number(num, fmt, locale) if fmt else str(num)), None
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
    locale: str = "en",
) -> tuple[dict[str, Any], set[str], list[Finding]]:
    """Every var's value by precedence and type: (values, names that failed, findings).

    `used` names the board's placeholders, so an undeclared one can still come from the
    environment; `locale` writes the numbers that have a `format`."""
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
        value, reason = _typed(raw, spec, locale)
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


def data_columns(header: Any) -> tuple[dict[str, Any], list[Finding]]:
    """The lists of the `data` header: a file's columns by their names, or with several entries
    `name.column` for a file and `name` for a list written there."""
    found: dict[str, Any] = {}
    findings: list[Finding] = []
    entries = header if isinstance(header, dict) else {"": header}
    for name, entry in entries.items():
        if isinstance(entry, list):
            found[str(name)] = entry
        elif isinstance(entry, str):
            try:
                table = resolve_source(f"table:{entry}")
            except ResolveError as exc:
                path: Ptr = ["data", name] if name else ["data"]
                findings.append(finding("E-VAR-RESOLVE", path, str(exc)))
                continue
            found |= {f"{name}.{column}" if name else column: v for column, v in table.items()}
    return found, findings


class _Sum(float):
    """What a sum came to, as text in the board's language wherever it becomes one."""

    locale = "en"

    def __str__(self) -> str:
        return written(self, self.locale)


def _sum(value: float, locale: str) -> _Sum:
    found = _Sum(value)
    found.locale = locale
    return found


def substitute(
    data: Any, values: Mapping[str, Any], failed: Collection[str] = (), locale: str = "en"
) -> tuple[Any, list[Finding], list[Ptr]]:
    """Replace `{{name}}` in every string except the `vars` header itself.

    A string that is exactly one placeholder takes the value with its own type (a list var
    fills the whole field), and so does one that is exactly one `{{= sum}}` without a format;
    `locale` writes the numbers of the others. Returns the new data, E-VAR / E-VAR-TYPE findings
    at the use, and the paths of whole-placeholder strings. Names in `failed` already have their
    finding.
    """
    findings: list[Finding] = []
    whole: list[Ptr] = []

    def worked_out(match: re.Match[str], path: Ptr, alone: bool) -> Any:
        source, fmt = (part and part.strip() for part in match.groups())
        try:
            value = sums.work_out(source, values)
            if _holds_sum(value):
                raise sums.SumError(NO_SUM)
            if fmt is None and alone:
                return _sum(value, locale) if isinstance(value, float) else copy.deepcopy(value)
            if isinstance(value, list):
                raise sums.SumError("a list must be a field's whole value")
            if isinstance(value, str):
                return value
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise sums.SumError(f"{_cell(value)} is neither a number nor text")
            if fmt is None:
                return written(value, locale)
            if not _valid_format(fmt):
                raise sums.SumError(f"unknown format {fmt!r}; use {', '.join(FORMATS)}")
            try:
                large = not math.isfinite(float(value) * 100)  # as percent writes it
            except OverflowError:
                large = True
            if large:
                raise sums.SumError("the number is too large")
            return format_number(value, fmt, locale)
        except sums.SumError as exc:
            if exc.missing not in failed and not (exc.missing and "data" in failed):
                findings.append(finding("E-VAR", path, f"{match.group(0)}: {exc}"))
            return match.group(0)

    def text(s: str, path: Ptr) -> Any:
        if alone := sums.SUM.fullmatch(s.strip()):
            value = worked_out(alone, path, True)
            if alone.group(2) is None:
                whole.append(path)
            return value
        s = sums.SUM.sub(lambda m: str(worked_out(m, path, False)), s)
        if sums.OPEN in sums.SUM.sub("", s):
            why = "is too long" if "}}" in s.partition(sums.OPEN)[2] else "is not closed with }}"
            findings.append(finding("E-VAR", path, f"a sum in {s!r} {why}"))
        match = PLACEHOLDER.fullmatch(s.strip())
        for name in dict.fromkeys(PLACEHOLDER.findall(s)):
            if _holds_sum(values.get(name)):
                findings.append(finding("E-VAR", path, f"{name}: {NO_SUM}"))
        if match and match.group(1) in values:
            whole.append(path)
            # its own copy: the schema may want one column as numbers here and as text there
            return copy.deepcopy(values[match.group(1)])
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


def left_over(data: Any) -> list[Finding]:
    """E-VAR for each sum a style's block holds: a block has no `data`, so none is worked out."""
    why = "a style's block has no `data`; make it a param and give the sum in the board"
    found: list[Finding] = []

    def walk(node: Any, path: Ptr) -> None:
        if isinstance(node, str) and sums.OPEN in node:
            found.append(finding("E-VAR", path, f"{node}: {why}"))
        items = node.items() if isinstance(node, dict) else ()
        for key, value in items or (enumerate(node) if isinstance(node, list) else ()):
            walk(value, [*path, key])

    walk({k: v for k, v in data.items() if k == "scenes"} if isinstance(data, dict) else {}, [])
    return found


def _used(node: Any) -> list[str]:
    if isinstance(node, str):
        return PLACEHOLDER.findall(node)
    if isinstance(node, dict):
        words = node.get("words")  # not checked yet, so it may be anything
        keys = [k for k in words if isinstance(k, str)] if isinstance(words, dict) else []
        return [name for item in [*node.values(), *keys] for name in _used(item)]
    items = node if isinstance(node, list) else []
    return [name for item in items for name in _used(item)]


NO_SUM = "a var or a data file holds no sum; write it in the scene, where its figure shows"


def _holds_sum(value: Any) -> bool:
    cells = value if isinstance(value, list) else [value]
    return any(isinstance(c, str) and sums.OPEN in c for c in cells)


def resolve_vars(
    raw: Any, overrides: Mapping[str, Any] | None = None
) -> tuple[Any, list[Finding], list[Ptr]]:
    """Collect the vars, then fill every placeholder of the board; those in its own `blocks`
    are params, filled where a block is used (kits.py)."""
    board = raw if isinstance(raw, dict) else {}
    blocks = {k: v for k, v in board.items() if k == "blocks"}
    raw = {k: v for k, v in raw.items() if k != "blocks"} if blocks else raw
    columns, data_findings = data_columns(board.get("data"))
    values, failed, findings = collect(
        board.get("vars"), overrides, _used(raw), locale=numbers_locale(raw)
    )
    for name in [n for n, v in values.items() if _holds_sum(v)]:
        findings.append(finding("E-VAR", ["vars", name], f"{name}: {NO_SUM}"))
        failed = failed | {name}
    values = {n: v for n, v in values.items() if n not in failed or not _holds_sum(v)}
    columns = {n: v for n, v in columns.items() if n not in failed}
    if data_findings:
        failed = failed | {"data"}
    data, use_findings, whole = substitute(raw, columns | values, failed, numbers_locale(raw))
    return data | blocks if blocks else data, data_findings + findings + use_findings, whole

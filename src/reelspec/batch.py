"""`batch`: one render per row of CSV, JSON, JSONL or YAML, in one browser session.

Rows -> `output_names` (E-BATCH-NAME, E-BATCH-DUP, all before anything renders) -> per row:
vars ranked `--var` > row columns > `--vars` (each column also as `{{row.col}}`) ->
`render.render` on the shared session. A failing row doesn't stop the others.
"""

import csv
import io
import json
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from reelspec import encode, i18n, render
from reelspec.fonts import FontMode
from reelspec.model import BoardError, Finding
from reelspec.runtime import Session
from reelspec.vars import PLACEHOLDER

Row = dict[str, Any]
ROW_SUFFIXES = (".csv", ".json", ".jsonl", ".yaml", ".yml")


class BatchError(Exception):
    """Rows or output names unusable: `findings` (exit 1) or, without them, usage (exit 2)."""

    def __init__(self, message: str, findings: Sequence[Finding] = ()) -> None:
        super().__init__(message)
        self.findings = list(findings)


@dataclass
class RowResult:
    row: int  # 1-based, in file order
    out: str  # output base, before `.gif` / `.mp4`
    ok: bool
    findings: list[Finding] = field(default_factory=list)
    outputs: dict[str, Path] = field(default_factory=dict)
    frame_hashes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        findings = [f.to_dict() for f in self.findings]
        return {"row": self.row, "out": self.out, "ok": self.ok, "findings": findings}


def _parse(path: Path, text: str) -> Any:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
        for i, r in enumerate(rows, 1):
            if None in r or None in r.values():
                raise ValueError(
                    f"row {i} has {'more' if None in r else 'fewer'} cells than the header"
                )
        return rows
    if suffix == ".json":
        return json.loads(text)
    if suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return yaml.safe_load(text)


def load_rows(path: Path) -> list[Row]:
    """The rows of a CSV (header line), JSON array, JSONL or YAML list file: one mapping each."""
    if path.suffix.lower() not in ROW_SUFFIXES:
        raise BatchError(f"{path}: rows must be {', '.join(ROW_SUFFIXES)}")
    try:
        data = _parse(path, path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise BatchError(f"cannot read rows from {path}: {exc}") from exc
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise BatchError(f"{path} must hold a list of rows, each a mapping of column to value")
    return [{str(k): v for k, v in r.items()} for r in data]


def _column(name: str) -> str:
    return name.removeprefix("row.")


def _error(code: str, message: str) -> Finding:
    return Finding("", code, "error", message)


def _fill(template: str, i: int, row: Row) -> tuple[str, list[Finding]]:
    findings: list[Finding] = []

    def value(name: str) -> str:
        if name == "locale":  # filled per locale by the i18n render
            return "{{locale}}"
        col = _column(name)
        text = "" if row.get(col) is None else str(row[col])
        if row.get(col) is None:
            findings.append(_error("E-BATCH-NAME", f"row {i} has no column {col!r}"))
        elif not text or text in (".", "..") or "/" in text or "\\" in text:
            msg = f"row {i}: column {col!r} ({text!r}) can't name a file: no '/', '\\\\' or '..'"
            findings.append(_error("E-BATCH-NAME", msg))
        return text

    return PLACEHOLDER.sub(lambda m: value(m.group(1)), template), findings


def output_names(template: str, rows: Sequence[Row]) -> list[Path]:
    """Each row's output base; raises BatchError with every E-BATCH-NAME / E-BATCH-DUP."""
    columns = {c for r in rows for c in r}
    used = PLACEHOLDER.findall(template)
    if not any(n.startswith("row.") or n in columns for n in used):
        msg = f"-o {template!r} uses no row column; add one, e.g. {{{{row.slug}}}}"
        raise BatchError(msg, [_error("E-BATCH-NAME", msg)])
    names: list[Path] = []
    findings: list[Finding] = []
    first: dict[str, int] = {}
    for i, row in enumerate(rows, 1):
        name, problems = _fill(template, i, row)
        findings += problems
        key = os.path.normpath(name)
        if not problems and key in first:
            msg = f"rows {first[key]} and {i} both write {name}"
            findings.append(_error("E-BATCH-DUP", msg))
        first.setdefault(key, i)
        names.append(Path(name))
    if findings:
        raise BatchError("; ".join(f.message for f in findings), findings)
    return names


def row_variables(
    row: Row, below: Mapping[str, Any] | None = None, above: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """A row's vars: `--vars` (below) < the row's columns, also as `row.<col>` < `--var` (above)."""
    return {**(below or {}), **row, **{f"row.{k}": v for k, v in row.items()}, **(above or {})}


def _parents(board: Path, base: Path, locale: str | None) -> set[Path]:
    """The folders a row writes into: one per locale when `-o` names `{{locale}}`."""
    if not i18n.LOCALE_SLOT.search(str(base)):
        return {base.parent}
    chosen = render.locales(board, locale)
    return {i18n.output_base(base, loc, len(chosen) > 1).parent for loc in chosen}


def _render_row(
    board: Path, base: Path, variables: dict[str, Any], session: Session, **opts: Any
) -> tuple[list[Finding], render.Outcome | None]:
    try:
        for parent in _parents(board, base, opts.get("locale")):
            parent.mkdir(parents=True, exist_ok=True)
        out = render.render(board, base, variables=variables, session=session, **opts)
    except BoardError as exc:
        return exc.findings, None
    except (render.UsageError, render.PageError, encode.FfmpegFailed, OSError, ValueError) as exc:
        return [_error("E-RUNTIME", str(exc))], None
    return [f for f in out.findings if f.severity != "info"], out


def batch(
    board: Path,
    rows: Sequence[Row],
    out_template: str,
    formats: Sequence[str] | None = None,
    preset_name: str | None = None,
    force: bool = False,
    variables: Mapping[str, Any] | None = None,
    overrides: Mapping[str, Any] | None = None,
    font_mode: FontMode = "online",
    on_row: Callable[[RowResult], None] | None = None,
    locale: str | None = None,
) -> list[RowResult]:
    """Render `board` once per row, in each chosen locale (`--locale X` or `all`; `{{locale}}`
    in `-o` names each, else `.<locale>` is added); names are checked and ffmpeg found
    before any render."""
    names = output_names(out_template, rows)
    bad = [f for f in formats or () if f not in encode.FORMATS]
    if bad:
        raise render.UsageError(f"unknown format {', '.join(bad)}; use gif, mp4, mov and/or webm")
    encode.ffmpeg()
    results: list[RowResult] = []
    opts = {
        "formats": formats,
        "preset_name": preset_name,
        "force": force,
        "font_mode": font_mode,
        "locale": locale,
    }
    with Session() as session:
        for i, (row, base) in enumerate(zip(rows, names, strict=True), 1):
            values = row_variables(row, variables, overrides)
            findings, out = _render_row(board, base, values, session, **opts)
            result = RowResult(i, str(base), bool(out and out.outputs), findings)
            if out and out.outputs:
                result.outputs, result.frame_hashes = out.outputs, out.frame_hashes
            results.append(result)
            if on_row:
                on_row(result)
    return results

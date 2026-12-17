"""Resolve a storyboard for the runtime page: `{{var}}` values, then assets and fonts as data.

Order matters: variables are substituted before schema validation, so `value: "{{stars}}"` in a
number field validates as the number it stands for. Assets are inlined after validation, so the
page receives a self-contained board and makes no network or file requests.
"""

import base64
import copy
import json
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from reelspec.actions import stream_durs
from reelspec.backgrounds import slots
from reelspec.canvas import expand_board, to_source
from reelspec.elements import elements_of
from reelspec.elements_extra import qr_matrices
from reelspec.elements_frames import resolve_skins
from reelspec.fonts import FontMode, embed
from reelspec.model import Finding, _pointer, _validator, parse, validate
from reelspec.templates import scene_kind
from reelspec.theme import apply_motion, resolve_theme

Json = dict[str, Any]
Ptr = list[str | int]

PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][\w.-]*)\s*\}\}")
IMAGE_TYPES = {".svg": "image/svg+xml", ".webp": "image/webp"}


@dataclass
class Resolved:
    """The board as the page should get it, plus every E-VAR / E-ASSET / E-FONT / E-SCHEMA
    finding."""

    board: Any
    findings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(f.severity == "error" for f in self.findings)


def _scene_of(path: Ptr) -> int | None:
    return (
        path[1] if path[:1] == ["scenes"] and len(path) > 1 and isinstance(path[1], int) else None
    )


def _finding(code: str, path: Ptr, message: str) -> Finding:
    return Finding(_pointer(path), code, "error", message, scene=_scene_of(path))


def substitute_vars(data: Any, values: dict[str, Any]) -> tuple[Any, list[Finding], list[Ptr]]:
    """Replace `{{name}}` in every string except the `vars` header itself.

    A string that is exactly one placeholder takes the value with its own type; returns the
    new data, E-VAR findings for unknown names, and the paths of whole-placeholder strings.
    """
    findings: list[Finding] = []
    whole: list[Ptr] = []

    def text(s: str, path: Ptr) -> Any:
        for name in dict.fromkeys(PLACEHOLDER.findall(s)):
            if name not in values:
                findings.append(_finding("E-VAR", path, f"unresolved variable {{{{{name}}}}}"))
        match = PLACEHOLDER.fullmatch(s.strip())
        if match and match.group(1) in values:
            whole.append(path)
            return values[match.group(1)]
        return PLACEHOLDER.sub(
            lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), s
        )

    def walk(node: Any, path: Ptr) -> Any:
        if isinstance(node, str):
            return text(node, path)
        if isinstance(node, list):
            return [walk(v, [*path, i]) for i, v in enumerate(node)]
        if isinstance(node, dict):
            return {
                k: v if path == [] and k == "vars" else walk(v, [*path, k]) for k, v in node.items()
            }
        return node

    return walk(data, []), findings, whole


def _number(s: str) -> int | float | None:
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return None


def _coerce_numbers(data: Any, whole: list[Ptr]) -> Any:
    """A whole-placeholder string where the schema wants a number becomes that number."""
    if not whole:
        return data
    targets = {tuple(p) for p in whole}
    wants_number: set[tuple[str | int, ...]] = set()
    pending = list(_validator().iter_errors(data))
    while pending:
        err = pending.pop()
        pending.extend(err.context or [])
        types = err.validator_value if err.validator == "type" else None
        types = [types] if isinstance(types, str) else types or []
        if {"number", "integer"} & set(types) and tuple(err.absolute_path) in targets:
            wants_number.add(tuple(err.absolute_path))
    for path in wants_number:
        parent = data
        for key in path[:-1]:
            parent = parent[key]
        value = parent[path[-1]]
        num = _number(value) if isinstance(value, str) else None
        if num is not None:
            parent[path[-1]] = num
    return data


def _data_url(path: Path, mime: str | None = None) -> str:
    mime = mime or IMAGE_TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0]
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime or 'application/octet-stream'};base64,{payload}"


def _file(base: Path, ref: str) -> tuple[Path | None, str]:
    """`ref` as a file inside `base`, or None and why: absolute, escaping or missing.

    The check runs on the fully resolved path, so `..` and symlinks that lead out of the
    storyboard's directory are refused, not read.
    """
    try:
        root = base.resolve()
        p = (base / ref).resolve()
    except (OSError, ValueError, RuntimeError):  # NUL, symlink loop: not a usable path
        return None, f"not a file path: {ref!r}"
    if Path(ref).is_absolute() or not p.is_relative_to(root):
        return None, f"outside the storyboard directory: {ref}"
    if not p.is_file():
        return None, f"file not found: {ref}"
    return p, ""


class _Inliner:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.findings: list[Finding] = []

    def file(self, ref: str, path: Ptr) -> Path | None:
        """The confined file `ref` names; E-ASSET at `path` when there is none."""
        p, why = _file(self.base, ref)
        if p is None:
            self.findings.append(_finding("E-ASSET", path, why))
        return p

    def asset(self, value: Any, path: Ptr) -> Json | None:
        """A path (or {html}) -> {html} | {svg} | {text} | {src: data URL}."""
        if isinstance(value, dict):
            return value
        p = self.file(value, path)
        if p is None:
            return None
        ext = p.suffix.lower()
        if ext in (".html", ".htm"):
            return {"html": p.read_text(encoding="utf-8")}
        if ext == ".svg":
            return {"svg": p.read_text(encoding="utf-8")}
        if ext == ".txt":
            return {"text": p.read_text(encoding="utf-8")}
        return {"src": _data_url(p)}

    def code(self, value: Any, path: Ptr) -> str:
        """A string is literal code; `{file: path}` reads that file, minus `$schema` lines."""
        if isinstance(value, str):
            return value
        p = self.file(value["file"], [*path, "file"])
        if p is None:
            return ""
        lines = p.read_text(encoding="utf-8").split("\n")
        return "\n".join(line for line in lines if not re.search(r'"\$schema"\s*:', line))

    def text_file(self, value: str, path: Ptr) -> str | None:
        p = self.file(value, path)
        if p is None:
            return None
        return p.read_text(encoding="utf-8")

    def json_file(self, value: str, path: Ptr) -> Any:
        raw = self.text_file(value, path)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            self.findings.append(_finding("E-ASSET", path, f"{value} is not JSON: {exc}"))
            return None

    def items(self, s: Json, path: Ptr) -> list[Json]:
        """`items` given as a JSON file of HTML strings becomes [{result: {html}}]."""
        items = s["items"]
        if isinstance(items, str):
            loaded = self.json_file(items, [*path, "items"])
            return [{"result": {"html": h}} for h in loaded] if isinstance(loaded, list) else []
        return list(items)

    def scene(self, name: str, s: Json, path: Ptr) -> None:
        for key in {"chat": ["result"], "split": ["result"], "zoom": ["a", "b"]}.get(name, []):
            if key in s:
                s[key] = self.asset(s[key], [*path, key])
        if name == "compare":
            for key in ("from", "to"):
                s[key] = self.asset(s[key], [*path, key])
        if name == "split":
            s["code"] = self.code(s["code"], [*path, "code"])
        if name == "terminal" and isinstance(s["lines"], str):
            s["lines"] = self.text_file(s["lines"], [*path, "lines"]) or ""
        if name == "board" and isinstance(s["data"], str):
            s["data"] = self.json_file(s["data"], [*path, "data"]) or {
                "columns": [""],
                "steps": [""],
                "cards": [],
            }
        if name in ("stack", "gallery", "layers", "window"):
            out = []
            for i, it in enumerate(self.items(s, path)):
                ip = [*path, "items", i]
                if name == "gallery" and (isinstance(it, str) or "html" in it):
                    it = {"result": it}
                it = dict(it)
                if "result" in it:
                    it["result"] = self.asset(it["result"], [*ip, "result"])
                if "code" in it:
                    it["code"] = self.code(it["code"], [*ip, "code"])
                out.append(it)
            s["items"] = out

    def fonts(self, board: Json, mode: FontMode) -> None:
        """theme.fonts become @font-face data (see `fonts`); each field keeps its family name."""
        fonts = board.get("theme", {}).get("fonts", {})
        faces, findings = embed(fonts, self.base, self.file, mode)
        self.findings += findings
        board["_fonts"] = faces


def inline_assets(
    board: Json, base: Path, font_mode: FontMode = "online"
) -> tuple[Json, list[Finding]]:
    """Inline every file a valid board names, relative to `base`.

    E-ASSET for a missing file and for any ref that resolves outside `base` (absolute paths,
    `..`, symlinks): a storyboard reads only files in its own directory tree.
    """
    out = copy.deepcopy(board)
    inl = _Inliner(base)
    for i, scene in enumerate(out["scenes"]):
        name = scene_kind(scene)
        inl.scene(name, scene[name], ["scenes", i, name])
        for parts, el in elements_of(scene):  # canvas and overlay elements: `src` assets
            if "src" in el:
                el["src"] = inl.asset(el["src"], ["scenes", i, *parts, "src"])
    for parts, bg in slots(out):  # an image background's picture
        if isinstance(bg, dict) and isinstance(bg.get("src"), str):
            p = inl.file(bg["src"], [*parts, "src"])
            bg["src"] = _data_url(p) if p else None
    inl.fonts(out, font_mode)
    return out, inl.findings


def resolve(
    raw: Any,
    base: Path,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
) -> Resolved:
    """Vars (header `vars`, overridden by `variables`), then schema, then canvas presets
    expanded (findings on their elements point at the template's fields), then the theme (names,
    files, `extends`, motion defaults), then frame skins, then assets and fonts."""
    header = raw.get("vars") if isinstance(raw, dict) else None
    values = {**(header if isinstance(header, dict) else {}), **(variables or {})}
    data, var_findings, whole = substitute_vars(raw, values)
    data = _coerce_numbers(data, whole)
    schema_findings = validate(data)
    if schema_findings:
        return Resolved(data, var_findings + schema_findings)
    data = expand_board(data)
    data, theme_findings = resolve_theme(data, base, _file)
    apply_motion(data)
    stream_durs(data)
    qr_findings = qr_matrices(data)
    skin_findings = resolve_skins(data)
    board, asset_findings = inline_assets(data, base, font_mode)
    found = var_findings + theme_findings + qr_findings + skin_findings + asset_findings
    return Resolved(board, [to_source(board, f) for f in found])


def load_board(
    path: Path, variables: dict[str, Any] | None = None, font_mode: FontMode = "online"
) -> Resolved:
    """Read a storyboard file and resolve it relative to its own directory."""
    return resolve(parse(path), path.parent, variables, font_mode)

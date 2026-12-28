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
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from reelspec import brand, emphasis, framing, i18n, kits, layout, media, plugins, resolvers
from reelspec.actions import stream_durs
from reelspec.autostyle import apply_auto
from reelspec.backgrounds import named, slots
from reelspec.boxes import resolve_boxes
from reelspec.canvas import expand_board, to_source
from reelspec.cutout import no_box
from reelspec.elements import elements_of
from reelspec.elements_chart import chart_refs
from reelspec.elements_chart import prepare as prepare_charts
from reelspec.elements_diagram import maths_faces, resolve_diagrams
from reelspec.elements_extra import qr_matrices
from reelspec.elements_flow import expand_flows
from reelspec.elements_frames import resolve_skins, trim_sources
from reelspec.elements_map import resolve_maps
from reelspec.elements_people import person_sources
from reelspec.elements_relief import resolve_bases
from reelspec.elements_story import prepare as story_prepare
from reelspec.fonts import FontMode, embed
from reelspec.formula import expand_formulas
from reelspec.icons import resolve_icons
from reelspec.look import resolve_theme
from reelspec.maths import expand_maths
from reelspec.model import NOT_UTF8, Finding, _validator, parse, validate
from reelspec.parts import load_project
from reelspec.placing import hold
from reelspec.presets import OWN, PresetSizeError, own_entry
from reelspec.styles import apply_style, apply_styles
from reelspec.templates import scene_kind
from reelspec.theme import apply_motion
from reelspec.vars import finding as _finding
from reelspec.vars import left_over, numbers_locale, resolve_vars, written

Json = dict[str, Any]
Ptr = list[str | int]
Path_ = tuple[str | int, ...]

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


def _number(s: str) -> int | float | None:
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return None


def number_fields(data: Any, kinds: tuple[str, ...] = ("number", "integer")) -> set[Path_]:
    """Where a board has something else and the schema wants a number (or one of `kinds`)."""
    wanted: set[Path_] = set()
    pending = list(_validator().iter_errors(data))
    while pending:
        err = pending.pop()
        pending.extend(err.context or [])
        types = err.validator_value if err.validator == "type" else None
        types = [types] if isinstance(types, str) else types or []
        if set(kinds) & set(types):
            wanted.add(tuple(err.absolute_path))
    return wanted


def coerce(data: Any, whole: list[Ptr], locale: str = "en") -> Any:
    """A whole-placeholder string where the schema wants a number becomes that number, and a
    number where it wants text becomes text as `locale` writes it, also inside a list."""
    if not whole:
        return data
    filled = {tuple(p) for p in whole}

    def swap(path: Path_, change: Callable[[Any], Any]) -> None:
        parent = data
        for key in path[:-1]:
            parent = parent[key]
        new = change(parent[path[-1]])
        if new is not None:
            parent[path[-1]] = new

    for path in number_fields(data) & filled:
        swap(path, lambda v: _number(v) if isinstance(v, str) else None)
    for path in number_fields(data, ("string",)):
        if any(path[:n] in filled for n in range(1, len(path) + 1)):
            swap(
                path,
                lambda v: (
                    written(v, locale)
                    if isinstance(v, int | float) and not isinstance(v, bool)
                    else None
                ),
            )
    return data


def _data_url(path: Path, mime: str | None = None) -> str:
    mime = mime or IMAGE_TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0]
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime or 'application/octet-stream'};base64,{payload}"


def _file(base: Path, ref: str) -> tuple[Path | None, str]:
    """`ref` as a file inside `base`, or None and why: absolute, escaping or missing.

    The check runs on the fully resolved path, so `..` and symlinks that lead out of the
    storyboard's directory are refused, not read. `kit:NAME/...` is a style's own file,
    confined to the style's folder instead.
    """
    if (own := kits.file(base, ref)) is not None:
        return own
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


def _media_file(base: Path, ref: str) -> tuple[Path | None, str]:
    """`ref` beside the board, else in the project's `media/` folder (see `media.find`),
    confined like `_file`: the lookup pictures share with video clips."""
    return media.find(ref, base, _file)


class _Inliner:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.findings: list[Finding] = []

    def file(self, ref: str, path: Ptr, find: media.FileFn = _file) -> Path | None:
        """The confined file `ref` names (by `find`); E-ASSET at `path` when there is none."""
        p, why = find(self.base, ref)
        if p is None:
            self.findings.append(_finding("E-ASSET", path, why))
        return p

    def read(self, file: Path, ref: str, path: Ptr) -> str | None:
        """The text of `file`; E-ASSET at `path` when it is not UTF-8."""
        try:
            return file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            self.findings.append(_finding("E-ASSET", path, f"{ref} is {NOT_UTF8}"))
            return None

    def asset(self, value: Any, path: Ptr) -> Json | None:
        """A path (or {html}) -> {html} | {svg} | {text} | {src: data URL}."""
        if isinstance(value, dict):
            return value
        p = self.file(value, path, _media_file)
        if p is None:
            return None
        ext = p.suffix.lower()
        kind = {".html": "html", ".htm": "html", ".txt": "text", ".svg": "svg"}.get(ext)
        if kind in (None, "svg") and not self.whole(p, value, path):
            return None
        if kind is None:
            return {"src": _data_url(p)}
        text = self.read(p, value, path)
        return None if text is None else {kind: text}

    def whole(self, file: Path, ref: str, path: Ptr) -> bool:
        """Whether the picture can be drawn to its end; E-ASSET at `path` when it cannot."""
        why = framing.broken(file)
        if why:
            self.findings.append(_finding("E-ASSET", path, f"{ref} is not a whole picture: {why}"))
        return not why

    def code(self, value: Any, path: Ptr) -> str:
        """A string is literal code; `{file: path}` reads that file, minus `$schema` lines."""
        if isinstance(value, str):
            return value
        p = self.file(value["file"], [*path, "file"])
        if p is None:
            return ""
        lines = (self.read(p, value["file"], [*path, "file"]) or "").split("\n")
        return "\n".join(line for line in lines if not re.search(r'"\$schema"\s*:', line))

    def text_file(self, value: str, path: Ptr) -> str | None:
        p = self.file(value, path)
        return None if p is None else self.read(p, value, path)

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
        """theme.fonts (and a scene theme's) become @font-face data (see `fonts`); each field
        keeps its family name."""
        board["_fonts"] = []
        scenes = [s["theme"]["fonts"] for s in board["scenes"] if "fonts" in s.get("theme", {})]
        for fonts in [board.get("theme", {}).get("fonts", {}), *scenes]:
            faces, findings = embed(fonts, self.base, self.file, mode)
            self.findings += findings
            board["_fonts"] += faces


def inline_assets(
    board: Json, base: Path, font_mode: FontMode = "online"
) -> tuple[Json, list[Finding]]:
    """Inline every file a valid board names, relative to `base`; a picture or other asset
    not there is looked for in the project's `media/` folder, as video clips are.

    E-ASSET for a missing file and for any ref that resolves outside the folder holding it
    (absolute paths, `..`, symlinks): a storyboard reads only files in those directory trees.
    """
    out = copy.deepcopy(board)
    inl = _Inliner(base)
    for i, scene in enumerate(out["scenes"]):
        name = scene_kind(scene)
        inl.scene(name, scene[name], ["scenes", i, name])
        for parts, el in elements_of(scene):  # canvas and overlay elements: `src` assets
            if "src" in el:
                el["src"] = inl.asset(el["src"], ["scenes", i, *parts, "src"])
    story_prepare(out, inl.asset)  # story elements' pictures and density padding
    for parts, bg in slots(out):  # an image background's picture
        if isinstance(bg, dict) and isinstance(bg.get("src"), str):
            ref, at = bg["src"], [*parts, "src"]
            p = inl.file(ref, at, _media_file)
            bg["src"] = _data_url(p) if p and inl.whole(p, ref, at) else None
    inl.fonts(out, font_mode)
    return out, inl.findings


def project_names(board: Json, base: Path) -> list[Finding]:
    """The project preset a board names, as `_preset` (see `presets`), and each `bg` name as
    its object (see `backgrounds.named`); `E-PART` for a project part that does not load,
    `E-PRESET` for a preset size out of bounds.
    Changes `board` in place."""
    project = load_project(base)
    found: list[Finding] = []
    part = project.get("preset", board.get("preset"))
    if part is not None:
        try:
            board[OWN] = own_entry(part.name, part.entry, part.source)
        except PresetSizeError as exc:
            msg = f"{part.source}: preset {part.name}: {exc}"
            found.append(Finding("/preset", "E-PRESET", "error", msg))
        except (KeyError, TypeError, ValueError) as exc:
            msg = f"{part.source}: preset {part.name} does not load: {exc!r}"
            found.append(Finding("/preset", "E-PART", "error", msg))
    for path, bg in slots(board):
        obj, source, why = named(bg, project)
        if why:
            msg = f"{source}: background {bg} is not a background: {why}"
            found.append(Finding("/" + "/".join(map(str, path)), "E-PART", "error", msg))
            continue
        node: Any = board
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = obj
    return found


def resolve(
    raw: Any,
    base: Path,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
) -> Resolved:
    """The installed and listed plugins (see `plugins`), then the `locale`'s strings
    (default: the board's first; see `i18n`), then typed vars
    (`variables`: the CLI's `--var`/`--vars`, see `vars`), then the board's style and its
    blocks (see `kits`), then schema, then `style: auto`'s
    picks (see `autostyle`), then the project's preset and `bg` names (`project_names`),
    then containers' `items:` made `in:` (see `layout`), then canvas presets expanded
    (findings on their elements point at the template's fields), then the theme
    (names, files, `extends`, motion defaults), then container gaps in px and relations
    checked (`layout`), then
    `flow`s laid out (see `elements_flow`),
    then chart `ref`s made targets (see `elements_chart`), then `styles:` (see `styles`),
    then formulas worked out and maths read (see `formula`, `maths`),
    then frame skins, then video clips (see `media`), then drawspec diagrams
    (see `elements_diagram`),
    then `box:` targets (see `boxes`), then assets and fonts, then plugin checks.
    With a `locales` header the board gets `_locale` and every finding its `locale`."""
    loc = locale or i18n.valid(raw)[0]
    localised = i18n.declared(raw) is not None

    def stamp(found: list[Finding]) -> list[Finding]:
        return i18n.stamp(found, loc) if localised else found

    plugin_findings = plugins.load(base)
    raw, i18n_findings = i18n.apply(raw, base, loc, variables or {})
    with resolvers.session(base, font_mode == "offline", resolvers.ttl_of(raw)):
        data, var_findings, whole = resolve_vars(raw, variables)
    var_findings = plugin_findings + i18n_findings + var_findings
    locale = numbers_locale(raw)
    data = coerce(data, whole, locale)
    data, kit_notes, kit_findings = kits.expand(data, base)
    var_findings += kit_findings
    if any(f.code in ("E-KIT", "E-BLOCK") for f in kit_findings):
        return Resolved(data, stamp(var_findings))  # the rest would only repeat them
    if kit_notes is not None and not any(f.code == "E-VAR" for f in var_findings):
        var_findings += [kits.source(kit_notes, f) for f in left_over(data)]
    schema_findings = validate(data)
    if schema_findings and kit_notes is not None:  # a param in a number field, as a var there
        data = coerce(data, kits.filled(kit_notes), locale)
        schema_findings = validate(data)
    schema_findings = schema_findings or media.tint_checks(data)
    if schema_findings:
        found = [kits.source(kit_notes, f) for f in schema_findings]
        return Resolved(data, stamp(var_findings + found))
    if kit_notes is not None:
        data[kits.KEY] = kit_notes
    hold(data)
    style_findings = apply_auto(data, brand.allowed(data, base, _file))
    style_findings += project_names(data, base)
    data = expand_board(layout.flatten(data), base)
    raw_theme = data.get("theme")
    data, theme_findings = resolve_theme(data, base, _file)
    if not any(f.severity == "error" for f in theme_findings):  # I-LOOK is info
        own_theme = kit_notes["own"].get("theme") if kit_notes else None
        kit_theme = kit_notes["theme"] if kit_notes else None
        own_theme = own_theme if kit_theme is not None else None
        locked = brand.lock_checks(raw_theme, data, base, _file, own_theme, kit_theme)
        # a style may set what it locks: only the board's own lines break a lock
        theme_findings += [f for f in locked if kits.source(kit_notes, f).pointer != "/kit"]
        theme_findings += brand.fill_logos(data)
    layout.resolve_gaps(data)
    layout_findings = layout.relations(data)
    layout_findings += no_box(data)
    data, flow_findings = expand_flows(data)
    flow_findings = layout_findings + flow_findings
    chart_refs(data)
    prepare_charts(data)
    apply_style(data)
    flow_findings += apply_styles(data, base)
    apply_motion(data)
    flow_findings += expand_formulas(data) + expand_maths(data)
    emphasis.stamp(data)
    stream_durs(data)
    qr_findings = qr_matrices(data)
    skin_findings = resolve_skins(data, base) + trim_sources(data, base, _media_file)
    skin_findings += media.resolve_media(data, base, _file)
    skin_findings += resolve_diagrams(data, base, _file) + resolve_maps(data)
    resolve_bases(data)
    skin_findings += resolve_icons(data) + person_sources(data)
    resolve_boxes(data, base, _media_file)
    board, asset_findings = inline_assets(data, base, font_mode)
    board["_fonts"] += maths_faces(board)
    if localised:
        board["_locale"] = loc
        asset_findings += i18n.fallback_fonts(board, base, font_mode, loc)
    found = (
        var_findings
        + style_findings
        + theme_findings
        + flow_findings
        + qr_findings
        + skin_findings
        + asset_findings
        + plugins.run_checks(board)
    )
    return Resolved(board, stamp([to_source(board, f) for f in found]))


def load_board(
    path: Path,
    variables: dict[str, Any] | None = None,
    font_mode: FontMode = "online",
    locale: str | None = None,
    preset: str | None = None,
) -> Resolved:
    """Read a storyboard file and resolve it relative to its own directory, for `preset`
    (default: the board's own)."""
    raw = parse(path)
    if preset and isinstance(raw, dict):
        raw = {**raw, "preset": preset}
    return resolve(raw, path.parent, variables, font_mode, locale)

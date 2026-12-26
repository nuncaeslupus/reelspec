"""`reelspec kit`: list, show, new, add, update and save a style (see `kits`).

A style lives in the project (`reelspec/kits/NAME/`), with its videos, or at home
(`~/.reelspec/kits/NAME/`), for every project of this computer. `new` starts one from the
starter style, `add` and `update` copy one between the two places, `save` turns a scene of a
video into a block.
"""

import argparse
import filecmp
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from reelspec import kits, plugins
from reelspec.fonts import FontMode
from reelspec.kits import FILE, KitError
from reelspec.model import BoardError, parse
from reelspec.parts import find_config, load_project
from reelspec.presets import load_presets
from reelspec.templates import CANVAS, ID_PATTERN
from reelspec.theme import FILE_SUFFIXES
from reelspec.timeline import template_of
from reelspec.vars import PLACEHOLDER, collect

if TYPE_CHECKING:
    from reelspec.render import Outcome

Json = dict[str, Any]
STARTER = kits.STARTER
PREVIEW = "preview.png"  # in a style's folder: its blocks, drawn by `show`
BEFORE = ".before"  # after a style's name: the copy that `update` replaced


def _place(root: Path, at_home: bool) -> Path:
    """The folder that holds the styles of the project of `root`, or the ones at home."""
    if at_home:
        return kits.home()
    folder = kits.project_dir(root)
    if folder is None and (config := find_config(root)) is not None:
        raise KitError(f"{config}: its [parts] dir does not load")
    return folder or root / "reelspec" / "kits"


def _named(name: str) -> str:
    if not kits.NAME.fullmatch(name):
        raise KitError(f"a style's name is letters, digits, - and _, got {name!r}")
    if not isinstance(yaml.safe_load(name), str):
        raise KitError(f"a style's name cannot be {name}: YAML reads it as a value, not a word")
    return name


def _in(folder: Path, name: str) -> bool:
    return (folder / name / FILE).is_file()


# --- list and show ---------------------------------------------------------------------


def list_text(root: Path) -> str:
    """One line per style: its name, where it is, what it is for, its blocks."""
    lines = []
    for name, folder in kits.found(root).items():
        where = "home" if folder.parent == kits.home() else "project"
        try:
            kit = kits.load(name, root)
            what = f"{kit.data.get('description', '')} [{', '.join(kit.blocks)}]".strip()
        except KitError as exc:
            what = f"does not load: {exc}"
        lines.append(f"{name} ({where}): {what}\n")
    return "".join(lines) or "no styles yet; `reelspec kit new NAME` makes one\n"


def show_text(name: str, root: Path) -> str:
    """A style's blocks: when to use each one, and its blanks."""
    kit = kits.load(name, root)
    lines = [f"{name}: {kit.data.get('description', '')}".rstrip(": "), f"  in {kit.folder}"]
    for block, spec in kit.blocks.items():
        lines.append(f"{block}: {spec.get('use', '')}".rstrip(": "))
        for key, param in spec.get("params", {}).items():
            bits = [param.get("type", "text")]
            if param.get("required"):
                bits.append("required")
            elif "default" in param:
                bits.append(f"default {json.dumps(param['default'], ensure_ascii=False)}")
            if "options" in param:
                bits.append("one of " + ", ".join(map(str, param["options"])))
            lines.append(f"  {key} ({', '.join(bits)}) {param.get('use', '')}".rstrip())
    for base, own in kit.data.get("variants", {}).items():
        for name, said in own.items():
            lines.append(f"{base} {name}: {said.get('use', '')}".rstrip(": "))
    return "\n".join(lines) + "\n"


_EXAMPLES: Json = {
    "text": "Your text",
    "number": 42,
    "colour": "accent",
    "bool": True,
    "list": ["One", "Two", "Three"],
    "formula": "x^2",
}
# Tried in turn. One number fits a level from 0 to 1, a font weight or a thin stroke; a list
# may be a chart's.
_TRIED: Json = {"number": (42, 1, 400, 0.1), "list": (_EXAMPLES["list"], [12, 40, 25])}


def _sample(block: Json) -> Json | None:
    """Values for a block's picture; None when it needs a file and has no `example`."""
    out = {}
    for key, spec in block.get("params", {}).items():
        if "example" in spec:
            out[key] = kits.filed(spec["example"], "src" if spec.get("type") == "image" else "")
        elif spec.get("required"):
            kind = spec.get("type", "text")
            if "options" not in spec and kind not in _EXAMPLES:
                return None
            out[key] = spec["options"][0] if "options" in spec else _EXAMPLES[kind]
    return out


def show_board(name: str, root: Path) -> tuple[Json, list[str]]:
    """A board with every block of a style, one a scene, and the blocks it leaves out."""
    kit = kits.load(name, root)
    samples = {block: _sample(spec) for block, spec in kit.blocks.items()}
    scenes = [
        {block: given, "transition": "cut"} for block, given in samples.items() if given is not None
    ]
    if not scenes:
        raise KitError(f"style {name!r} has no block to draw")
    board = {"version": 1, "title": name, "kit": name, "scenes": scenes}
    return board, [block for block, given in samples.items() if given is None]


# --- new, add and update ---------------------------------------------------------------


def _picked(text: str, blocks: list[str]) -> str:
    """The starter style's text with only `blocks`, its comments kept."""
    head, sep, body = text.partition("\nblocks:\n")
    parts = re.split(r"(?m)^(?=  [a-z][\w-]*:\s*$)", body)
    named = {p.strip().split(":", 1)[0]: p for p in parts if p.strip()}
    if unknown := [b for b in blocks if b not in named]:
        raise KitError(f"no starter block {', '.join(unknown)}; there are {', '.join(named)}")
    return head + sep + "".join(p.rstrip("\n") + "\n\n" for b, p in named.items() if b in blocks)


def _shaped(text: str, preset: str, root: Path) -> str:
    """The starter style's text for `preset`, its placed blocks at the same share of the room."""
    (ow, oh), (nw, nh) = (kits.design(p, root)[0] for p in (yaml.safe_load(text)["preset"], preset))

    def moved(m: re.Match[str]) -> str:
        w, h, x, y = (int(v) for v in m.group(2, 3, 5, 6))
        spot = [max(0, round(x * (nw - w) / (ow - w))), max(0, round(y * (nh - h) / (oh - h)))]
        return f"{m[1]}[{w}, {h}]{m[4]}{spot}"

    text = re.sub(r"(    size: )\[(\d+), (\d+)\](\n    at: )\[(\d+), (\d+)\]", moved, text)
    return re.sub(r"(?m)^preset: \S+", f"preset: {preset}", text, count=1)


def new(
    name: str,
    root: Path,
    at_home: bool = False,
    extends: str | None = None,
    preset: str | None = None,
    blocks: list[str] | None = None,
) -> Path:
    """A style of your own, from the starter one (all its blocks or `blocks`, in the shape of
    `preset`) or as a variation of `extends`."""
    if blocks is not None and not blocks:
        raise KitError("`--blocks` needs a name, as in `--blocks title-card,sign-off`")
    if extends is not None and blocks:
        raise KitError("`--blocks` picks starter blocks; a variation has those it extends")
    dest = _place(root, at_home) / _named(name)
    if dest.exists():
        raise KitError(f"{dest} exists")
    ours = () if at_home else load_project(root).names("preset")
    if preset and preset not in (known := [*load_presets(), *ours]):
        raise KitError(f"unknown preset {preset!r}; known: {', '.join(known)}")
    if extends is None:
        text = STARTER.read_text(encoding="utf-8").replace("NAME", name)
        text = _picked(text, blocks) if blocks else text
        text = _shaped(text, preset, root) if preset else text
    else:
        if extends == name:
            raise KitError(f"{name!r} cannot extend itself; to change it here: `kit add {name}`")
        kits.load(extends, root, at_home)
        text = (
            f"# {name}: `{extends}` with changes. Write only what differs: a key here replaces\n"
            f"# the same key there, and a block of the same name takes only what changes.\n"
            f"name: {name}\nversion: 1\nextends: {extends}\n"
        )
        text += f"preset: {preset}\n" if preset else ""
    dest.mkdir(parents=True)
    (dest / FILE).write_text(text, encoding="utf-8")
    try:
        kits.load(name, root, at_home)
    except KitError:  # `extends` comes back to it
        shutil.rmtree(dest)
        raise
    return dest / FILE


def _same(a: Path, b: Path) -> bool:
    diff = filecmp.dircmp(a, b, ignore=[PREVIEW])
    _, wrong, odd = filecmp.cmpfiles(a, b, diff.common_files, shallow=False)
    if diff.left_only or diff.right_only or diff.funny_files or wrong or odd:
        return False
    return all(_same(a / sub, b / sub) for sub in diff.common_dirs)


def _parent(folder: Path) -> str | None:
    data = parse(folder / FILE)
    name = data.get("extends") if isinstance(data, dict) else None
    return name if isinstance(name, str) and kits.NAME.fullmatch(name) else None


def copy(name: str, root: Path, to_home: bool = False, update: bool = False) -> list[str]:
    """A style from home into the project (`to_home`: the other way), with the one it
    extends when that is not there yet; what was done, a line each. `update` replaces a copy
    that is there, which stays beside it as `NAME.before`."""
    here, there = _place(root, False), kits.home()
    source, dest = (here, there) if to_home else (there, here)
    verb = "update" if update else "add"
    flag = " --home" if to_home else ""
    lines: list[str] = []
    todo: str | None = _named(name)
    while todo is not None:
        first = todo == name
        if not _in(source, todo):
            if not first and _in(dest, todo):
                break  # a project's style that extends one at home
            raise KitError(f"no style {todo!r} in {source}")
        if first:
            kits.load(todo, root, at_home=not to_home)
        old, exists = dest / todo, _in(dest, todo)
        if first and update and not exists:
            raise KitError(
                f"no style {name!r} in {dest}; `reelspec kit add {name}{flag}` copies it"
            )
        if first and not update and old.exists():
            raise KitError(f"{old} exists; `reelspec kit update {name}{flag}` replaces it")
        if exists and _same(source / todo, old):
            lines.append(f"{todo} is already the same in {dest}")
        elif not exists or first:
            if exists:
                before, n = dest / f"{todo}{BEFORE}", 2
                while before.exists():
                    before, n = dest / f"{todo}{BEFORE}{n}", n + 1
                old.rename(before)
                lines.append(f"kept the old one in {before}")
            shutil.copytree(source / todo, old, symlinks=True)
            lines.append(f"{verb}: {todo} from {source} to {dest}")
        else:
            lines.append(
                f"{todo}, which {name} extends, is not the same as in {source};"
                f" `reelspec kit update {todo}{flag}` replaces it"
            )
        todo = _parent(source / todo)
    return lines


# --- save ------------------------------------------------------------------------------


@dataclass
class _Files:
    """Copies the files a video names into a style's `media/` folder."""

    base: Path
    folder: Path
    made: list[Path] = field(default_factory=list)

    def own(self, ref: str, key: str = "") -> str:
        from reelspec.resolve import _media_file

        if ref.startswith("{{") or not re.fullmatch(rf"(kit:)?{kits.A_FILE.pattern}", ref, re.I):
            return ref
        path, _ = _media_file(self.base, ref)
        if path is None:
            return ref  # shown text, or missing: the check reports it
        data = path.read_bytes()
        if (
            key in ("theme", "extends", "name") and path.suffix in FILE_SUFFIXES
        ):  # a theme file: the files it names come too
            theme = kits.own_theme(yaml.safe_load(data), ref, self.base)
            if isinstance(theme, dict):
                # inside a theme file, `name` is a label and names no file
                theme = {k: v if k == "name" else self.walk(v, True, k) for k, v in theme.items()}
                data = json.dumps(theme, indent=2, ensure_ascii=False).encode()
        name, n = path.name, 2
        while (dest := self.folder / "media" / name).exists() and dest.read_bytes() != data:
            name, n = f"{path.stem}-{n}{path.suffix}", n + 1
        self.put(dest, data)
        if (boxes := path.with_suffix(".boxes.json")).is_file():
            self.put(dest.with_suffix(".boxes.json"), boxes.read_bytes())
        return f"media/{name}"

    def put(self, dest: Path, data: bytes) -> None:
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            self.made.append(dest)
            dest.write_bytes(data)

    def walk(self, node: Any, everywhere: bool, key: str = "") -> Any:
        """`node` with its files copied: in the fields that name one, or `everywhere`."""
        if isinstance(node, dict):
            return {k: self.walk(v, everywhere, k) for k, v in node.items()}
        if isinstance(node, list):
            return [self.walk(v, everywhere, key) for v in node]
        if not isinstance(node, str):
            return node
        if node.startswith(kits.BOX) and "#" in node:
            image, sep, name = node.removeprefix(kits.BOX).partition("#")
            return kits.BOX + self.own(image) + sep + name
        return self.own(node, key) if everywhere or key in kits.FILE_KEYS else node


def _numbers(plain: Json) -> set[str]:
    """The vars that a board has in number fields."""
    from reelspec.resolve import number_fields

    out = set()
    for path in number_fields(plain):
        value: Any = plain
        for key in path:
            value = value[key]
        if isinstance(value, str) and (var := PLACEHOLDER.fullmatch(value.strip())):
            out.add(var[1])
    return out


def _params(block: Json, header: Any, numbers: set[str]) -> Json:
    """The board's vars that a block uses, as its params; `numbers` fill number fields."""
    used = dict.fromkeys(PLACEHOLDER.findall(json.dumps(block, ensure_ascii=False)))
    values, _, _ = collect(header, env={})
    specs = header if isinstance(header, dict) else {}
    out: Json = {}
    for name in used:
        value, spec = values.get(name), specs.get(name)
        kind = spec.get("type", "text") if isinstance(spec, dict) else "text"
        if isinstance(value, bool):
            kind = "bool"
        elif isinstance(value, int | float):
            kind = "number"
        if value is None and kind == "text" and name in numbers:
            kind = "number"
        if value is not None:
            taken, why = kits.taken(value, kind)
            if why or str(taken) != str(value):  # a number shown as "1.2M" or "0.50"
                kind = "text"
            else:
                value = taken
        out[name] = {"type": kind}
        out[name] |= {"required": True} if value is None else {"default": value}
    return out


def _given(params: Json) -> Json:
    """A block's params filled with the video's vars of the same names."""
    return {k: f"{{{{{k}}}}}" for k in params}


def _yaml(data: Any, flow: bool | None = None) -> str:
    text: str = yaml.safe_dump(
        data, sort_keys=False, allow_unicode=True, width=100, default_flow_style=flow
    )
    return text


def _with_block(text: str, name: str, block: Json) -> str:
    """A style's file with one more block at the end of its `blocks:`; its comments stay."""
    lines = text.rstrip("\n").split("\n")
    start = next((i for i, line in enumerate(lines) if re.match(r"blocks:\s*(#.*)?$", line)), None)
    if start is None:
        lines.append("blocks:")
        start = len(lines) - 1
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"[^\s#]", lines[i])), None)
    end = len(lines) if end is None else end
    while end > start + 1 and re.match(r"#|\s*$", lines[end - 1]):
        end -= 1
    indent = next(
        (m[1] for x in lines[start + 1 : end] if (m := re.match(r"(\s+)[^\s#]", x))), "  "
    )
    new = [indent + line if line else "" for line in _yaml({name: block}).rstrip("\n").split("\n")]
    gap = [""] if end > start + 1 else []
    return "\n".join([*lines[:end], *gap, *new, *lines[end:]]) + "\n"


def _errors(board: Json, base: Path) -> dict[str, str]:
    """What `check` says is wrong in a board, by code, but for its fonts, its fit and the vars
    that get their value later (`--var`, `batch`, a source that needs the network)."""
    from reelspec.checks.static import static_checks
    from reelspec.resolve import resolve

    out = resolve(board, base, None, "offline")
    found = list(out.findings)
    if not any(f.code in ("E-SCHEMA", "E-VERSION", "E-ELEMENT", "E-KIT", "E-BLOCK") for f in found):
        found += static_checks(out.board)
    # no network here; a style's own look and shape
    skip = ("E-FONT", "E-OVERFLOW", "E-VAR", "E-VAR-RESOLVE")
    wrong = [f for f in found if f.severity == "error" and f.code not in skip]
    return {f.code: f.message for f in wrong if not PLACEHOLDER.search(f.message)}


def _verify(raw: Json, style: str, name: str, params: Json, base: Path, at_home: bool) -> Json:
    """KitError when a video that uses the new block fails: this one, and one that gives no
    more than it must (of another project, for a style at home). What that one gave."""
    head = {k: v for k, v in raw.items() if k not in kits.LOOK}
    needed = {k: v["type"] for k, v in params.items() if v.get("required")}
    if style in kits.found(base) and at_home == (kits.found(base)[style].parent == kits.home()):
        board = {**head, "kit": style, "scenes": [{name: _given(params)}]}
        for code, message in _errors(board, base).items():
            raise KitError(f"the saved block does not work: {code} {message}")
    able = [k for k, kind in needed.items() if kind in _EXAMPLES]  # a file stays a blank
    where = " in another project" if at_home else ""
    given = _given(needed)
    with tempfile.TemporaryDirectory() as elsewhere:
        place = Path(elsewhere) if at_home else base

        def errors(tried: Json) -> dict[str, str]:
            board = {"version": 1, "title": name, "kit": style, "scenes": [{name: tried}]}
            return _errors(board, place)

        for key in sorted(able, key=lambda k: needed[k] != "number"):  # the rest wait for these
            values = _TRIED.get(needed[key], [_EXAMPLES[needed[key]]])
            fits = (v for v in values if not errors(given | {key: v}))
            given[key] = next(fits, values[0])
        for code, message in errors(given).items():
            hint = f"; give {', '.join(needed)} a value in `vars:` first" if needed else ""
            raise KitError(f"the saved block does not work{where}: {code} {message}{hint}")
    return {k: given[k] for k in able}


def save(
    board: Path, style: str, scene: int, name: str, at_home: bool = False
) -> tuple[Path, Json, list[str]]:
    """Scene `scene` of a video (its number on the sheet) as block `name` of a style, which is
    made with the video's look when it is new. The style's file, the scene that now draws the
    same, and what to know."""
    base, raw = board.parent, parse(board)
    scenes = raw.get("scenes") if isinstance(raw, dict) else None
    if not isinstance(scenes, list) or not all(isinstance(s, dict) for s in scenes):
        raise KitError(f"{board} is not a storyboard")
    if not 0 <= scene < len(scenes):
        raise KitError(f"{board} has scenes 0 to {len(scenes) - 1}, not {scene}")
    if not re.fullmatch(ID_PATTERN, name):
        raise KitError(f"a block's name is letters, digits, - and _, got {name!r}")
    plain, _, findings = kits.expand({**raw, "scenes": [scenes[scene]]}, base)
    if findings:
        raise KitError("; ".join(f.message for f in findings))
    drawn = plain["scenes"][0]
    if not isinstance(canvas := drawn.get(CANVAS), dict):
        raise KitError(
            f"scene {scene} is a `{template_of(drawn)}`; only a `canvas` scene can be a block."
            " Draw it with elements first"
        )
    for code, message in _errors({**raw, "scenes": [scenes[scene]]}, base).items():
        raise KitError(f"scene {scene} has an error; fix it first: {code} {message}")
    place = _place(base, at_home)
    if not _in(place, style):
        if not at_home and _in(kits.home(), style):  # the one this video's `kit:` reads
            place, at_home = kits.home(), True
        elif at_home and _in(_place(base, False), style):
            raise KitError(
                f"style {style!r} is in this project; `reelspec kit add {style} --home` copies it"
                " to home first"
            )
    folder = place / _named(style)
    path, is_new = folder / FILE, not _in(place, style)
    if is_new and folder.exists():
        raise KitError(f"{folder} exists and has no {FILE}")
    files, notes = _Files(base, folder), []
    look = {k: v for k, v in kits.look(raw, base).items() if k in kits.LOOK}
    old = None if is_new else path.read_text(encoding="utf-8")
    if old is not None:
        kit = kits.load(style, base, at_home)
        if name in kit.blocks:
            raise KitError(f"style {style!r} has a block {name!r}; pick another name")
        if {k: v for k, v in kit.data.items() if k in kits.LOOK} != look:
            notes.append(f"the look stays the one of {style}, which differs from this video's")
    keys = ("size", "layout", "bg", "elements", "timeline")
    block = {"at": "fill", "lead": 0, **{k: canvas[k] for k in keys if k in canvas}}
    if not canvas.keys() & {"size", "layout"}:  # its px, for a video of another shape
        block["size"] = list(kits.design(look.get("preset"), base)[0])
    if params := _params(block, raw.get("vars"), _numbers(plain)):
        block = {"params": params, **block}
    try:
        text = old
        if text is None:
            head = {"name": style, "version": 1, **files.walk(look, True)}
            text = _yaml(head, flow=False) + "\nblocks:\n"
        block = {k: files.walk(v, k == "params") for k, v in block.items()}
        want = yaml.safe_load(text)
        want["blocks"] = (want.get("blocks") or {}) | {name: block}
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(_with_block(text, name, block), encoding="utf-8")
        if yaml.safe_load(path.read_text(encoding="utf-8")) != want:  # the others as they were
            raise KitError(f"could not add a block to {path}: write its `blocks:` a block a line")
        kits.load(style, base, at_home)
        given = _verify(raw, style, name, params, base, at_home)
        if odd := {k: v for k, v in given.items() if v != _EXAMPLES[params[k]["type"]]}:
            for key, value in odd.items():
                block["params"][key]["example"] = value  # for the picture
            path.write_text(_with_block(text, name, block), encoding="utf-8")
    except (KitError, yaml.YAMLError, OSError) as exc:
        if old is None:
            shutil.rmtree(folder, ignore_errors=True)
        else:
            path.write_text(old, encoding="utf-8")
            for made in files.made:
                made.unlink(missing_ok=True)
        if isinstance(exc, KitError):
            raise
        raise KitError(f"could not add a block to {path}: {exc}") from exc
    rest = {k: v for k, v in drawn.items() if k != CANVAS}
    use = {name: _given(params), **rest}
    if not params:
        notes.append(
            f"its texts are fixed: in {path}, put {{{{text}}}} where one changes, and describe"
            f" it under the block's `params`"
        )
    return path, use, notes


# --- the verbs -------------------------------------------------------------------------


def add_parser(sub: Any) -> None:
    kit = sub.add_parser("kit", help="your styles: a look and blocks to use in every video")
    verbs = kit.add_subparsers(dest="kit_verb", required=True)

    def verb(name: str, help: str) -> argparse.ArgumentParser:
        p: argparse.ArgumentParser = verbs.add_parser(name, help=help)
        p.add_argument("--root", type=Path, default=Path("."), help="the project (default: here)")
        return p

    home = "in ~/.reelspec/kits, for all your projects, not in this one"
    verb("list", "your styles, the project's and the ones at home")
    show = verb("show", "a style's blocks, their blanks and a picture of them")
    show.add_argument("name")
    show.add_argument(
        "-o", type=Path, metavar="FILE.png", help=f"the picture (default: {PREVIEW} beside {FILE})"
    )
    show.add_argument("--text", action="store_true", help="no picture")
    show.add_argument("--json", action="store_true", help="findings of the picture as JSON")
    show.add_argument("--offline", action="store_true", help="fonts from the cache only")
    new_p = verb("new", "a style of your own, from a starter one with blocks")
    new_p.add_argument("name")
    new_p.add_argument("--extends", metavar="STYLE", help="a variation of this style")
    new_p.add_argument("--preset", help="its shape, such as youtube-shorts (default: youtube)")
    new_p.add_argument("--blocks", metavar="A,B", help="only these starter blocks (default: all)")
    new_p.add_argument("--home", action="store_true", help=home)
    for name, what in (("add", "copy a style from home into this project"),
                       ("update", "replace a style's copy with the one at home")):  # fmt: skip
        p = verb(name, what)
        p.add_argument("name")
        p.add_argument("--home", action="store_true", help="the other way: from here to home")
    save_p = verbs.add_parser("save", help="a scene of a video as a block of a style")
    save_p.add_argument("board", type=Path, help="storyboard file (YAML or JSON)")
    save_p.add_argument("name", help="the style; a new one takes the video's look")
    save_p.add_argument("--scene", type=int, required=True, help="its number on the sheet, from 0")
    save_p.add_argument("--as", dest="block", required=True, metavar="BLOCK")
    save_p.add_argument("--home", action="store_true", help=home)


def block_names(listed: str) -> list[str]:
    return [b.strip() for b in listed.split(",") if b.strip()]


def created_text(name: str) -> str:
    return f"use: `kit: {name}` in a video; `reelspec kit show {name}` draws it\n"


def saved_text(name: str, use: Json, notes: list[str]) -> str:
    said = "".join(f"note: {note}\n" for note in notes)
    return f"use, with `kit: {name}`, as the scene:\n{_yaml([use])}{said}"


def draw(name: str, root: Path, dest: Path, fonts: FontMode) -> tuple["Outcome", list[str]]:
    """A picture of the style's blocks at `dest`, and the blocks it leaves out."""
    from reelspec.sheet import sheet

    board, left = show_board(name, root)
    return sheet(root / FILE, dest, font_mode=fonts, board=board), left


def _show(args: argparse.Namespace) -> int:
    from reelspec.cli import print_findings

    if not args.json:
        sys.stdout.write(show_text(args.name, args.root))
    if args.text:
        return 0
    dest = args.o or kits.load(args.name, args.root).folder / PREVIEW
    out, left = draw(args.name, args.root, dest, "offline" if args.offline else "online")
    print_findings(out.findings, args.json)
    if left:
        print(f"not drawn, no `example` for a picture: {', '.join(left)}", file=sys.stderr)
    if not out.outputs:
        return 1
    print(f"wrote {dest}", file=sys.stderr)
    return 0


def run(args: argparse.Namespace) -> int:
    root = args.board.parent if args.kit_verb == "save" else args.root
    for f in plugins.load(root):
        print(f"reelspec: {f.code} {f.message}", file=sys.stderr)
    try:
        if args.kit_verb == "list":
            sys.stdout.write(list_text(root))
        elif args.kit_verb == "show":
            return _show(args)
        elif args.kit_verb == "new":
            picked = None
            if args.blocks is not None:
                picked = block_names(args.blocks)
            path = new(args.name, root, args.home, args.extends, args.preset, picked)
            print(f"wrote {path}", file=sys.stderr)
            sys.stdout.write(created_text(args.name))
        elif args.kit_verb == "save":
            path, use, notes = save(args.board, args.name, args.scene, args.block, args.home)
            print(f"wrote {path}", file=sys.stderr)
            sys.stdout.write(saved_text(args.name, use, notes))
        else:
            print("\n".join(copy(args.name, root, args.home, args.kit_verb == "update")))
    except (KitError, OSError) as exc:
        print(f"reelspec: {exc}", file=sys.stderr)
        return 2
    except BoardError as exc:
        for f in exc.findings:
            print(f"{f.severity} {f.code} {f.pointer or '/'}: {f.message}", file=sys.stderr)
        return 1
    return 0

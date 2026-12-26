"""`reelspec mcp`: a stdio MCP server whose tools wrap the CLI verbs (R45).

Each tool calls the functions its verb calls and answers with their result, never with
what a verb printed: the text or JSON the verb puts on stdout. The drawing tools answer with
the files written and the findings left, and `render_still` / `render_sheet` add the picture.
A refused call is an error result whose text is always the same JSON, `REFUSAL`. The `mcp`
package is the optional extra `reelspec[mcp]`; the core install does not need it.
"""

import argparse
import base64
import contextlib
import functools
import inspect
import io
import json
import re
import sys
import tempfile
import threading
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, ParamSpec, TypeVar

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer
    from mcp.types import CallToolResult, Tool

    from reelspec.fonts import FontMode
    from reelspec.model import Finding
    from reelspec.render import Outcome

P = ParamSpec("P")
T = TypeVar("T")
INSTALL = "reelspec: the MCP server needs the extra: pip install 'reelspec[mcp]'"
INSTRUCTIONS = (
    "reelspec turns a storyboard file (YAML or JSON) into a GIF or MP4, in three steps. "
    "1. `find_parts`, once, with what each scene must show: it gives each part with its fields, "
    "an example and the name of a guide. 2. Write the storyboard file: `{version: 1, title, "
    "scenes: [...]}`. 3. `render_video`: it checks first, and a refusal lists every problem with "
    "its place; fix them and call it again. `render_sheet` shows every scene in one picture. "
    "Before a promo, read `describe_scene` `guide:promo` and agree a one-line-per-scene outline "
    "with the user. `more_tools` has the rest: whole examples, looks, saved styles, store "
    "pictures, a check alone. "
)
REFUSAL = (
    "A refused call is an error result with JSON text "
    '`{"ok": false, "error": "BoardError", "message": "...", "findings": [{"pointer": '
    '"/scenes/0/title", "code": "E-SCHEMA", "severity": "error", "message": "..."}]}`: '
    "`error` is BoardError (fix the storyboard), InvalidArgument (fix the call), UsageError "
    "(a value, a file or a missing program; the message says which), RenderError or "
    "InternalError; `pointer` is a JSON pointer into the storyboard, "
    "empty for the whole call; `findings` is never empty."
)
MAX_FINDINGS = 50  # listed in one refusal; its message says how many were left out
MAX_MESSAGE = 1000  # characters of one message: some quote the value they are about
_UNLOADED: list[str] = []  # why plugins did not load in the call being answered
BOARD_SUFFIXES = (".yaml", ".yml", ".json")
IMAGE_EDGE = 1568  # px, longest side of a picture in a reply; the file keeps its full size
IMAGE_BYTES = 700_000  # a larger PNG goes as JPEG: some clients refuse replies over 1 MB
_LOCK = threading.Lock()  # one call at a time: registries and stdout are process-wide


def _clip(text: str) -> str:
    return text if len(text) <= MAX_MESSAGE else f"{text[:MAX_MESSAGE]}... (cut)"


def _clipped(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**f, "message": _clip(f["message"])} for f in findings]


class Refused(Exception):
    """A verb said no: `body` is what the caller gets."""

    def __init__(self, error: str, message: str, findings: list[dict[str, Any]] | None = None):
        super().__init__(message)
        if findings:
            findings = sorted(findings, key=lambda f: f["severity"] != "error")  # errors first
            message = f"{len(findings)} problem{'s' * (len(findings) > 1)}; see `findings`"
            if (left := len(findings) - MAX_FINDINGS) > 0:
                message += f" (the first {MAX_FINDINGS} are listed, {left} left out)"
        else:
            message = _clip(message)
            findings = [{"pointer": "", "code": error, "severity": "error", "message": message}]
        self.body = {
            "ok": False,
            "error": error,
            "message": message,
            "findings": _clipped(findings[:MAX_FINDINGS]),
        }


def _tool(fn: Callable[P, T]) -> Callable[P, T]:
    """A tool: one runs at a time, what its code prints stays out of the protocol's stdout, and
    the errors a verb expects become `Refused` (any other is an InternalError)."""

    @functools.wraps(fn)
    def run(*args: P.args, **kwargs: P.kwargs) -> T:
        from reelspec.encode import FfmpegFailed, FfmpegMissing
        from reelspec.kits import KitError
        from reelspec.model import BoardError
        from reelspec.render import UsageError

        hush = io.StringIO()
        with _LOCK, contextlib.redirect_stdout(hush), contextlib.redirect_stderr(hush):
            _UNLOADED.clear()
            try:
                return fn(*args, **kwargs)
            except BoardError as exc:
                raise Refused("BoardError", str(exc), _dicts(exc.findings)) from exc
            except (UsageError, FfmpegMissing, KitError, OSError) as exc:
                raise Refused("UsageError", _with_plugins(str(exc))) from exc
            except FfmpegFailed as exc:
                raise Refused("RenderError", str(exc)) from exc

    return run


def _load_plugins(base: Path) -> None:
    """The plugins of the project at `base`; `_with_plugins` tells those that did not load."""
    from reelspec import plugins

    _UNLOADED[:] = [f"{f.code} {f.message}" for f in plugins.load(base)]


def _with_plugins(message: str) -> str:
    """A refusal's message; a name may be unknown because its plugin did not load."""
    return "; ".join([message, *_UNLOADED])


def _dicts(findings: "list[Finding]") -> list[dict[str, Any]]:
    from reelspec.model import findings_doc

    return list(findings_doc(findings)["findings"])


def _drawn(out: "Outcome") -> dict[str, Any]:
    """A drawing verb's answer: the files it wrote and the findings that did not stop it."""
    findings = _dicts(out.findings)
    if not out.outputs:
        error = "BoardError" if out.errors else "RenderError"
        raise Refused(error, "nothing was drawn", findings if out.errors else None)
    return {"ok": True, "files": [str(p) for p in out.outputs.values()], "findings": findings}


def _picture(path: Path) -> tuple[bytes, str]:
    """The picture for a reply, and its MIME type: at most IMAGE_EDGE px and IMAGE_BYTES."""
    from PIL import Image

    with Image.open(path) as image:
        if max(image.size) <= IMAGE_EDGE and path.stat().st_size <= IMAGE_BYTES:
            return path.read_bytes(), "image/png"
        small = image.convert("RGB")
    small.thumbnail((IMAGE_EDGE, IMAGE_EDGE))
    png = io.BytesIO()
    small.save(png, "PNG")
    if png.tell() <= IMAGE_BYTES:
        return png.getvalue(), "image/png"
    while True:  # noise compresses badly: shrink until it fits
        jpeg = io.BytesIO()
        small.save(jpeg, "JPEG", quality=85)
        if jpeg.tell() <= IMAGE_BYTES:
            return jpeg.getvalue(), "image/jpeg"
        small.thumbnail((small.width * 3 // 4, small.height * 3 // 4))


def _draw_picture(draw: "Callable[[Path], Outcome]", out: str | None) -> "CallToolResult":
    """What `draw` made at the path it is given, with the picture itself; without `out` the
    picture is only in the reply."""
    from mcp.types import CallToolResult, ImageContent, TextContent

    with tempfile.TemporaryDirectory(prefix="reelspec-mcp-") as tmp:
        path = Path(_word(out)) if out else Path(tmp) / "picture.png"
        body = _drawn(draw(path))
        data, mime = _picture(path)
    if not out:
        body["files"] = []
    return CallToolResult(
        content=[
            TextContent(type="text", text=json.dumps(body, indent=2)),
            ImageContent(type="image", data=base64.b64encode(data).decode(), mime_type=mime),
        ],
        structured_content=body,
    )


def _fonts(offline: bool) -> "FontMode":
    return "offline" if offline else "online"


def _one_of(what: str, value: str, known: Iterable[str]) -> str:
    if value not in (names := list(known)):
        raise Refused("InvalidArgument", f"{what} {value!r} is not one of: {', '.join(names)}")
    return value


def _named(value: str | None) -> str | None:
    """`_word` of an argument that may be left out."""
    return value if value is None else _word(value)


def _word(value: str) -> str:
    """A name or a path; one that starts with `-` is an option in the wrong place."""
    if value.startswith("-"):
        raise Refused("InvalidArgument", f"{value!r} starts with `-`; write a file as `./{value}`")
    return value


def _board(path: str) -> Path:
    """A storyboard's path. Only storyboard files: errors quote the text they are about."""
    if Path(path).suffix.lower() not in BOARD_SUFFIXES:
        raise Refused("InvalidArgument", f"{path!r} is not a .yaml, .yml or .json file")
    return Path(_word(path))


@_tool
def find_parts(needs: list[str]) -> str:
    """Find the parts that fit what a scene must do, each with an example ready to paste.

    Call it first, once, with a need per scene in plain English, e.g. `["show a number growing",
    "point at a button in a screenshot"]`; it searches scenes, elements, actions, icons,
    transitions, backgrounds and themes. The best part comes with its fields; for another
    one's, or every nested one, use `describe_scene`. A group's name as a need (people, places,
    objects, data, process, text, screens, layout, effects, moves) lists its parts. Plain text,
    about 900 characters a need; says when nothing fits. Local and quick, writes nothing."""
    from reelspec.find import text

    _load_plugins(Path.cwd())
    return _calls(text([_word(n) for n in needs]))


def _calls(told: str) -> str:
    """What a text says of the command line, as this server's calls."""
    for said, meant in (
        (r"`reelspec find '([^`]+)'`", r"`find_parts` needs `\1`"),
        (r"`reelspec find`", "`find_parts`"),
        (r"or see `reelspec scenes`", "a group such as `screens`"),
        (r"`reelspec guide (\w+)`", r"`describe_scene` name `guide:\1`"),
        (r"`reelspec describe ([^`]+)`", r"`describe_scene` name `\1`"),
        (r"`reelspec example ([^`]+)`", r"`more_tools` tool `get_example`, name `\1`"),
        (r"`reelspec find ([^`]+)`", r"`find_parts` needs `\1`"),
    ):
        told = re.sub(said, meant, told)
    return told


@_tool
def list_scenes(kind: str = "template") -> str:
    """List the names a storyboard can use, one per line with what each is for.

    For browsing; to choose a part for a need, `find_parts` answers in far less text. Scenes are
    `kind` template, canvas parts `element` and `action`; `describe_scene` gives one name's
    fields. For looks (themes, palettes, backgrounds) prefer `list_options`, which also gives
    their knobs. Local and quick; plain text of 1 to 6 KB.
    Includes parts and plugins of the project in the server's working directory."""
    from reelspec import canvas
    from reelspec.cli import CATALOGUED, scenes_text

    _one_of("kind", kind, [*canvas.KINDS, *CATALOGUED[2:]])
    _load_plugins(Path.cwd())
    return scenes_text(kind)


@_tool
def describe_scene(name: str) -> str:
    """Get every field of one part, with type, whether it is required and its default; or a guide.

    For a part that `find_parts` named without its fields. Answers with JSON: the name, `doc`,
    `fields: [{name, type, required, default}]` and often an `example` to copy. Elements also
    list `place`, the keys that lay them out without `at`; a name shared by a template and an
    element lists the other under `also`. `guide:NAME` answers with that guide's text (2 to
    10 KB): read one when `find_parts` names it. An unknown name is refused. Local, writes
    nothing."""
    from reelspec.cli import GUIDES, SKILL_DIR, describe_any, unknown

    if name.startswith("guide:"):
        topic = _one_of("guide", name.removeprefix("guide:"), GUIDES)
        return (SKILL_DIR / GUIDES[topic]).read_text(encoding="utf-8")
    _load_plugins(Path.cwd())
    if (info := describe_any(_word(name))) is None:
        raise Refused("UsageError", _with_plugins(_calls(unknown(name))))
    info["doc"] = _calls(str(info.get("doc", "")))
    return json.dumps(info, indent=2) + "\n"


@_tool
def get_schema(part: str | None = None) -> str:
    """Get the JSON Schema of the storyboard format, one part at a time.

    To write a board by hand use `get_example` and `describe_scene` instead; ask for this when
    a program checks or generates boards. Without `part`: the top level, with the size of each
    definition under `$defs` in place of its text (about 3 KB). With `part`: that definition,
    up to 55 KB, whose `$ref`s name other parts. `all` is the whole schema, about 90 KB, the
    only answer a validator can load. It cannot express every rule (missing vars, text that
    overflows, reading time): `validate_storyboard` checks those. Local, writes nothing."""
    from reelspec.templates import build_schema

    _load_plugins(Path.cwd())
    schema = build_schema()
    defs = schema["$defs"]
    if part is None:
        sizes = {name: f"{len(_compact(body))} characters" for name, body in defs.items()}
        return _compact({**schema, "$defs": sizes})
    if part == "all":
        return _compact(schema)
    if part not in defs:
        raise Refused("InvalidArgument", f"no part {part!r}; one of: {', '.join(defs)}, all")
    return _compact(defs[part])


def _compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@_tool
def get_example(name: str | None = None) -> str:
    """Get a complete storyboard as YAML, ready to save to a file and edit.

    The fastest start: pass a template name from `list_scenes` for a one-scene board of it,
    `walkthrough` for a product walkthrough on one canvas, or nothing for the full README
    demo. For the fields the example leaves out, call `describe_scene`. An unknown name is refused.
    Local, writes nothing: saving the text is up to you, since the other tools take a path."""
    from reelspec.cli import example_text, unknown

    if (board := example_text(_word(name) if name else None)) is None:
        raise Refused("UsageError", _calls(unknown(str(name))))
    return board


@_tool
def validate_storyboard(
    board: str,
    preset: str | None = None,
    locale: str | None = None,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    """Check a storyboard file and get every problem at once, each with its place.

    Call it after each edit and before rendering: it loads the board in a headless browser and
    also finds text that overflows, scenes too short to read and files over budget. Answers
    with JSON `{"ok": bool, "findings": [{pointer, code, severity, message}]}`; `ok` is false
    when any severity is `error`, and warnings do not stop a render. A board with errors is an
    answer, not a refusal. Takes seconds. May download the board's fonts and pin them in
    `reelspec.fonts.lock` beside it; `offline` prevents the downloads."""
    from reelspec.cli import check_board
    from reelspec.model import BoardError, findings_doc

    path = _board(board)
    try:
        found = check_board(path, _named(preset), vars or {}, _fonts(offline), locale).findings
    except BoardError as exc:
        found = exc.findings
    answer = findings_doc(found)
    return json.dumps({**answer, "findings": _clipped(answer["findings"])}, indent=2) + "\n"


@_tool
def render_still(
    board: str,
    t: float,
    out: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> Any:
    """See one frame of a storyboard: the picture comes back in the reply.

    Use it to check a moment (a zoom, an overlap); for every scene at a glance use
    `render_sheet`, for the finished file `render_video`. The reply is JSON `{ok, files,
    findings}` and a PNG, or a JPEG when large, at most 1568 px on its longest side. Nothing
    is saved unless `out` names a file, which is written full size, replacing any file there.
    A board with errors is refused with its findings, unless `force`. Takes seconds."""
    from reelspec.render import still

    path, size = _board(board), _named(preset)
    return _draw_picture(
        lambda dest: still(path, t, dest, size, force, vars or {}, _fonts(offline)), out
    )


@_tool
def render_sheet(
    board: str,
    out: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
    every: float | None = None,
) -> Any:
    """See the whole storyboard as one contact sheet, a labelled tile per scene, in the reply.

    Look at it after `validate_storyboard` passes and before the slower `render_video`; with
    `every` it shows a moment every so many seconds, for motion and drawn scenes. For one exact
    moment use `render_still`. The reply is JSON `{ok, files, findings}` and a PNG, or a
    JPEG when large, at most 1568 px on its longest side. Nothing is saved unless `out` names a
    file, which is written full size, replacing any file there. A board with errors is refused
    with its findings, unless `force`. Takes seconds."""
    from reelspec.sheet import sheet

    path, size = _board(board), _named(preset)
    return _draw_picture(
        lambda dest: sheet(path, dest, size, force, vars or {}, _fonts(offline), every=every), out
    )


@_tool
def render_video(
    board: str,
    out: str | None = None,
    formats: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
    draft: bool = False,
) -> dict[str, Any]:
    """Render the finished storyboard to GIF, MP4 and/or transparent MOV or WebM files on disk.

    The last step, once `render_sheet` looks right: it draws every frame, so it takes from
    several seconds to minutes. Writes `<out>.<format>` (`<out>.draft.<format>` with `draft`),
    replacing files of that name, and answers with JSON `{ok, files, findings}`, the
    paths but not the video itself. Needs the browser, which `reelspec setup` gets. A board
    with errors is refused with its findings, unless `force`."""
    from reelspec.render import render

    base = Path(_word(out)) if out else None
    asked = formats.split(",") if formats else None
    return _drawn(
        render(
            _board(board),
            base,
            asked,
            _named(preset),
            force,
            vars or {},
            _fonts(offline),
            draft=draft,
        )
    )


@_tool
def render_pictures(
    board: str,
    stores: str | None = None,
    out: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Write a store listing's pictures (extension, snap, app): one per scene, at each size.

    For still pictures, not a video: `shot` scenes are screenshots with a headline, `promo`
    scenes the tiles and banners (`describe_scene` has their fields). Writes
    `<out>/<store>/<picture>-<n>.png`, replacing files of that name, and `<out>/sheet.png`, all
    of them on one sheet to look at. Answers with JSON `{ok, files, findings}`. Every size is
    checked; a board with errors is refused with its findings, unless `force`. Takes seconds."""
    from reelspec.pictures import pictures

    path = _board(board)
    root = Path(_word(out)) if out else Path(f"{path.with_suffix('')}-pictures")
    names = stores.split(",") if stores else None
    fonts = _fonts(offline)
    return _drawn(pictures(path, root, names, force, vars or {}, fonts, sheet=root / "sheet.png"))


@_tool
def list_options(part: str | None = None, as_json: bool = False) -> str:
    """List the looks a board can take: themes, palettes, type sets, backgrounds, motion and more.

    Use it when choosing or changing a style; `tune_board` instead suggests changes for one
    board. Without `part`, every part with its entries and the board's layout, media and story
    building blocks (about 10 KB, 80 KB as JSON); with `part`, that part and all its knobs.
    Show the user these choices, and that `create_part` adds their own. Local, writes nothing."""
    from reelspec import catalog

    if part:
        _one_of("part", part, catalog.PARTS)
    _load_plugins(Path.cwd())
    cat = catalog.catalogue(Path.cwd())
    if as_json:
        return json.dumps(catalog.options_json(cat, part or None), indent=1) + "\n"
    return catalog.options_text(cat, part or None)


@_tool
def tune_board(board: str) -> str:
    """Suggest how to change the look of one storyboard, for when the user dislikes it.

    Answers with plain text, about 1 KB: what the board uses now for each part, the 3 nearest
    alternatives and the dial moves with most effect, in the words a board takes. It changes
    nothing: edit the board, then compare with `render_sheet`. For the full catalogue use
    `list_options`. A file that does not parse is refused."""
    from reelspec import catalog

    path = _board(board)
    _load_plugins(path.parent)
    try:
        return catalog.tune_board(path)
    except ValueError as exc:
        raise Refused("UsageError", _with_plugins(str(exc))) from exc


@_tool
def create_part(kind: str, name: str, root: str = ".") -> str:
    """Create a commented skeleton for a look or element of your own in a project folder.

    Use it when `list_options` and `list_scenes` have nothing that fits. Writes new files under
    `root` (YAML for theme, palette, background, skin and typeset; Python and JavaScript for
    element and action) plus `reelspec.toml` if missing, and never replaces a file: a name
    that exists or is built in is refused. Answers with one line on how to use the part."""
    from reelspec import catalog

    _one_of("kind", kind, catalog.NEW_KINDS)
    try:
        _, use = catalog.new(kind, _word(name), Path(root))
    except ValueError as exc:
        raise Refused("UsageError", _with_plugins(str(exc))) from exc
    return f"use: {use}\n"


@_tool
def list_styles(root: str = ".", name: str | None = None) -> str:
    """List the user's saved styles: a look and named blocks to reuse in every video.

    Look here before a new video: a board that says `kit: NAME` draws its scenes with that
    style's blocks. Without `name`, a line per style with its blocks; with `name`, when to use
    each block and the blanks it takes. Styles in the project come before those in the user's
    home folder. Local, writes nothing; `render_style` shows the picture."""
    from reelspec import kit_verbs

    _load_plugins(Path(root))
    if name:
        return kit_verbs.show_text(_word(name), Path(root))
    return kit_verbs.list_text(Path(root))


@_tool
def render_style(name: str, root: str = ".", out: str | None = None, offline: bool = False) -> Any:
    """See every block of one saved style, a labelled tile each, in the reply.

    Show it to the user after `create_style` and after each change of its `kit.yaml`, so that
    they approve a picture and not a file. The reply is JSON `{ok, files, findings}` and a PNG,
    or a JPEG when large. Nothing is saved unless `out` names a file. Takes seconds."""
    from reelspec import kit_verbs

    _load_plugins(Path(root))
    return _draw_picture(
        lambda dest: kit_verbs.draw(_word(name), Path(root), dest, _fonts(offline))[0], out
    )


@_tool
def create_style(
    name: str,
    root: str = ".",
    extends: str | None = None,
    home: bool = False,
    preset: str | None = None,
    blocks: list[str] | None = None,
) -> str:
    """Create a style for the user's videos: a starter look with 10 blocks, ready to change.

    Ask for the name and the place first. Writes `reelspec/kits/NAME/kit.yaml` in the project,
    or `~/.reelspec/kits/NAME/kit.yaml` with `home`; edit that file to change the look or the
    blocks. `preset` gives its shape (`youtube-shorts` is vertical; default `youtube`) and
    `blocks` keeps only those starter blocks. `extends` starts a variation that lists only what
    differs. A style that exists is refused, never replaced. To keep a scene of a finished
    video use `save_block`."""
    from reelspec import kit_verbs

    _load_plugins(Path(root))
    picked = kit_verbs.block_names(",".join(map(_word, blocks))) if blocks is not None else None
    kit_verbs.new(_word(name), Path(root), home, extends, preset, picked)
    return kit_verbs.created_text(name)


@_tool
def copy_style(name: str, root: str = ".", home: bool = False, update: bool = False) -> str:
    """Copy a saved style from the user's home folder into the project, or back with `home`.

    A project's copy keeps its videos as they are, and goes with the project to other people.
    A copy that exists is refused unless `update`, which replaces it and keeps the old one
    beside it as `NAME.before`. The style it extends is copied with it."""
    from reelspec import kit_verbs

    _load_plugins(Path(root))
    return "\n".join(kit_verbs.copy(_word(name), Path(root), home, update)) + "\n"


@_tool
def save_block(board: str, style: str, scene: int, block: str, home: bool = False) -> str:
    """Save one scene of a storyboard as a block of a style, to use it again in other videos.

    For a scene the user likes, once they agree to keep it. Only `canvas` scenes can be saved.
    Adds the block and the files it uses to the style; a style that does not exist is made
    with the video's look. Answers with the scene that draws the same; then mark in the style's
    file what changes from video to video. A block that exists is refused."""
    from reelspec import kit_verbs

    path = _board(board)
    _load_plugins(path.parent)
    _, use, notes = kit_verbs.save(path, _word(style), scene, block, home)
    return kit_verbs.saved_text(style, use, notes)


# The tools, each with its title and MCP annotations. Reading tools change nothing; the
# others say what they may touch: files (`out`, a font lock) and the network (fonts, `from:`).
_READS = {"read_only_hint": True, "idempotent_hint": True, "open_world_hint": False}
_CHECKS = {**_READS, "read_only_hint": False, "destructive_hint": False, "open_world_hint": True}
_WRITES = {**_CHECKS, "destructive_hint": True}
_CREATES = {"read_only_hint": False, "destructive_hint": False, "open_world_hint": False}
Tools = tuple[tuple[Callable[..., Any], str, dict[str, bool]], ...]
TOOLS: Tools = (
    (find_parts, "Find the parts for a need", _READS),
    (list_scenes, "List scenes and parts", _READS),
    (describe_scene, "Describe one name", _READS),
    (get_schema, "Get the storyboard JSON Schema", _READS),
    (get_example, "Get an example storyboard", _READS),
    (validate_storyboard, "Validate a storyboard", _CHECKS),
    (render_still, "See one frame", _WRITES),
    (render_sheet, "See every scene", _WRITES),
    (render_video, "Render the GIF or MP4", _WRITES),
    (render_pictures, "Make store pictures", _WRITES),
    (list_options, "List the looks", _READS),
    (tune_board, "Suggest look changes", _READS),
    (create_part, "Create your own part", _CREATES),
    (list_styles, "List saved styles", _READS),
    (render_style, "See a style's blocks", _WRITES),
    (create_style, "Create a style", _CREATES),
    (copy_style, "Copy a style", {**_CREATES, "destructive_hint": True}),
    (save_block, "Save a scene as a block", _CREATES),
)


# What a client is shown; the others are told and run by `more_tools`, so a session does not
# carry all their descriptions. Called by name they work too.
MAIN = ("find_parts", "describe_scene", "render_sheet", "render_video")


def _more_tools(mcp: "MCPServer", tools: "Tools") -> Callable[..., Any]:
    others = {fn.__name__: title for fn, title, _ in tools if fn.__name__ not in MAIN}

    async def more_tools(tool: str | None = None, arguments: dict[str, Any] | None = None) -> Any:
        """Use one of reelspec's other tools: examples, looks, saved styles, store pictures, checks.

        Without `tool`: their names, a line each. With `tool`: what it does and its arguments.
        With `tool` and `arguments` (`{}` when it needs none): runs it and answers with its
        result. `validate_storyboard` checks without drawing, `get_example` gives a whole
        storyboard, `render_still` one frame, `list_styles` the user's saved styles. Some write
        files, which their description says."""
        from mcp.types import CallToolResult, TextContent

        if tool is None and arguments:
            raise Refused(
                "InvalidArgument", "`arguments` needs `tool`, the name of the tool to run"
            )
        if tool is None:
            body = "\n".join(f"{name}: {title}" for name, title in others.items()) + "\n"
        else:
            _one_of("tool", tool, others)
            if arguments is not None:
                return await mcp.call_tool(tool, arguments)
            listed = await _described(mcp)
            told = next(t for t in listed if t.name == tool)
            body = f"{told.description}\n\narguments: {_compact(told.input_schema)}\n"
        return CallToolResult(content=[TextContent(type="text", text=body)])

    return more_tools


async def _described(mcp: "MCPServer") -> "list[Tool]":
    """Every tool, the hidden ones too."""
    listed: list[Tool] = await mcp.every_tool()  # type: ignore[attr-defined]
    return listed


def _arguments() -> dict[str, dict[str, Any]]:
    """What the tools' input schemas say of each argument, by `name` or `tool.name`."""
    from reelspec import canvas
    from reelspec.catalog import NEW_KINDS, PARTS
    from reelspec.cli import CATALOGUED
    from reelspec.pictures import load_groups, load_stores
    from reelspec.presets import load_presets

    presets = ", ".join(load_presets())
    return {
        "board": {
            "description": "Path of the storyboard file (.yaml, .yml or .json), e.g. "
            "`demo/board.yaml`, absolute or from the server's working directory. A path, "
            "not the storyboard's text."
        },
        "preset": {
            "description": f"Output size, rate and formats: {presets}, or the project's own. "
            "Default: the board's `preset`, else readme-gif."
        },
        "vars": {
            "description": "Values for the board's `{{name}}` placeholders, e.g. "
            '`{"version": "1.4.0"}`; they win over the board\'s own `vars`.'
        },
        "offline": {"description": "Use only cached fonts and values, no network (default false)."},
        "force": {
            "description": "Draw despite check errors, except a board that does not load "
            "(default false)."
        },
        "locale": {
            "description": "One entry of the board's `locales`, e.g. `es`, or `all` (default)."
        },
        "more_tools.tool": {
            "description": "One of the other tools, e.g. `get_example`. Default: list them."
        },
        "more_tools.arguments": {
            "description": 'The arguments to run it with, e.g. `{"name": "terminal"}`. Default: '
            "say what the tool does and takes, and do not run it."
        },
        "find_parts.needs": {
            "description": "What each scene must do, in plain English, e.g. "
            '`["compare before and after", "ask people to subscribe"]`.'
        },
        "list_scenes.kind": {
            "description": "What to list (default template).",
            "enum": [*canvas.KINDS, *CATALOGUED[2:]],
        },
        "describe_scene.name": {
            "description": "A name from `find_parts`, e.g. `terminal`; `bg:TYPE` for a "
            "background, e.g. `bg:mesh`; `element:NAME`, `template:NAME` or `action:NAME` "
            "when a name is shared, e.g. `element:quote`; `icon:NAME` for an icon; `guide:NAME` "
            "for a guide, e.g. `guide:charts`."
        },
        "get_schema.part": {
            "description": "One definition, e.g. `scene` or `element`; the names are in the "
            "answer without it. `all`: the whole schema. Default: the top level."
        },
        "get_example.name": {
            "description": "A template name, e.g. `terminal`, or `walkthrough`. "
            "Default: the README demo."
        },
        "render_still.t": {
            "description": "Seconds from the start, e.g. `2.5`; 0 to the video's length.",
            "minimum": 0,
        },
        "out": {
            "description": "Also write the PNG here, e.g. `out/frame.png`, in a folder that "
            "exists. Default: only in the reply."
        },
        "render_video.out": {
            "description": "Path without extension, e.g. `out/demo` for `out/demo.gif`. "
            "Default: the board's path without its extension."
        },
        "render_pictures.out": {
            "description": "Folder for the pictures, e.g. `out/store`; made if missing. "
            "Default: `<board>-pictures` beside the board."
        },
        "stores": {
            "description": f"Comma list of stores: {', '.join([*load_stores(), *load_groups()])}. "
            "Default: the board's `stores`."
        },
        "formats": {
            "description": "Comma list of `gif`, `mp4`, `mov` (ProRes 4444, to lay over footage)"
            " and `webm` (for a web page), both without background. Default: the preset's formats."
        },
        "every": {
            "description": "Seconds between tiles, e.g. 1; at most 60 tiles "
            "(default: a tile per scene).",
            "minimum": 0.05,
        },
        "draft": {
            "description": "A quick look: half the size, at most 15 frames a second, same layout "
            "and timing (default false)."
        },
        "part": {
            "description": "One part, with all its knobs: "
            f"{', '.join(PARTS)}. Default: every part, in short."
        },
        "as_json": {"description": "JSON with each entry's source, not text (default false)."},
        "create_part.kind": {"description": "What to create.", "enum": list(NEW_KINDS)},
        "create_part.name": {
            "description": "Its name: lower-case letters, digits and `-`, from a letter, "
            "e.g. `acme-night`."
        },
        "root": {"description": "The project folder (default: the server's working directory)."},
        "name": {"description": "The style's name, e.g. `my-channel`: letters, digits, `-`, `_`."},
        "home": {
            "description": "Into the user's home folder, for all their projects, and not into the "
            "project (default false). A cloud session loses its home folder."
        },
        "create_style.extends": {"description": "A saved style that this one is a variation of."},
        "create_style.preset": {
            "description": "The shape of its videos, a preset such as `youtube-shorts`."
        },
        "create_style.blocks": {
            "description": "Only these starter blocks, by name, such as `title-card`; default all."
        },
        "copy_style.update": {"description": "Replace the copy that is there (default false)."},
        "save_block.style": {
            "description": "The style to add it to, e.g. `my-channel`; may be new."
        },
        "save_block.scene": {
            "description": "The scene's number on the `render_sheet` picture, from 0.",
            "minimum": 0,
        },
        "save_block.block": {"description": "The new block's name, e.g. `boxed-note`."},
    }


def _refusal(exc: Exception) -> Refused:
    """The `Refused` behind an error the SDK raised for a tool call."""
    from mcp.server.mcpserver.exceptions import UnexpectedToolError
    from pydantic import ValidationError

    cause = exc.__cause__
    if isinstance(cause, Refused):
        return cause
    if isinstance(cause, ValidationError):  # the call's arguments do not fit the tool
        wrong = [f"`{'.'.join(map(str, e['loc']))}`: {e['msg']}" for e in cause.errors()]
        return Refused("InvalidArgument", "; ".join(wrong))
    if isinstance(exc, UnexpectedToolError):
        return Refused("InternalError", f"{type(cause).__name__}: {cause}")
    return Refused("InvalidArgument", str(exc))


def server(
    tools: "Tools" = TOOLS,
    instructions: str = INSTRUCTIONS,
    arguments: dict[str, dict[str, Any]] | None = None,
    every: bool = False,
) -> "MCPServer":
    """The server of `tools`; `arguments` go before what `_arguments` says of theirs. With
    `every`, or tools of one's own, all are listed; else `MAIN` and `more_tools`, which runs
    the others."""
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations

    from reelspec import __version__

    whole = every or tools is not TOOLS

    class Server(MCPServer):
        async def list_tools(self) -> list[Tool]:
            shown = await self.every_tool()
            return shown if whole else [t for t in shown if t.name in (*MAIN, "more_tools")]

        async def every_tool(self) -> list[Tool]:
            """The tools, their arguments described (pydantic, which could, is an extra)."""
            listed = await super().list_tools()
            known = {**_arguments(), **(arguments or {})}
            for tool in listed:
                for name, schema in tool.input_schema["properties"].items():
                    schema |= known.get(f"{tool.name}.{name}") or known[name]
            return listed

        async def call_tool(self, *args: Any, **kwargs: Any) -> Any:
            """The tool's answer; a failure is an error result in the `REFUSAL` shape."""
            try:
                return await super().call_tool(*args, **kwargs)
            except ToolError as exc:
                text = json.dumps(_refusal(exc).body, indent=2)
                return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)

    mcp = Server(
        "reelspec", title="reelspec", version=__version__, instructions=instructions + REFUSAL
    )
    for fn, title, hints in tools:
        text = inspect.cleandoc(fn.__doc__ or "")
        mcp.add_tool(
            fn, title=title, description=text, annotations=ToolAnnotations.model_validate(hints)
        )
    if tools is TOOLS:
        rest = _more_tools(mcp, tools)
        mcp.add_tool(
            rest,
            title="Use another tool",
            description=inspect.cleandoc(rest.__doc__ or ""),
            annotations=ToolAnnotations.model_validate(_WRITES),
        )
    return mcp


def add_parser(sub: Any) -> None:
    p = sub.add_parser("mcp", help="serve the verbs as MCP tools over stdio (extra: reelspec[mcp])")
    p.add_argument("--all", action="store_true", help="list every tool, not the main ones alone")


def run(args: argparse.Namespace) -> int:
    try:
        mcp = server(every=args.all)
    except ImportError:
        print(INSTALL, file=sys.stderr)
        return 2
    mcp.run("stdio")
    return 0

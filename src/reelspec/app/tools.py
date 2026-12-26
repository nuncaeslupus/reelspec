"""All that the chat's agent can do: find parts, read and change storyboards, and look.

    python -m reelspec.app.tools <project folder> [<the open storyboard>]

is an MCP server over stdio with these tools only. Whatever agent uses it, and whatever the text
of a storyboard tells it, it reads the storyboards inside that folder, changes the open one and
those it creates, which the user sees and can undo, and nothing else. The descriptions are short
on purpose: every message of the chat pays for them.
"""

import contextlib
import json
import mimetypes
import os
import re
import sys
import threading
from pathlib import Path
from typing import Any

import yaml

from reelspec import mcp_server as base
from reelspec.app.edit import EditError, _compose
from reelspec.app.history import write
from reelspec.mcp_server import Refused

ROOT = Path()  # the project folder: `main` sets it
MAY: set[Path] | None = None  # the storyboards that can be changed; None: all of the folder
WHOLE = 12_000  # characters; a longer storyboard is read by scenes
MOST = 2_000_000  # characters of a storyboard the agent may write
HIDDEN = re.compile(r"^\.")
INSTRUCTIONS = "Tools for the storyboards of one project folder. "


def inside(name: str) -> Path:
    """The storyboard `name`, links followed, when it is in the project folder."""
    path = base._board(name)
    try:
        full = (ROOT / path).resolve()
    except (OSError, ValueError, RuntimeError) as exc:
        raise Refused("InvalidArgument", f"{name!r} is not a file name") from exc
    if not full.is_relative_to(ROOT) or full.suffix.lower() not in base.BOARD_SUFFIXES:
        raise Refused("InvalidArgument", f"{name!r} is not a storyboard of the project folder")
    if any(HIDDEN.match(part) for part in full.relative_to(ROOT).parts):
        raise Refused("InvalidArgument", f"{name!r} is in a hidden folder")
    return full


def _text(path: Path) -> str:
    try:
        if not path.is_file():
            raise Refused("UsageError", f"there is no {path.name}")
        return path.read_bytes().decode("utf-8")
    except OSError as exc:
        raise Refused("InvalidArgument", f"it can't be read: {exc.strerror}") from exc
    except UnicodeDecodeError as exc:
        raise Refused("UsageError", f"{path.name} is not UTF-8 text") from exc


def _board_text(path: Path) -> str:
    """The text of a storyboard, broken or not; a file of another kind is not shown."""
    text = _text(path)
    if not re.search(r"^scenes\s*:|[\"']scenes[\"']\s*:", text, re.MULTILINE):
        raise Refused("InvalidArgument", f"{path.name} is not a storyboard: it has no `scenes`")
    return text


def _scenes(text: str) -> list[tuple[int, int]]:
    """Where the text of each scene starts and ends."""
    mark = text.startswith("\ufeff")  # some Windows editors put one first; it is not counted
    try:
        root = _compose(text[mark:], "")
    except (EditError, AssertionError, RecursionError):
        return []
    pairs = root.value if isinstance(root, yaml.MappingNode) else []
    items: Any = next((v.value for k, v in pairs if k.value == "scenes"), [])
    if not isinstance(items, list) or not all(isinstance(i, yaml.Node) for i in items):
        return []
    starts = [text.rfind("\n", 0, i.start_mark.index + mark) + 1 for i in items]
    return [(s, max(s, i.end_mark.index + mark)) for s, i in zip(starts, items, strict=True)]


@base._tool
def read_board(board: str, scene: int | None = None) -> str:
    """Read a storyboard's exact text, or only that of one `scene` (from 0). A long one comes
    without its scenes, listed by number and size: then ask for those you need."""
    text = _board_text(inside(board))
    if scene is None and len(text) <= WHOLE:
        return text
    scenes = _scenes(text)
    if scene is not None:
        if not 0 <= scene < len(scenes):
            raise Refused("InvalidArgument", f"no scene {scene}: there are {len(scenes)}, from 0")
        start, end = scenes[scene]
        return text[start:end]
    if not scenes:
        return text[:WHOLE] + f"\n... (cut: {len(text)} characters)"
    listed = [
        f"# scene {i}, {end - start} characters: {text[start:end].strip()[:70]!r}"
        for i, (start, end) in enumerate(scenes)
    ]
    head, tail = text[: scenes[0][0]], text[scenes[-1][1] :].strip()
    return head[:WHOLE] + "\n".join(listed) + (f"\n{tail[:WHOLE]}" if tail else "")


def _check(path: Path) -> str:
    """What is wrong with the storyboard now, errors first, in few words."""
    from reelspec.cli import check_board
    from reelspec.model import BoardError

    try:
        found = check_board(path, None, {}, "online", None).findings
    except BoardError as exc:
        found = exc.findings
    found = sorted((f for f in found if f.severity != "info"), key=lambda f: f.severity != "error")
    lines = [f"{f.severity} {f.code} {f.pointer}: {base._clip(f.message)}" for f in found[:12]]
    if len(found) > 12:
        lines.append(f"and {len(found) - 12} more")
    return "\n".join(["saved", *(lines or ["no problems found"])])


def _shows(name: str) -> bool:
    """Whether a storyboard of the agent may open this file of the project: pictures, clips and
    fonts, and the project's own parts and strings."""
    path = Path(name)
    kind = mimetypes.guess_type(path.name)[0] or ""
    own = path.parts[0] in ("reelspec", ".reelspec") or "i18n" in path.parts[:-1]
    return (
        own
        or kind.partition("/")[0] in ("image", "video", "audio", "font")
        or path.suffix.lower() in (".woff", ".woff2", ".ttf", ".otf")
        or path.name in ("reelspec.toml", "reelspec.fonts.lock")
        or path.name.endswith(".boxes.json")
    )


_opened = threading.local()


def _note_open(event: str, args: tuple[Any, ...]) -> None:
    names = getattr(_opened, "names", None)
    if event == "open" and names is not None and isinstance(args[0], str | bytes | os.PathLike):
        way, frame = [], sys._getframe(1).f_back
        while frame and frame.f_code is not _reads.__code__:
            if str(frame.f_globals.get("__name__")).startswith("reelspec."):
                way.append(f"{frame.f_code.co_qualname}:{frame.f_lineno}")
            frame = frame.f_back
        names.add((os.fsdecode(args[0]), " ".join(way)))


def _reads(text: str, path: Path) -> set[tuple[str, str]]:
    """The files of the project, other than what `_shows` allows, that drawing this storyboard
    opens, each with the way through the program that opened it: an agent that could add one
    would see its words in the picture of a frame, and a page drawn from a file, or one value of
    it, is not its source. They are those really opened, for a storyboard has many ways to name
    a file."""
    from reelspec import model
    from reelspec.app.live import _strings
    from reelspec.model import BoardError
    from reelspec.resolve import resolve

    if not getattr(_reads, "listens", False):
        sys.addaudithook(_note_open)  # for ever: Python has no way to take one out
        _reads.listens = True  # type: ignore[attr-defined]
    _opened.names = set()
    try:
        out: set[tuple[str, str]] = set()
        with contextlib.suppress(BoardError):
            raw = model.parse_text(text, path.name)
            # another value of a file the user's own storyboard reads is new too
            out = {(s, "") for _, s in _strings(raw) if s.startswith("json:")}
            resolve(raw, path.parent)  # as `_check` does it
        names = _opened.names
    finally:
        _opened.names = None
    for name, way in names:
        full = Path(os.path.realpath(name))
        if full.is_relative_to(ROOT) and not _shows(inner := full.relative_to(ROOT).as_posix()):
            out.add((inner, way))
    return out


def _keep(path: Path, text: str, before: str | None) -> str:
    """Write it, unless it is not a storyboard any more."""
    from reelspec import model
    from reelspec.model import BoardError

    if len(text) > MOST:
        raise Refused("InvalidArgument", "that is too long for a storyboard")

    def broken(source: str) -> list[model.Finding]:
        try:
            data = model.parse_text(source, path.name)
        except BoardError as exc:
            return exc.findings
        return [f for f in model.validate(data) if f.severity == "error"]

    if wrong := broken(text):
        old = {(f.pointer, f.code) for f in broken(before)} if before is not None else set()
        if new := [f for f in wrong if (f.pointer, f.code) not in old]:
            raise BoardError(new)  # nothing was written
    if reads := _reads(text, path) - (_reads(before, path) if before is not None else set()):
        names = ", ".join(sorted({name for name, _ in reads}))
        raise Refused(
            "UsageError",
            f"you can't make a storyboard read {names}: only the user can add "
            "that. Write the value itself, or ask for it; nothing was written",
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    write(path, text.encode("utf-8"))
    return _check(path)


@base._tool
def edit_board(board: str, edits: list[dict[str, str]]) -> str:
    """Change a storyboard by replacing exact pieces of its text; the user sees it at once.

    `edits` is a list of `{"old": ..., "new": ...}`, done in order, all or none. `old` must be in
    the file exactly once: copy it with its indentation and enough around it. Answers with what
    `check` found; fix the errors. An edit that would break the storyboard is refused and writes
    nothing."""
    path = inside(board)
    if MAY is not None and path not in MAY:
        raise Refused(
            "UsageError", f"{board} is not open in the window; the user can open it there"
        )
    before = text = _board_text(path)
    eol = "\r\n" if "\r\n" in text else "\n"
    if not edits:
        raise Refused("InvalidArgument", "`edits` is empty")
    for i, one in enumerate(edits):
        if set(one) != {"old", "new"} or not one["old"]:
            raise Refused("InvalidArgument", f"edit {i} needs `old`, not empty, and `new`")
        old, new = (one[k].replace("\r\n", "\n").replace("\n", eol) for k in ("old", "new"))
        if (count := text.count(old)) != 1:
            why = "is not in the file" if not count else f"is there {count} times: add more around"
            raise Refused("InvalidArgument", f"the `old` of edit {i} {why}; nothing was changed")
        text = text.replace(old, new)
    return _keep(path, text, before)


@base._tool
def create_board(board: str, text: str) -> str:
    """Write a new storyboard, whole, as YAML; it opens in the user's window. The file must not
    exist. Answers with what `check` found, as `edit_board` does."""
    path = inside(board)
    if path.exists():
        raise Refused("UsageError", f"{board} exists: choose another name, or use `edit_board`")
    said = _keep(path, text, None)
    if MAY is not None:
        MAY.add(path)
    return said


@base._tool
def design_guide() -> str:
    """How to make a video look good, with a whole example: read it once in a conversation,
    before you make a new video or a better looking one."""
    return Path(__file__).with_name("design.md").read_text(encoding="utf-8")


def look(board: str, t: float | None = None) -> Any:
    """See the frame at `t` seconds; without `t`, the whole video in one picture, a moment every
    second or so. Pictures cost the user much more than text: look once, at the end, and only
    when the change is about how it looks."""
    path = inside(board)
    _board_text(path)
    if t is not None:
        return base.render_still(str(path), t, None, None, True)
    for every in (1, 3, 10, 60):
        try:
            return base.render_sheet(str(path), None, None, True, every=every)
        except Refused as exc:
            if "a sheet holds" not in str(exc):  # too long for so many moments: fewer, then
                raise
    return base.render_sheet(str(path), None, None, True)  # one for each scene


look.__name__ = "render_still"

ARGUMENTS: dict[str, dict[str, Any]] = {
    "board": {"description": "The storyboard's path in the project folder."},
    "scene": {"description": "Its number, from 0.", "minimum": 0},
    "edits": {"description": "Exact replacements, in order."},
    "text": {"description": "The storyboard."},
    "t": {"description": "Seconds from the start. Without it, all the video.", "minimum": 0},
}
TOOLS: base.Tools = (
    (base.find_parts, "Find the parts for a need", base._READS),
    (base.describe_scene, "Describe one name", base._READS),
    (read_board, "Read a storyboard", base._READS),
    (edit_board, "Change a storyboard", base._CREATES),
    (create_board, "Create a storyboard", base._CREATES),
    (design_guide, "Read how to make it look good", base._READS),
    (look, "See the video", base._CHECKS),
)
NAMES = [fn.__name__ for fn, _, _ in TOOLS]


def main(root: str, *opened: str) -> None:
    global ROOT, MAY
    ROOT, MAY = Path(root).resolve(), {Path(p).resolve() for p in opened}
    base.server(TOOLS, INSTRUCTIONS, ARGUMENTS).run("stdio")


if __name__ == "__main__":
    # the module the tools' functions live in, not `__main__`, so that `ROOT` is one
    from reelspec.app import tools

    try:
        tools.main(*sys.argv[1:])
    except ImportError:
        print(json.dumps({"error": base.INSTALL}), file=sys.stderr)
        sys.exit(2)

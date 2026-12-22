"""`reelspec mcp`: a stdio MCP server whose tools wrap the CLI verbs (R45).

Each tool runs `cli.main` with the verb's arguments and answers with what the verb
prints: its stdout, or its stderr when stdout is empty. The drawing tools answer with the
files written and the findings left, and `render_still` / `render_sheet` add the picture.
A refused call is an error result whose text is always the same JSON, `REFUSAL`. The `mcp`
package is the optional extra `reelspec[mcp]`; the core install does not need it.
"""

import argparse
import base64
import contextlib
import io
import json
import re
import sys
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer
    from mcp.types import CallToolResult

INSTALL = "reelspec: the MCP server needs the extra: pip install 'reelspec[mcp]'"
REFUSAL = (
    "A refused call is an error result with JSON text "
    '`{"ok": false, "error": "BoardError", "message": "...", "findings": [{"pointer": '
    '"/scenes/0/title", "code": "E-SCHEMA", "severity": "error", "message": "..."}]}`: '
    "`error` is BoardError (fix the storyboard), UsageError or InvalidArgument (fix the "
    "call), RenderError or InternalError; `pointer` is a JSON pointer into the storyboard, "
    "empty for the whole call; `findings` is never empty."
)
MAX_FINDINGS = 50  # listed in one refusal; its message says how many were left out
IMAGE_EDGE = 1568  # px, longest side of a picture in a reply; the file keeps its full size
IMAGE_BYTES = 700_000  # a larger PNG goes as JPEG: some clients refuse replies over 1 MB
_LINE = re.compile(r"(error|warning|info) ([A-Z]+-\S+) (\S*): (.*)")  # cli.print_findings
_LOCK = threading.Lock()  # verbs print through sys.stdout/sys.stderr, which are process-wide


class Refused(Exception):
    """A verb said no: `body` is what the caller gets."""

    def __init__(self, error: str, message: str, findings: list[dict[str, Any]] | None = None):
        super().__init__(message)
        if findings:
            message = f"{len(findings)} problem{'s' * (len(findings) > 1)}; see `findings`"
            if (left := len(findings) - MAX_FINDINGS) > 0:
                message += f" (the first {MAX_FINDINGS} are listed, {left} left out)"
        else:
            findings = [{"pointer": "", "code": error, "severity": "error", "message": message}]
        self.body = {
            "ok": False,
            "error": error,
            "message": message,
            "findings": findings[:MAX_FINDINGS],
        }


def _findings(out: str, err: str) -> list[dict[str, Any]]:
    """What a verb found: its `--json` stdout, else the `CODE pointer: message` lines."""
    with contextlib.suppress(ValueError, KeyError, TypeError):
        return list(json.loads(out)["findings"])
    found = [m.groups() for m in map(_LINE.fullmatch, err.splitlines()) if m]
    return [
        {"pointer": "" if at == "/" else at, "code": code, "severity": severity, "message": text}
        for severity, code, at, text in found
    ]


def _run(argv: list[str], ok: tuple[int, ...] = (0,)) -> tuple[str, str]:
    """Run one CLI verb: its stdout and stderr, or `Refused` when it exits outside `ok`."""
    from reelspec.cli import main

    out, err = io.StringIO(), io.StringIO()
    with _LOCK, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:  # argparse rejects a value; its last line says which
            message = (err.getvalue().strip().splitlines() or [f"exit {exc.code}"])[-1]
            raise Refused("InvalidArgument", message.partition("error: ")[2] or message) from exc
    stdout, stderr = out.getvalue(), err.getvalue()
    if code not in ok:
        findings = _findings(stdout, stderr)
        if any(f["severity"] == "error" for f in findings):
            raise Refused("BoardError", stderr, findings)
        message = (stderr.strip() or stdout.strip() or f"exit {code}").removeprefix("reelspec: ")
        raise Refused("UsageError" if code == 2 else "RenderError", message)
    return stdout, stderr


def _cli(argv: list[str], ok: tuple[int, ...] = (0,)) -> str:
    """One CLI verb's printed answer."""
    out, err = _run(argv, ok)
    return out or err


def _draw(argv: list[str]) -> dict[str, Any]:
    """A drawing verb's answer: the files it wrote and the findings that did not stop it."""
    out, err = _run([*argv, "--json"])
    files = [line[6:] for line in err.splitlines() if line.startswith("wrote ")]
    return {"ok": True, "files": files, "findings": _findings(out, "")}


def _picture(path: Path) -> tuple[bytes, str]:
    """The picture for a reply, and its MIME type: at most IMAGE_EDGE px and IMAGE_BYTES."""
    from PIL import Image

    with Image.open(path) as image:
        if max(image.size) <= IMAGE_EDGE and path.stat().st_size <= IMAGE_BYTES:
            return path.read_bytes(), "image/png"
        small = image.convert("RGB")
    small.thumbnail((IMAGE_EDGE, IMAGE_EDGE))
    png, jpeg = io.BytesIO(), io.BytesIO()
    small.save(png, "PNG")
    if png.tell() <= IMAGE_BYTES:
        return png.getvalue(), "image/png"
    small.save(jpeg, "JPEG", quality=85)
    return jpeg.getvalue(), "image/jpeg"


def _draw_picture(argv: list[str], out: str | None) -> "CallToolResult":
    """`_draw` plus the picture itself; without `out` the picture is only in the reply."""
    from mcp.types import CallToolResult, ImageContent, TextContent

    with tempfile.TemporaryDirectory(prefix="reelspec-mcp-") as tmp:
        path = Path(out) if out else Path(tmp) / "picture.png"
        body = _draw([*argv, "-o", str(path)])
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


def _opts(**flags: Any) -> list[str]:
    """Optional CLI flags from tool arguments: a value adds `--name value`, True adds `--name`."""
    argv: list[str] = []
    for name, value in flags.items():
        flag = "--" + name.replace("_", "-")
        if value is True:
            argv.append(flag)
        elif value is not None and value is not False:  # 0 is a value (`t=0`)
            argv += [flag, str(value)]
    return argv


def _vars(variables: dict[str, str] | None) -> list[str]:
    return [a for k, v in (variables or {}).items() for a in ("--var", f"{k}={v}")]


def list_scenes(kind: str = "template") -> str:
    """Registered names of one kind with one docs line each (`reelspec scenes --kind`).

    Kinds: template, element, action, resolver, theme, skin, and the other data kinds."""
    return _cli(["scenes", "--kind", kind])


def describe(name: str) -> str:
    """Fields of any registered name, with defaults, as JSON (`reelspec describe NAME --json`).

    Backgrounds are `bg:<type>`. A name that is both a template and an element (`quote`,
    `stack`, `split`, `diagram`) gives the template and `also: ["element:NAME"]`; pass
    `element:NAME` (or `template:`, `action:`) to pick one. Elements list `place`: the keys
    that lay them out without `at`."""
    return _cli(["describe", name, "--json"])


def get_schema() -> str:
    """The storyboard JSON Schema (`reelspec schema`)."""
    return _cli(["schema"])


def get_example(name: str | None = None) -> str:
    """An example storyboard: a template name, `walkthrough`, or none for the README demo."""
    return _cli(["example", *([name] if name else [])])


def validate_storyboard(
    board: str,
    preset: str | None = None,
    locale: str | None = None,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    """Check a storyboard file: `{"ok": bool, "findings": [...]}` (`reelspec check --json`)."""
    flags = _opts(preset=preset, locale=locale, offline=offline)
    return _cli(["check", board, "--json", *flags, *_vars(vars)], ok=(0, 1))


def render_still(
    board: str,
    t: float,
    out: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> Any:
    """See the frame at time `t` seconds (`reelspec still`): the picture comes in the reply,
    with `files` and `findings` as JSON. Pass `out` (FILE.png) to also write it full size."""
    flags = _opts(t=t, preset=preset, force=force, offline=offline)
    return _draw_picture(["still", board, *flags, *_vars(vars)], out)


def render_sheet(
    board: str,
    out: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> Any:
    """See the contact sheet, one tile per scene (`reelspec sheet`): the picture comes in the
    reply, with `files` and `findings` as JSON. Pass `out` (FILE.png) to also write it."""
    flags = _opts(preset=preset, force=force, offline=offline)
    return _draw_picture(["sheet", board, *flags, *_vars(vars)], out)


def render_video(
    board: str,
    out: str | None = None,
    formats: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Render to `<out>.gif` / `<out>.mp4`; `formats` is a comma list (`reelspec render`).
    Answers with the `files` written and the `findings` left; look with `render_sheet`."""
    flags = _opts(format=formats, preset=preset, force=force, offline=offline)
    return _draw(["render", board, *(["-o", out] if out else []), *flags, *_vars(vars)])


def list_options(part: str | None = None, as_json: bool = False) -> str:
    """The look catalogue: parts, entries, knobs and dials (`reelspec options [PART] [--json]`).

    The whole listing also names what places and fills a board (`board` in JSON): layout
    roots and page slots, containers, relations, media knobs and story elements.
    Show the user these options, and that `scaffold` adds their own."""
    return _cli(["options", *([part] if part else []), *_opts(json=as_json)])


def tune_board(board: str) -> str:
    """A board's look per part, 3 nearest alternatives, top dial moves (`reelspec tune`)."""
    return _cli(["tune", board])


def scaffold(kind: str, name: str, root: str = ".") -> str:
    """Write a commented part skeleton (theme, palette, background, skin, typeset, element,
    action) into the project folder; answers how to use it (`reelspec new KIND NAME`)."""
    return _cli(["new", kind, name, "--root", root])


TOOLS = (
    list_scenes,
    describe,
    get_schema,
    get_example,
    validate_storyboard,
    render_still,
    render_sheet,
    render_video,
    list_options,
    tune_board,
    scaffold,
)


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


def server() -> "MCPServer":
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import CallToolResult, TextContent

    from reelspec import __version__

    class Server(MCPServer):
        async def call_tool(self, *args: Any, **kwargs: Any) -> Any:
            """The tool's answer; a failure is an error result in the `REFUSAL` shape."""
            try:
                return await super().call_tool(*args, **kwargs)
            except ToolError as exc:
                text = json.dumps(_refusal(exc).body, indent=2)
                return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)

    mcp = Server("reelspec", version=__version__, instructions=REFUSAL)
    for fn in TOOLS:
        mcp.add_tool(fn)
    return mcp


def add_parser(sub: Any) -> None:
    sub.add_parser("mcp", help="serve the verbs as MCP tools over stdio (extra: reelspec[mcp])")


def run(args: argparse.Namespace) -> int:
    try:
        mcp = server()
    except ImportError:
        print(INSTALL, file=sys.stderr)
        return 2
    mcp.run("stdio")
    return 0

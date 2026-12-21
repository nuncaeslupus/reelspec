"""`reelspec mcp`: a stdio MCP server whose tools wrap the CLI verbs (R45).

Each tool runs `cli.main` with the verb's arguments and answers with what the verb
prints: its stdout, or its stderr when stdout is empty (`wrote …` lines). An exit code
the verb treats as failure becomes a tool error carrying the verb's message. The `mcp`
package is the optional extra `reelspec[mcp]`; the core install does not need it.
"""

import argparse
import contextlib
import io
import sys
import threading
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

INSTALL = "reelspec: the MCP server needs the extra: pip install 'reelspec[mcp]'"
_LOCK = threading.Lock()  # verbs print through sys.stdout/sys.stderr, which are process-wide


def _cli(argv: list[str], ok: tuple[int, ...] = (0,)) -> str:
    """Run one CLI verb; its printed answer, or a ToolError when it exits outside `ok`."""
    from mcp.server.mcpserver.exceptions import ToolError

    from reelspec.cli import main

    out, err = io.StringIO(), io.StringIO()
    with _LOCK, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:  # argparse rejects a value
            code = exc.code if isinstance(exc.code, int) else 2
    if code not in ok:
        raise ToolError(err.getvalue().strip() or out.getvalue().strip() or f"exit {code}")
    return out.getvalue() or err.getvalue()


def _opts(**flags: Any) -> list[str]:
    """Optional CLI flags from tool arguments: a value adds `--name value`, True adds `--name`."""
    argv: list[str] = []
    for name, value in flags.items():
        flag = "--" + name.replace("_", "-")
        if value is True:
            argv.append(flag)
        elif value not in (None, False):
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
    out: str,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    """PNG of the frame at time `t` seconds (`reelspec still BOARD --t T -o OUT`)."""
    flags = _opts(t=t, preset=preset, force=force, offline=offline)
    return _cli(["still", board, "-o", out, *flags, *_vars(vars)])


def render_sheet(
    board: str,
    out: str,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    """Contact-sheet PNG, one tile per scene (`reelspec sheet BOARD -o OUT`)."""
    flags = _opts(preset=preset, force=force, offline=offline)
    return _cli(["sheet", board, "-o", out, *flags, *_vars(vars)])


def render_video(
    board: str,
    out: str | None = None,
    formats: str | None = None,
    preset: str | None = None,
    force: bool = False,
    vars: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    """Render to `<out>.gif` / `<out>.mp4`; `formats` is a comma list (`reelspec render`)."""
    flags = _opts(format=formats, preset=preset, force=force, offline=offline)
    return _cli(["render", board, *(["-o", out] if out else []), *flags, *_vars(vars)])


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


def server() -> "MCPServer":
    from mcp.server.mcpserver import MCPServer

    from reelspec import __version__

    mcp = MCPServer("reelspec", version=__version__)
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

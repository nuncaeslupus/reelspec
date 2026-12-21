"""`reelspec mcp`: every tool wraps a CLI verb and answers with the same text or JSON."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import anyio
import pytest

pytest.importorskip("mcp")

from mcp.types import TextContent  # noqa: E402

from reelspec import mcp_server  # noqa: E402
from reelspec.cli import main  # noqa: E402

TOOLS = {
    "list_scenes",
    "describe",
    "get_schema",
    "get_example",
    "validate_storyboard",
    "render_still",
    "render_sheet",
    "render_video",
    "list_options",
    "tune_board",
    "scaffold",
}


def _call(tool: str, /, **args: Any) -> str:
    async def go() -> str:
        result = await mcp_server.server().call_tool(tool, args)
        assert not getattr(result, "is_error", False), result
        content = result.content  # type: ignore[union-attr]
        assert isinstance(content[0], TextContent)
        return content[0].text

    return anyio.run(go)


def _cli(argv: list[str], capsys: pytest.CaptureFixture[str]) -> str:
    main(argv)
    return capsys.readouterr().out


def _board(tmp_path: Path, text: str = "hello") -> Path:
    board = {"version": 1, "title": "t", "scenes": [{"title": {"text": text}, "dur": 0.5}]}
    path = tmp_path / "board.json"
    path.write_text(json.dumps(board))
    return path


def test_mcp_lists_the_contract_tools() -> None:
    async def names() -> set[str]:
        return {t.name for t in await mcp_server.server().list_tools()}

    assert anyio.run(names) == TOOLS


def test_mcp_list_options_matches_cli_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert json.loads(_call("list_options", as_json=True)) == json.loads(
        _cli(["options", "--json"], capsys)
    )
    assert _call("list_options", part="palette") == _cli(["options", "palette"], capsys)


def test_mcp_validate_storyboard_returns_findings(tmp_path: Path) -> None:
    bad = json.loads(_call("validate_storyboard", board=str(_board(tmp_path, "{{missing}}"))))
    assert bad["ok"] is False
    assert "E-VAR" in {f["code"] for f in bad["findings"]}
    good = _call("validate_storyboard", board=str(_board(tmp_path)), vars={"missing": "hi"})
    assert json.loads(good)["ok"] is True


def test_mcp_discovery_tools_match_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    board = str(_board(tmp_path))
    pairs = [
        (_call("list_scenes", kind="element"), ["scenes", "--kind", "element"]),
        (_call("describe", name="title"), ["describe", "title", "--json"]),
        (_call("get_schema"), ["schema"]),
        (_call("get_example", name="title"), ["example", "title"]),
        (_call("tune_board", board=board), ["tune", board]),
    ]
    failing = [argv for got, argv in pairs if got != _cli(argv, capsys)]
    print(f"mcp_tools_failing == {len(failing)} (discovery)")
    assert failing == []


def test_mcp_scaffold_writes_part(tmp_path: Path) -> None:
    out = _call("scaffold", kind="palette", name="ours", root=str(tmp_path))
    assert out.startswith("use: ")
    assert list(tmp_path.rglob("ours*"))


def test_mcp_usage_error_is_a_tool_error(tmp_path: Path) -> None:
    async def go() -> Any:
        return await mcp_server.server().call_tool(
            "render_still", {"board": str(tmp_path / "none.json"), "t": 0.1, "out": "x.png"}
        )

    with pytest.raises(Exception, match="none.json"):
        anyio.run(go)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_mcp_render_tools_write_files(tmp_path: Path) -> None:
    board = str(_board(tmp_path))
    calls: dict[str, tuple[dict[str, Any], Path]] = {
        "render_still": ({"t": 0.2, "out": str(tmp_path / "s.png")}, tmp_path / "s.png"),
        "render_sheet": ({"out": str(tmp_path / "sh.png")}, tmp_path / "sh.png"),
        "render_video": ({"out": str(tmp_path / "v"), "formats": "gif"}, tmp_path / "v.gif"),
    }
    failing = []
    for name, (args, path) in calls.items():
        text = _call(name, board=board, **args)
        if not (path.exists() and f"wrote {path}" in text):
            failing.append(name)
    print(f"mcp_tools_failing == {len(failing)} (render)")
    assert failing == []


def test_mcp_stdio_keeps_stdout_for_protocol() -> None:
    """A real client over stdio: the handshake and a tool call survive the verbs' prints."""
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    params = StdioServerParameters(command=sys.executable, args=["-m", "reelspec", "mcp"])

    async def go() -> str:
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("list_scenes", {"kind": "theme"})
            content = result.content[0]
            assert isinstance(content, TextContent)
            return content.text

    out = anyio.run(go)
    expected = subprocess.run(
        [sys.executable, "-m", "reelspec", "scenes", "--kind", "theme"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert out == expected

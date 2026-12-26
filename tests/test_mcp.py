"""`reelspec mcp`: every tool does what a CLI verb does and answers with the same text or JSON."""

import base64
import io
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import anyio
import pytest

pytest.importorskip("mcp")

from mcp.types import CallToolResult, ImageContent, TextContent  # noqa: E402
from PIL import Image  # noqa: E402

from reelspec import mcp_server, runtime  # noqa: E402
from reelspec.cli import main  # noqa: E402
from reelspec.model import Finding  # noqa: E402

TOOLS = {
    "find_parts",
    "list_scenes",
    "describe_scene",
    "get_schema",
    "get_example",
    "validate_storyboard",
    "render_still",
    "render_sheet",
    "render_video",
    "render_pictures",
    "list_options",
    "tune_board",
    "create_part",
    "list_styles",
    "render_style",
    "create_style",
    "copy_style",
    "save_block",
}


def _result(tool: str, /, **args: Any) -> CallToolResult:
    async def go() -> CallToolResult:
        result = await mcp_server.server().call_tool(tool, args)
        assert isinstance(result, CallToolResult)
        return result

    return anyio.run(go)


def _text(result: CallToolResult) -> str:
    assert isinstance(result.content[0], TextContent)
    return result.content[0].text


def _call(tool: str, /, **args: Any) -> str:
    result = _result(tool, **args)
    assert not result.is_error, result
    return _text(result)


def _refused(tool: str, /, **args: Any) -> dict[str, Any]:
    """The body of a refused call, checked for the one shape every refusal has."""
    result = _result(tool, **args)
    assert result.is_error, result
    body: dict[str, Any] = json.loads(_text(result))
    assert set(body) == {"ok", "error", "message", "findings"} and body["ok"] is False
    assert body["findings"] and body["message"]
    assert all({"pointer", "code", "severity", "message"} <= set(f) for f in body["findings"])
    return body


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
        return {t.name for t in await mcp_server.server(every=True).list_tools()}

    assert anyio.run(names) == {*TOOLS, "more_tools"}  # which the introduction names


def test_mcp_shows_the_main_tools_and_the_others_on_demand(tmp_path: Path) -> None:
    listed = anyio.run(mcp_server.server().list_tools)
    main_tools = {"find_parts", "describe_scene", "render_sheet", "render_video"}
    assert {t.name for t in listed} == {*main_tools, "more_tools"}
    size = sum(len(t.model_dump_json(exclude_none=True)) for t in listed)
    print(f"mcp_tools_chars == {size}")
    assert size < 11_000
    others = {line.partition(":")[0] for line in _call("more_tools").splitlines()}
    assert others == TOOLS - main_tools
    told = _call("more_tools", tool="get_example")
    assert "README" in told and '"name"' in told
    assert _call("more_tools", tool="get_example", arguments={"name": "title"}) == _call(
        "get_example", name="title"
    )
    assert _refused("more_tools", tool="nope")["error"] == "InvalidArgument"
    assert _refused("more_tools", arguments={"name": "title"})["error"] == "InvalidArgument"
    assert _refused("more_tools", tool="get_example", arguments={"name": "x"})["findings"]
    path = str(_board(tmp_path, "{{missing}}"))
    checked = _call("more_tools", tool="validate_storyboard", arguments={"board": path})
    assert json.loads(checked)["ok"] is False


def test_mcp_find_names_calls_and_not_commands() -> None:
    told = _call("find_parts", needs=["sales as a donut", "an old man walking", "people"])
    assert "`reelspec " not in told and "`guide:charts`" in told
    assert _call("describe_scene", name="guide:charts").startswith("# Charts")
    assert "reelspec " not in _refused("describe_scene", name="nope")["message"]
    assert "reelspec " not in _call("find_parts", needs=["mars"])
    assert _refused("describe_scene", name="guide:nope")["error"] == "InvalidArgument"


def test_mcp_tools_are_described_for_agents_and_registries() -> None:
    """MCP sites grade each tool: a title, hints, when to use it, and every argument."""
    tools = {t.name: t for t in anyio.run(lambda: mcp_server.server(every=True).list_tools())}
    vague = [
        f"{t.name}.{arg}"
        for t in tools.values()
        for arg, schema in t.input_schema["properties"].items()
        if len(schema.get("description", "")) < 15
    ]
    assert vague == []
    for tool in tools.values():
        assert tool.title and tool.annotations and tool.annotations.read_only_hint is not None
        assert "`" in (tool.description or "") and len(tool.description or "") > 200
    assert "element" in tools["list_scenes"].input_schema["properties"]["kind"]["enum"]
    assert mcp_server.server().instructions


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
        (_call("describe_scene", name="title"), ["describe", "title", "--json"]),
        (_call("get_example", name="title"), ["example", "title"]),
        (_call("tune_board", board=board), ["tune", board]),
    ]
    failing = [argv for got, argv in pairs if got != _cli(argv, capsys)]
    print(f"mcp_tools_failing == {len(failing)} (discovery)")
    assert failing == []


def test_mcp_schema_comes_in_parts(capsys: pytest.CaptureFixture[str]) -> None:
    whole = json.loads(_cli(["schema"], capsys))
    assert json.loads(_call("get_schema", part="all")) == whole
    top = _call("get_schema")
    assert len(top) < 5000 and list(json.loads(top)["$defs"]) == list(whole["$defs"])
    for part, body in whole["$defs"].items():
        text = _call("get_schema", part=part)
        assert json.loads(text) == body and len(text) < 100_000
    assert "scene" in _refused("get_schema", part="nope")["message"]


def test_mcp_values_are_never_read_as_options(tmp_path: Path) -> None:
    board = str(_board(tmp_path))
    calls: list[tuple[str, dict[str, Any]]] = [
        ("describe_scene", {"name": "--help"}),
        ("get_example", {"name": "--help"}),
        ("list_options", {"part": "--help"}),
        ("create_part", {"kind": "palette", "name": "--help", "root": str(tmp_path)}),
        ("tune_board", {"board": "--help.yaml"}),
        ("list_styles", {"name": "--help"}),
        ("create_style", {"name": "--help", "root": str(tmp_path)}),
        ("copy_style", {"name": "--help", "root": str(tmp_path)}),
        ("save_block", {"board": board, "style": "--help", "scene": 0, "block": "a"}),
        ("render_still", {"board": board, "t": 0, "out": "--help"}),
        ("render_video", {"board": board, "out": "--help"}),
        ("render_sheet", {"board": board, "preset": "--help"}),
    ]
    for tool, args in calls:
        body = _refused(tool, **args)
        assert "--help" in json.dumps(body) and "usage" not in json.dumps(body), tool


def test_mcp_does_not_quote_other_files_or_huge_values(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("token: hunter2 [")
    for tool in ("validate_storyboard", "tune_board"):
        body = _refused(tool, board=str(secret))
        assert body["error"] == "InvalidArgument" and "hunter2" not in json.dumps(body)
    huge = "x" * 300_000
    assert len(json.dumps(_refused("describe_scene", name=huge))) < 5000
    path = tmp_path / "huge.yaml"
    path.write_text(f"scenes: {huge}\n")
    assert len(_call("validate_storyboard", board=str(path))) < 5000


def test_mcp_create_part_writes_part(tmp_path: Path) -> None:
    out = _call("create_part", kind="palette", name="ours", root=str(tmp_path))
    assert out.startswith("use: ")
    assert list(tmp_path.rglob("ours*"))


def test_mcp_usage_error_is_a_structured_refusal(tmp_path: Path) -> None:
    body = _refused("render_still", board=str(tmp_path / "none.json"), t=0.1)
    assert body["error"] == "UsageError" and "none.json" in body["message"]
    late = _refused("render_still", board=str(_board(tmp_path)), t=99)
    assert late["error"] == "UsageError" and "outside the board" in late["message"]
    assert _refused("describe_scene", name="nope")["error"] == "UsageError"


def test_mcp_refused_render_locates_each_finding(tmp_path: Path) -> None:
    board = str(_board(tmp_path, "{{missing}}"))
    checked = json.loads(_call("validate_storyboard", board=board))["findings"]
    calls: dict[str, dict[str, Any]] = {"render_still": {"t": 0}, "render_sheet": {}}
    for tool, args in {**calls, "render_video": {"out": str(tmp_path / "v")}}.items():
        body = _refused(tool, board=board, **args)
        assert body["error"] == "BoardError"
        found = {(f["code"], f["pointer"]) for f in body["findings"]}
        assert ("E-VAR", "/scenes/0/title/text") in found
        assert found <= {(f["code"], f["pointer"]) for f in checked}


def test_mcp_text_only_verb_refusal_is_located(tmp_path: Path) -> None:
    path = tmp_path / "board.yaml"
    path.write_text("scenes: [")
    body = _refused("tune_board", board=str(path))
    assert body["error"] == "BoardError"
    assert body["findings"][0]["code"].startswith("E-")


def test_mcp_wrong_arguments_and_crashes_keep_the_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    board = str(_board(tmp_path))
    assert "`t`" in _refused("render_still", board=board)["message"]
    assert _refused("list_scenes", kind="nope")["error"] == "InvalidArgument"
    assert _refused("no_such_tool")["error"] == "InvalidArgument"

    def crash() -> dict[str, Any]:
        raise RuntimeError("boom")

    monkeypatch.setattr("reelspec.templates.build_schema", crash)
    body = _refused("get_schema")
    assert body["error"] == "InternalError" and body["message"] == "RuntimeError: boom"


def test_mcp_refusal_caps_its_findings() -> None:
    finding = {"pointer": "", "code": "E-X", "severity": "error", "message": "m"}
    warning = {**finding, "severity": "warning"}
    body: dict[str, Any] = mcp_server.Refused("BoardError", "", [warning] * 60 + [finding]).body
    assert len(body["findings"]) == mcp_server.MAX_FINDINGS
    assert body["findings"][0] == finding  # an error is never the one left out
    assert "61 problems" in body["message"] and "11 left out" in body["message"]


def test_mcp_missing_browser_says_how_to_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "none"))
    monkeypatch.setattr(runtime, "_installed_chromium", lambda: None)
    monkeypatch.setattr(runtime, "CHANNELS", ())
    body = _refused("render_still", board=str(_board(tmp_path)), t=0)
    assert body["error"] == "UsageError" and "reelspec setup" in body["message"]


def test_mcp_server_draws_once_the_browser_is_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed browser start leaves nothing behind that breaks the next call."""
    board = str(_board(tmp_path))

    def missing(*_: object, **__: object) -> Any:
        raise runtime.BrowserMissing

    async def go() -> CallToolResult:
        server = mcp_server.server()
        with monkeypatch.context() as patch:
            patch.setattr(runtime, "launch", missing)
            for _ in range(2):
                result = await server.call_tool("render_still", {"board": board, "t": 0})
                assert isinstance(result, CallToolResult)
                assert "reelspec setup" in _text(result)
        result = await server.call_tool("render_still", {"board": board, "t": 0})
        assert isinstance(result, CallToolResult)
        return result

    assert not anyio.run(go).is_error


def _image(result: CallToolResult) -> Image.Image:
    block = result.content[1]
    assert isinstance(block, ImageContent)
    image = Image.open(io.BytesIO(base64.b64decode(block.data)))
    assert image.get_format_mimetype() == block.mime_type
    return image


def test_mcp_still_and_sheet_come_back_in_the_reply(tmp_path: Path) -> None:
    board = str(_board(tmp_path))
    before = set(tmp_path.iterdir())
    still = _result("render_still", board=board, t=0.2)
    assert _image(still).size == (1280, 720)
    assert json.loads(_text(still))["files"] == []
    assert _image(_result("render_sheet", board=board)).width > 0
    assert set(tmp_path.iterdir()) == before


def test_mcp_large_picture_is_shrunk_for_the_reply(tmp_path: Path) -> None:
    path = tmp_path / "noise.png"
    Image.effect_noise((3000, 1500), 30).save(path)
    data, mime = mcp_server._picture(path)
    assert mime == "image/jpeg"
    assert max(Image.open(io.BytesIO(data)).size) == mcp_server.IMAGE_EDGE
    Image.merge("RGB", [Image.effect_noise((3000, 1500), 200) for _ in "rgb"]).save(path)
    data, mime = mcp_server._picture(path)
    assert mime == "image/jpeg" and len(data) <= mcp_server.IMAGE_BYTES


def test_registry_manifest_matches_the_package() -> None:
    """The MCP registry checks server.json against PyPI: name in the README, same version."""
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "server.json").read_text())
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    (package,) = manifest["packages"]
    assert manifest["version"] == package["version"] == project["version"]
    assert package["identifier"] == project["name"]
    assert len(manifest["description"]) <= 100
    # A client runs `uvx <runtimeArguments> reelspec@<version> mcp`; uvx refuses `--from` there.
    assert [(a["name"], a["value"]) for a in package["runtimeArguments"]] == [
        ("--with", *project["optional-dependencies"]["mcp"])
    ]
    assert f"<!-- mcp-name: {manifest['name']} -->" in (root / "README.md").read_text()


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
        answer = json.loads(_call(name, board=board, **args))
        if not (path.exists() and answer["ok"] and answer["files"] == [str(path)]):
            failing.append(name)
    print(f"mcp_tools_failing == {len(failing)} (render)")
    assert failing == []


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_mcp_names_the_files_of_a_second_render(tmp_path: Path) -> None:
    """Kept frames are told on the command line, never inside a file's name."""
    args = {"board": str(_board(tmp_path)), "out": str(tmp_path / "v"), "formats": "gif"}
    answers = [json.loads(_call("render_video", **args)) for _ in range(2)]
    assert [a["files"] for a in answers] == [[str(tmp_path / "v.gif")]] * 2


def test_mcp_tools_do_not_run_the_command_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: Any, **__: Any) -> None:
        raise AssertionError("a tool ran the command line or printed findings")

    monkeypatch.setattr("reelspec.cli.main", refuse)
    monkeypatch.setattr("reelspec.cli.print_findings", refuse)
    board = str(_board(tmp_path))
    calls: dict[str, dict[str, Any]] = {
        "list_scenes": {},
        "describe_scene": {"name": "title"},
        "get_example": {},
        "list_options": {},
        "tune_board": {"board": board},
        "validate_storyboard": {"board": board},
        "render_still": {"board": board, "t": 0},
        "create_part": {"kind": "palette", "name": "ours", "root": str(tmp_path)},
        "list_styles": {"root": str(tmp_path)},
    }
    for tool, args in calls.items():
        _call(tool, **args)


def test_mcp_create_style_takes_a_comma_list_of_blocks(tmp_path: Path) -> None:
    root = str(tmp_path)
    _call("create_style", name="a", root=root, blocks=["title-card, sign-off", " big-word"])
    shown = _call("list_styles", name="a", root=root)
    assert all(b in shown for b in ("title-card", "sign-off", "big-word"))
    assert "boxed-note" not in shown


def test_mcp_refusal_says_that_a_plugin_did_not_load(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = Finding("", "E-PLUGIN", "error", "plugin bad: boom")
    monkeypatch.setattr("reelspec.plugins.load", lambda base: [broken])
    for tool, args in (("describe_scene", {"name": "nope"}), ("list_styles", {"name": "nope"})):
        body = _refused(tool, **args)
        assert "nope" in body["message"] and "plugin bad: boom" in body["message"]
    assert "plugin bad" not in _refused("get_example", name="nope")["message"]


def test_mcp_drops_what_the_code_of_a_tool_prints(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A plugin may print; on the server's stdout that would break the protocol."""

    def noisy(base: Path) -> list[Any]:
        print("noise")
        return []

    monkeypatch.setattr("reelspec.plugins.load", noisy)
    assert "noise" not in _call("list_scenes")
    assert capsys.readouterr().out == ""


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


def test_render_pictures_writes_the_listing_and_a_sheet(tmp_path: Path) -> None:
    board = tmp_path / "board.yaml"
    board.write_text("version: 1\ntitle: t\nscenes:\n  - promo: {text: Tabkeeper}\n")
    out = tmp_path / "out"
    body = json.loads(_call("render_pictures", board=str(board), stores="github", out=str(out)))
    assert body["ok"] and (out / "github" / "social.png").exists() and (out / "sheet.png").exists()
    _refused("render_pictures", board=str(board), stores="nowhere", out=str(out))


def test_mcp_keeps_a_style(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    here = {"root": str(tmp_path / "p")}
    assert "no styles yet" in _call("list_styles", **here)
    assert "kit: mine" in _call("create_style", name="mine", home=True, **here)
    assert "exists" in _refused("create_style", name="mine", home=True, **here)["message"]
    assert "needs a name" in _refused("create_style", name="none", blocks=[], **here)["message"]
    assert "mine (home)" in _call("list_styles", **here)
    assert "boxed-note" in _call("list_styles", name="mine", **here)
    assert "add: mine" in _call("copy_style", name="mine", **here)
    assert "already the same" in _call("copy_style", name="mine", update=True, **here)
    say = {"elements": [{"type": "text", "text": "Hi", "at": [80, 80]}]}
    plain = tmp_path / "p" / "reelspec" / "kits" / "plain" / "kit.yaml"
    plain.parent.mkdir()
    plain.write_text(json.dumps({"blocks": {"say": say}}))  # no font to download
    picture = _result("render_style", name="plain", offline=True, **here)
    assert [part.type for part in picture.content] == ["text", "image"], picture
    canvas = {"elements": [{"id": "t", "type": "text", "text": "Hi", "at": [80, 80]}]}
    board = tmp_path / "p" / "b.yaml"
    board.write_text(json.dumps({"version": 1, "title": "t", "scenes": [{"canvas": canvas}]}))
    assert "kit: mine" in _call("save_block", board=str(board), style="mine", scene=0, block="hi")
    assert "hi:" in _call("list_styles", name="mine", **here).replace("hi\n", "hi:\n")

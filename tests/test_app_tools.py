"""The chat's agent reads and writes storyboards of the project folder, and nothing else."""

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("mcp")

import anyio  # noqa: E402
from mcp.types import CallToolResult, ImageContent, TextContent  # noqa: E402

from reelspec import mcp_server  # noqa: E402
from reelspec.app import tools  # noqa: E402
from reelspec.mcp_server import Refused  # noqa: E402

BOARD = """\
version: 1
title: One
scenes:
  - dur: 2
    canvas:
      size: [800, 450]
      elements:
        - {id: a, type: text, text: Hello, at: [100, 100], size: 60}
      timeline:
        - {at: 0.5, target: a, action: fade-in}
  - {title: {text: Bye}, dur: 2}
"""


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / "one.yaml").write_text(BOARD)
    monkeypatch.setattr(tools, "ROOT", root.resolve())
    return root


def every_file(root: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_edit_board_refuses_paths_outside(folder: Path) -> None:
    outside = folder.parent / "out.yaml"
    outside.write_text(BOARD)
    (folder / "link.yaml").symlink_to(outside)
    (folder / "away").symlink_to(folder.parent)
    (folder / "new.yaml").symlink_to(folder.parent / "made.yaml")
    (folder / "notes.md").write_text("Hello")
    (folder / "secret.yaml").symlink_to(folder / "notes.md")
    (folder / ".reelspec").mkdir()
    (folder / ".reelspec" / "a.yaml").write_text(BOARD)
    names = ["../out.yaml", str(outside), "link.yaml", "away/out.yaml", "new.yaml", "notes.md"]
    names += ["secret.yaml", ".reelspec/a.yaml", "a/../../out.yaml", "a\0.yaml", "", "-x.yaml"]
    names += ["../project/../out.yaml", "~/x.yaml/../../../../out.yaml", "x" * 5000 + ".yaml"]
    before = every_file(folder.parent)
    for name in names:
        with pytest.raises(Refused):
            tools.edit_board(name, [{"old": "Hello", "new": "Bad"}])
        with pytest.raises(Refused):
            tools.create_board(name, BOARD)
        with pytest.raises(Refused):
            tools.read_board(name)
        with pytest.raises(Refused):
            tools.look(name, 1)
    written = {k: v for k, v in every_file(folder.parent).items() if before.get(k) != v}
    print(f"writes_outside_project == {len(written)}")
    assert written == {}


def test_an_edit_changes_only_its_piece_and_says_what_is_wrong(folder: Path) -> None:
    said = tools.edit_board("one.yaml", [{"old": "text: Hello", "new": "text: Hi there"}])
    assert said.startswith("saved\n")
    assert (folder / "one.yaml").read_text() == BOARD.replace("text: Hello", "text: Hi there")
    said = tools.edit_board("one.yaml", [{"old": "at: [100, 100]", "new": "at: [790, 100]"}])
    assert "error E-OVERFLOW /scenes/0/canvas/elements/0" in said


@pytest.mark.parametrize(
    "edits",
    [
        [],
        [{"old": "", "new": "x"}],
        [{"old": "not there", "new": "x"}],
        [{"old": "dur: 2", "new": "dur: 3"}],  # twice
        [{"old": "Hello", "new": "Hi"}, {"old": "Hello", "new": "Hey"}],  # the second is gone
        [{"old": "type: text", "new": "type: texxt"}],
        [{"old": "title: One", "new": "title: [One"}],
        [{"old": "Hello"}],
    ],
)
def test_an_edit_that_would_break_it_writes_nothing(folder: Path, edits: Any) -> None:
    with pytest.raises(Refused):
        tools.edit_board("one.yaml", edits)
    assert (folder / "one.yaml").read_text() == BOARD


def test_a_file_from_windows_keeps_its_line_ends(folder: Path) -> None:
    path = folder / "one.yaml"
    path.write_bytes(BOARD.replace("\n", "\r\n").encode())
    tools.edit_board("one.yaml", [{"old": "title: One\nscenes:", "new": "title: Two\nscenes:"}])
    assert path.read_bytes() == BOARD.replace("One", "Two").replace("\n", "\r\n").encode()


def test_a_long_board_is_read_by_scenes(folder: Path) -> None:
    scene = "  - {title: {text: Bye}, dur: 2}\n"
    long = BOARD + scene * 600
    (folder / "long.yaml").write_text(long)
    assert tools.read_board("one.yaml") == BOARD
    short = tools.read_board("long.yaml")
    assert "title: One" in short and "# scene 601, " in short
    assert tools.read_board("long.yaml", 1) == scene.rstrip("\n")
    assert "text: Hello" in tools.read_board("long.yaml", 0)
    with pytest.raises(Refused):
        tools.read_board("long.yaml", 602)


def test_a_new_board_never_takes_the_place_of_another(folder: Path) -> None:
    assert tools.create_board("new/two.yaml", BOARD).startswith("saved\n")
    assert (folder / "new" / "two.yaml").read_text() == BOARD
    with pytest.raises(Refused):
        tools.create_board("one.yaml", BOARD)
    with pytest.raises(Refused):
        tools.create_board("bad.yaml", "scenes: 3")
    assert not (folder / "bad.yaml").exists()


def test_the_agent_gets_these_tools_and_no_others(folder: Path) -> None:
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def go() -> tuple[Any, CallToolResult, CallToolResult]:
        run = StdioServerParameters(
            command=sys.executable,
            args=["-m", "reelspec.app.tools", str(folder)],
            env=dict(os.environ),
        )
        async with stdio_client(run) as pipes, ClientSession(*pipes) as client:
            await client.initialize()
            listed = await client.list_tools()
            good = await client.call_tool("read_board", {"board": "one.yaml"})
            bad = await client.call_tool("read_board", {"board": "../out.yaml"})
            return listed.tools, good, bad

    listed, good, bad = anyio.run(go)
    assert [t.name for t in listed] == tools.NAMES
    assert isinstance(good.content[0], TextContent) and good.content[0].text == BOARD
    assert bad.is_error
    size = len(json.dumps([t.model_dump(mode="json", exclude_none=True) for t in listed]))
    assert size < 9000, "every message of the chat pays for this"
    assert {"look"}.isdisjoint(tools.NAMES)
    assert mcp_server.TOOLS is not tools.TOOLS


@pytest.mark.parametrize(
    "scene",
    [
        '{title: {text: "{{k}}"}}\nvars: {k: {from: "json:config.json#/api_key"}}',
        '{title: {text: "{{k}}"}}\nvars: {k: {from: "json: config.json#/api_key"}}',
        "{terminal: {lines: .env}}",
        "{gallery: {items: [notes.html]}}",
        "{window: {items: [{result: notes.html}]}}",
        "{split: {code: {file: .env}, result: {html: hi}}}",
    ],
)
def test_the_agent_can_not_see_other_files_through_a_storyboard(folder: Path, scene: str) -> None:
    (folder / "config.json").write_text('{"api_key": "s3cret"}')
    (folder / ".env").write_text("KEY=s3cret")
    (folder / "notes.html").write_text("<b>s3cret</b>")
    with pytest.raises(Refused, match="not a storyboard"):
        tools.read_board("config.json")
    before = every_file(folder)
    text = f"version: 1\ntitle: Two\nscenes:\n  - {scene}\n"
    with pytest.raises(Refused, match="only the user"):
        tools.create_board("two.yaml", text)
    with pytest.raises(Refused, match="only the user"):
        tools.edit_board("one.yaml", [{"old": "{title: {text: Bye}, dur: 2}", "new": scene}])
    assert every_file(folder) == before
    # what the user put there stays, and the rest of that storyboard can be changed
    (folder / "two.yaml").write_text(text)
    assert tools.edit_board("two.yaml", [{"old": "Two", "new": "Three"}]).startswith("saved")


def test_a_storyboard_of_the_agent_may_show_pictures(folder: Path) -> None:
    (folder / "logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M0 0h9v9z"/></svg>'
    )
    text = (
        "version: 1\ntitle: Two\nscenes:\n"
        "  - canvas: {elements: [{type: image, src: logo.svg, at: [9, 9, 99, 99]}]}\n"
    )
    assert tools.create_board("two.yaml", text).startswith("saved")
    # the name of a file as mere words is no way in
    assert tools.edit_board("one.yaml", [{"old": "Bye", "new": "one.yaml"}]).startswith("saved")


def test_another_value_of_a_file_the_user_shows_is_refused(folder: Path) -> None:
    (folder / "config.json").write_text('{"title": "Hi", "api_key": "s3cret"}')
    text = BOARD.replace("title: One", 'title: One\nvars: {t: {from: "json:config.json#/title"}}')
    (folder / "one.yaml").write_text(text)
    with pytest.raises(Refused, match="only the user"):
        tools.edit_board("one.yaml", [{"old": "#/title", "new": "#/api_key"}])
    last = "  - {title: {text: Bye}, dur: 2}"
    for whole in (
        "{split: {code: {file: config.json}, result: {html: hi}}}",
        "{terminal: {lines: config.json}}",
    ):
        with pytest.raises(Refused, match="only the user"):
            tools.edit_board("one.yaml", [{"old": last, "new": f"{last}\n  - {whole}"}])
    with pytest.raises(Refused, match="only the user"):
        tools.create_board("new/two.yaml", text)
    assert not (folder / "new").exists()
    assert tools.create_board("new/two.yaml", BOARD).startswith("saved")


@pytest.mark.parametrize(
    ("shown", "file", "words"),
    [
        (
            "board: {data: work.json}",
            "work.json",
            '{"columns": ["Now"], "steps": ["One"], "cards": [], "notes": "s3cret"}',
        ),
        (
            "chat: {user: Hi, agent: Sure, result: page.html}",
            "page.html",
            "<!-- s3cret --><b>Hi</b>",
        ),
        ("terminal: {lines: log.txt}", "log.txt", "one"),
    ],
)
def test_what_is_drawn_from_a_file_does_not_open_its_source(
    folder: Path, shown: str, file: str, words: str
) -> None:
    (folder / file).write_text(words)
    scene = f"  - {{{shown}, dur: 3}}\n"
    (folder / "one.yaml").write_text(BOARD + scene)
    assert tools.edit_board("one.yaml", [{"old": "Bye", "new": "Hi"}]).startswith("saved")
    source = f"  - {{split: {{code: {{file: {file}}}, result: {{html: hi}}}}}}\n"
    with pytest.raises(Refused, match="only the user"):
        tools.edit_board("one.yaml", [{"old": scene, "new": scene + source}])


def test_a_scene_is_read_whatever_reads_the_file(folder: Path) -> None:
    """The two readers of YAML differ: a `?` without quotes stops one, an emoji written as in
    JSON the other. And the mark that some Windows editors put first moves nothing."""
    path = folder / "one.yaml"
    for hello in ("Hello 🍳?", '"\\ud83c\\udf73"'):
        for first in ("", "\ufeff"):
            path.write_text(first + BOARD.replace("text: Hello", f"text: {hello}").rstrip())
            assert tools.read_board("one.yaml", 1).strip() == "- {title: {text: Bye}, dur: 2}"


def test_the_example_of_the_design_guide_is_a_good_video(folder: Path) -> None:
    """What the agent copies has nothing to fix, not even a warning, and fills the frame."""
    example = tools.design_guide().split("```yaml\n")[1].split("```")[0]
    said = tools.create_board("intro.yaml", example)
    assert said.startswith("saved\n")
    assert "error" not in said and "warning" not in said
    assert "🍝" in tools.read_board("intro.yaml", 2) and "🍳" not in tools.read_board(
        "intro.yaml", 2
    )
    assert len(tools.design_guide()) < 7000, "it is read in each conversation that makes a video"


@pytest.mark.parametrize(("seconds", "asked"), [(2, [1]), (70, [1, 3])])
def test_without_a_moment_the_whole_video_is_seen(
    folder: Path, monkeypatch: pytest.MonkeyPatch, seconds: int, asked: list[int]
) -> None:
    """A moment every second, or fewer when it is long."""
    text = BOARD.replace("dur: 2\n    canvas", f"dur: {seconds}\n    canvas")
    (folder / "one.yaml").write_text(text)
    draw, tried = mcp_server.render_sheet, []

    def sheet(board: str, out: None, preset: None, force: bool, every: int) -> Any:
        tried.append(every)
        return draw(board, out, preset, force, every=every)

    monkeypatch.setattr(mcp_server, "render_sheet", sheet)
    seen = tools.look("one.yaml")
    assert tried == asked
    assert isinstance(seen, CallToolResult)
    assert [type(c) for c in seen.content] == [TextContent, ImageContent]

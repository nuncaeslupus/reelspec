"""What Claude Code prints becomes the chat's events. `data/claude/` holds what version 2.1.358
printed: an answer that edits (from a pretend model), signed out, a wrong key and a limit."""

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from reelspec.app import claude, tools
from reelspec.app.chat import INSTRUCTIONS

DATA = Path(__file__).parent / "data" / "claude"
Json = dict[str, Any]


def heard(name: str) -> tuple[list[Json], Json | None]:
    news: list[Json] = []
    events = claude.Events(news.append)
    for line in (DATA / f"{name}.jsonl").read_text().splitlines():
        events.read(line)
    return news, events.last


def test_recorded_answers_become_events() -> None:
    news, last = heard("edit")
    words = "".join(e["text"] for e in news if e["type"] == "text")
    assert words == "I make the title red.\n\nDone: the title says Goodbye."
    assert [e["what"] for e in news if e["type"] == "working"] == ["edit_board", "thinking"]
    assert [e for e in news if e["type"] == "changed"] == [
        {"type": "changed", "path": "one.yaml", "new": False}
    ]
    assert last and last["type"] == "done" and last["session"]


@pytest.mark.parametrize(
    ("name", "why", "words"),
    [
        ("signed-out", "authentication_failed", "not signed in"),
        ("bad-key", "authentication_failed", "not signed in"),
        ("limit", "rate_limit", "plan allows"),
    ],
)
def test_what_went_wrong_is_said_in_plain_words(name: str, why: str, words: str) -> None:
    news, last = heard(name)
    assert last and (last["type"], last["why"]) == ("failed", why)
    assert words in last["text"] and "API" not in last["text"]
    assert news == []


def test_the_time_a_limit_ends_is_told() -> None:
    events = claude.Events(lambda _: None)
    events.read(json.dumps({"type": "result", "is_error": True, "api_error_status": 429}
                           | {"result": "You've hit your limit · resets 3pm"}))  # fmt: skip
    assert events.last and "resets 3pm" in events.last["text"]


def test_lines_of_another_version_are_passed_over() -> None:
    news: list[Json] = []
    events = claude.Events(news.append)
    odd: list[Any] = ["", "[1]", "nonsense", '{"type": "new"}', '{"type": "assistant"}']
    odd += ['{"type": "stream_event", "event": {"type": "content_block_start"}}', '"a"', "null"]
    odd += ['{"type": "user", "message": {"content": "a text"}}', '{"type": "stream_event"}']
    odd += ['{"type": "user", "message": {"content": [{"type": "tool_result"}]}}']
    for line in odd:
        events.read(line)
    assert (news, events.last) == ([], None)


def test_an_agent_that_goes_round_in_circles_is_stopped() -> None:
    events = claude.Events(lambda _: None)
    block = {"type": "tool_use", "name": "mcp__reelspec__read_board"}
    line = json.dumps(
        {"type": "stream_event", "event": {"type": "content_block_start", "content_block": block}}
    )
    for _ in range(claude.MOST):
        events.read(line)
    assert events.last is None
    events.read(line)
    assert events.last and events.last["why"] == "circles"


PROGRAM = """\
#!{python}
import json, os, sys, time
from pathlib import Path
Path("{log}").write_text(json.dumps({{"args": sys.argv[1:], "said": sys.stdin.read()}}))
mode = "{mode}"
if mode == "crash":
    sys.exit("error: unknown option --tools")
if mode == "slow":
    time.sleep(60)
print(Path("{data}").read_text(), flush=True)
if mode == "lingers":
    time.sleep(60)
"""


def pretend(folder: Path, mode: str = "", data: str = "edit") -> tuple[str, Path]:
    log, path = folder / "log.json", folder / "claude"
    text = PROGRAM.format(python=sys.executable, log=log, mode=mode, data=DATA / f"{data}.jsonl")
    path.write_text(text)
    path.chmod(0o755)
    return str(path), log


def ask(folder: Path, **more: Any) -> tuple[claude.Answer, list[Json], threading.Event]:
    news: list[Json] = []
    over = threading.Event()

    def hear(event: Json) -> None:
        news.append(event)
        if event["type"] in ("done", "failed"):
            over.set()

    keep = folder / "keep"
    keep.mkdir(exist_ok=True)
    board = folder / "one.yaml"
    answer = claude.Answer(hear, folder, board, keep, INSTRUCTIONS, **more)
    answer.start("[note]\nMake it red")
    return answer, news, over


posix = pytest.mark.skipif(os.name == "nt", reason="the pretend program is a script")


@posix
def test_the_agent_starts_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    program, log = pretend(tmp_path)
    monkeypatch.setattr(claude, "program", lambda: program)
    _, news, over = ask(tmp_path, session="abc", model="--dangerously-skip-permissions")
    assert over.wait(20) and news[-1]["type"] == "done"
    ran = json.loads(log.read_text())
    args = ran["args"]
    after = {a: args[i + 1] for i, a in enumerate(args[:-1])}
    assert (after["--tools"], after["--setting-sources"]) == ("", "")
    assert after["--allowedTools"] == "mcp__reelspec"
    assert after["--permission-mode"] == "default" and "--strict-mcp-config" in args
    assert not any("dangerously" in a for a in args)
    assert (after["--model"], after["--resume"]) == ("sonnet", "abc")
    server = json.loads(Path(after["--mcp-config"]).read_text())["mcpServers"]
    assert list(server) == ["reelspec"]
    assert server["reelspec"]["args"][-2:] == [str(tmp_path), str(tmp_path / "one.yaml")]
    assert ran["said"] == "[note]\nMake it red"  # and never in the list of programs that run


@posix
@pytest.mark.parametrize("mode", ["crash", "lingers"])
def test_an_answer_always_ends(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    program, _ = pretend(tmp_path, mode)
    monkeypatch.setattr(claude, "program", lambda: program)
    _, news, over = ask(tmp_path)
    assert over.wait(20)
    if mode == "crash":
        assert "unknown option" in news[-1]["text"]
    else:
        assert news[-1]["type"] == "done"


@posix
def test_stop_ends_it_at_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    program, log = pretend(tmp_path, "slow")
    monkeypatch.setattr(claude, "program", lambda: program)
    answer, news, over = ask(tmp_path)
    end = time.monotonic() + 10
    while not log.exists() and time.monotonic() < end:
        time.sleep(0.02)
    start = time.monotonic()
    answer.stop()
    assert over.is_set() and time.monotonic() - start < 3
    assert (news[-1]["type"], news[-1]["why"]) == ("failed", "stopped")


def test_without_claude_code_it_says_how_to_get_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claude, "program", lambda: None)
    assert claude.about()["link"].startswith("https://")
    _, news, over = ask(tmp_path)
    assert over.wait(10) and news[-1]["why"] == "missing" and news[-1]["link"]


def test_what_every_message_costs() -> None:
    """All that goes with each message: the instructions and the tools."""
    pytest.importorskip("mcp")
    import anyio

    from reelspec import mcp_server

    listed = anyio.run(
        mcp_server.server(tools.TOOLS, tools.INSTRUCTIONS, tools.ARGUMENTS).list_tools
    )
    sent = INSTRUCTIONS + json.dumps([t.model_dump(exclude_none=True) for t in listed])
    tokens = len(sent) // 3 + 600  # 3 characters a token is on the safe side; 600: its own
    print(f"fixed_tokens_per_message == {tokens}")
    assert tokens <= 10_000

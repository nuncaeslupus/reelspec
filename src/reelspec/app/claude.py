"""The chat's agent: the Claude Code installed on this computer, as it is, with its own sign-in.

One answer is one run of `claude -p`. It gets none of its own tools, none of the user's or the
project's settings, and only the tools of `tools.py`, so all it can do is read and change
storyboards of the project folder. The app never sees a password or a key.

What it prints becomes the events of `chat.py`. To connect another agent, write another file like
this one: `about()` and `Answer`.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable
from contextlib import suppress
from importlib.util import find_spec
from pathlib import Path
from typing import Any

from reelspec.app.export import end

NAME = "Claude Code"
SERVER = "reelspec"
MODELS = [
    {"id": "sonnet", "name": "Sonnet"},
    {"id": "haiku", "name": "Haiku, quicker"},
    {"id": "opus", "name": "Opus, for hard things"},
]
MOST = 40  # tools used in one answer: an agent that goes round in circles spends the plan
GET_IT = "https://code.claude.com/docs/en/setup"
SAYS = {
    "missing": f"The chat works with {NAME}, which is not on this computer. Install it, sign in "
    "with your own Claude account, and write here again. Everything else works without it.",
    "extra": "The chat needs one more piece. Close reelspec, run: pip install 'reelspec[app]' "
    "and open it again.",
    "authentication_failed": f"{NAME} is not signed in. Open a terminal, run: claude and sign "
    "in with your account. Then write here again.",
    "billing_error": "Your Claude account has a payment problem. Its page says what to do.",
    "rate_limit": "You have used all that your Claude plan allows for now. ",
    "overloaded": "Claude is very busy now. Try again in a moment.",
    "tools": f"{NAME} could not reach the storyboard. Close reelspec and open it again.",
    "start": f"{NAME} did not start: ",
    "circles": "It was going round in circles, so it was stopped. Try saying it another way.",
    "none": f"{NAME} ended without an answer. Try again.",
}
Json = dict[str, Any]


def program() -> str | None:
    """Where Claude Code is; its installer's folder may not be in the path of this program."""
    home = Path.home()
    places = [home / ".local" / "bin" / "claude", home / ".claude" / "local" / "claude"]
    if os.name == "nt":
        places = [p.with_suffix(".exe") for p in places]
    return shutil.which("claude") or next((str(p) for p in places if p.is_file()), None)


def about() -> Json:
    """What the window says of the agent; `help` when it can't be used yet."""
    out: Json = {"name": NAME, "models": MODELS}
    if program() is None:
        out |= {"help": SAYS["missing"], "link": GET_IT}
    elif find_spec("mcp") is None:
        out["help"] = SAYS["extra"]
    return out


class Answer:
    """One answer, from `start` until its last event, `done` or `failed`, reaches `hear`.

    `folder` is the project, `board` the only storyboard it may change besides those it creates,
    `keep` a folder for the files that tell the agent what it is, and `session` the conversation
    that goes on, if any."""

    def __init__(
        self,
        hear: Callable[[Json], None],
        folder: Path,
        board: Path | None,
        keep: Path,
        instructions: str,
        session: str | None = None,
        model: str | None = None,
    ) -> None:
        self._hear = hear
        self._folder, self._board, self._keep = folder, board, keep
        self._instructions, self._session, self._model = instructions, session, model
        self._stopped = False
        self._process: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start(self, message: str) -> None:
        self._thread = threading.Thread(target=self._run, args=(message,), daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """End it now; `hear` gets `failed` with `stopped` before this returns."""
        with self._lock:
            self._stopped = True
            if self._process:
                end(self._process)
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=10)

    def _command(self, claude: str) -> list[str]:
        """Every option said, so that nothing depends on how the user set theirs up."""
        tools = [str(self._folder), *([str(self._board)] if self._board else [])]
        server = {"command": sys.executable, "args": ["-P", "-m", "reelspec.app.tools", *tools]}
        (self._keep / "tools.json").write_text(
            json.dumps({"mcpServers": {SERVER: server}}), encoding="utf-8"
        )
        (self._keep / "instructions.md").write_text(self._instructions, encoding="utf-8")
        known = [m["id"] for m in MODELS]
        return [
            claude,
            "-p",
            *("--output-format", "stream-json", "--verbose", "--include-partial-messages"),
            *("--tools", ""),
            *("--strict-mcp-config", "--mcp-config", str(self._keep / "tools.json")),
            *("--allowedTools", f"mcp__{SERVER}"),
            *("--permission-mode", "default"),
            *("--setting-sources", ""),
            *("--disable-slash-commands", "--no-chrome"),
            *("--system-prompt-file", str(self._keep / "instructions.md")),
            *("--model", self._model if self._model in known else known[0]),
            *(["--resume", self._session] if self._session else []),
        ]

    def _run(self, message: str) -> None:
        try:
            last = self._talk(message)
        except OSError as exc:
            last = _failed("start", exc.strerror or str(exc))
        self._hear(last if not self._stopped else {"type": "failed", "why": "stopped", "text": ""})

    def _talk(self, message: str) -> Json:
        claude = program()
        if claude is None:
            return {**_failed("missing"), "link": GET_IT}
        if find_spec("mcp") is None:
            return _failed("extra")
        command = self._command(claude)
        own: Json = {"start_new_session": True} if os.name == "posix" else {}
        with (self._keep / "errors.txt").open("w+", encoding="utf-8", errors="replace") as errors:
            with self._lock:
                if self._stopped:
                    return _failed("none")
                process = self._process = subprocess.Popen(
                    command,
                    cwd=self._keep,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=errors,
                    encoding="utf-8",
                    errors="replace",
                    **own,
                )
            assert process.stdin is not None and process.stdout is not None
            with suppress(OSError), process.stdin:  # it may end before reading
                process.stdin.write(message)
            events = Events(self._hear)
            with process.stdout:
                for line in process.stdout:
                    events.read(line)
                    if events.last:
                        break
            if events.last is None:
                process.wait()
                errors.seek(0)
                said = [x for x in errors.read().splitlines() if x.strip()]
                events.last = _failed("start", said[-1][:300]) if said else _failed("none")
            else:
                with suppress(subprocess.TimeoutExpired):  # it saves the conversation
                    process.wait(timeout=5 if events.last["type"] == "done" else 0.1)
            with self._lock:
                self._process = None
                if process.poll() is None:
                    end(process)
            process.wait()
        return events.last


def _failed(why: str, more: str = "") -> Json:
    return {"type": "failed", "why": why, "text": SAYS[why] + more}


class Events:
    """The lines of `--output-format stream-json`, told as the chat's events. Lines and fields
    that are not known are passed over, for new versions add some."""

    def __init__(self, hear: Callable[[Json], None]) -> None:
        self._hear = hear
        self._calls: dict[str, tuple[str, Json]] = {}  # tools in use, by id
        self._error = ""
        self._used = 0  # tools
        self._written = False  # something of this answer was told
        self.last: Json | None = None

    def read(self, line: str) -> None:
        try:
            said = json.loads(line)
        except ValueError:
            return
        if not isinstance(said, dict) or said.get("parent_tool_use_id"):
            return
        with suppress(KeyError, TypeError, AttributeError, IndexError):
            kind = said.get("type")
            if kind == "system" and said.get("subtype") == "init":
                self._init(said)
            elif kind == "stream_event":
                self._stream(said["event"])
            elif kind == "assistant":
                self._error = said.get("error") or self._error
                for block in said["message"]["content"]:
                    if block["type"] == "tool_use":
                        name = str(block["name"]).removeprefix(f"mcp__{SERVER}__")
                        self._calls[block["id"]] = (name, block["input"])
            elif kind == "user":
                for block in said["message"]["content"]:
                    if block["type"] == "tool_result":
                        self._result(block)
            elif kind == "result":
                self._end(said)

    def _init(self, said: Json) -> None:
        for server in said.get("mcp_servers", []):
            if server["name"] == SERVER and server["status"] == "failed":
                self.last = _failed("tools")

    def _stream(self, event: Json) -> None:
        if event["type"] == "content_block_start":
            block = event["content_block"]
            if block["type"] == "tool_use":
                self._used += 1
                if self._used > MOST:
                    self.last = _failed("circles")
                name = str(block["name"]).removeprefix(f"mcp__{SERVER}__")
                self._hear({"type": "working", "what": name})
            elif block["type"] == "text" and self._written:
                self._hear({"type": "text", "text": "\n\n"})
            elif block["type"] == "thinking":
                self._hear({"type": "working", "what": "thinking"})
        elif event["type"] == "content_block_delta" and event["delta"]["type"] == "text_delta":
            self._written = True
            self._hear({"type": "text", "text": str(event["delta"]["text"])})

    def _result(self, block: Json) -> None:
        name, given = self._calls.pop(block["tool_use_id"])
        if name in ("edit_board", "create_board") and not block.get("is_error"):
            new = name == "create_board"
            self._hear({"type": "changed", "path": str(given["board"]), "new": new})
        self._hear({"type": "working", "what": "thinking"})

    def _end(self, said: Json) -> None:
        if not said.get("is_error"):
            self.last = {"type": "done", "session": str(said["session_id"])}
            return
        words = str(said.get("result") or "")
        why = self._error or {
            401: "authentication_failed",
            429: "rate_limit",
            529: "overloaded",
        }.get(said.get("api_error_status") or 0, "")
        if why == "rate_limit":  # it says when the plan's limit ends
            self.last = _failed(why, words if "reset" in words.lower() else "Try again later.")
        elif why in SAYS:
            self.last = _failed(why)
        else:
            self.last = _failed("none") if not words else _failed("none") | {"text": words[:500]}

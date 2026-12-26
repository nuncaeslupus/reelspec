"""Every state of a storyboard, so that anything done in the window can be undone.

`.reelspec/history/<board>/` in the project folder holds one whole copy per step and `steps.json`,
which names them in order and says at which one the file is. Undo and redo write a copy back, byte
by byte. A change made by another program becomes a step as soon as it is seen, so undo never
loses it either. The folder ignores itself in git; the oldest steps go after `KEEP`.
"""

import contextlib
import hashlib
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any

KEEP = 200
SAME = 5.0  # seconds in which more changes of one control are one step
Json = dict[str, Any]


def write(path: Path, data: bytes) -> None:
    """All of it or nothing: a reader never finds half a file, nor a failure one."""
    spare = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        spare.write_bytes(data)
        if path.exists():
            os.chmod(spare, path.stat().st_mode & 0o7777)
        os.replace(spare, path)
    except OSError:
        spare.unlink(missing_ok=True)
        raise


def hidden(root: Path, name: str) -> Path:
    """The app's own folder `name` in the project, which ignores itself in git."""
    folder = root / ".reelspec" / name
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    return folder


class History:
    def __init__(self, root: Path, board: Path) -> None:
        self.board = board
        name = board.relative_to(root).as_posix()
        mark = hashlib.sha256(name.encode("utf-8", "surrogateescape")).hexdigest()[:8]
        self.root = root
        self.folder = root / ".reelspec" / "history" / f"{board.name}-{mark}"
        self.steps: list[Json] = []
        self.now = -1  # which of `steps` the file is at
        self._load()

    def _load(self) -> None:
        with contextlib.suppress(OSError, ValueError, TypeError, KeyError, AttributeError):
            kept = json.loads((self.folder / "steps.json").read_text(encoding="utf-8"))
            steps = [
                {"n": int(s["n"]), "when": float(s["when"]), "by": str(s["by"])}
                | {"what": str(s["what"]), "at": str(s.get("at", ""))}
                for s in kept["steps"]
            ]
            now = int(kept["now"])
            if all(self._copy(s).is_file() for s in steps) and -1 <= now < len(steps):
                self.steps, self.now = steps, now

    def _copy(self, step: Json) -> Path:
        return self.folder / f"{step['n']}{self.board.suffix}"

    def _save(self) -> None:
        text = json.dumps({"now": self.now, "steps": self.steps}, ensure_ascii=False, indent=1)
        write(self.folder / "steps.json", text.encode("utf-8", "replace"))

    def text(self) -> bytes | None:
        """The storyboard as the last step left it."""
        with contextlib.suppress(OSError):
            return self._copy(self.steps[self.now]).read_bytes() if self.steps else None
        return None

    def note(self, data: bytes, by: str, what: str = "", at: str = "") -> bool:
        """The file is now `data`; False when the last step says so already. What was undone
        before goes: there is one line of steps, not a tree."""
        if data == self.text():
            return False
        hidden(self.root, "history")
        self.folder.mkdir(exist_ok=True)
        gone, self.steps = self.steps[self.now + 1 :], self.steps[: self.now + 1]
        last = self.steps[-1] if self.steps else None
        moment = time.time()
        again = last is not None and len(self.steps) > 1 and at and last["at"] == at
        near = by == "chat" or (last is not None and moment - last["when"] < SAME)
        if again and last and by == last["by"] and near:  # an answer of the chat is one step
            last["when"] = moment
        else:
            n = max((s["n"] for s in [*self.steps, *gone]), default=0) + 1
            last = {"n": n, "when": moment, "by": by, "what": what[:120], "at": at}
            self.steps.append(last)
        write(self._copy(last), data)
        old, self.steps = self.steps[:-KEEP], self.steps[-KEEP:]
        self.now = len(self.steps) - 1
        self._save()
        for step in [*gone, *old]:
            self._copy(step).unlink(missing_ok=True)
        return True

    def go(self, index: int) -> bytes | None:
        """The storyboard at `steps[index]`, written to its file; None when there is none."""
        if not 0 <= index < len(self.steps):
            return None
        data = self._copy(self.steps[index]).read_bytes()
        write(self.board, data)
        self.now = index
        self.steps[index]["at"] = ""  # what comes next is another step
        self._save()
        return data

    def told(self, most: int = 60) -> Json:
        """What the window shows, the newest first."""
        first = max(0, len(self.steps) - most)
        steps = [
            {
                "index": i,
                "n": s["n"],
                "at": s["at"],
                "when": s["when"],
                "by": s["by"],
                "what": s["what"],
                "now": i == self.now,
            }
            for i, s in enumerate(self.steps)
            if i >= first
        ]
        can = {"undo": self.now > 0, "redo": self.now < len(self.steps) - 1}
        return {**can, "steps": steps[::-1]}

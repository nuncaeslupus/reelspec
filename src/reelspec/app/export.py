"""Make the video file: `reelspec render` in a process of its own, so it can be ended at once.

The file goes to the folder `exports` beside the storyboard, never beside the user's own clips,
and only when it is whole: until then it is in `.reelspec/export/`, which goes when the process
ends, however it ends.

    python -m reelspec.app.export <storyboard> <output base> <kind> <force: 0 or 1>

prints a JSON object a line: `{"part": 0.4}` as it advances, and last `{"file": ...}` or
`{"stops": true}`, both with the `findings`, or `{"error": ...}`.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path
from typing import Any

from reelspec.app.history import hidden

KINDS = {
    "mov": ("mov", False),
    "mp4": ("mp4", False),
    "gif": ("gif", False),
    "draft": ("mp4", True),
}
DRAWN = 0.9  # of the work, when every frame is drawn; the rest is putting them together
Json = dict[str, Any]


class Export:
    """One export at a time. `tell` gets its state each time that changes: `state` is `working`
    (with `part`, 0 to 1), `done`, `stopped` by the checks, `failed` or `cancelled`."""

    def __init__(self, tell: Callable[[Json], None]) -> None:
        self._tell = tell
        self._lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None
        self._cancelled = False
        self.file: Path | None = None  # the last one made

    def start(self, root: Path, board: Path, kind: str, force: bool = False) -> bool:
        """False when another one is running."""
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False
            self._cancelled = False
            self._thread = threading.Thread(
                target=self._run, args=(root, board, kind, force), daemon=True
            )
            self._thread.start()
            return True

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            if self._process:
                end(self._process)
            thread = self._thread
        if thread:
            thread.join(timeout=20)

    def _run(self, root: Path, board: Path, kind: str, force: bool) -> None:
        base = {"format": kind, "board": board.name}
        self._tell({**base, "state": "working", "part": 0})
        try:
            # the same folder each time: `render` keeps the frames by where its output goes
            work = hidden(root, "export") / str(os.getpid())
            try:
                last = self._render(work, board, kind, force, base)
                if "file" in last:
                    last["file"] = self._keep(Path(last["file"]), board.parent / "exports")
            finally:
                shutil.rmtree(work, ignore_errors=True)
        except OSError as exc:
            last = {"error": exc.strerror or str(exc)}
        if "file" in last:
            state = "done"
        elif self._cancelled:
            state, last = "cancelled", {}
        else:
            state = "stopped" if last.get("stops") else "failed"
        self._tell({**base, "state": state, **last})

    def _render(self, work: Path, board: Path, kind: str, force: bool, base: Json) -> Json:
        shutil.rmtree(work, ignore_errors=True)
        (work / "tmp").mkdir(parents=True)
        temp = dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(work / "tmp"))
        args = [str(board), str(work / board.stem), kind, str(int(force))]
        own: Json = {"start_new_session": True} if os.name == "posix" else {}
        last: Json = {}
        with (work / "errors").open("w+", encoding="utf-8") as errors:
            with self._lock:
                if self._cancelled:
                    return {}
                # -P: a file of the project folder must never pass for one of Python's own
                process = self._process = subprocess.Popen(
                    [sys.executable, "-P", "-m", "reelspec.app.export", *args],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=errors,
                    encoding="utf-8",
                    env={**os.environ, **temp, "PYTHONIOENCODING": "utf-8"},
                    **own,
                )
            assert process.stdout is not None
            with process.stdout:
                for line in process.stdout:
                    with suppress(ValueError):
                        last = json.loads(line)
                        if "part" in last:
                            self._tell({**base, "state": "working", **last})
            process.wait()
            with self._lock:
                self._process = None
            if "part" in last or not last:
                errors.seek(0)
                said = errors.read().strip().splitlines()
                last = {"error": said[-1] if said else "the export ended before its time"}
        return last

    def _keep(self, made: Path, folder: Path) -> str:
        """Put the whole file in its place, unless it was cancelled at the last moment."""
        with self._lock:
            if self._cancelled:
                raise InterruptedError("cancelled")
            folder.mkdir(exist_ok=True)
            self.file = folder / made.name
            made.replace(self.file)
        return self.file.name


def end(process: "subprocess.Popen[str]") -> None:
    """End it with every program it started."""
    with suppress(OSError):
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)


def show(file: Path) -> bool:
    """Open the folder of `file` in the system's own window; False when it has none."""
    if sys.platform == "darwin":
        command = ["open", "-R", str(file)]
    elif os.name == "nt":
        command = ["explorer", f"/select,{file}"]
    else:
        command = ["xdg-open", str(file.parent)]
    if not shutil.which(command[0]):
        return False
    quiet = subprocess.DEVNULL
    subprocess.Popen(command, stdin=quiet, stdout=quiet, stderr=quiet)
    return True


def main(board: str, base: str, kind: str, force: str) -> None:
    from reelspec import encode, render
    from reelspec.model import BoardError
    from reelspec.runtime import PageError

    out = sys.stdout
    sys.stdout = sys.stderr  # only this program's own lines go out

    def say(data: Json) -> None:
        print(json.dumps(data), file=out, flush=True)

    told = 0

    def progress(done: int, of: int) -> None:
        nonlocal told
        part = int(100 * DRAWN * done / of)
        if part > told:
            told = part
            say({"part": part / 100})

    fmt, draft = KINDS[kind]
    try:
        made = render.render(
            Path(board), Path(base), [fmt], force=force == "1", draft=draft, progress=progress
        )
    except BoardError as exc:
        say({"stops": True, "findings": [asdict(f) for f in exc.findings]})
        return
    except PageError as exc:
        say({"error": exc.finding.message})
        return
    except (render.UsageError, encode.FfmpegMissing, encode.FfmpegFailed, OSError) as exc:
        say({"error": str(exc)})
        return
    findings = [asdict(f) for f in made.findings if f.severity != "info"]
    if made.outputs:
        say({"file": str(made.outputs[fmt]), "findings": findings})
    else:
        say({"stops": True, "findings": findings})


if __name__ == "__main__":
    main(*sys.argv[1:])

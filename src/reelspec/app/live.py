"""Keep the window's video equal to the storyboard file.

`Live` is a thread with a browser page of its own. Whenever the file, or one it uses, changes, it
reads the storyboard as `render` does, asks the page for the times, and gives the window the board
ready to draw: the same data the export draws, so both show the same pictures.

Long strings (pictures, fonts, the frames of clips) would make every edit slow, so the board goes
out with a short mark in the place of each, and the window asks once for the ones it lacks.
"""

import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError

from reelspec import model, plugins, timeline
from reelspec.model import BoardError, Finding
from reelspec.parts import CONFIG
from reelspec.render import UsageError, page_board, pick_preset
from reelspec.resolve import Resolved, resolve
from reelspec.runtime import BrowserMissing, PageError, Session

LONG = 2048  # characters; a longer string goes apart
MARK = "\0reelspec-asset:"  # no storyboard holds one: YAML and JSON files can't have a raw \0
POLL = 0.12  # seconds between looks at the files
LOOK_FOR = 3.0  # seconds to look for storyboards
Json = dict[str, Any]


class Assets:
    """The long strings of the boards sent, by the id that stands for each."""

    def __init__(self) -> None:
        self._texts: dict[str, str] = {}
        self._ids: dict[str, str] = {}  # the way back, so that each is digested once

    def out(self, value: Any, used: set[str]) -> Any:
        """`value` with a mark for each long string; `used` gets their ids."""
        if isinstance(value, str):
            if len(value) < LONG:
                return value
            name = self._ids.get(value)
            if name is None:
                name = hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()[:32]
                self._ids[value], self._texts[name] = name, value
            used.add(name)
            return MARK + name
        if isinstance(value, dict):
            return {k: self.out(v, used) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [self.out(v, used) for v in value]
        return value

    def keep(self, used: set[str]) -> None:
        """Forget the strings no board needs now."""
        self._texts = {k: v for k, v in self._texts.items() if k in used}
        self._ids = {v: k for k, v in self._texts.items()}

    def get(self, name: str) -> str | None:
        return self._texts.get(name)


def _strings(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def used_files(raw: Any, base: Path) -> set[Path]:
    """The files whose change must redraw the video: those the board names, and the project's
    own parts."""
    found = {base / CONFIG}
    for text in _strings(raw):
        if len(text) < 260 and "\n" not in text and "." in text:
            path = base / text
            try:
                if path.is_file():
                    found.add(path)
            except (OSError, ValueError):
                continue
    parts = base / "reelspec"
    if parts.is_dir():
        for path in parts.rglob("*"):
            if len(found) > 500:
                break
            if path.suffix in (".yaml", ".json", ".py", ".js"):
                found.add(path)
    return found


def _stamp(files: set[Path]) -> list[tuple[str, int, int]]:
    out = []
    for path in sorted(files):
        try:
            info = path.stat()
        except OSError:
            out.append((str(path), 0, 0))
        else:
            out.append((str(path), info.st_mtime_ns, info.st_size))
    return out


class Live(threading.Thread):
    """`tell(kind, data)` gets `board` for each new video and `problem` when there is none."""

    def __init__(self, tell: Callable[[str, Json], None]) -> None:
        super().__init__(name="reelspec-live", daemon=True)
        self.tell, self.assets = tell, Assets()
        self._path: Path | None = None
        self._wake, self._stop_now = threading.Event(), False
        self._files: set[Path] = set()
        self._seen: list[tuple[str, int, int]] = []
        self._session: Session | None = None
        self._last: set[str] = set()

    def show(self, path: Path) -> None:
        self._path, self._seen = path, []
        self._wake.set()

    def nudge(self) -> None:
        """Look at the files now: the app has just written one."""
        self._wake.set()

    def stop(self) -> None:
        self._stop_now = True
        self._wake.set()

    def run(self) -> None:
        model.VALID_SCENES = {}
        try:
            while not self._stop_now:
                self._wake.wait(POLL)
                self._wake.clear()
                path = self._path
                if path is None or self._stop_now:
                    continue
                now = _stamp({path} | self._files)
                if now != self._seen:
                    self._seen = now
                    self._draw(path)
        finally:
            model.VALID_SCENES = None
            if self._session:
                self._session.close()

    def _draw(self, path: Path) -> None:
        try:
            self._ready(path)
        except BoardError as exc:
            self._problem(path, exc.findings)
        except (UsageError, BrowserMissing, OSError) as exc:
            self._problem(path, [Finding("", "E-RUNTIME", "error", str(exc))])
        except PageError as exc:
            self._problem(path, [exc.finding])
        except PlaywrightError as exc:  # its browser is gone: the next change opens another
            self._session = None
            self._problem(path, [Finding("", "E-RUNTIME", "error", exc.message)])
        except Exception as exc:  # a board nobody foresaw must not end the window
            self._problem(path, [Finding("", "E-RUNTIME", "error", f"{type(exc).__name__}: {exc}")])

    def _problem(self, path: Path, findings: list[Finding]) -> None:
        self.tell("problem", {"path": path.name, "findings": [asdict(f) for f in findings]})

    def _ready(self, path: Path) -> None:
        base = path.parent
        raw = model.parse(path)
        self._files = used_files(raw, base)
        self._seen = _stamp({path} | self._files)
        preset = pick_preset(raw, None, base)
        resolved = resolve(raw, base)
        # without the network a font can't come: the video is still worth seeing
        stops = [f for f in resolved.findings if f.severity == "error" and f.code != "E-FONT"]
        if stops:
            self._problem(path, stops)
            return
        board = page_board(resolved.board, preset)
        times = timeline.load(self._page(preset.size), board)
        ready = timeline.with_durs({k: v for k, v in board.items() if k not in _HEAVY}, times)
        ready |= {k: board[k] for k in _HEAVY if k in board}
        used: set[str] = set()
        light = self.assets.out(ready, used)
        self.assets.keep(used | self._last)  # the window may still be asking for the last ones
        self._last = used
        self.tell(
            "board",
            {
                "path": path.name,
                "board": light,
                "assets": sorted(used),
                "scripts": list(plugins.SCRIPTS),
                "size": list(preset.size),
                "fps": preset.fps,
                "total": times.total,
                "poster": _poster(times.scenes[0], times.total),
                "scenes": [
                    {"start": s.start, "dur": s.dur, "name": _scene_name(s.id, scene)}
                    for s, scene in zip(times.scenes, board["scenes"], strict=True)
                ],
                "notes": self._notes(resolved),
            },
        )

    def _notes(self, resolved: Resolved) -> list[Json]:
        return [asdict(f) for f in resolved.findings if f.severity != "info"]

    def _page(self, size: tuple[int, int]) -> Session:
        if self._session is None:
            session = Session(size)
            session.open()
            self._session = session
        elif self._session.size != size:
            self._session.reset(size)
        return self._session


_HEAVY = ("_media", "_fonts")  # never changed by the times, and slow to copy


def _poster(scene: timeline.SceneTime, total: float) -> float:
    """A moment when the first scene has all its parts: many videos start empty."""
    return min(scene.start + min(scene.motion, scene.dur * 0.8), total)


def _scene_name(name: str, scene: Json) -> str:
    """Its id, or its kind in words when nobody gave it one."""
    if scene.get("id"):
        return name
    kind = timeline.template_of(scene)
    return "scene" if kind == "canvas" else kind.replace("_", " ")


def list_boards(root: Path, most: int = 200) -> list[Json]:
    """The storyboards under `root`, the newest first: those found in a few seconds, for
    somebody may start the app in a folder with everything they have."""
    late = time.monotonic() + LOOK_FOR
    found: list[tuple[float, Path]] = []
    for folder, folders, files in os.walk(root):
        if time.monotonic() > late:
            break
        deep = len(Path(folder).relative_to(root).parts)
        folders[:] = [
            f for f in folders if deep < 4 and not f.startswith(".") and f not in _NOT_BOARDS
        ]
        for name in files:
            path = Path(folder) / name
            if path.suffix in (".yaml", ".yml", ".json") and _is_board(path):
                found.append((path.stat().st_mtime, path))
    found.sort(reverse=True)
    return [
        {"path": path.relative_to(root).as_posix(), "changed": when} for when, path in found[:most]
    ]


_NOT_BOARDS = {"node_modules", "venv", "__pycache__", "i18n", "dist", "build"}


def _is_board(path: Path) -> bool:
    try:
        if path.stat().st_size > 5_000_000:
            return False
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            data = json.loads(text)
            return isinstance(data, dict) and "scenes" in data and "version" in data
    except (OSError, ValueError, RecursionError):
        return False
    return "\nscenes:" in text and ("\nversion:" in text or text.startswith("version:"))

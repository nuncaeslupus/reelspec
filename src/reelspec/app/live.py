"""Keep the window's video equal to the storyboard file.

`Live` is a thread with a browser page of its own. Whenever the file, or one it uses, changes, it
reads the storyboard as `render` does, asks the page for the times, and gives the window the board
ready to draw: the same data the export draws, so both show the same pictures.

Long strings (pictures, fonts, the frames of clips) would make every edit slow, so the board goes
out with a short mark in the place of each, and the window asks once for the ones it lacks.
"""

import copy
import hashlib
import json
import os
import re
import threading
import time
import tomllib
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from playwright.sync_api import Error as PlaywrightError

from reelspec import kits, model, plugins, timeline, trust
from reelspec.app import controls
from reelspec.model import BoardError, Finding
from reelspec.parts import CONFIG, climb, find_config, folder_of
from reelspec.render import UsageError, page_board, pick_preset
from reelspec.resolve import Resolved, resolve
from reelspec.runtime import BrowserMissing, PageError, Session
from reelspec.vars import PLACEHOLDER

LONG = 2048  # characters; a longer string goes apart
MARK = "\0reelspec-asset:"  # no storyboard holds one: YAML and JSON files can't have a raw \0
MOST_FILES = 1000  # files looked at, at most
MOST_FOLDERS = 200  # folders walked for one name with a pattern in it
MOST_FOUND = 250  # files and folders one such name may stand for
POLL = 0.12  # seconds between looks at the files
EMPTY = 10  # looks at an empty file before it is called a mistake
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


def _strings(node: Any, key: str = "") -> Iterator[tuple[str, str]]:
    """Every text, with the key it is under."""
    if isinstance(node, str):
        yield key, node
    elif isinstance(node, dict):
        for name, value in node.items():
            yield from _strings(value, str(name))
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value, key)


_PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
_FILE = re.compile(r"[^\r\n\0]{1,250}\.\w{1,5}")
_FROM = re.compile(r"\{\{\s*\w+:([^{}]+)\}\}")  # a value taken from a file, inside a text
_FROM_COUNT = re.compile(r"\{\{\s*(count:[^{}]+)\}\}")


def _names(text: str, folder: Path, sure: bool) -> Iterator[str]:
    """The files a text may name: `a.png`, `a.svg#part`, `json:package.json#/version`,
    `{{json:package.json#/version}}`, or anything that is there, as `Dockerfile`. `sure` when
    the text can only be a file, there or not yet."""
    for one in [text, *_FROM.findall(text)]:
        name = re.sub(r"^\w{2,}:", "", one).partition("#")[0].strip()
        if not 0 < len(name) <= 250 or name.startswith("//"):  # an address
            continue
        there = sure or one.startswith("json:")
        with suppress(OSError, ValueError):
            there = there or (_FILE.fullmatch(name) is None and (folder / name).is_file())
        if there or _FILE.fullmatch(name):
            yield name


def _below(folder: Path, deep: int | None) -> Iterator[tuple[Path, list[str]]]:
    """The folders under `folder`, itself first and the deepest last, with their files: `deep`
    levels, None for all."""
    todo = deque([(folder, 0)])
    for _ in range(MOST_FOLDERS):
        if not todo:
            return
        home, level = todo.popleft()
        folders, files = next(((f, n) for _, f, n in os.walk(home)), ([], []))
        yield home, files
        if deep is None or level < deep:
            own = (f for f in sorted(folders) if not f.startswith(".") and f != "node_modules")
            todo.extend((home / f, level + 1) for f in own)


def _fixed(name: str) -> tuple[str, int]:
    """The folders of a pattern before its first `*` or `{{who}}`, and the levels after them."""
    known = re.split(r"[*?\[]|\{\{", name, maxsplit=1)[0]
    known = known[: known.rfind("/") + 1]
    return known, name.count("/", len(known))


def _counted(folder: Path, pattern: str) -> set[Path]:
    """The folders that change when a file that `count:` counts comes or goes."""
    fixed, deep = _fixed(pattern)
    home = folder / fixed
    return {home} | {f for f, _ in _below(home, None if "**" in pattern else deep)}


def _those_that_fit(folder: Path, name: str) -> set[Path]:
    """The files a name with `{{who}}` in it may stand for, and the folders where more may come.

    Its fixed pieces are looked for one after another: a pattern of many pieces could make
    `glob` try for ever."""
    fixed, deep = _fixed(name)
    home = folder / fixed
    first, *rest = re.split(r"\{\{.*?\}\}", name[len(fixed) :])
    out = {home}
    for where, files in _below(home, deep):
        out.add(where)
        for file in files:
            words = (where / file).relative_to(home).as_posix()
            at = len(first) if words.startswith(first) else -1
            for piece in rest:
                at = words.find(piece, at) if at >= 0 else -1
            if at >= 0 and words.endswith(rest[-1] if rest else "") and len(out) < MOST_FOUND:
                out.add(where / file)
    return out


def _known(raw: Any) -> dict[str, str]:
    """The variables whose value the storyboard itself says."""
    given = raw.get("vars") if isinstance(raw, dict) else None
    out = {}
    for name, value in (given if isinstance(given, dict) else {}).items():
        if isinstance(value, dict):
            value = value.get("value", value.get("fallback"))
        if isinstance(value, str | int | float):
            out[str(name)] = str(value)
    return out


def used_files(raw: Any, base: Path) -> set[Path]:
    """The files whose change must redraw the video: those the board names, there or not yet,
    those that these name (a theme over another one), and all of the project's own parts, with
    their folders, which change when a part is added."""
    config = find_config(base)
    root = config.parent if config else base
    found = {base / CONFIG, root / CONFIG, trust.where()}
    named = [(raw, base)]
    if config:  # the plugins it lists
        with suppress(OSError, ValueError):
            named.append((tomllib.loads(config.read_text(encoding="utf-8")), root))
    known = _known(raw)
    while named and len(found) < MOST_FILES:
        node, folder = named.pop()
        for key, text in _strings(node):
            near: list[Path] = []
            for one in [text, *_FROM_COUNT.findall(text)]:
                if one.startswith("count:") and len(one) <= 250:
                    with suppress(OSError, ValueError):
                        near += _counted(folder, one.removeprefix("count:").strip())
            told = PLACEHOLDER.sub(lambda m: known.get(m[1], m[0]), text)
            names = {n for one in (text, told) for n in _names(one, folder, sure=key == "file")}
            for name in sorted(names):
                if "{{" in name:
                    with suppress(OSError, ValueError):
                        near += _those_that_fit(folder, name)
                else:
                    near += [folder / name, root / "media" / name]
            near += [p.with_suffix(".boxes.json") for p in near if p.suffix in _PICTURES]
            for path in near:
                if path in found:
                    continue
                found.add(path)
                if path.suffix in (".yaml", ".yml"):
                    with suppress(BoardError, OSError, ValueError):
                        named.append((model.parse(path), path.parent))
    homes = [root / "media", base / "i18n", kits.home()]
    homes += [f / "reelspec" / "kits" for f in climb(base)]
    homes.append((folder_of(config) if config else None) or root / "reelspec")
    for home in homes:
        found.add(home)  # it may come later
        for folder_name, _, files in os.walk(home):
            found.add(Path(folder_name))
            found.update(Path(folder_name) / f for f in files[: MOST_FILES - len(found)])
            if len(found) >= MOST_FILES:
                return found
    return found


def _stamp(files: set[Path]) -> list[tuple[str, int, int]]:
    out = []
    for path in sorted(files):
        try:
            info = path.stat()
        except (OSError, ValueError):  # not there, or no name a file can have
            out.append((str(path), 0, 0))
        else:
            out.append((str(path), info.st_mtime_ns, info.st_size))
    return out


@dataclass(frozen=True)
class Drawn:
    """A video sent to the window: its storyboard as written and as resolved. Nobody changes
    either, so another thread may read them."""

    turn: int
    version: str
    raw: Json
    board: Json


def version_of(text: str) -> str:
    """What tells one state of a storyboard file from another."""
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        words = f"cannot read {path.name}: {model.NOT_UTF8}"
        raise BoardError([Finding("", "E-SCHEMA", "error", words)]) from exc


class Live(threading.Thread):
    """`tell(kind, data)` gets `board` for each new video and `problem` when there is none."""

    def __init__(self, tell: Callable[[str, Json], None]) -> None:
        super().__init__(name="reelspec-live", daemon=True)
        self.tell, self.assets = tell, Assets()
        self.drawn: Drawn | None = None  # the last video sent
        # the storyboard shown, and a number that grows with each: news of another one is old
        self._now: tuple[Path | None, int] = (None, 0)
        self._wake, self._stop_now = threading.Event(), False
        self._files: set[Path] = set()
        self._seen: list[tuple[str, int, int]] = []
        self._session: Session | None = None
        self._last: set[str] = set()

    def show(self, path: Path) -> None:
        """Draw this one from now on; what comes about it carries the new `turn`."""
        self._now = (path, self.turn + 1)
        self._wake.set()

    @property
    def turn(self) -> int:
        return self._now[1]

    def nudge(self) -> None:
        """Look at the files now: the app has just written one."""
        self._wake.set()

    def stop(self) -> None:
        self._stop_now = True
        self._wake.set()

    def run(self) -> None:
        model.VALID_SCENES = {}
        drawn = 0
        try:
            while not self._stop_now:
                self._wake.wait(POLL)
                self._wake.clear()
                path, turn = self._now
                if path is None or self._stop_now:
                    continue
                try:
                    now = _stamp({path} | self._files)
                    if turn != drawn or now != self._seen:
                        self._seen, drawn = now, turn
                        self._draw(path, turn)
                except Exception as exc:  # whatever it is, the next save must be looked at
                    self._files = set()
                    self._seen = _stamp({path})
                    self._unforeseen(path, turn, exc)
        finally:
            model.VALID_SCENES = None
            self._drop()

    def _drop(self) -> None:
        """Close the browser, alive or not: the next video opens another."""
        session, self._session = self._session, None
        if session:
            with suppress(PlaywrightError):
                session.close()

    def _draw(self, path: Path, turn: int) -> None:
        try:
            try:
                self._ready(path, turn)
            except (PageError, PlaywrightError):
                if self._session is None or self._session.alive:
                    raise
                self._drop()  # its browser ended, not the board's fault: once more
                self._ready(path, turn)
        except (BoardError, FileNotFoundError) as exc:
            # an empty one is most likely being saved, which takes longer on a busy machine
            empty = any(s[0] == str(path) and s[2] == 0 for s in self._seen)
            for _ in range(EMPTY if empty else 1):
                time.sleep(POLL)
                if _stamp({path}) != [s for s in self._seen if s[0] == str(path)]:
                    return  # it was read half written; `run` reads it again
            mistakes = [Finding("", "E-RUNTIME", "error", f"{path.name} is not there")]
            self._problem(path, turn, exc.findings if isinstance(exc, BoardError) else mistakes)
        except (UsageError, BrowserMissing, OSError) as exc:
            self._problem(path, turn, [Finding("", "E-RUNTIME", "error", str(exc))])
        except PageError as exc:
            self._problem(path, turn, [exc.finding])
        except PlaywrightError as exc:  # its browser failed
            self._drop()
            self._problem(path, turn, [Finding("", "E-RUNTIME", "error", exc.message)])
        except Exception as exc:  # a board nobody foresaw must not end the window
            self._unforeseen(path, turn, exc)

    def _unforeseen(self, path: Path, turn: int, exc: Exception) -> None:
        words = f"{type(exc).__name__}: {exc}".encode("utf-8", "replace").decode()
        self._problem(path, turn, [Finding("", "E-RUNTIME", "error", words)])

    def _problem(self, path: Path, turn: int, findings: list[Finding]) -> None:
        self.tell(
            "problem", {"path": path.name, "turn": turn, "findings": [asdict(f) for f in findings]}
        )

    def _ready(self, path: Path, turn: int) -> None:
        base = path.parent
        text = _text(path)
        raw = model.parse_text(text, path.name)
        written = copy.deepcopy(raw)  # `resolve` changes the one it is given
        self._files = used_files(raw, base)
        # a file already looked at keeps its stamp of before it was read: it may have changed since
        known = {s[0]: s for s in self._seen}
        self._seen = [known.get(s[0], s) for s in _stamp({path} | self._files)]
        preset = pick_preset(raw, None, base)
        resolved = resolve(raw, base)
        # without the network a font can't come: the video is still worth seeing
        stops = [f for f in resolved.findings if f.severity == "error" and f.code != "E-FONT"]
        if stops:
            if not text.strip():
                raise BoardError(stops)  # it is perhaps being saved
            self._problem(path, turn, stops)
            return
        board = page_board(resolved.board, preset)
        page = self._page(preset.size)
        if page.clips_held > 2 * len(board.get("_media", {})) + 4:
            page.reset(preset.size)  # those of older versions of the video go
        times = timeline.load(page, board)
        ready = timeline.with_durs({k: v for k, v in board.items() if k not in _HEAVY}, times)
        ready |= {k: board[k] for k in _HEAVY if k in board}
        self.drawn = Drawn(turn, version_of(text), written, resolved.board)
        used: set[str] = set()
        light = self.assets.out(ready, used)
        self.assets.keep(used | self._last)  # the window may still be asking for the last ones
        self._last = used
        self.tell(
            "board",
            {
                "path": path.name,
                "turn": turn,
                "version": self.drawn.version,
                "swatches": controls.swatches(resolved.board),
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
                with suppress(OSError):  # gone meanwhile
                    found.append((path.stat().st_mtime, path))
    found.sort(reverse=True)
    return [
        {"path": path.relative_to(root).as_posix(), "changed": when} for when, path in found[:most]
    ]


_KEYS = ("version", "scenes")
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
    return all(re.search(rf"^[{{\s]*(.*,\s*)?[\"']?{k}[\"']?\s*:", text, re.M) for k in _KEYS)

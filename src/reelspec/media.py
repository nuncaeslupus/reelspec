"""Video clips (v0.7, R48): find the file, probe it, extract its frames once into a cache.

```yaml
- { type: video, src: demo.mp4, trim: [2.5, 8], speed: 1.25 }
background: { type: video, src: loop.mp4 }
```

- `src` is a local path, looked up in the board's folder, then in `<project>/media/` (the
  folder that holds `reelspec.toml`, see `parts.find_config`), each confined to its folder.
  A URL (`https:`, `data:`, `//host`, any `scheme:`) is refused without a process.
- ffmpeg decodes one frame first (`encode.probe`: duration, size); only a clip it reads is
  extracted.
- ffmpeg writes JPEG frames at the preset's fps, `trim` cut and `speed` applied, scaled to at
  most 2x the drawn box (never up), audio dropped (D-3), into
  `$XDG_CACHE_HOME/reelspec/media/<key>/` with key = sha256 of the file bytes + trim + speed
  + fps + size. A key's folder is complete or absent (written aside, then renamed), so a
  second resolve reuses it with no ffmpeg run.
- Processes run from fixed argument lists, `shell=False`, with timeouts.
- The element's (or background's) `src` becomes `{video: {key, dir, count, fps, size,
  duration, box}}`; the frames themselves (each JPEG as a data URL, since the page loads
  nothing from disk) go once per cache key into `board["_media"][key]`, however many
  elements or scenes use the clip. Or `{video: None}` with `E-MEDIA`: file missing or
  unreadable, outside its folder, a format ffmpeg cannot read, `trim` past the clip's end or
  backwards, a URL, or more than `MAX_FRAMES` frames or `MAX_BYTES` of JPEG (the page would
  carry them all).
- `tint_checks`: a `tint.color` on a picture element or background must be a theme role, a
  palette source (`primary`, drawn as the role it feeds), a ramp step (`primary.300`) or a
  colour CSS parses; else `E-SCHEMA` at the colour (the page would draw nothing).
- `media_cost` gives the clips' GIF bytes for `E-SIZE-BUDGET`, and `W-MEDIA-SIZE` per clip
  (`checks.static.budget_checks`).
"""

import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from reelspec import encode, palettes
from reelspec.backgrounds import TINT_COLOUR, slots
from reelspec.elements import ELEMENTS, elements_of
from reelspec.model import Finding, _pointer
from reelspec.parts import find_config
from reelspec.presets import Preset, design_size, of_board

Json = dict[str, Any]
FileFn = Callable[[Path, str], tuple[Path | None, str]]

EXTRACT_TIMEOUT_S = 300
TRIM_SLACK_S = 0.05  # container durations round; a trim end this close to it is the end
# GIF bytes per pixel-frame of a playing clip: every pixel changes every frame, like the
# costliest measured background (`mesh`, 0.46); a starting value until measured on footage.
VIDEO_COST = 0.46
WARN_SHARE = 0.5  # W-MEDIA-SIZE when one clip is estimated at half the GIF budget or more
# What one clip may inline into the board: every frame rides in the page as base64, so a long
# or large clip is E-MEDIA rather than a page of hundreds of megabytes. Starting values.
MAX_FRAMES = 600  # 60 s at 10 fps, 20 s at 30 fps
MAX_BYTES = 40 * 1024 * 1024  # of JPEG, before base64


class MediaError(Exception):
    """A clip that cannot be used; the message says why."""


@dataclass(frozen=True)
class Clip:
    duration: float
    size: tuple[int, int]


def is_url(ref: str) -> bool:
    if ref.startswith("kit:"):  # a style's own file (see `kits`)
        return False
    parts = urlsplit(ref)
    return bool(parts.netloc) or len(parts.scheme) > 1  # one letter is a Windows drive


def find(ref: str, base: Path, file: FileFn) -> tuple[Path | None, str]:
    """The media file (clip or picture) `ref` names: in `base`, else in the project's
    `media/` folder (beside `reelspec.toml`); `file` confines it to whichever folder holds it.
    None and why (`base`'s reason) when neither has it."""
    path, why = file(base, ref)
    config = find_config(base)
    if path is None and config is not None:
        folder = (config.parent / "media").resolve()  # a link that leaves the project is not it
        if folder.is_dir() and folder.is_relative_to(config.parent.resolve()):
            path, _ = file(folder, ref)
    return path, why if path is None else ""


def locate(ref: str, base: Path, file: FileFn) -> tuple[Path | None, str]:
    """The clip `ref` names (see `find`); a URL is refused."""
    if is_url(ref):
        return None, f"{ref}: a URL; reelspec reads local files only (use `capture` for web)"
    return find(ref, base, file)


def _ffmpeg() -> str:
    try:
        return encode.ffmpeg()
    except encode.FfmpegMissing as exc:
        raise MediaError(str(exc)) from exc


def _run(args: list[str], timeout: int) -> None:
    try:
        proc = subprocess.run(
            args, capture_output=True, text=True, shell=False, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"{Path(args[0]).name} took over {timeout} s") from exc
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()[-1:] or ["no output"]
        raise MediaError(f"{Path(args[0]).name} cannot read it: {tail[0]}")


def probe(path: Path) -> Clip:
    """Duration and size of the first video stream; MediaError when ffmpeg cannot read one."""
    try:
        duration, size = encode.probe(path)
    except encode.FfmpegMissing as exc:
        raise MediaError(str(exc)) from exc
    except encode.FfmpegFailed as exc:
        raise MediaError(f"ffmpeg cannot read it: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"ffmpeg took over {encode.PROBE_TIMEOUT_S} s") from exc
    if duration is None:
        raise MediaError("the file does not state how long it is")
    return Clip(duration, size)


def frame_size(clip: tuple[int, int], box: tuple[float, float]) -> tuple[int, int]:
    """The clip scaled to cover 2x `box` at most, never up; aspect kept."""
    w, h = clip
    scale = min(1.0, 2 * max(box[0] / w, box[1] / h))
    return max(1, round(w * scale)), max(1, round(h * scale))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cache_dir() -> Path:
    root = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(root) / "reelspec" / "media"


def extract(
    path: Path, trim: tuple[float, float], speed: float, fps: int, size: tuple[int, int]
) -> Path:
    """The cache folder of `path`'s frames for these settings, extracted when absent."""
    key = json.dumps([_sha256(path), list(trim), speed, fps, list(size)])
    out = cache_dir() / hashlib.sha256(key.encode()).hexdigest()[:32]
    if out.is_dir():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out.parent, prefix=".part-"))
    start, end = trim
    vf = f"setpts=(PTS-STARTPTS)/{speed},fps={fps},scale={size[0]}:{size[1]}"
    args = [_ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{start:g}", "-t"]
    args += [f"{end - start:g}", *encode.READS, "-i", str(path), "-an", "-vf", vf, "-q:v", "3"]
    try:
        _run([*args, str(tmp / "%05d.jpg")], EXTRACT_TIMEOUT_S)
        if not any(tmp.glob("*.jpg")):
            raise MediaError(f"{path.name}: the trim gives no frame at {fps} fps")
        tmp.rename(out)
    except (MediaError, OSError):
        shutil.rmtree(tmp, ignore_errors=True)
        if out.is_dir():  # another process finished the same key first
            return out
        raise
    return out


def _data_url(jpeg: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg.read_bytes()).decode("ascii")


def _cap(jpegs: list[Path]) -> None:
    """MediaError when the frames exceed MAX_FRAMES or MAX_BYTES."""
    if len(jpegs) > MAX_FRAMES:
        raise MediaError(
            f"{len(jpegs)} frames, over the {MAX_FRAMES} a clip may inline; trim it or lower fps"
        )
    total = sum(f.stat().st_size for f in jpegs)
    if total > MAX_BYTES:
        raise MediaError(
            f"{total / 2**20:.1f} MB of frames, over the {MAX_BYTES // 2**20} MB a clip may"
            " inline; trim it or draw it smaller"
        )


def _trim(value: Any, clip: Clip) -> tuple[float, float]:
    if value is not None and not (isinstance(value, list | tuple) and len(value) == 2):
        raise MediaError(f"trim {value!r} is not [start, end] in seconds")
    try:
        start, end = (float(v) for v in value) if value is not None else (0.0, clip.duration)
    except (TypeError, ValueError) as exc:
        raise MediaError(f"trim {value} is not [start, end] in seconds") from exc
    if not (math.isfinite(start) and math.isfinite(end)) or start < 0:
        raise MediaError(f"trim {value} needs finite seconds from 0")
    if start >= end:
        raise MediaError(f"trim {value} ends before it starts")
    if start >= clip.duration or end > clip.duration + TRIM_SLACK_S:
        raise MediaError(f"trim {value} runs past the clip's end ({clip.duration:g} s)")
    return start, min(end, clip.duration)


def _box(el: Json, p: Preset, canvas: Any) -> tuple[float, float]:
    """The drawn box in output px: `at`'s size, else the element's default, else the frame."""
    at, entry = el.get("at"), ELEMENTS.get(el.get("type", ""))
    dw = (canvas.get("size") if isinstance(canvas, dict) else None) or design_size(p)
    size = at[2:] if isinstance(at, list) and len(at) == 4 else entry.size if entry else None
    if not size or not all(isinstance(v, int | float) for v in size):
        return p.size
    k = p.size[0] / dw[0]
    return size[0] * k, size[1] * k


Video = tuple[list[str | int], Json, int | None, bool]


def videos(board: Json) -> list[Video]:
    """(path, object, scene index or None for the board's, is a background) of every video
    element and video background."""
    out: list[Video] = []
    for i, scene in enumerate(board["scenes"]):
        out += [
            (["scenes", i, *parts], el, i, False)
            for parts, el in elements_of(scene)
            if isinstance(el, dict) and el.get("type") == "video"
        ]
    for parts, bg in slots(board):
        if isinstance(bg, dict) and bg.get("type") == "video":
            scene = parts[1] if isinstance(parts[1], int) else None
            out.append((parts, bg, scene, True))
    return out


def resolve_media(board: Json, base: Path, file: FileFn) -> list[Finding]:
    """Each video's `src` replaced by its extracted frames (see the module doc); E-MEDIA for
    each that cannot be used. Changes `board` in place."""
    p = of_board(board)
    if p is None:
        return []  # an unknown preset is E-SCHEMA from budget_checks
    found: list[Finding] = []
    for parts, obj, scene, is_bg in videos(board):
        ref = obj.get("src")
        if not isinstance(ref, str):
            continue
        canvas = board["scenes"][scene].get("canvas") if scene is not None else None
        box = p.size if is_bg else _box(obj, p, canvas)
        try:
            path, why = locate(ref, base, file)
            if path is None:
                raise MediaError(why)
            clip = probe(path)
            trim = _trim(obj.get("trim"), clip)
            size = frame_size(clip.size, box)
            speed = obj.get("speed", 1)
            if not isinstance(speed, int | float) or not math.isfinite(speed) or speed <= 0:
                raise MediaError(f"speed {speed!r} must be a number above 0")
            frames = extract(path, trim, speed, p.fps, size)
            jpegs = sorted(frames.glob("*.jpg"))
            _cap(jpegs)
        except MediaError as exc:
            msg = str(exc) if str(exc).startswith(ref) else f"{ref}: {exc}"
            found.append(Finding(_pointer([*parts, "src"]), "E-MEDIA", "error", msg, scene=scene))
            obj["src"] = {"video": None}
            continue
        store = board.setdefault("_media", {})
        if frames.name not in store:
            store[frames.name] = [_data_url(f) for f in jpegs]
        duration = (trim[1] - trim[0]) / speed
        obj["src"] = {
            "video": {
                "key": frames.name,
                "dir": str(frames),
                "count": len(jpegs),
                "fps": p.fps,
                "size": list(size),
                "duration": duration,
                "box": [round(box[0]), round(box[1])],
            }
        }
    return found


def _tint_ok(colour: Any) -> bool:
    from reelspec.look import RAMP_STEP  # look imports the element registry
    from reelspec.templates import THEME_COLORS

    if not isinstance(colour, str) or not re.fullmatch(TINT_COLOUR, colour):
        return False
    known = colour in THEME_COLORS or colour in palettes.SOURCES
    return known or bool(RAMP_STEP.fullmatch(colour)) or palettes.parse_css(colour) is not None


def tint_checks(board: Json) -> list[Finding]:
    """E-SCHEMA for each `tint.color` on an element or background that names no colour."""
    from reelspec.templates import THEME_COLORS

    found: list[Finding] = []
    places: list[tuple[list[str | int], Any, int | None]] = [
        (["scenes", i, *parts], el, i)
        for i, sc in enumerate(board.get("scenes") or [])
        if isinstance(sc, dict)
        for parts, el in elements_of(sc)
    ]
    places += [
        (parts, bg, parts[1] if isinstance(parts[1], int) else None) for parts, bg in slots(board)
    ]
    for parts, obj, scene in places:
        tint = obj.get("tint") if isinstance(obj, dict) else None
        colour = tint.get("color") if isinstance(tint, dict) else None
        if colour is not None and not _tint_ok(colour):
            msg = (
                f"tint colour {colour!r} is not a theme role ({', '.join(THEME_COLORS)}), a ramp"
                " step (primary.300) or a CSS colour (hex, rgb(), a named colour)"
            )
            found.append(
                Finding(_pointer([*parts, "tint", "color"]), "E-SCHEMA", "error", msg, scene=scene)
            )
    return found


def media_cost(board: Json, p: Preset, durs: list[float]) -> list[tuple[str, int | None, int]]:
    """(pointer, scene, estimated GIF bytes) per resolved clip: on screen for its scene (a
    board background for every scene), at the GIF's width."""
    gif_scale = p.gif_width / p.size[0]
    out: list[tuple[str, int | None, int]] = []
    for parts, obj, scene, _ in videos(board):
        src = obj.get("src")
        video = src.get("video") if isinstance(src, dict) else None
        if not video:
            continue
        secs = durs[scene] if scene is not None else sum(durs)
        w, h = video["box"]
        pixels = w * h * gif_scale * gif_scale
        bytes_ = math.ceil(secs * p.fps * pixels * VIDEO_COST)
        out.append((_pointer([*parts, "src"]), scene, bytes_))
    return out

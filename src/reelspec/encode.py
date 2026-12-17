"""ffmpeg encoding: a directory of numbered JPEG frames to MP4 (H.264, yuv420p) and GIF.

The GIF uses a two-pass palette (palettegen + paletteuse) at the preset's fps, scaled to its
`gif_width`. ffmpeg must be on PATH; without it the caller exits 2 with an install hint.
"""

import json
import shutil
import subprocess
from pathlib import Path

FRAME_PATTERN = "%05d.jpg"
INSTALL_HINT = (
    "ffmpeg not found on PATH; install ffmpeg (apt install ffmpeg, brew install ffmpeg, "
    "or https://ffmpeg.org/download.html)"
)
FORMATS = ("gif", "mp4")


class FfmpegMissing(Exception):
    """ffmpeg is not on PATH."""

    def __init__(self) -> None:
        super().__init__(INSTALL_HINT)


class FfmpegFailed(Exception):
    """ffmpeg exited non-zero; the message holds the tail of its stderr."""


def ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe is None:
        raise FfmpegMissing
    return exe


def _run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-10:])
        raise FfmpegFailed(f"ffmpeg exited {proc.returncode}: {tail}")


def _input(frames: Path, fps: int) -> list[str]:
    return [
        ffmpeg(),
        "-y",
        "-v",
        "error",
        "-framerate",
        str(fps),
        "-i",
        str(frames / FRAME_PATTERN),
    ]


def mp4(frames: Path, fps: int, out: Path) -> None:
    """H.264, yuv420p (even dimensions), faststart for web playback."""
    _run(
        _input(frames, fps)
        + ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p"]
        + ["-preset", "medium", "-crf", "20", "-movflags", "+faststart", str(out)]
    )


def gif(frames: Path, fps: int, width: int, out: Path) -> None:
    """One palette for the whole clip, then dithered frames; loops forever."""
    graph = (
        f"scale={width}:-2:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5"
    )
    _run(_input(frames, fps) + ["-vf", graph, "-loop", "0", str(out)])


def encode(frames: Path, fps: int, gif_width: int, outputs: dict[str, Path]) -> None:
    """Write each requested format ('gif', 'mp4') from the frames directory."""
    for fmt, out in outputs.items():
        if fmt == "gif":
            gif(frames, fps, gif_width, out)
        elif fmt == "mp4":
            mp4(frames, fps, out)
        else:
            raise ValueError(f"unknown format {fmt!r}")


def probe_size(video: Path) -> tuple[int, int]:
    """(width, height) of a video's first stream, via ffprobe."""
    exe = shutil.which("ffprobe")
    if exe is None:
        raise FfmpegMissing
    args = [exe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height"]
    proc = subprocess.run([*args, "-of", "json", str(video)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise FfmpegFailed(proc.stderr.strip())
    stream = json.loads(proc.stdout)["streams"][0]
    return int(stream["width"]), int(stream["height"])

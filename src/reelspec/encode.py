"""ffmpeg encoding: a directory of numbered frames to MP4 (H.264, yuv420p), GIF, MOV and WebM.

The GIF uses a two-pass palette (palettegen + paletteuse) at the preset's fps, scaled to its
`gif_width`. The MOV is for laying over other footage in a video editor: ProRes 4444 with an
alpha channel, from PNG frames drawn without a background (`ALPHA`).
The WebM is the same for a web page: VP9 with alpha, small enough to load.

ffmpeg is the one on PATH when it can write H.264 and VP9, else the one that comes with reelspec
(`imageio-ffmpeg`). That package has no ffprobe, so `probe` reads clips with ffmpeg itself.
"""

import functools
import re
import shutil
import subprocess
from pathlib import Path

import imageio_ffmpeg

FRAME_PATTERN = "%05d.jpg"
GIF_FPS = 50  # browsers play a GIF frame shorter than 20 ms in slow motion
ALPHA_PATTERN = "%05d.png"
MISSING = "ffmpeg not found; run `reelspec setup` (or `uvx reelspec setup`)"
PROBE_TIMEOUT_S = 30
# A stuck ffmpeg must not hold a render (or the MCP server) for ever; a slow one must finish.
ENCODE_TIMEOUT_S = 300
ENCODE_TIMEOUT_PER_FRAME_S = 2.0
# What a clip may be, before its `-i`: files that hold their own picture. A playlist (HLS,
# concat, DASH) names other files, and ffmpeg would read them from anywhere.
READS = (
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "mov,mp4,matroska,webm,gif,apng,webp_pipe,avi,mpegts,mpeg,mpegvideo,m4v,h264,hevc,ivf,flv,ogg,"
    "asf,mxf,wav,mp3,flac,aac",  # sound alone too, to be told so
)
FORMATS = ("gif", "mp4", "mov", "webm")
ALPHA = ("mov", "webm")  # formats with a transparent background


class FfmpegMissing(Exception):
    """No ffmpeg on PATH, nor one that comes with reelspec for this kind of computer."""

    def __init__(self) -> None:
        super().__init__(MISSING)


class FfmpegFailed(Exception):
    """ffmpeg exited non-zero (the message holds the tail of its stderr) or took too long."""


@functools.lru_cache
def _writes_videos(exe: str) -> bool:
    """Some builds (conda's, for one) leave out x264, which every MP4 needs, or libvpx."""
    try:
        proc = subprocess.run(
            [exe, "-hide_banner", "-encoders"], capture_output=True, timeout=PROBE_TIMEOUT_S
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return b" libx264 " in proc.stdout and b" libvpx-vp9 " in proc.stdout


def ffmpeg() -> str:
    """The ffmpeg to run; FfmpegMissing when there is none."""
    own = shutil.which("ffmpeg")
    if own is not None and _writes_videos(own):
        return own
    try:
        return str(imageio_ffmpeg.get_ffmpeg_exe())
    except RuntimeError:
        if own is not None:  # it may still write a GIF
            return own
        raise FfmpegMissing from None


def _run(args: list[str], frames: Path) -> None:
    """Run ffmpeg on the files in `frames`, for as long as their number may take."""
    limit = ENCODE_TIMEOUT_S + ENCODE_TIMEOUT_PER_FRAME_S * sum(1 for _ in frames.iterdir())
    try:
        proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=limit)
    except subprocess.TimeoutExpired as exc:
        Path(args[-1]).unlink(missing_ok=True)  # the part it wrote
        raise FfmpegFailed(f"ffmpeg did not finish in {limit:.0f} s and was stopped") from exc
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-10:])
        raise FfmpegFailed(f"ffmpeg exited {proc.returncode}: {tail}")


def _input(frames: Path, fps: int, pattern: str = FRAME_PATTERN) -> list[str]:
    return [
        ffmpeg(),
        "-y",
        "-v",
        "error",
        "-framerate",
        str(fps),
        "-i",
        str(frames / pattern),
    ]


def mp4(frames: Path, fps: int, out: Path) -> None:
    """H.264, yuv420p (even dimensions), faststart for web playback."""
    _run(
        _input(frames, fps)
        + ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p"]
        + ["-preset", "medium", "-crf", "20", "-movflags", "+faststart", str(out)],
        frames,
    )


def gif(frames: Path, fps: int, width: int, out: Path) -> None:
    """One palette for the whole clip, then dithered frames; loops forever."""
    rate = f"fps={GIF_FPS}," if fps > GIF_FPS else ""
    graph = (
        f"{rate}scale={width}:-2:flags=lanczos,split[a][b];"
        "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5"
    )
    _run(_input(frames, fps) + ["-vf", graph, "-loop", "0", str(out)], frames)


def mov(frames: Path, fps: int, out: Path) -> None:
    """ProRes 4444 with straight (not premultiplied) 16-bit alpha, BT.709, even dimensions."""
    colour = "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv"
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    _run(
        _input(frames, fps, ALPHA_PATTERN)
        + ["-vf", colour, "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
        + ["-alpha_bits", "16", "-vendor", "apl0", *tags, str(out)],
        frames,
    )


def webm(frames: Path, fps: int, out: Path) -> None:
    """VP9 with straight alpha, BT.709, even dimensions, at constant quality."""
    colour = "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv"
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    _run(
        _input(frames, fps, ALPHA_PATTERN)
        + ["-vf", colour, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "24", "-b:v", "0"]
        + ["-auto-alt-ref", "0", "-row-mt", "1", *tags, str(out)],
        frames,
    )


def encode(frames: Path, fps: int, gif_width: int, outputs: dict[str, Path]) -> None:
    """Write each requested format of FORMATS from the frames directory."""
    for fmt, out in outputs.items():
        if fmt == "gif":
            gif(frames, fps, gif_width, out)
        elif fmt == "mp4":
            mp4(frames, fps, out)
        elif fmt == "mov":
            mov(frames, fps, out)
        elif fmt == "webm":
            webm(frames, fps, out)
        else:
            raise ValueError(f"unknown format {fmt!r}")


_DURATION = re.compile(r"^\s+Duration: (\d+):(\d\d):(\d\d(?:\.\d+)?)", re.M)
_DRAWN = re.compile(r"^\s+Stream #0:0.*?: Video: .*?, (\d+)x(\d+)\b", re.M)


def probe(video: Path, timeout: int = PROBE_TIMEOUT_S) -> tuple[float | None, tuple[int, int]]:
    """(seconds, (width, height)) of a file's first video stream, as ffmpeg decodes it: a phone
    clip stored on its side gives its upright size. None for a duration the file doesn't state.
    FfmpegFailed when ffmpeg can't read a picture from it."""
    args = [ffmpeg(), "-nostdin", "-hide_banner", *READS, "-i", str(video), "-map", "0:v:0"]
    proc = subprocess.run(
        [*args, "-frames:v", "1", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        timeout=timeout,
    )
    source, _, output = proc.stderr.partition("\nOutput #0")  # the size after any rotation
    drawn = _DRAWN.search(output)
    if "matches no streams" in proc.stderr:
        raise FfmpegFailed("it has no video stream")
    if proc.returncode != 0 or drawn is None:
        tail = proc.stderr.strip().splitlines()[-1:] or ["no video stream ffmpeg can read"]
        raise FfmpegFailed(tail[0])
    stated = _DURATION.search(source)
    seconds = None
    if stated is not None:
        h, m, sec = stated.groups()
        seconds = int(h) * 3600 + int(m) * 60 + float(sec)
    return seconds, (int(drawn[1]), int(drawn[2]))

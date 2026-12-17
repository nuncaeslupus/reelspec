"""GIF size estimate from the preset alone, so `E-SIZE-BUDGET` needs no render.

A first-order model: bytes grow with output pixels per frame, frames per second and seconds.
`BYTES_PER_PIXEL_FRAME` is the average compressed cost of one pixel in one frame of a
palette GIF of mostly static slides; calibrate it against real renders.
"""

from reelspec.presets import Preset

BYTES_PER_PIXEL_FRAME = 0.03


def gif_size(p: Preset) -> tuple[int, int]:
    """Output GIF width and height: `gif_width`, height keeping the preset's aspect."""
    w, h = p.size
    return p.gif_width, round(p.gif_width * h / w)


def estimate_gif_bytes(preset: Preset, total_seconds: float) -> int:
    """Estimated GIF bytes for `total_seconds` at the preset's fps and GIF size."""
    w, h = gif_size(preset)
    return round(w * h * preset.fps * total_seconds * BYTES_PER_PIXEL_FRAME)

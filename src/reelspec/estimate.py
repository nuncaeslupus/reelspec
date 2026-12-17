"""GIF size estimate from a preset and a length, for E-SIZE-BUDGET (checked before drawing).

bytes ~= frames * gif_width * gif_height * BYTES_PER_PIXEL_FRAME, calibrated on the reference
board (examples/readme-demo.yaml) rendered with reelspec.encode's palette settings.
"""

import math

from reelspec.presets import Preset

BYTES_PER_PIXEL_FRAME = 0.0083  # 1 349 113 B / (451 frames * 800 * 450), 2026-12-17


def estimate_gif_bytes(preset: Preset, total_seconds: float, bg_cost: float = 0.0) -> int:
    """Expected GIF size in bytes for `total_seconds` of video at `preset`'s fps and gif_width;
    `bg_cost` is the animated backgrounds' seconds times their extra bytes per pixel-frame
    (`backgrounds.motion_cost`)."""
    width, height = preset.size
    gif_height = round(height * preset.gif_width / width)
    frames = math.floor(total_seconds * preset.fps + 1e-9) + 1
    per_frame = preset.gif_width * gif_height
    return round(per_frame * (frames * BYTES_PER_PIXEL_FRAME + bg_cost * preset.fps))

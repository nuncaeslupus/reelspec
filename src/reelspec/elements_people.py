"""People and voice elements (drawn by `runtime/elements/people.js`).

Voice (R32): `waveform` draws `bars` bars whose heights are a seeded function of t, scaled
by `level` (0 draws flat bars at the floor height; `animate` tweens it); `ripple` draws
`rings` rings that grow from the centre and fade, one cycle every `period` s, evenly out of
phase. Both are pure functions of t.
"""

from reelspec.elements import Element
from reelspec.elements_basic import COMMON
from reelspec.templates import STR, obj

LEVEL = {"type": "number", "minimum": 0, "maximum": 1}

# --- voice (v0.5 T14): waveform, ripple ---

VOICE_ELEMENTS: list[Element] = [
    Element(
        "waveform",
        "Voice bars: `bars` (default 24) whose heights move with t, scaled by `level` (0..1,"
        " default 0.6; 0 draws flat bars; `animate` `to: {level}` tweens it); `color`.",
        obj(
            [],
            bars={"type": "integer", "minimum": 1, "maximum": 128},
            level=LEVEL,
            color=STR,
        ),
        (*COMMON, "set"),
        (240, 64),
        {"type": "waveform", "bars": 24, "level": 0.6},
    ),
    Element(
        "ripple",
        "Rings that grow from the centre and fade: `rings` (default 3), one cycle every"
        " `period` s (default 1.5), evenly out of phase; `color`.",
        obj(
            [],
            rings={"type": "integer", "minimum": 1, "maximum": 12},
            period={"type": "number", "exclusiveMinimum": 0},
            color=STR,
        ),
        COMMON,
        (160, 160),
        {"type": "ripple", "rings": 3, "period": 1.5},
    ),
]

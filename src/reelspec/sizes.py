"""Template size knobs (spec section 5, v0.4 fixes): `width` and `height` (px, or "N%" of
the safe area) and `scale` on the templates whose main box an author may want to resize.

The page (`runtime/scale.js`) applies them in the template's 1280x720 layout px, which the
preset's template scale then enlarges; `device` (a canvas preset) applies them to its shell
in Python. `register()` (called by `layouts`, once every template exists) adds the knobs
to each template's schema fragment.
"""

from reelspec.templates import POS, TEMPLATES, Json

SIZED = ("window", "terminal", "chat", "compare", "split", "device")
PERCENT = r"^\d+(\.\d+)?%$"
LENGTH: Json = {
    "anyOf": [POS, {"type": "string", "pattern": PERCENT}],
    "description": "px in 1280x720 layout px (scaled with the preset), or 'N%' of the safe area.",
}


def length(value: float | str | None, whole: float, default: float) -> float:
    """A knob in px: a number as is, "N%" of `whole`, `default` when unset."""
    if value is None:
        return default
    if isinstance(value, str):
        return whole * float(value[:-1]) / 100
    return float(value)


def register() -> None:
    for name in SIZED:
        props = TEMPLATES[name].schema["properties"]
        props["width"] = LENGTH
        props["height"] = LENGTH
        props["scale"] = {**POS, "description": "Scales the template's main box and its text."}

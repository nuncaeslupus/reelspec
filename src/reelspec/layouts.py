"""Layout variants of the v0.1 templates: `layout:` in a template scene picks one.

The first variant of each template is its default and draws the v0.1 frame; the page
(`runtime/layouts.js`, `runtime/layouts.css`) draws the others. Registering adds `layout`
to each template's schema fragment.
"""

from reelspec import sizes
from reelspec.templates import STR, TEMPLATES

LAYOUTS: dict[str, tuple[str, ...]] = {
    "title": ("center", "left", "split", "big"),
    "outro": ("center", "card", "left"),
    "chat": ("center", "wide"),
    "split": ("left", "right"),
    "terminal": ("center", "full"),
    "stack": ("center", "right"),
    "gallery": ("center", "left"),
    "layers": ("center", "left"),
    "window": ("center", "tilted"),
    "zoom": ("center", "left"),
    "compare": ("center", "tilted"),
    "numbers": ("center", "left"),
    "board": ("center", "left"),
}


def _register() -> None:
    for name, variants in LAYOUTS.items():
        TEMPLATES[name].schema["properties"]["layout"] = {
            **STR,
            "enum": list(variants),
            "description": f"Layout variant; {variants[0]!r} (the default) when left out.",
        }


_register()
sizes.register()

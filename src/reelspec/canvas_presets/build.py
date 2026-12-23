"""A canvas under construction: elements with generated ids, their template sources, and
a timeline; and the `Space` a fluid preset is laid out in."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from reelspec.templates import Json

if TYPE_CHECKING:
    from reelspec.presets import Preset

SIZE = (1280, 720)  # design space, letterboxed to the preset like any sized canvas
ID_PREFIX = "preset-"


SHORT = 720  # a fluid preset's shorter side, design px


@dataclass(frozen=True)
class Space:
    """The picture a fluid preset fills: its shape, `SHORT` px on the shorter side."""

    w: float = SIZE[0]
    h: float = SIZE[1]
    scale: float = 1.0  # picture px per design px
    margin: float = 0.0  # the preset's safe area at the sides, the larger of the two
    ends: float = 0.0  # the same at the top and bottom
    base: Path | None = None  # the board's folder, to read a picture's size
    phone: str = "iphone"  # the shell of a portrait screenshot that names no skin

    @classmethod
    def of(cls, preset: "Preset | None", base: Path | None) -> "Space":
        if preset is None:
            return cls(base=base)
        w, h = preset.size
        k = min(w, h) / SHORT
        phone = "android-phone" if preset.name.startswith("google-play") else "iphone"
        top, right, bottom, left = preset.safe_area
        sides, ends = max(left, right) / k, max(top, bottom) / k
        return cls(w / k, h / k, k, sides, ends, base, phone)

    def picture(self, ref: Any, trim: bool = False) -> tuple[float, float] | None:
        """[w, h] px of the picture `ref` (without its native window chrome under `trim`);
        None when it cannot be read, which the asset step reports."""
        from reelspec import framing  # both import the element registry
        from reelspec.resolve import _media_file

        path = _media_file(self.base, ref)[0] if self.base and isinstance(ref, str) else None
        if path is None:
            return None
        if path.suffix.lower() == ".svg":
            return _svg_size(path.read_text(encoding="utf-8", errors="replace"))
        try:
            with (framing.load if trim else framing.any_size)(path) as image:
                return framing.content_box(image)[2:] if trim else framing.upright(image)
        except framing.BAD_IMAGE:
            return None


def _svg_size(text: str) -> tuple[float, float] | None:
    box = re.search(r"viewBox=[\"'][\d.eE+-]+[ ,]+[\d.eE+-]+[ ,]+([\d.]+)[ ,]+([\d.]+)", text)
    if box is None:
        root = re.search(r"<svg\b[^>]*>", text)
        sides = (
            [re.search(rf"\s{k}=[\"']([\d.]+)(?:px)?[\"']", root[0]) for k in ("width", "height")]
            if root
            else []
        )
        if len(sides) < 2 or None in sides:
            return None
        w, h = (float(s[1]) for s in sides if s)
    else:
        w, h = float(box[1]), float(box[2])
    return (w, h) if w > 0 and h > 0 else None


class Canvas:
    def __init__(self) -> None:
        self.elements: list[Json] = []
        self.sources: list[dict[str, str]] = []
        self.timeline: list[Json] = []

    def add(self, src: str, el: Json, /, **fields: str) -> str:
        """Add an element drawn from template field `src`; `fields` map its own fields to
        more precise template fields. Returns its id."""
        eid = f"{ID_PREFIX}{len(self.elements)}"
        self.elements.append({"id": eid, **el})
        self.sources.append({"": src, **fields})
        return eid

    def text(
        self, src: str, text: str, at: list[Any], parent: str | None = None, **style: Any
    ) -> str:
        """A text element showing the template field `src`, `in` element `parent` if given."""
        el = {"type": "text", "text": text, "at": at, **style}
        return self.add(src, el | ({"in": parent} if parent else {}), text=src)

    def enter(self, at: float, target: str, action: str = "fade-in", **params: Any) -> None:
        self.timeline.append({"at": round(at, 3), "target": target, "action": action, **params})

    def title(self, fields: Json, y: float = 48) -> None:
        if "title" in fields:
            box = [140, y, 1000, 60]
            style: Json = {"size": 40, "weight": 700, "font": "heading", "align": "center"}
            self.enter(0, self.text("/title", fields["title"], box, **style))

    def caption(self, fields: Json, at: float) -> None:
        if "caption" in fields:
            box = [140, 646, 1000, 40]
            eid = self.text(
                "/caption", fields["caption"], box, size=24, color="dim", align="center"
            )
            self.enter(at, eid)

    def done(self, size: tuple[float, float] = SIZE) -> tuple[Json, list[dict[str, str]]]:
        canvas = {"size": list(size), "elements": self.elements, "timeline": self.timeline}
        return canvas, self.sources

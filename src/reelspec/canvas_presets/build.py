"""A canvas under construction: elements with generated ids, their template sources, and
a timeline."""

from typing import Any

from reelspec.templates import Json

SIZE = (1280, 720)  # design space, letterboxed to the preset like any sized canvas
ID_PREFIX = "preset-"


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

    def done(self) -> tuple[Json, list[dict[str, str]]]:
        canvas = {"size": list(SIZE), "elements": self.elements, "timeline": self.timeline}
        return canvas, self.sources

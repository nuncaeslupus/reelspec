"""`quote`: a large quotation with its author and role."""

from unicodedata import east_asian_width

from reelspec.canvas_presets.build import Canvas
from reelspec.templates import STR, Json, Template, obj

SHORT = 96  # columns: about four lines at 52 px, what the text box holds


def _width(text: str) -> int:
    """The text's length in columns: a wide (CJK) character takes two."""
    return sum(2 if east_asian_width(c) in "WF" else 1 for c in text)


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    mark = {"type": "text", "text": "\u201c", "at": [140, 100, 120, 140], "size": 120,
            "weight": 800, "font": "heading", "color": "accent"}  # fmt: skip
    c.enter(0, c.add("/text", mark), "pop-in")
    box = [200, 200, 880, 280]
    style: Json = {
        "size": 52 if _width(fields["text"]) <= SHORT else 40,
        "weight": 600,
        "font": "heading",
        "align": "center",
    }
    c.enter(0.2, c.text("/text", fields["text"], box, **style), "fade-in", dur=0.6)
    if "author" in fields:
        box = [200, 496, 880, 48]
        author = c.text(
            "/author", "\u2014 " + fields["author"], box, size=34, weight=700, align="center"
        )
        c.enter(0.8, author, "slide-in", **{"from": "bottom", "by": 20})
    if "role" in fields:
        box = [200, 552, 880, 40]
        c.enter(1.0, c.text("/role", fields["role"], box, size=28, color="dim", align="center"))
    return c.done()


QUOTE = Template(
    "quote",
    "A large quotation, then its author and role.",
    1.5,
    obj(["text"], text=STR, author=STR, role=STR),
    {"text": "It caught the overflow before I did.", "author": "A user"},
    expand,
)

"""`quote`: a large quotation with its author and role."""

from reelspec.canvas_presets.build import Canvas
from reelspec.templates import STR, Json, Template, obj


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    mark = {"type": "text", "text": "\u201c", "at": [140, 100, 120, 140], "size": 120,
            "weight": 800, "font": "heading", "color": "accent"}  # fmt: skip
    c.enter(0, c.add("/text", mark), "pop-in")
    box = [200, 200, 880, 280]
    style: Json = {"size": 40, "weight": 600, "font": "heading", "align": "center"}
    c.enter(0.2, c.text("/text", fields["text"], box, **style), "fade-in", dur=0.6)
    if "author" in fields:
        box = [200, 500, 880, 44]
        author = c.text(
            "/author", "\u2014 " + fields["author"], box, size=28, weight=700, align="center"
        )
        c.enter(0.8, author, "slide-in", **{"from": "bottom", "by": 20})
    if "role" in fields:
        box = [200, 550, 880, 36]
        c.enter(1.0, c.text("/role", fields["role"], box, size=22, color="dim", align="center"))
    return c.done()


QUOTE = Template(
    "quote",
    "A large quotation, then its author and role.",
    1.5,
    obj(["text"], text=STR, author=STR, role=STR),
    {"text": "It caught the overflow before I did.", "author": "A user"},
    expand,
)

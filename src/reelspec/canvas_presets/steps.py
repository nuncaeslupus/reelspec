"""`steps`: numbered steps appearing one after another."""

from reelspec.canvas_presets.build import Canvas
from reelspec.templates import POS, STR, Json, Template, items_of, obj

ROW_H = 120.0
TOP, BOTTOM = 160.0, 630.0
EVERY = 0.6
MIN_H = 1.0  # too many items: a sliver the overflow check measures (an empty box is hidden)


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    c.title(fields)
    items = fields["items"]
    every = float(fields.get("every", EVERY))
    row = min(ROW_H, (BOTTOM - TOP) / len(items))
    top = TOP + (BOTTOM - TOP - row * len(items)) / 2  # the rows centred in their band
    for k, item in enumerate(items):
        src = f"/items/{k}"
        title, text = (item, None) if isinstance(item, str) else (item["title"], item.get("text"))
        y, t = top + k * row, 0.3 + k * every
        num = c.add(
            src,
            {"type": "text", "text": str(k + 1), "at": [170, y, 90, 60], "size": 44,
             "weight": 800, "font": "heading", "color": "accent", "align": "right"},
        )  # fmt: skip
        c.enter(t, num, "pop-in")
        tsrc = src if isinstance(item, str) else f"{src}/title"
        head = c.text(tsrc, title, [290, y + 8, 820, 44], size=30, weight=700)
        c.enter(t, head, "slide-in", **{"from": "left", "by": 30})
        if text is not None:
            body = c.text(
                f"{src}/text", text, [290, y + 54, 820, max(MIN_H, row - 58)], size=22, color="dim"
            )
            c.enter(t + 0.15, body)
    c.caption(fields, 0.3 + len(items) * every)
    return c.done()


STEPS = Template(
    "steps",
    "Numbered steps appearing one after another.",
    2.0,
    obj(
        ["items"],
        title=STR,
        caption=STR,
        every=POS,
        items=items_of({"anyOf": [STR, obj(["title"], title=STR, text=STR)]}),
    ),
    {"items": ["Install", {"title": "Write a board", "text": "One scene per idea"}, "Render"]},
    expand,
)

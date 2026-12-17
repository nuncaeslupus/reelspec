"""`features`: a grid of feature cards popping in, each with an optional icon."""

import math

from reelspec.canvas_presets.build import Canvas
from reelspec.templates import ICONS, POS, STR, Json, Template, items_of, obj

LEFT, WIDTH, TOP, HEIGHT, GAP = 100.0, 1080.0, 150.0, 480.0, 32.0
CARD_H = 260.0
EVERY = 0.35


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    c.title(fields)
    items = fields["items"]
    cols = int(fields.get("cols", min(len(items), 3)))
    rows = math.ceil(len(items) / cols)
    every = float(fields.get("every", EVERY))
    w = (WIDTH - GAP * (cols - 1)) / cols
    h = min(CARD_H, (HEIGHT - GAP * (rows - 1)) / rows)
    top = TOP + (HEIGHT - rows * h - (rows - 1) * GAP) / 2
    for k, item in enumerate(items):
        src = f"/items/{k}"
        x, y = LEFT + (k % cols) * (w + GAP), top + (k // cols) * (h + GAP)
        card = c.add(src, {"type": "card", "at": [x, y, w, h]})
        c.enter(0.3 + k * every, card, "pop-in")
        dy = 16.0
        if "icon" in item:
            el = {"type": "icon", "name": item["icon"], "color": "accent", "in": card}
            c.add(f"{src}/icon", {**el, "at": [24, 8, 40, 40]}, name=f"{src}/icon")
            dy = 64.0
        c.text(
            f"{src}/title", item["title"], [24, dy, w - 48, 40], size=26, weight=700, parent=card
        )
        if "text" in item:
            box = [24, dy + 44, w - 48, h - dy - 76]
            c.text(f"{src}/text", item["text"], box, size=20, color="dim", parent=card)
    c.caption(fields, 0.3 + len(items) * every)
    return c.done()


FEATURES = Template(
    "features",
    "A grid of feature cards popping in, each with a title, text and optional icon.",
    1.5,
    obj(
        ["items"],
        title=STR,
        caption=STR,
        every=POS,
        cols={"type": "integer", "minimum": 1},
        items=items_of(obj(["title"], title=STR, text=STR, icon={"enum": list(ICONS)})),
    ),
    {"items": [{"title": "Checked", "icon": "check"}, {"title": "Deterministic"}]},
    expand,
)

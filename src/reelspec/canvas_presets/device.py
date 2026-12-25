"""`device`: a screenshot in a phone, tablet or laptop shell, with a title and text."""

from reelspec.canvas_presets.build import Canvas
from reelspec.sizes import length
from reelspec.templates import ASSET, STR, Json, Template, obj, stand_in

# Shell box [w, h] by skin; an unknown skin is E-SKIN (resolve), drawn as a phone meanwhile.
SHELLS = {"ipad": (420, 560), "android-tablet": (420, 560), "laptop": (620, 400)}
PHONE = (280, 560)
DEFAULT_SKIN = "iphone"
H = 720


def expand(fields: Json) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    skin = fields.get("skin", DEFAULT_SKIN)
    sw, sh = SHELLS.get(skin, PHONE)
    k = fields.get("scale", 1)  # size knobs: % of the 1280x720 design space
    w = length(fields.get("width"), 1280, sw) * k
    h = length(fields.get("height"), H, sh) * k
    words = "title" in fields or "text" in fields
    x = 140.0 if words else (1280 - w) / 2
    shell = c.add("/skin", {"type": "frame-device", "skin": skin, "at": [x, (H - h) / 2, w, h]})
    c.enter(0, shell, "slide-in", **{"from": "bottom", "by": 60})
    screen = {"type": "image", "src": fields["screen"], "in": shell, "at": [0, 0, "100%", "100%"]}
    c.add("/screen", screen, src="/screen")
    left, width = x + w + 80, 1280 - (x + w + 80) - 100
    if "title" in fields:
        box = [left, 220, width, 120]
        style: Json = {"size": 44, "weight": 700, "font": "heading"}
        c.enter(0.4, c.text("/title", fields["title"], box, **style))
    if "text" in fields:
        box = [left, 350, width, 160]
        c.enter(0.6, c.text("/text", fields["text"], box, size=26, color="dim"))
    if "caption" in fields:
        box = [140, 660, 1000, 40]
        c.enter(
            0.8, c.text("/caption", fields["caption"], box, size=22, color="dim", align="center")
        )
    return c.done()


DEVICE = Template(
    "device",
    "A screenshot in a phone, tablet or laptop shell (`skin`), with a title and text beside it.",
    1.0,
    obj(["screen"], screen=ASSET, skin=STR, title=STR, text=STR, caption=STR),
    {"screen": stand_in("App", "#2563eb"), "title": "On your phone"},
    expand,
)

"""`shot` and `promo`: ready layouts for store pictures (`reelspec pictures`).

Both are fluid: laid out in the preset's own shape (`Space`), so one scene works as a
1280x800 screenshot, a phone's portrait picture or a 3:1 banner. The screenshot keeps its own
proportions: its frame is sized around it, so nothing is cropped unless the layout says so
(`bleed`, `full`, and a `promo` with a picture). Text sizes come from an estimate of how it
wraps; the page then shrinks what still does not fit, and `check` measures the result.
"""

import unicodedata
from typing import Any

from reelspec.canvas_presets.build import Canvas, Space
from reelspec.templates import STR, Json, Template, obj

SHOT_LAYOUTS = ("top", "bottom", "left", "right", "bleed", "full")
PROMO_LAYOUTS = ("center", "left")
PAD = 44.0
GAP = 30.0
LINE = 1.25  # the text element's line height
TEXT_SHARE = 0.42  # of the height, the most text may take over a screenshot
GLYPH = 0.56  # average width of a bold heading's character, of its size
SUB_GLYPH = 0.5
SUB_GAP = 14.0
DEFAULT_ASPECT = (1280.0, 800.0)  # for a picture whose size cannot be read
NO_SKIN = "none"
Box = tuple[float, float, float, float]
Insets = tuple[float, float, float, float]  # top, right, bottom, left


def _wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in ("W", "F")


def _pieces(text: str) -> list[str]:
    """What a line breaks between: words, and each character of Chinese, Japanese or Korean."""
    spaced = "".join(f" {ch} " if _wide(ch) else ch for ch in text)
    return spaced.split()


def _lines(text: str, size: float, width: float, glyph: float) -> int:
    """Lines `text` wraps to, by a greedy fill of estimated word widths."""
    total = 0
    for para in text.split("\n"):
        room, lines = width, 1
        for word in _pieces(para):
            need = size if len(word) == 1 and _wide(word) else (len(word) + 1) * glyph * size
            if need > room and room < width:
                lines, room = lines + 1, width
            room -= need
        total += lines
    return total


class _Words:
    """A headline and its second line, sized to `width`: the largest headline from `top` down
    to `least` of it that wraps to at most `most` lines and fits `room`. Text that would still be
    taller is marked `_cramped`, an E-OVERFLOW (`canvas`): the picture needs the rest."""

    def __init__(
        self, fields: Json, width: float, top: float, most: int, sub: float, room: float,
        least: float = 0.5,
    ) -> None:  # fmt: skip
        self.fields, self.width = fields, width
        self.size, text = top, fields.get("text", "")
        longest = max((len(w) for w in _pieces(text)), default=0)
        while self.size > top * least and (
            _lines(text, self.size, width, GLYPH) > most
            or longest * GLYPH * self.size > width
            or self._tall(sub) > room
        ):
            self.size -= 2
        self.sub = max(26.0, self.size * sub)
        self.height = self._tall(sub)
        self.cramped = self.height > room
        self.height = min(self.height, room)

    def _tall(self, sub: float) -> float:
        """Both texts' height with the headline at `size`."""
        text, second = self.fields.get("text", ""), max(26.0, self.size * sub)
        tall = _lines(text, self.size, self.width, GLYPH) * self.size * LINE if text else 0.0
        if "sub" in self.fields:
            tall += _lines(self.fields["sub"], second, self.width, SUB_GLYPH) * second * LINE
            tall += SUB_GAP if text else 0
        return tall

    def draw(self, c: Canvas, x: float, y: float, align: str) -> None:
        if not self.height:
            return
        box: Json = {"type": "stack", "gap": SUB_GAP, "justify": "center", "align": "stretch"}
        at = [round(v, 2) for v in (x, y, self.width, self.height + 4)]
        if self.cramped:
            box["_cramped"] = True
        longest = max(("text", "sub"), key=lambda k: len(self.fields.get(k, "")))
        parent = c.add(f"/{longest}", {**box, "at": at})
        rows: list[tuple[str, Json]] = [
            ("text", {"size": self.size, "weight": 700, "font": "heading"}),
            ("sub", {"size": round(self.sub, 1), "color": "dim"}),
        ]
        for name, style in rows:
            if name in self.fields:
                el: Json = {"type": "text", "text": self.fields[name], "in": parent, "align": align}
                el["_wrap"] = True
                c.add(f"/{name}", {**el, **style}, text=f"/{name}")


def _skin(name: str) -> Json:
    """A built-in skin with what it extends; {} for a project's (its frame is guessed)."""
    from reelspec.elements_frames import _skins  # it imports the element registry

    skins = _skins()
    out: Json = {}
    seen: set[str] = set()
    while name in skins and name not in seen:
        seen.add(name)
        out = {**skins[name], **out}
        name = str(out.get("extends", ""))
    return out


def _frame(fields: Json, size: tuple[float, float], phone: str) -> tuple[str, str, Insets]:
    """(element type, skin, what the frame adds on each side) for a screenshot of `size`."""
    portrait = size[1] > 1.2 * size[0]
    fallback = "chrome" if "url" in fields else phone if portrait else "macos-light"
    name = fields.get("skin", fallback)
    if name == NO_SKIN:
        return "image", name, (0, 0, 0, 0)
    skin = _skin(name)
    kind = skin.get("kind") or ("browser" if "url" in fields else "window")
    if kind == "device":
        b = float(skin.get("bezel", 10))
        return "frame-device", name, (b, b, b + float(skin.get("base", 0)), b)
    if kind == "browser":
        bar = _skin(str(skin.get("os", "macos-light"))).get("titlebar", {})
        tabs = bar.get("height", 28) if bar.get("status") else max(bar.get("height", 28), 34)
        top = (0 if skin.get("tabs") == "none" else tabs) + skin.get("toolbar", 38)
    else:
        top = skin.get("titlebar", {}).get("height", 28)
    return f"frame-{kind}", name, (float(top) + 2, 1, 1, 1)


# A screenshot taller than this many widths is a page, not a screen, by its px across: phones of
# 1200 px and more stop at 21:9, while a popup or side panel is narrow and may be taller.
TALL, TALL_NARROW, NARROW = 2.34, 3.0, 1200
PHONE = 1.6  # a picture taller than this many widths is a phone's


class _Shot:
    """The framed screenshot, sized around the picture's own proportions."""

    def __init__(self, fields: Json, space: Space) -> None:
        self.fields, self.space = fields, space
        self.known = space.picture(fields["image"], fields.get("trim") == "auto")
        self.size = self.known or DEFAULT_ASPECT
        self.type, self.skin, self.inset = _frame(fields, self.size, space.phone)
        # A laptop's lid is 86% of the frame's width (frames.js), so its sides scale.
        self.lid = 0.86 if _skin(self.skin).get("base") else 1.0

    def height(self, width: float) -> float:
        """The frame's height when it is `width` wide."""
        top, right, bottom, left = self.inset
        return (width * self.lid - left - right) * self.size[1] / self.size[0] + top + bottom

    def fit(self, w: float, h: float) -> tuple[float, float]:
        """The largest frame within w x h."""
        top, right, bottom, left = self.inset
        inner = (h - top - bottom) * self.size[0] / self.size[1]
        return (
            (w, self.height(w)) if self.height(w) <= h else ((inner + left + right) / self.lid, h)
        )

    def draw(self, c: Canvas, box: Box, bleed: bool = False) -> None:
        el: Json = {"type": self.type, "src": self.fields["image"]}
        el["at"] = [round(v, 2) for v in box]
        if self.type == "image":
            el |= {"radius": 12, "fit": "cover"}
        else:
            el["skin"] = self.skin
            el |= {k: self.fields[k] for k in ("title", "url", "trim") if k in self.fields}
            if self.type != "frame-browser":
                el.pop("url", None)
            if self.type == "frame-device":
                el.pop("title", None)
        if bleed:
            el["_bleed"] = True
        elif self.size[1] > (TALL if self.size[0] >= NARROW else TALL_NARROW) * self.size[0]:
            el["_shape"] = "tall"  # whole, it is a sliver (E-PICTURE-SHAPE, `pictures`)
        elif self.space.h > PHONE * self.space.w and self.size[0] > 1.2 * self.size[1]:
            el["_shape"] = "wide"  # W-PICTURE-SHAPE
        self.note(el, box[2] * self.lid - self.inset[1] - self.inset[3])
        c.add("/image", el, src="/image", skin="/skin")

    def note(self, el: Json, width: float) -> None:
        """`_shown`: picture px across, and the px it is drawn at (W-BLURRY, `pictures`)."""
        if self.known and not str(self.fields["image"]).lower().endswith(".svg"):
            el["_shown"] = [self.known[0], round(width * self.space.scale), "image"]


def shot(fields: Json, space: Space) -> tuple[Json, list[dict[str, str]]]:
    c, pic = Canvas(), _Shot(fields, space)
    w, h = space.w, space.h
    pad, end, portrait = max(PAD, space.margin), max(PAD, space.ends + 4), h >= w
    layout = fields.get("layout", "top")
    if portrait and layout in ("left", "right"):
        layout = "top"  # no room beside it
    if layout == "full":
        words = _Words(fields, w - 2 * pad, 48, 2, 0.55, h * TEXT_SHARE)
        y = words.height + GAP + max(GAP, space.ends) if words.height else 0.0
        words.draw(c, pad, max(GAP, space.ends), "center")
        el: Json = {"type": "image", "src": fields["image"], "fit": "cover", "focal": [0.5, 0]}
        el["at"] = [0, round(y, 2), w, round(h - y, 2)]
        pic.note(el, max(w, (h - y) * pic.size[0] / pic.size[1]))
        c.add("/image", el, src="/image")
        return c.done((w, h))
    if layout in ("left", "right"):
        words = _Words(fields, w * 0.29, 54, 4, 0.48, h - 2 * end)
        beside = words.width + GAP * 1.4 if words.height else 0.0
        fw, fh = pic.fit(w - 2 * pad - beside, h - 2 * end)
        x = (w - beside - fw) / 2  # both, centred together
        words.draw(c, x if layout == "left" else x + fw + beside - words.width,
                   (h - words.height) / 2, "left")  # fmt: skip
        pic.draw(c, (x + beside if layout == "left" else x, (h - fh) / 2, fw, fh))
        return c.done((w, h))
    words = _Words(
        fields,
        min(w - 2 * pad, 1040),
        72 if portrait else 56,
        3 if portrait else 2,
        0.5,
        h * TEXT_SHARE,
    )
    over = words.height + GAP if words.height else 0.0
    left = (w - words.width) / 2
    wide = w - 2 * pad
    if layout == "bleed" and end + over + pic.height(wide) > h + 24:
        words.draw(c, left, end, "center")
        pic.draw(c, (pad, end + over, wide, pic.height(wide)), bleed=True)
        return c.done((w, h))
    fw, fh = pic.fit(wide, h - 2 * end - over)
    y = (h - over - fh) / 2  # text and frame, centred together
    if layout == "bottom":
        pic.draw(c, ((w - fw) / 2, y, fw, fh))
        words.draw(c, left, y + fh + GAP, "center")
    else:
        words.draw(c, left, y, "center")
        pic.draw(c, ((w - fw) / 2, y + over, fw, fh))
    return c.done((w, h))


def promo(fields: Json, space: Space) -> tuple[Json, list[dict[str, str]]]:
    c = Canvas()
    w, h = space.w, space.h
    pad, end = max(PAD * 1.7, space.margin), max(PAD * 1.7, space.ends)
    portrait = h >= w
    has_picture = "image" in fields
    beside = has_picture and not portrait
    layout = fields.get("layout", "left" if beside else "center")
    if beside:
        layout = "left"
    width = w * 0.44 - pad if beside else w - 2 * pad
    logo, known, lw, lh = fields.get("logo"), None, 0.0, 0.0
    if logo is not None:
        known = space.picture(logo)
        size = known or (1.0, 1.0)
        top = min(150, h * 0.12) if has_picture and portrait else 150
        k = min(top / size[1], width * 0.8 / size[0])
        lw, lh = size[0] * k, size[1] * k
    gap = GAP * 0.8 if logo is not None else 0.0
    room = (h / 2 if has_picture and portrait else h - end) - end - lh - gap
    least = 0.35 if has_picture and portrait else 0.5  # a logo, words and a picture stacked
    words = _Words(fields, width, 128, 3 if beside or portrait else 2, 0.36, room, least)
    block = lh + gap + words.height
    y = end if has_picture and portrait else max(end, (h - block) / 2)
    if has_picture:
        pic = _Shot(fields, space)
        if portrait:
            wide = w - 2 * pad
            pic.draw(c, (pad, y + block + GAP, wide, pic.height(wide)), bleed=True)
        else:
            tall = pic.size[1] > pic.size[0]
            wide = w * (0.26 if tall else 0.6)
            pic.draw(c, (w * (0.62 if tall else 0.5), h * 0.16, wide, pic.height(wide)), bleed=True)
    if logo is not None:
        x = pad if layout == "left" else (w - lw) / 2
        at = [round(v, 2) for v in (x, y, lw, lh)]
        el: Json = {"type": "image", "src": logo, "fit": "contain", "at": at}
        if known and not str(logo).lower().endswith(".svg"):
            el["_shown"] = [size[0], round(lw * space.scale), "logo"]
        c.add("/logo", el, src="/logo")
    words.draw(c, pad, y + lh + gap, layout)
    return c.done((w, h))


def _still(fn: Any) -> Any:
    return lambda fields: fn(fields, Space())


_FRAME = {
    "image": {**STR, "description": "The screenshot (PNG, JPEG or WebP)."},
    "skin": {
        **STR,
        "description": "Any window, browser or device skin, or `none` for no frame."
        " Default: chrome with a `url`, a phone for a portrait picture, else macos-light.",
    },
    "url": {**STR, "description": "Shown in a browser frame's address field."},
    "title": {**STR, "description": "Shown in the frame's title bar or tab."},
    "trim": {"enum": ["auto", "none"], "description": "auto: cut the shot's own window bars."},
}
SHOT = Template(
    "shot",
    "A store screenshot: a headline with your screenshot in a frame, fitted to any picture size.",
    0.1,
    obj(
        ["image"],
        text=STR,
        sub=STR,
        layout={
            "enum": list(SHOT_LAYOUTS),
            "description": "Where the text goes: top (default), bottom, left or right (top on a"
            " portrait picture); bleed: the frame runs off the bottom edge; full: the screenshot"
            " edge to edge without a frame.",
        },
        **_FRAME,
    ),
    {"image": "shot.png", "text": "Everything in one place"},
    _still(shot),
    shot,
)
PROMO = Template(
    "promo",
    "A store tile or banner: logo, name and tagline, with an optional screenshot beside them.",
    0.1,
    obj(
        ["text"],
        text=STR,
        sub=STR,
        logo={**STR, "description": "The logo or icon file (SVG or PNG)."},
        layout={
            "enum": list(PROMO_LAYOUTS),
            "description": "center (default) or left; always left beside an `image`.",
        },
        **_FRAME,
    ),
    {"text": "tidyup", "sub": "A messy folder, sorted in one click"},
    _still(promo),
    promo,
)

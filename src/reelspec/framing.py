"""`reelspec frame`: trim a screenshot's native window chrome, optionally re-skin it.

`content_box` finds the content in two steps, on the full-size image (errors stay in px):

1. Edges: strip outer lines (rows, columns) that are near-uniform and either the desktop's
   colour (the corners' colour, when a uniform row ends that margin at the top) or a
   border, a line that differs from the next one inward (at most `BORDER` such lines a
   side). Transparent pixels (a shadow, rounded corners) are
   not counted, and the box starts as the bounding box of the opaque ones.
2. Top chrome, in the top `BAND` of the window: content starts below the first separator,
   a run of at most `SEPARATOR` uniform rows that differs from the rows on both sides, after
   at least one busy row (controls, a title). Without one, it starts at the first row whose
   colour differs from the title bar's, when a plain row of the title bar's colour precedes
   it; else nothing is trimmed at the top.

`reskin` draws a window or terminal skin's title bar and border around the content, with
generic shapes only (as `runtime/elements/frames.js`).
"""

import argparse
import re
import sys
import warnings
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, UnidentifiedImageError, features

Box = tuple[int, int, int, int]  # x, y, w, h
RGB = tuple[int, int, int]
TOL = 8  # max channel difference for "the same colour"
UNIFORM = 0.97  # share of a line's opaque pixels at its dominant colour
OPAQUE = 250
BORDER = 3
BAND = 0.4
SEPARATOR = 3
PIXELS = 25_000_000  # the largest screenshot analysed
ORIENTATION = 0x0112  # EXIF tag; 5 to 8 are quarter turns
# What opening or decoding an unusable picture raises (`load`, then any use of the image).
BAD_IMAGE = (
    OSError, SyntaxError, ValueError,
    Image.DecompressionBombError, Image.DecompressionBombWarning,
)  # fmt: skip


def load(path: Path) -> Image.Image:
    """The picture at `path`, opened lazily; Pillow's bomb warning is an error, and so is a
    picture over `PIXELS` (DecompressionBombError)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        image = Image.open(path)
    w, h = image.size
    if w * h > PIXELS:
        image.close()
        raise Image.DecompressionBombError(f"{w}x{h} px is over the {PIXELS // 10**6} MP limit")
    return image


def any_size(path: Path) -> Image.Image:
    """The picture at `path`, opened lazily, up to Pillow's own limit instead of `PIXELS`."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", Image.DecompressionBombWarning)
        return Image.open(path)


def broken(path: Path) -> str:
    """Why the file at `path` cannot be drawn whole as a picture; empty when it can. The
    browser draws such a file as a hole, or as the part it has."""
    ext = path.suffix.lower()
    if ext == ".svg":
        text = path.read_text(encoding="utf-8", errors="replace")
        return (
            "" if re.search(r"</(\w+:)?svg\s*>|<(\w+:)?svg\b[^>]*/>", text) else "no complete <svg>"
        )
    if ext == ".avif" and not features.check("avif"):
        return ""  # the browser draws it; this Pillow cannot tell
    try:
        with warnings.catch_warnings(), any_size(path) as image:
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image.load()
    except UnidentifiedImageError:
        return "not a picture file"  # Pillow's message holds the full path
    except BAD_IMAGE as exc:
        return str(exc)
    return ""


def upright(image: Image.Image) -> tuple[int, int]:
    """[w, h] px of `image` as a browser shows it: turned as its EXIF note says."""
    w, h = image.size
    return (h, w) if image.getexif().get(ORIENTATION, 1) >= 5 else (w, h)


class _Lines:
    """Pixel access by row and column, one line at a time (no per-pixel copy of the image);
    None for transparent pixels."""

    def __init__(self, image: Image.Image) -> None:
        self.rgba = image if image.mode == "RGBA" else image.convert("RGBA")
        self.w, self.h = self.rgba.size

    def _bytes(self, x0: int, y0: int, x1: int, y1: int) -> bytes:
        return self.rgba.crop((x0, y0, x1, y1)).tobytes()

    def row(self, y: int, x0: int, x1: int) -> list[RGB | None]:
        return _pixels(self._bytes(x0, y, x1, y + 1))

    def col(self, x: int, y0: int, y1: int) -> list[RGB | None]:
        return _pixels(self._bytes(x, y0, x + 1, y1))

    def opaque(self, x0: int, y0: int, x1: int, y1: int) -> bool:
        """Any opaque pixel in the rectangle (a row or column)."""
        return max(self._bytes(x0, y0, x1, y1)[3::4], default=0) >= OPAQUE


def _pixels(data: bytes) -> list[RGB | None]:
    return [
        None if data[i + 3] < OPAQUE else (data[i], data[i + 1], data[i + 2])
        for i in range(0, len(data), 4)
    ]


def _same(a: RGB | None, b: RGB | None) -> bool:
    return (
        a is not None
        and b is not None
        and max(abs(p - q) for p, q in zip(a, b, strict=True)) <= TOL
    )


def _line(pixels: list[RGB | None]) -> tuple[bool, RGB | None]:
    """(uniform, dominant colour) of a line's opaque pixels."""
    seen = [p for p in pixels if p is not None]
    if not seen:
        return True, None
    counts: dict[RGB, int] = {}
    for p in seen:
        counts[p] = counts.get(p, 0) + 1
    top = max(counts, key=counts.__getitem__)
    near = sum(n for c, n in counts.items() if _same(c, top))
    return near >= UNIFORM * len(seen), top


def _opaque_box(lines: _Lines) -> list[int]:
    w, h = lines.w, lines.h
    y0 = next((y for y in range(h) if lines.opaque(0, y, w, y + 1)), None)
    if y0 is None:
        return [0, 0, w, h]
    y1 = next(y for y in reversed(range(h)) if lines.opaque(0, y, w, y + 1)) + 1
    x0 = next(x for x in range(w) if lines.opaque(x, y0, x + 1, y1))
    x1 = next(x for x in reversed(range(w)) if lines.opaque(x, y0, x + 1, y1)) + 1
    return [x0, y0, x1, y1]


def _strip_edges(lines: _Lines, box: list[int]) -> list[int]:
    corners = {lines.row(y, x, x + 1)[0] for x in (0, lines.w - 1) for y in (0, lines.h - 1)}
    desk = next(iter(corners)) if len(corners) == 1 else None
    first = next(
        (y for y in range(lines.h) if not _same(_line(lines.row(y, 0, lines.w))[1], desk)), 0
    )
    edge = [None if _same(p, desk) else p for p in lines.row(first, 0, lines.w)]
    if desk is not None and not _line(edge)[0]:
        desk = None  # a margin ends at a window's uniform top edge, not at busy content
    borders = [0, 0, 0, 0]

    def line(side: int, depth: int) -> list[RGB | None]:
        x0, y0, x1, y1 = box
        if side == 0:
            return lines.row(y0 + depth, x0, x1)
        if side == 1:
            return lines.row(y1 - 1 - depth, x0, x1)
        if side == 2:
            return lines.col(x0 + depth, y0, y1)
        return lines.col(x1 - 1 - depth, y0, y1)

    changed = True
    while changed:
        changed = False
        for side in range(4):
            if box[2] - box[0] < 3 or box[3] - box[1] < 3:
                return box
            uniform, colour = _line(line(side, 0))
            if not uniform or colour is None:
                continue
            border = not _same(colour, _line(line(side, 1))[1])
            if not (_same(colour, desk) or (border and borders[side] < BORDER)):
                continue
            borders[side] += border and not _same(colour, desk)
            if side == 0:
                box[1] += 1
            elif side == 1:
                box[3] -= 1
            elif side == 2:
                box[0] += 1
            else:
                box[2] -= 1
            changed = True
    return box


def _content_top(lines: _Lines, box: list[int]) -> int:
    x0, y0, x1, y1 = box
    end = min(y1, y0 + max(int((y1 - y0) * BAND), 2))
    rows = [_line(lines.row(y, x0, x1)) for y in range(y0, min(y1, end + 1))]
    busy = False
    y = 0
    while y < len(rows) - 1:
        uniform, colour = rows[y]
        if not uniform:
            busy = True
            y += 1
            continue
        run = y
        while run + 1 < len(rows) and rows[run + 1][0] and _same(rows[run + 1][1], colour):
            run += 1
        after = run + 1
        if (
            busy
            and y > 0
            and after < len(rows)
            and run - y + 1 <= SEPARATOR
            and not _same(colour, rows[y - 1][1])
            and not _same(colour, rows[after][1])
        ):
            return y0 + after
        y = after
    title = rows[0][1]
    busy = False
    for i, (uniform, colour) in enumerate(rows):
        if not _same(colour, title):  # the title bar ends on a plain row, after its controls
            return y0 + i if busy and rows[i - 1][0] else y0
        busy = busy or not uniform
    return y0


def content_box(image: Image.Image) -> Box:
    """The screenshot's content box (x, y, w, h), without the native chrome around it."""
    lines = _Lines(image)
    box = _strip_edges(lines, _opaque_box(lines))
    top = _content_top(lines, box)
    return box[0], top, box[2] - box[0], box[3] - top


def trim(image: Image.Image) -> Image.Image:
    """The screenshot's content (see `content_box`)."""
    x, y, w, h = content_box(image)
    return image.crop((x, y, x + w, y + h))


def _controls(d: ImageDraw.ImageDraw, skin: dict[str, Any], w: int, h: int) -> None:
    ctl = skin["titlebar"].get("controls")
    if not ctl:
        return
    ink, line, mid = skin["colors"]["ink"], skin["colors"]["line"], h // 2
    if ctl["shape"] == "circle":
        for i, colour in enumerate(ctl["colors"]):
            x = 13 + 20 * i if ctl["side"] == "left" else w - 13 - 20 * (3 - i)
            d.ellipse((x, mid - 6, x + 12, mid + 6), fill=colour)
        return
    step = 30 if ctl["shape"] == "round" else round(h * 1.4)
    for i in range(3):
        cx = w - step * (3 - i) + step // 2
        if ctl["shape"] == "round":
            d.ellipse((cx - 11, mid - 11, cx + 11, mid + 11), fill=line)
        if i == 0:
            d.line((cx - 3, mid, cx + 3, mid), fill=ink)
        elif i == 1:
            d.rectangle((cx - 3, mid - 3, cx + 3, mid + 3), outline=ink)
        else:
            d.line((cx - 3, mid - 3, cx + 3, mid + 3), fill=ink)
            d.line((cx - 3, mid + 3, cx + 3, mid - 3), fill=ink)


def reskin(content: Image.Image, skin: dict[str, Any]) -> Image.Image:
    """`content` in a window or terminal `skin`: a 1 px border, a title bar and its line."""
    cw, ch = content.size
    bar, colors = skin["titlebar"]["height"], skin["colors"]
    w, h = cw + 2, bar + ch + 2
    out = Image.new("RGBA", (w, h), colors["chrome"])
    d = ImageDraw.Draw(out)
    d.line((0, bar, w, bar), fill=colors["line"])
    out.paste(content.convert("RGBA"), (1, bar + 1))
    _controls(d, skin, w, bar)
    d.rounded_rectangle((0, 0, w - 1, h - 1), skin.get("radius", 0), outline=colors["line"])
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), skin.get("radius", 0), fill=255)
    out.putalpha(mask)
    return out


def add_parser(sub: Any) -> None:
    """The `frame` verb."""
    frame = sub.add_parser("frame", help="trim a screenshot's window chrome; --skin re-frames it")
    frame.add_argument("image", type=Path, help="screenshot (PNG, JPEG)")
    frame.add_argument("-o", type=Path, required=True, metavar="FILE.png")
    frame.add_argument("--skin", help="window or terminal skin to draw around the content")


def run(args: argparse.Namespace) -> int:
    """Exit 0 when written; 2 for an unreadable image or a skin that is no window skin."""
    from reelspec.elements_frames import _skins

    skin = None
    if args.skin is not None:
        skins = _skins()
        ok = [n for n, e in skins.items() if e["kind"] in ("window", "terminal")]
        if args.skin not in ok:
            print(f"reelspec: --skin {args.skin!r}: window skins: {', '.join(ok)}", file=sys.stderr)
            return 2
        skin = skins[args.skin]
    try:
        with load(args.image) as image:
            x, y, w, h = content_box(image)
            out = image.crop((x, y, x + w, y + h))
    except BAD_IMAGE as exc:
        print(f"reelspec: {args.image}: {exc}", file=sys.stderr)
        return 2
    if skin is not None:
        out = reskin(out, skin)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    out.save(args.o)
    print(f"wrote {args.o} (content {w}x{h} at {x},{y})", file=sys.stderr)
    return 0

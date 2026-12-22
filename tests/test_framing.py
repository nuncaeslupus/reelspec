"""`reelspec frame` and `frame-*` `src` + `trim: auto` (`framing.py`, spec section 5, v0.4).

The four fixture screenshots are drawn here, each with a known content box: a macOS window
with a transparent shadow, a Windows window cropped tight (no separator under the title
bar), a GNOME window with a header bar and list rules in its content, and a browser
window on a desktop margin. Gate: `frame_trim_error_px <= 2`, the largest distance between
a found content edge and the known one.
"""

import base64
import io
import json
import random
import tracemalloc
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from reelspec import framing, timeline
from reelspec.cli import main
from reelspec.resolve import resolve
from reelspec.runtime import Session

Box = tuple[int, int, int, int]  # x, y, w, h
WHITE = (255, 255, 255)


def _content(w: int, h: int, seed: int, nav: tuple[int, int, int] | None) -> Image.Image:
    """A busy app or page: an optional nav band, text-like bars, a picture block."""
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h), WHITE)
    d = ImageDraw.Draw(im)
    top = 0
    if nav:
        d.rectangle((0, 0, w - 1, 39), fill=nav)
        d.rectangle((16, 14, 90, 25), fill=WHITE)
        top = 40
    for y in range(top + 24, h - 40, 22):
        d.rectangle((24, y, 24 + rnd.randint(120, w // 2), y + 8), fill=(40, 44, 52))
    d.rectangle((w - 260, top + 30, w - 30, top + 170), fill=(90, 160, 220))
    return im


def _shadowed(win: Image.Image, margin: int, radius: int) -> Image.Image:
    """`win` with rounded corners on a transparent margin with a soft shadow."""
    w, h = win.size
    out = Image.new("RGBA", (w + 2 * margin, h + 2 * margin), (0, 0, 0, 0))
    shadow = Image.new("L", out.size, 0)
    ImageDraw.Draw(shadow).rectangle((margin, margin + 8, margin + w, margin + h + 8), fill=120)
    out.putalpha(shadow.filter(ImageFilter.GaussianBlur(margin // 3)))
    mask = Image.new("L", win.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    out.paste(win, (margin, margin), mask)
    return out


def _macos() -> tuple[Image.Image, Box]:
    cw, ch, bar = 900, 560, 28
    win = Image.new("RGB", (cw, bar + 1 + ch), (236, 236, 236))
    d = ImageDraw.Draw(win)
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        x = 14 + 20 * i
        d.ellipse((x, 8, x + 12, 20), fill=c)
    d.rectangle((cw // 2 - 50, 10, cw // 2 + 50, 18), fill=(80, 80, 80))
    d.line((0, bar, cw, bar), fill=(208, 208, 208))
    side = _content(cw, ch, 1, None)
    ImageDraw.Draw(side).rectangle((0, 0, 199, ch - 1), fill=(240, 240, 240))
    win.paste(side, (0, bar + 1))
    return _shadowed(win, 40, 10), (40, 40 + bar + 1, cw, ch)


def _windows() -> tuple[Image.Image, Box]:
    cw, ch, bar = 1000, 600, 32
    im = Image.new("RGB", (cw + 2, bar + ch + 2), (214, 214, 214))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, cw, bar), fill=(243, 243, 243))
    d.rectangle((12, 12, 120, 20), fill=(27, 27, 27))
    for i in range(3):  # minimise, maximise, close glyphs in 46 px buttons
        x = cw - 46 * (3 - i) + 18
        d.rectangle((x, 12, x + 10, 22), outline=(27, 27, 27))
    im.paste(_content(cw, ch, 2, (15, 108, 189)), (1, bar + 1))
    return im, (1, bar + 1, cw, ch)


def _gnome() -> tuple[Image.Image, Box]:
    cw, ch, bar = 800, 500, 46
    win = Image.new("RGB", (cw, bar + 1 + ch), (235, 235, 235))
    d = ImageDraw.Draw(win)
    for i in range(3):  # round buttons on the right
        x = cw - 40 * (3 - i)
        d.ellipse((x, 12, x + 22, 34), fill=(205, 199, 194))
    d.rectangle((cw // 2 - 60, 19, cw // 2 + 60, 27), fill=(46, 52, 54))
    d.line((0, bar, cw, bar), fill=(205, 199, 194))
    body = Image.new("RGB", (cw, ch), (250, 250, 250))
    bd = ImageDraw.Draw(body)
    for y in range(48, ch, 48):  # list rows with full-width rules
        bd.line((0, y, cw, y), fill=(220, 220, 220))
        bd.rectangle((20, y - 30, 300, y - 20), fill=(46, 52, 54))
    win.paste(body, (0, bar + 1))
    return _shadowed(win, 30, 12), (30, 30 + bar + 1, cw, ch)


def _browser() -> tuple[Image.Image, Box]:
    cw, ch, tabs, tool, m = 1100, 620, 34, 38, 24
    im = Image.new("RGB", (cw + 2 + 2 * m, tabs + tool + ch + 3 + 2 * m), (59, 110, 165))
    d = ImageDraw.Draw(im)
    x0, y0 = m + 1, m + 1
    d.rectangle((m, m, m + cw + 1, m + tabs + tool + ch + 2), fill=(214, 214, 214))
    d.rectangle((x0, y0, x0 + cw - 1, y0 + tabs - 1), fill=(243, 243, 243))
    d.rounded_rectangle((x0 + 8, y0 + 6, x0 + 188, y0 + tabs + 4), 10, fill=WHITE)
    d.rectangle((x0 + 20, y0 + 16, x0 + 120, y0 + 23), fill=(27, 27, 27))
    t = y0 + tabs
    d.rectangle((x0, t, x0 + cw - 1, t + tool - 1), fill=WHITE)
    for i in range(3):
        d.ellipse((x0 + 12 + 22 * i, t + 12, x0 + 26 + 22 * i, t + 26), outline=(27, 27, 27))
    d.rounded_rectangle((x0 + 90, t + 6, x0 + cw - 12, t + 31), 12, fill=(243, 243, 243))
    d.rectangle((x0 + 110, t + 15, x0 + 300, t + 22), fill=(27, 27, 27))
    d.line((x0, t + tool, x0 + cw - 1, t + tool), fill=(214, 214, 214))
    im.paste(_content(cw, ch, 4, None), (x0, t + tool + 1))
    return im, (x0, t + tool + 1, cw, ch)


FIXTURES: dict[str, Callable[[], tuple[Image.Image, Box]]] = {
    "macos": _macos,
    "windows": _windows,
    "gnome": _gnome,
    "browser": _browser,
}


def _error(found: Box, known: Box) -> int:
    fx, fy, fw, fh = found
    kx, ky, kw, kh = known
    return max(abs(fx - kx), abs(fy - ky), abs(fx + fw - kx - kw), abs(fy + fh - ky - kh))


def test_frame_trims_fixture_windows() -> None:
    errors = {}
    for name, make in FIXTURES.items():
        image, known = make()
        errors[name] = _error(framing.content_box(image), known)
    print(f"frame_trim_error_px = {max(errors.values())} {errors}")
    assert max(errors.values()) <= 2, errors


def test_plain_content_is_kept_whole() -> None:
    # a page screenshot with no chrome at all: nothing to trim
    image = _content(400, 300, 5, None)
    assert framing.content_box(image) == (0, 0, 400, 300)


def test_frame_cli_trims_and_reskins(tmp_path: Path) -> None:
    image, (x, y, w, h) = _windows()
    src, out = tmp_path / "in.png", tmp_path / "out.png"
    image.save(src)
    assert main(["frame", str(src), "-o", str(out)]) == 0
    with Image.open(out) as trimmed:
        assert trimmed.size == (w, h)
        assert trimmed.convert("RGB").getpixel((5, 5)) == (15, 108, 189)
    skinned = tmp_path / "skinned.png"
    assert main(["frame", str(src), "-o", str(skinned), "--skin", "macos-dark"]) == 0
    with Image.open(skinned) as framed:
        rgba = framed.convert("RGBA")
        assert framed.size == (w + 2, h + 28 + 2)
        assert rgba.getchannel("A").getpixel((0, 0)) == 0  # rounded corner
        assert rgba.getpixel((w // 2, 5)) == (0x2D, 0x2D, 0x2F, 255)  # the skin's chrome
        assert rgba.getpixel((10, 28 + 1 + 5)) == (15, 108, 189, 255)  # the content
    assert main(["frame", str(src), "-o", str(skinned), "--skin", "chrome"]) == 2
    assert main(["frame", str(tmp_path / "missing.png"), "-o", str(skinned)]) == 2


def _decoded(asset: Any) -> Image.Image:
    head, payload = asset["src"].split(",", 1)
    assert head == "data:image/png;base64"
    return Image.open(io.BytesIO(base64.b64decode(payload)))


@pytest.mark.parametrize("trim", ["auto", None])
def test_frame_element_src_trim_auto(tmp_path: Path, trim: str | None) -> None:
    image, (_, _, w, h) = _macos()
    image.save(tmp_path / "shot.png")
    el: dict[str, Any] = {"type": "frame-window", "id": "w", "at": [20, 20, 600, 400]}
    el["src"] = "shot.png"
    if trim:
        el["trim"] = trim
    canvas = {"size": [640, 440], "elements": [el]}
    board = {"version": 1, "title": "f", "scenes": [{"canvas": canvas, "dur": 1}]}
    out = resolve(board, tmp_path)
    assert out.ok, out.findings
    drawn = out.board["scenes"][0]["canvas"]["elements"][0]["src"]
    assert _decoded(drawn).size == ((w, h) if trim else image.size)


@pytest.mark.parametrize("name", ["shot.png", "shot.bin", "shot"])
def test_frame_element_trim_reports_unreadable_image(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("not a picture")
    el = {"type": "frame-window", "id": "w", "at": [0, 0, 600, 400], "src": name}
    el["trim"] = "auto"
    canvas = {"size": [640, 440], "elements": [el]}
    board = {"version": 1, "title": "f", "scenes": [{"canvas": canvas, "dur": 1}]}
    found = [(f.code, f.pointer) for f in resolve(board, tmp_path).findings]
    assert found == [("E-ASSET", "/scenes/0/canvas/elements/0/src")]


def test_frame_window_draws_its_screenshot(tmp_path: Path) -> None:
    Image.new("RGB", (300, 200), (255, 0, 0)).save(tmp_path / "shot.png")
    el = {"type": "frame-window", "id": "w", "at": [20, 20, 300, 229], "src": "shot.png"}
    canvas = {"size": [340, 270], "elements": [el]}
    board = {"version": 1, "title": "f", "scenes": [{"canvas": canvas, "dur": 0.5}]}
    out = resolve(board, tmp_path)
    assert out.ok, out.findings
    with Session((340, 270)) as session:
        timeline.load(session, out.board)
        session.seek(0.2)
        png = session.screenshot("png")
    with Image.open(io.BytesIO(png)) as im:
        assert im.convert("RGB").getpixel((170, 150)) == (255, 0, 0)  # the content box
        assert im.convert("RGB").getpixel((170, 30)) != (255, 0, 0)  # the title bar


def _png_header(w: int, h: int) -> bytes:
    """A PNG that declares w x h px and holds no pixel data (enough for Image.open)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data).to_bytes(4, "big")
        return len(data).to_bytes(4, "big") + kind + data + crc

    ihdr = w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 6, 0, 0, 0])
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IEND", b"")


def _trim_findings(base: Path, src: str, trim: str | None = "auto") -> list[tuple[str, str]]:
    el = {"type": "frame-window", "id": "w", "at": [0, 0, 600, 400], "src": src}
    if trim:
        el["trim"] = trim
    canvas = {"size": [640, 440], "elements": [el]}
    board = {"version": 1, "title": "f", "scenes": [{"canvas": canvas, "dur": 1}]}
    return [(f.code, f.pointer) for f in resolve(board, base).findings]


SRC = "/scenes/0/canvas/elements/0/src"


@pytest.mark.parametrize("limit", [None, 100, 300])
def test_oversized_image_is_E_ASSET(tmp_path: Path, monkeypatch: Any, limit: int | None) -> None:
    """Over the 25 MP cap, or Pillow's bomb limit (error and warning): E-ASSET, exit 2."""
    if limit is None:
        (tmp_path / "shot.png").write_bytes(_png_header(6000, 6000))  # 36 MP, under Pillow's
        with pytest.raises(Image.DecompressionBombError, match="25 MP"):
            framing.load(tmp_path / "shot.png")
    else:
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", limit)  # 400 px: over 2x / over 1x
        Image.new("RGB", (20, 20), WHITE).save(tmp_path / "shot.png")
    assert _trim_findings(tmp_path, "shot.png") == [("E-ASSET", SRC)]
    out = tmp_path / "out.png"
    assert main(["frame", str(tmp_path / "shot.png"), "-o", str(out)]) == 2
    assert not out.exists()


def test_content_box_memory_is_lines_not_pixels() -> None:
    """No per-pixel Python objects: traced memory stays far below one byte per pixel."""
    image, known = _macos()
    image.load()
    tracemalloc.start()
    try:
        found = framing.content_box(image)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert _error(found, known) <= 2
    w, h = image.size
    assert peak < w * h // 4, peak


@pytest.mark.parametrize("src", ["page.svg", "page.html", "notes.txt"])
@pytest.mark.parametrize("trim", ["auto", None])
def test_frame_src_must_be_raster(tmp_path: Path, src: str, trim: str | None) -> None:
    (tmp_path / src).write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    assert _trim_findings(tmp_path, src, trim) == [("E-ASSET", SRC)]


def test_box_target_on_trimmed_frame(tmp_path: Path) -> None:
    """A capture's box on a `trim: auto` frame shifts by the trim offset and lands on its pixels."""
    image, (cx, cy, _, _) = _macos()
    bx, by = cx + 300, cy + 200
    box = [bx, by, 120, 80]
    image.paste((255, 0, 255, 255), (bx, by, bx + 120, by + 80))
    image.save(tmp_path / "shot.png")
    doc = {"size": list(image.size), "boxes": {"send": box}}
    (tmp_path / "shot.boxes.json").write_text(json.dumps(doc), encoding="utf-8")
    el = {"type": "frame-window", "id": "w", "at": [20, 20, 600, 400]}
    el |= {"src": "shot.png", "trim": "auto"}
    over = [{"id": "hl", "type": "highlight", "pad": 0, "target": "box:shot.png#send"}]
    canvas = {"size": [640, 440], "elements": [el]}
    scene = {"canvas": canvas, "overlays": over, "dur": 1, "transition": "cut"}
    board = {"version": 1, "title": "f", "defaults": {"pace": "hold"}, "scenes": [scene]}
    out = resolve(board, tmp_path)
    assert out.ok, out.findings
    entry = out.board["scenes"][0]["_boxes"]["box:shot.png#send"]
    assert entry["box"] == [300, 200, 120, 80]
    assert entry["at"] == "/canvas/elements/0/src"
    with Session((640, 440)) as session:
        timeline.load(session, out.board)
        placed = next(r["box"] for r in session.boxes(0.9) if r["target"] == "hl")
        session.seek(0.9)
        png = session.screenshot("png")
    with Image.open(io.BytesIO(png)) as shot:
        rgb = shot.convert("RGB")
        mask = Image.eval(rgb.getchannel("R"), lambda v: 255 if v > 200 else 0)
        green = Image.eval(rgb.getchannel("G"), lambda v: 255 if v < 80 else 0)
        blue = Image.eval(rgb.getchannel("B"), lambda v: 255 if v > 200 else 0)
        drawn = ImageChops.multiply(ImageChops.multiply(mask, green), blue).getbbox()
    assert drawn is not None
    x0, y0, x1, y1 = drawn
    edges = (placed["x"], placed["y"], placed["x"] + placed["w"], placed["y"] + placed["h"])
    error = max(abs(a - b) for a, b in zip(edges, (x0, y0, x1, y1), strict=True))
    assert error <= 2, (placed, drawn)

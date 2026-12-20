"""Compose the README's hero image, an engineering sheet like the other claude-arsenal repos.

Not shipped code. Renders three frames with reelspec itself, writes docs/hero.svg, then
rasterises it to docs/hero.png with a headless Chromium (GitHub's `<img>` view of an SVG
loads no fonts, so the PNG keeps the faces). Needs Inter, Liberation Serif and DejaVu
Sans Mono installed, Pillow, and the repo's own environment (`uv run`).

The sheet carries no version or counts: anything that changes on a release stays off it.

Usage, from the repository root:

    uv run python tools/hero.py     # write docs/hero.svg, docs/hero.png and docs/logo.png
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT_SVG = ROOT / "docs" / "hero.svg"
OUT_PNG = ROOT / "docs" / "hero.png"
OUT_LOGO = ROOT / "docs" / "logo.png"

#: The GitHub social-preview size, which the README shows scaled to its column.
W, H = 1280, 640

GROUND = "#f5f3f7"
GRID = "#e7e3ee"
LINE = "#cbc4d9"
INK = "#241a3d"
DIM = "#6f6883"
ACCENT = "#ff6b5b"  # the logo's play-button coral
FILM = "#241a3d"  # the logo's ground
SANS = "Inter, 'DejaVu Sans', sans-serif"
DISPLAY = "'Inter Display', Inter, sans-serif"
MONO = "'DejaVu Sans Mono', monospace"
SERIF = "'Liberation Serif', 'DejaVu Serif', serif"
MONO_EM = 0.602  # DejaVu Sans Mono advance, in em


def serif_width(s: str, size: float) -> float:
    """Advance of `s` in the page's serif, from the installed face (fc-match)."""
    from PIL import ImageFont

    path = subprocess.run(
        ["fc-match", "-f", "%{file}", "Liberation Serif"],  # noqa: S607  fc-match from PATH (dev-only)
        capture_output=True,
        text=True,
    ).stdout
    return ImageFont.truetype(path, 100).getlength(s) * size / 100


def text(
    x: float,
    y: float,
    s: str,
    *,
    size: float,
    fill: str = INK,
    family: str = SANS,
    weight: int = 400,
    anchor: str = "start",
    spacing: float = 0,
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
        f'letter-spacing="{spacing}" xml:space="preserve">{escape(s)}</text>'
    )


def nested(path: Path, x: float, y: float, size: float) -> str:
    src = path.read_text().strip()
    inner = src[src.index(">") + 1 : src.rindex("</svg>")]
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 64 64">{inner}</svg>'


def sheet() -> list[str]:
    """Grid, border with zone marks, registration marks — the claude-arsenal family."""
    out = [f'<rect width="{W}" height="{H}" fill="{GROUND}"/>']
    for x in range(0, W, 20):
        out.append(
            f'<line x1="{x}" y1="0" x2="{x}" y2="{H}" stroke="{GRID}" '
            f'stroke-width="{1 if x % 100 == 0 else 0.4}"/>'
        )
    for y in range(0, H, 20):
        out.append(
            f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{GRID}" '
            f'stroke-width="{1 if y % 100 == 0 else 0.4}"/>'
        )
    out.append(
        f'<rect x="16" y="16" width="{W - 32}" height="{H - 32}" fill="none" stroke="{LINE}"/>'
    )
    out.append(
        f'<rect x="30" y="30" width="{W - 60}" height="{H - 60}" fill="none" '
        f'stroke="{DIM}" stroke-width="1.5"/>'
    )
    zw = (W - 60) / 8
    for i in range(8):
        x = 30 + zw * i
        if i:
            out += [
                f'<line x1="{x}" y1="16" x2="{x}" y2="30" stroke="{LINE}"/>',
                f'<line x1="{x}" y1="{H - 30}" x2="{x}" y2="{H - 16}" stroke="{LINE}"/>',
            ]
        for y in (27, H - 19):
            out.append(
                text(x + zw / 2, y, str(8 - i), size=9, fill=DIM, family=MONO, anchor="middle")
            )
    zh = (H - 60) / 4
    for i in range(4):
        y = 30 + zh * i
        if i:
            out += [
                f'<line x1="16" y1="{y}" x2="30" y2="{y}" stroke="{LINE}"/>',
                f'<line x1="{W - 30}" y1="{y}" x2="{W - 16}" y2="{y}" stroke="{LINE}"/>',
            ]
        for x in (23, W - 23):
            out.append(
                text(x, y + zh / 2 + 3, "ABCD"[i], size=9, fill=DIM, family=MONO, anchor="middle")
            )
    for cx, cy in ((48, 48), (48, H - 48)):
        out += [
            f'<circle cx="{cx}" cy="{cy}" r="7" fill="none" stroke="{ACCENT}"/>',
            f'<line x1="{cx - 11}" y1="{cy}" x2="{cx + 11}" y2="{cy}" stroke="{ACCENT}"/>',
            f'<line x1="{cx}" y1="{cy - 11}" x2="{cx}" y2="{cy + 11}" stroke="{ACCENT}"/>',
        ]
    return out


#: One rule in every hero: the logo tile is 0.95 x the wordmark's font size, centred on
#: its capital band (baseline to cap height, 0.727 em), with a quarter-em gap before it.
WORD_SIZE, WORD_BASE, LOGO_X = 84, 150, 64
LOGO_SIZE = round(0.95 * WORD_SIZE)
LOGO_Y = round(WORD_BASE - 0.727 * WORD_SIZE / 2 - LOGO_SIZE / 2)
TEXT_X = LOGO_X + LOGO_SIZE + round(0.25 * WORD_SIZE)


def wordmark() -> list[str]:
    return [
        nested(ROOT / "docs" / "logo.svg", LOGO_X, LOGO_Y, LOGO_SIZE),
        f'<text x="{TEXT_X}" y="{WORD_BASE}" font-family="{DISPLAY}" '
        f'font-size="{WORD_SIZE}" font-weight="800" letter-spacing="-3">'
        f'<tspan fill="{INK}">reel</tspan><tspan fill="{ACCENT}">spec</tspan></text>',
        text(LOGO_X, 204, "Demo videos as code: write YAML, get a GIF.", size=27, fill="#3a3152"),
        text(
            LOGO_X,
            238,
            "Written by an agent · checked before render · rebuilt in CI on every release",
            size=17,
            fill=DIM,
        ),
    ]


FRAMES = (
    ("docs/hero-frame.yaml", 7.9, "frame 1 · the result"),
    ("examples/readme/board.yaml", 23.6, "theme: paper"),
    ("examples/readme/board.yaml", 26.5, "theme: retro-terminal"),
)


def frame_uri(board: str, t: float, w: int) -> str:
    """One still from reelspec itself, as a JPEG data URI `w` px wide."""
    import base64
    import io

    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "f.png"
        subprocess.run(  # noqa: S603  dev-only hero-image script; argv list, no shell
            [sys.executable, "-m", "reelspec", "still", board, "--t", str(t), "-o", str(png)],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        with Image.open(png) as im:
            buf = io.BytesIO()
            im.convert("RGB").resize((w, w * 9 // 16)).save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def terminal() -> list[str]:
    """The agent's side: the storyboard it writes."""
    x, y, w, h = 64, 290, 520, 214
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{FILM}"/>',
        f'<path d="M {x} {y + 28} H {x + w}" stroke="#3b2f5c"/>',
        text(x + w / 2, y + 18, "demo.yaml", size=10, fill="#a49bc0", family=MONO, anchor="middle"),
    ]
    for i, c in enumerate(("#e06c6c", "#e0b84c", "#7fbf7f")):
        out.append(f'<circle cx="{x + 16 + i * 14}" cy="{y + 14}" r="4.5" fill="{c}"/>')
    key, val, punct = "#c4b5fd", "#f2d29b", "#ece8f5"
    rows: list[list[tuple[str, str]]] = [
        [("scenes:", key)],
        [("  - ", punct), ("type", key), (": ", punct), ("chart", val)],
        [("    data", key), (": ", punct), ("[3, 5, 8, 13, 21]", val)],
        [("  - ", punct), ("type", key), (": ", punct), ("flow", val)],
        [("    nodes", key), (": ", punct), ("[write, check, render]", val)],
        [("  - ", punct), ("type", key), (": ", punct), ("sticker", val)],
        [("    text", key), (": ", punct), ("Ship it!", val)],
        [("$ ", ACCENT), ("reelspec render demo.yaml --format gif,mp4", "#8fd19e")],
    ]
    size, lead = 12.5, 20
    for r, row in enumerate(rows):
        tx = x + 18
        ty = y + 52 + r * lead
        for chunk, fill in row:
            out.append(text(tx, ty, chunk, size=size, fill=fill, family=MONO))
            tx += len(chunk) * size * MONO_EM
    return out


def page() -> list[str]:
    """The viewer's side: frames reelspec drew from that storyboard, on a film strip."""
    out: list[str] = []
    slots = ((700, 56, 470), (700, 372, 230), (940, 372, 230))
    for (board, t, label), (x, y, w) in zip(FRAMES, slots, strict=True):
        h = w * 9 // 16
        pad = 14 if w > 300 else 9
        out.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h + 2 * pad}" rx="4" fill="{FILM}"/>'
        )
        for hx in range(x + 10, x + w - 6, 18 if w > 300 else 14):
            for hy in (y + pad / 2 - 2.5, y + h + 1.5 * pad - 2.5):
                out.append(f'<rect x="{hx}" y="{hy}" width="7" height="5" rx="1" fill="{GROUND}"/>')
        out.append(
            f'<image x="{x}" y="{y + pad}" width="{w}" height="{h}" '
            f'href="{frame_uri(board, t, w * 2)}"/>'
        )
        out.append(text(x + w, y - 6, label, size=9.5, fill=DIM, family=MONO, anchor="end"))
    return out


def leader() -> list[str]:
    y, x1, x2 = 310, 592, 692
    return [
        f'<path d="M {x1} {y} H {x2 - 8}" stroke="{ACCENT}" stroke-width="1.2" '
        'stroke-dasharray="6 4"/>',
        f'<circle cx="{x1}" cy="{y}" r="2.6" fill="{ACCENT}"/>',
        f'<path d="M {x2} {y} l -9 -3.6 v 7.2 Z" fill="{ACCENT}"/>',
        text((x1 + x2) / 2, y - 9, "render", size=9.5, fill=ACCENT, family=MONO, anchor="middle"),
    ]


def title_block() -> list[str]:
    x, y, w, h = 700, 528, 498, 64
    cells = [
        (0, "PROJECT", "reelspec"),
        (200, "SHEET", "Storyboard to GIF, MP4"),
        (400, "LICENSE", "MIT"),
    ]
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{GROUND}" stroke="{DIM}" '
        'stroke-width="1.2"/>'
    ]
    for cx, label, value in cells:
        if cx:
            out.append(f'<line x1="{x + cx}" y1="{y}" x2="{x + cx}" y2="{y + h}" stroke="{DIM}"/>')
        out.append(text(x + cx + 10, y + 18, label, size=9, fill=DIM, family=MONO, spacing=1.5))
        big = label == "PROJECT"
        out.append(
            text(
                x + cx + 10,
                y + 46,
                value,
                size=19 if big else 12,
                weight=700 if big else 400,
                family=MONO,
            )
        )
    return out


def width(s: str, size: float, face: str) -> float:
    """Advance of `s` in an installed face (an fc-match pattern)."""
    from PIL import ImageFont

    path = subprocess.run(  # noqa: S603  dev-only hero-image script; argv list, no shell
        ["fc-match", "-f", "%{file}", face],  # noqa: S607  fc-match from PATH (dev-only)
        capture_output=True,
        text=True,
    ).stdout
    return ImageFont.truetype(path, 100).getlength(s) * size / 100


ARSENAL = "#c4623f"  # claude-arsenal's own orange


def powered_by() -> list[str]:
    """The claude-arsenal stamp, set on the frame's bottom edge: what this repo is built with."""
    lead, name, url = "built with", "claude-arsenal", "github.com/nuncaeslupus/claude-arsenal"
    tile, pad, gap = 22, 8, 8
    lead_w = width(lead, 12, "Inter")
    name_w = width(name, 15, "Inter:weight=700")
    url_w = len(url) * 10 * MONO_EM
    total = pad + tile + gap + lead_w + 6 + name_w + 12 + url_w + pad + 6
    x, cy = 72, H - 30
    tx = x + pad + tile + gap
    return [
        f'<rect x="{x}" y="{cy - 16}" width="{total:.1f}" height="32" rx="16" '
        f'fill="{GROUND}" stroke="{ARSENAL}" stroke-width="1.5"/>',
        nested(ROOT / "docs" / "claude-arsenal-logo.svg", x + pad, cy - tile / 2, tile),
        text(tx, cy + 4.3, lead, size=12, fill=DIM),
        text(round(tx + lead_w + 6, 1), cy + 5.3, name, size=15, fill=ARSENAL, weight=700),
        text(
            round(tx + lead_w + 6 + name_w + 12, 1), cy + 3.6, url, size=10, fill=DIM, family=MONO
        ),
    ]


def svg() -> str:
    parts = sheet() + wordmark() + terminal() + leader() + page() + title_block() + powered_by()
    body = "\n  ".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="reelspec: a storyboard '
        f'written in YAML, rendered to video frames">\n  {body}\n</svg>\n'
    )


def chromium() -> str:
    for c in (
        os.environ.get("CHROMIUM"),
        "/opt/pw-browsers/chromium",
        shutil.which("chromium"),
        shutil.which("google-chrome"),
    ):
        if c and Path(c).exists():
            return c
    sys.exit("hero: no Chromium found; set CHROMIUM=/path/to/chrome")


def shoot(svg_src: str, out: Path, w: int, h: int) -> None:
    """Rasterise `svg_src` at 2x through headless Chromium into `out`."""
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "shot.html"
        html.write_text(
            '<html><body style="margin:0;background:transparent">' + svg_src + "</body></html>"
        )
        subprocess.run(  # noqa: S603  dev-only hero-image script; argv list, no shell
            [
                chromium(),
                "--headless=new",
                "--no-sandbox",
                "--force-device-scale-factor=2",
                "--hide-scrollbars",
                "--default-background-color=00000000",
                f"--window-size={w},{h + 200}",
                f"--screenshot={out}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
    # Headless Chromium's viewport is shorter than its window; shoot tall, crop.
    from PIL import Image

    with Image.open(out) as shot:
        shot.crop((0, 0, w * 2, h * 2)).save(out, optimize=True)


def main() -> None:
    OUT_SVG.write_text(svg())
    shoot(svg(), OUT_PNG, W, H)
    # The README heading's 40px logo, from the same source as the hero's tile.
    logo = (
        (ROOT / "docs" / "logo.svg")
        .read_text()
        .replace("<svg ", '<svg width="128" height="128" ', 1)
    )
    shoot(logo, OUT_LOGO, 128, 128)
    for out in (OUT_SVG, OUT_PNG, OUT_LOGO):
        print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

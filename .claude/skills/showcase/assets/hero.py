"""Draw the README hero as an engineering sheet: `python3 tools/hero.py`.

Reads docs/hero.toml, writes docs/hero.svg, then docs/hero.png (2x) through a headless
Chromium, because GitHub's <img> view of an SVG loads no web fonts. Needs Inter and
DejaVu Sans Mono installed (any sans and mono fall back), and Pillow for the crop.
Written by claude-arsenal's showcase scaffold; it is yours now, so restyle freely.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CFG = tomllib.loads((ROOT / "docs" / "hero.toml").read_text(encoding="utf-8"))
C = CFG["colours"]
W, H = 1280, 640
SANS = "Inter, 'DejaVu Sans', sans-serif"
MONO = "'DejaVu Sans Mono', monospace"
MONO_EM = 0.602
STAMP = Path(__file__).resolve().parent / "claude-arsenal-logo.svg"


def text(
    x: float,
    y: float,
    s: str,
    *,
    size: float,
    fill: str | None = None,
    family: str = SANS,
    weight: int = 400,
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill or C["ink"]}" text-anchor="{anchor}" '
        f'xml:space="preserve">{escape(s)}</text>'
    )


def nested(path: Path, x: float, y: float, size: float) -> str:
    src = path.read_text(encoding="utf-8").strip()
    inner = src[src.index(">") + 1 : src.rindex("</svg>")]
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 64 64">{inner}</svg>'


def sheet() -> list[str]:
    """Grid, double border with zone numbers and letters, registration marks."""
    out = [f'<rect width="{W}" height="{H}" fill="{C["ground"]}"/>']
    for x in range(0, W, 20):
        out.append(
            f'<line x1="{x}" y1="0" x2="{x}" y2="{H}" stroke="{C["grid"]}" '
            f'stroke-width="{1 if x % 100 == 0 else 0.4}"/>'
        )
    for y in range(0, H, 20):
        out.append(
            f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{C["grid"]}" '
            f'stroke-width="{1 if y % 100 == 0 else 0.4}"/>'
        )
    out += [
        f'<rect x="16" y="16" width="{W - 32}" height="{H - 32}" fill="none" '
        f'stroke="{C["line"]}"/>',
        f'<rect x="30" y="30" width="{W - 60}" height="{H - 60}" fill="none" '
        f'stroke="{C["dim"]}" stroke-width="1.5"/>',
    ]
    zw, zh = (W - 60) / 8, (H - 60) / 4
    for i in range(8):
        for y in (27, H - 19):
            out.append(
                text(
                    30 + zw * i + zw / 2,
                    y,
                    str(8 - i),
                    size=9,
                    fill=C["dim"],
                    family=MONO,
                    anchor="middle",
                )
            )
    for i in range(4):
        for x in (23, W - 23):
            out.append(
                text(
                    x,
                    30 + zh * i + zh / 2 + 3,
                    "ABCD"[i],
                    size=9,
                    fill=C["dim"],
                    family=MONO,
                    anchor="middle",
                )
            )
    for cx, cy in ((48, 48), (48, H - 48)):
        out += [
            f'<circle cx="{cx}" cy="{cy}" r="7" fill="none" stroke="{C["accent"]}"/>',
            f'<line x1="{cx - 11}" y1="{cy}" x2="{cx + 11}" y2="{cy}" stroke="{C["accent"]}"/>',
            f'<line x1="{cx}" y1="{cy - 11}" x2="{cx}" y2="{cy + 11}" stroke="{C["accent"]}"/>',
        ]
    return out


#: The logo tile is 0.95 x the wordmark size, centred on its cap band, a quarter-em away.
WORD, BASE, LX = 84, 150, 64
LOGO = round(0.95 * WORD)


def wordmark() -> list[str]:
    n, t = CFG["name"], CFG["text"]
    logo = ROOT / n["logo"] if n.get("logo") else None
    tx = LX + LOGO + round(0.25 * WORD) if logo and logo.is_file() else LX
    out = []
    if logo is not None and tx != LX:
        out.append(nested(logo, LX, round(BASE - 0.727 * WORD / 2 - LOGO / 2), LOGO))
    out += [
        f'<text x="{tx}" y="{BASE}" font-family="{SANS}" font-size="{WORD}" font-weight="800" '
        f'letter-spacing="-3"><tspan fill="{C["ink"]}">{escape(n["head"])}</tspan>'
        f'<tspan fill="{C["accent"]}">{escape(n.get("tail", ""))}</tspan></text>',
        text(LX, 204, t["tagline"], size=27),
        text(LX, 238, t["subline"], size=17, fill=C["dim"]),
    ]
    return out


def code() -> list[str]:
    x, y, w, h = 64, 290, 540, 214
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{C["panel"]}"/>',
        f'<path d="M {x} {y + 28} H {x + w}" stroke="{C["dim"]}" stroke-opacity="0.4"/>',
        text(
            x + w / 2,
            y + 18,
            CFG["code"]["title"],
            size=10,
            fill="#a8a3b8",
            family=MONO,
            anchor="middle",
        ),
    ]
    for i, c in enumerate(("#e06c6c", "#e0b84c", "#7fbf7f")):
        out.append(f'<circle cx="{x + 16 + i * 14}" cy="{y + 14}" r="4.5" fill="{c}"/>')
    for r, line in enumerate(CFG["code"]["lines"][:8]):
        fill = C.get("prompt", "#8fd19e") if line.startswith("$") else "#ece9f4"
        out.append(text(x + 18, y + 52 + r * 20, line, size=12.5, fill=fill, family=MONO))
    return out


def result() -> list[str]:
    x, y, w, h = 676, 58, 522, 444
    r = CFG["result"]
    img = ROOT / r["image"] if r.get("image") else None
    out = [
        text(x + w, y - 6, r.get("label", ""), size=9.5, fill=C["dim"], family=MONO, anchor="end")
    ]
    if img and img.is_file():
        mime = "png" if img.suffix.lower() == ".png" else "jpeg"
        data = base64.b64encode(img.read_bytes()).decode()
        out.append(
            f'<image x="{x}" y="{y}" width="{w}" height="{h}" '
            f'preserveAspectRatio="xMidYMid meet" href="data:image/{mime};base64,{data}"/>'
        )
    else:
        out.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" '
            f'stroke="{C["line"]}" stroke-dasharray="6 4"/>'
        )
    ly, x1, x2 = 397, 612, 668
    out += [
        f'<path d="M {x1} {ly} H {x2 - 8}" stroke="{C["accent"]}" stroke-width="1.2" '
        'stroke-dasharray="6 4"/>',
        f'<circle cx="{x1}" cy="{ly}" r="2.6" fill="{C["accent"]}"/>',
        f'<path d="M {x2} {ly} l -9 -3.6 v 7.2 Z" fill="{C["accent"]}"/>',
        text(
            (x1 + x2) / 2,
            ly - 9,
            r.get("arrow", ""),
            size=9.5,
            fill=C["accent"],
            family=MONO,
            anchor="middle",
        ),
    ]
    return out


def title_block() -> list[str]:
    x, y, w, h = 676, 528, 522, 64
    tb = CFG["title_block"]
    cells = [
        (0, "PROJECT", CFG["name"]["head"] + CFG["name"].get("tail", "")),
        (200, "SHEET", tb["sheet"]),
        (400, "LICENSE", tb["license"]),
    ]
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{C["ground"]}" '
        f'stroke="{C["dim"]}" stroke-width="1.2"/>'
    ]
    for cx, label, value in cells:
        if cx:
            out.append(
                f'<line x1="{x + cx}" y1="{y}" x2="{x + cx}" y2="{y + h}" stroke="{C["dim"]}"/>'
            )
        out.append(text(x + cx + 10, y + 18, label, size=9, fill=C["dim"], family=MONO))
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


def stamp() -> list[str]:
    if not CFG.get("stamp", {}).get("built_with", True) or not STAMP.is_file():
        return []
    orange, x, cy = "#c4623f", 72, H - 30
    url = "github.com/nuncaeslupus/claude-arsenal"
    total = 8 + 22 + 8 + 62 + 128 + 12 + len(url) * 10 * MONO_EM + 14
    tx = x + 38
    return [
        f'<rect x="{x}" y="{cy - 16}" width="{total:.0f}" height="32" rx="16" '
        f'fill="{C["ground"]}" stroke="{orange}" stroke-width="1.5"/>',
        nested(STAMP, x + 8, cy - 11, 22),
        text(tx, cy + 4.3, "built with", size=12, fill=C["dim"]),
        text(tx + 62, cy + 5.3, "claude-arsenal", size=15, fill=orange, weight=700),
        text(tx + 62 + 128 + 12, cy + 3.6, url, size=10, fill=C["dim"], family=MONO),
    ]


def svg() -> str:
    body = "\n  ".join(sheet() + wordmark() + code() + result() + title_block() + stamp())
    label = escape(f"{CFG['name']['head']}{CFG['name'].get('tail', '')}: {CFG['text']['tagline']}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="{label}">\n  {body}\n</svg>\n'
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


def shoot(src: str, out: Path) -> None:
    from PIL import Image  # type: ignore[import-not-found, unused-ignore]

    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "shot.html"
        html.write_text(f'<html><body style="margin:0">{src}</body></html>', encoding="utf-8")
        subprocess.run(
            [
                chromium(),
                "--headless=new",
                "--no-sandbox",
                "--force-device-scale-factor=2",
                "--hide-scrollbars",
                f"--window-size={W},{H + 200}",
                f"--screenshot={out}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
    with Image.open(out) as shot:  # the viewport is shorter than the window: shoot tall, crop
        shot.crop((0, 0, W * 2, H * 2)).save(out, optimize=True)


def main() -> None:
    doc = svg()
    (ROOT / "docs" / "hero.svg").write_text(doc, encoding="utf-8")
    shoot(doc, ROOT / "docs" / "hero.png")
    print("wrote docs/hero.svg and docs/hero.png")


if __name__ == "__main__":
    main()

"""Brand kits: a theme's `brand` block (`logo`, `lock`, `allow`), `E-BRAND-LOCK`, `style: auto`
under a brand, and the `brand-logo` element (`brand.py`, `runtime/elements/brand.js`).

The defect boards in `examples/defects/brand/` start with `# expect: CODE POINTER`;
`brand_lock_defect_recall` is the share whose findings are exactly that one.
"""

import re
from pathlib import Path
from typing import Any

import yaml
from PIL import Image

from reelspec import render, timeline
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

ROOT = Path(__file__).resolve().parents[1]
BRAND_DEFECTS = ROOT / "examples" / "defects" / "brand"
KIT: dict[str, Any] = {
    "name": "acme",
    "extends": "default",
    "palette": {"bg": "#0b1b2b", "ink": "#f4f7fb", "accent": "#ff6a3d"},
    "brand": {"logo": "logo.svg", "lock": ["palette", "fonts", "logo"]},
}
RED_LOGO = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40">'
    '<rect width="40" height="40" fill="#ff0000"/></svg>'
)


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _defects() -> list[Path]:
    return sorted(BRAND_DEFECTS.glob("*.yaml"))


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings if f.severity != "info"]


def brand_lock_defect_recall() -> float:
    """Share of brand defect boards whose findings are exactly their expected one."""
    hits = [_found(p) == [_expected(p)] for p in _defects()]
    return sum(hits) / len(hits)


def test_brand_lock_defects_yield_exact_code_and_pointer() -> None:
    boards = _defects()
    assert len(boards) >= 6
    assert {_expected(p)[0] for p in boards} == {"E-BRAND-LOCK"}
    for board in boards:
        assert _found(board) == [_expected(board)], board.name
    recall = brand_lock_defect_recall()
    print(f"brand_lock_defect_recall = {recall}")
    assert recall >= 1.0


def _kit(base: Path, **brand: Any) -> str:
    (base / "logo.svg").write_text(RED_LOGO)
    kit = {**KIT, "brand": {**KIT["brand"], **brand}}
    (base / "kit.yaml").write_text(yaml.safe_dump(kit))
    return "kit.yaml"


def _board(theme: Any, scenes: list[Any] | None = None, **extra: Any) -> dict[str, Any]:
    scenes = scenes or [{"title": {"text": "Hi"}}, {"outro": {"text": "Bye"}}]
    return {"version": 1, "title": "brand", "theme": theme, "scenes": scenes, **extra}


def test_brand_kit_themes_resolve_clean(tmp_path: Path) -> None:
    out = resolve(_board(_kit(tmp_path)), tmp_path)
    assert [f for f in out.findings if f.severity != "info"] == []
    theme = out.board["theme"]
    assert (theme["bg"], theme["accent"], theme["panel"]) == ("#0b1b2b", "#ff6a3d", "#171b30")
    assert "palette" not in theme and theme["brand"]["lock"] == ["palette", "fonts", "logo"]
    # an allowed free choice and a palette token are no overrides
    board = _board(_kit(tmp_path), defaults={"bg": "accent", "transition": "wipe"})
    assert [f for f in resolve(board, tmp_path).findings if f.severity != "info"] == []


def test_fonts_lock_covers_the_type_part(tmp_path: Path) -> None:
    look = {"extends": _kit(tmp_path), "type": {"set": "slab", "code": "Mono", "scale": 1.2}}
    out = resolve(_board(look), tmp_path, font_mode="offline")  # E-FONT here: no cache
    found = [(f.code, f.pointer) for f in out.findings if f.code == "E-BRAND-LOCK"]
    assert found == [("E-BRAND-LOCK", "/theme/type/set"), ("E-BRAND-LOCK", "/theme/type/code")]


def test_palette_lock_flags_every_bg_string_but_tokens_and_kit_colours(tmp_path: Path) -> None:
    def codes(bg: str) -> list[str]:
        out = resolve(_board(_kit(tmp_path), defaults={"bg": bg}), tmp_path)
        return [f.code for f in out.findings if f.severity != "info"]

    for bg in ("transparent", "oklch(70% 0.1 200)", "RED", "url(x.png)"):
        assert codes(bg) == ["E-BRAND-LOCK"], bg
    for bg in ("bg", "ground", "accent", "#FF6A3D", "data:image/png;base64,AA=="):
        assert codes(bg) == [], bg


def test_auto_style_respects_brand_allow(tmp_path: Path) -> None:
    def auto(allow: list[str]) -> dict[str, Any]:
        out = resolve(_board(_kit(tmp_path, allow=allow), style="auto"), tmp_path)
        assert [f.code for f in out.findings if f.severity != "info"] == []
        board: dict[str, Any] = out.board
        assert board["theme"]["accent"] == "#ff6a3d"  # the kit, never a picked theme
        return board

    only_bg = auto(["bg"])
    assert isinstance(only_bg["defaults"]["bg"], dict)
    assert "transition" not in only_bg["defaults"]
    assert all("layout" not in next(iter(s.values())) for s in only_bg["scenes"])
    free = auto(["transition", "layout"])
    assert "bg" not in free["defaults"] and free["defaults"]["transition"] != "cut"
    assert any("layout" in s.get("title", {}) for s in free["scenes"])
    unbranded = resolve(_board("calm", style="auto"), tmp_path).board["defaults"]
    assert "transition" in unbranded and "seed" in unbranded["bg"]  # no brand: as before


def test_brand_logo_renders(tmp_path: Path) -> None:
    logo = {"type": "brand-logo", "id": "logo", "at": [40, 40, 80, 80]}
    canvas = {"size": [160, 160], "bg": "bg", "elements": [logo]}
    scenes = [{"canvas": canvas, "dur": 0.5, "transition": "cut"}]
    out = resolve(_board(_kit(tmp_path), scenes), tmp_path)
    assert out.ok, out.findings
    with Session((160, 160)) as session:
        timeline.load(session, out.board)
        session.seek(0.2)
        png = tmp_path / "frame.png"
        png.write_bytes(session.screenshot("png"))
        page = session.page.context.new_page()
        page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
        names = page.evaluate("() => reelspec.registry()")
        page.close()
    assert "brand-logo" in names["elements"] and "brand-logo" in ELEMENTS
    with Image.open(png) as im:
        assert im.convert("RGB").getpixel((80, 80)) == (255, 0, 0)
        assert im.convert("RGB").getpixel((10, 10)) != (255, 0, 0)
    # without a kit logo the element has nothing to draw
    bare = resolve(_board("default", scenes), tmp_path)
    assert [(f.code, f.pointer) for f in bare.findings] == [
        ("E-ASSET", "/scenes/0/canvas/elements/0")
    ]

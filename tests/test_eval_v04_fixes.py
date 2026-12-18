"""Root-cause fixes from the v0.4 agent eval (fresh agents given only the skill).

- A `brand-logo` whose SVG holds `<text>` was fit-checked as board text (`E-OVERFLOW` no
  size could fix); it must fill its box (aspect kept) and never be text-checked.
- A kit whose `dim` fails contrast on its `bg` made the outro url `W-CONTRAST`; templates
  draw that secondary text in the kit's highest-contrast ink instead.
- A chat `scale` (or width) on a vertical preset ran into the safe-area margins; the box is
  centred in the safe area and clamped to it, with `I-SCALE-CLAMPED`.
- Unquoted `,` / `:` in flow-style YAML text: the `E-SCHEMA` message hints at quoting.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render
from reelspec.model import BoardError, parse
from reelspec.resolve import resolve
from reelspec.runtime import Session

LOGO = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" viewBox="0 0 120 40">'
    '<circle cx="20" cy="20" r="16" fill="#1F5C3A"/><text x="44" y="27" font-family="serif"'
    ' font-size="18" fill="#1F5C3A">Fernwood</text></svg>'
)
KIT: dict[str, Any] = {
    "name": "fernwood",
    "extends": "default",
    "palette": {
        "bg": "#F6F1E7",
        "panel": "#E9E1D0",
        "ink": "#2B2B2B",
        "dim": "#8C8577",
        "accent": "#1F5C3A",
    },
    "brand": {"logo": "logo.svg", "lock": ["palette", "fonts", "logo"]},
}
CIRCLE_W = "() => document.querySelector('svg circle').getBoundingClientRect().width"
CHAT = {"user": "did it ship?", "agent": "Yes, v2.1 is live"}


def _write(tmp: Path, scenes: list[dict[str, Any]], **top: Any) -> Path:
    (tmp / "logo.svg").write_text(LOGO)
    (tmp / "kit.yaml").write_text(yaml.safe_dump(KIT))
    board = {"version": 1, "title": "eval", **top, "scenes": scenes}
    path = tmp / "board.yaml"
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def _codes(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path, font_mode="offline").findings]


def test_brand_logo_svg_text_is_not_fit_checked(tmp_path: Path) -> None:
    logo = {"type": "brand-logo", "at": [200, 90, 400, 134]}
    path = _write(tmp_path, [{"canvas": {"elements": [logo]}}], theme="kit.yaml")
    assert _codes(path) == []


def test_brand_logo_fills_its_box_keeping_aspect(tmp_path: Path) -> None:
    base = _write(tmp_path, []).parent
    with Session((1280, 720)) as s:
        for w, h in ((240, 64), (400, 134), (300, 300)):
            logo = {"type": "brand-logo", "at": [100, 100, w, h]}
            scenes = [{"canvas": {"size": [1280, 720], "elements": [logo]}}]
            res = resolve({"version": 1, "title": "t", "theme": "kit.yaml", "scenes": scenes}, base)
            assert res.ok, res.findings
            s.reset((1280, 720))
            tl = s.load(res.board)
            s.seek(tl["total"] - 0.05)
            # the logo's circle (r=16 in its 120x40 viewBox) at the contained scale
            d = s.page.evaluate(CIRCLE_W)
            assert abs(d - 32 * min(w / 120, h / 40)) <= 1, (w, h, d)


def test_outro_url_uses_a_contrasting_ink_when_dim_fails(tmp_path: Path) -> None:
    outro = {"outro": {"text": "Try Fernwood Notes", "url": "fernwood.app"}}
    path = _write(tmp_path, [outro], theme="kit.yaml")
    assert [c for c in _codes(path) if c[0] == "W-CONTRAST"] == []


@pytest.mark.parametrize("knobs", [{"scale": 1.1}, {"scale": 1.3}, {"layout": "wide"}, {}])
def test_vertical_chat_knobs_stay_in_the_safe_area(tmp_path: Path, knobs: dict[str, Any]) -> None:
    path = _write(tmp_path, [{"chat": {**CHAT, **knobs}}], preset="tiktok")
    found = _codes(path)
    assert [c for c in found if not c[0].startswith("I-")] == [], found
    clamped = ("I-SCALE-CLAMPED", "/scenes/0/chat/scale") in found
    assert clamped == (knobs.get("scale", 0) > 1.05), found


@pytest.mark.parametrize("field", ["w", "width"])
def test_vertical_oversized_size_blames_its_own_field(tmp_path: Path, field: str) -> None:
    term = {"terminal": {"lines": [{"cmd": "make"}], field: 1400}}
    path = _write(tmp_path, [term], preset="tiktok")
    clamped = [p for c, p in _codes(path) if c == "I-SCALE-CLAMPED"]
    assert clamped == [f"/scenes/0/terminal/{field}"], _codes(path)


def test_landscape_scale_knob_is_not_clamped(tmp_path: Path) -> None:
    path = _write(tmp_path, [{"chat": {**CHAT, "scale": 1.1}}])
    assert "I-SCALE-CLAMPED" not in [c for c, _ in _codes(path)]


def test_yaml_parse_error_hints_at_quoting(tmp_path: Path) -> None:
    path = tmp_path / "b.yaml"
    path.write_text("version: 1\ntitle: x\nscenes:\n  - title: { text: Notes: a guide }\n")
    with pytest.raises(BoardError) as err:
        parse(path)
    (f,) = err.value.findings
    assert f.code == "E-SCHEMA" and "quote" in f.message


def test_comma_split_field_hints_at_quoting(tmp_path: Path) -> None:
    path = tmp_path / "b.yaml"
    path.write_text(
        "version: 1\ntitle: x\nscenes:\n  - title: { text: Notes, sub: Write, link and find }\n"
    )
    (f,) = render.check(path, font_mode="offline").findings
    assert f.code == "E-SCHEMA" and "quote" in f.message

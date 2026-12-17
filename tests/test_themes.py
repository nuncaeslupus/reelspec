"""Themes: built-in names, theme files, `extends`, motion defaults, and W-CONTRAST.

The theme defect boards in `examples/defects/theme/` start with `# expect: CODE POINTER`;
`theme_defect_recall` is the share whose findings are exactly that one.
"""

import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest

from reelspec import render
from reelspec.actions import ACTIONS, Action
from reelspec.checks.browser import browser_checks
from reelspec.elements import ELEMENTS, Element
from reelspec.model import validate
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.templates import STR, obj

ROOT = Path(__file__).resolve().parents[1]
THEME_DEFECTS = ROOT / "examples" / "defects" / "theme"
EXPECTED_CODES = ["E-THEME", "E-THEME", "E-THEME", "W-CONTRAST"]


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _defects() -> list[Path]:
    return sorted(THEME_DEFECTS.glob("*.yaml"))


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings]


def theme_defect_recall() -> float:
    """Share of theme defect boards whose findings are exactly their expected one."""
    hits = [_found(p) == [_expected(p)] for p in _defects()]
    return sum(hits) / len(hits)


def test_theme_defects_yield_exact_code() -> None:
    names = ["unknown-name", "unknown-extends", "broken-file", "low-contrast"]
    boards = [THEME_DEFECTS / f"{n}.yaml" for n in names]
    assert sorted(boards) == _defects()
    for board, code in zip(boards, EXPECTED_CODES, strict=True):
        assert _found(board) == [_expected(board)]
        assert _expected(board)[0] == code
    assert theme_defect_recall() >= 1.0


def _board(theme: Any) -> dict[str, Any]:
    return {"version": 1, "title": "t", "theme": theme, "scenes": [{"title": {"text": "Hi"}}]}


def test_theme_extends_merges_keys(tmp_path: Path) -> None:
    inline = {"extends": "calm", "accent": "#d97757", "fonts": {"code": "Fira Code"}}
    out = resolve(_board(inline), tmp_path)
    assert [f for f in out.findings if f.severity != "info"] == []  # calm: bare families
    theme = out.board["theme"]
    calm = resolve(_board("calm"), tmp_path).board["theme"]
    assert "extends" not in theme and "doc" not in calm
    assert theme["accent"] == "#d97757" and theme["bg"] == calm["bg"]
    assert theme["fonts"] == {**calm["fonts"], "code": "Fira Code"}
    assert theme["motion"] == calm["motion"]
    assert {k: calm["motion"][k] for k in ("ease", "enter", "scale_in")} == {
        "ease": "soft",
        "enter": "fade-in 0.3",
        "scale_in": 0.96,
    }

    # A theme file may extend a built-in; drawspec's key names map onto reelspec's.
    (tmp_path / "brand.yaml").write_text(
        "extends: calm\nground: '#101010'\nrule: '#333333'\nfonts: { mono: Iosevka }\n"
    )
    out = resolve(_board({"extends": "brand.yaml", "ink": "#fafafa"}), tmp_path)
    assert [f for f in out.findings if f.severity != "info"] == []  # calm: bare families
    theme = out.board["theme"]
    assert (theme["bg"], theme["line"], theme["ink"]) == ("#101010", "#333333", "#fafafa")
    assert theme["fonts"]["code"] == "Iosevka" and "mono" not in theme["fonts"]
    assert "ground" not in theme and theme["motion"]["ease"] == "soft"

    # A v0.1 inline theme is passed through as written.
    v01 = {"accent": "#7c9cff", "fonts": {"heading": "Inter"}}
    assert resolve(_board(v01), tmp_path).board["theme"] == v01


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    text = Element("text", "Text.", obj([], text=STR), ("fade-in", "pulse"))
    monkeypatch.setitem(ELEMENTS, "text", text)
    monkeypatch.setitem(ACTIONS, "fade-in", Action("fade-in", "Fade in.", obj([]), 0.4))
    monkeypatch.setitem(ACTIONS, "pulse", Action("pulse", "Pulse once.", obj([]), 0.6))
    yield


@pytest.mark.usefixtures("registry")
def test_motion_defaults_fill_missing_ease_and_dur(tmp_path: Path) -> None:
    timeline = [
        {"at": 0, "target": "a", "action": "fade-in"},
        {"at": 1, "target": "a", "action": "fade-in", "dur": 1, "ease": "linear"},
        {"at": 2, "target": "a", "action": "pulse"},
    ]
    board = _board("calm")
    board["scenes"] = [
        {"canvas": {"elements": [{"id": "a", "type": "text", "text": "x"}], "timeline": timeline}}
    ]
    out = resolve(board, tmp_path)
    assert [f for f in out.findings if f.severity != "info"] == []  # calm: bare families
    got = out.board["scenes"][0]["canvas"]["timeline"]
    assert got[0] == {**timeline[0], "ease": "soft", "dur": 0.3}  # enter: fade-in 0.3
    assert got[1] == timeline[1]  # explicit values win
    assert got[2] == {**timeline[2], "ease": "soft"}  # no motion dur for pulse
    assert board["scenes"][0]["canvas"]["timeline"][0] == timeline[0]  # input untouched

    plain = {**board, "theme": {"accent": "#fff"}}
    assert resolve(plain, tmp_path).board["scenes"][0]["canvas"]["timeline"] == timeline


def test_schema_accepts_v02_theme_and_defaults_keys() -> None:
    good = [
        _board("calm"),
        _board("brand/theme.yaml"),
        _board(
            {
                "extends": "default",
                "motion": {
                    "ease": "spring",
                    "enter": "fade-in 0.3",
                    "exit": "fade-out",
                    "scale_in": 0.96,
                    "cursor_speed": 900,
                },
                "fonts": {"ui": "Inter", "sans": "Inter", "serif": "Georgia", "mono": "Iosevka"},
                "ground": "#fff",
                "rule": "#ddd",
            }
        ),
    ]
    for board in good:
        assert validate(board) == []
    with_defaults = {**_board("calm"), "defaults": {"skin": "macos-dark", "loop": True}}
    assert validate(with_defaults) == []

    bad_ease = _board({"motion": {"ease": "bouncy"}})
    assert [(f.code, f.pointer) for f in validate(bad_ease)] == [("E-SCHEMA", "/theme/motion/ease")]
    bad_loop = {**_board("calm"), "defaults": {"loop": "yes"}}
    assert [(f.code, f.pointer) for f in validate(bad_loop)] == [("E-SCHEMA", "/defaults/loop")]


def _m(color: Sequence[float], bg: Sequence[float] | None, font: float = 40) -> dict[str, Any]:
    box = {"x": 100, "y": 100, "w": 400, "h": 60}
    return {"pointer": "/scenes/0/title/text", "locale": "en", "box": box, "needed": box,
            "lines": 1, "fontPx": font, "color": color, "bg": bg}  # fmt: skip


def test_contrast_thresholds() -> None:
    gif = preset("readme-gif")
    grey = [118, 118, 118, 1]  # 4.54:1 on white
    light = [150, 150, 150, 1]  # 2.96:1 on white
    white = [255, 255, 255]

    def codes(m: dict[str, Any]) -> list[str]:
        return [f.code for f in browser_checks([m], gif)]

    assert codes(_m(grey, white, font=20)) == []
    assert codes(_m(light, white, font=20)) == ["W-CONTRAST"]
    assert codes(_m(light, white, font=24)) == ["W-CONTRAST"]  # 3:1 at >= 24 px
    assert codes(_m([140, 140, 140, 1], white, font=24)) == []  # 3.4:1
    assert codes(_m(light, None)) == []  # background not measurable: no finding
    assert codes(_m([0, 0, 0, 0], white)) == []  # transparent text (gradient fill)
    (finding,) = browser_checks([_m(light, white, font=20)], gif)
    assert finding.severity == "warning" and "2.96:1" in finding.message

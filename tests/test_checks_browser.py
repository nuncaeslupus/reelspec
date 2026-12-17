"""Browser checks and the `check` verb: every seeded defect is found, clean boards pass."""

import json
import re
from pathlib import Path

import pytest

from reelspec import render
from reelspec.checks.browser import FONT_MIN_PX, browser_checks
from reelspec.cli import main
from reelspec.presets import preset

ROOT = Path(__file__).resolve().parents[1]
DEFECTS = ROOT / "examples" / "defects"
CLEAN = ROOT / "examples" / "clean"


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


@pytest.mark.parametrize("path", sorted(DEFECTS.glob("*.yaml")), ids=lambda p: p.name)
def test_browser_checks_find_every_seeded_defect(path: Path) -> None:
    """Recall 1.0 over the whole defect corpus (static and browser), and nothing else."""
    found = [(f.code, f.pointer) for f in render.check(path).findings]
    assert found == [_expected(path)]


@pytest.mark.parametrize("path", sorted(CLEAN.glob("*.yaml")), ids=lambda p: p.name)
def test_check_clean_examples_exit_zero(path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, "findings": []}


def test_check_exit_codes_and_text_output(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["check", str(DEFECTS / "overflow-title.yaml")]) == 1
    assert "error E-OVERFLOW /scenes/0/title/text" in capsys.readouterr().err
    assert main(["check", str(DEFECTS / "reading-time-short-dur.yaml")]) == 0  # warning only
    assert "warning W-READING-TIME" in capsys.readouterr().err
    assert main(["check", str(CLEAN / "readme-demo.yaml"), "--preset", "nope"]) == 2
    assert main(["check", str(ROOT / "examples" / "nope.yaml")]) == 2


def test_check_preset_flag_overrides_board_preset(capsys: pytest.CaptureFixture[str]) -> None:
    # The Reels safe area covers the bottom third, where the board's caption sits.
    board = str(DEFECTS / "safe-area-caption.yaml")
    assert main(["check", board, "--preset", "readme-gif", "--json"]) == 0
    capsys.readouterr()


def _m(pointer: str, x: float, y: float, w: float, h: float, **kw: float) -> dict[str, object]:
    need = {"w": kw.get("nw", w), "h": kw.get("nh", h)}
    box = {"x": x, "y": y, "w": w, "h": h}
    return {"pointer": pointer, "locale": "en", "box": box, "needed": need,
            "lines": 1, "fontPx": kw.get("font", 40)}  # fmt: skip


def test_browser_checks_rules() -> None:
    gif = preset("readme-gif")  # 1280x720 shown 800 wide (x0.625), no safe area
    measures = [
        _m("/scenes/0/title/text", 100, 300, 600, 60),  # fine
        _m("/scenes/0/title/sub", 100, 300, 600, 60, nh=130),  # needs two more lines
        _m("/scenes/1/chat/user", 100, 300, 600, 60, font=18),  # 11.25 px at 800
        _m("/scenes/2/title/text", 100, -50, 600, 820),  # runs past the frame
        _m("/scenes/2/title/sub", 0, 0, 0, 0, font=1),  # not shown: ignored
    ]
    found = [(f.code, f.pointer, f.scene) for f in browser_checks(measures, gif)]
    assert found == [
        ("E-OVERFLOW", "/scenes/0/title/sub", 0),
        ("E-FONT-MIN", "/scenes/1/chat/user", 1),
        ("E-OVERFLOW", "/scenes/2/title/text", 2),
    ]
    assert FONT_MIN_PX == 12


def test_safe_area_margins_top_right_bottom_left() -> None:
    reels = preset("instagram-reels")  # 1080x1920, safe area 270,65,670,65
    measures = [
        _m("/scenes/0/title/text", 100, 900, 600, 60),  # fine
        _m("/scenes/0/title/sub", 100, 200, 600, 60),  # top
        _m("/scenes/1/title/text", 500, 900, 560, 60),  # right
        _m("/scenes/1/title/sub", 100, 1300, 600, 60),  # bottom
        _m("/scenes/2/title/text", 30, 900, 600, 60),  # left
    ]
    found = [
        (f.pointer, f.message.split("(")[1].split(")")[0]) for f in browser_checks(measures, reels)
    ]
    assert found == [
        ("/scenes/0/title/sub", "top"),
        ("/scenes/1/title/text", "right"),
        ("/scenes/1/title/sub", "bottom"),
        ("/scenes/2/title/text", "left"),
    ]

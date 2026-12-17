"""Static checks: each seeded-defect board yields exactly its code; clean boards yield nothing."""

import re
from pathlib import Path

import pytest

from reelspec.checks.static import STATIC_CODES, check_file, static_checks
from reelspec.estimate import estimate_gif_bytes
from reelspec.presets import preset

ROOT = Path(__file__).resolve().parents[1]
DEFECTS = ROOT / "examples" / "defects"
CLEAN = ROOT / "examples" / "clean"
BROWSER_CODES = {"E-OVERFLOW", "E-FONT-MIN", "E-SAFE-AREA", "W-READING-TIME"}


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _boards(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.yaml"))


def _static_defects() -> list[Path]:
    return [p for p in _boards(DEFECTS) if _expected(p)[0] in STATIC_CODES]


def test_defect_corpus_has_one_board_per_code() -> None:
    codes = [_expected(p)[0] for p in _boards(DEFECTS)]
    assert set(codes) >= STATIC_CODES | BROWSER_CODES
    assert {"E-ASSET", "E-VAR", "E-TARGET", "E-LENGTH", "E-SIZE-BUDGET"} == STATIC_CODES


@pytest.mark.parametrize("path", _static_defects(), ids=lambda p: p.name)
def test_static_checks_find_every_seeded_defect(path: Path) -> None:
    code, pointer = _expected(path)
    found = [(f.code, f.pointer) for f in check_file(path)]
    assert found == [(code, pointer)]


@pytest.mark.parametrize(
    "path",
    [p for p in _boards(DEFECTS) if _expected(p)[0] in BROWSER_CODES],
    ids=lambda p: p.name,
)
def test_browser_defect_boards_pass_static_checks(path: Path) -> None:
    assert check_file(path) == []


@pytest.mark.parametrize("path", _boards(CLEAN), ids=lambda p: p.name)
def test_static_checks_clean_examples_no_findings(path: Path) -> None:
    assert check_file(path) == []


def test_clean_corpus_has_three_boards_and_the_reference() -> None:
    names = {p.name for p in _boards(CLEAN)}
    assert len(names) >= 3
    assert (CLEAN / "readme-demo.yaml").read_text() == (
        ROOT / "examples" / "readme-demo.yaml"
    ).read_text()


def test_target_checks_cover_ids_focus_and_stages() -> None:
    board = {
        "version": 1,
        "title": "t",
        "scenes": [
            {"title": {"text": "a"}, "id": "intro"},
            {"title": {"text": "b"}, "id": "intro"},
            {"zoom": {"a": {"html": "a"}, "b": {"html": "b"}, "focus": [1.5, 0.5]}},
            {
                "board": {
                    "data": {
                        "columns": ["todo", "done"],
                        "steps": ["s1"],
                        "cards": [
                            {"id": "c", "title": "x", "stages": ["todo"]},
                            {"id": "c", "title": "y", "stages": ["doing"]},
                        ],
                    }
                }
            },
        ],
    }
    found = sorted((f.code, f.pointer) for f in static_checks(board))
    assert found == [
        ("E-TARGET", "/scenes/1/id"),
        ("E-TARGET", "/scenes/2/zoom/focus"),
        ("E-TARGET", "/scenes/3/board/data/cards/1/id"),
        ("E-TARGET", "/scenes/3/board/data/cards/1/stages/0"),
    ]


def test_estimate_grows_with_length_and_size() -> None:
    gif = preset("readme-gif")
    assert 0 < estimate_gif_bytes(gif, 10) < estimate_gif_bytes(gif, 20)
    assert estimate_gif_bytes(gif, 20) < gif.budget_bytes

"""`check` gaps (spec section 5, v0.5 contracts, "Fixes and `check` gaps (R21)").

Gate: `check_gap_recall >= 1.0`: each board in `examples/defects/v05/` yields exactly its
expected code and pointer (a missed or extra finding counts against it).

- `W-CONTRAST` measures text against the topmost painted shape under it, then the
  background: light text on a light shape over a dark background is flagged.
- Text clipped by a `card` or `list` box gives `E-OVERFLOW` (pointer to the element), even
  when the clipped row is wholly hidden.
- `examples/clean` gains no finding (`false_positives == 0`).
"""

import re
from pathlib import Path

from reelspec import render
from reelspec.checks.browser import browser_checks
from reelspec.presets import preset

ROOT = Path(__file__).resolve().parents[1]
DEFECTS = ROOT / "examples" / "defects" / "v05"
CLEAN = ROOT / "examples" / "clean"
EXPECT = re.compile(r"^# expect: (\S+) (\S+)$")


def _expected(path: Path) -> tuple[str, str]:
    match = EXPECT.match(path.read_text().splitlines()[0])
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings]


def _exact(name: str) -> bool:
    path = DEFECTS / name
    return _found(path) == [_expected(path)]


def test_contrast_text_on_low_contrast_shape_gives_w_contrast() -> None:
    assert _exact("contrast-shape.yaml")


def test_card_third_row_clipped_gives_e_overflow() -> None:
    assert _exact("card-clipped.yaml")


def test_list_hidden_third_row_gives_e_overflow() -> None:
    assert _exact("list-clipped.yaml")


def test_check_gap_recall_is_one() -> None:
    boards = sorted(DEFECTS.glob("*.yaml"))
    recall = sum(_exact(p.name) for p in boards) / len(boards)
    print(f"check_gap_recall = {recall} over {len(boards)} boards")
    assert len(boards) >= 3 and recall >= 1.0


def test_clean_examples_have_no_new_findings() -> None:
    hits = {p.name: f for p in sorted(CLEAN.glob("*.yaml")) if (f := _found(p))}
    assert len(hits) == 0, hits  # false_positives


def test_row_hidden_whole_by_its_list_gives_e_overflow_only() -> None:
    hidden = {"x": 0, "y": 0, "w": 0, "h": 0}
    m = {"pointer": "/scenes/0/canvas/elements/0", "locale": "en", "box": hidden,
         "needed": {"w": 60, "h": 20}, "lines": 1, "fontPx": 17, "bold": False,
         "color": [255, 255, 255, 1], "bg": [255, 255, 255],
         "clipped": {"w": 60, "h": 20}}  # fmt: skip
    found = [f.code for f in browser_checks([m], preset("youtube"))]
    assert found == ["E-OVERFLOW"]
    assert browser_checks([{**m, "clipped": None}], preset("youtube")) == []

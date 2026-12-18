"""Fixes found while building v0.3 (spec section 5, v0.4 contracts, "Fixes from v0.3").

Gate: `fix_regressions_failing == 0`, the number of these tests that fail:

- `numbers` value labels are measured: one that runs past its room gives `E-OVERFLOW`
  (the room ends at the `big` panel, else at the row's edge); a label taller than its bar
  row too.
- `terminal` grows its window to its lines (at most the safe area), so lines that would fit
  on the page are not clipped; a short session keeps the v0.1 size.
- Findings of a board without `locales` carry no `locale`.
- Value labels are bold, so WCAG's large-text contrast (14 pt bold) applies to them.
- A `button` renders the same frame whatever was seeked before it, with something moving
  over it.
"""

import hashlib
from pathlib import Path
from typing import Any

import yaml

from reelspec import render, timeline
from reelspec.checks.browser import browser_checks
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1280, 720)
PANEL_BOX = """() => { const r = document.querySelector('.scene .panel').getBoundingClientRect();
  return [r.top, r.bottom, r.height]; }"""


def _write(tmp_path: Path, scenes: list[dict[str, Any]], **extra: Any) -> Path:
    path = tmp_path / "board.yaml"
    board = {"version": 1, "title": "fix", "preset": "readme-gif", **extra, "scenes": scenes}
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings if f.severity != "info"]


ITEMS = [{"label": "duplicates", "value": 6.2}, {"label": "old installers", "value": 3.8}]


def test_numbers_label_overflow_flagged(tmp_path: Path) -> None:
    ok = {"numbers": {"title": "Space freed", "unit": "GB", "decimals": 1, "items": ITEMS}}
    assert _found(_write(tmp_path, [ok])) == []
    long_unit = {"numbers": {"unit": "gigabytes reclaimed per week on average", "items": ITEMS}}
    assert ("E-OVERFLOW", "/scenes/0/numbers/items/0/value") in _found(
        _write(tmp_path, [long_unit])
    )
    # with a `big` panel, the value's room ends where the panel starts
    big = {
        "numbers": {
            "unit": "GB per week",
            "decimals": 3,
            "items": ITEMS,
            "big": {"label": "total", "to": 10},
        }
    }
    assert ("E-OVERFLOW", "/scenes/0/numbers/items/0/value") in _found(_write(tmp_path, [big]))
    # a label that wraps taller than its bar row overlaps the next row
    tall = [{**ITEMS[0], "label": "duplicate files found in every synced folder you own"}, ITEMS[1]]
    found = _found(_write(tmp_path, [{"numbers": {"items": tall}}]))
    assert found == [("E-OVERFLOW", "/scenes/0/numbers/items/0/label")]


def test_bold_value_labels_are_large_text() -> None:
    """WCAG's large text includes 14 pt (18.66 px) bold: a bold 22 px value label at 4.1:1
    passes, regular weight does not."""
    box = {"x": 100, "y": 100, "w": 200, "h": 40}
    m = {"pointer": "/scenes/0/numbers/items/0/value", "box": box, "needed": box, "lines": 1,
         "fontPx": 22, "color": [124, 124, 124, 1], "bg": [255, 255, 255]}  # fmt: skip
    found = [f.code for f in browser_checks([m], preset("readme-gif"))]
    assert found == ["W-CONTRAST"]
    assert browser_checks([{**m, "bold": True}], preset("readme-gif")) == []


def _lines(n: int) -> list[dict[str, str]]:
    return [{"out": f"line {i}: sorted"} for i in range(n)]


def _panel(session: Session, path: Path) -> list[float]:
    board = resolve(yaml.safe_load(path.read_text()), path.parent).board
    timeline.load(session, render.page_board(board, preset("readme-gif")))
    box: list[float] = session.page.evaluate(PANEL_BOX)
    return box


def test_terminal_fits_lines(tmp_path: Path) -> None:
    many = _write(tmp_path, [{"terminal": {"lines": _lines(14)}}])
    assert _found(many) == []
    with Session(SIZE) as session:
        top, bottom, height = _panel(session, many)
        assert height > 470 and top >= 0 and bottom <= SIZE[1]
        # a short session keeps the v0.1 size
        few = _write(tmp_path, [{"terminal": {"lines": _lines(2)}}])
        assert _panel(session, few)[2] == 470
        # at most the safe area (the whole frame on readme-gif): 40 lines do not grow past it
        top, bottom, _ = _panel(session, _write(tmp_path, [{"terminal": {"lines": _lines(40)}}]))
        assert top >= 0 and bottom <= SIZE[1]


def test_unlocalized_findings_have_no_locale(tmp_path: Path) -> None:
    defect = ROOT / "examples" / "defects" / "overflow-title.yaml"
    plain = render.check(defect).findings
    assert [f.code for f in plain] == ["E-OVERFLOW"]
    assert [f.locale for f in plain] == [None] and "locale" not in plain[0].to_dict()
    board = yaml.safe_load(defect.read_text())
    localized = render.check(_write(tmp_path, board["scenes"], locales=["en"])).findings
    assert [(f.code, f.locale) for f in localized] == [("E-OVERFLOW", "en")]


def _seek_order_diffs(session: Session, elements: list[Any], tl: list[Any]) -> int:
    canvas = {"size": [1080, 608], "elements": elements, "timeline": tl}
    scene = {"canvas": canvas, "dur": 2.0, "transition": "cut"}
    resolved = resolve({"version": 1, "title": "seek", "scenes": [scene]}, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)
    times = [round(0.05 * i, 2) for i in range(30)]

    def shot(t: float) -> str:
        session.seek(t)
        return hashlib.sha256(session.screenshot("png")).hexdigest()

    forward = {t: shot(t) for t in times}
    backward = {t: shot(t) for t in reversed(times)}
    return sum(forward[t] != backward[t] for t in times)


def test_button_seek_order_independent() -> None:
    button = {"id": "b", "type": "button", "text": "Dock", "at": [420, 280, 120, 60]}
    block = {
        "id": "s",
        "type": "shape",
        "kind": "rect",
        "fill": "accent",
        "at": [300, 260, 100, 100],
    }
    window = {"id": "w", "type": "frame-window", "title": "Notes", "at": [140, 80, 520, 340]}
    diffs = 0
    with Session(SIZE) as session:
        for by in (200, 230, 260):  # a shape slides over the button, landing at several offsets
            slide = {"at": 0.2, "target": "s", "action": "slide-in", "from": "left", "by": by}
            diffs += _seek_order_diffs(session, [button, block], [{**slide, "dur": 1}])
        genie = {"at": 0.2, "target": "w", "action": "genie-out", "to": "b", "dur": 1}
        diffs += _seek_order_diffs(session, [window, button], [genie])
    print(f"button_seek_order_diffs = {diffs}")
    assert diffs == 0

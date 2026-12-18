"""Gap-study bugs and v0.4 follow-ups (spec section 5, v0.5 contracts, "Fixes and `check`
gaps (R21)").

Gate: `gap_bug_repros_failing == 0`, the number of these tests that fail:

- A non-string scalar where a string is expected (`title: 1`), or a bare `on:` key (YAML
  reads it as `true`), gives `E-SCHEMA` with a pointer, never a crash.
- An element whose first action is an exit is visible again after a later entry.
- An `svg` with a box under 8 px on one axis draws at its declared size.
- A `counter` inside the frame gets no `E-OVERFLOW`.
- `terminal` on a vertical preset: its lines fill at least half the window, at or above
  `E-FONT-MIN`.
- `numbers`: a long label on a vertical preset gives `E-OVERFLOW` (regression board).
"""

import io
from pathlib import Path
from typing import Any

import yaml
from PIL import Image

from reelspec import render, timeline
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

SHORTS = "youtube-shorts"


def _write(tmp_path: Path, scenes: list[dict[str, Any]], preset_name: str) -> Path:
    path = tmp_path / "board.yaml"
    board = {"version": 1, "title": "fix", "preset": preset_name, "scenes": scenes}
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings if f.severity != "info"]


def _load(session: Session, path: Path) -> None:
    board = resolve(yaml.safe_load(path.read_text()), path.parent).board
    timeline.load(session, render.page_board(board, preset(board["preset"])))


def _canvas(elements: list[dict[str, Any]], tl: list[dict[str, Any]] | None = None) -> Any:
    return {"dur": 2, "canvas": {"bg": "#ffffff", "elements": elements, "timeline": tl or []}}


EL = "/scenes/0/canvas/elements/0"


def test_schema_numeric_title_gives_e_schema_not_crash(tmp_path: Path) -> None:
    card = {"id": "c1", "type": "card", "at": [36, 170, 240, 90], "title": 1, "text": "hi"}
    found = _found(_write(tmp_path, [_canvas([card])], "blog-walkthrough"))
    assert found == [("E-SCHEMA", EL + "/title")]


def test_schema_bool_on_connector_row_gives_e_schema_not_crash(tmp_path: Path) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(  # a bare `on` key: YAML 1.1 reads it as the boolean true
        "version: 1\ntitle: t\npreset: blog-walkthrough\nscenes:\n  - dur: 2\n    canvas:\n"
        "      elements:\n        - { id: c, type: connector-row, name: GitHub, on: false }\n"
    )
    findings = render.check(path).findings
    assert [(f.code, f.pointer) for f in findings] == [("E-SCHEMA", EL + "/True")]
    assert "quote" in findings[0].message


def test_fade_in_after_initial_exit_makes_element_visible(tmp_path: Path) -> None:
    box = {"id": "a", "type": "shape", "kind": "rect", "fill": "accent", "at": [100, 100, 200, 100]}
    tl = [
        {"at": 0, "target": "a", "action": "fade-out", "dur": 0.4},
        {"at": 1, "target": "a", "action": "fade-in", "dur": 0.4},
    ]
    opacity = "() => +getComputedStyle(document.querySelector('[data-el=\"a\"]')).opacity"
    with Session((1080, 608)) as session:
        _load(session, _write(tmp_path, [_canvas([box], tl)], "blog-walkthrough"))
        seen = {}
        for t in (0.0, 0.6, 1.2, 1.9, 0.6):
            session.seek(t)
            seen[t] = session.page.evaluate(opacity)
    assert seen[0.0] == 1 and seen[0.6] == 0 and 0 < seen[1.2] < 1 and seen[1.9] == 1


def test_svg_four_px_tall_draws_pixels(tmp_path: Path) -> None:
    def line(h: int) -> dict[str, Any]:
        svg = (
            f"<svg viewBox='0 0 600 {h}'><line x1='0' y1='{h / 2}' x2='600' y2='{h / 2}'"
            " stroke='#c2532f' stroke-width='2' stroke-dasharray='6 4'/></svg>"
        )
        return {"type": "svg", "at": [100, 100 if h == 4 else 200, 600, h], "src": {"html": svg}}

    with Session((1080, 608)) as session:
        _load(session, _write(tmp_path, [_canvas([line(4), line(40)])], "blog-walkthrough"))
        session.seek(1.9)
        img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    k = img.width / 1080  # blog-walkthrough's page is its design size scaled

    def inked(y0: float, y1: float) -> int:  # 1 when any pixel in the band is not white
        band = img.crop((int(100 * k), int(y0 * k), int(700 * k), int(y1 * k) + 1))
        lo = band.convert("L").getextrema()[0]
        return int(isinstance(lo, (int, float)) and lo < 250)

    assert inked(198, 242) > 0  # the 40 px line draws
    assert inked(99, 105) > 0  # and so does the 4 px one, inside its own box


def test_counter_inside_frame_has_no_overflow_finding(tmp_path: Path) -> None:
    counter = {"id": "res", "type": "counter", "at": [860, 380, 200, 120], "value": 0,
               "suffix": "%", "label": "accuracy"}  # fmt: skip
    count = {"at": 0.6, "target": "res", "action": "count", "from": 0, "to": 97, "dur": 0.8}
    found = _found(_write(tmp_path, [_canvas([counter], [count])], "blog-walkthrough"))
    assert [c for c, _ in found if c == "E-OVERFLOW"] == []


LINES_JS = """() => {
  const p = document.querySelector('.scene .panel'), pre = p.querySelector('pre');
  const r = document.createRange(); r.selectNodeContents(pre);
  const font = parseFloat(getComputedStyle(pre).fontSize);
  return [r.getBoundingClientRect().height, p.getBoundingClientRect().height, font]; }"""


def test_terminal_vertical_preset_lines_fill_half_window(tmp_path: Path) -> None:
    lines = [{"cmd": "pipx install tidyup"}, {"out": "installed tidyup 1.4.0"}]
    path = _write(tmp_path, [{"terminal": {"lines": lines}}], SHORTS)
    assert _found(path) == []  # no E-FONT-MIN, no overflow
    with Session(tuple(preset(SHORTS).size)) as session:  # type: ignore[arg-type]
        _load(session, path)
        session.seek(3.0)
        text_h, window_h, font = session.page.evaluate(LINES_JS)
    assert text_h >= window_h / 2
    assert font > 24  # larger than the landscape default


def test_numbers_long_label_vertical_gives_e_overflow(tmp_path: Path) -> None:
    items = [
        {"label": "duplicate files found in every synced folder you own", "value": 6.2},
        {"label": "old installers", "value": 3.8},
    ]
    found = _found(_write(tmp_path, [{"numbers": {"unit": "GB", "items": items}}], SHORTS))
    assert ("E-OVERFLOW", "/scenes/0/numbers/items/0/label") in found


def test_schema_int_key_gives_e_schema_not_crash(tmp_path: Path) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(
        "version: 1\ntitle: t\npreset: blog-walkthrough\nscenes:\n  - dur: 2\n    canvas:\n"
        "      elements:\n        - { id: c, type: connector-row, name: GitHub, 1: x }\n"
    )
    findings = render.check(path).findings
    assert [f.code for f in findings] == ["E-SCHEMA"]

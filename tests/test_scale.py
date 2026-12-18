"""Template scaling to the preset's design size, and the template size knobs (v0.4 T3).

Templates are laid out for 1280x720; a larger landscape preset scales them by
min(W/1280, H/720) and a vertical one by min(W/720, H/1280), never below 1, so a
1280x720 frame (and every v0.1 frame) is drawn as before.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from test_v01_compat import v01_frame_hash_diffs

from reelspec.canvas_presets.device import expand as expand_device
from reelspec.resolve import resolve
from reelspec.runtime import Session

SHOT = {"html": "<div style='width:100%;height:100%;background:#eee'></div>"}
# The on-screen box of each template's main part, in page px.
BOX = {
    "window": ".result/..",  # the box; each shot drifts inside it
    "terminal": ".panel",
    "compare": ".compare",
    "chat": ".chat",
    "split": ".panel/..",  # the row holding code and result
}
KNOB_SCENES: dict[str, dict[str, Any]] = {
    "window": {"items": [{"result": SHOT}]},
    "terminal": {"lines": [{"cmd": "ls"}]},
    "compare": {"from": SHOT, "to": SHOT},
    "chat": {"user": "hi", "agent": "hello"},
    "split": {"code": "x = 1", "result": SHOT},
}
BOX_JS = """(sel) => { const [css, up] = sel.split('/'), e = document.querySelector(css);
  const r = (up ? e.parentElement : e).getBoundingClientRect();
  return { x: r.left, y: r.top, w: r.width, h: r.height }; }"""


def _load(session: Session, scenes: list[dict[str, Any]], tmp: Path) -> dict[str, Any]:
    res = resolve({"version": 1, "title": "scale", "scenes": scenes}, tmp)
    assert res.ok, res.findings
    timeline = session.load(res.board)
    session.seek(timeline["total"] - 0.05)
    return timeline


# First: render opens its own browser, which can't run beside the shared session below.
def test_v01_hashes_unchanged() -> None:
    assert v01_frame_hash_diffs() == 0


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _title_share(session: Session, size: tuple[int, int], tmp: Path) -> float:
    """The title's text height as a share of the frame's short side."""
    session.reset(size)
    _load(session, [{"title": {"text": "reelspec"}}], tmp)
    text = next(m for m in session.measure() if m["pointer"] == "/scenes/0/title/text")
    return float(text["text"]["h"]) / min(size)


def test_templates_scale_on_wide_and_vertical(session: Session, tmp_path: Path) -> None:
    base = _title_share(session, (1280, 720), tmp_path)
    for size in ((1920, 1080), (1080, 1920)):
        share = _title_share(session, size, tmp_path)
        assert abs(share - base) <= 0.1 * base, (size, share, base)


@pytest.mark.parametrize("name", list(KNOB_SCENES))
def test_template_width_knob_changes_box(session: Session, name: str, tmp_path: Path) -> None:
    def width(knobs: dict[str, Any]) -> float:
        session.reset((1280, 720))
        _load(session, [{name: {**KNOB_SCENES[name], **knobs}}], tmp_path)
        return float(session.page.evaluate(BOX_JS, BOX[name])["w"])

    assert abs(width({"width": "50%"}) - 640) <= 1
    assert abs(width({"width": 500}) - 500) <= 1
    assert abs(width({"width": 500, "scale": 0.5}) - 250) <= 1


@pytest.mark.parametrize("name", ["window", "terminal", "compare"])
def test_template_height_knob_changes_box(session: Session, name: str, tmp_path: Path) -> None:
    session.reset((1280, 720))
    _load(session, [{name: {**KNOB_SCENES[name], "height": 300}}], tmp_path)
    assert abs(session.page.evaluate(BOX_JS, BOX[name])["h"] - 300) <= 1


def test_width_knob_is_scaled_on_wide_presets(session: Session, tmp_path: Path) -> None:
    session.reset((1920, 1080))
    _load(session, [{"window": {**KNOB_SCENES["window"], "width": 400}}], tmp_path)
    assert abs(session.page.evaluate(BOX_JS, BOX["window"])["w"] - 600) <= 1


@pytest.mark.parametrize("name", list(KNOB_SCENES))
def test_vertical_defaults_fit_the_frame(session: Session, name: str, tmp_path: Path) -> None:
    session.reset((1080, 1920))
    _load(session, [{name: KNOB_SCENES[name]}], tmp_path)
    box = session.page.evaluate(BOX_JS, BOX[name])
    assert box["x"] >= 0 and box["x"] + box["w"] <= 1080, box


def test_bad_width_knob_is_a_schema_error(tmp_path: Path) -> None:
    scene = {"window": {**KNOB_SCENES["window"], "width": "wide"}}
    board = {"version": 1, "title": "t", "scenes": [scene]}
    assert not resolve(board, tmp_path).ok


def test_device_knobs_size_the_shell() -> None:
    def shell(**knobs: Any) -> list[Any]:
        canvas, _ = expand_device({"screen": "shot.png", **knobs})
        at: list[Any] = canvas["elements"][0]["at"]
        return at[2:]

    assert shell() == [280, 560]
    assert shell(width=200, height=400) == [200, 400]
    assert shell(height="50%") == [280, 360]
    assert shell(scale=0.5) == [140, 280]

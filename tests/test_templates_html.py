"""`{html}` fields keep the author's inline styles: the padding an author sets shows on screen."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.resolve import resolve
from reelspec.runtime import Session

PAD = 40
HTML = {"html": f"<div class='au' style='font:28px sans-serif;padding:{PAD}px'>Padded text</div>"}
SCENES: list[dict[str, Any]] = [
    {"compare": {"from": HTML, "to": HTML}},
    {"window": {"items": [{"result": HTML}]}},
    {"chat": {"user": "u", "agent": "a", "result": HTML}},
]
# Per author element: its computed padding, the gap from its box to its text, and the gap
# from the visible frame (the .compare or .result box, inside its border) to its box.
MEASURE = """() => [...document.querySelectorAll('.au')].map((e) => {
  const host = e.closest('.compare, .result'), hb = host.getBoundingClientRect();
  const r = document.createRange(); r.selectNodeContents(e);
  const b = e.getBoundingClientRect(), t = r.getBoundingClientRect();
  return { pad: parseFloat(getComputedStyle(e).paddingLeft), text: t.left - b.left,
           inset: b.left - hb.left - host.clientLeft };
})"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _losses(session: Session, scene: dict[str, Any], tmp: Path) -> tuple[int, list[Any]]:
    res = resolve({"version": 1, "title": "html", "scenes": [scene]}, tmp)
    assert res.ok, res.findings
    timeline = session.load(res.board)
    session.seek(timeline["total"] - 0.05)
    boxes: list[dict[str, float]] = session.page.evaluate(MEASURE)
    assert boxes
    lost = [b for b in boxes if b["pad"] != PAD or abs(b["text"] - PAD) > 1 or abs(b["inset"]) > 1]
    return len(lost), boxes


@pytest.mark.parametrize("scene", SCENES, ids=lambda s: next(iter(s)))
def test_html_field_keeps_inline_padding(
    session: Session, scene: dict[str, Any], tmp_path: Path
) -> None:
    html_field_style_losses, boxes = _losses(session, scene, tmp_path)
    assert html_field_style_losses == 0, boxes

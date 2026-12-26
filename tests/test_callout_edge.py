"""A callout near the frame's edge slides along to stay inside, its line still on the target."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from reelspec import timeline
from reelspec.resolve import resolve
from reelspec.runtime import Session

WHERE = """() => {
  const all = document.querySelector("[data-el='x']"), line = all.querySelector('line');
  const m = line.getScreenCTM();
  const text = [...all.querySelectorAll('div')].pop().getBoundingClientRect();
  const s = document.querySelector("[data-el='box']").getBoundingClientRect();
  return { left: text.left, top: text.top, right: text.right, bottom: text.bottom,
    x: m.e + m.a * line.x1.baseVal.value, y: m.f + m.d * line.y1.baseVal.value,
    tx: s.x + s.width / 2, ty: s.y + s.height / 2, k: s.width / 20 }; }"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _where(session: Session, tmp_path: Path, at: list[int], side: str) -> dict[str, float]:
    box = {"id": "box", "type": "shape", "kind": "rect", "at": at}
    note = {"id": "x", "type": "callout", "target": "box", "side": side, "text": "A long note here"}
    canvas = {"size": [1920, 1080], "elements": [box, note]}
    raw = {"version": 1, "title": "t", "scenes": [{"dur": 2, "canvas": canvas}]}
    timeline.load(session, resolve(raw, tmp_path).board)
    session.seek(1)
    found: dict[str, float] = session.page.evaluate(WHERE)
    return found


@pytest.mark.parametrize("side", ["top", "bottom"])
@pytest.mark.parametrize("x", [2, 60, 950, 1840, 1898])
def test_it_stays_in_the_frame(session: Session, tmp_path: Path, x: int, side: str) -> None:
    w = _where(session, tmp_path, [x, 500, 20, 20], side)
    assert w["left"] >= 15 * w["k"] and w["right"] <= 1905 * w["k"]
    assert w["left"] < w["x"] < w["right"]
    if 20 < x < 1880:
        assert w["x"] == pytest.approx(w["tx"], abs=1)
    if x == 950:
        assert (w["left"] + w["right"]) / 2 == pytest.approx(w["tx"], abs=1)


@pytest.mark.parametrize("y", [2, 1058])
def test_beside_its_target_it_slides_up_or_down(session: Session, tmp_path: Path, y: int) -> None:
    w = _where(session, tmp_path, [500, y, 20, 20], "right")
    assert w["top"] >= 15 * w["k"] and w["bottom"] <= 1065 * w["k"]
    assert w["top"] < w["y"] < w["bottom"]

"""The `periods` element (elements_periods.py, runtime/elements/periods.js): a strip of named
stretches, to scale, with their limits."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.checks.browser import browser_checks
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

BOX = [100, 100, 1000, 200]
DAY = [(8, "Low"), (10, "Mid"), (14, "High"), (18, "Mid"), (22, "High"), (24, "Mid")]
SEEN = """(sel) => [...document.querySelectorAll(sel)].map((n) => {
  const r = n.getBoundingClientRect();
  return [r.x, r.y, r.width, r.height, +(n.getAttribute('opacity') ?? 1), n.textContent,
    getComputedStyle(n).fill];
})"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


def _board(*more: dict[str, Any], **fields: Any) -> dict[str, Any]:
    items = [{"to": to, "text": text} for to, text in DAY]
    el = {"id": "day", "type": "periods", "at": BOX, "unit": "h", "items": items, **fields}
    canvas = {"size": [1280, 720], "elements": [el, *more]}
    return {"version": 1, "title": "t", "scenes": [{"canvas": canvas, "dur": 5}]}


def _load(session: Session, *more: dict[str, Any], **fields: Any) -> None:
    out = resolve(_board(*more, **fields), Path("."))
    assert [f for f in out.findings if f.severity == "error"] == []
    timeline.load(session, out.board)


def _seen(session: Session, t: float, sel: str) -> list[list[Any]]:
    session.seek(t)
    found: list[list[Any]] = session.page.evaluate(SEEN, sel)
    return found


def test_stretches_are_to_scale_and_share_a_colour_by_name(session: Session) -> None:
    _load(session)
    bars = _seen(session, 4, "[data-period] > rect")
    hours = [8, 2, 4, 4, 4, 2]
    scale = (bars[0][2] + 3) / 8
    assert all(abs(b[2] + 3 - n * scale) < 0.5 for b, n in zip(bars, hours, strict=True))
    assert bars[1][6] == bars[3][6] == bars[5][6] != bars[2][6] == bars[4][6]
    assert [b[5] for b in _seen(session, 4, "[data-period] > text")] == [name for _, name in DAY]
    limits = _seen(session, 4, "[data-limit]")
    assert [b[5].split("\u00a0")[0] for b in limits] == ["0", "8", "10", "14", "18", "22", "24"]
    assert limits[0][0] >= BOX[0] - 1 and limits[-1][0] + limits[-1][2] <= BOX[0] + BOX[2] + 1


def test_the_strip_grows_and_then_picks_one_out(session: Session) -> None:
    _load(session, start=1, dur=1, highlight=4, highlight_at=3)
    assert _seen(session, 0.5, "[data-period] > rect") == []
    assert 0 < len(_seen(session, 1.5, "[data-period] > rect")) < 6
    assert [g[4] for g in _seen(session, 2.5, "[data-period] > rect")] == [1] * 6
    dimmed = [g[4] for g in _seen(session, 4, "[data-period] > rect")]
    assert dimmed[4] == 1 and all(o < 0.4 for i, o in enumerate(dimmed) if i != 4)


def test_a_label_points_at_a_stretch(session: Session) -> None:
    _load(
        session, {"id": "n", "type": "callout", "target": "day#4", "text": "Peak", "side": "bottom"}
    )
    peak = _seen(session, 4, "[data-period='4'] > rect")[0]
    (box,) = _seen(session, 4, "[data-el='n']")
    assert abs((box[0] + box[2] / 2) - (peak[0] + peak[2] / 2)) < 2


def test_a_name_too_long_for_its_stretch_is_told(session: Session) -> None:
    items = [{"to": 1, "text": "A very long name for so little"}, {"to": 24, "text": "Rest"}]
    out = resolve(_board(items=items), Path("."))
    timeline.load(session, out.board)
    found = browser_checks(session.measure(), preset("youtube"))
    assert any("/items/0/text" in f.pointer for f in found)


@pytest.mark.parametrize(
    "fields",
    [
        {"items": [{"to": 5, "text": "a"}, {"to": 5, "text": "b"}]},
        {"from": 9},
        {"highlight": 6},
        {"highlight": [0, 9]},
    ],
)
def test_what_cannot_be_drawn_is_told(fields: dict[str, Any]) -> None:
    from reelspec.checks.static import static_checks

    out = resolve(_board(**fields), Path("."))
    found = out.findings if not out.ok else static_checks(out.board)
    assert [f.code for f in found if f.severity == "error"] == ["E-ELEMENT"]


def test_a_scene_lasts_until_the_last_stretch_is_picked() -> None:
    from reelspec.elements_run import self_span

    assert self_span({"type": "periods", "highlight": 1, "highlight_at": 6}) == 6.4
    assert self_span({"type": "chart", "highlight": {"max": {"at": 5}, "min": "red"}}) == 5.4


def test_page_and_check_agree_on_how_long_it_lasts(session: Session) -> None:
    from reelspec.canvas import anim

    picks = {"max": {"color": "red", "at": 3}, "min": "green"}
    chart = {"type": "chart", "data": [1, 2], "highlight": picks, "at": [0, 400, 300, 200]}
    for fields in ({"start": 1, "dur": 1}, {"highlight": 1, "highlight_at": 2}):
        for more in ([], [chart]):
            board = resolve(_board(*more, **fields), Path(".")).board
            assert session.anims(board) == [pytest.approx(anim(board["scenes"][0]))]

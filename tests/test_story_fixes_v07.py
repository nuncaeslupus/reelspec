"""Product issues the v0.7 story agent eval (T13, round 1) found, each pinned here.

- A `team` in `layout: page` on an 800 px frame kept four 200 px cards and clipped the
  fourth: grid-like story elements (`team`, `feature-grid`, `logo-wall`) now shrink their
  cards to the box, then wrap; and `check` reports an element whose content reaches past its
  box (`E-OVERFLOW`), such as a `kpi` whose suffix is wider than its `at` box.
- `W-EDGE`: a laid-out element that draws flush against the frame edge.
- `growth` writes each bar's value on it (a line's on its last point), and the bar chart's
  pulse sits above the value, clear of the bar.
- `title` with `layout: big` on a square preset sits at the vertical centre.
- The story-layouts reference's patterns (a kpi beside a chart, a row of kpis) check clean
  on the narrowest preset, with no `at`.
"""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render, timeline
from reelspec.checks.browser import _edges
from reelspec.resolve import load_board, resolve
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parent.parent
LAYOUTS = ROOT / "skills" / "reelspec" / "references" / "story-layouts.md"
PEOPLE = [{"name": n, "role": r} for n, r in
          (("Alex", "CEO"), ("Sam", "CTO"), ("Riley", "Design"), ("Jordan", "Growth"))]  # fmt: skip
RECTS = (
    "(sel) => [...document.querySelectorAll(sel)].map((n) => n.getBoundingClientRect().toJSON())"
)
Json = dict[str, Any]


def _board(scenes: list[Json], preset: str = "readme-gif") -> Json:
    return {"version": 1, "title": "fix", "preset": preset, "scenes": scenes}


def _page(*elements: Json, dur: float = 4) -> Json:
    return {"dur": dur, "canvas": {"layout": "page", "elements": list(elements)}}


def _padded(*items: Json) -> Json:
    return {"type": "stack", "size": "fill", "pad": 40, "justify": "center", "items": list(items)}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((800, 450)) as s:
        yield s


@pytest.fixture
def check(session: Session, tmp_path: Path) -> Any:
    """`check`'s findings on a board, as (code, pointer), in the module's browser."""

    def run(board: Json) -> list[tuple[str, str]]:
        path = tmp_path / "board.yaml"
        path.write_text(yaml.safe_dump(board, sort_keys=False))
        resolved = load_board(path, font_mode="offline")
        preset = render.pick_preset(resolved.board, None, path.parent)
        session.reset(preset.size)
        tl = timeline.load(session, render.page_board(resolved.board, preset))
        out = render.Outcome()
        found = [*resolved.findings, *render.run_checks(session, resolved, tl, preset, out)]
        return [(f.code, f.pointer) for f in found]

    return run


def _load(session: Session, board: Json, size: tuple[int, int] = (800, 450)) -> None:
    out = resolve(board, Path("."), font_mode="offline")
    assert out.ok, out.findings
    session.reset(size)
    timeline.load(session, out.board)


def _rects(session: Session, sel: str) -> list[Json]:
    rects: list[Json] = session.page.evaluate(RECTS, sel)
    return rects


# ---- 1. grid-like story elements fit their box; content past a box is E-OVERFLOW


def test_team_in_page_shrinks_its_cards_to_the_frame(session: Session, check: Any) -> None:
    team = {"type": "team", "cols": 4, "people": PEOPLE}
    _load(session, _board([_page(team)]))
    session.seek(3.5)
    cards = _rects(session, "[data-person]")
    assert len(cards) == 4
    assert max(c["right"] for c in cards) <= 800 + 0.5  # the 4th card used to end at 1064
    assert len({round(c["top"]) for c in cards}) == 1  # one row: they shrank, not wrapped
    assert ("E-OVERFLOW", "/scenes/0/canvas/elements/0") not in check(_board([_page(team)]))


def test_grid_like_elements_wrap_when_cards_cannot_shrink_enough(session: Session) -> None:
    people = PEOPLE + [{"name": "Casey"}, {"name": "Morgan"}]
    team = {"type": "team", "cols": 6, "people": people}
    items = [{"icon": "zap", "title": f"Feature {k}"} for k in range(4)]
    grid = {"type": "feature-grid", "cols": 4, "items": items}
    _load(session, _board([_page(_padded(team)), _page(_padded(grid))]))
    for at, sel in ((3.5, "[data-person]"), (7.5, "[data-feature]")):
        session.seek(at)
        cards = _rects(session, sel)
        assert len({round(c["top"]) for c in cards}) == 2, sel  # wrapped to two lines
        assert min(c["left"] for c in cards) >= 40 - 0.5 and max(c["right"] for c in cards) <= 760.5


def test_check_reports_content_wider_than_its_box(check: Any) -> None:
    """The eval's investor update: '26 months' in a 360 px `at` box reached the frame edge."""
    kpi = {"type": "kpi", "at": [390, 170, 360, 160], "value": 26, "suffix": " months",
           "label": "Runway"}  # fmt: skip
    found = check(_board([{"dur": 3, "canvas": {"elements": [kpi]}}]))
    assert ("E-OVERFLOW", "/scenes/0/canvas/elements/0") in found
    roomy = {**kpi, "at": [190, 170, 560, 160]}
    found = check(_board([{"dur": 3, "canvas": {"elements": [roomy]}}]))
    assert [c for c, _ in found if c == "E-OVERFLOW"] == []


# ---- 2. W-EDGE


def test_w_edge_flags_a_laid_out_element_flush_with_the_frame(check: Any) -> None:
    team = {"type": "team", "cols": 4, "people": PEOPLE}
    found = check(_board([_page(team)]))
    assert ("W-EDGE", "/scenes/0/canvas/elements/0") in found
    found = check(_board([_page(_padded(team))]))
    assert [c for c, _ in found if c in ("W-EDGE", "E-OVERFLOW")] == []


def test_edges_margin_is_the_safe_area_or_a_share_of_the_frame() -> None:
    safe = {"x": 0, "y": 0, "w": 800, "h": 450}
    row = {"size": [800, 450], "safe": safe, "ink": [5, 100, 300, 100]}
    assert _edges(row) == ["left"]  # 13.5 px is the least margin on 800x450
    assert _edges({**row, "ink": [20, 100, 300, 100]}) == []
    wide = {"x": 40, "y": 40, "w": 720, "h": 370}  # a 40 px safe area is the margin there
    assert _edges({**row, "safe": wide, "ink": [30, 100, 300, 100]}) == ["left"]
    assert _edges({**row, "ink": None}) == []


# ---- 3. growth: values on bars and on a line's last point; the pulse clear of the bar


def test_growth_writes_values_and_keeps_the_pulse_off_the_bar(session: Session) -> None:
    bars = {"type": "growth", "id": "b", "kind": "bar", "suffix": "M", "dur": 1,
            "series": [["Q2", 3.5], ["Q3", 4.2]]}  # fmt: skip
    line = {"type": "growth", "id": "l", "dur": 1, "note": "+8x",
            "series": [["Q1", 1500], ["Q2", 3200], ["Q4", 12400]]}  # fmt: skip
    canvas = {"size": [1280, 720], "elements": [{**bars, "at": [40, 120, 560, 400]},
              {**line, "at": [680, 120, 560, 400]}]}  # fmt: skip
    _load(session, _board([{"dur": 3, "canvas": canvas}]), (1280, 720))
    session.seek(2.5)
    texts = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.textContent)"
    assert session.page.evaluate(texts, '[data-el="b"] [data-growth-value]') == ["3.5M", "4.2M"]
    assert session.page.evaluate(texts, '[data-el="l"] [data-growth-value]') == ["12,400"]
    bar = _rects(session, '[data-el="b"] [data-bar="0-1"]')[0]
    pulse = _rects(session, '[data-el="b"] [data-growth-pulse]')[0]
    value = _rects(session, '[data-el="b"] [data-growth-value]')[1]
    assert pulse["bottom"] <= bar["top"] and value["bottom"] <= bar["top"]
    box = _rects(session, '[data-el="b"]')[0]
    assert pulse["top"] >= box["top"]  # the axis left room for it inside the box
    ptrs = "(sel) => [...document.querySelectorAll(sel)].map((n) => n.dataset.pointer)"
    got = session.page.evaluate(ptrs, '[data-el="b"] [data-growth-value]')
    assert got == [
        "/scenes/0/canvas/elements/0/series/0/1",
        "/scenes/0/canvas/elements/0/series/1/1",
    ]


# ---- 4. title, layout big, square: centred


def test_title_big_on_square_sits_at_the_vertical_centre(session: Session) -> None:
    title = {"title": {"text": "Build with AI", "sub": "A free online meetup", "layout": "big"}}
    board = _board([title], "instagram-square")
    out = resolve(board, Path("."), font_mode="offline")
    session.reset((1080, 1080))
    timeline.load(
        session, render.page_board(out.board, render.pick_preset(out.board, None, Path(".")))
    )
    rows = [m for m in session.measure() if m.get("pointer", "").startswith("/scenes/0/title/")]
    top = min(m["text"]["y"] for m in rows)
    bottom = max(m["text"]["y"] + m["text"]["h"] for m in rows)
    assert abs((top + bottom) / 2 / 1080 - 0.5) <= 0.05


# ---- 5. the skill's story-layout patterns


def test_story_layout_patterns_check_clean_without_at(check: Any) -> None:
    blocks = re.findall(r"```yaml\n(.*?)```", LAYOUTS.read_text(), re.S)
    assert len(blocks) == 2
    scene = yaml.safe_load(blocks[0])[0]
    row = yaml.safe_load(blocks[1])[0]
    board = _board([scene, _page(_padded({"type": "text", "text": "Runway", "size": 36}, row))])
    assert "'at'" not in str(board)
    found = check(board)
    assert [(c, p) for c, p in found if c[0] in "EW" and c != "W-STATIC-HOLD"] == []

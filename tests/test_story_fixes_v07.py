"""Product issues the v0.7 story agent eval (T13, round 1) found, each pinned here.

- A `team` in `layout: page` on an 800 px frame kept four 200 px cards and clipped the
  fourth: grid-like story elements (`team`, `feature-grid`, `logo-wall`) now shrink their
  cards to the box, then wrap; and `check` reports an element whose content reaches past its
  box (`E-OVERFLOW`), such as a `kpi` whose suffix is wider than its `at` box.
- `W-EDGE`: a laid-out element that draws flush against the frame edge.
- `growth` writes each bar's value on it (a line's on its last point), and the bar chart's
  pulse sits above the value, clear of the bar.
- `title` with `layout: big` on a square preset sits at the vertical centre.
- A `flow` in a container covered the whole canvas (round 2): it now takes its place and room
  there; a frame takes `size` there; crowded bar values shrink, then leave the last one.
- The story-layouts reference's patterns check clean on the default preset, with no `at`.
"""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render, timeline
from reelspec.canvas_presets import quote
from reelspec.checks.browser import _edges, box_lines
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


def _load(
    session: Session, board: Json, size: tuple[int, int] = (800, 450), base: Path = ROOT
) -> None:
    out = resolve(board, base, font_mode="offline")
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


# ---- 5. a flow, a sized frame and crowded values in containers (eval round 2)


def _elements(items: list[Json]) -> Iterator[Json]:
    for el in items:
        yield el
        if el["type"] in ("stack", "row", "split", "grid"):
            yield from _elements(el.get("items", []))


def _flow(**extra: Any) -> Json:
    nodes = [{"id": n, "text": n} for n in ("Lead", "Trial", "Paid", "Expansion")]
    return {"type": "flow", "id": "pipe", "nodes": nodes, "edges": "auto", **extra}


def test_flow_in_a_stack_sits_below_its_heading(session: Session) -> None:
    text = {"type": "text", "id": "head", "text": "Process", "size": 36}
    edges = [["Lead", "Trial"], ["Trial", "Paid"], ["Paid", "Expansion"], ["Expansion", "Lead"]]
    _load(session, _board([_page(_padded(text, _flow(edges=edges)))]))
    head = _rects(session, '[data-el="head"]')[0]
    nodes = [_rects(session, f'[data-el="pipe.{n["id"]}"]')[0] for n in _flow()["nodes"]]
    assert all(n["top"] >= head["bottom"] + 20 for n in nodes)
    assert nodes[0]["left"] >= 39 and nodes[-1]["right"] <= 761
    # the back edge's bend points moved with the nodes: its line stays inside the frame's pad
    wire = _rects(session, '[data-el="pipe.e4"] path')[0]
    assert wire["top"] >= head["bottom"] and wire["right"] <= 780


def test_flow_is_sized_to_its_side_of_a_split(session: Session) -> None:
    split = {"type": "split", "size": "fill", "pad": 40, "ratio": 0.4,
             "items": [{"type": "text", "text": "Process", "size": 30}, _flow()]}  # fmt: skip
    _load(session, _board([_page(split)]))
    nodes = [_rects(session, f'[data-el="pipe.{n["id"]}"]')[0] for n in _flow()["nodes"]]
    assert nodes[0]["left"] >= 40 + 720 * 0.4 and nodes[-1]["right"] <= 761


@pytest.mark.parametrize(
    "extra",
    [
        {"lanes": ["x", "y", "z"],
         "nodes": [{"id": "Lead", "lane": "x"}, {"id": "Trial", "lane": "z"}]},
        {"dir": "tb", "edges": [["Lead", "Trial"], ["Trial", "Lead"]],
         "nodes": [{"id": "Lead"}, {"id": "Trial"}]},
        {"nodes": [{"id": "Lead"}, {"id": "Trial", "at": [260, 0]}]},
    ],
)  # fmt: skip
def test_a_placed_flow_with_room_keeps_its_nodes_at_full_size(
    session: Session, extra: Json
) -> None:
    _load(session, _board([_page(_padded(_flow(**extra)))]))
    for n in ("Lead", "Trial"):
        assert _rects(session, f'[data-el="pipe.{n}"]')[0]["width"] == pytest.approx(200, abs=1)


def test_a_placed_flow_fits_the_window_that_holds_its_stack(session: Session) -> None:
    win = {"type": "frame-window", "id": "win", "size": [400, 300]}
    inner = {"type": "stack", "in": "win", "size": "fill", "pad": 20, "items": [_flow()]}
    _load(session, _board([_page(_padded(win), inner)]))
    box = _rects(session, '[data-el="win"]')[0]
    nodes = [_rects(session, f'[data-el="pipe.{n["id"]}"]')[0] for n in _flow()["nodes"]]
    assert nodes[0]["left"] >= box["left"] + 19 and nodes[-1]["right"] <= box["right"] - 19
    assert nodes[0]["top"] > box["top"]
    wire = _rects(session, '[data-el="pipe.e1"] path')[0]
    assert nodes[0]["right"] - 2 <= wire["left"] and wire["right"] <= nodes[1]["left"] + 2


@pytest.mark.parametrize("outer", ["center", "stack", "row"])
def test_a_long_flow_fits_through_content_sized_parents(check: Any, outer: str) -> None:
    nodes = [{"id": f"n{k}"} for k in range(6)]
    inner = {"type": "stack", "items": [_flow(nodes=nodes)]}
    top = {"type": outer, "size": "fill", "pad": 40, "align": "center", "items": [inner]}
    assert not [f for f in check(_board([_page(top)])) if f[0] in ("E-OVERFLOW", "W-EDGE")]


@pytest.mark.parametrize("holder", ["split", "row", "grid", "overlay", "root", "at", "below"])
def test_a_flow_too_big_for_its_place_shrinks_into_it(check: Any, holder: str) -> None:
    tall = _flow(dir="tb", nodes=[{"id": f"n{k}"} for k in range(4)])
    text: Json = {"type": "text", "id": "head", "text": "Hi", "size": 30}
    page = _page(text, tall)
    if holder == "root":
        page["canvas"]["layout"] = "row"
    elif holder == "at":
        stack = {"type": "stack", "at": [40, 40], "items": [_flow()]}
        page = {"dur": 4, "canvas": {"elements": [stack]}}
    elif holder == "below":
        head = {**text, "at": [370, 40]}
        page = {"dur": 4, "canvas": {"elements": [head, {**_flow(), "below": "head"}]}}
    else:
        page = _page({"type": holder, "size": "fill", "pad": 30, "items": [text, tall]})
    # the cards' text does not scale: only the boxes are at stake
    found = [p for c, p in check(_board([page])) if c == "E-OVERFLOW" and "/title" not in p]
    assert found == []


@pytest.mark.parametrize("dir", ["lr", "tb"])
@pytest.mark.parametrize(
    ("rel", "at"),
    [("below", [60, 40]), ("above", [600, 380]), ("beside", [40, 60]), ("left", [700, 380])],
)
def test_a_related_flow_shrinks_to_the_room_beside_its_target(
    check: Any, rel: str, at: list[int], dir: str
) -> None:
    head = {"type": "text", "id": "head", "text": "Hi", "size": 30, "at": at}
    to = {"beside": "head", "side": "left"} if rel == "left" else {rel: "head"}
    page = {"dur": 4, "canvas": {"elements": [head, {**_flow(dir=dir), **to}]}}
    # the cards' text does not scale: only the boxes are at stake
    assert not [p for c, p in check(_board([page])) if c == "E-OVERFLOW" and "/title" not in p]


def test_a_relation_to_a_node_of_a_placed_flow_sits_by_it(session: Session) -> None:
    tip = {"type": "text", "id": "tip", "text": "here", "size": 20, "below": "Trial"}
    _load(
        session, _board([_page(_padded({"type": "text", "text": "Hi", "size": 40}, _flow()), tip)])
    )
    node = _rects(session, '[data-el="pipe.Trial"]')[0]
    under = _rects(session, '[data-el="tip"]')[0]
    assert 0 <= under["top"] - node["bottom"] <= 40
    middle = under["left"] + under["width"] / 2
    assert middle == pytest.approx(node["left"] + node["width"] / 2, abs=2)


def test_a_placed_flow_fades_with_its_stack(session: Session) -> None:
    stack = {**_padded(_flow()), "id": "all"}
    scene = _page(stack)
    scene["canvas"]["timeline"] = [{"at": 1, "target": "all", "action": "fade-out", "dur": 0.5}]
    _load(session, _board([scene]))
    session.seek(3)
    inside = "!!document.querySelector('[data-el=\"pipe.Lead\"]').closest('[data-el=\"all\"]')"
    assert session.page.evaluate(inside)


def test_a_flow_alone_in_a_split_or_an_overlay_relation_resolves(check: Any) -> None:
    split = {
        "type": "split",
        "size": "fill",
        "pad": 40,
        "items": [_flow(), {"type": "text", "text": "Hi"}],
    }
    over = {"dur": 4, "title": {"text": "Hi"}, "overlays": [
        {"type": "text", "id": "a", "text": "a", "at": [40, 40]},
        {**_flow(), "below": "a"}]}  # fmt: skip
    assert not [c for c, _ in check(_board([_page(split), over])) if c == "E-LAYOUT"]


def test_e_layout_names_a_placed_flow_where_the_board_wrote_it(check: Any) -> None:
    nodes = [{"id": "a"}, {"id": "b", "at": [0, 0]}]
    board = _board([_page({"type": "text", "text": "Hi", "size": 30}, _flow(nodes=nodes))])
    found = [p for c, p in check(board) if c == "E-LAYOUT"]
    assert set(found) == {"/scenes/0/canvas/elements/1/nodes/1"}


def test_check_boxes_prints_where_a_placed_flow_sits(session: Session) -> None:
    board = _board([_page(_padded(_flow()))])
    _load(session, board)
    lines = [ln for ln in box_lines(session.measure(), board) if ln.startswith("0/pipe ")]
    assert len(lines) == 1 and lines[0].split()[1::2] == ["40", "720"]


def test_frame_takes_its_size_in_a_container(session: Session) -> None:
    win = {"type": "frame-window", "id": "win", "size": [600, 300]}
    inner = {"type": "stack", "in": "win", "size": "fill", "pad": 20,
             "items": [{"type": "list", "id": "l", "items": ["a", "b"]}]}  # fmt: skip
    _load(session, _board([_page(_padded(win), inner)]))
    box, inside = _rects(session, '[data-el="win"]')[0], _rects(session, '[data-el="l"]')[0]
    assert (box["width"], box["height"]) == (600, 300)
    assert inside["right"] <= box["right"] - 19


@pytest.mark.parametrize(("suffix", "shown"), [("k", 8), (" thousand", 1)])
def test_crowded_bar_values_never_touch(session: Session, suffix: str, shown: int) -> None:
    series = [[f"m{k}", 1200 + 10 * k] for k in range(8)]
    growth = {"type": "growth", "kind": "bar", "suffix": suffix, "series": series, "dur": 1}
    _load(session, _board([_page(_padded(growth))]))
    session.seek(3.5)
    rects = _rects(session, "[data-growth-value]")
    assert len(rects) == shown
    assert all(a["right"] < b["left"] for a, b in zip(rects, rects[1:], strict=False))


def test_logo_wall_wraps_in_a_narrow_box(session: Session, tmp_path: Path) -> None:
    svg = "<svg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/>"
    (tmp_path / "logo.svg").write_text(svg)
    wall = {"type": "logo-wall", "logos": ["logo.svg"] * 5}
    split = {
        "type": "split",
        "size": "fill",
        "pad": 40,
        "items": [wall, {"type": "text", "text": "Hi"}],
    }
    _load(session, _board([_page(split)]), base=tmp_path)
    cells = _rects(session, "[data-logo]")
    assert len({round(c["top"]) for c in cells}) > 1 and all(c["right"] <= 401 for c in cells)


# ---- 6. the skill's story-layout patterns


def test_story_layout_patterns_check_clean_without_at(check: Any) -> None:
    blocks = re.findall(r"```yaml\n(.*?)```", LAYOUTS.read_text(), re.S)
    parsed = [yaml.safe_load(b)[0] for b in blocks]
    scenes, [row] = [p for p in parsed if "canvas" in p], [p for p in parsed if "type" in p]
    assert len(scenes) == 4
    board = _board([*scenes, _page(_padded({"type": "text", "text": "Runway", "size": 36}, row))])
    assert not [el for s in scenes for el in _elements(s["canvas"]["elements"]) if "at" in el]
    found = check(board)
    assert [(c, p) for c, p in found if c[0] in "EW" and c != "W-STATIC-HOLD"] == []


# ---- issue #253: found by the eval, fixed after it


def test_near_shrinks_a_tall_flow_to_the_side_it_lands_on(session: Session, check: Any) -> None:
    # a target across the frame leaves the sides no room: the flow takes the most room, below
    bar = {"type": "card", "id": "bar", "title": "Plan", "at": [40, 40, 720, 120]}
    flow = _flow(dir="tb", near="bar")
    board = _board([{"dur": 4, "canvas": {"elements": [bar, flow]}}])
    _load(session, board)
    (b,), nodes = (
        _rects(session, '[data-el="bar"]'),
        _rects(session, '[data-el^="pipe."][data-card]'),
    )
    assert nodes and all(n["top"] >= b["bottom"] for n in nodes)
    assert not [c for c, _ in check(board) if c == "W-OVERLAP"]


def test_a_wide_flow_aligned_to_an_edge_stays_in_the_frame(check: Any) -> None:
    head = {"type": "text", "id": "h", "text": "How it works", "at": [400, 40, 300, 60]}
    flow = _flow(below="h", align={"to": "h", "edge": "left"})
    board = _board([{"dur": 4, "canvas": {"elements": [head, flow]}}])
    assert not [p for c, p in check(board) if c == "E-OVERFLOW" and "/title" not in p]


def test_check_counts_content_past_the_left_edge_of_a_centred_box(
    session: Session, tmp_path: Path
) -> None:
    kpi = {
        "type": "kpi",
        "value": 1234567,
        "prefix": "$",
        "suffix": " per year",
        "at": [300, 100, 200, 120],
    }
    _load(session, _board([{"dur": 4, "canvas": {"elements": [kpi]}}]))
    row = next(r for r in session.measure() if r.get("type") == "kpi")
    right, _, left, _ = row["spill"]
    assert left > 50 and left == pytest.approx(right, abs=8)


@pytest.mark.parametrize("field", ["id: on", "text: yes"])
def test_a_bare_on_or_yes_value_says_to_quote_it(tmp_path: Path, field: str) -> None:
    path = tmp_path / "b.yaml"
    path.write_text(
        "version: 1\ntitle: t\npreset: readme-gif\nscenes:\n- dur: 3\n  canvas:\n    elements:\n"
        f"    - {{type: badge, at: [0, 0], {field}}}\n"
    )
    found = load_board(path, font_mode="offline").findings
    assert "quote it ('on')" in " ".join(f.message for f in found)


def _font(session: Session, sel: str) -> float:
    js = "(sel) => parseFloat(getComputedStyle(document.querySelector(sel)).fontSize)"
    return float(session.page.evaluate(js, sel))


def test_a_shrunk_flows_labels_fit_their_cards(session: Session, check: Any) -> None:
    label = '[data-el="pipe.Expansion"] [data-box] > div > div'
    half = {"type": "split", "size": "fill", "pad": 24, "items": [
        {"type": "center", "items": [{"type": "text", "text": "Ours", "size": 40}]},
        _flow()]}  # fmt: skip
    board = _board([_page(half)])
    assert not [f for f in check(board) if f[0] == "E-OVERFLOW"]
    assert 12 <= _font(session, label) < 20
    lead = label.replace("Expansion", "Lead")
    assert _font(session, lead) == _font(session, label)  # one size for the whole flow
    _load(session, _board([_page(_padded(_flow()))]))  # its cards still hold them: no change
    assert _font(session, label) == 20


def _cards(element: Json, holder: str) -> Json:
    if holder == "at":
        return {"dur": 4, "canvas": {"elements": [{**element, "at": [40, 40, 1840, 600]}]}}
    return _page({"type": holder, "size": "fill", "pad": 40, "items": [element]})


@pytest.mark.parametrize(("kind", "natural"), [("team", 200), ("feature-grid", 260)])
def test_cards_widen_in_a_wide_box_and_keep_their_size_in_a_row(
    session: Session, kind: str, natural: int
) -> None:
    long = "A long line of text that would widen the card if it could, in a row"
    items = [{"title": f"Card {k}", "text": long} for k in range(3)]
    element = {"type": kind, **({"people": PEOPLE} if kind == "team" else {"items": items})}
    sel = "[data-person]" if kind == "team" else "[data-feature]"
    for holder in ("at", "stack", "row"):
        _load(session, _board([_cards(element, holder)], "youtube"), (1920, 1080))
        widths = {round(r["width"]) for r in _rects(session, sel)}
        assert len(widths) == 1
        width = widths.pop()
        assert natural * 0.95 < width <= natural if holder == "row" else width > natural * 1.5, (
            holder
        )


def test_growth_ticks_group_digits_and_stay_in_the_box(session: Session, check: Any) -> None:
    growth = {
        "type": "growth",
        "series": [["Q1", 400000], ["Q2", 1240000]],
        "at": [100, 60, 600, 320],
    }
    board = _board([{"dur": 4, "canvas": {"elements": [growth]}}])
    assert "E-OVERFLOW" not in [c for c, _ in check(board)]
    assert session.page.evaluate(
        "() => [...document.querySelectorAll('svg text')].some((e) => e.textContent == '1,000,000')"
    )


def test_title_and_quote_are_larger_where_there_is_room(session: Session) -> None:
    title = {"dur": 4, "title": {"text": "Launch day", "sub": "At last"}}
    for size, preset, px in (
        ((1280, 720), "readme-gif", 62),
        ((1080, 1080), "instagram-square", 72),
        ((1080, 1920), "tiktok", 62),
    ):
        _load(session, _board([title], preset), size)
        assert _font(session, "h1") == px, preset
    long_title = {"dur": 4, "title": {"text": "wording " * 28, "sub": "At last"}}
    _load(session, _board([long_title], "instagram-square"), (1080, 1080))
    assert _font(session, "h1") == 62  # as before: it would not fit any larger
    short, long = quote.expand({"text": "Short."})[0], quote.expand({"text": "word " * 30})[0]
    assert [c["elements"][1]["size"] for c in (short, long)] == [52, 40]


# ---- issue #255: growth bars below zero


@pytest.mark.parametrize("last", [-12, 12, -40])
def test_negative_bar_values_and_pulse_clear_the_category_labels(
    session: Session, check: Any, last: int
) -> None:
    growth = {"type": "growth", "id": "g", "kind": "bar", "suffix": " users", "dur": 1}
    growth |= {"at": [80, 40, 640, 360], "series": [["A", -40], ["B", 9], ["C", last]]}
    board = _board([{"dur": 4, "canvas": {"elements": [growth]}}])
    assert "E-OVERFLOW" not in [c for c, _ in check(board)]
    _load(session, board)
    session.seek(3.3)
    ticks = "() => [...document.querySelectorAll('svg text')].map((e) => e.textContent)"
    assert {"0", "-40"} <= set(session.page.evaluate(ticks))
    names = _rects(session, "[data-pointer$='/0']:not([data-growth-value])")
    values = _rects(session, "[data-growth-value]")
    bars, pulse = _rects(session, "[data-bar]"), _rects(session, "[data-growth-pulse]")[0]
    assert len(names) == len(values) == len(bars) == 3
    assert max(r["bottom"] for r in [*values, pulse]) <= min(n["top"] for n in names)
    # the pulse is past the last bar's value, on the side the bar points to
    if last < 0:
        assert pulse["top"] >= bars[-1]["bottom"] and pulse["bottom"] > values[-1]["bottom"]
    else:
        assert pulse["bottom"] <= bars[-1]["top"] and pulse["top"] < values[-1]["top"]


def test_all_negative_bars_hang_from_a_zero_line(session: Session, check: Any) -> None:
    growth = {"type": "growth", "kind": "bar", "series": [["A", -5], ["B", -3]]}
    board = _board([{"dur": 4, "canvas": {"elements": [{**growth, "at": [80, 40, 640, 360]}]}}])
    assert "E-OVERFLOW" not in [c for c, _ in check(board)]
    _load(session, board)
    session.seek(3.3)
    tops = [r["top"] for r in _rects(session, "[data-bar]")]
    assert tops[0] == pytest.approx(tops[1], abs=1)


@pytest.mark.parametrize(("value", "height", "end"), [(100, 150, "200"), (0, 360, "1")])
def test_growth_axis_ends_in_a_low_box_and_for_zeros(
    session: Session, value: int, height: int, end: str
) -> None:
    growth: Json = {"type": "growth", "kind": "bar", "series": [["A", 0], ["B", value]]}
    growth |= {"at": [80, 40, 640, height], "values": True}
    _load(session, _board([{"dur": 4, "canvas": {"elements": [growth]}}]))
    session.seek(3.3)
    texts = "() => [...document.querySelectorAll('[text-anchor=end]')].map((e) => e.textContent)"
    assert session.page.evaluate(texts)[-1] == end


def test_big_numbers_leave_a_display_serif(session: Session) -> None:
    """Playfair Display's "$" does not read at a glance: a kpi takes the body font there."""
    scene = {"dur": 3, "theme": "elegant", **_page({"type": "kpi", "value": 4.2, "prefix": "$"})}
    _load(session, _board([scene]))
    font = session.page.evaluate(
        "() => getComputedStyle(document.querySelector('[data-kpi-value]')).fontFamily"
    )
    assert "franklin" in font.lower(), font

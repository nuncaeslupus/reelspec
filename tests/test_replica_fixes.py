"""Bugs found while building v0.5 replicas.

- A list `target` on an action other than `along` is `E-TARGET` at `check`, not a render
  crash.
- `set` / `animate` on a node of a `flow` with `reveal: grow` keeps the node hidden until
  its reveal.
- A bar chart's category label running past the frame is `E-OVERFLOW`.
- Text inside a clipped `marquee` group is not `E-OVERFLOW` for the group's clip.
"""

from pathlib import Path
from typing import Any

import yaml

from reelspec import render, timeline
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

PRESET = "blog-walkthrough"


def _write(tmp_path: Path, elements: list[Any], tl: list[Any]) -> Path:
    path = tmp_path / "board.yaml"
    scene = {"dur": 3, "canvas": {"bg": "#ffffff", "elements": elements, "timeline": tl}}
    board = {"version": 1, "title": "fix", "preset": PRESET, "scenes": [scene]}
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings if f.severity != "info"]


def _box(i: str, x: int) -> dict[str, Any]:
    return {"id": i, "type": "shape", "kind": "rect", "at": [x, 100, 100, 80]}


def test_list_target_naming_nothing_gives_e_target(tmp_path: Path) -> None:
    tl = [{"at": 0, "target": ["a", "gone"], "action": "fade-in"}]
    found = _found(_write(tmp_path, [_box("a", 100), _box("b", 300)], tl))
    assert found == [("E-TARGET", "/scenes/0/canvas/timeline/0/target")]


def test_set_on_grow_flow_node_stays_hidden_until_reveal(tmp_path: Path) -> None:
    nodes = [{"id": "a", "text": "Start"}, {"id": "b", "text": "End"}]
    flow = {"id": "f", "type": "flow", "at": [100, 100, 800, 300], "nodes": nodes,
            "reveal": "grow", "start": 0.5}  # fmt: skip
    tl = [{"at": 0, "target": "b", "action": "set", "fill": "accent"}]
    path = _write(tmp_path, [flow], tl)
    board = resolve(yaml.safe_load(path.read_text()), path.parent).board
    opacity = "() => +getComputedStyle(document.querySelector('[data-el=\"f.b\"]')).opacity"
    with Session((1080, 608)) as session:
        timeline.load(session, render.page_board(board, preset(PRESET)))
        session.seek(0.2)
        early = session.page.evaluate(opacity)
        session.seek(2.9)
        late = session.page.evaluate(opacity)
    assert early == 0 and late == 1


def test_bar_chart_label_past_frame_gives_e_overflow(tmp_path: Path) -> None:
    chart = {"id": "c", "type": "chart", "kind": "bar", "at": [0, 100, 500, 300],
             "data": [3, 5], "labels": ["a very long category label indeed", "b"]}  # fmt: skip
    found = _found(_write(tmp_path, [chart], []))
    assert ("E-OVERFLOW", "/scenes/0/canvas/elements/0/labels/0") in found


def test_text_in_clipped_marquee_group_has_no_overflow(tmp_path: Path) -> None:
    chips = [
        {"id": f"t{k}", "type": "text", "text": f"Chip {k}", "at": [100 + 160 * k, 300, 140, 50]}
        for k in range(6)
    ]
    group = {"id": "g", "type": "group", "items": [c["id"] for c in chips], "clip": True,
             "at": [100, 290, 500, 70]}  # fmt: skip
    tl = [{"at": 0, "target": "g", "action": "marquee", "by": -160, "speed": 40}]
    found = _found(_write(tmp_path, [*chips, group], tl))
    assert [f for f in found if f[0] == "E-OVERFLOW"] == []

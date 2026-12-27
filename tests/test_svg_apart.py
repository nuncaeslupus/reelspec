"""Two SVG files in one video, each with names of its own that are the same."""

import io
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.resolve import resolve
from reelspec.runtime import Session

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
BOX = '<rect id="box" width="100" height="100"'
KINDS = {
    "gradient": '<defs><linearGradient id="g"><stop stop-color="{c}"/></linearGradient></defs>'
    + BOX
    + ' fill="url(#g)"/>',
    "style": '<defs><linearGradient id="g"><stop stop-color="{c}"/></linearGradient></defs>'
    + BOX
    + " style=\"fill: url('#g')\"/>",
    "class": "<style>.a {{ fill: {c}; }}</style>" + BOX + ' class="a"/>',
    "class of a gradient": "<style>.a {{ fill: url(#g); }} #g stop {{ stop-color: {c}; }}</style>"
    + '<linearGradient id="g"><stop/></linearGradient>'
    + BOX
    + ' class="a"/>',
    "the drawing's class": "<style>/* @x */ .top {{ fill: {c}; }}</style>" + BOX + "/>",
    "beside keyframes": "<style>@keyframes k {{ to {{ opacity: 1; }} }} .a {{ fill: {c}; }}</style>"
    + BOX
    + ' class="a"/>',
    "the tag": "<style>svg {{ fill: {c}; }}</style>" + BOX + "/>",
    "use": '<defs><rect id="r" width="100" height="100" fill="{c}"/></defs><use xlink:href="#r"/>',
    "clip": '<clipPath id="c"><rect width="100" height="100"/></clipPath>'
    + BOX
    + ' fill="{c}" clip-path="url(#c)"/>',
}


@pytest.mark.parametrize("kind", KINDS)
def test_each_drawing_keeps_its_own(tmp_path: Path, kind: str) -> None:
    for name, colour in (("a", "#ff0000"), ("b", "#0000ff")):
        body = KINDS[kind].format(c=colour)
        (tmp_path / f"{name}.svg").write_text(
            f'{HEAD} class="top" viewBox="0 0 100 100">{body}</svg>'
        )

    def pic(src: str, x: int) -> dict[str, Any]:
        return {"type": "image", "src": f"{src}.svg", "at": [x, 0, 200, 200]}

    def scene(*els: Any) -> dict[str, Any]:
        return {"dur": 1, "canvas": {"size": [640, 360], "elements": list(els)}}

    scenes = [scene(pic("a", 0), pic("b", 300)), scene(pic("b", 300)), scene(pic("a", 0))]
    raw = {"version": 1, "title": "t", "defaults": {"transition": "cut"}, "scenes": scenes}
    out = resolve(raw, tmp_path)
    assert out.ok, out.findings
    red, blue = (255, 0, 0), (0, 0, 255)
    with Session((640, 360)) as s:
        for _ in range(2):  # and from a page that had them before
            timeline.load(s, out.board)
            for t, spots in ((0.5, {100: red, 400: blue}), (1.5, {400: blue}), (2.5, {100: red})):
                s.seek(t)
                shot = Image.open(io.BytesIO(s.page.screenshot())).convert("RGB")
                for x, want in spots.items():
                    assert shot.getpixel((x, 100)) == want, (t, x)


def test_a_part_keeps_the_name_it_is_found_by(tmp_path: Path) -> None:
    (tmp_path / "a.svg").write_text(
        f'{HEAD} viewBox="0 0 10 10"><defs><mask id="m"/></defs>'
        '<g id="leaf"><rect id="box"/></g></svg>'
    )
    el = {"type": "image", "src": "a.svg", "at": [0, 0, 200, 200]}
    board = {"canvas": {"size": [640, 360], "elements": [el]}}
    out = resolve({"version": 1, "title": "t", "scenes": [board]}, tmp_path)
    with Session((640, 360)) as s:
        timeline.load(s, out.board)
        ids = s.page.evaluate("[...document.querySelectorAll('svg [id]')].map((n) => n.id)")
    assert ids[1:] == ["leaf", "box"] and ids[0].endswith("-m") and ids[0] != "m"


def test_a_path_among_the_defs_is_still_one_to_go_along(tmp_path: Path) -> None:
    (tmp_path / "a.svg").write_text(
        f'{HEAD} viewBox="0 0 100 100"><defs><path id="road" d="M0 0H100"/></defs>'
        '<use xlink:href="#road" stroke="red"/></svg>'
    )
    els = [
        {"id": "map", "type": "image", "src": "a.svg", "at": [100, 100, 200, 200]},
        {"id": "dot", "type": "shape", "kind": "ellipse", "at": [0, 0, 20, 20]},
    ]
    go = {"at": 0, "dur": 1, "action": "along", "target": "dot", "path": "map#road"}
    canvas = {"size": [640, 360], "elements": els, "timeline": [go]}
    out = resolve({"version": 1, "title": "t", "scenes": [{"dur": 2, "canvas": canvas}]}, tmp_path)
    assert out.ok, out.findings
    with Session((640, 360)) as s:
        timeline.load(s, out.board)
        s.seek(1.5)
        box = s.page.evaluate(
            "(() => { const b = document.querySelector('[data-el=dot]').getBoundingClientRect();"
            " return [b.x + b.width / 2, b.y + b.height / 2]; })()"
        )
    assert box == [pytest.approx(300, abs=1), pytest.approx(100, abs=1)]

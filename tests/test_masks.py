"""`mask` (`cutout.py`, `runtime/actions/cutout.js`, `checks/cutout.py`): an element shows only
inside a shape or a text.

Gate: `masks_hiding_everything_unreported == 0`.
"""

import io
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from old_frames import element_board, files_named, write_file
from PIL import Image

from reelspec import timeline
from reelspec.checks.cutout import mask_checks
from reelspec.checks.static import static_checks
from reelspec.cutout import NO_BOX
from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
RED = (255, 0, 0)
BOX = [100, 60, 200, 200]


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(elements: list[Any], tl: list[Any] | None = None) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements, "timeline": tl or []}
    return {"version": 1, "title": "masks", "scenes": [{"canvas": canvas, "dur": 4}]}


def _red(mask: Any, **more: Any) -> dict[str, Any]:
    return {"id": "a", "type": "shape", "at": BOX, "fill": "#f00", "mask": mask, **more}


def _load(session: Session, elements: list[Any], tl: list[Any] | None = None) -> timeline.Timeline:
    out = resolve(_board(elements, tl), Path("."))
    assert out.ok, out.findings
    assert [f for f in static_checks(out.board) if f.severity == "error"] == []
    return timeline.load(session, out.board)


def _frame(session: Session, t: float) -> Image.Image:
    session.seek(t)
    return Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")


def _share(im: Image.Image) -> float:
    """How much of the element's box is red."""
    x, y, w, h = BOX
    data = im.crop((x, y, x + w, y + h)).getchannel("G").tobytes()
    return sum(255 - v for v in data) / 255 / len(data)


def _errors(element: dict[str, Any], tl: list[Any] | None = None) -> list[tuple[str, str]]:
    out = resolve(_board([element], tl), Path("."))
    found = static_checks(out.board) if out.ok else out.findings
    return [(f.code, f.pointer.split("/canvas/")[1]) for f in found if f.severity == "error"]


def _hidden(session: Session, elements: list[Any], tl: list[Any] | None = None) -> list[str]:
    board = resolve(_board(elements, tl), Path(".")).board
    return [f.pointer for f in mask_checks(session, board, _load(session, elements, tl))]


@pytest.mark.parametrize(
    ("mask", "share"),
    [
        ("rect", 1.0),
        ("circle", 0.785),
        ("ellipse", 0.785),
        ("star", 0.406),
        ({"kind": "star", "inner": 1, "points": 30}, 0.785),
        ({"kind": "polygon", "sides": 4}, 0.5),
        ({"kind": "path", "path": "M0 0L10 0L0 10Z"}, 0.5),
        ({"kind": "rect", "at": ["50%", 0, 100, "50%"]}, 0.25),
        ({"kind": "rect", "at": [0, 0, 100, 100], "invert": True}, 0.75),
        ({"kind": "rect", "scale": 0.5}, 0.25),
        ({"kind": "rect", "scale": 0.5, "rotate": 45}, 0.25),
    ],
)
def test_mask_shows_its_shape_only(session: Session, mask: Any, share: float) -> None:
    _load(session, [_red(mask)])
    im = _frame(session, 1)
    assert _share(im) == pytest.approx(share, abs=0.025)
    assert im.getpixel((BOX[0] - 5, BOX[1] + 5)) == (255, 255, 255)


def test_a_text_mask_is_as_large_as_fits(session: Session) -> None:
    for text in ("SEA", "one\ntwo", "g"):
        _load(session, [_red({"text": text})])
        im = _frame(session, 1)
        red = im.getchannel("G").point(lambda v: 255 if v < 128 else 0)
        left, top, right, bottom = red.getbbox() or (0, 0, 0, 0)
        assert left >= BOX[0] and right <= BOX[0] + BOX[2], text
        assert top >= BOX[1] and bottom <= BOX[1] + BOX[3], text
        assert max(right - left, bottom - top) > 185, text
        assert abs((left + right) / 2 - 200) < 3 and abs((top + bottom) / 2 - 160) < 3, text


def test_a_mask_moves_and_seeks_back(session: Session) -> None:
    to = {"mask": {"at": [100, 100, 100, 100]}}
    small = {"kind": "rect", "at": [0, 0, 100, 100]}
    go = {"at": 1, "target": "a", "action": "animate", "to": to, "dur": 1, "ease": "linear"}
    _load(session, [_red(small)], [go])
    early = _frame(session, 0.5)
    assert early.getpixel((110, 70)) == RED
    middle = _frame(session, 1.5)
    assert middle.getpixel((200, 160)) == RED
    assert middle.getpixel((110, 70)) != RED != middle.getpixel((290, 250))
    assert _frame(session, 3).getpixel((290, 250)) == RED
    assert _frame(session, 0.5).tobytes() == early.tobytes()


def test_a_masks_zoom_opens_the_whole_element(session: Session) -> None:
    go = {"at": 1, "target": "a", "action": "animate", "to": {"mask": {"scale": 60}}, "dur": 1}
    _load(session, [_red({"text": "I"})], [go])
    assert _share(_frame(session, 0.5)) < 0.5
    assert _share(_frame(session, 2.5)) == 1


def test_a_wipe_cuts_what_the_mask_leaves(session: Session) -> None:
    wipe = {"at": 1, "target": "a", "action": "wipe-in", "from": "left", "dur": 2, "ease": "linear"}
    _load(session, [_red("circle")], [wipe])
    im = _frame(session, 2)
    assert im.getpixel((130, 160)) == RED
    assert im.getpixel((270, 160)) == (255, 255, 255) == im.getpixel((104, 64))
    assert _share(_frame(session, 3.5)) == pytest.approx(0.785, abs=0.02)


def test_a_mask_moves_with_its_element(session: Session) -> None:
    move = {"at": 0, "target": "a", "action": "animate", "to": {"at": [300, 60]}, "dur": 1}
    _load(session, [_red("circle")], [move])
    im = _frame(session, 2)
    assert im.getpixel((400, 160)) == RED
    assert im.getpixel((304, 64)) == (255, 255, 255)


@pytest.mark.parametrize("action", ["genie-out", "along"])
def test_copies_of_an_element_keep_its_mask(session: Session, action: str) -> None:
    more: dict[str, Any] = {"path": [[200, 160], [400, 160]], "trail": 0.4}
    if action == "genie-out":
        more = {"to": [500, 300, 60, 40]}
    go = {"at": 1, "target": "a", "action": action, "dur": 1, **more}
    whole: list[int] = []
    cut: list[int] = []
    for out, mask in ((whole, "rect"), (cut, {"kind": "rect", "at": [0, 0, 200, 60]})):
        _load(session, [_red(mask)], [go])
        im = _frame(session, 1.4)
        out.append(sum(255 - v for v in im.getchannel("G").tobytes()))
    assert 0 < cut[0] < 0.6 * whole[0]


def test_mask_outside_element_is_error(session: Session) -> None:
    """The gate: nothing that a mask hides whole goes unreported, and nothing else is reported."""
    far = {"kind": "circle", "at": [900, 0, 80, 80]}
    words = {"id": "t", "type": "text", "text": "hi", "size": 20, "at": [20, 20, 500, 300]}
    hiding = [
        _red(far),
        _red({"kind": "rect", "at": [-10, -10, 400, 400], "invert": True}),
        _red({"text": "SEA", "at": ["120%", 0, 100, 100]}),
        words | {"mask": {"kind": "circle", "at": [400, 200, 90, 90]}},
    ]
    assert [
        m for m in hiding if _hidden(session, [m]) != ["/scenes/0/canvas/elements/0/mask"]
    ] == []
    back = {"at": 2, "target": "a", "action": "animate", "to": {"mask": {"at": [0, 0, 80, 80]}}}
    leave = {"at": 1, "target": "a", "action": "fade-out"}
    assert _hidden(session, [_red(far)], [back]) == []
    assert _hidden(session, [_red("star"), words | {"mask": "rect"}], [leave]) == []
    assert _hidden(session, [_red(far)], [leave]) != []
    sweep = {"at": 1.1, "target": "a", "action": "animate", "dur": 0.8}
    sweep["to"] = {"mask": {"at": [300, 0, 200, 200]}}
    left = _red({"kind": "circle", "at": [-300, 0, 200, 200]})
    assert _hidden(session, [left], [sweep]) == []
    visit = [{"at": 1.2, "target": "a", "action": "fade-in", "dur": 0.1}]
    visit += [{"at": 1.6, "target": "a", "action": "fade-out", "dur": 0.1}]
    assert _hidden(session, [_red(far)], visit) != []


def test_a_mask_that_cannot_be_is_an_error() -> None:
    at = "elements/0/mask"
    assert _errors(_red({"kind": "star", "sides": 4})) == [("E-ELEMENT", f"{at}/sides")]
    assert _errors(_red({"kind": "path"})) == [("E-ELEMENT", f"{at}/path")]
    assert _errors(_red({"text": "a", "kind": "star"})) == [("E-ELEMENT", f"{at}/kind")]
    assert _errors(_red({"kind": "star", "size": 4})) == [("E-ELEMENT", f"{at}/size")]
    assert _errors(_red({"text": " "})) == [("E-ELEMENT", f"{at}/text")]
    assert _errors(_red("heart"))
    bare = {k: v for k, v in _red("star").items() if k != "mask"}
    go = {"at": 1, "target": "a", "action": "animate", "to": {"mask": {"scale": 2}}}
    assert _errors(bare, [go]) == [("E-ACTION", "timeline/0/to/mask")]
    glow = {"at": 1, "target": "a", "action": "glow"}
    assert _errors(_red("star"), [glow]) == [("E-ACTION", "timeline/0/action")]
    assert _errors(_red({"kind": "star", "invert": True}), [glow]) == []
    group = {"id": "g", "type": "group", "items": ["a"], "mask": "star"}
    found = resolve(_board([bare, group]), Path(".")).findings
    assert [(f.code, f.pointer) for f in found] == [
        ("E-ELEMENT", "/scenes/0/canvas/elements/1/mask")
    ]
    chart = {"id": "c", "type": "chart", "kind": "bar", "data": [1, 2], "at": BOX}
    both = {"data": [2, 1], "mask": {"scale": 2}}
    go = {"at": 1, "target": "c", "action": "animate", "to": both}
    assert _errors(chart, [go]) == [("E-ACTION", "timeline/0/to/mask")]


@pytest.mark.parametrize("name", sorted(set(ELEMENTS) - {"diagram-piece", *NO_BOX}))
def test_every_element_takes_a_mask(session: Session, name: str, tmp_path: Path) -> None:
    """Its own example, drawn whole and with all of it cut away: then nothing of it is left."""
    shown = []
    for mask in (None, {"kind": "rect", "at": [-9000, -9000, 1, 1]}):
        board = deepcopy(element_board(name, ELEMENTS[name].example))
        for file in files_named(board):
            write_file(tmp_path / file)
        for el in board["scenes"][0]["canvas"]["elements"]:
            if mask and el["type"] == name:
                el["mask"] = mask
        out = resolve(board, tmp_path)
        assert out.ok, out.findings
        tl = timeline.load(session, out.board)
        session.seek(1.5)
        shown.append(session.screenshot("png"))
    assert shown[0] != shown[1]
    assert [f.code for f in mask_checks(session, out.board, tl)] == ["E-MASK"]

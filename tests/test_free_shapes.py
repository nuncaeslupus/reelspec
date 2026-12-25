"""`shape` of a free kind (line, arc, polygon, star, path), and `morph` with `outline: true`."""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageFilter

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.elements_basic import KIND_FIELDS
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 400)
BG = (16, 20, 36)
HEART = "M50 90C-30 35 15-5 50 28C85-5 130 35 50 90Z"
RING = "M0 0H100V100H0Z M30 30V70H70V30Z"  # a square with a hole
KINDS: dict[str, dict[str, Any]] = {
    "rect": {"kind": "rect", "radius": 20},
    "ellipse": {"kind": "ellipse"},
    "line": {"kind": "line", "from": [0, 1], "to": [1, 0]},
    "arc": {"kind": "arc", "from": -90, "to": 180},
    "slice": {"kind": "arc", "from": -60, "to": 60, "fill": "#ff8800"},
    "polygon": {"kind": "polygon", "sides": 5},
    "star": {"kind": "star", "points": 6, "inner": 0.4},
    "path": {"kind": "path", "path": HEART},
    "ring": {"kind": "path", "path": RING},
    "hand": {"kind": "star", "hand": True},
}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(elements: list[dict[str, Any]], *tl: dict[str, Any]) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": "#101424", "elements": elements, "timeline": list(tl)}
    board = {"version": 1, "title": "shapes", "defaults": {"pace": "hold"}}
    return {**board, "scenes": [{"canvas": canvas, "dur": 4}]}


def _load(session: Session, elements: list[dict[str, Any]], *tl: dict[str, Any]) -> None:
    board = _board(elements, *tl)
    found = validate(board) or canvas_checks(board)
    assert found == [], found
    resolved = resolve(board, Path("."))
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def _frame(session: Session, t: float) -> Image.Image:
    session.seek(t)
    return Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")


def _ink(img: Image.Image) -> Image.Image:
    diff = ImageChops.difference(img, Image.new("RGB", SIZE, BG)).convert("L")
    return diff.point(lambda v: 255 if v > 24 else 0)


def _apart(a: Image.Image, b: Image.Image) -> float:
    """The share of the drawn area that differs between two frames."""
    x, y = _ink(a), _ink(b)
    both = ImageChops.lighter(x, y).histogram()[255]
    return ImageChops.difference(x, y).histogram()[255] / max(1, both)


def _shape(look: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"id": "a", "type": "shape", "at": [60, 100, 200, 200], **look, **more}


def _jump(a: Image.Image, b: Image.Image) -> float:
    """The share of what either frame draws that lies more than 2 px from the other's."""
    x, y = _ink(a), _ink(b)
    near = [i.filter(ImageFilter.MaxFilter(5)) for i in (y, x)]
    far = [ImageChops.subtract(i, n).histogram()[255] for i, n in zip((x, y), near, strict=True)]
    return sum(far) / max(1, ImageChops.lighter(x, y).histogram()[255])


@pytest.mark.parametrize("name", KINDS)
def test_shape_fits_its_box_in_proportion(session: Session, name: str) -> None:
    _load(session, [_shape({"fill": "accent", **KINDS[name]}, at=[60, 100, 300, 200])])
    box = _ink(_frame(session, 1)).getbbox()
    assert box
    assert box[0] >= 50 and box[1] >= 90 and box[2] <= 370 and box[3] <= 310
    if name in ("star", "polygon", "path", "ring"):  # as tall as the box, not as wide
        assert box[3] - box[1] >= 195 and 170 <= box[2] - box[0] <= 260
        assert abs((box[0] + box[2]) / 2 - 210) < 3


def test_each_field_changes_the_shape(session: Session) -> None:
    seen = set()
    for look in (
        {"kind": "star"},
        {"kind": "star", "points": 9},
        {"kind": "star", "inner": 0.8},
        {"kind": "polygon"},
        {"kind": "polygon", "sides": 3},
        {"kind": "line"},
        {"kind": "line", "from": [0, 0]},
        {"kind": "arc"},
        {"kind": "arc", "from": 0, "to": 90},
        {"kind": "arc", "from": 90, "to": 0},
        {"kind": "arc", "from": 0, "to": 360},
        {"kind": "arc", "fill": "accent"},
    ):
        _load(session, [_shape(look)])
        seen.add(_ink(_frame(session, 1)).tobytes())
    assert len(seen) == 11  # 0 to 90 is 90 to 0


def test_arc_with_no_fill_is_a_line(session: Session) -> None:
    _load(session, [_shape({"kind": "arc"})])
    line = _frame(session, 1).tobytes()
    _load(session, [_shape({"kind": "arc", "fill": "none"})])
    assert _frame(session, 1).tobytes() == line


def test_path_line_keeps_its_px_and_draws(session: Session) -> None:
    look = {"kind": "path", "path": "M0 0H1", "fill": "none", "stroke": "accent", "width": 10}
    _load(session, [_shape(look)], {"at": 0, "target": "a", "action": "draw", "dur": 2})
    half, whole = _ink(_frame(session, 1)).getbbox(), _ink(_frame(session, 3)).getbbox()
    assert half and whole
    assert whole[3] - whole[1] == 10 and whole[2] - whole[0] == 200
    assert half[0] == whole[0] and half[2] < whole[2]


def test_shape_follows_an_animated_size_and_a_set(session: Session) -> None:
    grow = {"at": 0, "target": "a", "action": "animate", "to": {"size": [100, 100]}, "dur": 1}
    turn = {"at": 2, "target": "a", "action": "set", "sides": 3}
    _load(session, [_shape({"kind": "polygon", "sides": 4})], grow, turn)
    small = _frame(session, 1.5)
    box = _ink(small).getbbox()
    assert box and abs(box[2] - box[0] - 100) <= 2
    assert _apart(small, _frame(session, 3)) > 0.2
    assert _frame(session, 1.5).tobytes() == small.tobytes()


@pytest.mark.parametrize("a", KINDS)
@pytest.mark.parametrize("b", ["star", "polygon", "line", "path", "ring", "slice", "card"])
def test_morph_has_no_jump_at_either_end(session: Session, a: str, b: str) -> None:
    target = {"type": "card", "title": "T"} if b == "card" else {"type": "shape", **KINDS[b]}
    to = {"id": "b", "at": [360, 90, 220, 220], **target}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    _load(session, [_shape(KINDS[a]), to], {**go, "ease": "linear"})
    before, first = _frame(session, 0.9), _frame(session, 1.004)
    last, after = _frame(session, 1.996), _frame(session, 2.2)
    assert _jump(before, first) < 0.02
    if b != "card":  # its border is as faint as the threshold
        assert _jump(last, after) < 0.02
    middle = _ink(_frame(session, 1.5)).getbbox()
    assert middle and 190 <= middle[0] <= 330 and 340 <= middle[2] <= 460


def test_morph_star_to_polygon_midway_is_between(session: Session) -> None:
    same = {"at": [200, 100, 200, 200]}
    star = {**_shape({"kind": "star", "fill": "#ffffff"}), **same}
    poly = {"id": "b", "type": "shape", "kind": "polygon", "sides": 5, "fill": "#ffffff", **same}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    _load(session, [star, poly], {**go, "ease": "linear"})
    areas = [_ink(_frame(session, t)).histogram()[255] for t in (0.5, 1.25, 1.5, 1.75, 2.5)]
    assert areas == sorted(areas) and len(set(areas)) == 5


def test_morph_follows_rotation_and_opacity(session: Session) -> None:
    turned = {"at": 0, "target": ["a", "b"], "action": "animate", "to": {"rotate": 30}, "dur": 0.5}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    to = {"id": "b", "at": [360, 90, 220, 220], "type": "shape", "kind": "rect"}
    _load(session, [_shape(KINDS["polygon"]), to], turned, {**go, "ease": "linear"})
    assert _jump(_frame(session, 0.9), _frame(session, 1.004)) < 0.02
    assert _jump(_frame(session, 1.996), _frame(session, 2.2)) < 0.02


OPEN = "M0 100L50 0L100 100"
ROW = {"at": 0, "target": "a", "action": "animate", "dur": 0.5}


@pytest.mark.parametrize(
    ("a", "b", "tl"),
    [
        ({}, {}, [{"target": "b", "to": {"opacity": 0.4}}]),
        ({}, {}, [{"target": "a", "to": {"opacity": 0.4}}]),
        ({}, {}, [{"target": "b", "to": {"size": [120, 90], "rotate": 40}}]),
        ({}, {}, [{"target": "a", "to": {"size": [100, 60], "rotate": 40}}]),
        ({}, {}, [{"target": ["a", "b"], "to": {"scale": 0.7, "rotate": -20}}]),
        ({"fill": "shimmer"}, {}, []),
        ({}, {"fill": "shimmer"}, []),
        ({"fill": "none", "stroke": "accent", "width": 8, "dash": [30, 20]}, {}, []),
        ({"kind": "path", "path": OPEN}, {}, []),
        ({"kind": "path", "path": OPEN, "stroke": "#ffffff", "width": 12}, {}, []),
        ({}, {"kind": "path", "path": OPEN, "stroke": "#ffffff", "width": 12}, []),
        ({"kind": "star", "hand": True, "fill": "accent"}, {}, []),
        ({"kind": "rect", "hand": True, "fill": "accent"}, {}, []),
        ({}, {"kind": "ellipse", "hand": True, "fill": "accent"}, []),
        ({"type": "card", "title": "MMMM"}, {}, [{"target": "a", "to": {"rotate": 40}}]),
        ({}, {"type": "card", "title": "MMMM"}, [{"target": "b", "to": {"scale": 0.5}}]),
    ],
)
def test_morph_starts_and_ends_as_its_elements_look(
    session: Session, a: dict[str, Any], b: dict[str, Any], tl: list[dict[str, Any]]
) -> None:
    to = {"id": "b", "at": [360, 90, 220, 220], "type": "shape", "kind": "rect", **b}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    own = {} if "title" in a or "kind" in a else KINDS["polygon"]
    if "title" in b:
        to = {"id": "b", "at": to["at"], **b}
    entries = [{**ROW, **e} for e in tl]
    _load(session, [_shape({**own, **a}), to], *entries, {**go, "ease": "linear"})
    for one, two in ((0.99, 1.0001), (1.9999, 2.01)):
        diff = ImageChops.difference(_frame(session, one), _frame(session, two)).convert("L")
        far = diff.filter(ImageFilter.MinFilter(5)).point(lambda v: 255 if v > 6 else 0)
        assert far.histogram()[255] < 40, one


def test_container_that_holds_a_shape_is_no_shape(session: Session) -> None:
    card = {"id": "b", "type": "card", "title": "Title", "at": [330, 90, 250, 220]}
    star = {"id": "c", "type": "shape", "kind": "star", "in": "b", "at": [20, 60, 60, 60]}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    _load(session, [_shape(KINDS["polygon"]), card, star], {**go, "ease": "linear"})
    shown = _frame(session, 1.9999).crop((330, 90, 580, 310))  # but for its shadow, around it
    diff = ImageChops.difference(shown, _frame(session, 2.2).crop((330, 90, 580, 310)))
    far = diff.convert("L").point(lambda v: 255 if v > 24 else 0)
    assert far.histogram()[255] < 400  # the edges of its letters, in any font


@pytest.mark.parametrize("end", ["a", "b"])
def test_empty_path_does_not_stop_the_render(session: Session, end: str) -> None:
    look = {"a": KINDS["star"], "b": KINDS["star"], end: {"kind": "path", "path": "Mzz"}}
    to = {"id": "b", "type": "shape", "at": [360, 90, 220, 220], **look["b"]}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    timeline.load(session, resolve(_board([_shape(look["a"]), to], go), Path(".")).board)
    assert _ink(_frame(session, 1.5)).getbbox()


@pytest.mark.parametrize(
    ("look", "change"),
    [
        ({"kind": "rect"}, {"sides": 3}),
        ({"kind": "arc"}, {"from": [0, 1]}),
        ({"kind": "line"}, {"props": {"to": 90}}),
        ({"kind": "star"}, {"kind": "arc"}),
    ],
)
def test_set_of_a_field_of_another_kind_is_an_error(
    look: dict[str, Any], change: dict[str, Any]
) -> None:
    board = _board([_shape(look)], {"at": 1, "target": "a", "action": "set", **change})
    assert [f.code for f in canvas_checks(board)] == ["E-ACTION"]


@pytest.mark.parametrize(
    ("look", "tl", "codes"),
    [
        ({}, [], []),
        ({"fill": "accent"}, [], ["E-ACTION"]),
        ({"fill": "accent"}, [{"at": 0.5, "action": "set", "fill": "none"}], []),
    ],
)
def test_width_of_an_arc_changes_when_it_is_a_line(
    look: dict[str, Any], tl: list[dict[str, Any]], codes: list[str]
) -> None:
    wide = {"at": 1, "action": "animate", "to": {"width": 20}, "dur": 1}
    entries = [{"target": "a", **e} for e in [*tl, wide]]
    found = canvas_checks(_board([_shape({"kind": "arc", **look})], *entries))
    assert [f.code for f in found] == codes


def test_frames_do_not_depend_on_seek_order(session: Session) -> None:
    to = {"id": "b", "at": [360, 90, 220, 220], "type": "shape", **KINDS["star"]}
    go = {"at": 1, "target": "a", "action": "morph", "to": "b", "outline": True, "dur": 1}
    _load(session, [_shape(KINDS["rect"]), to], go)
    ahead = [_frame(session, t).tobytes() for t in (0.5, 1.3, 1.6, 2.5)]
    back = [_frame(session, t).tobytes() for t in (2.5, 1.6, 1.3, 0.5)]
    assert ahead == back[::-1]


@pytest.mark.parametrize("field", KIND_FIELDS)
def test_field_of_another_kind_is_an_error(field: str) -> None:
    value: Any = {"path": HEART, "inner": 0.5, "from": 0, "to": 90}.get(field, 5)
    found = canvas_checks(_board([_shape({"kind": "rect", field: value})]))
    assert [(f.code, f.pointer.rsplit("/", 1)[-1]) for f in found] == [("E-ELEMENT", field)]


@pytest.mark.parametrize(
    ("look", "field"),
    [
        ({"kind": "path"}, "path"),
        ({"kind": "path", "path": "Mzz"}, "path"),
        ({"kind": "path", "path": "M"}, "path"),
        ({"kind": "path", "path": "M5 5Z"}, "path"),
        ({"kind": "arc", "hand": True}, "hand"),
        ({"kind": "path", "path": HEART, "hand": True}, "hand"),
        ({"kind": "arc", "from": [0, 1]}, "from"),
        ({"kind": "line", "to": 90}, "to"),
    ],
)
def test_misfit_is_explained(look: dict[str, Any], field: str) -> None:
    found = canvas_checks(_board([_shape(look)]))
    assert [(f.code, f.pointer.rsplit("/", 1)[-1]) for f in found] == [("E-ELEMENT", field)]

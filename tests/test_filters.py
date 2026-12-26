"""`filter`, `blend` and gradients (`paints.py`, `runtime/actions/paints.js`).

Gate: `contrast_checked_over_filters == 1`: a text is measured against what is under it as the
page shows it, filtered, blended or in a gradient.
"""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.checks.browser import browser_checks, moved
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (640, 360)
PLATE = {"id": "plate", "type": "shape", "at": [40, 40, 560, 280]}


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as session:
        yield session


def _resolved(elements: Any, tl: Any = (), **more: Any) -> Any:
    canvas = {"size": list(SIZE), "bg": "#808080", "elements": elements, "timeline": list(tl)}
    board: dict[str, Any] = {"version": 1, "title": "F", "scenes": [{"dur": 2}]}
    scene = more.pop("scene", {})
    board["scenes"][0] |= {"canvas": canvas | more} | scene
    return resolve(board, Path.cwd())


def _load(page: Session, elements: Any, tl: Any = (), **more: Any) -> dict[str, Any]:
    out = _resolved(elements, tl, **more)
    assert out.ok, out.findings
    assert not [f for f in canvas_checks(out.board) if f.severity == "error"]
    timeline.load(page, out.board)
    return dict(out.board)


def _errors(elements: Any, tl: Any = ()) -> list[tuple[str, str]]:
    out = _resolved(elements, tl)
    found = [*out.findings, *(canvas_checks(out.board) if out.ok else [])]
    return [(f.code, f.pointer) for f in found if f.severity == "error"]


def _shot(page: Session, t: float) -> bytes:
    page.seek(t)
    return page.screenshot("png")


def _at(page: Session, t: float, x: int, y: int) -> tuple[int, ...]:
    image = Image.open(io.BytesIO(_shot(page, t))).convert("RGB")
    return tuple(image.getpixel((x, y)))  # type: ignore[arg-type]


def _near(a: tuple[int, ...], b: tuple[int, ...], by: int = 3) -> bool:
    return all(abs(x - y) <= by for x, y in zip(a, b, strict=True))


def _contrast(page: Session, *elements: Any, **more: Any) -> list[str]:
    board = _load(page, [*elements], **more)
    found = browser_checks(page.measure(), preset("youtube"), moved(board))
    return [f.pointer for f in found if f.code == "W-CONTRAST"]


def _text(**more: Any) -> dict[str, Any]:
    return {"id": "t", "type": "text", "at": [200, 150], "text": "Read this", "size": 20, **more}


def test_text_over_bright_filter_is_reported(page: Session) -> None:
    plate = {**PLATE, "fill": "#404040"}
    assert _contrast(page, plate, _text(color="#ffffff")) == []
    bright = {**plate, "filter": {"brightness": 3}}
    assert _contrast(page, bright, _text(color="#ffffff")) == ["/scenes/0/canvas/elements/1/text"]
    print("contrast_checked_over_filters == 1")


@pytest.mark.parametrize(
    ("plate", "text", "bad"),
    [
        ({"fill": "#ffffff", "filter": {"brightness": 0.2}}, {"color": "#ffffff"}, False),
        ({"fill": "#ffffff", "filter": {"tint": {"color": "#000060"}}}, {"color": "#fff"}, False),
        ({"fill": "#ffffff", "filter": {"blur": 4}}, {"color": "#ffffff"}, True),
        # its own filter: white on black, turned grey
        ({"fill": "#000000"}, {"color": "#ffffff", "filter": {"brightness": 0.2}}, True),
        # multiplied, black on the grey canvas stays black and a white plate leaves the grey
        ({"fill": "#ffffff", "blend": "multiply"}, {"color": "#909090"}, True),
        ({"fill": "#ffffff", "blend": "multiply"}, {"color": "#000000"}, False),
        ({"fill": "#000000"}, {"color": "#ffffff", "blend": "multiply"}, True),
        ({"fill": "#000000"}, {"color": "#ffffff", "blend": "screen"}, False),
        # a gradient counts where the text is, and at its worst there
        ({"fill": {"gradient": ["#000000", "#ffffff"]}}, {"color": "#ffffff", "size": 60}, True),
        ({"fill": {"gradient": ["#000000", "#303030"]}}, {"color": "#ffffff"}, False),
        ({"fill": "#ffffff"}, {"color": {"gradient": ["#000000", "#ffffff"]}}, True),
        ({"fill": "#ffffff"}, {"color": {"gradient": ["#000000", "#303060"]}}, False),
    ],
)
def test_contrast_is_read_as_the_page_shows_it(
    page: Session, plate: Any, text: Any, bad: bool
) -> None:
    found = _contrast(page, {**PLATE, **plate}, _text(**text))
    assert bool(found) is bad


def test_a_picture_under_a_blend_is_not_measured(
    page: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    Image.new("RGB", (40, 40), "white").save("w.png")
    photo = {**PLATE, "type": "image", "src": "w.png", "blend": "multiply"}
    assert _contrast(page, photo, _text(color="#ffffff")) == []


@pytest.mark.parametrize(
    ("spec", "want"),
    [
        ({"brightness": 0.5}, (100, 50, 25)),
        ({"saturation": 0}, (117, 117, 117)),
        ({"contrast": 0}, (128, 128, 128)),
        ({"tint": {"color": "#ff0000"}}, (117, 0, 0)),
        ({"tint": {"color": "#ff0000", "amount": 0.5}}, (158, 50, 25)),
    ],
)
def test_a_filter_changes_the_colours(page: Session, spec: Any, want: tuple[int, ...]) -> None:
    _load(page, [{**PLATE, "fill": "rgb(200,100,50)", "filter": spec}])
    assert _near(_at(page, 0, 300, 180), want), _at(page, 0, 300, 180)


def test_a_filter_moves_and_keeps_what_is_left_out(page: Session) -> None:
    plate = {**PLATE, "fill": "rgb(200,100,50)", "filter": {"saturation": 0}}
    go = {"at": 0.5, "target": "plate", "action": "animate", "dur": 1, "ease": "linear"}
    _load(page, [plate], [{**go, "to": {"filter": {"brightness": 0}}}])
    assert _near(_at(page, 1.0, 300, 180), (58, 58, 58))
    assert _at(page, 1.9, 300, 180) == (0, 0, 0)
    # back at rest, it draws as it does without
    _load(page, [{**PLATE, "fill": "rgb(200,100,50)"}])
    plain = _shot(page, 1.9)
    rest = {**go, "to": {"filter": {"blur": 0, "brightness": 1}}}
    _load(page, [{**plate, "filter": {"blur": 9, "brightness": 0.2}}], [rest])
    assert _shot(page, 0.2) != plain
    assert _shot(page, 1.9) == plain
    tint = {"tint": {"color": "#ff0000"}}
    _load(page, [{**PLATE, "fill": "#ffffff"}], [{**go, "to": {"filter": tint}}])
    assert _near(_at(page, 1.0, 300, 180), (255, 128, 128))
    assert _near(_at(page, 1.9, 300, 180), (255, 0, 0))


@pytest.mark.parametrize("scene", [{}, {"bg": {"type": "solid", "colors": ["#804020"]}}])
@pytest.mark.parametrize("moving", [False, True])
def test_a_blend_mixes_with_the_background(page: Session, scene: Any, moving: bool) -> None:
    """Whatever draws the background, and wherever the camera is."""
    plate = {**PLATE, "fill": "#ff8000"}
    zoom = {"at": 0, "target": "camera", "action": "zoom-to", "to": [320, 180], "scale": 1.5}
    turn = {"at": 0, "target": "camera", "action": "turn", "rotate": 20, "dur": 0.5}
    tl = [zoom | {"dur": 0.5}, turn] if moving else []
    more = {"scene": scene, **({"bg": None} if scene else {})}
    if scene:
        more["bg"] = scene["bg"]
        more["scene"] = {}
    _load(page, [{**PLATE, "id": "none", "at": [0, 0, 1, 1]}], tl, **more)
    under = _at(page, 1, 300, 180)
    _load(page, [{**plate, "blend": "multiply"}], tl, **more)
    want = tuple(round(a * b / 255) for a, b in zip(under, (255, 128, 0), strict=True))
    assert _near(_at(page, 1, 300, 180), want), (under, _at(page, 1, 300, 180))


def test_a_blend_leaves_the_rest_of_the_frame_as_it_was(page: Session) -> None:
    """The background drawn again for a blend is the one that was there, moving camera or not."""
    bg = {"type": "aurora"}
    go = {"at": 0, "target": "camera", "action": "zoom-to", "to": [100, 100], "scale": 1.7}
    dot = {"id": "d", "type": "shape", "at": [600, 340, 4, 4], "fill": "#ffffff"}
    for tl in ([], [{**go, "dur": 1.5}]):
        shots = []
        for blend in ({}, {"blend": "multiply"}):
            _load(page, [{**dot, **blend}], tl, bg=bg)
            page.seek(0.8)
            shots.append(Image.open(io.BytesIO(page.screenshot("png"))).convert("RGB"))
        a, b = (s.crop((0, 0, 560, 300)) for s in shots)
        pairs = zip(a.tobytes(), b.tobytes(), strict=True)
        assert max(abs(x - y) for x, y in pairs) <= 2


def test_blended_layers_mix_with_each_other_at_any_depth(page: Session) -> None:
    disc = {"type": "shape", "at": [100, 100, 200, 160], "blend": "multiply"}
    both = [{**disc, "id": "a", "fill": "#ffff00"}, {**disc, "id": "b", "fill": "#00ffff"}]
    for depth in ({}, {"depth": 1}):
        _load(page, [both[0], {**both[1], **depth}], bg="#ffffff")
        assert _near(_at(page, 0, 200, 180), (0, 255, 0))


def test_a_gradient_goes_its_way_on_shapes_and_text(page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    _load(page, [{**PLATE, "fill": ramp}])
    left, right = _at(page, 0, 44, 180), _at(page, 0, 596, 180)
    assert left[0] > 240 and left[2] < 40 and right[2] > 240 and right[0] < 40
    _load(page, [{**PLATE, "fill": {**ramp, "angle": 90}}])
    top, low = _at(page, 0, 300, 43), _at(page, 0, 300, 317)
    assert top[0] > 240 and low[2] > 240
    line = {"id": "t", "type": "text", "at": [40, 100], "size": 120, "weight": 900}
    _load(page, [{**line, "text": "██████", "color": ramp}], bg="#ffffff")
    image = Image.open(io.BytesIO(_shot(page, 1.9))).convert("RGB")
    row = [image.getpixel((x, 180)) for x in range(640)]
    ink = [p for p in row if p != (255, 255, 255)]
    assert ink[3][0] > 220 and ink[-4][2] > 220  # type: ignore[index]


def test_colours_turn_into_gradients_and_back(page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    go = {"at": 0.2, "target": "plate", "action": "animate", "dur": 0.4}
    back = {**go, "at": 1, "to": {"fill": "#00ff00"}}
    _load(page, [{**PLATE, "fill": "#ffffff"}], [{**go, "to": {"fill": ramp}}, back])
    assert _at(page, 0.1, 44, 180) == (255, 255, 255)
    assert _near(_at(page, 0.8, 44, 180), (255, 0, 0), 12)
    assert _near(_at(page, 0.8, 596, 180), (0, 0, 255), 12)
    assert _at(page, 1.9, 44, 180) == _at(page, 1.9, 596, 180) == (0, 255, 0)
    # no jump at either end
    assert _near(_at(page, 0.201, 44, 180), (255, 255, 255), 6)
    assert _near(_at(page, 0.599, 596, 180), _at(page, 0.61, 596, 180), 6)


def test_a_frame_depends_on_its_time_only(page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "accent", "#0000ff"], "angle": 30}
    elements = [
        {**PLATE, "fill": ramp, "filter": {"hue": 20, "blur": 2}},
        {"id": "star", "type": "shape", "kind": "star", "at": [60, 60, 90, 90], "blend": "screen"},
        _text(color={"gradient": ["#ffffff", "#ffee00"]}, size=48),
    ]
    move = {"action": "animate", "dur": 1.2}
    tl = [
        {**move, "at": 0.1, "target": "plate", "to": {"filter": {"tint": {"color": "ink"}}}},
        {**move, "at": 0.2, "target": "star", "to": {"fill": ramp}},
        {**move, "at": 0.4, "target": "t", "to": {"color": "#ffffff"}},
        {"at": 0.3, "target": "t", "action": "wave", "dur": 1},
        {"at": 0, "target": "camera", "action": "turn", "rotate": 9, "dur": 1.5},
    ]
    _load(page, elements, tl, bg={"type": "aurora"})
    times = [0.0, 0.35, 0.7, 1.1, 1.6]
    first = [_shot(page, t) for t in times]
    assert [_shot(page, t) for t in reversed(times)] == first[::-1]


def test_a_shape_keeps_its_gradient_as_it_morphs(page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    other = {**PLATE, "id": "to", "kind": "ellipse", "fill": ramp}
    go = {"at": 0.5, "target": "plate", "action": "morph", "to": "to", "dur": 1, "outline": True}
    _load(page, [{**PLATE, "fill": ramp}, other], [go])
    for t in (0.6, 1.0, 1.4):
        left, right = _at(page, t, 60, 180), _at(page, t, 580, 180)
        assert left[0] > 200 > left[2] and right[2] > 200 > right[0]


@pytest.mark.parametrize(
    ("elements", "tl", "want"),
    [
        ([{**PLATE, "filter": {"brightnes": 1}}], [], "E-SCHEMA"),
        ([{**PLATE, "fill": {"gradient": ["#fff"]}}], [], "E-SCHEMA"),
        ([{**PLATE, "blend": "burn"}], [], "E-SCHEMA"),
        (
            [PLATE],
            [{"at": 0, "target": "plate", "action": "animate", "to": {"filter": {"tint": {}}}}],
            "E-SCHEMA",
        ),
    ],
)
def test_wrong_fields_are_errors(elements: Any, tl: Any, want: str) -> None:
    assert {code for code, _ in _errors(elements, tl)} == {want}


def test_a_gradient_goes_only_where_one_is_drawn() -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    icon = {"id": "i", "type": "icon", "name": "check"}
    go = {"at": 0, "target": "i", "action": "animate"}
    at = "/scenes/0/canvas/timeline/0/to/"
    assert _errors([icon], [{**go, "to": {"color": ramp}}]) == [("E-ACTION", at + "color")]
    assert _errors([icon], [{**go, "to": {"fill": ramp}}]) == [("E-ACTION", at + "fill")]
    dim = {**go, "to": {"filter": {"tint": {"amount": 0.5}}}}
    assert _errors([icon], [dim]) == [("E-ACTION", at + "filter/tint")]
    red = {"tint": {"color": "#ff0000"}}
    assert _errors([{**icon, "filter": red}], [dim]) == []


def test_a_flow_takes_them_as_one() -> None:
    flow = {"id": "f", "type": "flow", "nodes": [{"id": "a"}, {"id": "b"}], "edges": [["a", "b"]]}
    more = {"depth": 2, "filter": {"blur": 2}, "blend": "multiply"}
    out = _resolved([{**flow, **more}])
    group = next(e for e in out.board["scenes"][0]["canvas"]["elements"] if e.get("id") == "f")
    assert {k: group.get(k) for k in more} == more


def test_an_overlay_cannot_blend() -> None:
    lay = {"id": "s", "type": "shape", "at": [0, 0, 40, 40], "blend": "multiply"}
    scene = {"title": {"text": "Hi"}, "overlays": {"elements": [lay], "timeline": []}}
    out = resolve({"version": 1, "title": "F", "scenes": [scene]}, Path.cwd())
    assert out.ok, out.findings
    found = [(f.code, f.pointer) for f in canvas_checks(out.board)]
    assert ("E-ELEMENT", "/scenes/0/overlays/elements/0/blend") in found


@pytest.mark.parametrize("under", ["linear-gradient(#000,#111)", "#808080"])
def test_what_an_opaque_plate_hides_does_not_stop_the_contrast_check(
    under: str, page: Session
) -> None:
    words = {
        "id": "w",
        "type": "text",
        "at": [100, 100],
        "text": "White on white",
        "color": "#ffffff",
    }
    plate = {**PLATE, "kind": "rect", "fill": "#ffffff", "filter": {"brightness": 0.99}}
    board = _load(page, [plate, {**words, "size": 48}], bg=under)
    found = browser_checks(page.measure(), preset("youtube"), moved(board))
    assert "W-CONTRAST" in {f.code for f in found}


@pytest.mark.parametrize("pace", ["hold", "reveal"])
def test_a_gradient_text_ends_in_the_colour_it_is_given(pace: str, page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    text = {
        "id": "w",
        "type": "text",
        "at": [40, 100],
        "text": "IIIIIIII",
        "size": 160,
        "weight": 900,
    }
    go = {"at": 0, "target": "w", "action": "animate", "dur": 0, "to": {"color": "#00ff00"}}
    blue = {**go, "at": 1, "dur": 0.2, "to": {"color": "#0000ff"}}
    _load(page, [{**text, "color": ramp}], [go, blue], scene={"pace": pace})

    def most(t: float) -> int:
        image = Image.open(io.BytesIO(_shot(page, t))).convert("RGB")
        seen: Any = image.getcolors(1 << 20)
        ink = [q for _, q in seen if max(q) - min(q) > 200]
        assert ink
        return max(range(3), key=lambda i: sum(q[i] for q in ink))

    assert [most(t) for t in (0.9, 1.5, 0.9)] == [1, 2, 1]


def test_a_gradient_text_takes_no_outline() -> None:
    ramp = {"gradient": ["#ff0000", "#0000ff"]}
    text = {"id": "w", "type": "text", "at": [40, 100], "text": "Hi", "size": 90}
    line = {"outline": {"width": 8, "color": "#ffffff"}}
    at = "/scenes/0/canvas/elements/0/outline"
    assert _errors([{**text, **line, "color": ramp}]) == [("E-ELEMENT", at)]
    go = {"at": 0, "target": "w", "action": "animate", "to": {"color": ramp}}
    assert _errors([{**text, **line}], [go]) == [("E-ELEMENT", at)]
    assert _errors([{**text, **line}]) == _errors([text], [go]) == []
    star = {"id": "s", "type": "shape", "kind": "star", "at": [300, 100, 90, 90]}
    turn = {"at": 0, "target": "w", "action": "morph", "to": "s", "outline": True}
    ramped = {**text, "color": ramp}
    assert _errors([ramped, star], [turn]) == _errors([text, star], [turn])


@pytest.mark.parametrize("value", ["blur(3px)", None, {"tint": 5}, {"tint": None}, 3, []])
@pytest.mark.parametrize("props", [True, False])
def test_a_set_with_no_filter_in_it_is_an_error(value: Any, props: bool) -> None:
    fields = {"props": {"filter": value}} if props else {"filter": value}
    found = _errors([PLATE], [{"at": 0, "target": "plate", "action": "set", **fields}])
    assert {code for code, _ in found} == {"E-ACTION"}


def test_a_tint_needs_its_colour_first() -> None:
    def go(at: float, action: str = "animate", key: str = "to", **tint: Any) -> dict[str, Any]:
        return {"at": at, "target": "plate", "action": action, key: {"filter": {"tint": tint}}}

    at = "/scenes/0/canvas/timeline/1/to/filter/tint"
    late = [go(1, color="#ff0000"), go(0.1, amount=1)]
    assert _errors([PLATE], late) == [("E-ACTION", at)]
    first = go(0, "set", "props", color="#ff0000", amount=0)
    assert _errors([PLATE], [first, go(0.5, amount=1)]) == []
    beside = {k: v for k, v in first.items() if k != "props"} | first["props"]
    assert _errors([PLATE], [beside, go(0.5, amount=1)]) == []


@pytest.mark.parametrize(
    "own", [{"kind": "arc", "from": 0, "to": 180}, {"kind": "rect", "fill": "none"}]
)
def test_a_shape_with_no_fill_takes_a_gradient_from_nothing(own: Any, page: Session) -> None:
    ramp = {"gradient": ["#ff0000", "#ff0000"]}
    go = {"at": 0.5, "target": "plate", "action": "animate", "dur": 1, "to": {"fill": ramp}}
    _load(page, [{**PLATE, **own}], [go])
    r, g, b = _at(page, 0.51, 320, 240)
    assert abs(r - 128) < 12 and abs(g - 128) < 12 and abs(b - 128) < 12

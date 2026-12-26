"""Elements that appear and leave in a direction (`wipe-in`, `wipe-out` with `angle` and
`soft`) and grow or shrink from a side (`scale-in`, `scale-out`, `pop-in` with `origin`)."""

import io
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageStat

from reelspec import timeline
from reelspec.canvas import canvas_checks
from reelspec.elements import ELEMENTS
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

sys.path.insert(0, str(Path(__file__).parent))
from old_frames import element_board, files_named, write_file  # noqa: E402

SIZE = (1280, 720)  # canvas size too, so page px are design px
AT = [200, 100, 800, 400]
BG, BLUE = (255, 255, 255), (51, 102, 255)
BOX = {"id": "x", "type": "shape", "kind": "rect", "fill": "#3366ff", "at": AT}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _load(
    session: Session,
    scene: dict[str, Any],
    tl: list[Any],
    folder: Path = Path("."),
    **more: Any,
) -> None:
    canvas = {**scene["canvas"], "timeline": tl}
    scenes = [{**scene, "canvas": canvas, "dur": 45}]
    board = {"version": 1, "title": "directions", "scenes": scenes, **more}
    if "brand-logo" in str(scene):
        board["theme"] = {"brand": {"logo": "logo.svg"}}
    found = validate(board) or canvas_checks(board)
    assert found == [], found
    resolved = resolve(board, folder)
    assert resolved.ok, resolved.findings
    timeline.load(session, resolved.board)


def _pixels(session: Session, t: float) -> Image.Image:
    session.seek(t)
    return Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")


def _ink(a: Image.Image, b: Image.Image) -> float:
    """How much two pictures differ, over the whole of them."""
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).sum)


def _shares(part: Image.Image, whole: Image.Image, empty: Image.Image, n: int = 3) -> list[float]:
    """How much of the element shows in `part`, in n bands from the top of its ink down."""
    x0, y0, x1, y1 = ImageChops.difference(whole, empty).getbbox() or (0, 0, 0, 0)
    out = []
    for i in range(n):
        band = (x0, y0 + (y1 - y0) * i // n, x1, y0 + (y1 - y0) * (i + 1) // n)
        shown = _ink(part.crop(band), empty.crop(band))
        out.append(shown / max(1, _ink(whole.crop(band), empty.crop(band))))
    return out


def _box(session: Session, *tl: dict[str, Any], **more: Any) -> None:
    """One blue rectangle on white, 800 x 400 at (200, 100), with these entries."""
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [{**BOX, **more}]}
    entries = [{"at": 0, "dur": 2, "target": "x", "ease": "linear", **e} for e in tl]
    _load(session, {"canvas": canvas}, entries)


def _solid(img: Image.Image, x: float, y: float) -> float:
    """How solid the blue is at a point: 0 the white background, 1 the element."""
    return (255 - img.getpixel((round(x), round(y)))[0]) / (255 - BLUE[0])  # type: ignore[index]


def _edges(img: Image.Image) -> tuple[int, int, int, int] | None:
    return ImageChops.difference(img, Image.new("RGB", SIZE, BG)).getbbox()


@pytest.mark.parametrize(
    ("angle", "way"), [(0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (45, (1, 1))]
)
def test_soft_wipe_half_way_fades_along_angle(
    session: Session, angle: float, way: tuple[int, int]
) -> None:
    _box(session, {"action": "wipe-in", "angle": angle, "soft": 1})
    img = _pixels(session, 1.0)
    walk = [i / 10 for i in range(-9, 10)]  # through the centre, along the angle
    seen = [_solid(img, 600 + 195 * way[0] * s, 300 + 195 * way[1] * s) for s in walk]
    assert all(a > b for a, b in zip(seen, seen[1:], strict=False)), seen
    assert abs(seen[9] - 0.5) < 0.02
    across = [_solid(img, 600 - 150 * way[1] * s, 300 + 150 * way[0] * s) for s in (-1, 0, 1)]
    assert max(across) - min(across) < 0.02  # the same along the edge


def test_soft_wipe_starts_clear_and_ends_solid(session: Session) -> None:
    _box(session, {"action": "wipe-in", "angle": 90, "soft": 1})
    assert _edges(_pixels(session, 0.0)) is None
    end = _pixels(session, 2.0)
    _box(session)
    assert _ink(end, _pixels(session, 2.0)) == 0


def test_soft_share_is_the_width_of_the_edge(session: Session) -> None:
    _box(session, {"action": "wipe-in", "from": "left", "soft": 0.25})
    img = _pixels(session, 1.0)  # the edge has gone half of 1.25 ways: 500 px; it is 200 wide
    assert _solid(img, 490, 300) > 0.98 and _solid(img, 710, 300) == 0
    assert abs(_solid(img, 600, 300) - 0.5) < 0.02


def test_angle_without_soft_has_a_sharp_edge(session: Session) -> None:
    _box(session, {"action": "wipe-in", "angle": 45})
    img = _pixels(session, 1.0)
    assert _solid(img, 596, 296) == 1 and _solid(img, 604, 304) == 0
    assert _solid(img, 700, 196) == 1 and _solid(img, 500, 404) == 0


def test_soft_radial_wipe_is_solid_in_the_middle(session: Session) -> None:
    _box(session, {"action": "wipe-in", "from": "radial", "soft": 0.5})
    img = _pixels(session, 1.0)
    assert _solid(img, 600, 300) == 1 and _solid(img, 205, 105) == 0
    assert 0 < _solid(img, 860, 300) < 1


def test_soft_wipe_out_leaves_the_same_way(session: Session) -> None:
    _box(session, {"action": "wipe-out", "angle": 90, "soft": 0.5})
    img = _pixels(session, 1.0)  # the top has gone first
    assert _solid(img, 600, 110) == 0 and _solid(img, 600, 490) == 1
    assert _edges(_pixels(session, 2.0)) is None


def test_wipe_in_after_soft_wipe_out_shows_it_again(session: Session) -> None:
    out = {"action": "wipe-out", "angle": 90, "soft": 0.5}
    _box(session, out, {"at": 3, "action": "fade-in", "dur": 1})
    assert _solid(_pixels(session, 5.0), 600, 110) == 1


def test_soft_wipe_keeps_what_the_element_draws_outside_its_box(session: Session) -> None:
    line = {"stroke": "#3366ff", "stroke-width": 40}
    _box(session, {"action": "wipe-in", "angle": 90, "soft": 0.1}, **line)
    late = _edges(_pixels(session, 1.9))
    _box(session, **line)
    whole = _edges(_pixels(session, 1.9))
    assert late and whole and late[:3] == whole[:3]


@pytest.mark.parametrize("kind", ["modal", "spotlight"])
def test_soft_wipe_dims_the_canvas_evenly(session: Session, kind: str) -> None:
    dimmer: dict[str, Any] = {"id": "x", "type": "modal", "title": "Hi", "at": [400, 200, 400, 200]}
    if kind == "spotlight":
        dimmer = {"id": "x", "type": "highlight", "kind": kind, "target": [400, 200, 400, 200]}
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [dimmer]}
    wipe = {"at": 0, "dur": 2, "target": "x", "ease": "linear", "action": "wipe-in"}
    _load(session, {"canvas": canvas}, [{**wipe, "angle": 90, "soft": 1}])
    corners = [(5, 5), (1275, 5), (5, 715), (1275, 715), (300, 300)]
    seen = {t: [_pixels(session, t).getpixel(c) for c in corners] for t in (0, 1, 2)}
    assert all(len(set(at)) == 1 for at in seen.values()), seen  # the same all around
    start, half, end = (seen[t][0][0] for t in (0, 1, 2))  # type: ignore[index]
    under = _pixels(session, 0.5).getpixel((600, 390))  # where the panel has not come yet
    around = _pixels(session, 0.5).getpixel((5, 5))
    assert under == (around if kind == "modal" else BG)
    assert start == 255 and abs(half - (start + end) / 2) <= 2 and end < 150


def test_from_and_angle_together_are_refused() -> None:
    entry = {"at": 0, "target": "x", "action": "wipe-in", "from": "left", "angle": 30}
    canvas = {"size": list(SIZE), "elements": [BOX], "timeline": [entry]}
    board = {"version": 1, "title": "d", "scenes": [{"canvas": canvas, "dur": 2}]}
    found = [*validate(board), *canvas_checks(board)]
    assert found and all("angle" in f.message for f in found), found


def _only(img: Image.Image, part: tuple[int, ...]) -> Image.Image:
    out = Image.new("RGB", SIZE)
    out.paste(img.crop(part), part)  # type: ignore[arg-type]
    return out


# A chart's reference line is drawn by its chart, so it has nothing of its own to wipe; a
# diagram's piece is never written (tests/test_diagram_pieces.py).
DRAWN_ELSEWHERE = {"chart-ref", "diagram-piece"}


@pytest.mark.parametrize("name", sorted(set(ELEMENTS) - DRAWN_ELSEWHERE))
def test_every_element_appears_from_the_top_down(
    session: Session, name: str, tmp_path: Path
) -> None:
    scene = element_board(name, ELEMENTS[name].example)["scenes"][0]
    elements = scene["canvas"]["elements"]
    eid = elements[0 if name == "block" else -1]["id"]
    if name == "split":
        elements += [{"id": i, "type": "text", "text": "Half", "in": eid} for i in "ab"]
    for file in files_named([scene, "logo.svg"]):
        write_file(tmp_path / file)
    # an edge a tenth of the way wide, stopped at the middle of what the element draws
    wipe = {"at": 0, "target": eid, "action": "wipe-in", "ease": "linear", "angle": 90, "soft": 0.1}
    _load(session, scene, [], tmp_path)
    whole = _pixels(session, 2.0)
    box = f"() => document.querySelector(`[data-el='{eid}']`).getBoundingClientRect().toJSON()"
    rect = session.page.evaluate(box)
    _load(session, scene, [{**wipe, "at": 7, "dur": 4}], tmp_path)
    empty = _pixels(session, 2.0)
    part: tuple[int, ...] = (0, 0, *SIZE)
    if name == "modal":  # it dims the canvas around its panel too, which has no direction
        part = tuple(round(rect[k]) for k in ("left", "top", "right", "bottom"))
    whole, empty = _only(whole, part), _only(empty, part)
    _, y0, _, y1 = ImageChops.difference(whole, empty).getbbox() or (0, 0, 0, 0)
    share = ((y0 + y1) / 2 - rect["top"]) / rect["height"]
    gone = min(0.95, max(0.05, (share + 0.05) / 1.1))
    _load(session, scene, [{**wipe, "dur": round(2 / gone, 3)}], tmp_path)
    top, _, bottom = _shares(_only(_pixels(session, 2.0), part), whole, empty)
    assert top - bottom > 0.15, (top, bottom)


HELD = {  # origin -> the box at half size
    "center": (400, 200, 800, 400),
    "left": (200, 200, 600, 400),
    "right": (600, 200, 1000, 400),
    "top": (400, 100, 800, 300),
    "bottom": (400, 300, 800, 500),
    "top-left": (200, 100, 600, 300),
    "top-right": (600, 100, 1000, 300),
    "bottom-left": (200, 300, 600, 500),
    "bottom-right": (600, 300, 1000, 500),
}


@pytest.mark.parametrize("origin", HELD)
def test_scale_in_half_way_holds_its_origin_still(session: Session, origin: str) -> None:
    grow = {"action": "scale-in", "from": 0, "origin": origin, "fade": False}
    _box(session, grow)
    img = _pixels(session, 1.0)
    assert _edges(img) == HELD[origin]
    assert _solid(img, *[sum(HELD[origin][i::2]) / 2 for i in (0, 1)]) == 1  # solid: no fade


def test_scale_along_one_axis_keeps_the_other(session: Session) -> None:
    grow = {"action": "scale-in", "from": 0, "fade": False}
    _box(session, {**grow, "axis": "x", "origin": "left"})
    assert _edges(_pixels(session, 1.0)) == (200, 100, 600, 500)
    _box(session, {**grow, "axis": "y", "origin": "bottom", "action": "scale-out"})
    assert _edges(_pixels(session, 1.0)) == (200, 300, 1000, 500)
    assert _edges(_pixels(session, 2.0)) is None


def test_pop_in_grows_out_of_its_corner(session: Session) -> None:
    _box(session, {"action": "pop-in", "origin": "bottom-right"})
    for t in (0.6, 1.0, 1.4):
        edges = _edges(_pixels(session, t))
        assert edges and edges[2:] == (1000, 500)


def test_scale_from_a_side_after_a_size_tween_uses_the_new_size(session: Session) -> None:
    size = {"action": "animate", "to": {"size": [400, 400]}, "dur": 0.5}
    out = {"at": 1, "action": "scale-out", "from": 0, "origin": "right", "fade": False}
    _box(session, size, out)
    assert _edges(_pixels(session, 2.0)) == (400, 200, 600, 400)


def test_connector_follows_an_element_that_grows_from_a_side(session: Session) -> None:
    other = {**BOX, "id": "y", "at": [100, 560, 100, 100]}
    wire = {"id": "w", "type": "connector", "from": "x.right", "to": "y.top"}
    elements = [BOX, other, wire]
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": elements}
    grow = {"at": 0, "dur": 2, "target": "x", "ease": "linear", "action": "scale-in"}
    grow |= {"from": 0, "axis": "x", "origin": "left", "fade": False}
    _load(session, {"canvas": canvas}, [grow])
    session.seek(1.0)
    path = "() => document.querySelector(`[data-el='w'] path`).getAttribute('d')"
    x, y = [float(v) for v in re.findall(r"-?[\d.]+", session.page.evaluate(path))[:2]]
    assert abs(x - 600) <= 1 and abs(y - 300) <= 1


def test_directions_reverse_seek_identical_frames(session: Session) -> None:
    _box(
        session,
        {"action": "wipe-in", "angle": 30, "soft": 0.4},
        {"at": 2.2, "action": "scale-out", "axis": "y", "origin": "top", "from": 0.2, "dur": 1},
        {"at": 3.5, "action": "pop-in", "origin": "bottom-left", "dur": 1},
        {"at": 5, "action": "wipe-out", "from": "radial", "soft": 1, "dur": 1},
    )
    times = [0.25 * i for i in range(26)]
    ahead = [_pixels(session, t).tobytes() for t in times]
    back = [_pixels(session, t).tobytes() for t in reversed(times)]
    assert ahead == back[::-1]


def test_scale_from_a_side_holds_it_while_already_scaled(session: Session) -> None:
    half = {"action": "animate", "to": {"scale": 0.5}, "dur": 0.5}
    out = {"at": 1, "action": "scale-out", "from": 0, "origin": "left", "fade": False}
    _box(session, half, out)
    assert _edges(_pixels(session, 1.0)) == (400, 200, 800, 400)
    assert _edges(_pixels(session, 2.0)) == (400, 250, 600, 350)


def test_origin_holds_a_side_after_a_turn_about_another(session: Session) -> None:
    turn = {"action": "animate", "to": {"scale": 1}, "origin": "bottom", "dur": 0.5}
    out = {"at": 1, "action": "scale-out", "from": 0, "origin": "left", "fade": False}
    _box(session, turn, out)
    assert _edges(_pixels(session, 2.0)) == HELD["left"]


@pytest.mark.parametrize("origin", ["center", "top-left", "bottom-right"])
def test_cursor_grows_from_the_named_corner_not_its_tip(session: Session, origin: str) -> None:
    cursor = {"id": "x", "type": "cursor", "at": [600, 300]}
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [cursor]}
    grow = {"at": 0, "dur": 2, "target": "x", "ease": "linear", "action": "scale-in", "from": 0}
    _load(session, {"canvas": canvas}, [{**grow, "origin": origin}])
    box = "() => { const r = document.querySelector(`[data-el='x']`).getBoundingClientRect();"
    box += " return [r.left, r.top, r.right, r.bottom]; }"
    held = []
    for t in (0.5, 2.0):
        session.seek(t)
        x0, y0, x1, y1 = session.page.evaluate(box)
        corners = {"center": ((x0 + x1) / 2, (y0 + y1) / 2), "top-left": (x0, y0)}
        held.append({**corners, "bottom-right": (x1, y1)}[origin])
    assert held[0] == pytest.approx(held[1], abs=0.5)


def test_text_that_shrank_to_nothing_passes_check(tmp_path: Path) -> None:
    text = {"id": "x", "type": "text", "text": "Gone", "size": 80, "at": AT}
    out = {"at": 2, "dur": 1, "target": "x", "action": "scale-out", "from": 0, "fade": False}
    canvas = {"size": list(SIZE), "elements": [text], "timeline": [out]}
    board = {"version": 1, "title": "d", "scenes": [{"canvas": canvas, "dur": 4}]}
    (tmp_path / "board.json").write_text(json.dumps(board))
    check = [sys.executable, "-m", "reelspec", "check", str(tmp_path / "board.json")]
    done = subprocess.run(check, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout


def test_restyled_modal_never_dims_only_while_it_appears(session: Session) -> None:
    modal = {"id": "x", "type": "modal", "title": "Hi", "at": [400, 200, 400, 200]}
    canvas = {"size": list(SIZE), "bg": "#ffffff", "elements": [modal]}
    wipe = {"at": 0, "dur": 2, "target": "x", "action": "wipe-in", "angle": 90, "soft": 1}
    scene = {"canvas": canvas}
    _load(session, scene, [wipe], styles={"modal": {"shadow": 0}})
    assert _pixels(session, 1.0).getpixel((5, 5)) == _pixels(session, 2.0).getpixel((5, 5))

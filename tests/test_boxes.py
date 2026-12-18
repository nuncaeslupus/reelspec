"""`box:<image-path>#<name>` targets (spec section 5, v0.4 contracts): a capture's named box,
scaled to wherever that image is drawn (an image element, the `window` template, the
`device` screen), for overlays, cursor and camera.

Gate: `box_target_error_px <= 2`, the largest gap between a highlight placed on a box target
and where that box's pixels land in the rendered frame (found by colour, so independent of
the runtime's own scaling).
"""

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.checks.static import static_checks
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (1280, 720)
ERROR_PX = 2.0
SHOT = (300, 400)  # a portrait capture: letterboxed by contain, cropped by cover
BOX = [110, 150, 80, 60]  # the named box, centred so cover keeps it in view
MAGENTA = (255, 0, 255)
TARGET = "box:shots/home.png#send"


@pytest.fixture(scope="module")
def shots(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A board directory with shots/home.png (grey, the box magenta) and its box file."""
    base = tmp_path_factory.mktemp("boxes")
    (base / "shots").mkdir()
    image = Image.new("RGB", SHOT, (200, 200, 200))
    x, y, w, h = BOX
    image.paste(MAGENTA, (x, y, x + w, y + h))
    image.save(base / "shots" / "home.png")
    doc = {"size": list(SHOT), "boxes": {"send": BOX}}
    (base / "shots" / "home.boxes.json").write_text(json.dumps(doc), encoding="utf-8")
    return base


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


SCENES: dict[str, dict[str, Any]] = {
    "image element": {
        "canvas": {
            "size": [1280, 720],
            "elements": [
                {
                    "type": "image",
                    "src": "shots/home.png",
                    "fit": "contain",
                    "at": [200, 100, 600, 450],
                }
            ],
        }
    },
    "window scene": {"window": {"items": [{"result": "shots/home.png"}]}},
    "device scene": {"device": {"screen": "shots/home.png", "title": "On your phone"}},
}


def _board(scene: dict[str, Any], overlays: bool) -> dict[str, Any]:
    over = {"overlays": [{"id": "hl", "type": "highlight", "pad": 0, "target": TARGET}]}
    full = {**scene, "dur": 3, "transition": "cut", **(over if overlays else {})}
    return {"version": 1, "title": "boxes", "defaults": {"pace": "hold"}, "scenes": [full]}


def _magenta_box(png: bytes) -> dict[str, float]:
    """Bounds of the near-magenta pixels in a frame, in page px."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = image.size
    px = image.load()
    assert px is not None
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]  # type: ignore[misc]
            if r > 200 and b > 200 and g < 80:
                xs.append(x)
                ys.append(y)
    assert xs, "no magenta drawn"
    return {"x": min(xs), "y": min(ys), "w": max(xs) + 1 - min(xs), "h": max(ys) + 1 - min(ys)}


def _edge_error(a: dict[str, float], b: dict[str, float]) -> float:
    pairs = ((a["x"], b["x"]), (a["y"], b["y"]))
    ends = ((a["x"] + a["w"], b["x"] + b["w"]), (a["y"] + a["h"], b["y"] + b["h"]))
    return max(abs(p - q) for p, q in (*pairs, *ends))


def _resolved(board: dict[str, Any], base: Path) -> dict[str, Any]:
    resolved = resolve(board, base)
    assert resolved.ok, resolved.findings
    out: dict[str, Any] = resolved.board
    return out


@pytest.mark.parametrize("case", list(SCENES))
def test_box_target_hits_scaled_box(session: Session, shots: Path, case: str) -> None:
    t = 2.99  # settled: the window template measures its targets at rest
    timeline.load(session, _resolved(_board(SCENES[case], overlays=False), shots))
    session.seek(t)
    drawn = _magenta_box(session.screenshot("png"))
    board = _resolved(_board(SCENES[case], overlays=True), shots)
    assert static_checks(board) == []
    timeline.load(session, board)
    placed = next(r["box"] for r in session.boxes(t) if r["target"] == "hl")
    error = _edge_error(placed, drawn)
    print(f"box_target_error_px = {error:.3f} ({case}: placed {placed}, drawn {drawn})")
    assert error <= ERROR_PX


def test_box_target_moves_cursor_and_camera(shots: Path) -> None:
    canvas = {
        **SCENES["image element"]["canvas"],
        "timeline": [
            {"at": 0, "target": "camera", "action": "zoom-to", "to": TARGET, "scale": 1.5}
        ],
    }
    overlays = {
        "elements": [{"id": "cur", "type": "cursor", "target": TARGET}],
        "timeline": [{"at": 0.5, "target": "cur", "action": "move", "to": TARGET, "dur": 0.5}],
    }
    scene = {"canvas": canvas, "overlays": overlays, "dur": 3}
    board = _resolved({"version": 1, "title": "b", "scenes": [scene]}, shots)
    assert [f.code for f in static_checks(board)] == []


def test_unknown_box_is_E_TARGET(shots: Path) -> None:
    (shots / "shots" / "nobox.png").write_bytes((shots / "shots" / "home.png").read_bytes())
    image = SCENES["image element"]
    overlays = [
        {"type": "highlight", "target": "box:shots/home.png#missing"},  # unknown name
        {"type": "highlight", "target": "box:shots/nobox.png#send"},  # no box file
        {"type": "highlight", "target": "box:shots/gone.png#send"},  # no image
        {"type": "highlight", "target": "box:shots/home.png"},  # no name
        {"type": "highlight", "target": TARGET},  # fine
    ]
    board = {
        "version": 1,
        "title": "b",
        "scenes": [
            {**image, "overlays": overlays},
            {
                "title": {"text": "Not drawn here"},
                "overlays": [{"type": "badge", "text": "x", "target": TARGET}],
            },
        ],
    }
    found = [(f.code, f.pointer) for f in static_checks(_resolved(board, shots))]
    assert found == [
        ("E-TARGET", "/scenes/0/overlays/0/target"),
        ("E-TARGET", "/scenes/0/overlays/1/target"),
        ("E-TARGET", "/scenes/0/overlays/2/target"),
        ("E-TARGET", "/scenes/0/overlays/3/target"),
        ("E-TARGET", "/scenes/1/overlays/0/target"),
    ]


BAD_BOX_FILES: dict[str, Any] = {
    "zero size": {"size": [0, 400], "boxes": {"send": BOX}},
    "string size": {"size": ["300", "400"], "boxes": {"send": BOX}},
    "bool size": {"size": [True, 400], "boxes": {"send": BOX}},
    "short size": {"size": [300], "boxes": {"send": BOX}},
    "string box": {"size": list(SHOT), "boxes": {"send": "110,150,80,60"}},
    "short box": {"size": list(SHOT), "boxes": {"send": [110, 150, 80]}},
    "string in box": {"size": list(SHOT), "boxes": {"send": [110, "150", 80, 60]}},
    "infinite box": {"size": list(SHOT), "boxes": {"send": [110, 150, float("inf"), 60]}},
    "negative w": {"size": list(SHOT), "boxes": {"send": [110, 150, -80, 60]}},
    "negative h": {"size": list(SHOT), "boxes": {"send": [110, 150, 80, -60]}},
    "box outside size": {"size": list(SHOT), "boxes": {"send": [250, 150, 80, 60]}},
    "box left of size": {"size": list(SHOT), "boxes": {"send": [-10, 150, 80, 60]}},
}


@pytest.mark.parametrize("case", list(BAD_BOX_FILES))
def test_bad_box_file_is_E_TARGET(shots: Path, tmp_path: Path, case: str) -> None:
    (tmp_path / "shots").mkdir()
    (tmp_path / "shots" / "home.png").write_bytes((shots / "shots" / "home.png").read_bytes())
    doc = json.dumps(BAD_BOX_FILES[case])
    (tmp_path / "shots" / "home.boxes.json").write_text(doc, encoding="utf-8")
    scene = {**SCENES["image element"], "overlays": [{"type": "highlight", "target": TARGET}]}
    board = {"version": 1, "title": "b", "scenes": [scene]}
    found = [(f.code, f.pointer) for f in static_checks(_resolved(board, tmp_path))]
    assert found == [("E-TARGET", "/scenes/0/overlays/0/target")]


def test_box_prefix_is_reserved_for_targets() -> None:
    """An element id can never read as a box target: `box:` ids are refused by name."""
    canvas = {
        "size": [1280, 720],
        "elements": [{"id": "box:a", "type": "text", "text": "hi", "at": [0, 0]}],
    }
    scene = {"canvas": canvas, "overlays": [{"id": "box:b", "type": "badge", "text": "x"}]}
    found = validate({"version": 1, "title": "b", "scenes": [{**scene, "dur": 3}]})
    assert [(f.code, f.pointer) for f in found] == [
        ("E-SCHEMA", "/scenes/0/canvas/elements/0/id"),
        ("E-SCHEMA", "/scenes/0/overlays/0/id"),
    ]
    assert all("prefix 'box:' is reserved for box targets" in f.message for f in found)

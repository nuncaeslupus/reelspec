"""Animated backgrounds (`bg`): every type is a pure function of (t, seed), drawn by
`runtime/backgrounds.js`; the Python side validates, describes and prices them.

The gate counts the types whose frames differ between seeking forward and backward, or
that draw nothing (`backgrounds_failing_reverse_seek == 0`).
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.backgrounds import BACKGROUNDS, motion_cost
from reelspec.cli import main
from reelspec.estimate import estimate_gif_bytes
from reelspec.model import validate
from reelspec.presets import load_presets
from reelspec.resolve import resolve
from reelspec.runtime import Session

SIZE = (320, 180)
TIMES = [0.0, 0.7, 1.9, 3.1, 3.9]
# a 2x2 picture for the image type (no network: a data URL)
IMAGE = (
    "data:image/svg+xml;base64,"
    "PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnIHdpZHRoPSc0MCcgaGVpZ2h0PScyMCc+"
    "PHJlY3Qgd2lkdGg9JzIwJyBoZWlnaHQ9JzIwJyBmaWxsPScjMzM2Jy8+PHJlY3QgeD0nMjAnIHdpZHRoPScy"
    "MCcgaGVpZ2h0PScyMCcgZmlsbD0nIzYzMycvPjwvc3ZnPg=="
)


# a clip needs extracted frames; tests/test_media_render.py draws `video`
PAINTED = [k for k in BACKGROUNDS if k != "video"]


def _bg(kind: str, **extra: Any) -> dict[str, Any]:
    bg: dict[str, Any] = {"type": kind, "speed": "fast", **extra}
    if kind == "image":
        bg["src"] = IMAGE
    return bg


def _board(bg: Any = None, where: str = "defaults") -> dict[str, Any]:
    scene: dict[str, Any] = {"title": {"text": "Hi"}, "dur": 4}
    board: dict[str, Any] = {"version": 1, "title": "bg", "scenes": [scene]}
    if bg is not None and where == "defaults":
        board["defaults"] = {"bg": bg}
    elif bg is not None and where == "scene":
        scene["bg"] = bg
    elif bg is not None:  # canvas
        board["scenes"] = [
            {
                "canvas": {"bg": bg, "elements": [{"type": "shape", "at": [20, 20, 80, 40]}]},
                "dur": 4,
            }
        ]
    return board


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _frames(session: Session, board: dict[str, Any], times: list[float]) -> dict[float, bytes]:
    session.load(board)
    out: dict[float, bytes] = {}
    for t in times:
        session.seek(t)
        out[t] = session.screenshot("png")
    return out


def _failing(session: Session, bg: dict[str, Any], where: str = "defaults") -> list[str]:
    """Why `bg` fails: reverse seek differs, nothing drawn, or (animated) nothing moves."""
    board = _board(bg, where)
    forward = _frames(session, board, TIMES)
    session.seek(TIMES[-1])
    backward = {t: f for t, f in _frames(session, board, TIMES[::-1]).items()}
    bare = _frames(session, _board(), TIMES)
    why = []
    if any(forward[t] != backward[t] for t in TIMES):
        why.append("reverse seek differs")
    if any(forward[t] == bare[t] for t in TIMES):
        why.append("blank")
    if bg["type"] != "solid" and len(set(forward.values())) < len(TIMES):
        why.append("static")
    return why


def test_backgrounds_reverse_seek(session: Session) -> None:
    assert len(BACKGROUNDS) >= 12
    failing = {k: why for k in PAINTED if (why := _failing(session, _bg(k)))}
    print(f"backgrounds_failing_reverse_seek == {len(failing)}")
    assert failing == {}


@pytest.mark.parametrize("where", ["scene", "canvas"])
def test_scene_and_canvas_bg(session: Session, where: str) -> None:
    assert _failing(session, _bg("aurora"), where) == []


def test_static_background_frames_equal(session: Session) -> None:
    moving = []
    for kind in PAINTED:
        frames = _frames(session, _board(_bg(kind, motion="none")), [2.5, 3.9])
        if frames[2.5] != frames[3.9]:
            moving.append(kind)
    assert moving == []


def test_seed_changes_background(session: Session) -> None:
    same = []
    for kind in PAINTED:
        if kind == "solid":
            continue
        a = _frames(session, _board(_bg(kind, seed=1)), [1.0])[1.0]
        b = _frames(session, _board(_bg(kind, seed=2)), [1.0])[1.0]
        if a == b:
            same.append(kind)
    assert same == []


def test_python_and_js_list_same_types(session: Session) -> None:
    assert session.page.evaluate("() => reelspec.bg.types") == list(BACKGROUNDS)


@pytest.mark.parametrize("where", ["defaults", "scene", "canvas"])
def test_schema_accepts_bg_at_each_level(where: str) -> None:
    assert validate(_board({"type": "mesh", "colors": ["#123", "accent"], "seed": 3}, where)) == []
    assert validate(_board("#101820", where)) == []
    bad = validate(_board({"type": "lava"}, where))
    assert bad and all(f.code == "E-SCHEMA" for f in bad)


def test_image_bg_src_is_inlined(tmp_path: Path) -> None:
    (tmp_path / "bg.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    board = _board({"type": "image", "src": "bg.svg"}, "scene")
    out = resolve(board, tmp_path)
    assert out.findings == []
    assert out.board["scenes"][0]["bg"]["src"].startswith("data:image/svg+xml;base64,")
    missing = resolve(_board({"type": "image", "src": "no.png"}), tmp_path)
    assert [f.pointer for f in missing.findings] == ["/defaults/bg/src"]


def test_describe_bg_type(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["describe", "bg:aurora"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("bg:aurora: ") and "speed" in out and "seed" in out
    assert main(["describe", "bg:lava"]) == 2


def test_size_estimate_counts_background_motion() -> None:
    gif = load_presets()["readme-gif"]
    durs = [10.0]
    moving = _board({"type": "mesh"})
    assert motion_cost(moving, durs) == pytest.approx(10 * BACKGROUNDS["mesh"].cost)
    assert motion_cost(_board({"type": "mesh", "motion": "none"}), durs) == 0
    assert motion_cost(_board("#123"), durs) == 0
    assert motion_cost(_board({"type": "waves"}, "scene"), durs) > 0
    still = estimate_gif_bytes(gif, 10)
    assert estimate_gif_bytes(gif, 10, motion_cost(moving, durs)) > still * 10
    # the measured mesh GIF (6 s, 14 981 001 B) is within 30 % of the estimate
    assert 0.7 < estimate_gif_bytes(gif, 6, 6 * BACKGROUNDS["mesh"].cost) / 14_981_001 < 1.3


def test_looping_board_background_loops(session: Session) -> None:
    board = {
        "version": 1,
        "title": "loop",
        "defaults": {"loop": True, "bg": _bg("mesh")},
        "scenes": [{"terminal": {"lines": [{"cmd": "ls"}]}, "dur": 3.3}],
    }
    total = session.load(board)["total"]
    frames = _frames(session, board, [0.0, total / 2, total])
    assert frames[0.0] == frames[total] != frames[total / 2]


def test_a_scene_theme_colours_its_own_background(session: Session) -> None:
    """Ramp steps in a scene's bg are the scene's look, not the board's (they were
    read from the board: a green scene kept a blue background)."""
    bg = {"type": "duotone", "colors": ["bg", "primary.400"], "motion": "none"}
    scene: dict[str, Any] = {"title": {"text": "x"}, "dur": 2, "bg": bg}
    red = {"extends": "clean", "palette": {"primary": "#c4122f"}}
    boards: dict[str, dict[str, Any]] = {
        "scene": {"scenes": [{**scene, "theme": red}]},
        "board": {"theme": red, "scenes": [scene]},
        "none": {"scenes": [scene]},
    }
    colours = {}
    for name, part in boards.items():
        out = resolve({"version": 1, "title": "t", **part}, Path(), font_mode="offline")
        assert out.ok, out.findings
        session.reset(SIZE)
        session.load(out.board)
        session.seek(1)
        colours[name] = session.page.evaluate(
            """() => {
              const cv = [...document.querySelectorAll('.bg-layer')].pop();
              const at = (x) => [...cv.getContext('2d').getImageData(x, cv.height / 2, 1, 1).data];
              return [at(2), at(cv.width - 3)];
            }"""
        )
    assert colours["scene"] == colours["board"] != colours["none"]

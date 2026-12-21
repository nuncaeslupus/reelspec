"""v0.6 backgrounds (R38): common knobs on every type, 8 new types, palette roles and ramp
steps in `colors`.

The gate counts the new types whose frames differ between seeking forward and backward
(`reverse_seek_diffs == 0`); the v0.5 types keep their frames (`test_backgrounds.py` and the
baseline hashes).
"""

import io
from collections.abc import Iterator
from typing import Any

import pytest
from PIL import Image

from reelspec import palettes
from reelspec.backgrounds import BACKGROUNDS, COMMON, describe
from reelspec.model import validate
from reelspec.runtime import Session

SIZE = (320, 180)
TIMES = [0.0, 0.7, 1.9, 3.1, 3.9]
ACCENT = "#0b5fff"
NEW = ["radial", "conic", "duotone", "halftone", "contours", "rays", "shapes", "split"]


def _board(bg: Any) -> dict[str, Any]:
    scene = {"canvas": {"elements": [{"type": "shape", "at": [0, 0, 1, 1], "fill": "bg"}]}}
    return {"version": 1, "title": "bg", "defaults": {"bg": bg}, "scenes": [{**scene, "dur": 4}]}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _frames(session: Session, board: dict[str, Any], times: list[float]) -> list[bytes]:
    session.load(board)
    out = []
    for t in times:
        session.seek(t)
        out.append(session.screenshot("png"))
    return out


def test_backgrounds_count_at_least_22_each_with_4_knobs() -> None:
    assert len(BACKGROUNDS) >= 22
    assert set(NEW) <= set(BACKGROUNDS)
    few = {}
    for name in BACKGROUNDS:
        info = describe(name)
        assert info is not None
        knobs = [f for f in info["fields"] if f["name"] != "type" and f["doc"]]
        if len(knobs) < 4:
            few[name] = len(knobs)
    assert few == {}
    assert {"colors", "speed", "seed", "intensity", "grain", "vignette", "scale"} <= set(COMMON)


def test_backgrounds_schema_takes_knobs_and_rejects_bad_values() -> None:
    good = {
        "type": "radial",
        "colors": ["primary.300", "bg"],
        "stops": [0, 1],
        "center": [0.3, 0.7],
        "radius": 0.8,
        "cycle": 0.2,
        "drift": 0.1,
        "grain": 0.3,
        "vignette": 0.4,
        "intensity": 0.8,
        "scale": 1.5,
        "angle": 30,
    }
    assert validate(_board(good)) == []
    assert validate(_board({"type": "rays", "count": 12})) == []
    for bad in ({"center": [2, 0]}, {"grain": 3}, {"scale": 0}, {"count": 0}):
        assert validate(_board({"type": "rays", **bad})), bad


def _brightest(png: bytes) -> tuple[float, float]:
    """The centroid of the brightest pixels (within 2 grey levels of the top)."""
    img = Image.open(io.BytesIO(png)).convert("L")
    w = img.size[0]
    px = img.tobytes()
    top = max(px)
    hits = [i for i, v in enumerate(px) if v >= top - 2]
    return sum(i % w for i in hits) / len(hits), sum(i // w for i in hits) / len(hits)


@pytest.mark.parametrize("center", [(0.3, 0.7), (0.75, 0.25)])
def test_background_radial_center_moves_brightest_pixel(
    session: Session, center: tuple[float, float]
) -> None:
    bg = {"type": "radial", "colors": ["#ffffff", "#000000"], "center": list(center)}
    x, y = _brightest(_frames(session, _board({**bg, "motion": "none"}), [1.0])[0])
    assert abs(x - center[0] * SIZE[0]) <= 2 and abs(y - center[1] * SIZE[1]) <= 2


def test_backgrounds_new_types_reverse_seek_equal(session: Session) -> None:
    diffs = {}
    for name in NEW:
        board = _board({"type": name, "speed": "fast", "grain": 0.2, "cycle": 0.5})
        forward = _frames(session, board, TIMES)
        session.seek(TIMES[-1])
        backward = _frames(session, board, TIMES[::-1])[::-1]
        if forward != backward or len(set(forward)) < len(TIMES):
            diffs[name] = sum(a != b for a, b in zip(forward, backward, strict=True))
    print(f"reverse_seek_diffs == {len(diffs)}")
    assert diffs == {}


def test_backgrounds_ramp_steps_and_roles_resolve(session: Session) -> None:
    def colour(c: str) -> tuple[int, ...]:
        board = _board({"type": "solid", "colors": [c]})
        board["theme"] = {"accent": ACCENT}  # a flat (resolved) theme
        png = _frames(session, board, [0.0])[0]
        rgb = Image.open(io.BytesIO(png)).convert("RGB").tobytes()
        i = (SIZE[0] * SIZE[1] // 2 + SIZE[0] // 2) * 3  # the middle pixel
        return tuple(rgb[i : i + 3])

    light, dark = colour("primary.100"), colour("primary.800")
    assert sum(light) > sum(dark) + 200
    assert colour("neutral.50") != colour("neutral.900")
    assert colour("accent") != colour("bg")
    want = palettes.ramp(palettes.to_oklch(ACCENT))[300]  # the same maths as palettes.py
    got = colour("primary.300")
    assert all(abs(g - int(want[1 + 2 * i : 3 + 2 * i], 16)) <= 2 for i, g in enumerate(got))


def test_common_knobs_change_frames(session: Session) -> None:
    base = {"type": "mesh", "motion": "none"}
    plain = _frames(session, _board(base), [1.0])[0]
    for knob, value in [("grain", 0.5), ("vignette", 0.8), ("intensity", 0.3), ("scale", 2)]:
        assert _frames(session, _board({**base, knob: value}), [1.0])[0] != plain, knob

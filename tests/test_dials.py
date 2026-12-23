"""Dials and parts (v0.6 R38-R40): surface, shape, density and motion knobs, and the dial
map every theme starts from (`look.DIAL_MAP`).

Gate: `dial_monotonic_failures == 0`: for every dial of `DIAL_MAP` and every numeric knob it
moves, the knob's resolved value never turns back as the dial goes from its first to its
last value (an unset value, the built-in look, is skipped).
"""

from pathlib import Path
from typing import Any

import pytest

from reelspec.look import DIAL_MAP, RADIUS_BOUNDS
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.templates import DIALS

TERMINAL = {"terminal": {"title": "Run", "lines": [{"cmd": "make"}]}, "dur": 2}
CHAT = {"chat": {"user": "Make a video", "agent": "Done.", "agentName": "AI"}, "dur": 2}
STEPS = [0, 0.25, 0.5, 0.75, 1]


def _board(theme: Any, *scenes: dict[str, Any]) -> dict[str, Any]:
    return {"version": 1, "title": "t", "theme": theme, "scenes": list(scenes or [TERMINAL])}


def _resolved(theme: Any, tmp: Path, *scenes: dict[str, Any]) -> Any:
    out = resolve(_board(theme, *scenes), tmp)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    return out.board


def _errors(theme: Any, tmp: Path, *scenes: dict[str, Any]) -> list[tuple[str, str]]:
    out = resolve(_board(theme, *scenes), tmp)
    return [(f.code, f.pointer) for f in out.findings if f.severity == "error"]


def _get(flat: dict[str, Any], path: str) -> Any:
    for head in path.split("."):
        flat = flat.get(head) if isinstance(flat, dict) else None  # type: ignore[assignment]
    return flat


def _page(session: Session, board: dict[str, Any], script: str) -> Any:
    session.load(board)
    session.seek(1.5)
    return session.page.evaluate(script)


def _monotonic(values: list[Any]) -> bool:
    nums = [v for v in values if v is not None]
    pairs = list(zip(nums, nums[1:], strict=False))
    return all(a <= b for a, b in pairs) or all(a >= b for a, b in pairs)


def test_dial_energy_raises_motion_speed_monotonically(tmp_path: Path) -> None:
    speeds = [
        _resolved({"name": "default", "energy": e}, tmp_path)["theme"]["motion"]["speed"]
        for e in STEPS
    ]
    assert speeds == sorted(set(speeds)) and speeds[2] == 1  # mid energy: the profile's speed
    # the page: a template entrance is further along at the same t
    with Session((320, 180)) as session:
        shown = [
            _page(
                session,
                _resolved({"name": "neon", "energy": e}, tmp_path),
                "reelspec.profile.pr(0.1, 0, 1)",
            )
            for e in STEPS
        ]
    assert shown == sorted(set(shown)), shown

    # the gate: every dial moves each numeric knob one way only
    failures = []
    for dial, knobs in DIAL_MAP.items():
        options = DIALS[dial] or STEPS
        flats = [_resolved({"name": "neon", dial: v}, tmp_path)["theme"] for v in options]
        for path in knobs:
            values = [_get(flat, path) for flat in flats]
            if not _monotonic(values) or all(v is None for v in values):
                failures.append((dial, path, values))
    assert failures == [], f"dial_monotonic_failures = {len(failures)}: {failures}"


def test_dial_roundness_zero_and_one_give_radius_bounds(tmp_path: Path) -> None:
    low, high = (_resolved({"name": "neon", "roundness": r}, tmp_path) for r in (0, 1))
    assert (low["theme"]["radius"], high["theme"]["radius"]) == RADIUS_BOUNDS
    radius = "getComputedStyle(document.querySelector('.panel')).borderTopLeftRadius"
    with Session((640, 360)) as session:
        drawn = [_page(session, b, radius) for b in (low, high)]
    assert drawn == [f"{RADIUS_BOUNDS[0]}px", f"{RADIUS_BOUNDS[1]}px"]
    # a theme's own shape part is a default the dial moves; the board's own part wins
    (tmp_path / "round.yaml").write_text("extends: calm\nshape: { radius: 4 }\n")
    dialled = _resolved({"extends": "round.yaml", "roundness": 1}, tmp_path)["theme"]
    assert dialled["radius"] == RADIUS_BOUNDS[1]
    pinned = {"extends": "round.yaml", "roundness": 1, "shape": {"radius": 6}}
    assert _resolved(pinned, tmp_path)["theme"]["radius"] == 6


def test_parts_surface_shape_density_knobs_reach_the_page(tmp_path: Path) -> None:
    look = {
        "name": "default",
        "surface": {"style": "flat", "blur": 6, "opacity": 0.5, "border": "accent", "elevation": 1},
        "shape": {"radius": 10, "stroke": 3, "corner": "cut"},
        "density": {"gap": 30, "padding": 24, "text_scale": 1.2},
        "motion": {"stagger": 0.2, "transition": "push"},
    }
    board = _resolved(look, tmp_path, TERMINAL, CHAT)
    theme = board["theme"]
    assert theme["surface"]["style"] == "flat" and theme["radius"] == 10
    assert board["defaults"]["transition"] == "push"  # the motion part's transition
    script = """(() => {
      const p = getComputedStyle(document.querySelector('.panel'));
      const chat = getComputedStyle(document.querySelector('.chat'));
      const bub = getComputedStyle(document.querySelector('.bub'));
      return [document.documentElement.dataset.surface, p.backdropFilter, p.borderTopWidth,
              p.borderTopColor, p.boxShadow !== 'none', p.clipPath.startsWith('polygon'),
              chat.gap, bub.paddingTop, bub.zoom];
    })()"""
    with Session((1280, 720)) as session:
        got = _page(session, board, script)
        accent = session.page.evaluate("getComputedStyle(document.body).getPropertyValue('--ac')")
    assert got[:3] == ["flat", "blur(6px)", "3px"]
    assert got[4:] == [True, True, "30px", "24px", "1.2"]
    r, g, b = (int(accent.strip()[i : i + 2], 16) for i in (1, 3, 5))
    assert got[3] == f"rgb({r}, {g}, {b})"

    # motion.stagger fills the list entries that set none
    boxes = [{"id": i, "type": "shape", "kind": "rect", "at": [x, 100, 80, 80]}
             for i, x in (("a", 100), ("b", 300))]  # fmt: skip
    along = {"target": ["a", "b"], "action": "along", "path": [[0, 0], [9, 9]], "dur": 1}
    timeline = [{"at": 0, **along}, {"at": 1, **along, "stagger": 0.5}]
    canvas = {"canvas": {"elements": boxes, "timeline": timeline}, "dur": 3}
    filled = _resolved(look, tmp_path, canvas)["scenes"][0]["canvas"]["timeline"]
    assert [e["stagger"] for e in filled] == [0.2, 0.5]

    # a string surface over a theme's surface knobs keeps the knobs
    (tmp_path / "glassy.yaml").write_text("extends: default\nsurface: { blur: 8 }\n")
    flat = _resolved({"extends": "glassy.yaml", "surface": "glass"}, tmp_path)["theme"]
    assert flat["surface"] == {"blur": 8, "style": "glass"}
    # the normal dial values leave the built-in look
    normal = _resolved({"name": "neon", "contrast": "normal", "density": "normal"}, tmp_path)
    assert not normal["theme"].get("shape") and not normal["theme"].get("density")


def test_parts_unknown_knob_or_value_gives_e_part(tmp_path: Path) -> None:
    assert _errors({"name": "calm", "surface": {"blurr": 4}}, tmp_path) == [
        ("E-PART", "/theme/surface/blurr")
    ]
    assert _errors({"name": "calm", "shape": {"corner": "oval"}}, tmp_path) == [
        ("E-PART", "/theme/shape/corner")
    ]
    scene = {**TERMINAL, "theme": {"density": {"gap": 4}, "shape": {"stroke": 2}}}
    assert _errors("calm", tmp_path, TERMINAL, scene) == [
        ("E-PART", "/scenes/1/theme/density"),
        ("E-PART", "/scenes/1/theme/shape/stroke"),
    ]
    # a v0.5 inline theme with a surface name stays a plain theme: no I-LOOK
    out = resolve(_board({"extends": "calm", "surface": "glass"}), tmp_path)
    assert [f for f in out.findings if f.code == "I-LOOK"] == []
    assert out.board["theme"]["surface"] == "glass"


def test_dials_border_injection_gives_e_part(tmp_path: Path) -> None:
    bad = "red;}html{background:url(http://x)}"
    assert _errors({"name": "calm", "surface": {"border": bad}}, tmp_path) == [
        ("E-PART", "/theme/surface/border")
    ]
    for ok in ("accent", "#336699", "rgb(10, 20, 30)", "teal", "primary.300"):
        assert _errors({"name": "calm", "surface": {"border": ok}}, tmp_path) == [], ok
    # a ramp step is resolved against the palette in force
    flat = _resolved(
        {"name": "calm", "palette": "forest", "surface": {"border": "primary.300"}}, tmp_path
    )["theme"]
    assert flat["surface"]["border"].startswith("#")


def test_dials_non_numeric_blur_gives_e_part(tmp_path: Path) -> None:
    for knobs, pointer in (
        ({"surface": {"blur": "4px);x:url(y"}}, "/theme/surface/blur"),
        ({"surface": {"opacity": 1.5}}, "/theme/surface/opacity"),
        ({"surface": {"elevation": True}}, "/theme/surface/elevation"),
        ({"density": {"gap": -1}}, "/theme/density/gap"),
        ({"density": {"text_scale": 3}}, "/theme/density/text_scale"),
        ({"shape": {"stroke": "2"}}, "/theme/shape/stroke"),
    ):
        assert _errors({"name": "calm", **knobs}, tmp_path) == [("E-PART", pointer)], knobs


@pytest.mark.parametrize(("word", "number"), [("low", 0.2), ("medium", 0.5), ("high", 0.8)])
def test_dial_words_draw_like_their_numbers(tmp_path: Path, word: str, number: float) -> None:
    dials = ("energy", "roundness", "depth", "texture")
    by_word = _resolved({"name": "neon", **dict.fromkeys(dials, word)}, tmp_path)
    assert by_word == _resolved({"name": "neon", **dict.fromkeys(dials, number)}, tmp_path)


def test_dial_wrong_word_or_number_says_what_it_takes(tmp_path: Path) -> None:
    for value, says in (("loud", "'low', 'medium', 'high'"), (2, "maximum of 1")):
        out = resolve(_board({"name": "calm", "energy": value}), tmp_path)
        assert [(f.code, f.pointer) for f in out.findings] == [("E-SCHEMA", "/theme/energy")]
        assert says in out.findings[0].message

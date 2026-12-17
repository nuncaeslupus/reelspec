"""Motion checks, timeline conflicts and loop (spec §5 "New finding codes", R19).

Gate: `motion_misclassified_boards == 0`: each seeded motion defect board in
`examples/defects/motion/` yields exactly its expected code and pointer (a missed or
extra finding counts), and every board in `examples/clean/` yields no motion or timeline
finding (one counts).
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render
from reelspec.actions import ACTIONS
from reelspec.canvas import canvas_checks
from reelspec.checks import motion

ROOT = Path(__file__).resolve().parent.parent
DEFECTS = ROOT / "examples" / "defects" / "motion"
CLEAN = ROOT / "examples" / "clean"
MOTION_CODES = {"W-MOTION-FAST", "W-MOTION-CUTS", "E-TIMELINE"}
EXPECT = re.compile(r"^# expect: (\S+) (\S+)$")


def _expected(path: Path) -> tuple[str, str]:
    match = EXPECT.match(path.read_text().splitlines()[0])
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _found(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(path).findings]


def test_motion_defects_yield_exact_code() -> None:
    boards = sorted(DEFECTS.glob("*.yaml"))
    wrong = {p.name: _found(p) for p in boards if _found(p) != [_expected(p)]}
    assert sorted(_expected(p)[0] for p in boards) == [
        "E-TIMELINE",
        "W-MOTION-CUTS",
        "W-MOTION-FAST",
        "W-MOTION-FAST",
    ]
    assert len(wrong) == 0, wrong  # motion_misclassified_boards (defects)


def test_clean_boards_have_no_motion_findings() -> None:
    boards = sorted(CLEAN.glob("*.yaml"))
    assert any("canvas" in p.read_text() for p in boards)  # canvas boards are in the corpus
    wrong = {
        p.name: hits for p in boards if (hits := [c for c, _ in _found(p) if c in MOTION_CODES])
    }
    assert len(wrong) == 0, wrong  # motion_misclassified_boards (clean)


def test_every_action_declares_what_it_drives() -> None:
    assert [a.name for a in ACTIONS.values() if not a.drives] == []


def _scene(timeline: list[Any]) -> dict[str, Any]:
    els = [{"id": "a", "type": "button", "text": "A"}, {"id": "b", "type": "button", "text": "B"}]
    return {
        "version": 1,
        "title": "t",
        "scenes": [{"canvas": {"elements": els, "timeline": timeline}}],
    }


def test_timeline_conflicts_need_a_shared_property_on_one_target_at_once() -> None:
    def codes(tl: list[Any]) -> list[str]:
        return [f.pointer for f in canvas_checks(_scene(tl)) if f.code == "E-TIMELINE"]

    pulse = {"target": "a", "action": "pulse", "dur": 0.6}
    assert codes([{**pulse, "at": 0}, {**pulse, "at": 0.3}]) == ["/scenes/0/canvas/timeline/1"]
    assert codes([{**pulse, "at": 0}, {**pulse, "at": "+0"}]) == []  # back to back
    assert codes([{**pulse, "at": 0}, {**pulse, "at": 0.3, "target": "b"}]) == []
    assert codes([{**pulse, "at": 0}, {"at": 0.3, "target": "a", "action": "glow"}]) == []
    sets = [{"at": 1, "target": "a", "action": "set", "props": {"text": x}} for x in "XY"]
    assert codes(sets) == ["/scenes/0/canvas/timeline/1"]  # two sets at one instant


def test_cut_windows() -> None:
    assert motion.too_many_cuts([1.0, 2.0, 3.0, 3.9]) == 3
    assert motion.too_many_cuts([1.0, 2.0, 3.0, 4.0]) is None  # four cuts span 3 s: 1/s
    assert motion.too_many_cuts([0.5, 5.0, 5.5, 6.0, 9.0]) is None


LOOP_SCENES = [
    {
        "canvas": {
            "elements": [
                {"id": "hi", "type": "text", "text": "Hello", "at": [500, 300], "size": 64}
            ],
            "timeline": [
                {"at": 0, "target": "hi", "action": "fade-in"},
                {"at": 0.8, "target": "hi", "action": "pulse"},
            ],
        }
    },
    {
        "canvas": {
            "bg": "panel",
            "elements": [{"type": "text", "text": "Bye", "at": [560, 320], "size": 64}],
        }
    },
]


def _hashes(tmp_path: Path, name: str, scenes: list[Any], loop: bool) -> list[str]:
    board = {"version": 1, "title": "loop", "defaults": {"loop": loop}, "scenes": scenes}
    path = tmp_path / f"{name}.yaml"
    path.write_text(yaml.safe_dump(board))
    out = render.render(path, formats=["mp4"])
    assert not out.errors, out.errors
    return out.frame_hashes


@pytest.mark.parametrize("scenes", [LOOP_SCENES, LOOP_SCENES[:1]], ids=["two-scenes", "one-scene"])
def test_loop_last_frame_equals_first(tmp_path: Path, scenes: list[Any]) -> None:
    looped = _hashes(tmp_path, "loop", scenes, loop=True)
    plain = _hashes(tmp_path, "plain", scenes, loop=False)
    assert looped[0] == looped[-1]
    assert plain[0] != plain[-1]
    assert len(looped) == len(plain)  # the return fits in the last scene's end


def test_loop_holds_on_a_final_card(tmp_path: Path) -> None:
    scenes = [*LOOP_SCENES[:1], {"outro": {"text": "Try it", "url": "example.com"}}]
    looped = _hashes(tmp_path, "loop", scenes, loop=True)
    assert looped == _hashes(tmp_path, "plain", scenes, loop=False)
    assert looped[0] != looped[-1]

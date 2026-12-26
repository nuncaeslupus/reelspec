"""`old_frames.py`, the comparison of old boards' frames that CI runs against the base."""

import json
from pathlib import Path
from typing import Any

import old_frames
import pytest
from old_frames import ON_PURPOSE, STAGE, action_board, compare, differences, make, small_boards

from reelspec import render
from reelspec.actions import ACTIONS
from reelspec.checks.static import static_checks
from reelspec.elements import ELEMENTS
from reelspec.templates import TEMPLATES


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    made = tmp_path_factory.mktemp("boards")
    make(made)
    return made


def test_frame_baselines_cover_every_element_and_action(folder: Path) -> None:
    names = {p.stem for p in folder.glob("*-*.json")}
    assert names == {
        *(f"element-{n}" for n in ELEMENTS if n != old_frames.MADE),
        *(f"action-{n}" for n in ACTIONS),
        *(f"template-{n}" for n in TEMPLATES),
    }


def test_small_boards_have_no_faults(folder: Path) -> None:
    """A board that shows nothing because its example names something missing compares
    nothing: an example that names a new id needs it in `STAGE`."""
    faults = {}
    for path in sorted(folder.glob("*-*.json")):
        resolved, _, out = render._open(path, None, None, "offline")
        found = [*out.findings, *static_checks(resolved.board)]
        errors = [f.message for f in found if f.severity == "error" and f.code != "E-FONT"]
        if errors:
            faults[path.stem] = errors
    assert faults == {}


def test_every_action_board_uses_its_action() -> None:
    for name, action in ACTIONS.items():
        canvas = action_board(name, action.example)["scenes"][0]["canvas"]
        assert action.example in canvas["timeline"], name
        assert {e["id"] for e in canvas["elements"] if "in" not in e} <= set(STAGE), name
    assert small_boards()["action-pop-in"]["title"] == "pop-in"


def test_differences_name_the_board_and_the_first_frame() -> None:
    old = {"same": ["a"], "new code fails": ["a"], "never drawn": [], "x/moved": ["a", "b", "c"]}
    new = {"same": ["a"], "new code fails": [], "never drawn": ["x"], "x/moved": ["a", "x", "y"]}
    assert differences(old, new) == {
        "new code fails": "no longer drawn",
        "x/moved": "2 frames differ, the first at 0.2 s",
    }
    assert "3 frames before, 1 now" in differences(old, {**new, "x/moved": ["a"]})["x/moved"]


def test_compare_fails_on_a_change_and_on_boards_that_compare_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def written(name: str, data: dict[str, Any]) -> Path:
        (tmp_path / name).write_text(json.dumps(data))
        return tmp_path / name

    old, new = written("old", {"b": ["1"]}), written("new", {"b": ["2"]})
    assert compare(tmp_path, old, old) == 0
    assert compare(tmp_path, old, new) == 1
    empty = written("empty", {"b": []})
    assert compare(tmp_path, empty, empty) == 1
    still = written("still", {"action-click": ["1", "1"]})
    assert compare(tmp_path, still, still) == 1

    # a small board the base cannot draw would guard nothing; a repository's own may be invalid
    assert compare(tmp_path, *[written("undrawn", {"a": ["1", "2"], "element-x": []})] * 2) == 1
    assert (
        compare(tmp_path, *[written("invalid", {"a": ["1", "2"], "examples/x.yaml": []})] * 2) == 0
    )

    # a change on purpose is excused once: not when the base lists it already
    monkeypatch.setattr(old_frames, "ROOT", tmp_path)
    monkeypatch.setattr(old_frames, "ON_PURPOSE", written("purpose", {"b": "asked for"}))
    assert compare(tmp_path / "base", old, new) == 0
    assert compare(tmp_path, old, new) == 1
    (tmp_path / "base").mkdir()
    (tmp_path / "base" / "purpose").write_text('{"b": "an earlier change"}')
    assert compare(tmp_path / "base", old, new) == 0


def test_changes_on_purpose_say_why() -> None:
    assert all(json.loads(ON_PURPOSE.read_text()).values())

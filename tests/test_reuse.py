"""A second render of the same output draws only what changed, and gives the same frames."""

import copy
import os
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render, reuse
from reelspec.cli import main

BOARD: dict[str, Any] = {
    "version": 1,
    "title": "Reuse",
    "defaults": {"pace": "hold", "bg": {"type": "solid", "colors": ["#101020"]}},
    "scenes": [
        {"id": "a", "dur": 1.2, "title": {"text": "One"}},
        {"id": "b", "dur": 1.2, "title": {"text": "Two"}},
        {"id": "c", "dur": 1.2, "title": {"text": "Three"}},
    ],
}
FPS = 15


@pytest.fixture(autouse=True)
def on(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("REELSPEC_REUSE", "1")
    monkeypatch.setattr(reuse, "cache_dir", lambda: tmp_path / "cache" / "fonts")


def draw(tmp_path: Path, board: dict[str, Any], fresh: bool = False) -> render.Outcome:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    out = render.render(path, tmp_path / "out", ["gif"], "readme-gif", fresh=fresh)
    assert out.outputs, out.findings
    return out


def edited(**scenes: dict[str, Any]) -> dict[str, Any]:
    board = copy.deepcopy(BOARD)
    for s in board["scenes"]:
        s |= scenes.get(s["id"], {})
    return board


def same_as_fresh(tmp_path: Path, board: dict[str, Any]) -> render.Outcome:
    """The render with reuse, once a render without it has given the very same frames."""
    out = draw(tmp_path, board)
    assert out.frame_hashes == draw(tmp_path, board, fresh=True).frame_hashes
    return out


def test_nothing_changed_draws_nothing(tmp_path: Path) -> None:
    first = draw(tmp_path, BOARD)
    assert first.reused == 0
    again = draw(tmp_path, BOARD)
    assert again.reused == len(first.frame_hashes)
    assert again.frame_hashes == first.frame_hashes


def test_an_edited_scene_is_drawn_and_the_others_are_kept(tmp_path: Path) -> None:
    draw(tmp_path, BOARD)
    out = same_as_fresh(tmp_path, edited(b={"title": {"text": "Changed"}}))
    drawn = len(out.frame_hashes) - out.reused
    assert drawn == pytest.approx(1.2 * FPS, abs=2)


def test_a_scene_that_moves_in_time_keeps_its_frames(tmp_path: Path) -> None:
    draw(tmp_path, BOARD)
    # b and c start 6 frames later
    out = same_as_fresh(tmp_path, edited(a={"dur": 1.6}))
    # those from the end of a's fade on (a itself is timed by its dur), but for a few whose
    # clock now falls on the other side of a round time by a float's last digit
    assert out.reused >= 0.7 * 1.4 * FPS


def test_a_moving_background_follows_the_video_clock(tmp_path: Path) -> None:
    def moving(board: dict[str, Any]) -> dict[str, Any]:
        board["defaults"]["bg"] = {"type": "aurora"}
        return board

    draw(tmp_path, moving(edited()))
    same_length = same_as_fresh(tmp_path, moving(edited(b={"title": {"text": "Changed"}})))
    assert same_length.reused > 0
    same_as_fresh(tmp_path, moving(edited(b={"title": {"text": "Changed"}}, a={"dur": 1.6})))


@pytest.mark.parametrize(
    "change", [{"theme": "paper"}, {"defaults": {**BOARD["defaults"], "transition": "slide"}}]
)
def test_what_every_scene_shares_is_in_the_key(tmp_path: Path, change: dict[str, Any]) -> None:
    draw(tmp_path, BOARD)
    assert same_as_fresh(tmp_path, {**BOARD, **change}).reused == 0


def test_only_the_last_render_is_kept(tmp_path: Path) -> None:
    draw(tmp_path, BOARD)
    out = draw(tmp_path, edited(b={"title": {"text": "Changed"}}))
    kept = list(reuse.folder(tmp_path / "out").iterdir())
    assert 0 < len(kept) <= len(out.frame_hashes)


def test_the_longest_unused_outputs_go_first(tmp_path: Path) -> None:
    homes = [tmp_path / "frames" / n for n in ("old", "new", "now")]
    for i, home in enumerate(homes):
        reuse.save(home, "k", b"x" * 100)
        os.utime(home, (i, i))
    reuse.prune(homes[2], {"k"}, limit=200)
    assert [h.exists() for h in homes] == [False, True, True]


def test_a_cache_that_cannot_be_written_is_no_error(tmp_path: Path) -> None:
    (tmp_path / "cache").write_text("a file where the folder goes")
    assert draw(tmp_path, BOARD).reused == 0


def test_the_command_says_what_it_reused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(edited(), sort_keys=False))
    cmd = ["render", str(path), "-o", str(tmp_path / "out"), "--format", "gif"]
    assert main(cmd) == 0
    assert "reused" not in capsys.readouterr().err
    assert main(cmd) == 0
    assert "frames reused)" in capsys.readouterr().err
    assert main([*cmd, "--fresh"]) == 0
    assert "reused" not in capsys.readouterr().err


def test_the_last_frame_shows_the_last_scene(tmp_path: Path) -> None:
    out = draw(tmp_path, edited(a={"dur": 1.6}))  # 3.0 - 1.8 is a rounding step above 1.2
    assert out.frame_hashes[-1] == out.frame_hashes[-3]


def _frames(out: render.Outcome) -> int:
    return len(out.frame_hashes)


def test_a_draft_is_half_the_size_with_the_same_length(tmp_path: Path) -> None:
    from reelspec.encode import probe

    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump({**BOARD, "preset": "x"}))
    draft = render.render(path, tmp_path / "draft", ["mp4"], draft=True)
    assert draft.outputs["mp4"].name == "draft.draft.mp4"  # never in the finished file's place
    seconds, size = probe(draft.outputs["mp4"])
    assert size == (640, 360)
    assert _frames(draft) == pytest.approx(draft.total * 15, abs=1.5)
    assert seconds == pytest.approx(draft.total, abs=0.15)
    # frames of another size are other pictures, and the size asked for wins over the draft's
    small = render.render(path, tmp_path / "draft", ["mp4"], scale=0.25, fps=5, draft=True)
    assert small.reused == 0 and probe(small.outputs["mp4"])[1] == (320, 180)
    assert _frames(small) == pytest.approx(small.total * 5, abs=1.5)


@pytest.mark.parametrize("name", ["board", "board.draft"])
def test_a_draft_leaves_the_finished_files_and_their_frames(tmp_path: Path, name: str) -> None:
    path = tmp_path / f"{name}.yaml"
    path.write_text(yaml.safe_dump(BOARD))
    full = render.render(path, formats=["gif"]).outputs["gif"]
    before = full.read_bytes()
    render.render(path, formats=["gif"], draft=True)
    assert full.read_bytes() == before
    again = render.render(path, formats=["gif"])
    assert again.reused == _frames(again)


def test_the_size_budget_counts_the_rate_asked_for(tmp_path: Path) -> None:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump({**BOARD, "scenes": [{**BOARD["scenes"][0], "dur": 40}]}))
    asked = {fps: render.render(path, formats=["gif"], fps=fps) for fps in (1, 60)}
    codes = {fps: [f.code for f in out.findings] for fps, out in asked.items()}
    assert "E-SIZE-BUDGET" in codes[60] and "E-SIZE-BUDGET" not in codes[1]


@pytest.mark.parametrize("wrong", [["--scale", "9"], ["--fps", "0"], ["--fps", "fast"]])
def test_a_size_or_rate_out_of_range_is_refused(tmp_path: Path, wrong: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["render", str(tmp_path / "board.yaml"), *wrong])
    assert stop.value.code == 2

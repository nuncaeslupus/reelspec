"""`still` and `render`: frames from the page, ffmpeg GIF/MP4, checks stop unless --force."""

import json
import math
import shutil
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import encode, render
from reelspec.cli import main
from reelspec.estimate import estimate_gif_bytes
from reelspec.presets import preset

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "examples" / "readme-demo.yaml"

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _write(tmp_path: Path, board: dict[str, Any]) -> Path:
    p = tmp_path / "board.json"
    p.write_text(json.dumps(board))
    return p


def _short(text: str = "hello", **header: Any) -> dict[str, Any]:
    """A one-scene board short enough to render in about a second."""
    return {"version": 1, "title": "t", "scenes": [{"title": {"text": text}, "dur": 0.5}], **header}


@pytest.fixture(scope="module")
def reference(tmp_path_factory: pytest.TempPathFactory) -> render.Outcome:
    out = tmp_path_factory.mktemp("ref") / "demo"
    return render.render(REFERENCE, out, formats=("gif",))


def test_render_reference_example_gif_within_budget(reference: render.Outcome) -> None:
    gif = reference.outputs["gif"]
    with Image.open(gif) as im:
        assert im.size == (800, 450)
        assert getattr(im, "n_frames", 1) == len(reference.frame_hashes)
    assert reference.findings == []
    assert gif.stat().st_size <= 5_000_000
    print(f"reference_gif_bytes={gif.stat().st_size} frames={len(reference.frame_hashes)}")


def test_render_leaves_no_frames_dir(reference: render.Outcome) -> None:
    assert not reference.frames_dir.exists()


def test_render_twice_gives_identical_frame_hashes(
    reference: render.Outcome, tmp_path: Path
) -> None:
    again = render.render(REFERENCE, tmp_path / "again", formats=("gif",))
    assert len(again.frame_hashes) == math.floor(reference.total * 15 + 1e-9) + 1
    assert again.frame_hashes == reference.frame_hashes


def test_size_estimate_within_30pct_of_real_gif(reference: render.Outcome) -> None:
    real = reference.outputs["gif"].stat().st_size
    est = estimate_gif_bytes(preset("readme-gif"), reference.total)
    assert abs(est - real) / real <= 0.30, (est, real)


def test_still_writes_png_of_requested_size(tmp_path: Path) -> None:
    out = tmp_path / "f.png"
    assert main(["still", str(REFERENCE), "--t", "1.5", "-o", str(out)]) == 0
    with Image.open(out) as im:
        assert im.format == "PNG"
        assert im.size == (1280, 720)
    sq = tmp_path / "sq.png"
    assert (
        main(["still", str(REFERENCE), "--t", "1", "--preset", "blog-square", "-o", str(sq)]) == 0
    )
    with Image.open(sq) as im:
        assert im.size == (1080, 1080)


def test_still_rejects_time_past_the_end(tmp_path: Path) -> None:
    board = _write(tmp_path, _short())
    assert main(["still", str(board), "--t", "9", "-o", str(tmp_path / "f.png")]) == 2


def test_render_preset_and_format_flags(tmp_path: Path) -> None:
    board = _write(tmp_path, _short())
    base = tmp_path / "out"
    assert main(["render", str(board), "-o", str(base), "--format", "mp4"]) == 0
    assert (tmp_path / "out.mp4").stat().st_size > 0
    assert not (tmp_path / "out.gif").exists()
    assert encode.probe(tmp_path / "out.mp4")[1] == (1280, 720)
    assert main(["render", str(board), "-o", str(base), "--preset", "blog-square"]) == 0
    assert encode.probe(tmp_path / "out.mp4")[1] == (1080, 1080)
    with Image.open(tmp_path / "out.gif") as im:
        assert im.size == (preset("blog-square").gif_width,) * 2


def test_render_default_base_is_next_to_board(tmp_path: Path) -> None:
    board = _write(tmp_path, _short())
    assert main(["render", str(board), "--format", "gif"]) == 0
    assert (tmp_path / "board.gif").exists()


def test_render_stops_on_errors_unless_force(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    board = _write(tmp_path, _short("{{missing}}"))
    base = tmp_path / "out"
    assert main(["render", str(board), "-o", str(base), "--format", "gif"]) == 1
    assert "E-VAR" in capsys.readouterr().err
    assert not (tmp_path / "out.gif").exists()
    assert main(["render", str(board), "-o", str(base), "--format", "gif", "--force"]) == 0
    assert (tmp_path / "out.gif").exists()
    var = ["--var", "missing=hi"]
    assert main(["render", str(board), "-o", str(base), "--format", "gif", *var]) == 0


def test_render_never_forces_past_schema_errors(tmp_path: Path) -> None:
    board = _write(tmp_path, {"version": 1, "title": "t", "scenes": [{"nope": {}}]})
    assert main(["render", str(board), "--force", "-o", str(tmp_path / "o")]) == 1


def test_page_exception_is_e_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(self: Any, t: float) -> None:
        raise render.PageError("Error: boom")

    monkeypatch.setattr(render.Session, "seek", boom)
    out = render.render(_write(tmp_path, _short()), tmp_path / "o", formats=("gif",))
    assert [f.code for f in out.errors] == ["E-RUNTIME"]
    assert out.outputs == {}


def _no_package() -> str:
    raise RuntimeError("no ffmpeg in the package")


def test_missing_ffmpeg_exits_2_with_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("shutil.which", lambda _: None)
    monkeypatch.setattr("imageio_ffmpeg.get_ffmpeg_exe", _no_package)
    assert main(["render", str(_write(tmp_path, _short())), "-o", str(tmp_path / "o")]) == 2
    assert "reelspec setup" in capsys.readouterr().err


def test_unknown_preset_and_format_exit_2(tmp_path: Path) -> None:
    board = str(_write(tmp_path, _short()))
    assert main(["render", board, "--preset", "nope"]) == 2
    assert main(["render", board, "--format", "avi"]) == 2


def _moving(seconds: float) -> dict[str, Any]:
    board = _short("moving", defaults={"pace": "hold"}, theme="neon")
    board["scenes"][0]["dur"] = seconds
    return board


def test_parallel_pages_draw_the_same_frames(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from reelspec import frames

    monkeypatch.setattr(frames, "MIN_FRAMES", 5)
    path = _write(tmp_path, _moving(2))
    one = render.render(path, tmp_path / "one", formats=("gif",), jobs=1)
    three = render.render(path, tmp_path / "three", formats=("gif",), jobs=3)
    assert one.frame_hashes and all(one.frame_hashes)
    assert len(set(one.frame_hashes)) > 1
    assert three.frame_hashes == one.frame_hashes


def test_a_helper_that_cannot_start_leaves_its_frames_to_the_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from reelspec import frames

    class Fake:
        size, requests = (1, 1), []  # type: ignore[var-annotated]
        t = 0.0

        def __init__(self, size: Any = None) -> None: ...
        def open(self) -> None:
            raise RuntimeError("no memory")

        def close(self) -> None: ...
        def seek(self, t: float) -> None:
            self.t = t

        def picture(self) -> str:
            return ""

        def screenshot(self, *_: Any) -> bytes:
            return str(self.t).encode()

    monkeypatch.setattr(frames, "Session", Fake)
    got: dict[int, bytes] = {}
    frames.draw(Fake(), {}, [0.0, 1.0, 2.0], got.__setitem__, 3)  # type: ignore[arg-type]
    assert got == {0: b"0.0", 1: b"1.0", 2: b"2.0"}


def test_a_page_error_stops_every_page_and_is_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    from reelspec import frames

    class Broken(render.Session):
        def open(self) -> None: ...
        def load(self, board: dict[str, Any]) -> dict[str, Any]:
            return {}

        def seek(self, t: float) -> None:
            raise render.PageError("boom")

    monkeypatch.setattr(frames, "Session", Broken)
    with pytest.raises(render.PageError, match="boom"):
        frames.draw(Broken(), {}, [0.0] * 9, lambda i, b: None, 2)


def test_job_count_flag_env_and_floor(monkeypatch: pytest.MonkeyPatch) -> None:
    from reelspec.frames import job_count

    monkeypatch.setenv("REELSPEC_JOBS", "2")
    assert job_count(None, 9000) == 2
    assert job_count(6, 9000) == 6  # the flag wins
    assert job_count(6, 130) == 2  # at least MIN_FRAMES each
    assert job_count(6, 10) == 1
    monkeypatch.setenv("REELSPEC_JOBS", "0")
    assert 1 <= job_count(None, 9000) <= 4


def test_jobs_flag_rejects_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["render", str(_write(tmp_path, _short())), "--jobs", "0"])
    assert exc.value.code == 2
    assert "--jobs" in capsys.readouterr().err

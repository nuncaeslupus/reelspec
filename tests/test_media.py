"""Media resolution and cache (v0.7 T4): local paths only, probed first, frames once per key.

Fixture clip: `tests/fixtures/media/clip.mp4`, 1 s of ffmpeg `testsrc` at 160x90, 10 fps.
"""

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from reelspec import media
from reelspec.checks.static import budget_checks
from reelspec.resolve import _file

FIX = Path(__file__).resolve().parent / "fixtures" / "media"
CLIP = FIX / "clip.mp4"

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


@pytest.fixture(autouse=True)
def _cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


def _board(*videos: dict[str, Any], bg: dict[str, Any] | None = None) -> dict[str, Any]:
    scene: dict[str, Any] = {"canvas": {"elements": [{"type": "video", **v} for v in videos]}}
    if bg is not None:
        scene["bg"] = bg
    return {"version": 1, "preset": "readme-gif", "scenes": [scene]}


def _board_dir(tmp_path: Path) -> Path:
    base = tmp_path / "boards"
    base.mkdir()
    shutil.copy(CLIP, base / "clip.mp4")
    shutil.copy(FIX / "bad.mp4", base / "bad.mp4")
    return base


# Each case is one way a clip cannot be used; the gate (e_media_recall >= 1.0) counts them.
E_MEDIA_CASES: dict[str, dict[str, Any]] = {
    "missing file": {"src": "nope.mp4"},
    "https url": {"src": "https://example.com/a.mp4"},
    "protocol-relative url": {"src": "//example.com/a.mp4"},
    "data url": {"src": "data:video/mp4;base64,AAAA"},
    "outside the folders": {"src": "../../etc/passwd"},
    "not a video": {"src": "bad.mp4"},
    "trim starts past the end": {"src": "clip.mp4", "trim": [2, 3]},
    "trim ends past the end": {"src": "clip.mp4", "trim": [0.2, 4]},
    "trim backwards": {"src": "clip.mp4", "trim": [0.8, 0.2]},
    "speed zero": {"src": "clip.mp4", "speed": 0},
    "speed not finite": {"src": "clip.mp4", "speed": float("nan")},
    "trim negative start": {"src": "clip.mp4", "trim": [-1, 0.5]},
    "trim a string": {"src": "clip.mp4", "trim": "12"},
}


def test_media_missing_url_bad_trim_give_e_media(tmp_path: Path) -> None:
    base = _board_dir(tmp_path)
    board = _board(*E_MEDIA_CASES.values())
    found = media.resolve_media(board, base, _file)
    pointers = {f.pointer for f in found if f.code == "E-MEDIA"}
    expected = {f"/scenes/0/canvas/elements/{j}/src" for j in range(len(E_MEDIA_CASES))}
    recall = len(pointers & expected) / len(expected)
    print(f"e_media_recall={recall:.2f} ({len(pointers & expected)}/{len(expected)})")
    assert recall >= 1.0, sorted(expected - pointers)
    assert all(f.severity == "error" and f.scene == 0 for f in found)
    els = board["scenes"][0]["canvas"]["elements"]
    assert all(el["src"] == {"video": None} for el in els)


def test_media_url_is_refused_before_any_process(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: Any, **_k: Any) -> None:
        raise AssertionError("no process for a URL")

    monkeypatch.setattr(subprocess, "run", boom)
    found = media.resolve_media(_board({"src": "http://x/a.mp4"}), Path("."), _file)
    assert [f.code for f in found] == ["E-MEDIA"]
    assert "URL" in found[0].message


def test_media_second_resolve_reuses_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = _board_dir(tmp_path)
    spec = {"src": "clip.mp4", "trim": [0.2, 0.8], "speed": 2, "at": [0, 0, 80, 45]}
    first = _board(spec)
    assert media.resolve_media(first, base, _file) == []
    video = first["scenes"][0]["canvas"]["elements"][0]["src"]["video"]
    # 0.6 s of clip at speed 2 lasts 0.3 s; readme-gif renders at 15 fps.
    assert video["fps"] == 15
    assert 4 <= video["count"] <= 5
    assert len(list(Path(video["dir"]).glob("*.jpg"))) == video["count"]
    assert video["size"] == [160, 90]  # the box asks for 2x 80x45 in design px, clip is smaller

    calls: list[list[str]] = []
    real = subprocess.run

    def spy(args: list[str], **kw: Any) -> Any:
        calls.append(args)
        return real(args, **kw)

    monkeypatch.setattr(subprocess, "run", spy)
    second = _board(spec)
    assert media.resolve_media(second, base, _file) == []
    assert second["scenes"][0]["canvas"]["elements"][0]["src"]["video"] == video
    assert not any("-vf" in a for a in calls)  # no extraction the second time

    changed = _board({**spec, "speed": 1})
    media.resolve_media(changed, base, _file)
    other = changed["scenes"][0]["canvas"]["elements"][0]["src"]["video"]
    assert other["dir"] != video["dir"]  # speed is part of the key


def test_media_extract_uses_no_shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base = _board_dir(tmp_path)
    seen: list[tuple[Any, dict[str, Any]]] = []
    real = subprocess.run

    def spy(args: Any, **kw: Any) -> Any:
        seen.append((args, kw))
        return real(args, **kw)

    monkeypatch.setattr(subprocess, "run", spy)
    board = _board({"src": "clip.mp4"})
    assert media.resolve_media(board, base, _file) == []
    seen = [call for call in seen if "-i" in call[0]]  # not the look at ffmpeg's encoders
    assert ["-vf" in args for args, _ in seen] == [False, True]  # probe first, then extract
    for args, kw in seen:
        assert isinstance(args, list) and all(isinstance(a, str) for a in args)
        assert kw.get("shell") is False
        assert kw.get("timeout")
    ff = seen[1][0]
    assert ff[ff.index("-i") + 1] == str((base / "clip.mp4").resolve())
    assert "-an" in ff  # audio dropped (D-3)


def test_media_found_in_project_media_folder(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    (project / "media").mkdir(parents=True)
    (project / "reelspec.toml").write_text("")
    shutil.copy(CLIP, project / "media" / "loop.mp4")
    boards = project / "boards"
    boards.mkdir()
    board = _board(bg={"type": "video", "src": "loop.mp4"})
    assert media.resolve_media(board, boards, _file) == []
    video = board["scenes"][0]["bg"]["src"]["video"]
    assert video["count"] == 15  # 1 s at 15 fps


def test_media_board_folder_wins_over_project_media(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    (project / "media").mkdir(parents=True)
    (project / "reelspec.toml").write_text("")
    (project / "media" / "clip.mp4").write_text("not a video")
    shutil.copy(CLIP, project / "clip.mp4")
    assert media.locate("clip.mp4", project, _file) == ((project / "clip.mp4").resolve(), "")


def test_frame_size_is_at_most_twice_the_box() -> None:
    assert media.frame_size((1920, 1080), (320, 180)) == (640, 360)
    assert media.frame_size((160, 90), (800, 450)) == (160, 90)  # never upscaled
    assert media.frame_size((1000, 1000), (100, 400)) == (800, 800)  # cover fills the box


def test_media_size_warns_and_feeds_size_budget(tmp_path: Path) -> None:
    base = _board_dir(tmp_path)
    small = _board({"src": "clip.mp4", "at": [0, 0, 40, 24]})
    media.resolve_media(small, base, _file)
    assert budget_checks(small, [3.0]) == []

    full = _board(bg={"type": "video", "src": "clip.mp4"})
    full["scenes"][0]["canvas"]["elements"] = []
    media.resolve_media(full, base, _file)
    found = budget_checks(full, [20.0])
    codes = {f.code: f for f in found}
    assert codes["W-MEDIA-SIZE"].severity == "warning"
    assert codes["W-MEDIA-SIZE"].pointer == "/scenes/0/bg/src"
    assert "E-SIZE-BUDGET" in codes  # 20 s of full-frame video is over the 5 MB GIF budget
    still = _board()
    assert [f.code for f in budget_checks(still, [20.0])] == []


def test_media_over_the_inline_cap_is_e_media(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A clip whose frames pass MAX_FRAMES or MAX_BYTES is E-MEDIA, nothing inlined."""
    base = _board_dir(tmp_path)
    monkeypatch.setattr(media, "MAX_FRAMES", 5)
    long = _board({"src": "clip.mp4"})
    found = media.resolve_media(long, base, _file)
    assert [(f.code, f.pointer) for f in found] == [("E-MEDIA", "/scenes/0/canvas/elements/0/src")]
    assert "over the 5 a clip may inline" in found[0].message and "_media" not in long
    monkeypatch.setattr(media, "MAX_FRAMES", 600)
    monkeypatch.setattr(media, "MAX_BYTES", 1000)
    heavy = _board({"src": "clip.mp4"})
    found = media.resolve_media(heavy, base, _file)
    assert [f.code for f in found] == ["E-MEDIA"] and "MB of frames" in found[0].message
    monkeypatch.setattr(media, "MAX_BYTES", 40 * 2**20)
    assert media.resolve_media(_board({"src": "clip.mp4"}), base, _file) == []


def test_a_media_folder_that_links_outside_the_project_is_not_read(tmp_path: Path) -> None:
    private, project = tmp_path / "private", tmp_path / "project"
    private.mkdir()
    (project / "own").mkdir(parents=True)
    for folder in (private, project / "own"):
        shutil.copy(CLIP, folder / "clip.mp4")
    (project / "reelspec.toml").write_text("")
    (project / "media").symlink_to(private, target_is_directory=True)
    assert media.find("clip.mp4", project, _file)[0] is None
    (project / "media").unlink()
    (project / "media").symlink_to(project / "own", target_is_directory=True)
    assert media.find("clip.mp4", project, _file)[0] == project / "own" / "clip.mp4"


@pytest.mark.parametrize("name", ["list.m3u8", "list.mp4", "list.ffconcat"])
def test_a_playlist_does_not_read_the_files_it_names(name: str, tmp_path: Path) -> None:
    base = _board_dir(tmp_path)
    outside = tmp_path / "private.ts"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(CLIP), "-c:v", "mpeg2video", str(outside)], check=True
    )
    hls = "#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1.0,\n{}\n#EXT-X-ENDLIST\n"
    text = "ffconcat version 1.0\nfile '{}'\n" if name.endswith("ffconcat") else hls
    (base / name).write_text(text.format(outside))
    (finding,) = media.resolve_media(_board({"src": name}), base, _file)
    assert finding.code == "E-MEDIA"
    with pytest.raises(media.MediaError):  # nor when the frames are taken
        media.extract(base / name, (0, 1), 1, 10, (160, 90))


@pytest.mark.parametrize("suffix", ["mov", "mkv", "webm", "avi", "gif", "ts"])
def test_the_usual_clip_files_are_read(suffix: str, tmp_path: Path) -> None:
    clip = tmp_path / f"c.{suffix}"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(CLIP), str(clip)], check=True)
    assert media.probe(clip).size == (160, 90)

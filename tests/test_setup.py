"""`reelspec setup` and running without an ffmpeg or a browser of one's own."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import imageio_ffmpeg
import pytest
from playwright.sync_api import Error as PlaywrightError

from reelspec import encode, media, runtime, setup, skill_install
from reelspec.cli import main

CLIP = Path(__file__).parent / "fixtures/media/clip.mp4"


@pytest.fixture
def no_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))


def _no_package() -> str:
    raise RuntimeError("no ffmpeg in the package")


def test_ffmpeg_comes_with_reelspec(no_path: None) -> None:
    exe = encode.ffmpeg()
    assert Path(exe).parent.parent == Path(imageio_ffmpeg.__file__).parent
    assert media.probe(CLIP) == media.Clip(1.0, (160, 90))  # and needs no ffprobe


def test_an_ffmpeg_without_h264_is_passed_over(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\necho ' V..... libopenh264 x'\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert encode.ffmpeg() != str(fake)
    monkeypatch.setattr(imageio_ffmpeg, "get_ffmpeg_exe", _no_package)
    assert encode.ffmpeg() == str(fake)  # better than none


def test_no_ffmpeg_names_setup(no_path: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(imageio_ffmpeg, "get_ffmpeg_exe", _no_package)
    with pytest.raises(encode.FfmpegMissing, match="reelspec setup"):
        encode.ffmpeg()
    with pytest.raises(media.MediaError, match="reelspec setup"):
        media.probe(CLIP)


def test_probe_gives_the_size_a_turned_clip_is_drawn_at(tmp_path: Path) -> None:
    turned = tmp_path / "turned.mp4"
    args = [encode.ffmpeg(), "-v", "error", "-display_rotation", "90", "-i", str(CLIP)]
    done = subprocess.run([*args, "-c", "copy", str(turned)], capture_output=True)
    if done.returncode != 0:
        pytest.skip("this ffmpeg is too old to turn a clip")
    assert encode.probe(turned)[1] == (90, 160)


def test_probe_refuses_what_has_no_picture(tmp_path: Path) -> None:
    text = tmp_path / "clip.mp4"
    text.write_text("not a clip")
    with pytest.raises(encode.FfmpegFailed):
        encode.probe(text)
    sound = tmp_path / "sound.wav"
    args = [encode.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "sine=duration=0.1", str(sound)]
    subprocess.run(args, check=True)
    with pytest.raises(encode.FfmpegFailed, match="no video stream"):
        encode.probe(sound)


def test_setup_ready(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["setup", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and [c["name"] for c in out["checks"]] == [
        "browser",
        "ffmpeg",
        "diagrams",
    ]
    assert not any(c["fixed"] for c in out["checks"])


def _launches(monkeypatch: pytest.MonkeyPatch, results: list[Exception | None]) -> list[bool]:
    """`setup._draw` answers with `results` in turn; the `own` of each call."""
    calls: list[bool] = []

    def draw(out: Path, own: bool) -> None:
        calls.append(own)
        result = results.pop(0)
        if result is not None:
            raise result

    monkeypatch.setattr(setup, "_draw", draw)
    return calls


def _installer(monkeypatch: pytest.MonkeyPatch, why: str) -> list[tuple[str, ...]]:
    calls: list[tuple[str, ...]] = []

    def run(*args: str) -> str:
        calls.append(args)
        return why

    monkeypatch.setattr(setup, "_playwright", run)
    return calls


def test_setup_downloads_the_browser(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _launches(monkeypatch, [runtime.BrowserMissing(), None])
    ran = _installer(monkeypatch, "")
    check = setup.browser_check(tmp_path / "f.jpg")
    assert check.ok and check.fixed and ran == [("install", setup.BROWSER)]


def test_setup_uses_chrome_when_the_download_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = _launches(monkeypatch, [runtime.BrowserMissing(), None])
    _installer(monkeypatch, "Error: blocked")
    check = setup.browser_check(tmp_path / "f.jpg")
    assert check.ok and not check.fixed and "Chrome or Edge" in check.message
    assert calls == [False, True]  # the computer's own browser only after the download


def test_setup_says_what_it_could_not_fix(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _launches(monkeypatch, [runtime.BrowserMissing(), runtime.BrowserMissing()])
    _installer(monkeypatch, "Error: blocked")
    assert main(["setup"]) == 1
    out = capsys.readouterr().out
    assert "Error: blocked" in out and "Google Chrome" in out and "Not ready" in out
    assert "ffmpeg works" in out  # the other check still ran


@pytest.mark.parametrize(("root", "installs"), [(True, 1), (False, 0)])
def test_setup_system_libraries_need_the_administrator(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, root: bool, installs: int
) -> None:
    lost: Any = PlaywrightError("Host system is missing dependencies to run browsers.")
    _launches(monkeypatch, [lost, None])
    ran = _installer(monkeypatch, "")
    monkeypatch.setattr("os.geteuid", lambda: 0 if root else 1000)
    check = setup.browser_check(tmp_path / "f.jpg")
    assert check.ok is root and len(ran) == installs
    assert root or "sudo" in check.message
    if not root:
        monkeypatch.setattr("shutil.which", lambda _: None)  # no apt: that command can't work
        _launches(monkeypatch, [lost])
        assert "sudo" not in setup.browser_check(tmp_path / "f.jpg").message


def test_setup_ffmpeg_that_cannot_write(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def fails(*_: Any) -> None:
        raise encode.FfmpegFailed("no encoder")

    monkeypatch.setattr(encode, "mp4", fails)
    check = setup.ffmpeg_check(tmp_path)
    assert not check.ok and "no encoder" in check.message


def _skill(capsys: pytest.CaptureFixture[str], *flags: str) -> str:
    assert main(["setup", "--skill", *flags]) == 0
    return capsys.readouterr().out


def test_setup_skill_goes_where_agents_look(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(setup, "checks", lambda: [])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    shared = tmp_path / ".agents/skills/reelspec"
    own = tmp_path / ".claude/skills/reelspec"
    assert "installed" in _skill(capsys)
    assert (shared / "SKILL.md").is_file() and (shared / "references/promo-guide.md").is_file()
    assert not own.exists()  # that agent is not on this computer
    own.parent.parent.mkdir()
    assert "up to date" in _skill(capsys) and (own / "SKILL.md").is_file()

    # an older copy of reelspec's own is replaced, with what it no longer has
    monkeypatch.setattr(skill_install, "LEFT_OUT", lambda *_: {"SKILL.md", "evals"})
    _skill(capsys)
    assert not (shared / "SKILL.md").exists()


def test_setup_skill_keeps_a_copy_changed_by_hand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(setup, "checks", lambda: [])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _skill(capsys)
    md = tmp_path / ".agents/skills/reelspec/SKILL.md"
    md.write_text("mine")
    assert "left as it is" in _skill(capsys) and md.read_text() == "mine"
    assert "installed" in _skill(capsys, "--force") and md.read_text() != "mine"
    assert [p.name for p in md.parent.parent.iterdir()] == ["reelspec"]  # nothing left behind


def test_setup_skill_leaves_a_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(setup, "checks", lambda: [])
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    (tmp_path / "work").mkdir()
    link = tmp_path / ".agents/skills/reelspec"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "work")
    assert "link" in _skill(capsys, "--force")
    assert link.is_symlink() and not any((tmp_path / "work").iterdir())


def test_setup_skill_survives_a_failed_swap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "SKILL.md").write_text("new")
    skill_install.install(source, tmp_path)
    copy = tmp_path / ".agents/skills/reelspec"
    (copy / "SKILL.md").write_text("mine")
    real = Path.rename

    def rename(self: Path, target: Path) -> Path:
        if self.name == "new":
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", rename)
    checks = _skill_checks(source, tmp_path, monkeypatch)
    assert not checks[0].ok and "in use" in checks[0].message
    assert (copy / "SKILL.md").read_text() == "mine"


def _skill_checks(source: Path, home: Path, monkeypatch: pytest.MonkeyPatch) -> list[setup.Check]:
    monkeypatch.setattr(Path, "home", lambda: home)
    return setup.skill_checks(source, force=True)


def test_setup_skill_tells_a_change_from_a_plain_copy(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "SKILL.md").write_text("one")
    copy = tmp_path / ".agents/skills/reelspec"
    copy.mkdir(parents=True)
    (copy / "SKILL.md").write_text("one")  # copied by some other tool
    assert "up to date" in skill_install.install(source, tmp_path)[0]
    (copy / ".DS_Store").write_text("")
    (source / "SKILL.md").write_text("two")
    assert "installed" in skill_install.install(source, tmp_path)[0]
    (copy / "extra").symlink_to(tmp_path)
    (source / "SKILL.md").write_text("three")
    assert "left as it is" in skill_install.install(source, tmp_path)[0]
    assert (copy / "SKILL.md").read_text() == "two"


def _pip(monkeypatch: pytest.MonkeyPatch, code: int, uv: str | None = None) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(command, code, "", "error: no network\n")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(shutil, "which", lambda name: uv if name == "uv" else None)
    monkeypatch.setattr(setup, "diagrams_ready", lambda: False)
    monkeypatch.setattr(sys, "version_info", (3, 13))
    return calls


def test_setup_installs_drawspec_beside_reelspec(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _pip(monkeypatch, 0)
    assert setup.diagrams_check().fixed
    assert calls == [[sys.executable, "-m", "pip", "install", "drawspec>=0.8.0"]]
    calls = _pip(monkeypatch, 0, uv="/bin/uv")
    assert setup.diagrams_check().fixed
    assert calls == [["/bin/uv", "pip", "install", "--python", sys.executable, "drawspec>=0.8.0"]]


def test_setup_goes_on_without_drawspec(monkeypatch: pytest.MonkeyPatch) -> None:
    _pip(monkeypatch, 1)
    check = setup.diagrams_check()
    assert check.ok and not check.fixed
    assert "Everything works but `diagram`" in check.message and "no network" in check.message
    monkeypatch.setattr(sys, "version_info", (3, 11))
    assert "Python 3.12" in setup.diagrams_check().message

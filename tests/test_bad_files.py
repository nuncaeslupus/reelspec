"""Files that are not UTF-8, a stuck ffmpeg, and the boards `reelspec example` prints."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import cli, encode
from reelspec.model import BoardError, parse
from reelspec.resolve import resolve
from reelspec.templates import TEMPLATES

LATIN = "caf\u00e9 </svg>".encode("latin-1")


@pytest.mark.parametrize("name", ["b.yaml", "b.json"])
def test_a_board_that_is_not_utf8_is_a_finding(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / name).write_bytes(b"\xff\xfe bad")
    with pytest.raises(BoardError) as caught:
        parse(tmp_path / name)
    (finding,) = caught.value.findings
    assert finding.code == "E-SCHEMA" and f"{name}: not UTF-8" in finding.message
    assert cli.main(["check", str(tmp_path / name)]) == 1
    assert "E-SCHEMA" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("scene", "at"),
    [
        ({"split": {"code": "x", "result": "f.svg"}}, "/split/result"),
        ({"split": {"code": "x", "result": "f.html"}}, "/split/result"),
        ({"split": {"code": "x", "result": "f.txt"}}, "/split/result"),
        ({"stack": {"items": [{"code": {"file": "f.py"}}]}}, "/stack/items/0/code/file"),
        ({"terminal": {"lines": "f.txt"}}, "/terminal/lines"),
        ({"board": {"data": "f.json"}}, "/board/data"),
    ],
)
def test_a_named_file_that_is_not_utf8_is_a_finding(
    scene: dict[str, Any], at: str, tmp_path: Path
) -> None:
    for ext in ("svg", "html", "txt", "py", "json"):
        (tmp_path / f"f.{ext}").write_bytes(LATIN)
    (finding,) = resolve({"version": 1, "title": "t", "scenes": [scene]}, tmp_path).findings
    assert (finding.code, finding.pointer) == ("E-ASSET", f"/scenes/0{at}")
    assert "not UTF-8" in finding.message


def test_strings_and_vars_files_that_are_not_utf8(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "i18n").mkdir()
    (tmp_path / "i18n" / "es.yaml").write_bytes(b"a: " + LATIN)
    raw = {
        "version": 1,
        "title": "t",
        "locales": ["es"],
        "scenes": [{"title": {"text": "{{t.a}}"}}],
    }
    assert any("i18n/es.yaml" in f.message for f in resolve(raw, tmp_path).findings)
    with pytest.raises(SystemExit):
        cli.main(["check", "b.yaml", "--vars", str(tmp_path / "i18n" / "es.yaml")])
    assert "cannot read" in capsys.readouterr().err


def test_a_stuck_ffmpeg_is_stopped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for i in range(10):
        (tmp_path / f"{i:05d}.jpg").touch()
    limits = []

    def stuck(args: list[str], timeout: float, **_: Any) -> None:
        limits.append(timeout)
        Path(args[-1]).touch()
        raise subprocess.TimeoutExpired(args, timeout)

    monkeypatch.setattr(encode, "ffmpeg", lambda: "ffmpeg")
    monkeypatch.setattr(subprocess, "run", stuck)
    for fmt in encode.FORMATS:
        with pytest.raises(encode.FfmpegFailed, match="did not finish in 320 s"):
            encode.encode(tmp_path, 15, 800, {fmt: tmp_path / f"o.{fmt}"})
        assert not (tmp_path / f"o.{fmt}").exists()
    assert limits == [320.0] * len(encode.FORMATS)


def test_every_example_passes_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """As printed; `shot` takes a file only, and its first line names the one to add."""
    for name in TEMPLATES:
        assert cli.main(["example", name]) == 0
        text = capsys.readouterr().out
        if name == "shot":
            assert text.startswith("# Put your own picture beside this file as shot.png first.")
            Image.new("RGB", (640, 400), "#2563eb").save(tmp_path / "shot.png")
        (tmp_path / f"{name}.yaml").write_text(text, encoding="utf-8")
        code = cli.main(["check", str(tmp_path / f"{name}.yaml")])
        assert code == 0, (name, capsys.readouterr().err)


def test_a_missing_picture_is_the_only_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    board = tmp_path / "b.yaml"
    board.write_text("version: 1\ntitle: t\nscenes: [{device: {screen: gone.png}}]\n")
    assert cli.main(["check", str(board)]) == 1
    err = capsys.readouterr().err
    assert "E-ASSET" in err and "E-RUNTIME" not in err

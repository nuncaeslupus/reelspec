"""`reelspec capture android|ios|desktop`: external tools with fixed argv (spec section 5, R11).

Each tool is a fake on PATH that logs its argv and writes a small PNG where the real tool
would, so the tests run on any OS (Windows capture is tested with fakes only).
"""

import io
import json
import os
import stat
import sys
from pathlib import Path

import imageio_ffmpeg
import pytest
from PIL import Image

from reelspec.capture import devices
from reelspec.cli import main

DUMP = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node resource-id="" bounds="[0,0][320,640]">
    <node resource-id="com.example:id/composer" bounds="[10,400][310,520]" />
    <node resource-id="com.example:id/send" bounds="[250,540][310,580]" />
    <node resource-id="com.example:id/send" bounds="[0,0][1,1]" />
  </node>
</hierarchy>
"""

FAKE = """#!{python}
import os, sys
from pathlib import Path
log = Path(os.environ["FAKE_LOG"])
with log.open("a") as f:
    f.write(repr([Path(sys.argv[0]).name, *sys.argv[1:]]) + "\\n")
png = Path(os.environ["FAKE_PNG"]).read_bytes()
args = sys.argv[1:]
{body}
"""

BODIES = {
    # adb exec-out screencap -p  -> PNG on stdout; shell rm -f F; shell uiautomator dump F;
    # exec-out cat F
    "adb": """
if args[:2] == ["exec-out", "screencap"]:
    sys.stdout.buffer.write(png)
elif "uiautomator" in args:
    if os.environ.get("FAKE_DUMP_ERROR"):
        print("ERROR: null root node returned by UiTestAutomationBridge.")
    else:
        print("UI hierchary dumped to: " + args[-1])
elif args[:2] == ["exec-out", "cat"]:
    sys.stdout.write(Path(os.environ["FAKE_DUMP"]).read_text())
""",
    # every other tool writes the PNG to its last argument
    "other": "Path(args[-1]).write_bytes(png)\n",
}


def _png(width: int = 320, height: int = 640) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (10, 20, 30)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def fakes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A bin folder on PATH holding only the fakes; returns the argv log."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("adb", "xcrun", "screencapture", "grim", "import", "ffmpeg"):
        script = bin_dir / name
        body = BODIES["adb" if name == "adb" else "other"]
        script.write_text(FAKE.format(python=sys.executable, body=body))
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
    (tmp_path / "in.png").write_bytes(_png())
    (tmp_path / "dump.xml").write_text(DUMP)
    log = tmp_path / "argv.log"
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("FAKE_PNG", str(tmp_path / "in.png"))
    monkeypatch.setenv("FAKE_DUMP", str(tmp_path / "dump.xml"))
    return log


def _calls(log: Path) -> list[list[str]]:
    import ast

    return [ast.literal_eval(line) for line in log.read_text().splitlines()]


def _shot(out: Path, name: str) -> dict[str, object]:
    image = Image.open(out / f"{name}.png")
    data: dict[str, object] = json.loads((out / f"{name}.boxes.json").read_text())
    assert data["size"] == list(image.size) == [320, 640]
    return data


CASES = [
    # (argv after `capture`, platform, expected tool, first argv words)
    (["android", "home"], "linux", "adb", ["adb", "exec-out", "screencap", "-p"]),
    (["ios", "home"], "darwin", "xcrun", ["xcrun", "simctl", "io", "booted", "screenshot"]),
    (["desktop", "home"], "darwin", "screencapture", ["screencapture", "-x"]),
    (["desktop", "home"], "linux", "grim", ["grim"]),
    (["desktop", "home"], "win32", "ffmpeg", ["ffmpeg", "-y", "-f", "gdigrab", "-i", "desktop"]),
]


def test_capture_tools_with_fakes(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing = []
    for argv, platform, tool, head in CASES:
        monkeypatch.setattr(devices, "platform", lambda p=platform: p)
        out = tmp_path / "out" / f"{argv[0]}-{platform}"
        fakes.unlink(missing_ok=True)
        code = main(["capture", *argv[:1], argv[1], "-o", str(out)])
        calls = _calls(fakes) if fakes.exists() else []
        if code != 0 or not calls or calls[0][: len(head)] != head:
            failing.append((argv, platform, code, calls))
            continue
        data = _shot(out, "home")
        if tool == "adb":
            assert data["boxes"] == {"composer": [10, 400, 300, 120], "send": [250, 540, 60, 40]}
            rm = calls.index(["adb", "shell", "rm", "-f", devices.DUMP])
            assert calls[rm + 1] == ["adb", "shell", "uiautomator", "dump", devices.DUMP]
        else:
            assert data["boxes"] == {}
            assert calls[0][-1] == str(out / "home.png")
    print(f"capture_tool_fakes_failing == {len(failing)}")
    assert failing == []


def test_linux_falls_back_to_import(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(devices, "platform", lambda: "linux")
    (Path(os.environ["PATH"]) / "grim").unlink()
    out = tmp_path / "shots"
    assert main(["capture", "desktop", "home", "-o", str(out)]) == 0
    assert _calls(fakes) == [["import", "-window", "root", str(out / "home.png")]]
    _shot(out, "home")


def test_windows_gdigrab_window_argv(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(devices, "platform", lambda: "win32")
    out = tmp_path / "shots"
    code = main(["capture", "desktop", "app", "--window", "My App; rm -rf /", "-o", str(out)])
    assert code == 0
    assert _calls(fakes) == [
        ["ffmpeg", "-y", "-f", "gdigrab", "-i", "title=My App; rm -rf /", "-frames:v", "1"]
        + [str(out / "app.png")]
    ]


def test_window_only_on_windows(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(devices, "platform", lambda: "linux")
    assert main(["capture", "desktop", "app", "--window", "X", "-o", str(tmp_path)]) == 2
    assert "--window" in capsys.readouterr().err
    assert not fakes.exists()


def _none() -> str:
    raise RuntimeError("no ffmpeg in the package")


@pytest.mark.parametrize(
    ("argv", "platform", "tool"),
    [
        (["android", "home"], "linux", "adb"),
        (["ios", "home"], "darwin", "xcrun"),
        (["desktop", "home"], "darwin", "screencapture"),
        (["desktop", "home"], "linux", "grim"),
        (["desktop", "home"], "win32", "ffmpeg"),
    ],
)
def test_missing_tool_exit_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    platform: str,
    tool: str,
) -> None:
    monkeypatch.setattr(devices, "platform", lambda: platform)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    monkeypatch.setattr(imageio_ffmpeg, "get_ffmpeg_exe", _none)
    assert main(["capture", *argv, "-o", str(tmp_path / "out")]) == 2
    err = capsys.readouterr().err
    assert tool in err and ("install" in err or "reelspec setup" in err)
    assert not (tmp_path / "out").exists()


def test_bad_shot_name_and_failed_tool(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(devices, "platform", lambda: "darwin")
    assert main(["capture", "ios", "../evil", "-o", str(tmp_path)]) == 2
    assert not fakes.exists()
    monkeypatch.setenv("FAKE_PNG", str(tmp_path / "missing.png"))  # the fake tool crashes
    assert main(["capture", "ios", "home", "-o", str(tmp_path / "o")]) == 2


def test_android_dump_null_root_exit_2(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`uiautomator dump` exits 0 on "ERROR: null root node"; a stale dump must not be read."""
    monkeypatch.setenv("FAKE_DUMP_ERROR", "1")
    assert main(["capture", "android", "home", "-o", str(tmp_path / "out")]) == 2
    assert not any(c[:2] == ["exec-out", "cat"] for c in (x[1:] for x in _calls(fakes)))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "head",
    [
        '<!DOCTYPE hierarchy [<!ENTITY x "boom">]>',
        "<!ENTITY x SYSTEM 'file:///etc/passwd'>",
    ],
)
def test_android_dump_with_doctype_or_entity_exit_2(
    fakes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, head: str
) -> None:
    with pytest.raises(devices.CaptureError, match="DOCTYPE"):
        devices.android_boxes(head + "<hierarchy/>")
    (tmp_path / "dump.xml").write_text(head + DUMP.split("?>", 1)[1])
    assert main(["capture", "android", "home", "-o", str(tmp_path / "out")]) == 2
    assert not (tmp_path / "out").exists()

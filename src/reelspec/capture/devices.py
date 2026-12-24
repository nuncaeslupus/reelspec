"""`reelspec capture android|ios|desktop NAME -o DIR`: external tools with fixed argv.

    android  adb exec-out screencap -p; boxes from `uiautomator dump`, keyed by resource-id
    ios      xcrun simctl io booted screenshot (no boxes)
    desktop  macOS screencapture; Linux grim, else ImageMagick import;
             Windows ffmpeg gdigrab (`--window TITLE` for one app window)

No shell: every tool runs from a fixed argv list, the user's text only ever one argument.
Each capture writes `<NAME>.png` and `<NAME>.boxes.json`, as `capture web` does.
"""

import json
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from reelspec import encode

TIMEOUT_S = 60
DUMP = "/sdcard/reelspec-window-dump.xml"
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
_BOUNDS = re.compile(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")
HINTS = {
    "adb": "install Android platform-tools (adb) and connect a device or emulator",
    "xcrun": "install Xcode and boot a Simulator (macOS only)",
    "screencapture": "screencapture ships with macOS; reinstall the command line tools",
    "grim": "install grim (Wayland) or ImageMagick (`import`, X11)",
}


class CaptureError(Exception):
    """A missing tool, a failed tool or a bad name (exit 2)."""


def _tool(*names: str) -> str:
    """The first of `names` on PATH, as a full path; else CaptureError with an install hint."""
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    raise CaptureError(f"{names[0]} not found on PATH; {HINTS[names[0]]}")


def _run(argv: list[str]) -> bytes:
    try:
        done = subprocess.run(argv, capture_output=True, timeout=TIMEOUT_S, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CaptureError(f"{Path(argv[0]).name}: {exc}") from exc
    if done.returncode != 0:
        err = done.stderr.decode(errors="replace").strip().splitlines()
        raise CaptureError(
            f"{Path(argv[0]).name} exited {done.returncode}: {err[-1] if err else ''}"
        )
    return done.stdout


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height from a PNG's IHDR chunk."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise CaptureError("the tool did not produce a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def android_boxes(xml: str) -> dict[str, list[int]]:
    """`uiautomator dump` nodes -> {id: [x, y, w, h]}, the id after `:id/`; first one wins."""
    if "<!DOCTYPE" in xml or "<!ENTITY" in xml:  # app-controlled text: no entity expansion
        raise CaptureError("uiautomator dump: DOCTYPE/ENTITY declarations are refused")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise CaptureError(f"uiautomator dump: {exc}") from exc
    boxes: dict[str, list[int]] = {}
    for node in root.iter("node"):
        rid = node.get("resource-id", "").rsplit(":id/", 1)[-1]
        found = _BOUNDS.fullmatch(node.get("bounds", ""))
        if rid and found and rid not in boxes:
            x1, y1, x2, y2 = (int(n) for n in found.groups())
            boxes[rid] = [x1, y1, x2 - x1, y2 - y1]
    return boxes


def platform() -> str:
    """The OS, as `sys.platform` names it (tests swap this, not `sys.platform` itself)."""
    return sys.platform


def _desktop_argv(png: Path, window: str | None) -> list[str]:
    os_name = platform()
    if os_name == "win32":
        source = f"title={window}" if window is not None else "desktop"
        try:
            exe = shutil.which("ffmpeg") or encode.ffmpeg()
        except encode.FfmpegMissing as exc:
            raise CaptureError(str(exc)) from exc
        return [exe, "-y", "-f", "gdigrab", "-i", source, "-frames:v", "1", str(png)]
    if window is not None:
        raise CaptureError("--window TITLE is supported on Windows only")
    if os_name == "darwin":
        return [_tool("screencapture"), "-x", str(png)]
    tool = _tool("grim", "import")
    return [tool, str(png)] if Path(tool).name == "grim" else [tool, "-window", "root", str(png)]


def capture(target: str, name: str, out: Path, window: str | None = None) -> Path:
    """Run the target's tool; write `<name>.png` and `<name>.boxes.json` in `out`."""
    if not _NAME.fullmatch(name):
        raise CaptureError(f"shot name must match {_NAME.pattern}")
    png = out / f"{name}.png"
    boxes: dict[str, list[int]] = {}
    if target == "android":
        adb = _tool("adb")
        data = _run([adb, "exec-out", "screencap", "-p"])
        size = png_size(data)
        _run([adb, "shell", "rm", "-f", DUMP])  # never read a stale dump
        said = _run([adb, "shell", "uiautomator", "dump", DUMP]).decode(errors="replace")
        if "dumped to" not in said:
            raise CaptureError(f"uiautomator dump failed: {said.strip()}")
        boxes = android_boxes(_run([adb, "exec-out", "cat", DUMP]).decode(errors="replace"))
        out.mkdir(parents=True, exist_ok=True)
        png.write_bytes(data)
    else:
        if target == "ios":
            argv = [_tool("xcrun"), "simctl", "io", "booted", "screenshot", str(png)]
        else:
            argv = _desktop_argv(png, window)
        out.mkdir(parents=True, exist_ok=True)
        _run(argv)
        try:
            size = png_size(png.read_bytes()[:24])
        except OSError as exc:
            raise CaptureError(f"{png}: not written ({exc})") from exc
    doc = {"size": list(size), "boxes": boxes}
    (out / f"{name}.boxes.json").write_text(json.dumps(doc, indent=2) + "\n")
    return png

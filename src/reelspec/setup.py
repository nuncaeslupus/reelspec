"""`reelspec setup`: get this computer ready to draw, and prove it with one frame.

Two things are needed besides Python packages, and an agent runs this verb so that its user
installs neither by hand:

- ffmpeg: the one on PATH, else the one that comes with reelspec (`encode.ffmpeg`).
- a browser: Playwright's Chromium, downloaded when absent. When the download fails, the
  Chrome or Edge already on the computer (`runtime.launch`).

A third, drawspec for the `diagram` element, is installed too when Python allows it; without it
setup says so and goes on.

Each check really does the job (a page drawn, a GIF and an MP4 written), so "ready" means a
render works. What cannot be fixed is said in plain words with one thing to do. Exit 0 when
ready, 1 when not. `--json` prints `{"ok", "checks": [{"name", "ok", "fixed", "message"}]}`.
`--skill` also copies the skill to where agents look for it (`skill_install`).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path

from PIL import Image
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from reelspec import encode, runtime, skill_install

BROWSER = "chromium-headless-shell"
DRAWSPEC = "drawspec>=0.8.0"  # `reelspec[drawspec]`
INSTALL_TIMEOUT_S = 1800  # about 100 MB, on a slow line
PAGE = "<body style='margin:0;background:#4CC9F0'>reelspec</body>"
FFMPEG_HOW = {
    "darwin": "`brew install ffmpeg`",
    "win32": "`winget install ffmpeg`",
    "linux": "`sudo apt install ffmpeg` (or this system's own package tool)",
}


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    message: str
    fixed: bool = False  # it was missing and this run got it


def _say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _playwright(*args: str) -> str:
    """Run Playwright's own installer; "" when it worked, else the line that says why not."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "playwright", *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=INSTALL_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return f"it took over {INSTALL_TIMEOUT_S // 60} minutes"
    if proc.returncode == 0:
        return ""
    lines = [ln.strip() for ln in (proc.stderr + proc.stdout).splitlines() if ln.strip()]
    return next((ln for ln in lines if "Error" in ln), lines[-1] if lines else "no reason given")


def _draw(out: Path, own: bool) -> None:
    """One drawn frame at `out`; BrowserMissing or PlaywrightError when it can't."""
    with sync_playwright() as pw:
        browser = runtime.launch(pw, own=own)
        try:
            page = browser.new_page(viewport={"width": 64, "height": 64})
            page.set_content(PAGE)
            page.screenshot(path=out, type="jpeg")
        finally:
            browser.close()


def _libraries_missing(exc: PlaywrightError) -> bool:
    text = str(exc)
    return "missing dependencies" in text or "shared librar" in text


def browser_check(frame: Path) -> Check:
    """Draw a frame at `frame`, getting the browser first when there is none."""
    fixed, why = False, ""
    try:
        try:
            _draw(frame, own=False)
        except runtime.BrowserMissing:
            _say("Downloading the browser that draws the frames (about 100 MB, only once)...")
            why = _playwright("install", BROWSER)
            fixed = not why
            _draw(frame, own=True)
    except runtime.BrowserMissing:
        return Check(
            "browser",
            False,
            f"The browser that draws the frames could not be downloaded: "
            f"{why or 'it is still not there after the download'}. Check the "
            "internet connection and run `reelspec setup` again, or install Google Chrome.",
        )
    except PlaywrightError as exc:
        if not _libraries_missing(exc):
            first = str(exc).strip().splitlines()[0]
            return Check("browser", False, f"The browser is installed but does not start: {first}")
        return _libraries(frame)
    if why:
        return Check("browser", True, "Using the Chrome or Edge already on this computer.")
    return Check("browser", True, "The browser that draws the frames works.", fixed)


def _libraries(frame: Path) -> Check:
    """Linux only: the browser is there, the system libraries it needs are not. They need the
    administrator, so they are installed only when this already runs as one."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        _say("Installing the system libraries the browser needs...")
        if not _playwright("install-deps", BROWSER):
            try:
                _draw(frame, own=True)
                return Check("browser", True, "The browser that draws the frames works.", True)
            except (runtime.BrowserMissing, PlaywrightError):
                pass
    missing = "The browser is installed, but Linux libraries it needs are missing. "
    if shutil.which("apt-get") is None:  # Playwright installs them with apt only
        how = "Install Chromium with this system's own package tool, which brings them"
    else:
        how = (
            f"They need the administrator password: run `sudo {sys.executable} -m playwright "
            f"install-deps {BROWSER}`"
        )
    return Check("browser", False, f"{missing}{how}, then run `reelspec setup` again.")


def ffmpeg_check(frames: Path) -> Check:
    """Write an MP4 and a GIF from the frame in `frames`."""
    try:
        exe = encode.ffmpeg()
        encode.mp4(frames, 10, frames / "t.mp4")
        encode.gif(frames, 10, 64, frames / "t.gif")
    except encode.FfmpegMissing:
        how = FFMPEG_HOW.get(sys.platform, FFMPEG_HOW["linux"])
        return Check(
            "ffmpeg",
            False,
            "ffmpeg, which writes the video files, does not come with reelspec for this kind of "
            f"computer. Install it with {how}, then run `reelspec setup` again.",
        )
    except (encode.FfmpegFailed, OSError) as exc:
        return Check("ffmpeg", False, f"ffmpeg is installed but cannot write a video: {exc}")
    own = exe == shutil.which("ffmpeg")
    whose = "already on this computer" if own else "that comes with reelspec"
    return Check("ffmpeg", True, f"ffmpeg works (the one {whose}).")


def diagrams_check() -> Check:
    """drawspec, which works out where a `diagram`'s pieces go: installed or brought up to
    date beside reelspec. Without it everything but diagrams works, so it is never a problem."""
    if diagrams_ready():
        return Check("diagrams", True, "Diagrams work.")
    without = "Everything works but `diagram`"
    if sys.version_info < (3, 12):
        return Check("diagrams", True, f"{without}, which needs Python 3.12 or later.")
    uv = shutil.which("uv")
    pip = [uv, "pip", "install", "--python"] if uv else []
    command = [*pip, sys.executable] if uv else [sys.executable, "-m", "pip", "install"]
    try:
        done = subprocess.run([*command, DRAWSPEC], capture_output=True, text=True, timeout=300)
        why = (
            "" if done.returncode == 0 else (done.stderr.strip().splitlines() or ["no reason"])[-1]
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        why = str(exc)
    if why:
        hint = f"To try again: pip install '{DRAWSPEC}'"
        message = f"{without}: drawspec could not be installed ({why}). {hint}"
        return Check("diagrams", True, message)
    return Check("diagrams", True, "Diagrams work: their helper, drawspec, is now installed.", True)


def diagrams_ready() -> bool:
    try:
        version = metadata.version("drawspec")
    except metadata.PackageNotFoundError:
        return False
    return tuple(int(p) for p in re.findall(r"\d+", version)[:2]) >= (0, 8)


def checks() -> list[Check]:
    with tempfile.TemporaryDirectory(prefix="reelspec-setup-") as tmp:
        frame = Path(tmp) / (encode.FRAME_PATTERN % 1)
        browser = browser_check(frame)
        if not frame.is_file():  # ffmpeg is still worth checking
            Image.new("RGB", (64, 64)).save(frame)
        return [browser, ffmpeg_check(Path(tmp)), diagrams_check()]


def skill_checks(skill: Path, force: bool) -> list[Check]:
    try:
        done = skill_install.install(skill, Path.home(), force)
    except OSError as exc:
        return [Check("skill", False, f"The skill could not be copied: {exc}")]
    return [Check("skill", True, message) for message in done]


def run(args: argparse.Namespace, skill: Path) -> int:
    found = checks()
    if args.skill:
        found += skill_checks(skill, args.force)
    ok = all(c.ok for c in found)
    if args.json:
        print(json.dumps({"ok": ok, "checks": [asdict(c) for c in found]}))
    else:
        for c in found:
            print(f"{'ok' if c.ok else 'PROBLEM'}: {c.message}")
        print("Ready to make videos." if ok else "Not ready yet: see the problem above.")
    return 0 if ok else 1

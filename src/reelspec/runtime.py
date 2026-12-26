"""Drive the runtime page (`runtime/index.html`) in Chromium through Playwright's sync API.

    with Session((1280, 720)) as page:
        timeline = page.load(board)      # a resolved board (see reelspec.resolve)
        page.seek(1.5)
        jpeg = page.screenshot()

The page loads nothing but its own runtime files: every other request (http, file, ws) is
aborted, and the browser finds no host and sends no UDP (`OFFLINE_ARGS`), so inlined HTML or
SVG cannot reach the network or the disk. Assets arrive as data. Script in them never runs, an
`onload=` included: once the runtime is there, only scripts this module adds may run (`_lock`).
Loaded plugins' JS (`plugins.SCRIPTS`) is added inline after the built-in scripts.
Chromium runs in its own sandbox wherever this computer lets it.
"""

import base64
import contextlib
import io
import json
import os
import re
import secrets
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, Self

from PIL import Image
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    Route,
    WebSocketRoute,
    sync_playwright,
)
from playwright.sync_api import Error as PlaywrightError

from reelspec import plugins
from reelspec.model import Finding

TIMEOUT_MS = 30_000
PNG_COLOUR_TYPE = 25  # its byte in a PNG file: 2 RGB, 6 RGBA
_PACKAGED = Path(__file__).parent / "runtime"
RUNTIME_DIR = _PACKAGED if _PACKAGED.is_dir() else Path(__file__).resolve().parents[2] / "runtime"
BROWSER_DIRS = (
    "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
    "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell.exe",
    "chromium-*/chrome-linux*/chrome",
)
CHANNELS = ("chrome", "msedge")  # browsers people already have, tried last


class PageError(Exception):
    """The runtime page threw; `finding` is the E-RUNTIME finding with the page's message."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.finding = Finding("", "E-RUNTIME", "error", message)


class BrowserMissing(OSError):
    """No Chromium to draw with; the message names the command that gets one."""

    def __init__(self) -> None:
        super().__init__(
            "the browser that draws the frames is not installed; run `reelspec setup` "
            "(or `uvx reelspec setup`)"
        )


def page_html() -> str:
    """index.html with its stylesheet and scripts inlined, for `set_content`."""
    html = (RUNTIME_DIR / "index.html").read_text(encoding="utf-8")
    html = re.sub(
        r'<link rel="stylesheet" href="([^"]+)">',
        lambda m: f"<style>\n{(RUNTIME_DIR / m.group(1)).read_text(encoding='utf-8')}</style>",
        html,
    )
    return re.sub(
        r'<script src="([^"]+)"></script>',
        lambda m: f"<script>\n{(RUNTIME_DIR / m.group(1)).read_text(encoding='utf-8')}</script>",
        html,
    )


def _browsers_home() -> Path:
    """Where Playwright keeps its browsers on this system."""
    if sys.platform == "darwin":
        return Path.home() / "Library/Caches/ms-playwright"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / (
            "ms-playwright"
        )
    return Path.home() / ".cache/ms-playwright"


def _installed_chromium() -> str | None:
    """The newest Chromium already on disk, for when Playwright expects another build."""
    if exe := os.environ.get("REELSPEC_CHROMIUM"):
        return exe
    root = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or _browsers_home())
    for pattern in BROWSER_DIRS:
        for base in (root, Path("/opt/pw-browsers")):
            found = sorted(base.glob(pattern)) if base.is_dir() else []
            if found:
                return str(found[-1])
    return None


# Partial raster redraws only the part of a tile that changed and keeps the rest from the frame
# before, so on some CPUs a pixel comes out a level apart depending on which frames a page drew
# earlier. Off, a frame's bytes depend on the frame alone (test_frames_parallel.py).
BROWSER_ARGS = ("--disable-partial-raster",)
# For the runtime page. WebRTC passes by `_guard`: no UDP without a proxy, and no host is found,
# one given as a number included, so nothing is left to connect to over TCP either.
OFFLINE_ARGS = (
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--host-resolver-rules=MAP * ~NOTFOUND",
    "--no-proxy-server",  # the system's would find hosts by itself
    # a film's frames need not wait for a screen's
    "--disable-frame-rate-limit",
    "--disable-gpu-vsync",
)
_sandbox = True  # until this computer refuses it: root, most containers, some Linux systems


def _start(pw: Playwright, **options: Any) -> Browser:
    """Launch with Chromium's sandbox, and without it only where it cannot start."""
    global _sandbox
    if _sandbox:
        try:
            return pw.chromium.launch(chromium_sandbox=True, **options)
        except PlaywrightError as exc:
            if "Executable doesn't exist" in str(exc) or "is not found at" in str(exc):
                raise
            refused = "sandbox" in str(exc).lower()  # else it failed for some passing reason
        browser = pw.chromium.launch(chromium_sandbox=False, **options)
        _sandbox = not refused
        return browser
    return pw.chromium.launch(chromium_sandbox=False, **options)


def launch(pw: Playwright, own: bool = True, args: Sequence[str] = ()) -> Browser:
    """Playwright's own Chromium, else another build of it on disk, else (with `own`) the
    Chrome or Edge this computer already has. `args` go beside `BROWSER_ARGS`."""
    args = [*BROWSER_ARGS, *args]
    try:
        return _start(pw, args=args)
    except PlaywrightError as exc:
        if "Executable doesn't exist" not in str(exc):
            raise
        exe = _installed_chromium()
        if exe is not None:
            return _start(pw, executable_path=exe, args=args)
        for channel in CHANNELS if own else ():
            with contextlib.suppress(PlaywrightError):
                return _start(pw, channel=channel, args=args)
        raise BrowserMissing from exc


RUNTIME_PREFIX = RUNTIME_DIR.resolve().as_uri() + "/"
ALLOWED = ("data:", "about:", RUNTIME_PREFIX)


def _guard(route: Route, own: str, leaves: bool = False) -> None:
    """Let through data:, about:, the runtime's own files and those under `own` (the session's
    clips); abort everything else, a navigation without leaving the page."""
    if leaves:
        route.abort("aborted")
    elif route.request.url.startswith((*ALLOWED, own)):
        route.continue_()
    else:
        route.abort("blockedbyclient")


def _no_socket(ws: WebSocketRoute) -> None:
    ws.close()


class Session:
    """One browser page holding the runtime; `inline=True` uses set_content instead of file://."""

    def __init__(
        self, size: tuple[int, int] = (1280, 720), *, inline: bool = False, scale: float = 1
    ) -> None:
        self.size = size
        self.scale = scale  # picture px per page px: the layout stays, the frames grow or shrink
        self.inline = inline
        self.errors: list[str] = []
        self.requests: list[str] = []  # URLs the page asked for beyond its own runtime files
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._scripts: list[str] = []  # those of plugins.SCRIPTS this page holds
        self._locked = False
        self._nonce = secrets.token_urlsafe(16)  # what a script needs to run in this page
        self._clips = tempfile.TemporaryDirectory(prefix="reelspec-clips-")
        self._held: set[str] = set()  # the clips (`_media` keys) this page holds

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Session is not open")
        return self._page

    @property
    def alive(self) -> bool:
        """Whether its browser still runs."""
        page, browser = self._page, self._browser
        if not page or not browser or not browser.is_connected():
            return False
        try:
            return bool(page.evaluate("true"))  # a page that crashed is not closed
        except PlaywrightError:
            return False

    @property
    def clips_held(self) -> int:
        """How many clips the page keeps in memory, of all the boards it drew."""
        return len(self._held)

    def open(self) -> None:
        try:
            self._open()
        except BaseException:  # a driver left running breaks the next session in this thread
            self.close()
            raise

    def _open(self) -> None:
        self._pw = sync_playwright().start()
        self._browser = launch(self._pw, args=OFFLINE_ARGS)
        width, height = self.size
        self._context = self._browser.new_context(
            viewport={"width": width, "height": height}, device_scale_factor=self.scale
        )
        own = Path(self._clips.name).resolve().as_uri() + "/"
        fine = (*ALLOWED, own)

        def guard(route: Route) -> None:  # once locked, a board's HTML may not load a new page
            _guard(route, own, self._locked and route.request.is_navigation_request())

        self._context.route("**/*", guard)
        self._context.on(
            "request", lambda r: None if r.url.startswith(fine) else self.requests.append(r.url)
        )
        self._context.route_web_socket(re.compile(r".*"), _no_socket)
        page = self._context.new_page()
        page.set_default_timeout(TIMEOUT_MS)
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        self._page = page
        self._navigate()

    def _navigate(self) -> None:
        self._locked = False
        if self.inline:
            self.page.set_content(page_html(), wait_until="load")
        else:
            self.page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
        self._scripts = []
        self._held = set()
        self._raise_page_errors()
        self._lock()

    def _lock(self) -> None:
        """From here on the page runs no script without this session's nonce."""
        self.page.evaluate(
            """(nonce) => {
              const meta = document.createElement('meta');
              meta.httpEquiv = 'Content-Security-Policy';
              meta.content = `script-src 'nonce-${nonce}'; object-src 'none'; base-uri 'none'`;
              document.head.append(meta);
            }""",
            self._nonce,
        )
        self._locked = True

    def _add_script(self, *, content: str = "", url: str = "") -> None:
        """Run a script in the page, its text or a file of this session's, to its end."""
        self.page.evaluate(
            """([nonce, content, url]) => new Promise((done, fail) => {
              const script = document.createElement('script');
              script.nonce = nonce;
              if (url) {
                script.onload = () => done();
                script.onerror = () => fail(new Error('script did not load'));
                script.src = url;
              } else {
                script.textContent = content;
              }
              document.head.append(script);
              if (!url) done();
            })""",
            [self._nonce, content, url],
        )

    def _plugin_scripts(self) -> None:
        """Add the plugin JS loaded since this page opened, after the built-ins; a page that
        holds JS of plugins no longer loaded (another project's) starts afresh."""
        if plugins.SCRIPTS[: len(self._scripts)] != self._scripts:
            self._navigate()
        for text in plugins.SCRIPTS[len(self._scripts) :]:
            self._add_script(content=text)
        self._scripts = list(plugins.SCRIPTS)
        self._raise_page_errors()

    def reset(self, size: tuple[int, int]) -> None:
        """A fresh runtime page at `size` in the same browser, for the next board."""
        self.size, self.errors, self.requests[:] = size, [], []
        self.page.set_viewport_size({"width": size[0], "height": size[1]})
        self._navigate()

    def close(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        finally:
            if self._pw is not None:
                self._pw.stop()
            self._pw = self._browser = self._context = self._page = None
            self._clips.cleanup()

    def _raise_page_errors(self) -> None:
        if self.errors:
            message, self.errors = "; ".join(self.errors), []
            raise PageError(message)

    def _call(self, script: str, arg: Any = None) -> Any:
        try:
            result = self.page.evaluate(script, arg)
        except PlaywrightError as exc:
            raise PageError(str(exc)) from exc
        self._raise_page_errors()
        return result

    def anims(self, board: dict[str, Any]) -> list[float]:
        """Each scene's animation seconds, from the templates' own timing."""
        self._plugin_scripts()
        light = {k: v for k, v in board.items() if k not in ("_media", "_fonts")}  # no timing there
        result: list[float] = self._call("b => reelspec.anims(b)", light)
        return result

    def load(self, board: dict[str, Any]) -> dict[str, Any]:
        """Build every scene; returns {scenes: [{id, start, dur, anim}], total}."""
        self._plugin_scripts()
        clips: dict[str, list[str]] = board.get("_media", {})
        self._add_clips(clips)
        call = """([b, keys]) => {
          const held = window.reelspecClips || {};
          return reelspec.load({ ...b, _media: Object.fromEntries(keys.map((k) => [k, held[k]])) });
        }"""
        light = {k: v for k, v in board.items() if k != "_media"}
        result: dict[str, Any] = self._call(call, [light, list(clips)])
        self._call("() => document.fonts.ready.then(() => true)")
        return result

    def _add_clips(self, clips: dict[str, list[str]]) -> None:
        """Give the page the frames of the clips it lacks. They go as a script the browser reads
        from disk: tens of MB take half a minute as an argument, and a second this way."""
        for key, frames in clips.items():
            if key in self._held:
                continue
            code = f"(window.reelspecClips ||= {{}})[{json.dumps(key)}] = {json.dumps(frames)};"
            try:
                if self.inline:  # a set_content page may not open files
                    self._add_script(content=code)
                else:
                    path = Path(self._clips.name) / f"{len(self._held)}.js"
                    path.write_text(code, encoding="utf-8")
                    self._add_script(url=path.resolve().as_uri())
                    path.unlink()
            except PlaywrightError as exc:
                raise PageError(str(exc)) from exc
            self._held.add(key)

    def reads(self) -> list[dict[str, Any]]:
        """Each loaded scene's reveal: [{end, words, lines}] (zeros under `pace: hold`)."""
        result: list[dict[str, Any]] = self._call("() => reelspec.reads()")
        return result

    def seek(self, t: float) -> None:
        self._call("t => reelspec.seek(t)", t)

    def picture(self) -> str:
        """A name for the picture on the page now: frames that share it are the same picture.
        Empty when the page can't tell."""
        result: str = self._call("plugged => reelspec.picture(plugged)", bool(plugins.SCRIPTS))
        return result

    def views(self, times: Sequence[float]) -> list[dict[str, Any]]:
        """What the frame at each of `times` depends on: {on: [{scene, at, ...}], clock}."""
        call = "([ts, plugged]) => { reelspec.plugged = plugged; return reelspec.views(ts); }"
        result: list[dict[str, Any]] = self._call(call, [list(times), bool(plugins.SCRIPTS)])
        return result

    @property
    def browser_version(self) -> str:
        return self._browser.version if self._browser else ""

    def boxes(self, t: float) -> list[dict[str, Any]]:
        """Element boxes at t in page px: [{scene, target, box, tip?}] (tip: a cursor's)."""
        result: list[dict[str, Any]] = self._call("t => reelspec.boxes(t)", t)
        return result

    def motion(self) -> list[dict[str, Any]]:
        """Each cursor and camera move: [{pointer, action, cursor, dur, px}] (on-screen travel)."""
        result: list[dict[str, Any]] = self._call("() => reelspec.motion()")
        return result

    def measure(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = self._call("() => reelspec.measure()")
        return result

    def film_start(self, patience: float = 30) -> None:
        """The loaded page goes into a canvas, for `film` alone, until `film_stop`. A paint that
        takes longer than `patience` s is a PageError."""
        # frames depend on no clock, so the runtime has none: it is lent this one
        late = "f => { const id = setTimeout(f, ms); return () => clearTimeout(id); }"
        self._call(f"ms => reelspec.shot.start({late})", patience * 1000)

    def film(self, times: Sequence[float], settings: tuple[list[int], str, int, int]) -> bytes:
        """The frames at `times` as H.264 (Annex B), the first a key frame; `settings`: film.py."""
        call = "([ts, how, plugged]) => reelspec.shot.film(ts, ...how, plugged)"
        coded: str = self._call(call, [list(times), list(settings), bool(plugins.SCRIPTS)])
        return base64.b64decode(coded)

    def film_stop(self) -> None:
        with contextlib.suppress(PlaywrightError):  # a page that crashed has nothing to undo
            self.page.evaluate("() => reelspec.shot.stop()")

    def screenshot(self, fmt: Literal["jpeg", "png"] = "jpeg", quality: int = 92) -> bytes:
        if fmt == "png":
            return self.page.screenshot(type="png")
        return self.page.screenshot(type="jpeg", quality=quality)

    def cutout(self) -> bytes:
        """The frame as a PNG without any background (page, glow, `bg`): transparent there."""
        clear = "on => document.documentElement.classList.toggle('no-bg', on)"
        self.page.evaluate(clear, True)
        try:
            png = self.page.screenshot(type="png", omit_background=True)
        finally:
            self.page.evaluate(clear, False)
        if png[PNG_COLOUR_TYPE] == 6:  # RGBA
            return png
        # Chromium drops the alpha of a wholly opaque frame, and ffmpeg gets the colours wrong
        # when a sequence changes from one form to the other
        out = io.BytesIO()
        with Image.open(io.BytesIO(png)) as im:
            im.convert("RGBA").save(out, "PNG", compress_level=1)
        return out.getvalue()

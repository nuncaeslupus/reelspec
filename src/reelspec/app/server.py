"""The app's server: it answers this computer only, and only the window it opened.

- It listens on 127.0.0.1, on a port the system picks.
- The window's address carries a new key after `#`, which browsers never send. The window keeps
  it and sends it in a header of its own with each request, which no other site can do: a browser
  asks first, and this server never says yes.
  On a computer that several people use at once, another of them could read it where the system
  lists the programs that run, for it is how the browser was opened.
- `Host` must be this address, so a name that points here (DNS rebinding) is refused.
- The video is drawn in `/frame`, which its headers close: no origin of its own, no network, and
  no script but the ones served in it.

    GET  /, /web/..., /frame          the program of the window; nothing of the user's
    GET  /api/events                  one JSON object a line, for as long as the window is open
    GET  /api/boards                  the storyboards of the folder
    GET  /api/asset/<id>              a long string of the last board (see `live`)
    POST /api/open {"path": ...}      show another storyboard of the folder
    POST /api/quit                    end the app
"""

import json
import queue
import re
import secrets
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from reelspec.app.live import Live, list_boards
from reelspec.runtime import page_html

WEB = Path(__file__).parent / "web"
TYPES = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".txt": "text/plain",
}
KEY = "X-Reelspec-Key"
MOST = 1_000_000  # bytes of a request
BEAT = 10.0  # seconds without an event before an empty line shows whether the window is there
Json = dict[str, Any]

WINDOW_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
    "img-src 'self' blob: data:; media-src blob:; connect-src 'self'; frame-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def frame_policy(nonce: str) -> str:
    return (
        f"sandbox allow-scripts; default-src 'none'; script-src 'nonce-{nonce}'; "
        "style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:; "
        "base-uri 'none'; form-action 'none'"
    )


class Refused(Exception):
    """A request that is not answered: its status and why."""

    def __init__(self, status: int, why: str) -> None:
        super().__init__(why)
        self.status = status


class App:
    """What the window can ask for, whatever carries the requests."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.board: Path | None = None
        self.live = Live(self.tell)
        self.quit = threading.Event()
        self._windows: list[queue.SimpleQueue[str]] = []
        self._last: dict[str, str] = {}  # by kind, for a window that opens later
        self._lock = threading.Lock()

    def tell(self, kind: str, data: Json) -> None:
        event = json.dumps({"kind": kind, **data}, allow_nan=False)  # a page can't read NaN
        with self._lock:
            if data.get("turn", self.live.turn) != self.live.turn:
                return  # about the storyboard shown before
            if kind == "board":
                self._last.pop("problem", None)
            self._last[kind] = event
            for window in self._windows:
                window.put(event)

    def join(self) -> "queue.SimpleQueue[str]":
        window: queue.SimpleQueue[str] = queue.SimpleQueue()
        with self._lock:
            for event in self._last.values():
                window.put(event)
            self._windows.append(window)
        return window

    def leave(self, window: "queue.SimpleQueue[str]") -> None:
        with self._lock:
            self._windows.remove(window)

    def inside(self, name: str) -> Path:
        """The file `name` of the folder, links followed; anything outside it is refused."""
        try:
            path = (self.root / name).resolve()
            path.is_file()
        except (OSError, ValueError) as exc:
            raise Refused(400, "not a file name") from exc
        if not path.is_relative_to(self.root):
            raise Refused(403, "outside the project folder")
        return path

    def open(self, name: str) -> Json:
        path = self.inside(name)
        if not path.is_file():
            raise Refused(404, f"there is no {name}")
        name = path.relative_to(self.root).as_posix()
        with self._lock:  # nothing about either storyboard may come between these
            self.board = path
            self.live.show(path)
            opened = json.dumps({"kind": "opened", "path": name})
            self._last = {"opened": opened}
            for window in self._windows:
                window.put(opened)
        return {}

    # --- requests -------------------------------------------------------------------------

    def get(self, name: str) -> Any:
        if name == "boards":
            now = self.board.relative_to(self.root).as_posix() if self.board else None
            return {"folder": self.root.name, "open": now, "boards": list_boards(self.root)}
        raise Refused(404, "no such request")

    def post(self, name: str, body: Json) -> Json:
        if name == "open":
            return self.open(_text(body, "path"))
        if name == "quit":
            self.quit.set()
            return {}
        raise Refused(404, "no such request")


def _text(body: Json, key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise Refused(400, f"{key} must be a text")
    return value


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, app: App, port: int = 0) -> None:
        self.app, self.key = app, secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_address[1]}"

    @property
    def url(self) -> str:
        return f"http://{self.host}/#{self.key}"


class Handler(BaseHTTPRequestHandler):
    server: Server
    server_version, sys_version = "reelspec", ""
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def do_GET(self) -> None:
        self._answer(self._get)

    def do_POST(self) -> None:
        self._answer(self._post)

    def _answer(self, work: Callable[[], None]) -> None:
        try:
            if self.headers.get_all("Host") != [self.server.host]:
                raise Refused(403, "wrong address")
            work()
        except Refused as exc:
            self.close_connection = True  # its body may be unread
            self._send(exc.status, json.dumps({"error": str(exc)}).encode(), "application/json")
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True  # the window went away

    def _allowed(self) -> None:
        key = self.headers.get(KEY, "")
        if not secrets.compare_digest(key.encode(), self.server.key.encode()):
            raise Refused(403, "wrong key")
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{self.server.host}":
            raise Refused(403, "wrong origin")

    def _get(self) -> None:
        path = self.path.partition("?")[0]
        if not path.startswith("/api/"):
            self._page(path)
            return
        self._allowed()
        name = path.removeprefix("/api/")
        if name == "events":
            self._events()
        elif name.startswith("asset/"):
            text = self.server.app.live.assets.get(name.removeprefix("asset/"))
            if text is None:
                raise Refused(404, "no such asset")
            self._send(200, text.encode("utf-8", "surrogatepass"), "text/plain; charset=utf-8")
        else:
            self._json(self.server.app.get(name))

    def _post(self) -> None:
        self._allowed()
        if not self.path.startswith("/api/"):
            raise Refused(404, "no such request")
        if self.headers.get_content_type() != "application/json":
            raise Refused(415, "send JSON")
        size = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"\d{1,9}", size) or int(size) > MOST:
            raise Refused(413, "too long")
        try:
            body = json.loads(self.rfile.read(int(size)))
        except (ValueError, RecursionError) as exc:
            raise Refused(400, "not JSON") from exc
        if not isinstance(body, dict):
            raise Refused(400, "send an object")
        self._json(self.server.app.post(self.path.removeprefix("/api/"), body))

    def _page(self, path: str) -> None:
        if path == "/frame":
            nonce = secrets.token_urlsafe(16)
            self._send(200, frame_html(nonce).encode(), "text/html", frame_policy(nonce))
            return
        name = "index.html" if path == "/" else path.removeprefix("/web/")
        file = WEB / name
        if not re.fullmatch(r"[\w-]+(/[\w-]+)?\.\w+", name) or not file.is_file():
            raise Refused(404, "no such page")
        self._send(200, file.read_bytes(), TYPES[file.suffix], WINDOW_POLICY)

    def _json(self, value: Any) -> None:
        self._send(200, json.dumps(value).encode(), "application/json")

    def _send(self, status: int, body: bytes, kind: str, policy: str = "") -> None:
        self.send_response(status)
        self._headers(kind, policy)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _headers(self, kind: str, policy: str) -> None:
        text = kind.startswith("text/") and "charset" not in kind
        self.send_header("Content-Type", kind + ("; charset=utf-8" if text else ""))
        self.send_header("Content-Security-Policy", policy or "default-src 'none'")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")

    def _events(self) -> None:
        app = self.server.app
        window = app.join()
        self.close_connection = True
        try:
            self.send_response(200)
            self._headers("application/x-ndjson", "")
            self.send_header("Connection", "close")
            self.end_headers()
            while not app.quit.is_set():
                try:
                    line = window.get(timeout=BEAT)
                except queue.Empty:
                    line = ""
                self.wfile.write(line.encode() + b"\n")
                self.wfile.flush()
        finally:
            app.leave(window)


def frame_html(nonce: str) -> str:
    """The renderer's own page, with `frame.js` to take orders from the window."""
    script = (WEB / "frame.js").read_text(encoding="utf-8")
    html = page_html().replace("</body>", f"<script>\n{script}</script></body>")
    return html.replace("<script>", f'<script nonce="{nonce}">')


def serve(app: App, server: Server, ready: Callable[[], object] = lambda: None) -> None:
    """Answer until the window, or Ctrl+C, ends it; `ready` is called once it answers."""
    app.live.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        ready()
        while not app.quit.wait(0.5):
            pass
        time.sleep(0.2)  # the answer to `quit` goes out
    except KeyboardInterrupt:
        app.quit.set()
    finally:
        server.shutdown()
        app.live.stop()
        app.live.join(timeout=10)
        server.server_close()

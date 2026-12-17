"""Fonts: `google:` (downloaded once, cached, pinned in `reelspec.fonts.lock`), `system:`,
local files and bare families; `--offline`; `E-FONT`; `W-FONT-UNEMBEDDED` as `info`.

A local fixture server stands in for the Google Fonts CSS2 API and its font files, so no test
touches the network. `render_page_network_requests` is the number of requests the page
makes while a board with a `google:` font renders.
"""

import contextlib
import io
import json
import shutil
import threading
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import render
from reelspec.cli import main
from reelspec.fonts import LOCK_NAME
from reelspec.resolve import load_board

FONT = Path(__file__).parent / "fixtures" / "fonts" / "source-serif-4-roman.woff2"


@dataclass
class FontServer:
    """Serves `/css2` (one @font-face per weight) and `/files/<name>` (the font bytes)."""

    base: str = ""
    font: bytes = field(default_factory=FONT.read_bytes)
    hits: Counter[str] = field(default_factory=Counter)

    def css(self, query: str) -> str:
        weights = query.split("wght@")[1].split("&")[0].split("%3B") if "wght@" in query else []
        faces = [
            "/* latin */\n@font-face {\n  font-family: 'Fixture Serif';\n  font-style: normal;\n"
            f"  font-weight: {w};\n  src: url({self.base}/files/serif-{w}.woff2) format('woff2');\n"
            "  unicode-range: U+0000-00FF, U+0131;\n}\n"
            for w in weights or ["400"]
        ]
        return "".join(faces)


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[FontServer]:
    state = FontServer()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            path, _, query = self.path.partition("?")
            state.hits[path] += 1
            if path == "/css2":
                body, kind = state.css(query).encode(), "text/css"
            elif path.startswith("/files/"):
                body, kind = state.font, "font/woff2"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    state.base = f"http://127.0.0.1:{httpd.server_address[1]}"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("REELSPEC_GOOGLE_FONTS_URL", f"{state.base}/css2")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    yield state
    httpd.shutdown()


def _write(tmp_path: Path, fonts: dict[str, str]) -> Path:
    board = {
        "version": 1,
        "title": "fonts",
        "theme": {"fonts": fonts},
        "scenes": [{"title": {"text": "Hello"}, "dur": 2}],
    }
    path = tmp_path / "board" / "board.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(board))
    return path


def _codes(findings: list[Any]) -> list[tuple[str, str, str]]:
    return [(f.code, f.severity, f.pointer) for f in findings]


def render_page_network_requests(board: Path) -> int:
    out = render.render(board, board.with_suffix(""), ["mp4"])
    assert out.outputs, out.findings
    return out.page_requests


def test_google_font_cached_and_embedded(server: FontServer, tmp_path: Path) -> None:
    board = _write(tmp_path, {"heading": "google:Fixture Serif:400,700"})
    assert render_page_network_requests(board) == 0
    hits = dict(server.hits)
    assert hits == {"/css2": 1, "/files/serif-400.woff2": 1, "/files/serif-700.woff2": 1}
    lock = json.loads((board.parent / LOCK_NAME).read_text())
    faces = lock["google:Fixture Serif:400,700"]
    assert [f["weight"] for f in faces] == ["400", "700"]
    assert all(len(f["sha256"]) == 64 for f in faces)

    assert render_page_network_requests(board) == 0
    assert dict(server.hits) == hits  # second render: lock + cache, no download

    res = load_board(board)
    assert res.ok, res.findings
    family = res.board["theme"]["fonts"]["heading"]
    embedded = [f for f in res.board["_fonts"] if f["family"] == family]
    assert [f["weight"] for f in embedded] == ["400", "700"]
    assert all(f["src"].startswith("data:font/woff2;base64,") for f in embedded)


def test_font_lock_hash_mismatch_reports_e_font(server: FontServer, tmp_path: Path) -> None:
    board = _write(tmp_path, {"body": "google:Fixture Serif"})
    assert load_board(board).ok
    shutil.rmtree(tmp_path / "cache")
    server.font = server.font + b"\0"  # the server now sends another file
    res = load_board(board)
    assert _codes(res.findings) == [("E-FONT", "error", "/theme/fonts/body")]
    assert "sha256" in res.findings[0].message
    assert load_board(board, font_mode="update").ok  # --update-fonts re-pins
    assert load_board(board).ok


def test_offline_missing_font_reports_e_font(server: FontServer, tmp_path: Path) -> None:
    board = _write(tmp_path, {"heading": "google:Fixture Serif"})
    res = load_board(board, font_mode="offline")
    assert _codes(res.findings) == [("E-FONT", "error", "/theme/fonts/heading")]
    assert not server.hits
    assert load_board(board).ok  # online: downloaded into the cache
    (board.parent / LOCK_NAME).unlink()
    assert load_board(board, font_mode="offline").ok  # offline: the cache alone serves it
    assert sum(server.hits.values()) == 2


def test_unknown_system_font_reports_e_font(tmp_path: Path) -> None:
    board = _write(tmp_path, {"ui": "system:No Such Family Zz"})
    res = load_board(board)
    assert _codes(res.findings) == [("E-FONT", "error", "/theme/fonts/ui")]


@pytest.mark.skipif(shutil.which("fc-match") is None, reason="needs fontconfig")
def test_system_font_embedded(tmp_path: Path) -> None:
    board = _write(tmp_path, {"ui": "system:DejaVu Sans"})
    res = load_board(board)
    assert res.ok, res.findings
    [face] = res.board["_fonts"]
    assert face["family"] == res.board["theme"]["fonts"]["ui"]
    assert face["src"].startswith("data:font/")


def _check_json(board: Path, *flags: str) -> dict[str, Any]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(["check", str(board), "--json", *flags])
    assert code == 0
    result: dict[str, Any] = json.loads(buf.getvalue())
    return result


def test_bare_family_is_info_shown_only_with_flag(tmp_path: Path) -> None:
    board = _write(tmp_path, {"heading": "Inter"})
    assert _check_json(board) == {"ok": True, "findings": []}
    shown = _check_json(board, "--info")
    assert shown["ok"] is True
    assert [(f["code"], f["severity"], f["pointer"]) for f in shown["findings"]] == [
        ("W-FONT-UNEMBEDDED", "info", "/theme/fonts/heading")
    ]


@pytest.mark.parametrize(
    "poison",
    [
        {"weight": "400;}body{display:none"},  # CSS injection through a descriptor
        {"sha256": "../../escape"},  # not 64 hex: never a cache path
        {"sha256": None},  # no sha256: would be fetched but never pinned
        {"url": "https://evil.example/f.woff2"},  # a host other than the font host
    ],
)
def test_poisoned_lock_reports_e_font(
    server: FontServer, tmp_path: Path, poison: dict[str, Any]
) -> None:
    board = _write(tmp_path, {"body": "google:Fixture Serif"})
    assert load_board(board).ok
    lock_path = board.parent / LOCK_NAME
    lock = json.loads(lock_path.read_text())
    face = lock["google:Fixture Serif"][0]
    face.update(poison)
    if face["sha256"] is None:
        del face["sha256"]
    lock_path.write_text(json.dumps(lock))
    hits = sum(server.hits.values())
    res = load_board(board)
    assert _codes(res.findings) == [("E-FONT", "error", "/theme/fonts/body")]
    assert sum(server.hits.values()) == hits  # nothing fetched for a bad record


def test_font_index_is_validated(server: FontServer, tmp_path: Path) -> None:
    board = _write(tmp_path, {"body": "google:Fixture Serif"})
    assert load_board(board).ok
    (board.parent / LOCK_NAME).unlink()
    [index] = (tmp_path / "cache" / "reelspec" / "fonts").glob("*.json")
    recs = json.loads(index.read_text())
    recs[0]["style"] = "normal}*{color:red"
    index.write_text(json.dumps(recs))
    res = load_board(board)
    assert _codes(res.findings) == [("E-FONT", "error", "/theme/fonts/body")]


def test_fallback_keeps_pins_for_other_text(
    server: FontServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from reelspec import fonts

    two = "".join(
        f"@font-face {{\n  font-family: 'Fixture Serif';\n  font-style: normal;\n"
        f"  font-weight: 400;\n  src: url({server.base}/files/{n}.woff2) format('woff2');\n"
        f"  unicode-range: {r};\n}}\n"
        for n, r in (("latin", "U+0000-00FF"), ("greek", "U+0370-03FF"))
    )
    monkeypatch.setattr(server, "css", lambda query: two)
    fonts.fallback("Fixture Serif", {ord("a")}, tmp_path, "online")
    fonts.fallback("Fixture Serif", {ord("α")}, tmp_path, "online")
    pinned = json.loads((tmp_path / LOCK_NAME).read_text())["fallback:Fixture Serif"]
    assert {f["url"].rsplit("/", 1)[1] for f in pinned} == {"latin.woff2", "greek.woff2"}
    assert all(len(f["sha256"]) == 64 for f in pinned)

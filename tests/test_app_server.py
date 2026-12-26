"""The app's server answers only the window it opened."""

import http.client
import json
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec.app import live, server

BOARD = "version: 1\ntitle: One\nscenes:\n  - title: {text: Hello}\n"


@pytest.fixture
def served(tmp_path: Path) -> Iterator[server.Server]:
    (tmp_path / "one.yaml").write_text(BOARD)
    (tmp_path / "secret.txt").write_text("no")
    app = server.App(tmp_path)
    web = server.Server(app)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield web
    app.quit.set()
    web.shutdown()
    web.server_close()


def ask(
    web: server.Server, path: str, body: Any = None, **headers: str | None
) -> tuple[int, dict[str, str], bytes]:
    """The answer to a right request, but for what `headers` changes (None: left out)."""
    sent: dict[str, str | None] = {server.KEY: web.key, "Host": web.host}
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        sent["Content-Type"] = "application/json"
        sent["Content-Length"] = str(len(data))
    sent |= {k.replace("_", "-"): v for k, v in headers.items()}
    link = http.client.HTTPConnection(web.host, timeout=10)
    link.putrequest("POST" if data is not None else "GET", path, skip_host=True)
    for name, value in sent.items():
        if value is not None:
            link.putheader(name, value)
    link.endheaders(data)
    reply = link.getresponse()
    out = reply.status, dict(reply.getheaders()), reply.read()
    link.close()
    return out


def test_an_example_is_a_new_file_that_can_be_drawn(tmp_path: Path) -> None:
    from reelspec import model

    (tmp_path / "my-video.yaml").write_text("mine")
    app = server.App(tmp_path)
    app.post("example", {})
    assert app.board == (tmp_path / "my-video-2.yaml").resolve()
    assert (tmp_path / "my-video.yaml").read_text() == "mine"
    assert model.validate(model.parse(app.board)) == []


def test_requests_with_everything_right_are_answered(served: server.Server) -> None:
    status, _, body = ask(served, "/api/boards")
    assert status == 200
    assert [b["path"] for b in json.loads(body)["boards"]] == ["one.yaml"]
    assert ask(served, "/api/open", {"path": "one.yaml"})[0] == 200
    assert json.loads(ask(served, "/api/boards")[2])["open"] == "one.yaml"


@pytest.mark.parametrize("name", ["boards", "events", "asset/x"])
@pytest.mark.parametrize(
    "wrong",
    [
        {server.KEY: None},
        {server.KEY: "guess"},
        {server.KEY: "é"},
        {"Host": "evil.example"},
        {"Host": "localhost"},
        {"Host": None},
        {"Origin": "http://evil.example"},
        {"Origin": "null"},
    ],
)
def test_reading_without_the_key_or_from_elsewhere_is_refused(
    served: server.Server, name: str, wrong: dict[str, str | None]
) -> None:
    wrong = {k: v.encode().decode("latin-1") if v else v for k, v in wrong.items()}
    status, _, body = ask(served, f"/api/{name}", **wrong)
    assert status == 403
    assert b"one.yaml" not in body


@pytest.mark.parametrize(
    ("changed", "status"),
    [
        ({server.KEY: None}, 403),
        ({"Origin": "http://evil.example"}, 403),
        ({"Host": "evil.example"}, 403),
        ({"Content-Type": "text/plain"}, 415),
        ({"Content-Length": "9999999"}, 413),
        ({"Content-Length": "-1"}, 413),
        ({"Content-Length": None}, 413),
    ],
)
def test_changing_things_with_a_wrong_request_does_nothing(
    served: server.Server, changed: dict[str, str | None], status: int
) -> None:
    assert ask(served, "/api/quit", {}, **changed)[0] == status
    assert not served.app.quit.is_set()


@pytest.mark.parametrize("body", [b"{", b"[]", b"[" * 100_000, {"path": 3}, {}])
def test_a_body_that_is_no_request_is_refused(served: server.Server, body: Any) -> None:
    assert ask(served, "/api/open", body)[0] == 400


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("../x.yaml", 403),
        ("/etc/passwd", 403),
        ("no.yaml", 404),
        ("a\0b", 400),
        ("out.yaml", 403),
        ("a" * 5000, 400),
    ],
)
def test_only_storyboards_of_the_folder_open(
    served: server.Server, tmp_path: Path, path: str, status: int
) -> None:
    (tmp_path / "out.yaml").symlink_to("/etc/passwd")
    assert ask(served, "/api/open", {"path": path})[0] == status
    assert served.app.board is None


@pytest.mark.parametrize(
    "path",
    [
        "/web/../server.py",
        "/web/%2e%2e/server.py",
        "/../live.py",
        "/server.py",
        "/web/fonts/../../live.py",
        "/secret.txt",
        "/web/secret.txt",
        "/api",
        "/web/",
    ],
)
def test_pages_are_only_those_of_the_window(served: server.Server, path: str) -> None:
    assert ask(served, path)[0] == 404


def test_pages_need_no_key_and_carry_their_limits(served: server.Server) -> None:
    status, headers, body = ask(served, "/", **{server.KEY: None})
    assert status == 200
    assert served.key.encode() not in body
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert "Access-Control-Allow-Origin" not in headers
    first = ask(served, "/frame", **{server.KEY: None})
    policy = first[1]["Content-Security-Policy"]
    assert policy.startswith("sandbox allow-scripts; default-src 'none'")
    assert "connect-src" not in policy
    assert "'self'" not in policy
    assert ask(served, "/frame")[1]["Content-Security-Policy"] != policy  # a nonce for each


def test_every_file_of_the_window_is_served(served: server.Server) -> None:
    for path in server.WEB.rglob("*"):
        if path.is_file():
            name = path.relative_to(server.WEB).as_posix()
            status, headers, body = ask(served, f"/web/{name}")
            assert (status, body) == (200, path.read_bytes()), name
            assert headers["X-Content-Type-Options"] == "nosniff"


def test_a_window_that_opens_late_hears_the_last_state(tmp_path: Path) -> None:
    app = server.App(tmp_path)
    app.tell("board", {"n": 1})
    app.tell("problem", {"n": 2})
    window = app.join()
    assert [json.loads(window.get_nowait())["kind"] for _ in range(2)] == ["board", "problem"]
    app.tell("board", {"n": 3})  # the problem is solved
    late = app.join()
    assert json.loads(late.get_nowait()) == {"kind": "board", "n": 3}
    assert late.empty()


def test_news_of_the_storyboard_before_is_dropped(tmp_path: Path) -> None:
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text(BOARD)
    app = server.App(tmp_path)
    app.open("a.yaml")
    old = app.live.turn
    app.tell("board", {"turn": old})
    app.open("b.yaml")
    app.tell("board", {"turn": old})
    app.tell("problem", {"turn": app.live.turn})
    window = app.join()
    assert [json.loads(window.get_nowait())["kind"] for _ in range(2)] == ["opened", "problem"]
    assert window.empty()


def test_boards_are_found_the_newest_first_and_nothing_else(tmp_path: Path) -> None:
    import os

    (tmp_path / "sub").mkdir()
    for i, name in enumerate(["a.yaml", "sub/b.yml", "c.json"]):
        text = json.dumps({"version": 1, "scenes": []}) if name.endswith("json") else BOARD
        (tmp_path / name).write_text(text)
        os.utime(tmp_path / name, (i, i))
    (tmp_path / "flow.yaml").write_text("{version: 1, scenes: [{title: {text: a}}]}\n")
    (tmp_path / "first.yaml").write_text("scenes: []\nversion: 1\n")
    for i, name in enumerate(["first.yaml", "flow.yaml"]):
        os.utime(tmp_path / name, (i + 3, i + 3))
    (tmp_path / "ci.yaml").write_text("on: push\njobs: {}\n")
    (tmp_path / "package.json").write_text('{"name": "x"}')
    (tmp_path / "bad.json").write_text("[" * 100_000)
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden/d.yaml").write_text(BOARD)
    found = [b["path"] for b in live.list_boards(tmp_path)]
    assert found == ["flow.yaml", "first.yaml", "c.json", "sub/b.yml", "a.yaml"]

"""Undo brings back the exact file, whoever changed it."""

import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from reelspec.app import history, server
from reelspec.app.live import version_of

START = b"# mine\r\nversion: 1  # one\r\ntitle: 'Old'\r\nscenes:\r\n  - title: {text: Hi}\r\n"


@pytest.fixture
def app(tmp_path: Path) -> Iterator[tuple[server.App, Path]]:
    path = tmp_path / "one.yaml"
    path.write_bytes(START)
    app = server.App(tmp_path)  # its `live` never starts: no browser is needed
    app.open("one.yaml")
    yield app, path


def change(app: server.App, path: Path, at: str, value: object, what: str = "x") -> bytes:
    version = version_of(path.read_bytes().decode())
    assert app.edit(version, [(at, value)], what, at)["version"] == version_of(
        path.read_bytes().decode()
    )
    return path.read_bytes()


def test_undo_restores_exact_file(app: tuple[server.App, Path]) -> None:
    window, path = app
    states = [START]
    states.append(change(window, path, "/title", "New"))
    path.write_bytes(states[-1].replace(b"Hi", b"Hey"))  # another program
    states.append(path.read_bytes())
    states.append(change(window, path, "/scenes/0/dur", 3))
    assert len(set(states)) == 4
    for want in reversed(states[:-1]):
        window.move(-1)
        assert path.read_bytes() == want
    with pytest.raises(server.Refused):
        window.move(-1)
    for want in states[1:]:
        window.move(1)
        assert path.read_bytes() == want
    window.move(to=1)
    assert path.read_bytes() == states[1]


def test_what_another_program_wrote_is_not_lost_by_undo(app: tuple[server.App, Path]) -> None:
    window, path = app
    change(window, path, "/title", "New")
    path.write_bytes(b"title: theirs\n")
    window.move(-1)
    assert b"New" in path.read_bytes()
    window.move(1)
    assert path.read_bytes() == b"title: theirs\n"


def test_a_change_after_an_undo_starts_from_there(app: tuple[server.App, Path]) -> None:
    window, path = app
    change(window, path, "/title", "A")
    window.move(-1)
    change(window, path, "/title", "B")
    assert window.history is not None
    assert not window.history.told()["redo"]
    window.move(-1)
    assert path.read_bytes() == START


def test_one_control_moved_for_a_while_is_one_step(app: tuple[server.App, Path]) -> None:
    window, path = app
    for i in range(5):
        change(window, path, "/scenes/0/dur", i + 1)
    change(window, path, "/title", "B")
    window.move(-1)
    window.move(-1)
    assert path.read_bytes() == START


def test_history_lasts_and_forgets_the_oldest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(history, "KEEP", 5)
    path = tmp_path / "a.json"
    past = history.History(tmp_path, path)
    for i in range(9):
        past.note(f"{i}".encode(), "hand")
    again = history.History(tmp_path, path)
    assert (len(again.steps), again.now, again.text()) == (5, 4, b"8")
    assert len(list(again.folder.glob("*.json"))) == 6  # and `steps.json`
    assert (tmp_path / ".reelspec/history/.gitignore").read_text() == "*\n"
    (again.folder / "steps.json").write_text('{"now": 99, "steps": [{}]}')
    assert history.History(tmp_path, path).steps == []


def test_an_edit_of_an_older_version_is_refused(app: tuple[server.App, Path]) -> None:
    window, path = app
    old = version_of(START.decode())
    path.write_bytes(START + b"# more\r\n")
    with pytest.raises(server.Refused) as refused:
        window.edit(old, [("/title", "New")])
    assert refused.value.status == 409
    assert path.read_bytes() == START + b"# more\r\n"


def test_edits_from_many_threads_lose_nothing(app: tuple[server.App, Path]) -> None:
    window, path = app
    done = []

    def add(i: int) -> None:
        while True:
            try:
                window.edit(version_of(path.read_bytes().decode()), [(f"/vars{i}", i)], "", str(i))
            except server.Refused:
                continue
            done.append(i)
            return

    threads = [threading.Thread(target=add, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(done) == list(range(6))
    assert all(f"vars{i}: {i}".encode() in path.read_bytes() for i in range(6))


def test_a_link_and_the_rights_of_the_file_stay(tmp_path: Path) -> None:
    path = tmp_path / "a.yaml"
    path.write_bytes(b"a")
    path.chmod(0o640)
    history.write(path, b"b")
    assert (path.read_bytes(), path.stat().st_mode & 0o777) == (b"b", 0o640)
    assert [p.name for p in tmp_path.iterdir()] == ["a.yaml"]

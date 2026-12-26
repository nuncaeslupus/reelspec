"""The video file: the same as `reelspec render`, whole or not there at all."""

import hashlib
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page
from test_app_live import wait, window  # noqa: F401

from reelspec import render
from reelspec.app import export, server

LONG = """\
version: 1
title: One
scenes:
  - dur: 20
    canvas:
      size: [320, 180]
      elements:
        - {id: a, type: text, text: Hi, at: [20, 40], size: 60}
      timeline:
        - {at: 0, target: a, action: move, to: [160, 40], dur: 20}
"""
SHORT = LONG.replace("dur: 20\n", "dur: 1\n").replace("dur: 20}", "dur: 1}")


class Heard:
    def __init__(self) -> None:
        self.news: list[dict[str, Any]] = []
        self._more = threading.Condition()

    def __call__(self, data: dict[str, Any]) -> None:
        with self._more:
            self.news.append(data)
            self._more.notify_all()

    def until(self, want: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:
        with self._more:
            assert self._more.wait_for(lambda: any(map(want, self.news)), 90), self.news[-3:]
            return next(filter(want, self.news))


@pytest.fixture
def made(tmp_path: Path) -> Iterator[tuple[export.Export, Heard, Path]]:
    heard = Heard()
    one = export.Export(heard)
    yield one, heard, tmp_path
    one.cancel()


def ended(data: dict[str, Any]) -> bool:
    return bool(data["state"] != "working")


def test_export_equals_render_command(made: tuple[export.Export, Heard, Path]) -> None:
    one, heard, folder = made
    board = folder / "one.yaml"
    board.write_text(SHORT)
    assert one.start(folder, board, "mov", force=True)
    last = heard.until(ended)
    assert (last["state"], last["file"]) == ("done", "one.mov")
    parts = [n["part"] for n in heard.news if n["state"] == "working"]
    assert parts == sorted(parts) and 0 < parts[-1] <= 1 and len(parts) > 5
    by_hand = render.render(board, folder / "by-hand", ["mov"], force=True, fresh=True)
    ours, theirs = folder / "exports" / "one.mov", by_hand.outputs["mov"]
    assert pictures(ours) == pictures(theirs)
    assert not (folder / ".reelspec" / "export" / str(os.getpid())).exists()


def pictures(video: Path) -> str:
    from reelspec import encode

    raw = subprocess.run(
        [encode.ffmpeg(), "-v", "error", "-i", str(video), "-f", "framemd5", "-"],
        capture_output=True,
        check=True,
    ).stdout
    assert raw.count(b"\n") > 20
    return hashlib.sha256(raw).hexdigest()


def running(text: str) -> list[str]:
    found = []
    for one in Path("/proc").glob("[0-9]*/environ"):
        try:
            if text.encode() in one.read_bytes():
                found.append((one.parent / "cmdline").read_text().replace("\0", " ")[:200])
        except OSError:
            continue
    return found


def test_cancel_leaves_no_file(made: tuple[export.Export, Heard, Path]) -> None:
    one, heard, folder = made
    board = folder / "one.yaml"
    board.write_text(LONG)
    (folder / "exports").mkdir()
    (folder / "exports" / "one.mp4").write_bytes(b"the last good one")
    assert one.start(folder, board, "mp4", force=True)
    assert not one.start(folder, board, "gif")  # one at a time
    heard.until(lambda n: n.get("part", 0) > 0.1)
    if sys.platform == "linux":
        assert running(str(folder / ".reelspec"))
    one.cancel()
    assert heard.news[-1] == {"format": "mp4", "board": "one.yaml", "state": "cancelled"}
    assert (folder / "exports" / "one.mp4").read_bytes() == b"the last good one"
    half_made = [p for p in folder.rglob("*") if p.is_file() and p.name != "one.yaml"]
    half_made = [p for p in half_made if p.name not in ("one.mp4", ".gitignore")]
    half_made = [p for p in half_made if p.name != "reelspec.fonts.lock"]
    print(f"half_made_files_after_cancel == {len(half_made)}")
    assert half_made == []
    if sys.platform == "linux":  # nor a browser that nobody will close
        late = time.monotonic() + 10
        while running(str(folder / ".reelspec")) and time.monotonic() < late:
            time.sleep(0.1)
        assert running(str(folder / ".reelspec")) == []


def test_what_the_checks_find_stops_it_until_it_is_forced(
    made: tuple[export.Export, Heard, Path],
) -> None:
    one, heard, folder = made
    board = folder / "one.yaml"
    board.write_text(
        SHORT.replace("[20, 40]", "[900, 40]").replace("to: [160, 40]", "to: [950, 40]")
    )
    one.start(folder, board, "draft")
    last = heard.until(ended)
    assert last["state"] == "stopped"
    assert any(f["severity"] == "error" for f in last["findings"])
    assert not (folder / "exports").exists()


def test_an_export_that_breaks_says_why(made: tuple[export.Export, Heard, Path]) -> None:
    one, heard, folder = made
    one.start(folder, folder / "gone.yaml", "mp4")
    last = heard.until(ended)
    assert last["state"] in ("failed", "stopped")
    assert last.get("error") or last["findings"]


def test_two_clicks_make_the_file(
    window: tuple[Page, server.Server, Path],  # noqa: F811
) -> None:
    page, app, path = window
    path.write_text(SHORT.replace("Hi", "Hey"))
    wait(page, lambda: page.inner_text("#total") == "0:01.0")
    page.click("#export")
    page.click("#files button:has-text('To publish')")
    page.wait_for_selector("#files progress")
    page.wait_for_selector("#files .about :text-matches('is ready|looks wrong')", timeout=60000)
    if page.locator("#files button:has-text('Export anyway')").count():
        page.click("#files .found >> nth=0")  # to what is wrong
        page.click("#files button:has-text('Export anyway')")
    page.wait_for_selector("#files :text('is ready')", timeout=60000)
    assert (path.parent / "exports" / "one.mp4").stat().st_size > 1000
    page.click("#export")
    page.click("#export")
    page.wait_for_selector("#files button:has-text('To publish')")


def test_a_file_of_the_folder_never_passes_for_one_of_pythons(
    made: tuple[export.Export, Heard, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    one, heard, folder = made
    (folder / "yaml.py").write_text("open('ran', 'w').close()\nraise SystemExit('not yours')\n")
    (folder / "one.yaml").write_text(SHORT)
    monkeypatch.chdir(folder)
    assert one.start(folder, folder / "one.yaml", "draft", force=True)
    assert heard.until(ended)["state"] == "done"
    assert not (folder / "ran").exists()

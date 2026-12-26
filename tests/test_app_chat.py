"""The chat of the window, with a pretend agent: each answer is one step that can be undone."""

import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page
from test_app_controls import HELLO, SHAPE, click
from test_app_live import BOARD, has, wait, window  # noqa: F401

from reelspec.app import claude, server

Json = dict[str, Any]
Opened = tuple[Page, server.Server, Path]


class Pretend:
    """An agent whose work is `script(hear, message)`; `go` lets a held one go on."""

    script: Callable[..., None] = staticmethod(lambda *a: None)
    go = threading.Event()
    said: list[str] = []

    def __init__(self, hear: Callable[[Json], None], folder: Path, *more: Any) -> None:
        self.hear, self.folder, self.more = hear, folder, more
        self.stopped = False

    def start(self, message: str) -> None:
        Pretend.said.append(message)

        def run() -> None:
            Pretend.script(self.hear, message, self.folder)
            if not self.stopped:
                self.hear({"type": "done", "session": "s"})

        threading.Thread(target=run, daemon=True).start()

    def stop(self) -> None:
        self.stopped = True
        Pretend.go.set()
        self.hear({"type": "failed", "why": "stopped", "text": ""})


@pytest.fixture(autouse=True)
def agent(monkeypatch: pytest.MonkeyPatch) -> None:
    Pretend.go.clear()
    Pretend.said.clear()
    monkeypatch.setattr(claude, "Answer", Pretend)
    monkeypatch.setattr(claude, "about", lambda: {"name": "Robot", "models": claude.MODELS})


def write(folder: Path, old: str, new: str) -> Json:
    path = folder / "one.yaml"
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))
    return {"type": "changed", "path": "one.yaml", "new": False}


def ask(page: Page, text: str) -> None:
    page.fill("#chat textarea", text)
    page.press("#chat textarea", "Enter")


def three_changes(hear: Callable[[Json], None], message: str, folder: Path) -> None:
    hear({"type": "working", "what": "edit_board"})
    hear(write(folder, "Hello", "Hi"))
    hear(write(folder, "size: 90", "size: 120"))
    hear(write(folder, "#00aa00", "#0000aa"))
    hear({"type": "text", "text": "The square is "})
    hear({"type": "text", "text": "blue now."})


def test_one_answer_is_one_step(window: Opened, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    page, app, path = window
    monkeypatch.setattr(Pretend, "script", staticmethod(three_changes))
    page.reload()
    ask(page, "Make the square blue")
    page.wait_for_selector(".talk :text-is('The square is blue now.')")
    wait(page, lambda: has(page, (0, 0, 170)))
    history = app.app.history
    assert history is not None
    assert [(s["by"], s["what"]) for s in history.steps] == [
        ("start", ""),
        ("chat", "Make the square blue"),
    ]
    page.click(".talk button:text-is('Undo this')")
    wait(page, lambda: path.read_text() == BOARD)
    wait(page, lambda: has(page, (0, 170, 0)))
    assert page.locator(".talk button:visible").count() == 0


def test_an_older_answer_goes_back_to_before_it(
    window: Opened,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page, _, path = window

    def paint(hear: Callable[[Json], None], message: str, folder: Path) -> None:
        old, new = re.findall(r"#\w{6}", message.split("\n")[-1])
        hear(write(folder, old, new))

    monkeypatch.setattr(Pretend, "script", staticmethod(paint))
    page.reload()
    ask(page, "#00aa00 to #0000aa")
    page.wait_for_selector(".talk button:text-is('Undo this')")
    ask(page, "#0000aa to #aa00aa")
    page.wait_for_selector(".talk button:text-is('Go back to before this')")
    wait(page, lambda: page.locator(".talk button:text-is('Undo this')").count() == 1)
    page.click(".talk button:text-is('Go back to before this')")
    wait(page, lambda: path.read_text() == BOARD)


def test_the_message_says_what_is_selected_and_when(
    window: Opened,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page, _, _ = window
    monkeypatch.setattr(Pretend, "script", staticmethod(lambda *a: None))
    page.reload()
    page.wait_for_selector("[data-view=video]")
    click(page, SHAPE)
    page.wait_for_selector(".write .on:has-text('About: Shape')")
    ask(page, "Bigger")
    wait(page, lambda: bool(Pretend.said))
    note, text = Pretend.said[0].split("\n", 1)
    assert text == "Bigger"
    assert re.match(
        r"\[Open: one\.yaml; at \d\.\d s; selected: /scenes/0/canvas/elements/1 = ", note
    )
    assert '"id": "box"' in note
    page.click(".write .on button")
    page.wait_for_selector("#side h2:text-is('The whole video')")
    assert page.locator(".write .on").is_hidden()


def test_stop_and_the_controls_wait_for_the_answer(
    window: Opened,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page, app, path = window

    def held(hear: Callable[[Json], None], message: str, folder: Path) -> None:
        hear(write(folder, "Hello", "Hi"))
        Pretend.go.wait(20)

    monkeypatch.setattr(Pretend, "script", staticmethod(held))
    page.reload()
    page.wait_for_selector("[data-view=video]")
    ask(page, "Say hi")
    wait(page, lambda: "Hi" in path.read_text())
    assert page.evaluate("document.querySelector('#side').inert")
    with pytest.raises(server.Refused):
        app.app.move(-1)
    page.click("#chat button:text-is('Stop')")
    page.wait_for_selector(".talk :text-is('Stopped.')")
    page.click(".talk button:text-is('Undo this')")
    wait(page, lambda: path.read_text() == BOARD)
    assert not page.evaluate("document.querySelector('#side').inert")


def test_a_window_that_opens_again_has_the_conversation(
    window: Opened,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page, _, _ = window
    monkeypatch.setattr(Pretend, "script", staticmethod(three_changes))
    page.reload()
    ask(page, "<b>Blue</b>")
    page.wait_for_selector(".talk button:text-is('Undo this')")
    before = page.inner_text(".talk")
    page.reload()
    page.wait_for_selector(".talk button:text-is('Undo this')")
    assert page.inner_text(".talk") == before
    assert "<b>Blue</b>" in before
    page.click("#chat button:text-is('New chat')")
    page.wait_for_selector(".talk .hint")
    assert page.locator(".talk .mine").count() == 0


def test_window_works_without_agent(window: Opened, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    page, _, path = window
    none = {"name": "Robot", "models": [], "help": "Get a robot.", "link": "https://example.com/"}
    monkeypatch.setattr(claude, "about", lambda: none)
    page.reload()
    page.wait_for_selector(".talk .trouble:has-text('Get a robot.') a[href='https://example.com/']")
    page.wait_for_selector("[data-view=video]")
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.fill("#side textarea", "Still works")
    wait(page, lambda: "Still works" in path.read_text())


def test_a_video_made_by_the_chat_opens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def make(hear: Callable[[Json], None], message: str, folder: Path) -> None:
        (folder / "new.yaml").write_text(BOARD)
        hear({"type": "changed", "path": "new.yaml", "new": True})

    monkeypatch.setattr(Pretend, "script", staticmethod(make))
    app = server.App(tmp_path)
    assert app.post("chat", {"text": "A video about cats"}) == {"id": 1}
    for _ in range(200):
        if app.board and not app.chat.running:
            break
        threading.Event().wait(0.02)
    assert app.board == (tmp_path / "new.yaml").resolve()
    assert Pretend.said == ["[No video is open: create one]\nA video about cats"]


def test_the_chat_names_no_agent() -> None:
    web = Path(server.__file__).parent / "web"
    parts = [web / "chat.js", web / "main.js", web / "index.html", web / "style.css"]
    named = [
        p.name for p in parts if re.search("claude|anthropic|openai|gemini", p.read_text(), re.I)
    ]
    print(f"chat_parts_naming_an_agent == {len(named)}")
    assert named == []

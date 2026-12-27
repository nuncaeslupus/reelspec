"""The window's video follows the storyboard file, and is the one `still` draws."""

import io
import json
import queue
import shutil
import threading
import time
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from PIL import Image, ImageChops
from playwright.sync_api import ConsoleMessage, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from reelspec import model
from reelspec.app import live, server
from reelspec.resolve import resolve
from reelspec.runtime import Session, launch

BOARD = """\
version: 1
title: One
scenes:
  - id: hello
    dur: 4
    canvas:
      elements:
        - {id: word, type: text, text: Hello, at: [100, 100], color: "#ff0000", size: 90}
        - {id: box, type: shape, kind: rect, at: [600, 300, 300, 200], fill: "#00aa00"}
  - id: bye
    title: {text: Bye}
"""


class Heard:
    def __init__(self) -> None:
        self.events: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()

    def __call__(self, kind: str, data: Any) -> None:
        self.events.put((kind, data))

    def next(self, kind: str) -> Any:
        got, data = self.events.get(timeout=40)
        assert got == kind, data
        return data

    def last(self, kind: str) -> Any:
        """The next of this kind: a file saved in two steps may be told of twice."""
        while True:
            got, data = self.events.get(timeout=40)
            if got == kind:
                return data


@pytest.fixture
def heard() -> Iterator[tuple[live.Live, Heard]]:
    ear = Heard()
    worker = live.Live(ear)
    worker.start()
    yield worker, ear
    worker.stop()
    worker.join(20)
    assert model.VALID_SCENES is None


def test_a_slow_save_is_not_a_mistake(heard: tuple[live.Live, Heard], tmp_path: Path) -> None:
    worker, ear = heard
    path = tmp_path / "one.yaml"
    path.write_text(BOARD)
    worker.show(path)
    ear.next("board")
    with path.open("w") as file:  # empty from here to the write
        time.sleep(0.5)
        file.write(BOARD.replace("Hello", "Hola"))
    assert "Hola" in json.dumps(ear.next("board")["board"])


def test_each_save_sends_the_new_video_and_a_mistake_only_says_so(
    heard: tuple[live.Live, Heard], tmp_path: Path
) -> None:
    worker, ear = heard
    path = tmp_path / "one.yaml"
    path.write_text(BOARD)
    worker.show(path)
    first = ear.next("board")
    assert [s["name"] for s in first["scenes"]] == ["hello", "bye"]
    assert first["total"] == pytest.approx(first["scenes"][1]["start"] + first["scenes"][1]["dur"])

    path.write_text(BOARD.replace("Hello", "Hola"))
    assert "Hola" in json.dumps(ear.next("board")["board"])

    path.write_text(BOARD.replace("Hello", "Hola").replace("type: shape", "type: shap"))
    problem = ear.next("problem")
    assert problem["findings"][0]["pointer"].startswith("/scenes/0/canvas/elements/1")
    path.write_text(BOARD + "  - [")
    ear.next("problem")
    path.unlink()
    ear.next("problem")

    path.write_text(BOARD)
    assert "Hello" in json.dumps(ear.next("board")["board"])
    time.sleep(3 * live.POLL)
    assert ear.events.empty()  # nothing changed, nothing sent


def test_a_changed_picture_redraws_the_video_and_travels_apart(
    heard: tuple[live.Live, Heard], tmp_path: Path
) -> None:
    worker, ear = heard

    def picture(color: str) -> None:
        noise = Image.effect_noise((64, 64), 90).convert("RGB")
        ImageChops.multiply(noise, Image.new("RGB", (64, 64), color)).save(tmp_path / "p.png")

    picture("red")
    path = tmp_path / "one.yaml"
    path.write_text(
        "version: 1\ntitle: P\nscenes:\n  - canvas:\n      elements:\n"
        "        - {type: image, src: p.png, at: [0, 0, 64, 64]}\n"
    )
    worker.show(path)
    first = ear.next("board")
    assert first["assets"]
    assert all(worker.assets.get(name) for name in first["assets"])
    assert len(json.dumps(first)) < 20_000
    picture("blue")
    assert ear.next("board")["assets"] != first["assets"]


def test_files_that_come_later_or_are_named_by_others_redraw_it(
    heard: tuple[live.Live, Heard], tmp_path: Path
) -> None:
    worker, ear = heard
    (tmp_path / "reelspec.toml").write_text("")
    path = tmp_path / "videos" / "one.yaml"
    path.parent.mkdir()
    path.write_text(
        "version: 1\ntitle: P\ntheme: {extends: look.yaml}\nscenes:\n  - canvas:\n      elements:\n"
        "        - {type: image, src: p.png, at: [0, 0, 64, 64]}\n"
    )
    (path.parent / "look.yaml").write_text("extends: base.yaml\n")
    (path.parent / "base.yaml").write_text("extends: calm\naccent: '#112233'\n")
    worker.show(path)
    ear.next("problem")
    (tmp_path / "media").mkdir()
    Image.new("RGB", (64, 64), "red").save(tmp_path / "media" / "p.png")
    assert ear.next("board")["board"]["theme"]["accent"] == "#112233"
    (path.parent / "base.yaml").write_text("extends: calm\naccent: '#445566'\n")
    assert ear.next("board")["board"]["theme"]["accent"] == "#445566"


SHOWS = """\
version: 1
title: One
scenes:
  - id: a
    split: {code: {file: %s}, result: {html: "<b>x</b>"}}
"""
SAYS = "version: 1\ntitle: One\nscenes:\n  - title: {text: %s}\n"


def test_a_text_that_no_file_can_be_called_does_not_end_it(
    heard: tuple[live.Live, Heard], tmp_path: Path
) -> None:
    worker, ear = heard
    path = tmp_path / "one.yaml"
    path.write_text(SAYS % r'"\ud83c\udfac Version 2.0"')  # half an emoji, then the other half
    worker.show(path)
    ear.events.get(timeout=40)
    path.write_text(SAYS % "fixed")
    assert "fixed" in json.dumps(ear.last("board")["board"])


def test_a_look_that_fails_is_said_and_the_next_save_is_drawn(
    heard: tuple[live.Live, Heard], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker, ear = heard
    path = tmp_path / "one.yaml"
    path.write_text(BOARD)

    def fails(self: live.Live, path: Path, turn: int) -> None:
        raise RuntimeError("nobody foresaw \ud83c this")

    with monkeypatch.context() as patch:
        patch.setattr(live.Live, "_draw", fails)
        worker.show(path)
        assert "nobody foresaw" in ear.next("problem")["findings"][0]["message"]
        time.sleep(4 * live.POLL)
    assert ear.events.empty()  # said once
    path.write_text(BOARD.replace("Hello", "Hola"))
    assert "Hola" in json.dumps(ear.last("board")["board"])


@pytest.mark.parametrize(
    ("board", "file", "before", "after"),
    [
        (SHOWS % "App.svelte", "App.svelte", "one = 1", "two = 22"),
        (SHOWS % "Dockerfile", "Dockerfile", "FROM one", "FROM twenty"),
        (
            "vars: {v: {from: 'json:package.json#/version'}}\n" + SAYS % '"v {{v}}"',
            "package.json",
            '{"version": "1.0"}',
            '{"version": "2.0.1"}',
        ),
        (
            "vars: {v: {from: 'count:shots/*.txt'}}\n" + SAYS % '"{{v}} shots"',
            "shots/b.txt",
            None,
            "b",
        ),
        (
            "vars: {v: {from: 'count:src/**/*.py'}}\n" + SAYS % '"{{v}} files"',
            "src/deep/b.py",
            None,
            "b",
        ),
        (SHOWS % "App.svelte", "App.svelte", None, "two = 22"),
    ],
    ids=[
        "long ending",
        "no ending",
        "a value of a file",
        "how many files",
        "how many files, folders below",
        "a file that comes later",
    ],
)
def test_every_kind_of_file_it_reads_redraws_it(
    heard: tuple[live.Live, Heard],
    tmp_path: Path,
    board: str,
    file: str,
    before: str | None,
    after: str,
) -> None:
    worker, ear = heard
    (tmp_path / "src" / "deep").mkdir(parents=True)
    (tmp_path / "shots").mkdir()
    (tmp_path / "shots" / "a.txt").write_text("a")
    if before is not None:
        (tmp_path / file).write_text(before)
    (tmp_path / "one.yaml").write_text(board)
    worker.show(tmp_path / "one.yaml")
    kind, first = ear.events.get(timeout=40)
    (tmp_path / file).write_text(after)
    now = ear.next("board")["board"]
    assert kind == "problem" or now != first["board"]


def test_a_variable_may_be_a_whole_folder(tmp_path: Path) -> None:
    board = {"vars": {"dir": "img/set", "n": {"value": 2}}, "src": "{{dir}}/{{ n }}.svg"}
    assert tmp_path / "img" / "set" / "2.svg" in live.used_files(board, tmp_path)


def test_a_crowded_folder_does_not_hide_the_others(tmp_path: Path) -> None:
    for i in range(live.MOST_FOLDERS + 20):
        (tmp_path / "a" / str(i) / "deep").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    found = live.used_files({"text": "{{count:**/*.py}}"}, tmp_path)
    assert tmp_path / "src" in found
    assert tmp_path / "a" not in live.used_files({"text": "**{{who}}** has v1.5"}, tmp_path)


def test_a_text_full_of_patterns_takes_no_time(tmp_path: Path) -> None:
    (tmp_path / ("a" * 60 + ".txt")).write_text("")
    texts = ["*a" * 14 + " z", "{{x}}a" * 14 + "z.png", "{{x}}a" * 14 + ".txt"]
    start = time.perf_counter()
    found = live.used_files({"text": texts}, tmp_path)
    assert time.perf_counter() - start < 1
    assert tmp_path / ("a" * 60 + ".txt") in found


def test_a_theme_a_style_or_a_picture_that_comes_later_is_noticed(
    heard: tuple[live.Live, Heard], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    worker, ear = heard
    base = tmp_path / "project"
    base.mkdir()
    (base / "reelspec.toml").write_text("")
    path = base / "one.yaml"
    words = BOARD.replace("scenes:", "theme: acme\nscenes:", 1)
    path.write_text(words)
    worker.show(path)
    assert "acme" in ear.next("problem")["findings"][0]["message"]
    (base / "reelspec" / "themes").mkdir(parents=True)
    (base / "reelspec" / "themes" / "acme.yaml").write_text(
        "acme: {extends: calm, accent: '#112233'}\n"
    )
    board = ear.last("board")
    assert board["board"]["theme"]["accent"] == "#112233"

    path.write_text(BOARD.replace("scenes:", "kit: mine\nscenes:", 1))
    assert "mine" in ear.last("problem")["findings"][0]["message"]
    kit = base / "reelspec" / "kits" / "mine"
    kit.mkdir(parents=True)
    (kit / "kit.yaml").write_text("theme: {extends: calm, accent: '#445566'}\n")
    assert ear.last("board")["board"]["theme"]["accent"] == "#445566"

    path.write_text(
        "version: 1\ntitle: P\nvars: {n: p}\nscenes:\n  - canvas:\n      elements:\n"
        "        - {type: image, src: '{{n}}.png', at: [0, 0, 64, 64]}\n"
    )
    ear.last("problem")
    Image.effect_noise((64, 64), 90).save(base / "p.png")
    first = ear.last("board")
    Image.effect_noise((64, 64), 40).save(base / "p.png")
    assert ear.last("board")["assets"] != first["assets"]


@pytest.mark.parametrize("how", ["ends", "crashes"])
def test_a_browser_that_ends_is_replaced(
    how: str, heard: tuple[live.Live, Heard], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker, ear = heard
    path = tmp_path / "one.yaml"
    path.write_text(BOARD)
    worker.show(path)
    ear.next("board")
    real = worker._page
    ended: list[Session] = []

    def ends(size: tuple[int, int]) -> Session:
        session = real(size)
        if not ended:
            ended.append(session)
            if how == "ends":
                session.page.context.browser.close()  # type: ignore[union-attr]
            else:
                with suppress(PlaywrightError):
                    session.page.goto("chrome://crash")
        return session

    monkeypatch.setattr(worker, "_page", ends)
    path.write_text(BOARD.replace("Hello", "Hola"))
    assert "Hola" in json.dumps(ear.next("board")["board"])
    assert len(ended) == 1
    assert not ended[0].alive


def test_a_number_no_page_can_read_is_a_mistake_of_the_board(tmp_path: Path) -> None:
    app = server.App(tmp_path)
    with pytest.raises(ValueError, match="JSON"):
        app.tell("board", {"dur": float("inf")})


def boards() -> list[Path]:
    found = sorted((Path(__file__).parents[1] / "examples").rglob("*.yaml"))
    return [p for p in found if live._is_board(p) and p.stat().st_size < 30_000]


@pytest.mark.parametrize("part", range(4))
def test_known_scenes_change_no_finding_of_a_resolved_board(
    part: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`resolve` changes the board it is given: what was learnt from it must not."""
    for path in boards()[part::4]:
        # a copy, for `resolve` may write a font lock beside the board
        folder = Path(shutil.copytree(path.parent, tmp_path / str(len(list(tmp_path.iterdir())))))
        path = folder / path.name
        plain = resolve(model.parse(path), path.parent, font_mode="offline").findings
        monkeypatch.setattr(model, "VALID_SCENES", {})
        for _ in range(2):
            again = resolve(model.parse(path), path.parent, font_mode="offline").findings
            assert again == plain, path
        monkeypatch.setattr(model, "VALID_SCENES", None)


def test_known_scenes_change_no_finding(monkeypatch: pytest.MonkeyPatch) -> None:
    import yaml

    good = yaml.safe_load(BOARD)
    bad = yaml.safe_load(
        BOARD.replace("type: shape", "type: shap").replace("title: {text", "title: {txet")
    )
    plain = model.validate(good), model.validate(bad)
    monkeypatch.setattr(model, "VALID_SCENES", {})
    assert model.validate(good) == plain[0]
    assert model.VALID_SCENES
    assert (model.validate(good), model.validate(bad)) == plain
    model.validate(good)
    monkeypatch.setattr(model, "_validator", lambda: Draft202012Validator({"required": ["x"]}))
    assert model.validate(good) != []  # another schema: nothing is known to pass it
    assert model.validate({**good, "scenes": 3}) != []


# --- in a browser --------------------------------------------------------------------------


def seen(message: ConsoleMessage, errors: list[str]) -> None:
    # what the closed frame was denied, as it must be; the window's own rules name 'self'
    denied = "Content Security Policy" in message.text and "'self'" not in message.text
    refused = "409 (Conflict)" in message.text  # an answer the window knows and tells the user
    if message.type == "error" and not denied and not refused:
        errors.append(message.text)


@pytest.fixture
def window(tmp_path: Path) -> Iterator[tuple[Page, server.Server, Path]]:
    path = tmp_path / "one.yaml"
    path.write_text(BOARD)
    app = server.App(tmp_path)
    web = server.Server(app)
    app.open("one.yaml")
    ended = threading.Thread(target=server.serve, args=(app, web))
    ended.start()
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        errors: list[str] = []  # of the window: the closed frame says what it was denied
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: seen(m, errors))
        page.goto(web.url)
        page.wait_for_selector("body[data-view=video]", timeout=40_000)
        yield page, web, path
        assert errors == []
        browser.close()
    app.quit.set()
    ended.join(20)
    assert not ended.is_alive()


def has(page: Page, color: tuple[int, int, int]) -> bool:
    shot = Image.open(io.BytesIO(page.locator(".picture").screenshot())).convert("RGB")
    return any(c == color for _, c in shot.getcolors(1 << 24) or [])


def wait(page: Page, test: Any) -> None:
    end = time.monotonic() + 30
    while not test():
        assert time.monotonic() < end, "it never came"
        page.wait_for_timeout(50)


def test_the_window_shows_an_edit_and_keeps_its_place(
    window: tuple[Page, server.Server, Path],
) -> None:
    page, web, path = window
    assert "#" not in page.url  # the key is out of the address
    assert has(page, (0, 170, 0))
    page.keyboard.press("Shift+ArrowRight")
    assert page.inner_text("#time") == "0:01.0"
    path.write_text(BOARD.replace("00aa00", "0000aa"))
    wait(page, lambda: has(page, (0, 0, 170)))
    assert page.inner_text("#time") == "0:01.0"

    path.write_text(BOARD.replace("type: shape", "type: shap"))
    page.wait_for_selector("#notice:not([hidden])")
    assert has(page, (0, 0, 170))  # the last good video stays
    path.write_text(BOARD)
    page.wait_for_selector("#notice", state="hidden")
    wait(page, lambda: has(page, (0, 170, 0)))

    page.reload()  # the key is kept for this tab
    page.wait_for_selector("body[data-view=video]")


def test_another_storyboard_opened_while_one_is_drawn(
    window: tuple[Page, server.Server, Path],
) -> None:
    page, web, path = window
    (path.parent / "two.yaml").write_text(BOARD.replace("00aa00", "0000aa"))
    (path.parent / "bad.yaml").write_text(BOARD.replace("type: shape", "type: shap"))
    path.write_text(BOARD.replace("Hello", "Hola"))
    web.app.live.nudge()
    web.app.open("two.yaml")
    wait(page, lambda: page.inner_text("#name") == "two" and has(page, (0, 0, 170)))
    web.app.open("bad.yaml")
    page.wait_for_selector("#notice:not([hidden])")
    page.wait_for_timeout(500)
    assert page.get_attribute("body", "data-view") == "wait"
    assert "last version" not in page.inner_text("#notice")


def test_play_pause_scenes_and_scrubbing(window: tuple[Page, server.Server, Path]) -> None:
    page, _, _ = window
    page.click("#play")
    wait(page, lambda: page.inner_text("#time") > "0:00.4")
    page.keyboard.press(" ")
    at = page.inner_text("#time")
    page.wait_for_timeout(300)
    assert page.inner_text("#time") == at
    page.click("#ahead")
    assert "on" in (page.locator("#scenes div").nth(1).get_attribute("class") or "")
    box = page.locator("#strip").bounding_box()
    assert box is not None
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + 40)
    total = float(page.get_attribute("#strip", "aria-valuemax") or 0)
    now = float(page.get_attribute("#strip", "aria-valuenow") or 0)
    assert now == pytest.approx(total / 2, abs=total / 100)
    page.click("#boards")
    page.click("text=Quit reelspec")
    page.wait_for_selector("text=reelspec has ended")


def test_the_frame_is_closed(window: tuple[Page, server.Server, Path]) -> None:
    page, web, _ = window
    frame = next(f for f in page.frames if f != page.main_frame)
    home = web.url.split("#")[0]
    tries = {
        "origin": "() => String(self.origin)",
        "window": "() => { try { return String(parent.document.title) } catch { return 'no' } }",
        "storage": "() => { try { return String(localStorage.length) } catch { return 'no' } }",
        "fetch": f"() => fetch('{home}').then(() => 'yes', () => 'no')",
        "picture": f"""() => new Promise((ok) => {{ const i = new Image();
            i.onload = () => ok('yes'); i.onerror = () => ok('no');
            i.src = '{home}web/icon.svg' }})""",
        "script": """() => { const s = document.createElement('script');
            s.textContent = 'window.got = 1';
            document.body.append(s); return window.got ? 'yes' : 'no' }""",
    }
    got = {name: frame.evaluate(js) for name, js in tries.items()}
    assert got == {name: "null" if name == "origin" else "no" for name in tries}

"""Click a thing in the video, and change it in the file."""

import copy
import json
import shutil
import time
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml
from playwright.sync_api import Page
from test_app_live import BOARD, boards, has, wait, window  # noqa: F401

from reelspec import model
from reelspec.app import edit, server
from reelspec.app.controls import describe
from reelspec.resolve import resolve

KIT = """\
theme: {extends: calm}
blocks:
  name-card:
    fields:
      who: {type: string, required: true, example: Ana}
    elements:
      - {id: who, type: text, text: "{{who}}", at: [100, 100], size: 90}
"""


def field(found: dict[str, Any], label: str) -> dict[str, Any]:
    out: dict[str, Any] = next(f for f in found["fields"] if f["label"] == label)
    return out


def both(text: str, base: Path) -> tuple[Any, Any]:
    raw = yaml.safe_load(text)
    return copy.deepcopy(raw), resolve(raw, base, font_mode="offline").board


def test_an_element_has_what_was_written_and_what_people_look_for(tmp_path: Path) -> None:
    raw, board = both(BOARD, tmp_path)
    found = describe(raw, board, "/scenes/0/canvas/elements/0/text")
    assert found["at"] == "/scenes/0/canvas/elements/0"
    shown = {f["label"]: f["value"] for f in found["fields"] if not f["more"]}
    assert shown["Text"] == "Hello"
    assert shown["Colour"] == "#ff0000"
    assert shown["Size"] == 90
    assert shown["Comes in at"] is None
    assert [f["key"] for f in found["fields"]][:3] == ["text", "color", "size"]


@pytest.mark.parametrize("part", range(4))
def test_every_control_of_every_example_can_be_used(
    part: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its place takes the value it already has, or a new one, and the board stays valid."""
    monkeypatch.setattr(model, "VALID_SCENES", {})  # each is checked again only when it changes
    tried, refused = 0, []
    seen: Counter[tuple[str, ...]] = Counter()  # the same controls, twice at most
    for path in boards()[part * 6 :: 24]:
        # a copy, for `resolve` may write a font lock beside the board
        folder = Path(shutil.copytree(path.parent, tmp_path / str(len(list(tmp_path.iterdir())))))
        path = folder / path.name
        text = path.read_text()
        raw = yaml.safe_load(text)
        written = copy.deepcopy(raw)
        if resolve(raw, path.parent, font_mode="offline").board is None:
            continue
        board = resolve(copy.deepcopy(written), path.parent, font_mode="offline").board
        known = {(f.pointer, f.code) for f in model.validate(copy.deepcopy(written))}
        for i, scene in enumerate(written["scenes"]):
            places = [f"/scenes/{i}"]
            places += [
                f"/scenes/{i}/canvas/elements/{j}"
                for j in range(len(scene.get("canvas", {}).get("elements", [])))
            ]
            for place in places[:4]:
                fields = describe(written, board, place)["fields"][:12]
                alike = tuple(f"{f['key']} {'add' in f} {type(f['value'])}" for f in fields)
                seen[alike] += 1
                for f in fields if seen[alike] <= 2 else []:
                    value = f["value"]
                    if value is None:
                        some = {"text": "a", "color": "#112233", "switch": True}
                        some["number"] = max(f.get("min") or 0, min(100, f.get("high") or 100))
                        value = some.get(f["kind"]) or f["options"][0]["value"]
                    if f.get("add"):
                        edits = json.loads(json.dumps(f["add"]).replace("null", json.dumps(value)))
                        changes = [(e["at"], e["value"]) for e in edits]
                    else:
                        changes = [(f["at"], f"+{value}" if f.get("plus") else value)]
                    new = edit.apply(text, changes, path.name)
                    after = model.validate(model.parse_text(new, path.name))
                    bad = [x for x in after if (x.pointer, x.code) not in known]
                    tried += 1
                    if bad:
                        refused.append(f"{path.name} {f['at']} {value!r}: {bad[0]}")
    assert refused == []
    assert tried > 40


def test_a_part_of_a_style_leads_to_what_its_author_wrote(tmp_path: Path) -> None:
    kit = tmp_path / "reelspec" / "kits" / "mine"
    kit.mkdir(parents=True)
    (kit / "kit.yaml").write_text(KIT)
    text = "version: 1\ntitle: K\nkit: mine\nscenes:\n  - {name-card: {who: Eva}, dur: 3}\n"
    raw, board = both(text, tmp_path)
    found = describe(raw, board, "/scenes/0/canvas/elements/0/text")
    assert (field(found, "Who")["at"], field(found, "Who")["value"]) == (
        "/scenes/0/name-card/who",
        "Eva",
    )


def test_taking_an_element_out_takes_its_moments_but_never_what_others_need(tmp_path: Path) -> None:
    text = """\
version: 1
title: One
scenes:
  - canvas:
      elements:
        - {id: a, type: text, text: A, at: [100, 100]}
        - {id: b, type: text, text: B, at: [100, 300]}
        - {id: c, type: callout, text: C, target: b}
      timeline:
        - {at: 0.5, target: a, action: fade-in}
        - {at: 1, target: b, action: fade-in}
        - {at: 2, target: a, action: pulse}
"""
    raw, board = both(text, tmp_path)
    drops = describe(raw, board, "/scenes/0/canvas/elements/0")["remove"]
    new = edit.apply(text, [(e["at"], edit.DROP) for e in drops])
    assert model.validate(yaml.safe_load(new)) == []
    assert "target: a" not in new and "id: a" not in new
    assert "remove" not in describe(raw, board, "/scenes/0/canvas/elements/1")


def test_taking_a_group_out_takes_the_moments_of_what_is_inside(tmp_path: Path) -> None:
    text = """\
version: 1
title: One
scenes:
  - canvas:
      elements:
        - {type: stack, at: [100, 100], items: [{id: head, type: text, text: A}]}
        - {id: b, type: text, text: B, at: [100, 300]}
      timeline:
        - {at: 0.5, target: head, action: fade-in}
        - {at: 1, target: b, action: fade-in}
"""
    raw, board = both(text, tmp_path)
    drops = describe(raw, board, "/scenes/0/canvas/elements/0")["remove"]
    new = edit.apply(text, [(e["at"], edit.DROP) for e in drops])
    assert "head" not in new and "target: b" in new


# --- in the window ---------------------------------------------------------------------------

Opened = tuple[Page, server.Server, Path]


HELLO, SHAPE = (0.27, 0.35), (0.87, 0.83)


def click(page: Page, at: tuple[float, float]) -> None:
    """At a point of the video, in parts of its width and height."""
    box = page.locator(".picture").bounding_box()
    assert box is not None
    page.mouse.click(box["x"] + at[0] * box["width"], box["y"] + at[1] * box["height"])


def test_click_selects_the_authors_element(window: Opened) -> None:  # noqa: F811
    page, _, _ = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    assert page.input_value("#side textarea") == "Hello"
    assert page.locator(".mark.chosen").is_visible()
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.keyboard.press("Escape")
    page.wait_for_selector("#side h2:text-is('The whole video')")
    assert page.locator(".mark.chosen").is_hidden()


def test_control_changes_file_and_video_and_undo_brings_both_back(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    before = path.read_bytes()
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.fill("#side input[data-at$='/fill']", "#0000aa")
    wait(page, lambda: has(page, (0, 0, 170)))
    wait(page, lambda: "#0000aa" in path.read_text())
    assert path.read_text() == BOARD.replace("#00aa00", "#0000aa")
    page.wait_for_selector("#undo:enabled")
    page.click("#undo")
    wait(page, lambda: has(page, (0, 170, 0)))
    assert path.read_bytes() == before
    assert page.input_value("#side input[data-at$='/fill']") == "#00aa00"


def test_a_control_shows_its_change_before_the_file_has_it(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.evaluate(
        """() => {
          const box = document.querySelector("#side input[data-at$='/fill']");
          const shown = () => document.querySelector('.picture iframe.shown');
          const was = shown(), start = performance.now();
          const look = () => {
            if (shown() !== was) window.took = performance.now() - start;
            else requestAnimationFrame(look);
          };
          box.value = '#0000aa'; box.dispatchEvent(new Event('input')); look();
        }"""
    )
    wait(page, lambda: page.evaluate("window.took") is not None)
    took = page.evaluate("window.took")
    print(f"control_ms == {took:.0f}")
    assert took < 300  # 100 on an idle computer; the file is not saved before 350


def test_a_moment_for_an_element_that_had_none(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.fill("#side .number[title='Fade in'] input[type=number]", "1.5")
    wait(page, lambda: "timeline: [{at: 1.5, target: box, action: fade-in}]" in path.read_text())
    page.click("#back")  # at the start: before a video is played the window shows a later moment
    wait(page, lambda: not has(page, (0, 170, 0)))
    page.keyboard.press("Escape")
    page.keyboard.press("Control+z")
    wait(page, lambda: path.read_text() == BOARD)


def test_nothing_overlaps_or_is_cut(window: Opened) -> None:  # noqa: F811
    page, _, _ = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    for size in ((1280, 720), (1440, 900), (1920, 1080)):
        page.set_viewport_size({"width": size[0], "height": size[1]})
        page.wait_for_timeout(150)
        found = page.evaluate(
            """() => {
              const box = (s) => document.querySelector(s).getBoundingClientRect();
              const parts = ['.top', '.stage', '.side', '.transport'].map(box);
              const over = parts.some((a, i) => parts.some((b, j) => i < j && a.left < b.right - 1
                && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1));
              const wide = [...document.querySelectorAll('.top, .side, .side .row, .buttons')]
                .filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.className);
              const p = box('.picture');
              return { over, wide, share: p.width * p.height / (innerWidth * innerHeight) };
            }"""
        )
        assert (found["over"], found["wide"]) == (False, [])
        assert found["share"] > 0.45


def test_a_change_that_ends_where_it_began_keeps_the_window_following(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.focus("#side textarea")
    page.keyboard.press("End")
    page.keyboard.type("x")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(700)  # until it was saved
    assert path.read_text() == BOARD
    path.write_text(BOARD.replace("#00aa00", "#0000aa"))
    wait(page, lambda: has(page, (0, 0, 170)))


def test_a_save_of_another_program_during_a_change_is_shown_and_not_overwritten(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.focus("#side textarea")
    page.keyboard.type("x")
    new = BOARD.replace("#00aa00", "#0000aa")
    path.write_text(new)
    for _ in range(12):  # typing on, so that nothing is saved
        page.keyboard.type("y")
        page.wait_for_timeout(100)
    wait(page, lambda: has(page, (0, 0, 170)))
    assert path.read_text() == new
    assert "not changed" in page.inner_text("#notice")
    wait(page, lambda: page.input_value("#side textarea") == "Hello")


def test_a_control_with_the_focus_stays_with_its_element(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.click("#side header button[title^=Remove]")
    wait(page, lambda: "Hello" not in path.read_text())
    wait(page, lambda: not has(page, (255, 0, 0)))
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.focus("#side input[data-at$='/fill']")
    page.keyboard.press("Control+z")  # the square is the second element again
    wait(page, lambda: path.read_text() == BOARD)
    page.wait_for_selector("#side input[data-at='/scenes/0/canvas/elements/1/fill']:focus")
    page.fill("#side input[data-at$='/fill']", "#0000aa")
    wait(page, lambda: path.read_text() == BOARD.replace("#00aa00", "#0000aa"))
    assert page.inner_text("#side h2") == "Shape"


def test_two_quick_changes_of_two_things_are_both_saved(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.fill("#side input[data-at$='/fill']", "#0000aa")
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.fill("#side textarea", "Hola")
    both = BOARD.replace("#00aa00", "#0000aa").replace("Hello", "Hola")
    wait(page, lambda: path.read_text() == both)
    wait(page, lambda: has(page, (0, 0, 170)))
    assert page.locator("#notice").is_hidden()


def test_a_text_that_can_not_be_drawn_does_not_stop_other_changes(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.fill("#side textarea", "Hello {{name}}")
    wait(page, lambda: "{{name}}" in path.read_text())
    page.wait_for_selector("#notice:has-text('unresolved variable')")
    assert page.input_value("#side textarea") == "Hello {{name}}"
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.fill("#side input[data-at$='/fill']", "#0000aa")
    wait(page, lambda: "#0000aa" in path.read_text())
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    assert page.input_value("#side textarea") == "Hello {{name}}"
    page.fill("#side textarea", "Hola")
    both = BOARD.replace("#00aa00", "#0000aa").replace("Hello", '"Hola"')
    wait(page, lambda: path.read_text() == both)  # a colour is tried out before it is saved
    wait(page, lambda: has(page, (0, 0, 170)))
    wait(page, lambda: page.locator("#notice").is_hidden())


def test_a_change_that_goes_on_while_it_is_saved_makes_one_moment(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    one = "#side .number[title='Fade in'] input[type=number]"
    page.fill(one, "1.5")
    wait(page, lambda: "at: 1.5" in path.read_text())
    page.fill(one, "2.5")  # at once: the video of the first save is not there yet
    wait(page, lambda: "at: 2.5" in path.read_text())
    assert path.read_text().count("fade-in") == 1
    wait(page, lambda: page.input_value(one) == "2.5")

    slider = page.locator("#side .number[title='Fade in'] input[type=range]").first.bounding_box()
    assert slider is not None
    y = slider["y"] + slider["height"] / 2
    page.mouse.move(slider["x"] + slider["width"] / 2, y)
    page.mouse.down()
    before = path.read_text()
    for part in (0.6, 0.7, 0.8):
        page.mouse.move(slider["x"] + slider["width"] * part, y)
        page.wait_for_timeout(450)
    assert path.read_text() == before  # nothing is saved while it is held
    page.mouse.up()
    wait(page, lambda: path.read_text() != before)
    assert path.read_text().count("fade-in") == 1


def test_two_colours_of_the_whole_video_at_once_are_both_kept(
    window: Opened,  # noqa: F811
) -> None:
    page, _, path = window
    path.write_text(BOARD.replace("scenes:", "theme: calm\nscenes:", 1))
    page.wait_for_selector("#side input[type=color]")
    wells = page.locator("#side input[type=color]")
    wells.nth(0).fill("#123456")
    wells.nth(1).fill("#654321")
    wait(page, lambda: "#654321" in path.read_text() and "#123456" in path.read_text())


def test_a_quick_change_after_a_removal_reaches_its_own_element(
    window: Opened,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page, web, path = window
    third = (
        '        - {id: last, type: shape, kind: rect, at: [100, 300, 300, 200], fill: "#777777"}\n'
    )
    path.write_text(BOARD.replace("  - id: bye", third + "  - id: bye"))
    wait(page, lambda: has(page, (0x77, 0x77, 0x77)))
    live = web.app.live
    ready = live._ready

    def slow(path: Path, turn: int) -> None:
        time.sleep(1)
        ready(path, turn)

    monkeypatch.setattr(live, "_ready", slow)
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.keyboard.press("Delete")
    click(page, SHAPE)
    page.wait_for_selector("#side h2:text-is('Shape')")
    page.fill("#side input[data-at$='/fill']", "#0000aa")
    wait(page, lambda: "#0000aa" in path.read_text())
    assert "Hello" not in path.read_text() and "#777777" in path.read_text()
    assert '200], fill: "#0000aa"}' in path.read_text().split("id: last")[0]


def test_a_double_click_goes_to_the_words(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    box = page.locator(".picture").bounding_box()
    assert box is not None
    page.mouse.dblclick(box["x"] + HELLO[0] * box["width"], box["y"] + HELLO[1] * box["height"])
    page.wait_for_selector("#side textarea:focus")
    page.keyboard.type("Hola")
    wait(page, lambda: "Hola" in path.read_text() and "Hello" not in path.read_text())


def test_one_of_two_alike_stays_the_chosen_one(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    twin = "  - title: {text: Same}\n"
    path.write_text(BOARD + twin + twin)
    wait(page, lambda: page.locator("#scenes > div").count() == 4)
    page.locator("#scenes > div").nth(2).click()
    page.wait_for_selector("#side h2:text-is('Scene 3')")
    page.fill("#side textarea >> nth=0", "Other")
    wait(page, lambda: "Other" in path.read_text())
    page.keyboard.press("Escape")
    page.locator("#scenes > div").nth(2).click()
    page.wait_for_selector("#side h2:text-is('Scene 3')")
    page.click("#undo")
    wait(page, lambda: page.input_value("#side textarea >> nth=0") == "Same")
    page.click("#redo")
    wait(page, lambda: page.input_value("#side textarea >> nth=0") == "Other")
    assert page.inner_text("#side h2") == "Scene 3"


@pytest.mark.parametrize("part", ["all", "middle"])
def test_what_is_being_typed_stays_where_it_was_when_the_video_comes(
    window: Opened,  # noqa: F811
    part: str,
) -> None:
    """The controls are drawn anew with each video, also under the hand of the user."""
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.evaluate(
        """part => { window.box = document.querySelector('#side textarea'); box.focus();
        if (part === 'all') box.select(); else box.setSelectionRange(2, 3); }""",
        part,
    )
    path.write_text(BOARD.replace("#00aa00", "#0000aa"))  # another program, or the chat
    wait(page, lambda: page.evaluate("!box.isConnected"))
    page.keyboard.insert_text("Hola")
    new = "Hola" if part == "all" else "HeHolalo"
    both = BOARD.replace("#00aa00", "#0000aa").replace("Hello", new)
    wait(page, lambda: "Hello" not in path.read_text())
    assert path.read_text() == both


@pytest.mark.parametrize("how", ["marked", "emptied"])
def test_a_number_that_is_marked_is_replaced_after_the_video_comes(
    window: Opened,  # noqa: F811
    how: str,
) -> None:
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.evaluate(
        """how => { window.box = document.querySelector("#side input[type=number][data-key^=size]");
        box.focus(); box.select(); if (how === 'emptied') box.value = ''; }""",
        how,
    )
    path.write_text(BOARD.replace("#00aa00", "#0000aa"))  # another program, or the chat
    wait(page, lambda: page.evaluate("!box.isConnected"))
    page.keyboard.insert_text("70")
    wait(page, lambda: "size: 90" not in path.read_text())
    assert path.read_text() == BOARD.replace("#00aa00", "#0000aa").replace("size: 90", "size: 70")


def test_a_slider_keeps_the_keys_after_the_video_comes(window: Opened) -> None:  # noqa: F811
    page, _, path = window
    click(page, HELLO)
    page.wait_for_selector("#side h2:text-is('Text')")
    page.evaluate(
        "() => { window.box = document.querySelector('#side input[type=range]'); box.focus(); }"
    )
    new = BOARD.replace("#00aa00", "#0000aa")
    path.write_text(new)
    wait(page, lambda: page.evaluate("!box.isConnected"))
    assert page.evaluate("document.activeElement.type") == "range"
    page.keyboard.press("ArrowRight")
    wait(page, lambda: path.read_text() != new)

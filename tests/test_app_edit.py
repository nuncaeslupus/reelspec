"""Edits of one value in a storyboard's text (`reelspec.app.edit`)."""

import json
import os
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec.app.edit import DROP, EditError, apply
from reelspec.model import BoardError, parse_text

ROOT = Path(__file__).resolve().parents[1]
PARTS = 8  # so that the boards are shared out among pytest's workers
# REELSPEC_EVERY_EDIT=1 tries every place (some minutes)
PER_BOARD = (
    10**6 if os.environ.get("REELSPEC_EVERY_EDIT") else 12
)  # places tried in each board, picked with a fixed seed
VALUES: list[Any] = [
    'He said: "x # y", é 🎬\nand [more] {too}',
    "plain words",
    "yes",
    "#FF5D8F",
    40,
    2.5,
    [10, 20.5, 300, 100],
    {"id": "a b", "to": {"x": 1}},
    True,
]


def boards() -> list[Path]:
    found = []
    for folder in ("examples", "tests", "src/reelspec/examples"):
        for path in sorted((ROOT / folder).rglob("*")):
            if path.suffix in (".yaml", ".json") and path.stat().st_size < 200_000:
                found.append(path)
    return found


def as_json(path: Path, text: str, data: Any) -> tuple[Path, str, Any]:
    """The same board as a JSON file, as programs write them: `\\u` for what is not ASCII."""
    return path.with_suffix(".json"), json.dumps(data, indent=2, default=str), data


def read(path: Path) -> tuple[str, Any] | None:
    try:
        text = path.read_bytes().decode("utf-8")
        data = parse_text(text, path.name)
    except (BoardError, UnicodeDecodeError):
        return None
    return (text, data) if isinstance(data, dict) and "scenes" in data else None


def places(node: Any, path: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    out = [path] if path else []
    items: list[tuple[Any, Any]] = []
    if isinstance(node, dict):
        items = list(node.items())
    elif isinstance(node, list):
        items = list(enumerate(node))
    for key, value in items:
        out += places(value, (*path, str(key)))
    return out


def pointer(path: tuple[str, ...]) -> str:
    return "".join("/" + p.replace("~", "~0").replace("/", "~1") for p in path)


def expected(data: Any, path: tuple[str, ...], value: Any) -> Any:
    data = json.loads(json.dumps(data))
    node = data
    for key in path[:-1]:
        node = node[int(key)] if isinstance(node, list) else node[key]
    last: Any = path[-1]
    if last == "-":
        node.append(value)
        return data
    last = int(last) if isinstance(node, list) else last
    if value is DROP:
        del node[last]
    else:
        node[last] = value
    return data


def comments(text: str) -> Counter[str]:
    """Every comment, whole lines and ends of lines, but those with a quote or a bracket: they
    may be part of a text."""
    return Counter(re.findall(r"(?m)(?:^|\s)(#[^\"'}\]\n]*)$", text))


def own_text(text: str, name: str, spot: tuple[str, ...]) -> str:
    """The lines of the value at `spot`, up to the next one."""
    if name.endswith(".json"):
        return ""
    node: Any = yaml.compose(text)
    first = 0
    for key in spot:
        if isinstance(node, yaml.SequenceNode):
            node = node.value[int(key)]
            first = node.start_mark.index
        else:
            found = [pair for pair in node.value if pair[0].value == key]
            if not found:
                return ""
            first, node = found[-1][0].start_mark.index, found[-1][1]
    start = text.rfind("\n", 0, first) + 1
    end = text.find("\n", max(node.end_mark.index - 1, node.start_mark.index))
    return text[start : end if end >= 0 else len(text)]


@pytest.mark.parametrize("part", range(PARTS))
def test_edit_every_value_keeps_the_rest(part: int) -> None:
    """Over every example and test board: the new text reads as the old with that one change,
    and keeps its comment lines. An edit may be refused only where the file shares values."""
    pick = random.Random(part)
    done, refused, damaged = 0, [], []
    for path in boards()[part::PARTS]:
        got = read(path)
        if got is None:
            continue
        text, data = got
        if pick.random() < 0.25 or path.suffix == ".json":
            path, text, data = as_json(path, text, data)
            data = parse_text(text, path.name)
        shares = path.suffix != ".json" and re.search(r"[&*]\w", text) is not None
        spots = places(data)
        most = min(PER_BOARD, 25) if len(text) > 60_000 else PER_BOARD  # a second for each
        for spot in pick.sample(spots, min(most, len(spots))):
            node: Any = data
            for key in spot:
                node = node[int(key)] if isinstance(node, list) else node[key]
            jobs: list[tuple[tuple[str, ...], Any]] = [(spot, pick.choice(VALUES)), (spot, DROP)]
            if isinstance(node, dict):
                jobs.append(((*spot, "new key"), pick.choice(VALUES)))
            if isinstance(node, list):
                jobs.append(((*spot, "-"), pick.choice(VALUES)))
            for where, value in jobs:
                label = f"{path.relative_to(ROOT)} {pointer(where)} = {value!r}"
                try:
                    new = apply(text, [(pointer(where), value)], path.name)
                except EditError:
                    if not shares:
                        refused.append(label)
                    continue
                done += 1
                same = parse_text(new, path.name) == expected(data, where, value)
                gone = comments(text) - comments(new)
                if where == spot:  # what is in the old value, or beside it, may go with it
                    gone -= comments(own_text(text, path.name, spot))
                kept = not gone
                if not same or not kept:
                    damaged.append(label)
    assert damaged == []
    assert refused == []
    assert done > 100


BOARD = """\
# My video
version: 1   # the format
title: 'Old'
theme: {name: clean, accent: "#fff"}  # look
scenes:
  - dur: 4  # seconds
    # the words
    canvas:
      elements:
        - {id: a, type: text, text: One}
        - id: b
          type: code
          code: |
            x = 1
            y = 2
      timeline: []
  - title: End
"""


@pytest.mark.parametrize(
    ("at", "value", "old", "new"),
    [
        ("/title", "New", "'Old'", '"New"'),
        ("/version", 2, "1   # the format", "2   # the format"),
        ("/theme/accent", "#0a0", '"#fff"', '"#0a0"'),
        ("/theme/name", "warm", "name: clean", "name: warm"),
        ("/theme/name", "no", "name: clean", 'name: "no"'),
        ("/theme/name", DROP, "{name: clean, accent", "{accent"),
        ("/theme/accent", DROP, ', accent: "#fff"}', "}"),
        ("/theme/tone", "dark", '"#fff"}', '"#fff", tone: dark}'),
        ("/scenes/0/dur", 5.5, "dur: 4  #", "dur: 5.5  #"),
        ("/scenes/1/dur", 3, "  - title: End\n", "  - title: End\n    dur: 3\n"),
        (
            "/scenes/0/canvas/timeline/-",
            {"at": 1, "target": "a", "action": "fade-in"},
            "timeline: []",
            "timeline: [{at: 1, target: a, action: fade-in}]",
        ),
        (
            "/scenes/0/canvas/elements/1/code",
            "z = 3\n\nw = 4\n",
            "x = 1\n            y = 2",
            "z = 3\n\n            w = 4",
        ),
        ("/scenes/0/canvas/elements/0", DROP, "        - {id: a, type: text, text: One}\n", ""),
        ("/scenes/-", {"title": "More"}, "  - title: End\n", "  - title: End\n  - {title: More}\n"),
    ],
)
def test_edit_changes_only_those_characters(at: str, value: Any, old: str, new: str) -> None:
    assert BOARD.count(old) == 1
    assert apply(BOARD, [(at, value)]) == BOARD.replace(old, new)


def test_edits_run_in_order_and_windows_line_ends_stay() -> None:
    text = BOARD.replace("\n", "\r\n")
    new = apply(text, [("/scenes/1/dur", 3), ("/scenes/1/dur", 4), ("/title", "é")])
    assert new == text.replace("title: End\r\n", "title: End\r\n    dur: 4\r\n").replace(
        "'Old'", '"é"'
    )


def test_same_value_is_no_edit() -> None:
    assert apply(BOARD, [("/title", "Old")]) == BOARD


def test_empty_value_and_file_without_last_line_end() -> None:
    assert apply("a:\nb: 1", [("/a", 2)]) == "a: 2\nb: 1"
    assert apply("a: 1", [("/b", 2)]) == "a: 1\nb: 2\n"


def test_json_stays_json() -> None:
    text = '{\n\t"title": "Old",\n\t"scenes": [{"dur": 1}]\n}\n'
    new = apply(text, [("/title", "plain"), ("/scenes/0/id", "x")], "b.json")
    assert new == text.replace('"Old"', '"plain"').replace('"dur": 1', '"dur": 1, "id": "x"')


def test_a_key_goes_into_json_with_emoji_in_a_yaml_file() -> None:
    board = {"title": "\U0001f600", "scenes": [{"title": {"text": "\U0001f600"}}]}
    text = apply(json.dumps(board), [("/scenes/0/dur", 3)], "b.yaml")
    board["scenes"][0]["dur"] = 3  # type: ignore[index]
    assert parse_text(text, "b.yaml") == board


def test_shared_value_is_refused_and_a_merged_one_overridden() -> None:
    shared = "a: &x {n: 1}\nb: *x\n"
    with pytest.raises(EditError, match="without changing more"):
        apply(shared, [("/b/n", 2)])
    merged = "a: &x {n: 1}\nb:\n  <<: *x\n  m: 1\n"
    assert parse_text(apply(merged, [("/b/n", 2)]), "b.yaml")["b"]["n"] == 2


@pytest.mark.parametrize("at", ["", "/nope/x", "/scenes/9/dur", "/scenes/01", "/title/x"])
def test_unknown_place_is_refused(at: str) -> None:
    with pytest.raises(EditError):
        apply(BOARD, [(at, 1)])


@pytest.mark.parametrize("text", ["a: [", "a: 1\nb: 2026-99-99"])
def test_unreadable_file_is_refused(text: str) -> None:
    with pytest.raises(EditError, match=r"board\.yaml can't be read"):
        apply(text, [("/a", 1)])


@pytest.mark.parametrize(
    "value", [float("nan"), float("inf"), "\ud83c", {1, 2}, [[{"a": float("-inf")}]]]
)
@pytest.mark.parametrize("name", ["b.yaml", "b.json"])
def test_value_no_file_can_hold_is_refused(value: Any, name: str) -> None:
    with pytest.raises(EditError, match="can't be written"):
        apply('{"a": 1}', [("/a", value)], name)


def test_json_with_escapes_the_yaml_parser_refuses() -> None:
    text = '{"a": "\\ud83c\\udfac \x7f", "' + "k" * 1100 + '": [1, 2], "b": {}}'
    new = apply(text, [("/a", "x"), ("/b/c", None), ("/" + "k" * 1100 + "/0", DROP)], "b.json")
    assert json.loads(new) == {"a": "x", "k" * 1100: [2], "b": {"c": None}}


@pytest.mark.parametrize(
    ("text", "at", "value", "new"),
    [
        ("l: [\n  a, # about a\n  b\n]\n", "/l/1", DROP, "l: [\n  a # about a\n\n]\n"),
        ("l: [\n  a, # about a\n  b\n]\n", "/l/0", DROP, "l: [\n  # about a\n  b\n]\n"),
        ("l: [\n  a,\n  b\n]\n", "/l/0", DROP, "l: [\n  b\n]\n"),
        ("c: |  # why\n  x\n  y\nd: 1\n", "/c", "z", 'c: "z"  # why\nd: 1\n'),
        ("c: |  # why\n  x\nd: 1\n", "/c", "z\nw\n", "c: |  # why\n  z\n  w\nd: 1\n"),
        ("l:\n  -\n  - b\n", "/l/0", "a", "l:\n  - a\n  - b\n"),
        ("l:\n  -  # one - two\n    x: 1\n", "/l/-", "b", None),
        ("\ufeffa: 1\n", "/a", 2, "\ufeffa: 2\n"),
        ("l:\n- a\nb: 1\n", "/l/0", DROP, "l: []\nb: 1\n"),
    ],
)
def test_comments_and_odd_places(text: str, at: str, value: Any, new: str | None) -> None:
    new = new or text + "  - b\n"
    assert apply(text, [(at, value)]) == new


def test_key_without_a_colon_is_refused() -> None:
    with pytest.raises(EditError):
        apply("m: {a}\nn: 1\n", [("/m/a", 2)])


@pytest.mark.parametrize(
    ("text", "at", "value", "new"),
    [
        # what only the slow parser reads
        ('a: "\\ud83c\\udfac"\nb: 1\n', "/b", 2, 'a: "\\ud83c\\udfac"\nb: 2\n'),
        ("%YAML 1.3\n---\nb: 1\n", "/b", 2, "%YAML 1.3\n---\nb: 2\n"),
        # a list item or a mapping that ends in a `|` text
        (
            "s:\n  - id: a\n    code: |\n      x\n  - id: b\n",
            "/s/0",
            {"id": "z"},
            "s:\n  - {id: z}\n  - id: b\n",
        ),
        ("k:\n  a: |\n    x\n# note\nb: 1\n", "/k", [1], "k:\n  [1]\n# note\nb: 1\n"),
        ("k:\n  a: |\n    x\n", "/k", 1, "k:\n  1\n"),
        ("k:\n  - a: |\n      x\n\nb: 1\n", "/k/-", 2, "k:\n  - a: |\n      x\n  - 2\n\nb: 1\n"),
        # a list with an anchor or a tag
        ("l: &x\n  - a\n  # note b\n  - b\n", "/l/0", DROP, "l: &x\n  # note b\n  - b\n"),
        ("l: &x\n  - a\n  # note b\n  - b\n", "/l/1", DROP, "l: &x\n  - a\n  # note b\n"),
        ("l: !!seq # - no\n  - a\n  - b\n", "/l/-", "c", "l: !!seq # - no\n  - a\n  - b\n  - c\n"),
        # the only item in brackets with comments
        ("l: [ # about list\n  a\n]\n", "/l/0", DROP, "l: [ # about list\n  \n]\n"),
        ("m: {\n  # about k\n  k: 1, # x\n}\n", "/m/k", DROP, "m: {\n  # about k\n   # x\n}\n"),
        ("l: [a]\n", "/l/0", DROP, "l: []\n"),
        ("l: &x\n  # keep\n  - a\nb: 1\n", "/l/0", DROP, "l: &x\n  # keep\n  []\nb: 1\n"),
        ("m: !!map\n  # keep\n  k: 1\n", "/m/k", DROP, "m: !!map\n  # keep\n  {}\n"),
        # numbers
        ("a: 1\n", "/a", 1e-7, "a: 1.0e-07\n"),
        ("a: 1\n", "/a", 1.2345678901234566e-07, "a: 1.2345678901234566e-07\n"),
    ],
)
def test_rare_boards_change_too(text: str, at: str, value: Any, new: str) -> None:
    assert apply(text, [(at, value)]) == new


def test_large_numbers_in_json() -> None:
    assert apply('{"a": 1}', [("/a", 1e16)], "b.json") == '{"a": 1e+16}'


@pytest.mark.parametrize("bad", ["!!bool maybe", "!!timestamp x", "!!int ''", "2026-99-99"])
def test_a_file_the_parser_chokes_on_is_refused(bad: str) -> None:
    with pytest.raises(EditError):
        apply(f"a: 1\nb: {bad}\n", [("/a", 2)])


def test_half_an_emoji_as_a_key_is_refused() -> None:
    with pytest.raises(EditError):
        apply('{"a": 1}', [("/\ud83c", 2)], "b.json")


def test_a_value_too_deep_is_refused() -> None:
    deep: list[Any] = []
    for _ in range(900):
        deep = [deep]
    with pytest.raises(EditError):
        apply("a: 1\n", [("/a", deep)])

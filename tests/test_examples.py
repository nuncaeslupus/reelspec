import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from reelspec import model
from reelspec.cli import _describe, main
from reelspec.templates import TEMPLATES, Json, Template, build_schema

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "examples" / "readme-demo.yaml"
PACKAGED = ROOT / "src" / "reelspec" / "examples" / "readme-demo.yaml"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "reelspec", *args], capture_output=True, text=True, check=False
    )


def test_reference_example_is_short_and_clean() -> None:
    text = REFERENCE.read_text()
    assert len(text.splitlines()) <= 40
    board = yaml.safe_load(text)
    assert board["preset"] == "readme-gif"
    assert len(board["scenes"]) == 5
    assert run("check", str(REFERENCE), "--json").returncode == 0


def test_packaged_example_matches_reference() -> None:
    assert PACKAGED.read_text() == REFERENCE.read_text()


def test_describe_unknown_template_exits_2() -> None:
    result = run("describe", "nope")
    assert result.returncode == 2
    assert "nope" in result.stderr


def test_scenes_lists_every_template_with_docs(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scenes"]) == 0
    out = capsys.readouterr().out
    for name, tpl in TEMPLATES.items():
        assert f"{name}" in out and tpl.doc in out


def test_describe_json_lists_fields_types_defaults(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["describe", "chat", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["template"] == "chat"
    fields = {f["name"]: f for f in data["fields"]}
    assert fields["user"]["required"] is True
    assert fields["user"]["type"] == "string"
    assert fields["cps"]["required"] is False
    assert "default" in fields["cps"]
    assert {"dur", "transition", "id"} <= set(fields)


def test_describe_text(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["describe", "title"]) == 0
    out = capsys.readouterr().out
    assert "text" in out and "string" in out and "required" in out


def test_schema_prints_json_schema(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out) == build_schema()


def test_example_default_and_per_template(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["example"]) == 0
    assert capsys.readouterr().out == REFERENCE.read_text()
    for name in TEMPLATES:
        assert main(["example", name]) == 0
        board = yaml.safe_load(capsys.readouterr().out)
        assert model.validate(board) == [], name
        assert name in board["scenes"][0]


def test_example_unknown_exits_2() -> None:
    assert run("example", "nope").returncode == 2


def _fields(capsys: pytest.CaptureFixture[str], name: str) -> dict[str, dict[str, object]]:
    assert main(["describe", name, "--json"]) == 0
    return {f["name"]: f for f in json.loads(capsys.readouterr().out)["fields"]}


def test_describe_nested_fields_expanded(capsys: pytest.CaptureFixture[str]) -> None:
    fields = _fields(capsys, "board")
    assert fields["data"]["type"] == "string | {columns, steps, cards}"
    assert fields["data.steps[]"]["type"] == "string"
    assert fields["data.cards"]["type"] == "list[{id, title, stages, blocked?}]"
    assert fields["data.cards[].stages"]["type"] == "list[string]"
    assert fields["data.cards[].stages[]"]["type"] == "string"
    assert fields["data.cards[].blocked"]["required"] is False
    assert fields["data.cards[].id"]["required"] is True
    assert fields["data.cards[].blocked[]"]["required"] is False
    assert {"big.label", "items[].value"} <= set(_fields(capsys, "numbers"))
    assert main(["describe", "terminal"]) == 0
    out = capsys.readouterr().out
    assert "lines[].cmd: string" in out and "lines[].out: string" in out
    for name, tpl in TEMPLATES.items():  # every nested name hangs off a real top-level field
        tops = {n.split(".")[0].removesuffix("[]") for n in _fields(capsys, name)}
        assert tops <= set(tpl.schema["properties"]) | {"dur", "transition", "id"}


def test_describe_resolves_refs(capsys: pytest.CaptureFixture[str]) -> None:
    split = _fields(capsys, "split")
    assert split["result"]["type"] == "string | {html}"
    assert split["result.html"]["type"] == "string"
    assert split["code.file"]["type"] == "string"
    stack = _fields(capsys, "stack")
    assert stack["items[].code"]["type"] == "string | {file}"
    assert stack["items[].code.file"]["required"] is True
    assert stack["items[].result.html"]["type"] == "string"


def test_describe_merges_branch_types_and_lists() -> None:
    frag = {
        "anyOf": [
            {"type": "object", "properties": {"v": {"type": "string"}}, "required": ["v"]},
            {"type": "object", "properties": {"v": {"type": "number"}}},
            {"type": "object", "properties": {"v": {"type": "array", "items": REF_C}}},
            {"type": "object", "properties": {"r": {"$ref": "#/$defs/loop"}}},
        ]
    }
    defs = {
        "c": {"anyOf": [{"type": "string"}, {"type": "number"}]},
        "loop": {"type": "object", "properties": {"next": {"$ref": "#/$defs/loop"}}},
    }
    tpl = Template("t", "doc", 1.0, {"type": "object", "properties": {"x": frag}}, {})
    with patch.dict("reelspec.cli.DEFS", defs, clear=True):
        fields = _fields_of(tpl)
    assert fields["x.v"]["type"] == "string | number | list[string | number]"
    assert fields["x.v"]["required"] is True
    assert "x.r.next" in fields  # the cycle stops after one step
    assert not any(n.startswith("x.r.next.next") for n in fields)
    # a list field is always listed itself, then its items
    names = list(_fields_of(Template("t", "", 1.0, LISTS, {})))
    assert names[:5] == ["s", "s[]", "o", "o[].a", "dur"]


REF_C = {"$ref": "#/$defs/c"}
STR = {"type": "string"}
LISTS = {
    "type": "object",
    "properties": {
        "s": {"type": "array", "items": {"type": "string"}},
        "o": {"type": "array", "items": {"type": "object", "properties": {"a": STR}}},
    },
}


def _fields_of(tpl: Template) -> dict[str, Json]:
    return {f["name"]: f for f in _describe(tpl)["fields"]}


STORIES = ROOT / "examples" / "stories"
STORY_NAMES = ("growth-story", "product-launch", "team-intro", "investor-update")


def _at_keys(node: object) -> int:
    """`at` keys (pixel boxes) anywhere in the board, timeline entries aside (their `at` is
    a time, not a place)."""
    if isinstance(node, dict):
        own = int("at" in node)
        return own + sum(_at_keys(v) for k, v in node.items() if k != "timeline")
    if isinstance(node, list):
        return sum(_at_keys(v) for v in node)
    return 0


def test_story_examples_check_clean_and_use_no_at() -> None:
    """v0.7 T10: the four story boards place everything with containers, `layout: page`
    and relations (no `at`), and `check` finds nothing in them. The investor update holds
    a drawspec diagram, so it is checked only where the `drawspec` extra is installed."""
    import importlib.util

    paths = sorted(STORIES.glob("*.yaml"))
    assert {p.stem for p in paths} == set(STORY_NAMES)
    with_at = sum(_at_keys(yaml.safe_load(p.read_text())) for p in paths)
    print(f"story_examples_with_at == {with_at}")
    assert with_at == 0
    has_drawspec = importlib.util.find_spec("drawspec") is not None
    for path in paths:
        if path.stem == "investor-update" and not has_drawspec:
            continue
        result = run("check", str(path), "--json")
        assert result.returncode == 0, (path.name, result.stdout, result.stderr)
        assert json.loads(result.stdout)["findings"] == [], path.name


def test_logo_example_checks_clean() -> None:
    result = run("check", str(ROOT / "examples" / "logo" / "board.yaml"), "--json")
    assert result.returncode == 0, result.stdout + result.stderr

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from reelspec import model
from reelspec.cli import main
from reelspec.templates import TEMPLATES, build_schema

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
    # TODO(T9): switch to `reelspec check` finding nothing once the check verb exists.
    assert model.validate(board) == []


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

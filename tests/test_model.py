import json
import re
from pathlib import Path

import pytest

from reelspec.model import SCHEMA_PATH, BoardError, Finding, load, parse_text, validate
from reelspec.templates import TEMPLATES, build_schema

ROOT = Path(__file__).resolve().parents[1]
INVALID = ROOT / "examples" / "invalid"
LOAD_CODES = {"E-SCHEMA", "E-VERSION"}

VALID = """\
$schema: https://reelspec.dev/schema/v1/storyboard.json
version: 1
title: drawspec in 20 seconds
description: A prompt becomes a diagram, then the install command.
preset: readme-gif
theme: { accent: "#7c9cff", fonts: { heading: "Inter", code: "JetBrains Mono" } }
defaults: { transition: fade, pace_wpm: 180 }
scenes:
  - title: { text: drawspec, sub: Diagrams an agent can check }
  - terminal: { lines: [{ cmd: "pip install drawspec" }, { out: "done" }] }
  - outro: { text: Try it, cmd: "uvx drawspec", url: github.com/owner/drawspec }
"""


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _load_corpus() -> list[Path]:
    return sorted(p for p in INVALID.glob("*.yaml") if _expected(p)[0] in LOAD_CODES)


def _findings(path: Path) -> list[Finding]:
    with pytest.raises(BoardError) as excinfo:
        load(path)
    return excinfo.value.findings


@pytest.mark.parametrize("path", _load_corpus(), ids=lambda p: p.stem)
def test_load_invalid_field_reports_pointer_and_code(path: Path) -> None:
    code, pointer = _expected(path)
    found = [(f.code, f.pointer) for f in _findings(path)]
    assert found == [(code, pointer)]


def test_invalid_corpus_has_no_pointerless_schema_errors() -> None:
    corpus = _load_corpus()
    assert len(corpus) >= 10
    pointerless = [f for p in corpus for f in _findings(p) if not f.pointer]
    assert pointerless == []


def test_load_unknown_version_reports_e_version(tmp_path: Path) -> None:
    board = tmp_path / "b.json"
    board.write_text(json.dumps({"version": 2, "title": "x", "scenes": []}))
    findings = _findings(board)
    assert [(f.code, f.pointer, f.severity) for f in findings] == [
        ("E-VERSION", "/version", "error")
    ]


def test_load_valid_yaml_and_json(tmp_path: Path) -> None:
    yaml_board = tmp_path / "b.yaml"
    yaml_board.write_text(VALID)
    data = load(yaml_board)
    assert data["scenes"][1]["terminal"]["lines"][0] == {"cmd": "pip install drawspec"}
    json_board = tmp_path / "b.json"
    json_board.write_text(json.dumps(data))
    assert load(json_board) == data


def test_load_unparsable_file_reports_e_schema(tmp_path: Path) -> None:
    board = tmp_path / "b.yaml"
    board.write_text("version: 1\nscenes: [\n")
    assert [f.code for f in _findings(board)] == ["E-SCHEMA"]


def test_every_template_accepts_a_minimal_scene() -> None:
    for name, template in TEMPLATES.items():
        board = {"version": 1, "title": name, "scenes": [{name: template.example}]}
        assert validate(board) == [], name


def test_registry_has_the_13_v01_templates_and_7_canvas_presets() -> None:
    assert sorted(TEMPLATES) == sorted(
        ["title", "outro", "chat", "split", "terminal", "stack", "gallery"]
        + ["layers", "window", "zoom", "compare", "numbers", "board"]
        + ["steps", "features", "device", "quote", "diagram", "shot", "promo"]
    )
    for template in TEMPLATES.values():
        assert template.doc and "\n" not in template.doc
        assert template.anim > 0
        assert template.schema["type"] == "object"


def test_schema_file_matches_registry() -> None:
    assert json.loads(SCHEMA_PATH.read_text()) == build_schema()


def test_finding_to_dict_omits_unset_fields() -> None:
    finding = Finding("/scenes/0", "E-SCHEMA", "error", "bad")
    assert finding.to_dict() == {
        "pointer": "/scenes/0",
        "code": "E-SCHEMA",
        "severity": "error",
        "message": "bad",
    }
    assert Finding("/x", "E-OVERFLOW", "error", "m", locale="en", scene=2).to_dict()["scene"] == 2


def test_a_bare_number_as_a_key_and_a_bare_date_are_text() -> None:
    assert parse_text("{0: red, day: 2026-12-03}", "b.yaml") == {"0": "red", "day": "2026-12-03"}


def test_what_is_no_number_is_told() -> None:
    assert parse_text("[.nan, .inf, 1.5]", "b.yaml") == ["nan", "inf", 1.5]

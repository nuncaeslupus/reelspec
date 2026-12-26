"""Canvas model: schema keys, registries, "+s" times and the static canvas checks.

The element and action registries fill up with the runtime tasks; these tests register
fixture entries. The canvas defect boards in `examples/defects/canvas/` are written
against them (each starts with `# expect: CODE POINTER`).
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas
from reelspec.actions import ACTIONS, Action
from reelspec.checks.static import check_file, static_checks
from reelspec.cli import main
from reelspec.elements import ELEMENTS, Element
from reelspec.model import validate
from reelspec.templates import STR, TEMPLATES, obj

ROOT = Path(__file__).resolve().parents[1]
CANVAS_DEFECTS = ROOT / "examples" / "defects" / "canvas"
V01_EXAMPLES = [
    ROOT / "examples/readme-demo.yaml",
    *sorted((ROOT / "examples/clean").glob("*.yaml")),
]

FIXTURE_ELEMENTS = [
    Element("text", "A line of text.", obj(["text"], text=STR), ("fade-in", "pulse")),
    Element("shape", "A plain shape.", obj([], fill=STR), ("fade-in",)),
]
FIXTURE_ACTIONS = [
    Action("fade-in", "Fade in.", obj([]), 0.4),
    Action("pulse", "Pulse once.", obj([]), 0.6),
    Action("zoom-to", "Zoom the camera.", obj([], to=STR, scale={"type": "number"}), 0.9, True),
]


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for e in FIXTURE_ELEMENTS:
        monkeypatch.setitem(ELEMENTS, e.name, e)
    for a in FIXTURE_ACTIONS:
        monkeypatch.setitem(ACTIONS, a.name, a)
    yield


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _defects() -> list[Path]:
    return sorted(CANVAS_DEFECTS.glob("*.yaml"))


def canvas_static_defect_recall() -> float:
    """Share of canvas defect boards whose findings are exactly their expected one."""
    hits = [[(f.code, f.pointer) for f in check_file(p)] == [_expected(p)] for p in _defects()]
    return sum(hits) / len(hits)


@pytest.mark.usefixtures("registry")
@pytest.mark.parametrize("path", _defects(), ids=lambda p: p.name)
def test_canvas_defects_yield_exact_code_and_pointer(path: Path) -> None:
    assert [(f.code, f.pointer) for f in check_file(path)] == [_expected(path)]


@pytest.mark.usefixtures("registry")
def test_canvas_static_defect_recall_is_one() -> None:
    assert {_expected(p)[0] for p in _defects()} == canvas.CANVAS_CODES
    assert canvas_static_defect_recall() >= 1.0


CLEAN = {
    "version": 1,
    "title": "canvas",
    "scenes": [
        {
            "dur": 2,
            "canvas": {
                "size": [1080, 608],
                "elements": [
                    {"id": "hi", "type": "text", "text": "Hello", "at": [10, "50%", 200, 40]},
                    {"type": "shape", "fill": "#fff"},
                ],
                "timeline": [
                    {"at": 0, "target": "hi", "action": "fade-in"},
                    {"at": "+0.2", "target": "camera", "action": "zoom-to", "to": "hi"},
                ],
            },
        },
        {
            "title": {"text": "reelspec"},
            "overlays": {
                "elements": [{"id": "tag", "type": "text", "text": "New"}],
                "timeline": [
                    {"at": 0, "target": "/title/text", "action": "pulse"},
                    {"at": 0, "target": [0, 0, 10, 10], "action": "pulse"},
                    {"at": 0, "target": "tag", "action": "fade-in", "ease": "soft"},
                ],
            },
        },
        {"outro": {"text": "Try it"}, "overlays": [{"type": "text", "text": "Simulated"}]},
    ],
}


@pytest.mark.usefixtures("registry")
def test_clean_canvas_board_has_no_findings() -> None:
    assert validate(CLEAN) == []
    assert static_checks(CLEAN) == []


@pytest.mark.usefixtures("registry")
def test_element_and_action_fields_come_from_the_registries() -> None:
    board = {
        "version": 1,
        "title": "t",
        "scenes": [
            {
                "canvas": {
                    "elements": [{"id": "a", "type": "text", "colour": "red"}],
                    "timeline": [{"at": 0, "target": "a", "action": "fade-in", "speed": 2}],
                }
            }
        ],
    }
    pointers = {(f.code, f.pointer) for f in validate(board)}
    assert pointers == {
        ("E-SCHEMA", "/scenes/0/canvas/elements/0/text"),
        ("E-SCHEMA", "/scenes/0/canvas/elements/0/colour"),
        ("E-SCHEMA", "/scenes/0/canvas/timeline/0/speed"),
    }


def test_relative_at_resolves_after_previous_end() -> None:
    entries = [
        {"at": 0.4, "target": "a", "action": "x", "dur": 0.6},
        {"at": "+0.2", "target": "a", "action": "x", "dur": 0.5},
        {"at": "+0", "target": "a", "action": "x", "dur": 0},
    ]
    flat = [t for pair in canvas.resolve_at(entries) for t in pair]
    assert flat == pytest.approx([0.4, 1.0, 1.2, 1.7, 1.7, 1.7])


@pytest.mark.usefixtures("registry")
def test_relative_at_takes_the_action_default_dur() -> None:
    entries: list[dict[str, Any]] = [
        {"at": 0, "target": "a", "action": "pulse"},
        {"at": "+1", "target": "a", "action": "fade-in"},
    ]
    flat = [t for pair in canvas.resolve_at(entries) for t in pair]
    assert flat == pytest.approx([0, 0.6, 1.6, 2.0])
    assert canvas.anim({"canvas": {"elements": [], "timeline": entries}}) == pytest.approx(2.0)


@pytest.mark.parametrize("path", V01_EXAMPLES, ids=lambda p: p.name)
def test_v01_boards_still_validate(path: Path) -> None:
    assert check_file(path) == []


# v0.7 containers, the `quote` story element and the drawspec `diagram` element, named in the
# spec after templates: the scene key and the element `type` never meet, so these names are
# shared (and only these).
SHARED = {"stack", "split", "quote", "diagram"}


def test_names_unique_across_registries() -> None:
    by_kind = canvas.registry_names()
    names = [n for kind in by_kind.values() for n in kind]
    shared = {n for n in names if names.count(n) > 1}
    assert shared == SHARED
    assert all(set(by_kind["template"]) & set(by_kind["element"]) >= {n} for n in SHARED)
    assert by_kind["template"] == list(TEMPLATES)
    # frame elements are `frame-<name>`, never the bare template-like name
    assert not set(by_kind["element"]) & {"window", "terminal", "device", "browser"}


@pytest.mark.usefixtures("registry")
def test_fixture_names_do_not_clash_with_templates() -> None:
    names = [n for kind in canvas.registry_names().values() for n in kind]
    assert {n for n in names if names.count(n) > 1} == SHARED
    assert canvas.kind_of("pulse") == "action"
    assert canvas.kind_of("text") == "element"
    assert canvas.kind_of("title") == "template"
    assert canvas.kind_of("nope") is None


@pytest.mark.usefixtures("registry")
def test_scenes_kind_and_describe_any_name(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scenes", "--kind", "element"]) == 0
    out = capsys.readouterr().out
    names = [line.split()[0] for line in out.splitlines() if line.strip()]
    assert "text" in names and "A plain shape." in out and "title" not in names
    assert main(["scenes", "--kind", "action"]) == 0
    assert "zoom-to" in capsys.readouterr().out
    assert main(["describe", "text"]) == 0
    out = capsys.readouterr().out
    assert "text: A line of text." in out and "fade-in, pulse" in out
    assert main(["describe", "zoom-to"]) == 0
    out = capsys.readouterr().out
    assert "scale" in out and "camera" in out
    assert main(["describe", "nope"]) == 2


def test_describe_takes_several_names(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["describe", "element:text", "action:along"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("text: ") and "\nalong: " in out
    assert "  text: string  (required)" in out and "default: -" not in out
    assert "\n  at[]" not in out and "\n  id:" not in out  # said once, in the canvas guide
    assert main(["describe", "element:text", "action:along", "--json"]) == 0
    both = json.loads(capsys.readouterr().out)
    assert both["element:text"]["element"] == "text" and both["action:along"]["action"] == "along"
    assert main(["describe", "action:tick", "icon:house"]) == 0
    out = capsys.readouterr().out
    assert "takes no repeat" in out and '"name": "house"' in out
    assert main(["describe", "nope", "action:along"]) == 2
    got = capsys.readouterr()
    assert "'nope'" in got.err and got.out.startswith("along: ")


def test_scenes_default_lists_templates(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scenes"]) == 0
    default = capsys.readouterr().out
    assert main(["scenes", "--kind", "template"]) == 0
    assert capsys.readouterr().out == default

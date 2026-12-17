"""Canvas presets: templates defined as Python expansions to canvas scenes (spec §5,
"Templates and canvas presets"; `src/reelspec/canvas_presets/`).

Gate: `preset_templates_failing_check == 0`. A preset template fails if its example does
not expand to a schema-valid canvas scene, or `check` on it finds anything.
"""

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import model
from reelspec.checks.static import check_file
from reelspec.render import check
from reelspec.resolve import load_board
from reelspec.templates import CANVAS, TEMPLATES

PRESETS = ("steps", "features", "device", "quote")
EXAMPLES: dict[str, Any] = {
    "steps": {
        "title": "Three steps to a checked video",
        "items": [
            {"title": "Write the storyboard", "text": "YAML, one scene per idea"},
            {"title": "Run check", "text": "Every finding points at a field"},
            "Render the GIF",
        ],
    },
    "features": {
        "title": "Why reelspec",
        "items": [
            {"title": "Checked", "text": "Overflow and contrast caught", "icon": "check"},
            {"title": "Deterministic", "text": "Same board, same frames", "icon": "clock"},
            {"title": "Agent-ready", "text": "JSON findings with pointers", "icon": "user"},
        ],
    },
    "device": {"screen": "shot.png", "title": "On your phone", "text": "The same board, any size"},
    "quote": {"text": "It caught the overflow first.", "author": "A user", "role": "Docs lead"},
}  # fmt: skip


def _write(tmp_path: Path, scenes: list[Any], **header: Any) -> Path:
    Image.new("RGB", (390, 844), "#2255cc").save(tmp_path / "shot.png")
    path = tmp_path / "board.yaml"
    board = {"version": 1, "title": "presets", **header, "scenes": scenes}
    path.write_text(yaml.safe_dump(board, sort_keys=False))
    return path


def test_presets_are_registered_templates() -> None:
    for name in PRESETS:
        assert TEMPLATES[name].expand is not None, name
        assert (
            model.validate({"version": 1, "title": "t", "scenes": [{name: EXAMPLES[name]}]}) == []
        )


@pytest.mark.parametrize("name", PRESETS)
def test_preset_templates_expand_and_check_clean(name: str, tmp_path: Path) -> None:
    path = _write(tmp_path, [{name: EXAMPLES[name]}])
    resolved = load_board(path)
    assert resolved.ok, resolved.findings
    (scene,) = resolved.board["scenes"]
    assert CANVAS in scene and name not in scene
    plain = {k: v for k, v in scene.items() if not k.startswith("_")}
    raw = model.parse(path)
    assert model.validate({**raw, "scenes": [{**plain, CANVAS: _unresolved(plain[CANVAS])}]}) == []
    out = check(path)
    assert out.findings == [], [f.to_dict() for f in out.findings]
    assert out.total > 1.0


def _unresolved(canvas: Any) -> Any:
    """The canvas without what resolve adds (inlined assets, resolved skins)."""
    els = [
        {k: ("shot.png" if k == "src" else v) for k, v in el.items() if not k.startswith("_")}
        for el in canvas["elements"]
    ]
    return {**canvas, "elements": els}


def test_preset_template_pointer_maps_to_source_field(tmp_path: Path) -> None:
    long = " ".join(["An unusually long quotation that keeps going"] * 30)
    scenes = [
        {"quote": {"text": long, "author": "A user"}},
        {"steps": {"items": ["One", "Two"]}, "dur": 0.5},
    ]
    out = check(_write(tmp_path, scenes))
    got = {(f.code, f.pointer) for f in out.findings}
    assert ("E-OVERFLOW", "/scenes/0/quote/text") in got
    assert ("E-TIMELINE", "/scenes/1/dur") in got
    device = [{"device": {"screen": "missing.png", "skin": "no-such-skin"}}]
    static = {(f.code, f.pointer) for f in check_file(_write(tmp_path, device))}
    assert static == {("E-ASSET", "/scenes/0/device/screen"), ("E-SKIN", "/scenes/0/device/skin")}
    assert not [p for _, p in got | static if "/canvas" in p], got | static


def test_overlay_targets_a_preset_field(tmp_path: Path) -> None:
    overlay: dict[str, Any] = {
        "elements": [{"id": "hl", "type": "highlight", "target": "/steps/items/1"}],
        "timeline": [{"at": 0.5, "target": "/steps/title", "action": "pulse"}],
    }
    good = {"steps": {"title": "Go", "items": ["One", "Two"]}, "overlays": overlay}
    assert check_file(_write(tmp_path, [good])) == []
    bad = {
        **good,
        "overlays": {**overlay, "elements": [{**overlay["elements"][0], "target": "/steps/nope"}]},
    }
    findings = check_file(_write(tmp_path, [bad]))
    assert [(f.code, f.pointer) for f in findings] == [
        ("E-TARGET", "/scenes/0/overlays/elements/0/target")
    ]


def test_preset_reading_time_counts_template_words(tmp_path: Path) -> None:
    from reelspec import timeline
    from reelspec.checks.static import default_anim

    board = load_board(_write(tmp_path, [{"quote": EXAMPLES["quote"]}])).board
    (scene,) = board["scenes"]
    tl = timeline.compute(board, [default_anim(scene)])
    assert tl.scenes[0].reading > 1.0


@pytest.mark.parametrize("first", ["reelspec.canvas_presets", "reelspec.canvas_presets.steps"])
def test_presets_import_in_any_order(first: str) -> None:
    code = f"import {first}; from reelspec.templates import TEMPLATES; assert 'steps' in TEMPLATES"
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def test_many_steps_report_overflow_not_negative_boxes(tmp_path: Path) -> None:
    items = [{"title": f"Step {k}", "text": "A line of detail"} for k in range(12)]
    canvas, _ = TEMPLATES["steps"].expand({"items": items})  # type: ignore[misc]
    assert all(min(el["at"][2:]) >= 0 for el in canvas["elements"] if len(el["at"]) == 4)
    out = check(_write(tmp_path, [{"steps": {"items": items, "every": 0.2}}]))
    got = {(f.code, f.pointer) for f in out.findings}
    assert ("E-OVERFLOW", "/scenes/0/steps/items/11/text") in got, got

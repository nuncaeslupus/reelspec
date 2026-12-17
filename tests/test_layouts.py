"""Template layout variants: every v0.1 template has at least two `layout:` variants, each
checks clean and draws a different frame, and the default leaves v0.1 frames unchanged."""

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from reelspec import render
from reelspec.layouts import LAYOUTS
from reelspec.templates import TEMPLATES

V01_TEMPLATES = (
    "title", "outro", "chat", "split", "terminal", "stack", "gallery", "layers", "window",
    "zoom", "compare", "numbers", "board",
)  # fmt: skip
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">'
    '<rect width="200" height="120" fill="#3355aa"/></svg>'
)
DATA = {
    "columns": ["todo", "done"],
    "steps": ["start", "ship"],
    "cards": [{"id": "T1", "title": "Write spec", "stages": ["todo", "done"]}],
}
# Optional text each template takes, so a variant's placement of it is checked too.
EXTRA = {"title": "Layouts", "caption": "One board, many looks", "sub": "A short subtitle"}
CASES = [(name, layout) for name in V01_TEMPLATES for layout in LAYOUTS.get(name, ())]


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("layout-assets")
    for name in ("out.svg", "a.svg"):
        (d / name).write_text(SVG)
    for name in ("b.png", "shot.png", "before.png", "after.png"):
        Image.new("RGB", (160, 100), "#2255cc").save(d / name)
    (d / "board.json").write_text(json.dumps(DATA))
    return d


def _board(base: Path, name: str, layout: str | None) -> Path:
    props = TEMPLATES[name].schema["properties"]
    fields = TEMPLATES[name].example | {k: v for k, v in EXTRA.items() if k in props}
    if layout is not None:
        fields["layout"] = layout
    board = {
        "version": 1,
        "title": name,
        "defaults": {"pace": "hold"},
        "scenes": [{name: fields, "dur": 10}],
    }
    path = base / f"{name}-{layout or 'none'}.yaml"
    path.write_text(json.dumps(board))
    return path


def _frame(base: Path, name: str, layout: str | None) -> str:
    path = _board(base, name, layout)
    dest = path.with_suffix(".png")
    out = render.still(path, 9.9, dest)
    assert out.outputs, out.findings
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def test_every_v01_template_has_two_layouts() -> None:
    short = [n for n in V01_TEMPLATES if len(LAYOUTS.get(n, ())) < 2]
    assert short == []
    for name, variants in LAYOUTS.items():
        assert TEMPLATES[name].schema["properties"]["layout"]["enum"] == list(variants)


@pytest.mark.parametrize(("name", "layout"), CASES, ids=[f"{n}-{v}" for n, v in CASES])
def test_every_layout_variant_checks_clean(name: str, layout: str, base: Path) -> None:
    out = render.check(_board(base, name, layout))
    assert [(f.code, f.pointer, f.message) for f in out.findings] == []


def test_unknown_layout_is_a_schema_error(base: Path) -> None:
    out = render.check(_board(base, "title", "diagonal"))
    assert [f.code for f in out.findings] == ["E-SCHEMA"]


@pytest.mark.parametrize("name", V01_TEMPLATES)
def test_layout_variants_draw_distinct_frames(name: str, base: Path) -> None:
    hashes = [_frame(base, name, layout) for layout in LAYOUTS[name]]
    assert len(set(hashes)) == len(hashes)


@pytest.mark.parametrize("name", V01_TEMPLATES)
def test_default_layout_keeps_v01_frames(name: str, base: Path) -> None:
    """Naming the default layout draws the same frame as naming none (the v0.1 frame)."""
    assert _frame(base, name, LAYOUTS[name][0]) == _frame(base, name, None)

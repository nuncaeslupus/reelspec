"""Discovery (v0.6 R44): `options`, `options --json`, `tune`, `new` and `looks`.

Gate: `options_tokens <= 2500`: the whole catalogue as `reelspec options` prints it. Tokens are
estimated as the larger of characters / 4 and the count of words and punctuation marks, so the
estimate does not undercount short names and symbols.
"""

import json
import math
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import backgrounds, catalog, cli, palettes, plugins, render, resolvers, typesets
from reelspec.actions import ACTIONS
from reelspec.backgrounds import BACKGROUNDS
from reelspec.canvas import registry_names
from reelspec.elements import ELEMENTS
from reelspec.presets import load_presets
from reelspec.resolve import resolve
from reelspec.templates import TRANSITIONS

FIXTURES = Path(__file__).resolve().parent / "fixtures"
BOARD = {
    "version": 1,
    "title": "Tune me",
    "theme": {"name": "clean", "palette": "teal"},
    "scenes": [{"title": {"text": "Hello"}}],
}


@pytest.fixture(autouse=True)
def restore() -> Iterator[None]:
    """Plugins change process-wide registries: put every one back after each test."""
    dicts: list[dict[Any, Any]] = [
        ELEMENTS, ACTIONS, BACKGROUNDS, resolvers.RESOLVERS, load_presets(),
        plugins.CHECKS, plugins.OWNERS, plugins.LOADED,
    ]  # fmt: skip
    lists: list[list[Any]] = [
        plugins.LISTED, TRANSITIONS, plugins.SCRIPTS, backgrounds.FIELDS["type"]["enum"],
    ]  # fmt: skip
    saved = [dict(d) for d in dicts], [list(x) for x in lists], set(sys.modules)
    yield
    for d, old in zip(dicts, saved[0], strict=True):
        d.clear()
        d.update(old)
    for x, prev in zip(lists, saved[1], strict=True):
        x[:] = prev
    for name in set(sys.modules) - saved[2]:
        if name.startswith("reelspec_plugin_"):
            del sys.modules[name]


def tokens(text: str) -> int:
    return max(math.ceil(len(text) / 4), len(re.findall(r"\w+|[^\w\s]", text)))


def _out(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    assert cli.main(list(argv)) == 0
    return capsys.readouterr().out


def _board(tmp_path: Path, board: dict[str, Any]) -> Path:
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(board), encoding="utf-8")
    return path


def test_options_full_catalogue_under_2500_tokens(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    text = _out(capsys, "options")
    used = tokens(text)
    print(f"options_tokens = {used} ({len(text)} chars, {len(text.splitlines())} lines)")
    assert used <= 2500
    names = [
        *registry_names()["theme"],
        *palettes.builtin_names(),
        *typesets.builtin_names(),
        *BACKGROUNDS,
        *registry_names()["skin"],
    ]
    missing = [n for n in names if not re.search(rf"(^|[ ,]){re.escape(n)}( —|,|$)", text, re.M)]
    assert missing == []
    for part in catalog.PARTS:
        assert re.search(rf"^{part}[ :(]", text, re.M), part
    assert "reelspec new theme|palette|background|skin|typeset|element|action NAME" in text


def test_options_part_lists_its_knobs_with_range_default_and_doc(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = _out(capsys, "options", "background")
    assert "  cycle: 0-1 (0) — Colour shift" in text
    assert "  center: list of number — [x, y]" in text
    assert "add your own: reelspec new background NAME" in text
    theme = _out(capsys, "options", "theme")
    assert "  tone: light|dark — " in theme and "  energy: 0-1 — Moves motion.speed." in theme
    skin = _out(capsys, "options", "skin")
    assert "knobs (window):" in skin and "  radius: 0-" in skin
    assert "  scale: 0.8-1.4 — Heading size multiplier." in _out(capsys, "options", "type")


def test_options_json_lists_every_part_with_sources(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(FIXTURES / "project_parts")
    data = json.loads(_out(capsys, "options", "--json"))
    assert list(data["parts"]) == list(catalog.PARTS)
    palette = {e["name"]: e for e in data["parts"]["palette"]["entries"]}
    assert palette["corporate"]["source"] == "project palettes/corporate.yaml"
    assert palette["berry"]["source"] == "built-in" and palette["berry"]["tags"]
    assert palette["ocean"]["source"] == "project palettes/ocean.yaml"  # shadows the built-in
    knob = data["parts"]["background"]["knobs"]["every type"]["intensity"]
    assert knob == {
        "type": "number",
        "range": [0, 1],
        "default": 1,
        "doc": "Pattern strength over the base colour (0: base only).",
    }
    monkeypatch.chdir(FIXTURES / "plugin_pkg")
    data = json.loads(_out(capsys, "options", "element", "--json"))
    ticket = next(e for e in data["parts"]["element"]["entries"] if e["name"] == "ticket")
    assert ticket["source"] == str(FIXTURES / "plugin_pkg" / "ticketing")
    assert "element (87): ticket, `options element`" in _out(capsys, "options")


def test_tune_board_under_600_tokens_lists_three_alternatives_per_part(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = _out(capsys, "tune", str(_board(tmp_path, BOARD)))
    used = tokens(text)
    print(f"tune_tokens = {used}")
    assert used <= 600
    cat = catalog.catalogue(tmp_path)
    lines = {line.split(":")[0]: line for line in text.splitlines()}
    assert lines["theme"].startswith("theme: clean (built-in); try ")
    assert lines["palette"].startswith("palette: teal (board); try ")
    assert lines["type"].startswith("type: grotesk (theme clean); try ")
    for part in catalog.TUNED:
        alts = re.search(r"; try ([^;]+);", lines[part])
        assert alts is not None, lines[part]
        names = alts.group(1).split(", ")
        assert len(names) == 3 and all(cat[part].get(n) for n in names), lines[part]
    assert "add your own: reelspec new palette NAME" in lines["palette"]
    assert len(lines["dials"].split("; ")) == 3


def test_tune_nearest_prefers_shared_tags() -> None:
    cat = catalog.catalogue(Path("."))
    alts = catalog.nearest(cat["palette"], "ocean", set(palettes.builtin("ocean")["tags"]))
    shared = {n for n in alts if {"calm", "corporate"} & set(palettes.builtin(n)["tags"])}
    assert shared == set(alts), alts


def test_new_palette_skeleton_passes_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["new", "palette", "brand", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == "use: theme: { palette: brand }"
    assert (tmp_path / "reelspec.toml").is_file()
    written = tmp_path / "reelspec" / "palettes" / "brand.yaml"
    entry = yaml.safe_load(written.read_text())["brand"]
    assert entry["primary"] == palettes.builtin(palettes.builtin_names()[0])["primary"]
    board = _board(tmp_path, {**BOARD, "theme": {"name": "clean", "palette": "brand"}})
    out = render.check(board)
    assert out.errors == [], out.findings
    assert cli.main(["new", "palette", "brand", "--root", str(tmp_path)]) == 2  # never overwrites


@pytest.mark.parametrize("kind", catalog.NEW_KINDS)
def test_new_every_kind_loads_clean_and_is_listed(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["new", kind, "mine", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    uses: dict[str, dict[str, Any]] = {
        "theme": {"theme": "mine"},
        "palette": {"theme": {"palette": "mine"}},
        "skin": {
            "scenes": [
                {"canvas": {"elements": [{"type": "frame-window", "id": "w", "skin": "mine"}]}}
            ]
        },
        "element": {
            "scenes": [{"canvas": {"elements": [{"type": "mine", "id": "m", "text": "Hi"}]}}]
        },
        "action": {
            "scenes": [
                {
                    "canvas": {
                        "elements": [{"type": "text", "id": "t", "text": "Hi"}],
                        "timeline": [{"at": 0.2, "target": "t", "action": "mine"}],
                    }
                }
            ]
        },
    }
    monkeypatch.chdir(tmp_path)
    found = plugins.load(tmp_path)
    assert found == []
    out = resolve({**BOARD, **uses.get(kind, {})}, tmp_path)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    part = "type" if kind == "typeset" else kind
    listed = json.loads(_out(capsys, "options", part, "--json"))["parts"][part]["entries"]
    assert any(e["name"] == "mine" and e["source"] != "built-in" for e in listed)


def test_new_refuses_bad_and_builtin_names(tmp_path: Path) -> None:
    assert cli.main(["new", "element", "text", "--root", str(tmp_path)]) == 2
    assert cli.main(["new", "theme", "Bad Name", "--root", str(tmp_path)]) == 2


@pytest.mark.parametrize("sub", ["../../escape", "/tmp/escape", "5"])
def test_new_keeps_parts_dir_inside_the_project(
    sub: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    value = sub if sub == "5" else f'"{sub}"'
    (root / "reelspec.toml").write_text(f"[parts]\ndir = {value}\n", encoding="utf-8")
    assert cli.main(["new", "palette", "brand", "--root", str(root)]) == 2
    assert "[parts] dir" in capsys.readouterr().err
    assert not list(tmp_path.rglob("brand.yaml"))
    assert not Path("/tmp/escape/palettes/brand.yaml").exists()


@pytest.mark.parametrize("theme", [5, ["clean"]])
def test_tune_rejects_a_theme_that_is_not_a_name_or_mapping(
    theme: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["tune", str(_board(tmp_path, {**BOARD, "theme": theme}))]) == 2
    assert "theme must be a name or a mapping" in capsys.readouterr().err


def test_looks_sheet_has_a_tile_per_theme_and_dial_value(tmp_path: Path) -> None:
    board = _board(tmp_path, BOARD)
    tiles = catalog.look_tiles(BOARD, tmp_path, [], [])
    assert [label for label, _ in tiles][0] == "clean" and len(tiles) == 4
    sheet = tmp_path / "looks.png"
    argv = ["looks", str(board), "-o", str(sheet), "--themes", "clean,calm", "--dial", "energy=0,1"]
    assert cli.main(argv) == 0
    with Image.open(sheet) as img:
        assert img.width > 0
    pairs = catalog.look_tiles(BOARD, tmp_path, ["clean", "calm"], ["energy=0,1"])
    labels = [label for label, _ in pairs]
    assert labels == ["clean energy=0.0", "clean energy=1.0", "calm energy=0.0", "calm energy=1.0"]


def test_options_lists_v07_names_under_cap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Containers, relations, media knobs and story elements are named in the whole listing
    (and under `board` in JSON), and the listing stays under the cap."""
    monkeypatch.chdir(tmp_path)
    text = _out(capsys, "options")
    board = json.loads(_out(capsys, "options", "--json"))["board"]
    used = tokens(text)
    print(f"options_tokens = {used} ({len(text)} chars)")
    assert used <= 2500
    want = {
        "layout": ["stack", "row", "grid", "page"],
        "containers": ["stack", "row", "grid", "split", "overlay", "center"],
        "relations": ["below", "above", "beside", "near", "align"],
        "media": ["fit", "focal", "kenburns", "tint"],
        "story": [
            *("kpi", "growth", "timeline", "quote", "team", "logo-wall", "feature-grid"),
            *("before-after", "cta", "diagram"),
        ],
    }
    assert {k: v["names"] for k, v in board.items()} == want
    for key, names in want.items():
        assert re.search(rf"^{key}: {re.escape(', '.join(names))} — ", text, re.M), key
    for name in [*want["containers"], *want["story"]]:
        assert name in ELEMENTS, name
    for knob in [*want["media"], *catalog.VIDEO_KNOBS]:
        assert knob in ELEMENTS["video"].schema["properties"], knob
    for key in catalog.CONTAINER_KEYS:
        assert key in ELEMENTS["row"].schema["properties"], key


STORY = catalog.BOARD["story"][1]
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40"/></svg>'


@pytest.mark.parametrize("name", [*catalog.BOARD["containers"][1], *STORY])
def test_describe_kpi_has_example_that_checks(
    name: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every v0.7 element (`kpi` first among the story ones) describes its fields, how it is
    placed, and an example that passes `check` on a laid-out canvas."""
    if name == "diagram":
        pytest.importorskip("drawspec")
    monkeypatch.chdir(tmp_path)
    info = json.loads(_out(capsys, "describe", f"element:{name}", "--json"))
    assert info["element"] == name
    assert {"below", "slot", "in"} <= set(info["place"])
    example = info["example"]
    assert example and example["type"] == name
    board = {
        "version": 1,
        "title": "t",
        "preset": "readme-mp4",
        "scenes": [{"canvas": {"size": [1920, 1080], "layout": "stack", "elements": [example]}}],
    }
    for picture in re.findall(r'"([\w-]+\.(?:png|jpg|svg))"', json.dumps(example)):
        if picture.endswith(".svg"):
            (tmp_path / picture).write_text(SVG, encoding="utf-8")
        else:
            Image.new("RGB", (64, 48), "gray").save(tmp_path / picture)
    cli.main(["check", str(_board(tmp_path, board))])
    errors = [line for line in capsys.readouterr().err.splitlines() if line.startswith("error")]
    assert errors == []


@pytest.mark.parametrize("name", ["quote", "stack", "split", "diagram"])
def test_describe_shared_name_points_at_the_element(
    name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A name that is a template and an element: the bare name is the template and names
    `element:NAME`; the prefix picks either; an unknown prefixed name is unknown."""
    bare = json.loads(_out(capsys, "describe", name, "--json"))
    assert bare["template"] == name and bare["also"] == [f"element:{name}"]
    assert f"also: `reelspec describe element:{name}`" in _out(capsys, "describe", name)
    assert json.loads(_out(capsys, "describe", f"element:{name}", "--json"))["element"] == name
    picked = json.loads(_out(capsys, "describe", f"template:{name}", "--json"))
    assert picked["template"] == name and "also" not in picked
    assert cli.main(["describe", "element:no-such"]) == 2
    assert cli.main(["describe", "action:quote"]) == 2

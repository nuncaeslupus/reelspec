"""Project parts (v0.6 R42): `reelspec.toml` discovery, data parts of every kind, `I-SHADOW`,
safe YAML only, and no unlisted Python ever imported.

Gate: `fixture_data_parts_missing == 0`: the fixture project (`tests/fixtures/project_parts/`)
holds a part of every kind and the registry loads each of them.
"""

import sys
from pathlib import Path
from typing import Any

import yaml

from reelspec import palettes, parts
from reelspec.model import Finding
from reelspec.resolve import resolve

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "project_parts"


def _board(base: Path) -> dict[str, Any]:
    board: dict[str, Any] = yaml.safe_load((base / "board.yaml").read_text())
    return board


def _errors(found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.severity == "error"]


def test_parts_fixture_has_a_data_part_of_every_kind() -> None:
    project = parts.load_project(FIXTURE)
    assert _errors(project.findings) == [], project.findings
    missing = [k for k in parts.KINDS if not project.names(k)]
    print(f"fixture_data_parts_missing == {len(missing)} {missing}")
    assert missing == []
    logo, corporate = project.get("media", "logo.svg"), project.get("palette", "corporate")
    assert logo is not None and logo.entry == {"path": "media/logo.svg"}
    assert corporate is not None and corporate.source == "project palettes/corporate.yaml"


def test_parts_project_folder_palette_and_theme_resolve(tmp_path: Path) -> None:
    out = resolve(_board(FIXTURE), FIXTURE)
    assert _errors(out.findings) == [], out.findings
    theme = out.board["theme"]
    corporate = yaml.safe_load((FIXTURE / "palettes" / "corporate.yaml").read_text())["corporate"]
    roles, _ = palettes.derive(corporate, "light")
    assert theme["radius"] == 22  # the project theme, over calm
    assert theme["bg"] == roles["bg"] and theme["accent"] == roles["accent"]
    looks = [f.message for f in out.findings if f.code == "I-LOOK"]
    assert any("theme house (project themes/house.yaml)" in m for m in looks), looks
    assert any("palette corporate (project palettes/corporate.yaml)" in m for m in looks), looks
    # from a board in a sub folder, the config is found in a parent directory
    sub = tmp_path / "repo" / "boards"
    sub.mkdir(parents=True)
    (tmp_path / "repo" / ".git").mkdir()
    (tmp_path / "repo" / "reelspec.toml").write_text("")
    themes = tmp_path / "repo" / "reelspec" / "themes"
    themes.mkdir(parents=True)
    (themes / "mine.yaml").write_text("mine: {extends: house2, radius: 3}\n")
    (themes / "house2.yaml").write_text("house2: {extends: calm, accent: '#123456'}\n")
    out = resolve({**_board(FIXTURE), "theme": "mine"}, sub)
    assert _errors(out.findings) == [], out.findings
    assert (out.board["theme"]["radius"], out.board["theme"]["accent"]) == (3, "#123456")


def test_parts_project_name_shadows_builtin_gives_i_shadow() -> None:
    board = {**_board(FIXTURE), "theme": {"name": "calm", "palette": "ocean"}}
    out = resolve(board, FIXTURE)
    assert _errors(out.findings) == [], out.findings
    shadows = [f for f in out.findings if f.code == "I-SHADOW"]
    assert [f.severity for f in shadows] == ["info"]
    assert "palette ocean" in shadows[0].message and "palettes/ocean.yaml" in shadows[0].message
    project_ocean = palettes.derive({"primary": "#7a1f5c"}, "light")[0]
    assert out.board["theme"]["accent"] == project_ocean["accent"]
    assert (
        project_ocean["accent"] != palettes.derive(palettes.builtin("ocean"), "light")[0]["accent"]
    )


def test_parts_unlisted_python_file_never_imported(tmp_path: Path) -> None:
    before = set(sys.modules)
    project = parts.load_project(FIXTURE)
    resolve(_board(FIXTURE), FIXTURE)
    assert not {m for m in set(sys.modules) - before if "rogue" in m or "unlisted" in m}
    assert project.plugin_paths == ()
    # safe YAML only: a Python tag is a finding, never run
    flag = tmp_path / "ran"
    (tmp_path / "reelspec.toml").write_text('[plugins]\npaths = ["plugins/x"]\n')
    pal = tmp_path / "reelspec" / "palettes"
    pal.mkdir(parents=True)
    (pal / "bad.yaml").write_text(
        f"bad: !!python/object/apply:os.system ['touch {flag}']\n", encoding="utf-8"
    )
    project = parts.load_project(tmp_path)
    assert not flag.exists()
    assert [f.code for f in project.findings] == ["E-PART"]
    assert "palettes/bad.yaml" in project.findings[0].message
    assert project.plugin_paths == (tmp_path / "plugins" / "x",)


def test_parts_config_errors_and_confinement(tmp_path: Path) -> None:
    (tmp_path / "reelspec.toml").write_text('[parts]\ndir = "../elsewhere"\n')
    found = parts.load_project(tmp_path).findings
    assert [f.code for f in found] == ["E-PART"] and "outside" in found[0].message
    (tmp_path / "reelspec.toml").write_text("[parts\n")
    found = parts.load_project(tmp_path).findings
    assert [f.code for f in found] == ["E-PART"] and "reelspec.toml" in found[0].message
    (tmp_path / "reelspec.toml").unlink()
    (tmp_path / ".git").mkdir()
    project = parts.load_project(tmp_path)
    assert project.config is None and project.findings == []


def test_parts_preset_size_has_an_upper_bound(tmp_path: Path) -> None:
    (tmp_path / "reelspec.toml").write_text("")
    folder = tmp_path / "reelspec" / "presets"
    folder.mkdir(parents=True)
    rest = "fps: 30, gif_width: 800, budget_bytes: 1000000, safe_area: [0, 0, 0, 0], outputs: [mp4]"
    board = {"version": 1, "title": "t", "preset": "wall", "scenes": [{"title": {"text": "Hi"}}]}
    for size, codes in (
        ("[4096, 4096]", []),
        ("[4097, 100]", [("E-PRESET", "/preset")]),
        ("[100, 0]", [("E-PRESET", "/preset")]),
    ):
        (folder / "wall.yaml").write_text(f"wall: {{size: {size}, {rest}}}\n")
        found = _errors(resolve(board, tmp_path).findings)
        assert [(f.code, f.pointer) for f in found] == codes, size
    assert "4096" in found[0].message

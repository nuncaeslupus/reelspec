"""`reelspec build`: render only boards whose input hash changed; the composite Action.

Gate: `unchanged_boards_rerendered == 0`: a second build over the same inputs renders nothing,
and changing one board renders that board alone.
"""

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

import reelspec
from reelspec import build
from reelspec.cli import main

ROOT = Path(__file__).resolve().parents[1]
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect fill="{}"/></svg>'


def _board(path: Path, text: str) -> Path:
    board = {"version": 1, "title": "t", "scenes": [{"title": {"text": text}, "dur": 0.4}]}
    path.write_text(json.dumps(board))
    return path


@needs_ffmpeg
def test_build_skips_unchanged_boards(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    a, b = _board(tmp_path / "a.json", "Alpha"), _board(tmp_path / "b.json", "Beta")
    manifest = Path(".reelspec/manifest.json")
    first = build.build([a, b], manifest, formats=("gif",))
    assert [r.rendered for r in first] == [True, True] and all(r.ok for r in first)
    saved = json.loads(manifest.read_text())
    assert saved["boards"]["a.json"]["outputs"] == ["a.gif"]
    assert saved["boards"]["b.json"]["hash"] == first[1].hash

    code = main(["build", "*.json", "--format", "gif", "--json"])
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert code == 0
    rerendered = sum(line["rendered"] for line in lines)
    print(f"unchanged_boards_rerendered={rerendered}")
    assert rerendered == 0
    assert [line["board"] for line in lines] == ["a.json", "b.json"]

    _board(b, "Beta 2")
    third = build.build([a, b], manifest, formats=("gif",))
    assert [r.rendered for r in third] == [False, True]
    assert json.loads(manifest.read_text())["boards"]["b.json"]["hash"] == third[1].hash

    (tmp_path / "a.gif").unlink()  # a missing output renders again
    assert [r.rendered for r in build.build([a, b], manifest, formats=("gif",))] == [True, False]


def test_hash_changes_with_asset_var_locale_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    board: dict[str, Any] = {
        "version": 1,
        "title": "t",
        "locales": ["en", "es"],
        "vars": {"name": {"value": "tabby"}},
        "defaults": {"bg": {"type": "image", "src": "pic.svg"}},
        "scenes": [{"title": {"text": "{{t.headline}}", "sub": "{{name}}"}}],
    }
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump(board))
    (tmp_path / "pic.svg").write_text(SVG.format("red"))
    (tmp_path / "i18n").mkdir()
    (tmp_path / "i18n" / "en.yaml").write_text("headline: Hello\n")
    (tmp_path / "i18n" / "es.yaml").write_text("headline: Hola\n")

    def digest(**kw: Any) -> str:
        return build.input_hash(path, **kw)

    base = digest(locale="en")
    assert digest(locale="en") == base  # stable
    assert digest(locale="es") != base
    assert digest(locale="en", variables={"name": "other"}) != base
    assert digest(locale="en", preset_name="instagram-square") != base
    assert digest(locale="en", formats=("mp4",)) != base

    (tmp_path / "pic.svg").write_text(SVG.format("blue"))
    asset = digest(locale="en")
    assert asset != base

    (tmp_path / "i18n" / "en.yaml").write_text("headline: Hi\n")
    i18n_changed = digest(locale="en")
    assert i18n_changed != asset

    monkeypatch.setattr(reelspec, "__version__", "9.9.9")
    version = digest(locale="en")
    assert version != i18n_changed

    path.write_text(yaml.safe_dump(board) + "# a comment\n")  # board bytes, same meaning
    assert digest(locale="en") != version


def test_action_yml_pins_every_uses_by_sha() -> None:
    action = yaml.safe_load((ROOT / "action.yml").read_text())
    assert action["runs"]["using"] == "composite"
    assert {"boards", "vars-file", "mode", "formats", "token"} <= set(action["inputs"])
    steps = action["runs"]["steps"]
    uses = [s["uses"] for s in steps if "uses" in s]
    assert uses, "the Action uses at least setup-uv"
    for ref in uses:
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), ref
    text = (ROOT / "action.yml").read_text()
    assert "[skip ci]" in text and "reelspec build" in text
    doc = (ROOT / "docs" / "action.md").read_text()
    workflow = yaml.safe_load(re.search(r"```yaml\n(.*?)```", doc, re.S)[1])  # type: ignore[index]
    assert "schedule" in workflow[True]  # YAML 1.1 reads the `on:` key as True
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            if "uses" in step and not step["uses"].startswith("./"):
                assert re.search(r"@[0-9a-f]{40}$", step["uses"]), step["uses"]
    assert "contents: write" in doc
    assert "<<REELSPEC_PATHS" not in text, "a fixed $GITHUB_OUTPUT delimiter is forgeable"
    assert "/dev/urandom" in text and "paths<<$d" in text


def test_board_glob_skips_i18n_and_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from reelspec.cli import _boards

    monkeypatch.chdir(tmp_path)
    for rel in ("promo/a.yaml", "promo/i18n/fr.yaml", "promo/.reelspec/x.yaml", "promo/s/b.yaml"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x: 1\n")
    assert _boards(["promo/**/*.yaml"]) == [Path("promo/a.yaml"), Path("promo/s/b.yaml")]


@needs_ffmpeg
def test_hash_includes_seed_for_style_auto(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from reelspec.autostyle import seeded

    plain = _board(tmp_path / "plain.json", "Same")
    auto = tmp_path / "auto.json"
    auto.write_text(json.dumps({**json.loads(plain.read_text()), "style": "auto"}))
    hashes = {}
    for seed in (1, 2):
        with seeded(seed):
            hashes[seed] = (build.input_hash(plain), build.input_hash(auto))
    assert hashes[1][0] == hashes[2][0], "a board without `style: auto` ignores the seed"
    assert hashes[1][1] != hashes[2][1]
    monkeypatch.chdir(tmp_path)
    assert main(["build", "auto.json", "--seed", "1", "--format", "gif", "--json"]) == 0
    line = json.loads(capsys.readouterr().out.splitlines()[0])
    with seeded(1):
        assert line["hash"] == build.input_hash(auto, formats=("gif",))

"""A project's links to files elsewhere on the computer are neither read nor written."""

import json
from pathlib import Path
from typing import Any

import pytest

from reelspec import fonts, i18n, kits, resolvers
from reelspec.build import build
from reelspec.parts import load_project
from reelspec.render import UsageError
from reelspec.resolve import resolve

SECRET = "house:\n  a: private\n"


@pytest.fixture
def private(tmp_path: Path) -> Path:
    path = tmp_path / "private.yaml"
    path.write_text(SECRET)
    return path


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    (root / "reelspec.toml").write_text("")
    return root


def _link(path: Path, to: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(to)


def test_a_linked_strings_file(project: Path, private: Path) -> None:
    _link(project / "i18n" / "en.yaml", private)
    scenes = [{"title": {"text": "{{t.house.a}}"}}]
    raw: dict[str, Any] = {"version": 1, "title": "t", "locales": ["en"], "scenes": scenes}
    out = resolve(raw, project)
    assert "private" not in json.dumps(out.board)
    assert any("links outside" in f.message for f in out.findings)
    (project / "words.yaml").write_text("a: ours\n")  # a link inside the folder is fine
    (project / "i18n" / "en.yaml").unlink()
    _link(project / "i18n" / "en.yaml", project / "words.yaml")
    assert i18n.strings(project, "en") == ({"a": "ours"}, "")


def test_a_linked_part_and_a_linked_style(project: Path, private: Path) -> None:
    _link(project / "reelspec" / "themes" / "t.yaml", private)
    found = load_project(project)
    assert found.names("theme") == []
    assert [f.code for f in found.findings] == ["E-PART"]
    _link(project / "reelspec" / "kits" / "mine" / "kit.yaml", private)
    with pytest.raises(kits.KitError, match="links outside"):
        kits.load("mine", project)


def test_a_linked_lock_is_not_written(project: Path, private: Path) -> None:
    _link(project / fonts.LOCK_NAME, private)
    ref = {"heading": "google:Inter:400"}
    _, found = fonts.embed(ref, project, lambda *_: None, "offline")
    assert any("links outside" in f.message for f in found)
    with pytest.raises(fonts.FontError, match="links outside"):
        fonts.fallback("Inter", {65}, project, "offline")
    assert private.read_text() == SECRET


@pytest.mark.parametrize("name", [resolvers.CACHE, f"{resolvers.CACHE}.tmp"])
def test_a_linked_cache_is_not_written(name: str, project: Path, private: Path) -> None:
    _link(project / name, private)
    private.write_text('{"y": {"value": "private"}}')
    session = resolvers._Session(project, False, 60)
    assert session.cache() == {}
    session.cache()["x"] = {"value": 1}
    session._save()
    assert private.read_text() == '{"y": {"value": "private"}}'


@pytest.mark.parametrize("linked", ["manifest.json", ""])
def test_a_linked_manifest_is_not_used(linked: str, project: Path, private: Path) -> None:
    folder = project / ".reelspec"
    _link(folder / linked if linked else folder, private if linked else private.parent)
    with pytest.raises(UsageError, match="is a link"):
        build([], folder / "manifest.json")

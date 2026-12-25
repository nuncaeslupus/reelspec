"""A project's own plugins run only once its folder is trusted, and `reelspec.toml` is not
looked for where anyone may put files."""

import json
import os
from pathlib import Path

import pytest

from reelspec import cli, kits, plugins, trust
from reelspec.parts import find_config

BOARD = "version: 1\ntitle: t\nscenes: [{title: {text: Hello}}]\n"
PLUGIN = """from pathlib import Path
Path(__file__).with_name("ran").touch()
reelspec_api = 1


def reelspec_plugin(api):
    pass
"""


@pytest.fixture(autouse=True)
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setattr(Path, "home", lambda: folder)
    monkeypatch.delenv("REELSPEC_TRUST")
    return folder


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    (root / "videos").mkdir(parents=True)
    (root / "videos" / "b.yaml").write_text(BOARD)
    (root / "own.py").write_text(PLUGIN)
    (root / "reelspec.toml").write_text('[plugins]\npaths = ["own.py"]\n')
    return root


def test_no_verb_runs_a_plugin_of_a_folder_not_trusted(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    board = str(project / "videos" / "b.yaml")
    monkeypatch.chdir(project)
    for argv in (
        ["check", board],
        ["still", board, "--t", "0.5", "-o", str(project / "s.png")],
        ["scenes"],
        ["describe", "title"],
        ["schema"],
        ["options"],
        ["tune", board],
        ["kit", "list"],
    ):
        assert cli.main(argv) == 0, (argv, capsys.readouterr().err)
        err = capsys.readouterr().err
        assert (
            "W-TRUST" in err and f"`reelspec trust` once in {project}" in err and "own.py" in err
        ), argv
    assert not (project / "ran").exists()


def test_trust_is_asked_once_and_can_be_taken_back(
    project: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    board = str(project / "videos" / "b.yaml")
    assert cli.main(["trust", str(project / "videos")]) == 0  # its project is the folder above
    assert "own.py" in capsys.readouterr().err
    assert json.loads((home / ".reelspec" / "trusted.json").read_text()) == [str(project)]
    assert not (project / "ran").exists()
    assert cli.main(["check", board]) == 0
    assert "W-TRUST" not in capsys.readouterr().err and (project / "ran").exists()
    assert cli.main(["trust", "--list"]) == 0
    assert capsys.readouterr().out == f"{project}\n"
    assert cli.main(["trust", str(project), "--remove"]) == 0
    assert [f.code for f in plugins.load(project)] == ["W-TRUST"]
    assert plugins.LISTED == []


def test_trust_covers_one_folder_not_the_projects_inside_it(project: Path) -> None:
    inner = project / "vendor"
    inner.mkdir()
    (inner / "own.py").write_text(PLUGIN)
    (inner / "reelspec.toml").write_text('[plugins]\npaths = ["own.py"]\n')
    trust.add(project)
    assert [f.code for f in plugins.load(inner)] == ["W-TRUST"]
    assert not (inner / "ran").exists()


def test_the_environment_trusts_every_project(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REELSPEC_TRUST", "0")
    assert [f.code for f in plugins.load(project)] == ["W-TRUST"]
    monkeypatch.setenv("REELSPEC_TRUST", "1")
    assert plugins.load(project) == [] and trust.folders() == []


def test_trust_with_nothing_to_trust(tmp_path: Path, home: Path) -> None:
    assert cli.main(["trust", str(tmp_path)]) == 2  # no reelspec.toml
    (tmp_path / "reelspec.toml").write_text("")
    assert cli.main(["trust", str(tmp_path)]) == 0
    assert not (home / ".reelspec").exists()
    (home / ".reelspec").mkdir()
    for text in ("not json", '{"a": 1}'):
        (home / ".reelspec" / "trusted.json").write_text(text)
        assert trust.folders() == []


def test_a_plugin_reelspec_wrote_waits_for_trust_too(
    project: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / "reelspec.toml").write_text('[parts]\ndir = "../out"\n[plugins]\npaths = ["own.py"]')
    for root in (project, home):
        assert cli.main(["new", "element", "ticket", "--root", str(root)]) == 0
        assert f"after `reelspec trust` once in {root}" in capsys.readouterr().out
    assert trust.folders() == [] and [f.code for f in plugins.load(home)] == ["W-TRUST"]


@pytest.mark.skipif(os.name != "posix", reason="folder modes")
def test_a_folder_open_to_everyone_is_no_project(tmp_path: Path) -> None:
    shared, mine = tmp_path / "tmp", tmp_path / "tmp" / "me" / "videos"
    mine.mkdir(parents=True)
    (shared / "reelspec.toml").write_text("")
    (shared / "reelspec" / "kits").mkdir(parents=True)
    assert find_config(mine) == shared / "reelspec.toml"
    assert kits.project_dir(mine) == shared / "reelspec" / "kits"
    shared.chmod(0o777)  # as a mounted disk shows the user's own folders
    assert find_config(mine) == shared / "reelspec.toml"
    shared.chmod(0o1777)
    assert find_config(mine) is None and find_config(shared) is None
    assert kits.project_dir(mine) is None
    (mine.parent / "reelspec.toml").write_text("")
    assert find_config(mine) == mine.parent / "reelspec.toml"

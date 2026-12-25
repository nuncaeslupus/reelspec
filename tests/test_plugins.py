"""Plugin API v1 (v0.6 R42): `reelspec_plugin(api)` from a listed path or an entry point,
every kind registered through one `api`, plugin JS injected after the built-ins, `E-PLUGIN`.

Gate: `fixture_plugin_names_missing == 0`: the fixture plugin (`tests/fixtures/plugin_pkg/`)
registers one name of every kind and each registry holds it.
"""

import os
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import backgrounds, cli, plugins, resolvers, timeline
from reelspec.actions import ACTIONS
from reelspec.backgrounds import BACKGROUNDS
from reelspec.elements import ELEMENTS
from reelspec.presets import load_presets
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.templates import TRANSITIONS

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "plugin_pkg"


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


def _board() -> dict[str, Any]:
    board: dict[str, Any] = yaml.safe_load((FIXTURE / "board.yaml").read_text())
    return board


def _project(tmp_path: Path, *names: str) -> Path:
    for name in names:
        shutil.copytree(FIXTURE / name, tmp_path / name)
    (tmp_path / "reelspec.toml").write_text(f"[plugins]\npaths = {list(names)!r}\n")
    return tmp_path


def _registered() -> dict[str, list[str]]:
    return {
        "element": list(ELEMENTS),
        "action": list(ACTIONS),
        "background": list(BACKGROUNDS),
        "transition": list(TRANSITIONS),
        "resolver": list(resolvers.RESOLVERS),
        "check": list(plugins.CHECKS),
        "preset": list(load_presets()),
    }


def test_plugin_fixture_element_in_scenes_describe_and_renders(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(FIXTURE)
    assert cli.main(["scenes", "--kind", "element"]) == 0
    assert "A ticket stub with one line of text." in capsys.readouterr().out
    assert cli.main(["describe", "ticket"]) == 0
    assert "ticket: A ticket stub" in capsys.readouterr().out
    fixture = next(m for n, m in sys.modules.items() if n.startswith("reelspec_plugin_"))
    names: dict[str, str] = fixture.NAMES
    registered = _registered()
    missing = [f"{k} {n}" for k, n in names.items() if n not in registered[k]]
    print(f"fixture_plugin_names_missing == {len(missing)} {missing}")
    assert missing == []
    assert sorted(names) == sorted(plugins.KINDS)
    ticket = ELEMENTS["ticket"]
    assert ticket.style_keys == ("radius", "fill")
    assert ticket.measure is not None and ticket.measure({}) == (320, 120)
    assert plugins.OWNERS[("element", "ticket")] == str(FIXTURE / "ticketing")
    assert plugins.OWNERS[("element", "text")] == "built-in"  # built-ins use the same api

    out = resolve(_board(), FIXTURE)
    assert out.ok, out.findings
    unfilled = _board()
    del unfilled["scenes"][0]["canvas"]["elements"][0]["fill"]
    assert [f.code for f in resolve(unfilled, FIXTURE).findings] == ["W-TICKET"]
    with Session((1280, 720)) as session:
        timeline.load(session, out.board)
        session.seek(1.0)
        drawn = session.page.evaluate(
            "() => { const t = document.querySelector('.ticket');"
            " const r = t.getBoundingClientRect(); return [t.textContent, r.width > 0]; }"
        )
        transition = session.page.evaluate("() => typeof reelspec.styles.transitions.curtain")
        assert session.requests == []
    assert drawn == ["ADMIT ONE", True]
    assert transition == "function"


def test_plugin_name_clash_gives_e_plugin_with_paths(tmp_path: Path) -> None:
    base = _project(tmp_path, "ticketing", "clash")
    found = plugins.load(base)
    assert [f.code for f in found] == ["E-PLUGIN"], found
    message = found[0].message
    assert str(base / "ticketing") in message and str(base / "clash") in message
    assert "element 'ticket'" in message
    assert ELEMENTS["ticket"].doc == "A ticket stub with one line of text."  # first one kept
    assert plugins.load(base) == found  # each plugin loads once; its findings stay
    # a plugin may not replace a built-in either
    other = _project(tmp_path / "b", "clash")
    init = other / "clash" / "__init__.py"
    init.write_text(init.read_text().replace('"ticket"', '"text"'))
    found = plugins.load(other)
    assert [f.code for f in found] == ["E-PLUGIN"] and "built-in" in found[0].message


def test_plugin_api_version_mismatch_gives_e_plugin(tmp_path: Path) -> None:
    base = _project(tmp_path, "futureapi")
    out = resolve(_board(), base)
    codes = [f.code for f in out.findings]
    assert "E-PLUGIN" in codes, out.findings
    message = next(f.message for f in out.findings if f.code == "E-PLUGIN")
    assert str(base / "futureapi") in message and "api 2" in message and "api 1" in message
    # a missing JS file and a listed path that is not there are E-PLUGIN too
    shutil.copytree(FIXTURE / "ticketing", tmp_path / "nojs" / "ticketing")
    (tmp_path / "nojs" / "ticketing" / "ticket.js").unlink()
    (tmp_path / "nojs" / "reelspec.toml").write_text('[plugins]\npaths = ["ticketing", "gone"]\n')
    found = plugins.load(tmp_path / "nojs")
    assert [f.code for f in found] == ["E-PLUGIN", "E-PLUGIN"], found
    assert "ticket.js" in found[0].message and "gone" in found[1].message
    assert "ticket" not in ELEMENTS  # a plugin that fails registers nothing


SOURCE = """reelspec_api = 1
from reelspec.backgrounds import Background
from reelspec.resolvers import Resolver
from . import words


def say(arg, base):
    return words.VALUE


def reelspec_plugin(api):
    api.resolver(Resolver("leak:", "d", "any", "", say))
    api.background(Background("fog", 0, "d", {"type": "fog"}), js="fog.js")
"""


def _leaky(folder: Path, value: str) -> Path:
    """A project whose one plugin, `leaky`, answers `leak:` with `value`."""
    (folder / "leaky").mkdir(parents=True)
    (folder / "leaky" / "__init__.py").write_text(SOURCE)
    (folder / "leaky" / "words.py").write_text(f"VALUE = {value!r}\n")
    (folder / "leaky" / "fog.js").write_text(f"window.fog = {value!r};")
    (folder / "reelspec.toml").write_text('[plugins]\npaths = ["leaky"]\n')
    return folder


def _said(base: Path) -> Any:
    raw = {
        "version": 1,
        "title": "t",
        "vars": {"x": {"from": "leak:me", "fallback": "none"}},
        "scenes": [{"title": {"text": "{{x}}"}}],
    }
    return resolve(raw, base).board["scenes"][0]["title"]["text"]


def test_a_plugin_of_one_project_does_not_reach_another(tmp_path: Path) -> None:
    one, two = _leaky(tmp_path / "one", "from one"), _leaky(tmp_path / "two", "from two")
    plain = tmp_path / "plain"
    plain.mkdir()
    before = _registered()
    with Session((320, 180)) as page:

        def fog() -> Any:
            page.anims({"version": 1, "title": "t", "scenes": []})
            return page.page.evaluate("() => window.fog ?? null")

        for base, said in [(plain, "none"), (one, "from one"), (two, "from two"), (plain, "none")]:
            assert _said(base) == said
            assert fog() == (None if said == "none" else said)
            foggy = {"version": 1, "title": "t", "theme": {"background": {"type": "fog"}}}
            found = resolve({**foggy, "scenes": [{"title": {"text": "a"}}]}, base).findings
            assert bool(found) == (base == plain), found
    assert _registered() == before and plugins.SCRIPTS == []


def test_an_edited_plugin_loads_again(tmp_path: Path) -> None:
    base = _leaky(tmp_path, "first")
    assert _said(base) == "first"
    module = sys.modules[resolvers.RESOLVERS["leak:"].fetch.__module__]
    assert _said(base) == "first"
    assert sys.modules[module.__name__] is module  # nothing changed: it stays as it is
    words = base / "leaky" / "words.py"
    was = words.stat()
    words.write_text("VALUE = 'other'\n")  # as long, and in the same second
    os.utime(words, ns=(was.st_atime_ns, was.st_mtime_ns // 10**9 * 10**9 + 1))
    assert _said(base) == "other"
    words.write_text("VALUE = 'the second'\n")
    assert _said(base) == "the second"
    (base / "leaky" / "fog.js").unlink()  # no longer loads whole: nothing of it stays
    assert [f.code for f in plugins.load(base)] == ["E-PLUGIN"]
    assert _said(base) == "none"
    (base / "leaky" / "fog.js").write_text("window.fog = 1;")
    assert plugins.load(base) == [] and _said(base) == "the second"


def test_a_plugin_listed_twice_is_one(tmp_path: Path) -> None:
    base = _leaky(tmp_path / "one", "from one")
    (base / "reelspec.toml").write_text('[plugins]\npaths = ["leaky", "./leaky"]\n')
    before = _registered()
    assert plugins.load(base) == [] and _said(base) == "from one"
    assert _said(tmp_path) == "none"
    assert _registered() == before

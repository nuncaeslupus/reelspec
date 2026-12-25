"""Openness end to end (v0.6 T15): a pip package (entry point `reelspec.plugins`) and a
project folder add a theme, palette, type set, background, skin, preset, element and action;
each shows in `scenes`, `describe`, `options` and `check`, and the board using all of them
renders.

Fixture: `tests/fixtures/openness/`: `parts/` holds the data parts (`reelspec.toml`),
`pkg/` the pip package `openkit` (its `pyproject.toml` declares the entry point; the test
puts it on `sys.path` and hands reelspec that entry point instead of installing it).

Gate: `fixture_parts_missing == 0`: every (kind, name) below is missing from none of
`scenes --kind`, `describe`, `options --json` and `check --info` (a look part by its `I-LOOK`
line, any other part by a clean check of the board that uses it).
"""

import json
import sys
from collections.abc import Iterator
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import backgrounds, cli, plugins, render, resolvers, timeline
from reelspec.actions import ACTIONS
from reelspec.backgrounds import BACKGROUNDS
from reelspec.elements import ELEMENTS
from reelspec.presets import load_presets
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.templates import TRANSITIONS

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "openness"
BOARD = FIXTURE / "board.yaml"
# (scenes --kind / options part, name, where it comes from)
PARTS = [
    ("theme", "brand", "project"),
    ("theme", "brand-base", "project"),
    ("palette", "harbor", "project"),
    ("type", "brand-type", "project"),
    ("background", "tide", "project"),
    ("background", "starfield", "openkit"),
    ("skin", "brand-window", "project"),
    ("preset", "brand-square", "project"),
    ("preset", "openkit-banner", "openkit"),
    ("element", "seal", "openkit"),
    ("action", "sway", "openkit"),
]
LOOK = ("theme", "palette", "type", "background")
# The seal's text and size, and how many colours the background layer of the scene in view
# has (a starfield draws stars over its base colour).
DRAWN = """() => {
  const seal = document.querySelector('.seal');
  const shown = (c) => {
    const sc = c.closest('.scene');
    return sc && sc.style.visibility !== 'hidden' && getComputedStyle(sc).opacity > 0;
  };
  const layer = [...document.querySelectorAll('.bg-layer')].find(shown);
  const d = layer.getContext('2d').getImageData(0, 0, layer.width, layer.height).data;
  const colours = new Set();
  for (let i = 0; i < d.length; i += 4 * 97) colours.add(d.slice(i, i + 3).join(','));
  return [seal.textContent, seal.getBoundingClientRect().width > 0, colours.size];
}"""


@pytest.fixture(autouse=True)
def openkit(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The fixture package installed for one test: on sys.path and under the entry-point
    group; every process-wide registry a plugin changes is put back after."""
    dicts: list[dict[Any, Any]] = [
        ELEMENTS, ACTIONS, BACKGROUNDS, resolvers.RESOLVERS, load_presets(),
        plugins.CHECKS, plugins.OWNERS, plugins.LOADED,
    ]  # fmt: skip
    lists: list[list[Any]] = [
        plugins.LISTED, TRANSITIONS, plugins.SCRIPTS, backgrounds.FIELDS["type"]["enum"],
    ]  # fmt: skip
    saved = [dict(d) for d in dicts], [list(x) for x in lists]
    monkeypatch.syspath_prepend(str(FIXTURE / "pkg"))
    point = EntryPoint("openkit", "openkit", plugins.GROUP)
    monkeypatch.setattr(
        plugins, "entry_points", lambda group: [point] if group == plugins.GROUP else []
    )
    monkeypatch.chdir(FIXTURE)
    yield
    for d, old in zip(dicts, saved[0], strict=True):
        d.clear()
        d.update(old)
    for x, prev in zip(lists, saved[1], strict=True):
        x[:] = prev
    sys.modules.pop("openkit", None)


def _out(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """stdout and stderr (where `check` prints its findings) of a verb that succeeds."""
    code = cli.main(list(argv))
    out = capsys.readouterr()
    assert code == 0, out.err
    return out.out + out.err


def test_openness_every_kind_listed_checked_and_rendered(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing: list[str] = []
    check = _out(capsys, "check", str(BOARD), "--info", "--offline")
    assert " E-" not in check and "error" not in check, check
    listed = json.loads(_out(capsys, "options", "--json"))["parts"]
    scenes = {
        part: _out(capsys, "scenes", "--kind", part).split() for part in {p for p, _, _ in PARTS}
    }
    for part, name, origin in PARTS:
        if name not in scenes[part]:
            missing.append(f"scenes {part} {name}")
        described = _out(capsys, "describe", name)
        if name not in described or origin not in described:
            missing.append(f"describe {name}")
        source = next((e["source"] for e in listed[part]["entries"] if e["name"] == name), "")
        if origin not in source:
            missing.append(f"options {part} {name} ({source or 'absent'})")
        if part in LOOK and not any(
            "I-LOOK" in line and name in line and origin in line for line in check.splitlines()
        ):
            missing.append(f"check {part} {name}")
    print(f"fixture_parts_missing == {len(missing)} {missing}")
    assert missing == []

    # every part is used by the board, and resolves to what it says
    out = resolve(yaml.safe_load(BOARD.read_text()), FIXTURE, font_mode="offline")
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    board = out.board
    assert board["theme"]["radius"] == 18  # brand extends brand-base by name
    assert board["theme"]["fonts"]["heading"] == "DejaVu Serif"  # the project type set
    assert board["defaults"]["bg"]["type"] == "radial"  # the theme's project background
    assert board["scenes"][1]["bg"]["type"] == "starfield"  # a plugin background by name
    assert board["scenes"][2]["bg"]["center"] == [0.25, 0.8]  # a project background by name
    assert board["scenes"][1]["canvas"]["elements"][1]["_skin"]["radius"] == 4

    # render: the project preset sizes the output, the plugin parts draw, nothing is fetched
    done = render.render(BOARD, tmp_path / "open", formats=["gif"], font_mode="offline")
    assert [f for f in done.findings if f.severity == "error"] == [], done.findings
    assert done.page_requests == 0
    with Image.open(done.outputs["gif"]) as gif:
        assert gif.size == (480, 480)
    with Session((480, 480)) as session:
        timeline.load(session, render.page_board(board, render.pick_preset(board, None)))
        session.seek(3.0)
        drawn = session.page.evaluate(DRAWN)
        assert session.requests == []
    assert drawn[:2] == ["NEW", True]
    assert drawn[2] >= 2  # the starfield draws stars over its base colour

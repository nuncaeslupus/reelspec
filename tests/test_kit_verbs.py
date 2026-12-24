"""`reelspec kit`: each command, and a scene saved as a block that draws the same frames."""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import kit_verbs, kits
from reelspec.checks.static import check_file
from reelspec.cli import main
from reelspec.model import parse
from reelspec.render import still
from reelspec.resolve import load_board

Json = dict[str, Any]
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><circle cx="4" cy="4" r="4"/></svg>'
)
STYLES = Path("reelspec") / "kits"


@pytest.fixture(autouse=True)
def home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path_factory.mktemp("home")
    monkeypatch.setattr(Path, "home", lambda: folder)
    return folder / ".reelspec" / "kits"


def _kit(*args: Any, root: Path | None = None) -> int:
    return main(["kit", *map(str, args), *(["--root", str(root)] if root else [])])


def _write(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_new_gives_a_style_whose_blocks_check_clean(
    tmp_path: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _kit("new", "mine", root=tmp_path) == 0
    assert "kit: mine" in capsys.readouterr().out
    kit = kits.load("mine", tmp_path)
    assert len(kit.blocks) == 8 and all("use" in b for b in kit.blocks.values())
    board, left = kit_verbs.show_board("mine", tmp_path)
    assert not left and len(board["scenes"]) == 8
    path = tmp_path / "b.json"
    path.write_text(json.dumps(board), encoding="utf-8")
    assert [f for f in check_file(path) if f.severity == "error"] == []
    assert _kit("new", "mine", root=tmp_path) == 2  # never overwrites
    assert _kit("new", "Bad name", root=tmp_path) == 2
    assert (
        _kit("new", "all", "--home", root=tmp_path) == 0 and (home / "all" / "kit.yaml").is_file()
    )
    assert _kit("new", "kid", "--extends", "mine", root=tmp_path) == 0
    assert kits.load("kid", tmp_path).blocks == kit.blocks
    assert _kit("new", "orphan", "--extends", "nobody", root=tmp_path) == 2


def test_the_starters_lines_take_a_speed_and_an_acceleration(tmp_path: Path) -> None:
    assert _kit("new", "mine", root=tmp_path) == 0
    kit = kits.load("mine", tmp_path)
    drawn = [n for n, b in kit.blocks.items() if '"draw"' in json.dumps(b["timeline"])]
    assert len(drawn) == 3
    for name in drawn:
        given = {"text": "Hi", "draw": 2, "ease": "in"}
        given |= {"where": "a.com"} if name == "sign-off" else {}
        path = _write(
            tmp_path / "b.yaml",
            {"version": 1, "title": "t", "kit": "mine", "scenes": [{name: given}]},
        )
        assert not [f for f in check_file(path) if f.severity == "error"], name
        entries = kits.expand(parse(path), tmp_path)[0]["scenes"][0]["canvas"]["timeline"]
        line = next(e for e in entries if e["action"] == "draw")
        assert (line["dur"], line["ease"]) == (2, "in")


def test_new_writes_where_the_projects_config_says(tmp_path: Path) -> None:
    (tmp_path / "reelspec.toml").write_text('[parts]\ndir = "brand"\n', encoding="utf-8")
    assert _kit("new", "mine", root=tmp_path) == 0
    assert (tmp_path / "brand" / "kits" / "mine" / "kit.yaml").is_file()


def test_list_says_where_each_style_is(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _kit("list", root=tmp_path) == 0
    assert "kit new" in capsys.readouterr().out
    _kit("new", "ours", root=tmp_path)
    _kit("new", "all", "--home", root=tmp_path)
    _write(tmp_path / STYLES / "broken" / "kit.yaml", {"blocks": 3})
    capsys.readouterr()
    assert _kit("list", root=tmp_path) == 0
    lines = {line.split(" ")[0]: line for line in capsys.readouterr().out.splitlines()}
    assert "(project)" in lines["ours"] and "boxed-note" in lines["ours"]
    assert "(home)" in lines["all"] and "does not load" in lines["broken"]


def test_show_tells_the_blanks_and_draws_what_it_can(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    text = {"type": "text", "text": "{{t}}", "at": [80, 80]}
    logo = {"type": "image", "src": "{{i}}", "at": [80, 80, 90, 90]}
    blocks: Json = {
        "say": {
            "use": "A word.",
            "params": {"t": {"options": ["Hi", "Bye"], "required": True, "use": "the word"}},
            "elements": [text],
        },
        "mark": {"params": {"i": {"type": "image", "required": True}}, "elements": [logo]},
    }
    _write(tmp_path / STYLES / "k" / "kit.yaml", {"description": "Mine", "blocks": blocks})
    png = tmp_path / "k.png"
    assert _kit("show", "k", "-o", png, "--offline", root=tmp_path) == 0
    out = capsys.readouterr()
    assert "say: A word." in out.out and "t (text, required, one of Hi, Bye) the word" in out.out
    assert png.is_file() and "not drawn" in out.err and "mark" in out.err
    (tmp_path / STYLES / "k" / "media").mkdir()
    (tmp_path / STYLES / "k" / "media" / "a.svg").write_text(SVG, encoding="utf-8")
    blocks["mark"]["params"]["i"]["example"] = "media/a.svg"  # the style's own file
    _write(tmp_path / STYLES / "k" / "kit.yaml", {"blocks": blocks})
    preview = tmp_path / STYLES / "k" / "preview.png"
    assert _kit("show", "k", "--text", root=tmp_path) == 0 and not preview.exists()
    assert _kit("show", "k", "--offline", root=tmp_path) == 0
    assert preview.is_file() and "not drawn" not in capsys.readouterr().err
    assert _kit("show", "nobody", root=tmp_path) == 2


def test_add_and_update_copy_a_style_and_keep_the_old_one(
    tmp_path: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _kit("new", "base", "--home", root=tmp_path)
    _kit("new", "mine", "--home", "--extends", "base", root=tmp_path)
    assert _kit("update", "mine", root=tmp_path) == 2  # nothing to replace
    assert _kit("add", "mine", root=tmp_path) == 0
    ours = tmp_path / STYLES
    assert (ours / "mine" / "kit.yaml").is_file() and (ours / "base" / "kit.yaml").is_file()
    assert _kit("add", "mine", root=tmp_path) == 2
    capsys.readouterr()
    assert _kit("update", "mine", root=tmp_path) == 0
    assert "already the same" in capsys.readouterr().out
    old = (ours / "mine" / "kit.yaml").read_text(encoding="utf-8")
    with (home / "mine" / "kit.yaml").open("a", encoding="utf-8") as f:
        f.write("description: Changed\n")
    assert (ours / "mine" / "kit.yaml").read_text(encoding="utf-8") == old
    assert _kit("update", "mine", root=tmp_path) == 0
    assert kits.load("mine", tmp_path).data["description"] == "Changed"
    assert (ours / "mine.before" / "kit.yaml").read_text(encoding="utf-8") == old
    assert set(kits.found(tmp_path)) == {"mine", "base"}
    _kit("new", "local", root=tmp_path)
    assert _kit("add", "local", "--home", root=tmp_path) == 0 and (home / "local").is_dir()
    assert _kit("add", "nobody", root=tmp_path) == 2


SCENES: dict[str, Json] = {
    "sized": {
        "canvas": {
            "size": [1000, 600],
            "bg": "#203040",
            "elements": [
                {"id": "t", "type": "text", "text": "{{word}}", "at": [100, 80], "size": 60},
                {"id": "pic", "type": "image", "src": "art/a.svg", "at": ["50%", 200, 200, 200]},
                {"id": "k", "type": "kpi", "value": 9, "at": [80, 300, 300, 200], "start": 0.2},
            ],
            "timeline": [{"at": 0.5, "target": "t", "action": "fade-in", "dur": 0.5}],
        },
        "dur": 2,
    },
    "page": {
        "canvas": {
            "layout": "page",
            "elements": [
                {"type": "text", "text": "Top", "slot": "top"},
                {"type": "checklist", "items": ["a", "b"]},
            ],
        },
        "dur": 2,
    },
}


@pytest.mark.parametrize("name", SCENES)
def test_a_saved_scene_draws_the_same_frames(
    tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "art").mkdir()
    (tmp_path / "art" / "a.svg").write_text(SVG, encoding="utf-8")
    header: Json = {"version": 1, "title": "t"}
    look: Json = {"preset": "youtube", "theme": {"name": "clean", "tone": "dark"}}
    board = {**header, **look, "vars": {"word": "Hello"}, "scenes": [SCENES[name]]}
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "my-scene") == 0
    out = capsys.readouterr().out
    scenes = yaml.safe_load(out.split("as the scene:\n")[1].split("note:")[0])
    after = {**header, "kit": "mine", "vars": {"word": "Hello"}, "scenes": scenes}
    if name == "page":
        del after["vars"]
        del board["vars"]
        _write(path, board)
    mine = _write(tmp_path / "w.yaml", after)
    assert load_board(mine).ok, load_board(mine).findings
    for t in (0.0, 0.8, 1.9):
        a, b = tmp_path / "a.png", tmp_path / "b.png"
        still(path, t, a)
        still(mine, t, b)
        assert a.read_bytes() == b.read_bytes(), t
    saved = parse(tmp_path / STYLES / "mine" / "kit.yaml")["blocks"]["my-scene"]
    if name == "sized":
        assert saved["params"] == {"word": {"type": "text", "default": "Hello"}}
        assert saved["elements"][1]["src"] == "media/a.svg"
        assert (tmp_path / STYLES / "mine" / "media" / "a.svg").is_file()


def test_save_adds_to_a_style_and_keeps_its_comments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _kit("new", "mine", root=tmp_path)
    file = tmp_path / STYLES / "mine" / "kit.yaml"
    old = file.read_text(encoding="utf-8")
    title = {"title": {"text": "Hi"}}
    path = _write(
        tmp_path / "v.yaml", {"version": 1, "title": "t", "scenes": [SCENES["page"], title]}
    )
    assert _kit("save", path, "mine", "--scene", 0, "--as", "list-page") == 0
    assert "look stays" in capsys.readouterr().out
    text = file.read_text(encoding="utf-8")
    assert text.startswith(old.rstrip("\n")) and len(kits.load("mine", tmp_path).blocks) == 9
    file.write_text(
        f"{text}\n# last\nversion: 1\n".replace("version: 1\n", "", 1), encoding="utf-8"
    )
    assert _kit("save", path, "mine", "--scene", 0, "--as", "again") == 0
    assert file.read_text(encoding="utf-8").endswith("# last\nversion: 1\n")
    now = file.read_text(encoding="utf-8")
    for scene, block, why in (
        (0, "again", "has a block"),
        (1, "words", "only a `canvas`"),
        (7, "words", "scenes 0 to 1"),
        (0, "text", "built-in"),
        (0, "a b", "name"),
    ):
        assert _kit("save", path, "mine", "--scene", scene, "--as", block) == 2
        assert why in capsys.readouterr().err
    assert file.read_text(encoding="utf-8") == now
    assert _kit("save", path, "fresh", "--scene", 0, "--as", "text") == 2
    assert not (tmp_path / STYLES / "fresh").exists()


def test_a_whole_scene_block_is_not_an_element(tmp_path: Path) -> None:
    blocks = {"p": {"at": "fill", "layout": "page", "elements": [{"type": "text", "text": "a"}]}}
    kit = _write(tmp_path / STYLES / "k" / "kit.yaml", {"blocks": blocks})
    canvas = {"elements": [{"type": "p", "at": [0, 0]}]}
    board = {"version": 1, "title": "t", "kit": "k", "scenes": [{"canvas": canvas}]}
    found = load_board(_write(tmp_path / "b.yaml", board)).findings
    assert ("E-BLOCK", "/scenes/0/canvas/elements/0") in [(f.code, f.pointer) for f in found]
    del blocks["p"]["at"]
    _write(kit, {"blocks": blocks})
    with pytest.raises(kits.KitError, match="at: fill"):
        kits.load("k", tmp_path)

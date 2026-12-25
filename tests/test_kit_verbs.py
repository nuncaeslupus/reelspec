"""`reelspec kit`: each command, and a scene saved as a block that draws the same frames."""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import kit_verbs, kits
from reelspec.checks.static import check_file
from reelspec.cli import main
from reelspec.model import parse
from reelspec.render import still
from reelspec.resolve import load_board
from reelspec.runtime import PageError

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
    assert len(kit.blocks) == 10 and all("use" in b for b in kit.blocks.values())
    board, left = kit_verbs.show_board("mine", tmp_path)
    assert not left and len(board["scenes"]) == 10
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
    for name, parent in (("orphan", "nobody"), ("all", "all"), ("2024", "mine"), ("true", "mine")):
        assert _kit("new", name, "--extends", parent, root=tmp_path) == 2, name
        assert not (tmp_path / STYLES / name).exists()
    assert _kit("new", "far", "--home", "--extends", "mine", root=tmp_path) == 2  # not at home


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
    with (home / "mine" / "kit.yaml").open("a", encoding="utf-8") as f:
        f.write("lead: 0\n")
    assert _kit("update", "mine", root=tmp_path) == 0  # a second one keeps the first copy
    assert (ours / "mine.before" / "kit.yaml").read_text(encoding="utf-8") == old
    assert (ours / "mine.before2").is_dir()
    with (home / "base" / "kit.yaml").open("a", encoding="utf-8") as f:
        f.write("description: New base\n")
    capsys.readouterr()
    assert _kit("update", "mine", root=tmp_path) == 0
    assert "`reelspec kit update base` replaces it" in capsys.readouterr().out
    (ours / "base" / "kit.yaml").write_text("blocks: 3\n", encoding="utf-8")
    assert _kit("update", "base", root=tmp_path) == 0  # a broken copy too
    assert kits.load("base", tmp_path).data["description"] == "New base"
    _kit("new", "ours", "--extends", "mine", root=tmp_path)
    (home / "mine" / "kit.yaml").write_text("blocks: 3\n", encoding="utf-8")
    assert _kit("update", "mine", root=tmp_path) == 2  # a broken one never replaces a good one
    assert kits.load("ours", tmp_path).blocks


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
    assert text.startswith(old.rstrip("\n")) and len(kits.load("mine", tmp_path).blocks) == 11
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


def test_save_adds_where_the_style_is_and_loses_no_block(
    tmp_path: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path / "v.yaml", {"version": 1, "title": "t", "scenes": [SCENES["page"]]})

    def save(style: str, block: str, *more: str) -> int:
        return _kit("save", path, style, "--scene", 0, "--as", block, *more)

    _kit("new", "mine", "--home", root=tmp_path)
    assert save("mine", "fresh") == 0  # the one at home is the one a video here reads
    assert not (tmp_path / STYLES / "mine").exists()
    assert len(kits.load("mine", tmp_path).blocks) == 11
    # the same name in both places: `--home` looks at, and writes, the one at home
    _kit("new", "mine", root=tmp_path)
    assert save("mine", "fresh", "--home") == 2 and save("mine", "other", "--home") == 0
    assert len(kits.load("mine", tmp_path, at_home=True).blocks) == 12
    assert len(kits.load("mine", tmp_path).blocks) == 10
    _kit("new", "here", root=tmp_path)
    capsys.readouterr()
    assert save("here", "fresh", "--home") == 2 and not (home / "here").exists()
    assert "kit add here --home" in capsys.readouterr().err
    # blocks that are not written a block a line
    text = "blocks: {keep: {elements: [{type: text, text: a}]}}\n"
    flow = _write(tmp_path / STYLES / "flow" / "kit.yaml", {})
    for old in (text, "{" + text.strip() + "}\n"):
        flow.write_text(old, encoding="utf-8")
        assert save("flow", "z") == 2 and flow.read_text(encoding="utf-8") == old


@pytest.mark.parametrize("theme", ["brand.yaml", {"name": "brand.yaml", "tone": "dark"}])
def test_a_saved_scene_brings_every_file_it_reads(tmp_path: Path, theme: Any) -> None:
    (tmp_path / "art").mkdir()
    Image.new("RGB", (40, 40)).save(tmp_path / "art" / "a.png")
    boxes = {"size": [40, 40], "boxes": {"x": [4, 4, 9, 9]}}
    (tmp_path / "art" / "a.boxes.json").write_text(json.dumps(boxes), encoding="utf-8")
    (tmp_path / "logo.svg").write_text(SVG, encoding="utf-8")
    _write(tmp_path / "base.yaml", {"brand": {"logo": "logo.svg"}})
    _write(tmp_path / "brand.yaml", {"extends": "base.yaml", "accent": "#ff0000"})
    elements = [
        {"id": "i", "type": "image", "src": "art/a.png", "at": [80, 80, 400, 300]},
        {"id": "h", "type": "highlight", "target": "box:art/a.png#x"},
        {"type": "brand-logo", "at": [500, 80, 200, 60]},
    ]
    scene = {"canvas": {"elements": elements}, "dur": 2}
    board = {"version": 1, "title": "t", "theme": theme, "scenes": [scene]}
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "my-shot", "--home") == 0
    block = kits.load("mine", tmp_path).blocks["my-shot"]
    assert block["size"] == [800, 450]  # so that a video of another shape scales it
    other = tmp_path / "other"
    scenes = [{"my-shot": {}, "dur": 2}]
    for preset in ("readme-gif", "youtube-shorts"):
        use = {"version": 1, "title": "t", "kit": "mine", "preset": preset, "scenes": scenes}
        path = _write(other / "b.yaml", use)
        assert load_board(path).board["theme"]["brand"]["logo"]
        found = check_file(path)
        assert not [f for f in found if f.severity == "error"], preset


def test_a_saved_var_keeps_what_the_scene_shows(tmp_path: Path) -> None:
    header: Json = {
        "vars": {
            "n": {"type": "number", "value": 1234567, "format": "compact"},
            "k": {"type": "number", "value": 9},
            "d": {"type": "number", "value": 0.5, "format": "fixed:2"},
            "c": {"type": "colour", "value": "#ff0000"},
        }
    }
    text = {"type": "text", "text": "{{n}} users, {{d}}", "color": "{{c}}", "at": [80, 80]}
    kpi = {"type": "kpi", "value": "{{k}}", "at": [80, 200, 300, 200]}
    half = {"type": "counter", "value": "{{d}}", "at": [400, 200, 300, 200]}
    board = {
        "version": 1,
        "title": "t",
        **header,
        "scenes": [{"canvas": {"elements": [text, kpi, half]}}],
    }
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "users") == 0
    params = kits.load("mine", tmp_path).blocks["users"]["params"]
    assert params["n"] == {"type": "text", "default": "1.2M"}
    assert params["d"] == {"type": "text", "default": "0.50"}
    assert params["k"] == {"type": "number", "default": 9}
    given = {k: "{{" + k + "}}" for k in params}
    uses: list[Json] = [
        {**header, "scenes": [{"users": given}]},
        {"scenes": [{"users": {}}]},
    ]
    for use in uses:
        path = _write(tmp_path / "w.yaml", {"version": 1, "title": "t", "kit": "mine", **use})
        assert not [f for f in check_file(path) if f.severity == "error"]


def test_save_takes_a_var_without_a_value_and_themes_in_a_circle(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    counter = {"type": "counter", "value": "{{n}}", "at": [80, 80, 300, 200]}
    header: Json = {"version": 1, "title": "t", "vars": {"n": {"from": "count:*.md"}}}
    path = _write(tmp_path / "v.yaml", {**header, "scenes": [{"canvas": {"elements": [counter]}}]})
    assert _kit("save", path, "mine", "--scene", 0, "--as", "files") == 0
    params = kits.load("mine", tmp_path).blocks["files"]["params"]
    assert params == {"n": {"type": "number", "required": True}}
    assert _kit("show", "mine", "--offline", root=tmp_path) == 0  # and its picture is drawn
    for one, other in (("a", "b"), ("b", "a")):
        _write(tmp_path / f"{one}.yaml", {"extends": f"{other}.yaml"})
    board = {"version": 1, "title": "t", "theme": "a.yaml", "scenes": [SCENES["page"]]}
    assert _kit("save", _write(path, board), "loop", "--scene", 0, "--as", "words") == 2
    assert "fix it first: E-THEME" in capsys.readouterr().err
    assert not (tmp_path / STYLES / "loop").exists()


def test_a_var_that_gets_its_value_later_is_a_blank_that_shows(
    tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    elements = [
        {"type": "counter", "id": "c", "value": "{{n}}", "decimals": "{{o}}"},
        {"type": "text", "text": "Hi", "color": "{{c}}", "weight": "{{w}}"},
        {"type": "counter", "value": "{{env}}"},
        {"type": "counter", "value": "{{stars}}"},
        {"type": "image", "src": "{{shot}}"},
    ]
    specs = {
        "n": {"type": "number"},
        "o": {"type": "number"},
        "w": {"type": "number"},
        "c": {"type": "text"},
        "env": {"from": "env:REELSPEC_NOT_SET"},
        "stars": {"from": "gh:stars:o/r"},
        "shot": {"type": "image"},
    }
    for i, element in enumerate(elements):
        canvas = {"layout": "page", "elements": [element]}
        board = {"version": 1, "title": "t", "vars": specs, "scenes": [{"canvas": canvas}]}
        path = _write(tmp_path / "v.yaml", board)
        assert _kit("save", path, "mine", "--scene", 0, "--as", f"b{i}") == 0
    blocks = kits.load("mine", tmp_path).blocks
    assert blocks["b0"]["params"]["o"] == {"type": "number", "required": True, "example": 1}
    assert blocks["b1"]["params"]["w"]["example"] == 400
    assert _kit("show", "mine", "--offline", root=tmp_path) == 0


def test_save_finds_an_error_beside_a_number_and_an_image_without_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    elements = [
        {"type": "counter", "id": "c", "value": "{{n}}"},
        {"type": "image", "src": "{{shot}}"},
    ]
    specs = {"n": {"type": "number"}, "shot": {"type": "image"}}
    fade = {"at": 0, "action": "fade-in", "target": "c"}
    for target, code in (("nobody", 2), ("c", 0)):
        canvas = {"layout": "page", "elements": elements, "timeline": [{**fade, "target": target}]}
        board = {"version": 1, "title": "t", "vars": specs, "scenes": [{"canvas": canvas}]}
        path = _write(tmp_path / "v.yaml", board)
        assert _kit("save", path, "mine", "--scene", 0, "--as", "shown") == code
        assert ("nobody" in capsys.readouterr().err) == bool(code)
        assert (tmp_path / STYLES / "mine").exists() == (not code)


def test_a_list_of_numbers_without_a_value_is_saved(tmp_path: Path) -> None:
    elements = [{"type": "chart", "data": "{{d}}"}, {"type": "image", "src": "{{shot}}"}]
    scene = {"canvas": {"layout": "page", "elements": elements}}
    specs = {"d": {"type": "list"}, "shot": {"type": "image"}}
    board = {"version": 1, "title": "t", "vars": specs, "scenes": [scene]}
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "shown") == 0


def _without_downloads(kit: Path) -> None:
    """The style with fonts of the machine: a test has no network."""
    fonts = ", ".join(f"{role}: sans-serif" for role in ("heading", "body", "ui", "code"))
    text = kit.read_text(encoding="utf-8")
    assert "  type: { set: grotesk }\n" in text
    text = text.replace("  type: { set: grotesk }\n", f"  fonts: {{ {fonts} }}\n")
    kit.write_text(text, encoding="utf-8")


def test_a_theme_file_may_carry_its_own_file_name_as_its_label(tmp_path: Path) -> None:
    label = {"name": "me.yaml", "bg": "#112233"}
    _write(tmp_path / "me.yaml", label)
    board = {"version": 1, "title": "t", "theme": "me.yaml", "scenes": [SCENES["page"]]}
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "words") == 0
    saved = tmp_path / STYLES / "mine" / "media" / "me.yaml"
    assert yaml.safe_load(saved.read_text(encoding="utf-8")) == label


def test_a_scene_that_needs_the_projects_parts_is_not_saved_at_home(
    tmp_path: Path, home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ocean = {"primary": "#5B8CFF", "secondary": "#FFB020", "accents": ["#2EE6A6"]}
    _write(tmp_path / "palettes" / "brand.yaml", {"brand": ocean})
    board = {"version": 1, "title": "t", "theme": {"palette": "brand"}, "scenes": [SCENES["page"]]}
    path = _write(tmp_path / "v.yaml", board)
    assert _kit("save", path, "mine", "--scene", 0, "--as", "words", "--home") == 2
    assert "in another project: E-PART unknown palette 'brand'" in capsys.readouterr().err
    assert not (home / "mine").exists()
    assert _kit("save", path, "mine", "--scene", 0, "--as", "words") == 0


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


def test_kit_new_takes_a_shape_and_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    new = ["kit", "new", "--root", str(tmp_path)]
    assert (
        main([*new, "tall", "--preset", "youtube-shorts", "--blocks", "sign-off,title-card"]) == 0
    )
    kit = kits.load("tall", tmp_path)
    assert kit.data["preset"] == "youtube-shorts" and list(kit.blocks) == ["title-card", "sign-off"]
    _without_downloads(tmp_path / STYLES / "tall" / "kit.yaml")
    capsys.readouterr()
    assert main(["kit", "show", "tall", "--root", str(tmp_path), "--offline"]) == 0  # they fit
    assert "E-" not in capsys.readouterr().err
    for bad in (
        ["--blocks", "nope"],
        ["--blocks", ""],
        ["--preset", "nope"],
        ["--extends", "tall", "--blocks", "a"],
        ["--extends", "tall", "--preset", "nope"],
    ):
        assert main([*new, "other", *bad]) == 2
    assert not (tmp_path / "reelspec" / "kits" / "other").exists()


@pytest.mark.parametrize("preset", ["youtube-shorts", "instagram-square", "link-preview"])
def test_every_starter_block_fits_every_shape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], preset: str
) -> None:
    root = ["--root", str(tmp_path)]
    assert main(["kit", "new", "other", "--preset", preset, *root]) == 0
    _without_downloads(tmp_path / STYLES / "other" / "kit.yaml")
    capsys.readouterr()
    assert main(["kit", "show", "other", *root, "--offline"]) == 0  # its limit is for a video
    err = capsys.readouterr().err
    assert "E-OVERFLOW" not in err and "E-SAFE-AREA" not in err


def test_kit_show_tells_a_page_error_over_the_formats_limit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> None:
        raise PageError("the page threw")

    root = ["--root", str(tmp_path)]
    assert main(["kit", "new", "short", "--preset", "link-preview", *root]) == 0
    _without_downloads(tmp_path / STYLES / "short" / "kit.yaml")
    capsys.readouterr()
    monkeypatch.setattr("reelspec.render.timeline.load", broken)
    assert main(["kit", "show", "short", *root, "--offline"]) == 1
    assert "the page threw" in capsys.readouterr().err

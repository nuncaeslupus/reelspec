"""Styles (`kit:`): blocks expanded to normal elements, findings at the author's line, and a
style's files kept inside its folder."""

import copy
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import build, kits
from reelspec.catalog import look_tiles
from reelspec.checks.static import check_file
from reelspec.model import Finding, parse, validate
from reelspec.render import check, still
from reelspec.resolve import load_board, resolve

Json = dict[str, Any]
SAMPLE = Path(__file__).parent / "fixtures" / "kits"
KIT = "reelspec/kits/my-channel/kit.yaml"


@pytest.fixture(autouse=True)
def _own_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setattr(Path, "home", lambda: home)
    return home


@pytest.fixture
def here(tmp_path: Path) -> Path:
    """A project with the sample style, its fonts left out (no network)."""
    shutil.copytree(SAMPLE, tmp_path, dirs_exist_ok=True)
    (tmp_path / ".git").mkdir()
    for name in (KIT, "expected.yaml"):
        data = parse(tmp_path / name)
        del data["theme"]["fonts"]
        _write(tmp_path / name, data)
    return tmp_path


def _write(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def _board(here: Path, *scenes: Json, **header: Any) -> Path:
    board = {"version": 1, "title": "t", "kit": "my-channel", **header, "scenes": list(scenes)}
    return _write(here / "b.yaml", board)


def _kit(here: Path, **change: Any) -> None:
    _write(here / KIT, kits.merge(parse(here / KIT), change))


def _errors(path: Path) -> list[Finding]:
    return [f for f in load_board(path).findings if f.severity == "error"]


def _said(path: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in _errors(path)]


NOTE = {"boxed-note": {"text": "Small steps"}}


def _placed(*timeline: Json, **el: Any) -> Json:
    note = {"id": "note", "type": "boxed-note", "text": "Hi", "at": [60, 700, 800, 170]} | el
    note = {k: v for k, v in note.items() if v is not None}
    return {"canvas": {"elements": [note], "timeline": list(timeline)}, "dur": 9}


def test_the_sample_is_its_hand_expanded_board() -> None:
    board, _, found = kits.expand(parse(SAMPLE / "video.yaml"), SAMPLE)
    expected = parse(SAMPLE / "expected.yaml")
    assert not found and not validate(board)
    assert {k: board[k] for k in expected} == expected


def test_the_sample_needs_few_lines_from_its_author() -> None:
    lines = (SAMPLE / "video.yaml").read_text(encoding="utf-8").splitlines()
    assert len([x for x in lines if x.strip() and not x.startswith("#")]) <= 15


def test_the_sample_draws_the_same_frames(here: Path) -> None:
    for t in (1.0, 4.5, 9.0):
        a, b = here / "a.png", here / "b.png"
        still(here / "video.yaml", t, a, force=True)
        still(here / "expected.yaml", t, b, force=True)
        assert a.read_bytes() == b.read_bytes(), t


@pytest.mark.parametrize(
    ("scene", "code", "pointer", "says"),
    [
        ({"boxed-note": {}}, "E-BLOCK", "/scenes/0/boxed-note/text", "needs 'text'"),
        ({"boxed-note": None}, "E-BLOCK", "/scenes/0/boxed-note/text", "needs 'text'"),
        ({"boxed-note": "x"}, "E-BLOCK", "/scenes/0/boxed-note", "as a mapping"),
        (
            {"boxed-note": {"text": "a", "colr": "red"}},
            "E-BLOCK",
            "/scenes/0/boxed-note/colr",
            "it takes text, color, cps, pad",
        ),
        (
            {"boxed-note": {"text": "a", "pad": "wide"}},
            "E-BLOCK",
            "/scenes/0/boxed-note/pad",
            "not a number",
        ),
        ({"boxd-note": {"text": "a"}}, "E-SCHEMA", "/scenes/0/boxd-note", "boxed-note"),
        (
            {"canvas": {"elements": [{"type": "boxd"}]}},
            "E-ELEMENT",
            "/scenes/0/canvas/elements/0/type",
            "boxed-note",
        ),
        (
            {"formula-chart": {"title": "a", "label": "b", "fn": "2^"}},
            "E-SCHEMA",
            "/scenes/0/formula-chart/fn",
            "block formula-chart",
        ),
        ({**NOTE, "dur": 1}, "E-TIMELINE", "/scenes/0/dur", "block boxed-note"),
        (
            _placed({"at": 1, "target": "nope", "action": "play"}),
            "E-BLOCK",
            "/scenes/0/canvas/timeline/0/target",
            "takes a block",
        ),
        (
            _placed({"at": 1, "target": "note", "action": "play", "dur": 2}),
            "E-BLOCK",
            "/scenes/0/canvas/timeline/0/dur",
            "takes no 'dur'",
        ),
        (_placed(colr=1), "E-BLOCK", "/scenes/0/canvas/elements/0/colr", "it takes"),
    ],
)
def test_a_wrong_block_is_reported_at_the_authors_line(
    here: Path, scene: Json, code: str, pointer: str, says: str
) -> None:
    from reelspec.checks.static import static_checks

    resolved = load_board(_board(here, scene))
    found = [f for f in resolved.findings if f.severity == "error"]
    found = found or static_checks(resolved.board)
    assert (code, pointer) in [(f.code, f.pointer) for f in found]
    assert any(says in f.message for f in found if f.pointer == pointer)


def test_a_later_line_of_the_author_keeps_its_place(here: Path) -> None:
    """Entries a `play` puts in the timeline do not move what is reported after it."""
    scene = _placed(
        {"at": 1, "target": "note", "action": "play"}, {"at": 5, "target": "x", "action": "fade-in"}
    )
    out = check(_board(here, scene))
    assert ("E-TARGET", "/scenes/0/canvas/timeline/1/target") in [
        (f.code, f.pointer) for f in out.findings
    ]


def test_check_says_a_text_is_too_long_for_its_block(here: Path) -> None:
    fits = check(_board(here, *({"boxed-note": {"text": "n" * n}} for n in (5, 17))))
    assert not [f for f in fits.findings if f.severity == "error"]
    long = check(_board(here, {"boxed-note": {"text": "many words " * 6}}))
    assert ("E-OVERFLOW", "/scenes/0/boxed-note/text") in [
        (f.code, f.pointer) for f in long.findings
    ]


def _boxes(path: Path) -> dict[str, list[float]]:
    lines = check(path).boxes or []
    return {x.split()[0].split("/")[1]: [float(v) for v in x.split()[1:]] for x in lines}


def test_a_block_as_an_element_is_scaled_to_its_box(here: Path) -> None:
    whole = _boxes(_board(here, {"boxed-note": {"text": "Hi"}}))
    half = _boxes(_board(here, _placed()))
    assert half["note"] == [60, 700, 800, 170]
    for eid in ("t", "box"):
        assert half[f"note-{eid}"][2] == pytest.approx(whole[eid][2] / 2, abs=1)
    x, y, w, h = half["note-box"]
    assert x > 60 and x + w < 860 and y > 700 and y + h < 870
    assert x + w / 2 == pytest.approx(460, abs=1)


def test_a_block_in_a_stack_shrinks_to_it(here: Path) -> None:
    stack = {"type": "stack", "at": [0, 0, 800, 600], "items": [
        {"type": "text", "text": "a"}, {"id": "w", "type": "big-word", "text": "WOW"},
    ]}  # fmt: skip
    boxes = _boxes(_board(here, {"canvas": {"elements": [stack]}}))
    assert boxes["w"][2:] == [800, 210]


def test_a_target_outside_the_block_meets_the_part_inside_it(here: Path) -> None:
    scene = _placed()
    scene["canvas"]["elements"].append(
        {"id": "ring", "type": "highlight", "target": "note-t", "pad": 0}
    )
    boxes = _boxes(_board(here, scene))
    assert boxes["ring"] == pytest.approx(boxes["note-t"], abs=1)


def test_play_and_leave_bound_the_time_on_screen(here: Path) -> None:
    empty = here / "empty.png"
    still(_board(here, _placed(text=" ", color="bg")), 0, empty)
    path = _board(
        here,
        _placed(
            {"at": 2, "target": "note", "action": "play"},
            {"at": 6, "target": "note", "action": "leave"},
        ),
    )
    drawn = {}
    for t in (0.0, 1.9, 5.0, 7.0):
        still(path, t, here / "x.png")
        drawn[t] = (here / "x.png").read_bytes()
    assert drawn[0.0] == drawn[1.9] == drawn[7.0] != drawn[5.0]


def test_play_shifts_the_block_and_what_times_itself(here: Path) -> None:
    chart = {"id": "c", "type": "formula-chart", "title": "a", "fn": "2^x", "label": "b"}
    scene = {
        "canvas": {
            "elements": [chart],
            "timeline": [
                {"at": 1, "target": "c", "action": "play"},
                {"at": "+1", "target": "c", "action": "leave"},
            ],
        }
    }
    board, _, found = kits.expand(parse(_board(here, scene)), here)
    assert not found
    canvas = board["scenes"][0]["canvas"]
    assert next(e for e in canvas["elements"] if e.get("id") == "c-c")["start"] == 1.3
    ats = [(e["at"], e["target"], e["action"]) for e in canvas["timeline"]]
    assert ats == [
        (1, "c", "fade-in"), (1, "c-h", "fade-in"), (3.6, "c-l", "typewriter"),
        (4.7, "c", "fade-out"),
    ]  # fmt: skip


def test_a_block_with_its_own_leave(here: Path) -> None:
    leave = [{"at": 0, "target": "box", "action": "fade-out", "dur": 0.2}]
    _kit(here, blocks={"boxed-note": {"leave": leave}})
    scene = _placed({"at": 5, "target": "note", "action": "leave"})
    board, _, _ = kits.expand(parse(_board(here, scene)), here)
    last = board["scenes"][0]["canvas"]["timeline"][-1]
    assert (last["at"], last["target"]) == (5, "note-box")


def test_blocks_over_a_template_scene(here: Path) -> None:
    tag = {"type": "name-tag", "name": "Ann", "role": "maths", "at": [60, 560, 540, 114]}
    path = _board(here, {"title": {"text": "Hello"}, "dur": 4, "overlays": [tag, dict(tag)]})
    resolved = load_board(path)
    assert not _errors(path)
    ids = [e.get("id") for e in resolved.board["scenes"][0]["overlays"]["elements"]]
    assert ids[:2] == ["name-tag", "name-tag-2"]
    tag["name"] = 3 * "A long name "
    out = check(_board(here, {"title": {"text": "Hello"}, "dur": 4, "overlays": [tag]}))
    assert "/scenes/0/overlays/0/name" in [f.pointer for f in out.findings]


def test_an_optional_param_nobody_gave_takes_its_element_away(here: Path) -> None:
    _kit(here, blocks={"name-tag": {"params": {"role": {"required": False}}}})
    board, _, found = kits.expand(parse(_board(here, {"name-tag": {"name": "Ann"}})), here)
    canvas = board["scenes"][0]["canvas"]
    assert not found and [e["id"] for e in canvas["elements"]] == ["bar", "n"]
    assert "r" not in [e["target"] for e in canvas["timeline"]]


def test_what_points_at_a_dropped_element_goes_with_it(here: Path) -> None:
    _kit(here, blocks={"boxed-note": {
        "params": {"text": {"required": False}},
        "elements": [*parse(here / KIT)["blocks"]["boxed-note"]["elements"],
                     {"id": "s", "type": "shape", "at": [0, 0, 9, 9], "fill": "{{color}}"}],
    }})  # fmt: skip
    path = _board(here, {"boxed-note": {"color": "nocolour"}})
    canvas = load_board(path).board["scenes"][0]["canvas"]
    assert [e["id"] for e in canvas["elements"]] == ["s"] and canvas["timeline"] == []
    board, notes, _ = kits.expand(parse(path), here)
    wrong = Finding("/scenes/0/canvas/elements/0/fill", "E-X", "error", "x")
    assert board and kits.source(notes, wrong).pointer == "/scenes/0/boxed-note/color"


def test_list_target_keeps_what_was_not_dropped(here: Path) -> None:
    say = {"type": "agent-message", "at": [0, 0, 400, 90]}
    _kit(here, blocks={"two": {
        "params": {"text": {}, "more": {"required": False}},
        "elements": [{"id": "a", **say, "text": "{{text}}"}, {"id": "b", **say, "text": "{{more}}"},
                     {"id": "c", **say, "text": "{{text}} {{text}}"}],
        "timeline": [{"at": 0, "target": ["a", "b", "c"], "action": "stream", "cps": 10}],
    }})  # fmt: skip
    board, _, _ = kits.expand(parse(_board(here, {"two": {"text": "word"}})), here)
    canvas = board["scenes"][0]["canvas"]
    entry = canvas["timeline"][0]
    assert entry["target"] == [e["id"] for e in canvas["elements"]] and len(entry["target"]) == 2
    assert entry["dur"] == 0.9  # the longest text's nine letters


def test_list_moved_to_a_place_stays_in_its_container(here: Path) -> None:
    dot = {"type": "shape", "kind": "rect", "at": [0, 0, 20, 20]}
    elements = [{"id": "c", "type": "card", "at": [0, 0, 400, 300]},
                *({"id": i, "in": "c", **dot} for i in "ab"), {"id": "z", **dot}]  # fmt: skip
    for targets, moved, errors in ((["a", "b"], False, 0), (["z"], True, 0), (["a", "z"], True, 1)):
        go = {"at": 0, "target": targets, "action": "animate", "to": {"at": [10, 200]}}
        _kit(here, blocks={"go": {"at": [100, 300], "size": [400, 300],
                                  "elements": elements, "timeline": [go]}})  # fmt: skip
        path = _board(here, {"go": {}})
        board, _, found = kits.expand(parse(path), here)
        assert len(found) == errors
        if not errors:
            to = board["scenes"][0]["canvas"]["timeline"][0]["to"]
            assert (to["at"] != [10, 200]) is moved


def test_text_with_braces_is_text(here: Path) -> None:
    board, _, _ = kits.expand(parse(_board(here, {"boxed-note": {"text": "{{pad}}"}})), here)
    assert board["scenes"][0]["canvas"]["elements"][0]["items"][0]["text"] == "{{pad}}"


def test_board_vars_fill_params(here: Path) -> None:
    path = _board(here, {"boxed-note": {"text": "{{n}} stars", "pad": "{{p}}"}},
                  vars={"n": 7, "p": {"value": 20, "type": "number"}})  # fmt: skip
    resolved = load_board(path)
    els = {e["id"]: e for e in resolved.board["scenes"][0]["canvas"]["elements"]}
    assert resolved.ok and els["box"]["pad"] == 20 and els["t"]["text"] == "7 stars"


def test_the_board_wins_over_its_style_key_by_key(here: Path) -> None:
    board = kits.expand(parse(_board(here, NOTE, theme={"palette": {"primary": "#112233"}})), here)[
        0
    ]
    assert board["theme"]["palette"] == {
        "primary": "#112233", "secondary": "#FFD166", "accents": ["#FF5D8F"],
    }  # fmt: skip
    assert board["preset"] == "youtube"


def test_a_vertical_video_keeps_the_block_in_its_safe_area(here: Path) -> None:
    tag = {"name-tag": {"name": "Ann Smith", "role": "maths"}}
    out = check(_board(here, NOTE, tag, preset="youtube-shorts"))
    assert not [f for f in out.findings if f.severity == "error"]


def test_a_smaller_preset_of_the_same_shape_draws_the_same_picture(here: Path) -> None:
    board, _, _ = kits.expand(parse(_board(here, NOTE, preset="readme-gif")), here)
    assert board["scenes"][0]["canvas"]["size"] == [1920, 1080]


def test_extends_lists_only_the_differences(here: Path) -> None:
    child = {
        "extends": "my-channel",
        "theme": {"palette": {"primary": "#00ff00"}},
        "blocks": {"boxed-note": {"params": {"pad": {"default": 90}}}},
    }
    _write(here / "reelspec/kits/shorts/kit.yaml", child)
    kit = kits.load("shorts", here)
    assert kit.data["theme"]["palette"]["secondary"] == "#FFD166"
    assert kit.blocks["boxed-note"]["params"]["pad"] == {"type": "number", "default": 90}
    assert set(kit.blocks) >= {"big-word", "name-tag"}


def test_a_project_style_wins_over_the_home_one(here: Path, _own_home: Path) -> None:
    for name in ("my-channel", "other"):
        _write(_own_home / f".reelspec/kits/{name}/kit.yaml", {"description": "home"})
    assert kits.load("other", here).data["description"] == "home"
    assert kits.load("my-channel", here).data["description"] != "home"


def test_check_and_render_stop_at_a_style_that_does_not_load(here: Path) -> None:
    for scene, header, code in (
        (NOTE, {"kit": "nope"}, "E-KIT"),
        ({"boxed-note": {}}, {}, "E-BLOCK"),
        (_placed({"at": 1, "target": "x", "action": "play"}), {}, "E-BLOCK"),
    ):
        path = _board(here, scene, **header)
        assert [f.code for f in check(path).findings if f.severity == "error"] == [code]
        assert [f.code for f in check_file(path) if f.severity == "error"] == [code]
        assert not still(path, 0, here / "x.png", force=True).outputs


@pytest.mark.parametrize("name", ["../my-channel", "a/b", "", 3, "nope", "/etc"])
def test_a_style_that_is_not_there(here: Path, name: Any) -> None:
    assert _said(_board(here, NOTE, kit=name)) == [("E-KIT", "/kit")]


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"blocs": {}}, "blocs"),
        ({"extends": "my-channel"}, "extends itself"),
        ({"blocks": {"title": {"elements": [{"type": "text"}]}}}, "built-in"),
        ({"blocks": {"boxed-note": {"params": {"at": {}}}}}, "'at' is a field"),
        ({"blocks": {"boxed-note": {"size": [1]}}}, "/blocks/boxed-note/size"),
    ],
)
def test_a_wrong_style_names_its_file(here: Path, change: Json, says: str) -> None:
    _kit(here, **change)
    (found,) = _errors(_board(here, NOTE))
    assert (found.code, found.pointer) == ("E-KIT", "/kit")
    assert says in found.message


def test_a_style_runs_no_code(here: Path) -> None:
    kit = here / KIT
    kit.write_text("theme: !!python/object/apply:os.system ['touch owned']\n", encoding="utf-8")
    (kit.parent / "__init__.py").write_text("raise SystemExit\n", encoding="utf-8")
    assert _said(_board(here, NOTE)) == [("E-KIT", "/kit")]
    assert not Path("owned").exists()


SVG = "http://www.w3.org/2000/svg"
LOGO = f"<svg xmlns='{SVG}' width='10' height='10'><rect width='9' height='9'/></svg>"


def test_a_styles_files_come_from_its_folder_and_nowhere_else(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    (folder / "media" / "logo.svg").write_text(LOGO, encoding="utf-8")
    (here / "secret.svg").write_text(LOGO, encoding="utf-8")
    (folder / "media" / "link.svg").symlink_to(here / "secret.svg")

    def card(src: str) -> Path:
        _kit(here, blocks={"card-end": {"elements": [{"type": "image", "src": src}]}})
        return _board(here, {"card-end": {}})

    good = load_board(card("media/logo.svg"))
    assert good.ok and "svg" in good.board["scenes"][0]["canvas"]["elements"][0]["src"]
    for src in ("media/link.svg", "media/../../../../secret.svg", "media/none.svg"):
        assert _said(card(src)) == [("E-ASSET", "/scenes/0/card-end")], src
    # the author's own path stays the board's
    _kit(here, blocks={"pic": {"params": {"src": {"type": "image"}},
                               "elements": [{"type": "image", "src": "{{src}}"}]}})  # fmt: skip
    assert load_board(_board(here, {"pic": {"src": "secret.svg"}})).ok
    assert _said(_board(here, {"pic": {"src": "media/logo.svg"}})) == [
        ("E-ASSET", "/scenes/0/pic/src")
    ]


def test_brand_locks_of_a_style_hold(here: Path) -> None:
    _kit(here, theme={"brand": {"lock": ["palette"]}})
    assert not _errors(_board(here, NOTE))
    path = _board(here, NOTE, theme={"palette": {"primary": "#112233"}})
    assert _said(path) == [("E-BRAND-LOCK", "/theme/palette/primary")]

    named = _board(here, NOTE, theme="neon")  # a whole other theme
    assert _said(named) == [("E-BRAND-LOCK", "/theme")]
    raw = parse(_board(here, NOTE))  # `looks` changes themes, and says what is locked
    label, tile = look_tiles(raw, here, ["clean"], [])[0]
    assert label == "clean" and not [
        f for f in resolve(tile, here).findings if f.severity == "error"
    ]


def test_the_hash_of_build_is_the_same_in_another_folder(here: Path, tmp_path: Path) -> None:
    other = tmp_path / "copy"
    path = _board(here, NOTE)
    shutil.copytree(here / "reelspec", other / "reelspec")
    shutil.copy(path, other / "b.yaml")
    (other / ".git").mkdir()
    assert build.input_hash(path) == build.input_hash(other / "b.yaml")


def test_a_changed_style_is_a_changed_input_of_build(here: Path) -> None:
    path = _board(here, NOTE)
    before = build.input_hash(path)
    assert build.input_hash(path) == before
    _kit(here, theme={"palette": {"secondary": "#00ff00"}})
    assert build.input_hash(path) != before


def test_expanding_leaves_the_authors_board_alone(here: Path) -> None:
    raw = parse(_board(here, _placed({"at": 1, "target": "note", "action": "play"})))
    before = copy.deepcopy(raw)
    kits.expand(raw, here)
    assert raw == before


def test_every_place_a_block_names_moves_with_it(here: Path) -> None:
    block = {
        "size": [1000, 500],
        "elements": [
            {"id": "a", "type": "shape", "at": ["50%", 0, 100, 100]},
            {"id": "c", "type": "cursor", "target": [10, 20]},
        ],
        "timeline": [
            {"at": 0, "target": "a", "action": "animate", "to": {"at": [100, 100]}},
            {"at": 0, "target": "c", "action": "move", "to": [30, 40]},
        ],
    }
    _kit(here, blocks={"tour": block})
    path = _board(here, {"tour": {}})
    assert not _errors(path)
    canvas = load_board(path).board["scenes"][0]["canvas"]
    assert [e.get("at", e.get("target")) for e in canvas["elements"]] == [
        [960, 290, 100, 100], [470, 310],
    ]  # fmt: skip
    assert [e["to"] for e in canvas["timeline"]] == [{"at": [560, 390]}, [490, 330]]


def test_a_block_element_without_a_place_sits_in_its_block(here: Path) -> None:
    _kit(here, blocks={"plain": {"size": [800, 200], "elements": [{"type": "text", "text": "a"}]}})
    canvas = load_board(_board(here, {"plain": {}})).board["scenes"][0]["canvas"]
    assert canvas["elements"][0]["at"] == [560, 440]


@pytest.mark.parametrize("at", ["soon", "+x", None, True, -1, {"x": 1}])
def test_a_wrong_time_of_play_is_reported(here: Path, at: Any) -> None:
    path = _board(here, _placed({"at": at, "target": "note", "action": "play"}))
    assert _said(path) == [("E-BLOCK", "/scenes/0/canvas/timeline/0/at")]


def test_a_relation_across_a_blocks_edge_is_reported(here: Path) -> None:
    scene = _placed()
    scene["canvas"]["elements"].append({"type": "text", "text": "x", "below": "note-t"})
    (found,) = _errors(_board(here, scene))
    assert (found.code, found.pointer) == ("E-LAYOUT", "/scenes/0/canvas/elements/1/below")
    assert "'note'" in found.message
    scene["canvas"]["elements"][1]["below"] = "note"
    assert not _errors(_board(here, scene))


def test_a_styles_paths_are_its_own_and_its_words_stay(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    (folder / "media" / "a.svg").write_text(LOGO, encoding="utf-8")
    (here / "secret.svg").write_text(LOGO, encoding="utf-8")
    card = {"type": "card", "title": "media/buyers", "text": "media/a.svg"}
    diff = {"type": "diff", "file": "media/a.svg", "lines": ["+a"]}
    for src, ok in (("./media/a.svg", True), ("secret.svg", False)):
        _kit(here, blocks={"c": {"elements": [card, diff, {"type": "image", "src": src}]}})
        path = _board(here, {"c": {}})
        assert load_board(path).ok == ok
        first, second, _ = kits.expand(parse(path), here)[0]["scenes"][0]["canvas"]["elements"]
        assert (first["title"], first["text"]) == ("media/buyers", "media/a.svg")
        assert second["file"] == "media/a.svg"


def test_a_params_file_is_the_styles_only_where_it_fills_a_file(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    for name in ("a.svg", "b.svg"):
        (folder / "media" / name).write_text(LOGO, encoding="utf-8")
    (here / "mine.svg").write_text(LOGO, encoding="utf-8")
    own = "kit:my-channel/media/"
    pic = {"type": "image", "src": "{{p}}"}
    rows = {"type": "list", "items": "{{l}}"}
    listed = {"type": "list", "default": ["media/app.json"]}

    def drawn(param: Json, given: Json, src: str = "{{p}}", **header: Any) -> Any:
        block = {"params": {"p": param, "l": listed}, "elements": [{**pic, "src": src}, rows]}
        _kit(here, blocks={"c": block})
        path = _board(here, {"c": given}, **header)
        assert load_board(path).ok, load_board(path).findings
        els = kits.expand(parse(path), here)[0]["scenes"][0]["canvas"]["elements"]
        assert els[1]["items"] == ["media/app.json"]
        return els[0]["src"]

    either = {"default": "media/a.svg", "options": ["media/a.svg", "media/b.svg"]}
    assert drawn({"default": "media/a.svg"}, {}) == own + "a.svg"
    assert drawn({"default": "media/a.svg"}, {"p": "mine.svg"}) == "mine.svg"
    assert drawn({"type": "image", **either}, {}) == own + "a.svg"
    assert drawn(either, {"p": "media/b.svg"}) == own + "b.svg"
    assert (
        drawn(
            {"type": "text", "default": "a", "options": ["a", "b"]}, {"p": "b"}, "media/{{p}}.svg"
        )
        == own + "b.svg"
    )

    child = here / "reelspec" / "kits" / "kid"
    (child / "media").mkdir(parents=True)
    (child / "media" / "c.svg").write_text(LOGO, encoding="utf-8")
    change = {"c": {"params": {"p": {"default": "media/c.svg", "options": ["media/c.svg"]}}}}
    _write(child / "kit.yaml", {"extends": "my-channel", "blocks": change})
    assert drawn(either, {}, kit="kid") == "kit:kid/media/c.svg"
    _write(child / "kit.yaml", {"extends": "my-channel", "blocks": {"c": {"use": "It."}}})
    assert drawn(either, {}, kit="kid") == own + "a.svg"


def test_pictures_inside_a_list_param_are_the_styles(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    (folder / "media" / "a.svg").write_text(LOGO, encoding="utf-8")
    (here / "mine.svg").write_text(LOGO, encoding="utf-8")
    ada = {"name": "media/a.svg", "photo": "media/a.svg"}
    block = {
        "params": {
            "people": {"type": "list", "default": [ada]},
            "logos": {"type": "list", "default": ["media/a.svg", {"src": "media/a.svg"}]},
            "n": {"default": "a"},
        },
        "elements": [
            {"type": "team", "people": "{{people}}", "at": [80, 80, 900, 300]},
            {"type": "logo-wall", "logos": "{{logos}}", "at": [80, 500, 900, 300]},
            {"type": "image", "src": "media/{{n}}.svg", "at": [80, 900, 90, 90]},
        ],
    }
    _kit(here, blocks={"c": block})
    own = "kit:my-channel/media/a.svg"
    path = _board(here, {"c": {}})
    assert load_board(path).ok, load_board(path).findings
    team, wall, pic = kits.expand(parse(path), here)[0]["scenes"][0]["canvas"]["elements"]
    assert team["people"] == [{"name": "media/a.svg", "photo": own}]
    assert wall["logos"] == [own, {"src": own}] and pic["src"] == own
    path = _board(here, {"c": {"people": [{"name": "Me", "photo": "mine.svg"}]}})
    assert load_board(path).ok
    team = kits.expand(parse(path), here)[0]["scenes"][0]["canvas"]["elements"][0]
    assert team["people"][0]["photo"] == "mine.svg"


def test_a_styles_file_may_have_spaces_in_its_name(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    for root in (folder, here):
        (root / "media").mkdir(exist_ok=True)
        (root / "media" / "my logo.svg").write_text(LOGO, encoding="utf-8")
    src = "media/my logo.svg"
    block = {
        "params": {"p": {"type": "image", "default": src}},
        "elements": [{"type": "image", "src": src}, {"type": "image", "src": "{{p}}"}],
    }
    _kit(here, blocks={"c": block}, theme={"brand": {"logo": src}})
    path = _board(here, {"c": {}})
    assert load_board(path).ok, load_board(path).findings
    board = kits.expand(parse(path), here)[0]
    own = "kit:my-channel/" + src
    assert [e["src"] for e in board["scenes"][0]["canvas"]["elements"]] == [own, own]
    assert board["theme"]["brand"]["logo"] == own


@pytest.mark.parametrize("src", ["media/a.png", "{{p}}"])
def test_a_box_of_a_picture_is_read_beside_it(here: Path, src: str) -> None:
    folder = (here / KIT).parent
    boxes = {"size": [40, 40], "boxes": {"x": [4, 4, 9, 9]}}
    for root, name in ((folder, "a"), (here, "mine")):
        (root / "media").mkdir()
        Image.new("RGB", (40, 40)).save(root / "media" / f"{name}.png")
        (root / "media" / f"{name}.boxes.json").write_text(json.dumps(boxes))
    block = {
        "params": {"p": {"type": "image", "default": "media/a.png"}},
        "elements": [
            {"id": "i", "type": "image", "src": src, "at": [80, 80, 400, 400]},
            {"id": "h", "type": "highlight", "target": f"box:{src}#x"},
        ],
        "timeline": [{"at": 0, "target": "h", "action": "draw"}],
    }
    _kit(here, blocks={"c": block})
    given = [{}] if src != "{{p}}" else [{}, {"p": "media/mine.png"}]
    for params in given:
        for scene in ({"c": params}, _placed(type="c", text=None, **params)):
            path = _board(here, scene)
            assert not _bad(path)


def _bad(path: Path) -> list[Finding]:
    return [f for f in check_file(path) if f.severity == "error"]


def test_a_box_of_a_picture_nobody_gave_goes_with_it(here: Path) -> None:
    box = "box:{{p}}#x"
    block = {
        "params": {"p": {"type": "image"}},
        "elements": [
            {"id": "i", "type": "image", "src": "{{p}}", "at": [80, 80, 400, 400]},
            {"id": "h", "type": "highlight", "target": box},
            {"id": "t", "type": "text", "text": "Hi", "at": [80, 600]},
        ],
        "timeline": [
            {"at": 0, "target": "camera", "action": "zoom-to", "to": box},
            {"at": 1, "target": box, "action": "fade-in"},
        ],
    }
    _kit(here, blocks={"c": block})
    assert not _bad(_board(here, {"c": {}}))


def test_before_after_finds_its_elements_in_a_block(here: Path) -> None:
    text = {"type": "text", "at": [0, 0, 400, 200]}
    block: Json = {
        "params": {"b": {}},
        "size": [900, 600],
        "elements": [
            {**text, "id": "a", "text": "One"},
            {**text, "id": "c", "text": "{{b}}"},
            {"id": "w", "type": "before-after", "before": {"id": "a"}, "after": {"id": "c"}},
        ],
    }
    block["elements"][2]["at"] = [0, 0, 800, 500]
    _kit(here, blocks={"c": block})
    path = _board(here, _placed(type="c", text=None, b="Two"))
    assert load_board(path).ok, load_board(path).findings
    path = _board(here, {"c": {}})  # nobody gave `after`: the wipe goes with it
    assert load_board(path).ok, load_board(path).findings
    assert len(kits.expand(parse(path), here)[0]["scenes"][0]["canvas"]["elements"]) == 1


def test_a_picture_named_like_an_element_stays_a_picture(here: Path) -> None:
    for name in ("before.svg", "after.svg"):
        (here / name).write_text(LOGO, encoding="utf-8")
    block = {
        "params": {"b": {"type": "image"}, "a": {"type": "image"}},
        "size": [900, 600],
        "elements": [
            {"id": "before", "type": "text", "text": "box: see notes.txt", "at": [0, 520]},
            {"type": "before-after", "before": "{{b}}", "after": "{{a}}", "at": [0, 0, 800, 500]},
        ],
    }
    _kit(here, blocks={"c": block})
    path = _board(here, _placed(type="c", text=None, b="before.svg", a="after.svg"))
    assert not _bad(path)
    assert "kit:" not in str(kits.expand(parse(path), here)[0]["scenes"])


def test_a_theme_file_in_a_style_names_the_styles_files(here: Path) -> None:
    folder = (here / KIT).parent
    (folder / "media").mkdir()
    (folder / "media" / "a.svg").write_text(LOGO, encoding="utf-8")
    _write(folder / "base.yaml", {"brand": {"logo": "media/a.svg"}})
    _write(folder / "brand.yaml", {"extends": "base.yaml", "accent": "#ff0000"})
    _kit(here, theme="brand.yaml", blocks={"c": {"elements": [{"type": "brand-logo"}]}})
    path = _board(here, {"c": {}})
    assert load_board(path).ok, load_board(path).findings


ODD: list[Any] = [None, 3, [[]], {"a": 1}]


def _spots(node: Any, at: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    items = node.items() if isinstance(node, dict) else enumerate(node)
    out = []
    for k, v in items:
        out += [(*at, k), *(_spots(v, (*at, k)) if isinstance(v, dict | list) else [])]
    return out


def _with(doc: Any, spot: tuple[Any, ...], value: Any) -> Any:
    doc = copy.deepcopy(doc)
    node = doc
    for k in spot[:-1]:
        node = node[k]
    node[spot[-1]] = value
    return doc


def test_no_odd_value_in_a_style_or_a_board_breaks_the_expansion(here: Path) -> None:
    """A wrong value is a finding, here or from the schema after it, never a traceback."""
    scene = _placed(
        {"at": 1, "target": "note", "action": "play"},
        {"at": 5, "target": "note", "action": "leave"},
    )
    group = {"type": "group", "id": "g", "items": ["a"]}
    blocks = {"g": {"elements": [{"id": "a", "type": "shape"}, group]}}
    _kit(here, blocks=blocks)
    board = parse(_board(here, scene, NOTE, {"canvas": {"elements": [{"type": "g"}]}}))
    for spot in _spots(board):
        for odd in ODD:
            changed = _with(board, spot, odd)
            kits.expand(changed, here)
    kit = parse(here / KIT)
    kit["blocks"] = {k: kit["blocks"][k] for k in ("boxed-note", "g")}
    for extends in ({}, {"extends": "base"}):
        _write(here / "reelspec/kits/base/kit.yaml", kit)
        for spot in _spots(kit):
            for odd in ODD:
                _write(here / KIT, _with(kit, spot, odd) | extends)
                kits.expand(board, here)


# --- the blocks every video has ------------------------------------------------------


@pytest.mark.parametrize("preset", ["youtube", "youtube-shorts", "readme-gif"])
def test_ready_blocks_work_without_a_style(tmp_path: Path, preset: str) -> None:
    names = ("hook", "name-tag", "subscribe")
    scenes = [{n: kits.example(kits.shipped()[n])} for n in names]
    path = _write(
        tmp_path / "board.yaml",
        {"version": 1, "title": "Ready", "preset": preset, "scenes": scenes},
    )
    assert check(path).findings == []


@pytest.mark.parametrize("theme", ["default", "neon", "technical"])  # the widest letters
def test_ready_blocks_fit_the_letters_they_promise(tmp_path: Path, theme: str) -> None:
    scenes: list[Any] = [
        {"title-card": {"title": "Why your best videos lose out", "line": "One line"}},
        {"hook": {"text": "Why your videos lose out", "punch": "in only a minute"}},
        {"name-tag": {"name": "Maximiliana Fernande", "role": "Head of a department"}},
        {"subscribe": {"channel": "My big channel now"}},
        {"key-points": {"title": "What you really get from it all", "one": "Write what happens"}},
        {"sign-off": {"text": "Why your videos lose out", "where": "example.com"}},
    ]
    look = {"preset": "youtube", "theme": {"name": theme}, "scenes": scenes}
    path = _write(tmp_path / "board.yaml", {"version": 1, "title": "Long", **look})
    assert [f for f in check(path).findings if f.code in ("E-OVERFLOW", "W-CROWDED")] == []


def test_a_board_without_blocks_is_left_alone(tmp_path: Path) -> None:
    board = {"version": 1, "scenes": [{"title": {"text": "Hi"}}, {"overlays": []}]}
    assert kits.expand(board, tmp_path) == (board, None, [])


def test_a_ready_block_keeps_the_boards_own_look(tmp_path: Path) -> None:
    board = {"version": 1, "scenes": [{"hook": {"text": "Hi"}}], "theme": {"name": "bold"}}
    out, notes, found = kits.expand(board, tmp_path)
    assert not found and notes is not None
    assert out["theme"] == {"name": "bold"} and not {"preset", "defaults"} & set(out)
    wrong = Finding("/theme/name", "E-THEME", "error", "x")
    assert kits.source(notes, wrong) == wrong  # no style to blame


def test_a_wrong_param_of_a_ready_block_is_told(tmp_path: Path) -> None:
    board = {"version": 1, "scenes": [{"hook": {"txt": "Hi"}}]}
    _, _, found = kits.expand(board, tmp_path)
    assert {(f.pointer, f.code) for f in found} == {
        ("/scenes/0/hook/txt", "E-BLOCK"),
        ("/scenes/0/hook/text", "E-BLOCK"),
    }


def test_a_styles_block_goes_before_the_ready_one(here: Path) -> None:
    board, _, found = kits.expand(parse(_board(here, {"hook": {"text": "Hi"}})), here)
    assert not found and "unit" in str(board["scenes"][0])  # the sample style has no `hook`
    one = {"params": {"text": {}}, "elements": [{"id": "mine", "type": "text", "text": "{{text}}"}]}
    _kit(here, blocks={"hook": one})
    board, _, found = kits.expand(parse(_board(here, {"hook": {"text": "Hi"}})), here)
    assert not found and "mine" in str(board["scenes"][0])


def test_the_subscribe_block_takes_a_picture(tmp_path: Path) -> None:
    Image.new("RGB", (300, 300), "purple").save(tmp_path / "me.png")
    given = {"channel": "Eighteen letters ab", "photo": "me.png"}
    board = {"version": 1, "title": "t", "preset": "youtube", "scenes": [{"subscribe": given}]}
    path = _write(tmp_path / "board.yaml", board)
    assert check(path).findings == []
    boxes = _boxes(path)
    assert boxes["n"][0] >= boxes["pic"][0] + boxes["pic"][2]  # beside it, not under it

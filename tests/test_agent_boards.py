"""What fresh agents wrote in the v0.2 eval (evals/v0.2, task T15) and tripped on.

- A canvas on a GIF preset is designed in the GIF's own px (readme-gif: 800x450), so UI
  kit text at its natural sizes stays above the 12 px floor in the downscaled GIF.
- Text inside a frame, and on accent fills (callout, badge, primary button), contrasts with
  its own container: frames set the surface tokens their elements read (`--panel`, `--dim`,
  ...), and text on an accent picks black or white from that accent.
- A `set` entry takes the target's fields beside `action` (`text: Saved`) as well as under
  `props`.
- `overlays` written inside `canvas:` gets a finding that says where they go.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas, render
from reelspec.checks.static import static_checks
from reelspec.model import parse, validate
from reelspec.presets import design_size, preset
from reelspec.resolve import resolve


def _write(tmp_path: Path, board: dict[str, Any]) -> Path:
    p = tmp_path / "board.json"
    p.write_text(json.dumps(board))
    return p


def _canvas_board(elements: list[Any], tl: list[Any] | None = None, **canvas: Any) -> Any:
    scene = {"dur": 2.5, "canvas": {"elements": elements, "timeline": tl or [], **canvas}}
    return {"version": 1, "title": "t", "preset": "readme-gif", "scenes": [scene]}


def test_canvas_design_size_is_the_narrowest_output() -> None:
    assert design_size(preset("readme-gif")) == (800, 450)  # GIF 800 wide
    assert design_size(preset("x")) == (800, 450)
    assert design_size(preset("instagram-square")) == (1080, 1080)  # no GIF output
    assert design_size(preset("blog-walkthrough")) == (1080, 608)


UI: list[dict[str, Any]] = [
    {"id": "win", "type": "frame-browser", "skin": "chrome", "at": [40, 20, 720, 410],
     "url": "lintly.dev/report", "title": "Lintly"},
    {"id": "card", "type": "card", "in": "win", "at": [20, 16, 330, 300], "title": "Issues found",
     "text": "Three issues"},
    {"id": "issues", "type": "list", "in": "card", "at": [16, 70, 296, 200],
     "items": ["Unused variable", "Missing semicolon"]},
    {"id": "todo", "type": "checklist", "in": "win", "at": [370, 30, 320, 140],
     "items": [{"text": "Review first issue", "done": False}]},
    {"id": "go", "type": "button", "in": "win", "at": [370, 200], "text": "Apply fix"},
    {"id": "note", "type": "callout", "text": "Fix this first", "target": "issues",
     "side": "right"},
    {"id": "tag", "type": "badge", "text": "new", "target": "go"},
]  # fmt: skip


@pytest.mark.parametrize("skin", ["chrome", "safari"])
def test_ui_kit_in_a_light_frame_on_readme_gif_is_legible(tmp_path: Path, skin: str) -> None:
    elements = [{**UI[0], "skin": skin}, *UI[1:]]
    out = render.check(_write(tmp_path, _canvas_board(elements)))
    found = [(f.pointer, f.code, f.message) for f in out.findings]
    assert not [f for f in found if f[1] in ("E-FONT-MIN", "W-CONTRAST")], found


def test_ui_kit_in_a_dark_frame_and_a_device_contrasts(tmp_path: Path) -> None:
    elements = [
        {"id": "win", "type": "frame-window", "skin": "macos-dark", "at": [20, 20, 420, 400]},
        {"id": "c", "type": "card", "in": "win", "at": [16, 16, 380, 200], "title": "Dark card",
         "text": "Body text"},
        {"id": "ph", "type": "frame-device", "skin": "iphone", "at": [520, 10, 210, 430]},
        {"id": "m", "type": "modal", "in": "ph", "title": "Stay on track", "text": "Allow?",
         "buttons": ["Later", "Allow"]},
    ]  # fmt: skip
    out = render.check(_write(tmp_path, _canvas_board(elements)))
    found = [(f.pointer, f.code, f.message) for f in out.findings]
    assert not [f for f in found if f[1] == "W-CONTRAST"], found


def test_explicit_canvas_size_still_wins(tmp_path: Path) -> None:
    text = {"type": "text", "text": "Tiny", "size": 12, "at": [100, 100]}
    out = render.check(_write(tmp_path, _canvas_board([text], size=[1280, 720])))
    assert [f.code for f in out.findings] == ["E-FONT-MIN"]  # 12 px at 1280 shows at 7.5


def test_font_min_names_the_design_size(tmp_path: Path) -> None:
    text = {"type": "text", "text": "Tiny", "size": 9, "at": [100, 100]}
    out = render.check(_write(tmp_path, _canvas_board([text])))
    (f,) = out.findings
    assert f.code == "E-FONT-MIN" and "800x450" in f.message


SET_ELEMENTS = [
    {"id": "ask", "type": "prompt-box", "at": [20, 20, 700, 70]},
    {"id": "tool", "type": "tool-call", "at": [20, 120, 700, 100], "name": "edit_file",
     "status": "running"},
]  # fmt: skip


def _static(board: Any) -> list[tuple[str, str]]:
    resolved = resolve(board, Path("."))
    found = resolved.findings or static_checks(resolved.board)
    return [(f.pointer, f.code) for f in found]


def test_set_takes_fields_beside_action() -> None:
    tl = [
        {"at": 0.3, "target": "ask", "action": "set", "text": "Why?"},
        {"at": 1, "target": "tool", "action": "set", "status": "done", "result": "patched"},
        {"at": 1.5, "target": "tool", "action": "set", "props": {"args": "a.py"}, "dur": 0},
    ]
    assert _static(_canvas_board(SET_ELEMENTS, tl)) == []


def test_set_shorthand_is_checked_against_the_target() -> None:
    tl = [{"at": 0.3, "target": "ask", "action": "set", "colour": "red"}]
    assert _static(_canvas_board(SET_ELEMENTS, tl)) == [("/scenes/0/canvas/timeline/0", "E-ACTION")]
    tl = [{"at": 0.3, "target": "ask", "action": "set", "props": {"text": 3}}]
    assert _static(_canvas_board(SET_ELEMENTS, tl)) == [
        ("/scenes/0/canvas/timeline/0/props", "E-ACTION")
    ]
    tl = [{"at": 0.3, "target": "ask", "action": "set"}]  # nothing to set
    assert _static(_canvas_board(SET_ELEMENTS, tl)) == [("/scenes/0/canvas/timeline/0", "E-ACTION")]


def test_set_shorthand_changes_the_frame(tmp_path: Path) -> None:
    short = [{"at": 0.3, "target": "ask", "action": "set", "text": "Why does it drop?"}]
    long = [{"at": 0.3, "target": "ask", "action": "set", "props": {"text": "Why does it drop?"}}]
    shots = []
    for tl in (short, long, []):
        p = _write(tmp_path, _canvas_board(SET_ELEMENTS[:1], tl))
        out = render.still(p, 1.0, tmp_path / "s.png")
        assert out.outputs, out.findings
        shots.append(out.outputs["png"].read_bytes())
    assert shots[0] == shots[1] != shots[2]


def test_overlays_inside_canvas_says_where_they_go() -> None:
    board = _canvas_board(
        [{"type": "text", "text": "Hi", "at": [10, 10]}],
        overlays=[{"type": "footnote", "text": "Simulated"}],
    )
    (f,) = validate(board)
    assert f.pointer == "/scenes/0/canvas/overlays" and f.code == "E-SCHEMA"
    assert "/scenes/0/overlays" in f.message


def test_skill_canvas_example_checks_clean(tmp_path: Path) -> None:
    skill = (Path(__file__).parents[1] / "skills" / "reelspec/references/canvas.md").read_text()
    block = skill.split("# preset: readme-gif  ->  design space 800x450\n", 1)[1]
    scenes = "".join("  " + line + "\n" for line in block.split("```", 1)[0].splitlines())
    board = tmp_path / "board.yaml"
    board.write_text(f"version: 1\ntitle: t\npreset: readme-gif\nscenes:\n{scenes}")
    assert render.check(board).findings == []


def test_the_skills_first_boards_check_clean(tmp_path: Path) -> None:
    text = (Path(__file__).parents[1] / "skills" / "reelspec" / "SKILL.md").read_text()
    whole, scene, _look = [b.split("```", 1)[0] for b in text.split("```yaml\n")[1:]]
    board = tmp_path / "board.yaml"
    head = "version: 1\ntitle: t\npreset: readme-gif\nscenes:\n"
    for doc in (whole, head + "".join(f"  {line}\n" for line in scene.splitlines())):
        board.write_text(doc)
        assert render.check(board).findings == []


@pytest.mark.parametrize("guide", ["drawings.md", "canvas.md"])
def test_the_board_of_a_guide_checks_clean(tmp_path: Path, guide: str) -> None:
    text = (Path(__file__).parents[1] / "skills/reelspec/references" / guide).read_text()
    board = tmp_path / "board.yaml"
    board.write_text("version: 1" + text.split("```yaml\nversion: 1", 1)[1].split("```", 1)[0])
    assert render.check(board).findings == []


@pytest.mark.parametrize(
    ("move", "codes"),
    [
        ({"action": "along", "path": [[-60, 200], [400, 200]]}, []),
        ({"action": "along", "path": [[-60, 200], [2000, 200]]}, []),
        ({"action": "along", "path": [[-60, 200], [-40, 900]]}, ["E-OVERFLOW"]),
        ({"action": "along", "path": {"x": "t", "y": "0", "t": [0, 3]}}, ["E-OVERFLOW"]),
        ({"action": "animate", "to": {"at": [300, 200]}}, []),
        ({"action": "fade-in"}, ["E-OVERFLOW"]),
    ],
)
def test_what_a_move_brings_in_may_start_off_the_frame(
    move: dict[str, Any], codes: list[str]
) -> None:
    shape = {"id": "leaf", "type": "shape", "at": [-90, 180, 40, 40]}
    board = _canvas_board([shape], [{"at": 0.5, "target": "leaf", "dur": 1, **move}])
    assert [f.code for f in canvas.canvas_checks(board)] == codes


@pytest.mark.parametrize(
    ("before", "path", "x"),
    [
        ([], [[-60, 200], [400, 200]], -80),  # out of sight, not in its own place
        ([{"at": 0, "action": "pop-in"}], [[-60, 200], [400, 200]], -80),
        ([], {"x": "t-2", "y": "0", "t": [0, 2], "unit": 50}, 200),
        ([{"at": 0, "action": "animate", "to": {"at": [500, 180]}}], [[520, 200], [700, 200]], 500),
        ([{"at": 0, "action": "slide-in"}], [[-60, 200], [400, 200]], 300),
        ([{"at": 0, "action": "spotlight"}], [[-60, 200], [400, 200]], -80),
        ([{"at": 0, "action": "wipe-in"}], [[-60, 200], [400, 200]], -80),
        ([{"at": 1, "action": "animate", "to": {"rotate": 360}}], [[-60, 200], [400, 200]], -80),
        ([{"at": 0.5, "action": "set", "props": {"at": [500, 180]}}], [[-60, 9], [9, 9]], 500),
    ],
)
def test_what_goes_along_a_path_first_waits_where_it_starts(
    tmp_path: Path, before: list[dict[str, Any]], path: Any, x: float
) -> None:
    shape = {"id": "leaf", "type": "shape", "at": [300, 180, 40, 40]}
    moves = [*before, {"at": 1, "action": "along", "path": path}]
    timeline = [{"target": "leaf", "dur": 0.4, **m} for m in moves]
    size = preset("readme-gif").size
    board = render.page_board(
        resolve(_canvas_board([shape], timeline), tmp_path).board, preset("readme-gif")
    )
    with render.Session(size) as page:
        page.load(board)
        box = page.boxes(0.9)[0]["box"]
    left = box["x"] if isinstance(box, dict) else box[0]
    assert left * design_size(preset("readme-gif"))[0] / size[0] == pytest.approx(x, abs=1)


def test_scenery_larger_than_the_frame_is_told_of_depth() -> None:
    land = {"type": "shape", "at": [-20, -12, 840, 474]}  # so that a shake shows no edge
    strip = {"type": "shape", "at": [-20, 400, 840, 80]}
    told = [canvas.canvas_checks(_canvas_board([el]))[0] for el in (land, strip)]
    assert [f.code for f in told] == ["E-OVERFLOW"] * 2
    assert ["depth: 0" in f.message for f in told] == [True, False]
    assert canvas.canvas_checks(_canvas_board([{**land, "depth": 0}])) == []


@pytest.mark.parametrize(
    "durs",  # by a rounding step, frame 525 was in two scenes and frame 393 in none
    [[2.9, 10.8, 3.8, 5.6, 7.2, 3.6], [1.3, 1.2, 1.3, 9.3, 7.9, 1.1]],
)
def test_one_scene_shows_at_a_cut(tmp_path: Path, durs: list[float]) -> None:
    text = {"id": "t", "type": "text", "text": "Hi", "at": [50, 50]}
    scenes = [{"dur": d, "canvas": {"elements": [text]}} for d in durs]
    board = {"version": 1, "title": "t", "defaults": {"transition": "cut"}, "scenes": scenes}
    with render.Session((640, 360)) as page:
        total = page.load(resolve(board, tmp_path).board)["total"]
        times = [i / 30 for i in range(int(total * 30) + 1)]
        assert {len(view["on"]) for view in page.views(times)} == {1}


def test_inline_text_in_a_letterboxed_canvas_is_not_clipped_early(tmp_path: Path) -> None:
    # the canvas is scaled 1.6x onto the 1280 px frame: a clipping ancestor's client size
    # is layout px and must be scaled like its page rect
    msg = {"id": "m", "type": "agent-message", "at": [20, 20, 600, 120], "name": "Ferret",
           "text": "The bug is a wrong default in parse(). I'll patch it."}  # fmt: skip
    out = render.check(_write(tmp_path, _canvas_board([msg])))
    assert out.findings == []


@pytest.mark.parametrize("skin", ["macos-light", "macos-dark"])
def test_signal_colours_read_on_light_and_dark_frames(tmp_path: Path, skin: str) -> None:
    elements = [
        {"id": "win", "type": "frame-window", "skin": skin, "at": [20, 10, 760, 430]},
        {"id": "t", "type": "tool-call", "in": "win", "at": [16, 16, 720, 110], "name": "edit",
         "args": "a.py", "status": "done", "result": "patched"},
        {"id": "r", "type": "tool-call", "in": "win", "at": [16, 136, 340, 60], "name": "run"},
        {"id": "d", "type": "diff", "in": "win", "at": [16, 210, 720, 170], "file": "a.py",
         "lines": [" def f(s):", "-    return 0", "+    return 1"]},
        {"id": "b", "type": "button", "in": "win", "at": [380, 140], "text": "Undo",
         "kind": "secondary"},
    ]  # fmt: skip
    out = render.check(_write(tmp_path, _canvas_board(elements)))
    assert [(f.pointer, f.message) for f in out.findings] == []


def test_a_board_printed_as_json_into_a_yaml_file_keeps_its_emoji(tmp_path: Path) -> None:
    path = tmp_path / "b.yaml"
    path.write_text(json.dumps({"title": "\U0001f600"}))  # written \ud83d\ude00
    assert parse(path) == {"title": "\U0001f600"}
    path = tmp_path / "b.json"
    path.write_text('{"title": "t", "scenes": [{"dur": NaN}]}')
    assert parse(path)["scenes"] == [{"dur": "NaN"}]  # for the schema to refuse

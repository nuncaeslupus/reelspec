"""Skins as data (`src/reelspec/skins/*.yaml`) and the frame elements drawn from them
(`runtime/elements/frames.js`; registry entries and skin resolution in `elements_frames.py`).

Gate: `skins_failing_render == 0`. Every skin gets a canvas scene with its kind's frame
element and a text element inside the frame; a skin fails if the frame leaves the canvas
blank, or `boxes` reports no content box inside the frame that holds the text.
"""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import canvas, timeline
from reelspec.actions import ACTIONS
from reelspec.checks.static import check_file
from reelspec.elements import ELEMENTS
from reelspec.elements_frames import FRAME_KINDS
from reelspec.resolve import resolve
from reelspec.runtime import RUNTIME_PREFIX, Session

ROOT = Path(__file__).resolve().parents[1]
SKIN_DEFECTS = ROOT / "examples" / "defects" / "skin"
SKIN_FILES = sorted((ROOT / "src" / "reelspec" / "skins").glob("*.yaml"))
SIZE = (640, 400)
BG = "#20243a"
FRAME_OF = {kind: name for name, kind in FRAME_KINDS.items()}
WIDE = {"laptop", "ipad", "android-tablet"}

Box = dict[str, float]


def _skins() -> dict[str, str]:
    """Skin name -> kind."""
    return {n: canvas.data_entry("skin", n)["kind"] for n in canvas.registry_names()["skin"]}


def _scene(elements: list[dict[str, Any]]) -> dict[str, Any]:
    return {"canvas": {"size": list(SIZE), "bg": BG, "elements": elements}, "dur": 0.5}


def _frame_scene(skin: str, kind: str) -> dict[str, Any]:
    at = [60, 30, 520, 340]
    if kind == "device":
        at = [120, 40, 400, 300] if skin in WIDE else [220, 10, 200, 380]
    frame = {"id": "f", "type": FRAME_OF[kind], "skin": skin, "at": at}
    text = {"id": "t", "type": "text", "in": "f", "at": [12, 12], "text": "Hello", "size": 18}
    return _scene([frame, text])


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _inside(inner: Box, outer: Box, tol: float = 1.0) -> bool:
    return (
        inner["x"] >= outer["x"] - tol
        and inner["y"] >= outer["y"] - tol
        and inner["x"] + inner["w"] <= outer["x"] + outer["w"] + tol
        and inner["y"] + inner["h"] <= outer["y"] + outer["h"] + tol
    )


def skins_failing_render(session: Session) -> list[str]:
    skins = _skins()
    scenes = [_frame_scene(n, k) for n, k in skins.items()] + [_scene([{"type": "shape"}])]
    board = resolve({"version": 1, "title": "skins", "scenes": scenes}, Path("."))
    assert board.ok, board.findings
    tl = timeline.load(session, board.board)
    session.seek(tl.scenes[-1].start + 0.2)
    blank = session.screenshot("png")
    failing = []
    for name, st in zip(skins, tl.scenes, strict=False):
        t = st.start + 0.2
        session.seek(t)
        shot = session.screenshot("png")
        rows = {r["target"]: r for r in session.boxes(t)}
        frame, text = rows.get("f", {}), rows.get("t", {})
        content = frame.get("content")
        ok = (
            shot != blank
            and content is not None
            and content["w"] > 20
            and content["h"] > 20
            and content["w"] * content["h"] < frame["box"]["w"] * frame["box"]["h"]
            and _inside(content, frame["box"])
            and _inside(text["box"], content)
        )
        if not ok:
            failing.append(name)
    return failing


def test_every_skin_renders_its_frame(session: Session) -> None:
    skins = _skins()
    assert len(skins) == 23
    assert sorted(set(skins.values())) == sorted(FRAME_KINDS.values())
    failing = skins_failing_render(session)
    print(f"skins_failing_render = {len(failing)} of {len(skins)}")
    assert failing == []


def test_skin_set_matches_spec() -> None:
    names = set(_skins())
    systems = ("macos", "windows", "gnome", "kde", "ios", "android")
    oses = {f"{o}-{m}" for o in systems for m in ("light", "dark")}
    rest = {"chrome", "firefox", "safari", "edge", "iphone", "android-phone", "ipad"}
    assert names == oses | rest | {"android-tablet", "laptop", "terminal-light", "terminal-dark"}


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


@pytest.mark.parametrize("path", sorted(SKIN_DEFECTS.glob("*.yaml")), ids=lambda p: p.name)
def test_unknown_skin_reports_e_skin(path: Path) -> None:
    code, pointer = _expected(path)
    assert code == "E-SKIN"
    assert [(f.code, f.pointer) for f in check_file(path)] == [(code, pointer)]


def test_defaults_skin_applies_to_frames() -> None:
    frames = [{"type": name} for name in FRAME_KINDS]
    board = {"version": 1, "title": "d", "defaults": {"skin": "windows-dark"}}
    resolved = resolve({**board, "scenes": [_scene(frames)]}, Path("."))
    assert resolved.ok, resolved.findings
    els = resolved.board["scenes"][0]["canvas"]["elements"]
    skins = [el["_skin"]["name"] for el in els]
    assert skins == ["windows-dark", "chrome", "iphone", "terminal-dark"]
    assert els[1]["_skin"]["window"]["name"] == "windows-dark"  # browser over the OS skin
    plain = resolve({"version": 1, "title": "p", "scenes": [_scene(frames[:1])]}, Path("."))
    assert plain.board["scenes"][0]["canvas"]["elements"][0]["_skin"]["name"] == "macos-light"


def test_skin_files_have_no_embedded_images() -> None:
    assert len(SKIN_FILES) == 4
    banned = re.compile(r"data:|url\(|base64|<svg|\.(png|jpe?g|gif|webp|svg)\b", re.I)
    assert [p.name for p in SKIN_FILES if banned.search(p.read_text())] == []


def test_python_and_js_registries_list_same_names(session: Session) -> None:
    page = session.page.context.new_page()
    page.goto(RUNTIME_PREFIX + "index.html", wait_until="load")
    names = page.evaluate("() => reelspec.registry()")
    page.close()
    assert set(FRAME_KINDS) <= set(ELEMENTS)
    assert sorted(names["elements"]) == sorted(ELEMENTS)
    assert sorted(names["actions"]) == sorted(ACTIONS)


def _frame_skins(skin: Any, *frames: dict[str, Any]) -> Any:
    board = {"version": 1, "title": "d", "defaults": {"skin": skin}}
    return resolve({**board, "scenes": [_scene(list(frames))]}, Path("."))


@pytest.mark.parametrize("key", ["name", "extends"])
def test_defaults_skin_takes_a_mapping_with_knobs(key: str) -> None:
    out = _frame_skins(
        {key: "windows-dark", "radius": 3},
        {"type": "frame-window"},
        {"type": "frame-window", "skin": {"shadow": 0.1}},
        {"type": "frame-window", "skin": {key: "macos-dark"}},
        {"type": "frame-browser"},
        {"type": "frame-device"},
    )
    assert out.ok, out.findings
    skins = [el["_skin"] for el in out.board["scenes"][0]["canvas"]["elements"]]
    assert [s["name"] for s in skins[:3]] == ["windows-dark", "windows-dark", "macos-dark"]
    assert skins[0]["radius"] == skins[1]["radius"] == 3 != skins[2]["radius"]
    assert skins[1]["shadow"] == 0.1
    assert skins[3]["window"]["name"] == "windows-dark"  # the browser's OS window
    assert skins[4]["name"] == "iphone"  # not a window: its own default


def test_defaults_skin_mapping_errors_point_at_the_knob() -> None:
    for skin, code, pointer in (
        ({"name": "amiga"}, "E-SKIN", "/defaults/skin/name"),
        ({"radius": 3}, "E-SKIN", "/defaults/skin"),
        ({"name": "windows-dark", "radius": "big"}, "E-STYLE", "/defaults/skin/radius"),
    ):
        found = _frame_skins(skin, {"type": "frame-window"}).findings
        assert [(f.code, f.pointer) for f in found] == [(code, pointer)], skin

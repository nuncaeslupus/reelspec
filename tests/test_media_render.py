"""Video and picture knobs on the page (v0.7 T5: `runtime/elements/media.js`, backgrounds.js).

A `video` shows extracted frame `floor((t - start) * fps)` of its clip (trim and speed are in
the extract), modulo the clip with `loop`, held on the last frame without; `fit`, `focal`,
`kenburns` and `tint` place and colour `image` and `video` elements and backgrounds.
Fixture clip: `tests/fixtures/media/clip.mp4` (1 s, 160x90, 10 fps).
"""

import io
import math
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session

CLIP = Path(__file__).resolve().parent / "fixtures" / "media" / "clip.mp4"
SIZE = (320, 180)
FPS = 15  # readme-gif

pytestmark = pytest.mark.skipif(shutil.which("ffprobe") is None, reason="needs ffmpeg")


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A board folder with the clip and a 400x100 grey picture, red square at (0.9, 0.5)."""
    d = tmp_path_factory.mktemp("media")
    shutil.copy(CLIP, d / "clip.mp4")
    pic = Image.new("RGB", (400, 100), "#808080")
    pic.paste((255, 0, 0), (350, 40, 370, 60))
    pic.save(d / "wide.png")
    return d


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


@pytest.fixture(autouse=True)
def _cache(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.getbasetemp() / "cache"))


def _scene(elements: list[dict[str, Any]], dur: float = 2.5, bg: Any = "#20243a") -> Any:
    els = elements or [{"type": "shape", "fill": "transparent"}]
    canvas = {"size": list(SIZE), "bg": bg, "elements": els}
    return {"canvas": canvas, "dur": dur, "transition": "cut"}


def _resolved(base: Path, scenes: list[dict[str, Any]]) -> dict[str, Any]:
    board = {"version": 1, "title": "media", "preset": "readme-gif", "scenes": scenes}
    out = resolve(board, base)
    assert out.ok, out.findings
    resolved: dict[str, Any] = out.board
    return resolved


CASES: dict[str, dict[str, Any]] = {
    "v0": {"trim": [0.2, 0.8], "speed": 2, "loop": True},
    "v1": {"trim": [0, 1], "loop": False},
    "v2": {"trim": [0.1, 0.5], "speed": 0.5, "loop": True},
}
BG_VIDEO = {"type": "video", "src": "clip.mp4", "trim": [0, 0.6], "loop": True}


def _expected(t: float, count: int, loop: bool) -> int:
    k = math.floor(t * FPS + 1e-6)
    return k % count if loop else min(k, count - 1)


def test_video_frame_index_matches_trim_speed_loop(base: Path, session: Session) -> None:
    els = [
        {"type": "video", "id": i, "src": "clip.mp4", "at": [10 + 100 * j, 10, 90, 50], **c}
        for j, (i, c) in enumerate(CASES.items())
    ]
    board = _resolved(base, [_scene(els, 2.5), _scene([], 2.0, bg=BG_VIDEO)])
    videos = {el["id"]: el["src"]["video"] for el in board["scenes"][0]["canvas"]["elements"]}
    for i, c in CASES.items():
        span = (c["trim"][1] - c["trim"][0]) / c.get("speed", 1)
        assert abs(videos[i]["count"] - span * FPS) <= 1, (i, videos[i]["count"])
    bg = board["scenes"][1]["canvas"]["bg"]["src"]["video"]
    session.load(board)
    wrong = []
    for t in (0.0, 0.11, 0.25, 0.52, 0.97, 1.41, 2.03, 2.47):
        session.seek(t)
        for i, c in CASES.items():
            shown = session.page.evaluate(
                'i => { const n = document.querySelector(`[data-el="${i}"]`);'
                " const img = [...n.querySelectorAll('img')]"
                ".find((x) => x.style.display !== 'none');"
                " return [Number(n.dataset.frame), img.src]; }",
                i,
            )
            want = _expected(t, videos[i]["count"], c["loop"])
            if shown != [want, board["_media"][videos[i]["key"]][want]]:
                wrong.append((t, i, shown[0], want))
    for t in (2.6, 3.13, 3.9):  # the second scene starts at 2.5
        session.seek(t)
        frame = session.page.evaluate(
            "() => document.querySelector('.bg-layer[data-frame]').dataset.frame"
        )
        want = _expected(t - 2.5, bg["count"], True)
        if int(frame) != want:
            wrong.append((t, "bg", int(frame), want))
    print(f"frame_index_mismatches == {len(wrong)}")
    assert wrong == []


def test_video_clock_and_kenburns_start_when_it_appears(base: Path, session: Session) -> None:
    """A video that fades in at 1 s shows frame 0 there, and its kenburns starts there and
    ends at the scene's end (its own time on screen, not the scene's)."""
    el: dict[str, Any] = {"type": "video", "id": "late", "src": "clip.mp4", "at": [10, 10, 140, 80]}
    el |= {"trim": [0, 1], "loop": False, "kenburns": "in"}
    scene = _scene([el], 3.0)
    scene["canvas"]["timeline"] = [{"at": 1, "target": "late", "action": "fade-in"}]
    board = _resolved(base, [scene])
    session.load(board)
    read = (
        "() => { const n = document.querySelector('[data-el=\"late\"]');"
        " const pic = n.firstChild.firstChild;"
        " return [Number(n.dataset.frame), pic.style.transform]; }"
    )
    got = {}
    for t in (0.5, 1.0, 1.4, 2.0, 3.0):
        session.seek(t)
        got[t] = session.page.evaluate(read)
    frames = {t: g[0] for t, g in got.items()}
    want = {0.5: 0, 1.0: 0, 1.4: 6, 2.0: 14, 3.0: 14}  # floor((t - 1) * 15), held at 14
    print(f"late_frame_mismatches == {sum(frames[t] != want[t] for t in want)}")
    assert frames == want
    scale = {t: float(g[1].split("scale(")[1].rstrip(")")) for t, g in got.items()}
    assert scale[0.5] == scale[1.0] == 1, scale  # held at its start until it appears
    assert 1 < scale[2.0] < 1.15 and abs(scale[3.0] - 1.15) < 1e-6, scale


def test_shared_clip_inlined_once(base: Path) -> None:
    """Two elements and a background on the same clip and settings carry one frame list."""
    v = {"type": "video", "src": "clip.mp4", "trim": [0, 0.6]}
    els = [{**v, "at": [10, 10, 90, 50]}, {**v, "at": [110, 10, 90, 50]}]
    board = _resolved(base, [_scene(els), _scene(els)])
    keys = {el["src"]["video"]["key"] for s in board["scenes"] for el in s["canvas"]["elements"]}
    assert len(keys) == 1 and list(board["_media"]) == list(keys)
    assert "frames" not in board["scenes"][0]["canvas"]["elements"][0]["src"]["video"]


def _shots(session: Session, times: list[float]) -> list[bytes]:
    out = []
    for t in times:
        session.seek(t)
        out.append(session.screenshot("png"))
    return out


def test_video_reverse_seek_equal(base: Path, session: Session) -> None:
    els: list[dict[str, Any]] = [
        {"type": "video", "id": "v", "src": "clip.mp4", "at": [10, 10, 140, 80], "loop": False,
         "fit": "cover", "focal": [0.3, 0.6], "kenburns": "in",
         "tint": {"color": "primary.300", "alpha": 0.25}},
        {"type": "image", "id": "i", "src": "wide.png", "at": [170, 10, 140, 80],
         "kenburns": "left", "tint": {"color": "accent", "alpha": 0.3}, "radius": 8},
        {"type": "video", "id": "w", "src": "clip.mp4", "at": [10, 100, 140, 70], "fit": "contain",
         "kenburns": {"from": 1.2, "to": 1.0, "pan": [0.8, 0.2]}, "loop": True, "speed": 1.5},
        {"type": "image", "id": "j", "src": "wide.png", "at": [170, 100, 140, 70], "fit": "fill"},
    ]  # fmt: skip
    video_bg = {**BG_VIDEO, "fit": "cover", "kenburns": {"from": 1, "to": 1.3, "pan": [0.2, 0.8]},
                "tint": {"color": "bg", "alpha": 0.5}}  # fmt: skip
    image_bg = {"type": "image", "src": "wide.png", "fit": "contain", "focal": [0.9, 0.5],
                "kenburns": "right", "tint": {"color": "#0b5fff", "alpha": 0.2}}  # fmt: skip
    board = _resolved(base, [_scene(els, 1.5, bg=video_bg), _scene(els[:1], 1.0, bg=image_bg)])
    session.load(board)
    times = [0.03, 0.4, 0.77, 1.21, 1.62, 2.1, 2.45]
    forward = _shots(session, times)
    backward = _shots(session, times[::-1])[::-1]
    diffs = sum(a != b for a, b in zip(forward, backward, strict=True))
    print(f"reverse_seek_diffs == {diffs}")
    assert diffs == 0
    assert len(set(forward)) == len(times)  # the clips play and the pictures move


def _red(png: bytes, box: tuple[int, int, int, int]) -> int:
    px = Image.open(io.BytesIO(png)).convert("RGB").crop(box).tobytes()
    return sum(1 for j in range(0, len(px), 3) if px[j] > 150 and px[j + 1] < 90 and px[j + 2] < 90)


def test_image_focal_keeps_point_in_view_under_cover(base: Path, session: Session) -> None:
    def red(el: dict[str, Any] | None, bg: dict[str, Any] | None, t: float) -> int:
        els = [{"type": "image", "src": "wide.png", "at": [110, 40, 100, 100], **el}] if el else []
        session.load(_resolved(base, [_scene(els, 2.0, bg or "#20243a")]))
        session.seek(t)
        return _red(session.screenshot("png"), (110, 40, 210, 140) if el else (0, 0, *SIZE))

    # the red square sits at x = 0.9 of a 4:1 picture: a centred cover crop of a square box
    # misses it; focal [0.9, 0.5] keeps it in view, also at the end of a zoom in
    assert red({"fit": "cover"}, None, 0.5) == 0
    assert red({"fit": "cover", "focal": [0.9, 0.5]}, None, 0.5) > 50
    assert red({"fit": "cover", "focal": [0.9, 0.5], "kenburns": "in"}, None, 1.99) > 50
    # a palette source names the role it feeds (primary: accent), so it tints
    solid = {"fit": "cover", "tint": {"color": "primary", "alpha": 1}}
    assert red(solid, None, 0.5) == 0
    session.seek(0.5)
    tinted = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB").getpixel((160, 90))
    assert tinted != (128, 128, 128), tinted
    clear = {"color": "bg", "alpha": 0}
    pic = {"type": "image", "src": "wide.png", "fit": "cover", "tint": clear}
    assert red(None, {**pic, "focal": [0.5, 0.5]}, 0.5) == 0
    assert red(None, {**pic, "focal": [0.9, 0.5]}, 0.5) > 50
    assert red(None, {**pic, "focal": [0.9, 0.5], "kenburns": "in"}, 1.99) > 50


INJECTIONS = [
    "red;background:url(https://example.com/x)",
    "url(https://example.com/x)",
    "expression(alert(1))",
    "rgb(1,2,3);color:red",
    "#fff}body{color:red",
    "var(--x)",
]
GOOD = ["primary", "primary.300", "accent2", "#ff000080", "rgba(0, 0, 0, 0.5)", "white"]


def test_tint_rejects_css_injection() -> None:
    def board(color: str) -> dict[str, Any]:
        tint = {"color": color, "alpha": 0.4}
        el = {"type": "image", "src": "x.png", "tint": tint}
        vid = {"type": "video", "src": "x.mp4", "tint": tint}
        bg = {"type": "video", "src": "x.mp4", "tint": tint}
        scene = {"canvas": {"elements": [el, vid]}, "bg": bg}
        return {"version": 1, "title": "t", "scenes": [scene]}

    pointers = {f"/scenes/0/canvas/elements/{j}/tint/color" for j in (0, 1)}
    pointers.add("/scenes/0/bg/tint/color")
    missed = []
    for bad in INJECTIONS:
        found = {f.pointer for f in validate(board(bad)) if f.code == "E-SCHEMA"}
        if not pointers <= found:
            missed.append((bad, sorted(found)))
    print(f"tint_injections_accepted == {len(missed)}")
    assert missed == []
    assert {c: validate(board(c)) for c in GOOD} == {c: [] for c in GOOD}


def test_tint_misspelled_word_is_e_schema() -> None:
    """A bare word that names no role, ramp step or CSS colour fails at the tint pointer."""
    tint = {"color": "acent"}
    el = {"type": "image", "src": "x.png", "tint": tint}
    scene = {"canvas": {"elements": [el]}, "bg": {"type": "video", "src": "x.mp4", "tint": tint}}
    out = resolve({"version": 1, "title": "t", "scenes": [scene]}, Path("."))
    found = {f.pointer for f in out.findings if f.code == "E-SCHEMA"}
    assert found == {"/scenes/0/canvas/elements/0/tint/color", "/scenes/0/bg/tint/color"}
    for good in GOOD:
        ok = {
            "version": 1,
            "title": "t",
            "scenes": [
                {
                    "canvas": {
                        "elements": [{"type": "image", "src": "x.png", "tint": {"color": good}}]
                    }
                }
            ],
        }
        assert not [f for f in resolve(ok, Path(".")).findings if f.code == "E-SCHEMA"], good

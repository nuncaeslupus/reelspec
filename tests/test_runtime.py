"""The runtime page: deterministic frames, every template draws, load/measure contracts."""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageChops

from reelspec.resolve import Resolved, resolve
from reelspec.runtime import PageError, Session, page_html
from reelspec.styles import LATER_TRANSITIONS, NEW_TRANSITIONS
from reelspec.templates import TEMPLATES, TRANSITIONS

SIZE = (1280, 720)
SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">'
    '<rect x="10" y="10" width="180" height="100" fill="#3a6"/>'
    '<circle cx="100" cy="60" r="30" fill="#c33"/></svg>'
)


def _assets(base: Path) -> None:
    (base / "a.svg").write_text(SVG)
    Image.new("RGB", (160, 100), "#2255cc").save(base / "b.png")
    (base / "page.html").write_text("<h3 style='padding:20px'>Mock page</h3><p>rows</p>")
    (base / "out.txt").write_text("line one\nline two\n")
    (base / "code.py").write_text("def f(x):\n    return x * 2  # double\n")
    (base / "board.json").write_text(
        '{"columns": ["todo", "doing", "done"], "steps": ["start", "work", "ship"],'
        ' "cards": [{"id": "T1", "title": "Write spec", "stages": ["todo", "doing", "done"]},'
        ' {"id": "T2", "title": "Build", "stages": ["todo", "todo", "doing"],'
        ' "blocked": [null, "T1", null]}]}'
    )


SCENES: list[dict[str, Any]] = [
    {"title": {"text": "reelspec", "sub": "Storyboards an agent can check"}, "id": "intro"},
    {"outro": {"text": "Try it", "sub": "today", "cmd": "uvx reelspec", "url": "example.org"}},
    {"chat": {"user": "Draw it", "agent": "Here it is.", "result": "a.svg", "caption": "Ask"}},
    {
        "split": {
            "code": {"file": "code.py"},
            "lang": "py",
            "file": "f.py",
            "cmd": "run",
            "result": "b.png",
        },
        "transition": "slide",
    },
    {"terminal": {"lines": [{"cmd": "pip install reelspec"}, {"out": "done"}]}},
    {"stack": {"items": [{"code": "x = 1"}, {"result": "a.svg"}, {"result": "page.html"}]}},
    {"gallery": {"items": ["a.svg", {"result": "b.png", "label": "png"}], "cols": 2}},
    {"layers": {"items": [{"label": "base", "result": "a.svg", "note": "first", "h": 200}]}},
    {"window": {"items": [{"result": "b.png", "caption": "one"}, {"result": "page.html"}]}},
    {"zoom": {"a": "a.svg", "b": "b.png", "labelA": "svg", "labelB": "png"}, "transition": "zoom"},
    {"compare": {"from": "b.png", "to": "a.svg", "fromLabel": "before", "toLabel": "after"}},
    {
        "numbers": {
            "items": [{"label": "fast", "value": 3}, {"label": "slow", "value": 9, "ref": True}],
            "big": {"label": "speedup", "to": 3, "unit": "x"},
        },
        "transition": "wipe",
    },
    {"board": {"data": "board.json", "title": "Queue"}, "transition": "cut"},
]


def _resolved(base: Path, scenes: list[dict[str, Any]] = SCENES) -> dict[str, Any]:
    raw = {"version": 1, "title": "all templates", "scenes": scenes}
    res: Resolved = resolve(raw, base)
    assert res.ok, res.findings
    board: dict[str, Any] = res.board
    return board


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    d = tmp_path_factory.mktemp("assets")
    _assets(d)
    return d


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


@pytest.fixture(scope="module")
def timeline(session: Session, base: Path) -> dict[str, Any]:
    return session.load(_resolved(base))


def test_fixture_covers_every_template() -> None:
    used = {next(k for k in s if k in TEMPLATES) for s in SCENES}
    assert used == {n for n, t in TEMPLATES.items() if t.expand is None}  # presets: canvas
    v02 = set(TRANSITIONS) - {
        *NEW_TRANSITIONS,
        *LATER_TRANSITIONS,
    }  # rest: test_styles.py
    assert {s.get("transition", "fade") for s in SCENES} == v02


def test_load_returns_each_scene_start_dur_and_anim(timeline: dict[str, Any]) -> None:
    scenes = timeline["scenes"]
    assert len(scenes) == len(SCENES)
    assert scenes[0]["id"] == "intro" and scenes[0]["start"] == 0
    for prev, cur in zip(scenes, scenes[1:], strict=False):
        assert prev["start"] < cur["start"] <= prev["start"] + prev["dur"]
        assert cur["anim"] > 0 and cur["dur"] >= cur["anim"]
    last = scenes[-1]
    assert timeline["total"] == pytest.approx(last["start"] + last["dur"])
    # the board scene cuts in: it starts exactly where the numbers scene ends
    assert last["start"] == pytest.approx(scenes[-2]["start"] + scenes[-2]["dur"])


def _times(timeline: dict[str, Any]) -> list[float]:
    out = []
    for sc in timeline["scenes"]:
        out += [sc["start"] + sc["dur"] * f for f in (0.05, 0.3, 0.6, 0.97)]
    return out


def test_runtime_same_board_gives_identical_frames(
    session: Session, timeline: dict[str, Any]
) -> None:
    times = _times(timeline)
    first = []
    for t in times:
        session.seek(t)
        first.append(session.screenshot("jpeg"))
    nondeterministic_frames = 0
    for t, shot in zip(reversed(times), reversed(first), strict=True):  # other order: no state leak
        session.seek(t)
        nondeterministic_frames += session.screenshot("jpeg") != shot
    print(f"nondeterministic_frames={nondeterministic_frames} of {len(times)}")
    assert nondeterministic_frames == 0


def _png(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def test_runtime_every_template_renders_nonblank(
    session: Session, timeline: dict[str, Any]
) -> None:
    # the background at the same t, every scene made transparent (a scene's inline
    # visibility overrides #root's, so hiding #root would hide nothing); the next seek
    # restores the scenes' opacity
    hide = "document.querySelectorAll('#root > .scene').forEach((e) => { e.style.opacity = 0 })"
    blank = []
    for raw, sc in zip(SCENES, timeline["scenes"], strict=True):
        name = next(k for k in raw if k in TEMPLATES)
        session.seek(sc["start"] + min(sc["anim"], sc["dur"] - 0.6))
        frame = _png(session.screenshot("png"))
        session.page.evaluate(hide)
        diff = ImageChops.difference(frame, _png(session.screenshot("png"))).convert("L")
        changed = diff.point(lambda v: 255 if v > 12 else 0).histogram()[255] / (SIZE[0] * SIZE[1])
        if changed < 0.005:
            blank.append((name, changed))
    assert not blank


def test_measure_reports_marked_text_nodes(session: Session, timeline: dict[str, Any]) -> None:
    session.seek(1.0)
    found = {m["pointer"]: m for m in session.measure()}
    title = found["/scenes/0/title/text"]
    assert title["locale"] == "en" and title["lines"] == 1 and title["fontPx"] == 62
    assert title["box"]["w"] > 0 and title["needed"]["h"] >= title["box"]["h"] > 0
    assert "/scenes/2/chat/user" in found  # measured at its final, fully typed state
    assert found["/scenes/2/chat/user"]["lines"] >= 1
    assert "/scenes/11/numbers/items/0/label" in found


def test_page_exception_becomes_runtime_error(session: Session) -> None:
    with pytest.raises(PageError) as excinfo:
        session.load({"version": 1, "title": "x", "scenes": [{"nope": {}}]})
    assert excinfo.value.finding.code == "E-RUNTIME"


def test_inline_page_matches_file_page(session: Session, base: Path) -> None:
    board = _resolved(base, SCENES[:2])
    shots = []
    for inline in (False, True):
        if inline:
            session.page.set_content(page_html(), wait_until="load")
        session.load(board)
        session.seek(0.8)
        shots.append(session.screenshot("png"))
    assert shots[0] == shots[1]


def test_runtime_uses_no_wall_clock_or_unseeded_randomness() -> None:
    runtime = Path(__file__).resolve().parents[1] / "runtime"
    banned = ("Date", "Math.random", "requestAnimationFrame", "setTimeout", "performance.now")
    for js in runtime.rglob("*.js"):
        code = "\n".join(line.split("//")[0] for line in js.read_text().splitlines())
        assert not [b for b in banned if b in code], js.name


INJECT = '<img id="pwn" src="data:,x">'


def test_board_text_is_text_not_html(session: Session, tmp_path: Path) -> None:
    (tmp_path / "t.txt").write_text(INJECT)
    scenes: list[dict[str, Any]] = [
        {"title": {"text": INJECT, "sub": INJECT}},
        {"numbers": {"items": [{"label": INJECT, "value": 1, "note": INJECT}]}},
        {"zoom": {"a": {"html": "a"}, "b": {"html": "b"}, "labelA": INJECT, "labelB": INJECT}},
        {"compare": {"from": "t.txt", "to": {"html": "<i id='ok'>x</i>"}}},
        {"chat": {"user": "u", "agent": INJECT, "agentName": INJECT}},
        {"outro": {"text": INJECT, "cmd": INJECT}},
    ]
    timeline = session.load(_resolved(tmp_path, scenes))
    for sc in timeline["scenes"]:
        session.seek(sc["start"] + sc["dur"] - 0.05)
        assert session.page.evaluate("document.querySelectorAll('#pwn').length") == 0
    # the explicit {html} form is still HTML
    assert session.page.evaluate("document.querySelectorAll('#ok').length") == 1
    assert INJECT in session.page.evaluate("document.body.innerText")


def test_page_cannot_load_file_urls(session: Session, tmp_path: Path) -> None:
    Image.new("RGB", (40, 40), "#c33").save(tmp_path / "leak.png")
    url = (tmp_path / "leak.png").as_uri()
    html = f'<img id="leak" src="{url}">'
    session.load(_resolved(tmp_path, [{"gallery": {"items": [{"html": html}]}}]))
    width = session.page.evaluate(
        """() => { const i = document.getElementById('leak');
        return (i.complete ? Promise.resolve() : new Promise((r) => { i.onload = i.onerror = r; }))
          .then(() => i.naturalWidth); }"""
    )
    assert width == 0

"""Style variety: built-in themes, motion profiles and the v0.3 transitions.

The gate is the smallest mean pixel distance (0-1, at 160x90) between the stills of one
board in any two of the 12 built-in themes (`min_theme_pair_distance >= 0.08`).
"""

import io
import json
from collections.abc import Iterator
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image, ImageChops, ImageStat

from reelspec.autostyle import pick, seeded, title_seed
from reelspec.backgrounds import moving
from reelspec.canvas import data_entry, registry_names
from reelspec.checks.browser import browser_checks
from reelspec.cli import main
from reelspec.model import validate
from reelspec.presets import preset
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.sheet import GAP, LABEL_H, grid
from reelspec.styles import LATER_TRANSITIONS, MOTION_PROFILES, NEW_TRANSITIONS, SURFACES
from reelspec.styles_sheet import styles_sheet, tile
from reelspec.templates import TRANSITIONS

NEW_THEMES = ["neon", "paper", "brutalist", "retro-terminal", "glass", "playful", "corporate",
              "mono", "sunset", "blueprint"]  # fmt: skip
MIN_THEME_PAIR_DISTANCE = 0.08
STILL_T = 5.5  # inside the second scene, after its entrance
SHOW: list[dict[str, Any]] = [
    {"title": {"text": "Ship faster", "sub": "Storyboards an agent can check"}, "dur": 2.4},
    {
        "terminal": {
            "title": "Render every format",
            "w": 760,
            "h": 260,
            "fontSize": 24,
            "lines": [
                {"cmd": "uvx reelspec render launch.yaml"},
                {"out": "launch.gif  2.1 MB  12.0 s"},
                {"out": "launch.mp4  1.4 MB"},
            ],
        },
        "dur": 4.5,
    },
]
# every kind of text the contrast check reads: headings, captions, bubbles, code, pills
CONTRAST: list[dict[str, Any]] = [
    *SHOW,
    {"chat": {"user": "Make a video", "agent": "Done.", "agentName": "AI", "caption": "Ask"}},
    {
        "split": {
            "title": "Code",
            "code": 'x = {"n": 1, "ok": true}',
            "lang": "py",
            "result": {"html": "<b>result</b>"},
            "caption": "Typed live",
        }
    },  # fmt: skip
    {
        "numbers": {
            "title": "Speed",
            "items": [{"label": "before", "value": 9}, {"label": "after", "value": 3}],
            "caption": "3x",
        }
    },  # fmt: skip
    {"outro": {"text": "Try it", "sub": "today", "cmd": "uvx reelspec", "url": "example.org"}},
]


def _board(theme: str, scenes: list[dict[str, Any]], tmp: Path) -> dict[str, Any]:
    raw = {"version": 1, "title": "styles", "theme": theme, "scenes": scenes}
    out = resolve(raw, tmp)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    board: dict[str, Any] = out.board
    return board


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((1280, 720)) as s:
        yield s


@pytest.fixture(scope="module")
def tmp(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("styles")


def _still(session: Session, board: dict[str, Any], t: float) -> Image.Image:
    session.load(board)
    session.seek(t)
    img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
    return img.resize((160, 90), Image.Resampling.BOX)


def _distance(a: Image.Image, b: Image.Image) -> float:
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3 / 255


def test_twelve_builtin_themes_validate() -> None:
    themes = registry_names()["theme"]
    assert {"calm", "default", *NEW_THEMES} <= set(themes)
    assert set(NEW_THEMES) <= set(themes) and len(themes) >= 12
    for name in NEW_THEMES:
        entry = {k: v for k, v in data_entry("theme", name).items() if k != "doc"}
        assert validate({"version": 1, "title": "t", "theme": entry, "scenes": SHOW}) == []
        assert entry["motion"]["profile"] in MOTION_PROFILES
        assert entry["transition"] in TRANSITIONS and entry["surface"] in SURFACES
        assert all(f.startswith("google:") for f in entry["fonts"].values()), name
        assert not moving(entry["background"]), f"{name}: a still background, GIF-cheap"
    profiles = {data_entry("theme", n)["motion"]["profile"] for n in NEW_THEMES}
    assert profiles == set(MOTION_PROFILES)
    assert set(NEW_TRANSITIONS) <= {data_entry("theme", n)["transition"] for n in NEW_THEMES}


def test_theme_sets_board_defaults_board_wins(tmp: Path) -> None:
    board = _board("neon", SHOW, tmp)
    theme = data_entry("theme", "neon")
    assert board["defaults"]["transition"] == theme["transition"]
    assert board["defaults"]["bg"] == theme["background"]
    raw = {"version": 1, "title": "t", "theme": "neon", "scenes": SHOW,
           "defaults": {"transition": "cut", "bg": "#000"}}  # fmt: skip
    own = resolve(raw, tmp).board["defaults"]
    assert own["transition"] == "cut" and own["bg"] == "#000"


# --- T17: `style: auto` and the styles sheet ---------------------------------------------
# These open their own browser, so they run before the module's `session` fixture opens one.


def test_auto_style_distinct_over_20_seeds(tmp: Path) -> None:
    templates = ["title", "terminal", "outro"]
    picks = [pick(seed, templates) for seed in range(20)]
    assert picks == [pick(seed, templates) for seed in range(20)], "each seed is stable"
    distinct = len({(p.theme, p.bg) for p in picks})
    print(f"auto_style_distinct_picks == {distinct} (20 seeds)")
    assert distinct >= 8
    raw = {"version": 1, "title": "Launch day", "style": "auto", "scenes": SHOW}
    default = resolve(raw, tmp).board
    assert default == resolve(raw, tmp).board, "the title's hash seeds it the same each time"
    chosen = pick(title_seed("Launch day"), ["title", "terminal"])
    assert default["defaults"]["transition"] == chosen.transition
    assert default["defaults"]["bg"]["type"] == chosen.bg
    assert default["scenes"][0]["title"]["layout"] == chosen.layouts["title"]
    with seeded(7):
        fixed = resolve(raw, tmp)
    assert fixed.board["defaults"]["bg"]["type"] == pick(7, ["title", "terminal"]).bg
    info = [f for f in fixed.findings if f.code == "I-STYLE"]
    assert len(info) == 1 and info[0].severity == "info" and "seed 7" in info[0].message
    own = {**raw, "theme": "paper", "defaults": {"transition": "cut"}}
    kept = resolve(own, tmp).board
    assert kept["defaults"]["transition"] == "cut"
    assert kept["defaults"]["bg"]["type"] == chosen.bg


def test_check_info_prints_auto_style(tmp: Path, capsys: pytest.CaptureFixture[str]) -> None:
    board = tmp / "auto.yaml"
    board.write_text(yaml.safe_dump({"version": 1, "title": "t", "style": "auto",
                                     "scenes": [SHOW[0]]}))  # fmt: skip
    main(["check", str(board), "--info", "--seed", "3"])
    assert f"theme {pick(3, ['title']).theme}" in capsys.readouterr().err


def test_styles_sheet_has_every_theme(tmp: Path) -> None:
    board = tmp / "sheet.yaml"
    board.write_text(yaml.safe_dump({"version": 1, "title": "t", "scenes": SHOW}))
    dest = tmp / "styles.png"
    out = styles_sheet(board, dest)
    themes = registry_names()["theme"]
    assert out.outputs == {"png": dest}
    assert len(out.frame_hashes) == len(themes) == len(set(out.frame_hashes))
    cols, rows = grid(len(themes))
    w, h = Image.open(dest).size
    assert (w - GAP) % cols == 0 and h > rows * LABEL_H


def test_theme_stills_pairwise_distinct(session: Session, tmp: Path) -> None:
    themes = registry_names()["theme"]
    stills = {name: _still(session, _board(name, SHOW, tmp), STILL_T) for name in themes}
    pairs = {(a, b): _distance(stills[a], stills[b]) for a, b in combinations(themes, 2)}
    (a, b), low = min(pairs.items(), key=lambda kv: kv[1])
    print(f"min_theme_pair_distance == {low:.3f} ({a}, {b}; {len(themes)} themes)")
    assert len(themes) >= 12 and low >= MIN_THEME_PAIR_DISTANCE


def test_every_theme_passes_contrast(session: Session, tmp: Path) -> None:
    gif = preset("readme-gif")
    failing = {}
    for name in registry_names()["theme"]:
        session.load(_board(name, CONTRAST, tmp))
        found = [f"{f.pointer}: {f.message}" for f in browser_checks(session.measure(), gif)
                 if f.code == "W-CONTRAST"]  # fmt: skip
        if found:
            failing[name] = found
    assert failing == {}


def _frames(session: Session, board: dict[str, Any], times: list[float]) -> dict[float, bytes]:
    session.load(board)
    out = {}
    for t in times:
        session.seek(t)
        out[t] = session.screenshot("png")
    return out


def test_new_transitions_reverse_seek(session: Session, tmp: Path) -> None:
    times = [1.95, 2.05, 2.15, 2.25, 2.35]  # scene 2 starts at 1.9 and overlaps 0.5 s
    fade = _frames(session, _board("default", [SHOW[0], {**SHOW[1], "transition": "fade"}], tmp),
                   times)  # fmt: skip
    failing = {}
    for kind in [*NEW_TRANSITIONS, *LATER_TRANSITIONS]:
        board = _board("default", [SHOW[0], {**SHOW[1], "transition": kind}], tmp)
        forward = _frames(session, board, times)
        session.seek(5.0)
        backward = {}
        for t in reversed(times):
            session.seek(t)
            backward[t] = session.screenshot("png")
        why = [f"{t}: reverse seek differs" for t in times if forward[t] != backward[t]]
        if any(forward[t] == fade[t] for t in times[1:-1]):
            why.append("looks like a fade")
        if why:
            failing[kind] = why
    assert failing == {}


@pytest.mark.parametrize("profile", list(MOTION_PROFILES))
def test_motion_profile_changes_entrance(session: Session, tmp: Path, profile: str) -> None:
    def frame(theme: dict[str, Any]) -> bytes:
        raw = {"version": 1, "title": "t", "theme": theme, "scenes": [SHOW[0]]}
        session.load(resolve(raw, tmp).board)
        session.seek(0.35)
        return session.screenshot("png")

    assert frame({"motion": {"profile": profile}}) != frame({})


def test_profile_sets_canvas_ease(tmp: Path) -> None:
    scene = {"canvas": {"elements": [{"id": "a", "type": "text", "text": "x"}],
                        "timeline": [{"at": 0, "action": "fade-in", "target": "a"}]}}  # fmt: skip
    for name, profile in MOTION_PROFILES.items():
        raw = {
            "version": 1,
            "title": "t",
            "theme": {"motion": {"profile": name}},
            "scenes": [scene],
        }
        entry = resolve(raw, tmp).board["scenes"][0]["canvas"]["timeline"][0]
        assert entry["ease"] == profile.ease


def test_styles_sheet_auto_tiles_keep_theme_look(tmp: Path) -> None:
    """Under `style: auto` each tile shows its theme's own background and transition; the
    pick still sets the layouts."""
    raw = {"version": 1, "title": "Launch day", "style": "auto", "scenes": SHOW}
    chosen = pick(title_seed("Launch day"), ["title", "terminal"])
    looks = set()
    for name in registry_names()["theme"]:
        board = resolve(tile(raw, name), tmp).board
        theme = data_entry("theme", name)
        bg, transition = board["defaults"]["bg"], board["defaults"].get("transition")
        if "background" in theme:
            assert bg["type"] == theme["background"]["type"], name
        if "transition" in theme:
            assert transition == theme["transition"], name
        assert board["scenes"][0]["title"]["layout"] == chosen.layouts["title"]
        looks.add((json.dumps(bg, sort_keys=True), transition))
    assert len(looks) >= 10


def test_fade_through_never_shows_two_scenes(session: Session, tmp: Path) -> None:
    session.load(_board("default", [SHOW[0], {**SHOW[1], "transition": "fade-through"}], tmp))
    for t in (1.95, 2.05, 2.15, 2.25, 2.35):  # scene 2 starts at 1.9 and overlaps 0.5 s
        session.seek(t)
        shown = session.page.evaluate(
            "() => [...document.querySelectorAll('.scene')].filter((e) => {"
            " const s = getComputedStyle(e); return s.visibility !== 'hidden' && +s.opacity > 0;"
            "}).length"
        )
        assert shown <= 1, t


def test_style_auto_keeps_its_picks() -> None:
    from reelspec.autostyle import AUTO_TRANSITIONS

    assert not set(LATER_TRANSITIONS) & set(AUTO_TRANSITIONS)


@pytest.mark.parametrize("height", [None, 200])
def test_terminal_fill_uses_its_window(session: Session, tmp: Path, height: int | None) -> None:
    def text(**more: Any) -> dict[str, float]:
        term = {"lines": [{"cmd": "portly 3000"}, {"out": "3000  48213  node"}], **more}
        if height:
            term["height"] = height
        session.load(_board("default", [{"dur": 5, "terminal": term}], tmp))
        session.seek(4)
        box: dict[str, float] = session.page.evaluate(
            "() => { const p = document.querySelector('pre'), r = document.createRange();"
            " r.selectNodeContents(p); const t = r.getBoundingClientRect(),"
            " w = p.parentElement.getBoundingClientRect();"
            " return {size: parseFloat(p.style.fontSize), right: w.right - t.right,"
            " below: w.bottom - t.bottom}; }"
        )
        return box

    big = text(fontSize="fill")
    assert big["size"] > text()["size"] * 1.2
    assert big["right"] >= 0 and big["below"] >= 0


@pytest.mark.parametrize("more", [{}, {"scale": 1.4}, {"scale": 0.7}, {"title": "Ports"}])
@pytest.mark.parametrize("size", [(1280, 720), (720, 1280), (1920, 1080)])
def test_terminal_fill_cuts_nothing_off(
    session: Session, tmp: Path, more: dict[str, Any], size: tuple[int, int]
) -> None:
    lines = [{"out": f"row {i} of the output"} for i in range(9)]
    term = {"lines": lines, "fontSize": "fill", **more}
    session.reset(size)
    try:
        session.load(_board("default", [{"dur": 9, "terminal": term}], tmp))
        session.seek(8.9)
        below, frame = session.page.evaluate(
            "() => { const p = document.querySelector('pre'), r = document.createRange();"
            " r.selectNodeContents(p); const w = p.parentElement.getBoundingClientRect();"
            " return [w.bottom - r.getBoundingClientRect().bottom, innerHeight - w.bottom]; }"
        )
    finally:
        session.reset((1280, 720))
    assert below >= 0 and frame >= 0


def test_waves_level_and_strength(session: Session, tmp: Path) -> None:
    def at(y: int, **knobs: Any) -> tuple[int, ...]:
        look = {"background": {"type": "waves", "colors": ["#ffffff", "#0000ff"], **knobs}}
        raw = {"version": 1, "title": "t", "theme": look, "scenes": [SHOW[0]]}
        session.load(resolve(raw, tmp).board)
        session.seek(1)
        img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
        px = img.getpixel((img.width // 2, int(img.height * y / 100)))
        assert isinstance(px, tuple)
        return px

    assert at(98, level=0.3, strength=1) == (0, 0, 255)
    assert min(at(98)) > 100  # a tint without strength, as before
    assert at(40, level=0.8, strength=1) != at(40, level=0.2, strength=1)

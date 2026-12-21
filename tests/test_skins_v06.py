"""Skin knobs and user skins (v0.6 R41): `radius`, `shadow`, `border`, `titlebar`, `controls`
and colours by role on every skin (`elements_frames.SKIN_KNOBS`), tuned in a skin file
(`extends: <skin>` plus knobs) or on the frame (`skin: {extends: ..., radius: 0}`), drawn by
`runtime/elements/frames.js`.

Gate: `skin_knobs_min >= 4`: every built-in skin's kind documents at least four knobs, and
four of them, set on each built-in, resolve clean and reach the page.
"""

from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import palettes, timeline
from reelspec.canvas import data_entry, registry_names
from reelspec.elements_frames import FRAME_KINDS, SKIN_KNOBS, check_knobs
from reelspec.resolve import resolve
from reelspec.runtime import Session

FIXTURE = Path(__file__).parent / "fixtures" / "project_parts"
SIZE = (640, 400)
FRAME_OF = {kind: name for name, kind in FRAME_KINDS.items()}
AT = [60, 40, 480, 300]
# Four knobs per kind, each set away from every built-in's own value.
TWEAKS: dict[str, dict[str, Any]] = {
    "window": {"radius": 0, "shadow": "none", "border": {"width": 3}, "titlebar": {"height": 44}},
    "terminal": {"radius": 2, "shadow": 0.5, "border": 2, "titlebar": {"style": "gradient"}},
    "browser": {"radius": 0, "shadow": "none", "toolbar": 50, "address": {"radius": 0}},
    "device": {"radius": 8, "shadow": "none", "bezel": 20, "screen_radius": 4},
}


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _board(frame: dict[str, Any], bg: str = "#ffffff", **top: Any) -> dict[str, Any]:
    canvas = {"size": list(SIZE), "bg": bg, "elements": [frame]}
    return {"version": 1, "title": "s", "scenes": [{"canvas": canvas, "dur": 1}], **top}


def _frame(skin: Any, kind: str = "window", **extra: Any) -> dict[str, Any]:
    return {"id": "f", "type": FRAME_OF[kind], "skin": skin, "at": AT, **extra}


def _errors(board: dict[str, Any], base: Path) -> list[tuple[str, str]]:
    out = resolve(board, base)
    return [(f.code, f.pointer) for f in out.findings if f.severity == "error"]


def _skin_of(board: dict[str, Any], base: Path) -> dict[str, Any]:
    out = resolve(board, base)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    skin: dict[str, Any] = out.board["scenes"][0]["canvas"]["elements"][0]["_skin"]
    return skin


def _render(session: Session, board: dict[str, Any], base: Path) -> tuple[Image.Image, Any]:
    out = resolve(board, base)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    timeline.load(session, out.board)
    session.seek(0.5)
    shot = Image.open(BytesIO(session.screenshot("png"))).convert("RGB")
    rows = {r["target"]: r for r in session.boxes(0.5)}
    return shot, rows["f"]


def _px(image: Image.Image, xy: tuple[int, int]) -> tuple[int, ...]:
    px = image.getpixel(xy)
    assert isinstance(px, tuple)
    return px


def _near(px: tuple[int, ...], hex_: str, tol: int = 10) -> bool:
    want = tuple(int(hex_[i : i + 2], 16) for i in (1, 3, 5))
    return all(abs(a - b) <= tol for a, b in zip(px, want, strict=True))


def test_skins_every_builtin_exposes_four_knobs(session: Session, tmp_path: Path) -> None:
    names = registry_names()["skin"]
    counts = {}
    kinds = {n: data_entry("skin", n)["kind"] for n in names}
    for name in names:
        kind = data_entry("skin", name)["kind"]
        knobs = SKIN_KNOBS[kind]
        for knob, spec in knobs.items():
            assert spec.get("doc") and "default" in spec, (kind, knob)
            assert {"enum", "range", "type"} & spec.keys(), (kind, knob)
        counts[name] = len(knobs)
        assert check_knobs(data_entry("skin", name), kind, kinds)[1] == [], name
        tweak = TWEAKS[kind]
        assert len(tweak) >= 4 and tweak.keys() <= knobs.keys()
        skin = _skin_of(_board(_frame({"extends": name, **tweak}, kind)), tmp_path)
        own = skin["window"] if kind == "browser" and "toolbar" not in tweak else skin
        for knob, value in tweak.items():
            got = own[knob]
            if isinstance(value, dict):
                assert value.items() <= got.items(), (name, knob, got)
            elif knob == "border":
                assert got["width"] == value, (name, got)
            else:
                assert got == value, (name, knob, got)
    least = min(counts.values())
    print(f"skin_knobs_min = {least} ({len(names)} built-in skins)")
    assert least >= 4
    # the knobs reach the page: radius, shadow, border and title bar height on a window
    plain, box = _render(session, _board(_frame("macos-light")), tmp_path)
    tuned, tbox = _render(
        session, _board(_frame({"extends": "macos-light", **TWEAKS["window"]})), tmp_path
    )
    x, y = AT[0], AT[1]
    assert min(_px(plain, (x + 1, y + 1))) > 240  # rounded: the corner is bg (and shadow)
    assert _near(_px(tuned, (x + 1, y + 1)), "#d0d0d0", 4)  # square: the 3 px line colour
    below = (AT[0] + AT[2] // 2, AT[1] + AT[3] + 10)
    assert not _near(_px(plain, below), "#ffffff", 3) and _near(_px(tuned, below), "#ffffff", 1)
    assert tbox["content"]["y"] - box["content"]["y"] == pytest.approx(44 - 28 + 2, abs=1.5)


def test_user_skin_bevel_titlebar_renders_from_data(session: Session) -> None:
    board = _board(_frame("classic-desktop", title="Notes"), bg="#008080")
    skin = _skin_of(board, FIXTURE)
    assert skin["name"] == "classic-desktop" and skin["source"].startswith("project ")
    assert skin["titlebar"]["style"] == "gradient" and skin["border"]["style"] == "bevel"
    shot, box = _render(session, board, FIXTURE)
    x0, y0, w = AT[0], AT[1], AT[2]
    bar = y0 + 3 + 13  # inside the 3 px bevel, mid title bar
    assert _near(_px(shot, (x0 + 6, bar)), "#0a246a", 24)  # gradient start, left
    assert _near(_px(shot, (x0 + w - 6 - 70, bar)), "#a6caf0", 30)  # near the end, right
    assert _near(_px(shot, (x0, y0 + 100)), "#ffffff", 8)  # raised bevel: light top-left
    assert _near(_px(shot, (x0 + w - 1, y0 + 100)), "#404040", 8)  # dark bottom-right
    assert _near(_px(shot, (x0 + 1, y0 + 1)), "#ffffff", 8)  # radius 0: square corner
    assert box["content"]["y"] == pytest.approx(y0 + 3 + 26 + 1, abs=1.5)
    assert _near(_px(shot, (x0 + 40, y0 + 200)), "#d4d0c8", 4)  # content colour


def test_skin_colours_take_roles_and_ramp_steps(tmp_path: Path) -> None:
    theme = {"palette": "ocean"}
    knobs = {"extends": "macos-light", "colors": {"chrome": "accent", "content": "primary.100"}}
    out = resolve(_board(_frame(knobs), theme=theme), tmp_path)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    flat = out.board["theme"]
    skin = out.board["scenes"][0]["canvas"]["elements"][0]["_skin"]
    assert skin["colors"]["chrome"] == flat["accent"]
    assert skin["colors"]["content"] == palettes.ramp(palettes.to_oklch(flat["accent"]))[100]
    # without a board theme, roles come from the default theme
    plain = _skin_of(_board(_frame({"colors": {"chrome": "accent"}})), tmp_path)
    assert plain["colors"]["chrome"] == data_entry("theme", "default")["accent"]
    assert plain["name"] == "macos-light"  # no extends: the kind's default skin


BAD_INLINE = [
    ({"radius": "10px;background:url(x)"}, "/radius"),
    ({"radius": float("inf")}, "/radius"),
    ({"radius": 10_000}, "/radius"),
    ({"shadow": "0 0 9px red"}, "/shadow"),
    ({"border": {"width": 2, "color": "red;background:url(//x)"}}, "/border/color"),
    ({"border": {"style": "groove"}}, "/border/style"),
    ({"titlebar": {"style": "glossy"}}, "/titlebar/style"),
    ({"titlebar": {"height": -4}}, "/titlebar/height"),
    ({"titlebar": {"controls": {"shape": "hex"}}}, "/titlebar/controls/shape"),
    ({"controls": {"colors": ["#fff", "expression(alert(1))"]}}, "/controls/colors/1"),
    ({"colors": {"chrome": "#12345g"}}, "/colors/chrome"),
    ({"colors": {"ink": "rgb(1,2,3);x:y"}}, "/colors/ink"),
    ({"colors": {"wallpaper": "#fff"}}, "/colors/wallpaper"),
    ({"font": "Comic</style>"}, "/font"),
    ({"tabs": "rounded"}, "/tabs"),
]


@pytest.mark.parametrize(("knobs", "where"), BAD_INLINE, ids=[w for _, w in BAD_INLINE])
def test_bad_skin_knob_is_e_style_at_its_pointer(
    knobs: dict[str, Any], where: str, tmp_path: Path
) -> None:
    board = _board(_frame({"extends": "macos-light", **knobs}))
    assert _errors(board, tmp_path) == [("E-STYLE", "/scenes/0/canvas/elements/0/skin" + where)]


def test_bad_skin_reference_and_project_skin_file(tmp_path: Path) -> None:
    assert _errors(_board(_frame({"extends": "no-such"})), tmp_path) == [
        ("E-SKIN", "/scenes/0/canvas/elements/0/skin/extends")
    ]
    assert _errors(_board(_frame({"extends": ["x"], "os": ["y"]}, "browser")), tmp_path) == [
        ("E-SKIN", "/scenes/0/canvas/elements/0/skin/extends"),
        ("E-STYLE", "/scenes/0/canvas/elements/0/skin/os"),
    ]
    assert _errors(_board(_frame({"extends": "iphone"})), tmp_path) == [
        ("E-SKIN", "/scenes/0/canvas/elements/0/skin/extends")
    ]
    (tmp_path / "reelspec.toml").write_text('[parts]\ndir = "."\n')
    (tmp_path / "skins").mkdir()
    (tmp_path / "skins" / "evil.yaml").write_text(
        "evil: {kind: window, extends: macos-light, colors: {chrome: 'red;background:url(x)'}}\n"
    )
    out = resolve(_board(_frame("evil")), tmp_path)
    parts = [f for f in out.findings if f.code == "E-PART"]
    assert len(parts) == 1 and "skins/evil.yaml" in parts[0].message, out.findings
    assert "colors/chrome" in parts[0].message
    chrome = out.board["scenes"][0]["canvas"]["elements"][0]["_skin"]["colors"]["chrome"]
    assert chrome == data_entry("skin", "macos-light")["colors"]["chrome"]  # dropped


def test_frames_js_drops_unsafe_values_python_missed(session: Session, tmp_path: Path) -> None:
    """The second lock: a `_skin` with CSS-injecting strings draws with them left out."""
    out = resolve(
        _board(_frame({"extends": "macos-light", "titlebar": {"style": "gradient"}})), tmp_path
    )
    el = out.board["scenes"][0]["canvas"]["elements"][0]
    el["_skin"]["colors"]["chrome"] = "red;background-image:url(https://example.com/x)"
    el["_skin"]["radius"] = "4px;background:url(x)"
    el["_skin"]["border"] = {"width": "1px;x:y", "color": "url(x)", "style": "bevel"}
    timeline.load(session, out.board)
    session.seek(0.5)
    css = session.page.evaluate(
        "() => [...document.querySelectorAll('[data-el=\"f\"] *')]"
        ".map((n) => n.style.cssText).join('\\n')"
    )
    assert "linear-gradient" in css and "url(" not in css

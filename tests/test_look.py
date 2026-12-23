"""Look resolution (v0.6 R36): dials, parts and knobs over a theme, scene overrides,
`I-LOOK` and `E-PART`.

Gate: `baseline_frame_hash_diffs == 0` (`tests/test_shapes_v05.py`), helped here by the
flat theme of every old theme name staying the v0.5 one key by key
(`tests/fixtures/v05_themes.json`, written by the v0.5 resolver).
"""

import io
import json
from pathlib import Path
from typing import Any

from PIL import Image

from reelspec import palettes
from reelspec.canvas import data_entry, registry_names
from reelspec.look import resolve_theme
from reelspec.resolve import _file, resolve
from reelspec.runtime import Session

ROOT = Path(__file__).resolve().parents[1]
V05 = json.loads((ROOT / "tests" / "fixtures" / "v05_themes.json").read_text())
DIAL_THEME = """\
extends: calm
dial_map:
  energy: { transition: [fade, push], motion.profile: [soft, snappy] }
  roundness: { radius: [0, 24] }
"""


def _board(theme: Any, scene: dict[str, Any] | None = None) -> dict[str, Any]:
    scenes = [{"title": {"text": "One"}}, {"title": {"text": "Two"}, **(scene or {})}]
    return {"version": 1, "title": "t", "theme": theme, "scenes": scenes}


def _errors(out: Any) -> list[Any]:
    return [f for f in out.findings if f.severity == "error"]


def test_look_old_theme_names_resolve_identical_to_v05(tmp_path: Path) -> None:
    assert len(V05) == 12
    for name, flat in V05.items():
        for form in (name, {"name": name}, {"extends": name}):
            board, found = resolve_theme(_board(form), tmp_path, _file)
            assert found == [], (name, form)
            assert board["theme"] == flat, (name, form)


def test_look_override_order_scene_beats_board(tmp_path: Path) -> None:
    (tmp_path / "moody.yaml").write_text(DIAL_THEME)
    ocean = palettes.derive(palettes.builtin("ocean"), "light")[0]
    look = {"extends": "moody.yaml", "palette": "ocean", "tone": "light", "energy": 1}
    out = resolve(_board({**look, "roundness": 0.5, "accent": "#123456"}), tmp_path)
    assert _errors(out) == [], out.findings
    theme = out.board["theme"]
    # theme defaults < dials < parts < inline knobs
    assert theme["bg"] == ocean["bg"] != V05["calm"]["bg"]  # the palette part beats calm
    assert theme["fonts"] == V05["calm"]["fonts"]  # what nothing overrides stays calm's
    assert (theme["transition"], theme["motion"]["profile"], theme["radius"]) == (
        "push",
        "snappy",
        12,
    )
    assert theme["accent"] == "#123456"  # an inline knob beats the palette
    assert "dial_map" not in theme and "tone" not in theme
    pinned = resolve(_board({**look, "transition": "cut"}), tmp_path).board["theme"]
    assert pinned["transition"] == "cut"  # an inline knob beats a dial

    # the scene's look beats the board's: its knobs, its dials and its parts
    scene = {"theme": {"accent": "#654321", "energy": 0, "palette": "forest"}}
    out = resolve(_board({**look, "transition": "cut"}, scene), tmp_path)
    assert _errors(out) == [], out.findings
    board_theme = out.board["theme"]
    one, two = out.board["scenes"]
    forest = palettes.derive(palettes.builtin("forest"), "light")[0]
    assert "theme" not in one and board_theme["transition"] == "cut"
    assert two["theme"]["accent"] == "#654321" and two["theme"]["ink"] == forest["ink"]
    assert two["transition"] == "fade"  # the scene's dial beats the board's inline knob
    assert two["bg"] == {"type": "solid", "colors": [forest["bg"]]}  # tokens as its colours


def test_look_unknown_knob_gives_e_part_with_pointer(tmp_path: Path) -> None:
    out = resolve(_board({"name": "calm", "shape": {"radius": 4, "corners": "cut"}}), tmp_path)
    found = [(f.code, f.pointer) for f in _errors(out)]
    assert found == [("E-PART", "/theme/shape/corners")]
    assert "radius" in _errors(out)[0].message  # the knobs it takes
    assert out.board["theme"]["radius"] == 4  # the known knob still applies

    out = resolve(_board({"name": "calm", "palette": "oceanic"}), tmp_path)
    assert [(f.code, f.pointer) for f in _errors(out)] == [("E-PART", "/theme/palette")]
    assert "ocean" in _errors(out)[0].message
    out = resolve(_board("calm", {"theme": {"type": {"heading": "Serif", "size": 3}}}), tmp_path)
    assert [(f.code, f.pointer) for f in _errors(out)] == [("E-PART", "/scenes/1/theme/type/size")]


def test_look_name_selects_theme_only_in_a_look(tmp_path: Path) -> None:
    out = resolve(_board({"name": "oceanic", "energy": 0.5}), tmp_path)
    assert [(f.code, f.pointer) for f in _errors(out)] == [("E-THEME", "/theme/name")]
    # a v0.5 brand kit's own name stays a label
    out = resolve(_board({"name": "Acme", "accent": "#ff0000"}), tmp_path)
    assert _errors(out) == [] and out.board["theme"]["name"] == "Acme"


def test_look_info_lists_each_part_with_its_source(tmp_path: Path) -> None:
    look = {"name": "neon", "palette": "ocean", "tone": "dark", "type": {"heading": "Serif"}}
    out = resolve(_board(look), tmp_path)
    info = {f.pointer: f.message for f in out.findings if f.code == "I-LOOK"}
    assert info["/theme"].startswith("theme neon (built-in)")
    assert info["/theme/palette"] == "palette ocean (built-in), tone dark"
    assert info["/theme/type"] == "type inline: heading"
    assert resolve(_board("neon"), tmp_path).findings == []  # a plain name stays quiet


def test_look_palette_part_inline_and_lock(tmp_path: Path) -> None:
    inline = {"primary": "#0b5fff", "accents": ["#ff8a00"]}
    out = resolve(_board({"name": "default", "palette": inline, "tone": "light"}), tmp_path)
    assert _errors(out) == []
    assert out.board["theme"]["bg"] == palettes.derive(inline, "light")[0]["bg"]
    # default is dark, so with no tone given the palette is derived dark
    dark = resolve(_board({"name": "default", "palette": "ocean"}), tmp_path).board["theme"]
    assert dark["bg"] == palettes.derive(palettes.builtin("ocean"), "dark")[0]["bg"]
    out = resolve(_board({"name": "default", "palette": {"primary": "nope"}}), tmp_path)
    assert [(f.code, f.pointer) for f in _errors(out)] == [("E-PALETTE", "/theme/palette/primary")]

    (tmp_path / "kit.yaml").write_text(
        "name: Acme\npalette: { bg: '#ffffff', ink: '#111111' }\nbrand: { lock: [palette] }\n"
    )
    out = resolve(_board({"extends": "kit.yaml", "palette": "ocean"}), tmp_path)
    assert [(f.code, f.pointer) for f in _errors(out)] == [("E-BRAND-LOCK", "/theme/palette")]


def test_look_scene_theme_draws_its_own_colours(tmp_path: Path) -> None:
    raw = _board("default", {"theme": {"bg": "#ff0000"}})
    raw["scenes"] = [{**s, "dur": 1, "transition": "cut"} for s in raw["scenes"]]
    out = resolve(raw, tmp_path)
    assert _errors(out) == []
    with Session((320, 180)) as session:
        session.load(out.board)
        pixels: list[Any] = []
        for t in (0.5, 1.5):
            session.seek(t)
            img = Image.open(io.BytesIO(session.screenshot("png"))).convert("RGB")
            pixels.append(img.getpixel((4, 4)))
    assert pixels[0][0] < 64 and pixels[1] == (255, 0, 0)  # default's navy, then the scene's red


INJECTION_THEME = """\
bg: "#fff"
dials: {tone: dark}
dial_map:
  tone:
    bg: ["#fff", "red;} </style><script>alert(1)</script>"]
    radius: [3, "9px;x"]
    background.colors: [["#fff"], ["url(http://e/x)"]]
"""


def test_look_dial_map_injection_gives_e_part(tmp_path: Path) -> None:
    (tmp_path / "t.yaml").write_text(INJECTION_THEME)
    out = resolve(_board("t.yaml"), tmp_path)
    bad = {f.pointer: f.message for f in out.findings if f.code == "E-PART"}
    assert set(bad) == {
        "/theme/dial_map/tone/bg",
        "/theme/dial_map/tone/radius",
        "/theme/dial_map/tone/background.colors",
    }, out.findings
    theme = out.board["theme"]
    assert theme["bg"] == "#fff"
    assert "radius" not in theme
    page = json.dumps(theme)
    assert "script" not in page and "9px" not in page and "url(" not in page


def test_look_flat_check_drops_bad_values_given_any_way(tmp_path: Path) -> None:
    (tmp_path / "t.yaml").write_text(
        'extends: calm\naccent: "red;}"\nfonts: {heading: "x}</style>"}\n'
    )
    out = resolve(_board("t.yaml"), tmp_path)
    paths = {f.pointer for f in out.findings if f.code == "E-PART"}
    assert paths == {"/theme/accent", "/theme/fonts/heading"}, out.findings
    theme = out.board["theme"]
    assert "accent" not in theme and "heading" not in theme["fonts"]


def test_look_every_mood_and_old_name_passes_the_check_unchanged(
    tmp_path: Path, monkeypatch: Any
) -> None:
    from reelspec import look

    moods = [n for n in data_names() if data_entry("theme", n).get("dial_map")]
    assert len(moods) == 16 and len(V05) == 12
    forms = [{"name": n, **dials} for n in {*moods, *V05} for dials in DIAL_FORMS]
    checked = [resolve_theme(_board(form), tmp_path, _file) for form in forms]
    for form, (_, found) in zip(forms, checked, strict=True):
        assert [f for f in found if f.code == "E-PART"] == [], (form, found)
    monkeypatch.setattr(look, "check_flat", lambda *a, **k: [])
    monkeypatch.setattr(look, "_check_dial_map", lambda m, *a: (m, []))
    for form, (board, _) in zip(forms, checked, strict=True):
        assert board["theme"] == resolve_theme(_board(form), tmp_path, _file)[0]["theme"], form


DIAL_FORMS: list[dict[str, Any]] = [
    {},
    {"tone": "light", "contrast": "high", "density": "airy", "energy": 1},
    {"tone": "dark", "contrast": "low", "density": "compact", "roundness": 0, "texture": 1},
]


def data_names() -> list[str]:
    return registry_names()["theme"]


def test_look_info_is_one_line_per_distinct_scene_look(tmp_path: Path) -> None:
    ocean, berry = ({"theme": {"palette": p, "tone": "dark"}} for p in ("ocean", "berry"))
    board = _board({"name": "neon"})
    one, two = board["scenes"]
    board["scenes"] = [one, *({**two, **look} for look in (ocean, berry, ocean, ocean))]
    out = resolve(board, tmp_path)
    assert _errors(out) == []
    info = {f.pointer: f.message for f in out.findings if f.code == "I-LOOK"}
    lines = {k: v for k, v in info.items() if k.startswith("/scenes")}
    assert list(lines) == ["/scenes/1/theme", "/scenes/2/theme"]
    assert "palette ocean (built-in), tone dark" in lines["/scenes/1/theme"]
    assert lines["/scenes/1/theme"].endswith("(also /scenes/3, /scenes/4)")
    assert "also" not in lines["/scenes/2/theme"]


def test_look_brand_ground_replaces_the_themes_background(tmp_path: Path) -> None:
    palette = {"primary": "#e4001b", "bg": "primary"}
    (tmp_path / "wavy.yaml").write_text("extends: calm\nbackground: {type: waves, grain: 0.1}\n")
    look = {"extends": "wavy.yaml", "palette": palette}
    theme = resolve(_board(look), tmp_path).board["theme"]
    assert theme["bg"] == "#e4001b"
    assert theme["background"] == {"type": "solid", "colors": ["bg"], "grain": 0.1}
    dots = {"type": "dots"}
    own = resolve(_board({**look, "background": dots}), tmp_path).board["theme"]
    assert own["background"]["type"] == "dots"
    # the same from a theme file whose palette sits over what it extends
    (tmp_path / "kit.yaml").write_text(
        "extends: wavy.yaml\npalette: {primary: '#e4001b', bg: primary}\n"
    )
    kit = resolve(_board({"extends": "kit.yaml"}), tmp_path).board["theme"]
    assert (kit["background"]["type"], kit["background"]["colors"]) == ("solid", ["bg"])
    (tmp_path / "kit2.yaml").write_text("extends: kit.yaml\nbackground: {type: dots}\n")
    kit = resolve(_board({"extends": "kit2.yaml"}), tmp_path).board["theme"]
    assert kit["background"]["type"] == "dots" and kit["bg"] == "#e4001b"


def test_look_marks_read_on_every_brand_ground(tmp_path: Path) -> None:
    """Ticks, knobs, title bars and compare labels sit on an accent that may be any colour,
    the text colour included; a board without a brand ground keeps its own marks."""
    elements = [
        {"type": "checklist", "at": [40, 40, 300, 60], "items": [{"text": "a", "done": True}]},
        {
            "type": "checklist",
            "at": [40, 240, 300, 60],
            "color": "ink",
            "items": [{"text": "b", "done": True}],
        },
        {"type": "connector-row", "at": [40, 140, 400, 80], "name": "a", "on": True},
    ]
    red = {"primary": "#e4001b", "bg": "primary"}
    navy = {"primary": "#0b1f4b", "secondary": "#ffda1a", "bg": "primary"}
    yellow = {"primary": "#0058a3", "secondary": "#ffda1a", "bg": "secondary"}
    script = """() => {
      const hex = (c) => { const x = document.createElement('canvas').getContext('2d');
        x.fillStyle = c; x.fillRect(0, 0, 1, 1);
        return '#' + [...x.getImageData(0, 0, 1, 1).data].slice(0, 3)
          .map((v) => v.toString(16).padStart(2, '0')).join(''); };
      const css = (el) => getComputedStyle(el);
      return [...document.querySelectorAll('.scene')].map((s) => {
        const sw = s.querySelector('[data-switch]'), bar = s.querySelector('.bar');
        const ticks = [...s.querySelectorAll('svg path[pathLength]')];
        const chip = s.querySelector('.chip.r');
        const on = (el) => [hex(css(el).color), hex(css(el).backgroundColor)];
        if (bar) return [on(bar)];
        if (chip) return [on(chip)];
        return [[hex(css(sw.firstElementChild).backgroundColor), hex(css(sw).backgroundColor)],
                ...ticks.map((t) => [hex(css(t).stroke),
                                     hex(css(t.closest('div')).backgroundColor)])];
      });
    }"""
    scenes: list[dict[str, Any]] = [
        {"canvas": {"elements": elements}},
        {"terminal": {"lines": [{"cmd": "a"}]}},
        {"compare": {"from": {"html": "a"}, "to": {"html": "b"},
                     "fromLabel": "Before", "toLabel": "After"}},
    ]  # fmt: skip
    with Session((1280, 720)) as session:

        def pairs(board_palette: Any, scene_palette: Any = None) -> list[list[list[str]]]:
            board = _board({"name": "default", "surface": "hard", "palette": board_palette})
            own = {"theme": {"palette": scene_palette}} if scene_palette else {}
            board["scenes"] = [{**s, **own} for s in scenes]
            out = resolve(board, tmp_path)
            assert _errors(out) == []
            session.load(out.board)
            got: list[list[list[str]]] = session.page.evaluate(script)
            return got

        plain = pairs("ocean")
        for board, scene in ((red, None), (navy, None), (yellow, None), (red, yellow),
                             ("ocean", navy), (red, "ocean")):  # fmt: skip
            for marks in pairs(board, scene):
                for mark, fill in marks:
                    assert palettes.contrast(mark, fill) >= 3, (board, scene, mark, fill)
        assert pairs("ocean") == plain  # nothing stays from the boards before
        assert [m for m, _ in plain[0]] == ["#ffffff", "#ffffff", "#ffffff"]
        assert plain[2][0][0] == "#16110c"

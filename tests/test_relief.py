"""The bases `relief`, `light` and `texture`: a preset is only settings, a frame depends on t."""

import io
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from reelspec import timeline
from reelspec.canvas import anim
from reelspec.elements_light import light_of
from reelspec.elements_relief import PLAIN, RELIEF, alive, relief_of, resolve_bases
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.textures import BASES, SETTINGS, texture_of
from reelspec.timing import moves_on

SHOT = """() => [...document.querySelectorAll('canvas')].map((c) => c.toDataURL()).at(-1)"""


@pytest.fixture(scope="module")
def session() -> Iterator[Session]:
    with Session((640, 360)) as s:
        yield s


def _board(**el: Any) -> dict[str, Any]:
    el = {"id": "a", "at": [20, 20, 600, 320], **el}
    canvas = {"size": [640, 360], "elements": [el]}
    return {"version": 1, "title": "t", "scenes": [{"dur": 3, "canvas": canvas}]}


def _shots(session: Session, times: list[float], **el: Any) -> list[str]:
    out = resolve(_board(**el), Path("."))
    assert out.findings == []
    timeline.load(session, out.board)
    shots = []
    for t in times:
        session.seek(t)
        shots.append(session.page.evaluate(SHOT))
    return shots


def test_a_preset_is_only_settings_anybody_can_give() -> None:
    for kind, preset in BASES["relief"].items():
        assert validate(_board(type="relief", kind=kind, **preset)) == [], kind
        assert relief_of({"kind": kind}).keys() == PLAIN.keys() | {
            "colors", "layers", "height", "length"
        }  # fmt: skip
    for kind, preset in BASES["texture"].items():
        assert validate(_board(type="shape", texture={"kind": kind, **preset})) == [], kind
    assert RELIEF.schema["properties"].keys() - {"kind", "seed"} >= PLAIN.keys()
    assert set(BASES["texture"]) == set(SETTINGS["properties"]["kind"]["enum"])


def test_what_is_given_wins_and_the_rest_stays() -> None:
    got = relief_of({"kind": "sea", "height": 90, "crest": {"width": 9}, "texture": "sand"})
    sea = BASES["relief"]["sea"]
    assert (got["height"], got["length"]) == (90, sea["length"])
    assert got["crest"] == sea["crest"] | {"width": 9}
    assert got["texture"] == texture_of("sand")
    assert texture_of({"kind": "sand", "shine": {"size": [3, 9]}})["shine"]["amount"] == 0.4
    assert relief_of({"kind": "hills", "cap": {"amount": 0.2}})["cap"]["color"] == "#ffffff"


@pytest.mark.parametrize("kind", BASES["relief"])
def test_a_relief_is_drawn_the_same_from_any_side(session: Session, kind: str) -> None:
    a, b, again = _shots(session, [0.5, 2, 0.5], type="relief", kind=kind)
    assert a == again
    board = resolve(_board(type="relief", kind=kind), Path(".")).board
    moving = alive(board["scenes"][0]["canvas"]["elements"][0])
    assert (a != b) == moving == moves_on(board["scenes"][0])


@pytest.mark.parametrize("kind", BASES["texture"])
def test_a_texture_fills_its_shape_and_no_more(session: Session, kind: str) -> None:
    (shot,) = _shots(session, [1], type="shape", kind="ellipse", fill="red", texture=kind)
    marks = session.page.evaluate(
        """() => { const c = [...document.querySelectorAll('canvas')].at(-1);
          const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, w = c.width;
          let any = 0; for (let k = 3; k < d.length; k += 4) any += d[k] > 0;
          return [any, d[3] + d[4 * (w - 1) + 3]]; }"""
    )
    assert shot and marks[0] > 1000 and marks[1] == 0


def test_a_seed_gives_another_of_the_kind(session: Session) -> None:
    one, two = (_shots(session, [1], type="relief", kind="dunes", seed=n)[0] for n in (1, 2))
    assert one != two


def test_a_path_keeps_its_texture_inside(session: Session) -> None:
    path = "M0 0H10V10H0Z"  # ten units, drawn 320 px wide in the middle
    _shots(session, [1], type="shape", kind="path", path=path, fill="red", texture="fabric")
    left, middle = session.page.evaluate(
        """() => { const all = document.querySelectorAll('canvas');
          const c = all[all.length - 1], g = c.getContext('2d');
          const any = (x) => g.getImageData(x, 100, 60, 60).data.some((v) => v);
          return [any(20), any(c.width / 2)]; }"""
    )
    assert (left, middle) == (False, True)


@pytest.mark.parametrize("kind", BASES["light"])
def test_a_light_adds_and_is_the_same_from_any_side(session: Session, kind: str) -> None:
    assert validate(_board(type="light", kind=kind, **BASES["light"][kind])) == []
    a, b, again = _shots(session, [0.5, 2, 0.5], type="light", kind=kind)
    assert a == again
    board = resolve(_board(type="light", kind=kind), Path(".")).board
    assert (a != b) == moves_on(board["scenes"][0])


def test_a_sun_rises_to_its_place_and_the_scene_waits_for_it(session: Session) -> None:
    el = {"type": "light", "kind": "sun", "place": [0.5, 1], "to": [0.5, 0], "start": 1, "dur": 4}
    board = _board(**el)
    del board["scenes"][0]["dur"]
    out = resolve(board, Path("."))
    assert light_of(el)["reach"] == BASES["light"]["sun"]["reach"]
    assert session.anims(out.board) == [pytest.approx(anim(out.board["scenes"][0]))] == [5]
    timeline.load(session, out.board)
    tops = []
    for t in (0, 3, 5):
        session.seek(t)
        d = session.page.evaluate("() => document.querySelector('svg path').getAttribute('d')")
        tops.append(float(d.split("A")[0].split()[1]))
    assert tops == [250, 90, -70]


@pytest.mark.parametrize("kind", BASES["relief"])
def test_any_setting_at_its_end_draws(session: Session, kind: str) -> None:
    for ends in ({"recede": 1, "vary": 1, "sharp": 1, "lean": 1}, {"recede": 0, "sharp": -1}):
        _shots(session, [1], type="relief", kind=kind, **ends)
    _shots(session, [1], type="shape", texture={"kind": "sand", "scale": 0.1})


def test_a_lamp_brightens_what_is_under_it_and_darkens_the_rest(session: Session) -> None:
    under = {"id": "u", "type": "shape", "fill": "#c04040", "at": [0, 0, 640, 360]}
    lamp = {"id": "l", "type": "light", "kind": "glow", "color": "#4060ff", "amount": 1,
            "dark": 0.5, "reach": 150, "at": [0, 0, 640, 360]}  # fmt: skip
    board = _board(**lamp)
    board["scenes"][0]["canvas"]["elements"] = [under, lamp]
    timeline.load(session, resolve(board, Path(".")).board)
    session.seek(1)
    shot = Image.open(io.BytesIO(session.page.screenshot())).convert("RGB")
    lit, dark = shot.getpixel((320, 180)), shot.getpixel((20, 20))
    assert isinstance(lit, tuple) and isinstance(dark, tuple)
    assert all(a >= b - 2 for a, b in zip(lit, (0xC0, 0x40, 0x40), strict=True)) and lit[2] > 200
    assert all(a < b for a, b in zip(dark, (0xC0, 0x40, 0x40), strict=True))


# --- on the page, with the actions and the looks that other elements take ---

DUNES = {"type": "relief", "kind": "dunes", "at": [100, 60, 400, 250]}
WOOD = {"type": "shape", "fill": "#a5703f", "texture": "wood", "at": [100, 60, 400, 250]}


def _pixels(
    session: Session, el: Any, t: float, *line: Any, others: Any = (), **scene: Any
) -> Image.Image:
    bg = {"type": "solid", "colors": ["#101010"], "motion": "none"}
    els = [{"id": "a", **el}, *others]
    canvas = {"size": [640, 360], "bg": bg, "elements": els, "timeline": list(line)}
    raw = {"version": 1, "title": "t", "theme": {"accent": "#0000ff"}}
    out = resolve({**raw, "scenes": [{"dur": 4, "canvas": canvas, **scene}]}, Path("."))
    assert out.ok, out.findings
    timeline.load(session, out.board)
    session.seek(t)
    return Image.open(io.BytesIO(session.page.screenshot())).convert("RGB")


@pytest.mark.parametrize("el", [DUNES, WOOD])
@pytest.mark.parametrize(
    "entry",
    [
        {"action": "genie-out", "to": [300, 340]},
        {"action": "along", "path": [[300, 185], [302, 185]], "trail": 0.5},
        {"action": "morph", "to": "b"},
    ],
)
def test_it_stays_in_an_effect_that_draws_copies(session: Session, el: Any, entry: Any) -> None:
    other = {"id": "b", "type": "shape", "fill": "red", "at": [520, 20, 60, 60]}
    spot = (200, 140, 400, 290)
    line = {"at": 1, "target": "a", "dur": 2, "ease": "linear", **entry}
    before = _pixels(session, el, 0.95, line, others=[other]).crop(spot)
    after = _pixels(session, el, 1.02, line, others=[other]).crop(spot)
    apart = [
        abs(x - y) for a, b in zip(before.getdata(), after.getdata(), strict=True)
        for x, y in zip(a, b, strict=True)
    ]  # fmt: skip
    assert sum(apart) / len(apart) < 12
    assert len(set(after.getdata())) > 40  # its marks too, not a flat fill


@pytest.mark.parametrize(
    "el",
    [
        {**DUNES, "colors": ["accent"], "light": {"amount": 0}, "texture": {"grain": {}}},
        {"type": "light", "kind": "glow", "amount": 1, "at": [0, 0, 640, 360]},
    ],
)
def test_a_role_is_the_one_of_its_scene(session: Session, el: Any) -> None:
    shot = _pixels(session, el, 1, theme={"accent": "#ff0000"}).crop((300, 250, 301, 251))
    r, _, b = shot.tobytes()
    assert r > 60 and r > 3 * b


def test_a_texture_shines_in_the_colour_of_its_scene(session: Session) -> None:
    shine = {"size": [20, 30], "amount": 1, "twinkle": 0, "color": "accent"}
    el = {**WOOD, "fill": "#000000", "texture": {"shine": shine}}
    shot = _pixels(session, el, 1, theme={"accent": "#ff0000"})
    r, _, b = (max(band) for band in zip(*shot.crop((110, 70, 490, 300)).getdata(), strict=True))
    assert r > 100 and b < 40


def test_what_would_take_for_ever_is_refused() -> None:
    assert validate(_board(type="relief", kind="sea", length=1e7))
    assert validate(_board(type="shape", texture={"lines": {"gap": 0.005}}))
    assert validate(_board(type="relief", kind="sea", drift=1e17))
    assert validate(_board(type="shape", texture={"kind": "water", "drift": 1e18}))


@pytest.mark.parametrize("texture", [True, 3, None, ["a"], {"kind": ["a"]}, "water"])
def test_a_plugins_own_texture_field_is_left_alone(texture: Any) -> None:
    board = _board(type="slab", texture=texture)
    resolve_bases(board)
    el = board["scenes"][0]["canvas"]["elements"][0]
    assert el["texture"] == texture and "_texture" not in el and not alive(el)


def test_a_line_has_no_texture_and_so_stands_still() -> None:
    board = _board(type="shape", kind="line", texture="water")
    resolve_bases(board)
    assert not alive(board["scenes"][0]["canvas"]["elements"][0])


@pytest.mark.parametrize("more", [{"fill": "none"}, {"kind": "arc"}])
def test_a_texture_shows_on_a_fill_alone(session: Session, more: Any) -> None:
    el = {**WOOD, **more}
    if "kind" in more:
        del el["fill"]
    plain = {k: v for k, v in el.items() if k != "texture"}
    assert _pixels(session, el, 1).tobytes() == _pixels(session, plain, 1).tobytes()


def test_a_reliefs_far_layers_and_the_cameras_depth_are_two_settings(session: Session) -> None:
    board = _board(type="relief", kind="hills", depth=2, recede=0.2)
    assert validate(board) == []
    out = resolve(board, Path(".")).board
    assert out["scenes"][0]["canvas"]["elements"][0]["_of"]["recede"] == 0.2
    shots = [
        _pixels(session, {"type": "relief", "kind": "hills", "at": [0, 0, 640, 360], **more}, 1)
        for more in ({}, {"depth": 2}, {"recede": 1})
    ]
    drawn = [shot.tobytes() for shot in shots]
    assert drawn[0] == drawn[1] != drawn[2]


@pytest.mark.parametrize("spread", [360, 60])
def test_a_light_with_a_dark_fades_out_over_all_its_reach(session: Session, spread: int) -> None:
    under = {"type": "shape", "fill": "#101010", "at": [0, 0, 640, 360]}
    lamp = {"type": "light", "kind": "lamp", "angle": 0, "spread": spread, "reach": 500,
            "place": [0.05, 0.5], "at": [0, 0, 640, 360]}  # fmt: skip
    board = _board(**lamp)
    board["scenes"][0]["canvas"]["elements"] = [under, lamp]
    timeline.load(session, resolve(board, Path(".")).board)
    session.seek(1)
    shot = Image.open(io.BytesIO(session.page.screenshot())).convert("L")
    along = [shot.getpixel((32 + k * 50, 180)) for k in range(1, 11)]
    assert all(isinstance(v, int) for v in along)
    assert all(a >= b for a, b in zip(along, along[1:], strict=False)), along  # type: ignore[operator]
    assert along[6] > along[9] + 6, along  # type: ignore[operator]


def test_a_texture_keeps_inside_a_wide_radius_and_off_the_border(session: Session) -> None:
    el = {**WOOD, "at": [100, 100, 400, 60], "radius": 200, "stroke": "#00ff00", "stroke-width": 12}
    plain = {k: v for k, v in el.items() if k != "texture"}
    a, b = _pixels(session, el, 1), _pixels(session, plain, 1)
    was, now = b.load(), a.load()
    assert was is not None and now is not None and a.tobytes() != b.tobytes()
    off = [
        max(abs(m - n) for m, n in zip(was[x, y], now[x, y], strict=True))  # type: ignore[arg-type]
        for x in range(640)
        for y in range(90, 170)
        if was[x, y] in ((0, 255, 0), (16, 16, 16))
    ]
    assert len(off) > 5000
    assert max(off) < 20  # what the smoothing of two edges over each other leaves


def test_a_light_shrinks_to_nothing(session: Session) -> None:
    to = {"at": 0, "dur": 1, "action": "animate", "target": "a", "to": {"size": [0.3, 0.3]}}
    _pixels(session, {"type": "light", "kind": "glow", "at": [100, 60, 400, 250]}, 1, to)

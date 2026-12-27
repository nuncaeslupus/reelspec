"""`figure`: who a drawn person is; `variants`: kinds of one's own of what comes in kinds."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from reelspec import timeline
from reelspec.figures import KINDS, OWN, PIECES, PLAIN, figure_of
from reelspec.find import text
from reelspec.kit_verbs import new, show_text
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.variants import use_variants

SIZE = (1280, 720)


@pytest.fixture(scope="module")
def page() -> Iterator[Session]:
    with Session(SIZE) as s:
        yield s


def _raw(*elements: dict[str, Any], line: Any = (), **more: Any) -> dict[str, Any]:
    who = [
        {"id": f"p{i}", "at": [100 + 200 * i, 200, 250, 300], **el} for i, el in enumerate(elements)
    ]
    canvas = {"size": list(SIZE), "elements": who, "timeline": list(line)}
    return {"version": 1, "title": "x", "scenes": [{"canvas": canvas, "dur": 4}], **more}


def _person(figure: Any, **more: Any) -> dict[str, Any]:
    return {"type": "person", "figure": figure, **more}


def _load(page: Session, raw: dict[str, Any], base: Path = Path()) -> None:
    out = resolve(raw, base)
    assert out.ok, out.findings
    timeline.load(page, out.board)


def _first(raw: Any) -> Any:
    return raw["scenes"][0]["canvas"]["elements"][0]


def test_every_kind_and_every_piece_is_a_drawing_of_its_own() -> None:
    plain = json.dumps(figure_of({}))
    drawn = {k: json.dumps(figure_of(k)) for k in KINDS}
    assert len(set(drawn.values())) == len(KINDS)
    for setting, pieces in PIECES.items():
        for piece in pieces if setting in PLAIN else ():
            same = json.dumps(figure_of({setting: piece})) == plain
            assert same == (piece == PLAIN[setting]), (setting, piece)
    assert set(OWN) == {*PLAIN, "colors"}


def test_what_is_said_goes_over_the_kind() -> None:
    own = figure_of({"kind": "king", "hat": "none", "colors": {"hair": "#111111"}})
    king = figure_of("king")
    assert own["colors"] == king["colors"] | {"hair": "#111111"}
    assert own["front"] != king["front"]


def test_a_hat_flattens_the_hair_that_stands_up() -> None:
    def front(**said: Any) -> Any:
        return figure_of(said)["front"]

    assert front(hair="spiky", hat="cap") == front(hair="short", hat="cap")
    assert front(hair="spiky", hat="crown") != front(hair="short", hat="crown")
    assert (
        figure_of({"hair": "long", "hat": "headscarf"})["back"]
        == PIECES["hat"]["headscarf"]["back"]
    )


def test_the_page_draws_all_of_them(page: Session) -> None:
    for i in range(0, len(KINDS), 5):
        _load(page, _raw(*(_person(k) for k in KINDS[i : i + 5])))
        page.seek(1)
        heads = "() => [...document.querySelectorAll('[data-el] svg')].map((s) => s.innerHTML)"
        drawn = page.page.evaluate(heads)
        assert len(set(drawn)) == len(KINDS[i : i + 5])
        assert not any("NaN" in d or "undefined" in d for d in drawn)


def test_a_child_is_smaller_and_stands_on_the_same_ground(page: Session) -> None:
    _load(page, _raw(_person("man"), _person({"kind": "man", "young": 1})))
    page.seek(1)
    js = "() => [...document.querySelectorAll('[data-el] svg > g')].map((g) => {"
    js += " const r = g.getBoundingClientRect(); return [r.height, r.bottom]; })"
    man, child = page.page.evaluate(js)
    assert child[0] < 0.75 * man[0]
    assert child[1] == pytest.approx(man[1], abs=6)


def test_a_cane_stops_at_the_ground(page: Session) -> None:
    walk = {"at": 0, "target": "p0", "action": "walk", "by": [300, 0], "dur": 3}
    _load(page, _raw(_person("grandpa"), line=[walk]))
    js = "() => { const g = document.querySelector('[data-el=p0] svg');"
    js += " const low = g.createSVGPoint(); low.y = 236;"
    js += " const at = low.matrixTransform(g.getScreenCTM()).y;"
    js += " const cane = g.querySelector('path[stroke=\"#7a4a24\"]');"
    js += " return cane.getBoundingClientRect().bottom - at; }"
    for t in (0, 0.7, 1.1, 1.6, 2.9):
        page.seek(t)
        assert page.page.evaluate(js) < 4


def test_each_walks_its_own_way_and_a_gait_said_wins() -> None:
    walk = {"at": 0, "target": ["p0", "p1"], "action": "walk", "by": [100, 0]}
    raw = _raw(_person("robot"), _person("grandpa"), line=[walk, {**walk, "at": 2, "gait": "run"}])
    out = resolve(raw, Path())
    assert out.ok, out.findings
    first, second = out.board["scenes"][0]["canvas"]["timeline"]
    assert first["_gaits"]["p0"]["stiff"] == 1 and first["_gaits"]["p1"]["bent"] == 1
    assert second["_gait"] == "run" and "_gaits" not in second


def test_a_colour_may_be_another_ones(page: Session) -> None:
    said = {"hat": "cap", "colors": {"shirt": "#ff0000"}}
    _load(page, _raw(_person(said)))
    page.seek(1)
    js = "() => document.querySelectorAll('[data-el=p0] svg path[fill=\"#ff0000\"]').length"
    assert page.page.evaluate(js) >= 2  # the shirt and the cap


def test_a_drawing_of_its_own_takes_no_figure() -> None:
    raw = _raw({"type": "person", "figure": "king", "src": "robot.svg"})
    out = resolve(raw, Path(__file__).parents[1] / "examples" / "explainers")
    assert [f.pointer for f in out.findings if f.severity == "error"] == [
        "/scenes/0/canvas/elements/0/figure"
    ]


# --- variants ---

LUIS = {"figure": {"luis": {"use": "Our baker", "kind": "boy", "hair": "curly", "gait": "proud"}}}
PROUD = {"gait": {"proud": {"energy": 0.8}}}


def test_a_variant_is_its_settings_wherever_it_is_named() -> None:
    raw = _raw(
        _person("luis"),
        _person({"kind": "luis", "hat": "cap"}),
        {"type": "relief", "kind": "bay", "height": 30},
        {"type": "shape", "texture": "silk"},
        line=[{"at": 0, "target": "p1", "action": "walk", "by": [9, 0], "gait": "proud"}],
        variants={
            **LUIS,
            **PROUD,
            "relief": {"bay": {"kind": "sea", "height": 12, "layers": 3, "texture": "silk"}},
            "texture": {"silk": {"kind": "fabric", "scale": 0.5}},
        },
    )
    before = json.dumps(raw)
    out, wrong = use_variants(raw)
    luis = {"kind": "boy", "hair": "curly", "gait": {"energy": 0.8}}
    silk = {"kind": "fabric", "scale": 0.5}
    a, b, c, d = out["scenes"][0]["canvas"]["elements"]
    assert not wrong and json.dumps(raw) == before
    assert a["figure"] == luis and b["figure"] == luis | {"hat": "cap"}
    assert (c["kind"], c["height"], c["layers"], c["texture"]) == ("sea", 30, 3, silk)
    assert d["texture"] == silk
    assert out["scenes"][0]["canvas"]["timeline"][0]["gait"] == {"energy": 0.8}
    assert resolve(raw, Path()).ok


def test_a_variant_of_a_variant_and_one_with_a_built_in_name() -> None:
    kin = {"a": {"kind": "b", "hat": "cap"}, "b": {"kind": "king", "hat": "bow", "hair": "bob"}}
    out, wrong = use_variants(_raw(_person("a"), variants={"figure": kin}))
    assert not wrong
    assert _first(out)["figure"] == {"kind": "king", "hat": "cap", "hair": "bob"}
    mine = {"king": {"kind": "king", "hat": "none"}}
    out, wrong = use_variants(_raw(_person("king"), variants={"figure": mine}))
    assert not wrong and _first(out)["figure"] == {"kind": "king", "hat": "none"}


@pytest.mark.parametrize(
    "own",
    [{"a": {"kind": "nobody"}}, {"a": {"kind": "b"}, "b": {"kind": "a"}}, {"a": {"hair": "blue"}}],
)
def test_a_wrong_variant_is_said_where_it_is(own: Any) -> None:
    out = resolve(_raw(_person("man"), variants={"figure": own}), Path())
    assert not out.ok
    assert all(f.pointer.startswith("/variants/figure/") for f in out.findings), out.findings


@pytest.mark.parametrize(
    "variants",
    [
        None,
        3,
        [],
        {"figure": 3},
        {"figure": {"a": 3}},
        {"texture": {"a": {"texture": "a"}}},
        {"figure": {"a": {"kind": ["b"]}}},
        {"figure": {"a": {"kind": {"b": 1}}}},
        {"figure": {1: {"kind": "b"}}},
    ],
)
def test_no_shape_of_variants_breaks_it(variants: Any) -> None:
    raw = _raw(_person("a"), {"type": "shape", "texture": "a"}, variants=variants)
    assert not resolve(raw, Path()).ok


@pytest.mark.parametrize(
    ("variants", "at"),
    [
        ({"relief": {"far": {"height": 30}}}, "/variants/relief/far/kind"),
        ({"figure": {"tom": {"gait": "wobly"}}}, "/variants/figure/tom/gait"),
        ({"relief": {"far": {"kind": "sea", "texture": "silk"}}}, "/variants/relief/far/texture"),
    ],
)
def test_a_name_no_one_has_is_said_at_the_variant(variants: Any, at: str) -> None:
    assert [f.pointer for f in use_variants(_raw(variants=variants))[1]] == [at]


def test_a_variant_of_the_plain_walk_and_one_named_in_a_plugins_field() -> None:
    own = {"gait": {"g": {"kind": "walk"}}, "texture": {"silk": {"kind": "water"}}}
    raw = _raw({"type": "mine", "texture": "silk"}, variants=own)
    out, wrong = use_variants(raw)
    assert not wrong and _first(out)["texture"] == "silk"


def _style(root: Path) -> None:
    folder = root / "reelspec" / "kits" / "shop"
    folder.mkdir(parents=True)
    said = {"name": "shop", "version": 1, "variants": {**LUIS, **PROUD}}
    (folder / "kit.yaml").write_text(json.dumps(said), encoding="utf-8")


def test_a_style_keeps_them_for_every_video(tmp_path: Path) -> None:
    _style(tmp_path)
    more = {"figure": {"luis": {"hat": "chef"}}}
    out = resolve(_raw(_person("luis"), kit="shop", variants=more), tmp_path)
    assert out.ok, out.findings
    luis = {"kind": "boy", "hair": "curly", "gait": {"energy": 0.8}, "hat": "chef"}
    assert _first(out.board)["figure"] == luis
    assert "figure luis: Our baker" in show_text("shop", tmp_path)


def test_find_gives_a_styles_own(tmp_path: Path) -> None:
    _style(tmp_path)
    told = text(["our baker"], tmp_path)
    assert "figure: luis" in told and "kit: shop" in told


def test_find_gives_a_styles_own_drawing_first(tmp_path: Path) -> None:
    folder = tmp_path / "reelspec" / "kits" / "shop"
    (folder / "media").mkdir(parents=True)
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M0 0H9V9Z"/></svg>'
    (folder / "media" / "rocket.svg").write_text(svg, encoding="utf-8")
    art = {"id": "art", "type": "svg", "src": "media/rocket.svg", "at": [0, 0, 200, 400]}
    block = {"use": "Our red rocket", "size": [200, 400], "elements": [art]}
    said = {"name": "shop", "version": 1, "blocks": {"rocket": block}}
    (folder / "kit.yaml").write_text(json.dumps(said), encoding="utf-8")
    for need in ("our rocket flying", "a rocket"):
        first = text([need], tmp_path).splitlines()[1]
        assert first.startswith("block rocket: `kit: shop`") and "Our red rocket" in first, first
        assert "kit: shop" in first and "type: rocket" in first
    raw = _raw({"id": "r", "type": "rocket", "at": [100, 100, 200, 400]}, kit="shop")
    out = resolve(raw, tmp_path)
    assert out.ok, out.findings


def test_find_gives_the_blocks_of_a_new_style_and_of_its_child_once(tmp_path: Path) -> None:
    folder = tmp_path / "reelspec" / "kits"
    new("mine", tmp_path)
    (folder / "zed").mkdir()
    (folder / "zed" / "kit.yaml").write_text("name: zed\nversion: 1\nextends: mine\n", "utf-8")
    for need in ("opening title", "how something grows", "code with its result"):
        told = text([need], tmp_path)
        assert "`kit: mine`, `type: " in told and "zed" not in told, told
    # an example too long for a line is where a command that knows the style shows it
    blocks = {"long": {"use": "Our longest list", "params": {}, "elements": [_person("a")]}}
    blocks["long"]["params"] = {"rows": {"type": "list", "example": ["a long row of it"] * 40}}
    (folder / "zed" / "kit.yaml").write_text(json.dumps({"name": "zed", "blocks": blocks}))
    assert "reelspec kit show zed" in text(["our longest list"], tmp_path)


def test_find_gives_who_fits_with_all_its_settings() -> None:
    told = text(["a kid with curly hair"])
    assert "figure: boy" in told and "curly" in told and "colors: {skin" in told
    assert "figure: grandma" in text(["an old woman with a cane"], top=1)
    assert "figure: grandpa" in text(["an old man walking"])


def test_an_umbrella_is_over_the_head_whatever_the_arms_do(page: Session) -> None:
    where = """() => { const n = document.querySelector('[data-el="p"]');
      const up = n.querySelector('path[d^="M-91-78"]').getBoundingClientRect();
      const b = n.getBoundingClientRect();
      return [up.left - b.left, up.right - b.left, b.width]; }"""
    wave = {"at": 0.2, "target": "p", "action": "gesture", "kind": "wave", "dur": 2}
    for line in ((), (wave,)):
        _load(page, _raw(_person({"kind": "woman", "hold": "umbrella"}, id="p"), line=line))
        for t in (0, 1.1):
            page.seek(t)
            left, right, wide = page.page.evaluate(where)
            assert left < wide * 0.4 and right > wide * 0.6, (left, right, wide)


def test_who_walks_is_seen_from_the_side(page: Session) -> None:
    seen = """() => { const n = document.querySelector('[data-el="p"]');
      const eyes = [...n.querySelectorAll('ellipse')].filter((e) => e.getAttribute('ry') === '2.6');
      const box = (e) => e.getBoundingClientRect(), mid = (e) => box(e).x + box(e).width / 2;
      const head = n.querySelector('path[d^="M76 46a24"]');
      return [eyes.map((e) => e.style.opacity), (mid(eyes[0]) - mid(head)) / box(head).width]; }"""
    go = {"at": 0.5, "target": "p", "action": "walk", "by": [400, 0], "dur": 2}
    man = _person({"kind": "man"}, id="p")
    for line, more, t, side in (
        ((), {}, 1, 0),
        ((go,), {}, 1.5, 1),
        ((go,), {}, 3, 0),
        ((), {"view": "side"}, 1, 1),
    ):
        _load(page, _raw(man | more, line=line))
        page.seek(t)
        (_, far), x = page.page.evaluate(seen)
        assert float(far or 1) == 1 - side, (t, far)
        assert (x > 0.15) is bool(side), (t, x)
    left = go | {"by": [-100, 0]}
    _load(page, _raw(man, line=(left,)))
    page.seek(1.5)
    assert page.page.evaluate(seen)[1] < -0.15

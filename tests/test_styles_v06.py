"""`styles:` and `class:` (v0.6 R43): restyle elements by type, class or id, named variants,
and `E-STYLE` for a key an element does not take.

Gate: `e_style_recall >= 1.0`: every wrong style in `BAD` (an unknown key at each level, a
key the matched element does not take, an unknown variant, type or part, a bad value) gives
an `E-STYLE` at its own pointer.
"""

from pathlib import Path
from typing import Any

from reelspec.elements import ELEMENTS
from reelspec.resolve import resolve
from reelspec.runtime import Session
from reelspec.styles import STYLE_KEYS


def _board(styles: Any = None, elements: Any = None, scene_styles: Any = None) -> dict[str, Any]:
    canvas = {"size": [640, 360], "elements": elements or [CARD]}
    scene: dict[str, Any] = {"canvas": canvas, "dur": 2}
    if scene_styles is not None:
        scene["styles"] = scene_styles
    board: dict[str, Any] = {"version": 1, "title": "t", "scenes": [scene]}
    if styles is not None:
        board["styles"] = styles
    return board


CARD = {"type": "card", "id": "c", "at": [40, 40, 240, 160], "title": "Card"}


def _style_of(board: dict[str, Any], tmp: Path, j: int = 0) -> Any:
    out = resolve(board, tmp)
    assert [f for f in out.findings if f.severity == "error"] == [], out.findings
    return out.board["scenes"][0]["canvas"]["elements"][j].get("_style")


def _codes(board: dict[str, Any], tmp: Path) -> list[tuple[str, str, str]]:
    out = resolve(board, tmp)
    return [(f.code, f.pointer, f.message) for f in out.findings if f.severity == "error"]


def test_styles_class_beats_type_and_id_beats_class(tmp_path: Path) -> None:
    rules = {
        "card": {"radius": 4, "fill": "panel", "padding": 8},
        ".cta": {"radius": 12, "fill": "accent"},
        "#c": {"radius": 20},
        "variants": {"pill": {"padding": 2}},
    }
    el: dict[str, Any] = {**CARD, "class": "cta"}
    assert _style_of(_board(rules, [el]), tmp_path) == {
        "radius": 20,
        "fill": "accent",
        "padding": 8,
    }
    # a variant beats the id; the element's own `style:` beats everything
    el = {**CARD, "class": ["cta"], "variant": "pill", "style": {"radius": 30}}
    assert _style_of(_board(rules, [el]), tmp_path) == {
        "radius": 30,
        "fill": "accent",
        "padding": 2,
    }
    # a scene's rules beat the board's, key by key
    scene = {"card": {"radius": 9}}
    assert _style_of(_board(rules, [CARD], scene), tmp_path) == {
        "radius": 20, "fill": "panel", "padding": 8,
    }  # fmt: skip
    other = {**CARD, "id": "d"}
    assert _style_of(_board(rules, [other], scene), tmp_path) == {
        "radius": 9, "fill": "panel", "padding": 8,
    }  # fmt: skip
    # no rules: no `_style`, so the page draws as before
    assert _style_of(_board(None, [CARD]), tmp_path) is None


def test_styles_unknown_key_gives_e_style_with_allowed_keys(tmp_path: Path) -> None:
    found = _codes(_board({"card": {"radisu": 24}}), tmp_path)
    assert [(c, p) for c, p, _ in found] == [("E-STYLE", "/styles/card/radisu")]
    allowed = ", ".join(ELEMENTS["card"].style_keys)
    assert allowed in found[0][2] and "radius" in found[0][2]
    # every built-in element declares the keys it takes, from the catalogue
    assert all(e.style_keys and set(e.style_keys) <= set(STYLE_KEYS) for e in ELEMENTS.values())

    text = {"type": "text", "id": "t", "at": [10, 10], "text": "Hi"}
    project = tmp_path / "proj"
    (project / "reelspec" / "styles").mkdir(parents=True)
    (project / "reelspec.toml").write_text("")
    (project / "reelspec" / "styles" / "house.yaml").write_text("house: {card: {radius: 2}}\n")
    assert _style_of(_board("house"), project) == {"radius": 2}
    BAD: list[tuple[dict[str, Any], str]] = [
        (_board({"card": {"radisu": 1}}), "/styles/card/radisu"),
        (_board({".cta": {"glow": 1}}), "/styles/.cta/glow"),
        (_board({"#c": {"colour": "red"}}), "/styles/#c/colour"),
        (_board({"variants": {"pill": {"round": 1}}}), "/styles/variants/pill/round"),
        (_board(None, [CARD], {"card": {"shadw": 1}}), "/scenes/0/styles/card/shadw"),
        (
            _board(None, [{**CARD, "style": {"radus": 3}}]),
            "/scenes/0/canvas/elements/0/style/radus",
        ),
        (_board(None, [{**CARD, "variant": "pill"}]), "/scenes/0/canvas/elements/0/variant"),
        (_board({"cardd": {"radius": 3}}), "/styles/cardd"),
        (_board({"card": {"radius": -3}}), "/styles/card/radius"),
        (_board({"card": {"shadow": "huge"}}), "/styles/card/shadow"),
        (_board({"card": {"fill": "url(//evil/x)"}}), "/styles/card/fill"),
        (_board({"card": {"fill": "nosuchcolour"}}), "/styles/card/fill"),
        (_board({"card": {"color": "red;background:url(x)"}}), "/styles/card/color"),
        (_board({"card": {"font": "x;background:url(y)"}}), "/styles/card/font"),
        (_board({"card": {"font": 'Inter", evil'}}), "/styles/card/font"),
        (_board({"card": {"shadow": "inset 0 0 9px red"}}), "/styles/card/shadow"),
        (_board({".x": {"radius": 3}}, [{**text, "class": "x"}]), "/styles/.x/radius"),
        (_board("nosuch"), "/styles"),
        (_board(None, [{**CARD, "style": "round"}]), "/scenes/0/canvas/elements/0/style"),
    ]
    caught = 0
    for board, pointer in BAD:
        codes = _codes(board, tmp_path)
        caught += ("E-STYLE", pointer) in [(c, p) for c, p, _ in codes]
    recall = caught / len(BAD)
    assert recall >= 1.0, f"e_style_recall = {recall:.2f} ({caught}/{len(BAD)})"


def test_styles_card_radius_24_renders_rounded(tmp_path: Path) -> None:
    board = _board({"card": {"radius": 24, "shadow": "none", "stroke": 3}})
    out = resolve(board, tmp_path)
    assert [f for f in out.findings if f.severity == "error"] == []
    box = "document.querySelector('[data-el=c] [data-box]')"
    script = f"(() => {{ const s = getComputedStyle({box});"
    script += " return [s.borderTopLeftRadius, s.boxShadow, s.borderTopWidth]; })()"
    with Session((640, 360)) as session:
        session.load(out.board)
        session.seek(1)
        assert session.page.evaluate(script) == ["24px", "none", "3px"]
        session.load(resolve(_board(None), tmp_path).board)
        session.seek(1)
        assert session.page.evaluate(script)[0] == "14px"  # unstyled: as before


def test_styles_fill_color_font_and_shadow_none_reach_the_page(tmp_path: Path) -> None:
    rules = {"card": {"fill": "red", "color": "#00ff00", "font": "code", "shadow": "none"}}
    out = resolve(_board(rules), tmp_path)
    assert [f for f in out.findings if f.severity == "error"] == []
    box = "document.querySelector('[data-el=c] [data-box]')"
    script = f"(() => {{ const s = getComputedStyle({box});"
    script += " return [s.backgroundColor, s.boxShadow, s.color, s.fontFamily]; })()"
    with Session((640, 360)) as session:
        session.load(out.board)
        session.seek(1)
        bg, shadow, color, family = session.page.evaluate(script)
        assert (bg, shadow, color) == ("rgb(255, 0, 0)", "none", "rgb(0, 255, 0)")
        assert "monospace" in family
        # a theme role and a safe family name
        rules = {"card": {"fill": "accent", "font": "Open Sans"}}
        session.load(resolve(_board(rules), tmp_path).board)
        session.seek(1)
        bg, _, _, family = session.page.evaluate(script)
        assert bg != "rgba(0, 0, 0, 0)" and family == '"Open Sans"'
        # unstyled: the card keeps its own shadow
        session.load(resolve(_board(None), tmp_path).board)
        session.seek(1)
        assert session.page.evaluate(script)[1] != "none"

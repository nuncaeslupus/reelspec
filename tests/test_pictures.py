"""`pictures`: a storyboard as store pictures, each at its store's size and file limit."""

import io
import json
import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from PIL import Image

from reelspec import pictures, render
from reelspec.canvas_presets.build import Space
from reelspec.canvas_presets.pictures import SHOT_LAYOUTS, promo, shot
from reelspec.cli import main
from reelspec.framing import broken
from reelspec.model import Finding
from reelspec.presets import load_presets
from reelspec.resolve import resolve

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "examples" / "store"
SHAPES = {"wide": (2160.0, 720.0), "landscape": (1152.0, 720.0), "portrait": (720.0, 1564.0)}


def _board(
    tmp_path: Path, scenes: list[Any], size: tuple[int, int] = (2560, 1600), **top: Any
) -> Path:
    Image.new("RGB", size, "#3355aa").save(tmp_path / "shot.png")
    path = tmp_path / "board.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "title": "t", "scenes": scenes, **top}))
    return path


SHOT = {"shot": {"image": "shot.png", "text": "Every tab in its place"}}
PROMO = {"promo": {"text": "Tabkeeper", "sub": "Your tabs, tidy"}}


def _problems(found: list[Finding]) -> list[Finding]:
    """All but the notes: a font's width, and so I-SHRUNK, differs between machines."""
    return [f for f in found if f.severity != "info"]


def _codes(found: list[Finding]) -> list[str]:
    return [f.code for f in found]


def test_every_store_names_real_presets_and_kinds() -> None:
    for store in pictures.load_stores().values():
        assert store.source.startswith("https://") and store.pictures, store.name
        for pic in store.pictures:
            assert pic.preset in load_presets() and pic.kind in pictures.KINDS, pic
            assert "png" in load_presets()[pic.preset].outputs, pic
            assert pic.max is None or pic.min <= pic.max, pic


def test_plan_sends_scenes_by_kind_and_preset() -> None:
    board = {"scenes": [SHOT, PROMO, {**PROMO, "for": "chrome-promo-small"}]}
    jobs, found = pictures.plan(board, ["chrome"])
    assert found == []
    assert [(p.name, scenes) for p, scenes in jobs] == [
        ("screenshot", [0]),
        ("promo-small", [2]),  # the scene naming the preset wins
        ("promo-marquee", [1]),
    ]


def test_plan_reports_counts_unused_scenes_and_unknown_names() -> None:
    _, found = pictures.plan({"scenes": [SHOT] * 6 + [PROMO]}, ["chrome", "firefox"])
    assert [(f.code, f.pointer) for f in found] == [("E-PICTURE-COUNT", "/scenes/5")]
    _, found = pictures.plan({"scenes": [SHOT, PROMO]}, ["google-play-tablet"])
    assert _codes(found) == ["W-PICTURE-COUNT", "W-PICTURE-UNUSED"]
    _, found = pictures.plan({"scenes": [{**SHOT, "for": "poster"}]}, ["chrome", "shop"])
    assert [f.pointer for f in found] == ["/stores/1", "/scenes/0/for"]
    assert set(_codes(found)) == {"E-PICTURE-STORE"}


def test_encode_picture_falls_back_to_jpeg_over_the_limit() -> None:
    noise = Image.frombytes("RGBA", (200, 200), os.urandom(200 * 200 * 4))
    buf = io.BytesIO()
    noise.save(buf, "PNG")
    data, suffix = pictures.encode_picture(buf.getvalue(), 10_000_000)
    assert suffix == ".png" and Image.open(io.BytesIO(data)).mode == "RGB"  # no alpha
    data, suffix = pictures.encode_picture(buf.getvalue(), 90_000)
    assert suffix == ".jpg" and len(data) <= 90_000


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("size", [(2560, 1600), (1170, 2532), (900, 900)])
def test_shot_keeps_the_screenshot_whole(tmp_path: Path, shape: str, size: tuple[int, int]) -> None:
    Image.new("RGB", size).save(tmp_path / "shot.png")
    w, h = SHAPES[shape]
    space = Space(w, h, 2.0, base=tmp_path)
    fields = {"image": "shot.png", "text": "Every tab in its place", "sub": "By topic"}
    fields["skin"] = "none"
    for layout in SHOT_LAYOUTS:
        canvas, sources = shot({**fields, "layout": layout}, space)
        assert canvas["size"] == [w, h] and len(sources) == len(canvas["elements"])
        (pic,) = [e for e in canvas["elements"] if e["type"] == "image"]
        x, y, pw, ph = pic["at"]
        assert x >= 0 and y >= 0 and x + pw <= w + 1, layout
        if layout != "full":
            assert pw / ph == pytest.approx(size[0] / size[1], rel=0.01), layout
        if layout != "bleed":
            assert y + ph <= h + 1, layout
        for text in (e for e in canvas["elements"] if e["type"] == "stack"):
            tx, ty, tw, th = text["at"]
            apart = ty + th <= y + 5 or ty >= y + ph - 1 or tx + tw <= x + 1 or tx >= x + pw - 1
            assert apart, (layout, text["at"], pic["at"])


def test_google_play_gets_an_android_phone(tmp_path: Path) -> None:
    Image.new("RGB", (1080, 2400)).save(tmp_path / "p.png")
    for name, skin in {"google-play-phone": "android-phone", "app-store-iphone": "iphone"}.items():
        space = Space.of(load_presets()[name], tmp_path)
        canvas, _ = promo({"text": "x", "image": "p.png"}, space)
        assert [e["skin"] for e in canvas["elements"] if e["type"] == "frame-device"] == [skin]


def test_pictures_have_the_store_sizes_and_no_alpha(tmp_path: Path) -> None:
    path = _board(tmp_path, [SHOT, PROMO], stores=["chrome", "edge", "snap"])
    out = pictures.pictures(path, tmp_path / "out", sheet=tmp_path / "sheet.png")
    assert out.findings == []
    got = {}
    for name, file in out.outputs.items():
        with Image.open(file) as im:
            assert im.mode == "RGB", name
            got[name] = im.size
    got.pop("sheet")
    assert got == {
        "chrome/screenshot-1.png": (1280, 800),
        "chrome/promo-small.png": (440, 280),
        "chrome/promo-marquee.png": (1400, 560),
        "edge/screenshot-1.png": (1280, 800),
        "edge/promo-small.png": (440, 280),
        "edge/promo-large.png": (1400, 560),
        "snap/screenshot-1.png": (1920, 1080),
        "snap/banner.png": (1920, 640),
    }


def test_findings_name_the_board_scene_and_size(tmp_path: Path) -> None:
    long = {"promo": {"text": "Supercalifragilistic" * 4}}
    path = _board(tmp_path, [SHOT, long], (640, 400), stores=["chrome"])
    out = pictures.pictures(path, tmp_path / "out")
    assert not out.outputs and not (tmp_path / "out").exists()  # nothing half-written
    by_code = {f.code: f for f in out.findings}
    assert by_code["E-OVERFLOW"].pointer == "/scenes/1/promo/text"
    assert by_code["E-OVERFLOW"].scene == 1 and "[440x280]" in by_code["E-OVERFLOW"].message
    assert by_code["W-BLURRY"].pointer == "/scenes/0/shot/image"


def test_check_uses_the_stores_sizes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _board(
        tmp_path, [SHOT, SHOT, {**PROMO, "for": "tile"}], (1080, 2400), stores=["google-play"]
    )
    assert main(["check", str(path), "--json"]) == 0
    codes = [f["code"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert codes == ["W-PICTURE-COUNT", "W-PICTURE-UNUSED"]
    assert not (tmp_path / "board-pictures").exists()


def test_cli_lists_stores_and_needs_one(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["pictures"]) == 0
    assert "Snap Store" in capsys.readouterr().out
    assert main(["pictures", str(_board(tmp_path, [SHOT]))]) == 2
    assert "--store" in capsys.readouterr().err


def test_a_fractional_font_size_shrinks_and_ends(tmp_path: Path) -> None:
    """`fit: shrink` on a 26.9 px text once halved the same range for ever."""
    text = {"type": "text", "text": "Open, saved or closed", "size": 26.9, "at": [40, 40, 200, 34]}
    scene = {"canvas": {"elements": [text]}, "fit": "shrink"}
    found = render.check(_board(tmp_path, [scene])).findings
    assert "I-SHRUNK" in _codes(found)


def test_still_lays_out_for_the_preset_asked_for(tmp_path: Path) -> None:
    out = render.still(_board(tmp_path, [PROMO]), 0, tmp_path / "s.png", "snap-banner", force=True)
    assert out.page["scenes"][0]["canvas"]["size"] == [2160, 720]


@pytest.mark.parametrize("name", ["board.yaml", "phone.yaml"])
def test_store_examples_check_clean(name: str) -> None:
    found = pictures.pictures(STORE / name, draw=False).findings
    assert [f for f in found if f.severity != "info"] == []


def test_a_long_text_is_an_error_and_the_screenshot_stays(tmp_path: Path) -> None:
    Image.new("RGB", (2560, 1600)).save(tmp_path / "shot.png")
    long = {"image": "shot.png", "text": "Tabs", "sub": "words that go on and on " * 40}
    for layout in SHOT_LAYOUTS:
        canvas, _ = shot({**long, "layout": layout, "skin": "none"}, Space(base=tmp_path))
        (pic,) = [e for e in canvas["elements"] if e["type"] == "image"]
        assert min(pic["at"][2:]) > 150, layout
    path = _board(tmp_path, [{"shot": long}], stores=["firefox"])
    errors = [f for f in pictures.pictures(path, draw=False).findings if f.severity == "error"]
    assert ("E-OVERFLOW", "/scenes/0/shot/sub") in [(f.code, f.pointer) for f in errors]


def test_a_japanese_headline_wraps_at_its_size(tmp_path: Path) -> None:
    text = "すべてのタブをひとつの場所にまとめて簡単に見つけることができます"
    path = _board(tmp_path, [{"shot": {"image": "shot.png", "text": text}}], stores=["firefox"])
    found = pictures.pictures(path, draw=False).findings
    assert not {"W-TEXT-SMALL", "E-OVERFLOW", "I-SHRUNK"} & set(_codes(found)), found


def test_a_second_run_removes_the_pictures_it_replaces(tmp_path: Path) -> None:
    out = tmp_path / "out"
    pictures.pictures(_board(tmp_path, [SHOT, SHOT], stores=["firefox"]), out)
    (out / "firefox" / "screenshot-mine.png").write_bytes(b"mine")
    Image.new("RGB", (9, 9)).save(out / "firefox" / "screenshot-7.png")  # not ours: kept
    pictures.pictures(_board(tmp_path, [SHOT], stores=["firefox"]), out)
    left = sorted(p.name for p in (out / "firefox").iterdir())
    assert left == ["screenshot-1.png", "screenshot-7.png", "screenshot-mine.png"]


def test_a_picture_over_the_limit_as_jpeg_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pictures, "encode_picture", lambda png, limit: (b"x" * (limit + 1), ".jpg"))
    out = pictures.pictures(_board(tmp_path, [SHOT], stores=["snap"]), tmp_path / "out")
    assert "E-SIZE-BUDGET" in _codes(out.findings) and not out.outputs


def test_stores_of_one_size_keep_their_own_phone(tmp_path: Path) -> None:
    """Snap and Google Play tablet are both 1920x1080, with different phone shells."""
    path = _board(tmp_path, [SHOT], (1080, 2400), stores=["snap", "google-play-tablet"])
    out = pictures.pictures(path, tmp_path / "out").outputs
    a, b = (out[f"{s}/screenshot-1.png"].read_bytes() for s in ("snap", "google-play-tablet"))
    assert a != b


def test_a_run_with_nothing_for_a_store_keeps_its_pictures(tmp_path: Path) -> None:
    out = tmp_path / "out"
    pictures.pictures(_board(tmp_path, [SHOT], stores=["firefox"]), out)
    pictures.pictures(_board(tmp_path, [PROMO], stores=["firefox"]), out)
    assert (out / "firefox" / "screenshot-1.png").exists()


@pytest.mark.parametrize(
    ("size", "store", "layout", "code"),
    [
        ((1280, 12000), "firefox", "top", "E-PICTURE-SHAPE"),
        ((1280, 12000), "firefox", "left", "E-PICTURE-SHAPE"),
        ((1280, 12000), "firefox", "bleed", None),
        ((1280, 3000), "chrome", "top", "E-PICTURE-SHAPE"),
        ((390, 3000), "firefox", "top", "E-PICTURE-SHAPE"),
        ((1080, 2640), "firefox", "top", None),
        ((1644, 3840), "chrome", "top", None),
        ((400, 1080), "chrome", "top", None),
        ((800, 2160), "firefox", "top", None),
        ((2560, 1600), "iphone", "top", "W-PICTURE-SHAPE"),
        ((2560, 1600), "ipad", "top", None),
    ],
)
def test_a_screenshot_of_the_wrong_shape_is_found(
    tmp_path: Path, size: tuple[int, int], store: str, layout: str, code: str | None
) -> None:
    scene = {"shot": {**SHOT["shot"], "layout": layout}}
    found = pictures.pictures(_board(tmp_path, [scene], size, stores=[store]), draw=False).findings
    shape = [(f.code, f.pointer) for f in found if "SHAPE" in f.code]
    assert shape == ([(code, "/scenes/0/shot/image")] if code else [])


def _damaged(tmp_path: Path, name: str, damage: str) -> None:
    """`name` holding junk, nothing, or a real picture that is cut short or has a bad part."""
    path = tmp_path / name
    svg = '<svg viewBox="0 0 9 9"><rect width="9" height="9"/><path d="M0 0L9 9"/></svg>'
    if name.endswith(".svg"):
        whole = svg.encode()
    else:
        kind = {"jpg": "JPEG", "webp": "WEBP", "bmp": "BMP", "gif": "GIF"}.get(name[-3:], "PNG")
        kind = "WEBP" if name.endswith("webp") else kind
        buf = io.BytesIO()
        Image.effect_noise((300, 200), 90).convert("RGB").save(buf, kind)
        whole = buf.getvalue()
    at = len(whole) // 2
    bad_part = whole.replace(b"IDAT", b"ID\0T", 1)
    data = {"text": b"junk", "empty": b"", "cut": whole[:at], "part": bad_part}[damage]
    path.write_bytes(data)


@pytest.mark.parametrize(
    ("name", "damage"),
    [(n, d) for n in ("a.png", "a.jpg", "a.webp", "a.gif", "a.bmp", "a.svg", "a", "a.bin")
     for d in ("text", "empty", "cut")] + [("a.png", "part")],
)  # fmt: skip
@pytest.mark.parametrize("field", ["image", "logo"])
def test_a_damaged_picture_is_an_error(tmp_path: Path, field: str, name: str, damage: str) -> None:
    scene = {"promo": {"text": "Tabkeeper", field: name}}
    path = _board(tmp_path, [scene], stores=["github"])
    _damaged(tmp_path, name, damage)
    board = yaml.safe_load(path.read_text()) | {"preset": "github-social"}
    found = resolve(board, tmp_path, font_mode="offline").findings
    assert {f.pointer for f in found if f.code == "E-ASSET"} == {f"/scenes/0/promo/{field}"}


def test_a_damaged_picture_writes_no_files(tmp_path: Path) -> None:
    path = _board(tmp_path, [{"promo": {"text": "T", "logo": "a.svg"}}], stores=["github"])
    _damaged(tmp_path, "a.svg", "empty")
    out = pictures.pictures(path, tmp_path / "out")
    assert "E-ASSET" in _codes(out.findings) and not out.outputs


def test_a_large_picture_cut_short_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "big.png"
    Image.new("L", (6000, 5000)).save(path)
    assert broken(path) == ""
    assert Space(base=tmp_path).picture("big.png") == (6000, 5000)
    path.write_bytes(path.read_bytes()[:-2000])
    assert broken(path)


def test_an_unused_scene_with_a_variable_is_valid(tmp_path: Path) -> None:
    unused = {**PROMO, "for": "tile", "dur": "{{d}}"}
    path = _board(tmp_path, [SHOT, unused], stores=["firefox"], vars={"d": 3})
    assert _codes(pictures.pictures(path, draw=False).findings) == ["W-PICTURE-UNUSED"]


def test_a_turned_photo_is_framed_as_shown(tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (2532, 1170)).save(tmp_path / "turned.jpg", exif=exif)
    assert Space(base=tmp_path).picture("turned.jpg") == (1170, 2532)


def test_an_svg_without_a_viewbox_has_its_own_size(tmp_path: Path) -> None:
    (tmp_path / "logo.svg").write_text('<svg xmlns="x" width="300" height="100px"></svg>')
    assert Space(base=tmp_path).picture("logo.svg") == (300, 100)


def test_a_small_logo_is_found_blurry(tmp_path: Path) -> None:
    path = _board(tmp_path, [{"promo": {"text": "T", "logo": "shot.png"}}], (16, 16))
    found = pictures.pictures(path, stores=["github"], draw=False).findings
    assert [(f.code, f.pointer) for f in found] == [("W-BLURRY", "/scenes/0/promo/logo")]


def test_a_run_with_nothing_to_draw_is_an_error(tmp_path: Path) -> None:
    path = _board(tmp_path, [SHOT, {"shott": {}}], stores=["github"])
    out = pictures.pictures(path, tmp_path / "out")
    codes = _codes(out.findings)
    assert "E-PICTURE-COUNT" in codes and "E-SCHEMA" in codes and not out.outputs


def test_social_is_one_promo_in_every_shape(tmp_path: Path) -> None:
    promo = {"promo": {**PROMO["promo"], "image": "shot.png", "logo": "shot.png"}}
    out = pictures.pictures(_board(tmp_path, [promo], stores=["social"]), tmp_path / "out")
    assert not _problems(out.findings)
    shapes = {name: Image.open(path).size for name, path in out.outputs.items()}
    assert shapes == {
        "instagram/square-1.png": (1080, 1080),
        "instagram/portrait-1.png": (1080, 1350),
        "instagram/story-1.png": (1080, 1920),
        "facebook/post-1.png": (1200, 630),
        "x/post-1.png": (1600, 900),
        "linkedin/post-1.png": (1200, 630),
        "link-preview/image.png": (1200, 630),
        "github/social.png": (1280, 640),
    }


def test_a_group_names_real_stores_and_repeats_none() -> None:
    board = {"scenes": [PROMO]}
    for group, names in pictures.load_groups().items():
        assert set(names) <= pictures.load_stores().keys() and group not in pictures.load_stores()
        jobs, _ = pictures.plan(board, [group, names[0]])
        got = [(pic.store, pic.name) for pic, _ in jobs]
        assert len(got) == len(set(got)) and {store for store, _ in got} == set(names)


def test_a_story_keeps_its_text_off_the_apps_bars(tmp_path: Path) -> None:
    space = Space.of(load_presets()["instagram-story"], tmp_path)
    canvas, _ = promo({"text": "Tabkeeper", "image": "none.png"}, space)
    words = next(el for el in canvas["elements"] if el["type"] == "stack")
    assert words["at"][1] * space.scale >= 250


def test_a_still_uses_its_own_file_limit_not_the_videos() -> None:
    square = next(p for p in pictures.load_stores()["instagram"].pictures if p.name == "square")
    assert square.budget == 8_000_000
    assert all(p.budget <= 100_000_000 for s in pictures.load_stores().values() for p in s.pictures)


@pytest.mark.parametrize("text", ["Tabkeeper keeps your tabs", "Every tab you open, in its place"])
def test_a_sentence_with_logo_and_screenshot_fits_every_social_shape(
    tmp_path: Path, text: str
) -> None:
    (tmp_path / "logo.svg").write_text((STORE / "logo.svg").read_text())
    fields = {"text": text, "sub": "Tidy", "image": "shot.png", "logo": "logo.svg"}
    for scene in ({"promo": fields}, {"promo": {k: v for k, v in fields.items() if k != "sub"}}):
        path = _board(tmp_path, [scene], stores=["social"])
        assert not _problems(pictures.pictures(path, draw=False).findings)


@pytest.mark.parametrize("layout", SHOT_LAYOUTS)
def test_a_shot_fits_every_wide_social_shape(tmp_path: Path, layout: str) -> None:
    fields = {**SHOT["shot"], "sub": "What you have open, grouped by topic", "layout": layout}
    path = _board(tmp_path, [{"shot": fields, "for": "banner"}])
    found = pictures.pictures(path, stores=["github", "x", "linkedin"], draw=False).findings
    assert not _problems(found)


@pytest.mark.parametrize("font", ["DejaVu Sans", "Liberation Mono"])
def test_a_wide_font_stays_inside_every_social_shape(tmp_path: Path, font: str) -> None:
    promo = {"promo": {**PROMO["promo"], "image": "shot.png"}}
    theme = {"fonts": {"heading": font, "body": font}}
    found = pictures.pictures(
        _board(tmp_path, [promo], stores=["social"], theme=theme), draw=False
    ).findings
    assert {f.code for f in _problems(found)} <= {"W-FONT-UNEMBEDDED"}


def test_a_canvas_without_words_or_motion_is_its_own_picture(tmp_path: Path) -> None:
    """Such a scene lasted 0 s (or just its motion), so the next one was drawn in its place."""
    fade = {"at": 0, "target": "r", "action": "fade-in", "dur": 0.2}
    scenes = []
    for color, timeline in (("#ff0000", []), ("#00ff00", [fade]), ("#0000ff", [])):
        rect = {"id": "r", "type": "shape", "kind": "rect", "fill": color, "at": [0, 0, 1280, 720]}
        scenes.append({"canvas": {"elements": [rect], "timeline": timeline}})
    out = pictures.pictures(_board(tmp_path, scenes, stores=["chrome"]), tmp_path / "out")
    assert _problems(out.findings) == []
    seen = []
    for n in (1, 2, 3):
        with Image.open(tmp_path / "out" / "chrome" / f"screenshot-{n}.png") as im:
            seen.append(im.convert("RGB").getpixel((640, 400)))
    assert seen == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]


def test_a_data_file_fills_the_scenes_no_store_draws(tmp_path: Path) -> None:
    (tmp_path / "n.csv").write_text("n\n2\n", encoding="utf-8")
    tile = {"promo": {"text": "{{= n[0]}}"}, "for": "tile", "dur": "{{= n[0]}}"}
    path = _board(tmp_path, [SHOT, tile], (1080, 2400), stores=["google-play"], data="n.csv")
    out = pictures.pictures(path, draw=False)
    assert "E-SCHEMA" not in _codes(out.findings)

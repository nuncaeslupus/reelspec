from pathlib import Path
from typing import Any

from reelspec.resolve import load_board, resolve


def _board(*scenes: dict[str, Any], **header: Any) -> dict[str, Any]:
    return {"version": 1, "title": "t", "scenes": list(scenes), **header}


def test_vars_substitute_in_text_and_keep_number_type(tmp_path: Path) -> None:
    raw = _board(
        {"title": {"text": "{{name}} v{{version}}", "sub": "{{count}}"}},
        {"numbers": {"items": [{"label": "stars", "value": "{{count}}"}]}},
        vars={"name": "reelspec"},
    )
    res = resolve(raw, tmp_path, {"version": "0.1", "count": "42"})
    assert res.ok, res.findings
    assert res.board["scenes"][0]["title"] == {"text": "reelspec v0.1", "sub": "42"}
    assert res.board["scenes"][1]["numbers"]["items"][0]["value"] == 42
    assert res.board["vars"] == {"name": "reelspec"}


def test_missing_var_is_e_var_at_its_pointer(tmp_path: Path) -> None:
    res = resolve(_board({"title": {"text": "{{nope}}"}}), tmp_path)
    assert [(f.code, f.pointer, f.scene) for f in res.findings] == [
        ("E-VAR", "/scenes/0/title/text", 0)
    ]


def test_assets_inline_as_data(tmp_path: Path) -> None:
    (tmp_path / "a.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (tmp_path / "b.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (tmp_path / "p.html").write_text("<b>hi</b>")
    (tmp_path / "f.woff2").write_bytes(b"wOF2")
    (tmp_path / "board.yaml").write_text(
        "version: 1\ntitle: t\ntheme: {fonts: {heading: f.woff2, body: Inter}}\nscenes:\n"
        "  - zoom: {a: a.svg, b: b.png}\n"
        "  - gallery: {items: [p.html, {html: '<i>x</i>'}]}\n"
    )
    res = load_board(tmp_path / "board.yaml")
    assert res.ok, res.findings
    zoom = res.board["scenes"][0]["zoom"]
    assert zoom["a"] == {"svg": "<svg xmlns='http://www.w3.org/2000/svg'/>"}
    assert zoom["b"]["src"].startswith("data:image/png;base64,")
    items = res.board["scenes"][1]["gallery"]["items"]
    assert items == [{"result": {"html": "<b>hi</b>"}}, {"result": {"html": "<i>x</i>"}}]
    assert res.board["theme"]["fonts"] == {"heading": "reelspec-heading-f", "body": "Inter"}
    assert res.board["_fonts"][0]["src"].startswith("data:font/woff2;base64,")


def test_missing_asset_and_font_are_e_asset(tmp_path: Path) -> None:
    raw = _board(
        {"compare": {"from": "gone.png", "to": {"html": "ok"}}},
        {"terminal": {"lines": "session.txt"}},
        theme={"fonts": {"code": "mono.ttf"}},
    )
    res = resolve(raw, tmp_path)
    assert sorted((f.code, f.pointer) for f in res.findings) == [
        ("E-ASSET", "/scenes/0/compare/from"),
        ("E-ASSET", "/scenes/1/terminal/lines"),
        ("E-ASSET", "/theme/fonts/code"),
    ]


def test_schema_errors_stop_before_inlining(tmp_path: Path) -> None:
    res = resolve(_board({"title": {"txt": "x"}}), tmp_path)
    assert not res.ok
    assert {f.code for f in res.findings} == {"E-SCHEMA"}


def test_refs_outside_the_storyboard_dir_are_e_asset(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET")
    base = tmp_path / "story"
    base.mkdir()
    (base / "link.txt").symlink_to(secret)
    raw = _board(
        {"terminal": {"lines": str(secret)}},
        {"terminal": {"lines": "../secret.txt"}},
        {"terminal": {"lines": "link.txt"}},
        {"zoom": {"a": "../secret.txt", "b": {"html": "ok"}}},
        {"board": {"data": "../secret.txt"}},
        {"split": {"code": {"file": "../secret.txt"}, "result": {"html": "ok"}}},
        theme={"fonts": {"code": "../f.woff2"}},
    )
    (tmp_path / "f.woff2").write_bytes(b"wOF2")
    res = resolve(raw, base)
    assert "TOP SECRET" not in repr(res.board)
    assert sorted((f.code, f.pointer) for f in res.findings) == [
        ("E-ASSET", "/scenes/0/terminal/lines"),
        ("E-ASSET", "/scenes/1/terminal/lines"),
        ("E-ASSET", "/scenes/2/terminal/lines"),
        ("E-ASSET", "/scenes/3/zoom/a"),
        ("E-ASSET", "/scenes/4/board/data"),
        ("E-ASSET", "/scenes/5/split/code/file"),
        ("E-ASSET", "/theme/fonts/code"),
    ]
    assert all("outside the storyboard directory" in f.message for f in res.findings)


def test_code_string_is_literal_and_file_form_reads_file(tmp_path: Path) -> None:
    (tmp_path / "code.py").write_text("x = 1\n")
    raw = _board(
        {"split": {"code": "code.py", "result": {"html": "a"}}},
        {"stack": {"items": [{"code": {"file": "code.py"}}]}},
    )
    res = resolve(raw, tmp_path)
    assert res.ok, res.findings
    assert res.board["scenes"][0]["split"]["code"] == "code.py"
    assert res.board["scenes"][1]["stack"]["items"][0]["code"] == "x = 1\n"

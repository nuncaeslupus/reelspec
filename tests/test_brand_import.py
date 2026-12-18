"""`reelspec brand import` and `reelspec brand template` (`brand_import.py`, spec section 5, v0.4).

The fixture kits in `tests/fixtures/brand/` are one per format: CSS custom properties with
`font-family` rules and `@font-face`, W3C DTCG and Tokens Studio JSON, a Tailwind theme as
JSON, and a `name,value` CSV. Gate: `brand_import_role_errors == 0`, the count of palette
roles and fonts that differ from the expected ones over all fixtures.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import brand_import, render
from reelspec.cli import main

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "brand"
# fixture -> expected palette (theme keys; the muted role is `dim`) and fonts
EXPECTED: dict[str, dict[str, dict[str, str]]] = {
    "acme.css": {
        "palette": {
            "bg": "#0b1b2b",
            "panel": "#13293f",
            "ink": "#f4f7fb",
            "dim": "#9fb3c8",
            "accent": "#ff6a3d",
        },
        "fonts": {"heading": "Poppins", "body": "Inter", "code": "JetBrains Mono"},
    },
    "dtcg.json": {
        "palette": {
            "bg": "#ffffff",
            "panel": "#f1f5f9",
            "ink": "#0f172a",
            "dim": "#64748b",
            "accent": "#6d28d9",
        },
        "fonts": {"heading": "Playfair Display", "body": "Source Sans 3"},
    },
    "tokens-studio.json": {
        "palette": {
            "bg": "#fffaf0",
            "panel": "#f3ead8",
            "ink": "#2b2118",
            "dim": "#7a6a58",
            "accent": "#c2410c",
        },
        "fonts": {"heading": "Lora", "body": "Nunito"},
    },
    "tailwind.json": {
        "palette": {
            "bg": "#052e16",
            "panel": "#0b3d22",
            "ink": "#ecfdf5",
            "dim": "#86efac",
            "accent": "#16a34a",
        },
        "fonts": {"heading": "Space Grotesk", "body": "Manrope", "code": "IBM Plex Mono"},
    },
    "guidelines.csv": {
        "palette": {
            "bg": "#fafafa",
            "panel": "#ffffff",
            "ink": "#1a1a1a",
            "dim": "#6b6b6b",
            "accent": "#d62828",
        },
        "fonts": {"heading": "Archivo Black", "body": "Work Sans"},
    },
}


def _errors(theme: dict[str, Any], expected: dict[str, dict[str, str]]) -> int:
    return sum(
        theme.get(group, {}).get(key) != value
        for group, keys in expected.items()
        for key, value in keys.items()
    )


def brand_import_role_errors() -> int:
    """Palette roles and fonts that differ from the expected ones, over all fixtures."""
    total = 0
    for name, expected in EXPECTED.items():
        theme, _ = brand_import.import_file(FIXTURES / name)
        total += _errors(theme, expected)
    return total


def _board(dir_: Path, theme: str) -> Path:
    board = {
        "version": 1,
        "title": "Kit",
        "theme": theme,
        "scenes": [
            {"title": {"text": "Brand kit", "sub": "Imported from tokens"}},
            {"outro": {"text": "Thanks", "cmd": "pip install acme", "url": "acme.dev"}},
        ],
    }
    path = dir_ / "board.yaml"
    path.write_text(yaml.safe_dump(board))
    return path


def _clean(board: Path) -> list[tuple[str, str]]:
    return [(f.code, f.pointer) for f in render.check(board).findings if f.severity != "info"]


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_import_fixtures_map_expected_roles(name: str, tmp_path: Path) -> None:
    out = tmp_path / "themes" / "kit.yaml"
    assert main(["brand", "import", str(FIXTURES / name), "-o", str(out)]) == 0
    theme = yaml.safe_load(out.read_text())
    assert _errors(theme, EXPECTED[name]) == 0, theme
    assert theme["name"] == "kit" and theme["brand"]["lock"] == ["palette", "fonts"]
    assert _clean(_board(tmp_path, "themes/kit.yaml")) == []


def test_brand_import_role_errors_gate() -> None:
    errors = brand_import_role_errors()
    print(f"brand_import_role_errors={errors}")
    assert errors == 0


def test_unmapped_roles_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    kit = tmp_path / "tiny.css"
    kit.write_text(":root { --bg: #ffffff; --brand: #e11d48; }")
    theme, found = brand_import.import_file(kit)
    assert theme["palette"] == {"bg": "#ffffff", "accent": "#e11d48"}
    assert {f.code for f in found} == {"I-BRAND-MAP"} and {f.severity for f in found} == {"info"}
    unset = sorted(f.pointer for f in found if "unset" in f.message)
    assert unset == [
        "/fonts/body",
        "/fonts/heading",
        "/palette/dim",
        "/palette/ink",
        "/palette/panel",
    ]
    mapped = [f for f in found if "unset" not in f.message]
    assert [f.pointer for f in mapped] == ["/palette/bg", "/palette/accent"]
    assert "--bg" in mapped[0].message and "#ffffff" in mapped[0].message
    out = tmp_path / "themes" / "tiny.yaml"
    assert main(["brand", "import", str(kit), "-o", str(out), "--json"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert len(printed["findings"]) == len(found) and printed["ok"]


def test_contrast_fallback_fills_roles_without_keywords(tmp_path: Path) -> None:
    kit = tmp_path / "plain.csv"
    kit.write_text("Snow,#fdfdfd\nCoal,#111111\nTeal,#0f766e\nStone,#6b7280\nMist,#f3f4f6\n")
    theme, found = brand_import.import_file(kit)
    assert theme["palette"] == {
        "bg": "#fdfdfd",
        "ink": "#111111",
        "accent": "#0f766e",
        "panel": "#f3f4f6",
        "dim": "#6b7280",
    }
    assert all("contrast" in f.message for f in found if f.pointer.startswith("/palette"))


def test_bad_inputs_exit_2(tmp_path: Path) -> None:
    out = tmp_path / "t.yaml"
    assert main(["brand", "import", str(tmp_path / "missing.css"), "-o", str(out)]) == 2
    (tmp_path / "x.txt").write_text("hello")
    assert main(["brand", "import", str(tmp_path / "x.txt"), "-o", str(out)]) == 2
    (tmp_path / "x.json").write_text('{"nothing": 1}')
    assert main(["brand", "import", str(tmp_path / "x.json"), "-o", str(out)]) == 2
    (tmp_path / "bad.json").write_text("{")
    assert main(["brand", "import", str(tmp_path / "bad.json"), "-o", str(out)]) == 2
    assert not out.exists()


def test_brand_template_checks_clean(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["brand", "template"]) == 0
    text = capsys.readouterr().out
    assert text.startswith("#") and "lock:" in text
    out = tmp_path / "themes" / "mine.yaml"
    assert main(["brand", "template", "-o", str(out)]) == 0
    assert out.read_text() == text
    assert _clean(_board(tmp_path, "themes/mine.yaml")) == []


def test_malformed_shapes_exit_2(tmp_path: Path) -> None:
    bad = tmp_path / "tw.json"
    bad.write_text('{"theme": {"colors": ["#fff"], "extend": 3}}')
    assert main(["brand", "import", str(bad), "-o", str(tmp_path / "t.yaml")]) == 2

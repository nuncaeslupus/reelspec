"""i18n model: `locales`, `i18n/<locale>.yaml`, `{{t.key}}`, `--locale`, names, reading units.

Gate: `i18n_defect_recall >= 1.0`: each board in `examples/defects/i18n/` yields exactly its
expected code, pointer and locale over all its locales (first line
`# expect: CODE POINTER LOCALE`; an empty locale means the finding carries none).
"""

import re
from pathlib import Path
from typing import Any

import pytest

from reelspec import i18n
from reelspec.checks.static import check_file
from reelspec.cli import main
from reelspec.resolve import resolve
from reelspec.timeline import compute

ROOT = Path(__file__).resolve().parents[1]
I18N_DEFECTS = ROOT / "examples" / "defects" / "i18n"

Found = tuple[str, str, str | None]


def _expected(path: Path) -> Found:
    match = re.match(r"# expect: (\S+) (\S*) ?(\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER LOCALE' first line"
    return match.group(1), match.group(2), match.group(3) or None


def _defects() -> list[Path]:
    return sorted(I18N_DEFECTS.glob("*.yaml"))


def _found(path: Path) -> list[Found]:
    return [(f.code, f.pointer, f.locale) for f in check_file(path)]


def i18n_defect_recall() -> float:
    hits = [_found(p) == [_expected(p)] for p in _defects()]
    return sum(hits) / len(hits)


@pytest.mark.parametrize("path", _defects(), ids=lambda p: p.name)
def test_i18n_defects_yield_exact_code_pointer_locale(path: Path) -> None:
    assert _found(path) == [_expected(path)]


def test_i18n_defect_recall_is_one() -> None:
    recall = i18n_defect_recall()
    print(f"i18n_defect_recall={recall} over {len(_defects())} boards")
    assert len(_defects()) >= 6 and recall >= 1.0


def _board(**header: Any) -> dict[str, Any]:
    scenes = [{"title": {"text": "{{t.headline}}", "sub": "{{t.cta.label}} · {{name}}"}}]
    return {"version": 1, "title": "t", "scenes": scenes, **header}


def test_apply_fills_each_locale_and_nested_keys() -> None:
    raw = _board(locales=["en", "es"], vars={"name": "tabby"})
    for locale, text, sub in (
        ("en", "Pretty tables", "Install now · tabby"),
        ("es", "Tablas bonitas", "Instalar ya · tabby"),
    ):
        res = resolve(raw, I18N_DEFECTS, locale=locale)
        assert res.ok, res.findings
        assert res.board["scenes"][0]["title"] == {"text": text, "sub": sub}
        assert res.board["_locale"] == locale


def test_var_override_beats_the_i18n_file() -> None:
    res = resolve(_board(locales=["en"]), I18N_DEFECTS, {"t.headline": "Hi", "name": "x"})
    assert res.ok, res.findings
    assert res.board["scenes"][0]["title"]["text"] == "Hi"


def test_locale_choice() -> None:
    raw = _board(locales=["en", "es", "ja"])
    assert i18n.chosen(raw, None) == ["en"]
    assert i18n.chosen(raw, "all") == ["en", "es", "ja"]
    assert i18n.chosen(raw, "es") == ["es"]
    assert i18n.chosen(_board(), None) == ["en"]
    with pytest.raises(ValueError, match="fr"):
        i18n.chosen(raw, "fr")


def test_cjk_reading_units() -> None:
    assert i18n.reading_units("Pretty tables in your terminal", "en") == 5
    assert i18n.reading_units("きれいな表をターミナルで", "ja") == 6  # 12 characters / 2
    assert i18n.reading_units("今日 は", "zh") == 1.5  # spaces are not characters
    assert i18n.reading_units("Reelspec でかんたん", "ja") == 1 + 2.5  # a Latin word stays a word
    assert i18n.reading_units("안녕하세요 세계", "ko") == 3.5
    assert i18n.reading_units("Tablas bonitas", "es-MX") == 2
    # the timeline reads the board's locale: one unspaced word in en, 12 characters in ja
    board = {
        "version": 1,
        "title": "t",
        "locales": ["en", "ja"],
        "defaults": {"pace_wpm": 60},
        "scenes": [{"title": {"text": "きれいな表をターミナルで"}}],
    }
    assert compute(board, [0.0]).scenes[0].reading == pytest.approx(1.0)
    board["_locale"] = "ja"
    assert compute(board, [0.0]).scenes[0].reading == pytest.approx(6.0)


def test_locale_all_output_names() -> None:
    base = Path("out/demo")
    assert i18n.output_base(base, "es", multi=False) == base
    assert i18n.output_base(base, "es", multi=True) == Path("out/demo.es")
    assert i18n.output_base(Path("out/{{locale}}/demo"), "ja", multi=True) == Path("out/ja/demo")
    assert i18n.output_base(Path("out/demo-{{locale}}"), "ja", multi=False) == Path("out/demo-ja")


def test_cli_render_locale_all_names_each_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from reelspec import render

    calls: list[tuple[Path | None, str | None]] = []

    def fake(
        path: Path, base: Path | None, *args: Any, locale: str | None = None, **kw: Any
    ) -> Any:
        calls.append((base, locale))
        return render.Outcome(outputs={"gif": Path(f"{base}.gif")})

    monkeypatch.setattr(render, "render_one", fake)
    board = I18N_DEFECTS / "key-missing-locale.yaml"
    out = tmp_path / "demo"
    assert main(["render", str(board), "-o", str(out), "--locale", "all"]) == 0
    assert calls == [(tmp_path / "demo.en", "en"), (tmp_path / "demo.es", "es")]
    assert main(["render", str(board), "-o", str(out), "--locale", "es"]) == 0
    assert calls[-1] == (out, "es")
    assert main(["render", str(board), "--locale", "fr"]) == 2
    assert "fr" in capsys.readouterr().err


def test_check_locale_flag_limits_locales(capsys: pytest.CaptureFixture[str]) -> None:
    board = I18N_DEFECTS / "key-missing-locale.yaml"
    assert [f.locale for f in check_file(board, locale="en")] == []
    assert [f.locale for f in check_file(board, locale="es")] == ["es"]


@pytest.mark.parametrize("path", _defects(), ids=lambda p: p.name)
def test_browser_check_gives_the_same_finding_per_locale(path: Path) -> None:
    """`check` (every locale, one page) finds exactly the seeded defect, measured findings
    included."""
    from reelspec import render

    assert [(f.code, f.pointer, f.locale) for f in render.check(path).findings] == [_expected(path)]

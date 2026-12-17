"""Typed vars: header entries, precedence, number formats, list vars and the var defect boards.

Gate: `var_defect_recall >= 1.0`: each board in `examples/defects/vars/` yields exactly its
expected code and pointer (first line `# expect: CODE POINTER`).
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from reelspec.checks.static import check_file
from reelspec.cli import _variables, build_parser, main
from reelspec.model import validate
from reelspec.resolve import resolve
from reelspec.vars import format_number

ROOT = Path(__file__).resolve().parents[1]
VAR_DEFECTS = ROOT / "examples" / "defects" / "vars"


def _expected(path: Path) -> tuple[str, str]:
    match = re.match(r"# expect: (\S+) (\S*)", path.read_text())
    assert match, f"{path.name} lacks an '# expect: CODE POINTER' first line"
    return match.group(1), match.group(2)


def _defects() -> list[Path]:
    return sorted(VAR_DEFECTS.glob("*.yaml"))


def var_defect_recall() -> float:
    """Share of var defect boards whose findings are exactly their expected one."""
    hits = [[(f.code, f.pointer) for f in check_file(p)] == [_expected(p)] for p in _defects()]
    return sum(hits) / len(hits)


@pytest.mark.parametrize("path", _defects(), ids=lambda p: p.name)
def test_var_defects_yield_exact_code_and_pointer(path: Path) -> None:
    assert [(f.code, f.pointer) for f in check_file(path)] == [_expected(path)]


def test_var_defect_recall_is_one() -> None:
    assert {_expected(p)[0] for p in _defects()} >= {"E-VAR", "E-VAR-TYPE", "E-VAR-RESOLVE"}
    recall = var_defect_recall()
    print(f"var_defect_recall={recall} over {len(_defects())} boards")
    assert recall >= 1.0


def _board(text: str, **header: Any) -> dict[str, Any]:
    return {"version": 1, "title": "t", "scenes": [{"title": {"text": text}}], **header}


def _text(raw: dict[str, Any], tmp_path: Path, variables: dict[str, Any] | None = None) -> Any:
    res = resolve(raw, tmp_path, variables)
    assert res.ok, res.findings
    return res.board["scenes"][0]["title"]["text"]


def test_var_precedence_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """--var, then --vars (merged by the CLI below --var), env, header value, from, fallback."""
    header = {"v": {"value": "header", "fallback": "fallback"}}
    raw = _board("{{v}}", vars=header)
    assert _text(raw, tmp_path) == "header"
    monkeypatch.setenv("REELSPEC_VAR_V", "env")
    assert _text(raw, tmp_path) == "env"
    assert _text(raw, tmp_path, {"v": "cli"}) == "cli"
    monkeypatch.delenv("REELSPEC_VAR_V")
    # header `value` beats `from`; a failing `from` falls back
    both = _board("{{v}}", vars={"v": {"value": "value", "from": "nope:x", "fallback": "fb"}})
    assert _text(both, tmp_path) == "value"
    failed = _board("{{v}}", vars={"v": {"from": "nope:x", "fallback": "fb"}})
    assert _text(failed, tmp_path) == "fb"
    # env names: upper case, `-` and `.` as `_`
    monkeypatch.setenv("REELSPEC_VAR_MY_NAME", "dash")
    assert _text(_board("{{my-name}}"), tmp_path) == "dash"


def test_cli_vars_file_ranks_below_var(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    board = tmp_path / "b.yaml"
    board.write_text(
        "version: 1\ntitle: t\nvars: {a: {value: h, type: text}, n: {value: 1, type: number}}\n"
        "scenes:\n  - title: {text: '{{a}} {{b}} {{n}}'}\n"
    )
    (tmp_path / "v.json").write_text(json.dumps({"a": "file", "b": "file", "n": "x"}))
    code = main(
        ["check", str(board), "--vars", str(tmp_path / "v.json"), "--var", "a=cli", "--json"]
    )
    findings = [(f["code"], f["pointer"]) for f in json.loads(capsys.readouterr().out)["findings"]]
    assert code == 1  # n=x is not a number
    assert ("E-VAR-TYPE", "/vars/n") in findings
    assert not any(c == "E-VAR" for c, _ in findings)
    args = build_parser().parse_args(
        ["check", str(board), "--vars", str(tmp_path / "v.json"), "--var", "a=cli"]
    )
    assert _variables(args) == {"a": "cli", "b": "file", "n": "x"}
    (tmp_path / "bad.yaml").write_text("- not a mapping\n")
    with pytest.raises(SystemExit) as exc:
        main(["check", str(board), "--vars", str(tmp_path / "bad.yaml")])
    assert exc.value.code == 2


@pytest.mark.parametrize(
    ("value", "fmt", "text"),
    [
        (950, "compact", "950"),
        (1234, "compact", "1.2k"),
        (12_000, "compact", "12k"),
        (999_999, "compact", "1M"),
        (3_450_000, "compact", "3.5M"),
        (2_000_000_000, "compact", "2B"),
        (1234567, "grouped", "1,234,567"),
        (1234.5, "grouped", "1,234.5"),
        (0.42, "percent", "42%"),
        (0.4237, "percent", "42.4%"),
        (3.14159, "fixed:2", "3.14"),
        (7, "fixed:0", "7"),
        (-1500, "compact", "-1.5k"),
    ],
)
def test_number_formats(value: float, fmt: str, text: str) -> None:
    assert format_number(value, fmt) == text


def test_number_format_in_board(tmp_path: Path) -> None:
    raw = _board(
        "{{stars}} stars", vars={"stars": {"value": "1234", "type": "number", "format": "compact"}}
    )
    assert _text(raw, tmp_path) == "1.2k stars"
    plain = _board("{{n}}", vars={"n": {"value": "42", "type": "number"}})
    assert _text(plain, tmp_path) == "42"
    plain["scenes"] = [{"numbers": {"items": [{"label": "n", "value": "{{n}}"}]}}]
    res = resolve(plain, tmp_path)
    assert res.ok, res.findings
    assert res.board["scenes"][0]["numbers"]["items"][0]["value"] == 42


def test_list_var_fills_items(tmp_path: Path) -> None:
    raw = {
        "version": 1,
        "title": "t",
        "vars": {"features": {"value": ["Fast", "Offline", "Free"], "type": "list"}},
        "scenes": [{"canvas": {"elements": [{"id": "k", "type": "kbd", "keys": "{{features}}"}]}}],
    }
    res = resolve(raw, tmp_path)
    assert res.ok, res.findings
    assert res.board["scenes"][0]["canvas"]["elements"][0]["keys"] == ["Fast", "Offline", "Free"]
    # from --var, a list is comma separated
    res = resolve(raw, tmp_path, {"features": "A, B"})
    assert res.ok, res.findings
    assert res.board["scenes"][0]["canvas"]["elements"][0]["keys"] == ["A", "B"]


def test_typed_header_validates_and_reserves_t_and_row_prefixes() -> None:
    ok = _board("x", vars={"a": "plain", "n": {"value": 1, "type": "number", "format": "grouped"}})
    assert validate(ok) == []
    for name in ("t.key", "row.col"):
        assert [f.code for f in validate(_board("x", vars={name: "v"}))] == ["E-SCHEMA"]
    for name in ("t", "row", "a.b", "tx.y"):  # v0.1 accepted these
        assert validate(_board("x", vars={name: "v"})) == []
    assert [f.code for f in validate(_board("x", vars={"a": {"type": "size"}}))] == ["E-SCHEMA"]


def test_reserved_placeholders_resolve_from_values(tmp_path: Path) -> None:
    """`{{row.col}}` and `{{t.key}}` are looked up like any name (batch and i18n supply them)."""
    raw = _board("{{row.slug}} / {{t.headline}}")
    assert _text(raw, tmp_path, {"row.slug": "a", "t.headline": "Hola"}) == "a / Hola"


def test_v01_dotted_var_still_validates_and_renders(tmp_path: Path) -> None:
    raw = _board("{{a.b}}", vars={"a.b": "x"})
    assert validate(raw) == []
    assert _text(raw, tmp_path) == "x"


def test_huge_integer_var_is_a_type_finding(tmp_path: Path) -> None:
    raw = _board("{{n}}", vars={"n": {"value": 1, "type": "number"}})
    res = resolve(raw, tmp_path, {"n": "9" * 400})
    assert [(f.code, f.pointer) for f in res.findings] == [("E-VAR-TYPE", "/vars/n")]

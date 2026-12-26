"""The `data` header and `{{= sums}}` (sums.py, vars.py)."""

from pathlib import Path
from typing import Any

import pytest

from reelspec.resolve import resolve
from reelspec.sums import SUM, SumError, columns, work_out
from reelspec.vars import format_number

PRICES = "hour,eur per kWh\n0,0.25\n1,0.2\n2,0.4\n"
VALUES = {"p": [0.25, 0.2, 0.4], "h": [0, 1, 2], "name": ["a", "b"], "n": "3", "a.b": [7]}


def _resolve(tmp_path: Path, texts: list[Any], **header: Any) -> tuple[list[Any], list[Any]]:
    (tmp_path / "prices.csv").write_text(PRICES, encoding="utf-8")
    elements = [
        {"id": f"e{i}", "type": "text", "at": [10, 10 + 40 * i, 700, 40], "text": t}
        for i, t in enumerate(texts)
    ]
    raw = {"version": 1, "title": "t", "data": "prices.csv", **header}
    res = resolve(raw | {"scenes": [{"canvas": {"elements": elements}}]}, tmp_path)
    found = res.board["scenes"][0]["canvas"]["elements"]
    return [e["text"] for e in found], [(f.code, f.message) for f in res.findings]


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("max(p) / min(p)", 2),
        ("0.1 + 0.2", 0.3),
        ("h[argmin(p)] + 1", 2),
        ("name[argmax(p) - 1]", "b"),
        ("n * 2", 6),
        ("a.b[0]", 7),
        ("max(p[0], p[1])", 0.25),
        ("-round(2.5) + abs(-1)", -2),
        ("p", [0.25, 0.2, 0.4]),
        ("mean(h) + count(name) + sum(h)", 6),
    ],
)
def test_a_sum(text: str, value: Any) -> None:
    assert work_out(text, VALUES) == value


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("q", "nothing is called 'q'"),
        ("p[3]", "places 0 to 2"),
        ("p[-1]", "places 0 to 2"),
        ("p + 1", "a list"),
        ("name[0] * 2", "needs a number"),
        ("1 / 0", "division by zero"),
        ("1e300 * 1e300", "no finite value"),
        ("round(1e300) * round(1e300)", "no finite value"),
        ("9 ** 9", "use +"),
        ("().__class__", "nothing is called"),
        ("open('x')", "use +"),
        ("(" * 150, "use +"),
        ("1+" * 120 + "1", "longer than"),
    ],
)
def test_a_wrong_sum_says_why(text: str, said: str) -> None:
    with pytest.raises(SumError) as error:
        work_out(text, VALUES)
    assert said in str(error.value)


def test_columns_of_the_files_people_have() -> None:
    assert columns(PRICES, ".csv") == {"hour": [0, 1, 2], "eur_per_kWh": [0.25, 0.2, 0.4]}
    assert columns("día;precio\n1;0,25\nab;1\n", ".csv") == {"día": [1, "ab"], "precio": [0.25, 1]}
    assert columns('[{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]', ".json") == {
        "a": [1, 2],
        "b": ["x", "y"],
    }
    assert columns("2024\n007x\n", ".csv") == {"_2024": ["007x"]}
    for wrong in ("a,b\n1\n", "a\n", "", "a b,a_b\n1,2\n"):
        with pytest.raises(ValueError):
            columns(wrong, ".csv")
    with pytest.raises(ValueError):
        columns('{"a": 1}', ".json")


def test_texts_follow_the_file_in_the_board_s_language(tmp_path: Path) -> None:
    texts, found = _resolve(
        tmp_path,
        [
            "De {{= hour[argmin(eur_per_kWh)] }} a {{= hour[1] + 1}}:"
            " {{= min(eur_per_kWh)|fixed:3}} €",
            "{{= eur_per_kWh[0]}}",
            "{{= 1 - eur_per_kWh[0] / eur_per_kWh[2] | percent:0}} menos",
            "{{total}}",
        ],
        defaults={"numbers": "es"},
        vars={"total": {"value": 12345.5, "type": "number", "format": "grouped"}},
    )
    assert texts == ["De 1 a 2: 0,200 €", "0,25", "38\u00a0% menos", "12.345,5"]
    assert not found


def test_a_chart_takes_columns_and_its_labels_are_text(tmp_path: Path) -> None:
    (tmp_path / "prices.csv").write_text(PRICES, encoding="utf-8")
    chart = {
        "id": "c",
        "type": "chart",
        "at": [0, 0, "{{= 100 * hour[2]}}", 200],
        "data": "{{now.eur_per_kWh}}",
        "labels": "{{= now.hour}}",
    }
    raw = {
        "version": 1,
        "title": "t",
        "data": {"now": "prices.csv", "hour": [1, 2, 4]},
        "scenes": [{"canvas": {"elements": [chart]}}],
    }
    res = resolve(raw, tmp_path)
    assert res.ok, res.findings
    got = res.board["scenes"][0]["canvas"]["elements"][0]
    assert (got["data"], got["labels"]) == ([0.25, 0.2, 0.4], ["0", "1", "2"])
    assert got["at"] == [0, 0, 400, 200]


def test_every_wrong_sum_is_an_e_var_with_its_reason(tmp_path: Path) -> None:
    _, found = _resolve(
        tmp_path,
        ["{{= price}} x", "a {{= hour}}", "{{= hour[0] | fixd:2}}", "{{= bad + 1}}"],
        vars={"bad": {"from": "json:none.json"}},
    )
    assert [code for code, _ in found] == ["E-VAR-RESOLVE", "E-VAR", "E-VAR", "E-VAR"]
    said = " ".join(message for _, message in found)
    assert "'price'" in said and "whole value" in said and "'fixd:2'" in said


@pytest.mark.parametrize("name", ["none.csv", "../prices.csv"])
def test_a_data_file_that_cannot_be_read_is_told_once(tmp_path: Path, name: str) -> None:
    _, found = _resolve(tmp_path, ["{{= max(x)}}!", "{{= min(x)}}!"], data=name)
    assert [code for code, _ in found] == ["E-VAR-RESOLVE"]


@pytest.mark.parametrize(
    ("fmt", "locale", "text"),
    [
        ("grouped", "es", "1.234,5"),
        ("grouped", "fr-FR", "1\u202f234,5"),
        ("fixed:2", "en-US", "1234.50"),
        ("compact", "de", "1,2k"),
        ("percent", "en", "123450%"),
        ("percent:1", "it", "123450,0%"),
    ],
)
def test_formats_by_language(fmt: str, locale: str, text: str) -> None:
    assert format_number(1234.5, fmt, locale) == text


def test_a_sum_inside_a_style_s_block_is_told(tmp_path: Path) -> None:
    style = tmp_path / "reelspec" / "kits" / "mine"
    style.mkdir(parents=True)
    (style / "kit.yaml").write_text(
        "blocks:\n  price:\n    use: A price.\n    elements:\n"
        '      - {id: t, type: text, at: [80, 80], text: "{{= max(p)}}"}\n',
        encoding="utf-8",
    )
    raw = {"version": 1, "title": "t", "kit": "mine", "data": {"p": [1]}}
    res = resolve(raw | {"scenes": [{"price": {}}]}, tmp_path)
    assert [(f.code, "make it a param" in f.message) for f in res.findings] == [("E-VAR", True)]


def test_charts_write_numbers_in_the_board_s_language(tmp_path: Path) -> None:
    def chart(**fields: Any) -> dict[str, Any]:
        return {"type": "chart", "at": [0, 0, 400, 200], **fields}

    curve = chart(data={"series": [{"fn": "x"}]}, domain=[0, 1])
    charts = [chart(data=[1]), chart(data=[1], format="en-US"), curve]
    raw = {"version": 1, "title": "t", "defaults": {"numbers": "es"}}
    res = resolve(raw | {"scenes": [{"canvas": {"elements": charts}}]}, tmp_path)
    got = [e.get("format") for e in res.board["scenes"][0]["canvas"]["elements"]]
    assert (got, res.findings) == (["es", "en-US", None], [])


@pytest.mark.parametrize(
    "text",
    ["{{= max(hour) | fixed:2 | percent}}", "{{= max({hour}) }}", "a {{= max(hour) }", "{{= }}"],
)
def test_a_malformed_sum_is_told(tmp_path: Path, text: str) -> None:
    _, found = _resolve(tmp_path, [text])
    assert [code for code, _ in found] == ["E-VAR"]


def test_a_text_may_start_and_end_with_a_sum(tmp_path: Path) -> None:
    ends = [
        "{{= min(hour)}} - {{= max(hour)}}",
        "{{= min(hour) | fixed:1}}{{= max(hour) | fixed:1}}",
    ]
    assert _resolve(tmp_path, ends) == (["0 - 2", "0.02.0"], [])


@pytest.mark.parametrize(
    "var", ["{{= max(hour)}}", {"value": "{{= 1"}, {"from": "env:NONE", "fallback": "{{= 1}}"}]
)
def test_a_var_holds_no_sum(tmp_path: Path, var: Any) -> None:
    _, found = _resolve(tmp_path, ["{{low}} €", "{{= low * 2}}"], vars={"low": var})
    assert [(code, "in the scene" in said) for code, said in found] == [("E-VAR", True)]


def test_a_sum_given_to_a_block_is_in_the_board_s_language(tmp_path: Path) -> None:
    style = tmp_path / "reelspec" / "kits" / "mine"
    style.mkdir(parents=True)
    (style / "kit.yaml").write_text(
        "blocks:\n  price:\n    params: {t: {required: true}}\n    elements:\n"
        '      - {id: t, type: text, at: [80, 80], text: "{{t}} €"}\n',
        encoding="utf-8",
    )
    raw = {"version": 1, "title": "t", "kit": "mine", "data": {"p": [0.4]}}
    raw |= {"defaults": {"numbers": "es"}, "scenes": [{"price": {"t": "{{= p[0]}}"}}]}
    assert "0,4 €" in str(resolve(raw, tmp_path).board["scenes"])


def test_one_column_as_numbers_and_as_text(tmp_path: Path) -> None:
    (tmp_path / "p.csv").write_text("hour,price\n0,0.25\n1,0.5\n", encoding="utf-8")
    pair = [("{{price}}", "{{hour}}"), ("{{hour}}", "{{= price}}"), ("{{= price}}", "{{price}}")]
    charts = [{"type": "chart", "data": d, "labels": n, "size": [300, 200]} for d, n in pair]
    placed = [c | {"at": [10, 10 + 220 * i, 300, 200]} for i, c in enumerate(charts)]
    for chart in placed:
        del chart["size"]
    raw = {
        "version": 1,
        "title": "t",
        "data": "p.csv",
        "scenes": [{"canvas": {"elements": placed}}],
    }
    res = resolve(raw, tmp_path)
    assert res.findings == []
    found = res.board["scenes"][0]["canvas"]["elements"]
    assert [c["data"] for c in found] == [[0.25, 0.5], [0, 1], [0.25, 0.5]]
    assert [c["labels"] for c in found] == [["0", "1"], ["0.25", "0.5"], ["0.25", "0.5"]]


def test_a_cell_that_is_no_figure_is_told(tmp_path: Path) -> None:
    (tmp_path / "p.json").write_text('{"v": [null, true, {"a": 1}, 1e308]}', encoding="utf-8")
    texts = ["is {{= v[0]}}", "{{= v[1] | fixed:1}}", "is {{= v[2]}}", "{{= v[3] | percent:1}}"]
    _, found = _resolve(tmp_path, texts, data="p.json")
    assert [code for code, _ in found] == ["E-VAR"] * 4
    assert "an empty cell" in found[0][1]


def test_a_list_holds_no_sum(tmp_path: Path) -> None:
    listed = {"type": "list", "value": ["now {{= 1}}", "b"]}
    _, found = _resolve(tmp_path, ["{{= l[0]}}"], vars={"l": listed})
    assert [code for code, _ in found] == ["E-VAR"]
    _, found = _resolve(tmp_path, ["{{= l[0]}}"], data={"l": ["now {{= 1}}"]})
    assert [code for code, _ in found] == ["E-VAR"]


def test_an_unclosed_sum_is_told_at_once() -> None:
    assert SUM.fullmatch("{{=" + " " * 50_000) is None
    assert SUM.search("{{=" * 8_000) is None


def test_a_closed_sum_that_is_too_long_is_told_so(tmp_path: Path) -> None:
    _, found = _resolve(tmp_path, ["{{= " + "1 + " * 400 + "1}}"])
    assert [("too long" in message) for _, message in found] == [True]


def test_a_sum_in_a_column_nobody_uses_is_no_error(tmp_path: Path) -> None:
    data = {"n": [1], "note": ["{{= 1}}"]}
    assert _resolve(tmp_path, ["{{= n[0]}}"], data=data) == (["1"], [])

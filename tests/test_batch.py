"""`reelspec batch`: rows from CSV/JSON/JSONL/YAML, templated output names, one session.

Gate: `batch_rows_wrong_output == 0`: every good row writes exactly its own output, with the
frames a plain `render` of the board with that row's vars gives, and the bad row writes none.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from reelspec import batch, render
from reelspec.cli import main

BOARD: dict[str, Any] = {
    "version": 1,
    "title": "t",
    "vars": {"stars": {"type": "number", "format": "compact"}},
    "scenes": [{"title": {"text": "{{name}}", "sub": "{{stars}} stars"}, "dur": 0.4}],
}
ROWS = [
    {"slug": "a", "name": "Alpha", "stars": "1200"},
    {"slug": "b", "name": "Beta", "stars": "many"},  # bad: not a number -> E-VAR-TYPE
    {"slug": "c", "name": "Gamma", "stars": "35"},
    {"slug": "d", "name": "Delta", "stars": "2500000"},
]

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _board(tmp_path: Path) -> Path:
    path = tmp_path / "board.json"
    path.write_text(json.dumps(BOARD))
    return path


def _csv(tmp_path: Path, rows: list[dict[str, str]]) -> Path:
    path = tmp_path / "rows.csv"
    lines = [",".join(rows[0]), *(",".join(r.values()) for r in rows)]
    path.write_text("\n".join(lines) + "\n")
    return path


def batch_rows_wrong_output(
    results: list[batch.RowResult], rows: list[dict[str, str]], tmp_path: Path, board: Path
) -> int:
    """Rows whose output is missing, extra or not the frames of a plain render with that row."""
    wrong = 0
    for res, row in zip(results, rows, strict=True):
        expected = tmp_path / "out" / row["slug"]
        if not res.ok:
            wrong += expected.with_suffix(".gif").exists()
            continue
        single = render.render(board, tmp_path / "single", ("gif",), variables=row)
        ok = res.outputs == {"gif": expected.with_suffix(".gif")}
        wrong += not (ok and res.frame_hashes == single.frame_hashes and res.out == str(expected))
    return wrong


@needs_ffmpeg
def test_batch_fixture_rows(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    board, rows = _board(tmp_path), _csv(tmp_path, ROWS)
    out = str(tmp_path / "out" / "{{row.slug}}")
    code = main(["batch", str(board), "--rows", str(rows), "-o", out, "--format", "gif", "--json"])
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert code == 1
    assert [line["row"] for line in lines] == [1, 2, 3, 4]
    assert [line["ok"] for line in lines] == [True, False, True, True]
    assert lines[1]["out"] == str(tmp_path / "out" / "b")
    assert [f["code"] for f in lines[1]["findings"]] == ["E-VAR-TYPE"]
    assert lines[1]["findings"][0]["pointer"] == "/vars/stars"
    written = sorted(p.name for p in (tmp_path / "out").iterdir())
    assert written == ["a.gif", "c.gif", "d.gif"]

    results = batch.batch(board, batch.load_rows(rows), out, formats=("gif",))
    wrong = batch_rows_wrong_output(results, ROWS, tmp_path, board)
    print(f"batch_rows_wrong_output={wrong}")
    assert wrong == 0


def test_batch_duplicate_names_fail_before_render(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_render(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("nothing may render when names collide")

    monkeypatch.setattr(render, "render", no_render)
    board = _board(tmp_path)
    rows = _csv(tmp_path, [{**r, "slug": "same" if r["slug"] in "ac" else r["slug"]} for r in ROWS])
    code = main(["batch", str(board), "--rows", str(rows), "-o", str(tmp_path / "{{row.slug}}")])
    assert code == 1
    assert "E-BATCH-DUP" in capsys.readouterr().err
    with pytest.raises(batch.BatchError) as err:
        batch.output_names(str(tmp_path / "x"), batch.load_rows(rows))
    assert [f.code for f in err.value.findings] == ["E-BATCH-NAME"]
    with pytest.raises(batch.BatchError) as err:
        batch.output_names("out/{{row.nope}}", batch.load_rows(rows))
    assert [f.code for f in err.value.findings] == ["E-BATCH-NAME"] * 4
    with pytest.raises(batch.BatchError) as err:
        batch.output_names("out/{{row.slug}}", [{"slug": "../up"}])
    assert [f.code for f in err.value.findings] == ["E-BATCH-NAME"]
    assert not list(tmp_path.glob("*.gif"))


def test_all_row_formats_load(tmp_path: Path) -> None:
    rows = [{"slug": "a", "n": 1}, {"slug": "b", "n": 2}]
    files = {
        "rows.csv": "slug,n\na,1\nb,2\n",
        "rows.json": json.dumps(rows),
        "rows.jsonl": "\n".join(json.dumps(r) for r in rows) + "\n\n",
        "rows.yaml": yaml.safe_dump(rows),
        "rows.yml": yaml.safe_dump(rows),
    }
    as_text = [{"slug": "a", "n": "1"}, {"slug": "b", "n": "2"}]  # CSV cells stay strings
    for name, text in files.items():
        (tmp_path / name).write_text(text)
        loaded = batch.load_rows(tmp_path / name)
        expect = as_text if name.endswith("csv") else rows
        assert loaded == expect, name
    names = batch.output_names("out/{{row.slug}}-{{n}}", batch.load_rows(tmp_path / "rows.csv"))
    assert names == [Path("out/a-1"), Path("out/b-2")]
    for bad, text in {"bad.json": '{"a": 1}', "bad.txt": "x", "bad.yaml": "- 1\n- 2\n"}.items():
        (tmp_path / bad).write_text(text)
        with pytest.raises(batch.BatchError):
            batch.load_rows(tmp_path / bad)


def test_csv_bom_quoted_newline_and_ragged_rows(tmp_path: Path) -> None:
    path = tmp_path / "rows.csv"
    path.write_bytes('\ufeffslug,name\na,"two\nlines"\n'.encode())
    assert batch.load_rows(path) == [{"slug": "a", "name": "two\nlines"}]
    for text in ("slug,name\na,b,extra\n", "slug,name\na\n"):
        path.write_text(text)
        with pytest.raises(batch.BatchError):
            batch.load_rows(path)


def test_fill_none_is_missing_and_locale_is_kept() -> None:
    with pytest.raises(batch.BatchError) as err:
        batch.output_names("out/{{row.slug}}", [{"slug": None}])
    assert [f.code for f in err.value.findings] == ["E-BATCH-NAME"]
    names = batch.output_names("out/{{locale}}/{{row.slug}}", [{"slug": "a"}, {"slug": "b"}])
    assert names == [Path("out/{{locale}}/a"), Path("out/{{locale}}/b")]


def test_render_row_value_error_fails_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def bad_mkdir(*args: Any, **kwargs: Any) -> None:
        raise ValueError("embedded null byte")

    monkeypatch.setattr(Path, "mkdir", bad_mkdir)
    findings, out = batch._render_row(tmp_path / "b.json", tmp_path / "x" / "y", {}, None)  # type: ignore[arg-type]
    assert out is None
    assert [f.code for f in findings] == ["E-RUNTIME"]


@needs_ffmpeg
def test_batch_locale_all_fills_locale_slot(tmp_path: Path) -> None:
    """`--locale all` renders every row in every locale; `{{locale}}` in `-o` names each."""
    (tmp_path / "i18n").mkdir()
    for loc, hello in (("en", "Hello"), ("es", "Hola")):
        (tmp_path / "i18n" / f"{loc}.yaml").write_text(f"hello: {hello}\n")
    board = tmp_path / "board.json"
    board.write_text(
        json.dumps(
            {
                "version": 1,
                "title": "t",
                "locales": ["en", "es"],
                "scenes": [{"title": {"text": "{{t.hello}} {{name}}"}, "dur": 0.4}],
            }
        )
    )
    rows = [{"slug": "a", "name": "Alpha"}, {"slug": "b", "name": "Beta"}]
    out = str(tmp_path / "out" / "{{locale}}" / "{{row.slug}}")
    results = batch.batch(board, rows, out, formats=("gif",), locale="all")
    assert [r.ok for r in results] == [True, True]
    for res, row in zip(results, rows, strict=True):
        expected = {
            f"{loc}.gif": tmp_path / "out" / loc / f"{row['slug']}.gif" for loc in ("en", "es")
        }
        assert res.outputs == expected
        assert all(p.exists() for p in expected.values())
    one = batch.batch(board, rows[:1], out, formats=("gif",), locale="es")[0]
    assert one.outputs == {"gif": tmp_path / "out" / "es" / "a.gif"}

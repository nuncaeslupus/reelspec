"""CI and the fast gate: font cache, preflight test selection and the CI-time gate."""

import importlib.util
import json
import os
import subprocess
import tomllib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_ci_caches_the_font_dir_keyed_on_the_lock() -> None:
    steps = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())["jobs"]
    steps = steps["check"]["steps"]
    cache = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache@")]
    assert len(cache) == 1
    sha = cache[0]["uses"].split("@", 1)[1]
    assert len(sha) == 40 and all(c in "0123456789abcdef" for c in sha)
    assert cache[0]["with"]["path"] == "~/.cache/reelspec/fonts"
    assert "hashFiles('**/reelspec.fonts.lock')" in cache[0]["with"]["key"]
    names = [s.get("name") or s.get("uses") for s in steps]
    assert names.index(cache[0].get("name") or cache[0]["uses"]) < names.index("Tests")


def _preflight(changed: list[str]) -> list[str]:
    """The pytest paths `scripts/preflight.sh --dry-run` selects for a change list."""
    env = {**os.environ, "ARSENAL_CHANGED_FILES": "\n".join(changed)}
    out = subprocess.run(
        ["bash", str(ROOT / "scripts" / "preflight.sh"), "--dry-run"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    lines = [ln for ln in out.splitlines() if ln.startswith("pytest ")]
    assert len(lines) == 1, out
    return lines[0].split()[4:]


def test_preflight_changed_test_file_runs_only_that_file() -> None:
    assert _preflight(["tests/test_vars.py"]) == ["tests/test_vars.py"]


def test_preflight_runtime_file_change_selects_mapped_tests() -> None:
    selected = _preflight(["runtime/canvas.js"])
    assert "tests/test_canvas_runtime.py" in selected
    assert "tests/" not in selected


def test_preflight_empty_change_list_runs_whole_suite() -> None:
    assert _preflight([]) == ["tests/"]


def test_preflight_unmapped_source_change_runs_whole_suite() -> None:
    assert _preflight(["src/reelspec/model.py", "tests/test_vars.py"]) == ["tests/"]


def test_selection_toml_names_only_existing_tests() -> None:
    mapping = tomllib.loads((ROOT / "tests" / "selection.toml").read_text())["map"]
    missing = [t for tests in mapping.values() for t in tests if not (ROOT / t).is_file()]
    assert missing == []


def _run(minutes: float, start: str = "2026-12-17T10:00:00Z") -> dict[str, Any]:
    began = datetime.fromisoformat(start)
    done = began + timedelta(minutes=minutes)
    return {
        "jobs": [
            {"name": "check", "startedAt": start, "completedAt": done.isoformat()},
            {"name": "other", "startedAt": start, "completedAt": start},
        ]
    }


def test_ci_duration_three_runs_reports_median(capsys: pytest.CaptureFixture[str]) -> None:
    script = ROOT / "scripts" / "ci_duration.py"
    spec = importlib.util.spec_from_file_location("ci_duration", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    views = {"11": _run(12.5), "12": _run(9.0), "13": _run(14.25)}
    calls: list[list[str]] = []

    def gh(args: list[str]) -> str:
        calls.append(args)
        if args[:2] == ["run", "list"]:
            return json.dumps([{"databaseId": int(i)} for i in views])
        return json.dumps(views[args[2]])

    assert mod.main(["--workflow", "ci.yml", "--job", "check", "--last", "3"], gh=gh) == 0
    assert capsys.readouterr().out.strip() == "ci_check_job_minutes_median=12.5"
    assert calls[0][:4] == ["run", "list", "--workflow", "ci.yml"]


def test_preflight_selection_failure_aborts_gate(tmp_path: Path) -> None:
    """A broken tests/selection.toml must fail the gate, not select nothing."""
    import shutil
    import subprocess

    repo = Path(__file__).resolve().parents[1]
    work = tmp_path / "r"
    (work / "scripts").mkdir(parents=True)
    (work / "tests").mkdir()
    shutil.copy(repo / "scripts" / "preflight.sh", work / "scripts" / "preflight.sh")
    shutil.copy(repo / "pyproject.toml", work / "pyproject.toml")
    (work / "tests" / "selection.toml").write_text("not = [valid")
    (work / "src.py").write_text("x = 1\n")
    r = subprocess.run(
        ["bash", "scripts/preflight.sh", "--dry-run"],
        cwd=work,
        env={**__import__("os").environ, "ARSENAL_CHANGED_FILES": "src.py"},
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0
    assert "no tests selected" not in r.stdout

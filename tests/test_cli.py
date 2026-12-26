import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_cli_version_prints_package_version() -> None:
    expected = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    result = subprocess.run(
        [sys.executable, "-m", "reelspec", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == f"reelspec {expected}"


def test_a_part_is_described_by_the_name_find_gives_it() -> None:
    from reelspec.cli import describe_any, example_text

    for name in ("preset:youtube", "background:gradient", "bg:gradient", "block:name-tag"):
        assert describe_any(name), name
    assert "name-tag" in (example_text("name-tag") or "")
    assert describe_any("preset:nothing") is None

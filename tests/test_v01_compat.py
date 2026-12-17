"""v0.1 compatibility: committed baselines of every v0.1 example's frames and `check --json`.

Regenerate (only on purpose, from the default branch) with
`uv run python tests/test_v01_compat.py`.
"""

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINES = ROOT / "tests" / "baselines"
FRAME_HASHES = BASELINES / "v01_frame_hashes.json"
CHECK_OUTPUT = BASELINES / "v01_check.json"


def v01_examples() -> list[Path]:
    """The v0.1 examples: the README demo and every clean board."""
    return [
        ROOT / "examples" / "readme-demo.yaml",
        *sorted((ROOT / "examples/clean").glob("*.yaml")),
    ]


def _key(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def test_v01_baselines_cover_every_example() -> None:
    keys = {_key(p) for p in v01_examples()}
    hashes = json.loads(FRAME_HASHES.read_text())
    checks = json.loads(CHECK_OUTPUT.read_text())
    assert set(hashes) == keys
    assert set(checks) == keys
    assert all(hashes[k] for k in keys)
    assert all(checks[k]["ok"] for k in keys)


def v01_frame_hash_diffs() -> int:
    """Frames of the v0.1 examples whose hash differs from the baseline (a missing or extra
    frame counts as a difference)."""
    from reelspec import render

    baseline = json.loads(FRAME_HASHES.read_text())
    diffs = 0
    with tempfile.TemporaryDirectory() as tmp:
        for path in v01_examples():
            out = render.render(path, Path(tmp) / path.stem, ["mp4"])
            old, new = baseline[_key(path)], out.frame_hashes
            diffs += sum(a != b for a, b in zip(old, new, strict=False)) + abs(len(old) - len(new))
    return diffs


def test_v01_examples_frame_hashes_unchanged() -> None:
    assert v01_frame_hash_diffs() == 0


def _write_baselines() -> None:
    from reelspec import render
    from reelspec.cli import main

    hashes: dict[str, list[str]] = {}
    checks: dict[str, object] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for path in v01_examples():
            out = render.render(path, Path(tmp) / path.stem, ["mp4"])
            assert out.frame_hashes, f"{path}: {out.findings}"
            hashes[_key(path)] = out.frame_hashes
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                main(["check", str(path), "--json"])
            checks[_key(path)] = json.loads(buf.getvalue())
    BASELINES.mkdir(exist_ok=True)
    FRAME_HASHES.write_text(json.dumps(hashes, indent=1) + "\n")
    CHECK_OUTPUT.write_text(json.dumps(checks, indent=1) + "\n")


if __name__ == "__main__":
    _write_baselines()
    sys.exit(0)

"""v0.1 compatibility: committed baselines of every v0.1 example's frames and `check --json`.

Regenerate (only on purpose, from the default branch) with
`uv run python tests/test_v01_compat.py`.

Frame pixels depend on the machine (fonts, Chromium build), so CI renders the frame-hash
baseline from the base revision on its own runner with
`uv run python tests/test_v01_compat.py --frames-from <base checkout> <out.json>` and points
`REELSPEC_V01_BASELINE` at it; locally the committed baseline applies.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BASELINES = ROOT / "tests" / "baselines"
FRAME_HASHES = BASELINES / "v01_frame_hashes.json"
CHECK_OUTPUT = BASELINES / "v01_check.json"


V01_EXAMPLES = (
    "examples/readme-demo.yaml",
    "examples/clean/board-zoom.yaml",
    "examples/clean/readme-demo.yaml",
    "examples/clean/terminal-intro.yaml",
    "examples/clean/vars-blog.yaml",
)


def v01_examples(root: Path = ROOT) -> list[Path]:
    """The v0.1 examples: the README demo and the v0.1 clean boards."""
    return [root / key for key in V01_EXAMPLES]


def held_frame_hashes(path: Path) -> list[str]:
    """Frame hashes of `path` rendered by the imported reelspec with `defaults.pace: hold`
    (v0.2 timing) when it knows `pace` (v0.3 on), else as it stands. The paced copy sits
    beside the board, so its relative paths resolve, and is removed afterwards."""
    # Load elements first: base revisions between T7 and T8 had an import cycle that
    # broke `from reelspec import render` when it was the first reelspec import.
    import reelspec.elements  # noqa: F401
    from reelspec import render
    from reelspec.model import parse
    from reelspec.templates import build_schema

    paced = "pace" in build_schema()["properties"]["defaults"]["properties"]
    held = path.with_name(f".{path.stem}.hold.json")
    if paced:
        board = parse(path)
        board["defaults"] = {**board.get("defaults", {}), "pace": "hold"}
        held.write_text(json.dumps(board))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out = render.render(held if paced else path, Path(tmp) / path.stem, ["mp4"])
    finally:
        held.unlink(missing_ok=True)
    assert out.frame_hashes, f"{path}: {out.findings}"
    return out.frame_hashes


def frame_hashes(root: Path = ROOT) -> dict[str, list[str]]:
    """Frame hashes of the v0.1 examples in `root`, rendered by the imported reelspec with
    `pace: hold`, so they compare with the v0.1/v0.2 baseline."""
    return {
        key: held_frame_hashes(path)
        for key, path in zip(V01_EXAMPLES, v01_examples(root), strict=True)
    }


def test_v01_baselines_cover_every_example() -> None:
    keys = set(V01_EXAMPLES)
    hashes = json.loads(FRAME_HASHES.read_text())
    checks = json.loads(CHECK_OUTPUT.read_text())
    assert set(hashes) == keys
    assert set(checks) == keys
    assert all(hashes[k] for k in keys)
    assert all(checks[k]["ok"] for k in keys)


def v01_frame_hash_diffs() -> int:
    """Frames of the v0.1 examples whose hash differs from the baseline (a missing or extra
    frame counts as a difference)."""
    baseline = json.loads(Path(os.environ.get("REELSPEC_V01_BASELINE", FRAME_HASHES)).read_text())
    diffs = 0
    for key, new in frame_hashes().items():
        old = baseline[key]
        diffs += sum(a != b for a, b in zip(old, new, strict=False)) + abs(len(old) - len(new))
    return diffs


def test_v01_examples_frame_hashes_unchanged() -> None:
    assert v01_frame_hash_diffs() == 0


def _check_json(path: Path) -> object:
    from reelspec.cli import main

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main(["check", str(path), "--json"])
    return json.loads(buf.getvalue())


def test_v01_check_output_unchanged() -> None:
    baseline = json.loads(CHECK_OUTPUT.read_text())
    for key, path in zip(V01_EXAMPLES, v01_examples(), strict=True):
        assert _check_json(path) == baseline[key], key


def same_browser() -> None:
    """Start Chromium without partial raster whatever the imported reelspec asks for. A base
    revision older than `runtime.BROWSER_ARGS` drew some pixels a level or so apart depending
    on the frames before, so its hashes would compare the browser's history, not the look."""
    from playwright.sync_api import BrowserType

    launch = BrowserType.launch

    def without(self: BrowserType, **kw: Any) -> Any:
        return launch(self, **{**kw, "args": ["--disable-partial-raster"]})

    BrowserType.launch = without  # type: ignore[method-assign]


def _write_frames_from(root: Path, out: Path) -> None:
    """Write the frame hashes that the reelspec code of checkout `root` renders."""
    sys.path.insert(0, str(root / "src"))
    import reelspec

    same_browser()
    assert Path(reelspec.__file__).resolve().is_relative_to(root.resolve()), reelspec.__file__
    out.write_text(json.dumps(frame_hashes(root), indent=1) + "\n")


def _write_baselines() -> None:
    hashes = frame_hashes()
    checks = {
        key: _check_json(path) for key, path in zip(V01_EXAMPLES, v01_examples(), strict=True)
    }
    BASELINES.mkdir(exist_ok=True)
    FRAME_HASHES.write_text(json.dumps(hashes, indent=1) + "\n")
    CHECK_OUTPUT.write_text(json.dumps(checks, indent=1) + "\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--frames-from"]:
        _write_frames_from(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        _write_baselines()
    sys.exit(0)

"""Summarise and re-verify a recorded agent eval (plan T12).

Trials are run by an orchestrating agent: one fresh agent per prompt in
`<dir>/prompts.yaml`, given only `skills/reelspec/SKILL.md` and the steps in
`<dir>/trial-instructions.md`, with the model named in prompts.yaml. Each writes
`<dir>/boards/trial-<id>.yaml`; the orchestrator records tries in `results.json`.

This script re-runs `reelspec check` on every recorded board and prints the
summary, so the record can be audited without rerunning the agents:

    uv run python evals/run_eval.py evals/v0.1
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def recheck(board: Path) -> int:
    cmd = [sys.executable, "-m", "reelspec", "check", str(board), "--json"]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False).returncode


def summary(eval_dir: Path) -> dict[str, object]:
    results = json.loads((eval_dir / "results.json").read_text())
    trials = results["trials"]
    passed = [t for t in trials if t["passed"] and t["tries"] <= 2]
    rechecked = {t["id"]: recheck(ROOT / t["board"]) for t in trials}
    return {
        "model": results["model"],
        "trials": len(trials),
        "passed_within_2_tries": len(passed),
        "recheck_exit_codes": rechecked,
    }


if __name__ == "__main__":
    print(json.dumps(summary(Path(sys.argv[1])), indent=1))

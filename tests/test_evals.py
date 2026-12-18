import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "evals" / "v0.1"


def test_eval_results_meet_threshold() -> None:
    results = json.loads((EVAL / "results.json").read_text())
    trials = results["trials"]
    assert len(trials) == 5
    assert results["model"]
    for t in trials:
        assert t["prompt"] and t["board"] and t["tries"] in (1, 2)
        assert len(t["exit_codes"]) == t["tries"]
        assert t["passed"] == (t["exit_codes"][-1] == 0)
    assert sum(t["passed"] for t in trials) >= 4


def test_eval_passed_boards_still_pass_check() -> None:
    results = json.loads((EVAL / "results.json").read_text())
    for t in results["trials"]:
        if t["passed"]:
            cmd = [sys.executable, "-m", "reelspec", "check", t["board"], "--json"]
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
            assert proc.returncode == 0, (t["id"], proc.stdout, proc.stderr)


EVAL_V02 = ROOT / "evals" / "v0.2"


def test_eval_v02_results_meet_threshold() -> None:
    results = json.loads((EVAL_V02 / "results.json").read_text())
    v01 = json.loads((EVAL / "results.json").read_text())
    trials = results["trials"]
    assert len(trials) == 5
    assert results["model"] == v01["model"]  # same model id as v0.1
    for t in trials:
        assert t["prompt"] and t["board"] and t["tries"] in (1, 2)
        assert len(t["exit_codes"]) == t["tries"]
        assert t["passed"] == (t["exit_codes"][-1] == 0)
        cmd = [sys.executable, "-m", "reelspec", "check", t["board"], "--json"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
        assert (proc.returncode == 0) == t["passed"], (t["id"], proc.stdout)
    assert sum(t["passed"] for t in trials) >= 4


EVAL_V03 = ROOT / "evals" / "v0.3"


def test_eval_v03_results_meet_threshold() -> None:
    results = json.loads((EVAL_V03 / "results.json").read_text())
    trials = results["trials"]
    assert len(trials) == 5
    assert results["model"] == "claude-sonnet-5-5"
    for t in trials:
        assert t["prompt"] and t["board"] and t["tries"] in (1, 2)
        assert len(t["exit_codes"]) == t["tries"]
        assert t["passed"] == (t["exit_codes"][-1] == 0)
        extra = t.get("check_args", [])
        cmd = [sys.executable, "-m", "reelspec", "check", t["board"], *extra, "--json"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
        assert (proc.returncode == 0) == t["passed"], (t["id"], proc.stdout)
    assert sum(t["passed"] for t in trials) >= 4


EVAL_V04 = ROOT / "evals" / "v0.4"


def test_eval_v04_results_meet_threshold() -> None:
    results = json.loads((EVAL_V04 / "results.json").read_text())
    trials = results["trials"]
    assert len(trials) == 5
    assert results["model"] == "claude-sonnet-5-5"
    for t in trials:
        assert t["prompt"] and t["board"] and t["tries"] in (1, 2)
        assert len(t["exit_codes"]) == t["tries"]
        assert t["passed"] == (t["exit_codes"][-1] == 0)
        extra = t.get("check_args", [])
        cmd = [sys.executable, "-m", "reelspec", "check", t["board"], *extra, "--json"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
        assert proc.returncode == 0, (t["id"], proc.stdout)
    assert sum(t["passed"] for t in trials) >= 4

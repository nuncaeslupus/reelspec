import json
import subprocess
import sys
from pathlib import Path
from typing import Any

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


def _as_recorded(t: dict[str, Any], proc: subprocess.CompletedProcess[bytes]) -> None:
    """The trial's board checks as it did in its round, but for the errors `found_later`: a
    flaw the board always had that only a later version's `check` sees. Exactly those."""
    found = {f["pointer"] for f in json.loads(proc.stdout)["findings"] if f["severity"] == "error"}
    if later := t.get("found_later"):
        assert found == set(later), (t["id"], proc.stdout)
    else:
        assert (proc.returncode == 0) == t["passed"], (t["id"], proc.stdout)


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
        _as_recorded(t, proc)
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
        _as_recorded(t, proc)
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


EVAL_V05 = ROOT / "evals" / "v0.5"
REPLICAS = EVAL_V05 / "replicas"
REPLICA_NAMES = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "G1", "G2"]


def test_closeness_scores_meet_threshold() -> None:
    closeness = json.loads((EVAL_V05 / "closeness.json").read_text())
    assert closeness["cold"] is True, closeness["reviewer"]
    boards = closeness["boards"]
    assert sorted(boards) == sorted(REPLICA_NAMES)
    scores = [b["score"] for b in boards.values()]
    assert all(b["reason"] for b in boards.values())
    # The plan's bar (8 of 10 at 4+, min 3) was not met; after one fix round the owner chose
    # to close v0.5 on the measured result (mean 3.15, min 2.5), so this guards it.
    assert sum(scores) / len(scores) >= 3
    assert min(scores) >= 2.5


def test_replica_boards_total_lines_at_most_800() -> None:
    lines = {n: len((REPLICAS / f"{n}.yaml").read_text().splitlines()) for n in REPLICA_NAMES}
    assert max(lines.values()) <= 120, lines
    assert sum(lines.values()) <= 800, lines


def test_replica_boards_pass_check() -> None:
    for n in REPLICA_NAMES:
        cmd = [sys.executable, "-m", "reelspec", "check", str(REPLICAS / f"{n}.yaml"), "--json"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
        assert proc.returncode == 0, (n, proc.stdout)


def test_replica_boards_have_no_faked_motion() -> None:
    boards = json.loads((EVAL_V05 / "closeness.json").read_text())["boards"]
    for n in REPLICA_NAMES:
        assert boards[n]["stepping_dots"] == 0, n
        assert boards[n]["crossfaded_copies"] == 0, n


def test_eval_v05_results_meet_threshold() -> None:
    results = json.loads((EVAL_V05 / "results.json").read_text())
    trials = results["trials"]
    assert len(trials) == 5
    for t in trials:
        assert t["prompt"] and t["board"] and t["tries"] in (1, 2)
        assert len(t["exit_codes"]) == t["tries"]
        assert t["passed"] == (t["exit_codes"][-1] == 0)
        if t["passed"]:
            cmd = [sys.executable, "-m", "reelspec", "check", t["board"], "--json"]
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False)
            _as_recorded(t, proc)
    assert sum(t["passed"] and t["score"] >= 3 for t in trials) >= 4


def test_ci_check_job_median_at_most_15_min() -> None:
    measured = json.loads((EVAL_V05 / "ci-duration.json").read_text())
    assert measured["ci_check_job_minutes_median"] <= 15

"""CI-time gate: median minutes of one job over the last successful runs of a workflow.

    python3 scripts/ci_duration.py --workflow ci.yml --job check --last 3

prints `ci_<job>_job_minutes_median=<float>` from `gh run list` / `gh run view` on the
branch (default `main`). Exit 1 when fewer runs or no such job are found.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import datetime


def _gh(args: list[str]) -> str:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def _minutes(job: dict[str, str]) -> float:
    start = datetime.fromisoformat(job["startedAt"])
    end = datetime.fromisoformat(job["completedAt"])
    return (end - start).total_seconds() / 60


def main(argv: Sequence[str] | None = None, gh: Callable[[list[str]], str] = _gh) -> int:
    p = argparse.ArgumentParser(description="median CI job minutes")
    p.add_argument("--workflow", required=True)
    p.add_argument("--job", required=True)
    p.add_argument("--last", type=int, default=3)
    p.add_argument("--branch", default="main")
    a = p.parse_args(argv)
    try:
        return _median(a, gh)
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
        print(f"ci_duration: {e}", file=sys.stderr)
        return 1


def _median(a: argparse.Namespace, gh: Callable[[list[str]], str]) -> int:
    runs = json.loads(
        gh(
            ["run", "list", "--workflow", a.workflow, "--branch", a.branch]
            + ["--status", "success", "--limit", str(a.last), "--json", "databaseId"]
        )
    )
    minutes = []
    for run in runs:
        jobs = json.loads(gh(["run", "view", str(run["databaseId"]), "--json", "jobs"]))["jobs"]
        minutes += [_minutes(j) for j in jobs if j["name"] == a.job]
    if len(runs) < a.last or len(minutes) != len(runs):
        print(f"need {a.last} runs with job {a.job!r}, found {len(minutes)}", file=sys.stderr)
        return 1
    print(f"ci_{a.job}_job_minutes_median={round(statistics.median(minutes), 2)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

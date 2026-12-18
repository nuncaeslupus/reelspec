#!/usr/bin/env bash
# preflight.sh [--dry-run] — the change-scoped gate (arsenal `preflight-gate`).
#
# Reads ARSENAL_CHANGED_FILES (one path per line, as fast_gate.sh exports it) and runs
# ruff check + ruff format --check on the changed Python files, mypy (incremental cache),
# and `pytest -q -n auto` on the tests tests/selection.toml selects. An empty list checks
# everything. --dry-run prints the commands instead of running them.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

DRY=0
[[ "${1:-}" == "--dry-run" ]] && DRY=1

run() {
    echo "$*"
    (( DRY )) || uv run "$@"
}

changed="$(while IFS= read -r f; do [[ -n "$f" && -f "$f" ]] && echo "$f"; done <<<"${ARSENAL_CHANGED_FILES:-}" || true)"
mapfile -t py < <(grep -E '\.py$' <<<"$changed" || true)
selected="$(ARSENAL_CHANGED_FILES="$changed" uv run --quiet python - <<'PY'
import os
import tomllib
from fnmatch import fnmatch

sel = tomllib.load(open("tests/selection.toml", "rb"))
changed = [f for f in os.environ["ARSENAL_CHANGED_FILES"].splitlines() if f.strip()]
picked: set[str] = set()
for f in changed:
    if fnmatch(f, "tests/test_*.py"):
        picked.add(f)
    elif not any(fnmatch(f, g) for g in sel["ignore"]):
        hits = {t for g, ts in sel["map"].items() if fnmatch(f, g) for t in ts}
        if not hits:  # unmapped file: run everything
            changed = []
            break
        picked |= hits
for t in sorted(picked) if changed else ["tests/"]:
    print(t)
PY
)"  # set -e aborts here if selection fails
mapfile -t tests <<<"$selected"
[[ -z "${tests[0]:-}" ]] && tests=()

if [[ -z "$changed" ]]; then
    run ruff check .
    run ruff format --check .
    run mypy
elif (( ${#py[@]} )); then
    run ruff check --force-exclude "${py[@]}"
    run ruff format --check --force-exclude "${py[@]}"
    run mypy
fi
if (( ${#tests[@]} )); then
    run pytest -q -n auto "${tests[@]}"
else
    echo "no tests selected"
fi

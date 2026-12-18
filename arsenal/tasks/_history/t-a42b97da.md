---
id: t-a42b97da
title: "v0.5 T1: Fast gate and CI-time gate"
label: "Fast and CI gates"
priority: 10
tags: [v0.5]
touches: [arsenal/config.toml, scripts/preflight.sh, scripts/ci_duration.py, tests/selection.toml, tests/test_ci.py]
status: merged
---

## Description

Fast gate and CI-time gate: `preflight-gate = "bash scripts/preflight.sh"` in `arsenal/config.toml` (ruff check + format check and mypy on changed files, `pytest -q -n auto` on changed tests plus `tests/selection.toml` mappings, whole suite on an empty list) and `scripts/ci_duration.py` as the CI-duration gate

Plan: `status/plan-v0.5.md` row T1. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `preflight_selection_errors == 0` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_ci.py tests/test_vars.py -q
```

## Tests

`test_preflight_changed_test_file_runs_only_that_file` in `tests/test_ci.py` — a changed `tests/test_vars.py` makes the pytest argv name only that file; `test_preflight_runtime_file_change_selects_mapped_tests` — a changed `runtime/canvas.js` selects its mapped browser tests; `test_preflight_empty_change_list_runs_whole_suite` — no changed files gives the full `tests/` run; `test_ci_duration_three_runs_reports_median` — recorded `gh` JSON for 3 runs prints the median job minutes

## Location

ci

---
id: t-e939ace9
title: "T9: Browser checks and the check verb"
label: "T9: Browser checks and the"
priority: 5
deps: [t-827bd1bf, t-f5fc514f]
tags: [v0.1]
status: merged
---

## Description

Browser checks via `measure()`: `E-OVERFLOW`, `E-FONT-MIN` at output width, `E-SAFE-AREA`, `W-READING-TIME`; `check` verb with text and `--json` output, exit 0/1/2

Plan: `status/plan.md` row T9. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `check_false_positives == 0` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_checks_browser.py -q
```

## Tests

`test_browser_checks_find_every_seeded_defect` in `tests/test_checks_browser.py` — recall 1.0 on the corpus; `test_check_clean_examples_exit_zero` — no findings on clean examples

## Location

core

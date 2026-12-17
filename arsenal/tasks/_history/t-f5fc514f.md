---
id: t-f5fc514f
title: "T8: Static checks and defect corpora"
label: "T8: Static checks and defect"
priority: 5
deps: [t-087643f3, t-797fcec4, t-baab9502]
tags: [v0.1]
status: merged
---

## Description

Static checks: `E-ASSET`, `E-VAR`, `E-TARGET`, `E-LENGTH`, `E-SIZE-BUDGET` (estimate from preset, scene count, fps); owns the corpora `examples/defects/` (one board per code, browser codes and `W-READING-TIME` included) and `examples/clean/`

Plan: `status/plan.md` row T8. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `static_check_recall >= 1.0` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_checks_static.py -q
```

## Tests

`test_static_checks_find_every_seeded_defect` in `tests/test_checks_static.py` — each defect board yields exactly its code; `test_static_checks_clean_examples_no_findings`

## Location

core

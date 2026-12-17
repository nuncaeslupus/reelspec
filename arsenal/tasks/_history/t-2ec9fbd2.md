---
id: t-2ec9fbd2
title: "T7: Contact sheet"
label: "T7: Contact sheet"
priority: 10
deps: [t-6de79013, t-baab9502]
tags: [v0.1]
status: merged
---

## Description

`sheet`: one PNG with a tile per scene at its mid time, labelled with scene index and template

Plan: `status/plan.md` row T7. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `sheet_png_bytes <= 300000` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_sheet.py -q
```

## Tests

`test_sheet_reference_example_under_300kb` in `tests/test_sheet.py` — sheet of the reference board has one tile per scene and is ≤ 300 KB

## Location

core

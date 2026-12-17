---
id: t-c9d9fd71
title: "v0.3 T9: Elements `qr`"
label: "v0.3 T9: Elements `qr`"
priority: 5
deps: []
tags: [v0.3]
status: pending
---

## Description

Elements `qr` (segno), `extension-popup`, `sparkle` (`burst`), `model-badge`, `sticker` (`stick`)

Plan: `status/plan-v0.3.md` row T9. Contracts: `status/specification.md` section 5, "v0.3 contracts".

## Acceptance gate

Plan gate: `element_action_pairs_failing_reverse_seek == 0` (record the measured value in the v0.3 plan's Evidence log).

```bash
uv run pytest tests/test_elements_extra.py -q
```

## Tests

`test_extra_elements_reverse_seek` in `tests/test_elements_extra.py`; `test_qr_matrix_matches_segno`

## Location

runtime, core

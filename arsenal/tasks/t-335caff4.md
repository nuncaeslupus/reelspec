---
id: t-335caff4
title: "v0.3 T10: Action `genie`"
label: "v0.3 T10: Action `genie`"
priority: 3
deps: []
tags: [v0.3]
status: pending
---

## Description

Action `genie` (24 strips, per-strip transform, to a point or element)

Plan: `status/plan-v0.3.md` row T10. Contracts: `status/specification.md` section 5, "v0.3 contracts".

## Acceptance gate

Plan gate: `genie_reverse_seek_diffs == 0` (record the measured value in the v0.3 plan's Evidence log).

```bash
uv run pytest tests/test_genie.py -q
```

## Tests

`test_genie_reverse_seek` in `tests/test_genie.py`; `test_genie_ends_at_target_box`

## Location

runtime

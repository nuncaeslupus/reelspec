---
id: t-dacc7fc5
title: "v0.7 T1: Containers"
label: "v0.7 T1: Containers"
priority: 1
tags: [v0.7]
touches: [src/reelspec/layout.py, runtime/layout.js, src/reelspec/canvas.py, runtime/canvas.js, src/reelspec/schema, tests/test_layout.py, tests/fixtures/layout/]
status: merged
---

## Description

Containers: `stack`, `row`, `grid`, `split`, `overlay`, `center`; `items:` → `in:`; canvas `layout:` and `page` slots; gap from `density`; `at` override; layout once at t = 0 and frozen

Plan: `status/plan-v0.7.md` row T1. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `layout_fixture_box_error_px <= 1` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_layout.py -q
```

## Tests

`test_layout_fixtures_boxes_match_expected_within_1px` — 8 container fixtures; `test_layout_items_and_in_forms_give_same_boxes`; `test_layout_boxes_equal_at_t0_and_end`

## Location

core, runtime

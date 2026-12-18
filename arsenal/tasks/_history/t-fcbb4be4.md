---
id: t-fcbb4be4
title: "v0.4 T4: v0.3 fixes"
label: "v0.3 fixes"
priority: 5
deps: [t-a7480bd6]
tags: [v0.4]
touches: [runtime/reelspec.js, render.py]
status: merged
---

## Description

v0.3 fixes: `numbers` label overflow measured; `terminal` sized to its lines; no `locale` on non-localized findings; `button` seek-order raster fix

Plan: `status/plan-v0.4.md` row T4. Contracts: `status/specification.md` section 5, "v0.4 contracts".

## Acceptance gate

Plan gate: `fix_regressions_failing == 0` (record the measured value in the v0.4 plan's Evidence log).

```bash
uv run pytest tests/test_fixes_v04.py -q
```

## Tests

`test_numbers_label_overflow_flagged` in `tests/test_fixes_v04.py`; `test_terminal_fits_lines`; `test_unlocalized_findings_have_no_locale`; `test_button_seek_order_independent`

## Location

runtime, checks

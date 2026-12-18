---
id: t-1bafa93d
title: "v0.5 T11: chart element"
label: "Chart element"
priority: 5
deps: [t-804c73d5]
tags: [v0.5]
touches: [elements.py, elements_chart.py, runtime/elements/chart.js, runtime/index.html, schema/storyboard.schema.json]
status: merged
---

## Description

`chart` element: `bar`, `column`, `line`, `area`, axes, labels, series, movable `ref` line, `tip` halo, `highlight`, `reveal: sweep` or `rise` with `stagger` (R26, X3-a)

Plan: `status/plan-v0.5.md` row T11. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `chart_value_error_px <= 1` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_chart.py -q
```

## Tests

`test_chart_column_heights_match_data` in `tests/test_chart.py`; `test_chart_line_sweep_half_clips_at_half_width`; `test_chart_ref_line_animate_moves_line`; `test_chart_rise_stagger_bars_start_in_order`; `test_chart_reverse_seek_identical_frames`

## Location

runtime, core

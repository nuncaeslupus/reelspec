---
id: t-941cf2be
title: "v0.7 T6: Story elements I"
label: "v0.7 T6: Story elements I"
priority: 5
deps: [t-dacc7fc5]
tags: [v0.7]
touches: [src/reelspec/elements_story.py, runtime/elements/story.js, tests/test_story_a.py]
status: merged
---

## Description

Story elements I: `kpi`, `growth`, `timeline` (style keys, `measure`, palette roles)

Plan: `status/plan-v0.7.md` row T6. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `reverse_seek_diffs == 0` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_story_a.py -q
```

## Tests

`test_kpi_count_up_reaches_value_and_formats_locale`; `test_growth_highlights_last_point`; `test_story_a_reverse_seek_equal`

## Location

runtime

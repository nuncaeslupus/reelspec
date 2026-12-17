---
id: t-797fcec4
title: "T5: Timeline"
label: "T5: Timeline"
priority: 10
deps: [t-827bd1bf]
tags: [v0.1]
status: merged
---

## Description

Timeline: computed `dur` from reading time (`pace_wpm`) + the page's animation time, transition overlaps, scene starts; `W-READING-TIME` when a fixed `dur` is shorter than reading time

Plan: `status/plan.md` row T5. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `timeline_test_failures == 0` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_timeline.py -q
```

## Tests

`test_timeline_omitted_dur_uses_reading_time` in `tests/test_timeline.py` — a 30-word title at 180 wpm gets ≥ 10 s plus its animation time

## Location

core

---
id: t-f328f2ec
title: "v0.3 T14: Animated backgrounds"
label: "v0.3 T14: Animated backgrounds"
priority: 8
deps: []
tags: [v0.3]
status: pending
---

## Description

Animated backgrounds: `bg` object `{type, colors, speed, seed, motion}` at board, scene and canvas level; at least 12 types (`solid`, `gradient`, `mesh`, `aurora`, `grid`, `dots`, `noise`, `blobs`, `waves`, `stripes`, `particles`, `bokeh`, `spotlight`, `image`), each f(t, seed); `describe bg:<type>`; size estimate counts background motion

Plan: `status/plan-v0.3.md` row T14. Contracts: `status/specification.md` section 5, "v0.3 contracts".

## Acceptance gate

Plan gate: `backgrounds_failing_reverse_seek == 0` (record the measured value in the v0.3 plan's Evidence log).

```bash
uv run pytest tests/test_backgrounds.py -q
```

## Tests

`test_backgrounds_reverse_seek` in `tests/test_backgrounds.py`, which checks that every type renders the same frame seeking forward and backward and is not blank; `test_static_background_frames_equal`, which checks that frames are equal with `motion: none`; `test_seed_changes_background`

## Location

runtime, core

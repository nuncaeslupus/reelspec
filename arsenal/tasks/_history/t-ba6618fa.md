---
id: t-ba6618fa
title: "v0.5 T4: animate property tweens and easing"
label: "Animate tweens, easing"
priority: 5
deps: [t-37cb060a]
tags: [v0.5]
touches: [actions.py, actions_motion.py, runtime/tween.js, runtime/actions/motion.js, runtime/index.html, runtime/reelspec.js, schema/storyboard.schema.json]
status: merged
---

## Description

`animate` with property tweens (`at`, `size`, `fill`, `stroke`, `color`, `opacity`, `rotate`, `scale`) and easing (names, cubic-bezier lists, `steps(n)`) on every timed action; OKLab colour; overlapping tweens on one key give `E-TIMELINE` (R24)

Plan: `status/plan-v0.5.md` row T4. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `reverse_seek_diffs == 0` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_motion_v05.py -q
```

## Tests

`test_animate_rotate_30_at_end_measures_30_degrees` in `tests/test_motion_v05.py` — the computed transform at the end is 30°; `test_animate_fill_midpoint_is_oklab_mix`; `test_cubic_bezier_ease_matches_reference_curve` — progress within 0.01 of a reference table; `test_steps_four_ease_has_four_levels`; `test_overlapping_animate_same_key_gives_e_timeline`; `test_animate_reverse_seek_identical_frames`

## Location

runtime, core

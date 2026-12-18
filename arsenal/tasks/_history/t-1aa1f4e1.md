---
id: t-1aa1f4e1
title: "v0.5 T14: waveform, ripple, call screen, morph"
label: "Voice and morph"
priority: 5
deps: [t-aa7374ba]
tags: [v0.5]
touches: [elements_people.py, actions_motion.py, elements_frames.py, runtime/elements/people.js, runtime/actions/motion.js, schema/storyboard.schema.json]
status: merged
---

## Description

`waveform`, `ripple`, `frame-device screen: call`, and `morph` (box, radius, fill tween with content crossfade) (R32, R33)

Plan: `status/plan-v0.5.md` row T14. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `reverse_seek_diffs == 0` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_voice_morph.py -q
```

## Tests

`test_waveform_level_zero_draws_flat_bars` in `tests/test_voice_morph.py`; `test_call_screen_timer_counts_with_time`; `test_morph_end_box_equals_target_box`; `test_morph_target_hidden_until_end`; `test_voice_morph_reverse_seek_identical_frames`

## Location

runtime, core

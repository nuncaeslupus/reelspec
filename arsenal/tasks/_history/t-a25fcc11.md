---
id: t-a25fcc11
title: "v0.5 T8: wipe, groups, marquee"
label: "Wipe, group, marquee"
priority: 5
deps: [t-569dc4c8]
tags: [v0.5]
touches: [actions_motion.py, elements_connect.py, runtime/actions/motion.js, runtime/elements/connect.js, runtime/reelspec.js, schema/storyboard.schema.json]
status: merged
---

## Description

`wipe-in`/`wipe-out` (left, right, top, bottom, radial); containers clip children; `modal scope:`; `group` with shared actions; `marquee` loop (R29, R30)

Plan: `status/plan-v0.5.md` row T8. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `reverse_seek_diffs == 0` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_groups_masks.py -q
```

## Tests

`test_wipe_in_left_half_reveals_left_half` in `tests/test_groups_masks.py`; `test_card_clips_child_outside_box`; `test_modal_scope_dims_only_container`; `test_group_fade_out_hides_every_item`; `test_marquee_wraps_after_one_span`; `test_group_marquee_reverse_seek_identical_frames`

## Location

runtime, core

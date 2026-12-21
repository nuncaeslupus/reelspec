---
id: t-a4239eab
title: "v0.7 T7: Story elements II"
label: "v0.7 T7: Story elements II"
priority: 1
deps: [t-d0911164, t-941cf2be]
tags: [v0.7]
touches: [src/reelspec/elements_story.py, runtime/elements/story.js, tests/test_story_b.py]
status: merged
---

## Description

Story elements II: `quote`, `team`, `logo-wall`, `feature-grid`, `before-after`, `cta`

Plan: `status/plan-v0.7.md` row T7. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `reverse_seek_diffs == 0` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_story_b.py -q
```

## Tests

`test_team_initials_when_no_photo`; `test_before_after_wipe_at_split`; `test_story_b_reverse_seek_equal`

## Location

runtime

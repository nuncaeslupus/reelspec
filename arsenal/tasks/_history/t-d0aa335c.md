---
id: t-d0aa335c
title: "v0.7 T10: Story examples"
label: "v0.7 T10: Story examples"
priority: 5
deps: [t-3ef26a38]
tags: [v0.7]
touches: [examples/stories/, tests/test_examples.py]
status: merged
---

## Description

Example boards in `examples/stories/` (growth story, product launch, team intro, investor update), no coordinates; README GIF candidates

Plan: `status/plan-v0.7.md` row T10. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `story_examples_with_at == 0` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_examples.py -q
```

## Tests

`test_story_examples_check_clean_and_use_no_at`

## Location

examples

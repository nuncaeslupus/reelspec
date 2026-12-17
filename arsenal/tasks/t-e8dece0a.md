---
id: t-e8dece0a
title: "v0.3 T15: Themes and motion"
label: "v0.3 T15: Themes and motion"
priority: 8
deps: [t-f328f2ec]
tags: [v0.3]
status: pending
---

## Description

Themes and motion: 10 new themes (`neon`, `paper`, `brutalist`, `retro-terminal`, `glass`, `playful`, `corporate`, `mono`, `sunset`, `blueprint`), each with palette, fonts (pinned `google:`), bg and default transition; motion profiles `soft`, `snappy`, `bouncy`, `typewriter`, `minimal` applied to template entrances and reveal; new transitions `push`, `iris`, `blinds`, `flip`, `zoom-blur`, `pixelate`

Plan: `status/plan-v0.3.md` row T15. Contracts: `status/specification.md` section 5, "v0.3 contracts".

## Acceptance gate

Plan gate: `min_theme_pair_distance >= 0.08` (record the measured value in the v0.3 plan's Evidence log).

```bash
uv run pytest tests/test_styles.py -q
```

## Tests

`test_theme_stills_pairwise_distinct` in `tests/test_styles.py`, which checks the mean pixel distance at 160×90 between every pair of the 12 theme stills of one board; `test_every_theme_passes_contrast`; `test_new_transitions_reverse_seek`

## Location

runtime, core

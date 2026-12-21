---
id: t-7c7bd6ce
title: "v0.6 T12: Discovery commands"
label: "v0.6 T12: Discovery commands"
priority: 1
deps: [t-15bc8a96, t-7c9a6597, t-888e4136]
tags: [v0.6]
touches: [src/reelspec/catalog.py, src/reelspec/cli.py, tests/test_catalog.py]
status: merged
---

## Description

Discovery: catalogue metadata, `options`, `options --json`, `tune`, `new`, `looks`

Plan: `status/plan-v0.6.md` row T12. Contracts: `status/specification.md` section 5, "v0.6 contracts".

## Acceptance gate

Plan gate: `options_tokens <= 2500` (record the measured value in the v0.6 plan's Evidence log).

```bash
uv run pytest tests/test_catalog.py -q
```

## Tests

`test_options_full_catalogue_under_2500_tokens`; `test_tune_board_under_600_tokens_lists_three_alternatives_per_part`; `test_new_palette_skeleton_passes_check`

## Location

core

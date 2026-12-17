---
id: t-19ccbd83
title: "v0.3 T17: `style"
label: "v0.3 T17: `style"
priority: 3
deps: [t-e8dece0a, t-301f8899]
tags: [v0.3]
status: pending
---

## Description

`style: auto` with `--seed` (default: hash of the title): deterministic pick of theme, background, transition and layouts, printed by `check --info`; `reelspec styles board.yaml -o sheet.png` renders the board in every theme

Plan: `status/plan-v0.3.md` row T17. Contracts: `status/specification.md` section 5, "v0.3 contracts".

## Acceptance gate

Plan gate: `auto_style_distinct_picks >= 8` (record the measured value in the v0.3 plan's Evidence log).

```bash
uv run pytest tests/test_styles.py -q
```

## Tests

`test_auto_style_distinct_over_20_seeds` in `tests/test_styles.py`, which checks that 20 seeds give at least 8 distinct (theme, background) picks and that each seed is stable; `test_styles_sheet_has_every_theme`

## Location

core, cli

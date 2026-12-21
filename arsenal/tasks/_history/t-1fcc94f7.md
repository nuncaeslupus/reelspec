---
id: t-1fcc94f7
title: "v0.6 T1: Palettes"
label: "v0.6 T1: Palettes"
priority: 5
tags: [v0.6]
touches: [src/reelspec/palettes.py, src/reelspec/, src/reelspec/cli.py, tests/test_palettes.py]
status: merged
---

## Description

Palette engine: OKLCH, roles per tone, ramps, contrast fixes, colour references (role, ramp step, CSS), `E-PALETTE`, `reelspec palette from`; 16 built-in palettes

Plan: `status/plan-v0.6.md` row T1. Contracts: `status/specification.md` section 5, "v0.6 contracts".

## Acceptance gate

Plan gate: `contrast_failures == 0` (record the measured value in the v0.6 plan's Evidence log).

```bash
uv run pytest tests/test_palettes.py -q
```

## Tests

`test_palette_derive_all_builtins_both_tones_meet_contrast` in `tests/test_palettes.py`: every palette × tone gives ink/bg `>= 7`, dim/bg `>= 4.5`, accent/bg `>= 3`; `test_palette_ramp_step_reference_resolves` — `primary.300` resolves to a hex between 200 and 400 in L; `test_palette_from_two_colours_writes_valid_file`

## Location

core

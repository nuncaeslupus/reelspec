---
id: t-827bd1bf
title: "T4: Runtime page port from promo.cjs"
label: "T4: Runtime page port from"
priority: 1
deps: [t-dbdac5bf]
tags: [v0.1]
status: merged
---

## Description

Runtime page port: `runtime/` from promo.cjs, templates renamed per D-6, transitions `cut` / `fade` / `slide` / `zoom` / `wipe`, API `load` (returns each scene's animation time) / `seek` / `measure`; fonts and assets inlined by `resolve.py`; no wall-clock or unseeded randomness

Plan: `status/plan.md` row T4. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `nondeterministic_frames == 0` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_runtime.py -q
```

## Tests

`test_runtime_same_board_gives_identical_frames` in `tests/test_runtime.py` — two seeks of every scene at 4 times each produce byte-identical screenshots; `test_runtime_every_template_renders_nonblank` — a still of each of the 13 templates differs from the background (promo.cjs parity smoke)

## Location

runtime

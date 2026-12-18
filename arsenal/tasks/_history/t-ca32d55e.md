---
id: t-ca32d55e
title: "v0.4 T1: Brand block"
label: "Brand block"
priority: 5
tags: [v0.4]
touches: [theme.py, templates.py, schema, SKILL.md, llms.txt, AGENTS.md]
status: merged
---

## Description

Brand block in themes (`logo`, `lock`, `allow`), `E-BRAND-LOCK` for overrides (palette, fonts, off-palette scene bg, auto theme), `style: auto` varies only `allow`, element `brand-logo`

Plan: `status/plan-v0.4.md` row T1. Contracts: `status/specification.md` section 5, "v0.4 contracts".

## Acceptance gate

Plan gate: `brand_lock_defect_recall >= 1.0` (record the measured value in the v0.4 plan's Evidence log).

```bash
uv run pytest tests/test_brand.py -q
```

## Tests

`test_brand_lock_defects_yield_exact_code_and_pointer` in `tests/test_brand.py`, which checks that each override board in `examples/defects/brand/` yields `E-BRAND-LOCK` at its pointer; `test_auto_style_respects_brand_allow`; `test_brand_logo_renders`

## Location

core, runtime

---
id: t-36fb4de6
title: "v0.4 T2: Brand import"
label: "Brand import"
priority: 5
deps: [t-ca32d55e, t-336b82a1]
tags: [v0.4]
touches: [cli.py, SKILL.md, llms.txt, AGENTS.md]
status: merged
---

## Description

`reelspec brand import` (CSS, DTCG/Tokens Studio JSON, Tailwind JSON, CSV) with role mapping and `I-BRAND-MAP`, plus `reelspec brand template`

Plan: `status/plan-v0.4.md` row T2. Contracts: `status/specification.md` section 5, "v0.4 contracts".

## Acceptance gate

Plan gate: `brand_import_role_errors == 0` (record the measured value in the v0.4 plan's Evidence log).

```bash
uv run pytest tests/test_brand_import.py -q
```

## Tests

`test_import_fixtures_map_expected_roles` in `tests/test_brand_import.py`, which checks that 4 fixture kits (one per format) give the expected palette roles and fonts, and that the written theme checks clean; `test_unmapped_roles_reported`

## Location

core, cli

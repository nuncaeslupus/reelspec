---
id: t-c16af3fb
title: "v0.7 T11: Replica gap"
label: "v0.7 T11: Replica gap"
priority: 1
deps: [t-7d0f6ef7, t-941cf2be]
tags: [v0.7]
touches: [evals/v0.7/replicas/]
---

## Description

Replica gap (#162): `emphasis: accent|series`; P1, P4, P7 dense scenes rebuilt with layout; P8 beat order; two cold reviewers per replica

Plan: `status/plan-v0.7.md` row T11. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `replica_mean_score >= 3.5` (record the measured value in the v0.7 plan's Evidence log).

```bash
test -s evals/v0.7/replicas/scores.json && uv run pytest tests/test_emphasis.py -q
```

## Tests

`test_emphasis_series_colours_meet_contrast`; manual: two cold verdicts per replica committed

## Location

eval

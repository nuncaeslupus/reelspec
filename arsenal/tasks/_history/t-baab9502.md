---
id: t-baab9502
title: "T10: Agent verbs and reference example"
label: "T10: Agent verbs and reference"
priority: 10
deps: [t-dbdac5bf]
tags: [v0.1]
status: merged
---

## Description

Agent verbs `scenes`, `describe` (JSON with `--json`: fields, types, defaults), `schema`, `example`; reference README example `examples/readme-demo.yaml` (5 scenes, templates only), written early so T6–T9 measure it

Plan: `status/plan.md` row T10. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `reference_storyboard_lines <= 40` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_examples.py -q
```

## Tests

`test_reference_example_is_short_and_clean` in `tests/test_examples.py` — the reference board has ≤ 40 lines and `check` finds nothing; `test_describe_unknown_template_exits_2`

## Location

core

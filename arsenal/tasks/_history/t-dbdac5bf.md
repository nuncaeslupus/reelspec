---
id: t-dbdac5bf
title: "T2: Storyboard model and schema"
label: "T2: Storyboard model and schema"
priority: 5
deps: [t-4fa5d920]
tags: [v0.1]
status: merged
---

## Description

Storyboard model: load YAML/JSON, `version` check, findings type `{pointer, code, severity, message}`, JSON Schema for header + 13 v0.1 templates, template registry

Plan: `status/plan.md` row T2. Contracts: `status/specification.md` section 5.

## Acceptance gate

Plan gate: `schema_errors_without_pointer == 0` (record the measured value in the plan's Evidence log).

```bash
uv run pytest tests/test_model.py -q
```

## Tests

`test_load_invalid_field_reports_pointer_and_code` in `tests/test_model.py` — each invalid-corpus board yields `E-SCHEMA` with the exact pointer; `test_load_unknown_version_reports_e_version` — `version: 2` gives `E-VERSION`

## Location

core

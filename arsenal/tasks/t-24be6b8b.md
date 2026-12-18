---
id: t-24be6b8b
title: "v0.5 T15: Skill and docs"
label: "Skill and docs"
priority: 5
deps: [t-1aa1f4e1]
tags: [v0.5]
touches: [skills/reelspec/SKILL.md, llms.txt, AGENTS.md, README.md, examples/]
---

## Description

Skill and docs: `describe` for every v0.5 name, SKILL.md "explainers" loop within 400 lines (skill-workshop rules, or its checklist by hand recorded in the PR), llms.txt, AGENTS.md, generic v0.5 examples checked clean (R34)

Plan: `status/plan-v0.5.md` row T15. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `skill_md_lines <= 400` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_docs.py -q
```

## Tests

`test_docs_name_every_registered_name` in `tests/test_docs.py` — `docs_names_missing == 0`; `test_skill_md_under_400_lines`; `test_v05_examples_check_clean`

## Location

docs

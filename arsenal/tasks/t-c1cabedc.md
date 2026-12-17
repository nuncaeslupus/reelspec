---
id: t-c1cabedc
title: "Show nested field shapes in describe and SKILL.md"
label: "Show nested field shapes in"
priority: 10
tags: [v0.1-followup]
---

## Acceptance gate

<!-- Replace this with a fenced bash block. A gate that is only prose runs
     nothing, and a gate that runs nothing passes everything — `task_select.py`
     reports gate: false for a task with no block, so an unenforced gate is
     visible rather than quietly inert. -->

```bash
# arsenal:gate-placeholder — replace with the real check; it may land in this task's own PR
# e.g. bash tests/surface_probe_test.sh
false
```

## Description

Agent eval v0.1 trial 4 failed: `describe board` shows `data` only as `string | object`, so an agent can't learn the card/steps shape (cards with `stages`, steps as strings). `describe` (text and `--json`) must expand nested object/array fields of every template to their field names and types, and SKILL.md must point agents at `describe <template>` for nested data.

## Acceptance gate

```bash
uv run pytest tests/test_examples.py -q -k describe_nested
```

## Tests

`test_describe_nested_fields_expanded` in `tests/test_examples.py` — `describe board --json` lists `data.cards[].stages` and `data.steps[]` with types.

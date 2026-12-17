---
id: t-4b1a7d5e
title: "v0.2 T1: Canvas model"
label: "v0.2 T1: Canvas model"
priority: 5
tags: [v0.2]
status: merged
---

## Description

Canvas model: schema keys `canvas` (elements, timeline) and scene-level `overlays` (spec *Schema changes*); registry machinery for elements and actions in Python (entries arrive with the runtime tasks; tests use fixture entries); one name space across templates, elements, actions, skins and themes, frame elements named `frame-<name>`; `"+s"` resolution; `scenes --kind`, `describe <any name>`; static `E-ELEMENT`, `E-DUP-ID`, `E-ACTION`, `E-TIMELINE` (entry past a fixed `dur`), `E-TARGET` for timeline targets; defect boards in `examples/defects/`; baselines from main committed: `tests/baselines/v01_frame_hashes.json` (every frame of `examples/readme-demo.yaml` and `examples/clean/*`) and `tests/baselines/v01_check.json` (their `check --json` output)

Plan: `status/plan-v0.2.md` row T1. Contracts: `status/specification.md` section 5, "v0.2 contracts".

## Acceptance gate

Plan gate: `canvas_static_defect_recall >= 1.0` (record the measured value in the v0.2 plan's Evidence log).

```bash
uv run pytest tests/test_canvas_model.py tests/test_v01_compat.py -q
```

## Tests

`test_canvas_defects_yield_exact_code_and_pointer` in `tests/test_canvas_model.py` — each canvas defect board yields exactly its code at its pointer; `test_relative_at_resolves_after_previous_end` — `"+0.2"` after an entry ending at 1.0 gives 1.2; `test_v01_boards_still_validate` — every v0.1 example and clean board validates unchanged; `test_names_unique_across_registries` — no name appears in two of the template, element, action, skin and theme registries; `test_v01_baselines_cover_every_example` in `tests/test_v01_compat.py` — the baseline files list every v0.1 example

## Location

core

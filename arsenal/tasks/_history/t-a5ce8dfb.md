---
id: t-a5ce8dfb
title: "v0.2 T4: Overlays on any scene"
label: "v0.2 T4: Overlays on any"
priority: 5
deps: [t-57b17868]
tags: [v0.2]
status: merged
---

## Description

Overlays on any scene: annotation elements `arrow` (straight, curved, hand), `callout`, `balloon`, `highlight` (box, circle, marker, spotlight), `badge`, `footnote`, `cursor` (pointer, hand, touch; drawn and placed here, its actions in T10); targets by element id, region and template field pointer; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds

Plan: `status/plan-v0.2.md` row T4. Contracts: `status/specification.md` section 5, "v0.2 contracts".

## Acceptance gate

Plan gate: `overlay_anchor_error_px <= 2` (record the measured value in the v0.2 plan's Evidence log).

```bash
uv run pytest tests/test_overlays.py -q
```

## Tests

`test_overlay_anchors_on_template_field` in `tests/test_overlays.py` — a highlight on `/title/text` matches the measured box within 2 px; `test_cursor_overlay_on_template_scene` — a cursor overlay at a field pointer has its tip within 2 px of the field's centre; `test_overlay_unknown_target_reports_e_target`; `test_footnote_inside_safe_area`; `test_python_and_js_registries_list_same_names` re-run

## Location

runtime

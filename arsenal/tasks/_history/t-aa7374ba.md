---
id: t-aa7374ba
title: "v0.5 T13: UI-kit gaps"
label: "UI-kit gaps"
priority: 5
deps: [t-90a41f23]
tags: [v0.5]
touches: [elements_uikit.py, runtime/elements/uikit.js, runtime/reelspec.js, schema/storyboard.schema.json]
status: merged
---

## Description

UI-kit gaps: `checklist style: select`, `table`, `stepper`, `search`, `type` on inputs, `connector-row` button, colours on `bubble` and markers, `card stack`, auto-sized card content, wrapping `popup` titles, `bg: plain` on every scene (R31)

Plan: `status/plan-v0.5.md` row T13. Contracts: `status/specification.md` section 5, "v0.5 contracts".

## Acceptance gate

Plan gate: `uikit_cases_failing == 0` (record the measured value in the v0.5 plan's Evidence log).

```bash
uv run pytest tests/test_uikit_v05.py -q
```

## Tests

`test_checklist_select_ticks_without_strikethrough` in `tests/test_uikit_v05.py`; `test_table_rows_render_in_cells`; `test_type_on_search_field_shows_typed_text`; `test_popup_long_title_wraps_inside_box`; `test_bg_plain_title_scene_is_plain`; `test_uikit_v05_reverse_seek_identical_frames`

## Location

runtime, core

---
id: t-54ed8cfc
title: "v0.2 T11: Camera"
label: "v0.2 T11: Camera"
priority: 5
deps: [t-271d440e]
tags: [v0.2]
status: merged
---

## Description

Camera: `zoom-to`, `pan`, `follow`, `shake` (seeded) on `target: camera`; `boxes` and `measure()` report camera scale; `E-FONT-MIN` uses the smallest on-screen scale; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds

Plan: `status/plan-v0.2.md` row T11. Contracts: `status/specification.md` section 5, "v0.2 contracts".

## Acceptance gate

Plan gate: `camera_target_center_error_px <= 2` (record the measured value in the v0.2 plan's Evidence log).

```bash
uv run pytest tests/test_camera.py -q
```

## Tests

`test_zoom_to_centres_target` in `tests/test_camera.py` — after `zoom-to` the target's centre is within 2 px of the frame centre; `test_follow_tracks_cursor`; `test_zoomed_out_small_text_reports_font_min`; `test_python_and_js_registries_list_same_names` and `test_v01_examples_frame_hashes_unchanged` re-run

## Location

runtime

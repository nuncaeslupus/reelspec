---
id: t-7d0f6ef7
title: "v0.7 T3: Boxes read back"
label: "v0.7 T3: Boxes read back"
priority: 5
deps: [t-240b9435]
tags: [v0.7]
touches: [src/reelspec/checks/browser.py, src/reelspec/render.py, src/reelspec/cli.py, tests/test_layout_checks.py]
status: merged
---

## Description

Boxes read back: `measure()` boxes, `E-OVERFLOW` for laid-out elements, `W-OVERLAP`, `W-CROWDED`, `check --boxes`; camera, connectors and cursors on laid-out ids

Plan: `status/plan-v0.7.md` row T3. Contracts: `status/specification.md` section 5, "v0.7 contracts".

## Acceptance gate

Plan gate: `layout_defect_recall >= 1.0` (record the measured value in the v0.7 plan's Evidence log).

```bash
uv run pytest tests/test_layout_checks.py -q
```

## Tests

`test_layout_defect_corpus_every_defect_found` — overflow, overlap, crowded fixtures; `test_check_boxes_prints_one_line_per_element`; `test_camera_focus_on_laid_out_id_centres_box`

## Location

core, runtime

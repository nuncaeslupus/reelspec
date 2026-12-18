# Plan: reelspec v0.4 — brand kits, captures, frame, box targets, v0.3 fixes

**Date**: 2026-12-18
**Specification**: `status/specification.md` (section 5, *v0.4 contracts*; section 6, rows marked v0.4)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 2
**Status**: approved (2026-12-18, revision 2) — without annotations (the owner: "Ok to the spec")
**Revision log**:
- r1 — first draft, from the roadmap (v0.4: R11), the owner's brand-kit idea (2026-12-18) and the v0.3 follow-ups
- r2 — Windows window capture (ffmpeg `gdigrab`, `--window TITLE`) added to T8 at the owner's request; approved

---

## Technical solution

### Architecture overview

Brand kits extend themes, so no new resolution step is needed: `theme.py` reads the
`brand` block, and a static check compares the board against the locks. `brand import`
is a separate CLI path that writes a theme file. Captures are a separate CLI family that
writes PNG and box-JSON files. `render` only reads those files, so frames stay a pure
function of t. Template scaling is one CSS variable set from the design size.

```
src/reelspec/
  brand.py         brand block, locks, E-BRAND-LOCK, brand-logo element
  brand_import.py  css / tokens json / tailwind json / csv -> theme yaml; template
  capture/         web.py (playwright steps), android.py, ios.py, desktop.py
  framing.py       trim native chrome, re-skin
  boxes.py         box files, box: targets
runtime/
  scale.js         template scale from design size
```

### Data flow

The board is loaded, then `resolve` (theme + brand; `box:` targets read their
`.boxes.json`), then the static checks (`E-BRAND-LOCK`, `E-TARGET`), then the page as
in v0.3. `brand import` and `capture` are their own CLI paths and write files that boards
then use.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| brand | `themes/<name>.yaml` (user's repo) | CREATE | written by `brand import` / `brand template` |
| capture | `<out>/<shot>.png`, `<shot>.boxes.json` | CREATE | captures and named boxes |

### Technology choices

| Choice | Justification |
|--------|--------------|
| `tinycss2` for CSS parsing (BSD) | correct tokenizing of custom properties and @font-face; small, pure Python |
| Playwright for web captures | already a dependency |
| External tools (adb, xcrun, screencapture, grim/import, ffmpeg gdigrab) via subprocess with fixed argv | no shell; missing tool → exit 2 with a hint |
| Pillow for `frame` trimming | already installed with the test stack; edge scan on a small copy |

### Out of scope

- Reading PDF or DOCX in reelspec (the calling agent does that; spec section 5).
- Video capture of screens; Windows capture is tested with fakes only (CI runs on Linux).
- MCP, plugin API, drawspec scene (v0.5); audio.

## Implementation tasks

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | Brand block in themes (`logo`, `lock`, `allow`), `E-BRAND-LOCK` for overrides (palette, fonts, off-palette scene bg, auto theme), `style: auto` varies only `allow`, element `brand-logo` | core, runtime | M | — | theme.py, templates.py, schema, SKILL.md, llms.txt, AGENTS.md | `brand_lock_defect_recall >= 1.0` | `test_brand_lock_defects_yield_exact_code_and_pointer` in `tests/test_brand.py`, which checks that each override board in `examples/defects/brand/` yields `E-BRAND-LOCK` at its pointer; `test_auto_style_respects_brand_allow`; `test_brand_logo_renders` |
| T2 | `reelspec brand import` (CSS, DTCG/Tokens Studio JSON, Tailwind JSON, CSV) with role mapping and `I-BRAND-MAP`, plus `reelspec brand template` | core, cli | M | T1, T7 | cli.py, SKILL.md, llms.txt, AGENTS.md | `brand_import_role_errors == 0` | `test_import_fixtures_map_expected_roles` in `tests/test_brand_import.py`, which checks that 4 fixture kits (one per format) give the expected palette roles and fonts, and that the written theme checks clean; `test_unmapped_roles_reported` |
| T3 | Template scaling to the preset design size (landscape and vertical rules), with the scale at 1 for 1280×720; size knobs on templates (`width`, `height` as px or % of the safe area, `scale`) for window, terminal, chat, compare, split, device (owner, 2026-12-18) | runtime | M | — | runtime/reelspec.js, base.css | `v01_frame_hash_diffs == 0` | `test_templates_scale_on_wide_and_vertical` in `tests/test_scale.py`, which checks that title text height on a 1920×1080 and a 1080×1920 preset is within 10 % of its 1280×720 share of the frame; `test_v01_hashes_unchanged`; `test_template_width_knob_changes_box` |
| T4 | v0.3 fixes: `numbers` label overflow measured; `terminal` sized to its lines; no `locale` on non-localized findings; `button` seek-order raster fix | runtime, checks | M | T3 | runtime/reelspec.js, render.py | `fix_regressions_failing == 0` | `test_numbers_label_overflow_flagged` in `tests/test_fixes_v04.py`; `test_terminal_fits_lines`; `test_unlocalized_findings_have_no_locale`; `test_button_seek_order_independent` |
| T5 | `capture web` from steps.yaml (goto, click, type, wait, shot with boxes), local URLs and the user's URL only, `type` env limited to `REELSPEC_*` | capture, cli | M | — | cli.py, SKILL.md, llms.txt, AGENTS.md | `capture_box_error_px <= 1` | `test_capture_web_fixture_boxes` in `tests/test_capture_web.py`, which checks that a local fixture page's shots and boxes match its known element rectangles; `test_steps_refuse_other_env` |
| T6 | `box:` targets for overlays, cursor and camera, scaled to where the image is drawn (image element, `window`, `device`) | core, runtime | M | T5, T1 | canvas.py, templates.py, schema | `box_target_error_px <= 2` | `test_box_target_hits_scaled_box` in `tests/test_boxes.py`, for an image element, a window scene and a device scene; `test_unknown_box_is_E_TARGET` |
| T7 | `reelspec frame` and `frame-*` `src` + `trim: auto`: trim native chrome and re-skin | core, runtime | M | T8 | cli.py, elements_frames.py | `frame_trim_error_px <= 2` | `test_frame_trims_fixture_windows` in `tests/test_framing.py`, which checks that 4 fixture screenshots (macOS, Windows, GNOME, a browser) trim to their known content box |
| T8 | `capture android`, `capture ios` and `capture desktop` (macOS, Linux, and Windows via ffmpeg `gdigrab` with `--window TITLE`) through external tools with fixed argv; boxes from `uiautomator dump`; missing tool gives exit 2 with a hint | capture | M | T5 | cli.py | `capture_tool_fakes_failing == 0` | `test_capture_tools_with_fakes` in `tests/test_capture_devices.py`, which runs each with a fake tool on PATH; `test_missing_tool_exit_2`; `test_windows_gdigrab_window_argv`, which checks the argv for a titled window |
| T9 | Docs and examples: brand kit example (acme from CSS), capture plus `box:` example, README GIF committed and built by `build` | docs | M | T1, T2, T3, T4, T6, T7, T8 | SKILL.md, llms.txt, AGENTS.md, README.md | `docs_names_missing == 0` | `test_docs_name_every_registered_name` in `tests/test_docs.py`; `test_v04_examples_check_clean` |
| T10 | Agent eval v0.4: 5 prompts (brand kit from CSS, PDF-style guideline text into a theme, capture plus box callout, vertical short at scale, `frame` a screenshot) | evals | M | T9 | — | `eval_trials_passed_within_2_tries >= 4` | `test_eval_v04_results_meet_threshold` in `tests/test_evals.py` |

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies",
 "nodes": [
  {"id": "T1", "text": "T1\nBrand block"},
  {"id": "T2", "text": "T2\nBrand import"},
  {"id": "T3", "text": "T3\nScaling + knobs"},
  {"id": "T4", "text": "T4\nv0.3 fixes"},
  {"id": "T5", "text": "T5\nCapture web"},
  {"id": "T6", "text": "T6\nBox targets"},
  {"id": "T7", "text": "T7\nFrame"},
  {"id": "T8", "text": "T8\nCapture devices"},
  {"id": "T9", "text": "T9\nDocs"},
  {"id": "T10", "text": "T10\nEval"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T7", "to": "T2"},
  {"from": "T3", "to": "T4"},
  {"from": "T1", "to": "T6"},
  {"from": "T5", "to": "T6"},
  {"from": "T8", "to": "T7"},
  {"from": "T5", "to": "T8"},
  {"from": "T2", "to": "T9"},
  {"from": "T4", "to": "T9"},
  {"from": "T6", "to": "T9"},
  {"from": "T9", "to": "T10"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T1 | `brand_lock_defect_recall >= 1.0` | 1.0 (8 of 8 boards) | `uv run pytest tests/test_brand.py -q` | [HERE] | local | 2026-12-18 |
| T3 | `v01_frame_hash_diffs == 0` | 0 (18 passed) | `uv run pytest tests/test_scale.py -q` | [HERE] | local | 2026-12-18 |
| T4 | `fix_regressions_failing == 0` | 0 (5 passed; button forward/reverse seek diffs 0 over 120 frames) | `uv run pytest tests/test_fixes_v04.py -q` | [HERE] | local | 2026-12-18 |
| T5 | `capture_box_error_px <= 1` | 0 (14 passed; 6 boxes over 2 shots of the fixture page) | `uv run pytest tests/test_capture_web.py -q` | [HERE] | local | 2026-12-18 |
| T6 | `box_target_error_px <= 2` | 1.0 (5 passed; image element 0.25, window 0.48, device 1.0) | `uv run pytest tests/test_boxes.py -q` | [HERE] | local | 2026-12-18 |
| T7 | `frame_trim_error_px <= 2` | 0 (18 passed; macOS, Windows, GNOME and browser fixtures all 0 px; box target on a trimmed frame within 2 px) | `uv run pytest tests/test_framing.py -q` | [HERE] | local | 2026-12-18 |
| T8 | `capture_tool_fakes_failing == 0` | 0 (10 passed; 5 tool paths: adb, xcrun, screencapture, grim, ffmpeg gdigrab, plus import fallback and `--window` argv) | `uv run pytest tests/test_capture_devices.py -q` | [HERE] | local | 2026-12-18 |
| T2 | `brand_import_role_errors == 0` | 0 (11 passed; 5 fixture kits: CSS, DTCG, Tokens Studio, Tailwind, CSV; each written theme checks clean) | `uv run pytest tests/test_brand_import.py -q` | [HERE] | local | 2026-12-18 |
| T9 | `docs_names_missing == 0` | 0 (8 passed; README GIF 2,215,378 bytes, within the 5 MB `readme-gif` budget) | `uv run pytest tests/test_docs.py -q` | [HERE] | local | 2026-12-18 |
| T10 | `eval_trials_passed_within_2_tries >= 4` | 5/5 run 2 (trials 2, 4, 5 on try 1; 1 and 3 on try 2; run 1 was 3/5, root causes fixed here) | `uv run pytest tests/test_evals.py -q` | [HERE] | local | 2026-12-18 |

---

## Sign-off

- [ ] Plan approved by the owner
- [ ] Ready for execution

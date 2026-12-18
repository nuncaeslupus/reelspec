# Plan: reelspec v0.5 — explainer tools (motion primitives, connectors, flow, charts, people)

**Date**: 2026-12-18
**Specification**: `status/specification.md` (r7: section 4, *v0.5 recommendation*; section 5, *v0.5 contracts*; section 6, rows marked v0.5)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 1
**Status**: approved (2026-12-18, revision 1) — without annotations (the owner: "Ok, let's go")
**Revision log**:
- r1 — first draft, from spec r7 as approved 2026-12-18 (scope B, X1-a, X2-a, X3-a, X4-a; replicas stay in project files)

---

## Technical solution

### Architecture overview

v0.5 keeps the v0.2 canvas engine: elements and actions are registry entries with a Python
side (schema, defaults, `describe`) and a runtime side (drawing at time t). New motion
primitives live in a runtime tween module that every later element reuses, so charts,
connectors, groups and people get easing, colour tweens and rotation for free. The only
new Python stage is the `flow` layout, which turns nodes and edges into boxes and routes
before render, so `check` can report overlaps without a browser.

```
src/reelspec/
  actions_motion.py    animate, along, wipe-in/out, marquee, morph (registry entries)
  elements_connect.py  connector, group
  elements_chart.py    chart
  elements_people.py   person, hand, waveform, ripple
  flow_layout.py       layered layout (pure Python), flow element expansion
  assets/icons/        vendored Lucide subset (ISC) + manifest
  assets/people.yaml   figure parts and poses
runtime/
  tween.js             easing, cubic-bezier, steps, OKLab colour, property tweens
  actions/motion.js    animate, along, wipe, marquee, morph at t
  elements/connect.js  connector routing at t, group composition, clipping
  elements/chart.js    SVG chart drawing and reveals
  elements/people.js   person, hand, waveform, ripple, call screen
scripts/
  preflight.sh         change-scoped gate (ruff, mypy, selected pytest)
  ci_duration.py       median CI `check` job time from gh
```

### Data flow

Board → load and schema (new names) → `resolve` (theme, icons, people palette) → `flow`
expansion: `flow_layout.layout()` writes node and connector elements with fixed boxes →
static checks (`E-LAYOUT`, `E-TIMELINE` tween overlap) → page: each frame evaluates every
action from the timeline at t (tweens, path progress, marquee offset, reveal clips) →
browser checks (`W-CONTRAST` on shapes, clipped text) → encode, as in v0.4.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| repo | `src/reelspec/assets/icons/*.svg`, `LICENSES/lucide.txt` | CREATE | vendored icon subset and its licence |
| repo | `arsenal/config.toml` | UPDATE | `preflight-gate` set |
| project files | `reelspec/v0.5/replicas/` | CREATE | rewritten boards, contact sheets, scores (not in the repo, D-15) |
| repo | `evals/v0.5/` | CREATE | agent eval prompts and results |

### Technology choices

| Choice | Justification |
|--------|--------------|
| Own tween and easing code in the runtime | frame = f(t); no animation library with wall-clock time |
| Own layered layout in Python (X1-a) | deterministic, no dependency, `check` without a browser |
| Lucide icon subset (ISC) as SVG path data (X2-a) | permissive, matches the existing stroke icons |
| Own SVG people from parts (X2-a) | poses and mouth animate; theme colours |
| Own SVG charts (X3-a) | small, frame = f(t), no Chart.js/Vega |
| `pytest-xdist` (already used in CI) in the preflight gate | fast change-scoped runs |

### Out of scope

- MCP server, plugin API, drawspec `diagram` scene (v0.6, X4-a); audio.
- Other layout engines (drawspec, ELK); only `layout: layered`.
- Publishing replica boards as examples (D-15: project files; generic ones later, after review).

## Implementation tasks

Every feature task registers names in the shared registries (`actions.py`, `elements.py`,
`runtime/index.html`, the schema) and many edit `runtime/reelspec.js`, so they form one
chain; only T9 (pure Python layout) runs beside it. Every task that touches the runtime
also keeps `v01_frame_hash_diffs == 0` and `baseline_frame_hash_diffs == 0`, and every new
action or animated element has a reverse-seek test (`reverse_seek_diffs == 0`). Docs
(SKILL.md, llms.txt, AGENTS.md) change only in T15; `describe` text comes from the
registries in each task.

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | Fast gate and CI-time gate: `preflight-gate = "bash scripts/preflight.sh"` in `arsenal/config.toml` (ruff check + format check and mypy on changed files, `pytest -q -n auto` on changed tests plus `tests/selection.toml` mappings, whole suite on an empty list) and `scripts/ci_duration.py` as the CI-duration gate | ci | S | — | arsenal/config.toml, scripts/preflight.sh, scripts/ci_duration.py, tests/selection.toml, tests/test_ci.py | `preflight_selection_errors == 0` | `test_preflight_changed_test_file_runs_only_that_file` in `tests/test_ci.py` — a changed `tests/test_vars.py` makes the pytest argv name only that file; `test_preflight_runtime_file_change_selects_mapped_tests` — a changed `runtime/canvas.js` selects its mapped browser tests; `test_preflight_empty_change_list_runs_whole_suite` — no changed files gives the full `tests/` run; `test_ci_duration_three_runs_reports_median` — recorded `gh` JSON for 3 runs prints the median job minutes |
| T2 | Gap-study bugs and v0.4 follow-ups (R21): no crash on `title: 1` / `on: false` (schema finding), exit-then-entry shows the element again, thin `svg` draws, no false `counter` overflow, `terminal` fills vertical presets, `numbers` long label flagged on vertical | core, runtime, checks | M | T1 | model.py, runtime/reelspec.js, runtime/elements/basic.js, runtime/templates/terminal.js, checks/browser.py | `gap_bug_repros_failing == 0` | `test_schema_numeric_title_gives_e_schema_not_crash` in `tests/test_fixes_v05.py` — `title: 1` on a card yields `E-SCHEMA` at its pointer; `test_schema_bool_on_connector_row_gives_e_schema_not_crash`; `test_fade_in_after_initial_exit_makes_element_visible` — opacity is 1 after the later `fade-in`; `test_svg_four_px_tall_draws_pixels` — the gap bug board's 4 px line has non-background pixels; `test_counter_inside_frame_has_no_overflow_finding`; `test_terminal_vertical_preset_lines_fill_half_window`; `test_numbers_long_label_vertical_gives_e_overflow` |
| T3 | `check` gaps (R21): `W-CONTRAST` against the shape under the text; text clipped in `card` or `list` gives `E-OVERFLOW`; seeded corpus `examples/defects/v05/` | checks, runtime | M | T2 | checks/browser.py, runtime/reelspec.js | `check_gap_recall >= 1.0` | `test_contrast_text_on_low_contrast_shape_gives_w_contrast` in `tests/test_checks_v05.py` — light text on a light card over a dark bg is flagged; `test_card_third_row_clipped_gives_e_overflow`; `test_clean_examples_have_no_new_findings` — `false_positives == 0` on `examples/clean` |
| T4 | `animate` with property tweens (`at`, `size`, `fill`, `stroke`, `color`, `opacity`, `rotate`, `scale`) and easing (names, cubic-bezier lists, `steps(n)`) on every timed action; OKLab colour; overlapping tweens on one key give `E-TIMELINE` (R24) | runtime, core | M | T3 | actions.py, actions_motion.py, runtime/tween.js, runtime/actions/motion.js, runtime/index.html, runtime/reelspec.js, schema/storyboard.schema.json | `reverse_seek_diffs == 0` | `test_animate_rotate_30_at_end_measures_30_degrees` in `tests/test_motion_v05.py` — the computed transform at the end is 30°; `test_animate_fill_midpoint_is_oklab_mix`; `test_cubic_bezier_ease_matches_reference_curve` — progress within 0.01 of a reference table; `test_steps_four_ease_has_four_levels`; `test_overlapping_animate_same_key_gives_e_timeline`; `test_animate_reverse_seek_identical_frames` |
| T5 | `set` on text and shapes, `grow` with `axis` and `origin` on shapes, `bar`, `svg`, `image`, `card`; `dash`, `fill: none`, `fill: shimmer` (R25) | runtime, core | M | T4 | actions_basic.py, elements_basic.py, runtime/actions/basic.js, runtime/elements/basic.js, schema/storyboard.schema.json | `baseline_frame_hash_diffs == 0` | `test_grow_axis_x_origin_left_keeps_left_edge` in `tests/test_shapes_v05.py` — the left edge stays fixed while width grows; `test_set_text_on_text_element_changes_text_at_time`; `test_fill_none_shape_has_no_accent_fill`; `test_dash_shape_stroke_has_dasharray`; `test_shimmer_reverse_seek_identical_frames`; `test_v01_and_v04_baselines_unchanged` |
| T6 | `connector` element (ports, `route: straight/elbow/curve`, `dash`, `arrow`, `label`, `corner`) with endpoints from target boxes at t; `draw` grows it (R23) | runtime, core | M | T5 | elements.py, elements_connect.py, runtime/elements/connect.js, runtime/index.html, schema/storyboard.schema.json | `connector_endpoint_error_px <= 1` | `test_connector_elbow_ports_end_on_target_sides` in `tests/test_connector.py` — both ends are within 1 px of the named ports; `test_connector_follows_moving_target_at_time`; `test_connector_draw_half_shows_half_length`; `test_connector_unknown_port_gives_e_target`; `test_connector_reverse_seek_identical_frames` |
| T7 | `along` motion on a connector, `svg` path, polyline or circle, with lists of targets, `stagger`, `repeat`, `trail`, `rotate: auto` (R22) | runtime, core | M | T6 | actions_motion.py, runtime/actions/motion.js, schema/storyboard.schema.json | `along_position_error_px <= 1` | `test_along_connector_midway_is_path_midpoint` in `tests/test_along.py`; `test_along_stagger_list_offsets_start_times`; `test_along_circle_orbit_returns_to_start`; `test_along_rotate_auto_matches_tangent`; `test_along_reverse_seek_identical_frames` |
| T8 | `wipe-in`/`wipe-out` (left, right, top, bottom, radial); containers clip children; `modal scope:`; `group` with shared actions; `marquee` loop (R29, R30) | runtime, core | M | T7 | actions_motion.py, elements_connect.py, runtime/actions/motion.js, runtime/elements/connect.js, runtime/reelspec.js, schema/storyboard.schema.json | `reverse_seek_diffs == 0` | `test_wipe_in_left_half_reveals_left_half` in `tests/test_groups_masks.py`; `test_card_clips_child_outside_box`; `test_modal_scope_dims_only_container`; `test_group_fade_out_hides_every_item`; `test_marquee_wraps_after_one_span`; `test_group_marquee_reverse_seek_identical_frames` |
| T9 | Layered layout engine `flow_layout.layout()` (longest-path layers, 4 barycentre sweeps, lanes, `lr`/`tb`, orthogonal routes, per-node `at`), pure Python, 12-graph fixture set (R27, X1-a) | core | M | T1 | flow_layout.py, tests/fixtures/flow/ | `node_overlaps == 0` | `test_layout_fixture_graphs_have_no_overlaps` in `tests/test_flow_layout.py` — `node_overlaps == 0` and `edges_through_nodes == 0` on all 12 fixtures; `test_layout_sixteen_nodes_under_200_ms`; `test_layout_same_input_gives_same_output`; `test_layout_node_at_override_is_kept` |
| T10 | `flow` element: expands to node and connector elements from `flow_layout`, targetable node ids, `reveal: grow`, `E-LAYOUT` (R27) | core, runtime, checks | M | T8, T9 | elements.py, flow_layout.py, checks/static.py, schema/storyboard.schema.json | `e_layout_recall >= 1.0` | `test_flow_node_ids_are_targetable` in `tests/test_flow.py`; `test_flow_reveal_grow_node_appears_when_edge_finishes`; `test_flow_overlapping_overrides_give_e_layout`; `test_flow_reverse_seek_identical_frames` |
| T11 | `chart` element: `bar`, `column`, `line`, `area`, axes, labels, series, movable `ref` line, `tip` halo, `highlight`, `reveal: sweep` or `rise` with `stagger` (R26, X3-a) | runtime, core | M | T10 | elements.py, elements_chart.py, runtime/elements/chart.js, runtime/index.html, schema/storyboard.schema.json | `chart_value_error_px <= 1` | `test_chart_column_heights_match_data` in `tests/test_chart.py`; `test_chart_line_sweep_half_clips_at_half_width`; `test_chart_ref_line_animate_moves_line`; `test_chart_rise_stagger_bars_start_in_order`; `test_chart_reverse_seek_identical_frames` |
| T12 | Icons, people and hand: ~40 Lucide (ISC) icons with manifest and `LICENSES/lucide.txt`; `person` (5 poses, `talking`, palette); `hand` with cursor actions; a pose proofsheet for the owner (R28, X2-a) | assets, runtime, core | M | T11 | elements.py, elements_people.py, assets/icons/, assets/people.yaml, runtime/elements/people.js, runtime/index.html, schema/storyboard.schema.json, LICENSES/ | `unlicensed_assets == 0` | `test_every_vendored_icon_listed_in_licence_manifest` in `tests/test_people_icons.py`; `test_person_each_pose_renders_distinct_frame`; `test_person_talking_mouth_changes_with_time`; `test_hand_click_reaches_target_box`; `test_people_reverse_seek_identical_frames` |
| T13 | UI-kit gaps: `checklist style: select`, `table`, `stepper`, `search`, `type` on inputs, `connector-row` button, colours on `bubble` and markers, `card stack`, auto-sized card content, wrapping `popup` titles, `bg: plain` on every scene (R31) | runtime, core | M | T12 | elements_uikit.py, runtime/elements/uikit.js, runtime/reelspec.js, schema/storyboard.schema.json | `uikit_cases_failing == 0` | `test_checklist_select_ticks_without_strikethrough` in `tests/test_uikit_v05.py`; `test_table_rows_render_in_cells`; `test_type_on_search_field_shows_typed_text`; `test_popup_long_title_wraps_inside_box`; `test_bg_plain_title_scene_is_plain`; `test_uikit_v05_reverse_seek_identical_frames` |
| T14 | `waveform`, `ripple`, `frame-device screen: call`, and `morph` (box, radius, fill tween with content crossfade) (R32, R33) | runtime, core | M | T13 | elements_people.py, actions_motion.py, elements_frames.py, runtime/elements/people.js, runtime/actions/motion.js, schema/storyboard.schema.json | `reverse_seek_diffs == 0` | `test_waveform_level_zero_draws_flat_bars` in `tests/test_voice_morph.py`; `test_call_screen_timer_counts_with_time`; `test_morph_end_box_equals_target_box`; `test_morph_target_hidden_until_end`; `test_voice_morph_reverse_seek_identical_frames` |
| T15 | Skill and docs: `describe` for every v0.5 name, SKILL.md "explainers" loop within 400 lines (skill-workshop rules, or its checklist by hand recorded in the PR), llms.txt, AGENTS.md, generic v0.5 examples checked clean (R34) | docs | M | T14 | skills/reelspec/SKILL.md, llms.txt, AGENTS.md, README.md, examples/ | `skill_md_lines <= 400` | `test_docs_name_every_registered_name` in `tests/test_docs.py` — `docs_names_missing == 0`; `test_skill_md_under_400_lines`; `test_v05_examples_check_clean` |
| T16 | Replicas and agent eval v0.5: rewrite the 10 gap boards (`reelspec/v0.5-gap/boards/` P1–P8, G1, G2) with v0.5 tools into project files `reelspec/v0.5/replicas/`; contact sheets at the reference frame times; a cold reviewer scores them with the fixed rubric (scores and reasons committed in `evals/v0.5/closeness.json`); 5-prompt agent eval (flow with dots, growing chart, person-on-phone call, growing flowchart, UI dialog with checkboxes) (R34, success criteria) | evals | L | T15 | evals/v0.5/, tests/test_evals.py | `boards_scoring_4_plus >= 8` | `test_closeness_scores_meet_threshold` in `tests/test_evals.py` — at least 8 of 10 boards score `>= 4` and none below 3; `test_replica_boards_total_lines_at_most_800` — total `<= 800`, each `<= 120`; `test_replica_boards_have_no_faked_motion` — reviewer counts are 0; `test_eval_v05_results_meet_threshold` — `>= 4` of 5 pass `check` within 2 tries and score `>= 3`; `test_ci_check_job_median_at_most_15_min` — from `ci_duration.py` |

**Status legend**: ☐ not started · ◐ in progress · ☑ merged

**Merge order**: T1, then T2 → T3 → T4 → T5 → T6 → T7 → T8 with T9 in parallel, then T10 → T11 → T12 → T13 → T14 → T15 → T16. Before T16 starts, the owner gives a verdict on the T12 pose sheet.
**Branch pattern**: `claude/v05-T<N>-<slug>` from the default branch

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phases",
 "nodes": [
  {"id": "P1", "text": "Phase 1\nT1, T2, T9, T3, T4, T5, T6, T7"},
  {"id": "P2", "text": "Phase 2\nT8, T10, T11, T12, T13, T14, T15, T…"}
 ],
 "edges": [
  {"from": "P1", "to": "P2"}
 ]}
```

**Phase 1** — T1, T2, T9, T3, T4, T5, T6, T7

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 1",
 "nodes": [
  {"id": "T1", "text": "T1\nFast gate and CI-time gate: preflig…"},
  {"id": "T2", "text": "T2\nGap-study bugs and v0.4 follow-ups…"},
  {"id": "T9", "text": "T9\nLayered layout engine flowlayout.la…"},
  {"id": "T3", "text": "T3\ncheck gaps (R21): W-CONTRAST agains…"},
  {"id": "T4", "text": "T4\nanimate with property tweens (at, s…"},
  {"id": "T5", "text": "T5\nset on text and shapes, grow with a…"},
  {"id": "T6", "text": "T6\nconnector element (ports, route: st…"},
  {"id": "T7", "text": "T7\nalong motion on a connector, svg pa…"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T2", "to": "T3"},
  {"from": "T3", "to": "T4"},
  {"from": "T4", "to": "T5"},
  {"from": "T5", "to": "T6"},
  {"from": "T6", "to": "T7"},
  {"from": "T1", "to": "T9"}
 ]}
```

**Phase 2** — T8, T10, T11, T12, T13, T14, T15, T16 (with T7, T9 from earlier phases)

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 2",
 "nodes": [
  {"id": "T7", "text": "T7\nphase 1"},
  {"id": "T9", "text": "T9\nphase 1"},
  {"id": "T8", "text": "T8\nwipe-in/wipe-out (left, right, top,…"},
  {"id": "T10", "text": "T10\nflow element: expands to node and c…"},
  {"id": "T11", "text": "T11\nchart element: bar, column, line, a…"},
  {"id": "T12", "text": "T12\nIcons, people and hand: ~40 Lucide…"},
  {"id": "T13", "text": "T13\nUI-kit gaps: checklist style: selec…"},
  {"id": "T14", "text": "T14\nwaveform, ripple, frame-device scre…"},
  {"id": "T15", "text": "T15\nSkill and docs: describe for every…"},
  {"id": "T16", "text": "T16\nReplicas and agent eval v0.5: rewri…"}
 ],
 "edges": [
  {"from": "T7", "to": "T8"},
  {"from": "T8", "to": "T10"},
  {"from": "T9", "to": "T10"},
  {"from": "T10", "to": "T11"},
  {"from": "T11", "to": "T12"},
  {"from": "T12", "to": "T13"},
  {"from": "T13", "to": "T14"},
  {"from": "T14", "to": "T15"},
  {"from": "T15", "to": "T16"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T1 | `preflight_selection_errors == 0` | 0 (6 of 6 selection/CI-time tests; gate block 40 passed; `ci_check_job_minutes_median=12.88` live) | `uv run pytest tests/test_ci.py tests/test_vars.py -q` | PR 141 | local | 2026-12-18 |
| T2 | `gap_bug_repros_failing == 0` | 0 (7 of 7 in `tests/test_fixes_v05.py`; full suite 716 passed) | `uv run pytest tests/test_fixes_v05.py -q` | claude/v0.5-T2 | local | 2026-12-18 |
| T9 | `node_overlaps == 0` | 0 on all 12 fixtures (`edges_through_nodes == 0`; 16-node layout 0.2 ms; gate block 25 passed) | `uv run pytest tests/test_flow_layout.py -q` | PR 142 | local | 2026-12-18 |
| T3 | `check_gap_recall >= 1.0` | 1.0 (3 of 3 boards in `examples/defects/v05/`; `false_positives == 0` on `examples/clean`; 6 of 6 in `tests/test_checks_v05.py`; full suite 723 passed) | `uv run pytest tests/test_checks_v05.py -q` | claude/v0.5-T3 | local | 2026-12-18 |
| T4 | `reverse_seek_diffs == 0` | 0 of 27 frames (rotate end 30.000°; OKLab fill midpoint (140, 83, 162) vs reference within 1; bezier worst error 0.00000; gate block 7 passed; full suite 749 passed) | `uv run pytest tests/test_motion_v05.py -q` | claude/v0.5-T4 | local | 2026-12-18 |
| T5 | `baseline_frame_hash_diffs == 0` | 0 (346 frames of 3 v0.2–v0.4 boards vs `tests/baselines/v04_frame_hashes.json` from the T4 head; `v01_frame_hash_diffs = 0`; shimmer/grow/set `reverse_seek_diffs = 0` of 27; grow x/left left edge 100.00 → 100.00 px; gate block 7 passed; full suite 762 passed) | `uv run pytest tests/test_shapes_v05.py -q` | claude/v0.5-T5 | local | 2026-12-18 |
| T6 | `connector_endpoint_error_px <= 1` | 0.000 (worst end-to-port distance, page px, over elbow/straight/curve wires at 4 times with one target animated and one grown; `reverse_seek_diffs = 0` of 27; draw at p = 0.5 shows 0.50 of the length; gate block 5 passed; full suite 767 passed via fast_gate) | `uv run pytest tests/test_connector.py -q` | claude/v0.5-T6 | local | 2026-12-18 |
| T7 | `along_position_error_px <= 1` | 0.000 (worst centre-to-path distance, page px, over a connector whose end moves during the trip, a polyline, a circle arc and an `svg` path at 3 times; stagger offsets 0.7/0.4/0.1 within 1 px; orbit back at start after each pass; rotate: auto −45.0° on a 45° leg; `reverse_seek_diffs = 0` of 27 with trails, loop and stagger; gate block 6 passed; full suite 773 passed) | `uv run pytest tests/test_along.py -q` | claude/v0.5-T7 | local | 2026-12-18 |
| T8 | `reverse_seek_diffs == 0` | 0 of 27 frames (clipped marquee group, wipe-in right/radial, wipe-out bottom, group animate and fade-out, scoped modal pop-in; wipe-in left at p = 0.5 shows the left half only; marquee by −200 at 40 px/s back at its start after 5.0 s; scoped modal dims the card to half and leaves the page; group fade-out hides all 3 items; gate block 7 passed; full suite 780 passed) | `uv run pytest tests/test_groups_masks.py -q` | claude/v0.5-T8 | local | 2026-12-18 |
| T10 | `e_layout_recall >= 1.0` | 1.0 (4 of 4 seeded overrides: override onto a node, two overrides overlapping, an overridden node's route through a node, a tb lane override; pointer at the node; `false_positives = 0` on the 12 layout fixtures; reveal grow: node fades in at the end of the edge reaching it; `reverse_seek_diffs = 0` of 30; gate block 7 passed; full suite 798 passed via fast_gate) | `uv run pytest tests/test_flow.py -q` | claude/v0.5-T10 | local | 2026-12-18 |
| T14 | `reverse_seek_diffs == 0` | 0 of 27 frames (animated-level waveform, ripple, call screen, popup morphing into consent; waveform at level 0: 24 bars within 0.01 px; ripple same radii one period later; call timer 00:58 → 01:01 at 3.2 s; morph box at p = 0.999 within 0.406 px of the target, radius 40 px; mid-morph contents at 0.5/0.5; `to` hidden until the end; 6 of 6 tests; gate block 6 passed; full suite 806 passed via fast_gate) | `uv run pytest tests/test_voice_morph.py -q` | claude/v0.5-T14 | local | 2026-12-18 |
| T11 | `chart_value_error_px <= 1` | 0.000 (column, bar and a two-series column chart: every bar's drawn length and base against its value on the plot area; sweep at half time ends within 1 px of half the plot width; `c.ref` animate moves the ref line to 80 → 70 (halfway) → 60 within 1 px and back on reverse seek; rise with stagger 0.3: bar heights in order at 0.7 s; `reverse_seek_diffs = 0` of 26; gate block 5 passed; full suite 805 passed via fast_gate) | `uv run pytest tests/test_chart.py -q` | claude/v0.5-T11 | local | 2026-12-18 |
| T13 | `uikit_cases_failing == 0` | 0 (7 of 7 in `tests/test_uikit_v05.py`: select checklist ticks with no line-through (default still strikes), table cells 3 rows x 2 cols aligned with row 1 highlighted, `type` into `search` partial at mid and whole at end, 54-char popup title wraps inside a 300 px box, `bg: plain` title scene equals the theme bg at 4 spots with and without a board gradient, stacked card 2 layers and fitted under 200 px, `reverse_seek_diffs = 0` of 8 frames; gate block 7 passed; full suite 807 passed via fast_gate) | `uv run pytest tests/test_uikit_v05.py -q` | claude/v0.5-T13 | local | 2026-12-18 |
| T12 | `unlicensed_assets == 0` | 0 (44 Lucide 1.94.0 SVGs, each listed with its sha256 in `assets/icons/manifest.json`, ISC notice in `LICENSES/lucide.txt`; 5 poses give 5 distinct frames; talking mouth ry takes >= 3 values over 0.45 s; hand click tip-to-centre 0.00 px; reverse seek 0 of 30 frames differ; 44 of 44 SVGs and the licence byte-identical to the npm lucide-static 1.94.0 package; gate block 8 passed; full suite 813 passed via fast_gate) | `uv run pytest tests/test_people_icons.py -q` | claude/v0.5-T12 | local | 2026-12-18 |
| T15 | `skill_md_lines <= 400` | 372 (SKILL.md "Explainers" loop 24 lines; `docs_names_missing == 0` incl. `describe` for every registered name (`flow` and `chart` crashed before the `cli.py` boolean-schema fix); 3 of 3 `examples/explainers/` boards check clean with `--info`; skill-workshop validate: no new failures (1 pre-existing: missing evals/loading_verification.json); gate block 11 passed; fast gate 828 passed) | `uv run pytest tests/test_docs.py -q` | claude/v0.5-T15 | local | 2026-12-18 |
| T16 | `boards_scoring_4_plus >= 8` | NOT MET YET: builder self-score 9 of 10 at `>= 4` (G2 3.5; gap scores 1×4, 7×3, 1×2, 1×4) but no cold review ran; replica lines 699 (max P1 101; gap 1,263), faked-motion counts 0 by builder; agent eval v0.5 not run (no fresh agent could be spawned from the build session); `ci_check_job_minutes_median=8.62` | `uv run pytest tests/test_evals.py -q` (9 passed, 2 failing until `closeness.json` is cold and `results.json` exists) | claude/v0.5-T16 | linux container | 2026-12-18 |

---

## Sign-off

- [ ] Plan approved by the owner
- [ ] Ready for execution

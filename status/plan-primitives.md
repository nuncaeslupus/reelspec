# Plan: primitives for any type of video

**Date**: 2026-12-24
**Specification**: `status/spec-primitives.md` (r5)
**Author**: Claude, for Ivan
**Revision**: 2
**Status**: approved (2026-12-24, revision 2), without annotations
**Revision log**:
- r1: first draft
- r2: outlines in T1 and T10
- r2, corrected after approval: technical details an independent review found wrong

---

## Technical solution

### Architecture overview

Three groups, one release each. Group 1 (T1 to T6) gives every part the same settings, so that the parts built later are born with them. Group 2 (T7 to T14) adds shapes, charts, diagrams made of pieces, masks and particles. Group 3 (T15 to T19) adds camera, filters, maps, icons and people.

One pull request per task, in the order of the table. They change the same files, so they are not built in parallel. T1 is the exception: it is in the drawspec repository and can start at once. The rest starts when the last two parts of "Build reusable blocks and saved styles" are merged.

### Data flow

Board, then blocks expanded, then checked and resolved, then drawn. For a diagram, the resolve step asks drawspec for its pieces and turns each one into a reelspec shape with a name. From there it is animated like any other shape.

### State changes

None. Boards stay text files, and the format only gains keys.

### Technology choices

| Choice | Justification |
|---|---|
| drawspec's list of pieces, not its SVG | Each piece can then change shape, line width and value |
| Charts inside reelspec | They already grow and sweep there, and work without drawspec |
| Country borders from a public-domain source, simplified | No service to call at render time |

### What every task includes

- An example, a line in the help, and use inside a style's block.
- Its own checks: a wrong board that `check` must refuse.
- A short preview clip for the owner before merging, when something new can be seen.

### Out of scope

Sound, animation inside drawspec, real 3D, street maps. The READMEs and the demo video are their own task after group 3.

---

## Implementation tasks

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | drawspec: public list of pieces, `scene_document`, with `outline` and `grows_from`. Release 0.8.0 | drawspec | S | — | — | `kinds_equal_to_render == 50` | `test_scene_document_every_kind_emits_same_svg` in drawspec `tests/`: emitting the scene gives the bytes of `render_document`. `test_every_shape_has_outline`: also for shapes added later |
| T2 | First, the old-frame comparison covers every example and test board, with new boards for elements and actions none of them uses (boards the base revision lacks are skipped there), and room is made in the skill file. Then `repeat`, `stagger` and lists of targets on every action; `bounce`, `elastic` and strengths | timeline | M | — | schema | `actions_without_repeat_or_stagger == 0` | `test_frame_baselines_cover_every_element_and_action`: compared against the registry, so a new one without a board fails. `test_every_action_repeat_stagger_accepted_or_listed` in `tests/test_timing_settings.py`: a new action cannot forget them |
| T3 | `ease` on every element with a duration; line width on `callout`, `balloon`, `icon` and in `animate` | elements | M | T2 | schema | `timed_elements_without_ease == 0` | `test_every_timed_element_has_ease` in `tests/test_timing_settings.py`: checked over the whole registry |
| T4 | Appear in a direction with a hard or soft edge, any angle; grow and shrink from any side, on every element | actions | M | T3 | schema | `elements_without_soft_wipe == 0` | `test_soft_wipe_half_way_fades_along_angle` in `tests/test_directions.py`: opacity rises along the direction |
| T5 | Text: letter spacing, line height, outline, shadow, colour and weight per word | text | M | T4 | schema | `text_settings_measured_by_check == 5` | `test_wide_spacing_overflow_is_reported` in `tests/test_text_settings.py`: `check` counts the new size |
| T6 | Preview of group 1 for the owner, then release | release | S | T1, T5 | version | `old_boards_with_changed_frames == 0` | `test_v01_compat.py` and the old-frame comparison in CI |
| T7 | Free shapes: line, arc, polygon, star, own path; one outline turns into another | shapes | M | T6 | schema | `shape_kinds >= 7` | `test_morph_star_to_polygon_midway_is_between` in `tests/test_free_shapes.py`: no jump at either end |
| T8 | Text entrances and exits by word or line | text | M | T7 | schema | `text_entrances_without_word_and_line == 0` | `test_unit_word_order_and_final_frame` in `tests/test_text_units.py`: the last frame equals the still text |
| T9 | `chart`: pie, donut, scatter, stacked bars; values that change. The skill and help teach only `chart`; `growth` keeps working | chart | L | T8 | schema | `chart_kinds >= 7` | `test_chart_values_change_midway_between` in `tests/test_chart_kinds.py`: bars and numbers are between both states |
| T10 | `diagram` drawn from drawspec's pieces; each piece a target, with reveal, colours and hand-drawn look. `reelspec setup` installs drawspec 0.8.0; with 0.7.0 the old drawing is used; if the install fails, setup warns and goes on | diagram | L | T9 | schema | `kinds_revealed_by_piece >= 49` | `test_every_kind_reveals_by_piece` in `tests/test_diagram_pieces.py`: and old diagram boards keep their frames. `test_unknown_shape_animates_from_outline`: an invented shape is traced, appears and grows |
| T11 | A diagram turns into another: same names slide, new ones enter, missing ones leave | diagram | M | T10 | schema | `pieces_that_jump == 0` | `test_diagram_change_moves_matching_ids` in `tests/test_diagram_pieces.py`: a kept node is between both places |
| T12 | `mask`: any element inside a shape or a text | elements | M | T11 | schema | `masks_hiding_everything_unreported == 0` | `test_mask_outside_element_is_error` in `tests/test_masks.py`: an empty result is reported |
| T13 | `particles` (confetti, snow, smoke, sparks, wind), `shine`, `bang`, `countdown`; `name-caption` is the ready-made block `name-tag` | elements | M | T12 | schema | `renders_with_different_frames == 0` | `test_particles_same_seed_any_seek_order_same_frame` in `tests/test_particles.py` |
| T14 | Preview of group 2 for the owner, then release | release | S | T13 | version | `old_boards_with_changed_frames == 0` | The old-frame comparison in CI |
| T15 | Camera `rotate`, and `depth` per element | camera | M | T14 | schema | `depth_zero_frame_difference == 0` | `test_depth_near_moves_more_than_far` in `tests/test_depth.py` |
| T16 | `filter`, `blend` and colour gradients in shapes and text | elements | L | T15 | schema | `contrast_checked_over_filters == 1` | `test_text_over_bright_filter_is_reported` in `tests/test_filters.py` |
| T17 | `map`: world, continent or country, highlights, points and routes | elements | L | T16 | schema | `package_growth_total_mb <= 1` | `test_map_point_lands_in_its_country` in `tests/test_map.py` |
| T18 | The whole Lucide set, `emoji`, faces and more poses for `person` | elements | M | T17 | schema | `package_growth_total_mb <= 2` | `test_every_icon_name_draws` in `tests/test_people_icons.py` |
| T19 | Trial: 5 fresh agents, 5 kinds of video. Then the owner's OK and the release | trial | M | T18 | version, skill | `trials_passed >= 4` | Record of the five trials in `evals/primitives/` |

**Status legend**: ☐ not started · ◐ in progress · ☑ merged

**Merge order**: as in the table. T1 may merge at any time before T6.

### Merging and releases

The owner chose on 2026-12-24 to merge without asking each time: a pull request merges after green CI and a clear independent review, without asking each time. Anything new to look at is shown to the owner first. Each of the three releases needs the owner's OK, and so does drawspec 0.8.0. In drawspec, branch protection may ask the owner to press merge when CodeRabbit does not review.

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phases",
 "nodes": [
  {"id": "P1", "text": "Phase 1\nT1, T2, T3, T4, T5, T6, T7, T8, T9,…"},
  {"id": "P2", "text": "Phase 2\nT11, T12, T13, T14, T15, T16, T17,…"}
 ],
 "edges": [
  {"from": "P1", "to": "P2"}
 ]}
```

**Phase 1** — T1, T2, T3, T4, T5, T6, T7, T8, T9, T10

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 1",
 "nodes": [
  {"id": "T1", "text": "T1\ndrawspec: public list of pieces, sc…"},
  {"id": "T2", "text": "T2\nFirst, the old-frame comparison cov…"},
  {"id": "T3", "text": "T3\nease on every element with a durati…"},
  {"id": "T4", "text": "T4\nAppear in a direction with a hard o…"},
  {"id": "T5", "text": "T5\nText: letter spacing, line height,…"},
  {"id": "T6", "text": "T6\nPreview of group 1 for the owner, t…"},
  {"id": "T7", "text": "T7\nFree shapes: line, arc, polygon, st…"},
  {"id": "T8", "text": "T8\nText entrances and exits by word or…"},
  {"id": "T9", "text": "T9\nchart: pie, donut, scatter, stacked…"},
  {"id": "T10", "text": "T10\ndiagram drawn from drawspec's piece…"}
 ],
 "edges": [
  {"from": "T2", "to": "T3"},
  {"from": "T3", "to": "T4"},
  {"from": "T4", "to": "T5"},
  {"from": "T1", "to": "T6"},
  {"from": "T5", "to": "T6"},
  {"from": "T6", "to": "T7"},
  {"from": "T7", "to": "T8"},
  {"from": "T8", "to": "T9"},
  {"from": "T9", "to": "T10"}
 ]}
```

**Phase 2** — T11, T12, T13, T14, T15, T16, T17, T18, T19 (with T10 from earlier phases)

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 2",
 "nodes": [
  {"id": "T10", "text": "T10\nphase 1"},
  {"id": "T11", "text": "T11\nA diagram turns into another: same…"},
  {"id": "T12", "text": "T12\nmask: any element inside a shape or…"},
  {"id": "T13", "text": "T13\nparticles (confetti, snow, smoke, s…"},
  {"id": "T14", "text": "T14\nPreview of group 2 for the owner, t…"},
  {"id": "T15", "text": "T15\nCamera rotate, and depth per element"},
  {"id": "T16", "text": "T16\nfilter, blend and colour gradients…"},
  {"id": "T17", "text": "T17\nmap: world, continent or country, h…"},
  {"id": "T18", "text": "T18\nThe whole Lucide set, emoji, faces…"},
  {"id": "T19", "text": "T19\nTrial: 5 fresh agents, 5 kinds of v…"}
 ],
 "edges": [
  {"from": "T10", "to": "T11"},
  {"from": "T11", "to": "T12"},
  {"from": "T12", "to": "T13"},
  {"from": "T13", "to": "T14"},
  {"from": "T14", "to": "T15"},
  {"from": "T15", "to": "T16"},
  {"from": "T16", "to": "T17"},
  {"from": "T17", "to": "T18"},
  {"from": "T18", "to": "T19"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|

## Sign-off

- [x] Plan approved by the owner
- [ ] Access to the drawspec repository

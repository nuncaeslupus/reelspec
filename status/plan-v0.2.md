# Plan: reelspec v0.2 — canvas, elements, actions, skins, cursor, camera

**Date**: 2026-12-17
**Specification**: `status/specification.md` (section 5, *v0.2 contracts*; section 6, rows marked v0.2)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 2
**Status**: approved (2026-12-17, revision 2) — without annotations
**Revision log**:
- r1 — first draft, from spec r4 (milestone v0.2: R2 overlays, R4, R5, R6, R19) and the v0.1 code on main
- r2 — cold-review findings applied

---

## Technical solution

### Architecture overview

v0.2 grows the v0.1 split rather than replacing it: Python owns schema, registries,
resolution (themes, skins, fonts), timeline arithmetic and checks; the runtime page owns
drawing a frame for t and measuring. The canvas is one more scene kind, built by a
generic engine in the page; v0.1 templates keep their own JS (spec: *Templates and canvas
presets*), and four new templates are canvas presets expanded in Python.

```
src/reelspec/
  elements.py   registry: element name -> doc, schema fragment, default size, accepted actions
  actions.py    registry: action name -> doc, params schema, default dur
  canvas.py     "+s" timeline resolution, ids, overlay targets, canvas-preset expansion
  themes/       default.yaml, calm.yaml          (data)
  skins/        os.yaml, browsers.yaml, devices.yaml, terminals.yaml   (data)
  fonts.py      local / google: / system: resolution, cache, --offline
  checks/       static.py (+ E-DUP-ID, E-ACTION, E-TIMELINE, E-SKIN, E-THEME, E-FONT, W-MOTION-*),
                browser.py (+ W-CONTRAST, camera-aware E-FONT-MIN)
  presets/      steps.py, features.py, device.py, quote.py   (canvas presets)
runtime/
  canvas.js     element/action registries, timeline at t, easing, layout, camera, boxes(t)
  elements/*.js actions/*.js
```

### Data flow

board → `model.load` (schema incl. canvas, overlays; `E-SCHEMA`, `E-ELEMENT`) →
`resolve` (vars, theme name/file + `extends`, skins, fonts → data URLs; `E-THEME`,
`E-SKIN`, `E-FONT`, `E-ASSET`) → `canvas.expand` (canvas presets → canvas scenes; `"+s"` → absolute
seconds; ids; `E-DUP-ID`, `E-ACTION`, `E-TIMELINE`, `E-TARGET`) → static checks
(`W-MOTION-CUTS`, `W-FONT-UNEMBEDDED` as `info`) → page `load` (builds templates, canvases,
overlays) → `measure()` + `boxes(t)` → browser checks (`E-OVERFLOW`, `E-FONT-MIN` with
camera scale, `W-CONTRAST`, `W-MOTION-FAST`) → timeline → `seek(t)` per frame → encode.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| CLI | — | CREATE | output files only, as v0.1 |
| fonts | `~/.cache/reelspec/fonts/` | CREATE | downloaded Google Fonts (woff2), keyed by family, weights and file hash; safe to delete |
| fonts | `reelspec.fonts.lock` (beside the board) | CREATE | sha256 per `google:` font file; committed with the board |

### Technology choices

| Choice | Justification |
|--------|--------------|
| No new Python runtime dependency for Google Fonts | `urllib` against the CSS2 API with a woff2 user agent; cached; `--offline` |
| `fc-match` (fontconfig) for `system:` fonts on Linux, OS font dirs elsewhere | already present where Chromium runs; no font library needed |
| Plain JS registries (no bundler) | same as v0.1's templates |
| Fixed easing curves (cubic-bezier tables, closed-form spring) | keeps frame = f(t) (R18) |
| Skins and themes as YAML data | R6 "easy to extend"; reviewable; no vendor artwork |

### Out of scope

- Re-implementing the 13 v0.1 templates as canvas presets (v0.5, with the plugin API).
- R20 animated explainers and the `diagram` scene (v0.5, drawspec); `sparkline`, `chart`.
- Elements `qr`, `extension-popup`, `sparkle`, `model-badge`, `sticker`; action `genie` (v0.3).
- Vars resolvers, batch, i18n, GitHub Action (v0.3); captures, `frame`, `box:` targets (v0.4); MCP, plugin API (v0.5); audio.
- Any change to the v0.1 board format beyond additive fields (`version: 1` stays).

---

## Implementation tasks

| T# | Description | Service | Size | Depends | Gate | Tests |
|----|-------------|---------|------|---------|------|-------|
| T1 | Canvas model: schema keys `canvas` (elements, timeline) and scene-level `overlays` (spec *Schema changes*); registry machinery for elements and actions in Python (entries arrive with the runtime tasks; tests use fixture entries); one name space across templates, elements, actions, skins and themes, frame elements named `frame-<name>`; `"+s"` resolution; `scenes --kind`, `describe <any name>`; static `E-ELEMENT`, `E-DUP-ID`, `E-ACTION`, `E-TIMELINE` (entry past a fixed `dur`), `E-TARGET` for timeline targets; defect boards in `examples/defects/`; baselines from main committed: `tests/baselines/v01_frame_hashes.json` (every frame of `examples/readme-demo.yaml` and `examples/clean/*`) and `tests/baselines/v01_check.json` (their `check --json` output) | core | M | — | `canvas_static_defect_recall >= 1.0` | `test_canvas_defects_yield_exact_code_and_pointer` in `tests/test_canvas_model.py` — each canvas defect board yields exactly its code at its pointer; `test_relative_at_resolves_after_previous_end` — `"+0.2"` after an entry ending at 1.0 gives 1.2; `test_v01_boards_still_validate` — every v0.1 example and clean board validates unchanged; `test_names_unique_across_registries` — no name appears in two of the template, element, action, skin and theme registries; `test_v01_baselines_cover_every_example` in `tests/test_v01_compat.py` — the baseline files list every v0.1 example |
| T2 | Runtime canvas engine: `runtime/canvas.js` with element/action registries, timeline evaluated at t (no frame-to-frame state), easing curves, `at`/`in`/`%` layout, design-space letterbox, `boxes(t)`, `registry()`; scene `anim` = latest entry end; v0.1 templates untouched | runtime | M | T1 | `v01_frame_hash_diffs == 0` | `test_v01_examples_frame_hashes_unchanged` in `tests/test_v01_compat.py` — frame hashes of every v0.1 example equal the committed baseline (re-run in T3, T11, T14); `test_canvas_reverse_seek_identical_frames` in `tests/test_canvas_runtime.py` — a canvas board seeked forward then in reverse gives byte-identical frames; `test_python_and_js_registries_list_same_names` — `registry()` equals the Python element and action names; `test_canvas_anim_is_latest_entry_end` |
| T3 | Basic elements `text`, `image`, `svg`, `html`, `shape`, `icon`, `logo`, `kbd`; enter/exit actions (`fade`, `slide`, `pop`, `scale`, `blur`, `typewriter`, `draw`) and emphasis (`pulse`, `wiggle`, `glow`, `spotlight`); enter-first elements start hidden; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T2 | `element_action_pairs_failing_reverse_seek == 0` | `test_every_basic_element_action_pair_reverse_seeks` in `tests/test_elements_basic.py` — each accepted (element, action) pair renders identical frames forward and in reverse; `test_basic_elements_render_nonblank`; `test_enter_first_element_hidden_at_zero`; `test_python_and_js_registries_list_same_names` and `test_v01_examples_frame_hashes_unchanged` re-run |
| T4 | Overlays on any scene: annotation elements `arrow` (straight, curved, hand), `callout`, `balloon`, `highlight` (box, circle, marker, spotlight), `badge`, `footnote`, `cursor` (pointer, hand, touch; drawn and placed here, its actions in T10); targets by element id, region and template field pointer; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T3 | `overlay_anchor_error_px <= 2` | `test_overlay_anchors_on_template_field` in `tests/test_overlays.py` — a highlight on `/title/text` matches the measured box within 2 px; `test_cursor_overlay_on_template_scene` — a cursor overlay at a field pointer has its tip within 2 px of the field's centre; `test_overlay_unknown_target_reports_e_target`; `test_footnote_inside_safe_area`; `test_python_and_js_registries_list_same_names` re-run |
| T5 | Themes: schema changes `theme` as string (built-in name or file), `extends`, `motion`, `defaults.skin`, `defaults.loop` (spec *Schema changes*); built-in `default`, `calm`; `motion` block applied as action defaults; drawspec-compatible colour and font keys; `E-THEME` for an unknown theme or a theme file that does not load; `W-CONTRAST` in browser checks | core | M | T1 | `theme_defect_recall >= 1.0` | `test_theme_defects_yield_exact_code` in `tests/test_themes.py` — unknown theme, unknown `extends`, broken theme file and low-contrast boards yield `E-THEME`, `E-THEME`, `E-THEME`, `W-CONTRAST`; `test_theme_extends_merges_keys`; `test_motion_defaults_fill_missing_ease_and_dur`; `test_schema_accepts_v02_theme_and_defaults_keys` |
| T6 | Fonts: `google:Family[:weights]` downloaded once into the cache and pinned by sha256 in a committed `reelspec.fonts.lock` beside the board, `system:Family` via `fc-match`/OS dirs, local files as v0.1, all embedded; `--offline`; `E-FONT` (missing, or lock hash mismatch); `W-FONT-UNEMBEDDED` at the new `info` severity, shown only with `check --info` | core | M | T5 | `render_page_network_requests == 0` | `test_google_font_cached_and_embedded` in `tests/test_fonts.py` — a fixture font server is hit once across two renders and the page makes 0 requests; `test_font_lock_hash_mismatch_reports_e_font`; `test_offline_missing_font_reports_e_font`; `test_bare_family_is_info_shown_only_with_flag`; `test_v01_check_output_unchanged` in `tests/test_v01_compat.py` — `check --json` on every v0.1 example equals the committed baseline |
| T7 | Skins as data (`skins/*.yaml`: 6 OS × light/dark, 4 browsers, 5 devices, 2 terminals) and frame elements `frame-window`, `frame-browser`, `frame-device`, `frame-terminal`; `defaults.skin`; `E-SKIN` for unknown skins; generic controls only; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T4, T6 | `skins_failing_render == 0` | `test_every_skin_renders_its_frame` in `tests/test_skins.py` — each of the 23 skins renders a non-blank frame whose content box is reported by `boxes`; `test_unknown_skin_reports_e_skin`; `test_skin_files_have_no_embedded_images`; `test_python_and_js_registries_list_same_names` re-run |
| T8 | UI kit (R19): `composer`, `bubble`, `button`, `card`, `list`, `modal` (dimmed backdrop, small scale-in), `popup`, `consent`, `toast`, `checklist`, `connector-row`, `tooltip`; in-place actions `set`, `insert`, `remove`, `tick`, `show-tooltip`; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T7 | `uikit_components_failing_behaviour == 0` | `test_every_uikit_component_renders_and_changes_state` in `tests/test_uikit.py` — a component fails if its `describe` example renders blank or any in-place action it accepts leaves the frame after the action byte-identical to the frame before; `test_insert_slides_rows_and_reverse_seeks`; `test_modal_dims_backdrop`; `test_python_and_js_registries_list_same_names` re-run |
| T9 | AI and data elements: `prompt-box`, `agent-message` with `stream`, `thinking`, `tool-call`, `diff`, `file-tree`, `counter` with `count` (rolls), `bar` with `grow`; composer `send` turns text into a bubble; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T8 | `ai_data_pairs_failing_reverse_seek == 0` | `test_ai_and_data_pairs_reverse_seek` in `tests/test_elements_ai.py` — each accepted pair is identical forward and in reverse; `test_stream_shows_chars_by_cps` — at t the message shows `floor(cps × elapsed)` characters; `test_count_rolls_to_target_value`; `test_python_and_js_registries_list_same_names` re-run |
| T10 | Cursor actions on the T4 `cursor` element: `move`, `hover`, `click` (press state), `tap`, `swipe`, `type` (into target or last clicked field), `scroll` (panel content); eased deterministic paths; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T8 | `cursor_click_offset_px <= 2` | `test_cursor_tip_on_target_at_click` in `tests/test_cursor.py` — at each click the cursor tip is within 2 px of the target's centre; `test_type_fills_last_clicked_field`; `test_scroll_moves_panel_content`; `test_python_and_js_registries_list_same_names` re-run |
| T11 | Camera: `zoom-to`, `pan`, `follow`, `shake` (seeded) on `target: camera`; `boxes` and `measure()` report camera scale; `E-FONT-MIN` uses the smallest on-screen scale; owns the Python registry entry (schema fragment, accepted fields and actions, `describe` example) of each element and action it adds | runtime | M | T10 | `camera_target_center_error_px <= 2` | `test_zoom_to_centres_target` in `tests/test_camera.py` — after `zoom-to` the target's centre is within 2 px of the frame centre; `test_follow_tracks_cursor`; `test_zoomed_out_small_text_reports_font_min`; `test_python_and_js_registries_list_same_names` and `test_v01_examples_frame_hashes_unchanged` re-run |
| T12 | Motion checks, timeline conflicts and loop: `W-MOTION-FAST` (cursor/camera > 1.5 widths/s, moves < 0.25 s), `W-MOTION-CUTS` (> 1 cut/s in a 3 s window); `E-TIMELINE` for two entries driving the same property of one target at once (the property each action drives comes from its registry entry); `defaults.loop` returns to the first state or holds on the final card | core | S | T11 | `motion_misclassified_boards == 0` | `test_motion_defects_yield_exact_code` in `tests/test_motion.py` — seeded fast-cursor, fast-camera, cut-heavy and same-property-overlap boards yield `W-MOTION-FAST`, `W-MOTION-FAST`, `W-MOTION-CUTS`, `E-TIMELINE` (a missed code counts as misclassified); `test_clean_boards_have_no_motion_findings` — every board in `examples/clean/` (the v0.1 boards plus the canvas boards added in T2–T11) yields 0 motion and timeline findings (a finding counts as misclassified); `test_loop_last_frame_equals_first` |
| T13 | Canvas presets: templates defined as Python expansions to canvas scenes; new templates `steps`, `features`, `device`, `quote`; listed by `scenes` and in the schema | core | M | T7, T9 | `preset_templates_failing_check == 0` | `test_preset_templates_expand_and_check_clean` in `tests/test_canvas_presets.py` — each of the 4 examples expands to a canvas scene and `check` finds nothing; `test_preset_template_pointer_maps_to_source_field` — a finding inside an expanded scene points at the template field, not the generated element |
| T14 | Walkthrough example and docs: `blog-walkthrough` preset (1080×608), `examples/walkthrough.yaml` (composer typing, send, modal, consent, toast, cursor, camera in and out, loop, footnote, calm theme, Google font with its `reelspec.fonts.lock`); `example walkthrough`; SKILL.md, AGENTS.md, llms.txt list every element, action, skin, theme and new code | docs | M | T12, T13 | `walkthrough_check_findings == 0` | `test_walkthrough_checks_clean` in `tests/test_walkthrough.py` — `check --info` on the example reports 0 findings; `test_walkthrough_renders_gif_within_budget` — an 18 s ± 2 s GIF under 5 MB; `test_walkthrough_board_lines_at_most_70`; `test_docs_name_every_registered_name` in `tests/test_docs.py`; `test_v01_examples_frame_hashes_unchanged` re-run |
| T15 | Agent eval v0.2: `evals/v0.2/prompts.yaml` (5 canvas/walkthrough prompts), same runner and model id as v0.1, results in `evals/v0.2/results.json` | eval | M | T14 | `eval_trials_passed_within_2_tries >= 4` | `test_eval_v02_results_meet_threshold` in `tests/test_evals.py` — 5 trials recorded with prompt, model, board and tries; ≥ 4 pass within 2 tries; each board still passes `check` |

**Status legend**: ☐ not started · ◐ in progress · ☑ merged

**Merge order**: T1; then T2 and T5 (parallel); then T3 and T6; then T4; then T7 (frames after overlays and fonts, so overlays can target frame content and skins use embedded fonts); then T8; then T9 and T10; then T11 and T13; then T12; then T14; then T15

**Branch pattern**: `claude/v0.2-T<N>-<slug>` from the default branch

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies",
 "nodes": [
  {"id": "T1", "text": "T1\nCanvas model: schema keys canvas (e…"},
  {"id": "T2", "text": "T2\nRuntime canvas engine: runtime/canv…"},
  {"id": "T3", "text": "T3\nBasic elements text, image, svg, ht…"},
  {"id": "T4", "text": "T4\nOverlays on any scene: annotation e…"},
  {"id": "T5", "text": "T5\nThemes: schema changes theme as str…"},
  {"id": "T6", "text": "T6\nFonts: google:Family[:weights] down…"},
  {"id": "T7", "text": "T7\nSkins as data (skins/.yaml: 6 OS ×…"},
  {"id": "T8", "text": "T8\nUI kit (R19): composer, bubble, but…"},
  {"id": "T9", "text": "T9\nAI and data elements: prompt-box, a…"},
  {"id": "T10", "text": "T10\nCursor actions on the T4 cursor ele…"},
  {"id": "T11", "text": "T11\nCamera: zoom-to, pan, follow, shake…"},
  {"id": "T12", "text": "T12\nMotion checks, timeline conflicts a…"},
  {"id": "T13", "text": "T13\nCanvas presets: templates defined a…"},
  {"id": "T14", "text": "T14\nWalkthrough example and docs: blog-…"},
  {"id": "T15", "text": "T15\nAgent eval v0.2: evals/v0.2/prompts…"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T2", "to": "T3"},
  {"from": "T3", "to": "T4"},
  {"from": "T1", "to": "T5"},
  {"from": "T5", "to": "T6"},
  {"from": "T4", "to": "T7"},
  {"from": "T6", "to": "T7"},
  {"from": "T7", "to": "T8"},
  {"from": "T8", "to": "T9"},
  {"from": "T8", "to": "T10"},
  {"from": "T10", "to": "T11"},
  {"from": "T11", "to": "T12"},
  {"from": "T9", "to": "T13"},
  {"from": "T12", "to": "T14"},
  {"from": "T13", "to": "T14"},
  {"from": "T14", "to": "T15"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T1 | `canvas_static_defect_recall >= 1.0` | 1.0 (9/9 canvas defect boards, exact code and pointer) | `uv run pytest tests/test_canvas_model.py tests/test_v01_compat.py -q` | [HERE] | local | 2026-12-17 |
| T2 | `v01_frame_hash_diffs == 0` | 0 (1248/1248 frames of the 5 v0.1 examples equal the baseline) | `uv run pytest tests/test_canvas_runtime.py tests/test_v01_compat.py -q` | [HERE] | local | 2026-12-17 |
| T5 | `theme_defect_recall >= 1.0` | 1.0 (4/4 theme defect boards: E-THEME, E-THEME, E-THEME, W-CONTRAST, exact code and pointer) | `uv run pytest tests/test_themes.py -q` | [HERE] | local | 2026-12-17 |
| T6 | `render_page_network_requests == 0` | 0 (page requests in each of two renders of a `google:` font board; fixture font server hit once per file across both) | `uv run pytest tests/test_fonts.py tests/test_v01_compat.py -q` | [HERE] | local | 2026-12-17 |
| T3 | `element_action_pairs_failing_reverse_seek == 0` | 0 (0/116 accepted pairs of the 8 basic elements differ forward vs reverse or stay static) | `uv run pytest tests/test_elements_basic.py -q` | [HERE] | local | 2026-12-17 |
| T4 | `overlay_anchor_error_px <= 2` | 0.43 (max over 6 anchors: highlights on a template field, a canvas element and a region; pointer, hand and touch cursor tips on a field's centre) | `uv run pytest tests/test_overlays.py -q` | [HERE] | local | 2026-12-17 |
| T7 | `skins_failing_render == 0` | 0 (0/23 skins fail: each renders a non-blank frame whose content box `boxes` reports inside the frame, holding an `in` element) | `uv run pytest tests/test_skins.py -q` | [HERE] | local | 2026-12-17 |
| T8 | `uikit_components_failing_behaviour == 0` | 0 (0/12 UI kit components fail: each `describe` example renders non-blank, and each of their 19 accepted (component, in-place action) pairs changes the frame) | `uv run pytest tests/test_uikit.py -q` | [HERE] | local | 2026-12-17 |
| T10 | `cursor_click_offset_px <= 2` | 0.02 (max over 4 presses: clicks after moves to a canvas element id and a field pointer, a tap on a point, and an overlay cursor click on a template field) | `uv run pytest tests/test_cursor.py -q` | [HERE] | local | 2026-12-17 |
| T9 | `ai_data_pairs_failing_reverse_seek == 0` | 0 (0/127 accepted pairs of the 8 AI and data elements, plus composer `send`, differ forward vs reverse or stay static) | `uv run pytest tests/test_elements_ai.py -q` | [HERE] | local | 2026-12-17 |
| T11 | `camera_target_center_error_px <= 2` | 0.0002 (max over 4 camera moves: zoom-to an element id, a field pointer and a region, and a pan to an element; follow kept a moving cursor's tip within 0.0001 px of the frame centre) | `uv run pytest tests/test_camera.py -q` | [HERE] | local | 2026-12-17 |
| T13 | `preset_templates_failing_check == 0` | 0 (0/4 preset templates fail: `steps`, `features`, `device` and `quote` examples each expand to a schema-valid canvas scene and `check` reports 0 findings; findings on generated elements point at the template field) | `uv run pytest tests/test_canvas_presets.py -q` | [HERE] | local | 2026-12-17 |
| T12 | `motion_misclassified_boards == 0` | 0 (0/4 seeded motion boards miss their exact code and pointer: fast cursor and fast camera `W-MOTION-FAST`, cut-heavy `W-MOTION-CUTS`, same-property overlap `E-TIMELINE`; 0/5 `examples/clean/` boards, one of them a canvas cursor/camera board, yield a motion or timeline finding) | `uv run pytest tests/test_motion.py -q` | [HERE] | local | 2026-12-17 |
| T14 | `walkthrough_check_findings == 0` | 0 (`check --info --json` on `examples/walkthrough.yaml` reports 0 findings; its GIF renders 18.07 s, 1080x608, 2,635,172 bytes < 5 MB; board 44 lines; SKILL.md and llms.txt name all 117 registered names) | `uv run pytest tests/test_docs.py tests/test_walkthrough.py -q` | [HERE] | local | 2026-12-17 |
| T15 | `eval_trials_passed_within_2_tries >= 4` | 4 (trials 1, 2, 4, 5 pass within 2 tries; trial 3 fails on its own layout, E-OVERFLOW in a short tool-call box; run 1 before the fixes in this PR passed 2/5, recorded in results.json) | `uv run pytest tests/test_evals.py -q` | [HERE] | local | 2026-12-17 |

---

## Sign-off

- [ ] Plan approved by the owner
- [ ] Ready for execution

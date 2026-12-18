# Plan: reelspec v0.3 — live vars, batch, i18n, GitHub Action, reading-paced text

**Date**: 2026-12-17
**Specification**: `status/specification.md` (section 5, *v0.3 contracts*; section 6, rows marked v0.3)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 2
**Status**: approved (2026-12-17, revision 2) — without annotations (the owner: "Ok, let's go!", asking to add style variety)
**Revision log**:
- r1 — first draft, from the spec roadmap (v0.3: R8, R9, R10, R14), v0.2's deferred elements, and the owner's pacing feedback (2026-12-17)
- r2 — style variety added (T14–T17) at the owner's request with the approval; T12 and T13 extended

---

## Technical solution

### Architecture overview

v0.3 keeps the v0.2 split: Python resolves and checks, and the page draws a frame for t.
Variables, locales and batch rows are all resolved in Python before the page loads, so
the page still sees one fully concrete board. Reveal pacing is one runtime helper that
every template and the canvas `text` element share.

```
src/reelspec/
  vars.py        typed vars, precedence, formats, {{name}} / {{t.key}} / {{row.col}}
  resolvers/     registry + count, json, env (local) and gh, npm, pypi (network), cache
  batch.py       rows (csv/json/jsonl/yaml) -> per-row board; output names; report
  i18n.py        locales, i18n/<locale>.yaml, per-locale reading units
  build.py       input hash, manifest, changed-only rendering
  elements_extra.py  qr, extension-popup, sparkle, model-badge, sticker
runtime/
  reveal.js      word/line/type reveal of [data-read] blocks at t
  actions/genie.js
action.yml       composite GitHub Action
```

### Data flow

board → `model.load` → `vars.resolve` (sources by precedence; resolvers through the
cache; `E-VAR`, `E-VAR-TYPE`, `E-VAR-RESOLVE`) → `i18n.apply(locale)` (`E-I18N-KEY`) →
`resolve` / `canvas.expand` as in v0.2 → page `load` → `measure()` per locale (fit/shrink,
`E-OVERFLOW`, `I-SHRUNK`, `W-GLYPH-MISSING`) → timeline (anim + reveal + hold;
`W-STATIC-HOLD`) → `seek(t)` → encode. `batch` and `build` loop over this pipeline with
one browser session.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| resolvers | `.reelspec/cache.json` (beside the board) | CREATE | resolver results with fetch time; no secrets; safe to delete |
| build | `.reelspec/manifest.json` | CREATE | board → input hash → outputs; committed by the Action |
| fonts | `reelspec.fonts.lock` | UPDATE | Noto fallbacks for CJK, Arabic and emoji when a locale needs them |

### Technology choices

| Choice | Justification |
|--------|--------------|
| `segno` for QR matrices (BSD-3, pure Python) | correct QR encoding is subtle; small dependency, no native code |
| `urllib` for resolvers, no HTTP library | same as fonts in v0.2; allowlisted hosts, timeouts and size caps in one helper |
| Composite Action, not a Docker action | runs on the runner's Python and cache; no image to publish |
| Recorded HTTP fixtures in tests | CI never calls GitHub, npm or PyPI |

### Out of scope

- `init` (draft a board from a repo), captures, `frame`, `box:` targets (v0.4); MCP, plugin
  API, drawspec scene (v0.5); audio.
- Mirroring layouts for RTL (text direction only).
- Resolvers beyond the table in the spec (they come with the plugin API).

## Implementation tasks

| T# | Description | Service | Size | Depends | Gate | Tests |
|----|-------------|---------|------|---------|------|-------|
| T1 | Reading-paced text: `defaults.pace` (`reveal` default, `hold`), `defaults.reveal`, `defaults.hold`, scene `pace`; `runtime/reveal.js` for `[data-read]` blocks in every template and canvas `text`; timeline = anim + reveal + capped hold, typed words not counted twice; `W-STATIC-HOLD`; v0.1 baseline test renders with `pace: hold` | core, runtime | M | — | `max_static_hold_s <= 2.0` | `test_reveal_clean_examples_have_no_long_static_hold` in `tests/test_pacing.py`, which checks that every `examples/clean/` board and the walkthrough have their longest static span at most 2.0 s; `test_reveal_total_length_within_10_percent`, which checks that each clean example's length is within +10 % of its `hold` length; `test_pace_hold_matches_v02_frames`, which checks that `pace: hold` gives v0.2 frame hashes; `test_static_hold_warning_on_fixed_dur` |
| T2 | Typed vars: header `{value, from, type, format, fallback}`, precedence (`--var`, `--vars`, env, header, fallback), formats, list vars, `{{t.*}}` and `{{row.*}}` reserved; `E-VAR-TYPE`; defect boards | core | M | — | `var_defect_recall >= 1.0` | `test_var_defects_yield_exact_code_and_pointer` in `tests/test_vars.py`; `test_var_precedence_order`; `test_number_formats`, which checks `compact`, `grouped`, `percent` and `fixed:N`; `test_list_var_fills_items` |
| T3 | Resolver registry and cache: `count:`, `json:`, `env:`; `.reelspec/cache.json` with TTL; `--offline`; `E-VAR-RESOLVE`; `scenes --kind resolver`, `describe <resolver>`; path containment | core | M | T2 | `resolver_fixture_mismatches == 0` | `test_local_resolvers_match_fixtures` in `tests/test_resolvers.py`; `test_offline_uses_cache_or_fallback`; `test_file_resolver_refuses_outside_paths` |
| T4 | Network resolvers `gh:*`, `npm:*`, `pypi:version` through one HTTP helper (host allowlist, HTTPS, 10 s timeout, 1 MB cap, token only from `GITHUB_TOKEN`, redacted) with recorded fixtures | core | M | T3 | `network_hosts_outside_allowlist == 0` | `test_network_resolvers_match_recorded_responses` in `tests/test_resolvers_net.py`; `test_requests_stay_on_allowlisted_hosts`; `test_token_never_in_cache_or_findings` |
| T5 | `reelspec batch`: CSV/JSON/JSONL/YAML rows, `-o` templating, `E-BATCH-NAME`, `E-BATCH-DUP` before rendering, one browser session, per-row JSON report, exit 1 on any failure | core, cli | M | T2 | `batch_rows_wrong_output == 0` | `test_batch_fixture_rows` in `tests/test_batch.py`, which checks that a 4-row CSV with one bad row writes 3 outputs and reports 1 failure with its finding; `test_batch_duplicate_names_fail_before_render`; `test_all_row_formats_load` |
| T6 | i18n model: `locales`, `i18n/<locale>.yaml`, `{{t.key}}`, `--locale X/all`, output naming, `E-I18N-KEY`, `locale` on findings, per-locale reading units (CJK by characters) | core | M | T2 | `i18n_defect_recall >= 1.0` | `test_i18n_defects_yield_exact_code_pointer_locale` in `tests/test_i18n.py`; `test_cjk_reading_units`; `test_locale_all_output_names` |
| T7 | i18n in the browser: `check` measures every locale; `fit: shrink` down to the preset minimum (`I-SHRUNK`); RTL `dir`; Noto fallbacks pinned in the lock; `W-GLYPH-MISSING` | runtime, checks | L | T6, T1 | `locale_fit_misclassified == 0` | `test_locale_fit_corpus` in `tests/test_i18n_browser.py`, which checks that the seeded overflow, shrink and glyph boards in `es`, `de`, `ja` and `ar` give exactly their codes; `test_rtl_text_direction`; `test_shrink_never_below_min_size` |
| T8 | `reelspec build` with the input hash manifest, plus `action.yml` (composite, SHA-pinned, modes `commit`/`artifact`/`release`) and `docs/action.md` with the example workflow | cli, ci | M | T3, T5 | `unchanged_boards_rerendered == 0` | `test_build_skips_unchanged_boards` in `tests/test_build.py`; `test_hash_changes_with_asset_var_locale_version`; `test_action_yml_pins_every_uses_by_sha` |
| T9 | Elements `qr` (segno), `extension-popup`, `sparkle` (`burst`), `model-badge`, `sticker` (`stick`) | runtime, core | M | — | `element_action_pairs_failing_reverse_seek == 0` | `test_extra_elements_reverse_seek` in `tests/test_elements_extra.py`; `test_qr_matrix_matches_segno` |
| T10 | Action `genie` (24 strips, per-strip transform, to a point or element) | runtime | S | — | `genie_reverse_seek_diffs == 0` | `test_genie_reverse_seek` in `tests/test_genie.py`; `test_genie_ends_at_target_box` |
| T11 | Fix: `{html}` fields (`compare`, `window`, `chat` result) keep the author's inline styles (padding was lost in the compare scene) | runtime | S | — | `html_field_style_losses == 0` | `test_html_field_keeps_inline_padding` in `tests/test_templates_html.py` |
| T12 | Docs, skill and examples: SKILL.md and llms.txt name every new name and verb; examples `live-stars.yaml` (gh:stars), `batch/` (CSV), `i18n/` (en, es, ja, ar), `styles/` (at least 8 boards in different themes, backgrounds and layouts); README GIF rebuilt with reveal pacing | docs | M | T1, T4, T5, T7, T8, T9, T10, T11, T17 | `docs_names_missing == 0` | `test_docs_name_every_registered_name` in `tests/test_docs.py`; `test_v03_examples_check_clean` |
| T13 | Agent eval v0.3: 5 prompts (live stars badge, batch from CSV, 3-locale launch, a launch video "in a style unlike the defaults", extension popup), model claude-sonnet-5-5, ≤ 2 tries | evals | M | T12 | `eval_trials_passed_within_2_tries >= 4` | `test_eval_v03_results_meet_threshold` in `tests/test_evals.py` |
| T14 | Animated backgrounds: `bg` object `{type, colors, speed, seed, motion}` at board, scene and canvas level; at least 12 types (`solid`, `gradient`, `mesh`, `aurora`, `grid`, `dots`, `noise`, `blobs`, `waves`, `stripes`, `particles`, `bokeh`, `spotlight`, `image`), each f(t, seed); `describe bg:<type>`; size estimate counts background motion | runtime, core | L | — | `backgrounds_failing_reverse_seek == 0` | `test_backgrounds_reverse_seek` in `tests/test_backgrounds.py`, which checks that every type renders the same frame seeking forward and backward and is not blank; `test_static_background_frames_equal`, which checks that frames are equal with `motion: none`; `test_seed_changes_background` |
| T15 | Themes and motion: 10 new themes (`neon`, `paper`, `brutalist`, `retro-terminal`, `glass`, `playful`, `corporate`, `mono`, `sunset`, `blueprint`), each with palette, fonts (pinned `google:`), bg and default transition; motion profiles `soft`, `snappy`, `bouncy`, `typewriter`, `minimal` applied to template entrances and reveal; new transitions `push`, `iris`, `blinds`, `flip`, `zoom-blur`, `pixelate` | runtime, core | L | T14 | `min_theme_pair_distance >= 0.08` | `test_theme_stills_pairwise_distinct` in `tests/test_styles.py`, which checks the mean pixel distance at 160×90 between every pair of the 12 theme stills of one board; `test_every_theme_passes_contrast`; `test_new_transitions_reverse_seek` |
| T16 | Template layout variants: `layout:` with at least 2 variants for every v0.1 template (default unchanged; v0.1 hashes kept) | runtime | M | — | `template_layouts_failing_check == 0` | `test_every_layout_variant_checks_clean` in `tests/test_layouts.py`; `test_default_layout_keeps_v01_frames` |
| T17 | `style: auto` with `--seed` (default: hash of the title): deterministic pick of theme, background, transition and layouts, printed by `check --info`; `reelspec styles board.yaml -o sheet.png` renders the board in every theme | core, cli | S | T15, T16 | `auto_style_distinct_picks >= 8` | `test_auto_style_distinct_over_20_seeds` in `tests/test_styles.py`, which checks that 20 seeds give at least 8 distinct (theme, background) picks and that each seed is stable; `test_styles_sheet_has_every_theme` |

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phases",
 "nodes": [
  {"id": "P1", "text": "Phase 1\nT1, T2, T9, T10, T11, T14, T16, T3,…"},
  {"id": "P2", "text": "Phase 2\nT4, T7, T8, T17, T12, T13"}
 ],
 "edges": [
  {"from": "P1", "to": "P2"}
 ]}
```

**Phase 1** — T1, T2, T9, T10, T11, T14, T16, T3, T5, T6, T15

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 1",
 "nodes": [
  {"id": "T1", "text": "T1\nPacing"},
  {"id": "T2", "text": "T2\nVars"},
  {"id": "T9", "text": "T9\nElements"},
  {"id": "T10", "text": "T10\nGenie"},
  {"id": "T11", "text": "T11\nHTML fix"},
  {"id": "T14", "text": "T14\nBackgrounds"},
  {"id": "T16", "text": "T16\nLayouts"},
  {"id": "T3", "text": "T3\nLocal resolvers"},
  {"id": "T5", "text": "T5\nBatch"},
  {"id": "T6", "text": "T6\ni18n model"},
  {"id": "T15", "text": "T15\nThemes + motion"}
 ],
 "edges": [
  {"from": "T2", "to": "T3"},
  {"from": "T2", "to": "T5"},
  {"from": "T2", "to": "T6"},
  {"from": "T14", "to": "T15"}
 ]}
```

**Phase 2** — T4, T7, T8, T17, T12, T13 (with T1, T3, T5, T6, T9, T10, T11, T15, T16 from earlier phases)

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 2",
 "nodes": [
  {"id": "T1", "text": "T1\nPacing"},
  {"id": "T3", "text": "T3\nLocal resolvers"},
  {"id": "T5", "text": "T5\nBatch"},
  {"id": "T6", "text": "T6\ni18n model"},
  {"id": "T9", "text": "T9\nElements"},
  {"id": "T10", "text": "T10\nGenie"},
  {"id": "T11", "text": "T11\nHTML fix"},
  {"id": "T15", "text": "T15\nThemes + motion"},
  {"id": "T16", "text": "T16\nLayouts"},
  {"id": "T4", "text": "T4\nNet resolvers"},
  {"id": "T7", "text": "T7\ni18n browser"},
  {"id": "T8", "text": "T8\nBuild + Action"},
  {"id": "T17", "text": "T17\nStyle auto"},
  {"id": "T12", "text": "T12\nDocs"},
  {"id": "T13", "text": "T13\nEval"}
 ],
 "edges": [
  {"from": "T3", "to": "T4"},
  {"from": "T1", "to": "T7"},
  {"from": "T6", "to": "T7"},
  {"from": "T3", "to": "T8"},
  {"from": "T5", "to": "T8"},
  {"from": "T4", "to": "T12"},
  {"from": "T7", "to": "T12"},
  {"from": "T8", "to": "T12"},
  {"from": "T9", "to": "T12"},
  {"from": "T10", "to": "T12"},
  {"from": "T11", "to": "T12"},
  {"from": "T17", "to": "T12"},
  {"from": "T12", "to": "T13"},
  {"from": "T15", "to": "T17"},
  {"from": "T16", "to": "T17"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T9 | `element_action_pairs_failing_reverse_seek == 0` | 0 of 74 pairs | `uv run pytest tests/test_elements_extra.py -q` | [HERE] | local | 2026-12-17 |
| T1 | `max_static_hold_s <= 2.0` | 1.80 s (vars-blog; others 1.13–1.60; reveal totals ≤ hold +5.4 %) | `uv run pytest tests/test_pacing.py -q` | [HERE] | local | 2026-12-17 |
| T2 | `var_defect_recall >= 1.0` | 1.0 (11/11 boards in `examples/defects/vars/`) | `uv run pytest tests/test_vars.py -q` | [HERE] | local | 2026-12-17 |
| T10 | `genie_reverse_seek_diffs == 0` | 0 (30 frames, forward vs reverse seek, PNG hashes) | `uv run pytest tests/test_genie.py -q` | [HERE] | local | 2026-12-17 |
| T14 | `backgrounds_failing_reverse_seek == 0` | 0 (14 types; 13 tests pass) | `uv run pytest tests/test_backgrounds.py -q` | [HERE] | local | 2026-12-17 |
| T16 | `template_layouts_failing_check == 0` | 0 (29 variants of 13 templates check clean; 57 passed) | `uv run pytest tests/test_layouts.py -q` | [HERE] | local | 2026-12-17 |
| T11 | `html_field_style_losses == 0` | 0 (compare from+to, window, chat: padding 40px kept, text inset 40px) | `uv run pytest tests/test_templates_html.py -q` | [HERE] | local | 2026-12-17 |
| T15 | `min_theme_pair_distance >= 0.08` | 0.084 (retro-terminal vs mono; 12 themes, 66 pairs; 11 tests pass) | `uv run pytest tests/test_styles.py -q` | [HERE] | local | 2026-12-17 |
| T6 | `i18n_defect_recall >= 1.0` | 1.0 (7/7 boards in `examples/defects/i18n/`, code + pointer + locale; 22 tests pass) | `uv run pytest tests/test_i18n.py -q` | [HERE] | local | 2026-12-17 |
| T17 | `auto_style_distinct_picks >= 8` | 20 (distinct (theme, bg) over 20 seeds; each seed stable; 14 tests pass) | `uv run pytest tests/test_styles.py -q` | [HERE] | local | 2026-12-17 |
| T5 | `batch_rows_wrong_output == 0` | 0 (4-row CSV, 1 bad row: 3 GIFs frame-identical to single renders, 1 `E-VAR-TYPE` failure; 3 tests pass) | `uv run pytest tests/test_batch.py -q` | [HERE] | local | 2026-12-17 |
| T3 | `resolver_fixture_mismatches == 0` | 0 (10 fixtures for `count:`, `json:`, `env:`; 19 tests pass) | `uv run pytest tests/test_resolvers.py -q` | [HERE] | local | 2026-12-17 |
| T4 | `network_hosts_outside_allowlist == 0` | 0 (9 recorded requests over 7 network resolvers; 20 tests pass, no live network) | `uv run pytest tests/test_resolvers_net.py -q` | [HERE] | local | 2026-12-17 |
| T8 | `unchanged_boards_rerendered == 0` | 0 (2 boards, second build renders none; an edited board or a missing output renders that board alone; 3 tests pass) | `uv run pytest tests/test_build.py -q` | [HERE] | local | 2026-12-17 |
| T7 | `locale_fit_misclassified == 0` | 0 of 20 board-locale pairs (5 boards in `examples/defects/i18n-fit/` × es, de, ja, ar; 4 tests pass) | `uv run pytest tests/test_i18n_browser.py -q` | [HERE] | local | 2026-12-17 |
| T12 | `docs_names_missing == 0` | 0 (SKILL.md + llms.txt: every registered name, bg type, transition, profile, surface, layout; every finding code in SKILL.md; 14 v0.3 example boards check clean, 11 in `examples/styles/`; 6 tests pass) | `uv run pytest tests/test_docs.py -q` | [HERE] | local | 2026-12-17 |
| T13 | `eval_trials_passed_within_2_tries >= 4` | 5 (all 5 trials pass within 2 tries; trials 4 and 5 needed the second try) | `uv run pytest tests/test_evals.py -q` | [HERE] | local | 2026-12-18 |

---

## Sign-off

- [ ] Plan approved by the owner
- [ ] Ready for execution

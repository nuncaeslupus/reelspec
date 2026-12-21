# Plan: reelspec v0.6 — tunable looks, palettes, plugins and discovery

**Date**: 2026-12-21
**Specification**: `status/specification.md` (r8: section 4, *v0.6 recommendation*; section 5, *v0.6 contracts*; section 6, rows marked v0.6)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 1
**Status**: approved (2026-12-21, revision 1) — without annotations (the owner: "Ok, go on")
**Revision log**:
- r1 — first draft, from spec r8 as approved 2026-12-21 (Option A, Y1-a to Y5-a)

---

## Technical solution

### Architecture overview

A new look resolver sits where `theme.py` resolves themes today. It reads parts (palette,
type, background, surface, shape, motion, density) from three sources (built-in, project
folder, plugins) through one part registry, applies dials, and returns the flat theme the
runtime already reads. So most runtime code is untouched. Only backgrounds, skins and the
new `styles:` helper change in JS. The plugin API is the same registry made public. Built-ins
register through it. Discovery commands and MCP read the catalogue from that registry.

```
src/reelspec/
  palettes.py          OKLCH derivation, ramps, contrast, `palette from`
  palettes/*.yaml      16 built-in palettes
  look.py              resolve_look(): dials -> parts -> knobs -> flat theme; named looks
  parts.py             part registry, project folder + reelspec.toml loading, I-SHADOW
  plugins.py           public api (version 1), entry points, listed paths, E-PLUGIN
  typesets.py, typesets.yaml   10 pinned pairings
  themes/moods.yaml    16 mood themes with dial maps
  catalog.py           options / tune / new / looks
  mcp_server.py        stdio MCP over the CLI functions
runtime/
  backgrounds.js       common knobs + 8 new types
  styles.js            style_keys helper, variants
  elements/frames.js   skin knobs
```

### Data flow

Board → load → find `reelspec.toml` → load data parts and listed plugins → registry →
`resolve_look()` (dials, parts, knobs, scene overrides) → flat theme → static checks
(`E-PART`, `E-STYLE`, `E-PALETTE`, contrast in Python) → page: built-in scripts, then
plugin JS → frames as in v0.5.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| repo | `src/reelspec/palettes/`, `themes/moods.yaml`, `typesets.yaml` | CREATE | built-in parts |
| repo | `reelspec.fonts.lock` | UPDATE | type set fonts pinned |
| repo | `tests/fixtures/plugin_pkg/`, `tests/fixtures/project_parts/` | CREATE | openness fixtures |
| repo | `evals/v0.6/` | CREATE | look-change eval prompts and results |

### Technology choices

- OKLCH maths written in-house (about 60 lines, no new dependency), with conversions tested against reference values.
- MCP: the official `mcp` Python SDK as an optional extra (`reelspec[mcp]`), so the core install stays small.
- Entry points via `importlib.metadata` (standard library).

### Out of scope

Layout without coordinates, video media, story elements, the drawspec scene and issue #162
(all v0.7). Audio (D-3).

## Implementation tasks

Every task that touches the runtime or the theme resolver keeps
`baseline_frame_hash_diffs == 0` and `v01_frame_hash_diffs == 0`, and runs
`claude-arsenal/bin/fast_gate.sh` before each push. Docs (SKILL.md, llms.txt, AGENTS.md)
change only in T14, except that AGENTS.md lists new source files in the task that adds them
(docs test).

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | Palette engine: OKLCH, roles per tone, ramps, contrast fixes, colour references (role, ramp step, CSS), `E-PALETTE`, `reelspec palette from`; 16 built-in palettes | core | M | — | palettes.py, palettes/*.yaml, cli.py, tests/test_palettes.py | `contrast_failures == 0` | `test_palette_derive_all_builtins_both_tones_meet_contrast` in `tests/test_palettes.py`: every palette × tone gives ink/bg `>= 7`, dim/bg `>= 4.5`, accent/bg `>= 3`; `test_palette_ramp_step_reference_resolves` — `primary.300` resolves to a hex between 200 and 400 in L; `test_palette_from_two_colours_writes_valid_file` |
| T2 | Look resolver: `resolve_look()` with dials, parts and knob order; old 12 themes as named looks; scene overrides; `I-LOOK`, `E-PART` | core | L | T1 | look.py, theme.py, model.py, tests/test_look.py | `baseline_frame_hash_diffs == 0` | `test_look_old_theme_names_resolve_identical_to_v05` — the flat theme of each old name equals the v0.5 output key by key; `test_look_override_order_scene_beats_board`; `test_look_unknown_knob_gives_e_part_with_pointer` |
| T3 | Part registry and project folder: `reelspec.toml` discovery, data parts for every kind, `I-SHADOW`, safe YAML only | core | M | T2 | parts.py, look.py, tests/test_parts.py, tests/fixtures/project_parts/ | `fixture_data_parts_missing == 0` | `test_parts_project_folder_palette_and_theme_resolve`; `test_parts_project_name_shadows_builtin_gives_i_shadow`; `test_parts_unlisted_python_file_never_imported` |
| T4 | `fixture_plugin_names_missing == 0` | `fixture_plugin_names_missing == 0` (7 kinds from `tests/fixtures/plugin_pkg/ticketing`); test_plugins 3 passed; full suite 876 passed (fast_gate) | `uv run pytest tests/test_plugins.py -q` | 79c407d (base, T3) | linux, Python 3.13, uv | 2026-12-21 |
| T4 | Plugin API v1: `reelspec_plugin(api)`, entry points and listed paths, JS injection after built-ins, built-ins registered through the api, `Element.style_keys` and `measure`, `E-PLUGIN` | core, runtime | L | T3 | plugins.py, elements.py, actions.py, runtime.py, runtime/reelspec.js, tests/test_plugins.py, tests/fixtures/plugin_pkg/ | `fixture_plugin_names_missing == 0` | `test_plugin_fixture_element_in_scenes_describe_and_renders`; `test_plugin_name_clash_gives_e_plugin_with_paths`; `test_plugin_api_version_mismatch_gives_e_plugin` |
| T5 | Background knobs (common set) and 8 new types; palette roles and ramp steps in `colors` | runtime | L | T2 | backgrounds.py, runtime/backgrounds.js, tests/test_backgrounds_v06.py | `reverse_seek_diffs == 0` | `test_backgrounds_count_at_least_22_each_with_4_knobs`; `test_background_radial_center_moves_brightest_pixel` — the brightest pixel follows `center` within 2 px; `test_backgrounds_new_types_reverse_seek_equal` |
| T6 | Type sets: 10 pairings pinned in the lock, `type` part with `set`, `scale`, `weight`, per-role override | core | M | T2 | typesets.py, typesets.yaml, fonts.py, reelspec.fonts.lock, tests/test_typesets.py | `typesets_unpinned == 0` | `test_typesets_every_file_pinned_by_sha256`; `test_type_scale_changes_heading_size_proportionally` |
| T7 | Surface, shape, density and motion parts with knobs; dial maps (`tone`, `contrast`, `energy`, `roundness`, `density`, `depth`, `texture`) | core, runtime | M | T3 | look.py, styles.py, runtime/styles.js, tests/test_dials.py | `dial_monotonic_failures == 0` | `test_dial_energy_raises_motion_speed_monotonically`; `test_dial_roundness_zero_and_one_give_radius_bounds` |
| T8 | `styles:` and `class:`, variants, specificity, `E-STYLE`; style keys declared on built-in elements | core, runtime | M | T4, T7 | styles.py, schema, runtime/styles.js, elements_*.py, tests/test_styles_v06.py | `e_style_recall >= 1.0` | `test_styles_class_beats_type_and_id_beats_class`; `test_styles_unknown_key_gives_e_style_with_allowed_keys`; `test_styles_card_radius_24_renders_rounded`; `test_styles_fill_color_font_and_shadow_none_reach_the_page` |
| T9 | Skin knobs (radius, shadow, border, titlebar, controls, role colours) and a user skin fixture (classic desktop window from data only) | runtime | M | T8, T3 | skins/*.yaml, runtime/elements/frames.js, tests/test_skins_v06.py, tests/fixtures/project_parts/skins/ | `skin_knobs_min >= 4` | `test_skins_every_builtin_exposes_four_knobs`; `test_user_skin_bevel_titlebar_renders_from_data` |
| T10 | 16 mood themes with doc, tags, parts and dial maps; preview sheet to the owner before merge | core | L | T5, T6, T7 | themes/moods.yaml, tests/test_moods.py | `theme_variant_distance_min >= 0.08` | `test_moods_pairwise_distance_at_least_0_08`; `test_moods_two_dial_variants_differ_from_base_and_each_other` (≤ 6 dial lines each) |
| T11 | Contrast matrix: every theme × palette × tone, in Python, in CI | ci | S | T10, T1 | tests/test_matrix.py | `contrast_failures == 0` | `test_matrix_every_theme_palette_tone_passes_contrast` |
| T12 | Discovery: catalogue metadata, `options`, `options --json`, `tune`, `new`, `looks` | core | L | T9, T10, T4 | catalog.py, cli.py, tests/test_catalog.py | `options_tokens <= 2500` | `test_options_full_catalogue_under_2500_tokens`; `test_tune_board_under_600_tokens_lists_three_alternatives_per_part`; `test_new_palette_skeleton_passes_check` |
| T13 | `mcp_tools_failing == 0` | `mcp_tools_failing = 0` (11/11 contract tools listed; 5 discovery tools equal their CLI verb's stdout, `list_options` equals `options --json`, `validate_storyboard` returns the `check --json` findings with `E-VAR`, `scaffold` writes a part, 3 render tools write their files; a real stdio client gets `list_scenes` byte-equal to `scenes --kind theme`; without the `mcp` package `reelspec mcp` exits 2 with the install hint); test_mcp 8 passed; full suite 950 passed (fast_gate) | `uv run pytest tests/test_mcp.py -q` | cda81ea (base, T12) | linux, Python 3.13, uv, mcp 2.4.0 | 2026-12-21 |
| T13 | MCP server (`reelspec mcp`, optional extra) over the CLI functions | core | M | T12 | mcp_server.py, pyproject.toml, tests/test_mcp.py | `mcp_tools_failing == 0` | `test_mcp_list_options_matches_cli_json`; `test_mcp_validate_storyboard_returns_findings` |
| T14 | Skill and docs: tuning menu rule, "I don't like it" loop, brand-colour question, plugin how-to; README and llms.txt | docs | M | T13 | skills/reelspec/SKILL.md, llms.txt, AGENTS.md, README.md | `skill_md_lines <= 400` | `test_docs_every_new_command_named` in `tests/test_docs.py` |
| T15 | Openness end to end: a fixture pip package and the project folder add a theme, palette, background, skin, preset, element and action; all of them show in `scenes`, `describe`, `options` and `check`, and render | core | M | T12 | tests/test_openness.py, tests/fixtures/ | `fixture_parts_missing == 0` | `test_openness_every_kind_listed_checked_and_rendered` |
| T16 | Look-change agent eval: 5 prompts, skill only and then MCP only, with a cold reviewer checking knob names against `options --json` | eval | M | T14, T15 | evals/v0.6/ | `look_eval_passes >= 4` | manual: eval results and the cold verdict committed |

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phases",
 "nodes": [
  {"id": "P1", "text": "Phase 1\nT1, T2, T3, T5, T6, T4, T7, T8"},
  {"id": "P2", "text": "Phase 2\nT10, T9, T11, T12, T13, T15, T14, T…"}
 ],
 "edges": [
  {"from": "P1", "to": "P2"}
 ]}
```

**Phase 1** — T1, T2, T3, T5, T6, T4, T7, T8

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 1",
 "nodes": [
  {"id": "T1", "text": "T1\nPalettes"},
  {"id": "T2", "text": "T2\nLook resolver"},
  {"id": "T3", "text": "T3\nProject parts"},
  {"id": "T5", "text": "T5\nBackgrounds"},
  {"id": "T6", "text": "T6\nType sets"},
  {"id": "T4", "text": "T4\nPlugin API"},
  {"id": "T7", "text": "T7\nDials"},
  {"id": "T8", "text": "T8\nstyles:"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T2", "to": "T3"},
  {"from": "T3", "to": "T4"},
  {"from": "T2", "to": "T5"},
  {"from": "T2", "to": "T6"},
  {"from": "T3", "to": "T7"},
  {"from": "T4", "to": "T8"},
  {"from": "T7", "to": "T8"}
 ]}
```

**Phase 2** — T10, T9, T11, T12, T13, T15, T14, T16 (with T5, T6, T7, T8 from earlier phases)

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies — phase 2",
 "nodes": [
  {"id": "T5", "text": "T5\nphase 1"},
  {"id": "T6", "text": "T6\nphase 1"},
  {"id": "T7", "text": "T7\nphase 1"},
  {"id": "T8", "text": "T8\nphase 1"},
  {"id": "T10", "text": "T10\nMood themes"},
  {"id": "T9", "text": "T9\nSkins"},
  {"id": "T11", "text": "T11\nContrast matrix"},
  {"id": "T12", "text": "T12\nDiscovery"},
  {"id": "T13", "text": "T13\nMCP"},
  {"id": "T15", "text": "T15\nOpenness"},
  {"id": "T14", "text": "T14\nSkill, docs"},
  {"id": "T16", "text": "T16\nAgent eval"}
 ],
 "edges": [
  {"from": "T8", "to": "T9"},
  {"from": "T5", "to": "T10"},
  {"from": "T6", "to": "T10"},
  {"from": "T7", "to": "T10"},
  {"from": "T10", "to": "T11"},
  {"from": "T9", "to": "T12"},
  {"from": "T10", "to": "T12"},
  {"from": "T12", "to": "T13"},
  {"from": "T13", "to": "T14"},
  {"from": "T12", "to": "T15"},
  {"from": "T14", "to": "T16"},
  {"from": "T15", "to": "T16"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T1 | `contrast_failures == 0` | `contrast_failures == 0` (17 palettes × 2 tones; 10 passed) | `uv run pytest tests/test_palettes.py -q` | 3b730e3 (base) | linux, Python 3.11, uv | 2026-12-21 |
| T2 | `baseline_frame_hash_diffs == 0` | `baseline_frame_hash_diffs = 0`, `v01_frame_hash_diffs = 0`; 12 old theme names equal their v0.5 flat theme (3 forms each); test_look 7 passed; full suite 868 passed | `uv run pytest tests/test_look.py tests/test_shapes_v05.py -q` | 96db0ce (base, T1) | linux, Python 3.13, uv | 2026-12-21 |
| T3 | `fixture_data_parts_missing == 0` | `fixture_data_parts_missing == 0` (8 kinds in `tests/fixtures/project_parts/`); test_parts 5 passed; full suite 873 passed (fast_gate) | `uv run pytest tests/test_parts.py -q` | fc47eec (base, T2) | linux, Python 3.13, uv | 2026-12-21 |
| T5 | `reverse_seek_diffs == 0` | `reverse_seek_diffs = 0` (8 new types); 22 types, each with >= 9 documented knobs; radial brightest pixel within 2 px of `center`; JS ramp step within 2/255 of `palettes.ramp`; full suite 875 passed (baseline and v0.1 frame hashes unchanged) | `uv run pytest tests/test_backgrounds_v06.py -q` | fc47eec (base, T2) | linux, Python 3.13, uv | 2026-12-21 |
| T6 | `typesets_unpinned == 0` | `typesets_unpinned = 0` (10 sets, 19 font specs, 101 faces pinned by sha256); heading at scale 1.3 measures 1.3× (±0.01); test_typesets 6 passed | `uv run pytest tests/test_typesets.py -q` | fc47eec (base, T2) | linux, Python 3.13, uv | 2026-12-21 |
| T7 | `dial_monotonic_failures == 0` | `dial_monotonic_failures = 0` (6 mapped dials, 9 knob paths, over 5 steps or each enum value); energy 0→1 gives motion speed 0.7→1.6 and page entrance progress rising; roundness 0/1 give radius 0/32 px drawn; test_dials 4 passed; full suite 877 passed (fast_gate) | `uv run pytest tests/test_dials.py -q` | 79c407d (base, T3) | linux, Python 3.13, uv | 2026-12-21 |
| T8 | `e_style_recall >= 1.0` | `e_style_recall = 1.00` (19/19 wrong styles give `E-STYLE` at their own pointer: unknown key by type, class, id, variant, scene, own `style:`; unknown variant, type selector, style part; bad radius and shadow; CSS-injecting or unknown fill, color, font and shadow values; a key the matched element does not take; a non-mapping `style:`); card `radius: 24` draws 24 px; `fill: red, shadow: none` draws a red, shadowless card; test_styles_v06 4 passed; full suite 900 passed (fast_gate) | `uv run pytest tests/test_styles_v06.py -q` | 3322ecd (base, T7) | linux, Python 3.13, uv | 2026-12-21 |
| T9 | `skin_knobs_min >= 4` | `skin_knobs_min = 7` (23 built-in skins; window/terminal 7, browser 7, device 8 knobs, each with type, range or enum, default and doc); 4 knobs set on every built-in resolve clean and reach `_skin`; radius 0, shadow none, border 3 and titlebar 44 drawn; user `classic-desktop` skin (project data only) draws bevels, gradient title bar and square controls; 15/15 CSS-injecting or out-of-range knobs give `E-STYLE` at their pointer, a bad project skin `E-PART`; frames.js drops unsafe values Python missed; test_skins_v06 20 passed; full suite 920 passed (fast_gate) | `uv run pytest tests/test_skins_v06.py -q` | 4f454e9 (base, T8) | linux, Python 3.13, uv | 2026-12-21 |
| T10 | `theme_variant_distance_min >= 0.08` | `theme_variant_distance_min = 0.103` (technical; 16 moods × 2 dial variants: `tone` flipped, `texture` at the far end, 1 dial line each); mood pairs min 0.088 (warm, natural); all 26 registered themes pairwise min 0.082 (unchanged v0.5 pair default/retro-terminal); no W-CONTRAST on any mood; test_moods 4 passed; full suite 900 passed; preview sheet `moods-sheet.png` for the owner | `uv run pytest tests/test_moods.py -q` | 142e52c (base, T7) | linux, Python 3.13, uv | 2026-12-21 |
| T11 | `contrast_failures == 0` | `contrast_failures == 0` (26 themes × 17 palettes × 2 tones = 884 looks; 10 text pairs each: ink and dim on bg and panel ≥ 4.5, white on userBubble ≥ 4.5, accent and accent2 on bg ≥ 3, code k/s/n on panel ≥ 4.5); the measure flags an `ink #eee` on `bg #fff` roles override; computed in Python, 2.6 s; test_matrix 2 passed | `uv run pytest tests/test_matrix.py -q` | ce19964 (base, T10) | linux, Python 3.13, uv | 2026-12-21 |
| T12 | `options_tokens <= 2500` | `options_tokens = 2266` (whole catalogue, 108 lines, 9061 chars; estimate = max(chars/4, words+punctuation)); `tune_tokens = 238` with 3 alternatives per part (theme, palette, type, background, surface, motion) and 3 dial moves; `new` scaffolds of all 7 kinds load clean, resolve and list with their project source, `new palette` passes `check`; `looks` sheet 2 themes × 2 dial values; test_catalog 15 passed; full suite 942 passed (fast_gate) | `uv run pytest tests/test_catalog.py -q` | ce19964 (base, T10) | linux, Python 3.13, uv | 2026-12-21 |
| T14 | `skill_md_lines <= 400` | `skill_md_lines = 399` (was 391: a Look section with parts, dials, `styles:`, the three look rules (brand colours first, tuning menu, "I don't like it") and own parts and plugins, paid for by tightening capture, brand kits, template size, findings and tips); `docs_v06_names_missing = 0` (6 look verbs, 7 `new` kinds, 8 parts, 6 mapped dials, 6 finding codes in SKILL.md and llms.txt, verbs in README, 11 MCP tools in llms.txt and AGENTS.md); 3 duplicate AGENTS.md rows and 1 duplicate findings row removed; skill-workshop validator: no new failures; test_docs 12 passed | `uv run pytest tests/test_docs.py -q` | 50540ab (base, T13) | linux, Python 3.13, uv | 2026-12-21 |
| T15 | `fixture_parts_missing == 0` | `fixture_parts_missing == 0` (11 outside parts × `scenes --kind`, `describe`, `options --json`, `check --info`: project theme `brand` extending project theme `brand-base`, palette, type set, background `tide`, skin, preset `brand-square`; pip package `openkit` via entry point: element `seal`, action `sway`, background `starfield`, preset); board renders a 480×480 GIF from the project preset with 0 page requests, the plugin background draws through `register.background`, a project background resolves by name; gaps closed: project type sets, presets and background names resolve, `scenes --kind` gains palette/type/background/preset; theme/skin data parsed once per process (test 68 s → 4.6 s); test_openness 1 passed; full suite 956 passed (fast_gate) | `uv run pytest tests/test_openness.py -q` | 50540ab (base, T13) | linux, Python 3.13, uv | 2026-12-21 |
| T16 | `look_eval_passes >= 4` | 5 of 5 (skill only; cold judge checked 3+ tuning levels, 1+ add-your-own, names against `options --json`, `check` exit 0; MCP-only run not done: no MCP client for eval agents) | `evals/v0.6/results.md` | claude/v0.6-T16 | local | 2026-12-21 |

---

## Sign-off

- [x] Plan approved by the owner (2026-12-21)
- [x] Ready for execution

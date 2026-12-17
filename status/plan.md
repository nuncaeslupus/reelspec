# Plan: reelspec v0.1 — format, runtime port, check, still, sheet, skill

**Date**: 2026-12-17
**Specification**: `status/specification.md`
**Author**: project owner (decisions), Claude (draft)
**Revision**: 1
**Status**: approved (2026-12-17, revision 1) — without annotations
**Revision log**:
- r1 — first draft, from spec r4 (milestone v0.1); cold-review findings applied

---

## Technical solution

### Architecture overview

A Python package `reelspec` (src layout, uv, typed) wraps a JS runtime page. Python owns
loading, schema validation, presets, static checks, timeline, CLI and encoding. The page
(`runtime/`, ported from promo.cjs) owns drawing a frame for time t and measuring text.
Playwright for Python drives the page; ffmpeg encodes. The skill (`skills/reelspec/`)
teaches agents the verbs.

```
src/reelspec/
  cli.py        verbs: scenes, describe, schema, example, check, still, sheet, render
  model.py      load YAML/JSON, version check, findings type
  schema/       storyboard.schema.json (+ one fragment per template)
  templates.py  registry: name -> schema fragment, docs line, default animation time
  presets.yaml  presets data (source + verified per entry)
  resolve.py    vars, asset inlining (data URLs), fonts
  timeline.py   durations (reading time + animation), transitions, scene starts
  checks/       static.py (no browser), browser.py (uses measure())
  runtime.py    Playwright session: load, seek, measure, screenshot
  encode.py     ffmpeg MP4 / GIF
  sheet.py      contact sheet
runtime/        index.html, reelspec.js, templates/*.js, base.css
examples/       reference README demo + seeded-defect corpus
skills/reelspec/SKILL.md, AGENTS.md, llms.txt
```

### Data flow

board file → `model.load` (schema, `E-SCHEMA`) → `resolve` (vars, assets, fonts;
`E-VAR`, `E-ASSET`) → `checks.static` (`E-LENGTH`, `E-TARGET`) →
page `load` + `measure` → `checks.browser` (`E-OVERFLOW`, `E-FONT-MIN`, `E-SAFE-AREA`;
`E-RUNTIME` on a page exception) → `timeline` (`W-READING-TIME`, then `E-SIZE-BUDGET`
from the total length) → for each frame `seek(t)` + JPEG screenshot → `encode`.
`still` and `sheet` stop after one seek per frame they need.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| CLI | — | CREATE | output files only (`.gif`, `.mp4`, `.png`); frames in a temp dir, deleted after encoding |

### Technology choices

| Choice | Justification |
|--------|--------------|
| Python ≥ 3.11, uv, ruff, mypy, pytest | D-8: same toolchain as drawspec |
| `playwright` (Python), pinned | drives the JS page; one browser for drawing and measuring |
| `jsonschema` | schema validation with JSON pointers in errors, as drawspec |
| `pyyaml` (safe_load) | YAML boards and presets |
| `Pillow` | contact sheet assembly |
| ffmpeg (system) | encoding, as promo.cjs does |
| Plain JS runtime (no bundler) | promo.cjs already works this way; nothing to build |

### Out of scope

- Canvas engine, elements, actions, skins, cursor, camera (v0.2).
- Resolvers, batch, i18n files, GitHub Action (v0.3); v0.1 has `--var` only and one locale.
- Captures and `frame` (v0.4); MCP, plugin API, drawspec scene (v0.5); audio.
- Removing promo.cjs or touching claude-arsenal (D-7).

---

## Implementation tasks

| T# | Description | Service | Size | Depends | Gate | Tests |
|----|-------------|---------|------|---------|------|-------|
| T1 | Package scaffold: pyproject (uv, ruff, mypy, pytest), `reelspec` CLI entry with `--version`, CI job `check` runs lint + types + tests | core | S | — | `ci_check_failures == 0` | `test_cli_version_prints_package_version` in `tests/test_cli.py` — `reelspec --version` prints the pyproject version and exits 0 |
| T2 | Storyboard model: load YAML/JSON, `version` check, findings type `{pointer, code, severity, message}`, JSON Schema for header + 13 v0.1 templates, template registry | core | M | T1 | `schema_errors_without_pointer == 0` | `test_load_invalid_field_reports_pointer_and_code` in `tests/test_model.py` — each invalid-corpus board yields `E-SCHEMA` with the exact pointer; `test_load_unknown_version_reports_e_version` — `version: 2` gives `E-VERSION` |
| T3 | Presets file: README GIF/MP4, GitHub social card, YouTube, Shorts, Reels, TikTok, X, LinkedIn, Instagram 1:1 and 4:5, Product Hunt, Chrome Web Store, Firefox AMO, App Store preview, Google Play, blog 1200×675 / 1360 / square; sizes verified against current platform docs | core | M | T1 | `presets_missing_source == 0` | `test_presets_every_entry_has_source_and_verified` in `tests/test_presets.py` — every preset has size, fps, budget, safe area, `source` URL and `verified` date |
| T4 | Runtime page port: `runtime/` from promo.cjs, templates renamed per D-6, transitions `cut` / `fade` / `slide` / `zoom` / `wipe`, API `load` (returns each scene's animation time) / `seek` / `measure`; fonts and assets inlined by `resolve.py`; no wall-clock or unseeded randomness | runtime | L | T2 | `nondeterministic_frames == 0` | `test_runtime_same_board_gives_identical_frames` in `tests/test_runtime.py` — two seeks of every scene at 4 times each produce byte-identical screenshots; `test_runtime_every_template_renders_nonblank` — a still of each of the 13 templates differs from the background (promo.cjs parity smoke) |
| T5 | Timeline: computed `dur` from reading time (`pace_wpm`) + the page's animation time, transition overlaps, scene starts; `W-READING-TIME` when a fixed `dur` is shorter than reading time plus animation time | core | S | T4 | `timeline_test_failures == 0` | `test_timeline_omitted_dur_uses_reading_time` in `tests/test_timeline.py` — a 30-word title at 180 wpm gets ≥ 10 s plus its animation time |
| T6 | `still` and `render`: Playwright session steps the clock, JPEG frames, ffmpeg MP4 + GIF at preset fps and GIF width, temp dir cleaned; `--force`, `--preset`, `--format`; JS exceptions as `E-RUNTIME` | core | M | T5, T3, T10 | `reference_gif_bytes <= 5000000` | `test_render_reference_example_gif_within_budget` in `tests/test_render.py` — the reference board renders a GIF of 800 px width under 5 MB; `test_render_twice_gives_identical_frame_hashes` — two full renders of the reference board give the same per-frame hashes (criterion 2); `test_size_estimate_within_30pct_of_real_gif` — `E-SIZE-BUDGET`'s estimate is within 30 % of the real GIF; `test_still_writes_png_of_requested_size`; `test_render_preset_and_format_flags` — `--preset` and `--format mp4` change the outputs; `test_render_stops_on_errors_unless_force` |
| T7 | `sheet`: one PNG with a tile per scene at its mid time, labelled with scene index and template | core | S | T6, T10 | `sheet_png_bytes <= 300000` | `test_sheet_reference_example_under_300kb` in `tests/test_sheet.py` — sheet of the reference board has one tile per scene and is ≤ 300 KB |
| T8 | Static checks: `E-ASSET`, `E-VAR`, `E-TARGET`, `E-LENGTH`, `E-SIZE-BUDGET` (estimate from preset, scene count, fps); owns the corpora `examples/defects/` (one board per code, browser codes and `W-READING-TIME` included) and `examples/clean/` | core | M | T3, T5, T10 | `static_check_recall >= 1.0` | `test_static_checks_find_every_seeded_defect` in `tests/test_checks_static.py` — each defect board yields exactly its code; `test_static_checks_clean_examples_no_findings` |
| T9 | Browser checks via `measure()`: `E-OVERFLOW`, `E-FONT-MIN` at output width, `E-SAFE-AREA`, `W-READING-TIME`; `check` verb with text and `--json` output, exit 0/1/2 | core | M | T4, T8 | `check_false_positives == 0` | `test_browser_checks_find_every_seeded_defect` in `tests/test_checks_browser.py` — recall 1.0 on the corpus; `test_check_clean_examples_exit_zero` — no findings on clean examples |
| T10 | Agent verbs `scenes`, `describe` (JSON with `--json`: fields, types, defaults), `schema`, `example`; reference README example `examples/readme-demo.yaml` (5 scenes, templates only), written early so T6–T9 measure it | core | S | T2 | `reference_storyboard_lines <= 40` | `test_reference_example_is_short_and_clean` in `tests/test_examples.py` — the reference board has ≤ 40 lines and `check` finds nothing; `test_describe_unknown_template_exits_2` |
| T11 | Skill `skills/reelspec/SKILL.md`, `AGENTS.md`, `llms.txt`, README usage section; verb and tool names as R13 | docs | S | T7, T9, T10 | `skill_verbs_missing == 0` | `test_skill_mentions_every_cli_verb` in `tests/test_docs.py` — every CLI verb appears in SKILL.md and llms.txt |
| T12 | Agent eval: `evals/v0.1/prompts.yaml` (5 fixed prompts), `evals/run_eval.py` (fixed model id, fresh agent with only the skill, up to 2 tries against `check`), results in `evals/v0.1/results.json` | eval | M | T11 | `eval_trials_passed_within_2_tries >= 4` | `test_eval_results_meet_threshold` in `tests/test_evals.py` — results list 5 trials with prompt, model, board and try count, and ≥ 4 passed within 2 tries; each recorded board still passes `check` |

**Status legend**: ☐ not started · ◐ in progress · ☑ merged

**Merge order**: T1; then T2 and T3 (parallel); then T4 and T10; then T5; then T6 and T8; then T7 and T9; then T11; then T12

**Deferred**: the success criterion "each locale of an i18n example is measured in the browser" lands with i18n in v0.3; v0.1 measures the single default locale (the board's first `locales` entry, else `en`), set in each browser finding's `locale`; per-locale in v0.3.
**Branch pattern**: `claude/v0.1-T<N>-<slug>` from the default branch

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies",
 "nodes": [
  {"id": "T1", "text": "T1\nPackage scaffold: pyproject (uv, ru…"},
  {"id": "T2", "text": "T2\nStoryboard model: load YAML/JSON, v…"},
  {"id": "T3", "text": "T3\nPresets file: README GIF/MP4, GitHu…"},
  {"id": "T4", "text": "T4\nRuntime page port: runtime/ from pr…"},
  {"id": "T5", "text": "T5\nTimeline: computed dur from reading…"},
  {"id": "T6", "text": "T6\nstill and render: Playwright sessio…"},
  {"id": "T7", "text": "T7\nsheet: one PNG with a tile per scen…"},
  {"id": "T8", "text": "T8\nStatic checks: E-ASSET, E-VAR, E-TA…"},
  {"id": "T9", "text": "T9\nBrowser checks via measure(): E-OVE…"},
  {"id": "T10", "text": "T10\nAgent verbs scenes, describe (JSON…"},
  {"id": "T11", "text": "T11\nSkill skills/reelspec/SKILL.md, AGE…"},
  {"id": "T12", "text": "T12\nAgent eval: evals/v0.1/prompts.yaml…"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T1", "to": "T3"},
  {"from": "T2", "to": "T4"},
  {"from": "T4", "to": "T5"},
  {"from": "T3", "to": "T6"},
  {"from": "T5", "to": "T6"},
  {"from": "T10", "to": "T6"},
  {"from": "T6", "to": "T7"},
  {"from": "T3", "to": "T8"},
  {"from": "T5", "to": "T8"},
  {"from": "T10", "to": "T8"},
  {"from": "T8", "to": "T9"},
  {"from": "T2", "to": "T10"},
  {"from": "T7", "to": "T11"},
  {"from": "T9", "to": "T11"},
  {"from": "T11", "to": "T12"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T1 | `ci_check_failures == 0` | 0 (ruff, ruff format, mypy, pytest 1 passed, node --check) | `uv run ruff check . && uv run mypy src && uv run pytest -q` | [HERE] | local | 2026-12-17 |
| T2 | `schema_errors_without_pointer == 0` | 0 (17 invalid boards in `examples/invalid/`, each one finding at its exact pointer; 25 passed) | `uv run pytest tests/test_model.py -q` | [HERE] | local | 2026-12-17 |
| T3 | `presets_missing_source == 0` | 0 (22 presets, all with `source` + `verified`; pytest 3 passed) | `uv run pytest tests/test_presets.py -q` | [HERE] | local | 2026-12-17 |
| T4 | `nondeterministic_frames == 0` | 0 (52 frames: 13 templates × 4 times, re-seeked in reverse order, byte-identical JPEG; 5 repeat runs; all 13 templates nonblank; pytest 8 passed) | `uv run pytest tests/test_runtime.py -q` | [HERE] | local | 2026-12-17 |
| T10 | `reference_storyboard_lines <= 40` | 32 (5 scenes, preset readme-gif, `model.validate` finds nothing; 9 passed) | `uv run pytest tests/test_examples.py -q` | [HERE] | local | 2026-12-17 |
| T5 | `timeline_test_failures == 0` | 0 (8 passed: 30-word title at 180 wpm gets 10.0 s reading + anim; W-READING-TIME at `/scenes/i/dur`; page durs/starts/total equal Python's exactly) | `uv run pytest tests/test_timeline.py -q` | [HERE] | local | 2026-12-17 |
| T8 | `static_check_recall >= 1.0` | 1.0 (8/8 static-defect boards in `examples/defects/` yield exactly their code and pointer; 0 findings on 4 clean boards and on the 4 browser-code boards; 19 passed) | `uv run pytest tests/test_checks_static.py -q` | [HERE] | local | 2026-12-17 |
| T6 | `reference_gif_bytes <= 5000000` | 1349113 (reference board, 451 frames at 15 fps, 800x450 GIF; two renders give identical per-frame hashes; estimate within 30 %; 13 passed) | `uv run pytest tests/test_render.py -q` | [HERE] | local | 2026-12-17 |
| T7 | `sheet_png_bytes <= 300000` | 116708 (reference board, 5 tiles at mid times, 4-column grid, 480 px tiles, 256-colour PNG 1960x612; sheet in 1.6 s; 5 passed) | `uv run pytest tests/test_sheet.py -q` | [HERE] | local | 2026-12-17 |
| T9 | `check_false_positives == 0` | 0 (`check` finds nothing on 4 clean boards; recall 1.0: 13/13 defect boards, static and browser, yield exactly their code and pointer, terminal lines clipped by their panel included; E-SAFE-AREA on the text extent; one finding per pointer and code; E-FONT-MIN floor 12 px at output width; 25 passed) | `uv run pytest tests/test_checks_browser.py -q` | [HERE] | local | 2026-12-17 |
| T11 | `skill_verbs_missing == 0` | 0 (8 argparse verbs, each as `reelspec <verb>` in SKILL.md and llms.txt; SKILL.md also names all 13 templates, 12 finding codes, 22 presets; llms.txt local links all exist; 3 passed) | `uv run pytest tests/test_docs.py -q` | [HERE] | local | 2026-12-17 |
| T12 | `eval_trials_passed_within_2_tries >= 4` | 4 (5 trials, model claude-sonnet-5-5; trial 4 failed on undocumented board data shape) | `uv run python evals/run_eval.py evals/v0.1` | [HERE] | local | 2026-12-17 |

---

## Sign-off

- [ ] Plan approved by the owner
- [ ] Ready for execution

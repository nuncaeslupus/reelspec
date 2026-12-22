# Plan: reelspec v0.7 — layout without coordinates, media, stories and diagrams

**Date**: 2026-12-21
**Specification**: `status/specification.md` (r9: section 4, *v0.6 recommendation*, R47–R51; section 5, *v0.7 contracts*; section 6, rows marked v0.7)
**Author**: project owner (decisions), Claude (draft)
**Revision**: 1
**Status**: approved (2026-12-21, revision 1) — without annotations (the owner: "Ok, go on")
**Revision log**:
- r1 — first draft, from spec r8 (R47–R51, split A) and the r9 contracts; T8 uses a drawspec `data-id` change (owner's choice)

---

## Technical solution

### Architecture overview

Layout runs in the runtime page. A new `runtime/layout.js` turns containers into CSS
flex and grid boxes, reads the boxes back, places related elements, and freezes every box
once per scene before the first seek, so the canvas engine keeps drawing from fixed boxes
as today. Python only normalises the board (`items:` → `in:`), checks relations statically
and reads the boxes back through `measure()`. Media adds an ffmpeg extract step to
`resolve` (the cache v0.2 uses for fonts). Story elements and the diagram element are
plugin-API elements, like the built-ins since v0.6.

```
src/reelspec/
  layout.py            items -> in, slots, relation graph, E-LAYOUT, --boxes
  media.py             path resolution (board dir, project media/), ffprobe, extract cache, E-MEDIA
  elements_story.py    kpi, growth, timeline, quote, team, logo-wall, feature-grid, before-after, cta
  elements_diagram.py  drawspec bridge (optional extra), node boxes, E-DIAGRAM
runtime/
  layout.js            containers, relations, freeze
  elements/media.js    video frames, fit/focal/kenburns/tint (images too)
  elements/story.js    story elements
  elements/diagram.js  SVG + reveal masks
examples/stories/      4 example boards
```

### Data flow

Board → load (`items:` flattened, slots) → static checks (`E-LAYOUT`, `E-MEDIA`,
`E-DIAGRAM`) → resolve (fonts, media frames, diagram SVG and node boxes) → page: layout
pass at t = 0 with final content → boxes frozen → browser checks (`E-OVERFLOW`,
`W-OVERLAP`, `W-CROWDED`) → frames as in v0.6.

### State changes

| Service | Database | Change | Description |
|---------|----------|--------|-------------|
| repo | `tests/fixtures/layout/` | CREATE | 12 layout boards with expected boxes |
| repo | `tests/fixtures/media/` | CREATE | tiny clips and images (≤ 1 s, 160×90) |
| repo | `examples/stories/` | CREATE | 4 presentation boards |
| repo | `pyproject.toml` | UPDATE | `drawspec` optional extra, pinned |
| repo | `evals/v0.7/` | CREATE | story agent eval |
| cache | `~/.cache/reelspec/media/` | CREATE | extracted frames, keyed by hash |

### Technology choices

- CSS flex and grid in Chromium for layout: no layout engine in Python, and text is
  measured where it is drawn.
- ffmpeg and ffprobe, already required for encoding.
- drawspec as an optional extra (`reelspec[drawspec]`), the owner's own package, so the core install stays small.

### Out of scope

Audio (D-3), remote media URLs, video editing beyond trim/speed/loop, an LLM inside
reelspec, and new built-in looks.

## Implementation tasks

Every task that touches the runtime keeps `baseline_frame_hash_diffs == 0` and
`v01_frame_hash_diffs == 0`, and runs `claude-arsenal/bin/fast_gate.sh` before each push.
Visual tasks (T6, T7, T8, T11) send the owner a preview sheet before merge. Docs change in
T12, except AGENTS.md source-file lists (docs test) in the task that adds the file.

| T# | Description | Service | Size | Depends | Touches | Gate | Tests |
|----|-------------|---------|------|---------|---------|------|-------|
| T1 | Containers: `stack`, `row`, `grid`, `split`, `overlay`, `center`; `items:` → `in:`; canvas `layout:` and `page` slots; gap from `density`; `at` override; layout once at t = 0 and frozen | core, runtime | L | — | layout.py, runtime/layout.js, canvas.py, runtime/canvas.js, schema, tests/test_layout.py, tests/fixtures/layout/ | `layout_fixture_box_error_px <= 1` | `test_layout_fixtures_boxes_match_expected_within_1px` — 8 container fixtures; `test_layout_items_and_in_forms_give_same_boxes`; `test_layout_boxes_equal_at_t0_and_end` |
| T2 | Relations: `below`, `above`, `beside`, `near`, `align` with `gap`; dependency order; `E-LAYOUT` on cycles and unknown ids | core, runtime | M | T1 | layout.py, runtime/layout.js, tests/test_layout_relations.py | `layout_fixture_box_error_px <= 1` | `test_relations_fixtures_match_expected_within_1px` — 4 relation fixtures; `test_relation_cycle_gives_e_layout_naming_cycle`; `test_near_stays_inside_safe_area` |
| T3 | Boxes read back: `measure()` boxes, `E-OVERFLOW` for laid-out elements, `W-OVERLAP`, `W-CROWDED`, `check --boxes`; camera, connectors and cursors on laid-out ids | core, runtime | M | T2 | checks/browser.py, render.py, cli.py, tests/test_layout_checks.py | `layout_defect_recall >= 1.0` | `test_layout_defect_corpus_every_defect_found` — overflow, overlap, crowded fixtures; `test_check_boxes_prints_one_line_per_element`; `test_camera_focus_on_laid_out_id_centres_box` |
| T4 | Media resolution and cache: board dir then `<project>/media/`, ffprobe, extract at fps and ≤ 2× box keyed by hash, `E-MEDIA`, `W-MEDIA-SIZE` | core | M | — | media.py, resolve.py, checks/static.py, tests/test_media.py, tests/fixtures/media/ | `e_media_recall >= 1.0` | `test_media_missing_url_bad_trim_give_e_media`; `test_media_second_resolve_reuses_cache`; `test_media_extract_uses_no_shell` |
| T5 | `video` element and background; `fit`, `focal`, `kenburns`, `tint` on video and images; frame index from t | runtime | L | T4 | runtime/elements/media.js, backgrounds.py, runtime/backgrounds.js, elements_basic.py, tests/test_media_render.py | `reverse_seek_diffs == 0` | `test_video_frame_index_matches_trim_speed_loop`; `test_video_reverse_seek_equal`; `test_image_focal_keeps_point_in_view_under_cover`; `test_tint_rejects_css_injection` |
| T6 | Story elements I: `kpi`, `growth`, `timeline` (style keys, `measure`, palette roles) | runtime | M | T1 | elements_story.py, runtime/elements/story.js, tests/test_story_a.py | `reverse_seek_diffs == 0` | `test_kpi_count_up_reaches_value_and_formats_locale`; `test_growth_highlights_last_point`; `test_story_a_reverse_seek_equal` |
| T7 | Story elements II: `quote`, `team`, `logo-wall`, `feature-grid`, `before-after`, `cta` | runtime | L | T5, T6 | elements_story.py, runtime/elements/story.js, tests/test_story_b.py | `reverse_seek_diffs == 0` | `test_team_initials_when_no_photo`; `test_before_after_wipe_at_split`; `test_story_b_reverse_seek_equal` |
| T8 | drawspec `diagram` element and preset: optional extra (min version with `data-id`), palette and type set passed through, `reveal` by `data-id` group, `<id>#<node>` targets, `E-DIAGRAM`. Starts with a drawspec PR adding `data-id` to node and edge groups, released | core, runtime | M | T3 | drawspec repo (emit), elements_diagram.py, runtime/elements/diagram.js, pyproject.toml, tests/test_diagram.py | `diagram_groups_missing == 0` | `test_diagram_every_node_and_edge_has_data_id_group`; `test_diagram_reveal_nodes_in_order`; `test_diagram_without_drawspec_gives_e_diagram_hint` |
| T9 | Discovery: containers, relations, media knobs and story elements in `options`, `describe` and MCP | core | S | T7, T8 | catalog.py, mcp_server.py, tests/test_catalog.py | `options_tokens <= 2500` | `test_options_lists_v07_names_under_cap`; `test_describe_kpi_has_example_that_checks` |
| T10 | Example boards in `examples/stories/` (growth story, product launch, team intro, investor update), no coordinates; README GIF candidates | examples | M | T9 | examples/stories/, tests/test_examples.py | `story_examples_with_at == 0` | `test_story_examples_check_clean_and_use_no_at` |
| T11 | Replica gap (#162): `emphasis: accent\|series`; P1, P4, P7 dense scenes rebuilt with layout; P8 beat order; two cold reviewers per replica | eval | L | T3, T6 | elements (emphasis), evals/v0.7/replicas/ | `replica_mean_score >= 3.5` | `test_emphasis_series_colours_meet_contrast`; manual: two cold verdicts per replica committed |
| T12 | Skill and docs: presentations loop (brief → outline → board), layout rules, media, `--boxes`; README, llms.txt, AGENTS.md | docs | M | T10 | skills/reelspec/SKILL.md, llms.txt, AGENTS.md, README.md | `skill_md_lines <= 400` | `test_docs_every_new_command_named` |
| T13 | Story agent eval: 5 briefs (startup growth, product launch, team intro, event promo, investor update), skill only; cold reviewer scores; MCP spot check | eval | M | T11, T12 | evals/v0.7/ | `story_eval_passes >= 4` | manual: eval boards, renders and cold verdict committed |

### Dependency graph

```drawspec
{"version": 1, "kind": "flow", "title": "Task dependencies",
 "nodes": [
  {"id": "T1", "text": "T1\nContainers"},
  {"id": "T2", "text": "T2\nRelations"},
  {"id": "T3", "text": "T3\nBoxes back"},
  {"id": "T4", "text": "T4\nMedia cache"},
  {"id": "T5", "text": "T5\nVideo, image"},
  {"id": "T6", "text": "T6\nStory I"},
  {"id": "T7", "text": "T7\nStory II"},
  {"id": "T8", "text": "T8\nDiagram"},
  {"id": "T9", "text": "T9\nDiscovery"},
  {"id": "T10", "text": "T10\nExamples"},
  {"id": "T11", "text": "T11\nReplica gap"},
  {"id": "T12", "text": "T12\nSkill, docs"},
  {"id": "T13", "text": "T13\nStory eval"}
 ],
 "edges": [
  {"from": "T1", "to": "T2"},
  {"from": "T2", "to": "T3"},
  {"from": "T4", "to": "T5"},
  {"from": "T1", "to": "T6"},
  {"from": "T5", "to": "T7"},
  {"from": "T6", "to": "T7"},
  {"from": "T3", "to": "T8"},
  {"from": "T7", "to": "T9"},
  {"from": "T8", "to": "T9"},
  {"from": "T9", "to": "T10"},
  {"from": "T10", "to": "T12"},
  {"from": "T11", "to": "T13"},
  {"from": "T12", "to": "T13"}
 ]}
```

## Evidence log

| T# | Gate | Measured | Command | SHA | Env | Date |
|----|------|----------|---------|-----|-----|------|
| T13 | `story_eval_passes >= 4` | `story_eval_passes = 5` (round 4, cold judge; 4 on the literal reading of p2); rounds 1-3: 3, at most 2, at most 3 of 5; MCP spot check: 5/5 boards ok | `test -s evals/v0.7/verdict.md` | d9e8326 (renders judged) | linux, Python 3.13, uv | 2026-12-22 |
| T11 | `replica_mean_score >= 3.5` | `replica_mean_score = 3.875`, `replica_min_score = 3.25` (10 replicas, two cold reviewers each, mean; max reviewer gap 0.5); `emphasis` series colours fail contrast in 0 of 910 looks (test_emphasis 4 passed) | `test -s evals/v0.7/replicas/scores.json && uv run pytest tests/test_emphasis.py -q` | b3ad244 | linux, Python 3.13, uv | 2026-12-21 |
| T1 | `layout_fixture_box_error_px <= 1` | `layout_fixture_box_error_px == 0.005` (8 container fixtures; 13 passed) | `uv run pytest tests/test_layout.py -q` | 4a0b03d (base) | linux, Python 3.13, uv | 2026-12-21 |
| T4 | `e_media_recall >= 1.0` | `e_media_recall=1.00` (10/10 E-MEDIA cases: missing, 3 URL forms, outside the folders, not a video, trim past start/end, trim backwards, speed 0); 8/8 test_media; preflight full suite 967 passed | `uv run pytest tests/test_media.py -q -s` | base 4a0b03d | container, ffmpeg 6.1.1, Python 3.13 | 2026-12-21 |
| T2 | `layout_fixture_box_error_px <= 1` | `layout_fixture_box_error_px == 0.000` (4 relation fixtures; 15 passed) | `uv run pytest tests/test_layout_relations.py -q` | d253431 (base) | linux, Python 3.13, uv | 2026-12-21 |
| T6 | `reverse_seek_diffs == 0` | `reverse_seek_diffs == 0` (36 times, 0-3.5 s, forward vs backward, kpi row + growth + timeline in containers; 7 passed) | `uv run pytest tests/test_story_a.py -q` | d253431 (base) | linux, Python 3.13, uv | 2026-12-21 |
| T5 | `reverse_seek_diffs == 0` | `reverse_seek_diffs == 0` (7 stills forward vs reverse: video and image elements with fit, focal, kenburns, tint; video and image backgrounds); `frame_index_mismatches == 0` (3 trim/speed/loop clips + a scene video bg, 27 checks); `tint_injections_accepted == 0` (6 injections); 4/4 test_media_render; full suite 984 passed | `uv run pytest tests/test_media_render.py -q -s` | base origin/claude/v0.7-T4 538b6b2 | container, ffmpeg 6.1.1, Python 3.13 | 2026-12-21 |
| T3 | `layout_defect_recall >= 1.0` | `layout_defect_recall == 1.00` (4/4: 2 E-OVERFLOW, 1 W-OVERLAP, 1 W-CROWDED), 0 false positives on the corpus and the 8 clean layout fixtures; 5 passed; preflight full suite 1000 passed | `uv run pytest tests/test_layout_checks.py -q -s` | 7523f43 (base, on v0.7 T2) | linux, Python 3.13, uv | 2026-12-21 |
| T8 | `diagram_groups_missing == 0` | `diagram_groups_missing == 0` (4 nodes + 4 edges incl. a repeated pair `#2` and a labelled edge, in the SVG and on the page); `reverse_seek_diffs == 0` (6 times, nodes reveal); 9 passed; preflight full suite 1025 passed | `uv run pytest tests/test_diagram.py -q -s` | base 5ee36fc (main, after T3) | linux, Python 3.13, uv, drawspec 0.7.0 | 2026-12-21 |
| T7 | `reverse_seek_diffs == 0` | `reverse_seek_diffs == 0` (36 times, 0-3.5 s, forward vs backward: quote, cta, before-after in a row, team and feature-grid in a grid, a marquee logo-wall, in a stack; 7 passed); preflight full suite 1015 passed + 2 fixed (`quote` name shared with the template) | `uv run pytest tests/test_story_b.py -q -s` | base origin/claude/v0.7-T5 54c3a46 | container, Python 3.13, uv | 2026-12-21 |
| T9 | `options_tokens <= 2500` | `options_tokens == 2460` (9839 chars; layout, containers, relations, media knobs and story elements listed, `board` in JSON); 17 v0.7 element examples (`describe element:NAME`) pass `check` with no errors; shared names (`quote`, `stack`, `split`, `diagram`) point at `element:NAME`; 84 passed (catalog, mcp, diagram, canvas_model); preflight full suite 1055 passed | `uv run pytest tests/test_catalog.py tests/test_mcp.py -q` | base origin/claude/v0.7-T8 9b37a9f + main 87a8db1 | container, Python 3.13, uv, drawspec 0.7.0 | 2026-12-21 |
| T10 | `story_examples_with_at == 0` | `story_examples_with_at == 0` (4 boards: growth story, product launch, team intro, investor update with a drawspec diagram; each `check --json` with 0 findings); fix: `W-OVERLAP` compared root elements across scenes, now one scene only (regression test); 13 passed; preflight full suite 1061 passed | `uv run pytest tests/test_examples.py -q -s` | base 4ad8077 (main, after T8+T9) | container, Python 3.13, uv, drawspec 0.7.0 | 2026-12-21 |
| T12 | `skill_md_lines <= 400` | `skill_md_lines == 380` (was 400: presentations loop + rules added, vars/capture/brand kits/batch/i18n/build moved to `skills/reelspec/references/project-inputs.md`); `docs_v07_names_missing == 0`; 12 passed; review fix: pictures resolve in `<project>/media/` like clips (3 tests in test_resolve.py); skill-workshop validate: 1 fail, unchanged (evals/loading_verification.json missing before); preflight full suite 1064 passed | `uv run pytest tests/test_docs.py -q -s` | base 8020e5b (origin/claude/v0.7-T10 + main) | container, Python 3.13, uv | 2026-12-21 |

---

## Sign-off

- [x] Plan approved by the owner (2026-12-21)
- [x] Ready for execution

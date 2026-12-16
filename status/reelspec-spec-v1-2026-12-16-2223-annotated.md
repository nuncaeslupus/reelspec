# Reelspec — Specification (annotated edition)

> Generated 2026-12-16. This is the document with a **note slot** after every section that has text of its own. Read it in any Markdown app. To annotate, replace the `_(your notes…)_` placeholder under any section. When done, send the file back — notes are acted on.

---

# Specification

## Preamble & scope

**Date**: 2026-12-16
**Ticket / PR**: #1
**Author**: Ivan (decisions), Claude (draft)
**Revision**: 1
**Status**: draft
**Revision log**:
- r1 — first draft, from the exploration and design drafts in the project thread

<!-- -->

> **✎ Notes** · `SPEC · intro`
> _(your notes here — replace this line)_

## §1 Problem statement

Repos and apps need short promo videos and GIFs (README demos, release clips, store
previews, social posts). Today an agent can improvise one in HTML, but each attempt costs
hundreds of lines and many tokens, looks different every time, and has no way to know
whether text overflows, is readable at GIF size, or fits a platform's safe areas.
`promo.cjs` (inherited from claude-arsenal's showcase skill) proved the approach for
repo demos but has no schema, no checks, and fixed 16:9 output. reelspec should be to
promo videos what drawspec is to diagrams: an agent writes a short declarative
storyboard, reelspec validates it, reports problems as data, and renders a correct,
consistent video deterministically, locally or in CI. Generic video tools (Remotion,
HyperFrames, cloud JSON APIs) exist; reelspec's niche is software and app promotion with
checks and low token cost.

**Ideas covered**: I-1 to I-21 (I-22, I-23 parked).

**Success criteria (measurable)**:

- [ ] `storyboard_lines <= 40` for a 5-scene README demo using templates (reference example in the repo).
- [ ] `render(board) == render(board)` byte-identical frames on the same machine (determinism test).
- [ ] `check` detects each seeded defect in the corpus (overflow, reading time, safe area, missing asset, unresolved var, unknown target, over-budget size): `recall == 1.0`, `false_positives == 0` on clean examples.
- [ ] Every validation error carries a JSON pointer and a code (`/scenes/2/title/text`, `E-OVERFLOW`), as drawspec does.
- [ ] Each locale of an i18n example is measured in the browser; text that does not fit at the minimum font size is an error.
- [ ] README GIF preset output for the reference example `<= 5 MB` at 800 px wide.
- [ ] `sheet` produces one PNG `<= 300 KB` showing every scene, for visual review by an LLM.
- [ ] A fresh agent, given only the skill, writes a storyboard that passes `check` on the first or second try in 4 of 5 trial prompts (judged by a recorded eval run).
- [ ] Skill tool names and MCP tool names mirror drawspec's (`list_scenes`, `get_example`, `get_schema`, `validate_storyboard`, `render_*`).

<!-- -->

> **✎ Notes** · `SPEC §1`
> _(your notes here — replace this line)_

## §2 Systems & Impact

| System | Type | Role | Needs changes? | Impact | Severity |
|--------|------|------|----------------|--------|----------|
| reelspec core | Primary | parse, resolve vars, validate, lay out, schedule timeline | Yes (new) | the product | High |
| Browser runtime page | Primary | draws a frame for time t; measures text | Yes (new, from promo.cjs) | correctness of every frame | High |
| Playwright + Chromium | Dependency | headless rendering, captures | No | must be installed; pinned version | Med |
| ffmpeg | Dependency | MP4/WebM/GIF encoding | No | must be on PATH | Med |
| drawspec | Dependent | diagram scene, assets, theme conventions | No (consumer) | shared theme format | Low |
| claude-arsenal showcase | Dependent | keeps promo.cjs until reelspec ships | No (D-7) | later switches to reelspec | Low |
| GitHub Actions | Infrastructure | action that rebuilds demos | Yes (new, later) | CI minutes | Low |
| npm / PyPI | Infrastructure | distribution | Yes | depends on D-8 | Low |

**Risk of inaction**: every demo stays a one-off; tokens and inconsistent results repeat on each repo.

<!-- -->

> **✎ Notes** · `SPEC §2`
> _(your notes here — replace this line)_

## §3 Options

Storyboard format and features are fixed by D-1 to D-7. The open choice is the stack (D-8).
In every option the frame is drawn by an HTML/JS page in Chromium (as in promo.cjs);
the options differ in the language of everything around it.

<!-- -->

> **✎ Notes** · `SPEC §3`
> _(your notes here — replace this line)_

### Option A: Keep promo.cjs, add a schema (Conservative)

- **Description**: one Node script, grow it scene by scene, add a JSON Schema and a `check` mode.
- **Scope**: promo.cjs.
- **Effort**: Small
- **Tradeoffs**: fastest start; a single file cannot hold plugins, presets, i18n and captures; no MCP story.
- **Compatibility**: keeps current scene names (contradicts D-6).

<!-- -->

> **✎ Notes** · `SPEC › Option A: Keep promo.cjs, add a schema (Conservative)`
> _(your notes here — replace this line)_

### Option B: Python core, like drawspec (Recommended)

- **Description**: Python package (`reelspec`, uv, typed) with CLI, validator, presets, resolvers, checks, MCP server; Playwright for Python drives the JS runtime page; ffmpeg encodes.
- **Scope**: new package; promo.cjs drawing code becomes `runtime/` (JS).
- **Effort**: Medium
- **Tradeoffs**: same toolchain, layout, schema style, MCP shape and arsenal python skills as drawspec, so the two tools stay comparable and drawspec can be imported in-process for diagram scenes; two languages (Python + runtime JS); `npx` users install via `uvx`/`pipx` instead.
- **Compatibility**: new format (D-6).

<!-- -->

> **✎ Notes** · `SPEC › Option B: Python core, like drawspec (Recommended)`
> _(your notes here — replace this line)_

### Option C: TypeScript core on Node

- **Description**: one language end to end; Playwright, MCP SDK and npm are native; schema generated from types.
- **Scope**: new package; promo.cjs ported to TS.
- **Effort**: Medium
- **Tradeoffs**: single language and smooth `npx`; diverges from drawspec's conventions and tooling; drawspec only reachable as a subprocess.
- **Compatibility**: new format (D-6).

<!-- -->

> **✎ Notes** · `SPEC › Option C: TypeScript core on Node`
> _(your notes here — replace this line)_

### Comparison

| | Option A | Option B | Option C |
|---|---|---|---|
| Effort | Small | Medium | Medium |
| Risk | High (dead end) | Low | Low |
| Completeness | Low | Full | Full |
| Compatibility with drawspec conventions | Low | High | Medium |
| Maintenance | Poor | Good (one toolchain with drawspec) | Good |

<!-- -->

> **✎ Notes** · `SPEC › Comparison`
> _(your notes here — replace this line)_

## §4 Recommendation

**Recommended option**: Option B — Python core with a JS runtime page. drawspec is Python
with a pip MCP server and an arsenal Python toolchain; matching it gives the same
conventions, shared theme code and in-process diagrams. The browser work is JS either way.

**Format summary** (details go to `design`):

- Header: `$schema`, `version`, `preset`, `theme`, `locales`, `vars`, `defaults` (transition, pace).
- Scenes: `title`, `outro`, `window`, `device`, `terminal`, `split`, `chat`, `steps`, `features`, `gallery`, `stack`, `layers`, `compare`, `zoom`, `numbers`, `board`, `quote`, `diagram`, `canvas`.
- Elements: basics, frames/skins, AI elements, annotations, data (I-5, I-6).
- Actions: enter/exit, camera, interaction, emphasis, data (I-7).
- Overlays on any scene; targets by element id, region, or a capture's box name.
- Verbs (CLI = skill = MCP): `scenes`, `describe`, `schema`, `check`, `still`, `sheet`, `render`, `batch`, `capture`, `frame`, `init`.

**Milestones**: v0.1 format + schema + runtime port + presets + check + still + sheet + skill;
v0.2 canvas, elements, actions, skins, cursor, camera; v0.3 vars + resolvers, batch, i18n, GitHub Action;
v0.4 captures and `frame`; v0.5 MCP, plugin API, drawspec scene. Audio later.

**Immediate next action**: approve this spec (reader), then run `design` to produce contracts, risks and the v0.1 task plan.

**Open questions**:
- [ ] D-8: Option B (Python, like drawspec) or Option C (TypeScript)?
- [ ] Exact store and social sizes to be verified against current platform docs during design.

**Decisions log**:

| ID | Decision | Status | Date |
|----|----------|--------|------|
| D-1 | Scope B: short promo videos/GIFs for repo demos and app promotion; extensible | agreed | 2026-12-16 |
| D-2 | Easy for AIs, adoptable by others; keep tokens low | agreed | 2026-12-16 |
| D-3 | Audio deferred | agreed | 2026-12-16 |
| D-4 | Skill first, then MCP, analogous to drawspec | agreed | 2026-12-16 |
| D-5 | YAML in examples; JSON accepted; comparable to drawspec JSON | agreed | 2026-12-16 |
| D-6 | Scene names from the design draft | agreed | 2026-12-16 |
| D-7 | claude-arsenal untouched until reelspec ships | agreed | 2026-12-16 |
| D-8 | Implementation stack | open | 2026-12-16 |
| D-9 | Repo follows claude-arsenal | agreed | 2026-12-16 |


> Sections 5–6 (contracts, risks) are appended by `design`.

<!-- -->

> **✎ Notes** · `SPEC §4`
> _(your notes here — replace this line)_


# Reelspec — Specification (annotated edition)

> Generated 2026-12-21. This is the document with a **note slot** after every section that has text of its own. Read it in any Markdown app. To annotate, replace the `_(your notes…)_` placeholder under any section. When done, send the file back — notes are acted on.

---

# Specification

## Preamble & scope

**Date**: 2026-12-16
**Ticket / PR**: #1
**Author**: project owner (decisions), Claude (draft)
**Revision**: 9
**Status**: r9 draft (v0.7 contracts and risks) — awaiting the owner; r8 approved 2026-12-21
**Revision log**:
- r1 — first draft, from the exploration and design drafts in the project thread
- r2 — all thread decisions folded in as R1–R18; D-8 agreed (Python); approved by the owner
- r3 — R19 product-walkthrough style proposed, from the owner's Anthropic GIF reference; approved with user-chosen fonts added
- r4 — 15 Anthropic article GIFs/videos studied (11 articles, Dec 2026): R19 extended (in-place state changes, loop, disclaimer, sizes); R20 animated-explainer style added; approved with Option B
- r5 — v0.3 contracts (with style variety: backgrounds, themes, motion profiles, transitions, layouts, `style: auto`, from the owner's go-ahead message) (section 5) and risks added by `design`; reading-paced text from the owner's feedback (2026-12-17)
- r6 — v0.4 contracts: captures, `frame`, `box:` targets, brand kits (owner idea, 2026-12-18), fixes found in v0.3; Windows window capture added at approval
- r7 — v0.5 explainer tools (sections 1–4, by `specify`): the owner's goal (2026-12-18) to replicate Anthropic article GIFs and Google-style explainers; requirements R21–R35 from the v0.5 gap study (10 references, 4 bugs, 13 missing tools) and the v0.4 follow-ups; process requirements (CI time, fast gate, review before CI); options X1–X4. Approved 2026-12-18 without annotations (the owner: "Ok, your recommendations"): scope B, X1-a, X2-a, X3-a, X4-a, replica boards stay in project files; open questions resolved and D-13, D-14 agreed at approval; v0.5 contracts (section 5) and risks (section 6) added by `design`
- r8 — v0.6 and v0.7 (sections 1–4, by `specify`): the owner's goal (2026-12-21) of tunable, pluggable, discoverable looks and general presentation videos; requirements R36–R51, options and choices Y1–Y5, decisions D-16 to D-21; approved 2026-12-21 ("Ok to your preferences and questions. Let's go!"); v0.6 contracts (section 5) and risks (section 6) added by `design`
- r9 — v0.7 contracts (section 5) and risks (section 6) by `design`, refining R47–R51: containers as elements, relations, layout once per scene, media cache, story elements, drawspec diagram, replica scoring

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

### v0.5 problem (r7)

The owner's goal (2026-12-18) is to make two kinds of video as closely as possible:
Anthropic's article GIFs (product walkthroughs and animated diagrams) and Google-style
product and process explainers (a person on a phone, data flowing along lines, services
lighting up, flowcharts that grow as arrows extend and boxes appear). A gap study imitated
10 references with the v0.4 feature set (8 Anthropic contact sheets P1–P8, two Google-style
explainers G1–G2; one board each, `blog-walkthrough` preset). Closeness scored 2 to 4 out of
5 (median 3). The boards needed 1,263 lines in total because motion was faked: dots that
"move" are 40 ellipses fading in sequence, bars that "grow" are crossfaded copies, elbow
lines are hand-written SVG, and every flowchart position is computed by hand. The study also
found 4 bugs and 2 `check` gaps, and the owner's earlier asks are still open: free rotation,
colour fades, a hand pointer and an auto-layout flowchart. Without these tools each such
video stays a costly one-off, which is what reelspec exists to remove.

**Source**: gap study `reelspec/v0.5-gap/report.md` with its boards and contact sheets
(project files); v0.4 follow-ups from the owner's list.

**v0.5 success criteria (measurable)**:

- [ ] Closeness: the 10 gap boards (P1–P8, G1, G2) rewritten with v0.5 tools reach a score `>= 4` of 5 on at least 8 of 10, and no board scores below 3. Judged by a cold reviewer (a session with no history of the work) comparing, per board, the reference contact sheet with the render's contact sheet at the same frame times, using a fixed rubric (layout, elements, motion, colour, timing; anchors for 1–5); scores and one line of reason per board are committed.
- [ ] Token cost: the 10 rewritten boards total `<= 800` lines (gap versions: 1,263), and none is over 120 lines (gap: G2 236, P3 191, P7 185).
- [ ] No faked motion: the rewritten boards contain `0` stepping-dot sequences and `0` crossfaded copies standing in for one moving or growing element (judged by the cold reviewer from the boards).
- [ ] Agent eval v0.5: a fresh agent given only the skill passes `check` within 2 tries on `>= 4` of 5 explainer prompts (flow with travelling dots, chart that grows, person-on-phone call, flowchart that grows, a UI dialog with checkboxes), and the cold reviewer scores each passing render `>= 3`.
- [ ] No regressions: `v01_frame_hash_diffs == 0` and `baseline_frame_hash_diffs == 0` for every committed v0.2–v0.4 example baseline (one machine).
- [ ] Determinism: every new action and animated element gives byte-identical frames under reverse-order seek (`reverse_seek_diffs == 0`).
- [ ] Bugs: each gap-study bug and `check` gap, and each v0.4 follow-up below, has a regression test: `gap_bug_repros_failing == 0`.
- [ ] Auto-layout: on a fixture set of 12 flowcharts (3–16 nodes, lanes, one back edge each in 3 of them) `node_overlaps == 0`, `edges_through_nodes == 0`, and layout time `<= 200 ms` per graph in Python.
- [ ] `check` gaps closed: on a seeded corpus (clipped card or list text, text on a low-contrast shape, the false counter overflow) `recall == 1.0` and `false_positives == 0` on the clean examples.
- [ ] CI stays fast: the `check` CI job takes `<= 15 min` (median of the last 3 runs on the default branch when v0.5 is done; today about 11 min with `pytest -n auto`), with the 20-minute timeout unchanged.
- [ ] Push discipline: every v0.5 task PR ran `claude-arsenal/bin/fast_gate.sh` before each push and had a cold review verdict before its first CI run; median CI runs per task PR `<= 2` (counted from the PR timelines).
- [ ] Skill: `skills/reelspec/SKILL.md` stays `<= 400` lines (now 337; details go to `describe`) and passes the skill-workshop rules, or, if that plugin is not installed, the arsenal skills-listing audit plus a manual pass over the skill-workshop checklist, recorded in the PR.

<!-- -->

> **✎ Notes** · `SPEC › v0.5 problem (r7)`
> _(your notes here — replace this line)_

### v0.6 problem (r8)

The owner's goal (2026-12-21) widens reelspec: it becomes the video counterpart of
drawspec for any presentation, not only repo demos. A company growth story, a product
promo cut from the user's own clips, a marketing or event recap: basic elements that
are customised (text, arrow direction, flows), themed by telling it preferred colours and
style, deterministic from a spec, and placed without coordinates or sizes. Every part of
the look must be tunable at several levels, new parts must be easy to add from outside
the package, and an LLM must know all of this and tell the user. When the user dislikes
the look, the LLM offers the built-in knobs and the easy-to-add options.

What the v0.5 code does today (audit of 2026-12-21, checked against the repo):

- **Themes are fixed bundles.** 12 themes (`default`, `calm` and the 10 v0.3 styles) each
  pin palette, fonts, background, surface, motion and transition, and are named by
  topic or style (`neon`, `playful`, `corporate`). `extends` can override a key, but no
  theme exposes dials, so one theme gives one look.
- **No palette of its own.** Colours are theme keys (`bg`, `panel`, `ink`, `accent`, …).
  A brand kit locks them. Backgrounds take a colour list, not palette roles.
- **Backgrounds take few parameters.** 14 types with `type`, `colors`, `speed`, `seed`,
  `motion`, `src`. There's no gradient centre, angle, stops, colour-cycle speed, grain or
  vignette.
- **Fonts are set per theme.** There are no named type sets to pick on their own.
- **Closed registries.** Elements, actions, skins, themes, backgrounds and presets load
  only from inside the package. The plugin API (R15) and the drawspec scene (R16) are not
  built, and neither is MCP (R13).
- **No restyling.** An existing element can't be restyled (rounded rects, a classic
  Windows-like window) without forking the code.
- **Coordinates everywhere.** Canvas elements need pixel boxes (`at: [x, y, w, h]`).
  The 6 explainer examples carry 19 of them. Only `flow` lays itself out.
- **Media.** Images work as `image` elements and `bg: image`. There are no video clips.
- **Hard to discover.** `describe` lists one name's fields. Nothing tells an agent what
  in the look can be tuned or added. SKILL.md is at 381 of its 400-line cap.
- **D-1 is superseded.** D-1 ("not a general video tool") gives way to the owner's
  2026-12-21 message: general presentation videos, video-style (not slide decks).

**Source**: the owner's message (2026-12-21, project thread); the v0.6 audit in the
previous thread; issue #162 (v0.5 replica gap). Ideas covered: I-8, I-17, I-20, I-21.

**Success criteria (measurable)** — tagged by milestone (see the v0.6 options):

- [ ] [v0.6] Range: for each built-in theme, two variants made only with that theme's dials (`<= 6` lines, no new file) are at pixel distance `>= 0.08` from the base and from each other (the v0.3 metric, 160×90 stills of one board).
- [ ] [v0.6] Free mixing: every built-in theme × every built-in palette × `tone: light|dark` renders the reference board with `contrast_failures == 0` (`W-CONTRAST`), because ink and panel roles are derived for contrast.
- [ ] [v0.6] Catalogue size: `>= 16` mood themes, `>= 16` palettes (some neutral: white, greys, off-black), `>= 22` background types with `>= 4` documented knobs each, `>= 10` type sets, and every skin exposing `>= 4` knobs (radius, shadow, titlebar style, control shape, border).
- [ ] [v0.6] Openness: a fixture project folder and a fixture pip package each add a theme, a palette, a background, a skin, a preset, an element (Python schema plus JS draw) and an action. All of them appear in `scenes`, `describe`, `options` and `check`, render, and need `0` changes to reelspec.
- [ ] [v0.6] Restyle: a fixture `styles:` block changes an existing element's shape (radius, stroke, shadow, titlebar) with `0` code. One example is a user-made classic-desktop window skin built from data only.
- [ ] [v0.6] LLM knows the options: a fresh agent with only the skill (and, in a second run, only MCP) gets 5 "change the look" prompts (for example "I don't like it", "use our colours #…", "make it feel more serious"). It passes on `>= 4` of 5. A pass means it names `>= 3` levels of tuning, offers `>= 1` easy-to-add option that isn't built in, uses only knob names that exist (checked against `options --json`), and its board passes `check`.
- [ ] [v0.6] Cheap to learn: `reelspec options` (the whole catalogue, one line per entry) is `<= 2,500` tokens. `reelspec tune BOARD` (the board's current choices with alternatives) is `<= 600` tokens. SKILL.md stays `<= 400` lines.
- [ ] [v0.6] No regressions: `baseline_frame_hash_diffs == 0` for every committed v0.1–v0.5 example. The 12 old theme names still render the same, as named looks.
- [ ] [v0.6] Determinism: new backgrounds and plugin fixtures give `reverse_seek_diffs == 0`.
- [ ] [v0.7] No coordinates: the 6 explainer examples and 5 new story boards (company growth, promo from user clips, KPI report, event recap, onboarding) use `0` pixel `at` boxes. With layout from containers and relations, `check` gives `E-LAYOUT == 0` and `E-OVERFLOW == 0` on 16:9, 9:16 and 1:1 presets.
- [ ] [v0.7] Tokens: the 6 rewritten explainer boards total `<= 80 %` of their v0.5 lines.
- [ ] [v0.7] Media: `video` clips (trim, speed, loop, fit, focal point, Ken Burns) and images render with `reverse_seek_diffs == 0`.
- [ ] [v0.7] Stories: agent eval with 5 general prompts (the story boards above, given a short brief and stock clips) passes `check` within 2 tries on `>= 4` of 5, and a cold reviewer scores each pass `>= 3`.
- [ ] [v0.7] drawspec: a `diagram` scene renders a drawspec document with node-by-node reveal, sharing the active palette and type set.

<!-- -->

> **✎ Notes** · `SPEC › v0.6 problem (r8)`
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

### v0.5 systems (r7)

| System | Type | Role | Needs changes? | Impact | Severity |
|--------|------|------|----------------|--------|----------|
| Runtime page (`runtime/reelspec.js`, CSS) | Primary | path motion, property tweens, masks, connectors, charts, people and icons drawn at time t | Yes | every new visual; frame = f(t) must hold | High |
| Element and action registries (`elements_*.py`, `actions_*.py`, schema) | Primary | new names, fields, `describe` docs | Yes | storyboard surface grows; names must stay unique | High |
| Layout (new `flow` layout module, Python) | Primary | places flowchart nodes, lanes and edge routes before render | Yes (new) | positions become data, not hand-computed | Med |
| `check` (`checks/`, `model.py`) | Primary | crash fixes, clipped text, contrast on shapes, counter overflow, layout overlap | Yes | fewer false findings, two new codes | Med |
| Icon and figure assets | Shared resource | vendored icon subset and people figures as SVG data | Yes (new) | licence notices; package size | Med |
| UI kit (`elements_uikit.py`) | Primary | table, stepper, select checkboxes, search field, input typing, colours | Yes | walkthrough boards get shorter | Med |
| Examples, baselines, evals | Dependent | replica boards, frame-hash baselines, agent eval v0.5 | Yes | proof of the success criteria | Med |
| `skills/reelspec/SKILL.md`, `llms.txt`, README | UI | how agents learn the new tools | Yes | token cost for agents | Med |
| CI (`.github/workflows/ci.yml`) | Infrastructure | full suite with `pytest -n auto` | Validation (time budget) | must stay `<= 15 min` | Med |
| `arsenal/config.toml` | Infrastructure | `preflight-gate` is empty, so `fast_gate.sh` falls back to the host gate (`none`) | Yes | fast gate must run lint, types and the selected tests | Low |
| drawspec | Dependent | planned `diagram` scene (R16) | No in v0.5 (option below) | shared theme only | Low |

**Risk of inaction (v0.5)**: Google-style explainers stay at 2–3 of 5, every flow or chart is hand-built at 100–240 lines, and agents keep faking motion with many elements.

<!-- -->

> **✎ Notes** · `SPEC › v0.5 systems (r7)`
> _(your notes here — replace this line)_

### v0.6 systems (r8)

| System | Type | Role | Needs changes? | Impact | Severity |
|--------|------|------|----------------|--------|----------|
| Theme loader (`theme.py`, `themes/`, `styles.py`, `brand.py`) | Primary | resolve a look from parts and dials | Yes (new model) | every frame's colours, fonts, motion | High |
| Palettes (new) | Primary | source colours to contrast-safe roles and ramps | Yes (new) | backgrounds, elements, brand kits read roles | High |
| Backgrounds (`backgrounds.py`, runtime) | Primary | more types, common knobs, palette roles | Yes | GIF size (motion cost) | Med |
| Fonts (`fonts.py`, lock file) | Primary | type sets apart from themes | Yes | pinned font hashes grow | Low |
| Skins (`skins/*.yaml`, runtime) | Primary | knobs; user skins | Yes | frame elements | Med |
| Registries (elements, actions, backgrounds, transitions, resolvers, checks, presets) | Primary | one public plugin API, built-ins included (R15) | Yes | names frozen as API `1` | High |
| Discovery (`scenes`, `describe`, new `options`, `tune`, `new`) and MCP (R13) | Primary | catalogue as data for agents | Yes (new) | agent token cost | High |
| `check` | Primary | contrast for every theme × palette; plugin validation; style keys | Yes | findings | Med |
| Runtime page (`runtime/reelspec.js`) | Primary | loads plugin JS; `styles:`; (v0.7) layout and video | Yes | frame = f(t) must hold | High |
| Layout (v0.7; `flow_layout.py`, runtime) | Primary | containers and relations instead of `at` | Yes (v0.7) | every canvas board | High |
| Media (v0.7) | Primary | clips extracted to frames by ffmpeg | Yes (v0.7) | render time, disk | Med |
| drawspec (v0.7) | Dependent | `diagram` scene (R16) | Consumer | optional dependency | Low |
| SKILL.md, `llms.txt`, README, examples | UI | teach tuning and adding | Yes | line cap | Med |
| CI | Infrastructure | theme × palette matrix, plugin fixtures | Yes | stays `<= 15 min` | Med |

**Risk of inaction (v0.6)**: every look is one of 12 fixed bundles, users can't bring
their own parts, and agents can't tell users what is possible. reelspec stays a
repo-demo tool.

<!-- -->

> **✎ Notes** · `SPEC › v0.6 systems (r8)`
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

### v0.5 options (r7)

v0.5 was planned as MCP, plugin API and the drawspec scene. The owner's goal (2026-12-18)
puts the explainer tools first. The cheapest shape was checked: the gap study used only
existing features and stalled at 3, because the missing pieces are runtime primitives
(motion along a path, tweens of any property, connectors), not configuration.

#### Scope

##### Option A: Bugs and motion primitives only (Conservative)

- **Description**: fix the 4 bugs and the `check` gaps; add `along`, `connector`, `animate` with custom easing, `set` and `grow` everywhere, dashed and unfilled strokes, mask/wipe reveals, `group` with `marquee`.
- **Scope**: runtime, actions, a few elements, check.
- **Effort**: Medium (about 9 tasks)
- **Tradeoffs**: low risk and every later tool builds on it; charts, flowcharts, people and icons stay hand-built, so G1 and P2 stay near 2–3: likely 6 of 10 boards at 4+, short of the criterion.
- **Compatibility**: additive; `version: 1` unchanged.

##### Option B: Primitives plus explainer elements (Recommended)

- **Description**: Option A, then `chart`, `flow` auto-layout, icon set and `person`, UI-kit gaps, voice/call elements and `morph`; then the 10 replica boards and agent eval v0.5.
- **Scope**: as A, plus a layout module, vendored icons, people figures, UI kit, skill and examples.
- **Effort**: Large (about 18–20 tasks in 3 waves: primitives, elements, replicas and eval)
- **Tradeoffs**: meets the closeness target; bigger surface for agents (held by `describe`, the SKILL.md cap and the eval); more browser tests (held by the CI budget).
- **Compatibility**: additive; existing frames unchanged (baselines).

##### Option C: Option B plus MCP, plugin API and drawspec scene

- **Description**: everything in B and the original v0.5 items (R13 MCP server, R15 plugin API, R16 `diagram` scene).
- **Scope**: B plus a new MCP package entry and public plugin entry points.
- **Effort**: Large+ (about 28 tasks)
- **Tradeoffs**: keeps the old roadmap; doubles the milestone, adds a public API before the new elements have settled, and puts the CI budget at risk.
- **Compatibility**: additive; a plugin API freezes names early.

| | Option A | Option B | Option C |
|---|---|---|---|
| Effort | Medium | Large | Large+ |
| Risk | Low | Medium | High |
| Completeness (closeness target) | Likely misses (about 6/10) | Meets (8/10 planned) | Meets |
| Compatibility | Additive | Additive | Additive, early API freeze |
| Maintenance | Good | Good (one runtime, data-driven assets) | Heavier (public API) |

#### Choice X1: flowchart auto-layout

- **X1-a Own layered layout in Python (Recommended).** Longest-path layering, barycentre ordering (a fixed number of sweeps, ties by declaration order), fixed spacing from the theme, lanes and grids as constraints, orthogonal routes handed to `connector`. Deterministic, no dependency, fast, testable in Python without a browser, and `check` can report overlaps statically. Limits: dense graphs and many back edges look plain; a per-node `at` override covers exceptions. Effort Medium.
- **X1-b Reuse drawspec** (the planned `diagram` scene, R16/R20). One diagram model and drawspec's style. But it couples v0.5 to drawspec's package and release, its output must expose named elements for every reveal, and whether drawspec auto-lays-out flowcharts is not verified from this repo. Effort Medium–Large.
- **X1-c ELK (elkjs) in the runtime page.** Best routing (ports, orthogonal edges, crossings minimised). About 1.5 MB of JS in every render, layout runs in the browser before the first seek, and `check` needs the browser for positions. Effort Medium.

The layout sits behind `layout: layered` so X1-b or X1-c can be added later as other engines.

#### Choice X2: people figures and icons

- **X2-a Own parameterised SVG figures plus a vendored open-licence icon subset (Recommended).** People are drawn from parts (head, hair, torso, arms, phone, laptop) with poses as data (`stand`, `phone-call`, `laptop`, `point`, `wave`) and a mouth that opens with `talking`, so arms and mouth animate. Colours come from the theme palette. Icons: about 40 generic service icons (cloud, database, server, phone, calendar, map, folder, chart, mail, chat, lock, bell, globe) from a permissive set such as Lucide (ISC), matching the existing stroke icons; licence notice committed; no vendor logos (R6). Effort Medium.
- **X2-b A ready illustration library** (for example a CC0 or CC BY people set). Rich look at once; poses are fixed images, parts do not animate, styles clash with themes, licence varies per set. Effort Small.
- **X2-c Icon font** (glyph people and icons). Tiny and themeable by colour; people look like icons, not figures, and nothing moves. Effort Small.

#### Choice X3: chart drawing

- **X3-a Own SVG chart in the runtime (Recommended).** Bars, line, area, axes, reference lines; reveal by clip and by data index at t. Small and frame = f(t). Effort Medium–Large.
- **X3-b A chart library (Chart.js, Vega-Lite).** More chart kinds; animations run on wall-clock time (breaks frame = f(t)) and add weight. Effort Medium, high risk.

#### Choice X4: where MCP, plugin API and the drawspec scene go

- **X4-a Move them to v0.6 (Recommended).** v0.5 serves the owner's 2026-12-18 goal; MCP is a thin layer over the existing verbs and the plugin API is safer once the new names have settled.
- **X4-b Keep them in v0.5** (Option C above).

<!-- -->

> **✎ Notes** · `SPEC › v0.5 options (r7)`
> _(your notes here — replace this line)_

### v0.6 options (r8)

The cheapest shape was checked first. `extends` with inline overrides already lets a user
change any theme key, but it gives no dials, palettes or knobs to discover, and nothing
from outside the package. The asks are a model change (how a look is composed) and a
public API, not configuration.

#### Scope and split

##### Option A: two milestones, look and openness first (Recommended)

- **Description**:
  - **v0.6** covers the look system (parts, dials, palettes, backgrounds, type sets, skin knobs), many built-ins, the plugin API with project-folder and pip loading, `styles:` overrides, discovery (`options`, `tune`, `new`) and MCP.
  - **v0.7** covers layout without coordinates, video and image media, story elements for general presentations, the drawspec `diagram` scene and issue #162.
- **Scope**: v0.6 touches the theme, palette, background, font, skin, registry and discovery code, and the MCP entry. v0.7 touches layout, media, elements and drawspec.
- **Effort**: Large, about 18 tasks for v0.6 and about 16 for v0.7.
- **Tradeoffs**: each milestone ships a whole idea the owner can judge. Layout in v0.7 then builds on the theme's size tokens and the plugin contract, so plugin elements can be laid out too. The plugin contract has a size hook (`measure`) from day one, so v0.7 does not break it. Coordinate-free boards wait one milestone.
- **Compatibility**: additive. Old theme names become named looks (same frames).

##### Option B: one big v0.6

- **Description**: everything in A in one milestone.
- **Effort**: Large+, about 34 tasks.
- **Tradeoffs**: one approval, but the milestone doubles, the plugin API freezes while layout is still moving, and CI and review queues get long. v0.5 showed that about 16 tasks is a good size.
- **Compatibility**: additive.

##### Option C: two milestones, layout and media first

- **Description**: v0.6 covers layout, media and story elements. v0.7 covers looks, plugins and discovery.
- **Tradeoffs**: general presentations come sooner. But layout would use today's fixed theme sizes and closed registries, so it would be redone when the look model and plugin contract land. The owner's "very important" ask (the LLM knows and offers options) also waits.
- **Effort**: Large, about the same total as A, plus rework.

| | Option A | Option B | Option C |
|---|---|---|---|
| Effort | Large (2 × ~17) | Large+ (~34) | Large + rework |
| Risk | Medium | High | Medium |
| Owner's "very important" ask | v0.6 | v0.6 | v0.7 |
| Coordinate-free boards | v0.7 | v0.6 | v0.6 |
| API stability | Good (size hook in advance) | Freezes early | Layout redone |

#### Choice Y1: how a look is composed

- **Y1-a Theme = mood with dials over swappable parts (Recommended).** A look has seven independent parts: `palette`, `type`, `background`, `surface` (flat, shadow, glass, outline, glow), `shape` (roundness, stroke weight), `motion` and `density` (spacing and size scale). Each part is a registry entry with typed, documented knobs.
  - A **theme** is a mood: default parts plus a few dials that move several knobs at once: `tone` (light, dark), `contrast` (low, normal, high), `energy` (0–1: motion profile, transition, stagger), `roundness` (0–1), `density` (compact, normal, airy), `depth` (flat to layered) and `texture` (0–1: background detail, grain).
  - Any part or knob can be overridden at board, scene or element level. Specific beats general: dial → part → knob.
  - Example: `theme: { name: optimistic, tone: dark, palette: ocean, background: { type: radial, center: [0.2, 0.8] } }`.
- **Y1-b More keys in flat theme files.** Simple, but there are no dials, so every variant is a new file and combinations multiply.
- **Y1-c Raw design tokens (W3C DTCG) only.** Very flexible, but agents can't reason about moods or dials, and 50 tokens are hard to tune by hand. It stays an import format (v0.4 `brand import`).

#### Choice Y2: palettes

- **Y2-a A few source colours derive roles and ramps (Recommended).**
  - A palette gives `primary`, optional `secondary`, `neutral` and `accents: []`. From them, every role (`bg`, `panel`, `ink`, `dim`, `accent`, `accent2`, `line`, code colours) is derived in OKLCH for the active `tone`, with ink checked for contrast. Ramps (`primary.100`–`primary.900`) are derived too.
  - Backgrounds, charts, people and skins ask for roles or ramp steps, never hex, so any palette fits any theme.
  - A user can still set `bg: white` or `neutral` with a corporate palette. A brand kit is a palette (plus fonts and logo) with `lock`.
  - Built-ins: corporate-safe sets (navy, teal, forest, slate), warm, pastel, vivid, earth and neutral greys.
- **Y2-b Explicit role lists (today's shape).** Exact control, but the user must pick 12 colours and contrast is luck. It stays allowed as a full override.

#### Choice Y3: where plugins and user parts load from

- **Y3-a A project folder plus pip entry points (Recommended).**
  - A `reelspec/` (or `.reelspec/`) folder beside the board, or named in `reelspec.toml`, holds data parts: `themes/`, `palettes/`, `backgrounds/`, `skins/`, `presets/`, `typesets/`, `styles/`. These are YAML only and need no code.
  - Code plugins (elements, actions, backgrounds, transitions, resolvers, checks) are Python modules with a schema fragment, a docs line, an optional `measure` size hook and a JS file. They are found by the entry-point group `reelspec.plugins` or listed by path in `reelspec.toml`.
  - Built-ins register the same way (R15). The contract carries `api: 1`.
  - Code from a board's folder runs only when `reelspec.toml` lists it. Data files never run code.
- **Y3-b Board-relative files only.** Simple, but there is no sharing between projects and no pip distribution.

#### Choice Y4: restyling existing elements

- **Y4-a A `styles:` block and `class:` on elements (Recommended).** Each element declares which style keys it accepts (`radius`, `stroke`, `shadow`, `fill`, `font`, `padding`, `titlebar`, …). `styles:` sets them by element type, class or id, at board or scene level or in a part file. `check` rejects unknown keys with `E-STYLE`. Variants (`variant: pill`) are named style sets.
- **Y4-b Raw CSS injection.** Anything is possible, but it is not validated or discoverable, and agents misuse it. It is left to code plugins as an escape hatch.

#### Choice Y5: how an LLM learns and offers options

- **Y5-a The catalogue is data, with commands that print it (Recommended).**
  - Every part, knob and dial is registered with a type, range, default, one docs line and mood tags.
  - `reelspec options [part]` prints the catalogue in compact form, or `--json`.
  - `reelspec tune BOARD` prints the board's current choices, per part 3 nearest alternatives, and the "add your own" path.
  - `reelspec new KIND NAME` scaffolds a commented theme, palette, background, skin, element or action.
  - `reelspec looks -o sheet.png` renders a board across themes and dials.
  - MCP mirrors these (`list_options`, `describe_option`, `tune_board`, `scaffold`).
  - SKILL.md gains a short rule: after the first preview, always show the tuning menu (built-in knobs plus easy additions), and on "I don't like it", run `tune`.
- **Y5-b Prose lists in SKILL.md.** These cost tokens every session, drift from the code and break the line cap.

<!-- -->

> **✎ Notes** · `SPEC › v0.6 options (r8)`
> _(your notes here — replace this line)_

## §4 Recommendation

**Recommended option**: Option B — Python core with a JS runtime page. drawspec is Python
with a pip MCP server and an arsenal Python toolchain; matching it gives the same
conventions, shared theme code and in-process diagrams. The browser work is JS either way.

**Agreed requirements** (everything decided in the project thread; `design` turns them into contracts and tasks):

*R1. Use cases.* Repo demos (README GIF/MP4, release clips) and app promotion (web apps, browser extensions, desktop and mobile apps, store previews, social posts). Short videos, typically 5–60 s. Not a general video editor (D-1).

*R2. Storyboard.* A header plus a list of scenes, in YAML (examples) or JSON (accepted), one schema. It is comparable to drawspec: `$schema`, `version`, `title`, `description` (alt text), and validation errors as `{pointer, code, message}` (D-5).
- Header: `preset`, `theme`, `locales`, `vars`, `defaults` (transition, reading pace, fonts).
- A scene is a **template** (cheap, high level) or a **canvas** (elements plus a timeline). Templates are canvas presets on one engine.
- `dur` is optional: by default it is computed from reading time per locale plus animation time.
- Transitions between scenes: `cut`, `fade`, `slide`, `zoom`, `wipe`.
- Overlays on any scene: `arrows`, `callouts`, `balloons`, `highlights`, `badges`, `cursor`. Targets are an element id, a region `[x, y, w, h]`, or a named box from a capture.

*R3. Scene templates* (D-6): `title`, `outro` (logo, command, URL, QR), `window`, `device`, `terminal`, `split`, `chat`, `steps`, `features`, `gallery`, `stack`, `layers`, `compare` (before/after wipe, A vs B), `zoom`, `numbers` (counters, bars), `board`, `quote`, `diagram` (drawspec), `canvas`. `evidence` from promo.cjs becomes an example plugin.

*R4. Elements.*
- Basics: `text`, `image`, `svg`, `html`, `shape`, `icon`, `logo`, `qr`, `kbd`.
- Frames: `window`, `browser`, `device`, `terminal`, `extension-popup`.
- AI elements: `prompt-box`, `agent-message` (streaming), `thinking`, `tool-call`, `diff`, `file-tree`, `sparkle`, `model-badge`.
- Annotations: `arrow` (straight, curved, hand-drawn), `callout`, comic `balloon`, `highlight` (box, circle, marker, spotlight), `badge`, `sticker`, `cursor` (pointer, hand, touch).
- Data: `counter`, `bar`, `sparkline`, `chart`.

*R5. Actions.*
- Enter/exit: `fade`, `slide`, `pop`, `scale`, `genie` (in and out), `blur`, `typewriter`, `draw`.
- Camera: `zoom-to`, `pan`, `follow`, `shake`.
- Interaction: cursor `move`, `click`, `tap`, `swipe`, `type`, `scroll`, `hover`.
- Emphasis: `pulse`, `wiggle`, `glow`, `spotlight`.
- Data: `count`, `grow`.

*R6. Skins and themes.*
- OS modes: macOS, Windows, GNOME, KDE, iOS, Android, each light and dark.
- Browsers: Chrome, Firefox, Safari, Edge.
- Devices: iPhone, Android phone, iPad, Android tablet, laptop.
- Terminals.
- Brand theme (colours, fonts, radius), shared with drawspec's theme format.
- Skins use generic controls, never copied artwork.

*R7. Presets (formats).* One data file, easy to extend. Each preset sets size, fps, length limit, size budget, safe areas and GIF width.
- Repo: README GIF and MP4, GitHub social card.
- Video sites: YouTube, Shorts, Reels, TikTok.
- Social: X, LinkedIn, Instagram feed (1:1, 4:5), Product Hunt.
- Stores: Chrome Web Store (screenshots and promo tiles), Firefox AMO, App Store previews, Google Play (feature graphic, promo).
- Any preset can output stills only.
- Exact sizes are verified against platform docs in `design`.

*R8. Variables and data.*
- Types: text, number (with formatting), image, colour, list.
- Sources: `--var`, vars file, environment.
- Resolvers (plugins): `gh:stars`, `gh:views` (token), `gh:release`, `gh:contributors`, `npm:version`, `npm:downloads`, `pypi:version`, `json:file#path` (test counts, coverage), `count:glob`.

*R9. Batch.* One output per row of CSV, JSON, JSONL or YAML, with a templated output name.

*R10. Localization.*
- Strings live in `i18n/<locale>.yaml` and are referenced as `{{t.key}}`.
- Each locale is measured in the real browser: fit, auto-shrink to a minimum size, line count and reading time.
- Supports RTL, CJK and emoji fonts.

*R11. Captures* (make real images easy to get):
- `capture web`: Playwright steps, producing screenshots plus element boxes.
- `capture android`: adb.
- `capture ios`: Simulator.
- `capture desktop`: the OS tool.
- `frame`: trims a raw screenshot's native window and re-skins it.
- `html` mock UI as a last resort.
- Box files (`<image>.boxes.json`) name regions for targeting.

*R12. Checks* (`check`, coded findings): overflow per locale, minimum font size at output width, reading time, length limits, safe areas, contrast, missing assets, unresolved variables, unknown targets, and estimated file size against the budget.

*R13. Agent interface.*
- Verbs are the same in the CLI, the skill and MCP: `scenes`, `describe`, `schema`, `example`, `check`, `still`, `sheet` (contact sheet), `render`, `batch`, `capture`, `frame`, `init` (drafts a storyboard from a repo).
- MCP tool names mirror drawspec's: `list_scenes`, `get_example`, `get_schema`, `validate_storyboard`, `render_still`, `render_sheet`, `render_video`.
- The skill comes first, then MCP (D-4).
- `AGENTS.md` and `llms.txt` as in drawspec.

*R14. GitHub Action.*
- Rebuilds demos with live variables.
- Commits the GIF, attaches it to a release or uploads it as an artifact.
- Skips storyboards that haven't changed.

*R15. Plugins.*
- One registry for scenes, elements, actions, skins, presets, resolvers and checks. Built-ins use it too.
- Each plugin brings its schema fragment and a docs line, so `scenes`, `describe` and `check` pick it up.

*R16. drawspec.*
- A `diagram` scene renders drawspec in-process, with node-by-node reveal.
- drawspec also produces assets (icons, arrows, charts, backgrounds) and shares the theme.

*R17. Out of scope for now.*
- Audio (music, voiceover, captions) (D-3).
- Generative clips.
- Changes to claude-arsenal: it keeps promo.cjs and will later recommend reelspec (D-7).

*R18. Determinism and performance.*
- Frame = f(t).
- Frames are JPEG while stepping.
- Encoding happens once.
- The same input gives the same frames.

*R19. Product-walkthrough style* (approved in r3; reference: Anthropic's product GIFs, 1080×608, about 18 s).
- Recreated UI is first-class, alongside screenshots. A UI kit of clean vector components themed by the brand: composer/input (with typing), chat bubbles, buttons, cards, lists, modal over a dimmed backdrop, browser-window popup, consent dialog, toast, checklist, connector/plugin row. This replaces R11's "html mock UI as a last resort".
- One continuous camera that eases in on the active element and back out, instead of hard cuts.
- Cursor choreography: move, hover, click with a press state, and a typed prompt that is sent.
- Fonts are part of the user style: any font family (local file, Google Fonts name or system font) for headings, body, UI and code, set in the theme and embedded in the render so output never depends on the machine.
- A calm motion theme preset: soft easing, small scale-in for modals, short fades, whitespace, warm neutral background, serif closing title.
- `check` flags motion too fast to follow (cursor speed, cuts per second).
- (r4) UI changes in place instead of cutting: rows insert or slide, checkboxes tick, counters roll, panels scroll, answer text streams in, a hover shows a tooltip.
- (r4) Loop-friendly by default: the last frame returns to the first state, or holds on a title card.
- (r4) Optional small footnote caption, for example "Simulated, with sample data".
- (r4) The UI sits on a framed card or phone/widget shell over a flat warm background; blog sizes 1200×675, 1360-wide and near-square presets.

*R20. Animated-explainer style* (approved in r4; about half of the studied references are animated diagrams, not product UI).
- A diagram stays on screen and steps through states instead of cutting: the active node is highlighted (fill, border, soft pulse) while the rest is muted.
- A token or dot travels along a connector to show flow; event labels pop up as pills above a track.
- Data grows in place: bars rise, lines draw, an area fills, a threshold line moves, a maze or grid fills progressively.
- A caption line under the figure changes with each step, in sync with the state.
- Side-by-side or stacked before/after panels with the same timeline, for comparisons.
- Built on R16 (drawspec): each step is a list of style or data changes on named drawspec elements, so it needs no new drawing model.

**Milestones**: v0.1 format + schema + runtime port + presets + check + still + sheet + skill;
v0.2 canvas, elements, actions, skins, cursor, camera; v0.3 vars + resolvers, batch, i18n, GitHub Action;
v0.4 captures and `frame`; v0.5 explainer tools (r7, below); v0.6 MCP, plugin API, drawspec scene (r7 proposal; was v0.5). Audio later.

**Immediate next action**: run `design` to produce contracts, risks and the v0.1 task plan.

**Open questions**:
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
| D-8 | Python core + JS runtime page (Option B) | agreed | 2026-12-17 |
| D-9 | Repo follows claude-arsenal | agreed | 2026-12-16 |
| D-10 | R19 extended and R20 animated-explainer style added, from 15 studied references | agreed | 2026-12-17 |

<!-- -->

> **✎ Notes** · `SPEC §4`
> _(your notes here — replace this line)_

### v0.5 recommendation (r7)

**Recommended option** (chosen by the owner, 2026-12-18): Option B with X1-a, X2-a, X3-a and X4-a. It is the smallest scope
that reaches the closeness target, every piece is deterministic and testable without new
runtime dependencies, and the drawspec and ELK engines stay possible behind `layout:`.

**Requirements** (r7; YAML lines are sketches from the gap study, `design` fixes the contracts):

*R21. Bugs and `check` gaps first* (gap study, v0.4 follow-ups).
- `check` crashes (IndexError/TypeError in `model.py` `_schema_finding`) on a numeric `title: 1` on a card and on `on: false` on a connector-row; it must report a schema finding instead.
- An element whose first action is an exit (`fade-out`) stays invisible after a later `fade-in`; it must come back.
- An `svg` element only a few px tall (`at: [x, y, 600, 4]`) draws nothing; it must draw like the 40 px one.
- A `counter` inside the frame gets a false `E-OVERFLOW`; it must not.
- `W-CONTRAST` must measure text against the shape under it, not only the background.
- Text clipped inside a `card` or `list` (third row cut off) must give `E-OVERFLOW`.
- (v0.4 follow-up) `terminal` on vertical presets: text still looks small and the window mostly empty; lines must fill at least half the window height and stay at or above the minimum readable size at output width.
- (v0.4 follow-up) `numbers` label overflow not flagged: v0.4 T4 added the measurement, yet the owner's list still names it; a long label on a vertical preset must give `E-OVERFLOW` (regression board).

*R22. Motion along a path.* `along` moves any element along a `connector`, an `svg` path id, a polyline or a circle/arc (orbits), with `trail`, `repeat`, `stagger` and `rotate: auto`.
`{ target: dot, action: along, path: wire1, dur: 1.2, repeat: 3, stagger: 0.3, trail: 0.2 }`

*R23. Connectors.* `connector` joins two element ids (or ports `inbox.right`) with `route: straight|elbow|curve`, `dash`, `arrow: start|end|both`, `label`; `draw` grows it from its start; endpoints follow the targets' boxes at time t.
`{ type: connector, from: inbox, to: run, route: elbow, dash: [4, 4], label: Starts }`

*R24. Property tweens and easing.* `animate` tweens `at`, `size`, `fill`, `stroke`, `opacity`, `rotate` (any angle: free rotation), `scale` and text colour, with `ease` names, `cubic-bezier` lists and `steps(n)`. Covers colour fades, "light up", moving lines and rotation.
`{ target: box, action: animate, to: { fill: accent, rotate: 30 }, dur: 0.4, ease: [0.2, 0, 0, 1] }`

*R25. `set` and `grow` everywhere, stroke styles.* `set` works on text and shapes (text, colour); `grow` takes `axis` and `origin` (left, right, top, bottom, center) on any shape, so bars extend from an edge; shapes take `dash`, `fill: none` (no accent default) and a `shimmer` loading fill.
`{ target: bar1, action: grow, axis: x, origin: left, to: 320 }`

*R26. `chart` element* (X3-a). `kind: bar|column|line|area`, axes and labels, reference lines that can move, a tip marker with a halo on line/area, highlight one series or bar; reveal `sweep` (left to right) or `rise` (from the baseline), per series or per bar.
`{ type: chart, kind: line, data: [12, 30, 55, 80], reveal: sweep, ref: { y: 80, dash: true } }`

*R27. `flow` auto-layout flowchart* (X1-a). Nodes, edges and lanes from a list, `dir: lr|tb`, grid or lanes; node ids are targetable; `reveal: grow` shows each box as the arrow reaching it finishes; a per-node `at` override; `E-LAYOUT` when nodes still overlap.
`{ type: flow, dir: lr, nodes: [Input, Clean, Score], edges: auto, reveal: grow }`

*R28. Icons, people and a hand* (X2-a). About 40 generic service icons; `person` with poses `stand`, `phone-call`, `laptop`, `point`, `wave`, a talking mouth and palette colours; an illustrated `hand` that points and taps (the owner's hand-pointer ask), beside the existing cursor hand. No vendor logos.
`{ type: person, pose: phone-call, talking: true }`

*R29. Masks and containers.* `wipe-in`/`wipe-out` element reveals (left, right, top, bottom, radial); a container (card, panel, device screen) clips its children, and a `modal` can dim only its container.
`{ target: area, action: wipe-in, from: left, dur: 2 }`

*R30. Groups and marquee.* `group` holds elements that move, fade and tween together; `marquee` scrolls a group continuously, looping.
`{ type: group, id: strip, items: [chip1, chip2, chip3] }` with `{ target: strip, action: marquee, by: -200 }`

*R31. UI-kit gaps.* `checklist` `style: select` (checkboxes that tick without strike-through); `table`; `stepper` (timeline list); `search` field; `type` on any input element (`prompt-box`, `search`, fields); a `button` in `connector-row`; per-element colours on `bubble` and list markers; a stacked-card look on `card`; card content boxes that size to their rows; long `popup` titles that wrap; `bg: plain` on any scene, the title scene included.

*R32. Voice and call.* `waveform` (bars that move with time, `level`), `ripple` rings, and a phone-call screen as a canvas preset on `frame-device`.

*R33. Morph.* `morph` turns one panel into another (box, corner radius and colour tween while the contents crossfade), as in popup → consent.
`{ target: pop, action: morph, to: consent }`

*R34. Replicas, skill and docs.* The 10 gap boards rewritten with v0.5 tools are the replica set and the closeness evidence; replicas imitate layout and motion with generic text and no vendor logos or copied artwork; boards and contact sheets go to project files, and the ones safe to publish become examples. `describe` covers every new name; SKILL.md gains an "explainers" loop within its line cap, checked with the skill-workshop rules (R35); agent eval v0.5 as in the success criteria.

*R35. Process for v0.5* (owner, 2026-12-18).
- CI stays fast: the suite runs with `pytest -n auto`; new browser tests reuse one page per worker and render at low fps; the `check` job stays `<= 15 min`.
- `arsenal/config.toml` `preflight-gate` is set (lint, format check, types and the change-selected tests), so `claude-arsenal/bin/fast_gate.sh` runs a real gate; it runs before each push.
- A cold review verdict is recorded before the first CI run of each task PR; review findings are fixed in one push per round.
- SKILL.md edits are checked with the skill-workshop rules. That plugin is not installed in this repo (risk below).

**Milestones (r7)**: v0.5 explainer tools (R21–R35), in three waves: bugs and primitives
(R21–R25, R29, R30), elements (R26–R28, R31–R33), replicas, skill and eval (R34). v0.6: MCP,
plugin API, drawspec `diagram` scene (X4-a; was v0.5). Audio later.

**Known risks for `design`** (it moves them to section 6 with mitigations and validation):
- New primitives change existing frames: compare every committed baseline.
- Connectors and `along` on moving targets break frame = f(t): compute from the timeline at t; reverse-seek tests.
- Auto-layout looks poor on some graphs: fixture set, per-node override, `E-LAYOUT`.
- Icon and figure licences: permissive licences only, notices committed, no vendor logos.
- People figures look amateurish: an owner-reviewed sheet of poses before the replicas.
- Closeness scoring is subjective: a fixed rubric, same frame times, a reviewer with no history.
- CI time grows with new browser tests: per-file `--durations` watch, the 15-minute criterion.
- The skill-workshop plugin is not installed in reelspec: install it for the skill task, or apply its checklist by hand and record that in the PR.
- Replicas of third-party GIFs could read as copies: generic text, no logos, examples reviewed before publishing.

**Immediate next action**: the owner reviews `status/plan-v0.5.md` (reader HTML); after
its approval, seed the v0.5 tasks, wave 1 first.

**Open questions (v0.5)** — all resolved at approval (2026-12-18, "Ok, your recommendations"):
- [x] X4: MCP, plugin API and the drawspec scene move to v0.6 (X4-a).
- [x] X1: own layered layout in Python (X1-a), behind `layout: layered`.
- [x] X2: own parameterised SVG people plus a vendored open-licence icon subset (X2-a).
- [x] X3: own SVG charts in the runtime (X3-a).
- [x] Replica boards stay in project files as eval fixtures; only generic ones may become public examples, after review.

**Decisions (r7)**:

| ID | Decision | Status | Date |
|----|----------|--------|------|
| D-11 | v0.5 goal: replicate Anthropic article GIFs and Google-style explainers as closely as possible, adding the missing tools | agreed | 2026-12-18 |
| D-12 | v0.5 process: CI fast (`pytest -n auto`, job `<= 15 min`), `fast_gate.sh` before each push, review before the first CI, skill-workshop rules for SKILL.md | agreed | 2026-12-18 |
| D-13 | Scope Option B; MCP, plugin API and drawspec scene to v0.6 (X4-a) | agreed | 2026-12-18 |
| D-14 | Auto-layout X1-a, people and icons X2-a, charts X3-a | agreed | 2026-12-18 |
| D-15 | Replica boards stay in project files as eval fixtures; generic ones may become examples after review | agreed | 2026-12-18 |

<!-- -->

> **✎ Notes** · `SPEC › v0.5 recommendation (r7)`
> _(your notes here — replace this line)_

### v0.6 recommendation (r8)

**Recommended option**: Option A with Y1-a, Y2-a, Y3-a, Y4-a and Y5-a. It answers the
owner's question too: yes, a v0.7 is needed. v0.6 makes every look tunable, extendable
and discoverable. v0.7 makes boards coordinate-free and general-purpose (layout, media,
stories, drawspec). Each milestone is about the size of v0.5.

**Requirements v0.6** (r8; YAML lines are sketches, `design` fixes the contracts):

*R36. Look = parts + dials* (Y1-a). There are seven parts (`palette`, `type`, `background`, `surface`, `shape`, `motion`, `density`) and the dials `tone`, `contrast`, `energy`, `roundness`, `density`, `depth` and `texture`. They resolve dial → part → knob, at board, scene and element level. `check --info` prints the resolved look.
`theme: { name: technical, tone: light, energy: 0.3, type: humanist, background: { type: grid, scale: 2 } }`

*R37. Palettes* (Y2-a). Source colours derive roles and ramps in OKLCH per `tone`, with contrast-safe ink. Every part reads roles or ramp steps. Neutral colours are free (`bg: white`, `neutral.100`). Brand kits become a palette plus fonts plus logo with `lock`, and v0.4 brand files keep working. At least 16 built-in palettes. `reelspec palette from "#0b5fff,#ff8a00"` writes a palette file.

*R38. Backgrounds with knobs.* Every type takes the common knobs `colors` (roles, ramp steps or hex), `stops`, `angle`, `center`, `radius`, `speed`, `drift` (centre path), `cycle` (colour-shift speed), `intensity`, `grain`, `vignette`, `scale`, `seed` and `motion`, plus its own. New types bring the total to at least 22: `radial`, `conic`, `duotone`, `halftone`, `contours`, `rays`, `shapes`, `split`, plus `video` in v0.7. Any theme's background can be swapped or tuned. Motion cost stays in `E-SIZE-BUDGET`.
`background: { type: radial, colors: [primary.300, bg], center: [0.3, 0.7], radius: 0.8, cycle: 0.2 }`

*R39. Type sets.* At least 10 named pairings (heading, body, ui, code), each pinned in the font lock file: `geometric`, `humanist`, `grotesk`, `editorial`, `classic-serif`, `slab`, `rounded`, `condensed`, `mono-tech` and `handwritten`. Each takes the knobs `scale` and `weight`. No font is tied to a theme, and single roles can still be overridden.

*R40. Mood themes.* At least 16 generic themes named by mood, not topic, each with a doc line and mood tags: `clean`, `calm`, `bold`, `warm`, `optimistic`, `technical`, `elegant`, `gentle`, `playful`, `editorial`, `night`, `retro`, `minimal`, `natural`, `cinematic` and `futuristic`. The 12 old names stay as named looks (a theme plus fixed parts), with frames unchanged. `default` stays the default.

*R41. Skin knobs and user skins.* Skins expose `radius`, `shadow`, `border`, `titlebar` (height, style, align), `controls` (shape, side, colours) and palette roles. A user skin is a data file in the project folder (for example a classic-desktop window with bevels and a gradient titlebar). Built-ins still copy no vendor artwork (R6). A user's own skin is the user's call.

*R42. Plugin API* (R15, Y3-a). The project folder and `reelspec.toml` hold data parts. Code plugins come through entry points (`reelspec.plugins`) or listed paths and can add elements, actions, backgrounds, transitions, resolvers, checks and presets. Each brings a schema fragment, a docs line, style keys, an optional `measure` size hook (used by v0.7 layout) and a JS draw function. Built-ins register through the same API. It carries `api: 1`. `E-PLUGIN` is reported for a load error or a name clash, with the source path.

*R43. `styles:` overrides* (Y4-a). By type, class or id, with declared style keys per element and named `variant`s. Unknown keys give `E-STYLE`.
`styles: { card: { radius: 24, shadow: none }, ".cta": { fill: accent, font: heading } }`

*R44. Discovery for agents* (Y5-a). `options`, `tune`, `new` and `looks` cover the catalogue as data. Rules for the skill:
- After the first preview, show the tuning menu (built-in knobs plus easy additions).
- On "I don't like it", run `tune` and offer 3 concrete changes and 1 add-your-own.
- Ask for brand colours before choosing a palette.

*R45. MCP server* (R13). The tools mirror the CLI verbs plus the discovery commands, named like drawspec's.

*R46. Eval v0.6.* The look-change agent eval from the success criteria, run with the skill only and then with MCP only. A cold reviewer checks the offered options against `options --json`.

**Requirements v0.7** (r8, outline; `specify` refines them before v0.7's `design`):

*R47. Layout without coordinates.*
- Containers `stack`, `row`, `grid`, `split`, `overlay` and `center`, and slots (`top`, `main`, `aside`, `bottom`).
- Relations `below`, `beside`, `above`, `align` and `near: id` with `gap` from `density`.
- It is laid out in the runtime page with CSS flex and grid. Boxes are read back for `check` and for camera and connector targets.
- `at` stays as an override.

*R48. Media.*
- `video` element and background: `src`, `trim`, `speed`, `loop`, `fit`, `focal`, `kenburns`, `tint`. Frames are pre-extracted by ffmpeg, so frame = f(t). Audio stays out (D-3).
- Images get the same `fit`, `focal` and `kenburns` knobs.
- A `media/` folder is part of the project folder.

*R49. Story elements for general presentations*: `timeline`, `kpi` (count-up with a trend), `growth` (chart preset), `quote`, `team`, `logo-wall`, `feature-grid`, `before-after` and `cta`. The calling agent turns a company brief into a board. As in v0.4, reelspec has no LLM inside.

*R50. drawspec `diagram` scene* (R16), with the shared palette and type set.

*R51. Replica gap* (issue #162): palette emphasis and denser secondary scenes, using v0.6 palettes and v0.7 layout.

**Milestones (r8)**: v0.6 = R36–R46, in three waves:
1. Look model, palettes and the plugin API (R36, R37, R42)
2. Parts and built-ins (R38–R41, R43)
3. Discovery, MCP and eval (R44–R46)

v0.7 = R47–R51. Audio later.

**Known risks for `design`**:
- Old themes render differently under the new model. Mitigation: named looks pin the old values, and the baselines are compared.
- Dials interact badly (dark tone plus low contrast). Mitigation: contrast checks on the theme × palette × tone matrix.
- The plugin API freezes too early. Mitigation: `api: 1`, the `measure` hook in advance, and built-ins on the same API as proof.
- Code plugins from a board folder run unexpected code. Mitigation: only `reelspec.toml`-listed or installed plugins run, and data parts never execute.
- The catalogue grows past the agent's token budget. Mitigation: the token caps on `options` and `tune`, and details stay in `describe`.
- CI time grows with the matrix. Mitigation: the matrix runs at 160×90 stills, and the full matrix runs nightly or on change only.
- Fonts in the lock grow the download. Mitigation: download on first use, cached.

**Immediate next action**: the owner reviews this spec (reader HTML) and answers the open
questions. After approval, `design` writes `status/plan-v0.6.md`.

**Open questions (v0.6)** — all resolved at approval (2026-12-21):
- [x] Split: Option A (v0.6 look and openness, v0.7 layout, media and stories), chosen by the owner 2026-12-21.
- [x] Theme names (agreed 2026-12-21): the owner's "generic female" ask is covered by the mood names `gentle` and `elegant`, not by an audience name. Is that OK, or should there be other mood names?
- [x] Code plugins from a project folder run only when `reelspec.toml` lists them (agreed 2026-12-21).

**Decisions (r8)**:

| ID | Decision | Status | Date |
|----|----------|--------|------|
| D-16 | Goal widened: video counterpart of drawspec for any presentation (growth stories, promos, marketing), video-style not slides; supersedes D-1's "not a general video tool" | agreed (owner message) | 2026-12-21 |
| D-17 | Looks are generic and tunable at several levels; themes by mood, not topic; fonts and backgrounds not tied to a theme; palettes understood by every part; neutral colours always allowed | agreed (owner message) | 2026-12-21 |
| D-18 | An LLM must know the options and tell the user, including easy-to-add parts that aren't built in | agreed (owner message) | 2026-12-21 |
| D-19 | Layout without coordinates, user images and videos | agreed (owner message); v0.7 (D-20) | 2026-12-21 |
| D-20 | Scope split Option A: v0.6 looks, plugins, discovery, MCP; v0.7 layout, media, stories, drawspec | agreed | 2026-12-21 |
| D-21 | Choices Y1-a, Y2-a, Y3-a, Y4-a, Y5-a; mood names `gentle` and `elegant`; folder code plugins only when listed | agreed | 2026-12-21 |

<!-- -->

> **✎ Notes** · `SPEC › v0.6 recommendation (r8)`
> _(your notes here — replace this line)_

## §5 Contracts

reelspec has no network API or database in v0.1. Its contracts are the storyboard format,
the CLI, the Python ↔ runtime-page bridge, the presets file and the findings format.

<!-- -->

> **✎ Notes** · `SPEC §5`
> _(your notes here — replace this line)_

### Storyboard (input)

- **Format**: YAML or JSON, one JSON Schema (draft 2020-12) at `src/reelspec/schema/storyboard.schema.json`, published as `reelspec schema`.
- **Example**:
  ```yaml
  $schema: https://reelspec.dev/schema/v1/storyboard.json
  version: 1
  title: drawspec in 20 seconds
  description: A prompt becomes a diagram, then the install command.   # alt text
  preset: readme-gif
  theme: { accent: "#7c9cff", fonts: { heading: "Inter", code: "JetBrains Mono" } }
  defaults: { transition: fade, pace_wpm: 180 }
  scenes:
    - title: { text: drawspec, sub: Diagrams an agent can check }
    - terminal: { lines: [{ cmd: "pip install drawspec" }, { out: "done" }] }
    - outro: { text: Try it, cmd: "uvx drawspec", url: github.com/owner/drawspec }
  ```
- **Scene shape**: a one-key object, `{<template>: {...fields}, dur?, transition?, id?}`; `dur` omitted means computed (reading time per locale + animation time).
- **v0.1 templates**: the promo.cjs set under D-6 names: `title`, `outro`, `chat`, `split`, `terminal`, `stack`, `gallery`, `layers`, `window` (was `screens`), `zoom`, `compare` (was `morph`), `numbers` (was `bars`), `board`. Other R3 templates arrive with the canvas engine (v0.2+). `evidence` becomes an example plugin (v0.5).
- **Paths** are relative to the storyboard file. `{{var}}` placeholders resolve from `--var` in v0.1 (resolvers in v0.3).
- **Backwards compatible**: `version: 1` is fixed for the 0.x line; any breaking field change bumps `version` and the loader rejects unknown versions with `E-VERSION`.

<!-- -->

> **✎ Notes** · `SPEC › Storyboard (input)`
> _(your notes here — replace this line)_

### Findings (output of check, and of load errors)

```json
{"ok": false,
 "findings": [
  {"pointer": "/scenes/2/title/text", "code": "E-OVERFLOW", "severity": "error",
   "message": "text needs 3 lines at 28px; box holds 2", "locale": "en", "scene": 2}
 ]}
```

- `severity`: `error` (fails `check`, exit 1) or `warning` (exit 0, printed).
- v0.1 codes: `E-SCHEMA`, `E-VERSION`, `E-ASSET`, `E-VAR`, `E-TARGET`, `E-OVERFLOW`, `E-FONT-MIN`, `E-SAFE-AREA`, `E-LENGTH`, `E-SIZE-BUDGET`, `E-RUNTIME`, `W-READING-TIME`. Codes are stable: new ones are added, none renamed.

<!-- -->

> **✎ Notes** · `SPEC › Findings (output of check, and of load errors)`
> _(your notes here — replace this line)_

### CLI

| Verb | Input | Output | Exit |
|------|-------|--------|------|
| `reelspec scenes` | — | template names + one docs line each | 0 |
| `reelspec describe <template>` | name | fields with types and defaults | 0 / 2 unknown |
| `reelspec schema` | — | JSON Schema on stdout | 0 |
| `reelspec example [name]` | — | an example storyboard | 0 |
| `reelspec check <board> [--json]` | storyboard | findings (text or JSON above) | 0 ok / 1 errors / 2 usage |
| `reelspec still <board> --t <s> -o f.png` | storyboard | PNG of the frame at t | 0 / 1 / 2 |
| `reelspec sheet <board> -o f.png` | storyboard | one contact-sheet PNG, one tile per scene | 0 / 1 / 2 |
| `reelspec render <board> [-o base] [--format gif,mp4]` | storyboard | `<base>.gif` / `<base>.mp4` | 0 / 1 / 2 |

`still`, `sheet` and `render` run `check` first and stop on errors (`--force` overrides).
Common flags: `--var k=v` (repeatable), `--preset`, `--json`.

<!-- -->

> **✎ Notes** · `SPEC › CLI`
> _(your notes here — replace this line)_

### Python ↔ runtime page

| Caller | Callee | Protocol | Contract | Failure handling |
|--------|--------|----------|----------|-----------------|
| `reelspec.render` (Python) | `runtime/index.html` in Chromium | Playwright `page.evaluate` | `reelspec.load(board) -> {scenes:[{id, start, dur}], total}`; `reelspec.seek(t) -> void` (synchronous, frame = f(t)); `reelspec.load` also returns each scene's `anim` seconds, and `reelspec.anims(board) -> [seconds]` gives them without building; `reelspec.measure() -> [{pointer, locale, box, needed, lines, fontPx}]` per text node | JS exception → `E-RUNTIME` finding with the stack; timeout 30 s per call |
| `reelspec.render` | `ffmpeg` on PATH | subprocess | JPEG frames dir → MP4 (H.264, yuv420p) and GIF (palettegen + paletteuse) at the preset's fps and GIF width | missing binary → exit 2 with install hint; non-zero ffmpeg exit → stderr tail |
| `reelspec.resolve` | board files | filesystem | fonts and images are embedded as data URLs before `load`, so the page makes no network requests | missing file → `E-ASSET` |

The board passed to `load` is the resolved board: vars substituted, assets inlined,
every scene carries its `dur`: Python asks the page for animation times (`anims`), adds reading time, and passes the result to `load`. Reading time counts whitespace-separated words of the default locale (per-locale and CJK counting arrive with i18n in v0.3).

<!-- -->

> **✎ Notes** · `SPEC › Python ↔ runtime page`
> _(your notes here — replace this line)_

### Presets file

`src/reelspec/presets.yaml`, one entry per preset:

```yaml
readme-gif:
  size: [1280, 720]
  fps: 15
  gif_width: 800
  max_seconds: 30
  budget_bytes: 5000000
  safe_area: [0, 0, 0, 0]      # top, right, bottom, left in px
  outputs: [gif, mp4]
  source: https://docs.github.com/...   # where the numbers come from
  verified: 2026-12-17
```

Every preset carries a `source` URL and a `verified` date (the open question on sizes is
closed by T3).

<!-- -->

> **✎ Notes** · `SPEC › Presets file`
> _(your notes here — replace this line)_

### Database migrations

None: reelspec stores no data.

<!-- -->

> **✎ Notes** · `SPEC › Database migrations`
> _(your notes here — replace this line)_

### v0.2 contracts

v0.2 adds the canvas engine (R2, R4, R5), skins and themes (R6), and the
product-walkthrough style (R19): UI kit, cursor, camera, in-place UI changes, fonts and the
motion theme. R20 (animated explainers) waits for the drawspec scene in v0.5.

#### Canvas scene

A canvas is one more scene key beside the templates: a list of **elements** and a
**timeline** of actions. A product walkthrough is usually one long canvas scene, so the
camera stays continuous (R19).

```yaml
version: 1                        # unchanged: every v0.1 board stays valid
title: Connect a tool
preset: blog-walkthrough          # 1080x608, new in v0.2
theme: { extends: calm, accent: "#d97757", fonts: { heading: "google:Source Serif 4", ui: fonts/Inter.woff2 } }
defaults: { loop: true }
scenes:
  - dur: 18
    canvas:
      size: [1080, 608]                # design space; default = the narrowest output (readme-gif: 800x450), letterboxed to fit
      bg: card                         # theme token, colour, or asset
      elements:
        - { id: win, type: frame-window, skin: macos-light, at: [90, 40, 900, 528], title: Assistant }
        - { id: ask, type: composer, in: win, at: [40, 420, 820, 72], placeholder: Reply… }
        - { id: list, type: list, in: win, at: [40, 40, 820, 300], items: [Drive, Calendar] }
        - { id: ptr, type: cursor, kind: pointer, at: [980, 560] }
      timeline:
        - { at: 0,    target: win,   action: fade-in,  dur: 0.4 }
        - { at: 0.6,  target: ptr,   action: move,     to: ask, dur: 0.8, ease: soft }
        - { at: +0,   target: ptr,   action: click }
        - { at: +0.1, target: ask,   action: type,     text: "Add my GitHub", cps: 18 }
        - { at: +0.3, target: camera, action: zoom-to, to: ask, scale: 1.5, dur: 0.9 }
        - { at: +0.2, target: ask,   action: send }
        - { at: +0.4, target: list,  action: insert,   item: GitHub, index: 0 }
        - { at: +0.6, target: camera, action: zoom-to, to: win, scale: 1, dur: 0.9 }
    overlays:
      - { type: footnote, text: "Simulated, with sample data" }
```

- **Element**: `{type, id?, at?, in?, skin?, ...props}`. `type` is a registered element
  name. `id` (`^[A-Za-z][A-Za-z0-9_-]*$`, unique in the scene) is needed only to target
  it. `at` is `[x, y]` or `[x, y, w, h]` in design-space px, or strings with `%`; `in`
  places it inside another element's content box (frames, cards, modals).
  Scene keys: a scene has exactly one of a template key or `canvas`, plus optional
  `overlays`.
  Elements start in their **visible** state unless the timeline's first action on them is
  an enter action (then they start hidden).
- **Timeline entry**: `{at, target, action, dur?, ease?, ...params}`. `at` is seconds from
  scene start, or `"+s"` after the previous entry ends. `target` is an element id,
  `camera`, or (in overlays) any target below. `dur` defaults per action; `ease` is one of
  `linear`, `in`, `out`, `in-out`, `soft`, `spring` (fixed curves, no physics step, so
  frame = f(t) holds). The scene's animation time (for `dur` and `anims`) is the latest
  entry end.
- **Targets** (R2): an element id; a region `[x, y, w, h]`; a template field pointer such
  as `/title/text` (template scenes already tag nodes with their pointer); `box:<name>`
  from capture box files arrives with captures in v0.4.

#### Element and action registries

One registry each, the same shape as v0.1's template registry, so the v0.5 plugin API
(R15) only opens them up. A Python entry holds `name`, `doc`, schema fragment, default
size and the actions it accepts; a JS entry (`reelspec.element(name, {build})`,
`reelspec.action(name, {dur, apply})`) draws it. Names are unique across templates,
elements, actions, skins and themes, so `describe <name>` needs no kind; a unit test
asserts it. Where an element would clash with a v0.1 template (`window`, `terminal`) or a
v0.2 template (`device`), it takes a prefix: every frame element is `frame-<name>`. Each
element or action exists in both registries; a test asserts the Python and JS registries
list the same names.

| Group | v0.2 elements |
|-------|---------------|
| Basics | `text`, `image`, `svg`, `html`, `shape`, `icon`, `logo`, `kbd` |
| Frames | `frame-window`, `frame-browser`, `frame-device`, `frame-terminal` (drawn from skins) |
| UI kit (R19) | `composer`, `bubble`, `button`, `card`, `list`, `modal` (dims a backdrop), `popup`, `consent`, `toast`, `checklist`, `connector-row`, `tooltip` |
| AI | `prompt-box` (= `composer` with a send button), `agent-message`, `thinking`, `tool-call`, `diff`, `file-tree` |
| Annotations | `arrow` (straight, curved, hand), `callout`, `balloon`, `highlight` (box, circle, marker, spotlight), `badge`, `footnote`, `cursor` (pointer, hand, touch) |
| Data | `counter`, `bar` |

Deferred: `qr`, `extension-popup`, `sparkle`, `model-badge`, `sticker` (v0.3);
`sparkline`, `chart` (v0.5, from drawspec).

| Group | v0.2 actions |
|-------|--------------|
| Enter/exit | `fade-in/out`, `slide-in/out` (`from: left…`), `pop-in/out`, `scale-in/out`, `blur-in/out`, `typewriter`, `draw` (paths, arrows) |
| Camera (`target: camera`) | `zoom-to` (`to`, `scale`), `pan` (`to` or `by`), `follow` (`to: <id>` until the next camera entry), `shake` (seeded) |
| Cursor | `move` (`to`), `hover`, `click` (press state 0.12 s), `tap`, `swipe` (`by`), `type` (`text`, `cps`; into the target or the last clicked field), `scroll` (`by`) |
| In place (R19 r4) | `set` (any prop), `insert` / `remove` (list rows slide), `tick` (checkbox), `stream` (agent text, `cps`), `send` (composer text becomes a bubble), `show-tooltip` |
| Emphasis | `pulse`, `wiggle`, `glow`, `spotlight` |
| Data | `count` (`to`, rolls), `grow` (`to`) |

`genie` is deferred to v0.3 (it needs a mesh warp; the others are transforms, opacity,
clip and filters).

#### Overlays on any scene

`overlays:` is a scene-level key (beside `dur`, `transition`, `id`) on templates and
canvases alike: a list of annotation elements plus an optional `timeline`, drawn above the
scene in the same design space. Overlay targets resolve after the scene is built, through
the page's element boxes (the same boxes `measure()` already reports). A `cursor` may be
an overlay, so a cursor can point at a template scene's fields.

#### Skins and themes

Data files, not code: `src/reelspec/skins/*.yaml` and `src/reelspec/themes/*.yaml`, one
entry per name, generic controls only (no copied artwork, R6).

```yaml
# skins/os.yaml
macos-light:
  kind: window
  titlebar: { height: 28, align: center, controls: { side: left, shape: circle, colors: ["#ff5f57", "#febc2e", "#28c840"] } }
  colors: { chrome: "#ececec", content: "#ffffff", ink: "#1d1d1f", line: "#d0d0d0" }
  radius: 10
  font: system-ui
```

- Skins: `macos`, `windows`, `gnome`, `kde`, `ios`, `android` × `-light`/`-dark`;
  `chrome`, `firefox`, `safari`, `edge` (browser chrome over an OS skin);
  `iphone`, `android-phone`, `ipad`, `android-tablet`, `laptop` (device shells);
  `terminal-light`, `terminal-dark`. A frame's `skin` defaults to the board's
  `defaults.skin`, else `macos-light`.
- `theme` is an inline object (v0.1 shape, still valid), a built-in name
  (`default`, `calm`), or a path to a theme file; any of them may carry `extends`. An
  unknown theme name, or a theme file that does not load, is `E-THEME`. Theme
  keys are v0.1's (colours, `radius`, `fonts`) plus `motion`. Colour and font keys follow
  drawspec's theme names so one brand file serves both (R6, R16).
- `motion` (R19): `{ease, enter, exit, scale_in, cursor_speed}`; the `calm` theme sets
  `ease: soft`, `enter: fade-in 0.3`, `scale_in: 0.96`, a warm neutral background and a
  serif heading. Actions without `ease`/`dur` take the motion defaults.
- `defaults.loop: true` (opt-in, so v0.1 output does not change; the `walkthrough` example
  sets it): the timeline ends by returning to the first frame's state, or holds on the final
  card when the last scene is `title` or `outro` (R19 r4).

#### Fonts

`theme.fonts.<role>` (`heading`, `body`, `ui`, `code`) takes:

| Form | Example | Resolution |
|------|---------|-----------|
| Local file | `fonts/Inter.woff2` | read, embedded (v0.1) |
| Google Fonts | `google:Inter` or `google:Inter:400,700` | downloaded once (woff2) into `~/.cache/reelspec/fonts/`, embedded; `--offline` uses only the cache |
| System | `system:Helvetica Neue` | located with `fc-match` (Linux) / the OS font dirs, file embedded |
| Bare family | `Inter` | v0.1 behaviour: a CSS family name, not embedded; `check` reports `W-FONT-UNEMBEDDED` at `info` severity |

The page itself still makes no network request; every font is a data URL before `load`.

#### Templates and canvas presets (R2)

A template may now be defined as a **canvas preset**: a Python function that expands the
template's fields into a canvas scene (elements + timeline) before `load`. v0.2 adds four
R3 templates this way — `steps`, `features`, `device`, `quote` — and they appear in
`scenes`, `describe` and the schema like any template.

**Decision**: the 13 v0.1 templates stay on their v0.1 JS code in v0.2 and are re-implemented
as canvas presets in v0.5, with the plugin API, gated on a still-by-still parity test.
Re-implementing them now would put the whole v0.1 output at risk for no user-visible gain.

#### Schema changes

All additive, in the v1 schema (the full list; T1 adds the scene keys, T5 the theme and
defaults keys):

| Pointer | Change |
|---------|--------|
| `/scenes/*/canvas` | new: `{size?, bg?, elements, timeline?}`; elements and actions from the registries |
| `/scenes/*/overlays` | new: `{elements, timeline?}` or a list of elements, on any scene |
| `/theme` | inline object **or** a string (built-in name or file path) |
| `/theme/extends` | new: built-in name or file path |
| `/theme/motion` | new: `{ease, enter, exit, scale_in, cursor_speed}` |
| `/theme/fonts/*` | string now also accepts the `google:` and `system:` prefixes (role `ui` added) |
| `/defaults/skin` | new: skin name |
| `/defaults/loop` | new: boolean, default `false` |
| `/preset` | adds `blog-walkthrough` |

#### CLI and runtime additions

| Verb / call | Change |
|-------------|--------|
| `reelspec scenes [--kind template\|element\|action\|skin\|theme]` | default `template` (v0.1 output unchanged) |
| `reelspec describe <name>` | any registered name; fields, defaults, accepted actions |
| `reelspec example [name]` | adds `walkthrough` |
| `render`, `still`, `sheet`, `check` | `--offline` (fonts from cache only) |
| page `reelspec.load` | builds canvas scenes and overlays; returns each scene's `anim` as before |
| page `reelspec.boxes(t) -> [{scene, target, box}]` | element boxes at time t, camera applied; used by overlay targeting and motion checks |
| page `reelspec.registry() -> {elements, actions}` | names in the JS registries, for the Python/JS parity test |
| `check --info` | also prints `info` findings (text and JSON); without it they are omitted, so v0.1 `check` output is unchanged |

#### New finding codes

| Code | Severity | When |
|------|----------|------|
| `E-ELEMENT` | error | unknown element `type` (schema reports the pointer) |
| `E-DUP-ID` | error | two elements of one scene share an `id` |
| `E-ACTION` | error | action unknown, or not accepted by the target's element type |
| `E-TIMELINE` | error | an entry ends after a fixed scene `dur`, or two entries drive the same property of one target at once |
| `E-SKIN` | error | unknown skin name, or a skin file that does not load |
| `E-THEME` | error | unknown theme name (built-in or `extends`), or a theme file that does not load |
| `E-FONT` | error | a `google:`/`system:` font that cannot be found (or not in cache with `--offline`) |
| `W-FONT-UNEMBEDDED` | info | a bare family name, so output depends on the machine. `info` is a new severity: exit 0, omitted from `check` output (text and JSON) unless `--info`, so a v0.1 board's `check` output does not change |
| `W-MOTION-FAST` | warning | cursor or camera faster than 1.5 frame widths per second, or a cursor move shorter than 0.25 s (R19) |
| `W-MOTION-CUTS` | warning | more than 1 cut per second in any 3-second window |
| `W-CONTRAST` | warning | text against its measured background below 4.5:1 (3:1 at ≥ 24 px) (R12) |

`E-TARGET` (v0.1) now also covers timeline and overlay targets that name no element,
field pointer or region.

#### Backwards compatibility

- `version: 1` stays: every v0.2 field is additive (`canvas`, `overlays`, theme names,
  font prefixes, `defaults.skin`, `defaults.loop`). A v0.1 board renders byte-identical
  frames in v0.2 on the same machine, and its `check` output is unchanged.
- Gate: baseline frame hashes of every v0.1 example (`examples/readme-demo.yaml`,
  `examples/clean/*`) are committed in `tests/baselines/v01_frame_hashes.json` before the
  engine lands (T1); `v01_frame_hash_diffs == 0` is T2's gate and is re-run as a test in
  T3, T11 and T14. A matching baseline of `check --json` output guards the findings.
- No code is renamed; the schema `$id` stays `…/schema/v1/storyboard.json`.

<!-- -->

> **✎ Notes** · `SPEC › v0.2 contracts`
> _(your notes here — replace this line)_

### v0.3 contracts

v0.3 adds live data and many outputs from one board: typed variables with resolvers (R8),
batch (R9), localization measured in the browser (R10), the GitHub Action (R14), the
elements and the action deferred from v0.2, and reading-paced text (owner feedback
2026-12-17: long static holds after text appears).

#### Pacing: text revealed as it is read

- `defaults.pace`: `reveal` (default) or `hold` (v0.2 behaviour). A scene may override
  it with `pace:`.
- `reveal` shows each readable text block word by word (`defaults.reveal`: `words`
  (default), `lines` or `type`) at `pace_wpm` (default 220 in `reveal`; 180 in `hold`).
  After the last word, the scene holds for `defaults.hold` seconds (default 1.0) plus 0.15 s
  per line of the longest block, capped at 2 s.
- Computed `dur` = animation + reveal + hold. Words already typed by an animation
  (`terminal` commands, `chat`, `type`) count as read during it, not twice.
- Readable blocks are template fields the runtime marks with `data-read` (titles,
  subtitles, captions, items, quotes, bubbles) and canvas `text` elements with no timeline
  entry of their own. A fixed `dur` keeps reveal but never stretches the scene.
- New warning `W-STATIC-HOLD`: a span longer than 2.5 s in which nothing moves and nothing
  is revealed (pointer: the scene).
- Compatibility: v0.2 boards change timing under the new default; the v0.1 baseline test
  renders with `pace: hold`, so its frame hashes stay comparable.

#### Variables (R8)

```yaml
vars:
  name: tabby                                    # plain value, as before
  stars: { from: "gh:stars owner/tabby", type: number, format: compact }  # "1.2k"
  version: { from: "pypi:version tabby", fallback: "2.1" }
  passed: { from: "json:reports/tests.json#/summary/passed", type: number, format: grouped }
  shots: { from: "count:assets/*.png", type: number }
  logo: { value: assets/logo.svg, type: image }
  features: { value: [Fast, Offline, Free], type: list }
```

- Types: `text` (default), `number` (`format`: `compact`, `grouped`, `percent`,
  `fixed:N`), `image` (a path checked like any asset), `colour` (theme token or hex),
  `list` (a field whose whole value is `"{{name}}"` takes the list).
- Precedence, highest first: `--var K=V`, `--vars FILE` (YAML/JSON), environment
  `REELSPEC_VAR_<NAME>`, the header (`value`, then `from`), then `fallback`.
- `{{name}}` works in every string field. `{{t.key}}` is reserved for i18n, and
  `{{row.col}}` for batch columns that aren't declared vars.
- New findings: `E-VAR-TYPE` (value doesn't fit its type or format) and `E-VAR-RESOLVE`
  (resolver failed and there is no fallback; the message carries the resolver's reason).
  `E-VAR` stays for unknown names.

#### Resolvers

Registered like elements, listed by `scenes --kind resolver`, with `describe gh:stars`.

| Resolver | Argument | Source |
|---|---|---|
| `count:` | glob, relative to the board | filesystem |
| `json:` | `file#/json/pointer`, relative to the board | filesystem |
| `env:` | variable name | environment |
| `gh:stars`, `gh:release`, `gh:contributors`, `gh:views` | `owner/repo` | `api.github.com` (`gh:views` needs a token) |
| `npm:version`, `npm:downloads` | package | `registry.npmjs.org`, `api.npmjs.org` |
| `pypi:version` | package | `pypi.org` |

- Results are cached in `.reelspec/cache.json` beside the board, keyed by resolver and
  argument, with `fetched` time (TTL `defaults.var_ttl`, default 3600 s). `--offline`
  uses the cache or the fallback only, and never the network.
- Security: each resolver may reach only its own hosts (above), over HTTPS. There's a
  10 s timeout and a 1 MB response cap. The token comes from `GITHUB_TOKEN` only and is
  never cached, logged or put in output. File resolvers refuse paths outside the
  board's directory.

#### Batch (R9)

```
reelspec batch board.yaml --rows data.csv -o "out/{{row.slug}}" [--formats gif,mp4] [--locale all] [--json]
```

- Rows come from CSV, JSON (array), JSONL or YAML (list). Each column becomes a var for
  that row, ranked between `--var` and `--vars`.
- `-o` must use at least one row column (`E-BATCH-NAME` otherwise). Two rows giving the
  same output path is `E-BATCH-DUP`, raised before anything renders.
- One browser session is reused across rows. A row that fails doesn't stop the others.
  The exit code is 1 if any row failed.
- `--json` prints one line per row: `{"row": 2, "out": "out/b", "ok": false, "findings": [...]}`.

#### Localization (R10)

```yaml
locales: [en, es, ja, ar]        # first = default
scenes:
  - title: { text: "{{t.headline}}", sub: "{{t.sub}}" }
# i18n/es.yaml beside the board:  headline: Tablas bonitas
```

- `--locale es`, or `--locale all` (output gets `.<locale>` unless `-o` uses
  `{{locale}}`). `check` checks every locale by default.
- A missing key or file is `E-I18N-KEY` (pointer to the field, `locale` set).
  Findings gain an optional `locale` key.
- Reading time per locale: words for space-separated scripts, characters / 2 for CJK
  (`ja`, `zh`, `ko`). Reveal uses the same units.
- `defaults.fit: shrink` (or per field `fit:`) lets text shrink down to the preset's
  minimum font size before `E-OVERFLOW`. Each shrink is reported as `I-SHRUNK` (info).
- RTL locales (`ar`, `he`, `fa`, `ur`) set `dir="rtl"` on text. Layouts are not mirrored.
- Script fallbacks: a locale whose text needs CJK, Arabic or emoji glyphs gets the pinned
  Noto family from `reelspec.fonts.lock`. `W-GLYPH-MISSING` fires when the page's
  `document.fonts.check` fails for a block's text.

#### GitHub Action and `build` (R14)

- New verb `reelspec build <glob…> [--manifest .reelspec/manifest.json]` renders only
  boards whose input hash changed. The hash covers the board bytes, i18n files, the
  referenced assets, resolved vars, preset, locale and reelspec version. The manifest
  maps board → hash → outputs and is committed.
- `action.yml` (composite, at the repo root): it installs uv, ffmpeg and Chromium, then
  runs `build`. Inputs: `boards` (glob), `vars-file`, `mode` (`commit` | `artifact` |
  `release`), `formats`, `token`.
  - `commit` pushes the changed outputs and manifest with `[skip ci]`.
  - `release` uploads to the triggering release.
- Every `uses:` is pinned by SHA. `contents: write` is needed only for `commit` and
  `release`, as the example workflow (`docs/action.md`, daily schedule) shows.

#### Elements and action from v0.2's deferred list

| Name | Kind | Notes |
|---|---|---|
| `qr` | element | `text` → matrix computed in Python (`segno`) at resolve; drawn as rects |
| `extension-popup` | element | browser-toolbar popup with a pointer notch, content box like `frame-*`; uses the browser skin |
| `sparkle` | element | a burst of 4-point stars around a target; `burst` action |
| `model-badge` | element | pill with a generic glyph and a model name |
| `sticker` | element | tilted label with outline and drop shadow; `stick` action (scale + settle) |
| `genie` | action | minimises an element into a point or element: 24 horizontal strips, each with its own transform, f(t) |

#### Style variety (owner, 2026-12-17)

Videos from different users should not look alike. One board can pick a full look, and
each part of the look can be swapped on its own:

- **Backgrounds**: `bg` (board `defaults.bg`, scene, or canvas) takes a colour or token
  as before, or `{type, colors?, speed?, seed?, motion?}`. There are at least 12 types:
  `solid`, `gradient`, `mesh`, `aurora`, `grid`, `dots`, `noise`, `blobs`, `waves`,
  `stripes`, `particles`, `bokeh`, `spotlight`, `image`. Each is f(t, seed).
  `motion: none` makes one static and GIF-cheap.
- **Themes**: at least 12 built-in themes with distinct palette, fonts, background, motion
  profile and default transition. That's `default` and `calm`, plus `neon`, `paper`,
  `brutalist`, `retro-terminal`, `glass`, `playful`, `corporate`, `mono`, `sunset`,
  `blueprint`. Themes stay data files, extended with `extends`.
- **Motion profiles**: `theme.motion.profile` is one of `soft`, `snappy`, `bouncy`,
  `typewriter` or `minimal`. It sets the entrance animation, easing and stagger for
  every template and reveal.
- **Transitions**: v0.2's five, plus `push`, `iris`, `blinds`, `flip`, `zoom-blur` and
  `pixelate`.
- **Layouts**: every v0.1 template gets at least two `layout:` variants (for example
  `title`: `center`, `left`, `split`, `big`; `outro`: `center`, `card`). The default is
  unchanged.
- **`style: auto`**: with `--seed N` (default: a hash of the board title), it picks
  theme, background, transition and layouts. The choice is deterministic and printed by
  `check --info`. `reelspec styles -o sheet.png` renders one board in every theme.
- Gate: the pairwise mean pixel distance between the 12 theme stills of one board is at
  least 0.08 (on a 0–1 scale, at 160×90), so no two built-in themes look alike.

#### Backwards compatibility

- `version: 1` stays. The new fields are additive. `pace` changes the default timing of
  existing boards (above). `pace: hold` restores the v0.2 timing exactly
  (frame hashes equal).
- No code is renamed. Every new finding code is new.

<!-- -->

> **✎ Notes** · `SPEC › v0.3 contracts`
> _(your notes here — replace this line)_

### v0.4 contracts

v0.4 brings in real images and company styles. It adds captures with box files, `frame`
and `box:` targets (R11), brand kits (owner, 2026-12-18), and the fixes found while
building v0.3.

#### Brand kits

A brand kit is a theme with a `brand` block, so every existing theme feature still
applies:

```yaml
# themes/acme.yaml
name: acme
extends: default
palette: { bg: "#0b1b2b", ink: "#f4f7fb", accent: "#ff6a3d" }
fonts: { heading: "google:Poppins:700", ui: "google:Inter:400,600" }
brand:
  logo: assets/acme.svg
  lock: [palette, fonts, logo]                    # a board may not override these
  allow: [bg, transition, pace, layout, motion]   # free choices
```

- A board uses it with `theme: themes/acme.yaml` or by name.
- When a board overrides a locked field, `check` gives `E-BRAND-LOCK` (pointer to the
  override). This covers `theme.palette`, `fonts`, and, with `palette` locked, any `bg`
  string (board, scene or canvas, or a background's `colors`) that is no theme token, no
  picture and no palette colour: a named colour, `transparent` or a CSS gradient included.
- `style: auto` under a brand keeps the kit's theme and varies only the `allow` fields;
  this is by design and gives no finding.
- New element `brand-logo`, which draws the kit's logo.
- `reelspec brand import FILE [-o themes/NAME.yaml]` reads:
  - CSS custom properties, `font-family` and `@font-face`
  - design-token JSON (W3C DTCG, Tokens Studio)
  - a Tailwind theme exported as JSON
  - a CSV with `name,value` columns

  It maps names to roles (bg, ink, accent, panel, muted) by keyword and then by
  contrast. It prints the mapping and any roles left unset as `I-BRAND-MAP` findings,
  and writes a theme that `check` validates.
- PDF, DOCX and other prose guidelines: no LLM inside reelspec. The calling agent reads
  the document and fills `reelspec brand template`, a commented theme skeleton. Then
  `check` validates it (contrast, fonts, minimum sizes).

#### Captures and box files (R11)

```
reelspec capture web steps.yaml -o shots/
reelspec capture android|ios|desktop NAME -o shots/
```

- `steps.yaml` for web:
  ```yaml
  url: http://localhost:3000
  size: [1280, 800]
  steps:
    - {goto: /}
    - {click: "#new"}
    - {type: "#title", text: Hello}
    - {wait: 300}
    - {shot: home, boxes: {composer: "#composer", send: "button[type=submit]"}}
  ```
  Each `shot` writes `<name>.png` and `<name>.boxes.json`
  (`{"size": [w, h], "boxes": {"composer": [x, y, w, h]}}`).
- Android uses `adb exec-out screencap -p` and `uiautomator dump` for boxes, keyed by
  resource-id. iOS uses `xcrun simctl io booted screenshot`, with no boxes. Desktop uses
  the OS tool (`screencapture` on macOS; `grim` or `import` on Linux; on Windows, ffmpeg
  `gdigrab`, with `--window TITLE` to capture one app window by its title).
- A missing tool gives exit 2 with an install hint. Credentials are never stored, and
  steps hold no secrets: a `type` may read `{{env:REELSPEC_…}}` only.
- Captures run only when called. `render` never captures.

#### `frame` and `box:` targets

- `reelspec frame in.png -o out.png [--skin macos-dark]` finds and trims a native title
  bar and borders (rows and columns of near-uniform colour at the edges) and keeps the
  content. With `--skin`, it draws the skin's chrome around the content.
- The element `frame-*` also accepts `src: shot.png` with `trim: auto`.
- Targets accept `box:<image-path>#<name>`. The box is scaled to wherever that image is
  drawn (image element, `window` template, `device` screen). An unknown name or a
  missing box file gives `E-TARGET`.

#### Fixes from v0.3

- **Templates scale to the preset's design size,** so 1920-wide and vertical presets
  aren't small. The scale is `min(W/1280, H/720)` for landscape. Vertical presets have
  their own layout rules. Defaults at 1280×720 are unchanged, so v0.1 hashes stay
  equal.
- **Template size knobs** (owner, 2026-12-18): `width` and `height` (px or `%` of the safe area) and `scale` on `window`, `terminal`, `chat`, `compare`, `split` and `device`, so "make the window narrower" doesn't need a canvas rewrite.
- **`numbers` value labels** are measured, so overflow gives `E-OVERFLOW`.
- **`terminal`** sizes its window to its lines (at most the safe area).
- **Non-localized boards** carry no `locale` on findings.
- **The `button` seek-order raster difference** is fixed without changing v0.1 hashes.
- **The README GIF** is committed and rebuilt by `build`.

<!-- -->

> **✎ Notes** · `SPEC › v0.4 contracts`
> _(your notes here — replace this line)_

### v0.5 contracts

v0.5 adds the explainer tools chosen at approval (Option B with X1-a, X2-a, X3-a, X4-a):
motion primitives first, then explainer elements, then the replica boards and the agent
eval. Everything is additive: `version: 1` stays, no existing field changes meaning, and
every committed baseline renders byte-identically on one machine. Every new action and
animated element is evaluated from the timeline at t (frame = f(t)), never from the
previous frame.

#### Property tweens and easing (R24)

```yaml
- { target: box, action: animate, at: 2.0, dur: 0.4,
    to: { fill: accent, rotate: 30, scale: 1.1, opacity: 0.8 },
    ease: [0.2, 0, 0, 1] }          # or a name, or "steps(4)"
```

- `to` keys: `at` (`[x, y]` or `[x, y, w, h]`), `size`, `fill`, `stroke`, `color` (text),
  `opacity`, `rotate` (degrees, any value, free rotation about `origin`, default centre),
  `scale`. Unknown keys give `E-SCHEMA` with a pointer to the key.
- `ease`: a name from the existing motion profiles (`linear`, `ease`, `ease-in`,
  `ease-out`, `ease-in-out`, `spring`), a 4-number `cubic-bezier` list, or `steps(n)`.
  Every timed action accepts the same `ease`.
- Colours tween in OKLab between resolved theme tokens or hex values; the start value is
  the element's value at the action's `at`, computed from the timeline.
- Two `animate` actions on the same key that overlap in time give `E-TIMELINE`.

#### `set`, `grow` and stroke styles (R25)

- `set` takes `text` and any `animate` key, applied at its `at` with no tween, on text
  elements and shapes as well as UI-kit elements.
- `grow` takes `axis: x|y|both` (default `both`), `origin: left|right|top|bottom|center`
  (default `center`) and `to` (px along the axis, or `[w, h]`); it works on `shape`,
  `bar`, `svg`, `image` and `card`.
- Shapes, `svg` and `connector` take `dash: [on, off]`, `stroke`, `stroke-width` and
  `fill: none` (no accent fallback). `fill: shimmer` draws a loading gradient whose phase
  is a function of t.

#### Connectors (R23)

```yaml
- { type: connector, id: wire1, from: inbox.right, to: run.left,
    route: elbow, dash: [4, 4], arrow: end, label: Starts, corner: 8 }
- { target: wire1, action: draw, at: 1.0, dur: 0.6 }
```

- `from` / `to`: an element id, optionally with a port (`top`, `right`, `bottom`,
  `left`, `center`); without a port the nearest side is chosen. `route:
  straight|elbow|curve`; `arrow: none|start|end|both` (default `end`); `label` sits at
  the path's midpoint.
- Endpoints are recomputed from both targets' boxes at t, so a connector follows
  elements that move, grow or animate.
- `draw` grows the stroke from its start (`reverse: true` from the end); the arrow head
  appears when the stroke reaches it.
- An unknown id or port gives `E-TARGET`.

#### Motion along a path (R22)

```yaml
- { target: dot, action: along, path: wire1, at: 2, dur: 1.2,
    repeat: 3, stagger: 0.3, trail: 0.2, rotate: auto }
```

- `path`: a `connector` id, an `svg` element's `path#<id>`, an inline polyline
  `[[x, y], ...]`, or `{ circle: [cx, cy, r], from: 0, to: 360 }` for orbits.
- `target` may be a list of ids: with `stagger`, each starts `stagger` seconds after the
  previous one (travelling dots without stepping copies).
- `repeat: n|loop`; `trail` (seconds) draws a fading tail; `rotate: auto` turns the
  element to the path tangent.
- Position at t is the path length × eased progress; nothing depends on earlier frames.

#### Masks, containers, groups and marquee (R29, R30)

- `wipe-in` / `wipe-out` with `from: left|right|top|bottom|radial` reveal any element by
  a clip that moves with t.
- A container (`card`, `panel`, `frame-device` screen, `group` with `clip: true`) clips
  its children to its box; `modal` takes `scope: <container id>` to dim only that
  container.
- `{ type: group, id: strip, items: [chip1, chip2], clip: false }`: actions on the group
  (`move`, `animate`, fades, `wipe-*`) apply to every item; items keep their own
  actions, composed after the group's.
- `{ target: strip, action: marquee, by: -200, speed: 40 }` scrolls the group
  continuously and wraps, so the strip loops; offset = `(speed × (t − at)) mod span`.

#### `flow` layout (R27, X1-a)

```yaml
- type: flow
  id: pipe
  dir: lr                      # lr | tb
  layout: layered              # the only engine in v0.5; drawspec or ELK may follow
  lanes: [Ingest, Score]       # optional
  nodes:
    - { id: in, text: Input, lane: Ingest, icon: database }
    - { id: clean, text: Clean, lane: Ingest }
    - { id: score, text: Score, lane: Score, at: [900, 300] }   # per-node override
  edges: [[in, clean], [clean, score, { label: ok, dash: [4, 4] }]]   # or `auto` (list order)
  reveal: grow                 # each node appears when the edge reaching it finishes
```

- Layout runs in Python (`src/reelspec/flow_layout.py`) before render: longest-path
  layering, barycentre ordering with a fixed 4 sweeps (ties by declaration order),
  spacing from the theme, lanes as bands, orthogonal edge routes handed to `connector`.
  Same input → same output, with no randomness.
- API: `layout(nodes, edges, dir, lanes, box) -> Layout` where `Layout.nodes[id] = [x, y,
  w, h]` and `Layout.edges[i] = [[x, y], ...]`; pure and testable without a browser.
- Node ids become targetable element ids (`pipe.score`, or the bare id when unique);
  edges are `pipe.e1`… in order.
- `check` gives `E-LAYOUT` (pointer to the node) when two nodes overlap or an edge
  crosses a node after layout and overrides.

#### `chart` element (R26, X3-a)

```yaml
- { type: chart, id: c, kind: line, data: [12, 30, 55, 80],
    labels: [Q1, Q2, Q3, Q4], axes: { y: [0, 100] },
    ref: { y: 80, dash: [4, 4], label: Target }, tip: true,
    highlight: 3, reveal: sweep, dur: 2 }
```

- `kind: bar|column|line|area`; `data` is a list, or `{ series: [{name, data, color}] }`.
- `reveal: sweep` (clip from left to right) or `rise` (values from the baseline), per
  series or per bar with `stagger`; `ref` lines can be moved with
  `{ target: c.ref, action: animate, to: { y: 60 } }`; `tip` draws a dot with a halo at
  the line or area's current end.
- Drawn as SVG by the runtime with no chart library; values at t come from the reveal's
  eased progress.

#### Icons, people and the hand (R28, X2-a)

- `{ type: icon, name: database }` gains about 40 generic service icons, vendored as SVG
  path data in `src/reelspec/assets/icons/` from Lucide (ISC); `LICENSES/lucide.txt` is
  committed and `describe icon` lists the names. No vendor logos.
- `{ type: person, pose: stand|phone-call|laptop|point|wave, talking: true, palette:
  [skin, hair, shirt] }`: SVG parts as data (`src/reelspec/assets/people.yaml`); a pose
  change tweens the arm angles; `talking` opens and closes the mouth as a function of t;
  colours default to theme palette roles.
- `{ type: hand, style: illustrated }` with the existing cursor actions (`click`, `tap`,
  `hover`, `move`): a pointing hand drawn from the same parts, beside the cursor hand.

#### UI-kit additions (R31)

- `checklist` `style: select` (ticks, no strike-through); new `table` (`columns`, `rows`,
  `highlight`), `stepper` (dated timeline rows), `search` (field with a magnifier);
  `type` works on `prompt-box`, `search` and fields.
- `connector-row` items take `button`; `bubble` and list markers take `color`; `card`
  takes `stack: n` (stacked look) and content that sizes to its rows; long `popup`
  titles wrap; `bg: plain` works on every scene, the title scene included.

#### Voice, call and morph (R32, R33)

- `{ type: waveform, bars: 24, level: 0.6 }`, bar heights a seeded function of t;
  `level` can be animated. `{ type: ripple, rings: 3, period: 1.5 }`.
- `frame-device` `screen: call` draws a phone-call screen (name, timer that counts with
  t, buttons).
- `{ target: pop, action: morph, to: consent, dur: 0.5 }`: box, corner radius and fill
  tween from the source to the target's values while the contents crossfade; the target
  stays hidden until the morph ends.

#### Fixes and `check` gaps (R21)

- Non-string scalars where a string is expected (`title: 1`, `on: false`) give
  `E-SCHEMA` with a pointer, never a crash.
- An element whose first action is an exit is visible again after a later entry.
- An `svg` with a box under 8 px on one axis draws at its declared size.
- `counter` measures its final text inside the frame (no false `E-OVERFLOW`).
- `W-CONTRAST` measures text against the topmost painted shape under it, then the
  background.
- Text clipped by a `card` or `list` box gives `E-OVERFLOW` (pointer to the element).
- `terminal` on vertical presets: lines fill at least half the window height and stay
  at or above `E-FONT-MIN` at output width.
- `numbers` long labels on vertical presets give `E-OVERFLOW` (regression board).

#### New finding codes

| Code | Severity | When |
|------|----------|------|
| `E-LAYOUT` | error | `flow` nodes overlap, or an edge crosses a node, after layout |
| `E-TIMELINE` (extended) | error | two overlapping `animate` tweens on one key |

#### Process and gates (R35)

- `arsenal/config.toml`:
  ```toml
  preflight-gate = "bash scripts/preflight.sh"
  ```
  `scripts/preflight.sh` reads `ARSENAL_CHANGED_FILES` and runs `ruff check` and
  `ruff format --check` on the changed Python files, `mypy` (incremental cache), and
  `pytest -q -n auto` on the changed `tests/test_*.py` plus the tests named in
  `tests/selection.toml` for each changed source or runtime file. An empty list runs
  the whole suite (safe fallback). `host-gate` stays as it is.
- `scripts/ci_duration.py --workflow ci.yml --job check --last 3` prints
  `ci_check_job_minutes_median=<float>` from `gh run list` / `gh run view` on the
  default branch; it is the CI-time gate.
- Browser tests added in v0.5 reuse the session page fixture and render at `fps <= 10`.

#### Backwards compatibility

- New names only; no existing element, action or field changes meaning.
- `v01_frame_hash_diffs == 0` and `baseline_frame_hash_diffs == 0` are checked by every
  task that touches the runtime.
- Replica boards stay in project files as eval fixtures (D-15); none is published
  without review.

<!-- -->

> **✎ Notes** · `SPEC › v0.5 contracts`
> _(your notes here — replace this line)_

### v0.6 contracts

v0.6 turns a theme into a mood with dials over seven swappable parts. Palettes become
first-class, every part can be tuned and added from outside the package, and agents read
the catalogue as data (R36–R46).

#### Look resolution (R36)

`theme` keeps every v0.1–v0.5 form: a name, a path, or an inline object with `extends`.
A **look** object is new:

```yaml
theme:
  name: optimistic           # mood theme (or an old name: a named look, frames unchanged)
  tone: dark                 # dials: tone, contrast, energy, roundness, density, depth, texture
  energy: 0.3
  palette: ocean             # parts: a name, a file path, or an inline object
  type: { set: humanist, scale: 1.1 }
  background: { type: radial, center: [0.2, 0.8] }
  surface: glass
  shape: { radius: 20 }
```

- Order, last wins: theme defaults → dials → parts → knobs given inline → scene
  `theme:` → element `style`.
- `resolve_look()` returns the **resolved theme** in today's flat shape (`bg`, `panel`,
  `ink`, …, `fonts`, `motion`, `background`, `surface`, `radius`, `transition`), so the
  runtime and every v0.5 element keep reading the keys they read now.
- `check --info` prints `I-LOOK`, one line per part with its source (built-in, project
  file, plugin).
- Dials are numbers 0–1 or enums. Each theme file maps a dial to knob ranges
  (`energy: {motion.profile: [soft, snappy], transition: [fade, push]}`), so a dial
  means the same everywhere.
- The 12 old theme names are **named looks**: a mood theme plus fixed parts, with the
  values of v0.5. `baseline_frame_hash_diffs == 0` holds them.

#### Palettes (R37)

```yaml
# palettes/ocean.yaml
ocean:
  doc: Deep blue with a warm accent; calm and trustworthy.
  tags: [calm, corporate]
  primary: "#0b5fff"
  secondary: "#00a3a3"      # optional
  neutral: "#5b6472"        # optional; greys are derived from it
  accents: ["#ff8a00"]      # optional
  roles: {}                 # optional full override (v0.5 role names)
```

- Derivation in OKLCH per `tone`:
  - `bg` and `panel` come from `neutral` (light: L 0.98 / 1.0; dark: L 0.16 / 0.22).
  - `ink` and `dim` come from `neutral` and are checked for contrast `>= 7` and `>= 4.5`.
  - `accent` is `primary`, and `accent2` is `secondary`, else the hue rotated 150°.
  - `accent` is lightened or darkened until it has contrast `>= 3` on `bg`.
  - `line`, `shadow` and the code colours (`k`, `s`, `n`) are derived from the above.
- Ramps: `primary.50` to `primary.900` (and the same for `secondary` and `neutral`),
  usable wherever a colour is.
- Colour references anywhere: a role (`accent`), a ramp step (`primary.300`), a CSS
  colour, or `neutral.N`. Neutral colours are always allowed, even under a brand lock.
- `reelspec palette from "#0b5fff,#ff8a00" [-o palettes/NAME.yaml]` writes a palette
  file and prints the derived roles.
- Brand kits: a v0.4 `palette:` block with role names is read as `roles:`, and
  `lock: [palette]` locks the source colours and roles.

#### Parts and their knobs (R38–R41)

| Part | Built-ins | Knobs |
|------|-----------|-------|
| `background` | 14 v0.5 types plus `radial`, `conic`, `duotone`, `halftone`, `contours`, `rays`, `shapes`, `split` (22) | common: `colors`, `stops`, `angle`, `center`, `radius`, `speed`, `drift`, `cycle`, `intensity`, `grain`, `vignette`, `scale`, `seed`, `motion`; plus each type's own |
| `type` | `geometric`, `humanist`, `grotesk`, `editorial`, `classic-serif`, `slab`, `rounded`, `condensed`, `mono-tech`, `handwritten` | `set`, `scale` (0.8–1.4), `weight` (light, regular, bold), per-role overrides (`heading: google:…`) |
| `surface` | `flat`, `shadow`, `glass`, `outline`, `glow` | `blur`, `opacity`, `border`, `elevation` |
| `shape` | — | `radius`, `stroke`, `corner` (round, cut, square) |
| `motion` | profiles `soft`, `snappy`, `bouncy`, `typewriter`, `minimal` | v0.3 keys plus `stagger`, `transition` |
| `density` | `compact`, `normal`, `airy` | `gap`, `padding`, `text_scale` |
| `skin` (per frame) | v0.2 skins | `radius`, `shadow`, `border`, `titlebar {height, style: flat\|gradient\|bevel, align}`, `controls {shape, side, colors}`, colours by role |

Every type set is pinned in `reelspec.fonts.lock` (sha256 per file) and downloaded on
first use. Every knob is in the part's schema with `type`, `range` or `enum`, `default`,
and a doc line. That is the catalogue's source (R44).

#### Mood themes (R40)

Each of `themes/*.yaml` holds: `doc`, `tags`, default parts, the dial-to-knob map, and
`dials` defaults. There are 16 themes: `clean`, `calm`, `bold`, `warm`, `optimistic`,
`technical`, `elegant`, `gentle`, `playful`, `editorial`, `night`, `retro`, `minimal`,
`natural`, `cinematic`, `futuristic`. `default` stays the default and stays unchanged.

#### Project folder and plugins (R42)

```toml
# reelspec.toml (beside the board, or in a parent directory up to the repo root)
[parts]
dir = "reelspec"             # default; holds themes/ palettes/ backgrounds/ skins/ presets/ typesets/ styles/ media/
[plugins]
paths = ["plugins/xpwindow"] # code plugins from this project; nothing else in the folder runs
```

- Data parts are YAML, one entry per name, with the same schema as built-ins. A project
  name shadows a built-in and gives `I-SHADOW`.
- A code plugin is a Python package or a listed path that exposes
  `reelspec_plugin(api)`. It is found through the entry-point group `reelspec.plugins`
  or through `[plugins] paths`.
  ```python
  def reelspec_plugin(api):  # api.version == 1
      api.element(
          Element(
              name="ticket",
              doc="…",
              schema={...},
              actions=("fade-in",),
              style_keys=("radius", "fill"),
              measure=lambda el: (320, 120),
          ),
          js="ticket.js",
      )
      api.action(...)
      api.background(...)
      api.transition(...)
      api.resolver(...)
      api.check(...)
      api.preset(...)
  ```
- JS files are read by the Session and injected after the built-in scripts. They call
  `RS.register.element(name, def)` (the v0.5 runtime registry). The page still makes no
  network request.
- Built-in modules register through the same `api`.
- `E-PLUGIN` reports a load error, an `api` version mismatch, a missing JS file or a name
  clash between two plugins, with the plugin's path.
- `measure(el) -> (w, h)` is optional in v0.6. v0.7 layout calls it.

#### `styles:` and `class:` (R43)

```yaml
styles:                        # board, scene, or a styles/ part file
  card: { radius: 24, shadow: none }          # by element type
  ".cta": { fill: accent, font: heading }     # by class
  "#hero": { padding: 32 }                    # by id
  variants: { pill: { radius: 999 } }         # used as `variant: pill`
```

- `Element.style_keys` lists the keys an element accepts. The runtime applies them
  through one helper in `styles.js`.
- Specificity: type < class < id < the element's own `style:` field.
- An unknown key gives `E-STYLE` (pointer, the keys allowed). An unknown variant gives
  `E-STYLE` too.

#### Discovery and MCP (R44, R45)

| Command | Output | Budget |
|---------|--------|--------|
| `reelspec options [PART]` | one line per entry: `name — doc [tags]`, then knobs `key: range (default)` with `PART` | all `<= 2,500` tokens |
| `reelspec options --json` | the whole catalogue with sources | — |
| `reelspec tune BOARD` | per part: current value and source, 3 nearest alternatives by tags and distance, top 3 dial moves, and `add your own: reelspec new KIND NAME` | `<= 600` tokens |
| `reelspec new KIND NAME` | a commented skeleton in the project folder (`theme`, `palette`, `background`, `skin`, `typeset`, `element`, `action`), and `reelspec.toml` if missing | — |
| `reelspec looks BOARD -o sheet.png [--themes …] [--dial energy=0,1]` | grid of stills | — |

MCP server (`reelspec mcp`, stdio): `list_scenes`, `describe`, `get_schema`,
`get_example`, `validate_storyboard`, `render_still`, `render_sheet`, `render_video`,
`list_options`, `tune_board`, `scaffold`. Each tool wraps the CLI function and returns
the same text or JSON.

#### New finding codes

`I-LOOK` (resolved look), `I-SHADOW` (a project part shadows a built-in), `E-PLUGIN`,
`E-STYLE`, `E-PALETTE` (a source colour that does not parse, or a role that cannot reach
its contrast), `E-PART` (an unknown part name or knob).

#### Backwards compatibility

- `version: 1` stays, and all new fields are additive.
- Old theme names, `extends` and v0.4 brand files resolve to the same flat theme as in
  v0.5, so frame hashes are equal.
- No finding code is renamed.

<!-- -->

> **✎ Notes** · `SPEC › v0.6 contracts`
> _(your notes here — replace this line)_

### v0.7 contracts

v0.7 places elements without coordinates, brings the user's own images and videos in,
adds story elements for presentations and marketing, renders drawspec diagrams as a
scene, and closes the replica gap (R47–R51). These contracts refine the r8 outline.

#### Layout (R47)

Containers are elements. Children come inline under `items:`, or by `in: <container id>`
as today; the loader turns `items:` into `in:` with list order, so there is one internal
form and timelines target children by `id` as before.

```yaml
canvas:
  layout: page                 # root container: stack | row | grid | page (default: none = v0.6 absolute)
  elements:
    - { type: heading, slot: top, text: "Q3 in numbers" }
    - type: row
      slot: main
      gap: loose               # density step (tight | normal | loose) or px
      align: center            # start | center | end | stretch
      items:
        - { type: kpi, id: rev, value: 4.2, suffix: "M", trend: up }
        - { type: kpi, id: users, value: 120000, trend: up }
    - { type: quote, slot: aside, text: "…", author: "…" }
    - { type: label, text: "+38%", below: rev, align: center }
```

- Containers: `stack` (column), `row`, `grid` (`cols`, `rows` or `min: 240`), `split`
  (`ratio: 0.6`, two children), `overlay` (children on top of each other), `center`.
  Keys: `gap`, `pad`, `align`, `justify`, `wrap`, and `size` (`[w, h]`, `fill` or `fit`).
- `page` is a grid with slots `top`, `main`, `aside`, `bottom`; an empty slot takes no space.
- Relations on any element: `below`, `above`, `beside` (`side: left|right`), `near`
  (side chosen to stay in the safe area) and `align: {to: id, edge: left|center|right|top|middle|bottom}`,
  each with an optional `gap`. A related element leaves the flow and is placed from the box
  of its target.
- `at` still wins: an element with `at` is absolute inside its parent, as in v0.6.
- The default gap comes from the `density` part (T7 of v0.6), so a denser look packs tighter.
- Layout is computed **once per scene, at t = 0, with final content** (full text, last
  count-up value, every list item). Actions animate with transforms and opacity only, so
  boxes never move with t and frame = f(t) holds.
- Order: CSS flex/grid in the page → read boxes → relations in dependency order →
  boxes frozen. A relation cycle or a relation to an unknown id is `E-LAYOUT` with the cycle.
- Boards with no `layout`, `items`, `slot` or relation render exactly as in v0.6
  (`baseline_frame_hash_diffs == 0`).

#### Boxes read back (R47)

- `Session.measure()` returns every element's frozen box `[x, y, w, h]` in design space.
- `check` uses them: `E-OVERFLOW` for a laid-out element past the safe area, `W-OVERLAP`
  for siblings that overlap outside an `overlay`, `W-CROWDED` when a container's content
  needs more than its box at the smallest allowed font (`fit: shrink` first).
- Camera `focus`, connectors, cursors and `box:`-style targets take laid-out ids unchanged.
- `reelspec check BOARD --boxes` prints `scene/id x y w h`, one line each (an agent reads
  where things landed without a still).
- A plugin's `measure` hook (v0.6 API) gives the size for static checks when no browser runs.

#### Media (R48)

```yaml
- { type: video, src: demo.mp4, trim: [2.5, 8], speed: 1.25, loop: true,
    fit: cover, focal: [0.6, 0.4], kenburns: in, tint: { color: primary, alpha: 0.25 } }
background: { type: video, src: media/loop.mp4, fit: cover, tint: { color: bg, alpha: 0.5 } }
- { type: image, src: team.jpg, fit: cover, focal: [0.5, 0.3], kenburns: { from: 1.0, to: 1.15, pan: [0.4, 0.5] } }
```

- `src` is a local path, resolved against the board's folder, then `<project>/media/`
  (the folder that holds `reelspec.toml`). URLs are refused (`E-MEDIA`); web content
  comes through `capture`.
- `fit`: `cover | contain | fill`; `focal`: the point kept in view under `cover`, 0–1.
- `kenburns`: `in | out | left | right` or `{from, to, pan}`, eased over the element's time on screen.
- `tint`: a colour reference (role, ramp step or CSS colour, validated in Python) and alpha.
- Video frames are extracted by ffmpeg at the render fps and at most 2× the drawn box,
  into the cache keyed by `sha256(file) + trim + speed + fps + size`. The page shows frame
  `floor((t − start) × speed × fps)` (modulo the clip with `loop`, held on the last frame
  without). Audio is dropped (D-3).
- `E-MEDIA`: file missing or unreadable, format ffprobe cannot read, `trim` past the
  clip's end, or a URL. `W-MEDIA-SIZE`: the clip's estimated share of the GIF budget
  (it feeds `E-SIZE-BUDGET` as well).

#### Story elements (R49)

Each is a plugin-API element with a schema fragment, docs line, style keys, `measure`,
reverse-seek-safe draw and palette roles only (no raw colours in the defaults):

| Element | Key fields | Motion |
|---|---|---|
| `kpi` | `value`, `from`, `prefix`, `suffix`, `format` (locale), `label`, `trend: up\|down\|flat`, `delta` | count-up, trend arrow in |
| `growth` | `series` (`[[label, value], …]`), `highlight: last`, `note`, `kind: line\|bar\|area` | draws on, last point pulses; a preset over `chart` |
| `timeline` | `items: [{date, title, text}]`, `orient: horizontal\|vertical`, `now: <index>` | line draws, milestones pop in turn |
| `quote` | `text`, `author`, `role`, `avatar` (image) | text reveal, author fades |
| `team` | `people: [{name, role, photo}]` (initials when no photo), `cols` | staggered in |
| `logo-wall` | `logos: [src …]`, `cols`, `marquee: false` | staggered or marquee (no built-in vendor logos, R6) |
| `feature-grid` | `items: [{icon, title, text}]` (Lucide subset), `cols` | staggered in |
| `before-after` | `before`, `after` (image or element id), `split: 0.5` | wipe handle moves |
| `cta` | `text`, `button`, `url` (shown as text) | button pulse |

The agent turns a brief into a board; reelspec has no LLM inside. Four example boards
ship in `examples/stories/`: growth story, product launch, team intro, investor update.

#### drawspec diagram (R50)

```yaml
- { type: diagram, src: flow.json, reveal: nodes, order: [api, queue, worker] }
```

- `spec:` (inline drawspec document) or `src:` (a `.json`/`.yaml` file). Rendered to SVG
  by the `drawspec` package, an optional extra (`reelspec[drawspec]`, pinned); without it,
  `E-DIAGRAM` with the install hint. drawspec's own validation errors come back as
  `E-DIAGRAM` with their pointer under the element's.
- The board's resolved palette and type set are passed as a drawspec theme (the
  `theme.py` name mapping, in reverse), so diagram and video match.
- `reveal: all | nodes | edges | steps`, in `order` or drawspec's order. drawspec SVG
  carries no ids today (checked with 0.6.0), so drawspec gains `data-id` on each node and
  edge group (`data-id="a"`, `data-id="a->b"`), released before T8 and pinned as the
  minimum version (owner's choice, 2026-12-21). The page reveals and targets those groups;
  `<diagram id>#<node id>` is a camera and connector target.
- A `diagram` canvas preset (one diagram, title, camera tour) is the "scene" form.

#### Replica gap (R51, issue #162)

- Palette emphasis: `emphasis: accent | series` on lists, tiles, stages and connectors
  colours items from the palette's series ramp (colour-coded stages) or picks the accent
  for one highlighted item; contrast checked as in the v0.6 matrix.
- The dense secondary scenes of P1, P4 and P7 are rebuilt with layout containers, and
  P8's beat order is fixed. Boards stay in project files (D-15).
- Steadier scoring: two cold reviewers per replica, same rubric and frame times, score =
  their mean; a gap over 1 point triggers a third.

#### Discovery and docs

- `options` and `describe` list containers, relations, media knobs and story elements;
  the `options` cap stays `<= 2,500` tokens (details stay in `describe`).
- The skill gets a "presentations" loop (brief → outline → board with layout, no
  coordinates), and rules: containers before `at`, media under `media/`, check `--boxes`
  after the first `check`.

#### New finding codes (v0.7)

`E-LAYOUT`, `W-OVERLAP`, `W-CROWDED`, `E-MEDIA`, `W-MEDIA-SIZE`, `E-DIAGRAM`.

#### Backwards compatibility (v0.7)

- `version: 1` stays; every field is additive. A v0.6 board renders byte-identical.
- `at`, `in`, groups, connectors and camera targets keep their meaning.
- drawspec stays optional; the core install does not grow.

<!-- -->

> **✎ Notes** · `SPEC › v0.7 contracts`
> _(your notes here — replace this line)_

## §6 Risks & Validation

| Risk | Likelihood | Impact | Mitigation | Validation |
|------|-----------|--------|------------|------------|
| Frames differ between runs (fonts load late, animations use wall-clock, random seeds) | Med | High | Fonts inlined and awaited (`document.fonts.ready`) before the first seek; no `Date`/`requestAnimationFrame` in the runtime; seeded PRNG. Rollback: none needed, the test fails before merge | unit: byte-identical frames test on the reference example |
| Text measured in Python disagrees with the browser | Med | High | All fit checks measure in the page (`measure()`); Python only does static checks | integration: seeded overflow corpus, recall 1.0 |
| Playwright/Chromium version drift changes rendering | Med | Med | Pin `playwright` in `pyproject.toml`; golden frames compared with a small tolerance, not bytes, across machines | integration in CI |
| GIF over budget at README size | Med | Med | `E-SIZE-BUDGET` estimate before encoding; palette and fps from the preset; encoder settings in one place | perf: reference GIF `<= 5 MB` |
| Platform sizes go stale | High | Low | `source` + `verified` date per preset; a check warns when `verified` is older than a year | unit: every preset has both fields |
| Porting promo.cjs loses a scene's behaviour | Low | Med | Port scene by scene; a still per scene compared by eye in the sheet; promo.cjs stays in the repo until v0.1 ships (D-7) | manual: sheet review per template |
| CI lacks Chromium or ffmpeg time budget | Med | Med | CI installs both once with cache; render tests use a 2-scene board at low fps | CI job duration `<= 5 min` |
| Rendering differs between CI and local machines (fonts, GPU, Chromium build) | Med | Med | Byte-identical is required only on one machine (criterion 2); cross-machine tests compare with a tolerance; fonts always embedded | integration in CI |
| ffmpeg or Chromium missing where reelspec runs | Med | Med | `check` needs only Chromium; render prints an install hint and exits 2; CI installs both | unit: missing-binary test |
| Agents write invalid boards (token cost) | Med | Med | Short schema docs per template (`describe`), examples, findings with pointers; measured by the eval task | eval: 4 of 5 trials pass in ≤ 2 tries |
| (v0.2) Canvas timelines break frame = f(t) (stateful actions such as `insert`, `stream`, `follow`) | Med | High | Every action is evaluated from the timeline at t, never from the previous frame; reverse-order seek test on every action. Rollback: revert the action's PR | unit: reverse-seek byte-identical frames per action |
| (v0.2) v0.1 boards render differently after the engine lands | Med | High | Templates keep their v0.1 JS; baseline frame hashes of every v0.1 example committed in T1 and compared in T2, T3, T11, T14 (on one machine); `W-FONT-UNEMBEDDED` is `info`, hidden by default. Rollback: revert the offending PR | integration: `v01_frame_hash_diffs == 0` |
| (v0.2) Google Fonts download makes renders flaky or network-dependent | Med | Med | Download only in `resolve`, cached with the file hash; `--offline`; the page never fetches; tests use a local fixture server | unit: offline render with warm cache |
| (v0.2) Google Fonts serves a different file later (new version, subsetting), so the same board renders differently | Med | Med | Pin each `google:` font by file hash (sha256) in a committed `reelspec.fonts.lock` beside the board; a hash mismatch is `E-FONT` unless `--update-fonts`; the cache is keyed by hash | unit: changed fixture file reports `E-FONT`; locked render byte-identical |
| (v0.2) Continuous camera and blur make GIFs large and renders slow (every frame differs, dithering noise) | High | Med | `E-SIZE-BUDGET` estimate includes camera motion; blur and shake off the `blog-walkthrough` defaults; encoder settings tuned on the walkthrough; render time measured | perf: walkthrough GIF `<= 5 MB`, render `<= 120 s` on CI |
| (v0.2) Skins look like copied OS or browser artwork (R6) | Low | High | Skins are data (sizes, colours, generic shapes); no logos or icon files from vendors; review each skin still in the sheet | manual: skin sheet review |
| (v0.2) Element names clash with template names (`window`, `terminal`, `device`), so `describe` and scene keys are ambiguous | High | Med | Frame elements are `frame-<name>`; one name space across all registries | unit: names unique across all registries |
| (v0.2) Element and action surface too big for agents (token cost) | Med | Med | `describe` per name, `scenes --kind`, the walkthrough example; v0.2 eval on canvas prompts | eval: 4 of 5 trials pass in ≤ 2 tries |
| (v0.2) Camera zoom makes text checks wrong (text fits at scale 1 but is clipped or too small under zoom) | Med | Med | `measure()` reports camera scale; `E-FONT-MIN` uses the smallest on-screen scale of each node, overflow uses scale 1 | unit: zoomed defect board |
| (v0.2) Motion thresholds (`W-MOTION-FAST`, `W-MOTION-CUTS`) flag good videos | Med | Low | Warnings only; thresholds in one constants block, tuned on the walkthrough and studied references | unit: clean corpus has 0 motion findings |
| (v0.3) Resolver calls make renders flaky or leak a token | Med | High | Cache with TTL, `--offline`, `fallback`; host allowlist per resolver; token from env only and never written; tests use recorded responses, no network | unit: allowlist and redaction tests; fixture resolvers |
| (v0.3) Reveal pacing makes videos longer or feel slow | Med | Med | Reveal at 220 wpm with a short capped hold; `W-STATIC-HOLD`; `pace: hold` per board | gate: `max_static_hold_s <= 2.0` and total length within +10 % on clean examples |
| (v0.3) Locale text overflows only in production languages | Med | Med | `check` runs every locale; `fit: shrink` to the minimum size; findings carry `locale` | gate: locale fit corpus, 0 misclassified |
| (v0.3) The Action rewrites outputs every run (noise commits) or commits with too much power | Med | Med | Input hash manifest; `[skip ci]`; write permission only in `commit`/`release` modes; SHA-pinned actions | gate: `unchanged_boards_rerendered == 0` |
| (v0.3) All generated videos look alike | High | Med | 14 backgrounds, 12 themes, motion profiles, 11 transitions, layout variants, `style: auto` with a seed | gate: `min_theme_pair_distance >= 0.08` |
| (v0.4) Brand import maps colours to the wrong roles | Med | Med | Keyword then contrast mapping; every mapping printed as `I-BRAND-MAP`; result validated by `check` (contrast) | gate: fixture kits map to expected roles |
| (v0.4) Captures leak secrets or hit unintended hosts | Low | High | Steps run only on explicit `capture`; `type` reads only `REELSPEC_*` env; no credential storage; URL is the user's | unit: steps schema refuses other env names |
| (v0.4) Template scaling changes v0.1 frames | Med | High | Scale is 1 at 1280×720; v0.1 baseline hashes re-checked | gate: `v01_frame_hash_diffs == 0` |
| (v0.5) New primitives change existing frames | Med | High | New code paths only run for new names; every task touching the runtime compares v0.1 and v0.2–v0.4 baselines. Rollback: revert the task's PR | gate: `v01_frame_hash_diffs == 0`, `baseline_frame_hash_diffs == 0` |
| (v0.5) Connectors, `along`, marquee and tweens on moving targets break frame = f(t) | Med | High | Positions computed from the timeline at t (target boxes, path length, modulo for loops); no state kept between frames | unit: `reverse_seek_diffs == 0` per new action and element |
| (v0.5) Auto-layout looks poor on dense graphs or back edges | Med | Med | Fixed fixture set of 12 graphs; per-node `at` override; `E-LAYOUT`; other engines possible behind `layout:` | gate: `node_overlaps == 0`, `edges_through_nodes == 0`, layout `<= 200 ms` |
| (v0.5) Icon or figure licences, or vendor look-alikes (R6) | Low | High | Lucide (ISC) subset only, licence file committed; people drawn from own parts; no logos; reviewed in a sheet | unit: every vendored icon listed in the licence manifest |
| (v0.5) People figures look amateurish | Med | Med | Owner-reviewed proofsheet of the poses before the replica task starts | manual: pose sheet verdict recorded |
| (v0.5) Closeness scoring is subjective | High | Med | Fixed rubric with anchors; same frame times for reference and render; a cold reviewer with no history; scores and reasons committed | gate: `boards_scoring_4_plus >= 8` and `min_board_score >= 3` |
| (v0.5) CI time grows with new browser tests | High | Med | One page per worker, `fps <= 10`, `--durations=10` watched per task; the CI-duration script is a gate | gate: `ci_check_job_minutes_median <= 15` |
| (v0.5) The fast gate misses a breaking test (selection too narrow) | Med | Med | Empty or unknown change selects the whole suite; `tests/selection.toml` maps runtime files to their browser tests; full `host-gate`/CI still runs before merge | unit: preflight selection tests |
| (v0.5) SKILL.md grows past its cap or agents fake motion anyway | Med | Med | Details in `describe`; an "explainers" loop of at most 40 lines; agent eval v0.5 judged for faked motion | gate: `skill_md_lines <= 400`; eval `>= 4` of 5 |
| (v0.5) The skill-workshop plugin is not installed | High | Low | Install it for the skill task, or apply its checklist by hand and record that in the PR | manual: checklist recorded in the PR |
| (v0.5) Replicas of third-party GIFs read as copies | Low | High | Generic text, no logos, no copied artwork; boards stay in project files (D-15); examples reviewed before publishing | manual: cold reviewer checks each board |
| (v0.6) The look model changes old frames | Med | High | Old names are named looks with v0.5 values; the resolver output is compared key by key with v0.5's on every old theme; baselines are compared in every runtime task. Rollback: revert the task's PR | gate: `baseline_frame_hash_diffs == 0` |
| (v0.6) Dials and palettes give unreadable mixes | Med | High | Derived ink and accent are checked for contrast; a matrix test of theme × palette × tone | gate: `contrast_failures == 0` |
| (v0.6) The plugin API freezes too early | Med | Med | `api: 1`; built-ins register through it (dogfood); the `measure` hook comes in advance; the fixture plugin covers every kind | gate: `fixture_parts_missing == 0` |
| (v0.6) A project folder runs unexpected code | Low | High | Only installed entry points and `[plugins] paths` run; data parts are parsed with `yaml.safe_load` only; JS is injected only from loaded plugins | unit: an unlisted `.py` in the folder is never imported |
| (v0.6) The catalogue costs agents too many tokens | Med | Med | One line per entry; knobs only with `PART`; details in `describe` | gate: `options_tokens <= 2500`, `tune_tokens <= 600` |
| (v0.6) Agents invent knobs that do not exist | Med | Med | `E-PART` with the allowed names; the eval checks knob names against `options --json` | gate: `look_eval_passes >= 4` |
| (v0.6) Matrix tests make CI slow | High | Med | Contrast is computed in Python (no browser); the pixel-distance tests use 160×90 stills of one board | gate: `ci_check_job_minutes_median <= 15` |
| (v0.6) The font lock grows | Med | Low | 10 type sets with 2–3 families; download on first use; CI caches | unit: every set is pinned |
| (v0.7) Layout changes old frames | Med | High | Layout code runs only for boards that use `layout`, `items`, `slot` or a relation; baselines compared in every runtime task. Rollback: revert the task's PR | gate: `baseline_frame_hash_diffs == 0` |
| (v0.7) Boxes move with t (text reveal, count-up) and break frame = f(t) | Med | High | Layout once per scene at t = 0 with final content; actions use transforms and opacity only | unit: `reverse_seek_diffs == 0`, laid-out boxes equal at t = 0 and t = end |
| (v0.7) Laid-out scenes look crowded or misaligned | Med | Med | Gap from `density`; `W-OVERLAP`, `W-CROWDED`; owner preview sheet before merge | gate: `layout_fixture_box_error_px <= 1`; manual sheet verdict |
| (v0.7) Video makes GIFs huge and renders slow | High | Med | Frames extracted once at fps and ≤ 2× box, cached by hash; `W-MEDIA-SIZE` feeds `E-SIZE-BUDGET`; MP4 recommended for video-heavy boards | perf: 10 s board with a video background renders `<= 90 s` on CI |
| (v0.7) ffmpeg on user files is an attack surface | Low | Med | Local paths only (no URLs), ffprobe before extract, fixed argument lists (no shell), timeouts | unit: URL and missing-file `E-MEDIA`; extract runs with `shell=False` |
| (v0.7) drawspec changes its output or drops `data-id` | Med | Med | Minimum version pinned; a drawspec test keeps `data-id` on every node and edge; reelspec diagram tests skip with a reason when drawspec is missing | unit: fixture diagram has a `data-id` group per node and edge |
| (v0.7) Story elements look generic or like slides | Med | Med | Motion per element (count-up, draw-on, wipe); preview sheet to the owner before merge; example boards reviewed | manual: owner sheet verdict |
| (v0.7) Replica scores stay noisy | High | Med | Two cold reviewers per replica, mean, third on a gap over 1 | gate: `replica_mean_score >= 3.5` and `replica_min_score >= 3` |
| (v0.7) CI time grows with media and layout tests | High | Med | Tiny fixture clips (≤ 1 s, 160×90); layout fixtures as one page; fast gate per push | gate: `ci_check_job_minutes_median <= 15` |

<!-- -->

> **✎ Notes** · `SPEC §6`
> _(your notes here — replace this line)_


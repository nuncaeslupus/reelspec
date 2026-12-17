# Specification: reelspec — promo videos from a checked storyboard

**Date**: 2026-12-16
**Ticket / PR**: #1
**Author**: Ivan (decisions), Claude (draft)
**Revision**: 4
**Status**: draft (r4 awaiting Ivan's review; r3 approved 2026-12-17)
**Revision log**:
- r1 — first draft, from the exploration and design drafts in the project thread
- r2 — all thread decisions folded in as R1–R18; D-8 agreed (Python); approved by Ivan in the project thread
- r3 — R19 product-walkthrough style proposed, from the Anthropic GIF reference Ivan shared; approved by Ivan with user-chosen fonts added
- r4 — 15 Anthropic article GIFs/videos studied (11 articles, Dec 2026): R19 extended (in-place state changes, loop, disclaimer, sizes); R20 animated-explainer style added

---

## 1. Problem statement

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

## 2. Systems & Impact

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

## 3. Options

Storyboard format and features are fixed by D-1 to D-7. The open choice is the stack (D-8).
In every option the frame is drawn by an HTML/JS page in Chromium (as in promo.cjs);
the options differ in the language of everything around it.

### Option A: Keep promo.cjs, add a schema (Conservative)

- **Description**: one Node script, grow it scene by scene, add a JSON Schema and a `check` mode.
- **Scope**: promo.cjs.
- **Effort**: Small
- **Tradeoffs**: fastest start; a single file cannot hold plugins, presets, i18n and captures; no MCP story.
- **Compatibility**: keeps current scene names (contradicts D-6).

### Option B: Python core, like drawspec (Recommended)

- **Description**: Python package (`reelspec`, uv, typed) with CLI, validator, presets, resolvers, checks, MCP server; Playwright for Python drives the JS runtime page; ffmpeg encodes.
- **Scope**: new package; promo.cjs drawing code becomes `runtime/` (JS).
- **Effort**: Medium
- **Tradeoffs**: same toolchain, layout, schema style, MCP shape and arsenal python skills as drawspec, so the two tools stay comparable and drawspec can be imported in-process for diagram scenes; two languages (Python + runtime JS); `npx` users install via `uvx`/`pipx` instead.
- **Compatibility**: new format (D-6).

### Option C: TypeScript core on Node

- **Description**: one language end to end; Playwright, MCP SDK and npm are native; schema generated from types.
- **Scope**: new package; promo.cjs ported to TS.
- **Effort**: Medium
- **Tradeoffs**: single language and smooth `npx`; diverges from drawspec's conventions and tooling; drawspec only reachable as a subprocess.
- **Compatibility**: new format (D-6).

### Comparison

| | Option A | Option B | Option C |
|---|---|---|---|
| Effort | Small | Medium | Medium |
| Risk | High (dead end) | Low | Low |
| Completeness | Low | Full | Full |
| Compatibility with drawspec conventions | Low | High | Medium |
| Maintenance | Poor | Good (one toolchain with drawspec) | Good |

## 4. Recommendation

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

*R19. Product-walkthrough style* (approved by Ivan in r3; reference: Anthropic's product GIFs, 1080×608, about 18 s).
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

*R20. Animated-explainer style* (r4, draft; about half of the studied references are animated diagrams, not product UI).
- A diagram stays on screen and steps through states instead of cutting: the active node is highlighted (fill, border, soft pulse) while the rest is muted.
- A token or dot travels along a connector to show flow; event labels pop up as pills above a track.
- Data grows in place: bars rise, lines draw, an area fills, a threshold line moves, a maze or grid fills progressively.
- A caption line under the figure changes with each step, in sync with the state.
- Side-by-side or stacked before/after panels with the same timeline, for comparisons.
- Built on R16 (drawspec): each step is a list of style or data changes on named drawspec elements, so it needs no new drawing model.

**Milestones**: v0.1 format + schema + runtime port + presets + check + still + sheet + skill;
v0.2 canvas, elements, actions, skins, cursor, camera; v0.3 vars + resolvers, batch, i18n, GitHub Action;
v0.4 captures and `frame`; v0.5 MCP, plugin API, drawspec scene. Audio later.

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
| D-10 | R19 extended and R20 animated-explainer style added, from 15 studied references | proposed | 2026-12-17 |

---

> Sections 5–6 (contracts, risks) are appended by `design`.

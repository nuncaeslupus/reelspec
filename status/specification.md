# Specification: reelspec — promo videos from a checked storyboard

**Date**: 2026-12-16
**Ticket / PR**: #1
**Author**: project owner (decisions), Claude (draft)
**Revision**: 4
**Status**: approved (2026-12-17, revision 4) — without annotations (Option B, accepted by the owner in the project thread)
**Revision log**:
- r1 — first draft, from the exploration and design drafts in the project thread
- r2 — all thread decisions folded in as R1–R18; D-8 agreed (Python); approved by the owner
- r3 — R19 product-walkthrough style proposed, from the owner's Anthropic GIF reference; approved with user-chosen fonts added
- r4 — 15 Anthropic article GIFs/videos studied (11 articles, Dec 2026): R19 extended (in-place state changes, loop, disclaimer, sizes); R20 animated-explainer style added; approved with Option B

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
| D-10 | R19 extended and R20 animated-explainer style added, from 15 studied references | agreed | 2026-12-17 |

---

## 5. Contracts

reelspec has no network API or database in v0.1. Its contracts are the storyboard format,
the CLI, the Python ↔ runtime-page bridge, the presets file and the findings format.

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

### Findings (output of `check`, and of load errors)

```json
{"ok": false,
 "findings": [
  {"pointer": "/scenes/2/title/text", "code": "E-OVERFLOW", "severity": "error",
   "message": "text needs 3 lines at 28px; box holds 2", "locale": "en", "scene": 2}
 ]}
```

- `severity`: `error` (fails `check`, exit 1) or `warning` (exit 0, printed).
- v0.1 codes: `E-SCHEMA`, `E-VERSION`, `E-ASSET`, `E-VAR`, `E-TARGET`, `E-OVERFLOW`, `E-FONT-MIN`, `E-SAFE-AREA`, `E-LENGTH`, `E-SIZE-BUDGET`, `E-RUNTIME`, `W-READING-TIME`. Codes are stable: new ones are added, none renamed.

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

### Python ↔ runtime page

| Caller | Callee | Protocol | Contract | Failure handling |
|--------|--------|----------|----------|-----------------|
| `reelspec.render` (Python) | `runtime/index.html` in Chromium | Playwright `page.evaluate` | `reelspec.load(board) -> {scenes:[{id, start, dur}], total}`; `reelspec.seek(t) -> void` (synchronous, frame = f(t)); `reelspec.load` also returns each scene's `anim` seconds, and `reelspec.anims(board) -> [seconds]` gives them without building; `reelspec.measure() -> [{pointer, locale, box, needed, lines, fontPx}]` per text node | JS exception → `E-RUNTIME` finding with the stack; timeout 30 s per call |
| `reelspec.render` | `ffmpeg` on PATH | subprocess | JPEG frames dir → MP4 (H.264, yuv420p) and GIF (palettegen + paletteuse) at the preset's fps and GIF width | missing binary → exit 2 with install hint; non-zero ffmpeg exit → stderr tail |
| `reelspec.resolve` | board files | filesystem | fonts and images are embedded as data URLs before `load`, so the page makes no network requests | missing file → `E-ASSET` |

The board passed to `load` is the resolved board: vars substituted, assets inlined,
every scene carries its `dur`: Python asks the page for animation times (`anims`), adds reading time, and passes the result to `load`. Reading time counts whitespace-separated words of the default locale (per-locale and CJK counting arrive with i18n in v0.3).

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

### Database migrations

None: reelspec stores no data.

## 6. Risks & Validation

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

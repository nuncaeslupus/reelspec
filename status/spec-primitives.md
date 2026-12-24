# Specification: primitives for any type of video

**Date**: 2026-12-24
**Author**: Claude, for Ivan
**Revision**: 5
**Status**: approved (2026-12-24, revision 5), without annotations
**Revision log**:
- r1: first draft. Scope chosen by the owner on 2026-12-24: "1, 2 and 3" of the proposed list, sound left out, and drawspec for graphics and diagrams
- r2: one tool for the user. The owner did not like two versions of the same thing, so reelspec draws and animates everything, and drawspec only works out positions

- r3: the owner's idea made explicit. reelspec knows how to animate five basic shapes, and every diagram is made of them. Tried with a real flowchart and bar chart

- r4: the owner said of r3 "This is perfect!" and explained the gradient: a shape appears from transparent to solid in a direction. Wording made clear, contracts and risks added

- r5: every drawspec shape can give its outline, so a new shape is animated in reelspec with no change there (the owner's question)
- r5, corrected after approval: facts and technical details an independent review found wrong. No change of scope

---

## 1. Problem statement

reelspec began as a tool for demo videos of apps and repositories, and its parts show it: many for agents, windows and terminals, few for lessons, YouTube, data or stories. The owner wants every kind of basic part, each with its own settings, so that any type of video can be made. Settings are also uneven today: speed, acceleration, repetition and line width exist on some parts and not on others.

**What reelspec has today** (main, 79 elements and 65 actions)

| Need | Today |
|---|---|
| Acceleration (`ease`) | On every timed action and on charts. Not on `kpi`, `growth`, `timeline`, `quote`, `team` and other parts that only take `start` and `dur` |
| Bounce, elastic | Only `spring`, with one fixed strength |
| Repeat, one after another | Only on movement along a path |
| Line width | Not on `callout`, `balloon` or `icon`, and it cannot change during a video |
| Text | No letter spacing, line height, outline, shadow setting or colour per word |
| Shapes | Rectangle and ellipse |
| Diagrams | 50 kinds through drawspec, but only 22 appear piece by piece |

**Success criteria (measurable)**

- [ ] `actions_without_repeat_or_stagger == 0`, except the ones where it means nothing, each listed with its reason in the test
- [ ] `timed_elements_without_ease == 0`, checked by a test over all registered elements, so a new one cannot forget it
- [ ] `diagram_kinds_revealed_by_piece >= 49` of drawspec's 50 kinds (`neuralnet` does not name its pieces yet)
- [ ] `ways_to_make_a_chart == 1`: the skill and the help teach only `chart` (`growth` keeps working for old boards, and is no longer taught), and it works without drawspec installed
- [ ] `existing_boards_with_changed_frames == 0`: every example and test board renders as before. Today CI compares only 8 boards and none has a diagram, so the first reelspec task widens it to every example and test board, and to every element and action
- [ ] `renders_with_different_frames == 0` when the same board is rendered twice, particles included
- [ ] Every new part and setting has an example that passes `check`, and works inside a style's block
- [ ] An agent that has only the skill makes 5 videos (maths lesson, YouTube overlay, data story, advert, travel intro) without positions written by hand or HTML, in 4 of 5 trials
- [ ] The skill file the agent always reads stays within its limit of 400 lines, which it fills today. Details move to a reference file and to `reelspec describe`
- [ ] The owner approves a preview of each visual part before it is merged

## 2. Systems & Impact

| System | Type | Role | Needs changes? | Impact | Severity |
|--------|------|------|----------------|--------|----------|
| Timeline and curves | Primary | Moves everything | Yes | New settings, old boards unchanged | High |
| Elements and their settings | Primary | What can be drawn | Yes | New parts, new settings on old ones | Med |
| `check` | Primary | Trust without a judge | Yes | Must measure the new parts: a caption off screen, a mask that hides everything, text over a busy filter | High |
| `diagram` element | Primary | Today pastes drawspec's finished picture | Yes | Draws the pieces itself, from drawspec's positions | High |
| Styles with blocks | Dependent | Reuses parts with blanks | Validation | New settings must be usable as blanks | Med |
| drawspec | Dependent | Works out where each piece of a diagram goes | Yes, small | One public function that returns the positions | Low |
| Package size | Shared resource | Icons and maps | Yes | At most 2 MB more | Low |
| README, demo video | Public | Describes the tool | Later, own task | "Demo and promo videos" becomes "any short video or overlay" | Med |

If nothing changes, agents fall back to writing HTML for shapes, masks and particles, which `check` understands less well.

## 3. Options

| Option | What it means | Effort | For | Against |
|---|---|---|---|---|
| A. Paste drawspec's pictures | As today, with more pieces that can appear one by one | Small | Least work | Two looks and two ways to make a chart. A piece can appear, but not change shape or value |
| **B. drawspec places, reelspec draws (recommended)** | drawspec works out positions and sizes. reelspec draws and animates every piece as its own | Medium | One tool, one look, everything can move. The layout work is not written twice | Needs one small public function in drawspec |
| C. reelspec does it all, without drawspec | The layout of 50 kinds of diagram is written again in reelspec | Very large | No dependency | Repeats months of work, and every fix must be made twice |

A and B keep old boards as they are. C would too, at a much higher cost.

## 4. Recommendation

Option B, in three groups, one release each. Group 1 comes first so that every new part is born with the shared settings.

### One tool: reelspec draws and animates everything

| You want | You write | Who works out positions | Who draws and animates |
|---|---|---|---|
| A chart: bars, stacked bars, lines, areas, formulas, pie, donut, scatter | `chart` | reelspec | reelspec |
| A diagram: flowchart, mind map, Venn, sankey, family tree and the rest | `diagram` | drawspec | reelspec |
| A picture you already have, drawspec's included | `image` or `svg` | Nobody, it goes in as it is | reelspec moves it as a whole |

#### Five basic shapes, animated once

Every drawspec drawing, of all 50 kinds, is a list of the same five shapes. reelspec learns to animate each shape, and with that it can animate any diagram, also kinds that drawspec adds later.

| Shape | What reelspec can do with it |
|---|---|
| Rectangle, square or rounded corners | Trace its outline from one corner back to it; appear from transparent to solid in any direction, such as top to bottom, with a hard or a soft edge; grow or shrink from any side; change line width, corners and colour |
| Ellipse | Trace, fill, grow, open like a fan |
| Polygon | Trace, fill, grow, turn into another polygon |
| Line or curve | Draw from either end, change width or dashes, carry something along it |
| Text | By letter, word or line; numbers can count |

- **A new shape in drawspec works from the first day.** drawspec says what a shape is, not how it moves: its outline and, where it matters, facts such as the base of a bar or the centre of a pie share. For a shape reelspec does not know, the outline is enough to trace it, make it appear in any direction, grow it, change its colour and line width, and turn it into another. Only special movements, such as opening like a fan, are written in reelspec for one shape.
- **Growing bars** are one chart, not many. reelspec knows the base of each bar and grows it from there.
- **A chart that changes values** is two charts, before and after. reelspec moves each bar and number from one to the other, matched by name.
- **Stars and other free shapes** belong to reelspec (group 2). drawspec needs a new shape only if one of its diagrams uses it.
- **Tried on 2026-12-24** with drawspec 0.7.0 and today's reelspec, through a throwaway script: a flowchart drawn piece by piece, and a bar chart that grows and then changes values. Only fades, line drawing, growing and moving were tried; the rest of the table is new work.

- **Every piece of a diagram becomes a reelspec part.** It takes the same colours, line widths, hand-drawn look, `boil`, speed, acceleration and entrances as any other shape.
- **It can change.** A diagram can turn into another: pieces with the same name slide to their new place, new ones enter and missing ones leave.
- **drawspec does not animate.** It stays a tool for still pictures in documents. Time belongs to reelspec, so there is one place to learn and to fix.
- **What drawspec needs.** It already works out a list of rectangles, lines, polygons and texts, each with the name of its piece and no styling, before it draws. That list is internal. The change is a public function that returns it, so reelspec does not depend on drawspec's insides.
- **Old boards.** A board with a `diagram` keeps its frames. The new drawing is compared with the old one in the tests.

drawspec needs Python 3.12. Today it is an optional extra that users must ask for. `reelspec setup` will install it when the Python version allows it, so they do not have to know it exists. Without it, everything except `diagram` works. Drawing from pieces needs drawspec 0.8.0; with 0.7.0, a diagram is drawn as today.

### Group 1: the same settings everywhere

- **Speed and acceleration**: `dur` and `ease` on everything that moves.
- **Curves**: `bounce` and `elastic` are new; they and `spring` take a strength.
- **Repeat and one after another**: `repeat` and `stagger` on every action, and a list of targets.
- **Appearing in a direction**: from transparent to solid, top to bottom or at any angle, with a hard or a soft edge. It works on every element. Colour gradients are a different thing, in group 3.
- **Line width**: on `callout`, `balloon` and `icon`, and `animate` can change it.
- **Text**: letter spacing, line height, outline, shadow, and colour or weight for some words.

```yaml
timeline:
  - {at: 0.5, target: [one, two, three], action: pop-in, stagger: 0.2, ease: {elastic: 0.6}}
  - {at: 2, target: arrow, action: pulse, repeat: 3}
```

### Group 2: new building blocks

- **Free shapes**: line, arc, polygon, star and your own path. `morph` with `outline: true` turns one outline into another; without it, `morph` stays as today.
- **Text by word or line**: `unit: word` or `unit: line` on any entrance or exit.
- **Charts**: pie, donut, scatter and stacked bars in `chart`. Values can change during the video.
- **Diagrams**: drawn and animated by reelspec, as described above.
- **Overlay pack**: `name-caption` and `countdown`. `countdown` can be digits, a ring or a clock face.
- **Particles**: confetti, snow, smoke and sparks, with amount, speed, colours and `seed`.
- **Cut-outs**: `mask` shows any element only inside a shape or a text.

```yaml
elements:
  - {id: star, type: shape, kind: star, points: 5}
  - {type: video, src: beach.mp4, mask: star}
  - {type: particles, kind: confetti, count: 80, seed: 3}
```

### Group 3: camera and picture

- **Camera**: `rotate`, and `depth` on an element so that near things move more than far ones.
- **Filters**: blur, brightness, contrast, saturation and tint on any element, and `animate` can change them.
- **Blending and gradients**: `blend` modes, and gradient fills for shapes and text.
- **Maps**: the world, a continent or a country, with highlighted countries, points and routes. Country level only, from free public data; no streets.
- **Icons and emoji**: the whole Lucide icon set, and emoji.
- **Characters**: faces (happy, sad, surprised) and more poses for the drawn `person`.

### Not included

- Sound: music, voice and captions in time with it. It stays put off, as decided on 2026-12-16.
- Animation inside drawspec.
- Real 3D scenes, street maps, video editing beyond what exists, and characters in other drawing styles.
- The READMEs and the demo video: their own task, after these groups.

### Order of work

The task "Build reusable blocks and saved styles" still has two parts to merge, and they touch the same files. Building starts after them. The drawspec function is a small pull request in that repository, made during group 1 so that group 2 finds it released. Within each group, the parts can be built one pull request at a time.

**Next action**: once this is approved, I write the plan: small tasks, each with an automatic test.

**Open questions**: none that block. The exact map data and emoji source are chosen in the plan, under two rules: a licence that allows free reuse, and no more than 2 MB added to the package.

## 5. Contracts

### drawspec: the drawing as pieces

```python
drawspec.scene_document(document, theme=None) -> Fitted[Scene]   # .value and .theme
drawspec.outline(piece, theme) -> (points, closed)
Polygon.grows_from                                             # two points, one or none
```

`scene_document` returns the finished list of pieces that `render_document` draws, with the theme it fitted at, which holds the text sizes: `Rect`, `Ellipse`, `Polygon`, `Path`, `TextRun` and `TextLine`, each with its geometry, its role and the `Item` it belongs to. `outline` gives the border of any shape as points. A shape added later must have one; a test enforces it. `grows_from` says where an amount starts: the base of a bar, the centre of a share. For a document that is not hand-drawn, `emit` of that scene, with the document's links, gives the same SVG as `render_document`. Released as drawspec 0.8.0.

### Board format: only additions

| Where | New |
|---|---|
| Any timeline entry | `target` may be a list; `repeat: n` or `loop`; `stagger: seconds`. A `set` entry keeps reading an element's own `stagger` or `loop` as today |
| `ease` | `bounce`, `elastic`; `{elastic: 0.6}`, `{bounce: 0.4}`, `{spring: 0.8}` for the strength |
| Elements with `dur` | `ease` |
| `wipe-in`, `wipe-out` | `angle: degrees`, `soft: 0 to 1` (0 is today's hard edge) |
| Text entrances and exits | `unit: letter, word or line` (`by` is already a distance in px) |
| `animate` | `to:` also takes `width`, `radius`, `filter` and `data` (a chart's new values) |
| `callout`, `balloon`, `icon` | `width` in px |
| `text` | `spacing`, `leading`, `outline: {color, width}`, `shadow`, `words: {word: {color, weight}}` |
| `shape` | `kind: line, arc, polygon, star, path`, with `sides`, `points`, `from`, `to`, `path`; `fill: {gradient: [colours], angle}` |
| `morph` | `outline: true` |
| `chart` | `kind: pie, donut, scatter`; `stack: true` for bars |
| `diagram` | `<id>#<piece>` as a target of any action; `become: {spec or src}` as an action |
| `zoom-to`, `pan` | `rotate: degrees` |
| `person` | `face: happy, sad, surprised`, more `pose` values |
| Any element | `mask`, `depth`, `filter`, `blend` |
| New elements | `particles`, `name-caption`, `countdown`, `map`, `emoji` |

These names are the intention. If a task finds a better one, it changes this table in the same pull request. A key that exists keeps its meaning and its default. An unknown or impossible value is an error at the author's own line, as today.

## 6. Risks & Validation

| Risk | Likelihood | Impact | Mitigation | Validation |
|------|-----------|--------|------------|------------|
| An old board changes its frames | Med | High | Every new setting is off by default. A task that changes a frame does not merge; undo is a revert of one pull request | The old-frame comparison in CI, on every pull request, widened first to every example and test board, and to every element and action |
| Diagrams drawn by reelspec look different from drawspec's | Med | Med | The old drawing stays in use for boards without the new settings until the comparison is equal | Pixel comparison of the 50 kinds |
| `check` cannot judge a part (mask, filter, particles) | Med | High | Each part brings its own check in the same pull request | A wrong board per part that must fail |
| Filters, particles and soft edges make rendering slow | Med | Med | Limits on amounts, and time measured per part | Render time against the same board without the part |
| The agent's instructions grow too much | Med | Med | The skill file is full: each new line needs one moved out. Details go to a reference file and `describe` | Line limit in the tests |
| CI time: about 12 minutes per run | High | Low | Related tests run locally first, one push per review round | Number of runs per pull request |
| The blocks work touches the same files | High | Med | Only the drawspec task starts before it is merged | Order of work in the plan |

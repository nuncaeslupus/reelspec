# Specification: primitives for any type of video

**Date**: 2026-12-24
**Author**: Claude, for Ivan
**Revision**: 3
**Status**: draft
**Revision log**:
- r1: first draft. Scope chosen by the owner on 2026-12-24: "1, 2 and 3" of the proposed list, sound left out, and drawspec for graphics and diagrams
- r2: one tool for the user. The owner did not like two versions of the same thing, so reelspec draws and animates everything, and drawspec only works out positions

- r3: the owner's idea made explicit. reelspec knows how to animate five basic shapes, and every diagram is made of them. Tried with a real flowchart and bar chart

---

## 1. Problem statement

reelspec began as a tool for demo videos of apps and repositories, and its parts show it: many for agents, windows and terminals, few for lessons, YouTube, data or stories. The owner wants every kind of basic part, each with its own settings, so that any type of video can be made. Settings are also uneven today: speed, acceleration, repetition and line width exist on some parts and not on others.

**What reelspec has today** (main, 78 elements and 65 actions)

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
- [ ] `ways_to_make_a_chart == 1`: the skill and the help teach only `chart`, and it works without drawspec installed
- [ ] `existing_boards_with_changed_frames == 0`: every example and test board renders as before
- [ ] `renders_with_different_frames == 0` when the same board is rendered twice, particles included
- [ ] Every new part and setting has an example that passes `check`, and works inside a style's block
- [ ] An agent that has only the skill makes 5 videos (maths lesson, YouTube overlay, data story, advert, travel intro) without positions written by hand or HTML, in 4 of 5 trials
- [ ] The skill file the agent always reads grows by at most 15 lines. Details stay in `reelspec describe`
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
| Rectangle, square or rounded corners | Trace its outline from one corner back to it; fill it from any side or direction, with a hard or a soft edge; grow or shrink from any side; change line width, corners and colour |
| Ellipse | Trace, fill, grow, open like a fan |
| Polygon | Trace, fill, grow, turn into another polygon |
| Line or curve | Draw from either end, change width or dashes, carry something along it |
| Text | By letter, word or line; numbers can count |

- **Growing bars** are one chart, not many. reelspec knows the base of each bar and grows it from there.
- **A chart that changes values** is two charts, before and after. reelspec moves each bar and number from one to the other, matched by name.
- **Stars and other free shapes** belong to reelspec (group 2). drawspec needs a new shape only if one of its diagrams uses it.
- **Tried on 2026-12-24** with drawspec 0.7.0 and today's reelspec, through a throwaway script: a flowchart drawn piece by piece, and a bar chart that grows and then changes values. Only fades, line drawing, growing and moving were tried; the rest of the table is new work.

- **Every piece of a diagram becomes a reelspec part.** It takes the same colours, line widths, hand-drawn look, `boil`, speed, acceleration and entrances as any other shape.
- **It can change.** A diagram can turn into another: pieces with the same name slide to their new place, new ones enter and missing ones leave.
- **drawspec does not animate.** It stays a tool for still pictures in documents. Time belongs to reelspec, so there is one place to learn and to fix.
- **What drawspec needs.** It already works out a list of rectangles, lines, polygons and texts, each with the name of its piece and no styling, before it draws. That list is internal. The change is a public function that returns it, so reelspec does not depend on drawspec's insides.
- **Old boards.** A board with a `diagram` keeps its frames. The new drawing is compared with the old one in the tests.

drawspec needs Python 3.12. `reelspec setup` installs it when the Python version allows it, so users do not have to know it exists. Without it, everything except `diagram` works.

### Group 1: the same settings everywhere

- **Speed and acceleration**: `dur` and `ease` on everything that moves.
- **Curves**: `bounce` and `elastic` are new; they and `spring` take a strength.
- **Repeat and one after another**: `repeat` and `stagger` on every action, and a list of targets.
- **Fill direction**: entrances that wipe can go in any direction, with a hard or a soft edge.
- **Line width**: on `callout`, `balloon` and `icon`, and `animate` can change it.
- **Text**: letter spacing, line height, outline, shadow, and colour or weight for some words.

```yaml
timeline:
  - {at: 0.5, target: [one, two, three], action: pop-in, stagger: 0.2, ease: {elastic: 0.6}}
  - {at: 2, target: arrow, action: pulse, repeat: 3}
```

### Group 2: new building blocks

- **Free shapes**: line, arc, polygon, star and your own path. `morph` turns one outline into another.
- **Text by word or line**: `by: word` or `by: line` on any entrance or exit.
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

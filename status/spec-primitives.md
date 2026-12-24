# Specification: primitives for any type of video

**Date**: 2026-12-24
**Author**: Claude, for Ivan
**Revision**: 1
**Status**: draft
**Revision log**:
- r1: first draft. Scope chosen by the owner on 2026-12-24: "1, 2 and 3" of the proposed list, sound left out, and drawspec for graphics and diagrams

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
- [ ] `drawspec_kinds_revealed_by_piece >= 49` of the 50 kinds (`neuralnet` needs a change in drawspec)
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
| `diagram` element | Primary | Draws drawspec inside reelspec | Yes | Pieces for all kinds, colours per piece | Med |
| Styles with blocks | Dependent | Reuses parts with blanks | Validation | New settings must be usable as blanks | Med |
| drawspec 0.7.0 | Dependent | Lays out diagrams | No, to start | See section 4 | Low |
| Package size | Shared resource | Icons and maps | Yes | At most 2 MB more | Low |
| README, demo video | Public | Describes the tool | Later, own task | "Demo and promo videos" becomes "any short video or overlay" | Med |

If nothing changes, agents fall back to writing HTML for shapes, masks and particles, which `check` understands less well.

## 3. Options

| Option | What it means | Effort | For | Against |
|---|---|---|---|---|
| A. reelspec draws everything | New pie, scatter and so on inside reelspec | Large | One package | Draws again what drawspec already does well |
| **B. Split by job (recommended)** | drawspec draws diagrams and charts that explain. reelspec draws what moves or changes value | Medium | Nothing done twice, 50 kinds at once | Two chart syntaxes, so the skill must say which to use |
| C. drawspec draws all charts | reelspec's `chart` goes away | Large | One chart syntax | drawspec makes still pictures: growing bars and moving lines would need a big change there, and old boards would break |

Option A is the most conservative for dependencies, since drawspec stays an optional extra. All three keep old boards compatible except C.

## 4. Recommendation

Option B, in three groups, one release each. Group 1 comes first so that every new part is born with the shared settings.

### drawspec: ready, with no change needed to start

I ran all 50 of its kinds. drawspec can already mark the pieces of 49 of them: a pie's shares, a scatter's points, a funnel's stages. reelspec asks for those marks only for `venn`. The work is in reelspec:

- **All kinds piece by piece.** `reveal: steps` works on a pie, a timeline or a waterfall as it does on a flowchart, with `ease` and `stagger`.
- **A piece as a target.** The camera, a highlight or a colour can go to the second share of a pie.
- **Colours.** With `weight: bold`, each piece takes a palette colour instead of drawspec's grey patterns.
- **Donut.** drawspec has it as a theme setting; reelspec offers it on the element.

| Use | Who draws it |
|---|---|
| Pie, donut, scatter, timeline, funnel, waterfall, number line, clock face, sankey, mind map and the rest | drawspec, through `diagram` |
| Bars that grow or change value, lines that sweep, formulas, and the new stacked bars | reelspec, through `chart` |

Two improvements in drawspec would help later, and nothing waits for them: marks for `neuralnet`, and the centre and angles of each pie share, so that a share can open like a fan instead of fading in.

drawspec is an optional extra and needs Python 3.12. `reelspec setup` will install it when the Python version allows it, so users do not have to know it exists.

### Group 1: the same settings everywhere

- **Speed and acceleration**: `dur` and `ease` on everything that moves.
- **Curves**: `bounce` and `elastic` are new; they and `spring` take a strength.
- **Repeat and one after another**: `repeat` and `stagger` on every action, and a list of targets.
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
- **Diagrams and charts**: the drawspec work above, and stacked bars in `chart`.
- **Overlay pack**: `name-caption` and `countdown`. The clock face comes from drawspec.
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
- Real 3D scenes, street maps, video editing beyond what exists, and characters in other drawing styles.
- The READMEs and the demo video: their own task, after these groups.

### Order of work

The task "Build reusable blocks and saved styles" still has two parts to merge, and they touch the same files. Building starts after them. Within each group, the parts can be built one pull request at a time.

**Next action**: once this is approved, I write the plan: small tasks, each with an automatic test.

**Open questions**: none that block. The exact map data and emoji source are chosen in the plan, under two rules: a licence that allows free reuse, and no more than 2 MB added to the package.

# Canvas

Placing elements and moving them: walkthroughs, explainers, presentations.

## Contents

- Canvas (the `canvas:` scene key)
- Explainers
- Presentations

## Canvas (`canvas:` scene key)

Place elements with containers (`layout: page` + `stack`, `row`, `grid`, `split`), not
coordinates: a scene of text, numbers, cards, a process or one app window needs no `at`, and
hand-placed boxes drift, clip and break on another preset. Follow Presentations below for
these. Keep `at` for a cursor, a loose decoration, the long walkthrough here, or artwork whose
exact shape matters, such as a logo (`examples/logo/board.yaml`); even there, let actions
(`slide-in`, `animate` with `scale`) do the moving.

A product walkthrough is one long `canvas` scene: `elements` placed in design-space px and a
`timeline` of actions, so the camera stays continuous. Run `reelspec example walkthrough`.
Keep it to 15-20 s with `defaults.loop: true`, and always add a `footnote` that says it is simulated.

**Design space** = `canvas.size`, default the preset's narrowest output in px, shown 1:1
there: **`readme-gif` and `x`: 800x450** (their GIF is 800 wide); every other preset: its
`size` (`blog-walkthrough` 1080x608, `instagram-square` 1080x1080, `linkedin` 1920x1080).
Keep every top-level element inside it (else `E-OVERFLOW` on its `at`). Frames and UI kit
elements use real UI sizes (14-20 px text), so on an 800 px canvas a window 500-700 px
wide reads well. Setting `size` larger (e.g. `[1280, 720]` on `readme-gif`) shrinks the
whole canvas in the GIF: UI kit text then fails `E-FONT-MIN`.

```yaml
# preset: readme-gif  ->  design space 800x450
- dur: 8
  canvas:
    elements:                    # {type, id?, at?: [x, y] or [x, y, w, h], in?: <id>, skin?, ...props}
      - { id: win, type: frame-window, skin: macos-light, at: [80, 20, 640, 400], title: Assistant }
      - { id: ask, type: composer, in: win, at: [24, 290, 592, 64], placeholder: Reply… }
      - { id: ptr, type: cursor, at: [700, 420] }
    timeline:                    # {at: s or "+s" after the previous entry, target, action, dur?, ease?, ...}
      - { at: 0.5, target: ptr, action: move, to: ask, dur: 1 }
      - { at: +0, target: ptr, action: click }
      - { at: +0.2, target: ptr, action: type, text: Connect my GitHub, cps: 10 }
      - { at: +0.3, target: camera, action: zoom-to, to: ask, scale: 1.5 }
      - { at: +0.2, target: ask, action: send }
      - { at: +0.6, target: ask, action: set, placeholder: Ask a follow-up… }   # set: fields beside action
  overlays: [{ type: footnote, text: "Simulated, with sample data" }]   # scene level, beside canvas:, never inside it
```

- An element starts visible unless its first action is an enter action. Later elements
  draw on top: list a `modal` after the window it dims, the `cursor` last.
- `ease`: `linear`, `in`, `out`, `in-out`, `soft`, `spring`, `bounce`, `elastic` (with a strength:
  `{ bounce: 0.4 }`), CSS's `ease`, `ease-in`, `ease-out`, `ease-in-out`, `[0.2, 0, 0, 1]` or
  `steps(4)`; without `ease`/`dur`, the theme's `motion`.
- Every action takes `repeat: 3` (or `loop`: to the scene's end) and a list
  `target: [one, two]`, each `stagger` seconds after the last. Before they repeat,
  stagger or ease, read `references/motion.md`: which tool draws what.
- Targets: an element id, `camera`, a field pointer (`/title/text`), `[x, y]` or `[x, y, w, h]`.
- `set` changes the target's own fields from its start: write them beside `action`
  (`{ at: 2, target: tool, action: set, status: done, result: patched 1 file }`) or under
  `props:` (needed only for a field named like an entry key: `at`, `dur`, `ease`, `repeat`).
- `overlays:` is a **scene key**, a sibling of `canvas:`/the template key, never inside
  `canvas:`: annotation elements plus an optional `timeline`, above the scene (a `cursor`
  overlay can point at a template's fields; a `footnote` may also be one of `elements`).
- Elements `in` a frame take the frame's surface colours (light or dark skin).
- `defaults: { loop: true }` ends on the first frame (or holds a final `title`/`outro`);
  `defaults: { skin: <name> }` (or `{name: <name>, ...knobs}`) sets frames' skin.

The templates `steps`, `features`, `device`, `quote`, `shot`, `promo` and `diagram` (`spec`,
`title`, `tour: [node ids]`, `weight: bold` for thick lines and large text) expand to a canvas
scene; findings point at their fields.

## Explainers

For a diagram, chart or scene that moves (data through a pipeline, a number growing, a
person on a call), use one `canvas` scene and let actions carry the motion:

1. Name what moves and what it explains, in one line per beat.
2. When choosing the tool per beat, read `references/motion.md`; never fake
   motion with stepping copies, one element per frame or a scene per step.
   A shape also takes `fill: none`, `dash` and `fill: shimmer` (a loading bar); `run`,
   `sessions` and `edit-list` time themselves, so give them no timeline entries.
3. `reelspec describe <name>` before writing each element or action not used before.
4. `check`, then `still --t` at the middle of each beat: frames are a function of t, so
   a still shows exactly what the video will.

Generic boards: `examples/explainers/flow.yaml` (dots along a flow), `examples/explainers/formula.yaml` (curves and a race from formulas), `examples/explainers/text-effects.yaml` (words that spin and burst, maths),
`examples/explainers/timing.yaml` (repeats, staggered starts, bounces), `examples/explainers/line-width.yaml` (`ease` on story elements, line widths), `examples/explainers/directions.yaml` (appearing and growing in any direction), `examples/explainers/text-settings.yaml`,
`examples/explainers/creator-blocks.yaml` (ready-made blocks), `examples/explainers/shapes.yaml` (free shapes), `examples/explainers/text-units.yaml` (text by word and line),
`examples/explainers/chart.yaml` (a line past a moving target), `examples/explainers/charts.yaml` (donut, stacked, scatter), `examples/explainers/diagram-pieces.yaml` (a diagram moved piece by piece), `examples/explainers/call.yaml`
(a call with a waveform), and in the same folder `run.yaml` (an agent run), `sessions.yaml`
(sessions in parallel), `edit-list.yaml` (rules pruned from a file).

## Masks

`mask` on any element shows it only inside a shape or a text, in the element's own box:

- `mask: star` (or `circle`, `ellipse`, `polygon`, `rect`), or with settings: `{kind: star, points: 6}`,
  `{kind: path, path: "M0 0L10 5L0 10Z"}`, `{text: SEA}` (as large as fits; `"\n"` breaks a line).
- `at: [x, y, w, h]` (px or % inside the element), `scale`, `rotate`, `origin`, `soft: 20` (a soft edge);
  `invert: true` cuts the shape out of the element instead (a word cut out of a cover).
- `{ target: sea, action: animate, to: { mask: { scale: 60, origin: [0.3, 0.5] } } }` opens it: put
  `origin` on a letter's stroke, not in a gap.
- All of it hidden is `E-MASK`. What is drawn around the element (a glow, a shadow) is cut away too.

Example: `examples/explainers/masks.yaml`.

## Presentations

A story told in slides (a growth story, a launch, a promo or event, a team intro, an update),
whatever its energy:

1. **Brief**: who watches, the one thing they should remember, 4-8 scenes.
2. **Outline**: one line per scene, one idea each; show it to the user before any YAML.
3. **Board with layout, no coordinates**: each scene a `canvas` with `layout: page`; place
   by containers (`stack`, `row`, `grid`, `split`, `overlay`, `center`; `slot:` top, main,
   aside, bottom) and relations (`below`, `beside`, `near`, `align`). On a preset 1080 px
   wide or more set `canvas.size` (`[800, 450]`; square `[540, 540]`), so default text sizes
   read at full size. A slow pace
   (`defaults: { pace: hold, transition: fade }`, 5-9 s a scene) and comfortable margins
   (`pad: 72`, `gap: loose`).
4. Story elements carry the content (`kpi`, `chart`, `timeline`, `quote`, `team`,
   `logo-wall`, `feature-grid`, `before-after`, `cta`); photos and clips go under `media/`;
   a process is a `flow` in a `stack` (or a `diagram`: drawspec `spec:`, `reveal: nodes`;
   install `reelspec[drawspec]`).
5. `check`, then `check --boxes`, then `sheet`: look at each still for anything touching an
   edge. Load `references/story-layouts.md` before writing a
   scene with several numbers, a number and a chart, a process, an app window or big type:
   it has each one laid out without `at`.

Rules: **containers before `at`** (`at` only for what no container or relation can place);
**media under `media/`**: pictures and clips resolve beside the board, else in
`<project>/media/` (the folder holding `reelspec.toml`), never outside those folders; a file
in neither is `E-MEDIA` for a video, `E-ASSET` for a picture; **run
`check --boxes` after the first `check`**: it prints `scene/id x y w h` per element, so a
box near an edge or a `W-CROWDED` container shows before any render. Examples:
`examples/stories/` (growth story, product launch, team intro, investor update).

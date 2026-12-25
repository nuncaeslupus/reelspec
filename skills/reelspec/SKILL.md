---
name: reelspec
description: Writes, checks and renders promo videos (GIF/MP4) and store listing pictures from a YAML or JSON storyboard. Use when the user wants a README demo GIF, a release video, a YouTube or social clip, or extension, snap or app store screenshots built from a project's real output. Not for editing existing video files.
---

# reelspec

A storyboard is a list of scenes; `reelspec` checks it (text fit, timing, budgets) and
renders it. Every frame is a pure function of time, so the same board gives the same video.

CANARY: reelspec-loaded-2026-12-22-4c1b9b80716af447

References: load [the index](references/_index.md) when unsure which one a task needs.
Before a promo, a repo demo or a launch video, load [references/promo-guide.md](references/promo-guide.md):
read the product, choose 3-5 features, agree a plain-words outline, then the loop below.
When the user wants store listing pictures, not a video, load [references/store-pictures.md](references/store-pictures.md) instead. No `reelspec` command: `uv tool install reelspec` (or `pipx install reelspec`). Before a video run `reelspec kit list` and propose a saved style that fits. When there is one, when the user wants a style to reuse, or when they like a video (offer once to save its style), load [references/styles.md](references/styles.md).

## Loop

1. `reelspec example > demo.yaml` (or `reelspec example <template>` for one scene;
   `reelspec example walkthrough` for a product walkthrough on a canvas).
2. Edit: one template per scene. `reelspec describe <template>` lists its fields, nested ones
   too as dotted paths (`data.cards[].stages[]`: `[]` is each list item); run it before
   writing nested data such as `board` cards or `terminal` lines.
3. `reelspec check demo.yaml --json`: exit 0 ok, 1 errors, 2 usage. Fix each finding at its
   `pointer` (JSON Pointer into the board) using its `code` (table below). Repeat until `ok`.
4. `reelspec sheet demo.yaml -o sheet.png`: one tile per scene; look at it before rendering,
   then show the user the tuning menu (below, under Look).
5. `reelspec render demo.yaml -o demo`: writes `demo.gif` / `demo.mp4` (the preset's formats).

`still`, `sheet` and `render` run `check` first and stop on errors (`--force` draws anyway).

## Verbs

| Verb | Does |
|------|------|
| `reelspec setup [--json] [--skill]` | gets ffmpeg and the browser ready; run it yourself before the first draw and when an error names it, then tell the user in its words what it could not fix; `--skill` copies this skill to where agents look for it |
| `reelspec scenes [--kind template\|element\|action\|skin\|theme\|resolver]` | names of a kind (default `template`), one docs line each |
| `reelspec describe <name> [--json]`, `reelspec schema` | any registered name (also `bg:<type>`): fields, types, defaults, actions; the storyboard JSON Schema |
| `reelspec guide [promo\|skill\|inputs\|layouts\|styles]`, `reelspec example [template\|walkthrough]` | this skill's guides from the installed package (default: the promo guide); a full example board, or one for a template |
| `reelspec check <board> [--json] [--info]` | findings (every locale); exit 0 / 1 / 2; `--info` adds `info` findings |
| `reelspec still <board> --t <s> -o f.png` | PNG of the frame at time t |
| `reelspec sheet <board> -o f.png` | contact sheet, one tile per scene |
| `reelspec pictures <board> [--store chrome,snap] [-o DIR] [--sheet f.png]` | store pictures: a picture per scene at each store's size; without a board, the stores (store-pictures reference) |
| `reelspec styles <board> -o f.png` | the board in every built-in theme, a tile each |
| `reelspec render <board> [-o base] [--format gif,mp4,mov,webm]` | `<base>.gif` / `.mp4`; without background, `.mov` (ProRes 4444: to lay over footage in an editor) and `.webm` (for a web page; `still --transparent` for a PNG) |
| `reelspec batch <board> --rows data.csv -o "out/{{row.slug}}"` | one render per row (project-inputs reference) |
| `reelspec build <glob…> [--manifest .reelspec/manifest.json]` | renders only boards whose input hash changed (project-inputs reference) |
| `reelspec capture web steps.yaml -o shots/` | runs Playwright steps on the user's URL; each `shot` writes `<name>.png` + `<name>.boxes.json` (project-inputs reference) |
| `reelspec capture android NAME -o shots/`, `reelspec capture ios NAME -o shots/`, `reelspec capture desktop NAME -o shots/ [--window TITLE]` | adb screencap (boxes from `uiautomator dump`, by resource-id); `xcrun simctl` of the booted Simulator (no boxes); the OS tool: `screencapture`, `grim` or `import`, ffmpeg `gdigrab` (Windows; `--window TITLE` picks one app window) |
| `reelspec frame in.png -o out.png [--skin macos-dark]` | trims a screenshot's native title bar and borders; `--skin` draws a window skin around the content. Frame elements take `src: shot.png` with `trim: auto` |
| `reelspec brand import tokens.css -o themes/acme.yaml [--json]` | a brand kit theme from CSS custom properties and `font-family`/`@font-face`, design-token JSON (W3C DTCG, Tokens Studio), a Tailwind theme as JSON, or a `name,value` CSV. Colours map to bg, ink, accent, panel, muted (`dim`) by name, then by contrast; each mapping and each role left unset is an `I-BRAND-MAP` info finding |
| `reelspec brand template [-o themes/NAME.yaml]` | a commented brand kit skeleton: for PDF or DOCX guidelines, read them yourself, fill it in, then `check` a board that uses it |
| `reelspec palette from "#0b5fff,#ff8a00" [--bg primary] [-o palettes/NAME.yaml]` | a palette file from the given colours (primary first, then secondary, then accents; a grey is the neutral); prints the roles derived for light and dark, contrast-checked |
| `reelspec options [PART] [--json]`, `reelspec tune BOARD`, `reelspec new KIND NAME`, `reelspec looks BOARD -o f.png`, `reelspec kit list\|show\|new\|add\|update\|save` | the look catalogue (parts, entries, knobs); a board's choices with 3 alternatives each and dial moves; a commented part or plugin in the project folder; the board across themes and dials. `kit`: saved styles: `new NAME` starts one with 8 blocks, `show NAME` draws them, `save BOARD STYLE --scene N --as BLOCK` keeps a scene (N as on the sheet), `add` / `update` copy one from home (`--home`: to it) |
| `reelspec mcp` | the same verbs as MCP tools over stdio (extra `reelspec[mcp]`) |

Common flags: `--var k=v` (fills `{{k}}`, repeatable), `--vars FILE`, `--preset <name>`,
`--locale X|all`, `--seed N`, `--json`, `--offline` (Google Fonts and network resolver
results from the cache only), `--update-fonts` (download `google:` fonts again and re-pin
`reelspec.fonts.lock`, e.g. after a sha256 mismatch).

### Vars, screenshots, brand kits, batch, i18n, build

`vars:` fill `{{name}}` in every string (`--var` wins); resolvers `count:`, `json:`, `env:`
(only `REELSPEC_*`), `gh:stars`, `gh:release`, `gh:contributors`, `gh:views`, `npm:version`,
`npm:downloads`, `pypi:version`; give live vars a `fallback`. `box:<image>#<name>` targets a
captured box. Load [references/project-inputs.md](references/project-inputs.md) when a board
takes live numbers, screenshots of a real UI (`capture`, `box:`, `frame`), a brand kit,
renders many outputs (`batch`, i18n `locales:`, `build`), or sets `fit: shrink` or RTL or
CJK text.

### Template size and scale

Templates are laid out at 1280x720 and scaled to the preset (landscape `min(W/1280, H/720)`,
vertical `min(W/720, H/1280)`, never below 1). `window`, `terminal`, `chat`, `compare`,
`split` and `device` take `width` and `height` (px or `"N%"` of the safe area) and `scale`
(the box and its text), so `window: {width: 70%}` needs no canvas; the box stays inside the
safe area (`I-SCALE-CLAMPED`).

## Board

```yaml
version: 1
title: tidyup in 20 seconds
description: Alt text for the video.
preset: readme-gif
defaults: { transition: fade, pace_wpm: 180 }
scenes:
  - title: { text: tidyup, sub: "A messy folder, sorted in one command" }
  - terminal: { lines: [{ cmd: "pipx install tidyup" }, { out: "installed tidyup 1.4.0" }] }
  - outro: { text: Try it, cmd: pipx install tidyup, url: github.com/owner/tidyup }
```

Scene = `{<template>: {...}, dur?, transition?, id?, pace?, fit?, bg?}`. Omit `dur`: it is
computed from animation, reading and hold time. Asset paths are relative to the board file.
In flow style (`{ ... }`) quote text that holds `,` `:` or `#`, or use block style.

| Pacing | Values |
|--------|--------|
| `defaults.pace` (or scene `pace`) | `reveal` (default: text shows as it is read, at `pace_wpm` 220), `hold` (v0.2: all text at once, 180 wpm) |
| `defaults.reveal` | `words` (default), `lines`, `type`; else the theme's motion profile picks |
| `defaults.hold` | seconds held after the last word (default 1.0, plus 0.15 s a line, at most 2 s); with `pace: hold`, the least after the animation, if set |

A fixed `dur` keeps reveal; over 2.5 s with nothing moving is `W-STATIC-HOLD`.

## Look

A look is a mood theme, moved by dials, with parts to swap or tune. `reelspec options [PART]`
lists every part and knob: never guess one (an unknown knob is `E-PART`, listing the real
ones). Last wins: theme, dials, parts, inline knobs, a scene's `theme:`, an element `style:`.

```yaml
theme: { name: optimistic, tone: dark, energy: 0.3, palette: ocean, surface: glass, shape: { radius: 20 },
         type: { set: humanist, scale: 1.1 }, background: { type: radial, center: [0.2, 0.8] } }
```

| Part | Values |
|------|--------|
| `theme:` | a mood: `clean`, `calm`, `bold`, `warm`, `optimistic`, `technical`, `elegant`, `gentle`, `playful`, `editorial`, `night`, `retro`, `minimal`, `natural`, `cinematic`, `futuristic`; a named look with fixed parts (frames as in v0.5): `default`, `neon`, `paper`, `brutalist`, `retro-terminal`, `glass`, `corporate`, `mono`, `sunset`, `blueprint`; a theme file, or an inline object; any may `extends` one |
| dials | `tone` (light, dark), `contrast` (low, normal, high), `density` (compact, normal, airy), `energy`, `roundness`, `depth`, `texture` (0–1, or `low`, `medium`, `high`); a dial means the same in every theme |
| `palette` | a built-in (`options palette`), a file, or `{primary, secondary?, neutral?, accents?, bg?, roles?}`; `bg: primary` puts the video on the brand colour itself; roles and ramps (`primary.50`–`900`) are derived and contrast-checked; colours anywhere take a role, a ramp step, `neutral.N` or CSS |
| `type` | `{set, scale: 0.8–1.4, weight: light\|regular\|bold, heading: google:…}`; 10 sets (`options type`) |
| `surface`, `shape`, `density` | `soft`, `flat`, `hard`, `glass`, `glow`, `outline`, `pop` (knobs `blur`, `opacity`, `border`, `elevation`); `{radius, stroke, corner}`; `compact`, `normal`, `airy` (or `{gap, padding, text_scale}`) |
| `motion` | `profile` `soft`, `snappy`, `bouncy`, `typewriter`, `minimal`; knobs `speed`, `stagger`, `ease`, `enter`, `exit`, `scale_in`, `cursor_speed` (also canvas action defaults) |
| `transition` | `cut`, `fade`, `slide`, `zoom`, `wipe`, `push`, `iris`, `blinds`, `flip`, `zoom-blur`, `pixelate`, `fade-through` (one scene leaves before the next comes: use it between scenes full of text, which show through each other in a `fade`), `wave` (the next scene rises like water) |
| `background`; `bg` (`defaults.bg`, scene, canvas) | a colour or token, or `{type, colors?, speed?: slow\|medium\|fast, seed?, motion?: auto\|none}`; types `solid`, `gradient`, `mesh`, `aurora`, `grid`, `dots`, `noise`, `blobs`, `waves`, `stripes`, `particles`, `bokeh`, `spotlight`, `image` (`src`), `video` (`src`), `radial`, `conic`, `duotone`, `halftone`, `contours`, `rays`, `shapes`, `split`; knobs `cycle`, `intensity`, `grain`, `vignette`, `scale`, and where things are placed `stops`, `angle`, `center`, `radius`, `drift` (a sea: `{type: waves, level: 0.3, strength: 1}`); `describe bg:<type>` |
| `layout` (in a template) | `title`: `center`, `left`, `split`, `big`; `outro`: `center`, `card`, `left`; `split`: `left`, `right`; `chat`: `center`, `wide`; `terminal`: `center`, `full`; `window`, `compare`: `center`, `tilted`; `stack`: `center`, `right`; `gallery`, `layers`, `zoom`, `numbers`, `board`: `center`, `left` |
| `styles:` (board, scene) | `{card: {radius: 24}, ".cta": {fill: accent}, "#hero": {padding: 32}, variants: {pill: {radius: 999}}}`: by type < `class:` < id < `variant:` < the element's own `style:`; `describe <element>` lists its style keys (`E-STYLE`). A whole saved style, with blocks: `kit: my-channel` reads `reelspec/kits/my-channel/kit.yaml` in the project, else `~/.reelspec/kits/`; then a block is a scene (`- { boxed-note: { text: "One idea" }, dur: 4 }`) or an element (`{id: note, type: boxed-note, text: "One idea", at: [60, 700, 900, 200]}`) that the timeline starts and ends with `play` and `leave` |

`style: auto` (board header) picks theme, background, transition and layouts from `--seed N`
(`I-STYLE`); parts the board sets are kept. `check --info` prints the look as `I-LOOK`, each
part with its source. A moving `bg` costs GIF bytes: prefer `motion: none` or `speed: slow`
for GIFs. Fonts (`theme.fonts.heading|body|ui|code`): a file, `google:Inter:400,600` (pinned
in `reelspec.fonts.lock` beside the board: commit it), `system:Helvetica Neue`, or a bare
family (`W-FONT-UNEMBEDDED`).

### Talking about the look: brand colours, tuning menu, "I don't like it"

- **Brand colours first.** Before choosing a palette, ask for brand colours (a logo, a site,
  a style guide). With them: `reelspec palette from "#0b5fff,#ff8a00" -o palettes/acme.yaml`,
  then `palette: acme` (`palettes/` beside the board, or in the project folder). A brand that
  lives on its colour (white on red, blue on yellow): add `--bg primary` or `--bg secondary`.
  Without: a built-in by its tags. A white or grey ground (`bg: neutral.50`, `tone: light`) is fine.
- **Tuning menu.** After the first preview (`sheet` or `still`), always show a short menu from
  `reelspec tune BOARD`: each part's value and alternatives, the top dial moves, and what is
  easy to add though not built in (`reelspec new KIND NAME`). Never present the look as fixed.
- **"I don't like it"** (or "calmer", "more corporate"): run `reelspec tune BOARD`, offer 3
  concrete changes (a dial move, another palette or mood, a background knob) plus 1
  new part to add (`reelspec new …`), compare them with `reelspec looks BOARD -o looks.png
  [--themes a,b] [--dial energy=0,1]`, apply the pick, and repeat.

### Own parts and plugins

`reelspec new KIND NAME` writes a commented skeleton (and `reelspec.toml` if missing). Data
kinds `theme`, `palette`, `background`, `skin`, `typeset` are YAML in the parts folder
(`reelspec/`), schema as the built-ins; a project name shadows a built-in (`I-SHADOW`). Code
kinds `element`, `action` are plugins: a Python package with `reelspec_plugin(api)`
(`api.element`, `.action`, `.background`, `.transition`, `.resolver`, `.check`, `.preset`) and
its JS (`window.reelspec.register.element`), listed in `[plugins] paths` or installed under
the `reelspec.plugins` entry point; nothing else runs. A load error is `E-PLUGIN`.
Listed plugins run only in a folder the user trusts: `W-TRUST` until `reelspec trust` is run
there once, one that `reelspec new` wrote too. It lets that project's
Python run on this computer, so ask the user before running it.

## Templates (`reelspec scenes`)

| Template | Shows | Required |
|----------|-------|----------|
| `title` | big heading, optional subtitle | `text` |
| `outro` | closing card: text, install command, URL | `text` |
| `chat` | a question to an assistant, its answer, the result | `user`, `agent` |
| `split` | code typed on the left, its result on the right | `code`, `result` |
| `terminal` | a short shell session in large type; `fontSize: fill` makes it as large as fits | `lines` |
| `stack` | code and result cards piling up, tilted | `items` |
| `gallery` | a grid of results popping in | `items` |
| `layers` | sheets stacking, each with a tab label | `items` |
| `window` | screenshots in turn, slowly drifting | `items` |
| `zoom` | two renderings side by side, zooming into one point | `a`, `b` |
| `compare` | before/after, a divider sweeps across | `from`, `to` |
| `numbers` | horizontal bars growing in turn | `items` |
| `board` | task board, cards move between columns | `data` |
| `steps` | numbered steps appearing one after another | `items` |
| `features` | a grid of feature cards, each with an optional icon | `items` |
| `device` | a screenshot in a phone, tablet or laptop shell, with text | `screen` |
| `quote` | a large quotation, then its author and role | `text` |
| `shot` | a store screenshot: headline and framed screenshot, fitted to any size | `image` |
| `promo` | a store tile or banner: logo, name, tagline, optional screenshot | `text` |

`steps`, `features`, `device`, `quote`, `shot`, `promo`, `diagram` (`spec`, `title`, `tour: [node ids]`, `weight: bold` for thick lines and large text) expand to a canvas scene; findings point at their fields.

## Canvas (`canvas:` scene key)

Place elements with containers (`layout: page` + `stack`, `row`, `grid`, `split`), not
coordinates: a scene of text, numbers, cards, a process or one app window needs no `at`, and
hand-placed boxes drift, clip and break on another preset. Follow Presentations below for
these. Keep `at` for a cursor, a loose decoration, the long walkthrough here, or artwork whose
exact shape matters, such as a logo (`examples/logo/board.yaml`); even there, let actions
(`slide-in`, `animate` with `scale`) do the moving.

A product walkthrough is one long `canvas` scene: `elements` placed in design-space px and a
`timeline` of actions, so the camera stays continuous. Run `reelspec example walkthrough`.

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
  stagger or ease, read [references/motion.md](references/motion.md): which tool draws what.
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

Elements (`reelspec describe <name>` for props and accepted actions):

| Group | Elements |
|-------|----------|
| Basics | `text` (`spacing: 8` px, `leading: 1.1`, `outline: {width: 6, color: accent}`, `shadow: true`, `words: {free: {color: accent, weight: 900}}`), `math` (simple LaTeX in the text's font: `text: '\frac{1}{x+1}'`, `x^2`, `a_n`, `\sqrt{x}`, `\sum_{n=1}^{\infty}`, `\le`; quote it with `'`), `image`, `svg`, `html`, `shape` (`kind: rect\|ellipse\|line\|arc\|polygon\|star\|path`; motion.md), `icon`, `logo`, `kbd`; `brand-logo` (the theme kit's `brand.logo`); `video` (`src` a local clip, `trim`, `speed`, `loop`, no audio); on both and on `bg` types `image`/`video`: `fit: cover\|contain\|fill`, `focal: [x, y]` (0-1, kept in view under cover), `kenburns: in\|out\|left\|right` or `{from, to, pan}`, `tint: {color, alpha}` (role, ramp step or CSS colour) |
| Frames | `frame-window`, `frame-browser`, `frame-device`, `frame-terminal` |
| UI kit | `composer`, `bubble`, `button`, `card`, `list`, `modal`, `popup`, `consent`, `toast`, `checklist` (`style: select`), `connector-row`, `table`, `stepper`, `search`, `tooltip`; `list`/`checklist`/`stepper` rows are 48 px tall, so their `h` is 48 x rows (5 rows: 240), and a `modal` holding them is that plus its title (~60) and button rows |
| AI | `prompt-box`, `agent-message`, `thinking`, `tool-call`, `diff`, `file-tree` |
| Annotations | `arrow`, `callout`, `balloon`, `highlight`, `badge`, `footnote`, `cursor`; drawn by hand: `hand: true` on a `shape` or `highlight` (`width` px; its form differs in each scene, `seed: 1` gives another), `kind: hand` on an `arrow`, with the `draw` action |
| Connectors | `connector`: `from: inbox.right`, `to: run.left` (an id, optionally a port `top`/`right`/`bottom`/`left`/`center`; none: the nearest side), `route: straight\|elbow\|curve`, `arrow: none\|start\|end\|both`, `label`, `corner`, `dash`; its ends follow their targets at t; `draw` grows it (`reverse: true` from the end); an unknown id or port is `E-TARGET` |
| Groups and masks | `block` (`size: [w, h]`: the elements `in` it are placed in that size and scaled together to its box); `group`: `items: [chip1, chip2]` move, fade, wipe and turn as one (their own actions compose after), box their union or `at`, `clip: true` clips them to it; `marquee` (`by: -200`, `speed: 40` px/s) scrolls them and wraps every `\|by\|` px; `wipe-in` / `wipe-out` `from: left\|right\|top\|bottom\|radial` or `angle: 45`, `soft: 0` to `1` (transparent to solid along the way), on any element; `card`, `popup` and `frame-device` clip their `in` children; `modal` `scope: <id>` dims only that element's box; an unknown or twice-held item is `E-TARGET`; containers `stack`, `row`, `grid`, `split`, `overlay`, `center` hold `items:` without `at` (canvas `layout: page` with `slot:`) |
| Flowcharts | `flow`: `nodes: [{id, text, lane, at}]`, `edges` as `[from, to]` or `[from, to, {label, dash: [6, 4]}]` lists (`dash` is a px pair, never `true`; a back-edge such as `[revise, draft, {label: again, dash: [6, 4]}]` routes around) or `auto` (list order), `dir: lr\|tb`, `lanes`; laid out automatically, and sized to its room in a container (node size and gaps: theme `flow: {node: [w, h], gap: [main, cross]}`); nodes are targetable as `pipe.score` (or the bare id when unique), edges as `pipe.e1` (node ids `e<n>` are reserved)...; `reveal: grow` (`start`, `step` s per edge) shows each node as the edge reaching it finishes; a node `at` overrides its place |
| Charts | `chart`: `kind: bar\|column\|line\|area\|pie\|donut\|scatter`, `data: [12, 30, 55]` or `{series: [{name, data, color}]}` (a scatter: `[[x, y], ...]`), `labels`, `values: true` (each number written; `percent` on a pie) with `prefix`, `suffix`, `format: de-DE`, `stack: true`, `legend: true`, `size: fill` in a container; `animate` `to: {data: [...]}` changes the numbers (load [references/motion.md](references/motion.md) § Charts when a chart is a pie, a scatter or changes); `axes: {y: [0, 100], ticks: 4}` (or `false`); a curve from a formula of x: `{series: [{name, fn: 2^x - 1}]}` with `domain: [0, 4]` (ends may be `2*pi`; every product needs `*`; `ln`, `log2`, `log10`, not `log`); `weight: bold` for thick lines and large numbers over a video; `ref: {y: 80, dash: [4, 4], label: Target}` is targetable as `c.ref` (a `chart-ref` made at resolve): `{target: c.ref, action: animate, to: {y: 60}}` moves it; `tip: true` a dot with a halo at a line's end; `highlight`: a category index or series name; `reveal: sweep` (from the left) or `rise` (from the baseline) from `start` over `dur` s at `ease`, `stagger` s per series (per bar for `rise` on bars) |
| Story (v0.7) | `kpi`: `value`, `from`, `prefix`, `suffix`, `format: de-DE` (locale), `label`, `trend: up\|down\|flat`, `delta` (counts up, the trend comes in after); `timeline`: `items: [{date, title, text}]`, `orient: horizontal\|vertical`, `now: 2` (the line draws, milestones pop in turn); `quote`: `text`, `author`, `role`, `avatar`; `team`: `people: [{name, role, photo}]` (initials without photo), `cols`; `logo-wall`: `logos` (none built in), `marquee: true`; `feature-grid`: `items: [{icon, title, text}]`; `before-after`: `before`, `after` (picture, or `{id: el}`), `split: 0.5`; `cta`: `text`, `button`, `url`; pictures take a path or `{src, fit, focal}`; each times itself from `start` over `dur`, takes no colours (restyle with `styles:`) and fits `grid`/`row`/`stack` cells. `diagram`: a drawspec document (`spec:` or `src: flow.json`; needs `reelspec[drawspec]`), `reveal: nodes\|edges\|steps\|all`, `order: [api, queue]`; `d#api` is a camera and connector target |
| People, a hand, service icons | `person`: `pose: stand\|phone-call\|laptop\|point\|wave`, `talking: true` (the mouth moves with t), `palette: [skin, hair, shirt]` (default shirt: theme accent); the `pose` action (`{target: ana, action: pose, pose: wave}`) tweens the arms (0.4 s). `hand` (`style: illustrated`): a large classic pointing-hand cursor (white, dark outline; `palette` skin fills it) taking `move`, `hover`, `click`, `tap` like `cursor`, its fingertip on `at` or `target`. `icon` also takes about 40 Lucide (ISC) names: `database`, `cloud`, `server`, `smartphone`, `users`, `chart-line`, ... (`reelspec describe icon`). No vendor logos |
| Data and extras | `counter`, `bar`, `qr` (QR code of `text`), `extension-popup` (browser skin, holds elements `in` it), `sparkle`, `model-badge`, `sticker` |

Actions:

| Group | Actions |
|-------|---------|
| Enter/exit | `fade-in`, `fade-out`, `slide-in`, `slide-out`, `pop-in`, `pop-out`, `scale-in`, `scale-out` (`origin: bottom` or a corner such as `top-left` stays still; `scale-*` also `axis: x\|y`, `fade: false`), `blur-in`, `blur-out`, `genie-in`, `genie-out` (`to`: where it minimises), `flip-in`, `flip-out` (3D turn, `axis: x\|y`), `pixelate-in`, `pixelate-out` (`size` px), `typewriter`, `draw` |
| Letter by letter (`text`, `math`) | `scatter-in`, `scatter-out`, `explode-in`, `explode-out`, `scramble-in`, `scramble-out`, `drop-in`, `drop-out`, `dust-in`, `dust-out`; emphasis `wave`, `glitch` (`by` px: how far). One or two a video. On a `text`, every `-in` and `-out` but `dust` and `genie` takes `unit: word\|line\|letter` (motion.md) |
| Emphasis | `pulse`, `wiggle`, `glow`, `spotlight`; `boil`: any element shakes between redrawn copies, like a hand-drawn cartoon (`rate: 8` a second, `by: 5` px, `versions: 3`), to the scene's end unless `dur`; runs beside any other action |
| In place, data | `set`, `insert`, `remove`, `tick`, `show-tooltip`, `stream`, `send`; `flip` (`text: After` turns one word into another); `count`, `grow` |
| Tween | `animate` (`to`: `at`, `size`, `fill`, `stroke`, `color`, `opacity`, `rotate`, `scale`, `width` (its line, px); colours mix in OKLab; any element; overlapping tweens of one key are `E-TIMELINE`) |
| Path motion | `along` (`path`: a `connector` id, `<svg id>#<path id>`, `[[x, y], ...]`, `{circle: [cx, cy, r], from: 0, to: 360}`, or formulas of t: `{x: 2^t - 1, y: 0, t: [0, 3], unit: 185}` = `unit` px from the element's place, y up, `t` even in time (default: seconds of `dur`); `dur` a pass of `repeat`; `trail` s; `rotate: auto`) |
| Voice and morph | `waveform` (`bars: 24`, `level: 0.6`; `level: 0` draws flat bars; `animate` `to: {level: 0}` tweens it), `ripple` (`rings: 3`, `period: 1.5` s); `frame-device` `screen: call`, `caller`, `timer` (s at t = 0, counts with t); `morph` (`{ target: pop, action: morph, to: consent, dur: 0.5 }`): box, radius and fill tween while the contents crossfade, `to` hidden until the end |
| Extras | `burst` (sparkle), `stick` (sticker) |
| Cursor | `move`, `hover`, `click`, `tap`, `swipe`, `type`, `scroll` |
| Camera (`target: camera`) | `zoom-to`, `pan`, `follow`, `shake` |

Skins (`skin:` on a frame): OS windows `macos-light`, `macos-dark`, `windows-light`,
`windows-dark`, `gnome-light`, `gnome-dark`, `kde-light`, `kde-dark`, `ios-light`,
`ios-dark`, `android-light`, `android-dark`; browsers `chrome`, `firefox`, `safari`,
`edge`; devices `iphone`, `android-phone`, `ipad`, `android-tablet`, `laptop`; terminals
`terminal-light`, `terminal-dark`.

## Explainers

For a diagram, chart or scene that moves (data through a pipeline, a number growing, a
person on a call), use one `canvas` scene and let actions carry the motion:

1. Name what moves and what it explains, in one line per beat.
2. When choosing the tool per beat, read [references/motion.md](references/motion.md); never fake
   motion with stepping copies, one element per frame or a scene per step.
   A shape also takes `fill: none`, `dash` and `fill: shimmer` (a loading bar); `run`,
   `sessions` and `edit-list` time themselves, so give them no timeline entries.
3. `reelspec describe <name>` before writing each element or action not used before.
4. `check`, then `still --t` at the middle of each beat: frames are a function of t, so
   a still shows exactly what the video will.

Generic boards: `examples/explainers/flow.yaml` (dots along a flow), `examples/explainers/formula.yaml` (curves and a race from formulas), `examples/explainers/text-effects.yaml` (words that spin and burst, maths),
`examples/explainers/timing.yaml` (repeats, staggered starts, bounces), `examples/explainers/line-width.yaml` (`ease` on story elements, line widths), `examples/explainers/directions.yaml` (appearing and growing in any direction), `examples/explainers/text-settings.yaml`, `examples/explainers/shapes.yaml`, `examples/explainers/text-units.yaml`,
`examples/explainers/chart.yaml` (a line past a moving target), `examples/explainers/charts.yaml` (donut, stacked, scatter), `examples/explainers/call.yaml`
(a call with a waveform), and in the same folder `run.yaml` (an agent run), `sessions.yaml`
(sessions in parallel), `edit-list.yaml` (rules pruned from a file).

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
   edge. Load [references/story-layouts.md](references/story-layouts.md) before writing a
   scene with several numbers, a number and a chart, a process, an app window or big type:
   it has each one laid out without `at`.

Rules: **containers before `at`** (`at` only for what no container or relation can place);
**media under `media/`**: pictures and clips resolve beside the board, else in
`<project>/media/` (the folder holding `reelspec.toml`), never outside those folders; a file
in neither is `E-MEDIA` for a video, `E-ASSET` for a picture; **run
`check --boxes` after the first `check`**: it prints `scene/id x y w h` per element, so a
box near an edge or a `W-CROWDED` container shows before any render. Examples:
`examples/stories/` (growth story, product launch, team intro, investor update).

## Findings

| Code | Fix |
|------|-----|
| `E-SCHEMA` | Unknown or missing field, or wrong type: match `reelspec describe`. A parse error or a field named like prose: quote text holding `,` `:` `#`. |
| `E-VERSION` | Set `version: 1`. |
| `E-ASSET` | File not found beside the board (pictures also in `<project>/media/`), or outside those folders: fix the path or create the file. |
| `E-VAR`, `E-VAR-TYPE`, `E-VAR-RESOLVE` | `{{name}}` unresolved: pass `--var name=value` or remove it. A value that does not fit its `type`/`format`, or a list var inside longer text. A `from` source failed with no `fallback`: add one. |
| `E-TARGET` | Reference to nothing (column, scene id, zoom `focus` outside 0..1, a `box:` name not in the box file or an image not drawn in the scene): use a real one. |
| `E-OVERFLOW` | Text does not fit: shorten it, split the scene, or widen the box (`w`, `codeW`). "card or list box cuts off": make the box 48 px per row (and its `modal`/window taller to hold it). On a canvas `at`: the element runs past the design space; move or shrink it. Laid out (containers, relations): past the safe area; `check --boxes` prints `scene/id x y w h`. "its content reaches ... past its box": the element's content is bigger than its box (a `growth` under 360 px wide, a `kpi` suffix): give it more room. Kin: `W-EDGE` (a laid-out element draws within the edge margin of the frame: give its container `pad`), `W-OVERLAP` (laid-out siblings overlap: move one, or use an `overlay`; or a border, a chart line or a phone's camera runs through a text: move it), `W-CROWDED` (a container's children need more than its box, or a text sits against its card's side: grow it or show less). |
| `E-FONT-MIN` | Text too small at output width: raise `fontSize`/`size` or shorten lines; on a canvas, drop a `size` larger than the default. |
| `E-SAFE-AREA` | Text under platform UI: move or shorten it (vertical presets keep big margins). |
| `E-LENGTH` | Board longer than the preset allows: drop scenes or shorten `dur`. |
| `E-SIZE-BUDGET` | Estimated file too big: fewer/shorter scenes, smaller images, another preset. |
| `E-I18N-KEY` | A `{{t.key}}` missing from `i18n/<locale>.yaml` (or the file is missing): add it; the finding names the `locale`. |
| `E-BATCH-NAME`, `E-BATCH-DUP` | `batch -o` must use a row column (`{{row.col}}`) that every row has, with no `/` or `..` in its value, and give each row its own name. |
| `E-RUNTIME` | The page threw: check field values; the message holds the stack. |
| `E-MEDIA`, `W-MEDIA-SIZE`, `E-DIAGRAM` | A video `src` that cannot be used: missing, outside the board's folder and `<project>/media/`, a URL (local files only; web via `capture`), unreadable by ffmpeg, or `trim` past the end or backwards: fix the path or trim. One clip at half the GIF budget or more: trim it, shrink its box, or render MP4. `E-DIAGRAM`: drawspec missing (install `reelspec[drawspec]`), or its own error at the pointer under `spec`. |
| `W-READING-TIME` | `dur` shorter than reading + animation time: omit `dur` or raise it. |
| `W-STATIC-HOLD` | over 2.5 s with nothing moving or revealed (`defaults.pace: reveal`): omit `dur`, shorten it, or `pace: hold` for a graphic over footage. |
| `E-ELEMENT` | Unknown element `type`: pick one from `reelspec scenes --kind element`. |
| `E-DUP-ID` | Two elements of a scene share an `id`: rename one. |
| `E-ACTION` | Unknown action, or one the target's element does not accept: see `reelspec describe <element>`. |
| `E-LAYOUT` | `flow` nodes overlap, or an edge crosses a node, after layout: change or drop the node's `at`, or give the flow more room. |
| `E-TIMELINE` | An entry ends after the scene's `dur`, or two entries drive one property at once: move one. |
| `E-SKIN` | Unknown skin: pick one from `reelspec scenes --kind skin`. |
| `E-QR-OVERFLOW` | A `qr` element's `text` is too long for any QR code: shorten it or lower `error`. |
| `E-THEME` | Unknown theme name or `extends`, or a theme file that does not load. |
| `E-BRAND-LOCK`, `E-KIT`, `E-BLOCK` | The board overrides what its brand kit locks: a palette colour, a font, the logo, or a `bg` colour outside the palette. `E-KIT`: the style that `kit:` names is missing or its `kit.yaml` is wrong (the message names the file). `E-BLOCK`: a block's param is missing, unknown or of the wrong type (the message lists what it takes), or `play`/`leave` targets no block. |
| `E-PALETTE` | A palette source colour that does not parse, or a role that cannot reach its contrast on `bg` (for a brand-coloured ground set the palette's `bg`, not `roles.bg`). |
| `E-PART`, `E-PRESET` | A project preset's `size` over 4096 px a side (`E-PRESET`). An unknown palette, a knob a look part does not take (the message lists those it takes), `surface`/`motion` in a scene's `theme:`, or a project folder problem: a bad `reelspec.toml`, a part file that is not safe YAML, or a name given twice. |
| `E-PLUGIN` | A code plugin (installed, or listed in `reelspec.toml`) did not load: an error in it, a `reelspec_api` other than 1, a missing JS file, or a name a built-in or another plugin already has; the message gives its path. |
| `W-TRUST` | The project's `reelspec.toml` lists plugins, which are code, and the user has not trusted the folder: they did not run, so what they add is missing. Ask the user; if they agree, `reelspec trust` there, once. |
| `E-STYLE` | A `styles:` rule, `style:` mapping or `variant:` is wrong: an unknown selector, variant or style part, a bad value, or a key the element does not take (the message lists those it takes). |
| `I-SHADOW` | Info: a part in the project folder (`reelspec.toml`'s `[parts] dir`) has the name of a built-in and replaces it. |
| `I-LOOK` | Info for a look (`theme: {name, palette, tone, ...}`): the theme, its dials and each part with its source. |
| `I-BRAND-MAP` | Info from `brand import`: which token filled each palette role and font, and which were left unset (the `default` theme's value applies). |
| `E-FONT`, `W-FONT-UNEMBEDDED` | A `google:`/`system:` font not found (or not cached with `--offline`): fix the name or go online once. (`info`) A bare family: use `google:`, `system:` or a file. |
| `W-MOTION-FAST`, `W-MOTION-CUTS` | Cursor or camera too fast, or a cursor move under 0.25 s: raise `dur`. More than one cut a second: merge scenes or use `fade`. |
| `W-CONTRAST` | Text below 4.5:1 (3:1 at 24 px and up) on its background: change colours. |
| `I-SHRUNK` | (`info`) `fit: shrink` (in `defaults` or on a scene) made text smaller to fit; it never goes below the preset's minimum, past that it is `E-OVERFLOW`. |
| `I-SCALE-CLAMPED` | (`info`) a `scale`/`width`/`height` knob asked for more than the preset's safe area; the box is drawn at the largest zoom that fits. |
| `I-STYLE` | (`info`) what `style: auto` picked for this seed; set a part yourself to keep it. |
| `W-GLYPH-MISSING` | No font draws some characters in this locale (RTL locales get `dir="rtl"`; CJK, Arabic, Hebrew and emoji text gets a pinned Noto font): add a font that has them or drop them. |
| `E-PICTURE-STORE`, `E-PICTURE-COUNT`, `W-PICTURE-COUNT`, `W-PICTURE-UNUSED`, `E-PICTURE-SHAPE`, `W-PICTURE-SHAPE`, `W-BLURRY`, `W-TEXT-SMALL`, `I-PICTURE-JPEG` | From `pictures`: see the store-pictures reference. |

## Presets

Limits (size, fps, `max_seconds`, `budget_bytes`, `safe_area`, outputs, source) are in `src/reelspec/presets.yaml`. Default `readme-gif` (an 800 px GIF, 30 s, 5 MB).
`readme-gif`, `readme-mp4`, `github-social`, `youtube`, `youtube-shorts`, `instagram-reels`, `tiktok`, `x`, `linkedin`, `instagram-square`, `instagram-portrait`, `product-hunt`, `app-store-preview`, `google-play-video`, `blog-wide`, `blog-1360`, `blog-square`, `blog-walkthrough` (1080x608).
Stills only (`pictures` or `still`, not `render`): `chrome-screenshot`, `chrome-promo-small`, `chrome-promo-marquee`, `firefox-amo`, `google-play-feature`, `google-play-phone`, `google-play-tablet`, `snap-screenshot`, `snap-banner`, `microsoft-store`, `mac-app-store`, `app-store-iphone`, `app-store-ipad`, `link-preview`, `x-post`, `instagram-story`.

## Tips

- 4-6 scenes, 15-30 s, one idea each, `title` first, `outro` last; leave `dur` out. A walkthrough
  is one 15-20 s `canvas` scene with `defaults.loop: true` and a `footnote` saying it is simulated.
- Show real output (files the build wrote), not mock-ups; use `--var` for live numbers.
- For a real UI, `capture` it with boxes, then point callouts, cursor and camera at
  `box:` targets; for a company's look, `brand import` its tokens into a kit.

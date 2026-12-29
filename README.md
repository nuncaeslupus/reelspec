# reelspec

<!-- mcp-name: io.github.nuncaeslupus/reelspec -->

**Full promotional videos, or graphics for your YouTube videos: your AI agent writes a short
text file, and reelspec checks it and turns it into a GIF or MP4.**

<p align="center">
  <img src="https://raw.githubusercontent.com/nuncaeslupus/reelspec/main/docs/hero.png" width="100%" alt="reelspec engineering sheet: the logo and wordmark, a YAML storyboard in a code window, and on a film strip the frames reelspec renders from it, in the default, paper and retro-terminal themes">
</p>

[![CI](https://github.com/nuncaeslupus/reelspec/actions/workflows/ci.yml/badge.svg)](https://github.com/nuncaeslupus/reelspec/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/nuncaeslupus/reelspec/badge)](https://scorecard.dev/viewer/?uri=github.com/nuncaeslupus/reelspec)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/18483/badge)](https://www.bestpractices.dev/projects/18483)
[![Ask DeepWiki](https://img.shields.io/badge/Ask-DeepWiki-blue)](https://deepwiki.com/nuncaeslupus/reelspec)
[![PyPI](https://img.shields.io/pypi/v/reelspec)](https://pypi.org/project/reelspec/)
[![reelspec MCP server – quality and maintenance score on Glama](https://glama.ai/mcp/servers/nuncaeslupus/reelspec/badges/score.svg)](https://glama.ai/mcp/servers/nuncaeslupus/reelspec)
[![reelspec on mcprush](https://mcprush.com/badge/reelspec-mcp/score.svg)](https://mcprush.com/to/reelspec-mcp?ref=badge)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/nuncaeslupus/reelspec/blob/main/LICENSE)
<!-- claude-arsenal:attribution: added by claude-arsenal's /init. Delete this block to drop it (it is not put back), or set `attribution = false` in the arsenal config.toml. -->
[![Built with claude-arsenal](https://img.shields.io/badge/built%20with-claude--arsenal-d97756)](https://github.com/nuncaeslupus/claude-arsenal)
<!-- /claude-arsenal:attribution -->

[![reelspec demo: titles, code that comes alive, an app promo, graphics over a YouTube video, charts, animated diagrams, a map, a desert, a sea, people, hand-drawn lines, one file filled with variables and the editing window, then the YAML file that made it all](https://raw.githubusercontent.com/nuncaeslupus/reelspec/main/examples/everything/everything.webp)](https://github.com/nuncaeslupus/reelspec/blob/main/examples/everything/everything.mp4)

This video ([full quality](https://github.com/nuncaeslupus/reelspec/blob/main/examples/everything/everything.mp4)) was made with reelspec from
[one YAML file](https://github.com/nuncaeslupus/reelspec/blob/main/examples/everything/board.yaml) that an AI wrote, with
a logo and a short clip beside it. reelspec is free and open source.

## Why reelspec

A good demo video explains a project in seconds, but it is slow to make by hand and out of
date by the next release. reelspec keeps the video as a text file in your repo, the
storyboard, so it is reliable and easy to change:

- **Reliable.** The same storyboard always gives the same video. Before rendering,
  `reelspec check` finds text that does not fit, scenes too short to read and files over
  the size limit, and says where to fix each one.
- **Easy to change.** New wording, colours or version number? Edit a line and render again.
  Changes show up in a diff, and CI can rebuild the video on every release.
- **Keep the figures in one file.** `data: prices.csv` fills the charts, and
  `{{= max(price) | fixed:2}}` writes a figure in any text. New prices are a new file, and only
  what shows them is drawn again.
- **Fill it with variables.** Write `{{name}}` in the file and give the values when you render,
  one video per row of a CSV file, or live from places like GitHub stars.
- **Made for agents.** Scenes, windows, charts, cursors and themes are ready-made parts that
  an agent finds and combines from the command line or over MCP. reelspec has no AI inside
  and needs no API key.
- **Free.** Open source under the MIT licence: no account, no watermark.

**Who it is for:** maintainers who want a README demo, teams announcing a release, YouTube
authors who want titles, charts and diagrams over their footage, and anyone who asks an AI agent for a video and wants to be able to correct it.

**When to use it:** full promotional videos, graphics for YouTube videos (`--format mov` keeps
them transparent), README GIFs, release videos, social clips, product walkthroughs, and short presentations such as a growth story or an investor update.

**When not to:** to edit footage you already have, or to record your screen live.

## How it works

1. **Ask.** Tell your agent what the video is for. The
   [promo guide](https://github.com/nuncaeslupus/reelspec/blob/main/skills/reelspec/references/promo-guide.md)
   has it read your project, choose what to show and agree an outline with you first.
2. **Write.** The agent writes the storyboard: a YAML or JSON list of scenes that uses your
   project's real output and screenshots.
3. **Check.** `reelspec check` reports problems, and `reelspec sheet` draws one picture per
   scene to look at.
4. **Render.** A headless browser draws every frame and ffmpeg encodes the GIF and MP4.
   `--var version=1.4.0` fills `{{version}}`, so numbers stay correct by themselves.

## Usage

### Start with your agent

Use an agent that works in a folder on your computer and can run commands. Open an empty
folder, or your project, and paste this:

> Install reelspec with `uv tool install reelspec` (or `pipx install reelspec`), run
> `reelspec setup --skill`, and make me a 20-second video about ...

| Agent | Where |
|---|---|
| Claude | The desktop app, Code tab, with a local folder; or Claude Code in a terminal |
| ChatGPT and Codex | The ChatGPT desktop app, or Codex in a terminal or your editor |
| Gemini | Antigravity (app or CLI), or Gemini CLI |
| Grok | Grok Build: run `grok` in the folder |
| Any other | Any agent that runs commands. Ask it to read `reelspec guide skill` first |

`setup --skill` copies the instructions to `~/.agents/skills/` (and to `~/.claude/skills/` when
Claude is on the computer), where these agents look for them; start a new chat if yours does not see them. In Claude you can add
them as a plugin instead: `/plugin marketplace add nuncaeslupus/reelspec`, then
`/plugin install reelspec@reelspec`. Apps that connect MCP servers can use `reelspec mcp`.
A chat that only runs on the web needs to be allowed to install programs.

Do you often make the same kind of video? Ask your agent to save your style: your colours,
fonts and blocks, such as titles and hand-drawn notes, ready for the next one.

### In a window, with a chat

`reelspec app` (from 0.14) opens your video in the browser. Click anything in it to change it,
undo, see it over your own footage, export it, or ask for changes in a chat that uses your
own Claude Code. The [short guide](https://github.com/nuncaeslupus/reelspec/blob/main/docs/app.md)
is for people who make videos, not code.

[![The window of reelspec app: the video, the controls of what was clicked, and the chat](https://raw.githubusercontent.com/nuncaeslupus/reelspec/main/docs/app.webp)](https://github.com/nuncaeslupus/reelspec/blob/main/docs/app.md)

### By hand

```bash
uv tool install reelspec   # or: pipx install reelspec
reelspec setup             # gets the browser and ffmpeg ready; --skill adds the skill for your agent
```

A release goes to PyPI and the MCP registry when a merged PR bumps `version` in
`pyproject.toml` and CI passes on main.

Your agent can run both for you. `setup` downloads the browser that draws the frames (or uses
the Chrome or Edge you have when it can't); ffmpeg comes with reelspec, and one already on PATH
is used first. `render` draws frames on several browser pages at once, one per CPU core up to 4; `--jobs N` or `REELSPEC_JOBS` changes that.
Rendering a board again draws only the frames that changed since the last render of the same
output; `--fresh` (or `REELSPEC_REUSE=0`) draws them all. An MP4 alone is encoded by the browser as it
draws, which is about three times faster; `REELSPEC_FILM=0` takes screenshots and runs x264, for a
file about half the size. Its colours are BT.709 in full range, and tagged so.

Verbs: `setup`, `guide` (how to plan a good video), `scenes`, `describe <template>`, `schema`, `example [template]`,
`check <board> [--json]`, `still <board> --t <s> -o f.png`, `sheet <board> -o f.png`,
`render <board> [-o base] [--format gif,mp4,mov,webm]`, `styles`, `batch`, `build`, and in v0.4
`capture`, `frame`, `brand` (below). Common flags: `--var k=v`, `--preset`.

```bash
reelspec guide                        # read first: from your project to an agreed outline
reelspec example > demo.yaml          # a full board to start from
reelspec find "show a number growing" # the parts that fit, ready to paste
reelspec scenes                       # templates; `reelspec describe terminal` for fields
reelspec check demo.yaml --json       # findings with pointer and code; exit 1 on errors
reelspec sheet demo.yaml -o sheet.png # one tile per scene (--every 1: per second), to look at
reelspec render demo.yaml -o demo     # demo.gif and demo.mp4
reelspec render demo.yaml --var version=1.4.0 --preset readme-mp4
```

### Store pictures

The same storyboard format makes the pictures of a store listing: one scene is one picture,
drawn and checked at every size the store asks for.

![Pictures for the Chrome Web Store, Firefox Add-ons and the Snap Store, from one storyboard](https://raw.githubusercontent.com/nuncaeslupus/reelspec/main/examples/store/pictures.png)

```bash
reelspec pictures                                   # the stores, with their sizes and limits
reelspec pictures board.yaml --store chrome,firefox,snap --sheet all.png
reelspec pictures board.yaml --store social         # Instagram, Facebook, X, LinkedIn, link previews, GitHub
```

Board and phone version: [`examples/store/`](https://github.com/nuncaeslupus/reelspec/tree/main/examples/store/).

Agents: start from [`skills/reelspec/SKILL.md`](https://github.com/nuncaeslupus/reelspec/blob/main/skills/reelspec/SKILL.md) and
[`llms.txt`](https://github.com/nuncaeslupus/reelspec/blob/main/llms.txt); contributors from [`AGENTS.md`](https://github.com/nuncaeslupus/reelspec/blob/main/AGENTS.md).

## Scene types

`title`, `outro`, `chat`, `split`, `terminal`, `stack`, `gallery` (optionally zooming in),
`layers`, `window`, `zoom`, `compare`, `numbers`, `board`, and the canvas presets `steps`,
`features`, `device`, `quote`, `shot`, `promo` (`reelspec scenes` lists them).

## v0.2

- **Canvas scenes**: free layout of elements with a `timeline` of actions, beside the
  templates. Presets build common canvases for you.
- **Overlays**: annotations (footnote, cursor, ...) above any scene, template or canvas.
- **UI kit and skins**: composer, modal, consent, toast, cards and more, styled by a skin.
- **Cursor and camera**: cursor moves and clicks; camera `zoom-to`, `pan`, `follow`, `turn`,
  `shake`, and `depth` on elements, so that near things move more than far ones.
- **Colour**: `filter` (blur, brightness, tint, black and white), `blend` modes and gradients on
  shapes and text, all but the blend animated.
- **Maps**: `map` draws the world, a continent or any country, colours countries one by one,
  names places and draws the routes between them; the camera zooms to a country and anything
  can travel along a route.
- **Presets**: output sizes for READMEs, social, stores and blogs (`--preset`).
- **Themes and fonts**: `default`, `calm` or a theme file; `google:` fonts are pinned by
  sha256 in `reelspec.fonts.lock` (`--offline` uses the cache, `--update-fonts` re-pins).
- `reelspec example walkthrough` prints a full canvas example; `reelspec scenes --kind
  element` (or `template`, `action`, `skin`, `theme`) lists each registry.

## v0.3

- **Reading pace**: text is revealed as it is read (`defaults.pace: reveal`, the default);
  `pace: hold` keeps the v0.2 timing.
- **Live vars**: typed `vars` filled from `gh:stars`, `npm:version`, `pypi:version`, a JSON
  file, a file count or a `REELSPEC_*` variable, cached and with fallbacks
  (`examples/live-stars.yaml`).
- **Batch**: `reelspec batch board.yaml --rows data.csv` renders one video per row
  (`examples/batch/`).
- **Locales**: `locales: [en, es, ja, ar]` and `i18n/<locale>.yaml`; `check` measures every
  locale, RTL and CJK included (`examples/i18n/`).
- **CI**: `reelspec build` renders only boards whose inputs changed; `action.yml` runs it
  (`docs/action.md`).
- **Style**: 12 themes, 14 animated backgrounds, motion profiles, 11 transitions, layout
  variants, and `style: auto --seed N`; `reelspec styles` draws a board in every theme
  (`examples/styles/`).

## v0.4

- **Brand kits**: a theme with a `brand` block (`logo`, `lock`, `allow`); a board that
  overrides a locked field gets `E-BRAND-LOCK`, and the `brand-logo` element draws the logo.
  `reelspec brand import tokens.css -o themes/acme.yaml` reads CSS custom properties,
  design-token JSON, a Tailwind theme or a CSV (each mapping is an `I-BRAND-MAP` info);
  `reelspec brand template` prints a skeleton to fill from PDF or DOCX guidelines
  (`examples/brand/board.yaml`).
- **Captures**: `reelspec capture web steps.yaml -o shots/` runs Playwright steps and writes
  `<shot>.png` plus `<shot>.boxes.json`; `reelspec capture android NAME -o shots/` (adb),
  `reelspec capture ios NAME -o shots/` (Simulator), `reelspec capture desktop NAME -o shots/`
  (screencapture, grim or import, ffmpeg gdigrab; `--window TITLE` for one Windows window).
- **`box:` targets**: `target: "box:shots/home.png#save"` puts a callout, cursor or camera on
  a captured box, wherever the image is drawn (`examples/capture/board.yaml`).
- **`frame`**: `reelspec frame in.png -o out.png` trims a screenshot's title bar and borders;
  `--skin macos-dark` re-frames it; frame elements take `src` with `trim: auto`.
- **Template size**: templates scale to the preset's size; `window`, `terminal`, `chat`,
  `compare`, `split` and `device` take `width`, `height` (px or `%`) and `scale`.

## v0.5

Explainer tools: motion that reads as a diagram, a chart or a scene, each frame still a
function of t.

- **Tweens**: `animate` tweens `at`, `size`, `fill`, `stroke`, `color`, `opacity`, `rotate`
  and `scale` with any `ease` (names, a cubic-bezier list, `steps(n)`); colours mix in OKLab.
  `grow` takes `axis` and `origin`; shapes take `dash`, `fill: none` and `fill: shimmer`.
- **Connectors and paths**: `connector` (ports, `route: straight|elbow|curve`, ends follow
  their targets); `along` moves dots along a connector, an `svg` path or an orbit, with
  `stagger`, `repeat`, `trail` and `rotate: auto`.
- **Flowcharts and charts**: `flow` lays nodes and edges out automatically (`E-LAYOUT` when
  they collide) and reveals them with `reveal: grow`; `chart` draws bars (stacked too),
  lines, areas, pies, donuts and scatter plots with `reveal: sweep|rise`, written values, a
  movable `ref` line, and numbers that change while the chart is on screen.
- **Masks and groups**: `wipe-in`/`wipe-out` (at any `angle`, with a sharp or `soft` edge), containers that clip, `group` and `marquee`.
- **People, voice, UI**: a `person`, or any SVG character, that walks, jumps, talks, looks and gestures; an
  illustrated `hand`; 2,212 Lucide icons, colour emoji; `waveform`, `ripple`, a call screen, `morph`; `table`, `stepper`, `search`.
- **Timing**: every action takes `repeat: 3` or `loop` and a list of targets that start
  `stagger` seconds apart; eases `bounce` and `elastic` take a strength (`{bounce: 0.4}`).
- **Boil**: `boil` makes any element shake between a few redrawn copies, like a hand-drawn
  cartoon (`rate`: how fast, `by`: how far, `versions`).
- **Text effects**: a word spins into another (`flip` with `text`); letters scatter, explode,
  scramble, drop, blow away as dust, ride a `wave` or `glitch`; anything can `pixelate`.
- **Masks**: `mask: star`, or `mask: {text: SEA}`, shows any element only inside a shape or a text,
  which can move, turn, zoom and have a soft edge.
- **Maths**: `math` writes `\frac{1}{x+1}`, `x^2`, `\sqrt{x}` and sums in the text's own font.

Examples: `examples/explainers/flow.yaml`, `examples/explainers/chart.yaml`, `examples/explainers/charts.yaml`, `examples/explainers/diagram-pieces.yaml`,
`examples/explainers/call.yaml`, `examples/explainers/formula.yaml` (curves and motion
written as formulas such as `2^x - 1`), `examples/explainers/text-effects.yaml`,
`examples/explainers/timing.yaml`,
`examples/explainers/line-width.yaml`,
`examples/explainers/directions.yaml` (elements that appear and grow in any direction),
`examples/explainers/text-settings.yaml` (letter spacing, outlines, shadows, coloured words),
`examples/explainers/shapes.yaml` (stars, polygons, arcs, your own paths, one turning into another),
`examples/explainers/masks.yaml` (a picture inside a word, a star or a soft light),
`examples/explainers/text-units.yaml` (text that enters and leaves by word or line),
`examples/explainers/depth.yaml` (a camera that turns, near and far layers),
`examples/explainers/colours.yaml` (filters, blend modes and gradients),
`examples/explainers/traffic.yaml` (cars, a bus, a skater and a plane on their way),
`examples/explainers/farm.yaml` (a horse, a fox, a rabbit and a hen go by while a cow eats),
`examples/explainers/forecast.yaml` (tomorrow's weather on a map, then the week),
`examples/explainers/solids.yaml` (a box that grows as it turns, a cone in its cylinder, a room),
`examples/explainers/market.yaml` (a stall made of blocks, an apple in a hand, shadows that follow the sun),
`examples/explainers/figures.yaml` (ten drawn people, each walking its own way),
`examples/explainers/characters.yaml` (a person, a robot and a monster with the same moves),
`examples/explainers/maps.yaml` (countries, routes and a plane on its way),
`examples/explainers/effects.yaml` (confetti, snow, smoke, sparks, a comic burst, countdowns) and
`examples/explainers/creator-blocks.yaml` (an opening hook, a name tag and a subscribe reminder).

## v0.6

- **Looks you can tune**: a theme is now a mood (`clean`, `calm`, `bold`, `warm`,
  `optimistic`, `technical`, `elegant`, `gentle`, `playful`, `editorial`, `night`, `retro`,
  `minimal`, `natural`, `cinematic`, `futuristic`) moved by dials (`tone`, `contrast`,
  `energy`, `roundness`, `density`, `depth`, `texture`) over parts you can swap or tune:
  palette, type set, background (22 types, each with knobs such as a radial gradient's
  `center`, `stops` and `speed`), surface, shape, motion and density. One mood gives very
  different videos; the old theme names still draw the same frames.
  ```yaml
  theme: { name: optimistic, tone: dark, energy: 0.3, palette: ocean, background: { type: radial, center: [0.2, 0.8] } }
  ```
- **Your colours**: `reelspec palette from "#0b5fff,#ff8a00" -o palettes/acme.yaml` derives
  every role (light and dark, contrast-checked) and a ramp from your brand colours; use it
  with `palette: acme`; `--bg primary` puts the video on the brand colour itself. White or grey grounds stay available whatever the palette.
- **Find and compare**: `reelspec options [PART]` lists every part and knob, `reelspec tune
  board.yaml` suggests alternatives for what a board uses, `reelspec looks board.yaml -o
  looks.png --dial energy=0,1` draws the board across themes and dials. Ask your agent
  "I don't like it": the skill has it offer three concrete changes and one of your own.
- **Keep a style**: `reelspec kit new my-channel` starts a style with 10 blocks
  (title card, boxed note, big number...); `kit: my-channel` uses it in any video.
- **Add your own**: `reelspec new palette|theme|background|skin|typeset|element|action NAME`
  writes a commented part into a project folder (`reelspec.toml`); elements and actions are
  small Python plugins with their own page code, and run once you `reelspec trust` the
  folder. `styles:` with `class:` and `variant:`
  restyles single elements.
- **MCP**: `reelspec mcp` serves the same verbs as MCP tools (`pip install 'reelspec[mcp]'`),
  e.g. `claude mcp add reelspec -- uvx --from 'reelspec[mcp]' reelspec mcp`. Stills and sheets
  come back as pictures in the reply, and a refused call as JSON findings with pointers.
- **Agent runs**: `run` draws a line from a start to a goal with tool calls as `stops`; the
  head pauses at each, and its `outcome` (`allow`, `ask` with an allow/deny prompt, `block`,
  `pass`, `fail`) decides what follows: a `detour` through named files and back, a `reroute`
  after a failed check, or the end of the run. `ends` ghost alternative endings. It times
  itself, so a scene lasts until the run is over. Example: `examples/explainers/run.yaml`.
- **Sessions in parallel**: `sessions` is a grid of sessions or PRs whose status (`idle`,
  `running`, `done`, `merged`, `failed`, `sent-back`) `events` set over time; an event with a
  `label` reuses the slot. Example: `examples/explainers/sessions.yaml`.
- **File edits as a diff**: `edit-list` shows a file's `lines` and `edits` that strike,
  remove (the list closes up), reword or add a line. Example:
  `examples/explainers/edit-list.yaml`.

## v0.7

Presentations: a story told in slides, written without coordinates.

- **Layout without coordinates**: containers `stack`, `row`, `grid`, `split`, `overlay` and
  `center`, a canvas `layout: page` with `slot`s, and relations (`below`, `beside`, `near`,
  `align`) place every element. Exact positions (`at`) are optional: they are for artwork
  whose shape matters, such as the animated logo in `examples/logo/`, not for ordinary scenes.
  `reelspec check board.yaml --boxes` prints where each element landed (`scene/id x y w h`).
  `check` also reports text a short box cuts off, a field its dialog cuts off, text partly under
  another element.
- **Media**: `image` and `video` elements and backgrounds take your photos and clips from
  `media/` (`trim`, `speed`, `loop`, `fit`, `focal`, `kenburns`, `tint`).
- **Story elements**: `kpi`, `growth`, `timeline`, `quote`, `team`, `logo-wall`,
  `feature-grid`, `before-after` and `cta`, each timing itself and taking the theme's colours.
- **Diagrams**: a `diagram` scene or element draws a drawspec document and reveals it piece
  by piece, traced, grown or drawn by hand; each piece can then move, change colour or leave,
  and a diagram can turn into another (`reelspec setup` installs `reelspec[drawspec]`); `weight: bold` gives it thick lines and large
  text for video.
- **Overlays for a video editor**: `render --format mov` leaves the background out (ProRes 4444
  with alpha, for Premiere and the like); `--format webm` is a small one for a web
  page, and `still --transparent` a PNG.

Examples: [`examples/stories/`](https://github.com/nuncaeslupus/reelspec/tree/main/examples/stories/) (a growth story, a product launch, a team
intro, an investor update with a diagram).

## Origin

reelspec grew out of the showcase skill of
[claude-arsenal](https://github.com/nuncaeslupus/claude-arsenal), which now recommends
reelspec for README demos.

## Licence

MIT

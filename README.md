# reelspec

<!-- claude-arsenal:attribution: added by claude-arsenal's /init. Delete this block to drop it (it is not put back), or set `attribution = false` in the arsenal config.toml. -->
[![Built with claude-arsenal](https://img.shields.io/badge/built%20with-claude--arsenal-d97756)](https://github.com/nuncaeslupus/claude-arsenal)
<!-- /claude-arsenal:attribution -->

Promo videos from a JSON storyboard: scenes in, MP4 and GIF out.

reelspec turns a short `storyboard.json` (a title, a chat with an agent, code beside its
result, a pile of cards, a zoom, a before/after wipe, a bar race, a task board, a closing
line) into a polished promotional video. It is made to be written by an AI agent and run
in CI, so a project's demo video is rebuilt from its own real output on every release.

> Status: v0.1 in progress. The Python package (`reelspec`) checks, previews and renders
> storyboards; see `status/specification.md` and `status/plan.md`. `promo.cjs` stays until
> v0.1 ships.

## How it works

1. **Storyboard.** A JSON list of scenes with their text, colours and durations.
2. **Real output.** Your build step writes the results to show (SVGs, screenshots,
   documents) next to the storyboard. The video never shows a mock-up.
3. **Render.** Every frame is a pure function of time. A headless browser (Playwright)
   steps through the frames and ffmpeg encodes the MP4 and the GIF.
4. **Live numbers.** `--var name=value` fills `{{name}}` anywhere in the storyboard, so
   counts, versions and prices stay correct by themselves.

```bash
node promo.cjs demo/storyboard.json --out demo/demo --gif-width 800 --var kinds=50
```

## Usage

```bash
uv tool install git+https://github.com/nuncaeslupus/reelspec   # or: pipx install git+...
```

It drives Chromium through Playwright (`playwright install chromium` in the tool's
environment if none is found) and needs `ffmpeg` on PATH for `render`.

Verbs: `scenes`, `describe <template>`, `schema`, `example [template]`,
`check <board> [--json]`, `still <board> --t <s> -o f.png`, `sheet <board> -o f.png`,
`render <board> [-o base] [--format gif,mp4]`. Common flags: `--var k=v`, `--preset`.

```bash
reelspec example > demo.yaml          # a full board to start from
reelspec scenes                       # templates; `reelspec describe terminal` for fields
reelspec check demo.yaml --json       # findings with pointer and code; exit 1 on errors
reelspec sheet demo.yaml -o sheet.png # one tile per scene, to look at
reelspec render demo.yaml -o demo     # demo.gif and demo.mp4
reelspec render demo.yaml --var version=1.4.0 --preset readme-mp4
```

Agents: start from [`skills/reelspec/SKILL.md`](skills/reelspec/SKILL.md) and
[`llms.txt`](llms.txt); contributors from [`AGENTS.md`](AGENTS.md).

## Scene types

`title`, `outro`, `chat`, `split`, `terminal`, `stack`, `gallery` (optionally zooming in),
`layers`, `window`, `zoom`, `compare`, `numbers`, `board`, and the canvas presets `steps`,
`features`, `device`, `quote` (`reelspec scenes` lists them).

## v0.2

- **Canvas scenes**: free layout of elements with a `timeline` of actions, beside the
  templates. Presets build common canvases for you.
- **Overlays**: annotations (footnote, cursor, ...) above any scene, template or canvas.
- **UI kit and skins**: composer, modal, consent, toast, cards and more, styled by a skin.
- **Cursor and camera**: cursor moves and clicks; camera `zoom-to`, `pan`, `follow`, `shake`.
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

## Origin

reelspec grew out of the showcase skill of
[claude-arsenal](https://github.com/nuncaeslupus/claude-arsenal), which ships the same
engine for repositories that switch on `demo = "on"`.

## Licence

MIT

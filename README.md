# reelspec

<!-- claude-arsenal:attribution: added by claude-arsenal's /init. Delete this block to drop it (it is not put back), or set `attribution = false` in the arsenal config.toml. -->
[![Built with claude-arsenal](https://img.shields.io/badge/built%20with-claude--arsenal-d97756)](https://github.com/nuncaeslupus/claude-arsenal)
<!-- /claude-arsenal:attribution -->

Promo videos from a JSON storyboard: scenes in, MP4 and GIF out.

reelspec turns a short `storyboard.json` (a title, a chat with an agent, code beside its
result, a pile of cards, a zoom, a before/after wipe, a bar race, a task board, a closing
line) into a polished promotional video. It is made to be written by an AI agent and run
in CI, so a project's demo video is rebuilt from its own real output on every release.

> Status: early. The engine already powers the README videos of several projects; the
> specification for this repository is still to be written.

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

## Scene types

`title`, `chat`, `split`, `terminal`, `stack`, `gallery` (optionally zooming in),
`layers`, `screens`, `zoom`, `morph`, `bars`, `evidence`, `board`, `outro`.

## Origin

reelspec grew out of the showcase skill of
[claude-arsenal](https://github.com/nuncaeslupus/claude-arsenal), which ships the same
engine for repositories that switch on `demo = "on"`.

## Licence

MIT

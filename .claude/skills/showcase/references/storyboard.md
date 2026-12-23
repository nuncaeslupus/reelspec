# Writing a demo storyboard

Read this when filling in `demo/board.yaml` (reelspec, the recommended engine) or,
as the fallback, `demo/storyboard.json` (the bundled `demo/promo.cjs`). Both
render to `demo/demo.mp4` and `demo/demo.gif`, and every frame is a pure function
of time, so a render is reproducible.

## Decide what to show first

Run `reelspec guide` before writing any scene, whichever engine renders it:

```bash
uvx --from git+https://github.com/nuncaeslupus/reelspec reelspec guide
```

It prints the promo guide: how to read the repo, choose 3 to 5 features, agree a
plain-words outline with the user, and keep the video clear. It is the one copy of
that advice (`reelspec guide skill` prints how to write and check a board). Version
0.8.0 and older lack the command, so leave `@<tag>` off here even when the repo pins
one. If uv cannot run, read
[the same guide](https://raw.githubusercontent.com/nuncaeslupus/reelspec/main/skills/reelspec/references/promo-guide.md)
online. If neither works, keep its core: say what the tool is for first, follow one
real story, one idea per scene.

## Rules for a README demo

- **Input on the left, its result on the same row on the right** (`split`), so the
  eye reads cause then effect without searching.
- **Slow pace**: in reelspec set `defaults: {pace: hold}` (all text at once, held
  long enough to read) and give a scene a fixed `dur` when its result appears late.
- **No small footnote captions**: if a line matters, make it the scene's text.
- **30 s at most**, 3-6 scenes, ending on an `outro` with the install command and
  the repo URL. Show what the tool is *for*; never a terminal replay.

## reelspec (recommended)

[reelspec](https://github.com/nuncaeslupus/reelspec) reads a YAML board: a
header (`version: 1`, `title`, `description` as alt text, `preset: readme-gif`,
`defaults`) and `scenes`, each one template key (`title`, `split`, `chat`,
`terminal`, `gallery`, `compare`, `numbers`, `outro`, ...). Its own CLI is the
reference, so read it rather than copying fields from here:

```bash
R="uvx --from git+https://github.com/nuncaeslupus/reelspec reelspec"
$R scenes                          # the templates
$R describe split                  # one template's fields
$R check demo/board.yaml           # exit 0 clean; fix each finding at its pointer
$R sheet demo/board.yaml -o "${TMPDIR:-/tmp}/sheet.png"   # one tile per scene
$R render demo/board.yaml -o demo/demo --format gif,mp4
```

A `result:` is a file the build wrote (`build/result.svg`, relative to the
board) or `{html: ...}`. `{{name}}` anywhere is filled by `--var name=value` or a
`vars:` header (which can also read `gh:stars`, `pypi:version` and the like), so
counts and versions are measured, not typed. The reelspec GitHub Action
(`nuncaeslupus/reelspec`, pinned by SHA) renders boards too, but publishes to a
workflow artifact, a commit or the release; keep `make demo` and the shipped
`demo.yml` to publish on the `demo` branch.

## promo.cjs (fallback)

When reelspec cannot run (no uv, or no Chromium the host can install), `scaffold
--demo promo` writes `demo/promo.cjs` and `demo/storyboard.json`. Keep the
shipped `promo.cjs` as it is; a scene it lacks is a reason to restructure the
story, or to use reelspec.

### Scene types (each takes `dur` in seconds)

| type | fields |
|---|---|
| `title` | `text`, `sub` |
| `chat` | `user`, `agent`, `result?`, `agentName?`, `resultW/H?`, `caption?` |
| `split` | `code`, `result`, `file?`, `cmd?`, `title?`, `codeW?`, `fontSize?`, `lang?` (`md`, `sh`) |
| `terminal` | `lines: [{cmd} or {out, pause?}]` or a text file; short, large type |
| `stack`, `gallery`, `layers` | `items` (results), `cols?`, `ratio?`, `zoomIn?` |
| `screens`, `zoom`, `morph` | screenshots in turn, one picture at two scales, a before/after sweep |
| `outro` | `text`, `sub?`, `cmd?`, `url?` |

A **result** is a path to an `.svg`/`.png`/`.jpg`/`.html`/`.txt` file, or
`{"html": "..."}`, relative to the storyboard. `theme` sets `bg panel ink dim
accent accent2 userBubble`. Text may use `<kbd>key</kbd>` and `{{name}}`, filled
by `--var name=value`, so counts and versions are measured, not typed.

## Real outputs only

The `make demo` target writes everything the scenes show into `demo/build/` from
committed inputs (fixtures, public-domain or invented data), then renders:

```make
REELSPEC ?= git+https://github.com/nuncaeslupus/reelspec   # pin: @<tag or SHA>
demo:
	yourproject build examples/sample.txt -o demo/build/result.svg   # the real tool
	uvx --from "$(REELSPEC)" reelspec render demo/board.yaml -o demo/demo \
	  --format gif,mp4 --var version=$$(git describe --tags --abbrev=0)
	# fallback: node demo/promo.cjs demo/storyboard.json --out demo/demo --gif-width 800
```

Scripted chat lines are fine; a made-up result is not. No real personal data, no
live third-party sites, no secrets: the workflow runs on a clean runner.

## Check it by looking

`reelspec sheet` draws one tile per scene and `reelspec still --t <s>` one frame;
for promo.cjs, pull one still per scene from the MP4:

```bash
ffmpeg -ss 10 -i demo/demo.mp4 -frames:v 1 "${TMPDIR:-/tmp}/yourproject-s10.png"
```

Fix text that overflows or clips, drawings that are tiny, low contrast, and
scenes where text goes by too fast to read. Keep the GIF under about 6 MB
(reelspec's `readme-gif` preset budgets 5 MB; for promo.cjs lower `--gif-fps` or
`--gif-width` before cutting scenes).

# Writing a demo storyboard

Read this when filling in `demo/storyboard.json`. The engine, `demo/promo.cjs`,
renders it with Playwright and ffmpeg into `demo/demo.mp4` and `demo/demo.gif`.
Every frame is a pure function of time, so a render is reproducible. Keep the
shipped `promo.cjs` as it is; a scene it lacks is a reason to restructure the
story, or to report the gap upstream.

## The story, in order

An opening question the tool answers, then a **chat** where a person asks an
agent and gets the tool's real result, then the tool's breadth, source on the
left and result on the right, what a user can adapt, a fast pile of results, and
a closing tagline with the install command and the repo URL. 30-50 s at
1280x720. Show what the tool is *for* and how a person or an agent uses it; never
a terminal replay.

## Scene types (each takes `dur` in seconds)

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
demo:
	python3 demo/prep.py        # runs the real tool; writes demo/build/*
	node demo/promo.cjs demo/storyboard.json --out demo/demo --gif-width 800 \
	  --var count=$$(wc -l < demo/build/count.txt)
```

Scripted chat lines are fine; a made-up result is not. No real personal data, no
live third-party sites, no secrets: the workflow runs on a clean runner.

## Check it by looking

Pull one still per scene and read them as a contact sheet:

```bash
ffmpeg -ss 10 -i demo/demo.mp4 -frames:v 1 "${TMPDIR:-/tmp}/yourproject-s10.png"
```

Fix text that overflows or clips, drawings that are tiny, low contrast, and
scenes where text scrolls too fast to read. Keep the GIF under about 6 MB
(`--gif-width 800`; lower `--gif-fps` or `--gif-width` before cutting scenes).

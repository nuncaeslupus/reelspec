---
name: reelspec
description: Writes, checks and renders promo videos (GIF/MP4) and store listing pictures from a YAML or JSON storyboard. Use when the user wants a README demo GIF, a release video, a YouTube or social clip, or extension, snap or app store screenshots built from a project's real output. Not for editing existing video files.
---

# reelspec

A storyboard is a list of scenes; `reelspec` checks it (text fit, timing, budgets) and
renders it. Every frame is a pure function of time, so the same board gives the same video.

CANARY: reelspec-loaded-2026-12-22-4c1b9b80716af447

Load the guide for the job before writing the board:

- before a promo, a repo demo, a launch or release video: [references/promo-guide.md](references/promo-guide.md)
  (what to show, the outline to agree, and how to make it look good);
- slides, an explainer, a walkthrough of an app: [references/canvas.md](references/canvas.md);
- store listing pictures: [references/store-pictures.md](references/store-pictures.md);
- a style to use again: [references/styles.md](references/styles.md). Run `reelspec kit list`
  before a video and propose a saved style that fits; offer once to save one the user likes.

No `reelspec` command: `uv tool install reelspec` (or `pipx install reelspec`), then
`reelspec setup`, which gets ffmpeg and the browser.

## Loop

1. **Outline**: one line per scene, saying what it must show. Agree it with the user.
2. **Find the parts**, all the scenes in one call:
   `reelspec find "show a number growing" "point at a button in a screenshot"`.
   Each answer has an example to paste. Ask in English for what is seen, and do not read
   whole lists to choose. Before nested data (`cards`, `lines`), `reelspec describe NAME`.
3. **Write the board** (below): a template per scene, or a `canvas` with containers.
4. **Check**: `reelspec check demo.yaml --json` (exit 0 ok, 1 errors, 2 usage). Each finding
   says what is wrong at its `pointer`; fix it and repeat until `ok`. When a
   message is not enough, `grep CODE` in [references/findings.md](references/findings.md).
5. **Look**: `reelspec sheet demo.yaml -o sheet.png`, a tile per scene; `reelspec still
   demo.yaml --t 2.5 -o f.png` for one moment. Fix what looks empty, small or crowded, then
   show the user the tuning menu. `sheet`, `still` and `render` check first and stop on
   errors; `--force` draws anyway.
6. **Render**: `reelspec render demo.yaml -o demo --draft` to see the motion
   (`demo.draft.gif`: half the size, 15 frames a second), then without `--draft` for the final `demo.gif` /
   `demo.mp4`.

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

`{{name}}` takes a value from `vars:` or `--var name=value`. Load
[references/project-inputs.md](references/project-inputs.md) when a board takes live numbers,
screenshots of a real UI or a brand kit, or makes many outputs or locales.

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
| `diagram` | an architecture, a sequence, a flow: a drawspec document, revealed part by part (needs `reelspec[drawspec]`) | `spec` or `src` |

More on one: `reelspec describe NAME`, `reelspec example NAME`.

## Canvas

For anything a template does not show: `elements` and a `timeline` of actions on them.
Containers place the elements, so nothing needs coordinates or drifts on another preset:

```yaml
- dur: 5
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 60
        gap: normal
        justify: center
        items:
          - { id: head, type: text, text: Writes per second, size: 40, weight: 700 }
          - { id: n, type: kpi, value: 96000, from: 41000, label: in version 3.2, trend: up }
    timeline:                 # at: seconds, or "+0.3" after the previous entry
      - { at: 0.2, target: head, action: slide-in }
      - { at: "+1.5", target: n, action: pulse }
```

An element is visible from the start unless its first action is an enter one. Load
[references/canvas.md](references/canvas.md) before using a cursor, the camera or `at`, and
[references/motion.md](references/motion.md) before a repeat, a staggered start or a path;
[references/charts.md](references/charts.md) for a chart; for several numbers, a process or
an app window, [references/story-layouts.md](references/story-layouts.md).

## Look

```yaml
theme: { name: clean, tone: light, palette: ocean, background: { type: waves } }
```

- **Brand colours first.** Ask for them (a logo, a site) before choosing a palette; with
  them, `reelspec palette from "#0b5fff,#ff8a00" -o palettes/acme.yaml` and `palette: acme`.
- **Tuning menu.** After the first preview always show a short menu from `reelspec tune
  BOARD`: each part, its alternatives and the top dial moves. The look is never fixed.
- **"I don't like it"**: offer 3 concrete changes from `reelspec tune BOARD`, compare them
  with `reelspec looks BOARD -o looks.png`, apply the pick, repeat.

Moods to start from: `clean`, `calm`, `bold`, `elegant`, `playful`, `technical`,
`cinematic`; the others with `reelspec options theme`. Load
[references/look.md](references/look.md) when the user wants more than a theme and a palette:
dials, backgrounds, fonts, `styles:`, a part of their own.

## Output

`preset:` sets size, rate and limits: `readme-gif` (default), `readme-mp4`, `youtube`,
`youtube-shorts`, `instagram-reels`, `tiktok`, `x`, `linkedin`, `product-hunt`; all of them
with `reelspec scenes --kind preset`. `--format mov,webm` leaves the background out, to lay
over footage or a page: there use `pace: hold`, a dark panel or `outline` behind the text,
and `weight: bold` on a `chart`, or thin lines and small numbers get lost. `--scale 2` doubles the
picture (4K from 1080p) (a GIF keeps its width);
`--fps 60` smooths it.

Load [references/verbs.md](references/verbs.md) when a verb or flag is not named here, and
[references/elements.md](references/elements.md) when `find` and `describe` are not enough.
[The index](references/_index.md) says when to load each guide.

## Tips

- 4-6 scenes, 15-30 s, one idea each, `title` first, `outro` last; leave `dur` out.
- Show real output (files the build made), no mock-ups.
- `W-TRUST`: the project has plugins, which are code. Ask the user before `reelspec trust`.
- For a real UI, `capture` it with boxes and point callouts, cursor and camera at `box:`
  targets; for a company's look, `brand import` its tokens into a kit.

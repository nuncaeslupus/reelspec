---
name: reelspec
description: Writes, checks and renders promo videos (GIF/MP4) and store listing pictures from a YAML or JSON storyboard. Use when the user wants a README demo GIF, a release video, a YouTube or social clip, or extension, snap or app store screenshots built from a project's real output. Not for editing existing video files.
---

# reelspec

A storyboard (YAML) goes in, a checked video comes out. `reelspec check` finds text that does
not fit, timing and size problems before anything is drawn, and the same board always gives
the same frames.

CANARY: reelspec-loaded-2026-12-22-4c1b9b80716af447

## How it works

- A **board** is a list of scenes, with a look (`theme`) and a target (`preset`).
- A scene is a **template** or ready-made block (fill in its fields; it lays out and times
  itself) or a **canvas**: `elements`, the things seen, and a `timeline` of actions on them.
- Take a template when one says what the scene must say and a canvas for the rest. A board
  mixes both.

## Loop

1. **Outline**: one line per scene, saying what it must show. Agree it with the user, and
   propose a saved style that fits (`reelspec kit list`).
2. **Find the parts** before you open a guide or draw anything, all the scenes in one call:
   `reelspec find "a bar chart with one bar picked out" "point at a button in a screenshot"`.
   Ask in English for what is seen. The best part comes with its fields, an example and its
   guide; another's fields: `reelspec describe element:kpi`. `find people` (or data,
   screens, text, effects) lists a group. Draw only what it does not have.
3. **Write the board** (below).
4. **Check**: `reelspec check demo.yaml --json` (exit 0 ok, 1 errors, 2 usage). Each finding
   says what is wrong at its `pointer`; fix it and repeat until `ok`.
5. **Look**: `reelspec sheet demo.yaml -o sheet.png`, a tile per scene, or with `--every 1` a
   tile a second, when things move. It checks too. Fix all that looks empty, small or crowded
   in one edit, then show the user the tuning menu. These verbs and `render` stop on errors;
   `--force` draws anyway.
6. **Render**: `reelspec render demo.yaml -o demo` for `demo.gif` / `demo.mp4`; the next time
   it draws only what changed. `--draft` is a small, quick one, to judge the motion.

## Pick the guide

After `find`, read the one row that fits the video, then write.

| Load | Guide | The video is made with |
|------|-------|------------------------|
| before a promo, a README demo, a launch or release video | [promo-guide.md](references/promo-guide.md) | templates |
| before slides with numbers, a process or an app window | [story-layouts.md](references/story-layouts.md) | canvas, containers |
| before an explainer, an app walkthrough, a cursor or camera | [canvas.md](references/canvas.md) | one long canvas |
| before a tale, a cartoon, own characters or scenery | [drawings.md](references/drawings.md); who moves: [characters.md](references/characters.md) | canvas, SVG drawings |
| before store listing pictures | [store-pictures.md](references/store-pictures.md) | `reelspec pictures` |
| when more videos will share one style | [styles.md](references/styles.md) | a saved style |

Do not read these ahead, only when `find` was not enough ([the index](references/_index.md)):

- [motion.md](references/motion.md): repeats, staggered starts, bounces, paths, text by word
  or line, a faster or slower reading pace
- [canvas.md](references/canvas.md), its section Masks: a picture inside a word or a shape
- [charts.md](references/charts.md): a pie, a scatter, stacked bars, numbers that change
- [diagrams.md](references/diagrams.md): a diagram that draws itself or moves piece by piece
- [effects.md](references/effects.md): confetti, snow, smoke, a shine, a "Bang!", a countdown
- [colour.md](references/colour.md): blur, tint, black and white, blend modes, gradients
- [maps.md](references/maps.md): a map of the world or a country, places, routes
- [depth.md](references/depth.md): near and far layers, a camera that turns
- [look.md](references/look.md): dials, backgrounds, fonts, `styles:`, a plugin
- [project-inputs.md](references/project-inputs.md): live numbers, screenshots of a real UI,
  brand kits, many outputs or languages
- [verbs.md](references/verbs.md): a verb, flag or preset not named here
- [findings.md](references/findings.md): `grep CODE` in it when a check message is not enough
- [elements.md](references/elements.md): every part side by side, when `find` is not enough

No `reelspec` command: `uv tool install reelspec` (or `pipx install reelspec`), then
`reelspec setup`, which gets ffmpeg and the browser.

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

Scene = `{<template>: {...}, dur?, transition?, id?, pace?, fit?, bg?}`. Asset paths are
relative to the board file. In flow style (`{ ... }`) quote text that holds `,` `:` `#` or `?`.

- Leave `dur` out: it is computed from animation, reading and hold time.
- Text shows word by word at reading pace (`pace: reveal`). `pace: hold`, on a scene or under
  `defaults`, shows it at once: use it for labels, and when the timeline brings text in.
- `defaults.hold` is the seconds held after the last word. Over 2.5 s with nothing moving is
  `W-STATIC-HOLD`.
- Figures from a file: `data: file.csv`, then `{{price}}`, `{{= max(price)}}` wherever
  one shows (project-inputs.md).
- `{{name}}` takes a value from `vars:` or `--var name=value`.

## Templates

`reelspec describe NAME` gives the fields, `reelspec example NAME` a whole board.

- opening and closing: `title`, `outro` (text, install command, URL), `quote`
- code and agents: `terminal`, `split` (code and its result), `chat` (question, answer, result)
- a product on screen: `window` (screenshots in turn), `device` (phone, tablet, laptop),
  `zoom` (one detail), `compare` (before and after), `gallery`, `stack` and `layers` (piles)
- ideas and data: `steps`, `features`, `numbers` (bars), `board` (cards between columns),
  `diagram` (needs `reelspec[drawspec]`)
- store images: `shot`, `promo`
- ready-made blocks: `hook` (an opening line), `name-tag`, `subscribe`; the others with
  `reelspec scenes --kind block`

## Canvas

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

- An element shows from the start unless its first action is an enter one (`fade-in`, `pop-in`).
- Units are px of the preset's narrowest output: 800x450 on `readme-gif`, 1920x1080 on
  `youtube`. There, set `canvas: { size: [800, 450] }` to keep the text sizes above.
- Hand-placed `at: [x, y, w, h]` is for a cursor, artwork and drawn scenes.

## Look

```yaml
theme: { name: clean, tone: light, palette: ocean, background: { type: waves } }
```

- **Brand colours first.** Ask for them (a logo, a site) before choosing a palette; with
  them, `reelspec palette from "#0b5fff,#ff8a00" -o palettes/acme.yaml` and `palette: acme`.
- **Tuning menu.** After the first preview show a short menu from `reelspec tune BOARD`: each
  part, its alternatives and the top dial moves, so the user knows the look can change.
- **"I don't like it"**: offer 3 concrete changes from `reelspec tune BOARD`, compare them
  with `reelspec looks BOARD -o looks.png`, apply the pick, repeat.

Moods to start from: `clean`, `calm`, `bold`, `elegant`, `playful`, `technical`,
`cinematic`; the others with `reelspec options theme`.

## Output

`preset:` sets size, rate and limits: `readme-gif` (default), `readme-mp4`, `youtube`,
`youtube-shorts`, `instagram-reels`, `tiktok`, `x`, `linkedin`, `product-hunt`; all of them
with `reelspec scenes --kind preset`. `--scale 2` doubles the picture, `--fps 60` smooths it.

`--format mov,webm` leaves the background out, to lay over footage: there use `pace: hold`, a
dark panel or `outline` behind the text and `weight: bold` on a `chart`, or thin lines get lost.

## Tips

- 4-6 scenes, 15-30 s, one idea each, `title` first, `outro` last.
- Show real output (files the build made), no mock-ups.
- `W-TRUST`: the project has plugins, which are code. Ask the user before `reelspec trust`.

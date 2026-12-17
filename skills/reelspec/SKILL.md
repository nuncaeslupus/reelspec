---
name: reelspec
description: Writes, checks and renders promo videos (GIF/MP4) from a YAML or JSON storyboard of scenes. Use when the user wants a README demo GIF, a release video or a social clip built from a project's real output. Not for editing existing video files.
---

# reelspec

A storyboard is a list of scenes; `reelspec` checks it (text fit, timing, budgets) and
renders it. Every frame is a pure function of time, so the same board gives the same video.

## Loop

1. `reelspec example > demo.yaml` (or `reelspec example <template>` for one scene).
2. Edit: one template per scene. `reelspec describe <template>` lists its fields, nested ones
   too as dotted paths (`data.cards[].stages[]`: `[]` is each list item); run it before
   writing nested data such as `board` cards or `terminal` lines.
3. `reelspec check demo.yaml --json`: exit 0 ok, 1 errors, 2 usage. Fix each finding at its
   `pointer` (JSON Pointer into the board) using its `code` (table below). Repeat until `ok`.
4. `reelspec sheet demo.yaml -o sheet.png`: one tile per scene; look at it before rendering.
5. `reelspec render demo.yaml -o demo`: writes `demo.gif` / `demo.mp4` (the preset's formats).

`still`, `sheet` and `render` run `check` first and stop on errors (`--force` draws anyway).

## Verbs

| Verb | Does |
|------|------|
| `reelspec scenes` | template names, one docs line each |
| `reelspec describe <template> [--json]` | fields, types, defaults |
| `reelspec schema` | the storyboard JSON Schema |
| `reelspec example [template]` | a full example board, or one for a template |
| `reelspec check <board> [--json]` | findings; exit 0 / 1 / 2 |
| `reelspec still <board> --t <s> -o f.png` | PNG of the frame at time t |
| `reelspec sheet <board> -o f.png` | contact sheet, one tile per scene |
| `reelspec render <board> [-o base] [--format gif,mp4]` | `<base>.gif` / `<base>.mp4` |

Common flags: `--var k=v` (fills `{{k}}`, repeatable), `--preset <name>`, `--json`.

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

Scene = `{<template>: {...}, dur?, transition?, id?}`. Omit `dur`: it is computed from
reading time plus animation time. `transition`: `cut|fade|slide|zoom|wipe`. Asset paths are
relative to the board file.

## Templates (`reelspec scenes`)

| Template | Shows | Required |
|----------|-------|----------|
| `title` | big heading, optional subtitle | `text` |
| `outro` | closing card: text, install command, URL | `text` |
| `chat` | a question to an assistant, its answer, the result | `user`, `agent` |
| `split` | code typed on the left, its result on the right | `code`, `result` |
| `terminal` | a short shell session in large type | `lines` |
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

`steps`, `features`, `device` and `quote` are canvas presets: they expand to a canvas
scene before rendering, and findings still point at their own fields.

## Findings

| Code | Fix |
|------|-----|
| `E-SCHEMA` | Unknown or missing field, or wrong type: match `reelspec describe`. |
| `E-VERSION` | Set `version: 1`. |
| `E-ASSET` | File not found: fix the path (relative to the board) or create the file. |
| `E-VAR` | `{{name}}` unresolved: pass `--var name=value` or remove it. |
| `E-TARGET` | Reference to nothing (column, scene id, zoom `focus` outside 0..1): use a real one. |
| `E-OVERFLOW` | Text does not fit: shorten it, split the scene, or widen the box (`w`, `codeW`). |
| `E-FONT-MIN` | Text too small at output width: raise `fontSize` or shorten lines. |
| `E-SAFE-AREA` | Text under platform UI: move or shorten it (vertical presets keep big margins). |
| `E-LENGTH` | Board longer than the preset allows: drop scenes or shorten `dur`. |
| `E-SIZE-BUDGET` | Estimated file too big: fewer/shorter scenes, smaller images, another preset. |
| `E-RUNTIME` | The page threw: check field values; the message holds the stack. |
| `W-READING-TIME` | `dur` shorter than reading + animation time: omit `dur` or raise it. |

## Presets

Names and limits (size, fps, `max_seconds`, `budget_bytes`, `safe_area`, outputs, source)
are in `src/reelspec/presets.yaml`. Default `readme-gif` (1280x720, 30 s, 5 MB).
`readme-gif`, `readme-mp4`, `github-social`, `youtube`, `youtube-shorts`, `instagram-reels`,
`tiktok`, `x`, `linkedin`, `instagram-square`, `instagram-portrait`, `product-hunt`,
`chrome-screenshot`, `chrome-promo-small`, `chrome-promo-marquee`, `firefox-amo`,
`app-store-preview`, `google-play-feature`, `google-play-video`, `blog-wide`, `blog-1360`,
`blog-square`. Stills-only presets (no `max_seconds`) use `still`, not `render`.

## Tips

- 4-6 scenes, 15-30 s. Open with `title`, close with `outro`.
- One idea per scene; short lines. Leave `dur` out unless a scene must linger.
- Show real output (files the build wrote), not mock-ups; use `--var` for live numbers.
- Check the sheet before `render`: rendering is the slow step.

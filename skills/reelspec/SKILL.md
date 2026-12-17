---
name: reelspec
description: Writes, checks and renders promo videos (GIF/MP4) from a YAML or JSON storyboard of scenes. Use when the user wants a README demo GIF, a release video or a social clip built from a project's real output. Not for editing existing video files.
---

# reelspec

A storyboard is a list of scenes; `reelspec` checks it (text fit, timing, budgets) and
renders it. Every frame is a pure function of time, so the same board gives the same video.

## Loop

1. `reelspec example > demo.yaml` (or `reelspec example <template>` for one scene;
   `reelspec example walkthrough` for a product walkthrough on a canvas).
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
| `reelspec scenes [--kind template\|element\|action\|skin\|theme\|resolver]` | names of a kind (default `template`), one docs line each |
| `reelspec describe <name> [--json]` | any registered name: fields, types, defaults, accepted actions |
| `reelspec schema` | the storyboard JSON Schema |
| `reelspec example [template\|walkthrough]` | a full example board, or one for a template |
| `reelspec check <board> [--json] [--info]` | findings; exit 0 / 1 / 2; `--info` adds `info` findings |
| `reelspec still <board> --t <s> -o f.png` | PNG of the frame at time t |
| `reelspec sheet <board> -o f.png` | contact sheet, one tile per scene |
| `reelspec styles <board> -o f.png` | the board in every built-in theme, a tile each; `style: auto` + `--seed N` picks a look (`check --info` prints it as `I-STYLE`) |
| `reelspec render <board> [-o base] [--format gif,mp4]` | `<base>.gif` / `<base>.mp4` |
| `reelspec batch <board> --rows data.csv -o "out/{{row.slug}}" [--format gif,mp4] [--locale X|all] [--json]` | one render per row (CSV, JSON, JSONL, YAML); columns are vars; with `--locale all` each row renders per locale, `{{locale}}` in `-o` naming each (else `.<locale>` is added); `--json` prints one line per row; exit 1 if any row failed |
| `reelspec build <glob…> [--manifest .reelspec/manifest.json] [--format gif,mp4] [--json]` | renders only boards whose input hash (board, i18n, assets, resolved vars, preset, locale, version) changed; the GitHub Action (`docs/action.md`) runs it |

Common flags: `--var k=v` (fills `{{k}}`, repeatable), `--preset <name>`, `--json`,
`--offline` (Google Fonts and network resolver results from the cache only), `--update-fonts` (download `google:` fonts
again and re-pin `reelspec.fonts.lock`, e.g. after a sha256 mismatch).

Vars: the `vars` header holds plain values or `{value, from, type, format, fallback}`;
`type` is `text`, `number` (`format`: `compact` 1.2k, `grouped` 1,234, `percent` of 1,
`fixed:N`), `image`, `colour` or `list` (fills a field whose whole value is `"{{name}}"`).
Highest first: `--var`, `--vars FILE` (YAML/JSON), env `REELSPEC_VAR_<NAME>`, the header
`value`, then `from`, then `fallback`. `{{t.key}}` and `{{row.col}}` are reserved.
`--vars` YAML values are parsed as YAML: quote versions (`v: "2.10"`), or 2.10 reads as 2.1.
Resolvers for `from`: `count:` (`count:assets/*.png`, files matching a glob), `json:`
(`json:reports/tests.json#/summary/passed`), `env:` (`env:REELSPEC_NAME`; only `REELSPEC_*` variables, so tokens and other secrets
never reach a frame). Paths are relative to the
board and may not leave its directory. Network resolvers (argument `owner/repo` or a package):
`gh:stars`, `gh:release`, `gh:contributors`, `gh:views` (needs `GITHUB_TOKEN`), `npm:version`,
`npm:downloads` (last week), `pypi:version`; each reaches only its own host over HTTPS, and
the token is read from `GITHUB_TOKEN` only and never cached or shown. Network results are cached in `.reelspec/cache.json`
beside the board for `defaults.var_ttl` seconds (default 3600).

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
reading time plus animation time. `transition`: `cut|fade|slide|zoom|wipe|push|iris|blinds|flip|zoom-blur|pixelate`. Asset paths are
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

## Canvas (`canvas:` scene key)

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
- `ease`: `linear`, `in`, `out`, `in-out`, `soft`, `spring`. Without `ease`/`dur` an action
  takes the theme's `motion` defaults.
- Targets: an element id, `camera`, a field pointer (`/title/text`), `[x, y]` or `[x, y, w, h]`.
- `set` changes the target's own fields from its start: write them beside `action`
  (`{ at: 2, target: tool, action: set, status: done, result: patched 1 file }`) or under
  `props:` (needed only for a field named like an entry key: `at`, `dur`, `ease`).
- `overlays:` is a **scene key**, a sibling of `canvas:`/the template key (like `dur`), never
  inside `canvas:`: annotation elements plus an optional `timeline`, above the scene; a
  `cursor` overlay can point at a template's fields. On a canvas scene a `footnote` may
  instead be one more entry of `elements`.
- Elements placed `in` a frame get the frame's surface colours (light or dark skin), so
  their text contrasts with it whatever the theme.
- `defaults: { loop: true }` ends the video on its first frame (or holds a final
  `title`/`outro`). `defaults: { skin: <name> }` sets frames' skin.

Elements (`reelspec describe <name>` for props and accepted actions):

| Group | Elements |
|-------|----------|
| Basics | `text`, `image`, `svg`, `html`, `shape`, `icon`, `logo`, `kbd` |
| Frames | `frame-window`, `frame-browser`, `frame-device`, `frame-terminal` |
| UI kit | `composer`, `bubble`, `button`, `card`, `list`, `modal`, `popup`, `consent`, `toast`, `checklist`, `connector-row`, `tooltip` |
| AI | `prompt-box`, `agent-message`, `thinking`, `tool-call`, `diff`, `file-tree` |
| Annotations | `arrow`, `callout`, `balloon`, `highlight`, `badge`, `footnote`, `cursor` |
| Data | `counter`, `bar` |
| Extras | `qr` (QR code of `text`), `extension-popup` (browser skin, holds elements `in` it), `sparkle`, `model-badge`, `sticker` |

Actions:

| Group | Actions |
|-------|---------|
| Enter/exit | `fade-in`, `fade-out`, `slide-in`, `slide-out`, `pop-in`, `pop-out`, `scale-in`, `scale-out`, `blur-in`, `blur-out`, `genie-in`, `genie-out` (`to`: where it minimises), `typewriter`, `draw` |
| Emphasis | `pulse`, `wiggle`, `glow`, `spotlight` |
| In place | `set`, `insert`, `remove`, `tick`, `show-tooltip`, `stream`, `send` |
| Data | `count`, `grow` |
| Extras | `burst` (sparkle), `stick` (sticker) |
| Cursor | `move`, `hover`, `click`, `tap`, `swipe`, `type`, `scroll` |
| Camera (`target: camera`) | `zoom-to`, `pan`, `follow`, `shake` |

Skins (`skin:` on a frame): OS windows `macos-light`, `macos-dark`, `windows-light`,
`windows-dark`, `gnome-light`, `gnome-dark`, `kde-light`, `kde-dark`, `ios-light`,
`ios-dark`, `android-light`, `android-dark`; browsers `chrome`, `firefox`, `safari`,
`edge`; devices `iphone`, `android-phone`, `ipad`, `android-tablet`, `laptop`; terminals
`terminal-light`, `terminal-dark`.

Themes: `theme:` is an inline object, a built-in name (`default`, `calm`, `neon`, `paper`,
`brutalist`, `retro-terminal`, `glass`, `playful`, `corporate`, `mono`, `sunset`,
`blueprint`) or a theme file; any may carry `extends`. `motion: {profile, ease, enter, exit,
scale_in, cursor_speed}` sets action defaults; `profile` (`soft|snappy|bouncy|typewriter|minimal`)
sets every template's entrance easing and speed. A theme's `transition`, `background` (a
`bg` object, still by default) and `surface` (`soft|flat|hard|glass|glow|outline|pop`: how
panels are drawn) fill `defaults.transition` and `defaults.bg` unless the board sets them. Fonts (`theme.fonts.heading|body|ui|code`): a local file, `google:Inter:400,600`
(downloaded once, pinned in `reelspec.fonts.lock` beside the board: commit it),
`system:Helvetica Neue`, or a bare family (not embedded: `W-FONT-UNEMBEDDED`).

## Findings

| Code | Fix |
|------|-----|
| `E-SCHEMA` | Unknown or missing field, or wrong type: match `reelspec describe`. |
| `E-VERSION` | Set `version: 1`. |
| `E-ASSET` | File not found: fix the path (relative to the board) or create the file. |
| `E-VAR` | `{{name}}` unresolved: pass `--var name=value` or remove it. |
| `E-VAR-TYPE` | A var's value doesn't fit its `type` or `format`, or a list var sits inside longer text. |
| `E-VAR-RESOLVE` | A var's `from` source failed and it has no `fallback`: add one or fix the source. |
| `E-TARGET` | Reference to nothing (column, scene id, zoom `focus` outside 0..1): use a real one. |
| `E-OVERFLOW` | Text does not fit: shorten it, split the scene, or widen the box (`w`, `codeW`). On a canvas `at`: the element runs past the design space; move or shrink it. |
| `E-FONT-MIN` | Text too small at output width: raise `fontSize`/`size` or shorten lines; on a canvas, drop a `size` larger than the default. |
| `E-SAFE-AREA` | Text under platform UI: move or shorten it (vertical presets keep big margins). |
| `E-LENGTH` | Board longer than the preset allows: drop scenes or shorten `dur`. |
| `E-SIZE-BUDGET` | Estimated file too big: fewer/shorter scenes, smaller images, another preset. |
| `E-BATCH-NAME` | `batch -o` must use a row column (`{{row.col}}`) that every row has, with no `/` or `..` in its value. |
| `E-BATCH-DUP` | Two batch rows give the same output name: make the `-o` columns unique. |
| `E-RUNTIME` | The page threw: check field values; the message holds the stack. |
| `W-READING-TIME` | `dur` shorter than reading + animation time: omit `dur` or raise it. |
| `W-STATIC-HOLD` | over 2.5 s with nothing moving or revealed (`defaults.pace: reveal`): omit `dur` or shorten it. |
| `E-ELEMENT` | Unknown element `type`: pick one from `reelspec scenes --kind element`. |
| `E-DUP-ID` | Two elements of a scene share an `id`: rename one. |
| `E-ACTION` | Unknown action, or one the target's element does not accept: see `reelspec describe <element>`. |
| `E-TIMELINE` | An entry ends after the scene's `dur`, or two entries drive one property at once: move one. |
| `E-SKIN` | Unknown skin: pick one from `reelspec scenes --kind skin`. |
| `E-QR-OVERFLOW` | A `qr` element's `text` is too long for any QR code: shorten it or lower `error`. |
| `E-THEME` | Unknown theme name or `extends`, or a theme file that does not load. |
| `E-FONT` | A `google:`/`system:` font not found (or not cached with `--offline`): fix the name or go online once. |
| `W-FONT-UNEMBEDDED` | (`info`, shown with `--info`) a bare family: use `google:`, `system:` or a file. |
| `W-MOTION-FAST` | Cursor or camera too fast, or a cursor move under 0.25 s: raise `dur`. |
| `W-MOTION-CUTS` | More than one cut a second: merge scenes or use `fade`. |
| `W-CONTRAST` | Text below 4.5:1 (3:1 at 24 px and up) on its background: change colours. |
| `I-SHRUNK` | (`info`) `fit: shrink` (in `defaults` or on a scene) made text smaller to fit; it never goes below the preset's minimum, past that it is `E-OVERFLOW`. |
| `W-GLYPH-MISSING` | No font draws some characters in this locale (RTL locales get `dir="rtl"`; CJK, Arabic, Hebrew and emoji text gets a pinned Noto font): add a font that has them or drop them. |

## Presets

Names and limits (size, fps, `max_seconds`, `budget_bytes`, `safe_area`, outputs, source)
are in `src/reelspec/presets.yaml`. Default `readme-gif` (1280x720 frame, an 800 px wide GIF,
30 s, 5 MB; canvas design space 800x450).
`readme-gif`, `readme-mp4`, `github-social`, `youtube`, `youtube-shorts`, `instagram-reels`,
`tiktok`, `x`, `linkedin`, `instagram-square`, `instagram-portrait`, `product-hunt`,
`chrome-screenshot`, `chrome-promo-small`, `chrome-promo-marquee`, `firefox-amo`,
`app-store-preview`, `google-play-feature`, `google-play-video`, `blog-wide`, `blog-1360`,
`blog-square`, `blog-walkthrough` (1080x608). Stills-only presets (no `max_seconds`) use `still`, not `render`.

## Tips

- 4-6 scenes, 15-30 s. Open with `title`, close with `outro`. A walkthrough is one
  `canvas` scene of 15-20 s with `defaults.loop: true` and a `footnote` saying it is simulated.
- One idea per scene; short lines. Leave `dur` out unless a scene must linger.
- Show real output (files the build wrote), not mock-ups; use `--var` for live numbers.
- Check the sheet before `render`: rendering is the slow step.

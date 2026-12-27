# Drawn stories: own characters, scenery and props

Load before a tale, a cartoon, a joke or any scene whose things reelspec has no part for.
reelspec moves the drawings; the drawings are SVG files written for the video, in the style
that suits it.

## Contents

- Drawn already
- Plan
- Drawings
- A scene that works
- Movements
- Before the render

## Drawn already

People are `characters.md`; a style's own blocks and SVG files come first when it has them.

- `vehicle`: `reelspec find vehicle` lists 29 kinds, from a bus to a paper plane (example:
  `examples/explainers/traffic.yaml`). It stands on the lower edge of its box: `at: { above: road, size: real }`,
  in proportion with people and animals.
  Move it with `animate` or `along`: its wheels turn as far as it goes. When the road moves and it
  stays, give it `speed` px/s. `flip: true` goes to the left; `sway` 0 to 1 rocks it.
- Any of its `colors` changes (`body`, `trim`, `glass`, `dark`, `tyre`, `hub`, `lamp`, `tail`), and
  `filter` gives it `volume`, a `shadow`, a `border` or a `texture` (`colour.md`).
- `animal`: `reelspec find animal` lists 32 kinds (example: `examples/explainers/farm.yaml`). Its
  feet step as far as `animate` or `along` takes it, or at `speed`; `gait` walk, run or hop; `fly`
  for a bird; animate `head` (degrees down) to eat or drink. For one that is not there, take the
  nearest and change it: `size_of: { legs: 1.5, neck: 0.6 }`, `ears`, `horns`, `tail`, `mane`,
  `coat`, `colors`.
- `solid`: `{ type: solid, kind: box, dims: [3, 2, 2], turn: 30 }`; also `sphere`, `cylinder`, `cone`,
  `prism`, `pyramid`. `animate` `to: { turn, tilt, dims }` turns it or lets it grow; `edges: all`
  dashes the hidden ones; `stands: true` puts it on the lower edge of its box, with its shadow. `room`: floor, walls, `window`, `door`; stand things on its floor, bigger
  as they come nearer (example: `examples/explainers/solids.yaml`).
- `weather`: `{ type: weather, kind: rain }`, 9 kinds that move by themselves; on a map, `maps.md`.
- Who rides: `rider: girl` (a figure's name or its settings) on a `bicycle`, `motorbike`, `scooter` or
  `skateboard`: hands on the bars, feet turning the pedals. On anything else, a block with the two.

## Plan

1. Split the text into beats, one short line each. A beat is what is said and what is seen to
   happen; aim for 2 to 4 s.
2. Keep beats in one place in one long `canvas` scene. A new place is a new scene; repeat its
   scenery elements there, since scenes share nothing.
3. List the drawings: one for the scenery, one per prop, one per character. One that walks,
   talks, waves or changes its face is a single SVG with named parts (`characters.md`): its
   moves come ready made, smoother than swapping pictures. One picture per *pose* is for what
   has no such parts (a snail, a car) or a look that changes altogether.
4. For more than one scene write one small script that prints the drawings and the board as
   JSON: a function per character, and variables for the scenery that scenes repeat. Write all
   of it in one go, then look and correct. Charts, maps and labels stay reelspec's own parts (`find`).
5. When the video shows figures from a file, write the board itself as YAML with `data:` and
   `{{= max(price)}}` in its texts, and let the script make the drawings only. A script that
   writes the figures into the texts has to be edited by hand each time they change.

## Drawings

- One file each beside the board (`src: assets/fox-calm.svg`); short ones go inline
  (`src: { html: '<svg ...>' }`). Give every file a `viewBox` and an `at` box of the same
  proportions.
- Where a character does need pictures per pose, draw all of them on the same `viewBox`, body in
  the same place, so a swap does not jump.
- Choose one line colour, one line width and five or six flat colours for everything, and
  repeat them in the theme's palette.
- What moves alone is a file alone: pupils over the eyes, a hat, a door. A character facing
  the other way is another file, its content inside `<g transform="translate(W 0) scale(-1 1)">`.
- Leave the sky to the theme's background colour and keep the sun, clouds and roofs away from
  the line of text.

## A scene that works

It shows the mechanics; choose the story's own colours, shapes and layout.

```yaml
version: 1
title: The chick and the bush
preset: youtube
theme: { name: playful, palette: { bg: "#BFE6EE", ink: "#2B2333", accent: "#B5301F" }, background: { type: solid } }
defaults: { transition: cut, pace: hold }
scenes:
  - dur: 6
    canvas:
      size: [1920, 1080]
      elements:                 # drawn in this order: the bush hides what is behind it
        - { id: land, type: svg, at: [0, 0, 1920, 1080], src: { html: '<svg viewBox="0 0 1920 1080"><circle cx="1700" cy="180" r="90" fill="#FFC94D"/><path d="M0 800Q960 700 1920 800V1080H0Z" fill="#7FB069"/></svg>' } }
        - { id: line, type: text, text: "One day a chick went for a walk.", at: [110, 90, 1500, 120], size: 84, weight: 800, font: heading }
        - { id: walk, type: svg, at: [200, 620, 260, 260], src: { html: '<svg viewBox="0 0 100 100"><path d="M40 82v14M58 82v14" stroke="#E07B2E" stroke-width="5"/><circle cx="50" cy="50" r="36" fill="#FFD84D" stroke="#2B2333" stroke-width="4"/><circle cx="64" cy="42" r="4" fill="#2B2333"/><path d="M84 46l14 5-14 6z" fill="#E07B2E"/></svg>' } }
        - { id: gulp, type: svg, at: [1100, 620, 260, 260], src: { html: '<svg viewBox="0 0 100 100"><path d="M40 82v14M58 82v14" stroke="#E07B2E" stroke-width="5"/><circle cx="50" cy="50" r="36" fill="#FFD84D" stroke="#2B2333" stroke-width="4"/><circle cx="62" cy="40" r="10" fill="#fff" stroke="#2B2333" stroke-width="3"/><circle cx="64" cy="40" r="4" fill="#2B2333"/><ellipse cx="86" cy="54" rx="6" ry="9" fill="#E07B2E"/></svg>' } }
        - { id: bush, type: svg, at: [1300, 720, 480, 260], src: { html: '<svg viewBox="0 0 240 130"><path d="M10 126C-12 80 40 50 70 62C80 8 160 8 172 58C214 44 252 90 228 126Z" fill="#4F8F4B" stroke="#2B2333" stroke-width="4"/></svg>' } }
        - { id: leaf, type: svg, at: [-120, 500, 70, 50], src: { html: '<svg viewBox="0 0 70 50"><path d="M4 25C20 0 50 4 66 25C50 46 20 50 4 25Z" fill="#4F8F4B"/></svg>' } }
      timeline:
        - { at: 0.2, target: line, action: pop-in, unit: word, dur: 1 }
        - { at: 0.6, target: walk, action: along, dur: 2.4, ease: linear, path: { x: t, y: "0.4*abs(sin(t*pi))", t: [0, 6], unit: 150 } }
        - { at: 3, target: walk, action: fade-out, dur: 0.04 }
        - { at: 3, target: gulp, action: fade-in, dur: 0.04 }
        - { at: 3.2, target: bush, action: wiggle, dur: 0.4, repeat: 2 }
        - { at: 3.4, target: leaf, action: along, dur: 1.8, rotate: auto, path: [[-80, 520], [700, 430], [1400, 560], [2020, 420]] }
        - { at: 4.2, target: gulp, action: animate, to: { at: [1400, 710] }, dur: 0.7 }
```

## Movements

| To show | Write |
|---------|-------|
| a change of pose | both drawings in the same place; at the same second `fade-out` one and `fade-in` the other, `dur: 0.04` |
| walking in hops | `along` with `path: { x: t, y: "0.4*abs(sin(t*pi))", t: [0, 6], unit: 150 }`: 6 hops of 150 px; for a jump on the spot `x: 0`, `t: [0, 1]` |
| gliding, falling, crouching | `animate` `to: { at: [x, y] }`; `ease: ease-in` to fall, `{ bounce: 0.3 }` to land |
| hiding behind something | list the bush after the character, then move the character down |
| flying off | `along` through points that leave the frame, plus `animate` `to: { rotate: 700, scale: 0.5 }` for the same seconds |
| coming in from outside | `along` a list of points that starts outside the frame: until then the element waits there, unseen. Its own `at` may be outside too |
| looking at something | `animate` the pupils' drawing 6 to 10 px |
| effort, fear, a laugh | `wiggle` with `repeat`; `boil` for a hand-drawn tremble |
| a hit | a fast `animate` to the target, then in the same second `shake` on `camera` and `pop-in` of a splash drawing with `ease: { elastic: 0.5 }`; make the scenery larger than the frame (`at: [-40, -22, 2000, 1125], depth: 0`), or the shake shows its edge |
| trees in the wind | `animate` `to: { rotate: 12 }`, `origin: bottom`, and back with `ease: elastic` |
| speech | a `balloon` with a `target` point just above the head (its tail ends there), or a `text` that pops in |
| things growing out of the ground | `pop-in`, `origin: bottom` |

In a formula path, x and y count from the element's own place, y upwards, times `unit` px; in a
list of points they are places on the canvas. `along` puts the element's **centre** there; `at`, in `animate` too, is its **top-left**
corner. Two entries may run at once on one element when they drive different things (`along`
and `rotate`), never the same one (`E-TIMELINE`).

## Before the render

`check` measures text, not drawings: it cannot tell that feet show under a bush or that a
character covers a word. Look for those, without a draft render:

1. `reelspec sheet tale.yaml --every 1 -o sheet.png`: the whole story in one picture, in a few
   seconds. It runs `check` too. For a quick movement, `--t 3,3.1,3.2,3.3`.
2. Correct all that is wrong in one edit, and look again only at the moments changed (`--t`).
3. `reelspec render tale.yaml -o tale`. A later render draws only the frames that changed.

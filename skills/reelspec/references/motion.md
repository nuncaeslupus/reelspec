# Motion

How to time the entries of a canvas `timeline`, and which tool draws which kind of movement.

## Contents

- Repeats, staggered starts, several targets
- Eases
- Line width
- Text settings
- Appearing in a direction, growing from a side
- Text by word or line
- Free shapes, and one turning into another
- Charts
- Which tool for which movement

## Repeats, staggered starts, several targets

Every action takes these beside `at`, `target`, `action`, `dur` and `ease`:

```yaml
- { at: 0.5, target: [one, two, three], action: pop-in, stagger: 0.2, ease: { elastic: 0.6 } }
- { at: 2, target: arrow, action: pulse, repeat: 3 }
- { at: 2, target: dot, action: along, path: wire, repeat: loop }
```

- `target: [a, b, c]` acts on each; each starts `stagger` seconds after the one before (the
  theme's `motion.stagger`, else all at once). `camera` takes an entry of its own.
- `repeat: 3` plays it three times, `dur` seconds each. `repeat: loop` goes on to the scene's
  end; a `"+s"` after it counts from the end of its first pass. Nothing later may drive what
  the loop drives (`E-TIMELINE`): `fade-out` can follow a looped `pulse`, `pop-out` cannot.
- Each pass starts over from where the entry began: `animate` jumps back, so repeat what
  returns to its start (`pulse`, `wiggle`, `glow`, `wave`, a closed `along`), or an entrance.
- No `repeat` on `set`, `insert`, `remove`, `tick`, `send` (they change something once),
  `marquee`, `boil` and `follow` (they already run to the scene's end). `E-ACTION` says so.
- On a `set` with a list, `stagger` is the wait, never a field of the targets.

## Eases

- Names: `linear`, `in`, `out`, `in-out`, `soft`, `spring`, `bounce`, `elastic`, CSS's `ease`,
  `ease-in`, `ease-out`, `ease-in-out`; also `[0.2, 0, 0, 1]` (a cubic-bezier) and `steps(4)`.
- `bounce` lands and rebounds, never passing the end: things that fall or drop in. `elastic`
  and `spring` pass the end and swing back: `elastic` several times, `spring` once or twice.
- Strength, above 0 and up to 1: `{ bounce: 0.4 }` rebounds to 0.4 of the way, `{ elastic: 0.6 }`
  and `{ spring: 0.3 }` pass the end by about that share. The plain names are 0.25, 0.4 and 0.1.
- Elements that move by themselves take `ease` too, beside `start` and `dur`: `chart`, `kpi`,
  `growth`, `timeline`, `quote`, `team`, `logo-wall`, `feature-grid`, `before-after`, `cta`,
  `diagram`, and `flow` with `reveal: grow`.
- Give a swinging or bouncing move 0.8 to 1.5 s; one or two of them in a scene are enough.

## Line width

- `width` px on `callout` (its joint line, 3), `icon` (its strokes), `balloon` (an outline in
  `stroke`, none by default), `arrow` and `highlight`; `stroke-width` on `shape` and `connector`.
- `animate` `to: { width: 12 }` thickens or thins the line of any of them, and of an `svg`'s
  shapes, from its own width. On a `shape`, `set` `stroke-width` changes it at once. An element with no line, such as a
  text or a shape without `stroke`, is refused (`E-ACTION`).

## Text settings

```yaml
- { id: t, type: text, text: Free for everyone, size: 90, spacing: 4, leading: 1.1,
    outline: { width: 6, color: bg }, shadow: { x: 0, y: 6, blur: 14 },
    words: { Free: { color: accent, weight: 900 } } }
```

- `spacing` is px between letters (negative brings them closer), `leading` the height of a line
  in the text's size (1.25), `outline` `width` px outside the letters, `shadow` true or its
  `x`, `y`, `blur` and `color`. `set` changes any of them at once.
- `words` gives a colour or weight to whole words or phrases, written as in the text. A key
  that the text (or a later `set` or `flip` of it) does not hold is `E-TARGET`. A key may be a placeholder (`"{{t.word}}": …`), so each
  language names its own word.
- `check` measures the text with these settings, each word's contrast apart. A text with an
  outline is compared with its outline, so use one when the text goes over a video or picture.

## Appearing in a direction, growing from a side

```yaml
- { at: 0.5, target: box, action: wipe-in, angle: 90, soft: 1, dur: 1.2 }
- { at: 1, target: [b1, b2, b3], action: scale-in, axis: y, origin: bottom, from: 0, fade: false }
```

- `wipe-in` / `wipe-out` work on any element: `from` a side or `radial`, or `angle` in degrees
  for the way the edge travels (0 to the right, 90 down, 45 to the bottom right corner), never
  both. `soft` 0 is a sharp edge; 1 goes from transparent to solid over the whole element.
- The edge crosses the element's box, not its ink. Before a soft wipe on a short text, make its
  box fit the text, or the wipe looks like a plain fade.
- `scale-in` / `scale-out` with `origin` hold a side or corner (`bottom`, `top-left`) still;
  `axis` x or y grows that way alone, `from: 0` starts from nothing and `fade: false` keeps it
  solid. `pop-in` / `pop-out` take `origin` too: a popup that grows out of its button.
- `axis` squeezes what is inside. When text or round corners have to keep their form, use a
  wipe, or `grow` with `to: [w, h]`, which changes the box itself.

## Text by word or line

- On a `text`, every `…-in` and `…-out` takes `unit: word`, `line` or `letter`: the units go
  one after another, from the first, and all of them fit in `dur`. Give 0.15 to 0.25 s a word.
- Each unit moves as the whole text would, about its own box: `pop-in` with `origin: bottom`
  grows each word from its foot (the text is always hidden before an entrance and after an
  exit, with `fade: false` too), `wipe-in` with `soft: 0.5` uncovers line after line.
- `scatter`, `explode`, `scramble` and `drop` go by letter; `unit: word` moves whole words.
  `dust` and `genie` take the text as one.
- One such action at a time on a text: a second one, or a `wave` or `glitch` over it, is
  `E-TIMELINE`.
- Words shown at the pace of reading are `defaults.reveal`; use `unit` for a title or a
  phrase that must land at a set time.

```yaml
- { at: 0.3, target: title, action: slide-in, unit: word, by: 40, dur: 1 }
- { at: 4, target: title, action: fade-out, unit: line, dur: 0.6 }
```

## Free shapes, and one turning into another

- A `shape` takes `kind: polygon` (`sides: 6`), `star` (`points: 5`, `inner: 0.5`) or `path`
  (`path:` SVG path data in any units). Each keeps its proportions, as large as fits `at`.
- `line` goes `from: [0, 0.5]` `to: [1, 0.5]`, in parts of its box. `arc` goes from an angle
  to another, clockwise from the right (`from: 180, to: 360`), round the box. Both are lines
  of 6 px in the accent (`stroke`, `width`); an `arc` with a `fill` is a slice.
- `draw` draws any of them; `hand: true` draws a line, polygon or star by hand.
- `morph` with `outline: true` moves one outline into another: star, heart, circle, line, or
  the box of a card, whose contents fade. Without it, `morph` goes from box to box. Give both
  places close to each other and about one size, so the eye follows the form.

```yaml
- { id: star, type: shape, kind: star, at: [200, 200, 300, 300] }
- { id: heart, type: shape, kind: path, path: "M50 90C-30 35 15-5 50 28C85-5 130 35 50 90Z", at: [600, 200, 300, 300] }
# in the timeline
- { at: 1, target: star, action: morph, to: heart, outline: true, dur: 1 }
```

## Charts

```yaml
- { id: c, type: chart, kind: donut, at: [60, 90, 680, 320], data: [48, 27, 25], labels: [Search, Friends, Other], values: percent, reveal: sweep }
- { id: s, type: chart, stack: true, legend: true, values: true, prefix: $, format: en-US, labels: [Q1, Q2], data: { series: [{ name: Books, data: [1200, 1800] }, { name: Games, data: [900, 1500] }] } }
# timeline
- { at: 3, target: c, action: animate, to: { data: [20, 45, 35] }, dur: 1 }
```

- `kind`: `column` (default), `bar`, `line`, `area`, `pie`, `donut` (`hole`: 0 to 1, default
  0.6), `scatter` (`data` of `[x, y]`, or `[x, y, size]` for bubbles; `labels` name the points).
- `values: true` writes each number, which counts with its bar; `percent` on a pie or donut.
  `prefix`, `suffix` and `format` (a locale: `en-US` 9,000, `de-DE` 9.000) reach the axis too.
- `stack: true` puts the series of a `column` or `bar` on each other; `legend: true` writes the
  series' names. `colors: [accent, "#ffb454"]` colours the shares of a pie.
- `reveal: sweep` opens a pie like a fan, `rise` grows its shares one after another
  (`stagger`); `highlight` (an index, a label, `min` or `max`) pulls one out and dims the rest.
- `animate` `to: {data}` takes the chart to other numbers: as many as it has, `series` matched
  by name. The axis holds every state, so it stays still.
- In a container, `size: fill` takes the cell (at least 240 x 200 px).

## Which tool for which movement

- boxes and arrows: `flow` (laid out automatically, `reveal: grow`), or `connector` + `draw`
- things travelling: `along` a connector, `pipe.e1` edge, `svg` path or orbit; a list
  `target` with `stagger` and `repeat: loop` for a stream of dots
- numbers: `chart` with `reveal: sweep|rise`, `animate` on `c.ref` or `to: {data}`; `count` on `counter`
- shapes changing: `animate` (`to`, `ease`), `grow` (`axis`, `origin`), `set`,
  `wipe-in` (`angle`, `soft`); `fill: none`, `dash`, `fill: shimmer` (a loading bar)
- people and voice: `person` + `pose`, `talking`; `waveform`, `ripple`;
  `frame-device` `screen: call`; a popup turning into a dialog: `morph`;
  a star turning into a heart: `morph` with `outline: true`
- many items as one: `group` (`marquee` for a looping strip, `clip: true`)
- an agent run: `run` (`stops` with `outcome: allow|ask|block|pass|fail`, `detour`,
  `reroute`, ghosted `ends`); it times itself, so give it no timeline entries
- sessions or PRs in parallel: `sessions` (`slots`, `events` with `status`; a `label`
  reuses a slot); it times itself too
- a file edited as a diff: `edit-list` (`lines`, `edits` that `strike`, `remove`,
  `reword` or `add` a line); it times itself too

`examples/explainers/timing.yaml` shows the timing settings, `line-width.yaml` beside it the
easing of story elements and line widths, `directions.yaml` the directions,
`text-settings.yaml` the text settings, `shapes.yaml` the free shapes, `text-units.yaml` text by word and line.

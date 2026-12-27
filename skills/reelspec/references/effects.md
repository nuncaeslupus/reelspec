# Effects

Load this for confetti, snow, smoke, sparks, wind, bubbles, light around a thing, a comic "Bang!" or a
countdown. One or two a video say more than one a scene. Example: `examples/explainers/effects.yaml`.

## `particles`

`kind: confetti|snow|smoke|sparks|wind|bubbles`. They cover the whole canvas, or the area `at`; no `at`
is the usual way. List them after what they pass in front of.

| Field | Meaning |
|-------|---------|
| `target` | where they come out of: an id, a diagram's piece (`plan#server`) or a point `[x, y]`; it is read where the target rests, not as it moves. Without it, confetti, snow and sparks fall from the top, smoke and bubbles rise from the bottom, wind crosses |
| `count`, `size`, `speed` | how many (up to 400), px, and how fast (1) |
| `colors` | a list of roles or CSS colours, taken in turn |
| `angle`, `spread` | the way they go in degrees (0 right, 90 down, -90 up) and how wide |
| `drift` | px a second sideways |
| `start`, `dur` | when they are let go. Confetti and sparks go once, over `dur` s; snow, smoke, wind and bubbles go on, or for `dur` s. With no `start`, snow is already falling at the first frame |
| `seed` | another number, another draw; the same board always gives the same frames |

Two cannons, from the lower corners:

```yaml
- { type: particles, kind: confetti, target: [40, 700], angle: -62, spread: 40, start: 1.5, seed: 1 }
- { type: particles, kind: confetti, target: [1240, 700], angle: -118, spread: 40, start: 1.5, seed: 2 }
```

## `shine`

Light around its `target`: it follows it, and comes and fades with it. `kind: rays` turn behind it, so list it before the
target; `kind: lines` beat around it, for a button or an alarm. `count`, `reach` (px past the
target), `color`, `speed`. For a soft halo use the `glow` action.

## `bang`

A comic burst with a short `text`: `points` (spikes), `fill`, `color` (the word), `outline`,
`seed`. `{ target: boom, action: burst }` shoots it out and it stays; `stick` slaps it on.

## `countdown`

`from: 10` counts real seconds down to 0 from `start`, and the scene lasts as long; `dur` counts
it in less. `kind: digits`, `ring` (it empties) or `clock` (a hand, no number). `end: "GO!"` is what
0 says. From 60 up it shows minutes and seconds. To count up, use `counter` or `kpi`.

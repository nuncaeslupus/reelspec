# Colour: filters, blends and gradients

Load when a picture needs a look (blurred, darker, black and white, in one tint), when layers
should mix like inks or lights, or when a colour should run into another.

Example: `examples/explainers/colours.yaml`.

- `filter` on any element, and all it holds: `{ blur: 8, brightness: 0.6, contrast: 1.2,
  saturation: 0, hue: 40, tint: { color: "#ffcf8a", amount: 0.8 } }`. 1 is as it is for the
  first three after `blur`; `saturation: 0` is black and white; `tint` keeps light and dark.
- `animate` `to: { filter: { blur: 0 } }` moves it and leaves the other fields as they are:
  a picture comes into focus, or goes dark behind a title.
- A blurred picture fades at its edges. When it fills the frame, `animate` it to `scale: 1.08`
  with `dur: 0` first.
- On any drawing, your own SVG or PNG too, `filter` also puts, following its outline:
  `border: { color, width }` (a sticker), `texture: wood` (any of `places.md`; it stands still),
  `volume: 0.6` or `{ amount, from: 225, shine }` (light from one side), and `shadow` on the
  ground: `{}`, `{ lean: -1, length: 0.5, amount, soft, color }`, or `{ light: sun }`, away from a
  `light` with that `id`, as it moves. On a block or a group's parent, it goes round the whole.
- `svg` takes `colors: { "#cc3333": accent }`: only those of the file's own colours change.
- `blend` on any element of a canvas scene mixes its colours with what is behind it: `multiply`
  (inks, shadows), `screen` (lights, smoke, a photo on black), `overlay` (texture, more
  contrast), `color` (recolours what is below). Inside a group or a card, it mixes with what
  that holds only; give the `blend` to the group instead. It cannot be animated.
- `{ gradient: [colours], angle: 90 }` in place of one colour in a `shape`'s `fill` and a
  `text`'s `color`: 2 to 8 colours, 0 to the right (default), 90 down.
- `animate` `to: { fill: ... }` or `to: { color: ... }` turns a colour into a gradient, one
  gradient into another, or back. A `morph` with `outline: true` carries it along.
- `W-CONTRAST` reads the text and what is under it as they look once filtered and mixed, and a
  gradient where the text stands. A photo is not measured: darken it under a text.
- A text in a gradient shows whole, not word by word, under `pace: reveal`.

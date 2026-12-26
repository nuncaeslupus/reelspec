# Depth and a camera that turns

Load when near and far things should move apart as the camera travels, or the camera tilts.

Example: `examples/explainers/depth.yaml`.

- `depth` on any element: how far behind the canvas it stands. The camera's `pan`, `zoom-to` and
  `follow` move it by `1 / (1 + depth)`: `1` half as much, `3` a quarter, `-0.5` (in front) twice.
  Give hills or a sky 2 to 12, leaves in front -0.4. Nothing changes while the camera rests.
- An element with a `depth` (0 too) may be larger than the canvas: make far layers wide enough
  that no edge shows. What is `in` another element moves with it; only the holder takes `depth`.
- An arrow, a mark or a connector needs the `depth` of what it points at (`E-ELEMENT`).
- `{ target: camera, action: turn, rotate: -6 }` turns the picture, beside a zoom or a pan.
  `rotate: 0` levels it. Small angles; zoom in a little if something fills the canvas.

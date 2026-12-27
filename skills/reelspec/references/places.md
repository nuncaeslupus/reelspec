# Places, light and materials

Load this for a sea, a desert, hills, mountains, snow or clouds, for a sun, a lamp or a fire,
and for what a shape is made of. Nothing here needs a drawing: a preset is a set of numbers, and any of them can be changed.
Example: `examples/explainers/places.yaml`.

## `relief`

Layers of one wavy line, from far to near. The sky is the scene's `bg`.

```yaml
- { type: relief, kind: sea, at: [0, 380, 1920, 700] }
- { type: relief, kind: dunes, colors: ["#f6d9b8", "#b5562f"], light: { from: right }, at: [0, 380, 1920, 700] }
```

`kind`: `sea`, `storm`, `lake`, `dunes`, `hills`, `mountains`, `canyon`, `snow`, `clouds`. Start
from the nearest one and change what the words ask for:

A `vehicle` that is a boat, sailboat, ship or cargo-ship over a `sea`, a `storm` or a `lake` floats
by itself: it rises and leans with the waves, and the water covers the bottom of its hull. Put the
lower edge of its box where it is to be in the water; its place in the list does not matter.

| The words say | Change |
|---------------|--------|
| calmer, wilder | `height` px of a crest, `drift` px/s, `swell` 0 to 1 (it goes up and down) |
| wider, tighter | `length` px of a crest, `layers` |
| rounder, more pointed, puffy | `sharp`: 0, up to 1, down to -1 |
| breaking, wind-blown | `lean` -1 to 1 |
| rocky, more regular | `rough` 0 to 1, `vary` 0 to 1 |
| terraces | `steps` |
| night, dawn, another planet | `colors` far to near, `light: { from: left, amount, color }`, `shade` 0 to 1 |
| misty, farther away | `haze: { color, amount }`, `recede` 0 to 1 (`depth` is the camera's, as on any element) |
| foam, snow on top | `crest: { color, width, amount }`, `cap: { color, amount }` |
| higher in the picture | `horizon` 0 to 0.95 of its box, for the far layer |

`check` cannot see how well a text reads over one, as over a picture: look at a `still`.

Several overlap in the order of the list: mountains, then a lake in front. `seed` gives another
one of the same kind.

## `light`

It falls on what is listed before it, so list a sun before the land and a lamp after the room.
`kind`: `sun`, `sunset`, `moon`, `lamp`, `beam`, `fire`, `window`, `glow`, `underwater` (its `shafts`
sway down from the surface; add `particles` of `kind: bubbles`).

```yaml
- { type: light, kind: sun, place: [0.7, 0.9], to: [0.7, 0.2], dur: 5, at: [0, 0, 1920, 1080] }  # it rises
- { type: light, kind: beam, place: [0.8, 0.3], turn: 40, dark: 0.7, at: [0, 0, 1920, 1080] }    # a lighthouse
```

- `place` in parts of its box, and `to` where it goes over `dur` s from `start`.
- `color`, `amount` 0 to 1, `reach` px, `soft` 0 to 1, `flicker` 0 to 1 (a flame).
- `disc` px of its face, `rays` how many, `phase` 0 to 1 of a moon (1 full).
- `angle` (0 right, 90 down) and `spread` degrees of a cone, `turn` degrees a second.
- `panes: [across, down]` and `size` px of a window's light, which leans by `angle`.
- `dark` 0 to 1: how dark it is where it does not reach, in the colour `night`. List a text
  after the light, or it goes dark too: `check` does not see it. Of two lights, give the
  `dark` to the first alone.

## `texture`

On a `shape` (any `kind` but `line`) and on a `relief`: `water`, `sand`, `snow`, `grass`, `wood`, `stone`,
`metal`, `paper`, `fabric`. It is light and dark marks over the `fill`, so any colour works.

```yaml
- { type: shape, fill: "#a5703f", texture: wood, at: [200, 800, 900, 60] }
- { type: shape, fill: "#1f7fae", texture: { kind: water, shine: { size: [6, 22], amount: 0.7 } }, at: [0, 700, 1280, 380] }
```

Over a `kind`, or with none, `texture` takes:

- `grain: { size: [from, to], amount, stretch }`: specks; stretched ones are blades or fibres.
- `lines: { gap, width, wave, amount, broken, cross }`: ripples, wood, threads.
- `shine: { size: [from, to], amount, twinkle, stretch, color }`: glints that come and go.
- `angle`, `scale`, `strength` 0 to 1, `drift` px/s, `seed`.

# Composing a drawn scene

Load when you draw a scene freely on a canvas (a place, a story, an object made of others).

Example: `examples/explainers/market.yaml`.

## Before placing anything

1. **One main thing** a scene. Say what it is, then give it 40 to 60% of the frame's height;
   everything else is smaller, paler or partly behind it. `I-SMALL` says when all is too small.
2. **A ground.** Draw the floor or the horizon first, at a third or two thirds of the height, not
   in the middle, and stand things on it.
3. **Three distances.** Something near (it may leave the frame), the main thing, something far.
   Near is bigger, lower, darker and sharper; far is smaller, higher and paler (`haze`, `filter:
   { blur: 3 }`). List them from far to near: the later one is in front.
   Who stands on the ground (people, animals, vehicles, a `solid` with `stands`) needs no order: the
   one whose feet are lower in the picture is in front. `layers: listed` on the canvas turns it off.
4. **Off centre.** The main thing at about a third of the width, with room in front of where it
   looks or goes. In the centre only for a portrait, a logo or a joke's last frame.
5. **One light.** Every shadow falls away from it; one warm accent on a calm ground draws the eye.
6. **Words in calm places:** over sky, wall or floor, never over the busy part, on 2 lines at most.
7. **No empty corners by accident.** If a third of the frame holds nothing, make the main thing
   bigger, move the camera in, or let a near thing (a leaf, a chair back) cross that edge.

## Places in words

`at` takes another element instead of numbers, so nothing floats or sinks:

```yaml
- { id: floor, type: shape, fill: "#4a3b30", at: [0, 860, 1920, 220] }
- { id: table, type: desk, at: { above: floor, align: 0.7, size: [700, 380] } }   # it stands on it
- { id: ana, type: person, at: { left_of: table, gap: -40, size: [420, 520] } }     # on the same ground
- { id: moon, type: shape, kind: ellipse, at: { in: frame, align: [0.85, 0.1], size: [120, 120] } }
```

- One of `above`, `below`, `left_of`, `right_of`, `in`. `align` 0 to 1 goes along the other thing
  (0 its left or top, 1 its right or bottom; `[x, y]` for `in`). `gap` px, below 0 to overlap.
- `size` is in px, or `"40%"` of the thing it goes by; left out, the element's usual one. People,
  vehicles and animals take `size: real`, their true size beside each other, and `1.4x` that for
  one that is nearer; the canvas's `metre: 150` is how many px a metre is. `W-SCALE` names one out
  of proportion. `in: frame` is the canvas.
- What it goes by needs an `id` and a place of its own, in numbers or in words.
- `{ at: 2, target: cup, action: animate, to: { at: { above: table } } }` moves it there.

## An object made of others

Draw it once in `blocks:` at the top of the board, then use its name as a `type`, as often as
needed. A block may hold other blocks, and moves, turns and scales as one thing.

```yaml
blocks:
  lamp:
    params: { shade: { type: colour, default: "#e0a040" } }
    size: [100, 200]
    elements:
      - { id: foot, type: shape, fill: "#555", at: { in: frame, align: [0.5, 1], size: [60, 12] } }
      - { id: pole, type: shape, fill: "#555", at: { above: foot, size: [8, 120] } }
      - { id: shade, type: shape, fill: "{{shade}}", radius: 20, at: { above: pole, size: [90, 60] } }
  desk:
    size: [700, 380]
    elements:
      - { id: top, type: shape, texture: wood, fill: "#a5703f", at: [0, 200, 700, 24] }
      - { id: leg1, type: shape, fill: "#7d5230", at: { below: top, align: 0.04, size: [22, 156] } }
      - { id: leg2, type: shape, fill: "#7d5230", at: { below: top, align: 0.96, size: [22, 156] } }
      - { id: light, type: lamp, shade: "#d05050", at: { above: top, align: 0.9, size: [100, 200] } }
```

To keep an object for other videos, move it to a style's `kit.yaml` (`reelspec guide styles`).

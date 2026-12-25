# Diagrams, piece by piece

A `diagram` is a drawspec document; reelspec draws and moves its pieces.

- `reveal: nodes`, `edges` or `steps` shows a `diagram` piece by piece over `dur`; `enter: draw`
  traces each piece's lines, `enter: grow` grows a bar from its base and a share from the
  centre.
- Every piece is a target of the timeline: `<diagram>#<node>`, `<diagram>#<from>-><to>`. A piece
  the document gives no `id` goes by its place, from 0 (`pie#part:1`); `*` is what is left over:
  axes, frames, a footnote. A wrong name's `E-TARGET` or `E-DIAGRAM` tells it.
- A piece takes any entrance, exit and emphasis, `draw`, and `animate` with `stroke`, `fill`,
  `color` (its words too), `width`, `opacity`, `scale` or `at`. One with an entrance of its own
  waits for it, out of `reveal`.
- `hand: true` draws it by hand (a number: another hand); `boil` keeps the lines alive.
  `colors: {api: accent2}` colours a piece from the start.

```yaml
- { id: job, type: diagram, at: [80, 120, 1100, 500], enter: draw, reveal: steps, dur: 3, spec: { … } }
timeline:
  - { at: 4, target: "job#api", action: animate, to: { stroke: accent2, width: 6 } }
  - { at: 4, target: "job#api->queue", action: pulse }
```

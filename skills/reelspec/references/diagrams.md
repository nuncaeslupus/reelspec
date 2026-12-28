# Diagrams, piece by piece

Load when a diagram draws itself, moves piece by piece or turns into another. A `diagram` is a
drawspec document; reelspec draws and moves its pieces. `reelspec find` knows its 51 kinds (a
class schedule, a family tree, a chat); `reelspec describe diagram:tree` tells the fields of one.

- `reveal: nodes`, `edges` or `steps` shows a `diagram` piece by piece over `dur`; `enter: draw`
  traces each piece's lines, `enter: grow` grows a bar from its base and a share from the
  centre.
- Every piece is a target of the timeline: `<diagram>#<node>`, `<diagram>#<from>-><to>`. A piece
  the document gives no `id` goes by its place, from 0 (`pie#part:1`); `*` is what is left over:
  axes, frames, a footnote. A wrong name's `E-TARGET` or `E-DIAGRAM` tells it.
- A piece takes any entrance, exit and emphasis, `draw`, and `animate` with `stroke`, `fill`,
  `color` (its words too), `width`, `opacity`, `scale` or `at`. One with an entrance of its own
  waits for it, out of `reveal`.
- `{ target: dot, action: along, path: "job#api->queue", repeat: loop }` sends an element down an
  arrow (one drawn as a line, not a band), where the diagram draws it: an arrow moved as a
  piece is not followed.
- `hand: true` draws it by hand (a number: another hand); `boil` keeps the lines alive.
  `colors: {api: accent2}` colours a piece from the start.
- Simple maths goes in any label between dollars: `$x_1$`, `$\sigma^2$`, `$x_{max}$` (needs
  drawspec newer than 0.10.0; fractions and matrices are the `math` element's).
- `{ action: become, target: job, spec: { … }, at: 4 }` turns the diagram into another (`src` for a
  file), of any kind: pieces of the same name slide and change shape, new ones come in, missing
  ones leave. Start it once the first is all there. The same `id` in both documents is what
  keeps a piece; one without `id` goes by its place. A chart's numbers change better in `chart`.

```yaml
- { id: job, type: diagram, at: [80, 120, 1100, 500], enter: draw, reveal: steps, dur: 3, spec: { … } }
timeline:
  - { at: 4, target: "job#api", action: animate, to: { stroke: accent2, width: 6 } }
  - { at: 4, target: "job#api->queue", action: pulse }
```

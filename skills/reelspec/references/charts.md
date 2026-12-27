# Charts

Load when a chart is a pie, a scatter or stacked, or its numbers change: the kinds of `chart`, its numbers, and how it moves. The canvas element that draws them all.

```yaml
- { id: c, type: chart, kind: donut, at: [60, 90, 680, 320], data: [48, 27, 25], labels: [Search, Friends, Other], values: percent, reveal: sweep }
- { id: s, type: chart, stack: true, legend: true, values: true, prefix: $, format: en-US, labels: [Q1, Q2], data: { series: [{ name: Books, data: [1200, 1800] }, { name: Games, data: [900, 1500] }] } }
# timeline
- { at: 3, target: c, action: animate, to: { data: [20, 45, 35] }, dur: 1 }
```

- `kind`: `column` (default), `bar`, `line`, `area`, `pie`, `donut` (`hole`: 0 to 1, default
  0.6), `scatter` (`data` of `[x, y]`, or `[x, y, size]` for bubbles; `labels` name the points).
- Numbers in a file: `data: prices.csv` in the board, `data: "{{price}}"` here, and the texts'
  figures worked out from it (project-inputs.md).
- One bar told apart: `highlight: max` (or `min`, or an index) dims the others. Several, each
  in its colour and from its own second: `highlight: { min: "#2a9d5c", max: { color: "#c22", at: 5 } }`.
- Its label: `{ type: callout, target: "c#max", side: left, size: 34, text: "Dearest: {{= max(price)}}" }`.
  It stands at the bar whatever the file says; what `animate` moves later it does not follow (`c#min`, `c#4` the fifth value, `c#highlight`).
  No need to draw bars or labels by hand.
- `values: true` writes each number, which counts with its bar; `percent` on a pie or donut.
  `text_size: 30` sizes the labels (18 px). `prefix`, `suffix` and `format` (a locale: `en-US` 9,000, `de-DE` 9.000) reach the axis too.
- `stack: true` puts the series of a `column` or `bar` on each other; `legend: true` writes the
  series' names. `colors: [accent, "#ffb454"]` colours the shares of a pie.
- `reveal: sweep` opens a pie like a fan, `rise` grows its shares one after another
  (`stagger`); `highlight` (an index, a label, `min` or `max`) pulls one out and dims the rest.
- `animate` `to: {data}` takes the chart to other numbers: as many as it has, `series` matched
  by name. The axis holds every state, so it stays still.
- In a container, `size: fill` takes the cell (at least 240 x 200 px).
- The day, or a year, cut into named stretches is `periods`, not a chart: `{ type: periods, id: day,
  unit: h, items: [{ to: 8, text: Night }, { to: 18, text: Day }, { to: 24, text: Night }],
  highlight: 1, highlight_at: 4 }`; the same text gets the same colour, `day#1` is a target.
- A clock whose hands turn: `{ type: clock, time: "8:00", to: "17:30", dur: 3 }`; `turns: 1` goes
  round a whole day more, `seconds: true` adds a second hand.

# Story layouts: mixed scenes without coordinates

Load when a presentation scene holds more than one kind of thing (a number beside a chart,
two or three numbers, a figure that must be read as a number), or when `check` reports
`W-EDGE` or a story element's `E-OVERFLOW`. Every pattern here checks clean on `readme-gif`
(800x450), the narrowest preset; nothing in it needs `at`.

## A figure beside a chart

A `split` gives the first child `ratio` of the width; the chart fills the rest (`growth`
needs 360 px).

```yaml
- dur: 6
  canvas:
    layout: page
    elements:
      - type: stack
        size: fill
        pad: 40
        justify: center
        items:
          - { type: text, text: Revenue grew 20%, size: 36, weight: 700, align: center }
          - type: split
            ratio: 0.4
            gap: normal
            items:
              - { type: kpi, value: 4.2, prefix: "$", suffix: M, label: Q3 revenue, trend: up, delta: "+20%", dur: 1.5 }
              - { type: growth, kind: bar, prefix: "$", suffix: M, series: [[Q2, 3.5], [Q3, 4.2]], start: 0.5, dur: 1.5 }
```

## Two or three numbers side by side

A `row` with `justify: center` gives each `kpi` its natural width; use a `grid` with `cols`
when the labels should line up.

```yaml
          - type: row
            gap: loose
            justify: center
            items:
              - { type: kpi, value: 15, suffix: "%", label: Lower burn, trend: down, dur: 1.5 }
              - { type: kpi, value: 26, suffix: " months", label: Runway, dur: 1.5 }
```

## A figure that must show as a number

Any number the brief names (revenue, a before value, a count) is written out, never left to
an axis: a `kpi` (`value`, `prefix`/`suffix`, `label`, `from` for the before value), or a
`growth` bar, which writes each bar's value above it (`prefix`, `suffix`, `format`;
`values: false` turns them off) and a line's on its last point. A "from X to Y" is one
`kpi` with `from: X`, or a two-bar `growth`.

## Edges

Keep what an element draws off the frame edge: a padded container (`stack` with `size: fill`,
`pad: 40` on 800x450, `72` on 1280 wide and up) holds the scene. `check` reports `W-EDGE` for a
laid-out element touching the edge and `E-OVERFLOW` for content wider or taller than its box
(a `team` of more cards than fit shrinks them, then wraps). Run `check --boxes` and look at
one `still` per scene before the render: a box at x 0 or at the frame width is flush.
